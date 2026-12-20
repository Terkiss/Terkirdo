# SPEC-20261219-HELIUM-CODEX-WORKER-SKILL: Helium-Controlled Heterologous OpenAI Codex GPT Worker Bridge (`scripts/harness/codex_worker.py` & `terukirdo-roles/sub-skills/codex-worker.md`)

- **SPEC ID**: `SPEC-20261219-HELIUM-CODEX-WORKER-SKILL`
- **Status**: `LOCKED (Master Confirmed Phase 1: 1-A, 2-A, 3-A, 4-A, 5-A, Mode 2 — Pending Phase 5 Implementation Approval)`
- **Baseline**: `Terukirdo Protocol v6.0 + Antigravity CLI v1.5.32 Baseline (Live Host CLI v1.6.1 / OpenAI codex-cli 0.179.0-alpha.5.1)`
- **Date**: `2026-12-19`
- **Target Branch**: `20261215a`
- **Research Bundle**: `docs/research/20261219_helium_codex_worker_skill.md`
- **Risk Classification**: `Tier 3` (Introduces external subprocess execution bridge `scripts/harness/codex_worker.py`, updates `.agents/hooks/pre_tool_use_policy.py` Layer-2 command boundary, `.agents/rules/safety.md`, `scripts/harness/validate_harness.py`, and `AGENTS.md`)

---

## 1. Problem Definition

Master requested a dedicated heterologous GPT worker orchestration capability before executing the formal `CLI v1.6.1` harness upgrade: **Terukirdo must command an external OpenAI GPT coding/review worker (`codex exec`) as an obedient limb by spawning a lightweight built-in `TypeName="self"` Gemini Helium controller subagent (`Helium Codex Operator`) that drives `codex exec` non-interactively.**

Empirical host probing and multi-model Phase 2/Phase 3 investigations identified six concrete engineering and security problems that must be solved deterministically:

1. **Gap 1 (Windows 11 MSIX/Appx Binary Discovery & `BatBadBut` `CVE-2024-24576` Injection)**:
   - On the target Windows 11 workstation, `codex` (`codex-cli 0.179.0-alpha.5.1`) is installed inside `C:\Program Files\WindowsApps\OpenAI.Codex_*\app\resources\codex.exe` and is absent from `PATH`. Standard directory enumeration (`glob.glob`, `os.scandir`) on `C:\Program Files\WindowsApps` fails with `Access Denied`, while 0-byte `%LOCALAPPDATA%\Microsoft\WindowsApps\codex-*.exe` stubs and sibling `OpenAI.CodexPrimaryRuntime.*` packages exist. Furthermore, Windows `.cmd`/`.bat` npm shims expose Python `subprocess` (`cpython#114539`) to `cmd.exe` metacharacter injection (`CVE-2024-24576`) and `8,191`-character truncation.
2. **Gap 2 (`codex-rs` Non-Interactive CLI Flag Conflicts & Stdin Pipe Deadlocks)**:
   - Source audit of `openai/codex` (`rust-v0.179.0-alpha.5.1` `cli.rs`, `shared_options.rs`, `launch_flags.rs`, `lib.rs`) proved three hard `clap` conflicts: (a) `--approve-for-me` conflicts with `-s / --sandbox` and enables `auto_review` out-of-sandbox escalations; (b) root flags `-C <cwd>` and `-s <mode>` must precede `resume <thread_id>`, whereas `--no-subagents` is valid only on fresh `exec` (rejected on `resume` and `review`); and (c) `codex exec review` rejects `--output-schema` and treats `--uncommitted`/`--base`/`--commit` as mutually exclusive with custom `[PROMPT]`. Passing non-TTY pipes without explicit `"-"` or `DEVNULL` causes `StdinPromptBehavior::OptionalAppend` pipe hangs.
3. **Gap 3 (2-Tier `TypeName="self"` Helium Controller Dispatch & Context-Window Economics)**:
   - Antigravity's `invoke_subagent` wire schema (`#2194`) accepts only `Model in {"inherit", "pro", "flash", "flash_lite"}`, while `.agents/hooks/pre_tool_use_policy.py` (`L929-949`) locks the 9 canonical `[TERUKIRDO_ROLE: ...]` tags to fixed tiers (`agy-worker -> inherit`). Direct heavy-orchestrator (`Carbon`/`Opus`) polling of raw `codex exec --json` streams pollutes the parent 512K context window and inflates controller token costs by `>10x` (`$4.00/$20.00` vs Helium `$1.50/$7.50` per 1M tokens).
4. **Gap 4 (Layer-2 `PreToolUse` Bypass, Sandbox/Policy Tampering & Git-Internal Hook RCE)**:
   - `.agents/hooks/pre_tool_use_policy.py` currently has zero guard preventing agents from invoking raw `codex exec --yolo` or `codex -s danger-full-access` directly via `run_command`. Even inside `-s workspace-write`, an external GPT process could modify `.git/config` / `.git/hooks/*` (`CVE-2024-32002`, `CVE-2025-48384` — invisible to `git status`), commit or stash changes (`HEAD`/ref drift), alter pre-existing dirty baseline tests (`tests/**`), plant NTFS junctions/hardlinks, spawn recursive subagents (`openai/codex#68897`), tamper with session records stored in child-writable `%TEMP%`, or leak `ANTIGRAVITY_CSRF_TOKEN` / `OPENAI_API_KEY`.
