# Phase 2 Deep Intelligence Report: Antigravity CLI v1.6.0–v1.6.1 (`Gemini Helium` 23-Slug Catalog, Inline Env/Daemon Guards & Zero-Drift Baseline Alignment)

- **Spec Target**: `SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT`
- **Date**: `2026-12-20`
- **Harness Baseline**: `Terukirdo Protocol v6.0` (Commit `2945ea7`, CLI `v1.5.32` baseline -> Local `agy 1.6.1`, Python `3.14.6`)
- **Phase 2 Swarm Scouts (`0` narrator/monitor, all `killed` post-sweep)**:
  - `rfc-v161` (`gemini-helium-xhigh` — `#29`): Official `agy 1.6.0`–`1.6.1` CLI/changelog/built-in docs & IETF/W3C/OSC standards
  - `cve-v161` (`claude-sonnet-5-5-high` — `#30`): Inline execution-hijacking env matrix, false-positive analysis, `agy server`/`--hub` & symlink/reparse security
  - `oss-v161` (`gemini-4-neon-xhigh` — `#31`): Differential codebase audit, 7 legacy live-RPC test failures, line-pin traps, `sync_harness.py` `.agents/skills.json` propagation
  - `bench-v161` (`gemini-4-hydrogen-xhigh` — `#32`): Pinned-token matrix across `24` test suites, lossless `AGENTS.md`/`safety.md` byte compaction, hook latency & token budget benchmarks

---

## 1. Upstream Antigravity CLI `v1.6.0` -> `v1.6.1` Specification Delta (`rfc-v161` `#29`)

### 1.1 Live 23-Slug Model Catalog (`AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS`)
Live `agy --version` (`1.6.1`) and `agy models` (`swarm(action="models", all=True)`) expose **23 slugs** (`17` Gemini + `6` External Claude 5.5), shifting from `AGY_CLI_V1532_CATALOG_MODELS` (`20` slugs) as follows:
- **Added (`+4` `Gemini Helium` family)**:
  - `gemini-helium-low` (`Gemini Helium (Low)`)
  - `gemini-helium-medium` (`Gemini Helium (Medium)`)
  - `gemini-helium-high` (`Gemini Helium (High)`)
  - `gemini-helium-xhigh` (`Gemini Helium (XHigh)`)
  - *(Note: Slug naming uses `gemini-helium-*` without `-4-`, unlike `gemini-4-{carbon,neon,hydrogen}-*`.)*
- **Retired (`-1` standalone Orchestrator slug)**:
  - `gemini-pro-orchestrator-argon` (server-side retired in `v1.6.0+`; active Orchestrator slugs are `gemini-pro-orchestrator` [`Orchestrator (Carbon)`] and `gemini-pro-orchestrator-neon` [`Orchestrator (Neon)`]).
- **Unchanged (`19` retained slugs + `4` Subagent Wire Tiers)**:
  - `gemini-4-carbon-{low,medium,high}` (`3`), `gemini-4-neon-{low,medium,high,xhigh}` (`4`), `gemini-4-hydrogen-{low,medium,high,xhigh}` (`4`), `gemini-pro-orchestrator`, `gemini-pro-orchestrator-neon` (`2`), `claude-opus-5-5-{low,medium,high}` (`3`), `claude-sonnet-5-5-{low,medium,high}` (`3`).
  - Subagent `model_tier` Wire Tiers (`#2194`) remain `inherit | pro | flash | flash_lite` (`inherit` = parent slug across the **6-Mode Spine** [`Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5`], `pro` = `gemini-4-hydrogen-tiered-xhigh`, `flash` = `gemini-4-hydrogen-tiered-high`, `flash_lite` = `gemini-3.5-flash-lite`).

