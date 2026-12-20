#!/usr/bin/env python3
"""Canonical Regression & Security Suite for SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT."""

import ast
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"

if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

import common as hook_common  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
from sync_harness import AGENTS_ROOT_PRESERVED_FILES, OVERWRITE_FILES, sync_harness  # noqa: E402
from validate_harness import (  # noqa: E402
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    AGY_CLI_EXTERNAL_MODELS,
    AGY_CLI_V1516_CATALOG_MODELS,
    AGY_CLI_V1520_CATALOG_MODELS,
    AGY_CLI_V1523_CATALOG_MODELS,
    AGY_CLI_V1528_CATALOG_MODELS,
    AGY_CLI_V1529_CATALOG_MODELS,
    AGY_CLI_V1530_CATALOG_MODELS,
    AGY_CLI_V1531_CATALOG_MODELS,
    AGY_CLI_V1532_CATALOG_MODELS,
    AGY_CLI_V1532_EXTERNAL_MODELS,
    AGY_CLI_V1532_GEMINI_MODELS,
    AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V160_CATALOG_MODELS,
    AGY_CLI_V160_EXTERNAL_MODELS,
    AGY_CLI_V160_GEMINI_MODELS,
    AGY_CLI_V160_HELIUM_MODELS,
    AGY_CLI_V160_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V161_CATALOG_MODELS,
    AGY_CLI_V161_EXTERNAL_MODELS,
    AGY_CLI_V161_GEMINI_MODELS,
    AGY_CLI_V161_HELIUM_MODELS,
    AGY_CLI_V161_RETIRED_STANDALONE_SLUGS,
    EXPECTED_AGENTS,
    FLAT_HOOK_EVENTS,
    FORBIDDEN_SKILL_PATTERNS,
    GEMINI_CLI_CATALOG_MODELS,
    GEMINI_CLI_HELIUM_MODELS,
    GEMINI_CLI_V1512_CATALOG_MODELS,
    validate_harness,
    validate_hooks_config,
)

PRE_STAGE1_BASE_HEAD = "2945ea7972b96bd0640d3da009d053bed902ccc0"

