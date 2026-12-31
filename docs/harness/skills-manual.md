# 테르키르도 v6.1 22종 통합 스킬 심층 실전 매뉴얼 & 치트시트 (`skills-manual.md` — Option A 완전판)

이 문서는 테르키르도(Terukirdo) v6.1 하네스에 탑재된 **전 22종 스킬(`.agents/skills/*` 기본 20종 + `docs/harness/slash-skills/*` 슬래시 전용 2종)**을 단 하나의 요약 생략도 없이 **1번부터 22번까지 개별 심층 섹션**으로 완전 해설한 **통합 한글 실전 운영 매뉴얼 및 복붙용(Copy-Paste) 명령 레시피 북**입니다.

---

## 0. 개요 & 제로 토큰(Progressive Disclosure) 작동 원리

### 1) `20 + 2 = 22`종 이중 등록 구조와 제로 토큰 설계
테르키르도 v6.1(Antigravity CLI `v1.6.6` 기준, `v1.6.5`–`v1.6.6` 누적 정렬)은 사용자 커스터마이제이션 예산(`20,000` 토큰, 내장 스킬 제외; CLI `v1.6.4`+ 동일 스코프 내 스킬·워크플로·서브에이전트 우선 퇴출 및 MCP 도구 보존 정책 반영)을 단 1토큰도 낭비하지 않기 위해 **점진적 노출(Progressive Disclosure)** 아키텍처를 채택하고 있습니다.

1. **기본 20종 스킬 (`.agents/skills/<스킬명>/SKILL.md`)**:
   - 평소 대화 시작 시에는 각 스킬의 짧은 YAML 프론트매터(`name` + `description`)만 메모리에 색인됩니다.
   - 테르키르도나 서브에이전트(`agy-worker`, `terukirdo-plan`, `first-reviewer`, `tech-expert` 등)가 해당 도메인 과업을 수행할 때만 본문 `SKILL.md`와 하위 프랙탈 모듈(`sub-skills/*.md`)을 필요한 시점에 동적으로 로드합니다.
2. **네이티브 슬래시 전용 2종 스킬 (`.agents/skills.json` -> `docs/harness/slash-skills/{codex,hermes}/SKILL.md`)**:
   - `.agents/skills/` 최상위 20개 폴더 불변식을 유지하면서도 CLI `/` 자동완성 메뉴에 **`/codex`**와 **`/hermes`**를 네이티브로 노출합니다.
3. **한글 심층 통합 매뉴얼 (`docs/harness/skills-manual.md`)의 `0`-토큰 이점**:
   - 본 매뉴얼은 `docs/harness/` 아래에 위치하므로 에이전트의 기본 시스템 프롬프트 예산을 **`0` 토큰** 소모하며, `update_harness.bat`([`scripts/harness/sync_harness.py`](../../scripts/harness/sync_harness.py)의 `KERNEL_MIRROR_DIRS["docs/harness"]`) 실행 시 모든 파생 프로젝트로 **자동 미러링 보급**됩니다.

### 2) 자동 발동 스킬(19종) vs 슬래시 명령 전용 물리 잠금 스킬(3종)

| 구분 | 포함 스킬 수 | 발동 조건 및 보안 제어 ([`.agents/hooks/pre_tool_use_policy.py`](../../.agents/hooks/pre_tool_use_policy.py)) |
| --- | :---: | --- |
| **자동/대화형 발동 스킬** | **19종** | 주인님께서 일반 자연어로 요청하시거나(`"로그인 화면 기획해줘"`, `"테스트 돌리고 검증해줘"`, `"UltimateMake로 스펙 잡아줘"`) 슬래시(`/<스킬명>`)로 호출하시면 테르키르도가 의도·위험도(Tier 1~3)에 맞춰 자동 선택·적용합니다. *(단, `self-evolution` 후보 진화 실행과 `cluedoc` 문서 생성은 주인님의 명시적 지시/Opt-In 시에만 수행)* |
| **슬래시 명령 전용 잠금 스킬** | **3종**<br>(`/agent-legion`, `/codex`, `/hermes`) | **자연어 대화 발동 절대 금지(`DENY`)**. 대규모 병렬 서브에이전트 스폰이나 외부 AI CLI(`codex`, `hermes`) 구동으로 인한 의도치 않은 쿼터 소진·권한 이탈을 막기 위해, 주인님께서 반드시 명시적 슬래시 명령(**`/agent-legion` [`/legion`]**, **`/codex` [`/codex-worker`]**, **`/hermes` [`/hermes-worker`]**)을 입력하셨을 때만 `PreToolUse` 3중 검증 게이트가 열립니다. |

### v6.1 런타임 커널·교차 리뷰·텔레메트리·병렬 검증 업그레이드 요약

테르키르도 v6.1([`Terukirdo_Protocol_v6.1.md`](../../Terukirdo_Protocol_v6.1.md))은 다음 5대 실행 계약을 추가합니다.

1. **Dual-Kernel 4-Module Facades (`< 50 ms` cold start, `184`/`145` lazy exports, `0` `__pycache__`)**: `.agents/hooks/pre_tool_use_policy.py` -> `.agents/hooks/policies/*`(`_shared.py`, `shell_command.py`, `file_path_vcs.py`, `subagent_swarm.py`, `slash_worker_gates.py`) 및 `scripts/harness/validate_harness.py` -> `scripts/harness/validators/*`(`catalog_roles.py`, `plugin_jsonc_auth.py`, `mcp_http.py`, `workspace_includes.py`). `sys.dont_write_bytecode = True`, PEP 562 lazy `__getattr__`/`__dir__`, fail-closed bootstrap(`os.write(1, ...)` + `os._exit(0)`), `_DECISION_EMITTED` `SystemExit` sentinel, 페어드 `(root_lex, root_res)` 심볼릭링크/NTFS 정션 워크스페이스 격리(`protected_roots` 핸들 삭제·`common.py` `scratch/` 천장 포함), `agy` 비음수 Go `--print-timeout`·단일대시 Go 플래그·`status` 인자/`has_help` 가드, `_record_executes_spec_lock` 엄격 `run_command` 허용 목록, strict RFC 8259 `loads_strict_rfc8259_bytes`(`auth.json`/`themes/*.json`/Step F `import_manifest.json`), 식재 `agy-node*` 위생, `<= 64`-char redacted MCP HTTP/stdio 진단.
2. **Non-Slash Read-Only Cross-Review (`CROSS_REVIEW_EXEMPT_ROLES`) & `multi_engine_review.py`**: 로컬 트랜스크립트 바인딩 `first-reviewer`·`tech-expert`는 `/codex`·`/hermes` 없이도 `scripts/harness/multi_engine_review.py review|status`, `codex_worker.py review`, `hermes_worker.py review`를 읽기 전용 호출할 수 있습니다. `multi_engine_review.py`는 인메모리 bounded diff(`<= 96 KiB`)를 `stdin=PIPE`(임시 파일 `0`개)로 `codex` + `coral`에 병렬 팬아웃(Win32 비이탈 Job Objects `0x2000 | 0x0400`), `exit 4` 보안 위반 시 폴백 없이 fail-closed, 클라우드 불가용/서킷 오픈 시 `127.0.0.1:8899`(`12g -> iq4`) 폴백, OASIS SARIF v2.1.0 §3.27.17 2-pass 클러스터링(`CONSENSUS_CONFIRMED`/`SINGLE_ENGINE_PROVEN`), 전 엔진 불가용 시 `exit 2` 우아한 스킵을 수행합니다.
3. **`scripts/harness/multi_engine_telemetry.py`**: 영구 `.klock` 바이트 범위 커널 잠금(`provider_coralbricks_concurrency_1.klock`, `.agents/state/multi_engine_telemetry.jsonl.klock`, `.agents/state/multi_engine_circuit.json.klock`), `win_safe_replace`, `2 MiB`(`2,097,152 B`) `.1` 원자적 NDJSON 회전(하드링크/리파스 방어, fail-open), 3-State 서킷 브레이커(`OPEN_QUOTA` `900s-3600s` / `OPEN_OFFLINE` `120s` / `HALF_OPEN` 단일 프로브 리스), RFC 9457 `401`/`429`/`503` 상태 패리티, `--prompt-file` 저장소/스크래치 격리(`403`).
4. **통합 9-Seat `scripts/hermes_guest.py`**: `9 seats (5 native + 4 guest)` — `coral`, `deepseek`, `qwen`, `gpt` + 선택적 `local-12g`/`local-iq4` 대체 좌석, `hermes_worker.py` `v1.0+` 보안 코어 공유, `-t ""`, `--in <cwd>`, `--format stream-json`, `--query-file -`.
5. **병렬 도메인 테스트 러너 `scripts/harness/run_harness_tests.py`**: `12`개 도메인 계약 스위트, `87`개 테스트, `< 60s` 하드 캡(`45.0s` 기본 테스트 타임아웃), `METHOD_LPT_WEIGHT_HINTS` LPT 메서드 샤딩 병렬 풀 + Phase 2 단독 레이턴시 레인.

---

## 1. 한눈에 보는 22종 전 스킬 총괄 치트시트

