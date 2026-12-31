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
8. [v6.1 멀티 엔진 교차 검증 & 9-Seat 게스트 브리지](#v61-멀티-엔진-교차-검증--9-seat-게스트-브리지)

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

### 테르키르도 (Terukirdo v6.1 × Antigravity CLI v1.6.6 / v1.6.5 / v1.6.4 / v1.6.3 / v1.6.2 / v1.6.1 / v1.6.0 [Live 23-Slug Catalog `AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` adding `Gemini Helium` & retiring `gemini-pro-orchestrator-argon` in `v1.6.0+`; `1-A` Canonical 4-Tier Lock vs `AGY_CLI_V166_SUBAGENT_PICKER_DISPLAY_MODELS` / `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` 17 Personal-Account Gemini Picker Display Names; Depth 5 Nesting Cap; `AGY_CLI_V166_CANONICAL_FILE_TOOLS`; `184` PreToolUse / `145` validate_harness exports; `87` tests across `12` suites] & Historical v1.5.32 / v1.5.31 / v1.5.30 / v1.5.29 / v1.5.28 / v1.5.23 / v1.5.20 [`AGY_CLI_V1532_CATALOG_MODELS == ... == AGY_CLI_V1529_CATALOG_MODELS` · `AGY_ADC_AUTH` Live Default-Config Catalog · v1.5.16 Historical Alias · v1.5.12 Wire Baseline · SDK v0.1.24] — Zero-Tax 9-Role Skill Engine)

| 항목 | 점수 | 모델 | 근거 |
|---|---|:---:|---|
| 오케스트레이션 (플래그십 정밀) | ⭐⭐⭐⭐⭐ | Gemini 4 Carbon (`inherit`) | 최상위 의도 파악, `UltimateMake` 네이티브 `swarm` 기획, 감정 보좌, 엔터프라이즈 코어 지휘 |
| 밸런스드 프론티어 주력 코딩 | ⭐⭐⭐⭐⭐ | Gemini 4 Neon (`High`/`XHigh` / `gemini-4-neon-xhigh`, `inherit`) | Coding Agent #1(`58.6`), ~84 tok/s 처리량, `Carbon` 대비 약 32% 낮은 과업 비용으로 프로덕션 구현·복합 리팩터링·고정밀 Octa-Ralph 분대 주도 |
| 고밀도 고속 프론티어 / Codex 관제 | ⭐⭐⭐⭐⭐ | Gemini Helium (`Low`/`Medium`/`High`/`XHigh` / `gemini-helium-xhigh`, `inherit`) | CLI `v1.6.0+` 4종 슬러그(`GEMINI_CLI_HELIUM_MODELS`) 신설; 고속 에이전틱 구현 및 `/codex` `Helium Codex Operator` 기본 컨트롤러 척추 |
| 동적 하이브리드 라우팅 | ⭐⭐⭐⭐⭐ | Orchestrator (`gemini-pro-orchestrator` / `gemini-pro-orchestrator-neon`; 역사적 `gemini-pro-orchestrator-argon`은 `v1.6.0+` 퇴역, `inherit`) | 프론티어 플래너(`Carbon` / `Neon`)와 고속 실행기(`Hydrogen`) 양방향 자동 전환, `v1.5.28+` 동적 `Orchestrator` 해석, 로컬 `Planner`/`Executor` 및 `customModels` `--effort` 제어(`--effort none\|low\|medium\|high\|xhigh\|max`, 기본 `high`) 및 궤적 중 자동 복구 |
| 고속 에이전틱 / 병렬 구현 | ⭐⭐⭐⭐⭐ | Gemini 4 Hydrogen (`High`/`XHigh` / `gemini-4-hydrogen-xhigh`, `inherit`) | 1M 컨텍스트 데일리 실행, `gemini-4-hydrogen-xhigh` 심층 추론, Octa-Ralph 8분대 고속 병렬 구현 |
| 이종 프로바이더 교차 AI 척추 | ⭐⭐⭐⭐⭐ | Multi-Provider Cross-AI Spine (`claude-opus-5-5-high` / `claude-sonnet-5-5-high`, `inherit`) | 외부 Claude 5.5 프론티어 메인 세션을 워커가 `inherit`하고 `Gemini 4 Hydrogen Tiered XHigh`(`Model="pro"`, `gemini-4-hydrogen-tiered-xhigh`)가 이종 프로바이더 교차 심판을 수행하며, `UltimateMake` 스웜 보드에서 페르소나별 모델 핀닝 지원 |
| 엔터프라이즈 코어 구현 | ⭐⭐⭐⭐⭐ | Gemini 4 Carbon / Gemini 4 Neon / Claude 5.5 (`inherit`) | 핵심 다중 파일 구현 및 고난도 리팩터링 (`agy-worker`, `legion-worker`, `Workspace="share" \| "branch"` 격리 워크트리 지원) |
| 계획 / 카드 분해 | ⭐⭐⭐⭐⭐ | Gemini 4 Hydrogen Tiered XHigh (`pro`, `gemini-4-hydrogen-tiered-xhigh`) | 정밀 마일스톤 및 실행 카드 설계 (`terukirdo-plan`) |
| 1차 코드 리뷰 | ⭐⭐⭐⭐⭐ | Gemini 4 Hydrogen Tiered XHigh (`pro`, `gemini-4-hydrogen-tiered-xhigh`) | 심층 1차 마이크로 계약 검토 및 정적 린트 (`first-reviewer`) |
| 적대적 심판 / 보안 | ⭐⭐⭐⭐⭐ | Gemini 4 Hydrogen Tiered XHigh (`pro`, `gemini-4-hydrogen-tiered-xhigh`) | 아키텍처 결함 및 꼼수 방지 교차 심판 (`tech-expert`) |
| 빌드/테스트 검증 | ⭐⭐⭐⭐⭐ | Gemini 4 Hydrogen Tiered High (`flash`, `gemini-4-hydrogen-tiered-high`) | 전수 테스트 실행 및 환경 무결성 물리 검증 (`universal-final-controller`) |
| 최종 Git 관제 | ⭐⭐⭐⭐⭐ | Gemini 4 Hydrogen Tiered High (`flash`, `gemini-4-hydrogen-tiered-high`; `flash_lite` → `gemini-3.5-flash-lite`) | 원시 스테이징 diff 및 인덱스 불변식 검증 (`final-approach-control`) |

**특징:**
- 적응형 6-Mode 세션 척추(`Gemini 4 Carbon` · `Gemini 4 Neon` · `Gemini Helium [Low/Medium/High/XHigh]` · `Orchestrator [gemini-pro-orchestrator / gemini-pro-orchestrator-neon; 역사적 gemini-pro-orchestrator-argon은 v1.6.0+ 퇴역]` · `Gemini 4 Hydrogen [Low/Medium/High/XHigh]` · `Claude Opus/Sonnet 5.5`), `Gemini 4 Hydrogen Tiered XHigh`(`pro`)의 교차 심판, `Gemini 4 Hydrogen Tiered High`(`flash`)의 초고속 물리 검증이 결합된 Antigravity CLI `v1.6.6` / `v1.6.5` / `v1.6.4` / `v1.6.3` / `v1.6.2` / `v1.6.1` / `v1.6.0` **라이브 23슬러그(`AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` = 17 Gemini `AGY_CLI_V166_GEMINI_MODELS` + 6 Claude `AGY_CLI_V166_EXTERNAL_MODELS`; `1-A` 정규 4티어 `VALID_MODELS` 잠금 vs `AGY_CLI_V166_SUBAGENT_PICKER_DISPLAY_MODELS` 17종 개인 계정 Gemini 피커 표시명; 깊이 5 중첩 상한 `AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH = 5`; `AGY_CLI_V166_CANONICAL_FILE_TOOLS`; 단독 CLI 카탈로그에서 퇴역된 8종 `AGY_CLI_V166_RETIRED_STANDALONE_SLUGS` [`gemini-pro-orchestrator-argon`, `gemini-4-argon-*`, `gemini-3.8-flash-*`, `gpt-oss-120b-medium`] 및 역사적 `v1.5.20–v1.5.32` 20슬러그 `AGY_CLI_V1532_CATALOG_MODELS`·`v1.5.16` 27슬러그 `AGY_CLI_V1516_CATALOG_MODELS`·`v1.5.12` Wire 베이스라인 하위 호환 보존; `AGY_ADC_AUTH`/GCP pay-as-you-go 라이브 default-config 모델 카탈로그 동적 조회 및 `GEMINI_API_KEY` 단독 인증 시 `gemini-3.1-flash-lite` 기본 폴백)** 멀티 엔진 체계
- **Issue `#1890` (`2026-11-30` 롤백 기록) 및 Zero-Tax 9-Role Skill Engine (`1.00x` `TypeName="self"` 캐리어)**: 초기 CLI `v1.5.17~v1.5.18`의 커스텀 에이전트 `4.00x` 쿼터 과세(`5.74x` 실측 소모)가 **`2026-11-30` 서버 측에서 공식 롤백**되었음에도, `TypeName="self"`가 제공하는 **`86.8%` Turn-1 KV 프리픽스 캐시 적중(`13,506` 캐시 vs `2,062` 미캐시 = `.agents/agents/*` `13,223` 미캐시 대비 `6.4x` 미캐시 토큰 절감)**과 **향후 추가 어뷰징 제재 정책에 대한 완전한 면역**을 보존하기 위해 `.agents/agents/*` 영구 퇴역 및 `.agents/skills/terukirdo-roles/personas/<role>.md` + `invoke_subagent(TypeName="self", Model="inherit|pro|flash", Prompt="[TERUKIRDO_ROLE: <role>]\n...")` + `pre_tool_use_policy.py` 4계층 물리 방패 체제를 영구 유지
- 지휘 척추(`legion-commander`, `ralph-orchestrator`)의 `Model="inherit"` 모델 상속 불변식으로 주인님의 6대 전략 세션 모드(`Carbon` / `Neon` / `Helium` / `Orchestrator` / `Hydrogen` / `Multi-Provider Cross-AI`)를 하위 워커까지 무손실 전달 (단일 파티션 Tier 2에서는 Default Agent `Terukirdo`가 직접 `Ralph Orchestrator`를 겸임하는 Single-Hop 모드 지원)
- CLI `v1.5.12` ~ `v1.6.6` 서버 측 서브에이전트 활성 모델(`pro` → `gemini-4-hydrogen-tiered-xhigh`, `flash` → `gemini-4-hydrogen-tiered-high`, `flash_lite` → `gemini-3.5-flash-lite`)은 단독 `gemini-4-argon-*` / `gemini-3.8-flash-*` 슬러그 퇴역과 무관하게 100% 활성 유지되므로, Tier 2/3 구현 시 메인 세션을 `Carbon`, `Neon`, `Helium`, `Orchestrator (Carbon/Neon)`, 또는 외부 프로바이더(`Claude 5.5`)로 운용함으로써 동일 모델 자기합리화 편향을 원천 차단 (원시 `Hydrogen` 단독 메인 세션 구동 지양)
- 선택적 **9-Seat Grand Council (`UltimateMake` Phase 3 / `multi-agent-conference`, `9 seats (5 native + 4 guest)`)** 확장 시 `gemini-4-hydrogen-low` 스웜 브리지 워커가 통합 `scripts/hermes_guest.py`(`hermes_worker.py` `v1.0+` 보안 코어 공유, `-t ""` 무도구, `--in <cwd>`, `--format stream-json`, `--query-file -`)를 통해 `4` 클라우드 게스트 좌석(`coral` [`coralbricks:deepseek-v4.1-flash-abliterated-value`], `deepseek` [`alibaba-coding-plan:deepseek-v4.1-flash`], `qwen` [`alibaba-coding-plan:qwen4-max`], `gpt` [`openai-codex:gpt-6-sol`])을 Read-Only 패널리스트로 연결하고 `--session`으로 다중 라운드 맥락을 유지한다 (클라우드 좌석 축출 시 선택적 로컬 대체석 `local-12g` [`custom:Offrail-27B-12G`] / `local-iq4` [`custom:Qwen3.8-27B-IQ4_XS`] 투입, 최대 `9`석, exit code `2` 시 `[HERMES_GUEST_UNAVAILABLE: <seat>]` 폴백, Phase 4 진입 전 전원 `swarm{action:"kill"}` 해체)

### 연산 역할 9인 체제 (Ralph Loop & Agent Legion — `TypeName="self"` × `.agents/skills/terukirdo-roles/personas/<role>.md`)

| 역할 (`[TERUKIRDO_ROLE: ...]`) | 페르소나 템플릿 | 내장 캐리어 / `Model` | 역할 요약 |
|---|---|:---:|---|
| `legion-commander` | `.agents/skills/terukirdo-roles/personas/legion-commander.md` | `self` / `inherit` (Carbon / Neon / Orchestrator / Hydrogen / Claude 5.5) | 슬래시 명령 전용 자동 검토 사령관 (최대 8기 Ralph 총괄, Read-Only Hook Lock) |
| `ralph-orchestrator` | `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md` | `self` / `inherit` (Carbon / Neon / Orchestrator / Hydrogen / Claude 5.5) | 단위 루프 지휘 및 산하 분대 운용 (Read-Only Hook Lock) |
| `terukirdo-plan` | `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md` | `self` / `pro` (Gemini 4 Hydrogen Tiered XHigh / `gemini-4-hydrogen-tiered-xhigh`) | 마일스톤 및 실행 카드 설계 (Read-Only Hook Lock) |
| `agy-worker` | `.agents/skills/terukirdo-roles/personas/agy-worker.md` | `self` / `inherit` (Carbon / Neon / Orchestrator / Hydrogen / Claude 5.5) | 단일 과업 전담 엔터프라이즈 Write 구현 워커 |
| `legion-worker` | `.agents/skills/terukirdo-roles/personas/legion-worker.md` | `self` / `inherit` (Carbon / Neon / Orchestrator / Hydrogen / Claude 5.5) | 군단 배타적 파티션 고속 병렬 Write 구현 워커 |
| `first-reviewer` | `.agents/skills/terukirdo-roles/personas/first-reviewer.md` | `self` / `pro` (Gemini 4 Hydrogen Tiered XHigh / `gemini-4-hydrogen-tiered-xhigh`) | 1차 심층 마이크로 계약 및 정적 코드 리뷰 (Read-Only Hook Lock) |
| `tech-expert` | `.agents/skills/terukirdo-roles/personas/tech-expert.md` | `self` / `pro` (Gemini 4 Hydrogen Tiered XHigh / `gemini-4-hydrogen-tiered-xhigh`) | 아키텍처·보안 적대적 교차 심판관 (Read-Only Hook Lock) |
| `universal-final-controller` | `.agents/skills/terukirdo-roles/personas/universal-final-controller.md` | `self` / `flash` (Gemini 4 Hydrogen Tiered High / `gemini-4-hydrogen-tiered-high`) | 빌드/테스트 스위트 환경 물리 검증 (Read-Only Hook Lock) |
| `final-approach-control` | `.agents/skills/terukirdo-roles/personas/final-approach-control.md` | `self` / `flash` (Gemini 4 Hydrogen Tiered High / `gemini-4-hydrogen-tiered-high`) | 최종 Git 스테이징 접근관제 (Read-Only Hook Lock) |

### Antigravity CLI `v1.5.19 ~ v1.6.6` 운영 규격 및 `google-antigravity` Python SDK `v0.1.24` 상호운용

1. **CLI `v1.5.19 ~ v1.6.6` 핵심 운영 프리미티브 및 Fail-Closed `#1886`·`#2185` 방어** (상세 레퍼런스: `docs/harness/multi-engine-dispatch.md`):
   - **비대화형 인증·변경내역·쿼터 점검 (`agy login`, `agy logout`, `agy changelog`, `agy usage`), `agy server`+`agentview` Web UI, MDM `admin_settings.json`, 컨텍스트/미디어/커스터마이제이션 예산 (`ctx 42%`, `24 MiB` / `50`p PDF, `20,000`-token) 및 원자적 대화 스토리지 압축 (`agy conversations list | clean | compact`)**: `agy login [--no-browser|--status]`, `agy logout`, `agy changelog`, 및 세션을 열지 않고 `agy usage [--json] [--output-format text|json|stream-json]`으로 쿼터를 점검하며, `v1.6.0`–`v1.6.1` `agy server`(`status` 조회는 RO 허용, `start|stop|restart|run`·`remote-control`·`--hub`·`--hub-port`·`--server`·`--remote-agent`·`--dangerously-skip-permissions`는 Write 비위치적 `force_ask` 및 RO `deny`), 비대화형 서브에이전트 승인 프롬프트 `60s` 자동 타임아웃, `read_file` 텍스트 `<line>:` 접두사 생략 및 멀티모달 `pages`/`start_sec`/`end_sec`/`fps`/`max_resolution` 옵션, `sync_skills_json` `.agents/skills.json` 비파괴 병합, `v1.5.32` MDM `admin_settings.json` (`agentControls`, `browserControls`, `mcpControls`, `featureControls`), 아티팩트 미디어 최신순 `24 MiB` 및 PDF `50`페이지 토큰 상한, `v1.5.30` `Context window` `ctx 42%` 구분선·`/context`+`statusLine` `AGY_CLI_AUTO_COMPACT_OVERRIDE` 정합, 내장 스킬이 제외된 `20,000`-token 사용자 커스터마이제이션 예산, 엄격한 `~`/`~/`/`~\` 홈 확장(`~backup` 제외) 및 `@[label](path)` 규칙 include 검증, Windows NTFS 정션(`os.path.isjunction`)·심볼릭링크 탈출 차단 및 포터블 `1.1.0` `UserPromptSubmit` 로컬 스크립트 검증, `15+4` 인라인 하이재킹 환경변수 매트릭스(`HGMERGE`..`CURL_HOME` + `{HG, DIFF, MERGE, PWD}` `export`/`set -a` 복합 전파 감시), Streamable HTTP MCP `User-Agent: antigravity-client/<version>`(번들 Python MCP 폴백), 브라우저 MCP `execute_url`/`actuation_allowed_urls` fail-closed 정책, 유휴 대화 목록(`list`), 자식 서브에이전트 동반 정리(`clean --dry-run|--older-than|--keep-recent|--min-size`), `-shm` 스왑 오류 시 SQLite DB·`-wal` 동시 원자적 롤백을 보장하는 메타데이터 압축(`compact --dry-run|-y|--undo|--delete-backups`)을 지원합니다.
   - **Fail-Closed `respond_pre_tool_decision` (`v1.5.25`~`v1.5.32`), `.com`/`posix_escape`/토큰화 `DENY` & `FORCE_ASK`, `\x00`/`file:`/`FileSystem::` 삭제 방어, 교차 셸 환경변수/래퍼/`& $var` 방어, Jujutsu (`.jj`) & 단독 `scratch/` 격리, 이중 모드 `StopHookResult`, 원자적 다중 편집 (`edit_file(Path, Edits=[...])`), `rootConversationId` 격리 & `overwriteResult` (`v1.5.21`~`v1.5.32`)**: 4개 훅 전원 `sys.dont_write_bytecode = True`(`__pycache__` 자동 소거), UTF-8-sig `load_input_strict()`, `v1.5.30` `"decision"` 생략 기본 `"allow"` 와이어 전환을 봉쇄하는 단일 출구 `respond_pre_tool_decision` (`terukirdo-safety-policy.PreToolUse` 11종 도구 매처 검증 포함), 최상위 `BaseException -> exit 0 {"decision": "deny"}` 트랩을 적용하고, `v1.5.32` Windows `.com` 런처 및 비인용 POSIX 백슬래시 동사(`posix_escape`) 정규화·토큰화 `DENY`/`FORCE_ASK`·`\x00`/`file:`/`FileSystem::`/`Registry::` 삭제 하드닝, `v1.5.31` 무첨부 단독 대화 `scratch/` 격리(`_is_isolated_brain_scratch_dir`), 교차 셸 `ENV_ASSIGN_RE`·투명 래퍼 언래핑·동적 `& $var`·`CONTROL_PLANE_ENV_NAMES`(`deny`)·`EXEC_HIJACK_ENV_NAMES`/`EXEC_HIJACK_ENV_PREFIXES`(RO `deny`, Write `force_ask`) 방어와 비공존 Jujutsu `.jj` `_is_jj_root`·`VCS_INTERNAL_NAMES = {".git", ".jj", ".hg", ".svn"}`(`GIT~1`/`JJ~1`/`HG~1`/`SVN~1`)·RO `jj --ignore-working-copy`·전역/RCE `git config` 및 ref 변이 차단·내부 훅 `-c core.fsmonitor=false`(`--no-ext-diff --no-textconv`)를 강제합니다. `stop_quality_gate.py`는 `.jj`-only 및 단독 `scratch/` 루트 클린 바이패스와 라이브 `Stop` protojson `{"decision", "reason"}`(`"status"` 미포함)을 방출합니다. `Edits` 배열 단일 배치로 `#1886` Stage 1(`agy_tool_safety`) → Stage 2(`sir_flash_lite` `HTTP 429`) → Stage 3(`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` ~300K 미캐시 궤적 감사) 호출을 절감하고, `rootConversationId`는 자식 로컬 입력 부재 시 읽기 전용 부모 의도 폴백으로만 사용하며(`#2194` 4-Tier 잠금, `cwd_str` 삭제 정규화, NTFS ADS/`COM0`–`LPT9`/RFC 8089 `file://` 방어, Read-Only 루프백 `ConversationService`·포매터 차단 유지), `post_tool_use_review.py`는 `run_command` 원시 어셈블리 출력을 `overwriteResult`로 정화(`#2185`)합니다.
   - **커스텀 모델 고추론 코덱 (`--effort none|low|medium|high|xhigh|max` & `thinkingLevel`)**: 로컬 `Orchestrator`, 동적 `Orchestrator` 해석(`v1.5.28`), `customModels` 항목 및 `gemini-api://...` URL에서 `none|low|medium|high|xhigh|max` 추론 레벨을 수용하고 Gemini Developer API 요청 코덱에 직접 매핑합니다.
   - **ACP `/usage` · `AGY_CLI_AUTO_COMPACT_OVERRIDE` · `settings.json` `permissions` · `session/fork` · `_meta.jetbrains.air.fork` · 교차 앱 세션 격리 (`agy acp` `-32002` / `-32602`) & 헤드리스 `--conversation` 즉시 실패 종료**: `agy acp`는 `v1.5.31` `/usage`, `v1.5.32` `AGY_CLI_AUTO_COMPACT_OVERRIDE` 및 `session/list` `cwd` 필터링(`-32602`), `v1.5.30` `settings.json` `permissions` 강제, 최상위 세션 `session/fork` 및 `_meta.jetbrains.air.fork`를 지원하고 미존재/타 앱 세션 요청 시 JSON-RPC `-32002`로 즉시 차단하며, `-p` / `stream-json`에서 존재하지 않는 `--conversation <id>` 지정 시 비정상 종료 코드(non-zero fail-fast)로 즉시 종료합니다.
   - **유휴 세션 자동 재개 (`v1.5.19`), `send_message` 후 자동 기상 (`v1.5.22`), Swarm 그룹 모델 전환 (`v1.5.31`) 및 재사용 서브에이전트 타이머 리셋 (`v1.5.32`)**: 백그라운드 작업·서브에이전트 구동 및 에이전트 간 `send_message` 이후 유휴 정체 없이 자동 재개되며, `swarm` `action="model"`의 `name="all"`/그룹 접두 일괄 전환과 `stopped` 워커 직통 복귀(`v1.5.31`), 서브에이전트 핸들 재사용 시 경과 타이머·중지 상태 리셋 및 `send_message` 요약 원시 UUID 은닉(`v1.5.32`)을 지원합니다.
   - **CLI `v1.6.2`–`v1.6.6` `PreToolUse` 페어드 심볼릭링크/정션 격리·깊이 5 역할 계층 잠금·`agy` `-c`/`--print-timeout`/`--settings`/`plugin(s)`/`mcp`/`agent(s)` 게이트·`_record_executes_spec_lock`·JSONC/엄격 `auth.json`/`themes/*.json`/`import_manifest.json`/식재 `agy-node*`/MCP HTTP·stdio 보안 및 운영 프리미티브**: `pre_tool_use_policy.py`(`184` exports)는 페어드 `(root_lex, root_res)` 심볼릭링크/NTFS 정션 워크스페이스 격리(`protected_roots` 핸들 삭제·`common.py` `scratch/` 리파스 천장·`authorized_root_pairs` 교차 리뷰 앵커링), `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5` 로컬 트랜스크립트 `_resolve_active_role` 기반 리프/오케스트레이터 역할 계층 스폰 잠금, `_record_executes_spec_lock` 엄격 `run_command` 허용 목록, Write 역할 `agy --settings` `force_ask`, `AGY_TWO_ARG_FLAGS` 23개 값 인자 플래그(`-c` 불리언 분리) 및 비음수 Go `--print-timeout`/단일대시 Go 플래그/`status` 인자/`has_help` 가드, Write 역할 `agy plugin(s) (install|uninstall|enable|disable|import)`·`agy mcp (add|remove|enable|disable)` `force_ask` 및 RO `agy plugins validate`·`agy agent(s)` 허용(`0` 직접 `respond_json`)을 강제합니다. `validate_harness.py`(`145` exports)는 100% Python stdlib `parse_jsonc_bytes`(UTF-8 BOM, 문자열 인식 `//`·`/* ... */` 주석, 후행 쉼표), `\\?\` 정규화 & `st_reparse_tag` `0x400` 폴백, 선행 `.antigravity-plugin`/`.gemini-plugin` 디렉터리 리파스 격리, 심볼릭링크/NTFS 정션 `@[label](path)` 규칙 include 검증, 엄격 RFC 8259 플러그인 `auth.json`(`oauth2|api_key|ssoproxy`)·`themes/*.json`(`<= 1 MiB`, 유일 ID)·Step F `import_manifest.json`(`<= 1 MiB`, `source`/`sourceUrl`/`repository` 한정 `https://` 예외), 식재 `agy-node*` 위생, 원시 URL/`netloc` 비에코 MCP HTTP URL·프레이밍 헤더(`<= 8192` B)·최소 stdio `command`/`args`/`env` 보안을 검증하고, `AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS`(23슬러그), `AGY_CLI_V166_CANONICAL_FILE_TOOLS`, 및 `1-A` 정규 4티어 `VALID_MODELS` 잠금 vs `AGY_CLI_V166_SUBAGENT_PICKER_DISPLAY_MODELS`(17종 피커 표시명)을 수출합니다. 저장 권한 `ask > allow` 우선, 턴당 `16` 병렬 도구 호출, 개인 계정 Gemini `64 MiB` 인코딩 미디어 예산, `--dangerously-skip-permissions`/`--sandbox` 관리자 정책 경합 수정, 중첩 비추적 Git 저장소 워크트리 스킵, `/fork` `/swarm` 상태 격리, `v1.6.5` 비인용 `@mention` 보드 경고, `v1.6.6` `swarm_wait` `since` 생략 기본, `20,000`-토큰 동일 스코프 퇴출, `terminalTitle`·`showHeadlessSessions`·`model.id`·`model.quota_bucket`·`NotificationTimeoutSeconds`를 운영 규격에 반영합니다.

2. **`google-antigravity` Python SDK `v0.1.24` 프로그래매틱 상호운용 규격 (`Python >= 3.10`)**:
   - **패키지 및 실행 설정**: `from google.antigravity import Agent, LocalAgentConfig, LiteRTAgentConfig, CapabilitiesConfig, BudgetConfig, StopReason, RunCommandConfig, PreToolHookDecision, pre_tool, post_tool` 표면을 통해 CLI `v1.5.23` (`v1.5.20` 호환)과 동등한 에이전트 루프를 Python 애플리케이션에 임베딩합니다.
   - **백엔드 모드 (`LocalAgentConfig` & `LiteRTAgentConfig`)**:
     - Gemini Developer API (`GEMINI_API_KEY` 또는 `LocalAgentConfig(api_key=...)`)
     - **Gemini Enterprise Agent Platform** (`vertex=True` 기반 Express API-Key 모드 `LocalAgentConfig(vertex=True, api_key=...)` 및 Standard ADC 모드 `LocalAgentConfig(vertex=True, project=..., location=...)`)
     - 로컬 LiteRT 및 OpenAI 호환 엔드포인트(`LiteRTAgentConfig` — 로컬 `Offrail-27B-12G` / Hermes 생태계 연동)
   - **훅·예산·컴팩션 매핑 및 무의존성 원칙**: `@pre_tool` (`PreToolHookDecision(modified_args=...)`), `@post_tool`, `BudgetConfig` + `StopReason`, `RunCommandConfig`, `on_compaction` 콜백이 테르키르도 3중 훅(`pre_tool_use_policy.py`, `post_tool_use_review.py`, `stop_quality_gate.py`) 및 3-Tier 교차 모델 분리와 1:1 정합되며, 테르키르도 코어 하네스 자체는 외부 서드파티 패키지 의존성 0개(100% Python stdlib)를 유지합니다.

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

---

## v6.1 멀티 엔진 교차 검증 & 9-Seat 게스트 브리지

Terukirdo Protocol v6.1([Terukirdo_Protocol_v6.1.md](../Terukirdo_Protocol_v6.1.md))은 이종 AI 교차 검증을 슬래시 전용 수동 호출에서 **Zero-Egress 자동 자문 크로스 리뷰**와 **통합 9-Seat 게스트 브리지**로 확장했습니다.

### 1) 통합 9-Seat `scripts/hermes_guest.py`

- **`hermes_worker.py` `v1.0+` 보안 코어 공유**: PE `MZ` 바이너리 검증, Win32 비탈출 Job Object(`0x2000 | 0x0400`), 자식 환경변수 세척, `T12` 무도구 킬스위치, `StreamJson` 파싱을 그대로 상속하는 얇은 Read-Only 어댑터입니다.
- **고정 CLI 계약**: `-t ""`(무도구) · `--in <cwd>` · `--format stream-json` · `--query-file -`. 폐기된 `--no-restore-cwd` / `--run-budget` 플래그는 `hermes` CLI로 절대 방출하지 않으며, 호출자 `--run-budget`/`--preflight-budget`은 내부 wall timeout으로 매핑됩니다.
- **좌석 구성 (`9 seats (5 native + 4 guest)`)**: `5` native 페르소나 + `4` 클라우드 게스트 좌석(`coral`, `deepseek`, `qwen`, `gpt`) + 선택적 로컬 대체석(`local-12g`, `local-iq4`, `--seat` / `--include-local` / `--fallback-local`, 최대 `9`석).
- **공유 전역 잠금**: `coral` 좌석은 `provider_coralbricks_concurrency_1.klock`(`Concurrency = 1`, 비삭제 영구 커널 바이트 잠금)을 `hermes_worker.py`와 공유합니다.
- **출력 계약**: 선택적 `--json` RFC 9457 단일 행 7-bit ASCII 엔벨로프(`<= 16,384 B`, `allow_nan=False`) 및 `[HERMES_GUEST_UNAVAILABLE: <seat>]` stderr 호환.

### 2) Zero-Egress Advisory Cross-Review (`scripts/harness/multi_engine_review.py`)

- **비슬래시 Read-Only 교차 리뷰 개방 (`CROSS_REVIEW_EXEMPT_ROLES`)**: 로컬 트랜스크립트 바인딩 `first-reviewer`·`tech-expert`만 `/codex`·`/hermes` 없이 단일 청정 명령으로 `multi_engine_review.py review|status`, `codex_worker.py review`, `hermes_worker.py review`를 호출할 수 있습니다(권한 상승·파이프·환경변수 접두·`--prompt-file`·역할 스푸핑은 전면 `deny`). `exec`/`resume`/`--live-probe` 및 모든 쓰기 작업은 여전히 슬래시 전용입니다.
- **인메모리 bounded diff (`<= 96 KiB`, `stdin=PIPE`) & 3단계 병렬 파동 격리**: `git -c core.fsmonitor=false -c core.quotepath=false diff --no-ext-diff --no-textconv --ignore-cr-at-eol`로 만든 단일 diff에 C-인용·비ASCII 시크릿 헤더 실패-폐쇄 필터링을 적용하고 메모리에서 자식 프로세스 `stdin=PIPE`로 직접 파이핑(임시 파일 `0`개, `--prompt-file`/`--diff-file` 이그레스 없음)하여 `codex` + `coral`에 3단계 병렬 파동 격리(Phase A 사전 `cb_acquire` → Phase B 디스크 무변경 병렬 실행 → Phase C 종료 후 서킷·텔레메트리 일괄 기록)로 팬아웃합니다.
- **로컬 듀얼 GPU 폴백**: 클라우드 실패(`exit 2`/`3`/서킷 오픈) 시 `127.0.0.1:8899` (`12g -> iq4`, `< 1.5s` 프로브)로 자동 폴백하며, `exit 4` 보안·무결성 위반은 폴백 없이 즉시 중단합니다.
- **OASIS SARIF v2.1.0 중복 제거**: `partialFingerprints`(`primaryLocationHunkHash/v1`, `contextSnippetHash/v1`) + 2-pass 슬라이딩 윈도우 클러스터링(`|line_a - line_b| <= 3`, Jaccard `>= 0.50`)으로 `CONSENSUS_CONFIRMED`(2개 이상 엔진 합의)와 `SINGLE_ENGINE_PROVEN`(단일 엔진 입증)을 구분합니다.
- **영구 `.klock` + 텔레메트리 + 3-State 서킷 브레이커**: `scripts/harness/multi_engine_telemetry.py`가 `provider_coralbricks_concurrency_1.klock`, `.agents/state/multi_engine_telemetry.jsonl.klock`, `.agents/state/multi_engine_circuit.json.klock`을 관리하며 `900s` `OPEN_QUOTA` / `120s` `OPEN_OFFLINE` / `HALF_OPEN` 단일 프로브를 강제합니다.
- **상세 문서**: [docs/harness/multi-engine-dispatch.md](../docs/harness/multi-engine-dispatch.md) · [scripts/harness/multi_engine_review.py](../scripts/harness/multi_engine_review.py) · [scripts/harness/multi_engine_telemetry.py](../scripts/harness/multi_engine_telemetry.py) · [scripts/hermes_guest.py](../scripts/hermes_guest.py)
