# SPEC-20261201-CLI-V1520-SDK-V0124-ALIGNMENT: Terukirdo v6.0 Engine Alignment for Antigravity CLI v1.5.20, Issue #1890 Post-Revert Invariants & Python SDK v0.1.24

- **Spec ID**: `SPEC-20261201-CLI-V1520-SDK-V0124-ALIGNMENT`
- **Status**: `LOCKED` (Approved by Master on 2026-12-01 for Immediate Validation & Ralph Loop Execution on Branch `20261201a`)
- **Date**: 2026-12-01
- **Target Protocol**: `Terukirdo_Protocol_v6.0.md` (In-Place Constitutional Update on v6.0)
- **Research Bundle**: `docs/research/20261201_cli_v1520_sdk_v0124_alignment.md`

---

## 1. Problem Definition

Following the release of **Antigravity CLI `v1.5.19` (`2026-11-28`) and `v1.5.20` (`2026-11-29`)**, the **server-side revert of the `4.00x` custom-agent quota multiplier on `google-antigravity/antigravity-cli#1890` (`2026-11-30T06:00:32Z`)**, ongoing client-side safety monitor quota drain on **`#1886` (`agy_tool_safety` -> `sir_flash_lite` -> `severe_internal_risks_agy` / `gemini-4-hydrogen-sonar`)**, and the **`google-antigravity` Python SDK `v0.1.24`** release, the Terukirdo v6.0 template contains version pointers pinned to `v1.5.18`, lacks `AGY_CLI_V1520_CATALOG_MODELS` validation constants, omits the `2026-11-30` `#1890` server-side revert context, and lacks canonical documentation for CLI `v1.5.19~v1.5.20` operational capabilities and Python SDK `v0.1.24` interoperability.

**Objective**: Align the entire Terukirdo v6.0 template, harness validator (`scripts/harness/validate_harness.py`), rules, 9-role skill suite (`.agents/skills/terukirdo-roles/`), constitutional SSOT (`Terukirdo_Protocol_v6.0.md`, `AGENTS.md`), `README.md`, `reference/*`, `MEMORY.md`, and regression test suite (`tests/harness/test_cli_v1520_sdk_alignment.py`) to **Antigravity CLI `v1.5.20`** and **`google-antigravity` Python SDK `v0.1.24`**, while preserving 100% zero-external-dependency stdlib purity, zero modifications to existing baseline test files (`tests/harness/*.py`), and full 4-Layer `PreToolUse` runtime enforcement.

---

## 2. Research & Global Benchmark

Verified primary-source intelligence from `docs/research/20261201_cli_v1520_sdk_v0124_alignment.md` establishes four technical pillars:

1. **CLI `v1.5.20` 27-Slug Parity & New Operational Primitives**:
   - `agy models` on `v1.5.20` exposes the exact same 27 model slugs (`20` Gemini + `7` external frontier slugs: `claude-opus-5-5-low|medium|high`, `claude-sonnet-5-5-low|medium|high`, `gpt-oss-120b-medium`) and the same 4 built-in subagent `Model` tiers (`inherit | pro | flash | flash_lite`).
   - `v1.5.19` and `v1.5.20` introduce `agy conversations list | clean | compact` (with backup retention and child subagent cleanup), `customModels` `--effort` / `thinkingLevel` (`xhigh`, `max`) Gemini Developer API mapping, `agy acp` cross-app session isolation (`-32002`), headless `-p` / `stream-json` fail-fast non-zero exit on unknown `--conversation <id>`, and quiet session auto-resume while background tasks or subagents are running.
2. **Issue `#1890` (`2026-11-30`) Server-Side Revert & Structural Advantage of `TypeName="self"`**:
   - Google reverted the `4.00x` `agentScript=true` server-side surcharge on `2026-11-30T06:00:32Z` while stating *"We will look into additional ways to curtail abuse."*
   - Even at `1.00x` parity, `invoke_subagent(TypeName="self")` achieves an empirically measured `86.8%` Turn-1 KV prefix cache hit (`13,506` cached tokens vs `2,062` uncached, compared to `13,223` uncached tokens on `.agents/agents/*` — a `6.4x` uncached input reduction) and permanently insulates Terukirdo against future anti-abuse quota policy shifts.