| # | 카테고리 | 스킬 ID | 발동 방식 | 핵심 역할 요약 | 실전 호출 예시 (그대로 입력) | 원본 런북 |
| :-: | --- | --- | --- | --- | --- | :-: |
| 1 | 특수 기동 | `agent-legion` | **슬래시 전용**<br>`/agent-legion` · `/legion` | 최대 8분대(`Ralph #1~#8`) 동시 병렬 구현·검증 군단 & SQLite 무전망(`legion_radio.py`) | `"/agent-legion 인증, 결제, 알림 3개 모듈을 병렬로 구현하고 검증해줘"` | [SKILL.md](../../.agents/skills/agent-legion/SKILL.md) |
| 2 | 특수 기동 | `codex` | **슬래시 전용**<br>`/codex` · `/codex-worker` | 2-Tier `Helium Codex Operator` × OpenAI Codex GPT 비대화형 구현·리뷰·진단 브리지 | `"/codex review --uncommitted"`<br>`"/codex src/parser.py 리팩터링해줘"` | [SKILL.md](./slash-skills/codex/SKILL.md) |
| 3 | 특수 기동 | `hermes` | **슬래시 전용**<br>`/hermes` · `/hermes-worker` | 2-Tier `Helium Hermes Operator` × 무제한 `coral`·다중 클라우드(`deepseek`/`qwen`/`gpt`/`luna`) & 로컬 GPU(`iq4`/`12g`/`8g`) 브리지 | `"/hermes --preset coral 초안 구현해줘"`<br>`"/hermes --preset 12g 로컬 GPU 리팩터링"` | [SKILL.md](./slash-skills/hermes/SKILL.md) |
| 4 | 코어 엔진 | `ultimate-make` | 자연어 또는<br>`/ultimate-make` | 소크라테스 문답 → 병렬 스웜 리서치 → 5인/9인 적대적 원탁회의 → `SPEC-LOCKED` 불변 기획서 | `"/ultimate-make 멀티테넌트 구독 결제 시스템 기획해줘"` | [SKILL.md](../../.agents/skills/ultimate-make/SKILL.md) |
| 5 | 코어 엔진 | `multi-agent-conference` | 자연어 또는<br>`/multi-agent-conference` | 복잡한 설계 딜레마 해결을 위한 5인/9인 다중 모델 적대적 토론 및 ADR 합의 도출 | `"캐시 정합성 전략 A안 vs B안으로 5인 원탁회의 열어줘"` | [SKILL.md](../../.agents/skills/multi-agent-conference/SKILL.md) |
| 6 | 코어 엔진 | `terukirdo-roles` | 내부 자동 로드 | Zero-Tax `TypeName="self"` 9인 페르소나 템플릿(`inherit`/`pro`/`flash`) 및 `/codex`·`/hermes` 서브스킬 | *(Ralph Loop 및 `/codex`·`/hermes` 기동 시 자동 참조)* | [SKILL.md](../../.agents/skills/terukirdo-roles/SKILL.md) |
| 7 | 코어 엔진 | `universal-crawler` | 자연어 자동 /<br>Phase 2 연동 | 공식 API·피드·구조화 문서 우선 합법적·고복원력 웹 수집 파이프라인 (안티봇 조우 시 즉시 중단) | `"공식 RSS와 공개 API 기준으로 릴리스 노트 수집기 만들어줘"` | [SKILL.md](../../.agents/skills/universal-crawler/SKILL.md) |
| 8 | 코어 엔진 | `self-evolution` | **명시 승인 전용** | 스킬 검색 인덱스(`skill_indexer.py`) 관리 및 SkillOpt 기반 스킬 프롬프트 후보 진화 평가 | `"스킬 인덱스 다시 빌드해줘"` / `"self-evolution 후보 평가 실행해줘"` | [SKILL.md](../../.agents/skills/self-evolution/SKILL.md) |
| 9 | SDLC 개발 | `plan-product` | 자연어 자동 | 문제 정의, 타겟 유저, 핵심 유저 여정, MVP 범위(`must/should/could/out-of-scope`), 성공 지표 정의 | `"신규 온보딩 플로우 MVP 범위랑 성공 지표부터 정리해줘"` | [SKILL.md](../../.agents/skills/plan-product/SKILL.md) |
| 10 | SDLC 개발 | `plan-architecture` | 자연어 자동 | 모듈 경계, API 계약, 데이터 모델, 인증/인가, 마이그레이션, Spike/PoC 및 ADR 설계 | `"토큰 로테이션과 DB 스키마 아키텍처 설계안 잡아줘"` | [SKILL.md](../../.agents/skills/plan-architecture/SKILL.md) |
| 11 | SDLC 개발 | `design-ui` | 자연어 자동 | 화면 흐름, 6대 화면 상태, 접근성, `ui-ux-pro-max` 디자인 지능 검색 및 디자인 시스템 정렬 | `"대시보드 빈 상태·에러 상태 포함해서 UI/UX 설계 검토해줘"` | [SKILL.md](../../.agents/skills/design-ui/SKILL.md) |
| 12 | SDLC 개발 | `implement-feature` | 자연어 자동 | 기존 코드 패턴·`reference/` 우선 분석 기반 기능 구현, 버그 수정, 리팩터링, 상태/API 연동 | `"확정된 스펙대로 프로필 이미지 업로드 기능 구현해줘"` | [SKILL.md](../../.agents/skills/implement-feature/SKILL.md) |
| 13 | SDLC 개발 | `verify-change` | 자연어 자동 | 8대 검증 유형 테스트 작성/실행, 5단계 포팅 대조, 회귀 검증 및 원시 증거 수집(`verify.ps1`) | `"방금 바꾼 결제 로직 단위 테스트 추가하고 전체 검증 돌려줘"` | [SKILL.md](../../.agents/skills/verify-change/SKILL.md) |
| 14 | SDLC 개발 | `prepare-release` | 자연어 자동 | 7대 릴리스 영역 체크리스트, 서명/환경변수, 스모크 테스트, 롤백 계획 수립(실배포 미수행) | `"v2.4.0 프로덕션 배포 전 릴리스 준비 상태랑 롤백 절차 점검해줘"` | [SKILL.md](../../.agents/skills/prepare-release/SKILL.md) |
| 15 | SDLC 개발 | `operate-app` | 자연어 자동 | 관찰 사실 vs 진단 분리, 인시던트 플레이북 트리아지, 고객 피드백 루프 및 롤백/핫픽스 인계 | `"프로덕션 502 에러 로그 원인이랑 즉시 대응 액션 정리해줘"` | [SKILL.md](../../.agents/skills/operate-app/SKILL.md) |
| 16 | 품질·전문 | `code-reviewer` | 자연어 자동 | Zero Finding Quota & 4요소 결함 입증 계약 기반 보안·동시성·성능 감사 (10개 프랙탈 모듈) | `"보안이랑 레이스 컨디션 관점에서 이 PR 코드 리뷰해줘"` | [SKILL.md](../../.agents/skills/code-reviewer/SKILL.md) |
| 17 | 품질·전문 | `ui-visual-validator` | 자연어 자동 | 렌더링 스크린샷 증거 전용 적대적 시각 회귀·디자인 토큰·접근성 검증 (8개 프랙탈 모듈) | `"수정 전후 스크린샷 비교해서 UI 깨진 곳 없는지 검증해줘"` | [SKILL.md](../../.agents/skills/ui-visual-validator/SKILL.md) |
| 18 | 품질·전문 | `clean-code` | 자연어 자동 | SRP/DRY/KISS/YAGNI/Boy Scout, 편집 전 4문답 & 완료 전 5점 자가점검 (5개 프랙탈 모듈) | `"중복 추상화 걷어내고 클린 코드 원칙대로 간결하게 다듬어줘"` | [SKILL.md](../../.agents/skills/clean-code/SKILL.md) |
| 19 | 품질·전문 | `cluedoc` | **명시 요청 전용**<br>(`/cluedoc init`) | 코드베이스를 `.cluedoc/` 6섹션 시각 논문 트리로 문서화 (`auto_sync: false` · Reading Guide) | `"/cluedoc init으로 현재 아키텍처 시각 문서 트리 생성해줘"` | [SKILL.md](../../.agents/skills/cluedoc/SKILL.md) |
| 20 | 품질·전문 | `agent-tool-builder` | 자연어 자동 | 설명문 우선 원칙, 엄격 JSON Schema, 자가 교정형 에러 응답 도구 설계 (6개 프랙탈 모듈) | `"에이전트용 주문 조회 툴 JSON Schema랑 설명문 설계해줘"` | [SKILL.md](../../.agents/skills/agent-tool-builder/SKILL.md) |
| 21 | 품질·전문 | `mcp-builder` | 자연어 자동 | 표준 MCP 서버 Tools/Resources/Transports/입력 검증/시크릿 격리 구축 (15개 프랙탈 모듈) | `"사내 위키 검색용 로컬 Python MCP 서버 구조 잡아줘"` | [SKILL.md](../../.agents/skills/mcp-builder/SKILL.md) |
| 22 | 품질·전문 | `prompt-engineering-patterns` | 자연어 자동 | 프로덕션 프롬프트 계층화·Few-Shot·RAG·검증 루프 및 `optimize-prompt.py` (12개 프랙탈 모듈) | `"분류 정확도 높이게 이 시스템 프롬프트 템플릿 최적화해줘"` | [SKILL.md](../../.agents/skills/prompt-engineering-patterns/SKILL.md) |

---

## 2. Part 1 — 슬래시 명령 전용 3대 특수 기동 스킬 (`PreToolUse` 물리 잠금: 1~3번)

> [!IMPORTANT]
> 아래 1~3번 스킬은 주인님께서 채팅창에 **반드시 슬래시(`/`로 시작하는 명령어)**를 포함해 입력하셔야만 작동합니다. 자연어로 `"군단 띄워줘"`, `"코덱스로 짜줘"`, `"헤르메스로 돌려줘"`라고 말씀하시면 `pre_tool_use_policy.py`가 안전을 위해 실행을 차단하며, 테르키르도가 올바른 슬래시 명령 형식을 정중히 안내해 드립니다.

---

### 1) `agent-legion` (`/agent-legion` · 별칭 `/legion`) — 3계층 Octa-Ralph 병렬 무인 군단

- **원본 런북 & 내장 스크립트**:
  - 런북: [`agent-legion/SKILL.md`](../../.agents/skills/agent-legion/SKILL.md)
  - 파티션 무충돌 검증기: [`partition_validator.py`](../../.agents/skills/agent-legion/scripts/partition_validator.py)
  - SQLite WAL 전술 무전망: [`legion_radio.py`](../../.agents/skills/agent-legion/scripts/legion_radio.py)
  - 군단 검증 스크립트: [`verify.ps1`](../../.agents/skills/agent-legion/scripts/verify.ps1)
- **언제 쓰나요?**
  - 서로 파일 충돌 없이 나눌 수 있는 **2개~8개의 독립 모듈/기능/테스트 스위트**를 한 번에 무인으로 끝까지 구현·교차검증하고 통합 증거 번들까지 받고 싶을 때 사용합니다.
- **내부 3계층 아키텍처 & 작동 순서**:
  1. **비충돌 파티션 물리 검증**: `Legion Commander`(`TypeName="self", Model="inherit"`, `[TERUKIRDO_ROLE: legion-commander]`)가 기동 직후 `partition_validator.py`를 실행하여 Wave당 분대 수(`MAX_CONCURRENT_RALPH = 8`)와 분대별 `allowed_files` 교집합 `0`건을 물리 검증합니다.
  2. **Peer Tactical Radio 2채널 개통**: `python -B -X utf8 .agents/skills/agent-legion/scripts/legion_radio.py init --reset`으로 SQLite WAL 무락 게시판(`.agents/state/legion_radio.db`)을 열고 `roster-set`으로 분대 호출부호를 등록합니다. 공유 인터페이스·스키마 합의는 **[채널 1]** `legion_radio.py post` / `read --since <seq>` 원자적 `#seq`로 기록하고, 즉각 협업이 필요한 분대장에게만 **[채널 2]** `send_message`(`[RADIO #seq]`) 직통 호출벨을 울립니다.
  3. **격리 워크트리 & 무인 Auto-Rework(최대 3회)**: 각 `Ralph #1~#8`(`ralph-orchestrator`)이 자체 `legion-worker`(`inherit`) → `first-reviewer`(`pro`) → `tech-expert`(`pro`) → `universal-final-controller`(`flash`) 루프를 지휘하며 결함 발견 시 `send_message` 핸들 재사용으로 최대 3회 자동 Rework한 뒤 사령관에게 상신합니다.
- **복붙용 실전 명령 레시피**:
  ```text
  /agent-legion 다음 4개 도메인을 비충돌 파일 파티션으로 나눠 병렬 구현하고 통합 테스트까지 검증해줘:
  1) src/auth/** : JWT 리프레시 토큰 회전
  2) src/billing/** : 웹훅 서명 검증기
  3) src/notifications/** : 이메일 큐 재시도 워커
  4) docs/api/** : OpenAPI 스펙 동기화
  ```
- **핵심 금기사항**:
  - 분대끼리 동일 파일을 동시에 수정해야 하는 강결합 과업은 단일 Ralph Loop가 더 안전합니다.
  - 어떤 분대도 타 분대의 `allowed_files`를 대리 수정할 수 없습니다.

---

### 2) `codex` (`/codex` · 별칭 `/codex-worker`) — 이종 OpenAI Codex GPT 비대화형 워커 브리지

- **원본 런북 & 브리지 스크립트**:
  - 슬래시 런북: [`slash-skills/codex/SKILL.md`](./slash-skills/codex/SKILL.md)
  - 오퍼레이터 상세 매뉴얼: [`sub-skills/codex-worker.md`](../../.agents/skills/terukirdo-roles/sub-skills/codex-worker.md)
  - stdlib CLI 브리지: [`scripts/harness/codex_worker.py`](../../scripts/harness/codex_worker.py)
- **언제 쓰나요?**
  - Gemini 또는 Claude 메인 세션에서 **이종(Heterologous) OpenAI Codex GPT 엔진**을 비대화형 수족으로 부려 스코프 제한 구현(`workspace-write`), 적대적 코드 리뷰(`review`), 또는 세컨드 오피니언 버그 진단(`read-only`)을 수행할 때 사용합니다.
- **2-Tier 구동 방식 & 보안 가드**:
  - 테르키르도가 무태그 `Role="Helium Codex Operator"`(`Gemini Helium` 세션에서는 `Model="inherit"`, 그 외 세션에서는 `Model="flash"`)를 스폰하고, 오퍼레이터가 스크래치 프롬프트 파일(`scratch/codex_prompt_<round>.md`)을 작성해 `scripts/harness/codex_worker.py`만 독립 단일 명령으로 호출합니다.
  - 원시 `codex` CLI 직접 실행이나 `--yolo`, `--dangerously-bypass-*`, `--approve-for-me`, `danger-full-access` 우회 플래그는 `PreToolUse`와 브리지 양쪽에서 **즉시 차단(`exit 4` / `403`)**됩니다.
  - Windows `winreg` `OpenAI.Codex_*` 네이티브 PE(`.exe >= 0.39.0`, `.cmd`/`.bat` 거부) 탐색, Win32 Job Object(`0x2000 | 0x400`) 트리 격리, 실행 전후 SHA-256 무결성 감사(`.git/**`, 보호 SSOT, `--allowed-file` 범위)가 상시 작동합니다.
