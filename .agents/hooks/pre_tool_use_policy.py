#!/usr/bin/env python3
import sys

sys.dont_write_bytecode = True

import base64
import fnmatch
import ipaddress
import re
import json
import posixpath
import shlex
import os
import subprocess
import urllib.parse
from pathlib import Path
from common import (
    HookPayloadError,
    load_input,
    load_input_strict,
    respond_json,
    log_stderr,
    normalize_path,
    find_repo_root,
    check_secret_in_content,
    unwrap_customization_dir,
    resolve_repo_root,
)

FILE_WRITE_TOOLS = {
    "write_file",
    "edit_file",
    "notebook_edit",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
}

# Absolute Deny Command list
DENY_CMD_REGEX = [
    (r"\brm\s+-[^;\n]*(?:r[^;\n]*f|f[^;\n]*r)\s+/(?=$|\s|\*|\b)", "destructive root deletion (rm -rf /)"),
    (r"\bterraform\s+destroy\b", "destructive infrastructure destroy (terraform destroy)"),
    (r"(?i)\bFormat-Volume\b", "destructive disk formatting (Format-Volume)"),
    (r"\bdotnet\s+ef\s+database\s+drop\b", "destructive database drop (dotnet ef database drop)"),
    (r"(?i)\bDrop-Database\b", "destructive database drop (Drop-Database)"),
]

# Force Ask Command list
FORCE_ASK_CMD_REGEX = [
    (r"\bterraform\s+apply\b", "Terraform infrastructure mutation"),
    (r"\bkubectl\s+(apply|delete|rollout|scale)\b", "Kubernetes production-impacting operation"),
    (r"\bfirebase\s+deploy\b", "Firebase production deploy"),
    (r"\bgcloud\s+app\s+deploy\b", "Google Cloud production deploy"),
    (r"\bfastlane\s+(deliver|supply|pilot|deploy)\b", "Fastlane mobile release action"),
    (r"\bdotnet\s+ef\s+database\s+update\b", "EF Core database migration"),
    (r"\b(npm|yarn|pnpm)\s+install\b", "package dependency installation"),
    (r"\bpip\s+install\b", "python package installation"),
    (r"\bflutter\s+pub\s+(add|get)\b", "Flutter package dependency action"),
]

SLASH_TRIGGER_PATTERN = re.compile(r"(?:^|\s|\[|\"|\'|>)(/agent-legion|/legion)(?=$|\s|\]|\"|\'|:|<)")
SWARM_SLASH_PATTERN = re.compile(r"(?:^|\s|\[|\"|\'|>)(/swarm)(?=$|\s|\]|\"|\'|:|<|,|\.|!|\?)")
ULTIMATE_MAKE_SLASH_PATTERN = re.compile(r"(?:^|\s|\[|\"|\'|>)(/ultimate-make)(?=$|\s|\]|\"|\'|:|<|,|\.|!|\?)")
ULTIMATE_MAKE_USER_PATTERN = re.compile(
    r"(?i)(?:(?<![a-z0-9_./-])/ultimate-make(?![a-z0-9_./-])|(?<![a-z0-9_./-])ultimate[\s_-]?make(?![a-z0-9_./-])|얼티밋\s*메이크)"
)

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

TERUKIRDO_ROLE_RE = re.compile(r"\[TERUKIRDO_ROLE:\s*([A-Za-z0-9_-]+)\s*\]", re.IGNORECASE)
PERSONA_PATH_RE = re.compile(r"personas/([a-z0-9-]+)\.md\b", re.IGNORECASE)

CANONICAL_ROLE_DISPLAY_PREFIXES = (
    ("legion commander", "legion-commander"),
    ("ralph orchestrator", "ralph-orchestrator"),
    ("terukirdo plan", "terukirdo-plan"),
    ("agy worker", "agy-worker"),
    ("legion worker", "legion-worker"),
    ("first reviewer", "first-reviewer"),
    ("tech expert", "tech-expert"),
    ("universal final controller", "universal-final-controller"),
    ("final approach control", "final-approach-control"),
)

READONLY_GIT_SUBCOMMANDS = {
    "status",
    "diff",
    "log",
    "show",
    "rev-parse",
    "ls-files",
    "ls-tree",
    "cat-file",
    "blame",
    "shortlog",
    "describe",
    "for-each-ref",
    "name-rev",
    "merge-base",
    "rev-list",
    "grep",
    "version",
    "help",
    "clean",
    "branch",
}

SAFE_GIT_BRANCH_ARGS = {
    "--list",
    "-l",
    "-a",
    "--all",
    "-r",
    "--remotes",
    "--show-current",
    "-v",
    "-vv",
    "--verbose",
    "--color",
    "--no-color",
}

MUTATING_SHELL_VERBS = {
    "rm",
    "rmdir",
    "unlink",
    "del",
    "erase",
    "rd",
    "ri",
    "remove-item",
    "remove-itemproperty",
    "rp",
    "clear-content",
    "clear-item",
    "clear-itemproperty",
    "clc",
    "cli",
    "clp",
    "touch",
    "truncate",
    "mkdir",
    "md",
    "ni",
    "new-item",
    "sc",
    "ac",
    "si",
    "sp",
    "set-content",
    "add-content",
    "set-item",
    "set-itemproperty",
    "out-file",
    "tee",
    "tee-object",
    "mv",
    "cp",
    "move",
    "copy",
    "xcopy",
    "robocopy",
    "ren",
    "rename",
    "mi",
    "move-item",
    "ci",
    "cpi",
    "copy-item",
    "rni",
    "rename-item",
    "install",
    "chmod",
    "chown",
    "attrib",
    "icacls",
    "patch",
    "iex",
    "invoke-expression",
    "start-process",
    "saps",
    "invoke-item",
    "ii",
    "invoke-wmimethod",
    "invoke-cimmethod",
    "new-object",
    "export-csv",
    "epcsv",
    "export-clixml",
    "epx",
    "start-transcript",
    "compress-archive",
    "expand-archive",
    "unzip",
    "zip",
    "new-itemproperty",
    "set-acl",
    "mklink",
    "fsutil",
    "ln",
    "dd",
    "rsync",
    "scp",
    "sftp",
    "bitsadmin",
    "start-bitstransfer",
}

UNQUOTED_FILE_REDIRECT_RE = re.compile(
    r"(?<![->0-9=])(?:(?:[0-9*]|&)?>>?)(?![>&])\s*(?!(?:nul|\$null|/dev/null)(?=$|[\s;|&)]))(?=\S)",
    re.IGNORECASE,
)

SAFE_NULL_OR_FD_REDIRECT_STRIP_RE = re.compile(
    r"(?:[0-9*]?>&[0-9]|(?:[0-9*]|&)?>>?\s*(?:nul|\$null|/dev/null)(?=$|[\s;|&)]))",
    re.IGNORECASE,
)

DOTNET_STATIC_CALL_RE = re.compile(r"\[[A-Za-z0-9_.]+\]::")
PS_SCRIPTBLOCK_RE = re.compile(r"(?:^|[;&|\n]\s*)&?\s*\{")
PS_EVAL_OR_SPAWN_RE = re.compile(
    r"\b(?:iex|invoke-expression|start-process|saps|invoke-item|invoke-wmimethod|invoke-cimmethod)\b",
    re.IGNORECASE,
)
PYTHON_EXEC_RE = re.compile(r"^(?:python(?:\d+(?:\.\d+)*)?|py)$", re.IGNORECASE)
READONLY_PYTHON_MODULES = {"unittest", "pytest", "py_compile", "ast", "json.tool", "flake8", "mypy", "ruff"}

PYTHON_INLINE_WRITE_RE = re.compile(
    r"(?:\bopen\s*\("
    r"|\.\s*(?:open|write_text|write_bytes|touch|unlink|rmdir|mkdir|rename|replace)\s*\("
    r"|\b(?:shutil|tempfile|subprocess|urllib|socket|requests|httpx|aiohttp|ctypes|importlib|builtins)\b"
    r"|\bhttp\s*\.\s*client\b"
    r"|\bio\s*\.\s*(?:open|FileIO)\b"
    r"|\bcodecs\s*\.\s*open\b"
    r"|\bos\s*\.\s*(?:remove|unlink|rmdir|removedirs|rename|replace|makedirs|mkdir|open|system|popen|spawn\w*|exec\w*)\b"
    r"|\b(?:eval|exec|__import__|compile)\s*\()",
    re.IGNORECASE,
)

LS_CONTROL_PLANE_RO_RE = re.compile(
    r"(?:ANTIGRAVITY_LS_ADDRESS|ANTIGRAVITY_CSRF_TOKEN|x-antigravity-csrf-token"
    r"|ConversationService|LanguageServerService"
    r"|DeleteConversation|CreateConversation|UpdateConversation)",
    re.IGNORECASE,
)
CONVERSATION_MUTATION_WRITE_RE = re.compile(
    r"(?:ConversationService|DeleteConversation|CreateConversation|UpdateConversation)",
    re.IGNORECASE,
)
CWD_MUTATING_VERBS = {
    "cd",
    "chdir",
    "pushd",
    "popd",
    "set-location",
    "sl",
    "push-location",
    "pop-location",
}
DELETION_VERBS = {"rm", "remove-item", "ri", "del", "erase", "rd", "rmdir"}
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
GIT_SHORTNAME_RE = re.compile(r"^git~\d+$", re.IGNORECASE)
BLANKET_WILDCARD_SEGMENTS = {"*", "*.*", "**", ".*", "?"}
NPM_MUTATING_SUBCOMMANDS = {
    "exec",
    "x",
    "dlx",
    "install",
    "i",
    "add",
    "ci",
    "clean-install",
    "install-test",
    "it",
    "install-ci-test",
    "cit",
    "uninstall",
    "unlink",
    "remove",
    "rm",
    "r",
    "un",
    "update",
    "up",
    "upgrade",
    "link",
    "ln",
    "publish",
    "pack",
    "version",
    "init",
    "create",
    "pkg",
    "dedupe",
    "ddp",
    "prune",
    "rebuild",
    "rb",
    "set",
    "edit",
}

BRAIN_APP_VARIANTS = ("antigravity-cli", "antigravity", "antigravity-ide")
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


def _resolve_transcript_for_conversation_id(conv_id: object) -> Path | None:
    if not _is_safe_conversation_id(conv_id):
        return None
    assert isinstance(conv_id, str)
    home_gemini = Path.home() / ".gemini"
    for variant in BRAIN_APP_VARIANTS:
        fallback = (
            home_gemini
            / variant
            / "brain"
            / conv_id
            / ".system_generated"
            / "logs"
            / "transcript.jsonl"
        )
        if fallback.is_file():
            return fallback
    return None


def _resolve_transcript_path(payload: dict) -> Path | None:
    tp = payload.get("transcriptPath")
    if isinstance(tp, str) and tp.strip():
        candidate = Path(tp)
        if candidate.is_file():
            return candidate

    return _resolve_transcript_for_conversation_id(payload.get("conversationId"))


def _resolve_root_transcript_path(payload: dict) -> Path | None:
    """Resolve v1.5.22 rootConversationId strictly for read-only parent slash/session intent fallback."""
    root_conv_id = payload.get("rootConversationId")
    if not _is_safe_conversation_id(root_conv_id):
        return None
    conv_id = payload.get("conversationId")
    if isinstance(conv_id, str) and conv_id.strip() == root_conv_id:
        return None
    root_tx = _resolve_transcript_for_conversation_id(root_conv_id)
    if root_tx is None or not root_tx.is_file():
        return None
    local_tx = _resolve_transcript_path(payload)
    if local_tx is not None:
        try:
            if root_tx.resolve() == local_tx.resolve():
                return None
        except OSError:
            pass
    return root_tx


def _record_is_swarm_call(obj: dict, stripped: str) -> bool:
    if (
        '"name":"swarm"' in stripped
        or '"name": "swarm"' in stripped
        or obj.get("name") == "swarm"
        or obj.get("toolName") == "swarm"
        or (isinstance(obj.get("toolCall"), dict) and obj["toolCall"].get("name") == "swarm")
    ):
        return True
    tool_calls = obj.get("tool_calls")
    if isinstance(tool_calls, list):
        for tc in tool_calls:
            if isinstance(tc, dict) and tc.get("name") == "swarm":
                return True
    return False


def _record_executes_spec_lock(obj: dict, norm_line: str) -> bool:
    if "validate_spec_lock.py" not in norm_line:
        return False
    if "ultimate-make/skill.md" in norm_line:
        return False
    rec_type = str(obj.get("type", "")).upper()
    content_str = str(obj.get("content", ""))
    if rec_type == "GENERIC" and (
        "Showing lines " in content_str or "Partial read (lines " in content_str
    ):
        return False
    if rec_type == "PLANNER_RESPONSE":
        tool_calls = obj.get("tool_calls")
        if not isinstance(tool_calls, list):
            return False
        for tc in tool_calls:
            if isinstance(tc, dict) and tc.get("name") == "run_command":
                tc_norm = re.sub(r"[\\/]+", "/", json.dumps(tc, ensure_ascii=False)).lower()
                if "validate_spec_lock.py" in tc_norm:
                    return True
        return False
    tool_name = str(
        obj.get("name")
        or obj.get("toolName")
        or (obj.get("toolCall", {}).get("name") if isinstance(obj.get("toolCall"), dict) else "")
        or ""
    ).lower()
    if tool_name in {"read_file", "view_file", "update_steps"}:
        return False
    return True


def _extract_role_tags(text: str) -> list[str]:
    return [m.strip().lower() for m in TERUKIRDO_ROLE_RE.findall(text or "")]


def _select_bootstrap_role(candidates: list[str]) -> str | None:
    for text in candidates:
        tags = _extract_role_tags(text)
        if tags:
            for tag in tags:
                if tag in READ_ONLY_ROLES:
                    return tag
            return tags[0]
    return None


def _infer_implied_role(role_arg: object, prompt: str, explicit_role_id: str | None) -> str | None:
    raw_role = str(role_arg or "").strip().lower()
    if raw_role:
        norm_role = re.sub(r"[-_]+", " ", raw_role)
        norm_role = re.sub(r"\s+", " ", norm_role).strip()
        norm_role = re.sub(r"\s*#?\d+$", "", norm_role).strip()
        for prefix_label, role_slug in CANONICAL_ROLE_DISPLAY_PREFIXES:
            if norm_role == prefix_label or norm_role.startswith(prefix_label + " "):
                return role_slug

    if explicit_role_id is None and prompt:
        persona_hits = sorted(
            {
                m.strip().lower()
                for m in PERSONA_PATH_RE.findall(prompt)
                if m.strip().lower() in CANONICAL_ROLE_MODELS
            }
        )
        if len(persona_hits) == 1:
            return persona_hits[0]

    return None


