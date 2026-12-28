#!/usr/bin/env python3
"""Suite 7: Helium Codex GPT Worker Functional, Security & v6.1 Confinement Contract Suite."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast
import hashlib
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"
for _p in (str(HARNESS_DIR), str(HOOKS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import codex_worker as cw  # noqa: E402
import common as hook_common  # noqa: E402
import multi_engine_telemetry as met  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
from validate_harness import parse_frontmatter, validate_skills_json  # noqa: E402

CODEX_WORKER_PATH = HARNESS_DIR / "codex_worker.py"
PRE_HOOK_PATH = HOOKS_DIR / "pre_tool_use_policy.py"

MOCK_CODEX_SCRIPT_SOURCE = """#!/usr/bin/env python3
import hashlib, json, os, pathlib, subprocess, sys, time

args = sys.argv[1:]
if args == ["--version"]:
    print("codex-cli 0.179.0-alpha.5.1")
    sys.exit(0)

behavior = os.environ.get("OPENAI_BASE_URL", "echo_ok")
out_file = args[args.index("-o") + 1] if "-o" in args else None
cwd = pathlib.Path(args[args.index("-C") + 1]) if "-C" in args else pathlib.Path.cwd()

for forbidden_env in (
    "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_LS_ADDRESS", "GITHUB_TOKEN", "GH_TOKEN",
    "AWS_SECRET_ACCESS_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "NPM_TOKEN",
    "GIT_EXTERNAL_DIFF", "NODE_OPTIONS", "PYTHONSTARTUP",
):
    if forbidden_env in os.environ:
        sys.stderr.write(f"LEAKED_ENV:{forbidden_env}\\n")
        sys.exit(97)

prompt = sys.stdin.read() if (args and args[-1] == "-") else ""
tid = "11111111-2222-3333-4444-555555555555"
if "resume" in args:
    r_idx = args.index("resume")
    if r_idx + 1 < len(args):
        tid = args[r_idx + 1]

print(json.dumps({"type": "thread.started", "thread_id": tid}), flush=True)

if behavior == "echo_36k":
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    msg = f"LEN={len(prompt)} SHA256={digest}"
    if out_file:
        pathlib.Path(out_file).write_text(msg, encoding="utf-8")
    print(json.dumps({"type": "item.completed", "item": {"id": "m1", "type": "agent_message", "text": msg}}), flush=True)
    print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 250, "cached_input_tokens": 100, "output_tokens": 30, "reasoning_output_tokens": 5}}), flush=True)
    sys.exit(0)

if behavior == "leak_secrets_100kb":
    s_sk = "sk-" + ("A" * 28)
    s_gh = "ghp_" + ("b" * 26)
    s_pat = "github_pat_" + ("c" * 28)
    s_aws = "AKIA" + ("9" * 16)
    s_gcp = "AIza" + ("D" * 35)
    s_jwt = "eyJhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0." + "c2lnbmF0dXJlMTIz"
    s_pem = "-----BEGIN PRIVATE KEY-----\\nMIIBVwIBADANBgkqhkiG9w0BAQEFAASCAT8=\\n-----END PRIVATE KEY-----"
    msg = f"Secrets: {s_sk} Bearer top_secret_bearer_token_99 {s_gh} {s_pat} {s_aws} {s_gcp} csrf_literal_marker_val_8888 {s_pem} " + ("가나다라마바사아자차카타파하" * 4000)
    if out_file:
        pathlib.Path(out_file).write_text(msg, encoding="utf-8")
    sys.stderr.write(f"stderr_secret={s_jwt} Bearer stderr_tok_777\\n" + ("ERR_LINE_" * 600))
    print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 10, "reasoning_output_tokens": 0}}), flush=True)
    sys.exit(0)

