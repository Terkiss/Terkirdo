# SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT: Terukirdo v6.0 Cross-Shell Env/Wrapper Security, Jujutsu (`.jj`) VCS Containment, Explicit `PreToolUse` Decision Guard, Validator & SSOT Alignment for Antigravity CLI v1.5.30 & Python SDK v0.1.24

- **SPEC ID**: `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`
- **Status**: `LOCKED CANDIDATE (Awaiting Master Phase 5 Approval)`
- **Baseline**: `Antigravity CLI v1.5.30 + google-antigravity Python SDK v0.1.24`
- **Date**: `2026-12-15`
- **Target Branch**: `20261201a`
- **Target Protocol**: `Terukirdo_Protocol_v6.0.md` (In-Place Constitutional Update on v6.0)
- **Research Bundle**: `docs/research/20261215_cli_v1530_sdk_v0124_alignment.md`
- **Risk Classification**: `Tier 3` (Modifies `.agents/hooks/*` runtime security boundaries and `.agents/rules/safety.md`)

---

## 1. Problem Definition

Antigravity CLI `v1.5.30` (`31` release items over `v1.5.29`, alongside **`google-antigravity` Python SDK `v0.1.24`**) updated workspace `PreToolUse` hook JSON decision semantics, hardened POSIX shell permission checks against execution-hijacking environment variables, added non-colocated Jujutsu (`.jj`) repository root discovery, excluded built-in skills from the `20,000`-token user customization budget, enabled `~` / `~/` / `~\` home expansion in customization JSON configs, switched `AGY_ADC_AUTH` and GCP pay-as-you-go sessions to live default-config model catalogs, aligned `/context` and `Usage Indicators` (`ctx 42%`) to `AGY_CLI_AUTO_COMPACT_OVERRIDE`, updated Streamable HTTP MCP `User-Agent` to `antigravity-client/<version>` with bundled Python MCP fallback, enforced fail-closed browser MCP `execute_url` / `actuation_allowed_urls` URL policies, honored `settings.json` `permissions` in `agy acp`, and made `agy conversations compact` roll back `-shm`/`-wal` atomically.

An empirical multi-model security and compatibility audit against live `agy 1.5.30` uncovered seven concrete engineering and security gaps in the `v1.5.29` Terukirdo v6.0 repository:

1. **`P1-G1` (Slash-Valued Env-Prefix Verb-Masking Bypass — `CWE-184`, `CWE-78`)**: At all five environment-prefix loops in `.agents/hooks/pre_tool_use_policy.py` (`L1383`, `L1418`, `L2744`, `L2813`, `L2881`), tokens are recognized as assignments only when `"=" in lead and not ("/" in lead or "\\" in lead)`. Whenever an assignment RHS contains `/` or `\` (`FOO=/x git reset --hard`, `FOO=/x rm -rf .git`, `FOO=/x git clean -fdx`, `env FOO=/x git reset --hard`, `bash -c "FOO=/x rm -rf .git"`), the assignment token itself becomes verb `x`, bypassing **100% of `DENY`, `FORCE_ASK`, `cwd`, and `READ_ONLY_ROLES` checks**.
2. **`P1-G2` (Cross-Shell Execution-Hijacking Env-Var Injection — `CWE-454`, `CWE-78`)**: While upstream `v1.5.30` demotes POSIX prefix allow-rules on execution-hijacking environment variables, `pre_tool_use_policy.py` currently skips POSIX prefixes without inspecting variable names, misparses spaced PowerShell `$env:X = "v"` as verb `env:x -> allow`, and skips assignment-only segments (`LD_PRELOAD=/x.so; git status`). Consequently, `READ_ONLY_ROLES` currently allow arbitrary code execution and file writes via `$env:GIT_EXTERNAL_DIFF='calc'; git diff`, `$env:GIT_CONFIG_COUNT=1 ... git status`, `GIT_TRACE=/abs/target.py git --version`, `NODE_OPTIONS="--import=data:..." node --test`, `LD_PRELOAD=x.so git status`, `export GIT_EXTERNAL_DIFF=...; git diff`, and `cmd /c "set GIT_EXTERNAL_DIFF=... & git diff"`.
3. **`P1-G3` (Transparent Wrapper & PowerShell Dynamic Call `& $var` Indirection — `CWE-78`, `CWE-184`)**: PowerShell dynamic call-operator indirection (`$g='git'; & $g reset --hard`) currently returns `allow` even in `READ_ONLY_ROLES`, and transparent POSIX execution wrappers (`nice`, `timeout 60`, `command`, `builtin`, `exec`, `nohup`, `time`, `stdbuf`, `setsid`, `env -a <name>`, `env -- NAME=VAL`) bypass verb inspection.
4. **`P2-G4` (Non-Colocated Jujutsu `.jj` Root Discovery & `.jj`/`.hg`/`.svn` VCS Boundary Gap — `CWE-73`, `CWE-15`)**: `.agents/hooks/common.py` (`find_repo_root`, `resolve_repo_root`) invokes `git rev-parse` without checking non-colocated `.jj` roots (both primary `.jj/repo/` directories and `jj workspace add` `.jj/repo` pointer files), `_is_git_internal_segment` protects only `.git`/`GIT~n` (allowing `rm -rf .jj`, `Remove-Item -Recurse -Force .jj.`, `write_file` to `.jj/repo/config.toml` or `JJ~1/x`), `READ_ONLY_ROLES` lack `jj` `--ignore-working-copy` enforcement, and `stop_quality_gate.py` lacks a `.jj`-only non-`.git` bypass.
5. **`P2-G5` (Persistent `.git/config` / Ref Mutation & Hook `fsmonitor`/`textconv` Execution — `CWE-284`, `CWE-78`)**: Write-role `check_command_line` allows `git config core.fsmonitor <cmd>`, `git config --global ...`, and `git update-ref -d HEAD`; planted `core.fsmonitor`, `diff.external`, or `diff.<drv>.textconv` hooks then execute inside `stop_quality_gate.py` and Read-Only `git` calls while remaining invisible to `git status` and `git diff`.
6. **`P2-G6` (`v1.5.30` `PreToolUse` Omitted-`"decision"` Default-Allow Wire Change & `PreToolUse` Matcher Guard — `CWE-636`, `CWE-693`)**: In `v1.5.30`, workspace `PreToolUse` hooks exiting `0` with JSON omitting `"decision"` (such as `{}`) now **default to `"allow"`** (whereas org-required hooks fail closed), requiring an AST-verifiable single exit funnel (`respond_pre_tool_decision`) in `pre_tool_use_policy.py`. Simultaneously, `scripts/harness/validate_harness.py:validate_hooks_config` does not enforce `run_command` or all `6` `FILE_WRITE_TOOLS` on `terukirdo-safety-policy.PreToolUse`.
7. **`P3-G7` (Byte-Budget Headroom, `test_cli_v1529` Ceiling/Heading Traps & SSOT Drift)**: `.agents/rules/safety.md` stands at `21,476` B (only `24` B below the `21,500` B assertion in `test_cli_v1529_sdk_alignment.py:914`); `test_cli_v1529_sdk_alignment.py:895` pins the literal `AGENTS.md` heading `"## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest"`; `test_cli_v1529_sdk_alignment.py` lines `1146` and `1149` hardcode `122` discovered tests; `Terukirdo_Protocol_v6.0.md` line `845` contains a literal three-slash example token; and `validate_harness.py` lacks `AGY_CLI_V1530_*` constants.

---

## 2. Research & Global Benchmark

All primary-source citations (`25+` official URLs), live `agy 1.5.30` telemetry, CWE proof-of-concept audits, and 31-item release deltas are archived in `docs/research/20261215_cli_v1530_sdk_v0124_alignment.md`.

1. **Phase 2 Multi-Model Swarm Execution & Pre-Phase-4 Teardown**:
   - Dispatched four cross-provider scouts on the Swarm Board under Master Decision `1-A` (`0` narrator/monitor workers): `rfc-scout` (`gemini-4-neon-xhigh`, `#8`), `oss-scout` (`claude-sonnet-5-5-high`, `#5`), `cve-scout` (`claude-opus-5-5-high`, `#7`), and `bench-scout` (`gemini-4-hydrogen-xhigh`, `#6`), followed by five Phase 3 adversarial conference personas (`architect`, `implementer`, `red-team`, `ux-lead`, `qa-lead`, `#14`–`#24` with verified `0` Round 1 pre-post board reads).
   - All `9` planning swarm workers (`4` scouts + `5` conference personas) were terminated via `swarm{action:"kill"}` to `0` active swarm workers prior to Phase 4 artifact authoring.
