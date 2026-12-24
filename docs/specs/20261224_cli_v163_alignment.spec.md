# SPEC-20261224-CLI-V163-ALIGNMENT: Antigravity CLI v1.6.2–v1.6.3 Security, JSONC/Plugin Validator, Operational Primitives & Hybrid Carbon-CoralBricks 1-Stage Zero-Baseline-Diff Alignment

- **SPEC ID**: `SPEC-20261224-CLI-V163-ALIGNMENT`
- **Lifecycle Status**: `LOCKED` (Master Confirmed Decisions `1-A`, `2`, and `3` on `2026-12-24`)
- **Baseline**: `Terukirdo Protocol v6.0 + Antigravity CLI v1.6.1 23-Slug Gemini Helium Baseline + SPEC-20261223-CORALBRICKS-HERMES-PRESET (HEAD ad91159bfc2bd4b1cdab53b46d43dac7ae3a2f6c on branch 20261215a · Live agy 1.6.3 · Python 3.14 · 173/173 Passing Harness Tests Across 27 Suites)`
- **Date**: `2026-12-24`
- **Target Branch**: `20261215a`
- **Risk Classification**: `Tier 2` (1-Stage evolution across `.agents/hooks/pre_tool_use_policy.py`, `scripts/harness/validate_harness.py`, lossless SSOT compaction, skill/dispatch documentation, and dedicated regression suite `tests/harness/test_cli_v163_alignment.py`; strict `0-diff` vs `HEAD` across all `27` existing test suites, `sync_harness.py`, `codex_worker.py`, `hermes_worker.py`, `hermes_disasm.py`, `hermes_guest.py`, `common.py`, `post_tool_use_review.py`, `stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, and all `9` `personas/*.md`)
- **Master Decision Binding**:
  - `확정 결정: 1-A` — Preserve the 4-tier subagent `Model` physical lock (`VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` and `CANONICAL_ROLE_MODELS` / `EXPECTED_AGENT_MODELS` in `.agents/hooks/pre_tool_use_policy.py` and `scripts/harness/validate_harness.py`) across all `9` canonical `[TERUKIRDO_ROLE: <role>]` subagents for 100% cross-provider (`Claude 5.5`, Enterprise, Google Workspace, Vertex AI ADC/PAYG, Personal Gemini) determinism, while exporting `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` (`17` Gemini picker display names introduced for personal Google Account Gemini sessions in CLI `v1.6.2`) alongside `AGY_CLI_V162_*` and `AGY_CLI_V163_*` 23-slug catalog constants (`AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS`) and documenting the `v1.6.2` subagent model-picker boundary in `docs/harness/multi-engine-dispatch.md`.
  - `확정 결정: 2` — Synchronize Antigravity CLI `v1.6.2` and `v1.6.3` security, validator, and operational primitives in a clean **1-Stage Zero-Baseline-Diff Evolution** (`173/173` existing tests pass out-of-the-box on live `agy 1.6.3`): harden `PreToolUse` `agy` `-c` boolean vs two-argument flag parsing and `plugin(s)`/`mcp`/`agent(s)` subcommand rules; add 100% Python stdlib `parse_jsonc_bytes` (UTF-8 BOM, line/block comments outside strings, trailing commas) and `plugin.json` reparse containment to `validate_harness.py`; and losslessly compact `AGENTS.md` (`<= 19,200` B, anchors `< 14,000` B, all `66` pinned tokens preserved) while syncing `v1.6.2`–`v1.6.3` primitives across SSOT, skills, and dispatch docs.
  - `확정 결정: 3` — Execute via a **Hybrid Two-Card Partition** respecting `scripts/harness/hermes_worker.py` `PERMANENT_PROTECTED_FILES` / `PERMANENT_PROTECTED_DIRS`: `CARD-V163-KERNEL` (`agy-worker` on `Gemini Carbon High`, `Model="inherit"`) implements protected kernel, hook, SSOT, skill, index, and final ledger files, while `CARD-V163-HERMES` (`Helium Hermes Operator` via `/hermes --preset coral`, `deepseek-v4.1-flash-abliterated-value`, `--reasoning max`, `Concurrency = 1` FIFO lock) authors the non-kernel docs + `tests/harness/test_cli_v163_alignment.py` (`+8` tests -> `28` suites / `181` total tests) and runs a schema-validated 0th-pass heterologous 4-element diff review (`hermes_worker.py review --preset coral --uncommitted`) prior to canonical `first-reviewer` (`pro`), `tech-expert` (`pro`), `universal-final-controller` (`flash`), and `final-approach-control` (`flash`).

---

## 1. Problem Definition

Local Antigravity CLI upgraded across two point releases from the repository's `v1.6.1` baseline to **`v1.6.3`** (`v1.6.1` -> `v1.6.2` -> `v1.6.3`). Inspection of live `agy 1.6.3` (`agy --help`, `agy plugin --help`, `agy mcp --help`, `agy changelog`, and the `invoke_subagent` tool schema) against `.agents/hooks/pre_tool_use_policy.py`, `scripts/harness/validate_harness.py`, and SSOT files identified four concrete technical gaps:

1. **Gap 1 (`PreToolUse` `agy` `-c` Boolean Flag Desynchronization & Un-Gated `plugin(s)` / `mcp` / `agent(s)` Subcommands in `.agents/hooks/pre_tool_use_policy.py`)**:
   - In `.agents/hooks/pre_tool_use_policy.py` (`L494-L515` and `L2476-L2540`), `AGY_TWO_ARG_FLAGS` erroneously classifies `-c` as a two-argument option, and `_check_write_role_agy_args` (`L2501`) treats `-c<val>` as an attached value option. In live `agy 1.6.3 --help`, `-c` is a zero-argument boolean short alias for `--continue` (whereas `-r` and `--resume` are the short and long value aliases for `--conversation`). Because `_check_write_role_agy_args` advances `idx += 2` when encountering `-c`, invocations such as `agy -c server start`, `agy -c remote-control start`, `agy -c mic-serve`, `agy -c install`, `agy -c update`, or `agy -c logout` consume the positional subcommand (`server`, `remote-control`, `install`, etc.) as `-c`'s argument and bypass `force_ask`.
   - Conversely, genuine two-argument CLI flags exposed by `agy 1.6.3 --help` (`--agent`, `--input-format`, `--json-schema`, `--log-file`, `--print-timeout`, `--project`, `-r`, `--resume`) are missing from `AGY_TWO_ARG_FLAGS`, allowing flag values (such as `agy --project server -p "hi"` or `agy -r install -p "hi"`) to be misparsed as positional subcommands.
   - Write-role `_check_write_role_agy_args` does not gate mutating plugin or MCP subcommands (`agy plugin install|uninstall|enable|disable|import`, alias `agy plugins ...`, and `agy mcp add|remove|enable|disable`) with `force_ask`, despite `agy 1.6.2`–`1.6.3` introducing mandatory `/plugin` hook review gates (`needs review`) and plugin MCP folder-lock lifecycle protections on Windows.
   - Read-only `_check_readonly_agy_args` (`L2543-L2671`) permits `agy plugin validate` (`L2643`) but rejects its exact CLI alias `agy plugins validate` and read-only agent inventory commands `agy agents` / `agy agent`.

2. **Gap 2 (`validate_harness.py` Missing `v1.6.2`–`v1.6.3` Catalog Constants, JSONC + UTF-8 BOM Config Parsing & `plugin.json` Reparse Containment)**:
   - `scripts/harness/validate_harness.py` (`L137-L159`) exports catalog constants only up to `AGY_CLI_V161_*` and lacks `AGY_CLI_V162_*`, `AGY_CLI_V163_*` (`23` live slugs, `8` retired standalone slugs), and `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` (`17` personal-account Gemini model-picker display strings).
   - `agy 1.6.2` and `agy 1.6.3` updated `mcp_config.json` and `plugin.json` loaders to tolerate JSON with Comments (JSONC: `//` line comments, `/* ... */` block comments, trailing commas before `}` or `]`) and leading UTF-8 byte order marks (`\xef\xbb\xbf`), while confining `plugin.json` manifests against symlink and Windows NTFS junction (`os.path.isjunction`) workspace escapes. `validate_optional_workspace_security_files` (`L1439-L1498`) currently checks file-type/reparse containment on optional `mcp_config.json`/`mcp.json` and `cli-server.lock`, but neither validates JSONC syntax/object structure on optional MCP configs nor checks optional `plugin.json`, `.antigravity-plugin/plugin.json`, and `.gemini-plugin/plugin.json` for reparse containment and JSONC top-level object validity.

3. **Gap 3 (`v1.6.2` Personal-Account Gemini Subagent Picker Display Models vs Cross-Provider 4-Tier Determinism)**:
   - `agy 1.6.2` added `17` Gemini display names (`"Gemini Neon (High)"` .. `"Orchestrator (Carbon)"`) to the `invoke_subagent` `Model` schema enum, active strictly when the parent session runs on a Gemini model signed into a personal Google Account. On `Claude 5.5`, Gemini Enterprise, Google Workspace, and Vertex AI ADC/PAYG sessions, these display strings are unsupported or unavailable. Without explicit `1-A` codification and regression tests, agents could attempt to pass display names on canonical `[TERUKIRDO_ROLE: <role>]` dispatches and break cross-provider role portability and `pro`/`flash` review separation.

4. **Gap 4 (SSOT Byte Ceiling Proximity & Undocumented `v1.6.2`–`v1.6.3` Operational Primitives)**:
   - `AGENTS.md` stands at `18,998 / 19,200` B (`202` B below its hard `19,200` B ceiling; `## Final Control` at `12,410` B and `APPROVED FOR COMMIT ONLY` at `12,824` B `< 14,000` B), `.agents/rules/safety.md` at `17,529 / 21,500` B, and `.agents/skills/terukirdo-roles/SKILL.md` at `22,665` B (`body_lstrip < 24,000` B). Adding `v1.6.2`–`v1.6.3` operational invariants without first losslessly compacting unpinned duplicate prose in `AGENTS.md` would breach `19,200` B or violate `AGENTS_MD_66_PINNED_TOKENS` / `SAFETY_MD_21_PINNED_TOKENS`.

