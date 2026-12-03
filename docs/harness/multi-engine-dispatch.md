# Multi-Engine Dispatch, CLI v1.5.23 Primitives & Python SDK v0.1.24 Reference

이 문서는 `AGENTS.md`(인라인 24,000B 한도 이하로 압축된 최상위 프로젝트 하네스 지침)와 `Terukirdo_Protocol_v6.0.md`를 보완하는 **멀티 엔진 디스패치, Antigravity CLI `v1.5.23` 운영 프리미티브, 4계층 훅 보안 방패, `google-antigravity` Python SDK `v0.1.24` 상호운용, 및 매니페스트 차분 동기화(`sync_harness.py`)** 상세 기술 레퍼런스다. (`KERNEL_MIRROR_DIRS`에 포함되어 파생 프로젝트로 1:1 동기화된다.)

---

## 1. Antigravity CLI `v1.5.23` 라이브 20종 카탈로그 및 하위 호환 상수 체계

`2026-12-01` 서버 측 카탈로그 정리가 `2026-12-03` 출시된 **Antigravity CLI `v1.5.23`** 라이브 `agy models`에서도 100% 동일하게 유지됨에 따라, `scripts/harness/validate_harness.py`는 역사적 상수(`GEMINI_CLI_CATALOG_MODELS` [v1.5.7, 14종] · `GEMINI_CLI_V1512_CATALOG_MODELS` [v1.5.12, 20종] · `AGY_CLI_V1516_CATALOG_MODELS` [v1.5.16, 27종] · `AGY_CLI_V1520_CATALOG_MODELS` [v1.5.20, 20종])를 그대로 보존하면서 불변 `frozenset` 기반 **`AGY_CLI_V1523_CATALOG_MODELS` (총 20종 = Gemini 4 14종 + Claude 5.5 6종)**를 정의한다.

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
   - CLI `v1.5.16+` 로컬 `--effort low|medium|high|xhigh|max`(기본 `high`) 및 CLI `v1.5.20`–`v1.5.23` `customModels`·`gemini-api://...` URL의 `--effort` / `thinkingLevel` (`xhigh`, `max`) Gemini Developer API 요청 코덱 직접 매핑 지원.
4. **Gemini 4 Hydrogen (4 slugs — 활성)**:
   - `gemini-4-hydrogen-low` · `gemini-4-hydrogen-medium` · `gemini-4-hydrogen-high` · `gemini-4-hydrogen-xhigh`
   - 1M 컨텍스트 초고속 데일리 에이전틱 실행 및 `xhigh` 심층 추론 티어.
5. **External Claude 5.5 Frontier Models (6 slugs — 활성, `AGY_CLI_V1523_EXTERNAL_MODELS`)**:
   - `claude-opus-5-5-low` · `claude-opus-5-5-medium` · `claude-opus-5-5-high`
   - `claude-sonnet-5-5-low` · `claude-sonnet-5-5-medium` · `claude-sonnet-5-5-high`
6. **단독 CLI 카탈로그 정리 7슬러그 (`AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS`) vs 서브에이전트 Wire Tier (`#2194`)**:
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
     - **CLI `v1.5.22`–`v1.5.23` `edit_file` 기존 시크릿 `FORCE_ASK` & `.agent/` 루트 해석**: 비-`.md` 파일 수정 시 `Replacement`의 신규 시크릿 리터럴(`deny`)을 먼저 검사한 뒤(`os.environ.get(...)` 등 코드 표현식 오탐 제거), `Target` / `Edits[*].Target`에 기존 하드코딩 시크릿이 있으면 `force_ask`(단일 호출 한정 승인)를 반환한다. `resolve_repo_root`는 `.agents`와 `v1.5.21` 단수 `.agent` 루트를 모두 해석한다.
  4. **Layer D (`#1886`·`#1892` 안전 모니터 방어 & `#2185` `PostToolUse` `overwriteResult` 정화)**:
     - **Issue `#1886` & `#1892`**: 3단계 클라이언트 안전 모니터(`agy_tool_safety` → `sir_flash_lite` `HTTP 429`/`+3.5–3.8s` → `severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` ~300K 미캐시 궤적 재전송) 호출 횟수를 파일당 `N - 1`회 줄이기 위해 다중 헝크 수정 시 `v1.5.22` 원자적 `edit_file(Path, Edits=[...])` 배치를 우선하고 `run_command`는 불필요한 `&&` / `;` 체인 대신 단일 명령으로 실행한다.
     - **Issue `#2185` (`post_tool_use_review.py`)**: `run_command`의 문자열 `result`(`v1.5.22`)에서 원시 x86/x64 디스어셈블리(펜스 `asm` 블록, 주소 접두 명령어, 32/64비트·SIMD 레지스터/`ptr [` 명령어 쌍)가 감지되면 `v1.5.21` `{"overwriteResult": ...}`로 즉시 마스킹하여 ~195k–205k 토큰 요약 시 `HTTP 400 content_filter` 세션 교착을 예방한다(일반 호출은 항상 `{}` 반환).

### Layer 2 — 세션 CLI `--model` · 인가된 Native `swarm` · 8-Seat Grand Council
- 터미널 세션(`agy --model <slug>`), 헤드리스(`agy -p --model <slug>`), 인가된 `/swarm` 또는 `UltimateMake` Phase 2+3 스웜(Phase 4 `validate_spec_lock.py` 진입 전 전원 `swarm{action:"kill"}` 의무 해체)에서는 20개 활성 슬러그(`AGY_CLI_V1523_CATALOG_MODELS`)를 직접 지정한다.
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
