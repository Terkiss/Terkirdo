# SPEC-20261223-CORALBRICKS-HERMES-PRESET: CoralBricks Unlimited-Token Hermes Profile Preset (`--preset coral` / `--preset coralbricks`) & Account-Wide Single-Concurrency (`Concurrency = 1`) Serialization Lock

- **SPEC ID**: `SPEC-20261223-CORALBRICKS-HERMES-PRESET`
- **Status**: `LOCKED — Master Approved Option A + Scope 1 on 2026-12-23`
- **Baseline**: `Terukirdo Protocol v6.0 + Antigravity CLI v1.6.1 23-Slug Gemini Helium Baseline + SPEC-20261220-HELIUM-HERMES-WORKER-SKILL (Hermes Agent v1.0.7 · Python 3.14 · 166/166 Passing Harness Tests Across 26 Suites)`
- **Date**: `2026-12-23`
- **Target Branch**: `20261215a`
- **Risk Classification**: `Tier 2` (Scoped multi-file enhancement to `scripts/harness/hermes_worker.py`, `/hermes` documentation/index surfaces, operational ledgers, and dedicated regression suite `tests/harness/test_coralbricks_hermes_preset.py`; `0-diff` on `.agents/hooks/*`, `AGENTS.md`, `.agents/rules/safety.md`, `scripts/hermes_guest.py`, and all `26` existing test files)

---

## 1. Problem Definition

Master operates a dedicated CoralBricks `$9.99/month` unlimited-token subscription profile inside `Hermes Agent v1.0.7` (`profile = "uc790-ub3d9-01-ud300"`, `provider = "coralbricks"`, `model = "deepseek-v4.1-flash-abliterated-value"`), isolated from the `default` Hermes profile with its own profile-scoped `.env` credentials, custom `providers:` entry in `config.yaml`, and single-concurrency operational policy in `SOUL.md`.

Inspection of `scripts/harness/hermes_worker.py`, `.agents/hooks/pre_tool_use_policy.py`, and `tests/harness/test_helium_hermes_worker.py` identified three concrete technical gaps blocking safe, ergonomic `/hermes` execution against the CoralBricks profile:

1. **Gap 1 (Missing Baked-In `--preset coral` / `--preset coralbricks` Profile Routing & `READ_ONLY_ROLES` `--profile` Denial)**:
   - `resolve_target_route(...)` in `scripts/harness/hermes_worker.py` (`L1221-L1333`) defines `TargetRoute` without a `profile` attribute and lacks `--preset coral` / `--preset coralbricks` entries mapping to `provider = "coralbricks"`, `model = "deepseek-v4.1-flash-abliterated-value"`, and default `profile = "uc790-ub3d9-01-ud300"`.
   - Furthermore, `.agents/hooks/pre_tool_use_policy.py` denies arbitrary `--profile <name>` CLI flags when invoked by `READ_ONLY_ROLES` (`first-reviewer`, `tech-expert`, `terukirdo-plan`, `ralph-orchestrator`, `legion-commander`, `universal-final-controller`, `final-approach-control`, verified at `tests/harness/test_helium_hermes_worker.py:748-754`), whereas `--preset <name>` is permitted for `READ_ONLY_ROLES` on `preflight`, `review`, and `--sandbox read-only` `exec`/`resume`. Without a preset that bakes in `profile = "uc790-ub3d9-01-ud300"` internally, read-only verification agents cannot target the CoralBricks profile without weakening `PreToolUse` profile restrictions.
2. **Gap 2 (Unserialized Multi-Process Requests Violating CoralBricks Account-Wide `Concurrency = 1` Contract & Snapshot Ordering Hazard)**:
   - CoralBricks enforces a strict account-wide **`Concurrency = 1`** limit (`SOUL.md`: single active inference request at any instant, zero parallel API calls, zero subagent fan-out).
   - `scripts/harness/hermes_worker.py` (`L4155-L4245`) currently acquires `O_CREAT | O_EXCL` locks only for named `--session <slug>` runs (`<session_key>.lock`) and `--sandbox workspace-write` runs (`writer_<w_key>.lock`), leaving `review`, ephemeral `exec -s read-only`, distinct-session `resume -s read-only`, and `preflight --live-probe` completely unserialized across concurrent OS processes.
   - In addition, if a provider concurrency lock were acquired *after* `capture_integrity_snapshot(...)` (`L4263`), a queued read-only or review worker waiting behind an active `workspace-write` CoralBricks run would capture a stale pre-edit repository snapshot and falsely trigger an `exit_code = 4` integrity violation when the first worker legitimately modifies its `--allowed-file` target.
3. **Gap 3 (Omission of CoralBricks API Key Variables from `CLOUD_PROVIDER_API_KEY_ALLOWLIST`)**:
   - `CLOUD_PROVIDER_API_KEY_ALLOWLIST` in `scripts/harness/hermes_worker.py` (`L259-L269`) forwards allowlisted cloud API keys on non-`custom` routes while scrubbing them on `custom` local GPU routes, but currently omits `CORALBRICKS_API_KEY` and `CORAL_SUBSCRIPTION_KEY` when operators supply OS-level environment credentials alongside or instead of profile `.env` files.

---

## 2. Research & Global Benchmark

