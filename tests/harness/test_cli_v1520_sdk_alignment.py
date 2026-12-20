#!/usr/bin/env python3
"""Regression & Interoperability Suite for SPEC-20261201-CLI-V1520-SDK-V0124-ALIGNMENT."""

import ast
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"

if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

from sync_harness import sync_harness  # noqa: E402
from validate_harness import (  # noqa: E402
    AGY_CLI_EXTERNAL_MODELS,
    AGY_CLI_V1516_CATALOG_MODELS,
    AGY_CLI_V1520_CATALOG_MODELS,
    AGY_CLI_V1520_EXTERNAL_MODELS,
    AGY_CLI_V1520_GEMINI_MODELS,
    AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V161_CATALOG_MODELS,
    AGY_CLI_V161_RETIRED_STANDALONE_SLUGS,
    BUILTIN_SUBAGENT_TYPES,
    EXPECTED_AGENTS,
    FORBIDDEN_AGENT_TOOLS,
    FORBIDDEN_SKILL_PATTERNS,
    GEMINI_CLI_CATALOG_MODELS,
    GEMINI_CLI_V1512_CATALOG_MODELS,
    MAX_RULE_FILE_BYTES,
    VALID_MODELS,
    parse_frontmatter,
    validate_harness,
    validate_rules_directory,
)

PRE_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "pre_tool_use_policy.py")
SKILL_INDEXER_PATH = str(REPO_ROOT / ".agents" / "skills" / "self-evolution" / "scripts" / "skill_indexer.py")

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

LOCAL_FILE_URI_RE = re.compile(r"file:///[^\s`\"')>]+")


