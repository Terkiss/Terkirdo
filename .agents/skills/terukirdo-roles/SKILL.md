---
name: terukirdo-roles
description: 'Zero-Tax 9-Role Operational Persona Engine & Slash-Only Helium Codex (/codex, /codex-worker) + Helium Hermes (/hermes, /hermes-worker) Operator Bridges for Terukirdo Protocol v6.0. Provides the 9 role persona templates (Legion Commander, Ralph Orchestrator, Terukirdo Plan, AGY Worker, Legion Worker, First Reviewer, Tech Expert, Universal Final Controller, Final Approach Control) plus STRICT SLASH-COMMAND ONLY Helium Codex Operator (sub-skills/codex-worker.md & scripts/harness/codex_worker.py for OpenAI Codex GPT codex exec, resume, review worker tasks) and Helium Hermes Operator (sub-skills/hermes-worker.md & scripts/harness/hermes_worker.py for multi-provider frontier & local dual-GPU llama-server Hermes Agent worker orchestration) over Antigravity 1.00x TypeName="self" subagents (inherit, pro, flash).'
---

# Terukirdo Roles (Zero-Tax 9-Role Operational Persona Engine — Terukirdo Protocol v6.0)

`.agents/skills/terukirdo-roles/`는 **Terukirdo Protocol v6.0**의 9대 실무 연산 역할(Operational Personas)을 온디맨드 점진적 공개(Progressive Disclosure) 스킬로 정의하고, Antigravity CLI의 **1.00x 기본 내장 서브에이전트 캐리어(`TypeName="self"`)** 위에서 구동하는 핵심 역할 엔진이다.

---

## 1. `.agents/agents/*` 영구 퇴역 배경 및 `2026-11-30` 서버 측 Revert 이후 유지 근거 (`google-antigravity/antigravity-cli#1890`)

