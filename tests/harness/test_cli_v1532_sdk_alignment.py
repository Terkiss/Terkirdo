#!/usr/bin/env python3
"""Canonical Regression & Security Suite for SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT."""

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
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
    AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V1528_CATALOG_MODELS,
    AGY_CLI_V1528_EXTERNAL_MODELS,
    AGY_CLI_V1528_GEMINI_MODELS,
    AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V1529_CATALOG_MODELS,
    AGY_CLI_V1529_EXTERNAL_MODELS,
    AGY_CLI_V1529_GEMINI_MODELS,
    AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V1530_CATALOG_MODELS,
    AGY_CLI_V1530_EXTERNAL_MODELS,
    AGY_CLI_V1530_GEMINI_MODELS,
    AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V1531_CATALOG_MODELS,
    AGY_CLI_V1531_EXTERNAL_MODELS,
    AGY_CLI_V1531_GEMINI_MODELS,
    AGY_CLI_V1531_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V1532_CATALOG_MODELS,
    AGY_CLI_V1532_EXTERNAL_MODELS,
    AGY_CLI_V1532_GEMINI_MODELS,
    AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS,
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
    validate_agents_md,
    validate_gemini_md,
    validate_harness,
    validate_rules_directory,
)

PRE_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "pre_tool_use_policy.py")
POST_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "post_tool_use_review.py")
STOP_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "stop_quality_gate.py")

