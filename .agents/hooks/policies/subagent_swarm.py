from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import re
from pathlib import Path

from common import BRAIN_APP_VARIANTS
from policies._shared import (
    BUILTIN_SUBAGENT_TYPES,
    CANONICAL_ROLE_MODELS,
    LEAF_CANONICAL_ROLES,
    MAX_LOCAL_SUBAGENT_NESTING_DEPTH,
    ORCHESTRATOR_ROLES,
    READ_ONLY_ROLES,
    _is_safe_conversation_id,
)

SLASH_TRIGGER_PATTERN = re.compile(r"(?:^|\s|\[|\"|\'|>)(/agent-legion|/legion)(?=$|\s|\]|\"|\'|:|<)")

CODEX_SLASH_TRIGGER_PATTERN = re.compile(
    r"(?:^|\s|\[|\"|\'|>)(/codex-worker|/codex)(?=$|\s|\]|\"|\'|:|<|,|\.|!|\?)",
    re.IGNORECASE,
)

CODEX_OPERATOR_PROMPT_RE = re.compile(
    r"(?:codex_worker\.py|sub-skills/codex-worker\.md|slash-skills/codex/SKILL\.md|\[HELIUM_CODEX_OPERATOR\])",
    re.IGNORECASE,
)

HERMES_SLASH_TRIGGER_PATTERN = re.compile(
    r"(?:^|\s|\[|\"|\'|>)(/hermes-worker|/hermes)(?=$|\s|\]|\"|\'|:|<|,|!|\?|\.(?=$|\s|\]|\"|\'))",
    re.IGNORECASE,
)

HERMES_OPERATOR_ROLE_RE = re.compile(
    r"\bhermes[\s_-]*(?:operator|worker)\b",
    re.IGNORECASE,
)

HERMES_OPERATOR_PROMPT_RE = re.compile(
    r"(?:hermes_worker\.py|sub-skills/hermes-worker\.md|slash-skills/hermes/SKILL\.md|\[HELIUM_HERMES_OPERATOR\])",
    re.IGNORECASE,
)

SWARM_SLASH_PATTERN = re.compile(r"(?:^|\s|\[|\"|\'|>)(/swarm)(?=$|\s|\]|\"|\'|:|<|,|\.|!|\?)")

ULTIMATE_MAKE_SLASH_PATTERN = re.compile(r"(?:^|\s|\[|\"|\'|>)(/ultimate-make)(?=$|\s|\]|\"|\'|:|<|,|\.|!|\?)")

ULTIMATE_MAKE_USER_PATTERN = re.compile(
    r"(?i)(?:(?<![a-z0-9_./-])/ultimate-make(?![a-z0-9_./-])|(?<![a-z0-9_./-])ultimate[\s_-]?make(?![a-z0-9_./-])|얼티밋\s*메이크)"
)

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

_SPEC_LOCK_PURE_ECHO_OR_SEARCH_VERBS = frozenset(
    {
        "echo",
        "write-output",
        "write-host",
        "printf",
        "rg",
        "grep",
        "egrep",
        "fgrep",
        "findstr",
        "select-string",
        "sls",
    }
)
_SPEC_LOCK_GIT_READONLY_SUBS = frozenset({"grep", "log", "diff", "show", "status"})
_SPEC_LOCK_ENV_ASSIGN_RE = re.compile(r"\A[A-Za-z_][A-Za-z0-9_]*\+?=")
_SPEC_LOCK_NON_CMD_RECORD_TYPES = frozenset(
    {"SYSTEM_MESSAGE", "USER_INPUT", "GENERIC", "TOOL_RESULT"}
)


