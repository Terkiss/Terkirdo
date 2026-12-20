#!/usr/bin/env python3
"""Canonical Regression & Security Suite for SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT."""

import ast
import base64
import json
import os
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

import common as hook_common  # noqa: E402
import post_tool_use_review as post_hook  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
import stop_quality_gate as stop_hook  # noqa: E402
from sync_harness import sync_harness  # noqa: E402
from validate_harness import (  # noqa: E402
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    AGY_CLI_EXTERNAL_MODELS,
    AGY_CLI_V1516_CATALOG_MODELS,
    AGY_CLI_V1520_CATALOG_MODELS,
    AGY_CLI_V1520_EXTERNAL_MODELS,
    AGY_CLI_V1520_GEMINI_MODELS,
    AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V1523_CATALOG_MODELS,
    AGY_CLI_V1523_EXTERNAL_MODELS,
    AGY_CLI_V1523_GEMINI_MODELS,
    AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS, AGY_CLI_V161_CATALOG_MODELS, AGY_CLI_V161_RETIRED_STANDALONE_SLUGS,
    BUILTIN_SUBAGENT_TYPES,
    EXPECTED_AGENTS,
    FORBIDDEN_AGENT_TOOLS,
    FORBIDDEN_SKILL_PATTERNS,
    GEMINI_CLI_CATALOG_MODELS,
    GEMINI_CLI_V1512_CATALOG_MODELS,
    MAX_RULE_FILE_BYTES,
    VALID_MODELS,
    parse_frontmatter,
    validate_agents_md,
    validate_harness,
)

PRE_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "pre_tool_use_policy.py")
POST_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "post_tool_use_review.py")