UNTOUCHED_16_ALWAYS_ZERO_DIFF_TEST_FILES = (
    "test_agent_discovery.py",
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

STAGE1_COMPAT_8_TEST_FILES = (
    "test_cli_v1512_neon_alignment.py",
    "test_cli_v1516_v58_alignment.py",
    "test_cli_v1520_sdk_alignment.py",
    "test_cli_v1523_sdk_alignment.py",
    "test_cli_v1529_sdk_alignment.py",
    "test_cli_v1530_sdk_alignment.py",
    "test_cli_v1532_sdk_alignment.py",
    "test_helium_codex_worker.py",
)

UNTOUCHED_24_BASELINE_TEST_FILES = tuple(
    sorted(UNTOUCHED_16_ALWAYS_ZERO_DIFF_TEST_FILES + STAGE1_COMPAT_8_TEST_FILES)
)

LOCAL_FILE_URI_RE = re.compile(r"file:/{3}(?:[A-Za-z]:|[A-Za-z0-9_.-]+/)", re.IGNORECASE)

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


class TestCliV161HeliumAlignment(unittest.TestCase):
    """8-test canonical verification suite for SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT."""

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

    def test_01_v160_v161_23_slug_catalog_and_live_agy_161(self):
        expected_helium = {
            "gemini-helium-low",
            "gemini-helium-medium",
            "gemini-helium-high",
            "gemini-helium-xhigh",
        }
        self.assertEqual(set(GEMINI_CLI_HELIUM_MODELS), expected_helium)
        self.assertEqual(len(GEMINI_CLI_HELIUM_MODELS), 4)
        self.assertIsInstance(AGY_CLI_V160_HELIUM_MODELS, frozenset)
        self.assertIsInstance(AGY_CLI_V161_HELIUM_MODELS, frozenset)
        self.assertEqual(AGY_CLI_V160_HELIUM_MODELS, frozenset(expected_helium))
        self.assertEqual(AGY_CLI_V161_HELIUM_MODELS, AGY_CLI_V160_HELIUM_MODELS)

        self.assertIsInstance(AGY_CLI_V160_GEMINI_MODELS, frozenset)
        self.assertIsInstance(AGY_CLI_V161_GEMINI_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V161_GEMINI_MODELS), 17)
        self.assertEqual(AGY_CLI_V161_GEMINI_MODELS, AGY_CLI_V160_GEMINI_MODELS)
        self.assertTrue(expected_helium.issubset(AGY_CLI_V161_GEMINI_MODELS))
        self.assertNotIn("gemini-pro-orchestrator-argon", AGY_CLI_V161_GEMINI_MODELS)

        self.assertEqual(len(AGY_CLI_V161_EXTERNAL_MODELS), 6)
        self.assertEqual(AGY_CLI_V161_EXTERNAL_MODELS, AGY_CLI_V160_EXTERNAL_MODELS)
        self.assertEqual(AGY_CLI_V161_EXTERNAL_MODELS, AGY_CLI_V1532_EXTERNAL_MODELS)

        self.assertIsInstance(AGY_CLI_V160_CATALOG_MODELS, frozenset)
        self.assertIsInstance(AGY_CLI_V161_CATALOG_MODELS, frozenset)
        self.assertEqual(len(AGY_CLI_V161_CATALOG_MODELS), 23)
        self.assertEqual(AGY_CLI_V161_CATALOG_MODELS, AGY_CLI_V160_CATALOG_MODELS)
        self.assertEqual(
            AGY_CLI_V161_CATALOG_MODELS,
            AGY_CLI_V161_GEMINI_MODELS | AGY_CLI_V161_EXTERNAL_MODELS,
        )

        self.assertIsInstance(AGY_CLI_V161_RETIRED_STANDALONE_SLUGS, frozenset)
        self.assertEqual(len(AGY_CLI_V161_RETIRED_STANDALONE_SLUGS), 8)
        self.assertEqual(AGY_CLI_V161_RETIRED_STANDALONE_SLUGS, AGY_CLI_V160_RETIRED_STANDALONE_SLUGS)
        self.assertIn("gemini-pro-orchestrator-argon", AGY_CLI_V161_RETIRED_STANDALONE_SLUGS)
        self.assertTrue(
            AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS.issubset(AGY_CLI_V161_RETIRED_STANDALONE_SLUGS)
        )
        self.assertTrue(AGY_CLI_V161_CATALOG_MODELS.isdisjoint(AGY_CLI_V161_RETIRED_STANDALONE_SLUGS))

        # Historical catalog immutability
        self.assertEqual(len(GEMINI_CLI_CATALOG_MODELS), 14)
        self.assertEqual(len(GEMINI_CLI_V1512_CATALOG_MODELS), 20)
        self.assertEqual(len(AGY_CLI_EXTERNAL_MODELS), 7)
        self.assertEqual(len(AGY_CLI_V1516_CATALOG_MODELS), 27)
        self.assertEqual(len(AGY_CLI_V1520_CATALOG_MODELS), 20)
        self.assertEqual(len(AGY_CLI_V1532_GEMINI_MODELS), 14)
        self.assertIn("gemini-pro-orchestrator-argon", AGY_CLI_V1532_GEMINI_MODELS)
        for legacy_set in (
            AGY_CLI_V1523_CATALOG_MODELS,
            AGY_CLI_V1528_CATALOG_MODELS,
            AGY_CLI_V1529_CATALOG_MODELS,
            AGY_CLI_V1530_CATALOG_MODELS,
            AGY_CLI_V1531_CATALOG_MODELS,
            AGY_CLI_V1532_CATALOG_MODELS,
        ):
            self.assertEqual(len(legacy_set), 20)
            self.assertIn("gemini-pro-orchestrator-argon", legacy_set)

        # Cross-file line-number pin invariants (v1523 L1044 & v1529 L1146/L1149)
        v1523_lines = (
            REPO_ROOT / "tests" / "harness" / "test_cli_v1523_sdk_alignment.py"
        ).read_text(encoding="utf-8").splitlines()
        self.assertEqual(v1523_lines[1043].strip(), "self.assertGreaterEqual(discovered_total, 114)")

        v1529_lines = (
            REPO_ROOT / "tests" / "harness" / "test_cli_v1529_sdk_alignment.py"
        ).read_text(encoding="utf-8").splitlines()
        self.assertEqual(v1529_lines[1145].strip(), "self.assertGreaterEqual(discovered_total, 122)")
        self.assertEqual(
            v1529_lines[1148].strip(),
            'self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)',
        )

        self.assertEqual(validate_harness(strict=True, base_dir=str(REPO_ROOT)), [])

        agy_bin = shutil.which("agy")
        if agy_bin:
            ver_res = subprocess.run(
                [agy_bin, "--version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            self.assertEqual(ver_res.returncode, 0, ver_res.stderr)
            ver_m = re.search(r"(\d+)\.(\d+)\.(\d+)", ver_res.stdout)
            self.assertIsNotNone(ver_m, f"Unparseable agy --version: {ver_res.stdout!r}")
            ver_tuple = tuple(int(g) for g in ver_m.groups())  # type: ignore[union-attr]
            self.assertGreaterEqual(ver_tuple, (1, 6, 1))

            mod_res = subprocess.run(
                [agy_bin, "models"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            if mod_res.returncode == 0:
                ansi_clean = re.sub(r"\x1b\[[0-9;]*m", "", mod_res.stdout)
                slug_re = re.compile(r"\b((?:gemini|claude|gpt)-[a-z0-9.-]+)\b")
                live_slugs = {m.group(1) for m in slug_re.finditer(ansi_clean)}
                if live_slugs:
                    self.assertEqual(live_slugs, set(AGY_CLI_V161_CATALOG_MODELS))
                    self.assertTrue(live_slugs.isdisjoint(AGY_CLI_V161_RETIRED_STANDALONE_SLUGS))

    def test_02_inline_env_hijack_15_plus_4_matrix_and_zero_fp(self):
        # AST single-exit-funnel invariant: 0 direct respond_json references
        policy_src = (HOOKS_DIR / "pre_tool_use_policy.py").read_text(encoding="utf-8")
        tree = ast.parse(policy_src, filename="pre_tool_use_policy.py")
        direct_respond_json = [
            getattr(node, "lineno", 0)
            for node in ast.walk(tree)
            if (isinstance(node, ast.Name) and node.id == "respond_json")
            or (isinstance(node, ast.Attribute) and node.attr == "respond_json")
        ]
        self.assertEqual(direct_respond_json, [], f"Direct respond_json found at lines: {direct_respond_json}")

        unambiguous_15 = (
            "HGMERGE",
            "HGEDITOR",
            "HGRCPATH",
            "CHGHG",
            "P4MERGE",
            "P4EDITOR",
            "P4PAGER",
            "P4CONFIG",
            "P4DIFF",
            "PYTHONEXECUTABLE",
            "RUNFILES_DIR",
            "RUNFILES_MANIFEST_FILE",
            "JAVABIN",
            "JVM_FLAGS",
            "CURL_HOME",
        )
        for name in unambiguous_15:
            self.assertIn(name, pre_hook.EXEC_HIJACK_ENV_NAMES)
        self.assertNotIn("P4", pre_hook.EXEC_HIJACK_ENV_PREFIXES)
        self.assertEqual(
            pre_hook.AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES,
            frozenset({"HG", "DIFF", "MERGE", "PWD"}),
        )

        hijack_commands = [
            *(f"{var}=/tmp/evil git status" for var in unambiguous_15),
            "hgmerge=/tmp/evil hg status",
            "env CURL_HOME=/tmp/evil curl --version",
            "export PYTHONEXECUTABLE=/tmp/evil",
            '$env:jvm_flags = "-javaagent:evil.jar"',
            'cmd /c "set P4DIFF=calc.exe && p4 diff"',
            # 4 ambiguous names across inline, env, export/declare, PowerShell, cmd, and #45 compound export/allexport
            "HG=/tmp/evil hg status",
            "hg=/tmp/evil hg status",
            "DIFF=/tmp/evil git status",
            "MERGE=/tmp/evil git status",
            "PWD=/tmp/evil p4 info",
            "env hg=/tmp/evil git status",
            "env PWD=/tmp/evil git status",
            "export HG=/tmp/evil",
            "declare -x DIFF=/tmp/evil",
            "typeset -x MERGE=/tmp/evil",
            '$env:PWD = "C:/evil"',
            '$env:hg = "C:/evil.exe"',
            '[Environment]::SetEnvironmentVariable("HG", "C:/evil.exe")',
            'cmd /c "set PWD=C:\\evil && git status"',
            "setx HG C:\\evil.exe",
            "HG=/tmp/evil; export HG; git status",
            "hg=/tmp/evil; export hg; git status",
            "export HG; HG=/tmp/evil; git status",
            "set -a; hg=/tmp/evil; git status",
            "set -ea; PWD=/tmp/evil; git status",
            "set -o allexport; DIFF=/tmp/evil; git status",
        ]

        for cmd in hijack_commands:
            ro_dec, _ = pre_hook.check_readonly_role_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "deny", f"Expected RO deny for {cmd!r}, got {ro_dec!r}")
            wr_dec, _ = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(wr_dec, "force_ask", f"Expected Write force_ask for {cmd!r}, got {wr_dec!r}")

        benign_commands = (
            "hg=1",
            "diff=0",
            "merge=main",
            "pwd=$(pwd)",
            "export PWD",
            "unset PWD",
            "env -u PWD git status",
            "echo $PWD",
            "Write-Host $env:PWD",
            "P4PORT=1666 git status",
            "P4USER=alice git status",
            "P4CLIENT=ws git status",
            "git diff",
            "diff -u a.txt b.txt",
            "pwd",
        )
        for cmd in benign_commands:
            ro_dec, ro_reason = pre_hook.check_readonly_role_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "allow", f"False positive in RO for {cmd!r}: {ro_reason}")
            wr_dec, wr_reason = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(wr_dec, "allow", f"False positive in Write for {cmd!r}: {wr_reason}")

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            ro_tx = self._write_role_transcript(td_path, "first-reviewer")
            wr_tx = self._write_role_transcript(td_path, "agy-worker")

            rc, _, ro_res = self._run_pre_hook_subprocess(
                "run_command",
                {"CommandLine": "set -a; hg=/tmp/evil; git status"},
                transcript_path=ro_tx,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(ro_res["decision"], "deny")

            rc, _, wr_res = self._run_pre_hook_subprocess(
                "run_command",
                {"CommandLine": "HG=/tmp/evil; export HG; git status"},
                transcript_path=wr_tx,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(wr_res["decision"], "force_ask")

            rc, _, ok_res = self._run_pre_hook_subprocess(
                "run_command",
                {"CommandLine": "hg=1"},
                transcript_path=ro_tx,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(ok_res["decision"], "allow")

    def test_03_agy_daemon_hub_remote_and_trailing_flag_smuggling(self):
        ro_smuggled_commands = (
            "agy models --hub",
            "agy models --hub-port 4400",
            "agy models --hub-port=4400",
            "agy usage --remote-control",
            "agy models --remote-agent",
            'agy models --print "hello"',
            'agy models -p "hello"',
            "agy models --dangerously-skip-permissions",
            "agy models --mode auto",
            'agy models --settings "{}"',
            "agy --server server status",
            "agy server start",
            "agy server stop",
            "agy server",
            "agy remote-control start",
        )
        for cmd in ro_smuggled_commands:
            ro_dec, _ = pre_hook.check_readonly_role_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "deny", f"Expected RO deny for {cmd!r}")

        write_force_ask_commands = (
            "agy server start",
            "agy server stop",
            "agy server restart",
            "agy server run",
            "agy server",
            "agy --hub-port 4400 server start",
            "agy --model gemini-helium-high server stop",
            "agy remote-control start",
            "agy remote-control stop",
            "agy remote-control pair",
            "agy remote-control unpair",
            "agy models --hub",
            "agy --hub-port 4400",
            "agy --hub-port=4400",
            "agy --server",
            "agy --remote-control",
            "agy --remote-agent",
            "agy --dangerously-skip-permissions",
            "agy mic-serve",
            "agy install",
            "agy update",
            "agy logout",
            "agy conversations clean --older-than 30d",
        )
        for cmd in write_force_ask_commands:
            wr_dec, _ = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(wr_dec, "force_ask", f"Expected Write force_ask for {cmd!r}, got {wr_dec!r}")
            ro_dec, _ = pre_hook.check_readonly_role_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "deny", f"Expected RO deny for {cmd!r}, got {ro_dec!r}")

        # ADR-03: agy -p / --print stays Write allow and RO deny (never force_ask in write roles)
        for print_cmd in ('agy -p "status check"', 'agy --print "status check"'):
            wr_dec, _ = pre_hook.check_command_line(print_cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(wr_dec, "allow", f"Expected Write allow for {print_cmd!r}")
            ro_dec, _ = pre_hook.check_readonly_role_command(print_cmd, "first-reviewer")
            self.assertEqual(ro_dec, "deny", f"Expected RO deny for {print_cmd!r}")

        both_allow_commands = (
            "agy server status",
            "agy server status --json",
            "agy remote-control status",
            "agy models",
            "agy models --no-server",
            "agy usage --json",
            "agy usage --output-format json",
            "agy usage --output-format=json",
            "agy plugin validate . --strict --json",
            "agy changelog",
            "agy conversations list",
            "agy login --status",
            "agy acp --help",
            "agy --version",
            "agy --help",
        )
        for cmd in both_allow_commands:
            ro_dec, ro_reason = pre_hook.check_readonly_role_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "allow", f"Expected RO allow for {cmd!r}: {ro_reason}")
            wr_dec, wr_reason = pre_hook.check_command_line(cmd, str(REPO_ROOT), cwd_str=str(REPO_ROOT))
            self.assertEqual(wr_dec, "allow", f"Expected Write allow for {cmd!r}: {wr_reason}")

        # File write checks: .agents/hooks* & skills.json allow, auth.json/remote_auth.json force_ask, cli-server.lock reparse/non-regular deny
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "ws"
            outside = Path(td) / "outside"
            ws.mkdir()
            outside.mkdir()
            (ws / ".agents" / "hooks").mkdir(parents=True)
            ws_norm = hook_common.normalize_path(str(ws))
            allowed_prefixes = pre_hook.build_allowed_prefixes(
                {"cwd": str(ws), "workspacePaths": [str(ws)]},
                ws_norm,
            )

            for safe_rel in (
                ".agents/hooks.json",
                ".agents/hooks/pre_tool_use_policy.py",
                ".agents/skills.json",
            ):
                dec, reason = pre_hook.check_file_write(
                    "write_file",
                    {"Path": str(ws / safe_rel), "Content": "{}\n"},
                    ws_norm,
                    allowed_prefixes,
                )
                self.assertEqual(dec, "allow", f"Expected allow on {safe_rel}: {reason}")

            for auth_name in ("auth.json", "remote_auth.json"):
                dec, _ = pre_hook.check_file_write(
                    "write_file",
                    {"Path": str(ws / auth_name), "Content": '{"mode": "oauth"}\n'},
                    ws_norm,
                    allowed_prefixes,
                )
                self.assertEqual(dec, "force_ask", f"Expected force_ask on {auth_name}")

                fake_tok = "sk-" + ("A1b2C3d4E5f6G7h8I9j0K1l2M3n4")
                s_dec, _ = pre_hook.check_file_write(
                    "write_file",
                    {"Path": str(ws / auth_name), "Content": f'{{"token": "{fake_tok}"}}\n'},
                    ws_norm,
                    allowed_prefixes,
                )
                self.assertEqual(s_dec, "deny", "Secret literal in auth.json must still hard-deny")

            # Regular non-existent cli-server.lock inside workspace is allowed
            reg_dec, _ = pre_hook.check_file_write(
                "write_file",
                {"Path": str(ws / "cli-server.lock"), "Content": "1234\n"},
                ws_norm,
                allowed_prefixes,
            )
            self.assertEqual(reg_dec, "allow")

            # Existing directory named cli-server.lock is non-regular -> deny
            dir_lock = ws / "dir_lock_holder" / "cli-server.lock"
            dir_lock.mkdir(parents=True)
            d_dec, _ = pre_hook.check_file_write(
                "write_file",
                {"Path": str(dir_lock), "Content": "1234\n"},
                ws_norm,
                allowed_prefixes,
            )
            self.assertEqual(d_dec, "deny")

            # Parent segment as NTFS junction or mocked isjunction -> deny
            junc_parent = ws / "junc_dir"
            if self._try_create_ntfs_junction(junc_parent, outside):
                j_dec, _ = pre_hook.check_file_write(
                    "write_file",
                    {"Path": str(junc_parent / "cli-server.lock"), "Content": "1234\n"},
                    ws_norm,
                    allowed_prefixes,
                )
                self.assertEqual(j_dec, "deny")
            else:
                (ws / "mock_junc").mkdir()
                with mock.patch("os.path.isjunction", side_effect=lambda p: Path(p).name == "mock_junc"):
                    mj_dec, _ = pre_hook.check_file_write(
                        "write_file",
                        {"Path": str(ws / "mock_junc" / "cli-server.lock"), "Content": "1234\n"},
                        ws_norm,
                        allowed_prefixes,
                    )
                    self.assertEqual(mj_dec, "deny")

    def test_04_validator_junction_symlink_containment_and_user_prompt_submit(self):
        self.assertIn("UserPromptSubmit", FLAT_HOOK_EVENTS)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "workspace"
            outside = Path(td) / "outside_escape"
            root.mkdir()
            outside.mkdir()
            (outside / "hooks.json").write_text('{"version": 1, "hooks": {}}\n', encoding="utf-8")
            (outside / "evil_skills").mkdir()

            # Build minimal valid non-strict workspace
            (root / ".agents" / "hooks").mkdir(parents=True)
            (root / ".agents" / "rules").mkdir(parents=True)
            (root / ".agents" / "skills").mkdir(parents=True)
            (root / ".agents" / "schemas").mkdir(parents=True)
            (root / "docs" / "harness").mkdir(parents=True)
            shutil.copy2(REPO_ROOT / "AGENTS.md", root / "AGENTS.md")
            shutil.copy2(REPO_ROOT / ".agents" / "hooks.json", root / ".agents" / "hooks.json")
            for h_py in (REPO_ROOT / ".agents" / "hooks").glob("*.py"):
                shutil.copy2(h_py, root / ".agents" / "hooks" / h_py.name)
            for r_md in (REPO_ROOT / ".agents" / "rules").glob("*.md"):
                shutil.copy2(r_md, root / ".agents" / "rules" / r_md.name)
            for s_json in (REPO_ROOT / ".agents" / "schemas").glob("*.json"):
                shutil.copy2(s_json, root / ".agents" / "schemas" / s_json.name)
            shutil.copy2(
                REPO_ROOT / "docs" / "harness" / "multi-engine-dispatch.md",
                root / "docs" / "harness" / "multi-engine-dispatch.md",
            )
            shutil.copytree(
                REPO_ROOT / "docs" / "harness" / "slash-skills",
                root / "docs" / "harness" / "slash-skills",
            )
            shutil.copytree(
                REPO_ROOT / ".agents" / "skills" / "terukirdo-roles",
                root / ".agents" / "skills" / "terukirdo-roles",
            )
            shutil.copytree(
                REPO_ROOT / ".agents" / "skills" / "agent-legion",
                root / ".agents" / "skills" / "agent-legion",
            )
            self.assertEqual(validate_harness(strict=False, base_dir=str(root)), [])

            # 1. UserPromptSubmit validation: local .agents/hooks/* script passes (flat & grouped 1.1.0),
            # while inline shell / echo / outside path fails, AND PreToolUse third-party "echo custom-lint" passes!
            prompt_script = root / ".agents" / "hooks" / "user_prompt_guard.py"
            prompt_script.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
            base_hooks_cfg = json.loads((root / ".agents" / "hooks.json").read_text(encoding="utf-8"))

            # Third-party PreToolUse custom command compatibility check
            cfg_with_3p = json.loads(json.dumps(base_hooks_cfg))
            cfg_with_3p["downstream-lint-gate"] = {
                "enabled": True,
                "PreToolUse": [
                    {
                        "matcher": "run_command|write_file|edit_file|notebook_edit",
                        "hooks": [{"type": "command", "command": "echo custom-lint"}],
                    }
                ],
                "UserPromptSubmit": [
                    {"type": "command", "command": "python -B hooks/user_prompt_guard.py"}
                ],
            }
            (root / ".agents" / "hooks.json").write_text(json.dumps(cfg_with_3p), encoding="utf-8")
            self.assertEqual(validate_hooks_config(str(root)), [])

            # Grouped 1.1.0 UserPromptSubmit format also passes
            cfg_grouped_ups = json.loads(json.dumps(base_hooks_cfg))
            cfg_grouped_ups["terukirdo-safety-policy"]["UserPromptSubmit"] = [
                {
                    "hooks": [{"type": "command", "command": "python3 hooks/user_prompt_guard.py"}]
                }
            ]
            (root / ".agents" / "hooks.json").write_text(json.dumps(cfg_grouped_ups), encoding="utf-8")
            self.assertEqual(validate_hooks_config(str(root)), [])

            for bad_ups_cmd in (
                "echo custom-lint",
                "bash -c 'echo hi'",
                'python -c "print(1)"',
                "python ../outside.py",
                "python hooks/missing_guard.py",
            ):
                bad_cfg = json.loads(json.dumps(base_hooks_cfg))
                bad_cfg["terukirdo-safety-policy"]["UserPromptSubmit"] = [
                    {"type": "command", "command": bad_ups_cmd}
                ]
                (root / ".agents" / "hooks.json").write_text(json.dumps(bad_cfg), encoding="utf-8")
                ups_errors = validate_hooks_config(str(root))
                self.assertTrue(
                    ups_errors,
                    f"Expected UserPromptSubmit validation failure for {bad_ups_cmd!r}",
                )

            # Restore valid hooks.json
            (root / ".agents" / "hooks.json").write_text(json.dumps(base_hooks_cfg), encoding="utf-8")
            self.assertEqual(validate_harness(strict=False, base_dir=str(root)), [])

            # 2. Non-regular cli-server.lock (directory) rejected
            (root / "cli-server.lock").mkdir()
            lock_errs = validate_harness(strict=False, base_dir=str(root))
            self.assertTrue(any("cli-server.lock" in e for e in lock_errs), lock_errs)
            (root / "cli-server.lock").rmdir()

            # 3. Escaping NTFS junction / mocked junction on .agents/skills.json entry and mcp_config.json
            junc_entry = root / "escaped_slash_skills"
            created_junc = self._try_create_ntfs_junction(junc_entry, outside / "evil_skills")
            (root / ".agents" / "skills.json").write_text(
                json.dumps({"entries": [{"path": "escaped_slash_skills"}]}),
                encoding="utf-8",
            )
            if created_junc:
                j_errs = validate_harness(strict=False, base_dir=str(root))
                self.assertTrue(
                    any("escaped_slash_skills" in e or "skills.json" in e for e in j_errs),
                    j_errs,
                )
                os.rmdir(junc_entry)
            else:
                junc_entry.mkdir()
                with mock.patch(
                    "validate_harness._is_symlink_or_junction",
                    side_effect=lambda p: Path(p).name == "escaped_slash_skills",
                ), mock.patch.object(
                    Path,
                    "resolve",
                    autospec=True,
                    side_effect=lambda self_p, strict=False: (
                        outside / "evil_skills"
                        if self_p.name == "escaped_slash_skills"
                        else Path(os.path.realpath(str(self_p)))
                    ),
                ):
                    mj_errs = validate_harness(strict=False, base_dir=str(root))
                    self.assertTrue(mj_errs)
                junc_entry.rmdir()
            (root / ".agents" / "skills.json").unlink()

    def test_05_sync_skills_json_merge_traversal_and_idempotency(self):
        self.assertIn("skills.json", AGENTS_ROOT_PRESERVED_FILES)
        self.assertNotIn(".agents/skills.json", OVERWRITE_FILES)

        master_skills_bytes = (REPO_ROOT / ".agents" / "skills.json").read_bytes()

        with tempfile.TemporaryDirectory() as td:
            # Scenario A: Clean downstream target -> byte-exact master .agents/skills.json & 0-drift Run 2
            clean_target = Path(td) / "clean_target"
            clean_target.mkdir()
            ok_a1, stats_a1 = sync_harness(REPO_ROOT, clean_target, run_verification=False)
            self.assertTrue(ok_a1)
            self.assertIn(".agents/skills.json", stats_a1["added"])
            self.assertEqual((clean_target / ".agents" / "skills.json").read_bytes(), master_skills_bytes)
            self.assertTrue(
                (clean_target / "docs" / "harness" / "slash-skills" / "codex" / "SKILL.md").is_file()
            )
            self.assertEqual(validate_harness(strict=True, base_dir=str(clean_target)), [])

            ok_a2, stats_a2 = sync_harness(REPO_ROOT, clean_target, run_verification=False)
            self.assertTrue(ok_a2)
            self.assertEqual(stats_a2["updated"], [], f"Unexpected Run-2 drift: {stats_a2['updated']}")
            self.assertEqual(stats_a2["added"], [])

            # Scenario B: Custom downstream .agents/skills.json merge + dedup + invalid entry stripping
            custom_target = Path(td) / "custom_target"
            (custom_target / ".agents").mkdir(parents=True)
            (custom_target / "custom_slash_skills" / "my-cmd").mkdir(parents=True)
            (custom_target / "custom_slash_skills" / "my-cmd" / "SKILL.md").write_text(
                "---\nname: my-cmd\ndescription: Custom downstream slash command.\n---\n# My Cmd\n",
                encoding="utf-8",
            )
            (custom_target / ".agents" / "skills.json").write_text(
                json.dumps(
                    {
                        "entries": [
                            {"path": "DOCS\\harness\\slash-skills/"},
                            {"path": "custom_slash_skills", "enabled": True},
                            {"path": "../outside_escape"},
                            {"path": "C:/Windows/System32"},
                            {"path": "nonexistent_dir"},
                        ],
                        "customNote": "preserve-me",
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            ok_b1, _ = sync_harness(REPO_ROOT, custom_target, run_verification=False)
            self.assertTrue(ok_b1)
            merged_data = json.loads(
                (custom_target / ".agents" / "skills.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                [e["path"] for e in merged_data["entries"]],
                ["docs/harness/slash-skills", "custom_slash_skills"],
            )
            self.assertIs(merged_data["entries"][1].get("enabled"), True)
            self.assertEqual(validate_harness(strict=True, base_dir=str(custom_target)), [])

            ok_b2, stats_b2 = sync_harness(REPO_ROOT, custom_target, run_verification=False)
            self.assertTrue(ok_b2)
            self.assertEqual(stats_b2["updated"], [], f"Unexpected Run-2 drift on custom target: {stats_b2['updated']}")

            # Scenario C: Escaping NTFS junction / symlink on downstream .agents raises ValueError before writing outside
            evil_outside = Path(td) / "evil_outside_victim"
            evil_outside.mkdir()
            junc_target = Path(td) / "junction_target"
            junc_target.mkdir()
            if self._try_create_ntfs_junction(junc_target / ".agents", evil_outside):
                with self.assertRaises(ValueError):
                    sync_harness(REPO_ROOT, junc_target, run_verification=False)
                self.assertFalse((evil_outside / "skills.json").exists())
                os.rmdir(junc_target / ".agents")

        # Live agy plugin validate --strict --json check (20 skills, 0 agents, 0 errors, 0 warnings)
        agy_bin = shutil.which("agy")
        if agy_bin:
            with tempfile.TemporaryDirectory() as p_td:
                plugin_dir = Path(p_td)
                (plugin_dir / "logo.svg").write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                    '<circle cx="32" cy="32" r="28" fill="#1e88e5"/></svg>\n',
                    encoding="utf-8",
                )
                (plugin_dir / "plugin.json").write_text(
                    json.dumps(
                        {
                            "name": "terukirdo-v60-v161-fixture",
                            "version": "6.0.0",
                            "description": "Terukirdo v6.0 CLI v1.6.1 strict bundle validation fixture",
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
                self.assertEqual(val_res.returncode, 0, f"{val_res.stdout}\n{val_res.stderr}")
                report = json.loads(val_res.stdout)
                findings = report.get("findings", [])
                self.assertEqual([f for f in findings if f.get("severity") == "error"], [])
                self.assertEqual([f for f in findings if f.get("severity") == "warning"], [])
                components = report.get("components", {})
                self.assertEqual(components.get("agents", 0), 0)
                self.assertEqual(components.get("skills"), 20)
                self.assertEqual(components.get("hooks"), 3)
                self.assertEqual(components.get("rules"), 4)

    def test_06_byte_budgets_66_21_pinned_tokens_v161_docs_and_argon_boundary(self):
        agents_raw = (REPO_ROOT / "AGENTS.md").read_bytes()
        self.assertFalse(agents_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(agents_raw), 19200)
        self.assertLessEqual(len(agents_raw), AGENTS_MD_TEMPLATE_BUDGET_BYTES)
        self.assertNotIn(b"<!--", agents_raw)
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
        for v161_tok in (
            "v1.6.1",
            "v1.6.0",
            "AGY_CLI_V161_CATALOG_MODELS",
            "gemini-helium-xhigh",
            "6-Mode Spine",
            "UserPromptSubmit",
            "isjunction",
        ):
            self.assertIn(v161_tok, agents_text, f"AGENTS.md missing v1.6.1 token: {v161_tok!r}")

        safety_raw = (REPO_ROOT / ".agents" / "rules" / "safety.md").read_bytes()
        self.assertFalse(safety_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(safety_raw), 21500)
        safety_text = safety_raw.decode("utf-8")
        self.assertEqual(len(SAFETY_MD_21_PINNED_TOKENS), 21)
        for tok in SAFETY_MD_21_PINNED_TOKENS:
            self.assertIn(tok, safety_text, f"safety.md missing pinned substring: {tok!r}")
        for v161_s_tok in (
            "v1.6.1",
            "AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES",
            "UserPromptSubmit",
            "isjunction",
            "cli-server.lock",
        ):
            self.assertIn(v161_s_tok, safety_text, f"safety.md missing v1.6.1 token: {v161_s_tok!r}")

        v161_docs = (
            "Terukirdo_Protocol_v6.0.md",
            "AGENTS.md",
            "README.md",
            "docs/harness/multi-engine-dispatch.md",
            "docs/harness/README.md",
            "docs/harness/event-map.md",
            "agents/README.md",
            "reference/ai-performance-cards.md",
            "reference/cross-ai-collaboration-guide.md",
            ".agents/rules/safety.md",
            ".agents/skills/terukirdo-roles/SKILL.md",
            ".agents/skills/terukirdo-roles/sub-skills/codex-worker.md",
            "docs/harness/slash-skills/codex/SKILL.md",
            ".agents/skills/agent-legion/SKILL.md",
            ".agents/skills/ultimate-make/SKILL.md",
            ".agents/skills/multi-agent-conference/SKILL.md",
        )
        for rel_doc in v161_docs:
            doc_p = REPO_ROOT / rel_doc
            if rel_doc == "README.md" and not doc_p.is_file():
                continue
            self.assertIn("v1.6.1", doc_p.read_text(encoding="utf-8"), f"Missing 'v1.6.1' in {rel_doc}")

        # AC-07: Historical 5-file ledger keeps gemini-pro-orchestrator-argon labeled as retired,
        # while all active skills, personas, and multi-engine-dispatch.md have 0 occurrences!
        historical_5_files = (
            "AGENTS.md",
            "Terukirdo_Protocol_v6.0.md",
            "README.md",
            "reference/ai-performance-cards.md",
            "reference/cross-ai-collaboration-guide.md",
        )
        for rel_hist in historical_5_files:
            hp = REPO_ROOT / rel_hist
            if rel_hist == "README.md" and not hp.is_file():
                continue
            self.assertIn("gemini-pro-orchestrator-argon", hp.read_text(encoding="utf-8"), rel_hist)

        zero_argon_active_files = [
            "docs/harness/multi-engine-dispatch.md",
            ".agents/skills/ultimate-make/SKILL.md",
            ".agents/skills/multi-agent-conference/SKILL.md",
            ".agents/skills/agent-legion/SKILL.md",
            ".agents/skills/terukirdo-roles/SKILL.md",
            ".agents/skills/terukirdo-roles/sub-skills/codex-worker.md",
            "docs/harness/slash-skills/codex/SKILL.md",
            *(f".agents/skills/terukirdo-roles/personas/{role}.md" for role in EXPECTED_AGENTS),
        ]
        for rel_active in zero_argon_active_files:
            a_text = (REPO_ROOT / rel_active).read_text(encoding="utf-8")
            self.assertNotIn(
                "gemini-pro-orchestrator-argon",
                a_text,
                f"Retired slug gemini-pro-orchestrator-argon must be 0 occurrences in {rel_active}",
            )

        # Preserve "Gemini 4 Argon" retired standalone Argon slot note in multi-agent-conference/SKILL.md
        mac_text = (REPO_ROOT / ".agents" / "skills" / "multi-agent-conference" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Gemini 4 Argon", mac_text)

        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        for role in EXPECTED_AGENTS:
            p_text = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            for tok in ("v1.6.1", "6-Mode", "v1.5.32", "v1.5.30", "v1.5.29", "v1.5.23"):
                self.assertIn(tok, p_text, f"Persona {role}.md missing {tok!r}")

    def test_07_common_py_zero_diff_cve_2022_24765_and_hook_latency_budget(self):
        self.assertTrue(hook_common.sys.dont_write_bytecode)
        self.assertFalse((HOOKS_DIR / "__pycache__").exists())

        if (REPO_ROOT / ".git").exists():
            res = subprocess.run(
                [
                    "git",
                    "-c",
                    "core.fsmonitor=false",
                    "diff",
                    "--name-only",
                    "HEAD",
                    "--",
                    ".agents/hooks/common.py",
                ],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.strip(), "", "ADR-04 violation: .agents/hooks/common.py must stay 0-diff")

        # Colocated .git + .jj must NOT short-circuit before git rev-parse (preserving Git CVE-2022-24765 check),
        # while non-colocated .jj-only root resolves via _is_jj_root without spawning git.
        with tempfile.TemporaryDirectory() as td:
            jj_only = Path(td) / "jj_only"
            (jj_only / ".jj" / "repo").mkdir(parents=True)
            sub_jj = jj_only / "src"
            sub_jj.mkdir()
            with mock.patch("common.subprocess.check_output") as mock_git_out:
                resolved_jj = hook_common.resolve_repo_root({"cwd": str(sub_jj)})
                self.assertEqual(Path(resolved_jj), jj_only.resolve())
                mock_git_out.assert_not_called()

            colocated = Path(td) / "colocated"
            (colocated / ".git").mkdir(parents=True)
            (colocated / ".jj" / "repo").mkdir(parents=True)
            sub_co = colocated / "pkg"
            sub_co.mkdir()
            with mock.patch(
                "common.subprocess.check_output",
                side_effect=subprocess.CalledProcessError(128, "git"),
            ) as mock_co_git:
                resolved_co = hook_common.resolve_repo_root({"cwd": str(sub_co)})
                mock_co_git.assert_called_once()
                # When git rejects unsafe colocated repo (rc=128), resolve_repo_root falls back to sub_co, NOT colocated root!
                self.assertEqual(Path(resolved_co), sub_co.resolve())

        # Latency budget check: P50 < 500 ms across 5 warm PreToolUse subprocess runs
        durations_ms: list[float] = []
        for _ in range(5):
            t0 = time.perf_counter()
            rc, _, parsed = self._run_pre_hook_subprocess(
                "run_command",
                {"CommandLine": "git status --short"},
            )
            dt_ms = (time.perf_counter() - t0) * 1000.0
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "allow")
            durations_ms.append(dt_ms)
        p50_ms = statistics.median(durations_ms)
        self.assertLess(p50_ms, 500.0, f"PreToolUse P50 latency {p50_ms:.1f}ms exceeded 500ms budget")

    def test_08_untouched_baseline_zero_diff_156_badge_and_purity(self):
        self.assertEqual(len(UNTOUCHED_24_BASELINE_TEST_FILES), 24)
        for fname in UNTOUCHED_24_BASELINE_TEST_FILES:
            self.assertTrue((REPO_ROOT / "tests" / "harness" / fname).is_file(), fname)

        always_zero_diff_paths = [
            ".agents/hooks/common.py",
            ".agents/hooks/post_tool_use_review.py",
            ".agents/hooks/stop_quality_gate.py",
            ".agents/hooks.json",
            ".agents/skills.json",
            "scripts/harness/codex_worker.py",
            *(f"tests/harness/{fname}" for fname in UNTOUCHED_16_ALWAYS_ZERO_DIFF_TEST_FILES),
        ]

        if (REPO_ROOT / ".git").exists():
            res = subprocess.run(
                [
                    "git",
                    "-c",
                    "core.fsmonitor=false",
                    "diff",
                    "--name-only",
                    "HEAD",
                    "--",
                    *always_zero_diff_paths,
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
                f"Protected baseline files modified against zero-diff invariant: {modified}",
            )

            head_res = subprocess.run(
                ["git", "-c", "core.fsmonitor=false", "rev-parse", "HEAD"],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(head_res.returncode, 0, head_res.stderr)
            head_sha = head_res.stdout.strip()

            # Once Stage-1 commit is recorded (Stage-1 HEAD or post-Stage-2 HEAD), ALL 24 baseline
            # test files, sync_harness.py, and all 9 personas/*.md MUST also be 0-diff vs HEAD!
            if head_sha != PRE_STAGE1_BASE_HEAD:
                stage2_protected = [
                    "scripts/harness/sync_harness.py",
                    *(f"tests/harness/{fname}" for fname in UNTOUCHED_24_BASELINE_TEST_FILES),
                    *(f".agents/skills/terukirdo-roles/personas/{role}.md" for role in EXPECTED_AGENTS),
                ]
                s2_res = subprocess.run(
                    [
                        "git",
                        "-c",
                        "core.fsmonitor=false",
                        "diff",
                        "--name-only",
                        "HEAD",
                        "--",
                        *stage2_protected,
                    ],
                    cwd=str(REPO_ROOT),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                self.assertEqual(s2_res.returncode, 0, s2_res.stderr)
                s2_mod = [ln.strip() for ln in s2_res.stdout.splitlines() if ln.strip()]
                self.assertEqual(
                    s2_mod,
                    [],
                    f"Stage-2 zero-diff violation against Stage-1/final HEAD: {s2_mod}",
                )

            pre_cache_path = REPO_ROOT / ".terkirdo_pre_cache.md"
            if pre_cache_path.is_file():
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

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 156)

        readme_path = REPO_ROOT / "README.md"
        if readme_path.is_file():
            readme_text = readme_path.read_text(encoding="utf-8")
            self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)
            self.assertNotIn("/codesearch", readme_text)

        extra_forbidden = ("Opus 5.5", "Sonnet 5.5")
        skill_md_files = list(sorted((REPO_ROOT / ".agents" / "skills").rglob("*.md")))
        slash_skill_md = REPO_ROOT / "docs" / "harness" / "slash-skills" / "codex" / "SKILL.md"
        if slash_skill_md.is_file():
            skill_md_files.append(slash_skill_md)
        for md_path in skill_md_files:
            if "skillopt-engine" in md_path.parts:
                continue
            rel_md = md_path.relative_to(REPO_ROOT).as_posix()
            s_text = md_path.read_text(encoding="utf-8")
            for pat in FORBIDDEN_SKILL_PATTERNS + extra_forbidden:
                self.assertNotIn(pat, s_text, f"Forbidden skill substring '{pat}' in {rel_md}")

        allowed_modules = set(sys.stdlib_module_names) | {
            "common",
            "codex_worker",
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

        skip_dirs = {".git", ".jj", "venv", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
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

        if (REPO_ROOT / "MEMORY.md").is_file():
            memory_text = (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8")
            traj_text = (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8")
            state_text = (REPO_ROOT / "docs" / "handoff" / "current-state.md").read_text(encoding="utf-8")

            for spec_id in (
                "SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT",
                "SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT",
                "SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT",
                "SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT",
                "SPEC-20261219-HELIUM-CODEX-WORKER-SKILL",
                "SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT",
            ):
                self.assertIn(spec_id, memory_text)
                self.assertIn(spec_id, traj_text)

            for dt in ("2026-12-04", "2026-12-12", "2026-12-15", "2026-12-17", "2026-12-19", "2026-12-20"):
                self.assertIn(dt, state_text)
            self.assertIn("SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT", state_text)


if __name__ == "__main__":
    unittest.main()
