# Helium Hermes Operator Sub-Skill (`/hermes` · `scripts/harness/hermes_worker.py`)

Operational manual for **Terukirdo Protocol v6.1** (aligned to **Antigravity CLI `v1.6.6`**, 23-slug `AGY_CLI_V166_CATALOG_MODELS` catalog, `1-A` 4-tier subagent `Model` lock, `5`-level local subagent nesting depth cap `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, `Hermes Agent v1.0.7` gateway `stream-json` wire contract, Dual-Kernel 4-module facades `< 50 ms`, paired `(root_lex, root_res)` symlink/NTFS directory junction workspace anchoring, persistent `.klock` kernel locking, `60s` non-interactive subagent approval auto-timeout, and `sync_skills_json` downstream `.agents/skills.json` propagation) **STRICT SLASH-COMMAND ONLY (`/hermes` or `/hermes-worker`)** 2-Tier multi-provider frontier & local dual-GPU Hermes Agent worker orchestration (`Terukirdo` -> `Helium Hermes Operator` [`TypeName="self"`] -> `scripts/harness/hermes_worker.py` -> `hermes chat -Q --format stream-json --source tool`). Native CLI `/hermes` autocomplete is registered automatically via `.agents/skills.json` -> [docs/harness/slash-skills/hermes/SKILL.md](../../../../docs/harness/slash-skills/hermes/SKILL.md).

---

## 1. Strict Slash-Command-Only Trigger & Two-Tier Dispatch Contract (`Terukirdo` -> `Helium Hermes Operator`)

> **STRICT SLASH-COMMAND-ONLY INVARIANT (`/hermes` | `/hermes-worker`) & `v6.1` Cross-Review Exemption**:
> `Helium Hermes Operator` and live inference runs of `hermes_worker.py` (`exec`, `resume`, `review`, `preflight --live-probe`) are physically locked by `.agents/hooks/pre_tool_use_policy.py` (`HERMES_SLASH_TRIGGER_PATTERN`). They MUST NEVER be triggered via natural-language conversation (`0` `/ultimate-make` prerequisite). Activation is permitted **ONLY** when Master explicitly enters **`/hermes`** or **`/hermes-worker`** (verified against `lastUserInput` / `transcript.jsonl` `USER_INPUT`, with read-only `rootConversationId` fallback for child subagents). Only `--help`, zero-token local `hermes_worker.py preflight [--check-local]` (without `--live-probe`), and strictly bounded read-only `hermes_worker.py review` / `scripts/harness/multi_engine_review.py review|status` invocations by local-transcript-bound `CROSS_REVIEW_EXEMPT_ROLES` (`first-reviewer`, `tech-expert` — zero `--prompt-file`, zero redirections/pipes) run without a slash trigger. If Master asks in natural language without `/hermes`, politely guide Master to use `"/hermes <지시사항>"`.

### Wire-Tier Selection (`invoke_subagent` `#2194`)

- **Parent session running on `Gemini Helium` (`gemini-helium-*`)**: dispatch with `Model="inherit"` so the operator runs natively on `Gemini Helium` at `1.00x` built-in carrier cost (`86.8%` Turn-1 KV prefix cache hit).
- **Parent session running on heavy planners (`Gemini 4 Carbon`, `Gemini 4 Neon`, `Orchestrator`, `Gemini 4 Hydrogen`, or `Claude 5.5` [`claude-opus-5-5-*` / `claude-sonnet-5-5-*`])**: dispatch with `Model="flash"` to keep subprocess orchestration on the fast lightweight tier.
- **Multi-Round Handle Reuse (`send_message`, `v1.5.32`)**: retain the returned `conversationId` and issue follow-up rework or verification turns via `send_message(Recipient=conversationId, Message=...)` across up to `3` rounds.

### Canonical `invoke_subagent` Template (Untagged Controller + `/hermes` Prompt Forwarding Invariant)

> **CRITICAL UNTAGGED, SLASH-FORWARDING & ZERO-SECRET-LEAKAGE INVARIANT**:
> 1. ALWAYS begin `Prompt` with `/hermes` (or `/hermes-worker`) so `pre_tool_use_policy.py` verifies 3-point slash authorization (`Prompt` + `lastUserInput` / `transcript.jsonl`).
> 2. NEVER include `[TERUKIRDO_ROLE: ...]` headers or `personas/<role>.md` paths inside the `Helium Hermes Operator` prompt, and never name `Role` after any of the 9 canonical display prefixes (`AGY Worker`, `First Reviewer`, etc.).
> 3. NEVER read, search, or copy `~/.hermes/.env`, `%LOCALAPPDATA%\hermes\**\.env`, `auth.json`, `config.yaml`, or `hermes_secret_port` (physically denied across all roles by `pre_tool_use_policy.py`).

```text
invoke_subagent(
  TypeName="self",
  Model="flash",  # Use "inherit" when parent session is already running on Gemini Helium
  Role="Helium Hermes Operator",
  Workspace="inherit",
  Prompt="/hermes <concise summary of Master's slash command>\nRead .agents/skills/terukirdo-roles/sub-skills/hermes-worker.md and execute the assigned Hermes Agent task via scripts/harness/hermes_worker.py:\n- Mode: <implementation|review|diagnosis>\n- Preset / Route: <auto|coral|deepseek|qwen|gpt|luna|iq4|12g|8g>\n- Session Slug: <task-slug>\n- Allowed Files: <comma-separated repo-relative paths or read-only>\n- Task Specification:\n..."
)
```

### Governance, Coexistence & Cross-Model Review Separation

1. **Operator Does Not Hand-Edit Production Files**: Inside `Helium Hermes Operator`, use `write_file` **only** to write scratch prompt files under `<artifactDirectoryPath>/scratch/hermes_prompt_<round>.md`. Production repository mutations must come exclusively from `hermes_worker.py` (`--sandbox workspace-write --allowed-file ...`) or be escalated back to `Terukirdo` / `agy-worker`.
2. **Coexistence with Specialized Hermes Bridges**: `scripts/hermes_disasm.py` (binary reverse-engineering sanitizer) and `scripts/hermes_guest.py` (`UltimateMake` 9-Seat Grand Council read-only guest adapter built on `hermes_worker.py` + `multi_engine_telemetry.py`) remain permanently protected inside `hermes_worker.py`'s `PERMANENT_PROTECTED_FILES` (alongside `Terukirdo_Protocol_v6.1.md` and root `Terukirdo_Protocol_*.md`).
3. **No Self-Approval**: Code diffs produced via `hermes_worker.py` remain claims, not proof. Every Tier 2 / Tier 3 implementation must still pass `first-reviewer` (`Model="pro"`), `tech-expert` (`Model="pro"`), `universal-final-controller` (`Model="flash"`), and `final-approach-control` (`Model="flash"`).

---

## 2. Unified Multi-Provider Frontier & Local Dual-GPU Routing (`Zero Silent Model Swap`)

Explicit `--provider` and `-m` / `--model` flags always override preset defaults. Unavailable providers or unloaded local models fail closed with `exit_code = 2` (`status = 503`, `[HERMES_WORKER_UNAVAILABLE: <cause>]`) and never swap models silently.

| Preset (`--preset`) | Resolved `provider` | Resolved `model` | `local_gpu` | Isolation, Profile & Reasoning Default |
|---|---|---|---|---|
| `auto` *(default)* | `auto` *(Hermes default)* | `""` *(Hermes default)* | `false` | `--ignore-rules` · `medium` |
| `coral` / `coralbricks` | `coralbricks` | `deepseek-v4.1-flash-abliterated-value` | `false` | `--ignore-rules` · `-p uc790-ub3d9-01-ud300` · `Concurrency = 1` FIFO lock · `max` *(maximum wire effort)* |
| `deepseek` | `alibaba-coding-plan` *(or `alibaba-token-plan` via env)* | `deepseek-v4.1-flash` | `false` | `--ignore-rules` · `medium` |
| `deepseek-1017` | `alibaba-token-plan` | `deepseek-v4.1-flash-1017` | `false` | `--ignore-rules` · `medium` |
| `qwen` / `qwen4-max` | `alibaba-coding-plan` *(or `alibaba-token-plan` via env)* | `qwen4-max` | `false` | `--ignore-rules` · `medium` |
| `qwen3.8-max` / `qwen3.8-flash` | `alibaba-token-plan` | `qwen3.8-max` / `qwen3.8-flash` | `false` | `--ignore-rules` · `medium` |
| `gpt` / `gpt-sol` / `gpt-6-sol` | `openai-codex` | `gpt-6-sol` | `false` | `--ignore-rules` · `medium` |
| `luna` / `gpt-luna` / `gpt-6-luna` | `openai-codex` | `gpt-6-luna` | `false` | `--ignore-rules` · `medium` |
| `iq4` | `custom` (`http://127.0.0.1:8899/v1`) | `Qwen3.8-27B-IQ4_XS` | `true` | `--safe-mode` + isolated scratch `HERMES_HOME` · `low` |
| `12g` | `custom` (`http://127.0.0.1:8899/v1`) | `Offrail-27B-12G` | `true` | `--safe-mode` + isolated scratch `HERMES_HOME` · `low` |
| `8g` | `custom` (`http://127.0.0.1:8899/v1`) | `Offrail-27B-8G` | `true` | `--safe-mode` + isolated scratch `HERMES_HOME` · `low` |

- **Literal Loopback `--base-url` SSRF Guard (`CWE-918`)**: `--base-url` accepts **only** `http://127.0.0.1:<port>/...` or `http://[::1]:<port>/...` (`1 <= port <= 65535`; rejects `localhost`, `::ffff:127.0.0.1`, `https://`, `@`, `\`, `%`, query, and fragment with `exit 4`, `status = 403`, never echoing rejected `raw_url` userinfo or netlocs in error diagnostics).
- **CoralBricks Account-Wide Single-Concurrency (`Concurrency = 1`) Persistent Kernel Lock (`.klock`), High-Reasoning (`xhigh`/`max`/`ultra`) Auto-Scaling & Recoverable Session Persistence**: Any live run (`exec`, `resume`, `review`, or `preflight --live-probe`) matching `coral` / `coralbricks` / `--provider coralbricks` / `-p uc790-ub3d9-01-ud300` defaults reasoning effort to `--reasoning max` (ceiling of `OPENAI_COMPAT_WIRE_EFFORTS` & `DEEPSEEK_V4_EFFORTS`; overridable via explicit `--reasoning <level>`) and acquires the persistent kernel byte-range lock `store_dir / "provider_coralbricks_concurrency_1.klock"` (`msvcrt.locking(LK_NBLCK)` at offset `0x7FFFFFF0` on Windows / `fcntl.flock(LOCK_EX|LOCK_NB)` on POSIX — never unlinked, OS auto-released on crash/Job kill, ordered `circuit -> release -> (1) session -> (2) writer -> (3) coralbricks provider` **before** `capture_integrity_snapshot(...)`, deducting wait time from `wall_budget`; contention timeout exits `4` with `status = 409`, `problem = "provider-concurrency-locked"`, `retryable = true`; zero-token local `preflight` bypasses the lock). Whenever `route.reasoning` is in `{"xhigh", "max", "ultra"}` (including `coral`/`coralbricks` and frozen `resume` sessions), `hermes_worker.py` automatically scales default budgets to `600.0s` wall / `300.0s` idle / `48` max turns on `exec --sandbox workspace-write`, `480.0s` wall / `300.0s` idle / frozen `48` turns on `resume` (`workspace-write`), and `360.0s` wall / `240.0s` idle on `read-only` & `review` (keeping `none`..`high` defaults at `300s/150s/25t` and honoring explicit CLI `--timeout`, `--idle-timeout`, and `--max-turns`). On named `--session <slug>` runs with clean integrity (`violations == []`, zero `T12`/auth/invalid-sid faults), `hermes_worker.py` extracts fallback session IDs from ANSI-stripped `stderr` (`Session: <id>`) when `stdout` has not emitted `"result"` yet and atomically persists `<session_key>.json` via `win_safe_replace` (`allow_nan=False`) before raising recoverable `408`/`504`/`502`/`422-schema` stops so warm `resume --session <slug>` continues without losing progress. `READ_ONLY_ROLES` invoke `--preset coral` / `--preset coralbricks` cleanly without needing `--profile`.
- **Fast Offline Loopback Probe (`< 1.5s`)**: Local GPU runs (`iq4`, `12g`, `8g`, `--provider custom`, or `preflight --check-local`) probe `GET <origin>/health` and `GET <base_url>/models` (`ProxyHandler({})`, no redirects, `timeout=0.5s`) before spawning `hermes.exe`.

---

## 3. Scratch Prompt Transport (`#1886` & UTF-8 No-BOM Safety) & Three Canonical Workflows

Write UTF-8 prompts to `<artifactDirectoryPath>/scratch/hermes_prompt_<round>.md` (`hermes_worker.py` enforces `validate_confined_prompt_file` — regular non-reparse files inside `repo_root` or verified Antigravity brain `scratch/`, or stdin `"-"`, rejecting secret-denylist/outside-repo paths with `status = 403, exit_code = 4` — and strips any leading `\ufeff` UTF-8 BOM before piping via `--query-file -`) and run **one standalone `run_command`** (never chain `&&` or `;`, and never invoke raw `hermes` / `hermes.exe` / `python -m hermes_cli`):

### Workflow A — Preflight Readiness Probe (`preflight`)

```powershell
# Zero-token local binary + semver (>= 1.0.0) check (allowed without /hermes)
python -B -X utf8 scripts/harness/hermes_worker.py preflight
```

```powershell
# Zero-token local binary + local dual-GPU llama-server (127.0.0.1:8899) loaded-model check
python -B -X utf8 scripts/harness/hermes_worker.py preflight --preset 12g --check-local
```

- **`exit_code == 0` (`ok: true`)**: Proceed with `exec` or `review`.
- **`exit_code == 2` (`status` in `{401, 429, 503}`)**: Stop immediately (`0` retries, `0` raw `hermes` fallback) and report `[HERMES_WORKER_UNAVAILABLE: ...]` to `Terukirdo` via `send_message`.

### Workflow B — Scoped Implementation & Multi-Turn Rework (`exec` -> `resume`)

Requires `--sandbox workspace-write` (`-t file,terminal --yolo --in <repo_root>`) and `>= 1` repository-relative `--allowed-file`. On `resume`, `hermes_worker.py` replays the exact frozen creation flags required by `Hermes v1.0.7` `gateway_chat.check_resume_policy()`:

```powershell
# Round 1: Fresh scoped implementation (cloud frontier or local GPU e.g. --preset qwen or --preset iq4)
python -B -X utf8 scripts/harness/hermes_worker.py exec --preset qwen --session card-h1 --sandbox workspace-write --allowed-file src/feature.py --prompt-file "<artifactDirectoryPath>/scratch/hermes_prompt_1.md"
```

```powershell
# Round 2..3: Warm rework turn replaying frozen creation policy (max 3 rounds, <30m idle TTL)
python -B -X utf8 scripts/harness/hermes_worker.py resume --session card-h1 --allowed-file src/feature.py --prompt-file "<artifactDirectoryPath>/scratch/hermes_prompt_2.md"
```

### Workflow C — Schema-Validated 4-Element Diff Review & Read-Only Diagnosis (`review` & `read-only`)

1. **Zero-Tool 4-Element Git Diff Review (`review`, `-t ""`, `XAI_*` scrubbed, `--ignore-cr-at-eol` CRLF-clean + code-first regular non-reparse untracked files on `--uncommitted`, `<= 96 KiB` bounded diff)** — validates `structured_output` against [.agents/schemas/hermes_review_verdict.schema.json](../../../schemas/hermes_review_verdict.schema.json):

```powershell
python -B -X utf8 scripts/harness/hermes_worker.py review --preset deepseek --uncommitted
```

```powershell
python -B -X utf8 scripts/harness/hermes_worker.py review --preset 12g --base main
```

2. **Read-Only Root-Cause Diagnosis (`exec --sandbox read-only --ephemeral`, `-t ""` + `T12` Zero-Tool Kill-Switch)**:

```powershell
python -B -X utf8 scripts/harness/hermes_worker.py exec --preset gpt --sandbox read-only --ephemeral --prompt-file "<artifactDirectoryPath>/scratch/hermes_diag_prompt.md"
```

> **Read-Only Role, `v6.1` Cross-Review & `v1.6.6` Symlink/NTFS Junction Workspace Anchoring**: The 7 canonical `READ_ONLY_ROLES` are permitted by `pre_tool_use_policy.py` (when `/hermes` is active, or on zero-token `preflight`) to run `hermes_worker.py preflight`, `hermes_worker.py review`, and `hermes_worker.py exec|resume --sandbox read-only`, while `workspace-write`, `--allowed-file`, and non-empty `-t` are hard-denied. Local-transcript-bound `CROSS_REVIEW_EXEMPT_ROLES` (`first-reviewer`, `tech-expert`) may also run zero-egress `hermes_worker.py review` (strictly without `--prompt-file`, `--output-schema`, `--profile`, or shell metacharacters) or `scripts/harness/multi_engine_review.py review|status` without `/hermes`. Under CLI `v1.6.6`, `slash_worker_gates.py` anchors script and `--cwd` paths to `authorized_root_pairs` so workspaces opened through symlinks or Windows NTFS junctions (`mklink /J`) resolve cleanly while denying external-junction script spoofing, raw `".."`/NUL/ADS segments, internal reparse segments below the workspace root, and nonexistent paths.

---

## 4. Deterministic Exit Codes (`0..4`) & RFC 9457 JSON Envelope Contract

`scripts/harness/hermes_worker.py` always emits a single-line 7-bit ASCII JSON object (`<= 16,384` UTF-8 bytes, ANSI & secrets redacted to `[REDACTED]`) conforming to [.agents/schemas/hermes_worker_envelope.schema.json](../../../schemas/hermes_worker_envelope.schema.json):

| Exit Code | `ok` | HTTP `status` | Meaning | Operator Action |
|---|---|---|---|---|
| `0` | `true` | `200` | Clean turn completion & clean post-run integrity audit | Inspect `changed_files`, `last_message`, `structured_output`, `hermes_session_id`, `tool_calls_observed`, and `usage`; run local verification tests or return concise report via `send_message`. |
| `1` | `false` | `400` | Bad CLI flags, empty/BOM-only prompt, missing `--allowed-file` on `workspace-write`, or unknown `--preset` | Fix `hermes_worker.py` CLI invocation arguments (max `1` immediate correction). |
| `2` | `false` | `401`, `429`, `503` | Auth error (`401`, `retryable: false`), quota/rate-limit exhaustion (`429`, `quota-exhausted`, `retryable: true` + `retry_after_sec`), or binary missing / `.cmd` shim rejected / version `< 1.0.0` / offline local `llama-server` / requested local model not loaded / Job Object failure (`503`) | **Zero retries, zero model swap, zero direct `hermes` fallback.** Report `[HERMES_WORKER_UNAVAILABLE: ...]` and `detail` immediately to `Terukirdo`. |
| `3` | `false` | `408`, `504` | Idle stream timeout (`408`) or wall-clock timeout (`504`); non-breakaway Win32 Job Object (`0x2000 \| 0x0400`) reaped + `0.5s` quiescence double-audit clean | Retry at most `1` time with narrower prompt/scope if `violations` is empty; otherwise escalate to `Terukirdo`. |
| `4` | `false` | `403`, `409`, `422`, `502` | Policy/integrity breach (`403`/`422`: forbidden flag, confined `--prompt-file` secret/outside-repo rejection, `--base-url` SSRF, `T12` `tool_use` kill-switch, `.git`/protected tamper, VCS `HEAD`/ref/index drift, symlink/reparse/hardlink escape, out-of-scope write, or malformed schema output), session lock/policy-drift/round-cap or CoralBricks `Concurrency = 1` `.klock` wait timeout `provider-concurrency-locked` (`409`), or upstream turn failure (`502`) | **Zero automatic retries on `403` integrity/toolset violations** (`hermes_worker.py` never runs `git reset --hard` or `git clean -f`). On `409` `provider-concurrency-locked` (`retryable: true`), wait for the active CoralBricks turn to complete before retrying; otherwise escalate `violations[]` and `changed_files[]` immediately to `Terukirdo`. |

Detailed harness dispatch architecture is documented in [multi-engine-dispatch.md](../../../../docs/harness/multi-engine-dispatch.md) and [SKILL.md](../SKILL.md).
