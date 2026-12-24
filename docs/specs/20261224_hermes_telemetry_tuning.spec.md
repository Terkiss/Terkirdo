# SPEC-20261224-HERMES-TELEMETRY-TUNING: Measured-Telemetry Hermes Worker High-Reasoning Budget/Turn Scaling, Recoverable `stderr` Session Persistence & CRLF-Clean Untracked Diff Review

- **SPEC ID**: `SPEC-20261224-HERMES-TELEMETRY-TUNING`
- **Lifecycle Status**: `LOCKED` (Master Confirmed Decisions `1-A`, `2-A`, `3-A`, and `4-승인` on `2026-12-24`)
- **Baseline**: `Terukirdo Protocol v6.0 + Antigravity CLI v1.6.3 23-Slug Baseline + SPEC-20261224-CLI-V163-ALIGNMENT (HEAD 7453e4e928c9c9ddc52d29d7a8fc7895dd9d7172 on branch 20261215a · Hermes Agent v1.0.7 · Python 3.14 · 181/181 Passing Harness Tests Across 28 Suites)`
- **Date**: `2026-12-24`
- **Target Branch**: `20261215a`
- **Risk Classification**: `Tier 2` (Measured-telemetry enhancement to `scripts/harness/hermes_worker.py`, surgical 4-line `V163_ALIGNMENT_COMMIT_HEAD` guard in `tests/harness/test_cli_v163_alignment.py` preserving `100%` `0-diff` across all `27` earlier baseline test suites, synchronized `/hermes` documentation, live `/hermes --preset coral` dogfooding, and dedicated 7-test regression suite `tests/harness/test_hermes_telemetry_tuning.py` -> `188` total tests across `29` suites)
- **Master Decision Binding**:
  - `확정 결정: 1-A` — Automatically scale default wall-clock, idle-stream, and `workspace-write` `max_turns` budgets in `scripts/harness/hermes_worker.py` whenever `route.reasoning in HIGH_REASONING_EFFORTS` (`{"xhigh", "max", "ultra"}`, including `--preset coral` / `--preset coralbricks` which default to `--reasoning max`), re-evaluating `_resolve_budgets(...)` after `route` and `effective_sandbox` resolution on `exec`/`review`/`preflight` and after `prior_record` restoration on `resume`, while keeping all non-high-reasoning (`none`, `minimal`, `low`, `medium`, `high`) defaults `100%` unchanged and honoring explicit CLI `--timeout`, `--idle-timeout`, and `--max-turns` overrides.
  - `확정 결정: 2-A` — Add line-anchored ANSI-stripped `stderr` session-ID fallback extraction (`STDERR_SESSION_ID_RE`) when `stdout` `stream-json` has not yet emitted a final `"result"` `session_id`, and atomically persist `<session_key>.json` before raising recoverable clean-integrity errors (`408` `idle-timeout`, `504` `wall-timeout`, `502` `upstream-turn-failed`, `422` `output-schema-validation-failed`) whenever `violations == []` and zero security/kill-switch/auth faults occurred, enabling warm `hermes_worker.py resume --session <slug>` continuation while never persisting sessions on `403` integrity, VCS, reparse, out-of-scope-write, invalid-session-id, or `T12` forbidden-tool violations.
  - `확정 결정: 3-A` — Pass `--ignore-cr-at-eol` to all `git diff` and `git show` invocations in `build_bounded_review_prompt(...)` to eliminate Windows `CRLF` vs `HEAD` `LF` whole-file noise, and on `--uncommitted` append bounded unified new-file diff blocks for regular non-reparse untracked files (`git ls-files --others --exclude-standard -z`) sorted deterministically with code/config/test files ahead of prose `.md`/`.txt` files within `MAX_REVIEW_DIFF_BYTES` (`96 KiB`).
  - `확정 결정: 4-승인` — Authorize a surgical `V163_ALIGNMENT_COMMIT_HEAD = "7453e4e928c9c9ddc52d29d7a8fc7895dd9d7172"` guard specifically on `"scripts/harness/hermes_worker.py"` in `tests/harness/test_cli_v163_alignment.py` (`test_08`, keeping all `27` earlier baseline test suites at `0-diff`), and execute via two disjoint cards (`CARD-HTUNE-KERNEL` on `Gemini Carbon High` + `CARD-HTUNE-CORAL` live-dogfooding the newly tuned `hermes_worker.py --preset coral` across `4` non-kernel files and a live `review --preset coral --uncommitted` verification pass).

---

## 1. Problem Definition

During live production execution of `SPEC-20261224-CLI-V163-ALIGNMENT` (`CARD-V163-HERMES` on `2026-12-24` using `scripts/harness/hermes_worker.py --preset coral` -> `coralbricks` / `deepseek-v4.1-flash-abliterated-value` with `--reasoning max`), empirical telemetry exposed four concrete operational bottlenecks in `scripts/harness/hermes_worker.py`:

1. **Bottleneck 1 (`default_turns = 25` Exhaustion on Multi-File High-Reasoning `workspace-write` Runs -> `502` `upstream-turn-failed`)**:
   - In `v163-coral-docs` (`exec --preset coral --sandbox workspace-write` updating `7` documentation files under `--reasoning max`), reading and patching `7` files consumed all `25` agent tool turns (`default_turns = 25` at `scripts/harness/hermes_worker.py:4228`) across `234,458–360,286 ms`. When `Hermes Agent v1.0.7` hits `--max-turns 25`, `hermes.exe` exits with return code `1`, causing `hermes_worker.py` to return `exit_code = 4`, `status = 502` (`problem = "upstream-turn-failed"`) despite `violations == []` and clean authorized edits.

