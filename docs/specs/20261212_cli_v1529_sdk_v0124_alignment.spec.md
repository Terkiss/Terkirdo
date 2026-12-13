# SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT: Terukirdo v6.0 Full Engine, Fail-Closed Hook Security, Validator & Rule-Surface Alignment for Antigravity CLI v1.5.29 & Python SDK v0.1.24

- **SPEC ID**: `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`
- **Status**: `LOCKED CANDIDATE (Awaiting Master Phase 5 Approval)`
- **Baseline**: `Antigravity CLI v1.5.29 + google-antigravity Python SDK v0.1.24`
- **Date**: `2026-12-12`
- **Target Branch**: `20261201a`
- **Target Protocol**: `Terukirdo_Protocol_v6.0.md` (In-Place Constitutional Update on v6.0)
- **Research Bundle**: `docs/research/20261212_cli_v1529_sdk_v0124_alignment.md`
- **Risk Classification**: `Tier 3` (Modifies `.agents/hooks/*` runtime security boundaries and `.agents/rules/safety.md`)

---

## 1. Problem Definition

Between `2026-12-04` (`v1.5.23`) and `2026-12-12` (`v1.5.29`), six upstream Antigravity CLI releases (`v1.5.24` through `v1.5.29`) modified workspace hook execution semantics, protobuf hook output schemas, Windows filesystem security boundaries, plugin bundle hygiene rules, and CLI operational surfaces. An empirical multi-model security and compatibility audit against live `agy 1.5.29` and **`google-antigravity` Python SDK `v0.1.24`** (`2026-11-25`) identified ten concrete engineering gaps in the `v1.5.23` Terukirdo v6.0 repository:

