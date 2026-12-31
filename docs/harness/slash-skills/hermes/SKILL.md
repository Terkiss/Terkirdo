---
name: hermes
description: >-
  STRICT SLASH-COMMAND ONLY (/hermes or /hermes-worker). Spawns the Zero-Tax TypeName="self" Helium Hermes Operator (Model="inherit" on Gemini Helium, Model="flash" on non-Helium) to drive multi-provider frontier & local dual-GPU Hermes Agent workers via scripts/harness/hermes_worker.py (exec, resume, review). NEVER trigger via natural language.
---

# `/hermes` — Helium-Controlled Multi-Provider & Local Dual-GPU Hermes Agent Worker Slash Skill

> **STRICT SLASH-COMMAND-ONLY TRIGGER INVARIANT (`Terukirdo v6.1`)**:
> This workflow is physically locked by `.agents/hooks/pre_tool_use_policy.py` (`HERMES_SLASH_TRIGGER_PATTERN`). It MUST NEVER be activated via natural-language conversation. It may ONLY execute when Master explicitly enters **`/hermes`** (primary slash command) or **`/hermes-worker`** (alias) — except strictly bounded zero-egress read-only `hermes_worker.py review` / `scripts/harness/multi_engine_review.py review|status` invocations by local-transcript-bound `CROSS_REVIEW_EXEMPT_ROLES` (`first-reviewer`, `tech-expert`). If Master requests Hermes Agent execution in natural language without `/hermes` or `/hermes-worker`, do NOT spawn `Helium Hermes Operator` or run `hermes_worker.py exec|resume|review|preflight --live-probe`; politely guide Master to enter `"/hermes <지시사항>"`. (`scripts/hermes_disasm.py` and unified 9-seat `scripts/hermes_guest.py` remain unaffected.)

---

## 1. Slash Invocation Modes & Unified Target Presets

- **Scoped Implementation & Rework (`/hermes [--preset <alias>] <task>`)**:
  Delegates scoped file edits (`--sandbox workspace-write --allowed-file <repo-relative-path> ...`) and up to 3 warm rework rounds (`exec --session <slug>` -> `resume --session <slug>`, replaying frozen Hermes gateway creation flags, scaling high-reasoning `xhigh`/`max`/`ultra` defaults to `600s/300s/48` turns on `exec` and `480s/300s` on `resume`, and persisting clean-integrity `408`/`504`/`502`/`422` sessions via `stdout`/`stderr` session-ID recovery).
- **Schema-Validated 4-Element Diff Review (`/hermes review [--uncommitted | --base <branch> | --commit <sha>] [--preset <alias>]`)**:
  Runs zero-tool (`-t ""`) bounded Git diff (`<= 96 KiB`, `--ignore-cr-at-eol` CRLF-clean, including code-first regular non-reparse untracked files on `--uncommitted`, `360s/240s` high-reasoning default) review validated against `.agents/schemas/hermes_review_verdict.schema.json`.
- **Read-Only Root-Cause Diagnosis (`/hermes diagnose [--preset <alias>] <question>`)**:
  Runs ephemeral zero-tool (`-t ""`, `XAI_*` scrubbed, `T12` kill-switch active) analysis (`hermes_worker.py exec --sandbox read-only --ephemeral`).
