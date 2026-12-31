# SPEC-20261231-CLI-V166-ALIGNMENT: Terukirdo Protocol v6.1 Full Alignment with Antigravity CLI v1.6.5–v1.6.6

- **SPEC ID**: `SPEC-20261231-CLI-V166-ALIGNMENT`
- **Lifecycle Status**: `LOCKED`
- **Baseline**: `Terukirdo Protocol v6.1 + Antigravity CLI v1.6.4 Baseline (HEAD 158be4b on branch 20261228 · Live agy 1.6.6 · Python SDK v0.1.24 · 87/87 Harness Tests Across 12 Domain Suites)`
- **Research Evidence Bundle**: `docs/research/cli_v166_alignment_intelligence.md`
- **Date**: `2026-12-31`
- **Target Branch**: `20261228`
- **Risk Classification**: `Tier 2` (Full end-to-end alignment across `.agents/hooks/` PreToolUse runtime security kernel, `scripts/harness/validators/` static validator kernel, unified `v6.1` × `v1.6.6` SSOT/skills/personas/dispatch docs, `run_harness_tests.py` LPT scheduling tuning, and additive 12-suite domain contract regression tests; requires full 4-stage Read-Only Final Control and explicit Master approval prior to any commit or push).
- **Master Decision Binding (5 Confirmed Decisions)**:
  - `확정 결정: 01` — Full end-to-end alignment across `PreToolUse` kernel hooks, `validate_harness` constants/validators, `/swarm` skill protocols, SSOT/dispatch/reference docs, and regression tests for Antigravity CLI `v1.6.5`–`v1.6.6` (`Python SDK v0.1.24`).
  - `확정 결정: 02` — Support local workspaces opened via symlinks or Windows NTFS directory junctions (`mklink /J`) across `.agents/hooks/policies/file_path_vcs.py` and `.agents/hooks/policies/slash_worker_gates.py` while keeping internal reparse-escape blocks and workspace-handle deletion blocks (`deny`) intact; harden `.agents/hooks/policies/shell_command.py` against negative/malformed `agy --print-timeout` values (`deny`) and unexpected extra positional arguments on `agy remote-control status` / `agy server status`.
  - `확정 결정: 03` — Preserve the `1-A` 4-tier canonical subagent `Model` lock (`VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}`), export `AGY_CLI_V165_*` and `AGY_CLI_V166_*` constants (`23` live slugs, `8` retired standalone slugs, `17` picker display models, `AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH = 5`, `AGY_CLI_V166_CANONICAL_FILE_TOOLS`, `AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS`), and integrate regression tests strictly inside the existing `12` domain contract suites (`scripts/harness/run_harness_tests.py` `< 60.0s` cap; `0` new point-release test files).
  - `확정 결정: 04` — Execute `UltimateMake` Phases 2–3 with heterogeneous multi-model pinned planning roles and complete pre-Phase-4 worker teardown (`0` active planning workers entering Phase 4).
  - `확정 결정: 05` — Proceed through Phases 2–5 via multi-model pinned `TypeName="self"` fallback without hook bypass after live dogfooding exposed a `PreToolUse` false-positive bug in `.agents/hooks/policies/subagent_swarm.py:_record_executes_spec_lock`, and formally incorporate fixing `_record_executes_spec_lock` (eliminating Orchestrator `exit_plan_mode` `SYSTEM_MESSAGE` false closure AND closing its `# ultimate-make/skill.md` comment bypass) into this specification.

---

## 1. Problem Definition

Local Antigravity CLI upgraded from `v1.6.4` to **`v1.6.6`** (incorporating both `v1.6.5` and `v1.6.6` upstream releases while keeping live `agy models` at `23` slugs and `google-antigravity` Python SDK at `v0.1.24`). Auditing `HEAD 158be4b` (`Terukirdo Protocol v6.1`) against `agy 1.6.6` and conducting live dogfooding exposed six concrete defects and alignment gaps:

1. **Gap 1 — Symlink & Windows NTFS Directory Junction (`mklink /J`) Workspace Root Containment, Fail-Open Resolution, Deletion & Scratch Ceiling (`CWE-59`, `CWE-61`, `CWE-1386`, `CVE-2022-24765`)**:
   - Upstream `v1.6.6` fixed local workspaces opened through symlinks or Windows directory junctions (`D:\Link\Repo -> D:\Real\Repo`) being treated as outside the workspace across interactive sessions, `-p`, `agy acp`, and subagents.
   - In `.agents/hooks/policies/file_path_vcs.py`: (a) `_clean_resolved_path` (`L319–328`) falls back fail-open to `os.path.abspath` on resolution errors; (b) `build_allowed_prefixes` (`L645–691`) omits verified lexical `cwd` handles when `workspacePaths` is empty (falsely denying in-workspace writes in `-p` mode) and checks `lexical_target` / `resolved_target` over an unpaired flat list (`L557–560`), permitting cross-root symlink traversal (`D:\Link\Repo\junc_to_brain\transcript.jsonl`); (c) `cli-server.lock` ancestor walking (`L576–609`) folds `..` via `os.path.abspath` before checking intermediate reparse points; and (d) `_evaluate_single_deletion_target` (`L135–261`) checks only `repo_root_str`, allowing `rm -rf D:\Link` to destroy the lexical parent of a symlinked workspace handle.
   - In `.agents/hooks/common.py` (`L204–225`, `L314–334`, `L354–376`, `L438`, `L446`): a symlink/junction on `scratch` or `scratch/sub` pointing toward `$HOME` causes `_has_direct_vcs_marker` to return `True` and fall through to `_resolve_vcs_or_dir_root`, promoting `$HOME/.git` or `$HOME/.jj` as `repo_root`.
   - In `.agents/hooks/policies/slash_worker_gates.py`: `_is_same_repo_cwd` (`L146–168`) falsely rejects `--cwd D:\Link\Repo\sub` via lexical `relative_to` while folding `..` before reparse checks; `_is_exact_repo_worker_script` (`L171–211`) walks `repo_root_path` instead of `cand`'s own lexical segments (permitting an external junction `D:\Evil\scripts\harness -> D:\Real\Repo\scripts\harness`) and fails open when `not os.path.lexists(cand)`.

2. **Gap 2 — `agy` CLI `v1.6.6` Argument Hardening (`--print-timeout`, Single-Dash Go Flags, `status` Extra Positionals & `has_help` Scope — `CWE-88`, `CWE-20`)**:
   - In `.agents/hooks/policies/shell_command.py` (`L2005–2099`): `_check_write_role_agy_args` skips `--print-timeout` values blindly (`idx += 2`), allowing negative durations (`-5`, `-1s`, `-0s` — rejected with exit code `2` in `v1.6.6`), overflow literals, and flag smuggling (`agy --print-timeout --dangerously-skip-permissions`); swallows single-dash Go flags (`-settings`, `-remote-control`, `-print-timeout`, `-hub`) in the `-p/-i/-r/-m` attached-short-arg branch (`L2034`); allows `agy server status start` / `agy remote-control status extra` (`len(pos) > 2`); and lets trailing `--help` bypass `force_ask` on mutating subcommands (`len(pos) >= 2`).