def _split_shell_segments_simple(cmd: str) -> list[str]:
    segments: list[str] = []
    cur: list[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if in_single:
            cur.append(ch)
            if ch == "'":
                if i + 1 < n and cmd[i + 1] == "'":
                    cur.append("'")
                    i += 2
                    continue
                in_single = False
            i += 1
            continue
        if in_double:
            if ch in ("\\", "`") and i + 1 < n:
                cur.append(cmd[i : i + 2])
                i += 2
                continue
            cur.append(ch)
            if ch == '"':
                in_double = False
            i += 1
            continue
        if ch == "'":
            in_single = True
            cur.append(ch)
            i += 1
            continue
        if ch == '"':
            in_double = True
            cur.append(ch)
            i += 1
            continue
        if ch in (";", "\n"):
            seg = "".join(cur).strip()
            if seg:
                segments.append(seg)
            cur = []
            i += 1
            continue
        if ch in ("&", "|"):
            if i + 1 < n and cmd[i + 1] == ch:
                seg = "".join(cur).strip()
                if seg:
                    segments.append(seg)
                cur = []
                i += 2
                continue
            prev_is_redir = ch == "&" and i > 0 and cmd[i - 1] in (">", "<")
            next_is_redir = ch == "&" and i + 1 < n and cmd[i + 1] == ">"
            if not prev_is_redir and not next_is_redir:
                seg = "".join(cur).strip()
                if seg:
                    segments.append(seg)
                cur = []
                i += 1
                continue
        cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        segments.append(tail)
    return segments


def _normalize_spec_lock_verb(tok: str) -> str:
    s = tok.strip().strip('"').strip("'").lstrip("$(").rstrip(")").replace("`", "")
    s = s.replace("\\", "/")
    if re.match(r"^[A-Za-z]:", s):
        s = s[2:]
    base = s.rstrip("/").rsplit("/", 1)[-1].lower()
    for ext in (".exe", ".cmd", ".bat", ".com", ".ps1"):
        if base.endswith(ext) and len(base) > len(ext):
            base = base[: -len(ext)]
            break
    return base


def _is_pure_echo_or_search_segment(seg: str) -> bool:
    import shlex

    if "$(" in seg or "`" in seg:
        return False
    try:
        raw_tokens = shlex.split(seg, posix=False)
    except ValueError:
        raw_tokens = seg.split()
    tokens = [
        t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in ("'", '"') else t
        for t in raw_tokens
        if t.strip()
    ]
    idx = 0
    while idx < len(tokens):
        if _SPEC_LOCK_ENV_ASSIGN_RE.match(tokens[idx]):
            idx += 1
            continue
        if tokens[idx] in {"&", "command", "builtin", "nohup"}:
            idx += 1
            continue
        break
    if idx >= len(tokens):
        return True
    verb = _normalize_spec_lock_verb(tokens[idx])
    rest = tokens[idx + 1 :]
    if verb in _SPEC_LOCK_PURE_ECHO_OR_SEARCH_VERBS:
        if verb == "rg" and any(a.lower() == "--pre" or a.lower().startswith("--pre=") for a in rest):
            return False
        return True
    if verb == "git":
        g_idx = 0
        while g_idx < len(rest):
            gt = rest[g_idx]
            if gt == "--":
                sub = rest[g_idx + 1].lower() if g_idx + 1 < len(rest) else ""
                return sub in _SPEC_LOCK_GIT_READONLY_SUBS
            if gt in {
                "-C",
                "-c",
                "--git-dir",
                "--work-tree",
                "--namespace",
                "--super-prefix",
                "--config-env",
                "--exec-path",
            }:
                g_idx += 2
                continue
            if gt.startswith("-"):
                g_idx += 1
                continue
            return gt.lower() in _SPEC_LOCK_GIT_READONLY_SUBS
    return False


def _cmd_line_executes_spec_lock(cmd_line: str) -> bool:
    if not isinstance(cmd_line, str) or not cmd_line.strip():
        return False
    norm_full = re.sub(r"[\\/]+", "/", cmd_line).lower()
    if "validate_spec_lock.py" not in norm_full:
        return False
    for seg in _split_shell_segments_simple(cmd_line):
        seg_norm = re.sub(r"[\\/]+", "/", seg).lower()
        if "validate_spec_lock.py" not in seg_norm:
            continue
        if not _is_pure_echo_or_search_segment(seg):
            return True
    return False


def _extract_run_command_lines(obj: dict) -> list[str]:
    cmd_lines: list[str] = []

    def _collect_from_tool_call(tc: object) -> None:
        if not isinstance(tc, dict):
            return
        tname = str(tc.get("name") or tc.get("toolName") or "").strip().lower()
        if tname != "run_command":
            return
        targs = tc.get("args")
        if not isinstance(targs, dict):
            return
        for k, v in targs.items():
            if isinstance(k, str) and k.lower() in {"commandline", "command_line", "command"}:
                if isinstance(v, str) and v.strip():
                    cmd_lines.append(v)

    tool_calls = obj.get("tool_calls")
    if isinstance(tool_calls, list):
        for tc in tool_calls:
            _collect_from_tool_call(tc)

    if isinstance(obj.get("toolCall"), dict):
        _collect_from_tool_call(obj["toolCall"])

    if str(obj.get("name") or obj.get("toolName") or "").strip().lower() == "run_command":
        _collect_from_tool_call(obj)

    return cmd_lines


def _record_executes_spec_lock(obj: dict, norm_line: str) -> bool:
    if not isinstance(obj, dict) or "validate_spec_lock.py" not in norm_line:
        return False
    rec_type = str(obj.get("type", "")).strip().upper()
    if rec_type in _SPEC_LOCK_NON_CMD_RECORD_TYPES:
        return False
    if str(obj.get("source", "")).strip().upper() == "SYSTEM":
        return False
    for cmd_line in _extract_run_command_lines(obj):
        if _cmd_line_executes_spec_lock(cmd_line):
            return True
    return False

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
                        saw_spec_lock = False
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
        "Strictly Prohibited Tool: 'run_workflow' is permanently disabled and blocked by Terukirdo Protocol v6.1 safety policy.",
    )