def _parse_transcript_signals(transcript_path: Path) -> dict:
    user_inputs: list[str] = []
    initial_system_message: str | None = None
    seen_valid_record = False
    ultimate_make_skill_loaded = False
    had_prior_swarm_call = False
    um_window_open = False
    swarm_window_open = False
    swarm_called_in_window = False
    any_um_user_trigger = False
    any_swarm_slash_trigger = False
    saw_spec_lock = False

    try:
        with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
            for raw_line in f:
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    obj = json.loads(stripped)
                except (json.JSONDecodeError, TypeError, ValueError):
                    continue
                if not isinstance(obj, dict):
                    continue

                if not seen_valid_record:
                    seen_valid_record = True
                    if obj.get("type") == "SYSTEM_MESSAGE":
                        initial_system_message = str(obj.get("content", ""))

                if obj.get("type") == "USER_INPUT":
                    content = str(obj.get("content", ""))
                    user_inputs.append(content)
                    if ULTIMATE_MAKE_USER_PATTERN.search(content):
                        um_window_open = True
                        any_um_user_trigger = True
                    if SWARM_SLASH_PATTERN.search(content):
                        swarm_window_open = True
                        swarm_called_in_window = False
                        any_swarm_slash_trigger = True
                    elif swarm_window_open and not swarm_called_in_window:
                        swarm_window_open = False
                else:
                    norm_line = re.sub(r"[\\/]+", "/", stripped).lower()
                    if "ultimate-make/skill.md" in norm_line:
                        ultimate_make_skill_loaded = True
                    if _record_is_swarm_call(obj, stripped):
                        had_prior_swarm_call = True
                        if swarm_window_open:
                            swarm_called_in_window = True
                    if _record_executes_spec_lock(obj, norm_line):
                        um_window_open = False
                        saw_spec_lock = True
    except OSError:
        pass

    bootstrap_candidates: list[str] = []
    if initial_system_message is not None:
        bootstrap_candidates.append(initial_system_message)
    if user_inputs:
        bootstrap_candidates.append(user_inputs[0])
    active_role = _select_bootstrap_role(bootstrap_candidates)

    return {
        "user_inputs": user_inputs,
        "active_role": active_role,
        "ultimate_make_skill_loaded": ultimate_make_skill_loaded,
        "had_prior_swarm_call": had_prior_swarm_call,
        "um_window_open": um_window_open,
        "swarm_window_open": swarm_window_open,
        "swarm_called_in_window": swarm_called_in_window,
        "any_um_user_trigger": any_um_user_trigger,
        "any_swarm_slash_trigger": any_swarm_slash_trigger,
        "saw_spec_lock": saw_spec_lock,
    }


def _resolve_active_role(payload: dict) -> str | None:
    # Security Invariant: NEVER consult rootConversationId here — active_role must strictly bind to local conversationId.
    transcript_path = _resolve_transcript_path(payload)
    if transcript_path is None or not transcript_path.is_file():
        return None
    signals = _parse_transcript_signals(transcript_path)
    return signals.get("active_role")


def check_run_workflow_invocation(args: dict, payload: dict) -> tuple[str, str]:
    return (
        "deny",
        "Strictly Prohibited Tool: 'run_workflow' is permanently disabled and blocked by Terukirdo Protocol v6.0 safety policy.",
    )


def check_define_subagent_invocation(args: dict, payload: dict) -> tuple[str, str]:
    # Issue #1890 Post-Revert Shield (CLI v1.5.20): although the server-side 4.00x agentScript=true
    # surcharge was reverted on 2026-11-30, custom agents and define_subagent remain blocked (#1890)
    # to preserve 86.8% Turn-1 KV prefix cache sharing (6.4x lower uncached input tokens) and future anti-abuse immunity.
    return (
        "deny",
        "4x Custom-Agent Quota Tax Shield (#1890): Although the server-side 4.00x agentScript=true surcharge was reverted on 2026-11-30, 'define_subagent' remains prohibited under Terukirdo Protocol v6.0 to preserve 86.8% Turn-1 KV prefix cache sharing (6.4x lower uncached input tokens) and future anti-abuse immunity. Use invoke_subagent(TypeName='self', ...) with [TERUKIRDO_ROLE: <role>].",
    )


def check_swarm_invocation(args: dict, payload: dict) -> tuple[str, str]:
    raw_last_input = payload.get("lastUserInput")
    has_last_input = isinstance(raw_last_input, str) and bool(raw_last_input.strip())
    last_user_input = raw_last_input if has_last_input else ""

    transcript_path = _resolve_transcript_path(payload)
    if transcript_path is not None and transcript_path.is_file():
        signals = _parse_transcript_signals(transcript_path)
    else:
        signals = {
            "user_inputs": [],
            "active_role": None,
            "ultimate_make_skill_loaded": False,
            "had_prior_swarm_call": False,
            "um_window_open": False,
            "swarm_window_open": False,
            "swarm_called_in_window": False,
            "any_um_user_trigger": False,
            "any_swarm_slash_trigger": False,
            "saw_spec_lock": False,
        }

    user_inputs = signals["user_inputs"]
    ultimate_make_skill_loaded = signals["ultimate_make_skill_loaded"]
    had_prior_swarm_call = signals["had_prior_swarm_call"]
    um_window_open = signals["um_window_open"]
    swarm_window_open = signals["swarm_window_open"]
    swarm_called_in_window = signals["swarm_called_in_window"]
    any_um_user_trigger = signals["any_um_user_trigger"]
    any_swarm_slash_trigger = signals["any_swarm_slash_trigger"]
    effective_user_inputs = user_inputs

    if not has_last_input and not user_inputs:
        root_tx = _resolve_root_transcript_path(payload)
        if root_tx is not None:
            root_signals = _parse_transcript_signals(root_tx)
            effective_user_inputs = root_signals["user_inputs"]
            swarm_window_open = root_signals["swarm_window_open"]
            had_prior_swarm_call = had_prior_swarm_call or root_signals["had_prior_swarm_call"]
            um_window_open = root_signals["um_window_open"] and not signals.get("saw_spec_lock", False)
            ultimate_make_skill_loaded = (
                ultimate_make_skill_loaded or root_signals["ultimate_make_skill_loaded"]
            )
            any_swarm_slash_trigger = (
                any_swarm_slash_trigger or root_signals["any_swarm_slash_trigger"]
            )
            any_um_user_trigger = any_um_user_trigger or root_signals["any_um_user_trigger"]

    if has_last_input:
        if SWARM_SLASH_PATTERN.search(last_user_input):
            swarm_window_open = True
            any_swarm_slash_trigger = True
        elif (not user_inputs or last_user_input != user_inputs[-1]) and swarm_window_open and not swarm_called_in_window:
            swarm_window_open = False
        if ULTIMATE_MAKE_USER_PATTERN.search(last_user_input):
            any_um_user_trigger = True

    current_turn_is_swarm_slash = (
        bool(SWARM_SLASH_PATTERN.search(last_user_input))
        if has_last_input
        else (
            bool(effective_user_inputs)
            and bool(SWARM_SLASH_PATTERN.search(effective_user_inputs[-1]))
        )
    )
    if current_turn_is_swarm_slash:
        return "allow", ""

    active_multi_turn_swarm = swarm_window_open and had_prior_swarm_call
    if active_multi_turn_swarm:
        return "allow", ""

    has_um_user_trigger = (
        (has_last_input and bool(ULTIMATE_MAKE_USER_PATTERN.search(last_user_input)))
        or um_window_open
    )
    current_turn_is_um_slash = (
        bool(ULTIMATE_MAKE_SLASH_PATTERN.search(last_user_input))
        if has_last_input
        else (
            bool(effective_user_inputs)
            and bool(ULTIMATE_MAKE_SLASH_PATTERN.search(effective_user_inputs[-1]))
            and not signals.get("saw_spec_lock", False)
        )
    )
    has_um_skill_anchor = current_turn_is_um_slash or ultimate_make_skill_loaded

    if has_um_user_trigger and has_um_skill_anchor:
        return "allow", ""

    action = str(args.get("action", "")).strip().lower()
    if action in {"kill", "status"} and had_prior_swarm_call and (
        any_swarm_slash_trigger or any_um_user_trigger
    ):
        return "allow", ""

    return (
        "deny",
        "Swarm Policy Violation: 'swarm' is strictly restricted to explicit '/swarm' slash commands "
        "or active 'UltimateMake' sessions (with UltimateMake user trigger and ultimate-make/SKILL.md loaded).",
    )


def check_subagent_invocation(args: dict, payload: dict) -> tuple[str, str]:
    type_name = (args.get("TypeName") or "").strip().lower()
    prompt = args.get("Prompt") or ""
    role_tags = _extract_role_tags(prompt)
    distinct_role_tags = list(dict.fromkeys(role_tags))
    explicit_role_id = distinct_role_tags[0] if len(distinct_role_tags) == 1 else None
    implied_role = _infer_implied_role(args.get("Role"), prompt, explicit_role_id)

    is_legion_commander = (
        type_name == "legion-commander"
        or "legion-commander" in distinct_role_tags
        or implied_role == "legion-commander"
    )

    # Step A: Fail-Closed Slash-Command-Only Gate for Legion Commander (checked FIRST)
    if is_legion_commander:
        prompt_has_slash = bool(SLASH_TRIGGER_PATTERN.search(prompt))
        last_user_input = payload.get("lastUserInput")
        has_last_input = isinstance(last_user_input, str) and bool(last_user_input.strip())

        transcript_path = _resolve_transcript_path(payload)
        user_inputs: list[str] = []
        if transcript_path is not None and transcript_path.is_file():
            user_inputs = _parse_transcript_signals(transcript_path)["user_inputs"]
        has_tx_user_input = bool(user_inputs)

        has_verified_user_source = has_last_input or has_tx_user_input
        last_input_ok = (not has_last_input) or bool(SLASH_TRIGGER_PATTERN.search(last_user_input))
        tx_input_ok = (not has_tx_user_input) or bool(SLASH_TRIGGER_PATTERN.search(user_inputs[-1]))

        if not has_last_input and not has_tx_user_input:
            root_tx = _resolve_root_transcript_path(payload)
            if root_tx is not None:
                root_user_inputs = _parse_transcript_signals(root_tx)["user_inputs"]
                if root_user_inputs:
                    has_verified_user_source = True
                    tx_input_ok = bool(SLASH_TRIGGER_PATTERN.search(root_user_inputs[-1]))

        slash_ok = prompt_has_slash and has_verified_user_source and last_input_ok and tx_input_ok

        if not slash_ok:
            if type_name not in BUILTIN_SUBAGENT_TYPES:
                return (
                    "deny",
                    "Slash-Command-Only Policy Violation [4x Custom-Agent Quota Tax Shield (#1890)]: "
                    "'legion-commander' CANNOT be triggered via natural language conversation or without verified user slash input. "
                    "It may ONLY be invoked when the user explicitly enters the '/agent-legion' or '/legion' slash command "
                    "using built-in TypeName='self' with [TERUKIRDO_ROLE: legion-commander].",
                )
            if prompt_has_slash and not has_verified_user_source:
                return (
                    "deny",
                    "Slash-Command-Only Policy Violation: Missing verified user input (/agent-legion or /legion); "
                    "prompt-only self-authorization is blocked.",
                )
            return (
                "deny",
                "Slash-Command-Only Policy Violation: 'legion-commander' CANNOT be triggered via natural language conversation. "
                "It may ONLY be invoked when the user explicitly enters the '/agent-legion' or '/legion' slash command.",
            )

    # Step B: Post-Revert Custom-Agent Shield (#1890) — Built-in TypeName Allowlist
    # Although the server-side 4.00x agentScript=true surcharge was reverted on 2026-11-30,
    # non-built-in TypeNames remain blocked (#1890) to preserve 86.8% Turn-1 KV prefix cache sharing
    # (6.4x lower uncached input tokens) and future anti-abuse immunity.
    if type_name not in BUILTIN_SUBAGENT_TYPES:
        return (
            "deny",
            f"4x Custom-Agent Quota Tax Shield (#1890): Although the server-side 4.00x agentScript=true surcharge was reverted on 2026-11-30, non-built-in subagent TypeName '{args.get('TypeName')}' "
            "remains prohibited under Terukirdo Protocol v6.0 to preserve 86.8% Turn-1 KV prefix cache sharing (6.4x lower uncached input tokens) and future anti-abuse immunity. "
            "Use built-in TypeName='self' with [TERUKIRDO_ROLE: <role>] instead.",
        )

    # Step C: Multi-Tag Rejection, Role Header Enforcement & Cross-Model Tier Enforcement
    if len(distinct_role_tags) > 1:
        return (
            "deny",
            f"Conflicting multiple [TERUKIRDO_ROLE: ...] headers in Prompt: {role_tags}",
        )

    if implied_role is not None and explicit_role_id != implied_role:
        return (
            "deny",
            f"Role Header Enforcement: Dispatching canonical role '{implied_role}' requires explicit "
            f"'[TERUKIRDO_ROLE: {implied_role}]' header in Prompt so runtime transcript locks and Cross-Model tier checks engage.",
        )

    if explicit_role_id is not None:
        if explicit_role_id not in CANONICAL_ROLE_MODELS:
            return (
                "deny",
                f"Invalid Terukirdo Role: '[TERUKIRDO_ROLE: {explicit_role_id}]' is not one of the 9 canonical roles {sorted(CANONICAL_ROLE_MODELS)}.",
            )
        if type_name != "self":
            return (
                "deny",
                f"Role Carrier Violation: Role '{explicit_role_id}' requires built-in TypeName='self', but got TypeName='{type_name}'.",
            )
        raw_model = args.get("Model")
        effective_model = raw_model.strip().lower() if isinstance(raw_model, str) and raw_model.strip() else "inherit"
        expected_tier = CANONICAL_ROLE_MODELS[explicit_role_id]
        if effective_model != expected_tier:
            return (
                "deny",
                f"Cross-Model Separation Violation: Role '{explicit_role_id}' requires Model='{expected_tier}', but got Model='{effective_model}'.",
            )

    return "allow", ""