UNTOUCHED_19_BASELINE_TEST_FILES = (
    "test_agent_discovery.py",
    "test_cli_v1512_neon_alignment.py",
    "test_cli_v1516_v58_alignment.py",
    "test_cli_v1520_sdk_alignment.py",
    "test_cli_v157_alignment.py",
    "test_contracts.py",
    "test_delta_sync_custom_preservation.py",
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


class TestCliV1523SdkAlignment(unittest.TestCase):
    def _run_pre_hook(
        self,
        payload: dict,
        cwd: Path | None = None,
        home_dir: Path | None = None,
    ) -> dict:
        env = os.environ.copy()
        if home_dir is not None:
            env["HOME"] = str(home_dir)
            env["USERPROFILE"] = str(home_dir)
        res = subprocess.run(
            [sys.executable, PRE_HOOK_PATH],
            input=json.dumps(payload),
            cwd=str(cwd) if cwd is not None else str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(res.returncode, 0, f"PreToolUse hook failed: {res.stderr}")
        return json.loads(res.stdout.strip())

    def _run_post_hook(
        self,
        payload: dict,
        cwd: Path | None = None,
    ) -> tuple[dict, str]:
        res = subprocess.run(
            [sys.executable, POST_HOOK_PATH],
            input=json.dumps(payload),
            cwd=str(cwd) if cwd is not None else str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(res.returncode, 0, f"PostToolUse hook failed: {res.stderr}")
        return json.loads(res.stdout.strip()), res.stderr

    def _write_brain_transcript(self, home_dir: Path, conv_id: str, records: list[dict]) -> Path:
        tx_path = (
            home_dir
            / ".gemini"
            / "antigravity-cli"
            / "brain"
            / conv_id
            / ".system_generated"
            / "logs"
            / "transcript.jsonl"
        )
        tx_path.parent.mkdir(parents=True, exist_ok=True)
        tx_path.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n",
            encoding="utf-8",
        )
        return tx_path

    def test_01_v1523_catalog_constants_and_validate_agents_md(self):
        self.assertIsInstance(AGY_CLI_V1523_GEMINI_MODELS, frozenset)
        self.assertIsInstance(AGY_CLI_V1523_EXTERNAL_MODELS, frozenset)
        self.assertIsInstance(AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS, frozenset)
        self.assertIsInstance(AGY_CLI_V1523_CATALOG_MODELS, frozenset)

        self.assertEqual(len(AGY_CLI_V1523_GEMINI_MODELS), 14)
        self.assertEqual(len(AGY_CLI_V1523_EXTERNAL_MODELS), 6)
        self.assertEqual(len(AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS), 7)
        self.assertEqual(len(AGY_CLI_V1523_CATALOG_MODELS), 20)
        self.assertEqual(AGY_CLI_V1523_CATALOG_MODELS, AGY_CLI_V1520_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V1523_GEMINI_MODELS, AGY_CLI_V1520_GEMINI_MODELS)
        self.assertEqual(AGY_CLI_V1523_EXTERNAL_MODELS, AGY_CLI_V1520_EXTERNAL_MODELS)
        self.assertEqual(AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS, AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS)
        self.assertTrue(AGY_CLI_V1523_CATALOG_MODELS.isdisjoint(AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS))
        self.assertEqual(AGENTS_MD_TEMPLATE_BUDGET_BYTES, 20000)
        self.assertEqual(MAX_RULE_FILE_BYTES, 24000)

        # Legacy catalog invariants remain untouched
        self.assertEqual(len(GEMINI_CLI_CATALOG_MODELS), 14)
        self.assertEqual(len(GEMINI_CLI_V1512_CATALOG_MODELS), 20)
        self.assertEqual(len(AGY_CLI_EXTERNAL_MODELS), 7)
        self.assertEqual(len(AGY_CLI_V1516_CATALOG_MODELS), 27)
        self.assertEqual(VALID_MODELS, {"inherit", "pro", "flash", "flash_lite"})
        self.assertEqual(BUILTIN_SUBAGENT_TYPES, {"self", "research", "browser", "image-generator"})
        self.assertEqual(FORBIDDEN_AGENT_TOOLS, {"run_workflow", "swarm"})
        self.assertEqual(validate_harness(strict=True, base_dir=REPO_ROOT), [])

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            # Absent AGENTS.md skips cleanly so minimal test fixtures pass with 0 errors
            self.assertEqual(validate_agents_md(tmp_root, strict=False), [])
            self.assertEqual(validate_agents_md(tmp_root, strict=True), [])

            agents_file = tmp_root / "AGENTS.md"

            # 1) UTF-8 BOM rejected
            agents_file.write_bytes(b"\xef\xbb\xbf---\ndescription: valid desc\n---\n# Body\n")
            errs_bom = validate_agents_md(tmp_root, strict=True)
            self.assertTrue(any("BOM" in e for e in errs_bom), errs_bom)

            # 2) Missing frontmatter rejected in strict mode
            agents_file.write_text("# No Frontmatter\n", encoding="utf-8")
            errs_nofm = validate_agents_md(tmp_root, strict=True)
            self.assertTrue(any("frontmatter" in e.lower() for e in errs_nofm), errs_nofm)

            # 3) Missing description rejected
            agents_file.write_text("---\ntitle: only title\n---\n# Body\n", encoding="utf-8")
            errs_nodesc = validate_agents_md(tmp_root, strict=True)
            self.assertTrue(any("description" in e for e in errs_nodesc), errs_nodesc)

            # 4) Multiline folded description rejected
            agents_file.write_text("---\ndescription: >-\n  line one\n  line two\n---\n# Body\n", encoding="utf-8")
            errs_multi = validate_agents_md(tmp_root, strict=True)
            self.assertTrue(any("single-line" in e for e in errs_multi), errs_multi)

            # 5) '---' or 'PROJECT-CUSTOM' inside description rejected
            agents_file.write_text('---\ndescription: "bad --- token"\n---\n# Body\n', encoding="utf-8")
            self.assertTrue(any("---" in e for e in validate_agents_md(tmp_root, strict=True)))
            agents_file.write_text('---\ndescription: "bad PROJECT-CUSTOM marker"\n---\n# Body\n', encoding="utf-8")
            self.assertTrue(any("PROJECT-CUSTOM" in e for e in validate_agents_md(tmp_root, strict=True)))

            # 6) Template budget > 20,000 B rejected
            agents_file.write_text(
                '---\ndescription: "valid"\n---\n# Body\n' + ("x" * 20050),
                encoding="utf-8",
            )
            errs_budget = validate_agents_md(tmp_root, strict=False)
            self.assertTrue(any("20000" in e for e in errs_budget), errs_budget)

            # 7)PROJECT-CUSTOM stripped for 20,000 B template check, but strict=True enforces 24,000 B ceiling
            custom_heavy = (
                '---\ndescription: "valid"\n---\n# Body\n'
                + ("a" * 1000)
                + "\n<!-- PROJECT-CUSTOM:START -->\n"
                + ("b" * 23500)
                + "\n<!-- PROJECT-CUSTOM:END -->\n"
            )
            agents_file.write_text(custom_heavy, encoding="utf-8")
            self.assertEqual(validate_agents_md(tmp_root, strict=False), [])
            errs_strict_cap = validate_agents_md(tmp_root, strict=True)
            self.assertTrue(any("24000" in e for e in errs_strict_cap), errs_strict_cap)

    def test_02_agents_md_frontmatter_under_20k_and_sync_project_custom_roundtrip(self):
        agents_path = REPO_ROOT / "AGENTS.md"
        raw = agents_path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "AGENTS.md must not have UTF-8 BOM")
        self.assertLessEqual(len(raw), AGENTS_MD_TEMPLATE_BUDGET_BYTES)

        text = raw.decode("utf-8")
        self.assertTrue(text.startswith("---"), "AGENTS.md must begin with YAML frontmatter at byte 0")
        self.assertNotIn("<!--", text, "Template AGENTS.md must not contain literal HTML comments")

        meta, body = parse_frontmatter(text)
        self.assertIsInstance(meta, dict)
        desc = meta.get("description")
        self.assertIsInstance(desc, str)
        self.assertTrue(desc.strip())
        self.assertNotIn("\n", desc)
        self.assertLessEqual(len(desc.encode("utf-8")), 1024)
        self.assertTrue(body.strip())

        for critical_anchor in ("## Final Control", "APPROVED FOR COMMIT ONLY"):
            idx = text.find(critical_anchor)
            self.assertGreater(idx, 0, f"Missing '{critical_anchor}' in AGENTS.md")
            byte_pos = len(text[:idx].encode("utf-8"))
            self.assertLess(byte_pos, AGENTS_MD_TEMPLATE_BUDGET_BYTES)

        dispatch_doc = REPO_ROOT / "docs" / "harness" / "multi-engine-dispatch.md"
        self.assertTrue(dispatch_doc.is_file())
        self.assertFalse(dispatch_doc.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertNotIn("file:///", dispatch_doc.read_text(encoding="utf-8"))

        required_agents_tokens = (
            "Terukirdo_Protocol_v6.0.md",
            "docs/harness/multi-engine-dispatch.md",
            "v1.5.23",
            "v1.5.20",
            "0.1.24",
            "AGY_CLI_V1523_CATALOG_MODELS",
            "TypeName=\"self\"",
            "[TERUKIRDO_ROLE:",
            "rootConversationId",
            "overwriteResult",
            "agy usage",
            "session/fork",
            "sir_flash_lite",
            "severe_internal_risks_agy",
            "gemini-4-hydrogen-sonar",
            "#1890",
            "#1886",
            "#2185",
            "#2194",
            *EXPECTED_AGENTS,
        )
        for tok in required_agents_tokens:
            self.assertIn(tok, text, f"AGENTS.md missing required token: {tok}")

        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            t_closed = Path(tmp1)
            closed_block = (
                "<!-- PROJECT-CUSTOM:START -->\n"
                "## Downstream Custom Policy\n"
                "- Keep custom domain routes intact.\n"
                "<!-- PROJECT-CUSTOM:END -->"
            )
            (t_closed / "AGENTS.md").write_text(f"# Old Agents\n\n{closed_block}\n", encoding="utf-8")

            ok1, stats1 = sync_harness(REPO_ROOT, t_closed, run_verification=True)
            self.assertTrue(ok1, stats1["errors"])
            synced_closed = (t_closed / "AGENTS.md").read_text(encoding="utf-8")
            self.assertTrue(synced_closed.startswith("---"))
            self.assertIn(closed_block, synced_closed)
            self.assertTrue((t_closed / "docs" / "harness" / "multi-engine-dispatch.md").is_file())

            ok2, stats2 = sync_harness(REPO_ROOT, t_closed, run_verification=False)
            self.assertTrue(ok2, stats2["errors"])
            self.assertEqual(stats2["updated"], [], f"Expected 0 drift on Run 2, got {stats2['updated']}")
            self.assertEqual((t_closed / "AGENTS.md").read_text(encoding="utf-8"), synced_closed)

            t_unclosed = Path(tmp2)
            unclosed_block = "<!-- PROJECT-CUSTOM:START -->\n## Unclosed Downstream Tail\n- Custom rule A"
            (t_unclosed / "AGENTS.md").write_text(f"# Old Agents\n\n{unclosed_block}\n", encoding="utf-8")
            ok_u1, stats_u1 = sync_harness(REPO_ROOT, t_unclosed, run_verification=False)
            self.assertTrue(ok_u1, stats_u1["errors"])
            synced_unclosed = (t_unclosed / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("## Unclosed Downstream Tail", synced_unclosed)
            ok_u2, stats_u2 = sync_harness(REPO_ROOT, t_unclosed, run_verification=False)
            self.assertTrue(ok_u2, stats_u2["errors"])
            self.assertEqual(stats_u2["updated"], [])

    def test_03_pre_hook_root_conversation_id_isolation_and_safe_id_allowlist(self):
        valid_ids = (
            "9baca989-c0de-4e46-9609-f01013703485",
            "conv_01.alpha-beta",
            "A123",
            "_session_42",
        )
        for vid in valid_ids:
            self.assertTrue(pre_hook._is_safe_conversation_id(vid), f"Expected valid conv id: {vid!r}")

        invalid_ids = (
            None,
            123,
            "",
            ".",
            "..",
            "foo..bar",
            "trailing.",
            "C:outside",
            "conv:ads_stream",
            "id\x00null",
            "id with space",
            " leading",
            "trailing ",
            "a/b",
            "a\\b",
            "-leadingdash",
            "a" * 129,
        )
        for bad_id in invalid_ids:
            self.assertFalse(pre_hook._is_safe_conversation_id(bad_id), f"Expected invalid conv id: {bad_id!r}")

        with tempfile.TemporaryDirectory() as tmp_home_str:
            tmp_home = Path(tmp_home_str)
            root_id = "root-conv-1111-2222"
            ro_child_id = "child-ro-3333-4444"
            worker_child_id = "child-worker-5555-6666"
            orch_child_id = "child-orch-7777-8888"

            # Root conversation is a normal top-level session with /agent-legion trigger
            self._write_brain_transcript(
                tmp_home,
                root_id,
                [{"type": "USER_INPUT", "content": "/agent-legion execute parallel waves"}],
            )
            # Read-only child (first-reviewer)
            self._write_brain_transcript(
                tmp_home,
                ro_child_id,
                [{"type": "SYSTEM_MESSAGE", "content": "[TERUKIRDO_ROLE: first-reviewer]\nReview diff."}],
            )
            # Write-capable worker child (agy-worker)
            self._write_brain_transcript(
                tmp_home,
                worker_child_id,
                [{"type": "SYSTEM_MESSAGE", "content": "[TERUKIRDO_ROLE: agy-worker]\nImplement card."}],
            )
            # Nested orchestrator child with zero local USER_INPUT
            self._write_brain_transcript(
                tmp_home,
                orch_child_id,
                [{"type": "SYSTEM_MESSAGE", "content": "Coordinate nested dispatch."}],
            )

            # 1) Read-only child CANNOT bypass role lock via rootConversationId
            dec_ro_write = self._run_pre_hook(
                {
                    "conversationId": ro_child_id,
                    "rootConversationId": root_id,
                    "toolCall": {
                        "name": "write_file",
                        "args": {"Path": str(REPO_ROOT / "docs" / "ro_test.md"), "Content": "x"},
                    },
                },
                home_dir=tmp_home,
            )
            self.assertEqual(dec_ro_write["decision"], "deny")
            self.assertIn("first-reviewer", dec_ro_write["reason"])

            dec_ro_cmd = self._run_pre_hook(
                {
                    "conversationId": ro_child_id,
                    "rootConversationId": root_id,
                    "toolCall": {"name": "run_command", "args": {"CommandLine": 'git commit -m "bypass"'}},
                },
                home_dir=tmp_home,
            )
            self.assertEqual(dec_ro_cmd["decision"], "deny")

            # 2) Write-capable child can write to its OWN brain dir, NEVER to parent rootConversationId brain dir
            own_brain_file = tmp_home / ".gemini" / "antigravity-cli" / "brain" / worker_child_id / "scratch" / "ok.txt"
            root_brain_file = tmp_home / ".gemini" / "antigravity-cli" / "brain" / root_id / "scratch" / "escape.txt"

            dec_own_brain = self._run_pre_hook(
                {
                    "conversationId": worker_child_id,
                    "rootConversationId": root_id,
                    "toolCall": {"name": "write_file", "args": {"Path": str(own_brain_file), "Content": "ok"}},
                },
                home_dir=tmp_home,
            )
            self.assertEqual(dec_own_brain["decision"], "allow")

            dec_root_brain = self._run_pre_hook(
                {
                    "conversationId": worker_child_id,
                    "rootConversationId": root_id,
                    "toolCall": {"name": "write_file", "args": {"Path": str(root_brain_file), "Content": "no"}},
                },
                home_dir=tmp_home,
            )
            self.assertEqual(dec_root_brain["decision"], "deny")

            # 3) Nested child with NO local user inputs inherits active parent /agent-legion intent read-only
            legion_call = {
                "name": "invoke_subagent",
                "args": {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "Legion Commander",
                    "Prompt": "[TERUKIRDO_ROLE: legion-commander]\n[SLASH_TRIGGER: /agent-legion]\nGo",
                },
            }
            dec_legion_ok = self._run_pre_hook(
                {"conversationId": orch_child_id, "rootConversationId": root_id, "toolCall": legion_call},
                home_dir=tmp_home,
            )
            self.assertEqual(dec_legion_ok["decision"], "allow")

            # Fails closed when local lastUserInput contradicts slash trigger
            dec_legion_contradict = self._run_pre_hook(
                {
                    "conversationId": orch_child_id,
                    "rootConversationId": root_id,
                    "lastUserInput": "just explain in plain text",
                    "toolCall": legion_call,
                },
                home_dir=tmp_home,
            )
            self.assertEqual(dec_legion_contradict["decision"], "deny")

            # Fails closed when parent's latest USER_INPUT is no longer /agent-legion
            self._write_brain_transcript(
                tmp_home,
                root_id,
                [
                    {"type": "USER_INPUT", "content": "/agent-legion wave 1"},
                    {"type": "USER_INPUT", "content": "summarize status"},
                ],
            )
            dec_legion_stale = self._run_pre_hook(
                {"conversationId": orch_child_id, "rootConversationId": root_id, "toolCall": legion_call},
                home_dir=tmp_home,
            )
            self.assertEqual(dec_legion_stale["decision"], "deny")

            # 4) Nested UltimateMake swarm fallback via rootConversationId respects window closure
            um_root_id = "root-um-9999"
            self._write_brain_transcript(
                tmp_home,
                um_root_id,
                [
                    {"type": "USER_INPUT", "content": "/ultimate-make design new engine"},
                    {
                        "type": "PLANNER_RESPONSE",
                        "tool_calls": [
                            {"name": "read_file", "args": {"Path": ".agents/skills/ultimate-make/SKILL.md"}}
                        ],
                    },
                ],
            )
            dec_um_open = self._run_pre_hook(
                {
                    "conversationId": orch_child_id,
                    "rootConversationId": um_root_id,
                    "toolCall": {"name": "swarm", "args": {"action": "status"}},
                },
                home_dir=tmp_home,
            )
            self.assertEqual(dec_um_open["decision"], "allow")

            # Once child executes validate_spec_lock.py locally, um_window_open closes immediately
            self._write_brain_transcript(
                tmp_home,
                orch_child_id,
                [
                    {"type": "SYSTEM_MESSAGE", "content": "Phase 4 check"},
                    {
                        "type": "PLANNER_RESPONSE",
                        "tool_calls": [
                            {
                                "name": "run_command",
                                "args": {
                                    "CommandLine": "python .agents/skills/ultimate-make/scripts/validate_spec_lock.py"
                                },
                            }
                        ],
                    },
                ],
            )
            dec_um_closed = self._run_pre_hook(
                {
                    "conversationId": orch_child_id,
                    "rootConversationId": um_root_id,
                    "toolCall": {"name": "swarm", "args": {"action": "status"}},
                },
                home_dir=tmp_home,
            )
            self.assertEqual(dec_um_closed["decision"], "deny")

    def test_04_pre_hook_edit_file_target_secret_force_ask_and_compound_git_clean(self):
        # Construct test secret strings dynamically so source scanners never trip on test literals
        key_name = "api_" + "key"
        secret_lit = "abcde" + "fghij12"
        sk_tok = "sk-" + "1234567890abcdef"
        ghp_tok = "ghp_" + "1234567890abcdefghij"
        aiza_tok = "AIza" + "SyA1234567890"

        # 1) Tightened SECRET_PATTERNS[0] allows non-literal code expressions while catching real secrets
        self.assertEqual(hook_common.check_secret_in_content(f'{key_name} = os.environ.get("API_KEY")'), "")
        self.assertEqual(hook_common.check_secret_in_content(f'{key_name} = os.environ["API_KEY"]'), "")
        self.assertEqual(hook_common.check_secret_in_content(f"{key_name} = settings.default_api_key"), "")

        self.assertNotEqual(hook_common.check_secret_in_content(f'{key_name} = "{secret_lit}"'), "")
        self.assertNotEqual(hook_common.check_secret_in_content(f"OPENAI_API_KEY={sk_tok}"), "")
        self.assertNotEqual(hook_common.check_secret_in_content(f"API_KEY={secret_lit}"), "")
        self.assertNotEqual(hook_common.check_secret_in_content(f'token = "{ghp_tok}"'), "")
        self.assertNotEqual(hook_common.check_secret_in_content(aiza_tok), "")

        # 2) edit_file Target / Edits[*].Target existing-secret removal -> force_ask on code, allow on .md
        py_path = str(REPO_ROOT / "scripts" / "sample_cfg.py")
        md_path = str(REPO_ROOT / "docs" / "sample_cfg.md")

        dec_target_ask = self._run_pre_hook(
            {
                "toolCall": {
                    "name": "edit_file",
                    "args": {
                        "Path": py_path,
                        "Target": f'{key_name} = "{secret_lit}"',
                        "Replacement": f'{key_name} = os.environ.get("API_KEY")',
                    },
                }
            }
        )
        self.assertEqual(dec_target_ask["decision"], "force_ask")

        dec_edits_ask = self._run_pre_hook(
            {
                "toolCall": {
                    "name": "edit_file",
                    "args": {
                        "Path": py_path,
                        "Edits": [
                            {
                                "Target": f'TOKEN = "{ghp_tok}"',
                                "Replacement": 'TOKEN = os.environ.get("GITHUB_TOKEN")',
                            }
                        ],
                    },
                }
            }
        )
        self.assertEqual(dec_edits_ask["decision"], "force_ask")

        # Introducing a new literal secret in Replacement MUST still be deny (deny > force_ask)
        dec_new_secret = self._run_pre_hook(
            {
                "toolCall": {
                    "name": "edit_file",
                    "args": {
                        "Path": py_path,
                        "Target": f'{key_name} = "{secret_lit}"',
                        "Replacement": f'{key_name} = "{sk_tok}"',
                    },
                }
            }
        )
        self.assertEqual(dec_new_secret["decision"], "deny")

        # Markdown documentation edits remain allow
        dec_md_allow = self._run_pre_hook(
            {
                "toolCall": {
                    "name": "edit_file",
                    "args": {
                        "Path": md_path,
                        "Target": f'{key_name} = "{secret_lit}"',
                        "Replacement": "placeholder removed",
                    },
                }
            }
        )
        self.assertEqual(dec_md_allow["decision"], "allow")

        # 3) Segment-wise compound command & pure dry-run git clean enforcement
        repo_str = str(REPO_ROOT)
        enc_reset = base64.b64encode("git reset --hard".encode("utf-16-le")).decode("ascii")
        cmd_cases = (
            ("echo ok ; git reset --hard", "deny"),
            ('git status && git commit -m "x"', "force_ask"),
            ('cmd /c "git reset --hard"', "deny"),
            ('powershell -Command "git reset --hard"', "deny"),
            ("echo ok ; rm -rf .git", "deny"),
            ("git clean -n -fd", "deny"),
            ("git clean -n --no-dry-run", "deny"),
            ("git clean -d", "deny"),
            ("git clean -f -- -n", "deny"),
            ("git clean -n", "allow"),
            ("git clean --dry-run -d", "allow"),
            ('echo "git reset --hard"', "allow"),
            ("dotnet ef database update", "force_ask"),
            # Rework #1: escaped backslash/backtick & trailing Windows backslash before separator
            ('echo "hello\\\\"; git reset --hard', "deny"),
            ('echo "hello``"; git reset --hard', "deny"),
            (r'dir "C:\foo\" ; git reset --hard', "deny"),
            # Rework #1: unquoted single-& separator in cmd /c and bash -c (preserving 2>&1 / >nul)
            ('cmd /c "git status & git reset --hard"', "deny"),
            ('cmd /c "git status & git commit -m bypass"', "force_ask"),
            ('bash -c "git status & git reset --hard"', "deny"),
            ("pytest tests/harness -q 2>&1", "allow"),
            # Rework #1: PowerShell scriptblocks, subshells, wrapper flags (-WorkingDirectory, -O, env -i/-u/-C, -EncodedCommand)
            ('powershell -Command "& { git reset --hard }"', "deny"),
            ('powershell -WorkingDirectory D:/repo -Command "git reset --hard"', "deny"),
            (f"powershell -EncodedCommand {enc_reset}", "deny"),
            ("(git reset --hard)", "deny"),
            ("{ git reset --hard; }", "deny"),
            ("& { git reset --hard }", "deny"),
            ('bash -O extglob -c "git reset --hard"', "deny"),
            ("env -i git reset --hard", "deny"),
            ("env -u FOO -C D:/repo git reset --hard", "deny"),
            ("env -u FOO git commit -m x", "force_ask"),
            # Rework #2: dual-pass Windows vs POSIX quote semantics & shell-specific wrapper modes
            (r'dir "C:\a\" "C:\b\" ; git reset --hard', "deny"),
            (r'echo "C:\foo\" ; git reset --hard ; echo "ok"', "deny"),
            (r'powershell -Command "echo \"hi\"; git reset --hard"', "deny"),
            (r'bash -c "echo \"git reset --hard\""', "allow"),
            (r"""bash -c 'echo "a\" ; git reset --hard ; echo \"b"'""", "allow"),
        )
        for cmd_str, expected_decision in cmd_cases:
            got_dec, got_reason = pre_hook.check_command_line(cmd_str, repo_str)
            self.assertEqual(
                got_dec,
                expected_decision,
                f"Command {cmd_str!r} returned {got_dec!r} ({got_reason}), expected {expected_decision!r}",
            )

        ro_cmd_cases = (
            ('echo "hello\\\\"; git commit -m x', "deny"),
            (r'echo "C:\foo\" ; rm -rf docs ; echo "ok"', "deny"),
            ('cmd /c "git status & rm -rf docs"', "deny"),
            ('cmd /c "git status >nul"', "allow"),
            (r'bash -c "echo \"rm -rf docs\""', "allow"),
            ("env -i rm -rf docs", "deny"),
            ("echo hi &> out.txt", "deny"),
        )
        for ro_cmd, expected_ro in ro_cmd_cases:
            got_ro_dec, got_ro_rsn = pre_hook.check_readonly_role_command(ro_cmd, "first-reviewer")
            self.assertEqual(
                got_ro_dec,
                expected_ro,
                f"Read-Only command {ro_cmd!r} returned {got_ro_dec!r} ({got_ro_rsn}), expected {expected_ro!r}",
            )

    def test_05_singular_dot_agent_root_and_post_hook_overwrite_result_2185(self):
        # 1) Non-git workspace with singular .agent and plural .agents resolves cleanly to workspace root
        with tempfile.TemporaryDirectory() as tmpdir:
            ws_root = Path(tmpdir) / "standalone_non_git_ws"
            dot_agent = ws_root / ".agent"
            dot_agent_hooks = dot_agent / "hooks"
            dot_agents = ws_root / ".agents"
            dot_agent_hooks.mkdir(parents=True, exist_ok=True)
            dot_agents.mkdir(parents=True, exist_ok=True)

            for sub_cwd in (dot_agent, dot_agent_hooks, dot_agents):
                payload = {"cwd": str(sub_cwd)}
                self.assertEqual(hook_common.resolve_repo_root(payload).resolve(), ws_root.resolve())
                self.assertEqual(pre_hook.resolve_repo_root(payload).resolve(), ws_root.resolve())
                self.assertEqual(post_hook.resolve_repo_root(payload).resolve(), ws_root.resolve())
                self.assertEqual(stop_hook.resolve_repo_root(payload).resolve(), ws_root.resolve())

            dec_ws_write = self._run_pre_hook(
                {
                    "cwd": str(dot_agent),
                    "toolCall": {
                        "name": "write_file",
                        "args": {"Path": str(ws_root / "src" / "main.py"), "Content": "x = 1\n"},
                    },
                },
                cwd=dot_agent,
            )
            self.assertEqual(dec_ws_write["decision"], "allow")

            # 2) PostToolUse Edits / path / file_path warning checks emit {} while logging warnings to stderr
            broken_py = ws_root / "broken_mod.py"
            broken_py.write_text("def broken(:\n    pass\n", encoding="utf-8")
            firebase_cfg = ws_root / "firebase.json"
            firebase_cfg.write_text("{}\n", encoding="utf-8")

            post_edits_out, post_edits_err = self._run_post_hook(
                {
                    "cwd": str(dot_agent),
                    "toolCall": {
                        "name": "edit_file",
                        "args": {
                            "Edits": [
                                {"path": str(firebase_cfg), "Target": "{}", "Replacement": "{}"},
                                {"file_path": str(broken_py), "Target": "pass", "Replacement": "pass"},
                            ]
                        },
                    },
                },
                cwd=dot_agent,
            )
            self.assertEqual(post_edits_out, {})
            self.assertIn("firebase.json", post_edits_err)
            self.assertIn("Python syntax error", post_edits_err)

        # 3) Benign run_command outputs emit {} (zero false-positive overwriteResult)
        benign_outputs = (
            "114 passed in 12.34s\n",
            "diff --git a/foo.s b/foo.s\n+mov rax, rbx\n-push rbp\n",
            "test with al and bl\ncall sp helper\nadd ax to total\n",
        )
        for benign in benign_outputs:
            out_json, _ = self._run_post_hook(
                {
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "pytest -q"}},
                    "result": benign,
                }
            )
            self.assertEqual(out_json, {}, f"Unexpected overwriteResult on benign output: {benign!r}")

        # 4) Raw x86/x64 disassembly outputs trigger PostToolUse overwriteResult (#2185)
        fenced_leak = "Analysis header\n```asm\npush rbp\nmov rbp, rsp\n```\nSummary footer"
        out_fenced, err_fenced = self._run_post_hook(
            {
                "toolCall": {"name": "run_command", "args": {"CommandLine": "tool"}},
                "result": fenced_leak,
            }
        )
        self.assertIn("overwriteResult", out_fenced)
        self.assertIn("[REDACTED_ASM_BLOCK]", out_fenced["overwriteResult"])
        self.assertNotIn("mov rbp, rsp", out_fenced["overwriteResult"])
        self.assertIn("#2185", err_fenced)

        va_leak = "0x00401000: push rbp\n0x00401001: mov rbp, rsp\n0x00401004: ret\n"
        out_va, _ = self._run_post_hook(
            {
                "toolCall": {"name": "run_command", "args": {"CommandLine": "objdump"}},
                "result": va_leak,
            }
        )
        self.assertIn("overwriteResult", out_va)
        self.assertIn("[REDACTED_ASM_LINE]", out_va["overwriteResult"])
        self.assertNotIn("0x00401000: push rbp", out_va["overwriteResult"])

        bare_reg_leak = "push rbp\nmov rbp, rsp\nsub rsp, 0x20\nret\n"
        out_bare, _ = self._run_post_hook(
            {
                "toolCall": {"name": "run_command", "args": {"CommandLine": "dump"}},
                "result": bare_reg_leak,
            }
        )
        self.assertIn("overwriteResult", out_bare)
        self.assertIn("[REDACTED_ASM_LINE]", out_bare["overwriteResult"])
        self.assertIn("hermes_disasm.py", out_bare["overwriteResult"])

    def test_06_live_agy_v1523_usage_models_and_plugin_validate_strict(self):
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
        self.assertGreaterEqual(ver_tuple, (1, 5, 23), f"Expected agy >= 1.5.23, got {ver_tuple}")

        usage_help = subprocess.run(
            [agy_bin, "usage", "--help"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        self.assertEqual(usage_help.returncode, 0, f"agy usage --help failed: {usage_help.stderr}")
        usage_out = f"{usage_help.stdout}\n{usage_help.stderr}"
        self.assertIn("--json", usage_out)
        self.assertIn("--output-format", usage_out)

        acp_help = subprocess.run(
            [agy_bin, "acp", "--help"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        self.assertEqual(acp_help.returncode, 0, f"agy acp --help failed: {acp_help.stderr}")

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
                exp_cat, exp_ret = (AGY_CLI_V161_CATALOG_MODELS, AGY_CLI_V161_RETIRED_STANDALONE_SLUGS) if ver_tuple >= (1, 6, 0) else (AGY_CLI_V1523_CATALOG_MODELS, AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS)
                for slug in sorted(exp_cat):
                    self.assertIn(slug, models_res.stdout, f"Missing live catalog slug '{slug}' in `agy models`")
                if parsed_slugs:
                    self.assertTrue(parsed_slugs == set(exp_cat) and parsed_slugs.isdisjoint(exp_ret))

        with tempfile.TemporaryDirectory() as tmpdir:
            plugin_dir = Path(tmpdir)
            (plugin_dir / "logo.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                '<circle cx="32" cy="32" r="28" fill="#1e88e5"/></svg>\n',
                encoding="utf-8",
            )
            (plugin_dir / "plugin.json").write_text(
                json.dumps(
                    {
                        "name": "terukirdo-v60-v1523-fixture",
                        "version": "6.0.0",
                        "description": "Terukirdo v6.0 CLI v1.5.23 strict validation fixture",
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

    def test_07_v1523_docs_sdk_v0124_stdlib_purity_and_bom_uri_scan(self):
        v1523_security_docs = (
            "Terukirdo_Protocol_v6.0.md",
            "AGENTS.md",
            "README.md",
            "docs/harness/multi-engine-dispatch.md",
            "docs/harness/event-map.md",
            ".agents/rules/safety.md",
            ".agents/skills/terukirdo-roles/SKILL.md",
        )
        for rel_doc in v1523_security_docs:
            doc_path = REPO_ROOT / rel_doc
            self.assertTrue(doc_path.is_file(), f"Missing document: {rel_doc}")
            text = doc_path.read_text(encoding="utf-8")
            for tok in ("v1.5.23", "rootConversationId", "overwriteResult", "#2185"):
                self.assertIn(tok, text, f"Missing '{tok}' in {rel_doc}")

        cli_sdk_docs = (
            "Terukirdo_Protocol_v6.0.md",
            "AGENTS.md",
            "README.md",
            "docs/harness/multi-engine-dispatch.md",
            "reference/cross-ai-collaboration-guide.md",
        )
        for rel_doc in cli_sdk_docs:
            text = (REPO_ROOT / rel_doc).read_text(encoding="utf-8")
            for tok in ("agy usage", "session/fork", "0.1.24", "LocalAgentConfig"):
                self.assertIn(tok, text, f"Missing '{tok}' in {rel_doc}")

        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        for role in EXPECTED_AGENTS:
            p_text = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            for p_tok in ("v1.5.23", "v1.5.20", "v1.5.16", "v1.5.12", "sir_flash_lite", "severe_internal_risks_agy"):
                self.assertIn(p_tok, p_text, f"Persona '{role}.md' missing '{p_tok}'")
        for worker_role in ("agy-worker", "legion-worker"):
            self.assertIn("Edits", (personas_dir / f"{worker_role}.md").read_text(encoding="utf-8"))

        extra_forbidden = ("Opus 5.5", "Sonnet 5.5")
        for md_path in sorted((REPO_ROOT / ".agents" / "skills").rglob("*.md")):
            if "skillopt-engine" in md_path.parts:
                continue
            rel_md = md_path.relative_to(REPO_ROOT).as_posix()
            s_text = md_path.read_text(encoding="utf-8")
            for pat in FORBIDDEN_SKILL_PATTERNS + extra_forbidden:
                self.assertNotIn(pat, s_text, f"Forbidden skill substring '{pat}' in {rel_md}")

        skip_dirs = {".git", "venv", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
        bom_violations: list[str] = []
        uri_violations: list[str] = []
        for path in sorted(REPO_ROOT.rglob("*")):
            if not path.is_file() or any(part in skip_dirs for part in path.parts):
                continue
            if path.suffix.lower() in {".md", ".py", ".json"}:
                rel_p = path.relative_to(REPO_ROOT).as_posix()
                raw_b = path.read_bytes()
                if raw_b.startswith(b"\xef\xbb\xbf"):
                    bom_violations.append(rel_p)
                if path.suffix.lower() == ".md":
                    md_text = raw_b.decode("utf-8", errors="replace")
                    for m in LOCAL_FILE_URI_RE.finditer(md_text):
                        uri_violations.append(f"{rel_p}: {m.group(0)}")

        self.assertEqual(bom_violations, [], f"UTF-8 BOM detected: {bom_violations}")
        self.assertEqual(uri_violations, [], f"Local file:/// URIs detected: {uri_violations}")

        allowed_modules = set(sys.stdlib_module_names) | {
            "common",
            "validate_harness",
            "sync_harness",
            "pre_tool_use_policy",
            "post_tool_use_review",
            "stop_quality_gate",
        }
        core_py_files = (
            sorted((REPO_ROOT / "scripts" / "harness").glob("*.py"))
            + [REPO_ROOT / "scripts" / "hermes_guest.py"]
            + sorted((REPO_ROOT / ".agents" / "hooks").glob("*.py"))
            + sorted((REPO_ROOT / ".agents" / "skills" / "agent-legion" / "scripts").glob("*.py"))
            + [REPO_ROOT / ".agents" / "skills" / "ultimate-make" / "scripts" / "validate_spec_lock.py"]
        )
        for py_path in core_py_files:
            rel_py = py_path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=rel_py)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top_mod = alias.name.split(".")[0]
                        self.assertIn(top_mod, allowed_modules, f"Non-stdlib import '{alias.name}' in {rel_py}")
                        self.assertNotEqual(top_mod, "hermes_disasm", f"Forbidden hermes_disasm import in {rel_py}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top_mod = node.module.split(".")[0]
                    self.assertIn(top_mod, allowed_modules, f"Non-stdlib from-import '{node.module}' in {rel_py}")
                    self.assertNotEqual(top_mod, "hermes_disasm", f"Forbidden hermes_disasm import in {rel_py}")

    def test_08_all_19_baseline_tests_zero_diff_readme_badge_and_ledger(self):
        self.assertEqual(len(UNTOUCHED_19_BASELINE_TEST_FILES), 19)
        rel_19_paths = [f"tests/harness/{fname}" for fname in UNTOUCHED_19_BASELINE_TEST_FILES]
        for rel_p in rel_19_paths:
            self.assertTrue((REPO_ROOT / rel_p).is_file(), f"Missing baseline test file: {rel_p}")

        protected_paths = ["scripts/harness/sync_harness.py", ".agents/hooks.json", *rel_19_paths]
        if (REPO_ROOT / ".git").exists():
            res = subprocess.run(
                ["git", "diff", "--name-only", "HEAD", "--", *protected_paths],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(res.returncode, 0, f"git diff failed: {res.stderr}")
            modified = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
            self.assertEqual(
                modified,
                [],
                f"Protected baseline files modified against zero-diff invariant: {modified}",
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
        self.assertGreaterEqual(discovered_total, 114)
        self.assertEqual(badge_count, discovered_total)

        spec_id = "SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT"
        self.assertIn(spec_id, (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertIn(spec_id, (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8"))
        self.assertIn("2026-12-04", (REPO_ROOT / "docs" / "handoff" / "current-state.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
