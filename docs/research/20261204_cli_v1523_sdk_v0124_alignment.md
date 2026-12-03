# Research Intelligence Bundle: Terukirdo v6.0 Alignment to Antigravity CLI v1.5.23 & Python SDK v0.1.24

- **Date**: 2026-12-04
- **Target CLI Baseline**: Antigravity CLI `v1.5.23` (`v1.5.21`, `v1.5.22`, `v1.5.23` cumulative delta over `v1.5.20`)
- **Target Python SDK Baseline**: `google-antigravity` `v0.1.24` (Confirmed latest release on PyPI & GitHub as of 2026-12-04)
- **Swarm Research Roster**: `rfc-scout` (`gemini-4-neon-xhigh`), `oss-scout` (`claude-sonnet-5-5-high`), `cve-scout` (`gemini-pro-orchestrator-argon`), `bench-scout` (`gemini-4-hydrogen-xhigh`) — all terminated (`0` active scouts) prior to Phase 3

---

## 1. Verified Primary Sources & Release Ledger

1. **Antigravity CLI Repository & Changelog**:
   - `https://github.com/google-antigravity/antigravity-cli`
   - `https://github.com/google-antigravity/antigravity-cli/blob/main/CHANGELOG.md`
   - Release `1.5.21` (`2026-12-01T07:58:47Z`): `https://github.com/google-antigravity/antigravity-cli/releases/tag/1.5.21`
   - Release `1.5.22` (`2026-12-02T07:05:10Z`): `https://github.com/google-antigravity/antigravity-cli/releases/tag/1.5.22`
   - Release `1.5.23` (`2026-12-03T07:31:12Z`): `https://github.com/google-antigravity/antigravity-cli/releases/tag/1.5.23`
2. **Google Antigravity Python SDK (`v0.1.24`)**:
   - PyPI Package: `https://pypi.org/project/google-antigravity/`
   - PyPI JSON Metadata: `https://pypi.org/pypi/google-antigravity/json` (`version: "0.1.24"`, uploaded `2026-11-19T15:44:26Z`, `requires-python >= 3.10`)
   - GitHub Source: `https://github.com/Google-Antigravity/antigravity-sdk-python` (latest `main` commit `97c5c53d` on `2026-11-18T20:46:54Z`)
3. **Protocol & Plugin Specifications**:
   - Agent Client Protocol (ACP) `session/fork` RFD: `https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/rfds/session-fork.mdx`
   - ACP v1 Schema: `https://github.com/agentclientprotocol/agent-client-protocol/blob/main/schema/v1/schema.unstable.json`
   - Agent Plugins `1.1.0` Specification: `https://github.com/agentplugins/agent-plugins-spec/blob/main/spec/1.1.0.md`
   - Agent Plugins `1.1.0` Hooks Schema: `https://raw.githubusercontent.com/agentplugins/agent-plugins-spec/main/schemas/1.1.0/hooks.schema.json`
4. **Tracked Upstream Issues**:
   - Issue `#1890` (Custom-agent `4.00x` surcharge reverted `2026-11-30T06:00:32Z`, post-revert KV-cache & anti-abuse shield): `https://github.com/google-antigravity/antigravity-cli/issues/1890`
   - Issue `#2194` (`invoke_subagent` locked to 4 tier enums `inherit|pro|flash|flash_lite` in `v1.5.23`): `https://github.com/google-antigravity/antigravity-cli/issues/2194`
   - Issue `#1886` (3-stage client-side safety monitor `agy_tool_safety` -> `sir_flash_lite` -> `severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` quota drain): `https://github.com/google-antigravity/antigravity-cli/issues/1886`
   - Issue `#1892` (Synchronous `FLASH_LITE` shell pre-check latency `+3.5–3.8s` on compound commands): `https://github.com/google-antigravity/antigravity-cli/issues/1892`
   - Issue `#2185` (Pre-invocation context summarization `HTTP 400 content_filter` wedge when raw assembly sits in history): `https://github.com/google-antigravity/antigravity-cli/issues/2185`

---

## 2. Empirical Baseline Telemetry (`agy 1.5.23` Local Environment)

