#!/usr/bin/env python3
import json
import os
import re
import shlex
import sys
from pathlib import Path

VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}

VALID_RULE_TRIGGERS = {"always_on", "model_decision", "glob", "manual"}

MAX_RULE_FILE_BYTES = 24000

# Antigravity CLI v1.5.7 14-slug baseline catalog (preserved for v1.5.7 backward-compatibility;
# see GEMINI_CLI_V1512_CATALOG_MODELS below for the full Antigravity CLI v1.5.12 20-slug catalog)
GEMINI_CLI_CATALOG_MODELS = {
    "gemini-4-carbon-low",
    "gemini-4-carbon-medium",
    "gemini-4-carbon-high",
    "gemini-4-argon-low",
    "gemini-4-argon-medium",
    "gemini-4-argon-high",
    "gemini-4-hydrogen-low",
    "gemini-4-hydrogen-medium",
    "gemini-4-hydrogen-high",
    "gemini-4-hydrogen-xhigh",
    "gemini-pro-orchestrator",
    "gemini-3.8-flash-low",
    "gemini-3.8-flash-medium",
    "gemini-3.8-flash-high",
}

GEMINI_CLI_NEON_MODELS = {
    "gemini-4-neon-low",
    "gemini-4-neon-medium",
    "gemini-4-neon-high",
    "gemini-4-neon-xhigh",
}

GEMINI_CLI_ORCHESTRATOR_MODELS = {
    "gemini-pro-orchestrator",
    "gemini-pro-orchestrator-neon",
    "gemini-pro-orchestrator-argon",
}

GEMINI_CLI_V1512_CATALOG_MODELS = (
    GEMINI_CLI_CATALOG_MODELS
    | GEMINI_CLI_NEON_MODELS
    | GEMINI_CLI_ORCHESTRATOR_MODELS
)

AGY_CLI_EXTERNAL_MODELS = {
    "claude-opus-5-5-low",
    "claude-opus-5-5-medium",
    "claude-opus-5-5-high",
    "claude-sonnet-5-5-low",
    "claude-sonnet-5-5-medium",
    "claude-sonnet-5-5-high",
    "gpt-oss-120b-medium",
}

AGY_CLI_V1516_CATALOG_MODELS = (
    GEMINI_CLI_V1512_CATALOG_MODELS
    | AGY_CLI_EXTERNAL_MODELS
)

# 2026-12-01 server-side agy models catalog pruning (7 standalone slugs retired from live RPC;
# gemini-pro-orchestrator-argon and subagent Model="pro"/"flash" wire tiers remain active)
AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS = {
    "gemini-4-argon-low",
    "gemini-4-argon-medium",
    "gemini-4-argon-high",
    "gemini-3.8-flash-low",
    "gemini-3.8-flash-medium",
    "gemini-3.8-flash-high",
    "gpt-oss-120b-medium",
}

AGY_CLI_V1520_GEMINI_MODELS = (
    GEMINI_CLI_V1512_CATALOG_MODELS - AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS
)

AGY_CLI_V1520_EXTERNAL_MODELS = (
    AGY_CLI_EXTERNAL_MODELS - AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS
)

# Antigravity CLI v1.5.20 live 20-slug catalog (14 Gemini 4 + 6 Claude 5.5)
AGY_CLI_V1520_CATALOG_MODELS = (
    AGY_CLI_V1520_GEMINI_MODELS | AGY_CLI_V1520_EXTERNAL_MODELS
)

# Antigravity CLI v1.5.23 live 20-slug catalog (2026-12-03; 100% parity with v1.5.20)
AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS = frozenset(AGY_CLI_V1520_RETIRED_STANDALONE_SLUGS)
AGY_CLI_V1523_GEMINI_MODELS = frozenset(AGY_CLI_V1520_GEMINI_MODELS)
AGY_CLI_V1523_EXTERNAL_MODELS = frozenset(AGY_CLI_V1520_EXTERNAL_MODELS)
AGY_CLI_V1523_CATALOG_MODELS = AGY_CLI_V1523_GEMINI_MODELS | AGY_CLI_V1523_EXTERNAL_MODELS

# Antigravity CLI v1.5.28 live 20-slug catalog (100% parity with v1.5.23 & v1.5.20)
AGY_CLI_V1528_RETIRED_STANDALONE_SLUGS = frozenset(AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS)
AGY_CLI_V1528_GEMINI_MODELS = frozenset(AGY_CLI_V1523_GEMINI_MODELS)
AGY_CLI_V1528_EXTERNAL_MODELS = frozenset(AGY_CLI_V1523_EXTERNAL_MODELS)
AGY_CLI_V1528_CATALOG_MODELS = AGY_CLI_V1528_GEMINI_MODELS | AGY_CLI_V1528_EXTERNAL_MODELS

# Antigravity CLI v1.5.29 live 20-slug catalog (2026-12-12; 100% parity with v1.5.28, v1.5.23 & v1.5.20)
AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS = frozenset(AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS)
AGY_CLI_V1529_GEMINI_MODELS = frozenset(AGY_CLI_V1523_GEMINI_MODELS)
AGY_CLI_V1529_EXTERNAL_MODELS = frozenset(AGY_CLI_V1523_EXTERNAL_MODELS)
AGY_CLI_V1529_CATALOG_MODELS = AGY_CLI_V1529_GEMINI_MODELS | AGY_CLI_V1529_EXTERNAL_MODELS

# Antigravity CLI v1.5.30 live 20-slug catalog (2026-12-15; 100% parity with v1.5.29, v1.5.28, v1.5.23 & v1.5.20)
AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS = frozenset(AGY_CLI_V1529_RETIRED_STANDALONE_SLUGS)
AGY_CLI_V1530_GEMINI_MODELS = frozenset(AGY_CLI_V1529_GEMINI_MODELS)
AGY_CLI_V1530_EXTERNAL_MODELS = frozenset(AGY_CLI_V1529_EXTERNAL_MODELS)
AGY_CLI_V1530_CATALOG_MODELS = AGY_CLI_V1530_GEMINI_MODELS | AGY_CLI_V1530_EXTERNAL_MODELS

