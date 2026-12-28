---
trigger: always_on
---

# Safety Policies and Invariants (Terukirdo Protocol v6.1)

This document defines the active safety guardrails, command classifications, and runtime/static security boundaries enforced across Terukirdo v6.1 (`AGENTS.md`, `.agents/hooks/pre_tool_use_policy.py` + `policies/*`, and `scripts/harness/validate_harness.py` + `validators/*`).

## 1. Permission Hierarchy

1. **Platform Permission Engine** (1st line of defense — CLI `v1.6.2+` `ask > allow` saved-permission precedence; `v1.6.3+` admin-policy & `--sandbox` startup race protection)
2. **PreToolUse Dual-Kernel Hook** (2nd line of defense — fail-closed `.agents/hooks/pre_tool_use_policy.py` + `.agents/hooks/policies/*`)
3. **Execution Card Scope** (3rd line of defense — `allowed_files` / `forbidden_files` & worker SHA-256 pre/post integrity audit)
4. **Review / Controller Gates** (4th line of defense — independent evidence validation & Final Approach Control)

## 2. Command Classification Rules

### 2.1 DENY (Strictly Prohibited)
Blocked immediately by `PreToolUse` (`respond_pre_tool_decision("deny", ...)`):
- **`run_workflow` Tool Invocation**: Unconditionally **DENIED** across all modes and prompts.
- **`define_subagent` & Non-Built-in `invoke_subagent` (`#1890`)**: Any `define_subagent` call or `invoke_subagent` outside `self | research | browser | image-generator` is **DENIED**.
- **Unprompted `swarm` Tool Invocation**: **DENIED** outside explicit `/swarm` sessions or dual-anchored `UltimateMake` Phase 2+3 planning sessions.
- **Conversational `legion-commander` (`agent-legion`)**: **DENIED** without an explicit `/agent-legion` or `/legion` user slash command.
- **Destructive / VCS-Tampering Commands**:
  - `rm -rf /`, `rm -rf <workspace root>`, `cwd`-resolved deletions of `/`, drive/repo roots, `..`, admin shares, or VCS internals (`find . -delete`, `xargs rm -rf /`, `\x00`/`%00`, `Registry::`/`HKLM:`/`HKCU:`, `FileSystem::` root/VCS, malformed `file:` URIs)
  - `git reset --hard`, `git checkout -- <path>`, `git update-ref`, mutating `git symbolic-ref`, and `--global`/`--system`/RCE `git config`
  - `git clean` in any form except pure dry-run (`-n` / `--dry-run` without `-f`, `--force`, or `--no-dry-run`)
  - `Format-Volume`, `dotnet ef database drop` / `Drop-Database`, `terraform destroy` (including `.com`/`.exe`/`.cmd`/`.bat`/`.ps1` launchers & unquoted `posix_escape` verbs)
- **VCS Internal Metadata & Workspace Escape**: Direct writes or deletions under `.git/`, `.jj/`, `.hg/`, or `.svn/` (`VCS_INTERNAL_NAMES`, `GIT~1`–`SVN~1`), NTFS ADS (`:stream`, `::$DATA`), reserved devices (`CON`..`LPT9`, `COM¹²³`/`LPT¹²³`), malformed RFC 8089 `file://` URIs, `cli-server.lock` symlinks/NTFS junctions/non-regular files, and writes outside active `workspacePaths`.
- **Control-Plane & Read-Only Env/Execution Hijacking**: `ANTIGRAVITY_LS_ADDRESS` / `ANTIGRAVITY_CSRF_TOKEN` tampering across all roles; `EXEC_HIJACK_ENV_*` (`15+4` matrix + `HERMES_*`), dynamic `& $var` / `. $var`, file-write tools, mutating shell/git/jj commands, `node -e`, formatters, snapshot updaters, HTTP/archive writes, and `ConversationService` RPCs in `READ_ONLY_ROLES`.
- **Literal Secret Writes**: Writing literal API keys / secret tokens directly into non-`.md` code files (removing/editing an existing hardcoded secret follows `FORCE_ASK`).

