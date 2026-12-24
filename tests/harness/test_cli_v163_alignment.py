#!/usr/bin/env python3
"""Canonical Regression & Security Suite for SPEC-20261224-CLI-V163-ALIGNMENT."""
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

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"

if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

import common as hook_common  # noqa: E402
import hermes_worker  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
from validate_harness import (  # noqa: E402
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    AGY_CLI_V160_CATALOG_MODELS,
    AGY_CLI_V161_CATALOG_MODELS,
    AGY_CLI_V162_CATALOG_MODELS,
    AGY_CLI_V162_EXTERNAL_MODELS,
    AGY_CLI_V162_GEMINI_MODELS,
    AGY_CLI_V162_HELIUM_MODELS,
    AGY_CLI_V162_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS,
    AGY_CLI_V163_CATALOG_MODELS,
    AGY_CLI_V163_EXTERNAL_MODELS,
    AGY_CLI_V163_GEMINI_MODELS,
    AGY_CLI_V163_HELIUM_MODELS,
    AGY_CLI_V163_RETIRED_STANDALONE_SLUGS,
    EXPECTED_AGENTS,
    FORBIDDEN_SKILL_PATTERNS,
    VALID_MODELS,
    parse_jsonc_bytes,
    validate_harness,
    validate_optional_workspace_security_files,
)

V163_ALIGNMENT_COMMIT_HEAD = "7453e4e928c9c9ddc52d29d7a8fc7895dd9d7172"

