#!/usr/bin/env python3
"""Canonical 8-Test Regression & Security Suite for SPEC-20261227-CLI-V164-ALIGNMENT."""
import sys

sys.dont_write_bytecode = True

import ast
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"

if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

import common as hook_common  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
from sync_harness import sync_harness  # noqa: E402
from validate_harness import (  # noqa: E402
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    AGY_CLI_V160_CATALOG_MODELS,
    AGY_CLI_V161_CATALOG_MODELS,
    AGY_CLI_V162_CATALOG_MODELS,
    AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS,
    AGY_CLI_V163_CATALOG_MODELS,
    AGY_CLI_V164_CATALOG_MODELS,
    AGY_CLI_V164_EXTERNAL_MODELS,
    AGY_CLI_V164_GEMINI_MODELS,
    AGY_CLI_V164_HELIUM_MODELS,
    AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH,
    AGY_CLI_V164_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS,
    EXPECTED_AGENTS,
    FORBIDDEN_MCP_HTTP_FRAMING_HEADERS,
    FORBIDDEN_SKILL_PATTERNS,
    MAX_MCP_HTTP_HEADER_BYTES,
    MAX_PLUGIN_THEME_BYTES,
    VALID_MODELS,
    _validate_workspace_rule_includes,
    validate_agents_md,
    validate_harness,
    validate_mcp_server_http_security,
    validate_optional_workspace_security_files,
    validate_plugin_auth_json_bytes,
)

V164_PRE_COMMIT_BASE_HEAD = "74a62d40a6f1858cd15c30433ce57a2d0cd6aaf6"