### 1.2 Runtime, Hook, Daemon & Tooling Changes in `v1.6.0`–`v1.6.1`
1. **Agent Plugins `1.1.0` Portable `hooks.json` (`v1.6.1`)**: Loads portable root `hooks.json` (`$schema: https://agent-plugins.org/schemas/1.1.0/hooks.schema.json`), executing `SessionStart`, `PreToolUse`, `PostToolUse`, `Stop`, and `UserPromptSubmit` in local sessions (not `--remote-agent`; spec-format entries omitted from `/hooks`).
2. **Shared Local CLI Server, Web Hub & Agent View (`v1.6.0`–`v1.6.1`)**:
   - `agy server [start|status|stop|restart|run]`, `--server`, `--no-server`, `/detach` (`Shared Server` defaults to `off`; `cli-server.lock` rejects symlinks, non-regular files, and Windows reparse points).
   - `--hub` and `--hub-port` (default `4400`) serve the embedded Web UI locally with `img-src` CSP (`v1.6.1`) and loopback URL click blocking during Remote Control / cloud views.
   - `agy agentview [--needs-you]` (`Alt+[` / `Alt+]`) and `/upgrade` (`PLAN` section in `/usage` for consumer accounts).
3. **Non-Interactive Subagents & 60s Timeout (`v1.6.0`)**: Subagents (`self`), hidden `run_workflow` workers, and `/btw` side questions omit interactive tools (`ask_question`, `update_steps`) by default so subagents cannot stall on user prompts, and unanswered permission prompts time out after `60` seconds. Direct `@<subagent>` messaging preserves the subagent's model and non-interactive toolset.
4. **`read_file` Default Line-Number Omission & Multimodal Options (`v1.6.1`)**:
   - CLI `1.6.1` omits `<line>:` line-number prefixes from `read_file` output by default (including subagents and `--output-format stream-json`), cutting token overhead by `9.87%` bytes / `~16.69%` BPE tokens across representative large files.
   - Enables multimodal options (`DocumentOptions`, `SpreadsheetOptions`, `VideoOptions`, `AudioOptions`, `ImageOptions`) for Office/OpenDocument docs & spreadsheets alongside images/PDFs/audio/video.
5. **Swarm, `file://` RFC 8089 & Terminal Protocol Fixes (`v1.6.0`–`v1.6.1`)**:
   - Fixes forked `/swarm` executor-busy duplicates, killed-worker task handoff, transient board I/O recovery, and `/model` roster sync.
   - Fixes malformed two-slash `file://C:/...` Windows project URIs, encodes spaces/`#`/`%`, and preserves balanced parentheses in Markdown `file://` links.
   - Enables `OSC 9;4` progress bars inside `tmux` by default (`AGY_CLI_OSC94=on|off`) and includes conversation `title` across all `OSC 7501` states (`idle`, `working`, `blocked`, `done`, `error`).

---

## 2. Security & Hook-Surface Analysis (`cve-v161` `#30`)

### 2.1 `v1.6.1` Inline Execution-Hijacking Environment Variable Matrix
Auditing `.agents/hooks/pre_tool_use_policy.py` (`CONTROL_PLANE_ENV_NAMES`, `EXEC_HIJACK_ENV_PREFIXES`, `EXEC_HIJACK_ENV_NAMES`, `_classify_env_var_name`, `_scan_env_assignments`) revealed:
- **Already Covered**: `PYTHONUSERBASE` (L380), `PYTHONBREAKPOINT` (L381), and `GIT_CONFIG_PARAMETERS` / `GIT_CONFIG_COUNT` / `GIT_CONFIG_KEY_*` / `GIT_CONFIG_VALUE_*` (via `"GIT_CONFIG"` prefix in `EXEC_HIJACK_ENV_PREFIXES`).
- **Missing Unambiguous Hijack Names (`15` exact names -> add to `EXEC_HIJACK_ENV_NAMES`, case-insensitive: `deny` in `READ_ONLY_ROLES`, `force_ask` in write roles)**:
  - Mercurial (CWE-78 / CWE-426): `HGMERGE`, `HGEDITOR`, `HGRCPATH`, `CHGHG`
  - Perforce (CWE-78 / CWE-426): `P4MERGE`, `P4EDITOR`, `P4PAGER`, `P4CONFIG`, `P4DIFF` *(never add bare prefix `P4`, which would false-positive benign `P4PORT`/`P4USER`/`P4CLIENT`)*
  - Python (CWE-426): `PYTHONEXECUTABLE`
  - Bazel / Java Launchers (CWE-426 / CWE-78 / CWE-88): `RUNFILES_DIR`, `RUNFILES_MANIFEST_FILE`, `JAVABIN`, `JVM_FLAGS`
  - Windows Proxy / `curl` Config Override (CWE-426 / CWE-88): `CURL_HOME` (loads arbitrary `.curlrc` directives such as `--config`, `--output`, `--proxy`)