5. **Gap 5 (Windows Orphan Process-Tree Hangs on Timeout — `openai/codex#53537`, `#35393`)**:
   - Standard `subprocess.run(timeout=...)` / `proc.kill()` terminates only the root `codex.exe` PID, leaving grandchild sandbox/shell helpers alive holding inherited `stdout`/`stderr` pipe handles and hanging Python reader threads indefinitely.
6. **Gap 6 (Zero-Baseline-Diff Pre-Commit Gate Compatibility)**:
   - Ten existing baseline test files hardcode `20` top-level skill folders under `.agents/skills/`, and four baseline suites (`test_cli_v1523`, `v1529`, `v1530`, `v1532`) execute `git diff --name-only HEAD` asserting zero modifications across `scripts/harness/sync_harness.py`, `.agents/hooks.json`, and all `22` `UNTOUCHED_22_BASELINE_TEST_FILES`. The new capability must auto-propagate through `sync_harness.py` while keeping all `23` existing test files, `sync_harness.py`, and `.agents/hooks.json` at `0-diff` (aside from the pre-existing server-side `agy models` `gemini-pro-orchestrator-argon` RPC drift scheduled for the subsequent `CLI v1.6.1` upgrade).

---

## 2. Research & Global Benchmark

Full primary-source evidence (`20` verified `https://` citations, live `codex-cli 0.179.0-alpha.5.1` probes, CVE advisories, and token cost calculations) is archived in `docs/research/20261219_helium_codex_worker_skill.md`.

1. **Protocol & Source Verification (`openai/codex` `rust-v0.179.0-alpha.5.1` & IETF RFC 9457)**:
   - Verified `exec_events.rs` 8 `ThreadEvent` variants (`thread.started`, `turn.started`, `item.started|updated|completed`, `turn.completed`, `turn.failed`, `error`) and 13 `item.type` variants (`agent_message`, `command_execution`, `file_change`, `collab_tool_call`, `sub_agent_activity`, etc.), `-o <FILE>` atomic final-message capture, OpenAI Structured Outputs strict JSON Schema constraints (`type: "object"`, recursive `additionalProperties: false`, complete `required` lists), and IETF RFC 9457 Problem Details (`type`, `title`, `status`, `detail`, `instance` + typed snake_case extensions).
2. **Windows Runtime & Security Advisories (`CVE-2024-24576`, `CVE-2025-59532`, `CVE-2025-61260`, `CVE-2025-53773`, `CVE-2024-32002`)**:
   - Confirmed pure-stdlib `winreg` resolution of `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages\OpenAI.Codex_*` (`PackageRootFolder\app\resources\codex.exe`) in `< 1 ms` without spawning PowerShell, `36,049`-character Korean/UTF-8 stdin (`"-"`) round-trip with `0` truncation, and Win32 Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000`) tree termination via stdlib `ctypes`.
3. **Token & Latency Economics (`aistudio.google.com/docs/pricing.md` & `caching.md`)**:
   - Routing multi-round `codex_worker.py` orchestration through a warm `TypeName="self"` Helium controller (`Model="inherit"` on `gemini-helium-*` sessions; `Model="flash"` on `Carbon`/`Neon`/`Claude` sessions; reused via `send_message`) with synchronous Python blocking and a `<= 16,384`-byte stdout JSON envelope cuts 4-round controller token spend by `>90%` (`~$0.05` vs `~$1.55`) and eliminates main-context diff pollution.

---

## 3. Architecture & Conference Decisions

### 3.1 Master's Confirmed Phase 1 Decisions (`확정 결정:`)

- **확정 결정 1-A (2-Tier `TypeName="self"` Helium Codex Operator + Python Bridge, Strict `/codex` | `/codex-worker` Slash-Command-Only Trigger [`1-1`, `2-A`])**: Exclusively when Master enters an explicit **`/codex`** (primary CLI slash command) or **`/codex-worker`** (alias) slash command, `Terukirdo` dispatches an untagged `invoke_subagent(TypeName="self", Model="inherit"|"flash", Role="Helium Codex Operator", Prompt="/codex ...\n...")` controller (`Model="inherit"` when parent runs on `Gemini Helium`; `Model="flash"` when parent runs on `Carbon`/`Neon`/`Orchestrator`/`Claude`) and reuses its `conversationId` via `send_message` across up to 3 rework rounds. Conversational natural-language activation without `/codex` or `/codex-worker` is physically denied by `.agents/hooks/pre_tool_use_policy.py` (modeled 1:1 on `/agent-legion`). The operator drives `codex_worker.py` across Implementation (`workspace-write`), Heterologous Adversarial Review (`review` / structured `read-only` schema review), and Read-Only Diagnosis (`read-only`), while final review verdicts remain strictly reserved to `first-reviewer`, `tech-expert`, `universal-final-controller`, and `final-approach-control`.
- **확정 결정 2-A (Full Harness Integration & Zero-Baseline-Diff `sync_harness.py` Propagation)**: Integrate the bridge, skill documentation, schemas, hook guard, static validator, `AGENTS.md` / `docs/harness/` references, `skills_meta.json`, and unit tests while preserving baseline test integrity (`0-diff` on all `23` existing test files, `scripts/harness/sync_harness.py`, and `.agents/hooks.json`).
- **확정 결정 3-A (RFC 9457 / RFC 7807 Problem Details + Preflight & Process-Tree Reclamation)**: Support `preflight` probing, deterministic exit codes `0..4`, RFC 9457 JSON error envelopes, and Win32 Job Object + `taskkill /F /T` / POSIX `os.killpg` process-tree cleanup.
- **확정 결정 4-A (Out-of-Repo Atomic Session Mapping + `codex exec resume` Rework)**: Persist repo-scoped thread mappings outside the repository and outside child `TEMP` (`%LOCALAPPDATA%\terukirdo\codex_worker\sessions` on Windows; `$XDG_STATE_HOME/terukirdo/codex_worker/sessions` or `~/.local/state/terukirdo/codex_worker/sessions` on POSIX; overridable via `--store-dir`) with `O_CREAT | O_EXCL` session locking.
- **확정 결정 5-A (Least-Privilege Sandbox Enforcement & Pre/Post Integrity Audit)**: Hard-deny `--yolo`, `--dangerously-bypass-approvals-and-sandbox`, `--dangerously-bypass-hook-trust`, `--approve-for-me`, and `-s danger-full-access`; scrub child environment variables and redact secrets; and run mandatory pre/post SHA-256 + VCS + `--allowed-file` boundary audits.

### 3.2 Phase 3 Multi-Model Swarm Roundtable Consensus ADR (`#14`–`#24`, `0` Active Workers Verified Before Phase 4)

