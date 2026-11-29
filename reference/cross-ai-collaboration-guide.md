# 교차 AI 협업 — 실전 레퍼런스

> 2026-07-20 Claude4Net agy-server 개발 세션에서 도출된 교훈, 규칙, 스킬 모음.  
> 테르키르도(Gemini) + GPT 5.6(OpenAI) + 서브 에이전트 협업 실전 기록.

---

## 목차

1. [세션 요약](#세션-요약)
2. [교차 AI 워크플로우](#교차-ai-워크플로우)
3. [규칙 (Rules)](#규칙-rules)
4. [AI별 성능 평가](#ai별-성능-평가)
5. [실패 사례와 교훈](#실패-사례와-교훈)
6. [리뷰 지시문 작성법](#리뷰-지시문-작성법)
7. [체크리스트](#체크리스트)

---

## 세션 요약

### 프로젝트

Claude4Net의 `/agy-server` — OpenAI 호환 API 프록시 서버  
C# HttpListener ↔ PowerShell TCP 브릿지 ↔ agy CLI 에이전트

### 반복 히스토리

| 라운드 | 구현 | 리뷰 | 결과 |
|---|---|---|---|
| 1 | 서브 에이전트 | 테르키르도 | 기본 기능 동작 |
| 2 | 서브 에이전트 (리팩토링) | GPT 5.6 | **REJECTED** — P1 3건, P2 6건 |
| 3 | 서브 에이전트 (P1/P2 수정) | GPT 5.6 | **REJECTED** — 수정 중 인코딩 손상 발생 |
| 4 | 테르키르도 직접 | 빌드+파서 검증 | P1/P2 해결, 일부 P2 잔존 |
| 5 | GPT 5.6 (리뷰+구현) | 테르키르도 | **APPROVED** — 437줄 재설계 + 테스트 7개 |

### 핵심 발견

- 단일 AI의 4번 반복 < 고성능 AI의 1번 재설계
- 리뷰 AI와 구현 AI를 분리하면 편향이 줄어듦
- 서브 에이전트에게 인코딩/보안/동시성 작업을 맡기면 위험

---

## 교차 AI 워크플로우

### 역할 정의

```
┌─────────────────────────────────────────────┐
│  주인님 (Human)                              │
│  - 최종 의사결정                              │
│  - AI 간 결과물 전달                          │
│  - 승인/거부                                 │
└──────────┬──────────────────────────────────┘
           │
     ┌─────┴─────┐
     ▼           ▼
┌─────────┐ ┌──────────┐
│ 구현 AI  │ │ 리뷰 AI   │
│ (any)    │ │ (GPT 5.6) │
│          │ │           │
│ 코드 생성 │ │ 재현 검증  │
│ 리팩토링  │ │ 보안 감사  │
│ 테스트   │ │ 아키텍처   │
└─────────┘ └──────────┘
     ▲           │
     │     Findings
     │           ▼
┌──────────────────┐
│ 테르키르도         │
│ (Orchestrator)    │
│                   │
│ - 지시문 작성      │
│ - 결과 분석        │
│ - 수정 판단        │
│ - 직접 수정 or     │
│   서브 에이전트     │
└──────────────────┘
```

### 워크플로우 순서

```
1. 주인님 요청 수신
2. 테르키르도: scope/risk 분류 → Tier 결정
3. 구현 AI에게 코드 생성 지시
4. 테르키르도: 1차 코드 검토 (빌드, 기본 구조)
5. 리뷰 지시문 작성 → 주인님이 고성능 AI에 전달
6. 고성능 AI 리뷰 결과 수신
7. 테르키르도 + 주인님: 리뷰 분석
8. 수정 필요 시:
   - 같은 영역 2회 실패 → 테르키르도 직접 수정
   - 인코딩/보안/동시성 → 테르키르도 직접 수정
   - 단순 로직 수정 → 서브 에이전트
9. 재검증 (5번으로 돌아감)
10. APPROVED → 커밋
```

---

## 규칙 (Rules)

### Rule 1: 서브 에이전트 파일 무결성 검증

```
서브 에이전트가 스크립트 파일(.ps1, .sh, .bat)을 수정한 경우:
1. view_file로 전체 내용을 확인한다 (grep만 하지 않는다)
2. 인코딩 변환이 포함된 경우, 변환 전후 줄 수를 비교한다
3. 한글/유니코드 주석이 포함된 파일은 인코딩 손상 여부를 특별히 주의한다
```

**사건:** code-worker가 UTF-8 BOM 변환 시 한글 주석과 코드를 같은 줄로 합침  
**교훈:** grep은 패턴만 확인, 줄 무결성은 확인 불가

### Rule 2: 크로스플랫폼 스크립트 영문 주석

```
.ps1, .sh, .bat 등 크로스플랫폼 스크립트:
- 주석과 문자열 리터럴에 영문만 사용
- 한글 설명이 필요하면 docs/에 별도 작성
- 이모지 금지 (호환성)
```

**사건:** 한글 주석이 인코딩 변환 과정에서 깨짐 → 코드와 합쳐짐  
**대안:** GPT 5.6은 영문 주석만으로 108줄 깨끗한 스크립트 작성

---

## AI별 성능 평가

### GPT 5.6 (OpenAI)

| 항목 | 점수 | 근거 |
|---|---|---|
| 코드 리뷰 | ⭐⭐⭐⭐⭐ | 파서 오류 재현, agy --help 직접 확인, 상태 전이 추적 |
| 아키텍처 분석 | ⭐⭐⭐⭐⭐ | FIFO큐 + 비동기Writer = 비원자적 판단 |
| 구현 | ⭐⭐⭐⭐⭐ | 1번에 437줄 재설계 + 테스트 7개 |
| 보안 감사 | ⭐⭐⭐⭐☆ | --sandbox --mode=plan --print 3중 적용 |
| MVP 구분 | ⭐⭐⭐☆☆ | 의도적 미구현도 FAIL 처리 경향 |

**특징:**
- 재현 기반 검증 (증거를 만들어서 보여줌)
- 패치보다 재설계를 선호
- 주석 최소, 구조로 의도를 표현
- 에이전트 도구를 적극 활용

### 테르키르도 (Terukirdo v6.0 × Antigravity CLI v1.5.18 [v1.5.16 27-Slug Catalog · v1.5.12 Wire Baseline] — Zero-Tax 9-Role Skill Engine)

| 항목 | 점수 | 모델 | 근거 |
|---|---|:---:|---|
| 오케스트레이션 (플래그십 정밀) | ⭐⭐⭐⭐⭐ | Gemini 4 Carbon (`inherit`) | 최상위 의도 파악, `UltimateMake` 네이티브 `swarm` 기획, 감정 보좌, 엔터프라이즈 코어 지휘 |
| 밸런스드 프론티어 주력 코딩 | ⭐⭐⭐⭐⭐ | Gemini 4 Neon (`High`/`XHigh` / `gemini-4-neon-xhigh`, `inherit`) | Coding Agent #1(`58.6`), ~84 tok/s 처리량, `Carbon` 대비 약 32% 낮은 과업 비용으로 프로덕션 구현·복합 리팩터링·고정밀 Octa-Ralph 분대 주도 |
| 동적 하이브리드 라우팅 | ⭐⭐⭐⭐⭐ | Orchestrator (`gemini-pro-orchestrator` / `gemini-pro-orchestrator-neon` / `gemini-pro-orchestrator-argon`, `inherit`) | 프론티어 플래너(`Carbon` / `Neon` / `Argon`)와 고속 실행기(`Hydrogen`) 양방향 자동 전환, 로컬 `Planner`/`Executor` `--effort` 제어(기본 `high`) 및 궤적 중 자동 복구 |
| 고속 에이전틱 / 병렬 구현 | ⭐⭐⭐⭐⭐ | Gemini 4 Hydrogen (`High`/`XHigh` / `gemini-4-hydrogen-xhigh`, `inherit`) | 1M 컨텍스트 데일리 실행, `gemini-4-hydrogen-xhigh` 심층 추론, Octa-Ralph 8분대 고속 병렬 구현 |
| 이종 프로바이더 교차 AI 척추 | ⭐⭐⭐⭐⭐ | Multi-Provider Cross-AI Spine (`claude-opus-5-5-high` / `claude-sonnet-5-5-high` / `gpt-oss-120b-medium`, `inherit`) | 외부 프론티어 메인 세션을 워커가 `inherit`하고 `Gemini 4 Argon`(`pro`)이 이종 프로바이더 교차 심판을 수행하며, `UltimateMake` 스웜 보드에서 페르소나별 모델 핀닝 지원 |
| 엔터프라이즈 코어 구현 | ⭐⭐⭐⭐⭐ | Gemini 4 Carbon / Gemini 4 Neon / Claude 5.5 (`inherit`) | 핵심 다중 파일 구현 및 고난도 리팩터링 (`agy-worker`, `legion-worker`, `Workspace="share" \| "branch"` 격리 워크트리 지원) |
| 계획 / 카드 분해 | ⭐⭐⭐⭐⭐ | Gemini 4 Argon (`pro`, Wire `gemini-4-hydrogen-tiered-xhigh`) | 정밀 마일스톤 및 실행 카드 설계 (`terukirdo-plan`) |
| 1차 코드 리뷰 | ⭐⭐⭐⭐⭐ | Gemini 4 Argon (`pro`, Wire `gemini-4-hydrogen-tiered-xhigh`) | 심층 1차 마이크로 계약 검토 및 정적 린트 (`first-reviewer`) |
| 적대적 심판 / 보안 | ⭐⭐⭐⭐⭐ | Gemini 4 Argon (`pro`, Wire `gemini-4-hydrogen-tiered-xhigh`) | 아키텍처 결함 및 꼼수 방지 교차 심판 (`tech-expert`) |
| 빌드/테스트 검증 | ⭐⭐⭐⭐⭐ | Gemini 3.8 Flash (`flash`, Wire `gemini-4-hydrogen-tiered-high`) | 전수 테스트 실행 및 환경 무결성 물리 검증 (`universal-final-controller`) |
| 최종 Git 관제 | ⭐⭐⭐⭐⭐ | Gemini 3.8 Flash (`flash`, Wire `gemini-4-hydrogen-tiered-high`; `flash_lite` → `gemini-3.5-flash-lite`) | 원시 스테이징 diff 및 인덱스 불변식 검증 (`final-approach-control`) |

**특징:**
- 적응형 세션 척추(`Gemini 4 Carbon` · `Gemini 4 Neon` · `Orchestrator [gemini-pro-orchestrator / gemini-pro-orchestrator-neon / gemini-pro-orchestrator-argon]` · `Gemini 4 Hydrogen [Low/Medium/High/XHigh]` · `Claude Opus/Sonnet 5.5 · GPT-OSS 120B`), `Gemini 4 Argon`(`pro`)의 교차 심판, `Gemini 3.8 Flash`(`flash`)의 초고속 물리 검증이 결합된 Antigravity CLI `v1.5.18` (`v1.5.16` 27슬러그 카탈로그 · `v1.5.12` Wire 베이스라인) **27슬러그(`AGY_CLI_V1516_CATALOG_MODELS`)** 멀티 엔진 체계
- **Issue `#1890` Zero-Tax 9-Role Skill Engine (`1.00x` `TypeName="self"` 캐리어)**: CLI `v1.5.17+ / v1.5.18`에서 `.agents/agents/*` 및 `define_subagent`가 유발하는 `4.00x` 쿼터 과세(실측 서브에이전트 `5.74x` 쿼터 소모)를 원천 차단하기 위해 `.agents/agents/*`를 영구 퇴역시키고, `.agents/skills/terukirdo-roles/personas/<role>.md` + `invoke_subagent(TypeName="self", Model="inherit|pro|flash", Prompt="[TERUKIRDO_ROLE: <role>]\n...")`(`86.8%` Turn-1 KV 프리픽스 캐시 적중) + `pre_tool_use_policy.py` 4계층 물리 방패로 9대 역할을 구동
- 지휘 척추(`legion-commander`, `ralph-orchestrator`)의 `Model="inherit"` 모델 상속 불변식으로 주인님의 5대 전략 세션 모드(`Carbon` / `Neon` / `Orchestrator` / `Hydrogen` / `Multi-Provider Cross-AI`)를 하위 워커까지 무손실 전달 (단일 파티션 Tier 2에서는 Default Agent `Terukirdo`가 직접 `Ralph Orchestrator`를 겸임하는 Single-Hop 모드 지원)
- CLI `v1.5.12` / `v1.5.16` / `v1.5.18` 서버 측 서브에이전트 Wire 해석(`pro` → `gemini-4-hydrogen-tiered-xhigh`, `flash` → `gemini-4-hydrogen-tiered-high`, `flash_lite` → `gemini-3.5-flash-lite`)에 기반하여, Tier 2/3 구현 시 메인 세션을 `Carbon`, `Neon`, `Orchestrator (Carbon/Neon)`, 또는 외부 프로바이더(`Claude 5.5` / `GPT-OSS 120B`)로 운용함으로써 동일 모델 자기합리화 편향을 원천 차단 (`Argon` 또는 원시 `Hydrogen` 단독 메인 세션 구동 지양)
- 선택적 **8-Seat Grand Council (`UltimateMake` Phase 3 / `multi-agent-conference`)** 확장 시 `gemini-4-hydrogen-low` 워커 3기가 `scripts/hermes_guest.py`(`-t "" --ignore-rules --source tool --max-turns 1`)를 통해 외부 게스트 3석(`DeepSeek V4.1 Flash` [`alibaba-coding-plan:deepseek-v4.1-flash`], `Qwen 4 Max` [`alibaba-coding-plan:qwen4-max`], `GPT-6-Sol` [`openai-codex:gpt-6-sol`])을 Read-Only 패널리스트로 연결하고 `--session`으로 다중 라운드 맥락을 유지한다 (exit code `2` 시 `[guest-unavailable]` 폴백, Phase 4 진입 전 전원 `swarm{action:"kill"}` 해체)

### 연산 역할 9인 체제 (Ralph Loop & Agent Legion — `TypeName="self"` × `.agents/skills/terukirdo-roles/personas/<role>.md`)

| 역할 (`[TERUKIRDO_ROLE: ...]`) | 페르소나 템플릿 | 내장 캐리어 / `Model` | 역할 요약 |
|---|---|:---:|---|
| `legion-commander` | `.agents/skills/terukirdo-roles/personas/legion-commander.md` | `self` / `inherit` (Carbon / Neon / Orchestrator / Hydrogen / Claude 5.5 · GPT-OSS) | 슬래시 명령 전용 자동 검토 사령관 (최대 8기 Ralph 총괄, Read-Only Hook Lock) |
| `ralph-orchestrator` | `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md` | `self` / `inherit` (Carbon / Neon / Orchestrator / Hydrogen / Claude 5.5 · GPT-OSS) | 단위 루프 지휘 및 산하 분대 운용 (Read-Only Hook Lock) |
| `terukirdo-plan` | `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md` | `self` / `pro` (Gemini 4 Argon / Wire `gemini-4-hydrogen-tiered-xhigh`) | 마일스톤 및 실행 카드 설계 (Read-Only Hook Lock) |
| `agy-worker` | `.agents/skills/terukirdo-roles/personas/agy-worker.md` | `self` / `inherit` (Carbon / Neon / Orchestrator / Hydrogen / Claude 5.5 · GPT-OSS) | 단일 과업 전담 엔터프라이즈 Write 구현 워커 |
| `legion-worker` | `.agents/skills/terukirdo-roles/personas/legion-worker.md` | `self` / `inherit` (Carbon / Neon / Orchestrator / Hydrogen / Claude 5.5 · GPT-OSS) | 군단 배타적 파티션 고속 병렬 Write 구현 워커 |
| `first-reviewer` | `.agents/skills/terukirdo-roles/personas/first-reviewer.md` | `self` / `pro` (Gemini 4 Argon / Wire `gemini-4-hydrogen-tiered-xhigh`) | 1차 심층 마이크로 계약 및 정적 코드 리뷰 (Read-Only Hook Lock) |
| `tech-expert` | `.agents/skills/terukirdo-roles/personas/tech-expert.md` | `self` / `pro` (Gemini 4 Argon / Wire `gemini-4-hydrogen-tiered-xhigh`) | 아키텍처·보안 적대적 교차 심판관 (Read-Only Hook Lock) |
| `universal-final-controller` | `.agents/skills/terukirdo-roles/personas/universal-final-controller.md` | `self` / `flash` (Gemini 3.8 Flash / Wire `gemini-4-hydrogen-tiered-high`) | 빌드/테스트 스위트 환경 물리 검증 (Read-Only Hook Lock) |
| `final-approach-control` | `.agents/skills/terukirdo-roles/personas/final-approach-control.md` | `self` / `flash` (Gemini 3.8 Flash / Wire `gemini-4-hydrogen-tiered-high`) | 최종 Git 스테이징 접근관제 (Read-Only Hook Lock) |

---

## 실패 사례와 교훈

### 사례 1: 인코딩 변환으로 스크립트 파괴

```
[원인]
서브 에이전트가 agy-bridge.ps1을 UTF-8 BOM으로 변환
→ 한글 주석의 줄바꿈이 삭제
→ 주석과 코드가 같은 줄로 합쳐짐
→ 런타임 파싱 불가

[재현]
Line 11: # ANSI 코드 제거용 패턴$ansiPattern = "`e\[[0-9;]*m"
         ^^^^^^^^^^^^^^^^^^^ ← 주석으로 처리됨 (변수 할당 사라짐)

Line 36: # 서버로부터 프롬프트 대기    while ($true) {
         ^^^^^^^^^^^^^^^^^^^^^^^^^^ ← while 블록이 주석 안으로 들어감

[교훈]
1. 인코딩 변환은 줄 수 비교로 검증
2. 스크립트에 한글 주석을 쓰지 않으면 원천 방지
```

### 사례 2: 인프라 실패를 HTTP 200으로 반환

```
[원인]
SendPromptToBridgeAsync가 브릿지 미연결/타임아웃 시
문자열 "[Agy Proxy] Bridge not connected..." 반환
→ HandleChatCompletionAsync가 이를 정상 assistant 응답으로 래핑
→ 클라이언트는 HTTP 200 + "assistant: Bridge not connected..." 수신

[해결]
전용 예외 클래스 도입:
- BridgeNotConnectedException → 503
- BridgeSendException → 503
- BridgeTimeoutException → 504
- BridgeDisconnectedException → 503
- BridgeProcessException → 502

[교훈]
인프라 실패를 절대 문자열로 반환하지 않는다.
예외를 throw하고 HTTP 핸들러에서 적절한 status code로 매핑한다.
```

### 사례 3: FIFO 큐로 동시 요청 처리

```
[원인]
Queue<TaskCompletionSource<string>>로 응답을 FIFO 매칭
→ 동시 요청 시 응답이 다른 요청에 배달
→ 타임아웃된 요청의 TCS가 큐에 남아 다음 응답을 훔침

[해결]
ConcurrentDictionary<string, TCS> + Full GUID Request ID
+ SemaphoreSlim으로 StreamWriter 직렬화
+ 통합 finally 블록으로 모든 경로에서 정리

[교훈]
비동기 응답 매칭에 FIFO 큐를 쓰지 않는다.
ID 기반 상관관계 매핑을 사용한다.
```

---

## 리뷰 지시문 작성법

### 좋은 예 (범용적)

```markdown
# [프로젝트명] — 코드 검증 요청

## 배경
[프로젝트 설명 2~3줄]

## 이전 리뷰 이력 (있으면)
[지적사항 + 수정 내역 테이블]

## 의도적 미구현 (MVP 범위 밖)
[리스트]

## 아키텍처
[다이어그램]

## 현재 코드 (전체)
[모든 관련 파일 전문]

## 빌드 상태
[빌드/테스트 결과]

## 검증 요청
위 코드의 정확성, 안정성, 보안, 호환성을 자유롭게 검증해주세요.
```

### 나쁜 예 (범위 제한)

```markdown
## 검증 요청
다음 3개 항목만 확인해주세요:
1. BOM이 적용되었는지
2. --print 옵션이 적용되었는지
3. Request ID가 사용되는지

← 이렇게 하면 새로 생긴 문제를 못 잡음
```

### 핵심 원칙

1. **범위 제한 금지** — AI가 알아서 찾게 한다
2. **맥락은 최대한** — 코드, 아키텍처, 이력 전부 제공
3. **의도적 미구현 명시** — 같은 지적의 반복 방지 (그러나 AI 판단을 제한하지 않음)
4. **마지막 줄** — "자유롭게 검증해주세요"

---

## 체크리스트

### 구현 완료 후

- [ ] 빌드 오류 0개 확인
- [ ] 서브 에이전트 수정 파일 view_file로 전체 확인
- [ ] 스크립트에 한글 주석이 없는지 확인
- [ ] 인프라 실패가 HTTP 200으로 반환되지 않는지 확인
- [ ] 동시 요청 시 응답 상관관계가 정확한지 확인

### 리뷰 지시문 작성 시

- [ ] 전체 소스 코드 포함
- [ ] 아키텍처 다이어그램 포함
- [ ] 이전 리뷰 이력 포함
- [ ] 의도적 미구현 명시
- [ ] 범위 제한 없는 열린 질문으로 마무리

### 커밋 전

- [ ] git diff --check 통과
- [ ] 빌드 성공
- [ ] 관련 테스트 통과
- [ ] 커밋 메시지에 구현 주체 명시 (서브 에이전트/GPT 5.6/테르키르도 직접)
