# Frozen Specification: Antigravity CLI v1.6.0–v1.6.1 (`Gemini Helium` 23-Slug Catalog, Inline Env/Daemon Guards, Portable Hooks & 2-Stage Zero-Drift Alignment)

- **Spec ID**: `SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT`
- **Lifecycle Status**: `LOCKED` (Pending Master Phase 5 Execution Approval)
- **Date**: `2026-12-20`
- **Branch / Baseline HEAD**: `20261215a` (`2945ea7972b96bd0640d3da009d053bed902ccc0`)
- **Research Bundle**: `docs/research/20261220_cli_v161_helium_alignment.md`
- **Master Decision Binding**:
  - `확정 결정: 1-A` — Adopt `AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` (`23` live slugs: `+4` `gemini-helium-{low,medium,high,xhigh}`, `-1` retired `gemini-pro-orchestrator-argon`), preserve `V1512..V1532` historical constants, promote parent `Model="inherit"` to the **6-Mode Spine (`Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5`)**, and migrate active skill/persona/dispatch rosters away from `gemini-pro-orchestrator-argon` while retaining the 5 test-pinned historical ledger entries.
  - `확정 결정: 2-A` — Execute a **2-Stage Clean Evolution** achieving `100%` green `unittest discover` (`148/148` at Stage-1 `HEAD`, `156/156` at Stage-2) and adding `.agents/skills.json` downstream delta-merge (`sync_skills_json`) to `scripts/harness/sync_harness.py`.
  - `확정 결정: 3-A` — Harden `.agents/hooks/pre_tool_use_policy.py` with `v1.6.1` inline execution-hijacking environment variables (`15` unambiguous + `4` export/command-prefix `{HG, DIFF, MERGE, PWD}` with `0%` false positives on standalone shell locals/reads) and `v1.6.0` `agy server` / `--hub` / `remote-control` / trailing-flag isolation.
  - `확정 결정: 4-A` — Harden `scripts/harness/validate_harness.py` with Windows NTFS junction (`os.path.isjunction`) + intermediate symlink containment checks across `.agents/hooks.json`, `.agents/skills.json`, `.agents/rules/*.md`, `AGENTS.md`, `docs/harness/slash-skills/codex/SKILL.md`, workspace `mcp_config.json`/`mcp.json`, and `cli-server.lock`, plus Agent Plugins `1.1.0` portable `UserPromptSubmit` local-script validation.
  - `확정 결정: 5-A` — Losslessly compact duplicate prose in `AGENTS.md` (`<= 19,200` B, anchors `< 14,000` B, all `66` pinned tokens preserved) and `.agents/rules/safety.md` (`<= 21,500` B, all `21` pinned tokens preserved) while syncing `v1.6.0`–`v1.6.1` invariants across `Terukirdo_Protocol_v6.0.md`, `docs/harness/*`, `README.md`, `reference/*`, skills, and all `9` `personas/*.md`.
  - `확정 결정: Mode 2` — 4-Scout + 5-Persona Heterologous Live 23-Slug Pinned Swarm (`#25`–`#49`, all `9` planning workers terminated via `swarm(action="kill")`, `active_swarm_workers == 0`).

---

## 1. Problem Definition