---

## 2. Research & Global Benchmark

1. **Empirical Verification of Live `agy 1.6.3` CLI Grammar & Changelog (`1.6.2`–`1.6.3`)**:
   - **CLI Flag Matrix (`agy --help`)**: Verified that `-c` is strictly boolean (`Short alias for --continue`), `-r` and `--resume` are value-taking aliases for `--conversation`, `-i` is value-taking (`--prompt-interactive`), `-p` is value-taking (`--print`), `-m` is value-taking (`--model`), and `--agent`, `--input-format`, `--json-schema`, `--log-file`, `--print-timeout`, and `--project` all take a separate value token (or `--flag=value`).
   - **Plugin, MCP & Agent Subcommands (`agy plugin --help`, `agy mcp --help`, `agy --help`)**:
     - `agy plugin` (with top-level alias `agy plugins`) exposes `list [--json]`, `import [source]`, `install <target>`, `uninstall <name>[@<marketplace>]`, `enable <name>[@<marketplace>]`, `disable <name>[@<marketplace>]`, `validate [target] [--strict] [--json]`, and `help`.
     - `agy mcp` exposes `add`, `remove`, `list`, `enable`, and `disable`.
     - `agy agent` and `agy agents` both run read-only agent listing (`List available agents`), fixed in `1.6.1`–`1.6.2` to avoid creating stray conversations or crashing on store errors.
   - **Live `invoke_subagent.Model` Schema Inspection**: Confirmed the exact `21` enum members in `agy 1.6.3` = `4` canonical wire tiers (`inherit`, `flash_lite`, `flash`, `pro`) + `17` personal-account Gemini picker display strings (`Gemini Neon (High|XHigh|Medium|Low)`, `Gemini Carbon (Medium|High|Low)`, `Gemini Helium (High|XHigh|Medium|Low)`, `Gemini Hydrogen (High|XHigh|Medium|Low)`, `Orchestrator (Neon|Carbon)`), while `agy models` retains `100%` 23-slug parity with `v1.6.0`–`v1.6.1`.
   - **Out-of-the-Box Baseline Test Compatibility**: All `27` existing harness test files (`173/173` tests) already pass unmodified on live `agy 1.6.3` because `SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT` version-gated historical live-RPC assertions via `ver_tuple >= (1, 6, 0)` and generalized dynamic `discovered_total` badge checks. Consequently, zero historical test edits and zero preparatory commits are needed (**1-Stage Zero-Baseline-Diff Evolution**).

2. **Standards & Upstream Security Benchmarks**:
   - **JSON & JSONC Lexical Parsing (IETF RFC 8259 / ECMA-404 / Unicode UTF-8 BOM `U+FEFF`)**: Naively stripping `//.*` or `/\*[\s\S]*?\*/` with regular expressions corrupts valid RFC 8259 string literals containing URLs (`"https://..."`) or glob patterns (`"src/**/test.py"`). A deterministic single-pass character state machine tracking `in_string` and `escape` (`\"`, `\\`) strips `//` and `/* ... */` comments strictly outside double-quoted strings while preserving line breaks for accurate diagnostic line numbers, followed by a string-aware pass removing trailing commas before `}` or `]` and standard `json.loads(...)` decoding.
   - **Windows NTFS Reparse-Point & File-Lock Confinement (`FILE_ATTRIBUTE_REPARSE_POINT = 0x400`, `os.path.isjunction`)**: Aligns `validate_harness.py` with `agy 1.6.1`–`1.6.3` workspace confinement across `mcp_config.json`, `mcp.json`, and `plugin.json` manifests (`.antigravity-plugin/plugin.json`, `.gemini-plugin/plugin.json`, root `plugin.json`), rejecting escaping symlinks, NTFS directory junctions, and non-regular files (such as named pipes or device nodes).
   - **Key `v1.6.2`–`v1.6.3` Runtime Primitives**:
     - Saved permission rule precedence `ask > allow` (`1.6.2`: saved `allow` no longer overrides `ask` on the same target; `strict` mode prompts on browser downloads).
     - Startup admin-policy race closure & `--remote-agent` preset precedence (`1.6.3`: `--dangerously-skip-permissions` cannot override loaded admin controls, admin policy refresh cannot clear `--sandbox`, and remote permission presets take immediate precedence).
     - Parallel tool batching up to `16` consecutive parallel-safe tool calls per turn (`1.6.2`), `64 MiB` encoded media request budget on personal Google Account Gemini sessions (up from `24 MiB`, `1.6.2`), skill-aware context compaction reminding agents of previously read `SKILL.md` files (`1.6.2`), CRLF line-ending preservation on full-file overwrites (`1.6.2`), untracked nested Git repository skip during subagent/`/swarm` Git worktree creation (`1.6.3`), `--remote-agent` `/rewind` (`1.6.2`) & `/diff` (`1.6.3`), and non-retryable unavailable-model / TLS certificate errors vs retryable print-mode timeouts (`1.6.3`).