Antigravity CLI `v1.5.17+`~`v1.5.19` 당시 `.agents/agents/*`, 플러그인 에이전트, 또는 `define_subagent`로 정의된 커스텀 에이전트는 서버 측 궤적에 `agentScript=true` 플래그가 부여되어 토큰당 `4.00x`의 Gemini 쿼터 배수(KV 캐시 단절 합산 실측 `5.74x` 소모 — `google-antigravity/antigravity-cli#1890`)가 차감되었다. 비록 Google이 **`2026-11-30` (`2026-11-30T06:00:32Z`) 서버 측 `4.00x` 과금 배수를 공식 철회(Revert)**하였으나, 업스트림이 *"We will look into additional ways to curtail abuse"*라고 명시한 점과 구조적 캐시 효율 격차로 인해 **Antigravity CLI `v1.5.20` ~ `v1.6.3` (`v1.6.2` · `v1.6.1` · `v1.6.0` · `v1.5.32` · `v1.5.31` · `v1.5.30` · `v1.5.29` · `v1.5.28` · `v1.5.23` 호환, `AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` 23종 활성 슬러그 [`Gemini Helium` `gemini-helium-{low,medium,high,xhigh}` 4종 신설], `1-A` 4-Tier `Model` 물리 잠금 및 `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` 17종 개인 계정 Gemini 피커 표시명 분리, 역사적 `AGY_CLI_V1532_CATALOG_MODELS` 20종 보존, 내장 스킬 제외 `20,000`-토큰 사용자 커스터마이제이션 예산, `google-antigravity` Python SDK `0.1.24` 정합) 하에서도 내장 `invoke_subagent(TypeName="self", ...)` 아키텍처를 영구 유지**한다:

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
1. **Layer A (`respond_pre_tool_decision` 단일 출구 · Fail-Closed Exit-0 · NUL Guard & `define_subagent` 차단)**: `sys.dont_write_bytecode = True`, UTF-8-sig `load_input_strict()`, `\x00`/`%00` 즉시 `"deny"`(`v1.5.32`), `respond_pre_tool_decision(decision, reason)` 명시적 `"decision"` ASCII 단일 출구(`v1.5.30` `"decision"` 생략 시 `"allow"` 전환 방어), 최상위 `BaseException -> exit 0 {"decision": "deny"}`(`v1.5.25+`), 및 `define_subagent`/`run_workflow` 영구 `deny`(`#1890`)를 강제한다.
2. **Layer B (`invoke_subagent` 캐리어 & 교차 모델 게이트)**: 내장 4종(`self`, `research`, `browser`, `image-generator`) 외 `TypeName`을 `deny`하고, `[TERUKIRDO_ROLE: <role-id>]` 포함 시 9개 정규 `role-id`와 필수 `Model` 티어 일치를 검증한다.
3. **Layer B-Slash (`/agent-legion`, `/codex`, `/hermes` 슬래시 전용 3중 잠금)**: `legion-commander`(`Prompt` + 사용자 `/agent-legion`|`/legion`), 무태그 `Helium Codex Operator`(`/codex`|`/codex-worker`), 및 무태그 `Helium Hermes Operator`(`/hermes`|`/hermes-worker`)는 `Prompt`와 검증된 사용자 입력(`lastUserInput` / `transcript.jsonl` / 자식 `rootConversationId` 읽기 전용 폴백) 일치가 없으면 즉시 `deny`한다.
4. **Layer C (`.com`/`posix_escape`/토큰화/`15+4`+`HERMES_*` 환경변수/`agy` 데몬·플러그인/`file:`/`FileSystem::`/`.jj`/시크릿 방어)**: `.com` 런처 정규화, 비인용 `posix_escape` 동사 대 Windows 경로 조화, 토큰화 `(verb, rest)` `DENY`/`FORCE_ASK`, `ENV_ASSIGN_RE`·투명 래퍼 박리, 원시 `codex`/`hermes` CLI 및 `.hermes/.env`·`auth.json`·`config.yaml`·`hermes_secret_port` 셸 읽기 전 역할 `deny`, 내부 훅 `git -c core.fsmonitor=false`를 강제한다. 7개 Read-Only 역할은 `npm test`, `node --test`, `pytest`, `flutter test`, 허용 플래그 `agy`(`server|remote-control status`·`plugin(s) validate`·`agent(s)` 포함), `jj --ignore-working-copy`, `legion_radio.py`, 읽기 전용 `codex_worker.py`/`hermes_worker.py`만 허용하고 `FILE_WRITE_TOOLS`, 파일·Git 변이, 실행 하이재킹 환경변수(`ANTIGRAVITY_LS_*` 전 역할 `deny`; `15+4` 매트릭스·`HERMES_*`·`EXEC_HIJACK_ENV_*` 및 `{HG, DIFF, MERGE, PWD}` `export`/`set -a` RO `deny` / Write `force_ask`), `& $var`, `node -e`, 인플레이스 포매터, `--snapshot-update`/`--update-goldens`, `curl -o`/`wget`/`tar -xf`, 및 `ConversationService` RPC를 `deny`한다. Write 역할에도 비공존 `.jj` 루트·`VCS_INTERNAL_NAMES`(`GIT~1`–`SVN~1`) 보호, 단독 `scratch/` 격리, `@[label](path)`·Windows NTFS `os.path.isjunction` 및 `parse_jsonc_bytes`(UTF-8 BOM/JSONC `mcp_config.json`·`plugin.json`) 격리, 전역/RCE `git config`·`git update-ref`·변이 `symbolic-ref` `deny`, NTFS ADS·예약 디바이스(`COM0`–`LPT9`)·`file:`/`FileSystem::`/`Registry::` 루트 삭제 `deny`, `cli-server.lock` 비정규/리파스 `deny`, 및 `agy`(`-c` 불리언 분리·23개 2인자 플래그 정합) `server`/`remote-control`/`--hub`/`plugin(s) install|uninstall|enable|disable|import`/`mcp add|remove|enable|disable`/`auth.json`/`ConversationService` `force_ask`가 적용된다.

---

## 3. Single-Hop Tier 2 최적화 vs Multi-Partition 스폰 규칙

