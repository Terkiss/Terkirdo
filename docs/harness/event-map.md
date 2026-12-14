# Harness Event Map

이 문서는 harness 내부 요소가 언제 관여하는지 설명한다. Runtime 우선순위는 `AGENTS.md`, 선택된 skill, hooks, scripts의 실제 구현이 가진다. 이 문서는 그 연결 관계를 기록한다.

## Lifecycle

1. User prompt arrives (interactive CLI with `ctx 42%` context divider & `/context` + `statusLine` aligned to `AGY_CLI_AUTO_COMPACT_OVERRIDE`, `agy acp` enforcing `settings.json` `permissions` with `session/fork` / per-turn `_meta.jetbrains.air.fork` top-level branching and `-32002` cross-app/unknown-session isolation, or headless `-p` / `stream-json` where unknown `--conversation <id>` fails fast with a non-zero exit code on CLI `v1.5.20`–`v1.5.30` and static-resource-less `force_ask` prompts auto-deny in non-interactive `-p`; outbound Streamable HTTP MCP requests send `User-Agent: antigravity-client/<version>` with bundled Python MCP fallback and browser MCP servers enforce fail-closed `execute_url` / `actuation_allowed_urls`; auth/quota/releases can be inspected anytime via `agy login --status`, `agy usage --json`, and `agy changelog`).
2. Antigravity CLI (`v1.5.7+ / v1.5.12 / v1.5.16 / v1.5.20 / v1.5.23 / v1.5.28 / v1.5.29 / v1.5.30`, supporting both `.git` and non-colocated Jujutsu `.jj` / `jj workspace add` roots) reads `AGENTS.md` (with `v1.5.23` YAML `description` frontmatter and `<= 20,000`-byte zero-truncation template budget; detailed reference in `docs/harness/multi-engine-dispatch.md`), loads `.agents/rules/*.md` rules declaring `trigger: always_on` in YAML frontmatter (`safety.md`, `evidence.md`, `documentation.md`, `planning.md`), and discovers the 20 project skills (`.agents/skills`, including `terukirdo-roles/personas/<role>.md` for Zero-Tax `TypeName="self"` role execution; legacy `.agents/agents/` remains permanently retired under Issue `#1890` even after the `2026-11-30` server-side `4.00x` revert to preserve `86.8%` Turn-1 KV prefix cache sharing and future anti-abuse immunity) plus user-level skills (`~/.agents/skills`, with `v1.5.30` excluding built-in skills from the `20,000`-token user customization budget and expanding `~` / `~/` / `~\` across customization JSON configs). `--effort none | low | medium | high | xhigh | max` and `customModels` `--effort xhigh | max` reasoning mapping are supported across live `AGY_CLI_V1530_CATALOG_MODELS == AGY_CLI_V1529_CATALOG_MODELS` (20 active slugs, plus `AGY_ADC_AUTH` / GCP pay-as-you-go live default-config model catalog resolution).
3. Antigravity/AGY classifies intent, scope, risk, and tracks multi-step work via `update_steps` when applicable.
4. Antigravity/AGY selects the minimal skill set from `.agents/skills/*/SKILL.md` (and `.agents/skills/terukirdo-roles/personas/<role>.md` when dispatching or executing `[TERUKIRDO_ROLE: <role>]`).
5. The selected skill reads only the needed documents from its `Context Loading`.
6. If a blocking question exists, Antigravity/AGY asks the user before editing files or running commands.
7. Antigravity/AGY edits files (batching multi-hunk changes via `v1.5.22` atomic `edit_file(Path, Edits=[...])`) or runs standalone commands (following Issue `#1886` & `#1892` single-command shell discipline to avoid Stage 1 `agy_tool_safety` -> Stage 2 `sir_flash_lite` `HTTP 429` -> Stage 3 `severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` ~300K trajectory audit quota drain; while background tasks or subagents run, CLI `v1.5.19+` quiet session auto-resume and `v1.5.22` post-`send_message` wakeup prevent stalls).
8. `PreToolUse` hooks (`terukirdo-safety-policy.PreToolUse` 11-tool matcher enforced by `validate_hooks_config`: `run_command`, all 6 `FILE_WRITE_TOOLS`, `define_subagent`, `invoke_subagent`, `run_workflow`, and `swarm`) check risky tool payloads under a **fail-closed exit-0 explicit-`"decision"` funnel** (`v1.5.25` fail-open and `v1.5.30` omitted-`decision -> "allow"` defense: `sys.dont_write_bytecode = True`, `.agents/hooks/__pycache__` purge, UTF-8-sig `load_input_strict()`, `respond_pre_tool_decision` guaranteeing `"decision" in {"allow", "deny", "ask", "force_ask"}` in 7-bit ASCII JSON with `0` direct `respond_json` calls in `pre_tool_use_policy.py`, and top-level `BaseException` -> `exit 0` `{"decision": "deny"}`), including `v1.5.22` `rootConversationId` read-only parent-intent fallback, `edit_file` `Target`/`Edits[*].Target` existing-secret `v1.5.28` one-time `force_ask`, `v1.5.23` segment-wise compound command checks (`deny > force_ask > allow`), `v1.5.30` cross-shell `ENV_ASSIGN_RE` LHS unwrapping + transparent wrapper peeling + PowerShell dynamic `& $var` guard + `CONTROL_PLANE_ENV_NAMES` (`deny`) + `EXEC_HIJACK_ENV_NAMES`/`EXEC_HIJACK_ENV_PREFIXES` (RO `deny`, Write `force_ask`), Jujutsu (`.jj`) `_is_jj_root` closest-ancestor root discovery + `VCS_INTERNAL_NAMES = {".git", ".jj", ".hg", ".svn"}` (`GIT~1`/`JJ~1`/`HG~1`/`SVN~1`) VCS shield + RO `jj --ignore-working-copy` + `git config`/ref RCE guards, `v1.5.29` `cwd`-plumbed deletion canonicalization (`rm`/`Remove-Item`), NTFS ADS (`:stream`/`::$DATA`) + `COM0`–`LPT9` (`COM¹²³`/`LPT¹²³`) reserved-device + RFC 8089 `file://` URI hardening, and Read-Only role dequoted loopback `ConversationService`/`ANTIGRAVITY_LS_*`, formatter, snapshot-mutator, and `( cmd )`/`$( cmd )` grouping isolation.
9. `PostToolUse` hooks (`sys.dont_write_bytecode = True`, `-c core.fsmonitor=false` on internal `git` root lookup) review changed paths (`Path`, `Edits`, `path`, `file_path`), check Python AST syntax, and sanitize leaked raw x86/x64 disassembly in `run_command` `result` payloads via `v1.5.21` `overwriteResult` (Issue `#2185` defense).
10. Antigravity/AGY runs the relevant skill script or project command when verification is needed.
11. `Stop` hook (configured as a flat handler list in `.agents/hooks.json`) runs the final harness quality gate before completion using **CLI `v1.5.29`–`v1.5.30` dual-mode `StopHookResult` protojson**: on `.jj`-only non-`.git` roots (`_is_jj_root(root)` without `.git`) it bypasses git checks cleanly (`"allow"` / `"passed"`), while on `.git` roots and live CLI `Stop` payloads (`hookEventName == "Stop"`, `executionNum`, `fullyIdle`, or parse error) it emits strictly `{"decision", "reason"}` (`allow` | `continue`) without `"status"` (avoiding `proto: unknown field "status"`), defers when `fullyIdle=false`, skips `MEMORY.md` sync on child subagent stops (`rootConversationId != conversationId`), runs `git -c core.fsmonitor=false -c core.quotepath=false status --porcelain` as UTF-8, passes `-c core.fsmonitor=false` and `--no-ext-diff --no-textconv` to `git diff --check` failing closed (`False`) on error, and retains backward-compatible `"status"` exclusively on bare offline unit-test fixtures while honoring `continuationActive` and `terminationReason`.
12. Antigravity/AGY reports changes, verification, and residual risk (idle saved sessions and child subagent trajectories can later be inspected, pruned, or atomically compacted via `agy conversations list | clean | compact`, which in `v1.5.30` rolls back both SQLite DB and `-wal` on mid-swap `-shm` error).

## Tool Hooks

| Event | Config | Script | Role |
| --- | --- | --- | --- |
| `PreToolUse` | `.agents/hooks.json` (grouped `matcher` + `hooks`, relative `hooks/...` CWD; 11-tool `terukirdo-safety-policy.PreToolUse` matcher enforced by `validate_hooks_config`) | `.agents/hooks/pre_tool_use_policy.py` | Enforces the Terukirdo v6.0 Fail-Closed 4-Layer Shield (`v1.5.25` fail-open and `v1.5.30` omitted-`decision -> "allow"` defense via `load_input_strict()` + single exit funnel `respond_pre_tool_decision` + `BaseException` -> `exit 0` ASCII JSON `deny`, `sys.dont_write_bytecode = True`): unconditionally blocks `run_workflow` and `define_subagent`; blocks non-built-in `invoke_subagent(TypeName=...)` calls (`#1890` post-revert `86.8%` KV cache & anti-abuse shield), validates `[TERUKIRDO_ROLE: <role>]` Cross-Model `Model` tiers (`inherit` / `pro` / `flash`) and 3-way `/agent-legion` slash lock, enforces cross-shell `ENV_ASSIGN_RE` / transparent wrapper peeling / dynamic `& $var` / `CONTROL_PLANE_ENV_NAMES` (`deny`) / `EXEC_HIJACK_ENV_NAMES` & `EXEC_HIJACK_ENV_PREFIXES` (RO `deny`, Write `force_ask`), physically locks `FILE_WRITE_TOOLS` + mutating shell/git/jj (`jj --ignore-working-copy` read-only only)/formatter/snapshot/HTTP-write/grouping commands and dequoted loopback `ConversationService` RPCs when subagent `transcript.jsonl` belongs to one of the 7 Read-Only roles; restricts `swarm` to explicit `/swarm` slash commands or dual-anchored `UltimateMake` sessions (`USER_INPUT` trigger + loaded `ultimate-make/SKILL.md`); and blocks global/RCE `git config` & `git update-ref`, `cwd`-resolved root and `VCS_INTERNAL_NAMES = {".git", ".jj", ".hg", ".svn"}` (`GIT~1`/`JJ~1`/`HG~1`/`SVN~1`) writes/deletions (with `_is_jj_root` non-colocated `.jj` root discovery), NTFS ADS (`:stream`/`::$DATA`), Windows reserved devices (`COM0`–`LPT9`, `COM¹²³`/`LPT¹²³`), malformed RFC 8089 `file://` URIs, outside-VCS workspace escapes (supporting `workspace: "share" \| "branch"` `workspacePaths`), and secret literals (`v1.5.28` one-time `force_ask` on existing `Target` secrets) across `write_file`/`edit_file`/`notebook_edit`. |
| `PostToolUse` | `.agents/hooks.json` (grouped `matcher` + `hooks`, relative `hooks/...` CWD) | `.agents/hooks/post_tool_use_review.py` | Warns when paths touched via `write_file`/`edit_file` (`Edits` included)/`notebook_edit` look high-risk (`_is_jj_root` & `-c core.fsmonitor=false` root resolution), checks Python AST syntax, and emits `{"overwriteResult": ...}` when `run_command` `result` contains raw x86/x64 disassembly (`#2185` defense; `{}` otherwise; `sys.dont_write_bytecode = True`). |
| `Stop` | `.agents/hooks.json` (flat handler list, relative `hooks/...` CWD) | `.agents/hooks/stop_quality_gate.py` | Validates harness structure (`validate_harness.py --strict`), `.jj`-only non-`.git` clean bypass, fail-closed `git -c core.fsmonitor=false diff --no-ext-diff --no-textconv --check` (`run_git_diff_check`), and UTF-8 `-c core.fsmonitor=false -c core.quotepath=false` Turn-End Memory Sync (`MEMORY.md` / `docs/Terukirdo_Trajectory.txt`, skipped on child `rootConversationId` stops and deferred when `fullyIdle=false`), anchored to `<repo>/.agents/state/stop_gate_state.json` (or `.agent/state/...`) with CLI v1.5.7+ / v1.5.12 / v1.5.16 / v1.5.20 / v1.5.23 / v1.5.28 / v1.5.29 / v1.5.30 dual-mode `StopHookResult` protojson (`{"decision", "reason"}` on live `Stop` payloads; legacy `"status"` only on bare test fixtures) and `continuationActive` loop safety. |

Pre/Post hooks run around matched tool calls. Stop runs before completion. Hooks do not know the full product intent and do not replace skill selection, testing, or review.

## Request Events

| Request event | Typical route | Verification |
| --- | --- | --- |
| New feature | `product -> design/architecture -> implementation -> test` | Product docs, implementation checks, related tests |
| UI polish | `design -> implementation` | UI script, visual verification when possible |
| API/data change | `architecture -> implementation -> test` | Architecture script, targeted tests |
| Bug fix | `implementation -> test` | Regression test or targeted verification |
| Test work | `test` | `verify-change` script and relevant project tests |
| Release work | `deploy -> test -> operations` | Release script, rollback, monitoring |
| Incident | `operations -> deploy` when rollback or production config may change | Operations script, rollback criteria |
| Harness policy | harness files only | path checks, syntax checks, skill script checks |

## Skill Scripts

| Intent | Script |
| --- | --- |
| product | `.agents/skills/plan-product/scripts/verify.ps1` |
| design | `.agents/skills/design-ui/scripts/verify.ps1` |
| architecture | `.agents/skills/plan-architecture/scripts/verify.ps1` |
| implementation | `.agents/skills/implement-feature/scripts/verify.ps1` |
| test | `.agents/skills/verify-change/scripts/verify.ps1` |
| deploy | `.agents/skills/prepare-release/scripts/verify.ps1` |
| operations | `.agents/skills/operate-app/scripts/verify.ps1` |

## Handoff Events

| When | Document |
| --- | --- |
| Current task state must be preserved | `docs/handoff/current-state.md` |
| A decision is confirmed | `docs/handoff/decisions.md` |
| A missing answer remains after the user defers it | `docs/handoff/open-questions.md` |
| A blocking question is deferred | `docs/handoff/open-questions.md` |
| Follow-up work remains | `docs/handoff/next-actions.md` |

Do not use handoff docs as a command log. Report the need first, then record reusable status, decisions, questions, and next actions only after user request or approval.
