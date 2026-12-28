#!/usr/bin/env python3
"""Suite 6: Model Catalog Parity, Live agy CLI, Plugin/JSONC/Auth/Themes & MCP HTTP Security (AC-11)."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_DIR = REPO_ROOT / "scripts" / "harness"
HOOKS_DIR = REPO_ROOT / ".agents" / "hooks"
for _p in (str(HARNESS_DIR), str(HOOKS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pre_tool_use_policy as pre_hook  # noqa: E402
from validate_harness import (  # noqa: E402
    AGY_CLI_V160_CATALOG_MODELS,
    AGY_CLI_V161_CATALOG_MODELS,
    AGY_CLI_V162_CATALOG_MODELS,
    AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS,
    AGY_CLI_V163_CATALOG_MODELS,
    AGY_CLI_V164_CATALOG_MODELS,
    AGY_CLI_V164_EXTERNAL_MODELS,
    AGY_CLI_V164_GEMINI_MODELS,
    AGY_CLI_V164_HELIUM_MODELS,
    AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH,
    AGY_CLI_V164_RETIRED_STANDALONE_SLUGS,
    AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS,
    FLAT_HOOK_EVENTS,
    FORBIDDEN_MCP_HTTP_FRAMING_HEADERS,
    MAX_MCP_HTTP_HEADER_BYTES,
    MAX_PLUGIN_THEME_BYTES,
    MAX_RULE_FILE_BYTES,
    VALID_MODELS,
    _format_safe_header_name_diag,
    _validate_workspace_rule_includes,
    loads_strict_rfc8259_bytes,
    parse_jsonc_bytes,
    validate_agents_md,
    validate_gemini_md,
    validate_harness,
    validate_hooks_config,
    validate_mcp_server_http_security,
    validate_optional_workspace_security_files,
    validate_plugin_auth_json_bytes,
    validate_rules_directory,
)

FILE_THREE_SLASH = "file://" + "/"
GATED_11_PRE_TOOLS = (
    "run_command",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write_file",
    "edit_file",
    "notebook_edit",
    "invoke_subagent",
    "define_subagent",
    "run_workflow",
    "swarm",
)


class TestCatalogAndPluginSecurity(unittest.TestCase):
    @staticmethod
    def _try_junction(link_path: Path, target_path: Path) -> bool:
        if os.name != "nt":
            return False
        res = subprocess.run(["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return res.returncode == 0 and link_path.exists()

    @staticmethod
    def _try_symlink(link_path: Path, target_path: Path, *, is_dir: bool = False) -> bool:
        try:
            os.symlink(target_path, link_path, target_is_directory=is_dir)
            return os.path.lexists(link_path)
        except (OSError, NotImplementedError):
            return False

    def test_01_23_slug_catalog_17_picker_models_and_1a_4_tier_lock(self) -> None:
        for cat in (
            AGY_CLI_V160_CATALOG_MODELS,
            AGY_CLI_V161_CATALOG_MODELS,
            AGY_CLI_V162_CATALOG_MODELS,
            AGY_CLI_V163_CATALOG_MODELS,
            AGY_CLI_V164_CATALOG_MODELS,
        ):
            self.assertIsInstance(cat, frozenset)
            self.assertEqual(len(cat), 23)
            self.assertEqual(cat, AGY_CLI_V164_CATALOG_MODELS)

        self.assertEqual(len(AGY_CLI_V164_GEMINI_MODELS), 17)
        self.assertEqual(len(AGY_CLI_V164_EXTERNAL_MODELS), 6)
        self.assertEqual(len(AGY_CLI_V164_HELIUM_MODELS), 4)
        self.assertTrue(AGY_CLI_V164_HELIUM_MODELS.issubset(AGY_CLI_V164_GEMINI_MODELS))
        self.assertEqual(AGY_CLI_V164_CATALOG_MODELS, AGY_CLI_V164_GEMINI_MODELS | AGY_CLI_V164_EXTERNAL_MODELS)
        self.assertEqual(len(AGY_CLI_V164_RETIRED_STANDALONE_SLUGS), 8)
        self.assertTrue(AGY_CLI_V164_CATALOG_MODELS.isdisjoint(AGY_CLI_V164_RETIRED_STANDALONE_SLUGS))

        self.assertEqual(len(AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS), 17)
        self.assertEqual(AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS, AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS)
        self.assertEqual(VALID_MODELS, {"inherit", "pro", "flash", "flash_lite"})
        self.assertTrue(AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS.isdisjoint(VALID_MODELS))
        self.assertEqual(AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH, 5)

        for role_id, tier in pre_hook.CANONICAL_ROLE_MODELS.items():
            prompt = f"/agent-legion\n[TERUKIRDO_ROLE: {role_id}]\nGo." if role_id == "legion-commander" else f"[TERUKIRDO_ROLE: {role_id}]\nGo."
            payload = {"lastUserInput": "/agent-legion run"} if role_id == "legion-commander" else {}
            self.assertEqual(pre_hook.check_subagent_invocation({"TypeName": "self", "Model": tier, "Role": role_id, "Prompt": prompt}, payload)[0], "allow")
            for picker in sorted(AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS):
                self.assertEqual(pre_hook.check_subagent_invocation({"TypeName": "self", "Model": picker, "Role": role_id, "Prompt": prompt}, payload)[0], "deny")

    def test_02_canonical_live_agy_version_models_and_plugin_validate_strict(self) -> None:
        agy_bin = shutil.which("agy")
        if not agy_bin:
            self.skipTest("agy CLI not found on PATH")

        ver_res = subprocess.run([agy_bin, "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", timeout=15)
        self.assertEqual(ver_res.returncode, 0, ver_res.stderr)
        ver_m = re.search(r"(\d+)\.(\d+)\.(\d+)", ver_res.stdout)
        self.assertIsNotNone(ver_m)
        assert ver_m is not None
        self.assertGreaterEqual(tuple(int(g) for g in ver_m.groups()), (1, 6, 4))

        mod_res = subprocess.run([agy_bin, "models"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", timeout=25)
        if mod_res.returncode == 0:
            ansi_clean = re.sub(r"\x1b\[[0-9;]*m", "", mod_res.stdout)
            live_slugs = {m.group(1) for m in re.finditer(r"\b((?:gemini|claude|gpt)-[a-z0-9.-]+)\b", ansi_clean)}
            if live_slugs:
                self.assertEqual(live_slugs, set(AGY_CLI_V164_CATALOG_MODELS))
                self.assertTrue(live_slugs.isdisjoint(AGY_CLI_V164_RETIRED_STANDALONE_SLUGS))

        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            (pdir / "logo.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="28" fill="#1e88e5"/></svg>\n', encoding="utf-8")
            (pdir / "plugin.json").write_text(json.dumps({"name": "terukirdo-v61-canonical", "version": "6.1.0", "description": "Terukirdo v6.1 strict bundle fixture", "logo": "logo.svg"}, indent=2), encoding="utf-8")
            shutil.copytree(REPO_ROOT / ".agents" / "rules", pdir / "rules")
            shutil.copytree(REPO_ROOT / ".agents" / "hooks", pdir / "hooks")
            shutil.copy2(REPO_ROOT / ".agents" / "hooks.json", pdir / "hooks.json")
            for sdir in sorted((REPO_ROOT / ".agents" / "skills").iterdir()):
                if sdir.is_dir() and (sdir / "SKILL.md").is_file():
                    dest = pdir / "skills" / sdir.name
                    dest.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(sdir / "SKILL.md", dest / "SKILL.md")

            val_res = subprocess.run([agy_bin, "plugin", "validate", str(pdir), "--strict", "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", timeout=30)
            self.assertEqual(val_res.returncode, 0, f"{val_res.stdout}\n{val_res.stderr}")
            report = json.loads(val_res.stdout)
            findings = report.get("findings", [])
            self.assertEqual([f for f in findings if f.get("severity") in {"error", "warning"}], [])
            comp = report.get("components", {})
            self.assertEqual(comp.get("agents", 0), 0)
            self.assertEqual(comp.get("skills"), 20)
            self.assertEqual(comp.get("hooks"), 3)
            self.assertEqual(comp.get("rules"), 4)

    def test_03_rules_frontmatter_and_hooks_matcher_user_prompt_submit_validation(self) -> None:
        self.assertIn("UserPromptSubmit", FLAT_HOOK_EVENTS)
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            rules = base / ".agents" / "rules"
            rules.mkdir(parents=True)
            (rules / "no_fm.md").write_text("# No FM\n", encoding="utf-8")
            (rules / "bom.md").write_bytes(b"\xef\xbb\xbf---\ntrigger: always_on\n---\n\nBody\n")
            (rules / "bad_trig.md").write_text("---\ntrigger: bogus\n---\n\nBody\n", encoding="utf-8")
            (rules / "no_desc.md").write_text("---\ntrigger: model_decision\n---\n\nBody\n", encoding="utf-8")
            (rules / "no_globs.md").write_text("---\ntrigger: glob\n---\n\nBody\n", encoding="utf-8")
            (rules / "big.md").write_text("---\ntrigger: always_on\n---\n\n" + ("X" * (MAX_RULE_FILE_BYTES + 100)), encoding="utf-8")
            r_errs = "\n".join(validate_rules_directory(base))
            for tok in ("no_fm.md", "UTF-8 BOM", "bogus", "Missing required 'description'", "Missing required 'globs'", "exceeds"):
                self.assertIn(tok, r_errs)

            # 11-tool matcher completeness, disabled safety policy, and UserPromptSubmit local-script guard
            shutil.copytree(REPO_ROOT / ".agents" / "hooks", base / ".agents" / "hooks")
            master_hooks = json.loads((REPO_ROOT / ".agents" / "hooks.json").read_text(encoding="utf-8"))

            dis_cfg = json.loads(json.dumps(master_hooks))
            dis_cfg["terukirdo-safety-policy"]["enabled"] = False
            (base / ".agents" / "hooks.json").write_text(json.dumps(dis_cfg), encoding="utf-8")
            self.assertIn("terukirdo-safety-policy.enabled", "\n".join(validate_hooks_config(base)))

            for omitted in GATED_11_PRE_TOOLS:
                mut = json.loads(json.dumps(master_hooks))
                mut["terukirdo-safety-policy"]["PreToolUse"][0]["matcher"] = "|".join(t for t in GATED_11_PRE_TOOLS if t != omitted)
                (base / ".agents" / "hooks.json").write_text(json.dumps(mut), encoding="utf-8")
                self.assertTrue(any(f"gated tool '{omitted}'" in e for e in validate_hooks_config(base)), omitted)

            guard_py = base / ".agents" / "hooks" / "ups_guard.py"
            guard_py.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
            ok_ups = json.loads(json.dumps(master_hooks))
            ok_ups["terukirdo-safety-policy"]["UserPromptSubmit"] = [{"type": "command", "command": "python -B hooks/ups_guard.py"}]
            (base / ".agents" / "hooks.json").write_text(json.dumps(ok_ups), encoding="utf-8")
            self.assertEqual(validate_hooks_config(base), [])

            for bad_ups in ("echo hi", "bash -c 'echo hi'", 'python -c "print(1)"', "python ../outside.py"):
                bad_cfg = json.loads(json.dumps(master_hooks))
                bad_cfg["terukirdo-safety-policy"]["UserPromptSubmit"] = [{"type": "command", "command": bad_ups}]
                (base / ".agents" / "hooks.json").write_text(json.dumps(bad_cfg), encoding="utf-8")
                self.assertTrue(validate_hooks_config(base), bad_ups)

    def test_04_workspace_rule_at_includes_and_symlink_junction_escape_validation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            outer = Path(td)
            outside = outer / "outside_secret.md"
            outside.write_text("# Secret\n", encoding="utf-8")
            ws = outer / "ws"
            (ws / "docs").mkdir(parents=True)
            (ws / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8")
            rules = ws / ".agents" / "rules"
            rules.mkdir(parents=True)

            valid_agents = '---\ndescription: "Ok"\n---\n\n@[guide](docs/guide.md)\n`@[ignored](../outside_secret.md)`\n'
            (ws / "AGENTS.md").write_text(valid_agents, encoding="utf-8")
            (ws / "GEMINI.md").write_text("# G\n@[guide](docs/guide.md)\n", encoding="utf-8")
            (rules / "r.md").write_text("---\ntrigger: always_on\n---\n\n@[guide](docs/guide.md)\n", encoding="utf-8")
            self.assertEqual(validate_agents_md(ws, strict=True), [])
            self.assertEqual(validate_gemini_md(ws), [])
            self.assertEqual(validate_rules_directory(ws), [])

            for bad in ("../outside_secret.md", "~/.ssh/id_rsa", "/etc/passwd", r"C:\secret.txt", f"{FILE_THREE_SLASH}C:/s.txt", "https://evil.com/x", "docs/missing.md", ""):
                (ws / "AGENTS.md").write_text(f'---\ndescription: "t"\n---\n\n@[bad]({bad})\n', encoding="utf-8")
                self.assertTrue(validate_agents_md(ws, strict=True), bad)

            # Escaping junction/symlink inside include
            out_dir = outer / "out_dir"
            out_dir.mkdir()
            (out_dir / "sec.md").write_text("# Out\n", encoding="utf-8")
            junc = ws / "junc_inc"
            created = self._try_junction(junc, out_dir) or self._try_symlink(junc, out_dir, is_dir=True)
            esc_txt = '---\ndescription: "Esc"\n---\n\n@[esc](junc_inc/sec.md)\n'
            (ws / "AGENTS.md").write_text(esc_txt, encoding="utf-8")
            if created:
                try:
                    self.assertTrue(_validate_workspace_rule_includes(ws / "AGENTS.md", esc_txt, ws, "AGENTS.md"))
                finally:
                    if os.name == "nt" and os.path.isdir(junc):
                        os.rmdir(junc)
                    else:
                        junc.unlink()

    def test_05_parse_jsonc_bytes_and_optional_workspace_security_files_reparse_guards(self) -> None:
        raw = b'\xef\xbb\xbf{\n  // line\n  "url": "https://a.com/*v1*/?x=1//2",\n  /* block */\n  "items": [1, 2,],\n}\n'
        self.assertEqual(parse_jsonc_bytes(raw, "lbl.json"), {"url": "https://a.com/*v1*/?x=1//2", "items": [1, 2]})

        for bad in (b'{"a": 1 /* unclosed', b"[1, , 2]", b"\xff\xfe", b'{"a": 1}\x00', b'{"x": NaN}', b'{"x": Infinity}', b'{"x": 1e999}'):
            with self.assertRaises(ValueError, msg=repr(bad)):
                parse_jsonc_bytes(bad, "lbl.json")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ws = td_p / "ws"
            ws.mkdir()
            (ws / "mcp_config.json").write_bytes(b'\xef\xbb\xbf{"mcpServers": {"s": {"command": "echo"},},}\n')
            (ws / "plugin.json").write_bytes(b'{"name": "p"}\n')
            self.assertEqual(validate_optional_workspace_security_files(ws), [])

            (ws / "mcp_config.json").write_bytes(b'{"mcpServers": []}\n')
            self.assertTrue(validate_optional_workspace_security_files(ws))
            (ws / "mcp_config.json").unlink()

            # Non-regular cli-server.lock (dir) rejected
            (ws / "cli-server.lock").mkdir()
            self.assertTrue(any("cli-server.lock" in e for e in validate_optional_workspace_security_files(ws)))
            (ws / "cli-server.lock").rmdir()

            # Confined .antigravity-plugin / .gemini-plugin reparse guard even without plugin.json
            ext = td_p / "ext_empty"
            ext.mkdir()
            for pname in (".antigravity-plugin", ".gemini-plugin"):
                pws = td_p / f"pws_{pname.strip('.')}"
                pws.mkdir()
                ldir = pws / pname
                if self._try_junction(ldir, ext) or self._try_symlink(ldir, ext, is_dir=True):
                    try:
                        self.assertTrue(validate_optional_workspace_security_files(pws))
                    finally:
                        if os.name == "nt" and os.path.isdir(ldir):
                            os.rmdir(ldir)
                        else:
                            ldir.unlink()

    def test_06_ac11_strict_rfc8259_nan_infinity_1e999_dup_keys_surrogates_auth_and_themes(self) -> None:
        # Direct loads_strict_rfc8259_bytes checks
        self.assertEqual(loads_strict_rfc8259_bytes(b'{"a": 1, "b": 2.5}', label="ok.json", reject_duplicate_keys=True), {"a": 1, "b": 2.5})

        bad_rfc_payloads = (
            b'{"x": NaN}',
            b'{"x": Infinity}',
            b'{"x": -Infinity}',
            b'{"x": 1e999}',
            b'{"x": -1e999}',
            b'{"k": 1, "k": 2}',
            b'\xef\xbb\xbf{"k": 1}',
            b'\xff\xfe{"k": 1}',
            b'{"k": 1}\x00',
            b'{"k": "\\uD800"}',
            b'{"k": "\\uDFFF"}',
        )
        for bad in bad_rfc_payloads:
            with self.assertRaises(ValueError, msg=f"Should reject strict RFC 8259 payload: {bad!r}"):
                loads_strict_rfc8259_bytes(bad, label="strict.json", reject_duplicate_keys=True)

        # auth.json schema & strict RFC 8259 rejection
        for ptype in ("oauth2", "api_key", "ssoproxy"):
            ok_b = json.dumps({"providers": {f"p_{ptype}": {"type": ptype, "domains": ["api.example.com"]}}}).encode("utf-8")
            self.assertEqual(validate_plugin_auth_json_bytes(ok_b, "auth.json"), [])

        for bad_auth in (
            b'// comment\n{"providers": {"g": {"type": "oauth2", "domains": ["a.com"]}}}',
            b'{"providers": {"g": {"type": "oauth2", "domains": ["a.com"]}}, "providers": {}}',
            b'{"providers": {"g": {"type": "oauth2", "domains": ["a.com"], "extra": NaN}}}',
            b'{"providers": {"g": {"type": "bad_type", "domains": ["a.com"]}}}',
            b'{"providers": {"g": {"type": "oauth2", "domains": []}}}',
        ):
            self.assertTrue(validate_plugin_auth_json_bytes(bad_auth, "auth.json"), bad_auth)

        # themes/*.json validation (strict RFC 8259, duplicate keys, duplicate ids, 1 MiB cap)
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "plugin.json").write_text('{"name": "t"}\n', encoding="utf-8")
            tdir = ws / "themes"
            tdir.mkdir()
            (tdir / "t1.json").write_text('{"id": "midnight", "name": "Midnight"}\n', encoding="utf-8")
            self.assertEqual(validate_optional_workspace_security_files(ws), [])

            for bad_theme in (
                b'{"id": "x", "val": NaN}\n',
                b'{"id": "x", "val": 1e999}\n',
                b'{"id": "x", "id": "y"}\n',
                b'{"id": "midnight"}\n',
                b'{"id": "   "}\n',
                b'\xef\xbb\xbf{"id": "bom"}\n',
                b'{"id": "big", "pad": "' + (b"x" * MAX_PLUGIN_THEME_BYTES) + b'"}',
            ):
                (tdir / "bad.json").write_bytes(bad_theme)
                self.assertTrue(validate_optional_workspace_security_files(ws), f"Bad theme accepted: {bad_theme[:40]!r}")

    def test_07_ac11_mcp_http_security_64_char_redacted_header_and_server_name_diagnostics(self) -> None:
        self.assertEqual(MAX_MCP_HTTP_HEADER_BYTES, 8192)
        self.assertEqual(
            FORBIDDEN_MCP_HTTP_FRAMING_HEADERS,
            frozenset({"host", "content-length", "transfer-encoding", "connection", "keep-alive", "upgrade", "te", "trailer"}),
        )

        self.assertEqual(validate_mcp_server_http_security("ok", {"url": "https://api.example.com/mcp", "headers": {"X-App": "1"}}, "mcp.json"), [])

        # Secret-like 100-char header_name AND server_name redacted & truncated <= 64 ASCII chars
        fake_sk = "sk-" + ("A" * 97)
        fake_ghp = "ghp_" + ("B" * 96)
        diag_h = _format_safe_header_name_diag(fake_sk)
        self.assertLessEqual(len(diag_h), 64)
        self.assertTrue(diag_h.isascii())
        self.assertNotIn("A" * 20, diag_h)
        self.assertIn("[REDACTED]", diag_h)

        errs_hdr = validate_mcp_server_http_security(
            fake_ghp,
            {"url": "https://api.example.com/mcp", "headers": {fake_sk: "secretValue123\r\nEvil: 1"}},
            "mcp_config.json",
        )
        self.assertTrue(errs_hdr)
        for err in errs_hdr:
            self.assertNotIn("A" * 20, err)
            self.assertNotIn("B" * 20, err)
            self.assertNotIn("secretValue123", err)
            self.assertTrue(err.isascii())

        # Embedded URL credentials never echoed
        secret_url = "https://user:superSecretToken99@example.com/mcp"
        cred_errs = validate_mcp_server_http_security(fake_sk, {"url": secret_url}, "mcp_config.json")
        self.assertTrue(cred_errs)
        for err in cred_errs:
            self.assertNotIn("superSecretToken99", err)
            self.assertNotIn("user:superSecretToken99@example.com", err)
            self.assertNotIn("A" * 20, err)

        for bad_url in ("https://example.com:/mcp", "http://[::1]:/mcp", "https://example.com:70000/mcp", "ftp://example.com/mcp"):
            self.assertTrue(validate_mcp_server_http_security("s", {"url": bad_url}, "mcp.json"), bad_url)
        for hdr in sorted(FORBIDDEN_MCP_HTTP_FRAMING_HEADERS):
            self.assertTrue(validate_mcp_server_http_security("s", {"url": "https://api.example.com/mcp", "headers": {hdr.title(): "x"}}, "mcp.json"))


if __name__ == "__main__":
    unittest.main()