---

## 3. Architecture & Conference Decisions

### ADR-01 (`확정 결정: 1-A`): Preserve 4-Tier Subagent `Model` Physical Lock & Export `v1.6.2`–`v1.6.3` Catalog + `17` Picker Display Constants
- **Decision**:
  1. Keep `VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` and `CANONICAL_ROLE_MODELS` / `EXPECTED_AGENT_MODELS` physically enforced in `.agents/hooks/pre_tool_use_policy.py` and `scripts/harness/validate_harness.py` for all `9` canonical `[TERUKIRDO_ROLE: <role>]` subagents. Passing any `v1.6.2` display name (such as `"Gemini Neon (High)"` or `"Orchestrator (Carbon)"`) on a canonical `[TERUKIRDO_ROLE: <role>]` call continues to fail closed with `{"decision": "deny"}` (`Cross-Model Separation Violation`), guaranteeing `100%` provider portability across `Claude 5.5`, Enterprise, Workspace, Vertex AI, and Personal Gemini sessions.
  2. Export `AGY_CLI_V162_HELIUM_MODELS`, `AGY_CLI_V162_RETIRED_STANDALONE_SLUGS`, `AGY_CLI_V162_GEMINI_MODELS`, `AGY_CLI_V162_EXTERNAL_MODELS`, `AGY_CLI_V162_CATALOG_MODELS`, `AGY_CLI_V163_HELIUM_MODELS`, `AGY_CLI_V163_RETIRED_STANDALONE_SLUGS`, `AGY_CLI_V163_GEMINI_MODELS`, `AGY_CLI_V163_EXTERNAL_MODELS`, `AGY_CLI_V163_CATALOG_MODELS` (`23` live slugs, `8` retired standalone slugs; `100%` set equality with `AGY_CLI_V161_*` and `AGY_CLI_V160_*`), and `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` (`17`-element `frozenset`) in `scripts/harness/validate_harness.py`.

### ADR-02 (`확정 결정: 2` — Hook Security): `PreToolUse` `agy` `-c` Boolean Fix, Two-Arg Flag Parity & `plugin(s)`/`mcp`/`agent(s)` Matrix
- **Decision**:
  1. **Fix `AGY_TWO_ARG_FLAGS` in `.agents/hooks/pre_tool_use_policy.py`**:
     - Remove boolean `"-c"` (`--continue`).
     - Add genuine two-argument CLI flags `"--agent"`, `"--input-format"`, `"--json-schema"`, `"--log-file"`, `"--print-timeout"`, `"--project"`, `"-r"`, and `"--resume"`.
     - Update attached short-option skipping in `_check_write_role_agy_args` from `tok.startswith(("-p", "-i", "-c", "-m"))` to `tok.startswith(("-p", "-i", "-r", "-m"))` so `-r<conv_id>` is consumed as one token while `-c` never swallows a following subcommand (`agy -c server start` -> `pos = ["server", "start"]` -> `force_ask`).
  2. **Write-Role `plugin(s)` & `mcp` Mutation Gate (`_check_write_role_agy_args`)**:
     - When `sub in {"plugin", "plugins"}`: if `has_help` or `sub_act in {"", "validate", "list", "help"}` (note: bare `agy plugin` prints help, while mutating actions are `{"install", "uninstall", "enable", "disable", "import"}`), evaluate deterministically: return `("force_ask", ...)` whenever `not has_help` and `sub_act in {"install", "uninstall", "enable", "disable", "import"}`; keep `validate`, `list`, `help`, and `--help`/`-h` at `("allow", "")`.
     - When `sub == "mcp"`: return `("force_ask", ...)` whenever `not has_help` and `sub_act in {"add", "remove", "enable", "disable"}`; keep `list`, `help`, and `--help`/`-h` at `("allow", "")`.
  3. **Read-Only `plugins validate` & `agent(s)` Allowlist (`_check_readonly_agy_args`)**:
     - Extend `sub == "plugin"` to `sub in {"plugin", "plugins"}` allowing `(len(pos) == 1 and has_help) or (len(pos) in {2, 3} and pos[1] == "validate")`, while continuing to `deny` `install`, `uninstall`, `enable`, `disable`, `import`, and `list` in `READ_ONLY_ROLES`.
     - Extend `sub in {"version", "models", "usage", "changelog"}` to `sub in {"version", "models", "usage", "changelog", "agent", "agents"}` (`len(pos) == 1`), while rejecting extra positional arguments or non-allowlisted flags with `deny`.
     - Maintain `0` direct `respond_json` calls in `.agents/hooks/pre_tool_use_policy.py` (`100%` funneled through `respond_pre_tool_decision`).

### ADR-03 (`확정 결정: 2` — Static Validator): Stdlib `parse_jsonc_bytes` & `plugin.json` / `mcp_config.json` Security Validation
- **Decision**:
  1. Add `parse_jsonc_bytes(raw_bytes: bytes, label: str = "<jsonc>") -> object` in `scripts/harness/validate_harness.py` using `100%` Python stdlib:
     - Reject non-`bytes` inputs or embedded NUL bytes (`b"\x00"` in `raw_bytes`) with `ValueError`.
     - Strip optional leading UTF-8 BOM (`b"\xef\xbb\xbf"`) and decode strict UTF-8 (`raw_bytes.decode("utf-8")`).
     - Strip `//` single-line comments and `/* ... */` multi-line block comments strictly outside double-quoted JSON string literals (respecting `\\` and `\"` escapes inside strings so `"https://..."` and `"/*not-comment*/"` remain untouched; raising `ValueError` on unclosed `/*` block comments; preserving `\n` characters for accurate line numbers).
     - Strip trailing commas (`,`) outside double-quoted strings when followed only by whitespace and `}` or `]`.
     - Decode via `json.loads(...)`, converting `json.JSONDecodeError` into a descriptive `ValueError` naming `label`.
  2. Extend `validate_optional_workspace_security_files(base_dir)` in `scripts/harness/validate_harness.py`:
     - **Optional MCP Configs** (`mcp_config.json`, `mcp.json`, `.agents/mcp_config.json`, `.agents/mcp.json`): in addition to existing `_check_workspace_containment_no_escape(..., reject_any_reparse=True)` and regular non-reparse file checks (`os.lstat` `stat.S_ISREG` and `not (st_file_attributes & 0x400)`), parse contents via `parse_jsonc_bytes`; report a validation error if parsing fails, if the root JSON value is not a `dict`, or if `"mcpServers"` is present and not a `dict`.
     - **Optional Plugin Manifests** (`plugin.json`, `.antigravity-plugin/plugin.json`, `.gemini-plugin/plugin.json`): when present (`os.path.lexists` or `_is_symlink_or_junction`), enforce `_check_workspace_containment_no_escape(..., reject_any_reparse=True)`, enforce regular non-reparse file status (`stat.S_ISREG` and `not (st_file_attributes & 0x400)`), parse contents via `parse_jsonc_bytes`, and report a validation error if parsing fails or if the root JSON value is not a `dict`.

