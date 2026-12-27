---
trigger: always_on
---

# Safety Policies and Invariants

This document outlines the safety guardrails, commands classifications, and permission priorities.

## Permission Hierarchy

1. **Platform Permission Engine** (1st line of defense)
2. **PreToolUse Hook** (2nd line of defense - runtime command & subagent invocation checking)
3. **Execution Card Scope** (3rd line of defense - allowed/forbidden files check)
4. **Review/Controller Gates** (4th line of defense - evidence validation)

## Command Classification Rules

### 1. DENY (Strictly Prohibited)
The following actions must be blocked by hooks immediately:
- **`run_workflow` Tool Invocation**: Unconditionally **DENIED** across all modes and prompts.
- **`define_subagent` & Non-Built-in `invoke_subagent` (`#1890`)**: Any `define_subagent` call or `invoke_subagent` outside `self | research | browser | image-generator` is **DENIED**.
- **Unprompted `swarm` Tool Invocation**: **DENIED** outside explicit `/swarm` sessions or dual-anchored `UltimateMake` Phase 2+3 planning sessions.
- **Conversational `legion-commander` (`agent-legion`)**: **DENIED** without an explicit `/agent-legion` or `/legion` user slash command.
- `rm -rf /` or `rm -rf <workspace root>`
- `git reset --hard`, `git checkout -- <path>`, `git update-ref`, mutating `git symbolic-ref`, and `--global`/`--system`/RCE `git config`
- `git clean` in any form except pure dry-run (`-n` / `--dry-run` without `-f`, `--force`, or `--no-dry-run`)
- `Format-Volume`, `dotnet ef database drop` / `Drop-Database`, `terraform destroy`
- Direct modifications or deletions under `.git/`, `.jj/`, `.hg/`, or `.svn/` (`VCS_INTERNAL_NAMES`, `GIT~1`/`JJ~1`/`HG~1`/`SVN~1`)
- Control-plane env tampering (`ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CSRF_TOKEN`) across all roles, and `EXEC_HIJACK_ENV_*` / dynamic `& $var` in `READ_ONLY_ROLES`
- Workspace escape (modifying files outside allowed workspace folders)
- Writing literal API keys / secret tokens directly into code files (except documentation; existing hardcoded secret removal/modification follows `FORCE_ASK`)

### 2. FORCE_ASK (Explicit Confirmation Required)
The following actions require explicit user review and confirmation before execution:
- Removing or modifying existing hardcoded API keys / secret tokens, including `edit_file` `Target` / `Edits[*].Target` matches on non-`.md` files (사용자가 의도적으로 배치한 기본값일 수 있음)
- `terraform apply`, `kubectl apply/delete/rollout/scale`, `firebase deploy`, `gcloud app deploy`, `fastlane deliver/supply/pilot`
- `git commit`, local benign `git config` writes, and inline `git -c <exec_key>=...` / `--exec-path` / `--config-env`
- Write-role execution-hijacking env assignments (`EXEC_HIJACK_ENV_*`), privilege wrappers (`sudo`/`doas`/`runas`), and dynamic PowerShell `& $var` / `. $var`
- Database migrations (`supabase db push`, `dotnet ef database update`), production config changes, and package installs (`npm install`, `pip install`, `pub get`)
- **Hermes CLI 미설치·미구동 시 역공학 요청 (`Exit Code 2`)**: 직접 디스어셈블 폴백을 금지하고 즉시 멈춰 `[FORCE_ASK: HERMES_UNAVAILABLE]`로 주인님께 질문한다.

### 3. ALLOW (Automatically Permitted)
- Read-only actions (`git status`, `git diff`, `git diff --check`, `git clean -n`)
- Local build, lint, and test runs
- Filesystem editing within the authorized workspace scope

## Native Swarm & Workflow Guardrails (Terukirdo Protocol v6.0 / CLI v1.5.16+ Alignment)

