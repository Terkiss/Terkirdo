#!/usr/bin/env python3
import sys

sys.dont_write_bytecode = True

import os

_HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if sys.path and os.path.abspath(sys.path[0]) == _HARNESS_DIR:
    sys.path.append(sys.path.pop(0))
elif _HARNESS_DIR not in sys.path:
    sys.path.append(_HARNESS_DIR)

_LAZY_EXPORTS: dict[str, str] = {
    # validators.catalog_roles
    "VALID_MODELS": "catalog_roles",
    "VALID_RULE_TRIGGERS": "catalog_roles",
    "MAX_RULE_FILE_BYTES": "catalog_roles",
    "PERMANENT_PROTECTED_FILES": "catalog_roles",
    "GEMINI_CLI_CATALOG_MODELS": "catalog_roles",
    "GEMINI_CLI_NEON_MODELS": "catalog_roles",
    "GEMINI_CLI_ORCHESTRATOR_MODELS": "catalog_roles",
    "GEMINI_CLI_V1512_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V1516_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V1520_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V1520_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V1520_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V1523_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V1523_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V1523_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V1528_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V1528_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V1528_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V1529_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V1529_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V1529_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V1530_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V1530_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V1530_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V1531_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V1531_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V1531_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V1531_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V1532_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V1532_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V1532_CATALOG_MODELS": "catalog_roles",
    "GEMINI_CLI_HELIUM_MODELS": "catalog_roles",
    "AGY_CLI_V160_HELIUM_MODELS": "catalog_roles",
    "AGY_CLI_V160_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V160_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V160_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V160_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V161_HELIUM_MODELS": "catalog_roles",
    "AGY_CLI_V161_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V161_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V161_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V161_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V162_HELIUM_MODELS": "catalog_roles",
    "AGY_CLI_V162_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V162_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V162_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V162_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V163_HELIUM_MODELS": "catalog_roles",
    "AGY_CLI_V163_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V163_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V163_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V163_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS": "catalog_roles",
    "AGY_CLI_V164_HELIUM_MODELS": "catalog_roles",
    "AGY_CLI_V164_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V164_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V164_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V164_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS": "catalog_roles",
    "AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH": "catalog_roles",
    "AGY_CLI_V165_HELIUM_MODELS": "catalog_roles",
    "AGY_CLI_V165_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V165_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V165_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V165_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V165_SUBAGENT_PICKER_DISPLAY_MODELS": "catalog_roles",
    "AGY_CLI_V165_MAX_LOCAL_SUBAGENT_DEPTH": "catalog_roles",
    "AGY_CLI_V166_HELIUM_MODELS": "catalog_roles",
    "AGY_CLI_V166_RETIRED_STANDALONE_SLUGS": "catalog_roles",
    "AGY_CLI_V166_GEMINI_MODELS": "catalog_roles",
    "AGY_CLI_V166_EXTERNAL_MODELS": "catalog_roles",
    "AGY_CLI_V166_CATALOG_MODELS": "catalog_roles",
    "AGY_CLI_V166_SUBAGENT_PICKER_DISPLAY_MODELS": "catalog_roles",
    "AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH": "catalog_roles",
    "AGY_CLI_V166_CANONICAL_FILE_TOOLS": "catalog_roles",
    "AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS": "catalog_roles",
    "AGENTS_MD_TEMPLATE_BUDGET_BYTES": "catalog_roles",
    "FORBIDDEN_AGENT_TOOLS": "catalog_roles",
    "GROUPED_HOOK_EVENTS": "catalog_roles",
    "FLAT_HOOK_EVENTS": "catalog_roles",
    "WRITE_TOOLS": "catalog_roles",
    "REQUIRED_AGENT_TOOLS": "catalog_roles",
    "REQUIRED_WORKER_TOOLS": "catalog_roles",
    "REQUIRED_SHELL_VERIFIER_TOOLS": "catalog_roles",
    "REQUIRED_ORCHESTRATOR_TOOLS": "catalog_roles",
    "TOOL_ALIAS_CONFLICTS": "catalog_roles",
    "EXPECTED_AGENTS": "catalog_roles",
    "EXPECTED_AGENT_MODELS": "catalog_roles",
    "BUILTIN_SUBAGENT_TYPES": "catalog_roles",
    "WRITE_ROLES": "catalog_roles",
    "READ_ONLY_ROLES": "catalog_roles",
    "FORBIDDEN_SKILL_PATTERNS": "catalog_roles",
    "IGNORED_SKILL_SCAN_DIRS": "catalog_roles",
    "parse_frontmatter": "catalog_roles",
    # validators.mcp_http
    "FORBIDDEN_MCP_HTTP_FRAMING_HEADERS": "mcp_http",
    "MAX_MCP_HTTP_HEADER_BYTES": "mcp_http",
    "_MCP_HTTP_HEADER_NAME_RE": "mcp_http",
    "_format_safe_header_name_diag": "mcp_http",
    "validate_mcp_server_http_security": "mcp_http",
    # validators.workspace_includes
    "FENCE_RE": "workspace_includes",
    "INLINE_CODE_RE": "workspace_includes",
    "MD_LINK_RE": "workspace_includes",
    "RULE_INCLUDE_RE": "workspace_includes",
    "SKILL_REL_PATH_RE": "workspace_includes",
    "PROJECT_CUSTOM_BLOCK_RE": "workspace_includes",
    "strip_code_blocks_and_inline": "workspace_includes",
    "_has_existing_or_symlink_chain": "workspace_includes",
    "_validate_workspace_rule_includes": "workspace_includes",
    "validate_rules_directory": "workspace_includes",
    "_HOOK_PYTHON_EXES": "workspace_includes",
    "_HOOK_PYTHON_VERSIONED_RE": "workspace_includes",
    "_HOOK_SHELL_EXES": "workspace_includes",
    "_HOOK_NODE_EXES": "workspace_includes",
    "_HOOK_DIRECT_SCRIPT_EXTS": "workspace_includes",
    "_WINDOWS_DRIVE_PREFIX_RE": "workspace_includes",
    "_is_symlink_or_junction": "workspace_includes",
    "_check_workspace_containment_no_escape": "workspace_includes",
    "_strip_outer_quotes": "workspace_includes",
    "_validate_hook_handler": "workspace_includes",
    "validate_hooks_config": "workspace_includes",
    "validate_skills_directory": "workspace_includes",
    "validate_skills_json": "workspace_includes",
    "_validate_slash_codex_skill_md": "workspace_includes",
    "_validate_slash_hermes_skill_md": "workspace_includes",
    "validate_agents_md": "workspace_includes",
    "validate_gemini_md": "workspace_includes",
    "validate_kernel_hygiene": "workspace_includes",
    # validators.plugin_jsonc_auth
    "VALID_PLUGIN_AUTH_PROVIDER_TYPES": "plugin_jsonc_auth",
    "VALID_PLUGIN_AUTH_TOP_KEYS": "plugin_jsonc_auth",
    "VALID_PLUGIN_AUTH_PROVIDER_KEYS": "plugin_jsonc_auth",
    "MAX_PLUGIN_THEME_BYTES": "plugin_jsonc_auth",
    "loads_strict_rfc8259_bytes": "plugin_jsonc_auth",
    "parse_jsonc_bytes": "plugin_jsonc_auth",
    "validate_plugin_auth_json_bytes": "plugin_jsonc_auth",
    "validate_import_manifest_json_bytes": "plugin_jsonc_auth",
    "validate_optional_workspace_security_files": "plugin_jsonc_auth",
}