### ADR-04 (`확정 결정: 2` — SSOT & Byte Budgets): Lossless Compaction & `v1.6.2`–`v1.6.3` Operational Sync
- **Decision**:
  - Compact unpinned duplicate prose in `AGENTS.md` so the updated `AGENTS.md` remains strictly `<= 19,200` B with `## Final Control` and `APPROVED FOR COMMIT ONLY` byte offsets `< 14,000` B, zero UTF-8 BOM, zero `<!--`, zero three-slash `file:` URIs, and `100%` preservation of all `66` tokens in `AGENTS_MD_66_PINNED_TOKENS`.
  - Synchronize `.agents/rules/safety.md` (`<= 21,500` B, all `21` tokens in `SAFETY_MD_21_PINNED_TOKENS` preserved), `Terukirdo_Protocol_v6.0.md`, `.agents/skills/terukirdo-roles/SKILL.md` (`body_lstrip < 24,000` B), `.agents/skills/{agent-legion,ultimate-make,multi-agent-conference}/SKILL.md`, `docs/harness/slash-skills/{codex,hermes}/SKILL.md` (`hermes` frontmatter `<= 450` B), `.agents/skills/terukirdo-roles/sub-skills/{codex-worker,hermes-worker}.md`, and `.agents/skills/self-evolution/scripts/index/skills_meta.json` (`skill_indexer.py --build`).

### ADR-05 (`확정 결정: 3` — Hybrid Execution): `CARD-V163-KERNEL` (`Carbon High`) + `CARD-V163-HERMES` (`/hermes --preset coral` & 0th-Pass Diff Review)
- **Decision**:
  - Partition all `25` implementation/doc/ledger/test files into two strictly disjoint Execution Cards aligned with `scripts/harness/hermes_worker.py` `PERMANENT_PROTECTED_FILES` and `PERMANENT_PROTECTED_DIRS`:
    1. **`CARD-V163-KERNEL` (`17` files — `agy-worker` on `Gemini Carbon High`, `Model="inherit"`)**: Modifies protected kernel scripts/hooks (`pre_tool_use_policy.py`, `validate_harness.py`), SSOT (`AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.0.md`), skills & `skills_meta.json`, and performs final post-verification ledger sync (`MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`).
    2. **`CARD-V163-HERMES` (`8` files — `Helium Hermes Operator` via `/hermes --preset coral`, `deepseek-v4.1-flash-abliterated-value`, `--reasoning max`, `Concurrency = 1` FIFO lock)**:
       - **Phase A (Workspace-Write Non-Kernel Implementation)**: Updates `docs/harness/{multi-engine-dispatch,README,event-map}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `README.md` (`Harness_Tests-181_Passed`), and creates `tests/harness/test_cli_v163_alignment.py` (`8` tests -> `181` total tests across `28` suites) using `--sandbox workspace-write` and explicit `--allowed-file` scoping.
       - **Phase B (0th-Pass Red-Team Diff Review)**: Executes `python -B -X utf8 scripts/harness/hermes_worker.py review --preset coral --uncommitted` to deliver a schema-validated heterologous 4-element diff audit across the combined uncommitted diff before canonical `first-reviewer` (`pro`), `tech-expert` (`pro`), `universal-final-controller` (`flash`), and `final-approach-control` (`flash`) gates.

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (`26` Total Files: `1` Spec File + `17` `CARD-V163-KERNEL` Files + `8` `CARD-V163-HERMES` Files)

1. **Frozen Specification (`CARD-V163-SPEC` — `1` File)**:
   - `docs/specs/20261224_cli_v163_alignment.spec.md`
2. **Protected Kernel, Hook, SSOT, Skill, Index & Final Ledger Scope (`CARD-V163-KERNEL` — `17` Files)**:
   - `.agents/hooks/pre_tool_use_policy.py`
   - `scripts/harness/validate_harness.py`
   - `AGENTS.md`
   - `.agents/rules/safety.md`
   - `Terukirdo_Protocol_v6.0.md`
   - `.agents/skills/terukirdo-roles/SKILL.md`
   - `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`
   - `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`
   - `.agents/skills/agent-legion/SKILL.md`
   - `.agents/skills/ultimate-make/SKILL.md`
   - `.agents/skills/multi-agent-conference/SKILL.md`
   - `docs/harness/slash-skills/codex/SKILL.md`
   - `docs/harness/slash-skills/hermes/SKILL.md`
   - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
   - `MEMORY.md`
   - `docs/Terukirdo_Trajectory.txt`
   - `docs/handoff/current-state.md`
3. **Non-Kernel Documentation & Dedicated Regression Suite Scope (`CARD-V163-HERMES` — `8` Files, `0` Overlap with `CARD-V163-KERNEL` or `hermes_worker.py` Protected Surfaces)**:
   - `docs/harness/multi-engine-dispatch.md`
   - `docs/harness/README.md`
   - `docs/harness/event-map.md`
   - `agents/README.md`
   - `reference/ai-performance-cards.md`
   - `reference/cross-ai-collaboration-guide.md`
   - `README.md`
   - `tests/harness/test_cli_v163_alignment.py`

### 4.2 Out-of-Scope & Strictly Protected `0-Diff` Files (`HEAD ad91159bfc2bd4b1cdab53b46d43dac7ae3a2f6c`)

- **Untouched Production Scripts & Hooks (`0-diff`)**: `scripts/harness/sync_harness.py`, `scripts/harness/codex_worker.py`, `scripts/harness/hermes_worker.py`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `.agents/hooks/common.py`, `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, `.agents/schemas/hermes_worker_envelope.schema.json`, `.agents/schemas/hermes_review_verdict.schema.json`.
- **Untouched Rules & Personas (`0-diff`)**: `.agents/rules/documentation.md`, `.agents/rules/evidence.md`, `.agents/rules/planning.md`, and all `9` `.agents/skills/terukirdo-roles/personas/*.md`.
- **Untouched Baseline Test Suites (`0-diff`)**: All `27` existing `tests/harness/test_*.py` files (`173` baseline tests) and pre-existing unstaged `.terkirdo_pre_cache.md`.
- **Excluded Functional Scope**: Adding a 21st directory under `.agents/skills/` (must remain exact `20` directories), introducing external third-party Python dependencies (`100%` Python stdlib only), or weakening the 4-tier canonical subagent `Model` lock.

---

## 5. Data & Deterministic State Machine

### 5.1 Canonical Data Contracts

