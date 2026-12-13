# Multi-Engine Dispatch, CLI v1.5.29 (v1.5.28 / v1.5.23 / v1.5.20 / v1.5.16 / v1.5.12 Baseline) Primitives & Python SDK v0.1.24 Reference

이 문서는 `AGENTS.md`(인라인 24,000B 한도 및 템플릿 20,000B 예산 이하로 압축된 최상위 프로젝트 하네스 지침)와 `Terukirdo_Protocol_v6.0.md`를 보완하는 **멀티 엔진 디스패치, Antigravity CLI `v1.5.29` (`v1.5.28` · `v1.5.23` · `v1.5.20` · `v1.5.16` · `v1.5.12` 하위 호환) 운영 프리미티브, Fail-Closed 4계층 훅 보안 방패, 이중 모드 `StopHookResult`, `google-antigravity` Python SDK `v0.1.24` 상호운용, 및 매니페스트 차분 동기화(`sync_harness.py`)** 상세 기술 레퍼런스다. (`KERNEL_MIRROR_DIRS`에 포함되어 파생 프로젝트로 1:1 동기화된다.)

---

## 1. Antigravity CLI `v1.5.29` 라이브 20종 카탈로그 및 하위 호환 상수 체계

`2026-12-01` 서버 측 카탈로그 정리가 `2026-12-03` 출시된 **Antigravity CLI `v1.5.23`**부터 `2026-12-12` 출시된 **Antigravity CLI `v1.5.28` · `v1.5.29`** 라이브 `agy models`까지 100% 동일하게 유지됨에 따라, `scripts/harness/validate_harness.py`는 역사적 상수(`GEMINI_CLI_CATALOG_MODELS` [v1.5.7, 14종] · `GEMINI_CLI_V1512_CATALOG_MODELS` [v1.5.12, 20종] · `AGY_CLI_V1516_CATALOG_MODELS` [v1.5.16, 27종] · `AGY_CLI_V1520_CATALOG_MODELS` [v1.5.20, 20종] · `AGY_CLI_V1523_CATALOG_MODELS` [v1.5.23, 20종 `frozenset`])를 그대로 보존하면서 불변 `frozenset` 기반 **`AGY_CLI_V1528_CATALOG_MODELS` 및 `AGY_CLI_V1529_CATALOG_MODELS` (총 20종 = Gemini 4 14종 + Claude 5.5 6종)**를 정의한다.

1. **Gemini 4 Carbon (3 slugs — 활성)**:
   - `gemini-4-carbon-low` · `gemini-4-carbon-medium` · `gemini-4-carbon-high`
   - 플래그십 장문 추론, 최고 난이도 엔터프라이즈 아키텍처 설계(`UltimateMake`), 보안·동시성 핵심 코어 합성.
2. **Gemini 4 Neon (4 slugs — `2026-11-18` 출시, 활성)**:
   - `gemini-4-neon-low` · `gemini-4-neon-medium` · `gemini-4-neon-high` · `gemini-4-neon-xhigh`
   - `Gemini 4 Carbon`에서 직접 파생되어 `Carbon`과 `Hydrogen` 사이의 스위트 스팟에 포지셔닝된 밸런스드 프론티어 코딩·엔터프라이즈 주력기. Artificial Analysis Coding Agent Index **#1 (`58.6`)**, 약 `84` tok/s P50 처리량, 기본 `high` 티어 기준 `Carbon` 대비 과업당 약 `32%` 비용 절감, 1M 통합 멀티모달 컨텍스트(하네스 활성 표면 512K) 지원.
3. **Orchestrator (3 slugs — 전원 활성 + `--effort` / `thinkingLevel` 제어)**:
   - `gemini-pro-orchestrator` (`Orchestrator (Carbon)` — `Carbon` 플래너 ↔ `Hydrogen` 고속 실행기 양방향 라우팅, 약 24% 쿼터 절감)
   - `gemini-pro-orchestrator-neon` (`Orchestrator (Neon)` — `Neon` 플래너/리뷰어 ↔ `Hydrogen` 고속 실행기 양방향 라우팅 및 궤적 중 자동 복구)
   - `gemini-pro-orchestrator-argon` (`Orchestrator (Argon)` — `Argon` 플래너 ↔ `Hydrogen` 고속 실행기 양방향 라우팅)
   - CLI `v1.5.16+` 로컬 `--effort` 및 CLI `v1.5.25`–`v1.5.29` 확장 `--effort none|low|medium|high|xhigh|max`(기본 `high`), `v1.5.28` Gemini Enterprise·Vertex AI·ADC 동적 `Orchestrator` 플래너/실행기 해석, 및 `v1.5.20`–`v1.5.29` `customModels`·`gemini-api://...` URL의 `--effort` / `thinkingLevel` (`xhigh`, `max`) Gemini Developer API 요청 코덱 직접 매핑 지원.
4. **Gemini 4 Hydrogen (4 slugs — 활성)**:
   - `gemini-4-hydrogen-low` · `gemini-4-hydrogen-medium` · `gemini-4-hydrogen-high` · `gemini-4-hydrogen-xhigh`
   - 1M 컨텍스트 초고속 데일리 에이전틱 실행 및 `xhigh` 심층 추론 티어.