def _mask_quoted_and_split_segments(cmd: str, posix_quotes: bool = True) -> tuple[str, list[str]]:
    masked_chars: list[str] = []
    segments: list[str] = []
    cur_seg: list[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(cmd)

    while i < n:
        ch = cmd[i]
        if in_single:
            if ch == "'":
                if i + 1 < n and cmd[i + 1] == "'":
                    masked_chars.append("__")
                    cur_seg.append("''")
                    i += 2
                    continue
                in_single = False
                masked_chars.append("'")
                cur_seg.append("'")
            else:
                masked_chars.append("_")
                cur_seg.append(ch)
            i += 1
            continue

        if in_double:
            if posix_quotes:
                if ch == "\\" and i + 1 < n and cmd[i + 1] == "\\":
                    masked_chars.append("__")
                    cur_seg.append("\\\\")
                    i += 2
                    continue
                if ch == "`" and i + 1 < n and cmd[i + 1] == "`":
                    masked_chars.append("__")
                    cur_seg.append("``")
                    i += 2
                    continue
                if ch == "`" and i + 1 < n:
                    masked_chars.append("__")
                    cur_seg.append(cmd[i : i + 2])
                    i += 2
                    continue
                if ch == "\\" and i + 1 < n and cmd[i + 1] == '"' and '"' in cmd[i + 2 :]:
                    masked_chars.append("__")
                    cur_seg.append('\\"')
                    i += 2
                    continue
            else:
                if ch == "`" and i + 1 < n and cmd[i + 1] == "`":
                    masked_chars.append("__")
                    cur_seg.append("``")
                    i += 2
                    continue
                if ch == "`" and i + 1 < n and cmd[i + 1] == '"' and '"' in cmd[i + 2 :]:
                    masked_chars.append("__")
                    cur_seg.append('`"')
                    i += 2
                    continue
                if ch == "`" and i + 1 < n and cmd[i + 1] != '"':
                    masked_chars.append("__")
                    cur_seg.append(cmd[i : i + 2])
                    i += 2
                    continue
                if ch == '"' and i + 1 < n and cmd[i + 1] == '"' and '"' in cmd[i + 2 :]:
                    masked_chars.append("__")
                    cur_seg.append('""')
                    i += 2
                    continue
            if ch == '"':
                in_double = False
                masked_chars.append('"')
                cur_seg.append('"')
            else:
                masked_chars.append("_")
                cur_seg.append(ch)
            i += 1
            continue

        if ch == "'":
            in_single = True
            masked_chars.append("'")
            cur_seg.append("'")
            i += 1
            continue
        if ch == '"':
            in_double = True
            masked_chars.append('"')
            cur_seg.append('"')
            i += 1
            continue

        if ch in (";", "\n"):
            seg_str = "".join(cur_seg).strip()
            if seg_str:
                segments.append(seg_str)
            cur_seg = []
            masked_chars.append(ch)
            i += 1
            continue
        if ch == "&" and i + 1 < n and cmd[i + 1] == "&":
            seg_str = "".join(cur_seg).strip()
            if seg_str:
                segments.append(seg_str)
            cur_seg = []
            masked_chars.append("&&")
            i += 2
            continue
        if ch == "&":
            prev_is_redir = i > 0 and cmd[i - 1] in (">", "<")
            next_is_redir = i + 1 < n and cmd[i + 1] == ">"
            seg_str = "".join(cur_seg).strip()
            if not prev_is_redir and not next_is_redir and seg_str:
                segments.append(seg_str)
                cur_seg = []
                masked_chars.append("&")
                i += 1
                continue
        if ch == "|":
            if i + 1 < n and cmd[i + 1] == "|":
                seg_str = "".join(cur_seg).strip()
                if seg_str:
                    segments.append(seg_str)
                cur_seg = []
                masked_chars.append("||")
                i += 2
                continue
            seg_str = "".join(cur_seg).strip()
            if seg_str:
                segments.append(seg_str)
            cur_seg = []
            masked_chars.append("|")
            i += 1
            continue

        masked_chars.append(ch)
        cur_seg.append(ch)
        i += 1

    tail = "".join(cur_seg).strip()
    if tail:
        segments.append(tail)

    return "".join(masked_chars), segments


def _strip_unquoted_safe_redirects(seg: str, posix_quotes: bool = True) -> str:
    seg_masked, _ = _mask_quoted_and_split_segments(seg, posix_quotes=posix_quotes)
    chars = list(seg)
    for match in SAFE_NULL_OR_FD_REDIRECT_STRIP_RE.finditer(seg_masked):
        for idx in range(match.start(), match.end()):
            chars[idx] = " "
    return "".join(chars).strip()


def _tokenize_segment(seg: str) -> list[str]:
    try:
        raw_tokens = shlex.split(seg, posix=False)
    except Exception:
        raw_tokens = seg.split()
    cleaned: list[str] = []
    for tok in raw_tokens:
        t = tok.strip()
        if len(t) >= 2 and ((t[0] == '"' and t[-1] == '"') or (t[0] == "'" and t[-1] == "'")):
            t = t[1:-1]
        if t:
            cleaned.append(t)
    return cleaned


def _normalize_cmd_verb(token: str) -> str:
    stripped = token.lstrip("$(").rstrip(")").replace("`", "")
    base = os.path.basename(stripped.replace("\\", "/")).lower()
    for ext in (".exe", ".cmd", ".bat", ".ps1"):
        if base.endswith(ext) and len(base) > len(ext):
            base = base[: -len(ext)]
            break
    return base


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


def _extract_git_subcommand(rest: list[str]) -> str | None:
    idx = 0
    while idx < len(rest):
        tok = rest[idx]
        if tok == "--":
            return rest[idx + 1].lower() if idx + 1 < len(rest) else None
        if tok in {
            "-C",
            "-c",
            "--git-dir",
            "--work-tree",
            "--namespace",
            "--super-prefix",
            "--config-env",
            "--exec-path",
        }:
            idx += 2
            continue
        if (tok.startswith("-C") or tok.startswith("-c")) and not tok.startswith("--") and len(tok) > 2:
            idx += 1
            continue
        if tok.startswith(("--git-dir=", "--work-tree=", "--namespace=", "--config-env=", "--exec-path=")):
            idx += 1
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        return tok.lower()
    return None


def _is_exempt_search_or_echo_or_radio_segment(verb: str, rest: list[str]) -> bool:
    if verb in {"echo", "write-output", "write-host", "printf"}:
        return True
    if verb in {"rg", "grep", "egrep", "fgrep", "findstr", "select-string", "sls"}:
        if any(a.lower() == "--pre" or a.lower().startswith("--pre=") for a in rest):
            return False
        return True
    if verb == "git":
        sub = _extract_git_subcommand(rest)
        return sub in {"grep", "log", "diff", "show", "status"}
    if PYTHON_EXEC_RE.match(verb):
        idx = 0
        while idx < len(rest):
            tok = rest[idx]
            if tok == "-" or tok in {"-c", "-m"} or tok.startswith(("-c", "-m")):
                return False
            if tok in {"-X", "-W"}:
                idx += 2
                continue
            if tok.startswith("-"):
                idx += 1
                continue
            return os.path.basename(tok.replace("\\", "/")).lower() == "legion_radio.py"
        return False
    return False


def _extract_xargs_command(rest: list[str]) -> list[str]:
    idx = 0
    two_arg_opts = {
        "-a",
        "--arg-file",
        "-d",
        "--delimiter",
        "-E",
        "--eof",
        "-I",
        "--replace",
        "-L",
        "--max-lines",
        "-n",
        "--max-args",
        "-P",
        "--max-procs",
        "-s",
        "--max-chars",
        "-J",
        "-R",
        "-S",
    }
    while idx < len(rest):
        tok = rest[idx]
        if tok == "--":
            return rest[idx + 1 :]
        if tok in two_arg_opts:
            idx += 2
            continue
        if tok.startswith("--"):
            idx += 1
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        return rest[idx:]
    return []


def _check_readonly_tool_or_formatter(
    tool_verb: str, tool_args: list[str], active_role: str
) -> tuple[str, str]:
    low_args = [a.lower() for a in tool_args]

    for la in low_args:
        if (
            la in {"--snapshot-update", "--update-goldens", "--updatesnapshot"}
            or la.startswith(("--snapshot-update=", "--update-goldens=", "--updatesnapshot="))
        ):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot update test snapshots or golden baselines.",
            )

    if tool_verb in {"node", "nodejs"}:
        if not tool_args:
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch interactive '{tool_verb}' REPL.",
            )
        saw_target = False
        i_n = 0
        while i_n < len(tool_args):
            ntok = tool_args[i_n]
            nlow = ntok.lower()
            if ntok == "--":
                if i_n + 1 < len(tool_args):
                    saw_target = True
                break
            if ntok == "-":
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute '{tool_verb} -' from stdin.",
                )
            if (
                nlow in {"-e", "--eval", "-p", "--print", "--input-type", "-i", "--interactive"}
                or nlow.startswith(("--eval=", "--print=", "--input-type="))
                or (
                    ntok.startswith("-")
                    and not ntok.startswith("--")
                    and any(ch in ntok[1:] for ch in ("e", "p", "i"))
                )
            ):
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute inline or interactive JavaScript via '{tool_verb} {ntok}'.",
                )
            if nlow == "--import" or nlow.startswith("--import="):
                imp_val = (
                    ntok.split("=", 1)[1]
                    if "=" in ntok
                    else (tool_args[i_n + 1] if i_n + 1 < len(tool_args) else "")
                )
                if imp_val.strip().lower().startswith(("data:", "http:", "https:")):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot load inline/remote module '{imp_val}' via '{tool_verb} --import'.",
                    )
                if "=" not in ntok:
                    i_n += 2
                    continue
            if nlow in {"--test", "--check", "-c", "-v", "--version", "-h", "--help"} or nlow.startswith("--test="):
                saw_target = True
                i_n += 1
                continue
            if nlow in {"-r", "--require", "--loader", "--experimental-loader"} or ntok == "-C" or nlow == "--conditions":
                i_n += 2
                continue
            if ntok.startswith("-"):
                i_n += 1
                continue
            saw_target = True
            break
        if not saw_target:
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch '{tool_verb}' REPL without a script or '--test'.",
            )
        return "allow", ""

    if tool_verb in {"jest", "vitest"}:
        if any(a == "-u" or (a.startswith("-") and not a.startswith("--") and "u" in a[1:]) for a in tool_args):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot update snapshots via '{tool_verb} -u'.",
            )
        if tool_verb == "vitest" and any(la == "--update" or la.startswith("--update=") for la in low_args):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot update snapshots via 'vitest --update'.",
            )
        return "allow", ""

    if tool_verb == "ruff":
        non_flag = [la for la in low_args if not la.startswith("-")]
        sub = non_flag[0] if non_flag else ""
        if sub == "format" and not any(la in {"--check", "--diff", "-h", "--help", "--version"} for la in low_args):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run in-place 'ruff format'.",
            )
        if any(
            la in {"--fix", "--fix-only", "--unsafe-fixes"} or la.startswith(("--fix=", "--fix-only="))
            for la in low_args
        ):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run 'ruff' with '--fix'.",
            )
        return "allow", ""

    if tool_verb == "prettier":
        if any(
            la == "--write"
            or la.startswith("--write=")
            or (a.startswith("-") and not a.startswith("--") and "w" in a[1:])
            for a, la in zip(tool_args, low_args)
        ):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run in-place 'prettier --write'.",
            )
        return "allow", ""

    if tool_verb == "eslint":
        if any(la == "--fix" or la.startswith("--fix=") for la in low_args):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run in-place 'eslint --fix'.",
            )
        return "allow", ""

    if tool_verb == "black":
        if not any(la in {"--check", "--diff", "--version", "-h", "--help"} for la in low_args):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run in-place 'black' without '--check' or '--diff'.",
            )
        return "allow", ""

    if tool_verb in {"dart", "flutter"}:
        sub_idx = -1
        sub = ""
        for idx_a, la in enumerate(low_args):
            if not la.startswith("-"):
                sub_idx = idx_a
                sub = la
                break
        if sub == "pub":
            pub_rest = [la for la in low_args[sub_idx + 1 :] if not la.startswith("-")]
            if not pub_rest or pub_rest[0] in {
                "get",
                "add",
                "upgrade",
                "remove",
                "downgrade",
                "global",
                "publish",
                "cache",
                "unpack",
            }:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot mutate packages via '{tool_verb} pub'.",
                )
        elif sub == "fix":
            if "--apply" in low_args:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run '{tool_verb} fix --apply'.",
                )
        elif sub == "format":
            has_write_out = False
            has_none_out = False
            has_exit_if_changed = "--set-exit-if-changed" in low_args
            for rel_i, la in enumerate(low_args[sub_idx + 1 :]):
                abs_i = sub_idx + 1 + rel_i
                if la in {"-o", "--output"}:
                    nxt = low_args[abs_i + 1] if abs_i + 1 < len(low_args) else ""
                    if nxt == "none":
                        has_none_out = True
                    elif nxt == "write":
                        has_write_out = True
                elif la == "--output=none":
                    has_none_out = True
                elif la == "--output=write":
                    has_write_out = True
            if has_write_out or not (
                has_none_out or has_exit_if_changed or "-h" in low_args or "--help" in low_args
            ):
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run in-place '{tool_verb} format'.",
                )
        return "allow", ""

    if tool_verb == "dotnet":
        non_flag = [la for la in low_args if not la.startswith("-")]
        sub = non_flag[0] if non_flag else ""
        if sub == "format" and not any(
            la in {"--verify-no-changes", "-h", "--help", "-?", "--version"} for la in low_args
        ):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run in-place 'dotnet format' without '--verify-no-changes'.",
            )
        return "allow", ""

    return "allow", ""


