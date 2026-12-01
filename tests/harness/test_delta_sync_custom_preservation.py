#!/usr/bin/env python3
"""Regression & Adversarial Security Suite for SPEC-20261201-HARNESS-DELTA-SYNC-CUSTOM-PRESERVE."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"

if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

import sync_harness as sync_mod  # noqa: E402
from sync_harness import (  # noqa: E402
    KERNEL_MIRROR_DIRS,
    KNOWN_LEGACY_PATHS,
    MANIFEST_MANAGED_DIRS,
    MANIFEST_REL_PATH,
    MIRROR_DIRS,
    PRESERVED_SUBPATHS,
    sync_harness,
)
from validate_harness import (  # noqa: E402
    validate_harness,
    validate_hooks_config,
    validate_skills_directory,
)

STOP_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "stop_quality_gate.py")

UNTOUCHED_15_HEAD_BASELINE_TEST_FILES = (
    "test_agent_discovery.py",
    "test_cli_v157_alignment.py",
    "test_contracts.py",
    "test_document_references.py",
    "test_hermes_guest_trio.py",
    "test_hooks_config.py",
    "test_legion_radio.py",
    "test_partition_validator.py",
    "test_post_tool_hook.py",
    "test_pre_tool_hook.py",
    "test_skill_indexer.py",
    "test_skills_integrity.py",
    "test_stop_hook.py",
    "test_update_harness.py",
    "test_zero_tax_9_role_engine.py",
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestDeltaSyncCustomPreservation(unittest.TestCase):
    def test_01_preserves_custom_skills_rules_agents_subdirs_and_project_sources_across_two_runs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)

            custom_assets = {
                ".agents/skills/custom-combat-engine/SKILL.md": (
                    "---\n"
                    "name: custom-combat-engine\n"
                    "description: Custom downstream combat simulation skill with helper scripts and local venv.\n"
                    "---\n\n"
                    "# Custom Combat Engine\n\n"
                    "Use deterministic integer math in `scripts/calc.py`.\n"
                ),
                ".agents/skills/custom-combat-engine/scripts/calc.py": (
                    "def compute_damage(atk: int, dfn: int) -> int:\n"
                    "    return max(1, atk - dfn)\n"
                ),
                ".agents/skills/custom-combat-engine/.venv/Lib/README.md": (
                    "Third-party package doc with [Broken](./missing.md) and model: opus\n"
                ),
                ".agents/skills/implement-feature/custom_helper_note.txt": (
                    "Downstream project note inside shared skill folder.\n"
                ),
                ".agents/rules/custom_domain.md": (
                    "---\n"
                    "trigger: always_on\n"
                    "---\n\n"
                    "# Custom Domain Rule\n\n"
                    "All simulation ticks must use deterministic fixed-point arithmetic.\n"
                ),
                ".agents/mcp/server.py": "# Downstream custom MCP server\n",
                ".agents/memory/note.md": "# Downstream custom memory subsystem note\n",
                "docs/archive/old_mvp.md": "# Downstream Historical MVP Archive\n",
                "src/main.py": "print('downstream app entry')\n",
                "scripts/deploy_custom.py": "print('downstream deploy script')\n",
                "tests/app/test_custom.py": "def test_custom_app():\n    assert 1 + 1 == 2\n",
            }
            expected_bytes: dict[str, bytes] = {}
            for rel, content in custom_assets.items():
                fp = target / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                raw = content.encode("utf-8")
                fp.write_bytes(raw)
                expected_bytes[rel] = raw

            ok1, stats1 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1, f"First sync_harness failed: {stats1['errors']}")
            self.assertEqual(stats1["errors"], [])
            self.assertIn(".agents/skills/custom-combat-engine", stats1["preserved_custom_skills"])
            self.assertTrue((target / MANIFEST_REL_PATH).is_file())

            meta_path = target / ".agents" / "skills" / "self-evolution" / "scripts" / "index" / "skills_meta.json"
            self.assertTrue(meta_path.is_file())
            indexed_1 = json.loads(meta_path.read_text(encoding="utf-8"))
            self.assertEqual(len(indexed_1), 21)
            self.assertIn("custom-combat-engine", {item["name"] for item in indexed_1})

            for rel, raw in expected_bytes.items():
                self.assertTrue((target / rel).is_file(), f"Custom file deleted on Run 1: {rel}")
                self.assertEqual((target / rel).read_bytes(), raw, f"Custom file altered on Run 1: {rel}")

            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok2, f"Second sync_harness failed: {stats2['errors']}")
            self.assertEqual(stats2["errors"], [])
            self.assertEqual(stats2["added"], [])
            self.assertEqual(stats2["updated"], [])
            self.assertEqual(stats2["deleted"], [])
            self.assertGreater(stats2["unchanged"], 0)

            indexed_2 = json.loads(meta_path.read_text(encoding="utf-8"))
            self.assertEqual(len(indexed_2), 21)
            for rel, raw in expected_bytes.items():
                self.assertEqual((target / rel).read_bytes(), raw, f"Custom file altered on Run 2: {rel}")

    def test_02_retires_unmodified_prior_template_files_and_protects_locally_edited_ones(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)
            ok_init, _ = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok_init)

            unmod_rel = ".agents/skills/retired-unmodified-skill/SKILL.md"
            unmod_bytes = (
                "---\n"
                "name: retired-unmodified-skill\n"
                "description: Simulated prior template skill left unmodified by downstream user.\n"
                "---\n\n"
                "# Retired Unmodified Skill\n\nOriginal template body.\n"
            ).encode("utf-8")
            unmod_path = target / unmod_rel
            unmod_path.parent.mkdir(parents=True, exist_ok=True)
            unmod_path.write_bytes(unmod_bytes)

            edited_rel = ".agents/skills/retired-customized-skill/SKILL.md"
            orig_template_bytes = (
                "---\n"
                "name: retired-customized-skill\n"
                "description: Simulated prior template skill before user customization.\n"
                "---\n\n"
                "# Retired Customized Skill\n\nOriginal upstream body.\n"
            ).encode("utf-8")
            user_edited_bytes = (
                "---\n"
                "name: retired-customized-skill\n"
                "description: Simulated prior template skill customized by downstream team.\n"
                "---\n\n"
                "# Retired Customized Skill\n\nDownstream user bespoke rules preserved!\n"
            ).encode("utf-8")
            edited_path = target / edited_rel
            edited_path.parent.mkdir(parents=True, exist_ok=True)
            edited_path.write_bytes(user_edited_bytes)

            manifest_file = target / MANIFEST_REL_PATH
            manifest_data = json.loads(manifest_file.read_text(encoding="utf-8"))
            manifest_data["managed_files"][unmod_rel] = _sha256_bytes(unmod_bytes)
            manifest_data["managed_files"][edited_rel] = _sha256_bytes(orig_template_bytes)
            manifest_file.write_text(json.dumps(manifest_data, indent=2) + "\n", encoding="utf-8")

            ok, stats = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok, f"sync_harness failed: {stats['errors']}")
            self.assertEqual(stats["errors"], [])

            self.assertIn(unmod_rel, stats["deleted"])
            self.assertFalse(unmod_path.exists())
            self.assertFalse((target / ".agents/skills/retired-unmodified-skill").exists())

            self.assertTrue(edited_path.is_file())
            self.assertEqual(edited_path.read_bytes(), user_edited_bytes)
            self.assertIn(edited_rel, stats["preserved_custom_files"])
            self.assertIn(edited_rel, stats["preserved"])
            self.assertEqual(validate_harness(strict=True, base_dir=target), [])

    def test_03_manifest_path_traversal_and_protected_path_rejection(self):
        with tempfile.TemporaryDirectory() as outer_tmp:
            outer = Path(outer_tmp)
            outside_file = outer / "outside.txt"
            outside_bytes = b"critical outside host file\n"
            outside_file.write_bytes(outside_bytes)

            target = outer / "downstream_repo"
            target.mkdir(parents=True, exist_ok=True)

            protected_targets = {
                "src/main.py": b"print('production code')\n",
                "README.md": b"# Downstream Project README\n",
                ".git/config": b"[core]\n\trepositoryformatversion = 0\n",
                ".agents/state/session.json": b'{"session": "active"}\n',
            }
            for rel, raw in protected_targets.items():
                fp = target / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_bytes(raw)

            evil_managed = {
                "../outside.txt": _sha256_bytes(outside_bytes),
                ".agents/skills/../../../outside.txt": _sha256_bytes(outside_bytes),
                "src/main.py": _sha256_bytes(protected_targets["src/main.py"]),
                "README.md": _sha256_bytes(protected_targets["README.md"]),
                ".git/config": _sha256_bytes(protected_targets[".git/config"]),
                ".agents/state/session.json": _sha256_bytes(protected_targets[".agents/state/session.json"]),
                r".agents\rules\backslash_attack.md": _sha256_bytes(outside_bytes),
                str(outside_file): _sha256_bytes(outside_bytes),
            }

            symlink_target = outer / "symlink_victim.md"
            symlink_target.write_bytes(b"victim via symlink\n")
            symlink_in_rules = target / ".agents" / "rules" / "escaped_link.md"
            symlink_in_rules.parent.mkdir(parents=True, exist_ok=True)
            symlink_created = False
            try:
                symlink_in_rules.symlink_to(symlink_target)
                symlink_created = True
                evil_managed[".agents/rules/escaped_link.md"] = _sha256_bytes(b"victim via symlink\n")
            except OSError:
                symlink_created = False

            manifest_file = target / MANIFEST_REL_PATH
            manifest_file.parent.mkdir(parents=True, exist_ok=True)
            manifest_file.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "managed_files": evil_managed,
                        "managed_hook_keys": [],
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            ok, stats = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok, f"sync_harness failed: {stats['errors']}")

            self.assertTrue(outside_file.is_file())
            self.assertEqual(outside_file.read_bytes(), outside_bytes)
            self.assertTrue(symlink_target.is_file())
            self.assertEqual(symlink_target.read_bytes(), b"victim via symlink\n")
            if symlink_created:
                self.assertTrue(symlink_in_rules.is_symlink())

            for rel, raw in protected_targets.items():
                self.assertTrue((target / rel).is_file(), f"Protected file was deleted: {rel}")
                self.assertEqual((target / rel).read_bytes(), raw)

            # Deterministic unit check for symlink ancestor rejection even without OS symlink privileges
            with mock.patch.object(Path, "is_symlink", return_value=True):
                self.assertIsNone(sync_mod._get_retirement_stop_dir(".agents/rules/mock_link.md", target))

    def test_04_agents_md_project_custom_block_preservation_and_idempotency(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root_tmp = Path(tmpdir)

            # Case A: No PROJECT-CUSTOM block -> 100% byte-identical to master AGENTS.md
            target_plain = root_tmp / "plain"
            target_plain.mkdir(parents=True, exist_ok=True)
            (target_plain / "AGENTS.md").write_text("# Outdated plain AGENTS.md\n", encoding="utf-8")
            ok_plain, _ = sync_harness(REPO_ROOT, target_plain, run_verification=False)
            self.assertTrue(ok_plain)
            self.assertEqual(
                (target_plain / "AGENTS.md").read_bytes(),
                (REPO_ROOT / "AGENTS.md").read_bytes(),
            )

            # Case B: Closed PROJECT-CUSTOM block -> preserved & idempotent on 2nd run
            target_custom = root_tmp / "custom"
            target_custom.mkdir(parents=True, exist_ok=True)
            custom_block = (
                "<!-- PROJECT-CUSTOM:START -->\n"
                "## Downstream Custom Routing\n"
                "- Route combat tasks to `.agents/skills/custom-combat-engine/SKILL.md`.\n"
                "<!-- PROJECT-CUSTOM:END -->"
            )
            (target_custom / "AGENTS.md").write_text(
                f"# Stale Template Header v5.8\n\n{custom_block}\n",
                encoding="utf-8",
            )

            ok1, stats1 = sync_harness(REPO_ROOT, target_custom, run_verification=False)
            self.assertTrue(ok1)
            self.assertIn("AGENTS.md", stats1["updated"])
            merged_text_1 = (target_custom / "AGENTS.md").read_text(encoding="utf-8")
            master_text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8").rstrip("\n")
            self.assertTrue(merged_text_1.startswith(master_text))
            self.assertIn(custom_block, merged_text_1)
            self.assertEqual(merged_text_1.count("<!-- PROJECT-CUSTOM:START -->"), 1)
            bytes_after_run1 = (target_custom / "AGENTS.md").read_bytes()

            ok2, stats2 = sync_harness(REPO_ROOT, target_custom, run_verification=False)
            self.assertTrue(ok2)
            self.assertEqual(stats2["added"], [])
            self.assertEqual(stats2["updated"], [])
            self.assertEqual(stats2["deleted"], [])
            self.assertEqual((target_custom / "AGENTS.md").read_bytes(), bytes_after_run1)

            # Case C: Unclosed PROJECT-CUSTOM:START marker -> preserved to EOF without data loss
            target_unclosed = root_tmp / "unclosed"
            target_unclosed.mkdir(parents=True, exist_ok=True)
            (target_unclosed / "AGENTS.md").write_text(
                "# Old Header\n\n<!-- PROJECT-CUSTOM:START -->\n## Unclosed Downstream Notes\nKeep me safe!\n",
                encoding="utf-8",
            )
            ok_unc, _ = sync_harness(REPO_ROOT, target_unclosed, run_verification=False)
            self.assertTrue(ok_unc)
            unc_text = (target_unclosed / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("Keep me safe!", unc_text)

    def test_05_hooks_json_custom_policy_merge_and_retired_key_pruning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)
            manifest_file = target / MANIFEST_REL_PATH
            manifest_file.parent.mkdir(parents=True, exist_ok=True)
            manifest_file.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "managed_files": {},
                        "managed_hook_keys": [
                            "terukirdo-safety-policy",
                            "terukirdo-post-review",
                            "terukirdo-stop-gate",
                            "terukirdo-retired-v59-gate",
                        ],
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            custom_policy = {
                "enabled": True,
                "PreToolUse": [
                    {
                        "matcher": "write_file|edit_file",
                        "hooks": [
                            {
                                "type": "command",
                                "command": "echo custom-lint",
                                "timeout": 10,
                            }
                        ],
                    }
                ],
            }
            hooks_path = target / ".agents" / "hooks.json"
            hooks_path.parent.mkdir(parents=True, exist_ok=True)
            hooks_path.write_text(
                json.dumps(
                    {
                        "terukirdo-safety-policy": {"enabled": False, "PreToolUse": []},
                        "terukirdo-retired-v59-gate": {"enabled": True, "Stop": []},
                        "downstream-lint-gate": custom_policy,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            ok1, stats1 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1, f"sync_harness failed: {stats1['errors']}")
            self.assertEqual(stats1["errors"], [])
            self.assertFalse(hooks_path.read_bytes().startswith(b"\xef\xbb\xbf"))

            merged = json.loads(hooks_path.read_text(encoding="utf-8"))
            master_hooks = json.loads((REPO_ROOT / ".agents" / "hooks.json").read_text(encoding="utf-8"))
            for k, v in master_hooks.items():
                self.assertEqual(merged.get(k), v)
            self.assertEqual(merged.get("downstream-lint-gate"), custom_policy)
            self.assertNotIn("terukirdo-retired-v59-gate", merged)
            self.assertEqual(validate_hooks_config(target), [])

            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok2)
            self.assertNotIn(".agents/hooks.json", stats2["updated"])

    def test_06_no_verify_preserves_target_skill_index_and_update_bat_executes(self):
        self.assertIn(".agents/skills/self-evolution/scripts/index", PRESERVED_SUBPATHS)

        with tempfile.TemporaryDirectory() as tmpdir:
            root_tmp = Path(tmpdir)

            # Part A: --no-verify (run_verification=False) never clobbers target's 21-skill index
            target_nv = root_tmp / "no_verify_target"
            custom_skill_a = target_nv / ".agents" / "skills" / "custom-nv-skill" / "SKILL.md"
            custom_skill_a.parent.mkdir(parents=True, exist_ok=True)
            custom_skill_a.write_text(
                "---\n"
                "name: custom-nv-skill\n"
                "description: Custom skill verifying --no-verify preserves target skills_meta.json.\n"
                "---\n\n"
                "# Custom NV Skill\n\nPreserved index check.\n",
                encoding="utf-8",
            )
            ok_build, _ = sync_harness(REPO_ROOT, target_nv, run_verification=True)
            self.assertTrue(ok_build)
            meta_nv = target_nv / ".agents" / "skills" / "self-evolution" / "scripts" / "index" / "skills_meta.json"
            meta_bytes_21 = meta_nv.read_bytes()
            self.assertEqual(len(json.loads(meta_bytes_21.decode("utf-8"))), 21)

            ok_nv, stats_nv = sync_harness(REPO_ROOT, target_nv, run_verification=False)
            self.assertTrue(ok_nv, f"no-verify sync failed: {stats_nv['errors']}")
            self.assertEqual(meta_nv.read_bytes(), meta_bytes_21)

            # Part B: update_harness.bat --no-pause preserves downstream custom skills end-to-end
            target_bat = root_tmp / "bat_target"
            bat_skill = target_bat / ".agents" / "skills" / "custom-bat-skill" / "SKILL.md"
            bat_skill.parent.mkdir(parents=True, exist_ok=True)
            bat_skill_text = (
                "---\n"
                "name: custom-bat-skill\n"
                "description: Custom skill verifying end-to-end update_harness.bat execution.\n"
                "---\n\n"
                "# Custom Bat Skill\n\nPreserved across batch execution.\n"
            )
            bat_skill.write_text(bat_skill_text, encoding="utf-8")

            bat_path = REPO_ROOT / "update_harness.bat"
            res = subprocess.run(
                ["cmd.exe", "/c", str(bat_path), str(target_bat), "--no-pause"],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(res.returncode, 0, f"update_harness.bat failed:\n{res.stdout}\n{res.stderr}")
            self.assertTrue(bat_skill.is_file())
            self.assertEqual(bat_skill.read_text(encoding="utf-8"), bat_skill_text)
            self.assertTrue((target_bat / "update_harness.bat").is_file())
            bat_meta = target_bat / ".agents" / "skills" / "self-evolution" / "scripts" / "index" / "skills_meta.json"
            self.assertEqual(len(json.loads(bat_meta.read_text(encoding="utf-8"))), 21)

    def test_07_stop_gate_exempts_harness_manifest_and_validator_skips_skill_venvs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_repo = Path(tmpdir) / "git_downstream"
            tmp_repo.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "init"], cwd=str(tmp_repo), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(tmp_repo), check=True)
            subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(tmp_repo), check=True)
            (tmp_repo / "README.md").write_text("# Downstream Repo\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=str(tmp_repo), check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=str(tmp_repo), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            # Untracked harness_manifest.json and skill index in a repo without .gitignore rules
            manifest_p = tmp_repo / ".agents" / "state" / "harness_manifest.json"
            manifest_p.parent.mkdir(parents=True, exist_ok=True)
            manifest_p.write_text('{"schema_version": 1, "managed_files": {}, "managed_hook_keys": []}\n', encoding="utf-8")

            idx_p = tmp_repo / ".agents" / "skills" / "self-evolution" / "scripts" / "index" / "skills_meta.json"
            idx_p.parent.mkdir(parents=True, exist_ok=True)
            idx_p.write_text("[]\n", encoding="utf-8")

            res = subprocess.run(
                [sys.executable, STOP_HOOK_PATH],
                input=json.dumps({"cwd": str(tmp_repo)}),
                cwd=str(tmp_repo),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(res.returncode, 0, f"stop_quality_gate.py failed: {res.stderr}")
            decision = json.loads(res.stdout.strip())
            self.assertEqual(decision["decision"], "allow")
            self.assertEqual(decision["status"], "passed")

            # Verify validate_skills_directory skips .venv and node_modules inside custom skills
            venv_base = Path(tmpdir) / "venv_check"
            skill_dir = venv_base / ".agents" / "skills" / "custom-ml-skill"
            skill_dir.mkdir(parents=True, exist_ok=True)
            (skill_dir / "SKILL.md").write_text(
                "---\n"
                "name: custom-ml-skill\n"
                "description: Custom ML skill with local virtualenv and node_modules.\n"
                "---\n\n"
                "# Custom ML Skill\n\nClean skill markdown.\n",
                encoding="utf-8",
            )
            for ignored_sub in (".venv/lib/site-packages/pkg/README.md", "node_modules/pkg/README.md"):
                p = skill_dir / ignored_sub
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("Broken [link](./missing.md) and model: opus\n", encoding="utf-8")

            self.assertEqual(validate_skills_directory(venv_base, strict=True), [])

    def test_08_legacy_v5_purge_compat_and_17_baseline_tests_zero_diff(self):
        self.assertNotIn(".agents", MIRROR_DIRS)
        self.assertNotIn(".agents", KERNEL_MIRROR_DIRS)
        self.assertEqual(MIRROR_DIRS, KERNEL_MIRROR_DIRS + MANIFEST_MANAGED_DIRS)
        for legacy_item in (
            ".agents/agents",
            ".agents/skills/flutter-expert",
            ".agents/skills/self-evolution/scripts/auto_evolve.py",
        ):
            self.assertIn(legacy_item, KNOWN_LEGACY_PATHS)

        self.assertEqual(len(UNTOUCHED_15_HEAD_BASELINE_TEST_FILES), 15)
        rel_15_paths = [f"tests/harness/{fname}" for fname in UNTOUCHED_15_HEAD_BASELINE_TEST_FILES]
        for rel_p in rel_15_paths:
            self.assertTrue((REPO_ROOT / rel_p).is_file(), f"Missing baseline test file: {rel_p}")

        if (REPO_ROOT / ".git").exists():
            res = subprocess.run(
                ["git", "diff", "--name-only", "HEAD", "--", *rel_15_paths],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(res.returncode, 0, f"git diff failed: {res.stderr}")
            modified_baseline = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
            self.assertEqual(
                modified_baseline,
                [],
                f"Baseline test integrity violation — untouched baseline test files modified: {modified_baseline}",
            )

        spec_id = "SPEC-20261201-HARNESS-DELTA-SYNC-CUSTOM-PRESERVE"
        self.assertIn(spec_id, (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertIn(spec_id, (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