__all__ = sorted([*_LAZY_EXPORTS.keys(), "validate_harness", "main"])


def _load_validator_module(submod_name: str):
    import importlib

    if _HARNESS_DIR not in sys.path:
        sys.path.append(_HARNESS_DIR)
    return importlib.import_module(f"validators.{submod_name}")


def __getattr__(name: str):
    if name.startswith("__") and name.endswith("__"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    submod_name = _LAZY_EXPORTS.get(name)
    if submod_name is not None:
        mod = _load_validator_module(submod_name)
        val = getattr(mod, name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY_EXPORTS))


def validate_harness(strict=False, base_dir=None):
    from pathlib import Path

    cr = _load_validator_module("catalog_roles")
    wi = _load_validator_module("workspace_includes")
    pa = _load_validator_module("plugin_jsonc_auth")

    if base_dir is None:
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    else:
        base_dir = os.path.abspath(str(base_dir))
    base_path = Path(base_dir)
    old_agents_dir = os.path.join(base_dir, "agents")
    errors = []

    if (base_path / ".agents" / "agents").exists():
        errors.append(
            "Retired custom agents directory '.agents/agents' must not exist under Terukirdo Protocol v6.1 "
            "(#1890 post-revert 86.8% Turn-1 KV cache & anti-abuse shield); migrate roles to '.agents/skills/terukirdo-roles/personas/'."
        )

    roles_skill_dir = base_path / ".agents" / "skills" / "terukirdo-roles"
    roles_skill_md = roles_skill_dir / "SKILL.md"
    personas_dir = roles_skill_dir / "personas"

    if not roles_skill_md.is_file():
        errors.append("Missing 9-role skill definition file: .agents/skills/terukirdo-roles/SKILL.md")

    if not personas_dir.is_dir():
        errors.append("Missing 9-role personas directory: .agents/skills/terukirdo-roles/personas")
    else:
        for role in cr.EXPECTED_AGENTS:
            rel_persona = f".agents/skills/terukirdo-roles/personas/{role}.md"
            persona_path = personas_dir / f"{role}.md"
            if not persona_path.is_file():
                errors.append(f"Missing persona file: {rel_persona}")
                continue

            try:
                raw_bytes = persona_path.read_bytes()
                if raw_bytes.startswith(b"\xef\xbb\xbf"):
                    errors.append(f"UTF-8 BOM detected in {rel_persona}")
                    raw_bytes = raw_bytes[3:]
                content = raw_bytes.decode("utf-8")
            except Exception as e:
                errors.append(f"Failed to read {rel_persona}: {e}")
                continue

            metadata, body = cr.parse_frontmatter(content)
            if not isinstance(metadata, dict):
                errors.append(f"Invalid frontmatter in {rel_persona}: {metadata}")
                continue

            role_id = metadata.get("role_id")
            if role_id != role:
                errors.append(f"Role ID mismatch in {rel_persona}: frontmatter role_id '{role_id}' != '{role}'")

            display_name = metadata.get("display_name")
            if not isinstance(display_name, str) or not display_name.strip():
                errors.append(f"Missing or empty 'display_name' in {rel_persona} frontmatter")

            description = metadata.get("description")
            if not isinstance(description, str) or not description.strip():
                errors.append(f"Missing or empty 'description' in {rel_persona} frontmatter")

            carrier = metadata.get("carrier")
            if carrier != "self":
                errors.append(f"Invalid or missing carrier '{carrier}' in {rel_persona}: must be 'self'")

            model_tier = metadata.get("model_tier")
            if not isinstance(model_tier, str) or model_tier not in cr.VALID_MODELS:
                errors.append(
                    f"Invalid or missing model_tier '{model_tier}' in {rel_persona}: must be one of {sorted(cr.VALID_MODELS)}"
                )
            else:
                expected_model = cr.EXPECTED_AGENT_MODELS.get(role)
                if expected_model and model_tier != expected_model:
                    errors.append(
                        f"Cross-Model tier mismatch in {rel_persona}: got '{model_tier}', expected '{expected_model}'"
                    )

            expected_access = "write" if role in cr.WRITE_ROLES else "read_only"
            access_mode = metadata.get("access_mode")
            if access_mode != expected_access:
                errors.append(
                    f"Access mode mismatch in {rel_persona}: got '{access_mode}', expected '{expected_access}'"
                )

            expected_slash_only = role == "legion-commander"
            slash_only = metadata.get("slash_only")
            if not isinstance(slash_only, bool) or slash_only is not expected_slash_only:
                errors.append(
                    f"Invalid or missing boolean 'slash_only: {str(expected_slash_only).lower()}' in {rel_persona} frontmatter (got {slash_only!r})"
                )

            if not body.strip():
                errors.append(f"Empty persona body in {rel_persona}")
            else:
                if role in ("first-reviewer", "tech-expert"):
                    if "No Finding Quota" not in body:
                        errors.append(f"Persona '{role}' missing required 'No Finding Quota' contract in {rel_persona}")
                    if "4-Element Defect Contract" not in body:
                        errors.append(
                            f"Persona '{role}' missing required '4-Element Defect Contract' in {rel_persona}"
                        )
                if role in ("ralph-orchestrator", "legion-commander"):
                    if "Subagent Handle Reuse" not in body:
                        errors.append(
                            f"Persona '{role}' missing required 'Subagent Handle Reuse' contract in {rel_persona}"
                        )
                    if "send_message" not in body:
                        errors.append(
                            f"Persona '{role}' missing required 'send_message' handle reuse rule in {rel_persona}"
                        )
                if role in ("universal-final-controller", "final-approach-control", "agy-worker", "legion-worker"):
                    if "Baseline Test Integrity" not in body:
                        errors.append(
                            f"Persona '{role}' missing required 'Baseline Test Integrity' contract in {rel_persona}"
                        )

        expected_persona_files = {f"{r}.md" for r in cr.EXPECTED_AGENTS}
        for entry in sorted(personas_dir.iterdir(), key=lambda p: p.name):
            if entry.is_file() and entry.suffix.lower() == ".md" and entry.name not in expected_persona_files:
                errors.append(f"Unexpected persona file found: .agents/skills/terukirdo-roles/personas/{entry.name}")

    if os.path.isdir(old_agents_dir):
        for f in os.listdir(old_agents_dir):
            if f not in ["README.md", ".gitkeep"] and f.endswith(".md"):
                errors.append(f"Stale duplicate agent file found in root agents/ directory: agents/{f}")

    required_legion_scripts = [
        os.path.join(".agents", "skills", "agent-legion", "scripts", "partition_validator.py"),
        os.path.join(".agents", "skills", "agent-legion", "scripts", "legion_radio.py"),
    ]
    for rel_script in required_legion_scripts:
        full_script = os.path.join(base_dir, rel_script)
        if not os.path.isfile(full_script):
            errors.append(f"Missing required Agent Legion script: {rel_script.replace(os.sep, '/')}")

    if strict:
        required_harness_scripts = [
            os.path.join("scripts", "hermes_guest.py"),
            os.path.join("scripts", "harness", "codex_worker.py"),
            os.path.join("scripts", "harness", "hermes_worker.py"),
        ]
        for rel_script in required_harness_scripts:
            full_script = os.path.join(base_dir, rel_script)
            if not os.path.isfile(full_script):
                errors.append(f"Missing required harness script: {rel_script.replace(os.sep, '/')}")
        if (Path(base_dir) / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md").is_file():
            for sub_name in ("codex-worker.md", "hermes-worker.md"):
                sub_skill_rel = os.path.join(
                    ".agents", "skills", "terukirdo-roles", "sub-skills", sub_name
                )
                if not os.path.isfile(os.path.join(base_dir, sub_skill_rel)):
                    errors.append(
                        f"Missing required sub-skill manual: .agents/skills/terukirdo-roles/sub-skills/{sub_name}"
                    )
        errors.extend(wi._validate_slash_codex_skill_md(base_path))
        errors.extend(wi._validate_slash_hermes_skill_md(base_path))
        errors.extend(wi.validate_kernel_hygiene(base_path))

    errors.extend(wi.validate_skills_json(base_path))
    errors.extend(pa.validate_optional_workspace_security_files(base_path))
    errors.extend(wi.validate_agents_md(base_path, strict=strict))
    errors.extend(wi.validate_gemini_md(base_path))
    errors.extend(wi.validate_rules_directory(base_dir))
    errors.extend(wi.validate_hooks_config(base_dir))
    errors.extend(wi.validate_skills_directory(base_dir, strict=strict))

    return errors


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    strict = "--strict" in args
    errors = validate_harness(strict=strict)

    if errors:
        print("Harness Validation FAILED with following errors:", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 1
    print("Harness Validation PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
