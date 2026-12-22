#!/usr/bin/env python3
"""
Deterministic Regression Suite for SPEC-20261223-CORALBRICKS-HERMES-PRESET & Option A 22-Skill Manual.

Verifies:
1. `--preset coral` & `--preset coralbricks` routing (`coralbricks`, `deepseek-v4.1-flash-abliterated-value`,
   baked-in `-p uc790-ub3d9-01-ud300`, `--ignore-rules`, explicit overrides, `0-diff` `deepseek` preset, and
   `CORALBRICKS_API_KEY` / `CORAL_SUBSCRIPTION_KEY` cloud allowlist + local `custom` scrubbing + redaction).
2. Session persistence (`<session_key>.json`) & frozen profile/preset `resume` parity (`coral` vs `coralbricks`).
3. Global CoralBricks `Concurrency = 1` FIFO lock (`provider_coralbricks_concurrency_1.lock`), pre-snapshot lock
   ordering (zero false-positive `out-of-scope-write` across queued threads), and zero-token local `preflight` bypass.
4. Wait-budget contention timeout (`exit_code = 4`, `status = 409`, `provider-concurrency-locked`, `retryable = True`
   validated against `.agents/schemas/hermes_worker_envelope.schema.json`), 0-byte in-flight lock race guard, and
   automatic dead-PID / stale-lock recovery.
5. `PreToolUse` `READ_ONLY_ROLES` compatibility (`--preset coral` / `--preset coralbricks` allowed, `--profile` denied).
6. Option A 22-Skill Deep-Dive Manual (`docs/harness/skills-manual.md`: all 22 skills, `### 1)`..`### 22)`, Scenario F,
   100% resolved relative Markdown links).
7. `validate_spec_lock.py`, `validate_harness(strict=True)`, byte/plugin caps, stdlib AST purity, and `173` test badge.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast
import json
import os
import re
import subprocess
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HERMES_WORKER_PATH = HARNESS_DIR / "hermes_worker.py"
SPEC_PATH = REPO_ROOT / "docs" / "specs" / "20261223_coralbricks_hermes_preset.spec.md"
SPEC_VALIDATOR_PATH = REPO_ROOT / ".agents" / "skills" / "ultimate-make" / "scripts" / "validate_spec_lock.py"
SKILLS_MANUAL_PATH = REPO_ROOT / "docs" / "harness" / "skills-manual.md"
ENVELOPE_SCHEMA_PATH = REPO_ROOT / ".agents" / "schemas" / "hermes_worker_envelope.schema.json"

for _p in (str(HARNESS_DIR), str(HOOKS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_worker as hw  # noqa: E402
import pre_tool_use_policy as pre_hook  # noqa: E402
from validate_harness import (  # noqa: E402
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    FENCE_RE,
    FORBIDDEN_SKILL_PATTERNS,
    MAX_RULE_FILE_BYTES,
    MD_LINK_RE,
    parse_frontmatter,
    validate_harness,
)


def _init_git_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    for args in (
        ["init", "-q"],
        ["config", "user.email", "test@terukirdo.local"],
        ["config", "user.name", "Terukirdo Test"],
    ):
        subprocess.run(
            ["git", "-c", "core.fsmonitor=false", *args],
            cwd=str(repo_dir),
            check=True,
            capture_output=True,
        )
    (repo_dir / "allowed.txt").write_text("baseline\n", encoding="utf-8")
    subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "add", "allowed.txt"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "commit", "-q", "-m", "init"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )


def _write_mock_coral_hermes_script(
    script_path: Path,
    *,
    state_dir: Path,
    hold_seconds: float = 0.0,
) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    code = textwrap.dedent(
        f"""\
        import json
        import os
        import sys
        import time
        from pathlib import Path

        STATE_DIR = Path({str(state_dir)!r})
        HOLD_S = float({hold_seconds!r})

        argv = sys.argv[1:]
        if "--version" in argv or "-V" in argv:
            sys.stdout.write("hermes-agent 1.0.7\\n")
            sys.stdout.flush()
            sys.exit(0)

        prompt_text = sys.stdin.read()
        enter_ts = time.monotonic()

        active_lock = STATE_DIR / "active.flag"
        overlap_flag = STATE_DIR / "overlap_detected.flag"
        try:
            fd = os.open(str(active_lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(fd, str(os.getpid()).encode("ascii"))
            os.close(fd)
        except FileExistsError:
            overlap_flag.write_text("OVERLAP", encoding="utf-8")

        entered_marker = STATE_DIR / "first_entered.flag"
        if not entered_marker.exists():
            entered_marker.write_text(str(enter_ts), encoding="utf-8")

        try:
            if "--yolo" in argv and "MUTATE_ALLOWED" in prompt_text:
                in_idx = argv.index("--in")
                repo_cwd = Path(argv[in_idx + 1])
                time.sleep(HOLD_S * 0.5)
                (repo_cwd / "allowed.txt").write_text("updated_by_worker_1\\n", encoding="utf-8")
                time.sleep(HOLD_S * 0.5)
            elif HOLD_S > 0:
                time.sleep(HOLD_S)
        finally:
            leave_ts = time.monotonic()
            try:
                active_lock.unlink()
            except FileNotFoundError:
                pass

        log_entry = {{
            "argv": argv,
            "enter_ts": enter_ts,
            "leave_ts": leave_ts,
            "prompt_head": prompt_text[:120],
        }}
        with open(STATE_DIR / "calls.jsonl", "a", encoding="utf-8") as lf:
            lf.write(json.dumps(log_entry) + "\\n")

        sid = "20261223_120000_cb01aa"
        if "--resume" in argv:
            sid = argv[argv.index("--resume") + 1]

        if "HermesReviewVerdict" in prompt_text or '"verdict"' in prompt_text:
            msg = json.dumps({{"verdict": "PASS", "summary": "Clean diff", "findings": []}})
        else:
            msg = "CORAL_OK"

        for ev in (
            {{"type": "system", "subtype": "init", "session_id": sid}},
            {{"type": "text", "text": msg}},
            {{
                "type": "result",
                "session_id": sid,
                "exit_code": 0,
                "usage": {{"input_tokens": 12, "cached_input_tokens": 4, "output_tokens": 6, "total_tokens": 18}},
            }},
        ):
            sys.stdout.write(json.dumps(ev) + "\\n")
        sys.stdout.flush()
        sys.exit(0)
        """
    )
    script_path.write_text(code, encoding="utf-8")


class TestCoralBricksHermesPreset(unittest.TestCase):
    def test_01_coral_and_coralbricks_preset_routing_cmd_flags_and_env_allowlist(self) -> None:
        for preset_key in ("coral", "coralbricks"):
            route = hw.resolve_target_route(
                preset_opt=preset_key,
                provider_opt=None,
                model_opt=None,
                base_url_opt=None,
                reasoning_opt=None,
                profile_opt=None,
                env={},
            )
            self.assertEqual(route.preset, preset_key)
            self.assertEqual(route.provider, "coralbricks")
            self.assertEqual(route.model, "deepseek-v4.1-flash-abliterated-value")
            self.assertEqual(route.profile, "uc790-ub3d9-01-ud300")
            self.assertFalse(route.local_gpu)
            self.assertIsNone(route.base_url)
            self.assertEqual(route.isolation_flag, "--ignore-rules")
            self.assertEqual(route.reasoning, "max")

            cmd = hw.build_hermes_cmd(
                exe_path=Path("C:/hermes/hermes.exe"),
                cwd=REPO_ROOT,
                route=route,
                sandbox="read-only",
                toolsets="",
                max_turns=1,
                profile=route.profile,
            )
            chat_idx = cmd.index("chat")
            self.assertEqual(cmd[chat_idx - 2 : chat_idx], ["-p", "uc790-ub3d9-01-ud300"])
            reas_idx = cmd.index("--reasoning")
            self.assertEqual(cmd[reas_idx + 1], "max")
            self.assertIn("--ignore-rules", cmd)
            self.assertIn("coralbricks", cmd)
            self.assertIn("deepseek-v4.1-flash-abliterated-value", cmd)
            self.assertNotIn("--no-restore-cwd", cmd)
            self.assertNotIn("--run-budget", cmd)

        # Direct --provider coralbricks or --profile uc790-ub3d9-01-ud300 without --preset also defaults reasoning to "max"
        direct_prov = hw.resolve_target_route(
            preset_opt=None,
            provider_opt="coralbricks",
            model_opt="deepseek-v4.1-flash-abliterated-value",
            base_url_opt=None,
            reasoning_opt=None,
            profile_opt=None,
            env={},
        )
        self.assertEqual(direct_prov.reasoning, "max")
        direct_prof = hw.resolve_target_route(
            preset_opt=None,
            provider_opt=None,
            model_opt=None,
            base_url_opt=None,
            reasoning_opt=None,
            profile_opt="uc790-ub3d9-01-ud300",
            env={},
        )
        self.assertEqual(direct_prof.reasoning, "max")

        # Explicit CLI flags override preset defaults cleanly
        overridden = hw.resolve_target_route(
            preset_opt="coral",
            provider_opt="alt-coral-provider",
            model_opt="alt-deepseek-model",
            base_url_opt=None,
            reasoning_opt="high",
            profile_opt="custom-coral-prof",
            env={},
        )
        self.assertEqual(overridden.preset, "coral")
        self.assertEqual(overridden.provider, "alt-coral-provider")
        self.assertEqual(overridden.model, "alt-deepseek-model")
        self.assertEqual(overridden.profile, "custom-coral-prof")
        self.assertEqual(overridden.reasoning, "high")

        # Leading-dash --profile rejected with 400 / exit_code 1
        with self.assertRaises(hw.HermesWorkerError) as bad_prof_ctx:
            hw.resolve_target_route(
                preset_opt="coral",
                provider_opt=None,
                model_opt=None,
                base_url_opt=None,
                reasoning_opt=None,
                profile_opt="--injected-flag",
                env={},
            )
        self.assertEqual(bad_prof_ctx.exception.status, 400)
        self.assertEqual(bad_prof_ctx.exception.exit_code, 1)

        # Existing --preset deepseek remains 100% untouched
        ds_route = hw.resolve_target_route(
            preset_opt="deepseek",
            provider_opt=None,
            model_opt=None,
            base_url_opt=None,
            reasoning_opt=None,
            profile_opt=None,
            env={},
        )
        self.assertEqual(ds_route.preset, "deepseek")
        self.assertEqual(ds_route.provider, "alibaba-coding-plan")
        self.assertEqual(ds_route.model, "deepseek-v4.1-flash")
        self.assertEqual(ds_route.reasoning, "medium")
        self.assertIsNone(ds_route.profile)

        # Cloud env allowlist forwards CoralBricks keys on cloud routes, scrubs on custom local GPU, and redacts
        cb_key = "cb_live_secret_token_alpha_123456"
        sub_key = "coral_sub_secret_token_beta_789012"
        parent_env = {
            "CORALBRICKS_API_KEY": cb_key,
            "CORAL_SUBSCRIPTION_KEY": sub_key,
            "PATH": os.environ.get("PATH", ""),
        }
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            cloud_env, lits = hw.build_child_env(
                REPO_ROOT,
                td_p / "tmp_cloud",
                provider="coralbricks",
                sandbox="read-only",
                mode="exec",
                parent_env=parent_env,
            )
            self.assertEqual(cloud_env.get("CORALBRICKS_API_KEY"), cb_key)
            self.assertEqual(cloud_env.get("CORAL_SUBSCRIPTION_KEY"), sub_key)

            local_env, _ = hw.build_child_env(
                REPO_ROOT,
                td_p / "tmp_local",
                provider="custom",
                sandbox="read-only",
                mode="exec",
                isolated_hermes_home=td_p / "scratch_home",
                parent_env=parent_env,
            )
            self.assertNotIn("CORALBRICKS_API_KEY", local_env)
            self.assertNotIn("CORAL_SUBSCRIPTION_KEY", local_env)

            scrubbed = hw.redact_secrets(f"leak1={cb_key} leak2={sub_key}", lits)
            self.assertNotIn(cb_key, scrubbed)
            self.assertNotIn(sub_key, scrubbed)
            self.assertIn("[REDACTED]", scrubbed)

    def test_02_coral_session_persistence_and_frozen_profile_resume_parity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            store = td_p / "store"
            state = td_p / "mock_state"
            mock_py = td_p / "mock_hermes.py"
            _init_git_repo(repo)
            _write_mock_coral_hermes_script(mock_py, state_dir=state, hold_seconds=0.0)

            # Round 1: exec --preset coralbricks --session cb-sess
            ec1, env1, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--preset",
                    "coralbricks",
                    "--session",
                    "cb-sess",
                    "-s",
                    "read-only",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-p",
                    "round 1 prompt",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec1, 0, env1)
            self.assertEqual(env1["preset"], "coralbricks")
            self.assertEqual(env1["provider"], "coralbricks")
            self.assertEqual(env1["model"], "deepseek-v4.1-flash-abliterated-value")
            self.assertEqual(env1["round"], 1)

            # Round 2: resume --preset coralbricks --session cb-sess (canonical preset match -> 0, not 409)
            ec2, env2, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--preset",
                    "coralbricks",
                    "--session",
                    "cb-sess",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-p",
                    "round 2 prompt",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec2, 0, env2)
            self.assertEqual(env2["preset"], "coralbricks")
            self.assertEqual(env2["round"], 2)

            # Cross-preset mismatch on resume (--preset coral on a coralbricks session) -> 409
            ec_mis, env_mis, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--preset",
                    "coral",
                    "--session",
                    "cb-sess",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-p",
                    "mismatch preset",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_mis, 4)
            self.assertEqual(env_mis["status"], 409)
            self.assertIn("session-policy-mismatch", env_mis["type"])

            # Explicit --profile mismatch on resume -> 409
            ec_pmis, env_pmis, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--session",
                    "cb-sess",
                    "--profile",
                    "different-profile",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-p",
                    "mismatch profile",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_pmis, 4)
            self.assertEqual(env_pmis["status"], 409)

            # Round 3: resume --session cb-sess (omitting --preset and --profile replays frozen profile!)
            ec3, env3, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--session",
                    "cb-sess",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-p",
                    "round 3 prompt",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec3, 0, env3)
            self.assertEqual(env3["round"], 3)

            calls = [
                json.loads(line)
                for line in (state / "calls.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(calls), 3)
            for c in calls:
                argv = c["argv"]
                self.assertEqual(argv[:2], ["-p", "uc790-ub3d9-01-ud300"])
                self.assertEqual(argv[argv.index("--reasoning") + 1], "max")

    def test_03_coralbricks_single_concurrency_fifo_serialization_and_pre_snapshot_ordering(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            store = td_p / "store"
            state = td_p / "mock_state"
            mock_py = td_p / "mock_hermes.py"
            _init_git_repo(repo)
            _write_mock_coral_hermes_script(mock_py, state_dir=state, hold_seconds=0.36)

            results: dict[str, tuple[int, dict[str, object]]] = {}

            def _worker_1_write() -> None:
                ec, env_d, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--preset",
                        "coral",
                        "--sandbox",
                        "workspace-write",
                        "--allowed-file",
                        "allowed.txt",
                        "--timeout",
                        "15",
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(store),
                        "--hermes-bin",
                        str(mock_py),
                        "-p",
                        "MUTATE_ALLOWED",
                    ],
                    _allow_test_script=True,
                )
                results["w1"] = (ec, env_d)

            def _worker_2_review() -> None:
                ec, env_d, _, _ = hw.run_hermes_worker(
                    [
                        "review",
                        "--preset",
                        "coral",
                        "--uncommitted",
                        "--timeout",
                        "15",
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(store),
                        "--hermes-bin",
                        str(mock_py),
                    ],
                    _allow_test_script=True,
                )
                results["w2"] = (ec, env_d)

            def _worker_3_readonly_exec() -> None:
                ec, env_d, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--preset",
                        "coralbricks",
                        "-s",
                        "read-only",
                        "--timeout",
                        "15",
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(store),
                        "--hermes-bin",
                        str(mock_py),
                        "-p",
                        "diagnose",
                    ],
                    _allow_test_script=True,
                )
                results["w3"] = (ec, env_d)

            t1 = threading.Thread(target=_worker_1_write)
            t2 = threading.Thread(target=_worker_2_review)
            t3 = threading.Thread(target=_worker_3_readonly_exec)

            t1.start()
            deadline = time.monotonic() + 5.0
            while not (state / "first_entered.flag").exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue((state / "first_entered.flag").exists(), "Worker 1 did not enter live chat in time")

            # Local zero-token preflight MUST bypass provider_coralbricks_concurrency_1.lock immediately
            cb_lock = store / hw.CORALBRICKS_CONCURRENCY_LOCK_NAME
            self.assertTrue(cb_lock.exists(), "CoralBricks concurrency lock must exist while Worker 1 runs")
            ec_pre, env_pre, _, _ = hw.run_hermes_worker(
                [
                    "preflight",
                    "--preset",
                    "coral",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_pre, 0, env_pre)
            self.assertEqual(env_pre["provider"], "coralbricks")

            # Start Worker 2 (review) and Worker 3 (read-only exec) concurrently while Worker 1 mutates allowed.txt
            t2.start()
            t3.start()
            t1.join(timeout=15)
            t2.join(timeout=15)
            t3.join(timeout=15)

            for key in ("w1", "w2", "w3"):
                self.assertIn(key, results)
                self.assertEqual(results[key][0], 0, f"{key} failed: {results[key][1]}")

            self.assertFalse(
                (state / "overlap_detected.flag").exists(),
                "Concurrent overlapping Hermes processes detected on CoralBricks route!",
            )
            calls = [
                json.loads(line)
                for line in (state / "calls.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(calls), 3)
            for idx in range(len(calls) - 1):
                self.assertGreaterEqual(
                    calls[idx + 1]["enter_ts"],
                    calls[idx]["leave_ts"],
                    f"Overlapping execution windows: {calls[idx]} vs {calls[idx + 1]}",
                )
            self.assertFalse(cb_lock.exists(), "CoralBricks lock must be released on exit")

    def test_04_coralbricks_concurrency_lock_wait_timeout_409_and_dead_pid_recovery(self) -> None:
        envelope_schema = json.loads(ENVELOPE_SCHEMA_PATH.read_text(encoding="utf-8"))
        problem_schema = envelope_schema["oneOf"][1]

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            store = td_p / "store"
            state = td_p / "mock_state"
            mock_py = td_p / "mock_hermes.py"
            _init_git_repo(repo)
            _write_mock_coral_hermes_script(mock_py, state_dir=state, hold_seconds=0.0)

            cb_lock = store / hw.CORALBRICKS_CONCURRENCY_LOCK_NAME

            # 1) Live-PID contention -> fail-closed 409 provider-concurrency-locked (exit 4, retryable=True)
            held_nonce = hw.acquire_excl_lock(cb_lock, problem_slug="provider-concurrency-locked")
            try:
                ec_to, env_to, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--preset",
                        "coral",
                        "-s",
                        "read-only",
                        "--timeout",
                        "0.7",
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(store),
                        "--hermes-bin",
                        str(mock_py),
                        "-p",
                        "should fail closed on lock wait",
                    ],
                    _allow_test_script=True,
                )
                self.assertEqual(ec_to, 4, env_to)
                self.assertIs(env_to["ok"], False)
                self.assertEqual(env_to["status"], 409)
                self.assertEqual(env_to["exit_code"], 4)
                self.assertIs(env_to["retryable"], True)
                self.assertEqual(
                    env_to["type"],
                    "urn:terukirdo:hermes-worker:problem:provider-concurrency-locked",
                )
                hw.validate_instance_against_schema(env_to, problem_schema)
                self.assertTrue(cb_lock.is_file(), "Active holder's lock file must remain untouched")
                self.assertFalse((state / "calls.jsonl").exists(), "Contended worker must not spawn chat turn")
            finally:
                hw.release_excl_lock(cb_lock, held_nonce)
            self.assertFalse(cb_lock.exists())

            # 2) 0-byte in-flight lock file race guard: must NOT unlink a freshly created 0-byte file
            cb_lock.write_bytes(b"")
            with self.assertRaises(hw.HermesWorkerError) as race_ctx:
                hw.acquire_excl_lock_with_wait(cb_lock, wait_budget=0.09, poll_interval=0.03)
            self.assertEqual(race_ctx.exception.status, 409)
            self.assertTrue(cb_lock.exists(), "Fresh 0-byte in-flight lock file must never be unlinked")
            cb_lock.unlink()

            # 3) Dead-PID lock file automatic reaping & recovery -> exit 0
            cb_lock.write_text(
                json.dumps({"pid": 99999999, "acquired_utc": time.time(), "nonce": "deadpid001"}),
                encoding="utf-8",
            )
            ec_rec, env_rec, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--preset",
                    "coral",
                    "-s",
                    "read-only",
                    "--cwd",
                    str(repo),
                    "--store-dir",
                    str(store),
                    "--hermes-bin",
                    str(mock_py),
                    "-p",
                    "recover after dead pid",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_rec, 0, env_rec)
            self.assertIs(env_rec["ok"], True)
            self.assertFalse(cb_lock.exists())

    def test_05_pre_tool_use_readonly_role_allows_preset_coral_while_denying_explicit_profile(self) -> None:
        for role in ("first-reviewer", "tech-expert"):
            self.assertEqual(
                pre_hook.check_readonly_role_command(
                    "python -B -X utf8 scripts/harness/hermes_worker.py preflight --preset coral",
                    role,
                )[0],
                "allow",
            )
            self.assertEqual(
                pre_hook.check_readonly_role_command(
                    "python -B -X utf8 scripts/harness/hermes_worker.py review --preset coral --uncommitted",
                    role,
                )[0],
                "allow",
            )
            self.assertEqual(
                pre_hook.check_readonly_role_command(
                    "python -B -X utf8 scripts/harness/hermes_worker.py review --preset coralbricks --base main",
                    role,
                )[0],
                "allow",
            )
            self.assertEqual(
                pre_hook.check_readonly_role_command(
                    'python -B -X utf8 scripts/harness/hermes_worker.py exec --preset coral -s read-only -p "audit"',
                    role,
                )[0],
                "allow",
            )
            self.assertEqual(
                pre_hook.check_readonly_role_command(
                    "python -B -X utf8 scripts/harness/hermes_worker.py review --profile uc790-ub3d9-01-ud300 --uncommitted",
                    role,
                )[0],
                "deny",
            )
            self.assertEqual(
                pre_hook.check_readonly_role_command(
                    'python -B -X utf8 scripts/harness/hermes_worker.py exec --preset coral --sandbox workspace-write --allowed-file a.py -p "edit"',
                    role,
                )[0],
                "deny",
            )
        self.assertFalse((HOOKS_DIR / "__pycache__").exists())

    def test_06_skills_manual_covers_all_22_skills_with_valid_links_and_coral_recipe(self) -> None:
        self.assertTrue(SKILLS_MANUAL_PATH.is_file())
        raw = SKILLS_MANUAL_PATH.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM forbidden in skills-manual.md")
        text = raw.decode("utf-8")
        self.assertNotIn("file://", text)

        for pat in FORBIDDEN_SKILL_PATTERNS + ("Opus 5.5", "Sonnet 5.5", "gemini-pro-orchestrator-argon"):
            self.assertNotIn(pat, text, f"Forbidden pattern '{pat}' found in skills-manual.md")

        skill_dirs_20 = sorted(
            p.name
            for p in (REPO_ROOT / ".agents" / "skills").iterdir()
            if p.is_dir() and (p / "SKILL.md").is_file()
        )
        self.assertEqual(len(skill_dirs_20), 20)
        all_22_skill_ids = [*skill_dirs_20, "codex", "hermes"]
        for sid in all_22_skill_ids:
            self.assertIn(f"`{sid}`", text, f"Missing skill ID `{sid}` in skills-manual.md")

        for idx in range(1, 23):
            self.assertIsNotNone(
                re.search(rf"^###\s+{idx}\)\s+", text, re.MULTILINE),
                f"Missing dedicated individual section heading '### {idx})' in skills-manual.md",
            )

        for required_tok in (
            "--preset coral",
            "coralbricks",
            "uc790-ub3d9-01-ud300",
            "deepseek-v4.1-flash-abliterated-value",
            "provider_coralbricks_concurrency_1.lock",
            "시나리오 F",
        ):
            self.assertIn(required_tok, text, f"Missing {required_tok!r} in skills-manual.md")

        lines_outside_fences: list[str] = []
        in_fence = False
        fence_ticks = ""
        for ln in text.splitlines():
            m_f = FENCE_RE.match(ln.strip())
            if m_f:
                ticks = m_f.group(0)
                if not in_fence:
                    in_fence = True
                    fence_ticks = ticks
                elif len(ticks) >= len(fence_ticks):
                    in_fence = False
                    fence_ticks = ""
                continue
            if not in_fence:
                lines_outside_fences.append(ln)
        outside_fences_text = "\n".join(lines_outside_fences)

        link_count = 0
        for m in MD_LINK_RE.finditer(outside_fences_text):
            target = m.group(2).strip()
            if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            rel_part = target.split("#", 1)[0].strip()
            if not rel_part:
                continue
            resolved = (SKILLS_MANUAL_PATH.parent / rel_part).resolve()
            self.assertTrue(
                resolved.is_file(),
                f"Broken relative link in skills-manual.md: [{m.group(1)}]({target}) -> {resolved}",
            )
            link_count += 1
        self.assertGreaterEqual(link_count, 90, "Expected deep sub-skill & script relative links in skills-manual.md")

    def test_07_spec_lock_validator_strict_harness_budgets_and_zero_diff_invariants(self) -> None:
        self.assertTrue(SPEC_PATH.is_file())
        spec_res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SPEC_VALIDATOR_PATH), "--spec", str(SPEC_PATH)],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(spec_res.returncode, 0, f"{spec_res.stdout}\n{spec_res.stderr}")

        self.assertEqual(validate_harness(strict=True, base_dir=REPO_ROOT), [])

        slash_hermes_text = (REPO_ROOT / "docs" / "harness" / "slash-skills" / "hermes" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        m_fm = re.match(r"\A---\r?\n([\s\S]*?)\r?\n---", slash_hermes_text)
        self.assertIsNotNone(m_fm)
        assert m_fm is not None
        self.assertLessEqual(len(m_fm.group(0).encode("utf-8")), 450)

        roles_md = (REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md").read_text(encoding="utf-8")
        _, roles_body = parse_frontmatter(roles_md)
        self.assertLess(len(roles_body.lstrip().encode("utf-8")), 24000)

        agents_raw = (REPO_ROOT / "AGENTS.md").read_bytes()
        self.assertLessEqual(len(agents_raw), 19200)
        self.assertLessEqual(len(agents_raw), AGENTS_MD_TEMPLATE_BUDGET_BYTES)

        safety_raw = (REPO_ROOT / ".agents" / "rules" / "safety.md").read_bytes()
        self.assertLessEqual(len(safety_raw), 21500)
        self.assertLess(len(safety_raw), MAX_RULE_FILE_BYTES)

        allowed_stdlib = set(sys.stdlib_module_names)
        hw_tree = ast.parse(HERMES_WORKER_PATH.read_text(encoding="utf-8"), filename="hermes_worker.py")
        for node in ast.walk(hw_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], allowed_stdlib)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertIn(node.module.split(".")[0], allowed_stdlib)

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 173)
        readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)

        for spec_id in (
            "SPEC-20261223-CORALBRICKS-HERMES-PRESET",
            "SPEC-20261220-HELIUM-HERMES-WORKER-SKILL",
        ):
            self.assertIn(spec_id, (REPO_ROOT / "MEMORY.md").read_text(encoding="utf-8"))
            self.assertIn(spec_id, (REPO_ROOT / "docs" / "Terukirdo_Trajectory.txt").read_text(encoding="utf-8"))
            self.assertIn(spec_id, (REPO_ROOT / "docs" / "handoff" / "current-state.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