UNTOUCHED_28_BASELINE_TEST_FILES = (
    "test_agent_discovery.py",
    "test_cli_v157_alignment.py",
    "test_cli_v1512_neon_alignment.py",
    "test_cli_v1516_v58_alignment.py",
    "test_cli_v1520_sdk_alignment.py",
    "test_cli_v1523_sdk_alignment.py",
    "test_cli_v1529_sdk_alignment.py",
    "test_cli_v1530_sdk_alignment.py",
    "test_cli_v1532_sdk_alignment.py",
    "test_cli_v161_helium_alignment.py",
    "test_cli_v163_alignment.py",
    "test_contracts.py",
    "test_coralbricks_hermes_preset.py",
    "test_delta_sync_custom_preservation.py",
    "test_document_references.py",
    "test_helium_codex_worker.py",
    "test_helium_hermes_worker.py",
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

AGENTS_MD_66_PINNED_TOKENS = (
    "## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest",
    "## Final Control",
    "APPROVED FOR COMMIT ONLY",
    "Terukirdo_Protocol_v6.0.md",
    "docs/harness/multi-engine-dispatch.md",
    "Gemini 4 Neon",
    "gemini-4-neon-low",
    "gemini-4-neon-medium",
    "gemini-4-neon-high",
    "gemini-4-neon-xhigh",
    "gemini-pro-orchestrator",
    "gemini-pro-orchestrator-neon",
    "gemini-pro-orchestrator-argon",
    "Gemini 4 Hydrogen Tiered XHigh",
    "gemini-4-hydrogen-tiered-xhigh",
    "Gemini 4 Hydrogen Tiered High",
    "gemini-4-hydrogen-tiered-high",
    "Gemini 3.5 Flash-Lite",
    "gemini-3.5-flash-lite",
    "v1.5.12",
    "v1.5.20",
    "v1.5.23",
    "v1.5.29",
    "v1.5.30",
    "v1.5.31",
    "v1.5.32",
    "AGY_CLI_V1523_CATALOG_MODELS",
    "AGY_CLI_V1529_CATALOG_MODELS",
    "AGY_CLI_V1530_CATALOG_MODELS",
    "AGY_CLI_V1531_CATALOG_MODELS",
    "AGY_CLI_V1532_CATALOG_MODELS",
    "claude-opus-5-5-high",
    "claude-sonnet-5-5-high",
    "2026-11-30",
    "86.8%",
    "6.4x",
    "#1890",
    "#1886",
    "#2185",
    "#2194",
    "0.1.24",
    "LocalAgentConfig",
    "LiteRTAgentConfig",
    "agy conversations",
    "agy usage",
    "agy login",
    "agy changelog",
    "Edits",
    "rootConversationId",
    "overwriteResult",
    "session/fork",
    "StopHookResult",
    "load_input_strict",
    "ConversationService",
    "dont_write_bytecode",
    "respond_pre_tool_decision",
    "ENV_ASSIGN_RE",
    "EXEC_HIJACK_ENV_NAMES",
    ".jj",
    "core.fsmonitor=false",
    "20,000",
    "antigravity-client/",
    ".com",
    "FileSystem::",
    "scratch/",
    "@[label](path)",
)

SAFETY_MD_21_PINNED_TOKENS = (
    "2026-11-30",
    "86.8%",
    "v1.5.23",
    "rootConversationId",
    "overwriteResult",
    "#2185",
    "v1.5.29",
    "v1.5.30",
    "respond_pre_tool_decision",
    "ENV_ASSIGN_RE",
    ".jj",
    "VCS_INTERNAL_NAMES",
    "v1.5.32",
    ".com",
    "FileSystem::",
    "scratch/",
    "@[label](path)",
    "scripts/hermes_guest.py",
    '-t ""',
    "--preflight",
    "(quota_exceeded)",
)

LOCAL_FILE_URI_RE = re.compile(r"file:/{3}(?:[A-Za-z]:|[A-Za-z0-9_.-]+/)", re.IGNORECASE)


class TestCliV164Alignment(unittest.TestCase):
    """8-test canonical verification suite for SPEC-20261227-CLI-V164-ALIGNMENT."""

    def _run_pre_hook_subprocess(
        self,
        tool_name: str,
        tool_args: dict,
        *,
        cwd: str | None = None,
        transcript_path: str | None = None,
        last_user_input: str | None = None,
        workspace_paths: list[str] | None = None,
    ) -> tuple[int, str, dict]:
        payload: dict = {
            "hookEventName": "PreToolUse",
            "cwd": cwd or str(REPO_ROOT),
            "workspacePaths": workspace_paths if workspace_paths is not None else [str(REPO_ROOT)],
            "toolCall": {"name": tool_name, "args": tool_args},
        }
        if transcript_path:
            payload["transcriptPath"] = transcript_path
        if last_user_input is not None:
            payload["lastUserInput"] = last_user_input
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(HOOKS_DIR / "pre_tool_use_policy.py")],
            input=json.dumps(payload).encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=20,
        )
        raw_out = proc.stdout.decode("utf-8", errors="strict")
        self.assertTrue(raw_out.isascii(), f"Non-ASCII PreToolUse output: {raw_out!r}")
        parsed = json.loads(raw_out)
        self.assertIn(parsed.get("decision"), {"allow", "deny", "ask", "force_ask"})
        return proc.returncode, raw_out, parsed

    @staticmethod
    def _write_role_transcript(td_path: Path, role_id: str, *, extra_prefix: str = "") -> str:
        tx_path = td_path / f"{role_id}_transcript.jsonl"
        content = f"{extra_prefix}[TERUKIRDO_ROLE: {role_id}]\nExecute assigned task."
        entry = {"type": "USER_INPUT", "content": content}
        tx_path.write_text(json.dumps(entry) + "\n", encoding="utf-8")
        return str(tx_path)

    @staticmethod
    def _try_create_ntfs_junction(link_path: Path, target_path: Path) -> bool:
        if os.name != "nt":
            return False
        res = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return res.returncode == 0 and link_path.exists()

    @staticmethod
    def _try_create_symlink(link_path: Path, target_path: Path, *, target_is_directory: bool = False) -> bool:
        try:
            os.symlink(target_path, link_path, target_is_directory=target_is_directory)
            return os.path.lexists(link_path)
        except (OSError, NotImplementedError):
            return False

    def test_01_v164_23_slug_catalog_17_picker_models_1a_lock_and_live_agy_164(self):
        for catalog in (
            AGY_CLI_V160_CATALOG_MODELS,
            AGY_CLI_V161_CATALOG_MODELS,
            AGY_CLI_V162_CATALOG_MODELS,
            AGY_CLI_V163_CATALOG_MODELS,
            AGY_CLI_V164_CATALOG_MODELS,
        ):
            self.assertIsInstance(catalog, frozenset)
            self.assertEqual(len(catalog), 23)
        self.assertEqual(AGY_CLI_V164_CATALOG_MODELS, AGY_CLI_V163_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V164_CATALOG_MODELS, AGY_CLI_V162_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V164_CATALOG_MODELS, AGY_CLI_V161_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V164_CATALOG_MODELS, AGY_CLI_V160_CATALOG_MODELS)

        self.assertIsInstance(AGY_CLI_V164_GEMINI_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V164_GEMINI_MODELS), 17)
        self.assertIsInstance(AGY_CLI_V164_EXTERNAL_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V164_EXTERNAL_MODELS), 6)
        self.assertIsInstance(AGY_CLI_V164_HELIUM_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V164_HELIUM_MODELS), 4)
        self.assertTrue(AGY_CLI_V164_HELIUM_MODELS.issubset(AGY_CLI_V164_GEMINI_MODELS))
        self.assertEqual(len(AGY_CLI_V164_RETIRED_STANDALONE_SLUGS), 8)
        self.assertTrue(AGY_CLI_V164_CATALOG_MODELS.isdisjoint(AGY_CLI_V164_RETIRED_STANDALONE_SLUGS))
        self.assertEqual(
            AGY_CLI_V164_CATALOG_MODELS,
            AGY_CLI_V164_GEMINI_MODELS | AGY_CLI_V164_EXTERNAL_MODELS,
        )

        self.assertIsInstance(AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS), 17)
        self.assertEqual(
            AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS,
            AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS,
        )
        self.assertEqual(VALID_MODELS, {"inherit", "pro", "flash", "flash_lite"})
        self.assertTrue(AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS.isdisjoint(VALID_MODELS))
        self.assertEqual(AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH, 5)

        self.assertEqual(len(pre_hook.CANONICAL_ROLE_MODELS), 9)
        for role_id, expected_tier in pre_hook.CANONICAL_ROLE_MODELS.items():
            prompt = (
                f"/agent-legion\n[TERUKIRDO_ROLE: {role_id}]\nRun task."
                if role_id == "legion-commander"
                else f"[TERUKIRDO_ROLE: {role_id}]\nRun task."
            )
            payload = {"lastUserInput": "/agent-legion run"} if role_id == "legion-commander" else {}
            dec, reason = pre_hook.check_subagent_invocation(
                {"TypeName": "self", "Model": expected_tier, "Role": role_id, "Prompt": prompt},
                payload,
            )
            self.assertEqual(dec, "allow", f"Expected allow for {role_id} ({expected_tier}): {reason}")
            for picker_model in sorted(AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS):
                dec, reason = pre_hook.check_subagent_invocation(
                    {"TypeName": "self", "Model": picker_model, "Role": role_id, "Prompt": prompt},
                    payload,
                )
                self.assertEqual(
                    dec,
                    "deny",
                    f"Picker display model {picker_model!r} must deny on canonical {role_id}: {reason}",
                )

        agy_bin = shutil.which("agy")
        if agy_bin:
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
            except (OSError, subprocess.TimeoutExpired) as exc:
                self.skipTest(f"agy --version unavailable: {exc}")
            self.assertEqual(ver_res.returncode, 0, ver_res.stderr)
            ver_m = re.search(r"(\d+)\.(\d+)\.(\d+)", ver_res.stdout)
            if ver_m is None:
                self.fail(f"Unparseable agy --version: {ver_res.stdout!r}")
            ver_tuple = tuple(int(g) for g in ver_m.groups())
            self.assertGreaterEqual(ver_tuple, (1, 6, 4))

            try:
                mod_res = subprocess.run(
                    [agy_bin, "models"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                )
            except (OSError, subprocess.TimeoutExpired):
                mod_res = None
            if mod_res is not None and mod_res.returncode == 0:
                ansi_clean = re.sub(r"\x1b\[[0-9;]*m", "", mod_res.stdout)
                slug_re = re.compile(r"\b((?:gemini|claude|gpt)-[a-z0-9.-]+)\b")
                live_slugs = {m.group(1) for m in slug_re.finditer(ansi_clean)}
                if live_slugs:
                    self.assertEqual(live_slugs, set(AGY_CLI_V164_CATALOG_MODELS))
                    self.assertTrue(live_slugs.isdisjoint(AGY_CLI_V164_RETIRED_STANDALONE_SLUGS))

    def test_02_subagent_depth_5_role_hierarchy_and_readonly_escalation_guard(self):
        self.assertEqual(pre_hook.MAX_LOCAL_SUBAGENT_NESTING_DEPTH, 5)
        self.assertEqual(
            pre_hook.ORCHESTRATOR_ROLES,
            frozenset({"legion-commander", "ralph-orchestrator"}),
        )
        self.assertEqual(len(pre_hook.LEAF_CANONICAL_ROLES), 7)

        # (a) Top-level caller (no role transcript) allows all 9 canonical roles
        for role_id, tier in pre_hook.CANONICAL_ROLE_MODELS.items():
            prompt = (
                f"/agent-legion\n[TERUKIRDO_ROLE: {role_id}]\nExecute."
                if role_id == "legion-commander"
                else f"[TERUKIRDO_ROLE: {role_id}]\nExecute."
            )
            payload = {"lastUserInput": "/agent-legion run"} if role_id == "legion-commander" else {}
            dec, reason = pre_hook.check_subagent_invocation(
                {"TypeName": "self", "Model": tier, "Role": role_id, "Prompt": prompt},
                payload,
            )
            self.assertEqual(dec, "allow", f"Top-level spawn of {role_id} failed: {reason}")

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)

            # (b) legion-commander transcript
            lc_tx = self._write_role_transcript(
                td_path, "legion-commander", extra_prefix="/agent-legion\n"
            )
            lc_payload = {"transcriptPath": lc_tx, "lastUserInput": "/agent-legion run"}
            dec, reason = pre_hook.check_subagent_invocation(
                {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "Ralph Orchestrator #1",
                    "Prompt": "[TERUKIRDO_ROLE: ralph-orchestrator]\nRun partition.",
                },
                lc_payload,
            )
            self.assertEqual(dec, "allow", f"legion-commander -> ralph-orchestrator failed: {reason}")
            dec, reason = pre_hook.check_subagent_invocation(
                {"TypeName": "research", "Role": "Codebase Researcher", "Prompt": "Scan docs."},
                lc_payload,
            )
            self.assertEqual(dec, "allow", f"legion-commander -> research failed: {reason}")

            lc_denied_calls = (
                {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "Legion Commander",
                    "Prompt": "/agent-legion\n[TERUKIRDO_ROLE: legion-commander]\nRecurse.",
                },
                {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "Helper",
                    "Prompt": "Untagged self call.",
                },
                {"TypeName": "browser", "Role": "Browser", "Prompt": "Open page."},
                {"TypeName": "image-generator", "Role": "Artist", "Prompt": "Draw diagram."},
            )
            for call_args in lc_denied_calls:
                dec, reason = pre_hook.check_subagent_invocation(call_args, lc_payload)
                self.assertEqual(
                    dec,
                    "deny",
                    f"legion-commander must deny {call_args!r}, got {dec!r}: {reason}",
                )

            # (c) ralph-orchestrator transcript
            ro_tx = self._write_role_transcript(td_path, "ralph-orchestrator")
            ro_payload = {
                "transcriptPath": ro_tx,
                "lastUserInput": "/agent-legion /codex /hermes go",
            }
            for leaf_role in sorted(pre_hook.LEAF_CANONICAL_ROLES):
                tier = pre_hook.CANONICAL_ROLE_MODELS[leaf_role]
                dec, reason = pre_hook.check_subagent_invocation(
                    {
                        "TypeName": "self",
                        "Model": tier,
                        "Role": leaf_role,
                        "Prompt": f"[TERUKIRDO_ROLE: {leaf_role}]\nExecute.",
                    },
                    ro_payload,
                )
                self.assertEqual(
                    dec,
                    "allow",
                    f"ralph-orchestrator -> {leaf_role} ({tier}) failed: {reason}",
                )
            dec, reason = pre_hook.check_subagent_invocation(
                {"TypeName": "research", "Role": "Scout", "Prompt": "Inspect codebase."},
                ro_payload,
            )
            self.assertEqual(dec, "allow", f"ralph-orchestrator -> research failed: {reason}")

            ro_denied_calls = (
                {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "Ralph Orchestrator",
                    "Prompt": "[TERUKIRDO_ROLE: ralph-orchestrator]\nRecurse.",
                },
                {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "Legion Commander",
                    "Prompt": "/agent-legion\n[TERUKIRDO_ROLE: legion-commander]\nEscalate.",
                },
                {
                    "TypeName": "self",
                    "Model": "flash",
                    "Role": "Helium Codex Operator",
                    "Prompt": "/codex run codex_worker.py",
                },
                {
                    "TypeName": "self",
                    "Model": "flash",
                    "Role": "Helium Hermes Operator",
                    "Prompt": "/hermes run hermes_worker.py",
                },
                {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "Untagged Helper",
                    "Prompt": "Do untagged work.",
                },
                {"TypeName": "browser", "Role": "Browser", "Prompt": "Open page."},
                {"TypeName": "image-generator", "Role": "Artist", "Prompt": "Draw diagram."},
            )
            for call_args in ro_denied_calls:
                dec, reason = pre_hook.check_subagent_invocation(call_args, ro_payload)
                self.assertEqual(
                    dec,
                    "deny",
                    f"ralph-orchestrator must deny {call_args!r}, got {dec!r}: {reason}",
                )

            # (d) Every one of the 7 LEAF_CANONICAL_ROLES transcripts (direct + subprocess)
            leaf_denied_calls = (
                {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "Helper",
                    "Prompt": "Untagged self call.",
                },
                {
                    "TypeName": "self",
                    "Model": "inherit",
                    "Role": "AGY Worker",
                    "Prompt": "[TERUKIRDO_ROLE: agy-worker]\nEscalate to write worker.",
                },
                {
                    "TypeName": "self",
                    "Model": "pro",
                    "Role": "First Reviewer",
                    "Prompt": "[TERUKIRDO_ROLE: first-reviewer]\nSpawn reviewer.",
                },
                {"TypeName": "browser", "Role": "Browser", "Prompt": "Browse web."},
                {"TypeName": "image-generator", "Role": "Artist", "Prompt": "Generate image."},
            )
            for leaf_role in sorted(pre_hook.LEAF_CANONICAL_ROLES):
                leaf_tx = self._write_role_transcript(td_path, leaf_role)
                leaf_payload = {"transcriptPath": leaf_tx}

                # Pure untagged research is allowed (direct + subprocess)
                research_args = {
                    "TypeName": "research",
                    "Role": "Codebase Researcher",
                    "Prompt": "Search definitions.",
                }
                dec, reason = pre_hook.check_subagent_invocation(research_args, leaf_payload)
                self.assertEqual(dec, "allow", f"Leaf {leaf_role} -> research failed: {reason}")
                rc, _, parsed = self._run_pre_hook_subprocess(
                    "invoke_subagent", research_args, transcript_path=leaf_tx
                )
                self.assertEqual(rc, 0)
                self.assertEqual(parsed["decision"], "allow", f"Subprocess leaf {leaf_role} research")

                for call_args in leaf_denied_calls:
                    dec, reason = pre_hook.check_subagent_invocation(call_args, leaf_payload)
                    self.assertEqual(
                        dec,
                        "deny",
                        f"Leaf {leaf_role} must deny {call_args!r}, got {dec!r}: {reason}",
                    )
                    rc, _, parsed = self._run_pre_hook_subprocess(
                        "invoke_subagent", call_args, transcript_path=leaf_tx
                    )
                    self.assertEqual(rc, 0)
                    self.assertEqual(
                        parsed["decision"],
                        "deny",
                        f"Subprocess leaf {leaf_role} must deny {call_args!r}, got {parsed!r}",
                    )

    def test_03_pre_tool_use_agy_settings_force_ask_23_two_arg_flags_and_zero_respond_json(self):
        self.assertIn("--settings", pre_hook.AGY_FORCE_ASK_FLAGS)
        self.assertIn("--settings", pre_hook.AGY_TWO_ARG_FLAGS)
        self.assertEqual(len(pre_hook.AGY_TWO_ARG_FLAGS), 23)

        settings_cmds = (
            'agy --settings "{}" -p "hi"',
            'agy --settings="{}" models',
            'agy -p "hi" --settings ./override.json',
            "agy -c --settings ./override.json",
        )
        for cmd in settings_cmds:
            dec, reason = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(
                dec, "force_ask", f"Write expected force_ask for {cmd!r}, got {dec!r}: {reason}"
            )
            rc, _, parsed = self._run_pre_hook_subprocess("run_command", {"CommandLine": cmd})
            self.assertEqual(rc, 0)
            self.assertEqual(
                parsed["decision"],
                "force_ask",
                f"Subprocess write expected force_ask for {cmd!r}, got {parsed!r}",
            )
            ro_dec, ro_reason = pre_hook.check_readonly_role_command(cmd, "first-reviewer")
            self.assertEqual(
                ro_dec, "deny", f"RO expected deny for {cmd!r}, got {ro_dec!r}: {ro_reason}"
            )

        for ok_cmd in ('agy --project server -p "ok"', 'agy -r install -p "ok"'):
            dec, reason = pre_hook.check_command_line(ok_cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(dec, "allow", f"Expected allow for {ok_cmd!r}: {reason}")

        policy_src = (HOOKS_DIR / "pre_tool_use_policy.py").read_text(encoding="utf-8")
        tree = ast.parse(policy_src, filename="pre_tool_use_policy.py")
        direct_respond_json = [
            getattr(node, "lineno", 0)
            for node in ast.walk(tree)
            if (isinstance(node, ast.Name) and node.id == "respond_json")
            or (isinstance(node, ast.Attribute) and node.attr == "respond_json")
        ]
        self.assertEqual(direct_respond_json, [], f"Direct respond_json lines: {direct_respond_json}")

    def test_04_plugin_auth_json_strict_rfc8259_and_provider_schema_validation(self):
        for ptype in ("oauth2", "api_key", "ssoproxy"):
            valid_bytes = json.dumps(
                {"providers": {f"prov_{ptype}": {"type": ptype, "domains": ["api.example.com"]}}}
            ).encode("utf-8")
            self.assertEqual(
                validate_plugin_auth_json_bytes(valid_bytes, "auth.json"),
                [],
                f"Valid {ptype} auth.json rejected",
            )

        invalid_payloads = (
            b'// line comment\n{"providers": {"gh": {"type": "oauth2", "domains": ["github.com"]}}}\n',
            b'/* block */ {"providers": {"gh": {"type": "oauth2", "domains": ["github.com"]}}}\n',
            b'{"providers": {"gh": {"type": "oauth2", "domains": ["github.com"],},}}\n',
            b'\xef\xbb\xbf{"providers": {"gh": {"type": "oauth2", "domains": ["github.com"]}}}\n',
            b'{"providers": {"gh": {"type": "oauth2", "domains": ["github.com"]}}}\x00',
            b"[]\n",
            b'{"providers": {"gh": {"type": "oauth2", "domains": ["github.com"]}}, "extraTop": 1}\n',
            b'{"providers": {"gh": {"type": "oauth2", "domains": ["github.com"], "badField": 1}}}\n',
            b'{"providers": {"gh": {"type": "oauth2"}}}\n',
            b'{"providers": {"gh": {"type": "oauth2", "domains": []}}}\n',
            b'{"providers": {"gh": {"type": "bad_type", "domains": ["github.com"]}}}\n',
        )
        for bad in invalid_payloads:
            errs = validate_plugin_auth_json_bytes(bad, "test_auth.json")
            self.assertTrue(errs, f"Expected validation error for invalid auth.json payload: {bad!r}")
            self.assertTrue(all("test_auth.json" in e for e in errs), errs)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "ws"
            root.mkdir()
            (root / ".antigravity-plugin").mkdir()
            (root / ".antigravity-plugin" / "plugin.json").write_text('{"name": "p"}\n', encoding="utf-8")
            valid_auth = json.dumps(
                {"providers": {"gh": {"type": "oauth2", "domains": ["github.com"]}}}
            ).encode("utf-8")
            (root / ".antigravity-plugin" / "auth.json").write_bytes(valid_auth)
            self.assertEqual(validate_optional_workspace_security_files(root), [])

            # Escaping symlink or NTFS junction check on auth.json
            outside = Path(td) / "outside_dir"
            outside.mkdir()
            outside_auth = outside / "auth.json"
            outside_auth.write_bytes(valid_auth)

            link_ws = Path(td) / "link_ws"
            link_ws.mkdir()
            (link_ws / "plugin.json").write_text('{"name": "p"}\n', encoding="utf-8")
            auth_link = link_ws / "auth.json"
            if self._try_create_symlink(auth_link, outside_auth):
                try:
                    self.assertTrue(validate_optional_workspace_security_files(link_ws))
                finally:
                    auth_link.unlink()
            else:
                junc_dir = link_ws / ".antigravity-plugin"
                if self._try_create_ntfs_junction(junc_dir, outside):
                    try:
                        self.assertTrue(validate_optional_workspace_security_files(link_ws))
                    finally:
                        os.rmdir(junc_dir)

            # Cross-check with live agy 1.6.4 plugin validate --json
            agy_bin = shutil.which("agy")
            if agy_bin:
                live_plug = Path(td) / "live_plug"
                live_plug.mkdir()
                (live_plug / "plugin.json").write_text(
                    '{"name": "tmp-v164-auth-check", "version": "1.0.0"}\n',
                    encoding="utf-8",
                )
                (live_plug / "auth.json").write_text(
                    '// comment forbidden in strict auth.json\n'
                    '{"providers": {"bad": {"type": "bad_type", "domains": ["example.com"]}}}\n',
                    encoding="utf-8",
                )
                try:
                    val_res = subprocess.run(
                        [agy_bin, "plugin", "validate", str(live_plug), "--json"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=30,
                    )
                except (OSError, subprocess.TimeoutExpired):
                    val_res = None
                if val_res is not None and val_res.stdout.strip():
                    report = json.loads(val_res.stdout)
                    components = report.get("components", {})
                    self.assertIn("themes", components, f"Expected 'themes' in components: {report}")
                    findings = report.get("findings", [])
                    self.assertTrue(
                        any("auth.json" in str(f.get("file", "")) or "auth.json" in str(f.get("message", "")) for f in findings),
                        f"Expected auth.json finding from live agy 1.6.4 plugin validate: {report}",
                    )

    def test_05_plugin_themes_json_validation_and_confined_plugin_dir_reparse_guard(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            ws = td_path / "ws"
            ws.mkdir()
            (ws / "plugin.json").write_text('{"name": "theme-plugin"}\n', encoding="utf-8")
            themes_dir = ws / "themes"
            themes_dir.mkdir()
            (themes_dir / "t1.json").write_text('{"id": "midnight", "name": "Midnight"}\n', encoding="utf-8")
            (themes_dir / "t2.json").write_text('{"name": "Daylight"}\n', encoding="utf-8")
            agents_themes = ws / ".agents" / "themes"
            agents_themes.mkdir(parents=True)
            (agents_themes / "a1.json").write_text('{"id": "solar"}\n', encoding="utf-8")
            self.assertEqual(validate_optional_workspace_security_files(ws), [])

            # Blank id
            (themes_dir / "bad.json").write_text('{"id": "   "}\n', encoding="utf-8")
            self.assertTrue(validate_optional_workspace_security_files(ws))
            # Non-string id
            (themes_dir / "bad.json").write_text('{"id": 123}\n', encoding="utf-8")
            self.assertTrue(validate_optional_workspace_security_files(ws))
            # Duplicate id across t1.json and bad.json
            (themes_dir / "bad.json").write_text('{"id": "midnight"}\n', encoding="utf-8")
            self.assertTrue(validate_optional_workspace_security_files(ws))
            # Invalid JSON / comment
            (themes_dir / "bad.json").write_text('// comment\n{"id": "ok"}\n', encoding="utf-8")
            self.assertTrue(validate_optional_workspace_security_files(ws))
            # UTF-8 BOM
            (themes_dir / "bad.json").write_bytes(b'\xef\xbb\xbf{"id": "bom"}\n')
            self.assertTrue(validate_optional_workspace_security_files(ws))
            # Oversized > MAX_PLUGIN_THEME_BYTES (1 MiB + 1 B)
            oversized = b'{"id": "big", "pad": "' + (b"x" * MAX_PLUGIN_THEME_BYTES) + b'"}'
            self.assertGreater(len(oversized), MAX_PLUGIN_THEME_BYTES)
            (themes_dir / "bad.json").write_bytes(oversized)
            self.assertTrue(validate_optional_workspace_security_files(ws))
            (themes_dir / "bad.json").unlink()
            self.assertEqual(validate_optional_workspace_security_files(ws), [])

            # Symlink/junction theme file or dir
            outside_theme = td_path / "ext_theme.json"
            outside_theme.write_text('{"id": "ext"}\n', encoding="utf-8")
            sym_theme = themes_dir / "ext_link.json"
            if self._try_create_symlink(sym_theme, outside_theme):
                try:
                    self.assertTrue(validate_optional_workspace_security_files(ws))
                finally:
                    sym_theme.unlink()
            else:
                outside_tdir = td_path / "ext_tdir"
                outside_tdir.mkdir()
                (outside_tdir / "e.json").write_text('{"id": "e"}\n', encoding="utf-8")
                junc_t = themes_dir / "sub_junc"
                if self._try_create_ntfs_junction(junc_t, outside_tdir):
                    try:
                        self.assertTrue(validate_optional_workspace_security_files(ws))
                    finally:
                        os.rmdir(junc_t)

            # Confined .antigravity-plugin / .gemini-plugin dir reparse guard even WITHOUT plugin.json inside
            empty_outside = td_path / "empty_outside_plugin_dir"
            empty_outside.mkdir()
            for plugin_dir_name in (".antigravity-plugin", ".gemini-plugin"):
                pws = td_path / f"ws_{plugin_dir_name.strip('.')}"
                pws.mkdir()
                link_dir = pws / plugin_dir_name
                created = self._try_create_ntfs_junction(link_dir, empty_outside) or self._try_create_symlink(
                    link_dir, empty_outside, target_is_directory=True
                )
                if created:
                    try:
                        errs = validate_optional_workspace_security_files(pws)
                        self.assertTrue(
                            errs,
                            f"Escaping {plugin_dir_name} dir without plugin.json must fail validation",
                        )
                    finally:
                        if os.name == "nt" and os.path.isdir(link_dir):
                            os.rmdir(link_dir)
                        else:
                            link_dir.unlink()
                else:
                    link_dir.mkdir()
                    with mock.patch("validate_harness._is_symlink_or_junction", side_effect=lambda p: p == link_dir):
                        errs = validate_optional_workspace_security_files(pws)
                        self.assertTrue(errs, f"Mocked reparse {plugin_dir_name} must fail validation")

    def test_06_mcp_http_oauth_canonical_url_no_credential_echo_and_framing_header_guard(self):
        self.assertEqual(MAX_MCP_HTTP_HEADER_BYTES, 8192)
        self.assertEqual(
            FORBIDDEN_MCP_HTTP_FRAMING_HEADERS,
            frozenset(
                {
                    "host",
                    "content-length",
                    "transfer-encoding",
                    "connection",
                    "keep-alive",
                    "upgrade",
                    "te",
                    "trailer",
                }
            ),
        )

        valid_servers = (
            {"url": "https://api.example.com/mcp", "headers": {"Authorization": "Bearer ok"}},
            {"serverUrl": "http://127.0.0.1:8080/mcp"},
            {"httpUrl": "unix:///tmp/mcp.sock"},
            {"command": "echo", "args": ["ok"]},
        )
        for srv in valid_servers:
            self.assertEqual(
                validate_mcp_server_http_security("good", srv, "mcp_config.json"),
                [],
                f"Valid MCP server config rejected: {srv!r}",
            )

        secret_url = "https://user:superSecretToken99@example.com/mcp"
        cred_errs = validate_mcp_server_http_security("cred", {"url": secret_url}, "mcp_config.json")
        self.assertTrue(cred_errs, "Embedded credentials URL must be rejected")
        for err in cred_errs:
            self.assertNotIn("superSecretToken99", err, "Secret leaked in MCP error message!")
            self.assertNotIn("user:superSecretToken99@example.com", err, "Netloc leaked in MCP error!")

        bad_url_configs = (
            {"url": "https://example.com:/mcp"},
            {"url": "http://[::1]:/mcp"},
            {"url": "https://example.com:70000/mcp"},
            {"url": "https://ex\u00e4mple.com/mcp"},
            {"url": "ftp://example.com/mcp"},
        )
        for bad_cfg in bad_url_configs:
            errs = validate_mcp_server_http_security("badurl", bad_cfg, "mcp_config.json")
            self.assertTrue(errs, f"Invalid MCP URL must be rejected: {bad_cfg!r}")

        bad_header_configs = [
            {"url": "https://api.example.com/mcp", "headers": {"X-Inject": "val\r\nEvil: 1"}},
            {"url": "https://api.example.com/mcp", "headers": {"X-Null": "val\x00x"}},
            {"url": "https://api.example.com/mcp", "headers": {"X-Big": "A" * MAX_MCP_HTTP_HEADER_BYTES}},
            *(
                {"url": "https://api.example.com/mcp", "headers": {hdr.title(): "x"}}
                for hdr in sorted(FORBIDDEN_MCP_HTTP_FRAMING_HEADERS)
            ),
        ]
        for bad_h in bad_header_configs:
            errs = validate_mcp_server_http_security("badhdr", bad_h, "mcp_config.json")
            self.assertTrue(errs, f"Invalid MCP header must be rejected: {bad_h!r}")

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / ".antigravity-plugin").mkdir()
            (ws / ".antigravity-plugin" / "mcp_config.json").write_text(
                json.dumps({"mcpServers": {"s": {"url": secret_url}}}),
                encoding="utf-8",
            )
            ws_errs = validate_optional_workspace_security_files(ws)
            self.assertTrue(ws_errs)
            for err in ws_errs:
                self.assertNotIn("superSecretToken99", err)
                self.assertNotIn("user:superSecretToken99@example.com", err)

    def test_07_symlinked_workspace_rule_includes_and_downstream_sync_harness_e2e(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            real_ws = td_path / "real_ws"
            (real_ws / "docs").mkdir(parents=True)
            (real_ws / "docs" / "note.md").write_text("# Valid note\n", encoding="utf-8")

            outside = td_path / "outside_rules"
            outside.mkdir()
            (outside / "secret.md").write_text("# Outside secret\n", encoding="utf-8")

            agents_valid = "---\ndescription: \"Valid workspace\"\n---\n\nSee @[Doc](docs/note.md).\n"
            (real_ws / "AGENTS.md").write_text(agents_valid, encoding="utf-8")

            alias_ws = td_path / "alias_ws"
            alias_created = self._try_create_ntfs_junction(alias_ws, real_ws) or self._try_create_symlink(
                alias_ws, real_ws, target_is_directory=True
            )
            test_ws = alias_ws if alias_created else real_ws
            try:
                self.assertEqual(
                    _validate_workspace_rule_includes(
                        test_ws / "AGENTS.md", agents_valid, test_ws, "AGENTS.md"
                    ),
                    [],
                )
                self.assertEqual(validate_agents_md(test_ws), [])

                junc_dir = real_ws / "junc_dir"
                junc_created = self._try_create_ntfs_junction(junc_dir, outside) or self._try_create_symlink(
                    junc_dir, outside, target_is_directory=True
                )
                agents_escape = "---\ndescription: \"Escaping include\"\n---\n\nSee @[Escape](junc_dir/secret.md).\n"
                (real_ws / "AGENTS.md").write_text(agents_escape, encoding="utf-8")
                if junc_created:
                    try:
                        esc_errs = _validate_workspace_rule_includes(
                            test_ws / "AGENTS.md", agents_escape, test_ws, "AGENTS.md"
                        )
                        self.assertTrue(esc_errs, "Escaping junction include must fail _validate_workspace_rule_includes")
                        self.assertTrue(validate_agents_md(test_ws), "Escaping junction include must fail validate_agents_md")
                    finally:
                        if os.name == "nt" and os.path.isdir(junc_dir):
                            os.rmdir(junc_dir)
                        else:
                            junc_dir.unlink()
                else:
                    junc_dir.mkdir()
                    (junc_dir / "secret.md").write_text("# mock\n", encoding="utf-8")
                    with mock.patch(
                        "validate_harness._check_workspace_containment_no_escape",
                        return_value=["Workspace rule include escapes workspace boundary"],
                    ):
                        self.assertTrue(
                            _validate_workspace_rule_includes(
                                test_ws / "AGENTS.md", agents_escape, test_ws, "AGENTS.md"
                            )
                        )
            finally:
                if alias_created:
                    if os.name == "nt" and os.path.isdir(alias_ws):
                        os.rmdir(alias_ws)
                    elif os.path.lexists(alias_ws):
                        alias_ws.unlink()

            # Downstream sync_harness E2E with custom skill + AGENTS.md PROJECT-CUSTOM preservation
            downstream = td_path / "downstream_proj"
            downstream.mkdir()
            custom_skill = downstream / ".agents" / "skills" / "custom-v164-skill" / "SKILL.md"
            custom_skill.parent.mkdir(parents=True)
            custom_skill.write_text(
                "---\n"
                "name: custom-v164-skill\n"
                "description: Custom downstream skill preserved during v1.6.4 sync.\n"
                "---\n\n"
                "# Custom v1.6.4 Skill\n\nBody.\n",
                encoding="utf-8",
            )
            custom_block = (
                "\n<!-- PROJECT-CUSTOM:START -->\n"
                "## Downstream Custom Block\n"
                "Keep this custom note.\n"
                "<!-- PROJECT-CUSTOM:END -->\n"
            )
            (downstream / "AGENTS.md").write_text(
                '---\ndescription: "Old downstream"\n---\n\n# Old\n' + custom_block,
                encoding="utf-8",
            )

            ok, stats = sync_harness(REPO_ROOT, downstream, run_verification=True)
            self.assertTrue(ok, f"sync_harness failed: {stats.get('errors')}")
            self.assertEqual(stats["errors"], [])
            self.assertEqual(validate_harness(strict=True, base_dir=downstream), [])
            self.assertTrue(custom_skill.is_file())
            self.assertIn("Keep this custom note.", (downstream / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertIn(
                "AGY_CLI_V164_CATALOG_MODELS",
                (downstream / "scripts" / "harness" / "validate_harness.py").read_text(encoding="utf-8"),
            )

    def test_08_ssot_budgets_pinned_tokens_28_untouched_baseline_zero_diff_196_badge_and_hygiene(self):
        spec_res = subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                str(
                    REPO_ROOT
                    / ".agents"
                    / "skills"
                    / "ultimate-make"
                    / "scripts"
                    / "validate_spec_lock.py"
                ),
                "--spec",
                "docs/specs/20261227_cli_v164_alignment.spec.md",
            ],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        self.assertEqual(spec_res.returncode, 0, f"{spec_res.stdout}\n{spec_res.stderr}")
        self.assertEqual(validate_harness(strict=True, base_dir=str(REPO_ROOT)), [])

        agents_raw = (REPO_ROOT / "AGENTS.md").read_bytes()
        self.assertFalse(agents_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(agents_raw), 19200)
        self.assertLessEqual(len(agents_raw), AGENTS_MD_TEMPLATE_BUDGET_BYTES)
        fc_offset = agents_raw.find(b"## Final Control")
        ap_offset = agents_raw.find(b"APPROVED FOR COMMIT ONLY")
        self.assertGreater(fc_offset, 0)
        self.assertLess(fc_offset, 14000)
        self.assertGreater(ap_offset, 0)
        self.assertLess(ap_offset, 14000)
        agents_text = agents_raw.decode("utf-8")
        self.assertEqual(len(AGENTS_MD_66_PINNED_TOKENS), 66)
        for tok in AGENTS_MD_66_PINNED_TOKENS:
            self.assertIn(tok, agents_text, f"AGENTS.md missing pinned token: {tok!r}")
        for tok in ("v1.6.3", "v1.6.4", "AGY_CLI_V164_CATALOG_MODELS"):
            self.assertIn(tok, agents_text, f"AGENTS.md missing {tok!r}")

        safety_raw = (REPO_ROOT / ".agents" / "rules" / "safety.md").read_bytes()
        self.assertFalse(safety_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(safety_raw), 21500)
        safety_text = safety_raw.decode("utf-8")
        self.assertEqual(len(SAFETY_MD_21_PINNED_TOKENS), 21)
        for tok in SAFETY_MD_21_PINNED_TOKENS:
            self.assertIn(tok, safety_text, f"safety.md missing pinned token: {tok!r}")
        for tok in ("v1.6.3", "v1.6.4"):
            self.assertIn(tok, safety_text, f"safety.md missing {tok!r}")

        roles_skill_text = (
            REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md"
        ).read_text(encoding="utf-8")
        roles_parts = roles_skill_text.split("---", 2)
        self.assertEqual(len(roles_parts), 3)
        self.assertLess(len(roles_parts[2].lstrip().encode("utf-8")), 24000)

        hermes_skill_text = (
            REPO_ROOT / "docs" / "harness" / "slash-skills" / "hermes" / "SKILL.md"
        ).read_text(encoding="utf-8")
        fm_match = re.match(r"^---\r?\n.*?\r?\n---\r?\n", hermes_skill_text, re.DOTALL)
        self.assertIsNotNone(fm_match)
        assert fm_match is not None
        self.assertLessEqual(len(fm_match.group(0).encode("utf-8")), 450)

        multi_dispatch_text = (
            REPO_ROOT / "docs" / "harness" / "multi-engine-dispatch.md"
        ).read_text(encoding="utf-8")
        self.assertNotIn("gemini-pro-orchestrator-argon", multi_dispatch_text)
        self.assertNotIn("Opus 5.5", multi_dispatch_text)
        self.assertNotIn("Sonnet 5.5", multi_dispatch_text)

        skill_md_files = sorted((REPO_ROOT / ".agents" / "skills").rglob("*.md")) + sorted(
            (REPO_ROOT / "docs" / "harness" / "slash-skills").rglob("*.md")
        )
        for md_path in skill_md_files:
            if "skillopt-engine" in md_path.parts:
                continue
            rel_md = md_path.relative_to(REPO_ROOT).as_posix()
            s_text = md_path.read_text(encoding="utf-8")
            for forbidden in (*FORBIDDEN_SKILL_PATTERNS, "gemini-pro-orchestrator-argon", "Opus 5.5", "Sonnet 5.5"):
                self.assertNotIn(forbidden, s_text, f"Forbidden pattern {forbidden!r} in {rel_md}")

        self.assertEqual(len(UNTOUCHED_28_BASELINE_TEST_FILES), 28)
        for fname in UNTOUCHED_28_BASELINE_TEST_FILES:
            self.assertTrue((REPO_ROOT / "tests" / "harness" / fname).is_file(), fname)

        protected_paths = [
            *(f"tests/harness/{fname}" for fname in UNTOUCHED_28_BASELINE_TEST_FILES),
            "scripts/harness/sync_harness.py",
            "scripts/harness/codex_worker.py",
            "scripts/hermes_disasm.py",
            "scripts/hermes_guest.py",
            ".agents/hooks/common.py",
            ".agents/hooks/post_tool_use_review.py",
            ".agents/hooks/stop_quality_gate.py",
            ".agents/hooks.json",
            ".agents/skills.json",
            ".agents/schemas/hermes_worker_envelope.schema.json",
            ".agents/schemas/hermes_review_verdict.schema.json",
            ".agents/rules/documentation.md",
            ".agents/rules/evidence.md",
            ".agents/rules/planning.md",
            *(f".agents/skills/terukirdo-roles/personas/{role}.md" for role in EXPECTED_AGENTS),
        ]

        if (REPO_ROOT / ".git").exists():
            head_res = subprocess.run(
                ["git", "-c", "core.fsmonitor=false", "rev-parse", "HEAD"],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(head_res.returncode, 0, head_res.stderr)
            if head_res.stdout.strip() == V164_PRE_COMMIT_BASE_HEAD:
                protected_paths.append("scripts/harness/hermes_worker.py")
            res = subprocess.run(
                [
                    "git",
                    "-c",
                    "core.fsmonitor=false",
                    "diff",
                    "--name-only",
                    "HEAD",
                    "--",
                    *protected_paths,
                ],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            modified = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
            self.assertEqual(modified, [], f"Protected 0-diff files modified against HEAD: {modified}")

            staged_cache = subprocess.run(
                [
                    "git",
                    "-c",
                    "core.fsmonitor=false",
                    "diff",
                    "--cached",
                    "--name-only",
                    "--",
                    ".terkirdo_pre_cache.md",
                ],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(staged_cache.returncode, 0, staged_cache.stderr)
            self.assertEqual(staged_cache.stdout.strip(), "", ".terkirdo_pre_cache.md must remain unstaged")

        self.assertFalse((HOOKS_DIR / "__pycache__").exists())
        self.assertTrue(hook_common.sys.dont_write_bytecode)

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 196)

        readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)
        self.assertNotIn("/codesearch", readme_text)

        skip_dirs = {
            ".git",
            ".jj",
            "venv",
            ".venv",
            "node_modules",
            "__pycache__",
            ".pytest_cache",
        }
        bom_violations: list[str] = []
        uri_violations: list[str] = []
        for path in sorted(REPO_ROOT.rglob("*")):
            if not path.is_file() or any(part in skip_dirs for part in path.parts):
                continue
            if path.suffix.lower() in {".md", ".py", ".json", ".txt"}:
                rel_p = path.relative_to(REPO_ROOT).as_posix()
                raw_b = path.read_bytes()
                if raw_b.startswith(b"\xef\xbb\xbf"):
                    bom_violations.append(rel_p)
                if path.suffix.lower() == ".md":
                    md_text = raw_b.decode("utf-8", errors="replace")
                    for m in LOCAL_FILE_URI_RE.finditer(md_text):
                        uri_violations.append(f"{rel_p}: {m.group(0)}")
        self.assertEqual(bom_violations, [], f"UTF-8 BOM detected: {bom_violations}")
        self.assertEqual(uri_violations, [], f"Local three-slash file: URIs detected: {uri_violations}")

        allowed_modules = set(sys.stdlib_module_names) | {
            "common",
            "codex_worker",
            "hermes_worker",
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
            + [
                REPO_ROOT
                / ".agents"
                / "skills"
                / "ultimate-make"
                / "scripts"
                / "validate_spec_lock.py"
            ]
        )
        for py_path in core_py_files:
            rel_py = py_path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=rel_py)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertIn(
                            alias.name.split(".")[0],
                            allowed_modules,
                            f"Non-stdlib import '{alias.name}' in {rel_py}",
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertIn(
                        node.module.split(".")[0],
                        allowed_modules,
                        f"Non-stdlib from-import '{node.module}' in {rel_py}",
                    )

        for ledger_rel in ("MEMORY.md", "docs/Terukirdo_Trajectory.txt", "docs/handoff/current-state.md"):
            self.assertIn(
                "SPEC-20261227-CLI-V164-ALIGNMENT",
                (REPO_ROOT / ledger_rel).read_text(encoding="utf-8"),
                f"{ledger_rel} missing SPEC-20261227-CLI-V164-ALIGNMENT",
            )


if __name__ == "__main__":
    unittest.main()