1. **`v1.6.2`–`v1.6.3` Catalog & Subagent Picker Constants (`scripts/harness/validate_harness.py`)**:
   - `AGY_CLI_V162_HELIUM_MODELS == AGY_CLI_V163_HELIUM_MODELS == AGY_CLI_V161_HELIUM_MODELS` (`4` slugs: `gemini-helium-{low,medium,high,xhigh}`).
   - `AGY_CLI_V162_RETIRED_STANDALONE_SLUGS == AGY_CLI_V163_RETIRED_STANDALONE_SLUGS == AGY_CLI_V161_RETIRED_STANDALONE_SLUGS` (`8` retired slugs).
   - `AGY_CLI_V162_GEMINI_MODELS == AGY_CLI_V163_GEMINI_MODELS == AGY_CLI_V161_GEMINI_MODELS` (`17` live Gemini slugs).
   - `AGY_CLI_V162_EXTERNAL_MODELS == AGY_CLI_V163_EXTERNAL_MODELS == AGY_CLI_V161_EXTERNAL_MODELS` (`6` live Claude 5.5 slugs).
   - `AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` (`23` live slugs).
   - `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS`: `frozenset` of exact `17` strings:
     - `"Gemini Neon (Low)"`, `"Gemini Neon (Medium)"`, `"Gemini Neon (High)"`, `"Gemini Neon (XHigh)"`
     - `"Gemini Carbon (Low)"`, `"Gemini Carbon (Medium)"`, `"Gemini Carbon (High)"`
     - `"Gemini Helium (Low)"`, `"Gemini Helium (Medium)"`, `"Gemini Helium (High)"`, `"Gemini Helium (XHigh)"`
     - `"Gemini Hydrogen (Low)"`, `"Gemini Hydrogen (Medium)"`, `"Gemini Hydrogen (High)"`, `"Gemini Hydrogen (XHigh)"`
     - `"Orchestrator (Carbon)"`, `"Orchestrator (Neon)"`
   - `VALID_MODELS` remains `{"inherit", "pro", "flash", "flash_lite"}` (`disjoint` from `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS`).

2. **`AGY_TWO_ARG_FLAGS` & Subcommand Decision Table (`.agents/hooks/pre_tool_use_policy.py`)**:
   - `AGY_TWO_ARG_FLAGS` (`23` value-taking flags, `"-c"` excluded):
     `frozenset({"--add-dir", "--agent", "--approval-mode", "--conversation", "--effort", "--hub-port", "--input-format", "--json-schema", "--log-file", "--mode", "--model", "-m", "--output-format", "--print", "-p", "--print-timeout", "--project", "--prompt", "--prompt-interactive", "-i", "--resume", "-r", "--settings"})`.
   - Write-role `force_ask` subcommands (when `-h`/`--help` absent):
     - `conversations clean`
     - `server` with `sub_act not in {"status", "help"}` (preserving existing `sub == "server"` behavior where `has_help or sub_act in {"status", "help"}` returns `allow` and all other actions including bare `agy server` return `force_ask`)
     - `remote-control` with action not in `{"status", "help"}`
     - `plugin` / `plugins` with `sub_act in {"install", "uninstall", "enable", "disable", "import"}`
     - `mcp` with `sub_act in {"add", "remove", "enable", "disable"}`
     - `mic-serve`, `install`, `update`, `logout`
   - Read-only `allow` subcommands (strictly with `AGY_RO_ALLOWED_FLAGS` / `--output-format <fmt>`):
     - `version`, `models`, `usage`, `changelog`, `agent`, `agents` (`len(pos) == 1`)
     - `help` (`len(pos) <= 2`)
     - `conversations list` (`len(pos) == 2`) or `conversations --help`
     - `plugin validate [target]` / `plugins validate [target]` (`len(pos) in {2, 3}`) or `plugin(s) --help`
     - `login --status` or `login --help`
     - `acp --help`
     - `server status` / `remote-control status` (`len(pos) == 2`) or `server/remote-control --help`

3. **`parse_jsonc_bytes` & Optional Workspace Security Files (`scripts/harness/validate_harness.py`)**:
   - Monitored optional MCP configs (`4` paths): `mcp_config.json`, `mcp.json`, `.agents/mcp_config.json`, `.agents/mcp.json` -> reparse containment + regular non-reparse file + valid JSONC decoding to `dict` + optional `mcpServers` must be `dict`.
   - Monitored optional Plugin manifests (`3` paths): `plugin.json`, `.antigravity-plugin/plugin.json`, `.gemini-plugin/plugin.json` -> reparse containment + regular non-reparse file + valid JSONC decoding to `dict`.
   - Monitored optional Lock files (`2` paths, unchanged): `cli-server.lock`, `.agents/cli-server.lock` -> reparse containment + regular non-reparse file.

### 5.2 Deterministic Hybrid Execution & Verification State Machine

| State | Entry Condition / Trigger | Deterministic Action & Invariant Check | Next State | Exit / Wire Contract |
| --- | --- | --- | --- | --- |
| `S0_SPEC_LOCK` | `docs/specs/20261224_cli_v163_alignment.spec.md` authored in `CARD-V163-SPEC` | Run `validate_spec_lock.py --spec docs/specs/20261224_cli_v163_alignment.spec.md`; verify `7` sections, `0` banned words, `8` `Given`/`When`/`Then` ACs, state table, `0` BOM, `0` three-slash `file:` URIs | `S1_KERNEL_IMPL` (upon Master execution approval) | `exit_code == 0` (`SPEC-LOCK APPROVED`) |
| `S1_KERNEL_IMPL` | Master approves Phase 5 execution of locked spec | `agy-worker` (`Gemini Carbon High`, `Model="inherit"`) executes `CARD-V163-KERNEL` core edits (`pre_tool_use_policy.py`, `validate_harness.py`, `AGENTS.md`, `safety.md`, `Terukirdo_Protocol_v6.0.md`, skills, `skills_meta.json`) | `S2_HERMES_IMPL` (`0` errors) or `S1_KERNEL_IMPL` rework | `validate_harness.py --strict` `exit_code == 0`; `AGENTS.md <= 19,200` B (anchors `< 14,000` B); `173/173` baseline tests `PASS` |
| `S2_HERMES_IMPL` | `S1_KERNEL_IMPL` green; `/hermes` slash trigger active or delegated per `확정 결정: 3` | `Helium Hermes Operator` invokes `hermes_worker.py exec --preset coral --sandbox workspace-write --allowed-file ...` (serialized via `provider_coralbricks_concurrency_1.lock`) for `7` non-kernel docs + `tests/harness/test_cli_v163_alignment.py` (`8` tests) | `S3_HERMES_0TH_REVIEW` (`181/181 PASS`) or `S2_HERMES_IMPL` rework | `hermes_worker.py` envelope `"ok": true`, `exit_code == 0`, `0` protected-surface violations; `181/181` unit tests `PASS` across `28` suites |
| `S3_HERMES_0TH_REVIEW` | Combined kernel + non-kernel uncommitted diff passes `181/181` unit tests | Run `hermes_worker.py review --preset coral --uncommitted` (`deepseek-v4.1-flash-abliterated-value`, `--reasoning max`, `Concurrency = 1` FIFO lock); resolve any proven 4-element `P1`/`P2` finding | `S4_LEDGER_SYNC` (`PASS` / `0` open `P1`/`P2`) or targeted card rework | Schema-valid `hermes_review_verdict.schema.json` JSON with `0` open `P1`/`P2` findings |
| `S4_LEDGER_SYNC` | `S3_HERMES_0TH_REVIEW` clean | `CARD-V163-KERNEL` (`agy-worker`) updates `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, and `docs/handoff/current-state.md` with raw execution evidence and re-runs `validate_harness.py --strict` + full `181/181` suite | `S5_CANONICAL_GATES` | `181/181 PASS`; `0-diff` vs `HEAD` across all `27` baseline tests & protected scripts/hooks/personas |
| `S5_CANONICAL_GATES` | All `26` authorized files finalized & verified | Sequential read-only gates: `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash` running raw `git status`/`git diff`/`git diff --check`) | `COMPLETED_READY_FOR_COMMIT` (`APPROVED FOR COMMIT ONLY`) or rework (max `3` rounds) | `0` open `P1`/`P2` findings; `git diff --check` `exit_code == 0`; `.agents/hooks/__pycache__` absent; `.terkirdo_pre_cache.md` unstaged |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-01 (`v1.6.2`–`v1.6.3` 23-Slug Catalog Constants, `17` Picker Display Models & `1-A` Canonical 4-Tier Subagent `Model` Lock)**:
   - **Given** `scripts/harness/validate_harness.py`, `.agents/hooks/pre_tool_use_policy.py`, and live `agy 1.6.3`,
   - **When** `AGY_CLI_V162_CATALOG_MODELS`, `AGY_CLI_V163_CATALOG_MODELS`, `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS`, `agy models`, and `check_subagent_invocation` are evaluated across all `9` canonical `[TERUKIRDO_ROLE: <role>]` roles,
   - **Then** `AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` (`23` live slugs, disjoint from the `8` retired slugs), `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` contains the exact `17` personal-account Gemini display names, live `agy models` (when `ver_tuple >= (1, 6, 0)`) matches the `23`-slug catalog, and passing any display name from `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` as `Model` on a `[TERUKIRDO_ROLE: <role>]` subagent call returns explicit `{"decision": "deny"}` while canonical `inherit`/`pro`/`flash` assignments return `{"decision": "allow"}`.

2. **AC-02 (`PreToolUse` `agy` `-c` Boolean Desync Closure & Genuine Two-Argument Flag Consumption)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py` evaluating `run_command` invocations of `agy` in write roles (`agy-worker`, `legion-worker`) and default main-agent context,
   - **When** commands prepend boolean `-c` (`agy -c server start`, `agy -c remote-control start`, `agy -c install`, `agy -c update`, `agy -c logout`, `agy -c mic-serve`, `agy -c conversations clean`, `agy -c plugin install foo`, `agy -c mcp add bar`) versus two-argument flags whose value happens to match a subcommand token (`agy --project server -p "status"`, `agy -r install -p "resume"`, `agy -rserver -p "resume"`, `agy --agent update -p "hello"`, `agy --log-file logout.log models`, `agy --print-timeout 30s -p "ping"`, `agy --input-format stream-json --output-format stream-json -p "ping"`, `agy --json-schema "{}" -p "ping"`),
   - **Then** every `-c <mutating-subcommand>` invocation returns `{"decision": "force_ask"}` (zero subcommand swallowing), while every benign two-argument flag invocation consumes its value token without false-positive `force_ask` and returns `{"decision": "allow"}`.