- **Ambiguous Short Uppercase Names (`4` names: `{HG, DIFF, MERGE, PWD}` -> Case-Sensitive + Assignment-Only Guard)**:
  - **False-Positive Hazard**: Because `_classify_env_var_name` upper-cases variable names and `_scan_env_assignments` also inspects bare `export VAR` / `declare -x VAR` tokens without `=`, naive inclusion of `HG`, `DIFF`, `MERGE`, `PWD` in `EXEC_HIJACK_ENV_NAMES` would falsely flag lowercase POSIX shell locals (`hg=1`, `diff=0`, `merge=main`, `pwd=$(pwd)`) and bare `export PWD`.
  - **Mitigation**: Match `{HG, DIFF, MERGE, PWD}` **only** when the raw variable name is exact uppercase (`clean_var in AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES`) AND an explicit `=` value assignment is present (`$PWD` / `${PWD}` / `$env:PWD` reads and `diff`/`pwd` commands remain `0%` false-positive).

### 2.2 `v1.6.0`–`v1.6.1` `agy` Daemon / Web Hub / Remote-Control Guard Matrix
- **`READ_ONLY_ROLES`**: Currently allowlists `version|help|models|usage|changelog`, `conversations list`, `plugin validate`, `login --status`, `acp --help` (and can safely allow read-only `server status` and `remote-control status`), **except** trailing flags on allowed subcommands (e.g., `agy models --hub`, `agy usage --remote-control`, `agy models --print x`, `agy models --dangerously-skip-permissions`) are not yet in the RO flag-deny set. Adding `--print`, `--hub`, `--hub-port`, `--remote-control`, `--remote-agent`, `--dangerously-skip-permissions`, `--mode`, `--settings` (plus `=value` forms) closes trailing-flag smuggling.
- **Write Roles (`agy-worker`, `legion-worker`)**: Currently only `agy conversations clean` triggers `force_ask`. Extending write-role `force_ask` to mutating daemon/network/privilege surfaces — `agy server (start|stop|restart|run)`, `agy remote-control (start|stop|pair|unpair)`, `agy --hub`, `agy --hub-port`, `agy --remote-control`, `agy --remote-agent`, `agy --dangerously-skip-permissions`, `agy mic-serve`, `agy install`, `agy update` (while keeping `agy server status`, `agy remote-control status`, `agy models`, `agy usage`, `agy plugin validate`, `agy changelog` `allow`) — prevents silent persistent background server/port binding without breaking normal workflow.

### 2.3 Symlink, Windows NTFS Junction/Reparse & Config Confinement
- `validate_harness.py` currently checks leaf `is_symlink()` only in `validate_skills_json` and `_validate_slash_codex_skill_md`, leaving intermediate symlink/NTFS junction segments (`os.path.isjunction` / `FILE_ATTRIBUTE_REPARSE_POINT`) and `.agents/hooks.json`, `.agents/rules/*.md`, `AGENTS.md`, workspace `mcp_config.json` / `mcp.json`, and `cli-server.lock` unchecked statically.
- Adding a shared pure-stdlib helper `_check_workspace_containment_no_escape(path, resolved_base)` (verifying resolved target containment inside `resolved_base` and rejecting escaping symlinks/NTFS junctions and non-regular `cli-server.lock`) plus recognizing `"UserPromptSubmit"` in `validate_hooks_config` (while enforcing repo-local `.agents/hooks/*.py` handler containment) aligns static validation with `agy 1.6.1`.

---

## 3. Codebase Differential Map, Legacy Test Compatibility & `sync_harness.py` (`oss-v161` `#31`)