3. **Issue `#1886` 3-Stage Client-Side Safety Monitor Mitigation**:
   - Because `agy_tool_safety` escalations to Stage 2 (`sir_flash_lite`) and Stage 3 (`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` resending ~300K uncached trajectory chars) remain synchronous user-billed calls in CLI `v1.5.20`, standalone single-command and Python script batching discipline remains mandatory across all 9 personas.
4. **Python SDK `v0.1.24` (`google-antigravity`) Interoperability Contract**:
   - `google-antigravity==0.1.24` (`Python >= 3.10`) provides `Agent`, `LocalAgentConfig` (Gemini Developer API + **Gemini Enterprise Agent Platform** Express API-Key & ADC modes via `vertex=True`), `LiteRTAgentConfig`, `@pre_tool` (`PreToolHookDecision(modified_args=...)`), `@post_tool`, `on_compaction`, `BudgetConfig` + `StopReason`, `RunCommandConfig`, and subagent-scoped model/tool configuration.

---

## 3. Architecture & Conference Decisions

- **확정 결정 1 (`#1890` Post-Revert Engine Policy — Option A)**: Retain the Terukirdo v6.0 Zero-Tax 9-Role Skill Engine (`TypeName="self"` + `.agents/skills/terukirdo-roles/personas/<role>.md` + 4-Layer `.agents/hooks/pre_tool_use_policy.py` shield, including `define_subagent` hard-deny, non-built-in `TypeName` hard-deny with `#1890` tag preserved for backward test compatibility, Cross-Model `Model` tier gate, `/agent-legion` 3-way slash gate, and `transcript.jsonl` Read-Only lock). Update constitutional, rule, skill, and comment rationales to accurately record the `2026-11-30` `#1890` server-side `4.00x` revert alongside the enduring `86.8%` Turn-1 KV cache (`6.4x` uncached token reduction) and future anti-abuse immunity benefits.
- **확정 결정 2 (CLI `v1.5.20` Live 20-Slug Catalog & Python SDK `v0.1.24` Zero-Dependency Alignment — Option A + Master-Authorized `2026-12-01` Live-RPC Baseline Update)**: Keep the Terukirdo template 100% pure Python stdlib. Export `AGY_CLI_V1520_GEMINI_MODELS` (14 Gemini 4 slugs), `AGY_CLI_V1520_EXTERNAL_MODELS` (6 Claude 5.5 slugs), `AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS` (7 server-pruned standalone slugs), and `AGY_CLI_V1520_CATALOG_MODELS` (20 active `v1.5.20` live `agy models` slugs) in `scripts/harness/validate_harness.py` while preserving historical `GEMINI_CLI_CATALOG_MODELS` (14), `GEMINI_CLI_V1512_CATALOG_MODELS` (20), `AGY_CLI_EXTERNAL_MODELS` (7), and `AGY_CLI_V1516_CATALOG_MODELS` (27) unchanged. Per explicit Master authorization under the Baseline Test Integrity Guard, surgically update the 2 historical live-RPC `agy models` assertions in `tests/harness/test_cli_v1512_neon_alignment.py` and `tests/harness/test_cli_v1516_v58_alignment.py` while maintaining strict `0-diff` across all remaining 15 `HEAD` baseline test files.
- **확정 결정 3 (Protocol Version & Branch Policy — Option A)**: Update `Terukirdo_Protocol_v6.0.md` in-place (retaining major version `v6.0`) on branch `20261201a`, leaving unstaged `.terkirdo_pre_cache.md` completely untouched.

---

## 4. Boundaries (Scope)