3. **Gap 3 — Live-Dogfooded `_record_executes_spec_lock` Dual Defect (`SYSTEM_MESSAGE` False Closure & `# ultimate-make/skill.md` Closure Bypass)**:
   - In `.agents/hooks/policies/subagent_swarm.py` (`L137–166`): `_record_executes_spec_lock` falls through to `return True` for Orchestrator `exit_plan_mode` `SYSTEM_MESSAGE` (`source == "SYSTEM"`) records containing `<plan>...validate_spec_lock.py...</plan>`, prematurely closing `um_window_open = False` before Phase 2 starts. Simultaneously, `L140–141` (`if "ultimate-make/skill.md" in norm_line: return False`) runs before inspecting `run_command`, enabling `python ... validate_spec_lock.py # ultimate-make/skill.md` to bypass Phase 4 closure, and `_parse_transcript_signals` never resets `saw_spec_lock = False` on a subsequent `/ultimate-make` user trigger.

4. **Gap 4 — Static Validator `v1.6.5`–`v1.6.6` Constants, `import_manifest.json`, Planted `agy-node*`, Portable `0x400` Reparse & Minimal Stdio MCP Checks (`CWE-427`, `CWE-59`, `CWE-22`)**:
   - `scripts/harness/validators/catalog_roles.py` and `scripts/harness/validate_harness.py` stop at `AGY_CLI_V164_*` and lack `AGY_CLI_V165_*`, `AGY_CLI_V166_*`, `AGY_CLI_V166_CANONICAL_FILE_TOOLS`, and `AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS` (`v1.6.6` `stream-json` `init.tools` canonical tool names).
   - `scripts/harness/validators/plugin_jsonc_auth.py` omits `v1.6.6` optional `import_manifest.json` pre-copy validation; `workspace_includes.py` lacks planted `agy-node*` executable detection (`v1.6.5` `agy-node`->`node` fallback), `\\?\` prefix normalization, and Python `< 3.12` `st_reparse_tag`-gated `0x400` fallback; `mcp_http.py` lacks minimal stdio `command`/`args`/`env` control-plane hygiene; and unpinned `Terukirdo Protocol v6.0` / `CLI v1.6.4` diagnostics remain in `subagent_swarm.py`, `validate_harness.py:190`, and `workspace_includes.py:693`.

5. **Gap 5 — `/swarm` `v1.6.5`–`v1.6.6` Protocol Drift, Stale `v6.0`/`v1.6.1` Docs & Personas**:
   - `Terukirdo_Protocol_v6.1.md`, `docs/harness/multi-engine-dispatch.md`, `.agents/skills/ultimate-make/SKILL.md`, and `.agents/skills/multi-agent-conference/SKILL.md` still document `v1.5.27` placeholder-mention hard rejection instead of `v1.6.5` unquoted `@mention`/`@name` acceptance with unknown-member board warnings, omit `v1.6.6` `swarm_wait` optional `since` omission default, and omit `v1.6.5`–`v1.6.6` operational primitives. Stale holdovers remain (`Terukirdo_Protocol_v6.1.md:193` `"20슬러그"`, `docs/harness/multi-engine-dispatch.md:90` `"20개"`, 7 non-reviewer `personas/*.md` citing `v6.0`/`v1.6.1`, and `cluedoc`/`self-evolution` citing archived root `Terukirdo_Protocol_v6.0.md`).

6. **Gap 6 — Cold-Cache 12-Suite Runner Tail Stragglers (`58.47s` / `31.03s` vs `30.0s` Default Timeout)**:
   - Live benchmarking of `scripts/harness/run_harness_tests.py --json` without `.agents/state/harness_test_timings.json` revealed `test_codex_worker.test_05` hitting `30.35s–31.03s` (exceeding the `30.0s` default `--timeout-per-test`) and `test_hermes_worker_and_coral.test_10` (`25.97s`) sitting at queue index `18`, pushing full-run wall-clock to `58.47s` (only `1.53s` under the `60.0s` hard cap).

---

## 2. Research & Global Benchmark

All decisions are grounded in `docs/research/cli_v166_alignment_intelligence.md` (39 verified external standards/OS/CWE/CVE references and live Windows 11 / `agy 1.6.6` / Python stdlib measurements across 4 Phase 2 multi-model pinned scouts):

1. **POSIX.1-2024 `realpath(3)` vs Lexical `PWD` & Windows NTFS Reparse Points**:
   - POSIX `PWD` (`pwd -L`) tracks logical symlink traversal whereas `realpath(3)` (`pwd -P`) resolves physical ancestry. On Windows NTFS, `Path.is_symlink()` returns `False` for `IO_REPARSE_TAG_MOUNT_POINT` (`0xA0000003`, `mklink /J`), while raw `FILE_ATTRIBUTE_REPARSE_POINT` (`0x0400`) matches OneDrive cloud files (`IO_REPARSE_TAG_CLOUD*`), AppExec links (`0x8000001B`), and WOF (`0x80000017`). Gating the `< 3.12` `os.lstat` fallback on `(st_file_attributes & 0x400) and getattr(st, "st_reparse_tag", 0) in (0, 0xA0000003, 0xA000000C)` closes NTFS junction bypasses with zero OneDrive/WOF false positives.
2. **IETF RFC 8259 §8.1 / §2, RFC 3629, Git Ref Disambiguation & Go CLI Conventions**:
   - CLI `v1.6.5` `--json-schema` exercises RFC 8259 §8.1 parser tolerance for a single leading UTF-8 BOM on file inputs (still rejecting BOM-only payloads), while strict security configs (`auth.json`, `themes/*.json`, `import_manifest.json`) enforce RFC 8259 zero-BOM, zero-NUL, finite-number, no-lone-surrogate, no-duplicate-key parsing (`loads_strict_rfc8259_bytes`).
   - CLI `v1.6.6` enforces RFC 3629 UTF-8 code-point boundary truncation (`4 KiB`/citation, `64 KiB`/response), Git `refs/tags/*` vs `refs/heads/*` longest-prefix matching for slash-containing tags (`release/v1.0`), RFC 9110/9457/7725 non-retryable location-ineligibility (`400`/`403`/`451`), non-interactive `-p`/`stream-json` unauthenticated fail-fast, and Go `flag.ExitOnError` exit code `2` on negative `--print-timeout` (while preserving `0`/`0s`/`0ns` meaning wait until completion per `agy --help` and Go `time.ParseDuration` integer `int64` nanosecond bounds).
3. **Empirical Baselines & Microbenchmarks (`HEAD 158be4b`, `N = 9` / `500` iterations)**:
   - Byte budgets: `AGENTS.md` `15,858 B` (`## Final Control` `11,389 B`, `APPROVED FOR COMMIT ONLY` `11,803 B`), `.agents/rules/safety.md` `14,452 B`, `terukirdo-roles/SKILL.md` `body_lstrip 8,791 B`, slash-skill YAML frontmatters `390 B` / `385 B` (`<= 450 B`).
   - Cold-start `exec_module` P50: `pre_tool_use_policy.py` `32.021 ms`, `validate_harness.py` `26.378 ms` (`< 50.0 ms`); warm E2E `PreToolUse` P50 `422.644 ms` (`< 500.0 ms`).
   - Forced `O(D)` junction-root ancestor walk at depth `D = 8`: `0.765 ms` (`0` subprocesses, `+0.000 ms` facade cold-start delta).

---

## 3. Architecture & Conference Decisions

Synthesized from the Phase 3 5-Persona Multi-Model Adversarial Roundtable (`System Architect Lead` [`Orchestrator (Neon)`], `Kernel Implementer Lead` [`Gemini Helium (XHigh)`], `Adversarial Red Team` [`pro` / `Gemini 4 Hydrogen Tiered XHigh`], `Developer UX Lead` [`Gemini Neon (XHigh)`], `Verification QA Lead` [`Gemini Carbon (High)`]; Round 1 Anti-Anchoring independent proposals + Round 2 `send_message` 4-Element security ruling + Consensus synthesis; all `9` Phase 2+3 planning subagents terminated via `manage_subagents(Action="kill_all")` prior to Phase 4):

### ADR-01: Dual-Kernel Acyclic DAG & Exact PEP 562 Facade Export Contracts
- Preserve exact pinned module sets (`6` files in `.agents/hooks/policies/`, `5` files in `scripts/harness/validators/`), `100%` Python stdlib purity, `0` `__pycache__`/`.pyc`, and `0` new eager facade imports (`< 50.0 ms` cold-start P50).
- **Kernel 1 (`.agents/hooks/`)**: `L0 common.py` <- `L1 policies/_shared.py (0-diff)` <- `L2a policies/file_path_vcs.py` & `L2b policies/subagent_swarm.py` <- `L3 policies/shell_command.py` <- `L4 policies/slash_worker_gates.py` <- `Facade pre_tool_use_policy.py` (`0` direct `respond_json`, `_DECISION_EMITTED` sentinel).
  - Add `+5` lazy exports to `pre_tool_use_policy._LAZY_EXPORTS` (`len(__all__)`: `179 -> 184`): `_resolve_workspace_handle_root`, `build_allowed_root_pairs`, `build_authorized_root_pairs`, `build_protected_roots` (`file_path_vcs`), and `_validate_agy_print_timeout_value` (`shell_command`).
  - In `pre_tool_use_policy.main()`: pass `allowed_root_pairs = fv.build_allowed_root_pairs(payload, repo_root_str)` into `fv.check_file_write(...)` and `protected_roots = fv.build_protected_roots(payload, repo_root_str, cwd_str=effective_cwd)` into `sh.check_command_line(...)`.
- **Kernel 2 (`scripts/harness/`)**: `L0a validators/catalog_roles.py` & `L0b validators/mcp_http.py` <- `L1 validators/workspace_includes.py` <- `L2 validators/plugin_jsonc_auth.py` <- `Facade validate_harness.py`.
  - Add `+17` lazy exports to `validate_harness._LAZY_EXPORTS` (`len(__all__)`: `128 -> 145`): `+16` from `catalog_roles` (`AGY_CLI_V165_*` [7], `AGY_CLI_V166_*` [7], `AGY_CLI_V166_CANONICAL_FILE_TOOLS`, `AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS`) and `+1` from `plugin_jsonc_auth` (`validate_import_manifest_json_bytes`).

### ADR-02: Paired `(root_lex, root_res)` Containment, `common.py` `scratch/` Reparse Ceiling, `st_reparse_tag`-Gated `0x400`, & Handle-Deletion Defense
1. **Unified `st_reparse_tag`-Gated Reparse Detector** across `common.py`, `policies/file_path_vcs.py`, and `validators/workspace_includes.py`: check `p.is_symlink()` -> `os.path.isjunction(p)` (when available, preserving mockability) -> `os.lstat(p)` returning `bool(getattr(st, "st_file_attributes", 0) & 0x400) and getattr(st, "st_reparse_tag", 0) in (0, 0xA0000003, 0xA000000C)` (`(FileNotFoundError, NotADirectoryError) -> False`, other `OSError -> True`). Strict raw `0x400` enforcement remains intact on `cli-server.lock`, `auth.json`, `mcp_config.json`, `plugin.json`, `themes/*.json`, and `import_manifest.json`.
2. **`common.py` `scratch/` Reparse Ceiling (`CVE-2022-24765`)**: zero new top-level eager imports (`+0.0 ms` boot cost); inspect raw segments before `os.path.abspath` and reject reparse points on `scratch` or descendants between `scratch` and `cwd` across `_match_brain_scratch_ancestor`, `_match_artifact_scratch_ancestor`, `_find_isolated_brain_scratch_root`, and `resolve_repo_root` so neither standalone nor attached `scratch` symlinks/junctions promote `$HOME/.git` or `$HOME/.jj`.
3. **Fail-Closed `_clean_resolved_path` & Paired `(root_lex, root_res)` Containment (`policies/file_path_vcs.py`)**:
   - `_clean_resolved_path(path_obj: Path) -> str` catches `(OSError, RuntimeError)` and returns `""` (never lexical `os.path.abspath`), stripping `\\?\UNC\`, `\\?\`, `//?/UNC/`, `//?/` case-insensitively. All callers fail closed on `""`.
   - `_resolve_workspace_handle_root(cwd_str, resolved_repo_root)` elevates a `cwd` lexical handle strictly when `workspacePaths` is empty, requiring exact `_clean_resolved_path(anc) == resolved_repo_root`, non-drive-root `anc`, non-scratch location, VCS marker parity, and zero reparse points on raw segments strictly below `anc` (zero blanket `$TEMP` ban).
   - `check_file_write(..., allowed_prefixes, payload=None, *, allowed_root_pairs=None)` selects the longest-prefix matched lexical root pair `(root_lex, root_res)` (activating 4-arg flat fallback strictly when `allowed_root_pairs is None and payload is None`), walks raw uncollapsed segments strictly below `root_lex` before `abspath` folds `..` (denying internal reparse points preceding `..`, escaping `root_res`, failing resolution, or lying on `cli-server.lock`), and enforces lexical containment in `root_lex` AND non-empty `resolved_target` containment in that paired `root_res`.
4. **Workspace-Handle Deletion Defense (`policies/file_path_vcs.py` + `policies/shell_command.py`)**:
   - `build_protected_roots(payload, repo_root_str, cwd_str="") -> tuple[str, ...]` unions `repo_lex`, `repo_res`, all decoded `workspacePaths` (lex + res), and verified `cwd` workspace handle; propagate keyword-only `protected_roots=None` through `check_command_line`, `_check_command_line_mode`, `_check_command_segment`, all `6` deletion call sites, recursive `check_command_line` calls, and `_evaluate_single_deletion_target`, returning `deny` on empty `target_res` or deletion of any protected root or its lexical ancestor.
5. **Cross-Review Anchoring (`policies/slash_worker_gates.py`)**:
   - `build_authorized_root_pairs(payload, repo_root_str)` returns only `(root_lex, root_res)` pairs whose `root_res == resolved_repo_root`; `_is_strict_non_slash_exempt_review_cmd(..., *, authorized_root_pairs=None)`, `_is_same_repo_cwd`, and `_is_exact_repo_worker_script` split raw uncollapsed segments before resolution, reject `".."` / NUL / `%00` / `~` / `file:` / UNC / ADS / drive-relative, anchor `walk_root` strictly inside `authorized_root_pairs`, reject any internal reparse strictly below `walk_root`, and fail closed when `not os.path.lexists(cand)`.

### ADR-03: `agy` CLI Argument Guards & `_record_executes_spec_lock` Strict Allowlist
1. **`_check_write_role_agy_args` (`policies/shell_command.py`)**:
   - Keep `len(AGY_TWO_ARG_FLAGS) == 23` unchanged (`tests/harness/test_pre_tool_security.py:584`).
   - Normalize single-dash Go flags (`-print-timeout`, `-remote-control`, `-settings`, `-hub`, `-hub-port`, `-server`, `-remote-agent`, `-dangerously-skip-permissions`, etc.) locally BEFORE the attached `-p/-i/-r/-m` branch.
   - `_validate_agy_print_timeout_value(raw_val: str) -> bool`: allow non-negative Go `time.ParseDuration` literals matching live `agy 1.6.6` (`0`, `0s`, `0ns`, `30s`, `1h30m`, `.5s`, `1.5s`, optional leading `+`, exact integer nanosecond sum `<= (1 << 63) - 1`, never `float()`); `deny` negative (`-0`, `-0s`, `-5`, `-1s`, `-500ms`), missing/empty, malformed, overflow, and flag smuggling (`--print-timeout --dangerously-skip-permissions`).
   - Block flag smuggling across all non-prompt `AGY_TWO_ARG_FLAGS` (all 2-arg flags except `-p`/`--print`/`--prompt`/`-i`/`--prompt-interactive`): if the consumed value token normalizes into `AGY_FORCE_ASK_FLAGS`, return `deny`.
   - For `agy server status` and `agy remote-control status`: `len(pos) > 2` returns `deny`; unknown flags outside `AGY_RO_ALLOWED_FLAGS | {"--output-format"} | AGY_FORCE_ASK_FLAGS` return `force_ask`; `has_help` bypass across all mutating subcommands is restricted strictly to `len(pos) == 1`.
2. **`_record_executes_spec_lock` (`policies/subagent_swarm.py`)**:
   - Remove the early `if "ultimate-make/skill.md" in norm_line: return False` bypass.
   - Enforce a strict `run_command`-only allowlist: return `False` on `SYSTEM_MESSAGE`, `USER_INPUT`, `GENERIC`, `TOOL_RESULT`, or any non-`run_command` tool (`exit_plan_mode`, `read_file`, `write_file`, `swarm`, `send_message`).
   - Inspect case-insensitive `run_command` `args.CommandLine` (in `tool_calls` lists or direct tool records), applying segment-aware exclusion for pure echo/search verbs (`echo`, `write-output`, `write-host`, `printf`, `rg`, `grep`, `egrep`, `fgrep`, `findstr`, `select-string`, `sls`, `git grep|log|diff|show|status`) while closing if any non-search segment invokes `validate_spec_lock.py`.
   - Reset `saw_spec_lock = False` in `_parse_transcript_signals` whenever a subsequent `USER_INPUT` re-matches `ULTIMATE_MAKE_USER_PATTERN`.
   - Update stale `Terukirdo Protocol v6.0` / `CLI v1.6.4` diagnostics in `subagent_swarm.py` to `v6.1` / `v1.6.6` while preserving `"#1890"`.

### ADR-04: CLI `v1.6.5`–`v1.6.6` Catalog Constants, `1-A` Lock & Static Validator Hardening
1. **`validators/catalog_roles.py`**: add `+16` exports (`AGY_CLI_V165_*` [7], `AGY_CLI_V166_*` [7], `AGY_CLI_V166_CANONICAL_FILE_TOOLS`, `AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS`), keeping `VALID_MODELS` (`1-A` 4-tier lock) and all historical `v1.5.7`–`v1.6.4` constants immutable.
2. **`validators/workspace_includes.py` & `validate_harness.py`**: add case-insensitive `\\?\UNC\` / `\\?\` prefix normalization, `st_reparse_tag`-gated `0x400` fallback, `_PLANTED_AGY_NODE_RE = re.compile(r"\Aagy-node(?:\.(?:exe|bat|cmd|com|ps1|sh))?\Z", re.IGNORECASE)` inside `validate_kernel_hygiene` (scanning `.agents/` excluding `.venv`/`skillopt-engine/venv`/`node_modules`/`__pycache__`, plus direct non-recursive non-dir children of `base_root`, `scripts/`, `scripts/harness/`, `scripts/harness/validators/`), and update unpinned `v6.0` strings at `validate_harness.py:190` and `workspace_includes.py:693` to `v6.1` (retaining `workspace_includes.py:1344–1353` `Terukirdo_Protocol_v6.0.md` conflict detector).
3. **`validators/plugin_jsonc_auth.py` (Step F `import_manifest.json`)**: retain strict RFC 8259 `loads_strict_rfc8259_bytes`, export `validate_import_manifest_json_bytes` (`<= 1 MiB`, strict RFC 8259 `reject_duplicate_keys=True`, top-level `dict`, recursive local-path traversal/NUL/ADS/UNC/`file:` rejection with explicit `https://` provenance URL exception strictly on `source`/`sourceUrl`/`repository`), and add Step F inside `validate_optional_workspace_security_files` for optional `import_manifest.json`, `.antigravity-plugin/import_manifest.json`, and `.gemini-plugin/import_manifest.json` (respecting `rejected_plugin_dirs`, non-reparse containment, `S_ISREG`, and raw `0x400`).
4. **`validators/mcp_http.py` (Minimal Safe Stdio Checks)**: extend `validate_mcp_server_http_security` to validate optional stdio `command` (non-empty string, no NUL/CR/LF/control chars; `{"command": "echo"}` remains valid), `args` (list of strings without NUL/control chars), and `env` (`dict` of string pairs rejecting control-plane/loader-hijack keys: `ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CSRF_TOKEN`, `LD_*`, `DYLD_*`, `PYTHONPATH`, `PYTHONSTARTUP`, `PYTHONINSPECT`, `NODE_OPTIONS`, `BASH_ENV`, `DOTNET_STARTUP_HOOKS`, `COR_PROFILER`, `CORECLR_PROFILER`, `HERMES_*`), emitting only `_format_safe_header_name_diag`-sanitized keys (`<= 64`-char ASCII).

### ADR-05: Strict In-Scope vs `0-Diff` Protected Boundary
- **In-Scope Deliverables**: exactly `49` pairwise-disjoint files partitioned across `EC-01` (`6`) + `EC-02` (`5`) + `EC-03` (`32`) + `EC-04` (`6`), plus the `2` planning artifacts (`docs/research/cli_v166_alignment_intelligence.md` and `docs/specs/20261231_cli_v166_alignment.spec.md`).
- **Strictly `0-Diff` Protected Files**: `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks/policies/_shared.py`, `.agents/hooks.json`, `.agents/skills.json`, `scripts/harness/sync_harness.py`, `scripts/harness/codex_worker.py`, `scripts/harness/hermes_worker.py`, `scripts/harness/multi_engine_review.py`, `scripts/harness/multi_engine_telemetry.py`, `scripts/hermes_guest.py`, `scripts/hermes_disasm.py`, `.agents/schemas/*.json` (all 10), `.agents/skills/terukirdo-roles/personas/{first-reviewer,tech-expert}.md`, `.agents/skills/ultimate-make/scripts/validate_spec_lock.py`, `.agents/skills/agent-legion/scripts/*.py`, `docs/archive/**`, `docs/Terukirdo_memory.txt`, and `7` untouched domain test suites (`test_codex_worker.py`, `test_hermes_worker_and_coral.py`, `test_sync_harness.py`, `test_legion_orchestration.py`, `test_multi_engine_review_and_guest.py`, `test_test_runner.py`, `test_post_and_stop_hooks.py`).

### ADR-06: Unified `v6.1` × `v1.6.6` Docs/Personas Sync, Budget Caps & 12-Suite Runner Tuning
- **Byte Budgets**: `AGENTS.md <= 16,800 B` (hard cap `<= 19,200 B`; new digest strictly below `## Final Control` preserving `## Final Control` at `11,389 B` and `APPROVED FOR COMMIT ONLY` at `11,803 B`, both `< 14,000 B`), `.agents/rules/safety.md <= 16,000 B` (hard cap `<= 21,500 B`), `.agents/skills/terukirdo-roles/SKILL.md` `body_lstrip < 24,000 B`, `docs/harness/slash-skills/{codex,hermes}/SKILL.md` YAML frontmatters strictly `0-diff` (`390 B` / `385 B <= 450 B`).
- **Stale Text, Personas & `/swarm` Sync**: fix `Terukirdo_Protocol_v6.1.md:193` (`"20슬러그"` -> `"23슬러그"`) and `docs/harness/multi-engine-dispatch.md:90` (`"20개"` -> `"23개"`), refresh the `7` outdated personas (`agy-worker`, `legion-worker`, `legion-commander`, `ralph-orchestrator`, `terukirdo-plan`, `universal-final-controller`, `final-approach-control`) to crisp `v6.1`/`v1.6.6` templates preserving all validator-checked markers, update `cluedoc/SKILL.md` and `self-evolution/SKILL.md` root protocol refs to `Terukirdo_Protocol_v6.1.md`, document `v1.6.5`–`v1.6.6` `/swarm` rules (`swarm_wait` optional `since` omission default; unquoted `@mention` board warning) and all `15` operational primitives while preserving `"9 seats (5 native + 4 guest)"` across all `4` checked files and `### 1)`..`### 22)` in `skills-manual.md`, regenerate `skills_meta.json`, and sync operational ledgers (`MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`).
- **12-Suite Runner Tuning & Locked `87`-Test Count**: add deterministic `METHOD_LPT_WEIGHT_HINTS` (precedence `timings_ms > METHOD_LPT_WEIGHT_HINTS > MODULE_LPT_WEIGHTS`) and raise default `--timeout-per-test` from `30.0` to `45.0` (preserving `--hard-cap 60.0`) in `scripts/harness/run_harness_tests.py`, and consolidate all new regression assertions strictly additively inside existing test methods across the `5` targeted domain suites (`discovered_total == 87`, `0` extra subprocess spawns, `README.md` `Harness_Tests-87_Passed`, `0` weakened baseline assertions).

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Deliverables (`49` Implementation Files Across `EC-01`..`EC-04` + `2` Planning Artifacts)

- **Planning Artifacts (`2` Files — Pre-Implementation)**:
  - `docs/research/cli_v166_alignment_intelligence.md`
  - `docs/specs/20261231_cli_v166_alignment.spec.md`
- **`EC-01` PreToolUse Runtime Kernel (`6` Files)**:
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/policies/file_path_vcs.py`
  - `.agents/hooks/policies/shell_command.py`
  - `.agents/hooks/policies/slash_worker_gates.py`
  - `.agents/hooks/policies/subagent_swarm.py`
- **`EC-02` Static Harness Validator Kernel (`5` Files)**:
  - `scripts/harness/validate_harness.py`
  - `scripts/harness/validators/catalog_roles.py`
  - `scripts/harness/validators/workspace_includes.py`
  - `scripts/harness/validators/plugin_jsonc_auth.py`
  - `scripts/harness/validators/mcp_http.py`
- **`EC-03` Unified `v6.1` × `v1.6.6` SSOT, Skills, Personas, Docs & Ledgers (`32` Files)**:
  - `AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.1.md`, `README.md`
  - `docs/harness/multi-engine-dispatch.md`, `docs/harness/skills-manual.md`, `docs/harness/README.md`, `docs/harness/event-map.md`
  - `.agents/skills/ultimate-make/SKILL.md`, `.agents/skills/multi-agent-conference/SKILL.md`, `.agents/skills/terukirdo-roles/SKILL.md`, `.agents/skills/agent-legion/SKILL.md`, `.agents/skills/cluedoc/SKILL.md`, `.agents/skills/self-evolution/SKILL.md`
  - `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`, `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `.agents/skills/terukirdo-roles/personas/agy-worker.md`, `.agents/skills/terukirdo-roles/personas/legion-worker.md`, `.agents/skills/terukirdo-roles/personas/legion-commander.md`, `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md`, `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md`, `.agents/skills/terukirdo-roles/personas/universal-final-controller.md`, `.agents/skills/terukirdo-roles/personas/final-approach-control.md`
  - `docs/harness/slash-skills/codex/SKILL.md` *(body only; YAML frontmatter `0-diff`)*, `docs/harness/slash-skills/hermes/SKILL.md` *(body only; YAML frontmatter `0-diff`)*
  - `agents/README.md`, `reference/ai-performance-cards.md`, `reference/cross-ai-collaboration-guide.md`
  - `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`
- **`EC-04` Runner LPT Tuning & 12-Suite Additive Regression Verification (`6` Files)**:
  - `scripts/harness/run_harness_tests.py`
  - `tests/harness/test_catalog_and_plugin_security.py`
  - `tests/harness/test_pre_tool_security.py`
  - `tests/harness/test_cross_review_gate.py`
  - `tests/harness/test_facade_and_latency.py`
  - `tests/harness/test_contract_schemas_and_docs.py`

### 4.2 Strictly Out-of-Scope & Protected `0-Diff` Invariants

- All protected files enumerated in ADR-05 remain **`0-diff` vs `HEAD 158be4b`**.
- **Hard Prohibitions**: zero third-party Python dependencies (`100%` Python stdlib only), zero new `.py` files in `.agents/hooks/policies/` or `scripts/harness/validators/`, zero new point-release files in `tests/harness/`, zero UTF-8 BOMs, zero local three-slash `file:` URIs, zero weakening of `VALID_MODELS` or `CANONICAL_ROLE_MODELS`, zero weakening of existing baseline test assertions, zero `.terkirdo_pre_cache.md` on disk, and zero unauthorized `git commit` or `git push`.

---

## 5. Data & Deterministic State Machine

### 5.1 Canonical Constants & Quantitative Contracts

1. **PreToolUse Facade (`.agents/hooks/pre_tool_use_policy.py`)**:
   - `len(pre_tool_use_policy.__all__) == 184` (`179 + 5` lazy exports), `0` direct `respond_json` calls, `0` banned AST symbols in `.agents/hooks/policies/*.py`, `len(AGY_TWO_ARG_FLAGS) == 23`, `MAX_LOCAL_SUBAGENT_NESTING_DEPTH == 5`, cold `exec_module` P50 `< 50.0 ms`, warm E2E P50 `< 500.0 ms`.
   - `_validate_agy_print_timeout_value`: exact integer nanosecond sum in `[0, (1 << 63) - 1]` over Go units `{ns, us, µs, μs, ms, s, m, h}` with optional leading `+`; denies any leading `-`, missing/empty, malformed, scientific notation, overflow, or flag-smuggling value.
   - Reparse tag whitelist in `_is_symlink_or_junction` fallback: `(0, 0xA0000003, 0xA000000C)` (`IO_REPARSE_TAG_MOUNT_POINT` and `IO_REPARSE_TAG_SYMLINK`).
2. **Static Validator Facade (`scripts/harness/validate_harness.py`)**:
   - `len(validate_harness.__all__) == 145` (`128 + 17` lazy exports), cold `exec_module` P50 `< 50.0 ms`, `0` `__pycache__`/`.pyc`.
   - `AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS` (`23` slugs = `17` Gemini + `6` External; `8` retired standalone slugs disjoint; `17` picker display names disjoint from `VALID_MODELS`; `AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH == 5`).
   - `AGY_CLI_V166_CANONICAL_FILE_TOOLS == frozenset({"read_file", "write_file", "edit_file"})` disjoint from `AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS == frozenset({"view_file", "write_to_file", "replace_file_content"})`.
3. **12-Suite Test Runner (`scripts/harness/run_harness_tests.py`)**:
   - `discovered_total == 87` across `12` suites (`85` Phase 1 parallel + `2` Phase 2 solo latency), `README.md` badge `Harness_Tests-87_Passed`, LPT precedence `timings_ms > METHOD_LPT_WEIGHT_HINTS > MODULE_LPT_WEIGHTS`, `--timeout-per-test` default `45.0`, `--hard-cap 60.0`.

### 5.2 Deterministic Execution & Verification State Machine

| State | Entry Wire Contract / Trigger | Deterministic Actions & Verification Commands | Next State | Exit Wire Contract / Invariants |
| --- | --- | --- | --- | --- |
| `S0_SPEC_LOCK` | Phase 3 consensus complete; `0` active planning subagents; `HEAD == 158be4b` | Write `docs/specs/20261231_cli_v166_alignment.spec.md`; run `python -B -X utf8 .agents/skills/ultimate-make/scripts/validate_spec_lock.py --spec docs/specs/20261231_cli_v166_alignment.spec.md --research docs/research/cli_v166_alignment_intelligence.md`; present 1-page Frozen Spec Report to Master | `S1_WAVE_1_KERNELS` (only after explicit Master approval) | `validate_spec_lock.py` `exit_code == 0`; `0` production files modified prior to Master approval |
| `S1_WAVE_1_KERNELS` | Master replies `승인` / `진행해` | Execute `EC-01` (6 hook/policy files) and `EC-02` (5 validator files) with disjoint file ownership; run `py_compile` and `validate_harness.py --strict` | `S2_WAVE_2_DOCS_TESTS` | `py_compile` `exit_code == 0`; `validate_harness.py --strict` `exit_code == 0`; `len(pre.__all__) == 184`; `len(vh.__all__) == 145`; `0` `__pycache__` |
| `S2_WAVE_2_DOCS_TESTS` | `S1` exit contract verified | Execute `EC-03` (32 unified `v6.1` × `v1.6.6` docs, skills, 7 personas, `skill_indexer.py --build`, ledgers) and `EC-04` (`run_harness_tests.py` LPT hints + additive assertions across `5` domain suites) | `S3_FULL_VERIFICATION` | All byte budgets green (`AGENTS.md <= 16,800 B`, anchors `< 14,000 B`, `safety.md <= 16,000 B`, slash frontmatters `0-diff`); `.terkirdo_pre_cache.md` absent |
| `S3_FULL_VERIFICATION` | `S2` exit contract verified | Run standalone `python -B -X utf8 scripts/harness/validate_harness.py --strict` and `python -B -X utf8 scripts/harness/run_harness_tests.py --json` | `S4_FINAL_CONTROL` (if `exit_code == 0`) or `S5_REWORK` | `validate_harness.py --strict` `exit_code == 0`; `run_harness_tests.py --json` `status == "passed"`, `87/87` PASS, `wall_ms < 60000.0`, cold-start `< 50.0 ms`, warm P50 `< 500.0 ms` |
| `S4_FINAL_CONTROL` | `S3` green; Evidence Bundle compiled | Sequential Read-Only `TypeName="self"` gates: `first-reviewer` (`pro` + optional advisory `multi_engine_review.py review --uncommitted --json`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`, verifying raw `git status`, `git diff`, `git diff --check`, `validate_harness.py --strict`, `run_harness_tests.py --json`) | `S6_APPROVED_FOR_COMMIT_ONLY` (if `0` open `P1`/`P2`) or `S5_REWORK` | `0` open 4-Element `P1`/`P2` findings; `final-approach-control` issues `APPROVED FOR COMMIT ONLY`; `git diff --check` `exit_code == 0`; all ADR-05 protected files `0-diff` |
| `S5_REWORK` | `S3` failure or proven 4-Element `P1`/`P2` in `S4` | Reuse active `agy-worker` handle via `send_message`; apply scoped fix without weakening baseline tests; increment finding rework counter | `S3_FULL_VERIFICATION` (if `round <= 3`) or `S_BLOCKED` (`round > 3`) | Maximum `3` auto-rework rounds per finding ID; escalate to Master on `round > 3` |
| `S6_APPROVED_FOR_COMMIT_ONLY` | `S4` verdict == `APPROVED FOR COMMIT ONLY` | Bind approval tuple `(repo, branch=20261228, HEAD=158be4b, staged_diff_hash, evidence_bundle)` and report raw evidence to Master | Terminal (awaiting separate Master `git commit` and `git push` approvals) | Exact verdict `APPROVED FOR COMMIT ONLY`; `0` unauthorized commits or pushes |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **`AC-01` (`AGY_CLI_V165_*` / `AGY_CLI_V166_*` 23-Slug Catalog, Canonical File-Tool Constants, `1-A` Lock & Facade Export Parity)**:
   - **Given** `scripts/harness/validators/catalog_roles.py`, `scripts/harness/validate_harness.py`, `.agents/hooks/pre_tool_use_policy.py`, `.agents/hooks.json`, and live `agy 1.6.6`,
   - **When** resolving all exported symbols via PEP 562 `__getattr__`, inspecting `AGY_CLI_V165_*`/`AGY_CLI_V166_*` and `VALID_MODELS`, and running `check_subagent_invocation` and `validate_hooks_config`,
   - **Then** `len(validate_harness.__all__) == 145`, `len(pre_tool_use_policy.__all__) == 184`, `AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS` (`23` active slugs disjoint from `8` retired standalone slugs), `AGY_CLI_V166_SUBAGENT_PICKER_DISPLAY_MODELS` has `17` entries disjoint from `VALID_MODELS == {"inherit", "pro", "flash", "flash_lite"}`, `AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH == 5`, `AGY_CLI_V166_CANONICAL_FILE_TOOLS == frozenset({"read_file", "write_file", "edit_file"})` is disjoint from `AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS == frozenset({"view_file", "write_to_file", "replace_file_content"})`, all `9` canonical roles reject picker display strings (`deny`), and `terukirdo-safety-policy.PreToolUse` retains all `11` gated tools.

2. **`AC-02` (Paired `(root_lex, root_res)` Containment, Symlink/NTFS Junction Workspace Roots, Fail-Closed Resolution, Handle-Deletion & `common.py` `scratch/` Ceiling)**:
   - **Given** a physical repository `R_real` opened via a symlink or Windows NTFS junction (`mklink /J`) `R_link -> R_real` (under both non-empty `workspacePaths=[R_link]` and omitted `workspacePaths` with `cwd=R_link/sub`), an internal escaping reparse `R_real/sub/esc -> Outside`, a cross-root junction `R_real/junc_brain -> brain_dir`, a symlinked `scratch -> $HOME` (with `$HOME/.git`), and an `OSError` fault inside `_clean_resolved_path`,
   - **When** `.agents/hooks/common.py` and `.agents/hooks/policies/file_path_vcs.py` evaluate writes, `cli-server.lock`, deletions, and `resolve_repo_root`,
   - **Then** (a) regular non-reparse writes to `R_link/src/app.py` and non-reparse `R_link/cli-server.lock` return `"allow"`, (b) writes through `R_link/sub/esc/p.py`, `R_link/junc_brain/transcript.jsonl`, or uncollapsed `R_link/sub/../esc/cli-server.lock` return `"deny"`, (c) `_clean_resolved_path` returns `""` on `OSError`/`RuntimeError` resulting in `"deny"`, (d) `rm -rf` targeting `R_link` or its lexical parent returns `"deny"` via `protected_roots`, (e) `cwd` is never elevated into `allowed_root_pairs` when `workspacePaths` is non-empty, and (f) standalone or attached symlinked `scratch/` never promotes `$HOME/.git` or `$HOME/.jj` to `repo_root`.

3. **`AC-03` (Cross-Review Script & CWD Anchoring on Symlink/NTFS Junction Workspaces vs External-Junction Anti-Spoofing)**:
   - **Given** `.agents/hooks/policies/slash_worker_gates.py` evaluated for local-transcript bound `first-reviewer` and `tech-expert` with authorized `R_link -> R_real` and unauthorized external `D_evil/scripts/harness -> R_real/scripts/harness`,
   - **When** invoking `scripts/harness/{codex_worker,hermes_worker,multi_engine_review}.py review` via `R_link/scripts/harness/<script>.py --cwd R_link/sub` versus `D_evil/scripts/harness/<script>.py`, `R_link/scripts/harness/../harness/<script>.py`, an internal reparse `R_link/scripts_junc/harness/<script>.py`, or a nonexistent script path,
   - **Then** single-segment clean invocations rooted inside `authorized_root_pairs` with zero internal reparse segments below `walk_root` return `"allow"`, while external-junction paths (`D_evil/...`), raw `".."` / `%00` / ADS / drive-relative segments, internal reparse segments, and nonexistent scripts (`not os.path.lexists(cand)`) return `"deny"`.

4. **`AC-04` (`agy` CLI `v1.6.6` Argument Hardening: Non-Negative Go `--print-timeout`, Single-Dash Go Flags, `status` Exact Arity & `has_help` Scope)**:
   - **Given** `.agents/hooks/policies/shell_command.py` with `len(AGY_TWO_ARG_FLAGS) == 23`,
   - **When** evaluating write-role and read-only `agy` commands carrying `--print-timeout` / `-print-timeout`, single-dash Go flags, extra positional args or unknown flags on `server|remote-control status`, and `--help` combined with mutating subcommands,
   - **Then** (a) non-negative Go durations matching live `agy 1.6.6` (`0`, `0s`, `0ns`, `30s`, `1h30m`, `.5s`, `1.5s`, `+5s`, exact integer ns `<= (1 << 63) - 1`) return `"allow"` in write roles, (b) negative (`-0`, `-0s`, `-5`, `-1s`, `-500ms`), missing/empty, malformed (`1e5s`, `5`, `5d`), overflow (`999999999999h`), and flag-smuggling calls (`agy --print-timeout --dangerously-skip-permissions`, `agy --add-dir --dangerously-skip-permissions`) return `"deny"`, (c) single-dash mutating Go flags (`-settings`, `-remote-control`, `-hub`, `-hub-port`, `-server`, `-remote-agent`, `-dangerously-skip-permissions`) return `"force_ask"` in write roles and `"deny"` in `READ_ONLY_ROLES`, and (d) `agy server status start` / `agy remote-control status extra` return `"deny"`, unknown non-`FORCE_ASK` flags on `status` return `"force_ask"`, and `has_help` bypasses `force_ask` strictly when `len(pos) == 1`.

5. **`AC-05` (`_record_executes_spec_lock` Strict `run_command` Allowlist, `saw_spec_lock` Reset & Non-Empty Denial Diagnostics)**:
   - **Given** an active dual-anchored `UltimateMake` transcript evaluated by `.agents/hooks/policies/subagent_swarm.py` and `.agents/hooks/common.py`,
   - **When** the transcript contains `SYSTEM_MESSAGE` (`source == "SYSTEM"`), `exit_plan_mode` `<plan>` blocks, `GENERIC` reads, `read_file`/`write_file`, or pure `echo`/`rg` `run_command` lines mentioning `validate_spec_lock.py`, followed by an actual `run_command` invoking `validate_spec_lock.py` (including with trailing `# ultimate-make/skill.md`), and optionally a subsequent `USER_INPUT` re-triggering `/ultimate-make`,
   - **Then** non-`run_command` and pure echo/search records return `False` (`swarm{action:"add"}` stays `"allow"`), actual `run_command` execution of `validate_spec_lock.py` returns `True` without `# ultimate-make/skill.md` bypass (`swarm{action:"add"}` returns `"deny"`, `swarm{action:"kill"}` stays `"allow"`), a later `/ultimate-make` `USER_INPUT` resets `saw_spec_lock = False`, every non-`allow` `PreToolUse` response has a non-empty ASCII `reason` preserving `"#1890"`, and stale `v6.0`/`v1.6.4` messages in `subagent_swarm.py`, `validate_harness.py:190`, and `workspace_includes.py:693` report `v6.1`/`v1.6.6`.

6. **`AC-06` (`v1.6.5`–`v1.6.6` Static Validators: Strict RFC 8259 `import_manifest.json`, Planted `agy-node*` Hygiene, `st_reparse_tag`-Gated `0x400`, `\\?\` Normalization & Safe Stdio MCP Checks)**:
   - **Given** `scripts/harness/validators/{plugin_jsonc_auth,workspace_includes,mcp_http}.py`,
   - **When** evaluating workspace security fixtures across `validate_optional_workspace_security_files`, `validate_kernel_hygiene`, `_check_workspace_containment_no_escape`, and `validate_mcp_server_http_security`,
   - **Then** (a) optional `import_manifest.json` (root, `.antigravity-plugin/`, `.gemini-plugin/`, skipping rejected plugin dirs) rejects symlinks/junctions/raw-`0x400`/non-regular files, `> 1 MiB`, BOM/NUL/non-finite/surrogate/duplicate keys, and local path traversal while allowing `https://` provenance URLs strictly on `source`/`sourceUrl`/`repository`, (b) `validate_kernel_hygiene` rejects planted `agy-node` / `agy-node.{exe,bat,cmd,com,ps1,sh}` files under `.agents/` and direct children of repo/`scripts`/`scripts/harness`/`scripts/harness/validators` while keeping the `Terukirdo_Protocol_v6.0.md` conflict detector intact, (c) `_is_symlink_or_junction` uses `st_reparse_tag in (0, 0xA0000003, 0xA000000C)` on `< 3.12` fallback (zero OneDrive/WOF false positives) and normalizes `\\?\` prefixes, and (d) `mcp_http.py` allows `{"command": "echo"}` while rejecting control-char/non-str `command`/`args` and control-plane/loader-hijack `env` keys using `<= 64`-char redacted diagnostics.

7. **`AC-07` (`< 50.0 ms` Facade Cold-Start, `run_harness_tests.py` Deterministic LPT Scheduling & Locked `87/87` 12-Suite Green Execution)**:
   - **Given** `scripts/harness/run_harness_tests.py` (`METHOD_LPT_WEIGHT_HINTS` + `--timeout-per-test` default `45.0`, `--hard-cap 60.0`) and all `12` suites in `tests/harness/test_*.py`,
   - **When** running `python -B -X utf8 scripts/harness/run_harness_tests.py --json` with or without `.agents/state/harness_test_timings.json`,
   - **Then** `exit_code == 0`, `status == "passed"`, `total == 87`, `passed == 87`, `failed == 0`, `timed_out == 0`, `discovery_errors == 0`, `wall_ms < 60000.0` (target `< 45000.0`), Phase 2 solo latency confirms `pre_tool_use_policy.py` and `validate_harness.py` `exec_module` medians `< 50.0 ms` and warm `PreToolUse` P50 `< 500.0 ms`, `0` `__pycache__`/`.pyc` artifacts exist, and all `87` baseline assertions remain unweakened.

8. **`AC-08` (Unified `v6.1` × `v1.6.6` SSOT Byte Budgets, `/swarm` Protocol Docs, Personas, `skills_meta.json`, Zero-BOM / Zero-URI / 100%-Stdlib Hygiene & `0-Diff` Protection)**:
   - **Given** all `32` documentation, skill, persona, index, and ledger files in `EC-03` plus all ADR-05 protected files,
   - **When** running `python -B -X utf8 scripts/harness/validate_harness.py --strict`, `skill_indexer.py --check`, `test_contract_schemas_and_docs.py`, `git diff --name-only HEAD`, and `git diff --check`,
   - **Then** `validate_harness.py --strict` exits `0`, `AGENTS.md <= 16,800 B` (`## Final Control` and `APPROVED FOR COMMIT ONLY` offsets `< 14,000 B`), `.agents/rules/safety.md <= 16,000 B`, `.agents/skills/terukirdo-roles/SKILL.md` `body_lstrip < 24,000 B`, slash-skill YAML frontmatters are `0-diff` (`390 B` / `385 B <= 450 B`), `Terukirdo_Protocol_v6.1.md:193` and `multi-engine-dispatch.md:90` report `23` active slugs, `ultimate-make` and `multi-agent-conference` document `v1.6.6` `swarm_wait` optional `since` omission and `v1.6.5` unquoted `@mention` board warnings while retaining `"9 seats (5 native + 4 guest)"`, `skills_meta.json` indexes `20` skills cleanly, `README.md` displays `Harness_Tests-87_Passed`, `0` UTF-8 BOMs and `0` local three-slash `file:` URIs exist, `100%` stdlib AST check passes, `.terkirdo_pre_cache.md` is absent, all ADR-05 protected files retain `0-diff`, and `git diff --check` exits `0`.

---

## 7. Execution Cards

### Card 1: `EC-01` — PreToolUse Runtime Security Kernel & `common.py` Reparse Ceiling
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Dependencies**: None *(parallel with `EC-02`)*
- **Allowed Files (`6` Files)**:
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/policies/file_path_vcs.py`
  - `.agents/hooks/policies/shell_command.py`
  - `.agents/hooks/policies/slash_worker_gates.py`
  - `.agents/hooks/policies/subagent_swarm.py`
- **Forbidden Files**: All `EC-02`/`EC-03`/`EC-04` files, `.agents/hooks/policies/_shared.py`, `.agents/hooks/{post_tool_use_review,stop_quality_gate}.py`, `.agents/hooks.json`, `tests/harness/*`.
- **Completion Verification**: `py_compile` exit `0`, `len(pre_tool_use_policy.__all__) == 184`, `0` direct `respond_json` in facade, `0` banned AST symbols in `policies/*.py`, `len(AGY_TWO_ARG_FLAGS) == 23`, cold `exec_module < 50.0 ms`, `0` `__pycache__`.

### Card 2: `EC-02` — Static Harness Validator Kernel (`v1.6.5`–`v1.6.6` Constants & Hardening)
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Dependencies**: None *(parallel with `EC-01`)*
- **Allowed Files (`5` Files)**:
  - `scripts/harness/validate_harness.py`
  - `scripts/harness/validators/catalog_roles.py`
  - `scripts/harness/validators/workspace_includes.py`
  - `scripts/harness/validators/plugin_jsonc_auth.py`
  - `scripts/harness/validators/mcp_http.py`
- **Forbidden Files**: All `EC-01`/`EC-03`/`EC-04` files, `scripts/harness/{sync_harness,codex_worker,hermes_worker,multi_engine_review,multi_engine_telemetry,run_harness_tests}.py`, `tests/harness/*`.
- **Completion Verification**: `py_compile` exit `0`, `len(validate_harness.__all__) == 145`, `validate_harness.py --strict` exit `0`, cold `exec_module < 50.0 ms`, `100%` stdlib AST, `0` `__pycache__`.

### Card 3: `EC-03` — Unified `v6.1` × `v1.6.6` SSOT, Skills, 7 Personas, Dispatch Docs & Ledgers Sync
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Operational Verification Level**: `L2 — Integration`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Dependencies**: `EC-01`, `EC-02`
- **Allowed Files (`32` Files)**:
  - `AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.1.md`, `README.md`
  - `docs/harness/multi-engine-dispatch.md`, `docs/harness/skills-manual.md`, `docs/harness/README.md`, `docs/harness/event-map.md`
  - `.agents/skills/ultimate-make/SKILL.md`, `.agents/skills/multi-agent-conference/SKILL.md`, `.agents/skills/terukirdo-roles/SKILL.md`, `.agents/skills/agent-legion/SKILL.md`, `.agents/skills/cluedoc/SKILL.md`, `.agents/skills/self-evolution/SKILL.md`
  - `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`, `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `.agents/skills/terukirdo-roles/personas/agy-worker.md`, `.agents/skills/terukirdo-roles/personas/legion-worker.md`, `.agents/skills/terukirdo-roles/personas/legion-commander.md`, `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md`, `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md`, `.agents/skills/terukirdo-roles/personas/universal-final-controller.md`, `.agents/skills/terukirdo-roles/personas/final-approach-control.md`
  - `docs/harness/slash-skills/codex/SKILL.md` *(body only)*, `docs/harness/slash-skills/hermes/SKILL.md` *(body only)*
  - `agents/README.md`, `reference/ai-performance-cards.md`, `reference/cross-ai-collaboration-guide.md`
  - `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`
- **Forbidden Files**: All `EC-01`/`EC-02`/`EC-04` files, `.agents/skills/terukirdo-roles/personas/{first-reviewer,tech-expert}.md`, `docs/Terukirdo_memory.txt`, `docs/archive/**`, YAML frontmatters of `docs/harness/slash-skills/{codex,hermes}/SKILL.md`.
- **Completion Verification**: `AGENTS.md <= 16,800 B` (anchors `< 14,000 B`), `safety.md <= 16,000 B`, `terukirdo-roles/SKILL.md` `body_lstrip < 24,000 B`, slash-skill frontmatters `0-diff`, `skill_indexer.py --build` & `--check` (`20` skills, exit `0`), `validate_harness.py --strict` exit `0`, `0` BOM, `0` local three-slash `file:` URIs.

### Card 4: `EC-04` — Runner LPT Tuning & 12-Suite Additive Regression Verification
- **Target Skill**: `.agents/skills/verify-change/SKILL.md`
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Dependencies**: `EC-01`, `EC-02`, `EC-03`
- **Allowed Files (`6` Files)**:
  - `scripts/harness/run_harness_tests.py`
  - `tests/harness/test_catalog_and_plugin_security.py`
  - `tests/harness/test_pre_tool_security.py`
  - `tests/harness/test_cross_review_gate.py`
  - `tests/harness/test_facade_and_latency.py`
  - `tests/harness/test_contract_schemas_and_docs.py`
- **Forbidden Files**: All `EC-01`/`EC-02`/`EC-03` files and the `7` untouched domain test suites (`test_codex_worker.py`, `test_hermes_worker_and_coral.py`, `test_sync_harness.py`, `test_legion_orchestration.py`, `test_multi_engine_review_and_guest.py`, `test_test_runner.py`, `test_post_and_stop_hooks.py`).
- **Baseline Test Integrity Rule**: Strictly additive assertions consolidated inside existing test methods (`discovered_total == 87`, `0` deleted/commented/weakened assertions, Windows `mklink /J` tests asserted without skipping).
- **Completion Verification**: `python -B -X utf8 scripts/harness/validate_harness.py --strict` exit `0`, `python -B -X utf8 scripts/harness/run_harness_tests.py --json` exit `0` (`status == "passed"`, `87/87` PASS, `wall_ms < 60000.0`), `0` `__pycache__`, `git diff --check` exit `0`.