### 2.2 FORCE_ASK (Explicit Single-Call Confirmation Required)
Single-call confirmation (`v1.6.2+` `ask > allow`):
- Removing or modifying existing hardcoded API keys / secret tokens in `edit_file` `Target` / `Edits[*].Target` on non-`.md` files, or writing `.env` / `auth.json` / `remote_auth.json`
- `terraform apply`, `kubectl apply/delete/rollout/scale`, `firebase deploy`, `gcloud app deploy`, `fastlane deliver/supply/pilot`
- `git commit`, local benign `git config` writes, inline `git -c <exec_key>=...` / `--exec-path` / `--config-env`, and `ConversationService` mutations in write roles
- Write-role execution-hijacking env assignments (`EXEC_HIJACK_ENV_*`, `HERMES_*`, exported `{HG, DIFF, MERGE, PWD}`), privilege wrappers (`sudo`/`doas`/`runas`), dynamic PowerShell `& $var` / `. $var`, and ambiguous deletions (`Get-ChildItem | Remove-Item`, `cd ... ; rm`, `rm -rf $VAR`, `rm -rf ~`, `find <subdir> -delete`, `xargs rm`)
- Write-role mutating `agy` commands (`server`, `remote-control`, `mic-serve`, `install`, `update`, `logout`, `conversations clean`, `plugin(s) install|uninstall|enable|disable|import`, `mcp add|remove|enable|disable`, `--hub`/`--hub-port`/`--server`/`--remote-control`/`--remote-agent`/`--settings`/`--dangerously-skip-permissions`)
- Database migrations (`supabase db push`, `dotnet ef database update`), production config changes, and package installs (`npm`/`yarn`/`pnpm`/`pip`/`pip3`/`flutter pub`/`dart pub`)
- **Hermes Disassembler Unavailable (`Exit Code 2`)**: Never fall back to raw console disassembly; stop and ask Master via `[FORCE_ASK: HERMES_UNAVAILABLE]`.

### 2.3 ALLOW (Automatically Permitted)
- Read-only inspection (`git status`, `git diff`, `git diff --check`, `git clean -n`, `jj --ignore-working-copy status|log|diff`, allowlisted read-only `agy` commands)
- Local build, lint, and test runs (`pytest`, `unittest`, `npm test`, `flutter test`, `run_harness_tests.py`)
- Filesystem editing within authorized `workspacePaths` by write roles (`agy-worker`, `legion-worker`)

## 3. Native Swarm & Workflow Guardrails

- **`run_workflow` Hard-Deny**: `.agents/hooks/pre_tool_use_policy.py` denies every `run_workflow` call, and `validate_harness.py` rejects any `personas/<role>.md` or `SKILL.md` referencing `run_workflow(`.
- **`swarm` Slash-Only (`/swarm`) & Dual-Anchored `UltimateMake` Exception**: Permitted **ONLY** under (1) explicit `/swarm` session or (2) `UltimateMake` Phase 2+3 where both user input triggers `UltimateMake` (`/ultimate-make`, `ultimatemake`, `얼티밋 메이크`) **and** `.agents/skills/ultimate-make/SKILL.md` is loaded (all workers killed via `swarm{action:"kill"}` before Phase 4 `validate_spec_lock.py`).
- **Outside-VCS Write Defense**: Lexical + symlink/NTFS-junction containment blocks writes outside active workspaces while allowing subagent `workspace: "share" | "branch"` worktrees in `workspacePaths`.

## 4. Dual-Kernel 4-Module Facade, Zero-Tax Carrier, Role Lock & Active Security Matrix (Terukirdo v6.1)

- **Dual-Kernel 4-Module Facades (`< 50 ms` Cold Start & Fail-Closed Bootstrap)**:
  - `.agents/hooks/pre_tool_use_policy.py` (thin PEP 562 Facade over `.agents/hooks/policies/{_shared,file_path_vcs,subagent_swarm,shell_command,slash_worker_gates}.py`) and `scripts/harness/validate_harness.py` (thin PEP 562 Facade over `scripts/harness/validators/{catalog_roles,mcp_http,workspace_includes,plugin_jsonc_auth}.py`) enforce `sys.dont_write_bytecode = True`, 100% Python `stdlib` purity, `0` `__pycache__`/`.pyc`, `sys.path[0]` demotion (stdlib-shadowing defense), stdout-to-stderr isolation, `SystemExit` pre-emission sentinel (`_DECISION_EMITTED`), `load_input_strict()`, and `respond_pre_tool_decision` (`0` direct `respond_json` calls; `0` banned I/O/exit calls inside `policies/*`; `11` gated tools on `terukirdo-safety-policy.PreToolUse`).
  - `validate_kernel_hygiene` rejects stdlib-shadowing `.py` stems, `__pycache__`/`.pyc`, planted `python*.exe|bat|cmd|com` under `.agents/`, banned AST calls in `policies/*`, and conflicting root `Terukirdo_Protocol_v6.0.md` + `v6.1.md`.