1. **ADR-01: Zero-Baseline-Diff Progressive Sub-Skill & `KERNEL_MIRROR_DIRS` Bridge Topology (`#18` Approach B, unanimous `#20/#21/#22/#24`)**:
   - Place the 100% Python stdlib CLI bridge at **`scripts/harness/codex_worker.py`** (inside `KERNEL_MIRROR_DIRS["scripts/harness"]`, automatically mirrored 1:1 by `sync_harness.py` and AST-audited for stdlib purity with `0` edits to `sync_harness.py`).
   - Place the progressive-disclosure operator manual at **`.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`** and link it from **`.agents/skills/terukirdo-roles/SKILL.md`** (updating its YAML `description` and rebuilding `skills_meta.json` so `20` top-level skills remain intact and `skill_indexer.py --search "codex"` resolves `terukirdo-roles` at rank 1).
   - Place strict JSON Schemas at **`.agents/schemas/codex_worker_envelope.schema.json`** and **`.agents/schemas/codex_review_verdict.schema.json`** (automatically SHA-256 delta-synced via `MANIFEST_MANAGED_DIRS[".agents/schemas"]`).
   - Register native Antigravity CLI **`/codex`** slash autocomplete via **`.agents/skills.json`** (`{"entries": [{"path": "docs/harness/slash-skills"}]}`) pointing to **`docs/harness/slash-skills/codex/SKILL.md`** (`name: codex`, mirrored 1:1 via `KERNEL_MIRROR_DIRS["docs/harness"]` while keeping `.agents/skills/` at exact `20` top-level directories).