- **Single-Hop Tier 2 Optimization (단일 파티션 Tier 2 직할 조율)**:
  - 단일 파티션 일반 Tier 2 작업에서는 최상위 기본 에이전트 `Terukirdo`가 불필요한 중간 홉(`ralph-orchestrator` 별도 서브에이전트 스폰)을 생략하고 **직접 `Ralph Orchestrator` 역할을 겸임**하여 `terukirdo-plan`(`pro`), `agy-worker`(`inherit`), `first-reviewer`(`pro`), `tech-expert`(`pro`), `universal-final-controller`(`flash`), `final-approach-control`(`flash`)을 `TypeName="self"`로 직할 디스패치할 수 있다. 이를 통해 불필요한 컨텍스트 왕복 1홉과 쿼터를 절감하면서도 구현 주체와 검증 주체 간 교차 모델 분리 불변식을 100% 유지한다.
- **Spawned `ralph-orchestrator` (다중 파티션 `/agent-legion` Octa-Ralph & 격리 실행)**:
  - `/agent-legion`(또는 `/legion`) 슬래시 명령으로 가동되는 3계층 Octa-Ralph 군단 작전에서는 `legion-commander`(`self`, `Model="inherit"`)가 하위에 최대 8기의 독립 `ralph-orchestrator`(`self`, `Model="inherit"`, `MAX_CONCURRENT_RALPH = 8`) 인스턴스를 동시 스폰하여 각 파티션 분대를 지휘하게 한다. 대규모 Tier 3 과업 등에서 명시적 컨텍스트 격리가 필요한 경우에도 독립 `ralph-orchestrator`를 스폰할 수 있다.

---

## 4. 9-Role Operational Persona Matrix (Antigravity CLI `v1.6.3` · `v1.6.2` · `v1.6.1` · `v1.6.0` · `v1.5.32` · `v1.5.31` · `v1.5.30` · `v1.5.29` · `v1.5.28` · `v1.5.23` · `v1.5.20` · `v1.5.16` · `v1.5.12` Wire Baseline)

| Role ID (`role_id`) | Display Name | Carrier | `Model` Tier & Active Runtime Engine (`#2194`) | Access Mode | Slash-Only | Persona Template |
|---|---|---|---|---|---|---|
| `legion-commander` | Legion Commander | `self` | `inherit` (6-Mode Spine: `Gemini 4 Carbon` / `Gemini 4 Neon` / `Gemini Helium` / `Orchestrator` [`gemini-pro-orchestrator-neon`] / `Gemini 4 Hydrogen` / `Claude 5.5`) | `read_only` | `true` (`/agent-legion`, `/legion`) | [legion-commander.md](./personas/legion-commander.md) |
| `ralph-orchestrator` | Ralph Orchestrator | `self` | `inherit` (6-Mode Spine: parent session engine lossless propagation) | `read_only` | `false` | [ralph-orchestrator.md](./personas/ralph-orchestrator.md) |
| `terukirdo-plan` | Terukirdo Plan | `self` | `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | `read_only` | `false` | [terukirdo-plan.md](./personas/terukirdo-plan.md) |
| `agy-worker` | AGY Worker | `self` | `inherit` (6-Mode Spine implementation engine) | `write` | `false` | [agy-worker.md](./personas/agy-worker.md) |
| `legion-worker` | Legion Worker | `self` | `inherit` (6-Mode Spine Octa-Ralph partition worker) | `write` | `false` | [legion-worker.md](./personas/legion-worker.md) |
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

## 6. Issue `#1886`·`#2185` Defense & CLI `v1.5.19 ~ v1.6.3` Operational Primitives

1. **Issue `#1886` & `#1892` 3단계 클라이언트 안전 모니터 방어 (Atomic Multi-Edit `Edits`, `16` Parallel Calls & Single-Command Shell Discipline)**:
   - Antigravity CLI `v1.5.20` ~ `v1.6.3` (`v1.6.2` · `v1.6.1` · `v1.6.0` · `v1.5.32` · `v1.5.31` · `v1.5.30` · `v1.5.29` 호환)에서도 복합 셸 파이프라인이나 과도한 연속 파일 편집·도구 호출 시 사용자 쿼터로 동기 청구되는 3단계 클라이언트 안전 점검 파이프라인 — **Stage 1 (`agy_tool_safety` 로컬 매처) -> Stage 2 (`sir_flash_lite` 사전 점검, 버스트 시 `HTTP 429` 및 `+3.5–3.8s` 지연 발생) -> Stage 3 (`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` 최대 약 300K 미캐시 궤적 문자 재전송 심사)** — 이 작동한다 (`google-antigravity/antigravity-cli#1886`).
   - Write 역할(`agy-worker`, `legion-worker`)은 다중 헝크 파일 수정 시 `v1.5.22` 원자적 `edit_file(Path=..., Edits=[...])` 배치를 우선하여 파일당 안전 모니터 평가 횟수를 `N - 1`회 절감하고(`v1.6.2` 턴당 최대 `16`개 병렬 안전 도구 호출 및 전체 덮어쓰기 CRLF 줄바꿈 보존 활용), 모든 9인 역할은 `run_command` 호출 시 불필요한 복합 셸 체이닝(`&&`, `;`) 남발을 지양하고 **독립 단일 명령(Standalone Command) 또는 전용 Python 검증 스크립트 1회 호출** 규율을 준수한다.