# Antigravity CLI v1.5.31 live 20-slug catalog (2026-12-16; 100% parity with v1.5.30..v1.5.20)
AGY_CLI_V1531_RETIRED_STANDALONE_SLUGS = frozenset(AGY_CLI_V1530_RETIRED_STANDALONE_SLUGS)
AGY_CLI_V1531_GEMINI_MODELS = frozenset(AGY_CLI_V1530_GEMINI_MODELS)
AGY_CLI_V1531_EXTERNAL_MODELS = frozenset(AGY_CLI_V1530_EXTERNAL_MODELS)
AGY_CLI_V1531_CATALOG_MODELS = AGY_CLI_V1531_GEMINI_MODELS | AGY_CLI_V1531_EXTERNAL_MODELS

# Antigravity CLI v1.5.32 live 20-slug catalog (2026-12-17; 100% parity with v1.5.31..v1.5.20)
AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS = frozenset(AGY_CLI_V1531_RETIRED_STANDALONE_SLUGS)
AGY_CLI_V1532_GEMINI_MODELS = frozenset(AGY_CLI_V1531_GEMINI_MODELS)
AGY_CLI_V1532_EXTERNAL_MODELS = frozenset(AGY_CLI_V1531_EXTERNAL_MODELS)
AGY_CLI_V1532_CATALOG_MODELS = AGY_CLI_V1532_GEMINI_MODELS | AGY_CLI_V1532_EXTERNAL_MODELS

AGENTS_MD_TEMPLATE_BUDGET_BYTES = 20000

FORBIDDEN_AGENT_TOOLS = {"run_workflow", "swarm"}

GROUPED_HOOK_EVENTS = {"PreToolUse", "PostToolUse"}
FLAT_HOOK_EVENTS = {"Stop", "SessionStart", "PreInvocation", "PostInvocation"}

WRITE_TOOLS = {"write_file", "edit_file", "notebook_edit"}
REQUIRED_AGENT_TOOLS = {"view_file"}
REQUIRED_WORKER_TOOLS = {"write_file", "edit_file", "run_command", "view_file"}
REQUIRED_SHELL_VERIFIER_TOOLS = {"run_command", "view_file"}
REQUIRED_ORCHESTRATOR_TOOLS = {"invoke_subagent", "manage_subagents", "view_file", "send_message", "run_command"}

TOOL_ALIAS_CONFLICTS = [
    (
        {"view_file", "read_file"},
        "view_file and read_file both resolve to read_file in Antigravity CLI v1.5.7 and crash subagent executor construction",
    ),
    (
        {"write_file", "write_to_file"},
        "write_file and write_to_file conflict as duplicate file-write tool aliases in subagent executor construction",
    ),
    (
        {"edit_file", "replace_file_content"},
        "edit_file and replace_file_content conflict as duplicate file-edit tool aliases in subagent executor construction",
    ),
]

EXPECTED_AGENTS = [
    "ralph-orchestrator",
    "terukirdo-plan",
    "agy-worker",
    "first-reviewer",
    "tech-expert",
    "universal-final-controller",
    "final-approach-control",
    "legion-commander",
    "legion-worker",
]

EXPECTED_AGENT_MODELS = {
    "legion-commander": "inherit",
    "ralph-orchestrator": "inherit",
    "terukirdo-plan": "pro",
    "agy-worker": "inherit",
    "legion-worker": "inherit",
    "first-reviewer": "pro",
    "tech-expert": "pro",
    "universal-final-controller": "flash",
    "final-approach-control": "flash",
}

BUILTIN_SUBAGENT_TYPES = {"self", "research", "browser", "image-generator"}

WRITE_ROLES = {"agy-worker", "legion-worker"}

READ_ONLY_ROLES = set(EXPECTED_AGENTS) - WRITE_ROLES

FORBIDDEN_SKILL_PATTERNS = (
    "model: opus",
    "model: sonnet",
    "auto_evolve.py",
    "implementation-playbook.md",
    "undetected_chromedriver",
    ".agent/skills/",
    ".claude4net",
    "model: neon",
    "model: gemini-4-neon",
    "model: claude-",
    "model: gpt-oss",
    "run_workflow(",
)

IGNORED_SKILL_SCAN_DIRS = {
    "skillopt-engine",
    ".venv",
    "venv",
    "node_modules",
    "site-packages",
    "__pycache__",
    ".git",
    ".pytest_cache",
}

FENCE_RE = re.compile(r"^`{3,}")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MD_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
RULE_INCLUDE_RE = re.compile(r"@\[([^\]]*)\]\(([^)\n]*)\)")
SKILL_REL_PATH_RE = re.compile(r"\.agents/skills/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+")
PROJECT_CUSTOM_BLOCK_RE = re.compile(
    r"<!--\s*PROJECT-CUSTOM:START\s*-->[\s\S]*?(?:<!--\s*PROJECT-CUSTOM:END\s*-->|\Z)",
    re.IGNORECASE,
)


def strip_code_blocks_and_inline(markdown_text):
    """Remove fenced code blocks and inline code spans before link extraction."""
    outside_fences = []
    in_fence = False
    fence_marker = None
    for line in markdown_text.splitlines():
        stripped = line.strip()
        m = FENCE_RE.match(stripped)
        if m:
            ticks = m.group(0)
            if not in_fence:
                in_fence = True
                fence_marker = ticks
            elif len(ticks) >= len(fence_marker):
                in_fence = False
                fence_marker = None
            continue
        if not in_fence:
            outside_fences.append(INLINE_CODE_RE.sub("", line))
    return "\n".join(outside_fences)