def _check_readonly_role_command_mode(
    cmd: str, active_role: str, _depth: int, posix_quotes: bool
) -> tuple[str, str]:
    masked_cmd, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_quotes)

    if re.search(r"`[A-Za-z]", masked_cmd):
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute backtick-obfuscated commands.",
        )

    if DOTNET_STATIC_CALL_RE.search(masked_cmd):
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke .NET static type methods.",
        )

    if PS_SCRIPTBLOCK_RE.search(masked_cmd) or PS_EVAL_OR_SPAWN_RE.search(masked_cmd):
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute PowerShell script blocks, eval, or process spawn cmdlets.",
        )

    if "<>" in masked_cmd or UNQUOTED_FILE_REDIRECT_RE.search(masked_cmd):
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot redirect command output to files.",
        )

    for seg_idx, seg in enumerate(segments):
        clean_seg = _strip_unquoted_safe_redirects(seg, posix_quotes=posix_quotes)
        if not clean_seg:
            continue

        inherited_mode = "posix" if posix_quotes else "windows"
        unwrapped = _unwrap_grouping_segment(clean_seg, posix_quotes=posix_quotes)
        if unwrapped is not None:
            if unwrapped:
                uw_dec, uw_rsn = check_readonly_role_command(
                    unwrapped, active_role, _depth + 1, shell_mode=inherited_mode
                )
                if uw_dec != "allow":
                    return uw_dec, uw_rsn
            continue

        for sub_expr in _extract_command_substitutions(clean_seg, posix_quotes=posix_quotes):
            sub_dec, sub_rsn = check_readonly_role_command(
                sub_expr, active_role, _depth + 1, shell_mode=inherited_mode
            )
            if sub_dec != "allow":
                return sub_dec, sub_rsn

        tokens = _tokenize_command_segment(clean_seg, posix_quotes=posix_quotes)
        if not tokens:
            continue

        verb_idx = 0
        while verb_idx < len(tokens):
            lead = tokens[verb_idx]
            if lead == "&":
                verb_idx += 1
                continue
            if "=" in lead and not lead.startswith("-") and not ("/" in lead or "\\" in lead):
                verb_idx += 1
                continue
            if _normalize_cmd_verb(lead) == "env":
                verb_idx += 1
                while verb_idx < len(tokens):
                    etok = tokens[verb_idx]
                    if etok == "--":
                        verb_idx += 1
                        break
                    if etok in {"-u", "--unset", "-C", "--chdir", "-P", "--default-signal", "--ignore-signal", "--block-signal"}:
                        verb_idx += 2
                        continue
                    if etok in {"-S", "--split-string"}:
                        if verb_idx + 1 < len(tokens):
                            ro_dec, ro_rsn = check_readonly_role_command(tokens[verb_idx + 1], active_role, _depth + 1)
                            if ro_dec != "allow":
                                return ro_dec, ro_rsn
                        verb_idx += 2
                        continue
                    if etok.startswith("-S") and len(etok) > 2:
                        ro_dec, ro_rsn = check_readonly_role_command(etok[2:], active_role, _depth + 1)
                        if ro_dec != "allow":
                            return ro_dec, ro_rsn
                        verb_idx += 1
                        continue
                    if etok.startswith("--split-string="):
                        ro_dec, ro_rsn = check_readonly_role_command(etok.split("=", 1)[1], active_role, _depth + 1)
                        if ro_dec != "allow":
                            return ro_dec, ro_rsn
                        verb_idx += 1
                        continue
                    if etok.startswith("-"):
                        verb_idx += 1
                        continue
                    if "=" in etok and not ("/" in etok or "\\" in etok):
                        verb_idx += 1
                        continue
                    break
                continue
            break

        if verb_idx >= len(tokens):
            continue

        raw_verb_tok = tokens[verb_idx]
        if re.search(r"`[A-Za-z]", raw_verb_tok):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute backtick-obfuscated command '{raw_verb_tok}'.",
            )

        verb = _normalize_cmd_verb(raw_verb_tok)
        rest = tokens[verb_idx + 1 :]

        if (
            not verb
            or "$(" in raw_verb_tok
            or raw_verb_tok.lstrip("$@&.").startswith(("(", "{", ")", "}"))
        ):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute unparsed subshell or dynamic command token '{raw_verb_tok}'.",
            )

        if verb in MUTATING_SHELL_VERBS:
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' is strictly read-only and cannot run '{raw_verb_tok}'.",
            )

        if verb == "git":
            for t in rest:
                low_t = t.lower()
                if t == "-o" or low_t == "--output" or low_t.startswith("--output=") or low_t == "--ext-diff":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{t}' to git.",
                    )

            idx = 0
            git_subcmd = None
            sub_args: list[str] = []
            saw_help_or_version = False
            while idx < len(rest):
                tok = rest[idx]
                if git_subcmd is None:
                    if tok == "-C":
                        idx += 2
                        continue
                    if tok.startswith("-C") and len(tok) > 2:
                        idx += 1
                        continue
                    if tok in {"--git-dir", "--work-tree", "--namespace"}:
                        idx += 2
                        continue
                    if tok.startswith(("--git-dir=", "--work-tree=", "--namespace=")):
                        idx += 1
                        continue
                    if (
                        tok == "-c"
                        or (tok.startswith("-c") and not tok.startswith("--"))
                        or tok.lower().startswith(("--config-env", "--exec-path"))
                    ):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot override git execution config via '{tok}'.",
                        )
                    if tok in {"--no-pager", "-p", "--paginate", "--bare", "--no-replace-objects", "--literal-pathspecs", "-P"}:
                        idx += 1
                        continue
                    if tok in {"--version", "--help", "-h"}:
                        saw_help_or_version = True
                        idx += 1
                        continue
                    if tok.startswith("-"):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass unsupported global git flag '{tok}'.",
                        )
                    git_subcmd = tok.lower()
                else:
                    sub_args.append(tok)
                idx += 1

            if git_subcmd is None:
                if saw_help_or_version:
                    continue
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires an allowlisted read-only git subcommand.",
                )

            if git_subcmd not in READONLY_GIT_SUBCOMMANDS:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute git subcommand 'git {git_subcmd}'.",
                )

            if git_subcmd == "clean":
                flag_sub = sub_args[: sub_args.index("--")] if "--" in sub_args else sub_args
                lower_sub = [a.lower() for a in flag_sub]
                has_dry_run = any(
                    a == "--dry-run" or (a.startswith("-") and not a.startswith("--") and "n" in a[1:])
                    for a in lower_sub
                )
                has_force = any(
                    a == "--force" or (a.startswith("-") and not a.startswith("--") and "f" in a[1:])
                    for a in lower_sub
                )
                has_no_dry_run = "--no-dry-run" in lower_sub
                if not has_dry_run or has_force or has_no_dry_run:
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute mutating 'git clean' without dry-run.",
                    )

            if git_subcmd == "branch":
                if not all(a in SAFE_GIT_BRANCH_ARGS for a in sub_args):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot mutate git branches ('git branch {' '.join(sub_args)}').",
                    )

        elif verb in {"sed", "perl"}:
            if any(a == "-i" or a.startswith("-i") or a.startswith("--in-place") for a in rest):
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run in-place file edits via '{verb} -i'.",
                )

        elif PYTHON_EXEC_RE.match(verb):
            idx = 0
            ran_explicit_target = False
            saw_info_flag = False
            while idx < len(rest):
                tok = rest[idx]
                if tok == "-":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute Python code from stdin ('-').",
                    )
                if tok == "-c" or (tok.startswith("-c") and len(tok) > 2):
                    if tok == "-c":
                        if idx + 1 >= len(rest):
                            return (
                                "deny",
                                f"Read-Only Role Shell Mutation Violation: Missing code argument after '{verb} -c'.",
                            )
                        inline_code = rest[idx + 1]
                    else:
                        inline_code = tok[2:].strip().strip('"').strip("'")
                    if PYTHON_INLINE_WRITE_RE.search(inline_code):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute file-mutating inline Python code.",
                        )
                    ran_explicit_target = True
                    break
                if tok == "-m" or (tok.startswith("-m") and len(tok) > 2):
                    if tok == "-m":
                        mod_name = rest[idx + 1].strip().lower() if idx + 1 < len(rest) else ""
                        mod_args = rest[idx + 2 :] if idx + 1 < len(rest) else []
                    else:
                        mod_name = tok[2:].strip().strip('"').strip("'").lower()
                        mod_args = rest[idx + 1 :]
                    if mod_name not in READONLY_PYTHON_MODULES:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute non-allowlisted Python module '-m {mod_name}'.",
                        )
                    mod_dec, mod_rsn = _check_readonly_tool_or_formatter(mod_name, mod_args, active_role)
                    if mod_dec != "allow":
                        return mod_dec, mod_rsn
                    ran_explicit_target = True
                    break
                if tok in {"-V", "--version", "-h", "--help"}:
                    saw_info_flag = True
                    idx += 1
                    continue
                if tok in {"-X", "-W"}:
                    idx += 2
                    continue
                if tok.startswith("-"):
                    idx += 1
                    continue
                ran_explicit_target = True
                break

            if not ran_explicit_target and (seg_idx > 0 or not saw_info_flag):
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke interactive or piped stdin Python without an explicit script or allowlisted module.",
                )

        elif verb in {"powershell", "pwsh"}:
            idx = 0
            validated_inner = False
            while idx < len(rest):
                tok = rest[idx]
                low_tok = tok.lower()
                if tok == "-" or low_tok.startswith(("-e", "/e", "-f", "/f")):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{tok}' to {verb}.",
                    )
                if low_tok in {"-noprofile", "-nop", "-noninteractive", "-noni", "-nologo", "-nol", "-sta", "-mta", "-login", "-l"}:
                    idx += 1
                    continue
                if low_tok in {"-outputformat", "-of", "-inputformat", "-if", "-windowstyle", "-w", "-configurationname", "-config", "-version", "-v"}:
                    idx += 2
                    continue
                if low_tok == "/c" or (low_tok.startswith("-") and len(low_tok) >= 2 and "-command".startswith(low_tok)):
                    if idx + 1 >= len(rest):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Missing command string after '{verb} {tok}'.",
                        )
                    inner_cmd = " ".join(rest[idx + 1 :])
                    nested_dec, nested_reason = check_readonly_role_command(
                        inner_cmd, active_role, _depth + 1, shell_mode="windows"
                    )
                    if nested_dec != "allow":
                        return nested_dec, nested_reason
                    validated_inner = True
                    break
                if low_tok.startswith("-"):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass unsupported flag '{tok}' to {verb}.",
                    )
                inner_cmd = " ".join(rest[idx:])
                nested_dec, nested_reason = check_readonly_role_command(
                    inner_cmd, active_role, _depth + 1, shell_mode="windows"
                )
                if nested_dec != "allow":
                    return nested_dec, nested_reason
                validated_inner = True
                break

            if not validated_inner:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch bare/stdin '{verb}'.",
                )

        elif verb == "cmd":
            idx = 0
            validated_inner = False
            while idx < len(rest):
                tok = rest[idx]
                low_tok = tok.lower()
                if low_tok.startswith("/k"):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run 'cmd /k'.",
                    )
                if low_tok in {"/d", "/s", "/q", "/a", "/u"} or low_tok.startswith(("/e:", "/v:", "/f:")):
                    idx += 1
                    continue
                if low_tok == "/c" or (low_tok.startswith("/c") and len(tok) > 2):
                    if low_tok == "/c":
                        inner_parts = rest[idx + 1 :]
                    else:
                        inner_parts = [tok[2:]] + rest[idx + 1 :]
                    inner_cmd = " ".join(inner_parts).strip()
                    if not inner_cmd:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Missing command string after 'cmd /c'.",
                        )
                    nested_dec, nested_reason = check_readonly_role_command(
                        inner_cmd, active_role, _depth + 1, shell_mode="windows"
                    )
                    if nested_dec != "allow":
                        return nested_dec, nested_reason
                    validated_inner = True
                    break
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{tok}' to cmd.",
                )

            if not validated_inner:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch interactive 'cmd'.",
                )

        elif verb in {"bash", "sh", "zsh"}:
            idx = 0
            validated_inner = False
            while idx < len(rest):
                tok = rest[idx]
                if tok == "-":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute '{verb} -' from stdin.",
                    )
                if re.match(r"^-[A-Za-z]*c$", tok):
                    if idx + 1 >= len(rest):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Missing command string after '{verb} {tok}'.",
                        )
                    nested_dec, nested_reason = check_readonly_role_command(
                        rest[idx + 1], active_role, _depth + 1, shell_mode="posix"
                    )
                    if nested_dec != "allow":
                        return nested_dec, nested_reason
                    validated_inner = True
                    break
                m_attached = re.match(r"^-[A-Za-z]*c(.+)$", tok)
                if m_attached:
                    inner_cmd = m_attached.group(1).strip().strip('"').strip("'")
                    nested_dec, nested_reason = check_readonly_role_command(
                        inner_cmd, active_role, _depth + 1, shell_mode="posix"
                    )
                    if nested_dec != "allow":
                        return nested_dec, nested_reason
                    validated_inner = True
                    break
                if tok in {"-o", "+o", "-O", "+O"}:
                    idx += 2
                    continue
                if re.match(r"^-[lixeuf]+$", tok):
                    idx += 1
                    continue
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute script or flag '{tok}' via {verb}.",
                )

            if not validated_inner:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch interactive/stdin '{verb}'.",
                )

        elif verb == "wsl":
            idx = 0
            validated_inner = False
            while idx < len(rest):
                tok = rest[idx]
                if tok in {"-d", "--distribution", "-u", "--user", "--cd"}:
                    idx += 2
                    continue
                if tok in {"-e", "--exec", "--"}:
                    inner_cmd = " ".join(rest[idx + 1 :]).strip()
                    if not inner_cmd:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Missing command after 'wsl {tok}'.",
                        )
                    nested_dec, nested_reason = check_readonly_role_command(
                        inner_cmd, active_role, _depth + 1, shell_mode="posix"
                    )
                    if nested_dec != "allow":
                        return nested_dec, nested_reason
                    validated_inner = True
                    break
                if tok.startswith("-"):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{tok}' to wsl.",
                    )
                inner_cmd = " ".join(rest[idx:]).strip()
                nested_dec, nested_reason = check_readonly_role_command(
                    inner_cmd, active_role, _depth + 1, shell_mode="posix"
                )
                if nested_dec != "allow":
                    return nested_dec, nested_reason
                validated_inner = True
                break

            if not validated_inner:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch interactive 'wsl'.",
                )

        elif verb == "npx":
            if not rest:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke bare 'npx'.",
                )
            sub_idx = 0
            while sub_idx < len(rest):
                ntok = rest[sub_idx]
                nlow = ntok.lower()
                if (
                    nlow in {"-y", "--yes", "-p", "--package", "-c", "--call"}
                    or nlow.startswith(("--yes=", "--package=", "--call="))
                    or (ntok.startswith("-") and not ntok.startswith("--") and any(ch in ntok[1:] for ch in ("y", "p", "c")))
                ):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{ntok}' to npx.",
                    )
                if ntok.startswith("-"):
                    sub_idx += 1
                    continue
                break
            if sub_idx >= len(rest):
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke 'npx' without an explicit local tool.",
                )
            npx_tool = _normalize_cmd_verb(rest[sub_idx])
            npx_args = rest[sub_idx + 1 :]
            for tail_tok in npx_args:
                tlow = tail_tok.lower()
                if tlow in {"-y", "--yes", "--package", "-c", "--call"} or tlow.startswith(("--yes=", "--package=", "--call=")):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{tail_tok}' to npx.",
                    )
            sub_dec, sub_rsn = _check_readonly_tool_or_formatter(npx_tool, npx_args, active_role)
            if sub_dec != "allow":
                return sub_dec, sub_rsn

        elif verb in {"npm", "pnpm", "yarn"}:
            low_rest = [a.lower() for a in rest]
            sub_idx = 0
            saw_info = False
            while sub_idx < len(rest):
                tok = rest[sub_idx]
                low_t = tok.lower()
                if low_t in {"-v", "--version", "-h", "--help"}:
                    saw_info = True
                    sub_idx += 1
                    continue
                if low_t in {"--prefix", "-c", "--dir", "--cwd", "--workspace", "-w", "--loglevel"} and tok != "-c":
                    sub_idx += 2
                    continue
                if tok in {"-C", "-w"}:
                    sub_idx += 2
                    continue
                if tok.startswith("-"):
                    sub_idx += 1
                    continue
                break
            if sub_idx < len(rest):
                npm_sub = rest[sub_idx].lower()
                npm_tail = rest[sub_idx + 1 :]
                low_tail = [a.lower() for a in npm_tail]
                if npm_sub in NPM_MUTATING_SUBCOMMANDS:
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run mutating '{verb} {npm_sub}'.",
                    )
                if npm_sub == "audit" and "fix" in low_tail:
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run '{verb} audit fix'.",
                    )
                if npm_sub == "cache" and any(x in low_tail for x in ("clean", "clear", "add", "rm", "delete")):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot mutate package cache via '{verb} cache'.",
                    )
                if npm_sub == "config" and any(x in low_tail for x in ("set", "delete", "edit", "fix")):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot mutate config via '{verb} config'.",
                    )
                if "--" in npm_tail:
                    forwarded = [a.lower() for a in npm_tail[npm_tail.index("--") + 1 :]]
                    if any(
                        fa in {"-u", "--update", "--updatesnapshot", "--snapshot-update", "--update-goldens", "-w", "--write", "--fix"}
                        for fa in forwarded
                    ):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot forward mutating/snapshot flags via '{verb}'.",
                        )
            elif not saw_info and verb == "yarn":
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run bare 'yarn' install.",
                )
            t_dec, t_rsn = _check_readonly_tool_or_formatter(verb, rest, active_role)
            if t_dec != "allow":
                return t_dec, t_rsn

        elif verb == "curl":
            idx_c = 0
            while idx_c < len(rest):
                ctok = rest[idx_c]
                clow = ctok.lower()
                if ctok == "--":
                    break
                if ctok.startswith("-") and not ctok.startswith("--") and len(ctok) > 1:
                    if clow.startswith("-outf") or clow == "-of" or clow.startswith("-of:"):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot write files via 'curl {ctok}'.",
                        )
                    if clow in {"-method", "-m"} and idx_c + 1 < len(rest) and rest[idx_c + 1].upper() in {"POST", "PUT", "PATCH", "DELETE"}:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot send mutating HTTP method via 'curl'.",
                        )
                    if clow.startswith("-method:") and clow.split(":", 1)[1].upper() in {"POST", "PUT", "PATCH", "DELETE"}:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot send mutating HTTP method via 'curl'.",
                        )
                    bundle = ctok[1:]
                    if any(ch in bundle for ch in ("o", "O", "J", "D", "c", "T", "K", "d", "F")):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass output/upload/data flag '{ctok}' to curl.",
                        )
                    if ctok == "-X" or bundle.startswith("X"):
                        method_val = bundle[1:] if len(bundle) > 1 else (rest[idx_c + 1] if idx_c + 1 < len(rest) else "")
                        if method_val.strip().upper() in {"POST", "PUT", "PATCH", "DELETE"}:
                            return (
                                "deny",
                                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute 'curl -X {method_val}'.",
                            )
                elif ctok.startswith("--"):
                    if clow.startswith(
                        (
                            "--output",
                            "--remote-name",
                            "--remote-header-name",
                            "--create-dirs",
                            "--dump-header",
                            "--cookie-jar",
                            "--trace",
                            "--upload-file",
                            "--config",
                            "--data",
                            "--form",
                            "--json",
                        )
                    ):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{ctok}' to curl.",
                        )
                    if clow == "--request" or clow.startswith("--request="):
                        m_val = ctok.split("=", 1)[1] if "=" in ctok else (rest[idx_c + 1] if idx_c + 1 < len(rest) else "")
                        if m_val.strip().upper() in {"POST", "PUT", "PATCH", "DELETE"}:
                            return (
                                "deny",
                                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute 'curl --request {m_val}'.",
                            )
                idx_c += 1

        elif verb == "wget":
            has_spider = False
            has_stdout_o = False
            has_other_o = False
            idx_w = 0
            while idx_w < len(rest):
                wtok = rest[idx_w]
                wlow = wtok.lower()
                if wlow.startswith("-outf") or wlow == "-of" or wlow.startswith("-of:"):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot write files via 'wget {wtok}'.",
                    )
                if wlow.startswith(("--post-data", "--post-file", "--body-data", "--body-file", "--directory-prefix")) or wtok == "-P":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{wtok}' to wget.",
                    )
                if wlow == "--method" or wlow.startswith("--method="):
                    mv = wtok.split("=", 1)[1] if "=" in wtok else (rest[idx_w + 1] if idx_w + 1 < len(rest) else "")
                    if mv.strip().upper() in {"POST", "PUT", "PATCH", "DELETE"}:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass mutating method to wget.",
                        )
                if wlow == "--spider":
                    has_spider = True
                elif wtok == "-O" or wlow == "--output-document":
                    nxt = rest[idx_w + 1] if idx_w + 1 < len(rest) else ""
                    if nxt == "-":
                        has_stdout_o = True
                    else:
                        has_other_o = True
                    idx_w += 2
                    continue
                elif wtok == "-O-" or wlow == "--output-document=-":
                    has_stdout_o = True
                elif wlow.startswith("--output-document="):
                    has_other_o = True
                elif wtok.startswith("-") and not wtok.startswith("--") and "O" in wtok[1:]:
                    o_pos = wtok.find("O", 1)
                    after_o = wtok[o_pos + 1 :]
                    if after_o == "-":
                        has_stdout_o = True
                    elif after_o == "":
                        nxt = rest[idx_w + 1] if idx_w + 1 < len(rest) else ""
                        if nxt == "-":
                            has_stdout_o = True
                        else:
                            has_other_o = True
                        idx_w += 2
                        continue
                    else:
                        has_other_o = True
                idx_w += 1
            if has_other_o or not (has_spider or has_stdout_o):
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot download files to disk with 'wget' (require '--spider' or '-O -').",
                )

        elif verb in {"invoke-webrequest", "iwr", "invoke-restmethod", "irm"}:
            idx_i = 0
            while idx_i < len(rest):
                itok = rest[idx_i]
                ilow = itok.lower()
                if ilow.startswith("-outf") or ilow == "-of" or ilow.startswith("-of:"):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot write files via '{verb} {itok}'.",
                    )
                if ilow in {"-body", "-b", "-form", "-in", "-infile"} or ilow.startswith(("-body:", "-form:", "-inf")):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot send request body/upload via '{verb} {itok}'.",
                    )
                if ilow in {"-method", "-m"}:
                    mv = rest[idx_i + 1].strip().upper() if idx_i + 1 < len(rest) else ""
                    if mv in {"POST", "PUT", "PATCH", "DELETE"}:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute '{verb} -Method {mv}'.",
                        )
                    idx_i += 2
                    continue
                if ilow.startswith(("-method:", "-m:")):
                    mv = ilow.split(":", 1)[1].strip().upper()
                    if mv in {"POST", "PUT", "PATCH", "DELETE"}:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute '{verb} {itok}'.",
                        )
                idx_i += 1

        elif verb == "agy":
            if not rest:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch interactive 'agy'.",
                )
            for atok in rest:
                alow = atok.lower()
                if (
                    atok in {"-p", "-i"}
                    or alow in {"--prompt", "--prompt-interactive", "--yolo", "--auto", "--approval-mode"}
                    or alow.startswith(("--prompt=", "--prompt-interactive=", "--approval-mode="))
                    or (atok.startswith(("-p", "-i")) and not atok.startswith("--") and len(atok) > 2)
                ):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot spawn agent turns via 'agy {atok}'.",
                    )
            if all(a in {"--version", "-v", "-V", "--help", "-h"} for a in rest):
                pass
            else:
                agy_sub = rest[0].lower()
                agy_tail = [a.lower() for a in rest[1:]]
                if agy_sub in {"version", "help", "models", "usage", "changelog"}:
                    pass
                elif agy_sub == "conversations":
                    if not (agy_tail in (["--help"], ["-h"]) or (agy_tail and agy_tail[0] == "list")):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'agy conversations list'.",
                        )
                elif agy_sub == "plugin":
                    if not (agy_tail in (["--help"], ["-h"]) or (agy_tail and agy_tail[0] == "validate")):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'agy plugin validate'.",
                        )
                elif agy_sub == "login":
                    if "--status" not in agy_tail and agy_tail not in (["--help"], ["-h"]):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'agy login --status'.",
                        )
                elif agy_sub == "acp" and agy_tail in (["--help"], ["-h"]):
                    pass
                else:
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute 'agy {rest[0]}'.",
                    )

        elif verb == "tar":
            if not rest:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run bare 'tar'.",
                )
            saw_list = False
            idx_t = 0
            while idx_t < len(rest):
                ttok = rest[idx_t]
                tlow = ttok.lower()
                if ttok == "--":
                    break
                if (
                    ttok == "-I"
                    or (ttok.startswith("-I") and not ttok.startswith("--"))
                    or tlow.startswith(
                        (
                            "--to-command",
                            "--checkpoint-action",
                            "--use-compress-program",
                            "--extract",
                            "--get",
                            "--create",
                            "--append",
                            "--update",
                            "--delete",
                            "--catenate",
                            "--concatenate",
                        )
                    )
                ):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{ttok}' to tar.",
                    )
                if tlow == "--list":
                    saw_list = True
                    idx_t += 1
                    continue
                if ttok.startswith("-") and not ttok.startswith("--"):
                    cluster = ttok[1:]
                    if any(ch in cluster for ch in ("x", "c", "r", "u", "A", "I")):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot extract or modify archives via 'tar {ttok}'.",
                        )
                    if "t" in cluster:
                        saw_list = True
                    if cluster.endswith("f"):
                        idx_t += 2
                        continue
                elif idx_t == 0:
                    if "t" in ttok and not any(ch in ttok for ch in ("x", "c", "r", "u", "A", "I")):
                        saw_list = True
                        if "f" in ttok:
                            idx_t += 2
                            continue
                    else:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'tar' in list mode ('-t'/'--list').",
                        )
                idx_t += 1
            if not saw_list:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'tar' in list mode ('-t'/'--list').",
                )

        elif verb == "certutil":
            if len(rest) < 2 or rest[0].lower() not in {"-hashfile", "/hashfile"}:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'certutil -hashfile'.",
                )
            for c_arg in rest[1:]:
                cl = c_arg.lower()
                if cl.startswith(
                    (
                        "-urlcache",
                        "/urlcache",
                        "-decode",
                        "/decode",
                        "-encode",
                        "/encode",
                        "-f",
                        "/f",
                        "-split",
                        "/split",
                        "-addstore",
                        "/addstore",
                        "-delstore",
                        "/delstore",
                    )
                ):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{c_arg}' to certutil.",
                    )

        elif verb == "find":
            for ftok in rest:
                if ftok.lower() in {
                    "-delete",
                    "-exec",
                    "-execdir",
                    "-ok",
                    "-okdir",
                    "-fprint",
                    "-fprint0",
                    "-fprintf",
                    "-fls",
                }:
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '{ftok}' to find.",
                    )

        elif verb == "xargs":
            inner_tokens = _extract_xargs_command(rest)
            if inner_tokens:
                inner_cmd = " ".join(f'"{t}"' if any(c.isspace() for c in t) else t for t in inner_tokens)
                x_dec, x_rsn = check_readonly_role_command(inner_cmd, active_role, _depth + 1)
                if x_dec != "allow":
                    return x_dec, x_rsn

        else:
            fmt_dec, fmt_rsn = _check_readonly_tool_or_formatter(verb, rest, active_role)
            if fmt_dec != "allow":
                return fmt_dec, fmt_rsn

        if verb not in {"powershell", "pwsh", "cmd", "bash", "sh", "zsh", "wsl"}:
            if not _is_exempt_search_or_echo_or_radio_segment(verb, rest):
                for dtok in tokens:
                    if LS_CONTROL_PLANE_RO_RE.search(dtok):
                        return (
                            "deny",
                            f"Read-Only Role Control-Plane Isolation Violation: Active subagent role '{active_role}' cannot access Antigravity LanguageServer/ConversationService control plane.",
                        )

    return "allow", ""