- **Installed CLI Binary**: `agy --version` -> `1.5.23` (`exit_code == 0`).
- **Live `agy models` Catalog (`20` Active Frontier Slugs — 100% Parity with `AGY_CLI_V1520_CATALOG_MODELS`)**:
  - **14 Gemini 4 Slugs**: `gemini-4-neon-{low,medium,high,xhigh}` (4), `gemini-4-carbon-{low,medium,high}` (3), `gemini-4-hydrogen-{low,medium,high,xhigh}` (4), `gemini-pro-orchestrator`, `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator-argon` (3).
  - **6 External Claude 5.5 Slugs**: `claude-opus-5-5-{low,medium,high}` (3), `claude-sonnet-5-5-{low,medium,high}` (3).
  - **Retired Standalone Slugs Overlap**: `0` (`gemini-4-argon-*`, `gemini-3.8-flash-*`, and `gpt-oss-120b-medium` remain pruned from standalone `agy models`, while `gemini-pro-orchestrator-argon` and subagent `Model="pro"|"flash"|"flash_lite"` wire tiers remain 100% active).
- **Existing Test Suite Baseline (`HEAD 6c17212`)**:
  - `python scripts/harness/validate_harness.py --strict`: `Harness Validation PASSED.` (`exit_code == 0`, `191.44 ms`).
  - `python -m pytest tests/harness -q`: **`106 passed in 80.40s`** across `19` test files (`exit_code == 0`).
  - `agy plugin validate --strict --json` on ephemeral plugin fixture (`0` agents, `3` hooks, `4` rules, `20` skills): **`exit_code == 0`, `errors=[]`, `warnings=[]`** on `v1.5.23`.
- **Rule & SSOT UTF-8 Byte Budgets (`MAX_RULE_FILE_BYTES = 24,000`, all `bom=False`)**:
  - `.agents/rules/documentation.md`: `2,811` B (`21,189` B headroom)
  - `.agents/rules/evidence.md`: `3,241` B (`20,759` B headroom)
  - `.agents/rules/planning.md`: `1,784` B (`22,216` B headroom)
  - `.agents/rules/safety.md`: `15,663` B (`8,337` B headroom)
  - `AGENTS.md`: `36,636` B (`470` lines, CRLF). **Critical Empirical Discovery**: Antigravity enforces a `24,000`-byte per-rule-file inline cap (truncated on line boundaries) and a `20,000`-token `defaultRulesBudget`. In live `v1.5.23` sessions, `AGENTS.md` (`36,636` B) is truncated after **`23,732` bytes** (`<truncated 12904 bytes>` around line 264), hiding downstream sections (SDK Interoperability, `PROJECT-CUSTOM`, Rework Handle Reuse, Legion Flow, Write Exception, Turn-End Memory Sync, Approval Binding, Final Control) from the inline `<RULE[AGENTS.md]>` block unless `AGENTS.md` stays within `24,000` bytes OR moves verbose prose / leverages `v1.5.23` leading YAML frontmatter (`description`).

---

## 3. Technical Specification Delta (`v1.5.21` -> `v1.5.23` & SDK `v0.1.24`)

### 3.1 Hooks, Permissions & Plugin Validation (`v1.5.21`–`v1.5.23`)
1. **Native `.agents/hooks.json` vs Portable Agent Plugins `1.1.0` `hooks.json`**:
   - Native `.agents/hooks.json` (`camelCase` protojson) `PostToolUse` hooks (`v1.5.21`) accept `{}` (no change) or `{"overwriteResult": "<string>"}` on stdout to replace/redact tool output before the model sees it (`additional_context` belongs to Agent Plugins `1.1.0` portable `hooks.json`, not native `.agents/hooks.json`).
   - `v1.5.22` restored **`rootConversationId`** in common hook stdin metadata (including inside subagents, alongside `conversationId`) and restored **`result`** in `PostToolUse` stdin payloads.
   - `v1.5.23` upgraded `agy plugin validate` to validate Agent Plugins `1.1.0` manifests, versioned `mcp.json`, and portable `1.1.0` `hooks.json` (`UserPromptSubmit` + missing local script paths).