2. **CLI `v1.5.19 ~ v1.6.3` 운영 프리미티브 정합성**:
   - **Auth, Quota, `agy server`/`agentview`, MDM, `60s` Subagent Timeout, `64 MiB` Media & `read_file` (`v1.5.22`~`v1.6.3`)**: `agy login [--no-browser|--status]`, `agy changelog`, `agy usage [--json]`, `agy server status`, `agy remote-control status`, `agy agent(s)` 즉시 조회, 내장 스킬 제외 `20,000`-토큰 예산, `AGY_CLI_AUTO_COMPACT_OVERRIDE` 및 스킬 인지 컨텍스트 압축(`v1.6.2`), MDM `admin_settings.json`(`v1.6.2` `ask > allow` 저장 권한 우선, `v1.6.3` `--dangerously-skip-permissions`/`--sandbox` 관리자 정책 경합 차단·원격 프리셋 우선), `24 MiB` 미디어(개인 계정 Gemini 세션 `64 MiB`, `v1.6.2`) / `50`p PDF 상한, 비대화형 서브에이전트 `60s` 승인 타임아웃(`.agents/hooks*`·`skills.json` 무-`force_ask`), `read_file` `<line>:` 생략 및 멀티모달 옵션, JSONC + UTF-8 BOM `mcp_config.json`·`plugin.json` 허용(`parse_jsonc_bytes`), 중첩 비추적 Git 저장소 워크트리 스킵·`--remote-agent` `/diff` & `/rewind`·비재시도 모델 미가용/TLS 대 재시도 print 타임아웃(`v1.6.3`), 포터블 `1.1.0` `UserPromptSubmit` 로컬 스크립트 검증, 및 `sync_skills_json` 비파괴 병합을 지원한다.
   - **Auto-Resume (`v1.5.19+`), `send_message` Wakeup (`v1.5.22`), Timer Reset (`v1.5.32`) & Swarm Group Switch (`v1.5.31`)**: `send_message` 핸들 재사용 시 경과 타이머·`stopped` 상태 리셋 및 원시 UUID 은닉(`Model` `inherit | pro | flash | flash_lite` 4종 고정, `#2194`; `swarm` `action="model"` `name="all"`/그룹 스왑 지원).
   - **Hook Output & Post/Stop Hygiene (`v1.5.21`~`v1.6.1`)**: 복합 세그먼트 `deny > force_ask > allow`, 자식 로컬 입력 부재 시 전용 `rootConversationId` 읽기 전용 부모 슬래시 폴백, `edit_file` 기존 시크릿 1회성(`v1.5.28`) `force_ask`, `post_tool_use_review.py` 원시 어셈블리 `overwriteResult` 마스킹(`#2185`), 및 `stop_quality_gate.py` 라이브 `StopHookResult` protojson `{"decision", "reason"}`(`"status"` 미포함; `.jj`-only·단독 `scratch/` 클린 바이패스)을 강제한다.
   - **Conversations, `--effort` & ACP (`v1.5.20`~`v1.5.32`)**: `agy conversations list | clean | compact`(`-shm`/`-wal` 원자적 롤백), `--effort none | low | medium | high | xhigh | max` 코덱 매핑, `agy acp` `/usage`·`session/list` `cwd` 필터(`-32602`)·`session/fork`(`-32002` 세션 격리), 및 헤드리스 미존재 `--conversation <id>` 즉시 실패를 지원한다.