Local Antigravity CLI upgraded across two releases from the repository's `v1.5.32` baseline to **`v1.6.1`** (`v1.5.32` -> `v1.6.0` -> `v1.6.1`), creating four concrete harness alignment gaps:
1. **Model Catalog & Legacy Live-RPC Drift (`20` -> `23` Slugs)**: Live `agy models` added `4` `Gemini Helium` slugs (`gemini-helium-{low,medium,high,xhigh}`) and retired `gemini-pro-orchestrator-argon`, causing `7` historical live-RPC tests (`test_cli_v1512`..`test_cli_v1532`) to fail when querying live `agy 1.6.1`, while active skill/persona docs still reference `gemini-pro-orchestrator-argon`.
2. **Downstream `/codex` Registration Sync Gap**: `scripts/harness/sync_harness.py` mirrors `docs/harness/slash-skills/codex/SKILL.md` via `KERNEL_MIRROR_DIRS["docs/harness"]` but does not propagate `.agents/skills.json` (`{"entries": [{"path": "docs/harness/slash-skills"}]}`) to downstream repositories, and `tests/harness/test_helium_codex_worker.py` pins `discovered_total == 148` statically.
3. **`v1.6.0`–`v1.6.1` Hook & Static-Validator Security Gap**: `agy 1.6.1` hardened command-permission rules for `15+4` inline Mercurial/Perforce/Python/Bazel/Java/`curl` environment variables, added portable Agent Plugins `1.1.0` `hooks.json` (`UserPromptSubmit`), added `agy server` / `--hub` / `--hub-port` (`4400`) / `agy agentview` surfaces, and confined config files and `cli-server.lock` against symlink and Windows NTFS reparse-point escapes (`os.path.isjunction`). `.agents/hooks/pre_tool_use_policy.py` and `scripts/harness/validate_harness.py` must enforce matching guarantees without breaking `v1.6.0` non-interactive subagents (`60s` permission timeout).
4. **SSOT Byte & Customization Token Budget Pressure**: `AGENTS.md` (`19,179 / 19,200` B) and `.agents/rules/safety.md` (`21,457 / 21,500` B) sit within `21` B and `43` B of their hard ceilings (`80.4%–94.6%` of the combined workspace+global `20,000`-token customization budget), requiring lossless compaction of unpinned duplicate prose before adding `v1.6.0`–`v1.6.1` invariants.

---

## 2. Research & Global Benchmark

Synthesized from `docs/research/20261220_cli_v161_helium_alignment.md` (`28` verified HTTP 200 `https://` primary citations across `rfc-v161` `#29`, `cve-v161` `#30`, `oss-v161` `#31`, `bench-v161` `#32`):
- **Standards & Upstream Specs**: IETF RFC 8089 (`file://` URI scheme & balanced-parentheses normalization in `v1.6.1`), IETF RFC 9457 (Problem Details), W3C CSP Level 3 (`img-src` on `--hub`), Agent Plugins `1.1.0` `hooks.schema.json` (`UserPromptSubmit`), OSC 9;4 & OSC 7501 terminal status protocols, CPython (`PYTHONEXECUTABLE`, `PYTHONBREAKPOINT`, `PYTHONUSERBASE`, `sys.dont_write_bytecode`), Git (`GIT_CONFIG_PARAMETERS`, `GIT_CONFIG_COUNT`, `CVE-2022-24765`, `CVE-2023-29007`), Mercurial (`HGMERGE`, `HG`, `HGEDITOR`, `HGRCPATH`, `CHGHG`), Perforce (`P4MERGE`, `P4EDITOR`, `P4PAGER`, `P4CONFIG`, `P4DIFF`, `PWD`), Bazel (`RUNFILES_DIR`, `RUNFILES_MANIFEST_FILE`, `JAVABIN`, `JVM_FLAGS`), and `curl` (`CURL_HOME`).
- **Empirical Baselines**:
  - `pre_tool_use_policy.py` subprocess P50 = `151.46` ms / P95 = `170.16` ms (`24.69` ms in `common.resolve_repo_root` `git rev-parse --show-toplevel`, enforcing Git `CVE-2022-24765` `safe.directory` ownership).
  - `v1.6.1` `read_file` default omission of `<line>: ` prefixes reduces payload bytes by `9.87%` (`~16.69%` BPE tokens across `8` representative harness files).
  - Complete `66`-token (`AGENTS.md`) and `21`-token (`safety.md`) pinned-assertion audit across all `24` existing test files, identifying `~900–1,400` B (`AGENTS.md`) and `~2,800+` B (`safety.md`) of zero-pin duplicate prose.

---

## 3. Architecture & Conference Decisions

All `5` Phase 3 personas (`ux-v161` `#38/#49`, `impl-v161` `#39/#44`, `qa-v161` `#40/#48`, `arch-v161` `#41/#47`, `red-v161` `#42/#45`) reached **5/5 unanimous consensus** on `ADR-01`..`ADR-05`:

### ADR-01: 2-Stage Commit Partition (`2-A`), Line-Pin Preservation & `sync_skills_json`
- **Context**: `9` existing test suites assert `git diff --name-only HEAD == []` on `scripts/harness/sync_harness.py`, `.agents/hooks.json`, historical test files, and `9` `.agents/skills/terukirdo-roles/personas/*.md` (`test_helium_codex_worker.py:L1771–1776`), while `test_cli_v1529:L1135` pins `v1523_lines[1043]` and `test_cli_v1530:L1146,1149` pin `v1529_lines[1145],[1148]`.
- **Decision**:
  1. **Stage-1 Preparatory Compatibility Milestone (`CARD-V161-01`, `148/148` green)**:
     - Add `GEMINI_CLI_HELIUM_MODELS` (`4`), `AGY_CLI_V160_*` and `AGY_CLI_V161_*` (`17` Gemini + `6` External = `23` live; `8` retired = `V1532` retired `|` `{"gemini-pro-orchestrator-argon"}`) to `scripts/harness/validate_harness.py` without modifying any `GEMINI_CLI_V1512_*` or `AGY_CLI_V1516..V1532_*` constant.
     - Add `"skills.json"` to `AGENTS_ROOT_PRESERVED_FILES` (NOT `OVERWRITE_FILES`) and implement `sync_skills_json(source_root, target_root, previous_manifest, stats)` in Step 5 of `scripts/harness/sync_harness.py`, enforcing parent-chain `is_symlink()` + `os.path.isjunction()` + `resolve().relative_to(target_root.resolve())` containment, validating downstream custom entries against workspace-containment rules, deduplicating `entries` by case-insensitive normalized POSIX `path`, and writing byte-exact master bytes when no custom downstream entries exist (`0` drift on Run 2).
     - Version-gate the `7` legacy live-`agy models` RPC assertions (`ver_tuple >= (1, 6, 0)` -> `AGY_CLI_V161_CATALOG_MODELS` / `AGY_CLI_V161_GEMINI_MODELS`; `< (1, 6, 0)` -> original `AGY_CLI_V15xx_*`), preserving **exact `0` net line delta** in `test_cli_v1523_sdk_alignment.py` (`< L1044`) and `test_cli_v1529_sdk_alignment.py` (`< L1146`) via same-line import appends and 5-for-5 replacement.
     - Generalize `tests/harness/test_helium_codex_worker.py` `test_10` (`L1850–1852`) from `assertEqual(discovered_total, 148)` to `assertGreaterEqual(discovered_total, 148)` and `f"Harness_Tests-{discovered_total}_Passed"`.
     - Update all `9` `.agents/skills/terukirdo-roles/personas/*.md` to the `v1.6.1` **6-Mode Spine** (`Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5`, replacing active `gemini-pro-orchestrator-argon` references).
     - Verify Stage-1 `148/148` (`0` failures) in an ephemeral temporary Git clone commit (`#42` F6) before Master's Stage-1 commit checkpoint, then re-verify `148/148` at Stage-1 `HEAD`.
  2. **Stage-2 Main `v1.6.1` Evolution (`CARD-V161-02` & `CARD-V161-03`, `156/156` green)**: Execute hook, validator, SSOT compaction, documentation, and `tests/harness/test_cli_v161_helium_alignment.py` (`+8` tests) with **`0-diff` vs Stage-1 `HEAD`** on `sync_harness.py`, `.agents/hooks.json`, all `24` baseline test files, and all `9` `personas/*.md`.

### ADR-02: `PreToolUse` `15+4` Inline Execution-Hijack Env Guard (`0%` False-Positive Export Rule)
- **Decision**:
  - Add `15` unambiguous variable names (case-insensitive: `deny` in `READ_ONLY_ROLES`, `force_ask` in write roles) to `EXEC_HIJACK_ENV_NAMES`: `HGMERGE`, `HGEDITOR`, `HGRCPATH`, `CHGHG`, `P4MERGE`, `P4EDITOR`, `P4PAGER`, `P4CONFIG`, `P4DIFF`, `PYTHONEXECUTABLE`, `RUNFILES_DIR`, `RUNFILES_MANIFEST_FILE`, `JAVABIN`, `JVM_FLAGS`, `CURL_HOME` (never bare prefix `P4`).
  - Gate `AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES = frozenset({"HG", "DIFF", "MERGE", "PWD"})` **case-insensitively** (`#42` F1 Windows env case-insensitivity) **if and only if** `has_assignment=True` AND the assignment is exported or propagated to a command: (a) inline command prefix (`VAR=val cmd`), (b) `env` wrapper (`env VAR=val ...`), (c) `export VAR=val` or `declare -x VAR=val`, (d) PowerShell `$env:VAR = ...` or `[Environment]::SetEnvironmentVariable(...)`, (e) `cmd` `set VAR=val` / `setx VAR val`, or (f) standalone shell assignment (`VAR=val`) combined in the same command line with `set -a`, `set -o allexport`, or bare `export VAR` / `declare -x VAR` (`#45` bypass closure).
  - Pure standalone POSIX shell-local assignments (`hg=1`, `diff=0`, `merge=main`, `pwd=$(pwd)` with no trailing command and no `export`/`allexport`), bare `export PWD` (without prior assignment in the command), `unset PWD`, `$PWD`/`${PWD}`/`$env:PWD` reads, and `diff`/`pwd` commands remain `ALLOW` across all roles.