- **복붙용 실전 명령 레시피**:
  ```text
  # 1) 현재 커밋되지 않은 변경사항에 대한 이종 OpenAI GPT 적대적 코드 리뷰
  /codex review --uncommitted

  # 2) 특정 베이스 브랜치 대비 변경분 리뷰
  /codex review --base main

  # 3) 허용 파일을 지정한 스코프 제한 구현 위임 (최대 3라운드 세션 resume 지원)
  /codex src/utils/retry.py와 tests/test_retry.py만 수정해서 지수 백오프 재시도 유틸리티를 구현해줘

  # 4) 코드 수정 없는 순수 읽기 전용 루트 원인 진단
  /codex diagnose 간헐적으로 WebSocket 재연결 시 세션 토큰이 유실되는 원인을 추적해줘
  ```
- **무슬래시 로컬 설치 점검 (`0` 토큰)**:
  - 네이티브 `codex.exe` 설치 및 버전만 점검할 때는 슬래시 없이도 `python -B -X utf8 scripts/harness/codex_worker.py preflight` 실행이 허용됩니다.

---

### 3) `hermes` (`/hermes` · 별칭 `/hermes-worker`) — 무제한 CoralBricks · 다중 클라우드 & 로컬 듀얼 GPU Hermes 워커 브리지

- **원본 런북, 스키마 & 브리지 스크립트**:
  - 슬래시 런북: [`slash-skills/hermes/SKILL.md`](./slash-skills/hermes/SKILL.md)
  - 오퍼레이터 상세 매뉴얼: [`sub-skills/hermes-worker.md`](../../.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md)
  - stdlib CLI 브리지: [`scripts/harness/hermes_worker.py`](../../scripts/harness/hermes_worker.py)
  - 출력/리뷰 JSON Schema: [`hermes_worker_envelope.schema.json`](../../.agents/schemas/hermes_worker_envelope.schema.json) · [`hermes_review_verdict.schema.json`](../../.agents/schemas/hermes_review_verdict.schema.json)
- **언제 쓰나요?**
  - `/ultimate-make` 선행 조건 없이 언제든 **주인님의 `$9.99/월` 무제한 토큰 CoralBricks 프로필(`--preset coral` / `--preset coralbricks`)**, **외부 다중 클라우드 프론티어 모델(`DeepSeek`, `Qwen`, `GPT-6 Sol/Luna`)**, 또는 **클라우드 쿼터 소모가 `0`인 로컬 듀얼 GPU `llama-server`(`Qwen3.8-27B-IQ4_XS`, `Offrail-27B-12G`, `Offrail-27B-8G`)**에 스코프 제한 구현·4요소 코드 리뷰·읽기 전용 진단을 위임할 때 사용합니다.
- **통합 프리셋(`--preset`) 라우팅 전체 표 (무단 모델 스왑 `0`건)**:

  | 구분 | `--preset` 별칭 | 라우팅 프로바이더 | 타겟 모델 ID | 기본 프로필 & 격리/동시성 특징 |
  | --- | --- | --- | --- | --- |
  | 기본값 | `auto` *(생략 시 기본)* | Hermes 기본 설정 | Hermes 기본 모델 | `--ignore-rules`, 클라우드 기본 경로 |
  | **무제한 구독 (`Concurrency = 1`)** | **`coral` / `coralbricks`** | **`coralbricks`** | **`deepseek-v4.1-flash-abliterated-value`** | **격리 프로필 `-p uc790-ub3d9-01-ud300` 내장 + `--ignore-rules` + 최대 와이어 추론 강도 `--reasoning max` 기본 + 머신 전역 `Concurrency = 1` 자동 FIFO 대기 잠금(`provider_coralbricks_concurrency_1.klock`) + `READ_ONLY_ROLES` 호환** |
  | 클라우드 프론티어 | `deepseek` | `alibaba-coding-plan` *(또는 `token-plan`)* | `deepseek-v4.1-flash` | `--ignore-rules`, 고속 추론·진단·교차 리뷰 |
  | 클라우드 프론티어 | `deepseek-1017` | `alibaba-token-plan` | `deepseek-v4.1-flash-1017` | `--ignore-rules`, 스냅샷 고정 추론 |
  | 클라우드 프론티어 | `qwen` / `qwen4-max` | `alibaba-coding-plan` *(또는 `token-plan`)* | `qwen4-max` | `--ignore-rules`, 대형 멀티파일 구현·심층 리뷰 |
  | 클라우드 프론티어 | `qwen3.8-max` / `qwen3.8-flash` | `alibaba-token-plan` | `qwen3.8-max` / `qwen3.8-flash` | `--ignore-rules`, 밸런스드/경량 클라우드 실행 |
  | 클라우드 프론티어 | `gpt` / `gpt-6-sol` | `openai-codex` | `gpt-6-sol` | `--ignore-rules`, OpenAI 프론티어 추론 |
  | 클라우드 프론티어 | `luna` / `gpt-6-luna` | `openai-codex` | `gpt-6-luna` | `--ignore-rules`, OpenAI Luna 추론 |
  | **로컬 듀얼 GPU (`0` 쿼터)** | `iq4` | `custom` (`http://127.0.0.1:8899/v1`) | `Qwen3.8-27B-IQ4_XS` | `--safe-mode` + 격리 `HERMES_HOME` + `<1.5s` 프로브 |
  | **로컬 듀얼 GPU (`0` 쿼터)** | `12g` | `custom` (`http://127.0.0.1:8899/v1`) | `Offrail-27B-12G` | `--safe-mode` + 격리 `HERMES_HOME` + `<1.5s` 프로브 |
  | **로컬 듀얼 GPU (`0` 쿼터)** | `8g` | `custom` (`http://127.0.0.1:8899/v1`) | `Offrail-27B-8G` | `--safe-mode` + 격리 `HERMES_HOME` + `<1.5s` 프로브 |

- **CoralBricks `--preset coral` 핵심 메커니즘 & 고추론 텔레메트리 튜닝 (`SPEC-20261224-HERMES-TELEMETRY-TUNING`)**:
  1. **최대 추론 강도 `--reasoning max` & 격리 프로필 자동 바인딩 (`READ_ONLY_ROLES` 호환)**: 무제한 토큰 정액 요금제의 이점을 극대화하기 위해 `--preset coral` / `--preset coralbricks`(및 직접 `--provider coralbricks` / `--profile uc790-ub3d9-01-ud300`)는 `Hermes Agent v1.0.7` OpenAI 호환 및 DeepSeek V4 와이어 추론 강도의 최상한인 **`--reasoning max`**를 기본값으로 적용합니다(명시적 `--reasoning <level>` 지정 시 오버라이드). 또한 `PreToolUse` 정책은 보안상 읽기 전용 역할(`first-reviewer`, `tech-expert` 등)의 임의 `--profile <이름>` 지정을 차단하지만, `--preset coral`은 브리지 내부에서 `-p uc790-ub3d9-01-ud300`을 자동 결합하므로 읽기 전용 에이전트도 정책 완화 없이 안전하게 CoralBricks 리뷰·진단을 호출할 수 있습니다.
  2. **계정 전역 `Concurrency = 1` 스냅샷 선행 FIFO 직렬화**: CoralBricks 계정의 단일 동시 요청 제한(`SOUL.md`: `Concurrency = 1`)을 물리적으로 보장하기 위해, 모든 라이브 실행(`exec`, `resume`, `review`, `preflight --live-probe`)은 무결성 스냅샷(`capture_integrity_snapshot`) 촬영 **직전**에 `(1) 세션 잠금 -> (2) 저장소 쓰기 잠금 -> (3) provider_coralbricks_concurrency_1.klock` 순서로 영구 `.klock` 바이트 범위 커널 잠금(`msvcrt.locking`/`fcntl.flock`, OS가 프로세스 종료 시 자동 해제)을 획득합니다(`0.05s` 간격 폴링, 대기 시간 `wall_budget` 자동 차감, 타임아웃 시 `status = 409` `provider-concurrency-locked` `exit 4`, 무토큰 로컬 `preflight`는 잠금 즉시 우회).
  3. **고추론 자동 예산·턴 스케일링·복구 가능 세션 영속화 & CRLF 청정 비추적 포함 리뷰 (`ADR-01`..`ADR-03`)**: `--preset coral`/`coralbricks`(`--reasoning max`)를 포함한 고추론(`xhigh`/`max`/`ultra`) 경로는 `route`/`prior_record` 해석 후 자동으로 `exec workspace-write` `600s` wall / `300s` idle / `48` max turns(`HIGH_REASONING_WORKSPACE_WRITE_DEFAULT_TURNS`), `resume workspace-write` `480s` wall / `300s` idle, `read-only`·`review` `360s` wall / `240s` idle로 확장되며(표준 추론 `300s`/`150s`/`25`턴 기본값과 명시적 `--timeout`/`--idle-timeout`/`--max-turns` 오버라이드 보존). `stdout` `stream-json` 최종 `"result"` 프레임 도달 전에도 ANSI 정화 `stderr`의 `Session:`/`session_id:` 배너에서 세션 핸들을 회수(`_extract_stderr_session_id`, `STDERR_SESSION_ID_RE`)하고, 깨끗한 무결성(`violations == []`)의 `408` `idle-timeout`·`504` `wall-timeout`·`502` `upstream-turn-failed`·`422` `output-schema-validation-failed` 종료 시 `<session_key>.json`을 원자적으로 보존해 웜 `resume --session <slug>` 연속 실행을 지원합니다(`403`/무결성/범위 밖 쓰기/`T12`/인증 위반 시에는 미저장). 또한 `review --uncommitted`는 모든 `git diff`/`show` 호출에 `--ignore-cr-at-eol`을 적용해 Windows `CRLF` 노이즈를 제거하고, 일반 비리파스 비추적 파일(`git ls-files --others --exclude-standard -z`, 코드/테스트 우선 정렬·바이너리 1줄 안내·`<= 96 KiB`)을 통합 신규 파일 diff로 포함합니다.
  4. **`--prompt-file` 저장소/스크래치 격리 & RFC 9457 상태 패리티**: `validate_confined_prompt_file`이 저장소 realpath(및 검증된 brain scratch) 내부의 비리파스 일반 파일만 허용하고 시크릿 denylist 경로를 차단하며 위반 시 `status=403`, `exit_code=4`로 종료합니다. `401`(인증), `429`(쿼터/서킷 오픈), `503`(바이너리/프로바이더 불가용), `408`/`504`(타임아웃), `409`(잠금) RFC 9457 상태 코드가 `codex_worker.py`, `hermes_worker.py`, `multi_engine_review.py`, `hermes_guest.py` 전반에서 통일됩니다.
- **복붙용 실전 명령 레시피**:
  ```text
  # 1) 무제한 토큰 CoralBricks(DeepSeek V4.1 Flash 552B MoE)로 반복 초안 구현 위임
  /hermes --preset coral src/parser/tokenizer.py 파일만 수정해서 스트리밍 토크나이저 초안을 구현해줘

  # 2) 무제한 토큰 CoralBricks로 미커밋 diff 0차 적대적 4요소 스키마 검증 리뷰
  /hermes review --uncommitted --preset coral

  # 3) 클라우드 쿼터 0소모: 로컬 듀얼 GPU(Offrail-27B-12G)로 스코프 제한 리팩터링
  /hermes --preset 12g src/cache/lru.py 파일만 수정해서 스레드 세이프 LRU 캐시를 구현해줘

  # 4) Qwen4-Max 이종 프론티어 모델로 특정 브랜치 대비 변경사항 교차 리뷰
  /hermes review --base main --preset qwen

  # 5) CoralBricks 또는 DeepSeek으로 읽기 전용 루트 원인 진단
  /hermes diagnose --preset coral 메모리 누수가 의심되는 이벤트 리스너 해제 경로를 점검해줘
  ```