def check_readonly_role_command(
    cmd: str, active_role: str, _depth: int = 0, shell_mode: str = "auto"
) -> tuple[str, str]:
    if not isinstance(cmd, str) or not cmd.strip():
        return "allow", ""
    if _depth > 5:
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' exceeded nested shell wrapper depth limit.",
        )

    if shell_mode == "windows":
        return _check_readonly_role_command_mode(cmd, active_role, _depth, posix_quotes=False)
    if shell_mode == "posix":
        return _check_readonly_role_command_mode(cmd, active_role, _depth, posix_quotes=True)

    win_res = _check_readonly_role_command_mode(cmd, active_role, _depth, posix_quotes=False)
    if win_res[0] == "deny":
        return win_res
    posix_res = _check_readonly_role_command_mode(cmd, active_role, _depth, posix_quotes=True)
    return _merge_hook_decisions([win_res, posix_res])


def _tokenize_command_segment(seg: str, posix_quotes: bool = True) -> list[str]:
    tokens: list[str] = []
    cur: list[str] = []
    in_single = False
    in_double = False
    has_token = False
    i = 0
    n = len(seg)
    while i < n:
        ch = seg[i]
        if in_single:
            if ch == "'":
                if i + 1 < n and seg[i + 1] == "'":
                    cur.append("'")
                    i += 2
                    continue
                in_single = False
            else:
                cur.append(ch)
            i += 1
            continue
        if in_double:
            if posix_quotes:
                if ch == "\\" and i + 1 < n and seg[i + 1] == "\\":
                    cur.append("\\")
                    i += 2
                    continue
                if ch == "`" and i + 1 < n and seg[i + 1] == "`":
                    cur.append("`")
                    i += 2
                    continue
                if ch == "\\" and i + 1 < n and seg[i + 1] == '"' and '"' in seg[i + 2 :]:
                    cur.append('"')
                    i += 2
                    continue
                if ch == "`" and i + 1 < n and seg[i + 1] == '"' and '"' in seg[i + 2 :]:
                    cur.append('"')
                    i += 2
                    continue
            else:
                if ch == "`" and i + 1 < n and seg[i + 1] == "`":
                    cur.append("`")
                    i += 2
                    continue
                if ch == "`" and i + 1 < n and seg[i + 1] == '"' and '"' in seg[i + 2 :]:
                    cur.append('"')
                    i += 2
                    continue
                if ch == '"' and i + 1 < n and seg[i + 1] == '"' and '"' in seg[i + 2 :]:
                    cur.append('"')
                    i += 2
                    continue
            if ch == '"':
                in_double = False
            else:
                cur.append(ch)
            i += 1
            continue
        if ch.isspace():
            if has_token:
                tokens.append("".join(cur))
                cur = []
                has_token = False
            i += 1
            continue
        if ch == "'":
            in_single = True
            has_token = True
            i += 1
            continue
        if ch == '"':
            in_double = True
            has_token = True
            i += 1
            continue
        cur.append(ch)
        has_token = True
        i += 1
    if has_token:
        tokens.append("".join(cur))
    return tokens


LEADING_GROUP_OPEN_RE = re.compile(r"^(?:[&.@]\s*)?(?:\$\(|\(|\{)\s*")


def _scan_dollar_paren_end(seg: str, start_inner: int, posix_quotes: bool, _nest: int = 0) -> int:
    n = len(seg)
    if _nest > 12:
        return n
    j = start_inner
    p_depth = 1
    sub_single = False
    sub_double = False
    while j < n:
        sch = seg[j]
        if sub_single:
            if sch == "'":
                if not posix_quotes and j + 1 < n and seg[j + 1] == "'":
                    j += 2
                    continue
                sub_single = False
            j += 1
            continue
        if posix_quotes and sch == "\\" and j + 1 < n:
            if not sub_double or seg[j + 1] in ("$", "`", '"', "\\", "\n"):
                j += 2
                continue
        elif not posix_quotes and sch == "`" and j + 1 < n:
            j += 2
            continue
        if not sub_double and sch == "'":
            sub_single = True
            j += 1
            continue
        if sch == '"':
            if sub_double and not posix_quotes and j + 1 < n and seg[j + 1] == '"':
                j += 2
                continue
            sub_double = not sub_double
            j += 1
            continue
        if sch == "$" and j + 1 < n and seg[j + 1] == "(":
            nested_end = _scan_dollar_paren_end(seg, j + 2, posix_quotes, _nest + 1)
            j = (nested_end + 1) if nested_end < n else n
            continue
        if not sub_double:
            if sch == "(":
                p_depth += 1
            elif sch == ")":
                p_depth -= 1
                if p_depth == 0:
                    return j
        j += 1
    return n


