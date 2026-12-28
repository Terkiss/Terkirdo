#!/usr/bin/env python3
"""Suite 11: Agent Legion Partition Validator, Hybrid Disjointness & Octa-Ralph Radio SQLite WAL."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import concurrent.futures
import contextlib
import importlib.util
import json
import os
import sqlite3
import subprocess
import tempfile
import threading
import unittest
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

import hermes_worker as hw  # noqa: E402

PARTITION_SCRIPT = REPO_ROOT / ".agents" / "skills" / "agent-legion" / "scripts" / "partition_validator.py"
RADIO_SCRIPT = REPO_ROOT / ".agents" / "skills" / "agent-legion" / "scripts" / "legion_radio.py"


class TestLegionOrchestration(unittest.TestCase):
    def _run_partition_validator(self, data: dict) -> tuple[int, dict]:
        res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(PARTITION_SCRIPT), "--json"],
            input=json.dumps(data),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        return res.returncode, json.loads(res.stdout)

    def _run_radio(self, db_path: Path, args: list[str], *, db_after: bool = False) -> subprocess.CompletedProcess:
        cmd = (
            [sys.executable, "-B", "-X", "utf8", str(RADIO_SCRIPT), *args, "--db", str(db_path)]
            if db_after
            else [sys.executable, "-B", "-X", "utf8", str(RADIO_SCRIPT), "--db", str(db_path), *args]
        )
        return subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def test_01_partition_validator_octa_limits_waves_conflicts_and_empty(self) -> None:
        ok_8 = {"partitions": [{"id": f"ralph_{i}", "allowed_files": [f"f_{i}.py"]} for i in range(1, 9)]}
        code, out = self._run_partition_validator(ok_8)
        self.assertEqual(code, 0)
        self.assertEqual(out["status"], "PASSED")
        self.assertEqual(out["summary"]["partition_count"], 8)
        self.assertEqual(out["summary"]["max_concurrent_ralph_limit"], 8)

        fail_9 = {"partitions": [{"id": f"ralph_{i}", "allowed_files": [f"f_{i}.py"]} for i in range(1, 10)]}
        code, out = self._run_partition_validator(fail_9)
        self.assertEqual(code, 1)
        self.assertEqual(out["status"], "FAILED")
        self.assertTrue(any("at most 8 concurrent ralph-orchestrator" in e for e in out["errors"]))

        multi_wave = {
            "partitions": [
                *({"id": f"w1_r{i}", "wave": 1, "allowed_files": [f"w1_{i}.py"]} for i in range(1, 9)),
                *({"id": f"w2_r{i}", "wave": 2, "allowed_files": [f"w2_{i}.py"]} for i in range(1, 5)),
            ]
        }
        code, out = self._run_partition_validator(multi_wave)
        self.assertEqual(code, 0)
        self.assertEqual(out["summary"]["wave_count"], 2)
        self.assertEqual(out["summary"]["partition_count"], 12)

        conflict = {
            "partitions": [
                {"id": "r1", "allowed_files": ["lib/a.py", "lib/shared.py"]},
                {"id": "r2", "allowed_files": ["lib/shared.py", "lib/b.py"]},
            ]
        }
        code, out = self._run_partition_validator(conflict)
        self.assertEqual(code, 1)
        self.assertTrue(any("lib/shared.py" in e for e in out["errors"]))

        empty = {"partitions": [{"id": "part_empty", "allowed_files": []}]}
        code, out = self._run_partition_validator(empty)
        self.assertEqual(code, 1)

    def test_02_hybrid_partition_disjointness_and_protected_surface_separation(self) -> None:
        # Verify v6.1 EC-01..EC-06 partition surfaces have zero overlap with Hermes permanent protected surfaces
        doc_worker_files = (
            "docs/harness/multi-engine-dispatch.md",
            "docs/harness/README.md",
            "docs/harness/event-map.md",
            "agents/README.md",
            "reference/ai-performance-cards.md",
            "reference/cross-ai-collaboration-guide.md",
            "README.md",
        )
        protected_files = set(hw.PERMANENT_PROTECTED_FILES)
        protected_dirs = tuple(hw.PERMANENT_PROTECTED_DIRS)
        self.assertIn("Terukirdo_Protocol_v6.1.md", protected_files)
        self.assertTrue(protected_dirs)
        for rel in doc_worker_files:
            self.assertNotIn(rel, protected_files)
            for pdir in protected_dirs:
                self.assertFalse(rel.startswith(f"{pdir}/"))

    def test_03_radio_default_db_path_resolution(self) -> None:
        spec = importlib.util.spec_from_file_location("legion_radio", RADIO_SCRIPT)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        old_env = os.environ.pop("LEGION_RADIO_DB", None)
        try:
            expected = (REPO_ROOT / ".agents" / "state" / "legion_radio.db").resolve()
            self.assertEqual(mod.resolve_db_path(None), expected)
            with tempfile.TemporaryDirectory() as td:
                env_target = Path(td) / "env.db"
                os.environ["LEGION_RADIO_DB"] = str(env_target)
                self.assertEqual(mod.resolve_db_path(None), env_target.resolve())
                cli_target = Path(td) / "cli.db"
                self.assertEqual(mod.resolve_db_path(str(cli_target)), cli_target.resolve())
        finally:
            if old_env is not None:
                os.environ["LEGION_RADIO_DB"] = old_env
            else:
                os.environ.pop("LEGION_RADIO_DB", None)

    def test_04_radio_init_wal_reset_roster_upsert_and_filters(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "radio.db"
            r_init = self._run_radio(db, ["init", "--mission", "Op Octa", "--json"])
            self.assertEqual(r_init.returncode, 0, r_init.stderr)
            self.assertEqual(json.loads(r_init.stdout)["journal_mode"], "wal")
            with contextlib.closing(sqlite3.connect(str(db))) as conn:
                self.assertEqual(conn.execute("PRAGMA journal_mode;").fetchone()[0].lower(), "wal")

            p1 = self._run_radio(db, ["post", "--from", "Commander", "--tag", "DECISION", "--msg", "m1", "--json"], db_after=True)
            self.assertEqual(json.loads(p1.stdout)["seq"], 1)
            self.assertEqual(self._run_radio(db, ["init", "--mission", "Op Reboot", "--reset", "--json"]).returncode, 0)
            p_fresh = self._run_radio(db, ["post", "--from", "Commander", "--tag", "DECISION", "--msg", "Fresh", "--json"])
            self.assertEqual(json.loads(p_fresh.stdout)["seq"], 1)

            for sq in [f"Ralph-{i}" for i in range(8, 0, -1)] + ["Commander"]:
                self.assertEqual(
                    self._run_radio(db, ["roster-set", "--squad", sq, "--conv-id", f"c-{sq.lower()}", "--partition", sq]).returncode,
                    0,
                )
            self.assertEqual(
                self._run_radio(db, ["roster-set", "--squad", "Ralph-8", "--conv-id", "c-r8-v2", "--scope", "S8"]).returncode,
                0,
            )
            roster = json.loads(self._run_radio(db, ["roster", "--json"]).stdout)["roster"]
            self.assertEqual([r["squad"] for r in roster], ["Commander"] + [f"Ralph-{i}" for i in range(1, 9)])
            self.assertEqual(roster[-1]["conv_id"], "c-r8-v2")

            self._run_radio(db, ["post", "--from", "Ralph-1", "--to", "Ralph-2", "--tag", "SCHEMA", "--msg", "direct"])
            self._run_radio(db, ["post", "--from", "Ralph-3", "--to", "Ralph-4", "--tag", "BLOCKER", "--msg", "private"])
            r2_msgs = json.loads(self._run_radio(db, ["read", "--to", "Ralph-2", "--json"]).stdout)["messages"]
            self.assertEqual([m["seq"] for m in r2_msgs], [1, 2])
            schema_msgs = json.loads(self._run_radio(db, ["read", "--tag", "SCHEMA", "--json"]).stdout)["messages"]
            self.assertEqual([m["seq"] for m in schema_msgs], [2])
            since_msgs = json.loads(self._run_radio(db, ["read", "--since", "2", "--json"]).stdout)["messages"]
            self.assertEqual([m["seq"] for m in since_msgs], [3])

    def test_05_radio_validation_guards_and_2000_char_limit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "guard.db"
            self._run_radio(db, ["init", "--mission", "Guards", "--reset"])
            ok_2000 = self._run_radio(db, ["post", "--from", "Ralph-5", "--tag", "INTERFACE", "--msg", "A" * 2000, "--json"])
            self.assertEqual(ok_2000.returncode, 0, ok_2000.stderr)
            over_2001 = self._run_radio(db, ["post", "--from", "Ralph-5", "--tag", "INTERFACE", "--msg", "B" * 2001])
            self.assertEqual(over_2001.returncode, 1)

            for bad_args in (
                ["post", "--from", "Ralph-9", "--msg", "x"],
                ["post", "--from", "Ralph-1", "--to", "Ralph-9", "--msg", "x"],
                ["post", "--from", "Ralph-1", "--tag", "SPAM", "--msg", "x"],
                ["post", "--from", "Ralph-1", "--msg", "   "],
                ["roster-set", "--squad", "Ralph-0", "--conv-id", "abc"],
                ["read", "--limit", "0"],
                ["read", "--since", "-1"],
            ):
                self.assertEqual(self._run_radio(db, bad_args).returncode, 1, bad_args)
            self.assertEqual(json.loads(self._run_radio(db, ["read", "--json"]).stdout)["count"], 1)

    def test_06_octa_ralph_8_process_concurrent_stress(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "stress.db"
            self.assertEqual(self._run_radio(db, ["init", "--mission", "Octa Stress", "--reset"]).returncode, 0)

            num_squads = 8
            posts_per_squad = 8  # 64 real concurrent OS processes (< 3s wall time, full WAL contention proof)
            total_expected = num_squads * posts_per_squad
            barrier = threading.Barrier(num_squads)

            def _worker(sq_idx: int) -> list[tuple[int, str]]:
                sq = f"Ralph-{sq_idx}"
                out = []
                barrier.wait(timeout=15.0)
                for i in range(posts_per_squad):
                    res = self._run_radio(
                        db,
                        ["post", "--from", sq, "--to", "ALL", "--tag", "INTERFACE", "--msg", f"{sq} #{i}", "--json"],
                    )
                    out.append((res.returncode, res.stderr))
                return out

            results: list[tuple[int, str]] = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=num_squads) as pool:
                for fut in concurrent.futures.as_completed([pool.submit(_worker, i) for i in range(1, 9)]):
                    results.extend(fut.result())

            self.assertEqual(len(results), total_expected)
            self.assertEqual([r for r in results if r[0] != 0], [])
            self.assertEqual([r for r in results if "locked" in r[1].lower() or "busy" in r[1].lower()], [])

            board = json.loads(self._run_radio(db, ["read", "--json"]).stdout)
            self.assertEqual(board["count"], total_expected)
            self.assertEqual([m["seq"] for m in board["messages"]], list(range(1, total_expected + 1)))
            counts = Counter(m["from"] for m in board["messages"])
            for idx in range(1, 9):
                self.assertEqual(counts[f"Ralph-{idx}"], posts_per_squad)


if __name__ == "__main__":
    unittest.main()