def _has_existing_or_symlink_chain(start_parent: Path, segments: list[str]) -> bool:
    cur = start_parent
    for seg in segments:
        cur = cur / seg
        try:
            if cur.is_symlink():
                return True
        except OSError:
            return False
    try:
        return cur.exists()
    except OSError:
        return False


def _validate_workspace_rule_includes(
    rule_path: Path, text: str, base_dir: Path, rel_label: str
) -> list[str]:
    errors: list[str] = []
    base_root = Path(base_dir)
    stripped = strip_code_blocks_and_inline(text)
    for match in RULE_INCLUDE_RE.finditer(stripped):
        label = match.group(1)
        raw_target = match.group(2)
        if "\x00" in raw_target or "%00" in raw_target.lower():
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target!r})' in {rel_label} contains prohibited NUL byte"
            )
            continue

        target_clean = raw_target.strip()
        if not target_clean:
            errors.append(f"Workspace rule include '@[{label}]()' in {rel_label} has an empty target path")
            continue

        low_target = target_clean.lower()
        if low_target.startswith(("file:", "http:", "https:")):
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} must use a relative workspace path, not URI '{target_clean}'"
            )
            continue

        target_path_str = target_clean.split("#", 1)[0].strip()
        if not target_path_str:
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} has an empty file target"
            )
            continue

        if target_path_str.startswith("~"):
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} cannot use home-relative '~' path"
            )
            continue

        if (
            target_path_str.startswith(("\\\\", "//", "/", "\\"))
            or re.match(r"^[A-Za-z]:", target_path_str)
            or os.path.isabs(target_path_str)
        ):
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} must be a relative workspace path "
                "(absolute, Windows drive, and UNC paths are forbidden)"
            )
            continue

        norm_rel = target_path_str.replace("\\", "/")
        raw_segments = [seg for seg in norm_rel.split("/") if seg != ""]
        if not raw_segments or ".." in raw_segments:
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} escapes workspace boundary via '..' traversal"
            )
            continue

        segments = [seg for seg in raw_segments if seg != "."]
        if not segments:
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} does not reference a valid workspace file"
            )
            continue

        cand_from_rule = rule_path.parent.joinpath(*segments)
        cand_from_base = base_root.joinpath(*segments)
        if rule_path.parent != base_root and _has_existing_or_symlink_chain(rule_path.parent, segments):
            candidate_path = cand_from_rule
        else:
            candidate_path = cand_from_base

        try:
            resolved_base = base_root.resolve(strict=False)
            resolved_target = candidate_path.resolve(strict=False)
            resolved_target.relative_to(resolved_base)
        except (OSError, RuntimeError, ValueError):
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} resolves outside workspace boundary"
            )
            continue

        if not candidate_path.is_file():
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} references missing file '{target_path_str}'"
            )

    return errors


def parse_frontmatter(content):
    if not content.startswith("---"):
        return None, "File does not start with YAML frontmatter delimiter '---'"

    parts = content.split("---", 2)
    if len(parts) < 3:
        return None, "File does not contain closing YAML frontmatter delimiter '---'"

    frontmatter_text = parts[1]
    body_text = parts[2]

    metadata = {}
    lines = frontmatter_text.splitlines()
    current_key = None
    folded_mode = False
    folded_lines = []
    list_mode = False
    list_items = []

    for line in lines:
        line_stripped = line.strip()
        if not line_stripped or line_stripped.startswith("#"):
            continue

        if list_mode:
            if line_stripped.startswith("- "):
                item = line_stripped[2:].strip().strip('"').strip("'")
                list_items.append(item)
                continue
            elif not line.startswith(" ") and not line.startswith("\t"):
                metadata[current_key] = list_items
                list_mode = False
                list_items = []
            else:
                continue

        if folded_mode:
            if ":" in line and not line.startswith(" ") and not line.startswith("\t"):
                metadata[current_key] = "\n".join(folded_lines).strip()
                folded_mode = False
                folded_lines = []
            else:
                folded_lines.append(line)
                continue

        if ":" in line and not line.startswith(" ") and not line.startswith("\t"):
            key, val = line.split(":", 1)
            key = key.strip()
            val = val.strip()

            if val in (">", "|", ">-", "|-"):
                folded_mode = True
                current_key = key
                folded_lines = []
            elif val == "":
                list_mode = True
                current_key = key
                list_items = []
            else:
                if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                    val = val[1:-1]
                elif val == "true":
                    val = True
                elif val == "false":
                    val = False
                metadata[key] = val
                current_key = key
        elif current_key and (line.startswith(" ") or line.startswith("\t")) and isinstance(metadata.get(current_key), str):
            metadata[current_key] = f"{metadata[current_key]} {line_stripped}".strip()

    if folded_mode and current_key:
        metadata[current_key] = "\n".join(folded_lines).strip()
    if list_mode and current_key:
        metadata[current_key] = list_items

    return metadata, body_text