def _extract_command_substitutions(seg: str, posix_quotes: bool = True) -> list[str]:
    if "$(" not in seg:
        return []
    extracted: list[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(seg)
    while i < n:
        ch = seg[i]
        if in_single:
            if ch == "'":
                if not posix_quotes and i + 1 < n and seg[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
            i += 1
            continue
        if posix_quotes and ch == "\\" and i + 1 < n:
            if not in_double or seg[i + 1] in ("$", "`", '"', "\\", "\n"):
                i += 2
                continue
        elif not posix_quotes and ch == "`" and i + 1 < n:
            i += 2
            continue
        if not in_double and ch == "'":
            in_single = True
            i += 1
            continue
        if ch == '"':
            if in_double and not posix_quotes and i + 1 < n and seg[i + 1] == '"':
                i += 2
                continue
            in_double = not in_double
            i += 1
            continue
        if ch == "$" and i + 1 < n and seg[i + 1] == "(":
            start_inner = i + 2
            end_idx = _scan_dollar_paren_end(seg, start_inner, posix_quotes)
            inner_expr = seg[start_inner:end_idx].strip()
            if inner_expr:
                extracted.append(inner_expr)
            i = (end_idx + 1) if end_idx < n else n
            continue
        i += 1
    return extracted


def _unwrap_grouping_segment(clean_seg: str, posix_quotes: bool = True) -> str | None:
    s = clean_seg.strip()
    if not s:
        return None
    seg_masked, _ = _mask_quoted_and_split_segments(s, posix_quotes=posix_quotes)
    changed = False

    m_open = LEADING_GROUP_OPEN_RE.match(seg_masked)
    if m_open:
        matched_prefix = seg_masked[: m_open.end()]
        open_ch = "{" if "{" in matched_prefix else "("
        close_ch = "}" if open_ch == "{" else ")"
        open_pos = matched_prefix.index(open_ch)
        depth = 1
        match_close_pos: int | None = None
        for k in range(open_pos + 1, len(seg_masked)):
            if seg_masked[k] == open_ch:
                depth += 1
            elif seg_masked[k] == close_ch:
                depth -= 1
                if depth == 0:
                    match_close_pos = k
                    break
        if match_close_pos == len(seg_masked) - 1:
            s = s[m_open.end() : -1].strip()
            seg_masked = seg_masked[m_open.end() : -1].strip()
            changed = True
        elif match_close_pos is None:
            s = s[m_open.end() :].strip()
            seg_masked = seg_masked[m_open.end() :].strip()
            changed = True

    while s and s[-1] in (")", "}") and seg_masked and seg_masked[-1] in (")", "}"):
        close_ch = seg_masked[-1]
        open_ch = "(" if close_ch == ")" else "{"
        if seg_masked.count(close_ch) > seg_masked.count(open_ch):
            s = s[:-1].strip()
            seg_masked = seg_masked[:-1].strip()
            changed = True
        else:
            break

    return s if changed else None


def _is_pwsh_command_flag(low_tok: str) -> bool:
    return low_tok == "/c" or (
        low_tok.startswith("-") and len(low_tok) >= 2 and "-command".startswith(low_tok)
    )


def _is_pwsh_encoded_flag(low_tok: str) -> bool:
    return low_tok in {"/e", "/ec", "-ec"} or (
        low_tok.startswith("-") and len(low_tok) >= 2 and "-encodedcommand".startswith(low_tok)
    )


def _is_loopback_host(host: str) -> bool:
    h = host.strip()
    if not h:
        return False
    if h.startswith("[") and h.endswith("]"):
        h = h[1:-1].strip()
    if "%" in h:
        h = h.split("%", 1)[0].strip()
    h_nodot = h[:-1] if h.endswith(".") else h
    h_low = h_nodot.lower()
    if h_low == "localhost" or h_low.endswith(".localhost"):
        return True
    if h_low.endswith(".ipv6-literal.net"):
        v6_part = h_low[: -len(".ipv6-literal.net")].split("s", 1)[0].replace("-", ":")
        try:
            ip_lit = ipaddress.ip_address(v6_part)
            return bool(
                ip_lit.is_loopback
                or (
                    isinstance(ip_lit, ipaddress.IPv6Address)
                    and ip_lit.ipv4_mapped is not None
                    and ip_lit.ipv4_mapped.is_loopback
                )
            )
        except ValueError:
            return False
    try:
        ip_obj = ipaddress.ip_address(h_nodot)
        return bool(
            ip_obj.is_loopback
            or (
                isinstance(ip_obj, ipaddress.IPv6Address)
                and ip_obj.ipv4_mapped is not None
                and ip_obj.ipv4_mapped.is_loopback
            )
        )
    except ValueError:
        return False


def _is_loopback_admin_share(path_str: str) -> bool:
    if not isinstance(path_str, str) or not path_str.strip():
        return False
    s = path_str.strip()
    if s.lower().startswith(("file://", "file:/")):
        try:
            parsed = urllib.parse.urlsplit(s)
            netloc = urllib.parse.unquote(parsed.netloc)
            upath = urllib.parse.unquote(parsed.path)
        except Exception:
            return False
        segs = [seg for seg in upath.replace("\\", "/").split("/") if seg]
        if not segs or not netloc:
            return False
        share_clean = segs[0].split(":", 1)[0].rstrip(". ")
        return _is_loopback_host(netloc) and bool(ADMIN_SHARE_NAME_RE.fullmatch(share_clean))

    norm = s.replace("\\", "/")
    low_norm = norm.lower()
    if low_norm.startswith(("//?/unc/", "//./unc/", "/??/unc/")):
        rem = norm[8:]
    elif norm.startswith("//") and not norm.startswith("///"):
        rem = norm[2:]
    else:
        return False

    parts = [p for p in rem.split("/") if p]
    if len(parts) < 2:
        return False
    host, share = parts[0], parts[1]
    share_clean = share.split(":", 1)[0].rstrip(". ")
    return _is_loopback_host(host) and bool(ADMIN_SHARE_NAME_RE.fullmatch(share_clean))


def _canonical_segment_name(seg: str) -> str:
    return seg.split(":", 1)[0].rstrip(". ").lower()


def _is_git_internal_segment(seg: str) -> bool:
    clean = _canonical_segment_name(seg)
    return clean == ".git" or bool(GIT_SHORTNAME_RE.fullmatch(clean))


def _clean_win_nav_segment(seg: str, idx: int) -> str:
    if not seg:
        return ""
    if idx == 0 and re.fullmatch(r"[A-Za-z]:", seg):
        return seg
    if seg in {".", ".."}:
        return seg
    no_ads = seg.split(":", 1)[0]
    if no_ads.rstrip(" ") in {".", ".."}:
        return no_ads.rstrip(" ")
    return no_ads.rstrip(". ")


def _is_root_or_repo_or_ancestor(target_norm: str, repo_norm: str) -> tuple[bool, str]:
    t_raw = target_norm.replace("\\", "/")
    r_raw = repo_norm.replace("\\", "/")
    t_cmp = t_raw.rstrip("/").lower() if os.name == "nt" else t_raw.rstrip("/")
    r_cmp = r_raw.rstrip("/").lower() if os.name == "nt" else r_raw.rstrip("/")
    if t_raw == "/" or t_cmp == "" or re.fullmatch(r"[A-Za-z]:", t_cmp):
        return True, "Attempted root filesystem deletion."
    if t_cmp == r_cmp:
        return True, "Attempted deletion of the repository root directory."
    if r_cmp.startswith(t_cmp + "/"):
        return True, "Attempted deletion of an ancestor directory of the repository root."
    return False, ""


def _evaluate_single_deletion_target(
    cand_raw: str,
    repo_root_str: str,
    effective_cwd: str,
    cwd_mutated: bool,
) -> tuple[str, str]:
    if _is_loopback_admin_share(cand_raw):
        return "deny", f"Destructive deletion via loopback administrative share '{cand_raw}' is strictly denied."

    if NT_DEVICE_PREFIX_RE.match(cand_raw):
        return "deny", f"Destructive deletion via NT device path '{cand_raw}' is strictly denied."

    if re.match(r"^[A-Za-z]:(?![/\\])", cand_raw):
        return "deny", f"Destructive deletion via drive-relative path '{cand_raw}' is strictly denied."

    for raw_seg in re.split(r"[/\\]+", cand_raw):
        if raw_seg and _is_git_internal_segment(raw_seg):
            return "deny", "Attempted deletion or modification of the .git system directory."

    cand_slash = cand_raw.replace("\\", "/")
    if (
        re.fullmatch(r"/+", cand_slash)
        or re.fullmatch(r"/+\*+", cand_slash)
        or re.fullmatch(r"[A-Za-z]:/*", cand_slash)
        or re.fullmatch(r"[A-Za-z]:/+\*+", cand_slash)
    ):
        return "deny", "Attempted root filesystem deletion."

    if cand_slash == "~" or cand_slash.startswith("~/"):
        return "force_ask", f"Deletion target '{cand_raw}' uses home expansion (~) and requires confirmation."
    if re.search(r"\$(?:\(|\{|[A-Za-z_][A-Za-z0-9_:]*)", cand_raw) or re.search(
        r"%[A-Za-z_][A-Za-z0-9_]*%", cand_raw
    ):
        return "force_ask", f"Deletion target '{cand_raw}' contains unexpanded variable(s) and requires confirmation."

    is_unc = cand_slash.startswith("//") and not cand_slash.startswith("///")
    is_posix_abs = cand_slash.startswith("/") and not is_unc
    has_win_drive_abs = bool(re.match(r"^[A-Za-z]:/", cand_slash))
    is_relative = not (is_unc or is_posix_abs or has_win_drive_abs)

    raw_parts = [p for p in cand_slash.split("/") if p != ""]
    cleaned_parts: list[str] = []
    for idx_p, part in enumerate(raw_parts):
        cp = _clean_win_nav_segment(part, idx_p if has_win_drive_abs else -1)
        if cp:
            cleaned_parts.append(cp)

    while cleaned_parts and (
        cleaned_parts[-1] in BLANKET_WILDCARD_SEGMENTS or bool(re.fullmatch(r"\*+", cleaned_parts[-1]))
    ):
        if len(cleaned_parts) == 1 and has_win_drive_abs:
            break
        cleaned_parts.pop()

    if is_unc:
        if len(cleaned_parts) <= 2:
            return "deny", f"Attempted share root deletion '{cand_raw}'."
        rebuilt = "//" + "/".join(cleaned_parts)
    elif is_posix_abs:
        if not cleaned_parts:
            return "deny", "Attempted root filesystem deletion."
        rebuilt = "/" + "/".join(cleaned_parts)
    elif has_win_drive_abs:
        if len(cleaned_parts) <= 1:
            return "deny", "Attempted drive root deletion."
        rebuilt = cleaned_parts[0] + "/" + "/".join(cleaned_parts[1:])
    else:
        rebuilt = "/".join(cleaned_parts) if cleaned_parts else "."

    joined = os.path.join(effective_cwd, rebuilt) if is_relative else rebuilt
    target_lex = normalize_path(os.path.abspath(joined))
    target_res = _clean_resolved_path(Path(joined))
    repo_lex = normalize_path(os.path.abspath(repo_root_str))
    repo_res = _clean_resolved_path(Path(repo_root_str))

    bad_lex, rsn_lex = _is_root_or_repo_or_ancestor(target_lex, repo_lex)
    if bad_lex:
        return "deny", rsn_lex
    bad_res, rsn_res = _is_root_or_repo_or_ancestor(target_res, repo_res)
    if bad_res:
        return "deny", rsn_res

    for seg_p in target_lex.split("/") + target_res.split("/"):
        if seg_p and _is_git_internal_segment(seg_p):
            return "deny", "Attempted deletion or modification of the .git system directory."

    if is_relative and cwd_mutated:
        return "force_ask", f"Relative deletion '{cand_raw}' after working-directory change requires confirmation."

    return "allow", ""


def _segment_mutates_cwd(seg: str, posix_quotes: bool) -> bool:
    clean_seg = _strip_unquoted_safe_redirects(seg, posix_quotes=posix_quotes)
    if not clean_seg:
        return False
    tokens = _tokenize_command_segment(clean_seg, posix_quotes=posix_quotes)
    if not tokens:
        return False
    idx = 0
    while idx < len(tokens):
        lead = tokens[idx]
        if lead == "&":
            idx += 1
            continue
        if "=" in lead and not lead.startswith("-") and not ("/" in lead or "\\" in lead):
            idx += 1
            continue
        break
    if idx >= len(tokens):
        return False
    return _normalize_cmd_verb(tokens[idx]) in CWD_MUTATING_VERBS


def _check_command_segment(
    seg: str,
    repo_root_str: str,
    _depth: int = 0,
    posix_quotes: bool = True,
    *,
    cwd_str: str | None = None,
    cwd_mutated: bool = False,
) -> tuple[str, str]:
    effective_cwd = cwd_str.strip() if isinstance(cwd_str, str) and cwd_str.strip() else repo_root_str
    clean_seg = _strip_unquoted_safe_redirects(seg, posix_quotes=posix_quotes)
    if not clean_seg:
        return "allow", ""

    inherited_mode = "posix" if posix_quotes else "windows"
    unwrapped = _unwrap_grouping_segment(clean_seg, posix_quotes=posix_quotes)
    if unwrapped is not None:
        if not unwrapped:
            return "allow", ""
        return check_command_line(
            unwrapped,
            repo_root_str,
            _depth + 1,
            shell_mode=inherited_mode,
            cwd_str=effective_cwd,
            _cwd_mutated=cwd_mutated,
        )

    sub_results: list[tuple[str, str]] = []
    for sub_expr in _extract_command_substitutions(clean_seg, posix_quotes=posix_quotes):
        sub_dec, sub_rsn = check_command_line(
            sub_expr,
            repo_root_str,
            _depth + 1,
            shell_mode=inherited_mode,
            cwd_str=effective_cwd,
            _cwd_mutated=cwd_mutated,
        )
        if sub_dec == "deny":
            return "deny", sub_rsn
        if sub_dec != "allow":
            sub_results.append((sub_dec, sub_rsn))

    seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)

    for pattern, description in DENY_CMD_REGEX:
        if re.search(pattern, seg_masked):
            return "deny", f"Destructive command detected: {description}"

    tokens = _tokenize_command_segment(clean_seg, posix_quotes=posix_quotes)
    if not tokens:
        return _merge_hook_decisions(sub_results)

    local_cwd_mutated = cwd_mutated
    verb_idx = 0
    while verb_idx < len(tokens):
        lead = tokens[verb_idx]
        if lead == "&":
            verb_idx += 1
            continue
        if "=" in lead and not lead.startswith("-") and not ("/" in lead or "\\" in lead):
            verb_idx += 1
            continue
        if _normalize_cmd_verb(lead) == "env":
            verb_idx += 1
            while verb_idx < len(tokens):
                etok = tokens[verb_idx]
                if etok == "--":
                    verb_idx += 1
                    break
                if etok in {"-C", "--chdir"}:
                    local_cwd_mutated = True
                    verb_idx += 2
                    continue
                if etok.startswith("--chdir=") or (etok.startswith("-C") and not etok.startswith("--") and len(etok) > 2):
                    local_cwd_mutated = True
                    verb_idx += 1
                    continue
                if etok in {
                    "-u",
                    "--unset",
                    "-P",
                    "--default-signal",
                    "--ignore-signal",
                    "--block-signal",
                }:
                    verb_idx += 2
                    continue
                if etok in {"-S", "--split-string"}:
                    if verb_idx + 1 < len(tokens):
                        s_dec, s_rsn = check_command_line(
                            tokens[verb_idx + 1],
                            repo_root_str,
                            _depth + 1,
                            cwd_str=effective_cwd,
                            _cwd_mutated=local_cwd_mutated,
                        )
                        if s_dec != "allow":
                            return s_dec, s_rsn
                    verb_idx += 2
                    continue
                if etok.startswith("-S") and len(etok) > 2:
                    s_dec, s_rsn = check_command_line(
                        etok[2:],
                        repo_root_str,
                        _depth + 1,
                        cwd_str=effective_cwd,
                        _cwd_mutated=local_cwd_mutated,
                    )
                    if s_dec != "allow":
                        return s_dec, s_rsn
                    verb_idx += 1
                    continue
                if etok.startswith("--split-string="):
                    s_dec, s_rsn = check_command_line(
                        etok.split("=", 1)[1],
                        repo_root_str,
                        _depth + 1,
                        cwd_str=effective_cwd,
                        _cwd_mutated=local_cwd_mutated,
                    )
                    if s_dec != "allow":
                        return s_dec, s_rsn
                    verb_idx += 1
                    continue
                if etok.startswith("-"):
                    verb_idx += 1
                    continue
                if "=" in etok and not ("/" in etok or "\\" in etok):
                    verb_idx += 1
                    continue
                break
            continue
        break

    if verb_idx >= len(tokens):
        return _merge_hook_decisions(sub_results)

    verb = _normalize_cmd_verb(tokens[verb_idx])
    rest = tokens[verb_idx + 1 :]

    if verb in {"powershell", "pwsh"}:
        ps_cwd_mutated = local_cwd_mutated or any(
            t.lower() in {"-workingdirectory", "-wd"} for t in rest
        )
        # Scan ahead before any -File flag so explicit -Command / -EncodedCommand is never masked by preceding 2-arg flags
        for scan_idx, scan_tok in enumerate(rest):
            low_scan = scan_tok.lower()
            if low_scan in {"-f", "-file", "/f"}:
                break
            if _is_pwsh_command_flag(low_scan):
                inner_cmd = " ".join(rest[scan_idx + 1 :]).strip()
                if inner_cmd:
                    return check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=ps_cwd_mutated,
                    )
                break
            if _is_pwsh_encoded_flag(low_scan):
                if scan_idx + 1 < len(rest):
                    try:
                        decoded_bytes = base64.b64decode(rest[scan_idx + 1].strip(), validate=True)
                        decoded_cmd = decoded_bytes.decode("utf-16-le")
                    except Exception:
                        return "deny", "Malformed or undecodable PowerShell -EncodedCommand payload."
                    return check_command_line(
                        decoded_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=ps_cwd_mutated,
                    )
                return "deny", "Missing payload after PowerShell -EncodedCommand flag."

        idx = 0
        while idx < len(rest):
            tok = rest[idx]
            low_tok = tok.lower()
            if low_tok in {
                "-noprofile",
                "-nop",
                "-noninteractive",
                "-noni",
                "-nologo",
                "-nol",
                "-noexit",
                "-noe",
                "-sta",
                "-mta",
                "-login",
                "-l",
            }:
                idx += 1
                continue
            if low_tok in {
                "-workingdirectory",
                "-wd",
                "-configurationfile",
                "-settingsfile",
                "-custompipename",
                "-configurationname",
                "-cn",
                "-config",
                "-version",
                "-v",
                "-executionpolicy",
                "-ep",
                "-windowstyle",
                "-w",
                "-inputformat",
                "-if",
                "-outputformat",
                "-of",
            }:
                idx += 2
                continue
            if low_tok in {"-f", "-file", "/f"} or _is_pwsh_encoded_flag(low_tok):
                break
            if _is_pwsh_command_flag(low_tok):
                inner_cmd = " ".join(rest[idx + 1 :]).strip()
                if inner_cmd:
                    return check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=ps_cwd_mutated,
                    )
                break
            if not low_tok.startswith("-"):
                inner_cmd = " ".join(rest[idx:]).strip()
                if inner_cmd:
                    return check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=ps_cwd_mutated,
                    )
                break
            idx += 1
    elif verb == "cmd":
        idx = 0
        while idx < len(rest):
            tok = rest[idx]
            low_tok = tok.lower()
            if low_tok in {"/d", "/s", "/q", "/a", "/u"} or low_tok.startswith(("/e:", "/v:", "/f:")):
                idx += 1
                continue
            if low_tok in {"/c", "/k"} or (low_tok.startswith(("/c", "/k")) and len(tok) > 2):
                inner_parts = rest[idx + 1 :] if len(tok) == 2 else [tok[2:]] + rest[idx + 1 :]
                inner_cmd = " ".join(inner_parts).strip()
                if inner_cmd:
                    return check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=local_cwd_mutated,
                    )
                break
            idx += 1
    elif verb in {"bash", "sh", "zsh"}:
        idx = 0
        while idx < len(rest):
            tok = rest[idx]
            if re.match(r"^-[A-Za-z]*c$", tok):
                if idx + 1 < len(rest):
                    return check_command_line(
                        rest[idx + 1],
                        repo_root_str,
                        _depth + 1,
                        shell_mode="posix",
                        cwd_str=effective_cwd,
                        _cwd_mutated=local_cwd_mutated,
                    )
                break
            m_attached = re.match(r"^-[A-Za-z]*c(.+)$", tok)
            if m_attached:
                return check_command_line(
                    m_attached.group(1).strip(),
                    repo_root_str,
                    _depth + 1,
                    shell_mode="posix",
                    cwd_str=effective_cwd,
                    _cwd_mutated=local_cwd_mutated,
                )
            if tok in {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}:
                idx += 2
                continue
            if tok.startswith(("-", "+")):
                idx += 1
                continue
            break
    elif verb == "wsl":
        wsl_cwd_mutated = local_cwd_mutated or ("--cd" in [t.lower() for t in rest])
        idx = 0
        while idx < len(rest):
            tok = rest[idx]
            if tok in {"-d", "--distribution", "-u", "--user", "--cd"}:
                idx += 2
                continue
            if tok in {"-e", "--exec", "--"}:
                inner_cmd = " ".join(rest[idx + 1 :]).strip()
                if inner_cmd:
                    return check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="posix",
                        cwd_str=effective_cwd,
                        _cwd_mutated=wsl_cwd_mutated,
                    )
                break
            if tok.startswith("-"):
                idx += 1
                continue
            inner_cmd = " ".join(rest[idx:]).strip()
            if inner_cmd:
                return check_command_line(
                    inner_cmd,
                    repo_root_str,
                    _depth + 1,
                    shell_mode="posix",
                    cwd_str=effective_cwd,
                    _cwd_mutated=wsl_cwd_mutated,
                )
            break

    if verb == "git":
        idx = 0
        git_subcmd = None
        sub_args: list[str] = []
        while idx < len(rest):
            tok = rest[idx]
            if git_subcmd is None:
                if tok == "--":
                    if idx + 1 < len(rest):
                        git_subcmd = rest[idx + 1].lower()
                        sub_args = rest[idx + 2 :]
                    break
                if tok in {
                    "-C",
                    "-c",
                    "--git-dir",
                    "--work-tree",
                    "--namespace",
                    "--super-prefix",
                    "--config-env",
                    "--exec-path",
                }:
                    idx += 2
                    continue
                if (tok.startswith("-C") or tok.startswith("-c")) and not tok.startswith("--") and len(tok) > 2:
                    idx += 1
                    continue
                if tok.startswith("-"):
                    idx += 1
                    continue
                git_subcmd = tok.lower()
            else:
                sub_args.append(tok)
            idx += 1

        if git_subcmd is not None:
            flag_args = sub_args[: sub_args.index("--")] if "--" in sub_args else list(sub_args)
            if git_subcmd == "reset":
                if "--hard" in [a.lower() for a in flag_args]:
                    return "deny", "Destructive git operation: git reset --hard is strictly denied."
            elif git_subcmd == "clean":
                has_force = any(
                    a.lower() == "--force"
                    or (a.startswith("-") and not a.startswith("--") and "f" in a[1:].lower())
                    for a in flag_args
                )
                has_no_dry_run = any(a.lower() == "--no-dry-run" for a in flag_args)
                has_dry_run = any(
                    a.lower() == "--dry-run"
                    or (a.startswith("-") and not a.startswith("--") and "n" in a[1:].lower())
                    for a in flag_args
                )
                if not (has_dry_run and not has_force and not has_no_dry_run):
                    return (
                        "deny",
                        "Destructive git operation: git clean is strictly denied unless pure dry-run (-n/--dry-run without -f/--force/--no-dry-run).",
                    )
            elif git_subcmd == "checkout":
                if "--" in sub_args:
                    return (
                        "deny",
                        "Destructive git operation: git checkout -- can discard uncommitted user changes and is denied.",
                    )
            elif git_subcmd == "commit":
                return "force_ask", "Commit operation requires user review and approval."

    if verb in DELETION_VERBS:
        ps_two_arg_flags = {
            "-filter",
            "-fi",
            "-include",
            "-inc",
            "-exclude",
            "-exc",
            "-stream",
            "-credential",
            "-cred",
            "-erroraction",
            "-ea",
            "-warningaction",
            "-wa",
            "-informationaction",
            "-ia",
            "-errorvariable",
            "-ev",
            "-warningvariable",
            "-wv",
            "-informationvariable",
            "-iv",
            "-outvariable",
            "-ov",
            "-outbuffer",
            "-ob",
            "-pipelinevariable",
            "-pv",
        }
        raw_candidates: list[str] = []
        idx = 0
        after_double_dash = False
        while idx < len(rest):
            tok = rest[idx]
            low_tok = tok.lower()
            if not after_double_dash and tok == "--":
                after_double_dash = True
                idx += 1
                continue
            if not after_double_dash:
                if low_tok in {"-path", "-literalpath", "-lp"}:
                    if idx + 1 < len(rest):
                        raw_candidates.append(rest[idx + 1])
                        idx += 2
                        continue
                    idx += 1
                    continue
                if low_tok.startswith(("-path:", "-literalpath:", "-lp:")):
                    raw_candidates.append(tok.split(":", 1)[1])
                    idx += 1
                    continue
                if low_tok in ps_two_arg_flags:
                    idx += 2
                    continue
                if any(low_tok.startswith(flag + ":") for flag in ps_two_arg_flags):
                    idx += 1
                    continue
                if verb in {"del", "erase", "rd", "rmdir"} and re.fullmatch(
                    r"/(?:[sqfp]|a(?::?[rhsda-z+-]+)?)", low_tok
                ):
                    idx += 1
                    continue
                if tok.startswith("-"):
                    idx += 1
                    continue
                raw_candidates.append(tok)
                idx += 1
            else:
                raw_candidates.append(tok)
                idx += 1

        expanded_candidates: list[str] = []
        for raw_c in raw_candidates:
            if raw_c == ",":
                continue
            parts_c = [p.strip().strip('"').strip("'") for p in raw_c.split(",")]
            for pc in parts_c:
                if pc:
                    expanded_candidates.append(pc)

        if not expanded_candidates:
            return (
                "force_ask",
                f"Deletion command '{verb}' without explicit target path (e.g. pipeline/filter deletion) requires user confirmation.",
            )

        del_results: list[tuple[str, str]] = []
        for cand_clean in expanded_candidates:
            d_dec, d_rsn = _evaluate_single_deletion_target(
                cand_clean, repo_root_str, effective_cwd, local_cwd_mutated
            )
            if d_dec == "deny":
                return "deny", d_rsn
            del_results.append((d_dec, d_rsn))
        merged_del_dec, merged_del_rsn = _merge_hook_decisions(del_results)
        if merged_del_dec != "allow":
            return merged_del_dec, merged_del_rsn

    elif verb == "find":
        low_rest = [a.lower() for a in rest]
        has_delete_action = "-delete" in low_rest
        if not has_delete_action:
            for f_idx, fla in enumerate(low_rest):
                if fla in {"-exec", "-execdir", "-ok", "-okdir"} and f_idx + 1 < len(rest):
                    exec_verb = _normalize_cmd_verb(rest[f_idx + 1])
                    if exec_verb in DELETION_VERBS or exec_verb == "unlink":
                        has_delete_action = True
                        break
        if has_delete_action:
            search_roots: list[str] = []
            f_i = 0
            while f_i < len(rest):
                ft = rest[f_i]
                if ft in {"-H", "-L", "-P"} or re.fullmatch(r"-O[0-3]", ft):
                    f_i += 1
                    continue
                if ft == "-D":
                    f_i += 2
                    continue
                if ft.startswith("-") or ft in {"(", "!", ","}:
                    break
                search_roots.append(ft)
                f_i += 1
            if not search_roots:
                search_roots = ["."]
            for sroot in search_roots:
                sr_dec, sr_rsn = _evaluate_single_deletion_target(
                    sroot, repo_root_str, effective_cwd, local_cwd_mutated
                )
                if sr_dec == "deny":
                    return "deny", sr_rsn
            return "force_ask", "Dynamic deletion via 'find' requires explicit user confirmation."

    elif verb == "xargs":
        inner_tokens = _extract_xargs_command(rest)
        if inner_tokens:
            x_verb = _normalize_cmd_verb(inner_tokens[0])
            if x_verb in DELETION_VERBS or x_verb == "unlink":
                for x_arg in inner_tokens[1:]:
                    if x_arg.startswith("-") or x_arg in {"{}", "%"}:
                        continue
                    xd_dec, xd_rsn = _evaluate_single_deletion_target(
                        x_arg, repo_root_str, effective_cwd, local_cwd_mutated
                    )
                    if xd_dec == "deny":
                        return "deny", xd_rsn
                return "force_ask", f"Piped deletion via 'xargs {inner_tokens[0]}' requires explicit user confirmation."
            inner_cmd = " ".join(f'"{t}"' if any(c.isspace() for c in t) else t for t in inner_tokens)
            x_dec, x_rsn = check_command_line(
                inner_cmd,
                repo_root_str,
                _depth + 1,
                cwd_str=effective_cwd,
                _cwd_mutated=local_cwd_mutated,
            )
            if x_dec != "allow":
                return x_dec, x_rsn

    if verb == "agy":
        non_flag_agy = [t.lower() for t in rest if not t.startswith("-")]
        if len(non_flag_agy) >= 2 and non_flag_agy[0] == "conversations" and non_flag_agy[1] == "clean":
            return "force_ask", "Cleaning Antigravity conversation history ('agy conversations clean') requires explicit user confirmation."

    if not _is_exempt_search_or_echo_or_radio_segment(verb, rest):
        for dtok in tokens:
            if CONVERSATION_MUTATION_WRITE_RE.search(dtok):
                return (
                    "force_ask",
                    "Loopback ConversationService mutation requires explicit user confirmation.",
                )

    lower_tokens = [t.lower() for t in tokens[verb_idx:]]
    if verb != "echo" and "supabase" in lower_tokens and "db" in lower_tokens and any(
        x in lower_tokens for x in ("reset", "push")
    ):
        return "force_ask", "Database mutation (supabase db reset/push) requires user approval."

    for pattern, description in FORCE_ASK_CMD_REGEX:
        if re.search(pattern, seg_masked):
            return "force_ask", f"Production-impacting command: {description} requires explicit confirmation."

    return _merge_hook_decisions(sub_results)


