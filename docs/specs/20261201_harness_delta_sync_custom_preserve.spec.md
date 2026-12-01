# SPEC-20261201-HARNESS-DELTA-SYNC-CUSTOM-PRESERVE: Manifest-Tracked Differential Template SDK Synchronizer & Downstream Custom Skill/Source Preservation

- **Spec ID**: `SPEC-20261201-HARNESS-DELTA-SYNC-CUSTOM-PRESERVE`
- **Status**: `LOCKED` (Approved by Master on 2026-12-01 for Immediate Validation & Ralph Loop Execution on Branch `20261201a`)
- **Date**: 2026-12-01
- **Target Protocol**: `Terukirdo_Protocol_v6.0.md` (In-Place Constitutional Update on v6.0)
- **Research Bundle**: `docs/research/20261201_harness_delta_sync_custom_preserve.md`

---

## 1. Problem Definition

Downstream projects derived from the Terukirdo template author their own domain-specific custom skills (`.agents/skills/<custom-skill>/**`), custom rules (`.agents/rules/<custom-rule>.md`), custom `.agents/` subsystems (`.agents/mcp/**`, `.agents/memory/**`), custom hook policies in `.agents/hooks.json`, custom routing blocks in `AGENTS.md`, and project-specific source/script/archive files.

Because `scripts/harness/sync_harness.py` previously placed the entire `".agents"` directory and `"docs/archive"` inside `MIRROR_DIRS`, running `update_harness.bat` (`sync_harness.py`) deleted every directory and file inside `target/.agents/` and `target/docs/archive/` that did not exist in the master template — wiping out all downstream custom skills and custom `.agents/` assets on every template SDK update.

**Objective**: Replace monolithic `.agents` mirroring with a **Manifest-Tracked Differential Template SDK Synchronizer (`.agents/state/harness_manifest.json`)** that applies **only** the master template SDK's delta (`added`, `updated`, and verified retired template files), while **100% preserving** downstream projects' unique custom skills, custom rules, custom `.agents/` modules, custom sources/scripts/tests/docs, custom `hooks.json` keys, and `AGENTS.md` `<!-- PROJECT-CUSTOM:START --> ... <!-- PROJECT-CUSTOM:END -->` extension blocks, and indexing all `20 + N` (template + custom) skills cleanly during post-sync verification.

---

## 2. Research & Global Benchmark

Findings from `docs/research/20261201_harness_delta_sync_custom_preserve.md` establish four engineering requirements:

1. **Manifest-Tracked Ownership Separation (`.agents/state/harness_manifest.json`)**:
   - Separate strict internal harness kernel directories (`KERNEL_MIRROR_DIRS`: `.agents/hooks`, `agents`, `scripts/harness`, `scripts/self-evolution`, `tests/harness`, `docs/harness`, `docs/v2_specs`, `reference`) from shared extensible namespaces (`MANIFEST_MANAGED_DIRS`: `.agents/skills`, `.agents/rules`, `docs/archive`).
   - Track SHA-256 hashes of all template-delivered files in `.agents/state/harness_manifest.json` (`schema_version: 1`).
2. **SHA-256 Delta Writes & Local-Edit-Safe Retirement**:
   - Write template-owned files only when missing (`added`) or when SHA-256 differs (`updated`); leave identical files untouched (`unchanged`).
   - When a file present in `previous_manifest["managed_files"]` is removed from a future template SDK version, delete it only if its on-disk SHA-256 still matches `previous_manifest["managed_files"][rel_path]`; if locally modified by the downstream user, preserve it (`preserved`).
   - Purge pre-manifest legacy paths deterministically via `KNOWN_LEGACY_PATHS` (`.agents/agents`, `.agents/skills/flutter-expert`, `.agents/skills/self-evolution/scripts/auto_evolve.py`, `IMPLEMENTATION_PROGRESS.md`, `Documents/Implementation_Plan.md`, `scripts/auto_evolve.py`) and stray non-manifest root files directly at `.agents/<file>` (other than `hooks.json` and `.gitignore`).
3. **Structured Extension Preservation (`AGENTS.md` & `.agents/hooks.json`)**:
   - Non-destructively preserve `<!-- PROJECT-CUSTOM:START --> ... <!-- PROJECT-CUSTOM:END -->` blocks in `target/AGENTS.md` and custom non-template top-level hook keys in `target/.agents/hooks.json`.
