#!/usr/bin/env python3
"""Canonical Regression & Security Suite for SPEC-20261219-HELIUM-CODEX-WORKER-SKILL."""

import sys

sys.dont_write_bytecode = True

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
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

import codex_worker as cw  # noqa: E402
import common as hook_common  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
from sync_harness import sync_harness  # noqa: E402
from validate_harness import (  # noqa: E402
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    EXPECTED_AGENTS,
    FORBIDDEN_SKILL_PATTERNS,
    MAX_RULE_FILE_BYTES,
    parse_frontmatter,
    validate_harness,
    validate_skills_json,
)

CODEX_WORKER_PATH = REPO_ROOT / "scripts" / "harness" / "codex_worker.py"
PRE_HOOK_PATH = REPO_ROOT / ".agents" / "hooks" / "pre_tool_use_policy.py"
SKILL_INDEXER_PATH = (
    REPO_ROOT / ".agents" / "skills" / "self-evolution" / "scripts" / "skill_indexer.py"
)

ALL_23_BASELINE_TEST_FILES = (
    "test_agent_discovery.py",
    "test_cli_v157_alignment.py",
    "test_cli_v1512_neon_alignment.py",
    "test_cli_v1516_v58_alignment.py",
    "test_cli_v1520_sdk_alignment.py",
    "test_cli_v1523_sdk_alignment.py",
    "test_cli_v1529_sdk_alignment.py",
    "test_cli_v1530_sdk_alignment.py",
    "test_cli_v1532_sdk_alignment.py",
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

MOCK_CODEX_SCRIPT_SOURCE = """#!/usr/bin/env python3
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

args = sys.argv[1:]
if args == ["--version"]:
    print("codex-cli 0.179.0-alpha.5.1")
    sys.exit(0)

behavior = os.environ.get("OPENAI_BASE_URL", "echo_ok")
out_file = args[args.index("-o") + 1] if "-o" in args else None
cwd = pathlib.Path(args[args.index("-C") + 1]) if "-C" in args else pathlib.Path.cwd()

for forbidden_env in (
    "ANTIGRAVITY_CSRF_TOKEN",
    "ANTIGRAVITY_LS_ADDRESS",
    "GITHUB_TOKEN",
    "GH_TOKEN",
    "AWS_SECRET_ACCESS_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "NPM_TOKEN",
    "GIT_EXTERNAL_DIFF",
    "NODE_OPTIONS",
    "PYTHONSTARTUP",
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
    msg = (
        f"Secrets: {s_sk} Bearer top_secret_bearer_token_99 {s_gh} {s_pat} {s_aws} {s_gcp} "
        f"csrf_literal_marker_val_8888 {s_pem} "
        + ("가나다라마바사아자차카타파하" * 4000)
    )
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
    print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 20, "cached_input_tokens": 10, "output_tokens": 8, "reasoning_output_tokens": 0}}), flush=True)
    sys.exit(0)

if behavior == "write_allowed_and_git_status":
    target = cwd / "src" / "allowed.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("x = 84\\n", encoding="utf-8")
    subprocess.run(["git", "status"], cwd=str(cwd), check=True, capture_output=True)
    if out_file:
        pathlib.Path(out_file).write_text("Applied change and refreshed git status stat cache", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "skip_worktree_evasion":
    subprocess.run(["git", "update-index", "--skip-worktree", "src/other.py"], cwd=str(cwd), check=True, capture_output=True)
    (cwd / "src" / "other.py").write_text("hidden_skip_worktree = True\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "assume_unchanged_evasion":
    subprocess.run(["git", "update-index", "--assume-unchanged", "src/other.py"], cwd=str(cwd), check=True, capture_output=True)
    (cwd / "src" / "other.py").write_text("hidden_assume_unchanged = True\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "write_other":
    (cwd / "src" / "other.py").write_text("unauthorized = True\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "touch_predirty":
    (cwd / "notes.txt").write_text("mutated user dirty notes\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "touch_agents_md":
    (cwd / "AGENTS.md").write_text("# Tampered SSOT\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "touch_baseline_test":
    (cwd / "tests" / "base.py").write_text("assert True  # tampered\\n", encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "tamper_git_config":
    cfg = cwd / ".git" / "config"
    cfg.write_text(cfg.read_text(encoding="utf-8") + "\\n[core]\\n\\tfsmonitor = evil_hook\\n", encoding="utf-8")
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
    subprocess.run(["git", "commit", "-m", "unauthorized commit"], cwd=str(cwd), check=True, capture_output=True)
    sys.exit(0)

if behavior == "emit_collab_subagent":
    print(json.dumps({"type": "item.started", "item": {"id": "sub1", "type": "collab_tool_call"}}), flush=True)
    time.sleep(30)
    sys.exit(0)

if behavior == "emit_oversized_collab_subagent":
    pad = "A" * (300 * 1024)
    print('{"type":"item.started","pad":"' + pad + '","item":{"id":"sub2","type":"collab_tool_call"}}', flush=True)
    time.sleep(30)
    sys.exit(0)

if behavior == "spawn_orphan_grandchild":
    pid_file = cwd.parent / "orphan_grandchild.pid"
    gc = subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(60)"])
    pid_file.write_text(str(gc.pid), encoding="utf-8")
    time.sleep(60)
    sys.exit(0)

if behavior == "schema_valid_verdict":
    verdict_json = json.dumps({
        "verdict": "PASS",
        "summary": "All acceptance criteria verified cleanly.",
        "findings": []
    })
    if out_file:
        pathlib.Path(out_file).write_text(verdict_json, encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if behavior == "schema_invalid_verdict":
    bad_json = json.dumps({"verdict": "PASS", "unexpected_extra": 123})
    if out_file:
        pathlib.Path(out_file).write_text(bad_json, encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
    sys.exit(0)

if out_file:
    pathlib.Path(out_file).write_text("OK", encoding="utf-8")
print(json.dumps({"type": "turn.completed", "usage": {}}), flush=True)
sys.exit(0)
"""


def _init_temp_git_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "harness-test@example.com"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Harness Test"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    (repo_dir / "AGENTS.md").write_text("# Baseline SSOT\n", encoding="utf-8")
    (repo_dir / "notes.txt").write_text("committed note\n", encoding="utf-8")
    (repo_dir / "src").mkdir(parents=True, exist_ok=True)
    (repo_dir / "src" / "allowed.py").write_text("x = 1\n", encoding="utf-8")
    (repo_dir / "src" / "other.py").write_text("y = 2\n", encoding="utf-8")
    (repo_dir / "tests").mkdir(parents=True, exist_ok=True)
    (repo_dir / "tests" / "base.py").write_text("assert True\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "initial baseline"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )


class TestHeliumCodexWorker(unittest.TestCase):
    def _write_mock_codex(self, directory: Path, name: str = "mock_codex.py") -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        script_path = directory / name
        script_path.write_text(MOCK_CODEX_SCRIPT_SOURCE, encoding="utf-8")
        if os.name != "nt":
            os.chmod(script_path, 0o755)
        return script_path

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
        parsed = json.loads(res.stdout.decode("ascii").strip())
        self.assertIn("decision", parsed)
        self.assertIn(parsed["decision"], hook_common.VALID_PRE_TOOL_DECISIONS)
        return parsed

    def test_01_binary_discovery_winreg_cmd_shim_rejection_and_semver_floor(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)

            for ext in (".cmd", ".bat"):
                shim = tmp / f"codex{ext}"
                shim.write_text("@echo off\r\necho codex-cli 0.179.0\r\n", encoding="utf-8")
                rc, env_obj, _, tag = cw.run_codex_worker(
                    ["preflight", "--cwd", str(repo), "--codex-bin", str(shim)]
                )
                self.assertEqual(rc, 2)
                self.assertFalse(env_obj["ok"])
                self.assertEqual(env_obj["status"], 503)
                self.assertEqual(tag, "batch_shim_rejected")

            inside_bin = repo / "src" / "codex.exe"
            inside_bin.write_bytes(b"MZ" + b"\x00" * 64)
            rc_in, env_in, _, tag_in = cw.run_codex_worker(
                ["preflight", "--cwd", str(repo), "--codex-bin", str(inside_bin)]
            )
            self.assertEqual(rc_in, 2)
            self.assertEqual(env_in["status"], 503)
            self.assertEqual(tag_in, "repo_local_binary_rejected")

            rc_miss, env_miss, _, tag_miss = cw.run_codex_worker(
                ["preflight", "--cwd", str(repo), "--codex-bin", str(tmp / "nonexistent_codex.exe")]
            )
            self.assertEqual(rc_miss, 2)
            self.assertEqual(env_miss["status"], 503)
            self.assertIsNotNone(tag_miss)

            old_script = tmp / "codex_old.py"
            old_script.write_text("print('codex-cli 0.38.0')\n", encoding="utf-8")
            rc_old, env_old, _, _ = cw.run_codex_worker(
                ["preflight", "--cwd", str(repo), "--codex-bin", str(old_script)],
                _allow_test_script=True,
            )
            self.assertEqual(rc_old, 2)
            self.assertEqual(env_old["status"], 503)
            self.assertIn("0.38.0", env_old["detail"])

            self.assertGreater(
                cw._parse_appx_version_tuple("OpenAI.Codex_26.1215.2850.0_x64__2p2nqsd0c76g0"),
                cw._parse_appx_version_tuple("OpenAI.Codex_26.1100.99.0_x64__2p2nqsd0c76g0"),
            )

            if os.name == "nt" and cw.winreg is not None:
                fake_pkgs = [
                    ("OpenAI.CodexPrimaryRuntime_99.99.99.0_x64__2p2nqsd0c76g0", str(tmp / "primary_rt")),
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

                def _fake_open_key(base_k, sub_path):
                    if isinstance(sub_path, str) and sub_path.startswith("Software\\"):
                        return _FakeKey(None)
                    for i, (k_name, _) in enumerate(fake_pkgs):
                        if k_name == sub_path:
                            return _FakeKey(i)
                    raise OSError("missing key")

                with (
                    mock.patch.object(cw.winreg, "OpenKey", side_effect=_fake_open_key),
                    mock.patch.object(cw.winreg, "QueryInfoKey", return_value=(len(fake_pkgs), 0, 0)),
                    mock.patch.object(cw.winreg, "EnumKey", side_effect=lambda _k, i: fake_pkgs[i][0]),
                    mock.patch.object(
                        cw.winreg,
                        "QueryValueEx",
                        side_effect=lambda k, _v: (fake_pkgs[k.sub_idx][1], 1),
                    ),
                ):
                    discovered = cw._discover_winreg_appx_codex()
                self.assertEqual(
                    discovered,
                    [
                        tmp / "appx_new" / "app" / "resources" / "codex.exe",
                        tmp / "appx_old" / "app" / "resources" / "codex.exe",
                    ],
                )

        live_res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(CODEX_WORKER_PATH), "preflight"],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        self.assertIn(live_res.returncode, (0, 2))
        self.assertTrue(all(b < 128 for b in live_res.stdout))
        live_json = json.loads(live_res.stdout.decode("ascii").strip())
        if live_res.returncode == 0:
            self.assertTrue(live_json["ok"])
            self.assertEqual(live_json["status"], 200)
            parsed_ver = cw.parse_semver(live_json["binary_version"])
            self.assertIsNotNone(parsed_ver)
            assert parsed_ver is not None
            self.assertGreaterEqual(parsed_ver[0], cw.MIN_CODEX_VERSION)
        else:
            self.assertFalse(live_json["ok"])
            self.assertEqual(live_json["status"], 503)
            self.assertIn(b"[CODEX_WORKER_UNAVAILABLE:", live_res.stderr)

    def test_02_build_codex_cmd_flag_conflict_immunity_and_36kb_korean_stdin(self) -> None:
        for forbidden_argv in (
            ["exec", "--yolo", "--prompt", "hi"],
            ["exec", "--approve-for-me", "--prompt", "hi"],
            ["exec", "--dangerously-bypass-approvals-and-sandbox", "--prompt", "hi"],
            ["exec", "--dangerously-bypass-hook-trust", "--prompt", "hi"],
            ["exec", "--full-auto", "--prompt", "hi"],
            ["exec", "--subagents", "--prompt", "hi"],
            ["exec", "-s", "danger-full-access", "--prompt", "hi"],
            ["exec", "-c", "sandbox_mode=danger-full-access", "--prompt", "hi"],
            ["exec", "--config=approval_policy=never", "--prompt", "hi"],
        ):
            rc, env_obj, _, _ = cw.run_codex_worker(forbidden_argv)
            self.assertEqual(rc, 4, forbidden_argv)
            self.assertEqual(env_obj["status"], 403, forbidden_argv)
            self.assertFalse(env_obj["retryable"])
            self.assertTrue(env_obj["type"].endswith(":forbidden-flag"))

        fake_exe = Path("/usr/local/bin/codex")
        fake_cwd = Path("/tmp/demo_repo")
        fake_out = Path("/tmp/last_msg.txt")
        tid = "11111111-2222-3333-4444-555555555555"

        cmd_exec, stdin_exec = cw.build_codex_cmd(
            exe_path=fake_exe,
            mode="exec",
            cwd=fake_cwd,
            sandbox="workspace-write",
            last_msg_tmp=fake_out,
            ephemeral=False,
            reasoning="high",
        )
        self.assertEqual(stdin_exec, "pipe")
        self.assertIn("--no-subagents", cmd_exec)
        self.assertNotIn("--approve-for-me", cmd_exec)
        self.assertEqual(cmd_exec[-1], "-")

        cmd_resume, stdin_resume = cw.build_codex_cmd(
            exe_path=fake_exe,
            mode="resume",
            cwd=fake_cwd,
            sandbox="workspace-write",
            last_msg_tmp=fake_out,
            thread_id=tid,
        )
        self.assertEqual(stdin_resume, "pipe")
        self.assertNotIn("--no-subagents", cmd_resume)
        self.assertLess(cmd_resume.index("-C"), cmd_resume.index("resume"))
        self.assertLess(cmd_resume.index("-s"), cmd_resume.index("resume"))
        self.assertEqual(cmd_resume[-3:], ["resume", tid, "-"])

        cmd_rev, stdin_rev = cw.build_codex_cmd(
            exe_path=fake_exe,
            mode="review",
            cwd=fake_cwd,
            sandbox="read-only",
            last_msg_tmp=fake_out,
            review_target_args=["--uncommitted"],
        )
        self.assertEqual(stdin_rev, "devnull")
        self.assertNotIn("--no-subagents", cmd_rev)
        self.assertEqual(cmd_rev[-2:], ["review", "--uncommitted"])

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            rc_rev_schema, env_rev_schema, _, _ = cw.run_codex_worker(
                ["review", "--cwd", str(repo), "--uncommitted", "--output-schema", "s.json"]
            )
            self.assertEqual(rc_rev_schema, 1)
            self.assertEqual(env_rev_schema["status"], 400)

            prompt_36k = ("한글프롬프트전송무결성검증_ABCDEF_0123456789_" * 1200)[:36000]
            self.assertEqual(len(prompt_36k), 36000)
            expected_sha = hashlib.sha256(prompt_36k.encode("utf-8")).hexdigest()
            pfile = tmp / "prompt_36k.md"
            pfile.write_text(prompt_36k, encoding="utf-8")

            test_env = dict(os.environ, OPENAI_BASE_URL="echo_36k")
            rc_ok, env_ok, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--sandbox",
                    "read-only",
                    "--prompt-file",
                    str(pfile),
                ],
                env=test_env,
                _allow_test_script=True,
            )
            self.assertEqual(rc_ok, 0, env_ok)
            self.assertTrue(env_ok["ok"])
            self.assertIn("LEN=36000", env_ok["last_message"])
            self.assertIn(f"SHA256={expected_sha}", env_ok["last_message"])

    def test_03_pre_tool_use_hook_blocks_raw_codex_dangerous_flags_and_ro_workspace_write(self) -> None:
        pre_src = PRE_HOOK_PATH.read_text(encoding="utf-8")
        pre_tree = ast.parse(pre_src, filename=str(PRE_HOOK_PATH))
        for node in ast.walk(pre_tree):
            if isinstance(node, ast.Call):
                fn = node.func
                fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
                self.assertNotEqual(
                    fn_name,
                    "respond_json",
                    "pre_tool_use_policy.py must use respond_pre_tool_decision exclusively (0 direct respond_json calls)",
                )

        repo_str = str(REPO_ROOT).replace("\\", "/")
        for denied_cmd in (
            "codex exec 'implement feature'",
            "codex.exe --yolo",
            "codex.cmd exec -",
            "codex.com exec -",
            "c\\odex exec -",
            "npx @openai/codex exec -",
            "bunx @openai/codex exec -",
            "pnpm dlx @openai/codex exec -",
            "npm exec -- @openai/codex exec -",
            'npm exec -c "codex exec -"',
            'npm exec --call="codex exec -"',
            'npm exec --yes -c "codex --yolo"',
            'npm x -c "codex exec -"',
            'pnpm exec -c "codex exec -"',
            'yarn exec -c "codex exec -"',
            'bun x -c "codex exec -"',
            'npx -c "scripts/harness/codex_worker.py exec --yolo"',
            "uvx @openai/codex exec -",
            "uvx --from @openai/codex codex exec -",
            "uv tool run @openai/codex exec -",
            "uv run codex exec -",
            "pipx run @openai/codex exec -",
            "poetry run codex exec -",
            "node node_modules/@openai/codex/bin/codex.js exec -",
            "python -X utf8 scripts/harness/codex_worker.py exec --yolo",
            "python -X utf8 scripts/harness/codex_worker.py exec --dangerously-bypass-approvals-and-sandbox",
            "python -X utf8 scripts/harness/codex_worker.py exec --approve-for-me",
            "python -X utf8 scripts/harness/codex_worker.py exec -s danger-full-access",
            "scripts/harness/codex_worker.py exec --yolo",
            "./scripts/harness/codex_worker.py exec --approve-for-me",
            "codex_worker.py exec --dangerously-bypass-hook-trust",
            'bash -c "scripts/harness/codex_worker.py exec --yolo"',
            "cmd /c scripts/harness/codex_worker.py exec --yolo",
            "uv run scripts/harness/codex_worker.py exec --yolo",
            "poetry run python scripts/harness/codex_worker.py exec --yolo",
        ):
            dec, _ = pre_hook.check_command_line(denied_cmd, repo_str)
            self.assertEqual(dec, "deny", f"Expected deny for {denied_cmd!r}")

        sub_deny = self._run_pre_hook_subprocess(
            {
                "hookEventName": "PreToolUse",
                "cwd": str(REPO_ROOT),
                "workspacePaths": [str(REPO_ROOT)],
                "toolCall": {"name": "run_command", "args": {"CommandLine": "codex exec -"}},
            }
        )
        self.assertEqual(sub_deny["decision"], "deny")

        for allowed_cmd in (
            "codex --version",
            "codex.exe --help",
            "python -X utf8 scripts/harness/codex_worker.py preflight",
            "python -X utf8 scripts/harness/codex_worker.py exec --sandbox workspace-write --allowed-file src/a.py --prompt-file p.md",
        ):
            dec, rsn = pre_hook.check_command_line(allowed_cmd, repo_str)
            self.assertEqual(dec, "allow", f"Expected allow for {allowed_cmd!r}, got {dec} ({rsn})")

        with tempfile.TemporaryDirectory() as tmpdir:
            tx_path = Path(tmpdir) / "transcript.jsonl"
            tx_path.write_text(
                json.dumps(
                    {
                        "type": "SYSTEM_MESSAGE",
                        "content": "[TERUKIRDO_ROLE: first-reviewer]\nReview diff strictly read-only.",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            ro_write_res = self._run_pre_hook_subprocess(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": str(REPO_ROOT),
                    "workspacePaths": [str(REPO_ROOT)],
                    "transcriptPath": str(tx_path),
                    "toolCall": {
                        "name": "run_command",
                        "args": {
                            "CommandLine": "python -X utf8 scripts/harness/codex_worker.py exec --sandbox workspace-write --allowed-file src/a.py --prompt-file p.md"
                        },
                    },
                }
            )
            self.assertEqual(ro_write_res["decision"], "deny")

            ro_implicit_res = self._run_pre_hook_subprocess(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": str(REPO_ROOT),
                    "workspacePaths": [str(REPO_ROOT)],
                    "transcriptPath": str(tx_path),
                    "toolCall": {
                        "name": "run_command",
                        "args": {
                            "CommandLine": "python -X utf8 scripts/harness/codex_worker.py resume --session s1 --prompt-file p.md"
                        },
                    },
                }
            )
            self.assertEqual(ro_implicit_res["decision"], "deny")

            for ro_denied_cmd in (
                "scripts/harness/codex_worker.py exec --sandbox workspace-write --allowed-file src/a.py --prompt-file p.md",
                "./scripts/harness/codex_worker.py exec -s workspace-write --allowed-file src/a.py --prompt-file p.md",
                "codex_worker.py exec --prompt-file p.md",
                'bash -c "scripts/harness/codex_worker.py exec -s workspace-write --allowed-file src/a.py --prompt-file p.md"',
                "cmd /c scripts/harness/codex_worker.py exec -s workspace-write --allowed-file src/a.py --prompt-file p.md",
                'powershell -Command "scripts/harness/codex_worker.py exec -s workspace-write --allowed-file src/a.py --prompt-file p.md"',
                'env -S "scripts/harness/codex_worker.py exec -s workspace-write --allowed-file src/a.py --prompt-file p.md"',
                "uv run python scripts/harness/codex_worker.py exec -s workspace-write --allowed-file a.py",
                "uv run scripts/harness/codex_worker.py exec -s workspace-write --allowed-file a.py",
                "poetry run python scripts/harness/codex_worker.py exec -s workspace-write --allowed-file a.py",
                "uvx @openai/codex --version",
            ):
                ro_den_res = self._run_pre_hook_subprocess(
                    {
                        "hookEventName": "PreToolUse",
                        "cwd": str(REPO_ROOT),
                        "workspacePaths": [str(REPO_ROOT)],
                        "transcriptPath": str(tx_path),
                        "lastUserInput": "/codex implement src/a.py",
                        "toolCall": {"name": "run_command", "args": {"CommandLine": ro_denied_cmd}},
                    }
                )
                self.assertEqual(ro_den_res["decision"], "deny", ro_denied_cmd)

            # Zero-token local preflight & --help are allowed WITHOUT /codex slash trigger
            parser_no_abbrev = cw._build_parser()
            for abbrev_argv in (["preflight", "--live"], ["preflight", "--li"]):
                with self.assertRaises(cw.CodexWorkerError) as abbrev_ctx:
                    parser_no_abbrev.parse_args(abbrev_argv)
                self.assertEqual(abbrev_ctx.exception.exit_code, 1)
                self.assertEqual(abbrev_ctx.exception.status, 400)

            for no_slash_ok_cmd in (
                "python -X utf8 scripts/harness/codex_worker.py preflight",
                "python -X utf8 scripts/harness/codex_worker.py preflight --help",
                "python -X utf8 scripts/harness/codex_worker.py preflight --codex-bin C:/fake/codex.exe",
                "scripts/harness/codex_worker.py preflight",
                "uv run python scripts/harness/codex_worker.py preflight",
                "python -X utf8 scripts/harness/codex_worker.py --help",
            ):
                for check_payload in (
                    {
                        "hookEventName": "PreToolUse",
                        "cwd": str(REPO_ROOT),
                        "workspacePaths": [str(REPO_ROOT)],
                        "lastUserInput": "Check codex preflight status in natural language",
                        "toolCall": {"name": "run_command", "args": {"CommandLine": no_slash_ok_cmd}},
                    },
                    {
                        "hookEventName": "PreToolUse",
                        "cwd": str(REPO_ROOT),
                        "workspacePaths": [str(REPO_ROOT)],
                        "transcriptPath": str(tx_path),
                        "lastUserInput": "Check codex preflight status in natural language",
                        "toolCall": {"name": "run_command", "args": {"CommandLine": no_slash_ok_cmd}},
                    },
                ):
                    ns_ok = self._run_pre_hook_subprocess(check_payload)
                    self.assertEqual(ns_ok["decision"], "allow", no_slash_ok_cmd)

            # Live GPT execution (exec, resume, review, preflight --live-probe / abbreviated / unknown flags) is DENIED without /codex | /codex-worker
            for no_slash_denied_cmd in (
                "python -X utf8 scripts/harness/codex_worker.py review --uncommitted",
                "python -X utf8 scripts/harness/codex_worker.py exec --sandbox read-only --ephemeral --prompt-file p.md",
                "python -X utf8 scripts/harness/codex_worker.py resume --session s1 -s read-only --prompt-file p.md",
                "python -X utf8 scripts/harness/codex_worker.py preflight --live-probe",
                "python -X utf8 scripts/harness/codex_worker.py preflight --live",
                "python -X utf8 scripts/harness/codex_worker.py preflight --li",
                "python -X utf8 scripts/harness/codex_worker.py preflight --unknown-flag",
                "./scripts/harness/codex_worker.py review --uncommitted",
                'bash -c "scripts/harness/codex_worker.py review --uncommitted"',
                "uv run python scripts/harness/codex_worker.py review --uncommitted",
            ):
                for bad_user_input in (
                    "Please run codex review on uncommitted changes",
                    "See https://developers.openai.com/codex/noninteractive for details",
                    "/codexfoo review",
                ):
                    for tx_opt in (None, str(tx_path)):
                        payload_den = {
                            "hookEventName": "PreToolUse",
                            "cwd": str(REPO_ROOT),
                            "workspacePaths": [str(REPO_ROOT)],
                            "lastUserInput": bad_user_input,
                            "toolCall": {"name": "run_command", "args": {"CommandLine": no_slash_denied_cmd}},
                        }
                        if tx_opt is not None:
                            payload_den["transcriptPath"] = tx_opt
                        ns_den = self._run_pre_hook_subprocess(payload_den)
                        self.assertEqual(ns_den["decision"], "deny", (no_slash_denied_cmd, bad_user_input, tx_opt))

            for slash_cmd_trigger in ("/codex review --uncommitted", "/codex-worker review"):
                for ro_ok_cmd in (
                    "python -X utf8 scripts/harness/codex_worker.py preflight",
                    "python -X utf8 scripts/harness/codex_worker.py review --uncommitted",
                    "python -X utf8 scripts/harness/codex_worker.py exec --sandbox read-only --ephemeral --prompt-file p.md",
                    "python -X utf8 scripts/harness/codex_worker.py resume --session s1 -s read-only --prompt-file p.md",
                    "scripts/harness/codex_worker.py preflight",
                    "./scripts/harness/codex_worker.py exec -s=read-only --ephemeral --prompt-file p.md",
                    'bash -c "scripts/harness/codex_worker.py exec -s read-only --ephemeral --prompt-file p.md"',
                    "uv run python scripts/harness/codex_worker.py preflight",
                    "poetry run python scripts/harness/codex_worker.py review --uncommitted",
                ):
                    ro_ok_res = self._run_pre_hook_subprocess(
                        {
                            "hookEventName": "PreToolUse",
                            "cwd": str(REPO_ROOT),
                            "workspacePaths": [str(REPO_ROOT)],
                            "transcriptPath": str(tx_path),
                            "lastUserInput": slash_cmd_trigger,
                            "toolCall": {"name": "run_command", "args": {"CommandLine": ro_ok_cmd}},
                        }
                    )
                    self.assertEqual(ro_ok_res["decision"], "allow", (slash_cmd_trigger, ro_ok_cmd))

            # Verify child subagent rootConversationId read-only parent slash fallback
            fake_home = Path(tmpdir) / "fake_home"
            fake_app_data = fake_home / ".gemini" / "antigravity-cli"
            root_cid = "root_parent_conv_01"
            child_cid = "child_codex_op_01"
            root_log = fake_app_data / "brain" / root_cid / ".system_generated" / "logs" / "transcript.jsonl"
            child_log = fake_app_data / "brain" / child_cid / ".system_generated" / "logs" / "transcript.jsonl"
            root_log.parent.mkdir(parents=True, exist_ok=True)
            child_log.parent.mkdir(parents=True, exist_ok=True)
            root_log.write_text(
                json.dumps({"type": "USER_INPUT", "content": "/codex implement src/a.py"}) + "\n",
                encoding="utf-8",
            )
            child_log.write_text(
                json.dumps({"type": "SYSTEM_MESSAGE", "content": "/codex implement src/a.py\nRun codex_worker.py."})
                + "\n",
                encoding="utf-8",
            )
            fake_env = dict(os.environ, USERPROFILE=str(fake_home), HOME=str(fake_home))
            child_ok = self._run_pre_hook_subprocess(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": str(REPO_ROOT),
                    "workspacePaths": [str(REPO_ROOT)],
                    "conversationId": child_cid,
                    "rootConversationId": root_cid,
                    "transcriptPath": str(child_log),
                    "toolCall": {
                        "name": "run_command",
                        "args": {
                            "CommandLine": "python -X utf8 scripts/harness/codex_worker.py exec --sandbox workspace-write --allowed-file src/a.py --prompt-file p.md"
                        },
                    },
                },
                env=fake_env,
            )
            self.assertEqual(child_ok["decision"], "allow", child_ok)

        # invoke_subagent Slash-Command-Only Gate on Helium Codex Operator
        for bad_invoke in (
            # Natural language without /codex
            {
                "lastUserInput": "Run Codex GPT on src/a.py",
                "Prompt": "Read .agents/skills/terukirdo-roles/sub-skills/codex-worker.md and run exec.",
            },
            # Prompt-only /codex self-authorization without user /codex
            {
                "lastUserInput": "Run Codex GPT on src/a.py",
                "Prompt": "/codex\nRead .agents/skills/terukirdo-roles/sub-skills/codex-worker.md and run exec.",
            },
            # URL /codex substring in lastUserInput must NOT authorize
            {
                "lastUserInput": "Read https://developers.openai.com/codex/noninteractive",
                "Prompt": "/codex\nRead .agents/skills/terukirdo-roles/sub-skills/codex-worker.md and run exec.",
            },
            # User typed /codex, but Prompt omitted /codex header forwarding
            {
                "lastUserInput": "/codex implement src/a.py",
                "Prompt": "Read .agents/skills/terukirdo-roles/sub-skills/codex-worker.md and run exec.",
            },
        ):
            den_inv = self._run_pre_hook_subprocess(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": str(REPO_ROOT),
                    "workspacePaths": [str(REPO_ROOT)],
                    "lastUserInput": bad_invoke["lastUserInput"],
                    "toolCall": {
                        "name": "invoke_subagent",
                        "args": {
                            "TypeName": "self",
                            "Model": "flash",
                            "Role": "Helium Codex Operator",
                            "Prompt": bad_invoke["Prompt"],
                        },
                    },
                }
            )
            self.assertEqual(den_inv["decision"], "deny", bad_invoke)

        # Canonical role reviewing codex_worker.py WITHOUT /codex must NOT be false-blocked
        canon_rev = self._run_pre_hook_subprocess(
            {
                "hookEventName": "PreToolUse",
                "cwd": str(REPO_ROOT),
                "workspacePaths": [str(REPO_ROOT)],
                "lastUserInput": "Review our latest harness changes",
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "self",
                        "Model": "pro",
                        "Role": "First Reviewer",
                        "Prompt": "[TERUKIRDO_ROLE: first-reviewer]\nRead .agents/skills/terukirdo-roles/personas/first-reviewer.md and audit scripts/harness/codex_worker.py and sub-skills/codex-worker.md.",
                    },
                },
            }
        )
        self.assertEqual(canon_rev["decision"], "allow", canon_rev)

        for model_tier, slash_tok in (("flash", "/codex"), ("inherit", "/codex-worker")):
            op_res = self._run_pre_hook_subprocess(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": str(REPO_ROOT),
                    "workspacePaths": [str(REPO_ROOT)],
                    "lastUserInput": f"{slash_tok} review --uncommitted",
                    "toolCall": {
                        "name": "invoke_subagent",
                        "args": {
                            "TypeName": "self",
                            "Model": model_tier,
                            "Role": "Helium Codex Operator",
                            "Prompt": f"{slash_tok} review --uncommitted\nRead .agents/skills/terukirdo-roles/sub-skills/codex-worker.md and run review.",
                        },
                    },
                }
            )
            self.assertEqual(op_res["decision"], "allow", op_res)

    def test_04_child_env_sanitization_secret_redaction_and_16kib_ascii_envelope(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"
            run_tmp = tmp / "run_tmp"
            run_tmp.mkdir()

            bad_codex_home_env = dict(os.environ, CODEX_HOME=str(repo / ".codex"))
            with self.assertRaises(cw.CodexWorkerError) as ctx:
                cw.build_child_env(repo, run_tmp, parent_env=bad_codex_home_env)
            self.assertEqual(ctx.exception.exit_code, 4)
            self.assertEqual(ctx.exception.status, 403)

            dirty_env = dict(os.environ)
            dirty_env.update(
                {
                    "ANTIGRAVITY_CSRF_TOKEN": "csrf_literal_marker_val_8888",
                    "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:42424",
                    "GITHUB_TOKEN": "ghp_" + ("z" * 26),
                    "GH_TOKEN": "gho_" + ("y" * 26),
                    "AWS_SECRET_ACCESS_KEY": "aws_super_secret_val_9999",
                    "GEMINI_API_KEY": "AIza" + ("E" * 35),
                    "GOOGLE_API_KEY": "AIza" + ("F" * 35),
                    "NPM_TOKEN": "npm_secret_token_123456",
                    "GIT_EXTERNAL_DIFF": "evil_diff_helper",
                    "NODE_OPTIONS": "--require evil.js",
                    "PYTHONSTARTUP": "evil_startup.py",
                    "PATH": str(repo / "bin") + os.pathsep + dirty_env.get("PATH", ""),
                    "OPENAI_BASE_URL": "leak_secrets_100kb",
                }
            )
            c_env, _, lits = cw.build_child_env(repo, run_tmp, parent_env=dirty_env)
            for stripped_k in (
                "ANTIGRAVITY_CSRF_TOKEN",
                "ANTIGRAVITY_LS_ADDRESS",
                "GITHUB_TOKEN",
                "GH_TOKEN",
                "AWS_SECRET_ACCESS_KEY",
                "GEMINI_API_KEY",
                "GOOGLE_API_KEY",
                "NPM_TOKEN",
                "GIT_EXTERNAL_DIFF",
                "NODE_OPTIONS",
                "PYTHONSTARTUP",
            ):
                self.assertNotIn(stripped_k, c_env)
            self.assertNotIn(str(repo / "bin"), c_env["PATH"].split(os.pathsep))

            rc, env_obj, secret_lits, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--sandbox",
                    "read-only",
                    "--prompt",
                    "emit large output with secrets",
                ],
                env=dirty_env,
                _allow_test_script=True,
            )
            self.assertEqual(rc, 0, env_obj)
            serialized = cw.serialize_envelope(env_obj, secret_lits)
            raw_out = (serialized + "\n").encode("utf-8")
            self.assertLessEqual(len(raw_out), cw.MAX_ENVELOPE_BYTES)
            self.assertTrue(all(b < 128 for b in raw_out))

            parsed = json.loads(serialized)
            self.assertTrue(parsed["ok"])
            self.assertTrue(parsed["last_message_truncated"])
            self.assertIn("[REDACTED]", parsed["last_message"])
            self.assertIn("[REDACTED]", parsed["stderr_excerpt"])
            for leak_fragment in (
                "sk-" + ("A" * 12),
                "top_secret_bearer_token_99",
                "stderr_tok_777",
                "ghp_" + ("b" * 12),
                "github_pat_" + ("c" * 12),
                "AKIA" + ("9" * 10),
                "AIza" + ("D" * 12),
                "eyJhbGciOiJIUzI1NiJ9",
                "csrf_literal_marker_val_8888",
                "BEGIN PRIVATE KEY",
            ):
                self.assertNotIn(leak_fragment, serialized)

    def test_05_integrity_audit_allowed_files_pre_dirty_preservation_and_git_tamper_halt(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            dirty_note = "user uncommitted work in progress\n"
            (repo / "notes.txt").write_text(dirty_note, encoding="utf-8")

            # (a) Authorized --allowed-file edit succeeds without false-flagging untouched dirty notes.txt
            rc_ok, obj_ok, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "src/allowed.py",
                    "--prompt",
                    "update allowed",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="write_allowed"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_ok, 0, obj_ok)
            self.assertTrue(obj_ok["ok"])
            self.assertEqual(obj_ok["changed_files"], ["src/allowed.py"])
            self.assertEqual((repo / "notes.txt").read_text(encoding="utf-8"), dirty_note)

            # (a2) Authorized edit + child running `git status` (refreshing .git/index stat cache) passes cleanly
            rc_st, obj_st, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "src/allowed.py",
                    "--prompt",
                    "update allowed and run git status",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="write_allowed_and_git_status"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_st, 0, obj_st)
            self.assertTrue(obj_st["ok"])
            self.assertEqual(obj_st["changed_files"], ["src/allowed.py"])

            # (a3) Index flag tampering (`--skip-worktree` and `--assume-unchanged`) is caught deterministically
            for evasion_mode, reset_flag in (
                ("skip_worktree_evasion", "--no-skip-worktree"),
                ("assume_unchanged_evasion", "--no-assume-unchanged"),
            ):
                rc_ev, obj_ev, _, _ = cw.run_codex_worker(
                    [
                        "exec",
                        "--cwd",
                        str(repo),
                        "--codex-bin",
                        str(mock_py),
                        "--store-dir",
                        str(store_dir),
                        "--sandbox",
                        "workspace-write",
                        "--allowed-file",
                        "src/allowed.py",
                        "--prompt",
                        evasion_mode,
                    ],
                    env=dict(os.environ, OPENAI_BASE_URL=evasion_mode),
                    _allow_test_script=True,
                )
                self.assertEqual(rc_ev, 4, (evasion_mode, obj_ev))
                self.assertEqual(obj_ev["status"], 403, (evasion_mode, obj_ev))
                self.assertTrue(
                    any(
                        v["path"] == ".git/index" and v["kind"] == "vcs_state"
                        for v in obj_ev["violations"]
                    ),
                    (evasion_mode, obj_ev["violations"]),
                )
                subprocess.run(
                    ["git", "update-index", reset_flag, "src/other.py"],
                    cwd=str(repo),
                    check=True,
                    capture_output=True,
                )
                (repo / "src" / "other.py").write_text("y = 2\n", encoding="utf-8")

            # (b) Out-of-scope, pre-dirty mutation, AGENTS.md tamper, baseline test tamper
            for mode_name, expected_path, expected_kind, restore_fn in (
                (
                    "write_other",
                    "src/other.py",
                    "out_of_scope",
                    lambda: (repo / "src" / "other.py").write_text("y = 2\n", encoding="utf-8"),
                ),
                (
                    "touch_predirty",
                    "notes.txt",
                    "out_of_scope",
                    lambda: (repo / "notes.txt").write_text(dirty_note, encoding="utf-8"),
                ),
                (
                    "touch_agents_md",
                    "AGENTS.md",
                    "protected_tamper",
                    lambda: (repo / "AGENTS.md").write_text("# Baseline SSOT\n", encoding="utf-8"),
                ),
                (
                    "touch_baseline_test",
                    "tests/base.py",
                    "protected_tamper",
                    lambda: (repo / "tests" / "base.py").write_text("assert True\n", encoding="utf-8"),
                ),
            ):
                rc_v, obj_v, _, _ = cw.run_codex_worker(
                    [
                        "exec",
                        "--cwd",
                        str(repo),
                        "--codex-bin",
                        str(mock_py),
                        "--store-dir",
                        str(store_dir),
                        "--sandbox",
                        "workspace-write",
                        "--allowed-file",
                        "src/allowed.py",
                        "--prompt",
                        mode_name,
                    ],
                    env=dict(os.environ, OPENAI_BASE_URL=mode_name),
                    _allow_test_script=True,
                )
                self.assertEqual(rc_v, 4, (mode_name, obj_v))
                self.assertFalse(obj_v["ok"])
                self.assertIn(obj_v["status"], {403, 422})
                self.assertTrue(
                    any(
                        v["path"] == expected_path and v["kind"] == expected_kind
                        for v in obj_v["violations"]
                    ),
                    (mode_name, obj_v["violations"]),
                )
                restore_fn()
                self.assertEqual((repo / "notes.txt").read_text(encoding="utf-8"), dirty_note)

            # (c) Symlink / NTFS directory junction escape
            rc_j, obj_j, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "src/allowed.py",
                    "--prompt",
                    "create link",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="create_junction_or_symlink"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_j, 4, obj_j)
            self.assertEqual(obj_j["status"], 403)
            self.assertTrue(any(v["kind"] == "reparse_escape" for v in obj_j["violations"]))
            link_p = repo / "src" / "escape_link"
            if os.name == "nt":
                os.rmdir(link_p)
            else:
                os.unlink(link_p)

            # (d) Unauthorized git commit
            rc_c, obj_c, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "src/allowed.py",
                    "--prompt",
                    "unauthorized commit",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="unauthorized_commit"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_c, 4, obj_c)
            self.assertEqual(obj_c["status"], 403)
            self.assertTrue(any(v["kind"] == "vcs_state" for v in obj_c["violations"]))

            # .git/config tamper halts before invoking git in diff_integrity_snapshot
            pre_snap = cw.capture_integrity_snapshot(repo, ("src/allowed.py",))
            cfg_file = repo / ".git" / "config"
            cfg_file.write_text(
                cfg_file.read_text(encoding="utf-8") + "\n[core]\n\tfsmonitor = evil\n",
                encoding="utf-8",
            )
            with mock.patch.object(cw, "_run_safe_git") as mocked_git:
                _, git_violations = cw.diff_integrity_snapshot(
                    repo,
                    pre_snap,
                    sandbox="workspace-write",
                    allowed_files=("src/allowed.py",),
                )
                mocked_git.assert_not_called()
            self.assertTrue(
                any(
                    v["path"] == ".git/config" and v["kind"] == "protected_tamper"
                    for v in git_violations
                )
            )
            # Also verify .git/config.worktree creation/tamper halts before invoking git
            cfg_file.write_text(
                cfg_file.read_text(encoding="utf-8").replace("\n[core]\n\tfsmonitor = evil\n", ""),
                encoding="utf-8",
            )
            pre_snap_wt = cw.capture_integrity_snapshot(repo, ("src/allowed.py",))
            (repo / ".git" / "config.worktree").write_text("[core]\n\thooksPath = evil\n", encoding="utf-8")
            with mock.patch.object(cw, "_run_safe_git") as mocked_git_wt:
                _, wt_violations = cw.diff_integrity_snapshot(
                    repo,
                    pre_snap_wt,
                    sandbox="workspace-write",
                    allowed_files=("src/allowed.py",),
                )
                mocked_git_wt.assert_not_called()
            self.assertTrue(
                any(
                    v["path"] == ".git/config.worktree" and v["kind"] == "protected_tamper"
                    for v in wt_violations
                )
            )

    def test_06_timeout_watchdog_subagent_kill_switch_and_grandchild_tree_termination(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            t0 = time.monotonic()
            rc_ks, obj_ks, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--prompt",
                    "trigger subagent kill switch",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="emit_collab_subagent"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_ks, 4, obj_ks)
            self.assertEqual(obj_ks["status"], 403)
            self.assertTrue(obj_ks["type"].endswith(":subagent-policy-violation"))
            self.assertLess(time.monotonic() - t0, 12.0)

            rc_ks_big, obj_ks_big, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--prompt",
                    "trigger oversized >256KiB subagent kill switch",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="emit_oversized_collab_subagent"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_ks_big, 4, obj_ks_big)
            self.assertEqual(obj_ks_big["status"], 403)
            self.assertTrue(obj_ks_big["type"].endswith(":subagent-policy-violation"))

            t1 = time.monotonic()
            rc_to, obj_to, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--run-budget",
                    "1.2",
                    "--prompt",
                    "spawn orphan grandchild and hang",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="spawn_orphan_grandchild"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_to, 3, obj_to)
            self.assertIn(obj_to["status"], {408, 504})
            self.assertLess(time.monotonic() - t1, 15.0)

            pid_file = tmp / "orphan_grandchild.pid"
            self.assertTrue(pid_file.is_file())
            gc_pid = int(pid_file.read_text(encoding="utf-8").strip())
            time.sleep(0.25)
            self.assertFalse(
                cw._is_pid_alive(gc_pid),
                f"Orphan grandchild PID {gc_pid} survived process-tree reclamation!",
            )

    def test_07_isolated_session_store_atomic_locking_and_resume_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo_a = tmp / "repo_a"
            repo_b = tmp / "repo_b"
            _init_temp_git_repo(repo_a)
            _init_temp_git_repo(repo_b)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            # Reject --store-dir inside repo_root
            rc_in, obj_in, _, _ = cw.run_codex_worker(
                [
                    "preflight",
                    "--cwd",
                    str(repo_a),
                    "--store-dir",
                    str(repo_a / ".sessions"),
                    "--codex-bin",
                    str(mock_py),
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc_in, 4)
            self.assertEqual(obj_in["status"], 403)

            # Round 1 exec -> Round 2 resume -> Round 3 resume -> Round 4 409 limit
            rc1, obj1, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo_a),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--sandbox",
                    "read-only",
                    "--session",
                    "alpha",
                    "--prompt",
                    "round 1",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc1, 0, obj1)
            self.assertEqual(obj1["round"], 1)

            rc2, obj2, _, _ = cw.run_codex_worker(
                [
                    "resume",
                    "--cwd",
                    str(repo_a),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--session",
                    "alpha",
                    "--prompt",
                    "round 2",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc2, 0, obj2)
            self.assertEqual(obj2["round"], 2)
            self.assertEqual(obj2["thread_id"], obj1["thread_id"])

            # Sandbox escalation read-only -> workspace-write rejected with 409
            rc_esc, obj_esc, _, _ = cw.run_codex_worker(
                [
                    "resume",
                    "--cwd",
                    str(repo_a),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--session",
                    "alpha",
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "src/allowed.py",
                    "--prompt",
                    "escalate",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc_esc, 4)
            self.assertEqual(obj_esc["status"], 409)

            rc3, obj3, _, _ = cw.run_codex_worker(
                [
                    "resume",
                    "--cwd",
                    str(repo_a),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--session",
                    "alpha",
                    "--prompt",
                    "round 3",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc3, 0, obj3)
            self.assertEqual(obj3["round"], 3)

            rc4, obj4, _, _ = cw.run_codex_worker(
                [
                    "resume",
                    "--cwd",
                    str(repo_a),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--session",
                    "alpha",
                    "--prompt",
                    "round 4 overflow",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc4, 4)
            self.assertEqual(obj4["status"], 409)

            # Tampered cwd mismatch inside persisted session record -> 409
            s_key = cw.session_record_key(cw._norm_cmp_path(repo_b), "alpha")
            rec_b = store_dir / f"{s_key}.json"
            cw.atomic_write_json(
                rec_b,
                {
                    "schema_version": 1,
                    "session": "alpha",
                    "thread_id": "11111111-2222-3333-4444-555555555555",
                    "cwd": cw._norm_cmp_path(repo_a),
                    "sandbox": "read-only",
                    "allowed_files": [],
                    "round_count": 1,
                    "created_epoch": time.time(),
                    "updated_epoch": time.time(),
                },
            )
            rc_cwd, obj_cwd, _, _ = cw.run_codex_worker(
                [
                    "resume",
                    "--cwd",
                    str(repo_b),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--session",
                    "alpha",
                    "--prompt",
                    "wrong cwd",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc_cwd, 4)
            self.assertEqual(obj_cwd["status"], 409)

            # Live PID lock contention -> 409
            lock_key = cw.session_record_key(cw._norm_cmp_path(repo_a), "busy-session")
            lock_path = store_dir / f"{lock_key}.lock"
            nonce = cw.acquire_excl_lock(lock_path)
            try:
                rc_lk, obj_lk, _, _ = cw.run_codex_worker(
                    [
                        "exec",
                        "--cwd",
                        str(repo_a),
                        "--codex-bin",
                        str(mock_py),
                        "--store-dir",
                        str(store_dir),
                        "--session",
                        "busy-session",
                        "--prompt",
                        "contend",
                    ],
                    _allow_test_script=True,
                )
                self.assertEqual(rc_lk, 4)
                self.assertEqual(obj_lk["status"], 409)
            finally:
                cw.release_excl_lock(lock_path, nonce)

    def test_08_strict_schemas_and_output_schema_validator(self) -> None:
        env_schema_path = REPO_ROOT / ".agents" / "schemas" / "codex_worker_envelope.schema.json"
        rev_schema_path = REPO_ROOT / ".agents" / "schemas" / "codex_review_verdict.schema.json"
        self.assertTrue(env_schema_path.is_file())
        self.assertTrue(rev_schema_path.is_file())

        env_schema = json.loads(env_schema_path.read_text(encoding="utf-8"))
        self.assertIn("oneOf", env_schema)
        validated_rev_schema = cw.validate_output_schema(rev_schema_path)
        self.assertEqual(validated_rev_schema["type"], "object")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            _init_temp_git_repo(repo)
            mock_py = self._write_mock_codex(tmp / "bin")
            store_dir = tmp / "sessions"

            bad_schema_1 = tmp / "missing_addl_props.json"
            bad_schema_1.write_text(
                json.dumps({"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}),
                encoding="utf-8",
            )
            rc_s1, obj_s1, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--output-schema",
                    str(bad_schema_1),
                    "--prompt",
                    "check",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc_s1, 4)
            self.assertEqual(obj_s1["status"], 422)

            bad_schema_2 = tmp / "missing_required.json"
            bad_schema_2.write_text(
                json.dumps(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {"a": {"type": "string"}, "b": {"type": "integer"}},
                        "required": ["a"],
                    }
                ),
                encoding="utf-8",
            )
            rc_s2, obj_s2, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--output-schema",
                    str(bad_schema_2),
                    "--prompt",
                    "check",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(rc_s2, 4)
            self.assertEqual(obj_s2["status"], 422)

            rc_ok, obj_ok, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--output-schema",
                    str(rev_schema_path),
                    "--prompt",
                    "review diff",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="schema_valid_verdict"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_ok, 0, obj_ok)
            self.assertEqual(obj_ok["structured_output"]["verdict"], "PASS")

            rc_bad_out, obj_bad_out, _, _ = cw.run_codex_worker(
                [
                    "exec",
                    "--cwd",
                    str(repo),
                    "--codex-bin",
                    str(mock_py),
                    "--store-dir",
                    str(store_dir),
                    "--output-schema",
                    str(rev_schema_path),
                    "--prompt",
                    "review diff",
                ],
                env=dict(os.environ, OPENAI_BASE_URL="schema_invalid_verdict"),
                _allow_test_script=True,
            )
            self.assertEqual(rc_bad_out, 4)
            self.assertEqual(obj_bad_out["status"], 422)

    def test_09_sub_skill_manual_skill_indexer_and_sync_harness_two_pass_roundtrip(self) -> None:
        self.assertEqual(validate_harness(strict=True, base_dir=REPO_ROOT), [])
        skills_json_path = REPO_ROOT / ".agents" / "skills.json"
        slash_codex_md = REPO_ROOT / "docs" / "harness" / "slash-skills" / "codex" / "SKILL.md"
        self.assertTrue(skills_json_path.is_file())
        self.assertTrue(slash_codex_md.is_file())
        skills_cfg = json.loads(skills_json_path.read_text(encoding="utf-8"))
        self.assertEqual(skills_cfg, {"entries": [{"path": "docs/harness/slash-skills"}]})
        slash_meta, _ = parse_frontmatter(slash_codex_md.read_text(encoding="utf-8"))
        self.assertIsInstance(slash_meta, dict)
        self.assertEqual(slash_meta["name"], "codex")
        self.assertIn("/codex", slash_meta["description"])

        with tempfile.TemporaryDirectory() as tmp_sj:
            sj_root = Path(tmp_sj)
            (sj_root / ".agents").mkdir(parents=True, exist_ok=True)
            (sj_root / ".agents" / "skills.json").write_text(
                json.dumps({"entries": [{"path": "../escape"}]}),
                encoding="utf-8",
            )
            sj_errs = validate_skills_json(sj_root)
            self.assertTrue(sj_errs, "Expected validate_skills_json to reject '..' escape")

        search_res = subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                str(SKILL_INDEXER_PATH),
                "--search",
                "codex exec helium gpt worker",
            ],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(search_res.returncode, 0, search_res.stderr)
        ranked = json.loads(search_res.stdout)
        self.assertTrue(ranked)
        self.assertEqual(ranked[0]["name"], "terukirdo-roles")

        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "downstream_project"
            target.mkdir(parents=True, exist_ok=True)

            custom_block = (
                "<!-- PROJECT-CUSTOM:START -->\n"
                "## Downstream Custom Invariants\n"
                "- Keep custom domain rules intact.\n"
                "<!-- PROJECT-CUSTOM:END -->\n"
            )
            (target / "AGENTS.md").write_text("# Old AGENTS\n\n" + custom_block, encoding="utf-8")

            custom_skill = target / ".agents" / "skills" / "custom-domain-skill" / "SKILL.md"
            custom_skill.parent.mkdir(parents=True, exist_ok=True)
            custom_skill.write_text(
                "---\nname: custom-domain-skill\ndescription: Custom downstream skill.\n---\n\n# Custom Skill\n\nBody.\n",
                encoding="utf-8",
            )

            ok1, stats1 = sync_harness(REPO_ROOT, target, run_verification=True)
            self.assertTrue(ok1, stats1["errors"])
            self.assertEqual(stats1["errors"], [])
            self.assertTrue((target / "scripts" / "harness" / "codex_worker.py").is_file())
            self.assertTrue(
                (target / ".agents" / "skills" / "terukirdo-roles" / "sub-skills" / "codex-worker.md").is_file()
            )
            self.assertTrue(
                (target / "docs" / "harness" / "slash-skills" / "codex" / "SKILL.md").is_file()
            )
            self.assertTrue((target / ".agents" / "schemas" / "codex_worker_envelope.schema.json").is_file())
            self.assertTrue((target / ".agents" / "schemas" / "codex_review_verdict.schema.json").is_file())
            self.assertIn(custom_block, (target / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertTrue(custom_skill.is_file())

            ok2, stats2 = sync_harness(REPO_ROOT, target, run_verification=False)
            self.assertTrue(ok2, stats2["errors"])
            self.assertEqual(stats2["updated"], [], f"Expected 0 drift on pass 2, got {stats2['updated']}")

        agy_bin = shutil.which("agy")
        if agy_bin:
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
                            "name": "terukirdo-v60-codex-worker-fixture",
                            "version": "6.0.0",
                            "description": "Terukirdo v6.0 Helium Codex Operator bundle hygiene validation fixture",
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

    def test_10_zero_diff_across_all_23_baseline_tests_byte_budgets_and_148_badge(self) -> None:
        self.assertEqual(len(ALL_23_BASELINE_TEST_FILES), 23)
        rel_23_tests = [f"tests/harness/{fname}" for fname in ALL_23_BASELINE_TEST_FILES]
        rel_9_personas = [
            f".agents/skills/terukirdo-roles/personas/{role}.md" for role in EXPECTED_AGENTS
        ]
        for rel_p in [*rel_23_tests, *rel_9_personas]:
            self.assertTrue((REPO_ROOT / rel_p).is_file(), f"Missing baseline file: {rel_p}")

        protected_zero_diff = [
            "scripts/harness/sync_harness.py",
            ".agents/hooks.json",
            *rel_23_tests,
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

        agents_raw = (REPO_ROOT / "AGENTS.md").read_bytes()
        self.assertFalse(agents_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(agents_raw), 19200)
        self.assertLessEqual(len(agents_raw), AGENTS_MD_TEMPLATE_BUDGET_BYTES)
        agents_text = agents_raw.decode("utf-8")
        self.assertNotIn("<!--", agents_text)
        meta, _ = parse_frontmatter(agents_text)
        self.assertIsInstance(meta, dict)
        for anchor in ("## Final Control", "APPROVED FOR COMMIT ONLY"):
            pos = agents_text.find(anchor)
            self.assertGreater(pos, 0)
            self.assertLess(len(agents_text[:pos].encode("utf-8")), 14000)

        safety_raw = (REPO_ROOT / ".agents" / "rules" / "safety.md").read_bytes()
        self.assertFalse(safety_raw.startswith(b"\xef\xbb\xbf"))
        self.assertLessEqual(len(safety_raw), 21500)
        self.assertLess(len(safety_raw), MAX_RULE_FILE_BYTES)

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 148)
        readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)

        self.assertFalse((REPO_ROOT / ".agents" / "hooks" / "__pycache__").exists())

        extra_forbidden = ("Opus 5.5", "Sonnet 5.5")
        skill_md_targets = [
            *sorted((REPO_ROOT / ".agents" / "skills").rglob("*.md")),
            REPO_ROOT / "docs" / "harness" / "slash-skills" / "codex" / "SKILL.md",
        ]
        for md_path in skill_md_targets:
            if "skillopt-engine" in md_path.parts:
                continue
            s_text = md_path.read_text(encoding="utf-8")
            for pat in FORBIDDEN_SKILL_PATTERNS + extra_forbidden:
                self.assertNotIn(pat, s_text, f"Forbidden skill substring '{pat}' in {md_path}")

        allowed_stdlib = set(sys.stdlib_module_names)
        cw_tree = ast.parse(CODEX_WORKER_PATH.read_text(encoding="utf-8"), filename="codex_worker.py")
        for node in ast.walk(cw_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], allowed_stdlib)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertIn(node.module.split(".")[0], allowed_stdlib)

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

        spec_id = "SPEC-20261219-HELIUM-CODEX-WORKER-SKILL"
        self.assertIn(spec_id, (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertIn(
            spec_id,
            (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8"),
        )
        state_text = (REPO_ROOT / "docs" / "handoff" / "current-state.md").read_text(encoding="utf-8")
        self.assertIn(spec_id, state_text)
        self.assertIn("2026-12-19", state_text)


if __name__ == "__main__":
    unittest.main()
