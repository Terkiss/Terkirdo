import sys

sys.dont_write_bytecode = True

import os  # noqa: F401
import re  # noqa: F401
from pathlib import Path  # noqa: F401

VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}

VALID_RULE_TRIGGERS = {"always_on", "model_decision", "glob", "manual"}

MAX_RULE_FILE_BYTES = 24000

PERMANENT_PROTECTED_FILES = frozenset(
    {
        ".gitmodules",
        "AGENTS.md",
        "GEMINI.md",
        "Terukirdo_Protocol_v6.1.md",
        "MEMORY.md",
    }
)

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

# Antigravity CLI v1.6.0-v1.6.1 live 23-slug catalog (2026-12-20; +4 Gemini Helium, -1 retired gemini-pro-orchestrator-argon)
GEMINI_CLI_HELIUM_MODELS = frozenset(
    {
        "gemini-helium-low",
        "gemini-helium-medium",
        "gemini-helium-high",
        "gemini-helium-xhigh",
    }
)
AGY_CLI_V160_HELIUM_MODELS = GEMINI_CLI_HELIUM_MODELS
AGY_CLI_V160_RETIRED_STANDALONE_SLUGS = frozenset(
    AGY_CLI_V1532_RETIRED_STANDALONE_SLUGS | {"gemini-pro-orchestrator-argon"}
)
AGY_CLI_V160_GEMINI_MODELS = frozenset(
    (AGY_CLI_V1532_GEMINI_MODELS - {"gemini-pro-orchestrator-argon"}) | GEMINI_CLI_HELIUM_MODELS
)
AGY_CLI_V160_EXTERNAL_MODELS = frozenset(AGY_CLI_V1532_EXTERNAL_MODELS)
AGY_CLI_V160_CATALOG_MODELS = AGY_CLI_V160_GEMINI_MODELS | AGY_CLI_V160_EXTERNAL_MODELS

AGY_CLI_V161_HELIUM_MODELS = AGY_CLI_V160_HELIUM_MODELS
AGY_CLI_V161_RETIRED_STANDALONE_SLUGS = AGY_CLI_V160_RETIRED_STANDALONE_SLUGS
AGY_CLI_V161_GEMINI_MODELS = AGY_CLI_V160_GEMINI_MODELS
AGY_CLI_V161_EXTERNAL_MODELS = AGY_CLI_V160_EXTERNAL_MODELS
AGY_CLI_V161_CATALOG_MODELS = AGY_CLI_V160_CATALOG_MODELS

# Antigravity CLI v1.6.2-v1.6.3 live 23-slug catalog (2026-12-24; 100% parity with v1.6.0-v1.6.1)
AGY_CLI_V162_HELIUM_MODELS = AGY_CLI_V161_HELIUM_MODELS
AGY_CLI_V162_RETIRED_STANDALONE_SLUGS = AGY_CLI_V161_RETIRED_STANDALONE_SLUGS
AGY_CLI_V162_GEMINI_MODELS = AGY_CLI_V161_GEMINI_MODELS
AGY_CLI_V162_EXTERNAL_MODELS = AGY_CLI_V161_EXTERNAL_MODELS
AGY_CLI_V162_CATALOG_MODELS = AGY_CLI_V161_CATALOG_MODELS

AGY_CLI_V163_HELIUM_MODELS = AGY_CLI_V162_HELIUM_MODELS
AGY_CLI_V163_RETIRED_STANDALONE_SLUGS = AGY_CLI_V162_RETIRED_STANDALONE_SLUGS
AGY_CLI_V163_GEMINI_MODELS = AGY_CLI_V162_GEMINI_MODELS
AGY_CLI_V163_EXTERNAL_MODELS = AGY_CLI_V162_EXTERNAL_MODELS
AGY_CLI_V163_CATALOG_MODELS = AGY_CLI_V162_CATALOG_MODELS