def validate_rules_directory(base_dir):
    rules_dir = Path(base_dir) / ".agents" / "rules"
    errors = []

    if not rules_dir.is_dir():
        errors.append(f"Directory not found: {rules_dir}")
        return errors

    rule_files = sorted(
        [p for p in rules_dir.glob("*.md") if p.name.lower() != "readme.md"],
        key=lambda p: p.name,
    )
    if not rule_files:
        errors.append("No rule markdown files found in .agents/rules")
        return errors

    for rule_path in rule_files:
        rel_rule = f".agents/rules/{rule_path.name}"
        try:
            raw_bytes = rule_path.read_bytes()
        except Exception as e:
            errors.append(f"Failed to read {rel_rule}: {e}")
            continue

        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM detected in {rel_rule} (Antigravity CLI rule loader requires UTF-8 without BOM)")
            raw_bytes = raw_bytes[3:]

        if len(raw_bytes) > MAX_RULE_FILE_BYTES:
            errors.append(
                f"Rule file size {len(raw_bytes)} bytes exceeds {MAX_RULE_FILE_BYTES}-byte CLI limit in {rel_rule}"
            )

        try:
            content = raw_bytes.decode("utf-8")
        except Exception as e:
            errors.append(f"Invalid UTF-8 encoding in {rel_rule}: {e}")
            continue

        metadata, body = parse_frontmatter(content)
        if not isinstance(metadata, dict):
            errors.append(f"Invalid frontmatter in {rel_rule}: {metadata}")
            continue

        trigger = metadata.get("trigger")
        if not trigger or trigger not in VALID_RULE_TRIGGERS:
            errors.append(
                f"Invalid or missing trigger '{trigger}' in {rel_rule}: must be one of {sorted(VALID_RULE_TRIGGERS)}"
            )
        else:
            if trigger == "model_decision":
                desc = metadata.get("description")
                if not isinstance(desc, str) or not desc.strip():
                    errors.append(f"Missing required 'description' for trigger 'model_decision' in {rel_rule}")
            elif trigger == "glob":
                globs = metadata.get("globs")
                has_globs = (isinstance(globs, str) and bool(globs.strip())) or (
                    isinstance(globs, list) and len(globs) > 0
                )
                if not has_globs:
                    errors.append(f"Missing required 'globs' for trigger 'glob' in {rel_rule}")

        if not body.strip():
            errors.append(f"Empty rule body in {rel_rule}")

        errors.extend(_validate_workspace_rule_includes(rule_path, content, Path(base_dir), rel_rule))

    return errors


_HOOK_PYTHON_EXES = {"python", "python3", "py", "python.exe", "python3.exe", "py.exe"}
_HOOK_PYTHON_VERSIONED_RE = re.compile(r"^python3\.\d+(?:\.exe)?$", re.IGNORECASE)
_HOOK_SHELL_EXES = {"sh", "bash", "zsh", "pwsh", "pwsh.exe", "powershell", "powershell.exe"}
_HOOK_DIRECT_SCRIPT_EXTS = (".py", ".pyc", ".pyo", ".pyw", ".sh", ".bash", ".zsh", ".ps1", ".bat", ".cmd")
_WINDOWS_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")


def _strip_outer_quotes(token: str) -> str:
    if len(token) >= 2 and ((token[0] == '"' and token[-1] == '"') or (token[0] == "'" and token[-1] == "'")):
        return token[1:-1]
    return token


def _validate_hook_handler(handler, ctx_label, agents_root, errors):
    if not isinstance(handler, dict):
        errors.append(f"Hook handler in {ctx_label} must be a JSON object")
        return

    h_type = handler.get("type")
    if h_type != "command":
        errors.append(f"Hook handler in {ctx_label} must specify type 'command' (got '{h_type}')")

    cmd = handler.get("command")
    if not isinstance(cmd, str) or not cmd.strip():
        errors.append(f"Hook handler in {ctx_label} missing non-empty 'command'")
        return

    try:
        raw_tokens = shlex.split(cmd, posix=False)
    except ValueError:
        raw_tokens = cmd.split()

    tokens = [_strip_outer_quotes(tok) for tok in raw_tokens]
    if not tokens or not tokens[0]:
        errors.append(f"Hook handler in {ctx_label} missing executable token in 'command'")
        return

    first_tok = tokens[0]
    exe_base = first_tok.replace("\\", "/").rsplit("/", 1)[-1].lower()
    is_python_exe = exe_base in _HOOK_PYTHON_EXES or bool(_HOOK_PYTHON_VERSIONED_RE.match(exe_base))

    script_arg = None
    if is_python_exe:
        i = 1
        while i < len(tokens):
            tok = tokens[i]
            if not tok:
                i += 1
                continue
            if tok == "--":
                if i + 1 < len(tokens) and tokens[i + 1]:
                    script_arg = tokens[i + 1]
                break
            if tok in ("-c", "-m") or (
                not tok.startswith("--") and (tok.startswith("-c") or tok.startswith("-m"))
            ):
                errors.append(
                    f"Hook command in {ctx_label} must invoke a relative hook script under .agents/, "
                    f"not inline '{tok}'"
                )
                return
            if tok in ("-X", "-W", "--check-hash-based-pycs"):
                i += 2 if i + 1 < len(tokens) else 1
                continue
            if tok.startswith("-"):
                i += 1
                continue
            script_arg = tok
            break

        if not script_arg:
            errors.append(f"Hook command in {ctx_label} missing target hook script path after '{first_tok}'")
            return
    elif exe_base in _HOOK_SHELL_EXES:
        i = 1
        while i < len(tokens):
            tok = tokens[i]
            if not tok:
                i += 1
                continue
            tok_low = tok.lower()
            if tok_low in ("-c", "-command", "-encodedcommand", "-e", "-enc"):
                script_arg = None
                break
            if tok_low in ("-file", "-f"):
                if i + 1 < len(tokens) and tokens[i + 1]:
                    script_arg = tokens[i + 1]
                break
            if tok_low in ("-executionpolicy", "-ep", "-o", "-workingdirectory"):
                i += 2 if i + 1 < len(tokens) else 1
                continue
            if tok.startswith("-"):
                i += 1
                continue
            script_arg = tok
            break
    elif (
        exe_base.endswith(_HOOK_DIRECT_SCRIPT_EXTS)
        or first_tok.lower().startswith("file:")
        or first_tok.startswith((".", "\\\\", "//"))
        or "/" in first_tok
        or "\\" in first_tok
        or bool(_WINDOWS_DRIVE_PREFIX_RE.match(first_tok))
    ):
        script_arg = first_tok

    if script_arg is None:
        return

    # Rule 1 (Relative-Only): reject absolute, root (/ or \), Windows drive, UNC, or file:// paths.
    if (
        script_arg.lower().startswith("file:")
        or script_arg.startswith(("\\\\", "//", "/", "\\"))
        or bool(_WINDOWS_DRIVE_PREFIX_RE.match(script_arg))
        or os.path.isabs(script_arg)
    ):
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} must be a relative path under .agents/ "
            "(absolute, Windows drive, UNC, and file:// paths are forbidden)"
        )
        return

    # Rule 2 ('..' Traversal & Symlink Escape): keep resolved target strictly inside .agents/.
    norm_rel = script_arg.replace("\\", "/")
    segments = [seg for seg in norm_rel.split("/") if seg != ""]
    if not segments or ".." in segments:
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} escapes .agents/ via '..' parent traversal"
        )
        return

    agents_root_path = Path(agents_root)
    candidate_path = agents_root_path.joinpath(*segments)
    try:
        resolved_agents_root = agents_root_path.resolve(strict=False)
        resolved_script = candidate_path.resolve(strict=False)
        resolved_script.relative_to(resolved_agents_root)
    except (OSError, RuntimeError, ValueError):
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} resolves outside .agents/ boundary"
        )
        return

    # Rule 3 (CLI v1.5.28+ Bundle Hygiene): flag dot-prefixed and __pycache__ segments WITHOUT early return
    # so Rule 4 still appends "does not exist relative to .agents/" when the target file is missing.
    hygiene_segments = [seg for seg in segments if seg.startswith(".") or seg.lower() == "__pycache__"]
    if hygiene_segments:
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} contains dot-prefixed or '__pycache__' "
            f"segment(s) {hygiene_segments} rejected by CLI v1.5.28+ plugin bundle hygiene"
        )

    # Rule 4 (Existence relative to .agents/):
    if not candidate_path.is_file():
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} does not exist relative to .agents/ "
            f"(expected {candidate_path.as_posix()})"
        )


