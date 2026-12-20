---
name: terukirdo-roles
description: >-
  Zero-Tax 9-Role Operational Persona Engine & Slash-Only (/codex or /codex-worker) Helium Codex Operator Bridge for Terukirdo Protocol v6.0. Provides the 9 practical role templates (Legion Commander, Ralph Orchestrator, Terukirdo Plan, AGY Worker, Legion Worker, First Reviewer, Tech Expert, Universal Final Controller, Final Approach Control) plus the STRICT SLASH-COMMAND ONLY (/codex or /codex-worker) Helium Codex Operator sub-skill (sub-skills/codex-worker.md, docs/harness/slash-skills/codex/SKILL.md & scripts/harness/codex_worker.py) for non-interactive OpenAI Codex GPT (codex exec, resume, review) worker orchestration over Antigravity's 1.00x built-in TypeName="self" subagent carrier with Cross-Model tier separation (inherit, pro, flash) and PreToolUse hook read-only enforcement.
---

# Terukirdo Roles (Zero-Tax 9-Role Operational Persona Engine — Terukirdo Protocol v6.0)

`.agents/skills/terukirdo-roles/`는 **Terukirdo Protocol v6.0**의 9대 실무 연산 역할(Operational Personas)을 온디맨드 점진적 공개(Progressive Disclosure) 스킬로 정의하고, Antigravity CLI의 **1.00x 기본 내장 서브에이전트 캐리어(`TypeName="self"`)** 위에서 구동하는 핵심 역할 엔진이다.

---

## 1. `.agents/agents/*` 영구 퇴역 배경 및 `2026-11-30` 서버 측 Revert 이후 유지 근거 (`google-antigravity/antigravity-cli#1890`)

Antigravity CLI `v1.5.17+`~`v1.5.19` 당시 `.agents/agents/*`, 플러그인 에이전트, 또는 `define_subagent`로 정의된 커스텀 에이전트는 서버 측 궤적에 `agentScript=true` 플래그가 부여되어 토큰당 `4.00x`의 Gemini 쿼터 배수(KV 캐시 단절 합산 실측 `5.74x` 소모 — `google-antigravity/antigravity-cli#1890`)가 차감되었다. 비록 Google이 **`2026-11-30` (`2026-11-30T06:00:32Z`) 서버 측 `4.00x` 과금 배수를 공식 철회(Revert)**하였으나, 업스트림이 *"We will look into additional ways to curtail abuse"*라고 명시한 점과 구조적 캐시 효율 격차로 인해 **Antigravity CLI `v1.5.20` ~ `v1.5.32` (`v1.5.31` · `v1.5.30` · `v1.5.29` · `v1.5.28` · `v1.5.23` 패리티, `AGY_CLI_V1532_CATALOG_MODELS == AGY_CLI_V1531_CATALOG_MODELS == AGY_CLI_V1530_CATALOG_MODELS == AGY_CLI_V1529_CATALOG_MODELS` 20종 활성 슬러그, 내장 스킬 제외 `20,000`-토큰 사용자 커스터마이제이션 예산, `google-antigravity` Python SDK `0.1.24` 정합) 하에서도 내장 `invoke_subagent(TypeName="self", ...)` 아키텍처를 영구 유지**한다:

1. **`86.8%` Turn-1 KV 프리픽스 캐시 적중 (`6.4x` 미캐시 입력 토큰 절감)**: `1.00x` 동일 요율 하에서도 내장 `TypeName="self"`는 부모 기본 에이전트의 시스템 프롬프트와 도구 스키마 프리픽스를 100% 공유하여 첫 턴부터 **`13,506` cached tokens (`86.8%` 적중, `$0.15/1M`) 대비 단 `2,062` uncached input tokens**만 발생시키는 반면, `.agents/agents/*` 커스텀 에이전트는 KV 프리픽스 불일치로 **`13,223` uncached input tokens (`6.4x` 더 많은 미캐시 프롬프트 비용)**를 유발한다.
2. **향후 어뷰징 억제 정책 재도입 면역 (Future Anti-Abuse Immunity)**: 모든 9인 역할을 온디맨드 스킬(`.agents/skills/terukirdo-roles/personas/<role>.md`) + 내장 `TypeName="self"` 캐리어 위에 유지함으로써 향후 서버 측 커스텀 에이전트 과금·속도 제한 정책 변화로부터 영구 격리된다.
3. **완전한 3-Tier 교차 모델 분리, 워크트리 격리 및 결정론적 훅 통제**: `Model` (`"inherit" | "pro" | "flash"`), `Role`, `Workspace` (`"inherit" | "share" | "branch"`) 파라미터와 `.agents/hooks/pre_tool_use_policy.py` 4계층 물리 잠금을 100% 유지한다 (`docs/archive/legacy-custom-agents-v58/` 보존).

---

## 2. 표준 `invoke_subagent` 디스패치 계약 (`[TERUKIRDO_ROLE: <role-id>]`)

모든 9인 역할 서브에이전트 호출은 반드시 내장 `TypeName="self"` 캐리어와 `Prompt` 최상단 `[TERUKIRDO_ROLE: <role-id>]` 헤더를 사용해야 한다:

```text
invoke_subagent(
  TypeName="self",
  Model="<inherit|pro|flash>",
  Role="<Display Name>",
  Workspace="<inherit|share|branch>",
  Prompt="[TERUKIRDO_ROLE: <role-id>]\nRead .agents/skills/terukirdo-roles/personas/<role-id>.md and execute:\n..."
)
```

