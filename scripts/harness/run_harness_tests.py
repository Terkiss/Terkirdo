#!/usr/bin/env python3
"""
Terukirdo v6.1 Method-Sharded Parallel Harness Test Runner (< 60.0s Hard Cap).

Discovers every unittest TestCase method (TestCase.id()) fail-closed, partitions
Phase 1 (LPT-scheduled parallel worker pool with isolated per-worker TEMP/TMP)
from Phase 2 (strictly solo max_workers=1 latency-sensitive lane), enforces
per-test timeouts and global hard-cap deadlines, supports --fail-fast, and emits
deterministic JSON summaries using 100% Python stdlib with zero bytecode output.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_START_DIR = REPO_ROOT / "tests" / "harness"
DEFAULT_TOP_LEVEL_DIR = REPO_ROOT / "tests" / "harness"
DEFAULT_TIMINGS_FILE = REPO_ROOT / ".agents" / "state" / "harness_test_timings.json"
DEFAULT_TARGET_MS = 45000.0

MODULE_LPT_WEIGHTS: dict[str, float] = {
    "test_codex_worker": 100.0,
    "test_hermes_worker_and_coral": 95.0,
    "test_sync_harness": 90.0,
    "test_pre_tool_security": 85.0,
    "test_catalog_and_plugin_security": 80.0,
    "test_legion_orchestration": 75.0,
    "test_multi_engine_review_and_guest": 70.0,
    "test_cross_review_gate": 65.0,
    "test_test_runner": 60.0,
    "test_post_and_stop_hooks": 55.0,
    "test_contract_schemas_and_docs": 50.0,
    "test_facade_and_latency": 45.0,
}

# Deterministic cold-cache method-level LPT weight hints (ms) so known heavy tests
# launch at the front of the Phase 1 queue when harness_test_timings.json is absent.
# Precedence: timings_ms (cache) > METHOD_LPT_WEIGHT_HINTS > MODULE_LPT_WEIGHTS.
METHOD_LPT_WEIGHT_HINTS: dict[str, float] = {
    "test_codex_worker.TestCodexWorker.test_05_integrity_audit_allowed_files_pre_dirty_preservation_and_git_tamper_halt": 32000.0,
    "test_hermes_worker_and_coral.TestHermesWorkerAndCoral.test_10_high_reasoning_48_turn_scaling_and_recoverable_408_502_vs_403_persistence": 28000.0,
    "test_hermes_worker_and_coral.TestHermesWorkerAndCoral.test_09_ac08_coralbricks_klock_serialization_dead_holder_recovery_and_409_contention": 22000.0,
    "test_hermes_worker_and_coral.TestHermesWorkerAndCoral.test_05_pre_post_sha256_integrity_audit_and_git_config_halt": 20000.0,
    "test_hermes_worker_and_coral.TestHermesWorkerAndCoral.test_06_t12_kill_switch_forbidden_toolset_watchdog_and_quiescence": 18000.0,
    "test_codex_worker.TestCodexWorker.test_06_timeout_watchdog_subagent_kill_switch_and_grandchild_tree_termination": 17000.0,
    "test_post_and_stop_hooks.TestPostAndStopHooks.test_04_stop_hook_dual_mode_protojson_quotepath_utf8_child_skip_and_fail_closed_diff": 16000.0,
    "test_post_and_stop_hooks.TestPostAndStopHooks.test_06_standalone_brain_scratch_isolation_across_hooks": 15000.0,
    "test_catalog_and_plugin_security.TestCatalogAndPluginSecurity.test_02_canonical_live_agy_version_models_and_plugin_validate_strict": 14000.0,
    "test_multi_engine_review_and_guest.TestMultiEngineReviewAndGuest.test_04_multi_engine_review_zero_temp_fanout_sarif_dedup_and_demotion": 13000.0,
    "test_legion_orchestration.TestLegionOrchestration.test_06_octa_ralph_8_process_concurrent_stress": 12500.0,
}

_SKIPPED_RE = re.compile(r"\bOK\s*\([^)]*skipped=(\d+)", re.IGNORECASE)


def _default_workers() -> int:
    return min(8, max(2, os.cpu_count() or 4))


class _RunnerArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        sys.stderr.write(f"{self.prog}: error: {message}\n")
        raise SystemExit(2)


def _is_failed_discovery_test(test: unittest.TestCase) -> bool:
    failed_cls = getattr(unittest.loader, "_FailedTest", None)
    if failed_cls is not None and isinstance(test, failed_cls):
        return True
    if test.__class__.__name__ == "_FailedTest":
        return True
    try:
        tid = test.id()
    except Exception:
        return True
    return tid.startswith("unittest.loader._FailedTest.")


def _extract_failed_discovery_excerpt(test: unittest.TestCase) -> str:
    exc = getattr(test, "_exception", None)
    if exc is not None:
        return f"{type(exc).__name__}: {exc}"[:800]
    return f"Failed test discovery: {test.id()}"[:800]


def _is_latency_sensitive(test: unittest.TestCase) -> bool:
    if getattr(test, "_latency_sensitive", False):
        return True
    if getattr(test.__class__, "_latency_sensitive", False):
        return True
    method_name = getattr(test, "_testMethodName", "")
    if isinstance(method_name, str) and method_name:
        method_obj = getattr(test.__class__, method_name, None)
        if getattr(method_obj, "_latency_sensitive", False):
            return True
        if "latency" in method_name.lower():
            return True
    return False


def _flatten_suite(
    suite: unittest.TestSuite,
    out_tests: list[tuple[str, bool]],
    discovery_failures: list[dict],
) -> None:
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            _flatten_suite(item, out_tests, discovery_failures)
        elif isinstance(item, unittest.TestCase):
            if _is_failed_discovery_test(item):
                discovery_failures.append(
                    {
                        "test_id": item.id(),
                        "status": "discovery_error",
                        "duration_ms": 0.0,
                        "returncode": 1,
                        "excerpt": _extract_failed_discovery_excerpt(item),
                    }
                )
            else:
                out_tests.append((item.id(), _is_latency_sensitive(item)))


def discover_test_methods(
    start_dir: Path,
    top_level_dir: Path,
    pattern: str,
    filter_substr: str | None = None,
) -> tuple[list[tuple[str, bool]], list[dict]]:
    if not start_dir.is_dir():
        return [], [
            {
                "test_id": "<discovery>",
                "status": "discovery_error",
                "duration_ms": 0.0,
                "returncode": 1,
                "excerpt": f"Start directory does not exist: {start_dir}",
            }
        ]
    if not top_level_dir.is_dir():
        return [], [
            {
                "test_id": "<discovery>",
                "status": "discovery_error",
                "duration_ms": 0.0,
                "returncode": 1,
                "excerpt": f"Top-level directory does not exist: {top_level_dir}",
            }
        ]

    loader = unittest.TestLoader()
    discovery_failures: list[dict] = []
    discovered: list[tuple[str, bool]] = []
    try:
        suite = loader.discover(
            start_dir=str(start_dir),
            pattern=pattern,
            top_level_dir=str(top_level_dir),
        )
    except Exception as exc:
        return [], [
            {
                "test_id": "<discovery>",
                "status": "discovery_error",
                "duration_ms": 0.0,
                "returncode": 1,
                "excerpt": f"Discovery exception ({type(exc).__name__}): {exc}"[:800],
            }
        ]

    _flatten_suite(suite, discovered, discovery_failures)

    for err in getattr(loader, "errors", []) or []:
        discovery_failures.append(
            {
                "test_id": "<loader.errors>",
                "status": "discovery_error",
                "duration_ms": 0.0,
                "returncode": 1,
                "excerpt": str(err)[:800],
            }
        )

    if filter_substr:
        discovered = [pair for pair in discovered if filter_substr in pair[0]]

    # Deduplicate while preserving deterministic order
    seen: set[str] = set()
    unique_discovered: list[tuple[str, bool]] = []
    for tid, is_lat in sorted(discovered, key=lambda x: x[0]):
        if tid not in seen:
            seen.add(tid)
            unique_discovered.append((tid, is_lat))

    return unique_discovered, discovery_failures


def _load_optional_timings(timings_path: Path) -> dict[str, float]:
    if not timings_path.is_file():
        return {}
    try:
        raw = json.loads(timings_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(raw, dict):
        return {}
    out: dict[str, float] = {}
    for key, val in raw.items():
        if isinstance(key, str) and isinstance(val, (int, float)) and val >= 0:
            out[key] = float(val)
    return out


def schedule_lpt(test_ids: list[str], timings_ms: dict[str, float]) -> list[str]:
    def _sort_key(tid: str) -> tuple[float, str]:
        mod_name = tid.split(".", 1)[0]
        if tid in timings_ms:
            weight = timings_ms[tid]
        elif tid in METHOD_LPT_WEIGHT_HINTS:
            weight = METHOD_LPT_WEIGHT_HINTS[tid]
        else:
            weight = MODULE_LPT_WEIGHTS.get(mod_name, 30.0) * 100.0
        return (-weight, tid)

    return sorted(test_ids, key=_sort_key)


def _terminate_proc_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5.0,
                check=False,
            )
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        pass
    try:
        if proc.poll() is None:
            proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=2.0)
    except Exception:
        pass


def _tail_excerpt(stdout_text: str, stderr_text: str, max_chars: int = 800) -> str:
    combined = (stderr_text or "").strip()
    if stdout_text and stdout_text.strip():
        if combined:
            combined = f"{combined}\n--- stdout ---\n{stdout_text.strip()}"
        else:
            combined = stdout_text.strip()
    if len(combined) <= max_chars:
        return combined
    return "..." + combined[-(max_chars - 3) :]


def _run_single_test(
    test_id: str,
    lane: str,
    worker_idx: int,
    run_root: Path,
    top_level_dir: Path,
    timeout_per_test: float,
    deadline: float,
    stop_event: threading.Event,
    active_procs_lock: threading.Lock,
    active_procs: set[subprocess.Popen],
) -> dict:
    if stop_event.is_set():
        return {
            "test_id": test_id,
            "lane": lane,
            "status": "cancelled",
            "duration_ms": 0.0,
            "returncode": 0,
            "excerpt": "",
        }

    now = time.monotonic()
    remaining = deadline - now
    if remaining <= 0.05:
        return {
            "test_id": test_id,
            "lane": lane,
            "status": "timed_out",
            "duration_ms": 0.0,
            "returncode": 124,
            "excerpt": "Global hard-cap deadline exceeded before test launch.",
        }

    eff_timeout = min(timeout_per_test, remaining)
    work_tmp = run_root / f"w_{worker_idx}"
    work_tmp.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    tmp_str = str(work_tmp)
    env["TEMP"] = tmp_str
    env["TMP"] = tmp_str
    env["TMPDIR"] = tmp_str
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    env["TERUKIRDO_DISABLE_TELEMETRY"] = "1"

    top_str = str(top_level_dir.resolve())
    prev_pypath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{top_str}{os.pathsep}{prev_pypath}" if prev_pypath else top_str

    cmd = [sys.executable, "-X", "utf8", "-B", "-m", "unittest", test_id]
    popen_kwargs: dict = {
        "cwd": str(REPO_ROOT),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True

    t_start = time.monotonic()
    proc: subprocess.Popen | None = None
    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
        with active_procs_lock:
            if stop_event.is_set():
                _terminate_proc_tree(proc)
                return {
                    "test_id": test_id,
                    "lane": lane,
                    "status": "cancelled",
                    "duration_ms": round((time.monotonic() - t_start) * 1000.0, 2),
                    "returncode": 0,
                    "excerpt": "",
                }
            active_procs.add(proc)

        try:
            stdout_text, stderr_text = proc.communicate(timeout=eff_timeout)
        except subprocess.TimeoutExpired:
            _terminate_proc_tree(proc)
            try:
                stdout_text, stderr_text = proc.communicate(timeout=1.0)
            except Exception:
                stdout_text, stderr_text = "", ""
            dur_ms = round((time.monotonic() - t_start) * 1000.0, 2)
            excerpt = _tail_excerpt(
                stdout_text,
                stderr_text or f"Timed out after {eff_timeout:.2f}s.",
            )
            return {
                "test_id": test_id,
                "lane": lane,
                "status": "timed_out",
                "duration_ms": dur_ms,
                "returncode": 124,
                "excerpt": excerpt,
            }

        dur_ms = round((time.monotonic() - t_start) * 1000.0, 2)
        if stop_event.is_set() and proc.returncode != 0:
            return {
                "test_id": test_id,
                "lane": lane,
                "status": "cancelled",
                "duration_ms": dur_ms,
                "returncode": proc.returncode,
                "excerpt": "",
            }

        if proc.returncode == 0:
            if _SKIPPED_RE.search(stderr_text or ""):
                status = "skipped"
            else:
                status = "passed"
            return {
                "test_id": test_id,
                "lane": lane,
                "status": status,
                "duration_ms": dur_ms,
                "returncode": 0,
                "excerpt": "",
            }

        return {
            "test_id": test_id,
            "lane": lane,
            "status": "failed",
            "duration_ms": dur_ms,
            "returncode": proc.returncode,
            "excerpt": _tail_excerpt(stdout_text, stderr_text),
        }
    except Exception as exc:
        dur_ms = round((time.monotonic() - t_start) * 1000.0, 2)
        return {
            "test_id": test_id,
            "lane": lane,
            "status": "failed",
            "duration_ms": dur_ms,
            "returncode": 1,
            "excerpt": f"Runner execution error ({type(exc).__name__}): {exc}"[:800],
        }
    finally:
        if proc is not None:
            with active_procs_lock:
                active_procs.discard(proc)
            if proc.poll() is None:
                _terminate_proc_tree(proc)
        shutil.rmtree(work_tmp, ignore_errors=True)


def _abort_active_procs(
    stop_event: threading.Event,
    active_procs_lock: threading.Lock,
    active_procs: set[subprocess.Popen],
) -> None:
    stop_event.set()
    with active_procs_lock:
        snapshot = list(active_procs)
    for proc in snapshot:
        _terminate_proc_tree(proc)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = _RunnerArgumentParser(
        prog="run_harness_tests.py",
        description="Terukirdo v6.1 method-sharded parallel harness test runner.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--start-dir",
        default=str(DEFAULT_START_DIR),
        help="Directory to start test discovery (default: tests/harness).",
    )
    parser.add_argument(
        "--top-level-dir",
        default=None,
        help="Top-level directory for unittest discovery (default: matches --start-dir).",
    )
    parser.add_argument(
        "--pattern",
        default="test_*.py",
        help="Filename glob pattern for discovery (default: test_*.py).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=_default_workers(),
        help="Parallel worker count for Phase 1 (default: min(8, max(2, cpu_count))).",
    )
    parser.add_argument(
        "--timeout-per-test",
        type=float,
        default=45.0,
        help="Per-test timeout in seconds (default: 45.0).",
    )
    parser.add_argument(
        "--hard-cap",
        type=float,
        default=60.0,
        help="Global wall-clock hard cap in seconds (default: 60.0).",
    )
    ff_group = parser.add_mutually_exclusive_group()
    ff_group.add_argument(
        "--fail-fast",
        dest="fail_fast",
        action="store_true",
        help="Cancel remaining tests immediately on first failure/timeout (default).",
    )
    ff_group.add_argument(
        "--no-fail-fast",
        dest="fail_fast",
        action="store_false",
        help="Run all tests even after failures.",
    )
    parser.set_defaults(fail_fast=True)

    parser.add_argument(
        "--filter",
        default=None,
        help="Optional substring filter matched against TestCase.id().",
    )

    lat_group = parser.add_mutually_exclusive_group()
    lat_group.add_argument(
        "--solo-latency",
        dest="solo_latency",
        action="store_true",
        help="Run latency-sensitive tests strictly solo in Phase 2 (default).",
    )
    lat_group.add_argument(
        "--no-latency-lane",
        dest="solo_latency",
        action="store_false",
        help="Run latency-sensitive tests inside Phase 1 parallel pool.",
    )
    parser.set_defaults(solo_latency=True)

    parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Emit deterministic single-line 7-bit ASCII JSON summary to stdout.",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="Optional output path to write the JSON summary.",
    )
    return parser


def _write_json_out(path_str: str, payload_text: str) -> None:
    out_path = Path(path_str)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f".{out_path.name}.{os.getpid()}.tmp")
    tmp_path.write_text(payload_text + "\n", encoding="utf-8")
    os.replace(str(tmp_path), str(out_path))


def run_runner(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.workers < 1:
        parser.error("--workers must be >= 1")
    if not (args.timeout_per_test > 0.0):
        parser.error("--timeout-per-test must be > 0")
    if not (args.hard_cap > 0.0):
        parser.error("--hard-cap must be > 0")

    start_dir = Path(args.start_dir)
    if not start_dir.is_absolute():
        start_dir = (REPO_ROOT / start_dir).resolve()
    if args.top_level_dir is None:
        top_level_dir = start_dir
    else:
        top_level_dir = Path(args.top_level_dir)
        if not top_level_dir.is_absolute():
            top_level_dir = (REPO_ROOT / top_level_dir).resolve()

    t0_wall = time.monotonic()
    deadline = t0_wall + args.hard_cap

    discovered, discovery_failures = discover_test_methods(
        start_dir=start_dir,
        top_level_dir=top_level_dir,
        pattern=args.pattern,
        filter_substr=args.filter,
    )

    if discovery_failures:
        wall_sec = time.monotonic() - t0_wall
        report = {
            "schema_version": 1,
            "status": "discovery_error",
            "wall_ms": round(wall_sec * 1000.0, 2),
            "hard_cap_ms": round(args.hard_cap * 1000.0, 2),
            "target_ms": DEFAULT_TARGET_MS,
            "workers": args.workers,
            "total": len(discovered),
            "passed": 0,
            "failed": 0,
            "timed_out": 0,
            "skipped": 0,
            "discovery_errors": len(discovery_failures),
            "parallel_count": 0,
            "latency_lane_count": 0,
            "slowest_top10": [],
            "failures": discovery_failures,
        }
        _emit_report(report, args.json_output, args.json_out)
        return 1

    if not discovered:
        wall_sec = time.monotonic() - t0_wall
        report = {
            "schema_version": 1,
            "status": "empty",
            "wall_ms": round(wall_sec * 1000.0, 2),
            "hard_cap_ms": round(args.hard_cap * 1000.0, 2),
            "target_ms": DEFAULT_TARGET_MS,
            "workers": args.workers,
            "total": 0,
            "passed": 0,
            "failed": 0,
            "timed_out": 0,
            "skipped": 0,
            "discovery_errors": 0,
            "parallel_count": 0,
            "latency_lane_count": 0,
            "slowest_top10": [],
            "failures": [
                {
                    "test_id": "<discovery>",
                    "status": "empty",
                    "duration_ms": 0.0,
                    "returncode": 1,
                    "excerpt": "Zero test methods matched discovery criteria.",
                }
            ],
        }
        _emit_report(report, args.json_output, args.json_out)
        return 1

    timings_ms = _load_optional_timings(DEFAULT_TIMINGS_FILE)
    if args.solo_latency:
        parallel_raw = [tid for tid, is_lat in discovered if not is_lat]
        latency_raw = [tid for tid, is_lat in discovered if is_lat]
    else:
        parallel_raw = [tid for tid, _ in discovered]
        latency_raw = []

    parallel_ids = schedule_lpt(parallel_raw, timings_ms)
    latency_ids = sorted(latency_raw)

    run_root = Path(tempfile.mkdtemp(prefix="terukirdo_harness_tests_"))
    stop_event = threading.Event()
    active_procs_lock = threading.Lock()
    active_procs: set[subprocess.Popen] = set()
    results: list[dict] = []

    try:
        # Phase 1: Parallel Pool
        if parallel_ids:
            with concurrent.futures.ThreadPoolExecutor(
                max_workers=args.workers
            ) as executor:
                future_map: dict[concurrent.futures.Future, str] = {}
                for idx, tid in enumerate(parallel_ids):
                    fut = executor.submit(
                        _run_single_test,
                        tid,
                        "parallel",
                        idx,
                        run_root,
                        top_level_dir,
                        args.timeout_per_test,
                        deadline,
                        stop_event,
                        active_procs_lock,
                        active_procs,
                    )
                    future_map[fut] = tid

                for fut in concurrent.futures.as_completed(future_map):
                    if fut.cancelled():
                        continue
                    try:
                        res = fut.result()
                    except concurrent.futures.CancelledError:
                        continue
                    results.append(res)
                    if args.fail_fast and res["status"] in {"failed", "timed_out"}:
                        _abort_active_procs(stop_event, active_procs_lock, active_procs)
                        for other in future_map:
                            other.cancel()

        # Phase 2: Solo Latency Lane (strictly max_workers=1 AFTER Phase 1 completes)
        if latency_ids and not (args.fail_fast and stop_event.is_set()):
            base_idx = len(parallel_ids)
            for offset, tid in enumerate(latency_ids):
                if args.fail_fast and stop_event.is_set():
                    break
                res = _run_single_test(
                    tid,
                    "latency",
                    base_idx + offset,
                    run_root,
                    top_level_dir,
                    args.timeout_per_test,
                    deadline,
                    stop_event,
                    active_procs_lock,
                    active_procs,
                )
                results.append(res)
                if args.fail_fast and res["status"] in {"failed", "timed_out"}:
                    stop_event.set()
                    break
    finally:
        _abort_active_procs(stop_event, active_procs_lock, active_procs)
        shutil.rmtree(run_root, ignore_errors=True)

    wall_sec = time.monotonic() - t0_wall
    passed = sum(1 for r in results if r["status"] == "passed")
    failed = sum(1 for r in results if r["status"] == "failed")
    timed_out = sum(1 for r in results if r["status"] == "timed_out")
    skipped = sum(1 for r in results if r["status"] == "skipped")

    failures = sorted(
        [
            {
                "test_id": r["test_id"],
                "status": r["status"],
                "duration_ms": r["duration_ms"],
                "returncode": r["returncode"],
                "excerpt": r["excerpt"],
            }
            for r in results
            if r["status"] in {"failed", "timed_out"}
        ],
        key=lambda x: x["test_id"],
    )

    executed = [r for r in results if r["status"] != "cancelled"]
    slowest_top10 = [
        {
            "test_id": r["test_id"],
            "duration_ms": r["duration_ms"],
            "lane": r["lane"],
            "status": r["status"],
        }
        for r in sorted(
            executed, key=lambda x: (-x["duration_ms"], x["test_id"])
        )[:10]
    ]

    hard_cap_breached = wall_sec > args.hard_cap
    if failed == 0 and timed_out == 0 and not hard_cap_breached:
        status = "passed"
        exit_code = 0
    elif hard_cap_breached and failed == 0:
        status = "hard_cap_exceeded"
        exit_code = 1
    else:
        status = "failed"
        exit_code = 1

    report = {
        "schema_version": 1,
        "status": status,
        "wall_ms": round(wall_sec * 1000.0, 2),
        "hard_cap_ms": round(args.hard_cap * 1000.0, 2),
        "target_ms": DEFAULT_TARGET_MS,
        "workers": args.workers,
        "total": len(discovered),
        "passed": passed,
        "failed": failed,
        "timed_out": timed_out,
        "skipped": skipped,
        "discovery_errors": 0,
        "parallel_count": len(parallel_ids),
        "latency_lane_count": len(latency_ids),
        "slowest_top10": slowest_top10,
        "failures": failures,
    }
    _emit_report(report, args.json_output, args.json_out)
    return exit_code


def _emit_report(report: dict, json_output: bool, json_out: str | None) -> None:
    payload_text = json.dumps(report, ensure_ascii=True, allow_nan=False)
    if json_out:
        _write_json_out(json_out, payload_text)
    if json_output:
        sys.stdout.write(payload_text + "\n")
        sys.stdout.flush()
    else:
        sys.stdout.write(
            f"[run_harness_tests] status={report['status']} "
            f"total={report['total']} passed={report['passed']} "
            f"failed={report['failed']} timed_out={report['timed_out']} "
            f"skipped={report['skipped']} discovery_errors={report['discovery_errors']} "
            f"wall_ms={report['wall_ms']} (cap={report['hard_cap_ms']}, workers={report['workers']})\n"
        )
        for fail in report["failures"]:
            sys.stdout.write(
                f"  FAIL [{fail['status']}] {fail['test_id']} ({fail['duration_ms']}ms): "
                f"{fail['excerpt']}\n"
            )
        sys.stdout.flush()


def main() -> None:
    raise SystemExit(run_runner())


if __name__ == "__main__":
    main()
