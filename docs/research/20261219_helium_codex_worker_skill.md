# Deep Research Intelligence Bundle: Helium-Controlled Codex GPT Worker Skill (`codex-worker` & `scripts/codex_worker.py`)

- **Date**: 2026-12-19
- **Session Context**: UltimateMake Phase 2 Multi-Model Native Swarm Research (`#5` `cve-scout` [`claude-opus-5-5-high`], `#6` `oss-scout` [`claude-sonnet-5-5-high`], `#7` `bench-scout` [`gemini-helium-xhigh`], `#8` `rfc-scout` [`gemini-4-neon-xhigh`])
- **Host Verification Target**: Windows 11 (`MINGW64_NT-10.0-26300`), Python `3.14.6`, Antigravity CLI `1.6.1`, OpenAI Codex CLI `codex-cli 0.179.0-alpha.5.1` (`OpenAI.Codex` MSIX/Appx package)

---

## 1. Official Protocol & CLI Specification Findings (`rfc-scout` `#8` & `oss-scout` `#6`)

### 1.1 OpenAI Codex CLI Non-Interactive Protocol (`codex-cli 0.179.0-alpha.5.1` / `rust-v0.179.0`)
Verified against official `openai/codex` Rust source (`codex-rs/exec/src/{cli.rs,lib.rs,exec_events.rs,launch_flags.rs}` and `codex-rs/utils/cli/src/shared_options.rs`) and live execution on the local Windows binary:

1. **Subcommands & Flag Placement Topology**:
   - Fresh execution: `codex exec [ROOT_OPTIONS] [GLOBAL_OPTIONS] -`
   - Multi-turn session continuation: `codex exec [ROOT_OPTIONS] [GLOBAL_OPTIONS] resume <THREAD_UUID> -`
   - Code review execution: `codex exec [GLOBAL_OPTIONS] review [--uncommitted | --base <BRANCH> | --commit <SHA>] [PROMPT]`
   - **Root-Only Flags (`-s/--sandbox`, `--approve-for-me`, `-C/--cd`, `--add-dir`, `--no-subagents`)**: In `clap`, these belong to the top-level `exec` struct (`global = false`). Therefore, on `resume`, `-C <dir>` and `-s <mode>` **must precede** the `resume` subcommand token (`codex exec --json -C <dir> -s workspace-write resume <thread_id> -`).
2. **Hard Flag Conflicts Discovered in Source (`shared_options.rs` & `launch_flags.rs` & `lib.rs`)**:
   - **`--approve-for-me` conflicts with `-s / --sandbox`**: `shared_options.rs` defines `conflicts_with_all = ["sandbox_mode", "dangerously_bypass_approvals_and_sandbox"]` on `--approve-for-me`. Passing `-s workspace-write` and `--approve-for-me` together fails immediately with `clap` exit code `2`. Internally, `-s workspace-write` sets `sandbox_mode="workspace-write"` (with non-interactive rejection of out-of-sandbox escalations), whereas `--approve-for-me` expands to `sandbox_mode="workspace-write"` + `approvals_reviewer="auto_review"`. `codex_worker.py` must emit **either** `-s read-only` / `-s workspace-write` **or** `--approve-for-me` (never both).
   - **`--no-subagents` is fresh-turn `exec` only**: `launch_flags.rs:416-420` explicitly rejects `--no-subagents` on `resume`, `fork`, `review`, `--remote`, and `--cloud`. Once a fresh local thread is created with `--no-subagents`, `resume` inherits that thread preference, **except** that `features.multi_agent_v2` can override it unless `--disable multi_agent --disable multi_agent_v2` is also passed.
   - **`codex exec review` flag incompatibilities (`lib.rs:334-384`)**:
     - `--uncommitted`, `--base <BRANCH>`, `--commit <SHA>`, and custom `[PROMPT]`/`-` are mutually exclusive in `review` (`conflicts_with_all` — when `--uncommitted`, `--base`, or `--commit` is passed, custom `[PROMPT]` cannot be passed concurrently in `exec review`; structured custom-prompt reviews with `--output-schema` must use `codex exec -s read-only --ephemeral --output-schema <FILE> -`!).
     - `codex exec review` explicitly rejects `--output-schema`, `--worktree`, `--cyber-access-program`, and `--no-subagents`.
