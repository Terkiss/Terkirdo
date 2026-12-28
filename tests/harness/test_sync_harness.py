#!/usr/bin/env python3
"""Suite 10: Delta Sync, Custom Preservation, skills.json Merge, update_harness.bat & AC-12 v6.1 Parity."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib
import json
import os
import stat
import subprocess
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
    AGENTS_ROOT_PRESERVED_FILES,
    KERNEL_MIRROR_DIRS,
    KNOWN_LEGACY_PATHS,
    MANIFEST_MANAGED_DIRS,
    MANIFEST_REL_PATH,
    MIRROR_DIRS,
    OVERWRITE_FILES,
    PRESERVED_SUBPATHS,
    sync_harness,
)
from validate_harness import (  # noqa: E402
    validate_harness,
    validate_hooks_config,
    validate_skills_directory,
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestSyncHarness(unittest.TestCase):
    @staticmethod
    def _try_junction(link_path: Path, target_path: Path) -> bool:
        if os.name != "nt":
            return False
        res = subprocess.run(["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return res.returncode == 0 and link_path.exists()

    def test_01_preserves_custom_assets_and_two_pass_idempotency(self) -> None:
        self.assertNotIn(".agents", MIRROR_DIRS)
        self.assertEqual(MIRROR_DIRS, KERNEL_MIRROR_DIRS + MANIFEST_MANAGED_DIRS)
        self.assertIn("scripts/hermes_guest.py", OVERWRITE_FILES)
        for legacy_item in (".agents/agents", ".agents/skills/flutter-expert", ".agents/skills/self-evolution/scripts/auto_evolve.py"):
            self.assertIn(legacy_item, KNOWN_LEGACY_PATHS)

        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            custom_assets = {
                ".agents/skills/custom-combat-engine/SKILL.md": (
                    "---\nname: custom-combat-engine\n"
                    "description: Custom downstream combat simulation skill with helper scripts.\n---\n\n"
                    "# Custom Combat Engine\n\nDeterministic math.\n"
                ),
                ".agents/skills/custom-combat-engine/.venv/Lib/README.md": "Third-party [Broken](./missing.md) model: opus\n",
                ".agents/rules/custom_domain.md": "---\ntrigger: always_on\n---\n\n# Custom Domain\nFixed-point math.\n",
                ".agents/mcp/server.py": "# Custom MCP\n",
                "docs/archive/old_mvp.md": "# Old MVP\n",
                "src/main.py": "print('app')\n",
            }
            expected = {}
            for rel, txt in custom_assets.items():
                p = target / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                raw = txt.encode("utf-8")
                p.write_bytes(raw)
                expected[rel] = raw

            ok1, stats1 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1, stats1["errors"])
            self.assertIn(".agents/skills/custom-combat-engine", stats1["preserved_custom_skills"])
            self.assertTrue((target / MANIFEST_REL_PATH).is_file())
            meta = target / ".agents" / "skills" / "self-evolution" / "scripts" / "index" / "skills_meta.json"
            self.assertEqual(len(json.loads(meta.read_text(encoding="utf-8"))), 21)
            for rel, raw in expected.items():
                self.assertEqual((target / rel).read_bytes(), raw, rel)

            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok2, stats2["errors"])
            self.assertEqual(stats2["added"], [])
            self.assertEqual(stats2["updated"], [])
            self.assertEqual(stats2["deleted"], [])

    def test_02_retires_unmodified_prior_template_files_and_protects_edited(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            self.assertTrue(sync_harness(REPO_ROOT, target, run_verification=False)[0])

            unmod_rel = ".agents/skills/retired-unmod/SKILL.md"
            unmod_bytes = b"---\nname: retired-unmod\ndescription: Simulated retired unmodified skill for sync test.\n---\n\nBody.\n"
            (target / unmod_rel).parent.mkdir(parents=True, exist_ok=True)
            (target / unmod_rel).write_bytes(unmod_bytes)

            edited_rel = ".agents/skills/retired-edited/SKILL.md"
            orig_bytes = b"---\nname: retired-edited\ndescription: Simulated retired upstream skill.\n---\n\nOrig.\n"
            user_bytes = b"---\nname: retired-edited\ndescription: Simulated retired skill customized locally by user.\n---\n\nCustom!\n"
            (target / edited_rel).parent.mkdir(parents=True, exist_ok=True)
            (target / edited_rel).write_bytes(user_bytes)

            mf = target / MANIFEST_REL_PATH
            mdata = json.loads(mf.read_text(encoding="utf-8"))
            mdata["managed_files"][unmod_rel] = _sha256_bytes(unmod_bytes)
            mdata["managed_files"][edited_rel] = _sha256_bytes(orig_bytes)
            mf.write_text(json.dumps(mdata, indent=2) + "\n", encoding="utf-8")

            ok, stats = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok, stats["errors"])
            self.assertIn(unmod_rel, stats["deleted"])
            self.assertFalse((target / unmod_rel).exists())
            self.assertEqual((target / edited_rel).read_bytes(), user_bytes)
            self.assertEqual(validate_harness(strict=True, base_dir=target), [])

    def test_03_manifest_path_traversal_symlink_and_protected_path_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as outer_td:
            outer = Path(outer_td)
            outside = outer / "outside.txt"
            outside.write_bytes(b"critical\n")
            target = outer / "repo"
            target.mkdir()

            protected = {"src/main.py": b"ok\n", "README.md": b"# R\n", ".git/config": b"[core]\n", ".agents/state/s.json": b"{}\n"}
            for rel, raw in protected.items():
                fp = target / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_bytes(raw)

            evil = {
                "../outside.txt": _sha256_bytes(b"critical\n"),
                "src/main.py": _sha256_bytes(b"ok\n"),
                "README.md": _sha256_bytes(b"# R\n"),
                ".git/config": _sha256_bytes(b"[core]\n"),
                ".agents/state/s.json": _sha256_bytes(b"{}\n"),
                str(outside): _sha256_bytes(b"critical\n"),
            }
            mf = target / MANIFEST_REL_PATH
            mf.parent.mkdir(parents=True, exist_ok=True)
            mf.write_text(json.dumps({"schema_version": 1, "managed_files": evil, "managed_hook_keys": []}), encoding="utf-8")

            ok, _ = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok)
            self.assertEqual(outside.read_bytes(), b"critical\n")
            for rel, raw in protected.items():
                self.assertEqual((target / rel).read_bytes(), raw)

            with mock.patch.object(Path, "is_symlink", return_value=True):
                self.assertIsNone(sync_mod._get_retirement_stop_dir(".agents/rules/mock.md", target))

    def test_04_agents_md_project_custom_block_and_hooks_json_merge(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            custom_block = "<!-- PROJECT-CUSTOM:START -->\n## Custom\nKeep me.\n<!-- PROJECT-CUSTOM:END -->"
            (target / "AGENTS.md").write_text(f"# Stale\n\n{custom_block}\n", encoding="utf-8")

            custom_policy = {
                "enabled": True,
                "PreToolUse": [{"matcher": "write_file|edit_file", "hooks": [{"type": "command", "command": "echo custom-lint", "timeout": 10}]}],
            }
            (target / ".agents").mkdir(parents=True)
            (target / ".agents" / "hooks.json").write_text(
                json.dumps({"terukirdo-safety-policy": {"enabled": False, "PreToolUse": []}, "terukirdo-retired-gate": {"enabled": True}, "downstream-lint-gate": custom_policy}),
                encoding="utf-8",
            )
            mf = target / MANIFEST_REL_PATH
            mf.parent.mkdir(parents=True, exist_ok=True)
            mf.write_text(json.dumps({"schema_version": 1, "managed_files": {}, "managed_hook_keys": ["terukirdo-safety-policy", "terukirdo-post-review", "terukirdo-stop-gate", "terukirdo-retired-gate"]}), encoding="utf-8")

            ok1, _ = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1)
            agents_txt = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn(custom_block, agents_txt)
            self.assertEqual(agents_txt.count("<!-- PROJECT-CUSTOM:START -->"), 1)
            merged_hooks = json.loads((target / ".agents" / "hooks.json").read_text(encoding="utf-8"))
            self.assertEqual(merged_hooks["downstream-lint-gate"], custom_policy)
            self.assertNotIn("terukirdo-retired-gate", merged_hooks)
            self.assertEqual(validate_hooks_config(target), [])

            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok2)
            self.assertEqual(stats2["updated"], [])

    def test_05_sync_skills_json_merge_traversal_and_junction_guard(self) -> None:
        self.assertIn("skills.json", AGENTS_ROOT_PRESERVED_FILES)
        self.assertNotIn(".agents/skills.json", OVERWRITE_FILES)
        with tempfile.TemporaryDirectory() as td:
            custom_target = Path(td) / "custom"
            (custom_target / ".agents").mkdir(parents=True)
            (custom_target / "custom_slash" / "my-cmd").mkdir(parents=True)
            (custom_target / "custom_slash" / "my-cmd" / "SKILL.md").write_text("---\nname: my-cmd\ndescription: Custom slash cmd.\n---\n# Cmd\n", encoding="utf-8")
            (custom_target / ".agents" / "skills.json").write_text(
                json.dumps({"entries": [{"path": "DOCS\\harness\\slash-skills/"}, {"path": "custom_slash", "enabled": True}, {"path": "../escape"}, {"path": "nonexistent"}]}),
                encoding="utf-8",
            )
            ok1, _ = sync_harness(REPO_ROOT, custom_target, run_verification=False)
            self.assertTrue(ok1)
            merged = json.loads((custom_target / ".agents" / "skills.json").read_text(encoding="utf-8"))
            self.assertEqual([e["path"] for e in merged["entries"]], ["docs/harness/slash-skills", "custom_slash"])
            self.assertEqual(validate_harness(strict=True, base_dir=str(custom_target)), [])

            ok2, stats2 = sync_harness(REPO_ROOT, custom_target, run_verification=False)
            self.assertTrue(ok2)
            self.assertEqual(stats2["updated"], [])

            evil_out = Path(td) / "evil_out"
            evil_out.mkdir()
            junc_t = Path(td) / "junc_t"
            junc_t.mkdir()
            if self._try_junction(junc_t / ".agents", evil_out):
                with self.assertRaises(ValueError):
                    sync_harness(REPO_ROOT, junc_t, run_verification=False)
                os.rmdir(junc_t / ".agents")

    def test_06_no_verify_preserves_index_readonly_purge_and_update_bat(self) -> None:
        self.assertIn(".agents/skills/self-evolution/scripts/index", PRESERVED_SUBPATHS)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            t1 = root / "nv"
            cs = t1 / ".agents" / "skills" / "custom-nv" / "SKILL.md"
            cs.parent.mkdir(parents=True)
            cs.write_text("---\nname: custom-nv\ndescription: Custom skill verifying no-verify index preservation.\n---\n# NV\n", encoding="utf-8")
            self.assertTrue(sync_harness(REPO_ROOT, t1, run_verification=True)[0])
            meta = t1 / ".agents" / "skills" / "self-evolution" / "scripts" / "index" / "skills_meta.json"
            b21 = meta.read_bytes()
            self.assertTrue(sync_harness(REPO_ROOT, t1, run_verification=False)[0])
            self.assertEqual(meta.read_bytes(), b21)

            # Read-only zombie purge & nested .git ignore
            ro_z = t1 / ".agents" / "ro_zombie.txt"
            ro_z.write_text("z", encoding="utf-8")
            os.chmod(ro_z, stat.S_IREAD)
            self.assertTrue(sync_harness(REPO_ROOT, t1, run_verification=False)[0])
            self.assertFalse(ro_z.exists())

            # update_harness.bat E2E
            t_bat = root / "bat"
            t_bat.mkdir()
            (t_bat / "Terukirdo_Protocol_v5.8.md").write_text("old", encoding="utf-8")
            res = subprocess.run(
                ["cmd.exe", "/c", str(REPO_ROOT / "update_harness.bat"), str(t_bat), "--no-pause"],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
            self.assertFalse((t_bat / "Terukirdo_Protocol_v5.8.md").exists())
            self.assertTrue((t_bat / "update_harness.bat").is_file())

    def test_07_ac12_v61_protocol_v2_specs_archival_and_kernel_subdir_sync(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            # Plant legacy v6.0 & V2 files in downstream target
            for legacy_rel in (
                "Terukirdo_Protocol_v6.0.md",
                "docs/v2_specs/old.md",
                "docs/V2_Architecture_Spec.md",
                "docs/V2_Implementation_Plan.md",
                ".terkirdo_pre_cache.md",
                ".agents/agents/agy-worker/agent.md",
            ):
                p = target / legacy_rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("legacy content\n", encoding="utf-8")

            ok1, stats1 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1, stats1["errors"])
            self.assertEqual(stats1["errors"], [])

            # Legacy paths purged
            for legacy_rel in (
                "Terukirdo_Protocol_v6.0.md",
                "docs/v2_specs",
                "docs/V2_Architecture_Spec.md",
                "docs/V2_Implementation_Plan.md",
                ".terkirdo_pre_cache.md",
                ".agents/agents",
            ):
                self.assertFalse((target / legacy_rel).exists(), f"Legacy path not purged: {legacy_rel}")

            # v6.1 protocol + archives propagated
            self.assertTrue((target / "Terukirdo_Protocol_v6.1.md").is_file())
            self.assertTrue((target / "docs" / "archive" / "Terukirdo_Protocol_v6.0.md").is_file())
            self.assertTrue((target / "docs" / "archive" / "v2_specs").is_dir())

            # .agents/hooks/policies/* & scripts/harness/validators/* mirrored 1:1 with 0 .pyc
            src_pol = {p.name for p in (REPO_ROOT / ".agents" / "hooks" / "policies").glob("*.py")}
            dst_pol = {p.name for p in (target / ".agents" / "hooks" / "policies").glob("*.py")}
            self.assertEqual(dst_pol, src_pol)
            src_val = {p.name for p in (REPO_ROOT / "scripts" / "harness" / "validators").glob("*.py")}
            dst_val = {p.name for p in (target / "scripts" / "harness" / "validators").glob("*.py")}
            self.assertEqual(dst_val, src_val)
            self.assertEqual(list(target.rglob("*.pyc")), [])

            # Two-pass idempotency
            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok2, stats2["errors"])
            self.assertEqual(stats2["added"], [])
            self.assertEqual(stats2["updated"], [])
            self.assertEqual(stats2["deleted"], [])


if __name__ == "__main__":
    unittest.main()