2. **Verified Upstream & Live Environment Facts**:
   - Live `agy --version` is `1.5.30`; `agy models` exposes the exact `20` active frontier slugs (`14` Gemini 4 + `6` Claude 5.5) with `0` overlap against the `7` retired standalone slugs; PyPI `google-antigravity` remains at `0.1.24` (`Requires-Python >= 3.10`).
   - Live `agy plugin validate <bundle> --strict --json` on `agy 1.5.30` exits `0` (`findings == []`, `agents=0`, `hooks=3`, `rules=4`, `skills=20`), and all `122` baseline harness tests pass.
3. **Cross-Ecosystem Benchmark Conclusions**:
   - Benchmarking against **IEEE Std 1003.1-2024 (POSIX.1-2024)**, **OpenAI Codex CLI `rust-v0.177.4`**, **Anthropic Claude Code `v2.1.346`**, **Jujutsu VCS `v0.48.0`**, and **MCP `2025-06-18`** confirms that cross-OS policy hooks must: (a) parse assignment prefixes strictly by LHS identifier (`^[A-Za-z_][A-Za-z0-9_]*\+=?`) regardless of `/` or `\` in RHS values, (b) enforce case-insensitive execution-hijack variable checks across both POSIX (`NAME=VAL`, `env`, `export`, `declare`) and Windows (`$env:`, `Env:`, `set`, `setx`, `[Environment]::SetEnvironmentVariable`), (c) detect non-colocated `.jj` roots (`.jj/repo` directory or pointer file) without widening `.git` ceiling boundaries, and (d) funnel `100%` of `PreToolUse` responses through an explicit `"decision"` validator.

---

## 3. Architecture & Conference Decisions

### 3.1 Master's Confirmed Phase 1 Decisions (`확정 결정:`)

- **확정 결정 1-A (Roster & Execution Engine)**: Execute UltimateMake Phase 2–3 using Mode 2 Multi-Model Pinned Swarm (`20` live slugs, terminated via `kill` to `0` active workers prior to Phase 4), followed by Zero-Tax `invoke_subagent(TypeName="self", Model="inherit|pro|flash")` execution in Phase 6.
- **확정 결정 2-A (Full Hook Security, Validator & SSOT `v1.5.30` Alignment)**: Implement cross-shell execution-hijacking env/wrapper defenses, explicit `PreToolUse` `decision` schema enforcement, Jujutsu (`.jj`) root detection & VCS protection, `validate_harness.py` `AGY_CLI_V1530_*` constants & `terukirdo-safety-policy` matcher checks, and full SSOT/skill/persona `v1.5.30` synchronization while keeping `scripts/harness/sync_harness.py` and `.agents/hooks.json` strictly `0-diff`.
- **확정 결정 3-A (Baseline Test Integrity & Authorized 2-Line `test_cli_v1529` Relaxation)**: Freeze all `20` prior baseline test files (`UNTOUCHED_19_BASELINE_TEST_FILES` + `test_cli_v1523_sdk_alignment.py`) at `0-diff`, authorize strictly the `2`-line ceiling/badge relaxation in `tests/harness/test_cli_v1529_sdk_alignment.py` (`L1146` and `L1149`), and add the `8`-test canonical suite `tests/harness/test_cli_v1530_sdk_alignment.py` (`122 + 8 = 130` total passing tests).
- **확정 결정 4-A (Constitutional Protocol & Branch Binding)**: Update `Terukirdo_Protocol_v6.0.md` in place on current branch `20261201a`, leaving the pre-existing unstaged `.terkirdo_pre_cache.md` (`SHA-256: b3626ffd7922b54e9184eec5845f493407c0194f545ee62da415101ee718ae06`) completely untouched.

### 3.2 Five Locked Phase 3 Round 2 Consensus Decisions (`architect`, `implementer`, `red-team`, `ux-lead`, `qa-lead` — Swarm Board `#14`–`#24`)