2. **ADR-02: Layer-2 `PreToolUse` Strict `/codex` Slash-Only Gate, Direct-Codex Block & Read-Only Role Isolation (`#16` F1/F2, `#20/#21/#22/#24`, Master `1-1` + `2-A`)**:
   - In `.agents/hooks/pre_tool_use_policy.py` (using `respond_pre_tool_decision` exclusively, `0` direct `respond_json` calls):
     - **`DENY` Conversational (Non-Slash) Activation (`CODEX_SLASH_TRIGGER_PATTERN` `/codex` | `/codex-worker`)**:
       1. On `invoke_subagent`, any untagged `Helium Codex Operator` dispatch (`Role` containing `"codex"` or untagged `Prompt` referencing `codex_worker.py` / `sub-skills/codex-worker.md` / `slash-skills/codex/SKILL.md`) requires `CODEX_SLASH_TRIGGER_PATTERN` in `Prompt` AND in verified user input (`lastUserInput` / `transcript.jsonl` latest `USER_INPUT`, falling back read-only to `rootConversationId` only when child local `lastUserInput` and `user_inputs` are both absent); prompt-only self-authorization and URL/path substrings (`openai.com/codex/...`) are denied.
       2. On `run_command`, invoking `codex_worker.py` with `exec`, `resume`, `review`, or `preflight --live-probe` requires verified `/codex` or `/codex-worker` user input (local or `rootConversationId` fallback); only `--help`/`-h` and zero-token local `preflight` (without `--live-probe`) are permitted without a slash trigger.
     - **`DENY` Direct Raw Codex CLI**: Block any shell command segment whose normalized verb is `codex` (covering `codex`, `codex.exe`, `codex.cmd`, `codex.bat`, `codex.com`, `codex.ps1`, POSIX-escaped `c\odex`, `npx/pnpm dlx/bunx @openai/codex`, and `node *codex.js`) unless every argument is strictly in `{"--version", "-V", "-v", "--help", "-h"}`, instructing the caller to use `python -X utf8 scripts/harness/codex_worker.py`.
     - **`DENY` Forbidden Flags on `codex_worker.py`**: Reject `--yolo`, `--dangerously-bypass-approvals-and-sandbox`, `--dangerously-bypass-hook-trust`, `--approve-for-me`, and `danger-full-access` at Layer 2 as well as inside `codex_worker.py`.
     - **`READ_ONLY_ROLES` Isolation**: When `active_role in READ_ONLY_ROLES` invokes `codex_worker.py`, allow only `preflight`, `review`, or `exec`/`resume` when `--sandbox read-only` (or `-s read-only`) is explicitly active and `workspace-write` is absent; otherwise return `"deny"`.
   - Operator prompt transport uses `<artifactDirectoryPath>/scratch/codex_prompt_<round>.md` via `--prompt-file` (one standalone `run_command`, avoiding PowerShell pipe mojibake and `#1886` safety-monitor escalation) and never includes `[TERUKIRDO_ROLE: ...]` or `personas/<role>.md` strings.
3. **ADR-03: Stdin-Barrier Win32 Job Object, Isolated Session Store & Fail-Closed Post-Audit Ordering (`#14`, `#16` F3–F6, `#21`, `#22`, `#24`)**:
   - **Win32 Process-Tree Containment**: Spawn `codex.exe` with `shell=False`, `stdin=PIPE`, `stdout=PIPE`, `stderr=PIPE`, `creationflags=CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`; immediately create a non-inheritable Win32 Job Object (`ctypes.windll.kernel32` with `c_void_p` 64-bit-safe `HANDLE` signatures and `ctypes.sizeof(JOBOBJECT_EXTENDED_LIMIT_INFORMATION) in (112, 144)` assertion), set `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE (0x2000) | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION (0x400)` (no breakaway), and call `AssignProcessToJobObject` **before** writing prompt bytes or closing `proc.stdin` (closing the spawn race cleanly because `codex exec ... -` blocks on stdin `EOF` prior to turn start). If Job Object attachment fails on Windows, call `proc.kill()` immediately and fail closed with `exit_code = 2` (`status = 503`). Backstop termination with `TerminateJobObject` + `taskkill /F /T /PID`.
   - **Unconditional Post-Run Integrity Audit Order**: Execute post-audit even after timeout or stream kill-switch (`exit 4` integrity breach overrides `exit 3` timeout):
     1. Re-hash `.git/config`, `.git/hooks/**`, `.git/info/**`, `.gitmodules`, `AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.0.md`, `MEMORY.md`, `.agents/**` (excluding `.agents/state/**`), `scripts/harness/**` (including `scripts/harness/codex_worker.py`), and `tests/**` (unless a specific test file is explicitly authorized via `--allowed-file`). If `.git/**` mutated, halt further `git` subprocess calls immediately and emit `exit 4` (`status = 403`, `protected-path-violation`).
     2. Verify VCS state (`HEAD` commit/symbolic-ref, `for-each-ref` digest, `stash list` digest) using `git --no-optional-locks -c core.fsmonitor=false -c core.hooksPath=<empty_dir>` with `GIT_CONFIG_NOSYSTEM=1`; any commit/ref/stash mutation emits `exit 4` (`status = 403`, `vcs-state-tampered`).
     3. Inspect `git status --porcelain=v1 -z --untracked-files=all --ignored=matching` and pre-dirty file SHA-256 digests, verify every created/modified file via `os.lstat` (rejecting Windows reparse points/junctions `FILE_ATTRIBUTE_REPARSE_POINT = 0x400`, POSIX symlinks, paths resolving outside `repo_root`, and regular-file hardlinks `st_nlink > 1`), and verify every touched path belongs to `--allowed-file` (`workspace-write` requires `>= 1` `--allowed-file`; `read-only`/`review` requires `0` touched files).
     4. Never run `git reset --hard` or `git clean -f`; report `violations[]` non-destructively in the JSON envelope.