3. **Stdin (`-`) Prompt Ingestion & Pipe-EOF Invariant (`lib.rs:218-228, 2964-3004`)**:
   - Passing `"-"` as `[PROMPT]` engages `StdinPromptBehavior::Forced`, reading raw UTF-8 bytes from `stdin` until `EOF`.
   - Passing a positional `[PROMPT]` while `stdin` is a non-TTY pipe triggers `StdinPromptBehavior::OptionalAppend`, blocking until `stdin` reaches `EOF` and appending `<stdin>...</stdin>`. Therefore:
     - Whenever sending a prompt (`exec`, `resume`, custom-prompt `review`), pass `"-"` and write `prompt.encode("utf-8")` followed by immediate `stdin.close()`.
     - Whenever running target-based `review` (`--uncommitted`, `--base`, `--commit`) or `--version`, pass `stdin=subprocess.DEVNULL`.
   - Verified empirically on Windows 11 with a **36,049-character** mixed Korean/UTF-8 prompt (exceeding both `cmd.exe`'s 8,191-char limit and Win32 `CreateProcessW`'s 32,767-char limit): `rc == 0` in `5.2s` with zero truncation.
4. **`--json` JSONL Event Protocol (`exec_events.rs`) & `-o / --output-last-message`**:
   - `--json` guarantees that `stdout` contains strictly newline-delimited JSON objects (`ThreadEvent`), while diagnostics and warnings go to `stderr`.
   - 8 `ThreadEvent` types: `thread.started` (`thread_id`), `turn.started`, `item.started`, `item.updated`, `item.completed`, `turn.completed` (`usage`: `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens`, `output_tokens`, `reasoning_output_tokens`), `turn.failed` (`error.message`), and `error` (`message`).
   - 13 `item.type` variants include `agent_message` (`text`, `phase`), `command_execution`, `file_change` (`changes: [{path, kind}]`), `collab_tool_call`, `sub_agent_activity`, and `error`.
   - `-o <FILE>` (`BoundOutput`) is opened before agent execution starts and writes the final assistant message text atomically only upon clean `TurnCompleted`.
5. **OpenAI Structured Outputs (`--output-schema <FILE>`)**:
   - Root schema must have `"type": "object"`, `"additionalProperties": false` on every object recursively, and every property listed in `"required"` (nullable union `["string", "null"]` for optional fields; no `allOf`/`not`/`if`/`then`/`else`).

### 1.2 IETF RFC 9457 (Obsoleting RFC 7807) Problem Details for CLI Error Envelopes
Per RFC 9457 §3.1–§3.2 (`https://datatracker.ietf.org/doc/html/rfc9457`), machine-verifiable failure responses from `codex_worker.py` must retain standard integer HTTP-semantic `status` codes (`400` bad arguments/policy violation, `401` authentication missing, `408`/`504` wall-clock or idle timeout, `422` schema/validation failure, `429` quota/rate-limit exhausted, `502` upstream Codex turn failure, `503` Codex binary unavailable) alongside `type` (`urn:terukirdo:codex-worker:problem:<slug>`), `title`, `detail`, `instance` (`urn:terukirdo:codex-worker:run:<uuid>`), and snake_case extension members (`ok: false`, `exit_code`, `retryable`, `thread_id`, `stderr_excerpt`, `duration_ms`).

