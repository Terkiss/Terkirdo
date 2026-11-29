# SPEC-20261129-ZERO-TAX-9-ROLE-SKILL-ENGINE: Terukirdo Zero-Tax 9-Role Skill Engine & `.agents/agents/` Decommission

- **Spec ID**: `SPEC-20261129-ZERO-TAX-9-ROLE-SKILL-ENGINE`
- **Status**: `COMPLETED` (Approved by Master & Verified 90/90 Passing on 2026-11-29 with Major Version Promotion to `Terukirdo_Protocol_v6.0.md`)
- **Date**: 2026-11-29
- **Target Protocol**: `Terukirdo_Protocol_v6.0.md` (Major Promotion from `Terukirdo_Protocol_v5.8.md`, archived to `docs/archive/Terukirdo_Protocol_v5.8.md`)
- **Research Bundle**: `docs/research/20261129_issue1890_zero_tax_engine.md`

---

## 1. Problem Definition

Starting in Antigravity CLI `v1.5.17` (verified empirically on local `agy 1.5.18` and reported on `v1.5.19` in `google-antigravity/antigravity-cli#1890`), any conversation executed by a custom agent defined under `.agents/agents/*`, plugin agents, or `define_subagent` runs with `agentScript=true` and consumes **`4.00x` Gemini 5-hour and weekly quota per token** (`$1.5003 / 5h %p` vs `$6.0011 / 5h %p` on the Default Agent). Furthermore, custom subagents break parent KV prefix cache sharing (`13,223` uncached input tokens vs `2,062` on built-in `self`), resulting in an empirically measured **`5.74x` higher real quota burn (`0.079787%p` vs `0.013912%p` per identical task)** compared to `invoke_subagent(TypeName="self")`.

Because Terukirdo v5.8 previously stored all 9 operational agents (`legion-commander`, `ralph-orchestrator`, `terukirdo-plan`, `agy-worker`, `legion-worker`, `first-reviewer`, `tech-expert`, `universal-final-controller`, `final-approach-control`) under `.agents/agents/*/agent.md`, every Tier 2/3 Ralph Loop and `/agent-legion` Octa-Ralph wave suffered a `4.00x ~ 5.74x` quota penalty across its entire execution subtree.

**Objective**: Completely retire `.agents/agents/*` to archive storage, migrate all 9 operational role templates losslessly into an on-demand progressive-disclosure skill (`.agents/skills/terukirdo-roles/`), execute all 9 roles over the **`1.00x` built-in `TypeName="self"` carrier** with full 3-Tier Cross-Model Separation (`Model="inherit" | "pro" | "flash"`), and enforce Read-Only / Cross-Model / Slash-Command-Only boundaries deterministically in `.agents/hooks/pre_tool_use_policy.py`.

---

## 2. Research & Global Benchmark

Empirical findings from `docs/research/20261129_issue1890_zero_tax_engine.md` establish four verified engineering invariants:

1. **Official Google Guidance (`#1890`)**: Default agent and built-in subagents (`self`, `research`, `browser`, `image-generator`) remain at `1.00x` standard billing; instructions must reside in `AGENTS.md` or workspace skills (`.agents/skills/*`).
2. **Superior KV Prefix Cache Reuse of `TypeName="self"`**: `invoke_subagent(TypeName="self")` shares 100% of the Default Agent's system prompt and tool schema prefix, achieving an `86.8%` Turn-1 KV cache hit (`13,506` cached tokens at `$0.15/1M`) while supporting `Model` (`inherit | pro | flash | flash_lite`), `Role`, and `Workspace` (`inherit | share | branch`).
3. **Deterministic Hook Enforcement over Prompt-Only Restrictions**: Because `TypeName="self"` inherits parent tools, `.agents/hooks/pre_tool_use_policy.py` must inspect the subagent's `transcript.jsonl` (`[TERUKIRDO_ROLE: <role-id>]` header in the initial `USER_INPUT`) to physically `deny` file-mutation tools and mutating shell commands for the 7 Read-Only roles, while also blocking `define_subagent` and any non-built-in `invoke_subagent(TypeName=...)` calls (`4x Tax Shield`).
4. **Issue `#1886` Monitor Escalation Defense**: Single-command execution discipline (preferring standalone commands or Python scripts over chained `&&` / `;` shell pipelines) minimizes `sir_flash_lite` pre-check quota pressure.

---

## 3. Architecture & Conference Decisions