- **Zero-Tax Built-in Carrier (`#1890`), `1-A` 4-Tier Lock & Depth-5 Role Hierarchy**:
  - `.agents/agents/` stays permanently retired (`2026-11-30` post-revert KV-cache & anti-abuse shield: `86.8%` Turn-1 KV cache / `6.4x` uncached reduction). All `9` canonical `[TERUKIRDO_ROLE: <role>]` roles run via `invoke_subagent(TypeName="self", Model=...)` locked strictly to `VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` (`17` picker display names denied on canonical roles).
  - `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`: local-transcript `_resolve_active_role` confines `LEAF_CANONICAL_ROLES` to pure untagged `research` only and blocks orchestrator escalation/untagged-`self`/operator/`browser`/`image-generator` spawns from `ORCHESTRATOR_ROLES`.
  - `_is_safe_conversation_id` validates `rootConversationId`, which is consulted strictly read-only for parent slash/UltimateMake intent when child local inputs are absent — NEVER for `_resolve_active_role` or `build_allowed_prefixes`.
- **Non-Slash Read-Only Cross-Review Gate (`CROSS_REVIEW_EXEMPT_ROLES`) & Secret-Egress Defense**:
  - Local-transcript bound `first-reviewer` and `tech-expert` may invoke exact repo-realpath `scripts/harness/codex_worker.py review`, `scripts/harness/hermes_worker.py review`, or `scripts/harness/multi_engine_review.py review|status` without `/codex` or `/hermes`, **ONLY** when BOTH Windows (`posix_quotes=False`) and POSIX (`posix_quotes=True`) parses confirm a single clean Python command with strictly allowlisted read-only flags (zero pipes/chains/redirections/env prefixes/`-c`/`-m`/`--prompt-file`/`--diff-file`/`--sandbox workspace-write`/`--profile`/`--allowed-file`/`-t`/`--output-schema`).
  - `scripts/harness/multi_engine_review.py` generates a bounded in-memory git diff (`<= 96 KiB`, secret-denylist excluded) piped over `stdin=PIPE` (`0` disk temp files) to per-child non-breakaway Win32 Job Objects (`0x2000 | 0x0400`), aborts fail-closed on `exit 4` integrity violations without fallback, falls back to `127.0.0.1:8899` (`12g -> iq4`) on cloud `exit 2`/`3`/circuit-open, and returns advisory SARIF v2.1.0 §3.27.17 deduplicated findings (`exit 2` graceful skip if all unavailable).
  - All workers (`codex_worker.py`, `hermes_worker.py`, `hermes_guest.py`) enforce `validate_confined_prompt_file` (`repo_root` or verified Antigravity brain `scratch/`, excluding VCS internals, secret denylist, symlinks/reparse points, and hardlinks -> `403`, `exit 4`), `--allowed-file` rejection of `PERMANENT_PROTECTED_FILES` & root `Terukirdo_Protocol_*.md`, persistent `.klock` byte-range locks (`msvcrt.LK_NBLCK` / `fcntl.flock`) + `win_safe_replace` (`WinError 5/32` retries), `2 MiB` `.1` atomic NDJSON telemetry (hardlink `st_nlink > 1` & reparse `.1` fail-closed, fail-open I/O), and 3-state circuit breaking (`OPEN_QUOTA` `900s`–`3600s`, `OPEN_OFFLINE` `120s`, `400`/`403`/`422` stay `CLOSED`, `HALF_OPEN` single-probe lease).