class TestCliV1520SdkAlignment(unittest.TestCase):
    def _run_pre_hook(self, payload: dict, cwd: Path | None = None) -> dict:
        res = subprocess.run(
            [sys.executable, PRE_HOOK_PATH],
            input=json.dumps(payload),
            cwd=str(cwd) if cwd is not None else str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(res.returncode, 0, f"PreToolUse hook failed: {res.stderr}")
        return json.loads(res.stdout.strip())

    def test_01_v1520_27_slug_catalog_export_and_legacy_parity(self):
        self.assertEqual(len(GEMINI_CLI_CATALOG_MODELS), 14)
        self.assertEqual(len(GEMINI_CLI_V1512_CATALOG_MODELS), 20)
        self.assertEqual(len(AGY_CLI_EXTERNAL_MODELS), 7)
        self.assertEqual(len(AGY_CLI_V1516_CATALOG_MODELS), 27)
        self.assertEqual(
            AGY_CLI_V1516_CATALOG_MODELS,
            GEMINI_CLI_V1512_CATALOG_MODELS | AGY_CLI_EXTERNAL_MODELS,
        )

        self.assertEqual(len(AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS), 7)
        self.assertEqual(len(AGY_CLI_V1520_GEMINI_MODELS), 14)
        self.assertEqual(len(AGY_CLI_V1520_EXTERNAL_MODELS), 6)
        self.assertEqual(len(AGY_CLI_V1520_CATALOG_MODELS), 20)
        self.assertEqual(
            AGY_CLI_V1520_CATALOG_MODELS,
            AGY_CLI_V1516_CATALOG_MODELS - AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS,
        )
        self.assertEqual(
            AGY_CLI_V1520_CATALOG_MODELS,
            AGY_CLI_V1520_GEMINI_MODELS | AGY_CLI_V1520_EXTERNAL_MODELS,
        )
        self.assertTrue(AGY_CLI_V1520_CATALOG_MODELS.isdisjoint(AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS))
        self.assertEqual(VALID_MODELS, {"inherit", "pro", "flash", "flash_lite"})
        self.assertEqual(BUILTIN_SUBAGENT_TYPES, {"self", "research", "browser", "image-generator"})
        self.assertEqual(FORBIDDEN_AGENT_TOOLS, {"run_workflow", "swarm"})
        self.assertEqual(validate_harness(strict=True, base_dir=REPO_ROOT), [])

    def test_02_live_agy_1520_models_and_plugin_validate_strict(self):
        agy_bin = shutil.which("agy")
        if not agy_bin:
            self.skipTest("agy CLI not found on PATH")

        try:
            ver_res = subprocess.run(
                [agy_bin, "--version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            self.skipTest("agy --version timed out")

        self.assertEqual(ver_res.returncode, 0, f"agy --version failed: {ver_res.stderr}")
        ver_match = re.search(r"(\d+)\.(\d+)\.(\d+)", f"{ver_res.stdout}\n{ver_res.stderr}")
        self.assertIsNotNone(ver_match, f"Could not parse semantic version from: {ver_res.stdout!r}")
        ver_tuple = tuple(int(g) for g in ver_match.groups())
        self.assertGreaterEqual(ver_tuple, (1, 5, 20), f"Expected agy >= 1.5.20, got {ver_tuple}")

        conv_help = subprocess.run(
            [agy_bin, "conversations", "--help"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        self.assertEqual(conv_help.returncode, 0, f"agy conversations --help failed: {conv_help.stderr}")
        conv_help_out = f"{conv_help.stdout}\n{conv_help.stderr}"
        for subcmd in ("list", "clean", "compact"):
            self.assertIn(subcmd, conv_help_out, f"Missing '{subcmd}' in `agy conversations --help`")

        try:
            models_res = subprocess.run(
                [agy_bin, "models"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            models_res = None

        if models_res is not None:
            if models_res.returncode != 0:
                combined_err = f"{models_res.stdout}\n{models_res.stderr}".lower()
                if not any(k in combined_err for k in ("network", "offline", "unauthenticated", "connect", "dial tcp")):
                    self.fail(f"agy models failed ({models_res.returncode}):\n{models_res.stdout}\n{models_res.stderr}")
            else:
                parsed_slugs = {
                    line.split("\t", 1)[0].strip()
                    for line in models_res.stdout.splitlines()
                    if "\t" in line and line.split("\t", 1)[0].strip()
                }
                exp_cat, exp_ret = (
                    (AGY_CLI_V161_CATALOG_MODELS, AGY_CLI_V161_RETIRED_STANDALONE_SLUGS)
                    if ver_tuple >= (1, 6, 0)
                    else (AGY_CLI_V1520_CATALOG_MODELS, AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS)
                )
                for slug in sorted(exp_cat):
                    self.assertIn(slug, models_res.stdout, f"Missing live catalog slug '{slug}' in `agy models`")
                if parsed_slugs:
                    self.assertTrue(exp_cat.issubset(parsed_slugs))
                    self.assertTrue(parsed_slugs.isdisjoint(exp_ret))

        with tempfile.TemporaryDirectory() as tmpdir:
            plugin_dir = Path(tmpdir)
            (plugin_dir / "logo.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                '<circle cx="32" cy="32" r="28" fill="#4caf50"/></svg>\n',
                encoding="utf-8",
            )
            (plugin_dir / "plugin.json").write_text(
                json.dumps(
                    {
                        "name": "terukirdo-v60-v1520-fixture",
                        "version": "6.0.0",
                        "description": "Terukirdo v6.0 CLI v1.5.20 strict validation fixture",
                        "logo": "logo.svg",
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            shutil.copytree(REPO_ROOT / ".agents" / "rules", plugin_dir / "rules")
            shutil.copytree(REPO_ROOT / ".agents" / "hooks", plugin_dir / "hooks")
            shutil.copy2(REPO_ROOT / ".agents" / "hooks.json", plugin_dir / "hooks.json")

            for skill_folder in sorted((REPO_ROOT / ".agents" / "skills").iterdir()):
                skill_md = skill_folder / "SKILL.md"
                if skill_folder.is_dir() and skill_md.is_file():
                    dest = plugin_dir / "skills" / skill_folder.name
                    dest.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(skill_md, dest / "SKILL.md")

            val_res = subprocess.run(
                [agy_bin, "plugin", "validate", str(plugin_dir), "--strict", "--json"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(val_res.returncode, 0, f"agy plugin validate --strict failed:\n{val_res.stdout}\n{val_res.stderr}")
            report = json.loads(val_res.stdout)
            findings = report.get("findings", [])
            self.assertEqual([f for f in findings if f.get("severity") == "error"], [])
            self.assertEqual([f for f in findings if f.get("severity") == "warning"], [])
            components = report.get("components", {})
            self.assertEqual(components.get("agents", 0), 0)
            self.assertEqual(components.get("skills"), 20)
            self.assertEqual(components.get("hooks"), 3)
            self.assertEqual(components.get("rules"), 4)

    def test_03_issue1890_post_revert_hook_shield_and_safety_byte_budget(self):
        dec_def = self._run_pre_hook(
            {
                "toolCall": {
                    "name": "define_subagent",
                    "args": {"Name": "custom-subagent", "Description": "Custom", "SystemPrompt": "Prompt"},
                }
            }
        )
        self.assertEqual(dec_def["decision"], "deny")
        self.assertIn("#1890", dec_def["reason"])

        for bad_type in ("agy-worker", "legion-commander", "custom:agent", ""):
            dec_inv = self._run_pre_hook(
                {
                    "lastUserInput": "/agent-legion run",
                    "toolCall": {
                        "name": "invoke_subagent",
                        "args": {"TypeName": bad_type, "Prompt": "[SLASH_TRIGGER: /agent-legion] Execute"},
                    },
                }
            )
            self.assertEqual(dec_inv["decision"], "deny", f"Expected deny for TypeName={bad_type!r}")
            self.assertIn("#1890", dec_inv["reason"])

        self.assertEqual(validate_rules_directory(REPO_ROOT), [])
        rules_dir = REPO_ROOT / ".agents" / "rules"
        rule_files = sorted(p for p in rules_dir.glob("*.md") if p.name.lower() != "readme.md")
        self.assertEqual(len(rule_files), 4)
        for rule_path in rule_files:
            raw = rule_path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM detected in {rule_path.name}")
            self.assertLessEqual(len(raw), MAX_RULE_FILE_BYTES, f"{rule_path.name} exceeds {MAX_RULE_FILE_BYTES} bytes")
            meta, body = parse_frontmatter(raw.decode("utf-8"))
            self.assertIsInstance(meta, dict)
            self.assertEqual(meta.get("trigger"), "always_on")
            self.assertTrue(body.strip())

        for rel_doc in (
            ".agents/rules/safety.md",
            ".agents/skills/terukirdo-roles/SKILL.md",
            "agents/README.md",
        ):
            text = (REPO_ROOT / rel_doc).read_text(encoding="utf-8")
            self.assertIn("2026-11-30", text, f"Missing '2026-11-30' revert date in {rel_doc}")
            self.assertIn("86.8%", text, f"Missing '86.8%' Turn-1 KV cache metric in {rel_doc}")

    def test_04_cli_v1520_operational_features_and_1886_alignment(self):
        required_tokens = (
            "v1.5.20",
            "conversations",
            "compact",
            "--effort",
            "xhigh",
            "max",
            "acp",
            "-32002",
            "--conversation",
            "sir_flash_lite",
            "severe_internal_risks_agy",
            "gemini-4-hydrogen-sonar",
        )
        target_docs = (
            "Terukirdo_Protocol_v6.0.md",
            "AGENTS.md",
            "README.md",
            "docs/harness/event-map.md",
            ".agents/skills/terukirdo-roles/SKILL.md",
        )
        for rel_doc in target_docs:
            doc_path = REPO_ROOT / rel_doc
            self.assertTrue(doc_path.is_file(), f"Missing document: {rel_doc}")
            raw = doc_path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM detected in {rel_doc}")
            text = raw.decode("utf-8")
            for tok in required_tokens:
                self.assertIn(tok, text, f"Missing CLI v1.5.20 / #1886 token '{tok}' in {rel_doc}")

        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        for role in EXPECTED_AGENTS:
            p_text = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            for p_tok in ("v6.0", "v1.5.20", "v1.5.16", "v1.5.12", "sir_flash_lite", "severe_internal_risks_agy"):
                self.assertIn(p_tok, p_text, f"Persona '{role}.md' missing '{p_tok}'")

    def test_05_python_sdk_v0124_documentation_and_stdlib_purity(self):
        sdk_tokens = (
            "google-antigravity",
            "0.1.24",
            "LocalAgentConfig",
            "vertex=True",
            "LiteRTAgentConfig",
            "BudgetConfig",
            "PreToolHookDecision",
        )
        sdk_docs = (
            "Terukirdo_Protocol_v6.0.md",
            "AGENTS.md",
            "README.md",
            "reference/cross-ai-collaboration-guide.md",
        )
        for rel_doc in sdk_docs:
            doc_path = REPO_ROOT / rel_doc
            self.assertTrue(doc_path.is_file(), f"Missing SDK reference document: {rel_doc}")
            text = doc_path.read_text(encoding="utf-8")
            for tok in sdk_tokens:
                self.assertIn(tok, text, f"Missing Python SDK v0.1.24 token '{tok}' in {rel_doc}")

        allowed_modules = set(sys.stdlib_module_names) | {
            "common",
            "validate_harness",
            "sync_harness",
            "pre_tool_use_policy",
        }
        core_py_files = (
            sorted((REPO_ROOT / "scripts" / "harness").glob("*.py"))
            + [REPO_ROOT / "scripts" / "hermes_guest.py"]
            + sorted((REPO_ROOT / ".agents" / "hooks").glob("*.py"))
            + sorted((REPO_ROOT / ".agents" / "skills" / "agent-legion" / "scripts").glob("*.py"))
            + [REPO_ROOT / ".agents" / "skills" / "ultimate-make" / "scripts" / "validate_spec_lock.py"]
        )
        self.assertGreaterEqual(len(core_py_files), 11)

        for py_path in core_py_files:
            rel_py = py_path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=rel_py)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top_mod = alias.name.split(".")[0]
                        self.assertIn(top_mod, allowed_modules, f"Non-stdlib import '{alias.name}' in {rel_py}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top_mod = node.module.split(".")[0]
                    self.assertIn(top_mod, allowed_modules, f"Non-stdlib from-import '{node.module}' in {rel_py}")

        forbidden_sdk_prefixes = ("google.antigravity", "google.genai", "antigravity")
        scan_roots = (REPO_ROOT / "scripts", REPO_ROOT / ".agents")
        for scan_root in scan_roots:
            for py_path in sorted(scan_root.rglob("*.py")):
                if "skillopt-engine" in py_path.parts or "__pycache__" in py_path.parts:
                    continue
                rel_py = py_path.relative_to(REPO_ROOT).as_posix()
                tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=rel_py)
                imported_names: list[str] = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        imported_names.extend(alias.name for alias in node.names)
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        imported_names.append(node.module)
                        for alias in node.names:
                            imported_names.append(f"{node.module}.{alias.name}")
                for imp in imported_names:
                    for bad_prefix in forbidden_sdk_prefixes:
                        self.assertFalse(
                            imp == bad_prefix or imp.startswith(bad_prefix + "."),
                            f"Forbidden external SDK import '{imp}' detected in {rel_py}",
                        )

    def test_06_skills_meta_20_skills_no_bom_and_no_local_file_uris(self):
        meta_path = REPO_ROOT / ".agents" / "skills" / "self-evolution" / "scripts" / "index" / "skills_meta.json"
        if not meta_path.is_file():
            res = subprocess.run(
                [sys.executable, "-X", "utf8", SKILL_INDEXER_PATH, "--build"],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(res.returncode, 0, f"skill_indexer.py --build failed: {res.stderr}")

        raw_meta = meta_path.read_bytes()
        self.assertFalse(raw_meta.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM detected in skills_meta.json")
        indexed_skills = json.loads(raw_meta.decode("utf-8"))
        self.assertEqual(len(indexed_skills), 20, f"Expected 20 indexed skills, got {len(indexed_skills)}")

        extra_forbidden = ("Opus 5.5", "Sonnet 5.5")
        skills_dir = REPO_ROOT / ".agents" / "skills"
        for md_path in sorted(skills_dir.rglob("*.md")):
            if "skillopt-engine" in md_path.parts:
                continue
            rel_md = md_path.relative_to(REPO_ROOT).as_posix()
            text = md_path.read_text(encoding="utf-8")
            for pat in FORBIDDEN_SKILL_PATTERNS + extra_forbidden:
                self.assertNotIn(pat, text, f"Forbidden skill pattern '{pat}' found in {rel_md}")

        uri_violations: list[str] = []
        for md_path in sorted(REPO_ROOT.rglob("*.md")):
            if ".git" in md_path.parts or "venv" in md_path.parts:
                continue
            rel_md = md_path.relative_to(REPO_ROOT).as_posix()
            text = md_path.read_text(encoding="utf-8", errors="replace")
            for match in LOCAL_FILE_URI_RE.finditer(text):
                uri_violations.append(f"{rel_md}: {match.group(0)}")
        self.assertEqual(uri_violations, [], f"Local file:/// URIs forbidden in repo markdown: {uri_violations}")

    def test_07_sync_harness_propagates_v1520_alignment_cleanly(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)
            stale_agent = target / ".agents" / "agents" / "agy-worker" / "agent.md"
            stale_agent.parent.mkdir(parents=True, exist_ok=True)
            stale_agent.write_text("legacy custom agent\n", encoding="utf-8")

            ok, stats = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok, f"sync_harness failed: {stats['errors']}")
            self.assertEqual(stats["errors"], [])
            self.assertFalse((target / ".agents" / "agents").exists())

            synced_validator = target / "scripts" / "harness" / "validate_harness.py"
            self.assertTrue(synced_validator.is_file())
            spec = importlib.util.spec_from_file_location("synced_validate_harness", str(synced_validator))
            self.assertIsNotNone(spec)
            self.assertIsNotNone(spec.loader)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertEqual(mod.AGY_CLI_V1520_CATALOG_MODELS, AGY_CLI_V1520_CATALOG_MODELS)
            self.assertEqual(len(mod.AGY_CLI_V1520_CATALOG_MODELS), 20)

    def test_08_17_preexisting_baseline_tests_zero_diff_and_readme_count(self):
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

        readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        badge_match = re.search(r"Harness_Tests-(\d+)_Passed", readme_text)
        self.assertIsNotNone(badge_match, "Missing Harness_Tests-<N>_Passed badge in README.md")
        badge_count = int(badge_match.group(1))
        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(badge_count, 106)
        self.assertEqual(badge_count, discovered_total)

        spec_id = "SPEC-20261201-CLI-V1520-SDK-V0124-ALIGNMENT"
        self.assertIn(spec_id, (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertIn(spec_id, (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