4. **Custom Skill Index & Validator Compatibility (`validate_harness.py` & `stop_quality_gate.py`)**:
   - Add `.agents/skills/self-evolution/scripts/index` to `PRESERVED_SUBPATHS` so `--no-verify` never clobbers target skill indices, while `run_verification=True` rebuilds `skills_meta.json` across all `20 + N` skills.
   - Skip virtualenv/dependency directories (`__pycache__`, `.pytest_cache`, `.git`, `.venv`, `venv`, `node_modules`, `site-packages`, `skillopt-engine`) in `validate_skills_directory` so custom skills with local environments pass `validate_harness.py --strict`.
   - Exempt `.agents/state/harness_manifest.json` and `.agents/skills/self-evolution/scripts/index/` in `.agents/hooks/stop_quality_gate.py` so runtime sync metadata never triggers false Turn-End Memory Sync loops in downstream repos lacking `.gitignore` entries.

---

## 3. Architecture & Conference Decisions

- **확정 결정 1 (Manifest Delta Sync & Conflict Policy — Option A)**:
  1. Preserve 100% of downstream unique custom skills (`.agents/skills/<custom-skill>/**`, custom helper files inside skills never owned by the template), unique custom rules (`.agents/rules/<custom>.md`), unique `.agents/` subdirectories (`.agents/mcp/**`, `.agents/memory/**`, `.agents/workflows/**`, `.agents/config/**`, `.agents/state/**`), and unique project sources/scripts/tests/docs (`src/**`, `lib/**`, `scripts/<custom>*`, `tests/<custom>*`, `docs/archive/<custom>*`, `docs/specs/**`, `docs/research/**`, `SEED_ONLY_DIRS`, `README.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`).
  2. Apply SHA-256 delta updates (`added` / `updated` / `unchanged`) to current template SDK files, record all template-managed file hashes in `.agents/state/harness_manifest.json`, preserve `AGENTS.md` `<!-- PROJECT-CUSTOM:START --> ... <!-- PROJECT-CUSTOM:END -->` blocks and `.agents/hooks.json` custom hook keys, and protect locally modified retired template files from deletion when retired from future template versions.
- **확정 결정 2 (Immediate Execution on Branch `20261201a` — Option A)**:
  - Validate this specification via `validate_spec_lock.py` (`exit_code == 0`) and immediately execute the full Tier 2/3 Ralph Loop on branch `20261201a` while maintaining `0-diff` across all 17 `HEAD` baseline test files and leaving `.terkirdo_pre_cache.md` untouched.

---

## 4. Boundaries (Scope)