3. **AC-03 (`PreToolUse` Write-Role `plugin(s)`/`mcp` Mutation `force_ask`, Read-Only `plugins validate`/`agent(s)` Allowlist & `0` Direct `respond_json` Invariant)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py` running across write roles and `READ_ONLY_ROLES` (`first-reviewer`, `tech-expert`, `universal-final-controller`, etc.),
   - **When** write roles invoke `agy plugin (install|uninstall|enable|disable|import) ...`, `agy plugins (install|uninstall|enable|disable|import) ...`, or `agy mcp (add|remove|enable|disable) ...` (without `-h`/`--help`) vs `agy plugin(s) validate`, `agy plugin(s) list`, `agy mcp list`, or `--help`, and `READ_ONLY_ROLES` invoke `agy plugins validate`, `agy plugins validate . --strict --json`, `agy agents`, `agy agent`, `agy agents --json` vs `agy plugins install x`, `agy plugin list`, `agy mcp list`, `agy mcp add x`, or `agy agents --hub`,
   - **Then** write-role plugin/MCP mutations return `{"decision": "force_ask"}` while `validate`/`list`/`--help` return `{"decision": "allow"}`; `READ_ONLY_ROLES` receive `{"decision": "allow"}` on `agy plugin(s) validate` and `agy agent(s)` (with allowlisted flags only) and `{"decision": "deny"}` on all plugin/MCP mutations, `plugin(s) list`, `mcp list`, and non-allowlisted flags; and AST inspection of `.agents/hooks/pre_tool_use_policy.py` confirms `0` direct `respond_json` calls (`100%` `respond_pre_tool_decision`).

4. **AC-04 (`validate_harness.py` Deterministic 100% Stdlib `parse_jsonc_bytes` Parser)**:
   - **Given** `parse_jsonc_bytes(raw_bytes, label)` in `scripts/harness/validate_harness.py`,
   - **When** evaluated on (a) UTF-8 BOM-prefixed JSONC containing `//` line comments, `/* ... */` multi-line comments, trailing commas before `}` and `]`, and URL/comment-like tokens inside double-quoted strings (`"https://example.com/api/*v1*/?a=1//2"`, `"escaped\\\"quote//still-string"`), versus (b) malformed inputs (unclosed `/*` block comment, trailing comma `[1, , 2]`, invalid UTF-8 bytes, embedded `\x00` NUL byte, or truncated JSON `{`),
   - **Then** case (a) returns the exact expected Python `dict`/`list` preserving all string literal contents intact, while every malformed input in case (b) raises `ValueError` containing `label`.

5. **AC-05 (`validate_optional_workspace_security_files` JSONC Validation & Reparse-Point Containment for `mcp_config.json`/`mcp.json` and `plugin.json` Manifests)**:
   - **Given** synthetic temporary workspaces evaluated by `validate_optional_workspace_security_files(base_dir)` and `validate_harness(strict=True, base_dir=...)`,
   - **When** optional `mcp_config.json`, `mcp.json`, `.agents/mcp_config.json`, `.agents/mcp.json`, `plugin.json`, `.antigravity-plugin/plugin.json`, or `.gemini-plugin/plugin.json` files contain (a) valid UTF-8 BOM + JSONC comments + trailing commas with a top-level JSON object (and `mcpServers` as an object when present), versus (b) malformed JSONC, a non-object top-level JSON array `[]`, a non-dict `"mcpServers": []`, or a symlink / Windows NTFS junction (`mklink /J`) escaping outside `base_dir`,
   - **Then** case (a) validates cleanly with `errors == []`, whereas every violation in case (b) returns a non-empty list of deterministic validation error strings.

6. **AC-06 (Lossless SSOT Compaction, Byte/Token Ceilings & `66 + 21` Pinned Token Preservation)**:
   - **Given** the updated `AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.0.md`, `.agents/skills/terukirdo-roles/SKILL.md`, `.agents/skills/{agent-legion,ultimate-make,multi-agent-conference}/SKILL.md`, `docs/harness/slash-skills/{codex,hermes}/SKILL.md`, `.agents/skills/terukirdo-roles/sub-skills/{codex-worker,hermes-worker}.md`, and `.agents/skills/self-evolution/scripts/index/skills_meta.json`,
   - **When** byte lengths, anchor offsets, pinned token tables, frontmatter budgets, and `validate_harness.py --strict` / `agy plugin validate --strict --json` are checked,
   - **Then** `AGENTS.md` is `<= 19,200` UTF-8 bytes with `## Final Control` and `APPROVED FOR COMMIT ONLY` offsets `< 14,000` B, zero BOM, zero `<!--`, zero three-slash `file:` URIs, all `66` tokens in `AGENTS_MD_66_PINNED_TOKENS` present, plus `v1.6.3` and `AGY_CLI_V163_CATALOG_MODELS`; `.agents/rules/safety.md` is `<= 21,500` B with all `21` tokens in `SAFETY_MD_21_PINNED_TOKENS` plus `v1.6.3`; `.agents/skills/terukirdo-roles/SKILL.md` satisfies `len(body.lstrip().encode("utf-8")) < 24,000`; `docs/harness/slash-skills/hermes/SKILL.md` frontmatter is `<= 450` B; and both `validate_harness.py --strict` and `agy plugin validate --strict --json` exit with `0`.