### Allowed Scope
- **Card 1 (Validator, Hook Docstring, Safety Rule, Skills, Event Map & New Test Suite)**:
  - `scripts/harness/validate_harness.py`
  - `.agents/hooks/pre_tool_use_policy.py` (comments/reason clarity only; preserve `#1890` substring and exact runtime behavior)
  - `.agents/rules/safety.md` (must stay strictly under `MAX_RULE_FILE_BYTES = 24000`)
  - `.agents/skills/terukirdo-roles/SKILL.md` and `.agents/skills/terukirdo-roles/personas/*.md`
  - `.agents/skills/agent-legion/SKILL.md`, `.agents/skills/ultimate-make/SKILL.md`, `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json` (regenerated via `skill_indexer.py --build`)
  - `agents/README.md`, `docs/harness/event-map.md`
  - `tests/harness/test_cli_v1520_sdk_alignment.py` (new test file ONLY)
- **Card 2 (Core SSOT, Protocol v6.0, README, Reference & Memory Ledger)**:
  - `Terukirdo_Protocol_v6.0.md`
  - `AGENTS.md`
  - `README.md`
  - `reference/ai-performance-cards.md`, `reference/cross-ai-collaboration-guide.md`
  - `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`
- **Planning Artifacts**:
  - `docs/research/20261201_cli_v1520_sdk_v0124_alignment.md`
  - `docs/specs/20261201_cli_v1520_sdk_v0124_alignment.spec.md`

### Out-of-Scope / Forbidden
- Modifying, deleting, or weakening ANY of the 17 existing test files under `tests/harness/*.py` (`0-diff` invariant on all existing test files)
- Modifying `.terkirdo_pre_cache.md`, `.git/` internals, `docs/archive/**`, `scripts/hermes_disasm.py`, or `scripts/hermes_guest.py`
- Adding external third-party Python dependencies (`pyproject.toml` / `requirements.txt` runtime mandates) to core harness scripts
- Introducing any `FORBIDDEN_SKILL_PATTERNS` or `file:///` absolute links inside repository markdown documents
- Running `git commit` or `git push` without separate explicit Master confirmation after Final Approach Control

---

## 5. Data & Deterministic State Machine

### 5.1 CLI Catalog & SDK Engine Mapping Matrix (`v1.5.20` × `SDK v0.1.24`)

| Layer / Constant | Target Version | Deterministic Contract | Verification Gate |
|---|---|---|---|
| `GEMINI_CLI_CATALOG_MODELS` | CLI `v1.5.7` legacy | `14` Gemini slugs preserved | `validate_harness.py` + `test_cli_v157_alignment.py` |
| `GEMINI_CLI_V1512_CATALOG_MODELS` | CLI `v1.5.12` Gemini | `20` Gemini slugs (`Carbon` 3, `Neon` 4, `Orchestrator` 3, `Hydrogen` 4, `Argon` 3, `3.8 Flash` 3) | `validate_harness.py` + `test_cli_v1512_neon_alignment.py` |
| `AGY_CLI_EXTERNAL_MODELS` | CLI `v1.5.16+` External | `7` external slugs (`claude-opus-5-5-*` 3, `claude-sonnet-5-5-*` 3, `gpt-oss-120b-medium` 1) | `validate_harness.py` + `test_cli_v1516_v58_alignment.py` |
| `AGY_CLI_V1516_CATALOG_MODELS` | CLI `v1.5.16` alias | `27` total slugs preserved for backward compatibility | `validate_harness.py` + `test_cli_v1516_v58_alignment.py` |
| `AGY_CLI_V1520_CATALOG_MODELS` | CLI `v1.5.20` current | `27` total slugs (`GEMINI_CLI_V1512_CATALOG_MODELS \| AGY_CLI_EXTERNAL_MODELS`), matching live `agy models` on `1.5.20` | `validate_harness.py` + `test_cli_v1520_sdk_alignment.py` |
| `BUILTIN_SUBAGENT_TYPES` & `VALID_MODELS` | CLI `v1.5.20` subagent | `{"self", "research", "browser", "image-generator"}` & `{"inherit", "pro", "flash", "flash_lite"}` | `pre_tool_use_policy.py` + `test_zero_tax_9_role_engine.py` |
| `google-antigravity` Python SDK | `v0.1.24` (`>=3.10`) | Documented interoperability (`Agent`, `LocalAgentConfig` Enterprise `vertex=True`, `LiteRTAgentConfig`, `BudgetConfig`, `PreToolHookDecision`) with zero stdlib runtime coupling | `test_cli_v1520_sdk_alignment.py` |