# Antigravity CLI v1.6.2+ personal Google Account Gemini subagent model-picker display names
# (exported under Master Decision 1-A; canonical [TERUKIRDO_ROLE: ...] subagents remain locked to VALID_MODELS)
AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS = frozenset(
    {
        "Gemini Neon (Low)",
        "Gemini Neon (Medium)",
        "Gemini Neon (High)",
        "Gemini Neon (XHigh)",
        "Gemini Carbon (Low)",
        "Gemini Carbon (Medium)",
        "Gemini Carbon (High)",
        "Gemini Helium (Low)",
        "Gemini Helium (Medium)",
        "Gemini Helium (High)",
        "Gemini Helium (XHigh)",
        "Gemini Hydrogen (Low)",
        "Gemini Hydrogen (Medium)",
        "Gemini Hydrogen (High)",
        "Gemini Hydrogen (XHigh)",
        "Orchestrator (Carbon)",
        "Orchestrator (Neon)",
    }
)

# Antigravity CLI v1.6.4 live 23-slug catalog & security validator constants (2026-12-27)
AGY_CLI_V164_HELIUM_MODELS = AGY_CLI_V163_HELIUM_MODELS
AGY_CLI_V164_RETIRED_STANDALONE_SLUGS = AGY_CLI_V163_RETIRED_STANDALONE_SLUGS
AGY_CLI_V164_GEMINI_MODELS = AGY_CLI_V163_GEMINI_MODELS
AGY_CLI_V164_EXTERNAL_MODELS = AGY_CLI_V163_EXTERNAL_MODELS
AGY_CLI_V164_CATALOG_MODELS = AGY_CLI_V163_CATALOG_MODELS
AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS = AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS
AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH = 5

# Antigravity CLI v1.6.5 live 23-slug catalog & security validator constants (2026-12-29)
AGY_CLI_V165_HELIUM_MODELS = AGY_CLI_V164_HELIUM_MODELS
AGY_CLI_V165_RETIRED_STANDALONE_SLUGS = AGY_CLI_V164_RETIRED_STANDALONE_SLUGS
AGY_CLI_V165_GEMINI_MODELS = AGY_CLI_V164_GEMINI_MODELS
AGY_CLI_V165_EXTERNAL_MODELS = AGY_CLI_V164_EXTERNAL_MODELS
AGY_CLI_V165_CATALOG_MODELS = AGY_CLI_V164_CATALOG_MODELS
AGY_CLI_V165_SUBAGENT_PICKER_DISPLAY_MODELS = AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS
AGY_CLI_V165_MAX_LOCAL_SUBAGENT_DEPTH = AGY_CLI_V164_MAX_LOCAL_SUBAGENT_DEPTH

# Antigravity CLI v1.6.6 live 23-slug catalog, canonical file-tool & security validator constants (2026-12-31)
AGY_CLI_V166_HELIUM_MODELS = AGY_CLI_V165_HELIUM_MODELS
AGY_CLI_V166_RETIRED_STANDALONE_SLUGS = AGY_CLI_V165_RETIRED_STANDALONE_SLUGS
AGY_CLI_V166_GEMINI_MODELS = AGY_CLI_V165_GEMINI_MODELS
AGY_CLI_V166_EXTERNAL_MODELS = AGY_CLI_V165_EXTERNAL_MODELS
AGY_CLI_V166_CATALOG_MODELS = AGY_CLI_V165_CATALOG_MODELS
AGY_CLI_V166_SUBAGENT_PICKER_DISPLAY_MODELS = AGY_CLI_V165_SUBAGENT_PICKER_DISPLAY_MODELS
AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH = 5
AGY_CLI_V166_CANONICAL_FILE_TOOLS = frozenset({"read_file", "write_file", "edit_file"})
AGY_CLI_V166_RETIRED_INIT_FILE_TOOLS = frozenset({"view_file", "write_to_file", "replace_file_content"})

AGENTS_MD_TEMPLATE_BUDGET_BYTES = 20000

FORBIDDEN_AGENT_TOOLS = {"run_workflow", "swarm"}

GROUPED_HOOK_EVENTS = {"PreToolUse", "PostToolUse"}
FLAT_HOOK_EVENTS = {"Stop", "SessionStart", "PreInvocation", "PostInvocation", "UserPromptSubmit"}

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