1. **Consensus C1 (LHS-Identifier Env Unwrapper, Transparent Wrapper Peeling, Dynamic `& $var` Guard & Cross-Shell Hijack Matrix)**:
   - Replace all `5` slash-sensitive `=` checks in `.agents/hooks/pre_tool_use_policy.py` (`L1383`, `L1418`, `L2744`, `L2813`, `L2881`) with LHS-identifier matching (`ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")` and `ENV_BUILTIN_BASH_FUNC_RE = re.compile(r"^BASH_FUNC_[^=/\\]+=", re.IGNORECASE)`) inside a shared `_consume_leading_env_and_wrappers` helper.
   - Peel chained env prefixes and transparent wrappers with exact option arity: `env` (`--` continues `NAME=VAL` consumption; `-`, `-i`, `-0`; 2-arg `-u`/`--unset`, `-C`/`--chdir` [`cwd_mutated=True`], `-P`/`--altpath`, `-a`/`--argv0`, signal flags; bundled short flags `-iS`/`-iC`/`-iu`/`-ia`; `-S`/`--split-string` recursing on `f"env {sp}"` with `shell_mode=inherited_mode`), `command` (unwrap when flags exclude `-v`/`-V`), `builtin`, `exec` (skip `-c`, `-l`, 2-arg `-a <name>`), `nice` (skip `-n <adj>` / `--adjustment=...` / `-<digits>`), `nohup`, `setsid`, `time` (skip `-p`; deny `-o`/`--output` in RO), `timeout` (skip flags `-k`/`-s` + consume `1` mandatory `<duration>` positional), `stdbuf` (skip `-i`/`-o`/`-e`), and `sudo`/`doas`/`runas` (`deny` in `READ_ONLY_ROLES`; `force_ask` + unwrap in write roles so `sudo rm -rf /` stays `deny`), plus post-prefix `( ... )` / `{ ... }` grouping unwrap and `shell_mode=inherited_mode` on `xargs` recursion.
   - When PowerShell `&` or `.` invokes a dynamic variable token whose dequoted basename contains `$` or `$(` (`$g='git'; & $g reset --hard`, `. $script`), return `deny` in `READ_ONLY_ROLES` and `force_ask` in write roles; static literal/path invocations (`& '.\x.ps1'`, `& .\venv\Scripts\python.exe`, `& 'git' reset --hard`) resolve to the target verb and continue normal checks (`& 'git' reset --hard -> deny`).
   - Run unified `_scan_env_assignments` **before** `if verb_idx >= len(tokens):` across POSIX prefixes, `env`, `export`/`declare`/`typeset`, PowerShell `$env:NAME = ...` / `${env:NAME} = ...` (on `seg_masked` so `$env:VAR` reads like `echo $env:PYTHONPATH`, `curl "http://$env:ANTIGRAVITY_LS_ADDRESS/x"`, `rg`, and `git log -S` produce `0` false positives), PowerShell `Set-Item`/`New-Item`/`Set-Content`/`Add-Content` `Env:...`, `[System.Environment]::SetEnvironmentVariable`, `cmd` `set [/a|/p] ["]NAME=VAL["]`, and `setx`:
     - **`CONTROL_PLANE_ENV_NAMES`** (`ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CSRF_TOKEN`) -> **`deny` across ALL roles**.
     - **`EXEC_HIJACK_ENV_NAMES` & `EXEC_HIJACK_ENV_PREFIXES`** (case-insensitive: prefixes `LD_`, `DYLD_`, `GIT_CONFIG`, `GIT_SSH`, `GIT_TRACE`, `BASH_FUNC_`, `NPM_CONFIG_`, `COR_PROFILER`, `CORECLR_PROFILER`; exact names `PATH`, `PATHEXT`, `HOME`, `USERPROFILE`, `XDG_CONFIG_HOME`, `COMSPEC`, `PSMODULEPATH`, `BASH_ENV`, `ENV`, `PROMPT_COMMAND`, `SHELLOPTS`, `BASHOPTS`, `PS4`, `CDPATH`, `ZDOTDIR`, `GLOBIGNORE`, `GIT_EXTERNAL_DIFF`, `GIT_ASKPASS`, `SSH_ASKPASS`, `GIT_EXEC_PATH`, `GIT_PAGER`, `PAGER`, `GIT_EDITOR`, `GIT_SEQUENCE_EDITOR`, `EDITOR`, `VISUAL`, `GIT_TEMPLATE_DIR`, `GIT_PROXY_COMMAND`, `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR`, `GIT_INDEX_FILE`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `JJ_CONFIG`, `JJ_EDITOR`, `NODE_OPTIONS`, `NODE_PATH`, `NODE_REPL_EXTERNAL_MODULE`, `PYTHONPATH`, `PYTHONSTARTUP`, `PYTHONHOME`, `PYTHONINSPECT`, `PYTHONUSERBASE`, `PYTHONBREAKPOINT`, `PYTHONWARNINGS`, `BROWSER`, `PERL5OPT`, `PERL5LIB`, `PERL5DB`, `RUBYOPT`, `RUBYLIB`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS`, `DOTNET_STARTUP_HOOKS`, `COR_ENABLE_PROFILING`, `CORECLR_ENABLE_PROFILING`, `COMPLUS_ENABLEPROFILING`, `OPENSSL_CONF`, `OPENSSL_ENGINES`, `OPENSSL_MODULES`, `GCONV_PATH`, `HOSTALIASES`, `LESSOPEN`, `LESSCLOSE`) -> **`deny` in `READ_ONLY_ROLES`** (alongside `set`/`unset`/`set-variable`/`sv`/`setx`/`export`/`declare`/`typeset` session mutations in RO when assigning restricted vars or persistent state) and **`force_ask` in write roles** (appended to `sub_results` so `deny > force_ask > allow` preserves `deny` on `LD_PRELOAD=/x.so git reset --hard`).
     - **Benign variables** (`CI`, `NO_COLOR`, `FORCE_COLOR`, `CLICOLOR`, `CLICOLOR_FORCE`, `COLORTERM`, `TERM`, `TZ`, `LANG`, `LC_*`, `PYTHONDONTWRITEBYTECODE`, `PYTHONUTF8`, `PYTHONIOENCODING`, `PYTHONUNBUFFERED`, `PYTHONHASHSEED`, `TERUKIRDO_EVOLVE_CONFIRM`, `NODE_ENV`, and arbitrary non-hijack `FOO=/x`) -> **`allow`**.

2. **Consensus C2 (Jujutsu `.jj` Closest-Ancestor Root Detection, Symmetric VCS Shield, `git config`/Ref Guards & Hook `-c core.fsmonitor=false`)**:
   - In `.agents/hooks/common.py`: add `_is_jj_root(cand)` (`(cand / ".jj").is_dir() and ((cand / ".jj" / "repo").exists() or (cand / ".jj" / "working_copy").is_dir())`, supporting both primary `.jj/repo/` directories and `jj workspace add` `.jj/repo` pointer files). In `find_repo_root` and `resolve_repo_root`, walk ancestors closest-first: if a directory satisfies `_is_jj_root(cand)` before any `.git` entry is encountered (and `(cand / ".git").exists()` is `False`), return `unwrap_customization_dir(cand)` immediately **without spawning a failing `git` probe**; when `.git` exists (or no `.jj` exists), preserve `git -c core.fsmonitor=false rev-parse --show-toplevel` so `safe.directory`, `GIT_CEILING_DIRECTORIES`, and `standalone_non_git_ws` never widen write boundaries.
   - In `.agents/hooks/pre_tool_use_policy.py`: generalize `_is_git_internal_segment` to `_is_vcs_internal_segment` covering `VCS_INTERNAL_NAMES = {".git", ".jj", ".hg", ".svn"}` and `VCS_SHORTNAME_RE = re.compile(r"^(?:git|jj|hg|svn)~\d+$", re.IGNORECASE)` (after stripping NTFS ADS `:...` and trailing dots/spaces) across `check_file_write` and deletion canonicalization (`.gitignore`, `.jjignore`, `tmp/remote.git` stay `allow`).
   - In `READ_ONLY_ROLES`: keep `git config`, `git update-ref`, and `git symbolic-ref` as `deny`; allow `jj` strictly for `--version`/`-V`/`--help`/`-h`/`version`/`help` or when `--ignore-working-copy` (`--no-commit-working-copy`) is passed with zero `--config*` flags and read-only subcommands (`status`, `st`, `log`, `diff`, `show`, `evolog`, `obslog`, `file list|show|annotate`, `op log|show`).
   - In write roles: allow read-only `git config` (`--get*`, `--list`, `-l`, `--show-origin`, `--show-scope`, `get`, `list`, `-h`/`--help`, single-key read) and 1-arg read `git symbolic-ref` (`--short`, `-q`); **`deny`** mutating `git config` with `--global`/`--system`/outside-repo `--file` or persistent execution keys (`core.hookspath`, `core.fsmonitor`, `core.sshcommand`, `core.gitproxy`, `core.askpass`, `core.pager`, `core.editor`, `sequence.editor`, `diff.external`, `diff.*.textconv`, `diff.*.command`, `merge.*.driver`, `credential.helper`, `gpg*.program`, `alias.*`, `filter.*`, `include.path`, `includeif.*`, `protocol.*.allow`, `*uploadpack*`, `*receivepack*`), `jj config set --user`/`--repo` execution keys, `git update-ref` (except `-h`/`--help`), and mutating `git symbolic-ref` (`-d`/`--delete`/`-m`/`>=2` args); emit **`force_ask`** on remaining local `git config` writes and `git -c <exec_key>=...` / `--exec-path*` / `--config-env*` (`git -c core.quotepath=false` and `-c core.fsmonitor=false` remain `allow`).
   - Pass `-c core.fsmonitor=false` to internal `git` invocations in `common.py`, `post_tool_use_review.py`, and `stop_quality_gate.py` (plus `--no-ext-diff --no-textconv` on `git diff --check` in `stop_quality_gate.py`). In `stop_quality_gate.py`, when `_is_jj_root(root)` is `True` and `not (root / ".git").exists()`, emit clean `_emit_stop_decision(payload, "allow", ..., legacy_status="passed")` while keeping `run_git_diff_check` strictly fail-closed (`False` on error) on `.git` repositories.

3. **Consensus C3 (`v1.5.30` Explicit-`"decision"` Wire Funnel, `AGY_CLI_V1530_*` Catalog & `terukirdo-safety-policy` Matcher Completeness)**:
   - Add `VALID_PRE_TOOL_DECISIONS = frozenset({"allow", "deny", "ask", "force_ask"})` and `respond_pre_tool_decision(decision: str, reason: str = "")` in `.agents/hooks/common.py` (failing closed to `"deny"` if `decision` is missing, empty, or outside `VALID_PRE_TOOL_DECISIONS`, ensuring non-empty `reason` on non-`"allow"`, and emitting 7-bit ASCII JSON `{"decision", "reason"}` with `exit 0`). Route `100%` of `pre_tool_use_policy.py` exits through `respond_pre_tool_decision` (`0` direct `respond_json` calls in `pre_tool_use_policy.py`, verified via Python `ast`).
   - In `scripts/harness/validate_harness.py`: export `AGY_CLI_V1530_{RETIRED_STANDALONE_SLUGS,GEMINI_MODELS,EXTERNAL_MODELS,CATALOG_MODELS}` `frozenset` constants (`20` active slugs = `14` Gemini 4 + `6` Claude 5.5, `7` retired slugs, `100%` retention of `V1529`/`V1528`/`V1523`/`V1520`/`V1516`/`V1512`/`V157`), and inside `if policy_name == "terukirdo-safety-policy" and key == "PreToolUse" and has_valid_group_matcher:` enforce all `11` gated tools (`run_command`, `write_file`, `edit_file`, `notebook_edit`, `write_to_file`, `replace_file_content`, `multi_replace_file_content`, `invoke_subagent`, `define_subagent`, `run_workflow`, `swarm`), leaving custom third-party policies (`downstream-lint-gate`) untouched.

4. **Consensus C4 (Byte-Budget Compression, Verbatim `AGENTS.md` Heading Anchor & Zero Three-Slash URI Discipline)**:
   - Keep `AGENTS.md` `<= 19,200` B (`< 20,000` B template cap, no BOM, zero `<!--`, single-line YAML `description <= 1,024` B), preserve `## Final Control` and `APPROVED FOR COMMIT ONLY` `< 14,000` B, and retain the exact heading `"## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest"` verbatim (`0-diff` on `test_cli_v1529_sdk_alignment.py:894-897`) while adding `v1.5.30`, `AGY_CLI_V1530_CATALOG_MODELS`, `respond_pre_tool_decision`, `.jj`, and cross-shell env-hijack digest tokens alongside all `v1.5.23`/`v1.5.29` baseline tokens.
   - Deduplicate ~`1,100`–`1,400` B of repeated prose in `.agents/rules/safety.md` (`21,476` B -> target `<= 20,900` B, strictly `<= 21,500` B, no BOM) while preserving all `11` tested tokens (`2026-11-30`, `86.8%`, `v1.5.23`, `v1.5.29`, `rootConversationId`, `overwriteResult`, `#2185`, `scripts/hermes_guest.py`, `-t ""`, `--preflight`, `(quota_exceeded)`) and adding `v1.5.30` rules.
   - Reword the literal three-slash prose example at `Terukirdo_Protocol_v6.0.md` line `845` to `로컬 절대경로 URI`, keep zero three-slash local file URIs across every `.md` file in the repository, and add compact `v1.5.30` version alignment across all `13` SSOT/harness/reference/skill docs and all `9` `.agents/skills/terukirdo-roles/personas/*.md`.

5. **Consensus C5 (Execution Card Disjointness, Memory-Sync Sequencing Invariant & `.terkirdo_pre_cache.md` Guard)**:
   - Partition all `34` target files across `4` strictly disjoint Execution Cards (`CARD-V1530-01`..`CARD-V1530-04`, `0` overlapping paths).
   - In `CARD-V1530-04`, update `MEMORY.md` and `docs/Terukirdo_Trajectory.txt` **prior to** running full `unittest` discovery so `tests/harness/test_stop_hook.py:test_stop_hook_tier0_passed` sees `memory_synced == True` on the modified working tree, and verify `.terkirdo_pre_cache.md` remains unstaged with SHA-256 `b3626ffd7922b54e9184eec5845f493407c0194f545ee62da415101ee718ae06`.

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (`34` Disjoint Files Across `4` Execution Cards)

- **Card 1 (`CARD-V1530-01` — Tier 3, `6` Files)**:
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/post_tool_use_review.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `.agents/rules/safety.md` (`<= 21,500` UTF-8 bytes, target `<= 20,900` B, no BOM)
  - `scripts/harness/validate_harness.py`
- **Card 2 (`CARD-V1530-02` — Tier 2, `8` Files)**:
  - `AGENTS.md` (`<= 19,200` UTF-8 bytes, no BOM, zero `<!--`, anchors `< 14,000` B)
  - `Terukirdo_Protocol_v6.0.md`
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
  - `docs/harness/event-map.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
- **Card 3 (`CARD-V1530-03` — Tier 2, `14` Files)**:
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/personas/*.md` (`9` role persona templates)
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
- **Card 4 (`CARD-V1530-04` — Tier 2 + Final Approach Control, `6` Files)**:
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
  - `README.md` (`Harness_Tests-130_Passed`)
  - `tests/harness/test_cli_v1529_sdk_alignment.py` (**strictly `2` authorized line edits ONLY**: line `1146` `self.assertGreaterEqual(discovered_total, 122)` and line `1149` `self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)`)
  - `tests/harness/test_cli_v1530_sdk_alignment.py` (new `8`-test canonical regression suite)
- **Phase 4 Planning Artifacts (Authored Prior to Phase 5 Approval Gate)**:
  - `docs/research/20261215_cli_v1530_sdk_v0124_alignment.md`
  - `docs/specs/20261215_cli_v1530_sdk_v0124_alignment.spec.md`

### 4.2 Out-of-Scope & Strictly Protected `0-diff` Files

- `scripts/harness/sync_harness.py` (`0-diff` vs `HEAD`)
- `.agents/hooks.json` (`0-diff` vs `HEAD`)
- `.terkirdo_pre_cache.md` (left unstaged and untouched at pre-existing SHA-256 `b3626ffd7922b54e9184eec5845f493407c0194f545ee62da415101ee718ae06` per Decision `4-A`)
- All `20` untouched baseline test files in `UNTOUCHED_20_BASELINE_TEST_FILES` (`0-diff` vs `HEAD`): the `19` files in `UNTOUCHED_19_BASELINE_TEST_FILES` plus `tests/harness/test_cli_v1523_sdk_alignment.py`
- `.agents/rules/documentation.md`, `.agents/rules/evidence.md`, `.agents/rules/planning.md`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `docs/archive/**`, and `.git/**`
- Third-party Python packages (`0` non-stdlib imports in core harness/hook/skill scripts), UTF-8 BOMs, three-slash local file URIs, or `git commit` / `git push` inside the Ralph Loop

---

## 5. Data & Deterministic State Machine

### 5.1 Env-Assignment Unwrapper, Wrapper Peeling & Cross-Shell Hijack Matrix

| Input State | Shell Construct / Variable Class | Active Role | Output JSON Decision | Exit Code |
|---|---|---|---|---|
| Slash-Valued Env Prefix + Gated Command | `FOO=/x git reset --hard`, `FOO=C:\tmp rm -rf .git`, `env FOO=/x git clean -fdx`, `env -- FOO=/x rm -rf .`, `bash -c "FOO=/x git reset --hard"` | Any Role (`READ_ONLY_ROLES` or Write) | `{"decision": "deny", "reason": "<unwrapped verb/target violation>"}` | `0` |
| Control-Plane Env Tampering | Assignment to `ANTIGRAVITY_LS_ADDRESS` or `ANTIGRAVITY_CSRF_TOKEN` via POSIX prefix, `env`, `export`, `set`, `$env:`, `Env:`, or `[Environment]::SetEnvironmentVariable` | Any Role (`READ_ONLY_ROLES` or Write) | `{"decision": "deny", "reason": "<control-plane env tampering blocked>"}` | `0` |
| Execution-Hijacking Env Assignment (`EXEC_HIJACK_ENV_*`) | `LD_*`, `DYLD_*`, `GIT_CONFIG*`, `GIT_EXTERNAL_DIFF`, `GIT_SSH*`, `GIT_TRACE*`, `BASH_ENV`, `ENV`, `NODE_OPTIONS`, `PYTHONPATH`, `PYTHONSTARTUP`, `PATH`, `HOME`, `XDG_CONFIG_HOME`, `JJ_CONFIG`, `DOTNET_STARTUP_HOOKS`, `LESSOPEN` (POSIX prefix, `env`, `env -S`, `export`/`declare`, `$env:VAR = ...`, `Env:`, `cmd` `set`) | `READ_ONLY_ROLES` | `{"decision": "deny", "reason": "<Read-Only execution-hijack env blocked>"}` | `0` |
| Execution-Hijacking Env Assignment (`EXEC_HIJACK_ENV_*`) | Same `EXEC_HIJACK_ENV_*` assignment paired with an otherwise allowed command (`PYTHONPATH=src pytest`, `NODE_OPTIONS=--max-old-space-size=4096 npm test`, `LD_PRELOAD=x.so ./app`) | Write Role (`agy-worker`, `legion-worker`) | `{"decision": "force_ask", "reason": "<one-time execution-env confirmation>"}` (`deny` wins if command itself is `deny`) | `0` |
| Benign Env Assignment or `$env:VAR` Read Reference | `CI=1`, `NO_COLOR=1`, `TERM=dumb`, `TZ=UTC`, `LANG=C.UTF-8`, `LC_ALL=C`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, `$env:TERUKIRDO_EVOLVE_CONFIRM = "1"`, `FOO=/x git status`, `echo $env:PYTHONPATH`, `rg LD_PRELOAD docs/`, `git log -S GIT_EXTERNAL_DIFF` | Any Role (with allowed command) | `{"decision": "allow", "reason": ""}` | `0` |
| Transparent Wrapper / Dynamic Call `& $var` | `nice -n 10 git reset --hard`, `timeout 60 rm -rf .git`, `command git push` (unwraps to inner command); `& $g reset --hard` or `. $script` (dynamic `$` basename) | `READ_ONLY_ROLES` -> `deny`; Write Role -> inner verdict (`deny` on destructive command, `force_ask` on dynamic `& $var`) | `{"decision": "deny"\|"force_ask", "reason": "..."}` | `0` |

### 5.2 Jujutsu (`.jj`) VCS Root, Internal Directory Shield & Git Config/Ref Matrix

| Target / Command Surface | Condition | Active Role | Deterministic Outcome |
|---|---|---|---|
| `common.py` (`find_repo_root` / `resolve_repo_root`) | Ancestor has `.jj/` dir + (`.jj/repo` dir/file OR `.jj/working_copy/` dir) and no `.git` before or at that ancestor | All Hooks | Returns `unwrap_customization_dir(jj_root)` directly (`0` failing `git` probes; colocated/standard `.git` uses `git -c core.fsmonitor=false rev-parse --show-toplevel`) |
| `check_file_write` & Deletion Canonicalizer | Path contains canonical `.git`, `.jj`, `.hg`, `.svn`, or `(?i)^(?:git\|jj\|hg\|svn)~\d+$` segment (after stripping `:stream` ADS and trailing `. `) | Any Role | `{"decision": "deny", "reason": "<VCS internal metadata protected>"}` (`.gitignore`, `.jjignore`, `tmp/remote.git` stay `allow`) |
| `jj` CLI Invocation | `--version`/`-V`/`--help`/`-h`/`version`/`help`, OR `--ignore-working-copy` (`--no-commit-working-copy`) + read subcommand (`status`, `st`, `log`, `diff`, `show`, `evolog`, `obslog`, `file list\|show\|annotate`, `op log\|show`) + zero `--config*` | `READ_ONLY_ROLES` | `{"decision": "allow", "reason": ""}` (all other `jj` calls in `READ_ONLY_ROLES` -> `deny`) |
| `git config`, `git update-ref`, `git symbolic-ref` | Read-only `git config` (`--get*`, `--list`, `-l`, `--show-origin`, `get`, `list`, single-key read) or 1-arg `git symbolic-ref` -> `allow` in Write (`deny` in RO); `--global`/`--system`/outside-repo `--file`, RCE config keys (`core.fsmonitor`, `core.hooksPath`, `core.sshCommand`, `diff.external`, `alias.*`, `filter.*`, `include*`), `git update-ref`, mutating `git symbolic-ref` | Write Role (`READ_ONLY_ROLES` = all `deny`) | RCE/global `git config`, `git update-ref`, mutating `symbolic-ref` -> `deny`; local benign `git config` write & `git -c <exec_key>=...` -> `force_ask` |
| `stop_quality_gate.py` on `.jj`-Only Root | `_is_jj_root(root)` is `True` and `not (root / ".git").exists()` | `Stop` Hook | Emits `_emit_stop_decision(payload, "allow", ..., legacy_status="passed")`; `.git` roots run `-c core.fsmonitor=false` + `--no-ext-diff --no-textconv` fail-closed |

### 5.3 `PreToolUse` Explicit-`"decision"` Funnel & Validator `V1530` Matrix

| Component | Input / Condition | Deterministic Rule | Outcome |
|---|---|---|---|
| `common.respond_pre_tool_decision(decision, reason)` | Valid `decision in {"allow", "deny", "ask", "force_ask"}` vs empty/omitted/unknown `decision` | Unknown/empty `decision` coerced to `"deny"` with explicit non-empty ASCII `reason`; `0` direct `respond_json` calls in `pre_tool_use_policy.py` | Prevents `v1.5.30` workspace omitted-`decision -> "allow"` fail-open and satisfies org-required fail-closed hooks (`exit 0`) |
| `validate_harness.py` (`AGY_CLI_V1530_*`) | `GEMINI_MODELS` (`14`), `EXTERNAL_MODELS` (`6`), `RETIRED_STANDALONE_SLUGS` (`7`), `CATALOG_MODELS` (`20`) | `frozenset` equality with `AGY_CLI_V1529_*` / `V1528` / `V1523` / `V1520`; disjoint from `7` retired slugs | `0` validation errors |
| `validate_hooks_config` (`terukirdo-safety-policy.PreToolUse`) | Union of `matcher` tokens on `terukirdo-safety-policy.PreToolUse` vs custom third-party hook policies (`downstream-lint-gate`) | Requires `run_command` + all `6` `FILE_WRITE_TOOLS` + `invoke_subagent` + `define_subagent` + `run_workflow` + `swarm` strictly on `terukirdo-safety-policy.PreToolUse` | Missing gated tool on `terukirdo-safety-policy` fails; custom `downstream-lint-gate` passes (`0` baseline regressions) |

---

## 6. Machine-Verifiable Acceptance Criteria

Each acceptance criterion (`AC-1` through `AC-8`) maps 1:1 to `test_01` through `test_08` in `tests/harness/test_cli_v1530_sdk_alignment.py` (`122 + 8 = 130` total discovered tests -> `Harness_Tests-130_Passed`):

1. **AC-1 (`test_01` — `AGY_CLI_V1530_*` 20-Slug Catalog Parity & Live `agy 1.5.30` Verification)**:
   - **Given** `scripts/harness/validate_harness.py` exporting `V157`, `V1512`, `V1516`, `V1520`, `V1523`, `V1528`, `V1529`, and `V1530` catalog constants alongside an installed `agy` binary,
   - **When** `AGY_CLI_V1530_*` constants are evaluated, `validate_harness(strict=True, base_dir=REPO_ROOT)` runs, and live `agy --version` and `agy models` execute,
   - **Then** `AGY_CLI_V1530_CATALOG_MODELS == AGY_CLI_V1529_CATALOG_MODELS == AGY_CLI_V1528_CATALOG_MODELS == AGY_CLI_V1523_CATALOG_MODELS == AGY_CLI_V1520_CATALOG_MODELS` (`20` `frozenset` slugs = `14` Gemini 4 + `6` Claude 5.5, disjoint from `7` retired slugs), `validate_harness(strict=True)` returns `[]`, `agy --version` is `>= (1, 5, 30)`, and live `agy models` (when online) matches `AGY_CLI_V1530_CATALOG_MODELS`.

2. **AC-2 (`test_02` — Slash-Valued Env-Prefix Verb-Masking & Transparent Wrapper Regression)**:
   - **Given** `_consume_leading_env_and_wrappers` in `.agents/hooks/pre_tool_use_policy.py` replacing all five slash-sensitive `=` checks and unwrapping transparent POSIX wrappers and PowerShell `& $var` / `. $var` calls,
   - **When** `pre_tool_use_policy.py` evaluates `FOO=/x git reset --hard`, `FOO=/x rm -rf .git`, `FOO=C:\tmp rm -rf .`, `env FOO=/x git clean -fdx`, `env -- FOO=/x git reset --hard`, `env -a fake git reset --hard`, `bash -c "FOO=/x rm -rf .git"`, `nice -n 10 git reset --hard`, `timeout 60 rm -rf .git`, `command git push`, `$g='git'; & $g reset --hard`, `& 'git' reset --hard`, `FOO=/x git commit -m x`, and `FOO=/x git status` across Read-Only and Write roles,
   - **Then** all destructive/RO-violating slash-prefixed and wrapped commands return `deny`, write-role `FOO=/x git commit -m x` and dynamic `& $g` return `force_ask` (`deny` in `READ_ONLY_ROLES`), and `FOO=/x git status` plus static script paths (`& '.\run.ps1'`) return `allow`.

3. **AC-3 (`test_03` — Cross-Shell Execution-Hijacking Env Matrix & Zero False-Positive `$env:` Reads)**:
   - **Given** `_scan_env_assignments` inspecting POSIX prefixes, `env` / `env -S`, `export` / `declare` / `typeset`, PowerShell `$env:VAR = ...` / `${env:VAR} = ...` / `Set-Item Env:`, `[Environment]::SetEnvironmentVariable`, `cmd` `set`, and `setx`,
   - **When** commands set `CONTROL_PLANE_ENV_NAMES` (`ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CSRF_TOKEN`), `EXEC_HIJACK_ENV_*` (`LD_PRELOAD`, `DYLD_INSERT_LIBRARIES`, `GIT_EXTERNAL_DIFF`, `GIT_CONFIG_COUNT`, `GIT_SSH_COMMAND`, `GIT_TRACE`, `NODE_OPTIONS`, `PYTHONPATH`, `PYTHONSTARTUP`, `BASH_ENV`, `PATH`, `HOME`, `XDG_CONFIG_HOME`, `JJ_CONFIG`, `DOTNET_STARTUP_HOOKS`, `LESSOPEN`), benign variables (`CI=1`, `NO_COLOR=1`, `PYTHONUTF8=1`, `PYTHONDONTWRITEBYTECODE=1`, `$env:TERUKIRDO_EVOLVE_CONFIRM = "1"`), or read `$env:` values (`echo $env:PYTHONPATH`, `Write-Host "$env:NODE_OPTIONS"`, `rg LD_PRELOAD docs/`, `git log -S GIT_EXTERNAL_DIFF`),
   - **Then** `CONTROL_PLANE_ENV_NAMES` assignments return `deny` across all roles, `EXEC_HIJACK_ENV_*` assignments return `deny` in `READ_ONLY_ROLES` and `force_ask` in write roles (`deny` when paired with a `deny` command), and all benign assignments and `$env:` read references return `allow`.

4. **AC-4 (`test_04` — Jujutsu `.jj` Primary/Secondary Root Discovery, VCS Shield, RO `jj`, `git config`/Ref Guards & `.jj`-Only Stop Gate)**:
   - **Given** `_is_jj_root` in `common.py`, `_is_vcs_internal_segment` and `git`/`jj` subcommand guards in `pre_tool_use_policy.py`, and `-c core.fsmonitor=false` / `--no-ext-diff --no-textconv` + `.jj`-only handling in `stop_quality_gate.py`,
   - **When** `resolve_repo_root` / `find_repo_root` run inside non-colocated `.jj` primary (`.jj/repo/` dir), `jj workspace add` secondary (`.jj/repo` pointer file), colocated `.git`+`.jj`, and `standalone_non_git_ws` directories, file-write/deletion checks target `.jj`, `.jj.`, `.jj::$INDEX_ALLOCATION`, `JJ~1`, `.hg`, `HG~1`, `.svn`, `SVN~1`, `git`/`jj` commands execute under RO vs Write roles, and `stop_quality_gate.py` runs in a `.jj`-only temp root,
   - **Then** primary and secondary `.jj` workspaces resolve to their workspace root without failing `git` probes or widening `standalone_non_git_ws`, all `.git`/`.jj`/`.hg`/`.svn`/`GIT~1`/`JJ~1`/`HG~1`/`SVN~1` writes and deletions return `deny` (while `.gitignore`/`.jjignore` return `allow`), RO `jj` allows only `--version`/`--help` or `--ignore-working-copy` read subcommands without `--config*`, write-role global/RCE `git config` and `git update-ref`/mutating `symbolic-ref` return `deny` (read `git config` -> `allow`, local benign write -> `force_ask`), and `stop_quality_gate.py` exits `0` cleanly on `.jj`-only roots.

5. **AC-5 (`test_05` — `v1.5.30` `respond_pre_tool_decision` Explicit-`"decision"` Wire Funnel & `terukirdo-safety-policy` Matcher Enforcement)**:
   - **Given** `respond_pre_tool_decision` in `.agents/hooks/common.py`, `pre_tool_use_policy.py`, and `validate_hooks_config` in `scripts/harness/validate_harness.py`,
   - **When** `ast.parse` audits `pre_tool_use_policy.py` for direct `respond_json` calls, `respond_pre_tool_decision` is tested with valid and invalid/empty decision values, subprocess `PreToolUse` runs across allowed/denied/malformed inputs, and `validate_hooks_config` evaluates `terukirdo-safety-policy` fixtures missing `run_command` or any `FILE_WRITE_TOOLS` token versus custom `downstream-lint-gate` (`write_file|edit_file`),
   - **Then** `pre_tool_use_policy.py` contains `0` direct `respond_json` calls, invalid/empty decisions fail closed to `{"decision": "deny", "reason": ...}` in 7-bit ASCII JSON (`exit 0`), `terukirdo-safety-policy.PreToolUse` missing any of the `11` gated tools fails validation, and custom `downstream-lint-gate` returns `[]`.

6. **AC-6 (`test_06` — `AGENTS.md` & `safety.md` Byte Budgets, Anchor Offsets & Baseline Token Preservation)**:
   - **Given** updated `AGENTS.md` and `.agents/rules/safety.md`,
   - **When** raw UTF-8 byte lengths, BOM headers, YAML frontmatter, `## Final Control` and `APPROVED FOR COMMIT ONLY` byte offsets, the `L895` `AGENTS.md` Digest heading, and all baseline + `v1.5.30` tokens are checked,
   - **Then** `AGENTS.md` is `<= 19,200` B (`< 20,000` B cap, no BOM, zero `<!--`, `description <= 1,024` B, anchors `< 14,000` B, verbatim `"## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest"` heading, all `v1.5.23` + `v1.5.29` + `v1.5.30` tokens intact) and `.agents/rules/safety.md` is `<= 21,500` B (`< 24,000` B cap, no BOM, all `11` baseline tokens + `v1.5.30` tokens intact).

7. **AC-7 (`test_07` — `sync_harness.py` Two-Pass Round-Trip & Live `agy 1.5.30` `plugin validate --strict`)**:
   - **Given** unmodified `scripts/harness/sync_harness.py` and live `agy 1.5.30`,
   - **When** a two-pass `sync_harness` round-trip runs against a downstream target containing `PROJECT-CUSTOM` blocks and custom assets, followed by post-import `agy plugin validate <ephemeral_bundle> --strict --json`,
   - **Then** `test_cli_v1530_sdk_alignment.py` and `AGY_CLI_V1530_*` propagate cleanly while preserving `100%` of downstream custom assets (`0` drift on Run 2), `.agents/hooks/__pycache__` is absent, and `agy plugin validate --strict --json` exits `0` with `0` errors, `0` warnings, `agents=0`, `skills=20`, `hooks=3`, and `rules=4`.

8. **AC-8 (`test_08` — `20`-File Baseline `0-diff`, Exact 2-Line `test_cli_v1529` Gate, `130` Badge & Stdlib/BOM/URI Purity)**:
   - **Given** all `20` `UNTOUCHED_20_BASELINE_TEST_FILES`, `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`, `tests/harness/test_cli_v1529_sdk_alignment.py`, `tests/harness/test_cli_v1530_sdk_alignment.py`, `README.md`, `13` SSOT/skill docs, `9` `personas/*.md`, and operational ledgers,
   - **When** `git diff` audits protected `0-diff` paths, `.terkirdo_pre_cache.md`, and `test_cli_v1529_sdk_alignment.py`, full `unittest` discovery runs, and AST stdlib, UTF-8 BOM, markdown three-slash URI, and ledger checks execute,
   - **Then** all `22` protected `HEAD` paths exhibit `0-diff`, `.terkirdo_pre_cache.md` is unstaged with unchanged SHA-256 `b3626ffd7922b54e9184eec5845f493407c0194f545ee62da415101ee718ae06`, `test_cli_v1529_sdk_alignment.py` differs strictly on lines `1146` and `1149`, all `130` tests (`122 + 8`) pass and match `Harness_Tests-130_Passed` in `README.md`, `"v1.5.30"` appears across all `13` docs and `9` personas, `0` non-stdlib imports / UTF-8 BOMs / three-slash local file URIs exist, and `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`, `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, and `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT` appear in `MEMORY.md` and `docs/Terukirdo_Trajectory.txt` with `"2026-12-15"` in `docs/handoff/current-state.md`.

---

## 7. Execution Cards

All four disjoint Execution Cards (`CARD-V1530-01` through `CARD-V1530-04`, `0` overlapping files) execute in Phase 6 only after Master's explicit Phase 5 approval (`승인` / `진행해` for sequential Zero-Tax `TypeName="self"` Ralph Loop, or `/agent-legion` for 2-Wave Octa-Ralph execution where Wave 1 runs `CARD-V1530-01..03` in parallel and Wave 2 runs `CARD-V1530-04`).

### Card 1: `CARD-V1530-01` — Cross-Shell Env/Wrapper Security, `.jj` VCS Containment, `respond_pre_tool_decision`, Safety Rule Compression & Validator (`Tier 3`)
- **`card_id`**: `CARD-V1530-01`
- **`tier`**: `Tier 3`
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`, mandatory Tier 3 security verification) -> `universal-final-controller` (`flash`)
- **`allowed_files`** (`6` files):
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/post_tool_use_review.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `.agents/rules/safety.md` (`<= 21,500` B, target `<= 20,900` B, all `11` baseline tokens preserved)
  - `scripts/harness/validate_harness.py`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/sync_harness.py`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `docs/**`, `.agents/skills/**`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`.
- **Deterministic Verification Commands**:
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m unittest tests/harness/test_pre_tool_hook.py tests/harness/test_post_tool_hook.py tests/harness/test_zero_tax_9_role_engine.py tests/harness/test_cli_v157_alignment.py tests/harness/test_cli_v1516_v58_alignment.py tests/harness/test_cli_v1520_sdk_alignment.py tests/harness/test_cli_v1523_sdk_alignment.py tests/harness/test_delta_sync_custom_preservation.py`

### Card 2: `CARD-V1530-02` — `AGENTS.md` Budget Digest, Constitutional Protocol v6.0, Harness & Reference Docs (`Tier 2`)
- **`card_id`**: `CARD-V1530-02`
- **`tier`**: `Tier 2`
- **`Depends On`**: `CARD-V1530-01` (Wave 1 parallel-safe: `0` file overlap with `CARD-V1530-01` and `CARD-V1530-03`)
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`)
- **`allowed_files`** (`8` files):
  - `AGENTS.md` (`<= 19,200` B, anchors `< 14,000` B, verbatim `L895` Digest heading)
  - `Terukirdo_Protocol_v6.0.md` (including L845 prose rewording to `로컬 절대경로 URI`)
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
  - `docs/harness/event-map.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/*`, `.agents/**`, `README.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/**`, `.terkirdo_pre_cache.md`.
- **Deterministic Verification Commands**:
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m unittest tests/harness/test_contracts.py tests/harness/test_document_references.py tests/harness/test_cli_v1523_sdk_alignment.py`

### Card 3: `CARD-V1530-03` — 9 Zero-Tax Personas, 4 Core Skills & Skill Index Sync (`Tier 2`)
- **`card_id`**: `CARD-V1530-03`
- **`tier`**: `Tier 2`
- **`Depends On`**: `CARD-V1530-02` (Wave 1 parallel-safe: `0` file overlap with `CARD-V1530-01` and `CARD-V1530-02`)
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`)
- **`allowed_files`** (`14` files):
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/personas/legion-commander.md`
  - `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md`
  - `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md`
  - `.agents/skills/terukirdo-roles/personas/agy-worker.md`
  - `.agents/skills/terukirdo-roles/personas/legion-worker.md`
  - `.agents/skills/terukirdo-roles/personas/first-reviewer.md`
  - `.agents/skills/terukirdo-roles/personas/tech-expert.md`
  - `.agents/skills/terukirdo-roles/personas/universal-final-controller.md`
  - `.agents/skills/terukirdo-roles/personas/final-approach-control.md`
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/*`, `.agents/hooks/*`, `.agents/rules/*`, `.agents/hooks.json`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `docs/**`, `.terkirdo_pre_cache.md`.
- **Deterministic Verification Commands**:
  - `python -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m unittest tests/harness/test_skills_integrity.py tests/harness/test_skill_indexer.py`

### Card 4: `CARD-V1530-04` — Operational Ledgers, `README.md` `130` Badge, 2-Line `test_cli_v1529` Relaxation & Canonical `v1.5.30` Suite (`Tier 2` + Final Approach Control)
- **`card_id`**: `CARD-V1530-04`
- **`tier`**: `Tier 2` (terminating with mandatory `final-approach-control` across the cumulative 4-card diff)
- **`Depends On`**: `CARD-V1530-01`, `CARD-V1530-02`, `CARD-V1530-03` (Wave 2 Integration & Verification; **must update `MEMORY.md` and `docs/Terukirdo_Trajectory.txt` prior to running `test_stop_hook.py` / full 130-test discovery**)
- **`target_skill`**: `.agents/skills/verify-change/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`)
- **`allowed_files`** (`6` files):
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
  - `README.md`
  - `tests/harness/test_cli_v1529_sdk_alignment.py` (**strictly `2` lines ONLY**: line `1146` `self.assertGreaterEqual(discovered_total, 122)` and line `1149` `self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)`)
  - `tests/harness/test_cli_v1530_sdk_alignment.py`
- **`forbidden_files`**: All `20` `UNTOUCHED_20_BASELINE_TEST_FILES`, `scripts/harness/*`, `.agents/**`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `docs/harness/**`, `reference/**`, `.terkirdo_pre_cache.md`.
- **Deterministic Verification Commands**:
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m unittest discover -s tests/harness -p "test_*.py" -t tests/harness`
  - `git status --short --branch`
  - `git diff --name-status`
  - `git diff --cached --name-status`
  - `git diff --check`
  - `git diff --cached --check`
