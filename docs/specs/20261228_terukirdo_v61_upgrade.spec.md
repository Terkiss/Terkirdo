# SPEC-20261228-TERUKIRDO-V61-UPGRADE: Terukirdo Protocol v6.1 — Heterologous Multi-AI Orchestration, Dual-Kernel 4-Module Facades, Constitutional & SSOT Reset, and Parallel Contract Test Suite

- **SPEC ID**: `SPEC-20261228-TERUKIRDO-V61-UPGRADE`
- **Lifecycle Status**: `LOCKED`
- **Baseline**: `Terukirdo Protocol v6.0 Final + Antigravity CLI v1.6.4 Alignment (Commit 0976fa8dc3553794c23e923da30bdb9cf687d2f8 on branch 20261215a · Live agy 1.6.4 · 196/196 Passing Harness Tests Across 30 Suites)`
- **Research Evidence Bundle**: `docs/research/terukirdo_v61_upgrade_intelligence.md`
- **Date**: `2026-12-28`
- **Target Branch**: `20261215a`
- **Risk Classification**: `Tier 3` (Constitutional promotion from `Terukirdo_Protocol_v6.0.md` to `Terukirdo_Protocol_v6.1.md`, PreToolUse security kernel modularization & Read-Only cross-review gate expansion, persistent kernel lock migration, static validator modularization & RFC 8259 hardening, and 30-to-12 domain contract test consolidation; requires full Ralph Loop or Master-authorized `/agent-legion` Octa-Ralph Waves 1–3 + independent `first-reviewer`, `tech-expert`, `universal-final-controller`, and `final-approach-control` gates + explicit Master approval before any commit/push).
- **Master Decision Binding (12 Confirmed Decisions from `/grill-me` + `UltimateMake` Phase 1)**:
  - `확정 결정: 01` — Promote root constitution to `Terukirdo_Protocol_v6.1.md`, archive `Terukirdo_Protocol_v6.0.md` to `docs/archive/Terukirdo_Protocol_v6.0.md`, and synchronize `PERMANENT_PROTECTED_FILES` across all kernel and worker surfaces.
  - `확정 결정: 02` — Remove historical `v1.5.12`–`v1.6.3` prose-substring pins and `git diff --name-only HEAD` file-freeze locks to compact `AGENTS.md` (`~12.6 KB <= 19,200 B`, anchors `< 14,000 B`) and `.agents/rules/safety.md` (`~11.5 KB <= 21,500 B`).
  - `확정 결정: 03` — Archive dormant V2 drafts (`docs/v2_specs/*`, `docs/V2_Architecture_Spec.md`, `docs/V2_Implementation_Plan.md`) to `docs/archive/v2_specs/`, remove them from `scripts/harness/sync_harness.py` active mirror/overwrite lists (registering deterministic legacy cleanup in `KNOWN_LEGACY_PATHS`), and delete tracked `.terkirdo_pre_cache.md`.
  - `확정 결정: 04` — Unlock non-slash Read-Only cross-review (`codex_worker.py review`, `hermes_worker.py review`, `scripts/harness/multi_engine_review.py`) strictly for local-transcript bound `first-reviewer` and `tech-expert` roles (`CROSS_REVIEW_EXEMPT_ROLES`), keeping `exec`, `resume`, `--live-probe`, and all write operations strictly Slash-Only (`/codex` | `/hermes`).
  - `확정 결정: 05` — Implement `scripts/harness/multi_engine_review.py` (100% Python stdlib) fanning out a bounded in-memory git diff (`<= 96 KiB`, piped over child `stdin=PIPE`, zero temp files, zero `--prompt-file`/`--diff-file` egress) across `Codex` + `Hermes CoralBricks` with automatic fallback to local dual-GPU `127.0.0.1:8899` (`12g` -> `iq4`), SARIF v2.1.0 `partialFingerprints` 4-Element deduplication (`CONSENSUS_CONFIRMED` vs `SINGLE_ENGINE_PROVEN`), and `exit_code = 2` graceful skip when zero engines are available.
  - `확정 결정: 06` — Unify `scripts/hermes_guest.py` onto `scripts/harness/hermes_worker.py`'s `v1.0+` security core (removing deprecated `--no-restore-cwd` and `--run-budget`, enforcing `--in <cwd>`, `--query-file -`, `StreamJson`, Win32 non-breakaway Job Object, `T12` zero-tool kill-switch, and shared global `CoralBricks` `Concurrency = 1` lock) and expand `UltimateMake` / `multi-agent-conference` to a **9-Seat Grand Council** (`5` native personas + `4` cloud guest seats: `coral`, `deepseek`, `qwen`, `gpt` + optional `local-12g`/`local-iq4` substitutes for evicted cloud seats).
  - `확정 결정: 07` — Embed lightweight telemetry and a differentiated 3-state circuit breaker in `scripts/harness/multi_engine_telemetry.py` without creating a separate dashboard script: `.agents/state/multi_engine_telemetry.jsonl` (`2,097,152 B` cap -> `.1` single atomic rotation, metadata-only allowlist, zero prompts/secrets) and `.agents/state/multi_engine_circuit.json` (`900s` `OPEN_QUOTA` TTL for HTTP `429`, `120s` `OPEN_OFFLINE` TTL for offline/connection errors, `HALF_OPEN` single-probe lease exclusivity).
  - `확정 결정: 08` — Split `.agents/hooks/pre_tool_use_policy.py` (`9,390 L`) into `.agents/hooks/policies/{__init__,_shared,shell_command,file_path_vcs,subagent_swarm,slash_worker_gates}.py` and `scripts/harness/validate_harness.py` (`2,437 L`) into `scripts/harness/validators/{__init__,catalog_roles,plugin_jsonc_auth,mcp_http,workspace_includes}.py` while keeping `.agents/hooks.json`, CLI interfaces, `100%` Python stdlib, and `sys.dont_write_bytecode = True` unchanged (`< 50ms` `exec_module` cold-start budget).
  - `확정 결정: 09` — Preserve 100% top-level Facade symbol compatibility (`__all__` + PEP 562 `__getattr__`/`__dir__`) and harden the `PreToolUse` fail-closed barrier (`try/except BaseException` wrapping `from common import` -> raw `os.write(1, ...)` + `os._exit(0)`, single-emission sentinel closing the `SystemExit` empty-stdout hole, `0` direct `respond_json`/`sys.exit`/`print` calls in `policies/*`).
  - `확정 결정: 10` — Incorporate all `v1.6.4` P3 and Phase 3 Red-Team validator hardenings: strict RFC 8259 parsing (`parse_constant`, `parse_float` `math.isfinite` blocking `1e999`, `auth.json` duplicate-key rejection via `object_pairs_hook`, lone-surrogate check, `allow_nan=False` everywhere including `common.respond_json`), `<= 64`-char redacted `header_name` AND `server_name` diagnostics, and `raw_url` redaction in `validate_loopback_base_url`.
  - `확정 결정: 11` — Consolidate the `30` legacy `tests/harness/` suites into `12` domain contract suites preserving `100%` of active security and functional assertions, and introduce `scripts/harness/run_harness_tests.py` (method-level `TestCase.id()` sharding + LPT scheduling + solo Phase 2 latency lane) cutting wall-clock runtime from `~392s` sequential to `< 60.0s` hard cap (`< 45.0s` target).
  - `확정 결정: 12` — Commit `SPEC-20261227-CLI-V164-ALIGNMENT` first as final `v6.0` baseline (completed at `HEAD 0976fa8dc3553794c23e923da30bdb9cf687d2f8`) and execute `v6.1` cleanly on top as a separate milestone.

---

## 1. Problem Definition

Auditing the `Terukirdo v6.0` final baseline (`0976fa8dc3553794c23e923da30bdb9cf687d2f8`) exposed six concrete structural, security, and performance bottlenecks that block sustainable harness evolution:

1. **Monolithic Kernel Cold-Start Breach (`.agents/hooks/pre_tool_use_policy.py` & `scripts/harness/validate_harness.py`)**:
   - `.agents/hooks/pre_tool_use_policy.py` has grown to `9,390` lines (`377,313 B`). Because `sys.dont_write_bytecode = True` (`-B`) prevents `.pyc` caching, Python recompiles the full `377 KB` file on every tool call (`exec_module` median `489.56 ms`, `proc_total` median `533.39 ms` — already breaching the `500 ms` `PreToolUse` P50 latency budget). Meanwhile, `common.py` alone spends `43.90 ms` eagerly importing `shutil`, `subprocess`, `urllib.parse`, and `typing`, and `scripts/harness/validate_harness.py` (`2,437` lines, `100,520 B`) lacks `sys.dont_write_bytecode = True`.