2. **Bottleneck 2 (`default_idle_s = 150.0s` / `default_wall_s = 300.0s` Premature Termination & Missing `stderr` `hermes_session_id` During `--reasoning max` CoT -> `408` `idle-timeout`)**:
   - In `v163-coral-tests` (`exec --preset coral --sandbox workspace-write` authoring the `989`-line `tests/harness/test_cli_v163_alignment.py` under `--reasoning max`), the model wrote all `989` lines cleanly (`8 / 8` unit tests passing on first run), then spent `> 150.0s` (`total duration = 533,025 ms`) in silent `--reasoning max` Chain-of-Thought synthesis before emitting the final text token, tripping `MODE_BUDGETS["exec"]` `default_idle_s = 150.0s` (`status = 408`, `problem = "idle-timeout"`).
   - Furthermore, `_resolve_budgets(mode, timeout_opt, idle_opt)` (`L3901-L3924`) currently executes at `L4096` *before* `resolve_target_route(...)` (`L4119`) and *before* `load_and_validate_resume_session(...)` (`L4342`), making default budgets blind to `route.reasoning` and `effective_sandbox`.
   - When the `408` timeout terminated `hermes.exe` prior to the final `stdout` `"result"` NDJSON frame, `envelope["hermes_session_id"]` evaluated to `null` (`None`) even though `Hermes Agent v1.0.7` prints `Session: local-<hex>` (or `session_id: <id>`) on `stderr` at startup.

3. **Bottleneck 3 (Discarded `<session_key>.json` Record on Clean-Integrity `408` / `504` / `502` Stops Blocking Warm `resume`)**:
   - In `scripts/harness/hermes_worker.py` (`L4649-L4782`), `atomic_write_json(session_rec_path, ...)` executes only at `L4752` *after* the `timed_out_kind` (`408`/`504`), `turn_failed` (`502`), and `output-schema-validation-failed` (`422`) branches raise `HermesWorkerError`. Consequently, when an initial `exec --session <slug>` turn finishes `90%` of its edits cleanly (`violations == []`) and hits `max_turns` (`502`) or `idle-timeout` (`408`), no `<session_key>.json` file exists on disk, forcing operators to restart from scratch instead of running a warm `hermes_worker.py resume --session <slug>` turn.

4. **Bottleneck 4 (Windows `CRLF` Whole-File Diff Flood & Blindness to New Untracked Files `??` in `build_bounded_review_prompt`)**:
   - In `v163-coral-review` (`review --preset coral --uncommitted`, `18,840 ms`, `30,847` tokens), `build_bounded_review_prompt(...)` (`L3567-L3660`) invoked `git diff --no-ext-diff --no-textconv HEAD --` without `--ignore-cr-at-eol`. On Windows working trees where `.agents/hooks/pre_tool_use_policy.py` (`9,330` lines) has `CRLF` in the working copy vs `LF` in `HEAD`, the raw diff flooded the entire `MAX_REVIEW_DIFF_BYTES` (`96 KiB`) window with synthetic line-ending churn, truncating later files.
   - Simultaneously, `git diff HEAD --` completely omits untracked working-tree files (`??`, such as a newly authored `tests/harness/test_*.py` or `docs/specs/*.spec.md` file), leaving new files invisible to `hermes_worker.py review --uncommitted`.

---

## 2. Research & Global Benchmark

1. **Empirical CoralBricks `DeepSeek V4.1 Flash (--reasoning max)` Latency & Turn Distribution (`2026-12-24` Production Telemetry)**:
   - Under `--reasoning max` (`552B` MoE frontier model with deep internal reasoning blocks), silent CoT phases between tool results and final synthesis routinely span `160s–240s` without emitting intermediate `stdout` `stream-json` lines, while multi-file (`4–8` files) read-edit-verify cycles require `28–44` agent turns (`300s–560s` total wall time).
   - Scaling high-reasoning (`xhigh`, `max`, `ultra`) `workspace-write` defaults to `600.0s` wall / `300.0s` idle / `48` max turns (and `resume` `workspace-write` to `480.0s` wall / `300.0s` idle, `read-only` & `review` to `360.0s` wall / `240.0s` idle) stays strictly inside the existing hard `max_wall` ceilings (`900.0s` for `exec`/`resume`, `600.0s` for `review`) and `1..64` `--max-turns` validator bounds while eliminating premature `25`-turn and `150s`-idle aborts.

2. **`Hermes Agent v1.0.7` Startup `stderr` Session Banner vs `stdout` `stream-json` Lifecycle**:
   - In `Hermes Agent v1.0.7` (`hermes chat -Q --format stream-json --source tool`), when `system/init` omits `session_id` or flushes `session_id` only in the terminal `"result"` event on `stdout`, the gateway writes a line-oriented session header (`Session: <id>` or `session_id: <id>`) to `stderr` at session initialization. Stripping ANSI CSI/OSC sequences (`strip_ansi(stderr_raw)`) and matching a strict line-anchored pattern validated by `validate_hermes_session_id(...)` (`HERMES_SESSION_ID_RE = \A[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z`) recovers the exact session handle safely without accepting arbitrary multi-word stderr diagnostic strings.

3. **Git Diff EOL Normalization & Untracked File Ordering (`git diff --ignore-cr-at-eol` & `git ls-files --others --exclude-standard -z`)**:
   - Git's built-in `--ignore-cr-at-eol` flag treats `CRLF` and `LF` at end-of-line as identical during hunk generation while still reporting genuine whitespace or content edits, collapsing `9,330`-line `LF -> CRLF` noise down to only the actual modified hunks.
   - `git ls-files --others --exclude-standard -z` enumerates untracked non-ignored paths as NUL-delimited repository-relative POSIX paths (respecting `.gitignore` and `.git/info/exclude`), avoiding shell quoting/encoding bugs on non-ASCII filenames. Inspecting each candidate with `os.lstat` (`stat.S_ISREG` and `not (st_file_attributes & 0x400)`) blocks named-pipe hangs and NTFS junction/symlink escapes during diff assembly.

---

## 3. Architecture & Conference Decisions