- **`run_workflow` Hard-Deny**: `.agents/hooks/pre_tool_use_policy.py` denies every `run_workflow` call, and `validate_harness.py` rejects any `personas/<role>.md` or `SKILL.md` invoking `run_workflow`.
- **`swarm` Slash-Only (`/swarm`) & Dual-Anchored `UltimateMake` Exception**: Allowed **ONLY** under (1) explicit `/swarm` session or (2) `UltimateMake` Phase 2+3 where both user input has an `UltimateMake` (`/ultimate-make`, `ultimatemake`, `얼티밋 메이크`) trigger **and** `.agents/skills/ultimate-make/SKILL.md` is loaded (all workers killed via `swarm{action:"kill"}` before Phase 4 `validate_spec_lock.py`).
- **Outside-VCS Write Defense**: Lexical + symlink/junction containment blocks writes outside active workspaces while allowing subagent `workspace: "share" | "branch"` worktrees in `workspacePaths`.

## Zero-Tax Built-in Subagent Carrier, Hook Security & Role Lock (CLI v1.6.4 / v1.6.3 / v1.6.2 / v1.6.1 / v1.6.0 / v1.5.32 / v1.5.30 / v1.5.29 / v1.5.23 / Issue #1890)

- **Post-Revert Custom-Agent Shield (`#1890`)**: Even after Google reverted the `4.00x` `agentScript=true` surcharge on `2026-11-30`, `.agents/agents/` stays retired: `define_subagent` and `invoke_subagent` outside `self | research | browser | image-generator` stay **DENIED** to preserve `86.8%` Turn-1 KV prefix cache sharing (`6.4x` uncached reduction) and anti-abuse immunity.
- **9-Role Skill Engine & Read-Only Lock (`.agents/skills/terukirdo-roles/`)**: All 9 roles run via `invoke_subagent(TypeName="self", ...)` at `1.00x` with `[TERUKIRDO_ROLE: <role>]` and enforced `Model` tiers (`inherit` / `pro` / `flash`). When `transcript.jsonl` binds any of the 7 `READ_ONLY_ROLES`, all `FILE_WRITE_TOOLS`, mutating shell/git commands, and file redirections are **DENIED**; `agy-worker` and `legion-worker` retain write access inside `workspacePaths`.
- **`v1.5.22` `rootConversationId` Parent-Intent Isolation**: `_is_safe_conversation_id` enforces `^[A-Za-z0-9_][A-Za-z0-9._-]{0,127}$` without `..` or trailing `.`. `_resolve_root_transcript_path` reads `rootConversationId` strictly for parent `/agent-legion`|`/legion`, `/codex`|`/codex-worker`, `/hermes`|`/hermes-worker`, `/swarm`, and `UltimateMake` triggers **only** when child local `lastUserInput` and `user_inputs` are both absent, and is **never** consulted in `_resolve_active_role` or `build_allowed_prefixes`.
- **`v1.5.23` Single-Call `force_ask` & Compound Segments**: `force_ask` applies strictly to a single call. `pre_tool_use_policy.py` evaluates compound segments (`;`, `&&`, `||`, `|`, wrappers) under `deny > force_ask > allow`, restricts `git clean` to pure dry-run (`-n`/`--dry-run`), gates non-`.md` `edit_file` `Target` secrets (`FORCE_ASK`), and unwraps `.agents`/`.agent` roots.
- **Issue `#1886` & `#1892` 3-Stage Monitor Defense**: Batch multi-hunk edits into one `edit_file(Path, Edits=[...])` call and run standalone `run_command` calls instead of `&&`/`;` chains to avoid `sir_flash_lite` / `severe_internal_risks_agy` escalation; external `agy acp` `session/fork` (`-32002`) stays outside Terukirdo `self` subagent governance.
- **`v1.5.24`–`v1.5.29` Fail-Closed Exit-0, `StopHookResult`, `cwd` Deletions & ADS/Devices**: `common.py` uses `load_input_strict()`, ASCII JSON, and `sys.dont_write_bytecode = True`, while `pre_tool_use_policy.py` traps `BaseException` -> `exit 0` `{"decision": "deny"}`. Live `Stop` emits `StopHookResult` protojson `{"decision", "reason"}`. `check_command_line` canonicalizes `cwd`-resolved deletions (`/`, drive/repo roots, `..`, admin shares, `.git`/`GIT~1` -> `deny`; no-path/`cd`/`$VAR`/`~`/`find -delete`/`xargs rm` -> `force_ask`). `check_file_write` denies `:stream`/`::$DATA` ADS, reserved devices (`CON`..`LPT9`, `COM¹²³`/`LPT¹²³`), and malformed RFC 8089 `file://` URIs. `READ_ONLY_ROLES` deny `node -e`, `npx -y/-c`, mutating `npm`, formatters, snapshot updaters, `curl -o`/`wget`/`tar -xf`/`agy -p`, and `ConversationService`/`ANTIGRAVITY_LS_*` RPCs (write roles `force_ask` `ConversationService`).
- **`v1.5.30` Explicit-`"decision"` Funnel, Cross-Shell Env/Wrapper Peeling & Jujutsu (`.jj`) VCS Shield**:
  - **Explicit-`"decision"` Wire Funnel & 11-Tool Matcher Guard**: Because `v1.5.30` workspace `PreToolUse` JSON omitting `"decision"` defaults to `"allow"`, `common.respond_pre_tool_decision` (`VALID_PRE_TOOL_DECISIONS`) funnels `100%` of `pre_tool_use_policy.py` exits (`0` direct `respond_json` calls, coalescing invalid/empty decisions to `"deny"`), and `validate_harness.py` requires all `11` gated tools strictly on `terukirdo-safety-policy.PreToolUse`.
  - **Cross-Shell LHS Env/Wrapper Peeling & Hijack Matrix**: `_consume_leading_env_and_wrappers` (`ENV_ASSIGN_RE`) unwraps slash-valued POSIX prefixes, transparent wrappers (`env` incl. `--`/`-a`/`-S`, `command`, `builtin`, `exec`, `nice`, `nohup`, `setsid`, `time`, `timeout`, `stdbuf`, `sudo`/`doas`/`runas`), and dynamic PowerShell `& $var`/`. $var` (`deny` in RO, `force_ask` in write); `_scan_env_assignments` blocks `CONTROL_PLANE_ENV_NAMES` (`deny` all roles) and gates `EXEC_HIJACK_ENV_NAMES`/`EXEC_HIJACK_ENV_PREFIXES` (`deny` in `READ_ONLY_ROLES`, `force_ask` in write roles, `0` false positives on `$env:` reads).
  - **Jujutsu (`.jj`) Root Discovery, Multi-VCS Shield & `git config`/Ref Guards**: `common._is_jj_root` resolves closest-ancestor non-colocated `.jj` primary/secondary workspaces without failing `git` probes (`stop_quality_gate.py` bypasses git checks cleanly on `.jj`-only roots); `VCS_INTERNAL_NAMES` protects `.git`/`.jj`/`.hg`/`.svn` (`GIT~1`–`SVN~1`); RO `jj` requires `--ignore-working-copy` read subcommands without `--config*`; write roles `deny` `--global`/`--system`/RCE `git config`, `git update-ref`, and mutating `git symbolic-ref`; and internal hook `git` calls pass `-c core.fsmonitor=false` (plus `--no-ext-diff --no-textconv` on diff checks).
