# Antigravity CLI v1.6.5–v1.6.6 Alignment — Phase 2 Deep Intelligence Research Bundle

- **Research Target**: Terukirdo Protocol `v6.1` × Antigravity CLI `v1.6.5`–`v1.6.6` Full Alignment (`SPEC-20261231-CLI-V166-ALIGNMENT`)
- **Baseline Commit**: `158be4b` (branch `20261228`, `Terukirdo Protocol v6.1`, live `agy --version` = `1.6.6`, `google-antigravity` Python SDK `v0.1.24`)
- **Generated**: `2026-12-31`
- **Collection Method**: 4-Scout Parallel Multi-Model Pinned Read-Only Research Sweep (`RFC Standards Scout` [`Gemini Neon XHigh`], `Upstream OSS Scout` [`Gemini Helium XHigh`], `Security CWE Scout` [`pro` / `Gemini 4 Hydrogen Tiered XHigh`], `Metrics Benchmark Scout` [`Gemini Carbon High`]) under `.agents/skills/universal-crawler/SKILL.md` governance (zero file mutations, zero CAPTCHA/paywall bypasses, zero local path URIs).

---

## 1. Authoritative External Standards, OS Specs, CVEs & CWEs (35 Verified Sources)

### POSIX, Windows NTFS & Python Runtime Specifications
1. **IEEE Std 1003.1-2024 (POSIX.1 Issue 8) — `realpath()` System Interface**: https://pubs.opengroup.org/onlinepubs/9799919799/functions/realpath.html
2. **IEEE Std 1003.1-2024 — `realpath` Utility**: https://pubs.opengroup.org/onlinepubs/9799919799/utilities/realpath.html
3. **IEEE Std 1003.1-2024 — `pwd` Utility (`-L` vs `-P`)**: https://pubs.opengroup.org/onlinepubs/9799919799/utilities/pwd.html
4. **IEEE Std 1003.1-2024 — `cd` Utility (`-L` vs `-P`)**: https://pubs.opengroup.org/onlinepubs/9799919799/utilities/cd.html
5. **IEEE Std 1003.1-2024 — Base Definitions Ch. 8 (`PWD` Environment Variable)**: https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap08.html
6. **IEEE Std 1003.1-2024 — Utility Conventions (XBD Ch. 12)**: https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html
7. **Microsoft Learn — File Attribute Constants (`FILE_ATTRIBUTE_REPARSE_POINT`, `0x0400`)**: https://learn.microsoft.com/windows/win32/fileio/file-attribute-constants
8. **Microsoft Learn — Reparse Point Tags (`IO_REPARSE_TAG_MOUNT_POINT` `0xA0000003`, `IO_REPARSE_TAG_SYMLINK` `0xA000000C`)**: https://learn.microsoft.com/windows/win32/fileio/reparse-point-tags
9. **Microsoft Learn — Hard Links and Junctions**: https://learn.microsoft.com/windows/win32/fileio/hard-links-and-junctions
10. **Microsoft Learn — `mklink` Command Reference (`/D`, `/J`, `/H`)**: https://learn.microsoft.com/windows-server/administration/windows-commands/mklink
11. **Python 3 Stdlib — `os.path` (`isjunction`, `realpath`)**: https://docs.python.org/3/library/os.path.html
12. **Python 3 Stdlib — `pathlib` (`Path.resolve`)**: https://docs.python.org/3/library/pathlib.html
13. **Python 3 Stdlib — `stat` (`FILE_ATTRIBUTE_REPARSE_POINT`, `IO_REPARSE_TAG_*`)**: https://docs.python.org/3/library/stat.html
14. **Python 3 Stdlib — `os` (`lstat`, `st_file_attributes`, `st_reparse_tag`)**: https://docs.python.org/3/library/os.html