### 4-Layer Fail-Closed `PreToolUse` & Dual-Mode `Stop` 런타임 방패 (`.agents/hooks/pre_tool_use_policy.py` & `stop_quality_gate.py`)
1. **Layer A (`v1.5.32` NUL-Byte Guard · `v1.5.30` `respond_pre_tool_decision` 명시적 `"decision"` 출구 · `v1.5.25` Fail-Closed Exit-0 방패 & `define_subagent` 무조건 차단)**: CLI `v1.5.30` 워크스페이스 `PreToolUse` 훅의 `"decision"` 생략 JSON 기본 `"allow"` 전환 및 `v1.5.25+` 비정상 종료 fail-open 변경에 대응해 `sys.dont_write_bytecode = True`(`__pycache__` 자동 소거), UTF-8-sig `load_input_strict()`, `CommandLine`/삭제 대상 내 `\x00`(`%00`) NUL 바이트 즉시 `"deny"` 차단(`v1.5.32`), `respond_pre_tool_decision(decision, reason)` 명시적 `"decision"` 단일 출구(7비트 ASCII `respond_json(ensure_ascii=True)`, 누락·미지 결정값은 즉시 `"deny"` 강등), 최상위 `BaseException` 트랩으로 모든 비정상 입력·예외를 `exit 0` `{"decision": "deny"}`로 봉쇄하며, `define_subagent` 및 `run_workflow`를 전 조건 `deny`로 원천 차단한다 (`#1890` Post-Revert KV-Cache & Anti-Abuse Shield).
2. **Layer B (`invoke_subagent` 캐리어 & 교차 모델 게이트)**: `TypeName`이 내장 4종(`self`, `research`, `browser`, `image-generator`) 이외이면 `#1890` 방패로 즉시 `deny`한다. `Prompt`에 `[TERUKIRDO_ROLE: <role-id>]`가 포함된 경우, 등록된 9개 정규 `role-id` 여부와 역할별 필수 `Model` 티어 일치 여부를 결정론적으로 검증한다.
3. **Layer B-Slash (`legion-commander` 슬래시 전용 3중 잠금)**: `role-id == "legion-commander"` 또는 `Role == "Legion Commander"` 호출 시 `Prompt`, `lastUserInput`, `transcript.jsonl` 최신 `USER_INPUT` 3곳에 `/agent-legion` 또는 `/legion` 슬래시 명령이 없으면 즉시 `deny`한다.
4. **Layer C (`v1.5.31`–`v1.5.32` `.com` 런처 · `posix_escape` · 토큰화 `(verb, rest)` · `file:`/`FileSystem::`/`Registry::` 삭제 · `@[label](path)` 인클루드 · `scratch/` 격리 및 Read-Only `ConversationService`/포매터/Env·래퍼/`.jj` VCS 방어)**: 서브에이전트 `transcript.jsonl` 부트스트랩 레코드에서 `[TERUKIRDO_ROLE: <role-id>]`를 추출하고, Windows `.com` 런처 정규화(`.exe`/`.cmd`/`.bat`/`.com`/`.ps1`), 비인용 POSIX 역슬래시 이스케이프 동사(`g\it`, `r\m`, `c\url`) 대 Windows 역슬래시 경로(`D:\...\build_tmp`) 간 엄격 정책 조화(`posix_escape`, `deny > force_ask > allow`), 정규화된 `(verb, rest)` 토큰화 `DENY`(`terraform destroy`, `dotnet ef database drop`, `format-volume`, `drop-database`)/`FORCE_ASK`(`terraform apply`, `kubectl apply|delete|rollout|scale`, `firebase deploy`, `gcloud app deploy`, `fastlane`, `dotnet ef database update`, `npm|yarn|pnpm install`, `pip|pip3 install`, `flutter|dart pub add|get`, `supabase db reset|push`), LHS 식별자 기반 `ENV_ASSIGN_RE` 슬래시 값 프리픽스·투명 POSIX 래퍼 박리 및 내부 훅 `git -c core.fsmonitor=false` 보호를 적용하여, 7개 Read-Only 역할(`legion-commander`, `ralph-orchestrator`, `terukirdo-plan`, `first-reviewer`, `tech-expert`, `universal-final-controller`, `final-approach-control`)에서는 `npm test`, `node --test`, `pytest`, `flutter test`, 읽기 전용 `agy`, `jj --ignore-working-copy` 읽기 하위 명령, `legion_radio.py` 스크립트 `argv`만 허용하고 `write_file`/`edit_file`/`notebook_edit`, 파일·Git 변이 셸 명령, 교차 셸 실행 하이재킹 환경변수(`ANTIGRAVITY_LS_*` 전 역할 `deny`, `EXEC_HIJACK_ENV_*` Read-Only `deny` / Write `force_ask`), PowerShell 동적 `& $var` / `. $var` 호출(RO `deny` / Write `force_ask`), 인라인 JS(`node -e`), 인플레이스 포매터(`ruff format`, `prettier --write`, `eslint --fix`), 스냅샷 변이(`--snapshot-update`, `--update-goldens`), HTTP/아카이브 쓰기(`curl -o`, `curl.com -o`, `c\url -o`, `wget`, `iwr -OutFile`, `tar -xf`), `( cmd )`/`$( cmd )` 그룹핑 우회, 및 비마스킹 루프백 `ConversationService` RPC를 즉시 `deny`한다. Write 역할(`agy-worker`, `legion-worker`)에도 비공존 Jujutsu(`.jj`) 최근접 조상 루트 탐색 및 대칭 `.git`/`.jj`/`.hg`/`.svn`(`GIT~1`/`JJ~1`/`HG~1`/`SVN~1`) VCS 내부 메타데이터 보호(`.jj` 전용 루트 Stop 게이트 청정 통과 포함), 단독 대화 `scratch/` 격리(`_is_isolated_brain_scratch_dir` — 워크스페이스 미연결 `brain/<conv_id>/scratch`에서 `$HOME/.git`·`$HOME/.jj` 상위 등반 차단 및 `PostToolUse`/`Stop` 게이트 청정 우회), 워크스페이스 규칙 `@[label](path)` 인클루드 경계 검증(`AGENTS.md`·`GEMINI.md`·`.agents/rules/*.md` 내 `..`·`~`·절대/UNC/`file:`/`http(s):`·외부 심볼릭 링크 차단), 전역/RCE `git config`·`git update-ref`·변이 `git symbolic-ref` `deny`(로컬 일반 `git config` 쓰기 `force_ask`, 읽기 `allow`), NTFS ADS(`:stream`·`::$DATA`), 예약 디바이스(`COM0`–`LPT9`, `COM¹²³`/`LPT¹²³`), RFC 8089 `file://` URI 및 `file:`·PowerShell `FileSystem::`·`Registry::`(`HKLM:`/`HKCU:` 등; `Env:`는 보존) 루트·VCS 삭제 `deny`, `cwd`-resolved 루트 삭제 `deny`, 및 `ConversationService`/`agy conversations clean` `force_ask`가 적용된다.