4. **ADR-04: SSOT Byte Ceilings (`#15`, `#17`, `#21`, `#22`, `#24`)**:
   - `AGENTS.md` (currently `18,921` B; ceiling `<= 19,200` B) receives a single `<= 220` B bullet appended **after** `APPROVED FOR COMMIT ONLY` (keeping `## Final Control` and `APPROVED FOR COMMIT ONLY` offsets untouched `< 14,000` B and preserving the verbatim `v1.5.29` Digest heading).
   - `.agents/rules/safety.md` (currently `21,011` B; ceiling `<= 21,500` B) receives a concise `<= 420` B guardrail bullet preserving all `v1.5.23`..`v1.5.32` required tokens.

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (`17` Disjoint Files Across `3` Execution Cards + `2` Phase 4 Planning Artifacts)

- **Card 1 (`CARD-CODEX-01` — Tier 3 Core Bridge, Schemas, Hook Guard & Validator, `6` Files)**:
  - `scripts/harness/codex_worker.py` (new 100% Python stdlib CLI bridge)
  - `.agents/schemas/codex_worker_envelope.schema.json` (new envelope schema)
  - `.agents/schemas/codex_review_verdict.schema.json` (new OpenAI Structured Outputs strict 4-element review schema)
  - `.agents/hooks/pre_tool_use_policy.py` (`0` direct `respond_json` calls; raw `codex` CLI block + `READ_ONLY_ROLES` `codex_worker.py` read-only enforcement)
  - `.agents/rules/safety.md` (`<= 21,500` UTF-8 bytes, no BOM)
  - `scripts/harness/validate_harness.py` (`strict=True` existence check for `scripts/harness/codex_worker.py` and `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`)
