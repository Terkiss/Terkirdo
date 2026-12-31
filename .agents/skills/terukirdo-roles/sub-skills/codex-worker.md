# Helium Codex Operator Sub-Skill (`/codex` · `scripts/harness/codex_worker.py`)

Operational manual for **Terukirdo Protocol v6.1** (aligned to **Antigravity CLI `v1.6.6`**, 23-slug `AGY_CLI_V166_CATALOG_MODELS` catalog, `1-A` 4-tier subagent `Model` lock, `5`-level local subagent nesting depth cap `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, `60s` non-interactive subagent approval auto-timeout, Dual-Kernel 4-module facades `< 50 ms`, paired `(root_lex, root_res)` symlink/NTFS directory junction workspace anchoring, and `sync_skills_json` downstream `.agents/skills.json` propagation) **STRICT SLASH-COMMAND ONLY (`/codex` or `/codex-worker`)** 2-Tier heterologous OpenAI Codex GPT worker orchestration (`Terukirdo` -> `Helium Codex Operator` [`TypeName="self"`] -> `scripts/harness/codex_worker.py` -> `codex exec` / `resume` / `review`). Native CLI `/codex` autocomplete is registered via `.agents/skills.json` -> [docs/harness/slash-skills/codex/SKILL.md](../../../../docs/harness/slash-skills/codex/SKILL.md).

---

## 1. Strict Slash-Command-Only Trigger & Two-Tier Dispatch Contract (`Terukirdo` -> `Helium Codex Operator`)

> **STRICT SLASH-COMMAND-ONLY INVARIANT (`/codex` | `/codex-worker`) & `v6.1` Cross-Review Exemption**:
> `Helium Codex Operator` and live GPT runs of `codex_worker.py` (`exec`, `resume`, `review`, `preflight --live-probe`) are physically locked by `.agents/hooks/pre_tool_use_policy.py` (`CODEX_SLASH_TRIGGER_PATTERN`). They MUST NEVER be triggered via natural-language conversation. Activation is permitted **ONLY** when Master explicitly enters **`/codex`** or **`/codex-worker`** (verified against `lastUserInput` / `transcript.jsonl` `USER_INPUT`, with read-only `rootConversationId` fallback for child subagents). Only `--help`, zero-token local `codex_worker.py preflight` (without `--live-probe`), and strictly bounded read-only `codex_worker.py review` / `scripts/harness/multi_engine_review.py review|status` invocations by local-transcript-bound `CROSS_REVIEW_EXEMPT_ROLES` (`first-reviewer`, `tech-expert` — zero `--prompt-file`, zero redirections/pipes) run without a slash trigger. If Master asks in natural language without `/codex`, politely guide Master to use `"/codex <지시사항>"`.

When Master enters `/codex` or `/codex-worker`, `Terukirdo` delegates external OpenAI GPT coding, rework, adversarial code review, and read-only diagnosis through a lightweight built-in `TypeName="self"` controller subagent (`Role="Helium Codex Operator"`) so raw `codex exec --json` streams and intermediate diffs never pollute the parent orchestrator's context window.

### Wire-Tier Selection (`invoke_subagent` `#2194`)

- **Parent session running on `Gemini Helium` (`gemini-helium-*`)**: dispatch with `Model="inherit"` so the operator runs natively on `Gemini Helium` at `1.00x` built-in carrier cost (`86.8%` Turn-1 KV prefix cache hit).
- **Parent session running on heavy planners (`Gemini 4 Carbon`, `Gemini 4 Neon`, `Orchestrator`, `Gemini 4 Hydrogen`, or `Claude 5.5` [`claude-opus-5-5-*` / `claude-sonnet-5-5-*`])**: dispatch with `Model="flash"` to route controller turns onto the fast lightweight tier instead of burning flagship tokens on subprocess coordination.
- **Multi-Round Handle Reuse (`send_message`, `v1.5.32`)**: retain the returned `conversationId` and issue follow-up rework or verification turns via `send_message(Recipient=conversationId, Message=...)` across up to `3` rounds instead of spawning duplicate subagents.

### Canonical `invoke_subagent` Template (Untagged Controller + `/codex` Prompt Forwarding Invariant)

> **CRITICAL UNTAGGED & SLASH-FORWARDING PROMPT INVARIANT**:
> 1. ALWAYS begin `Prompt` with `/codex` (or `/codex-worker`) so `pre_tool_use_policy.py` verifies 3-point slash authorization (`Prompt` + `lastUserInput` / `transcript.jsonl`).
> 2. NEVER include `[TERUKIRDO_ROLE: ...]` headers or `personas/<role>.md` paths inside the `Helium Codex Operator` prompt, and never name `Role` after any of the 9 canonical display prefixes (`AGY Worker`, `First Reviewer`, etc.). Keeping the controller untagged allows `Model="flash"` or `Model="inherit"` under `.agents/hooks/pre_tool_use_policy.py` while Layer-2 command guards strictly block raw `codex` CLI bypasses.

```text
invoke_subagent(
  TypeName="self",
  Model="flash",  # Use "inherit" when parent session is already running on Gemini Helium
  Role="Helium Codex Operator",
  Workspace="inherit",
  Prompt="/codex <concise summary of Master's slash command>\nRead .agents/skills/terukirdo-roles/sub-skills/codex-worker.md and execute the assigned Codex GPT task via scripts/harness/codex_worker.py:\n- Mode: <implementation|review|diagnosis>\n- Session Slug: <task-slug>\n- Allowed Files: <comma-separated repo-relative paths or read-only>\n- Task Specification:\n..."
)
```

### Governance & Cross-Model Review Separation

1. **Operator Does Not Hand-Edit Production Files**: Inside `Helium Codex Operator`, use `write_file` **only** to write scratch prompt files under `<artifactDirectoryPath>/scratch/codex_prompt_<round>.md`. Production repository mutations must come exclusively from `codex_worker.py` (`--sandbox workspace-write --allowed-file ...`) or be escalated back to `Terukirdo` / `agy-worker`.
2. **No Self-Approval**: Code diffs produced via `codex_worker.py` remain claims, not proof. Every Tier 2 / Tier 3 implementation must still pass `first-reviewer` (`Model="pro"`), `tech-expert` (`Model="pro"`), `universal-final-controller` (`Model="flash"`), and `final-approach-control` (`Model="flash"`).

---

## 2. Scratch Prompt Transport (`#1886` & UTF-8 Safety)

To prevent Windows PowerShell pipe mojibake, `cmd.exe` `8,191`-char truncation, Win32 `32,767`-char `argv` limits, and `#1886` 3-stage safety-monitor escalations:

1. Write the full UTF-8 prompt (including non-delegation framing: *"Work directly as a single leaf worker; do not spawn subagents, do not run git commit/stash/config, and touch only authorized files."*) to `<artifactDirectoryPath>/scratch/codex_prompt_<round>.md` using `write_file`. `--prompt-file` is strictly confined by `validate_confined_prompt_file` to regular non-reparse files inside `repo_root` or verified Antigravity brain `scratch/` (or stdin `"-"`), rejecting secret-denylist paths (`.env`, `auth.json`, `~/.codex/*`, `.git/*`, etc.) with `status=403, exit_code=4`.
2. Execute **one standalone `run_command`** passing `--prompt-file` (never chain `&&` or `;`, and never invoke raw `codex` / `codex.exe` / `npx @openai/codex`; pass `-B` to prevent bytecode writes):

```powershell
python -B -X utf8 scripts/harness/codex_worker.py exec --session task-01 --sandbox workspace-write --allowed-file src/example.py --prompt-file "<artifactDirectoryPath>/scratch/codex_prompt_1.md"
```

---

## 3. Three Canonical Workflows

### Workflow A — Preflight Readiness Probe (`preflight`)

Run once before multi-step Codex delegation to verify native `codex.exe` discovery (`CODEX_BIN` -> `PATH`/npm vendor `.exe` -> Windows `winreg` `OpenAI.Codex_*` Appx -> `Get-AppxPackage`) and minimum security floor `>= 0.39.0`:

```powershell
python -X utf8 scripts/harness/codex_worker.py preflight
```

- **`exit_code == 0` (`ok: true`)**: Proceed with `exec` or `review`.
- **`exit_code == 2` (`status` in `{401, 429, 503}`)**: Stop immediately (`0` retries, `0` raw `codex` fallback) and report `[CODEX_WORKER_UNAVAILABLE: ...]` to `Terukirdo` via `send_message`.

### Workflow B — Scoped Implementation & Multi-Turn Rework (`exec` -> `resume`)

Requires `--sandbox workspace-write` and at least one repository-relative `--allowed-file` (permanently protected paths such as `.git/**`, `.gitmodules`, `AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.1.md`, root `Terukirdo_Protocol_*.md`, `MEMORY.md`, `.agents/**` [excl. `state`], `scripts/harness/**`, and unauthorized `tests/**` are SHA-256 audited pre/post run; session state persists atomically via `win_safe_replace` with `allow_nan=False`):

```powershell
# Round 1: Fresh scoped implementation turn (persists thread UUID out-of-repo)
python -X utf8 scripts/harness/codex_worker.py exec --session card-alpha --sandbox workspace-write --allowed-file src/feature.py --allowed-file src/helper.py --prompt-file "<artifactDirectoryPath>/scratch/codex_prompt_1.md"
```

```powershell
# Round 2..3: Warm rework turn reusing the saved Codex thread UUID (max 3 total rounds, <25m idle TTL, <=32 MiB rollout)
python -X utf8 scripts/harness/codex_worker.py resume --session card-alpha --sandbox workspace-write --allowed-file src/feature.py --allowed-file src/helper.py --prompt-file "<artifactDirectoryPath>/scratch/codex_prompt_2.md"
```

### Workflow C — Heterologous Adversarial Review & Read-Only Diagnosis (`review` & `read-only`)

1. **Native Git-Target Code Review (`review`, `stdin=DEVNULL`, `0` touched files allowed)**:

```powershell
python -X utf8 scripts/harness/codex_worker.py review --uncommitted
```

```powershell
python -X utf8 scripts/harness/codex_worker.py review --base main
```

```powershell
python -X utf8 scripts/harness/codex_worker.py review --commit <commit_sha>
```

2. **Structured 4-Element Defect Verdict Review (`exec --sandbox read-only --output-schema`)**:
   Because `codex exec review` rejects `--output-schema` upstream, run schema-enforced 4-element reviews via ephemeral `exec --sandbox read-only` against [.agents/schemas/codex_review_verdict.schema.json](../../../schemas/codex_review_verdict.schema.json):

```powershell
python -X utf8 scripts/harness/codex_worker.py exec --sandbox read-only --ephemeral --output-schema .agents/schemas/codex_review_verdict.schema.json --prompt-file "<artifactDirectoryPath>/scratch/codex_review_prompt.md"
```

3. **Read-Only Root-Cause Diagnosis (`exec --sandbox read-only --ephemeral`)**:

```powershell
python -X utf8 scripts/harness/codex_worker.py exec --sandbox read-only --ephemeral --prompt-file "<artifactDirectoryPath>/scratch/codex_diag_prompt.md"
```

> **Read-Only Role, `v6.1` Cross-Review & `v1.6.6` Symlink/NTFS Junction Workspace Anchoring**: The 7 canonical `READ_ONLY_ROLES` (`first-reviewer`, `tech-expert`, `terukirdo-plan`, `ralph-orchestrator`, `legion-commander`, `universal-final-controller`, `final-approach-control`) are permitted by `pre_tool_use_policy.py` to run `codex_worker.py preflight`, `codex_worker.py review`, and `codex_worker.py exec|resume --sandbox read-only` (when `/codex` is active), while `workspace-write` and `--allowed-file` are hard-denied. Local-transcript-bound `CROSS_REVIEW_EXEMPT_ROLES` (`first-reviewer`, `tech-expert`) may also run zero-egress `codex_worker.py review` (strictly without `--prompt-file`, `--output-schema`, or shell metacharacters) or `scripts/harness/multi_engine_review.py review|status` without `/codex`. Under CLI `v1.6.6`, `slash_worker_gates.py` anchors script and `--cwd` paths to `authorized_root_pairs` so workspaces opened through symlinks or Windows NTFS junctions (`mklink /J`) resolve cleanly while denying external-junction script spoofing, raw `".."`/NUL/ADS segments, internal reparse segments below the workspace root, and nonexistent paths.

---

## 4. Deterministic Exit Codes (`0..4`) & RFC 9457 JSON Envelope Contract

`scripts/harness/codex_worker.py` always emits a single-line 7-bit ASCII JSON object (`<= 16,384` UTF-8 bytes, secrets redacted to `[REDACTED]`) conforming to [.agents/schemas/codex_worker_envelope.schema.json](../../../schemas/codex_worker_envelope.schema.json):

| Exit Code | `ok` | HTTP `status` | Meaning | Operator Action |
|---|---|---|---|---|
| `0` | `true` | `200` | Clean turn completion & clean post-run integrity audit | Inspect `changed_files`, `last_message`, `structured_output`, `thread_id`, and `usage`; run local verification tests or return concise report via `send_message`. |
| `1` | `false` | `400` | Bad CLI flags, missing `--allowed-file` on `workspace-write`, or incompatible `review` flags | Fix `codex_worker.py` CLI invocation arguments (max `1` immediate correction). |
| `2` | `false` | `401`, `429`, `503` | Binary missing, `.cmd` shim rejected, version `< 0.39.0`, Job Object failure, auth missing (`401`), or quota exhausted (`429`) | **Zero retries, zero direct `codex` fallback.** Report `[CODEX_WORKER_UNAVAILABLE: ...]` and `detail` immediately to `Terukirdo`. |
| `3` | `false` | `408`, `504` | Idle stream timeout (`408`) or wall-clock budget timeout (`504`); entire Win32 Job Object / process group reaped | Retry at most `1` time with narrower prompt/scope if `violations` is empty; otherwise escalate to `Terukirdo`. |
| `4` | `false` | `403`, `409`, `422`, `502` | Policy/integrity breach (`403`/`422`: forbidden flag, confined `--prompt-file` secret/outside-repo rejection, recursive subagent kill-switch, `.git`/protected tamper, `HEAD`/ref commit drift, symlink/junction/hardlink escape, out-of-scope write, or invalid output schema), session lock/mismatch/round-cap (`409`), or upstream turn failure (`502`) | **Zero automatic retries on `403` integrity violations** (`codex_worker.py` never runs `git reset --hard` or `git clean -f`). Escalate `violations[]` and `changed_files[]` immediately to `Terukirdo`. |

Detailed harness dispatch architecture is documented in [multi-engine-dispatch.md](../../../../docs/harness/multi-engine-dispatch.md) and [SKILL.md](../SKILL.md).