### IETF RFCs, Git/GitHub & Go CLI Standards
15. **IETF RFC 8259 (STD 90) — The JSON Data Interchange Format (§2 Grammar, §8.1 UTF-8 BOM)**: https://datatracker.ietf.org/doc/rfc8259/
16. **IETF RFC 3629 (STD 63) — UTF-8, a transformation format of ISO 10646 (§§3–4, §10)**: https://datatracker.ietf.org/doc/rfc3629/
17. **IETF RFC 3986 (STD 66) — Uniform Resource Identifier (URI): Generic Syntax (§2.5)**: https://datatracker.ietf.org/doc/rfc3986/
18. **IETF RFC 8089 — The `file` URI Scheme (§2–§3, Appendix E.2–E.3)**: https://datatracker.ietf.org/doc/rfc8089/
19. **IETF RFC 9110 (STD 97) — HTTP Semantics (§10.2.3, §15.5.1, §15.5.2, §15.5.4, §15.6.4)**: https://datatracker.ietf.org/doc/html/rfc9110
20. **IETF RFC 9457 — Problem Details for HTTP APIs (`application/problem+json`)**: https://datatracker.ietf.org/doc/rfc9457/
21. **IETF RFC 7725 — HTTP Status Code `451 Unavailable For Legal Reasons`**: https://datatracker.ietf.org/doc/html/rfc7725
22. **IETF RFC 6585 — Additional HTTP Status Codes (§4 `429 Too Many Requests`)**: https://datatracker.ietf.org/doc/rfc6585/
23. **Google AIP-193 — Errors (`google.rpc.Status`, `FAILED_PRECONDITION`)**: https://google.aip.dev/193
24. **Go Standard Library — `flag` Package (`ExitOnError` -> `os.Exit(2)`)**: https://pkg.go.dev/flag
25. **Go Standard Library — `time.ParseDuration` (signed duration grammar)**: https://pkg.go.dev/time#ParseDuration
26. **Command Line Interface Guidelines — Interactivity & Exit Codes**: https://clig.dev/
27. **Git Official Docs — `gitrevisions(7)` (`refs/tags/*` vs `refs/heads/*` precedence)**: https://git-scm.com/docs/gitrevisions
28. **Git Official Docs — `git-check-ref-format(1)`**: https://git-scm.com/docs/git-check-ref-format
29. **Git Official Docs — `git-ls-remote(1)`**: https://git-scm.com/docs/git-ls-remote
30. **GitHub REST API — Git References Endpoints**: https://docs.github.com/en/rest/git/refs

### CWE & CVE Security Authorities
31. **CWE-59 — Improper Link Resolution Before File Access ('Link Following')**: https://cwe.mitre.org/data/definitions/59.html
32. **CWE-61 — UNIX Symbolic Link (Symlink) Following**: https://cwe.mitre.org/data/definitions/61.html
33. **CWE-1386 — Insecure Operation on Windows Junction / Mount Point**: https://cwe.mitre.org/data/definitions/1386.html
34. **CWE-367 — Time-of-check Time-of-use (TOCTOU) Race Condition**: https://cwe.mitre.org/data/definitions/367.html
35. **CVE-2022-24765 — Uncontrolled Search for the Git Directory (Git for Windows)**: https://nvd.nist.gov/vuln/detail/CVE-2022-24765
36. **CWE-427 — Uncontrolled Search Path Element**: https://cwe.mitre.org/data/definitions/427.html
37. **CWE-88 — Improper Neutralization of Argument Delimiters ('Argument Injection')**: https://cwe.mitre.org/data/definitions/88.html
38. **CWE-22 — Path Traversal**: https://cwe.mitre.org/data/definitions/22.html
39. **CWE-20 — Improper Input Validation**: https://cwe.mitre.org/data/definitions/20.html

---

## 2. Normative Standards Analysis (`RFC Standards Scout`)

### 2.1 POSIX `realpath(3)` vs Lexical `PWD` & Windows NTFS Reparse Points
- Under POSIX.1-2024, `PWD` / `pwd -L` records logical traversal through symlinks while `realpath(3)` / `pwd -P` resolves all symlinks and `.` / `..` into physical paths.
- On Windows NTFS, `Path.is_symlink()` returns `False` for directory junctions (`IO_REPARSE_TAG_MOUNT_POINT` = `0xA0000003`, created via `mklink /J`), whereas `os.path.isjunction()` (Python 3.12+) detects junctions and `os.lstat(p).st_file_attributes & 0x0400` (`FILE_ATTRIBUTE_REPARSE_POINT`) works across Python 3.8–3.11+ as a portable fallback. `Path.resolve()` resolves both symlinks and junctions on Python 3.8+.
- Supporting Antigravity CLI `v1.6.6`'s fix for local workspaces opened through symlinks or Windows directory junctions requires recognizing authorized lexical workspace handles that resolve to the canonical repository root while strictly enforcing physical containment and zero internal reparse traversal below that workspace root boundary.

