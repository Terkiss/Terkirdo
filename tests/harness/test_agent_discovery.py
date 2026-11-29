import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "harness"))

from validate_harness import EXPECTED_AGENT_MODELS, EXPECTED_AGENTS, VALID_MODELS, parse_frontmatter  # noqa: E402


class TestAgentDiscovery(unittest.TestCase):
    def test_validate_harness_script(self):
        script_path = REPO_ROOT / "scripts" / "harness" / "validate_harness.py"
        self.assertTrue(script_path.is_file(), "validate_harness.py script not found")

        res = subprocess.run(
            [sys.executable, str(script_path), "--strict"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(
            res.returncode,
            0,
            f"validate_harness.py script failed with code {res.returncode}. Stderr: {res.stderr}",
        )

    def test_custom_agents_retired_and_archived(self):
        self.assertFalse(
            (REPO_ROOT / ".agents" / "agents").exists(),
            "Retired .agents/agents directory must not exist under Terukirdo Protocol v6.0",
        )
        roles_skill_md = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md"
        self.assertTrue(roles_skill_md.is_file(), f"Missing 9-role skill definition: {roles_skill_md}")

        archive_dir = REPO_ROOT / "docs" / "archive" / "legacy-custom-agents-v58"
        for role in EXPECTED_AGENTS:
            archived_agent = archive_dir / role / "agent.md"
            self.assertTrue(archived_agent.is_file(), f"Missing archived v5.8 agent file: {archived_agent}")

    def test_persona_models_and_metadata_are_valid(self):
        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        for role in EXPECTED_AGENTS:
            persona_file = personas_dir / f"{role}.md"
            self.assertTrue(persona_file.is_file(), f"Missing persona file: {persona_file}")
            content = persona_file.read_text(encoding="utf-8")
            metadata, body = parse_frontmatter(content)
            self.assertIsInstance(metadata, dict, f"{role} invalid YAML frontmatter")
            self.assertEqual(metadata.get("role_id"), role)
            self.assertEqual(metadata.get("carrier"), "self")
            self.assertTrue(bool(str(metadata.get("display_name", "")).strip()))
            self.assertTrue(bool(str(metadata.get("description", "")).strip()))

            model_tier = metadata.get("model_tier")
            self.assertIn(model_tier, VALID_MODELS, f"{role} model_tier '{model_tier}' not in {VALID_MODELS}")

            expected_slash = role == "legion-commander"
            self.assertIs(metadata.get("slash_only"), expected_slash)
            self.assertTrue(body.strip())

    def test_persona_access_mode_permissions_contract(self):
        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        write_roles = {"agy-worker", "legion-worker"}
        for role in EXPECTED_AGENTS:
            persona_file = personas_dir / f"{role}.md"
            metadata, _ = parse_frontmatter(persona_file.read_text(encoding="utf-8"))
            self.assertIsInstance(metadata, dict)
            expected_access = "write" if role in write_roles else "read_only"
            self.assertEqual(
                metadata.get("access_mode"),
                expected_access,
                f"{role} access_mode mismatch: expected '{expected_access}', got '{metadata.get('access_mode')}'",
            )

    def test_dual_brain_operational_contracts_present(self):
        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"

        # 1. first-reviewer and tech-expert contain 4-Element Defect Contract and No Finding Quota
        for role in ("first-reviewer", "tech-expert"):
            content = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn("4-Element Defect Contract", content, f"{role} missing 4-Element Defect Contract rule")
            self.assertIn("No Finding Quota", content, f"{role} missing No Finding Quota rule")

        # 2. ralph-orchestrator and legion-commander contain send_message subagent reuse rules
        for role in ("ralph-orchestrator", "legion-commander"):
            content = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn("send_message", content, f"{role} missing send_message in subagent reuse rules")
            self.assertIn("Subagent Handle Reuse", content, f"{role} missing Subagent Handle Reuse section")

        # 3. universal-final-controller, final-approach-control, agy-worker, legion-worker contain Baseline Test Integrity
        for role in ("universal-final-controller", "final-approach-control", "agy-worker", "legion-worker"):
            content = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn("Baseline Test Integrity", content, f"{role} missing Baseline Test Integrity rule")

        # 4. MEMORY.md contains ## Archived Decisions
        memory_file = REPO_ROOT / "MEMORY.md"
        self.assertTrue(memory_file.is_file(), "MEMORY.md not found")
        memory_content = memory_file.read_text(encoding="utf-8")
        self.assertIn("## Archived Decisions", memory_content, "MEMORY.md missing ## Archived Decisions section")

    def test_tri_engine_agent_model_routing_contract(self):
        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        for role, expected_model in EXPECTED_AGENT_MODELS.items():
            persona_file = personas_dir / f"{role}.md"
            self.assertTrue(persona_file.is_file(), f"Missing persona file: {persona_file}")
            metadata, _ = parse_frontmatter(persona_file.read_text(encoding="utf-8"))
            self.assertIsInstance(metadata, dict)
            self.assertEqual(
                metadata.get("model_tier"),
                expected_model,
                f"Cross-Model routing mismatch for {role}: expected '{expected_model}', got '{metadata.get('model_tier')}'",
            )


if __name__ == "__main__":
    unittest.main()