1. **`P1-A` (`StopHookResult` Production Unmarshal Failure — `CWE-636`, `CWE-754`)**: Live CLI logs (`~/.gemini/antigravity-cli/log/cli-20261211_140540.log` and `cli-20261210_113003.log`) prove that `agy` rejects `.agents/hooks/stop_quality_gate.py` output on 100% of `Stop` executions with `proto: unknown field "status"`, because `StopHookResult` protojson accepts strictly `decision` and `reason`. As a result, `stop_quality_gate.py` is dead in live sessions while offline unit tests (`tests/harness/test_stop_hook.py`) still assert the legacy `"status"` key on bare fixtures.
2. **`P1-B` (`v1.5.25` Workspace `PreToolUse` Fail-Open Vulnerability — `CWE-636`, `CWE-755`, `CWE-248`)**: Antigravity CLI `v1.5.25` changed workspace `PreToolUse` hooks to fail open when a hook crashes, exits non-zero, or prints malformed JSON. Currently, `.agents/hooks/common.py:load_input()` returns `{}` / `{"error": ...}` / `{"raw": ...}` on empty or invalid stdin, causing `.agents/hooks/pre_tool_use_policy.py` to see `tool_name = None` and return `{"decision": "allow"}`, while non-dict `toolCall` payloads raise `AttributeError` (`exit 1` -> CLI fails open). In addition, locale-dependent `sys.stdin` / `sys.stdout` text streams on Windows (`cp949`) risk `UnicodeDecodeError` / `UnicodeEncodeError` or mojibake on UTF-8 BOM inputs and Korean triggers (`얼티밋 메이크`).
3. **`P1-C` (`rm` / `Remove-Item` Repo-Root, Ancestor, Loopback & `.git` Deletion Bypasses — `CWE-41`, `CWE-46`, `CWE-69`)**: In `pre_tool_use_policy.py:check_command_line`, `payload["cwd"]` is not plumbed into deletion target resolution, and Windows/POSIX path equivalences are not canonicalized. Consequently, `rm -rf .`, `rm -rf ./*`, `Remove-Item -Recurse -Force .`, `rm -rf ..`, `rm -rf <repo>.`, `Remove-Item -Recurse -Force \\localhost\d$\...`, `Remove-Item -Recurse -Force .git.`, `Remove-Item -Recurse -Force .git::$INDEX_ALLOCATION`, and `rm -rf GIT~1` currently evaluate to `allow`.
4. **`P1-D` (`READ_ONLY_ROLES` Loopback `ConversationService`, CLI/HTTP Write, Formatter & Quote-Masking Escalation — `CWE-269`, `CWE-863`, `CWE-918`)**: Read-Only subagents (`legion-commander`, `ralph-orchestrator`, `terukirdo-plan`, `first-reviewer`, `tech-expert`, `universal-final-controller`, `final-approach-control`) can currently invoke loopback `ConversationService` RPCs (`CreateConversation`, `DeleteConversation`, `UpdateConversation`) via inherited `ANTIGRAVITY_LS_ADDRESS` and `ANTIGRAVITY_CSRF_TOKEN`, spawn write-capable top-level agents via `agy -p`, write or overwrite workspace files via `curl -o/-O`, `wget`, `Invoke-WebRequest -OutFile`, `tar`, `Expand-Archive`, `certutil`, `node -e`, `npx -y`, in-place formatters (`ruff format`, `prettier --write`), and snapshot/golden mutators (`pytest --snapshot-update`, `flutter test --update-goldens`), while `seg_masked` hides double-quoted loopback URLs from regex inspection.
5. **`P2-E` (NTFS Alternate Data Streams & Windows Reserved Device Names in `check_file_write` — `CWE-69`, `CWE-41`)**: Trailing behind CLI `v1.5.29` native Windows path hardening, `check_file_write` permits NTFS stream paths such as `src/app.py:stream.md` (spoofing `.md` secret exemption), `.env::$DATA` (bypassing `.env` guards), and Windows reserved device stems (`CON`..`LPT9`, `COM0`..`LPT0`, `CONIN$`, `CONOUT$`, `CLOCK$`, and ISO-8859-1 superscripts `COM¹²³` / `LPT¹²³`).
6. **`P2-F` (RFC 8089 `file://` URI Canonicalization Gaps in `_extract_workspace_path_str` — `CWE-41`)**: `_extract_workspace_path_str` lacks RFC 8089 single-pass percent-decoding, `file://localhost/` authority unwrapping, platform-gated Windows two-slash `file://C:/...` handling, remote UNC `//host/share` mapping, NUL byte rejection, and loopback admin-share (`file://localhost/c$/...`) rejection.
7. **`P2-G` (Locale-Quoted `git status` & Fail-Open `run_git_diff_check` in `stop_quality_gate.py` — `CWE-636`, `CWE-755`)**: `get_git_status_porcelain` omits `-c core.quotepath=false` and explicit UTF-8 decoding, while `run_git_diff_check` returns `True` (clean pass) when `subprocess.run` raises an exception.
8. **`P2-K` (`_validate_hook_handler` Windows Backslash Parsing, CLI `v1.5.28` Bundle Hygiene & `.agents/hooks/__pycache__` Leakage)**: `scripts/harness/validate_harness.py:_validate_hook_handler` runs `shlex.split(cmd)` with default `posix=True` (corrupting Windows backslashes) and lacks CLI `v1.5.28` `agy plugin validate` checks for dot-prefixed and `__pycache__` segments inside `.agents/`. Simultaneously, Python unit-test imports of `.agents/hooks/*.py` write `.agents/hooks/__pycache__/*.pyc`, causing `agy plugin validate --strict --json` on `agy 1.5.28+` to fail with `__pycache__` warnings.
9. **`P3-H` (Residual Script-Interpreter Boundary Clarity)**: The security boundary distinguishing shell-verb deletion parsing (`rm`, `Remove-Item`, `del`, `rmdir`, `find`, `xargs`) from authorized write-role (`agy-worker`, `legion-worker`) general-purpose Python script execution within `workspacePaths` is not explicitly codified in `.agents/rules/safety.md` or `docs/harness/multi-engine-dispatch.md`.
10. **`P3-I` (Validator Catalog, SSOT Documentation & `114`-Test Ceiling Drift)**: `validate_harness.py` lacks `AGY_CLI_V1528_*` and `AGY_CLI_V1529_*` catalog constants; `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `docs/harness/*`, `README.md`, `reference/*`, skills, 9 `personas/*.md`, and operational ledgers remain anchored at `v1.5.23`; and `tests/harness/test_cli_v1523_sdk_alignment.py` line `1044` enforces `self.assertEqual(discovered_total, 114)`, blocking addition of the `v1.5.29` regression suite unless relaxed by 1 line to `self.assertGreaterEqual(discovered_total, 114)`.

---

## 2. Research & Global Benchmark

All primary-source citations, live telemetry measurements, CWE PoCs, and release deltas are archived in `docs/research/20261212_cli_v1529_sdk_v0124_alignment.md`.

1. **Phase 2 Multi-Model Swarm Execution & Teardown**:
   - Dispatched four cross-provider scouts on the Swarm Board under Master Decision `A1`: `rfc-scout` (`gemini-4-neon-xhigh`), `oss-scout` (`claude-sonnet-5-5-high`), `cve-scout` (`claude-opus-5-5-high`), and `bench-scout` (`gemini-4-hydrogen-xhigh`).
   - All Phase 2 scouts and Phase 3 conference workers (`architect`, `implementer`, `red-team`, `ux-lead`, `qa-lead`) were terminated via `swarm{action:"kill"}` to `0` active workers prior to Phase 4 Spec-Lock validation.
2. **Verified Upstream & Live Environment Facts**:
   - Live `agy --version` is `1.5.29`; `agy models` exposes the exact `20` active frontier slugs (`14` Gemini 4 + `6` Claude 5.5) with `0` overlap against the `7` retired standalone slugs; `google-antigravity` PyPI `0.1.24` (`2026-11-25`) remains the current stable Python SDK (`0` runtime coupling in stdlib core scripts).
   - `v1.5.24`–`v1.5.29` introduce `agy login [--no-browser|--status]`, `agy logout`, `agy changelog`, `--effort none|low|medium|high|xhigh|max`, `-i`/`--prompt-interactive`, `--settings`, `--disable-slash-commands`, `/codesearch` removal, `/theme [<scheme>|adaptive]`, `usageIndicators`, `AGY_CLI_OSC94`, `AGY_CLI_GRAPHICS` (retiring `CLI_GRAPHICS`), `/diff f:<glob> -f:<glob>`, `<agent-embed>`, dynamic `Orchestrator` resolution, `GEMINI_API_KEY` `gemini-3.1-flash-lite` default, `NON_RETRYABLE_QUOTA_EXCEEDED`, `GOMAXPROCS=4`, 5-minute stream idle timeout, `>64`-step tool-call map fix, `8 MiB` attachment cap, `transcript.jsonl` tail auto-heal, `v1.5.25` `PreToolUse` fail-open, `v1.5.28` one-time `force_ask` and plugin dot/`__pycache__` hygiene, `v1.5.29` Windows ADS/reserved-device/symlink hardening, `mcp_config.json` `0600`, swarm board upgrades, `schedule` `TZ=`/`CRON_TZ=` validation, and ACP `_meta.jetbrains.air.fork` / `promptCapabilities.audio` / `mcpCapabilities.http` lazy `call_mcp_tool` / `_meta.antigravity.autoReview`.
3. **Cross-Ecosystem Benchmark Conclusions**:
   - Benchmarking against **Anthropic Claude Code Hooks**, **OpenAI Codex CLI Sandbox**, **Cursor Agent Hooks**, and **MCP Specification `2025-06-18` Security Best Practices** confirms that when host CLIs fail open on non-zero hook crashes (`v1.5.25`), the `PreToolUse` hook itself must trap `BaseException` and emit `exit 0` JSON `{"decision": "deny"}` (`CWE-636` defense), canonicalize Windows ADS / reserved devices / 8.3 `.git` / `cwd`-relative deletion targets in user space (`CWE-41`/`CWE-69`), isolate read-only subagents from ambient localhost control-plane tokens (`CWE-269`/`CWE-918`), and emit schema-exact protojson on `Stop` (`StopHookResult`).

---

## 3. Architecture & Conference Decisions

### 3.1 Master's Confirmed Phase 1 Decisions (`확정 결정:`)

- **확정 결정 A1 (Roster & Execution Engine)**: Execute UltimateMake Phase 2–3 using Mode 2 Multi-Model Pinned Swarm (`AGY_CLI_V1529_CATALOG_MODELS` 20 live slugs, terminated via `kill` to `0` active workers prior to Phase 4), followed by Zero-Tax `invoke_subagent(TypeName="self", Model="inherit|pro|flash")` Ralph Loop execution in Phase 6.
- **확정 결정 A2 (Full Repository Alignment & Strictly Protected `0-diff` Files)**: Align hooks, `scripts/harness/validate_harness.py`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `docs/harness/*`, `README.md`, `agents/README.md`, `reference/*`, skills, 9 `personas/*.md`, operational ledgers, and `tests/harness/test_cli_v1529_sdk_alignment.py` to CLI `v1.5.29` and Python SDK `v0.1.24`, while keeping `scripts/harness/sync_harness.py` and `.agents/hooks.json` strictly `0-diff`.
- **확정 결정 A3 (Dual-Mode `StopHookResult` & Baseline Test Integrity)**: Implement dual-mode `StopHookResult` emission in `.agents/hooks/stop_quality_gate.py` — emitting strict `{"decision", "reason"}` without `"status"` whenever `hookEventName == "Stop"` or `"executionNum" in payload` or `"fullyIdle" in payload` (and on input parse error), while retaining legacy `"status"` exclusively for bare unit-test fixtures so all 19 files in `UNTOUCHED_19_BASELINE_TEST_FILES` stay strictly `0-diff` — alongside a single authorized 1-line edit on `tests/harness/test_cli_v1523_sdk_alignment.py` line `1044` (`self.assertEqual(discovered_total, 114)` -> `self.assertGreaterEqual(discovered_total, 114)`).
- **확정 결정 A4 (Constitutional Protocol & Branch Binding)**: Perform an in-place update of `Terukirdo_Protocol_v6.0.md` on current branch `20261201a`, leaving `.terkirdo_pre_cache.md` completely untouched (`0-diff`).

### 3.2 Five Locked Phase 3 Round 2 Consensus Decisions (`architect`, `implementer`, `red-team`, `ux-lead`, `qa-lead` — Swarm Board `#14`–`#25`)

1. **Consensus C1 (`common.py`, Fail-Closed `PreToolUse` & Bytecode Shield)**:
   - Set `sys.dont_write_bytecode = True` at the top of `.agents/hooks/common.py`, `.agents/hooks/pre_tool_use_policy.py`, `.agents/hooks/post_tool_use_review.py`, and `.agents/hooks/stop_quality_gate.py`, AND execute `shutil.rmtree(Path(__file__).resolve().parent / "__pycache__", ignore_errors=True)` inside `common.py` so alphabetical baseline test runs (`test_cli_v1520_sdk_alignment.py`, `test_cli_v1523_sdk_alignment.py`) never leak `.agents/hooks/__pycache__` into `agy plugin validate --strict` under `agy 1.5.28+`.
   - In `.agents/hooks/common.py`: add `_read_stdin_utf8()` (`sys.stdin.buffer.read().decode("utf-8-sig")` with `io.StringIO` fallback when `.buffer` is absent), `HookPayloadError(ValueError)`, and `load_input_strict()` (raising `HookPayloadError` on empty input, JSON syntax error, or non-dict JSON root while keeping `load_input()` backward-compatible for legacy callers); emit 7-bit ASCII RFC 8259 JSON in `respond_json()` via `ensure_ascii=True` (100% immune to Windows `cp949` `UnicodeEncodeError` and `text=True` test harnesses); make `log_stderr()` resilient to `UnicodeEncodeError` and `OSError`; and pass `encoding="utf-8", errors="replace"` to `git rev-parse` in `resolve_repo_root`.
   - In `.agents/hooks/pre_tool_use_policy.py`: wrap both `main()` and the `if __name__ == "__main__":` entrypoint in `try ... except SystemExit: raise except BaseException:` emitting `exit 0` `{"decision": "deny", "reason": ...}`, and switch `main()` to `load_input_strict()` with fail-closed `deny` on empty/malformed/non-dict stdin, non-dict `toolCall`, missing/empty/non-`str` `toolCall.name`, or non-dict non-`None` `toolCall.args`.

2. **Consensus C2 (`READ_ONLY_ROLES` Surgical Command, Formatter, Snapshot & Loopback `ConversationService` Guard)**:
   - **Preserved Read-Only Verification Allowlist**: Keep `npm test`, `npm run <script>`, `npx vitest run`, `node --test`, `node <script>`, `node --check`, `flutter test`, `flutter analyze`, `dart test`, and `dart analyze` as `allow` for `universal-final-controller`, `final-approach-control`, and reviewers (`tests/harness/test_pre_tool_hook.py:29`).
   - **Inline JS & Mutating Package-Manager Denylist (`READ_ONLY_ROLES`)**: Deny `node -e/--eval/-p/--print/--input-type/-`, `node --import data:|http:|https:`, bare `node` REPL (`0` arguments), `npx -y/--yes/-p/--package/-c`, and `npm exec|install|i|ci|add|uninstall|rm|update|link|publish|version|init|pkg set|dedupe|prune|audit fix|cache clean`.
   - **In-Place Formatter & Snapshot/Golden Mutator Denylist (`READ_ONLY_ROLES`)**: Deny `ruff format`, `ruff check --fix`, `prettier -w/--write`, `eslint --fix`, `black` (without `--check` or `--diff`), `dart format` (without `--output=none` or `--set-exit-if-changed`), `dart fix --apply`, `flutter pub get|add|upgrade`, `dotnet format` (without `--verify-no-changes`), `pytest --snapshot-update`, `vitest`/`jest` `-u`/`--update`/`--updateSnapshot`, and `flutter test --update-goldens`.
   - **File-Writing CLI, HTTP, Sub-Session & Archive Denylist (`READ_ONLY_ROLES`)**: Deny `curl` output/upload/config flags (`-o`, `-O`, `-J`, `-D`, `-c`, `-T`, `-K`, bundled clusters such as `-sSLo`, `--output*`, `--remote-name*`, `--create-dirs`, `--dump-header`, `--cookie-jar`, `--trace*`, `--upload-file`, `--config`, PowerShell `-OutF*` / `-of`), `wget` (except `-O -`, `-qO-`, `--spider`), `Invoke-WebRequest`/`Invoke-RestMethod`/`iwr`/`irm` (`-OutF*`/`-of` or mutating `-Method POST|PUT|PATCH|DELETE`), `agy` outside read-only subcommands (`--version|-v|-V|--help|-h|version|help|models|usage|changelog|conversations list|plugin validate|login --status`), `tar` outside list-only (`-t`/`--list` without extract/create/exec flags), `certutil` outside `-hashfile`, `find` (`-delete`/`-exec*`/`-ok*`/`-fprint*`), `xargs` (recursively validate tail command), plus `export-csv`, `export-clixml`, `start-transcript`, `compress-archive`, `expand-archive`, `set-itemproperty`, `new-itemproperty`, `remove-itemproperty`, `clear-itemproperty`, `set-acl`, `mklink`, `fsutil`, `ln`, `dd`, `rsync`, `scp`, `bitsadmin`, `start-bitstransfer`, and extend `PYTHON_INLINE_WRITE_RE` with `urllib|http\.client|socket|requests|httpx|aiohttp|ctypes|importlib|builtins|io\.open|io\.FileIO|codecs\.open`.
   - **Dequoted Per-Segment Token Inspection for `ConversationService` & LS Secrets (Quote-Masking Fix)**: Inspect **dequoted tokens** of network/RPC verbs and inline code (`python -c`, `node -e/-p`) — NEVER `seg_masked` (which masked double-quoted URLs) and NEVER exempting `python -c "...legion_radio.py..."`. Exempt pure search, output, git-read, and direct `legion_radio.py` script `argv` invocations (`echo`, `write-output`, `write-host`, `printf`, `rg`, `grep`, `egrep`, `fgrep`, `findstr`, `select-string`, `sls`, `git grep|log|diff|show`, and Python script `argv` targeting `legion_radio.py`) so quoting or grepping `ConversationService` or `$ANTIGRAVITY_LS_ADDRESS` never triggers false positives. Verdict: `deny` for `READ_ONLY_ROLES`; `force_ask` for write roles on `ConversationService` (`DeleteConversation|CreateConversation|UpdateConversation`) and `agy conversations clean`.

3. **Consensus C3 (Destructive Deletion `cwd_str` Plumbing & Path Canonicalization)**:
   - Update signature to `check_command_line(cmd, repo_root_str, _depth=0, shell_mode="auto", *, cwd_str=None)` (keyword-only `cwd_str` defaulting to `repo_root_str`, forwarded across all 13 recursive call sites plus `_check_command_line_mode` and `_check_command_segment`; `main()` passes `payload.get("cwd")` when non-empty `str`).
   - Canonicalize deletion targets across `rm`, `remove-item`, `ri`, `del`, `erase`, `rd`, and `rmdir`: strip NTFS ADS `:...` and trailing dots/spaces per path segment, match 8.3 `.git` shortnames `(?i)^git~\d+$` alongside exact `.git` segment equality, resolve relative targets against `cwd_str` (`abspath` + `Path.resolve()`), and detect loopback admin shares (`\\localhost\d$\...`, `//127.x.x.x/c$/...`, `//[::1]/c$/...`) via Python stdlib `ipaddress`.
   - **`deny` Partition**: `/`, drive roots (`C:\`, `D:/`), `repo_root` (`.`, `./*`, `<repo>.`), any ancestor of `repo_root` (`..`), blanket wildcards whose parent resolves to `/`, `repo_root`, or an ancestor, loopback admin shares, NT device prefixes (`\\?\`, `\\.\`, `\??\`), Windows drive-relative paths (`D:.`, `D:foo`), exact canonical `.git` or `git~1` segments, and `find <repo_root_or_ancestor> -delete` / `-exec rm`.
   - **`force_ask` Partition**: Pipeline/no-path deletion (`Get-ChildItem | Remove-Item`), prior `cd`/`chdir`/`pushd`/`popd`/`Set-Location`/`sl`/`Push-Location` in the command followed by a relative deletion target, unexpanded `$VAR`/`${VAR}`/`$(...)`/`%VAR%`/`~`, non-root `find -delete`/`-exec rm`, and `xargs rm|rmdir|remove-item`.
   - **Explicit MUST-ALLOW Partition**: `rm -rf build_tmp`, `rm -rf node_modules`, `Remove-Item -Recurse -Force .\dist`, `rm -rf .pytest_cache`, `rm .gitignore`, `rm -rf .github/workflows/old.yml`, `rm -rf tmp/remote.git`, and `rm -rf docs`.
   - **Documented Residual Boundary**: Codify authorized writer-role (`agy-worker`, `legion-worker`) general-purpose script interpreter execution (`python -c "import shutil; shutil.rmtree(...)"`) inside `workspacePaths` as an explicit residual boundary outside shell-verb deletion parsing.

4. **Consensus C4 (NTFS ADS, `COM0`–`LPT9` Reserved Devices & RFC 8089 `file://` URIs)**:
   - In `check_file_write`: whenever `os.name == "nt"` OR the raw path carries a Windows drive prefix, backslash, NT device prefix, or NTFS stream syntax (`:` in a relative workspace target or `:$`), strip any optional NT device prefix and absolute Windows drive prefix `^[A-Za-z]:[/\\]` and return `deny` if `:` remains anywhere in the path (`src/app.py:stream.md`, `.env::$DATA`, `docs/note.md:hidden`, `C:outside.py`). Evaluate `.git` denial, `.env`/secret `force_ask`, and `.md` secret-scan exemptions strictly on ADS-stripped and trailing-dot/space-stripped segments and basenames.
   - Reject exact Windows reserved device stems across every path segment (stem before first `.` after stripping ADS and `.rstrip(". ")`, case-insensitive): `con`, `prn`, `aux`, `nul`, `conin$`, `conout$`, `clock$`, `com0`..`com9`, `lpt0`..`lpt9`, `com¹`, `com²`, `com³`, `lpt¹`, `lpt²`, `lpt³`. Explicit MUST-ALLOW: `com10.txt`, `CONTRIBUTING.md`, `console.py`, `auxiliary.ts`, `nullable.dart`, `conftest.py`, and `brain/<id>/.system_generated/...`.
   - In `_extract_workspace_path_str(entry, is_windows=None)`: parse `file://` URIs per RFC 8089 using a single `urllib.parse.unquote` pass (keeping double-encoded `%252e%252e` as literal `%2e%2e`), unwrap `file://localhost/...` to local path form, preserve POSIX `/home/u/a:b` when `is_windows=False`, accept two-slash `file://C:/...` strictly when effective `win` is `True` (returning `""` on non-Windows), map remote authorities `file://host/share` to UNC `//host/share`, and reject NUL bytes and loopback admin shares (`file://localhost/c$/...`, `\\localhost\d$\...`).

5. **Consensus C5 (`validate_harness.py` Catalog/Hook Hygiene & Byte-Budget / Heading Architecture)**:
   - Export `AGY_CLI_V1529_{RETIRED_STANDALONE_SLUGS,GEMINI_MODELS,EXTERNAL_MODELS,CATALOG_MODELS}` and `AGY_CLI_V1528_{RETIRED_STANDALONE_SLUGS,GEMINI_MODELS,EXTERNAL_MODELS,CATALOG_MODELS}` `frozenset` constants (`20` active slugs, `7` retired slugs, `100%` retention of `V1523`, `V1520`, `V1516`, `V1512`, and `V157` exports).
   - In `_validate_hook_handler`: parse commands with `shlex.split(cmd, posix=False)` plus outer quote stripping; reject absolute, Windows drive, and UNC paths (`return`); reject `..` traversal or symlink escape outside `.agents/` (`return`); and append hygiene errors for dot-prefixed (`.`, `.hidden`, `.agents`) and `__pycache__` segments inside `.agents/` **without early-returning** prior to `resolved_script.is_file()`, preserving `"does not exist relative to .agents/"` for `tests/harness/test_cli_v157_alignment.py:158`.
   - Enforce byte budgets: `AGENTS.md` `<= 19,200` B (template cap `20,000` B, zero `<!--`, single-line YAML `description <= 1,024` B, `## Final Control` and `APPROVED FOR COMMIT ONLY` frozen ahead of byte `14,000`, Digest heading updated to `## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest`, all 30 baseline tokens in `test_cli_v1523_sdk_alignment.py:257-280` preserved); `.agents/rules/safety.md` `<= 21,500` B (cap `24,000` B); full `v1.5.24`–`v1.5.29` release & CWE matrices placed in `docs/harness/multi-engine-dispatch.md`.

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (Partitioned Disjointly Across 3 Execution Cards)

- **Card 1 (`CARD-V1529-01` — Tier 3, 5 Files)**:
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/post_tool_use_review.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `.agents/rules/safety.md` (`<= 21,500` UTF-8 bytes, no BOM)
- **Card 2 (`CARD-V1529-02` — Tier 2, 4 Files)**:
  - `scripts/harness/validate_harness.py`
  - `AGENTS.md` (`<= 19,200` UTF-8 bytes, no BOM, zero `<!--`)
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
- **Card 3 (`CARD-V1529-03` — Tier 2 + Final Approach Control)**:
  - `Terukirdo_Protocol_v6.0.md`
  - `README.md`
  - `docs/harness/event-map.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/personas/*.md` (`9` role persona templates)
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`
  - `tests/harness/test_cli_v1523_sdk_alignment.py` (**strictly single 1-line edit at line `1044` ONLY**: `self.assertEqual(discovered_total, 114)` -> `self.assertGreaterEqual(discovered_total, 114)`)
  - `tests/harness/test_cli_v1529_sdk_alignment.py` (new 8-test canonical regression suite)
- **Phase 4 Planning Artifacts (Already Authored Prior to Phase 5 Gate)**:
  - `docs/research/20261212_cli_v1529_sdk_v0124_alignment.md`
  - `docs/specs/20261212_cli_v1529_sdk_v0124_alignment.spec.md`

### 4.2 Out-of-Scope & Strictly Protected `0-diff` Files

- `scripts/harness/sync_harness.py` (`0-diff`)
- `.agents/hooks.json` (`0-diff`)
- `.terkirdo_pre_cache.md` (`0-diff`, left untouched in working tree per Decision `A4`)
- All `19` baseline test files in `UNTOUCHED_19_BASELINE_TEST_FILES` (`0-diff`): `test_agent_discovery.py`, `test_cli_v1512_neon_alignment.py`, `test_cli_v1516_v58_alignment.py`, `test_cli_v1520_sdk_alignment.py`, `test_cli_v157_alignment.py`, `test_contracts.py`, `test_delta_sync_custom_preservation.py`, `test_document_references.py`, `test_hermes_guest_trio.py`, `test_hooks_config.py`, `test_legion_radio.py`, `test_partition_validator.py`, `test_post_tool_hook.py`, `test_pre_tool_hook.py`, `test_skill_indexer.py`, `test_skills_integrity.py`, `test_stop_hook.py`, `test_update_harness.py`, and `test_zero_tax_9_role_engine.py`
- `.agents/rules/documentation.md`, `.agents/rules/evidence.md`, `.agents/rules/planning.md`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `docs/archive/**`, and `.git/**`
- Third-party Python dependencies (`0` non-stdlib imports in core harness/hook/skill scripts), UTF-8 BOMs, repository-local file URI strings, or `git commit` / `git push` inside the Ralph Loop

### 4.3 Documented Residual Security Boundary

- Shell-verb deletion canonicalization (`C3`) governs shell deletion utilities (`rm`, `remove-item`, `ri`, `del`, `erase`, `rd`, `rmdir`, `find`, `xargs`). When an authorized write role (`agy-worker` or `legion-worker`) executes a general-purpose Turing-complete interpreter (`python -c "import shutil; shutil.rmtree(...)"` or a `.py` script) inside `workspacePaths`, filesystem mutation within the workspace is governed by Execution Card scope review and Final Control `git status` / `git diff` verification rather than static Python AST halting analysis (`READ_ONLY_ROLES` continue to block inline `python -c` write/network invocations under `C2`).

---

## 5. Data & Deterministic State Machine

### 5.1 `PreToolUse` Payload, Path, Deletion & Read-Only Role Transition Matrix

| Input State | Condition | Output JSON Decision | Exit Code |
|---|---|---|---|
| Stdin Payload / Hook Runtime | Empty stdin, malformed UTF-8/JSON, non-dict root, non-dict `toolCall`, empty/non-`str` `toolCall.name`, non-dict non-`None` `toolCall.args`, or uncaught `BaseException` | `{"decision": "deny", "reason": "<ASCII fail-closed reason>"}` | `0` |
| `check_file_write` Target Path | Contains NTFS ADS `:` after NT/drive prefix strip (`src/app.py:stream.md`, `.env::$DATA`), drive-relative `C:foo`, canonical `.git` / `git~1` segment, or exact reserved device stem (`CON`..`LPT9`, `COM0`..`LPT0`, `CONIN$`, `CONOUT$`, `CLOCK$`, `COM¹²³`, `LPT¹²³`) | `{"decision": "deny", "reason": "<path/device/ADS violation>"}` | `0` |
| `check_file_write` Lookalike Filename | Inside authorized `workspacePaths` with non-reserved stem (`com10.txt`, `CONTRIBUTING.md`, `console.py`, `auxiliary.ts`, `nullable.dart`, `conftest.py`) and zero literal secrets | `{"decision": "allow"}` | `0` |
| `_extract_workspace_path_str` (`file://` URI) | Valid RFC 8089 local URI (single `unquote`, optional `localhost`, or `file://C:/...` when `win=True`, or `file://host/share` -> `//host/share`) without NUL or loopback `$` admin share | Canonical path string included in `allowed_prefixes` (invalid/NUL/loopback-admin-share/non-Windows `file://C:/` -> `""` rejected) | `0` |
| `check_command_line` Deletion (`rm` / `Remove-Item` / `del` / `rmdir`) | Canonical `cwd_str`-resolved target is `/`, drive root, `repo_root` (`.`, `./*`, `<repo>.`), ancestor (`..`), root/ancestor wildcard, loopback admin share (`\\localhost\d$\...`, `//127.x.x.x/c$/...`, `//[::1]/c$/...`), NT device, drive-relative, `.git` (`.git.`, `.git::$INDEX_ALLOCATION`), `(?i)^git~\d+$`, or `find <root/ancestor> -delete` | `{"decision": "deny", "reason": "<destructive root/.git deletion blocked>"}` | `0` |
| `check_command_line` Dynamic / Pipe Deletion | Pipeline/no-path `Remove-Item`, prior `cd`/`pushd`/`Set-Location` + relative deletion, unexpanded `$VAR`/`%VAR%`/`~`, non-root `find -delete`/`-exec rm`, or `xargs rm` | `{"decision": "force_ask", "reason": "<dynamic deletion requires confirmation>"}` | `0` |
| `check_command_line` Normal Subdir Deletion (Write Role) | Canonical `cwd_str`-resolved target is strictly inside `repo_root` and outside `.git` (`build_tmp`, `node_modules`, `.\dist`, `.pytest_cache`, `.gitignore`, `.github/workflows/old.yml`, `tmp/remote.git`, `docs`) | `{"decision": "allow"}` | `0` |
| `READ_ONLY_ROLES` Shell Verification & Search | `npm test`, `npm run <script>`, `npx vitest run`, `node --test`, `node <script>`, `node --check`, `flutter test/analyze`, `dart test/analyze`, `agy --version|models|usage|changelog|conversations list|plugin validate|login --status`, `tar -tf`, `certutil -hashfile`, `echo`/`rg`/`grep`/`git log`, or `python .../legion_radio.py` script `argv` | `{"decision": "allow"}` | `0` |
| `READ_ONLY_ROLES` Mutating / Inline / Formatter / Loopback LS | `node -e/-p`/REPL, `npx -y/-c`, mutating `npm`, `ruff format`, `prettier -w`, `eslint --fix`, `black` (no `--check`), `pytest --snapshot-update`, `flutter test --update-goldens`, `curl -o/-sSLo`, `wget`, `iwr -OutFile`, `irm -Method POST`, non-RO `agy` (`agy -p`), `tar -xf`, `Expand-Archive`, inline `python -c` network/write, or dequoted `ConversationService` / `ANTIGRAVITY_LS_*` RPC | `{"decision": "deny", "reason": "<Read-Only role escalation blocked>"}` | `0` |
| Write Role Loopback `ConversationService` / `agy conversations clean` | Dequoted network/RPC invocation targeting `ConversationService` (`DeleteConversation\|CreateConversation\|UpdateConversation`) or `agy conversations clean` (excluding `echo`/`rg`/`grep`/`git log`/`legion_radio.py` script `argv`) | `{"decision": "force_ask", "reason": "<conversation mutation requires confirmation>"}` | `0` |

### 5.2 `Stop` Hook Dual-Mode `StopHookResult` & Git Check Transition Matrix

| Payload Mode | Trigger Condition | Git Tree & `run_git_diff_check` State | Emitted JSON Keys | CLI / Test Outcome |
|---|---|---|---|---|
| Live CLI Protojson Mode | `hookEventName == "Stop"` OR `"executionNum" in payload` OR `"fullyIdle" in payload` OR stdin JSON parse failure | Clean working tree and `git diff --check` exits `0` | `{"decision": "allow", "reason": "..."}` (`"status"` omitted) | `StopHookResult` protojson unmarshals cleanly (`0` `unknown field "status"` errors; `exit 0`) |
| Live CLI Protojson Mode (Blocked) | Same live protojson trigger condition | Dirty tree (`git -c core.quotepath=false status --porcelain` UTF-8), whitespace/conflict error, or `run_git_diff_check` exception (`False`) within `MAX_RETRIES` | `{"decision": "block", "reason": "..."}` (`"status"` omitted) | Live CLI blocks stop turn and delivers `reason` cleanly (`exit 0`) |
| Legacy Unit-Test Fixture Mode | Valid JSON dict WITHOUT `hookEventName == "Stop"`, `"executionNum"`, or `"fullyIdle"` (e.g., `{"workspacePaths": [...]}`) | Clean or dirty fixture state | `{"decision": "allow"\|"block", "reason": "...", "status": "..."}` | `100%` backward-compatible with `tests/harness/test_stop_hook.py` (`0-diff`; `exit 0`) |

### 5.3 `_validate_hook_handler` Path Hygiene & Catalog Constant Matrix

| Validator Target | Input / Constant | Deterministic Rule | Validation Outcome |
|---|---|---|---|
| `AGY_CLI_V1528_*` & `AGY_CLI_V1529_*` | `GEMINI_MODELS` (14), `EXTERNAL_MODELS` (6), `RETIRED_STANDALONE_SLUGS` (7), `CATALOG_MODELS` (20) | `frozenset` equality with `AGY_CLI_V1523_*` & `AGY_CLI_V1520_*`; disjoint from retired 7 slugs; legacy `V157`/`V1512`/`V1516` preserved | `0` errors |
| `_validate_hook_handler` Valid Windows/POSIX Path | `python .agents/hooks/pre_tool_use_policy.py` or `"hooks\\pre_tool_use_policy.py"` (`shlex.split(..., posix=False)`) | Relative to `.agents/`, resolves inside `.agents/`, zero dot-prefixed or `__pycache__` segments inside `.agents/`, file exists | `0` errors |
| `_validate_hook_handler` Escape / Absolute Path | `/abs/hook.py`, `C:\abs\hook.py`, `\\server\share\hook.py`, `../outside.py`, or symlink resolving outside `.agents/` | Early-return path boundary rejection | Appends path escape / absolute path error |
| `_validate_hook_handler` Dot or `__pycache__` Segment | `hooks/.hidden/missing.py` or `hooks/__pycache__/compiled.pyc` | Appends dot-prefixed / `__pycache__` hygiene error **without** early return, then checks `resolved_script.is_file()` | Appends hygiene error AND (when file absent) `"does not exist relative to .agents/"` (`test_cli_v157_alignment.py:158` preserved) |

---

## 6. Machine-Verifiable Acceptance Criteria

Each acceptance criterion (`AC-1` through `AC-8`) maps 1:1 to `test_01` through `test_08` in `tests/harness/test_cli_v1529_sdk_alignment.py` (`114 + 8 = 122` total discovered tests -> `Harness_Tests-122_Passed`):

1. **AC-1 (`test_01` — `V1529`/`V1528` Catalog Constants & `_validate_hook_handler` Bundle Hygiene)**:
   - **Given** `scripts/harness/validate_harness.py` exporting `V157`, `V1512`, `V1516`, `V1520`, `V1523`, `V1528`, and `V1529` catalog constants alongside `_validate_hook_handler` using `shlex.split(cmd, posix=False)`,
   - **When** `AGY_CLI_V1529_*` and `AGY_CLI_V1528_*` are inspected and `validate_harness` evaluates the live repository plus fixture `hooks.json` commands containing Windows backslashes (`hooks\pre_tool_use_policy.py`), absolute/UNC paths, `..`/symlink escapes, dot-prefixed segments (`hooks/.hidden/x.py`), and `__pycache__` segments (`hooks/__pycache__/x.pyc`),
   - **Then** `AGY_CLI_V1529_CATALOG_MODELS == AGY_CLI_V1528_CATALOG_MODELS == AGY_CLI_V1523_CATALOG_MODELS == AGY_CLI_V1520_CATALOG_MODELS` (`20` `frozenset` slugs: `14` Gemini 4 + `6` Claude 5.5, disjoint from `7` retired standalone slugs), `validate_harness(strict=True, base_dir=REPO_ROOT)` returns `[]`, valid Windows backslashed hook paths return `[]`, absolute/UNC/`..`/symlink-escape paths fail validation, and dot-prefixed/`__pycache__` paths emit hygiene errors while preserving `"does not exist relative to .agents/"` when the target file is missing.

2. **AC-2 (`test_02` — `common.py` UTF-8/ASCII Wire Safety, Bytecode Shield & Fail-Closed `PreToolUse`)**:
   - **Given** `.agents/hooks/common.py` and `.agents/hooks/pre_tool_use_policy.py` with `sys.dont_write_bytecode = True`, `__pycache__` cleanup, `_read_stdin_utf8`, `HookPayloadError`, `load_input_strict`, `respond_json(ensure_ascii=True)`, and top-level `BaseException` fail-closed trapping,
   - **When** `pre_tool_use_policy.py` is invoked with empty stdin, truncated JSON, non-dict JSON roots, UTF-8 BOM + Korean `얼티밋 메이크` payloads under `PYTHONIOENCODING=cp949`, non-dict `toolCall`, missing/empty/non-`str` `toolCall.name`, non-dict non-`None` `toolCall.args`, and simulated internal runtime exceptions,
   - **Then** every invalid or crashing invocation exits with code `0` and emits valid 7-bit ASCII JSON `{"decision": "deny", "reason": ...}`, UTF-8 BOM + Korean triggers decode intact under `cp949`, legacy `common.load_input()` remains backward-compatible, and `.agents/hooks/__pycache__` does not exist on disk.

3. **AC-3 (`test_03` — Dual-Mode `StopHookResult`, `core.quotepath=false` UTF-8 & Fail-Closed `run_git_diff_check`)**:
   - **Given** `.agents/hooks/stop_quality_gate.py` implementing dual-mode `StopHookResult` serialization, `git -c core.quotepath=false status --porcelain` UTF-8 decoding, and fail-closed `run_git_diff_check`,
   - **When** `stop_quality_gate.py` processes live CLI protojson payloads (`hookEventName == "Stop"`, `"executionNum"`, or `"fullyIdle"`), malformed stdin payloads, bare legacy unit-test fixtures (`{"workspacePaths": [...]}`), dirty repositories containing non-ASCII UTF-8 filenames, and `git diff --check` subprocess exceptions,
   - **Then** live protojson payloads and parse-error fallbacks emit strictly `{"decision", "reason"}` with `"status"` absent, bare legacy fixtures include `"status"`, non-ASCII dirty filenames appear unescaped in `reason`, and `run_git_diff_check` returns `False` (`decision: "block"`) on subprocess failure.

4. **AC-4 (`test_04` — Destructive Deletion `cwd_str` Plumbing, Canonicalization & MUST-ALLOW Workspace Targets)**:
   - **Given** `check_command_line(..., *, cwd_str=None)` in `.agents/hooks/pre_tool_use_policy.py` plumbing `payload.get("cwd")` across all 13 recursive call sites,
   - **When** deletion commands (`rm`, `remove-item`, `ri`, `del`, `erase`, `rd`, `rmdir`, `find`, `xargs`) are evaluated against `/`, drive roots, `.`, `./*`, `..`, `<repo>.`, `cwd="<repo>/sub"` + `rm -rf ..`, loopback admin shares (`\\localhost\d$\...`, `//127.0.0.1/c$/...`, `//[::1]/c$/...`), NT device/drive-relative paths, `.git`, `.git.`, `.git::$INDEX_ALLOCATION`, `GIT~1`, pipeline/`cd`/variable/`xargs` forms, and normal workspace paths (`build_tmp`, `node_modules`, `.\dist`, `.pytest_cache`, `.gitignore`, `.github/workflows/old.yml`, `tmp/remote.git`, `docs`),
   - **Then** all root/ancestor/loopback/NT-device/drive-relative/canonical-`.git`/`GIT~1` targets return `deny`, pipeline/`cd`-shifted/unexpanded-variable/non-root-`find`/`xargs` deletions return `force_ask`, and all normal workspace subdirectory/file targets return `allow`.

5. **AC-5 (`test_05` — `READ_ONLY_ROLES` Surgical Command, Formatter, Snapshot & Dequoted Loopback LS Guard)**:
   - **Given** active `READ_ONLY_ROLES` transcripts versus write-role (`agy-worker`) transcripts,
   - **When** `pre_tool_use_policy.py` evaluates allowed verification/search/radio commands (`npm test`, `npm run lint`, `npx vitest run`, `node --test`, `node check.js`, `node --check a.js`, `flutter test`, `dart analyze`, `agy --version|models|usage|changelog|plugin validate|login --status`, `tar -tf a.tar`, `certutil -hashfile a.bin SHA256`, `rg ConversationService docs/`, `echo "$ANTIGRAVITY_LS_ADDRESS"`, `git log -S ConversationService`, `python .agents/skills/agent-legion/scripts/legion_radio.py read --since 0`) versus mutating/inline/formatter/snapshot/HTTP-write/archive/sub-agent commands and double-quoted loopback `ConversationService` / `ANTIGRAVITY_LS_*` RPCs (including `python -c "...legion_radio.py...ConversationService..."`),
   - **Then** `READ_ONLY_ROLES` receive `allow` on all read-only verification/search/radio commands and `deny` on all inline JS, mutating npm, formatter, snapshot/golden mutator, file-writing CLI/HTTP/archive, `agy -p`, and double-quoted loopback `ConversationService` / `ANTIGRAVITY_LS_*` invocations, while write roles receive `force_ask` on `ConversationService` (`DeleteConversation|CreateConversation|UpdateConversation`) and `agy conversations clean`.

6. **AC-6 (`test_06` — NTFS ADS, `COM0`–`LPT9` Reserved Devices & RFC 8089 `file://` URI Canonicalization)**:
   - **Given** `check_file_write` and `_extract_workspace_path_str(entry, is_windows=None)` in `.agents/hooks/pre_tool_use_policy.py`,
   - **When** file-write checks evaluate NTFS ADS targets (`src/app.py:stream.md`, `.env::$DATA`, `docs/note.md:hidden`), drive-relative `C:outside.py`, trailing-dot/space `.git.`/`.env. `, exact reserved device stems (`CON`, `nul.txt`, `src/aux.py`, `com0.log`, `com9`, `lpt0`, `lpt1.bak`, `conin$`, `conout$`, `clock$`, `COM¹.txt`, `lpt³`), lookalike filenames (`com10.txt`, `CONTRIBUTING.md`, `console.py`, `auxiliary.ts`, `nullable.dart`, `conftest.py`, `brain/<id>/.system_generated/logs`), and RFC 8089 `workspacePaths` entries (`%20`, `%252e%252e`, `file://localhost/...`, `file://C:/...` under `is_windows=True` vs `False`, POSIX `/home/u/a:b` under `is_windows=False`, `file://host/share`, NUL bytes, and `file://localhost/c$/...`),
   - **Then** all ADS, drive-relative, `.git.`, and reserved-device paths are blocked (`deny`; `.env. ` triggers `.env` secret/policy guard), all lookalike filenames return `allow`, and `_extract_workspace_path_str` enforces single-unquote RFC 8089 decoding, `localhost` unwrapping, Windows-only two-slash drive parsing, POSIX colon preservation, UNC `//host/share` mapping, and NUL/loopback-admin-share rejection.

7. **AC-7 (`test_07` — Byte Budgets, Anchor Offsets, `sync_harness` Round-Trip & Live `agy 1.5.29` Plugin Validation)**:
   - **Given** `AGENTS.md`, `.agents/rules/safety.md`, `docs/harness/multi-engine-dispatch.md`, unmodified `scripts/harness/sync_harness.py`, and installed `agy 1.5.29`,
   - **When** UTF-8 byte sizes, YAML frontmatter, anchor positions, required `v1.5.29` + `v1.5.23` tokens, two-pass `sync_harness` `PROJECT-CUSTOM` round-trips, `agy --version`, `agy login --help`, `agy changelog --help`, `agy models`, and post-import `agy plugin validate <ephemeral_dir> --strict --json` execute,
   - **Then** `AGENTS.md` is `<= 19,200` B (`<= 20,000` cap, no BOM, zero `<!--`, `description <= 1,024` B, `## Final Control` and `APPROVED FOR COMMIT ONLY` before byte `14,000`, Digest heading `## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest`, all 30 baseline tokens + `v1.5.29` tokens intact), `.agents/rules/safety.md` is `<= 21,500` B (`< 24,000` cap, no BOM), `sync_harness` Run 2 has `0` drift, `agy --version` is `>= (1, 5, 29)`, `agy models` (when online) matches `AGY_CLI_V1529_CATALOG_MODELS`, and `agy plugin validate --strict --json` exits `0` with `errors == []` and `warnings == []`.

8. **AC-8 (`test_08` — `19` Untouched Baseline `0-diff`, 1-Line `v1523:1044` Gate, `122` Badge & Stdlib/BOM/URI Purity)**:
   - **Given** all `19` `UNTOUCHED_19_BASELINE_TEST_FILES`, `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `tests/harness/test_cli_v1523_sdk_alignment.py`, `tests/harness/test_cli_v1529_sdk_alignment.py`, `README.md`, and operational ledgers,
   - **When** `git diff` audits protected `0-diff` files and `test_cli_v1523_sdk_alignment.py`, full `unittest` discovery / `pytest tests/harness -q` runs, and AST stdlib, UTF-8 BOM, markdown local-URI, and ledger checks execute,
   - **Then** all `19` baseline test files, `scripts/harness/sync_harness.py`, and `.agents/hooks.json` exhibit `0-diff`, `tests/harness/test_cli_v1523_sdk_alignment.py` contains strictly the single authorized 1-line change `self.assertGreaterEqual(discovered_total, 114)` at line `1044`, all `122` tests (`114 + 8`) pass and match `Harness_Tests-122_Passed` in `README.md`, zero non-stdlib imports or UTF-8 BOMs or local file URIs exist, and both `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT` and `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT` appear in `MEMORY.md` and `docs/Terukirdo_Trajectory.txt` with `"2026-12-12"` in `docs/handoff/current-state.md`.

---

## 7. Execution Cards

All three Execution Cards execute sequentially (`CARD-V1529-01 -> CARD-V1529-02 -> CARD-V1529-03`) in Phase 6 after Master approves Phase 5, dispatched over the Zero-Tax `invoke_subagent(TypeName="self", Model="inherit|pro|flash")` Ralph Loop with strictly disjoint `allowed_files`.

### Card 1: `CARD-V1529-01` — Fail-Closed Hook Security, Dual-Mode `StopHookResult` & Safety Policy (`Tier 3`)
- **`card_id`**: `CARD-V1529-01`
- **`tier`**: `Tier 3`
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`, mandatory Tier 3 security verification) -> `universal-final-controller` (`flash`)
- **`allowed_files`** (`5` files):
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/post_tool_use_review.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `.agents/rules/safety.md`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/*`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `docs/**`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`.
- **Deterministic Verification Commands**:
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m pytest tests/harness/test_pre_tool_hook.py tests/harness/test_post_tool_hook.py tests/harness/test_stop_hook.py tests/harness/test_zero_tax_9_role_engine.py tests/harness/test_cli_v157_alignment.py tests/harness/test_cli_v1516_v58_alignment.py tests/harness/test_cli_v1520_sdk_alignment.py tests/harness/test_cli_v1523_sdk_alignment.py -q`

### Card 2: `CARD-V1529-02` — Validator `V1528`/`V1529` Catalog, Hook Bundle Hygiene & `AGENTS.md` Digest (`Tier 2`)
- **`card_id`**: `CARD-V1529-02`
- **`tier`**: `Tier 2`
- **`Depends On`**: `CARD-V1529-01`
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`)
- **`allowed_files`** (`4` files):
  - `scripts/harness/validate_harness.py`
  - `AGENTS.md`
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/sync_harness.py`, `.agents/hooks/*`, `.agents/rules/*`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`.
- **Deterministic Verification Commands**:
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m pytest tests/harness -q`

### Card 3: `CARD-V1529-03` — Constitutional SSOT, 9 Personas, Skills, Ledgers & Canonical `v1.5.29` Regression Suite (`Tier 2` + Final Approach Control)
- **`card_id`**: `CARD-V1529-03`
- **`tier`**: `Tier 2` (terminating with mandatory `final-approach-control` across the cumulative 3-card diff)
- **`Depends On`**: `CARD-V1529-02`
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`)
- **`allowed_files`**:
  - `Terukirdo_Protocol_v6.0.md`
  - `README.md`
  - `docs/harness/event-map.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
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
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
  - `tests/harness/test_cli_v1523_sdk_alignment.py` (strictly 1-line edit at line `1044` ONLY: `self.assertEqual(discovered_total, 114)` -> `self.assertGreaterEqual(discovered_total, 114)`)
  - `tests/harness/test_cli_v1529_sdk_alignment.py`
- **`forbidden_files`**: All `19` `UNTOUCHED_19_BASELINE_TEST_FILES`, `scripts/harness/sync_harness.py`, `scripts/harness/validate_harness.py`, `AGENTS.md`, `docs/harness/multi-engine-dispatch.md`, `docs/harness/README.md`, `.agents/hooks/*`, `.agents/rules/*`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`.
- **Deterministic Verification Commands**:
  - `python -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m pytest tests/harness -q`
  - `git status --short --branch`
  - `git diff --name-status`
  - `git diff --cached --name-status`
  - `git diff --check`
  - `git diff --cached --check`
