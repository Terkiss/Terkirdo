#!/usr/bin/env python3
"""Suite 12: Method-Sharded Parallel Test Runner Contract Tests (AC-13)."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "scripts" / "harness" / "run_harness_tests.py"


class TestHarnessTestRunner(unittest.TestCase):
    def _run_runner(self, args: list[str], timeout: float = 30.0) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(RUNNER_PATH), *args],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            timeout=timeout,
        )

    def test_01_method_discovery_parallel_temp_isolation_and_solo_latency_lane(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            suite_dir = Path(td)
            log_file = suite_dir / "lane_events.jsonl"
            json_out = suite_dir / "summary.json"
            (suite_dir / "test_alpha.py").write_text(
                textwrap.dedent(
                    f"""\
                    import json, os, time, unittest
                    from pathlib import Path

                    LOG = Path({str(log_file)!r})

                    class TestAlpha(unittest.TestCase):
                        def test_fast_one(self):
                            self.assertTrue(os.environ.get("TEMP", "").startswith(os.environ.get("TMP", "")))
                            self.assertEqual(os.environ.get("PYTHONDONTWRITEBYTECODE"), "1")
                            self.assertEqual(os.environ.get("TERUKIRDO_DISABLE_TELEMETRY"), "1")
                            with open(LOG, "a", encoding="utf-8") as fh:
                                fh.write(json.dumps({{"id": "fast_one", "ts": time.monotonic(), "tmp": os.environ["TEMP"]}}) + "\\n")

                        def test_fast_two(self):
                            with open(LOG, "a", encoding="utf-8") as fh:
                                fh.write(json.dumps({{"id": "fast_two", "ts": time.monotonic(), "tmp": os.environ["TEMP"]}}) + "\\n")

                        def test_solo_latency_probe(self):
                            with open(LOG, "a", encoding="utf-8") as fh:
                                fh.write(json.dumps({{"id": "latency", "ts": time.monotonic(), "tmp": os.environ["TEMP"]}}) + "\\n")

                        @unittest.skip("intentional skip check")
                        def test_skipped_case(self):
                            pass
                    """
                ),
                encoding="utf-8",
            )

            res = self._run_runner(
                [
                    "--start-dir",
                    str(suite_dir),
                    "--workers",
                    "2",
                    "--json",
                    "--json-out",
                    str(json_out),
                ]
            )
            self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
            report = json.loads(res.stdout.strip())
            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["total"], 4)
            self.assertEqual(report["passed"], 3)
            self.assertEqual(report["skipped"], 1)
            self.assertEqual(report["failed"], 0)
            self.assertEqual(report["timed_out"], 0)
            self.assertEqual(report["discovery_errors"], 0)
            self.assertEqual(report["parallel_count"], 3)
            self.assertEqual(report["latency_lane_count"], 1)
            self.assertTrue(json_out.is_file())
            self.assertEqual(json.loads(json_out.read_text(encoding="utf-8")), report)

            events = [json.loads(ln) for ln in log_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertEqual(len(events), 3)
            # Latency test MUST run strictly AFTER Phase 1 parallel tests
            self.assertEqual(events[-1]["id"], "latency")
            # Each worker received its own unique TEMP dir
            self.assertEqual(len({e["tmp"] for e in events}), 3)

    def test_02_failed_discovery_syntax_error_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            suite_dir = Path(td)
            (suite_dir / "test_broken_syntax.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
            res = self._run_runner(["--start-dir", str(suite_dir), "--json"])
            self.assertEqual(res.returncode, 1)
            report = json.loads(res.stdout.strip())
            self.assertEqual(report["status"], "discovery_error")
            self.assertGreaterEqual(report["discovery_errors"], 1)
            self.assertTrue(report["failures"])

    def test_03_fail_fast_exits_1_on_failing_and_timed_out_fixtures(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            suite_dir = Path(td)
            (suite_dir / "test_fail.py").write_text(
                textwrap.dedent(
                    """\
                    import time, unittest

                    class TestFail(unittest.TestCase):
                        def test_a_fail(self):
                            self.fail("synthetic failure")

                        def test_b_slow_timeout(self):
                            time.sleep(10.0)
                    """
                ),
                encoding="utf-8",
            )
            res_ff = self._run_runner(
                [
                    "--start-dir",
                    str(suite_dir),
                    "--workers",
                    "2",
                    "--timeout-per-test",
                    "1.5",
                    "--fail-fast",
                    "--json",
                ]
            )
            self.assertEqual(res_ff.returncode, 1)
            report = json.loads(res_ff.stdout.strip())
            self.assertEqual(report["status"], "failed")
            self.assertGreaterEqual(report["failed"] + report["timed_out"], 1)
            self.assertLess(report["wall_ms"], 8000.0, "fail-fast did not terminate slow sibling promptly")

            # Standalone timeout test
            res_to = self._run_runner(
                [
                    "--start-dir",
                    str(suite_dir),
                    "--filter",
                    "test_b_slow_timeout",
                    "--timeout-per-test",
                    "0.6",
                    "--json",
                ]
            )
            self.assertEqual(res_to.returncode, 1)
            rep_to = json.loads(res_to.stdout.strip())
            self.assertEqual(rep_to["timed_out"], 1)

    def test_04_invalid_cli_args_exit_2_and_empty_filter_exits_1(self) -> None:
        for bad_args in (["--workers", "0"], ["--timeout-per-test", "-1"], ["--hard-cap", "0"], ["--unknown-flag"]):
            res = self._run_runner(bad_args)
            self.assertEqual(res.returncode, 2, f"Expected exit 2 for {bad_args}, got {res.returncode}")

        with tempfile.TemporaryDirectory() as td:
            suite_dir = Path(td)
            (suite_dir / "test_ok.py").write_text(
                "import unittest\nclass T(unittest.TestCase):\n    def test_x(self): pass\n",
                encoding="utf-8",
            )
            res_empty = self._run_runner(["--start-dir", str(suite_dir), "--filter", "NOMATCH_XYZ", "--json"])
            self.assertEqual(res_empty.returncode, 1)
            self.assertEqual(json.loads(res_empty.stdout.strip())["status"], "empty")


if __name__ == "__main__":
    unittest.main()