- **확정 결정: 선택지 A 채택 및 `Terukirdo_Protocol_v6.0.md` 메이저 승격 (`.agents/agents/` 완전 퇴역 아카이빙 + Skill 기반 9인 실무 템플릿 신설 + `self` 단일 내장 캐리어 + Hook 물리 권한 잠금)**:
  1. **Major Protocol Promotion (`v5.8 -> v6.0`) & `.agents/agents/` Decommission**:
     - Archive `Terukirdo_Protocol_v5.8.md` to `docs/archive/Terukirdo_Protocol_v5.8.md` and establish `Terukirdo_Protocol_v6.0.md` as the active root constitutional SSOT.
     - Relocate all 9 files from `.agents/agents/<role>/agent.md` to `docs/archive/legacy-custom-agents-v58/<role>/agent.md` and document both retirements in `docs/archive/README.md` and `agents/README.md`.
     - Remove `.agents/agents/` from the repository root and add `".agents/agents"` to `KNOWN_LEGACY_PATHS` in `scripts/harness/sync_harness.py` so `update_harness.bat` purges legacy `.agents/agents/` directories and stale `Terukirdo_Protocol_v5.8.md` root files from downstream projects.
  2. **20th Harness Skill: `.agents/skills/terukirdo-roles/` (연산 에이전트 9인의 실무 템플릿)**:
     - Create `.agents/skills/terukirdo-roles/SKILL.md` defining the `[TERUKIRDO_ROLE: <role-id>]` dispatch contract and single-hop Tier 2 optimization (where Default Agent `Terukirdo` may act directly as `Ralph Orchestrator` for single-partition tasks, reserving spawned `ralph-orchestrator` `self` instances for multi-partition `/agent-legion` Octa-Ralph waves or explicit context isolation).
     - Create 9 practical persona templates at `.agents/skills/terukirdo-roles/personas/<role-id>.md` preserving 100% of Dual-Brain invariants (`No Finding Quota`, `4-Element Defect Contract`, `Subagent Handle Reuse` via `send_message`, `Peer Tactical Radio` via `legion_radio.py`, `Baseline Test Integrity`, `Evidence Scope Isolation`, verdict enums, and `#1886` single-command discipline).
  3. **4-Layer Runtime Shield in `.agents/hooks.json` & `.agents/hooks/pre_tool_use_policy.py`**:
     - **Layer A (`define_subagent` Hard-Deny)**: Add `define_subagent` to `.agents/hooks.json` `PreToolUse` matcher and unconditionally return `decision: "deny"`.
     - **Layer B (`invoke_subagent` 4x Tax Shield & Cross-Model Gate)**: Deny any `TypeName` outside `BUILTIN_SUBAGENT_TYPES = {"self", "research", "browser", "image-generator"}`. When `[TERUKIRDO_ROLE: <role-id>]` is present in `Prompt`:
       - Reject unknown `role-id` values outside the 9 canonical roles.
       - Enforce exact `Model` tier alignment against `EXPECTED_AGENT_MODELS[role_id]` (`inherit` for Spine/Workers where omitted `Model` defaults to `"inherit"`, `pro` for `terukirdo-plan`/`first-reviewer`/`tech-expert`, `flash` for `universal-final-controller`/`final-approach-control`).
       - Enforce the 3-way `/agent-legion` or `/legion` Slash-Command-Only check (`Prompt`, `lastUserInput`, and `transcript.jsonl` latest `USER_INPUT`) whenever `role-id == "legion-commander"` or `Role` normalizes to `"legion commander"`.
     - **Layer C (Subagent Transcript Read-Only Lock)**: Extract `[TERUKIRDO_ROLE: <role-id>]` from the first `USER_INPUT` of `transcript.jsonl`. When the active conversation belongs to one of the 7 Read-Only roles (`legion-commander`, `ralph-orchestrator`, `terukirdo-plan`, `first-reviewer`, `tech-expert`, `universal-final-controller`, `final-approach-control`), unconditionally `deny` all `FILE_WRITE_TOOLS` and mutating shell commands (`git commit`, `git push`, `git merge`, `git rebase`, `git switch`, `git checkout`, `rm`, `remove-item`, `Set-Content`, `Out-File`, `Add-Content`).
  4. **Validator & Test Suite Synchronization**:
     - Upgrade `scripts/harness/validate_harness.py` to fail if `.agents/agents/` exists, validate all 9 `personas/<role-id>.md` frontmatter and operational contracts, and require `define_subagent` in `.agents/hooks.json` `PreToolUse` matchers.
     - Update affected harness test files and add `tests/harness/test_zero_tax_9_role_engine.py`.

---

## 4. Boundaries (Scope)