- **Shell, Env, VCS (`.jj`/`.git`), `agy`, `scratch/` & Static RFC 8259 / MCP Security Guards**:
  - Compound segments (`;`, `&&`, `||`, `|`, wrappers, `( cmd )`, `$( cmd )`) evaluate under `deny > force_ask > allow`; `_consume_leading_env_and_wrappers` (`ENV_ASSIGN_RE`) strips slash-valued POSIX prefixes & transparent wrappers; `EXEC_HIJACK_ENV_NAMES` (`15+4` matrix incl. `HGMERGE`..`CURL_HOME` + exported `{HG, DIFF, MERGE, PWD}`) and `HERMES_*` are RO `deny` / Write `force_ask`.
  - `_is_jj_root` discovers non-colocated `.jj` workspaces cleanly (clean `.jj`-only & standalone `scratch/` Stop-gate bypass under live `StopHookResult` protojson `{"decision", "reason"}`); internal hook `git` calls pass `-c core.fsmonitor=false` (`--no-ext-diff --no-textconv`).
  - `agy` guards enforce boolean `-c`, `23` 2-arg flags (incl. `--settings`), Write `force_ask` on daemon/hub/remote/`--settings`/`plugin(s)`/`mcp` mutations (`agy -p` stays Write `allow` / RO `deny`), and RO allowlist (`server|remote-control status`, `plugin(s) validate`, `agent(s)`).
  - Static validation enforces `_check_workspace_containment_no_escape` (symlink + NTFS `os.path.isjunction`) on `@[label](path)` rule includes, `UserPromptSubmit` local `.agents/hooks/*` scripts, `.antigravity-plugin`/`.gemini-plugin` pre-confinement, `parse_jsonc_bytes`, strict RFC 8259 `loads_strict_rfc8259_bytes` (rejecting `NaN`/`Infinity`/`1e999`/duplicate keys/lone surrogates/BOM/NUL on `auth.json` & `themes/*.json`), and MCP HTTP canonical URL (no credential/netloc echo) + framing-header (`<= 8192 B`, no CR/LF/NUL) + `<= 64`-char redacted `header_name` & `server_name` diagnostics.
  - **Issue `#1886` & `#2185` Monitor Defense**: Batch multi-hunk edits into one `edit_file(Path, Edits=[...])`, run standalone `run_command` calls without `&&`/`;` chains, and let `post_tool_use_review.py` mask leaked x86/x64 disassembly via `{"overwriteResult": ...}`.

## 5. Agent Legion Slash-Command-Only Trigger Invariant (`legion-commander`)

- **슬래시 명령 전용 (`/agent-legion` | `/legion`) — 자연어 발동 금지**: `skill_indexer.py` excludes `agent-legion` without slash; `pre_tool_use_policy.py` denies without 3-point `Prompt` + `lastUserInput` + `transcript.jsonl` verification; conversational requests must guide Master to `"/agent-legion <지시사항>"`.

## 6. Specialized Hermes & Codex Worker Bridges

- **Binary Disassembly (`scripts/hermes_disasm.py`, `Offrail-27B-12G`)**: Never run raw disassemblers or unsanitized `hermes chat` in the main shell; use Mode A (`--binary <path> --va <VA> -q "..."`, `--ignore-rules --reasoning none -t "" --max-turns 1`) or Mode B (`--use-rea`, `--yolo --ignore-rules --reasoning low`). On `Exit Code 2`, halt and prompt Master via `[FORCE_ASK: HERMES_UNAVAILABLE]`.
- **Unified 9-Seat External Guest AI Bridge (`scripts/hermes_guest.py`)**: Delegates to `hermes_worker.py` in zero-tool Read-Only sandbox (`-t "" --ignore-rules --source tool --max-turns 1 --in <cwd> --format stream-json --query-file -`, zero `--run-budget`/`--no-restore-cwd`) for `9 seats (5 native + 4 guest)` (`coral`, `deepseek`, `qwen`, `gpt` + optional `local-12g`/`local-iq4`), sharing `provider_coralbricks_concurrency_1.klock`, `--preflight` Pre-Seating Eviction (`(quota_exceeded)` -> `429` / `exit 2`), `--prompt-file` confinement (`403`), and zero secret leakage.
- **Helium Codex (`/codex` | `/codex-worker` · `scripts/harness/codex_worker.py`) & Helium Hermes (`/hermes` | `/hermes-worker` · `scripts/harness/hermes_worker.py`)**: Slash-only activation (except zero-token local `preflight` and bound reviewer read-only `review` under `CROSS_REVIEW_EXEMPT_ROLES`), direct raw `codex`/`hermes` CLI (except `--version`/`--help`), dangerous flags (`--yolo`, `--approve-for-me`, `danger-full-access`), `.hermes/.env`·`auth.json`·`config.yaml`·`hermes_secret_port` shell reads, non-literal-loopback `--base-url` (`CWE-918`, zero raw-URL echo), and forbidden toolsets are **DENIED**.