def validate_hooks_config(base_dir):
    agents_root = Path(base_dir) / ".agents"
    hooks_json_path = agents_root / "hooks.json"
    errors = []

    if not hooks_json_path.is_file():
        errors.append("Missing hooks configuration file: .agents/hooks.json")
        return errors

    try:
        raw_bytes = hooks_json_path.read_bytes()
    except Exception as e:
        errors.append(f"Failed to read .agents/hooks.json: {e}")
        return errors

    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        errors.append("UTF-8 BOM detected in .agents/hooks.json")
        raw_bytes = raw_bytes[3:]

    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as e:
        errors.append(f"Invalid JSON in .agents/hooks.json: {e}")
        return errors

    if not isinstance(data, dict):
        errors.append(".agents/hooks.json root must be a JSON object")
        return errors

    if "hooks" in data:
        errors.append(".agents/hooks.json must not wrap root definitions inside a top-level 'hooks' key")
        return errors

    safety_cfg = data.get("terukirdo-safety-policy")
    if not isinstance(safety_cfg, dict):
        errors.append("Missing required 'terukirdo-safety-policy' object in .agents/hooks.json")
    else:
        if safety_cfg.get("enabled") is not True:
            errors.append("Hook policy 'terukirdo-safety-policy.enabled' in .agents/hooks.json must be true")
        if "PreToolUse" not in safety_cfg:
            errors.append("Hook policy 'terukirdo-safety-policy' in .agents/hooks.json must define 'PreToolUse'")

    for policy_name, policy_cfg in data.items():
        if not isinstance(policy_cfg, dict):
            errors.append(f"Hook policy '{policy_name}' in .agents/hooks.json must be an object")
            continue

        for key, val in policy_cfg.items():
            if key == "enabled":
                if not isinstance(val, bool):
                    errors.append(f"Hook policy '{policy_name}.enabled' must be a boolean")
            elif key in GROUPED_HOOK_EVENTS:
                if not isinstance(val, list) or not val:
                    errors.append(f"Grouped hook event '{policy_name}.{key}' must be a non-empty list")
                    continue
                union_matcher_tokens = set()
                has_valid_group_matcher = False
                for idx, group in enumerate(val):
                    ctx = f"{policy_name}.{key}[{idx}]"
                    if not isinstance(group, dict):
                        errors.append(f"{ctx} must be an object with 'matcher' and 'hooks'")
                        continue
                    matcher = group.get("matcher")
                    if not isinstance(matcher, str) or not matcher.strip():
                        errors.append(f"{ctx} missing non-empty 'matcher'")
                    else:
                        has_valid_group_matcher = True
                        matcher_tokens = {tok.strip() for tok in matcher.split("|") if tok.strip()}
                        union_matcher_tokens |= matcher_tokens
                        for req_tool in ("write_file", "edit_file"):
                            if req_tool not in matcher_tokens:
                                errors.append(
                                    f"{ctx} matcher must include CLI v1.5.7 tool '{req_tool}' (got '{matcher}')"
                                )
                    nested_hooks = group.get("hooks")
                    if not isinstance(nested_hooks, list) or not nested_hooks:
                        errors.append(f"{ctx} missing non-empty 'hooks' handler list")
                        continue
                    for h_idx, handler in enumerate(nested_hooks):
                        _validate_hook_handler(handler, f"{ctx}.hooks[{h_idx}]", agents_root, errors)
                if policy_name == "terukirdo-safety-policy" and key == "PreToolUse" and has_valid_group_matcher:
                    for req_pre_tool in (
                        "run_command",
                        "write_file",
                        "edit_file",
                        "notebook_edit",
                        "write_to_file",
                        "replace_file_content",
                        "multi_replace_file_content",
                        "invoke_subagent",
                        "define_subagent",
                        "run_workflow",
                        "swarm",
                    ):
                        if req_pre_tool not in union_matcher_tokens:
                            errors.append(
                                f"{policy_name}.PreToolUse matchers must include Terukirdo v6.0 gated tool '{req_pre_tool}'"
                            )
            elif key in FLAT_HOOK_EVENTS:
                if not isinstance(val, list) or not val:
                    errors.append(f"Flat hook event '{policy_name}.{key}' must be a non-empty list of handlers")
                    continue
                for idx, handler in enumerate(val):
                    ctx = f"{policy_name}.{key}[{idx}]"
                    if isinstance(handler, dict) and "hooks" in handler:
                        errors.append(
                            f"Flat hook event '{ctx}' must NOT wrap handlers inside a nested 'hooks' key "
                            "(Antigravity CLI v1.5.7 requires flat handler objects for Stop/SessionStart/PreInvocation/PostInvocation)"
                        )
                        continue
                    _validate_hook_handler(handler, ctx, agents_root, errors)
            else:
                errors.append(f"Unsupported hook event or field '{key}' in '{policy_name}' (.agents/hooks.json)")

    return errors