---

## 3. Single-Hop Tier 2 최적화 vs Multi-Partition 스폰 규칙

- **Single-Hop Tier 2 Optimization (단일 파티션 Tier 2 직할 조율)**:
  - 단일 파티션 일반 Tier 2 작업에서는 최상위 기본 에이전트 `Terukirdo`가 불필요한 중간 홉(`ralph-orchestrator` 별도 서브에이전트 스폰)을 생략하고 **직접 `Ralph Orchestrator` 역할을 겸임**하여 `terukirdo-plan`(`pro`), `agy-worker`(`inherit`), `first-reviewer`(`pro`), `tech-expert`(`pro`), `universal-final-controller`(`flash`), `final-approach-control`(`flash`)을 `TypeName="self"`로 직할 디스패치할 수 있다. 이를 통해 불필요한 컨텍스트 왕복 1홉과 쿼터를 절감하면서도 구현 주체와 검증 주체 간 교차 모델 분리 불변식을 100% 유지한다.
- **Spawned `ralph-orchestrator` (다중 파티션 `/agent-legion` Octa-Ralph & 격리 실행)**:
  - `/agent-legion`(또는 `/legion`) 슬래시 명령으로 가동되는 3계층 Octa-Ralph 군단 작전에서는 `legion-commander`(`self`, `Model="inherit"`)가 하위에 최대 8기의 독립 `ralph-orchestrator`(`self`, `Model="inherit"`, `MAX_CONCURRENT_RALPH = 8`) 인스턴스를 동시 스폰하여 각 파티션 분대를 지휘하게 한다. 대규모 Tier 3 과업 등에서 명시적 컨텍스트 격리가 필요한 경우에도 독립 `ralph-orchestrator`를 스폰할 수 있다.

---

## 4. 9-Role Operational Persona Matrix (Antigravity CLI `v1.5.32` · `v1.5.31` · `v1.5.30` · `v1.5.29` · `v1.5.28` · `v1.5.23` · `v1.5.20` · `v1.5.16` · `v1.5.12` Wire Baseline)