### Allowed Scope
- Archive & Decommission: `.agents/agents/**` (delete after archiving), `Terukirdo_Protocol_v5.8.md` (move to `docs/archive/Terukirdo_Protocol_v5.8.md`), `docs/archive/legacy-custom-agents-v58/**`, `docs/archive/README.md`, `agents/README.md`
- New 9-Role Skill Suite: `.agents/skills/terukirdo-roles/SKILL.md`, `.agents/skills/terukirdo-roles/personas/*.md`
- Hooks & Rules: `.agents/hooks.json`, `.agents/hooks/pre_tool_use_policy.py`, `.agents/rules/safety.md`
- Harness Validator & Sync Engine: `scripts/harness/validate_harness.py`, `scripts/harness/sync_harness.py`, `update_harness.bat`
- Core SSOT, Skills & Docs: `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/harness/event-map.md`, `reference/ai-performance-cards.md`, `reference/cross-ai-collaboration-guide.md`, `.agents/skills/agent-legion/SKILL.md`, `.agents/skills/cluedoc/SKILL.md`, `.agents/skills/multi-agent-conference/SKILL.md`, `.agents/skills/ultimate-make/SKILL.md`, `.agents/skills/self-evolution/SKILL.md`
- Spec, Research & Tests: `docs/research/20261129_issue1890_zero_tax_engine.md`, `docs/specs/20261129_zero_tax_9_role_skill_engine.spec.md`, `tests/harness/test_agent_discovery.py`, `tests/harness/test_pre_tool_hook.py`, `tests/harness/test_skill_indexer.py`, `tests/harness/test_skills_integrity.py`, `tests/harness/test_cli_v157_alignment.py`, `tests/harness/test_cli_v1512_neon_alignment.py`, `tests/harness/test_cli_v1516_v58_alignment.py`, `tests/harness/test_update_harness.py`, `tests/harness/test_zero_tax_9_role_engine.py`

### Out-of-Scope / Forbidden
- Modifying `.terkirdo_pre_cache.md` or `.git/` internals
- Weakening `run_workflow` permanent `deny`, `swarm` dual-anchor lock, `hermes_disasm.py` / `hermes_guest.py` sandboxes, or `stop_quality_gate.py`
- Executing `git commit` or `git push` without separate explicit Master approval after Final Approach Control

---

## 5. Data & Deterministic State Machine

### 5.1 9-Role Persona Metadata & Runtime Enforcement Matrix

| Role ID (`role_id`) | Persona Template Path | Built-in Carrier (`TypeName`) | Required `Model` Tier | Access Mode (`access_mode`) | Slash-Only (`slash_only`) | Runtime Hook Write / Mutating-Shell Policy |
|---|---|---|---|---|---|---|
| `legion-commander` | `.agents/skills/terukirdo-roles/personas/legion-commander.md` | `self` | `inherit` | `read_only` | `true` (`/agent-legion`, `/legion`) | `FILE_WRITE_TOOLS` = `DENY`; Mutating shell = `DENY`; `legion_radio.py` = `ALLOW` |
| `ralph-orchestrator` | `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md` | `self` | `inherit` | `read_only` | `false` | `FILE_WRITE_TOOLS` = `DENY`; Mutating shell = `DENY`; `legion_radio.py` = `ALLOW` |
| `terukirdo-plan` | `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md` | `self` | `pro` | `read_only` | `false` | `FILE_WRITE_TOOLS` = `DENY`; Mutating shell = `DENY` |
| `agy-worker` | `.agents/skills/terukirdo-roles/personas/agy-worker.md` | `self` | `inherit` | `write` | `false` | `FILE_WRITE_TOOLS` = `ALLOW` (within `workspacePaths` containment) |
| `legion-worker` | `.agents/skills/terukirdo-roles/personas/legion-worker.md` | `self` | `inherit` | `write` | `false` | `FILE_WRITE_TOOLS` = `ALLOW` (within disjoint partition & `workspacePaths`) |
| `first-reviewer` | `.agents/skills/terukirdo-roles/personas/first-reviewer.md` | `self` | `pro` | `read_only` | `false` | `FILE_WRITE_TOOLS` = `DENY`; Mutating shell = `DENY` |
| `tech-expert` | `.agents/skills/terukirdo-roles/personas/tech-expert.md` | `self` | `pro` | `read_only` | `false` | `FILE_WRITE_TOOLS` = `DENY`; Mutating shell = `DENY` |
| `universal-final-controller` | `.agents/skills/terukirdo-roles/personas/universal-final-controller.md` | `self` | `flash` | `read_only` | `false` | `FILE_WRITE_TOOLS` = `DENY`; Mutating shell = `DENY`; Build/Test = `ALLOW` |
| `final-approach-control` | `.agents/skills/terukirdo-roles/personas/final-approach-control.md` | `self` | `flash` | `read_only` | `false` | `FILE_WRITE_TOOLS` = `DENY`; Mutating shell = `DENY`; Read-only `git` = `ALLOW` |