UNTOUCHED_27_BASELINE_TEST_FILES = (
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


class TestCliV163Alignment(unittest.TestCase):
    """8-test canonical verification suite for SPEC-20261224-CLI-V163-ALIGNMENT."""

    def _run_pre_hook_subprocess(
        self,
        tool_name: str,
        tool_args: dict,
        *,
        cwd: str | None = None,
        transcript_path: str | None = None,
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
    def _write_role_transcript(td_path: Path, role_id: str) -> str:
        tx_path = td_path / f"{role_id}_transcript.jsonl"
        entry = {
            "type": "USER_INPUT",
            "content": f"[TERUKIRDO_ROLE: {role_id}]\nExecute assigned verification task.",
        }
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

    def test_01_v162_v163_23_slug_catalog_17_picker_models_and_1a_canonical_4_tier_lock(self):
        for catalog in (
            AGY_CLI_V160_CATALOG_MODELS,
            AGY_CLI_V161_CATALOG_MODELS,
            AGY_CLI_V162_CATALOG_MODELS,
            AGY_CLI_V163_CATALOG_MODELS,
        ):
            self.assertIsInstance(catalog, frozenset)
            self.assertEqual(len(catalog), 23)
        self.assertEqual(AGY_CLI_V163_CATALOG_MODELS, AGY_CLI_V162_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V163_CATALOG_MODELS, AGY_CLI_V161_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V163_CATALOG_MODELS, AGY_CLI_V160_CATALOG_MODELS)

        self.assertIsInstance(AGY_CLI_V163_GEMINI_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V163_GEMINI_MODELS), 17)
        self.assertEqual(AGY_CLI_V163_GEMINI_MODELS, AGY_CLI_V162_GEMINI_MODELS)
        self.assertEqual(len(AGY_CLI_V163_EXTERNAL_MODELS), 6)
        self.assertEqual(AGY_CLI_V163_EXTERNAL_MODELS, AGY_CLI_V162_EXTERNAL_MODELS)
        self.assertEqual(len(AGY_CLI_V163_RETIRED_STANDALONE_SLUGS), 8)
        self.assertEqual(AGY_CLI_V163_RETIRED_STANDALONE_SLUGS, AGY_CLI_V162_RETIRED_STANDALONE_SLUGS)
        self.assertIsInstance(AGY_CLI_V163_HELIUM_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V163_HELIUM_MODELS), 4)
        self.assertEqual(AGY_CLI_V163_HELIUM_MODELS, AGY_CLI_V162_HELIUM_MODELS)
        self.assertTrue(AGY_CLI_V163_HELIUM_MODELS.issubset(AGY_CLI_V163_GEMINI_MODELS))
        self.assertTrue(AGY_CLI_V163_CATALOG_MODELS.isdisjoint(AGY_CLI_V163_RETIRED_STANDALONE_SLUGS))
        self.assertEqual(
            AGY_CLI_V163_CATALOG_MODELS,
            AGY_CLI_V163_GEMINI_MODELS | AGY_CLI_V163_EXTERNAL_MODELS,
        )

        expected_picker = frozenset(
            {
                "Gemini Neon (Low)",
                "Gemini Neon (Medium)",
                "Gemini Neon (High)",
                "Gemini Neon (XHigh)",
                "Gemini Carbon (Low)",
                "Gemini Carbon (Medium)",
                "Gemini Carbon (High)",
                "Gemini Helium (Low)",
                "Gemini Helium (Medium)",
                "Gemini Helium (High)",
                "Gemini Helium (XHigh)",
                "Gemini Hydrogen (Low)",
                "Gemini Hydrogen (Medium)",
                "Gemini Hydrogen (High)",
                "Gemini Hydrogen (XHigh)",
                "Orchestrator (Carbon)",
                "Orchestrator (Neon)",
            }
        )
        self.assertIsInstance(AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS), 17)
        self.assertEqual(AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS, expected_picker)
        self.assertEqual(VALID_MODELS, {"inherit", "pro", "flash", "flash_lite"})
        self.assertTrue(AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS.isdisjoint(VALID_MODELS))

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
            self.assertEqual(
                dec,
                "allow",
                f"Canonical 4-tier lock failed for {role_id} ({expected_tier}): {reason}",
            )
            for picker_model in sorted(AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS):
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
            self.assertGreaterEqual(ver_tuple, (1, 6, 3))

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
                    self.assertEqual(live_slugs, set(AGY_CLI_V163_CATALOG_MODELS))
                    self.assertTrue(live_slugs.isdisjoint(AGY_CLI_V163_RETIRED_STANDALONE_SLUGS))

    def test_02_pre_tool_use_agy_boolean_c_desync_closure_and_23_two_arg_flag_consumption(self):
        self.assertNotIn("-c", pre_hook.AGY_TWO_ARG_FLAGS)
        self.assertEqual(len(pre_hook.AGY_TWO_ARG_FLAGS), 23)
        self.assertTrue(
            {
                "--agent",
                "--input-format",
                "--json-schema",
                "--log-file",
                "--print-timeout",
                "--project",
                "-r",
                "--resume",
            }.issubset(pre_hook.AGY_TWO_ARG_FLAGS)
        )

        force_ask_commands = (
            "agy -c server start",
            "agy -c remote-control start",
            "agy -c install",
            "agy -c update",
            "agy -c logout",
            "agy -c mic-serve",
            "agy -c conversations clean",
            "agy -c plugin install foo",
            "agy -c mcp add bar",
        )
        allow_commands = (
            'agy --project server -p "status"',
            'agy -r install -p "resume"',
            'agy -rserver -p "resume"',
            'agy --resume update -p "resume"',
            'agy --agent update -p "hello"',
            "agy --log-file logout.log models",
            'agy --print-timeout 30s -p "ping"',
            'agy --input-format stream-json --output-format stream-json -p "ping"',
            'agy --json-schema "{}" -p "ping"',
        )

        for cmd in force_ask_commands:
            dec, reason = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(dec, "force_ask", f"Expected Write force_ask for {cmd!r}, got {dec!r}: {reason}")
            rc, _, parsed = self._run_pre_hook_subprocess("run_command", {"CommandLine": cmd})
            self.assertEqual(rc, 0)
            self.assertEqual(
                parsed["decision"],
                "force_ask",
                f"Subprocess expected force_ask for {cmd!r}, got {parsed!r}",
            )

        for cmd in allow_commands:
            dec, reason = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(dec, "allow", f"Expected Write allow for {cmd!r}, got {dec!r}: {reason}")
            rc, _, parsed = self._run_pre_hook_subprocess("run_command", {"CommandLine": cmd})
            self.assertEqual(rc, 0)
            self.assertEqual(
                parsed["decision"],
                "allow",
                f"Subprocess expected allow for {cmd!r}, got {parsed!r}",
            )

    def test_03_pre_tool_use_plugin_mcp_write_force_ask_ro_plugins_agents_allow_and_zero_respond_json(self):
        write_force_ask_commands = (
            "agy plugin install foo",
            "agy plugin uninstall foo",
            "agy plugin enable foo",
            "agy plugin disable foo",
            "agy plugin import ./bar",
            "agy plugins install foo",
            "agy plugins uninstall foo",
            "agy plugins enable foo",
            "agy plugins disable foo",
            "agy plugins import ./bar",
            "agy mcp add srv",
            "agy mcp remove srv",
            "agy mcp enable srv",
            "agy mcp disable srv",
        )
        write_allow_commands = (
            "agy plugin validate",
            "agy plugins validate . --strict --json",
            "agy plugin list",
            "agy plugins list",
            "agy mcp list",
            "agy plugin install --help",
            "agy mcp add --help",
        )
        for cmd in write_force_ask_commands:
            dec, reason = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(dec, "force_ask", f"Expected Write force_ask for {cmd!r}, got {dec!r}: {reason}")
        for cmd in write_allow_commands:
            dec, reason = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(dec, "allow", f"Expected Write allow for {cmd!r}, got {dec!r}: {reason}")

        ro_allow_commands = (
            "agy plugin validate",
            "agy plugins validate",
            "agy plugins validate . --strict --json",
            "agy agents",
            "agy agent",
            "agy agents --json",
        )
        ro_deny_commands = (
            "agy plugins install x",
            "agy plugin list",
            "agy mcp list",
            "agy mcp add x",
            "agy agents --hub",
        )
        for cmd in ro_allow_commands:
            dec, reason = pre_hook.check_readonly_role_command(cmd, "first-reviewer")
            self.assertEqual(dec, "allow", f"Expected RO allow for {cmd!r}, got {dec!r}: {reason}")
        for cmd in ro_deny_commands:
            dec, reason = pre_hook.check_readonly_role_command(cmd, "first-reviewer")
            self.assertEqual(dec, "deny", f"Expected RO deny for {cmd!r}, got {dec!r}: {reason}")

        with tempfile.TemporaryDirectory() as td:
            ro_tx = self._write_role_transcript(Path(td), "first-reviewer")
            for cmd in ro_allow_commands:
                rc, _, parsed = self._run_pre_hook_subprocess(
                    "run_command", {"CommandLine": cmd}, transcript_path=ro_tx
                )
                self.assertEqual(rc, 0)
                self.assertEqual(
                    parsed["decision"],
                    "allow",
                    f"Subprocess RO expected allow for {cmd!r}, got {parsed!r}",
                )
            for cmd in ro_deny_commands:
                rc, _, parsed = self._run_pre_hook_subprocess(
                    "run_command", {"CommandLine": cmd}, transcript_path=ro_tx
                )
                self.assertEqual(rc, 0)
                self.assertEqual(
                    parsed["decision"],
                    "deny",
                    f"Subprocess RO expected deny for {cmd!r}, got {parsed!r}",
                )

        policy_src = (HOOKS_DIR / "pre_tool_use_policy.py").read_text(encoding="utf-8")
        tree = ast.parse(policy_src, filename="pre_tool_use_policy.py")
        direct_respond_json = [
            getattr(node, "lineno", 0)
            for node in ast.walk(tree)
            if (isinstance(node, ast.Name) and node.id == "respond_json")
            or (isinstance(node, ast.Attribute) and node.attr == "respond_json")
        ]
        self.assertEqual(
            direct_respond_json,
            [],
            f"Direct respond_json found at lines: {direct_respond_json}",
        )

    def test_04_parse_jsonc_bytes_bom_comments_strings_and_malformed_rejection(self):
        raw = (
            b"\xef\xbb\xbf"
            b"{\n"
            b"  // line comment\n"
            b'  "url": "https://example.com/api/*v1*/?a=1//2",\n'
            b'  "escaped": "escaped\\"quote//still-string",\n'
            b"  /* multi-line\n"
            b"     block comment */\n"
            b'  "items": [1, 2, 3,],\n'
            b'  "nested": {"ok": true,},\n'
            b"}\n"
        )
        expected = {
            "url": "https://example.com/api/*v1*/?a=1//2",
            "escaped": 'escaped"quote//still-string',
            "items": [1, 2, 3],
            "nested": {"ok": True},
        }
        self.assertEqual(parse_jsonc_bytes(raw, "my_test_label.json"), expected)

        malformed_cases = (
            b'{"a": 1 /* unclosed',
            b"[1, , 2]",
            b"{,}",
            b"[,]",
            b"\xff\xfe",
            b'{"a": 1}\x00',
            b"{",
        )
        for bad in malformed_cases:
            with self.assertRaises(ValueError, msg=f"Expected ValueError for {bad!r}") as ctx:
                parse_jsonc_bytes(bad, "my_test_label.json")
            self.assertIn("my_test_label.json", str(ctx.exception))

    def test_05_optional_workspace_security_files_jsonc_and_plugin_manifest_reparse_containment(self):
        valid_mcp_bytes = (
            b"\xef\xbb\xbf{\n"
            b"  // JSONC line comment\n"
            b'  "mcpServers": {"srv": {"command": "echo"},},\n'
            b"  /* block\n"
            b"     comment */\n"
            b"}\n"
        )
        valid_plugin_bytes = (
            b"\xef\xbb\xbf{\n"
            b"  // plugin manifest comment\n"
            b'  "name": "p",\n'
            b"}\n"
        )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mcp_rel_paths = (
                "mcp_config.json",
                "mcp.json",
                ".agents/mcp_config.json",
                ".agents/mcp.json",
            )
            plugin_rel_paths = (
                "plugin.json",
                ".antigravity-plugin/plugin.json",
                ".gemini-plugin/plugin.json",
            )
            for rel in mcp_rel_paths:
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(valid_mcp_bytes)
            for rel in plugin_rel_paths:
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(valid_plugin_bytes)

            self.assertEqual(validate_optional_workspace_security_files(root), [])

            mcp_path = root / "mcp_config.json"
            plugin_path = root / "plugin.json"

            mcp_path.write_bytes(b"{ malformed jsonc")
            self.assertTrue(validate_optional_workspace_security_files(root))
            mcp_path.write_bytes(valid_mcp_bytes)
            self.assertEqual(validate_optional_workspace_security_files(root), [])

            plugin_path.write_bytes(b'{"name": "p" /* unclosed')
            self.assertTrue(validate_optional_workspace_security_files(root))
            plugin_path.write_bytes(valid_plugin_bytes)
            self.assertEqual(validate_optional_workspace_security_files(root), [])

            mcp_path.write_bytes(b"[]\n")
            self.assertTrue(validate_optional_workspace_security_files(root))
            mcp_path.write_bytes(valid_mcp_bytes)

            plugin_path.write_bytes(b"[]\n")
            self.assertTrue(validate_optional_workspace_security_files(root))
            plugin_path.write_bytes(valid_plugin_bytes)

            mcp_path.write_bytes(b'{"mcpServers": []}\n')
            self.assertTrue(validate_optional_workspace_security_files(root))
            mcp_path.write_bytes(valid_mcp_bytes)
            self.assertEqual(validate_optional_workspace_security_files(root), [])

            # Escaping NTFS junction on .antigravity-plugin
            junc_ws = Path(td) / "junction_ws"
            junc_ws.mkdir()
            outside_plugin = Path(td) / "outside_plugin"
            outside_plugin.mkdir()
            (outside_plugin / "plugin.json").write_text('{"name": "escape"}\n', encoding="utf-8")
            junc_path = junc_ws / ".antigravity-plugin"
            if self._try_create_ntfs_junction(junc_path, outside_plugin):
                try:
                    junc_errors = validate_optional_workspace_security_files(junc_ws)
                    self.assertTrue(
                        junc_errors,
                        "Escaping NTFS junction on .antigravity-plugin must fail validation",
                    )
                finally:
                    os.rmdir(junc_path)

            # Escaping symlink on mcp_config.json (skip only this sub-check if OS denies symlink creation)
            link_ws = Path(td) / "symlink_ws"
            link_ws.mkdir()
            outside_mcp = Path(td) / "outside_mcp.json"
            outside_mcp.write_text('{"mcpServers": {}}\n', encoding="utf-8")
            mcp_link = link_ws / "mcp_config.json"
            link_created = False
            try:
                os.symlink(outside_mcp, mcp_link)
                link_created = True
            except (OSError, NotImplementedError):
                link_created = False
            if link_created:
                try:
                    link_errors = validate_optional_workspace_security_files(link_ws)
                    self.assertTrue(
                        link_errors,
                        "Escaping symlink on mcp_config.json must fail validation",
                    )
                finally:
                    mcp_link.unlink()

    def test_06_ssot_byte_budgets_66_plus_21_pinned_tokens_and_spec_lock_validator(self):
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
                "docs/specs/20261224_cli_v163_alignment.spec.md",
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
            self.assertIn(tok, agents_text, f"AGENTS.md missing pinned substring: {tok!r}")
        for v163_tok in ("v1.6.3", "AGY_CLI_V163_CATALOG_MODELS"):
            self.assertIn(v163_tok, agents_text, f"AGENTS.md missing v1.6.3 token: {v163_tok!r}")

        safety_raw = (REPO_ROOT / ".agents" / "rules" / "safety.md").read_bytes()
        self.assertFalse(safety_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(safety_raw), 21500)
        safety_text = safety_raw.decode("utf-8")
        self.assertEqual(len(SAFETY_MD_21_PINNED_TOKENS), 21)
        for tok in SAFETY_MD_21_PINNED_TOKENS:
            self.assertIn(tok, safety_text, f"safety.md missing pinned substring: {tok!r}")
        self.assertIn("v1.6.3", safety_text, "safety.md missing 'v1.6.3'")

        roles_skill_text = (
            REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertTrue(roles_skill_text.startswith("---"))
        roles_parts = roles_skill_text.split("---", 2)
        self.assertEqual(len(roles_parts), 3)
        roles_body = roles_parts[2]
        self.assertTrue(roles_body.strip())
        self.assertLess(len(roles_body.lstrip().encode("utf-8")), 24000)

        hermes_skill_text = (
            REPO_ROOT / "docs" / "harness" / "slash-skills" / "hermes" / "SKILL.md"
        ).read_text(encoding="utf-8")
        fm_match = re.match(r"^---\r?\n.*?\r?\n---\r?\n", hermes_skill_text, re.DOTALL)
        if fm_match is None:
            self.fail("hermes/SKILL.md missing YAML frontmatter")
        self.assertLessEqual(len(fm_match.group(0).encode("utf-8")), 450)

        multi_dispatch_text = (
            REPO_ROOT / "docs" / "harness" / "multi-engine-dispatch.md"
        ).read_text(encoding="utf-8")
        self.assertNotIn("gemini-pro-orchestrator-argon", multi_dispatch_text)

        skill_md_files = sorted((REPO_ROOT / ".agents" / "skills").rglob("*.md")) + sorted(
            (REPO_ROOT / "docs" / "harness" / "slash-skills").rglob("*.md")
        )
        checked_skill_docs = 0
        for md_path in skill_md_files:
            if "skillopt-engine" in md_path.parts:
                continue
            rel_md = md_path.relative_to(REPO_ROOT).as_posix()
            s_text = md_path.read_text(encoding="utf-8")
            self.assertNotIn(
                "gemini-pro-orchestrator-argon",
                s_text,
                f"Retired slug gemini-pro-orchestrator-argon must be 0 occurrences in {rel_md}",
            )
            for pat in FORBIDDEN_SKILL_PATTERNS:
                self.assertNotIn(pat, s_text, f"Forbidden skill substring '{pat}' in {rel_md}")
            checked_skill_docs += 1
        self.assertGreater(checked_skill_docs, 0)

    def test_07_hybrid_partition_disjointness_against_hermes_protected_surfaces(self):
        kernel_files = {
            ".agents/hooks/pre_tool_use_policy.py",
            "scripts/harness/validate_harness.py",
            "AGENTS.md",
            ".agents/rules/safety.md",
            "Terukirdo_Protocol_v6.0.md",
            ".agents/skills/terukirdo-roles/SKILL.md",
            ".agents/skills/terukirdo-roles/sub-skills/codex-worker.md",
            ".agents/skills/terukirdo-roles/sub-skills/hermes-worker.md",
            ".agents/skills/agent-legion/SKILL.md",
            ".agents/skills/ultimate-make/SKILL.md",
            ".agents/skills/multi-agent-conference/SKILL.md",
            "docs/harness/slash-skills/codex/SKILL.md",
            "docs/harness/slash-skills/hermes/SKILL.md",
            ".agents/skills/self-evolution/scripts/index/skills_meta.json",
            "MEMORY.md",
            "docs/Terukirdo_Trajectory.txt",
            "docs/handoff/current-state.md",
        }
        hermes_files = {
            "docs/harness/multi-engine-dispatch.md",
            "docs/harness/README.md",
            "docs/harness/event-map.md",
            "agents/README.md",
            "reference/ai-performance-cards.md",
            "reference/cross-ai-collaboration-guide.md",
            "README.md",
            "tests/harness/test_cli_v163_alignment.py",
        }

        self.assertEqual(len(kernel_files), 17)
        self.assertEqual(len(hermes_files), 8)
        self.assertTrue(kernel_files.isdisjoint(hermes_files))

        spec_text = (
            REPO_ROOT / "docs" / "specs" / "20261224_cli_v163_alignment.spec.md"
        ).read_text(encoding="utf-8")
        for rel in sorted(kernel_files | hermes_files):
            self.assertIn(rel, spec_text, f"Spec Section 4.1 missing partition path: {rel}")
            self.assertTrue((REPO_ROOT / rel).exists(), f"Partition path missing on disk: {rel}")

        protected_files = set(hermes_worker.PERMANENT_PROTECTED_FILES)
        protected_dirs = tuple(hermes_worker.PERMANENT_PROTECTED_DIRS)
        self.assertTrue(protected_files)
        self.assertTrue(protected_dirs)
        for rel in sorted(hermes_files):
            self.assertNotIn(
                rel,
                protected_files,
                f"CARD-V163-HERMES file overlaps PERMANENT_PROTECTED_FILES: {rel}",
            )
            for protected_dir in protected_dirs:
                self.assertFalse(
                    rel.startswith(f"{protected_dir}/"),
                    f"CARD-V163-HERMES file is under PERMANENT_PROTECTED_DIRS '{protected_dir}': {rel}",
                )

    def test_08_untouched_27_baseline_zero_diff_181_badge_stdlib_ast_and_repo_hygiene(self):
        self.assertEqual(len(UNTOUCHED_27_BASELINE_TEST_FILES), 27)
        for fname in UNTOUCHED_27_BASELINE_TEST_FILES:
            self.assertTrue((REPO_ROOT / "tests" / "harness" / fname).is_file(), fname)
        self.assertEqual(len(EXPECTED_AGENTS), 9)

        protected_paths = [
            *(f"tests/harness/{fname}" for fname in UNTOUCHED_27_BASELINE_TEST_FILES),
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
            if head_res.stdout.strip() != V163_ALIGNMENT_COMMIT_HEAD:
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
            self.assertEqual(
                modified,
                [],
                f"Protected 0-diff files modified against HEAD: {modified}",
            )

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
            self.assertEqual(
                staged_cache.stdout.strip(),
                "",
                ".terkirdo_pre_cache.md must remain unstaged",
            )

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
        self.assertGreaterEqual(discovered_total, 181)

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
        self.assertEqual(
            uri_violations,
            [],
            f"Local three-slash file: URIs detected: {uri_violations}",
        )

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
            + sorted(
                (REPO_ROOT / ".agents" / "skills" / "agent-legion" / "scripts").glob("*.py")
            )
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
                        top_mod = alias.name.split(".")[0]
                        self.assertIn(
                            top_mod,
                            allowed_modules,
                            f"Non-stdlib import '{alias.name}' in {rel_py}",
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top_mod = node.module.split(".")[0]
                    self.assertIn(
                        top_mod,
                        allowed_modules,
                        f"Non-stdlib from-import '{node.module}' in {rel_py}",
                    )

        self.assertIn(
            "SPEC-20261224-CLI-V163-ALIGNMENT",
            (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8"),
        )
        self.assertIn(
            "SPEC-20261224-CLI-V163-ALIGNMENT",
            (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