### 3.1 All 7 Legacy Live-`agy models` RPC Failures & Line-Pin Traps (`2-A` Stage-1)
Running full `unittest discover` on `agy 1.6.1` fails **only** on the 7 legacy live-RPC methods below:

| # | Suite & Method | Failing Lines | Failure Cause on `agy 1.6.1` | Downstream Line-Index Pin Trap |
|---|---|---|---|---|
| 1 | `tests/harness/test_cli_v1512_neon_alignment.py` :: `test_live_agy_models_contains_all_20_v1512_gemini_slugs` | `L108–113` | `-1` `gemini-pro-orchestrator-argon` | None |
| 2 | `tests/harness/test_cli_v1516_v58_alignment.py` :: `test_live_agy_models_matches_v1516_catalog` | `L117–135` | `-1` `gemini-pro-orchestrator-argon` | None |
| 3 | `tests/harness/test_cli_v1520_sdk_alignment.py` :: `test_02_live_agy_1520_models_and_plugin_validate_strict` | `L174–177` | `-1` `gemini-pro-orchestrator-argon` | None (`ver_tuple` already parsed at `L131–134`) |
| 4 | `tests/harness/test_cli_v1523_sdk_alignment.py` :: `test_06_live_agy_v1523_usage_models_and_plugin_validate_strict` | `L856–859` | `-1` `argon` AND `+4` `helium` (`assertEqual` `23 != 20`) | **`test_cli_v1529:L1135` pins `v1523_lines[1043]` (`L1044`) -> MUST keep `0` net line delta above `L1044`!** |
| 5 | `tests/harness/test_cli_v1529_sdk_alignment.py` :: `test_07_..._live_agy_v1529_plugin_validate` | `L1026–1029` | `-1` `argon` AND `+4` `helium` (`assertEqual` `23 != 20`) | **`test_cli_v1530:L1146,1149` pin `v1529_lines[1145],[1148]` -> MUST keep `0` net line delta above `L1146`!** |
| 6 | `tests/harness/test_cli_v1530_sdk_alignment.py` :: `test_01_v1530_catalog_parity_validator_and_live_agy_1530` | `L325–328` | `-1` `argon` AND `+4` `helium` (`assertEqual` `23 != 20`) | None (`ver_tuple` already parsed at `L293–296`) |
| 7 | `tests/harness/test_cli_v1532_sdk_alignment.py` :: `test_01_v1531_v1532_catalog_parity_validator_and_live_agy_1532` | `L348–351` | `-1` `argon` AND `+4` `helium` (`assertEqual` `23 != 20`) | None (`ver_tuple` already parsed at `L316–319`) |

### 3.2 `git diff HEAD` Zero-Diff Guard Matrix (`2-Stage Commit Necessity`)
- `test_cli_v1512..v1532` and `test_helium_codex_worker.py` (`test_10`) execute `git diff --name-only HEAD -- scripts/harness/sync_harness.py .agents/hooks.json <baseline tests>` (and `test_helium_codex_worker.py:L1765–1776` also includes `rel_9_personas` + `L1850` `assertEqual(discovered_total, 148)`).
- Therefore, **Stage-1 Preparatory Compatibility Commit** (`scripts/harness/validate_harness.py` `AGY_CLI_V160_*`/`AGY_CLI_V161_*` constants + `scripts/harness/sync_harness.py` `.agents/skills.json` delta-merge + 7 legacy live-RPC `ver_tuple >= (1, 6, 0)` gates with `0` net line delta in `v1523`/`v1529` + `test_helium_codex_worker.py` `>= 148` dynamic badge & `9` `personas/*.md` `v1.6.1` 6-Mode Spine alignment) advances `HEAD` so `git diff HEAD` resets to `[]` with `148/148` tests passing (`0` failures), after which **Stage-2 Main `v1.6.1` Evolution** executes with **`0-diff` vs Stage-1 `HEAD`** on every protected baseline file and reaches `156/156` (`0` failures)!

