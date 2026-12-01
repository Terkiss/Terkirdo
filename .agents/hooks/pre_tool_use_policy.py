#!/usr/bin/env python3
import sys
import re
import json
import shlex
import os
import subprocess
from pathlib import Path
from common import load_input, respond_json, log_stderr, normalize_path, find_repo_root, check_secret_in_content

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
    (r"\brm\s+-[^;\n]*r[^;\n]*f\s+/\b", "destructive root deletion (rm -rf /)"),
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
}

UNQUOTED_FILE_REDIRECT_RE = re.compile(
    r"(?<![->0-9&=])(?:[0-9*]?>>?)(?![>&])\s*(?!(?:nul|\$null|/dev/null)(?=$|[\s;|&)]))(?=\S)",
    re.IGNORECASE,
)

SAFE_NULL_OR_FD_REDIRECT_STRIP_RE = re.compile(
    r"(?:[0-9*]?>&[0-9]|[0-9*]?>>?\s*(?:nul|\$null|/dev/null)(?=$|[\s;|&)]))",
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
    r"|\b(?:shutil|tempfile|subprocess)\b"
    r"|\bos\s*\.\s*(?:remove|unlink|rmdir|removedirs|rename|replace|makedirs|mkdir|open|system|popen|spawn\w*|exec\w*)\b"
    r"|\b(?:eval|exec|__import__|compile)\s*\()",
    re.IGNORECASE,
)

BRAIN_APP_VARIANTS = ("antigravity-cli", "antigravity", "antigravity-ide")


def _is_safe_conversation_id(conv_id: object) -> bool:
    if not isinstance(conv_id, str) or not conv_id.strip():
        return False
    return "/" not in conv_id and "\\" not in conv_id and ".." not in conv_id


def resolve_repo_root(payload: dict) -> Path:
    cwd_val = payload.get("cwd")
    if isinstance(cwd_val, str) and cwd_val.strip():
        cwd_path = Path(cwd_val)
        if cwd_path.is_dir():
            try:
                out = subprocess.check_output(
                    ["git", "rev-parse", "--show-toplevel"],
                    cwd=cwd_path,
                    stderr=subprocess.DEVNULL,
                    text=True,
                ).strip()
                if out:
                    return Path(out)
            except Exception:
                pass
    root = find_repo_root()
    if root.name == ".agents":
        return root.parent
    return root


def _resolve_transcript_path(payload: dict) -> Path | None:
    tp = payload.get("transcriptPath")
    if isinstance(tp, str) and tp.strip():
        candidate = Path(tp)
        if candidate.is_file():
            return candidate

    conversation_id = payload.get("conversationId")
    if _is_safe_conversation_id(conversation_id):
        home_gemini = Path.home() / ".gemini"
        for variant in BRAIN_APP_VARIANTS:
            fallback = (
                home_gemini
                / variant
                / "brain"
                / conversation_id.strip()
                / ".system_generated"
                / "logs"
                / "transcript.jsonl"
            )
            if fallback.is_file():
                return fallback
    return None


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
    }


def _resolve_active_role(payload: dict) -> str | None:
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
        }

    user_inputs = signals["user_inputs"]
    ultimate_make_skill_loaded = signals["ultimate_make_skill_loaded"]
    had_prior_swarm_call = signals["had_prior_swarm_call"]
    um_window_open = signals["um_window_open"]
    swarm_window_open = signals["swarm_window_open"]
    swarm_called_in_window = signals["swarm_called_in_window"]
    any_um_user_trigger = signals["any_um_user_trigger"]
    any_swarm_slash_trigger = signals["any_swarm_slash_trigger"]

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
        else (bool(user_inputs) and bool(SWARM_SLASH_PATTERN.search(user_inputs[-1])))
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
        else (bool(user_inputs) and bool(ULTIMATE_MAKE_SLASH_PATTERN.search(user_inputs[-1])))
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


def _mask_quoted_and_split_segments(cmd: str) -> tuple[str, list[str]]:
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
            if ch == "`" and i + 1 < n:
                masked_chars.append("__")
                cur_seg.append(cmd[i : i + 2])
                i += 2
                continue
            if ch == "\\" and i + 1 < n and cmd[i + 1] == '"':
                masked_chars.append("__")
                cur_seg.append('\\"')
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


def _strip_unquoted_safe_redirects(seg: str) -> str:
    seg_masked, _ = _mask_quoted_and_split_segments(seg)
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