def validate_skills_directory(base_dir, strict=False):
    skills_dir = Path(base_dir) / ".agents" / "skills"
    errors = []

    if not skills_dir.is_dir():
        errors.append(f"Directory not found: {skills_dir}")
        return errors

    skill_folders = sorted(
        [
            d
            for d in skills_dir.iterdir()
            if d.is_dir() and d.name not in IGNORED_SKILL_SCAN_DIRS and not d.name.startswith(".")
        ],
        key=lambda p: p.name,
    )
    if not skill_folders:
        errors.append("No skill directories found in .agents/skills")
        return errors

    for folder in skill_folders:
        skill_md = folder / "SKILL.md"
        rel_skill = f".agents/skills/{folder.name}/SKILL.md"
        if not skill_md.is_file():
            errors.append(f"Missing skill definition file: {rel_skill}")
            continue

        try:
            raw_bytes = skill_md.read_bytes()
            if raw_bytes.startswith(b"\xef\xbb\xbf"):
                errors.append(f"UTF-8 BOM detected in {rel_skill}")
                raw_bytes = raw_bytes[3:]
            content = raw_bytes.decode("utf-8")
        except Exception as e:
            errors.append(f"Failed to read {rel_skill}: {e}")
            continue

        metadata, _ = parse_frontmatter(content)
        if not isinstance(metadata, dict):
            errors.append(f"Invalid frontmatter in {rel_skill}: {metadata}")
            continue

        name = metadata.get("name")
        if name != folder.name:
            errors.append(f"Skill name mismatch in {rel_skill}: frontmatter name '{name}' != folder name '{folder.name}'")

        description = metadata.get("description")
        if not isinstance(description, str) or not description.strip():
            errors.append(f"Missing or empty description in {rel_skill} frontmatter")
        elif description.strip().endswith("implementa"):
            errors.append(f"Truncated description detected in {rel_skill}")

    if strict:
        for md_path in sorted(skills_dir.rglob("*.md")):
            if any(
                part in IGNORED_SKILL_SCAN_DIRS or part.startswith(".")
                for part in md_path.relative_to(skills_dir).parts
            ):
                continue
            rel_md = md_path.relative_to(base_dir).as_posix()
            try:
                text = md_path.read_text(encoding="utf-8")
            except Exception as e:
                errors.append(f"Failed to read {rel_md}: {e}")
                continue

            for forbidden in FORBIDDEN_SKILL_PATTERNS:
                if forbidden in text:
                    errors.append(f"Forbidden pattern '{forbidden}' found in {rel_md}")

            if rel_md == ".agents/skills/cluedoc/SKILL.md":
                for cluedoc_forbidden in ("<!-- cluedoc:start -->", "without being asked"):
                    if cluedoc_forbidden in text:
                        errors.append(f"Protocol-conflicting pattern '{cluedoc_forbidden}' found in {rel_md}")

            stripped = strip_code_blocks_and_inline(text)
            for match in MD_LINK_RE.finditer(stripped):
                raw_target = match.group(2).strip()
                target = raw_target.split("#", 1)[0].strip()
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                resolved = (md_path.parent / target).resolve()
                if not resolved.exists():
                    errors.append(f"Broken relative markdown link '{raw_target}' in {rel_md}")

            for match in SKILL_REL_PATH_RE.finditer(stripped):
                ref_rel = match.group(0).rstrip(".,;:)")
                if not (Path(base_dir) / ref_rel).exists():
                    errors.append(f"Missing referenced skill path '{ref_rel}' in {rel_md}")

    return errors


def validate_skills_json(base_dir: Path | str) -> list[str]:
    base_root = Path(base_dir)
    skills_json_path = base_root / ".agents" / "skills.json"
    try:
        exists_or_link = skills_json_path.exists() or skills_json_path.is_symlink()
    except OSError:
        exists_or_link = False
    if not exists_or_link:
        return []

    if skills_json_path.is_symlink() or not skills_json_path.is_file():
        return [".agents/skills.json must be a regular file inside workspace boundary"]

    errors: list[str] = []
    try:
        raw_bytes = skills_json_path.read_bytes()
    except Exception as e:
        return [f"Failed to read .agents/skills.json: {e}"]

    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        errors.append("UTF-8 BOM detected in .agents/skills.json")
        raw_bytes = raw_bytes[3:]

    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as e:
        return [*errors, f"Invalid JSON in .agents/skills.json: {e}"]

    if not isinstance(data, dict):
        return [*errors, ".agents/skills.json root must be a JSON object"]

    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        errors.append(".agents/skills.json must define a non-empty 'entries' list")
        return errors

    resolved_base = base_root.resolve(strict=False)
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f".agents/skills.json entries[{idx}] must be a JSON object")
            continue
        raw_p = entry.get("path")
        if not isinstance(raw_p, str) or not raw_p.strip():
            errors.append(f".agents/skills.json entries[{idx}] missing non-empty string 'path'")
            continue
        clean_p = raw_p.strip()
        if (
            clean_p.lower().startswith("file:")
            or clean_p.startswith(("~", "/", "\\", "\\\\", "//"))
            or bool(_WINDOWS_DRIVE_PREFIX_RE.match(clean_p))
            or os.path.isabs(clean_p)
        ):
            errors.append(
                f".agents/skills.json entries[{idx}].path '{raw_p}' must be a workspace-relative path inside repository root"
            )
            continue
        segments = [seg for seg in clean_p.replace("\\", "/").split("/") if seg != ""]
        if not segments or ".." in segments or "." in segments:
            errors.append(
                f".agents/skills.json entries[{idx}].path '{raw_p}' must not contain '..' or '.' traversal segments"
            )
            continue
        cand_dir = base_root.joinpath(*segments)
        try:
            cand_dir.resolve(strict=False).relative_to(resolved_base)
        except (OSError, RuntimeError, ValueError):
            errors.append(
                f".agents/skills.json entries[{idx}].path '{raw_p}' resolves outside workspace boundary"
            )
            continue
        if cand_dir.is_symlink() or not cand_dir.is_dir():
            errors.append(
                f".agents/skills.json entries[{idx}].path '{raw_p}' does not exist as a directory"
            )

    return errors