### Allowed Scope
- **Card 1 (Delta Sync Engine, Validator, Stop Hook, Batch Launcher & Regression Test Suite)**:
  - `scripts/harness/sync_harness.py`
  - `scripts/harness/validate_harness.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `update_harness.bat`
  - `tests/harness/test_cli_v1520_sdk_alignment.py` (update badge assertion to verify dynamic total test count `>= 106` matching `README.md`)
  - `tests/harness/test_delta_sync_custom_preservation.py` (new test suite with exact `8` test methods so total suite = `106` across `19` test files)
- **Card 2 (SSOT, Protocol v6.0, README & Memory Ledger Synchronization)**:
  - `Terukirdo_Protocol_v6.0.md`
  - `AGENTS.md`
  - `README.md`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
- **Planning Artifacts**:
  - `docs/research/20261201_harness_delta_sync_custom_preserve.md`
  - `docs/specs/20261201_harness_delta_sync_custom_preserve.spec.md`

### Out-of-Scope / Forbidden
- Modifying, deleting, or weakening ANY of the 17 `HEAD` baseline test files (`test_agent_discovery.py`, `test_cli_v1512_neon_alignment.py`, `test_cli_v1516_v58_alignment.py`, `test_cli_v157_alignment.py`, `test_contracts.py`, `test_document_references.py`, `test_hermes_guest_trio.py`, `test_hooks_config.py`, `test_legion_radio.py`, `test_partition_validator.py`, `test_post_tool_hook.py`, `test_pre_tool_hook.py`, `test_skill_indexer.py`, `test_skills_integrity.py`, `test_stop_hook.py`, `test_update_harness.py`, `test_zero_tax_9_role_engine.py`)
- Modifying `.agents/hooks/pre_tool_use_policy.py`, `.agents/skills/**`, `.terkirdo_pre_cache.md`, `.git/` internals, or `docs/archive/**`
- Introducing any third-party Python dependencies or local `file:///` URI links inside repository markdown files

---

## 5. Data & Deterministic State Machine

### 5.1 Differential Sync Classification & State Transition Matrix (`sync_harness.py`)

| Target Path Category | Presence in Current Template | Presence in Prior `harness_manifest.json` / `KNOWN_LEGACY_PATHS` | Target Disk State | Deterministic Sync Action & `stats` Bucket |
|---|---|---|---|---|
| Downstream Custom Skill (`.agents/skills/<custom>/**`) | No | No | Exists | **Preserve untouched** (`stats["preserved_custom_skills"]`, indexed in `20 + N` `skills_meta.json`) |
| Downstream Custom Rule / Archive / `.agents/<subdir>` (`.agents/rules/<custom>.md`, `.agents/mcp/**`, `.agents/memory/**`, `docs/archive/<custom>.*`) | No | No | Exists | **Preserve untouched** (`stats["preserved_custom_files"]` / `stats["preserved"]`) |
| Downstream Project Source (`src/**`, `lib/**`, `scripts/<custom>*`, `tests/<custom>*`, `docs/specs/**`, `README.md`, `MEMORY.md`) | No (or `SEED_ONLY`) | No | Exists | **Preserve untouched** (`stats["preserved"]`) |
| Active Template SDK File | Yes (`sha_src`) | Any | Missing | Copy file & record `sha_src` in manifest (`stats["added"]`) |
| Active Template SDK File | Yes (`sha_src`) | Any | Exists (`sha_dst == sha_src`) | Zero-write skip & record `sha_src` in manifest (`stats["unchanged"]`) |
| Active Template SDK File | Yes (`sha_src`) | Any | Exists (`sha_dst != sha_src`) | Apply delta update & record `sha_src` in manifest (`stats["updated"]`) |
| `AGENTS.md` with `<!-- PROJECT-CUSTOM:START/END -->` | Yes | Any | Contains valid custom block(s) | Update template body + re-attach custom block(s) (`stats["updated"]` or `unchanged` if identical) |
| `.agents/hooks.json` with Custom Hook Keys | Yes (`3` core keys) | `managed_hook_keys` | Valid JSON dict with extra keys | Upsert 3 core keys, prune retired `managed_hook_keys`, preserve custom keys |
| Retired Template File (Future SDK Removal) | No | In prior `managed_files` (`sha_old`) | `sha_dst == sha_old` (unmodified) | Delete file & prune empty parent dirs (`stats["deleted"]`) |
| Retired Template File Locally Customized | No | In prior `managed_files` (`sha_old`) | `sha_dst != sha_old` (user-edited) | **Preserve user-modified file** (`stats["preserved"]`) |
| Legacy Pre-Manifest Path (`KNOWN_LEGACY_PATHS`: `.agents/agents`, `.agents/skills/flutter-expert`, `auto_evolve.py`, stale `Terukirdo_Protocol_v5.*.md`) | No | In `KNOWN_LEGACY_PATHS` | Exists | Deterministically purge (`stats["deleted"]`) |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-1 (Downstream Custom Skills & Custom `.agents/` Assets 100% Preserved Across Repeated Syncs)**:
   - **Given** a target project containing custom skills (`.agents/skills/custom-combat-engine/SKILL.md` + `scripts/calc.py` + `.venv/Lib/README.md`), a custom rule (`.agents/rules/custom-domain.md`), custom `.agents/mcp/server.py` and `.agents/memory/note.md` modules, custom `docs/archive/old_mvp.md`, and custom project sources (`src/main.py`, `scripts/deploy_custom.py`, `tests/app/test_custom.py`),
   - **When** `sync_harness(REPO_ROOT, target, run_verification=True)` executes twice in succession,
   - **Then** both runs succeed (`exit_code == 0`, `stats["errors"] == []`), every custom skill, rule, `.agents/` module, archive doc, and project source file remains byte-for-byte intact, `skills_meta.json` in `target` indexes `21` skills (`20` template + `1` custom), and the second sync reports `added == []`, `updated == []`, `deleted == []` (idempotent zero-churn delta).

2. **AC-2 (Manifest-Tracked Future Template Retirement & Local-Modification Protection)**:
   - **Given** a target project previously synchronized with `.agents/state/harness_manifest.json` containing two simulated prior template skills (`retired-unmodified-skill` matching its manifest SHA-256 and `retired-customized-skill` whose `SKILL.md` was edited by the downstream user after sync),
   - **When** `sync_harness(REPO_ROOT, target, run_verification=True)` executes,
   - **Then** `retired-unmodified-skill` is deterministically deleted (`not exists()`), whereas `retired-customized-skill` is preserved on disk with the user's custom edits intact and `validate_harness.py --strict` passes.

3. **AC-3 (`AGENTS.md` `PROJECT-CUSTOM` Block & `.agents/hooks.json` Custom Hook Non-Destructive Merge)**:
   - **Given** a target project whose `AGENTS.md` has an outdated template header plus a `<!-- PROJECT-CUSTOM:START --> ... <!-- PROJECT-CUSTOM:END -->` section, and whose `.agents/hooks.json` has an outdated `terukirdo-safety-policy` plus a custom `"downstream-lint-gate"` policy object,
   - **When** `sync_harness(REPO_ROOT, target, run_verification=True)` executes,
   - **Then** `target/AGENTS.md` contains the latest master `AGENTS.md` content followed by the exact preserved `PROJECT-CUSTOM` block (and when no `PROJECT-CUSTOM` block exists, `target/AGENTS.md` equals master `AGENTS.md` byte-for-byte), and `target/.agents/hooks.json` contains both the updated 3 Terukirdo hook policies and `"downstream-lint-gate"` while passing `validate_hooks_config(target) == []`.

4. **AC-4 (Legacy Zombie Purge Backward Compatibility & `test_update_harness.py` Zero-Diff Pass)**:
   - **Given** an un-manifested legacy v5.2~v5.8 target project containing `Terukirdo_Protocol_v5.2~v5.8.md`, `.agents/agents/*`, `.agents/skills/flutter-expert/SKILL.md`, `.agents/skills/self-evolution/scripts/auto_evolve.py`, `.agents/hooks/deprecated_hook.py`, `.agents/readonly_zombie.txt`, `docs/harness/obsolete_routing.md`, and `reference/zombie_dir/.git/...`,
   - **When** `python -X utf8 -m unittest tests/harness/test_update_harness.py -v` executes without modifying `test_update_harness.py`,
   - **Then** all 3 legacy tests in `test_update_harness.py` pass (`exit_code == 0`) with `0-diff` on `tests/harness/test_update_harness.py`.

5. **AC-5 (`stop_quality_gate.py` Runtime Manifest Exemption & Custom Skill Virtualenv Guard)**:
   - **Given** `.agents/hooks/stop_quality_gate.py` and `scripts/harness/validate_harness.py`,
   - **When** `.agents/state/harness_manifest.json` is present as an untracked file in a downstream git repository with no other changes, and a custom skill contains `.venv/` or `node_modules/` with broken third-party markdown links,
   - **Then** `stop_quality_gate.py` returns `status == "passed"` (`decision == "allow"`, Tier 0/1 bypass active) and `validate_harness(strict=True, base_dir=target)` returns `[]`.

6. **AC-6 (Master-Authorized Live-RPC Alignment, 15 Untouched Baseline Tests Zero-Diff & Full 106-Test Suite Pass)**:
   - **Given** the 15 untouched `HEAD` baseline test files, the 2 Master-authorized live-RPC updated test files (`test_cli_v1512_neon_alignment.py`, `test_cli_v1516_v58_alignment.py`), `tests/harness/test_cli_v1520_sdk_alignment.py`, and `tests/harness/test_delta_sync_custom_preservation.py` (`8` test methods),
   - **When** `git diff --name-only HEAD -- <15 untouched baseline test paths>` and `python -X utf8 -m unittest discover -s tests/harness -p "test_*.py" -v` execute,
   - **Then** all 15 untouched `HEAD` baseline test files have `0-diff`, all **`106` tests across `19` test files** pass (`exit_code == 0`), `README.md` `Harness_Tests-106_Passed` matches the exact test count, and `.terkirdo_pre_cache.md` remains unstaged and untouched.

---

## 7. Execution Cards

### Card 1: Manifest Delta Sync Engine, Validator, Stop Hook, `update_harness.bat` & `106`-Test Suite
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Assigned Role**: `agy-worker` (`TypeName="self"`, `Model="inherit"`)
- **Allowed Files**:
  - `scripts/harness/sync_harness.py`
  - `scripts/harness/validate_harness.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `update_harness.bat`
  - `tests/harness/test_cli_v1520_sdk_alignment.py`
  - `tests/harness/test_delta_sync_custom_preservation.py` (new file, exact `8` `test_*` methods)
- **Forbidden Files**: `Terukirdo_Protocol_v6.0.md`, `AGENTS.md`, `README.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, all 17 `HEAD` baseline `tests/harness/test_*.py` files, `.agents/hooks/pre_tool_use_policy.py`, `.agents/skills/**`, `.terkirdo_pre_cache.md`

### Card 2: Constitutional SSOT (`Terukirdo_Protocol_v6.0.md`, `AGENTS.md`), `README.md` & Memory Ledger
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Assigned Role**: `agy-worker` (`TypeName="self"`, `Model="inherit"`)
- **Allowed Files**:
  - `Terukirdo_Protocol_v6.0.md`
  - `AGENTS.md`
  - `README.md`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
- **Forbidden Files**: `scripts/**`, `.agents/**`, `update_harness.bat`, `tests/**`, `.terkirdo_pre_cache.md`