def check_readonly_role_command(cmd: str, active_role: str, _depth: int = 0) -> tuple[str, str]:
    if not isinstance(cmd, str) or not cmd.strip():
        return "allow", ""
    if _depth > 5:
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' exceeded nested shell wrapper depth limit.",
        )

    masked_cmd, segments = _mask_quoted_and_split_segments(cmd)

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
        clean_seg = _strip_unquoted_safe_redirects(seg)
        tokens = _tokenize_segment(clean_seg)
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
                lower_sub = [a.lower() for a in sub_args]
                has_dry_run = "-n" in lower_sub or "--dry-run" in lower_sub
                has_force = any(
                    a == "--force" or (a.startswith("-") and not a.startswith("--") and "f" in a[1:])
                    for a in lower_sub
                )
                if not has_dry_run or has_force:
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
                    else:
                        mod_name = tok[2:].strip().strip('"').strip("'").lower()
                    if mod_name not in READONLY_PYTHON_MODULES:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute non-allowlisted Python module '-m {mod_name}'.",
                        )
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
                    nested_dec, nested_reason = check_readonly_role_command(inner_cmd, active_role, _depth + 1)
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
                nested_dec, nested_reason = check_readonly_role_command(inner_cmd, active_role, _depth + 1)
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
                    nested_dec, nested_reason = check_readonly_role_command(inner_cmd, active_role, _depth + 1)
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
                    nested_dec, nested_reason = check_readonly_role_command(rest[idx + 1], active_role, _depth + 1)
                    if nested_dec != "allow":
                        return nested_dec, nested_reason
                    validated_inner = True
                    break
                m_attached = re.match(r"^-[A-Za-z]*c(.+)$", tok)
                if m_attached:
                    inner_cmd = m_attached.group(1).strip().strip('"').strip("'")
                    nested_dec, nested_reason = check_readonly_role_command(inner_cmd, active_role, _depth + 1)
                    if nested_dec != "allow":
                        return nested_dec, nested_reason
                    validated_inner = True
                    break
                if tok == "-o":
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
                    nested_dec, nested_reason = check_readonly_role_command(inner_cmd, active_role, _depth + 1)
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
                nested_dec, nested_reason = check_readonly_role_command(inner_cmd, active_role, _depth + 1)
                if nested_dec != "allow":
                    return nested_dec, nested_reason
                validated_inner = True
                break

            if not validated_inner:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch interactive 'wsl'.",
                )

    return "allow", ""


def check_command_line(cmd: str, repo_root_str: str) -> tuple[str, str]:
    for pattern, description in DENY_CMD_REGEX:
        if re.search(pattern, cmd):
            return "deny", f"Destructive command detected: {description}"

    try:
        tokens = shlex.split(cmd)
    except Exception:
        tokens = cmd.split()

    if not tokens:
        return "allow", ""

    main_cmd = os.path.basename(tokens[0]).lower()

    if main_cmd == "git":
        git_args = [t.lower() for t in tokens[1:]]
        if "reset" in git_args and "--hard" in git_args:
            return "deny", "Destructive git operation: git reset --hard is strictly denied."
        if "clean" in git_args:
            if "-n" in git_args or "--dry-run" in git_args:
                return "allow", ""
            if "-f" in git_args or "-fd" in git_args or "-fdx" in git_args or "-fx" in git_args:
                return "deny", "Destructive git operation: git clean with force (-f) is strictly denied."
        if "checkout" in git_args and "--" in git_args:
            return "deny", "Destructive git operation: git checkout -- can discard uncommitted user changes and is denied."
        if "commit" in git_args:
            return "force_ask", "Commit operation requires user review and approval."

    if main_cmd == "rm" or main_cmd == "remove-item":
        for token in tokens[1:]:
            if token.startswith("-"):
                continue
            normalized_target = normalize_path(token)
            if normalized_target in ["/", "c:/", "d:/"]:
                return "deny", "Attempted root filesystem deletion."
            if normalized_target == normalize_path(repo_root_str):
                return "deny", "Attempted deletion of the repository root directory."
            if ".git" in normalized_target.split("/"):
                return "deny", "Attempted deletion or modification of the .git system directory."

    if "supabase" in tokens and "db" in tokens and any(x in tokens for x in ["reset", "push"]):
        return "force_ask", "Database mutation (supabase db reset/push) requires user approval."

    for pattern, description in FORCE_ASK_CMD_REGEX:
        if re.search(pattern, cmd):
            return "force_ask", f"Production-impacting command: {description} requires explicit confirmation."

    return "allow", ""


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