def _validate_slash_codex_skill_md(base_dir: Path | str) -> list[str]:
    base_root = Path(base_dir)
    resolved_base = base_root.resolve(strict=False)
    rel_skill = "docs/harness/slash-skills/codex/SKILL.md"
    skill_md = base_root / "docs" / "harness" / "slash-skills" / "codex" / "SKILL.md"
    if skill_md.is_symlink():
        return [f"Symlinked slash-skill definition is forbidden: {rel_skill}"]
    if not skill_md.is_file():
        return [f"Missing required slash-skill definition: {rel_skill}"]
    try:
        skill_md.resolve(strict=False).relative_to(resolved_base)
    except (OSError, RuntimeError, ValueError):
        return [f"Slash-skill definition resolves outside workspace boundary: {rel_skill}"]

    errors: list[str] = []
    try:
        raw_bytes = skill_md.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM detected in {rel_skill}")
            raw_bytes = raw_bytes[3:]
        text = raw_bytes.decode("utf-8")
    except Exception as e:
        return [f"Failed to read {rel_skill}: {e}"]

    metadata, _ = parse_frontmatter(text)
    if not isinstance(metadata, dict):
        errors.append(f"Invalid frontmatter in {rel_skill}: {metadata}")
    else:
        if metadata.get("name") != "codex":
            errors.append(
                f"Slash-skill name mismatch in {rel_skill}: frontmatter name '{metadata.get('name')}' != 'codex'"
            )
        desc = metadata.get("description")
        if not isinstance(desc, str) or not desc.strip():
            errors.append(f"Missing or empty description in {rel_skill} frontmatter")
        elif "/codex" not in desc:
            errors.append(f"Slash-skill {rel_skill} frontmatter description must document '/codex'")

    for forbidden in FORBIDDEN_SKILL_PATTERNS:
        if forbidden in text:
            errors.append(f"Forbidden pattern '{forbidden}' found in {rel_skill}")

    stripped = strip_code_blocks_and_inline(text)
    for match in MD_LINK_RE.finditer(stripped):
        raw_target = match.group(2).strip()
        target = raw_target.split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        resolved = (skill_md.parent / target).resolve(strict=False)
        try:
            resolved.relative_to(resolved_base)
        except (OSError, RuntimeError, ValueError):
            errors.append(
                f"Relative markdown link '{raw_target}' in {rel_skill} resolves outside workspace boundary"
            )
            continue
        if not resolved.exists():
            errors.append(f"Broken relative markdown link '{raw_target}' in {rel_skill}")

    for match in SKILL_REL_PATH_RE.finditer(stripped):
        ref_rel = match.group(0).rstrip(".,;:)")
        if not (base_root / ref_rel).exists():
            errors.append(f"Missing referenced skill path '{ref_rel}' in {rel_skill}")

    return errors