### ADR-01 (`확정 결정: 1-A`): High-Reasoning (`xhigh` / `max` / `ultra`) Automatic Budget & `max_turns` Scaling with `0-Diff` Standard Defaults
- **Decision**:
  1. Define constants in `scripts/harness/hermes_worker.py`:
     - `HIGH_REASONING_EFFORTS: frozenset[str] = frozenset({"xhigh", "max", "ultra"})`
     - `HIGH_REASONING_WORKSPACE_WRITE_DEFAULT_TURNS: int = 48`
     - `HIGH_REASONING_MODE_BUDGETS: dict[tuple[str, str], tuple[float, float, float]]`:
       - `("preflight", "read-only")`: `(20.0, 60.0, 15.0)`
       - `("review", "read-only")`: `(360.0, 600.0, 240.0)`
       - `("exec", "read-only")`: `(360.0, 900.0, 240.0)`
       - `("exec", "workspace-write")`: `(600.0, 900.0, 300.0)`
       - `("resume", "read-only")`: `(360.0, 900.0, 240.0)`
       - `("resume", "workspace-write")`: `(480.0, 900.0, 300.0)`
  2. Extend `_resolve_budgets(mode: str, raw_wall: float | None, raw_idle: float | None, *, reasoning: str | None = None, sandbox: str = "read-only") -> tuple[float, float]` with backward-compatible keyword defaults (`reasoning=None`, `sandbox="read-only"`):
     - When `(reasoning or "").strip().lower() in HIGH_REASONING_EFFORTS`, select `(def_wall, max_wall, def_idle)` from `HIGH_REASONING_MODE_BUDGETS.get((mode, sandbox), MODE_BUDGETS[mode])`; otherwise use `MODE_BUDGETS[mode]`.
     - Explicit CLI `raw_wall` (`--timeout`) and `raw_idle` (`--idle-timeout`) always override `def_wall` and `def_idle` while enforcing `0 < wall_b <= max_wall` and `0 < idle_b <= max_wall` (returning `(wall_b, min(idle_b, wall_b))`).
  3. In `run_hermes_worker(...)`:
     - Validate CLI `--timeout`/`--idle-timeout` early, then re-compute `wall_budget, idle_budget = _resolve_budgets(mode, timeout_opt, idle_opt, reasoning=route.reasoning, sandbox=effective_sandbox)` **after** `route` and `effective_sandbox` are resolved on `preflight`, `review`, and `exec`, and **after** `prior_record` restores `route.reasoning` and `effective_sandbox` on `resume` (immediately before `exec_wall_budget` / CoralBricks lock wait calculation).
     - On `exec` with `effective_sandbox == "workspace-write"` and `max_turns_opt is None`, resolve `default_turns = HIGH_REASONING_WORKSPACE_WRITE_DEFAULT_TURNS` (`48`) when `route.reasoning.strip().lower() in HIGH_REASONING_EFFORTS`, else `25` (`1` when `effective_sandbox == "read-only"`).

### ADR-02 (`확정 결정: 2-A`): ANSI-Stripped `stderr` Session-ID Fallback & Clean-Integrity Recoverable Session Persistence
- **Decision**:
  1. Define `STDERR_SESSION_ID_RE = re.compile(r"(?m)^\s*(?:Session|session_id):\s*([A-Za-z0-9][A-Za-z0-9._:-]{0,127})\s*$")` and helper `_extract_stderr_session_id(stderr_text: str) -> str | None`:
     - Run `clean_err = strip_ansi(stderr_text or "")`, scan `STDERR_SESSION_ID_RE.finditer(clean_err)`, validate the last captured group via `validate_hermes_session_id(...)`, and return `None` if no valid token matches.
     - In `run_hermes_worker(...)`, after `diff_integrity_snapshot(...)` completes, resolve `active_hsid`:
       1. `run_res.hermes_session_id` if present on `stdout` `stream-json`;
       2. else `resume_hermes_sid` if `mode == "resume"`;
       3. else `_extract_stderr_session_id(stderr_raw)` when `run_res is not None` and `run_res.invalid_session_id_error is None`.
  2. Define `_persist_session_record(...)` writing the canonical `<session_key>.json` dictionary (`round_count = round_num`, preserving `created_epoch` from `prior_record` when resuming):
     - Never call `_persist_session_record(...)` if `violations` is non-empty (`403`/`422` integrity/out-of-scope breach), `exec_err is not None`, `run_res.invalid_session_id_error is not None`, `run_res.kill_switch_reason is not None` (`403` `T12` forbidden tool), or `AUTH_ERROR_RE` matched (`503` `authentication-unavailable`).
     - When `session_slug is not None` and `session_rec_path is not None` and `active_hsid` passes `validate_hermes_session_id(active_hsid)`, call `_persist_session_record(...)` **before** raising recoverable `HermesWorkerError` on:
       - `408` `idle-timeout` / `504` `wall-timeout` (`exit_code = 3`, `retryable = True`),
       - `502` `upstream-turn-failed` (`exit_code = 4`, `retryable = True`), and
       - `422` `output-schema-validation-failed` (`exit_code = 4`, `retryable = True`),
       as well as on normal `200` `ok: True` completion (`exit_code = 0`).
     - The non-zero error return code and RFC 9457 Problem Details envelope (`ok: False`, `hermes_session_id: active_hsid`, `changed_files: changed_files`) remain completely unchanged so callers never mistake a partial/timed-out turn for `exit_code = 0`, while subsequent `hermes_worker.py resume --session <slug>` succeeds cleanly up to `MAX_RESUME_ROUNDS = 3`.