### 5.2 Deterministic `PreToolUse` State Transitions (`pre_tool_use_policy.py`)

| Incoming Tool Call | Guard Condition | Deterministic Decision |
|---|---|---|
| `define_subagent` | Any arguments or session mode | `deny` (`4x Custom-Agent Quota Tax Shield`) |
| `invoke_subagent` | `TypeName` not in `{"self", "research", "browser", "image-generator"}` | `deny` (`4x Custom-Agent Quota Tax Shield`; includes `Slash-Command-Only` tag if `legion-commander` lacked slash trigger) |
| `invoke_subagent` | `[TERUKIRDO_ROLE: <role>]` has unknown `<role>` or mismatched `Model` tier vs `EXPECTED_AGENT_MODELS[<role>]` | `deny` (`Role Contract / Cross-Model Separation Violation`) |
| `invoke_subagent` | `role == "legion-commander"` (via `[TERUKIRDO_ROLE: legion-commander]` or `Role == "Legion Commander"`) without `/agent-legion` or `/legion` in `Prompt`, `lastUserInput`, and latest `USER_INPUT` | `deny` (`Slash-Command-Only Policy Violation`) |
| `invoke_subagent` | `TypeName == "self"` with valid `[TERUKIRDO_ROLE: <role>]`, matching `Model` tier, and satisfied slash gate | `allow` |
| `FILE_WRITE_TOOLS` | Subagent `transcript.jsonl` first `USER_INPUT` contains `[TERUKIRDO_ROLE: <r>]` where `<r>` is in `READ_ONLY_ROLES` | `deny` (`Read-Only Role Boundary Violation`) |
| `run_command` | Subagent `transcript.jsonl` first `USER_INPUT` contains `[TERUKIRDO_ROLE: <r>]` in `READ_ONLY_ROLES` AND command matches mutating shell/git pattern | `deny` (`Read-Only Role Shell Mutation Violation`) |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-1 (`.agents/agents/` Complete Retirement & Archival)**:
   - **Given** the repository root at `d:\Project\codex-flutter\newAntigravity`,
   - **When** `python -X utf8 scripts/harness/validate_harness.py --strict` executes,
   - **Then** `.agents/agents` does not exist, all 9 legacy `agent.md` files exist under `docs/archive/legacy-custom-agents-v58/<role>/agent.md`, and `validate_harness.py --strict` exits with code `0`.

2. **AC-2 (9-Role Practical Persona Templates & 20-Skill Integrity)**:
   - **Given** `.agents/skills/terukirdo-roles/SKILL.md` and `.agents/skills/terukirdo-roles/personas/<role>.md` for all 9 roles,
   - **When** `validate_harness.py --strict` and `tests/harness/test_skills_integrity.py` execute,
   - **Then** all 20 skills pass UTF-8 no-BOM, frontmatter schema, relative link resolution, even code fences, Dual-Brain contracts (`4-Element Defect Contract`, `No Finding Quota`, `Subagent Handle Reuse`, `Baseline Test Integrity`), and zero forbidden patterns with exit code `0`.

3. **AC-3 (`4x` Custom-Agent Tax Shield on `invoke_subagent` & `define_subagent`)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py` and `.agents/hooks.json`,
   - **When** a tool call invokes `define_subagent` or `invoke_subagent` with `TypeName` set to `"agy-worker"`, `"legion-commander"`, or any non-built-in identifier,
   - **Then** `pre_tool_use_policy.py` returns `{"decision": "deny"}` with an explicit `#1890` 4x quota shield reason.

4. **AC-4 (Cross-Model Tier Enforcement & Legion Slash-Command-Only Gate on `TypeName="self"`)**:
   - **Given** `invoke_subagent(TypeName="self", ...)` carrying `[TERUKIRDO_ROLE: <role>]` in `Prompt`,
   - **When** `first-reviewer` or `tech-expert` is invoked with `Model="inherit"` (mismatching `"pro"`), OR `legion-commander` is invoked without `/agent-legion` or `/legion` in `Prompt`, `lastUserInput`, and latest `USER_INPUT`,
   - **Then** `pre_tool_use_policy.py` returns `{"decision": "deny"}`; and when invoked with matching `Model` tier and valid slash command, returns `{"decision": "allow"}`.

