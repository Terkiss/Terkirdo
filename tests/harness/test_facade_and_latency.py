#!/usr/bin/env python3
"""Suite 2: Dual-Kernel 4-Module Facade Parity, Fail-Closed Bootstrap & Latency Budgets (AC-01..AC-03)."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast
import importlib.util
import json
import statistics
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"
POLICIES_DIR = HOOKS_DIR / "policies"
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
VALIDATORS_DIR = HARNESS_DIR / "validators"

for _p in (str(HARNESS_DIR), str(HOOKS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pre_tool_use_policy as pre_hook  # noqa: E402
import validate_harness as vh_mod  # noqa: E402


class TestFacadeAndLatency(unittest.TestCase):
    def test_01_pre_tool_facade_exports_pep562_and_policies_ast_hygiene(self) -> None:
        self.assertTrue(getattr(pre_hook.sys, "dont_write_bytecode", False))
        self.assertGreaterEqual(len(pre_hook.__all__), 179)
        self.assertEqual(len(pre_hook.__all__), 184)
        for new_sym in (
            "_resolve_workspace_handle_root",
            "build_allowed_root_pairs",
            "build_authorized_root_pairs",
            "build_protected_roots",
            "_validate_agy_print_timeout_value",
        ):
            self.assertIn(new_sym, pre_hook.__all__)
            self.assertTrue(callable(getattr(pre_hook, new_sym)), new_sym)

        dir_names = set(dir(pre_hook))
        for sym in pre_hook.__all__:
            self.assertIn(sym, dir_names)
            val = getattr(pre_hook, sym)
            self.assertIsNotNone(val, f"Symbol {sym!r} resolved to None unexpectedly") if sym not in () else None

        with self.assertRaises(AttributeError):
            getattr(pre_hook, "__nonexistent_dunder__")
        with self.assertRaises(AttributeError):
            getattr(pre_hook, "totally_unknown_policy_symbol")

        # 0 direct respond_json references in pre_tool_use_policy.py
        facade_src = (HOOKS_DIR / "pre_tool_use_policy.py").read_text(encoding="utf-8")
        facade_tree = ast.parse(facade_src, filename="pre_tool_use_policy.py")
        direct_rj = [
            getattr(n, "lineno", 0)
            for n in ast.walk(facade_tree)
            if (isinstance(n, ast.Name) and n.id == "respond_json")
            or (isinstance(n, ast.Attribute) and n.attr == "respond_json")
        ]
        self.assertEqual(direct_rj, [], f"Direct respond_json references: {direct_rj}")

        # 0 banned AST calls/refs in .agents/hooks/policies/*.py
        policy_files = sorted(POLICIES_DIR.glob("*.py"))
        self.assertEqual(
            {p.name for p in policy_files},
            {
                "__init__.py",
                "_shared.py",
                "file_path_vcs.py",
                "subagent_swarm.py",
                "shell_command.py",
                "slash_worker_gates.py",
            },
        )
        banned_names = {"respond_json", "respond_pre_tool_decision", "print"}
        for pf in policy_files:
            tree = ast.parse(pf.read_text(encoding="utf-8"), filename=pf.name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and node.id in banned_names:
                    self.fail(f"Banned symbol {node.id!r} in {pf.name}:{node.lineno}")
                if isinstance(node, ast.Attribute):
                    if node.attr in banned_names:
                        self.fail(f"Banned attr {node.attr!r} in {pf.name}:{node.lineno}")
                    if isinstance(node.value, ast.Name):
                        if node.value.id == "sys" and node.attr in {"exit", "stdout"}:
                            self.fail(f"Banned sys.{node.attr} in {pf.name}:{node.lineno}")
                        if node.value.id == "os" and node.attr == "_exit":
                            self.fail(f"Banned os._exit in {pf.name}:{node.lineno}")

    def test_02_validate_harness_facade_exports_root_depth_and_zero_pycache(self) -> None:
        self.assertTrue(getattr(vh_mod.sys, "dont_write_bytecode", False))
        self.assertGreaterEqual(len(vh_mod.__all__), 128)
        self.assertEqual(len(vh_mod.__all__), 145)
        for new_vh_sym in (
            "AGY_CLI_V165_HELIUM_MODELS",
            "AGY_CLI_V165_RETIRED_STANDALONE_SLUGS",
            "AGY_CLI_V165_GEMINI_MODELS",
            "AGY_CLI_V165_EXTERNAL_MODELS",
            "AGY_CLI_V165_CATALOG_MODELS",
            "AGY_CLI_V165_SUBAGENT_PICKER_DISPLAY_MODELS",
            "AGY_CLI_V165_MAX_LOCAL_SUBAGENT_DEPTH",
            "AGY_CLI_V166_HELIUM_MODELS",
            "AGY_CLI_V166_RETIRED_STANDALONE_SLUGS",
            "AGY_CLI_V166_GEMINI_MODELS",
            "AGY_CLI_V166_EXTERNAL_MODELS",
            "AGY_CLI_V166_CATALOG_MODELS",
            "AGY_CLI_V166_SUBAGENT_PICKER_DISPLAY_MODELS",
            "AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH",
            "AGY_CLI_V166_CANONICAL_FILE_TOOLS",
            "AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS",
            "validate_import_manifest_json_bytes",
        ):
            self.assertIn(new_vh_sym, vh_mod.__all__)
            self.assertIsNotNone(getattr(vh_mod, new_vh_sym), new_vh_sym)
        for sym in vh_mod.__all__:
            self.assertTrue(hasattr(vh_mod, sym), f"Missing exported symbol: {sym}")

        with self.assertRaises(AttributeError):
            getattr(vh_mod, "nonexistent_validator_symbol")

        validator_files = sorted(VALIDATORS_DIR.glob("*.py"))
        self.assertEqual(
            {p.name for p in validator_files},
            {
                "__init__.py",
                "catalog_roles.py",
                "mcp_http.py",
                "workspace_includes.py",
                "plugin_jsonc_auth.py",
            },
        )

        self.assertEqual(vh_mod.validate_harness(strict=True), [])

        for scan_root in (HOOKS_DIR, VALIDATORS_DIR):
            bad_cache = [
                p
                for p in scan_root.rglob("*")
                if p.name == "__pycache__" or p.suffix in {".pyc", ".pyo"}
            ]
            self.assertEqual(bad_cache, [], f"Bytecode artifacts found under {scan_root}: {bad_cache}")

    def test_03_fail_closed_system_exit_sentinel_stdout_redirect_and_broken_submodule(self) -> None:
        # 1) Policy raising SystemExit(0) + printing stdout noise BEFORE decision emission -> single ASCII JSON deny
        probe_script = (
            "import io, json, sys\n"
            "sys.dont_write_bytecode = True\n"
            f"sys.path.insert(0, {str(HOOKS_DIR)!r})\n"
            "import pre_tool_use_policy as p\n"
            "import policies.subagent_swarm as sw\n"
            "def _bad_run_wf(_args, _payload):\n"
            "    print('ROGUE_STDOUT_NOISE')\n"
            "    raise SystemExit(0)\n"
            "sw.check_run_workflow_invocation = _bad_run_wf\n"
            "sys.stdin = io.StringIO(json.dumps({'toolCall': {'name': 'run_workflow', 'args': {}}}))\n"
            "p.main()\n"
        )
        res_se = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-c", probe_script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
        )
        self.assertEqual(res_se.returncode, 0, res_se.stderr.decode("utf-8", errors="replace"))
        out_se = res_se.stdout.decode("ascii", errors="strict").strip()
        self.assertEqual(len(out_se.splitlines()), 1, f"Expected single JSON line, got: {out_se!r}")
        self.assertNotIn("ROGUE_STDOUT_NOISE", out_se)
        parsed_se = json.loads(out_se)
        self.assertEqual(parsed_se["decision"], "deny")

        # 2) Broken/missing submodule import inside isolated copy -> fail-closed exit 0 ASCII JSON deny
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            tmp_hooks = td_p / ".agents" / "hooks"
            tmp_hooks.mkdir(parents=True)
            for fname in ("common.py", "pre_tool_use_policy.py"):
                (tmp_hooks / fname).write_bytes((HOOKS_DIR / fname).read_bytes())
            # Deliberately omit policies/ directory so policy import fails!
            res_broken = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(tmp_hooks / "pre_tool_use_policy.py")],
                input=json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}}).encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15,
            )
            self.assertEqual(res_broken.returncode, 0, res_broken.stderr.decode("utf-8", errors="replace"))
            out_broken = res_broken.stdout.decode("ascii", errors="strict").strip()
            self.assertEqual(len(out_broken.splitlines()), 1, out_broken)
            self.assertEqual(json.loads(out_broken)["decision"], "deny")

    def test_04_validate_kernel_hygiene_rejects_stdlib_shadow_pycache_and_planted_python_exe(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".agents" / "hooks" / "policies").mkdir(parents=True)
            (root / "scripts" / "harness" / "validators").mkdir(parents=True)

            # (a) stdlib-shadowing re.py under .agents/hooks/
            (root / ".agents" / "hooks" / "re.py").write_text("# shadow\n", encoding="utf-8")
            # (b) __pycache__ / .pyc under .agents/hooks/
            (root / ".agents" / "hooks" / "__pycache__").mkdir()
            (root / ".agents" / "hooks" / "__pycache__" / "common.cpython-314.pyc").write_bytes(b"pyc")
            # (c) planted python.exe and agy-node.exe inside .agents/
            (root / ".agents" / "python.exe").write_bytes(b"MZ")
            (root / ".agents" / "agy-node.exe").write_bytes(b"MZ")
            # (d) banned respond_json call inside .agents/hooks/policies/
            (root / ".agents" / "hooks" / "policies" / "evil_mod.py").write_text(
                "def bad():\n    respond_json({'decision': 'allow'})\n",
                encoding="utf-8",
            )
            # (e) conflicting Terukirdo_Protocol_v6.1.md + v6.0.md at root
            (root / "Terukirdo_Protocol_v6.1.md").write_text("# v6.1\n", encoding="utf-8")
            (root / "Terukirdo_Protocol_v6.0.md").write_text("# v6.0\n", encoding="utf-8")

            errs = "\n".join(vh_mod.validate_kernel_hygiene(root))
            self.assertIn("re.py", errs)
            self.assertIn("__pycache__", errs)
            self.assertIn("python.exe", errs)
            self.assertIn("agy-node.exe", errs)
            self.assertIn("respond_json", errs)
            self.assertIn("Terukirdo_Protocol_v6.0.md", errs)

    def test_05_facade_cold_start_and_warm_hook_latency_budget(self) -> None:
        # Phase 2 Solo Latency Lane (method name contains 'latency')
        def _measure_cold_exec_ms(script_path: Path, runs: int = 5) -> float:
            samples: list[float] = []
            code = (
                "import importlib.util, sys, time\n"
                "sys.dont_write_bytecode = True\n"
                f"p = {str(script_path)!r}\n"
                "t0 = time.perf_counter()\n"
                "spec = importlib.util.spec_from_file_location('_cold_probe', p)\n"
                "mod = importlib.util.module_from_spec(spec)\n"
                "spec.loader.exec_module(mod)\n"
                "print((time.perf_counter() - t0) * 1000.0)\n"
            )
            for _ in range(runs):
                res = subprocess.run(
                    [sys.executable, "-B", "-X", "utf8", "-c", code],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=15,
                    check=True,
                )
                samples.append(float(res.stdout.strip()))
            return statistics.median(samples)

        pre_med = _measure_cold_exec_ms(HOOKS_DIR / "pre_tool_use_policy.py")
        vh_med = _measure_cold_exec_ms(HARNESS_DIR / "validate_harness.py")
        self.assertLess(pre_med, 50.0, f"pre_tool_use_policy.py cold exec_module median {pre_med:.2f}ms >= 50.0ms")
        self.assertLess(vh_med, 50.0, f"validate_harness.py cold exec_module median {vh_med:.2f}ms >= 50.0ms")

        payload_bytes = json.dumps(
            {
                "hookEventName": "PreToolUse",
                "cwd": str(REPO_ROOT),
                "workspacePaths": [str(REPO_ROOT)],
                "toolCall": {"name": "run_command", "args": {"CommandLine": "git status --short"}},
            }
        ).encode("utf-8")
        hook_samples: list[float] = []
        for _ in range(5):
            t0 = time.perf_counter()
            res = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(HOOKS_DIR / "pre_tool_use_policy.py")],
                input=payload_bytes,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15,
                check=True,
            )
            dt_ms = (time.perf_counter() - t0) * 1000.0
            self.assertEqual(json.loads(res.stdout.decode("ascii"))["decision"], "allow")
            hook_samples.append(dt_ms)
        warm_p50 = statistics.median(hook_samples)
        self.assertLess(warm_p50, 500.0, f"PreToolUse warm P50 {warm_p50:.2f}ms >= 500.0ms")


if __name__ == "__main__":
    unittest.main()