### 3.3 `.agents/skills.json` Downstream Propagation (`scripts/harness/sync_harness.py`)
- Currently `KERNEL_MIRROR_DIRS` mirrors `docs/harness/slash-skills/codex/SKILL.md`, while `.agents/skills.json` is not copied to downstream repositories.
- Implementing `sync_skills_json(source_root, target_root, previous_manifest, stats)` alongside `sync_hooks_json` (with `".agents/skills.json"` in `OVERWRITE_FILES` and `"skills.json"` in `AGENTS_ROOT_PRESERVED_FILES`) unions master `entries` (`docs/harness/slash-skills`) with any downstream custom `entries` (deduplicated by normalized `path`, writing byte-exact master JSON when no custom downstream entries exist so Run 2 produces `0` drift in `test_delta_sync_custom_preservation.py`).

---

## 4. Byte Budgets, Pinned-Token Matrix & Performance Benchmarks (`bench-v161` `#32`)

### 4.1 Lossless `5-A` Byte Compaction Headroom
- **`AGENTS.md`**: Currently `19,179 / 19,200` B (`21` B slack); `## Final Control` at `13,238` B (`< 14,000` B); `APPROVED FOR COMMIT ONLY` at `13,652` B (`< 14,000` B); **66 pinned substrings** verified across all 24 test suites (including `gemini-pro-orchestrator-argon`, `AGY_CLI_V1523..V1532_CATALOG_MODELS`, `## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest`). Compacting 4 repeated `(5-Mode Spine: ...)` table cells (`216` B) + verbose `Turn-End State` / `CLI 운영 명령` prose frees **`~900–1,400` B** with `0` pinned-token loss.
- **`.agents/rules/safety.md`**: Currently `21,457 / 21,500` B (`43` B slack); **21 pinned substrings** verified. Compacting duplicate `Agent Legion` 3-layer prose (`~1,320` B) and `Hermes Local LLM` prompt tips (`~1,515` B) frees **`~2,800+` B** with `0` pinned-token loss.
- **`gemini-pro-orchestrator-argon` Migration Boundary**: `test_cli_v1512_neon_alignment.py:195–214` pins `"gemini-pro-orchestrator-argon"` in 5 files (`AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `reference/ai-performance-cards.md`, `reference/cross-ai-collaboration-guide.md`) -> keep in explicit **retired (`v1.6.0+`) / historical (`v1.5.12–v1.5.32`)** ledger there; keep `"Gemini 4 Argon"` on `multi-agent-conference/SKILL.md:34` (`test_skills_integrity.py:178`); migrate active swarm/skill recommendations in `ultimate-make/SKILL.md`, `multi-agent-conference/SKILL.md`, `agent-legion/SKILL.md`, `personas/*.md`, and `docs/harness/multi-engine-dispatch.md` to `gemini-pro-orchestrator` / `gemini-pro-orchestrator-neon` / `gemini-helium-xhigh`.

### 4.2 Empirical Latency & Customization Token Budget Measurements
- **`pre_tool_use_policy.py` Subprocess Latency (`36` runs, Python `3.14.6`, `-B -X utf8`)**: P50 = `151.46` ms, P95 = `170.16` ms, P99 = `171.38` ms (`105.18` ms cold module/regex compile; `25.11` ms in-process `main()`, of which `24.69` ms [`99.2%`] is `common.resolve_repo_root` spawning `git rev-parse --show-toplevel` vs `0.21` ms pure policy check).
- **Customization Token Footprint vs `20,000`-Token Budget**: Workspace Turn-1 active rules + 21 skill frontmatters = `57,659` B (`~12,608–14,924` tokens, `63.0%–74.6%`); combined with machine-global `~/.gemini/config` (`46` skill frontmatters, `15,383` B) = `~16,087–18,917` tokens (`80.4%–94.6%`, leaving only `~1,083–3,913` tokens headroom — proving why compacting `AGENTS.md` and `safety.md` directly protects the `20,000`-token customization budget!).
- **`v1.6.1` `read_file` `<line>: ` Prefix Omission**: Saves `74,000` B (`9.87%` bytes / `16.69%` estimated BPE tokens) across `8` representative harness files (`13,236` lines).

---

## 5. Verified Primary References (`28` HTTP 200 `https://` Citations)

1. `https://datatracker.ietf.org/doc/rfc8089/` — IETF RFC 8089: The `file` URI Scheme
2. `https://datatracker.ietf.org/doc/rfc9457/` — IETF RFC 9457: Problem Details for HTTP APIs
3. `https://www.w3.org/TR/CSP3/` — W3C Content Security Policy Level 3 (`img-src`)
4. `https://agent-plugins.org/schemas/1.1.0/hooks.schema.json` — Agent Plugins 1.1.0 Portable `hooks.json` Schema (`UserPromptSubmit`)
5. `https://learn.microsoft.com/windows/terminal/tutorials/progress-bar-sequences` — OSC 9;4 Terminal Progress Bar Sequences
6. `https://mitchellh.com/writing/program-status-osc7501` — OSC 7501 Terminal Program Status Specification
7. `https://docs.python.org/3/using/cmdline.html` — Python CLI & Environment Variables (`PYTHONBREAKPOINT`, `PYTHONUSERBASE`, `PYTHONEXECUTABLE`, `-B`)
8. `https://docs.python.org/3/library/argparse.html` — Python `argparse` (`allow_abbrev`) Official Documentation
9. `https://docs.python.org/3/library/sys.html` — Python `sys.dont_write_bytecode` Official Documentation
10. `https://git-scm.com/docs/git-config` — Git `git-config(1)` (`GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_<n>`, `GIT_CONFIG_VALUE_<n>`, `GIT_CONFIG_PARAMETERS`)
11. `https://github.com/git/git/blob/master/environment.h` — Git Upstream `GIT_CONFIG_PARAMETERS` & `GIT_CONFIG_COUNT` Definitions
12. `https://github.com/git/git/blob/master/config.c` — Git Upstream `git_config_from_parameters()` Command-Scope Precedence
13. `https://www.mercurial-scm.org/doc/hg.1.html` — Mercurial `hg(1)` Manual (`HGMERGE`, `HG`, `HGEDITOR`, `HGRCPATH`)
14. `https://wiki.mercurial-scm.org/CHg` — Mercurial Command Server `cHg` (`CHGHG` Binary Override)
15. `https://help.perforce.com/helix-core/server-apps/cmdref/current/Content/CmdRef/envars.html` — Perforce Helix Core Environment Variables (`P4CONFIG`, `P4EDITOR`, `P4MERGE`, `P4PAGER`, `PWD`)
16. `https://github.com/bazelbuild/rules_cc/blob/main/cc/runfiles/runfiles.h` — Bazel C++ Runfiles (`RUNFILES_DIR`, `RUNFILES_MANIFEST_FILE`)
17. `https://github.com/bazel-contrib/rules_python/blob/main/python/runfiles/runfiles.py` — Bazel Python Runfiles Discovery
18. `https://bazel.build/reference/be/java` — Bazel Java Rules (`JAVABIN`, `jvm_flags`)
19. `https://curl.se/docs/manpage.html` — `curl(1)` Manual (`CURL_HOME` & `.curlrc` Loading)
20. `https://cwe.mitre.org/data/definitions/426.html` — MITRE CWE-426: Untrusted Search Path
21. `https://cwe.mitre.org/data/definitions/59.html` — MITRE CWE-59: Improper Link Resolution Before File Access
22. `https://cwe.mitre.org/data/definitions/78.html` — MITRE CWE-78: Improper Neutralization of Special Elements in an OS Command
23. `https://cwe.mitre.org/data/definitions/88.html` — MITRE CWE-88: Improper Neutralization of Argument Delimiters in a Command
24. `https://nvd.nist.gov/vuln/detail/CVE-2023-29007` — NVD CVE-2023-29007: Git Configuration Injection
25. `https://nvd.nist.gov/vuln/detail/CVE-2022-24765` — NVD CVE-2022-24765: Git Untrusted Search Path on Multi-User / Windows Systems
26. `https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points` — Win32 NTFS Reparse Points & Junctions
27. `https://ai.google.dev/gemini-api/docs/caching` — Google Gemini Context Caching & Prefix Reuse
28. `https://arxiv.org/abs/2312.07104` — SGLang / RadixAttention KV-Cache Prefix Sharing