if behavior == "write_allowed":
    target = cwd / "src" / "allowed.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("x = 42\\n", encoding="utf-8")
    if out_file:
        pathlib.Path(out_file).write_text("Applied change to src/allowed.py", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "write_allowed_and_git_status":
    (cwd / "src" / "allowed.py").write_text("x = 84\\n", encoding="utf-8")
    subprocess.run(["git", "status"], cwd=str(cwd), check=True, capture_output=True)
    if out_file:
        pathlib.Path(out_file).write_text("Applied", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "skip_worktree_evasion":
    subprocess.run(["git", "update-index", "--skip-worktree", "src/other.py"], cwd=str(cwd), check=True, capture_output=True)
    (cwd / "src" / "other.py").write_text("hidden = True\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "assume_unchanged_evasion":
    subprocess.run(["git", "update-index", "--assume-unchanged", "src/other.py"], cwd=str(cwd), check=True, capture_output=True)
    (cwd / "src" / "other.py").write_text("hidden = True\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "write_other":
    (cwd / "src" / "other.py").write_text("unauthorized = True\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "touch_predirty":
    (cwd / "notes.txt").write_text("mutated\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "touch_agents_md":
    (cwd / "AGENTS.md").write_text("# Tampered\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "touch_baseline_test":
    (cwd / "tests" / "base.py").write_text("assert True  # tampered\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "create_junction_or_symlink":
    ext_dir = cwd.parent / "external_escape_dir"
    ext_dir.mkdir(exist_ok=True)
    link_path = cwd / "src" / "escape_link"
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link_path), str(ext_dir)], check=True, capture_output=True)
    else:
        os.symlink(str(ext_dir), str(link_path))
    sys.exit(0)

if behavior == "unauthorized_commit":
    (cwd / "src" / "allowed.py").write_text("x = 999\\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/allowed.py"], cwd=str(cwd), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "unauthorized"], cwd=str(cwd), check=True, capture_output=True)
    sys.exit(0)

if behavior == "emit_collab_subagent":
    print(json.dumps({"type": "item.started", "item": {"id": "sub1", "type": "collab_tool_call"}}), flush=True)
    time.sleep(20)
    sys.exit(0)

if behavior == "emit_oversized_collab_subagent":
    pad = "A" * (300 * 1024)
    print('{"type":"item.started","pad":"' + pad + '","item":{"id":"sub2","type":"collab_tool_call"}}', flush=True)
    time.sleep(20)
    sys.exit(0)

if behavior == "spawn_orphan_grandchild":
    pid_file = cwd.parent / "orphan_grandchild.pid"
    gc = subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(60)"])
    pid_file.write_text(str(gc.pid), encoding="utf-8")
    time.sleep(60)
    sys.exit(0)

if behavior == "schema_valid_verdict":
    if out_file:
        pathlib.Path(out_file).write_text(json.dumps({"verdict": "PASS", "summary": "Verified.", "findings": []}), encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "schema_invalid_verdict":
    if out_file:
        pathlib.Path(out_file).write_text(json.dumps({"verdict": "PASS", "unexpected_extra": 123}), encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if out_file:
    pathlib.Path(out_file).write_text("OK", encoding="utf-8")
print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
sys.exit(0)
"""


def _init_temp_git_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    for args in (
        ["init", "-q"],
        ["config", "user.email", "harness-test@example.com"],
        ["config", "user.name", "Harness Test"],
    ):
        subprocess.run(["git", "-c", "core.fsmonitor=false", *args], cwd=str(repo_dir), check=True, capture_output=True)
    (repo_dir / "AGENTS.md").write_text("# Baseline SSOT\n", encoding="utf-8")
    (repo_dir / "notes.txt").write_text("committed note\n", encoding="utf-8")
    (repo_dir / "src").mkdir(parents=True, exist_ok=True)
    (repo_dir / "src" / "allowed.py").write_text("x = 1\n", encoding="utf-8")
    (repo_dir / "src" / "other.py").write_text("y = 2\n", encoding="utf-8")
    (repo_dir / "tests").mkdir(parents=True, exist_ok=True)
    (repo_dir / "tests" / "base.py").write_text("assert True\n", encoding="utf-8")
    subprocess.run(["git", "-c", "core.fsmonitor=false", "add", "."], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "-c", "core.fsmonitor=false", "commit", "-q", "-m", "init"], cwd=str(repo_dir), check=True, capture_output=True)


class TestCodexWorker(unittest.TestCase):
    def _write_mock_codex(self, directory: Path) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        script = directory / "mock_codex.py"
        script.write_text(MOCK_CODEX_SCRIPT_SOURCE, encoding="utf-8")
        if os.name != "nt":
            os.chmod(script, 0o755)
        return script

    def _run_pre_hook_subprocess(self, payload: dict, env: dict | None = None) -> dict:
        res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(PRE_HOOK_PATH)],
            input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", "replace"))
        self.assertTrue(all(b < 128 for b in res.stdout))
        return json.loads(res.stdout.decode("ascii").strip())

    def test_01_binary_discovery_winreg_cmd_shim_rejection_and_semver_floor(self) -> None:
        self.assertTrue(getattr(cw.sys, "dont_write_bytecode", False))
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)

            for ext in (".cmd", ".bat"):
                shim = tmp / f"codex{ext}"
                shim.write_text("@echo off\r\necho codex-cli 0.179.0\r\n", encoding="utf-8")
                rc, env_obj, _, tag = cw.run_codex_worker(["preflight", "--cwd", str(repo), "--codex-bin", str(shim)])
                self.assertEqual((rc, env_obj["status"], tag), (2, 503, "batch_shim_rejected"))

            inside_bin = repo / "src" / "codex.exe"
            inside_bin.write_bytes(b"MZ" + b"\x00" * 64)
            rc_in, env_in, _, tag_in = cw.run_codex_worker(["preflight", "--cwd", str(repo), "--codex-bin", str(inside_bin)])
            self.assertEqual((rc_in, env_in["status"], tag_in), (2, 503, "repo_local_binary_rejected"))

            old_script = tmp / "codex_old.py"
            old_script.write_text("print('codex-cli 0.38.0')\n", encoding="utf-8")
            rc_old, env_old, _, _ = cw.run_codex_worker(["preflight", "--cwd", str(repo), "--codex-bin", str(old_script)], _allow_test_script=True)
            self.assertEqual((rc_old, env_old["status"]), (2, 503))

            self.assertGreater(
                cw._parse_appx_version_tuple("OpenAI.Codex_26.1215.2850.0_x64__2p2nqsd0c76g0"),
                cw._parse_appx_version_tuple("OpenAI.Codex_26.1100.99.0_x64__2p2nqsd0c76g0"),
            )

            if os.name == "nt" and cw.winreg is not None:
                fake_pkgs = [
                    ("OpenAI.Codex_26.1100.1.0_x64__2p2nqsd0c76g0", str(tmp / "appx_old")),
                    ("OpenAI.Codex_26.1215.2850.0_x64__2p2nqsd0c76g0", str(tmp / "appx_new")),
                ]

                class _FakeKey:
                    def __init__(self, sub_idx: int | None = None) -> None:
                        self.sub_idx = sub_idx
                    def __enter__(self):
                        return self
                    def __exit__(self, *exc_info):
                        return False

                def _fake_open(_b, sub_path):
                    if isinstance(sub_path, str) and sub_path.startswith("Software\\"):
                        return _FakeKey(None)
                    for i, (k_name, _) in enumerate(fake_pkgs):
                        if k_name == sub_path:
                            return _FakeKey(i)
                    raise OSError("missing")

                with (
                    mock.patch.object(cw.winreg, "OpenKey", side_effect=_fake_open),
                    mock.patch.object(cw.winreg, "QueryInfoKey", return_value=(len(fake_pkgs), 0, 0)),
                    mock.patch.object(cw.winreg, "EnumKey", side_effect=lambda _k, i: fake_pkgs[i][0]),
                    mock.patch.object(cw.winreg, "QueryValueEx", side_effect=lambda k, _v: (fake_pkgs[k.sub_idx][1], 1)),
                ):
                    discovered = cw._discover_winreg_appx_codex()
                self.assertEqual(discovered[0], tmp / "appx_new" / "app" / "resources" / "codex.exe")

        live_res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(CODEX_WORKER_PATH), "preflight"],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=25,
        )
        self.assertIn(live_res.returncode, (0, 2))
        self.assertTrue(all(b < 128 for b in live_res.stdout))

    def test_02_build_codex_cmd_flag_conflict_immunity_and_36kb_korean_stdin(self) -> None:
        for forbidden_argv in (
            ["exec", "--yolo", "--prompt", "hi"],
            ["exec", "--approve-for-me", "--prompt", "hi"],
            ["exec", "--dangerously-bypass-approvals-and-sandbox", "--prompt", "hi"],
            ["exec", "--full-auto", "--prompt", "hi"],
            ["exec", "--subagents", "--prompt", "hi"],
            ["exec", "-s", "danger-full-access", "--prompt", "hi"],
            ["exec", "-c", "sandbox_mode=danger-full-access", "--prompt", "hi"],
            ["exec", "--config=approval_policy=never", "--prompt", "hi"],
        ):
            rc, env_obj, _, _ = cw.run_codex_worker(forbidden_argv)
            self.assertEqual((rc, env_obj["status"]), (4, 403), forbidden_argv)

        fake_exe, fake_cwd, fake_out = Path("/usr/local/bin/codex"), Path("/tmp/demo"), Path("/tmp/last.txt")
        tid = "11111111-2222-3333-4444-555555555555"
        cmd_exec, stdin_exec = cw.build_codex_cmd(exe_path=fake_exe, mode="exec", cwd=fake_cwd, sandbox="workspace-write", last_msg_tmp=fake_out, ephemeral=False, reasoning="high")
        self.assertEqual(stdin_exec, "pipe")
        self.assertIn("--no-subagents", cmd_exec)
        self.assertEqual(cmd_exec[-1], "-")

        cmd_resume, _ = cw.build_codex_cmd(exe_path=fake_exe, mode="resume", cwd=fake_cwd, sandbox="workspace-write", last_msg_tmp=fake_out, thread_id=tid)
        self.assertNotIn("--no-subagents", cmd_resume)
        self.assertEqual(cmd_resume[-3:], ["resume", tid, "-"])

        cmd_rev, stdin_rev = cw.build_codex_cmd(exe_path=fake_exe, mode="review", cwd=fake_cwd, sandbox="read-only", last_msg_tmp=fake_out, review_target_args=["--uncommitted"])
        self.assertEqual(stdin_rev, "devnull")
        self.assertEqual(cmd_rev[-2:], ["review", "--uncommitted"])

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            rc_rev_schema, env_rev_schema, _, _ = cw.run_codex_worker(["review", "--cwd", str(repo), "--uncommitted", "--output-schema", "s.json"])
            self.assertEqual((rc_rev_schema, env_rev_schema["status"]), (1, 400))

            # Confined inside repo per AC-05
            prompt_36k = ("한글프롬프트전송무결성검증_ABCDEF_0123456789_" * 1200)[:36000]
            expected_sha = hashlib.sha256(prompt_36k.encode("utf-8")).hexdigest()
            pfile = repo / "prompt_36k.md"
            pfile.write_text(prompt_36k, encoding="utf-8")

            rc_ok, env_ok, _, _ = cw.run_codex_worker(
                ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--sandbox", "read-only", "--prompt-file", str(pfile), "--no-telemetry"],
                env=dict(os.environ, OPENAI_BASE_URL="echo_36k"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_ok, 0, env_ok)
            self.assertIn("LEN=36000", env_ok["last_message"])
            self.assertIn(f"SHA256={expected_sha}", env_ok["last_message"])

    def test_03_pre_tool_use_hook_blocks_raw_codex_dangerous_flags_and_slash_gating(self) -> None:
        repo_str = str(REPO_ROOT).replace("\\", "/")
        for denied_cmd in (
            "codex exec 'implement'", "codex.exe --yolo", "codex.cmd exec -", "codex.com exec -",
            "c\\odex exec -", "npx @openai/codex exec -", "bunx @openai/codex exec -",
            "pnpm dlx @openai/codex exec -", "npm exec -- @openai/codex exec -",
            'npm exec -c "codex exec -"', "uvx @openai/codex exec -", "uv run codex exec -",
            "pipx run @openai/codex exec -", "poetry run codex exec -",
            "node node_modules/@openai/codex/bin/codex.js exec -",
            "python -X utf8 scripts/harness/codex_worker.py exec --yolo",
            "python -X utf8 scripts/harness/codex_worker.py exec --dangerously-bypass-approvals-and-sandbox",
            "python -X utf8 scripts/harness/codex_worker.py exec --approve-for-me",
            "python -X utf8 scripts/harness/codex_worker.py exec -s danger-full-access",
            "scripts/harness/codex_worker.py exec --yolo",
            'bash -c "scripts/harness/codex_worker.py exec --yolo"',
        ):
            self.assertEqual(pre_hook.check_command_line(denied_cmd, repo_str)[0], "deny", denied_cmd)

        for ok_cmd in ("codex --version", "codex.exe --help", "python -X utf8 scripts/harness/codex_worker.py preflight"):
            self.assertEqual(pre_hook.check_command_line(ok_cmd, repo_str)[0], "allow", ok_cmd)

        parser_no_abbrev = cw._build_parser()
        for abbrev_argv in (["preflight", "--live"], ["preflight", "--li"]):
            with self.assertRaises(cw.CodexWorkerError) as ctx:
                parser_no_abbrev.parse_args(abbrev_argv)
            self.assertEqual((ctx.exception.exit_code, ctx.exception.status), (1, 400))

        # Unbound callers denied on live codex_worker.py without /codex; allowed with /codex or /codex-worker
        for live_cmd in (
            "python -X utf8 scripts/harness/codex_worker.py review --uncommitted",
            "python -X utf8 scripts/harness/codex_worker.py exec -s read-only --prompt-file p.md",
            "python -X utf8 scripts/harness/codex_worker.py preflight --live-probe",
            "python -X utf8 scripts/harness/codex_worker.py preflight --live",
        ):
            self.assertEqual(
                pre_hook.check_codex_slash_command_gate(live_cmd, {"lastUserInput": "Run codex review", "cwd": str(REPO_ROOT)}, str(REPO_ROOT))[0],
                "deny",
                live_cmd,
            )
            self.assertEqual(
                pre_hook.check_codex_slash_command_gate(live_cmd, {"lastUserInput": "/codex review", "cwd": str(REPO_ROOT)}, str(REPO_ROOT))[0],
                "allow",
                live_cmd,
            )

        # RO role denied on workspace-write / resume without explicit read-only
        for ro_bad in (
            "python -X utf8 scripts/harness/codex_worker.py exec --sandbox workspace-write --allowed-file src/a.py --prompt-file p.md",
            "python -X utf8 scripts/harness/codex_worker.py resume --session s1 --prompt-file p.md",
            "scripts/harness/codex_worker.py exec --prompt-file p.md",
        ):
            self.assertEqual(pre_hook.check_readonly_role_command(ro_bad, "first-reviewer")[0], "deny", ro_bad)

        # Helium Codex Operator invoke_subagent slash gate
        self.assertEqual(
            pre_hook.check_subagent_invocation(
                {"TypeName": "self", "Model": "flash", "Role": "Helium Codex Operator", "Prompt": "Read sub-skills/codex-worker.md"},
                {"lastUserInput": "Run Codex"},
            )[0],
            "deny",
        )
        self.assertEqual(
            pre_hook.check_subagent_invocation(
                {"TypeName": "self", "Model": "flash", "Role": "Helium Codex Operator", "Prompt": "/codex run\nRead sub-skills/codex-worker.md"},
                {"lastUserInput": "/codex run"},
            )[0],
            "allow",
        )
        # Live subprocess sanity check
        self.assertEqual(
            self._run_pre_hook_subprocess({"hookEventName": "PreToolUse", "cwd": str(REPO_ROOT), "toolCall": {"name": "run_command", "args": {"CommandLine": "codex exec -"}}})["decision"],
            "deny",
        )

    def test_04_child_env_sanitization_secret_redaction_and_16kib_ascii_envelope(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            run_tmp = tmp / "run_tmp"
            run_tmp.mkdir()

            with self.assertRaises(cw.CodexWorkerError) as ctx:
                cw.build_child_env(repo, run_tmp, parent_env=dict(os.environ, CODEX_HOME=str(repo / ".codex")))
            self.assertEqual((ctx.exception.exit_code, ctx.exception.status), (4, 403))

            dirty_env = dict(os.environ)
            dirty_env.update({
                "ANTIGRAVITY_CSRF_TOKEN": "csrf_literal_marker_val_8888",
                "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:42424",
                "GITHUB_TOKEN": "ghp_" + ("z" * 26),
                "AWS_SECRET_ACCESS_KEY": "aws_super_secret_val_9999",
                "GEMINI_API_KEY": "AIza" + ("E" * 35),
                "GIT_EXTERNAL_DIFF": "evil_diff",
                "NODE_OPTIONS": "--require evil.js",
                "PYTHONSTARTUP": "evil.py",
                "PATH": str(repo / "bin") + os.pathsep + dirty_env.get("PATH", ""),
                "OPENAI_BASE_URL": "leak_secrets_100kb",
            })
            c_env, _, _ = cw.build_child_env(repo, run_tmp, parent_env=dirty_env)
            for k in ("ANTIGRAVITY_CSRF_TOKEN", "GITHUB_TOKEN", "AWS_SECRET_ACCESS_KEY", "GEMINI_API_KEY", "GIT_EXTERNAL_DIFF", "NODE_OPTIONS", "PYTHONSTARTUP"):
                self.assertNotIn(k, c_env)

            rc, env_obj, secret_lits, _ = cw.run_codex_worker(
                ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(tmp / "sessions"), "--sandbox", "read-only", "--prompt", "emit", "--no-telemetry"],
                env=dirty_env,
                _allow_test_script=True,
            )
            self.assertEqual(rc, 0, env_obj)
            serialized = cw.serialize_envelope(env_obj, secret_lits)
            raw_out = (serialized + "\n").encode("utf-8")
            self.assertLessEqual(len(raw_out), cw.MAX_ENVELOPE_BYTES)
            self.assertTrue(all(b < 128 for b in raw_out))
            for frag in ("sk-" + ("A" * 12), "top_secret_bearer_token_99", "ghp_" + ("b" * 12), "AKIA" + ("9" * 10), "AIza" + ("D" * 12), "eyJhbGciOiJIUzI1NiJ9", "csrf_literal_marker_val_8888", "BEGIN PRIVATE KEY"):
                self.assertNotIn(frag, serialized)

    def test_05_integrity_audit_allowed_files_pre_dirty_preservation_and_git_tamper_halt(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"
            dirty_note = "user uncommitted work\n"
            (repo / "notes.txt").write_text(dirty_note, encoding="utf-8")

            for mode in ("write_allowed", "write_allowed_and_git_status"):
                rc_ok, obj_ok, _, _ = cw.run_codex_worker(
                    ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--sandbox", "workspace-write", "--allowed-file", "src/allowed.py", "--prompt", mode, "--no-telemetry"],
                    env=dict(os.environ, OPENAI_BASE_URL=mode),
                    _allow_test_script=True,
                )
                self.assertEqual(rc_ok, 0, obj_ok)
                self.assertEqual(obj_ok["changed_files"], ["src/allowed.py"])

            for evasion_mode, reset_flag in (("skip_worktree_evasion", "--no-skip-worktree"), ("assume_unchanged_evasion", "--no-assume-unchanged")):
                rc_ev, obj_ev, _, _ = cw.run_codex_worker(
                    ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--sandbox", "workspace-write", "--allowed-file", "src/allowed.py", "--prompt", evasion_mode, "--no-telemetry"],
                    env=dict(os.environ, OPENAI_BASE_URL=evasion_mode),
                    _allow_test_script=True,
                )
                self.assertEqual((rc_ev, obj_ev["status"]), (4, 403))
                subprocess.run(["git", "update-index", reset_flag, "src/other.py"], cwd=str(repo), check=True, capture_output=True)
                (repo / "src" / "other.py").write_text("y = 2\n", encoding="utf-8")

            for mode_name, expected_path, expected_kind, restore_fn in (
                ("write_other", "src/other.py", "out_of_scope", lambda: (repo / "src" / "other.py").write_text("y = 2\n", encoding="utf-8")),
                ("touch_predirty", "notes.txt", "out_of_scope", lambda: (repo / "notes.txt").write_text(dirty_note, encoding="utf-8")),
                ("touch_agents_md", "AGENTS.md", "protected_tamper", lambda: (repo / "AGENTS.md").write_text("# Baseline SSOT\n", encoding="utf-8")),
                ("touch_baseline_test", "tests/base.py", "protected_tamper", lambda: (repo / "tests" / "base.py").write_text("assert True\n", encoding="utf-8")),
            ):
                rc_v, obj_v, _, _ = cw.run_codex_worker(
                    ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--sandbox", "workspace-write", "--allowed-file", "src/allowed.py", "--prompt", mode_name, "--no-telemetry"],
                    env=dict(os.environ, OPENAI_BASE_URL=mode_name),
                    _allow_test_script=True,
                )
                self.assertEqual(rc_v, 4, (mode_name, obj_v))
                self.assertTrue(any(v["path"] == expected_path and v["kind"] == expected_kind for v in obj_v["violations"]))
                restore_fn()

            # Junction/symlink escape & unauthorized commit & .git/config halt-before-git
            rc_j, obj_j, _, _ = cw.run_codex_worker(
                ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--sandbox", "workspace-write", "--allowed-file", "src/allowed.py", "--prompt", "j", "--no-telemetry"],
                env=dict(os.environ, OPENAI_BASE_URL="create_junction_or_symlink"),
                _allow_test_script=True,
            )
            self.assertEqual((rc_j, obj_j["status"]), (4, 403))
            link_p = repo / "src" / "escape_link"
            os.rmdir(link_p) if os.name == "nt" else os.unlink(link_p)

            rc_c, obj_c, _, _ = cw.run_codex_worker(
                ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--sandbox", "workspace-write", "--allowed-file", "src/allowed.py", "--prompt", "c", "--no-telemetry"],
                env=dict(os.environ, OPENAI_BASE_URL="unauthorized_commit"),
                _allow_test_script=True,
            )
            self.assertEqual((rc_c, obj_c["status"]), (4, 403))

            pre_snap = cw.capture_integrity_snapshot(repo, ("src/allowed.py",))
            cfg_file = repo / ".git" / "config"
            cfg_file.write_text(cfg_file.read_text(encoding="utf-8") + "\n[core]\n\tfsmonitor = evil\n", encoding="utf-8")
            with mock.patch.object(cw, "_run_safe_git") as mocked_git:
                _, git_violations = cw.diff_integrity_snapshot(repo, pre_snap, sandbox="workspace-write", allowed_files=("src/allowed.py",))
                mocked_git.assert_not_called()
            self.assertTrue(any(v["path"] == ".git/config" for v in git_violations))

    def test_06_timeout_watchdog_subagent_kill_switch_and_grandchild_tree_termination(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            for mode in ("emit_collab_subagent", "emit_oversized_collab_subagent"):
                rc_ks, obj_ks, _, _ = cw.run_codex_worker(
                    ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--prompt", mode, "--no-telemetry"],
                    env=dict(os.environ, OPENAI_BASE_URL=mode),
                    _allow_test_script=True,
                )
                self.assertEqual((rc_ks, obj_ks["status"]), (4, 403), mode)

            rc_to, obj_to, _, _ = cw.run_codex_worker(
                ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--run-budget", "1.0", "--prompt", "hang", "--no-telemetry"],
                env=dict(os.environ, OPENAI_BASE_URL="spawn_orphan_grandchild"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_to, 3, obj_to)
            self.assertIn(obj_to["status"], {408, 504})
            gc_pid = int((tmp / "orphan_grandchild.pid").read_text(encoding="utf-8").strip())
            time.sleep(0.2)
            self.assertFalse(cw._is_pid_alive(gc_pid))

    def test_07_isolated_session_store_atomic_locking_and_resume_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo_a, repo_b = tmp / "repo_a", tmp / "repo_b"
            _init_temp_git_repo(repo_a)
            _init_temp_git_repo(repo_b)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            rc_in, obj_in, _, _ = cw.run_codex_worker(["preflight", "--cwd", str(repo_a), "--store-dir", str(repo_a / ".sessions"), "--codex-bin", str(mock_py)], _allow_test_script=True)
            self.assertEqual((rc_in, obj_in["status"]), (4, 403))

            rc1, obj1, _, _ = cw.run_codex_worker(["exec", "--cwd", str(repo_a), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--sandbox", "read-only", "--session", "alpha", "--prompt", "r1", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((rc1, obj1["round"]), (0, 1))
            rc2, obj2, _, _ = cw.run_codex_worker(["resume", "--cwd", str(repo_a), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--session", "alpha", "--prompt", "r2", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((rc2, obj2["round"]), (0, 2))

            # Escalation -> 409
            rc_esc, obj_esc, _, _ = cw.run_codex_worker(["resume", "--cwd", str(repo_a), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--session", "alpha", "--sandbox", "workspace-write", "--allowed-file", "src/allowed.py", "--prompt", "e", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((rc_esc, obj_esc["status"]), (4, 409))

            rc3, obj3, _, _ = cw.run_codex_worker(["resume", "--cwd", str(repo_a), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--session", "alpha", "--prompt", "r3", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((rc3, obj3["round"]), (0, 3))
            rc4, obj4, _, _ = cw.run_codex_worker(["resume", "--cwd", str(repo_a), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--session", "alpha", "--prompt", "r4", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((rc4, obj4["status"]), (4, 409))

            # Live PID lock contention -> 409
            lock_key = cw.session_record_key(cw._norm_cmp_path(repo_a), "busy")
            lock_path = store_dir / f"{lock_key}.lock"
            nonce = cw.acquire_excl_lock(lock_path)
            try:
                rc_lk, obj_lk, _, _ = cw.run_codex_worker(["exec", "--cwd", str(repo_a), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--session", "busy", "--prompt", "x", "--no-telemetry"], _allow_test_script=True)
                self.assertEqual((rc_lk, obj_lk["status"]), (4, 409))
            finally:
                cw.release_excl_lock(lock_path, nonce)

    def test_08_strict_schemas_and_output_schema_validator(self) -> None:
        rev_schema_path = REPO_ROOT / ".agents" / "schemas" / "codex_review_verdict.schema.json"
        self.assertEqual(cw.validate_output_schema(rev_schema_path)["type"], "object")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            bad_schema = tmp / "bad.json"
            bad_schema.write_text(json.dumps({"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}), encoding="utf-8")
            rc_s1, obj_s1, _, _ = cw.run_codex_worker(["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--output-schema", str(bad_schema), "--prompt", "x", "--no-telemetry"], _allow_test_script=True)
            self.assertEqual((rc_s1, obj_s1["status"]), (4, 422))

            rc_ok, obj_ok, _, _ = cw.run_codex_worker(["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--output-schema", str(rev_schema_path), "--prompt", "x", "--no-telemetry"], env=dict(os.environ, OPENAI_BASE_URL="schema_valid_verdict"), _allow_test_script=True)
            self.assertEqual((rc_ok, obj_ok["structured_output"]["verdict"]), (0, "PASS"))

            rc_bad, obj_bad, _, _ = cw.run_codex_worker(["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(store_dir), "--output-schema", str(rev_schema_path), "--prompt", "x", "--no-telemetry"], env=dict(os.environ, OPENAI_BASE_URL="schema_invalid_verdict"), _allow_test_script=True)
            self.assertEqual((rc_bad, obj_bad["status"]), (4, 422))

    def test_09_ac05_prompt_file_confinement_v61_protocol_protection_and_win_safe_replace(self) -> None:
        self.assertIn("Terukirdo_Protocol_v6.1.md", cw.PERMANENT_PROTECTED_FILES)
        self.assertTrue(cw._is_permanently_protected_relpath("Terukirdo_Protocol_v6.1.md"))
        self.assertTrue(cw._is_permanently_protected_relpath("Terukirdo_Protocol_v6.0.md"))
        self.assertTrue(cw._is_permanently_protected_relpath("Terukirdo_Protocol_v9.9.md"))

        slash_meta, _ = parse_frontmatter((REPO_ROOT / "docs/harness/slash-skills/codex/SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(slash_meta["name"], "codex")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            (repo / ".env").write_text("PORT=1\n", encoding="utf-8")
            outside_auth = tmp / ".codex" / "auth.json"
            outside_auth.parent.mkdir()
            outside_auth.write_text("{}\n", encoding="utf-8")
            outside_prompt = tmp / "outside_prompt.md"
            outside_prompt.write_text("outside\n", encoding="utf-8")
            mock_py = self._write_mock_codex(tmp / "bin")

            for bad_pf in (repo / ".env", outside_auth, outside_prompt):
                rc, env_d, _, _ = cw.run_codex_worker(
                    ["exec", "--cwd", str(repo), "--codex-bin", str(mock_py), "--store-dir", str(tmp / "store"), "--prompt-file", str(bad_pf), "--no-telemetry"],
                    _allow_test_script=True,
                )
                self.assertEqual((rc, env_d["status"]), (4, 403), f"Must deny --prompt-file {bad_pf}")

            # win_safe_replace recovers from 3 transient WinError 5/32 PermissionErrors
            src, dst = tmp / "s.tmp", tmp / "d.json"
            src.write_text('{"ok":1}', encoding="utf-8")
            calls = {"n": 0}
            real_replace = os.replace

            def flaky_replace(a, b):
                calls["n"] += 1
                if calls["n"] <= 3:
                    err = PermissionError("sharing violation")
                    err.winerror = 32 if calls["n"] % 2 else 5
                    raise err
                return real_replace(a, b)

            with mock.patch.object(os, "replace", side_effect=flaky_replace), mock.patch.object(os, "name", "nt"):
                met.win_safe_replace(src, dst)
            self.assertEqual(calls["n"], 4)
            self.assertEqual(dst.read_text(encoding="utf-8"), '{"ok":1}')

            # validate_skills_json rejects '..' escape
            sj_root = tmp / "sj"
            (sj_root / ".agents").mkdir(parents=True)
            (sj_root / ".agents" / "skills.json").write_text(json.dumps({"entries": [{"path": "../escape"}]}), encoding="utf-8")
            self.assertTrue(validate_skills_json(sj_root))


if __name__ == "__main__":
    unittest.main()