- **하네스 내 Hermes·멀티엔진 스크립트 역할 구분 (혼동 방지)**:

  | 스크립트 경로 | 용도 | `/hermes` 슬래시 필요 여부 |
  | --- | --- | :-: |
  | [`scripts/harness/hermes_worker.py`](../../scripts/harness/hermes_worker.py) | 범용 코딩(`workspace-write`), 4요소 diff 리뷰(`review`), 읽기 전용 진단(`exec -s read-only`) | **필수 (`/hermes`)**<br>*(로컬 `preflight` 및 `first-reviewer`/`tech-expert` 로컬 바인딩 `review` 예외)* |
  | [`scripts/hermes_disasm.py`](../../scripts/hermes_disasm.py) | PE/네이티브 바이너리 역공학 디스어셈블리 메모리 살균 게이트 (`Offrail-27B-12G` + REA) | 불필요 (역공학 전용) |
  | [`scripts/hermes_guest.py`](../../scripts/hermes_guest.py) | `UltimateMake` / `multi-agent-conference` 9-Seat Grand Council(`9 seats (5 native + 4 guest)`) 외부 게스트 AI 4석(`coral`/`deepseek`/`qwen`/`gpt` + 선택적 `local-12g`/`local-iq4`) Read-Only 브리지 | 불필요 (원탁회의 전용) |
  | [`scripts/harness/multi_engine_review.py`](../../scripts/harness/multi_engine_review.py) | `first-reviewer`/`tech-expert` 비슬래시 읽기 전용 병렬 교차 리뷰 오케스트레이터(인메모리 `<= 96 KiB` diff `stdin=PIPE`, `codex`+`coral` 팬아웃, `12g -> iq4` 폴백, SARIF v2.1.0 §3.27.17 중복 제거, `exit 2` 우아한 스킵) | `first-reviewer`/`tech-expert` 로컬 트랜스크립트 바인딩 시 불필요(`CROSS_REVIEW_EXEMPT_ROLES`)<br>*(그 외 역할은 `/codex` 또는 `/hermes` 필요)* |
  | [`scripts/harness/multi_engine_telemetry.py`](../../scripts/harness/multi_engine_telemetry.py) | 공용 영구 `.klock`·`win_safe_replace`·`2 MiB` `.1` NDJSON 텔레메트리·3-State 서킷 브레이커·RFC 9457 직렬화 라이브러리 | 불필요 (내부 공용 모듈) |
  | [`scripts/harness/run_harness_tests.py`](../../scripts/harness/run_harness_tests.py) | `12`개 도메인 계약 스위트(`87` 테스트) LPT 병렬 + Phase 2 단독 레이턴시 레인 `< 60s` 하드 캡 검증 러너 | 불필요 (하네스 검증 전용) |

---

## 3. Part 2 — 마스터 기획·원탁회의·9인 역할·리서치·자율 진화 코어 엔진 (4~8번)

### 4) `ultimate-make` — 3각 검증 마스터 기획 & Spec-Freeze 하네스

- **원본 런북 & 물리 검증기**:
  - 런북: [`ultimate-make/SKILL.md`](../../.agents/skills/ultimate-make/SKILL.md)
  - 결정론적 스펙 락 검증기: [`validate_spec_lock.py`](../../.agents/skills/ultimate-make/scripts/validate_spec_lock.py)
- **언제 쓰나요?**
  - 모호한 신규 제품 아이디어나 대규모 아키텍처 개편을 **모호성 0%의 불변 기획서(`docs/specs/YYYYMMDD_<slug>.spec.md`)**로 완전히 동결(Spec-Lock)한 뒤 안전하게 구현에 착수하고 싶을 때 사용합니다.
- **6단계 진행 흐름 & 4가지 로스터 모드**:
  1. **Phase 1 (1:1 소크라테스 문답 & 로스터 선택, `0` 스웜 워커)**: 유저 여정, 제외 범위, RFC 에러 규격, 상태 전이, 보안 경계 5대 질문과 실행 로스터 모드(**Mode 1** 현재 세션 단일 모델 스웜 / **Mode 2** 라이브 23슬러그 페르소나별 다중 모델 핀닝 스웜 / **Mode 2B** 9-Seat Grand Council(`9 seats (5 native + 4 guest)` [5 네이티브 + 4 Hermes 게스트 브리지]) / **Mode 3** 저쿼터 `invoke_subagent(TypeName="self")` 폴백)를 `확정 결정:`으로 바인딩합니다.
  2. **Phase 2 (병렬 스웜 초심층 리서치, 최대 1시간)**: `rfc-scout`, `oss-scout`, `cve-scout`, `bench-scout` 최대 4인(`narrator`/`monitor` `0`명)이 검증된 1차 출처를 수집해 `docs/research/*.md`로 합성합니다.
  3. **Phase 3 (5인/9인 적대적 원탁회의 & 의무 해체)**: `architect`, `implementer`, `red-team`, `ux-lead`, `qa-lead`(+ Mode 2B 게스트 4석)가 Round 1 `read_board` 금지 독립 입론 → Round 2~3 `#seq` 교차 심문(`v1.6.5` 비인용 `@mention`/`@name` 보드 수용 + 미등록 멤버 경고, `v1.6.6` `swarm_wait` `since` 생략 기본값 권장)을 거친 뒤, **Phase 4 진입 직전 전원 `swarm(action="kill")`로 활성 워커를 `0`명으로 해체**합니다.
  4. **Phase 4 (파이썬 스펙 락 코드 게이트)**: `python -B -X utf8 .agents/skills/ultimate-make/scripts/validate_spec_lock.py --spec docs/specs/<file>.spec.md`로 7대 필수 섹션, 모호 금지어 `0`건, 최소 3개 이상의 `Given-When-Then` AC, 상태 전이 마크다운 테이블을 물리 검증합니다(`exit_code == 0` 필수).
  5. **Phase 5 (메이드 결재 보고)**: 1페이지 요약서를 올리고 **주인님의 명시적 `"승인"` / `"진행해"` 하달 전까지 단 1줄의 프로덕션 코드도 작성하지 않습니다**.
  6. **Phase 6 (구현 이관)**: 승인 즉시 표준 Ralph Loop 또는 `/agent-legion`으로 실행 카드를 넘깁니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  /ultimate-make 오프라인 동기화와 충돌 해결을 지원하는 크로스플랫폼 메모 앱 아키텍처를 기획해줘
  ```

---

### 5) `multi-agent-conference` — 다중 관점 적대적 원탁회의

- **원본 런북 & 검증 스크립트**:
  - 런북: [`multi-agent-conference/SKILL.md`](../../.agents/skills/multi-agent-conference/SKILL.md)
  - 게스트 사전 점검 브리지: [`scripts/hermes_guest.py`](../../scripts/hermes_guest.py)
  - 검증 스크립트: [`verify.ps1`](../../.agents/skills/multi-agent-conference/scripts/verify.ps1)
- **언제 쓰나요?**
  - 전체 `UltimateMake` 스펙 문서 작성까지는 아니더라도, **2개 이상의 설계 대안 비교, 프론트-백엔드 인터페이스 합의, 보안 위협 모델링**을 위해 다중 페르소나 적대적 토론과 합의 ADR이 필요할 때 호출합니다.
- **2가지 토폴로지 모드 & 운영 규율**:
  - **Mode A (Native `swarm` 공용 보드)**: 명시적 `/swarm` 세션 또는 인가된 `UltimateMake` Phase 3에서 가동합니다(`v1.6.5` 비인용 `@mention`/`@name` 보드 경고 및 `v1.6.6` `swarm_wait` `since` 생략 기본값 권장). 9-Seat Grand Council(`9 seats (5 native + 4 guest)`) 확장 시 스폰 전 `python -B -X utf8 scripts/hermes_guest.py --preflight --seats coral deepseek qwen gpt`(선택적 `--include-local`/`--fallback-local`로 `local-12g`/`local-iq4` 대체 좌석 점검)로 가용 좌석만 착석(`quota_exceeded` 좌석 자동 퇴출)시키며, 쿼터 한계 시 `swarm(action="model", name="...|all", model="gemini-4-carbon-high")`로 컨텍스트 손실 없이 모델을 핫스왑하고 종료 즉시 전원 `kill` 해체합니다.
  - **Mode B (Zero-Tax `invoke_subagent(TypeName="self")` + `send_message` 핸들 재사용)**: 일반 자연어 대화에서 원탁회의를 요청하셨을 때 `1.00x` 내장 서브에이전트(`inherit` / `pro` / `flash`)와 `send_message` 핸들 재사용으로 최대 3라운드 교차 반론을 수행합니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  캐시 무효화 전략(Write-Through vs Event-Driven Invalidation)을 두고 5인 전문가 적대적 원탁회의를 열어서 합의 ADR을 도출해줘
  ```

---

### 6) `terukirdo-roles` — Zero-Tax 9인 연산 역할 페르소나 엔진 & 슬래시 오퍼레이터 브리지

- **원본 런북 & 하위 모듈**:
  - 마스터 런북: [`terukirdo-roles/SKILL.md`](../../.agents/skills/terukirdo-roles/SKILL.md)
  - 9종 페르소나 템플릿: [`legion-commander.md`](../../.agents/skills/terukirdo-roles/personas/legion-commander.md) · [`ralph-orchestrator.md`](../../.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md) · [`terukirdo-plan.md`](../../.agents/skills/terukirdo-roles/personas/terukirdo-plan.md) · [`agy-worker.md`](../../.agents/skills/terukirdo-roles/personas/agy-worker.md) · [`legion-worker.md`](../../.agents/skills/terukirdo-roles/personas/legion-worker.md) · [`first-reviewer.md`](../../.agents/skills/terukirdo-roles/personas/first-reviewer.md) · [`tech-expert.md`](../../.agents/skills/terukirdo-roles/personas/tech-expert.md) · [`universal-final-controller.md`](../../.agents/skills/terukirdo-roles/personas/universal-final-controller.md) · [`final-approach-control.md`](../../.agents/skills/terukirdo-roles/personas/final-approach-control.md)
  - 슬래시 오퍼레이터 서브스킬: [`codex-worker.md`](../../.agents/skills/terukirdo-roles/sub-skills/codex-worker.md) · [`hermes-worker.md`](../../.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md)
- **언제 쓰나요?**
  - 주인님께서 직접 이름을 부르실 필요 없이 Tier 1~3 Ralph Loop와 `/agent-legion`, `/codex`, `/hermes` 실행 시 내부적으로 자동 로드되는 **테르키르도 v6.1의 핵심 역할 엔진**입니다(`body_lstrip < 24,000` B 플러그인 규격 준수).
- **9인 역할 × 교차 모델 분리(`#2194`) × 권한 매트릭스 (`86.8%` Turn-1 KV 캐시 적중)**:

  | 역할 ID (`[TERUKIRDO_ROLE: ...]`) | `Model` 티어 | 런타임 권한 (`PreToolUse` 물리 잠금) | 핵심 임무 |
  | --- | :---: | :---: | --- |
  | `legion-commander` | `inherit` | Read-Only (`/agent-legion` 전용) | 최대 8분대 파티션 검증, 무전망 개통 및 병렬 군단 지휘 |
  | `ralph-orchestrator` | `inherit` | Read-Only | 분대 단위 구현→리뷰→심판→물리관제 루프 조율 (단일 파티션 시 `Terukirdo` 겸임 가능) |
  | `terukirdo-plan` | `pro` | Read-Only | 승인된 스펙을 원자적 Execution Card로 분해 |
  | `agy-worker` | `inherit` | **Write** (`allowed_files` 내) | 단일/일반 과업 프로덕션 코드 및 신규 테스트 구현 |
  | `legion-worker` | `inherit` | **Write** (배타 파티션 내) | Octa-Ralph 분대 산하 병렬 구현 및 무전(`#seq`) 동기화 |
  | `first-reviewer` | `pro` | Read-Only | 1차 요구사항·코드 품질 마이크로 계약 리뷰 (`Zero Finding Quota` & 4요소 입증) |
  | `tech-expert` | `pro` | Read-Only | 2차 아키텍처·보안·안티치팅 교차 모델 적대적 심판 |
  | `universal-final-controller` | `flash` | Read-Only (테스트 실행 허용) | 실제 빌드·린트·테스트 실행(`exit_code == 0`) 및 베이스라인 테스트 무결성 물리 검증 |
  | `final-approach-control` | `flash` | Read-Only (읽기 전용 Git 허용) | 원시 `git status/diff --check` 대조 후 `APPROVED FOR COMMIT ONLY` 등 3종 판정 발행 |

---

### 7) `universal-crawler` — 합법적·고복원력 범용 웹 데이터 수집 파이프라인

