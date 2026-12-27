#!/usr/bin/env python3
"""
Deterministic Regression Suite for SPEC-20261224-HERMES-TELEMETRY-TUNING (AC-01..AC-07).

Verifies:
1. High-reasoning (`xhigh`/`max`/`ultra`) automatic wall/idle/max-turns scaling (`600s`/`300s`/`48`
   on `exec workspace-write`, `360s`/`240s` on read-only/review, `480s`/`300s` on `resume workspace-write`)
   with `0-diff` legacy defaults for standard reasoning and explicit CLI overrides.
2. ANSI-stripped `stderr` session-ID fallback extraction and malformed-banner immunity.
3. Recoverable `<session_key>.json` persistence on clean-integrity `408` idle-timeout and `502`
   upstream-turn-failed stops with subsequent warm `resume` continuation.
4. Zero session persistence on `403`/`422` out-of-scope-write, protected-path tampering, and `T12`
   forbidden-tool-invocation violations.
5. `--ignore-cr-at-eol` CRLF churn suppression, deterministic code-first untracked diff synthesis,
   binary omission notices, and `MAX_REVIEW_DIFF_BYTES` truncation in `build_bounded_review_prompt`.
6. Spec lock validation and disjointness of `CARD-HTUNE-KERNEL` / `CARD-HTUNE-CORAL` partitions.
7. `188` test badge alignment, `0-diff` across all `27` pre-`v1.6.3` baseline suites and Section 4.2
   protected files, `skills-manual.md` integrity, byte/frontmatter caps, stdlib AST purity, and hygiene.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"
HERMES_WORKER_PATH = HARNESS_DIR / "hermes_worker.py"
SPEC_PATH = REPO_ROOT / "docs" / "specs" / "20261224_hermes_telemetry_tuning.spec.md"
SPEC_VALIDATOR_REL = ".agents/skills/ultimate-make/scripts/validate_spec_lock.py"
SKILLS_MANUAL_PATH = REPO_ROOT / "docs" / "harness" / "skills-manual.md"
README_PATH = REPO_ROOT / "README.md"
MULTI_ENGINE_PATH = REPO_ROOT / "docs" / "harness" / "multi-engine-dispatch.md"
ROLES_SKILL_PATH = REPO_ROOT / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md"
SLASH_HERMES_SKILL_PATH = REPO_ROOT / "docs" / "harness" / "slash-skills" / "hermes" / "SKILL.md"

for _p in (str(HARNESS_DIR), str(HOOKS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_worker as hw  # noqa: E402
from validate_harness import (  # noqa: E402
    FENCE_RE,
    MD_LINK_RE,
    parse_frontmatter,
    validate_harness,
)

CARD_HTUNE_KERNEL_FILES: tuple[str, ...] = (
    "scripts/harness/hermes_worker.py",
    "tests/harness/test_cli_v163_alignment.py",
    ".agents/skills/terukirdo-roles/sub-skills/hermes-worker.md",
    ".agents/skills/terukirdo-roles/SKILL.md",
    "docs/harness/slash-skills/hermes/SKILL.md",
    "MEMORY.md",
    "docs/Terukirdo_Trajectory.txt",
    "docs/handoff/current-state.md",
)

CARD_HTUNE_CORAL_FILES: tuple[str, ...] = (
    "docs/harness/multi-engine-dispatch.md",
    "docs/harness/skills-manual.md",
    "README.md",
    "tests/harness/test_hermes_telemetry_tuning.py",
)

UNTOUCHED_27_BASELINE_TEST_FILES: tuple[str, ...] = (
    "test_agent_discovery.py",
    "test_cli_v157_alignment.py",
    "test_cli_v1512_neon_alignment.py",
    "test_cli_v1516_v58_alignment.py",
    "test_cli_v1520_sdk_alignment.py",
    "test_cli_v1523_sdk_alignment.py",
    "test_cli_v1529_sdk_alignment.py",
    "test_cli_v1530_sdk_alignment.py",
    "test_cli_v1532_sdk_alignment.py",
    "test_cli_v161_helium_alignment.py",
    "test_contracts.py",
    "test_coralbricks_hermes_preset.py",
    "test_delta_sync_custom_preservation.py",
    "test_document_references.py",
    "test_helium_codex_worker.py",
    "test_helium_hermes_worker.py",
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

SECTION_4_2_PROTECTED_FILES: tuple[str, ...] = (
    "scripts/harness/validate_harness.py",
    "scripts/harness/sync_harness.py",
    "scripts/harness/codex_worker.py",
    "scripts/hermes_disasm.py",
    "scripts/hermes_guest.py",
    ".agents/hooks/common.py",
    ".agents/hooks/pre_tool_use_policy.py",
    ".agents/hooks/post_tool_use_review.py",
    ".agents/hooks/stop_quality_gate.py",
    ".agents/hooks.json",
    ".agents/skills.json",
    ".agents/schemas/hermes_worker_envelope.schema.json",
    ".agents/schemas/hermes_review_verdict.schema.json",
    "AGENTS.md",
    ".agents/rules/safety.md",
    ".agents/rules/documentation.md",
    ".agents/rules/evidence.md",
    ".agents/rules/planning.md",
    "Terukirdo_Protocol_v6.0.md",
)

HTUNE_PRE_COMMIT_BASE_HEAD = "7453e4e928c9c9ddc52d29d7a8fc7895dd9d7172"
CLI_ALIGNMENT_KERNEL_SSOT_FILES = frozenset(
    {
        "scripts/harness/validate_harness.py",
        ".agents/hooks/pre_tool_use_policy.py",
        "AGENTS.md",
        ".agents/rules/safety.md",
        "Terukirdo_Protocol_v6.0.md",
    }
)

PERSONA_ROLES: tuple[str, ...] = (
    "agy-worker",
    "final-approach-control",
    "first-reviewer",
    "legion-commander",
    "legion-worker",
    "ralph-orchestrator",
    "tech-expert",
    "terukirdo-plan",
    "universal-final-controller",
)
PERSONA_FILES: tuple[str, ...] = tuple(
    f".agents/skills/terukirdo-roles/personas/{role}.md" for role in PERSONA_ROLES
)

LOCAL_FILE_URI_RE = re.compile(r"file:/{3}[A-Za-z0-9_./:\\-]+", re.IGNORECASE)

_MOCK_HERMES_TEMPLATE = r'''import json
import sys
import time
from pathlib import Path

STATE_DIR = Path(__STATE_DIR__)
argv = sys.argv[1:]
if "--version" in argv or "-V" in argv:
    sys.stdout.write("hermes-agent 1.0.7\n")
    sys.stdout.flush()
    sys.exit(0)

prompt = sys.stdin.buffer.read().decode("utf-8", errors="replace")
STATE_DIR.mkdir(parents=True, exist_ok=True)
with open(STATE_DIR / "calls.jsonl", "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"argv": argv, "prompt_head": prompt[:160]}) + "\n")

repo = Path.cwd()
resume_sid = argv[argv.index("--resume") + 1] if "--resume" in argv else None


def emit(ev):
    sys.stdout.write(json.dumps(ev) + "\n")
    sys.stdout.flush()


def emit_err(txt):
    sys.stderr.write(txt)
    sys.stderr.flush()


if "HTUNE_TIMEOUT_REC01" in prompt:
    (repo / "allowed.txt").write_text("updated-round1-rec01\n", encoding="utf-8")
    emit_err("\x1b[36mSession: local-rec01\x1b[0m\n")
    time.sleep(5.0)
    sys.exit(0)

if "HTUNE_TURNFAIL_REC02" in prompt:
    (repo / "allowed.txt").write_text("updated-round1-rec02\n", encoding="utf-8")
    emit_err("Session: local-rec02\n")
    sys.exit(1)

if "HTUNE_OUT_OF_SCOPE" in prompt:
    (repo / "allowed.txt").write_text("updated-out-of-scope\n", encoding="utf-8")
    (repo / "extra.txt").write_text("unauthorized\n", encoding="utf-8")
    emit_err("Session: local-bad01\n")
    emit({"type": "text", "text": "DONE"})
    sys.exit(0)

if "HTUNE_PROTECTED_TAMPER" in prompt:
    (repo / "AGENTS.md").write_text("# tampered\n", encoding="utf-8")
    emit_err("Session: local-bad02\n")
    emit({"type": "text", "text": "DONE"})
    sys.exit(0)

if "HTUNE_T12_TOOL" in prompt:
    emit_err("Session: local-bad03\n")
    emit({"type": "tool_use", "name": "x_search"})
    time.sleep(5.0)
    sys.exit(0)

sid = resume_sid or "20261224_120000_ht0001"
if "HermesReviewVerdict" in prompt or '"verdict"' in prompt:
    msg = json.dumps({"verdict": "PASS", "summary": "Clean diff", "findings": []})
else:
    msg = "HTUNE_OK"
emit({"type": "system", "subtype": "init", "session_id": sid})
emit({"type": "text", "text": msg})
emit({
    "type": "result",
    "session_id": sid,
    "exit_code": 0,
    "usage": {
        "input_tokens": 10,
        "cached_input_tokens": 2,
        "output_tokens": 4,
        "total_tokens": 14,
    },
})
sys.exit(0)
'''


def _git(repo_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.fsmonitor=false", *args],
        cwd=str(repo_dir),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _init_git_repo(repo_dir: Path, *, agents_md: bool = False) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-q")
    _git(repo_dir, "config", "user.email", "test@terukirdo.local")
    _git(repo_dir, "config", "user.name", "Terukirdo Test")
    _git(repo_dir, "config", "core.autocrlf", "false")
    (repo_dir / "allowed.txt").write_text("baseline\n", encoding="utf-8")
    if agents_md:
        (repo_dir / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")
    _git(repo_dir, "add", ".")
    _git(repo_dir, "commit", "-q", "-m", "init")


def _write_mock_hermes_script(script_path: Path, state_dir: Path) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    code = _MOCK_HERMES_TEMPLATE.replace("__STATE_DIR__", repr(str(state_dir)))
    script_path.write_text(code, encoding="utf-8")


def _read_calls(state_dir: Path) -> list[dict[str, object]]:
    calls_path = state_dir / "calls.jsonl"
    if not calls_path.is_file():
        return []
    return [
        json.loads(line)
        for line in calls_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _last_argv(state_dir: Path) -> list[str]:
    calls = _read_calls(state_dir)
    if not calls:
        return []
    return list(calls[-1]["argv"])  # type: ignore[arg-type]


def _session_record_path(store_dir: Path, repo_dir: Path, slug: str) -> Path:
    return store_dir / f"{hw.session_record_key(hw._norm_cmp_path(repo_dir), slug)}.json"


class TestHermesTelemetryTuning(unittest.TestCase):
    def test_01_high_reasoning_budget_and_48_turn_scaling_vs_standard_defaults_and_overrides(self) -> None:
        self.assertEqual(hw.HIGH_REASONING_EFFORTS, frozenset({"xhigh", "max", "ultra"}))
        self.assertEqual(hw.HIGH_REASONING_WORKSPACE_WRITE_DEFAULT_TURNS, 48)

        budget_cases = (
            ("exec", "workspace-write", "max", (600.0, 300.0)),
            ("exec", "read-only", "xhigh", (360.0, 240.0)),
            ("review", "read-only", "max", (360.0, 240.0)),
            ("resume", "workspace-write", "ultra", (480.0, 300.0)),
            ("exec", "workspace-write", "medium", (300.0, 150.0)),
        )
        for mode, sandbox, reasoning, expected in budget_cases:
            with self.subTest(mode=mode, sandbox=sandbox, reasoning=reasoning):
                self.assertEqual(
                    hw._resolve_budgets(mode, None, None, reasoning=reasoning, sandbox=sandbox),
                    expected,
                )

        # Standard legacy defaults stay unchanged when reasoning is omitted.
        self.assertEqual(hw._resolve_budgets("exec", None, None), (300.0, 150.0))
        self.assertEqual(hw._resolve_budgets("review", None, None), (180.0, 90.0))

        # Explicit CLI --timeout/--idle-timeout overrides always win.
        self.assertEqual(
            hw._resolve_budgets("exec", 120.0, 45.0, reasoning="max", sandbox="workspace-write"),
            (120.0, 45.0),
        )
        self.assertEqual(
            hw._resolve_budgets("exec", 120.0, 45.0, reasoning="medium", sandbox="workspace-write"),
            (120.0, 45.0),
        )

        # Exceeding the per-mode hard max_wall raises 400 / exit_code 1.
        for mode, raw_wall, sandbox in (
            ("exec", 901.0, "workspace-write"),
            ("review", 601.0, "read-only"),
        ):
            with self.subTest(mode=mode, raw_wall=raw_wall):
                with self.assertRaises(hw.HermesWorkerError) as bad_budget_ctx:
                    hw._resolve_budgets(mode, raw_wall, None, reasoning="max", sandbox=sandbox)
                self.assertEqual(bad_budget_ctx.exception.status, 400)
                self.assertEqual(bad_budget_ctx.exception.exit_code, 1)

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            store = td_p / "store"
            state = td_p / "mock_state"
            mock_py = td_p / "mock_hermes.py"
            _init_git_repo(repo)
            _write_mock_hermes_script(mock_py, state)
            base = [
                "--cwd",
                str(repo),
                "--store-dir",
                str(store),
                "--hermes-bin",
                str(mock_py),
            ]

            def flag_value(argv: list[str], flag: str) -> str:
                self.assertIn(flag, argv, f"Missing {flag} in argv: {argv}")
                return argv[argv.index(flag) + 1]

            # (a) coral exec workspace-write -> 48 turns, reasoning max
            ec, env_d, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--preset",
                    "coral",
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "allowed.txt",
                    *base,
                    "-p",
                    "HTUNE_ARG_CORAL",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec, 0, env_d)
            argv = _last_argv(state)
            self.assertEqual(flag_value(argv, "--max-turns"), "48")
            self.assertEqual(flag_value(argv, "--reasoning"), "max")
            self.assertIn("--yolo", argv)

            # (b) qwen --reasoning xhigh exec read-only -> 1 turn
            ec, env_d, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--preset",
                    "qwen",
                    "--reasoning",
                    "xhigh",
                    "-s",
                    "read-only",
                    *base,
                    "-p",
                    "HTUNE_ARG_QWEN",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec, 0, env_d)
            argv = _last_argv(state)
            self.assertEqual(flag_value(argv, "--max-turns"), "1")
            self.assertEqual(flag_value(argv, "--reasoning"), "xhigh")

            # (c) coral review --uncommitted -> 1 turn
            ec, env_d, _, _ = hw.run_hermes_worker(
                [
                    "review",
                    "--preset",
                    "coral",
                    "--uncommitted",
                    *base,
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec, 0, env_d)
            self.assertEqual(env_d["structured_output"]["verdict"], "PASS")
            argv = _last_argv(state)
            self.assertEqual(flag_value(argv, "--max-turns"), "1")
            self.assertEqual(flag_value(argv, "--reasoning"), "max")

            # (d) resume without --preset/--reasoning restores frozen coral workspace-write 48 turns
            ec, env_d, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--preset",
                    "coral",
                    "--session",
                    "argv-res",
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "allowed.txt",
                    *base,
                    "-p",
                    "HTUNE_ARG_SEED",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec, 0, env_d)
            seed_argv = _last_argv(state)
            self.assertEqual(flag_value(seed_argv, "--max-turns"), "48")
            rec_path = _session_record_path(store, repo, "argv-res")
            self.assertTrue(rec_path.is_file())
            rec_data = json.loads(rec_path.read_text(encoding="utf-8"))
            self.assertEqual(rec_data["reasoning"], "max")
            self.assertEqual(rec_data["sandbox"], "workspace-write")
            self.assertEqual(rec_data["max_turns"], 48)

            ec, env_res, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--session",
                    "argv-res",
                    *base,
                    "-p",
                    "HTUNE_ARG_RESUME",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec, 0, env_res)
            self.assertEqual(env_res["round"], 2)
            self.assertEqual(env_res["preset"], "coral")
            self.assertEqual(env_res["sandbox"], "workspace-write")
            resume_argv = _last_argv(state)
            self.assertEqual(resume_argv[:2], ["-p", "uc790-ub3d9-01-ud300"])
            self.assertEqual(flag_value(resume_argv, "--reasoning"), "max")
            self.assertEqual(flag_value(resume_argv, "--max-turns"), "48")
            self.assertEqual(flag_value(resume_argv, "--resume"), env_d["hermes_session_id"])

            # (e) deepseek (medium) exec workspace-write preserves legacy 25 turns
            ec, env_d, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--preset",
                    "deepseek",
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "allowed.txt",
                    *base,
                    "-p",
                    "HTUNE_ARG_DEEPSEEK",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec, 0, env_d)
            argv = _last_argv(state)
            self.assertEqual(flag_value(argv, "--max-turns"), "25")
            self.assertEqual(flag_value(argv, "--reasoning"), "medium")

            # (f) explicit CLI overrides win on coral workspace-write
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
                    "120",
                    "--idle-timeout",
                    "45",
                    "--max-turns",
                    "12",
                    *base,
                    "-p",
                    "HTUNE_ARG_OVERRIDE",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec, 0, env_d)
            argv = _last_argv(state)
            self.assertEqual(flag_value(argv, "--max-turns"), "12")
            self.assertEqual(flag_value(argv, "--reasoning"), "max")

    def test_02_ansi_stripped_stderr_session_id_fallback_and_malformed_banner_immunity(self) -> None:
        self.assertEqual(
            hw._extract_stderr_session_id("\x1b[36mSession: local-20261224_cb99ff\x1b[0m\r\n"),
            "local-20261224_cb99ff",
        )
        self.assertEqual(
            hw._extract_stderr_session_id("session_id: 20261224_120000_ab12cd\n"),
            "20261224_120000_ab12cd",
        )
        for malformed in (
            "Error: connection reset\n",
            "Session: ../evil\n",
            "Session: token1 extra_token\n",
        ):
            with self.subTest(stderr=malformed):
                self.assertIsNone(hw._extract_stderr_session_id(malformed))

    def test_03_recoverable_session_persistence_on_clean_408_and_502_with_warm_resume(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)

            # Scenario (a): clean-integrity 408 idle-timeout persists session record for warm resume.
            repo_a = td_p / "repo_a"
            store_a = td_p / "store_a"
            state_a = td_p / "state_a"
            mock_a = td_p / "mock_hermes_a.py"
            _init_git_repo(repo_a)
            _write_mock_hermes_script(mock_a, state_a)
            base_a = [
                "--cwd",
                str(repo_a),
                "--store-dir",
                str(store_a),
                "--hermes-bin",
                str(mock_a),
            ]
            ec_a1, env_a1, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--preset",
                    "coral",
                    "--session",
                    "rec-s1",
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "allowed.txt",
                    "--idle-timeout",
                    "0.6",
                    *base_a,
                    "-p",
                    "HTUNE_TIMEOUT_REC01",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_a1, 3, env_a1)
            self.assertEqual(env_a1["status"], 408)
            self.assertEqual(env_a1["exit_code"], 3)
            self.assertEqual(env_a1["hermes_session_id"], "local-rec01")
            self.assertEqual(env_a1["changed_files"], ["allowed.txt"])
            rec_a_path = _session_record_path(store_a, repo_a, "rec-s1")
            self.assertTrue(rec_a_path.is_file())
            rec_a_data = json.loads(rec_a_path.read_text(encoding="utf-8"))
            self.assertEqual(rec_a_data["round_count"], 1)
            self.assertEqual(rec_a_data["max_turns"], 48)
            self.assertEqual(rec_a_data["hermes_session_id"], "local-rec01")

            ec_a2, env_a2, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--session",
                    "rec-s1",
                    *base_a,
                    "-p",
                    "HTUNE_REC01_RESUME finish remaining work",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_a2, 0, env_a2)
            self.assertIs(env_a2["ok"], True)
            self.assertEqual(env_a2["round"], 2)
            resume_a_argv = _last_argv(state_a)
            self.assertEqual(resume_a_argv[:2], ["-p", "uc790-ub3d9-01-ud300"])
            self.assertIn("--resume", resume_a_argv)
            self.assertEqual(resume_a_argv[resume_a_argv.index("--resume") + 1], "local-rec01")
            self.assertEqual(resume_a_argv[resume_a_argv.index("--reasoning") + 1], "max")
            self.assertEqual(resume_a_argv[resume_a_argv.index("--max-turns") + 1], "48")

            # Scenario (b): clean-integrity 502 upstream-turn-failed persists session record for warm resume.
            repo_b = td_p / "repo_b"
            store_b = td_p / "store_b"
            state_b = td_p / "state_b"
            mock_b = td_p / "mock_hermes_b.py"
            _init_git_repo(repo_b)
            _write_mock_hermes_script(mock_b, state_b)
            base_b = [
                "--cwd",
                str(repo_b),
                "--store-dir",
                str(store_b),
                "--hermes-bin",
                str(mock_b),
            ]
            ec_b1, env_b1, _, _ = hw.run_hermes_worker(
                [
                    "exec",
                    "--preset",
                    "coral",
                    "--session",
                    "rec-s2",
                    "--sandbox",
                    "workspace-write",
                    "--allowed-file",
                    "allowed.txt",
                    *base_b,
                    "-p",
                    "HTUNE_TURNFAIL_REC02",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_b1, 4, env_b1)
            self.assertEqual(env_b1["status"], 502)
            self.assertEqual(env_b1["exit_code"], 4)
            self.assertEqual(env_b1["hermes_session_id"], "local-rec02")
            self.assertEqual(env_b1["changed_files"], ["allowed.txt"])
            rec_b_path = _session_record_path(store_b, repo_b, "rec-s2")
            self.assertTrue(rec_b_path.is_file())
            rec_b_data = json.loads(rec_b_path.read_text(encoding="utf-8"))
            self.assertEqual(rec_b_data["round_count"], 1)
            self.assertEqual(rec_b_data["max_turns"], 48)
            self.assertEqual(rec_b_data["hermes_session_id"], "local-rec02")

            ec_b2, env_b2, _, _ = hw.run_hermes_worker(
                [
                    "resume",
                    "--session",
                    "rec-s2",
                    *base_b,
                    "-p",
                    "HTUNE_REC02_RESUME finish remaining work",
                ],
                _allow_test_script=True,
            )
            self.assertEqual(ec_b2, 0, env_b2)
            self.assertIs(env_b2["ok"], True)
            self.assertEqual(env_b2["round"], 2)

    def test_04_zero_session_persistence_on_403_out_of_scope_protected_tamper_and_t12_violations(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)

            def run_bad(
                slug: str,
                extra_args: list[str],
                prompt: str,
                *,
                agents_md: bool = False,
            ) -> tuple[int, dict[str, object], Path, Path]:
                repo = td_p / f"repo_{slug}"
                store = td_p / f"store_{slug}"
                state = td_p / f"state_{slug}"
                mock_py = td_p / f"mock_{slug}.py"
                _init_git_repo(repo, agents_md=agents_md)
                _write_mock_hermes_script(mock_py, state)
                ec, env_d, _, _ = hw.run_hermes_worker(
                    [
                        "exec",
                        "--preset",
                        "coral",
                        "--session",
                        slug,
                        *extra_args,
                        "--cwd",
                        str(repo),
                        "--store-dir",
                        str(store),
                        "--hermes-bin",
                        str(mock_py),
                        "-p",
                        prompt,
                    ],
                    _allow_test_script=True,
                )
                return ec, env_d, store, repo

            # (a) out-of-scope-write
            ec_a, env_a, store_a, repo_a = run_bad(
                "bad-s1",
                ["--sandbox", "workspace-write", "--allowed-file", "allowed.txt"],
                "HTUNE_OUT_OF_SCOPE",
            )
            self.assertEqual(ec_a, 4, env_a)
            self.assertIn("out-of-scope-write", str(env_a["type"]))
            self.assertEqual(env_a["hermes_session_id"], "local-bad01")
            self.assertFalse(_session_record_path(store_a, repo_a, "bad-s1").exists())

            # (b) protected-path-violation (AGENTS.md tamper)
            ec_b, env_b, store_b, repo_b = run_bad(
                "bad-s2",
                ["--sandbox", "workspace-write", "--allowed-file", "allowed.txt"],
                "HTUNE_PROTECTED_TAMPER",
                agents_md=True,
            )
            self.assertEqual(ec_b, 4, env_b)
            self.assertEqual(env_b["status"], 403)
            self.assertIn("protected-path-violation", str(env_b["type"]))
            self.assertEqual(env_b["hermes_session_id"], "local-bad02")
            self.assertFalse(_session_record_path(store_b, repo_b, "bad-s2").exists())

            # (c) T12 forbidden-tool-invocation in read-only mode
            ec_c, env_c, store_c, repo_c = run_bad(
                "bad-s3",
                ["-s", "read-only"],
                "HTUNE_T12_TOOL",
            )
            self.assertEqual(ec_c, 4, env_c)
            self.assertEqual(env_c["status"], 403)
            self.assertIn("forbidden-tool-invocation", str(env_c["type"]))
            self.assertEqual(env_c["hermes_session_id"], "local-bad03")
            self.assertFalse(_session_record_path(store_c, repo_c, "bad-s3").exists())

    def test_05_ignore_cr_at_eol_crlf_suppression_and_code_first_untracked_diff_synthesis(self) -> None:
        self.assertEqual(hw.MAX_REVIEW_DIFF_BYTES, 96 * 1024)

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            repo = td_p / "repo"
            hooks = td_p / "empty_hooks"
            hooks.mkdir()
            repo.mkdir()
            _git(repo, "init", "-q")
            _git(repo, "config", "user.email", "test@terukirdo.local")
            _git(repo, "config", "user.name", "Terukirdo Test")
            _git(repo, "config", "core.autocrlf", "false")

            tracked_lines = [f"LINE_{i:04d} = {i}\n" for i in range(1, 1001)]
            (repo / "tracked.py").write_bytes("".join(tracked_lines).encode("utf-8"))
            (repo / ".gitignore").write_text("ignored.log\n", encoding="utf-8")
            _git(repo, "add", "tracked.py", ".gitignore")
            _git(repo, "commit", "-q", "-m", "init")

            wt_lines: list[str] = []
            for i in range(1, 1001):
                line = f"LINE_{i:04d} = {i}"
                if i == 500:
                    line = "LINE_0500 = 50000"
                wt_lines.append(line + "\r\n")
            (repo / "tracked.py").write_bytes("".join(wt_lines).encode("utf-8"))
            (repo / "z_doc.md").write_text("# Doc\n\nUnicode: 한글\n", encoding="utf-8")
            (repo / "a_module.py").write_text("VALUE = 1\n", encoding="utf-8")
            (repo / "blob.bin").write_bytes(b"\x00\x01\x02\x03")
            (repo / "ignored.log").write_text("ignored line\n", encoding="utf-8")

            prompt = hw.build_bounded_review_prompt(repo, hooks, uncommitted=True)

            tracked_match = re.search(
                r"diff --git a/tracked\.py b/tracked\.py\n([\s\S]*?)(?=\ndiff --git |\Z)",
                prompt,
            )
            self.assertIsNotNone(tracked_match)
            assert tracked_match is not None
            tracked_diff = tracked_match.group(1)
            self.assertEqual(len(re.findall(r"^@@ ", tracked_diff, re.MULTILINE)), 1)
            self.assertIn("LINE_0500 = 50000", tracked_diff)
            self.assertNotIn("LINE_0001", prompt)
            self.assertNotIn("LINE_0999", prompt)
            self.assertNotIn("ignored.log", prompt)

            a_pos = prompt.find("+++ b/a_module.py")
            z_pos = prompt.find("+++ b/z_doc.md")
            self.assertNotEqual(a_pos, -1)
            self.assertNotEqual(z_pos, -1)
            self.assertLess(a_pos, z_pos)
            self.assertIn("Binary untracked file blob.bin (4 bytes) omitted", prompt)
            self.assertNotIn("\x00", prompt)
            self.assertNotIn(b"\x00", prompt.encode("utf-8"))

            # Huge untracked file respects MAX_REVIEW_DIFF_BYTES truncation cleanly.
            with tempfile.TemporaryDirectory() as td2:
                td2_p = Path(td2)
                repo2 = td2_p / "repo"
                hooks2 = td2_p / "empty_hooks"
                hooks2.mkdir()
                repo2.mkdir()
                _git(repo2, "init", "-q")
                _git(repo2, "config", "user.email", "test@terukirdo.local")
                _git(repo2, "config", "user.name", "Terukirdo Test")
                _git(repo2, "config", "core.autocrlf", "false")
                (repo2 / "seed.txt").write_text("seed\n", encoding="utf-8")
                _git(repo2, "add", "seed.txt")
                _git(repo2, "commit", "-q", "-m", "init")
                huge_lines = [f"HUGE_{i:05d} = {i}\n" for i in range(1, 12001)]
                (repo2 / "huge_module.py").write_bytes("".join(huge_lines).encode("utf-8"))

                huge_prompt = hw.build_bounded_review_prompt(repo2, hooks2, uncommitted=True)
                self.assertIn("...[diff truncated at 96 KiB]...", huge_prompt)
                self.assertIn("HUGE_00001", huge_prompt)
                self.assertLess(len(huge_prompt.encode("utf-8")), hw.MAX_REVIEW_DIFF_BYTES + 16384)

    def test_06_partition_disjointness_and_spec_lock_validation(self) -> None:
        self.assertTrue(SPEC_PATH.is_file())
        spec_res = subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                SPEC_VALIDATOR_REL,
                "--spec",
                "docs/specs/20261224_hermes_telemetry_tuning.spec.md",
            ],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(spec_res.returncode, 0, f"{spec_res.stdout}\n{spec_res.stderr}")

        kernel = set(CARD_HTUNE_KERNEL_FILES)
        coral = set(CARD_HTUNE_CORAL_FILES)
        self.assertEqual(len(CARD_HTUNE_KERNEL_FILES), 8)
        self.assertEqual(len(CARD_HTUNE_CORAL_FILES), 4)
        self.assertEqual(len(kernel), 8)
        self.assertEqual(len(coral), 4)
        self.assertTrue(kernel.isdisjoint(coral))
        for rel in sorted(kernel | coral):
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Partition path missing on disk: {rel}")

        protected_files = set(hw.PERMANENT_PROTECTED_FILES)
        protected_dirs = tuple(hw.PERMANENT_PROTECTED_DIRS)
        self.assertTrue(protected_files)
        self.assertTrue(protected_dirs)
        for rel in sorted(coral):
            self.assertNotIn(
                rel,
                protected_files,
                f"CARD-HTUNE-CORAL file overlaps PERMANENT_PROTECTED_FILES: {rel}",
            )
            for protected_dir in protected_dirs:
                self.assertFalse(
                    rel.startswith(f"{protected_dir}/"),
                    f"CARD-HTUNE-CORAL file is under PERMANENT_PROTECTED_DIRS '{protected_dir}': {rel}",
                )

    def test_07_188_badge_27_pre_v163_zero_diff_skills_manual_integrity_and_stdlib_ast(self) -> None:
        self.assertEqual(validate_harness(strict=True, base_dir=str(REPO_ROOT)), [])

        discovered_total = (
            unittest.TestLoader()
            .discover(
                str(REPO_ROOT / "tests" / "harness"),
                pattern="test_*.py",
                top_level_dir=str(REPO_ROOT / "tests" / "harness"),
            )
            .countTestCases()
        )
        self.assertGreaterEqual(discovered_total, 188)
        readme_text = README_PATH.read_text(encoding="utf-8")
        self.assertIn(f"Harness_Tests-{discovered_total}_Passed", readme_text)

        manual_raw = SKILLS_MANUAL_PATH.read_bytes()
        self.assertFalse(manual_raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM forbidden in skills-manual.md")
        manual_text = manual_raw.decode("utf-8")
        for idx in range(1, 23):
            self.assertIsNotNone(
                re.search(rf"^###\s+{idx}\)\s+", manual_text, re.MULTILINE),
                f"Missing dedicated section heading '### {idx})' in skills-manual.md",
            )

        lines_outside_fences: list[str] = []
        in_fence = False
        fence_ticks = ""
        for ln in manual_text.splitlines():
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
        self.assertGreaterEqual(link_count, 90, "Expected >= 90 verified relative links in skills-manual.md")

        roles_text = ROLES_SKILL_PATH.read_text(encoding="utf-8")
        _, roles_body = parse_frontmatter(roles_text)
        self.assertLess(len(roles_body.lstrip().encode("utf-8")), 24000)

        slash_text = SLASH_HERMES_SKILL_PATH.read_text(encoding="utf-8")
        m_fm = re.match(r"\A---\r?\n([\s\S]*?)\r?\n---", slash_text)
        self.assertIsNotNone(m_fm)
        assert m_fm is not None
        self.assertLessEqual(len(m_fm.group(0).encode("utf-8")), 450)

        multi_text = MULTI_ENGINE_PATH.read_text(encoding="utf-8")
        self.assertEqual(multi_text.count("gemini-pro-orchestrator-argon"), 0)

        allowed_stdlib = set(sys.stdlib_module_names)
        hw_tree = ast.parse(HERMES_WORKER_PATH.read_text(encoding="utf-8"), filename="hermes_worker.py")
        for node in ast.walk(hw_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(
                        alias.name.split(".")[0],
                        allowed_stdlib,
                        f"Non-stdlib import '{alias.name}' in scripts/harness/hermes_worker.py",
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertIn(
                    node.module.split(".")[0],
                    allowed_stdlib,
                    f"Non-stdlib from-import '{node.module}' in scripts/harness/hermes_worker.py",
                )

        for rel in CARD_HTUNE_KERNEL_FILES + CARD_HTUNE_CORAL_FILES:
            raw_b = (REPO_ROOT / rel).read_bytes()
            self.assertFalse(raw_b.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM detected in {rel}")
            text = raw_b.decode("utf-8")
            self.assertEqual(
                LOCAL_FILE_URI_RE.findall(text),
                [],
                f"Three-slash file URI detected in {rel}",
            )

        head_res = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "rev-parse", "HEAD"],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(head_res.returncode, 0, head_res.stderr)
        head_sha = head_res.stdout.strip()
        effective_section_4_2 = (
            SECTION_4_2_PROTECTED_FILES
            if head_sha == HTUNE_PRE_COMMIT_BASE_HEAD
            else tuple(
                p for p in SECTION_4_2_PROTECTED_FILES if p not in CLI_ALIGNMENT_KERNEL_SSOT_FILES
            )
        )

        zero_diff_paths = [
            *(f"tests/harness/{fname}" for fname in UNTOUCHED_27_BASELINE_TEST_FILES),
            *effective_section_4_2,
            *PERSONA_FILES,
        ]
        self.assertEqual(len(UNTOUCHED_27_BASELINE_TEST_FILES), 27)
        self.assertEqual(len(PERSONA_FILES), 9)
        for rel in zero_diff_paths:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing protected 0-diff path: {rel}")

        diff_res = subprocess.run(
            [
                "git",
                "-c",
                "core.fsmonitor=false",
                "diff",
                "--name-only",
                "HEAD",
                "--",
                *zero_diff_paths,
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
        self.assertEqual(
            modified,
            [],
            f"Protected 0-diff files modified against HEAD: {modified}",
        )


if __name__ == "__main__":
    unittest.main()