### 1.3 Antigravity `Gemini Helium` & `TypeName="self"` Wire Tier Architecture
Per `https://antigravity.google/docs/models.md`, `https://antigravity.google/docs/subagents.md`, and live `agy 1.6.1` telemetry (`2026-12-18` Helium launch):
- **Gemini Helium (`gemini-helium-{low,medium,high,xhigh}`)**: 512K context window, default `High`, available across all plans, >40% fewer output tokens than Hydrogen at matched intelligence, up to 2x faster coding turns at `xhigh`, 54% fewer repeat file reads, and official **Orchestrator Executor** support.
- **`invoke_subagent(TypeName="self", Model=...)` Wire Enum**: Restricted to `inherit | pro | flash | flash_lite` (`#2194`). Raw model slugs (`gemini-helium-high`) cannot be passed to `invoke_subagent`; instead:
  - When parent session runs on `Gemini Helium`, `Model="inherit"` executes natively on `Gemini Helium`.
  - When parent session runs on heavy planners (`Gemini Carbon`, `Gemini Neon`, `Claude 5.5`), `Model="flash"` delegates to the lightweight fast tier while preserving `1.00x` built-in `TypeName="self"` execution (`86.8%` Turn-1 KV prefix cache hit) and `send_message` handle reuse (`v1.5.32` timer/state reset).
  - Inside `.agents/hooks/pre_tool_use_policy.py` (`L929-L949`), `CANONICAL_ROLE_MODELS` locks the 9 canonical `[TERUKIRDO_ROLE: ...]` headers to fixed model tiers (`agy-worker` -> `inherit`). An untagged `TypeName="self"` subagent (`Role="Helium Codex Operator"`, without a `[TERUKIRDO_ROLE: ...]` tag) passes `check_subagent_invocation` cleanly on both `Model="flash"` and `Model="inherit"` while retaining workspace write and `run_command` capabilities.

---

## 2. Windows Binary Discovery & Subprocess Engineering (`oss-scout` `#6`)

1. **Windows 11 `WindowsApps` ACL Discovery Trap & Pure-Stdlib `winreg` Solution**:
   - On Windows 11, `C:\Program Files\WindowsApps` denies `FILE_LIST_DIRECTORY` to standard users (`glob.glob` and `os.scandir` return `[]` / `PermissionError`), even though direct execution of `C:\Program Files\WindowsApps\OpenAI.Codex_<ver>_x64__<hash>\app\resources\codex.exe` succeeds without elevation.
   - Furthermore, `OpenAI.CodexPrimaryRuntime.*` sibling Appx packages and 0-byte `%LOCALAPPDATA%\Microsoft\WindowsApps\codex-*.exe` reparse stubs exist and must NOT be mistaken for `codex.exe`.
   - **Deterministic 5-Step Native `.exe` Resolution Chain (0 ms PowerShell-free primary path)**:
     1. `CODEX_BIN` environment variable (verified `os.path.isfile`; `.cmd`/`.bat`/`.ps1` rejected by default against CVE-2024-24576).
     2. `shutil.which("codex.exe")` or POSIX `shutil.which("codex")` (if Windows `which("codex")` returns `%APPDATA%\npm\codex.cmd`, unwrap directly to `%APPDATA%\npm\node_modules\@openai\codex\node_modules\@openai\codex-win32-*\vendor\*\codex\codex.exe` per `codex-cli/bin/codex.js`).
     3. Direct npm native vendor binary probe under `%APPDATA%\npm\node_modules\@openai\codex\...`.
     4. **Pure-stdlib `winreg` Appx Repository lookup**: `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages`, filtering subkeys strictly starting with `OpenAI.Codex_` (with trailing underscore), sorting semantic version tuples descending, reading `PackageRootFolder`, and verifying `<PackageRootFolder>\app\resources\codex.exe`.
     5. Fallback PowerShell `Get-AppxPackage -Name OpenAI.Codex` lookup if `winreg` key is absent; otherwise fail closed with `exit_code = 2` (`[CODEX_WORKER_UNAVAILABLE: codex binary not found]`).
2. **Atomic Out-of-Repo Session Persistence (`%TEMP%/terukirdo_codex_worker_sessions/`)**:
   - Stores `{session, thread_id, model, sandbox, cwd, binary_version, created_utc, updated_utc}` keyed by `sha256(session_name).json` using `NamedTemporaryFile(dir=store_dir, delete=False)` + `flush()` + `os.fsync()` + `os.replace()`, protected by an `O_CREAT | O_EXCL` per-session lockfile to prevent concurrent corruption of the same Codex thread.
   - Refuses `resume` on `cwd` or `sandbox` escalation mismatch, or if session age exceeds warm-cache TTL / rollout size threshold.

---