### 2.2 Scoped Dual Policy for RFC 8259 §8.1 UTF-8 BOM & RFC 3629 UTF-8 Boundaries
- **RFC 8259 §8.1 / §2**: CLI `v1.6.5` `--json-schema` exercises §8.1 parser tolerance strictly for a single leading UTF-8 BOM (`0xEF 0xBB 0xBF`) on file inputs while still rejecting BOM-only files. By contrast, Terukirdo's `loads_strict_rfc8259_bytes` for `auth.json`, `themes/*.json`, and `import_manifest.json` MUST retain strict RFC 8259 generator/validator compliance (zero BOMs, zero NULs, zero non-finite numbers, zero lone surrogates, zero duplicate keys).
- **RFC 3629 §§3–4, §10**: CLI `v1.6.6` merges overlapping/adjacent streamed citation spans per source and caps stored citation excerpts at `4 KiB` per citation and `64 KiB` per response strictly on UTF-8 code-point boundaries (backing up across incomplete `10xxxxxx` continuation bytes and partial lead octets).
- **GitHub Slash-Tag URL Disambiguation (`v1.6.6`)**: `agy plugin install`, `/plugin install`, and `agy plugin validate` now check remote tags alongside branches (`refs/tags/release/v1.0` vs `refs/heads/*`) using longest-prefix ref matching so slash-containing Git tags split cleanly from file paths.
- **Non-Retryable Errors & Exit Codes (`v1.6.6`)**: Location-ineligibility rejections (`400 FAILED_PRECONDITION` / `403` / `451`, displayed as `This feature is not available in your location.`) and unauthenticated `-p` / `--input-format stream-json` runs fail immediately without retries or interactive OAuth fallback; negative `--print-timeout` values exit with POSIX/Go usage exit code `2` (`flag.ExitOnError`).

---

## 3. Live Antigravity CLI `v1.6.5`–`v1.6.6` Delta & Codebase Mapping (`Upstream OSS Scout`)

### 3.1 Live `agy 1.6.6` Parity Fact-Check
- `agy --version`: `1.6.6` (`google-antigravity` Python SDK remains `v0.1.24`).
- `agy models`: **23 active slugs** (`17` Gemini [`Carbon` 3, `Neon` 4, `Helium` 4, `Hydrogen` 4, `Orchestrator` 2] + `6` External `Claude 5.5`) — **100% set equality** with `AGY_CLI_V164_CATALOG_MODELS` (`v1.6.0`–`v1.6.4`), disjoint from `8` retired standalone slugs.
- `invoke_subagent` `Model` enum: same `4` canonical tiers (`VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}`) + `17` personal-account Gemini picker display names (`AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS`). Local subagent max nesting depth remains `5`.
- `agy --help`: `23` value-taking flags (`len(AGY_TWO_ARG_FLAGS) == 23`, test-pinned at `tests/harness/test_pre_tool_security.py:584`) and `19` subcommands unchanged from `v1.6.4`.

### 3.2 Exact File, Function & Line-Number Mapping (`HEAD 158be4b`)
1. **`.agents/hooks/common.py`**:
   - `respond_pre_tool_decision` (`L145–159`): already guarantees non-empty `reason` on every non-`allow` decision (`PreToolUse policy returned '<decision>'.`), fully aligned with CLI `v1.6.5`'s non-empty denial diagnostic fix.
   - `_match_brain_scratch_ancestor` (`L204–225`), `_match_artifact_scratch_ancestor` (`L314–334`), `_find_isolated_brain_scratch_root` (`L354–376`), `resolve_repo_root` (`L423–452`): need symlink/junction scratch ceiling protection so a symlinked `scratch` cannot escape to `$HOME/.git`/`.jj` (`CVE-2022-24765`).
2. **`.agents/hooks/policies/file_path_vcs.py`**:
   - `_clean_resolved_path` (`L319–328`): currently falls back fail-open to `os.path.abspath` on `Exception`.
   - `build_allowed_prefixes` (`L645–691`): omits symlinked/junctioned `cwd` workspace root handle when `workspacePaths` is empty/omitted (e.g., headless `-p` or standalone hook payloads).
   - `check_file_write` (`L469–643`): `cli-server.lock` ancestor walk (`L576–609`) stops cleanly at `norm_root_boundaries` once the lexical workspace handle is registered, but `os.path.abspath` collapses `sub\..\cli-server.lock` before reparse inspection.
   - `_evaluate_single_deletion_target` (`L135–261`): only checks `repo_root_str`, missing deletion of a symlinked/junctioned workspace handle's lexical parent (`rm -rf D:\Link` when `D:\Link\Repo -> D:\Real\Repo`).
