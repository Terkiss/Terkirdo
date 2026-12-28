from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import os  # noqa: F401
import re

FILE_WRITE_TOOLS = {
    "write_file",
    "edit_file",
    "notebook_edit",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
}

BUILTIN_SUBAGENT_TYPES = {"self", "research", "browser", "image-generator"}

CANONICAL_ROLE_MODELS = {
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

READ_ONLY_ROLES = {
    "legion-commander",
    "ralph-orchestrator",
    "terukirdo-plan",
    "first-reviewer",
    "tech-expert",
    "universal-final-controller",
    "final-approach-control",
}

CROSS_REVIEW_EXEMPT_ROLES = frozenset({"first-reviewer", "tech-expert"})

MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5

ORCHESTRATOR_ROLES = frozenset({"legion-commander", "ralph-orchestrator"})

LEAF_CANONICAL_ROLES = frozenset(CANONICAL_ROLE_MODELS) - ORCHESTRATOR_ROLES

PERMANENT_PROTECTED_FILES = frozenset(
    {
        ".gitmodules",
        "AGENTS.md",
        "GEMINI.md",
        "Terukirdo_Protocol_v6.1.md",
        "MEMORY.md",
    }
)

WINDOWS_RESERVED_DEVICE_STEMS = frozenset(
    {
        "con",
        "prn",
        "aux",
        "nul",
        "conin$",
        "conout$",
        "clock$",
        *(f"com{i}" for i in range(0, 10)),
        *(f"lpt{i}" for i in range(0, 10)),
        "com\u00b9",
        "com\u00b2",
        "com\u00b3",
        "lpt\u00b9",
        "lpt\u00b2",
        "lpt\u00b3",
    }
)

NT_DEVICE_PREFIX_RE = re.compile(r"^(?:\\\\[?.]\\|//[?.]/|\\\?\?\\|/\?\?/)")
ADMIN_SHARE_NAME_RE = re.compile(r"^(?:[a-z]\$|admin\$|ipc\$)$", re.IGNORECASE)
VCS_INTERNAL_NAMES = frozenset({".git", ".jj", ".hg", ".svn"})
VCS_SHORTNAME_RE = re.compile(r"^(?:git|jj|hg|svn)~\d+$", re.IGNORECASE)
GIT_SHORTNAME_RE = re.compile(r"^git~\d+$", re.IGNORECASE)
PS_REGISTRY_PROVIDER_RE = re.compile(
    r"^(?:(?:[A-Za-z0-9_.]+[/\\])?Registry::|(?:HKLM|HKCU|HKCR|HKU|HKCC):)",
    re.IGNORECASE,
)
PS_FILESYSTEM_PREFIX_RE = re.compile(
    r"^(?:Microsoft\.PowerShell\.Core[/\\])?FileSystem::",
    re.IGNORECASE,
)
BLANKET_WILDCARD_SEGMENTS = {"*", "*.*", "**", ".*", "?"}

SAFE_CONV_ID_RE = re.compile(r"\A[A-Za-z0-9_][A-Za-z0-9._-]{0,127}\Z")


def _is_safe_conversation_id(conv_id: object) -> bool:
    if not isinstance(conv_id, str):
        return False
    if not conv_id or conv_id != conv_id.strip():
        return False
    return (
        ".." not in conv_id
        and not conv_id.endswith(".")
        and bool(SAFE_CONV_ID_RE.fullmatch(conv_id))
    )


def _merge_hook_decisions(results: list[tuple[str, str]]) -> tuple[str, str]:
    final_decision = "allow"
    final_reason = ""
    for dec, rsn in results:
        if dec == "deny":
            return "deny", rsn
        if dec == "force_ask" and final_decision != "deny":
            final_decision = "force_ask"
            if not final_reason:
                final_reason = rsn
    return final_decision, final_reason