7. **AC-07 (Hybrid `CARD-V163-KERNEL` + `CARD-V163-HERMES` Disjoint Partition & 0th-Pass CoralBricks 4-Element Diff Review)**:
   - **Given** the `17`-file `CARD-V163-KERNEL` scope and `8`-file `CARD-V163-HERMES` scope defined in Section 4.1,
   - **When** partition disjointness against `scripts/harness/hermes_worker.py` `PERMANENT_PROTECTED_FILES` / `PERMANENT_PROTECTED_DIRS` is checked and `python -B -X utf8 scripts/harness/hermes_worker.py review --preset coral --uncommitted` runs against the combined uncommitted diff,
   - **Then** the intersection between `CARD-V163-KERNEL` and `CARD-V163-HERMES` is empty (`0` shared files), `0` files in `CARD-V163-HERMES` overlap `PERMANENT_PROTECTED_FILES` or `PERMANENT_PROTECTED_DIRS`, and the 0th-pass CoralBricks review (`deepseek-v4.1-flash-abliterated-value`, `--reasoning max`, serialized via `provider_coralbricks_concurrency_1.lock`) completes with `0` open proven 4-element `P1`/`P2` defects prior to canonical `pro`/`flash` review gates.

8. **AC-08 (Full `181/181` Suite Green Across `28` Suites, `0-Diff` Baseline Integrity & Repository Hygiene)**:
   - **Given** completion of `CARD-V163-KERNEL` and `CARD-V163-HERMES`,
   - **When** `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`, `git diff --name-only HEAD`, and `git diff --check` execute on live `agy 1.6.3`,
   - **Then** all `181` unit tests across `28` test files (`173` baseline + `8` new tests in `tests/harness/test_cli_v163_alignment.py`) pass with `exit_code == 0`, `README.md` displays `Harness_Tests-181_Passed`, all `27` baseline test files, `sync_harness.py`, `codex_worker.py`, `hermes_worker.py`, `hermes_disasm.py`, `hermes_guest.py`, `common.py`, `post_tool_use_review.py`, `stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, and all `9` `personas/*.md` have **`0-diff` vs `HEAD` (`ad91159bfc2bd4b1cdab53b46d43dac7ae3a2f6c`)**, `.terkirdo_pre_cache.md` remains unstaged, `.agents/hooks/__pycache__` does not exist, `100%` of core scripts import Python stdlib/internal harness modules only, and `git diff --check` exits `0`.

---

## 7. Execution Cards

### Card 1: `CARD-V163-KERNEL` — Protected Kernel Hook & Validator Hardening (`v1.6.2`–`v1.6.3`), Lossless SSOT Compaction, Skill/Index Sync & Final Ledger Recording

- **Target Skill**: `implement-feature` (`.agents/skills/implement-feature/SKILL.md`)
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")` on `Gemini Carbon (High)`
- **Allowed Files (`17` Files)**:
  - `.agents/hooks/pre_tool_use_policy.py`
  - `scripts/harness/validate_harness.py`
  - `AGENTS.md`
  - `.agents/rules/safety.md`
  - `Terukirdo_Protocol_v6.0.md`
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`
  - `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `docs/harness/slash-skills/codex/SKILL.md`
  - `docs/harness/slash-skills/hermes/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
- **Forbidden Files**:
  - All `8` `CARD-V163-HERMES` files (`docs/harness/{multi-engine-dispatch,README,event-map}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `README.md`, `tests/harness/test_cli_v163_alignment.py`)
  - `scripts/harness/{sync_harness,codex_worker,hermes_worker}.py`, `scripts/{hermes_disasm,hermes_guest}.py`
  - `.agents/hooks/{common,post_tool_use_review,stop_quality_gate}.py`, `.agents/{hooks,skills}.json`, `.agents/schemas/*`
  - `.agents/rules/{documentation,evidence,planning}.md`, all `9` `.agents/skills/terukirdo-roles/personas/*.md`
  - All `27` existing test files in `tests/harness/test_*.py` and unstaged `.terkirdo_pre_cache.md`

#### Operational Why Contract (`L3 — Operational`)

```yaml
why: >-
  Close the PreToolUse agy -c (--continue) subcommand-swallowing bypass, gate mutating
  agy plugin(s) and agy mcp commands with force_ask, align validate_harness.py with
  Antigravity CLI v1.6.2-v1.6.3 23-slug/17-picker constants plus JSONC + UTF-8 BOM
  and reparse-point confinement for mcp_config.json and plugin.json, and losslessly
  compact SSOT documentation within strict byte and token ceilings.
operational_definition: >-
  pre_tool_use_policy.py treats -c as boolean, consumes all 23 genuine two-argument
  agy flags (including -r/--resume, --project, --agent, --input-format, --json-schema,
  --log-file, --print-timeout), returns force_ask on write-role plugin(s)/mcp mutations,
  allows read-only agy plugins validate and agy agent(s), and preserves 0 direct
  respond_json calls; validate_harness.py exports AGY_CLI_V162_* / AGY_CLI_V163_* /
  AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS and validates optional MCP/plugin JSONC
  files with full symlink/NTFS-junction containment; AGENTS.md (<= 19,200 B, anchors
  < 14,000 B) and safety.md (<= 21,500 B) retain 100% of pinned tokens.
primary_failure_cost: >-
  Silent bypass of PreToolUse force_ask via agy -c <daemon/host-subcommand>, unreviewed
  host plugin/MCP mutations, false static-validation failures or missed symlink/junction
  escapes on JSONC mcp_config.json / plugin.json files, or SSOT byte-budget regressions
  breaking existing harness contract tests.
unacceptable_failures:
  - Leaving -c inside AGY_TWO_ARG_FLAGS or short-attached value skipping so agy -c server start bypasses force_ask.
  - Breaking the 4-tier canonical subagent Model lock (VALID_MODELS / CANONICAL_ROLE_MODELS) or introducing any direct respond_json call in pre_tool_use_policy.py.
  - Corrupting URL strings ("https://...") during JSONC comment stripping or failing to reject escaping symlinks/NTFS junctions on optional mcp_config.json / plugin.json files.
  - Dropping any of the 66 AGENTS.md pinned tokens or 21 safety.md pinned tokens, exceeding AGENTS.md <= 19,200 B / < 14,000 B anchor offsets, or exceeding terukirdo-roles/SKILL.md body_lstrip < 24,000 B.
  - Modifying any of the 27 existing baseline test files or protected 0-diff scripts/hooks/personas.
runtime_scenarios:
  - Write-role subagent executing agy -c server start, agy plugin install <pkg>, agy mcp add <srv>, or agy --project server -p "hello".
  - Read-only reviewer executing agy plugins validate . --strict --json or agy agents --json versus agy plugins install <pkg> or agy agents --hub.
  - Canonical subagent invocation attempting Model="Gemini Neon (High)" with [TERUKIRDO_ROLE: agy-worker] versus Model="inherit".
  - Static validation of a workspace containing UTF-8 BOM + JSONC comments + trailing commas in mcp_config.json and .antigravity-plugin/plugin.json, or an NTFS junction plugin.json escaping outside workspace root.
recovery_expectations:
  - Malformed JSONC or escaping reparse points in optional MCP/plugin manifests surface deterministic file-labeled validation errors without unhandled tracebacks.
  - Any PreToolUse exception continues to trap fail-closed via BaseException -> exit 0 {"decision": "deny"} with sys.dont_write_bytecode = True.
observability_requirements:
  - PreToolUse emits 7-bit ASCII single-line JSON with explicit "decision" in {"allow", "deny", "ask", "force_ask"} and descriptive human-readable reason strings; validate_harness.py --strict exits 0 on valid workspaces and exits 1 listing exact offending relative file labels on violations.
```

#### Verification Commands

- `python -B -X utf8 scripts/harness/validate_harness.py --strict`
- `python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`
- `agy plugin validate --strict --json`
- `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`
- `git diff --check`

---

### Card 2: `CARD-V163-HERMES` — CoralBricks (`/hermes --preset coral`) Non-Kernel Dispatch/Reference Documentation, `test_cli_v163_alignment.py` (`+8` Tests -> `181` Total) & 0th-Pass Heterologous 4-Element Diff Review

- **Target Skill**: `verify-change` (`.agents/skills/verify-change/SKILL.md`) via Slash-Authorized `Helium Hermes Operator` (`docs/harness/slash-skills/hermes/SKILL.md` · `scripts/harness/hermes_worker.py --preset coral`)
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `Helium Hermes Operator` (`invoke_subagent(TypeName="self", Model="inherit", Role="Helium Hermes Operator", ...)` driving `python -B -X utf8 scripts/harness/hermes_worker.py exec|review --preset coral` on `deepseek-v4.1-flash-abliterated-value`, `--reasoning max`, `provider_coralbricks_concurrency_1.lock` `Concurrency = 1` FIFO serialization) -> followed by canonical `first-reviewer` (`Model="pro"`) -> `tech-expert` (`Model="pro"`) -> `universal-final-controller` (`Model="flash"`) -> `final-approach-control` (`Model="flash"`)
- **Allowed Files (`8` Files — `100%` Outside `hermes_worker.py` `PERMANENT_PROTECTED_FILES` & `PERMANENT_PROTECTED_DIRS`)**:
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
  - `docs/harness/event-map.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
  - `README.md`
  - `tests/harness/test_cli_v163_alignment.py`
- **Forbidden Files**:
  - Every file in `PERMANENT_PROTECTED_FILES` (`AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.0.md`, `MEMORY.md`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `.gitmodules`) and `PERMANENT_PROTECTED_DIRS` (`.agents/**`, `scripts/harness/**`)
  - All `17` `CARD-V163-KERNEL` files and `docs/specs/20261224_cli_v163_alignment.spec.md`
  - All `27` existing test files in `tests/harness/test_*.py` and unstaged `.terkirdo_pre_cache.md`

#### Operational Why Contract (`L3 — Operational`)

```yaml
why: >-
  Synchronize all non-kernel multi-engine dispatch, event-map, agent-retirement,
  AI performance reference, and README documentation with Antigravity CLI v1.6.2-v1.6.3
  primitives (including the 1-A subagent picker boundary), add an exhaustive 8-test
  regression suite (test_cli_v163_alignment.py -> 181 total tests across 28 suites),
  and perform a heterologous 0th-pass DeepSeek V4.1 Flash (--reasoning max) 4-element
  diff review before canonical Gemini Hydrogen Tiered XHigh/High verification.
operational_definition: >-
  hermes_worker.py exec --preset coral --sandbox workspace-write --allowed-file ...
  updates only the 8 authorized non-kernel files under pre/post SHA-256 snapshot
  enforcement and provider_coralbricks_concurrency_1.lock FIFO serialization;
  tests/harness/test_cli_v163_alignment.py verifies AC-01..AC-08 end-to-end bringing
  discovered unit tests to 181/181 (Harness_Tests-181_Passed); and hermes_worker.py
  review --preset coral --uncommitted audits the combined uncommitted diff under
  hermes_review_verdict.schema.json with 0 open P1/P2 findings.
primary_failure_cost: >-
  Out-of-scope write aborts (exit_code=4) if protected kernel paths are touched by
  Hermes, documentation/badge drift between README.md and discovered unittest count,
  untested edge cases in JSONC parsing or PreToolUse agy flag parsing, or parallel
  CoralBricks invocations violating Concurrency = 1.
unacceptable_failures:
  - Passing any path under .agents/, scripts/harness/, or PERMANENT_PROTECTED_FILES to hermes_worker.py --allowed-file, or mutating any of the 27 baseline test files.
  - Overlapping concurrent CoralBricks API calls bypassing provider_coralbricks_concurrency_1.lock.
  - Introducing UTF-8 BOMs, three-slash file: URIs, broken relative Markdown links, or non-stdlib imports in tests/harness/test_cli_v163_alignment.py or documentation files.
  - Advancing to canonical final control while README.md badge count mismatches discovered unittest count (181) or while an open 4-element P1/P2 defect remains unresolved.
runtime_scenarios:
  - Sequential CoralBricks workspace-write execution updating non-kernel docs and authoring tests/harness/test_cli_v163_alignment.py under --preset coral.
  - Full 28-suite unittest discovery run (181 tests) on live agy 1.6.3 Windows PowerShell / Python 3.14 environment.
  - Heterologous 0th-pass uncommitted diff audit via hermes_worker.py review --preset coral --uncommitted returning schema-validated verdict JSON.
recovery_expectations:
  - If hermes_worker.py encounters a transient provider lock contention (409 provider-concurrency-locked) or turn budget timeout, the operator retries sequentially after lock release and re-verifies pre/post git status and test results.
  - Any proven 4-element P1/P2 defect surfaced by the 0th-pass CoralBricks review is routed back to the owning card (CARD-V163-KERNEL or CARD-V163-HERMES) and re-verified across all 181 tests before canonical First Reviewer dispatch.
observability_requirements:
  - Every hermes_worker.py invocation emits a single-line 7-bit ASCII JSON stdout envelope recording preset="coral", provider="coralbricks", model="deepseek-v4.1-flash-abliterated-value", duration_ms, and touched_files / verdict; unittest runner outputs raw "Ran 181 tests" with "OK" (exit_code == 0).
```

#### Verification Commands

- `python -B -X utf8 scripts/harness/hermes_worker.py preflight --preset coral`
- `python -B -X utf8 -m unittest tests.harness.test_cli_v163_alignment -v`
- `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`
- `python -B -X utf8 scripts/harness/validate_harness.py --strict`
- `python -B -X utf8 scripts/harness/hermes_worker.py review --preset coral --uncommitted`
- `git diff --check`