1. **Verified `Hermes Agent v1.0.7` Profile (`-p <profile>`) & `--ignore-rules` Isolation Behavior**:
   - In `Hermes Agent v1.0.7`, passing `-p uc790-ub3d9-01-ud300` before the `chat` subcommand (`hermes -p uc790-ub3d9-01-ud300 chat ...`, supported by `build_hermes_cmd(...)` at `scripts/harness/hermes_worker.py:1945-1954`) selects the isolated profile directory (`profiles/uc790-ub3d9-01-ud300/`) containing its own `.env`, `config.yaml`, and `SOUL.md` without mutating the global `default` profile.
   - Combining `-p uc790-ub3d9-01-ud300` with `--ignore-rules` skips workspace context/rule files (`AGENTS.md`, `.cursorrules`, `CLAUDE.md`) to prevent recursive prompt injection and token bloat while preserving the profile's `.env` secrets and custom `providers:` definitions in `config.yaml`. By contrast, `--safe-mode` disables user-defined `providers:` entries in `config.yaml` and is therefore reserved strictly for `--provider custom` local loopback `llama-server` routes.
2. **CoralBricks `DeepSeek V4.1 Flash (1214 / abliterated-value)` Architecture, Maximum Wire Reasoning Effort (`max`) & Single-Flight Tier Constraints**:
   - `deepseek-v4.1-flash-abliterated-value` (`DeepSeek V4.1 Flash 1214 / abliterated-value` hosted on CoralBricks) is a `552B`-parameter Mixture-of-Experts (MoE) frontier model activating approximately `8B-16B` parameters per token with a `1M`-token context window.
   - Source inspection of `Hermes Agent v1.0.7` (`agent/reasoning_effort.py` and `plugins/model-providers/custom/__init__.py`) confirms that both `OPENAI_COMPAT_WIRE_EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")` and `DEEPSEEK_V4_EFFORTS = ("low", "medium", "high", "max")` reach their wire ceiling at `"max"` (`"ultra"` is an internal-only Hermes level that triggers HTTP `400` on OpenAI-compatible endpoints). Under CoralBricks unlimited-token billing, defaulting CoralBricks routes to `--reasoning max` maximizes reasoning quality at zero marginal token cost.
   - Under the CoralBricks `$9.99/month` flat unlimited-token subscription tier, upstream admission control enforces strict account-wide **`Concurrency = 1`** single-flight execution: overlapping HTTP chat completions from parallel processes trigger immediate upstream concurrency rejection (`HTTP 429` / rate-limit fault) and violate the profile's `SOUL.md` operating contract. Deterministic host-side FIFO lock serialization eliminates cross-process race conditions before any upstream socket opens.
3. **`PreToolUse` `READ_ONLY_ROLES` `--preset` vs `--profile` Security Boundary (`tests/harness/test_helium_hermes_worker.py:748-778`)**:
   - `.agents/hooks/pre_tool_use_policy.py` restricts `READ_ONLY_ROLES` executing `scripts/harness/hermes_worker.py` to an explicit option allowlist that permits `--preset <alias>` on `preflight`, `review`, and `exec`/`resume -s read-only`, while unconditionally denying `--profile <name>` (`tests/harness/test_helium_hermes_worker.py:748-754` & `L755-L778`). Resolving `profile = "uc790-ub3d9-01-ud300"` inside `hermes_worker.py` for `--preset coral` and `--preset coralbricks` enables `READ_ONLY_ROLES` (`first-reviewer`, `tech-expert`, `universal-final-controller`) to run read-only `/hermes` reviews and checks on CoralBricks with `0-diff` to `.agents/hooks/pre_tool_use_policy.py`.

---

## 3. Architecture & Conference Decisions

- **확정 결정 1 (A안 — Additive `--preset coral` & `--preset coralbricks` with Maximum Wire Reasoning Effort `max`, `0-Diff` Existing `deepseek`)**:
  - Keep `--preset deepseek` (`alibaba-coding-plan` / `alibaba-token-plan` -> `deepseek-v4.1-flash`, `reasoning = "medium"`) completely untouched so existing Alibaba DashScope / Coding Plan workflows and `tests/harness/test_helium_hermes_worker.py` assertions remain 100% invariant.
  - Add two first-class presets `"coral"` and `"coralbricks"` in `resolve_target_route(...)`, both resolving `provider = "coralbricks"`, `model = "deepseek-v4.1-flash-abliterated-value"`, `profile = "uc790-ub3d9-01-ud300"`, `local_gpu = False`, `base_url = None`, `isolation_flag = "--ignore-rules"`, and `reasoning = "max"` (`CORALBRICKS_DEFAULT_REASONING = "max"`, the maximum wire-compatible effort level in `OPENAI_COMPAT_WIRE_EFFORTS` and `DEEPSEEK_V4_EFFORTS`). Direct `--provider coralbricks` or `--profile uc790-ub3d9-01-ud300` invocations without `--preset` (on non-`custom` routes) also default `reasoning` to `"max"`.
  - Each preset key preserves its own canonical `preset` identifier (`"coral"` -> `"coral"`, `"coralbricks"` -> `"coralbricks"`) in `TargetRoute.preset` and persisted `<session_key>.json` records so `load_and_validate_resume_session(...)` never raises a `409` `session-policy-mismatch` error when an operator runs `exec --preset coralbricks --session <slug>` followed by `resume --preset coralbricks --session <slug>` (or `exec --preset coral` followed by `resume --preset coral`).
  - Explicit CLI flags `--profile <p>`, `--provider <prov>`, `-m/--model <m>`, and `--reasoning <level>` deterministically override preset defaults (`resolved_profile = clean_profile or def_prof`, or `None` when both are empty).