- **원본 런북**: [`universal-crawler/SKILL.md`](../../.agents/skills/universal-crawler/SKILL.md)
- **언제 쓰나요?**
  - `UltimateMake` Phase 2 초심층 기술 리서치를 수행하거나, 공식 기술 문서·표준 규격(RFC/W3C)·릴리스 노트·공개 RSS 피드 수집기를 설계/구현할 때 적용됩니다.
- **핵심 아키텍처 & 안전 불변식**:
  1. **공식·구조화 소스 0순위 원칙**: 커스텀 HTML 파서를 짜기 전에 (1) 공식 REST/GraphQL Open API → (2) RSS/Atom 피드, `sitemap.xml`, `llms.txt`, `llms-full.txt`, 원시 마크다운 → (3) `urllib.robotparser`로 `robots.txt` 허용이 확인된 정적 HTML → (4) 순수 CSR 공개 기술 문서 한정 표준 `playwright.sync_api` 순으로 접근합니다.
  2. **적응형 속도 제한 & 복원력 클래스**: 투명한 표준 `User-Agent` 헤더(스푸핑 금지), `HTTP 429` `Retry-After` 헤더를 존중하는 지수 백오프 `AdaptiveRateLimiter`, 일시적 5xx에만 재시도하는 `ResilientCollectorBase` 패턴을 내장하고 있습니다.
  3. **안티봇·접근통제 즉시 중단 철칙 (`ChallengeOrAccessBlockedError`)**: CAPTCHA(`reCAPTCHA`, `hCaptcha`), Cloudflare Turnstile, `"Verify you are human"`, 또는 `HTTP 401/403` 인증·페이월 장벽 감지 시 **어떠한 우회 시도도 하지 않고 즉시 `STOP` 후 차단 URL과 사유를 주인님께 보고**합니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  공식 GitHub Releases API와 RSS 피드를 우선 활용하고 Retry-After와 robots.txt를 준수하는 오픈소스 보안 공지 수집기를 구현해줘
  ```

---

### 8) `self-evolution` — 스킬 검색 인덱서(`skill_indexer.py`) & 승인 기반 SkillOpt 자율 진화 엔진

- **원본 런북 & 핵심 스크립트**:
  - 런북: [`self-evolution/SKILL.md`](../../.agents/skills/self-evolution/SKILL.md)
  - FAISS + 어휘 폴백 스킬 인덱서: [`skill_indexer.py`](../../.agents/skills/self-evolution/scripts/skill_indexer.py)
  - 생성된 20종 스킬 메타데이터 인덱스: [`skills_meta.json`](../../.agents/skills/self-evolution/scripts/index/skills_meta.json)
  - 격리 후보 진화 실행기: [`scripts/self-evolution/run_candidate_evolution.py`](../../scripts/self-evolution/run_candidate_evolution.py)
- **언제 쓰나요?**
  1. **스킬 인덱스 재빌드·상태 점검·키워드 라우팅 검색 (상시 안전 실행)**:
     - `.agents/skills/*/SKILL.md` 설명문을 수정한 뒤 `skills_meta.json`을 갱신하거나, 특정 작업에 가장 적합한 스킬을 검색할 때 사용합니다(`SLASH_ONLY_SKILLS = {"agent-legion"}` 규칙에 의해 슬래시 없는 자연어 검색에서는 `agent-legion`을 자동 제외).
  2. **SkillOpt 야간/배치 스킬 프롬프트 후보 진화 평가 (`주인님 명시 허락 필수`)**:
     - 메인 워크트리를 절대 직접 건드리지 않고 격리 샌드박스에서 스킬 개선 패치 후보(`artifacts/self-evolution/<run_id>/candidate.patch`, `report.md` 등)를 생성·비교 평가할 때 사용합니다(`TERUKIRDO_EVOLVE_CONFIRM=1` 미설정 시 즉시 `exit 1` 중단).
- **복붙용 CLI & 프롬프트 레시피**:
  ```powershell
  # 1) 20종 스킬 메타데이터 인덱스 재빌드 및 무결성 점검
  python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build
  python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --check

  # 2) 도메인 키워드로 최적 스킬 Top-5 검색
  python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --search "UI component accessibility" --k 5

  # 3) 주인님 명시 승인 시 격리 SkillOpt 후보 진화 실행 (워크트리 무변이)
  $env:TERUKIRDO_EVOLVE_CONFIRM = "1"
  python -B -X utf8 scripts/self-evolution/run_candidate_evolution.py
  ```

---

## 4. Part 3 — SDLC 전 주기 실무 기획·설계·구현·검증·릴리스·운영 스킬 심층 가이드 (9~15번)

---

### 9) `plan-product` — 제품 방향성·타겟 유저·MVP 범위·성공 지표 기획

- **원본 런북 & 검증 스크립트**:
  - 런북: [`plan-product/SKILL.md`](../../.agents/skills/plan-product/SKILL.md)
  - 검증 스크립트: [`.agents/skills/plan-product/scripts/verify.ps1`](../../.agents/skills/plan-product/scripts/verify.ps1)
- **언제 쓰나요?**
  - 디자인이나 코딩에 들어가기 전 **"무엇을, 누구에게, 왜, 어느 범위까지 만들 것인가"**가 불명확할 때, 또는 기능 요청에서 MVP 포함/제외 경계와 측정 가능한 성공 지표를 먼저 확정해야 할 때 사용합니다.
- **핵심 워크플로우 & 결정 규칙**:
  1. **7대 제품 과업 분류**: 요청을 `problem`(문제 정의), `user`(타겟 세그먼트/페르소나), `scope`(MVP 우선순위), `metric`(성공 지표), `roadmap`(단계별 일정), `decision`(의사결정), `handoff`(인수인계)로 분류합니다.
  2. **4단계 MVP 스코핑 (`must` / `should` / `could` / `out-of-scope`)**: 조용한 범위 팽창(Scope Creep)을 막기 위해 이번 릴리스에서 **절대 만들지 않을 항목(`out-of-scope`)**을 명시적으로 분리합니다.
  3. **SSOT 및 Handoff 문서 매핑 (주인님 승인 후 갱신)**: `docs/product/{problem,target-users,mvp-scope,success-metrics,roadmap}.md` 및 `docs/handoff/{current-state,decisions,open-questions,next-actions}.md` 중 직접 관련된 문서만 최소한으로 읽고 갱신 후보를 제안합니다.
  4. **고위험 조기 식별**: 인증, 결제, 개인정보, 데이터 삭제, 배포 정책에 영향을 주는 제품 결정은 즉시 Tier 3 High-Risk로 분류합니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  신규 팀 협업 보드 기능에 대해 타겟 사용자, 핵심 유저 여정, must/should/could/out-of-scope MVP 경계, 관찰 가능한 성공 지표를 먼저 기획해줘
  ```

---

### 10) `plan-architecture` — 모듈 경계·API 계약·데이터 모델·인증/마이그레이션 & ADR 설계

- **원본 런북 & 검증 스크립트**:
  - 런북: [`plan-architecture/SKILL.md`](../../.agents/skills/plan-architecture/SKILL.md)
  - 검증 스크립트: [`.agents/skills/plan-architecture/scripts/verify.ps1`](../../.agents/skills/plan-architecture/scripts/verify.ps1)
- **언제 쓰나요?**
  - 구현 착수 전에 **되돌리기 비싼 기술 구조 결정**(모듈 분리, REST/gRPC/WebSocket API 스키마, 엔티티/DTO/스토리지, DB 마이그레이션, 인증·권한·시크릿 경계, ADR 작성)이 필요할 때 자동 발동됩니다.
- **핵심 워크플로우 & Spike/PoC 규칙**:
  1. **7대 아키텍처 과업 분류**: `structure`, `api`, `data`, `auth`, `storage`, `migration`, `adr`로 분류하고 하위 호환성(Backward Compatibility)을 점검합니다.
  2. **Spike / 사전 조사 및 `scratch/` PoC 원칙**: 프로젝트에 처음 도입하는 기술이나 아키텍처 패턴은 내부 문서만 읽고 추측하지 않고, 성숙한 오픈소스/표준 대안을 비교 조사한 뒤 필요하면 `scratch/` 격리 공간에서 소규모 PoC로 검증합니다.
  3. **마이그레이션 복구 필수 조건**: DB 스키마 변경이나 데이터 삭제 설계는 **롤백(Rollback) 또는 복구(Recovery) 기준 없이는 절대 완료로 판정하지 않습니다**.
  4. **연결 문서**: `docs/architecture/{overview,api,data-model,auth-permissions}.md` 및 `docs/architecture/adr/`에 추적 가능한 설계 결정을 남깁니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  멀티 디바이스 세션 토큰 회전 구조와 DB 스키마 마이그레이션·롤백 전략을 설계하고 핵심 트레이드오프를 ADR 후보로 정리해줘
  ```

---

### 11) `design-ui` — 화면 흐름·6대 인터랙션 상태·접근성 설계 & UI/UX Pro Max 지능 검색

- **원본 런북 & 내장 도구**:
  - 런북: [`design-ui/SKILL.md`](../../.agents/skills/design-ui/SKILL.md)
  - UI/UX Pro Max BM25 검색 엔진: [`.agents/skills/design-ui/scripts/ui-ux-pro-max/scripts/search.py`](../../.agents/skills/design-ui/scripts/ui-ux-pro-max/scripts/search.py)
  - UI 검증 스크립트: [`.agents/skills/design-ui/scripts/verify.ps1`](../../.agents/skills/design-ui/scripts/verify.ps1)
- **언제 쓰나요?**
  - 사용자에게 보이는 화면, 내비게이션, 레이아웃, 반응형 동작, 접근성(WCAG), 디자인 시스템 정렬이 바뀌거나 구현 전 화면 상태를 명세해야 할 때 사용합니다.
- **핵심 워크플로우 & UI/UX Pro Max CLI 활용법**:
  1. **6대 필수 화면 상태 정의**: 정상 화면 하나만 그리지 않고 **`empty`(빈 상태), `loading`(로딩), `error`(오류/재시도), `success`(성공 피드백), `disabled`(비활성), `permission`(권한 미부여)** 6가지 상태를 빠짐없이 정의합니다.
  2. **기존 앱 관례 보존**: 주인님께서 전면 리디자인을 요청하지 않으셨다면 일반적인 랜딩 페이지 구성을 강요하지 않고 기존 앱의 디자인 토큰과 도메인 작업 속도를 최우선 보존합니다.
  3. **내장 UI/UX Pro Max 검색 CLI (2,000+ 디자인 패턴 DB)**: 스타일·타이포그래피·컬러 팔레트·차트·모션 가이드가 필요할 때 아래 로컬 Python 검색기를 즉시 실행합니다:
     ```powershell
     # 도메인별 검색 (product | style | typography | color | landing | chart | ux | gsap)
     python -B -X utf8 .agents/skills/design-ui/scripts/ui-ux-pro-max/scripts/search.py "fintech analytics dashboard" --domain style --stack flutter

     # 디자인 시스템 다이얼 생성 (variance / motion / density 1~10 조절)
     python -B -X utf8 .agents/skills/design-ui/scripts/ui-ux-pro-max/scripts/search.py "modern saas workspace" --design-system --variance 6 --motion 5 --density 7
     ```
- **복붙용 실전 프롬프트 예시**:
  ```text
  결제 수단 관리 화면의 empty/loading/error/disabled/permission 6대 상태와 키보드·스크린리더 접근성 흐름을 UI/UX Pro Max 패턴 참고해서 설계해줘
  ```

---

### 12) `implement-feature` — 기존 패턴·레퍼런스 준수 프로덕션 코드 구현 & 리팩터링

- **원본 런북 & 검증 스크립트**:
  - 런북: [`implement-feature/SKILL.md`](../../.agents/skills/implement-feature/SKILL.md)
  - 구현 검증 스크립트: [`.agents/skills/implement-feature/scripts/verify.ps1`](../../.agents/skills/implement-feature/scripts/verify.ps1)
- **언제 쓰나요?**
  - 제품·디자인·아키텍처 요구사항이 명확히 정리되어 실제 프로덕션 코드, 버그 수정, 리팩터링, 상태 관리, API 연동, 설정 변경을 작성할 때(`agy-worker` / `legion-worker`의 주력 실행 스킬) 사용합니다.
- **5대 핵심 구현 규율**:
  1. **6대 구현 유형 분류 & 최소 안전 범위**: 요청을 `feature`, `bugfix`, `refactor`, `config`, `dependency`, `ui-code`로 분류하고 요청 범위 밖의 불필요한 주변 리팩터링을 금지합니다.
  2. **`[Reference-First Policy]`**: 저장소 내 `reference/` 디렉터리가 존재하면 코딩 착수 전 반드시 레퍼런스의 핵심 설계와 기술 선택 근거를 먼저 파악합니다.
  3. **`refactor` 의무 리뷰 게이트**: 과업 유형이 `refactor`인 경우 변경 줄 수와 무관하게 최소 `first-reviewer` 단계를 거쳐 의도된 코드를 오판해 삭제하는 사고를 방지합니다.
  4. **기존 하드코딩 시크릿/기본값 `FORCE_ASK` 보호**: 기존 코드에서 하드코딩된 키·시크릿·기본값을 발견해도 임의 삭제하지 않고 반드시 주인님께 의도를 먼저 확인(`FORCE_ASK`)합니다.
  5. **베이스라인 테스트 무결성 & 전술 무전 동기화**: 기존 `tests/**` 어설션 약화를 절대 금지하며, `/agent-legion` 분대 작업 시 `legion_radio.py read --since`로 공유 인터페이스를 동기화한 뒤 완료 전 `.agents/skills/implement-feature/scripts/verify.ps1`을 실행합니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  확정된 스펙 카드에 맞춰 주문 부분 취소 API 핸들러와 상태 전이 로직을 기존 프로젝트 패턴대로 구현하고 검증까지 연결해줘
  ```

---

### 13) `verify-change` — 8대 검증 카테고리·5단계 포팅 대조 & 원시 증거 수집

- **원본 런북 & 검증 스크립트**:
  - 런북: [`verify-change/SKILL.md`](../../.agents/skills/verify-change/SKILL.md)
  - 검증 스크립트: [`.agents/skills/verify-change/scripts/verify.ps1`](../../.agents/skills/verify-change/scripts/verify.ps1)
- **언제 쓰나요?**
  - 기능 구현·버그 수정 후 단위/컴포넌트/통합/스냅샷 테스트를 작성·실행하거나, CI 실패 원인을 분류(Triage)하고 완료 선언을 위한 물리적 실행 증거(`exit_code == 0`)를 확보할 때 사용합니다.
- **핵심 검증 체계**:
  1. **8대 검증 유형 분류**: `unit`, `component`, `integration`, `visual`, `analysis`, `build`, `release`, `final-state` 중 가장 좁고 신뢰 가능한 명령부터 시작해 위험도에 따라 범위를 넓힙니다.
  2. **포팅·마이그레이션 5단계 의무 대조 (빌드 성공만으로 완료 선언 금지)**:
     - **(1) 구조 대조**: 원본 vs 이관본 파일/폴더 수 대조
     - **(2) 실제 호출 추적**: 프론트엔드 `fetch`/`axios` 호출 경로 추출 후 백엔드 엔드포인트와 교차 대조
     - **(3) 스토리지 방식 확인**: REST API / IndexedDB / localStorage / OPFS 실제 저장 위치 소스 확인
     - **(4) 외부 의존성 경계**: 원본 범위 밖 API를 외부 의존성으로 분리해 포팅 누락과 구분
     - **(5) 변경 파일 목록**: 의도적 변경 vs 비의도적 변경 분리 보고
  3. **Baseline Test Integrity & Evidence Scope Isolation**: 기존 `tests/**` 단언문 완화 적발 시 즉시 `REWORK REQUIRED`로 판정하며, 실행하지 못한 검증은 숨기지 않고 `SKIPPED_*` / `BLOCKED_ENVIRONMENT` 사유와 잔여 위험을 정직하게 기록합니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  방금 수정한 정산 계산 모듈의 경계값·오버플로 단위 테스트를 추가하고 전체 회귀 테스트와 verify.ps1 실행 증거를 보고해줘
  ```

---

### 14) `prepare-release` — 배포 준비도·서명·스모크 테스트·롤백 런북 점검 (실배포 분리)

- **원본 런북 & 검증 스크립트**:
  - 런북: [`prepare-release/SKILL.md`](../../.agents/skills/prepare-release/SKILL.md)
  - 릴리스 준비도 검증 스크립트: [`.agents/skills/prepare-release/scripts/verify.ps1`](../../.agents/skills/prepare-release/scripts/verify.ps1)
- **언제 쓰나요?**
  - 프로덕션 배포, 스토어 제출, 빌드 서명(Signing), 환경 설정 변경, 점진적 롤아웃/롤백 계획을 수립하고 승인 준비 상태를 점검할 때 사용합니다(항상 Tier 3 High-Risk 적용).
- **핵심 워크플로우 & 승인 경계 불변식**:
  1. **7대 릴리스 과업 분류**: `build`, `signing`, `deploy`, `rollout`, `rollback`, `monitoring`, `release-note`로 분류하고 `docs/operations/{release-checklist,rollback,monitoring}.md`와 정합성을 대조합니다.
  2. **롤백 & 스모크 테스트 선행 필수**: 롤백 조건/절차와 배포 직후 스모크 테스트·모니터링 기준이 확인되지 않으면 릴리스 준비 완료로 보고하지 않습니다.
  3. **실제 `push`/배포 권한 분리**: 이 스킬은 **배포 준비 검증**을 수행하며, 실제 `git push`, `firebase deploy`, `kubectl apply`, `fastlane` 등 프로덕션 반영 명령은 Ralph Loop 외부에서 주인님의 별도 명시 승인을 받아야만 실행됩니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  v2.5.0 프로덕션 릴리스 전에 필수 환경변수, 빌드 서명, 배포 직후 스모크 테스트 항목, 장애 시 5분 내 롤백 절차를 점검해줘
  ```

---

### 15) `operate-app` — 프로덕션 장애 트리아지·관찰/진단 분리 & 고객 피드백 루프

- **원본 런북 & 검증 스크립트**:
  - 런북: [`operate-app/SKILL.md`](../../.agents/skills/operate-app/SKILL.md)
  - 운영 문서 검증 스크립트: [`.agents/skills/operate-app/scripts/verify.ps1`](../../.agents/skills/operate-app/scripts/verify.ps1)
- **언제 쓰나요?**
  - 배포 후 프로덕션 알림(Alert), 에러 로그, 인시던트 대응, 고객 CS 문의, 사용자 피드백 루프를 분석하여 즉시 완화 조치와 제품/기술 후속 백로그로 정리할 때 사용합니다.
- **핵심 운영 규율**:
  1. **6대 운영 과업 분류**: `monitoring`, `incident`, `feedback`, `support`, `post-release`, `rollback`으로 분류하고 `docs/operations/{monitoring,incident-playbook,rollback}.md`를 참조합니다.
  2. **관찰된 사실(Observed Facts) vs 진단/가설(Diagnosis/Hypotheses) 엄격 분리**: 타임스탬프와 원시 로그로 확인된 사실과 아직 검증되지 않은 원인 추정치를 절대 섞어 확정처럼 보고하지 않습니다.
  3. **체계적 후속 스킬 핸드오프**: 분류 결과에 따라 제품 범위 조정은 `plan-product`, UX 혼선은 `design-ui`, API/데이터 구조 결함은 `plan-architecture`, 코드 핫픽스는 `implement-feature` + `verify-change`, 긴급 롤백/프로덕션 설정 변경은 `prepare-release`(Tier 3)로 정확히 인계합니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  다음 프로덕션 504 게이트웨이 타임아웃 로그를 바탕으로 [확인된 운영 사실 / 원인 가설 / 사용자 영향도 / 즉시 완화책 / 핫픽스·롤백 인계안]을 정리해줘
  ```

---

## 5. Part 4 — 품질 감사·시각 검증·클린 코드·시각 논문·AI 도구/MCP/프롬프트 프랙탈 스킬 심층 가이드 (16~22번)

---

### 16) `code-reviewer` — Zero Finding Quota & 4요소 결함 입증 기반 엘리트 코드 리뷰 (10개 프랙탈 모듈)

- **원본 런북**: [`code-reviewer/SKILL.md`](../../.agents/skills/code-reviewer/SKILL.md)
- **언제 쓰나요?**
  - 보안 취약점(인젝션, SSRF, 권한 우회, 시크릿 노출), 동시성 레이스 컨디션, 성능/쿼리 병목, 인프라 설정 오류를 교차 모델(`Model="pro"`) 적대적 시각으로 정밀 감사할 때 사용합니다.
- **테르키르도 3대 리뷰 헌법**:
  1. **Zero Finding Quota (의무 결함 할당량 폐지)**: 코드가 요구사항과 안전 경계를 깔끔히 충족하면 억지 트집 없이 `PASS` / `ARCHITECTURALLY ACCEPTABLE`을 발행하는 것이 100% 성공입니다.
  2. **4-Element Defect Contract (4요소 결함 입증 의무)**: `REWORK REQUIRED`를 유발하는 모든 `P1`/`P2` 결함은 반드시 **(1) 위반된 계약/요구사항 + (2) 구체적 트리거 입력/상태 + (3) 현재 코드 파일·라인 근거 + (4) 실질적 피해/보안·장애 파급효과** 4가지를 모두 입증해야 합니다(미입증 가설·스타일 취향은 `P3` 이하).
  3. **Baseline Test Integrity 감사**: `tests/**` diff를 전수 대조해 기존 테스트 삭제·스킵·어설션 약화 시 즉시 `P1` 결함으로 차단합니다.
- **내장 10개 프랙탈 지식 모듈 (`sub-skills/*.md`)**:
  1. [`ai-powered-code-analysis.md`](../../.agents/skills/code-reviewer/sub-skills/ai-powered-code-analysis.md) — AI 보조 정적·의미론적 결함 탐지
  2. [`modern-static-analysis-tools.md`](../../.agents/skills/code-reviewer/sub-skills/modern-static-analysis-tools.md) — 언어별 정적 분석기·린터 통합
  3. [`security-code-review.md`](../../.agents/skills/code-reviewer/sub-skills/security-code-review.md) — OWASP·인증·시크릿·경로/명령 인젝션 감사
  4. [`performance-scalability-analysis.md`](../../.agents/skills/code-reviewer/sub-skills/performance-scalability-analysis.md) — N+1 쿼리, 락 경합, 메모리/레이턴시 병목 분석
  5. [`configuration-infrastructure-review.md`](../../.agents/skills/code-reviewer/sub-skills/configuration-infrastructure-review.md) — 환경 설정·컨테이너·배포 매니페스트 감사
  6. [`modern-development-practices.md`](../../.agents/skills/code-reviewer/sub-skills/modern-development-practices.md) — 에러 복원력·관측성·테스트 가능성 검토
  7. [`code-quality-maintainability.md`](../../.agents/skills/code-reviewer/sub-skills/code-quality-maintainability.md) — 결합도·응집도·기술 부채 평가
  8. [`team-collaboration-process.md`](../../.agents/skills/code-reviewer/sub-skills/team-collaboration-process.md) — 건설적 리뷰 피드백 및 PR 승인 프로토콜
  9. [`language-specific-expertise.md`](../../.agents/skills/code-reviewer/sub-skills/language-specific-expertise.md) — Python/TS/Dart/C#/Go/Rust 언어별 함정 점검
  10. [`integration-automation.md`](../../.agents/skills/code-reviewer/sub-skills/integration-automation.md) — CI 품질 게이트 자동화 연동
- **복붙용 실전 프롬프트 예시**:
  ```text
  4요소 결함 입증 계약 기준으로 이번 PR에서 동시성 레이스 컨디션, 경로 탈출, 예외 삼킴 문제가 있는지 적대적 코드 리뷰를 수행해줘
  ```

---

### 17) `ui-visual-validator` — 렌더링 증거 전용 적대적 UI 시각·접근성 검증 (8개 프랙탈 모듈)

- **원본 런북**: [`ui-visual-validator/SKILL.md`](../../.agents/skills/ui-visual-validator/SKILL.md)
- **언제 쓰나요?**
  - UI 코드 수정 후 실제 캡처된 스크린샷·뷰포트 렌더링 이미지를 바탕으로 레이아웃 깨짐, 텍스트 잘림(Overflow), 디자인 토큰 불일치, 다크모드/명암비 접근성 결함을 적대적으로 검수할 때 사용합니다.
- **핵심 적대적 검증 원칙**:
  - **기본 가정(Default Assumption)**: *"시각적 증거로 명확히 입증되기 전까지 UI 수정 목표는 아직 달성되지 않았다"*고 가정합니다.
  - **코드 힌트 배제 & 순수 렌더링 증거주의**: 소스 코드의 CSS/위젯 속성만 보고 "잘 보일 것이다"라고 추측하지 않고, 오직 실제 렌더링된 시각 결과물만으로 판정합니다.
- **내장 8개 프랙탈 지식 모듈 (`sub-skills/*.md`)**:
  1. [`visual-analysis-mastery.md`](../../.agents/skills/ui-visual-validator/sub-skills/visual-analysis-mastery.md) — 계층·정렬·여백·시각적 밀도 정밀 판독
  2. [`modern-visual-testing-tools.md`](../../.agents/skills/ui-visual-validator/sub-skills/modern-visual-testing-tools.md) — 골든 테스트·스냅샷 회귀 도구 활용
  3. [`design-system-validation.md`](../../.agents/skills/ui-visual-validator/sub-skills/design-system-validation.md) — 컬러·타이포·간격 디자인 토큰 일치성 대조
  4. [`accessibility-visual-verification.md`](../../.agents/skills/ui-visual-validator/sub-skills/accessibility-visual-verification.md) — WCAG 명암비, 포커스 링, 터치 타겟 크기 검증
  5. [`cross-platform-visual-consistency.md`](../../.agents/skills/ui-visual-validator/sub-skills/cross-platform-visual-consistency.md) — 모바일/태블릿/데스크톱 반응형 일관성 검증
  6. [`automated-visual-testing-integration.md`](../../.agents/skills/ui-visual-validator/sub-skills/automated-visual-testing-integration.md) — CI 시각 회귀 파이프라인 통합
  7. [`manual-visual-inspection-techniques.md`](../../.agents/skills/ui-visual-validator/sub-skills/manual-visual-inspection-techniques.md) — 엣지 케이스(긴 다국어 문자열, 빈 데이터) 수동 검수 기법
  8. [`visual-quality-assurance.md`](../../.agents/skills/ui-visual-validator/sub-skills/visual-quality-assurance.md) — 출시 전 최종 시각 QA 합격 체크리스트
- **복붙용 실전 프롬프트 예시**:
  ```text
  첨부한 수정 전/후 다크모드·모바일 뷰포트 스크린샷을 비교해서 정렬 어긋남, 텍스트 잘림, 명암비 미달 요소를 엄격하게 검수해줘
  ```

---

### 18) `clean-code` — 실용주의 클린 코드 규율 & 편집 전후 의무 체크리스트 (5개 프랙탈 모듈)

- **원본 런북**: [`clean-code/SKILL.md`](../../.agents/skills/clean-code/SKILL.md)
- **언제 쓰나요?**
  - 과도한 추상화, 1줄짜리 불필요 헬퍼, 장황한 자명 주석, 깊은 중첩 조건문을 걷어내고 직관적이며 유지보수하기 쉬운 코드로 다듬을 때(또한 모든 코드 작성 시 기본 코딩 스탠다드로) 적용됩니다.
- **핵심 규율**:
  1. **5대 원칙**: **SRP**(단일 책임), **DRY**(중복 제거), **KISS**(가장 단순한 해법), **YAGNI**(미사용 추측성 기능 금지), **Boy Scout**(허용 범위 내 접촉 코드 정돈 — 단, 무관한 기존 주석/독스트링 임의 삭제 금지).
  2. **함수·구조 수칙**: 얼리 리턴(Guard Clauses, 중첩 최대 2단계), 의도를 드러내는 명명(설명 주석이 필요하면 심볼명을 개명), 인자 0~3개 지향, 매직 넘버 상수화.
  3. **파일 편집 전 4대 영향 질문**: (1) 누가 이 파일을 import하는가? (2) 이 파일은 무엇을 import하는가? (3) 어떤 테스트가 커버하는가?(베이스라인 테스트 약화 금지) (4) 공유 컴포넌트인가?
  4. **완료 선언 전 5점 자가점검**: `Goal met?` · `Files edited within allowed_files?` · `Code works (exit_code == 0)?` · `No static/test errors?` · `Baseline tests untouched?`
- **내장 5개 프랙탈 지식 모듈 (`sub-skills/*.md`)**:
  1. [`agent-script-mapping.md`](../../.agents/skills/clean-code/sub-skills/agent-script-mapping.md) — 역할·스킬별 검증 스크립트 매핑
  2. [`script-output-handling-read-summarize-ask.md`](../../.agents/skills/clean-code/sub-skills/script-output-handling-read-summarize-ask.md) — 검증 출력 판독·요약·질문 프로토콜
  3. [`errors-found-x-items.md`](../../.agents/skills/clean-code/sub-skills/errors-found-x-items.md) — 에러 항목 구조화 보고 규격
  4. [`warnings-y-items.md`](../../.agents/skills/clean-code/sub-skills/warnings-y-items.md) — 경고 항목 트리아지 규격
  5. [`passed-z-items.md`](../../.agents/skills/clean-code/sub-skills/passed-z-items.md) — 통과 항목 원시 증거 보고 규격
- **복붙용 실전 프롬프트 예시**:
  ```text
  src/services/order_processor.py의 깊은 중첩 조건문과 불필요한 추상화 래퍼를 얼리 리턴과 단일 책임 함수로 간결하게 정리해줘
  ```

---

### 19) `cluedoc` — `.cluedoc/` 상호 연결 시각적 아키텍처 논문 트리 (`auto_sync: false` Opt-In)

- **원본 런북**: [`cluedoc/SKILL.md`](../../.agents/skills/cluedoc/SKILL.md)
- **언제 쓰나요?**
  - 복잡한 저장소를 코드 디렉터리 구조가 아닌 **시스템 기능(Capability) 계층 트리** 기준의 시각적 논문(`.cluedoc/<feature>/README.md`)들로 문서화하고 싶을 때 **주인님의 명시적 요청(`/cluedoc init` 등)**으로 실행합니다.
- **테르키르도 거버넌스 & 고유 논문 규격**:
  1. **`auto_sync: false` Opt-In 전용 & SSOT 무침범**: 일반 코드 수정 후 무단으로 `.cluedoc/`을 생성·갱신하지 않으며, `/cluedoc init` 실행 시에도 `AGENTS.md`·`GEMINI.md` 등 SSOT 파일에 동기화 트리거를 자동 주입하지 않습니다.
  2. **본문 코드 심볼 금지 & YAML `sources` 앵커링**: 논문 본문(Prose)에는 코드 스니펫, 함수/클래스 심볼명, 파일 경로, 줄 번호를 일절 적지 않고 도메인 개념어와 다이어그램으로만 설명하며, 실제 구현 파일/폴더 경로는 오직 YAML 프론트매터 `sources:` 리스트에만 기록해 리팩터링 내구성을 확보합니다.
  3. **고정 6섹션 시각 논문 구조**: YAML 프론트매터(`title`, `sources`) + **(1) Hero visual(Mermaid/ASCII 필수)** → **(2) Abstract** → **(3) Introduction** → **(4) Related Work(실존 논문 상대경로 링크 그래프)** → **(5) Description(다이어그램 중심)** → **(6) Conclusion**.
  4. **자동 Reading Guide 부록**: 저장소에 이미 `.cluedoc/` 논문들이 존재할 때 주인님께서 `"X 기능은 어떻게 동작해?"`라고 질문하시면, 답변 끝에 가장 먼저 읽을 관련 논문 1~4편을 **Reading Guide**로 안내해 드립니다.
- **복붙용 실전 프롬프트 예시**:
  ```text
  /cluedoc init으로 현재 저장소의 최상위 핵심 기능들을 .cluedoc/ 2계층 시각 아키텍처 논문 트리로 생성해줘
  ```

---

### 20) `agent-tool-builder` — 환각 없는 AI 에이전트 도구 스키마·설명문·에러 계약 설계 (6개 프랙탈 모듈)

- **원본 런북**: [`agent-tool-builder/SKILL.md`](../../.agents/skills/agent-tool-builder/SKILL.md)
- **언제 쓰나요?**
  - LLM 에이전트가 호출할 Function Calling 도구, 커스텀 플러그인 도구, 또는 CLI JSON 인터페이스를 새로 설계하거나 에이전트의 도구 오용·무한 재시도를 교정할 때 사용합니다.
- **핵심 설계 철학**:
  - **"도구 설명문(Description)이 도구 구현 코드보다 더 중요하다"**: LLM은 도구의 내부 코드를 볼 수 없고 오직 스키마와 설명문만 봅니다. 언제 써야 하는지/언제 쓰면 안 되는지, 인자 포맷·단위·제약 조건을 설명문에 명시합니다.
  - **엄격한 JSON Schema & 자가 교정형 에러(Self-Correcting Errors)**: `additionalProperties: false`, 명확한 `enum`/패턴 제약, 침묵 실패(Silent Failure) 배제, 그리고 실패 시 에이전트가 다음 턴에 스스로 인자를 고칠 수 있는 구체적 복구 힌트 에러 메시지를 강제합니다.
- **내장 6개 프랙탈 지식 모듈 (`sub-skills/*.md`)**:
  1. [`tool-schema-design.md`](../../.agents/skills/agent-tool-builder/sub-skills/tool-schema-design.md) — LLM 친화적 JSON Schema 제약 조건 설계
  2. [`tool-with-input-examples.md`](../../.agents/skills/agent-tool-builder/sub-skills/tool-with-input-examples.md) — 모호성을 없애는 입력 예시 내장 기법
  3. [`tool-error-handling.md`](../../.agents/skills/agent-tool-builder/sub-skills/tool-error-handling.md) — 에이전트 자가 복구 유도형 에러 응답 설계
  4. [`vague-descriptions.md`](../../.agents/skills/agent-tool-builder/sub-skills/vague-descriptions.md) — 안티패턴: 모호한 도구 설명문 교정 사례
  5. [`silent-failures.md`](../../.agents/skills/agent-tool-builder/sub-skills/silent-failures.md) — 안티패턴: 빈 응답/침묵 실패 방지
  6. [`too-many-tools.md`](../../.agents/skills/agent-tool-builder/sub-skills/too-many-tools.md) — 안티패턴: 도구 과밀화 통합 및 네임스페이스 분리
- **복붙용 실전 프롬프트 예시**:
  ```text
  AI 에이전트가 환각 없이 안전하게 호출할 수 있도록 재고 예약·취소 도구의 JSON Schema, 사용 경계 설명문, 자가 교정 에러 응답을 설계해줘
  ```

---

### 21) `mcp-builder` — 표준 Model Context Protocol(MCP) 서버 아키텍처 & 보안 구축 (15개 프랙탈 모듈)

- **원본 런북**: [`mcp-builder/SKILL.md`](../../.agents/skills/mcp-builder/SKILL.md)
- **언제 쓰나요?**
  - Antigravity CLI(`mcp_config.json` `0600` 권한 규격 및 64자 도구 프리픽스 예산 호환)나 표준 MCP 호스트에 연결할 로컬 `stdio` 또는 Streamable HTTP MCP 서버를 설계·구현·테스트할 때 사용합니다.
- **내장 15개 프랙탈 지식 모듈 (`sub-skills/*.md`)**:
  1. [`what-is-mcp.md`](../../.agents/skills/mcp-builder/sub-skills/what-is-mcp.md) — MCP 표준 아키텍처와 호스트-클라이언트-서버 역할
  2. [`core-concepts.md`](../../.agents/skills/mcp-builder/sub-skills/core-concepts.md) — Tools, Resources, Prompts 3대 프리미티브 분리 기준
  3. [`project-structure.md`](../../.agents/skills/mcp-builder/sub-skills/project-structure.md) — 유지보수 가능한 MCP 서버 디렉터리 템플릿
  4. [`transport-types.md`](../../.agents/skills/mcp-builder/sub-skills/transport-types.md) — `stdio` 및 Streamable HTTP 전송 계층 구현
  5. [`good-tool-design.md`](../../.agents/skills/mcp-builder/sub-skills/good-tool-design.md) — 멱등성·원자성·최소 권한 MCP 도구 설계
  6. [`input-schema-design.md`](../../.agents/skills/mcp-builder/sub-skills/input-schema-design.md) — MCP 도구 입력 JSON Schema 표준
  7. [`resource-types.md`](../../.agents/skills/mcp-builder/sub-skills/resource-types.md) — 텍스트·바이너리 MCP 리소스 노출 패턴
  8. [`uri-patterns.md`](../../.agents/skills/mcp-builder/sub-skills/uri-patterns.md) — 커스텀 리소스 URI 템플릿 및 경로 탈출 방지
  9. [`error-types.md`](../../.agents/skills/mcp-builder/sub-skills/error-types.md) — JSON-RPC 에러 코드 vs `isError: true` 도구 레벨 에러 구분
  10. [`best-practices.md`](../../.agents/skills/mcp-builder/sub-skills/best-practices.md) — 로깅(`stderr` 전용 — `stdout` 오염 금지), 타임아웃, 페이로드 상한
  11. [`supported-types.md`](../../.agents/skills/mcp-builder/sub-skills/supported-types.md) — 텍스트·이미지·임베디드 리소스 콘텐츠 타입 처리
  12. [`input-validation.md`](../../.agents/skills/mcp-builder/sub-skills/input-validation.md) — 런타임 스키마 검증 및 인젝션/SSRF 방어
  13. [`api-keys.md`](../../.agents/skills/mcp-builder/sub-skills/api-keys.md) — API 키·시크릿 환경변수 격리 및 로그 레닥션
  14. [`claude-desktop-config.md`](../../.agents/skills/mcp-builder/sub-skills/claude-desktop-config.md) — MCP 호스트 설정 JSON 등록 규격
  15. [`test-categories.md`](../../.agents/skills/mcp-builder/sub-skills/test-categories.md) — MCP 프로토콜·스키마·에러·보안 단위 테스트 전략
- **복붙용 실전 프롬프트 예시**:
  ```text
  로컬 SQLite 데이터베이스를 읽기 전용 쿼리와 스키마 리소스로 안전하게 노출하는 Python stdio MCP 서버와 단위 테스트를 구현해줘
  ```

---

### 22) `prompt-engineering-patterns` — 프로덕션 프롬프트 아키텍처 & `optimize-prompt.py` (12개 프랙탈 모듈)

- **원본 런북 & 내장 스크립트**:
  - 런북: [`prompt-engineering-patterns/SKILL.md`](../../.agents/skills/prompt-engineering-patterns/SKILL.md)
  - 프롬프트 최적화 스크립트: [`.agents/skills/prompt-engineering-patterns/scripts/optimize-prompt.py`](../../.agents/skills/prompt-engineering-patterns/scripts/optimize-prompt.py)
- **언제 쓰나요?**
  - 프로덕션 LLM 파이프라인의 시스템 프롬프트 설계, 지시 계층화(Instruction Hierarchy), 동적 Few-Shot 선택, RAG 컨텍스트 결합, 출력 스키마 검증 복구, 토큰/레이턴시 절감이 필요할 때 사용합니다.
- **내장 12개 프랙탈 지식 모듈 (`sub-skills/*.md`)**:
  1. [`1-few-shot-learning.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/1-few-shot-learning.md) — 경계 사례 중심 Few-Shot 예시 구성 및 동적 선택
  2. [`2-chain-of-thought-prompting.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/2-chain-of-thought-prompting.md) — 구조화된 단계별 추론 유도 및 최종 출력 분리
  3. [`3-prompt-optimization.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/3-prompt-optimization.md) — 평가셋·루브릭 기반 정량적 프롬프트 튜닝
  4. [`4-template-systems.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/4-template-systems.md) — 변수 보간·버전 관리 가능한 프롬프트 템플릿 아키텍처
  5. [`5-system-prompt-design.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/5-system-prompt-design.md) — 역할·불변 제약·출력 계약 중심 시스템 프롬프트 설계
  6. [`progressive-disclosure.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/progressive-disclosure.md) — 컨텍스트 예산을 아끼는 점진적 지시 노출 패턴
  7. [`instruction-hierarchy.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/instruction-hierarchy.md) — 시스템 > 개발자 > 사용자 입력 간 프롬프트 인젝션 방어 계층
  8. [`error-recovery.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/error-recovery.md) — 파싱 실패·불완전 JSON 자동 재시도 복구 프롬프트
  9. [`with-rag-systems.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/with-rag-systems.md) — 검색 근거 인용 강제 및 컨텍스트 외 환각 억제
  10. [`with-validation.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/with-validation.md) — 스키마 검증기와 결합된 결정론적 출력 보장
  11. [`token-efficiency.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/token-efficiency.md) — 의미 손실 없는 프롬프트 압축 및 KV 프리픽스 캐시 정렬
  12. [`latency-reduction.md`](../../.agents/skills/prompt-engineering-patterns/sub-skills/latency-reduction.md) — TTFT 및 출력 길이 제어 기반 응답 지연 단축
- **복붙용 실전 프롬프트 예시**:
  ```text
  고객 CS 티켓 분류용 시스템 프롬프트에 인젝션 방어 계층, 경계 사례 Few-Shot, 엄격 JSON 스키마 검증 복구 패턴을 적용해 최적화해줘
  ```

---

## 6. Part 5 — 상황별 실전 워크플로우 조합 레시피 (6대 대표 시나리오: A~F)

### 시나리오 A: 아이디어 하나에서 시작해 무결점 프로덕션 기능 완성하기 (정석 코스)
1. **기획 고정 (`ultimate-make`)**:
   ```text
   /ultimate-make 실시간 알림 센터와 읽음 동기화 시스템을 기획해줘
   ```
2. **스펙 검토 후 결재**: 테르키르도가 Phase 1~4(`validate_spec_lock.py` 통과) 후 1페이지 요약을 보고하면 내용 확인 후 입력:
   ```text
   승인
   ```
3. **자동 구현 & 교차 심판 (`terukirdo-roles` + `implement-feature` + `verify-change`)**:
   - 승인 즉시 `agy-worker` 구현 → `first-reviewer`(`pro`) → `tech-expert`(`pro`) → `UFC`(`flash`) → `FAC`(`flash`)가 원시 테스트·Git diff를 검증하여 `APPROVED FOR COMMIT ONLY` 상태로 대령합니다.

### 시나리오 B: 대규모 백로그 4~8개를 무인 병렬 군단으로 단숨에 돌파하기
1. 스펙이 확정된 다중 모듈 과업에 대해 **`/agent-legion`** 발동:
   ```text
   /agent-legion docs/specs/20261220_platform_v2.spec.md의 Card 1~Card 5를 비충돌 파티션으로 나눠 병렬 구현하고 전체 통합 테스트까지 완료해줘
   ```

### 시나리오 C: 중요 커밋 직전, 이종(Heterologous) 3대 AI 교차 적대적 감사 돌리기
Gemini/Claude 세션에서 구현을 마친 뒤, 다른 모델 계보(OpenAI Codex GPT & Qwen4-Max)로 독립 교차 감사를 추가 수행할 때:
```text
# Step 0: first-reviewer / tech-expert 로컬 트랜스크립트 바인딩 시 슬래시 없이 단일 명령 병렬 교차 리뷰
# (인메모리 bounded <= 96 KiB diff, stdin=PIPE zero temp files, codex+coral 병렬, SARIF v2.1.0 §3.27.17 중복 제거)
python -B -X utf8 scripts/harness/multi_engine_review.py review --uncommitted --json

# Step 1: OpenAI Codex GPT 엔진으로 미커밋 diff 적대적 리뷰
/codex review --uncommitted

# Step 2: Qwen4-Max 프론티어 엔진으로 4요소 스키마 기반 2차 교차 리뷰
/hermes review --uncommitted --preset qwen
```

### 시나리오 D: 클라우드 쿼터를 아끼면서 로컬 듀얼 GPU(`llama-server`)로 반복 리팩터링/진단하기
로컬 `http://127.0.0.1:8899/v1`에 `Offrail-27B-12G`(`12g`) 또는 `Qwen3.8-27B-IQ4_XS`(`iq4`)가 떠 있을 때:
```text
# 1) (선택) 슬래시 없이 로컬 GPU 서버 연결 상태만 0토큰으로 즉시 확인
"hermes_worker.py preflight --check-local --preset 12g 실행해서 로컬 서버 상태 확인해줘"

# 2) 로컬 듀얼 GPU 워커에 리팩터링 또는 코드 리뷰 위임 (클라우드 쿼터 소모 0!)
/hermes --preset 12g src/legacy/exporter.py만 클린 코드로 리팩터링해줘
/hermes review --uncommitted --preset iq4
```

### 시나리오 E: 릴리스 직전 최종 점검 및 배포 후 운영 대응
```text
# 배포 전 체크리스트 & 롤백 준비도 점검 (prepare-release 자동 발동)
"v3.0.0 배포 전 환경변수, 마이그레이션 순서, 스모크 테스트, 롤백 절차를 최종 점검해줘"

# 배포 후 이상 징후 발생 시 트리아지 (operate-app 자동 발동)
"배포 직후 결제 웹훅 지연 알림이 떴는데, 이 로그를 분석해서 즉시 완화책과 롤백 기준을 정리해줘"
```

### 시나리오 F: CoralBricks 무제한 `--preset coral` (`--reasoning max` 기본) 고속 초안·0차 레드팀 리뷰 × Gemini `pro`/`flash` 최종 관제 하이브리드 워크플로우
주인님의 `$9.99/월` 무제한 토큰 CoralBricks 프로필(`uc790-ub3d9-01-ud300` / `deepseek-v4.1-flash-abliterated-value`, 기본 최대 추론 `--reasoning max`)에 다회차 초안 작성과 0차 적대적 리뷰를 마음껏 부담 없이 맡기면서, 최종 품질과 안전은 Gemini 교차 심판(`pro`)과 물리 관제(`flash`)로 철벽 방어하는 초고효율 하이브리드 코스입니다(`provider_coralbricks_concurrency_1.klock`이 모든 CoralBricks 호출을 `Concurrency = 1` FIFO로 자동 직렬화하므로 `429` 동시성 충돌 걱정이 없습니다). 고추론 `--reasoning max` 경로는 `SPEC-20261224-HERMES-TELEMETRY-TUNING`으로 `exec workspace-write` `600s` wall / `300s` idle / `48` max turns(`resume workspace-write` `480s`/`300s`, `review`·`read-only` `360s`/`240s`)가 자동 스케일링되며, 깨끗한 무결성의 `408`/`504`/`502`/`422` 중단 시에도 `stderr` 세션 ID 폴백으로 `<session_key>.json`이 보존되어 웜 `resume --session <slug>`로 즉시 이어서 작업할 수 있습니다:
```text
# Step 1: 무제한 토큰 CoralBricks 프리셋으로 보일러플레이트/초안 구현 및 최대 3라운드 다듬기 (Gemini 구현 쿼터 절약! 고추론 600s/300s/48t 자동 스케일링)
/hermes --preset coral src/analytics/aggregator.py와 tests/test_aggregator.py만 수정해서 시간대별 집계 엔진 초안을 구현해줘

# Step 2: 무제한 토큰 CoralBricks 프리셋으로 0차 4요소 스키마 기반 자체 레드팀 diff 리뷰 (CRLF 청정 · 비추적 신규 파일 포함 --uncommitted)
/hermes review --uncommitted --preset coral

# Step 3: 테르키르도 정규 교차 모델 검증 게이트로 최종 품질 확정 (Gemini Hydrogen Tiered XHigh [pro] + High [flash])
"방금 작성된 집계 엔진 변경분을 first-reviewer, tech-expert, universal-final-controller, final-approach-control 정식 검증 루프로 태워서 커밋 가능 판정까지 완료해줘"
```
- **복구 & 리뷰 연속성**: `stdout` `stream-json` 최종 `"result"` 프레임 전에 `408`/`504`/`502`/`422`로 멈춰도 `stderr`의 `Session:`/`session_id:` 배너로 세션 ID를 회수해 `<session_key>.json`이 저장되므로, 중단된 작업은 `/hermes`로 웜 `resume --session <slug>` 한 번으로 이어서 완료할 수 있습니다(`403`/무결성/범위 밖 쓰기/`T12`/인증 위반 시에는 저장되지 않음). 또한 `review --uncommitted`는 `--ignore-cr-at-eol`로 Windows `CRLF` 잡음을 제거하고 코드/테스트 우선 정렬된 비추적 신규 파일(`<= 96 KiB`)까지 포함합니다.