3. **`.agents/hooks/policies/slash_worker_gates.py`**:
   - `_is_same_repo_cwd` (`L146–168`): falsely denies `--cwd D:\Link\Repo\sub` when `repo_root_path` is canonical `D:\Real\Repo` (`relative_to` raises `ValueError`), and `os.path.abspath` collapses `..` before checking internal symlinks/junctions.
   - `_is_exact_repo_worker_script` (`L171–211`): walks `repo_root_path` instead of `cand`'s own lexical chain (permitting `D:\Evil\scripts\harness -> D:\Real\Repo\scripts\harness` bypass) and does not fail-closed when `not os.path.lexists(cand)`.
4. **`.agents/hooks/policies/shell_command.py`**:
   - `_check_write_role_agy_args` (`L2005–2101`): treats `--print-timeout` as an opaque 2-arg skip (`L2028–2032`), allowing negative/malformed timeouts (`-5`, `-1s`) and flag smuggling (`--print-timeout --dangerously-skip-permissions`); swallows single-dash Go flags (`-print-timeout`, `-remote-control`, `-settings`) at `L2034`; allows extra positional arguments after `agy server status` (`L2059–2061`) and `agy remote-control status` (`L2067–2069`) without checking `len(pos) == 2`; permits `has_help` bypass when `len(pos) >= 2`.
   - `_check_command_segment` deletion callers (`L6646–6744`, `L6799`, `L6811`, `L6829`, `L6902`, `L6922`): must pass the full `protected_roots` union into `_evaluate_single_deletion_target`.
5. **`.agents/hooks/policies/subagent_swarm.py`**:
   - `_record_executes_spec_lock` (`L137–166`): live-dogfooded P1 defect — falls through to `return True` on `SYSTEM_MESSAGE` (`source == "SYSTEM"`, e.g. Orchestrator `exit_plan_mode` `<plan>` records or subagent prose mentioning `validate_spec_lock.py`), prematurely closing `um_window_open = False`, while simultaneously having an early `if "ultimate-make/skill.md" in norm_line: return False` bypass at `L140–141` that allows `python validate_spec_lock.py # ultimate-make/skill.md` to leave `swarm` open post-Phase-4.
   - Stale version text: `Terukirdo Protocol v6.0` (`L292`, `L301`, `L539` — keep `"#1890"` intact, pinned at `test_pre_tool_security.py:175,183`) and `CLI v1.6.4` (`L637, L644, L650, L656, L663, L669, L675`).
6. **`scripts/harness/validators/catalog_roles.py` & `scripts/harness/validate_harness.py`**:
   - Add `16` new lazy exports (`AGY_CLI_V165_*` [7], `AGY_CLI_V166_*` [7], `AGY_CLI_V166_CANONICAL_FILE_TOOLS = frozenset({"read_file", "write_file", "edit_file"})`, `AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS = frozenset({"view_file", "write_to_file", "replace_file_content"})`), keeping `VALID_MODELS` (`1-A`) and the `11`-tool `PreToolUse` matcher unchanged.
   - Update unpinned `Terukirdo Protocol v6.0` error text at `validate_harness.py:190` and `workspace_includes.py:693` to `v6.1` (while preserving `workspace_includes.py:1344–1353` `Terukirdo_Protocol_v6.0.md` conflict detector pinned by `test_facade_and_latency.py:186–195`).