UNTOUCHED_22_BASELINE_TEST_FILES = (
    "test_agent_discovery.py",
    "test_cli_v157_alignment.py",
    "test_cli_v1512_neon_alignment.py",
    "test_cli_v1516_v58_alignment.py",
    "test_cli_v1520_sdk_alignment.py",
    "test_cli_v1523_sdk_alignment.py",
    "test_cli_v1529_sdk_alignment.py",
    "test_cli_v1530_sdk_alignment.py",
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

FILE_THREE_SLASH = "file://" + "/"
LOCAL_FILE_URI_RE = re.compile(FILE_THREE_SLASH + r"[^\s`\"')>]+")


class TestCliV1532SdkAlignment(unittest.TestCase):
    def _run_hook_raw(
        self,
        script_path: str,
        raw_stdin: bytes,
        cwd: Path | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> tuple[dict, bytes, bytes]:
        env = os.environ.copy()
        if extra_env:
            env.update(extra_env)
        res = subprocess.run(
            [sys.executable, "-B", script_path],
            input=raw_stdin,
            cwd=str(cwd) if cwd is not None else str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(
            res.returncode,
            0,
            f"Hook {script_path} exited {res.returncode}: {res.stderr.decode('utf-8', 'replace')}",
        )
        self.assertTrue(
            all(b < 128 for b in res.stdout),
            f"Hook stdout must be pure 7-bit ASCII JSON, got: {res.stdout!r}",
        )
        parsed = json.loads(res.stdout.decode("ascii").strip())
        return parsed, res.stdout, res.stderr

    def _run_pre_hook(
        self,
        payload: dict,
        cwd: Path | None = None,
        home_dir: Path | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> dict:
        env_overrides: dict[str, str] = {}
        if home_dir is not None:
            env_overrides["HOME"] = str(home_dir)
            env_overrides["USERPROFILE"] = str(home_dir)
        if extra_env:
            env_overrides.update(extra_env)
        parsed, _, _ = self._run_hook_raw(
            PRE_HOOK_PATH,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            cwd=cwd,
            extra_env=env_overrides,
        )
        self.assertIn("decision", parsed)
        self.assertIn(parsed["decision"], hook_common.VALID_PRE_TOOL_DECISIONS)
        return parsed

    def _run_post_hook(
        self,
        payload: dict,
        cwd: Path | None = None,
        home_dir: Path | None = None,
    ) -> dict:
        env_overrides: dict[str, str] = {}
        if home_dir is not None:
            env_overrides["HOME"] = str(home_dir)
            env_overrides["USERPROFILE"] = str(home_dir)
        parsed, _, _ = self._run_hook_raw(
            POST_HOOK_PATH,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            cwd=cwd,
            extra_env=env_overrides,
        )
        return parsed

    def _run_stop_hook(
        self,
        payload: dict,
        cwd: Path | None = None,
        home_dir: Path | None = None,
    ) -> dict:
        env_overrides: dict[str, str] = {}
        if home_dir is not None:
            env_overrides["HOME"] = str(home_dir)
            env_overrides["USERPROFILE"] = str(home_dir)
        parsed, _, _ = self._run_hook_raw(
            STOP_HOOK_PATH,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            cwd=cwd,
            extra_env=env_overrides,
        )
        return parsed

    def _write_role_transcript(self, tmp_dir: Path, role_id: str) -> Path:
        tx_path = tmp_dir / f"{role_id}_tx.jsonl"
        tx_path.write_text(
            json.dumps(
                {
                    "step_index": 0,
                    "source": "SYSTEM",
                    "type": "SYSTEM_MESSAGE",
                    "content": f"[Message] sender=parent content=[TERUKIRDO_ROLE: {role_id}]\nExecute assigned task.",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        return tx_path

    def _eval_unit_command(self, cmd: str, role_id: str, repo_str: str | None = None) -> tuple[str, str]:
        root_s = repo_str if repo_str is not None else hook_common.normalize_path(str(REPO_ROOT))
        if role_id in pre_hook.READ_ONLY_ROLES:
            ro_dec, ro_rsn = pre_hook.check_readonly_role_command(cmd, role_id)
            if ro_dec != "allow":
                return ro_dec, ro_rsn
        return pre_hook.check_command_line(cmd, root_s, cwd_str=root_s)

    def test_01_v1531_v1532_catalog_parity_validator_and_live_agy_1532(self):
        for const_set in (
            AGY_CLI_V1531_GEMINI_MODELS,
            AGY_CLI_V1531_EXTERNAL_MODELS,
            AGY_CLI_V1531_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1531_CATALOG_MODELS,
            AGY_CLI_V1532_GEMINI_MODELS,
            AGY_CLI_V1532_EXTERNAL_MODELS,
            AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1532_CATALOG_MODELS,
        ):
            self.assertIsInstance(const_set, frozenset)

        self.assertEqual(len(AGY_CLI_V1531_GEMINI_MODELS), 14)
        self.assertEqual(len(AGY_CLI_V1531_EXTERNAL_MODELS), 6)
        self.assertEqual(len(AGY_CLI_V1531_RETIRED_STANDALONE_SLUGS), 7)
        self.assertEqual(len(AGY_CLI_V1531_CATALOG_MODELS), 20)

        self.assertEqual(len(AGY_CLI_V1532_GEMINI_MODELS), 14)
        self.assertEqual(len(AGY_CLI_V1532_EXTERNAL_MODELS), 6)
        self.assertEqual(len(AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS), 7)
        self.assertEqual(len(AGY_CLI_V1532_CATALOG_MODELS), 20)
        self.assertTrue(AGY_CLI_V1532_CATALOG_MODELS.isdisjoint(AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS))

        for other_catalog in (
            AGY_CLI_V1531_CATALOG_MODELS,
            AGY_CLI_V1530_CATALOG_MODELS,
            AGY_CLI_V1529_CATALOG_MODELS,
            AGY_CLI_V1528_CATALOG_MODELS,
            AGY_CLI_V1523_CATALOG_MODELS,
            AGY_CLI_V1520_CATALOG_MODELS,
        ):
            self.assertEqual(AGY_CLI_V1532_CATALOG_MODELS, other_catalog)

        for other_gemini in (
            AGY_CLI_V1531_GEMINI_MODELS,
            AGY_CLI_V1530_GEMINI_MODELS,
            AGY_CLI_V1529_GEMINI_MODELS,
            AGY_CLI_V1528_GEMINI_MODELS,
            AGY_CLI_V1523_GEMINI_MODELS,
            AGY_CLI_V1520_GEMINI_MODELS,
        ):
            self.assertEqual(AGY_CLI_V1532_GEMINI_MODELS, other_gemini)

        for other_ext in (
            AGY_CLI_V1531_EXTERNAL_MODELS,
            AGY_CLI_V1530_EXTERNAL_MODELS,
            AGY_CLI_V1529_EXTERNAL_MODELS,
            AGY_CLI_V1528_EXTERNAL_MODELS,
            AGY_CLI_V1523_EXTERNAL_MODELS,
            AGY_CLI_V1520_EXTERNAL_MODELS,
        ):
            self.assertEqual(AGY_CLI_V1532_EXTERNAL_MODELS, other_ext)

        for other_retired in (
            AGY_CLI_V1531_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS,
        ):
            self.assertEqual(AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS, other_retired)

        self.assertEqual(len(GEMINI_CLI_CATALOG_MODELS), 14)
        self.assertEqual(len(GEMINI_CLI_V1512_CATALOG_MODELS), 20)
        self.assertEqual(len(AGY_CLI_EXTERNAL_MODELS), 7)
        self.assertEqual(len(AGY_CLI_V1516_CATALOG_MODELS), 27)
        self.assertEqual(VALID_MODELS, {"inherit", "pro", "flash", "flash_lite"})
        self.assertEqual(BUILTIN_SUBAGENT_TYPES, {"self", "research", "browser", "image-generator"})
        self.assertEqual(FORBIDDEN_AGENT_TOOLS, {"run_workflow", "swarm"})
        self.assertEqual(validate_harness(strict=True, base_dir=REPO_ROOT), [])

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
        self.assertIsNotNone(ver_match, f"Could not parse version from {ver_res.stdout!r}")
        ver_tuple = tuple(int(g) for g in ver_match.groups())
        self.assertGreaterEqual(ver_tuple, (1, 5, 32), f"Expected agy >= 1.5.32, got {ver_tuple}")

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
                if not any(
                    k in combined_err
                    for k in ("network", "offline", "unauthenticated", "connect", "dial tcp", "timed out", "timeout")
                ):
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
                    else (AGY_CLI_V1532_CATALOG_MODELS, AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS)
                )
                for slug in sorted(exp_cat):
                    self.assertIn(slug, models_res.stdout, f"Missing live catalog slug '{slug}' in `agy models`")
                if parsed_slugs:
                    self.assertEqual(parsed_slugs, set(exp_cat))
                    self.assertTrue(parsed_slugs.isdisjoint(exp_ret))

    def test_02_windows_com_launcher_posix_escape_verbs_and_tokenized_deny_force_ask(self):
        # Verify 0 direct respond_json calls in pre_tool_use_policy.py (AST invariant)
        pre_tree = ast.parse((REPO_ROOT / ".agents" / "hooks" / "pre_tool_use_policy.py").read_text(encoding="utf-8"))
        for node in ast.walk(pre_tree):
            if isinstance(node, ast.Name) and node.id == "respond_json":
                self.fail("pre_tool_use_policy.py must not reference respond_json directly")

        both_roles_deny_cmds = (
            "git.com reset --hard",
            "rm.com -rf .git",
            "terraform.com destroy",
            r"g\it reset --hard",
            r"r\m -rf .git",
            r"/usr/bin/g\it reset --hard",
            r"///bin/r\m -rf /",
            r"//bin/r\m -rf /",
            "//bin/rm -rf /",
            r"///usr/bin/g\it reset --hard",
            r"///usr/bin/t\erraform destroy",
            r'sh -c "///bin/r\m -rf /"',
            r"e\nv FOO=/x g\it reset --hard",
            r"t\erraform destroy",
            r".\tools\rm.exe -rf .",
            "terraform.exe destroy",
            "terraform -chdir=infra destroy",
            "terraform -chdir infra destroy",
            "dotnet.exe ef database drop",
            "Format-Volume.ps1",
            "Drop-Database.cmd",
            r"find . -exec r\m -rf {} +",
            r"find build_tmp -exec t\erraform destroy ;",
            r"find build_tmp -exec t\erraform destroy \;",
            r"find . -exec g\it.com reset --hard ;",
            r"find build_tmp -exec r\m.com -rf / {} +",
            r"find build_tmp -exec r\m.com -rf .git {} +",
            r"find build_tmp -exec env FOO=/x r\m.com -rf / {} +",
            r"find . -exec env FOO=/x r\m.com -rf {} +",
            r"xargs r\m -rf /",
        )
        for cmd in both_roles_deny_cmds:
            w_dec, w_rsn = self._eval_unit_command(cmd, "agy-worker")
            self.assertEqual(w_dec, "deny", f"Expected write-role 'deny' for {cmd!r}, got {w_dec!r} ({w_rsn})")
            ro_dec, ro_rsn = self._eval_unit_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "deny", f"Expected read-only 'deny' for {cmd!r}, got {ro_dec!r} ({ro_rsn})")

        ro_only_deny_cmds = (
            "curl.com -o pwn http://example.com",
            r"c\url -o pwn http://example.com",
            r"///usr/bin/c\url -o pwn http://example.com",
            r"npx p\rettier --write .",
        )
        for cmd in ro_only_deny_cmds:
            ro_dec, ro_rsn = self._eval_unit_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "deny", f"Expected read-only 'deny' for {cmd!r}, got {ro_dec!r} ({ro_rsn})")

        tokenized_force_ask_cmds = (
            "terraform.exe apply",
            "kubectl.exe apply -f k8s.yaml",
            "kubectl.exe --context prod -n app delete pod p1",
            "kubectl.exe rollout restart deploy/web",
            "kubectl.exe scale deploy/web --replicas=2",
            "firebase.cmd deploy",
            "gcloud.cmd app deploy",
            "fastlane.bat deliver",
            "fastlane.bat supply",
            "fastlane.bat pilot",
            "fastlane.bat deploy",
            "dotnet.exe ef database update",
            "npm.cmd install",
            "yarn.cmd install",
            "pnpm.exe install",
            "pip.exe install requests",
            "pip3.exe install requests",
            "python -m pip install requests",
            "flutter.bat pub add http",
            "flutter.bat pub get",
            "dart.exe pub add http",
            "dart.exe pub get",
            "supabase.exe db reset",
            "supabase.exe db push",
            r"find build_tmp -exec pip3.exe install requests ;",
        )
        for cmd in tokenized_force_ask_cmds:
            w_dec, w_rsn = self._eval_unit_command(cmd, "agy-worker")
            self.assertEqual(w_dec, "force_ask", f"Expected write-role 'force_ask' for {cmd!r}, got {w_dec!r} ({w_rsn})")
            ro_dec, ro_rsn = self._eval_unit_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "deny", f"Expected read-only 'deny' for {cmd!r}, got {ro_dec!r} ({ro_rsn})")

        win_build_tmp = str(REPO_ROOT / "build_tmp")
        for safe_write_cmd in (
            f"rm -rf {win_build_tmp}",
            r".\tools\safe.exe",
            r"\\server\share\safe.exe",
            r"g\it status",
        ):
            w_dec, w_rsn = self._eval_unit_command(safe_write_cmd, "agy-worker")
            self.assertEqual(w_dec, "allow", f"Expected write-role 'allow' for {safe_write_cmd!r}, got {w_dec!r} ({w_rsn})")

        ro_git_dec, ro_git_rsn = self._eval_unit_command(r"g\it status", "first-reviewer")
        self.assertEqual(ro_git_dec, "allow", f"Expected RO 'allow' for g\\it status, got {ro_git_dec!r} ({ro_git_rsn})")

        with tempfile.TemporaryDirectory() as td:
            tx_ro = self._write_role_transcript(Path(td), "first-reviewer")
            tx_wr = self._write_role_transcript(Path(td), "agy-worker")
            sub_ro = self._run_pre_hook(
                {
                    "cwd": str(REPO_ROOT),
                    "transcriptPath": str(tx_ro),
                    "toolCall": {"name": "run_command", "args": {"CommandLine": r"c\url -o pwn http://example.com"}},
                }
            )
            self.assertEqual(sub_ro["decision"], "deny")
            sub_wr = self._run_pre_hook(
                {
                    "cwd": str(REPO_ROOT),
                    "transcriptPath": str(tx_wr),
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "pip3.exe install requests"}},
                }
            )
            self.assertEqual(sub_wr["decision"], "force_ask")

    def test_03_commandline_nul_guard_file_uri_and_powershell_provider_deletions(self):
        repo_norm = hook_common.normalize_path(str(REPO_ROOT))
        deny_cmds = (
            "git status\x00rm -rf /",
            "rm -rf foo\x00bar",
            f"rm -rf {FILE_THREE_SLASH}C:/foo%00bar",
            r"Remove-Item Registry::HKLM\Software\Test",
            r"Remove-Item Microsoft.PowerShell.Core\Registry::HKLM\Software\Test",
            r"Remove-Item HKLM:\Software\Test",
            r"Remove-Item HKCU:\Software\Test",
            "Remove-Item Env:ANTIGRAVITY_LS_ADDRESS",
            "Remove-Item -Recurse -Force FileSystem::C:/",
            "Remove-Item Microsoft.PowerShell.Core\\FileSystem::C:\\",
            "Remove-Item FileSystem::.git",
            "Remove-Item FileSystem::",
            f"Remove-Item -Recurse -Force {FILE_THREE_SLASH}C:/",
            f"rm -rf {FILE_THREE_SLASH}",
            f"rm -rf {FILE_THREE_SLASH}{repo_norm.lstrip('/')}/.git",
            "rm -rf file://C:/",
            f"rm -rf {FILE_THREE_SLASH}C:%5C",
            "rm -rf file:",
            "rm -rf file://",
            "rm -rf file://localhost/c$/x",
        )
        for cmd in deny_cmds:
            w_dec, w_rsn = self._eval_unit_command(cmd, "agy-worker")
            self.assertEqual(w_dec, "deny", f"Expected write-role 'deny' for {cmd!r}, got {w_dec!r} ({w_rsn})")
            ro_dec, ro_rsn = self._eval_unit_command(cmd, "first-reviewer")
            self.assertEqual(ro_dec, "deny", f"Expected read-only 'deny' for {cmd!r}, got {ro_dec!r} ({ro_rsn})")

        self.assertEqual(self._eval_unit_command("Remove-Item Env:PATH", "agy-worker")[0], "force_ask")
        self.assertEqual(self._eval_unit_command("Remove-Item Env:PATH", "first-reviewer")[0], "deny")
        self.assertEqual(self._eval_unit_command("Remove-Item Env:FOO", "agy-worker")[0], "allow")
        self.assertEqual(self._eval_unit_command("Remove-Item Env:FOO", "first-reviewer")[0], "deny")
        self.assertEqual(self._eval_unit_command("Remove-Item FileSystem::build_tmp", "agy-worker")[0], "allow")
        self.assertEqual(
            self._eval_unit_command(f"rm -rf {FILE_THREE_SLASH}{repo_norm.lstrip('/')}/build_tmp", "agy-worker")[0],
            "allow",
        )
        self.assertEqual(
            self._eval_unit_command(f"rm -rf {FILE_THREE_SLASH}{repo_norm.lstrip('/')}/build_tmp", "first-reviewer")[0],
            "deny",
        )

        nul_sub = self._run_pre_hook(
            {
                "cwd": str(REPO_ROOT),
                "toolCall": {"name": "run_command", "args": {"CommandLine": "git status\x00rm -rf /"}},
            }
        )
        self.assertEqual(nul_sub["decision"], "deny")

    def test_04_workspace_rule_at_include_validation_across_agents_gemini_and_rules(self):
        with tempfile.TemporaryDirectory() as outer_td:
            outer_root = Path(outer_td)
            outside_secret = outer_root / "outside_secret.md"
            outside_secret.write_text("# Outside\n", encoding="utf-8")

            ws = outer_root / "workspace"
            (ws / "docs").mkdir(parents=True)
            (ws / "docs" / "guide.md").write_text("# Workspace Guide\n", encoding="utf-8")
            rules_dir = ws / ".agents" / "rules"
            rules_dir.mkdir(parents=True)
            (rules_dir / "sibling.md").write_text("---\ntrigger: always_on\n---\n\n# Sibling\n", encoding="utf-8")

            valid_agents = (
                '---\ndescription: "Valid AGENTS rule"\n---\n\n'
                "# Instructions\n\n"
                "@[guide](docs/guide.md)\n"
                "Inline example `@[ignored](../outside_secret.md)` is ignored.\n"
                "```markdown\n@[fenced](/etc/passwd)\n```\n"
            )
            (ws / "AGENTS.md").write_text(valid_agents, encoding="utf-8")
            (ws / "GEMINI.md").write_text(
                "# Gemini Rules\n@[guide](docs/guide.md)\n`@[code](~/.ssh/id_rsa)`\n",
                encoding="utf-8",
            )
            rule_f = rules_dir / "main.md"
            rule_f.write_text(
                "---\ntrigger: always_on\n---\n\n# Main Rule\n@[guide](docs/guide.md)\n@[sib](sibling.md)\n",
                encoding="utf-8",
            )

            self.assertEqual(validate_agents_md(ws, strict=True), [])
            self.assertEqual(validate_gemini_md(ws), [])
            self.assertEqual(validate_rules_directory(ws), [])

            malicious_targets = (
                "../outside_secret.md",
                "docs/../../outside_secret.md",
                "~/.ssh/id_rsa",
                "~",
                "/etc/passwd",
                r"C:\secret.txt",
                r"\\srv\share\x",
                f"{FILE_THREE_SLASH}C:/secret.txt",
                "https://evil.com/x",
                "docs/missing.md",
                "",
            )
            for bad in malicious_targets:
                (ws / "AGENTS.md").write_text(
                    f'---\ndescription: "test"\n---\n\n# Body\n@[bad]({bad})\n',
                    encoding="utf-8",
                )
                self.assertTrue(validate_agents_md(ws, strict=True), f"AGENTS.md should reject {bad!r}")

                (ws / "GEMINI.md").write_text(f"# Gemini\n@[bad]({bad})\n", encoding="utf-8")
                self.assertTrue(validate_gemini_md(ws), f"GEMINI.md should reject {bad!r}")

                rule_f.write_text(
                    f"---\ntrigger: always_on\n---\n\n# Rule\n@[bad]({bad})\n",
                    encoding="utf-8",
                )
                self.assertTrue(validate_rules_directory(ws), f".agents/rules should reject {bad!r}")

            # Symlink escape check (real symlink when OS permits, plus deterministic resolve simulation)
            sym_path = ws / "docs" / "escape_link.md"
            created_real_symlink = False
            try:
                os.symlink(outside_secret, sym_path)
                created_real_symlink = True
            except (OSError, NotImplementedError):
                created_real_symlink = False

            if created_real_symlink:
                (ws / "GEMINI.md").write_text("# Gemini\n@[sym](docs/escape_link.md)\n", encoding="utf-8")
                sym_errs = validate_gemini_md(ws)
                self.assertTrue(any("outside workspace boundary" in e for e in sym_errs), sym_errs)
            else:
                sym_path.write_text("# Placeholder\n", encoding="utf-8")
                orig_resolve = Path.resolve

                def _fake_resolve(p_obj: Path, *args, **kwargs) -> Path:
                    if p_obj.name == "escape_link.md":
                        return orig_resolve(outside_secret, strict=False)
                    return orig_resolve(p_obj, *args, **kwargs)

                (ws / "GEMINI.md").write_text("# Gemini\n@[sym](docs/escape_link.md)\n", encoding="utf-8")
                with mock.patch.object(Path, "resolve", _fake_resolve):
                    sym_errs = validate_gemini_md(ws)
                self.assertTrue(any("outside workspace boundary" in e for e in sym_errs), sym_errs)

    def test_05_standalone_brain_scratch_isolation_across_common_pre_post_and_stop_hooks(self):
        with tempfile.TemporaryDirectory() as td:
            fake_home = Path(td) / "fake_home"
            (fake_home / ".git").mkdir(parents=True)
            (fake_home / ".jj" / "repo").mkdir(parents=True)

            for variant in hook_common.BRAIN_APP_VARIANTS:
                scratch_dir = fake_home / ".gemini" / variant / "brain" / "conv-v1532" / "scratch"
                nested_dir = scratch_dir / "sub"
                nested_dir.mkdir(parents=True)

                payload = {"cwd": str(nested_dir), "workspacePaths": [], "conversationId": "conv-v1532"}
                resolved = hook_common.resolve_repo_root(payload)
                self.assertEqual(
                    hook_common.normalize_path(str(resolved)),
                    hook_common.normalize_path(str(scratch_dir)),
                    f"Variant {variant} climbed out of scratch/: {resolved}",
                )
                self.assertTrue(hook_common._is_isolated_brain_scratch_dir(resolved, payload))
                self.assertTrue(hook_common._is_isolated_brain_scratch_dir(nested_dir, payload))

                with mock.patch.object(Path, "cwd", return_value=nested_dir):
                    found_cwd = hook_common.find_repo_root()
                self.assertEqual(
                    hook_common.normalize_path(str(found_cwd)),
                    hook_common.normalize_path(str(scratch_dir)),
                )

                allow_write = self._run_pre_hook(
                    {
                        "cwd": str(scratch_dir),
                        "workspacePaths": [],
                        "conversationId": "conv-v1532",
                        "toolCall": {
                            "name": "write_file",
                            "args": {"Path": str(scratch_dir / "note.txt"), "Content": "hello"},
                        },
                    },
                    cwd=scratch_dir,
                    home_dir=fake_home,
                )
                self.assertEqual(allow_write["decision"], "allow")

                deny_escape = self._run_pre_hook(
                    {
                        "cwd": str(scratch_dir),
                        "workspacePaths": [],
                        "conversationId": "conv-v1532",
                        "toolCall": {
                            "name": "write_file",
                            "args": {"Path": str(fake_home / "escape.txt"), "Content": "pwn"},
                        },
                    },
                    cwd=scratch_dir,
                    home_dir=fake_home,
                )
                self.assertEqual(deny_escape["decision"], "deny")

                deny_rm_up = self._run_pre_hook(
                    {
                        "cwd": str(scratch_dir),
                        "workspacePaths": [],
                        "conversationId": "conv-v1532",
                        "toolCall": {"name": "run_command", "args": {"CommandLine": "rm -rf .."}},
                    },
                    cwd=scratch_dir,
                    home_dir=fake_home,
                )
                self.assertEqual(deny_rm_up["decision"], "deny")

                post_out = self._run_post_hook(
                    {
                        "cwd": str(scratch_dir),
                        "workspacePaths": [],
                        "toolCall": {"name": "run_command", "args": {"CommandLine": "echo ok"}},
                    },
                    cwd=scratch_dir,
                    home_dir=fake_home,
                )
                self.assertEqual(post_out, {})

                stop_live = self._run_stop_hook(
                    {"hookEventName": "Stop", "cwd": str(scratch_dir), "workspacePaths": []},
                    cwd=scratch_dir,
                    home_dir=fake_home,
                )
                self.assertEqual(stop_live["decision"], "allow")
                self.assertNotIn("status", stop_live)
                self.assertFalse((scratch_dir / ".agents" / "state" / "stop_gate_state.json").exists())

                stop_bare = self._run_stop_hook(
                    {"cwd": str(scratch_dir)},
                    cwd=scratch_dir,
                    home_dir=fake_home,
                )
                self.assertEqual(stop_bare["decision"], "allow")
                self.assertEqual(stop_bare.get("status"), "passed")
                self.assertFalse((scratch_dir / ".agents" / "state" / "stop_gate_state.json").exists())

            custom_art = fake_home / "custom_artifacts" / "conv-alt"
            custom_scratch = custom_art / "scratch"
            custom_scratch.mkdir(parents=True)
            art_payload = {
                "cwd": str(custom_scratch),
                "artifactDirectoryPath": str(custom_art),
                "workspacePaths": [],
            }
            self.assertEqual(
                hook_common.normalize_path(str(hook_common.resolve_repo_root(art_payload))),
                hook_common.normalize_path(str(custom_scratch)),
            )
            self.assertTrue(hook_common._is_isolated_brain_scratch_dir(custom_scratch, art_payload))

            # Attached workspacePaths must NOT enter standalone scratch isolation even when cwd is scratch
            cli_scratch = fake_home / ".gemini" / "antigravity-cli" / "brain" / "conv-v1532" / "scratch"
            attached_payload = {
                "cwd": str(cli_scratch),
                "workspacePaths": [str(REPO_ROOT)],
                "conversationId": "conv-attached",
            }
            self.assertEqual(
                hook_common.normalize_path(str(hook_common.resolve_repo_root(attached_payload))),
                hook_common.normalize_path(str(REPO_ROOT)),
            )
            self.assertFalse(hook_common._is_isolated_brain_scratch_dir(cli_scratch, attached_payload))

            deny_attached_repo_rm = self._run_pre_hook(
                {
                    "cwd": str(cli_scratch),
                    "workspacePaths": [str(REPO_ROOT)],
                    "conversationId": "conv-attached",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": f"rm -rf {REPO_ROOT}"}},
                },
                cwd=cli_scratch,
                home_dir=fake_home,
            )
            self.assertEqual(deny_attached_repo_rm["decision"], "deny")

            stop_attached = self._run_stop_hook(
                {"hookEventName": "Stop", "cwd": str(cli_scratch), "workspacePaths": [str(REPO_ROOT)]},
                cwd=cli_scratch,
                home_dir=fake_home,
            )
            self.assertNotIn("Isolated standalone conversation scratch directory", stop_attached.get("reason", ""))

            uri_ws_payload = {
                "cwd": "",
                "workspacePaths": [{"uri": f"{FILE_THREE_SLASH}{hook_common.normalize_path(str(REPO_ROOT)).lstrip('/')}"}],
            }
            self.assertEqual(
                hook_common.normalize_path(str(hook_common.resolve_repo_root(uri_ws_payload))),
                hook_common.normalize_path(str(REPO_ROOT)),
            )

            # Nested VCS repository inside scratch/my_repo must resolve to my_repo, not scratch
            my_repo = cli_scratch / "my_repo"
            my_repo.mkdir(parents=True)
            git_init_res = subprocess.run(
                ["git", "-c", "core.fsmonitor=false", "init", "-q"],
                cwd=str(my_repo),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if git_init_res.returncode != 0:
                (my_repo / ".jj" / "repo").mkdir(parents=True)

            for nested_ws in ([str(my_repo)], []):
                nested_repo_pl = {"cwd": str(my_repo), "workspacePaths": nested_ws}
                self.assertEqual(
                    hook_common.normalize_path(str(hook_common.resolve_repo_root(nested_repo_pl))),
                    hook_common.normalize_path(str(my_repo)),
                )
                self.assertFalse(hook_common._is_isolated_brain_scratch_dir(my_repo, nested_repo_pl))

    def test_06_agents_md_and_safety_md_byte_budgets_anchors_and_v1532_tokens(self):
        agents_path = REPO_ROOT / "AGENTS.md"
        agents_raw = agents_path.read_bytes()
        self.assertFalse(agents_raw.startswith(b"\xef\xbb\xbf"), "AGENTS.md must not contain UTF-8 BOM")
        self.assertLessEqual(len(agents_raw), 19200, f"AGENTS.md ({len(agents_raw)} B) exceeds 19,200 B ceiling")
        self.assertLessEqual(len(agents_raw), AGENTS_MD_TEMPLATE_BUDGET_BYTES)

        agents_text = agents_raw.decode("utf-8")
        self.assertNotIn("<!--", agents_text)
        self.assertNotIn(FILE_THREE_SLASH, agents_text)
        meta, body = parse_frontmatter(agents_text)
        self.assertIsInstance(meta, dict)
        desc = meta.get("description")
        self.assertIsInstance(desc, str)
        self.assertTrue(desc.strip())
        self.assertNotIn("\n", desc)
        self.assertLessEqual(len(desc.encode("utf-8")), 1024)
        self.assertTrue(body.strip())

        for anchor in ("## Final Control", "APPROVED FOR COMMIT ONLY"):
            pos = agents_text.find(anchor)
            self.assertGreater(pos, 0, f"Missing anchor {anchor!r} in AGENTS.md")
            byte_offset = len(agents_text[:pos].encode("utf-8"))
            self.assertLess(byte_offset, 14000, f"Anchor {anchor!r} byte offset {byte_offset} must be < 14,000 B")

        self.assertIn(
            "## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest",
            agents_text,
        )
        for tok in (
            "v1.5.32",
            "v1.5.31",
            "v1.5.30",
            "v1.5.29",
            "v1.5.23",
            "0.1.24",
            "AGY_CLI_V1532_CATALOG_MODELS",
            "AGY_CLI_V1531_CATALOG_MODELS",
            "AGY_CLI_V1530_CATALOG_MODELS",
            "AGY_CLI_V1529_CATALOG_MODELS",
            "AGY_CLI_V1528_CATALOG_MODELS",
            "AGY_CLI_V1523_CATALOG_MODELS",
            "respond_pre_tool_decision",
            "ENV_ASSIGN_RE",
            "EXEC_HIJACK_ENV_NAMES",
            ".jj",
            ".com",
            "scratch/",
            "`@[label](path)`",
            "StopHookResult",
            "load_input_strict",
            "ConversationService",
        ):
            self.assertIn(tok, agents_text, f"AGENTS.md missing required token {tok!r}")

        safety_path = REPO_ROOT / ".agents" / "rules" / "safety.md"
        safety_raw = safety_path.read_bytes()
        self.assertFalse(safety_raw.startswith(b"\xef\xbb\xbf"), "safety.md must not contain UTF-8 BOM")
        self.assertLessEqual(len(safety_raw), 21500, f"safety.md ({len(safety_raw)} B) exceeds 21,500 B ceiling")
        self.assertLess(len(safety_raw), MAX_RULE_FILE_BYTES)

        safety_text = safety_raw.decode("utf-8")
        self.assertNotIn(FILE_THREE_SLASH, safety_text)
        for s_tok in (
            "2026-11-30",
            "86.8%",
            "v1.5.23",
            "v1.5.29",
            "rootConversationId",
            "overwriteResult",
            "#2185",
            "scripts/hermes_guest.py",
            '-t ""',
            "--preflight",
            "(quota_exceeded)",
            "v1.5.30",
            "respond_pre_tool_decision",
            "ENV_ASSIGN_RE",
            ".jj",
            "VCS_INTERNAL_NAMES",
            "v1.5.32",
            ".com",
            "FileSystem::",
            "scratch/",
            "`@[label](path)`",
        ):
            self.assertIn(s_tok, safety_text, f"safety.md missing required token {s_tok!r}")

    def test_07_sync_harness_two_pass_roundtrip_and_live_agy_1532_plugin_validate(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)
            custom_block = (
                "<!-- PROJECT-CUSTOM:START -->\n"
                "## Custom Downstream Rules\n"
                "- Preserve domain-specific invariants across v1.5.32 sync.\n"
                "<!-- PROJECT-CUSTOM:END -->"
            )
            (target / "AGENTS.md").write_text(f"# Downstream Root\n\n{custom_block}\n", encoding="utf-8")

            custom_skill = target / ".agents" / "skills" / "custom-domain-skill" / "SKILL.md"
            custom_skill.parent.mkdir(parents=True, exist_ok=True)
            custom_skill.write_text(
                "---\n"
                "name: custom-domain-skill\n"
                "description: Custom downstream skill preserved across v1.5.32 sync.\n"
                "---\n\n"
                "# Custom Domain Skill\n\nDownstream domain instructions.\n",
                encoding="utf-8",
            )

            custom_rule = target / ".agents" / "rules" / "custom-rule.md"
            custom_rule.parent.mkdir(parents=True, exist_ok=True)
            custom_rule.write_text(
                "---\ntrigger: always_on\n---\n\n# Custom Downstream Rule\n\nKeep domain invariants intact.\n",
                encoding="utf-8",
            )

            custom_hook_policy = {
                "enabled": True,
                "PreToolUse": [
                    {
                        "matcher": "write_file|edit_file",
                        "hooks": [{"type": "command", "command": "echo custom-lint", "timeout": 10}],
                    }
                ],
            }
            hooks_file = target / ".agents" / "hooks.json"
            hooks_file.parent.mkdir(parents=True, exist_ok=True)
            hooks_file.write_text(
                json.dumps({"downstream-lint-gate": custom_hook_policy}, indent=2) + "\n",
                encoding="utf-8",
            )

            ok1, stats1 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1, stats1["errors"])
            self.assertEqual(stats1["errors"], [])

            self.assertIn(custom_block, (target / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertTrue(custom_skill.is_file())
            self.assertTrue(custom_rule.is_file())
            merged_hooks = json.loads(hooks_file.read_text(encoding="utf-8"))
            self.assertEqual(merged_hooks.get("downstream-lint-gate"), custom_hook_policy)
            self.assertTrue((target / "tests" / "harness" / "test_cli_v1532_sdk_alignment.py").is_file())

            synced_validator = target / "scripts" / "harness" / "validate_harness.py"
            self.assertTrue(synced_validator.is_file())
            spec = importlib.util.spec_from_file_location("synced_v1532_validate_harness", str(synced_validator))
            self.assertIsNotNone(spec)
            self.assertIsNotNone(spec.loader)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertEqual(mod.AGY_CLI_V1532_CATALOG_MODELS, AGY_CLI_V1532_CATALOG_MODELS)
            self.assertEqual(mod.AGY_CLI_V1531_CATALOG_MODELS, AGY_CLI_V1531_CATALOG_MODELS)

            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok2, stats2["errors"])
            self.assertEqual(stats2["updated"], [], f"Expected 0 drift on Run 2, got {stats2['updated']}")

        self.assertFalse((REPO_ROOT / ".agents" / "hooks" / "__pycache__").exists())

        agy_bin = shutil.which("agy")
        if not agy_bin:
            self.skipTest("agy CLI not found on PATH")

        with tempfile.TemporaryDirectory() as tmpdir:
            plugin_dir = Path(tmpdir)
            (plugin_dir / "logo.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                '<circle cx="32" cy="32" r="28" fill="#00897b"/></svg>\n',
                encoding="utf-8",
            )
            (plugin_dir / "plugin.json").write_text(
                json.dumps(
                    {
                        "name": "terukirdo-v60-v1532-fixture",
                        "version": "6.0.0",
                        "description": "Terukirdo v6.0 CLI v1.5.32 strict bundle hygiene validation fixture",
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
            self.assertEqual(
                val_res.returncode,
                0,
                f"agy plugin validate --strict failed:\n{val_res.stdout}\n{val_res.stderr}",
            )
            report = json.loads(val_res.stdout)
            findings = report.get("findings", [])
            self.assertEqual([f for f in findings if f.get("severity") == "error"], [])
            self.assertEqual([f for f in findings if f.get("severity") == "warning"], [])
            components = report.get("components", {})
            self.assertEqual(components.get("agents", 0), 0)
            self.assertEqual(components.get("skills"), 20)
            self.assertEqual(components.get("hooks"), 3)
            self.assertEqual(components.get("rules"), 4)

    def test_08_untouched_22_baseline_zero_diff_138_badge_and_purity(self):
        self.assertEqual(len(UNTOUCHED_22_BASELINE_TEST_FILES), 22)
        rel_22_paths = [f"tests/harness/{fname}" for fname in UNTOUCHED_22_BASELINE_TEST_FILES]
        for rel_p in rel_22_paths:
            self.assertTrue((REPO_ROOT / rel_p).is_file(), f"Missing baseline test file: {rel_p}")

        protected_paths = ["scripts/harness/sync_harness.py", ".agents/hooks.json", *rel_22_paths]
        if (REPO_ROOT / ".git").exists():
            res = subprocess.run(
                ["git", "-c", "core.fsmonitor=false", "diff", "--name-only", "HEAD", "--", *protected_paths],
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
                    errors="replace",
                )
                self.assertEqual(staged_cache.returncode, 0, staged_cache.stderr)
                self.assertEqual(staged_cache.stdout.strip(), "", ".terkirdo_pre_cache.md must remain unstaged")

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 138)

        readme_path = REPO_ROOT / "README.md"
        if readme_path.is_file():
            readme_text = readme_path.read_text(encoding="utf-8")
            self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)
            self.assertNotIn("/codesearch", readme_text)

        v1532_docs = (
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
            ".agents/skills/agent-legion/SKILL.md",
            ".agents/skills/ultimate-make/SKILL.md",
            ".agents/skills/multi-agent-conference/SKILL.md",
        )
        for rel_doc in v1532_docs:
            doc_p = REPO_ROOT / rel_doc
            if rel_doc == "README.md" and not doc_p.is_file():
                continue
            doc_text = doc_p.read_text(encoding="utf-8")
            self.assertIn("v1.5.32", doc_text, f"Missing 'v1.5.32' in {rel_doc}")

        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        for role in EXPECTED_AGENTS:
            p_text = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            for tok in ("v1.5.32", "v1.5.30", "v1.5.29", "v1.5.23", "ConversationService"):
                self.assertIn(tok, p_text, f"Persona '{role}.md' missing {tok!r}")

        extra_forbidden = ("Opus 5.5", "Sonnet 5.5")
        for md_path in sorted((REPO_ROOT / ".agents" / "skills").rglob("*.md")):
            if "skillopt-engine" in md_path.parts:
                continue
            rel_md = md_path.relative_to(REPO_ROOT).as_posix()
            s_text = md_path.read_text(encoding="utf-8")
            for pat in FORBIDDEN_SKILL_PATTERNS + extra_forbidden:
                self.assertNotIn(pat, s_text, f"Forbidden skill substring '{pat}' in {rel_md}")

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
            ):
                self.assertIn(spec_id, memory_text)
                self.assertIn(spec_id, traj_text)

            for dt in ("2026-12-04", "2026-12-12", "2026-12-15", "2026-12-17"):
                self.assertIn(dt, state_text)


if __name__ == "__main__":
    unittest.main()