### ADR-03 (`확정 결정: 3-A`): `--ignore-cr-at-eol` CRLF Noise Elimination & Bounded Untracked File Diff Synthesis in `build_bounded_review_prompt`
- **Decision**:
  1. Add `"--ignore-cr-at-eol"` to every `_run_safe_git` `diff` and `show` command inside `build_bounded_review_prompt(...)` (`uncommitted` `HEAD` and index/worktree fallback, `base_ref` `base...HEAD` and `base` fallback, and `commit_sha` `show --format=medium`).
  2. When `uncommitted=True`:
     - Execute `r_untracked = _run_safe_git(repo_root, empty_hooks_dir, ["ls-files", "--others", "--exclude-standard", "-z"])`.
     - If `r_untracked.returncode == 0` and `r_untracked.stdout`:
       - Decode UTF-8 NUL-separated entries (`raw_entry.decode("utf-8", errors="surrogateescape")` rejected on surrogates / NUL / `..` / leading `/`), normalize POSIX relative path `rel_p`, skip any path containing `VCS_INTERNAL_SEGMENTS` or matching `VCS_SHORTNAME_RE`, verify containment under `repo_root` without any symlink or NTFS junction along parent components, and verify `os.lstat(full_p)` satisfies `stat.S_ISREG(st.st_mode)` and `not bool(getattr(st, "st_file_attributes", 0) & 0x400)`.
       - Sort accepted untracked relative paths deterministically by `(1 if rel_p.lower().endswith((".md", ".txt")) else 0, rel_p)` so source/hook/test/config files always precede prose Markdown/text documents within the `96 KiB` review window.
       - While `len(diff_bytes) <= MAX_REVIEW_DIFF_BYTES`:
         - Read at most `MAX_REVIEW_DIFF_BYTES + 4096` bytes from `full_p` (plus `st.st_size` from `os.lstat`).
         - If `b"\x00" in sample_bytes` or `sample_bytes.decode("utf-8")` raises `UnicodeDecodeError` (when not mid-character at truncation boundary; check full bytes if `st.st_size <= MAX_REVIEW_DIFF_BYTES * 2`, else `utf-8` incremental/error check), format a 1-line binary notice:
           `diff --git a/{rel_p} b/{rel_p}\nnew file mode 100644\nBinary untracked file {rel_p} ({st.st_size} bytes) omitted\n`.
         - Otherwise normalize `\r\n` -> `\n` and `\r` -> `\n`, split lines, and synthesize a standard unified new-file diff block (`diff --git a/{rel_p} b/{rel_p}`, `new file mode 100644`, `--- /dev/null`, `+++ b/{rel_p}`, `@@ -0,0 +1,{len(lines)} @@`, `+{line}\n`), appending UTF-8 bytes to `diff_bytes` until `len(diff_bytes) > MAX_REVIEW_DIFF_BYTES` (at which point the existing `MAX_REVIEW_DIFF_BYTES` truncation footer `\n...[diff truncated at 96 KiB]...` engages identically).

### ADR-04 (`확정 결정: 4-승인`): Scoped `V163_ALIGNMENT_COMMIT_HEAD` Guard & Two-Card Live CoralBricks Dogfooding Partition
- **Decision**:
  1. In `tests/harness/test_cli_v163_alignment.py` (`test_08`), add `V163_ALIGNMENT_COMMIT_HEAD = "7453e4e928c9c9ddc52d29d7a8fc7895dd9d7172"` and include `"scripts/harness/hermes_worker.py"` in `protected_paths` specifically when `head_sha != V163_ALIGNMENT_COMMIT_HEAD` (once Phase 2 is committed, `head_sha` advances past `V163_ALIGNMENT_COMMIT_HEAD` and `scripts/harness/hermes_worker.py` automatically re-locks to `0-diff` vs `HEAD`!), while keeping **all `27` earlier `tests/harness/test_*.py` suites at `100%` `0-diff`**.
  2. Split implementation across two disjoint cards:
     - **`CARD-HTUNE-KERNEL` (`Gemini Carbon High` `agy-worker`, `8` files)**: `scripts/harness/hermes_worker.py`, `tests/harness/test_cli_v163_alignment.py`, `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`, `.agents/skills/terukirdo-roles/SKILL.md` (`body_lstrip < 24,000` B), `docs/harness/slash-skills/hermes/SKILL.md` (frontmatter `<= 450` B), and final ledgers `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`.
     - **`CARD-HTUNE-CORAL` (`Helium Hermes Operator` live-dogfooding `/hermes --preset coral`, `4` files)**: `docs/harness/multi-engine-dispatch.md`, `docs/harness/skills-manual.md`, `README.md` (`Harness_Tests-188_Passed`), and `tests/harness/test_hermes_telemetry_tuning.py` (`7` tests -> `188` total tests across `29` suites), followed by a live dogfooded `python -B -X utf8 scripts/harness/hermes_worker.py review --preset coral --uncommitted` pass verifying the `48`-turn / `600s`-wall / `300s`-idle defaults and CRLF-clean untracked-inclusive diff review in real production telemetry.

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (`13` Total Files: `1` Spec File + `8` `CARD-HTUNE-KERNEL` Files + `4` `CARD-HTUNE-CORAL` Files)

1. **Frozen Specification (`CARD-HTUNE-SPEC` — `1` File)**:
   - `docs/specs/20261224_hermes_telemetry_tuning.spec.md`
2. **Kernel Bridge, `V163` Head-Scoped Guard, Slash/Role Skills & Operational Ledgers (`CARD-HTUNE-KERNEL` — `8` Files)**:
   - `scripts/harness/hermes_worker.py`
   - `tests/harness/test_cli_v163_alignment.py`
   - `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`
   - `.agents/skills/terukirdo-roles/SKILL.md`
   - `docs/harness/slash-skills/hermes/SKILL.md`
   - `MEMORY.md`
   - `docs/Terukirdo_Trajectory.txt`
   - `docs/handoff/current-state.md`
3. **Live-Dogfooded CoralBricks Non-Kernel Documentation & Dedicated Regression Suite (`CARD-HTUNE-CORAL` — `4` Files, `0` Overlap with `CARD-HTUNE-KERNEL` or `hermes_worker.py` Protected Surfaces)**:
   - `docs/harness/multi-engine-dispatch.md`
   - `docs/harness/skills-manual.md`
   - `README.md`
   - `tests/harness/test_hermes_telemetry_tuning.py`

### 4.2 Out-of-Scope & Strictly Protected `0-Diff` Files (`HEAD 7453e4e928c9c9ddc52d29d7a8fc7895dd9d7172`)