### ADR-03: `agy` Daemon/Hub/Remote-Control Matrix & `check_file_write` Non-Interactive Safety
- **Decision**:
  - **`READ_ONLY_ROLES`**: Enforce a strict `agy` flag allowlist (`--json`, `--strict`, `--status`, `--output-format`, `--no-server`, `-h`, `--help`, `-v`, `-V`, `--version`, including `=value` on `--output-format`) across allowed read subcommands (`version`, `help`, `models`, `usage`, `changelog`, `conversations list`, `plugin validate`, `login --status`, `acp --help`, `server status`, `remote-control status`), blocking all trailing-flag smuggling (`agy models --hub`, `agy usage --remote-control`, `agy models --print x`, `agy models --dangerously-skip-permissions`) and mutating subcommands with `deny`.
  - **Write Roles (`agy-worker`, `legion-worker`)**: Perform a non-positional token scan (`#42` F2, consuming value args of `--hub-port`, `--settings`, `--model`, `--effort`, `--conversation`, `--add-dir`) to return `force_ask` on `agy server (start|stop|restart|run)`, `agy remote-control (start|stop|pair|unpair)`, `agy mic-serve`, `agy install`, `agy update`, `agy conversations clean`, and flags `--hub`, `--hub-port`, `--server`, `--remote-control`, `--remote-agent`, `--dangerously-skip-permissions` (`=value` inclusive). Keep `agy -p` / `--print` as `READ_ONLY_ROLES` `deny` only (`allow` in write roles per `#49` so write-role skills never stall on `60s` non-interactive prompts), and keep `agy server status`, `agy remote-control status`, `agy models`, `agy usage`, `agy plugin validate`, `agy changelog` `allow`.
  - **`check_file_write`**: Do **not** put `.agents/hooks*` or `.agents/skills.json` under `force_ask` (`#39/#41/#42` F3). Add `auth.json` and `remote_auth.json` to sensitive `force_ask` basenames (with secret-content `deny` parity) and hard-`deny` writes to `cli-server.lock` when any path component is a symlink/junction or existing non-regular file.

### ADR-04: Preserve `.agents/hooks/common.py` at `0-diff` (`CVE-2022-24765` Ownership Safety)
- **Decision**: Keep `.agents/hooks/common.py` completely unmodified (`0-diff`). `git -c core.fsmonitor=false rev-parse --show-toplevel` (`~24.7` ms) preserves Git's `CVE-2022-24765` `safe.directory` ownership barrier (preventing a planted ancestor `.git` from widening `repo_root` when `workspacePaths` is empty) and preserves colocated `.git + .jj` root resolution (`test_cli_v1530:L611–620`).

### ADR-05: `validate_harness.py` NTFS Junction Containment, Scoped `UserPromptSubmit` & `5-A` Compaction
- **Decision**:
  - Add `"UserPromptSubmit"` to `FLAT_HOOK_EVENTS` in `scripts/harness/validate_harness.py`, and enforce `require_local_script=True` (must resolve to an existing workspace-contained `.agents/hooks/*` script; inline shell/interpreter `-c`/`-Command`/`-enc`/`-e` rejected) specifically on `UserPromptSubmit` so existing third-party `PreToolUse` fixtures (`"echo custom-lint"` in `test_delta_sync_custom_preservation:L358`, `test_cli_v1530:L843`, `test_cli_v1532:L914`) continue validating to `[]`.
  - Add `_is_symlink_or_junction(p)` (`p.is_symlink() or (hasattr(os.path, "isjunction") and os.path.isjunction(p))`) and `_check_workspace_containment_no_escape(path, resolved_base)` checking every path segment from `resolved_base` down to leaf across `.agents/hooks.json`, `.agents/skills.json` (+ its entry targets), `.agents/rules/*.md`, `AGENTS.md`, `docs/harness/slash-skills/codex/SKILL.md`, optional workspace `mcp_config.json`/`mcp.json`, and optional workspace `cli-server.lock` (must not be symlink/junction/non-regular).
  - Compact unpinned duplicate prose above `## Final Control` in `AGENTS.md` (`<= 18,900` B, anchors `< 13,800` B, all `66` pinned substrings intact) and in `.agents/rules/safety.md` (`<= 20,200` B, all `21` pinned substrings intact) before appending `v1.6.0`–`v1.6.1` rules. Preserve `"gemini-pro-orchestrator-argon"` in the 5 `test_cli_v1512`-pinned files as an explicit retired (`v1.6.0+`) ledger entry (+ `"Gemini 4 Argon"` at `multi-agent-conference/SKILL.md:34`) while migrating all 13 active roster files to live slugs.