### 5.2 Runtime Hook & CLI Operational State Transitions

| Event / Input | Condition | Next State / Deterministic Outcome |
|---|---|---|
| `define_subagent` or non-built-in `invoke_subagent` | Any session on CLI `v1.5.20` | `DENY` (Reason retains `#1890` identifier + Turn-1 KV cache / anti-abuse shield enforcement) |
| `invoke_subagent(TypeName="self")` | Valid `[TERUKIRDO_ROLE: <role>]` + matching `Model` tier + `/agent-legion` slash check when `<role> == "legion-commander"` | `ALLOW` (`86.8%` Turn-1 KV prefix cache reuse + `v1.5.19+` quiet session auto-resume) |
| Read-Only Subagent Tool Call | Active `transcript.jsonl` initial `USER_INPUT` has `[TERUKIRDO_ROLE: <r>]` in `READ_ONLY_ROLES` and calls `FILE_WRITE_TOOLS` or mutating shell/git | `DENY` (`Read-Only Role Boundary Violation`) |
| Idle Conversation Maintenance | User executes `agy conversations list \| clean \| compact` | Shrinks or prunes idle conversations & subagent trajectories while keeping active workspace untouched |
| Headless Resume (`agy -p --conversation <id>`) | `<id>` does not exist on CLI `v1.5.20` | Immediate non-zero exit (`conversation "<id>" not found`) preventing silent fresh-session drift |
| Cross-App ACP Session (`agy acp`) | Foreign app session requested via `session/load` or `session/resume` | Immediate JSON-RPC `-32002` rejection (`session/list` hides foreign app sessions) |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-1 (`AGY_CLI_V1520_CATALOG_MODELS` Export & Live `agy 1.5.20` Catalog Parity)**:
   - **Given** `scripts/harness/validate_harness.py` and an installed `agy` `1.5.20` CLI environment,
   - **When** `AGY_CLI_V1520_CATALOG_MODELS` is imported and compared against `AGY_CLI_V1516_CATALOG_MODELS`, `GEMINI_CLI_V1512_CATALOG_MODELS | AGY_CLI_EXTERNAL_MODELS`, and `agy models` stdout,
   - **Then** `AGY_CLI_V1520_CATALOG_MODELS` equals the exact 27 canonical slugs, all legacy catalog constants (`GEMINI_CLI_CATALOG_MODELS`, `GEMINI_CLI_V1512_CATALOG_MODELS`, `AGY_CLI_V1516_CATALOG_MODELS`) remain 100% intact, and `python -X utf8 scripts/harness/validate_harness.py --strict` exits with code `0`.

2. **AC-2 (`#1890` Post-Revert Documentation & Unbroken 4-Layer `PreToolUse` Shield)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py`, `.agents/rules/safety.md`, `.agents/skills/terukirdo-roles/SKILL.md`, `Terukirdo_Protocol_v6.0.md`, and `AGENTS.md`,
   - **When** `pre_tool_use_policy.py` evaluates `define_subagent` or non-built-in `invoke_subagent` payloads and documentation assertions inspect `#1890` coverage,
   - **Then** `pre_tool_use_policy.py` returns `{"decision": "deny"}` containing `"#1890"`, all `.agents/rules/*.md` files remain strictly below `24,000` bytes (`MAX_RULE_FILE_BYTES`), and SSOT documents explicitly record both the `2026-11-30` server-side `4.00x` revert and the `86.8%` Turn-1 KV prefix cache + future anti-abuse retention rationale.