---

## 7. Helium Codex Operator Sub-Skill (`STRICT SLASH-COMMAND ONLY: /codex or /codex-worker`)

외부 OpenAI Codex GPT 워커(`codex exec` / `codex exec resume` / `codex exec review`)를 테르키르도의 통제된 수족(Heterologous GPT Limb)으로 부릴 때는 **오직 주인님의 명시적 `/codex` (기본 슬래시 명령, `.agents/skills.json` -> [docs/harness/slash-skills/codex/SKILL.md](../../../docs/harness/slash-skills/codex/SKILL.md)) 또는 `/codex-worker` (별칭) 슬래시 입력 시에만 가동이 허용**되며(자연어 대화 발동 절대 금지 — `pre_tool_use_policy.py` 물리 차단; 자연어 요청 시 `"/codex <지시사항>"` 입력 안내), 원시 `codex` CLI 직접 실행이 전면 `deny`되므로(`--version`/`--help` 제외) 반드시 2계층 **`Helium Codex Operator`** 서브스킬 매뉴얼([codex-worker.md](./sub-skills/codex-worker.md))과 100% Python stdlib 브리지(`scripts/harness/codex_worker.py`)를 사용한다:

1. **Slash-Only 2-Tier Untagged `TypeName="self"` Controller Dispatch**: 주인님의 `/codex` 또는 `/codex-worker` 입력이 검증되면 `Terukirdo`는 `[TERUKIRDO_ROLE: ...]` 태그를 부착하지 않고 `Prompt` 상단에 `/codex ...`를 전달하는 `invoke_subagent(TypeName="self", Model="inherit"|"flash", Role="Helium Codex Operator", Prompt="/codex ...\nRead .agents/skills/terukirdo-roles/sub-skills/codex-worker.md ...")`를 스폰하며(부모 세션이 `Gemini Helium`이면 `Model="inherit"`, `Gemini 4 Carbon`/`Gemini 4 Neon`/`Orchestrator`/`Gemini 4 Hydrogen`/`Claude 5.5`이면 `Model="flash"`), 반환된 `conversationId`를 `send_message`로 최대 3라운드 Rework 동안 재사용한다.
2. **Scratch `--prompt-file` & Hardened Subprocess Containment**: 오퍼레이터는 `<artifactDirectoryPath>/scratch/codex_prompt_<round>.md`에 UTF-8 프롬프트를 기록한 뒤 단독 `python -X utf8 scripts/harness/codex_worker.py <preflight|exec|resume|review>` 명령을 호출한다(`exec`/`resume`/`review`/`preflight --live-probe`는 검증된 사용자 `/codex` | `/codex-worker` 입력이 없으면 `pre_tool_use_policy.py`에서 즉시 `deny`, 무토큰 로컬 `preflight`만 슬래시 없이 허용). 브리지는 Windows `winreg` `OpenAI.Codex_*` 네이티브 `.exe`(`>= 0.39.0`, `.cmd`/`.bat` 거부) 탐색, 자식 환경변수 정화·시크릿 마스킹, Win32 Job Object(`0x2000 | 0x400`) 프로세스 트리 격리, Layer-3 재귀 서브에이전트 킬스위치, 실행 전후 `.git/**`·보호 경로·VCS `HEAD`/ref/인덱스·심볼릭 링크/정션·`--allowed-file` 무결성 감사, 및 `<= 16,384` B 7비트 ASCII RFC 9457 JSON 봉투(`exit 0..4`)를 강제한다(`READ_ONLY_ROLES`는 읽기 전용 호출만 허용).

---

## 8. Helium Hermes Operator Sub-Skill (`STRICT SLASH-COMMAND ONLY: /hermes or /hermes-worker`)

