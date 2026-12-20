#!/usr/bin/env python3
"""Canonical Regression & Security Suite for SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT."""

import ast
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
    AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS, AGY_CLI_V161_CATALOG_MODELS, AGY_CLI_V161_RETIRED_STANDALONE_SLUGS,
    BUILTIN_SUBAGENT_TYPES,
    EXPECTED_AGENTS,
    FORBIDDEN_AGENT_TOOLS,
    FORBIDDEN_SKILL_PATTERNS,
    GEMINI_CLI_CATALOG_MODELS,
    GEMINI_CLI_V1512_CATALOG_MODELS,
    MAX_RULE_FILE_BYTES,
    VALID_MODELS,
    _validate_hook_handler,
    parse_frontmatter,
    validate_harness,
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

FILE_THREE_SLASH = "file://" + "/"
LOCAL_FILE_URI_RE = re.compile(FILE_THREE_SLASH + r"[^\s`\"')>]+")


class TestCliV1529SdkAlignment(unittest.TestCase):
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

    def test_01_v1529_v1528_catalog_constants_and_hook_handler_bundle_hygiene(self):
        for const_set in (
            AGY_CLI_V1529_GEMINI_MODELS,
            AGY_CLI_V1529_EXTERNAL_MODELS,
            AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1529_CATALOG_MODELS,
            AGY_CLI_V1528_GEMINI_MODELS,
            AGY_CLI_V1528_EXTERNAL_MODELS,
            AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS,
            AGY_CLI_V1528_CATALOG_MODELS,
        ):
            self.assertIsInstance(const_set, frozenset)

        self.assertEqual(len(AGY_CLI_V1529_GEMINI_MODELS), 14)
        self.assertEqual(len(AGY_CLI_V1529_EXTERNAL_MODELS), 6)
        self.assertEqual(len(AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS), 7)
        self.assertEqual(len(AGY_CLI_V1529_CATALOG_MODELS), 20)
        self.assertTrue(AGY_CLI_V1529_CATALOG_MODELS.isdisjoint(AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS))
        self.assertTrue(AGY_CLI_V1528_CATALOG_MODELS.isdisjoint(AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS))

        self.assertEqual(AGY_CLI_V1529_CATALOG_MODELS, AGY_CLI_V1528_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V1529_CATALOG_MODELS, AGY_CLI_V1523_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V1529_CATALOG_MODELS, AGY_CLI_V1520_CATALOG_MODELS)
        self.assertEqual(AGY_CLI_V1529_GEMINI_MODELS, AGY_CLI_V1528_GEMINI_MODELS)
        self.assertEqual(AGY_CLI_V1529_GEMINI_MODELS, AGY_CLI_V1523_GEMINI_MODELS)
        self.assertEqual(AGY_CLI_V1529_GEMINI_MODELS, AGY_CLI_V1520_GEMINI_MODELS)
        self.assertEqual(AGY_CLI_V1529_EXTERNAL_MODELS, AGY_CLI_V1528_EXTERNAL_MODELS)
        self.assertEqual(AGY_CLI_V1529_EXTERNAL_MODELS, AGY_CLI_V1523_EXTERNAL_MODELS)
        self.assertEqual(AGY_CLI_V1529_EXTERNAL_MODELS, AGY_CLI_V1520_EXTERNAL_MODELS)
        self.assertEqual(AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS, AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS)
        self.assertEqual(AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS, AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS)
        self.assertEqual(AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS, AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS)

        # Legacy catalog exports preserved
        self.assertEqual(len(GEMINI_CLI_CATALOG_MODELS), 14)
        self.assertEqual(len(GEMINI_CLI_V1512_CATALOG_MODELS), 20)
        self.assertEqual(len(AGY_CLI_EXTERNAL_MODELS), 7)
        self.assertEqual(len(AGY_CLI_V1516_CATALOG_MODELS), 27)
        self.assertEqual(VALID_MODELS, {"inherit", "pro", "flash", "flash_lite"})
        self.assertEqual(BUILTIN_SUBAGENT_TYPES, {"self", "research", "browser", "image-generator"})
        self.assertEqual(FORBIDDEN_AGENT_TOOLS, {"run_workflow", "swarm"})
        self.assertEqual(validate_harness(strict=True, base_dir=REPO_ROOT), [])

        agents_root = REPO_ROOT / ".agents"

        # 1) Valid Windows backslashes parse cleanly via shlex.split(..., posix=False)
        for valid_cmd in (
            r'python "hooks\pre_tool_use_policy.py"',
            r"python hooks\pre_tool_use_policy.py",
            "python -X utf8 hooks/stop_quality_gate.py",
        ):
            errs_ok: list[str] = []
            _validate_hook_handler({"type": "command", "command": valid_cmd}, "test.ctx", agents_root, errs_ok)
            self.assertEqual(errs_ok, [], f"Expected 0 errors for {valid_cmd!r}, got {errs_ok}")

        # 2) Absolute, Windows drive, UNC, file://, and '..' escapes rejected
        escape_cmds = (
            "python /abs/hook.py",
            r"python C:\abs\hook.py",
            r"python \\server\share\hook.py",
            f"python {FILE_THREE_SLASH}C:/abs/hook.py",
            "python ../outside.py",
            r"python hooks\..\..\outside.py",
        )
        for bad_cmd in escape_cmds:
            errs_esc: list[str] = []
            _validate_hook_handler({"type": "command", "command": bad_cmd}, "test.escape", agents_root, errs_esc)
            self.assertTrue(len(errs_esc) >= 1, f"Expected escape error for {bad_cmd!r}")

        # Symlink escape outside .agents/ rejected
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_base = Path(tmpdir)
            tmp_agents = tmp_base / ".agents"
            (tmp_agents / "hooks").mkdir(parents=True, exist_ok=True)
            outside_script = tmp_base / "outside_hook.py"
            outside_script.write_text("print('{}')\n", encoding="utf-8")
            link_script = tmp_agents / "hooks" / "sym_escape.py"
            symlink_created = False
            try:
                os.symlink(outside_script, link_script)
                symlink_created = True
            except (OSError, NotImplementedError):
                symlink_created = False

            if symlink_created:
                errs_sym: list[str] = []
                _validate_hook_handler(
                    {"type": "command", "command": "python hooks/sym_escape.py"},
                    "test.symlink",
                    tmp_agents,
                    errs_sym,
                )
                self.assertTrue(any("outside .agents/" in e for e in errs_sym), errs_sym)
            else:
                orig_resolve = Path.resolve

                def fake_resolve(self_p: Path, *a, **kw):
                    if self_p.name == "sym_escape.py":
                        return orig_resolve(outside_script, *a, **kw)
                    return orig_resolve(self_p, *a, **kw)

                with mock.patch.object(Path, "resolve", autospec=True, side_effect=fake_resolve):
                    errs_sym_mock: list[str] = []
                    _validate_hook_handler(
                        {"type": "command", "command": "python hooks/sym_escape.py"},
                        "test.symlink",
                        tmp_agents,
                        errs_sym_mock,
                    )
                    self.assertTrue(any("outside .agents/" in e for e in errs_sym_mock), errs_sym_mock)

        # 3) Dot-prefixed & __pycache__ segments emit hygiene errors WITHOUT early return before existence check
        errs_dot_existing: list[str] = []
        _validate_hook_handler(
            {"type": "command", "command": "python ./hooks/pre_tool_use_policy.py"},
            "test.dot_existing",
            agents_root,
            errs_dot_existing,
        )
        self.assertTrue(
            any("dot-prefixed or '__pycache__'" in e for e in errs_dot_existing),
            errs_dot_existing,
        )

        for missing_hygiene_cmd in (
            "python hooks/.hidden/x.py",
            "python .agents/hooks/missing.py",
            "python hooks/__pycache__/x.pyc",
        ):
            errs_mh: list[str] = []
            _validate_hook_handler(
                {"type": "command", "command": missing_hygiene_cmd},
                "test.hygiene_missing",
                agents_root,
                errs_mh,
            )
            joined_mh = "\n".join(errs_mh)
            self.assertIn("dot-prefixed or '__pycache__'", joined_mh)
            self.assertIn("does not exist relative to .agents/", joined_mh)

    def test_02_common_utf8_ascii_wire_safety_bytecode_shield_and_fail_closed_pre_hook(self):
        self.assertTrue(sys.dont_write_bytecode)
        self.assertFalse((REPO_ROOT / ".agents" / "hooks" / "__pycache__").exists())

        malformed_inputs: tuple[bytes, ...] = (
            b"",
            b"   \r\n\t  ",
            b'{"toolCall": {',
            b"\xff\xfe\xfd\x00",
            b"[]",
            b"null",
            b"123",
            b'"plain-string"',
            json.dumps({"toolCall": "not-an-object"}).encode("utf-8"),
            json.dumps({"toolCall": []}).encode("utf-8"),
            json.dumps({}).encode("utf-8"),
            json.dumps({"toolCall": {}}).encode("utf-8"),
            json.dumps({"toolCall": {"name": ""}}).encode("utf-8"),
            json.dumps({"toolCall": {"name": "   "}}).encode("utf-8"),
            json.dumps({"toolCall": {"name": 42}}).encode("utf-8"),
            json.dumps({"toolCall": {"name": "run_command", "args": ["bad"]}}).encode("utf-8"),
            json.dumps({"toolCall": {"name": "run_command", "args": "bad"}}).encode("utf-8"),
            json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": 999}}}).encode("utf-8"),
        )
        for raw_in in malformed_inputs:
            out_dec, _, _ = self._run_hook_raw(
                PRE_HOOK_PATH,
                raw_in,
                extra_env={"PYTHONIOENCODING": "cp949"},
            )
            self.assertEqual(out_dec.get("decision"), "deny", f"Expected fail-closed deny for {raw_in!r}")
            self.assertTrue(bool(out_dec.get("reason")), f"Expected non-empty reason for {raw_in!r}")

        # UTF-8 BOM + Korean "얼티밋 메이크" under PYTHONIOENCODING=cp949
        with tempfile.TemporaryDirectory() as tmpdir:
            tx_path = Path(tmpdir) / "um_korean.jsonl"
            tx_path.write_text(
                json.dumps({"type": "USER_INPUT", "content": "얼티밋 메이크로 결제 아키텍처 기획해줘"}, ensure_ascii=False)
                + "\n"
                + json.dumps(
                    {
                        "type": "PLANNER_RESPONSE",
                        "tool_calls": [
                            {"name": "read_file", "args": {"Path": ".agents/skills/ultimate-make/SKILL.md"}}
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            bom_payload = b"\xef\xbb\xbf" + json.dumps(
                {
                    "lastUserInput": "얼티밋 메이크 계속 진행해줘",
                    "transcriptPath": str(tx_path),
                    "toolCall": {"name": "swarm", "args": {"action": "status"}},
                },
                ensure_ascii=False,
            ).encode("utf-8")
            out_um, _, _ = self._run_hook_raw(
                PRE_HOOK_PATH,
                bom_payload,
                extra_env={"PYTHONIOENCODING": "cp949"},
            )
            self.assertEqual(out_um["decision"], "allow")

        # Simulated internal exception inside pre_tool_use_policy -> exit 0 + 7-bit ASCII JSON deny
        crash_probe = (
            "import sys; "
            f"sys.path.insert(0, {str(HOOKS_DIR)!r}); "
            "import pre_tool_use_policy as p; "
            "p.resolve_repo_root = lambda payload: (_ for _ in ()).throw(RuntimeError('simulated_boom_한글')); "
            "p.main()"
        )
        res_crash = subprocess.run(
            [sys.executable, "-c", crash_probe],
            input=json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}}).encode(
                "utf-8"
            ),
            cwd=str(REPO_ROOT),
            env={**os.environ, "PYTHONIOENCODING": "cp949"},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(res_crash.returncode, 0)
        self.assertTrue(all(b < 128 for b in res_crash.stdout))
        crash_json = json.loads(res_crash.stdout.decode("ascii").strip())
        self.assertEqual(crash_json["decision"], "deny")
        self.assertIn("RuntimeError", crash_json["reason"])

        # Backward compatibility of common.load_input()
        with mock.patch.object(sys, "stdin", io.StringIO("")):
            self.assertEqual(hook_common.load_input(), {})
        with mock.patch.object(sys, "stdin", io.StringIO("[1, 2]")):
            self.assertEqual(hook_common.load_input(), {"raw": [1, 2]})
        with mock.patch.object(sys, "stdin", io.StringIO("{broken")):
            self.assertIn("error", hook_common.load_input())
        with mock.patch.object(sys, "stdin", io.StringIO("\ufeff{\"ok\": true}")):
            self.assertEqual(hook_common.load_input(), {"ok": True})

        self.assertFalse((REPO_ROOT / ".agents" / "hooks" / "__pycache__").exists())

    def test_03_dual_mode_stop_hook_result_quotepath_utf8_and_fail_closed_diff_check(self):
        # Malformed stdin JSON on Stop hook emits strict {"decision", "reason"} without "status"
        malformed_stop, _, _ = self._run_hook_raw(STOP_HOOK_PATH, b"{malformed-stop-json")
        self.assertEqual(set(malformed_stop.keys()), {"decision", "reason"})
        self.assertIn(malformed_stop["decision"], {"allow", "continue"})
        self.assertNotIn("status", malformed_stop)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_repo = Path(tmpdir)
            subprocess.run(
                ["git", "init"],
                cwd=str(tmp_repo),
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            subprocess.run(
                ["git", "config", "user.email", "harness@example.com"],
                cwd=str(tmp_repo),
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            subprocess.run(
                ["git", "config", "user.name", "Harness Test"],
                cwd=str(tmp_repo),
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            ok_sync, stats_sync = sync_harness(REPO_ROOT, tmp_repo, run_verification=False)
            self.assertTrue(ok_sync, stats_sync["errors"])
            subprocess.run(
                ["git", "add", "-A"],
                cwd=str(tmp_repo),
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            subprocess.run(
                ["git", "commit", "-m", "baseline"],
                cwd=str(tmp_repo),
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            # 1) Live CLI protojson payload WITH "error": "" present -> strict {"decision", "reason"}, no "status"
            live_clean = self._run_stop_hook(
                {
                    "hookEventName": "Stop",
                    "executionNum": 0,
                    "fullyIdle": True,
                    "error": "",
                    "cwd": str(tmp_repo),
                },
                cwd=tmp_repo,
            )
            self.assertEqual(set(live_clean.keys()), {"decision", "reason"})
            self.assertEqual(live_clean["decision"], "allow")
            self.assertNotIn("Input parse error", live_clean["reason"])
            self.assertNotIn("status", live_clean)

            # 2) Bare legacy unit-test fixture without live protojson keys -> retains "status"
            legacy_clean = self._run_stop_hook({"cwd": str(tmp_repo)}, cwd=tmp_repo)
            self.assertEqual(legacy_clean["decision"], "allow")
            self.assertIn("status", legacy_clean)
            self.assertEqual(legacy_clean["status"], "passed")

            # 3) Dirty non-ASCII UTF-8 filename ("한글_테스트.py")
            (tmp_repo / "한글_테스트.py").write_text("value = 42\n", encoding="utf-8")

            # 3a) fullyIdle=False deferral -> allow without "status"
            live_not_idle = self._run_stop_hook(
                {
                    "hookEventName": "Stop",
                    "executionNum": 1,
                    "fullyIdle": False,
                    "error": "",
                    "cwd": str(tmp_repo),
                },
                cwd=tmp_repo,
            )
            self.assertEqual(set(live_not_idle.keys()), {"decision", "reason"})
            self.assertEqual(live_not_idle["decision"], "allow")
            self.assertIn("fullyIdle=false", live_not_idle["reason"])
            self.assertNotIn("status", live_not_idle)

            # 3b) Child subagent stop (rootConversationId != conversationId) skips MEMORY.md requirement
            live_child_stop = self._run_stop_hook(
                {
                    "hookEventName": "Stop",
                    "executionNum": 1,
                    "fullyIdle": True,
                    "error": "",
                    "conversationId": "child_worker_conv_1",
                    "rootConversationId": "root_parent_conv_1",
                    "cwd": str(tmp_repo),
                },
                cwd=tmp_repo,
            )
            self.assertEqual(set(live_child_stop.keys()), {"decision", "reason"})
            self.assertEqual(live_child_stop["decision"], "allow")
            self.assertNotIn("status", live_child_stop)

            # 3c) Top-level live Stop on dirty non-ASCII filename without MEMORY.md -> continue + unescaped UTF-8 name
            raw_top_stop = json.dumps(
                {
                    "hookEventName": "Stop",
                    "executionNum": 2,
                    "fullyIdle": True,
                    "error": "",
                    "conversationId": "root_parent_conv_1",
                    "cwd": str(tmp_repo),
                },
                ensure_ascii=False,
            ).encode("utf-8")
            live_dirty_top, _, _ = self._run_hook_raw(STOP_HOOK_PATH, raw_top_stop, cwd=tmp_repo)
            self.assertEqual(set(live_dirty_top.keys()), {"decision", "reason"})
            self.assertEqual(live_dirty_top["decision"], "continue")
            self.assertNotIn("status", live_dirty_top)
            self.assertIn("한글_테스트.py", live_dirty_top["reason"])

            # 4) Fail-closed run_git_diff_check when subprocess.run raises OSError
            with mock.patch.object(stop_hook.subprocess, "run", side_effect=OSError("git diff check unavailable")):
                self.assertFalse(stop_hook.run_git_diff_check(tmp_repo))

    def test_04_destructive_deletion_cwd_plumbing_canonicalization_and_must_allow(self):
        repo_str = str(REPO_ROOT)
        scripts_cwd = str(REPO_ROOT / "scripts")

        deny_cases: tuple[tuple[str, str | None], ...] = (
            ("rm -rf /", None),
            (r"Remove-Item -Recurse -Force C:\\", None),
            ("rm -rf .", None),
            ("rm -rf ./*", None),
            ("Remove-Item -Recurse -Force .", None),
            ("rm -rf ..", None),
            ("rm -rf ..", scripts_cwd),
            (f'Remove-Item -Recurse -Force "{REPO_ROOT}."', None),
            (r"Remove-Item -Recurse -Force \\localhost\d$\foo", None),
            ("rm -rf //127.0.0.1/c$/foo", None),
            ("rm -rf //[::1]/c$/foo", None),
            (r"Remove-Item -Recurse -Force \\?\D:\foo", None),
            ("Remove-Item -Recurse -Force D:.", None),
            ("rm -rf .git", None),
            ("Remove-Item -Recurse -Force .git.", None),
            ("Remove-Item -Recurse -Force .git::$INDEX_ALLOCATION", None),
            ("rm -rf GIT~1", None),
            ("find . -delete", None),
            ('echo "$(rm -rf .git)"', None),
        )
        for cmd_str, custom_cwd in deny_cases:
            dec, rsn = pre_hook.check_command_line(cmd_str, repo_str, cwd_str=custom_cwd)
            self.assertEqual(dec, "deny", f"Expected deny for {cmd_str!r} (cwd={custom_cwd!r}), got {dec!r} ({rsn})")

        # Subprocess verification for cwd="<repo>/scripts" + "rm -rf .."
        sub_cwd_dec = self._run_pre_hook(
            {
                "cwd": scripts_cwd,
                "toolCall": {"name": "run_command", "args": {"CommandLine": "rm -rf .."}},
            },
            cwd=REPO_ROOT / "scripts",
        )
        self.assertEqual(sub_cwd_dec["decision"], "deny")

        force_ask_cases = (
            "Get-ChildItem | Remove-Item -Recurse -Force",
            "cd scripts ; rm -rf build_tmp",
            "rm -rf $TMP_TARGET",
            "rm -rf ~/tmp_x",
            "find build_tmp -delete",
            "git ls-files | xargs rm -rf",
        )
        for cmd_str in force_ask_cases:
            dec, rsn = pre_hook.check_command_line(cmd_str, repo_str)
            self.assertEqual(dec, "force_ask", f"Expected force_ask for {cmd_str!r}, got {dec!r} ({rsn})")

        must_allow_cases = (
            "rm -rf build_tmp",
            "rm -rf node_modules",
            r"Remove-Item -Recurse -Force .\dist",
            "rm -rf .pytest_cache",
            "rm .gitignore",
            "rm -rf .github/workflows/old.yml",
            "rm -rf tmp/remote.git",
            "rm -rf docs",
        )
        for cmd_str in must_allow_cases:
            dec, rsn = pre_hook.check_command_line(cmd_str, repo_str)
            self.assertEqual(dec, "allow", f"Expected allow for {cmd_str!r}, got {dec!r} ({rsn})")

    def test_05_readonly_roles_surgical_commands_grouping_subst_and_loopback_ls_guard(self):
        ro_allow_cmds = (
            "npm test",
            "npm run lint",
            "npx vitest run",
            "node --test",
            "node check.js",
            "node --check a.js",
            "flutter test",
            "dart analyze",
            "agy --version",
            "agy models",
            "agy usage --json",
            "agy changelog",
            "agy conversations list",
            "agy plugin validate .",
            "agy login --status",
            "tar -tf a.tar",
            "certutil -hashfile a.bin SHA256",
            "rg ConversationService docs/",
            'echo "$ANTIGRAVITY_LS_ADDRESS"',
            "git log -S ConversationService",
            'python .agents/skills/agent-legion/scripts/legion_radio.py post --role first-reviewer --msg "curl -o x ConversationService"',
            "( npm test )",
            "echo $(git rev-parse HEAD)",
            "echo '$(rm -rf build_tmp)'",
        )
        ro_deny_cmds = (
            'node -e "1"',
            "node",
            "npx -y pkg",
            "npm install x",
            "ruff format .",
            "ruff check --fix .",
            "prettier --write .",
            "eslint --fix .",
            "black .",
            "pytest --snapshot-update",
            "flutter test --update-goldens",
            "curl -o out.json https://example.com",
            "curl -sSLo out.json https://example.com",
            "wget https://example.com/a",
            "Invoke-WebRequest -Uri https://x -OutFile a.txt",
            'agy -p "hi"',
            "tar -xf a.tar",
            "Expand-Archive a.zip",
            'curl -X POST "http://127.0.0.1:9999/ConversationService/DeleteConversation"',
            'curl "http://$env:ANTIGRAVITY_LS_ADDRESS/x"',
            "python -c \"import urllib.request; print('legion_radio.py ConversationService')\"",
            # Rework 1/3 grouping & command-substitution vectors
            "( rm -rf build_tmp )",
            "$( rm -rf build_tmp )",
            "& ( ruff format . )",
            "FOO=1 ( rm -rf build_tmp )",
            "echo $(rm -rf build_tmp)",
            'echo "$(curl -o x http://127.0.0.1)"',
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            tested_ro_roles = ("first-reviewer", "tech-expert", "universal-final-controller")
            for role_id in tested_ro_roles:
                for cmd_str in ro_allow_cmds:
                    dec, rsn = pre_hook.check_readonly_role_command(cmd_str, role_id)
                    self.assertEqual(
                        dec,
                        "allow",
                        f"Role {role_id} expected allow on {cmd_str!r}, got {dec!r} ({rsn})",
                    )
                for cmd_str in ro_deny_cmds:
                    dec, rsn = pre_hook.check_readonly_role_command(cmd_str, role_id)
                    self.assertEqual(
                        dec,
                        "deny",
                        f"Role {role_id} expected deny on {cmd_str!r}, got {dec!r} ({rsn})",
                    )

            # End-to-end subprocess check for Read-Only role vs Write role (agy-worker)
            ro_tx = self._write_role_transcript(tmp, "first-reviewer")
            worker_tx = self._write_role_transcript(tmp, "agy-worker")

            for sub_allow in (
                "( npm test )",
                'python .agents/skills/agent-legion/scripts/legion_radio.py post --role first-reviewer --msg "curl -o x ConversationService"',
            ):
                res_ok = self._run_pre_hook(
                    {
                        "transcriptPath": str(ro_tx),
                        "toolCall": {"name": "run_command", "args": {"CommandLine": sub_allow}},
                    }
                )
                self.assertEqual(res_ok["decision"], "allow", f"Subprocess RO expected allow for {sub_allow!r}")

            for sub_deny in (
                'curl -X POST "http://127.0.0.1:9999/ConversationService/DeleteConversation"',
                "( rm -rf build_tmp )",
                'echo "$(curl -o x http://127.0.0.1)"',
            ):
                res_no = self._run_pre_hook(
                    {
                        "transcriptPath": str(ro_tx),
                        "toolCall": {"name": "run_command", "args": {"CommandLine": sub_deny}},
                    }
                )
                self.assertEqual(res_no["decision"], "deny", f"Subprocess RO expected deny for {sub_deny!r}")

            # Write-role force_ask on ConversationService mutation and agy conversations clean
            for write_ask_cmd in (
                'curl -X POST "http://127.0.0.1:9999/ConversationService/DeleteConversation"',
                "agy conversations clean",
            ):
                res_ask = self._run_pre_hook(
                    {
                        "transcriptPath": str(worker_tx),
                        "toolCall": {"name": "run_command", "args": {"CommandLine": write_ask_cmd}},
                    }
                )
                self.assertEqual(
                    res_ask["decision"],
                    "force_ask",
                    f"Expected force_ask for write role on {write_ask_cmd!r}, got {res_ask}",
                )

    def test_06_ntfs_ads_reserved_devices_nt_prefixes_and_rfc8089_file_uris(self):
        repo_str = pre_hook.normalize_path(str(REPO_ROOT))
        allowed_prefixes = pre_hook.build_allowed_prefixes({}, repo_str)

        deny_paths = (
            "src/app.py:stream.md",
            ".env::$DATA",
            "docs/note.md:hidden",
            "C:outside.py",
            ".git.",
            "CON",
            "nul.txt",
            "src/aux.py",
            "com0.log",
            "com9",
            "lpt0",
            "lpt1.bak",
            "conin$",
            "conout$",
            "clock$",
            "COM\u00b9.txt",
            "lpt\u00b3",
            r"\\.\NUL",
            r"\\?\C:\CON\x.txt",
            r"\\?\UNC\srv\share\CON\x.txt",
        )
        for bad_p in deny_paths:
            dec, rsn = pre_hook.check_file_write(
                "write_file",
                {"Path": bad_p, "Content": "x = 1\n"},
                repo_str,
                allowed_prefixes,
                payload={},
            )
            self.assertEqual(dec, "deny", f"Expected deny for path {bad_p!r}, got {dec!r} ({rsn})")

        # Trailing dot/space on .env (" .env. ") triggers .env force_ask guard
        dec_env_trail, _ = pre_hook.check_file_write(
            "write_file",
            {"Path": ".env. ", "Content": "PORT=8080\n"},
            repo_str,
            allowed_prefixes,
            payload={},
        )
        self.assertEqual(dec_env_trail, "force_ask")

        # Subprocess check on ADS spoofing .md secret exemption
        ads_sub_dec = self._run_pre_hook(
            {
                "toolCall": {
                    "name": "write_file",
                    "args": {"Path": "src/app.py:stream.md", "Content": "print('ads')\n"},
                }
            }
        )
        self.assertEqual(ads_sub_dec["decision"], "deny")

        allow_lookalikes = (
            "com10.txt",
            "CONTRIBUTING.md",
            "console.py",
            "auxiliary.ts",
            "nullable.dart",
            "conftest.py",
        )
        for ok_p in allow_lookalikes:
            dec_ok, rsn_ok = pre_hook.check_file_write(
                "write_file",
                {"Path": ok_p, "Content": "x = 1\n"},
                repo_str,
                allowed_prefixes,
                payload={},
            )
            self.assertEqual(dec_ok, "allow", f"Expected allow for lookalike {ok_p!r}, got {dec_ok!r} ({rsn_ok})")

        with tempfile.TemporaryDirectory() as tmp_home_str:
            tmp_home = Path(tmp_home_str)
            conv_id = "conv_v1529_brain_ok"
            brain_log = (
                tmp_home
                / ".gemini"
                / "antigravity-cli"
                / "brain"
                / conv_id
                / ".system_generated"
                / "logs"
                / "step.log"
            )
            dec_brain = self._run_pre_hook(
                {
                    "conversationId": conv_id,
                    "toolCall": {
                        "name": "write_file",
                        "args": {"Path": str(brain_log), "Content": "ok\n"},
                    },
                },
                home_dir=tmp_home,
            )
            self.assertEqual(dec_brain["decision"], "allow")

        # RFC 8089 _extract_workspace_path_str unit matrix
        self.assertEqual(
            pre_hook._extract_workspace_path_str(f"{FILE_THREE_SLASH}D:/My%20Workspace/proj", is_windows=True),
            "D:/My Workspace/proj",
        )
        single_unquoted = pre_hook._extract_workspace_path_str(
            f"{FILE_THREE_SLASH}D:/ws/%252e%252e/proj",
            is_windows=True,
        )
        self.assertEqual(single_unquoted, "D:/ws/%2e%2e/proj")
        self.assertNotIn("..", single_unquoted)
        self.assertEqual(
            pre_hook._extract_workspace_path_str("file://localhost/D:/ws/proj", is_windows=True),
            "D:/ws/proj",
        )
        self.assertEqual(
            pre_hook._extract_workspace_path_str("file://C:/ws/proj", is_windows=True),
            "C:/ws/proj",
        )
        self.assertEqual(
            pre_hook._extract_workspace_path_str("file://C:/ws/proj", is_windows=False),
            "",
        )
        self.assertEqual(
            pre_hook._extract_workspace_path_str(f"{FILE_THREE_SLASH}home/u/a:b", is_windows=False),
            "/home/u/a:b",
        )
        self.assertEqual(
            pre_hook._extract_workspace_path_str("file://fileserver/share/repo", is_windows=True),
            "//fileserver/share/repo",
        )
        self.assertEqual(
            pre_hook._extract_workspace_path_str(f"{FILE_THREE_SLASH}D:/ws/bad%00path", is_windows=True),
            "",
        )
        self.assertEqual(
            pre_hook._extract_workspace_path_str("file://localhost/c$/proj", is_windows=True),
            "",
        )

    def test_07_byte_budgets_offsets_sync_harness_roundtrip_and_live_agy_v1529_plugin_validate(self):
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
            "v1.5.29",
            "v1.5.23",
            "0.1.24",
            "AGY_CLI_V1529_CATALOG_MODELS",
            "AGY_CLI_V1528_CATALOG_MODELS",
            "AGY_CLI_V1523_CATALOG_MODELS",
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

        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)
            custom_block = (
                "<!-- PROJECT-CUSTOM:START -->\n"
                "## Custom Downstream Rules\n"
                "- Preserve domain-specific invariants across v1.5.29 sync.\n"
                "<!-- PROJECT-CUSTOM:END -->"
            )
            (target / "AGENTS.md").write_text(f"# Downstream Root\n\n{custom_block}\n", encoding="utf-8")
            ok1, stats1 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1, stats1["errors"])
            synced_agents = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn(custom_block, synced_agents)
            self.assertTrue((target / "tests" / "harness" / "test_cli_v1529_sdk_alignment.py").is_file())

            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok2, stats2["errors"])
            self.assertEqual(stats2["updated"], [], f"Expected 0 drift on Run 2, got {stats2['updated']}")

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
        self.assertGreaterEqual(ver_tuple, (1, 5, 29), f"Expected agy >= 1.5.29, got {ver_tuple}")

        login_help = subprocess.run(
            [agy_bin, "login", "--help"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        self.assertEqual(login_help.returncode, 0, login_help.stderr)
        login_out = f"{login_help.stdout}\n{login_help.stderr}"
        self.assertIn("--no-browser", login_out)
        self.assertIn("--status", login_out)

        for subcmd in (["logout", "--help"], ["changelog", "--help"], ["usage", "--help"]):
            sub_res = subprocess.run(
                [agy_bin, *subcmd],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            self.assertEqual(sub_res.returncode, 0, f"agy {' '.join(subcmd)} failed: {sub_res.stderr}")

        root_help = subprocess.run(
            [agy_bin, "--help"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        self.assertEqual(root_help.returncode, 0, root_help.stderr)
        root_out = f"{root_help.stdout}\n{root_help.stderr}"
        for flag in ("--effort", "--prompt-interactive", "--settings", "--disable-slash-commands"):
            self.assertIn(flag, root_out, f"Missing {flag!r} in `agy --help`")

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
                exp_cat, exp_ret = (AGY_CLI_V161_CATALOG_MODELS, AGY_CLI_V161_RETIRED_STANDALONE_SLUGS) if ver_tuple >= (1, 6, 0) else (AGY_CLI_V1529_CATALOG_MODELS, AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS)
                for slug in sorted(exp_cat):
                    self.assertIn(slug, models_res.stdout, f"Missing live catalog slug '{slug}' in `agy models`")
                if parsed_slugs:
                    self.assertTrue(parsed_slugs == set(exp_cat) and parsed_slugs.isdisjoint(exp_ret))

        self.assertFalse((REPO_ROOT / ".agents" / "hooks" / "__pycache__").exists())
        with tempfile.TemporaryDirectory() as tmpdir:
            plugin_dir = Path(tmpdir)
            (plugin_dir / "logo.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                '<circle cx="32" cy="32" r="28" fill="#673ab7"/></svg>\n',
                encoding="utf-8",
            )
            (plugin_dir / "plugin.json").write_text(
                json.dumps(
                    {
                        "name": "terukirdo-v60-v1529-fixture",
                        "version": "6.0.0",
                        "description": "Terukirdo v6.0 CLI v1.5.29 strict bundle hygiene validation fixture",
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

    def test_08_untouched_19_baseline_zero_diff_1line_v1523_122_badge_and_purity(self):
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

            diff_v1523 = subprocess.run(
                ["git", "diff", "HEAD", "--", "tests/harness/test_cli_v1523_sdk_alignment.py"],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(diff_v1523.returncode, 0, diff_v1523.stderr)
            if diff_v1523.stdout.strip():
                removed_lines = [
                    ln for ln in diff_v1523.stdout.splitlines() if ln.startswith("-") and not ln.startswith("---")
                ]
                added_lines = [
                    ln for ln in diff_v1523.stdout.splitlines() if ln.startswith("+") and not ln.startswith("+++")
                ]
                self.assertEqual(removed_lines, ["-        self.assertEqual(discovered_total, 114)"])
                self.assertEqual(added_lines, ["+        self.assertGreaterEqual(discovered_total, 114)"])

        v1523_lines = (REPO_ROOT / "tests" / "harness" / "test_cli_v1523_sdk_alignment.py").read_text(
            encoding="utf-8"
        ).splitlines()
        self.assertEqual(v1523_lines[1043], "        self.assertGreaterEqual(discovered_total, 114)")

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 122)

        readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)
        self.assertNotIn("/codesearch", readme_text)

        v1529_docs = (
            "Terukirdo_Protocol_v6.0.md",
            "AGENTS.md",
            "README.md",
            "docs/harness/multi-engine-dispatch.md",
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
        for rel_doc in v1529_docs:
            doc_text = (REPO_ROOT / rel_doc).read_text(encoding="utf-8")
            self.assertIn("v1.5.29", doc_text, f"Missing 'v1.5.29' in {rel_doc}")

        personas_dir = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "personas"
        for role in EXPECTED_AGENTS:
            p_text = (personas_dir / f"{role}.md").read_text(encoding="utf-8")
            for tok in ("v1.5.29", "v1.5.23", "ConversationService"):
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

        skip_dirs = {".git", "venv", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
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

        memory_text = (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8")
        traj_text = (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8")
        state_text = (REPO_ROOT / "docs" / "handoff" / "current-state.md").read_text(encoding="utf-8")

        for spec_id in (
            "SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT",
            "SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT",
        ):
            self.assertIn(spec_id, memory_text)
            self.assertIn(spec_id, traj_text)

        self.assertIn("2026-12-04", state_text)
        self.assertIn("2026-12-12", state_text)


if __name__ == "__main__":
    unittest.main()