- **Untouched Earlier Baseline Test Suites (`0-diff`)**: All `27` pre-`v1.6.3` `tests/harness/test_*.py` files (`UNTOUCHED_27_BASELINE_TEST_FILES` in `test_cli_v163_alignment.py`).
- **Untouched Production Scripts, Hooks, Schemas & SSOT (`0-diff`)**: `scripts/harness/validate_harness.py`, `scripts/harness/sync_harness.py`, `scripts/harness/codex_worker.py`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `.agents/hooks/common.py`, `.agents/hooks/pre_tool_use_policy.py`, `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, `.agents/schemas/*`, `AGENTS.md`, `.agents/rules/*`, `Terukirdo_Protocol_v6.0.md`, all `9` `.agents/skills/terukirdo-roles/personas/*.md`, and unstaged `.terkirdo_pre_cache.md`.

---

## 5. Data & Deterministic State Machine

### 5.1 Budget & Turn Scaling Matrix (`scripts/harness/hermes_worker.py`)

| Mode | Sandbox | Standard Reasoning (`none`, `minimal`, `low`, `medium`, `high`) `def_wall / def_idle / max_wall` & Default `max_turns` | High Reasoning (`xhigh`, `max`, `ultra` — incl. `--preset coral` / `coralbricks`) `def_wall / def_idle / max_wall` & Default `max_turns` |
| --- | --- | --- | --- |
| `preflight` | `read-only` | `20.0s / 15.0s / 60.0s` · `1` turn | `20.0s / 15.0s / 60.0s` · `1` turn |
| `review` | `read-only` | `180.0s / 90.0s / 600.0s` · `1` turn | `360.0s / 240.0s / 600.0s` · `1` turn |
| `exec` | `read-only` | `300.0s / 150.0s / 900.0s` · `1` turn | `360.0s / 240.0s / 900.0s` · `1` turn |
| `exec` | `workspace-write` | `300.0s / 150.0s / 900.0s` · `25` turns | `600.0s / 300.0s / 900.0s` · `48` turns |
| `resume` | `read-only` | `240.0s / 150.0s / 900.0s` · frozen (`1` default) | `360.0s / 240.0s / 900.0s` · frozen (`1` default) |
| `resume` | `workspace-write` | `240.0s / 150.0s / 900.0s` · frozen (`25` default) | `480.0s / 300.0s / 900.0s` · frozen (`48` default) |

### 5.2 Deterministic Execution, Session Recovery & Review State Machine

| State | Trigger / Condition | Deterministic Action | Next State | Observable Exit / Wire Contract |
| --- | --- | --- | --- | --- |
| `S0_BUDGET_RESOLVE` | `exec`, `resume`, or `review` resolves `route.reasoning` and `effective_sandbox` (from CLI/preset or `prior_record` on `resume`) | Call `_resolve_budgets(mode, timeout_opt, idle_opt, reasoning=route.reasoning, sandbox=effective_sandbox)` and compute `effective_max_turns` (`48` on high-reasoning `exec` `workspace-write` when `--max-turns` omitted) | `S1_LIVE_TURN` | High-reasoning `workspace-write` gets `600s/300s/48t` (`exec`) or `480s/300s/48t` (`resume`); explicit CLI overrides win; non-high-reasoning stays `300s/150s/25t` |
| `S1_CLEAN_COMPLETION` | `hermes.exe` exits `0` with `violations == []` and valid schema (if any); `session_slug` present | Resolve `active_hsid` (`stdout` `stream-json` -> `resume_hermes_sid` -> ANSI-stripped `STDERR_SESSION_ID_RE`), persist `<session_key>.json` (`round_count = round_num`), emit `200` envelope | `COMPLETED_OK` | `exit_code == 0`, `"ok": true`, `"status": 200`, `"hermes_session_id": "<id>"` |
| `S2_RECOVERABLE_PARTIAL_STOP` | `violations == []`, zero `T12`/invalid-sid/auth faults, `session_slug` present, valid `active_hsid` (from `stdout` or `stderr` fallback), AND turn hits `408` `idle-timeout`, `504` `wall-timeout`, `502` `upstream-turn-failed`, or `422` `output-schema-validation-failed` | Atomically write `<session_key>.json` (`round_count = round_num`, `hermes_session_id = active_hsid`, frozen route/sandbox/allowed_files) **before** raising `HermesWorkerError` | `RECOVERABLE_VIA_RESUME` | `exit_code == 3` (`408`/`504`) or `exit_code == 4` (`502`/`422`), `"ok": false`, `"hermes_session_id": "<id>"`, `<session_key>.json` present on disk for `resume --session <slug>` |
| `S3_SECURITY_OR_INTEGRITY_ABORT` | `violations != []` (`403`/`422` protected/VCS/reparse/out-of-scope write), `T12` `forbidden-tool-invocation` (`403`), `invalid-hermes-session-id` (`403`), or `authentication-unavailable` (`503`) | Skip `_persist_session_record(...)` unconditionally; leave any prior session record unadvanced or absent; raise `HermesWorkerError` | `TERMINATED_UNRECOVERABLE` | `exit_code == 4` (or `2` on `503`), `"ok": false`; zero `<session_key>.json` written for the failed round |
| `S4_BOUNDED_DIFF_REVIEW` | `review --uncommitted` (or `--base` / `--commit`) runs `build_bounded_review_prompt(...)` | Run `git diff/show --no-ext-diff --no-textconv --ignore-cr-at-eol ...`; on `--uncommitted`, append regular non-reparse untracked files (`ls-files --others --exclude-standard -z`, code/tests sorted before `.md`/`.txt`, binary 1-line notice) up to `96 KiB` | `S1_LIVE_TURN` | `0` bytes of pure `LF <-> CRLF` noise; untracked `.py`/`.md` files appear as `+++ b/<rel_p>` unified new-file hunks inside `<= 96 KiB` prompt |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-01 (High-Reasoning `{"xhigh", "max", "ultra"}` Automatic Budget & `48`-Turn Scaling vs `0-Diff` Standard Defaults & Explicit Overrides)**:
   - **Given** `scripts/harness/hermes_worker.py` with `HIGH_REASONING_EFFORTS`, `HIGH_REASONING_MODE_BUDGETS`, and `HIGH_REASONING_WORKSPACE_WRITE_DEFAULT_TURNS = 48`,
   - **When** `_resolve_budgets(...)` and `run_hermes_worker(...)` evaluate (a) `exec --preset coral --sandbox workspace-write` (`reasoning="max"`), (b) `exec --preset qwen --reasoning xhigh --sandbox read-only`, (c) `review --preset coral --uncommitted`, (d) `resume --session <coral-slug>` (without passing `--preset` or `--reasoning` on the `resume` CLI), (e) `exec --preset deepseek --sandbox workspace-write` (`reasoning="medium"`), and (f) `exec --preset coral --sandbox workspace-write --timeout 120 --idle-timeout 45 --max-turns 12`,
   - **Then** (a) resolves `wall=600.0s`, `idle=300.0s`, `max_turns=48`; (b) and (c) resolve `wall=360.0s`, `idle=240.0s`, `max_turns=1`; (d) restores `reasoning=="max"` and `sandbox=="workspace-write"` from `prior_record` and resolves `wall=480.0s`, `idle=300.0s`, `max_turns=48`; (e) preserves exact legacy defaults `wall=300.0s`, `idle=150.0s`, `max_turns=25`; and (f) honors explicit CLI overrides `wall=120.0s`, `idle=45.0s`, `max_turns=12` while still rejecting `--timeout > 900.0` (`exec`/`resume`) or `> 600.0` (`review`) with `exit_code == 1` (`status == 400`).

2. **AC-02 (ANSI-Stripped `stderr` Session-ID Fallback Extraction & Malformed-Banner Immunity)**:
   - **Given** a `hermes` child process that prints `\x1b[36mSession: local-20261224_cb99ff\x1b[0m\n` (or `session_id: 20261224_120000_ab12cd`) on `stderr` at startup and is terminated by `408` `idle-timeout` or exits `1` before emitting a `stdout` `"result"` `session_id`, versus `stderr` containing unrelated error colons (`Error: connection reset`) or path traversal (`Session: ../evil`),
   - **When** `_extract_stderr_session_id(...)` and `run_hermes_worker(...)` process `stderr_raw`,
   - **Then** valid line-anchored session banners populate `active_hsid` (`"local-20261224_cb99ff"` / `"20261224_120000_ab12cd"`) in the returned RFC 9457 Problem Details envelope, whereas unrelated diagnostic lines and invalid session tokens return `None` without false-positive extraction.

3. **AC-03 (Recoverable `<session_key>.json` Persistence on Clean-Integrity `408` / `504` / `502` / `422-Schema` & Subsequent Warm `resume`)**:
   - **Given** `exec --preset coral --session rec-s1 --sandbox workspace-write --allowed-file allowed.txt` where Round 1 modifies `allowed.txt` cleanly (`violations == []`), emits `Session: local-rec01` on `stderr`, and terminates with either `408` `idle-timeout` (`exit_code == 3`) or `502` `upstream-turn-failed` (`exit_code == 4`),
   - **When** the caller inspects the Round 1 return envelope and subsequently invokes `resume --session rec-s1 --prompt "finish remaining work"`,
   - **Then** Round 1 still returns its exact non-zero `exit_code` (`3` or `4`) with `"ok": false`, `"hermes_session_id": "local-rec01"`, and `"changed_files": ["allowed.txt"]`, `<session_key>.json` exists on disk with `"round_count": 1`, `"max_turns": 48`, and `"hermes_session_id": "local-rec01"`, and Round 2 `resume --session rec-s1` replays `--resume local-rec01 -p uc790-ub3d9-01-ud300 --reasoning max --max-turns 48` and completes with `exit_code == 0` (`"round": 2`).

4. **AC-04 (Zero Session Persistence on `403` Security / Integrity / Out-of-Scope-Write / `T12` Kill-Switch Violations)**:
   - **Given** `exec --session bad-s1` runs that emit a valid `Session: local-bad01` on `stderr` or `stdout` but trigger (a) an unauthorized write outside `--allowed-file` (`out-of-scope-write`), (b) protected-file tampering (`AGENTS.md` -> `protected-path-violation`), or (c) a `T12` forbidden tool call in `read-only` mode (`forbidden-tool-invocation`),
   - **When** `run_hermes_worker(...)` aborts with `exit_code == 4`,
   - **Then** `<session_key>.json` is **not** created on disk, preventing any `resume` continuation of a policy-violating session.

5. **AC-05 (`--ignore-cr-at-eol` CRLF Churn Suppression & Deterministic Code-First Untracked File Inclusion in `build_bounded_review_prompt`)**:
   - **Given** a Git repository where (a) a tracked `1,000`-line file has all line endings flipped from `LF` in `HEAD` to `CRLF` in the working tree with only `1` real modified line, and (b) three untracked files exist: `z_doc.md` (UTF-8 Markdown), `a_module.py` (UTF-8 Python code), and `blob.bin` (binary file containing `\x00`), plus an ignored file matching `.gitignore`,
   - **When** `build_bounded_review_prompt(repo_root, empty_hooks_dir, uncommitted=True)` executes,
   - **Then** the generated diff omits the `999` unchanged `CRLF` lines of the tracked file (including only the `1` real hunk), excludes the `.gitignore`-matched file, places `+++ b/a_module.py` *before* `+++ b/z_doc.md`, emits the 1-line `Binary untracked file blob.bin (... bytes) omitted` notice without raw NUL corruption, and enforces the `MAX_REVIEW_DIFF_BYTES` (`96 KiB`) cap cleanly.

6. **AC-06 (Live CoralBricks Dogfooding of `CARD-HTUNE-CORAL` & Real-Telemetry `review --preset coral --uncommitted` Verification)**:
   - **Given** `CARD-HTUNE-KERNEL` applied to `scripts/harness/hermes_worker.py` and `tests/harness/test_cli_v163_alignment.py`,
   - **When** `Helium Hermes Operator` executes `CARD-HTUNE-CORAL` (`docs/harness/multi-engine-dispatch.md`, `docs/harness/skills-manual.md`, `README.md`, and `tests/harness/test_hermes_telemetry_tuning.py`) via live `hermes_worker.py exec --preset coral --sandbox workspace-write` and runs `hermes_worker.py review --preset coral --uncommitted`,
   - **Then** the live CoralBricks worker runs under the new `600s` wall / `300s` idle / `48`-turn defaults serialized by `provider_coralbricks_concurrency_1.lock`, `build_bounded_review_prompt` produces `0` bytes of `LF <-> CRLF` noise while including untracked `tests/harness/test_hermes_telemetry_tuning.py`, and the 0th-pass CoralBricks review returns `exit_code == 0` with `0` open proven 4-element `P1`/`P2` findings.

7. **AC-07 (Full `188/188` Suite Green Across `29` Suites, `0-Diff` Across All `27` Pre-`v1.6.3` Baseline Suites & Strict Harness Budgets)**:
   - **Given** completion of `CARD-HTUNE-KERNEL` and `CARD-HTUNE-CORAL`,
   - **When** `python -B -X utf8 scripts/harness/validate_harness.py --strict`, `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`, `git diff --name-only HEAD`, and `git diff --check` execute,
   - **Then** all `188` unit tests across `29` test suites (`181` prior + `7` new tests in `tests/harness/test_hermes_telemetry_tuning.py`) pass with `exit_code == 0`, `README.md` displays `Harness_Tests-188_Passed`, `.agents/skills/terukirdo-roles/SKILL.md` satisfies `body_lstrip < 24,000` B, `docs/harness/slash-skills/hermes/SKILL.md` frontmatter is `<= 450` B, `docs/harness/skills-manual.md` preserves all `### 1)`..`### 22)` headings and valid relative links, all `27` pre-`v1.6.3` baseline test files plus `AGENTS.md`, `safety.md`, `Terukirdo_Protocol_v6.0.md`, `validate_harness.py`, `pre_tool_use_policy.py`, `common.py`, `sync_harness.py`, `codex_worker.py`, `hermes_disasm.py`, `hermes_guest.py`, and all `9` `personas/*.md` have **`0-diff` vs `HEAD` (`7453e4e928c9c9ddc52d29d7a8fc7895dd9d7172`)**, `100%` of core scripts use Python stdlib/internal modules only, and `git diff --check` exits `0`.

---

## 7. Execution Cards

### Card 1: `CARD-HTUNE-KERNEL` — `scripts/harness/hermes_worker.py` Telemetry Tuning (`ADR-01`..`ADR-03`), Scoped `V163` Head Guard, `/hermes` Role/Slash Skill Sync & Final Ledgers

- **Target Skill**: `implement-feature` (`.agents/skills/implement-feature/SKILL.md`)
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")` on `Gemini Carbon (High)`
- **Allowed Files (`8` Files)**:
  - `scripts/harness/hermes_worker.py`
  - `tests/harness/test_cli_v163_alignment.py`
  - `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `docs/harness/slash-skills/hermes/SKILL.md`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
- **Forbidden Files**:
  - All `4` `CARD-HTUNE-CORAL` files (`docs/harness/multi-engine-dispatch.md`, `docs/harness/skills-manual.md`, `README.md`, `tests/harness/test_hermes_telemetry_tuning.py`)
  - All `27` earlier baseline test files (`UNTOUCHED_27_BASELINE_TEST_FILES`), `AGENTS.md`, `.agents/rules/*`, `Terukirdo_Protocol_v6.0.md`, `.agents/hooks/*`, `scripts/harness/{validate_harness,sync_harness,codex_worker}.py`, `scripts/{hermes_disasm,hermes_guest}.py`, all `9` `personas/*.md`, and unstaged `.terkirdo_pre_cache.md`

#### Operational Why Contract (`L3 — Operational`)

```yaml
why: >-
  Eliminate premature 25-turn (502) and 150s-idle (408) aborts on high-reasoning
  (xhigh/max/ultra) Hermes worker runs, preserve recoverable session handles from
  stderr/stdout across clean-integrity timeouts and turn-cap stops so operators can
  resume warmly without losing completed work, and remove Windows CRLF noise while
  exposing untracked files in uncommitted Git diff reviews.
operational_definition: >-
  hermes_worker.py automatically scales high-reasoning defaults (600s/300s/48 turns on
  exec workspace-write, 480s/300s on resume workspace-write, 360s/240s on read-only and
  review) after route and prior_record resolution while keeping non-high-reasoning
  defaults untouched; extracts fallback session IDs via ANSI-stripped STDERR_SESSION_ID_RE
  and persists <session_key>.json on clean-integrity 408/504/502/422-schema stops (never
  on 403/integrity/out-of-scope/T12 violations); and passes --ignore-cr-at-eol plus
  bounded code-first untracked unified diffs in build_bounded_review_prompt.
primary_failure_cost: >-
  Wasted multi-minute frontier reasoning runs aborting at turn 25 or 150s CoT idle with
  null session_id and unresumable state, or 96 KiB review prompts blinded by CRLF line
  endings and missing newly created untracked source/test files.
unacceptable_failures:
  - Altering default wall, idle, or max_turns budgets for non-high-reasoning (none/minimal/low/medium/high) routes or ignoring explicit CLI --timeout/--idle-timeout/--max-turns flags.
  - Persisting <session_key>.json when violations is non-empty, when T12 forbidden-tool kill-switch fired, or when active_hsid fails validate_hermes_session_id.
  - Following escaping symlinks/NTFS junctions, reading named pipes, or corrupting UTF-8 prompts with raw binary NUL bytes when enumerating untracked files in build_bounded_review_prompt.
  - Modifying any of the 27 pre-v1.6.3 baseline test files or exceeding terukirdo-roles/SKILL.md (< 24,000 B body_lstrip) / slash-skills/hermes/SKILL.md (<= 450 B frontmatter) caps.
runtime_scenarios:
  - Multi-file workspace-write run on --preset coral (--reasoning max) consuming > 25 tool turns and > 150s final CoT synthesis.
  - Clean-integrity 408 idle-timeout where hermes.exe emitted Session: local-<hex> on stderr only, followed by warm hermes_worker.py resume --session <slug>.
  - Policy-violating workspace-write run modifying an unauthorized file and attempting subsequent resume.
  - Uncommitted diff review on a Windows repository containing CRLF working-tree files and newly created untracked Python test files.
recovery_expectations:
  - Clean-integrity 408/504/502/422-schema stops return their deterministic non-zero Problem Details envelope with populated hermes_session_id and persisted <session_key>.json so immediate resume --session <slug> continues from the exact saved conversation state.
  - Post-commit HEAD advancement past V163_ALIGNMENT_COMMIT_HEAD automatically re-engages the 0-diff check on scripts/harness/hermes_worker.py in test_cli_v163_alignment.py.
observability_requirements:
  - RFC 9457 Problem Details and 200 OK JSON envelopes report exact hermes_session_id (including stderr fallback recovery), changed_files, duration_ms, and schema-valid review verdicts within <= 16,384 ASCII bytes.
```

#### Verification Commands

- `python -B -X utf8 scripts/harness/hermes_worker.py preflight --preset coral`
- `python -B -X utf8 scripts/harness/validate_harness.py --strict`
- `python -B -X utf8 -m unittest tests.harness.test_cli_v163_alignment tests.harness.test_helium_hermes_worker tests.harness.test_coralbricks_hermes_preset`
- `git diff --check`

---

### Card 2: `CARD-HTUNE-CORAL` — Live CoralBricks (`/hermes --preset coral`) Dogfooded Dispatch/Manual Docs, `test_hermes_telemetry_tuning.py` (`+7` Tests -> `188` Total) & Live CRLF-Clean Untracked Diff Review

- **Target Skill**: `verify-change` (`.agents/skills/verify-change/SKILL.md`) via Slash-Authorized `Helium Hermes Operator` (`docs/harness/slash-skills/hermes/SKILL.md` · `scripts/harness/hermes_worker.py --preset coral`)
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `Helium Hermes Operator` (`invoke_subagent(TypeName="self", Model="inherit", Role="Helium Hermes Operator", ...)` live-dogfooding the newly tuned `scripts/harness/hermes_worker.py exec|review --preset coral` on `deepseek-v4.1-flash-abliterated-value`, `--reasoning max`, `600s` wall / `300s` idle / `48` max turns, `provider_coralbricks_concurrency_1.lock` `Concurrency = 1` FIFO lock) -> followed by canonical `first-reviewer` (`Model="pro"`) -> `tech-expert` (`Model="pro"`) -> `universal-final-controller` (`Model="flash"`) -> `final-approach-control` (`Model="flash"`)
- **Allowed Files (`4` Files — `100%` Outside `hermes_worker.py` `PERMANENT_PROTECTED_FILES` & `PERMANENT_PROTECTED_DIRS`)**:
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/skills-manual.md`
  - `README.md`
  - `tests/harness/test_hermes_telemetry_tuning.py`
- **Forbidden Files**:
  - Every file in `PERMANENT_PROTECTED_FILES` and `PERMANENT_PROTECTED_DIRS` (`.agents/**`, `scripts/harness/**`)
  - All `8` `CARD-HTUNE-KERNEL` files, `docs/specs/20261224_hermes_telemetry_tuning.spec.md`, all `28` existing `tests/harness/test_*.py` suites, and unstaged `.terkirdo_pre_cache.md`

#### Operational Why Contract (`L3 — Operational`)

```yaml
why: >-
  Prove the tuned high-reasoning budgets (600s/300s/48 turns), recoverable session
  persistence, and CRLF-clean untracked diff review in live CoralBricks production
  telemetry while synchronizing non-kernel dispatch/manual documentation and adding
  a deterministic 7-test regression suite (188 total tests across 29 suites).
operational_definition: >-
  Helium Hermes Operator runs hermes_worker.py exec --preset coral --sandbox
  workspace-write --allowed-file ... to update docs/harness/multi-engine-dispatch.md,
  docs/harness/skills-manual.md, README.md (Harness_Tests-188_Passed), and author
  tests/harness/test_hermes_telemetry_tuning.py (7 tests verifying AC-01..AC-07),
  then executes live hermes_worker.py review --preset coral --uncommitted confirming
  0 CRLF noise, full visibility of untracked test_hermes_telemetry_tuning.py, and
  0 open P1/P2 findings.
primary_failure_cost: >-
  Shipping untuned or unverified high-reasoning session/review code paths without live
  CoralBricks validation, breaking relative links or numbered headings in
  docs/harness/skills-manual.md, or leaving README.md badge count out of sync with
  discovered unittest total (188).
unacceptable_failures:
  - Touching any file outside the 4 authorized non-kernel paths or breaking any of the 22 numbered sections and >= 90 verified relative links in docs/harness/skills-manual.md.
  - Introducing gemini-pro-orchestrator-argon, Opus 5.5, Sonnet 5.5, UTF-8 BOMs, three-slash file: URIs, or non-stdlib imports.
  - Leaving README.md badge mismatched against discovered unittest count (188) or skipping the live hermes_worker.py review --preset coral --uncommitted verification pass.
runtime_scenarios:
  - Live CoralBricks --preset coral workspace-write execution authoring test_hermes_telemetry_tuning.py and updating non-kernel docs without hitting 25-turn or 150s-idle aborts.
  - Full 29-suite unittest discovery run (188/188 tests) on Windows Python 3.14.
  - Live CoralBricks 0th-pass uncommitted diff review auditing both tracked edits (scripts/harness/hermes_worker.py) and untracked tests/harness/test_hermes_telemetry_tuning.py with --ignore-cr-at-eol active.
recovery_expectations:
  - If a live CoralBricks turn hits transient network timeout or turn limit cleanly, the newly persisted <session_key>.json allows immediate warm resume --session <slug> continuation.
  - Any proven 4-element P1/P2 defect reported by the 0th-pass review is resolved in its owning card and re-verified across all 188 unit tests prior to canonical pro/flash gates.
observability_requirements:
  - Single-line 7-bit ASCII JSON envelopes record duration_ms, tool_calls_observed, hermes_session_id, changed_files, and structured review verdict; unittest discovery reports raw "Ran 188 tests" with "OK" (exit_code == 0).
```

#### Verification Commands

- `python -B -X utf8 -m unittest tests.harness.test_hermes_telemetry_tuning -v`
- `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`
- `python -B -X utf8 scripts/harness/validate_harness.py --strict`
- `python -B -X utf8 scripts/harness/hermes_worker.py review --preset coral --uncommitted`
- `git diff --check`