def _check_command_line_mode(
    cmd: str,
    repo_root_str: str,
    _depth: int,
    posix_quotes: bool,
    *,
    cwd_str: str | None = None,
    cwd_mutated: bool = False,
) -> tuple[str, str]:
    _, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_quotes)
    seg_results: list[tuple[str, str]] = []
    mutated_so_far = cwd_mutated
    for seg in segments:
        seg_dec, seg_reason = _check_command_segment(
            seg,
            repo_root_str,
            _depth,
            posix_quotes=posix_quotes,
            cwd_str=cwd_str,
            cwd_mutated=mutated_so_far,
        )
        if seg_dec == "deny":
            return "deny", seg_reason
        seg_results.append((seg_dec, seg_reason))
        if _segment_mutates_cwd(seg, posix_quotes=posix_quotes):
            mutated_so_far = True
    return _merge_hook_decisions(seg_results)


def check_command_line(
    cmd: str,
    repo_root_str: str,
    _depth: int = 0,
    shell_mode: str = "auto",
    *,
    cwd_str: str | None = None,
    _cwd_mutated: bool = False,
) -> tuple[str, str]:
    if not isinstance(cmd, str) or not cmd.strip():
        return "allow", ""
    if _depth > 5:
        return "deny", "Nested shell command wrapper depth limit exceeded."

    effective_cwd = cwd_str.strip() if isinstance(cwd_str, str) and cwd_str.strip() else repo_root_str

    if shell_mode == "windows":
        return _check_command_line_mode(
            cmd,
            repo_root_str,
            _depth,
            posix_quotes=False,
            cwd_str=effective_cwd,
            cwd_mutated=_cwd_mutated,
        )
    if shell_mode == "posix":
        return _check_command_line_mode(
            cmd,
            repo_root_str,
            _depth,
            posix_quotes=True,
            cwd_str=effective_cwd,
            cwd_mutated=_cwd_mutated,
        )

    win_res = _check_command_line_mode(
        cmd,
        repo_root_str,
        _depth,
        posix_quotes=False,
        cwd_str=effective_cwd,
        cwd_mutated=_cwd_mutated,
    )
    if win_res[0] == "deny":
        return win_res
    posix_res = _check_command_line_mode(
        cmd,
        repo_root_str,
        _depth,
        posix_quotes=True,
        cwd_str=effective_cwd,
        cwd_mutated=_cwd_mutated,
    )
    return _merge_hook_decisions([win_res, posix_res])


def _extract_target_content(args: dict) -> str:
    parts = []
    for key in ("Target", "TargetContent", "OldSource"):
        val = args.get(key)
        if isinstance(val, str) and val:
            parts.append(val)

    chunks = args.get("ReplacementChunks")
    if isinstance(chunks, list):
        for chunk in chunks:
            if isinstance(chunk, dict):
                for ckey in ("TargetContent", "Target"):
                    cval = chunk.get(ckey)
                    if isinstance(cval, str) and cval:
                        parts.append(cval)

    for list_key in ("Edits", "Cells"):
        items = args.get(list_key)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    for ikey in ("Target", "TargetContent", "OldSource"):
                        ival = item.get(ikey)
                        if isinstance(ival, str) and ival:
                            parts.append(ival)

    return "\n".join(parts)


def _extract_written_content(args: dict) -> str:
    parts = []
    for key in ("Content", "Replacement", "NewSource", "CodeContent", "ReplacementContent"):
        val = args.get(key)
        if isinstance(val, str) and val:
            parts.append(val)

    chunks = args.get("ReplacementChunks")
    if isinstance(chunks, list):
        for chunk in chunks:
            if isinstance(chunk, dict):
                for ckey in ("ReplacementContent", "Replacement", "Content"):
                    cval = chunk.get(ckey)
                    if isinstance(cval, str) and cval:
                        parts.append(cval)

    for list_key in ("Cells", "Edits"):
        items = args.get(list_key)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    for ikey in ("NewSource", "Source", "Content", "Replacement"):
                        ival = item.get(ikey)
                        if isinstance(ival, str) and ival:
                            parts.append(ival)

    return "\n".join(parts)


def _clean_resolved_path(path_obj: Path) -> str:
    try:
        resolved = str(path_obj.resolve(strict=False))
    except Exception:
        resolved = os.path.abspath(str(path_obj))
    if resolved.startswith("\\\\?\\UNC\\"):
        resolved = "\\\\" + resolved[8:]
    elif resolved.startswith("\\\\?\\"):
        resolved = resolved[4:]
    return normalize_path(resolved)


def _is_unc_or_device_path(raw_path: str) -> bool:
    s = raw_path.strip()
    if s.startswith(("\\\\?\\", "\\\\.\\", "\\??\\", "//?/", "//./", "/??/")):
        return True
    if s.startswith("\\\\") or s.startswith("//"):
        return True
    return False