- **Unified Presets (`--preset` / `--provider` / `-m`, Zero Silent Model Swap)**:
  - **Default**: `auto` (uses configured Hermes default provider/model)
  - **CoralBricks Unlimited Subscription (`Concurrency = 1` Persistent `.klock` Kernel Lock · `--reasoning max` Default)**: `coral` / `coralbricks` (`coralbricks` -> `deepseek-v4.1-flash-abliterated-value`, isolated profile `uc790-ub3d9-01-ud300`, maximum wire reasoning effort `--reasoning max`, persistent kernel byte-range lock `provider_coralbricks_concurrency_1.klock`)
  - **External Frontier Cloud**: `deepseek` (`deepseek-v4.1-flash`), `deepseek-1017` (`deepseek-v4.1-flash-1017`), `qwen` / `qwen4-max` (`qwen4-max`), `qwen3.8-max`, `qwen3.8-flash`, `gpt` / `gpt-6-sol` (`openai-codex`), `luna` / `gpt-6-luna` (`openai-codex`)
  - **Zero-Cloud-Quota Local Dual-GPU (`llama-server` on `http://127.0.0.1:8899/v1`)**: `iq4` (`Qwen3.8-27B-IQ4_XS`), `12g` (`Offrail-27B-12G`), `8g` (`Offrail-27B-8G`)

---

## 2. Mandatory 2-Tier `Helium Hermes Operator` Dispatch Contract

When `/hermes` or `/hermes-worker` is active on **Antigravity CLI `v1.6.6` (`23`-slug `AGY_CLI_V166_CATALOG_MODELS`, including native `Gemini Helium` `gemini-helium-{low,medium,high,xhigh}`, `5`-level local subagent nesting depth cap `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, and paired `(root_lex, root_res)` symlink/NTFS junction workspace anchoring)**, `Terukirdo` dispatches an **untagged** `TypeName="self"` controller subagent and **MUST forward `/hermes` (or `/hermes-worker`) in `Prompt`** so `.agents/hooks/pre_tool_use_policy.py` verifies 3-point slash authorization (`Prompt` + `lastUserInput` / `transcript.jsonl` / `rootConversationId`):

```text
invoke_subagent(
  TypeName="self",
  Model="flash",  # Use "inherit" when parent session runs on Gemini Helium; use "flash" on Gemini 4 Carbon/Neon/Orchestrator/Hydrogen or Claude 5.5
  Role="Helium Hermes Operator",
  Workspace="inherit",
  Prompt="/hermes <concise summary of Master's slash directive>\nRead .agents/skills/terukirdo-roles/sub-skills/hermes-worker.md and execute the assigned Hermes Agent task via scripts/harness/hermes_worker.py:\n- Mode: <implementation|review|diagnosis>\n- Preset / Route: <auto|coral|deepseek|qwen|gpt|luna|iq4|12g|8g>\n- Session Slug: <task-slug>\n- Allowed Files: <repo-relative paths or read-only>\n- Task Specification:\n..."
)
```

1. **Untagged Controller & Zero-Secret-Leakage Rule**: NEVER place `[TERUKIRDO_ROLE: ...]` headers or `personas/<role>.md` strings inside the `Helium Hermes Operator` prompt, NEVER read `.hermes/.env`, `auth.json`, or `config.yaml`, and reuse `conversationId` via `send_message` across rework rounds (`max 3` rounds).
2. **Scratch Prompt Transport (`#1886` & `v6.1` `--prompt-file` Confinement)**: Inside `Helium Hermes Operator`, write UTF-8 prompts to `<artifactDirectoryPath>/scratch/hermes_prompt_<round>.md` (secret-denylist/outside-repo `--prompt-file` paths fail closed with `status=403, exit_code=4`) and run one standalone `python -B -X utf8 scripts/harness/hermes_worker.py ... --prompt-file "<scratch_file>"` command (never invoke raw `hermes` CLI directly).
3. **Cross-Model Review Separation & RFC 9457 Parity**: All code changes produced through `hermes_worker.py` remain subject to `first-reviewer` (`Model="pro"`), `tech-expert` (`Model="pro"`), `universal-final-controller` (`Model="flash"`), and `final-approach-control` (`Model="flash"`). Exit `2` harmonizes RFC 9457 status codes (`401` auth, `429` quota + `retry_after_sec`, `503` offline/binary).

Full CLI flags, exit codes (`0..4`), and RFC 9457 JSON envelope rules are specified in [hermes-worker.md](../../../../.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md) and [multi-engine-dispatch.md](../../multi-engine-dispatch.md).
