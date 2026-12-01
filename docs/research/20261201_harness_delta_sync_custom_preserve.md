# Research Bundle: Manifest-Tracked Differential Template SDK Sync & Downstream Custom Asset Preservation

- **Date**: 2026-12-01
- **Spec Reference**: `docs/specs/20261201_harness_delta_sync_custom_preserve.spec.md`
- **External Architectural Benchmarks**:
  - Copier Template Update & Lifecycle Documentation: https://copier.readthedocs.io/en/stable/updating/
  - Cruft Cookiecutter Differential Template Synchronization: https://cruft.github.io/cruft/
  - Debian Policy Manual — Configuration File & Package Upgrade Handling (`dpkg` SHA-256 tracking): https://www.debian.org/doc/debian-policy/ap-pkg-conffiles.html
  - Python Standard Library `hashlib` & `filecmp` Documentation: https://docs.python.org/3/library/hashlib.html

---

## 1. Root-Cause Diagnosis in Existing `scripts/harness/sync_harness.py`

Inspection of `scripts/harness/sync_harness.py` revealed why downstream projects derived from the Terukirdo template lost their unique project-specific skills and custom `.agents/` files whenever `update_harness.bat` (`sync_harness.py`) was executed:

1. **Monolithic `.agents` Directory Mirroring (`MIRROR_DIRS`)**:
   - `MIRROR_DIRS` previously registered the entire top-level `".agents"` directory (alongside `"docs/archive"`).
   - `mirror_directory(source_root, target_root, ".agents", stats)` walked `target/.agents/` bottom-up and unconditionally invoked `_force_rmtree` / `_force_unlink` on every subdirectory or file absent from `source/.agents/` (except `.agents/state` and `skillopt-engine/venv`).
   - Consequently, every downstream custom skill directory (`.agents/skills/<custom-skill>/**`), custom rule (`.agents/rules/<custom-rule>.md`), custom MCP/memory directory (`.agents/mcp/**`, `.agents/memory/**`), custom `.agents/hooks.json` entry, custom `AGENTS.md` routing block, and custom `docs/archive/<custom>.md` document was destroyed or overwritten during template updates.
2. **Generated Skill Index Overwrite Under `--no-verify`**:
   - `.agents/skills/self-evolution/scripts/index` was not listed in `PRESERVED_SUBPATHS`, meaning `sync_harness(..., run_verification=False)` could copy the master template's 20-skill `skills_meta.json` over a downstream project's `20 + N` indexed skills.
3. **Downstream Custom Skill Virtualenv Scan Hazard in `validate_harness.py`**:
   - `validate_skills_directory(base_dir, strict=True)` only excluded `skillopt-engine` when walking `.agents/skills/**/*.md`. If a preserved downstream custom skill contained a local `.venv/`, `venv/`, or `node_modules/` directory with third-party package `README.md` files, strict link/pattern scanning would falsely fail post-sync verification.
4. **Stop-Hook Runtime Manifest Exemption in `stop_quality_gate.py`**:
   - If a downstream repository had not yet added `.agents/state/*` to `.gitignore`, a newly written sync manifest inside `.agents/state/harness_manifest.json` would appear in `git status --porcelain` and falsely trigger `meaningful_work = True` in `.agents/hooks/stop_quality_gate.py` unless explicitly exempted alongside `stop_gate_state.json` and `legion_radio.db`.

---

## 2. Industry Benchmark: Manifest-Tracked Differential Synchronization

Mature template and package managers (`dpkg` conffile SHA-256 ledger, `copier`, `cruft`) solve shared-namespace upgrades without deleting user-authored extensions via three deterministic invariants:

1. **Explicit Ownership Ledger (`harness_manifest.json`)**:
   - Record the exact relative paths and SHA-256 digests of **only** the files delivered by the upstream template SDK (`managed_files: dict[str, str]`, plus `managed_hook_keys: list[str]`).
   - Any directory or file in a shared namespace (`.agents/skills/*`, `.agents/rules/*`, `.agents/<custom-subdir>/*`, `docs/archive/*`, `src/*`, `lib/*`, `scripts/<custom>*`, `tests/<custom>*`) that is absent from both the current upstream template and the prior `harness_manifest.json` (and absent from `KNOWN_LEGACY_PATHS`) is deterministically recognized as a **downstream-owned custom asset** and preserved untouched.
2. **Content-Addressed Delta Application (`SHA-256` Comparison)**:
   - Upstream template files are written to disk **only** when missing (`added`) or when `sha256(source_file) != sha256(target_file)` (`updated`); byte-identical files incur zero disk writes (`unchanged`).
3. **Safe Retirement of Removed Upstream Files (with Local-Modification Guard)**:
   - When a file recorded in `previous_manifest["managed_files"]` is removed in a newer upstream template release:
     - If `sha256(target_file) == previous_manifest["managed_files"][rel_path]`, the file is an unmodified retired upstream artifact and is cleanly deleted (followed by empty-directory pruning).
     - If `sha256(target_file) != previous_manifest["managed_files"][rel_path]`, the downstream team locally customized that file, so `sync_harness.py` preserves it instead of causing data loss.
   - Pre-manifest legacy projects (`v5.1 ~ v5.8`) lacking a prior `harness_manifest.json` remain clean via explicit `KNOWN_LEGACY_PATHS` (including retired `.agents/agents`, `.agents/skills/flutter-expert`, and `.agents/skills/self-evolution/scripts/auto_evolve.py`) and strict kernel mirroring on purely internal harness kernel directories (`.agents/hooks`, `agents`, `scripts/harness`, `scripts/self-evolution`, `tests/harness`, `docs/harness`, `docs/v2_specs`, `reference`).
4. **Structured Extension Seams (`AGENTS.md` Marker Block & `hooks.json` Key Merge)**:
   - Preserving `<!-- PROJECT-CUSTOM:START --> ... <!-- PROJECT-CUSTOM:END -->` blocks in `AGENTS.md` and non-template policy keys in `.agents/hooks.json` allows downstream projects to register custom skills, domain routing rules, and custom hooks without losing them on template SDK updates.
