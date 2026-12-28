#!/usr/bin/env python3
"""Suite 5: PostToolUse (#2185 OverwriteResult, Sensitive Paths) & Stop Hook (Protojson, .jj, Scratch)."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
for _p in (str(HOOKS_DIR), str(HARNESS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import common as hook_common  # noqa: E402
import post_tool_use_review as post_hook  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
import stop_quality_gate as stop_hook  # noqa: E402
from sync_harness import sync_harness  # noqa: E402

PRE_HOOK_PATH = str(HOOKS_DIR / "pre_tool_use_policy.py")
POST_HOOK_PATH = str(HOOKS_DIR / "post_tool_use_review.py")
STOP_HOOK_PATH = str(HOOKS_DIR / "stop_quality_gate.py")


class TestPostAndStopHooks(unittest.TestCase):
    def _run_hook(
        self,
        hook_path: str,
        raw_input: bytes | dict,
        *,
        cwd: Path | None = None,
        home_dir: Path | None = None,
    ) -> tuple[dict, str]:
        env = os.environ.copy()
        if home_dir is not None:
            env["HOME"] = str(home_dir)
            env["USERPROFILE"] = str(home_dir)
        raw_bytes = raw_input if isinstance(raw_input, bytes) else json.dumps(raw_input).encode("utf-8")
        res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", hook_path],
            input=raw_bytes,
            cwd=str(cwd or REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=20,
            check=True,
        )
        out = res.stdout.decode("ascii", errors="strict").strip()
        return json.loads(out), res.stderr.decode("utf-8", errors="replace")

    @staticmethod
    def _init_git(repo_dir: Path) -> None:
        for args in (
            ["init", "-q"],
            ["config", "user.email", "harness@example.com"],
            ["config", "user.name", "Harness Test"],
        ):
            subprocess.run(["git", "-c", "core.fsmonitor=false", *args], cwd=str(repo_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_01_post_hook_benign_sensitive_warnings_edits_and_python_syntax(self) -> None:
        out, _ = self._run_hook(
            POST_HOOK_PATH,
            {"toolCall": {"name": "write_to_file", "args": {"TargetFile": "src/main.py", "CodeContent": "print('hi')"}}},
        )
        self.assertEqual(out, {})

        for tool_name in ("write_file", "edit_file"):
            out_r, err_r = self._run_hook(
                POST_HOOK_PATH,
                {"cwd": str(REPO_ROOT / ".agents"), "toolCall": {"name": tool_name, "args": {"Path": "firebase.json", "Content": "{}"}}},
                cwd=REPO_ROOT / ".agents",
            )
            self.assertEqual(out_r, {})
            self.assertIn("firebase.json", err_r)

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "ws"
            (ws / ".agent" / "hooks").mkdir(parents=True)
            broken = ws / "broken_mod.py"
            broken.write_text("def broken(:\n    pass\n", encoding="utf-8")
            fb = ws / "firebase.json"
            fb.write_text("{}\n", encoding="utf-8")
            out_e, err_e = self._run_hook(
                POST_HOOK_PATH,
                {
                    "cwd": str(ws / ".agent"),
                    "toolCall": {
                        "name": "edit_file",
                        "args": {
                            "Edits": [
                                {"path": str(fb), "Target": "{}", "Replacement": "{}"},
                                {"file_path": str(broken), "Target": "pass", "Replacement": "pass"},
                            ]
                        },
                    },
                },
                cwd=ws / ".agent",
            )
            self.assertEqual(out_e, {})
            self.assertIn("firebase.json", err_e)
            self.assertIn("Python syntax error", err_e)

    def test_02_post_hook_issue_2185_overwrite_result_disassembly_redaction(self) -> None:
        for benign in (
            "114 passed in 12.34s\n",
            "diff --git a/foo.s b/foo.s\n+mov rax, rbx\n-push rbp\n",
            "test with al and bl\ncall sp helper\nadd ax to total\n",
        ):
            out, _ = self._run_hook(POST_HOOK_PATH, {"toolCall": {"name": "run_command", "args": {"CommandLine": "pytest -q"}}, "result": benign})
            self.assertEqual(out, {}, benign)

        out_f, err_f = self._run_hook(
            POST_HOOK_PATH,
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "tool"}}, "result": "Hdr\n```asm\npush rbp\nmov rbp, rsp\n```\nFtr"},
        )
        self.assertIn("[REDACTED_ASM_BLOCK]", out_f["overwriteResult"])
        self.assertNotIn("mov rbp, rsp", out_f["overwriteResult"])
        self.assertIn("#2185", err_f)

        out_va, _ = self._run_hook(
            POST_HOOK_PATH,
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "objdump"}}, "result": "0x00401000: push rbp\n0x00401001: mov rbp, rsp\n0x00401004: ret\n"},
        )
        self.assertIn("[REDACTED_ASM_LINE]", out_va["overwriteResult"])
        self.assertNotIn("0x00401000: push rbp", out_va["overwriteResult"])

        out_bare, _ = self._run_hook(
            POST_HOOK_PATH,
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "dump"}}, "result": "push rbp\nmov rbp, rsp\nsub rsp, 0x20\nret\n"},
        )
        self.assertIn("hermes_disasm.py", out_bare["overwriteResult"])

    def test_03_singular_dot_agent_root_and_stop_hook_cwd_anchoring_and_continuation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "standalone_ws"
            (ws / ".agent" / "hooks").mkdir(parents=True)
            (ws / ".agents").mkdir(parents=True)
            for sub in (ws / ".agent", ws / ".agent" / "hooks", ws / ".agents"):
                pl = {"cwd": str(sub)}
                self.assertEqual(hook_common.resolve_repo_root(pl).resolve(), ws.resolve())
                self.assertEqual(pre_hook.resolve_repo_root(pl).resolve(), ws.resolve())
                self.assertEqual(post_hook.resolve_repo_root(pl).resolve(), ws.resolve())
                self.assertEqual(stop_hook.resolve_repo_root(pl).resolve(), ws.resolve())

            # Isolated git repo for Stop CWD=.agents anchoring, retry limit, and continuationActive=True
            repo = Path(td) / "git_ws"
            repo.mkdir()
            self._init_git(repo)
            (repo / ".agents").mkdir()

            dec_clean, _ = self._run_hook(STOP_HOOK_PATH, {"cwd": str(repo / ".agents")}, cwd=repo / ".agents")
            self.assertEqual(dec_clean["decision"], "allow")
            self.assertEqual(dec_clean["status"], "passed")
            self.assertFalse((repo / ".agents" / ".agents").exists())

            (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
            dec1, _ = self._run_hook(STOP_HOOK_PATH, {"cwd": str(repo / ".agents"), "continuationActive": False}, cwd=repo / ".agents")
            self.assertEqual(dec1["decision"], "continue")
            self.assertEqual(dec1["status"], "continue")
            self.assertTrue((repo / ".agents" / "state" / "stop_gate_state.json").is_file())

            # Second turn hits retry limit -> blocked
            dec2, _ = self._run_hook(STOP_HOOK_PATH, {"cwd": str(repo / ".agents"), "continuationActive": False}, cwd=repo / ".agents")
            self.assertEqual(dec2["status"], "blocked")

            # Reset attempt to 0; continuationActive=True must stop loop cleanly
            (repo / ".agents" / "state" / "stop_gate_state.json").write_text(json.dumps({"attempt": 0}), encoding="utf-8")
            dec_act, _ = self._run_hook(STOP_HOOK_PATH, {"cwd": str(repo / ".agents"), "continuationActive": True}, cwd=repo / ".agents")
            self.assertEqual(dec_act["decision"], "allow")
            self.assertEqual(dec_act["status"], "blocked")

            # terminationReason USER_CANCELED bypasses cleanly
            dec_can, _ = self._run_hook(STOP_HOOK_PATH, {"terminationReason": "USER_CANCELED", "cwd": str(repo / ".agents")}, cwd=repo / ".agents")
            self.assertEqual(dec_can["decision"], "allow")
            self.assertEqual(dec_can["status"], "passed")

    def test_04_stop_hook_dual_mode_protojson_quotepath_utf8_child_skip_and_fail_closed_diff(self) -> None:
        mal_stop, _ = self._run_hook(STOP_HOOK_PATH, b"{malformed-stop-json")
        self.assertEqual(set(mal_stop.keys()), {"decision", "reason"})
        self.assertNotIn("status", mal_stop)

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            self._init_git(repo)
            ok_sync, stats_sync = sync_harness(REPO_ROOT, repo, run_verification=False)
            self.assertTrue(ok_sync, stats_sync["errors"])
            subprocess.run(["git", "-c", "core.fsmonitor=false", "add", "-A"], cwd=str(repo), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            subprocess.run(["git", "-c", "core.fsmonitor=false", "commit", "-q", "-m", "base"], cwd=str(repo), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            live_clean, _ = self._run_hook(STOP_HOOK_PATH, {"hookEventName": "Stop", "executionNum": 0, "fullyIdle": True, "error": "", "cwd": str(repo)}, cwd=repo)
            self.assertEqual(set(live_clean.keys()), {"decision", "reason"})
            self.assertEqual(live_clean["decision"], "allow")

            (repo / "한글_테스트.py").write_text("value = 42\n", encoding="utf-8")

            not_idle, _ = self._run_hook(STOP_HOOK_PATH, {"hookEventName": "Stop", "executionNum": 1, "fullyIdle": False, "error": "", "cwd": str(repo)}, cwd=repo)
            self.assertEqual(not_idle["decision"], "allow")
            self.assertIn("fullyIdle=false", not_idle["reason"])

            child_stop, _ = self._run_hook(
                STOP_HOOK_PATH,
                {"hookEventName": "Stop", "executionNum": 1, "fullyIdle": True, "error": "", "conversationId": "c1", "rootConversationId": "r1", "cwd": str(repo)},
                cwd=repo,
            )
            self.assertEqual(child_stop["decision"], "allow")

            top_dirty, _ = self._run_hook(
                STOP_HOOK_PATH,
                json.dumps({"hookEventName": "Stop", "executionNum": 2, "fullyIdle": True, "error": "", "conversationId": "r1", "cwd": str(repo)}, ensure_ascii=False).encode("utf-8"),
                cwd=repo,
            )
            self.assertEqual(set(top_dirty.keys()), {"decision", "reason"})
            self.assertEqual(top_dirty["decision"], "continue")
            self.assertIn("한글_테스트.py", top_dirty["reason"])

            with mock.patch.object(stop_hook.subprocess, "run", side_effect=OSError("git diff check unavailable")):
                self.assertFalse(stop_hook.run_git_diff_check(repo))

    def test_05_stop_hook_jj_only_workspace_and_harness_manifest_exemption(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            jj_p = base / "jj_p"
            (jj_p / ".jj" / "repo").mkdir(parents=True)
            jj_s = base / "jj_s"
            (jj_s / ".jj").mkdir(parents=True)
            (jj_s / ".jj" / "repo").write_text("../jj_p/.jj/repo\n", encoding="utf-8")
            for ws in (jj_p, jj_s):
                live, _ = self._run_hook(STOP_HOOK_PATH, {"hookEventName": "Stop", "cwd": str(ws), "fullyIdle": True}, cwd=ws)
                self.assertEqual(live["decision"], "allow")
                self.assertNotIn("status", live)
                leg, _ = self._run_hook(STOP_HOOK_PATH, {"cwd": str(ws)}, cwd=ws)
                self.assertEqual(leg["status"], "passed")

            # Untracked harness_manifest.json & skills_meta.json exempt from dirty check
            git_ws = base / "git_manifest"
            git_ws.mkdir()
            self._init_git(git_ws)
            (git_ws / "README.md").write_text("# R\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=str(git_ws), check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(git_ws), check=True)
            mp = git_ws / ".agents" / "state" / "harness_manifest.json"
            mp.parent.mkdir(parents=True)
            mp.write_text('{"schema_version": 1, "managed_files": {}, "managed_hook_keys": []}\n', encoding="utf-8")
            dec, _ = self._run_hook(STOP_HOOK_PATH, {"cwd": str(git_ws)}, cwd=git_ws)
            self.assertEqual(dec["decision"], "allow")
            self.assertEqual(dec["status"], "passed")

    def test_06_standalone_brain_scratch_isolation_across_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_home = Path(td) / "fake_home"
            (fake_home / ".git").mkdir(parents=True)
            (fake_home / ".jj" / "repo").mkdir(parents=True)

            scratch = fake_home / ".gemini" / "antigravity-cli" / "brain" / "conv-sc" / "scratch"
            nested = scratch / "sub"
            nested.mkdir(parents=True)
            pl = {"cwd": str(nested), "workspacePaths": [], "conversationId": "conv-sc"}
            resolved = hook_common.resolve_repo_root(pl)
            self.assertEqual(hook_common.normalize_path(str(resolved)), hook_common.normalize_path(str(scratch)))
            self.assertTrue(hook_common._is_isolated_brain_scratch_dir(resolved, pl))

            ok_w, _ = self._run_hook(
                PRE_HOOK_PATH,
                {"cwd": str(scratch), "workspacePaths": [], "conversationId": "conv-sc", "toolCall": {"name": "write_file", "args": {"Path": str(scratch / "note.txt"), "Content": "hi"}}},
                cwd=scratch,
                home_dir=fake_home,
            )
            self.assertEqual(ok_w["decision"], "allow")

            esc_w, _ = self._run_hook(
                PRE_HOOK_PATH,
                {"cwd": str(scratch), "workspacePaths": [], "conversationId": "conv-sc", "toolCall": {"name": "write_file", "args": {"Path": str(fake_home / "pwn.txt"), "Content": "x"}}},
                cwd=scratch,
                home_dir=fake_home,
            )
            self.assertEqual(esc_w["decision"], "deny")

            stop_l, _ = self._run_hook(STOP_HOOK_PATH, {"hookEventName": "Stop", "cwd": str(scratch), "workspacePaths": []}, cwd=scratch, home_dir=fake_home)
            self.assertEqual(stop_l["decision"], "allow")
            self.assertFalse((scratch / ".agents" / "state" / "stop_gate_state.json").exists())

            # Attached workspacePaths overrides standalone scratch isolation
            att_pl = {"cwd": str(scratch), "workspacePaths": [str(REPO_ROOT)]}
            self.assertEqual(hook_common.normalize_path(str(hook_common.resolve_repo_root(att_pl))), hook_common.normalize_path(str(REPO_ROOT)))
            self.assertFalse(hook_common._is_isolated_brain_scratch_dir(scratch, att_pl))


if __name__ == "__main__":
    unittest.main()