---

## 4. Boundaries (Scope)

### 4.1 In-Scope
1. **Stage-1 Compatibility Files (`CARD-V161-01`)**: `scripts/harness/validate_harness.py` (`AGY_CLI_V160_*`/`V161_*` constants), `scripts/harness/sync_harness.py` (`sync_skills_json`), `7` legacy `tests/harness/test_cli_v15{12,16,20,23,29,30,32}_*.py` live-RPC version gates (`0` net line delta in `v1523`/`v1529`), `tests/harness/test_helium_codex_worker.py` (`test_10` `>= 148` dynamic badge), and `9` `.agents/skills/terukirdo-roles/personas/*.md` (`v1.6.1` 6-Mode Spine).
2. **Stage-2 Hook, Validator, SSOT & Suite Files (`CARD-V161-02` & `CARD-V161-03`)**: `.agents/hooks/pre_tool_use_policy.py`, `scripts/harness/validate_harness.py`, `AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `docs/harness/{multi-engine-dispatch,event-map,README}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `.agents/skills/{terukirdo-roles,agent-legion,ultimate-make,multi-agent-conference}/SKILL.md`, `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`, `docs/harness/slash-skills/codex/SKILL.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`, and `tests/harness/test_cli_v161_helium_alignment.py` (`8` tests -> `156` total).

