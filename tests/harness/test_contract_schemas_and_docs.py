#!/usr/bin/env python3
"""Suite 1: Contract Schemas, Document Integrity, Hooks Config, Skills, Personas & AC-12 Hygiene."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from validate_harness import (  # noqa: E402
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    EXPECTED_AGENT_MODELS,
    EXPECTED_AGENTS,
    FORBIDDEN_SKILL_PATTERNS,
    MAX_RULE_FILE_BYTES,
    MD_LINK_RE,
    READ_ONLY_ROLES,
    VALID_MODELS,
    WRITE_ROLES,
    parse_frontmatter,
    strip_code_blocks_and_inline,
    validate_harness,
    validate_hooks_config,
    validate_rules_directory,
    validate_skills_directory,
)

FENCE_LINE_RE = re.compile(r"^`{3,}")
HEADER_LINE_RE = re.compile(r"^#{1,3}\s+")
TEMPLATE_PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z_][a-zA-Z0-9_]*\}")
CONCRETE_SKILL_PATH_RE = re.compile(r"\.agents/skills/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+")
LOCAL_FILE_URI_RE = re.compile(r"file:/{3}(?:[A-Za-z]:|[A-Za-z0-9_.-]+/)", re.IGNORECASE)


class TestContractSchemasAndDocs(unittest.TestCase):
    def setUp(self) -> None:
        self.base_dir = REPO_ROOT
        self.schemas_dir = self.base_dir / ".agents" / "schemas"
        self.skills_dir = self.base_dir / ".agents" / "skills"

    def _load_schema(self, filename: str) -> dict:
        path = self.schemas_dir / filename
        self.assertTrue(path.is_file(), f"Schema file not found: {filename}")
        raw = path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in schema: {filename}")
        return json.loads(raw.decode("utf-8"))

    def test_01_contract_schemas_valid_json_patterns_and_enums(self) -> None:
        for s in (
            "execution-card.schema.json",
            "evidence-bundle.schema.json",
            "finding.schema.json",
            "review-report.schema.json",
            "final-control-report.schema.json",
            "codex_worker_envelope.schema.json",
            "codex_review_verdict.schema.json",
            "hermes_worker_envelope.schema.json",
            "hermes_review_verdict.schema.json",
            "multi_engine_review.schema.json",
        ):
            data = self._load_schema(s)
            self.assertIn("$schema", data, f"Missing $schema in {s}")
            self.assertTrue(
                data.get("type") == "object" or "oneOf" in data,
                f"Schema {s} must define object type or oneOf",
            )

        finding_schema = self._load_schema("finding.schema.json")
        pattern = re.compile(finding_schema["properties"]["id"]["pattern"])
        for ok_id in ("P1-SEC-001", "P2-ARCH-999", "P3-CODE-102"):
            self.assertTrue(pattern.match(ok_id), ok_id)
        for bad_id in ("P4-SEC-001", "P1-S-001", "P1-SECTOR-001", "P1-SEC-99"):
            self.assertFalse(pattern.match(bad_id), bad_id)

        fc_schema = self._load_schema("final-control-report.schema.json")
        verdicts = fc_schema["properties"]["verdict"]["enum"]
        self.assertNotIn("APPROVED", verdicts)
        self.assertIn("VERIFIED FOR FINAL CONTROL", verdicts)
        self.assertIn("APPROVED FOR COMMIT ONLY", verdicts)

        eb_schema = self._load_schema("evidence-bundle.schema.json")
        status_enum = eb_schema["properties"]["commands"]["items"]["properties"]["status"]["enum"]
        for expected in ("PASS", "FAIL", "SKIPPED_NO_COMMAND", "NOT_RUN"):
            self.assertIn(expected, status_enum)

    def test_02_no_dangling_old_agent_or_plan_references(self) -> None:
        files_to_check = (self.base_dir / "AGENTS.md", self.base_dir / "README.md")
        old_patterns = (
            "agents/ralph-orchestrator.md",
            "agents/agy-worker.md",
            "agents/first-reviewer.md",
            "agents/tech-expert.md",
            "agents/universal-final-controller.md",
            "agents/Final_Approach_Control.md",
            "agents/terukirdo_plan.md",
            "Documents/Implementation_Plan.md",
            "IMPLEMENTATION_PROGRESS.md",
        )
        for path in files_to_check:
            if not path.is_file():
                continue
            content = path.read_text(encoding="utf-8")
            for pat in old_patterns:
                self.assertNotIn(pat, content, f"Stale reference '{pat}' in {path.name}")

    def test_03_hooks_json_validity_flat_stop_and_11_tool_matcher(self) -> None:
        hooks_path = self.base_dir / ".agents" / "hooks.json"
        self.assertTrue(hooks_path.is_file())
        raw = hooks_path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM in hooks.json")
        data = json.loads(raw.decode("utf-8"))
        self.assertIsInstance(data, dict)
        self.assertNotIn("hooks", data)
        for key in ("terukirdo-safety-policy", "terukirdo-post-review", "terukirdo-stop-gate"):
            self.assertIn(key, data)
        self.assertEqual(validate_hooks_config(self.base_dir), [])

        safety = data["terukirdo-safety-policy"]
        self.assertIs(safety.get("enabled"), True)
        pre_tokens = set(safety["PreToolUse"][0]["matcher"].split("|"))
        for required in (
            "run_command",
            "write_file",
            "edit_file",
            "notebook_edit",
            "invoke_subagent",
            "define_subagent",
            "run_workflow",
            "swarm",
        ):
            self.assertIn(required, pre_tokens)

        stop_handlers = data["terukirdo-stop-gate"]["Stop"]
        self.assertIsInstance(stop_handlers, list)
        self.assertEqual(len(stop_handlers), 1)
        self.assertNotIn("hooks", stop_handlers[0])
        self.assertEqual(stop_handlers[0]["type"], "command")
        self.assertEqual(stop_handlers[0]["command"], "python hooks/stop_quality_gate.py")

        for rel_script in (
            "hooks/pre_tool_use_policy.py",
            "hooks/post_tool_use_review.py",
            "hooks/stop_quality_gate.py",
        ):
            self.assertTrue((self.base_dir / ".agents" / rel_script).is_file())

    def test_04_custom_agents_retired_and_nine_role_personas_contract(self) -> None:
        self.assertFalse((self.base_dir / ".agents" / "agents").exists())
        roles_skill_md = self.skills_dir / "terukirdo-roles" / "SKILL.md"
        self.assertTrue(roles_skill_md.is_file())
        self.assertFalse(roles_skill_md.read_bytes().startswith(b"\xef\xbb\xbf"))
        skill_meta, skill_body = parse_frontmatter(roles_skill_md.read_text(encoding="utf-8"))
        self.assertIsInstance(skill_meta, dict)
        self.assertEqual(skill_meta.get("name"), "terukirdo-roles")
        self.assertIn("[TERUKIRDO_ROLE:", skill_body)
        self.assertLess(len(skill_body.lstrip().encode("utf-8")), 24000)

        archive_dir = self.base_dir / "docs" / "archive" / "legacy-custom-agents-v58"
        personas_dir = self.skills_dir / "terukirdo-roles" / "personas"
        self.assertEqual(len(READ_ONLY_ROLES), 7)
        self.assertEqual(WRITE_ROLES, {"agy-worker", "legion-worker"})

        for role in EXPECTED_AGENTS:
            self.assertTrue((archive_dir / role / "agent.md").is_file(), role)
            pfile = personas_dir / f"{role}.md"
            self.assertTrue(pfile.is_file(), f"Missing persona: {role}")
            raw = pfile.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            meta, body = parse_frontmatter(raw.decode("utf-8"))
            self.assertIsInstance(meta, dict)
            self.assertEqual(meta.get("role_id"), role)
            self.assertEqual(meta.get("carrier"), "self")
            self.assertIn(meta.get("model_tier"), VALID_MODELS)
            self.assertEqual(meta.get("model_tier"), EXPECTED_AGENT_MODELS[role])
            self.assertEqual(meta.get("access_mode"), "write" if role in WRITE_ROLES else "read_only")
            self.assertIs(meta.get("slash_only"), role == "legion-commander")
            self.assertTrue(bool(str(meta.get("display_name", "")).strip()))
            self.assertTrue(bool(str(meta.get("description", "")).strip()))
            self.assertTrue(body.strip())

        for role in ("first-reviewer", "tech-expert"):
            txt = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn("4-Element Defect Contract", txt)
            self.assertIn("No Finding Quota", txt)
        for role in ("ralph-orchestrator", "legion-commander"):
            txt = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn("send_message", txt)
            self.assertIn("Subagent Handle Reuse", txt)
        for role in ("universal-final-controller", "final-approach-control", "agy-worker", "legion-worker"):
            self.assertIn("Baseline Test Integrity", (personas_dir / f"{role}.md").read_text(encoding="utf-8"))
        for role in ("legion-commander", "ralph-orchestrator", "legion-worker"):
            txt = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn("legion_radio.py", txt)
            self.assertIn("partition_validator.py", txt)
        self.assertIn("## Archived Decisions", (self.base_dir / "MEMORY.md").read_text(encoding="utf-8"))

    def test_05_all_20_skills_integrity_links_fences_and_negative_validator(self) -> None:
        skill_folders = sorted([d for d in self.skills_dir.iterdir() if d.is_dir()], key=lambda p: p.name)
        self.assertEqual(len(skill_folders), 20)
        all_skill_mds = sorted([p for p in self.skills_dir.rglob("*.md") if "skillopt-engine" not in p.parts])

        for folder in skill_folders:
            skill_md = folder / "SKILL.md"
            self.assertTrue(skill_md.is_file(), folder.name)
            content = skill_md.read_text(encoding="utf-8")
            meta, body = parse_frontmatter(content)
            self.assertIsInstance(meta, dict, folder.name)
            self.assertEqual(meta.get("name"), folder.name)
            self.assertGreaterEqual(len(str(meta.get("description", "")).strip()), 20)
            self.assertIsNone(re.search(r"\bimplementa\b", content))
            self.assertNotIn("You push for explicit error hand\n", content)
            self.assertTrue(body.strip())

        forbidden_global = (
            *FORBIDDEN_SKILL_PATTERNS,
            "gemini-pro-orchestrator-argon",
            "Opus 5.5",
            "Sonnet 5.5",
            ".claude4net",
            "undetected_chromedriver",
            "fake_useragent",
        )
        forbidden_ghosts = (".agent/skills/", "auto_evolve.py", "implementation-playbook.md")
        for md_path in all_skill_mds:
            rel = md_path.relative_to(self.base_dir).as_posix()
            raw_text = md_path.read_text(encoding="utf-8")
            lines = raw_text.splitlines()
            non_empty = [ln for ln in lines if ln.strip()]
            self.assertGreater(len(lines), 2, rel)
            self.assertGreaterEqual(len(non_empty), 2, rel)
            fence_count = sum(1 for ln in lines if FENCE_LINE_RE.match(ln.strip()))
            self.assertEqual(fence_count % 2, 0, f"Unclosed code fences in {rel}")
            last_ln = non_empty[-1].strip()
            if HEADER_LINE_RE.match(last_ln):
                self.assertTrue("assets" in md_path.parts and bool(TEMPLATE_PLACEHOLDER_RE.search(last_ln)), rel)

            for ghost in forbidden_ghosts:
                self.assertNotIn(ghost, raw_text, f"Ghost ref {ghost!r} in {rel}")
            for pat in forbidden_global:
                self.assertNotIn(pat, raw_text, f"Forbidden pattern {pat!r} in {rel}")

            stripped = strip_code_blocks_and_inline(raw_text)
            for match in MD_LINK_RE.finditer(stripped):
                raw_target = match.group(2).strip()
                target = raw_target.split("#", 1)[0].strip()
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                self.assertTrue((md_path.parent / target).resolve().exists(), f"Broken link {raw_target!r} in {rel}")
            for match in CONCRETE_SKILL_PATH_RE.finditer(raw_text):
                ref_rel = match.group(0).rstrip(".,;:)")
                self.assertTrue((self.base_dir / ref_rel).exists(), f"Missing {ref_rel!r} in {rel}")

        cluedoc_text = (self.skills_dir / "cluedoc" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("<!-- cluedoc:start -->", cluedoc_text)
        self.assertNotIn("without being asked", cluedoc_text)
        self.assertIn("auto_sync: false", cluedoc_text)

        crawler_text = (self.skills_dir / "universal-crawler" / "SKILL.md").read_text(encoding="utf-8")
        for tok in ("robots.txt", "Retry-After", "playwright.sync_api"):
            self.assertIn(tok, crawler_text)

        # Negative fixture for validate_skills_directory(strict=True)
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_skill = Path(tmpdir) / ".agents" / "skills" / "demo-skill"
            bad_skill.mkdir(parents=True)
            (bad_skill / "SKILL.md").write_text(
                "---\nname: wrong-name\ndescription: Demo with model: opus\n---\n\n"
                "See [Missing](./sub-skills/missing.md) and `auto_evolve.py`.\n",
                encoding="utf-8",
            )
            joined = "\n".join(validate_skills_directory(Path(tmpdir), strict=True))
            for exp in ("Skill name mismatch", "model: opus", "auto_evolve.py", "Broken relative markdown link"):
                self.assertIn(exp, joined)

    def test_06_skill_indexer_build_search_and_legion_slash_only_filter(self) -> None:
        indexer = self.skills_dir / "self-evolution" / "scripts" / "skill_indexer.py"
        meta_file = self.skills_dir / "self-evolution" / "scripts" / "index" / "skills_meta.json"
        res_build = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(indexer), "--build"],
            cwd=str(self.base_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(res_build.returncode, 0, res_build.stderr)
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        self.assertEqual(len(data), 20)
        for item in data:
            fp = item["filepath"]
            self.assertFalse(fp.startswith(("/", "C:", "D:")), fp)
            self.assertTrue(fp.endswith("SKILL.md"), fp)

        res_ui = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(indexer), "--search", "UI design", "--k", "3"],
            cwd=str(self.base_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(res_ui.returncode, 0, res_ui.stderr)
        ui_names = [r["name"] for r in json.loads(res_ui.stdout.strip())]
        self.assertTrue(any("design-ui" in n for n in ui_names), ui_names)

        res_conv = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(indexer), "--search", "autonomous parallel legion worker", "--k", "20"],
            cwd=str(self.base_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(res_conv.returncode, 0, res_conv.stderr)
        self.assertNotIn("agent-legion", [r["name"] for r in json.loads(res_conv.stdout.strip())])

        res_slash = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(indexer), "--search", "/agent-legion parallel implementation", "--k", "5"],
            cwd=str(self.base_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(res_slash.returncode, 0, res_slash.stderr)
        self.assertIn("agent-legion", [r["name"] for r in json.loads(res_slash.stdout.strip())])

    def test_07_skills_manual_22_skills_and_slash_skill_frontmatter_budgets(self) -> None:
        manual_path = self.base_dir / "docs" / "harness" / "skills-manual.md"
        self.assertTrue(manual_path.is_file())
        raw = manual_path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        text = raw.decode("utf-8")
        for idx in range(1, 23):
            self.assertIn(f"### {idx})", text, f"skills-manual.md missing section ### {idx})")
        for m in MD_LINK_RE.finditer(strip_code_blocks_and_inline(text)):
            tgt = m.group(2).strip().split("#", 1)[0].strip()
            if not tgt or tgt.startswith(("http://", "https://", "mailto:")):
                continue
            self.assertTrue((manual_path.parent / tgt).resolve().exists(), f"Broken link {tgt!r} in skills-manual.md")

        hermes_slash = (self.base_dir / "docs" / "harness" / "slash-skills" / "hermes" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        fm_match = re.match(r"^---\r?\n.*?\r?\n---\r?\n", hermes_slash, re.DOTALL)
        self.assertIsNotNone(fm_match)
        assert fm_match is not None
        self.assertLessEqual(len(fm_match.group(0).encode("utf-8")), 450)

    def test_08_ssot_byte_budgets_zero_bom_zero_file_uris_and_100_percent_stdlib_ast(self) -> None:
        self.assertEqual(validate_harness(strict=True, base_dir=str(self.base_dir)), [])
        self.assertEqual(validate_rules_directory(self.base_dir), [])

        agents_raw = (self.base_dir / "AGENTS.md").read_bytes()
        self.assertFalse(agents_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(agents_raw), 19200)
        self.assertLessEqual(len(agents_raw), 16800)
        self.assertLessEqual(len(agents_raw), AGENTS_MD_TEMPLATE_BUDGET_BYTES)
        fc_off = agents_raw.find(b"## Final Control")
        ap_off = agents_raw.find(b"APPROVED FOR COMMIT ONLY")
        self.assertGreater(fc_off, 0)
        self.assertLess(fc_off, 14000)
        self.assertGreater(ap_off, 0)
        self.assertLess(ap_off, 14000)

        safety_raw = (self.base_dir / ".agents" / "rules" / "safety.md").read_bytes()
        self.assertFalse(safety_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(safety_raw), 21500)
        self.assertLessEqual(len(safety_raw), 16000)
        self.assertLessEqual(len(safety_raw), MAX_RULE_FILE_BYTES)

        skip_dirs = {".git", ".jj", "venv", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
        bom_hits: list[str] = []
        uri_hits: list[str] = []
        for path in sorted(self.base_dir.rglob("*")):
            if not path.is_file() or any(part in skip_dirs for part in path.parts):
                continue
            if path.suffix.lower() in {".md", ".py", ".json", ".txt"}:
                rel = path.relative_to(self.base_dir).as_posix()
                raw = path.read_bytes()
                if raw.startswith(b"\xef\xbb\xbf"):
                    bom_hits.append(rel)
                if path.suffix.lower() == ".md":
                    txt = raw.decode("utf-8", errors="replace")
                    for m in LOCAL_FILE_URI_RE.finditer(txt):
                        uri_hits.append(f"{rel}: {m.group(0)}")
        self.assertEqual(bom_hits, [], f"UTF-8 BOM detected: {bom_hits}")
        self.assertEqual(uri_hits, [], f"Local three-slash file: URIs detected: {uri_hits}")

        allowed_modules = set(sys.stdlib_module_names) | {
            "common",
            "policies",
            "validators",
            "codex_worker",
            "hermes_worker",
            "multi_engine_telemetry",
            "multi_engine_review",
            "run_harness_tests",
            "validate_harness",
            "sync_harness",
            "pre_tool_use_policy",
            "post_tool_use_review",
            "stop_quality_gate",
        }
        core_py_files = (
            sorted((self.base_dir / "scripts" / "harness").glob("*.py"))
            + sorted((self.base_dir / "scripts" / "harness" / "validators").glob("*.py"))
            + [self.base_dir / "scripts" / "hermes_guest.py"]
            + sorted((self.base_dir / ".agents" / "hooks").glob("*.py"))
            + sorted((self.base_dir / ".agents" / "hooks" / "policies").glob("*.py"))
            + sorted((self.base_dir / ".agents" / "skills" / "agent-legion" / "scripts").glob("*.py"))
            + [self.base_dir / ".agents" / "skills" / "ultimate-make" / "scripts" / "validate_spec_lock.py"]
        )
        for py_path in core_py_files:
            rel_py = py_path.relative_to(self.base_dir).as_posix()
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=rel_py)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertIn(alias.name.split(".")[0], allowed_modules, f"Non-stdlib import {alias.name!r} in {rel_py}")
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    self.assertIn(node.module.split(".")[0], allowed_modules, f"Non-stdlib from-import {node.module!r} in {rel_py}")

    def test_09_ac12_v61_protocol_archival_9seat_parity_and_readme_badge(self) -> None:
        self.assertTrue((self.base_dir / "Terukirdo_Protocol_v6.1.md").is_file(), "Root Terukirdo_Protocol_v6.1.md missing")
        self.assertFalse((self.base_dir / "Terukirdo_Protocol_v6.0.md").exists(), "Stale root Terukirdo_Protocol_v6.0.md must be archived")
        self.assertTrue((self.base_dir / "docs" / "archive" / "Terukirdo_Protocol_v6.0.md").is_file())

        archived_v2 = self.base_dir / "docs" / "archive" / "v2_specs"
        self.assertTrue(archived_v2.is_dir() and any(archived_v2.iterdir()), "docs/archive/v2_specs/ must contain archived V2 docs")
        for retired_rel in (
            "docs/v2_specs",
            "docs/V2_Architecture_Spec.md",
            "docs/V2_Implementation_Plan.md",
            ".terkirdo_pre_cache.md",
        ):
            self.assertFalse((self.base_dir / retired_rel).exists(), f"Retired path still exists: {retired_rel}")

        parity_marker = "9 seats (5 native + 4 guest)"
        for rel in (
            ".agents/skills/ultimate-make/SKILL.md",
            ".agents/skills/multi-agent-conference/SKILL.md",
            "scripts/hermes_guest.py",
            "docs/harness/multi-engine-dispatch.md",
        ):
            txt = (self.base_dir / rel).read_text(encoding="utf-8")
            self.assertIn(parity_marker, txt, f"Missing {parity_marker!r} in {rel}")

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(self.base_dir / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(self.base_dir / "tests" / "harness"),
            )
            .countTestCases()
        )
        readme_text = (self.base_dir / "README.md").read_text(encoding="utf-8")
        self.assertEqual(discovered_total, 87)
        self.assertIn("Harness_Tests-87_Passed", readme_text)
        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)
        self.assertNotIn("/codesearch", readme_text)

        # AC-08: Unified v6.1 x v1.6.6 protocol, dispatch, /swarm skill docs & runtime diagnostic text
        proto_txt = (self.base_dir / "Terukirdo_Protocol_v6.1.md").read_text(encoding="utf-8")
        self.assertIn("23", proto_txt)
        self.assertIn("v1.6.6", proto_txt)
        dispatch_txt = (self.base_dir / "docs" / "harness" / "multi-engine-dispatch.md").read_text(encoding="utf-8")
        self.assertIn("23", dispatch_txt)
        self.assertIn("v1.6.6", dispatch_txt)

        for swarm_skill_rel in (
            ".agents/skills/ultimate-make/SKILL.md",
            ".agents/skills/multi-agent-conference/SKILL.md",
        ):
            s_txt = (self.base_dir / swarm_skill_rel).read_text(encoding="utf-8")
            self.assertIn("swarm_wait", s_txt, swarm_skill_rel)
            self.assertIn("since", s_txt, swarm_skill_rel)

        vh_src = (self.base_dir / "scripts" / "harness" / "validate_harness.py").read_text(encoding="utf-8")
        self.assertIn("Terukirdo Protocol v6.1", vh_src)
        self.assertIn("#1890", vh_src)
        wi_src = (self.base_dir / "scripts" / "harness" / "validators" / "workspace_includes.py").read_text(encoding="utf-8")
        self.assertIn("Terukirdo v6.1", wi_src)
        sw_src = (self.base_dir / ".agents" / "hooks" / "policies" / "subagent_swarm.py").read_text(encoding="utf-8")
        self.assertIn("Terukirdo Protocol v6.1", sw_src)
        self.assertIn("#1890", sw_src)
        self.assertIn("CLI v1.6.6", sw_src)
        self.assertNotIn("CLI v1.6.4", sw_src)


if __name__ == "__main__":
    unittest.main()
