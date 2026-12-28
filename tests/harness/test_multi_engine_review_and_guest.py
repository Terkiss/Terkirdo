#!/usr/bin/env python3
"""Suite 9: Multi-Engine Review Orchestrator, Unified 9-Seat Hermes Guest, Telemetry & Circuit Breaker (AC-06..AC-10)."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast
import importlib
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
HARNESS_DIR = SCRIPTS_DIR / "harness"
for _p in (str(HARNESS_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

hermes_guest = importlib.import_module("hermes_guest")
hw = importlib.import_module("hermes_worker")
mer = importlib.import_module("multi_engine_review")
met = importlib.import_module("multi_engine_telemetry")


def _init_git(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    for args in (
        ["init", "-q"],
        ["config", "user.email", "test@terukirdo.local"],
        ["config", "user.name", "Terukirdo Test"],
    ):
        subprocess.run(["git", "-c", "core.fsmonitor=false", *args], cwd=str(repo_dir), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


class TestMultiEngineReviewAndGuest(unittest.TestCase):
    def test_01_hermes_guest_9_seat_catalog_zero_deprecated_flags_and_disasm_flag(self) -> None:
        self.assertEqual(set(hermes_guest.GUEST_SEATS.keys()), {"coral", "deepseek", "qwen", "gpt"})
        self.assertEqual(set(hermes_guest.LOCAL_FALLBACK_SEATS.keys()), {"local-12g", "local-iq4"})
        self.assertIn("9 seats (5 native + 4 guest)", (SCRIPTS_DIR / "hermes_guest.py").read_text(encoding="utf-8"))

        label, prov, model = hermes_guest.resolve_seat("coral")
        self.assertEqual((label, prov, model), ("coral", "coralbricks", "deepseek-v4.1-flash-abliterated-value"))
        self.assertEqual(hermes_guest.GUEST_SEATS["coral"]["profile"], "uc790-ub3d9-01-ud300")
        self.assertEqual(hermes_guest.GUEST_SEATS["coral"]["reasoning"], "max")

        cmd = hermes_guest.build_hermes_cmd(
            provider="coralbricks",
            model="deepseek-v4.1-flash-abliterated-value",
            resume_session_id=None,
            reasoning="max",
            profile="uc790-ub3d9-01-ud300",
            cwd=REPO_ROOT,
            hermes_bin="/usr/bin/hermes",
        )
        self.assertIn("--in", cmd)
        self.assertIn("--format", cmd)
        self.assertEqual(cmd[cmd.index("--format") + 1], "stream-json")
        self.assertEqual(cmd[cmd.index("-t") + 1], "")
        self.assertEqual(cmd[cmd.index("--query-file") + 1], "-")
        self.assertNotIn("--run-budget", cmd)
        self.assertNotIn("--no-restore-cwd", cmd)

        res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPTS_DIR / "hermes_guest.py"), "--list-seats"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        seats_data = json.loads(res.stdout)
        self.assertEqual(seats_data["council_capacity"], "9 seats (5 native + 4 guest)")
        self.assertEqual(set(seats_data["guest_seats"].keys()), {"coral", "deepseek", "qwen", "gpt"})
        self.assertEqual(set(seats_data["local_fallback_seats"].keys()), {"local-12g", "local-iq4"})

        # hermes_disasm.py Mode A keeps empty toolset '-t ""'
        disasm_src = (SCRIPTS_DIR / "hermes_disasm.py").read_text(encoding="utf-8")
        tree = ast.parse(disasm_src)
        found = None
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "hermes_extra_flags" for t in node.targets):
                if isinstance(node.value, ast.List):
                    vals = [e.value for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                    if "--ignore-rules" in vals and "-t" in vals:
                        found = vals
                        break
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found[found.index("-t") + 1], "")

    def test_02_hermes_guest_quota_classification_preflight_and_prompt_file_403(self) -> None:
        self.assertEqual(hermes_guest.classify_failure(1, "", "Error 429: rate limit exceeded"), "quota_exceeded")
        self.assertEqual(hermes_guest.classify_failure(0, "   ", ""), "unavailable")
        long_prose = (
            "Architectural note: handle HTTP 429 rate limit and Error: retries safely.\n"
            + ("Distributed consensus details and backpressure metrics. " * 10)
        )
        self.assertIsNone(hermes_guest.classify_failure(0, long_prose, ""))

        def fake_detailed(**kwargs):
            seat = kwargs["seat_label"]
            if seat == "qwen":
                return (2, "", "[HERMES_GUEST_UNAVAILABLE: qwen] (quota_exceeded) 429\n", {"ok": False, "status": 429, "exit_code": 2})
            if seat == "gpt":
                return (2, "", "[HERMES_GUEST_UNAVAILABLE: gpt] Connection error\n", {"ok": False, "status": 503, "exit_code": 2})
            return (0, "OK\n", "", {"ok": True, "status": 200, "exit_code": 0})

        with mock.patch.object(hermes_guest, "run_guest_query_detailed", side_effect=fake_detailed):
            report = hermes_guest.run_preflight(seats=["coral", "deepseek", "qwen", "gpt"], run_budget=25, no_telemetry=True)
        self.assertEqual(report["ready"], ["coral", "deepseek"])
        self.assertEqual({e["seat"]: e["status"] for e in report["evicted"]}, {"gpt": "unavailable", "qwen": "quota_exceeded"})

        # AC-05: --prompt-file pointing outside repo or to secret denylist -> 403 / exit 4
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            (repo / ".env").write_text("PORT=1\n", encoding="utf-8")
            outside_auth = Path(td) / ".codex" / "auth.json"
            outside_auth.parent.mkdir()
            outside_auth.write_text("{}\n", encoding="utf-8")

            for bad_pf in (repo / ".env", outside_auth):
                proc = subprocess.run(
                    [
                        sys.executable, "-B", "-X", "utf8", str(SCRIPTS_DIR / "hermes_guest.py"),
                        "--seat", "deepseek", "--prompt-file", str(bad_pf), "--json", "--no-telemetry",
                    ],
                    cwd=str(repo),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    timeout=15,
                )
                self.assertEqual(proc.returncode, 4, f"{bad_pf}: {proc.stdout}\n{proc.stderr}")
                env = json.loads(proc.stdout.strip())
                self.assertEqual(env["status"], 403)
                self.assertEqual(env["exit_code"], 4)

    def test_03_multi_engine_review_status_zero_egress_cli_and_invalid_refs(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(HARNESS_DIR / "multi_engine_review.py"), "status", "--json"],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", errors="replace"))
        out = proc.stdout.decode("ascii", errors="strict").strip()
        self.assertEqual(len(out.splitlines()), 1)
        self.assertLessEqual(len(out.encode("ascii")), 16384)
        parsed = json.loads(out)
        self.assertIs(parsed["ok"], True)
        self.assertEqual(parsed["mode"], "status")
        self.assertEqual(parsed["status"], 200)

        for bad_argv in (
            ["review", "--prompt-file", "x.txt"],
            ["review", "--diff-file", "x.diff"],
            ["review", "--sandbox", "workspace-write"],
            ["review", "--profile", "p"],
            ["review", "--allowed-file", "a.py"],
            ["review", "-t", "file"],
            ["review", "--base-url", "http://127.0.0.1:8899/v1"],
            ["review", "--st"],
        ):
            with self.assertRaises(mer.MultiEngineReviewError) as err_ctx:
                mer._build_parser().parse_args(bad_argv)
            self.assertEqual((err_ctx.exception.exit_code, err_ctx.exception.status), (1, 400), bad_argv)

        for bad_ref_argv in (["review", "--base", "-evil", "--no-telemetry"], ["review", "--commit", ";rm", "--no-telemetry"]):
            ec, env, _ = mer.run_multi_engine_review(bad_ref_argv)
            self.assertEqual((ec, env["status"]), (1, 400))

    def test_04_multi_engine_review_zero_temp_fanout_sarif_dedup_and_demotion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            _init_git(repo)
            (repo / "app.py").write_text("def calc(x):\n    return x + 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)

            # Empty diff fast-path -> clean PASS without spawning workers
            with mock.patch.object(mer, "_spawn_worker_in_job") as mock_no_spawn:
                ec_e, env_e, _ = mer.run_multi_engine_review(["review", "--uncommitted", "--cwd", str(repo), "--no-telemetry"])
            self.assertEqual(ec_e, 0, env_e)
            self.assertEqual(env_e["verdict"], "PASS")
            mock_no_spawn.assert_not_called()

            (repo / "app.py").write_text(
                "def validate_neg(x):\n"
                "    if x < 0:\n"
                "        return 0\n"
                "    return x\n\n"
                "def helper_a():\n    return 1\n\n"
                "def helper_b():\n    return 2\n\n"
                "def calc(x):\n"
                "    return 100 / x\n",
                encoding="utf-8",
            )
            (repo / ".env").write_text("SECRET_TOKEN_SAMPLE=never_ship_this_value\n", encoding="utf-8")

            spawned_cmds: list[list[str]] = []
            seen_prompts: list[str] = []

            def fake_spawn(cmd, *, cwd, prompt_bytes, wall_timeout_s):
                spawned_cmds.append(list(cmd))
                seen_prompts.append(prompt_bytes.decode("utf-8"))
                if "codex_worker.py" in " ".join(cmd):
                    return 0, {
                        "ok": True, "status": 200, "exit_code": 0,
                        "last_message": json.dumps({
                            "verdict": "REWORK_REQUIRED",
                            "summary": "Division by zero risk",
                            "findings": [
                                {"severity": "P2", "violated_contract": "Zero division guard missing for x==0", "concrete_trigger": "calc(0) executes 100 / 0", "file_path": "app.py", "line_number": 13, "material_consequence": "ZeroDivisionError crash"},
                                {"severity": "P1", "violated_contract": "Incomplete finding without trigger", "concrete_trigger": "", "file_path": "app.py", "line_number": 7, "material_consequence": "None"},
                                {"severity": "P3", "violated_contract": "", "concrete_trigger": "vague", "file_path": "", "line_number": None, "material_consequence": ""},
                            ],
                        }),
                    }
                return 0, {
                    "ok": True, "status": 200, "exit_code": 0,
                    "structured_output": {
                        "verdict": "REWORK_REQUIRED",
                        "summary": "Zero divisor crash",
                        "findings": [
                            {"severity": "P1", "violated_contract": "Zero division guard missing for x==0", "concrete_trigger": "calc(0) executes 100 / 0", "file_path": "app.py", "line_number": 13, "material_consequence": "Unhandled ZeroDivisionError crash"},
                            {"severity": "P2", "violated_contract": "Negative input silently returns zero", "concrete_trigger": "validate_neg(-5) returns 0", "file_path": "app.py", "line_number": 3, "material_consequence": "Silent domain corruption"},
                        ],
                    },
                }

            with mock.patch.object(mer, "_spawn_worker_in_job", side_effect=fake_spawn), \
                 mock.patch.object(tempfile, "NamedTemporaryFile", side_effect=AssertionError("Zero temp files permitted!")):
                ec, env, _ = mer.run_multi_engine_review(["review", "--uncommitted", "--cwd", str(repo), "--no-telemetry"])

            self.assertEqual(ec, 0, env)
            self.assertEqual(env["verdict"], "REWORK_REQUIRED")
            self.assertIs(env["advisory"], True)
            self.assertEqual(env["dropped_unproven"], 1)
            self.assertEqual(len(spawned_cmds), 2)
            for cmd in spawned_cmds:
                if "codex_worker.py" in " ".join(cmd):
                    self.assertNotIn("--output-schema", cmd)
            for p in seen_prompts:
                self.assertNotIn("never_ship_this_value", p)

            findings = env["findings"]
            consensus = [f for f in findings if f["consensus_tag"] == "CONSENSUS_CONFIRMED"]
            self.assertEqual(len(consensus), 1)
            self.assertEqual(consensus[0]["severity"], "P1")
            self.assertIn("primaryLocationHunkHash/v1", consensus[0]["partial_fingerprints"])
            self.assertIn("contextSnippetHash/v1", consensus[0]["partial_fingerprints"])

            demoted = [f for f in findings if f.get("demotion_reason") == "incomplete_4_element"]
            self.assertEqual(len(demoted), 1)
            self.assertEqual(demoted[0]["severity"], "P3")

            # Tracked Korean-path secret file (설정/.env) must be excluded under core.quotepath=false
            kr_dir = repo / "설정"
            kr_dir.mkdir(exist_ok=True)
            kr_env = kr_dir / ".env"
            kr_env.write_text("CUSTOM_PRIVATE_PASS=initial_val\n", encoding="utf-8")
            subprocess.run(["git", "add", "설정/.env"], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-q", "-m", "add kr env"], cwd=str(repo), check=True)
            kr_env.write_text("CUSTOM_PRIVATE_PASS=do_not_egress_korean_secret\n", encoding="utf-8")
            kr_diff, _, _, kr_excl = mer.generate_bounded_in_memory_diff(repo, uncommitted=True)
            self.assertGreaterEqual(kr_excl, 1)
            self.assertNotIn("do_not_egress_korean_secret", kr_diff)

            # Direct _filter_unified_diff_secrets: C-quoted octal path AND malformed header fail-closed
            c_quoted_and_malformed = (
                'diff --git "a/\\354\\204\\244\\354\\240\\225/.env" "b/\\354\\204\\244\\354\\240\\225/.env"\n'
                '--- "a/\\354\\204\\244\\354\\240\\225/.env"\n'
                '+++ "b/\\354\\204\\244\\354\\240\\225/.env"\n'
                "@@ -1 +1 @@\n"
                "+LEAK_C_QUOTED_SECRET=1\n"
                "diff --git malformed_header_no_ab\n"
                "@@ -1 +1 @@\n"
                "+LEAK_MALFORMED_SECRET=1\n"
                "diff --git a/dir b/safe.py b/dir b/safe.py\n"
                "--- a/dir b/safe.py\n"
                "+++ b/dir b/safe.py\n"
                "@@ -1 +1 @@\n"
                "+SAFE_CODE_LINE = 1\n"
            )
            filtered_sec, excl_sec = mer._filter_unified_diff_secrets(c_quoted_and_malformed)
            self.assertEqual(excl_sec, 2)
            self.assertNotIn("LEAK_C_QUOTED_SECRET", filtered_sec)
            self.assertNotIn("LEAK_MALFORMED_SECRET", filtered_sec)
            self.assertIn("SAFE_CODE_LINE = 1", filtered_sec)

    def test_05_multi_engine_review_exit4_fail_closed_local_fallback_and_exit2_skip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            _init_git(repo)
            (repo / "m.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "m.py"], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)
            (repo / "m.py").write_text("x = 2\n", encoding="utf-8")

            # (a) exit_code == 4 integrity violation -> fail-closed 403, ZERO local fallback
            def spawn_sec_err(cmd, *, cwd, prompt_bytes, wall_timeout_s):
                if "codex_worker.py" in " ".join(cmd):
                    return 4, {"ok": False, "status": 403, "exit_code": 4, "type": "urn:terukirdo:codex-worker:problem:protected-path-violation", "detail": "tamper"}
                return 0, {"ok": True, "status": 200, "exit_code": 0, "structured_output": {"verdict": "PASS", "summary": "ok", "findings": []}}

            with mock.patch.object(mer, "_spawn_worker_in_job", side_effect=spawn_sec_err), \
                 mock.patch.object(hw, "probe_local_llama_server", side_effect=AssertionError("Fallback must not run on exit 4!")):
                ec4, env4, _ = mer.run_multi_engine_review(["review", "--uncommitted", "--cwd", str(repo), "--no-telemetry"])
            self.assertEqual((ec4, env4["status"]), (4, 403))

            # (b) Cloud 429 triggers automatic local fallback jumping straight to iq4 when loaded
            seen: list[list[str]] = []

            def spawn_fb(cmd, *, cwd, prompt_bytes, wall_timeout_s):
                seen.append(list(cmd))
                joined = " ".join(cmd)
                if "codex_worker.py" in joined:
                    return 2, {"ok": False, "status": 429, "exit_code": 2, "type": "urn:terukirdo:codex-worker:problem:quota-exhausted", "detail": "429"}
                if "--preset iq4" in joined:
                    return 0, {"ok": True, "status": 200, "exit_code": 0, "structured_output": {"verdict": "PASS", "summary": "local iq4 ok", "findings": []}}
                return 0, {"ok": True, "status": 200, "exit_code": 0, "structured_output": {"verdict": "PASS", "summary": "coral ok", "findings": []}}

            with mock.patch.object(mer, "_spawn_worker_in_job", side_effect=spawn_fb), \
                 mock.patch.object(hw, "probe_local_llama_server", return_value=["Qwen3.8-27B-IQ4_XS"]):
                ec_fb, env_fb, _ = mer.run_multi_engine_review(["review", "--uncommitted", "--cwd", str(repo), "--no-telemetry"])
            self.assertEqual(ec_fb, 0, env_fb)
            self.assertTrue(any("--preset iq4" in " ".join(c) for c in seen))

            # (c) All engines unavailable -> graceful exit 2 + stderr sentinel
            with mock.patch.object(mer, "_spawn_worker_in_job", return_value=(2, {"ok": False, "status": 503, "exit_code": 2, "type": "urn:x:binary-unavailable", "detail": "missing"})), \
                 mock.patch.object(hw, "probe_local_llama_server", side_effect=RuntimeError("offline")):
                ec2, env2, stderr_note = mer.run_multi_engine_review(["review", "--uncommitted", "--engines", "codex", "--cwd", str(repo), "--no-telemetry"])
            self.assertEqual(ec2, 2)
            self.assertIn("all-engines-unavailable", env2["type"])
            self.assertEqual(stderr_note, "all_engines_unavailable")

            # (d) Parallel wave Phase A -> Phase B -> Phase C isolation:
            # Fast codex 429 MUST NOT mutate .agents/state/ while sibling coral is still alive;
            # circuit & telemetry MUST be flushed cleanly in Phase C after all children exit.
            state_dir = repo / ".agents" / "state"
            state_dir.mkdir(parents=True, exist_ok=True)
            codex_done = threading.Event()
            coral_state_snapshots: list[tuple[dict[str, tuple[int, int]], dict[str, tuple[int, int]]]] = []

            def _snapshot_state_dir() -> dict[str, tuple[int, int]]:
                snap: dict[str, tuple[int, int]] = {}
                for entry in sorted(state_dir.iterdir(), key=lambda p: p.name):
                    st = entry.stat()
                    snap[entry.name] = (st.st_size, st.st_mtime_ns)
                return snap

            def spawn_parallel_race(cmd, *, cwd, prompt_bytes, wall_timeout_s):
                joined = " ".join(cmd)
                if "codex_worker.py" in joined:
                    codex_done.set()
                    return 2, {
                        "ok": False,
                        "status": 429,
                        "exit_code": 2,
                        "type": "urn:terukirdo:codex-worker:problem:quota-exhausted",
                        "detail": "HTTP 429 quota exceeded",
                    }
                before_snap = _snapshot_state_dir()
                codex_done.wait(timeout=2.0)
                time.sleep(0.08)
                after_snap = _snapshot_state_dir()
                coral_state_snapshots.append((before_snap, after_snap))
                return 0, {
                    "ok": True,
                    "status": 200,
                    "exit_code": 0,
                    "structured_output": {"verdict": "PASS", "summary": "coral clean", "findings": []},
                }

            with mock.patch.dict(os.environ, {"TERUKIRDO_DISABLE_TELEMETRY": "0"}), \
                 mock.patch.object(mer, "_spawn_worker_in_job", side_effect=spawn_parallel_race):
                ec_par, env_par, _ = mer.run_multi_engine_review(
                    [
                        "review",
                        "--uncommitted",
                        "--engines",
                        "codex,coral",
                        "--fallback-policy",
                        "on-all-cloud-failure",
                        "--cwd",
                        str(repo),
                    ]
                )
            self.assertEqual(ec_par, 0, env_par)
            self.assertEqual(env_par["verdict"], "PASS")
            self.assertEqual(len(coral_state_snapshots), 1)
            self.assertEqual(
                coral_state_snapshots[0][0],
                coral_state_snapshots[0][1],
                "Sibling .agents/state/ mutated while parallel coral worker was alive!",
            )

            cb_file = state_dir / "multi_engine_circuit.json"
            tel_file = state_dir / "multi_engine_telemetry.jsonl"
            self.assertTrue(cb_file.is_file(), "Circuit file must be written in Phase C")
            self.assertTrue(tel_file.is_file(), "Telemetry file must be written in Phase C")
            routes = met.cb_read_all_routes(repo)["routes"]
            self.assertEqual(routes["codex:openai:default"]["state"], "OPEN_QUOTA")
            self.assertEqual(routes["hermes:coralbricks:deepseek-v4.1-flash-abliterated-value"]["state"], "CLOSED")
            tel_records = [json.loads(line) for line in tel_file.read_text(encoding="ascii").splitlines() if line.strip()]
            tel_by_engine = {r["engine"]: r for r in tel_records}
            self.assertEqual(set(tel_by_engine.keys()), {"codex", "coral"})
            self.assertEqual(tel_by_engine["codex"]["status"], 429)
            self.assertEqual(tel_by_engine["codex"]["cb_state_after"], "OPEN_QUOTA")
            self.assertEqual(tel_by_engine["coral"]["status"], 200)
            self.assertEqual(tel_by_engine["coral"]["cb_state_after"], "CLOSED")

    def test_06_ac09_telemetry_2mib_atomic_rotation_hardlink_reparse_and_fail_open(self) -> None:
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, {"TERUKIRDO_DISABLE_TELEMETRY": "0"}):
            repo = Path(td) / "repo"
            state_dir = repo / ".agents" / "state"
            state_dir.mkdir(parents=True)
            jsonl = state_dir / "multi_engine_telemetry.jsonl"
            jsonl_1 = state_dir / "multi_engine_telemetry.jsonl.1"

            jsonl.write_bytes(b"X" * 2_097_100)
            sk_fake = "sk-" + "1234567890abcdef123456"
            ok = met.append_telemetry_event(
                repo,
                {
                    "engine": "codex",
                    "provider": "openai",
                    "model": "default",
                    "mode": "review",
                    "status": 200,
                    "exit_code": 0,
                    "prompt": "MUST_BE_DROPPED",
                    "diff": "MUST_BE_DROPPED",
                    "error_summary_redacted": f"auth fail {sk_fake}\nline2",
                },
            )
            self.assertTrue(ok)
            self.assertTrue(jsonl_1.is_file())
            self.assertEqual(jsonl_1.stat().st_size, 2_097_100)
            new_raw = jsonl.read_bytes()
            self.assertTrue(new_raw.endswith(b"\n"))
            self.assertTrue(new_raw.decode("ascii").isascii())
            rec = json.loads(new_raw.decode("ascii"))
            self.assertNotIn("prompt", rec)
            self.assertNotIn("diff", rec)
            self.assertNotIn(sk_fake, rec["error_summary_redacted"])
            self.assertNotIn("\n", rec["error_summary_redacted"])

            # Hardlink st_nlink > 1 rejection (fail-closed without mutating)
            hl_repo = Path(td) / "hl_repo"
            (hl_repo / ".agents" / "state").mkdir(parents=True)
            hl_jsonl = hl_repo / ".agents" / "state" / "multi_engine_telemetry.jsonl"
            hl_jsonl.write_text('{"init":1}\n', encoding="utf-8")
            hl_alias = Path(td) / "hardlink_alias.jsonl"
            try:
                os.link(hl_jsonl, hl_alias)
                created_hl = True
            except OSError:
                created_hl = False
            if created_hl:
                orig_sz = hl_jsonl.stat().st_size
                self.assertFalse(met.append_telemetry_event(hl_repo, {"engine": "codex", "status": 200}))
                self.assertEqual(hl_jsonl.stat().st_size, orig_sz)

            # Reparse .1 aborts rotation cleanly without unlinking .1
            rp_repo = Path(td) / "rp_repo"
            (rp_repo / ".agents" / "state").mkdir(parents=True)
            rp_jsonl = rp_repo / ".agents" / "state" / "multi_engine_telemetry.jsonl"
            rp_jsonl_1 = rp_repo / ".agents" / "state" / "multi_engine_telemetry.jsonl.1"
            rp_jsonl.write_bytes(b"Y" * 2_097_100)
            rp_jsonl_1.write_bytes(b"KEEP")
            with mock.patch.object(met, "is_reparse_or_symlink", side_effect=lambda p: Path(p).name.endswith(".1")):
                self.assertFalse(met.append_telemetry_event(rp_repo, {"engine": "codex", "status": 200}))
            self.assertTrue(rp_jsonl_1.is_file())
            self.assertEqual(rp_jsonl_1.read_bytes(), b"KEEP")

    def test_07_ac10_circuit_breaker_quota_offline_client_errors_half_open_and_clock_skew(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            (repo / ".agents" / "state").mkdir(parents=True)

            # 1) HTTP 429 with Retry-After: 1200 -> OPEN_QUOTA for 1200s
            met.cb_record_outcome(repo, "codex:openai:default", status=429, exit_code=2, problem="quota-exhausted", retry_after_sec=1200)
            acq = met.cb_acquire(repo, "codex:openai:default")
            self.assertFalse(acq["allowed"])
            self.assertEqual(acq["state_before"], "OPEN_QUOTA")
            self.assertGreater(acq["retry_after_sec"], 1100)
            self.assertLessEqual(acq["retry_after_sec"], 1201)

            # 2) Local loopback failure -> OPEN_OFFLINE immediately (120s)
            met.cb_record_outcome(repo, "hermes:custom:127.0.0.1:8899", status=503, exit_code=2, problem="local-server-offline", is_local_or_binary=True)
            acq_loc = met.cb_acquire(repo, "hermes:custom:127.0.0.1:8899")
            self.assertFalse(acq_loc["allowed"])
            self.assertEqual(acq_loc["state_before"], "OPEN_OFFLINE")
            self.assertLessEqual(acq_loc["retry_after_sec"], 121)

            # 3) Client/policy errors (400, 403, 422) NEVER trip CLOSED breaker
            for code in (400, 403, 422):
                met.cb_record_outcome(repo, "hermes:coralbricks:v1", status=code, exit_code=4, problem="policy")
            acq_ok = met.cb_acquire(repo, "hermes:coralbricks:v1")
            self.assertTrue(acq_ok["allowed"])
            self.assertEqual(acq_ok["state_before"], "CLOSED")

            # 4) Backward clock skew clamp (open_until set 10 hours in future clamped to <= now + 3600)
            cb_file = repo / ".agents" / "state" / "multi_engine_circuit.json"
            cb_data = json.loads(cb_file.read_text(encoding="utf-8"))
            cb_data["routes"]["codex:openai:default"]["open_until"] = time.time() + 36000.0
            cb_file.write_text(json.dumps(cb_data), encoding="utf-8")
            routes = met.cb_read_all_routes(repo)["routes"]
            self.assertLessEqual(routes["codex:openai:default"]["remaining_ttl_sec"], 3601)

            # 5) HALF_OPEN single-probe lease exclusivity + stale lease ignore
            cb_data = json.loads(cb_file.read_text(encoding="utf-8"))
            cb_data["routes"]["codex:openai:default"]["open_until"] = time.time() - 5.0
            cb_data["routes"]["codex:openai:default"]["probe_lease_id"] = None
            cb_data["routes"]["codex:openai:default"]["probe_lease_until"] = 0.0
            cb_file.write_text(json.dumps(cb_data), encoding="utf-8")

            p1 = met.cb_acquire(repo, "codex:openai:default", probe_timeout_s=30.0)
            self.assertTrue(p1["allowed"])
            self.assertEqual(p1["state_after"], "HALF_OPEN")
            self.assertTrue(p1["lease_id"])

            p2 = met.cb_acquire(repo, "codex:openai:default", probe_timeout_s=30.0)
            self.assertFalse(p2["allowed"])

            # Stale lease ignored; valid lease closes breaker on success
            met.cb_record_outcome(repo, "codex:openai:default", status=200, exit_code=0, lease_id="stale-wrong-lease")
            self.assertEqual(met.cb_read_all_routes(repo)["routes"]["codex:openai:default"]["state"], "HALF_OPEN")
            met.cb_record_outcome(repo, "codex:openai:default", status=200, exit_code=0, lease_id=p1["lease_id"])
            self.assertEqual(met.cb_read_all_routes(repo)["routes"]["codex:openai:default"]["state"], "CLOSED")

    def test_08_hermes_guest_run_guest_query_detailed_kill_switch_and_stderr_tail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_bin = Path(td) / "hermes.exe"
            fake_bin.write_bytes(b"MZ" + b"\x00" * 64)

            ks_res = hw.ProcessRunResult(
                returncode=1,
                stdout_tail=b"",
                stderr_tail=b"",
                kill_switch_reason="forbidden-tool-invocation",
                kill_switch_tool="x_search",
                duration_ms=12,
            )
            with mock.patch.object(hw, "discover_hermes_binary", return_value=fake_bin), \
                 mock.patch.object(hw, "verify_hermes_version", return_value="1.0.7"), \
                 mock.patch.object(hw, "execute_hermes_process", return_value=ks_res):
                code, out, err, env_obj = hermes_guest.run_guest_query_detailed(
                    seat_label="deepseek",
                    provider="alibaba-coding-plan",
                    model="deepseek-v4.1-flash",
                    prompt_text="Reply OK",
                    no_telemetry=True,
                )
            self.assertEqual((code, out, env_obj["status"], env_obj["exit_code"]), (4, "", 403, 4))
            self.assertIn("T12 zero-tool kill-switch", err)
            self.assertIn("x_search", err)

            quota_res = hw.ProcessRunResult(
                returncode=1,
                stdout_tail=b"",
                stderr_tail=b"\x1b[31mHTTP 429 rate limit exceeded: retry after 1200s\x1b[0m\n",
                duration_ms=25,
            )
            with mock.patch.object(hw, "discover_hermes_binary", return_value=fake_bin), \
                 mock.patch.object(hw, "verify_hermes_version", return_value="1.0.7"), \
                 mock.patch.object(hw, "execute_hermes_process", return_value=quota_res):
                code_q, out_q, err_q, env_q = hermes_guest.run_guest_query_detailed(
                    seat_label="qwen",
                    provider="alibaba-coding-plan",
                    model="qwen4-max",
                    prompt_text="Reply OK",
                    no_telemetry=True,
                )
            self.assertEqual((code_q, out_q, env_q["status"], env_q["exit_code"]), (2, "", 429, 2))
            self.assertIn("(quota_exceeded)", err_q)


if __name__ == "__main__":
    unittest.main()
