---
name: codex
description: >-
  STRICT SLASH-COMMAND ONLY (/codex or /codex-worker). Spawns the Zero-Tax TypeName="self" Helium Codex Operator (Model="inherit" on Gemini Helium, Model="flash" on non-Helium sessions) to drive heterologous OpenAI GPT workers non-interactively via scripts/harness/codex_worker.py (exec, resume, review). NEVER trigger via natural language conversation.
---

# `/codex` — Helium-Controlled OpenAI Codex GPT Worker Slash Skill

> **STRICT SLASH-COMMAND-ONLY TRIGGER INVARIANT (`Terukirdo v6.1`)**:
> This workflow is physically locked by `.agents/hooks/pre_tool_use_policy.py` (`CODEX_SLASH_TRIGGER_PATTERN`). It MUST NEVER be activated via natural-language conversation. It may ONLY execute when Master explicitly enters **`/codex`** (primary slash command) or **`/codex-worker`** (alias) — except strictly bounded zero-egress read-only `codex_worker.py review` / `scripts/harness/multi_engine_review.py review|status` invocations by local-transcript-bound `CROSS_REVIEW_EXEMPT_ROLES` (`first-reviewer`, `tech-expert`). If Master requests Codex GPT execution in natural language without `/codex` or `/codex-worker`, do NOT spawn `Helium Codex Operator` or run `codex_worker.py exec|resume|review`; politely guide Master to enter `"/codex <지시사항>"`.

---

## 1. Slash Invocation Modes

- **Scoped Implementation & Rework (`/codex <task>`)**:
  Delegates scoped file edits (`--sandbox workspace-write --allowed-file <repo-relative-path> ...`) and up to 3 warm rework rounds (`exec --session <slug>` -> `resume --session <slug>`).
- **Heterologous Adversarial Code Review (`/codex review [--uncommitted | --base <branch> | --commit <sha>]`)**:
  Runs read-only Git diff review (`codex_worker.py review ...`) or OpenAI Structured Outputs 4-element review (`codex_worker.py exec --sandbox read-only --ephemeral --output-schema .agents/schemas/codex_review_verdict.schema.json`).
- **Read-Only Root-Cause Diagnosis (`/codex diagnose <question>`)**:
  Runs ephemeral zero-mutation analysis (`codex_worker.py exec --sandbox read-only --ephemeral`).

---

## 2. Mandatory 2-Tier `Helium Codex Operator` Dispatch Contract

When `/codex` or `/codex-worker` is active on **Antigravity CLI `v1.6.6` (`23`-slug `AGY_CLI_V166_CATALOG_MODELS`, including native `Gemini Helium` `gemini-helium-{low,medium,high,xhigh}`, `5`-level local subagent nesting depth cap `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, and paired `(root_lex, root_res)` symlink/NTFS junction workspace anchoring)**, `Terukirdo` dispatches an **untagged** `TypeName="self"` controller subagent and **MUST forward `/codex` (or `/codex-worker`) in `Prompt`** so `.agents/hooks/pre_tool_use_policy.py` verifies 3-point slash authorization (`Prompt` + `lastUserInput` / `transcript.jsonl` / `rootConversationId`):

```text
invoke_subagent(
  TypeName="self",
  Model="flash",  # Use "inherit" when parent session runs on Gemini Helium; use "flash" on Gemini 4 Carbon/Neon/Orchestrator/Hydrogen or Claude 5.5
  Role="Helium Codex Operator",
  Workspace="inherit",
  Prompt="/codex <concise summary of Master's slash directive>\nRead .agents/skills/terukirdo-roles/sub-skills/codex-worker.md and execute the assigned Codex GPT task via scripts/harness/codex_worker.py:\n- Mode: <implementation|review|diagnosis>\n- Session Slug: <task-slug>\n- Allowed Files: <repo-relative paths or read-only>\n- Task Specification:\n..."
)
```

1. **Untagged Controller Rule**: NEVER place `[TERUKIRDO_ROLE: ...]` headers or `personas/<role>.md` strings inside the `Helium Codex Operator` prompt, and reuse the returned `conversationId` via `send_message` across rework rounds (`max 3` rounds).
2. **Scratch Prompt Transport (`#1886` & `v6.1` `--prompt-file` Confinement)**: Inside `Helium Codex Operator`, write prompts to `<artifactDirectoryPath>/scratch/codex_prompt_<round>.md` (secret-denylist/outside-repo `--prompt-file` paths fail closed with `status=403, exit_code=4`) and run one standalone `python -B -X utf8 scripts/harness/codex_worker.py ... --prompt-file "<scratch_file>"` command (never invoke raw `codex` CLI directly).
3. **Cross-Model Review Separation**: All code changes produced through `codex_worker.py` remain subject to `first-reviewer` (`Model="pro"`), `tech-expert` (`Model="pro"`), `universal-final-controller` (`Model="flash"`), and `final-approach-control` (`Model="flash"`).

Full CLI flags, exit codes (`0..4`), and RFC 9457 JSON envelope rules are specified in [codex-worker.md](../../../../.agents/skills/terukirdo-roles/sub-skills/codex-worker.md) and [multi-engine-dispatch.md](../../multi-engine-dispatch.md).