7. **`scripts/harness/validators/{plugin_jsonc_auth,workspace_includes,mcp_http}.py`**:
   - Add strict RFC 8259 + reparse confinement validation for optional `import_manifest.json` (`v1.6.6` pre-copy validation), harden `validate_kernel_hygiene` for planted `agy-node.{exe,bat,cmd,com,ps1,sh}` executables alongside `_PLANTED_PYTHON_EXE_RE` (`v1.6.5` `agy-node`->`node` fallback), add `\\?\` prefix normalization & Python `< 3.12` `0x400` reparse fallback in `workspace_includes.py`, and add stdio MCP safety validation in `mcp_http.py`.
8. **`/swarm` & Operational Primitives Documentation Sync**:
   - Update `.agents/skills/ultimate-make/SKILL.md`, `.agents/skills/multi-agent-conference/SKILL.md`, `Terukirdo_Protocol_v6.1.md`, `docs/harness/multi-engine-dispatch.md` for `v1.6.6` `swarm_wait` optional `since` default (omit `since` recommended) and `v1.6.5` unquoted `@mention`/`@name` prose acceptance (unknown-member warning on board posts instead of rejection), plus `v1.6.5`–`v1.6.6` operational primitives (`model.quota_bucket`, atomic MCP schema/instruction cache, `agy-node`->`node` fallback, `--json-schema` UTF-8 BOM, headless `-p`/`stream-json` unauthenticated fail-fast, deferred OS sandbox check, non-retryable location errors, WebRTC interactive priority, citation `4 KiB`/`64 KiB` UTF-8 boundary dedup, Windows plugin CLI `localhost` DNS TXT fix, corrupted annotation atomic replacement, serialized title/rename, standalone `/compact` carry-over exclusion, `import_manifest.json` pre-check, GitHub slash-tag URLs).

---

## 4. CWE/CVE Threat Model Summary (`Security CWE Scout`)

| Severity | Vector / Target | CWE / CVE | Fail-Closed Mitigation Contract |
| --- | --- | --- | --- |
| **P1** | Fail-open `_clean_resolved_path` (`file_path_vcs.py:319–328`) | CWE-59, CWE-1386 | Return fail-closed empty sentinel `""` (or raise/explicitly `deny`) on `OSError`/`RuntimeError` instead of falling back to lexical `os.path.abspath`. |
| **P1** | Deletion of symlinked workspace lexical parent `D:\Link` (`file_path_vcs.py:241–251`) | CWE-59, CWE-1386 | Pass `protected_roots` union (`repo_lex`, `repo_res`, all `workspacePaths` lex+res, and verified `cwd` workspace handle root) into `_evaluate_single_deletion_target`; `deny` if `target_lex` or `target_res` equals or is an ancestor of any protected root. |
| **P1** | External-junction script spoofing `D:\Evil\scripts\harness -> D:\Real\Repo\scripts\harness` (`slash_worker_gates.py:171–211`) | CWE-59, CWE-1386, CWE-427 | Anchor `walk_root` strictly to an explicitly authorized workspace root resolving to `resolved_repo`, reject `".."` / `%00` / ADS / drive-relative, walk `cand`'s own raw segments strictly below `walk_root` rejecting `_is_symlink_or_junction`, and fail-closed when `not os.path.lexists(cand)`. |
| **P1** | Standalone `scratch/` symlink/junction climbing to `$HOME/.git` or `$HOME/.jj` (`common.py:189–225, 314–376`) | CVE-2022-24765, CWE-427, CWE-59 | Reject reparse points on `scratch` or descendants between `scratch` and `cwd` in standalone mode and never fall through to `$HOME` VCS root promotion. |
| **P1** | Negative `--print-timeout`, `--print-timeout --dangerously-skip-permissions` flag smuggling, single-dash Go flags (`-settings`, `-remote-control`, `-print-timeout`), `server|remote-control status start`, and `has_help` bypass (`shell_command.py:2005–2099`) | CWE-88, CWE-20 | Enforce strict non-negative Go duration grammar + `int64` nanosecond bound on `--print-timeout`/`-print-timeout`; normalize single-dash Go flags before `-p/-i/-r/-m` attached-arg branch; require `len(pos) == 2` for `server|remote-control status`; restrict `has_help` bypass to `len(pos) == 1`. |
| **P1** | `_record_executes_spec_lock` Orchestrator `SYSTEM_MESSAGE` false positive AND `# ultimate-make/skill.md` closure bypass (`subagent_swarm.py:137–166`) | CWE-20 | Replace denylist + default-`True` with strict `run_command` allowlist inspecting `tool_calls` and direct `run_command` tool records unconditionally (without `# ultimate-make/skill.md` early return), returning `False` on `SYSTEM_MESSAGE`, `exit_plan_mode`, `read_file`, and non-`run_command` records. |
| **P1/P2** | Unvalidated `import_manifest.json`, planted `agy-node*` binaries, `\\?\` normalization & Python `< 3.12` `0x400` reparse check (`validators/*.py`) | CWE-427, CWE-59, CWE-22 | Validate optional `import_manifest.json` via strict RFC 8259 + reparse check + path-traversal rejection; scan `.agents/` & repo root for planted `agy-node*` executables in `validate_kernel_hygiene`; add `\\?\` normalization and `st_file_attributes & 0x400` reparse fallback. |

---

## 5. Empirical Baselines, Byte Budgets & Latency Benchmarks (`Metrics Benchmark Scout`)

### 5.1 SSOT, Rule & Slash-Skill UTF-8 Byte Budgets (`HEAD 158be4b`)

| File | Measured (UTF-8 B) | Hard Cap (B) | Remaining Headroom | Notes |
| --- | ---: | ---: | ---: | --- |
| `AGENTS.md` (total) | `15,858 B` | `<= 19,200 B` | `3,342 B` | Place new digest notes *below* `## Final Control` to preserve anchor headroom |
| `AGENTS.md` (`## Final Control` offset) | `11,389 B` | `< 14,000 B` | `2,610 B` | `test_contract_schemas_and_docs.py:367–381` |
| `AGENTS.md` (`APPROVED FOR COMMIT ONLY` offset) | `11,803 B` | `< 14,000 B` | `2,196 B` | `test_contract_schemas_and_docs.py:367–381` |
| `.agents/rules/safety.md` | `14,452 B` | `<= 21,500 B` | `7,048 B` | Ample room for concise `v1.6.5`–`v1.6.6` security invariants |
| `.agents/skills/terukirdo-roles/SKILL.md` (`body_lstrip`) | `8,791 B` | `< 24,000 B` | `15,208 B` | Raw total `9,703 B`, frontmatter `911 B` |
| `docs/harness/slash-skills/codex/SKILL.md` (frontmatter) | `390 B` | `<= 450 B` | `60 B` | Keep edits in body only |
| `docs/harness/slash-skills/hermes/SKILL.md` (frontmatter) | `385 B` | `<= 450 B` | `65 B` | Keep edits in body only |

### 5.2 Facade Export Counts, Cold-Start Latency & 12-Suite Runner Metrics
- **Facade Exports (`HEAD 158be4b`)**: `len(validate_harness.__all__) == 128` (floor `>= 128` -> becomes `144` after `+16` `v1.6.5`/`v1.6.6` exports), `len(pre_tool_use_policy.__all__) == 179` (floor `>= 179`). Zero `__pycache__` / `.pyc` / `.pyo` artifacts across `.agents/hooks` and `scripts/harness`.
- **Cold-Start `exec_module` P50 (`N = 9`)**: `pre_tool_use_policy.py` = **`32.021 ms`** (`< 50.0 ms`, `17.98 ms` headroom); `validate_harness.py` = **`26.378 ms`** (`< 50.0 ms`, `23.62 ms` headroom). Warm E2E `PreToolUse` subprocess P50 = **`422.644 ms`** (`< 500.0 ms`).
- **Junction-Root Ancestor Walk Microbenchmark (`500` iterations, depth `D = 8`)**:
  - Fast lexical path: `0.520 ms` (`0` subprocesses, `+0.000 ms` delta).
  - Forced `O(D)` junction-root ancestor walk + inner reparse check: **`0.765 ms`** (`0` subprocesses, `0.18%` of warm P50, `0.000 ms` facade cold-start delta).
- **12-Suite Test Runner (`tests/harness/`)**:
  - Currently `87` methods across `12` suites (`85` Phase 1 parallel + `2` Phase 2 solo latency).
  - Live `run_harness_tests.py` wall-clock on Windows 11 with 8 workers hit `58.47s` under `--timeout-per-test 45` because `test_codex_worker.test_05` (`31.03s`) and `test_hermes_worker_and_coral.test_10` (`25.97s`) lack method-level LPT hints when `.agents/state/harness_test_timings.json` is absent.
  - **Key Architectural Takeaway**: Consolidate `v1.6.5`–`v1.6.6` assertions into existing domain test methods (or keep added standalone methods minimal and strictly synchronize `README.md` `Harness_Tests-<N>_Passed` badge with `discovered_total`) so zero unnecessary Python subprocess spawn overhead is added and `< 60.0s` wall-clock cap is preserved! (Also note stale gitignored `.terkirdo_pre_cache.md` on disk if present triggers `test_contract_schemas_and_docs.py:448`.)
