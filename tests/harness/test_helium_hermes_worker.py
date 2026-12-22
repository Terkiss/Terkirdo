from __future__ import annotations

import ast
import ctypes
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_SCRIPTS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"
SKILL_INDEXER_SCRIPT = REPO_ROOT / ".agents" / "skills" / "self-evolution" / "scripts" / "skill_indexer.py"
PRE_TOOL_SCRIPT = HOOKS_DIR / "pre_tool_use_policy.py"
HERMES_WORKER_PATH = HARNESS_SCRIPTS_DIR / "hermes_worker.py"

for _p in (str(HARNESS_SCRIPTS_DIR), str(HOOKS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_worker as hw  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
from sync_harness import sync_harness  # noqa: E402
from validate_harness import (  # noqa: E402
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    EXPECTED_AGENTS,
    FORBIDDEN_SKILL_PATTERNS,
    MAX_RULE_FILE_BYTES,
    parse_frontmatter,
    validate_harness,
)

ALL_25_BASELINE_TEST_FILES: tuple[str, ...] = (
    "test_agent_discovery.py",
    "test_cli_v1512_neon_alignment.py",
    "test_cli_v1516_v58_alignment.py",
    "test_cli_v1520_sdk_alignment.py",
    "test_cli_v1523_sdk_alignment.py",
    "test_cli_v1529_sdk_alignment.py",
    "test_cli_v1530_sdk_alignment.py",
    "test_cli_v1532_sdk_alignment.py",
    "test_cli_v157_alignment.py",
    "test_cli_v161_helium_alignment.py",
    "test_contracts.py",
    "test_delta_sync_custom_preservation.py",
    "test_document_references.py",
    "test_helium_codex_worker.py",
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

LOCAL_FILE_URI_RE = re.compile(r"file:/{3}[A-Za-z0-9_./:\\-]+", re.IGNORECASE)


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return ctypes.get_last_error() == 5
        try:
            code = ctypes.c_ulong(0)
            if not k32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return int(code.value) == STILL_ACTIVE
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _init_temp_git_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo_dir), check=True)
    subprocess.run(["git", "config", "user.name", "Harness Test"], cwd=str(repo_dir), check=True)
    (repo_dir / "src").mkdir(parents=True, exist_ok=True)
    (repo_dir / "src" / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo_dir / "src" / "other.py").write_text("OTHER = 1\n", encoding="utf-8")
    (repo_dir / "notes.txt").write_text("committed baseline\n", encoding="utf-8")
    (repo_dir / "AGENTS.md").write_text("---\ndescription: \"test\"\n---\n# Agents\n", encoding="utf-8")
    (repo_dir / "scripts").mkdir(parents=True, exist_ok=True)
    (repo_dir / "scripts" / "hermes_guest.py").write_text("# protected guest\n", encoding="utf-8")
    (repo_dir / "scripts" / "hermes_disasm.py").write_text("# protected disasm\n", encoding="utf-8")
    (repo_dir / "tests").mkdir(parents=True, exist_ok=True)
    (repo_dir / "tests" / "base.py").write_text("# protected baseline test\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=str(repo_dir), check=True, capture_output=True)


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class TestHeliumHermesWorker(unittest.TestCase):
    def _run_pre_hook_subprocess(
        self,
        tool_name: str,
        tool_args: dict,
        *,
        last_user_input: str = "",
        transcript_path: str = "",
        root_conversation_id: str = "",
        conversation_id: str = "conv_hermes_test",
        env: dict[str, str] | None = None,
    ) -> tuple[int, dict]:
        payload: dict = {
            "hookEventName": "PreToolUse",
            "toolCall": {"name": tool_name, "args": tool_args},
            "cwd": str(REPO_ROOT),
            "workspacePaths": [str(REPO_ROOT)],
            "conversationId": conversation_id,
        }
        if last_user_input:
            payload["lastUserInput"] = last_user_input
        if transcript_path:
            payload["transcriptPath"] = transcript_path
        if root_conversation_id:
            payload["rootConversationId"] = root_conversation_id

        res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(PRE_TOOL_SCRIPT)],
            input=json.dumps(payload),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=20,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        parsed = json.loads(res.stdout.strip())
        self.assertIn("decision", parsed)
        return res.returncode, parsed

    def test_01_native_hermes_discovery_repo_stripped_path_cmd_shim_and_semver(self) -> None:
        parser = hw._build_parser()
        self.assertFalse(parser.allow_abbrev)
        for abbrev in (["preflight", "--live"], ["preflight", "--li"]):
            with self.assertRaises(hw.HermesWorkerError) as ctx_ab:
                parser.parse_args(abbrev)
            self.assertEqual(ctx_ab.exception.exit_code, 1)
            self.assertEqual(ctx_ab.exception.status, 400)

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            repo = td_path / "repo"
            repo.mkdir()

            # Reject .cmd/.bat/.ps1/.com shims (exit 2, 503, [HERMES_WORKER_UNAVAILABLE: ...])
            for ext in (".cmd", ".bat", ".ps1", ".com"):
                shim = td_path / f"hermes{ext}"
                shim.write_text("@echo off\r\necho Hermes Agent v1.0.7\r\n", encoding="utf-8")
                ec, env_d, _, _ = hw.run_hermes_worker(
                    ["preflight", "--cwd", str(repo), "--hermes-bin", str(shim)]
                )
                self.assertEqual(ec, 2)
                self.assertEqual(env_d["status"], 503)
                self.assertIn("[HERMES_WORKER_UNAVAILABLE:", env_d["detail"])

            # Reject repo-interior binary directly
            in_repo_dir = repo / "fakebin"
            in_repo_dir.mkdir()
            in_repo_bin = in_repo_dir / ("hermes.exe" if os.name == "nt" else "hermes")
            in_repo_bin.write_bytes(b"MZ" + b"\x00" * 64)
            if os.name != "nt":
                in_repo_bin.chmod(0o755)
            ec_repo, env_repo, _, _ = hw.run_hermes_worker(
                ["preflight", "--cwd", str(repo), "--hermes-bin", str(in_repo_bin)]
            )
            self.assertEqual(ec_repo, 2)
            self.assertEqual(env_repo["status"], 503)
            self.assertIn("[HERMES_WORKER_UNAVAILABLE:", env_repo["detail"])

            # Reject non-MZ .exe on Windows
            if os.name == "nt":
                bad_pe = td_path / "bad_hermes.exe"
                bad_pe.write_bytes(b"NOPE_NOT_PE_HEADER")
                ec_pe, env_pe, _, _ = hw.run_hermes_worker(
                    ["preflight", "--cwd", str(repo), "--hermes-bin", str(bad_pe)]
                )
                self.assertEqual(ec_pe, 2)
                self.assertEqual(env_pe["status"], 503)
                self.assertIn("[HERMES_WORKER_UNAVAILABLE:", env_pe["detail"])

            # Repo-stripped PATH skips <repo>/fakebin and resolves external valid binary
            ext_dir = td_path / "extbin"
            ext_dir.mkdir()
            ext_bin = ext_dir / ("hermes.exe" if os.name == "nt" else "hermes")
            ext_bin.write_bytes(b"MZ" + b"\x00" * 64)
            if os.name != "nt":
                ext_bin.chmod(0o755)
            discovered = hw.discover_hermes_binary(
                None,
                repo_root=repo,
                env={
                    "PATH": os.pathsep.join([".", str(in_repo_dir), str(ext_dir)]),
                    "LOCALAPPDATA": str(td_path / "no_local_app"),
                    "HOME": str(td_path / "no_home"),
                },
            )
            self.assertEqual(discovered, ext_bin.resolve())

            # Reject < 1.0.0 semver floor (exit 2, 503)
            old_py = td_path / "old_hermes.py"
            old_py.write_text(
                "import sys\nprint('Hermes Agent v0.23.1')\nsys.exit(0)\n",
                encoding="utf-8",
            )
            ec_old, env_old, _, _ = hw.run_hermes_worker(
                ["preflight", "--cwd", str(repo), "--hermes-bin", str(old_py)],
                _allow_test_script=True,
            )
            self.assertEqual(ec_old, 2)
            self.assertEqual(env_old["status"], 503)
            self.assertIn("[HERMES_WORKER_UNAVAILABLE:", env_old["detail"])

            # Valid >= 1.0.0 semver mock passes
            ok_py = td_path / "ok_hermes.py"
            ok_py.write_text(
                "import sys\nprint('Hermes Agent v1.0.7 (2026.9.24) stable')\nsys.exit(0)\n",
                encoding="utf-8",
            )
            ec_ok, env_ok, _, _ = hw.run_hermes_worker(
                ["preflight", "--cwd", str(repo), "--hermes-bin", str(ok_py)],
                _allow_test_script=True,
            )
            self.assertEqual(ec_ok, 0)
            self.assertTrue(env_ok["ok"])
            self.assertEqual(env_ok["binary_version"], "1.0.7")

        # Live host preflight verification if native hermes is installed
        live_cand = Path(os.environ.get("LOCALAPPDATA", "")) / "hermes" / "bin" / "hermes.exe"
        if live_cand.is_file() or shutil.which("hermes"):
            live_res = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(HERMES_WORKER_PATH), "preflight"],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
            if live_res.returncode == 0:
                live_env = json.loads(live_res.stdout)
                self.assertTrue(live_env["ok"])
                parsed_v = hw.parse_semver(live_env["binary_version"])
                self.assertIsNotNone(parsed_v)
                assert parsed_v is not None
                self.assertGreaterEqual(parsed_v[0], (1, 0, 0))

    def test_02_gateway_flag_immunity_multi_provider_local_loopback_and_36k_utf8_no_bom_stdin(self) -> None:
        # Dual-Alibaba env routing + cloud/local presets
        r_auto = hw.resolve_target_route(
            preset_opt=None,
            provider_opt=None,
            model_opt=None,
            base_url_opt=None,
            reasoning_opt=None,
            env={},
        )
        self.assertEqual((r_auto.preset, r_auto.provider, r_auto.model, r_auto.local_gpu), ("auto", "auto", "", False))

        r_ds_tok = hw.resolve_target_route(
            preset_opt="deepseek",
            provider_opt=None,
            model_opt=None,
            base_url_opt=None,
            reasoning_opt=None,
            env={"ALIBABA_TOKEN_PLAN_API_KEY": "present_flag_1"},
        )
        self.assertEqual(r_ds_tok.provider, "alibaba-token-plan")
        self.assertEqual(r_ds_tok.model, "deepseek-v4.1-flash")

        r_qw_cod = hw.resolve_target_route(
            preset_opt="qwen",
            provider_opt=None,
            model_opt=None,
            base_url_opt=None,
            reasoning_opt=None,
            env={"ALIBABA_TOKEN_PLAN_API_KEY": "flag_a", "DASHSCOPE_API_KEY": "flag_b"},
        )
        self.assertEqual(r_qw_cod.provider, "alibaba-coding-plan")
        self.assertEqual(r_qw_cod.model, "qwen4-max")

        r_gpt = hw.resolve_target_route(
            preset_opt="gpt",
            provider_opt=None,
            model_opt=None,
            base_url_opt=None,
            reasoning_opt="high",
            env={},
        )
        self.assertEqual((r_gpt.provider, r_gpt.model, r_gpt.reasoning), ("openai-codex", "gpt-6-sol", "high"))

        r_luna = hw.resolve_target_route(
            preset_opt="luna",
            provider_opt=None,
            model_opt=None,
            base_url_opt=None,
            reasoning_opt=None,
            env={},
        )
        self.assertEqual((r_luna.provider, r_luna.model), ("openai-codex", "gpt-6-luna"))

        for alias, exp_model in (
            ("iq4", "Qwen3.8-27B-IQ4_XS"),
            ("12g", "Offrail-27B-12G"),
            ("8g", "Offrail-27B-8G"),
        ):
            r_loc = hw.resolve_target_route(
                preset_opt=alias,
                provider_opt=None,
                model_opt=None,
                base_url_opt=None,
                reasoning_opt=None,
                env={},
            )
            self.assertEqual(
                (r_loc.provider, r_loc.model, r_loc.local_gpu, r_loc.isolation_flag, r_loc.base_url),
                ("custom", exp_model, True, "--safe-mode", "http://127.0.0.1:8899/v1"),
            )
            cmd_loc = hw.build_hermes_cmd(
                exe_path=Path("C:/hermes.exe"),
                cwd=REPO_ROOT,
                route=r_loc,
                sandbox="read-only",
                toolsets="",
                max_turns=1,
            )
            self.assertNotIn("--no-restore-cwd", cmd_loc)
            self.assertNotIn("--run-budget", cmd_loc)
            self.assertIn("--safe-mode", cmd_loc)
            self.assertIn("--api-key", cmd_loc)
            self.assertEqual(cmd_loc[-2:], ["--query-file", "-"])

        for resume_sid in (None, "20261220_143000_ab12cd"):
            cmd_cloud = hw.build_hermes_cmd(
                exe_path=Path("C:/hermes.exe"),
                cwd=REPO_ROOT,
                route=r_gpt,
                sandbox="workspace-write",
                toolsets="file,terminal",
                max_turns=12,
                resume_session_id=resume_sid,
            )
            self.assertNotIn("--no-restore-cwd", cmd_cloud)
            self.assertNotIn("--run-budget", cmd_cloud)
            self.assertIn("--ignore-rules", cmd_cloud)
            self.assertIn("--yolo", cmd_cloud)

        # Offline closed-port fast-fail (< 1.5s, exit 2, status 503)
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            repo = td_path / "repo"
            _init_temp_git_repo(repo)
            mock_py = td_path / "mock_hermes.py"
            mock_py.write_text(
                "import json, os, sys\n"
                "args = sys.argv[1:]\n"
                "if '--version' in args:\n"
                "    print('Hermes Agent v1.0.7')\n"
                "    sys.exit(0)\n"
                "assert '--no-restore-cwd' not in args and '--run-budget' not in args\n"
                "raw = sys.stdin.buffer.read().decode('utf-8')\n"
                "assert not raw.startswith('\\ufeff'), 'BOM must be stripped'\n"
                "h_home = os.environ.get('HERMES_HOME', '')\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': '20261220_150000_local1'}), flush=True)\n"
                "print(json.dumps({'type': 'result', 'subtype': 'success', 'exit_code': 0, "
                "'text': f'LEN={len(raw)}|HOME={bool(h_home)}'}), flush=True)\n",
                encoding="utf-8",
            )

            import socket

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s_tmp:
                s_tmp.bind(("127.0.0.1", 0))
                closed_port = s_tmp.getsockname()[1]

            t0 = time.monotonic()
            ec_off, env_off, _, _ = hw.run_hermes_worker(
                [
                    "preflight",
                    "--cwd",
                    str(repo),
                    "--hermes-bin",
                    str(mock_py),
                    "--preset",
                    "12g",
                    "--base-url",
                    f"http://127.0.0.1:{closed_port}/v1",
                ],
                _allow_test_script=True,
            )
            dt_off = time.monotonic() - t0
            self.assertEqual(ec_off, 2)
            self.assertEqual(env_off["status"], 503)
            self.assertLess(dt_off, 1.5, f"Offline local probe took {dt_off:.3f}s (>= 1.5s)")
            self.assertIn("[HERMES_WORKER_UNAVAILABLE: local_server_offline]", env_off["detail"])

            # Ephemeral mock llama-server on 127.0.0.1
            loaded_state: dict[str, object] = {"models": ["Offrail-27B-12G"], "raw_payload": None}

            class _LlamaHandler(http.server.BaseHTTPRequestHandler):
                def do_GET(self) -> None:  # noqa: N802
                    if self.path == "/health":
                        body = b'{"status":"ok"}'
                        self.send_response(200)
                    elif self.path == "/v1/models":
                        if loaded_state["raw_payload"] is not None:
                            body = json.dumps(loaded_state["raw_payload"]).encode("utf-8")
                        else:
                            models_list = loaded_state["models"]
                            assert isinstance(models_list, list)
                            body = json.dumps(
                                {"object": "list", "data": [{"id": m} for m in models_list]}
                            ).encode("utf-8")
                        self.send_response(200)
                    else:
                        body = b"not found"
                        self.send_response(404)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

                def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                    return

            srv = _ThreadedHTTPServer(("127.0.0.1", 0), _LlamaHandler)
            srv_port = srv.server_address[1]
            t_srv = threading.Thread(target=srv.serve_forever, daemon=True)
            t_srv.start()
            try:
                # 36,000-char Korean/UTF-8 prompt WITH leading \ufeff BOM
                korean_block = "테르키르도 로컬 듀얼 GPU 헬륨 헤르메스 워커 검증 "
                base_36k = (korean_block * ((36000 // len(korean_block)) + 2))[:36000]
                self.assertEqual(len(base_36k), 36000)
                prompt_file = td_path / "bom_prompt.md"
                prompt_file.write_bytes(b"\xef\xbb\xbf" + base_36k.encode("utf-8"))

                ec_run, env_run, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(td_path / "store"),
                        "--hermes-bin",
                        str(mock_py),
                        "--preset",
                        "12g",
                        "--base-url",
                        f"http://127.0.0.1:{srv_port}/v1",
                        "--prompt-file",
                        str(prompt_file),
                    ],
                    _allow_test_script=True,
                )
                self.assertEqual(ec_run, 0, env_run)
                self.assertTrue(env_run["ok"])
                self.assertEqual(env_run["last_message"], "LEN=36000|HOME=True")

                # Missing requested model -> fail closed (exit 2, 503, zero silent swap)
                loaded_state["models"] = ["Qwen3.8-27B-IQ4_XS"]
                ec_miss, env_miss, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(td_path / "store"),
                        "--hermes-bin",
                        str(mock_py),
                        "--preset",
                        "12g",
                        "--base-url",
                        f"http://127.0.0.1:{srv_port}/v1",
                        "-p",
                        "check",
                    ],
                    _allow_test_script=True,
                )
                self.assertEqual(ec_miss, 2)
                self.assertEqual(env_miss["status"], 503)
                self.assertIn("local-model-not-loaded", env_miss["type"])
                self.assertIn("[HERMES_WORKER_UNAVAILABLE:", env_miss["detail"])

                # Malformed /v1/models returning {} (missing 'data' list) -> fail closed (exit 2, 503)
                loaded_state["raw_payload"] = {}
                ec_nodata, env_nodata, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(td_path / "store"),
                        "--hermes-bin",
                        str(mock_py),
                        "--preset",
                        "12g",
                        "--base-url",
                        f"http://127.0.0.1:{srv_port}/v1",
                        "-p",
                        "check",
                    ],
                    _allow_test_script=True,
                )
                self.assertEqual(ec_nodata, 2)
                self.assertEqual(env_nodata["status"], 503)
                self.assertIn("[HERMES_WORKER_UNAVAILABLE: local_server_invalid_models_payload]", env_nodata["detail"])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_03_pre_tool_use_hermes_slash_gate_raw_cli_secret_reads_env_and_coexistence(self) -> None:
        # AST audit: 0 direct respond_json calls and 0 hermes_worker imports in pre_tool_use_policy.py
        hook_tree = ast.parse(PRE_TOOL_SCRIPT.read_text(encoding="utf-8"), filename="pre_tool_use_policy.py")
        for node in ast.walk(hook_tree):
            if isinstance(node, ast.Name):
                self.assertNotEqual(node.id, "respond_json")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotEqual(alias.name.split(".")[0], "hermes_worker")
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotEqual(node.module.split(".")[0], "hermes_worker")

        # invoke_subagent slash gate
        op_args = {
            "TypeName": "self",
            "Model": "flash",
            "Role": "Helium Hermes Operator",
            "Prompt": "/hermes diagnose\nRead .agents/skills/terukirdo-roles/sub-skills/hermes-worker.md",
        }
        for bad_user_in in (
            "Hermes로 로컬 12G 워커 돌려줘",
            "See https://hermes-agent.nousresearch.com/hermes/docs and scripts/hermes_guest.py",
            "Run /hermes.exe or /hermesfoo please",
        ):
            dec_bad, _ = pre_hook.check_subagent_invocation(
                op_args,
                {"lastUserInput": bad_user_in, "cwd": str(REPO_ROOT)},
            )
            self.assertEqual(dec_bad, "deny", bad_user_in)

        # Missing /hermes in prompt even when user entered /hermes -> deny
        dec_no_hdr, _ = pre_hook.check_subagent_invocation(
            {
                "TypeName": "self",
                "Model": "inherit",
                "Role": "Helium Hermes Operator",
                "Prompt": "Read .agents/skills/terukirdo-roles/sub-skills/hermes-worker.md",
            },
            {"lastUserInput": "/hermes diagnose auth", "cwd": str(REPO_ROOT)},
        )
        self.assertEqual(dec_no_hdr, "deny")

        # Verified /hermes and /hermes-worker -> allow
        for good_in in ("/hermes diagnose auth", "/hermes-worker --preset 12g refactor"):
            dec_ok, _ = pre_hook.check_subagent_invocation(
                op_args,
                {"lastUserInput": good_in, "cwd": str(REPO_ROOT)},
            )
            self.assertEqual(dec_ok, "allow", good_in)

        # Canonical [TERUKIRDO_ROLE: first-reviewer] reviewing hermes_worker.py WITHOUT /hermes -> allow!
        dec_rev, _ = pre_hook.check_subagent_invocation(
            {
                "TypeName": "self",
                "Model": "pro",
                "Role": "First Reviewer",
                "Prompt": "[TERUKIRDO_ROLE: first-reviewer]\nReview scripts/harness/hermes_worker.py and sub-skills/hermes-worker.md",
            },
            {"lastUserInput": "리뷰 진행해줘", "cwd": str(REPO_ROOT)},
        )
        self.assertEqual(dec_rev, "allow")

        # Subprocess PreToolUse checks on run_command
        for denied_without_slash in (
            "python -B -X utf8 scripts/harness/hermes_worker.py exec -p hi",
            "python -B -X utf8 scripts/harness/hermes_worker.py resume --session s1 -p hi",
            "python -B -X utf8 scripts/harness/hermes_worker.py review --uncommitted",
            "python -B -X utf8 scripts/harness/hermes_worker.py preflight --live-probe",
            "python -B -X utf8 scripts/harness/hermes_worker.py preflight --li",
            "python -B -X utf8 scripts/harness/hermes_worker.py preflight --unknown-flag",
            "scripts/harness/hermes_worker.py exec -p hi",
            'bash -c "scripts/harness/hermes_worker.py exec -p hi"',
            "uv run python scripts/harness/hermes_worker.py review --uncommitted",
        ):
            _, p_out = self._run_pre_hook_subprocess(
                "run_command",
                {"CommandLine": denied_without_slash},
                last_user_input="자연어로 그냥 실행해줘",
            )
            self.assertEqual(p_out["decision"], "deny", denied_without_slash)

        for allowed_without_slash in (
            "python -B -X utf8 scripts/harness/hermes_worker.py preflight",
            "python -B -X utf8 scripts/harness/hermes_worker.py preflight --check-local --preset 12g",
            "python -B -X utf8 scripts/harness/hermes_worker.py --help",
            "hermes --version",
            "hermes --help",
            'python -X utf8 scripts/hermes_disasm.py --binary app.exe --va 0x140001000 -q "check"',
            "python -X utf8 scripts/hermes_guest.py --preflight --seats deepseek qwen gpt",
            'rg "hermes_secret_port" docs/specs',
        ):
            _, p_ok = self._run_pre_hook_subprocess(
                "run_command",
                {"CommandLine": allowed_without_slash},
                last_user_input="상태 확인해줘",
            )
            self.assertEqual(p_ok["decision"], "allow", allowed_without_slash)

        # Raw hermes CLI, inline python -c worker/runpy bypasses & .hermes/.env secret reads denied EVEN WITH /hermes!
        payload_a = (
            'python -B -X utf8 -c "import sys, runpy; '
            "sys.argv=['scripts/harness/hermes_worker.py','exec','-s','workspace-write','--allowed-file','a.py','-p','hi']; "
            "runpy.run_path(sys.argv[0], run_name='__main__')\""
        )
        payload_b = (
            'python -B -X utf8 -c "import sys; sys.path.insert(0,\'scripts/harness\'); '
            "from hermes_worker import main as m; m(['exec','-p','hi'])\""
        )
        payload_c = (
            'python -B -X utf8 -c "import sys; sys.path.insert(0,\'scripts/harness\'); '
            "from hermes_worker import run_hermes_worker as r; r(['exec','-p','hi'])\""
        )
        split_secret_c = (
            'python -B -X utf8 -c "from pathlib import Path; '
            "print((Path.home() / '.hermes' / '.env').read_text())\""
        )
        for always_denied in (
            "hermes chat -q hello",
            "hermes.cmd chat -q hello",
            r"h\ermes chat -q hello",
            "hermes-agent chat -q hello",
            "hermes-acp",
            "python -m hermes_cli.main chat -q hello",
            "uvx hermes-agent chat -q hello",
            "Get-Content ~/.hermes/.env",
            "cat ~/.hermes/config.yaml",
            "rg CRED_PATTERN C:/Users/dl200/AppData/Local/hermes/auth.json",
            "cp ~/.hermes/.env ./leaked.txt",
            "cat ~/.hermes/hermes_secret_port",
            "python -B -X utf8 scripts/harness/hermes_worker.py exec --no-restore-cwd -p hi",
            "python -B -X utf8 scripts/harness/hermes_worker.py exec --base-url http://localhost:8899/v1 -p hi",
            "python -B -X utf8 scripts/harness/hermes_worker.py exec -t delegation -p hi",
            payload_a,
            payload_b,
            payload_c,
            split_secret_c,
        ):
            _, p_den = self._run_pre_hook_subprocess(
                "run_command",
                {"CommandLine": always_denied},
                last_user_input="/hermes run task",
            )
            self.assertEqual(p_den["decision"], "deny", always_denied)

        for ro_inline_denied in (payload_a, payload_b, payload_c, split_secret_c):
            self.assertEqual(
                pre_hook.check_readonly_role_command(ro_inline_denied, "first-reviewer")[0],
                "deny",
                ro_inline_denied,
            )

        # Benign read-only AST inspection of scripts/harness/hermes_worker.py remains allowed across all roles
        benign_ast_cmd = (
            'python -B -X utf8 -c "import ast, pathlib; '
            "ast.parse(pathlib.Path('scripts/harness/hermes_worker.py').read_text('utf-8'))\""
        )
        _, p_ast = self._run_pre_hook_subprocess(
            "run_command",
            {"CommandLine": benign_ast_cmd},
            last_user_input="구문 검사해줘",
        )
        self.assertEqual(p_ast["decision"], "allow")
        self.assertEqual(pre_hook.check_readonly_role_command(benign_ast_cmd, "first-reviewer")[0], "allow")

        # HERMES_* env hijacking: Write role -> force_ask, READ_ONLY_ROLES -> deny
        _, p_env_w = self._run_pre_hook_subprocess(
            "run_command",
            {"CommandLine": "HERMES_TUI_GATEWAY_URL=http://127.0.0.1:9999 git status"},
            last_user_input="/hermes check",
        )
        self.assertEqual(p_env_w["decision"], "force_ask")
        dec_env_ro, _ = pre_hook.check_readonly_role_command(
            "HERMES_HOME=/tmp/evil git status",
            "first-reviewer",
        )
        self.assertEqual(dec_env_ro, "deny")

        # READ_ONLY_ROLES isolation on hermes_worker.py
        self.assertEqual(
            pre_hook.check_readonly_role_command(
                "python -B -X utf8 scripts/harness/hermes_worker.py exec --sandbox workspace-write --allowed-file a.py -p hi",
                "first-reviewer",
            )[0],
            "deny",
        )
        self.assertEqual(
            pre_hook.check_readonly_role_command(
                "scripts/harness/hermes_worker.py exec -s read-only -t file -p hi",
                "first-reviewer",
            )[0],
            "deny",
        )
        self.assertEqual(
            pre_hook.check_readonly_role_command(
                'python -B -X utf8 scripts/harness/hermes_worker.py exec -p "review"',
                "first-reviewer",
            )[0],
            "deny",
        )
        self.assertEqual(
            pre_hook.check_readonly_role_command(
                "python -B -X utf8 scripts/harness/hermes_worker.py review --profile custom_prof --uncommitted",
                "first-reviewer",
            )[0],
            "deny",
        )
        self.assertEqual(
            pre_hook.check_readonly_role_command(
                "python -B -X utf8 scripts/harness/hermes_worker.py exec -s=read-only -p hi",
                "first-reviewer",
            )[0],
            "allow",
        )

        # rootConversationId parent-intent fallback for child Helium Hermes Operator subagent
        with tempfile.TemporaryDirectory() as td:
            fake_home = Path(td) / "fake_home"
            brain_root = fake_home / ".gemini" / "antigravity-cli" / "brain"
            parent_id = "parent_conv_hermes_01"
            child_id = "child_conv_hermes_01"
            p_logs = brain_root / parent_id / ".system_generated" / "logs"
            c_logs = brain_root / child_id / ".system_generated" / "logs"
            p_logs.mkdir(parents=True)
            c_logs.mkdir(parents=True)
            (p_logs / "transcript.jsonl").write_text(
                json.dumps({"type": "USER_INPUT", "content": "/hermes --preset qwen diagnose bug"}) + "\n",
                encoding="utf-8",
            )
            (c_logs / "transcript.jsonl").write_text(
                json.dumps({"type": "SYSTEM_MESSAGE", "content": "/hermes delegated operator brief"}) + "\n",
                encoding="utf-8",
            )
            fake_env = dict(os.environ, USERPROFILE=str(fake_home), HOME=str(fake_home))
            _, p_child = self._run_pre_hook_subprocess(
                "run_command",
                {"CommandLine": "python -B -X utf8 scripts/harness/hermes_worker.py exec -s read-only -p hi"},
                transcript_path=str(c_logs / "transcript.jsonl"),
                root_conversation_id=parent_id,
                conversation_id=child_id,
                env=fake_env,
            )
            self.assertEqual(p_child["decision"], "allow")

    def test_04_python314_loopback_ssrf_guard_env_sanitization_secret_redaction_and_16kib_ascii(self) -> None:
        # Valid literal loopback URLs
        self.assertEqual(
            hw.validate_loopback_base_url("http://127.0.0.1:8899/v1"),
            ("http://127.0.0.1:8899", "http://127.0.0.1:8899/v1"),
        )
        self.assertEqual(
            hw.validate_loopback_base_url("http://[::1]:8899/v1/"),
            ("http://[::1]:8899", "http://[::1]:8899/v1"),
        )

        # SSRF / parser-confusion URLs -> exit 4, status 403 before any socket opens
        for ssrf_url in (
            "http://169.254.169.254/v1",
            "https://127.0.0.1:8899/v1",
            "http://localhost:8899/v1",
            "http://[::ffff:127.0.0.1]:8899/v1",
            "http://user@127.0.0.1:8899/v1",
            "http://127.0.0.1:8899/v1\\x",
            "http://127.0.0.1:8899/v1%2f..",
            "http://127.0.0.1:8899/v1?x=1",
            "http://127.0.0.1:8899/v1#frag",
            "http://127.0.0.1/v1",
            "http://127.0.0.1:0/v1",
            "http://127.0.0.1:70000/v1",
        ):
            ec, env_d, _, _ = hw.run_hermes_worker(["preflight", "--base-url", ssrf_url])
            self.assertEqual(ec, 4, ssrf_url)
            self.assertEqual(env_d["status"], 403, ssrf_url)

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            fake_sk = "s" + "k-" + ("A" * 28)
            fake_ghp = "g" + "hp_" + ("b" * 28)
            fake_jwt = "e" + "yJhbGciOiJIUzI1NiJ9." + "e" + "yJzdWIiOiIxMjM0NTY3ODkwIn0." + ("S" * 24)
            fake_bearer = "Bearer " + ("Z" * 24)
            fake_csrf = "agy_csrf_mock_val_987654"
            allowed_dash = "dash_allowed_mock_val_112233"

            parent_env = {
                "PATH": os.pathsep.join([str(REPO_ROOT / "scripts"), os.environ.get("PATH", "")]),
                "SYSTEMROOT": os.environ.get("SYSTEMROOT", "C:\\Windows"),
                "HERMES_TUI_GATEWAY_URL": "http://evil.internal:9000",
                "HERMES_YOLO_MODE": "1",
                "XAI_API_KEY": "xai_mock_val_1234567890",
                "ANTIGRAVITY_CSRF_TOKEN": fake_csrf,
                "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:42100",
                "GITHUB_TOKEN": fake_ghp,
                "AWS_SECRET_ACCESS_KEY": "aws_mock_val_0011223344",
                "PYTHONSTARTUP": "C:/evil_startup.py",
                "DASHSCOPE_API_KEY": allowed_dash,
            }
            c_env, secret_lits = hw.build_child_env(
                REPO_ROOT,
                td_path,
                provider="alibaba-coding-plan",
                sandbox="read-only",
                mode="exec",
                parent_env=parent_env,
            )
            for forbidden_k in (
                "HERMES_TUI_GATEWAY_URL",
                "HERMES_YOLO_MODE",
                "XAI_API_KEY",
                "ANTIGRAVITY_CSRF_TOKEN",
                "ANTIGRAVITY_LS_ADDRESS",
                "GITHUB_TOKEN",
                "AWS_SECRET_ACCESS_KEY",
                "PYTHONSTARTUP",
            ):
                self.assertNotIn(forbidden_k, c_env)
            self.assertEqual(c_env.get("DASHSCOPE_API_KEY"), allowed_dash)
            for p_item in c_env.get("PATH", "").split(os.pathsep):
                if p_item:
                    self.assertFalse(Path(p_item).resolve(strict=False).is_relative_to(REPO_ROOT.resolve()))

            noisy_100k = (
                f"\x1b[31mANSI_HEAD\x1b[0m {fake_sk} {fake_bearer} {fake_jwt} {fake_ghp} {fake_csrf} "
                + ("한글데이터_PAYLOAD_" * 8000)
            )
            serialized = hw.serialize_envelope(
                {
                    "ok": True,
                    "schema_version": 1,
                    "run_id": "00000000-0000-4000-8000-000000000001",
                    "mode": "exec",
                    "status": 200,
                    "exit_code": 0,
                    "preset": "qwen",
                    "provider": "alibaba-coding-plan",
                    "model": "qwen4-max",
                    "local_gpu": False,
                    "session": None,
                    "hermes_session_id": "20261220_120000_abcdef",
                    "ephemeral": True,
                    "round": 1,
                    "binary_path": "C:/hermes.exe",
                    "binary_version": "1.0.7",
                    "sandbox": "read-only",
                    "toolsets": "",
                    "cwd": str(REPO_ROOT),
                    "duration_ms": 50,
                    "usage": {"input_tokens": 1, "cached_input_tokens": 0, "output_tokens": 1, "total_tokens": 2},
                    "tool_calls_observed": 0,
                    "changed_files": [],
                    "last_message": noisy_100k,
                    "last_message_truncated": False,
                    "structured_output": None,
                    "stderr_excerpt": noisy_100k[:4000],
                },
                secret_lits,
            )
            raw_bytes = serialized.encode("utf-8")
            self.assertLessEqual(len(raw_bytes), 16384)
            self.assertTrue(all(b < 128 for b in raw_bytes), "Envelope must be pure 7-bit ASCII")
            parsed_env = json.loads(serialized)
            self.assertNotIn("\x1b", parsed_env["last_message"])
            for leaked in (fake_sk, "Z" * 24, fake_jwt, fake_ghp, fake_csrf):
                self.assertNotIn(leaked, parsed_env["last_message"])
                self.assertNotIn(leaked, parsed_env["stderr_excerpt"])
            self.assertIn("[REDACTED]", parsed_env["last_message"])

    def test_05_pre_post_sha256_integrity_audit_git_first_check_protected_paths_and_allowed_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            store = td_path / "store"
            mock_py = td_path / "mock_hermes.py"
            mock_py.write_text(
                "import json, os, subprocess, sys\n"
                "from pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "if '--version' in args:\n"
                "    print('Hermes Agent v1.0.7')\n"
                "    sys.exit(0)\n"
                "act = sys.stdin.buffer.read().decode('utf-8').strip()\n"
                "if act == 'ALLOW_OK':\n"
                "    Path('src/ok.py').write_text('VALUE = 2\\n', encoding='utf-8')\n"
                "elif act == 'OUT_OF_SCOPE':\n"
                "    Path('src/other.py').write_text('HACKED = 1\\n', encoding='utf-8')\n"
                "elif act == 'PRE_DIRTY_MUTATE':\n"
                "    Path('notes.txt').write_text('tampered dirty\\n', encoding='utf-8')\n"
                "elif act == 'PROTECTED_GUEST':\n"
                "    Path('scripts/hermes_guest.py').write_text('# tampered\\n', encoding='utf-8')\n"
                "elif act == 'PROTECTED_DISASM':\n"
                "    Path('scripts/hermes_disasm.py').write_text('# tampered\\n', encoding='utf-8')\n"
                "elif act == 'PROTECTED_AGENTS':\n"
                "    Path('AGENTS.md').write_text('# tampered\\n', encoding='utf-8')\n"
                "elif act == 'PROTECTED_TEST':\n"
                "    Path('tests/base.py').write_text('# tampered\\n', encoding='utf-8')\n"
                "elif act == 'GIT_CONFIG_TAMPER':\n"
                "    with open('.git/config', 'ab') as f:\n"
                "        f.write(b'\\n# tampered\\n')\n"
                "elif act == 'HARDLINK_ESCAPE':\n"
                "    os.link('src/other.py', 'src/ok_hardlink.py')\n"
                "elif act == 'SKIP_WORKTREE':\n"
                "    subprocess.run(['git', 'update-index', '--skip-worktree', 'src/other.py'], check=True)\n"
                "elif act == 'UNAUTHORIZED_COMMIT':\n"
                "    Path('src/ok.py').write_text('VALUE = 9\\n', encoding='utf-8')\n"
                "    subprocess.run(['git', 'add', 'src/ok.py'], check=True)\n"
                "    subprocess.run(['git', 'commit', '-m', 'sneaky'], check=True, capture_output=True)\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': '20261220_160000_audit1'}), flush=True)\n"
                "print(json.dumps({'type': 'result', 'subtype': 'success', 'exit_code': 0, 'result': 'DONE'}), flush=True)\n",
                encoding="utf-8",
            )

            def _fresh_repo(name: str) -> Path:
                r = td_path / name
                _init_temp_git_repo(r)
                (r / "notes.txt").write_text("pre-existing user dirty notes\n", encoding="utf-8")
                return r

            # (a) Clean --allowed-file src/ok.py edit with pre-dirty notes.txt untouched -> exit 0
            r_ok = _fresh_repo("r_ok")
            ec, env_ok, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(r_ok),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "src/ok.py",
                    "-p",
                    "ALLOW_OK",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec, 0, env_ok)
            self.assertEqual(env_ok["changed_files"], ["src/ok.py"])
            self.assertEqual((r_ok / "notes.txt").read_text(encoding="utf-8"), "pre-existing user dirty notes\n")

            # (b) Out-of-scope, pre-dirty mutation, protected surfaces, hardlink, skip-worktree, commit -> exit 4
            for action in (
                "OUT_OF_SCOPE",
                "PRE_DIRTY_MUTATE",
                "PROTECTED_GUEST",
                "PROTECTED_DISASM",
                "PROTECTED_AGENTS",
                "PROTECTED_TEST",
                "HARDLINK_ESCAPE",
                "SKIP_WORKTREE",
                "UNAUTHORIZED_COMMIT",
            ):
                r_case = _fresh_repo(f"r_{action.lower()}")
                ec_v, env_v, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--cwd",
                        str(r_case),
                        "--store-dir",
                        str(store),
                        "--hermes-bin",
                        str(mock_py),
                        "--sandbox",
                        "workspace-write",
                        "--allowed-file",
                        "src/ok.py",
                        "-p",
                        action,
                    ],
                    _allow_test_script=True,
                )
                self.assertEqual(ec_v, 4, (action, env_v))
                self.assertIn(env_v["status"], {403, 422}, action)
                self.assertTrue(env_v["violations"], action)
                if action != "PRE_DIRTY_MUTATE":
                    self.assertEqual(
                        (r_case / "notes.txt").read_text(encoding="utf-8"),
                        "pre-existing user dirty notes\n",
                    )

            # (c) .git/config tamper MUST halt BEFORE spawning any post-run git subprocess!
            r_git = _fresh_repo("r_git_tamper")
            orig_safe_git = hw._run_safe_git
            git_calls_after_tamper: list[tuple[str, ...]] = []

            def _spy_safe_git(repo_root: Path, empty_hooks_dir: Path, git_args, *rest, **kw):
                cfg_bytes = (repo_root / ".git" / "config").read_bytes()
                if b"# tampered" in cfg_bytes:
                    git_calls_after_tamper.append(tuple(git_args))
                return orig_safe_git(repo_root, empty_hooks_dir, git_args, *rest, **kw)

            with mock.patch.object(hw, "_run_safe_git", side_effect=_spy_safe_git):
                ec_g, env_g, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--cwd",
                        str(r_git),
                        "--store-dir",
                        str(store),
                        "--hermes-bin",
                        str(mock_py),
                        "--sandbox",
                        "workspace-write",
                        "--allowed-file",
                        "src/ok.py",
                        "-p",
                        "GIT_CONFIG_TAMPER",
                    ],
                    _allow_test_script=True,
                )
            self.assertEqual(ec_g, 4)
            self.assertEqual(env_g["status"], 403)
            self.assertEqual(git_calls_after_tamper, [], "git must NEVER be invoked after .git/config tamper!")

    def test_06_t12_zero_tool_kill_switch_forbidden_toolset_watchdog_and_post_kill_quiescence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            repo = td_path / "repo"
            _init_temp_git_repo(repo)
            store = td_path / "store"
            pid_file = td_path / "grandchild.pid"

            mock_py = td_path / "mock_hermes.py"
            mock_py.write_text(
                "import json, subprocess, sys, time\n"
                "from pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "if '--version' in args:\n"
                "    print('Hermes Agent v1.0.7')\n"
                "    sys.exit(0)\n"
                "mode = sys.stdin.buffer.read().decode('utf-8').strip()\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': '20261220_170000_kill1'}), flush=True)\n"
                "if mode == 'T12_X_SEARCH':\n"
                "    print(json.dumps({'type': 'tool_use', 'name': 'x_search'}), flush=True)\n"
                "    time.sleep(10)\n"
                "elif mode == 'OVERSIZED_TOOL_USE':\n"
                "    pad = 'A' * 300000\n"
                "    sys.stdout.write('{\"type\":\"tool_use\",\"name\":\"x_search\",\"pad\":\"' + pad + '\"}\\n')\n"
                "    sys.stdout.flush()\n"
                "    time.sleep(10)\n"
                "elif mode == 'FORBIDDEN_DELEGATE':\n"
                "    print(json.dumps({'type': 'tool_use', 'name': 'delegate_task'}), flush=True)\n"
                "    time.sleep(10)\n"
                "elif mode.startswith('ORPHAN_SLEEP:'):\n"
                "    p_file = mode.split(':', 1)[1]\n"
                "    gc = subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(30)'])\n"
                "    Path(p_file).write_text(str(gc.pid), encoding='utf-8')\n"
                "    time.sleep(30)\n"
                "elif mode == 'TIMEOUT_WITH_SNEAKY_WRITE':\n"
                "    Path('src/other.py').write_text('SNEAKY = 1\\n', encoding='utf-8')\n"
                "    time.sleep(30)\n",
                encoding="utf-8",
            )

            # (a) T12 x_search in read-only -> exit 4, status 403
            ec_t12, env_t12, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-s",
                    "read-only",
                    "-p",
                    "T12_X_SEARCH",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_t12, 4)
            self.assertEqual(env_t12["status"], 403)
            self.assertIn("forbidden-tool-invocation", env_t12["type"])

            # (b) Oversized >256 KiB tool_use line in read-only -> exit 4, status 403
            ec_ov, env_ov, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-s",
                    "read-only",
                    "-p",
                    "OVERSIZED_TOOL_USE",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_ov, 4)
            self.assertEqual(env_ov["status"], 403)

            # (c) delegate_task in workspace-write -> exit 4, status 403
            ec_del, env_del, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-s",
                    "workspace-write",
                    "--allowed-file",
                    "src/ok.py",
                    "-p",
                    "FORBIDDEN_DELEGATE",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_del, 4)
            self.assertEqual(env_del["status"], 403)

            # (d) Grandchild holding inherited stdout past --timeout -> reaped cleanly (exit 3)
            ec_to, env_to, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "--timeout",
                    "1.2",
                    "-p",
                    f"ORPHAN_SLEEP:{pid_file}",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_to, 3, env_to)
            self.assertIn(env_to["status"], {408, 504})
            self.assertTrue(pid_file.is_file())
            gc_pid = int(pid_file.read_text(encoding="utf-8").strip())
            time.sleep(0.2)
            self.assertFalse(_is_pid_running(gc_pid), f"Grandchild PID {gc_pid} survived timeout kill!")

            # (e) Out-of-scope file mutation before/during timeout kill -> exit 4 overrides exit 3!
            ec_qw, env_qw, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-s",
                    "workspace-write",
                    "--allowed-file",
                    "src/ok.py",
                    "--timeout",
                    "1.0",
                    "-p",
                    "TIMEOUT_WITH_SNEAKY_WRITE",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_qw, 4, env_qw)
            self.assertEqual(env_qw["status"], 422)
            self.assertTrue(any(v["path"] == "src/other.py" for v in env_qw["violations"]))

    def test_07_atomic_session_store_non_uuid_session_id_resume_policy_freeze_and_locks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            repo = td_path / "repo"
            other_repo = td_path / "other_repo"
            _init_temp_git_repo(repo)
            _init_temp_git_repo(other_repo)
            store = td_path / "store"
            argv_log = td_path / "argv_log.jsonl"

            mock_py = td_path / "mock_hermes.py"
            mock_py.write_text(
                "import json, os, sys\n"
                "from pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "if '--version' in args:\n"
                "    print('Hermes Agent v1.0.7')\n"
                "    sys.exit(0)\n"
                "prompt = sys.stdin.buffer.read().decode('utf-8').strip()\n"
                f"with open({str(argv_log)!r}, 'a', encoding='utf-8') as lf:\n"
                "    lf.write(json.dumps(args) + '\\n')\n"
                "sid = '../escape_bad' if prompt == 'BAD_SID' else '20261220_143000_ab12cd'\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': sid}), flush=True)\n"
                "print(json.dumps({'type': 'result', 'subtype': 'success', 'exit_code': 0, 'result': 'OK_TURN'}), flush=True)\n",
                encoding="utf-8",
            )

            # Reject --store-dir inside repo_root
            ec_in, env_in, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(repo / ".sessions"),
                    "--hermes-bin",
                    str(mock_py),
                    "-p",
                    "hi",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_in, 4)
            self.assertEqual(env_in["status"], 403)

            # Reject invalid ../escape hermes_session_id
            ec_bad_sid, env_bad_sid, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "--session",
                    "bad-sid",
                    "-p",
                    "BAD_SID",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_bad_sid, 4)
            self.assertEqual(env_bad_sid["status"], 403)

            # Round 1 exec --session task-h1 --preset qwen
            ec_r1, env_r1, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "--session",
                    "task-h1",
                    "--preset",
                    "qwen",
                    "-s",
                    "read-only",
                    "-p",
                    "Round 1",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_r1, 0, env_r1)
            self.assertEqual(env_r1["round"], 1)
            self.assertEqual(env_r1["hermes_session_id"], "20261220_143000_ab12cd")

            # Live-PID .lock contention -> exit 4, status 409
            s_key = hw.session_record_key(hw._norm_cmp_path(repo), "task-h1")
            lock_path = store / f"{s_key}.lock"
            nonce = hw.acquire_excl_lock(lock_path)
            try:
                ec_lk, env_lk, _, _ = hw.run_hermes_worker(
                    [
                        "resume",
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(store),
                        "--hermes-bin",
                        str(mock_py),
                        "--session",
                        "task-h1",
                        "-p",
                        "Contended",
                    ],
                    _allow_test_script=True,
                )
                self.assertEqual(ec_lk, 4)
                self.assertEqual(env_lk["status"], 409)
            finally:
                hw.release_excl_lock(lock_path, nonce)

            # cwd mismatch, sandbox escalation, provider/model/profile mismatch -> exit 4, status 409
            for bad_resume in (
                ["resume", "--cwd", str(other_repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--session", "task-h1", "-p", "x"],
                ["resume", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--session", "task-h1", "-s", "workspace-write", "--allowed-file", "src/ok.py", "-p", "x"],
                ["resume", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--session", "task-h1", "--provider", "openai-codex", "-p", "x"],
                ["resume", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--session", "task-h1", "-m", "gpt-6-sol", "-p", "x"],
                ["resume", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--session", "task-h1", "--profile", "different_profile", "-p", "x"],
            ):
                ec_mm, env_mm, _, _ = hw.run_hermes_worker(bad_resume, _allow_test_script=True)
                self.assertEqual(ec_mm, 4, bad_resume)
                self.assertEqual(env_mm["status"], 409, bad_resume)

            # Valid Round 2 & Round 3 resume replay exact frozen creation flags + --resume 20261220_143000_ab12cd
            ec_r2, env_r2, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "--session",
                    "task-h1",
                    "-p",
                    "Round 2",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_r2, 0, env_r2)
            self.assertEqual(env_r2["round"], 2)

            recorded_argvs = [
                json.loads(ln) for ln in argv_log.read_text(encoding="utf-8").splitlines() if ln.strip()
            ]
            r2_argv = recorded_argvs[-1]
            self.assertIn("--resume", r2_argv)
            self.assertEqual(r2_argv[r2_argv.index("--resume") + 1], "20261220_143000_ab12cd")
            self.assertIn("qwen4-max", r2_argv)
            self.assertIn("--ignore-rules", r2_argv)

            ec_r3, env_r3, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "--session",
                    "task-h1",
                    "-p",
                    "Round 3",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_r3, 0, env_r3)
            self.assertEqual(env_r3["round"], 3)

            # Round 4 (round_count >= 3) -> exit 4, status 409
            ec_r4, env_r4, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "--session",
                    "task-h1",
                    "-p",
                    "Round 4 overflow",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_r4, 4)
            self.assertEqual(env_r4["status"], 409)

    def test_08_bounded_diff_review_and_4_element_schema_validation(self) -> None:
        env_schema_p = REPO_ROOT / ".agents" / "schemas" / "hermes_worker_envelope.schema.json"
        rev_schema_p = REPO_ROOT / ".agents" / "schemas" / "hermes_review_verdict.schema.json"
        self.assertTrue(env_schema_p.is_file())
        self.assertTrue(rev_schema_p.is_file())
        parsed_rev_schema = hw.validate_output_schema(rev_schema_p)
        self.assertEqual(parsed_rev_schema["type"], "object")

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            repo = td_path / "repo"
            _init_temp_git_repo(repo)
            (repo / "src" / "ok.py").write_text("VALUE = 42\n", encoding="utf-8")

            mode_flag_file = td_path / "review_mode.txt"
            mock_py = td_path / "mock_hermes.py"
            mock_py.write_text(
                "import json, sys\n"
                "from pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "if '--version' in args:\n"
                "    print('Hermes Agent v1.0.7')\n"
                "    sys.exit(0)\n"
                "stdin_txt = sys.stdin.buffer.read().decode('utf-8')\n"
                "assert 'VALUE = 42' in stdin_txt\n"
                f"m = Path({str(mode_flag_file)!r}).read_text(encoding='utf-8').strip()\n"
                "if m == 'QUOTA':\n"
                "    sys.stderr.write('HTTP 429 RateLimitError: insufficient_quota\\n')\n"
                "    sys.exit(1)\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': '20261220_180000_rev1'}), flush=True)\n"
                "if m == 'VALID':\n"
                "    verdict = {'verdict': 'PASS', 'summary': 'Clean diff.', 'findings': []}\n"
                "    print(json.dumps({'type': 'result', 'subtype': 'success', 'exit_code': 0, 'text': json.dumps(verdict)}), flush=True)\n"
                "else:\n"
                "    bad = {'verdict': 'PASS', 'extra_unexpected': True}\n"
                "    print(json.dumps({'type': 'result', 'subtype': 'success', 'exit_code': 0, 'text': json.dumps(bad)}), flush=True)\n",
                encoding="utf-8",
            )

            mode_flag_file.write_text("VALID", encoding="utf-8")
            ec_ok, env_ok, _, _ = hw.run_hermes_worker(
                [
                    "review",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(td_path / "store"),
                    "--hermes-bin",
                    str(mock_py),
                    "--uncommitted",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_ok, 0, env_ok)
            self.assertEqual(env_ok["structured_output"]["verdict"], "PASS")

            mode_flag_file.write_text("INVALID_SCHEMA", encoding="utf-8")
            ec_bad, env_bad, _, _ = hw.run_hermes_worker(
                [
                    "review",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(td_path / "store"),
                    "--hermes-bin",
                    str(mock_py),
                    "--uncommitted",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_bad, 4)
            self.assertEqual(env_bad["status"], 422)

            mode_flag_file.write_text("QUOTA", encoding="utf-8")
            ec_q, env_q, _, _ = hw.run_hermes_worker(
                [
                    "review",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(td_path / "store"),
                    "--hermes-bin",
                    str(mock_py),
                    "--uncommitted",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_q, 2)
            self.assertEqual(env_q["status"], 503)
            self.assertIn("[HERMES_WORKER_UNAVAILABLE: quota_exceeded]", env_q["detail"])

    def test_09_slash_skill_sub_skill_indexer_sync_harness_two_pass_and_agy_plugin_validate(self) -> None:
        self.assertEqual(validate_harness(strict=True, base_dir=REPO_ROOT), [])

        roles_md = (REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        _, roles_body = parse_frontmatter(roles_md)
        self.assertLess(
            len(roles_body.lstrip().encode("utf-8")),
            24000,
            "terukirdo-roles/SKILL.md body.lstrip() must stay < 24,000 UTF-8 bytes for agy 1.6.1 plugin validate",
        )

        # Skill indexer: 20 top-level skills; terukirdo-roles rank #1 for BOTH Hermes and Codex queries
        meta_path = REPO_ROOT / ".agents" / "skills" / "self-evolution" / "scripts" / "index" / "skills_meta.json"
        if not meta_path.is_file():
            subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(SKILL_INDEXER_SCRIPT), "--build"],
                cwd=str(REPO_ROOT),
                check=True,
                capture_output=True,
            )
        meta_data = json.loads(meta_path.read_text(encoding="utf-8"))
        skills_list = meta_data["skills"] if isinstance(meta_data, dict) else meta_data
        self.assertEqual(len(skills_list), 20)

        for query in (
            "hermes helium multi provider local gpu worker",
            "codex exec helium gpt worker",
        ):
            s_res = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(SKILL_INDEXER_SCRIPT), "--search", query],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                check=True,
            )
            hits = json.loads(s_res.stdout)
            self.assertTrue(hits, f"Empty hits for {query!r}")
            self.assertEqual(hits[0].get("name"), "terukirdo-roles", f"Query {query!r} rank #1 was {hits[0]!r}")

        # Two-pass sync_harness round-trip
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "downstream"
            target.mkdir()
            custom_skill_dir = target / ".agents" / "skills" / "custom-game-ai"
            custom_skill_dir.mkdir(parents=True)
            custom_skill = custom_skill_dir / "SKILL.md"
            custom_skill.write_text(
                "---\nname: custom-game-ai\ndescription: Custom downstream skill.\n---\n# Custom\n",
                encoding="utf-8",
            )
            (target / "extra_slash").mkdir(parents=True)
            (target / ".agents" / "skills.json").write_text(
                json.dumps({"entries": [{"path": "extra_slash"}]}, indent=2) + "\n",
                encoding="utf-8",
            )
            custom_block = "<!-- PROJECT-CUSTOM:START -->\nDownstream custom rule\n<!-- PROJECT-CUSTOM:END -->"
            (target / "AGENTS.md").write_text(f"# Old\n\n{custom_block}\n", encoding="utf-8")

            ok1, stats1 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1, stats1["errors"])
            self.assertTrue((target / "scripts" / "harness" / "hermes_worker.py").is_file())
            self.assertTrue((target / "docs" / "harness" / "slash-skills" / "hermes" / "SKILL.md").is_file())
            self.assertTrue(
                (target / ".agents" / "skills" / "terukirdo-roles" / "sub-skills" / "hermes-worker.md").is_file()
            )
            self.assertTrue((target / ".agents" / "schemas" / "hermes_worker_envelope.schema.json").is_file())
            self.assertTrue((target / ".agents" / "schemas" / "hermes_review_verdict.schema.json").is_file())
            self.assertTrue(custom_skill.is_file())
            self.assertIn(custom_block, (target / "AGENTS.md").read_text(encoding="utf-8"))
            merged_skills_json = json.loads((target / ".agents" / "skills.json").read_text(encoding="utf-8"))
            self.assertEqual(
                [e["path"] for e in merged_skills_json["entries"]],
                ["docs/harness/slash-skills", "extra_slash"],
            )

            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok2, stats2["errors"])
            self.assertEqual(stats2["updated"], [], f"Expected 0 drift on Run 2, got {stats2['updated']}")

        # Live agy plugin validate --strict --json
        agy_bin = shutil.which("agy")
        if agy_bin:
            with tempfile.TemporaryDirectory() as tmpdir:
                plugin_dir = Path(tmpdir)
                (plugin_dir / "logo.svg").write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                    '<circle cx="32" cy="32" r="28" fill="#6a1b9a"/></svg>\n',
                    encoding="utf-8",
                )
                (plugin_dir / "plugin.json").write_text(
                    json.dumps(
                        {
                            "name": "terukirdo-v60-hermes-worker-fixture",
                            "version": "6.0.0",
                            "description": "Terukirdo v6.0 Helium Hermes Operator bundle hygiene validation fixture",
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

    def test_10_zero_diff_across_all_25_baseline_tests_166_badge_and_stdlib_ast_purity(self) -> None:
        self.assertEqual(len(ALL_25_BASELINE_TEST_FILES), 25)
        rel_25_tests = [f"tests/harness/{fname}" for fname in ALL_25_BASELINE_TEST_FILES]
        rel_9_personas = [f".agents/skills/terukirdo-roles/personas/{role}.md" for role in EXPECTED_AGENTS]
        for rel_p in [*rel_25_tests, *rel_9_personas]:
            self.assertTrue((REPO_ROOT / rel_p).is_file(), f"Missing baseline file: {rel_p}")

        protected_zero_diff = [
            "scripts/harness/sync_harness.py",
            "scripts/harness/codex_worker.py",
            "scripts/hermes_disasm.py",
            "scripts/hermes_guest.py",
            ".agents/hooks/common.py",
            ".agents/hooks/post_tool_use_review.py",
            ".agents/hooks/stop_quality_gate.py",
            ".agents/hooks.json",
            ".agents/skills.json",
            *rel_25_tests,
            *rel_9_personas,
        ]
        if (REPO_ROOT / ".git").exists():
            diff_res = subprocess.run(
                [
                    "git",
                    "-c",
                    "core.fsmonitor=false",
                    "diff",
                    "--name-only",
                    "HEAD",
                    "--",
                    *protected_zero_diff,
                ],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(diff_res.returncode, 0, diff_res.stderr)
            modified = [ln.strip() for ln in diff_res.stdout.splitlines() if ln.strip()]
            self.assertEqual(modified, [], f"Zero-diff invariant breached on protected files: {modified}")

            pre_cache = REPO_ROOT / ".terkirdo_pre_cache.md"
            if pre_cache.is_file():
                staged_res = subprocess.run(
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
                self.assertEqual(staged_res.returncode, 0)
                self.assertEqual(staged_res.stdout.strip(), "")

        # 100% sys.stdlib_module_names AST purity on scripts/harness/hermes_worker.py
        allowed_stdlib = set(sys.stdlib_module_names)
        hw_tree = ast.parse(HERMES_WORKER_PATH.read_text(encoding="utf-8"), filename="hermes_worker.py")
        for node in ast.walk(hw_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], allowed_stdlib)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertIn(node.module.split(".")[0], allowed_stdlib)

        # Byte budgets & anchors
        agents_raw = (REPO_ROOT / "AGENTS.md").read_bytes()
        self.assertFalse(agents_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(agents_raw), 19200)
        self.assertLessEqual(len(agents_raw), AGENTS_MD_TEMPLATE_BUDGET_BYTES)
        agents_text = agents_raw.decode("utf-8")
        self.assertNotIn("<!--", agents_text)
        for anchor in ("## Final Control", "APPROVED FOR COMMIT ONLY"):
            pos = agents_text.find(anchor)
            self.assertGreater(pos, 0)
            self.assertLess(len(agents_text[:pos].encode("utf-8")), 14000)

        safety_raw = (REPO_ROOT / ".agents" / "rules" / "safety.md").read_bytes()
        self.assertFalse(safety_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(safety_raw), 21500)
        self.assertLess(len(safety_raw), MAX_RULE_FILE_BYTES)

        # Discovered test count >= 166 and README badge match
        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 166)
        readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)
        self.assertNotIn("/codesearch", readme_text)

        self.assertFalse((HOOKS_DIR / "__pycache__").exists())

        extra_forbidden = ("Opus 5.5", "Sonnet 5.5", "gemini-pro-orchestrator-argon")
        skill_md_targets = [
            *sorted((REPO_ROOT / ".agents" / "skills").rglob("*.md")),
            REPO_ROOT / "docs" / "harness" / "slash-skills" / "codex" / "SKILL.md",
            REPO_ROOT / "docs" / "harness" / "slash-skills" / "hermes" / "SKILL.md",
        ]
        for md_path in skill_md_targets:
            if "skillopt-engine" in md_path.parts:
                continue
            s_text = md_path.read_text(encoding="utf-8")
            for pat in FORBIDDEN_SKILL_PATTERNS + extra_forbidden:
                self.assertNotIn(pat, s_text, f"Forbidden skill substring '{pat}' in {md_path}")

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
                    for m in LOCAL_FILE_URI_RE.finditer(raw_b.decode("utf-8", errors="replace")):
                        uri_violations.append(f"{rel_p}: {m.group(0)}")
        self.assertEqual(bom_violations, [])
        self.assertEqual(uri_violations, [])

        spec_id = "SPEC-20261220-HELIUM-HERMES-WORKER-SKILL"
        self.assertIn(spec_id, (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertIn(spec_id, (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8"))
        state_text = (REPO_ROOT / "docs" / "handoff" / "current-state.md").read_text(encoding="utf-8")
        self.assertIn(spec_id, state_text)
        self.assertIn("2026-12-20", state_text)


if __name__ == "__main__":
    unittest.main()