2. **SSOT Byte Saturation & Test-Suite Freeze Debt**:
   - `.agents/rules/safety.md` stands at `21,099 / 21,500 B` (`98.1%` full, only `401 B` free) and `AGENTS.md` stands at `18,148 / 19,200 B` (`94.5%` full, `1,052 B` free) solely because `18` historical point-release test suites pin `66 + 21` legacy version substrings and `14` suites enforce obsolete `git diff --name-only HEAD` file-freeze locks. Sequential execution across `30` suites takes `~392s`, and even naive 12-way module-level parallelism takes `140.42s` due to single-file stragglers (`test_helium_codex_worker.py` at `92–120s`).
3. **Disconnected & Legacy-Flagged External AI Bridges (`scripts/hermes_guest.py` vs. `hermes_worker.py` / `codex_worker.py`)**:
   - `scripts/hermes_guest.py` (`608` lines) still emits deprecated pre-`v1.0` flags (`--no-restore-cwd`, `--run-budget`) explicitly banned in `hermes_worker.py`'s `FORBIDDEN_CLI_FLAGS`, bypasses PE `MZ` binary verification, Win32 Job Object containment, child env scrubbing, `T12` zero-tool `stream-json` enforcement, and the global `CoralBricks` `Concurrency = 1` lock, and supports only `3` cloud seats (`deepseek`, `qwen`, `gpt` — zero `coral` seat and zero local dual-GPU `12g`/`iq4` fallback). Live Phase 3 pre-flight (`ready=[]`, `evicted=[deepseek, qwen, gpt(429)]`) empirically demonstrated the operational need for `guest-coral`, local dual-GPU fallback, and a 429 cooldown circuit breaker.
4. **Windows NTFS Lock Contention & Stale-Reap TOCTOU Bugs (`F1` / `F2`)**:
   - `hermes_worker.py:2338-2369` (`acquire_excl_lock_with_wait`) suffers from (a) a dual-waiter stale-reap TOCTOU race where Waiter B can unlink Waiter A's freshly created `provider_coralbricks_concurrency_1.lock` without nonce verification, permitting `2` concurrent CoralBricks calls, and (b) missing handling for `PermissionError(WinError 5)` (`STATUS_DELETE_PENDING`) and `WinError 32` (`ERROR_SHARING_VIOLATION`) on lock acquisition and bare `os.replace()` calls (`hermes_worker.py:2424`, `codex_worker.py:1795`, `hermes_guest.py:157`).
5. **Isolated Heterologous Review & RFC 9457 / RFC 8259 Gaps**:
   - Bound `first-reviewer` and `tech-expert` roles cannot run automated read-only cross-model second-opinion reviews without manual `/codex` or `/hermes` slash triggers; `hermes_worker.py:4969,4982` maps `429` quota and `401` auth errors to `status=503` (drifting from `codex_worker.py`); `validate_harness.py` calls bare `json.loads` without `parse_constant` / `parse_float` finiteness checks (`NaN`/`Infinity`/`1e999`) and echoes unbounded `header_name` and `server_name` keys in error diagnostics; and `validate_loopback_base_url` echoes rejected raw URLs.
6. **Dormant V2 Draft Pollution in Template Sync**:
   - Six obsolete August 2026 draft files (`docs/v2_specs/*`, `docs/V2_Architecture_Spec.md`, `docs/V2_Implementation_Plan.md`) and tracked `.terkirdo_pre_cache.md` remain actively mirrored to every downstream repository via `scripts/harness/sync_harness.py`.

---

## 2. Research & Global Benchmark

All design decisions are grounded in `docs/research/terukirdo_v61_upgrade_intelligence.md` (30 authoritative external references + live Windows 11 / Python 3.14.6 benchmarks across 4 Phase 2 Swarm Research Scouts):

1. **IETF RFC 8259 (STD 90) & Python `json` Hardening**:
   - RFC 8259 Section 6 forbids non-finite numbers (`NaN`, `Infinity`, `-Infinity`, and overflow literals like `1e999` evaluating to `float('inf')`); Section 8.1 forbids BOMs; Section 7 forbids unescaped controls (`%x00–%x1F`). Using `parse_constant` + `parse_float` `math.isfinite` + `object_pairs_hook` duplicate-key rejection (for `auth.json`) + lone-surrogate rejection + `allow_nan=False` eliminates cross-runtime parser differentials against Go/Rust/ECMAScript.
2. **IETF RFC 9457 & RFC 9110 / RFC 3986 Wire Contracts**:
   - Standardizes 5 core RFC 9457 §3.1 fields (`type` URN `urn:terukirdo:<component>:problem:<slug>`, `title`, `status`, `detail` `>= 256 B` floor, `instance` `urn:terukirdo:<component>:run:<run_id>`) inside a `<= 16,384 B` single-line 7-bit ASCII JSON envelope across `codex_worker.py`, `hermes_worker.py`, `multi_engine_review.py`, and `hermes_guest.py`, harmonizing `401` (`authentication-unavailable`), `429` (`quota-exhausted`/`circuit-open-quota`), and `503` (`binary-unavailable`/`provider-unavailable`/`circuit-open-offline`).
   - Enforces RFC 9110 §5.6.2 / §7.6.1 framing header prohibitions (`CWE-444`), redacts & truncates BOTH `header_name` and `server_name` diagnostics to `<= 64` ASCII chars (`CWE-532`), and enforces RFC 3986 literal loopback `127.0.0.1`/`[::1]` with explicit port `1..65535` (`CWE-918`) without echoing raw URLs.
3. **OASIS SARIF v2.1.0 (§3.27.17) Multi-LLM Deduplication & Supply-Chain Floors**:
   - Retains `CVE-2024-24576` (native PE `.exe`, zero `.cmd`/`.bat`), `CVE-2025-59532` / `CVE-2025-61260` (`Codex CLI >= 0.39.0`, external `CODEX_HOME`), `Hermes >= 1.0.0`, and Win32 non-breakaway Job Objects (`0x2000 | 0x0400`, omitting `BREAKAWAY_OK`).
   - Deduplicates heterogeneous 4-Element findings via SARIF `partialFingerprints` (`primaryLocationHunkHash/v1`, `contextSnippetHash/v1`) and 2-pass sliding-window clustering (`|line_a - line_b| <= 3`, Jaccard `>= 0.50`), preserving single-engine proven `P1`/`P2` defects (`SINGLE_ENGINE_PROVEN`) alongside multi-engine consensus (`CONSENSUS_CONFIRMED`).
4. **Windows NTFS Kernel Locks, Atomic `.1` Rotation & Python Cold-Start / Parallel Sharding Benchmarks**:
   - Persistent kernel byte-range locks (`.klock` via `msvcrt.locking(fd, LK_NBLCK, 1)` at offset `0x7FFFFFF0` on Windows / `fcntl.flock(LOCK_EX | LOCK_NB)` on POSIX, never unlinked) are automatically released by the OS kernel on crash or Job Object kill, eliminating stale-reap TOCTOU (`F1`) and `STATUS_DELETE_PENDING` `WinError 5` (`F2`).
   - Measured `cProfile` proved `pre_tool_use_policy.py` spends `325 ms` compiling `377 KB` and `common.py` spends `43.90 ms` on eager stdlib imports; PEP 562 lazy `__getattr__` + `tool_name`-routed lazy dispatch + `common.py` lazy optimization (`~18 ms`) brings `exec_module` down to `~23–28 ms` (`< 50 ms`).
   - Measured 12-worker module-level test execution hit an Amdahl's Law ceiling of `140.42s`; method-level (`TestCase.id()`) sharding + LPT scheduling (`max_workers = min(8, max(2, os.cpu_count() or 4))`) + solo Phase 2 latency lane projects `28–42s` total wall time (`< 45s` target, `< 60s` hard cap).

---

## 3. Architecture & Conference Decisions

Derived from Phase 3 Multi-Model Adversarial Roundtable (`5` pinned native personas: `architect` [`Orchestrator (Neon)`], `implementer` [`Gemini Helium (XHigh)`], `red-team` [`Claude Opus 5.5 (High)`], `ux-lead` [`Claude Sonnet 5.5 (High)`], `qa-lead` [`Gemini Hydrogen (XHigh)`]; Mode 2B Pre-Flight evicted `3/3` guest seats [`deepseek`: unavailable, `qwen`: unavailable, `gpt`: 429 quota_exceeded] prior to spawning, resulting in `0` guest bridge workers and `0` narrator/monitor; all `5` personas terminated via `swarm(action="kill")` before Phase 4):