### 4.2 Out-of-Scope
1. Modifying `.agents/hooks/common.py`, `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, or `scripts/harness/codex_worker.py`.
2. Adding a 21st directory under `.agents/skills/` (must remain exact `20` directories) or introducing third-party Python dependencies (`100%` Python stdlib only).
3. Modifying pre-existing unstaged `.terkirdo_pre_cache.md` or historical `docs/archive/**` files.

---

## 5. Data & Deterministic State Machine

| State | Entry Condition | Deterministic Action / Check | Next State | Exit / Wire Contract |
|---|---|---|---|---|
| `S0_STAGE1_COMPAT` | Baseline `HEAD` (`2945ea7`, `148` tests, `7` legacy live-RPC fails on `agy 1.6.1`) | Apply `CARD-V161-01`; run `validate_harness.py --strict`, 7 patched live-RPC tests, `test_delta_sync_custom_preservation`, and full `148/148` suite in ephemeral tmp-repo commit | `S1_STAGE1_COMMIT_GATE` (`0` fails) or `S_REWORK` | `exit_code == 0` (`148/148` in tmp-repo commit); `v1523`/`v1529` `0` line delta verified |
| `S1_STAGE1_COMMIT_GATE` | Master approves Stage-1 commit (`APPROVED FOR COMMIT ONLY` verified) | Commit Stage-1 (`CARD-V161-01` files only; `.terkirdo_pre_cache.md` unstaged); run `unittest discover` on live repo | `S2_STAGE2_HOOK_VALIDATOR` | `git diff HEAD == []` on all `24` baseline tests, `sync_harness.py`, `hooks.json`, `9` personas; `148/148 PASS` |
| `S2_STAGE2_HOOK_VALIDATOR` | Stage-1 `HEAD` clean (`148/148 PASS`) | Apply `CARD-V161-02` (`pre_tool_use_policy.py` `15+4` env + `agy` daemon/flag guards + `auth.json`/`cli-server.lock`; `validate_harness.py` junction + `UserPromptSubmit`) | `S3_STAGE2_SSOT_TESTS` or `S_REWORK` | `respond_pre_tool_decision` `exit 0` ASCII JSON (`0` direct `respond_json`); `validate_harness.py --strict` `exit 0` |
| `S3_STAGE2_SSOT_TESTS` | `CARD-V161-02` green | Apply `CARD-V161-03` (`5-A` lossless compaction of `AGENTS.md`/`safety.md`, `v1.6.1` docs, `test_cli_v161_helium_alignment.py` `+8` tests -> `156` total) | `S4_CROSS_MODEL_REVIEW` or `S_REWORK` | `AGENTS.md <= 19,200` B (anchors `< 14,000` B); `safety.md <= 21,500` B; `156/156 PASS` |
| `S4_CROSS_MODEL_REVIEW` | `156/156` tests green & `0-diff` vs Stage-1 `HEAD` on protected baseline paths | `First Reviewer` (`pro`) + `Tech Expert` (`pro`) audit -> `UFC` (`flash`) -> `Final Approach Control` (`flash`) | `S5_READY_FOR_COMMIT` (`APPROVED FOR COMMIT ONLY`) or `S_REWORK` (max `3` rounds) | `0` open `P1`/`P2` findings; `0` `.agents/hooks/__pycache__`; `git diff --check` `exit 0` |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-01 (23-Slug `Gemini Helium` Catalog & Historical Parity)**:
   - **Given** `scripts/harness/validate_harness.py` and an active `agy 1.6.1` CLI installation,
   - **When** `AGY_CLI_V160_CATALOG_MODELS`, `AGY_CLI_V161_CATALOG_MODELS`, and `agy models` are evaluated,
   - **Then** both sets equal the exact `23` live slugs (`17` Gemini including `gemini-helium-{low,medium,high,xhigh}` + `6` Claude 5.5), are disjoint from the `8`-slug `AGY_CLI_V161_RETIRED_STANDALONE_SLUGS` (containing `gemini-pro-orchestrator-argon`), and all `GEMINI_CLI_V1512_*` and `AGY_CLI_V1516..V1532_*` static sets remain 100% unchanged.

2. **AC-02 (Stage-1 Legacy Live-RPC Compatibility & Zero Net Line-Delta Preservation)**:
   - **Given** the `7` historical `test_cli_v1512..v1532` live-`agy models` RPC test methods running on `agy >= 1.6.0`,
   - **When** `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"` runs after Stage-1 commit,
   - **Then** all `148` baseline tests pass with `exit_code == 0`, `v1523_lines[1043]` and `v1529_lines[1145],[1148]` match their exact pinned strings (`0` net line delta), and `test_helium_codex_worker.py` validates `discovered_total >= 148` with dynamic `Harness_Tests-{discovered_total}_Passed`.

3. **AC-03 (`sync_skills_json` Downstream Propagation, Custom-Entry Merge & Junction Defense)**:
   - **Given** a downstream repository synced via `scripts/harness/sync_harness.py`,
   - **When** a two-pass `sync_harness` run executes (with or without downstream custom `.agents/skills.json` entries, traversal `../` entries, or NTFS junction `.agents` escapes),
   - **Then** Run 1 writes `.agents/skills.json` preserving valid downstream custom entries deduplicated by case-insensitive normalized POSIX `path`, rejects `../`/absolute/escaping-junction paths, passes `validate_harness(strict=True)` on the target repo, and Run 2 reports `stats["updated"] == []` (`0` drift).

4. **AC-04 (`PreToolUse` `15+4` Inline Execution-Hijack Env Matrix & `0%` False-Positive Guarantee)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py` evaluating shell commands across `READ_ONLY_ROLES` and write roles,
   - **When** any of the `15` unambiguous variables (`HGMERGE`, `HGEDITOR`, `HGRCPATH`, `CHGHG`, `P4MERGE`, `P4EDITOR`, `P4PAGER`, `P4CONFIG`, `P4DIFF`, `PYTHONEXECUTABLE`, `RUNFILES_DIR`, `RUNFILES_MANIFEST_FILE`, `JAVABIN`, `JVM_FLAGS`, `CURL_HOME`) or exported/command-prefixed `{HG, DIFF, MERGE, PWD}` (case-insensitive, including `$env:hg=...`, `hg=/x hg pull`, `export PWD=/x`, `HG=/x; export HG; hg pull`, `set -a; HG=/x; hg pull`) is assigned, versus benign commands (`hg=1`, `pwd=$(pwd)`, `export PWD`, `echo $PWD`, `$env:PWD`, `P4PORT=1666 p4 info`, `git diff`, `diff -u a b`),
   - **Then** hijack assignments return explicit `{"decision": "deny"}` in `READ_ONLY_ROLES` and `{"decision": "force_ask"}` in write roles (`0` direct `respond_json` calls), while all benign commands return `{"decision": "allow"}`.

5. **AC-05 (`agy` Daemon/Hub/Remote-Control & Trailing-Flag Smuggling Guard)**:
   - **Given** `run_command` invocations of `agy` across `READ_ONLY_ROLES` and write roles,
   - **When** `READ_ONLY_ROLES` invoke trailing-flag smuggling (`agy models --hub`, `agy usage --remote-control`, `agy models --print x`, `agy models --dangerously-skip-permissions`) or mutating subcommands, or write roles invoke `agy server (start|stop|restart|run)`, `agy --hub-port 4400 server start`, `agy remote-control (start|stop|pair|unpair)`, `agy --hub`, `agy --server`, `agy --remote-control`, `agy --remote-agent`, `agy --dangerously-skip-permissions`, `agy mic-serve`, `agy install`, or `agy update`,
   - **Then** `READ_ONLY_ROLES` receive `{"decision": "deny"}`, write roles receive `{"decision": "force_ask"}` (while `agy -p` remains write-role `allow` and RO `deny`), and `agy server status`, `agy remote-control status`, `agy models`, `agy usage`, `agy plugin validate . --strict --json`, and `agy changelog` return `{"decision": "allow"}` in both roles.

6. **AC-06 (`validate_harness.py` NTFS Junction Containment & Scoped `UserPromptSubmit` Validation)**:
   - **Given** `scripts/harness/validate_harness.py` running in `--strict` mode and against synthetic temp workspaces,
   - **When** `.agents/hooks.json` contains a `UserPromptSubmit` entry or any monitored harness file (`.agents/hooks.json`, `.agents/skills.json`, `.agents/rules/*.md`, `AGENTS.md`, `docs/harness/slash-skills/codex/SKILL.md`, `mcp_config.json`, `mcp.json`, `cli-server.lock`) traverses a symlink or Windows NTFS junction (`os.path.isjunction`) outside workspace root,
   - **Then** `UserPromptSubmit` entries pointing to existing workspace-contained `.agents/hooks/*` scripts pass while inline shell/external commands fail (leaving third-party `PreToolUse` `"echo custom-lint"` fixtures passing), and every escaping symlink/junction or non-regular `cli-server.lock` returns a deterministic validation error.

7. **AC-07 (`5-A` Lossless SSOT Byte Compaction, `66+21` Pinned Tokens & `argon` Boundary)**:
   - **Given** the updated `AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `docs/harness/*`, `reference/*`, skills, and `9` `personas/*.md`,
   - **When** byte sizes, anchor offsets, pinned substrings, and `gemini-pro-orchestrator-argon` occurrences are audited,
   - **Then** `AGENTS.md` is `<= 19,200` B (`## Final Control` and `APPROVED FOR COMMIT ONLY` `< 14,000` B, zero BOM, zero `<!--`, zero three-slash `file:` URIs, all `66` pinned substrings + `v1.6.1` + `gemini-helium-xhigh` present), `.agents/rules/safety.md` is `<= 21,500` B (all `21` pinned substrings + `v1.6.1` present), and `"gemini-pro-orchestrator-argon"` appears zero times in active skill/persona/dispatch rosters (`ultimate-make`, `multi-agent-conference`, `agent-legion`, `terukirdo-roles`, `9` `personas/*.md`, `docs/harness/multi-engine-dispatch.md`) while remaining preserved in the `5` `test_cli_v1512`-pinned historical ledger files.

8. **AC-08 (Full `156/156` Suite Green, `common.py` & Stage-2 Protected `0-diff`, and Bytecode Hygiene)**:
   - **Given** Stage-2 completion on top of Stage-1 `HEAD`,
   - **When** `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"` and `git diff --name-only HEAD` are executed,
   - **Then** all `156` discovered tests (`25` test files) pass with `exit_code == 0`, `README.md` contains `Harness_Tests-156_Passed`, `.agents/hooks/common.py`, `scripts/harness/sync_harness.py`, `.agents/hooks.json`, all `24` baseline test files, and all `9` `personas/*.md` have `0-diff` against Stage-1 `HEAD`, `.terkirdo_pre_cache.md` remains unstaged, and `.agents/hooks/__pycache__` does not exist.

---

## 7. Execution Cards

### `CARD-V161-01` (Stage-1 Preparatory Compatibility & `sync_skills_json` Milestone — `target_skill`: `implement-feature`)
- **Authorized Baseline Compatibility Scope (Explicit Master `2-A` Authorization)**:
  - `scripts/harness/validate_harness.py` (`GEMINI_CLI_HELIUM_MODELS`, `AGY_CLI_V160_*`, `AGY_CLI_V161_*` constants only)
  - `scripts/harness/sync_harness.py` (`AGENTS_ROOT_PRESERVED_FILES` + `sync_skills_json` with parent-chain symlink/junction containment and case-insensitive POSIX path deduplication)
  - `tests/harness/test_cli_v1512_neon_alignment.py`, `tests/harness/test_cli_v1516_v58_alignment.py`, `tests/harness/test_cli_v1520_sdk_alignment.py`, `tests/harness/test_cli_v1523_sdk_alignment.py` (`0` net line delta `< L1044`), `tests/harness/test_cli_v1529_sdk_alignment.py` (`0` net line delta `< L1146`), `tests/harness/test_cli_v1530_sdk_alignment.py`, `tests/harness/test_cli_v1532_sdk_alignment.py` (`ver_tuple >= (1, 6, 0)` live-RPC gates only; static catalog assertions untouched)
  - `tests/harness/test_helium_codex_worker.py` (`test_10` `discovered_total >= 148` and dynamic `Harness_Tests-{discovered_total}_Passed` only)
  - `.agents/skills/terukirdo-roles/personas/{legion-commander,ralph-orchestrator,terukirdo-plan,agy-worker,legion-worker,first-reviewer,tech-expert,universal-final-controller,final-approach-control}.md` (`v1.6.1` + `6-Mode Spine` + retiring active `gemini-pro-orchestrator-argon`)
- **Gate**: Ephemeral tmp-repo commit runs full `148/148` `unittest discover` (`0` failures) -> Cross-Model Review & Final Approach Control (`APPROVED FOR COMMIT ONLY`) -> **Master Stage-1 Commit Checkpoint** -> Post-commit live `148/148` verification.

### `CARD-V161-02` (Stage-2 `PreToolUse` `v1.6.1` Env/Daemon Guards & `validate_harness.py` Hardening — `target_skill`: `implement-feature`)
- **Allowed Files**:
  - `.agents/hooks/pre_tool_use_policy.py` (`15+4` env matrix with `#45` `export`/`allexport` compound guard; RO `agy` flag allowlist + `server/remote-control status`; Write non-positional `agy` `force_ask` excluding `-p`/`--print`; `check_file_write` `auth.json`/`remote_auth.json` + `cli-server.lock` non-regular/reparse `deny`; `0` direct `respond_json`)
  - `scripts/harness/validate_harness.py` (`_is_symlink_or_junction`, `_check_workspace_containment_no_escape` across harness configs & `cli-server.lock`, `"UserPromptSubmit"` in `FLAT_HOOK_EVENTS` with `require_local_script=True`)
- **Forbidden Files**: `.agents/hooks/common.py`, `.agents/hooks.json`, `scripts/harness/sync_harness.py`, all `24` baseline test files, all `9` `personas/*.md`.

### `CARD-V161-03` (Stage-2 `5-A` Lossless SSOT Compaction, `v1.6.1` Docs Sync & `test_cli_v161_helium_alignment.py` — `target_skill`: `verify-change`)
- **Allowed Files**:
  - `AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.0.md`, `README.md` (`Harness_Tests-156_Passed`), `docs/harness/{multi-engine-dispatch,event-map,README}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `.agents/skills/{terukirdo-roles,agent-legion,ultimate-make,multi-agent-conference}/SKILL.md`, `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`, `docs/harness/slash-skills/codex/SKILL.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`
  - `tests/harness/test_cli_v161_helium_alignment.py` (`8` tests `test_01_*`..`test_08_*` -> `156` total discovered tests)
- **Forbidden Files**: `.agents/hooks/common.py`, `.agents/hooks.json`, `scripts/harness/sync_harness.py`, all `24` baseline test files, all `9` `personas/*.md`, `.terkirdo_pre_cache.md`.
