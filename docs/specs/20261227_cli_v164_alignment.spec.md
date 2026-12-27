# SPEC-20261227-CLI-V164-ALIGNMENT: Antigravity CLI v1.6.4 Subagent Nesting Hierarchy, `--settings` Gate, Plugin Auth/Theme & MCP HTTP Security Validator Alignment

- **SPEC ID**: `SPEC-20261227-CLI-V164-ALIGNMENT`
- **Lifecycle Status**: `LOCKED`
- **Baseline**: `Terukirdo Protocol v6.0 + Antigravity CLI v1.6.3 23-Slug Gemini Helium Baseline + Hermes Telemetry Tuning (HEAD 74a62d40a6f1858cd15c30433ce57a2d0cd6aaf6 on branch 20261215a · Live agy 1.6.4 · 188/188 Passing Harness Tests Across 29 Suites)`
- **Date**: `2026-12-27`
- **Target Branch**: `20261215a`
- **Risk Classification**: `Tier 2` (1-Stage alignment across `.agents/hooks/pre_tool_use_policy.py`, `scripts/harness/validate_harness.py`, SSOT/skill/dispatch/reference documentation, authorized milestone-HEAD scope guard in `tests/harness/test_hermes_telemetry_tuning.py`, dedicated regression suite `tests/harness/test_cli_v164_alignment.py`, and operational ledgers; strict `0-diff` vs `HEAD 74a62d40a6f1858cd15c30433ce57a2d0cd6aaf6` across all `28` untouched baseline test suites including `test_cli_v163_alignment.py`, `sync_harness.py`, `codex_worker.py`, `hermes_worker.py`, `hermes_disasm.py`, `hermes_guest.py`, `common.py`, `post_tool_use_review.py`, `stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, `.agents/schemas/*`, `.agents/rules/{documentation,evidence,planning}.md`, and all `9` `personas/*.md`)
- **Master Decision Binding**:
  - `확정 결정: 1-A` — Preserve the 4-tier canonical subagent `Model` lock (`VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` and `CANONICAL_ROLE_MODELS` / `EXPECTED_AGENT_MODELS`) while exporting `AGY_CLI_V164_*` (`23` live slugs, `8` retired standalone slugs, `17` Gemini picker display models, and `AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH = 5`) in `scripts/harness/validate_harness.py`.
  - `확정 결정: 2` — Harden `.agents/hooks/pre_tool_use_policy.py` for Antigravity CLI `v1.6.4` by gating `agy --settings` in `AGY_FORCE_ASK_FLAGS` (preserving `len(AGY_TWO_ARG_FLAGS) == 23` and `0` direct `respond_json` calls) and enforcing deterministic subagent nesting & role-hierarchy constraints (`MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, `ORCHESTRATOR_ROLES`, `LEAF_CANONICAL_ROLES`) bound strictly to the local transcript (`_resolve_active_role`, never `rootConversationId`).
  - `확정 결정: 3` — Harden `scripts/harness/validate_harness.py` using `100%` Python stdlib to close NTFS junction escapes in workspace rule includes (`_has_existing_or_symlink_chain` + `_check_workspace_containment_no_escape`), confine `.antigravity-plugin` and `.gemini-plugin` directories before reading any manifest/config, validate strict RFC 8259 plugin `auth.json` (`validate_plugin_auth_json_bytes`), enforce URL/header security on MCP HTTP servers (`validate_mcp_server_http_security` without echoing raw URLs or netlocs), and validate optional plugin `themes/*.json` directories (`MAX_PLUGIN_THEME_BYTES = 1048576`, unique non-empty theme IDs).

---

## 1. Problem Definition

Local Antigravity CLI upgraded from `v1.6.3` to **`v1.6.4`**, introducing local subagent nesting caps (`max depth = 5`), `--settings` override surfaces, stricter plugin manifest/auth/theme structures (`.antigravity-plugin/`, `.gemini-plugin/`, strict RFC 8259 `auth.json`, `themes/*.json`), and hardened MCP HTTP transport validation. Auditing the `HEAD 74a62d40a6f1858cd15c30433ce57a2d0cd6aaf6` harness against `agy 1.6.4` exposed five concrete gaps:

1. **Gap 1 (Unbounded Subagent Nesting & Cross-Tier Role Escalation in `.agents/hooks/pre_tool_use_policy.py`)**:
   - `check_subagent_invocation` enforces slash-only gates, `BUILTIN_SUBAGENT_TYPES`, role headers, and `CANONICAL_ROLE_MODELS`, but does not check the calling subagent's active local role (`_resolve_active_role(payload)`). A leaf role (`agy-worker`, `first-reviewer`, `tech-expert`, `terukirdo-plan`, `legion-worker`, `universal-final-controller`, `final-approach-control`) could recursively spawn canonical/operator/`self`/`browser`/`image-generator` subagents, `ralph-orchestrator` could recursively spawn `ralph-orchestrator`/`legion-commander` or untagged `self`/operators, and `legion-commander` could recursively spawn `legion-commander` or untagged `self`/operators, risking unbounded nesting past CLI `v1.6.4`'s `5`-level cap and violating the Terukirdo role hierarchy.

2. **Gap 2 (Ungated `agy --settings` Override Flag in Write Roles)**:
   - `AGY_TWO_ARG_FLAGS` (`23` flags) includes `"--settings"`, so `_check_write_role_agy_args` consumes its path value without triggering `force_ask`, allowing write-role subagents to point `agy` at an arbitrary settings overlay without explicit Master confirmation.

3. **Gap 3 (Workspace Rule Include NTFS Junction Detection & Confined Plugin Directory Pre-Checks in `scripts/harness/validate_harness.py`)**:
   - `_has_existing_or_symlink_chain` checks only `cur.is_symlink()` and misses Windows NTFS directory junctions (`os.path.isjunction`), and `_validate_workspace_rule_includes` checks `resolved_target.relative_to(resolved_base)` without running `_check_workspace_containment_no_escape` first.
   - `validate_optional_workspace_security_files` inspects `.antigravity-plugin/plugin.json` and `.gemini-plugin/plugin.json` directly without first verifying `.antigravity-plugin` and `.gemini-plugin` directory integrity and tracking rejected plugin directories to block reads of nested `mcp_config.json`, `plugin.json`, and `auth.json` files.

4. **Gap 4 (Missing Strict RFC 8259 Plugin `auth.json`, MCP HTTP URL/Header Security, and Plugin `themes/*.json` Validation)**:
   - `scripts/harness/validate_harness.py` exports constants only through `AGY_CLI_V163_*` and lacks `AGY_CLI_V164_*` (`23` slugs, `17` picker display models, `AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH = 5`), strict RFC 8259 `validate_plugin_auth_json_bytes` (rejecting BOM, NUL, JSONC comments/trailing commas, unknown keys, invalid provider `type` or `domains`), `validate_mcp_server_http_security` (rejecting non-`http`/`https`/`unix` schemes, embedded userinfo credentials without secret echo, empty trailing ports, out-of-range ports, non-ASCII hostnames, CRLF/NUL header injection, >`8192`-byte headers, and HTTP framing headers), plugin `.antigravity-plugin/mcp_config.json` & `.gemini-plugin/mcp_config.json` coverage, and plugin `themes/*.json` validation (`<= 1 MiB`, strict JSON, no BOM/NUL, reparse containment, unique non-empty theme IDs).

5. **Gap 5 (SSOT, Skills, Dispatch Documentation, Milestone-HEAD Scope Guard & Regression Coverage Drift)**:
   - SSOT (`AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.0.md`), skill manuals, `skills_meta.json`, dispatch/reference docs, `README.md`, operational ledgers (`MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`), the milestone-HEAD guard in `tests/harness/test_hermes_telemetry_tuning.py`, and a dedicated `tests/harness/test_cli_v164_alignment.py` (`+8` tests -> `196` total tests across `30` suites) must be aligned with CLI `v1.6.4` while preserving all `66 + 21` pinned tokens and strict byte ceilings.

---

## 2. Research & Global Benchmark

1. **Antigravity CLI `v1.6.4` Security & Runtime Delta**:
   - **Live Model Catalog Parity (`agy 1.6.4`)**: The `23`-slug live catalog (`17` Gemini + `6` Claude 5.5), `8` retired standalone slugs, and `17` personal-account Gemini subagent picker display strings maintain `100%` set equality with `v1.6.2`–`v1.6.3` (`AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS`).
   - **Local Subagent Nesting Cap (`max depth = 5`)**: CLI `v1.6.4` enforces a `5`-level local subagent nesting limit. Enforcing a strict acyclic role DAG in `PreToolUse` (`root [0] -> legion-commander [1] -> ralph-orchestrator [2] -> leaf canonical role [3] -> pure research helper [4]`) guarantees nesting depth never exceeds `4 <= 5` and prevents horizontal/upward role escalation.
   - **Settings Override Surface (`--settings`)**: Passing `--settings <path>` or `--settings=<path>` overrides runtime settings, policies, or tool configuration and must require `force_ask` in write roles and `deny` in `READ_ONLY_ROLES`, mirroring `--hub-port` (present in both `AGY_FORCE_ASK_FLAGS` and `AGY_TWO_ARG_FLAGS`).

2. **Protocol & Security Standards Benchmarks**:
   - **RFC 8259 Strict JSON for Auth & Theme Files**: Unlike JSONC `mcp_config.json` and `plugin.json`, plugin `auth.json` and `themes/*.json` must decode strictly via RFC 8259 `json.loads` with zero UTF-8 BOM (`b"\xef\xbb\xbf"`), zero embedded NUL bytes (`b"\x00"`), zero comments, and zero trailing commas.
   - **RFC 9110 / RFC 3986 HTTP Transport & Header Smuggling Defense**: MCP HTTP server URLs (`url`, `serverUrl`, `httpUrl`) restrict schemes to `http`, `https`, or `unix`, reject embedded `userinfo@` credentials without leaking raw URLs or `netloc` values into diagnostics (CWE-532), reject empty trailing port colons (`host:`, `[::1]:`), validate ports in `1..65535`, require ASCII-only hostnames (blocking IDN homograph ambiguity), validate RFC 9110 `tchar` header names (`_MCP_HTTP_HEADER_NAME_RE`), block CR/LF/NUL header injection (CWE-113), enforce an `8192`-byte single-header cap, and block `8` HTTP request-framing headers (`host`, `content-length`, `transfer-encoding`, `connection`, `keep-alive`, `upgrade`, `te`, `trailer`) against HTTP request smuggling (CWE-444).
   - **Windows NTFS Reparse-Point Confinement (`os.path.isjunction`, `0x400`)**: Directory-level pre-validation on `.antigravity-plugin`, `.gemini-plugin`, `themes`, and `.agents/themes` plus junction-aware traversal in `_has_existing_or_symlink_chain` closes symlink and NTFS junction escapes before any file read occurs.

---

## 3. Architecture & Conference Decisions

### ADR-01 (`확정 결정: 1-A`): `AGY_CLI_V164_*` Catalog Constants & 4-Tier Canonical Subagent Lock
- **Decision**: Export `AGY_CLI_V164_HELIUM_MODELS`, `AGY_CLI_V164_RETIRED_STANDALONE_SLUGS`, `AGY_CLI_V164_GEMINI_MODELS`, `AGY_CLI_V164_EXTERNAL_MODELS`, `AGY_CLI_V164_CATALOG_MODELS`, `AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS`, and `AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH = 5` in `scripts/harness/validate_harness.py` while keeping `VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` physically enforced across all `9` canonical roles.

### ADR-02 (`확정 결정: 2`): `PreToolUse` Subagent Role-Hierarchy & Nesting Guard + `agy --settings` `force_ask`
- **Decision**:
  1. Export `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, `ORCHESTRATOR_ROLES = frozenset({"legion-commander", "ralph-orchestrator"})`, and `LEAF_CANONICAL_ROLES = frozenset(CANONICAL_ROLE_MODELS) - ORCHESTRATOR_ROLES` in `.agents/hooks/pre_tool_use_policy.py`.
  2. Add `"--settings"` to `AGY_FORCE_ASK_FLAGS` while retaining `"--settings"` inside `AGY_TWO_ARG_FLAGS` (`len(AGY_TWO_ARG_FLAGS) == 23`), keeping `0` direct `respond_json` calls (`100%` `respond_pre_tool_decision`).
  3. In `check_subagent_invocation`, resolve `caller_role = _resolve_active_role(payload)` strictly from the local transcript (never `rootConversationId`):
     - If `caller_role in LEAF_CANONICAL_ROLES`: permit strictly pure read-only `TypeName="research"` helpers (`explicit_role_id is None and implied_role is None and not is_codex_operator and not is_hermes_operator`); `deny` every other subagent spawn.
     - If `caller_role == "ralph-orchestrator"`: `deny` spawning any role in `ORCHESTRATOR_ROLES` (or `is_legion_commander`), untagged `self` / operator subagents, `browser`, or `image-generator`.
     - If `caller_role == "legion-commander"`: `deny` recursively spawning `legion-commander`, untagged `self` / operator subagents, `browser`, or `image-generator`.

### ADR-03 (`확정 결정: 3` — Reparse Confinement): Junction-Aware Rule Includes & Plugin Directory Pre-Confinement
- **Decision**: Update `_has_existing_or_symlink_chain` to use `_is_symlink_or_junction(cur)` and run `_check_workspace_containment_no_escape(..., reject_any_reparse=False)` inside `_validate_workspace_rule_includes` before `relative_to` / `is_file`. In `validate_optional_workspace_security_files`, Step A validates `.antigravity-plugin` and `.gemini-plugin` directories first (`reject_any_reparse=True`, regular directory check), adding any failing directory to `rejected_plugin_dirs` so subsequent MCP, manifest, and auth steps never read inside tainted plugin directories.

### ADR-04 (`확정 결정: 3` — Strict Auth, MCP HTTP & Theme Security): 100% Stdlib Validators
- **Decision**: Add `validate_plugin_auth_json_bytes` (`VALID_PLUGIN_AUTH_PROVIDER_TYPES`, `VALID_PLUGIN_AUTH_TOP_KEYS`, `VALID_PLUGIN_AUTH_PROVIDER_KEYS`) and `validate_mcp_server_http_security` (`FORBIDDEN_MCP_HTTP_FRAMING_HEADERS`, `MAX_MCP_HTTP_HEADER_BYTES = 8192`, `_MCP_HTTP_HEADER_NAME_RE`) in `scripts/harness/validate_harness.py`, and integrate `.antigravity-plugin/mcp_config.json`, `.gemini-plugin/mcp_config.json`, plugin `auth.json` files (`.antigravity-plugin/auth.json`, `.gemini-plugin/auth.json`, `auth.json`, `.agents/auth.json`), and plugin `themes/*.json` directories (`themes` when a plugin manifest exists, plus `.agents/themes`, enforcing `MAX_PLUGIN_THEME_BYTES = 1048576` and unique non-empty theme IDs) into `validate_optional_workspace_security_files`.

### ADR-05 (SSOT Compaction, Docs Sync, Scope Guard & 196-Test Verification): Zero-Regression Rollout
- **Decision**: Synchronize all `28` authorized files in strict phased order (Phase A kernel/spec -> Phase B SSOT/skills/docs/tests -> Phase C ledgers/final control), preserving `AGENTS.md <= 19,200` B (anchors `< 14,000` B, all `66` pinned tokens), `.agents/rules/safety.md <= 21,500` B (all `21` pinned tokens), `terukirdo-roles/SKILL.md` `body_lstrip < 24,000` B, `hermes/SKILL.md` frontmatter `<= 450` B, and `0-diff` across all `28` untouched baseline test suites and protected scripts/hooks/personas.

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (`28` Total Files)

1. **Specification (`1` File)**:
   - `docs/specs/20261227_cli_v164_alignment.spec.md`
2. **Core Hook & Static Validator (`2` Files)**:
   - `.agents/hooks/pre_tool_use_policy.py`
   - `scripts/harness/validate_harness.py`
3. **SSOT, Skills & Skill Index (`12` Files)**:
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
4. **Harness, Agent & Reference Documentation (`8` Files)**:
   - `docs/harness/multi-engine-dispatch.md`
   - `docs/harness/README.md`
   - `docs/harness/event-map.md`
   - `docs/harness/skills-manual.md`
   - `agents/README.md`
   - `reference/ai-performance-cards.md`
   - `reference/cross-ai-collaboration-guide.md`
   - `README.md`
5. **Regression Tests (`2` Files)**:
   - `tests/harness/test_hermes_telemetry_tuning.py` (authorized milestone-HEAD scope guard update only)
   - `tests/harness/test_cli_v164_alignment.py` (`+8` new tests -> `196` total tests across `30` suites)
6. **Operational Memory & Trajectory Ledgers (`3` Files)**:
   - `MEMORY.md`
   - `docs/Terukirdo_Trajectory.txt`
   - `docs/handoff/current-state.md`

### 4.2 Out-of-Scope & Strictly Protected `0-Diff` Files (`HEAD 74a62d40a6f1858cd15c30433ce57a2d0cd6aaf6`)

- **Untouched Baseline Test Suites (`28` Files — `0-diff`)**: `tests/harness/test_agent_discovery.py`, `tests/harness/test_cli_v157_alignment.py`, `tests/harness/test_cli_v1512_neon_alignment.py`, `tests/harness/test_cli_v1516_v58_alignment.py`, `tests/harness/test_cli_v1520_sdk_alignment.py`, `tests/harness/test_cli_v1523_sdk_alignment.py`, `tests/harness/test_cli_v1529_sdk_alignment.py`, `tests/harness/test_cli_v1530_sdk_alignment.py`, `tests/harness/test_cli_v1532_sdk_alignment.py`, `tests/harness/test_cli_v161_helium_alignment.py`, `tests/harness/test_cli_v163_alignment.py`, `tests/harness/test_contracts.py`, `tests/harness/test_coralbricks_hermes_preset.py`, `tests/harness/test_delta_sync_custom_preservation.py`, `tests/harness/test_document_references.py`, `tests/harness/test_helium_codex_worker.py`, `tests/harness/test_helium_hermes_worker.py`, `tests/harness/test_hermes_guest_trio.py`, `tests/harness/test_hooks_config.py`, `tests/harness/test_legion_radio.py`, `tests/harness/test_partition_validator.py`, `tests/harness/test_post_tool_hook.py`, `tests/harness/test_pre_tool_hook.py`, `tests/harness/test_skill_indexer.py`, `tests/harness/test_skills_integrity.py`, `tests/harness/test_stop_hook.py`, `tests/harness/test_update_harness.py`, and `tests/harness/test_zero_tax_9_role_engine.py`.
- **Untouched Production Scripts, Hooks & Schemas (`0-diff`)**: `scripts/harness/sync_harness.py`, `scripts/harness/codex_worker.py`, `scripts/harness/hermes_worker.py`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `.agents/hooks/common.py`, `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, and all `.agents/schemas/*` files.
- **Untouched Rules & Personas (`0-diff`)**: `.agents/rules/documentation.md`, `.agents/rules/evidence.md`, `.agents/rules/planning.md`, and all `9` `.agents/skills/terukirdo-roles/personas/*.md` files.
- **Excluded Scope**: Third-party Python packages (`100%` Python stdlib only), UTF-8 BOMs, three-slash local `file:` URIs, weakening `VALID_MODELS` or `CANONICAL_ROLE_MODELS`, or staging `.terkirdo_pre_cache.md`.

---

## 5. Data & Deterministic State Machine

### 5.1 Canonical Data Contracts

1. **Subagent Role Hierarchy & Flag Constants (`.agents/hooks/pre_tool_use_policy.py`)**:
   - `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`
   - `ORCHESTRATOR_ROLES = frozenset({"legion-commander", "ralph-orchestrator"})`
   - `LEAF_CANONICAL_ROLES = frozenset(CANONICAL_ROLE_MODELS) - ORCHESTRATOR_ROLES` (`7` leaf roles)
   - `AGY_FORCE_ASK_FLAGS` (`7` flags): `frozenset({"--hub", "--hub-port", "--server", "--remote-control", "--remote-agent", "--dangerously-skip-permissions", "--settings"})`
   - `AGY_TWO_ARG_FLAGS`: exact `23` flags preserved (`"--settings"` retained).

2. **CLI `v1.6.4` Catalog & Security Validator Constants (`scripts/harness/validate_harness.py`)**:
   - `AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V163_CATALOG_MODELS` (`23` live slugs), `AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS == AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` (`17` display names), `AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH = 5`.
   - `VALID_PLUGIN_AUTH_PROVIDER_TYPES = frozenset({"oauth2", "api_key", "ssoproxy"})`.
   - `VALID_PLUGIN_AUTH_TOP_KEYS = frozenset({"providers"})`.
   - `VALID_PLUGIN_AUTH_PROVIDER_KEYS = frozenset({"type", "domains", "clis", "oauth2", "apiKey", "api_key", "ssoProxy", "ssoproxy", "delivery", "env", "headers", "header", "identity", "displayName", "description"})`.
   - `FORBIDDEN_MCP_HTTP_FRAMING_HEADERS = frozenset({"host", "content-length", "transfer-encoding", "connection", "keep-alive", "upgrade", "te", "trailer"})`.
   - `MAX_MCP_HTTP_HEADER_BYTES = 8192`, `MAX_PLUGIN_THEME_BYTES = 1048576`, `_MCP_HTTP_HEADER_NAME_RE = re.compile(r"\A[!#$%&'*+\-.^_`|~0-9A-Za-z]+\Z")`.

### 5.2 Deterministic Execution & Verification State Machine

| State | Entry Condition / Trigger | Deterministic Action & Invariant Check | Next State | Exit / Wire Contract |
| --- | --- | --- | --- | --- |
| `S0_SPEC_LOCK` | `docs/specs/20261227_cli_v164_alignment.spec.md` created | Run `validate_spec_lock.py --spec docs/specs/20261227_cli_v164_alignment.spec.md`; verify `7` sections, `0` banned words, `8` `Given`/`When`/`Then` ACs, state matrix | `S1_PHASE_A_KERNEL` | `exit_code == 0` (`SPEC-LOCK APPROVED`) |
| `S1_PHASE_A_KERNEL` | Spec lock passes | Harden `.agents/hooks/pre_tool_use_policy.py` and `scripts/harness/validate_harness.py`; compile and run `validate_harness.py --strict` plus targeted baseline tests | `S2_PHASE_B_DOCS_TESTS` | `py_compile`, `validate_harness.py --strict`, and targeted suites all exit `0` |
| `S2_PHASE_B_DOCS_TESTS` | Phase A green | Sync SSOT (`AGENTS.md`, `safety.md`, `Terukirdo_Protocol_v6.0.md`), skills, `skills_meta.json`, dispatch/reference docs, `README.md`, `test_hermes_telemetry_tuning.py` milestone guard, and create `tests/harness/test_cli_v164_alignment.py` (`+8` tests) | `S3_PHASE_C_LEDGERS` | `196/196` tests `PASS` across `30` suites; `AGENTS.md <= 19,200` B (anchors `< 14,000` B) |
| `S3_PHASE_C_LEDGERS` | Full `196/196` suite green | Update `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, and `docs/handoff/current-state.md` with raw execution evidence and re-verify `validate_harness.py --strict` + full `196/196` suite | `S4_FINAL_CONTROL` | `196/196 PASS`; `0-diff` vs `HEAD` across all `28` untouched baseline test suites & protected files |
| `S4_FINAL_CONTROL` | All `28` authorized files verified | Sequential read-only gates: `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`) verifying raw `git status`, `git diff`, `git diff --check` | `COMPLETED_READY_FOR_COMMIT` (`APPROVED FOR COMMIT ONLY`) or rework (max `3` rounds) | `0` open `P1`/`P2` findings; `git diff --check` exit `0`; `.agents/hooks/__pycache__` absent |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-01 (`v1.6.4` 23-Slug Catalog Constants, `17` Picker Display Models, `MAX_LOCAL_SUBAGENT_DEPTH = 5` & `1-A` 4-Tier Lock)**:
   - **Given** `scripts/harness/validate_harness.py`, `.agents/hooks/pre_tool_use_policy.py`, and live `agy 1.6.4`,
   - **When** `AGY_CLI_V164_*` constants, `AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH`, live `agy models`, and `check_subagent_invocation` are evaluated across all `9` canonical `[TERUKIRDO_ROLE: <role>]` roles,
   - **Then** `AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` (`23` live slugs, disjoint from `8` retired slugs), `AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS == AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` (`17` display names), `AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH == 5`, `VALID_MODELS == {"inherit", "pro", "flash", "flash_lite"}`, and passing picker display names on canonical subagent invocations returns `{"decision": "deny"}`.

2. **AC-02 (`PreToolUse` `agy --settings` `force_ask` Gating, `23`-Flag `AGY_TWO_ARG_FLAGS` Parity & `0` Direct `respond_json`)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py` evaluating `run_command` invocations of `agy`,
   - **When** write roles execute `agy --settings custom.json models` or `agy --settings=custom.json -p "hi"`, read-only roles execute `agy --settings custom.json models`, and AST inspection scans `.agents/hooks/pre_tool_use_policy.py`,
   - **Then** `"--settings"` is present in both `AGY_FORCE_ASK_FLAGS` and `AGY_TWO_ARG_FLAGS` (`len(AGY_TWO_ARG_FLAGS) == 23`), write-role `--settings` calls return `{"decision": "force_ask"}`, read-only `--settings` calls return `{"decision": "deny"}`, and AST inspection confirms `0` direct `respond_json` calls (`100%` funneled through `respond_pre_tool_decision`).

3. **AC-03 (`PreToolUse` Subagent Nesting & Role-Hierarchy Enforcement Bound to Local Transcript)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py` with `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, `ORCHESTRATOR_ROLES`, and `LEAF_CANONICAL_ROLES`,
   - **When** `check_subagent_invocation` runs for callers bound via local transcript as (a) any leaf role in `LEAF_CANONICAL_ROLES`, (b) `ralph-orchestrator`, (c) `legion-commander`, or (d) untagged main agent whose `rootConversationId` has a leaf role,
   - **Then** leaf roles receive `allow` strictly for pure untagged `research` helpers and `deny` for all canonical/operator/`self`/`browser`/`image-generator` spawns; `ralph-orchestrator` receives `deny` for orchestrator roles, untagged `self`, operators, `browser`, and `image-generator` while keeping `allow` for canonical leaf roles and pure `research`; `legion-commander` receives `deny` for recursive `legion-commander`, untagged `self`, operators, `browser`, and `image-generator` while keeping `allow` for `ralph-orchestrator`, canonical leaf roles, and pure `research`; and `rootConversationId` never leaks caller role identity into local role resolution.

4. **AC-04 (Junction-Aware Workspace Rule Includes & Confined `.antigravity-plugin` / `.gemini-plugin` Directory Pre-Checks)**:
   - **Given** `scripts/harness/validate_harness.py` evaluating synthetic workspaces with `_validate_workspace_rule_includes` and `validate_optional_workspace_security_files`,
   - **When** a workspace rule `@[label](path)` traverses an escaping symlink or Windows NTFS junction (`mklink /J`), or `.antigravity-plugin` / `.gemini-plugin` is a symlink, NTFS junction, or non-directory file containing nested `plugin.json` / `mcp_config.json` / `auth.json`,
   - **Then** `_has_existing_or_symlink_chain` detects both symlinks and NTFS junctions, `_validate_workspace_rule_includes` rejects escaping rule includes via `_check_workspace_containment_no_escape` before `is_file()`, and Step A of `validate_optional_workspace_security_files` rejects tainted plugin directories without reading files inside them.

5. **AC-05 (Strict RFC 8259 Plugin `auth.json` Validation via `validate_plugin_auth_json_bytes`)**:
   - **Given** `validate_plugin_auth_json_bytes` and `validate_optional_workspace_security_files` in `scripts/harness/validate_harness.py`,
   - **When** evaluated on (a) valid strict RFC 8259 plugin `auth.json` with `providers` entries containing valid `type` (`oauth2`, `api_key`, `ssoproxy`) and non-empty `domains`, versus (b) UTF-8 BOM, embedded `\x00` NUL, JSONC `//` or `/* */` comments, trailing commas, non-object roots, unknown top-level/provider keys, empty/whitespace `domains`, or invalid `type`,
   - **Then** valid files return `[]` while every violation in (b) returns descriptive validation errors naming the file label, with `.antigravity-plugin/auth.json` and `.gemini-plugin/auth.json` always enforcing plugin schema and root `auth.json` enforcing plugin schema when a plugin manifest exists.

6. **AC-06 (MCP HTTP URL/Header Security Validation Without Secret Echo & Plugin `themes/*.json` Validation)**:
   - **Given** `validate_mcp_server_http_security` and `validate_optional_workspace_security_files` in `scripts/harness/validate_harness.py`,
   - **When** MCP server configs (including `.antigravity-plugin/mcp_config.json` and `.gemini-plugin/mcp_config.json`) supply (a) valid `http`/`https`/`unix` URLs and safe headers vs (b) unsupported schemes, embedded credentials (`https://user:secret@host`), empty trailing port (`https://host:/mcp`, `https://[::1]:/mcp`), out-of-range/invalid ports, non-ASCII hostnames, CR/LF/NUL headers, invalid header names, >`8192`-byte headers, or framing headers (`host`, `content-length`, `transfer-encoding`, `connection`, `keep-alive`, `upgrade`, `te`, `trailer`), AND plugin `themes/*.json` directories supply valid themes vs oversized (`> 1048576` B), BOM/NUL/JSONC, non-dict, empty-ID, duplicate-ID, or symlink/junction theme entries,
   - **Then** valid configs and themes return `[]`, every invalid URL/header/theme returns deterministic validation errors, and no error message ever echoes raw URL strings or `netloc`/credential substrings.

7. **AC-07 (SSOT Byte Budgets, `66 + 21` Pinned Tokens, `validate_spec_lock.py` & `validate_harness.py --strict`)**:
   - **Given** all updated SSOT, skill, dispatch, and reference files plus `docs/specs/20261227_cli_v164_alignment.spec.md`,
   - **When** `validate_spec_lock.py --spec docs/specs/20261227_cli_v164_alignment.spec.md`, `validate_harness.py --strict`, and byte/token checks execute,
   - **Then** both validators exit `0`, `AGENTS.md` is `<= 19,200` B with `## Final Control` and `APPROVED FOR COMMIT ONLY` `< 14,000` B and all `66` pinned tokens + `v1.6.4` + `AGY_CLI_V164_CATALOG_MODELS` preserved, `.agents/rules/safety.md` is `<= 21,500` B with all `21` pinned tokens + `v1.6.4` preserved, `terukirdo-roles/SKILL.md` satisfies `body_lstrip < 24,000` B, and `docs/harness/slash-skills/hermes/SKILL.md` frontmatter is `<= 450` B.

8. **AC-08 (Full `196/196` Suite Green Across `30` Suites, `0-Diff` Baseline Protection & Repository Hygiene)**:
   - **Given** completion of all `28` authorized files,
   - **When** `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`, `git diff --name-only HEAD`, and `git diff --check` execute,
   - **Then** all `196` tests across `30` suites (`188` baseline + `8` new tests in `tests/harness/test_cli_v164_alignment.py`) pass with `exit_code == 0`, `README.md` displays `Harness_Tests-196_Passed`, all `28` untouched baseline test suites and protected scripts/hooks/schemas/rules/personas retain **`0-diff` vs `HEAD 74a62d40a6f1858cd15c30433ce57a2d0cd6aaf6`**, `.agents/hooks/__pycache__` does not exist, all core scripts import `100%` Python stdlib/internal modules only, zero UTF-8 BOMs or three-slash `file:` URIs exist, and `git diff --check` exits `0`.

---

## 7. Execution Cards

### Card 1: `CARD-V164-ALIGNMENT` — Antigravity CLI `v1.6.4` Kernel Hardening, Validator Upgrade, SSOT/Docs Sync, Regression Suite & Ledger Recording

- **Target Skill**: `implement-feature` (`.agents/skills/implement-feature/SKILL.md`)
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Allowed Files (`28` Files)**:
  - `docs/specs/20261227_cli_v164_alignment.spec.md`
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
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
  - `docs/harness/event-map.md`
  - `docs/harness/skills-manual.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
  - `README.md`
  - `tests/harness/test_hermes_telemetry_tuning.py` (authorized milestone-HEAD scope guard only)
  - `tests/harness/test_cli_v164_alignment.py`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
- **Forbidden Files**:
  - All `28` untouched baseline test suites in `tests/harness/test_*.py` (including `tests/harness/test_cli_v163_alignment.py`)
  - `scripts/harness/{sync_harness,codex_worker,hermes_worker}.py`, `scripts/{hermes_disasm,hermes_guest}.py`
  - `.agents/hooks/{common,post_tool_use_review,stop_quality_gate}.py`, `.agents/{hooks,skills}.json`, `.agents/schemas/*`
  - `.agents/rules/{documentation,evidence,planning}.md` and all `9` `.agents/skills/terukirdo-roles/personas/*.md`
  - Unstaged `.terkirdo_pre_cache.md`

#### Operational Why Contract (`L3 — Operational`)

```yaml
why: >-
  Align the Terukirdo v6.0 harness with Antigravity CLI v1.6.4 by enforcing an acyclic
  subagent role hierarchy within the 5-level nesting cap, gating agy --settings with
  force_ask, closing NTFS junction gaps in rule includes and plugin directories, and
  adding 100% stdlib validators for plugin auth.json, MCP HTTP URL/header security,
  and plugin themes/*.json files.
operational_definition: >-
  pre_tool_use_policy.py exports MAX_LOCAL_SUBAGENT_NESTING_DEPTH=5, ORCHESTRATOR_ROLES,
  and LEAF_CANONICAL_ROLES, adds "--settings" to AGY_FORCE_ASK_FLAGS (preserving
  len(AGY_TWO_ARG_FLAGS)==23 and 0 direct respond_json calls), and enforces strict
  local-transcript role hierarchy in check_subagent_invocation; validate_harness.py
  exports AGY_CLI_V164_* constants and validates rule-include junctions, plugin dir
  containment, strict RFC 8259 auth.json, secret-redacted MCP HTTP URL/headers, and
  bounded unique-ID plugin themes; all 196/196 tests across 30 suites pass with 0-diff
  across all 28 untouched baseline test suites and protected files.
primary_failure_cost: >-
  Unbounded recursive subagent spawning exceeding CLI v1.6.4 depth 5, unauthorized
  --settings overrides, NTFS junction escapes in rule includes or plugin directories,
  credential leaks in MCP URL validation errors, HTTP request smuggling via framing
  headers, or malformed plugin auth/theme files bypassing static verification.
unacceptable_failures:
  - Allowing leaf roles to spawn canonical/operator/self/browser/image-generator subagents or allowing orchestrators to recursively spawn same/higher-tier orchestrators.
  - Consulting rootConversationId inside _resolve_active_role or breaking len(AGY_TWO_ARG_FLAGS)==23 / 0 direct respond_json calls.
  - Echoing raw MCP server URLs or parsed.netloc credentials in validate_mcp_server_http_security diagnostics.
  - Introducing non-stdlib imports, UTF-8 BOMs, three-slash file: URIs, or modifying any of the 28 untouched baseline test files or protected 0-diff scripts/hooks/personas.
runtime_scenarios:
  - Leaf role invoking pure research helper (allow) versus spawning agy-worker/browser/self (deny).
  - Ralph Orchestrator spawning agy-worker (allow) versus spawning ralph-orchestrator/legion-commander/untagged self (deny).
  - Write role executing agy --settings custom.json models (force_ask) versus read-only role (deny).
  - Static validation of workspaces with NTFS-junctioned .antigravity-plugin, JSONC/BOM auth.json, credentialed/framing-header MCP HTTP configs, and oversized or duplicate-ID themes/*.json files.
recovery_expectations:
  - Every PreToolUse failure traps fail-closed via BaseException -> exit 0 {"decision": "deny"} with sys.dont_write_bytecode = True.
  - Every validate_harness.py violation returns deterministic, secret-safe relative file error messages and exits 1 under --strict.
observability_requirements:
  - PreToolUse emits single-line 7-bit ASCII JSON with explicit "decision" and descriptive reason; validate_harness.py --strict and unittest discovery exit 0 with raw verifiable output.
```

#### Verification Commands

- `python -B -X utf8 .agents/skills/ultimate-make/scripts/validate_spec_lock.py --spec docs/specs/20261227_cli_v164_alignment.spec.md`
- `python -B -X utf8 -m py_compile .agents/hooks/pre_tool_use_policy.py scripts/harness/validate_harness.py`
- `python -B -X utf8 scripts/harness/validate_harness.py --strict`
- `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`
- `git diff --check`