### ADR-01: Constitutional `v6.1` Promotion, `v2_specs` Retirement & SSOT Byte-Budget Compaction
- **Decision**:
  1. Promote root `Terukirdo_Protocol_v6.0.md` to `Terukirdo_Protocol_v6.1.md`; archive `Terukirdo_Protocol_v6.0.md` to `docs/archive/Terukirdo_Protocol_v6.0.md`; update `PERMANENT_PROTECTED_FILES` across `codex_worker.py`, `hermes_worker.py`, `validators/catalog_roles.py`, and `policies/_shared.py`, adding a root wildcard guard (`terukirdo_protocol_*.md`) in worker protected-path checks.
  2. Archive `docs/v2_specs/*`, `docs/V2_Architecture_Spec.md`, and `docs/V2_Implementation_Plan.md` into `docs/archive/v2_specs/`, update `docs/archive/README.md`, remove `docs/v2_specs` from `sync_harness.py` `KERNEL_MIRROR_DIRS` and `docs/V2_*.md` from `OVERWRITE_FILES`, register `docs/v2_specs`, `docs/V2_Architecture_Spec.md`, `docs/V2_Implementation_Plan.md`, and `.terkirdo_pre_cache.md` in `KNOWN_LEGACY_PATHS`, delete tracked `.terkirdo_pre_cache.md`, add `.terkirdo_pre_cache.md` / `.terkirdo_sync.lock` / `.terkirdo_deferred.json` to `.gitignore`, and align `update_harness.bat` to `v6.1`.
  3. Compact `AGENTS.md` to `<= 14,500 B` (target `~12,550 B`, cap `19,200 B`, with `## Final Control` and `APPROVED FOR COMMIT ONLY` `< 14,000 B`) and `.agents/rules/safety.md` to `<= 14,500 B` (target `~11,500 B`, cap `21,500 B`), moving historical `v1.5.x`–`v1.6.x` changelogs to `docs/harness/multi-engine-dispatch.md`. Explicitly add `.agents/state/multi_engine_telemetry.jsonl`, `.agents/state/multi_engine_telemetry.jsonl.1`, `.agents/state/multi_engine_telemetry.jsonl.klock`, `.agents/state/multi_engine_circuit.json`, and `.agents/state/multi_engine_circuit.json.klock` to `AGENTS.md`'s approved Read-Only state-path list.

### ADR-02: Dual-Kernel 4-Module Facade Topology & Fail-Closed Cold-Start Architecture (`< 50 ms`)
- **Decision**:
  1. **`.agents/hooks/pre_tool_use_policy.py` -> `.agents/hooks/policies/`** (keeping `.agents/hooks.json` unchanged, `sys.dont_write_bytecode = True`, zero `.pyc`):
     - Line 1–2 of facade: set `sys.dont_write_bytecode = True`, then demote `sys.path[0]` to the tail (`_hd = sys.path.pop(0); sys.path.append(_hd)`) before importing any non-builtin stdlib module so a planted `.agents/hooks/re.py` or `json.py` can never shadow stdlib.
     - Wrap top-level `from common import ...` and all lazy submodule imports inside `try ... except BaseException:` with a zero-dependency emergency fallback calling `os.write(1, b'{"decision":"deny","reason":"Fail-closed PreToolUse bootstrap error"}\n')` + `os._exit(0)`.
     - Close the `SystemExit` empty-stdout hole (`v1.5.30` allow-on-omit): add a single-emission sentinel `_DECISION_EMITTED` in `common.py` (alongside `allow_nan=False` in `common.respond_json`), redirect `sys.stdout = sys.stderr` inline (`0 ms`) while evaluating policy functions, add explicit `return 0` after every `respond_pre_tool_decision`, and emit `deny` if `SystemExit` occurs with `_DECISION_EMITTED is False`.
     - Optimize `common.py` (`43.90 ms -> ~18 ms`): guard `import shutil` behind `os.path.isdir(...)`, defer `import urllib.parse` to `file:` URI handling, expose `subprocess` via PEP 562 `__getattr__` + `_get_subprocess()` (preserving `mock.patch("common.subprocess.check_output")`), and use `from __future__ import annotations`.
     - Strictly acyclic DAG: `_shared.py` (Layer 0 leaf constants/helpers), `file_path_vcs.py` (Layer 1), `subagent_swarm.py` (Layer 1), `shell_command.py` (Layer 2, `@lru_cache` cold regexes & deferred stdlib imports), `slash_worker_gates.py` (Layer 3), plus frozen static PEP 562 `__init__.py` (zero eager imports, raising `AttributeError` on dunders/unknown names). Facade `main()` routes lazily by `tool_name` (deferring `resolve_repo_root`/`build_allowed_prefixes` into `run_command` and post-RO `FILE_WRITE_TOOLS` branches) and exports all `173+` legacy symbols via static `_LAZY_EXPORTS`.
     - AST enforcement inside `validate_harness.py`: `0` occurrences of `respond_json`, `respond_pre_tool_decision`, `sys.exit`, `os._exit`, `print`, or `sys.stdout` inside `.agents/hooks/policies/*.py`; reject stdlib-name module stems (`sys.stdlib_module_names`), `__pycache__`/`.pyc` files under `.agents/hooks/` and `scripts/harness/validators/`, and `python*.exe|bat|cmd` under `.agents/`.
  2. **`scripts/harness/validate_harness.py` -> `scripts/harness/validators/`** (adding `sys.dont_write_bytecode = True` at top, keeping `validate_harness()` in top-level facade so `__file__` depth to repo root is unchanged):
     - Acyclic DAG: `catalog_roles.py` (Layer 0), `mcp_http.py` (Layer 0), `workspace_includes.py` (Layer 1, with safe facade-bound `_check_reparse` bridge defaulting to `_is_symlink_or_junction`), `plugin_jsonc_auth.py` (Layer 2), and lazy PEP 562 `__init__.py`.
     - Exports all `123+` existing symbols + `loads_strict_rfc8259_bytes`, `PERMANENT_PROTECTED_FILES`, and `_format_safe_header_name_diag` via `__all__` and static `_LAZY_EXPORTS`.