2. **Permission & Sandbox Hardening (`v1.5.22`–`v1.5.23`)**:
   - `v1.5.23` fixed `Ask` rules and `force_ask` hooks saving persistent allow rules or broader targets: approvals now apply **only to that single call**, and compound commands enforce the `Ask` rule of any protected subcommand.
   - `v1.5.23` fixed `/permissions` erasing unrecognized keys in `~/.gemini/config/config.json`.
   - `v1.5.22` fixed sandboxed shell commands failing when `read_file`/`write_file` permission rules use relative paths (`.env`, `.git/`).
   - `v1.5.21` fixed singular `.agent/` customization manifests resolving repo-relative paths from inside `.agent/` instead of the repository root.

### 3.2 Built-in Tools, CLI Subcommands & Runtime Reliability (`v1.5.21`–`v1.5.23`)
1. **Atomic Multi-Edit `edit_file` (`v1.5.22`) & Issue `#1886` Synergy**:
   - `edit_file` supports `Edits: Array<{ Target: string, Replacement: string }>` applied against the pre-call file state with zero partial writes if any hunk fails.
   - Upstream telemetry on Issue `#1886` (`#issuecomment-7374182574`, `2026-12-03`, across `agy 1.5.16 -> 1.5.23`) proved that Stage 1 (`agy_tool_safety`) flags `edit_file` (`unsupported_tool`, `1,207` hits) and `unquoted_shell_operators` (`858` hits), escalating even **without** `sir_flash_lite` HTTP 429s to Stage 3 (`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar`, median `300,064` trajectory chars). Batching multi-hunk changes into a single atomic `edit_file(Path=..., Edits=[...])` call reduces Stage-1/2/3 evaluations by `N - 1` per file!
2. **`agy usage` Subcommand (`v1.5.22`)**:
   - `agy usage [--json] [--output-format text|json|stream-json]` checks account quota (`gemini-weekly`, `gemini-5h`, `3p-weekly`, `3p-5h`) without opening a conversation.
3. **Standalone `AGENTS.md` / `GEMINI.md` Frontmatter (`v1.5.23`) & Versioned Skills (`v1.5.21`)**:
   - `AGENTS.md` and `GEMINI.md` support an optional leading YAML `description` (or `summary`) field so agents still see rule summaries when active rules exceed the `20,000`-token `defaultRulesBudget` and are listed as pointers.
   - Versioned skill directories (`<package>/<version>/SKILL.md`) load only one version (`stable` or highest SemVer).
4. **ACP `session/fork` & `-32002` (`v1.5.23`), Remote `!` Bash (`v1.5.23`), Adaptive Color Scheme (`v1.5.23`), Swarm & Subagent Fixes (`v1.5.21`–`v1.5.22`)**:
   - `agy acp` advertises `agentCapabilities.sessionCapabilities.fork: {}` (`session/fork` instant conversation branching without history replay) and returns JSON-RPC `-32002` (`Resource not found`) for unknown `sessionId` across `session/prompt`, `session/set_model`, `session/set_mode`, and `session/set_config_option`.
   - `v1.5.21` fixed Swarm `read_board` advancing its cursor past the `10 KB` cap, fixed mid-conversation model-switch compaction `HTTP 400 Invalid signature in thinking block` (Gemini <-> Claude), and capped image decoding at `32,768` px/axis.
   - `v1.5.22` fixed subagents stopping idle after `send_message` to child/peer agents, fixed dynamic subagent stop-hook loop caps (default `10`), cached evicted step sizes in memory, retained compact shell summaries, and added Windows PowerShell 5.1 cmdlet + `$LASTEXITCODE` guidance.
   - `v1.5.23` fixed OAuth 1-hour token proactive refresh/retry, combined reasoning+output token retry guidance, stateless HTTP MCP elicitation binding, and `colorScheme: "adaptive"`.
5. **Python SDK `google-antigravity` `v0.1.24` Verified Surface**:
   - Exports `39` top-level symbols (`Agent`, `LocalAgentConfig` [`vertex=True`], `LiteRTAgentConfig` [`litert-lm >= 0.19.1`], `LocalOpenAIAgentConfig`, `CapabilitiesConfig`, `CompactionConfig`, `RetryConfig`, `ToolOutputTruncationConfig`, `DEFAULT_MODEL = "gemini-4-hydrogen"`, `ThinkingLevel.EXTRA_HIGH = "xhigh"`, etc.) and `25` `google.antigravity.hooks` symbols (`pre_tool_call_decide`, `post_tool_call`, `on_compaction`, `stop`, etc.). Core Terukirdo scripts MUST remain 100% stdlib-only (`test_cli_v1520_sdk_alignment.py::test_05`).

