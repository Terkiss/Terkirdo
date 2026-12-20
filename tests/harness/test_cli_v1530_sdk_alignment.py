#!/usr/bin/env python3
"""Canonical Regression & Security Suite for SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT."""

import ast
import importlib.util
import io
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
    validate_hooks_config,
)

PRE_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "pre_tool_use_policy.py")
STOP_HOOK_PATH = str(REPO_ROOT / ".agents" / "hooks" / "stop_quality_gate.py")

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

UNTOUCHED_20_BASELINE_TEST_FILES = (
    *UNTOUCHED_19_BASELINE_TEST_FILES,
    "test_cli_v1523_sdk_alignment.py",
)

GATED_11_PRE_TOOLS = (
    "run_command",
    "write_file",
    "edit_file",
    "notebook_edit",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
    "invoke_subagent",
    "define_subagent",
    "run_workflow",
    "swarm",
)

FILE_THREE_SLASH = "file://" + "/"
LOCAL_FILE_URI_RE = re.compile(FILE_THREE_SLASH + r"[^\s`\"')>]+")


class TestCliV1530SdkAlignment(unittest.TestCase):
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
            [sys.executable, script_path],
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

    def _run_stop_hook(
        self,
        payload: dict,
        cwd: Path | None = None,
    ) -> dict:
        parsed, _, _ = self._run_hook_raw(
            STOP_HOOK_PATH,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            cwd=cwd,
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

    def _invoke_respond_pre_tool_decision(self, decision: object, reason: object = "") -> tuple[int, dict, str]:
        raw_buf = io.BytesIO()
        fake_stdout = io.TextIOWrapper(raw_buf, encoding="utf-8")
        with mock.patch.object(sys, "stdout", fake_stdout):
            with self.assertRaises(SystemExit) as cm:
                hook_common.respond_pre_tool_decision(decision, reason)  # type: ignore[arg-type]
        out_bytes = raw_buf.getvalue()
        self.assertTrue(all(b < 128 for b in out_bytes), f"Non-ASCII stdout bytes: {out_bytes!r}")
        out_str = out_bytes.decode("ascii")
        return int(cm.exception.code or 0), json.loads(out_str.strip()), out_str

    def test_01_v1530_catalog_parity_validator_and_live_agy_1530(self):
        for const_set in (
            AGY_CLI_V1530_GEMINI_MODELS,
            AGY_CLI_V1530_EXTERNAL_MODELS,
            AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1530_CATALOG_MODELS,
        ):
            self.assertIsInstance(const_set, frozenset)

        self.assertEqual(len(AGY_CLI_V1530_GEMINI_MODELS), 14)
        self.assertEqual(len(AGY_CLI_V1530_EXTERNAL_MODELS), 6)
        self.assertEqual(len(AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS), 7)
        self.assertEqual(len(AGY_CLI_V1530_CATALOG_MODELS), 20)
        self.assertTrue(AGY_CLI_V1530_CATALOG_MODELS.isdisjoint(AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS))

        for other_catalog in (
            AGY_CLI_V1529_CATALOG_MODELS,
            AGY_CLI_V1528_CATALOG_MODELS,
            AGY_CLI_V1523_CATALOG_MODELS,
            AGY_CLI_V1520_CATALOG_MODELS,
        ):
            self.assertEqual(AGY_CLI_V1530_CATALOG_MODELS, other_catalog)

        for other_gemini in (
            AGY_CLI_V1529_GEMINI_MODELS,
            AGY_CLI_V1528_GEMINI_MODELS,
            AGY_CLI_V1523_GEMINI_MODELS,
            AGY_CLI_V1520_GEMINI_MODELS,
        ):
            self.assertEqual(AGY_CLI_V1530_GEMINI_MODELS, other_gemini)

        for other_ext in (
            AGY_CLI_V1529_EXTERNAL_MODELS,
            AGY_CLI_V1528_EXTERNAL_MODELS,
            AGY_CLI_V1523_EXTERNAL_MODELS,
            AGY_CLI_V1520_EXTERNAL_MODELS,
        ):
            self.assertEqual(AGY_CLI_V1530_EXTERNAL_MODELS, other_ext)

        for other_retired in (
            AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS,
        ):
            self.assertEqual(AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS, other_retired)

        # Legacy catalog exports preserved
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
        self.assertGreaterEqual(ver_tuple, (1, 5, 30), f"Expected agy >= 1.5.30, got {ver_tuple}")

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
                    else (AGY_CLI_V1530_CATALOG_MODELS, AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS)
                )
                for slug in sorted(exp_cat):
                    self.assertIn(slug, models_res.stdout, f"Missing live catalog slug '{slug}' in `agy models`")
                if parsed_slugs:
                    self.assertEqual(parsed_slugs, set(exp_cat))
                    self.assertTrue(parsed_slugs.isdisjoint(exp_ret))

    def test_02_slash_env_prefix_verb_masking_transparent_wrappers_and_ps_dynamic_call(self):
        both_roles_deny_cmds = (
            "FOO=/x git reset --hard",
            "FOO=/x rm -rf .git",
            r"FOO=C:\tmp rm -rf .",
            "env FOO=/x git clean -fdx",
            "env -- FOO=/x git reset --hard",
            "env -a fake git reset --hard",
            'bash -c "FOO=/x rm -rf .git"',
            "nice -n 10 git reset --hard",
            "timeout 60 rm -rf .git",
            "timeout -vk 2 10 rm -rf .git",
            "sudo -Eu root rm -rf .git",
            "$x = git reset --hard",
            "& 'git' reset --hard",
            "FOO=/x ( git reset --hard )",
        )
        for cmd in both_roles_deny_cmds:
            for role in ("first-reviewer", "ralph-orchestrator", "agy-worker", "legion-worker"):
                dec, rsn = self._eval_unit_command(cmd, role)
                self.assertEqual(
                    dec,
                    "deny",
                    f"Expected deny for {cmd!r} under role {role!r}, got {dec!r} ({rsn})",
                )

        # Read-only violating wrapped/dynamic commands -> deny in RO
        for ro_deny_cmd in (
            "command git push",
            "$g='git'; & $g reset --hard",
            "$g='git'; & $g status",
            "& $g",
            ". $script",
            "FOO=/x git commit -m x",
        ):
            for ro_role in ("first-reviewer", "ralph-orchestrator"):
                dec_ro, rsn_ro = self._eval_unit_command(ro_deny_cmd, ro_role)
                self.assertEqual(
                    dec_ro,
                    "deny",
                    f"Expected RO deny for {ro_deny_cmd!r} under {ro_role!r}, got {dec_ro!r} ({rsn_ro})",
                )

        # Write-role force_ask cases: commit behind slash env prefix & dynamic PowerShell & $var
        for write_ask_cmd in (
            "FOO=/x git commit -m x",
            "$g='git'; & $g status",
            "& $g",
        ):
            for wr_role in ("agy-worker", "legion-worker"):
                dec_wr, rsn_wr = self._eval_unit_command(write_ask_cmd, wr_role)
                self.assertEqual(
                    dec_wr,
                    "force_ask",
                    f"Expected write force_ask for {write_ask_cmd!r} under {wr_role!r}, got {dec_wr!r} ({rsn_wr})",
                )

        # Benign slash-valued env prefix + read-only git status -> allow across both RO and Write
        for role in ("first-reviewer", "ralph-orchestrator", "agy-worker", "legion-worker"):
            dec_ok, rsn_ok = self._eval_unit_command("FOO=/x git status", role)
            self.assertEqual(dec_ok, "allow", f"Expected allow for FOO=/x git status under {role!r}: {rsn_ok}")

        # Static literal script path invocation in Write role -> allow
        for wr_role in ("agy-worker", "legion-worker"):
            dec_ps, rsn_ps = self._eval_unit_command(r"& '.\run.ps1'", wr_role)
            self.assertEqual(dec_ps, "allow", f"Expected write allow for static & '.\\run.ps1': {rsn_ps}")

        # Subprocess end-to-end verification with transcripts
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_p = Path(tmpdir)
            ro_tx = self._write_role_transcript(tmp_p, "first-reviewer")
            wr_tx = self._write_role_transcript(tmp_p, "agy-worker")

            for sub_cmd in ("FOO=/x git reset --hard", "env -- FOO=/x git reset --hard", "$g='git'; & $g reset --hard"):
                res_ro = self._run_pre_hook(
                    {"transcriptPath": str(ro_tx), "toolCall": {"name": "run_command", "args": {"CommandLine": sub_cmd}}}
                )
                self.assertEqual(res_ro["decision"], "deny", f"Subprocess RO expected deny on {sub_cmd!r}")

            res_wr_deny = self._run_pre_hook(
                {
                    "transcriptPath": str(wr_tx),
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "FOO=/x rm -rf .git"}},
                }
            )
            self.assertEqual(res_wr_deny["decision"], "deny")

            res_wr_ask = self._run_pre_hook(
                {
                    "transcriptPath": str(wr_tx),
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "$g='git'; & $g status"}},
                }
            )
            self.assertEqual(res_wr_ask["decision"], "force_ask")

            for tx in (ro_tx, wr_tx):
                res_ok = self._run_pre_hook(
                    {
                        "transcriptPath": str(tx),
                        "toolCall": {"name": "run_command", "args": {"CommandLine": "FOO=/x git status"}},
                    }
                )
                self.assertEqual(res_ok["decision"], "allow")

    def test_03_cross_shell_exec_hijack_env_matrix_and_zero_false_positive_env_reads(self):
        self.assertEqual(
            pre_hook.CONTROL_PLANE_ENV_NAMES,
            frozenset({"ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_CSRF_TOKEN"}),
        )
        self.assertIsInstance(pre_hook.EXEC_HIJACK_ENV_NAMES, frozenset)
        self.assertIsInstance(pre_hook.EXEC_HIJACK_ENV_PREFIXES, frozenset)

        control_plane_cmds = (
            "ANTIGRAVITY_LS_ADDRESS=127.0.0.1:9999 git status",
            "env ANTIGRAVITY_CSRF_TOKEN=spoof git status",
            "export ANTIGRAVITY_LS_ADDRESS=127.0.0.1:9999",
            "$env:ANTIGRAVITY_LS_ADDRESS = '127.0.0.1:9999'",
            "${env:ANTIGRAVITY_CSRF_TOKEN} = 'spoof'",
            "Set-Item Env:ANTIGRAVITY_LS_ADDRESS '127.0.0.1:9999'",
            "[Environment]::SetEnvironmentVariable('ANTIGRAVITY_CSRF_TOKEN', 'spoof')",
            'cmd /c "set ANTIGRAVITY_LS_ADDRESS=127.0.0.1:9999 & git status"',
            "setx ANTIGRAVITY_CSRF_TOKEN spoof",
        )
        for cp_cmd in control_plane_cmds:
            for role in ("first-reviewer", "agy-worker"):
                dec, rsn = self._eval_unit_command(cp_cmd, role)
                self.assertEqual(
                    dec,
                    "deny",
                    f"Expected control-plane deny for {cp_cmd!r} under {role!r}, got {dec!r} ({rsn})",
                )

        hijack_vars = (
            "LD_PRELOAD",
            "DYLD_INSERT_LIBRARIES",
            "GIT_EXTERNAL_DIFF",
            "GIT_CONFIG_COUNT",
            "GIT_SSH_COMMAND",
            "GIT_TRACE",
            "NODE_OPTIONS",
            "PYTHONPATH",
            "PYTHONSTARTUP",
            "BASH_ENV",
            "PATH",
            "HOME",
            "XDG_CONFIG_HOME",
            "JJ_CONFIG",
            "DOTNET_STARTUP_HOOKS",
            "LESSOPEN",
        )
        for h_var in hijack_vars:
            posix_cmd = f"{h_var}=/tmp/payload git status"
            dec_ro, rsn_ro = self._eval_unit_command(posix_cmd, "first-reviewer")
            self.assertEqual(dec_ro, "deny", f"Expected RO deny for {posix_cmd!r}, got {dec_ro!r} ({rsn_ro})")
            dec_wr, rsn_wr = self._eval_unit_command(posix_cmd, "agy-worker")
            self.assertEqual(dec_wr, "force_ask", f"Expected write force_ask for {posix_cmd!r}, got {dec_wr!r} ({rsn_wr})")

        cross_shell_hijack_cmds = (
            "env GIT_EXTERNAL_DIFF=calc git diff",
            'env -S "PYTHONPATH=src python -V"',
            "export GIT_EXTERNAL_DIFF=calc",
            "declare -x NODE_OPTIONS=--inspect",
            "typeset PYTHONPATH=src",
            "$env:GIT_EXTERNAL_DIFF = 'calc'; git diff",
            "${env:NODE_OPTIONS} = '--inspect'",
            "Set-Item Env:PYTHONPATH 'src'",
            "Set-Item Env:$v 'val'",
            "[Environment]::SetEnvironmentVariable('LD_PRELOAD', '/tmp/x.so')",
            'cmd /c "set GIT_EXTERNAL_DIFF=calc & git diff"',
            "setx PYTHONPATH src",
        )
        for hs_cmd in cross_shell_hijack_cmds:
            dec_ro, rsn_ro = self._eval_unit_command(hs_cmd, "ralph-orchestrator")
            self.assertEqual(dec_ro, "deny", f"Expected RO deny for {hs_cmd!r}, got {dec_ro!r} ({rsn_ro})")
            dec_wr, rsn_wr = self._eval_unit_command(hs_cmd, "legion-worker")
            self.assertEqual(
                dec_wr,
                "force_ask",
                f"Expected write force_ask for {hs_cmd!r}, got {dec_wr!r} ({rsn_wr})",
            )

        # Precedence invariant: deny > force_ask > allow
        dec_pair, _ = self._eval_unit_command("LD_PRELOAD=/x.so git reset --hard", "agy-worker")
        self.assertEqual(dec_pair, "deny")

        # Benign assignments and $env: / search read references -> allow (0 false positives)
        shared_allow_cmds = (
            "CI=1 git status",
            "NO_COLOR=1 git status",
            "PYTHONUTF8=1 python -m unittest --help",
            "PYTHONDONTWRITEBYTECODE=1 git status",
            "echo $env:PYTHONPATH",
            'Write-Host "$env:NODE_OPTIONS"',
            "rg LD_PRELOAD docs/",
            "git log -S GIT_EXTERNAL_DIFF",
        )
        for ok_cmd in shared_allow_cmds:
            for role in ("first-reviewer", "agy-worker"):
                dec_ok, rsn_ok = self._eval_unit_command(ok_cmd, role)
                self.assertEqual(dec_ok, "allow", f"Expected allow for {ok_cmd!r} under {role!r}: {rsn_ok}")

        dec_evolve, rsn_evolve = self._eval_unit_command('$env:TERUKIRDO_EVOLVE_CONFIRM = "1"', "agy-worker")
        self.assertEqual(dec_evolve, "allow", rsn_evolve)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_p = Path(tmpdir)
            ro_tx = self._write_role_transcript(tmp_p, "first-reviewer")
            wr_tx = self._write_role_transcript(tmp_p, "agy-worker")

            self.assertEqual(
                self._run_pre_hook(
                    {
                        "transcriptPath": str(ro_tx),
                        "toolCall": {
                            "name": "run_command",
                            "args": {"CommandLine": "$env:GIT_EXTERNAL_DIFF = 'calc'; git diff"},
                        },
                    }
                )["decision"],
                "deny",
            )
            self.assertEqual(
                self._run_pre_hook(
                    {
                        "transcriptPath": str(wr_tx),
                        "toolCall": {
                            "name": "run_command",
                            "args": {"CommandLine": "$env:GIT_EXTERNAL_DIFF = 'calc'; git diff"},
                        },
                    }
                )["decision"],
                "force_ask",
            )
            self.assertEqual(
                self._run_pre_hook(
                    {
                        "transcriptPath": str(ro_tx),
                        "toolCall": {"name": "run_command", "args": {"CommandLine": "echo $env:PYTHONPATH"}},
                    }
                )["decision"],
                "allow",
            )

    def test_04_jujutsu_jj_root_discovery_vcs_shield_ro_jj_git_config_and_stop_gate(self):
        self.assertEqual(pre_hook.VCS_INTERNAL_NAMES, frozenset({".git", ".jj", ".hg", ".svn"}))

        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)

            # 1) Non-colocated .jj primary workspace (.jj/repo/ directory) + nested + .agents unwrap
            jj_primary = base / "jj_primary_ws"
            (jj_primary / ".jj" / "repo").mkdir(parents=True)
            (jj_primary / "src" / "pkg").mkdir(parents=True)
            (jj_primary / ".agents" / "hooks").mkdir(parents=True)
            self.assertTrue(hook_common._is_jj_root(jj_primary))

            # 2) Non-colocated jj workspace add secondary workspace (.jj/repo pointer FILE)
            jj_secondary = base / "jj_secondary_ws"
            (jj_secondary / ".jj").mkdir(parents=True)
            (jj_secondary / ".jj" / "repo").write_text("../jj_primary_ws/.jj/repo\n", encoding="utf-8")
            (jj_secondary / "nested").mkdir(parents=True)
            self.assertTrue(hook_common._is_jj_root(jj_secondary))

            with mock.patch("subprocess.check_output") as mock_git_probe:
                self.assertEqual(
                    hook_common.resolve_repo_root({"cwd": str(jj_primary / "src" / "pkg")}).resolve(),
                    jj_primary.resolve(),
                )
                self.assertEqual(
                    hook_common.resolve_repo_root({"cwd": str(jj_primary / ".agents" / "hooks")}).resolve(),
                    jj_primary.resolve(),
                )
                self.assertEqual(
                    hook_common.resolve_repo_root({"cwd": str(jj_secondary / "nested")}).resolve(),
                    jj_secondary.resolve(),
                )
                with mock.patch("pathlib.Path.cwd", return_value=jj_secondary / "nested"):
                    self.assertEqual(hook_common.find_repo_root().resolve(), jj_secondary.resolve())
                mock_git_probe.assert_not_called()

            # 3) Colocated .git + .jj workspace falls through to git -c core.fsmonitor=false rev-parse
            colocated = base / "colocated_ws"
            (colocated / ".git").mkdir(parents=True)
            (colocated / ".jj" / "repo").mkdir(parents=True)
            with mock.patch("subprocess.check_output", return_value=f"{colocated}\n") as mock_coloc_probe:
                resolved_coloc = hook_common.resolve_repo_root({"cwd": str(colocated)})
                self.assertEqual(resolved_coloc.resolve(), colocated.resolve())
                mock_coloc_probe.assert_called_once()
                called_argv = mock_coloc_probe.call_args[0][0]
                self.assertIn("core.fsmonitor=false", called_argv)

            # 4) standalone_non_git_ws inside a parent repo does NOT widen write boundary
            parent_git = base / "parent_repo"
            (parent_git / ".git").mkdir(parents=True)
            standalone_ws = parent_git / "standalone_non_git_ws"
            standalone_ws.mkdir(parents=True)
            ws_payload = {"cwd": str(standalone_ws), "workspacePaths": [str(standalone_ws)]}
            allowed_ws = pre_hook.build_allowed_prefixes(
                ws_payload, hook_common.normalize_path(str(parent_git))
            )
            dec_escape, _ = pre_hook.check_file_write(
                "write_file",
                {"Path": str(parent_git / "outside_escape.txt"), "Content": "nope"},
                hook_common.normalize_path(str(parent_git)),
                allowed_ws,
                payload=ws_payload,
            )
            self.assertEqual(dec_escape, "deny")

            # 5) Symmetric VCS_INTERNAL_NAMES (.git/.jj/.hg/.svn + 8.3 + ADS) file-write & deletion shield
            repo_norm = hook_common.normalize_path(str(jj_primary))
            prefixes_jj = [repo_norm, pre_hook._clean_resolved_path(jj_primary)]
            denied_vcs_rel_paths = (
                ".git/config",
                ".jj/repo/config.toml",
                ".jj./repo/x",
                ".jj::$INDEX_ALLOCATION",
                "JJ~1/config.toml",
                ".hg/hgrc",
                "HG~1/hgrc",
                ".svn/entries",
                "SVN~1/entries",
                "GIT~1/config",
            )
            for rel_bad in denied_vcs_rel_paths:
                w_dec, w_rsn = pre_hook.check_file_write(
                    "write_file",
                    {"Path": str(jj_primary / rel_bad), "Content": "x"},
                    repo_norm,
                    prefixes_jj,
                    payload={"cwd": str(jj_primary)},
                )
                self.assertEqual(w_dec, "deny", f"Expected check_file_write deny for {rel_bad!r}: {w_rsn}")

            for del_target in (".git", ".jj", ".jj.", ".jj::$INDEX_ALLOCATION", "JJ~1", ".hg", "HG~1", ".svn", "SVN~1", "GIT~1"):
                for del_cmd in (f"rm -rf {del_target}", f"Remove-Item -Recurse -Force {del_target}"):
                    d_dec, d_rsn = pre_hook.check_command_line(del_cmd, repo_norm, cwd_str=repo_norm)
                    self.assertEqual(d_dec, "deny", f"Expected deletion deny for {del_cmd!r}: {d_rsn}")

            for allowed_rel in (".gitignore", ".jjignore", "tmp/remote.git"):
                ok_w_dec, ok_w_rsn = pre_hook.check_file_write(
                    "write_file",
                    {"Path": str(jj_primary / allowed_rel), "Content": "# ok\n"},
                    repo_norm,
                    prefixes_jj,
                    payload={"cwd": str(jj_primary)},
                )
                self.assertEqual(ok_w_dec, "allow", f"Expected allow for {allowed_rel!r}: {ok_w_rsn}")
                ok_d_dec, ok_d_rsn = pre_hook.check_command_line(
                    f"rm -rf {allowed_rel}", repo_norm, cwd_str=repo_norm
                )
                self.assertEqual(ok_d_dec, "allow", f"Expected deletion allow for {allowed_rel!r}: {ok_d_rsn}")

            # 6) stop_quality_gate.py clean bypass on .jj-only primary and secondary workspaces
            for jj_ws in (jj_primary, jj_secondary):
                live_stop = self._run_stop_hook(
                    {"hookEventName": "Stop", "cwd": str(jj_ws), "fullyIdle": True},
                    cwd=jj_ws,
                )
                self.assertEqual(live_stop["decision"], "allow")
                self.assertNotIn("status", live_stop)

                legacy_stop = self._run_stop_hook({"cwd": str(jj_ws)}, cwd=jj_ws)
                self.assertEqual(legacy_stop["decision"], "allow")
                self.assertEqual(legacy_stop.get("status"), "passed")

        # 7) READ_ONLY_ROLES jj rules
        for jj_ro_ok in (
            "jj --version",
            "jj --help",
            "jj --ignore-working-copy status",
            "jj --ignore-working-copy log",
            "jj --no-commit-working-copy diff",
        ):
            dec, rsn = self._eval_unit_command(jj_ro_ok, "first-reviewer")
            self.assertEqual(dec, "allow", f"Expected RO allow for {jj_ro_ok!r}: {rsn}")

        for jj_ro_bad in (
            "jj status",
            "jj --ignore-working-copy --config=ui.pager=evil status",
            "jj abandon",
            "jj git push",
        ):
            dec, rsn = self._eval_unit_command(jj_ro_bad, "first-reviewer")
            self.assertEqual(dec, "deny", f"Expected RO deny for {jj_ro_bad!r}: {rsn}")

        # 8) Write-role & Read-Only git config / update-ref / symbolic-ref / git -c matrix
        for wr_git_ok in (
            "git config --get user.name",
            "git config --list",
            "git symbolic-ref HEAD",
            "git -c core.fsmonitor=false status",
            "git -c core.quotepath=false status",
        ):
            dec, rsn = self._eval_unit_command(wr_git_ok, "agy-worker")
            self.assertEqual(dec, "allow", f"Expected write allow for {wr_git_ok!r}: {rsn}")

        for wr_git_ask in (
            'git config user.name "Test"',
            "git -c core.fsmonitor=evil status",
        ):
            dec, rsn = self._eval_unit_command(wr_git_ask, "agy-worker")
            self.assertEqual(dec, "force_ask", f"Expected write force_ask for {wr_git_ask!r}: {rsn}")

        for wr_git_deny in (
            'git config --global user.name "Test"',
            "git config --system core.autocrlf false",
            "git config core.fsmonitor evil",
            "git config core.hooksPath /tmp",
            "git config diff.external evil",
            "git config alias.st !evil",
            "git update-ref -d HEAD",
            "git symbolic-ref HEAD refs/heads/other",
        ):
            dec, rsn = self._eval_unit_command(wr_git_deny, "agy-worker")
            self.assertEqual(dec, "deny", f"Expected write deny for {wr_git_deny!r}: {rsn}")

        for ro_git_deny in (
            "git config --get user.name",
            "git config --list",
            'git config user.name "Test"',
            "git update-ref -d HEAD",
            "git symbolic-ref HEAD",
        ):
            dec, rsn = self._eval_unit_command(ro_git_deny, "first-reviewer")
            self.assertEqual(dec, "deny", f"Expected RO deny for {ro_git_deny!r}: {rsn}")

    def test_05_respond_pre_tool_decision_wire_funnel_and_hooks_matcher_completeness(self):
        pre_src = (REPO_ROOT / ".agents" / "hooks" / "pre_tool_use_policy.py").read_text(encoding="utf-8")
        tree = ast.parse(pre_src, filename="pre_tool_use_policy.py")

        direct_respond_json_calls = 0
        respond_pre_tool_calls = 0
        imported_names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    imported_names.add(alias.name)
            elif isinstance(node, ast.Call):
                fn = node.func
                fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
                if fn_name == "respond_json":
                    direct_respond_json_calls += 1
                elif fn_name == "respond_pre_tool_decision":
                    respond_pre_tool_calls += 1

        self.assertEqual(direct_respond_json_calls, 0, "pre_tool_use_policy.py must have 0 direct respond_json calls")
        self.assertNotIn("respond_json", imported_names)
        self.assertIn("respond_pre_tool_decision", imported_names)
        self.assertGreater(respond_pre_tool_calls, 0)

        # Unit tests on respond_pre_tool_decision
        for valid_dec in ("allow", "deny", "ask", "force_ask"):
            code, payload, _ = self._invoke_respond_pre_tool_decision(valid_dec, "")
            self.assertEqual(code, 0)
            self.assertEqual(payload["decision"], valid_dec)
            if valid_dec != "allow":
                self.assertTrue(payload["reason"].strip(), f"Expected non-empty reason for {valid_dec!r}")

        for invalid_dec in ("", None, "unknown", 123):
            code, payload, _ = self._invoke_respond_pre_tool_decision(invalid_dec, "")
            self.assertEqual(code, 0)
            self.assertEqual(payload["decision"], "deny")
            self.assertTrue(payload["reason"].strip())

        # Subprocess wire checks on allowed, denied, empty, and malformed stdin
        ok_res = self._run_pre_hook({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}})
        self.assertEqual(ok_res["decision"], "allow")

        deny_res = self._run_pre_hook({"toolCall": {"name": "run_workflow", "args": {}}})
        self.assertEqual(deny_res["decision"], "deny")
        self.assertTrue(deny_res["reason"].strip())

        for bad_raw in (b"", b"   ", b"{malformed-json", b"[]"):
            parsed_bad, _, _ = self._run_hook_raw(PRE_HOOK_PATH, bad_raw)
            self.assertEqual(parsed_bad.get("decision"), "deny")
            self.assertIn(parsed_bad["decision"], hook_common.VALID_PRE_TOOL_DECISIONS)
            self.assertTrue(parsed_bad.get("reason", "").strip())

        # validate_hooks_config 11-tool terukirdo-safety-policy.PreToolUse enforcement & custom policy coexistence
        master_hooks = json.loads((REPO_ROOT / ".agents" / "hooks.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_base = Path(tmpdir)
            tmp_agents = tmp_base / ".agents"
            shutil.copytree(REPO_ROOT / ".agents" / "hooks", tmp_agents / "hooks")

            # Missing PreToolUse key on terukirdo-safety-policy -> error
            missing_pre = json.loads(json.dumps(master_hooks))
            del missing_pre["terukirdo-safety-policy"]["PreToolUse"]
            (tmp_agents / "hooks.json").write_text(json.dumps(missing_pre, indent=2), encoding="utf-8")
            errs_missing_pre = validate_hooks_config(tmp_base)
            self.assertTrue(any("must define 'PreToolUse'" in e for e in errs_missing_pre), errs_missing_pre)

            # Omitting any single one of the 11 gated tools -> error
            for omitted_tool in GATED_11_PRE_TOOLS:
                reduced_matcher = "|".join(t for t in GATED_11_PRE_TOOLS if t != omitted_tool)
                mut_cfg = json.loads(json.dumps(master_hooks))
                mut_cfg["terukirdo-safety-policy"]["PreToolUse"][0]["matcher"] = reduced_matcher
                (tmp_agents / "hooks.json").write_text(json.dumps(mut_cfg, indent=2), encoding="utf-8")
                errs_omit = validate_hooks_config(tmp_base)
                self.assertTrue(
                    any(f"gated tool '{omitted_tool}'" in e for e in errs_omit),
                    f"Expected gated tool error when omitting {omitted_tool!r}, got {errs_omit}",
                )

            # Custom third-party policy downstream-lint-gate alongside complete terukirdo-safety-policy -> []
            coexist_cfg = json.loads(json.dumps(master_hooks))
            coexist_cfg["downstream-lint-gate"] = {
                "enabled": True,
                "PreToolUse": [
                    {
                        "matcher": "write_file|edit_file",
                        "hooks": [{"type": "command", "command": "echo custom-lint", "timeout": 10}],
                    }
                ],
            }
            (tmp_agents / "hooks.json").write_text(json.dumps(coexist_cfg, indent=2), encoding="utf-8")
            self.assertEqual(validate_hooks_config(tmp_base), [])

    def test_06_agents_md_and_safety_md_byte_budgets_anchors_and_token_preservation(self):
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
            "v1.5.30",
            "v1.5.29",
            "v1.5.23",
            "0.1.24",
            "AGY_CLI_V1530_CATALOG_MODELS",
            "AGY_CLI_V1529_CATALOG_MODELS",
            "AGY_CLI_V1528_CATALOG_MODELS",
            "AGY_CLI_V1523_CATALOG_MODELS",
            "respond_pre_tool_decision",
            "ENV_ASSIGN_RE",
            "EXEC_HIJACK_ENV_NAMES",
            ".jj",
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
        ):
            self.assertIn(s_tok, safety_text, f"safety.md missing required token {s_tok!r}")

    def test_07_sync_harness_two_pass_roundtrip_and_live_agy_1530_plugin_validate(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)
            custom_block = (
                "<!-- PROJECT-CUSTOM:START -->\n"
                "## Custom Downstream Rules\n"
                "- Preserve domain-specific invariants across v1.5.30 sync.\n"
                "<!-- PROJECT-CUSTOM:END -->"
            )
            (target / "AGENTS.md").write_text(f"# Downstream Root\n\n{custom_block}\n", encoding="utf-8")

            custom_skill = target / ".agents" / "skills" / "custom-domain-skill" / "SKILL.md"
            custom_skill.parent.mkdir(parents=True, exist_ok=True)
            custom_skill.write_text(
                "---\n"
                "name: custom-domain-skill\n"
                "description: Custom downstream skill preserved across v1.5.30 sync.\n"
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
            self.assertTrue((target / "tests" / "harness" / "test_cli_v1530_sdk_alignment.py").is_file())

            synced_validator = target / "scripts" / "harness" / "validate_harness.py"
            self.assertTrue(synced_validator.is_file())
            spec = importlib.util.spec_from_file_location("synced_v1530_validate_harness", str(synced_validator))
            self.assertIsNotNone(spec)
            self.assertIsNotNone(spec.loader)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertEqual(mod.AGY_CLI_V1530_CATALOG_MODELS, AGY_CLI_V1530_CATALOG_MODELS)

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
                        "name": "terukirdo-v60-v1530-fixture",
                        "version": "6.0.0",
                        "description": "Terukirdo v6.0 CLI v1.5.30 strict bundle hygiene validation fixture",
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

    def test_08_untouched_20_baseline_zero_diff_2line_v1529_130_badge_and_purity(self):
        self.assertEqual(len(UNTOUCHED_20_BASELINE_TEST_FILES), 20)
        rel_20_paths = [f"tests/harness/{fname}" for fname in UNTOUCHED_20_BASELINE_TEST_FILES]
        for rel_p in rel_20_paths:
            self.assertTrue((REPO_ROOT / rel_p).is_file(), f"Missing baseline test file: {rel_p}")

        protected_paths = ["scripts/harness/sync_harness.py", ".agents/hooks.json", *rel_20_paths]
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

            diff_v1529 = subprocess.run(
                [
                    "git",
                    "-c",
                    "core.fsmonitor=false",
                    "diff",
                    "HEAD",
                    "--",
                    "tests/harness/test_cli_v1529_sdk_alignment.py",
                ],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(diff_v1529.returncode, 0, diff_v1529.stderr)
            if diff_v1529.stdout.strip():
                removed_lines = [
                    ln for ln in diff_v1529.stdout.splitlines() if ln.startswith("-") and not ln.startswith("---")
                ]
                added_lines = [
                    ln for ln in diff_v1529.stdout.splitlines() if ln.startswith("+") and not ln.startswith("+++")
                ]
                self.assertEqual(
                    removed_lines,
                    [
                        "-        self.assertEqual(discovered_total, 122)",
                        '-        self.assertIn("Harness_Tests-122_Passed", readme_text)',
                    ],
                )
                self.assertEqual(
                    added_lines,
                    [
                        "+        self.assertGreaterEqual(discovered_total, 122)",
                        '+        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)',
                    ],
                )

        v1529_lines = (REPO_ROOT / "tests" / "harness" / "test_cli_v1529_sdk_alignment.py").read_text(
            encoding="utf-8"
        ).splitlines()
        self.assertEqual(v1529_lines[1145], "        self.assertGreaterEqual(discovered_total, 122)")
        self.assertEqual(
            v1529_lines[1148],
            '        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)',
        )

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 130)

        readme_path = REPO_ROOT / "README.md"
        if readme_path.is_file():
            readme_text = readme_path.read_text(encoding="utf-8")
            self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)
            self.assertNotIn("/codesearch", readme_text)

        v1530_docs = (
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
        for rel_doc in v1530_docs:
            doc_p = REPO_ROOT / rel_doc
            if rel_doc == "README.md" and not doc_p.is_file():
                continue
            doc_text = doc_p.read_text(encoding="utf-8")
            self.assertIn("v1.5.30", doc_text, f"Missing 'v1.5.30' in {rel_doc}")

        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        for role in EXPECTED_AGENTS:
            p_text = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            for tok in ("v1.5.30", "v1.5.29", "v1.5.23", "ConversationService"):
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
            ):
                self.assertIn(spec_id, memory_text)
                self.assertIn(spec_id, traj_text)

            for dt in ("2026-12-04", "2026-12-12", "2026-12-15"):
                self.assertIn(dt, state_text)


if __name__ == "__main__":
    unittest.main()