### ADR-03: Zero-Egress Non-Slash Read-Only Cross-Review Gate & `scripts/harness/multi_engine_review.py`
- **Decision**:
  1. **Strict Non-Slash Gate (`policies/slash_worker_gates.py`)**:
     - Define `CROSS_REVIEW_EXEMPT_ROLES = frozenset({"first-reviewer", "tech-expert"})` resolved strictly from local `_resolve_active_role(payload)` (NEVER `rootConversationId`, NEVER `lastUserInput`).
     - Exempt form MUST hold under **BOTH** Windows (`posix_quotes=False`) AND POSIX (`posix_quotes=True`) tokenizations (`AND`), while slash triggers on `EITHER` (`OR`), and `check_readonly_role_command` + `check_command_line` STILL execute afterward.
     - Exempt command MUST be **exactly ONE shell segment** (zero `;`, `&&`, `||`, `|`, `<`, `>`, env prefixes like `OPENAI_BASE_URL`/`CODEX_HOME`, wrappers, `$`, backticks, or `$()`), invoked strictly via `python|py` with interpreter flags subset of `{-B, -X utf8, -u}` (denying `-c`, `-m`, `-i`, `-`), targeting the exact regular non-reparse repo realpath `scripts/harness/{codex_worker,hermes_worker,multi_engine_review}.py`.
     - In exempt mode, **DENY** `--prompt-file`, `--diff-file`, `--sandbox` (except explicit `read-only` on `codex_worker.py`/`hermes_worker.py` with duplicate-flag & attached `-s...` checks), `--profile`, `--allowed-file`, `-t`/`--toolsets`, `-c`/`--config`, `--output-schema`, `exec`, `resume`, `preflight --live-probe`, `--cwd` outside repo, and non-literal-loopback `--base-url`. Allow only `review` (`--staged`, `--uncommitted`, `--base <ref>`, `--commit <ref>` where `<ref>` matches `^[A-Za-z0-9._/~^-]{1,200}$` without leading `-`) and read-only `multi_engine_review.py status --json`.
     - Defense in depth: in `codex_worker.py`, `hermes_worker.py`, and `hermes_guest.py`, confine `--prompt-file` (even in slash mode) to regular non-reparse paths inside the repo realpath outside the secret-name denylist (`.env*`, `auth.json`, `remote_auth.json`, `*.pem`, `*.key`, `*.p12`, `id_*`, `.git-credentials`, `.npmrc`, `.pypirc`, `.ssh`), returning `status=403, exit_code=4` on violation.
  2. **`scripts/harness/multi_engine_review.py` (Zero Temp-File, In-Memory `stdin=PIPE` Fan-Out)**:
     - Exposes ONLY `review [--staged|--uncommitted|--base REF|--commit REF] [--engines auto|codex,coral,local] [--fallback-policy on-any-cloud-failure|on-all-cloud-failure] [--role first-reviewer|tech-expert] [--wall-timeout-sec N] [--max-diff-bytes 98304] [--json] [--no-telemetry]` and read-only `status --json` (`argparse(..., allow_abbrev=False)`; ZERO `--prompt-file`, `--diff-file`, `--sandbox`, `--profile`, `--allowed-file`, or `-t` flags; NO separate dashboard script).
     - Builds ONE bounded diff in memory (`<= 96 KiB`) using `git -c core.fsmonitor=false diff --no-ext-diff --no-textconv --ignore-cr-at-eol` (and repo-confined non-reparse untracked files for `--uncommitted`), filtering out the secret-name denylist and applying `redact_secrets()`.
     - Pipes the bounded review prompt directly over child **in-memory `stdin=PIPE`** (zero `%TEMP%` files on disk, eliminating symlink TOCTOU) to `codex_worker.py review` (omitting target flags and `--output-schema`, parsing JSON/prose into 4-Element findings with incomplete `P1`/`P2` auto-demoted to `P3` or `dropped_unproven`) and `hermes_worker.py review --preset coral` (`EMBEDDED_REVIEW_VERDICT_SCHEMA`), running each child inside its own non-breakaway Win32 Job Object (`0x2000 | 0x0400`).
     - Security/integrity `exit_code == 4` aborts fail-closed with zero fallback. Circuit-open / `exit_code == 2` / timeout `exit_code == 3` triggers local dual-GPU fallback (`127.0.0.1:8899`: `12g` -> `iq4` pre-probed via `< 1.5s` `probe_local_llama_server`). Zero completing engines exits `2` (`all-engines-unavailable`, RFC 9457 ASCII JSON `<= 16,384 B`) so Ralph Loop reviewers proceed native-only without stalling.
     - Merges findings via OASIS SARIF v2.1.0 §3.27.17 `partialFingerprints` (`primaryLocationHunkHash/v1`, `contextSnippetHash/v1`) and 2-pass sliding-window clustering (`|line_a - line_b| <= 3`, Jaccard `>= 0.50`), labeling `CONSENSUS_CONFIRMED` (`>= 2` engines, max severity wins) vs `SINGLE_ENGINE_PROVEN`.

### ADR-04: Unified 9-Seat `scripts/hermes_guest.py`, Persistent Kernel Locks (`.klock`), Telemetry & Circuit Breaker
- **Decision**:
  1. **Unified `scripts/hermes_guest.py` & 9-Seat Grand Council**:
     - Refactor `scripts/hermes_guest.py` into a thin Read-Only adapter (`sys.dont_write_bytecode = True`, locked to `-t ""` zero-tool) importing `scripts/harness/hermes_worker.py` (`discover_hermes_binary`, `verify_hermes_version >= 1.0.0`, `build_child_env`, `build_hermes_cmd` with `--in <cwd>` and `--query-file -`, `execute_hermes_process` with Win32 Job Object + `T12` kill-switch + `StreamJson`, `probe_local_llama_server`, and `default_session_store_dir`). Never emit `--no-restore-cwd` or `--run-budget` to `hermes`; map caller `--run-budget`/`--preflight-budget` internally to wall timeout.
     - Expand `GUEST_SEATS` to `4` cloud seats (`coral`, `deepseek`, `qwen`, `gpt` -> `"9 seats (5 native + 4 guest)"`) plus optional local substitutes (`local-12g`, `local-iq4` via `--seat`, `--include-local`, or `--fallback-local`, max `9` seated). Support optional `--json` RFC 9457 output while retaining `[HERMES_GUEST_UNAVAILABLE: <seat>]` stderr compatibility and 1-line pre-flight eviction summaries.
  2. **Persistent Kernel Locks (`.klock`) & Lock Hierarchy (`scripts/harness/multi_engine_telemetry.py`)**:
     - Replace deletable `O_CREAT | O_EXCL` files across all concurrency/state locks with persistent, never-unlinked `.klock` files (`provider_coralbricks_concurrency_1.klock` inside `hermes_worker.default_session_store_dir`, `.agents/state/multi_engine_telemetry.jsonl.klock`, `.agents/state/multi_engine_circuit.json.klock`): Windows opens `O_RDWR | O_CREAT` after full-chain non-reparse check, seeks to `0x7FFFFFF0`, and acquires `msvcrt.locking(fd, LK_NBLCK, 1)` (leaving offset `0` readable for PID/nonce metadata); POSIX uses `fcntl.flock(fd, LOCK_EX | LOCK_NB)`. Bounded poll loop returns `409` retryable on timeout. OS kernel releases locks automatically on process death, eliminating `F1` stale-reap TOCTOU and `F2` `STATUS_DELETE_PENDING` `WinError 5`.
     - Strict lock order: `circuit -> release -> provider (owned EXCLUSIVELY by leaf hermes_worker; multi_engine_review never pre-acquires) -> telemetry`.
     - Provide shared `win_safe_replace(src, dst)` (`5` retries, `10–160 ms` exponential backoff + jitter on `WinError 5/32`) for `atomic_write_json` and `.1` telemetry rollover.
  3. **NDJSON Telemetry & 3-State Circuit Breaker**:
     - `.agents/state/multi_engine_telemetry.jsonl`: validate every ancestor under `repo_root` is non-reparse + `fstat == lstat` + `st_nlink == 1` (preventing hardlink laundering to `AGENTS.md`); under `.klock`, if `cur_size > 0 and cur_size + len(line_bytes) > 2_097_152`, verify `.1` is non-reparse and rotate via `win_safe_replace` (never unlink `.1`), then append binary `"ab"` pure 7-bit ASCII NDJSON (`allow_nan=False`, `<= 4,096 B/line`, metadata-only allowlist). Fail-open on telemetry I/O error.
     - `.agents/state/multi_engine_circuit.json`: route-keyed `f"{engine}:{provider}:{target}"`, `OPEN_QUOTA` (`900s` default, honoring RFC 9110 `Retry-After` clamped `[900, 3600]`), `OPEN_OFFLINE` (`120s`, threshold `1` for local/binary/auth, `2` within `60s` for remote `502`/`504`/`408`; `400`/`403`/`422` never trip), `HALF_OPEN` single-probe lease (`probe_lease_id`, `<= 60s`), backward clock-skew clamp (`<= now + 3600s`).
     - Harmonize `hermes_worker.py:4969,4982` (`quota-exhausted -> 429`, `authentication-unavailable -> 401`), redact `raw_url` in `validate_loopback_base_url`, and add `sys.dont_write_bytecode = True` to `codex_worker.py`.

### ADR-05: Strict RFC 8259 Validators, `<= 64`-Char Redacted Diagnostics & 12-Suite `< 60s` Parallel Runner
- **Decision**:
  1. `validators/plugin_jsonc_auth.py`: enforce `loads_strict_rfc8259_bytes` (no NUL, no UTF-8/16 BOM, `parse_constant`, `parse_float` `math.isfinite`, lone-surrogate check, `object_pairs_hook` duplicate-key rejection on `auth.json`) and wire `parse_constant` + `parse_float` finiteness into `parse_jsonc_bytes`.
  2. `validators/mcp_http.py`: apply `_format_safe_header_name_diag` (`<= 64` ASCII chars, control-char escaping, secret pattern redaction) to BOTH `header_name` AND `server_name` diagnostics, with zero echo of header values, raw URLs, or netlocs.
  3. Consolidate all `30` legacy `tests/harness/test_*.py` suites into `12` cohesive domain contract suites (`test_contract_schemas_and_docs.py`, `test_facade_and_latency.py`, `test_pre_tool_security.py`, `test_cross_review_gate.py`, `test_post_and_stop_hooks.py`, `test_catalog_and_plugin_security.py`, `test_codex_worker.py`, `test_hermes_worker_and_coral.py`, `test_multi_engine_review_and_guest.py`, `test_sync_harness.py`, `test_legion_orchestration.py`, `test_test_runner.py`), removing all `14` `git diff HEAD` freeze locks and `18` historical prose pins while preserving `100%` of live security/functional assertions.
  4. Implement `scripts/harness/run_harness_tests.py` (`100%` stdlib, `sys.dont_write_bytecode = True`, method-level `TestCase.id()` discovery, LPT scheduling, `ThreadPoolExecutor(max_workers=min(8, max(2, os.cpu_count() or 4)))`, per-worker isolated `TEMP`/`TMP`/`TMPDIR`, solo Phase 2 latency lane, `--fail-fast`, deterministic `--json` report, `< 60.0s` hard cap / `< 45.0s` target).

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Deliverables