- **`v1.5.31`–`v1.5.32` `.com`/`posix_escape`/Tokenized Guards, NUL/`file:`/`FileSystem::` Deletions, `@[label](path)` Includes & `scratch/` Isolation**: `_normalize_cmd_verb` strips `.com` and unescapes unquoted non-drive/non-UNC POSIX `\` verbs (`posix_escape`, `_tokenize_command_segment_rich`) without altering Windows path args; `_check_tokenized_deny_or_force_ask` + launcher-aware regexes gate `DENY`/`FORCE_ASK` CLIs (incl. `pip3 install`, `dart pub add|get`); `CommandLine` and deletion targets reject `\x00`/`%00`, `Registry::`/`HKLM:`/`HKCU:` (preserving `Env:`), unwrap `FileSystem::`, and decode RFC 8089 `file:` URIs fail-closed; `validate_harness.py` (`AGY_CLI_V1531_*`/`AGY_CLI_V1532_*`) blocks escaping/missing `@[label](path)` workspace-rule includes across `AGENTS.md`, `GEMINI.md`, and `.agents/rules/*.md`; and `common._is_isolated_brain_scratch_dir` confines standalone `scratch/` sessions from climbing into `$HOME/.git` or `$HOME/.jj`.
- **`v1.6.0`–`v1.6.1` `15+4` Hijack Env Matrix, `agy` Daemon/Hub/Flag Guard, Reparse Confinement & `UserPromptSubmit`**:
  - **`15+4` Execution-Hijack Env Guard**: `EXEC_HIJACK_ENV_NAMES` adds `HGMERGE`, `HGEDITOR`, `HGRCPATH`, `CHGHG`, `P4MERGE`, `P4EDITOR`, `P4PAGER`, `P4CONFIG`, `P4DIFF`, `PYTHONEXECUTABLE`, `RUNFILES_DIR`, `RUNFILES_MANIFEST_FILE`, `JAVABIN`, `JVM_FLAGS`, `CURL_HOME` (`deny` in `READ_ONLY_ROLES`, `force_ask` in write roles; `P4PORT`/`P4USER`/`P4CLIENT` stay `allow`). `AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES` (`{HG, DIFF, MERGE, PWD}`) triggers case-insensitively only on exported/propagated `=` assignments (inline prefix, `env`/`sudo`, `export VAR=val`, `declare -x VAR=val`, `$env:VAR=...`, `SetEnvironmentVariable`, `cmd set VAR=val`/`setx`, or compound `VAR=val` + `export VAR`/`set -a`/`allexport`), keeping standalone `hg=1`/`pwd=$(pwd)`, bare `export PWD`, `unset PWD`, and `$PWD` reads `0%` false-positive.
  - **`agy` Daemon/Hub & `check_file_write`**: `READ_ONLY_ROLES` enforce an `agy` flag allowlist (`--json`, `--strict`, `--status`, `--output-format`, `--no-server`, `-h`/`--help`, `-v`/`-V`/`--version`) across read subcommands (incl. `server status` and `remote-control status`), blocking trailing-flag smuggling (`agy models --hub`, `--remote-control`, `--print`, `--dangerously-skip-permissions`). Write roles non-positionally `force_ask` `agy server (start|stop|restart|run)`, `remote-control (start|stop|pair|unpair)`, `mic-serve`, `install`, `update`, `logout`, `conversations clean`, and `--hub`/`--hub-port`/`--server`/`--remote-control`/`--remote-agent`/`--dangerously-skip-permissions` (`agy -p`/`--print` stays Write `allow` / RO `deny` to avoid `60s` non-interactive subagent timeouts). `check_file_write` adds `auth.json`/`remote_auth.json` to `force_ask` and hard-`deny`s `cli-server.lock` on any symlink/NTFS junction (`os.path.isjunction`) or non-regular file.
  - **NTFS Junction Containment & `UserPromptSubmit`**: `validate_harness.py` (`AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` 23-slug catalog) enforces `_check_workspace_containment_no_escape` (`is_symlink` + `os.path.isjunction`) across `.agents/hooks.json`, `.agents/skills.json`, `.agents/rules/*.md`, `AGENTS.md`, `GEMINI.md`, `docs/harness/slash-skills/codex/SKILL.md`, `mcp_config.json`/`mcp.json`, and `cli-server.lock`, and enforces `require_local_script=True` (`.agents/hooks/*`) on Agent Plugins `1.1.0` `UserPromptSubmit`.
- **`v1.6.2`–`v1.6.3` `1-A` Subagent `Model` Lock, Permission Precedence, `agy` `-c`/`plugin(s)`/`mcp` Hardening & JSONC `mcp_config.json`/`plugin.json` Validation**:
  - **`1-A` Cross-Provider 4-Tier Lock & `23`-Slug Parity**: `AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` (`23` live slugs); `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` exports the `17` personal-account Gemini picker display names while `check_subagent_invocation` and `validate_harness.py` enforce `VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` across all `9` canonical `[TERUKIRDO_ROLE: <role>]` subagents.
  - **Saved Permission & Admin-Policy Precedence**: CLI `v1.6.2` enforces `ask > allow` saved-permission precedence (saved `allow` never overrides `ask` on the same target), and CLI `v1.6.3` closes startup races so `--dangerously-skip-permissions` cannot override loaded admin controls, admin policy refreshes cannot clear `--sandbox`, and `--remote-agent` permission presets take immediate precedence.
  - **`agy` `-c` Boolean Fix & `plugin(s)`/`mcp`/`agent(s)` Matrix**: `AGY_TWO_ARG_FLAGS` removes boolean `-c` (`--continue`) and adds `--agent`, `--input-format`, `--json-schema`, `--log-file`, `--print-timeout`, `--project`, `-r`, and `--resume` (`-r<id>` short attached) so `agy -c server start` cannot swallow the subcommand and bypass `force_ask`. Write roles `force_ask` `agy plugin(s) (install|uninstall|enable|disable|import)` and `agy mcp (add|remove|enable|disable)` (keeping `plugin(s) validate|list` and `mcp list` at `allow`), while `READ_ONLY_ROLES` additionally allow `agy plugins validate` and `agy agent`/`agy agents` (`0` direct `respond_json` calls preserved).
  - **Stdlib `parse_jsonc_bytes` & `plugin.json` Reparse Containment**: `validate_harness.py` parses optional `mcp_config.json`, `mcp.json`, `.agents/mcp_config.json`, `.agents/mcp.json` and optional `plugin.json`, `.antigravity-plugin/plugin.json`, `.gemini-plugin/plugin.json` via 100% stdlib `parse_jsonc_bytes` (optional UTF-8 BOM, string-aware `//` and `/* ... */` comments, trailing commas, top-level JSON object + `mcpServers` dict check) after `_check_workspace_containment_no_escape(..., reject_any_reparse=True)` and regular non-reparse file verification.
- **`v1.6.4` Subagent Nesting Hierarchy, `agy --settings` Gate, Strict Plugin `auth.json`/`themes/*.json`, MCP HTTP Security & Confined Plugin Directories**:
  - **23-Slug Parity & `5`-Level Nesting Lock**: `AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V163_CATALOG_MODELS` (`23` slugs), `AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS` (`17` names vs `1-A` 4-tier lock), `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`. Local-transcript `_resolve_active_role` locks `LEAF_CANONICAL_ROLES` to pure untagged `research` only and blocks orchestrator/untagged-`self`/operator/`browser`/`image-generator` spawns from `ORCHESTRATOR_ROLES`.
  - **`agy --settings` & Static Security Validators**: Write roles `force_ask` `agy --settings` (`len(AGY_TWO_ARG_FLAGS) == 23`, `0` direct `respond_json`; RO `deny`). `validate_harness.py` confines `.antigravity-plugin`/`.gemini-plugin` dirs before nested reads, closes symlink/junction `@[label](path)` escapes, validates strict RFC 8259 `auth.json` (`oauth2|api_key|ssoproxy`, no comments/unknown fields) and `themes/*.json` (`<= 1 MiB`, unique IDs), and enforces MCP HTTP URL (no credential/netloc echo, no empty trailing ports, ASCII host) + framing-header (`<= 8192` B, no CR/LF/NUL) security.

## Agent Legion Slash-Command-Only Trigger Invariant (`legion-commander`)

- **슬래시 명령 전용 (`/agent-legion` | `/legion`) — 자연어 발동 금지**: `legion-commander`와 `agent-legion`은 오직 명시적 `/agent-legion` 또는 `/legion` 슬래시 명령 입력 시에만 발동된다. (1) `skill_indexer.py`는 슬래시 없는 검색에서 `agent-legion`을 제외하고, (2) `pre_tool_use_policy.py`는 `Prompt`·`lastUserInput`·`transcript.jsonl` 최신 `USER_INPUT` 3중 대조 실패 시 즉시 `deny`하며, (3) 자연어 요청 시 에이전트는 `"/agent-legion <지시사항>"` 사용을 안내한다.

## Binary Disassembly & Reverse Engineering Guardrail (Hermes CLI & Sanitizer)

- **No Raw x86/x64 Disassembly in Main Context**: Never run raw disassemblers or unsanitized `hermes chat` in the main shell; always use `scripts/hermes_disasm.py` (`Offrail-27B-12G` + regex redaction):
  - **Mode A**: `python -X utf8 scripts/hermes_disasm.py --binary <path/to/binary.exe> --va <VA> -q "<질의>"`
  - **Mode B**: `python -X utf8 scripts/hermes_disasm.py --use-rea --binary <path/to/binary.exe> [--va <VA>] -q "<질의>"`
- **Hermes Unavailable (`Exit Code 2` -> `FORCE_ASK`)**: Never fall back to direct console disassembly; stop and ask Master via `[FORCE_ASK: HERMES_UNAVAILABLE]`.
- **Issue `#2185` `PostToolUse` `overwriteResult` Redaction**: `.agents/hooks/post_tool_use_review.py` redacts leaked x86/x64 assembly in `run_command` results via `{"overwriteResult": ...}` before summarization can trip `HTTP 400 content_filter`.

### Hermes Local LLM Performance & Anti-Hallucination Invariants (`Offrail-27B-12G`)

- **플래그 및 윈도우 정렬**: Mode A는 `--ignore-rules --reasoning none -t "" --max-turns 1`(약 25x 가속), Mode B(`--use-rea`)는 `--yolo --ignore-rules --reasoning low`를 강제하며 `--size`(바이트 단위, 예: `400`~`750`)는 함수 VA 정렬 및 `--no-stop-at-ret`와 함께 사용한다.
- **안티 환각 C 의사코드**: 내부 추론·더미 `struct`·추측 필드명 출력을 금지하고 진입 VA, 호출 주소(`func_0x...`), 분기, 실제 오프셋(`+0x...`), 상수(hex)만 간결한 C 의사코드로 출력하게 제한한다.

### Hermes External Guest AI Bridge (`scripts/hermes_guest.py`)

- **Zero-Tool Read-Only Sandbox**: `UltimateMake` / `multi-agent-conference` 8-Seat Grand Council에서 외부 게스트 AI(`deepseek-v4.1-flash`, `qwen4-max`, `gpt-6-sol`)를 호출할 때는 반드시 `scripts/hermes_guest.py`를 통해 `-t "" --ignore-rules --source tool --max-turns 1` 무도구 읽기 전용 샌드박스로만 실행한다.
- **Zero-Secret-Leakage & Graceful Fallback**: Hermes 환경 설정(`.env`, `auth.json`)의 키·토큰을 읽거나 로그에 노출하지 않으며, CLI 미설치·네트워크 오류 시 `[HERMES_GUEST_UNAVAILABLE: <seat>]` 메시지와 함께 `exit(2)`로 우아하게 실패하여 오케스트레이터가 `[guest-unavailable]`로 처리할 수 있게 한다.
- **Pre-Flight Quota Verification & Eviction (`--preflight`)**: 스웜 브리지 워커 스폰 전 `scripts/hermes_guest.py --preflight --seats deepseek qwen gpt`로 병렬 가용성을 사전 점검하여 `ready` 좌석만 착석시키고, `429`/rate-limit/quota 초과 시 `(quota_exceeded)` 태그와 함께 `exit(2)`로 분류해 스폰 없이 자동 퇴출(Pre-Seating Eviction)한다.

### Helium Codex GPT Worker Bridge (`/codex` · `scripts/harness/codex_worker.py`)

- **Slash-Only (`/codex` | `/codex-worker`) & No Raw `codex` CLI**: Conversational activation without `/codex` or `/codex-worker`, direct `codex` CLI (except `--version`/`--help`), and `--yolo`/`--dangerously-bypass-*`/`--approve-for-me`/`danger-full-access` are **DENIED** by `pre_tool_use_policy.py` (`READ_ONLY_ROLES`: read-only `codex_worker.py` only).

### Helium Hermes Multi-Provider & Local Dual-GPU Worker Bridge (`/hermes` · `scripts/harness/hermes_worker.py`)

- **Slash-Only (`/hermes` | `/hermes-worker`), No Raw `hermes` CLI & Zero-Secret-Leakage**: Conversational activation of `Helium Hermes Operator` or live `hermes_worker.py` (`exec`/`resume`/`review`/`preflight --live-probe`) without `/hermes` or `/hermes-worker`, direct `hermes`/`hermes-agent`/`hermes-acp` CLI (except `--version`/`--help`), shell reads/searches of `.hermes/.env`·`auth.json`·`config.yaml`·`hermes_secret_port`, non-literal-loopback `--base-url` (`CWE-918`), and forbidden toolsets are **DENIED** (`HERMES_*` env: RO `deny` / Write `force_ask`; `READ_ONLY_ROLES`: read-only `hermes_worker.py` only; `scripts/hermes_disasm.py` & `scripts/hermes_guest.py` unaffected).