def _extract_workspace_path_str(entry: object, is_windows: bool | None = None) -> str:
    raw = ""
    if isinstance(entry, str):
        raw = entry.strip()
    elif isinstance(entry, dict):
        val = entry.get("path") or entry.get("uri") or ""
        if isinstance(val, str):
            raw = val.strip()
    if not raw:
        return ""
    if "\x00" in raw or "%00" in raw.lower():
        return ""

    win = (os.name == "nt") if is_windows is None else bool(is_windows)

    if not raw.lower().startswith(("file://", "file:/")):
        if _is_loopback_admin_share(raw):
            return ""
        return raw

    try:
        parsed = urllib.parse.urlsplit(raw)
    except Exception:
        return ""

    if (
        "\x00" in parsed.query
        or "\x00" in parsed.fragment
        or "%00" in parsed.query.lower()
        or "%00" in parsed.fragment.lower()
    ):
        return ""

    netloc = urllib.parse.unquote(parsed.netloc)
    uri_path = urllib.parse.unquote(parsed.path)
    if "\x00" in netloc or "\x00" in uri_path:
        return ""

    netloc_low = netloc.lower()
    netloc_nodot = netloc_low[:-1] if netloc_low.endswith(".") else netloc_low

    if netloc_nodot in ("", "localhost"):
        if netloc_nodot == "localhost":
            segs = [s for s in uri_path.replace("\\", "/").split("/") if s]
            if segs:
                first_seg = segs[0].split(":", 1)[0].rstrip(". ")
                if ADMIN_SHARE_NAME_RE.fullmatch(first_seg):
                    return ""
        m_drive = re.match(r"^/([A-Za-z])[:|](?=/|$)(.*)$", uri_path)
        if m_drive:
            tail = m_drive.group(2) if m_drive.group(2) else "/"
            return f"{m_drive.group(1)}:{tail}"
        return uri_path

    if len(netloc) == 2 and netloc[0].isalpha() and netloc[1] in (":", "|"):
        if not win:
            return ""
        tail = uri_path if uri_path else "/"
        return f"{netloc[0]}:{tail}"

    if not uri_path:
        return ""
    unc = f"//{netloc}{uri_path}"
    if _is_loopback_admin_share(unc):
        return ""
    return unc


def _find_reserved_device_segment(path_str: str) -> str | None:
    raw = path_str.strip()
    if not raw:
        return None
    m_nt = NT_DEVICE_PREFIX_RE.match(raw)
    if m_nt is not None:
        s = raw[m_nt.end() :]
        if s.lower().startswith("unc") and len(s) > 3 and s[3] in ("\\", "/"):
            s = s[4:]
            is_unc = True
        else:
            is_unc = False
    else:
        norm_raw = raw.replace("\\", "/")
        is_unc = norm_raw.startswith("//") and not norm_raw.startswith("///")
        s = raw

    raw_segs = [seg for seg in re.split(r"[/\\]+", s) if seg]
    for idx, seg in enumerate(raw_segs):
        if is_unc and idx in (0, 1):
            continue
        if not is_unc and idx == 0 and re.fullmatch(r"[A-Za-z]:", seg):
            continue
        seg_clean = seg.split(":", 1)[0].rstrip(". ")
        if not seg_clean:
            continue
        stem = seg_clean.split(".", 1)[0].rstrip(" ").lower()
        if stem in WINDOWS_RESERVED_DEVICE_STEMS:
            return seg
    return None


def _append_unique_prefix(prefixes: list[str], candidate: str) -> None:
    if not candidate:
        return
    cmp_val = candidate.lower() if os.name == "nt" else candidate
    existing = {p.lower() if os.name == "nt" else p for p in prefixes}
    if cmp_val not in existing:
        prefixes.append(candidate)


def _is_within_prefix(normalized_target: str, prefix: str) -> bool:
    if not prefix:
        return False
    target_cmp = normalized_target.lower() if os.name == "nt" else normalized_target
    clean_prefix = (prefix.lower() if os.name == "nt" else prefix).rstrip("/")
    if not clean_prefix:
        return target_cmp.startswith("/")
    return target_cmp == clean_prefix or target_cmp.startswith(clean_prefix + "/")


def check_file_write(
    tool_name: str,
    args: dict,
    repo_root_str: str,
    allowed_prefixes: list,
    payload: dict | None = None,
) -> tuple[str, str]:
    target_keys = ("Path", "TargetFile", "AbsolutePath", "NotebookPath", "path", "file_path", "target_file")
    target_file = None
    for tkey in target_keys:
        if tkey in args and args[tkey] is not None:
            if not isinstance(args[tkey], str):
                return "deny", f"Invalid non-string target path in '{tkey}'."
            if args[tkey].strip():
                target_file = args[tkey]
                break
    if not isinstance(target_file, str) or not target_file.strip():
        return "allow", ""

    raw_target = target_file.strip()
    if "\x00" in raw_target:
        return "deny", "NUL byte in target file path is strictly denied."

    if _is_loopback_admin_share(raw_target):
        return "deny", f"Loopback administrative share path blocked: {target_file}."

    if re.match(r"^[A-Za-z]:(?![/\\])", raw_target):
        return "deny", f"Windows drive-relative path '{target_file}' is strictly denied."

    has_nt_prefix = bool(NT_DEVICE_PREFIX_RE.match(raw_target))
    after_nt = NT_DEVICE_PREFIX_RE.sub("", raw_target, count=1)
    if has_nt_prefix and after_nt.lower().startswith("unc") and len(after_nt) > 3 and after_nt[3] in ("\\", "/"):
        after_nt = after_nt[4:]
    if re.match(r"^[A-Za-z]:(?![/\\])", after_nt):
        return "deny", f"Windows drive-relative path '{target_file}' is strictly denied."

    should_check_ads = (
        os.name == "nt"
        or has_nt_prefix
        or bool(re.match(r"^[A-Za-z]:", after_nt))
        or ("\\" in raw_target)
        or (":$" in raw_target)
        or (not raw_target.startswith("/") and ":" in raw_target)
    )
    if should_check_ads:
        ads_remainder = re.sub(r"^[A-Za-z]:[/\\]", "", after_nt, count=1)
        if ":" in ads_remainder:
            return "deny", f"NTFS Alternate Data Stream (ADS) path '{target_file}' is strictly denied."

    reserved_hit = _find_reserved_device_segment(raw_target)
    if reserved_hit is not None:
        return "deny", f"Windows reserved device name '{reserved_hit}' in path '{target_file}' is strictly denied."

    if _is_unc_or_device_path(raw_target):
        explicit_unc_prefixes: list[str] = []
        if isinstance(payload, dict) and isinstance(payload.get("workspacePaths"), list):
            for entry in payload["workspacePaths"]:
                wp_str = _extract_workspace_path_str(entry)
                if wp_str and _is_unc_or_device_path(wp_str):
                    explicit_unc_prefixes.append(normalize_path(wp_str))
        norm_unc = normalize_path(raw_target)
        if not explicit_unc_prefixes or not any(
            _is_within_prefix(norm_unc, up) for up in explicit_unc_prefixes
        ):
            return "deny", f"UNC or NT device path blocked. Path {target_file} is outside authorized workspace paths."

    target_path = Path(raw_target)
    if not target_path.is_absolute():
        base_dir = Path(repo_root_str)
        if isinstance(payload, dict):
            cwd_val = payload.get("cwd")
            if isinstance(cwd_val, str) and cwd_val.strip():
                norm_cwd = normalize_path(os.path.abspath(cwd_val.strip()))
                if any(_is_within_prefix(norm_cwd, prefix) for prefix in allowed_prefixes):
                    base_dir = Path(cwd_val.strip())
            elif not any(_is_within_prefix(normalize_path(repo_root_str), prefix) for prefix in allowed_prefixes):
                ws_list = payload.get("workspacePaths", [])
                if isinstance(ws_list, list):
                    for entry in ws_list:
                        wp_str = _extract_workspace_path_str(entry)
                        if wp_str:
                            base_dir = Path(wp_str)
                            break
        target_path = base_dir / target_path

    if _is_unc_or_device_path(raw_target):
        lexical_target = normalize_path(raw_target)
    else:
        lexical_target = normalize_path(os.path.abspath(str(target_path)))
    resolved_target = _clean_resolved_path(target_path)

    for check_p in (raw_target.replace("\\", "/"), lexical_target, resolved_target):
        if any(_is_git_internal_segment(seg) for seg in check_p.split("/") if seg):
            return "deny", "Direct modification of .git internals is strictly denied."

    reserved_lex = _find_reserved_device_segment(lexical_target)
    if reserved_lex is not None:
        return "deny", f"Windows reserved device name '{reserved_lex}' in path '{target_file}' is strictly denied."

    is_lexical_allowed = any(_is_within_prefix(lexical_target, prefix) for prefix in allowed_prefixes)
    is_resolved_allowed = any(_is_within_prefix(resolved_target, prefix) for prefix in allowed_prefixes)
    if not (is_lexical_allowed and is_resolved_allowed):
        return "deny", f"Workspace escape blocked. Path {target_file} is outside authorized directories."

    raw_base_clean = _canonical_segment_name(os.path.basename(raw_target.replace("\\", "/")))
    lex_base_clean = _canonical_segment_name(os.path.basename(lexical_target))
    res_base_clean = _canonical_segment_name(os.path.basename(resolved_target))
    file_name = raw_base_clean or lex_base_clean
    content = _extract_written_content(args)

    if any(b in {".env", "secrets", "credentials"} for b in (raw_base_clean, lex_base_clean, res_base_clean) if b):
        if check_secret_in_content(content):
            return "deny", f"Writing literal secrets directly to {file_name} is strictly denied."
        return "force_ask", f"Writing/modifying sensitive file {file_name} requires explicit user approval."

    is_markdown_doc = (
        bool(lex_base_clean)
        and lex_base_clean.endswith(".md")
        and (not raw_base_clean or raw_base_clean.endswith(".md"))
        and (not res_base_clean or res_base_clean.endswith(".md"))
    )
    if not is_markdown_doc:
        reason = check_secret_in_content(content)
        if reason:
            return "deny", f"Literal secret detected in code content: {reason}."
        target_reason = check_secret_in_content(_extract_target_content(args))
        if target_reason:
            return (
                "force_ask",
                f"Removing or modifying existing hardcoded secret ({target_reason}) requires explicit user approval.",
            )

    return "allow", ""


def build_allowed_prefixes(payload: dict, repo_root_str: str) -> list[str]:
    allowed_prefixes: list[str] = []
    ws_prefixes: list[str] = []

    workspace_paths = payload.get("workspacePaths", [])
    if isinstance(workspace_paths, list):
        for entry in workspace_paths:
            wp_str = _extract_workspace_path_str(entry)
            if wp_str:
                if _is_unc_or_device_path(wp_str):
                    _append_unique_prefix(ws_prefixes, normalize_path(wp_str))
                else:
                    _append_unique_prefix(ws_prefixes, normalize_path(os.path.abspath(wp_str)))
                _append_unique_prefix(ws_prefixes, _clean_resolved_path(Path(wp_str)))

    norm_repo_root = normalize_path(repo_root_str)
    resolved_repo_root = _clean_resolved_path(Path(repo_root_str))

    if not ws_prefixes:
        _append_unique_prefix(allowed_prefixes, norm_repo_root)
        _append_unique_prefix(allowed_prefixes, resolved_repo_root)
    else:
        for wp in ws_prefixes:
            _append_unique_prefix(allowed_prefixes, wp)
        if any(
            _is_within_prefix(norm_repo_root, wp) or _is_within_prefix(resolved_repo_root, wp)
            for wp in ws_prefixes
        ):
            _append_unique_prefix(allowed_prefixes, norm_repo_root)
            _append_unique_prefix(allowed_prefixes, resolved_repo_root)

    artifact_dir = payload.get("artifactDirectoryPath")
    if isinstance(artifact_dir, str) and artifact_dir.strip():
        _append_unique_prefix(allowed_prefixes, normalize_path(os.path.abspath(artifact_dir.strip())))
        _append_unique_prefix(allowed_prefixes, _clean_resolved_path(Path(artifact_dir.strip())))

    # Security Invariant: NEVER consult rootConversationId here — brain write prefixes bind strictly to local conversationId.
    conversation_id = payload.get("conversationId")
    if _is_safe_conversation_id(conversation_id):
        assert isinstance(conversation_id, str)
        home_gemini = Path.home() / ".gemini"
        for variant in BRAIN_APP_VARIANTS:
            brain_dir = home_gemini / variant / "brain" / conversation_id
            _append_unique_prefix(allowed_prefixes, normalize_path(str(brain_dir)))
            _append_unique_prefix(allowed_prefixes, _clean_resolved_path(brain_dir))

    return allowed_prefixes


def main() -> int:
    try:
        try:
            payload = load_input_strict()
        except HookPayloadError as e:
            respond_json({"decision": "deny", "reason": f"Fail-closed PreToolUse input error: {e}"})
            return 0

        if not isinstance(payload, dict):
            respond_json({"decision": "deny", "reason": "Fail-closed PreToolUse input error: payload must be a JSON object."})
            return 0

        tool_call = payload.get("toolCall")
        if not isinstance(tool_call, dict):
            respond_json(
                {
                    "decision": "deny",
                    "reason": "Fail-closed PreToolUse schema error: 'toolCall' must be a JSON object.",
                }
            )
            return 0

        raw_name = tool_call.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            respond_json(
                {
                    "decision": "deny",
                    "reason": "Fail-closed PreToolUse schema error: 'toolCall.name' must be a non-empty string.",
                }
            )
            return 0

        raw_args = tool_call.get("args")
        if raw_args is not None and not isinstance(raw_args, dict):
            respond_json(
                {
                    "decision": "deny",
                    "reason": "Fail-closed PreToolUse schema error: 'toolCall.args' must be a JSON object or null.",
                }
            )
            return 0

        tool_name = raw_name.strip()
        tool_name_low = tool_name.lower()
        args = raw_args if isinstance(raw_args, dict) else {}

        repo_root = resolve_repo_root(payload)
        repo_root_str = normalize_path(str(repo_root))
        allowed_prefixes = build_allowed_prefixes(payload, repo_root_str)

        log_stderr(f"Evaluating tool call '{tool_name}'")

        if tool_name_low == "run_workflow":
            decision, reason = check_run_workflow_invocation(args, payload)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name_low == "define_subagent":
            decision, reason = check_define_subagent_invocation(args, payload)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name_low == "swarm":
            decision, reason = check_swarm_invocation(args, payload)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name_low == "run_command":
            raw_cmd = args.get("CommandLine", "")
            if raw_cmd is None:
                cmd = ""
            elif not isinstance(raw_cmd, str):
                respond_json(
                    {
                        "decision": "deny",
                        "reason": "Fail-closed PreToolUse schema error: 'CommandLine' must be a string.",
                    }
                )
                return 0
            else:
                cmd = raw_cmd
            raw_cwd = payload.get("cwd")
            effective_cwd = raw_cwd.strip() if isinstance(raw_cwd, str) and raw_cwd.strip() else repo_root_str
            active_role = _resolve_active_role(payload)
            if active_role in READ_ONLY_ROLES:
                ro_decision, ro_reason = check_readonly_role_command(cmd, active_role)
                if ro_decision != "allow":
                    respond_json({"decision": ro_decision, "reason": ro_reason})
            decision, reason = check_command_line(cmd, repo_root_str, cwd_str=effective_cwd)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name_low in FILE_WRITE_TOOLS:
            active_role = _resolve_active_role(payload)
            if active_role in READ_ONLY_ROLES:
                respond_json(
                    {
                        "decision": "deny",
                        "reason": f"Read-Only Role Boundary Violation: Active subagent role '{active_role}' is strictly read-only and cannot call '{tool_name}'.",
                    }
                )
            decision, reason = check_file_write(
                tool_name_low, args, repo_root_str, allowed_prefixes, payload=payload
            )
            respond_json({"decision": decision, "reason": reason})
        elif tool_name_low == "invoke_subagent":
            decision, reason = check_subagent_invocation(args, payload)
            respond_json({"decision": decision, "reason": reason})
        else:
            respond_json({"decision": "allow", "reason": ""})

        return 0
    except SystemExit:
        raise
    except BaseException as exc:
        log_stderr(f"Unhandled PreToolUse error: {type(exc).__name__}: {exc}")
        respond_json(
            {
                "decision": "deny",
                "reason": f"Fail-closed PreToolUse guard: unhandled {type(exc).__name__}: {exc}",
            }
        )
        return 0


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as exc:
        respond_json(
            {
                "decision": "deny",
                "reason": f"Fail-closed PreToolUse guard: unhandled {type(exc).__name__}: {exc}",
            }
        )