- **확정 결정 2 (1안 — Scoped `/hermes` Worker Integration, `0-Diff` `scripts/hermes_guest.py` & All `26` Existing Test Files)**:
  - Restrict production code modifications solely to `scripts/harness/hermes_worker.py`, accompanied by synchronized documentation, rebuilt skill metadata index, operational ledgers, and one new standalone test module `tests/harness/test_coralbricks_hermes_preset.py`.
  - Preserve strict **`0-diff`** on `scripts/hermes_guest.py`, `scripts/hermes_disasm.py`, `scripts/harness/codex_worker.py`, `scripts/harness/sync_harness.py`, `scripts/harness/validate_harness.py`, `.agents/hooks/*`, `.agents/hooks.json`, `.agents/skills.json`, `.agents/schemas/*`, `AGENTS.md`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.0.md`, all `9` `.agents/skills/terukirdo-roles/personas/*.md`, and all `26` existing `tests/harness/test_*.py` suites.

- **확정 결정 3 (Global CoralBricks Single-Concurrency FIFO Serialization Lock & Pre-Snapshot Ordering)**:
  - Define `_is_coralbricks_route(route: TargetRoute, effective_profile: str | None) -> bool` returning `True` if and only if:
    1. `route.provider.strip().lower() == "coralbricks"`, or
    2. `route.preset in {"coral", "coralbricks"}`, or
    3. `(effective_profile or "").strip().lower() == "uc790-ub3d9-01-ud300"`.
  - For every live inference invocation (`mode in {"exec", "resume", "review"}` or `(mode == "preflight" and bool(getattr(ns, "live_probe", False)))`) where `_is_coralbricks_route(route, effective_profile)` evaluates to `True`, acquire an atomic `O_CREAT | O_EXCL` machine-scoped lock file at `store_dir / "provider_coralbricks_concurrency_1.lock"` in strict total lock order:
    `(1) session lock (<session_key>.lock) -> (2) repo writer lock (writer_<w_key>.lock) -> (3) coralbricks provider lock (provider_coralbricks_concurrency_1.lock)`
    **BEFORE** `build_bounded_review_prompt(...)` and **BEFORE** `capture_integrity_snapshot(...)`, releasing all acquired locks in reverse (LIFO) order inside `finally:`.
  - Poll for lock availability at `0.05s` intervals (`CORALBRICKS_LOCK_POLL_SECONDS = 0.05`) with dead-PID (`not _is_pid_alive(holder_pid)`) and stale-lock (`(time.time() - acquired_utc) > SESSION_LOCK_STALE_SECONDS`) reaping up to a maximum wait budget of `max(0.1, wall_budget - (time.monotonic() - t0) - 0.5)` seconds.
  - If the lock remains held by a live process when the wait budget expires, fail closed immediately with `HermesWorkerError(problem="provider-concurrency-locked", status=409, exit_code=4, retryable=True)`, emitting a valid RFC 9457 Problem Details JSON envelope conforming to `.agents/schemas/hermes_worker_envelope.schema.json`.
  - After acquiring `provider_coralbricks_concurrency_1.lock`, recompute the remaining execution wall budget `exec_wall_budget = max(1.0, wall_budget - (time.monotonic() - t0))` and `exec_idle_budget = min(idle_budget, exec_wall_budget)` before calling `execute_hermes_process(...)`, deducting lock wait time so total wall duration stays bounded.
  - Zero-token local `preflight` (without `--live-probe`) performs local binary, semver, and route resolution checks only and completely bypasses `provider_coralbricks_concurrency_1.lock`.

- **확정 결정 4 (Cloud Env Key Allowlist & Strict Byte/Plugin Budgets)**:
  - Add `"CORALBRICKS_API_KEY"` and `"CORAL_SUBSCRIPTION_KEY"` to `CLOUD_PROVIDER_API_KEY_ALLOWLIST` in `scripts/harness/hermes_worker.py` so OS-supplied CoralBricks credentials pass through `build_child_env(...)` on cloud routes, are stripped on `custom` local GPU routes, and are automatically collected into `secret_literals` for `[REDACTED]` output scrubbing.
  - Leave `AGENTS.md` (`<= 19,200` B) and `.agents/rules/safety.md` (`<= 21,500` B) untouched (`0-diff`), and maintain `.agents/skills/terukirdo-roles/SKILL.md` strictly at `body_lstrip < 24,000` B (`agy plugin validate --strict --json` and `scripts/harness/validate_harness.py --strict` `exit_code == 0`).

- **확정 결정 5 (A안 — 22-Skill Deep-Dive Harness Manual Expansion in `docs/harness/skills-manual.md`)**:
  - Expand `docs/harness/skills-manual.md` (`0`-token customization budget overhead under `KERNEL_MIRROR_DIRS["docs/harness"]`) so every one of the `22` harness skills (`### 1)` through `### 22)` across Slash-Only 3, Core Orchestration 5, Full-Lifecycle SDLC 7, and Specialized Quality/Visual/AI-Tooling/MCP/Prompt Fractal 7) has its own dedicated standalone deep-dive section with verified relative Markdown links, real helper script invocations (`verify.ps1`, `ui-ux-pro-max/scripts/search.py`, `skill_indexer.py`, `run_candidate_evolution.py`, `optimize-prompt.py`), complete Fractal `sub-skills/*.md` module catalogs, copy-paste Korean prompt recipes, and Scenario F (CoralBricks unlimited `--preset coral` draft/0th-pass red-team review + Gemini `pro`/`flash` final gatekeeping hybrid workflow).

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (`14` Total Files: `1` Spec File + `13` Implementation/Doc/Ledger/Test Files)

1. `docs/specs/20261223_coralbricks_hermes_preset.spec.md` (locked specification authored in `CARD-CORAL-SPEC`)
2. `scripts/harness/hermes_worker.py` (`TargetRoute.profile`, `CORALBRICKS_DEFAULT_REASONING = "max"`, `coral`/`coralbricks` presets, `CLOUD_PROVIDER_API_KEY_ALLOWLIST`, `_is_coralbricks_route`, `acquire_excl_lock_with_wait` polling + pre-snapshot ordering + `wall_budget` deduction)
3. `docs/harness/slash-skills/hermes/SKILL.md` (document `--preset coral` / `--preset coralbricks` with `--reasoning max` & `Concurrency = 1` FIFO lock; frontmatter `<= 450` B)
4. `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md` (CoralBricks preset routing with `--reasoning max`, profile override, `Concurrency = 1` serialization & `409` `provider-concurrency-locked` handling)
5. `.agents/skills/terukirdo-roles/SKILL.md` (concise `coral`/`coralbricks` `--reasoning max` mention preserving `body_lstrip < 24,000` B and all pinned baseline tokens)
6. `.agents/skills/self-evolution/scripts/index/skills_meta.json` (regenerated deterministically via `skill_indexer.py --build`)
7. `docs/harness/skills-manual.md` (Option A 22-skill individual deep-dive manual, `/hermes` `coral`/`coralbricks` `--reasoning max` table & Scenario F)
8. `docs/harness/multi-engine-dispatch.md` (document CoralBricks unlimited `--reasoning max` single-concurrency `/hermes` preset)
9. `docs/harness/README.md` (synchronize Document Index entries for `multi-engine-dispatch.md` and `skills-manual.md`)
10. `README.md` (update `/hermes` preset summary, `--reasoning max` CoralBricks documentation, and `Harness_Tests-173_Passed` badge)
11. `MEMORY.md` (sync `Current Status` with `SPEC-20261223-CORALBRICKS-HERMES-PRESET`)
12. `docs/Terukirdo_Trajectory.txt` (append raw execution trajectory and verification exit codes)
13. `docs/handoff/current-state.md` (update rolling handoff snapshot)
14. `tests/harness/test_coralbricks_hermes_preset.py` (new deterministic unit & multi-process concurrency test suite)

### 4.2 Out-of-Scope & Strictly Protected `0-Diff` Files

- **Untouched Production Scripts & Hooks (`0-diff`)**: `scripts/hermes_guest.py`, `scripts/hermes_disasm.py`, `scripts/harness/codex_worker.py`, `scripts/harness/sync_harness.py`, `scripts/harness/validate_harness.py`, `.agents/hooks/common.py`, `.agents/hooks/pre_tool_use_policy.py`, `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, `.agents/schemas/hermes_worker_envelope.schema.json`, `.agents/schemas/hermes_review_verdict.schema.json`.
- **Untouched SSOT & Personas (`0-diff`)**: `AGENTS.md`, `.agents/rules/safety.md`, `.agents/rules/evidence.md`, `.agents/rules/documentation.md`, `.agents/rules/planning.md`, `Terukirdo_Protocol_v6.0.md`, and all `9` `.agents/skills/terukirdo-roles/personas/*.md`.
- **Untouched Baseline Test Suites (`0-diff`)**: All `26` existing `tests/harness/test_*.py` files (`166` baseline tests) and pre-existing unstaged `.terkirdo_pre_cache.md`.
- **Excluded Functional Scope**: Modifying `UltimateMake` 8-Seat `scripts/hermes_guest.py`, editing user files inside `~/.hermes/` or `%LOCALAPPDATA%\hermes\`, or adding external third-party Python dependencies.

---

## 5. Data & Deterministic State Machine

### 5.1 `TargetRoute` Extension & Session Record Persistence

1. **`TargetRoute` Dataclass (`scripts/harness/hermes_worker.py`)**:
   - Extend `TargetRoute` with a backward-compatible default field `profile: str | None = None`:
     `TargetRoute(preset: str, provider: str, model: str, local_gpu: bool, base_url: str | None, isolation_flag: str, reasoning: str, profile: str | None = None)`.
   - In `resolve_target_route(...)`:
     - Validate `profile_opt`: if stripped `profile_opt` starts with `"-"`, raise `HermesWorkerError(problem="invalid-arguments", status=400, exit_code=1)`.
     - Preset entries:
       - `"coral"` -> `canonical_preset="coral"`, `default_provider="coralbricks"`, `default_model="deepseek-v4.1-flash-abliterated-value"`, `local_gpu=False`, `isolation_flag="--ignore-rules"`, `default_reasoning="max"`, `default_profile="uc790-ub3d9-01-ud300"`.
       - `"coralbricks"` -> `canonical_preset="coralbricks"`, `default_provider="coralbricks"`, `default_model="deepseek-v4.1-flash-abliterated-value"`, `local_gpu=False`, `isolation_flag="--ignore-rules"`, `default_reasoning="max"`, `default_profile="uc790-ub3d9-01-ud300"`.
     - Direct non-preset CoralBricks routes (`not clean_preset` and `not is_local` where `resolved_provider.lower() == "coralbricks"` or `clean_profile.lower() == "uc790-ub3d9-01-ud300"`) also default `default_reasoning = "max"`.
     - Effective profile precedence: `resolved_profile = clean_profile or default_profile` (`None` when empty).
2. **Session Record JSON (`<session_key>.json` in `store_dir`)**:
   - Persists `"preset": route.preset` (`"coral"` or `"coralbricks"`), `"provider": route.provider` (`"coralbricks"`), `"model": route.model` (`"deepseek-v4.1-flash-abliterated-value"`), and `"profile": effective_profile` (`"uc790-ub3d9-01-ud300"` or explicit override).
   - On `resume --session <slug>`, `prior_record["profile"]` restores `effective_profile` and populates `TargetRoute.profile`, ensuring `-p uc790-ub3d9-01-ud300` and `_is_coralbricks_route(...)` serialization remain active even when `--preset` and `--profile` are omitted on the `resume` CLI.
3. **Provider Concurrency Lock Payload (`store_dir / "provider_coralbricks_concurrency_1.lock"`)**:
   - Atomic `os.open(..., os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)` JSON payload:
     `{"pid": <int>, "acquired_utc": <float>, "nonce": "<32-hex>"}`.
   - Released strictly via nonce-verified `release_excl_lock(lock_path, nonce)` in LIFO `finally:` teardown.

### 5.2 Deterministic Execution & Concurrency State Machine

| State / Condition | Trigger | Next State / Exit Code | Observable Evidence |
| --- | --- | --- | --- |
| `LOCAL_PREFLIGHT` (`mode == "preflight"` and `live_probe == False`) | `hermes_worker.py preflight --preset coral` (or `--preset coralbricks`) invoked even while `provider_coralbricks_concurrency_1.lock` is held by another live PID | `COMPLETED_OK` / `exit_code = 0` (`status = 200`) | Bypasses `provider_coralbricks_concurrency_1.lock`; stdout envelope contains `"ok": true`, `"preset": "coral"` (or `"coralbricks"`), `"provider": "coralbricks"`, `"model": "deepseek-v4.1-flash-abliterated-value"`, `"local_gpu": false` |
| `SINGLE_FLIGHT_ACQUIRE` (`exec`, `review`, `resume`, or `preflight --live-probe` on CoralBricks route; lock absent) | `_is_coralbricks_route(route, effective_profile) == True` and `provider_coralbricks_concurrency_1.lock` does not exist after optional session/writer locks | `SNAPSHOT_PRE -> SPAWN_HERMES` / `exit_code = 0` (`status = 200`) on clean turn | Lock created with `O_CREAT \| O_EXCL` **before** `capture_integrity_snapshot(...)`; `hermes.exe` spawned with `["-p", "uc790-ub3d9-01-ud300", "chat", ..., "--ignore-rules", ..., "--provider", "coralbricks", "-m", "deepseek-v4.1-flash-abliterated-value", ...]`; lock deleted on exit |
| `FIFO_QUEUED_WAIT` (CoralBricks live run; lock held by active live PID) | Second process starts while Process A holds `provider_coralbricks_concurrency_1.lock`, and Process A finishes before `max(0.1, wall_budget - elapsed - 0.5)` expires | `SNAPSHOT_PRE -> SPAWN_HERMES` / `exit_code = 0` (`status = 200`) | Process B polls every `0.05s`, acquires lock only after Process A releases it, captures fresh post-Process-A integrity snapshot, deducts wait duration from `wall_budget`, and executes strictly non-overlapping (`start_B >= end_A`) |
| `DEAD_PID_OR_STALE_LOCK_RECOVERY` (CoralBricks live run; lock held by dead PID or age `> 720.0s`) | `provider_coralbricks_concurrency_1.lock` exists on disk, and `not _is_pid_alive(holder_pid)` or `(now - acquired_utc) > 720.0` (or corrupted unreadable JSON older than `720.0s` / dead metadata) | `SINGLE_FLIGHT_ACQUIRE -> SNAPSHOT_PRE` / `exit_code = 0` (`status = 200`) | Stale/dead lock file unlinked atomically during polling loop, fresh nonce lock written via `O_CREAT \| O_EXCL`, and live turn completes without manual lock cleanup |
| `WAIT_BUDGET_TIMEOUT` (CoralBricks live run; lock held beyond wait budget) | Active live PID holds `provider_coralbricks_concurrency_1.lock` past `max(0.1, wall_budget - elapsed - 0.5)` seconds | `TERMINATED_CONTENTION` / `exit_code = 4` (`status = 409`) | Zero `hermes.exe` child spawned; active holder's lock file left intact; RFC 9457 envelope emitted with `"type": "urn:terukirdo:hermes-worker:problem:provider-concurrency-locked"`, `"status": 409`, `"exit_code": 4`, `"retryable": true` |
| `FROZEN_SESSION_RESUME` (`resume --session <slug>` on persisted CoralBricks session) | Prior `exec --preset coralbricks --session s1` persisted `preset="coralbricks"`, `provider="coralbricks"`, `model="deepseek-v4.1-flash-abliterated-value"`, `profile="uc790-ub3d9-01-ud300"`; caller runs `resume --session s1` (with omitted or matching flags vs conflicting `--preset coral` / `--profile other`) | Matching or omitted flags -> `FIFO_QUEUED_WAIT / SINGLE_FLIGHT_ACQUIRE` (`exit_code = 0`, `round = 2`); conflicting flag -> `TERMINATED_POLICY` (`exit_code = 4`, `status = 409`) | Matching resume acquires `(1) session lock -> (2) writer lock (if workspace-write) -> (3) coralbricks provider lock` and replays `-p uc790-ub3d9-01-ud300 --resume <hermes_sid>`; conflicting preset/profile fails closed with `"type": "urn:terukirdo:hermes-worker:problem:session-policy-mismatch"` |

---

## 6. Machine-Verifiable Acceptance Criteria

- **AC-01 (CoralBricks Preset Routing, Default `-p uc790-ub3d9-01-ud300` & `--reasoning max` Injection, Explicit Flag Overrides & `0-Diff` `deepseek` Preset)**:
  - **Given** `scripts/harness/hermes_worker.py` with presets `"coral"` and `"coralbricks"` registered alongside existing `"deepseek"`
  - **When** `resolve_target_route(...)` and `build_hermes_cmd(...)` are invoked for (a) `--preset coral`, (b) `--preset coralbricks`, (c) `--provider coralbricks` without `--preset`, (d) `--preset coral --profile alt-prof -m alt-model --provider alt-prov --reasoning high`, and (e) `--preset deepseek`
  - **Then** (a) and (b) resolve `preset == "coral"` and `preset == "coralbricks"` respectively with `provider == "coralbricks"`, `model == "deepseek-v4.1-flash-abliterated-value"`, `profile == "uc790-ub3d9-01-ud300"`, `local_gpu == False`, `isolation_flag == "--ignore-rules"`, `reasoning == "max"`, and emit `["-p", "uc790-ub3d9-01-ud300", "chat", ..., "--reasoning", "max", ...]` in `argv`; (c) also resolves `reasoning == "max"`; (d) overrides `profile`, `model`, `provider`, and `reasoning` (`"high"`) to the explicit CLI values; and (e) resolves `--preset deepseek` to `alibaba-coding-plan` / `alibaba-token-plan`, `deepseek-v4.1-flash`, `reasoning == "medium"`, and `profile is None`.

- **AC-02 (`PreToolUse` `READ_ONLY_ROLES` Compatibility Without Relaxing `--profile` Denial)**:
  - **Given** the unmodified `.agents/hooks/pre_tool_use_policy.py` (`0-diff`) and active read-only role `first-reviewer`
  - **When** `check_readonly_role_command(...)` evaluates (a) `python -B -X utf8 scripts/harness/hermes_worker.py review --preset coral --uncommitted`, (b) `python -B -X utf8 scripts/harness/hermes_worker.py exec --preset coralbricks -s read-only -p "audit"`, and (c) `python -B -X utf8 scripts/harness/hermes_worker.py review --profile uc790-ub3d9-01-ud300 --uncommitted`
  - **Then** commands (a) and (b) return `decision == "allow"` (routing to `-p uc790-ub3d9-01-ud300` internally via `hermes_worker.py`), while command (c) continues to return `decision == "deny"`.

- **AC-03 (Account-Wide `Concurrency = 1` FIFO Serialization Across Processes, Pre-Snapshot Lock Ordering & Zero-Token `preflight` Bypass)**:
  - **Given** two concurrent `hermes_worker.py` executions targeting CoralBricks (`--preset coral`, `--preset coralbricks`, `--provider coralbricks`, or `--profile uc790-ub3d9-01-ud300`) where Worker 1 runs `exec --sandbox workspace-write --allowed-file allowed.txt` holding the turn for `~0.45s` before modifying `allowed.txt`, while Worker 2 concurrently starts `exec --sandbox read-only` (or `review` / `preflight --live-probe`) with `--timeout 10`, and Worker 3 runs local `preflight --preset coral` (without `--live-probe`) during Worker 1's active turn
  - **When** all three workers execute against the same `--store-dir` and repository
  - **Then** Worker 3 completes immediately with `exit_code == 0` without waiting on `provider_coralbricks_concurrency_1.lock`, Worker 2 waits in the `0.05s` polling loop until Worker 1 finishes and releases the lock, Worker 2 captures its integrity snapshot *after* Worker 1's `allowed.txt` write (recording strictly non-overlapping child execution windows `worker2_child_start >= worker1_child_end` and zero false-positive `out-of-scope-write` violations), and both Worker 1 and Worker 2 exit `0`.

- **AC-04 (Dead-PID / Stale Lock Reaping, Wait-Budget Fail-Closed `409` Envelope & Remaining `wall_budget` Accounting)**:
  - **Given** `store_dir / "provider_coralbricks_concurrency_1.lock"` containing either (a) a non-existent dead PID `99999999` (or stale `acquired_utc` older than `720.0s`) or (b) the live PID of the current active holder while a second live CoralBricks invocation runs with `--timeout 1.2`
  - **When** `run_hermes_worker(...)` attempts to acquire the CoralBricks concurrency lock
  - **Then** case (a) automatically reaps the dead/stale lock file, acquires a fresh lock, deducts lock wait time from the remaining `wall_budget`, and completes with `exit_code == 0`; whereas case (b) times out after polling, leaves the live holder's lock file untouched, spawns zero `hermes.exe` subprocesses, and returns `exit_code == 4` with RFC 9457 JSON matching `.agents/schemas/hermes_worker_envelope.schema.json` (`"type": "urn:terukirdo:hermes-worker:problem:provider-concurrency-locked"`, `"status": 409`, `"retryable": true`).

- **AC-05 (Frozen Session `resume` Policy Replay & `CORALBRICKS_API_KEY` / `CORAL_SUBSCRIPTION_KEY` Cloud Allowlist + Output Redaction)**:
  - **Given** a persistent session created via `exec --preset coralbricks --session cb-s1` and a parent environment containing `CORALBRICKS_API_KEY=cb-secret-token-value-12345` and `CORAL_SUBSCRIPTION_KEY=coral-sub-secret-67890`
  - **When** (a) `resume --preset coralbricks --session cb-s1` and `resume --session cb-s1` execute, (b) `resume --preset coral --session cb-s1` executes, and (c) `build_child_env(...)` + `redact_secrets(...)` run for `--preset coral` (`provider="coralbricks"`) vs `--preset 12g` (`provider="custom"`)
  - **Then** (a) succeeds with `exit_code == 0`, `"preset": "coralbricks"`, and `-p uc790-ub3d9-01-ud300` in `argv`; (b) fails closed with `exit_code == 4` (`status == 409`, `problem == "session-policy-mismatch"`); and (c) passes `CORALBRICKS_API_KEY` and `CORAL_SUBSCRIPTION_KEY` to child `env` on cloud routes, scrubs both keys from child `env` on `custom` local GPU routes, and redacts their literal values to `[REDACTED]` in stdout/stderr envelopes.

- **AC-06 (Customization Byte Caps, `0-Diff` Protected Surfaces & Full Harness Test Suite Green)**:
  - **Given** the completed `CARD-CORAL-IMPL` changes across the `13` authorized implementation/documentation/ledger/test files
  - **When** `python -B -X utf8 scripts/harness/validate_harness.py --strict`, `python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`, `agy plugin validate --strict --json`, `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`, and `git diff --check` are executed
  - **Then** `.agents/skills/terukirdo-roles/SKILL.md` satisfies `len(body.lstrip().encode("utf-8")) < 24000`, `docs/harness/slash-skills/hermes/SKILL.md` frontmatter is `<= 450` B, `AGENTS.md` (`<= 19,200` B), `.agents/rules/safety.md` (`<= 21,500` B), `scripts/hermes_guest.py`, `.agents/hooks/*`, and all `26` existing test files have **`0-diff` vs the pre-card `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL` baseline**, `tests/harness/test_coralbricks_hermes_preset.py` (`7` tests) passes `100%`, `README.md` displays `Harness_Tests-173_Passed`, all `27` test suites (`173 / 173` tests) pass with `exit_code == 0`, and `git diff --check` reports zero whitespace errors.

- **AC-07 (22-Skill Deep-Dive Operational Manual Completeness, Verified Relative Links & CoralBricks Hybrid Scenario F)**:
  - **Given** `docs/harness/skills-manual.md` expanded under Master's confirmed Option A (`확정 결정 5`)
  - **When** `docs/harness/skills-manual.md` is parsed for dedicated numbered sections `### 1)` through `### 22)`, all `22` skill IDs (`20` in `.agents/skills/*` + `codex` and `hermes` in `docs/harness/slash-skills/*`), Scenario F (`--preset coral`), UTF-8 no-BOM / zero `file://` hygiene, and relative Markdown links outside fenced code blocks
  - **Then** all `22` individual skill headings and skill IDs are present, Scenario F documents the CoralBricks `--preset coral` + Gemini `pro`/`flash` hybrid workflow, zero BOM or `file://` URIs exist, and `100%` of relative file links resolve to existing files inside the repository.

---

## 7. Execution Cards

### Card 1: `CARD-CORAL-IMPL` — CoralBricks `/hermes` Preset (`coral` / `coralbricks`), `Concurrency = 1` FIFO Provider Lock, Documentation/Index Sync & Regression Suite

- **Target Skill**: `implement-feature` (`.agents/skills/implement-feature/SKILL.md`)
- **Operational Verification Level**: `L3 — Operational`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")` -> `first-reviewer` (`Model="pro"`) -> `tech-expert` (`Model="pro"`) -> `universal-final-controller` (`Model="flash"`) -> `final-approach-control` (`Model="flash"`)
- **Allowed Files (`13` Files)**:
  - `scripts/harness/hermes_worker.py`
  - `docs/harness/slash-skills/hermes/SKILL.md`
  - `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `docs/harness/skills-manual.md`
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
  - `README.md`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
  - `tests/harness/test_coralbricks_hermes_preset.py`
- **Forbidden Files**:
  - `scripts/hermes_guest.py`, `scripts/hermes_disasm.py`, `scripts/harness/codex_worker.py`, `scripts/harness/sync_harness.py`, `scripts/harness/validate_harness.py`
  - `.agents/hooks/*`, `.agents/hooks.json`, `.agents/skills.json`, `.agents/schemas/*`
  - `AGENTS.md`, `.agents/rules/*`, `Terukirdo_Protocol_v6.0.md`, `.agents/skills/terukirdo-roles/personas/*.md`
  - All `26` existing test files in `tests/harness/test_*.py` and unstaged `.terkirdo_pre_cache.md`

#### Operational Why Contract (`L3 — Operational`)

```yaml
why: >-
  Enable Master and Terukirdo subagents (including READ_ONLY_ROLES) to invoke the
  isolated CoralBricks $9.99/month unlimited-token Hermes profile (uc790-ub3d9-01-ud300 /
  coralbricks / deepseek-v4.1-flash-abliterated-value) ergonomically via --preset coral
  and --preset coralbricks while physically preventing parallel upstream requests that
  violate CoralBricks account-wide Concurrency = 1 enforcement.
operational_definition: >-
  Every live CoralBricks invocation across exec, resume, review, and preflight --live-probe
  routes through -p uc790-ub3d9-01-ud300 --ignore-rules --reasoning max --provider coralbricks
  -m deepseek-v4.1-flash-abliterated-value by default, serializes non-overlapping execution
  across concurrent OS processes via store_dir/provider_coralbricks_concurrency_1.lock
  acquired strictly before capture_integrity_snapshot, bypasses the lock on zero-token
  local preflight, and preserves 100% backward compatibility across all 26 existing
  harness test suites.
primary_failure_cost: >-
  Upstream HTTP 429 concurrency rejections or account-tier policy violations on Master's
  CoralBricks subscription, false-positive exit_code=4 integrity aborts caused by pre-lock
  snapshot races, or 409 session-policy-mismatch failures during multi-round /hermes resume.
unacceptable_failures:
  - Overlapping live hermes.exe child executions targeting provider coralbricks or profile uc790-ub3d9-01-ud300 across concurrent worker processes.
  - Acquiring provider_coralbricks_concurrency_1.lock after capture_integrity_snapshot or out of (session -> writer -> provider) lock order, causing deadlock or false out-of-scope-write aborts.
  - Weakening .agents/hooks/pre_tool_use_policy.py READ_ONLY_ROLES --profile denial or altering --preset deepseek routing.
  - Leaking CORALBRICKS_API_KEY or CORAL_SUBSCRIPTION_KEY into custom local GPU environments or unredacted JSON output envelopes.
  - Exceeding the 24,000-byte body_lstrip ceiling on .agents/skills/terukirdo-roles/SKILL.md or modifying any of the 26 existing baseline test files.
runtime_scenarios:
  - Concurrent workspace-write exec and read-only review/exec processes targeting --preset coral against the same session store and repository.
  - Zero-token local preflight --preset coral executed while a live CoralBricks turn holds provider_coralbricks_concurrency_1.lock.
  - Crash recovery where a terminated PID leaves an orphaned provider_coralbricks_concurrency_1.lock file on disk.
  - Lock contention exceeding the caller's --timeout budget when an active long-running CoralBricks turn does not finish in time.
  - Multi-round exec --preset coralbricks --session <slug> followed by resume --preset coralbricks --session <slug> and resume --session <slug>.
recovery_expectations:
  - Orphaned provider_coralbricks_concurrency_1.lock files left by crashed PIDs or exceeding SESSION_LOCK_STALE_SECONDS (720.0s) are automatically unlinked and re-acquired on the next invocation without manual intervention.
  - Contention timeouts fail closed cleanly with exit_code=4, status=409, problem=provider-concurrency-locked, retryable=true without disturbing the active lock holder or mutating repository state.
observability_requirements:
  - Single-line 7-bit ASCII JSON stdout envelope reports exact preset ("coral" or "coralbricks"), provider ("coralbricks"), model ("deepseek-v4.1-flash-abliterated-value"), duration_ms (inclusive of FIFO lock wait), and RFC 9457 type "urn:terukirdo:hermes-worker:problem:provider-concurrency-locked" (status=409, exit_code=4, retryable=true) upon wait-budget exhaustion.
```

#### Verification Commands

- `python -B -X utf8 scripts/harness/hermes_worker.py preflight --preset coral`
- `python -B -X utf8 scripts/harness/hermes_worker.py preflight --preset coralbricks`
- `python -B -X utf8 scripts/harness/validate_harness.py --strict`
- `python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`
- `agy plugin validate --strict --json`
- `python -B -X utf8 -m unittest tests.harness.test_coralbricks_hermes_preset -v`
- `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`
- `git diff --check`