def check_define_subagent_invocation(args: dict, payload: dict) -> tuple[str, str]:
    # Issue #1890 Post-Revert Shield (CLI v1.5.20): although the server-side 4.00x agentScript=true
    # surcharge was reverted on 2026-11-30, custom agents and define_subagent remain blocked (#1890)
    # to preserve 86.8% Turn-1 KV prefix cache sharing (6.4x lower uncached input tokens) and future anti-abuse immunity.
    return (
        "deny",
        "4x Custom-Agent Quota Tax Shield (#1890): Although the server-side 4.00x agentScript=true surcharge was reverted on 2026-11-30, 'define_subagent' remains prohibited under Terukirdo Protocol v6.1 to preserve 86.8% Turn-1 KV prefix cache sharing (6.4x lower uncached input tokens) and future anti-abuse immunity. Use invoke_subagent(TypeName='self', ...) with [TERUKIRDO_ROLE: <role>].",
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

def _has_verified_user_codex_slash(payload: dict) -> bool:
    if not isinstance(payload, dict):
        return False
    last_user_input = payload.get("lastUserInput")
    has_last_input = isinstance(last_user_input, str) and bool(last_user_input.strip())

    transcript_path = _resolve_transcript_path(payload)
    user_inputs: list[str] = []
    if transcript_path is not None and transcript_path.is_file():
        user_inputs = _parse_transcript_signals(transcript_path)["user_inputs"]
    has_tx_user_input = bool(user_inputs)

    has_verified_user_source = has_last_input or has_tx_user_input
    last_input_ok = (not has_last_input) or bool(
        CODEX_SLASH_TRIGGER_PATTERN.search(last_user_input)
    )
    tx_input_ok = (not has_tx_user_input) or bool(
        CODEX_SLASH_TRIGGER_PATTERN.search(user_inputs[-1])
    )

    if not has_last_input and not has_tx_user_input:
        root_tx = _resolve_root_transcript_path(payload)
        if root_tx is not None:
            root_user_inputs = _parse_transcript_signals(root_tx)["user_inputs"]
            if root_user_inputs:
                has_verified_user_source = True
                tx_input_ok = bool(
                    CODEX_SLASH_TRIGGER_PATTERN.search(root_user_inputs[-1])
                )

    return bool(has_verified_user_source and last_input_ok and tx_input_ok)

def _has_verified_user_hermes_slash(payload: dict) -> bool:
    if not isinstance(payload, dict):
        return False
    last_user_input = payload.get("lastUserInput")
    has_last_input = isinstance(last_user_input, str) and bool(last_user_input.strip())

    transcript_path = _resolve_transcript_path(payload)
    user_inputs: list[str] = []
    if transcript_path is not None and transcript_path.is_file():
        user_inputs = _parse_transcript_signals(transcript_path)["user_inputs"]
    has_tx_user_input = bool(user_inputs)

    has_verified_user_source = has_last_input or has_tx_user_input
    last_input_ok = (not has_last_input) or bool(
        HERMES_SLASH_TRIGGER_PATTERN.search(last_user_input)
    )
    tx_input_ok = (not has_tx_user_input) or bool(
        HERMES_SLASH_TRIGGER_PATTERN.search(user_inputs[-1])
    )

    if not has_last_input and not has_tx_user_input:
        root_tx = _resolve_root_transcript_path(payload)
        if root_tx is not None:
            root_user_inputs = _parse_transcript_signals(root_tx)["user_inputs"]
            if root_user_inputs:
                has_verified_user_source = True
                tx_input_ok = bool(
                    HERMES_SLASH_TRIGGER_PATTERN.search(root_user_inputs[-1])
                )

    return bool(has_verified_user_source and last_input_ok and tx_input_ok)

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
            "remains prohibited under Terukirdo Protocol v6.1 to preserve 86.8% Turn-1 KV prefix cache sharing (6.4x lower uncached input tokens) and future anti-abuse immunity. "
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

    raw_role_str = str(args.get("Role") or "").strip().lower()
    is_codex_operator = (
        explicit_role_id is None
        and implied_role is None
        and (
            "codex" in raw_role_str
            or bool(CODEX_OPERATOR_PROMPT_RE.search(prompt))
        )
    )
    if is_codex_operator:
        prompt_has_codex_slash = bool(CODEX_SLASH_TRIGGER_PATTERN.search(prompt))
        user_has_codex_slash = _has_verified_user_codex_slash(payload)
        if not (prompt_has_codex_slash and user_has_codex_slash):
            if prompt_has_codex_slash and not user_has_codex_slash:
                return (
                    "deny",
                    "Slash-Command-Only Policy Violation: Missing verified user input (/codex or /codex-worker); "
                    "prompt-only self-authorization of 'Helium Codex Operator' is blocked.",
                )
            return (
                "deny",
                "Slash-Command-Only Policy Violation: 'Helium Codex Operator' CANNOT be triggered via natural language conversation. "
                "It may ONLY be invoked when the user explicitly enters the '/codex' or '/codex-worker' slash command.",
            )

    is_hermes_operator = (
        explicit_role_id is None
        and implied_role is None
        and (
            bool(HERMES_OPERATOR_ROLE_RE.search(raw_role_str))
            or bool(HERMES_OPERATOR_PROMPT_RE.search(prompt))
        )
    )
    if is_hermes_operator:
        prompt_has_hermes_slash = bool(HERMES_SLASH_TRIGGER_PATTERN.search(prompt))
        user_has_hermes_slash = _has_verified_user_hermes_slash(payload)
        if not (prompt_has_hermes_slash and user_has_hermes_slash):
            if prompt_has_hermes_slash and not user_has_hermes_slash:
                return (
                    "deny",
                    "Slash-Command-Only Policy Violation: Missing verified user input (/hermes or /hermes-worker); "
                    "prompt-only self-authorization of 'Helium Hermes Operator' is blocked.",
                )
            return (
                "deny",
                "Slash-Command-Only Policy Violation: 'Helium Hermes Operator' CANNOT be triggered via natural language conversation. "
                "It may ONLY be invoked when the user explicitly enters the '/hermes' or '/hermes-worker' slash command.",
            )

    caller_role = _resolve_active_role(payload)
    if caller_role in LEAF_CANONICAL_ROLES:
        if not (
            type_name == "research"
            and explicit_role_id is None
            and implied_role is None
            and not is_codex_operator
            and not is_hermes_operator
        ):
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.6 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                f"Leaf role '{caller_role}' cannot spawn '{type_name}' or canonical/operator subagents.",
            )
    elif caller_role == "ralph-orchestrator":
        if explicit_role_id in ORCHESTRATOR_ROLES or implied_role in ORCHESTRATOR_ROLES or is_legion_commander:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.6 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                f"Role 'ralph-orchestrator' cannot recursively spawn orchestrator role '{explicit_role_id or implied_role or 'legion-commander'}'.",
            )
        if (type_name == "self" and explicit_role_id is None) or is_codex_operator or is_hermes_operator:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.6 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                "Role 'ralph-orchestrator' cannot spawn untagged 'self' or operator subagents.",
            )
        if type_name in {"browser", "image-generator"}:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.6 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                f"Role 'ralph-orchestrator' cannot spawn '{type_name}' subagents.",
            )
    elif caller_role == "legion-commander":
        if explicit_role_id == "legion-commander" or implied_role == "legion-commander" or is_legion_commander:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.6 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                "Role 'legion-commander' cannot recursively spawn 'legion-commander'.",
            )
        if (type_name == "self" and explicit_role_id is None) or is_codex_operator or is_hermes_operator:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.6 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                "Role 'legion-commander' cannot spawn untagged 'self' or operator subagents.",
            )
        if type_name in {"browser", "image-generator"}:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.6 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                f"Role 'legion-commander' cannot spawn '{type_name}' subagents.",
            )

    return "allow", ""