def _extract_workspace_path_str(entry: object) -> str:
    raw = ""
    if isinstance(entry, str):
        raw = entry.strip()
    elif isinstance(entry, dict):
        val = entry.get("path") or entry.get("uri") or ""
        if isinstance(val, str):
            raw = val.strip()
    if not raw:
        return ""
    if raw.lower().startswith("file:///"):
        stripped = raw[8:]
        if len(stripped) >= 2 and stripped[1] == ":":
            raw = stripped
        else:
            raw = "/" + stripped
    elif raw.lower().startswith("file://"):
        raw = raw[7:]
    return raw.strip()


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
    target_file = (
        args.get("Path")
        or args.get("TargetFile")
        or args.get("AbsolutePath")
        or args.get("NotebookPath")
        or args.get("path")
        or args.get("file_path")
        or args.get("target_file")
    )
    if not isinstance(target_file, str) or not target_file.strip():
        return "allow", ""

    raw_target = target_file.strip()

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

    if ".git" in [seg.lower() for seg in lexical_target.split("/")] or ".git" in [
        seg.lower() for seg in resolved_target.split("/")
    ]:
        return "deny", "Direct modification of .git internals is strictly denied."

    is_lexical_allowed = any(_is_within_prefix(lexical_target, prefix) for prefix in allowed_prefixes)
    is_resolved_allowed = any(_is_within_prefix(resolved_target, prefix) for prefix in allowed_prefixes)
    if not (is_lexical_allowed and is_resolved_allowed):
        return "deny", f"Workspace escape blocked. Path {target_file} is outside authorized directories."

    file_name = os.path.basename(lexical_target).lower()
    content = _extract_written_content(args)

    if file_name in [".env", "secrets", "credentials"]:
        if check_secret_in_content(content):
            return "deny", f"Writing literal secrets directly to {file_name} is strictly denied."
        return "force_ask", f"Writing/modifying sensitive file {file_name} requires explicit user approval."

    if not lexical_target.lower().endswith(".md"):
        reason = check_secret_in_content(content)
        if reason:
            return "deny", f"Literal secret detected in code content: {reason}."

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

    conversation_id = payload.get("conversationId")
    if _is_safe_conversation_id(conversation_id):
        home_gemini = Path.home() / ".gemini"
        for variant in BRAIN_APP_VARIANTS:
            brain_dir = home_gemini / variant / "brain" / conversation_id.strip()
            _append_unique_prefix(allowed_prefixes, normalize_path(str(brain_dir)))
            _append_unique_prefix(allowed_prefixes, _clean_resolved_path(brain_dir))

    return allowed_prefixes


def main() -> int:
    try:
        payload = load_input()
    except Exception as e:
        respond_json({"decision": "force_ask", "reason": f"Harness internal parse error: {e}"})
        return 0

    tool_call = payload.get("toolCall", {})
    tool_name = tool_call.get("name")
    args = tool_call.get("args", {}) if isinstance(tool_call, dict) else {}
    if not isinstance(args, dict):
        args = {}

    repo_root = resolve_repo_root(payload)
    repo_root_str = normalize_path(str(repo_root))
    allowed_prefixes = build_allowed_prefixes(payload, repo_root_str)

    log_stderr(f"Evaluating tool call '{tool_name}'")

    try:
        if tool_name == "run_workflow":
            decision, reason = check_run_workflow_invocation(args, payload)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name == "define_subagent":
            decision, reason = check_define_subagent_invocation(args, payload)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name == "swarm":
            decision, reason = check_swarm_invocation(args, payload)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name == "run_command":
            cmd = args.get("CommandLine", "")
            active_role = _resolve_active_role(payload)
            if active_role in READ_ONLY_ROLES:
                ro_decision, ro_reason = check_readonly_role_command(cmd, active_role)
                if ro_decision != "allow":
                    respond_json({"decision": ro_decision, "reason": ro_reason})
            decision, reason = check_command_line(cmd, repo_root_str)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name in FILE_WRITE_TOOLS:
            active_role = _resolve_active_role(payload)
            if active_role in READ_ONLY_ROLES:
                respond_json(
                    {
                        "decision": "deny",
                        "reason": f"Read-Only Role Boundary Violation: Active subagent role '{active_role}' is strictly read-only and cannot call '{tool_name}'.",
                    }
                )
            decision, reason = check_file_write(tool_name, args, repo_root_str, allowed_prefixes, payload=payload)
            respond_json({"decision": decision, "reason": reason})
        elif tool_name == "invoke_subagent":
            decision, reason = check_subagent_invocation(args, payload)
            respond_json({"decision": decision, "reason": reason})
        else:
            respond_json({"decision": "allow", "reason": ""})
    except Exception as exc:
        log_stderr(f"Error evaluating hook: {exc}")
        if tool_name in ({"run_command", "invoke_subagent", "define_subagent", "run_workflow", "swarm"} | FILE_WRITE_TOOLS):
            respond_json({"decision": "deny", "reason": f"Harness check exception: {exc}."})
        else:
            respond_json({"decision": "force_ask", "reason": f"Harness check exception: {exc}."})

    return 0


if __name__ == "__main__":
    main()