## 3. Security, CVE Mitigations & Process-Tree Containment (`cve-scout` `#5`)

1. **CVE-2024-24576 / CVE-2024-27980 / CVE-2024-36138 (`BatBadBut` Windows Batch Injection)**:
   - Python `subprocess` (`cpython#114539`) does not escape `cmd.exe` metacharacters when executing `.cmd`/`.bat` targets even with `shell=False`.
   - **Control**: Execute only native PE `.exe` binaries on Windows (`codex.exe`), reject `.cmd`/`.bat`/`.ps1` shims by default, pass `shell=False`, and transmit 100% of untrusted/user prompts over `stdin` (`"-"`), never via `argv`.
2. **CVE-2025-59532 (`openai/codex <= 0.38.0` model-controlled cwd sandbox escape) & CVE-2025-61260 (`openai/codex <= 0.23.0` repo `.env` `CODEX_HOME` MCP RCE)**:
   - **Controls**: Enforce minimum Codex CLI version `>= 0.39.0` (`parse_semver`), bind `-C / --cd` strictly to canonical `repo_root` (never model-chosen arbitrary paths outside workspace), pin `CODEX_HOME` to the user's real external home directory (blocking repo-local `./.codex` hijacking), and hard-deny `--dangerously-bypass-approvals-and-sandbox`, `--yolo`, `--dangerously-bypass-hook-trust`, `-s danger-full-access`, `--add-dir` outside workspace, and `-c sandbox_mode=*` / `-c approval_policy=*`.
3. **CVE-2025-53773 (Self-Policy Tampering), CVE-2024-32002 & CVE-2025-48384 (Git Internal/Hook RCE)**:
   - Even inside `-s workspace-write`, an external GPT worker could modify `.agents/**`, `AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.0.md`, `tests/**` (violating Baseline Test Integrity Guard), or `.git/config` / `.git/hooks/*` (invisible to `git status`!).
   - **Control (Built-In Pre/Post Integrity Snapshot & `allowed_files` Audit in `codex_worker.py`)**:
     - Before and after every `workspace-write` execution, `codex_worker.py` captures: (a) SHA-256 digests of `.git/config`, `.git/hooks/*`, `.gitmodules`, `AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.0.md`, and `.agents/hooks/*` + `.agents/hooks.json`; and (b) working-tree status (`git -c core.fsmonitor=false status --porcelain=v1 -z --untracked-files=all`).
     - If `--allowed-file` scope is supplied (or protected paths mutate), `codex_worker.py` deterministically detects any out-of-scope file touch or protected-surface tampering and returns non-zero policy violation (`exit_code = 4`, RFC 9457 `status = 422` / `403`) in the structured JSON envelope so the Helium operator immediately flags/reverts out-of-scope edits without touching pre-existing user files.
4. **Child Environment Allowlisting & Secret Redaction**:
   - Strip `ANTIGRAVITY_CSRF_TOKEN`, `ANTIGRAVITY_LS_ADDRESS`, `GH_TOKEN`, `GITHUB_TOKEN`, `AWS_SECRET_ACCESS_KEY`, `GOOGLE_API_KEY`, `GEMINI_API_KEY`, and `NPM_TOKEN` from child `env`.
   - Redact `sk-[A-Za-z0-9_-]{20,}`, `Bearer <token>`, JWTs (`eyJ...`), and `ghp_`/`github_pat_` patterns from all `stdout`/`stderr` excerpts before emitting JSON envelopes.
5. **Windows Orphan Process-Tree Termination (`ctypes` Win32 Job Object + `taskkill /F /T`)**:
   - On Windows, `proc.kill()` leaves grandchild sandbox/shell helpers alive holding inherited stdout/stderr pipes (`openai/codex#53537`, `#35393`).
   - Attach spawned `codex.exe` to a Win32 Job Object configured with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` (`0x2000`) via pure-stdlib `ctypes` (`windll.kernel32`), backed by `taskkill /F /T /PID` + POSIX `start_new_session=True` / `os.killpg` on timeout or subagent-spawn violation.

---

## 4. Token Economics, Benchmarks & Deterministic Budgets (`bench-scout` `#7`)