다중 프론티어 프로바이더(`auto`, 무제한 구독 단일 동시성 `coral`/`coralbricks` [`coralbricks` / `deepseek-v4.1-flash-abliterated-value`, 격리 프로필 `-p uc790-ub3d9-01-ud300`, 기본 최대 추론 `--reasoning max`], `deepseek*`, `qwen*`, `gpt*`, `luna*`) 및 로컬 듀얼 GPU `llama-server`(`iq4` [`Qwen3.8-27B-IQ4_XS`], `12g` [`Offrail-27B-12G`], `8g` [`Offrail-27B-8G`] on `http://127.0.0.1:8899/v1`) 기반 `Hermes Agent v1.0.7` 워커를 구동할 때는 **오직 주인님의 명시적 `/hermes` (기본 슬래시 명령, `.agents/skills.json` -> [docs/harness/slash-skills/hermes/SKILL.md](../../../docs/harness/slash-skills/hermes/SKILL.md)) 또는 `/hermes-worker` (별칭) 슬래시 입력 시에만 가동이 허용**되며(자연어 발동 금지 · `/ultimate-make` 선행 요건 없음 · 원시 `hermes` CLI 및 `.hermes/.env`·`auth.json`·`config.yaml` 읽기 전면 `deny` · `scripts/hermes_disasm.py` & `scripts/hermes_guest.py`는 독립 보존), 반드시 **`Helium Hermes Operator`** 매뉴얼([hermes-worker.md](./sub-skills/hermes-worker.md))과 100% Python stdlib 브리지(`scripts/harness/hermes_worker.py`)를 사용한다:

1. **Slash-Only 2-Tier Untagged `TypeName="self"` Controller Dispatch**: 검증된 `/hermes` 또는 `/hermes-worker` 입력 시 `Terukirdo`는 `[TERUKIRDO_ROLE: ...]` 없이 `Prompt` 상단에 `/hermes ...`를 전달하는 `invoke_subagent(TypeName="self", Model="inherit"|"flash", Role="Helium Hermes Operator", Prompt="/hermes ...\nRead .agents/skills/terukirdo-roles/sub-skills/hermes-worker.md ...")`를 스폰(`Gemini Helium` 부모 세션 시 `Model="inherit"`, 그 외 `Model="flash"`)하고 `conversationId`를 `send_message`로 최대 3라운드 Rework 동안 재사용한다.
2. **Gateway Wire Safety, CoralBricks `Concurrency = 1` FIFO Lock, High-Reasoning Budget/Session Recovery, Loopback SSRF Guard & `T12` Zero-Tool Containment**: 오퍼레이터는 `<artifactDirectoryPath>/scratch/hermes_prompt_<round>.md`에 UTF-8 무-BOM 프롬프트를 기록해 단독 `python -B -X utf8 scripts/harness/hermes_worker.py <preflight|exec|resume|review>`를 호출한다. 브리지는 `--no-restore-cwd`·`--run-budget`을 배제하고 `--in <cwd>`·`--query-file -`·비이탈 Win32 Job Object(`0x2000 | 0x0400`)·CoralBricks 전역 단일 동시성(`Concurrency = 1`) 스냅샷 선행 FIFO 잠금(`provider_coralbricks_concurrency_1.lock`, 대기 초과 시 `409` `provider-concurrency-locked` `exit 4`)·고추론(`xhigh`/`max`/`ultra`) 자동 예산/턴 스케일링(`exec` `workspace-write` `600s/300s/48`턴, `resume` `480s/300s`, `read-only`/`review` `360s/240s`; 일반 추론 `0-diff`)·ANSI 제거 `stderr` 세션 ID 폴백 추출 및 무위반(`violations == []`) `408`/`504`/`502`/`422` 복구용 세션 영속화(`403`/무결성/`T12` 위반 시 미저장)·`review` `--ignore-cr-at-eol` 및 `--uncommitted` 코드 우선 정규 미추적 파일 unified diff 병합·리터럴 루프백 `--base-url`(`127.0.0.1`/`::1`, `CWE-918`) + `0.5s` 오프라인 패스트페일(무단 모델 스왑 금지)·`HERMES_*`/`XAI_*` 정화(`CORALBRICKS_API_KEY`/`CORAL_SUBSCRIPTION_KEY` 클라우드 허용·로컬 제거)·`T12` `tool_use` 킬스위치·외부 원자적 세션 스토어(동결 정책 `resume` 재생)·`0.5s` 사후 정적 이중 SHA-256 감사·`<= 16,384` B 7비트 ASCII RFC 9457 JSON 봉투(`exit 0..4`)를 강제한다.