1. **Kernel Validators (`EC-01`)**:
   - `scripts/harness/validate_harness.py` (Facade)
   - `scripts/harness/validators/{__init__,catalog_roles,plugin_jsonc_auth,mcp_http,workspace_includes}.py`
2. **PreToolUse Security Kernel (`EC-02`)**:
   - `.agents/hooks/pre_tool_use_policy.py` (Facade)
   - `.agents/hooks/policies/{__init__,_shared,shell_command,file_path_vcs,subagent_swarm,slash_worker_gates}.py`
   - `.agents/hooks/common.py` (lazy stdlib optimization, `_DECISION_EMITTED` sentinel, `allow_nan=False`)
3. **Shared Telemetry/Locks, Worker Hardening & Unified 9-Seat Guest Bridge (`EC-03`)**:
   - `scripts/harness/multi_engine_telemetry.py` (new)
   - `scripts/harness/codex_worker.py`
   - `scripts/harness/hermes_worker.py`
   - `scripts/hermes_guest.py`
4. **Parallel Cross-Review Orchestrator (`EC-04`)**:
   - `scripts/harness/multi_engine_review.py` (new)
   - `.agents/schemas/multi_engine_review.schema.json` (new)
5. **Parallel Test Runner & 12-Suite Domain Contract Consolidation (`EC-05`)**:
   - `scripts/harness/run_harness_tests.py` (new)
   - `tests/harness/` (`30` legacy suites consolidated into `12` domain contract suites)