1. **Controller Token Economics (`aistudio.google.com/docs/pricing.md` & `caching.md`)**:
   - `gemini-helium` (`$1.50` input / `$7.50` output / `$0.075` cache read per 1M tokens) is **62.5% cheaper** per token than `gemini-4-carbon` (`$4.00` / `$20.00`) and **50% cheaper** than `gemini-4-neon` (`$3.00` / `$15.00`), while cutting output verbosity by >40%.
   - Avoiding LLM polling loops (`openai/codex#64353`, `#64090` where polling burned 17.8%–77% of 34M–80M token budgets) by blocking synchronously inside `codex_worker.py` and returning a **<= 16 KiB** structured JSON envelope (`last_message` capped at 8 KiB, `stderr_excerpt` capped at 1 KiB) reduces 4-round controller cost by **>90%** (~`$0.05` vs ~`$1.55`) and keeps `Terukirdo`'s main context window 100% free of raw JSONL/diff noise.
2. **3-Layer Recursive Subagent Kill-Switch (`openai/codex#58069`, `#68897`)**:
   - Layer 1: Pass `--no-subagents` on fresh `exec` + `--disable multi_agent --disable multi_agent_v2`.
   - Layer 2: Prepend single-worker non-delegation guard instruction in the bridge system framing when `--no-subagents` policy is active.
   - Layer 3: Real-time JSONL stream monitor terminates the Job Object (`exit_code = 4`, `problem = subagent-policy-violation`) if any `collab_tool_call` or `sub_agent_activity` item appears.
3. **Deterministic Timeout, Watchdog & Ring-Buffer Matrix**:
   - `--preflight`: 25s wall-clock (30s max), 20s idle watchdog (`codex --version` instant binary/semver check; optional `--live-probe` opt-in `--ephemeral -s read-only` round-trip).
   - `review`: 180s default (300s max), 90s idle watchdog (`-s read-only --ephemeral`).
   - `exec` (fresh): 300s default (600s max), 150s idle watchdog.
   - `resume` (warm rework, max 3 rounds, session idle `< 25m`, rollout `< 32 MiB` against `#41806` 42 GB bloat): 240s default (600s max), 150s idle watchdog.
   - Concurrent reader threads with bounded `collections.deque` ring buffers (`256 KiB` per line, `512 KiB` stdout tail, `256 KiB` stderr tail -> `< 1 MiB` peak Python RAM).

---

## 5. Verified External Primary Sources (`https://`)

1. https://github.com/openai/codex/blob/rust-v0.179.0-alpha.5.1/codex-rs/exec/src/cli.rs
2. https://github.com/openai/codex/blob/rust-v0.179.0-alpha.5.1/codex-rs/exec/src/lib.rs
3. https://github.com/openai/codex/blob/rust-v0.179.0-alpha.5.1/codex-rs/exec/src/exec_events.rs
4. https://github.com/openai/codex/blob/rust-v0.179.0-alpha.5.1/codex-rs/exec/src/launch_flags.rs
5. https://github.com/openai/codex/blob/rust-v0.179.0-alpha.5.1/codex-rs/utils/cli/src/shared_options.rs
6. https://developers.openai.com/codex/noninteractive
7. https://developers.openai.com/api/docs/guides/structured-outputs
8. https://developers.openai.com/api/docs/guides/prompt-caching.md
9. https://datatracker.ietf.org/doc/html/rfc9457
10. https://antigravity.google/docs/models.md
11. https://antigravity.google/docs/subagents.md
12. https://aistudio.google.com/docs/pricing.md
13. https://aistudio.google.com/docs/caching.md
14. https://nvd.nist.gov/vuln/detail/CVE-2024-24576
15. https://github.com/openai/codex/security/advisories/GHSA-w5fx-fh39-j5rw
16. https://nvd.nist.gov/vuln/detail/CVE-2025-61260
17. https://msrc.microsoft.com/update-guide/vulnerability/CVE-2025-53773
18. https://github.com/git/git/security/advisories/GHSA-8h77-4q3w-gfgv
19. https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects
20. https://learn.microsoft.com/en-us/powershell/module/appx/get-appxpackage