- **Card 2 (`CARD-CODEX-02` — Tier 2 Sub-Skill Manual, SSOT Digest & Skill Index, `6` Files)**:
  - `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md` (new Helium Codex Operator workflow manual)
  - `.agents/skills/terukirdo-roles/SKILL.md` (frontmatter `description` + Helium Codex Operator section link)
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json` (`20` indexed skills rebuilt via `skill_indexer.py --build`)
  - `AGENTS.md` (`<= 19,200` UTF-8 bytes, no BOM, zero `<!--`, anchors `< 14,000` B, verbatim `v1.5.29` Digest heading)
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
- **Card 3 (`CARD-CODEX-03` — Tier 2 Unit/Integration Test Suite, `README.md` Badge & Operational Ledgers, `5` Files)**:
  - `tests/harness/test_helium_codex_worker.py` (new `10`-test deterministic regression suite -> `138 + 10 = 148` total tests)
  - `README.md` (`Harness_Tests-148_Passed` + Helium Codex Operator documentation)
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
- **Phase 4 Planning Artifacts**:
  - `docs/research/20261219_helium_codex_worker_skill.md`
  - `docs/specs/20261219_helium_codex_worker_skill.spec.md`

### 4.2 Out-of-Scope & Strictly Protected `0-diff` Files

- Interactive `codex` TUI control, `--cloud` / `--remote` Codex execution, third-party PyPI dependencies, and the full `CLI v1.6.1` 23-slug harness migration (deferred to the next milestone immediately following this feature per Master's explicit instruction).
- All `23` existing test files in `tests/harness/` (`UNTOUCHED_22_BASELINE_TEST_FILES` plus `test_cli_v1532_sdk_alignment.py`), `scripts/harness/sync_harness.py`, `.agents/hooks.json`, and all `9` `.agents/skills/terukirdo-roles/personas/*.md` files -> strictly **`0-diff`** vs `HEAD` (unstaged `.terkirdo_pre_cache.md` left untouched and unstaged).

---

## 5. Data & Deterministic State Machine

### 5.1 Deterministic Execution State Machine (`scripts/harness/codex_worker.py`)

| Current State | Trigger / Guard Condition | Action Performed | Next State | Exit Code / HTTP-Semantic `status` |
| --- | --- | --- | --- | --- |
| `INIT` | CLI entry (`preflight`, `exec`, `resume`, `review`) | Parse `argparse` subcommand; canonicalize `--cwd`; reject forbidden flags (`--yolo`, `--dangerously-bypass-*`, `--approve-for-me`, `danger-full-access`, `-c sandbox_mode=*`, `-c approval_policy=*`); enforce `workspace-write` requires `>= 1` repo-relative `--allowed-file`; reject `review` with `--output-schema`; validate `--output-schema` JSON (`type=="object"`, recursive `additionalProperties==false`, full `required`); load prompt bytes | `PREFLIGHT_PROBE` or `TERMINATED_BAD_ARGS` or `TERMINATED_POLICY` | `0` (continue) / `1` (`400` bad CLI args) / `4` (`403` forbidden flag or `422` invalid schema) |
| `PREFLIGHT_PROBE` | Validated CLI config | Resolve native `codex.exe` (`CODEX_BIN` -> `which`+npm vendor `.exe` unwrap -> `winreg` `OpenAI.Codex_*` semver-desc -> PowerShell `Get-AppxPackage`); verify `.exe` PE `MZ` header on Windows & path outside `repo_root`; execute `[exe, "--version"]` (`DEVNULL`, scrubbed env, `25s` wall / `20s` idle); verify `semver >= (0, 39, 0)` | `COMPLETED_OK` (if `preflight` without `--live-probe`) or `SESSION_LOCK` or `TERMINATED_UNAVAILABLE` or `TERMINATED_TIMEOUT` | `0` (`200`) / `2` (`503` missing, `.cmd` shim, or `<0.39.0`) / `3` (`504`/`408` probe timeout) |
| `SESSION_LOCK` | Non-preflight (or `--live-probe`) after binary probe | Acquire repo-level `O_CREAT\|O_EXCL` writer lock on `workspace-write`; if `--session <slug>` or `resume`, acquire per-session `.lock` in `%LOCALAPPDATA%\terukirdo\codex_worker\sessions` (or `--store-dir`); on `resume`, verify `cwd` match, no sandbox escalation, `round_count < 3`, idle age `< 1500s`, rollout `<= 32 MiB` | `SNAPSHOT_PRE` or `TERMINATED_POLICY` | `0` (continue) / `4` (`409` locked, stale, mismatch, round/rollout limit) |
| `SNAPSHOT_PRE` | Locks acquired | Hash all `PROTECTED_PATHS` (`.git/config`, `.git/hooks/**`, `.gitmodules`, `AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.0.md`, `MEMORY.md`, `.agents/**` excl. `state`, `scripts/harness/**`, `tests/**` excl. `--allowed-file`), capture VCS state (`HEAD`, refs, stash), `git status -z`, and pre-dirty file SHA-256s | `SPAWN_AND_CONTAIN` | `0` (continue) |
| `SPAWN_AND_CONTAIN` | Pre-snapshot recorded | Build collision-free `argv` (root flags `-C`, `-s`, `--json`, `-o <tmp>`, `--disable multi_agent --disable multi_agent_v2` before `resume`; `--no-subagents` on fresh `exec` only; `-c sandbox_workspace_write.network_access=false` when supported); scrub child `env` + pin external `CODEX_HOME` + isolated per-run `TEMP`; spawn `Popen` -> attach Win32 Job Object (`0x2000\|0x400`) BEFORE writing UTF-8 prompt bytes and closing `stdin` | `STREAM_MONITOR` or `TERMINATED_UNAVAILABLE` | `0` (continue) / `2` (`503` spawn or Job Object attach failure) |
| `STREAM_MONITOR` | Child running inside Job Object / process group | Drain `stdout` (`512 KiB` ring) & `stderr` (`256 KiB` ring, `256 KiB` line cap); parse JSONL (`thread.started`, `turn.completed`, `turn.failed`, `error`); abort immediately via `TerminateJobObject`/`killpg` if `collab_tool_call` or `sub_agent_activity` appears or wall/idle clock expires | `SNAPSHOT_POST_AUDIT` (always executes via `finally`-ordered transition) | Records `run_outcome` (`ok`, `timeout`, `kill_switch`, `turn_failed`, `auth_or_quota`) |
| `SNAPSHOT_POST_AUDIT` | Child reaped (normal, error, kill-switch, or timeout) | Step 1: hash `.git/**` & `PROTECTED_PATHS` (halt `git` calls if `.git/**` changed); Step 2: check VCS `HEAD`/refs/stash; Step 3: inspect `git status -z --ignored=matching`, pre-dirty SHA-256s, `os.lstat` reparse (`0x400`)/symlink/hardlink (`st_nlink > 1`), and `--allowed-file` membership; release locks & temp files | `COMPLETED_OK` or `TERMINATED_POLICY` or `TERMINATED_TIMEOUT` or `TERMINATED_UNAVAILABLE` | Integrity breach -> `4` (`403`/`422`, overrides `3`); timeout -> `3` (`504`/`408`); `401`/`429` -> `2`; turn/schema error -> `4` (`502`/`422`); clean pass -> `0` (`200`) |

### 5.2 Canonical JSON Stdout Envelope (`<= 16,384` UTF-8 Bytes, 7-Bit ASCII-Safe, Secrets Redacted)

- **Success (`ok: true`, `exit_code: 0`, `status: 200`)**:
  `{"ok": true, "schema_version": 1, "run_id": "<uuid>", "mode": "preflight|exec|resume|review", "status": 200, "exit_code": 0, "session": "<slug|null>", "thread_id": "<uuid|null>", "ephemeral": true, "round": 1, "binary_path": "<path>", "binary_version": "0.179.0-alpha.5.1", "sandbox": "read-only|workspace-write", "cwd": "<repo_root>", "duration_ms": 1234, "usage": {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_output_tokens": 0}, "changed_files": [], "last_message": "<redacted <=8192B>", "last_message_truncated": false, "structured_output": null, "stderr_excerpt": "<redacted <=1024B>"}`
- **Failure (`ok: false`, RFC 9457 Problem Details, `exit_code in {1, 2, 3, 4}`)**:
  `{"type": "urn:terukirdo:codex-worker:problem:<slug>", "title": "<summary>", "status": 403, "detail": "<redacted explanation>", "instance": "urn:terukirdo:codex-worker:run:<uuid>", "ok": false, "schema_version": 1, "exit_code": 4, "retryable": false, "mode": "exec", "session": "<slug|null>", "thread_id": "<uuid|null>", "duration_ms": 1234, "changed_files": [], "violations": [{"path": "<rel>", "kind": "out_of_scope|protected_tamper|vcs_state|reparse_escape|hardlink_escape"}], "stderr_excerpt": "<redacted <=1024B>"}`

---

## 6. Machine-Verifiable Acceptance Criteria

- **AC-01 (Windows `winreg` Appx Discovery, `.cmd` Shim Rejection & Semver Floor)**:
  - **Given** a Windows or POSIX host where `CODEX_BIN` points either to a valid native `codex.exe` (`>= 0.39.0`), a `.cmd`/`.bat` batch shim, a `< 0.39.0` binary, or is unset while `OpenAI.Codex_*` exists in `winreg`
  - **When** `python -X utf8 scripts/harness/codex_worker.py preflight` is executed
  - **Then** valid native `codex.exe` (`>= 0.39.0`) exits with code `0` and `"ok": true` JSON containing `binary_version`, whereas `.cmd`/`.bat` shims, missing binaries, and `< 0.39.0` versions fail closed with exit code `2`, RFC 9457 `"status": 503`, and `[CODEX_WORKER_UNAVAILABLE]` diagnostics.

- **AC-02 (`codex-rs` Flag Conflict Immunity & `> 32 KiB` UTF-8 Stdin Transport)**:
  - **Given** a `36,000`-character mixed Korean/UTF-8 prompt file and invocation across `exec`, `resume`, and `review`
  - **When** `build_codex_cmd` constructs `codex.exe` arguments and `codex_worker.py` executes against a deterministic mock or live Codex binary
  - **Then** `argv` never contains prompt text, never combines `-s` with `--approve-for-me`, places `-C <cwd>` and `-s <mode>` strictly before `resume <thread_id> -`, emits `--no-subagents` strictly on fresh `exec` (omitting it on `resume` and `review`), rejects `review --output-schema` with exit code `1` (`status = 400`), and delivers all `36,000` UTF-8 characters via `stdin` without truncation or pipe deadlock.

- **AC-03 (Strict `/codex` | `/codex-worker` Slash-Command-Only Gate, Hard-Denied Dangerous Flags & Layer-2 `PreToolUse` Direct-Codex Block)**:
  - **Given** `.agents/hooks/pre_tool_use_policy.py`, `.agents/skills.json`, `docs/harness/slash-skills/codex/SKILL.md`, and `scripts/harness/codex_worker.py`
  - **When** any agent (a) invokes `Helium Codex Operator` or `codex_worker.py exec|resume|review|preflight --live-probe` without a verified `/codex` or `/codex-worker` user slash command (including prompt-only self-authorization or URL substrings like `openai.com/codex`), (b) submits `run_command` invoking raw `codex exec ...`, `codex.exe --yolo`, `codex.cmd exec`, `npx @openai/codex exec`, or `codex_worker.py` with `--yolo`, `--dangerously-bypass-approvals-and-sandbox`, `--approve-for-me`, or `danger-full-access`, or (c) runs `codex_worker.py exec --sandbox workspace-write` from a Read-Only role
  - **Then** `pre_tool_use_policy.py` returns explicit `{"decision": "deny"}` (with `0` direct `respond_json` calls in AST and `0` `.agents/hooks/__pycache__` artifacts), while allowing zero-token `codex_worker.py preflight`, allowing `codex_worker.py review` / `exec --sandbox read-only` in Read-Only roles when `/codex` is active, and allowing `Helium Codex Operator` + `codex_worker.py exec --sandbox workspace-write --allowed-file ...` when `/codex` or `/codex-worker` is verified in `lastUserInput` / `transcript.jsonl` / `rootConversationId`.

- **AC-04 (Child Environment Sanitization, Secret Redaction & `<= 16 KiB` Envelope Bound)**:
  - **Given** a parent environment containing `ANTIGRAVITY_CSRF_TOKEN`, `ANTIGRAVITY_LS_ADDRESS`, `GITHUB_TOKEN`, and `AWS_SECRET_ACCESS_KEY`, and a child process emitting `100 KiB` of stdout/stderr containing `sk-...`, `Bearer ...`, JWT, and `ghp_...` tokens
  - **When** `codex_worker.py` executes the child process and serializes its JSON stdout envelope
  - **Then** none of the forbidden environment variables reach the child process, 100% of secret patterns are redacted to `[REDACTED]` in `last_message` and `stderr_excerpt`, and total stdout UTF-8 byte length is strictly `<= 16384`.

- **AC-05 (Pre/Post Integrity Snapshot: Protected Paths, `.git/config` First-Check, Pre-Dirty Files, VCS Refs & `--allowed-file` Scope)**:
  - **Given** a temporary Git repository with pre-existing dirty file `notes.txt` and `--allowed-file src/allowed.py`
  - **When** a mock Codex execution either (a) edits only `src/allowed.py`, (b) modifies `src/other.py`, `notes.txt`, `AGENTS.md`, `tests/base.py`, or `.git/config`, (c) creates a symlink/junction, or (d) creates an unauthorized `git commit`
  - **Then** case (a) exits `0` (`"ok": true`, `"changed_files": ["src/allowed.py"]`) without false-flagging untouched dirty `notes.txt`, while cases (b)–(d) exit `4` (`"ok": false`, `"status"` in `{403, 422}`, populated `violations[]`) without running `git` after `.git/config` tampering and without executing destructive `git reset --hard` or `git clean -f`.

- **AC-06 (Timeout Watchdog, Subagent Kill-Switch & Orphan Process-Tree Termination)**:
  - **Given** a mock Codex process that either spawns a background grandchild process holding `stdout` open past `--run-budget` or emits a `collab_tool_call` / `sub_agent_activity` JSONL event
  - **When** `codex_worker.py` monitors the run
  - **Then** `codex_worker.py` terminates the entire process tree (including the grandchild PID) within budget grace, returning exit code `3` (`status` in `{408, 504}`) on timeout or exit code `4` (`status = 403`, `subagent-policy-violation`) on recursive subagent activity without hanging on pipe drain.

- **AC-07 (Isolated Atomic Session Persistence, Lock Contention & `resume` Guards)**:
  - **Given** an isolated session store directory outside `repo_root` and child `TEMP`
  - **When** Round 1 runs `exec --session task-alpha` and Round 2 runs `resume --session task-alpha` (followed by tests for `cwd` mismatch, `read-only -> workspace-write` escalation, `round_count >= 3`, and concurrent live-PID `.lock` contention)
  - **Then** valid Round 2 `resume` passes the saved `thread_id` and increments `round` to `2` (`exit 0`), while `cwd` mismatch, sandbox escalation, round overflow, and active lock contention fail closed with exit code `4` (`status = 409`).

- **AC-08 (Zero-Baseline-Diff Preservation, Byte Budgets, `sync_harness.py` Propagation & Full Test Verification)**:
  - **Given** the complete implementation across Cards 1–3
  - **When** `validate_harness.py --strict`, `sync_harness.py` two-pass round-trip into a temporary downstream project, `agy plugin validate --strict --json`, `git diff --check`, and `tests/harness/test_helium_codex_worker.py` (+ non-live-RPC baseline suites) are executed
  - **Then** `AGENTS.md` is `<= 19,200` B (anchors `< 14,000` B), `.agents/rules/safety.md` is `<= 21,500` B, `skills_meta.json` indexes `20` skills with `terukirdo-roles` matching `"codex"`, `sync_harness` copies `scripts/harness/codex_worker.py`, `sub-skills/codex-worker.md`, and `codex_*.schema.json` with `0` drift on pass 2, all `23` existing baseline test files + `sync_harness.py` + `.agents/hooks.json` show `0-diff` vs `HEAD`, `README.md` displays `Harness_Tests-148_Passed`, and all `10` new tests in `test_helium_codex_worker.py` pass (`exit_code == 0`).

---

## 7. Execution Cards

### Card 1: `CARD-CODEX-01` — Tier 3 Core `codex_worker.py` Bridge, Schemas, `PreToolUse` Guard & Static Validator
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Allowed Files**:
  - `scripts/harness/codex_worker.py`
  - `.agents/schemas/codex_worker_envelope.schema.json`
  - `.agents/schemas/codex_review_verdict.schema.json`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/rules/safety.md`
  - `scripts/harness/validate_harness.py`
- **Forbidden Files**: `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `tests/**`, `.agents/skills/terukirdo-roles/personas/**`, `.terkirdo_pre_cache.md`
- **Verification Commands**:
  - `python -X utf8 scripts/harness/codex_worker.py preflight`
  - `python -X utf8 scripts/harness/validate_harness.py --strict`

### Card 2: `CARD-CODEX-02` — Tier 2 Helium Codex Operator Sub-Skill Manual, SSOT Budgets & Skill Index
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Allowed Files**:
  - `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `AGENTS.md`
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
- **Forbidden Files**: `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `tests/**`, `.agents/skills/terukirdo-roles/personas/**`, `.terkirdo_pre_cache.md`
- **Verification Commands**:
  - `python -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`
  - `python -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --search "codex exec helium gpt worker"`
  - `python -X utf8 scripts/harness/validate_harness.py --strict`

### Card 3: `CARD-CODEX-03` — Tier 2 Canonical Regression Suite (`test_helium_codex_worker.py`), `README.md` `148` Badge & Operational Ledgers
- **Target Skill**: `.agents/skills/verify-change/SKILL.md`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")` -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`)
- **Allowed Files**:
  - `tests/harness/test_helium_codex_worker.py`
  - `README.md`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
- **Forbidden Files**: All `23` existing test files in `tests/harness/`, `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`
- **Verification Commands**:
  - `python -X utf8 -m unittest tests.harness.test_helium_codex_worker -v`
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `git diff --check`