6. **Constitutional `v6.1` Promotion, Archival, SSOT Compaction, Sync & Operational Ledgers (`EC-06`)**:
   - Create `Terukirdo_Protocol_v6.1.md`, archive `docs/archive/Terukirdo_Protocol_v6.0.md`, archive `docs/archive/v2_specs/{01_MCP_Security_Middleware,02_Memory_Scape,03_Predictive_Sync,04_Ralph_Loop_Integration,V2_Architecture_Spec,V2_Implementation_Plan}.md`, update `docs/archive/README.md`
   - Remove root `Terukirdo_Protocol_v6.0.md`, `docs/v2_specs/*`, `docs/V2_Architecture_Spec.md`, `docs/V2_Implementation_Plan.md`, and `.terkirdo_pre_cache.md`; update `.gitignore`
   - Update `AGENTS.md`, `.agents/rules/safety.md`, `scripts/harness/sync_harness.py`, `update_harness.bat`, `docs/harness/{multi-engine-dispatch,README,event-map,skills-manual}.md`, `docs/harness/slash-skills/{codex,hermes}/SKILL.md`, `.agents/skills/{ultimate-make,multi-agent-conference,terukirdo-roles,agent-legion}/SKILL.md`, `.agents/skills/terukirdo-roles/personas/{first-reviewer,tech-expert}.md`, `.agents/skills/terukirdo-roles/sub-skills/{codex-worker,hermes-worker}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `docs/development/commands.md`, `README.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`, and regenerate `.agents/skills/self-evolution/scripts/index/skills_meta.json`.

### 4.2 Strictly Out-of-Scope & Protected Invariants

- **Explicitly Excluded per Master's Decisions**:
  - Rewriting `scripts/harness/run_quality_gate.py` (deferred out of `v6.1`).
  - Adding an automated `MEMORY.md` compaction CLI script (deferred out of `v6.1`).
  - Creating a separate `scripts/harness/multi_engine_status.py` dashboard script (deferred out of `v6.1`; read-only breaker inspection lives inside `multi_engine_review.py status --json`).
- **Untouched Core Contracts (`0-diff`)**:
  - `.agents/hooks.json` (Option A source-compile entrypoint invariant preserved), `.agents/skills.json`, `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/rules/{documentation,evidence,planning}.md`, `scripts/hermes_disasm.py`, and the `7` non-reviewer `.agents/skills/terukirdo-roles/personas/*.md` files.
- **Hard Technical Prohibitions**:
  - Zero third-party Python dependencies (`100%` Python stdlib across all core harness, hook, validator, telemetry, review, and test runner code).
  - Zero UTF-8 BOMs, zero local `file:///` URIs in docs/comments/outputs, zero weakening of `VALID_MODELS` (`1-A` 4-tier lock) or `CANONICAL_ROLE_MODELS`, and zero `git push` or deployment actions.

---

## 5. Data & Deterministic State Machine

### 5.1 Canonical Data Contracts

1. **Unified RFC 9457 Single-Line 7-Bit ASCII CLI Envelope (`<= 16,384 B`)**:
   - Serialized via `json.dumps(..., ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"`.
   - Success (`ok: true`, `status: 200`, `exit_code: 0`): `schema_version`, `run_id`, `verdict` (`PASS` | `REWORK_REQUIRED`), `advisory: true`, `degraded` (`bool`), `engines[]` (`id`, `route_key`, `state`, `duration_ms`, `exit_code`, `problem`), `findings[]` (each carrying 6 strict 4-Element fields + `consensus_tag` [`CONSENSUS_CONFIRMED` | `SINGLE_ENGINE_PROVEN`] + `sources[]` + `partial_fingerprints`), `dropped_unproven`, `truncated`, `truncation[]`, `omitted`.
   - Failure (`ok: false`): mandatory 5 RFC 9457 §3.1 keys (`type`: `urn:terukirdo:<component>:problem:<slug>`, `title`, `status` in `{400,401,403,408,409,422,429,502,503,504}`, `detail` `>= 256 B` floor, `instance`: `urn:terukirdo:<component>:run:<run_id>`) + `exit_code` in `{1,2,3,4}` + `retryable` (`bool`) + optional `retry_after_sec` clamped `[1, 3600]`.
2. **Zero-Secret NDJSON Telemetry Record (`.agents/state/multi_engine_telemetry.jsonl`)**:
   - Strict allowlist keys ONLY: `schema_version`, `ts_utc`, `run_id`, `caller_role`, `engine`, `seat`, `provider`, `model`, `route_key`, `mode`, `status`, `exit_code`, `problem`, `duration_ms`, `usage`, `cb_state_before`, `cb_state_after`, `finding_counts`, `error_summary_redacted` (`<= 256 B`, ANSI-stripped, `\r`/`\n` replaced, `redact_secrets()` applied). Hard single-line cap `<= 4,096 B`; max total disk footprint `<= 4,194,304 B` (`2 MiB` active + `2 MiB` `.1` backup).

### 5.2 Deterministic Circuit Breaker & Telemetry Rotation State Machine

| State | Entry Condition / Trigger | Deterministic Action & Invariant Check | Next State | Exit / Wire Contract |
| --- | --- | --- | --- | --- |
| `CLOSED` | Initial route state or successful `HALF_OPEN` probe | Allow child execution; update telemetry `.jsonl` under `.klock` (rotate via `win_safe_replace` to `.1` if `cur_size + len(line) > 2,097,152` B and `.1` is non-reparse) | `CLOSED` (on `200`/`400`/`403`/`422`), `OPEN_QUOTA` (on `429`), `OPEN_OFFLINE` (on local/binary/auth failure `>= 1` or remote `502`/`504`/`408` `>= 2` in `60s`) | Child verdict returned (`exit_code` `0`/`1`/`3`/`4`) or fallback triggered (`exit_code` `2`) |
| `OPEN_QUOTA` | First `429` / `quota-exhausted` on `route_key` | Persist `open_until = now + clamp(retry_after or 900, 900, 3600)` atomically under `.agents/state/multi_engine_circuit.json.klock`; fast-fail all callers `< 1 ms` while `now < open_until` | `HALF_OPEN` (when `now >= open_until` and caller wins single-probe lease) | RFC 9457 `status=429`, `problem="circuit-open-quota"`, `exit_code=2`, `retry_after_sec`; triggers local `12g`/`iq4` fallback |
| `OPEN_OFFLINE` | Local `127.0.0.1:8899` offline / `binary-unavailable` / `401` (`>= 1`) or remote `502`/`504`/`408` (`>= 2` in `60s`) | Persist `open_until = now + 120` atomically under `.klock` (clamping `open_until <= now + 3600` on read for NTP jumps); fast-fail callers `< 1 ms` while `now < open_until` | `HALF_OPEN` (when `now >= open_until` and caller wins single-probe lease) | RFC 9457 `status=503`, `problem="circuit-open-offline"`, `exit_code=2`, `retry_after_sec`; triggers fallback |
| `HALF_OPEN` | `now >= open_until` for `OPEN_QUOTA` or `OPEN_OFFLINE` | Exactly `1` caller acquires `probe_lease_id = uuid4().hex` with `probe_lease_until = now + min(probe_timeout, 60.0)` under `.klock`; concurrent callers during active lease fast-fail using `prior_open_kind` without spawning child processes | `CLOSED` (probe `status=200, exit_code=0`), `OPEN_QUOTA` (probe `429`), `OPEN_OFFLINE` (probe offline/5xx/abandoned lease), prior `OPEN_*` (probe `400`/`403`/`422`) | Single live probe executes; concurrent callers receive fast-fail `exit_code=2` |
| `ALL_ENGINES_UNAVAILABLE` | All candidate cloud + local fallback engines fail with `exit_code=2` or `3` (and zero `exit_code=4` integrity failures) | Record redacted telemetry events fail-open; emit single-line RFC 9457 ASCII envelope (`status=503` or `429`) and stderr `[MULTI_ENGINE_REVIEW_UNAVAILABLE: all_engines_unavailable]` | Terminal (`SKIP_GRACEFUL`) | `exit_code == 2`; Ralph Loop reviewers log 1-line note and proceed native-only |

### 5.3 Deterministic `Terukirdo v6.1` 3-Wave Execution State Machine

| State | Entry Condition / Trigger | Deterministic Action & Invariant Check | Next State | Exit / Verification Gate |
| --- | --- | --- | --- | --- |
| `S0_SPEC_LOCKED` | Master approves `SPEC-20261228-TERUKIRDO-V61-UPGRADE` at Phase 5 | Verify `validate_spec_lock.py` exit `0` and clean `HEAD 0976fa8dc3553794c23e923da30bdb9cf687d2f8` | `S1_WAVE_1_FOUNDATIONS` | Master explicit approval received |
| `S1_WAVE_1_FOUNDATIONS` | Spec approved | Execute disjoint Wave 1 cards (`EC-01` Validators, `EC-02` Policy Kernel + `common.py`, `EC-03` Telemetry/Locks + Workers + Unified `hermes_guest.py`) sequentially or in parallel via `/agent-legion` | `S2_WAVE_2_ORCH_TESTS` | `py_compile`, `< 50ms` `exec_module`, `0` `__pycache__`, targeted Wave 1 unit gates exit `0` |
| `S2_WAVE_2_ORCH_TESTS` | All Wave 1 gates green | Execute disjoint Wave 2 cards (`EC-04` `multi_engine_review.py` + schema, `EC-05` `run_harness_tests.py` + 30-to-12 domain test consolidation) | `S3_WAVE_3_CONSTITUTION_SYNC` | `run_harness_tests.py --json` passes `< 60.0s` (target `< 45.0s`), `failed == 0`, `timed_out == 0` |
| `S3_WAVE_3_CONSTITUTION_SYNC` | Wave 2 gates green | Execute Wave 3 card (`EC-06`: `Terukirdo_Protocol_v6.1.md`, `docs/archive/**`, purge V2 drafts & `.terkirdo_pre_cache.md`, SSOT compaction, `sync_harness.py`, skills/docs/ledgers) | `S4_FINAL_CONTROL` | `validate_harness.py --strict` exit `0`; `run_harness_tests.py --json` `< 60.0s` exit `0`; `AGENTS.md <= 19,200 B`; `safety.md <= 21,500 B` |
| `S4_FINAL_CONTROL` | All `6` cards complete & green | Sequential Read-Only independent gates: `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`) running raw `git status`, `git diff`, `git diff --check`, `validate_harness.py --strict`, and `run_harness_tests.py --json` | `S5_READY_FOR_COMMIT` (`APPROVED FOR COMMIT ONLY`) or bounded rework (max `3` rounds) | `0` open `P1`/`P2` findings; `git diff --check` exit `0`; zero `file:///` URIs; zero BOMs |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-01 (Dual-Kernel 4-Module Facade Parity & Bytecode Shield)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py` + `.agents/hooks/policies/*` and `scripts/harness/validate_harness.py` + `scripts/harness/validators/*`,
   - **When** all legacy public/test-imported symbols (`173+` in `pre_tool_use_policy`, `123+` in `validate_harness`), `__all__`, PEP 562 `__getattr__`/`__dir__`, and `validate_harness.py --strict` are executed under `python -X utf8 -B`,
   - **Then** every symbol resolves identically, `validate_harness.py --strict` exits `0`, `sys.dont_write_bytecode` is `True` in both facades, `0` `__pycache__`/`.pyc` files exist under `.agents/hooks/` or `scripts/harness/validators/`, and `0` direct `respond_json`/`respond_pre_tool_decision`/`sys.exit`/`os._exit`/`print`/`sys.stdout` calls exist in `.agents/hooks/policies/*.py`.

2. **AC-02 (`< 50 ms` Facade Cold-Start & `< 500 ms` Warm Hook Latency Gate)**:
   - **Given** solo Phase 2 execution (`max_workers=1`) under `python -X utf8 -B` on this Windows host,
   - **When** measuring `exec_module` import time of `.agents/hooks/pre_tool_use_policy.py` and `scripts/harness/validate_harness.py`, plus `5` `PreToolUse` `run_command` (`git status --short`) subprocess invocations,
   - **Then** both facade `exec_module` medians are `< 50.0 ms` and `PreToolUse` warm P50 is `< 500.0 ms`.

3. **AC-03 (Fail-Closed Facade Bootstrap, `SystemExit` Sentinel & Stdlib-Shadow Defense)**:
   - **Given** a broken/missing policy submodule, a policy function raising `SystemExit(0)` or printing noise to `stdout`, OR a planted stdlib-named file (`re.py` / `json.py` / `python.exe`) under `.agents/hooks/` or `.agents/`,
   - **When** `pre_tool_use_policy.py` handles a tool call and `validate_harness.py --strict` scans the workspace,
   - **Then** `pre_tool_use_policy.py` exits `0` with exactly one line of 7-bit ASCII JSON containing `"decision":"deny"` (never empty stdout), and `validate_harness.py --strict` rejects stdlib-stem shadowing, `__pycache__`/`.pyc`, and planted `python*.exe|bat|cmd` under `.agents/`.

4. **AC-04 (Non-Slash Read-Only Cross-Review Unlock for `first-reviewer` & `tech-expert`)**:
   - **Given** a local `transcriptPath` binding `_resolve_active_role(payload)` to `first-reviewer` or `tech-expert` with zero `/codex` or `/hermes` slash triggers in user input,
   - **When** `PreToolUse` evaluates a single-segment `run_command` invoking exact repo realpath `scripts/harness/codex_worker.py review --uncommitted`, `scripts/harness/hermes_worker.py review --preset coral`, or `scripts/harness/multi_engine_review.py review --staged --json` (or `status --json`),
   - **Then** both Windows (`posix_quotes=False`) and POSIX (`posix_quotes=True`) passes approve the invocation and `PreToolUse` outputs `"decision":"allow"`.

5. **AC-05 (Cross-Review Bypass, Secret Egress `F3` & Role-Spoofing Defense)**:
   - **Given** (a) a bound `first-reviewer`/`tech-expert` passing `--prompt-file`, `--diff-file`, `exec`, `resume`, `preflight --live-probe`, `--sandbox workspace-write`, `-sworkspace-write`, `--profile`, `--allowed-file`, `-t file`, `-c`, `--output-schema`, non-loopback `--base-url`, `-c`/`-m` Python flags, a pipe (`|`), `;`, `&&`, `<`, or an env prefix (`OPENAI_BASE_URL=...`), OR (b) any non-reviewer role (`agy-worker`, `ralph-orchestrator`, `None`, `universal-final-controller`) invoking `review`/`multi_engine_review.py` without slash, OR (c) `rootConversationId`/`lastUserInput` attempting role spoofing,
   - **When** evaluated by `PreToolUse`,
   - **Then** `PreToolUse` outputs `"decision":"deny"`; AND when any worker (`codex_worker.py`, `hermes_worker.py`, `hermes_guest.py`) receives `--prompt-file` pointing outside repo realpath or at a secret-denylist path (e.g. `~/.codex/auth.json`, `.env`), it exits `4` (`status=403`).

6. **AC-06 (`multi_engine_review.py` Zero-Temp-File Fan-Out, Fallback, SARIF Dedup & `exit 2` Skip)**:
   - **Given** staged or uncommitted git changes and mock/live Codex + Hermes fixtures,
   - **When** `scripts/harness/multi_engine_review.py review` executes,
   - **Then** it generates one bounded diff (`<= 96 KiB`) excluding secret-denylist files, pipes it via in-memory `stdin=PIPE` (creating zero temp prompt files on disk) to `codex_worker.py review` (without `--output-schema`) and `hermes_worker.py review --preset coral` inside per-child non-breakaway Win32 Job Objects (`0x2000 | 0x0400`), falls back to `127.0.0.1:8899` (`12g` -> `iq4`) on cloud `exit 2`/`3`/circuit-open (never on `exit 4` integrity violations), demotes incomplete `P1`/`P2` items to `P3`, merges duplicates via SARIF v2.1.0 `partialFingerprints` (`CONSENSUS_CONFIRMED` vs `SINGLE_ENGINE_PROVEN`), and exits `2` (`all-engines-unavailable`) when zero engines complete.

7. **AC-07 (Unified 9-Seat `scripts/hermes_guest.py` & RFC 9457 Status Harmonization)**:
   - **Given** `scripts/hermes_guest.py` with `GUEST_SEATS = {"coral", "deepseek", "qwen", "gpt"}` (`"9 seats (5 native + 4 guest)"`) plus optional `local-12g`/`local-iq4` substitutes and `--run-budget 45`,
   - **When** `--preflight` or a guest query executes via `hermes_worker.py` core,
   - **Then** emitted `hermes` CLI argv contains `--in <cwd>`, `--format stream-json`, `-t ""`, and `--query-file -` with `0` deprecated `--run-budget` or `--no-restore-cwd` flags, `coral` acquires the shared global `provider_coralbricks_concurrency_1.klock`, and RFC 9457 envelopes (`<= 16,384 B`, 7-bit ASCII, `allow_nan=False`) emit harmonized status codes (`401` auth, `429` quota, `503` binary/provider unavailable, `408`/`504` timeout, `409` lock) across `codex_worker.py`, `hermes_worker.py`, `multi_engine_review.py`, and `hermes_guest.py`.

8. **AC-08 (Persistent Kernel Lock `.klock` `F1`/`F2` Immunity & `win_safe_replace` Resilience)**:
   - **Given** two contending waiters and a dead/terminated holder on `provider_coralbricks_concurrency_1.klock`, AND simulated transient `PermissionError(winerror=5)` / `PermissionError(winerror=32)` for 3 attempts on `win_safe_replace`,
   - **When** concurrent `acquire_kernel_lock` and `win_safe_replace` run,
   - **Then** the OS kernel releases the dead holder's byte lock immediately, strictly `1` waiter holds the lock at any instant (zero `F1` dual-holder TOCTOU and zero `F2` `STATUS_DELETE_PENDING` aborts), lock hierarchy `circuit -> release -> provider -> telemetry` never deadlocks, and `win_safe_replace` succeeds within `5` retries.

9. **AC-09 (`2 MiB` `.1` Atomic Telemetry Rotation, Hardlink Defense & Zero-Secret Allowlist)**:
   - **Given** `.agents/state/multi_engine_telemetry.jsonl` at `2,097,000 B` and a `300 B` metadata event (plus negative fixtures with a reparse `.1` target and a `st_nlink > 1` hardlinked `.jsonl`),
   - **When** `multi_engine_telemetry.py` appends events under `.klock`,
   - **Then** the valid file atomically rotates via `win_safe_replace` to `.1` leaving a single `300 B` `\n`-terminated 7-bit ASCII line in `.jsonl` (`<= 4 MiB` total, zero prompt/diff/secret/raw-URL keys), reparse/hardlinked targets are rejected fail-closed without mutating external files, and telemetry I/O failures degrade fail-open without altering review exit codes.

10. **AC-10 (Differentiated 3-State Circuit Breaker)**:
    - **Given** `.agents/state/multi_engine_circuit.json` protected by `.klock`,
    - **When** HTTP `429` (`Retry-After: 1200`) occurs on a route, local `127.0.0.1:8899` refuses connection (`1` failure), remote returns `2` `502`/`504` responses in `60s`, `400`/`403`/`422` occurs, and open TTL expires under concurrent callers,
    - **Then** `429` opens `OPEN_QUOTA` (`1200s`, clamped `[900, 3600]`), offline opens `OPEN_OFFLINE` (`120s`), client/policy `400`/`403`/`422` stays `CLOSED`, backward clock skew clamps `open_until <= now + 3600`, and expiry grants `HALF_OPEN` `probe_lease_id` to strictly `1` caller while concurrent callers fast-fail with `exit_code == 2`.

11. **AC-11 (Strict RFC 8259 `NaN`/`Infinity`/`1e999`/Duplicate-Key Rejection & `<= 64`-Char Redacted Diagnostics)**:
    - **Given** `auth.json`, `themes/*.json`, or `mcp_config.json` containing `NaN`, `Infinity`, `-Infinity`, `1e999`, duplicate keys (`auth.json`), lone surrogates, NUL, or BOM, OR an MCP HTTP server with a `100`-char key/secret-like `header_name` or `server_name`, OR `validate_loopback_base_url` given `http://user:pass@127.0.0.1:8899/v1`,
    - **When** validated by `scripts/harness/validate_harness.py` and `scripts/harness/hermes_worker.py`,
    - **Then** every malformed JSON fixture is rejected, diagnostics truncate both `header_name` and `server_name` to `<= 64` ASCII chars with secret patterns redacted, and zero header values, raw URLs, or credentials are echoed.

12. **AC-12 (Constitutional `v6.1` Promotion, `v2_specs` Archival, SSOT Budgets & `sync_harness.py` Parity)**:
    - **Given** root `Terukirdo_Protocol_v6.1.md`, archived `docs/archive/Terukirdo_Protocol_v6.0.md` and `docs/archive/v2_specs/*` (`0` root `Terukirdo_Protocol_v6.0.md`, `0` `docs/v2_specs/`, `0` `docs/V2_*.md`, `0` `.terkirdo_pre_cache.md`), and a downstream target repo containing legacy `docs/v2_specs/`, `Terukirdo_Protocol_v6.0.md`, and custom `.agents/skills/my-custom`,
    - **When** `scripts/harness/sync_harness.py` runs twice,
    - **Then** `.agents/hooks/policies/*` and `scripts/harness/validators/*` mirror 1:1 with zero `.pyc`, legacy `v2_specs`/`v6.0`/`.terkirdo_pre_cache.md` are purged, custom assets and `PROJECT-CUSTOM` blocks survive untouched, `AGENTS.md <= 19,200 B` (anchors `< 14,000 B`), `.agents/rules/safety.md <= 21,500 B`, `0` UTF-8 BOMs and `0` `file:///` URIs exist, and `100%` stdlib AST purity passes.

13. **AC-13 (12-Suite Domain Consolidation & `< 60s` Parallel Test Runner)**:
    - **Given** the `12` consolidated domain contract suites under `tests/harness/` on Windows (`os.cpu_count() >= 4`),
    - **When** `python -X utf8 -B scripts/harness/run_harness_tests.py --json` runs (and separately against a synthetic temp failing/timeout fixture with `--fail-fast`),
    - **Then** the full consolidated suite finishes in `< 60.0s` (target `< 45.0s`) with `failed == 0`, `timed_out == 0`, `discovery_errors == 0`, `exit_code == 0`, zero obsolete `git diff HEAD` freeze locks, and `--fail-fast` exits `1` on the synthetic failure fixture.

---

## 7. Execution Cards

All `6` Execution Cards form a strict, zero-file-overlap DAG across `3` Waves, compatible with both standard sequential `Ralph Loop` (`agy-worker`) and Master-authorized `/agent-legion` (`legion-commander` Octa-Ralph) execution. Every card uses a single `target_skill` (`implement-feature` or `verify-change`) and respects baseline test integrity until `EC-05` performs the Master-authorized 30-to-12 domain consolidation.

### Wave 1 (3 Disjoint Foundational Partitions — Parallel-Safe)

#### `EC-01` — Static Validator 4-Module Facade & Strict RFC 8259 / Redaction Hardening
- **Wave**: `1` | **Depends On**: `None` | **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Allowed Files**:
  - `scripts/harness/validate_harness.py`
  - `scripts/harness/validators/__init__.py`
  - `scripts/harness/validators/catalog_roles.py`
  - `scripts/harness/validators/plugin_jsonc_auth.py`
  - `scripts/harness/validators/mcp_http.py`
  - `scripts/harness/validators/workspace_includes.py`
- **Forbidden Files**: `.agents/hooks/**`, `scripts/harness/{codex_worker,hermes_worker,multi_engine_*,sync_harness,run_harness_tests,run_quality_gate}.py`, `tests/**`, SSOT docs.
- **Verification Gate**: `python -X utf8 -B scripts/harness/validate_harness.py --strict` (`exit 0`), `exec_module < 50ms`, `sys.dont_write_bytecode == True`, `123+` legacy symbol parity, stdlib-stem/`__pycache__`/`python*.exe` rejection, RFC 8259 `NaN`/`Infinity`/`1e999`/duplicate-key checks, `<= 64`-char redacted `header_name` & `server_name` checks.

#### `EC-02` — PreToolUse Security Kernel 4-Module Facade, `common.py` Optimization & Non-Slash Cross-Review Gate
- **Wave**: `1` | **Depends On**: `None` | **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Allowed Files**:
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/common.py`
  - `.agents/hooks/policies/__init__.py`
  - `.agents/hooks/policies/_shared.py`
  - `.agents/hooks/policies/shell_command.py`
  - `.agents/hooks/policies/file_path_vcs.py`
  - `.agents/hooks/policies/subagent_swarm.py`
  - `.agents/hooks/policies/slash_worker_gates.py`
- **Forbidden Files**: `.agents/hooks.json`, `.agents/hooks/{post_tool_use_review,stop_quality_gate}.py`, `scripts/harness/**`, `tests/**`, SSOT docs.
- **Verification Gate**: `py_compile` all modules, `exec_module < 50ms` (`common.py <= 20ms`), warm `PreToolUse` P50 `< 500ms`, fail-closed bootstrap & `SystemExit` sentinel checks, `0` direct `respond_json`/`sys.exit`/`print` inside `policies/*`, `CROSS_REVIEW_EXEMPT_ROLES` positive & negative bypass matrix (`AC-04`, `AC-05`).

#### `EC-03` — Shared Telemetry/Circuit/Kernel-Lock Core, Worker Hardening & Unified 9-Seat `scripts/hermes_guest.py`
- **Wave**: `1` | **Depends On**: `None` | **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Allowed Files**:
  - `scripts/harness/multi_engine_telemetry.py`
  - `scripts/harness/codex_worker.py`
  - `scripts/harness/hermes_worker.py`
  - `scripts/hermes_guest.py`
- **Forbidden Files**: `.agents/hooks/**`, `scripts/harness/{validate_harness,multi_engine_review,sync_harness,run_harness_tests,run_quality_gate}.py`, `scripts/hermes_disasm.py`, `tests/**`, SSOT docs.
- **Verification Gate**: `py_compile`, `sys.dont_write_bytecode == True` in all 4 scripts, `.klock` dual-waiter/dead-holder race test (`AC-08`), `win_safe_replace` `WinError 5/32` test, `2 MiB` `.1` rotation & hardlink/reparse rejection (`AC-09`), `900s`/`120s`/`HALF_OPEN` circuit breaker (`AC-10`), `hermes_worker.py` `429`/`401` status & `raw_url` redaction, `--prompt-file` repo confinement (`403`), and unified 9-Seat `hermes_guest.py` zero-deprecated-flag test (`AC-07`).

### Wave 2 (2 Disjoint Partitions — Depends on Wave 1)

#### `EC-04` — Zero-Egress Parallel Cross-Review Orchestrator (`multi_engine_review.py` + Schema)
- **Wave**: `2` | **Depends On**: `EC-01`, `EC-02`, `EC-03` | **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Allowed Files**:
  - `scripts/harness/multi_engine_review.py`
  - `.agents/schemas/multi_engine_review.schema.json`
- **Forbidden Files**: `.agents/hooks/**`, `scripts/harness/{validate_harness,codex_worker,hermes_worker,multi_engine_telemetry,sync_harness,run_harness_tests,run_quality_gate}.py`, `tests/**`, SSOT docs.
- **Verification Gate**: `py_compile`, in-memory `stdin=PIPE` zero-temp-file fan-out test, Codex review without `--output-schema` + 4-Element demotion test, CoralBricks -> `12g`/`iq4` fallback test, `exit 4` fail-closed no-fallback test, SARIF v2.1.0 `partialFingerprints` + 2-pass clustering test, `status --json` test, and `exit 2` graceful skip test (`AC-06`).

#### `EC-05` — `< 60s` Method-Sharded Parallel Test Runner & 30-to-12 Domain Contract Test Consolidation
- **Wave**: `2` | **Depends On**: `EC-01`, `EC-02`, `EC-03`, `EC-04` | **Target Skill**: `.agents/skills/verify-change/SKILL.md`
- **Allowed Files**:
  - `scripts/harness/run_harness_tests.py`
  - `tests/harness/**` (consolidate all `30` legacy suites into the `12` canonical domain contract suites listed in ADR-05)
- **Forbidden Files**: `.agents/**`, `scripts/harness/{validate_harness,codex_worker,hermes_worker,multi_engine_telemetry,multi_engine_review,sync_harness,run_quality_gate}.py`, `scripts/hermes_guest.py`, SSOT docs.
- **Verification Gate**: `python -X utf8 -B scripts/harness/run_harness_tests.py --json` executes all `12` suites in `< 60.0s` (target `< 45.0s`) with `failed == 0`, `timed_out == 0`, `discovery_errors == 0`, `exit_code == 0`, zero `git diff HEAD` freeze locks, and synthetic fail-fast fixture exits `1` (`AC-13`).

### Wave 3 (Constitutional Promotion, Archival, SSOT Compaction & Template Sync — Depends on Waves 1–2)

#### `EC-06` — Constitutional `v6.1` Promotion, Legacy V2 Retirement, SSOT Diet, Sync & Operational Ledgers
- **Wave**: `3` | **Depends On**: `EC-01`, `EC-02`, `EC-03`, `EC-04`, `EC-05` | **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Allowed Files**:
  - `Terukirdo_Protocol_v6.1.md`, `Terukirdo_Protocol_v6.0.md` (delete after archival), `docs/archive/Terukirdo_Protocol_v6.0.md`, `docs/archive/v2_specs/**`, `docs/archive/README.md`
  - `docs/v2_specs/**` (delete after archival), `docs/V2_Architecture_Spec.md` (delete after archival), `docs/V2_Implementation_Plan.md` (delete after archival), `.terkirdo_pre_cache.md` (delete), `.gitignore`
  - `AGENTS.md`, `.agents/rules/safety.md`, `scripts/harness/sync_harness.py`, `update_harness.bat`
  - `docs/harness/{multi-engine-dispatch,README,event-map,skills-manual}.md`, `docs/harness/slash-skills/{codex,hermes}/SKILL.md`
  - `.agents/skills/{ultimate-make,multi-agent-conference,terukirdo-roles,agent-legion}/SKILL.md`, `.agents/skills/terukirdo-roles/personas/{first-reviewer,tech-expert}.md`, `.agents/skills/terukirdo-roles/sub-skills/{codex-worker,hermes-worker}.md`, `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `docs/development/commands.md`, `README.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`
- **Forbidden Files**: `.agents/hooks/**`, `.agents/hooks.json`, `.agents/skills.json`, `.agents/rules/{documentation,evidence,planning}.md`, `scripts/harness/{validate_harness,codex_worker,hermes_worker,multi_engine_telemetry,multi_engine_review,run_harness_tests,run_quality_gate}.py`, `scripts/hermes_{disasm,guest}.py`, `tests/**` (already finalized in `EC-05`).
- **Verification Gate**: `python -X utf8 -B scripts/harness/validate_harness.py --strict` (`exit 0`), `python -X utf8 -B scripts/harness/run_harness_tests.py --json` (`< 60.0s`, `exit 0`), `AGENTS.md <= 19,200 B` (anchors `< 14,000 B`), `.agents/rules/safety.md <= 21,500 B`, `0` UTF-8 BOMs, `0` `file:///` URIs, two-pass `sync_harness.py` parity test (`AC-12`), followed by sequential Read-Only `first-reviewer` -> `tech-expert` -> `universal-final-controller` -> `final-approach-control` gates.