5. **External Claude 5.5 Frontier Models (6 slugs — 활성, `AGY_CLI_V1529_EXTERNAL_MODELS` == `AGY_CLI_V1528_EXTERNAL_MODELS` == `AGY_CLI_V1523_EXTERNAL_MODELS`)**:
   - `claude-opus-5-5-low` · `claude-opus-5-5-medium` · `claude-opus-5-5-high`
   - `claude-sonnet-5-5-low` · `claude-sonnet-5-5-medium` · `claude-sonnet-5-5-high`
6. **단독 CLI 카탈로그 정리 7슬러그 (`AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS` == `AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS`) vs 서브에이전트 Wire Tier (`#2194`)**:
   - 단독 `gemini-4-argon-low|medium|high`, `gemini-3.8-flash-low|medium|high`, `gpt-oss-120b-medium` 7종은 단독 CLI(`--model` / `swarm`) 카탈로그에서 정리되었으나(`0` overlap), **`gemini-pro-orchestrator-argon`과 내장 서브에이전트 4종 티어 Enum(`VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}`, Issue `#2194`)은 100% 활성 유지**된다:
     - `Model="inherit"` → 부모 세션의 정확한 모델 슬러그 무손실 상속
     - `Model="pro"` → **Gemini 4 Hydrogen Tiered XHigh** (`gemini-4-hydrogen-tiered-xhigh` — 구 Argon 단독 슬러그 퇴역 이후 활성 교차 심판 엔진)
     - `Model="flash"` → **Gemini 4 Hydrogen Tiered High** (`gemini-4-hydrogen-tiered-high` — 구 3.8 Flash 단독 슬러그 퇴역 이후 활성 물리/Git 관제 엔진)
     - `Model="flash_lite"` → **Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite` — 초경량 보조 서브태스크 엔진)

---

## 2. Zero-Tax 2계층 모델 명세 계약 & 4-Layer 런타임 물리 방패

### Layer 1 — 내장 `TypeName="self"` 캐리어 · 9인 페르소나 엔진 (`.agents/skills/terukirdo-roles/`)
- **Issue `#1890` 롤백 이후에도 유지되는 KV-Cache & Anti-Abuse 방패**: `2026-11-30` Google 서버 측 `agentScript=true` `4.00x` 과세(`5.74x` 실측 소모)는 롤백되었으나, 내장 `TypeName="self"`는 **`86.8%` Turn-1 KV 프리픽스 캐시 적중(`13,506` 캐시 vs `2,062` 미캐시 = 커스텀 에이전트 `13,223` 미캐시 대비 `6.4x` 미캐시 입력 토큰 절감)**과 향후 추가 어뷰징 제재에 대한 구조적 면역을 제공한다. 따라서 `.agents/agents/`는 영구 퇴역(`docs/archive/legacy-custom-agents-v58/` 보관, `sync_harness.py` 자동 소거) 상태를 유지한다.
- **4-Layer `PreToolUse` & `PostToolUse` 런타임 물리 방패**:
  1. **Layer A (절대 금지 도구 차단)**: `define_subagent` 및 `run_workflow` 호출을 전 모드에서 무조건 `deny` 차단한다.
  2. **Layer B (서브에이전트/스웜 디스패치 & `rootConversationId` 읽기 전용 격리)**:
     - 비내장 `TypeName`(`{"self", "research", "browser", "image-generator"}` 외) 호출 차단(`#1890`), `[TERUKIRDO_ROLE: <role>]` 헤더 및 교차 모델 `Model` 티어 일치 검증, `/agent-legion`|`/legion` 및 `/swarm`(`UltimateMake` 이중 앵커 포함) 슬래시 발동 검증.
     - **CLI `v1.5.22` `rootConversationId` 격리 계약**: `_is_safe_conversation_id`는 `\A[A-Za-z0-9_][A-Za-z0-9._-]{0,127}\Z`(`..` 및 후행 `.` 제외; `.`, `:`, NUL, 공백, `/`, `\` 차단)만 허용한다. `_resolve_root_transcript_path`는 중첩 서브에이전트에 로컬 `lastUserInput`과 로컬 `user_inputs`가 모두 없을 때만 부모 슬래시/세션 의도를 읽기 전용으로 확인하며(로컬 `saw_spec_lock` 발생 시 `um_window_open` 즉시 폐쇄), `_resolve_active_role` 및 `build_allowed_prefixes`에서는 절대 참조하지 않는다.
  3. **Layer C (Read-Only 역할 잠금, 복합 명령 세그먼트 검증 & 시크릿 `FORCE_ASK`)**:
     - 서브에이전트 `transcript.jsonl` 부트스트랩 레코드가 7대 Read-Only 역할일 때 모든 파일 쓰기 도구와 변이성 셸/Git 명령을 물리 차단한다.
     - **CLI `v1.5.23` OS 무관 이중 패스 복합 명령 세그먼트 검증 & 순수 Dry-Run `git clean`**: `check_command_line`은 Windows PowerShell/cmd(`posix_quotes=False`)와 POSIX(`posix_quotes=True`) 이중 패스로 비인용 `;`, `&`(`2>&1`/`>nul`/`&>` 리다이렉트 보존), `&&`, `||`, `|`, 개행, `\\`/`` `` `` 이스케이프, `"C:\foo\"` 경로 따옴표, PowerShell 스크립트블록/`-WorkingDirectory`/`-EncodedCommand`, `bash -O`, `env -i/-u/-C/-S` 및 `-c`/`-Command`/`/c` 래퍼를 분할하여 `deny > force_ask > allow` 우선순위로 평가하며, `git clean`은 `flag_args`(`--` 이전)에 `-n`/`--dry-run`이 있고 `-f`/`--force`/`--no-dry-run`이 없는 순수 dry-run만 허용한다.
     - **CLI `v1.5.22`–`v1.5.28` `edit_file` 기존 시크릿 1회성 `FORCE_ASK` & `.agent/` 루트 해석**: 비-`.md` 파일 수정 시 `Replacement`의 신규 시크릿 리터럴(`deny`)을 먼저 검사한 뒤(`os.environ.get(...)` 등 코드 표현식 오탐 제거), `Target` / `Edits[*].Target`에 기존 하드코딩 시크릿이 있으면 `force_ask`(`v1.5.23` 단일 호출 한정 및 `v1.5.28` `"always allow"` 영속화 제거 1회성 승인)를 반환한다. `resolve_repo_root`는 `.agents`와 `v1.5.21` 단수 `.agent` 루트를 모두 해석한다.
     - **CLI `v1.5.24`–`v1.5.29` Fail-Closed Exit-0 방패, 삭제/ADS/디바이스 정규화 & 루프백 `ConversationService` 격리**: `v1.5.25` `PreToolUse` fail-open 변경에 대응해 `common.py`(`load_input_strict()`, `HookPayloadError`, `respond_json(ensure_ascii=True)`, `sys.dont_write_bytecode = True` + `__pycache__` 자동 소거)와 `pre_tool_use_policy.py` 최상위 `BaseException` 트랩이 모든 예외·스키마 오류를 `exit 0` ASCII JSON `{"decision": "deny"}`로 전환한다. 또한 `cwd_str` 기반 `rm`/`Remove-Item`/`.git`(`GIT~1`) 삭제 경로 정규화, NTFS ADS(`:stream`·`::$DATA`) 및 Windows 예약 디바이스(`CON`..`LPT9`, `COM0`..`LPT0`, `CONIN$`, `CONOUT$`, `CLOCK$`, `COM¹²³`/`LPT¹²³`) 차단, RFC 8089 `file://` URI 정규화, Read-Only 역할의 비마스킹(dequoted) 루프백 `ConversationService`/`ANTIGRAVITY_LS_*` RPC·HTTP 파일 쓰기·인플레이스 포매터·스냅샷 변이 명령 차단을 강제한다.
  4. **Layer D (`#1886`·`#1892` 안전 모니터 방어, `#2185` `PostToolUse` `overwriteResult` 정화 & 이중 모드 `StopHookResult`)**:
     - **Issue `#1886` & `#1892`**: 3단계 클라이언트 안전 모니터(`agy_tool_safety` → `sir_flash_lite` `HTTP 429`/`+3.5–3.8s` → `severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` ~300K 미캐시 궤적 재전송) 호출 횟수를 파일당 `N - 1`회 줄이기 위해 다중 헝크 수정 시 `v1.5.22` 원자적 `edit_file(Path, Edits=[...])` 배치를 우선하고 `run_command`는 불필요한 `&&` / `;` 체인 대신 단일 명령으로 실행한다.
     - **Issue `#2185` (`post_tool_use_review.py`)**: `run_command`의 문자열 `result`(`v1.5.22`)에서 원시 x86/x64 디스어셈블리(펜스 `asm` 블록, 주소 접두 명령어, 32/64비트·SIMD 레지스터/`ptr [` 명령어 쌍)가 감지되면 `v1.5.21` `{"overwriteResult": ...}`로 즉시 마스킹하여 ~195k–205k 토큰 요약 시 `HTTP 400 content_filter` 세션 교착을 예방한다(일반 호출은 항상 `{}` 반환).
     - **Dual-Mode `StopHookResult` (`stop_quality_gate.py`)**: 라이브 CLI protojson 입력(`hookEventName == "Stop"`, `executionNum`, `fullyIdle`, 또는 파싱 오류)에서는 `proto: unknown field "status"` 거부를 원천 차단하기 위해 엄격히 `{"decision", "reason"}`만 방출하고, 비인자 단위 테스트 픽스처에서만 레거시 `"status"` 키를 유지하며, `git -c core.quotepath=false status --porcelain` UTF-8 디코딩과 fail-closed `run_git_diff_check`(`False` on error)를 강제한다.

### Layer 2 — 세션 CLI `--model` · 인가된 Native `swarm` · 8-Seat Grand Council
- 터미널 세션(`agy --model <slug>`), 헤드리스(`agy -p --model <slug>`), 인가된 `/swarm` 또는 `UltimateMake` Phase 2+3 스웜(Phase 4 `validate_spec_lock.py` 진입 전 전원 `swarm{action:"kill"}` 의무 해체)에서는 20개 활성 슬러그(`AGY_CLI_V1529_CATALOG_MODELS` == `AGY_CLI_V1528_CATALOG_MODELS` == `AGY_CLI_V1523_CATALOG_MODELS`)를 직접 지정한다.
- 선택적 **8-Seat Grand Council**(`UltimateMake` Phase 3 / `multi-agent-conference` Mode A 확장)에서는 `gemini-4-hydrogen-low` 브리지 워커 3기가 `scripts/hermes_guest.py` 무도구 읽기 전용(`-t "" --ignore-rules --source tool --max-turns 1`, 사전 `--preflight` 쿼터 검증 및 `(quota_exceeded)` 자동 퇴출) 샌드박스로 외부 게스트 3석(`deepseek-v4.1-flash`, `qwen4-max`, `gpt-6-sol`)을 소환한다.

---

## 3. `inherit` 지휘 척추(5-Mode Adaptive Session Spine) & 교차 모델 분리 심판

- **부모-자식 `inherit` 체인 불변식**: `Terukirdo`, `UltimateMake`, `legion-commander`, `ralph-orchestrator`, `agy-worker`, `legion-worker`는 모두 `Model="inherit"`으로 연결되어 상위 세션 엔진(필요 시 `workspace: "share" | "branch"` 격리 워크트리 포함)을 무손실 전파한다:
  1. **Flagship Precision Mode (`Gemini 4 Carbon`: `gemini-4-carbon-high|medium`)**: 초고난도 아키텍처 설계 및 보안·동시성 핵심 코어 합성.
  2. **Balanced Frontier Workhorse Mode (`Gemini 4 Neon`: `gemini-4-neon-high|xhigh|medium`)**: Coding Agent #1(`58.6`), ~84 tok/s, `Carbon` 대비 ~32% 절감 주력 소프트웨어 엔지니어링 및 `/agent-legion` Octa-Ralph 분대 모드.
  3. **Dynamic Hybrid Mode (`Orchestrator`: `gemini-pro-orchestrator` / `gemini-pro-orchestrator-neon` / `gemini-pro-orchestrator-argon`)**: 플래너(`Carbon`/`Neon`/`Argon`) ↔ `Gemini 4 Hydrogen` 실행기 양방향 동적 라우팅(`--effort` 기본 `high`) 및 궤적 중 자동 복구.
  4. **High-Velocity Agentic Mode (`Gemini 4 Hydrogen`: `gemini-4-hydrogen-high|xhigh`)**: 1M 컨텍스트 고속 탐색, 대량 병렬 웨이브, 헤드리스(`agy -p`) 실행.
  5. **Multi-Provider Cross-AI Spine Mode (`Claude 5.5`: `claude-opus-5-5-*` · `claude-sonnet-5-5-*`)**: 외부 프론티어 메인 세션을 구현 워커가 `inherit`하고 `Model="pro"`(**Gemini 4 Hydrogen Tiered XHigh**, `gemini-4-hydrogen-tiered-xhigh`)가 이종 프로바이더 교차 심판을 수행하는 교차 AI 척추 (단독 `gpt-oss-120b-medium`은 퇴역 슬러그 상수 `AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS`에만 기록).
- **교차 모델 심판(`pro`) & 물리 관제(`flash`)**: `terukirdo-plan`, `first-reviewer`, `tech-expert`는 `Model="pro"`(**Gemini 4 Hydrogen Tiered XHigh**, `gemini-4-hydrogen-tiered-xhigh`)로 고정하여 동일 모델 자기합리화 편향을 차단하고, `universal-final-controller`와 `final-approach-control`은 `Model="flash"`(**Gemini 4 Hydrogen Tiered High**, `gemini-4-hydrogen-tiered-high`)로 실행한다.

---

## 4. Antigravity CLI `v1.5.19` ~ `v1.5.23` 핵심 운영 프리미티브 요약

| 버전 | 기능 / 프리미티브 | 하네스 운영 기준 |
| --- | --- | --- |
| `v1.5.19` | 백그라운드 서브에이전트 유휴 세션 자동 재개 | 서브에이전트/백그라운드 태스크 완료 시 수동 폴링 없이 자동 기상 |
| `v1.5.20` | `agy conversations list \| clean \| compact`, `customModels` `--effort` (`xhigh`, `max`), 헤드리스 `--conversation` fail-fast | 대화 정리·디스크 압축 및 고추론 코덱 직접 매핑 |
| `v1.5.21` | `PostToolUse` `overwriteResult`, 단수 `.agent/` 루트 경로 수정, Swarm `read_board` 10 KB 커서 수정, 모델 전환 사고 블록 서명 압축 수정, 버전드 스킬(`<pkg>/<ver>/SKILL.md`), 이미지 디코딩 `32,768`px 상한 | `post_tool_use_review.py` `#2185` 정화 및 `resolve_repo_root` `.agent`/`.agents` 통합 지원 |
| `v1.5.22` | `agy usage [--json] [--output-format text\|json\|stream-json]`, 원자적 `edit_file(Path, Edits=[...])`, 훅 `rootConversationId` 및 `PostToolUse` `result` 복원, 서브에이전트 `send_message` 후 유휴 정지 수정, Windows PowerShell 5.1 `$LASTEXITCODE` 가이드 | 세션 외 쿼터 조회(`gemini-weekly`, `gemini-5h`, `3p-weekly`, `3p-5h`), 다중 헝크 단일 편집 배치, `rootConversationId` 읽기 전용 격리 |
| `v1.5.23` | `AGENTS.md`/`GEMINI.md` YAML `description`/`summary` 프론트매터, `force_ask`/`Ask` 단일 호출 스코핑 & 복합 명령 서브커맨드 강제, `agy acp` `session/fork` & `-32002`, `agy plugin validate` Agent Plugins `1.1.0`, `colorScheme: "adaptive"`, `--remote-agent` `!` bash 모드, OAuth 선제 갱신 | `AGENTS.md` `<= 20,000`B 제로 절단 예산(`validate_agents_md`), ACP `session/fork`는 최상위 외부 세션 전용(서브에이전트는 `invoke_subagent(TypeName="self")` 전용) |

---

## CLI v1.5.24–v1.5.29 Cumulative Delta & Security Hardening Matrix

### A. 버전별 업스트림 릴리스 변경 및 하네스 운영 매트릭스 (`v1.5.24` ~ `v1.5.29`)

| 버전 | 도메인 | 핵심 업스트림 프리미티브 및 변경 사항 | Terukirdo v6.0 하네스 정렬 및 운영 규격 |
| --- | --- | --- | --- |
| `v1.5.24` | 인증·권한·TUI | 비-strict 모드 민감 경로 및 `force_ask` 검사 강제; `agy login [--no-browser\|--status]` 및 `agy logout` 서브커맨드 추가; `/codesearch`(`/cs`, `/search`) 슬래시 명령 영구 제거; `<agent-embed>` 인라인 마크다운 블록 렌더링 추가 | `READ_ONLY_ROLES`의 읽기 전용 `agy` 허용 목록에 `agy login --status`만 포함(`agy login`/`agy logout` 변이 실행 차단) |
| `v1.5.25` | 훅·플러그인·플래그·쿼터 | **핵심 변경**: 워크스페이스 `PreToolUse` 훅 프로세스 크래시·비-0 종료·비정상 JSON 출력 시 **fail-open**으로 전환(`P1-B`); `agy plugin validate` 64자 MCP 도구 프리픽스 예산 검사; `--effort none\|low\|medium\|high\|xhigh\|max`(`none` 티어 추가); `-i`/`--prompt-interactive`, `--settings`, `--disable-slash-commands` 추가; `NON_RETRYABLE_QUOTA_EXCEEDED` 무의미 재시도 없는 즉시 실패 | `common.py` `load_input_strict()`(`utf-8-sig`) + `respond_json(ensure_ascii=True)` + `pre_tool_use_policy.py` 최상위 `BaseException` 트랩으로 모든 비정상 입력·예외를 `exit 0` `{"decision": "deny"}`로 fail-closed 봉쇄 |
| `v1.5.26` | 신뢰성·TUI·원격 | `transcript.jsonl` 잘린 후행 레코드 원자적 롤백/자가 복구(tail auto-heal); 6분 프록시 드롭을 선제 방어하는 5분 스트림 유휴 타임아웃(5-min stream idle timeout); `/theme [<scheme>\|adaptive]` 실시간 미리보기, `usageIndicators`(`context\|quota\|reset`), `AGY_CLI_OSC94=on\|off` 진행률 표시, `AGY_CLI_GRAPHICS`(구 `CLI_GRAPHICS` 퇴역); `--remote-agent` `/credentials` 전달 | `pre_tool_use_policy.py` 트랜스크립트 파서도 부분 손상 줄을 안전 무시하며 최신 유효 신호만 해석; TUI 그래픽 환경변수는 `AGY_CLI_GRAPHICS` 기준 사용 |
| `v1.5.27` | 훅·도구 맵·Diff·Swarm | 정적 리소스가 없는 도구에서도 `PreToolUse` `ask`/`force_ask`/`deny` 결정 적용(비대화형 헤드리스 `agy -p` 실행 시 `ask`/`force_ask` 자동 `deny`); `>64`-step 장기 턴 tool-call map 퇴거로 활성 도구 메타데이터가 유실되던 버그 수정; `/diff f:<glob> -f:<glob>` 와일드카드 필터; `agy changelog` 서브커맨드 추가; `/swarm` 미열람 `@mention` 보드 커서 홀드·비인용 플레이스홀더 멘션 거부·스웜 워커 내부 `<subagents>` 프롬프트 생략 | `READ_ONLY_ROLES` 허용 목록에 읽기 전용 `agy changelog` 등록; 헤드리스(`agy -p`) 자동화 시 `force_ask` 도구가 자동 거부됨을 전제로 명시적 사전 승인 설계 |
| `v1.5.28` | 모델·런타임·플러그인·`force_ask` | Gemini Enterprise·Vertex AI·ADC 환경 동적 `Orchestrator` 플래너/실행기 모델 해석; 퇴역 모델 고정 대화 재개 시 기본 모델 자동 폴백; 5시간 롤링 쿼터 소진 시 fail-fast 및 `agy usage`/`/usage` `"quota info unavailable"`·카운트 버킷 수정; 인프로세스 기본 `GOMAXPROCS=4`; `force_ask`를 **엄격한 1회성(one-time)**으로 고정(`"always allow"` 영속 옵션 제거); `agy plugin validate` 점 접두(`.`) 및 `__pycache__` 번들 경로 경고 추가(`P2-K`) | 4개 훅 전원 `sys.dont_write_bytecode = True` 및 `common.py` import 시 `.agents/hooks/__pycache__` 자동 소거; `validate_harness.py`에 `AGY_CLI_V1528_*` 상수 및 `_validate_hook_handler` `posix=False`·점/`__pycache__` 위생 검사 추가 |
| `v1.5.29` | Windows 보안·훅·ACP·Swarm·MCP | Windows 다중 볼륨·NTFS ADS(`:stream`)·예약 디바이스(`CON`..`LPT9`, 위첨자 숫자)·심볼릭 링크 네이티브 권한 하드닝(`P2-E`); `PreInvocation` `terminate` nil-panic 수정; `mcp_config.json` `0600` 권한 강제; `--json-schema` 외부 `$ref` 차단; `additionalAllowedUnauthenticatedHTTPHosts`; `GEMINI_API_KEY` 단독 인증 시 `gemini-3.1-flash-lite` 기본 모델; 인라인 첨부 `8 MiB` 상한; `kill`된 스웜 워커 `scratch/` 정리 및 코디네이터 `swarm_wait` 응답 프롬프트; `schedule` `TZ=`/`CRON_TZ=` 검증 및 종료 태스크 `manage_task` no-op `kill`; `agy acp` 턴별 `_meta.jetbrains.air.fork`(`messageId`, `-32602`), `promptCapabilities.audio`, 단일 프로세스 `mcpCapabilities.http` 기본 lazy `call_mcp_tool`, `_meta.antigravity.autoReview` | `validate_harness.py` `AGY_CLI_V1529_*` 상수 수출; `check_file_write` NTFS ADS·예약 디바이스(`COM0`–`LPT9`, `COM¹²³`/`LPT¹²³`) 차단; `_extract_workspace_path_str` RFC 8089 `file://` 단일 디코딩·`localhost`·UNC·관리 공유 방어; `cwd_str` 삭제 정규화 및 이중 모드 `StopHookResult` 완성 |

### B. `AGY_CLI_V1529_CATALOG_MODELS` / `AGY_CLI_V1528_CATALOG_MODELS` 20슬러그 패리티 테이블

| 상수 세대 (`scripts/harness/validate_harness.py`) | 타입 | Gemini 4 슬러그 | 외부 모델 슬러그 | 퇴역 단독 슬러그 | 총 활성 슬러그 | 비고 |
| --- | --- | --- | --- | --- | --- | --- |
| `GEMINI_CLI_CATALOG_MODELS` (`v1.5.7`) | `set` | `14` (Carbon 3 · Argon 3 · Hydrogen 4 · Orchestrator 1 · 3.8 Flash 3) | `0` | — | `14` | 레거시 `v1.5.7` 하위 호환 보존 |
| `GEMINI_CLI_V1512_CATALOG_MODELS` (`v1.5.12`) | `set` | `20` (+ Neon 4 · Orchestrator Neon/Argon 2) | `0` | — | `20` | Neon 출시 세대 하위 호환 보존 |
| `AGY_CLI_V1516_CATALOG_MODELS` (`v1.5.16`) | `set` | `20` | `7` (Claude 5.5 6 + `gpt-oss-120b-medium`) | — | `27` | Native `swarm` 도입 세대 하위 호환 보존 |
| `AGY_CLI_V1520_CATALOG_MODELS` (`v1.5.20`) | `set` | `14` (Carbon 3 · Neon 4 · Orchestrator 3 · Hydrogen 4) | `6` (Claude Opus 5.5 3 · Claude Sonnet 5.5 3) | `7` (`AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS`) | `20` | `2026-12-01` 서버 카탈로그 정리 반영 |
| `AGY_CLI_V1523_CATALOG_MODELS` (`v1.5.23`) | `frozenset` | `14` (`AGY_CLI_V1523_GEMINI_MODELS`) | `6` (`AGY_CLI_V1523_EXTERNAL_MODELS`) | `7` (`AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS`) | `20` | 불변 `frozenset` 승격 (`v1.5.20`과 100% 일치) |
| `AGY_CLI_V1528_CATALOG_MODELS` (`v1.5.28`) | `frozenset` | `14` (`AGY_CLI_V1528_GEMINI_MODELS`) | `6` (`AGY_CLI_V1528_EXTERNAL_MODELS`) | `7` (`AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS`) | `20` | 동적 `Orchestrator` 해석 세대 (`v1.5.23`과 100% 일치) |
| `AGY_CLI_V1529_CATALOG_MODELS` (`v1.5.29`) | `frozenset` | `14` (`AGY_CLI_V1529_GEMINI_MODELS`) | `6` (`AGY_CLI_V1529_EXTERNAL_MODELS`) | `7` (`AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS`) | `20` | 라이브 `agy 1.5.29` `agy models` 100% 일치 (`0` overlap) |

### C. CWE 보안 취약점 감사 및 훅·검증기 추적 매트릭스 (`P1-A` ~ `P2-K`)

| Finding ID | 심각도 & CWE | 대상 컴포넌트 | 결함 메커니즘 (구 `v1.5.23` 기준) | `v1.5.29` 확정 방어 구현 |
| --- | --- | --- | --- | --- |
| `P1-A` | `P1` (`CWE-636`, `CWE-754`) | `.agents/hooks/stop_quality_gate.py` | 라이브 CLI `StopHookResult` protojson 파서가 `"status"` 필드를 `proto: unknown field "status"`로 거부하여 프로덕션 `Stop` 게이트가 무력화됨 | `hookEventName == "Stop"`, `executionNum`, `fullyIdle`, 또는 파싱 오류 시 `{"decision", "reason"}`만 방출하고 비인자 단위 테스트 픽스처에서만 `"status"` 방출 (`Decision A3`) |
| `P1-B` | `P1` (`CWE-636`, `CWE-755`, `CWE-248`) | `.agents/hooks/common.py`, `.agents/hooks/pre_tool_use_policy.py` | `v1.5.25+` `PreToolUse` fail-open 하에서 빈/손상 stdin(`load_input() -> {}`), 비-dict `toolCall` 예외(`exit 1`), Windows `cp949` 인코딩 오류가 모두 `allow` 우회로 귀결됨 | `_read_stdin_utf8()`(`utf-8-sig`), `HookPayloadError`, `load_input_strict()`, `respond_json(ensure_ascii=True)`, 최상위 `BaseException -> exit 0 {"decision": "deny"}` (`Consensus C1`) |
| `P1-C` | `P1` (`CWE-41`, `CWE-46`, `CWE-69`) | `.agents/hooks/pre_tool_use_policy.py` (`check_command_line`) | `payload["cwd"]` 미전달 및 경로 별칭 미정규화로 `rm -rf .`, `./*`, `..`, `<repo>.`, `\\localhost\d$\...`, `.git.`, `.git::$INDEX_ALLOCATION`, `GIT~1` 삭제가 허용됨 | 13개 재귀 지점 전체 `cwd_str` 전달, 세그먼트별 ADS·후행 점/공백 제거, `/`/드라이브 루트/`repo_root`/상위 폴더/루프백 관리 공유/NT 디바이스/`.git`/`(?i)^git~\d+$` `deny`, 파이프/`cd`/변수/`xargs` `force_ask` (`Consensus C3`) |
| `P1-D` | `P1` (`CWE-269`, `CWE-863`, `CWE-918`) | `.agents/hooks/pre_tool_use_policy.py` (`READ_ONLY_ROLES`) | Read-Only 역할이 상속된 `ANTIGRAVITY_LS_ADDRESS`/`ANTIGRAVITY_CSRF_TOKEN`으로 루프백 `ConversationService` RPC 호출, `agy -p` 스폰, `curl -o`/`wget`/`iwr -OutFile`/`tar -xf`/`node -e`/`ruff format`/`--snapshot-update` 파일 변이 및 인용 URL 마스킹 우회 가능 | `npm test`·`node --test`·`flutter test` 검증은 허용 유지하되 인라인 JS·변이성 npm·포매터·스냅샷 갱신·HTTP/아카이브 쓰기·비-RO `agy`를 `deny`하고, 비마스킹(dequoted) 토큰으로 `ConversationService`/`ANTIGRAVITY_LS_*` 검사(순수 `echo`/`rg`/`grep`/`git log`/`legion_radio.py` 스크립트 `argv`만 예외, write 역할 `ConversationService`·`agy conversations clean`은 `force_ask`) (`Consensus C2`) |
| `P2-E` | `P2` (`CWE-69`, `CWE-41`) | `.agents/hooks/pre_tool_use_policy.py` (`check_file_write`) | `src/app.py:stream.md` NTFS ADS가 `.md` 시크릿 예외를 위장하고 `.env::$DATA`·`.env. ` 및 예약 디바이스(`CON`..`LPT9`, `COM0`, `COM¹`) 쓰기가 통과됨 | NT/드라이브 접두사 제거 후 잔여 `:` 전면 `deny`, ADS·후행 점/공백 제거 후 `.git`/`.env`/시크릿 검사, 전 세그먼트 예약 디바이스 스템(`CON`, `PRN`, `AUX`, `NUL`, `CONIN$`, `CONOUT$`, `CLOCK$`, `COM0`–`COM9`, `LPT0`–`LPT9`, `COM¹²³`, `LPT¹²³`) `deny` 및 `com10.txt`/`console.py`/`CONTRIBUTING.md` 정상 `allow` (`Consensus C4`) |
| `P2-F` | `P2` (`CWE-41`) | `.agents/hooks/pre_tool_use_policy.py` (`_extract_workspace_path_str`) | `workspacePaths`의 RFC 8089 `file://` URI(`%20`, 이중 인코딩 `%252e%252e`, `file://localhost/...`, 비-Windows `file://C:/...`, `file://host/share`, NUL, `file://localhost/c$/...`) 정규화 부재 | RFC 8089 단일 `urllib.parse.unquote`, `localhost` 언래핑, Windows 전용 2슬래시 드라이브 허용, `is_windows=False` 시 POSIX 콜론 보존, 원격 호스트 UNC `//host/share` 매핑, NUL 및 루프백 `$` 관리 공유 거부 (`Consensus C4`) |
| `P2-G` | `P2` (`CWE-636`, `CWE-755`) | `.agents/hooks/stop_quality_gate.py` | `git status --porcelain` 비-ASCII 경로 8진수 이스케이프/로케일 깨짐 및 `run_git_diff_check` 서브프로세스 예외 시 `True`(통과) 반환 | `git -c core.quotepath=false status --porcelain` UTF-8 디코딩 및 `run_git_diff_check` 예외 발생 시 `False`(fail-closed `block`) 반환 (`Decision A3`) |
| `P2-K` | `P2` (`CWE-41`) | `scripts/harness/validate_harness.py`, `.agents/hooks/*.py` | `_validate_hook_handler`의 `posix=True`가 Windows 백슬래시를 훼손하고 점 접두/`__pycache__` 검사가 없으며, 테스트 import 시 생성된 `.agents/hooks/__pycache__`가 `agy 1.5.28+` `plugin validate --strict` 경고를 유발함 | 4개 훅 `sys.dont_write_bytecode = True` + `common.py` `__pycache__` 정리; `_validate_hook_handler` `shlex.split(cmd, posix=False)` + 절대/UNC/`..`/심볼릭 링크 탈출 차단 + 조기 반환 없는 점 접두/`__pycache__` 위생 오류 보고 (`Consensus C1 & C5`) |

### D. 인가된 쓰기 워커 스크립트 인터프리터 잔여 경계 (Writer-Role Residual Security Boundary — `Consensus C3` / `P3-H`)

- `check_command_line`의 `cwd_str` 기반 파괴적 삭제 정규화(`Consensus C3`)는 셸 삭제 유틸리티(`rm`, `remove-item`, `ri`, `del`, `erase`, `rd`, `rmdir`, `find`, `xargs`)를 결정론적으로 통제하여 루트, 워크스페이스 루트(`.`), 상위 디렉터리(`..`), 루프백 관리 공유, 및 `.git`(`GIT~1`, `.git.`, `.git::$INDEX_ALLOCATION`) 오삭제를 방어한다.
- 반면 쓰기 권한이 인가된 워커 역할(`agy-worker`, `legion-worker`)은 할당된 `workspacePaths` 내부에서 범용 튜링 완전 스크립트 인터프리터(예: `python -c "import shutil; shutil.rmtree(...)"` 또는 `.py` 구현/빌드 스크립트)를 실행할 정당한 권한을 보유한다. 임의 Python 코드의 정적 완전 분석은 정지 문제(Halting Problem)에 해당하므로, 쓰기 워커의 인터프리터 실행에 의한 워크스페이스 내부 파일 변경은 셸 동사 파서가 아닌 **Execution Card `allowed_files` 범위 심사** 및 **Final Approach Control의 원시 `git status` / `git diff` 물리 검증**으로 통제하는 명시적 잔여 보안 경계(Residual Boundary)로 규정한다. (7대 `READ_ONLY_ROLES`는 `Consensus C2`의 `PYTHON_INLINE_WRITE_RE` 및 `node -e` 차단에 의해 인라인 인터프리터 파일 쓰기·네트워크 호출이 계속 물리 차단된다.)

---

## 5. `google-antigravity` Python SDK `v0.1.24` 상호운용 규격 (Zero-Dependency Boundary)

- **패키지 베이스라인**: `google-antigravity==0.1.24` (`Python >= 3.10`, PyPI 최신 릴리스 확인 완료; 기본 모델 상수 `DEFAULT_MODEL = "gemini-4-hydrogen"`, `ThinkingLevel.EXTRA_HIGH = "xhigh"`).
- **39개 최상위 코어 심볼 및 25개 `google.antigravity.hooks` 심볼 대응**:
  - **에이전트 및 런타임 설정**: `Agent`, `LocalAgentConfig` (Gemini Developer API 및 **Gemini Enterprise Agent Platform** `vertex=True` Express API-Key / Standard ADC 모드), `LiteRTAgentConfig` (`litert-lm >= 0.19.1` 로컬 모델 연동), `LocalOpenAIAgentConfig` (`Offrail-27B-12G` 등 로컬 OpenAI 호환 엔드포인트 연동), `CapabilitiesConfig`, `BudgetConfig`, `CompactionConfig`, `RetryConfig`, `RunCommandConfig`, `ToolOutputTruncationConfig`, `StopReason`.
  - **프로그래매틱 훅 데코레이터 (`google.antigravity.hooks`)**: `@pre_tool` / `pre_tool_call_decide` (`PreToolHookDecision(modified_args=...)`), `@post_tool` / `post_tool_call`, `on_compaction`, `stop` 등은 테르키르도의 네이티브 `.agents/hooks/*.py` 및 `agy conversations compact`와 개념적으로 1:1 대응한다.
- **100% Python 표준 라이브러리(stdlib) 무결성 불변식**: 외부 자동화 러너는 SDK `v0.1.24`를 자유롭게 사용할 수 있으나, 저장소 내 코어 하네스·훅·스킬 스크립트(`scripts/harness/*.py`, `scripts/hermes_guest.py`, `.agents/hooks/*.py`, `.agents/skills/**/scripts/*.py`)에는 `google.antigravity` 등 외부 서드파티 패키지를 절대 import하지 않는다.

---

## 6. 매니페스트 기반 차분 템플릿 동기화 (`scripts/harness/sync_harness.py`)

- **영역 분리**: 코어 커널 미러 영역(`KERNEL_MIRROR_DIRS`: `.agents/hooks`, `agents`, `scripts/harness`, `scripts/self-evolution`, `tests/harness`, `docs/harness`, `docs/v2_specs`, `reference`)은 마스터 템플릿과 1:1 미러링하고, 공유 확장 영역(`MANIFEST_MANAGED_DIRS`: `.agents/skills`, `.agents/rules`, `.agents/schemas`, `docs/archive`)은 `.agents/state/harness_manifest.json`의 SHA-256 해시로 변경분만 차분 반영한다.
- **파생 프로젝트 커스텀 자산 보호**: 고유 스킬(`.agents/skills/<custom-skill>/**`), 고유 규칙(`.agents/rules/<custom>.md`), 고유 `.agents/*` 하위 폴더(`.agents/mcp/**`, `.agents/memory/**`), 프로젝트 소스(`src/**`, `lib/**`), `.agents/hooks.json` 커스텀 정책 키, 수정된 퇴역 템플릿 파일(`sha_dst != sha_old`), 및 `AGENTS.md` 하단의 `PROJECT-CUSTOM:START` ~ `PROJECT-CUSTOM:END` 구역은 반복 동기화 시에도 100% 무손실 보존된다.