---

## 4. Code Audit & Regression Constraints Identified for Phase 3 Debate

1. **Hook Security & Compatibility Gaps Found in `.agents/hooks/`**:
   - **`_is_safe_conversation_id` (`pre_tool_use_policy.py:222-225`)**: Rejects `/`, `\`, `..`, but does not reject `:` (Windows drive-relative `C:foo` or NTFS ADS `id:stream`) or `\x00` / whitespace.
   - **`rootConversationId` (`v1.5.22`) Isolation**: Must NEVER be used in `_resolve_active_role` (would let Read-Only subagents read parent root transcript with `active_role=None` and bypass Read-Only lock!) and must NEVER widen `build_allowed_prefixes` write paths. May ONLY be used read-only as a fallback parent user-intent source (`/agent-legion`, `/swarm`, `/ultimate-make`) when child local inputs do not contradict it.
   - **`edit_file` Existing-Secret Removal/Modification (`pre_tool_use_policy.py:1391-1404` vs `safety.md:34,38`)**: `_extract_written_content` already scans `Replacement` and `Edits[*].Replacement` (`deny`), but `Target` and `Edits[*].Target` are uninspected — removing/replacing an existing hardcoded secret currently returns `allow` instead of `force_ask`!
   - **Compound Subcommand Bypass in `check_command_line` (`pre_tool_use_policy.py:1181-1229`)**: `check_command_line` only parses `tokens[0]` of the unsplit string (`echo ok ; git reset --hard` or `git status ; git commit -m "x"` bypasses `main_cmd == "git"`), and `git clean -n -fd` returns `allow` because `-n` is checked before `-f`!
   - **Singular `.agent/` Root Resolution (`v1.5.21`)**: `resolve_repo_root` in `pre_tool_use_policy.py`, `post_tool_use_review.py`, and `stop_quality_gate.py` checks `root.name == ".agents"` only; expanding to `{".agents", ".agent"}` handles non-git singular `.agent/` execution cleanly.
   - **`post_tool_use_review.py` (`v1.5.21`–`v1.5.22`)**: Must preserve `respond_json({})` whenever no `overwriteResult` redaction is triggered (`test_post_tool_hook.py` asserts `decision == {}`). Can add `Edits`/`path`/`file_path` path extraction and optional raw-x86-assembly safety sanitization via `{"overwriteResult": ...}` ONLY when `result` payload contains raw native disassembly dump lines (defending against Issue `#2185` context summarization `HTTP 400 content_filter` wedge!).
2. **Strict `0-diff` Baseline Test Invariants (`19` Existing Files / `106` Tests)**:
   - Every required historical token in `Terukirdo_Protocol_v6.0.md`, `AGENTS.md`, `README.md`, `safety.md`, `event-map.md`, `agents/README.md`, `terukirdo-roles/SKILL.md`, and all `9` `personas/*.md` (`v1.5.20`, `v1.5.16`, `v1.5.12`, `0.1.24`, `2026-11-30`, `86.8%`, `sir_flash_lite`, `severe_internal_risks_agy`, `gemini-4-hydrogen-sonar`, `-32002`, `--conversation`, `LocalAgentConfig`, `vertex=True`, `LiteRTAgentConfig`, `BudgetConfig`, `PreToolHookDecision`, `scripts/hermes_guest.py`, `-t ""`, `--preflight`, `(quota_exceeded)`) MUST remain present!
   - `AGENTS.md` cannot have UTF-8 BOM; leading YAML frontmatter `---\r\ndescription: ...\r\n---\r\n` is 100% compatible with `sync_harness.py` (`sync_agents_md` `PROJECT-CUSTOM` merge) and all 19 baseline test files. Furthermore, tightening verbose prose in `AGENTS.md` (while keeping every tested token!) so total byte size drops **under `24,000` bytes** would eliminate the `<truncated 12904 bytes>` blind spot completely!
   - `README.md` badge `Harness_Tests-<N>_Passed` MUST equal total discovered tests (`106 + new_tests`).
   - Zero `file:///` strings in any `.md` file; zero non-stdlib imports in harness/hook/skill scripts.