def validate_agents_md(base_dir: Path | str, strict: bool = False) -> list[str]:
    agents_md_path = Path(base_dir) / "AGENTS.md"
    if not agents_md_path.is_file():
        return []

    errors: list[str] = []
    try:
        raw = agents_md_path.read_bytes()
    except Exception as e:
        return [f"Failed to read AGENTS.md: {e}"]

    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("UTF-8 BOM detected in AGENTS.md (must be UTF-8 without BOM)")
        raw = raw[3:]

    try:
        text = raw.decode("utf-8")
    except Exception as e:
        errors.append(f"Invalid UTF-8 encoding in AGENTS.md: {e}")
        return errors

    stripped = PROJECT_CUSTOM_BLOCK_RE.sub("", text)
    template_bytes = len(stripped.encode("utf-8"))
    if template_bytes > AGENTS_MD_TEMPLATE_BUDGET_BYTES:
        errors.append(
            f"AGENTS.md template size {template_bytes} bytes exceeds "
            f"{AGENTS_MD_TEMPLATE_BUDGET_BYTES}-byte template budget"
        )

    if strict and len(raw) > MAX_RULE_FILE_BYTES:
        errors.append(
            f"AGENTS.md total size {len(raw)} bytes exceeds {MAX_RULE_FILE_BYTES}-byte CLI inline rule limit"
        )

    has_leading_fm = text.startswith("---") or text.lstrip().startswith("---")
    if has_leading_fm or strict:
        if not text.startswith("---"):
            errors.append("AGENTS.md missing leading YAML frontmatter delimiter '---' at byte 0")
        else:
            fm_match = re.match(r"\A---[ \t]*\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n([\s\S]*)|\Z)", text)
            if fm_match is None:
                errors.append(
                    "Invalid YAML frontmatter in AGENTS.md: File does not contain closing line-anchored '---' delimiter"
                )
            else:
                fm_block = fm_match.group(1)
                if "---" in fm_block:
                    errors.append("AGENTS.md frontmatter 'description' must not contain '---'")
                sanitized_text = text if "---" not in fm_block else (
                    "---\n" + fm_block.replace("---", "___") + "\n---\n" + (fm_match.group(2) or "")
                )
                meta, body = parse_frontmatter(sanitized_text)
                if not isinstance(meta, dict):
                    errors.append(f"Invalid YAML frontmatter in AGENTS.md: {meta}")
                else:
                    raw_fm_lines = [
                        ln for ln in fm_block.splitlines() if ln.strip() and not ln.strip().startswith("#")
                    ]
                    has_multiline_raw = any(
                        ln.startswith((" ", "\t"))
                        or ln.split(":", 1)[-1].strip() in (">", "|", ">-", "|-")
                        for ln in raw_fm_lines
                    )
                    raw_desc = meta.get("description") if "description" in meta else meta.get("summary")
                    if not isinstance(raw_desc, str) or not raw_desc.strip():
                        errors.append(
                            "AGENTS.md frontmatter must define a non-empty string 'description' (or 'summary')"
                        )
                    else:
                        if "\n" in raw_desc or "\r" in raw_desc or has_multiline_raw:
                            errors.append("AGENTS.md frontmatter 'description' must be a single-line string")
                        if len(raw_desc.encode("utf-8")) > 1024:
                            errors.append(
                                f"AGENTS.md frontmatter 'description' exceeds 1024 UTF-8 bytes ({len(raw_desc.encode('utf-8'))} B)"
                            )
                        if "PROJECT-CUSTOM" in raw_desc.upper():
                            errors.append("AGENTS.md frontmatter 'description' must not contain 'PROJECT-CUSTOM'")
                    if not isinstance(body, str) or not body.strip():
                        errors.append("Empty body in AGENTS.md")

    errors.extend(_validate_workspace_rule_includes(agents_md_path, text, Path(base_dir), "AGENTS.md"))
    return errors


def validate_gemini_md(base_dir: Path | str) -> list[str]:
    base_root = Path(base_dir)
    gemini_md_path = base_root / "GEMINI.md"
    try:
        exists_or_link = gemini_md_path.exists() or gemini_md_path.is_symlink()
    except OSError:
        exists_or_link = False
    if not exists_or_link:
        return []

    errors: list[str] = []
    try:
        resolved_base = base_root.resolve(strict=False)
        resolved_gemini = gemini_md_path.resolve(strict=False)
        resolved_gemini.relative_to(resolved_base)
    except (OSError, RuntimeError, ValueError):
        return ["GEMINI.md resolves outside workspace boundary"]

    if not gemini_md_path.is_file():
        return ["GEMINI.md is not a readable regular file inside workspace boundary"]

    try:
        raw = gemini_md_path.read_bytes()
    except Exception as e:
        return [f"Failed to read GEMINI.md: {e}"]

    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("UTF-8 BOM detected in GEMINI.md (must be UTF-8 without BOM)")
        raw = raw[3:]

    try:
        text = raw.decode("utf-8")
    except Exception as e:
        errors.append(f"Invalid UTF-8 encoding in GEMINI.md: {e}")
        return errors

    errors.extend(_validate_workspace_rule_includes(gemini_md_path, text, base_root, "GEMINI.md"))
    return errors


def validate_harness(strict=False, base_dir=None):
    if base_dir is None:
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    else:
        base_dir = os.path.abspath(str(base_dir))
    base_path = Path(base_dir)
    old_agents_dir = os.path.join(base_dir, "agents")
    errors = []

    if (base_path / ".agents" / "agents").exists():
        errors.append(
            "Retired custom agents directory '.agents/agents' must not exist under Terukirdo Protocol v6.0 "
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
        for role in EXPECTED_AGENTS:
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

            metadata, body = parse_frontmatter(content)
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
            if not isinstance(model_tier, str) or model_tier not in VALID_MODELS:
                errors.append(
                    f"Invalid or missing model_tier '{model_tier}' in {rel_persona}: must be one of {sorted(VALID_MODELS)}"
                )
            else:
                expected_model = EXPECTED_AGENT_MODELS.get(role)
                if expected_model and model_tier != expected_model:
                    errors.append(
                        f"Cross-Model tier mismatch in {rel_persona}: got '{model_tier}', expected '{expected_model}'"
                    )

            expected_access = "write" if role in WRITE_ROLES else "read_only"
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

        expected_persona_files = {f"{r}.md" for r in EXPECTED_AGENTS}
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
        ]
        for rel_script in required_harness_scripts:
            full_script = os.path.join(base_dir, rel_script)
            if not os.path.isfile(full_script):
                errors.append(f"Missing required harness script: {rel_script.replace(os.sep, '/')}")
        if (Path(base_dir) / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md").is_file():
            sub_skill_rel = os.path.join(
                ".agents", "skills", "terukirdo-roles", "sub-skills", "codex-worker.md"
            )
            if not os.path.isfile(os.path.join(base_dir, sub_skill_rel)):
                errors.append(
                    "Missing required sub-skill manual: .agents/skills/terukirdo-roles/sub-skills/codex-worker.md"
                )
        errors.extend(_validate_slash_codex_skill_md(base_path))

    errors.extend(validate_skills_json(base_path))
    errors.extend(validate_agents_md(base_path, strict=strict))
    errors.extend(validate_gemini_md(base_path))
    errors.extend(validate_rules_directory(base_dir))
    errors.extend(validate_hooks_config(base_dir))
    errors.extend(validate_skills_directory(base_dir, strict=strict))

    return errors


if __name__ == "__main__":
    strict = "--strict" in sys.argv
    errors = validate_harness(strict=strict)

    if errors:
        print("Harness Validation FAILED with following errors:", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        sys.exit(1)
    else:
        print("Harness Validation PASSED.")
        sys.exit(0)