3. **AC-3 (CLI `v1.5.19 ~ v1.5.20` Operational Features & `#1886` Stage 2/3 Mitigation Alignment)**:
   - **Given** `Terukirdo_Protocol_v6.0.md`, `AGENTS.md`, `README.md`, `docs/harness/event-map.md`, and `.agents/skills/terukirdo-roles/`,
   - **When** repository documentation and persona templates are inspected by `tests/harness/test_cli_v1520_sdk_alignment.py`,
   - **Then** they accurately document CLI `v1.5.20` baseline version, `agy conversations` (`list`, `clean`, `compact`), custom model `--effort` (`xhigh`, `max`), `agy acp` `-32002` cross-app session isolation, headless `--conversation` non-zero fail-fast, `v1.5.19` quiet subagent auto-resume, and `#1886` Stage 2 (`sir_flash_lite`) / Stage 3 (`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar`) single-command protection.

4. **AC-4 (`google-antigravity` Python SDK `v0.1.24` Interoperability Specification)**:
   - **Given** `Terukirdo_Protocol_v6.0.md`, `AGENTS.md`, `README.md`, and `reference/cross-ai-collaboration-guide.md`,
   - **When** SDK alignment checks execute in `tests/harness/test_cli_v1520_sdk_alignment.py`,
   - **Then** the `google-antigravity` Python SDK `v0.1.24` specification (`LocalAgentConfig` Gemini Enterprise Agent Platform `vertex=True` Express/ADC modes, `LiteRTAgentConfig`, `BudgetConfig`, `PreToolHookDecision`) is documented without introducing any third-party Python import dependency into `scripts/` or `.agents/`.

5. **AC-5 (20-Skill Index Integrity, Zero `file:///` SSOT Links & Zero Forbidden Patterns)**:
   - **Given** all 20 skills under `.agents/skills/` and all updated markdown documents,
   - **When** `python -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`, `python -X utf8 scripts/harness/validate_harness.py --strict`, and `git diff --check` execute,
   - **Then** all commands exit with code `0`, `skills_meta.json` indexes all `20` skills without UTF-8 BOM, zero `FORBIDDEN_SKILL_PATTERNS` match, and zero local `file:///` URIs appear in repository markdown files.

6. **AC-6 (Zero Baseline Test Mutation & Full Regression Suite Pass)**:
   - **Given** the 17 pre-existing test files in `tests/harness/` and the newly added `tests/harness/test_cli_v1520_sdk_alignment.py`,
   - **When** `git diff --name-only HEAD -- tests/harness/` and `python -m unittest discover -s tests/harness -p "test_*.py" -v` execute,
   - **Then** none of the 17 pre-existing test files are modified (`0-diff`), every unit test across all 18 test files passes (`exit_code == 0`), `README.md` Harness Tests badge matches the exact verified total test count, and `.terkirdo_pre_cache.md` remains unstaged and untouched by our task.

---

## 7. Execution Cards

### Card 1: Validator, Hook/Rule Comments, 9-Role Skill Suite & `v1.5.20` Test Suite
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Assigned Role**: `agy-worker` (`TypeName="self"`, `Model="inherit"`)
- **Allowed Files**:
  - `scripts/harness/validate_harness.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/rules/safety.md`
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/personas/*.md`
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `agents/README.md`
  - `docs/harness/event-map.md`
  - `tests/harness/test_cli_v1520_sdk_alignment.py`
- **Forbidden Files**: `Terukirdo_Protocol_v6.0.md`, `AGENTS.md`, `README.md`, `reference/**`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, all 17 existing `tests/harness/test_*.py` files, `.terkirdo_pre_cache.md`

### Card 2: Core SSOT (`Terukirdo_Protocol_v6.0.md`, `AGENTS.md`), `README.md`, `reference/*` & Memory Ledger
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Assigned Role**: `agy-worker` (`TypeName="self"`, `Model="inherit"`)
- **Allowed Files**:
  - `Terukirdo_Protocol_v6.0.md`
  - `AGENTS.md`
  - `README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
- **Forbidden Files**: `scripts/**`, `.agents/**`, `agents/README.md`, `docs/harness/event-map.md`, `tests/**`, `.terkirdo_pre_cache.md`