5. **AC-5 (Runtime Read-Only Transcript Lock for 7 Read-Only Roles)**:
   - **Given** a subagent `transcript.jsonl` whose initial `USER_INPUT` contains `[TERUKIRDO_ROLE: first-reviewer]` (or any of the 7 `READ_ONLY_ROLES`),
   - **When** that subagent attempts `write_file`, `edit_file`, `notebook_edit`, or mutating shell commands (`git commit`, `Set-Content`, `rm file.py`),
   - **Then** `pre_tool_use_policy.py` returns `{"decision": "deny"}`, whereas `legion_radio.py`, `pytest`, `git status`, and `write_file` inside `[TERUKIRDO_ROLE: agy-worker]` return `{"decision": "allow"}`.

6. **AC-6 (Downstream Project `.agents/agents/` Auto-Purge via `sync_harness.py`)**:
   - **Given** a downstream target project containing stale `.agents/agents/<role>/agent.md` files,
   - **When** `sync_harness.py` or `update_harness.bat` synchronizes from the master template,
   - **Then** `.agents/agents/` is completely purged from the target project, `.agents/skills/terukirdo-roles/` is installed, and target project state (`.agents/state/*`, `MEMORY.md`, `README.md`, `docs/specs/*`) remains intact.

7. **AC-7 (Live `agy plugin validate --strict --json` & Full Test Suite Pass)**:
   - **Given** the updated harness packaged into a temporary plugin fixture (`rules`, `hooks`, `hooks.json`, and 20 `skills` with `0` custom `agents`),
   - **When** `agy plugin validate --strict --json` and `python -m unittest discover -s tests/harness -p "test_*.py"` execute,
   - **Then** `agy plugin validate --strict --json` reports `0` errors, `0` warnings, `agents == 0`, `skills == 20`, `hooks == 3`, `rules == 4`, and 100% of unit tests exit with code `0`.

---

## 7. Execution Cards

### Card 1 — Archive `.agents/agents/` & Build `.agents/skills/terukirdo-roles/` (9 Practical Templates)
- **`target_skill`**: `implement-feature`
- **`allowed_files`**:
  - `docs/archive/legacy-custom-agents-v58/**`
  - `docs/archive/README.md`
  - `agents/README.md`
  - `.agents/agents/**` (archive then delete)
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/personas/*.md`
- **Verification**: All 9 persona files created with lossless Dual-Brain & Tactical Radio contracts; `.agents/agents/` removed.

### Card 2 — Upgrade `PreToolUse` Hook, Validator, and Sync Purger
- **`target_skill`**: `implement-feature`
- **`allowed_files`**:
  - `.agents/hooks.json`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/rules/safety.md`
  - `scripts/harness/validate_harness.py`
  - `scripts/harness/sync_harness.py`
  - `update_harness.bat`
  - `.agents/skills/self-evolution/scripts/skill_indexer.py` (re-index 20 skills if index invoked)
- **Verification**: `python -X utf8 scripts/harness/validate_harness.py --strict` exits `0`.

### Card 3 — Promote `Terukirdo_Protocol_v6.0.md` & Synchronize SSOT, Skills, and Reference Docs
- **`target_skill`**: `implement-feature`
- **`allowed_files`**:
  - `Terukirdo_Protocol_v6.0.md`
  - `Terukirdo_Protocol_v5.8.md` (archived to `docs/archive/Terukirdo_Protocol_v5.8.md`)
  - `AGENTS.md`
  - `README.md`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/harness/event-map.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/cluedoc/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/self-evolution/SKILL.md`
- **Verification**: Root `Terukirdo_Protocol_v6.0.md` active, `Terukirdo_Protocol_v5.8.md` archived, zero dangling active references to `.agents/agents/` as active runtime path, zero forbidden skill patterns.

### Card 4 — Upgrade Harness Test Suite & Execute Full Verification
- **`target_skill`**: `verify-change`
- **`allowed_files`**:
  - `tests/harness/test_agent_discovery.py`
  - `tests/harness/test_pre_tool_hook.py`
  - `tests/harness/test_skill_indexer.py`
  - `tests/harness/test_skills_integrity.py`
  - `tests/harness/test_cli_v157_alignment.py`
  - `tests/harness/test_cli_v1512_neon_alignment.py`
  - `tests/harness/test_cli_v1516_v58_alignment.py`
  - `tests/harness/test_update_harness.py`
  - `tests/harness/test_zero_tax_9_role_engine.py`
- **Verification**: `python -X utf8 -m unittest discover -s tests/harness -p "test_*.py" -v` and `python -X utf8 scripts/harness/validate_harness.py --strict` pass with exit code `0`.