| Role ID (`role_id`) | Display Name | Carrier | `Model` Tier & Active Runtime Engine (`#2194`) | Access Mode | Slash-Only | Persona Template |
|---|---|---|---|---|---|---|
| `legion-commander` | Legion Commander | `self` | `inherit` (5-Mode Spine: `Gemini 4 Carbon` / `Gemini 4 Neon` / `Orchestrator` [`gemini-pro-orchestrator-neon`] / `Gemini 4 Hydrogen` / `Claude 5.5`) | `read_only` | `true` (`/agent-legion`, `/legion`) | [legion-commander.md](./personas/legion-commander.md) |
| `ralph-orchestrator` | Ralph Orchestrator | `self` | `inherit` (5-Mode Spine: parent session engine lossless propagation) | `read_only` | `false` | [ralph-orchestrator.md](./personas/ralph-orchestrator.md) |
| `terukirdo-plan` | Terukirdo Plan | `self` | `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | `read_only` | `false` | [terukirdo-plan.md](./personas/terukirdo-plan.md) |
| `agy-worker` | AGY Worker | `self` | `inherit` (5-Mode Spine implementation engine) | `write` | `false` | [agy-worker.md](./personas/agy-worker.md) |
| `legion-worker` | Legion Worker | `self` | `inherit` (5-Mode Spine Octa-Ralph partition worker) | `write` | `false` | [legion-worker.md](./personas/legion-worker.md) |
| `first-reviewer` | First Reviewer | `self` | `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | `read_only` | `false` | [first-reviewer.md](./personas/first-reviewer.md) |
| `tech-expert` | Tech Expert | `self` | `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | `read_only` | `false` | [tech-expert.md](./personas/tech-expert.md) |
| `universal-final-controller` | Universal Final Controller | `self` | `flash` (`Gemini 4 Hydrogen Tiered High` — `gemini-4-hydrogen-tiered-high`) | `read_only` | `false` | [universal-final-controller.md](./personas/universal-final-controller.md) |
| `final-approach-control` | Final Approach Control | `self` | `flash` (`Gemini 4 Hydrogen Tiered High` — `gemini-4-hydrogen-tiered-high`) | `read_only` | `false` | [final-approach-control.md](./personas/final-approach-control.md) |

> **Multi-Provider Cross-AI Spine Reference**: 상위 세션이 외부 카탈로그 모델(`Claude 5.5` [`claude-opus-5-5-*` / `claude-sonnet-5-5-*`]; 단독 `gemini-4-argon-*`, `gemini-3.8-flash-*`, `gpt-oss-120b-medium` 슬러그는 퇴역)로 기동된 경우, `Model="inherit"` 역할들이 해당 엔진을 그대로 계승하고 `Model="pro"`(`Gemini 4 Hydrogen Tiered XHigh`, `gemini-4-hydrogen-tiered-xhigh`) 및 `Model="flash"`(`Gemini 4 Hydrogen Tiered High`, `gemini-4-hydrogen-tiered-high`)가 이종 프로바이더 교차 검증을 수행한다.

---

## 5. Dual-Brain, Rework & Tactical Radio Core Invariants

1. **Subagent Handle Reuse (`send_message`, `v1.5.32` Timer/Status Reset & Raw UUID Hiding)**: 동일 과업/파티션 내 Rework 또는 재검증 시 기존 활성 서브에이전트의 `conversationId`에 `send_message(Recipient=conversationId, Message=...)`를 전송하여 파일 컨텍스트와 히스토리를 재사용한다 (`invoke_subagent` 중복 스폰 금지; CLI `v1.5.32`는 핸들 재사용 시 경과 타이머와 잔존 `stopped` 상태를 자동 리셋하고 `send_message` 요약에서 원시 UUID를 은닉함).
2. **No Finding Quota & 4-Element Defect Contract**: `first-reviewer`와 `tech-expert`는 의무 결함 할당량이 없으며(`Zero Finding Quota`), `REWORK REQUIRED`를 유발하는 모든 `P1`/`P2` 결함은 반드시 `[1. 위반된 계약/경계 + 2. 구체적 트리거 + 3. 현재 코드 파일·라인 근거 + 4. 실질적 피해]`의 4요소를 입증해야 한다.
3. **Baseline Test Integrity & Evidence Scope Isolation**: `agy-worker`, `legion-worker`, `universal-final-controller`, `final-approach-control`은 인가 없이 기존 `tests/**` 베이스라인 테스트를 변조·약화하는 행위를 엄격히 금지·적발하며, 오직 실제 프로덕션 diff와 원시 명령 실행 출력(`exit_code == 0`)만을 완료 증거로 인정한다.
4. **Peer Tactical Radio & Disjoint Partitioning**: Octa-Ralph 병렬 작전 시 `.agents/skills/agent-legion/scripts/partition_validator.py`로 `MAX_CONCURRENT_RALPH = 8` 및 파일 무충돌을 검증하고, `.agents/skills/agent-legion/scripts/legion_radio.py` SQLite WAL 게시판과 `send_message` 직통 호출벨로 분대 간 인터페이스를 동기화한다.

---

## 6. Issue `#1886`·`#2185` Defense & CLI `v1.5.19 ~ v1.5.32` Operational Primitives

1. **Issue `#1886` & `#1892` 3단계 클라이언트 안전 모니터 방어 (Atomic Multi-Edit `Edits` & Single-Command Shell Discipline)**:
   - Antigravity CLI `v1.5.20` ~ `v1.5.32` (`v1.5.31` · `v1.5.30` · `v1.5.29` 패리티)에서도 복합 셸 파이프라인이나 과도한 연속 파일 편집·도구 호출 시 사용자 쿼터로 동기 청구되는 3단계 클라이언트 안전 점검 파이프라인 — **Stage 1 (`agy_tool_safety` 로컬 매처) -> Stage 2 (`sir_flash_lite` 사전 점검, 버스트 시 `HTTP 429` 및 `+3.5–3.8s` 지연 발생) -> Stage 3 (`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` 최대 약 300K 미캐시 궤적 문자 재전송 심사)** — 이 작동한다 (`google-antigravity/antigravity-cli#1886`).
   - Write 역할(`agy-worker`, `legion-worker`)은 다중 헝크 파일 수정 시 `v1.5.22` 원자적 `edit_file(Path=..., Edits=[...])` 배치를 우선하여 파일당 안전 모니터 평가 횟수를 `N - 1`회 절감하고, 모든 9인 역할은 `run_command` 호출 시 불필요한 복합 셸 체이닝(`&&`, `;`) 남발을 지양하고 **독립 단일 명령(Standalone Command) 또는 전용 Python 검증 스크립트 1회 호출** 규율을 준수한다.
2. **CLI `v1.5.19 ~ v1.5.32` 운영 프리미티브 정합성**:
   - **Auth, Changelog, Quota, MDM Governance & Artifact Media Caps (`agy login --status`, `agy logout`, `agy changelog`, `agy usage`, `admin_settings.json`, `v1.5.22`~`v1.5.32`)**: 대화 개설 없이 `agy login [--no-browser|--status]`, `agy changelog`, `agy usage [--json] [--output-format text|json|stream-json]`으로 인증·변경내역·주간/5시간 쿼터를 즉시 조회하며, `v1.5.30`~`v1.5.32`에서는 내장 스킬이 `20,000`-토큰 사용자 커스터마이제이션 예산에서 제외되고, `AGY_CLI_AUTO_COMPACT_OVERRIDE`가 `/context`·사용량 표시기와 정합되며, 엔터프라이즈 MDM `admin_settings.json` 거버넌스(`agentControls`, `browserControls`, `mcpControls`, `featureControls`)와 최신 우선 `24 MiB` 아티팩트 미디어 한도 및 `50`페이지 PDF 토큰 추정 상한이 적용된다.
   - **Quiet Auto-Resume (`v1.5.19+`), Post-`send_message` Wakeup (`v1.5.22`), Reused Subagent Timer/Status Reset (`v1.5.32`) & Swarm Group Model Switch (`v1.5.31`)**: 백그라운드 태스크·서브에이전트 구동 및 `send_message` 전송 이후 유휴 정지 없이 자동 재개되며, `v1.5.32`에서는 서브에이전트 핸들 재사용(`send_message`) 시 경과 타이머와 잔존 `stopped` 상태가 리셋되고 `send_message` 요약에서 원시 UUID가 은닉된다(`Model` 티어는 `inherit | pro | flash | flash_lite` 4종 고정, `#2194`; 인가된 `swarm` 세션에서는 `v1.5.31` `action="model"`이 `name="all"` 또는 번호 그룹 프리픽스 일괄 전환 및 `stopped` 워커 추가 기상 턴 없는 즉시 복귀를 지원).
   - **`respond_pre_tool_decision`, `.com`/`posix_escape`/Tokenized/`file:`/`FileSystem::`/NUL Guards, `@[label](path)` & `scratch/` Isolation, `rootConversationId`, `overwriteResult` & Dual-Mode `StopHookResult` (`v1.5.21`~`v1.5.32`)**: `pre_tool_use_policy.py`는 `respond_pre_tool_decision`으로 모든 출구에 명시적 `"decision"`을 보장하고, `.com` 런처 정규화·`posix_escape` 동사 대 Windows 경로 조화·토큰화 `(verb, rest)` `DENY`/`FORCE_ASK`·`\x00` NUL 가드·`file:`/`FileSystem::`/`Registry::` 삭제 방어·단독 대화 `scratch/` 격리(`$HOME/.git`·`$HOME/.jj` 등반 방지)를 수행하며, `validate_harness.py`는 `@[label](path)` 워크스페이스 규칙 인클루드 탈출을 검증한다. 또한 자식 로컬 사용자 입력 부재 시에만 `rootConversationId`를 읽기 전용 부모 슬래시/세션 의도 폴백으로 참조하며(`_resolve_active_role`·쓰기 경로 확장 절대 금지), 복합 명령 세그먼트별 `deny > force_ask > allow` 검증·교차 셸 `ENV_ASSIGN_RE`/`EXEC_HIJACK_ENV_*`/래퍼/`& $var` 가드·비공존 `.jj` VCS 및 `git config` 가드·`edit_file` 기존 시크릿 1회성(`v1.5.28`) `force_ask`를 강제한다. `post_tool_use_review.py`는 `run_command` 원시 어셈블리 출력을 `overwriteResult`로 마스킹(`#2185`, 단독 `scratch/` 시 git 상태 조회 생략)하며, `stop_quality_gate.py`는 라이브 `Stop` protojson에서 엄격한 `{"decision", "reason"}`(`"status"` 미포함; 자식 `rootConversationId` `MEMORY.md` 면제 및 `.jj` 전용 루트·단독 `scratch/` 청정 통과)을 방출한다.
   - **Conversation Lifecycle & Atomic Storage Compaction (`agy conversations list | clean | compact`, `v1.5.30` `-shm`/`-wal` 원자적 롤백)**: 유휴 저장 대화 및 자식 서브에이전트 궤적 조회·정리(`list`, `clean`)와 `-shm`/`-wal` 저널 원자적 롤백을 보장하는 백업 보존형 턴 메타데이터 중복 제거 압축(`compact`)을 지원한다.
   - **High-Effort Reasoning (`--effort none | low | medium | high | xhigh | max`)**: 로컬·동적(`v1.5.28`) `Orchestrator`, `customModels`, 및 `gemini-api://` 엔드포인트에서 `--effort` / `thinkingLevel`의 `none`~`xhigh`/`max` 추론 강도가 Gemini Developer API 코덱에 직접 매핑된다.
   - **ACP `/usage`, Per-Session `AGY_CLI_AUTO_COMPACT_OVERRIDE`, `session/list` `cwd` Filtering, `session/fork` · `_meta.jetbrains.air.fork` & Cross-App Session Isolation (`agy acp` JSON-RPC `-32002` / `-32602`, `v1.5.20`~`v1.5.32`) + Headless `--conversation` Fail-Fast**: `agy acp`는 `/usage` 조회(`v1.5.31`), 세션별 `AGY_CLI_AUTO_COMPACT_OVERRIDE` 및 `session/list` `cwd` 필터링(`-32602`, `v1.5.32`), 최상위 세션 `session/fork` 및 턴별 `_meta.jetbrains.air.fork`를 지원하고 미존재/타 앱 세션 요청 시 즉시 `-32002` 에러로 격리하며, 헤드리스 `-p` / `stream-json` 실행 시 존재하지 않는 `--conversation <id>`에 대해 즉시 비-0 종료 코드(Non-Zero Fail-Fast)로 실패한다.

---

## 7. Helium Codex Operator Sub-Skill (`STRICT SLASH-COMMAND ONLY: /codex or /codex-worker`)

외부 OpenAI Codex GPT 워커(`codex exec` / `codex exec resume` / `codex exec review`)를 테르키르도의 통제된 수족(Heterologous GPT Limb)으로 부릴 때는 **오직 주인님의 명시적 `/codex` (기본 슬래시 명령, `.agents/skills.json` -> [docs/harness/slash-skills/codex/SKILL.md](../../../docs/harness/slash-skills/codex/SKILL.md)) 또는 `/codex-worker` (별칭) 슬래시 입력 시에만 가동이 허용**되며(자연어 대화 발동 절대 금지 — `pre_tool_use_policy.py` 물리 차단; 자연어 요청 시 `"/codex <지시사항>"` 입력 안내), 원시 `codex` CLI 직접 실행이 전면 `deny`되므로(`--version`/`--help` 제외) 반드시 2계층 **`Helium Codex Operator`** 서브스킬 매뉴얼([codex-worker.md](./sub-skills/codex-worker.md))과 100% Python stdlib 브리지(`scripts/harness/codex_worker.py`)를 사용한다:

1. **Slash-Only 2-Tier Untagged `TypeName="self"` Controller Dispatch**: 주인님의 `/codex` 또는 `/codex-worker` 입력이 검증되면 `Terukirdo`는 `[TERUKIRDO_ROLE: ...]` 태그를 부착하지 않고 `Prompt` 상단에 `/codex ...`를 전달하는 `invoke_subagent(TypeName="self", Model="inherit"|"flash", Role="Helium Codex Operator", Prompt="/codex ...\nRead .agents/skills/terukirdo-roles/sub-skills/codex-worker.md ...")`를 스폰하며(부모 세션이 `Gemini Helium`이면 `Model="inherit"`, `Gemini 4 Carbon`/`Gemini 4 Neon`/`Orchestrator`/`Gemini 4 Hydrogen`/`Claude 5.5`이면 `Model="flash"`), 반환된 `conversationId`를 `send_message`로 최대 3라운드 Rework 동안 재사용한다.
2. **Scratch `--prompt-file` & Hardened Subprocess Containment**: 오퍼레이터는 `<artifactDirectoryPath>/scratch/codex_prompt_<round>.md`에 UTF-8 프롬프트를 기록한 뒤 단독 `python -X utf8 scripts/harness/codex_worker.py <preflight|exec|resume|review>` 명령을 호출한다(`exec`/`resume`/`review`/`preflight --live-probe`는 검증된 사용자 `/codex` | `/codex-worker` 입력이 없으면 `pre_tool_use_policy.py`에서 즉시 `deny`, 무토큰 로컬 `preflight`만 슬래시 없이 허용). 브리지는 Windows `winreg` `OpenAI.Codex_*` 네이티브 `.exe`(`>= 0.39.0`, `.cmd`/`.bat` 거부) 탐색, 자식 환경변수 정화·시크릿 마스킹, Win32 Job Object(`0x2000 | 0x400`) 프로세스 트리 격리, Layer-3 재귀 서브에이전트 킬스위치, 실행 전후 `.git/**`·보호 경로·VCS `HEAD`/ref/인덱스·심볼릭 링크/정션·`--allowed-file` 무결성 감사, 및 `<= 16,384` B 7비트 ASCII RFC 9457 JSON 봉투(`exit 0..4`)를 강제한다(`READ_ONLY_ROLES`는 읽기 전용 호출만 허용).
