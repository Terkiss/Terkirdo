#!/usr/bin/env python3
"""Suite 8: Helium Hermes Worker, CoralBricks Preset, Kernel Lock (.klock), Telemetry Tuning & v6.1 Hardening."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ctypes
import http.server
import json
import os
import re
import shutil
import socket
import socketserver
import subprocess
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"
HERMES_WORKER_PATH = HARNESS_DIR / "hermes_worker.py"
PRE_TOOL_SCRIPT = HOOKS_DIR / "pre_tool_use_policy.py"
ENVELOPE_SCHEMA_PATH = REPO_ROOT / ".agents" / "schemas" / "hermes_worker_envelope.schema.json"

for _p in (str(HARNESS_DIR), str(HOOKS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_worker as hw  # noqa: E402
import multi_engine_telemetry as met  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = k32.OpenProcess(0x1000, False, int(pid))
        if not handle:
            return ctypes.get_last_error() == 5
        try:
            code = ctypes.c_ulong(0)
            return bool(k32.GetExitCodeProcess(handle, ctypes.byref(code))) and int(code.value) == 259
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _git(repo_dir: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "core.fsmonitor=false", *args], cwd=str(repo_dir), check=True, capture_output=True)


def _init_git_repo(repo_dir: Path, *, full: bool = True) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-q")
    _git(repo_dir, "config", "user.email", "test@terukirdo.local")
    _git(repo_dir, "config", "user.name", "Terukirdo Test")
    _git(repo_dir, "config", "core.autocrlf", "false")
    (repo_dir / "allowed.txt").write_text("baseline\n", encoding="utf-8")
    if full:
        (repo_dir / "src").mkdir(exist_ok=True)
        (repo_dir / "src" / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")
        (repo_dir / "src" / "other.py").write_text("OTHER = 1\n", encoding="utf-8")
        (repo_dir / "notes.txt").write_text("committed baseline\n", encoding="utf-8")
        (repo_dir / "AGENTS.md").write_text("---\ndescription: \"test\"\n---\n# Agents\n", encoding="utf-8")
        (repo_dir / "scripts").mkdir(exist_ok=True)
        (repo_dir / "scripts" / "hermes_guest.py").write_text("# guest\n", encoding="utf-8")
        (repo_dir / "scripts" / "hermes_disasm.py").write_text("# disasm\n", encoding="utf-8")
        (repo_dir / "tests").mkdir(exist_ok=True)
        (repo_dir / "tests" / "base.py").write_text("# test\n", encoding="utf-8")
    _git(repo_dir, "add", ".")
    _git(repo_dir, "commit", "-q", "-m", "init")


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _session_record_path(store_dir: Path, repo_dir: Path, slug: str) -> Path:
    return store_dir / f"{hw.session_record_key(hw._norm_cmp_path(repo_dir), slug)}.json"


def _write_mock_coral_script(script_path: Path, state_dir: Path, hold_seconds: float = 0.0) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    code = textwrap.dedent(
        f"""\
        import json, os, sys, time
        from pathlib import Path

        STATE_DIR = Path({str(state_dir)!r})
        HOLD_S = float({hold_seconds!r})
        argv = sys.argv[1:]
        if "--version" in argv or "-V" in argv:
            sys.stdout.write("hermes-agent 1.0.7\\n")
            sys.exit(0)
        prompt = sys.stdin.read()
        enter_ts = time.monotonic()
        active_lock = STATE_DIR / "active.flag"
        overlap_flag = STATE_DIR / "overlap.flag"
        try:
            fd = os.open(str(active_lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        except FileExistsError:
            overlap_flag.write_text("OVERLAP", encoding="utf-8")
        if not (STATE_DIR / "first_entered.flag").exists():
            (STATE_DIR / "first_entered.flag").write_text(str(enter_ts), encoding="utf-8")
        try:
            if "--yolo" in argv and "MUTATE_ALLOWED" in prompt:
                repo_cwd = Path(argv[argv.index("--in") + 1])
                time.sleep(HOLD_S * 0.5)
                (repo_cwd / "allowed.txt").write_text("updated_w1\\n", encoding="utf-8")
                time.sleep(HOLD_S * 0.5)
            elif HOLD_S > 0:
                time.sleep(HOLD_S)
        finally:
            leave_ts = time.monotonic()
            try:
                active_lock.unlink()
            except FileNotFoundError:
                pass
        with open(STATE_DIR / "calls.jsonl", "a", encoding="utf-8") as lf:
            lf.write(json.dumps({{"argv": argv, "enter_ts": enter_ts, "leave_ts": leave_ts}}) + "\\n")
        sid = argv[argv.index("--resume") + 1] if "--resume" in argv else "20261223_120000_cb01aa"
        msg = json.dumps({{"verdict": "PASS", "summary": "Clean", "findings": []}}) if ("HermesReviewVerdict" in prompt or '"verdict"' in prompt) else "CORAL_OK"
        for ev in (
            {{"type": "system", "subtype": "init", "session_id": sid}},
            {{"type": "text", "text": msg}},
            {{"type": "result", "session_id": sid, "exit_code": 0, "usage": {{"input_tokens": 10, "cached_input_tokens": 2, "output_tokens": 4, "total_tokens": 14}}}},
        ):
            sys.stdout.write(json.dumps(ev) + "\\n")
        sys.stdout.flush()
        """
    )
    script_path.write_text(code, encoding="utf-8")


_HTUNE_MOCK_TEMPLATE = r'''import json, sys, time
from pathlib import Path
STATE_DIR = Path(__STATE_DIR__)
argv = sys.argv[1:]
if "--version" in argv or "-V" in argv:
    sys.stdout.write("hermes-agent 1.0.7\n")
    sys.exit(0)
prompt = sys.stdin.buffer.read().decode("utf-8", errors="replace")
STATE_DIR.mkdir(parents=True, exist_ok=True)
with open(STATE_DIR / "calls.jsonl", "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"argv": argv, "prompt_head": prompt[:120]}) + "\n")
repo = Path.cwd()
resume_sid = argv[argv.index("--resume") + 1] if "--resume" in argv else None
if "HTUNE_TIMEOUT_REC01" in prompt:
    (repo / "allowed.txt").write_text("updated-rec01\n", encoding="utf-8")
    sys.stderr.write("\x1b[36mSession: local-rec01\x1b[0m\n")
    sys.stderr.flush()
    time.sleep(5.0)
    sys.exit(0)
if "HTUNE_TURNFAIL_REC02" in prompt:
    (repo / "allowed.txt").write_text("updated-rec02\n", encoding="utf-8")
    sys.stderr.write("Session: local-rec02\n")
    sys.stderr.flush()
    sys.exit(1)
if "HTUNE_OUT_OF_SCOPE" in prompt:
    (repo / "extra.txt").write_text("unauth\n", encoding="utf-8")
    sys.stderr.write("Session: local-bad01\n")
    sys.stdout.write(json.dumps({"type": "text", "text": "DONE"}) + "\n")
    sys.exit(0)
if "HTUNE_PROTECTED_TAMPER" in prompt:
    (repo / "AGENTS.md").write_text("# tampered\n", encoding="utf-8")
    sys.stderr.write("Session: local-bad02\n")
    sys.stdout.write(json.dumps({"type": "text", "text": "DONE"}) + "\n")
    sys.exit(0)
if "HTUNE_T12_TOOL" in prompt:
    sys.stderr.write("Session: local-bad03\n")
    sys.stdout.write(json.dumps({"type": "tool_use", "name": "x_search"}) + "\n")
    sys.stdout.flush()
    time.sleep(5.0)
    sys.exit(0)
sid = resume_sid or "20261224_120000_ht0001"
msg = json.dumps({"verdict": "PASS", "summary": "Clean", "findings": []}) if ("HermesReviewVerdict" in prompt or '"verdict"' in prompt) else "HTUNE_OK"
for ev in ({"type": "system", "subtype": "init", "session_id": sid}, {"type": "text", "text": msg}, {"type": "result", "session_id": sid, "exit_code": 0, "usage": {"input_tokens": 10, "cached_input_tokens": 2, "output_tokens": 4, "total_tokens": 14}}):
    sys.stdout.write(json.dumps(ev) + "\n")
sys.stdout.flush()
'''


class TestHermesWorkerAndCoral(unittest.TestCase):
    def _run_pre_hook_subprocess(self, tool_args: dict, *, last_user_input: str = "", extra: dict | None = None, env: dict | None = None) -> dict:
        payload: dict = {
            "hookEventName": "PreToolUse",
            "toolCall": {"name": "run_command", "args": tool_args},
            "cwd": str(REPO_ROOT),
            "workspacePaths": [str(REPO_ROOT)],
        }
        if last_user_input:
            payload["lastUserInput"] = last_user_input
        if extra:
            payload.update(extra)
        res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(PRE_TOOL_SCRIPT)],
            input=json.dumps(payload),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
            check=True,
        )
        return json.loads(res.stdout.strip())

    def test_01_native_hermes_discovery_repo_stripped_path_cmd_shim_and_semver(self) -> None:
        self.assertTrue(getattr(hw.sys, "dont_write_bytecode", False))
        parser = hw._build_parser()
        self.assertFalse(parser.allow_abbrev)
        for abbrev in (["preflight", "--live"], ["preflight", "--li"]):
            with self.assertRaises(hw.HermesWorkerError) as ctx:
                parser.parse_args(abbrev)
            self.assertEqual((ctx.exception.exit_code, ctx.exception.status), (1, 400))

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            repo.mkdir()
            for ext in (".cmd", ".bat", ".ps1", ".com"):
                shim = td_p / f"hermes{ext}"
                shim.write_text("@echo off\r\necho Hermes Agent v1.0.7\r\n", encoding="utf-8")
                ec, env_d, _, _ = hw.run_hermes_worker(["preflight", "--cwd", str(repo), "--hermes-bin", str(shim)])
                self.assertEqual((ec, env_d["status"]), (2, 503))

            in_repo_dir = repo / "fakebin"
            in_repo_dir.mkdir()
            in_repo_bin = in_repo_dir / ("hermes.exe" if os.name == "nt" else "hermes")
            in_repo_bin.write_bytes(b"MZ" + b"\x00" * 64)
            ec_r, env_r, _, _ = hw.run_hermes_worker(["preflight", "--cwd", str(repo), "--hermes-bin", str(in_repo_bin)])
            self.assertEqual((ec_r, env_r["status"]), (2, 503))

            ext_dir = td_p / "extbin"
            ext_dir.mkdir()
            ext_bin = ext_dir / ("hermes.exe" if os.name == "nt" else "hermes")
            ext_bin.write_bytes(b"MZ" + b"\x00" * 64)
            if os.name != "nt":
                ext_bin.chmod(0o755)
            found = hw.discover_hermes_binary(None, repo_root=repo, env={"PATH": os.pathsep.join([".", str(in_repo_dir), str(ext_dir)]), "LOCALAPPDATA": str(td_p / "none"), "HOME": str(td_p / "none")})
            self.assertEqual(found, ext_bin.resolve())

            old_py = td_p / "old.py"
            old_py.write_text("print('Hermes Agent v0.23.1')\n", encoding="utf-8")
            ec_old, env_old, _, _ = hw.run_hermes_worker(["preflight", "--cwd", str(repo), "--hermes-bin", str(old_py)], _allow_test_script=True)
            self.assertEqual((ec_old, env_old["status"]), (2, 503))

            ok_py = td_p / "ok.py"
            ok_py.write_text("print('Hermes Agent v1.0.7 (2026.9.24)')\n", encoding="utf-8")
            ec_ok, env_ok, _, _ = hw.run_hermes_worker(["preflight", "--cwd", str(repo), "--hermes-bin", str(ok_py)], _allow_test_script=True)
            self.assertEqual((ec_ok, env_ok["binary_version"]), (0, "1.0.7"))

    def test_02_gateway_flag_immunity_multi_provider_local_loopback_and_36k_bom_stdin(self) -> None:
        r_ds = hw.resolve_target_route(preset_opt="deepseek", provider_opt=None, model_opt=None, base_url_opt=None, reasoning_opt=None, env={"ALIBABA_TOKEN_PLAN_API_KEY": "1"})
        self.assertEqual((r_ds.provider, r_ds.model), ("alibaba-token-plan", "deepseek-v4.1-flash"))
        r_qw = hw.resolve_target_route(preset_opt="qwen", provider_opt=None, model_opt=None, base_url_opt=None, reasoning_opt=None, env={"ALIBABA_TOKEN_PLAN_API_KEY": "1", "DASHSCOPE_API_KEY": "2"})
        self.assertEqual((r_qw.provider, r_qw.model), ("alibaba-coding-plan", "qwen4-max"))
        for alias, exp_m in (("iq4", "Qwen3.8-27B-IQ4_XS"), ("12g", "Offrail-27B-12G"), ("8g", "Offrail-27B-8G")):
            rl = hw.resolve_target_route(preset_opt=alias, provider_opt=None, model_opt=None, base_url_opt=None, reasoning_opt=None, env={})
            self.assertEqual((rl.provider, rl.model, rl.local_gpu, rl.isolation_flag), ("custom", exp_m, True, "--safe-mode"))
            cmd_l = hw.build_hermes_cmd(exe_path=Path("C:/hermes.exe"), cwd=REPO_ROOT, route=rl, sandbox="read-only", toolsets="", max_turns=1)
            self.assertNotIn("--no-restore-cwd", cmd_l)
            self.assertNotIn("--run-budget", cmd_l)
            self.assertEqual(cmd_l[-2:], ["--query-file", "-"])

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            _init_git_repo(repo)
            mock_py = td_p / "mock_h.py"
            mock_py.write_text(
                "import json, os, sys\n"
                "if '--version' in sys.argv: print('Hermes Agent v1.0.7'); sys.exit(0)\n"
                "raw = sys.stdin.buffer.read().decode('utf-8')\n"
                "assert not raw.startswith('\\ufeff')\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': '20261220_150000_loc1'}), flush=True)\n"
                "print(json.dumps({'type': 'result', 'subtype': 'success', 'exit_code': 0, 'text': f'LEN={len(raw)}'}), flush=True)\n",
                encoding="utf-8",
            )
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s_tmp:
                s_tmp.bind(("127.0.0.1", 0))
                closed_port = s_tmp.getsockname()[1]
            t0 = time.monotonic()
            ec_off, env_off, _, _ = hw.run_hermes_worker(["preflight", "--cwd", str(repo), "--hermes-bin", str(mock_py), "--preset", "12g", "--base-url", f"http://127.0.0.1:{closed_port}/v1"], _allow_test_script=True)
            self.assertEqual((ec_off, env_off["status"]), (2, 503))
            self.assertLess(time.monotonic() - t0, 1.5)

            loaded_state: dict[str, object] = {"models": ["Offrail-27B-12G"]}

            class _Handler(http.server.BaseHTTPRequestHandler):
                def do_GET(self):  # noqa: N802
                    body = b'{"status":"ok"}' if self.path == "/health" else json.dumps({"object": "list", "data": [{"id": m} for m in loaded_state["models"]]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                def log_message(self, *a):
                    return

            srv = _ThreadedHTTPServer(("127.0.0.1", 0), _Handler)
            port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                block = "테르키르도 로컬 듀얼 GPU 헬륨 헤르메스 워커 검증 "
                base_36k = (block * ((36000 // len(block)) + 2))[:36000]
                pf = repo / "bom_prompt.md"
                pf.write_bytes(b"\xef\xbb\xbf" + base_36k.encode("utf-8"))
                ec_run, env_run, _, _ = hw.run_hermes_worker(
                    ["exec", "--cwd", str(repo), "--store-dir", str(td_p / "store"), "--hermes-bin", str(mock_py), "--preset", "12g", "--base-url", f"http://127.0.0.1:{port}/v1", "--prompt-file", str(pf), "--no-telemetry"],
                    _allow_test_script=True,
                )
                self.assertEqual((ec_run, env_run["last_message"]), (0, "LEN=36000"))

                loaded_state["models"] = ["Qwen3.8-27B-IQ4_XS"]
                ec_miss, env_miss, _, _ = hw.run_hermes_worker(
                    ["exec", "--cwd", str(repo), "--store-dir", str(td_p / "store"), "--hermes-bin", str(mock_py), "--preset", "12g", "--base-url", f"http://127.0.0.1:{port}/v1", "-p", "x", "--no-telemetry"],
                    _allow_test_script=True,
                )
                self.assertEqual((ec_miss, env_miss["status"]), (2, 503))
            finally:
                srv.shutdown()
                srv.server_close()

    def test_03_pre_tool_use_hermes_slash_gate_raw_cli_secret_reads_and_env(self) -> None:
        op_args = {"TypeName": "self", "Model": "flash", "Role": "Helium Hermes Operator", "Prompt": "/hermes diagnose\nRead sub-skills/hermes-worker.md"}
        self.assertEqual(pre_hook.check_subagent_invocation(op_args, {"lastUserInput": "Hermes로 돌려줘"})[0], "deny")
        self.assertEqual(pre_hook.check_subagent_invocation(op_args, {"lastUserInput": "/hermes diagnose"})[0], "allow")
        self.assertEqual(pre_hook.check_subagent_invocation(op_args, {"lastUserInput": "/hermes-worker go"})[0], "allow")

        for no_slash_bad in (
            "python -B scripts/harness/hermes_worker.py exec -p hi",
            "python -B scripts/harness/hermes_worker.py review --uncommitted",
            "python -B scripts/harness/hermes_worker.py preflight --live-probe",
            "python -B scripts/harness/hermes_worker.py preflight --li",
        ):
            self.assertEqual(pre_hook.check_hermes_slash_command_gate(no_slash_bad, {"lastUserInput": "run hermes", "cwd": str(REPO_ROOT)}, str(REPO_ROOT))[0], "deny", no_slash_bad)

        for ok_no_slash in ("python -B scripts/harness/hermes_worker.py preflight", "hermes --version", "python scripts/hermes_guest.py --preflight --seats deepseek qwen gpt"):
            self.assertEqual(pre_hook.check_hermes_slash_command_gate(ok_no_slash, {"lastUserInput": "check", "cwd": str(REPO_ROOT)}, str(REPO_ROOT))[0], "allow", ok_no_slash)

        for always_denied in (
            "hermes chat -q hi", "hermes.cmd chat -q hi", r"h\ermes chat -q hi", "hermes-agent chat -q hi", "hermes-acp",
            "Get-Content ~/.hermes/.env", "cat ~/.hermes/config.yaml", "cat ~/.hermes/hermes_secret_port",
            "python -B scripts/harness/hermes_worker.py exec --no-restore-cwd -p hi",
            "python -B scripts/harness/hermes_worker.py exec --base-url http://localhost:8899/v1 -p hi",
            "python -B scripts/harness/hermes_worker.py exec -t delegation -p hi",
            'python -B -c "from pathlib import Path; print((Path.home() / \'.hermes\' / \'.env\').read_text())"',
        ):
            self.assertEqual(pre_hook.check_command_line(always_denied, str(REPO_ROOT), cwd_str=str(REPO_ROOT))[0], "deny", always_denied)

        self.assertEqual(pre_hook.check_command_line("HERMES_TUI_GATEWAY_URL=http://127.0.0.1:9999 git status", str(REPO_ROOT))[0], "force_ask")
        self.assertEqual(pre_hook.check_readonly_role_command("HERMES_HOME=/tmp/evil git status", "first-reviewer")[0], "deny")
        self.assertEqual(self._run_pre_hook_subprocess({"CommandLine": "hermes chat -q hi"}, last_user_input="/hermes run")["decision"], "deny")

    def test_04_loopback_ssrf_guard_ac11_raw_url_redaction_and_16kib_ascii(self) -> None:
        self.assertEqual(hw.validate_loopback_base_url("http://127.0.0.1:8899/v1"), ("http://127.0.0.1:8899", "http://127.0.0.1:8899/v1"))
        self.assertEqual(hw.validate_loopback_base_url("http://[::1]:8899/v1/"), ("http://[::1]:8899", "http://[::1]:8899/v1"))

        for ssrf_url in (
            "http://169.254.169.254/v1", "https://127.0.0.1:8899/v1", "http://localhost:8899/v1",
            "http://[::ffff:127.0.0.1]:8899/v1", "http://user:superSecretPass@127.0.0.1:8899/v1",
            "http://127.0.0.1:8899/v1?x=1", "http://127.0.0.1/v1", "http://127.0.0.1:70000/v1",
        ):
            ec, env_d, _, _ = hw.run_hermes_worker(["preflight", "--base-url", ssrf_url])
            self.assertEqual((ec, env_d["status"]), (4, 403), ssrf_url)
            # AC-11: zero raw URL or userinfo credential echoed in error detail!
            self.assertNotIn("superSecretPass", env_d["detail"])
            self.assertNotIn("user:superSecretPass", env_d["detail"])
            self.assertNotIn(ssrf_url, env_d["detail"])

        with tempfile.TemporaryDirectory() as td:
            fake_sk = "sk-" + ("A" * 28)
            fake_csrf = "agy_csrf_mock_987654"
            c_env, lits = hw.build_child_env(REPO_ROOT, Path(td), provider="alibaba-coding-plan", sandbox="read-only", mode="exec", parent_env={"ANTIGRAVITY_CSRF_TOKEN": fake_csrf, "DASHSCOPE_API_KEY": "dash_ok_123", "HERMES_YOLO_MODE": "1", "PATH": os.environ.get("PATH", "")})
            self.assertNotIn("ANTIGRAVITY_CSRF_TOKEN", c_env)
            self.assertNotIn("HERMES_YOLO_MODE", c_env)
            self.assertEqual(c_env.get("DASHSCOPE_API_KEY"), "dash_ok_123")
            ser = hw.serialize_envelope({"ok": True, "schema_version": 1, "run_id": "1", "mode": "exec", "status": 200, "exit_code": 0, "last_message": f"{fake_sk} {fake_csrf} " + ("한글" * 5000), "stderr_excerpt": fake_sk}, lits)
            self.assertLessEqual(len(ser.encode("utf-8")), 16384)
            self.assertTrue(ser.isascii())
            self.assertNotIn(fake_sk, ser)
            self.assertNotIn(fake_csrf, ser)

    def test_05_pre_post_sha256_integrity_audit_and_git_config_halt(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            store = td_p / "store"
            mock_py = td_p / "mock_h.py"
            mock_py.write_text(
                "import json, os, subprocess, sys\nfrom pathlib import Path\n"
                "if '--version' in sys.argv: print('Hermes Agent v1.0.7'); sys.exit(0)\n"
                "act = sys.stdin.buffer.read().decode('utf-8').strip()\n"
                "if act == 'ALLOW_OK': Path('src/ok.py').write_text('VALUE = 2\\n', encoding='utf-8')\n"
                "elif act == 'OUT_OF_SCOPE': Path('src/other.py').write_text('X = 1\\n', encoding='utf-8')\n"
                "elif act == 'PROTECTED_AGENTS': Path('AGENTS.md').write_text('# bad\\n', encoding='utf-8')\n"
                "elif act == 'PROTECTED_GUEST': Path('scripts/hermes_guest.py').write_text('# bad\\n', encoding='utf-8')\n"
                "elif act == 'GIT_CONFIG_TAMPER': open('.git/config', 'ab').write(b'\\n# tampered\\n')\n"
                "elif act == 'UNAUTHORIZED_COMMIT': Path('src/ok.py').write_text('VALUE = 9\\n', encoding='utf-8'); subprocess.run(['git', 'add', 'src/ok.py'], check=True); subprocess.run(['git', 'commit', '-q', '-m', 'bad'], check=True)\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': '20261220_160000_au1'}), flush=True)\n"
                "print(json.dumps({'type': 'result', 'subtype': 'success', 'exit_code': 0, 'result': 'DONE'}), flush=True)\n",
                encoding="utf-8",
            )
            r_ok = td_p / "r_ok"
            _init_git_repo(r_ok)
            (r_ok / "notes.txt").write_text("dirty\n", encoding="utf-8")
            ec, env_ok, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(r_ok), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--sandbox", "workspace-write", "--allowed-file", "src/ok.py", "-p", "ALLOW_OK", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec, env_ok["changed_files"]), (0, ["src/ok.py"]))

            for act in ("OUT_OF_SCOPE", "PROTECTED_AGENTS", "PROTECTED_GUEST", "UNAUTHORIZED_COMMIT"):
                rc_dir = td_p / f"r_{act.lower()}"
                _init_git_repo(rc_dir)
                ec_v, env_v, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(rc_dir), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--sandbox", "workspace-write", "--allowed-file", "src/ok.py", "-p", act, "--no-telemetry"], _allow_test_script=True)
                self.assertEqual(ec_v, 4, (act, env_v))

            r_git = td_p / "r_git"
            _init_git_repo(r_git)
            orig_sg = hw._run_safe_git
            calls_after: list[tuple] = []

            def spy_sg(rr, eh, ga, *a, **kw):
                if b"# tampered" in (rr / ".git" / "config").read_bytes():
                    calls_after.append(tuple(ga))
                return orig_sg(rr, eh, ga, *a, **kw)

            with mock.patch.object(hw, "_run_safe_git", side_effect=spy_sg):
                ec_g, env_g, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(r_git), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--sandbox", "workspace-write", "--allowed-file", "src/ok.py", "-p", "GIT_CONFIG_TAMPER", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec_g, env_g["status"], calls_after), (4, 403, []))

    def test_06_t12_kill_switch_forbidden_toolset_watchdog_and_quiescence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            _init_git_repo(repo)
            store = td_p / "store"
            pid_f = td_p / "gc.pid"
            mock_py = td_p / "mock_k.py"
            mock_py.write_text(
                "import json, subprocess, sys, time\nfrom pathlib import Path\n"
                "if '--version' in sys.argv: print('Hermes Agent v1.0.7'); sys.exit(0)\n"
                "m = sys.stdin.buffer.read().decode('utf-8').strip()\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': '20261220_170000_k1'}), flush=True)\n"
                "if m == 'T12': print(json.dumps({'type': 'tool_use', 'name': 'x_search'}), flush=True); time.sleep(10)\n"
                "elif m == 'DELEGATE': print(json.dumps({'type': 'tool_use', 'name': 'delegate_task'}), flush=True); time.sleep(10)\n"
                "elif m.startswith('ORPHAN:'): gc = subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(30)']); Path(m.split(':', 1)[1]).write_text(str(gc.pid), encoding='utf-8'); time.sleep(30)\n"
                "elif m == 'SNEAKY': Path('src/other.py').write_text('BAD = 1\\n', encoding='utf-8'); time.sleep(30)\n",
                encoding="utf-8",
            )
            ec1, env1, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "-s", "read-only", "-p", "T12", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec1, env1["status"]), (4, 403))

            ec2, env2, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "-s", "workspace-write", "--allowed-file", "src/ok.py", "-p", "DELEGATE", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec2, env2["status"]), (4, 403))

            ec3, env3, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--timeout", "1.0", "-p", f"ORPHAN:{pid_f}", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual(ec3, 3, env3)
            time.sleep(0.2)
            self.assertFalse(_is_pid_running(int(pid_f.read_text(encoding="utf-8").strip())))

            ec4, env4, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "-s", "workspace-write", "--allowed-file", "src/ok.py", "--timeout", "1.0", "-p", "SNEAKY", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec4, env4["status"]), (4, 422))

    def test_07_session_store_non_uuid_resume_policy_freeze_and_review_429_401(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            _init_git_repo(repo)
            (repo / "src" / "ok.py").write_text("VALUE = 42\n", encoding="utf-8")
            store = td_p / "store"
            mode_f = td_p / "mode.txt"
            mock_py = td_p / "mock_sr.py"
            mock_py.write_text(
                "import json, sys\nfrom pathlib import Path\n"
                "if '--version' in sys.argv: print('Hermes Agent v1.0.7'); sys.exit(0)\n"
                "_ = sys.stdin.buffer.read()\n"
                f"m = Path({str(mode_f)!r}).read_text(encoding='utf-8').strip()\n"
                "if m == 'QUOTA': sys.stderr.write('HTTP 429 RateLimitError: insufficient_quota retry after 1200s\\n'); sys.exit(1)\n"
                "if m == 'AUTH': sys.stderr.write('HTTP 401 Unauthorized: invalid_api_key\\n'); sys.exit(1)\n"
                "sid = '../bad' if m == 'BAD_SID' else '20261220_143000_ab12cd'\n"
                "print(json.dumps({'type': 'system', 'subtype': 'init', 'session_id': sid}), flush=True)\n"
                "txt = json.dumps({'verdict': 'PASS', 'summary': 'ok', 'findings': []}) if m == 'REV_OK' else 'OK'\n"
                "print(json.dumps({'type': 'result', 'subtype': 'success', 'exit_code': 0, 'text': txt}), flush=True)\n",
                encoding="utf-8",
            )
            mode_f.write_text("BAD_SID", encoding="utf-8")
            ec_b, env_b, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--session", "s-bad", "-p", "x", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec_b, env_b["status"]), (4, 403))

            mode_f.write_text("OK", encoding="utf-8")
            ec1, env1, _, _ = hw.run_hermes_worker(["exec", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--session", "s1", "--preset", "qwen", "-s", "read-only", "-p", "r1", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec1, env1["round"]), (0, 1))
            # Sandbox escalation & provider mismatch -> 409
            ec_e, env_e, _, _ = hw.run_hermes_worker(["resume", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--session", "s1", "-s", "workspace-write", "--allowed-file", "src/ok.py", "-p", "e", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec_e, env_e["status"]), (4, 409))

            # AC-07: Harmonized 429 quota-exhausted & 401 authentication-unavailable
            mode_f.write_text("QUOTA", encoding="utf-8")
            ec_q, env_q, _, _ = hw.run_hermes_worker(["review", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--uncommitted", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec_q, env_q["status"], env_q["retryable"]), (2, 429, True))

            mode_f.write_text("AUTH", encoding="utf-8")
            ec_a, env_a, _, _ = hw.run_hermes_worker(["review", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--uncommitted", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec_a, env_a["status"], env_a["retryable"]), (2, 401, False))

            mode_f.write_text("REV_OK", encoding="utf-8")
            ec_r, env_r, _, _ = hw.run_hermes_worker(["review", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--uncommitted", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec_r, env_r["structured_output"]["verdict"]), (0, "PASS"))

    def test_08_coral_preset_routing_frozen_profile_and_ro_hook(self) -> None:
        for key in ("coral", "coralbricks"):
            route = hw.resolve_target_route(preset_opt=key, provider_opt=None, model_opt=None, base_url_opt=None, reasoning_opt=None, profile_opt=None, env={})
            self.assertEqual((route.provider, route.model, route.profile, route.reasoning), ("coralbricks", "deepseek-v4.1-flash-abliterated-value", "uc790-ub3d9-01-ud300", "max"))

        self.assertEqual(pre_hook.check_readonly_role_command("python -B scripts/harness/hermes_worker.py review --preset coral --uncommitted", "first-reviewer")[0], "allow")
        self.assertEqual(pre_hook.check_readonly_role_command("python -B scripts/harness/hermes_worker.py review --profile uc790-ub3d9-01-ud300 --uncommitted", "first-reviewer")[0], "deny")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo, store, state, mock_py = td_p / "repo", td_p / "store", td_p / "st", td_p / "mock.py"
            _init_git_repo(repo, full=False)
            _write_mock_coral_script(mock_py, state)
            ec1, env1, _, _ = hw.run_hermes_worker(["exec", "--preset", "coralbricks", "--session", "cb1", "-s", "read-only", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "-p", "r1", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec1, env1["round"]), (0, 1))
            ec2, env2, _, _ = hw.run_hermes_worker(["resume", "--session", "cb1", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "-p", "r2", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec2, env2["round"]), (0, 2))
            ec_mm, env_mm, _, _ = hw.run_hermes_worker(["resume", "--preset", "coral", "--session", "cb1", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "-p", "mm", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((ec_mm, env_mm["status"]), (4, 409))

    def test_09_ac08_coralbricks_klock_serialization_dead_holder_recovery_and_409_contention(self) -> None:
        self.assertEqual(hw.CORALBRICKS_CONCURRENCY_LOCK_NAME, "provider_coralbricks_concurrency_1.klock")
        envelope_schema = json.loads(ENVELOPE_SCHEMA_PATH.read_text(encoding="utf-8"))
        problem_schema = envelope_schema["oneOf"][1]

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo, store, state, mock_py = td_p / "repo", td_p / "store", td_p / "st", td_p / "mock.py"
            _init_git_repo(repo, full=False)
            _write_mock_coral_script(mock_py, state, hold_seconds=0.35)

            # 1) Cross-process dead-holder recovery on .klock: spawn child holding .klock, kill it, verify immediate acquire!
            klock = store / hw.CORALBRICKS_CONCURRENCY_LOCK_NAME
            store.mkdir(parents=True, exist_ok=True)
            holder_code = (
                f"import sys, time; sys.dont_write_bytecode = True; sys.path.insert(0, {str(HARNESS_DIR)!r})\n"
                "import multi_engine_telemetry as met\n"
                f"lk = met.acquire_kernel_lock({str(klock)!r}, wait_budget_s=2.0)\n"
                "print('LOCKED', flush=True)\n"
                "time.sleep(30)\n"
            )
            holder = subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", holder_code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                self.assertEqual(holder.stdout.readline().strip(), "LOCKED")
                # Contended run_hermes_worker must fail closed with 409 provider-concurrency-locked
                ec_to, env_to, _, _ = hw.run_hermes_worker(
                    ["exec", "--preset", "coral", "-s", "read-only", "--timeout", "0.5", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "-p", "contend", "--no-telemetry"],
                    _allow_test_script=True,
                )
                self.assertEqual((ec_to, env_to["status"], env_to["retryable"]), (4, 409, True))
                hw.validate_instance_against_schema(env_to, problem_schema)
            finally:
                holder.kill()
                holder.wait(timeout=5)

            # Immediately after dead holder termination, kernel auto-released byte lock -> next run succeeds!
            ec_rec, env_rec, _, _ = hw.run_hermes_worker(
                ["exec", "--preset", "coral", "-s", "read-only", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "-p", "after_dead", "--no-telemetry"],
                _allow_test_script=True,
            )
            self.assertEqual(ec_rec, 0, env_rec)

            # 2) Concurrent dual-thread serialization on CoralBricks .klock (0 overlap!)
            results: dict[str, int] = {}

            def _run_w(name: str, extra: list[str]) -> None:
                ec, _, _, _ = hw.run_hermes_worker([*extra, "--timeout", "12", "--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--no-telemetry"], _allow_test_script=True)
                results[name] = ec

            t1 = threading.Thread(target=_run_w, args=("w1", ["exec", "--preset", "coral", "--sandbox", "workspace-write", "--allowed-file", "allowed.txt", "-p", "MUTATE_ALLOWED"]))
            t2 = threading.Thread(target=_run_w, args=("w2", ["review", "--preset", "coral", "--uncommitted"]))
            t1.start()
            t2.start()
            t1.join(timeout=15)
            t2.join(timeout=15)
            self.assertEqual(results, {"w1": 0, "w2": 0})
            self.assertFalse((state / "overlap.flag").exists())

    def test_10_high_reasoning_48_turn_scaling_and_recoverable_408_502_vs_403_persistence(self) -> None:
        self.assertEqual(hw._resolve_budgets("exec", None, None, reasoning="max", sandbox="workspace-write"), (600.0, 300.0))
        self.assertEqual(hw._resolve_budgets("review", None, None, reasoning="max", sandbox="read-only"), (360.0, 240.0))
        self.assertEqual(hw._resolve_budgets("exec", None, None), (300.0, 150.0))
        self.assertEqual(hw._extract_stderr_session_id("\x1b[36mSession: local-20261224_cb99ff\x1b[0m\r\n"), "local-20261224_cb99ff")
        self.assertIsNone(hw._extract_stderr_session_id("Session: ../evil\n"))

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo, store, state, mock_py = td_p / "repo", td_p / "store", td_p / "st", td_p / "mock_ht.py"
            _init_git_repo(repo, full=True)
            mock_py.write_text(_HTUNE_MOCK_TEMPLATE.replace("__STATE_DIR__", repr(str(state))), encoding="utf-8")
            base = ["--cwd", str(repo), "--store-dir", str(store), "--hermes-bin", str(mock_py), "--no-telemetry"]

            # Clean 408 idle-timeout persists session for warm resume
            ec_to, env_to, _, _ = hw.run_hermes_worker(["exec", "--preset", "coral", "--session", "rec1", "--sandbox", "workspace-write", "--allowed-file", "allowed.txt", "--idle-timeout", "0.6", *base, "-p", "HTUNE_TIMEOUT_REC01"], _allow_test_script=True)
            self.assertEqual((ec_to, env_to["status"], env_to["hermes_session_id"]), (3, 408, "local-rec01"))
            self.assertTrue(_session_record_path(store, repo, "rec1").is_file())
            ec_res, env_res, _, _ = hw.run_hermes_worker(["resume", "--session", "rec1", *base, "-p", "finish"], _allow_test_script=True)
            self.assertEqual((ec_res, env_res["round"]), (0, 2))

            # Clean 502 upstream failure persists session
            ec_502, env_502, _, _ = hw.run_hermes_worker(["exec", "--preset", "coral", "--session", "rec2", "--sandbox", "workspace-write", "--allowed-file", "allowed.txt", *base, "-p", "HTUNE_TURNFAIL_REC02"], _allow_test_script=True)
            self.assertEqual((ec_502, env_502["status"]), (4, 502))
            self.assertTrue(_session_record_path(store, repo, "rec2").is_file())

            # Zero session persistence on out-of-scope / protected tamper / T12 violation
            for slug, extra, prompt in (
                ("bad1", ["--sandbox", "workspace-write", "--allowed-file", "allowed.txt"], "HTUNE_OUT_OF_SCOPE"),
                ("bad2", ["--sandbox", "workspace-write", "--allowed-file", "allowed.txt"], "HTUNE_PROTECTED_TAMPER"),
                ("bad3", ["-s", "read-only"], "HTUNE_T12_TOOL"),
            ):
                r_b = td_p / f"r_{slug}"
                _init_git_repo(r_b, full=True)
                st_b = td_p / f"st_{slug}"
                ec_b, _, _, _ = hw.run_hermes_worker(["exec", "--preset", "coral", "--session", slug, *extra, "--cwd", str(r_b), "--store-dir", str(st_b), "--hermes-bin", str(mock_py), "-p", prompt, "--no-telemetry"], _allow_test_script=True)
                self.assertEqual(ec_b, 4)
                self.assertFalse(_session_record_path(st_b, r_b, slug).exists())

    def test_11_crlf_diff_suppression_and_ac05_prompt_file_confinement(self) -> None:
        self.assertIn("Terukirdo_Protocol_v6.1.md", hw.PERMANENT_PROTECTED_FILES)
        self.assertTrue(hw._is_permanently_protected_relpath("Terukirdo_Protocol_v6.0.md"))

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            hooks = td_p / "empty_hooks"
            hooks.mkdir()
            _init_git_repo(repo, full=False)
            (repo / "tracked.py").write_bytes("".join(f"L_{i:04d} = {i}\n" for i in range(1, 201)).encode("utf-8"))
            _git(repo, "add", "tracked.py")
            _git(repo, "commit", "-q", "-m", "tracked")

            wt = [f"L_{i:04d} = {99999 if i == 100 else i}\r\n" for i in range(1, 201)]
            (repo / "tracked.py").write_bytes("".join(wt).encode("utf-8"))
            (repo / "z_doc.md").write_text("# Doc\n", encoding="utf-8")
            (repo / "a_mod.py").write_text("X = 1\n", encoding="utf-8")
            (repo / "blob.bin").write_bytes(b"\x00\x01\x02")

            prompt = hw.build_bounded_review_prompt(repo, hooks, uncommitted=True)
            self.assertIn("L_0100 = 99999", prompt)
            self.assertNotIn("L_0001", prompt)
            self.assertLess(prompt.find("+++ b/a_mod.py"), prompt.find("+++ b/z_doc.md"))
            self.assertIn("Binary untracked file blob.bin", prompt)

            # AC-05: --prompt-file pointing outside repo or to secret denylist -> 403 / exit 4
            (repo / ".env").write_text("PORT=1\n", encoding="utf-8")
            outside_auth = td_p / ".codex" / "auth.json"
            outside_auth.parent.mkdir()
            outside_auth.write_text("{}\n", encoding="utf-8")
            for bad_pf in (repo / ".env", outside_auth):
                ec_pf, env_pf, _, _ = hw.run_hermes_worker(
                    ["exec", "--cwd", str(repo), "--store-dir", str(td_p / "store"), "--prompt-file", str(bad_pf), "--no-telemetry"],
                )
                self.assertEqual((ec_pf, env_pf["status"]), (4, 403), bad_pf)


if __name__ == "__main__":
    unittest.main()
