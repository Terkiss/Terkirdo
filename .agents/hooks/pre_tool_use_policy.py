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
import stat
import subprocess
import urllib.parse
from pathlib import Path
from common import (
    BRAIN_APP_VARIANTS,
    HookPayloadError,
    VALID_PRE_TOOL_DECISIONS,
    load_input,
    load_input_strict,
    respond_pre_tool_decision,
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

_LAUNCHER_EXT_RE = r"(?:\.(?:exe|cmd|bat|com|ps1))?"

# Absolute Deny Command list
DENY_CMD_REGEX = [
    (rf"\brm{_LAUNCHER_EXT_RE}\s+-[^;\n]*(?:r[^;\n]*f|f[^;\n]*r)\s+/(?=$|\s|\*|\b)", "destructive root deletion (rm -rf /)"),
    (rf"\bterraform{_LAUNCHER_EXT_RE}\s+destroy\b", "destructive infrastructure destroy (terraform destroy)"),
    (rf"(?i)\bFormat-Volume{_LAUNCHER_EXT_RE}\b", "destructive disk formatting (Format-Volume)"),
    (rf"\bdotnet{_LAUNCHER_EXT_RE}\s+ef\s+database\s+drop\b", "destructive database drop (dotnet ef database drop)"),
    (rf"(?i)\bDrop-Database{_LAUNCHER_EXT_RE}\b", "destructive database drop (Drop-Database)"),
]

# Force Ask Command list
FORCE_ASK_CMD_REGEX = [
    (rf"\bterraform{_LAUNCHER_EXT_RE}\s+apply\b", "Terraform infrastructure mutation"),
    (rf"\bkubectl{_LAUNCHER_EXT_RE}\s+(apply|delete|rollout|scale)\b", "Kubernetes production-impacting operation"),
    (rf"\bfirebase{_LAUNCHER_EXT_RE}\s+deploy\b", "Firebase production deploy"),
    (rf"\bgcloud{_LAUNCHER_EXT_RE}\s+app\s+deploy\b", "Google Cloud production deploy"),
    (rf"\bfastlane{_LAUNCHER_EXT_RE}\s+(deliver|supply|pilot|deploy)\b", "Fastlane mobile release action"),
    (rf"\bdotnet{_LAUNCHER_EXT_RE}\s+ef\s+database\s+update\b", "EF Core database migration"),
    (rf"\b(npm|yarn|pnpm){_LAUNCHER_EXT_RE}\s+install\b", "package dependency installation"),
    (rf"\bpip3?{_LAUNCHER_EXT_RE}\s+install\b", "python package installation"),
    (rf"\b(flutter|dart){_LAUNCHER_EXT_RE}\s+pub\s+(add|get)\b", "Flutter/Dart package dependency action"),
]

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
HERMES_LOOPBACK_NETLOC_RE = re.compile(r"\A(127\.0\.0\.1|\[::1\]):([0-9]{1,5})\Z")
HERMES_SECRET_READ_VERBS = frozenset(
    {
        "cat",
        "type",
        "get-content",
        "gc",
        "more",
        "less",
        "head",
        "tail",
        "select-string",
        "sls",
        "grep",
        "egrep",
        "fgrep",
        "rg",
        "ripgrep",
        "findstr",
        "copy",
        "copy-item",
        "cp",
        "cpi",
        "ci",
        "xcopy",
        "robocopy",
        "certutil",
        "strings",
        "base64",
        "xxd",
        "hexdump",
        "od",
        "format-hex",
        "fhx",
        "move",
        "move-item",
        "mv",
        "mi",
    }
)
HERMES_SEARCH_VERBS = frozenset(
    {"select-string", "sls", "grep", "egrep", "fgrep", "rg", "ripgrep", "findstr"}
)
HERMES_SECRET_TARGET_RE = re.compile(
    r"(?:"
    r"hermes_secret_port"
    r"|(?:^|[/~:$%])\.hermes(?:/|$)"
    r"|(?:appdata/local|%localappdata%|\$env:localappdata|\$\{env:localappdata\})/hermes(?:/|$)"
    r"|(?:^|[/~:$%])hermes(?:-agent)?(?:/[^/\s]+)*/(?:\.env(?:\.[a-z0-9_-]+|\*)?|auth\.json\*?|config\.ya?ml\*?)(?:$|[:?#\s'\"])"
    r")",
    re.IGNORECASE,
)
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

MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5

ORCHESTRATOR_ROLES = frozenset({"legion-commander", "ralph-orchestrator"})

LEAF_CANONICAL_ROLES = frozenset(CANONICAL_ROLE_MODELS) - ORCHESTRATOR_ROLES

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
    r"|\b(?:shutil|tempfile|subprocess|urllib|socket|requests|httpx|aiohttp|ctypes|importlib|builtins|runpy)\b"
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
VCS_INTERNAL_NAMES = frozenset({".git", ".jj", ".hg", ".svn"})
VCS_SHORTNAME_RE = re.compile(r"^(?:git|jj|hg|svn)~\d+$", re.IGNORECASE)
GIT_SHORTNAME_RE = re.compile(r"^git~\d+$", re.IGNORECASE)
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")
ENV_BUILTIN_BASH_FUNC_RE = re.compile(r"^BASH_FUNC_[^=/\\]+=", re.IGNORECASE)
CONTROL_PLANE_ENV_NAMES = frozenset({"ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_CSRF_TOKEN"})
EXEC_HIJACK_ENV_PREFIXES = frozenset(
    {
        "LD_",
        "DYLD_",
        "GIT_CONFIG",
        "GIT_SSH",
        "GIT_TRACE",
        "BASH_FUNC_",
        "NPM_CONFIG_",
        "COR_PROFILER",
        "CORECLR_PROFILER",
        "HERMES_",
    }
)
EXEC_HIJACK_ENV_NAMES = frozenset(
    {
        "PATH",
        "PATHEXT",
        "HOME",
        "USERPROFILE",
        "XDG_CONFIG_HOME",
        "COMSPEC",
        "PSMODULEPATH",
        "BASH_ENV",
        "ENV",
        "PROMPT_COMMAND",
        "SHELLOPTS",
        "BASHOPTS",
        "PS4",
        "CDPATH",
        "ZDOTDIR",
        "GLOBIGNORE",
        "GIT_EXTERNAL_DIFF",
        "GIT_ASKPASS",
        "SSH_ASKPASS",
        "GIT_EXEC_PATH",
        "GIT_PAGER",
        "PAGER",
        "GIT_EDITOR",
        "GIT_SEQUENCE_EDITOR",
        "EDITOR",
        "VISUAL",
        "GIT_TEMPLATE_DIR",
        "GIT_PROXY_COMMAND",
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "JJ_CONFIG",
        "JJ_EDITOR",
        "NODE_OPTIONS",
        "NODE_PATH",
        "NODE_REPL_EXTERNAL_MODULE",
        "PYTHONPATH",
        "PYTHONSTARTUP",
        "PYTHONHOME",
        "PYTHONINSPECT",
        "PYTHONUSERBASE",
        "PYTHONBREAKPOINT",
        "PYTHONWARNINGS",
        "BROWSER",
        "PERL5OPT",
        "PERL5LIB",
        "PERL5DB",
        "RUBYOPT",
        "RUBYLIB",
        "JAVA_TOOL_OPTIONS",
        "JDK_JAVA_OPTIONS",
        "_JAVA_OPTIONS",
        "DOTNET_STARTUP_HOOKS",
        "COR_ENABLE_PROFILING",
        "CORECLR_ENABLE_PROFILING",
        "COMPLUS_ENABLEPROFILING",
        "OPENSSL_CONF",
        "OPENSSL_ENGINES",
        "OPENSSL_MODULES",
        "GCONV_PATH",
        "HOSTALIASES",
        "LESSOPEN",
        "LESSCLOSE",
        "HGMERGE",
        "HGEDITOR",
        "HGRCPATH",
        "CHGHG",
        "P4MERGE",
        "P4EDITOR",
        "P4PAGER",
        "P4CONFIG",
        "P4DIFF",
        "PYTHONEXECUTABLE",
        "RUNFILES_DIR",
        "RUNFILES_MANIFEST_FILE",
        "JAVABIN",
        "JVM_FLAGS",
        "CURL_HOME",
    }
)
AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES = frozenset({"HG", "DIFF", "MERGE", "PWD"})
AGY_FORCE_ASK_FLAGS = frozenset(
    {
        "--hub",
        "--hub-port",
        "--server",
        "--remote-control",
        "--remote-agent",
        "--dangerously-skip-permissions",
        "--settings",
    }
)
AGY_TWO_ARG_FLAGS = frozenset(
    {
        "--add-dir",
        "--agent",
        "--approval-mode",
        "--conversation",
        "--effort",
        "--hub-port",
        "--input-format",
        "--json-schema",
        "--log-file",
        "--mode",
        "--model",
        "-m",
        "--output-format",
        "--print",
        "-p",
        "--print-timeout",
        "--project",
        "--prompt",
        "--prompt-interactive",
        "-i",
        "--resume",
        "-r",
        "--settings",
    }
)
AGY_RO_ALLOWED_FLAGS = frozenset(
    {
        "--json",
        "--strict",
        "--status",
        "--no-server",
        "-h",
        "--help",
        "-v",
        "-V",
        "--version",
    }
)
PS_ENV_ASSIGN_MASKED_RE = re.compile(
    r"(?<![A-Za-z0-9_`])\$(?:env:([A-Za-z_][A-Za-z0-9_]*)|\{\s*env:([A-Za-z_][A-Za-z0-9_]*)\s*\})\s*\+?=(?!=)",
    re.IGNORECASE,
)
PS_VAR_ASSIGN_SEG_RE = re.compile(
    r"^\s*\$(?:[A-Za-z_][A-Za-z0-9_:]*|\{[^{}$\r\n]+\})\s*\+?=(?!=)",
    re.IGNORECASE,
)
PS_PURE_SCALAR_RHS_MASKED_RE = re.compile(
    r"^(?:'_*'|\"_*\"|[+-]?\d+(?:\.\d+)?|\$(?:true|false|null|(?:env:)?[A-Za-z_][A-Za-z0-9_]*)|\$\{(?:env:)?[A-Za-z_][A-Za-z0-9_]*\})$",
    re.IGNORECASE,
)
DOTNET_SET_ENV_MASKED_RE = re.compile(
    r"\[(?:System\.)?Environment\]::SetEnvironmentVariable\s*\(",
    re.IGNORECASE,
)
PS_ENV_PATH_RE = re.compile(r"^env:[/\\]?([A-Za-z_][A-Za-z0-9_]*)$", re.IGNORECASE)
PS_REGISTRY_PROVIDER_RE = re.compile(
    r"^(?:(?:[A-Za-z0-9_.]+[/\\])?Registry::|(?:HKLM|HKCU|HKCR|HKU|HKCC):)",
    re.IGNORECASE,
)
PS_FILESYSTEM_PREFIX_RE = re.compile(
    r"^(?:Microsoft\.PowerShell\.Core[/\\])?FileSystem::",
    re.IGNORECASE,
)
_KNOWN_SIGNAL_NAMES = frozenset(
    {
        "PIPE",
        "INT",
        "TERM",
        "HUP",
        "QUIT",
        "ALRM",
        "USR1",
        "USR2",
        "CHLD",
        "CONT",
        "STOP",
        "TSTP",
        "TTIN",
        "TTOU",
        "ALL",
    }
)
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
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.4 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                f"Leaf role '{caller_role}' cannot spawn '{type_name}' or canonical/operator subagents.",
            )
    elif caller_role == "ralph-orchestrator":
        if explicit_role_id in ORCHESTRATOR_ROLES or implied_role in ORCHESTRATOR_ROLES or is_legion_commander:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.4 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                f"Role 'ralph-orchestrator' cannot recursively spawn orchestrator role '{explicit_role_id or implied_role or 'legion-commander'}'.",
            )
        if (type_name == "self" and explicit_role_id is None) or is_codex_operator or is_hermes_operator:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.4 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                "Role 'ralph-orchestrator' cannot spawn untagged 'self' or operator subagents.",
            )
        if type_name in {"browser", "image-generator"}:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.4 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                f"Role 'ralph-orchestrator' cannot spawn '{type_name}' subagents.",
            )
    elif caller_role == "legion-commander":
        if explicit_role_id == "legion-commander" or implied_role == "legion-commander" or is_legion_commander:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.4 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                "Role 'legion-commander' cannot recursively spawn 'legion-commander'.",
            )
        if (type_name == "self" and explicit_role_id is None) or is_codex_operator or is_hermes_operator:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.4 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                "Role 'legion-commander' cannot spawn untagged 'self' or operator subagents.",
            )
        if type_name in {"browser", "image-generator"}:
            return (
                "deny",
                f"Subagent Nesting & Role-Hierarchy Violation (CLI v1.6.4 max depth {MAX_LOCAL_SUBAGENT_NESTING_DEPTH}): "
                f"Role 'legion-commander' cannot spawn '{type_name}' subagents.",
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
            prev_is_ps_assign = bool(seg_str) and bool(PS_VAR_ASSIGN_SEG_RE.fullmatch(seg_str))
            if not prev_is_redir and not next_is_redir and not prev_is_ps_assign and seg_str:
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


def _extract_cmd_token_basename(token: str) -> str:
    norm = token.replace("\\", "/")
    if re.match(r"^[A-Za-z]:", norm):
        norm = norm[2:]
    norm_stripped = norm.rstrip("/")
    if not norm_stripped:
        return ""
    return norm_stripped.rsplit("/", 1)[-1]


def _normalize_cmd_verb(token: str, posix_escape: bool = False) -> str:
    stripped = token.lstrip("$(").rstrip(")").replace("`", "")
    if (
        posix_escape
        and "\\" in stripped
        and not re.match(r"^[A-Za-z]:", stripped)
        and not stripped.startswith(("\\\\", "\\??\\", "//?/", "//./", "/??/"))
    ):
        stripped = re.sub(r"\\(.)", r"\1", stripped)
    base = _extract_cmd_token_basename(stripped).lower()
    for ext in (".exe", ".cmd", ".bat", ".com", ".ps1"):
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


def _extract_xargs_command_with_index(rest: list[str]) -> tuple[list[str], int]:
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
            return rest[idx + 1 :], idx + 1
        if tok in two_arg_opts:
            idx += 2
            continue
        if tok.startswith("--"):
            idx += 1
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        return rest[idx:], idx
    return [], len(rest)


def _extract_xargs_command(rest: list[str]) -> list[str]:
    return _extract_xargs_command_with_index(rest)[0]


def _extract_positional_cli_subcommands(
    rest: list[str], two_arg_flags: set[str]
) -> list[str]:
    pos: list[str] = []
    idx = 0
    two_arg_low = {f.lower() for f in two_arg_flags}
    while idx < len(rest):
        tok = rest[idx]
        low = tok.lower()
        if tok == "--":
            pos.extend(t.lower() for t in rest[idx + 1 :])
            break
        if low in two_arg_low:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        pos.append(low)
        idx += 1
    return pos


def _is_codex_package_spec(spec: str) -> bool:
    s = spec.strip().strip('"').strip("'").lower()
    return (
        s == "codex"
        or s.startswith("codex@")
        or s == "@openai/codex"
        or s.startswith("@openai/codex@")
    )


def _is_safe_codex_info_only_args(args_list: list[str]) -> bool:
    return bool(args_list) and all(
        a in {"--version", "-V", "-v", "--help", "-h"} for a in args_list
    )


def _is_codex_worker_script_token(tok: str) -> bool:
    norm = tok.strip().strip('"').strip("'").replace("\\", "/")
    return os.path.basename(norm).lower() in {"codex_worker.py", "codex_worker"}


def _is_hermes_package_spec(spec: str) -> bool:
    s = spec.strip().strip('"').strip("'").lower()
    return (
        s in {"hermes-agent", "nous-hermes-agent", "hermes-acp"}
        or s.startswith(("hermes-agent@", "hermes-agent[", "hermes-agent==", "nous-hermes-agent@"))
        or "nousresearch/hermes-agent" in s
    )


def _is_hermes_worker_script_token(tok: str) -> bool:
    norm = tok.strip().strip('"').strip("'").replace("\\", "/")
    return os.path.basename(norm).lower() in {"hermes_worker.py", "hermes_worker"}


def _is_raw_hermes_agent_script_token(tok: str) -> bool:
    norm = tok.strip().strip('"').strip("'").replace("\\", "/").lower()
    base = os.path.basename(norm)
    if base in {"hermes", "hermes.py", "hermes-agent", "hermes-acp"}:
        return True
    if ("hermes-agent/" in norm or "hermes_cli/" in norm) and base in {
        "cli.py",
        "run_agent.py",
        "batch_runner.py",
        "main.py",
        "gateway_chat.py",
    }:
        return True
    return False


def _is_raw_hermes_python_module(mod_name: str) -> bool:
    m = mod_name.strip().lower()
    return (
        m in {"hermes_cli", "agent.legacy_cli", "hermes_agent", "acp_adapter"}
        or m.startswith(("hermes_cli.", "hermes_agent.", "acp_adapter."))
    )


def _targets_hermes_secret_file(raw_tok: str) -> bool:
    if not isinstance(raw_tok, str) or not raw_tok.strip():
        return False
    s = raw_tok.strip().strip('"').strip("'")
    if s.startswith("<"):
        s = s.lstrip("<").strip().strip('"').strip("'")
    s_low = s.lower()
    for opt_pref in (
        "-path:",
        "-literalpath:",
        "-lp:",
        "--file=",
        "--path=",
        "--input=",
    ):
        if s_low.startswith(opt_pref):
            s = s[len(opt_pref) :].strip().strip('"').strip("'")
            break
    try:
        s_unq = urllib.parse.unquote(s)
    except Exception:
        s_unq = s
    norm = re.sub(r"[/\\]+", "/", s_unq).lower()
    return bool(HERMES_SECRET_TARGET_RE.search(norm))


def _inline_python_targets_hermes_secret(inline_py: str) -> bool:
    if not isinstance(inline_py, str) or not inline_py.strip():
        return False
    if _targets_hermes_secret_file(inline_py):
        return True
    has_secret_leaf = bool(
        re.search(
            r"""['"](?:\.env(?:\.[A-Za-z0-9_.-]+)?|auth\.json|config\.yaml|hermes_secret_port)['"]""",
            inline_py,
            re.IGNORECASE,
        )
    )
    if has_secret_leaf and (
        re.search(r"""['"][^'"]*\.hermes['"]""", inline_py, re.IGNORECASE)
        or (
            re.search(r"""['"][^'"]*[/\\]?hermes['"]""", inline_py, re.IGNORECASE)
            and re.search(r"""['"](?:AppData|Local|\.config)['"]""", inline_py, re.IGNORECASE)
        )
    ):
        return True
    return False


def _inline_python_imports_or_executes_worker_bridge(
    inline_py: str,
    target_workers: tuple[str, ...] = ("hermes_worker", "codex_worker"),
) -> str | None:
    if not isinstance(inline_py, str) or not inline_py.strip():
        return None
    has_dyn_loader = bool(
        re.search(r"\b(?:runpy|run_path|run_module|import_module|__import__)\b", inline_py)
    )
    for w_name in target_workers:
        if re.search(rf"\bfrom\s+[A-Za-z0-9_.]*\b{w_name}\s+import\b", inline_py):
            return w_name
        if re.search(rf"\bimport\s+[^\n;#'\"]*\b{w_name}\b", inline_py):
            return w_name
        if has_dyn_loader and re.search(rf"\b{w_name}\b", inline_py):
            return w_name
        if re.search(
            rf"\b{w_name}\b[\s\S]*\b(?:main|run_hermes_worker|execute_hermes_process|run_codex_worker|execute_codex_process)\s*\(",
            inline_py,
        ):
            return w_name
    return None


def _check_hermes_secret_read_tokens(verb: str, rest: list[str]) -> tuple[str, str]:
    for idx_r, rtok in enumerate(rest):
        if rtok in {"<", "0<"}:
            if idx_r + 1 < len(rest) and _targets_hermes_secret_file(rest[idx_r + 1]):
                return (
                    "deny",
                    "Zero-Secret-Leakage Policy Violation: Reading Hermes credential/configuration files (.hermes/.env, auth.json, config.yaml, hermes_secret_port) is strictly prohibited.",
                )
        elif rtok.startswith(("<", "0<")) and len(rtok) > 1 and _targets_hermes_secret_file(rtok.lstrip("0<")):
            return (
                "deny",
                "Zero-Secret-Leakage Policy Violation: Reading Hermes credential/configuration files (.hermes/.env, auth.json, config.yaml, hermes_secret_port) is strictly prohibited.",
            )

    if verb not in HERMES_SECRET_READ_VERBS:
        return "allow", ""

    if verb in HERMES_SEARCH_VERBS:
        candidate_paths: list[str] = []
        positional: list[str] = []
        saw_explicit_pattern = False
        i = 0
        after_dd = False
        while i < len(rest):
            t = rest[i]
            tl = t.lower()
            if not after_dd and t == "--":
                after_dd = True
                i += 1
                continue
            if not after_dd:
                if tl in {"-e", "--regexp", "-pattern", "-SimpleMatch".lower()} and tl != "-simplematch":
                    saw_explicit_pattern = True
                    i += 2
                    continue
                if tl.startswith(("--regexp=", "-pattern:")):
                    saw_explicit_pattern = True
                    i += 1
                    continue
                if tl in {"-f", "--file", "-path", "-literalpath", "-lp"}:
                    if i + 1 < len(rest):
                        candidate_paths.append(rest[i + 1])
                    i += 2
                    continue
                if tl.startswith(("--file=", "-path:", "-literalpath:", "-lp:")):
                    candidate_paths.append(t)
                    i += 1
                    continue
                if tl in {
                    "-g",
                    "--glob",
                    "-t",
                    "--type",
                    "-m",
                    "--max-count",
                    "-A",
                    "-B",
                    "-C",
                    "--context",
                    "-context",
                    "-encoding",
                    "-exclude",
                    "-include",
                    "-filter",
                }:
                    i += 2
                    continue
                if t.startswith("-"):
                    i += 1
                    continue
            positional.append(t)
            i += 1

        if verb in {"select-string", "sls"}:
            # In PowerShell Select-String, positional[0] is -Pattern unless -Pattern was passed,
            # EXCEPT when positional[0] itself looks like a path targeting .hermes secrets.
            for p_arg in positional:
                if _targets_hermes_secret_file(p_arg):
                    candidate_paths.append(p_arg)
        else:
            file_pos = positional if saw_explicit_pattern else positional[1:]
            candidate_paths.extend(file_pos)

        for cp_tok in candidate_paths:
            if _targets_hermes_secret_file(cp_tok):
                return (
                    "deny",
                    f"Zero-Secret-Leakage Policy Violation: Searching or reading Hermes credential/configuration file '{cp_tok}' via '{verb}' is strictly prohibited.",
                )
        return "allow", ""

    for rtok in rest:
        if rtok.startswith("-") and not rtok.lower().startswith(("-path:", "-literalpath:", "-lp:", "--file=")):
            continue
        if _targets_hermes_secret_file(rtok):
            return (
                "deny",
                f"Zero-Secret-Leakage Policy Violation: Reading or copying Hermes credential/configuration file '{rtok}' via '{verb}' is strictly prohibited.",
            )
    return "allow", ""


def _is_valid_hermes_loopback_base_url(raw_url: str) -> bool:
    if not isinstance(raw_url, str) or not raw_url:
        return False
    if (
        "\\" in raw_url
        or "%" in raw_url
        or "@" in raw_url
        or "?" in raw_url
        or "#" in raw_url
        or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in raw_url)
    ):
        return False
    if not raw_url.startswith("http://"):
        return False
    try:
        parsed = urllib.parse.urlsplit(raw_url)
    except ValueError:
        return False
    if (
        parsed.scheme != "http"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        return False
    m_netloc = HERMES_LOOPBACK_NETLOC_RE.fullmatch(parsed.netloc)
    if m_netloc is None or parsed.hostname not in {"127.0.0.1", "::1"}:
        return False
    port_num = int(m_netloc.group(2))
    if port_num < 1 or port_num > 65535 or parsed.port != port_num:
        return False
    raw_path = parsed.path or ""
    if raw_path and (not raw_path.startswith("/") or "//" in raw_path or ".." in raw_path.split("/")):
        return False
    return True


def _extract_hermes_worker_positional_subcommand(
    args_list: list[str],
) -> tuple[str | None, list[str], bool, str | None]:
    two_arg_global = {
        "--cwd",
        "--hermes-bin",
        "--store-dir",
        "--timeout",
        "--idle-timeout",
        "--max-turns",
        "--preset",
        "--provider",
        "--model",
        "-m",
        "--base-url",
        "--reasoning",
        "--profile",
    }
    eq_global_prefixes = (
        "--cwd=",
        "--hermes-bin=",
        "--store-dir=",
        "--timeout=",
        "--idle-timeout=",
        "--max-turns=",
        "--preset=",
        "--provider=",
        "--model=",
        "-m=",
        "--base-url=",
        "--reasoning=",
        "--profile=",
    )
    idx = 0
    saw_help = False
    while idx < len(args_list):
        tok = args_list[idx]
        low = tok.lower()
        if tok in {"-h", "--help"}:
            saw_help = True
            idx += 1
            continue
        if low in two_arg_global:
            idx += 2
            continue
        if low.startswith(eq_global_prefixes):
            idx += 1
            continue
        if tok.startswith("-"):
            return None, [], saw_help, tok
        return low, args_list[idx + 1 :], saw_help, None
    return None, [], saw_help, None


def _has_forbidden_hermes_worker_flag(args_list: list[str]) -> str | None:
    forbidden_flags = {
        "--no-restore-cwd",
        "--run-budget",
        "--tui",
        "--worktree",
        "-w",
        "--skills",
        "--yolo",
        "--dangerously-bypass-approvals-and-sandbox",
        "--dangerously-bypass-hook-trust",
        "--approve-for-me",
        "--full-auto",
        "--subagents",
        "--image",
        "--compact",
    }
    allowed_toolsets = {"file", "terminal"}
    pos_subcmd, _, _, _ = _extract_hermes_worker_positional_subcommand(args_list)
    saw_read_only_mode = pos_subcmd in {"preflight", "review"}
    explicit_sandbox: str | None = None

    for idx_s, stok in enumerate(args_list):
        slow = stok.lower()
        if stok in {"-s", "--sandbox"} and idx_s + 1 < len(args_list):
            explicit_sandbox = args_list[idx_s + 1].strip().lower()
        elif slow.startswith("--sandbox="):
            explicit_sandbox = slow.split("=", 1)[1].strip()
        elif stok.startswith("-s") and not stok.startswith("--") and len(stok) > 2:
            explicit_sandbox = stok[2:].lstrip("=").strip().lower()

    idx = 0
    n = len(args_list)
    while idx < n:
        tok = args_list[idx]
        low = tok.lower()
        flag_head = low.split("=", 1)[0]
        if flag_head in forbidden_flags:
            return tok
        if (
            low == "danger-full-access"
            or low.endswith("=danger-full-access")
            or low == "-sdanger-full-access"
        ):
            return tok
        if flag_head == "--base-url":
            if "=" in tok:
                bval = tok.split("=", 1)[1]
            else:
                bval = args_list[idx + 1] if idx + 1 < n else ""
            if not _is_valid_hermes_loopback_base_url(bval):
                return f"{tok} {bval}".strip() if "=" not in tok else tok
        if flag_head in {"-t", "--toolsets"} or (
            tok.startswith("-t") and not tok.startswith("--") and len(tok) > 2
        ):
            if "=" in tok and flag_head in {"-t", "--toolsets"}:
                tval = tok.split("=", 1)[1]
            elif tok.startswith("-t") and not tok.startswith("--") and len(tok) > 2:
                tval = tok[2:].lstrip("=")
            else:
                tval = args_list[idx + 1] if idx + 1 < n else ""
            items = [p.strip().lower() for p in tval.split(",") if p.strip()]
            if any(it not in allowed_toolsets for it in items):
                return f"{tok} {tval}".strip() if "=" not in tok else tok
            if items and (saw_read_only_mode or explicit_sandbox == "read-only"):
                return f"{tok} {tval}".strip() if "=" not in tok else tok
        idx += 1
    return None


def _check_readonly_hermes_worker_args(
    script_args: list[str], active_role: str
) -> tuple[str, str]:
    if not script_args:
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke 'hermes_worker.py' without an explicit read-only subcommand.",
        )

    bad_flag = _has_forbidden_hermes_worker_flag(script_args)
    if bad_flag is not None:
        return (
            "deny",
            f"Forbidden Hermes bypass/toolset/SSRF flag '{bad_flag}' on hermes_worker.py is strictly denied.",
        )

    if all(a in {"-h", "--help"} for a in script_args):
        return "allow", ""

    for idx_t, tok in enumerate(script_args):
        low = tok.lower()
        if (
            low == "workspace-write"
            or low.endswith("=workspace-write")
            or low == "-sworkspace-write"
        ):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run 'hermes_worker.py' with 'workspace-write' sandbox.",
            )
        if low == "--allowed-file" or low.startswith("--allowed-file="):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '--allowed-file' to 'hermes_worker.py'.",
            )
        if low == "--profile" or low.startswith("--profile="):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '--profile' to 'hermes_worker.py'.",
            )
        if low in {"-t", "--toolsets"}:
            tval = script_args[idx_t + 1].strip() if idx_t + 1 < len(script_args) else ""
            if tval:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot enable non-empty toolsets '{tval}' on 'hermes_worker.py'.",
                )
        if low.startswith("--toolsets=") and low.split("=", 1)[1].strip():
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot enable non-empty toolsets on 'hermes_worker.py'.",
            )

    subcmd, sub_tail, saw_help, bad_global_opt = _extract_hermes_worker_positional_subcommand(
        script_args
    )
    if bad_global_opt is not None:
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass unsupported global option '{bad_global_opt}' to 'hermes_worker.py'.",
        )

    if subcmd is None:
        if saw_help:
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires an allowlisted read-only 'hermes_worker.py' subcommand.",
        )

    if subcmd in {"preflight", "review"}:
        return "allow", ""

    if subcmd in {"exec", "resume"}:
        if sub_tail and all(a in {"-h", "--help"} for a in sub_tail):
            return "allow", ""
        saw_explicit_readonly = False
        s_idx = 0
        while s_idx < len(sub_tail):
            stok = sub_tail[s_idx]
            slow = stok.lower()
            if stok in {"-s", "--sandbox"}:
                sval = sub_tail[s_idx + 1].strip().lower() if s_idx + 1 < len(sub_tail) else ""
                if sval != "read-only":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires '--sandbox read-only' on 'hermes_worker.py {subcmd}'.",
                    )
                saw_explicit_readonly = True
                s_idx += 2
                continue
            if slow.startswith("--sandbox="):
                sval = slow.split("=", 1)[1].strip()
                if sval != "read-only":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires '--sandbox=read-only' on 'hermes_worker.py {subcmd}'.",
                    )
                saw_explicit_readonly = True
                s_idx += 1
                continue
            if stok.startswith("-s") and not stok.startswith("--") and len(stok) > 2:
                sval = stok[2:].lstrip("=").strip().lower()
                if sval != "read-only":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires '-s read-only' on 'hermes_worker.py {subcmd}'.",
                    )
                saw_explicit_readonly = True
                s_idx += 1
                continue
            s_idx += 1

        if not saw_explicit_readonly:
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' must explicitly specify '--sandbox read-only' / '-s read-only' on 'hermes_worker.py {subcmd}'.",
            )
        return "allow", ""

    return (
        "deny",
        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute 'hermes_worker.py {subcmd}'.",
    )


def _format_inner_tokens_command(inner_tokens: list[str]) -> str:
    parts: list[str] = []
    for t in inner_tokens:
        if not t:
            parts.append('""')
        elif any(c.isspace() or c in ";|&<>()" for c in t):
            if '"' not in t:
                parts.append(f'"{t}"')
            elif "'" not in t:
                parts.append(f"'{t}'")
            else:
                parts.append(t)
        else:
            parts.append(t)
    return " ".join(parts)


def _extract_js_runner_call_strings(verb: str, rest: list[str]) -> list[str]:
    calls: list[str] = []
    if verb in {"npx", "bunx"}:
        inspect_c_short = True
    elif verb in {"npm", "yarn", "pnpm", "bun"}:
        pos = _extract_positional_cli_subcommands(
            rest,
            {
                "-c",
                "--call",
                "--prefix",
                "--cwd",
                "--dir",
                "--loglevel",
                "--userconfig",
                "--globalconfig",
                "--cache",
                "--registry",
                "-w",
                "--workspace",
                "--package",
                "-p",
            },
        )
        inspect_c_short = bool(pos and pos[0] in {"exec", "dlx", "x"})
    else:
        return calls

    idx = 0
    while idx < len(rest):
        rt = rest[idx]
        rl = rt.lower()
        if rt == "--":
            break
        if rl == "--call" or (inspect_c_short and rl == "-c"):
            if idx + 1 < len(rest):
                calls.append(rest[idx + 1])
            idx += 2
            continue
        if rl.startswith("--call="):
            calls.append(rt.split("=", 1)[1])
            idx += 1
            continue
        if (
            inspect_c_short
            and rt.startswith("-c")
            and not rt.startswith("--")
            and len(rt) > 2
        ):
            calls.append(rt[2:].lstrip("="))
            idx += 1
            continue
        idx += 1
    return calls


def _extract_py_runner_inner(
    verb: str, rest: list[str]
) -> tuple[str, list[str], bool] | None:
    uv_pkg_two_arg = {
        "--from",
        "-w",
        "--with",
        "--with-editable",
        "--with-requirements",
        "-c",
        "--constraints",
        "-b",
        "--build-constraints",
        "--overrides",
        "-i",
        "--index",
        "--default-index",
        "--index-url",
        "--extra-index-url",
        "-f",
        "--find-links",
        "--upgrade-package",
        "-P",
        "--reinstall-package",
        "--index-strategy",
        "--keyring-provider",
        "--resolution",
        "--prerelease",
        "--fork-strategy",
        "--exclude-newer",
        "--link-mode",
        "-p",
        "--python",
        "--python-platform",
        "--python-preference",
        "--directory",
        "--project",
        "--config-file",
        "--cache-dir",
        "--color",
        "--env-file",
        "--group",
        "--only-group",
        "--extra",
        "--package",
        "--allow-insecure-host",
    }

    def _scan_pkg_runner_args(args_slice: list[str]) -> tuple[list[str], bool]:
        saw_codex = False
        i = 0
        while i < len(args_slice):
            t = args_slice[i]
            tl = t.lower()
            if t == "--":
                return args_slice[i + 1 :], saw_codex
            if tl in {"--from", "--spec", "-w", "--with"}:
                val = args_slice[i + 1] if i + 1 < len(args_slice) else ""
                if _is_codex_package_spec(val) or _is_hermes_package_spec(val):
                    saw_codex = True
                i += 2
                continue
            if tl.startswith(("--from=", "--spec=", "--with=")):
                val = t.split("=", 1)[1]
                if _is_codex_package_spec(val) or _is_hermes_package_spec(val):
                    saw_codex = True
                i += 1
                continue
            if tl in uv_pkg_two_arg or tl in {"--pip-args"}:
                i += 2
                continue
            if t.startswith("-"):
                i += 1
                continue
            return args_slice[i:], saw_codex
        return [], saw_codex

    if verb == "uvx":
        inner, saw_c = _scan_pkg_runner_args(rest)
        return ("pkg_exec", inner, saw_c)

    if verb == "uv":
        uv_global_two_arg = {
            "--directory",
            "--project",
            "--config-file",
            "--cache-dir",
            "--python-preference",
            "--color",
            "--allow-insecure-host",
        }
        i = 0
        sub = ""
        sub_tail: list[str] = []
        while i < len(rest):
            t = rest[i]
            tl = t.lower()
            if t == "--":
                break
            if tl in uv_global_two_arg:
                i += 2
                continue
            if t.startswith("-"):
                i += 1
                continue
            sub = tl
            sub_tail = rest[i + 1 :]
            break
        if sub == "tool":
            j = 0
            while j < len(sub_tail):
                tt = sub_tail[j]
                ttl = tt.lower()
                if ttl in uv_global_two_arg:
                    j += 2
                    continue
                if tt.startswith("-"):
                    j += 1
                    continue
                if ttl == "run":
                    inner, saw_c = _scan_pkg_runner_args(sub_tail[j + 1 :])
                    return ("pkg_exec", inner, saw_c)
                break
            return ("other", sub_tail, False)
        if sub == "run":
            saw_c = False
            k = 0
            while k < len(sub_tail):
                rt = sub_tail[k]
                rtl = rt.lower()
                if rt == "--":
                    return ("cmd_exec", sub_tail[k + 1 :], saw_c)
                if rt == "-m" or rtl == "--module":
                    mod_name = sub_tail[k + 1] if k + 1 < len(sub_tail) else ""
                    mod_rest = sub_tail[k + 2 :] if k + 1 < len(sub_tail) else []
                    return ("cmd_exec", ["python", "-m", mod_name, *mod_rest], saw_c)
                if rtl.startswith("--module="):
                    mod_name = rt.split("=", 1)[1]
                    return ("cmd_exec", ["python", "-m", mod_name, *sub_tail[k + 1 :]], saw_c)
                if rt == "-s" or rtl in {"--script", "--gui-script"}:
                    scr = sub_tail[k + 1] if k + 1 < len(sub_tail) else ""
                    scr_rest = sub_tail[k + 2 :] if k + 1 < len(sub_tail) else []
                    return ("cmd_exec", ["python", scr, *scr_rest], saw_c)
                if rtl.startswith(("--script=", "--gui-script=")):
                    scr = rt.split("=", 1)[1]
                    return ("cmd_exec", ["python", scr, *sub_tail[k + 1 :]], saw_c)
                if rtl in {"-w", "--with"}:
                    val = sub_tail[k + 1] if k + 1 < len(sub_tail) else ""
                    if _is_codex_package_spec(val) or _is_hermes_package_spec(val):
                        saw_c = True
                    k += 2
                    continue
                if rtl.startswith("--with="):
                    val_eq = rt.split("=", 1)[1]
                    if _is_codex_package_spec(val_eq) or _is_hermes_package_spec(val_eq):
                        saw_c = True
                    k += 1
                    continue
                if rtl in uv_pkg_two_arg:
                    k += 2
                    continue
                if rt.startswith("-") and rt != "-":
                    k += 1
                    continue
                return ("cmd_exec", sub_tail[k:], saw_c)
            return ("cmd_exec", [], saw_c)
        return ("other", rest, False)

    if verb == "pipx":
        i = 0
        sub = ""
        sub_tail = []
        while i < len(rest):
            t = rest[i]
            if t.startswith("-"):
                i += 1
                continue
            sub = t.lower()
            sub_tail = rest[i + 1 :]
            break
        if sub == "run":
            inner, saw_c = _scan_pkg_runner_args(sub_tail)
            return ("pkg_exec", inner, saw_c)
        return ("other", rest, False)

    if verb == "poetry":
        i = 0
        sub = ""
        sub_tail = []
        while i < len(rest):
            t = rest[i]
            tl = t.lower()
            if t in {"-C", "-P"} or tl in {"--directory", "--project"}:
                i += 2
                continue
            if t.startswith("-"):
                i += 1
                continue
            sub = tl
            sub_tail = rest[i + 1 :]
            break
        if sub == "run":
            k = 0
            while k < len(sub_tail):
                if sub_tail[k] == "--":
                    return ("cmd_exec", sub_tail[k + 1 :], False)
                if sub_tail[k].startswith("-"):
                    k += 1
                    continue
                return ("cmd_exec", sub_tail[k:], False)
            return ("cmd_exec", [], False)
        return ("other", rest, False)

    return None


def _has_forbidden_codex_worker_flag(args_list: list[str]) -> str | None:
    forbidden_flags = {
        "--yolo",
        "--dangerously-bypass-approvals-and-sandbox",
        "--dangerously-bypass-hook-trust",
        "--approve-for-me",
        "--full-auto",
        "--subagents",
    }
    forbidden_cfg_keys = {
        "sandbox_mode",
        "approval_policy",
        "approvals_reviewer",
        "multi_agent",
        "multi_agent_v2",
        "features.multi_agent",
        "features.multi_agent_v2",
    }
    idx = 0
    n = len(args_list)
    while idx < n:
        tok = args_list[idx]
        low = tok.lower()
        flag_head = low.split("=", 1)[0]
        if flag_head in forbidden_flags:
            return tok
        if (
            low == "danger-full-access"
            or low.endswith("=danger-full-access")
            or low == "-sdanger-full-access"
        ):
            return tok
        if flag_head in {"-c", "--config"} or (
            tok.startswith("-c") and not tok.startswith("--") and len(tok) > 2
        ):
            if "=" in tok and flag_head in {"-c", "--config"}:
                kv = tok.split("=", 1)[1]
            elif tok.startswith("-c") and not tok.startswith("--") and len(tok) > 2:
                kv = tok[2:]
            else:
                kv = args_list[idx + 1] if idx + 1 < n else ""
            cfg_k = kv.split("=", 1)[0].strip().lower()
            if cfg_k in forbidden_cfg_keys or cfg_k.startswith(
                ("sandbox_mode.", "approval_policy.")
            ):
                return f"{tok} {kv}".strip()
        idx += 1
    return None


def _check_readonly_codex_worker_args(
    script_args: list[str], active_role: str
) -> tuple[str, str]:
    if not script_args:
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke 'codex_worker.py' without an explicit read-only subcommand.",
        )

    bad_flag = _has_forbidden_codex_worker_flag(script_args)
    if bad_flag is not None:
        return (
            "deny",
            f"Forbidden Codex bypass/escalation flag '{bad_flag}' on codex_worker.py is strictly denied.",
        )

    if all(a in {"-h", "--help"} for a in script_args):
        return "allow", ""

    for tok in script_args:
        low = tok.lower()
        if (
            low == "workspace-write"
            or low.endswith("=workspace-write")
            or low == "-sworkspace-write"
        ):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run 'codex_worker.py' with 'workspace-write' sandbox.",
            )
        if low == "--allowed-file" or low.startswith("--allowed-file="):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '--allowed-file' to 'codex_worker.py'.",
            )

    two_arg_global = {
        "--cwd",
        "--codex-bin",
        "--store-dir",
        "--run-budget",
        "--idle-budget",
        "--model",
        "-m",
        "--reasoning",
    }
    eq_global_prefixes = (
        "--cwd=",
        "--codex-bin=",
        "--store-dir=",
        "--run-budget=",
        "--idle-budget=",
        "--model=",
        "--reasoning=",
    )
    subcmd: str | None = None
    sub_tail: list[str] = []
    idx = 0
    saw_help = False
    while idx < len(script_args):
        tok = script_args[idx]
        low = tok.lower()
        if tok in {"-h", "--help"}:
            saw_help = True
            idx += 1
            continue
        if low in two_arg_global:
            idx += 2
            continue
        if low.startswith(eq_global_prefixes):
            idx += 1
            continue
        if tok.startswith("-"):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass unsupported global option '{tok}' to 'codex_worker.py'.",
            )
        subcmd = low
        sub_tail = script_args[idx + 1 :]
        break

    if subcmd is None:
        if saw_help:
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires an allowlisted read-only 'codex_worker.py' subcommand.",
        )

    if subcmd in {"preflight", "review"}:
        return "allow", ""

    if subcmd in {"exec", "resume"}:
        if sub_tail and all(a in {"-h", "--help"} for a in sub_tail):
            return "allow", ""
        saw_explicit_readonly = False
        s_idx = 0
        while s_idx < len(sub_tail):
            stok = sub_tail[s_idx]
            slow = stok.lower()
            if stok in {"-s", "--sandbox"}:
                sval = sub_tail[s_idx + 1].strip().lower() if s_idx + 1 < len(sub_tail) else ""
                if sval != "read-only":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires '--sandbox read-only' on 'codex_worker.py {subcmd}'.",
                    )
                saw_explicit_readonly = True
                s_idx += 2
                continue
            if slow.startswith("--sandbox="):
                sval = slow.split("=", 1)[1].strip()
                if sval != "read-only":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires '--sandbox=read-only' on 'codex_worker.py {subcmd}'.",
                    )
                saw_explicit_readonly = True
                s_idx += 1
                continue
            if stok.startswith("-s") and not stok.startswith("--") and len(stok) > 2:
                sval = stok[2:].lstrip("=").strip().lower()
                if sval != "read-only":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires '-s read-only' on 'codex_worker.py {subcmd}'.",
                    )
                saw_explicit_readonly = True
                s_idx += 1
                continue
            s_idx += 1

        if not saw_explicit_readonly:
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' must explicitly specify '--sandbox read-only' / '-s read-only' on 'codex_worker.py {subcmd}'.",
            )
        return "allow", ""

    return (
        "deny",
        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute 'codex_worker.py {subcmd}'.",
    )


def _check_write_role_agy_args(rest: list[str]) -> tuple[str, str]:
    if not rest:
        return "allow", ""

    pos: list[str] = []
    has_help = False
    idx = 0
    while idx < len(rest):
        tok = rest[idx]
        low = tok.lower()
        if tok == "--":
            pos.extend(t.lower() for t in rest[idx + 1 :])
            break
        flag_head = low.split("=", 1)[0]
        if flag_head in AGY_FORCE_ASK_FLAGS:
            return (
                "force_ask",
                f"Antigravity daemon/hub/remote-control/permission flag '{tok}' requires explicit user confirmation.",
            )
        if tok in {"-h", "--help"}:
            has_help = True
            idx += 1
            continue
        if low in AGY_TWO_ARG_FLAGS:
            idx += 2
            continue
        if "=" in tok and flag_head in AGY_TWO_ARG_FLAGS:
            idx += 1
            continue
        if (
            tok.startswith(("-p", "-i", "-r", "-m"))
            and not tok.startswith("--")
            and len(tok) > 2
        ):
            idx += 1
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        pos.append(low)
        idx += 1

    if not pos:
        return "allow", ""

    sub = pos[0]
    sub_act = pos[1] if len(pos) >= 2 else ""

    if sub == "conversations" and sub_act == "clean" and not has_help:
        return (
            "force_ask",
            "Cleaning Antigravity conversation history ('agy conversations clean') requires explicit user confirmation.",
        )

    if sub == "server":
        if has_help or sub_act in {"status", "help"}:
            return "allow", ""
        label = f"agy server {sub_act}".strip()
        return (
            "force_ask",
            f"Antigravity server daemon lifecycle operation ('{label}') requires explicit user confirmation.",
        )

    if sub == "remote-control":
        if has_help or sub_act in {"status", "help"}:
            return "allow", ""
        label = f"agy remote-control {sub_act}".strip()
        return (
            "force_ask",
            f"Antigravity remote-control lifecycle operation ('{label}') requires explicit user confirmation.",
        )

    if sub in {"plugin", "plugins"}:
        if not has_help and sub_act in {"install", "uninstall", "enable", "disable", "import"}:
            label = f"agy {sub} {sub_act}".strip()
            return (
                "force_ask",
                f"Antigravity plugin mutation ('{label}') requires explicit user confirmation.",
            )
        return "allow", ""

    if sub == "mcp":
        if not has_help and sub_act in {"add", "remove", "enable", "disable"}:
            label = f"agy mcp {sub_act}".strip()
            return (
                "force_ask",
                f"Antigravity MCP server configuration mutation ('{label}') requires explicit user confirmation.",
            )
        return "allow", ""

    if sub in {"mic-serve", "install", "update", "logout"} and not has_help:
        return (
            "force_ask",
            f"Antigravity host/account operation ('agy {sub}') requires explicit user confirmation.",
        )

    return "allow", ""


def _check_readonly_agy_args(rest: list[str], active_role: str) -> tuple[str, str]:
    if not rest:
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch interactive 'agy'.",
        )

    pos: list[str] = []
    seen_flags_low: set[str] = set()
    has_help = False
    has_version_or_help = False
    idx = 0
    while idx < len(rest):
        tok = rest[idx]
        low = tok.lower()
        if tok == "--":
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass '--' argument separator to 'agy'.",
            )
        if tok.startswith("-"):
            if tok in AGY_RO_ALLOWED_FLAGS or low in {
                "--json",
                "--strict",
                "--status",
                "--no-server",
                "--help",
                "--version",
            }:
                seen_flags_low.add(low)
                if tok in {"-h"} or low == "--help":
                    has_help = True
                    has_version_or_help = True
                if tok in {"-v", "-V"} or low == "--version":
                    has_version_or_help = True
                idx += 1
                continue
            if low == "--output-format":
                if idx + 1 >= len(rest) or not rest[idx + 1].strip() or rest[idx + 1].startswith("-"):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Missing format value after 'agy {tok}'.",
                    )
                seen_flags_low.add("--output-format")
                idx += 2
                continue
            if low.startswith("--output-format="):
                fmt_val = tok.split("=", 1)[1].strip()
                if not fmt_val:
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Empty format value in 'agy {tok}'.",
                    )
                seen_flags_low.add("--output-format")
                idx += 1
                continue
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass non-allowlisted flag '{tok}' to 'agy'.",
            )
        pos.append(low)
        idx += 1

    if not pos:
        if has_version_or_help and seen_flags_low.issubset(
            {"-h", "--help", "-v", "--version", "--no-server"}
        ):
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot launch interactive 'agy' without an allowlisted read subcommand.",
        )

    sub = pos[0]
    if sub in {"version", "models", "usage", "changelog", "agent", "agents"}:
        if len(pos) == 1:
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass extra positional arguments to 'agy {sub}'.",
        )

    if sub == "help":
        if len(pos) <= 2:
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass extra arguments to 'agy help'.",
        )

    if sub == "conversations":
        if (len(pos) == 1 and has_help) or (len(pos) == 2 and pos[1] == "list"):
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'agy conversations list'.",
        )

    if sub in {"plugin", "plugins"}:
        if (len(pos) == 1 and has_help) or (len(pos) in {2, 3} and pos[1] == "validate"):
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'agy {sub} validate'.",
        )

    if sub == "login":
        if len(pos) == 1 and ("--status" in seen_flags_low or has_help):
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'agy login --status'.",
        )

    if sub == "acp":
        if len(pos) == 1 and has_help:
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'agy acp --help'.",
        )

    if sub in {"server", "remote-control"}:
        if (len(pos) == 1 and has_help) or (len(pos) == 2 and pos[1] == "status"):
            return "allow", ""
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' can only run 'agy {sub} status'.",
        )

    return (
        "deny",
        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute 'agy {sub}'.",
    )


def _check_tokenized_deny_or_force_ask(
    verb: str, rest: list[str], _tok_depth: int = 0
) -> tuple[str, str]:
    if _tok_depth > 5:
        return "deny", "Nested command runner wrapper depth limit exceeded."
    if verb:
        sec_dec, sec_rsn = _check_hermes_secret_read_tokens(verb, rest)
        if sec_dec != "allow":
            return sec_dec, sec_rsn
    if not verb or _is_exempt_search_or_echo_or_radio_segment(verb, rest):
        return "allow", ""

    if verb == "codex":
        if _is_safe_codex_info_only_args(rest):
            return "allow", ""
        return (
            "deny",
            "Direct raw 'codex' CLI execution is prohibited by Terukirdo safety policy. Invoke OpenAI Codex exclusively via 'python -X utf8 scripts/harness/codex_worker.py'.",
        )

    if verb in {"hermes", "hermes-agent", "hermes-acp"}:
        if _is_safe_codex_info_only_args(rest):
            return "allow", ""
        return (
            "deny",
            f"Direct raw '{verb}' CLI execution is prohibited by Terukirdo safety policy. Invoke Hermes Agent exclusively via 'python -B -X utf8 scripts/harness/hermes_worker.py' (under '/hermes'), 'scripts/hermes_guest.py', or 'scripts/hermes_disasm.py'.",
        )

    if _is_codex_worker_script_token(verb):
        bad_cw_direct = _has_forbidden_codex_worker_flag(rest)
        if bad_cw_direct is not None:
            return (
                "deny",
                f"Forbidden Codex bypass/escalation flag '{bad_cw_direct}' on codex_worker.py is strictly denied.",
            )

    if _is_hermes_worker_script_token(verb):
        bad_hw_direct = _has_forbidden_hermes_worker_flag(rest)
        if bad_hw_direct is not None:
            return (
                "deny",
                f"Forbidden Hermes bypass/toolset/SSRF flag '{bad_hw_direct}' on hermes_worker.py is strictly denied.",
            )

    if verb in {"npx", "bunx", "npm", "yarn", "pnpm", "bun"}:
        for call_str in _extract_js_runner_call_strings(verb, rest):
            for posix_flag in (False, True):
                _, call_segs = _mask_quoted_and_split_segments(call_str, posix_quotes=posix_flag)
                for c_seg in call_segs:
                    c_rich = _tokenize_command_segment_rich(c_seg, posix_quotes=posix_flag)
                    if not c_rich:
                        continue
                    c_toks = [t for t, _, _ in c_rich]
                    c_unq = [u for _, _, u in c_rich]
                    c_v = _normalize_cmd_verb(
                        c_toks[0],
                        posix_escape=_tok_posix_escape(posix_flag, c_unq, 0),
                    )
                    c_dec, c_rsn = _check_tokenized_deny_or_force_ask(
                        c_v, c_toks[1:], _tok_depth + 1
                    )
                    if c_dec != "allow":
                        return c_dec, c_rsn

    if verb in {"npx", "bunx"}:
        saw_codex_pkg = False
        tool_tail: list[str] = []
        r_i = 0
        while r_i < len(rest):
            rt = rest[r_i]
            rl = rt.lower()
            if rt == "--":
                r_i += 1
                if r_i < len(rest):
                    cand_t = rest[r_i]
                    if _is_codex_package_spec(cand_t) or _normalize_cmd_verb(cand_t) == "codex":
                        saw_codex_pkg = True
                        tool_tail = rest[r_i + 1 :]
                    elif saw_codex_pkg:
                        tool_tail = rest[r_i + 1 :]
                break
            if rl in {"-p", "--package"}:
                pkg_v = rest[r_i + 1] if r_i + 1 < len(rest) else ""
                if _is_codex_package_spec(pkg_v):
                    saw_codex_pkg = True
                r_i += 2
                continue
            if rl.startswith("--package="):
                pkg_v = rt.split("=", 1)[1]
                if _is_codex_package_spec(pkg_v):
                    saw_codex_pkg = True
                r_i += 1
                continue
            if rl in {"-c", "--call"}:
                call_v = rest[r_i + 1] if r_i + 1 < len(rest) else ""
                if "codex" in call_v.lower():
                    return (
                        "deny",
                        "Direct raw '@openai/codex' execution via npx/bunx is prohibited. Invoke OpenAI Codex exclusively via 'python -X utf8 scripts/harness/codex_worker.py'.",
                    )
                r_i += 2
                continue
            if rl.startswith("--call="):
                if "codex" in rt.split("=", 1)[1].lower():
                    return (
                        "deny",
                        "Direct raw '@openai/codex' execution via npx/bunx is prohibited. Invoke OpenAI Codex exclusively via 'python -X utf8 scripts/harness/codex_worker.py'.",
                    )
                r_i += 1
                continue
            if rt.startswith("-"):
                r_i += 1
                continue
            if _is_codex_package_spec(rt) or _normalize_cmd_verb(rt) == "codex":
                saw_codex_pkg = True
                tool_tail = rest[r_i + 1 :]
            elif saw_codex_pkg:
                tool_tail = rest[r_i + 1 :]
            break
        if saw_codex_pkg and not _is_safe_codex_info_only_args(tool_tail):
            return (
                "deny",
                "Direct raw '@openai/codex' execution via npx/bunx is prohibited. Invoke OpenAI Codex exclusively via 'python -X utf8 scripts/harness/codex_worker.py'.",
            )

    if verb in {"node", "nodejs"}:
        n_i = 0
        while n_i < len(rest):
            nt = rest[n_i]
            nl = nt.lower()
            if nt == "--":
                n_i += 1
                break
            if nl in {"-e", "--eval", "-p", "--print"} or nl.startswith(("--eval=", "--print=")):
                break
            if nl in {"-r", "--require", "--import", "--loader", "--experimental-loader", "--conditions"} or nt == "-C":
                n_i += 2
                continue
            if nt.startswith("-"):
                n_i += 1
                continue
            break
        if n_i < len(rest):
            script_tok = rest[n_i].strip().strip('"').strip("'").replace("\\", "/")
            script_base = os.path.basename(script_tok).lower()
            if script_base in {"codex.js", "codex.mjs", "codex.cjs"} or "@openai/codex" in script_tok.lower():
                node_tail = rest[n_i + 1 :]
                if not _is_safe_codex_info_only_args(node_tail):
                    return (
                        "deny",
                        "Direct raw 'node *codex.js' execution is prohibited. Invoke OpenAI Codex exclusively via 'python -X utf8 scripts/harness/codex_worker.py'.",
                    )

    if verb == "format-volume":
        return "deny", "Destructive command detected: destructive disk formatting (Format-Volume)"

    if verb == "drop-database":
        return "deny", "Destructive command detected: destructive database drop (Drop-Database)"

    if verb == "terraform":
        pos = _extract_positional_cli_subcommands(rest, {"-chdir"})
        if pos:
            if pos[0] == "destroy":
                return "deny", "Destructive command detected: destructive infrastructure destroy (terraform destroy)"
            if pos[0] == "apply":
                return (
                    "force_ask",
                    "Production-impacting command: Terraform infrastructure mutation requires explicit confirmation.",
                )

    elif verb == "dotnet":
        pos = _extract_positional_cli_subcommands(
            rest,
            {
                "--fx-version",
                "--roll-forward",
                "--additionalprobingpath",
                "--additional-deps",
                "-p",
                "--project",
                "-s",
                "--startup-project",
                "--framework",
                "--configuration",
                "--runtime",
                "--data-dir",
                "--context",
                "-c",
                "--environment",
                "-e",
            },
        )
        if pos[:3] == ["ef", "database", "drop"]:
            return (
                "deny",
                "Destructive command detected: destructive database drop (dotnet ef database drop)",
            )
        if pos[:3] == ["ef", "database", "update"]:
            return (
                "force_ask",
                "Production-impacting command: EF Core database migration requires explicit confirmation.",
            )

    elif verb == "kubectl":
        pos = _extract_positional_cli_subcommands(
            rest,
            {
                "--context",
                "-n",
                "--namespace",
                "--kubeconfig",
                "--cluster",
                "--user",
                "--as",
                "--as-group",
                "--as-uid",
                "-s",
                "--server",
                "--token",
                "--tls-server-name",
                "--certificate-authority",
                "--client-certificate",
                "--client-key",
                "--cache-dir",
                "--request-timeout",
                "-v",
                "--v",
            },
        )
        if pos and pos[0] in {"apply", "delete", "rollout", "scale"}:
            return (
                "force_ask",
                "Production-impacting command: Kubernetes production-impacting operation requires explicit confirmation.",
            )

    elif verb == "firebase":
        pos = _extract_positional_cli_subcommands(
            rest, {"-p", "--project", "--token", "--config", "-c", "--account"}
        )
        if pos and pos[0] == "deploy":
            return (
                "force_ask",
                "Production-impacting command: Firebase production deploy requires explicit confirmation.",
            )

    elif verb == "gcloud":
        pos = _extract_positional_cli_subcommands(
            rest,
            {
                "--project",
                "--account",
                "--configuration",
                "--impersonate-service-account",
                "--billing-project",
                "--verbosity",
                "--format",
                "--filter",
            },
        )
        if pos[:2] == ["app", "deploy"] or pos[:3] in (
            ["alpha", "app", "deploy"],
            ["beta", "app", "deploy"],
        ):
            return (
                "force_ask",
                "Production-impacting command: Google Cloud production deploy requires explicit confirmation.",
            )

    elif verb == "fastlane":
        pos = _extract_positional_cli_subcommands(rest, {"--env"})
        if pos and (
            pos[0] in {"deliver", "supply", "pilot", "deploy"}
            or (
                len(pos) >= 2
                and pos[0] in {"ios", "android", "mac"}
                and pos[1] in {"deliver", "supply", "pilot", "deploy"}
            )
        ):
            return (
                "force_ask",
                "Production-impacting command: Fastlane mobile release action requires explicit confirmation.",
            )

    elif verb in {"npm", "yarn", "pnpm", "bun"}:
        saw_pkg_codex = False
        for r_idx, r_tok in enumerate(rest):
            r_low = r_tok.lower()
            if r_low in {"--package", "-p"} and r_idx + 1 < len(rest):
                if _is_codex_package_spec(rest[r_idx + 1]):
                    saw_pkg_codex = True
            elif r_low.startswith("--package="):
                if _is_codex_package_spec(r_tok.split("=", 1)[1]):
                    saw_pkg_codex = True
        pos = _extract_positional_cli_subcommands(
            rest,
            {
                "-c",
                "--call",
                "--prefix",
                "--cwd",
                "--dir",
                "--loglevel",
                "--userconfig",
                "--globalconfig",
                "--cache",
                "--registry",
                "-w",
                "--workspace",
                "--package",
                "-p",
            },
        )
        if pos and pos[0] in {"exec", "dlx", "x"}:
            target_pkg = pos[1] if len(pos) >= 2 else ""
            if saw_pkg_codex or _is_codex_package_spec(target_pkg) or _normalize_cmd_verb(target_pkg) == "codex":
                sub_pos_idx = -1
                for idx_r, rt in enumerate(rest):
                    if rt.lower() == pos[0]:
                        sub_pos_idx = idx_r
                        break
                tail_after_sub = rest[sub_pos_idx + 1 :] if sub_pos_idx >= 0 else []
                cleaned_tail: list[str] = []
                skip_next = False
                dropped_target = False
                for tt in tail_after_sub:
                    if skip_next:
                        skip_next = False
                        continue
                    tl = tt.lower()
                    if tt == "--":
                        continue
                    if tl in {"--package", "-p"}:
                        skip_next = True
                        continue
                    if tl.startswith("--package=") or tl in {"-y", "--yes", "-q", "--quiet"}:
                        continue
                    if not dropped_target and (
                        _is_codex_package_spec(tt) or _normalize_cmd_verb(tt) == "codex"
                    ):
                        dropped_target = True
                        continue
                    cleaned_tail.append(tt)
                if not _is_safe_codex_info_only_args(cleaned_tail):
                    return (
                        "deny",
                        f"Direct raw '@openai/codex' execution via '{verb} {pos[0]}' is prohibited. Invoke OpenAI Codex exclusively via 'python -X utf8 scripts/harness/codex_worker.py'.",
                    )
        if verb != "bun" and pos and pos[0] == "install":
            return (
                "force_ask",
                "Production-impacting command: package dependency installation requires explicit confirmation.",
            )

    elif verb in {"pip", "pip3"} or re.fullmatch(r"pip3(?:\.\d+)?", verb):
        pos = _extract_positional_cli_subcommands(
            rest,
            {
                "--python",
                "--log",
                "--proxy",
                "--retries",
                "--timeout",
                "--exists-action",
                "--trusted-host",
                "--cert",
                "--client-cert",
                "--cache-dir",
            },
        )
        if pos and pos[0] == "install":
            return (
                "force_ask",
                "Production-impacting command: python package installation requires explicit confirmation.",
            )

    elif PYTHON_EXEC_RE.match(verb):
        idx_p = 0
        while idx_p < len(rest):
            pt = rest[idx_p]
            if pt == "-":
                break
            if pt == "-c" or (pt.startswith("-c") and len(pt) > 2):
                inline_py = (
                    (rest[idx_p + 1] if idx_p + 1 < len(rest) else "")
                    if pt == "-c"
                    else pt[2:]
                )
                if _inline_python_targets_hermes_secret(inline_py):
                    return (
                        "deny",
                        "Zero-Secret-Leakage Policy Violation: Inline Python inspection of Hermes credential/configuration files (.hermes/.env, auth.json, config.yaml, hermes_secret_port) is strictly prohibited.",
                    )
                if re.search(r"\b(?:hermes_cli|acp_adapter|agent\.legacy_cli)\b", inline_py):
                    return (
                        "deny",
                        "Direct inline Python invocation of 'hermes_cli' / 'acp_adapter' is prohibited. Use 'scripts/harness/hermes_worker.py'.",
                    )
                hit_worker = _inline_python_imports_or_executes_worker_bridge(inline_py)
                if hit_worker is not None:
                    return (
                        "deny",
                        f"Inline Python '-c' import or dynamic execution of '{hit_worker}' is prohibited. Invoke 'python -B -X utf8 scripts/harness/{hit_worker}.py <subcommand>' directly via CLI argv.",
                    )
                break
            if pt == "-m" or (pt.startswith("-m") and len(pt) > 2):
                if pt == "-m":
                    mod_name = rest[idx_p + 1].strip().lower() if idx_p + 1 < len(rest) else ""
                    mod_tail = rest[idx_p + 2 :] if idx_p + 1 < len(rest) else []
                else:
                    mod_name = pt[2:].strip().strip('"').strip("'").lower()
                    mod_tail = rest[idx_p + 1 :]
                if mod_name in {"pip", "pip3"}:
                    pip_pos = _extract_positional_cli_subcommands(
                        mod_tail,
                        {
                            "--python",
                            "--log",
                            "--proxy",
                            "--retries",
                            "--timeout",
                            "--exists-action",
                            "--trusted-host",
                            "--cert",
                            "--client-cert",
                            "--cache-dir",
                        },
                    )
                    if pip_pos and pip_pos[0] == "install":
                        return (
                            "force_ask",
                            "Production-impacting command: python package installation requires explicit confirmation.",
                        )
                if _is_raw_hermes_python_module(mod_name):
                    if not _is_safe_codex_info_only_args(mod_tail):
                        return (
                            "deny",
                            f"Direct Python module execution '-m {mod_name}' is prohibited. Invoke Hermes Agent exclusively via 'python -B -X utf8 scripts/harness/hermes_worker.py'.",
                        )
                if mod_name == "codex_worker" or mod_name.endswith(".codex_worker"):
                    bad_mod_flag = _has_forbidden_codex_worker_flag(mod_tail)
                    if bad_mod_flag is not None:
                        return (
                            "deny",
                            f"Forbidden Codex bypass/escalation flag '{bad_mod_flag}' on codex_worker.py is strictly denied.",
                        )
                if mod_name == "hermes_worker" or mod_name.endswith(".hermes_worker"):
                    bad_hmod_flag = _has_forbidden_hermes_worker_flag(mod_tail)
                    if bad_hmod_flag is not None:
                        return (
                            "deny",
                            f"Forbidden Hermes bypass/toolset/SSRF flag '{bad_hmod_flag}' on hermes_worker.py is strictly denied.",
                        )
                break
            if pt in {"-X", "-W", "--check-hash-based-pycs"}:
                idx_p += 2
                continue
            if pt.startswith("-"):
                idx_p += 1
                continue
            if _is_raw_hermes_agent_script_token(pt):
                if not _is_safe_codex_info_only_args(rest[idx_p + 1 :]):
                    return (
                        "deny",
                        f"Direct raw Hermes Agent script execution '{pt}' is prohibited. Invoke Hermes Agent exclusively via 'python -B -X utf8 scripts/harness/hermes_worker.py'.",
                    )
            if _is_codex_worker_script_token(pt):
                bad_cw_flag = _has_forbidden_codex_worker_flag(rest[idx_p + 1 :])
                if bad_cw_flag is not None:
                    return (
                        "deny",
                        f"Forbidden Codex bypass/escalation flag '{bad_cw_flag}' on codex_worker.py is strictly denied.",
                    )
            if _is_hermes_worker_script_token(pt):
                bad_hw_flag = _has_forbidden_hermes_worker_flag(rest[idx_p + 1 :])
                if bad_hw_flag is not None:
                    return (
                        "deny",
                        f"Forbidden Hermes bypass/toolset/SSRF flag '{bad_hw_flag}' on hermes_worker.py is strictly denied.",
                    )
            break

    elif verb in {"uv", "uvx", "pipx", "poetry"}:
        py_run = _extract_py_runner_inner(verb, rest)
        if py_run is not None:
            r_kind, r_tokens, saw_codex_flag = py_run
            if r_kind == "pkg_exec":
                first_tok = r_tokens[0] if r_tokens else ""
                tail_toks = r_tokens[1:] if len(r_tokens) > 1 else []
                first_norm = _normalize_cmd_verb(first_tok)
                if (
                    saw_codex_flag
                    or _is_codex_package_spec(first_tok)
                    or _is_hermes_package_spec(first_tok)
                    or first_norm in {"codex", "hermes", "hermes-agent", "hermes-acp"}
                ):
                    if not _is_safe_codex_info_only_args(tail_toks):
                        return (
                            "deny",
                            f"Direct raw '@openai/codex' or 'hermes-agent' execution via '{verb}' is prohibited. Use the authorized harness worker bridge.",
                        )
            elif saw_codex_flag:
                return (
                    "deny",
                    f"Direct raw '@openai/codex' or 'hermes-agent' execution via '{verb}' is prohibited. Use the authorized harness worker bridge.",
                )
            if r_kind in {"pkg_exec", "cmd_exec"} and r_tokens:
                inner_v = _normalize_cmd_verb(r_tokens[0])
                inner_dec, inner_rsn = _check_tokenized_deny_or_force_ask(
                    inner_v, r_tokens[1:], _tok_depth + 1
                )
                if inner_dec != "allow":
                    return inner_dec, inner_rsn

    elif verb in {"flutter", "dart"}:
        pos = _extract_positional_cli_subcommands(rest, {"-d", "--device-id", "--packages"})
        if len(pos) >= 2 and pos[0] == "pub" and pos[1] in {"add", "get"}:
            return (
                "force_ask",
                "Production-impacting command: Flutter/Dart package dependency action requires explicit confirmation.",
            )

    elif verb == "supabase":
        pos = _extract_positional_cli_subcommands(rest, {"--workdir", "--project-ref"})
        if len(pos) >= 2 and pos[0] == "db" and pos[1] in {"reset", "push"}:
            return "force_ask", "Database mutation (supabase db reset/push) requires user approval."

    elif verb == "agy":
        return _check_write_role_agy_args(rest)

    return "allow", ""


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

    comp_amb_dec, comp_amb_rsn = _check_compound_ambiguous_env_exports(
        segments,
        posix_quotes=posix_quotes,
        is_readonly_role=True,
        active_role=active_role,
    )
    if comp_amb_dec != "allow":
        return comp_amb_dec, comp_amb_rsn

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

        seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)
        rich_tokens = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
        if not rich_tokens:
            continue
        tokens = [t for t, _, _ in rich_tokens]
        tok_offsets = [off for _, off, _ in rich_tokens]
        tok_unquoted = [u for _, _, u in rich_tokens]

        verb_idx, assigned_env_vars, split_strings, wrapper_decisions, _ = (
            _consume_leading_env_and_wrappers(
                tokens,
                is_readonly_role=True,
                active_role=active_role,
                posix_quotes=posix_quotes,
                token_unquoted=tok_unquoted,
            )
        )
        for w_dec, w_rsn in wrapper_decisions:
            if w_dec != "allow":
                return w_dec, w_rsn

        env_dec, env_rsn = _scan_env_assignments(
            clean_seg,
            seg_masked,
            tokens,
            verb_idx,
            assigned_env_vars,
            is_readonly_role=True,
            active_role=active_role,
            posix_quotes=posix_quotes,
            token_unquoted=tok_unquoted,
        )
        if env_dec != "allow":
            return env_dec, env_rsn

        for sp_cmd in split_strings:
            ro_dec, ro_rsn = check_readonly_role_command(
                sp_cmd, active_role, _depth + 1, shell_mode=inherited_mode
            )
            if ro_dec != "allow":
                return ro_dec, ro_rsn

        m_ps_var_m = PS_VAR_ASSIGN_SEG_RE.match(seg_masked)
        m_ps_var_c = PS_VAR_ASSIGN_SEG_RE.match(clean_seg) if m_ps_var_m else None
        if m_ps_var_m and m_ps_var_c:
            for dtok in tokens:
                if LS_CONTROL_PLANE_RO_RE.search(dtok):
                    return (
                        "deny",
                        f"Read-Only Role Control-Plane Isolation Violation: Active subagent role '{active_role}' cannot access Antigravity LanguageServer/ConversationService control plane.",
                    )
            rhs_masked = seg_masked[m_ps_var_m.end() :].strip()
            rhs_clean = clean_seg[m_ps_var_c.end() :].strip()
            if not rhs_masked or PS_PURE_SCALAR_RHS_MASKED_RE.fullmatch(rhs_masked):
                continue
            rhs_dec, rhs_rsn = check_readonly_role_command(
                rhs_clean, active_role, _depth + 1, shell_mode=inherited_mode
            )
            if rhs_dec != "allow":
                return rhs_dec, rhs_rsn
            continue

        if verb_idx >= len(tokens):
            continue

        if verb_idx > 0 and tokens[verb_idx].lstrip().startswith(("(", "{", "$(")):
            rem_sub = clean_seg[tok_offsets[verb_idx] :].strip()
            post_unwrapped = _unwrap_grouping_segment(rem_sub, posix_quotes=posix_quotes)
            if post_unwrapped is not None:
                if post_unwrapped:
                    pu_dec, pu_rsn = check_readonly_role_command(
                        post_unwrapped, active_role, _depth + 1, shell_mode=inherited_mode
                    )
                    if pu_dec != "allow":
                        return pu_dec, pu_rsn
                continue

        raw_verb_tok = tokens[verb_idx]
        if re.search(r"`[A-Za-z]", raw_verb_tok):
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute backtick-obfuscated command '{raw_verb_tok}'.",
            )

        verb = _normalize_cmd_verb(
            raw_verb_tok,
            posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, verb_idx),
        )
        rest = tokens[verb_idx + 1 :]
        raw_verb_base = _extract_cmd_token_basename(raw_verb_tok)

        if (
            not verb
            or "$(" in raw_verb_tok
            or "$" in raw_verb_base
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

        tok_ro_dec, tok_ro_rsn = _check_tokenized_deny_or_force_ask(verb, rest)
        if tok_ro_dec != "allow":
            return (
                "deny",
                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' is strictly read-only and cannot execute '{raw_verb_tok}' ({tok_ro_rsn}).",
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
                    if _inline_python_targets_hermes_secret(inline_code):
                        return (
                            "deny",
                            "Zero-Secret-Leakage Policy Violation: Inline Python inspection of Hermes credential/configuration files (.hermes/.env, auth.json, config.yaml, hermes_secret_port) is strictly prohibited.",
                        )
                    hit_ro_worker = _inline_python_imports_or_executes_worker_bridge(inline_code)
                    if hit_ro_worker is not None:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot import or dynamically execute '{hit_ro_worker}' via inline Python '-c'.",
                        )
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
                if tok in {"-X", "-W", "--check-hash-based-pycs"}:
                    idx += 2
                    continue
                if tok.startswith("-"):
                    idx += 1
                    continue
                if _is_codex_worker_script_token(tok):
                    cw_dec, cw_rsn = _check_readonly_codex_worker_args(
                        rest[idx + 1 :], active_role
                    )
                    if cw_dec != "allow":
                        return cw_dec, cw_rsn
                if _is_hermes_worker_script_token(tok):
                    hw_dec, hw_rsn = _check_readonly_hermes_worker_args(
                        rest[idx + 1 :], active_role
                    )
                    if hw_dec != "allow":
                        return hw_dec, hw_rsn
                ran_explicit_target = True
                break

            if not ran_explicit_target and (seg_idx > 0 or not saw_info_flag):
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke interactive or piped stdin Python without an explicit script or allowlisted module.",
                )

        elif _is_codex_worker_script_token(verb) or _is_codex_worker_script_token(raw_verb_tok):
            cw_dec, cw_rsn = _check_readonly_codex_worker_args(rest, active_role)
            if cw_dec != "allow":
                return cw_dec, cw_rsn

        elif _is_hermes_worker_script_token(verb) or _is_hermes_worker_script_token(raw_verb_tok):
            hw_dec, hw_rsn = _check_readonly_hermes_worker_args(rest, active_role)
            if hw_dec != "allow":
                return hw_dec, hw_rsn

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

        elif verb in {"npx", "bunx"}:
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
            npx_tool = _normalize_cmd_verb(
                rest[sub_idx],
                posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, verb_idx + 1 + sub_idx),
            )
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

        elif verb in {"npm", "pnpm", "yarn", "bun"}:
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

        elif verb in {"uv", "uvx", "pipx", "poetry"}:
            py_ro = _extract_py_runner_inner(verb, rest)
            if py_ro is None:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute '{verb}'.",
                )
            ro_kind, ro_inner, _ = py_ro
            if ro_kind == "pkg_exec":
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute ephemeral package runner '{verb}'.",
                )
            if ro_kind == "cmd_exec":
                if not ro_inner or ro_inner[0] == "-":
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke bare or stdin '{verb} run'.",
                    )
                ro_inner_cmd = _format_inner_tokens_command(ro_inner)
                ro_sub_dec, ro_sub_rsn = check_readonly_role_command(
                    ro_inner_cmd, active_role, _depth + 1, shell_mode=inherited_mode
                )
                if ro_sub_dec != "allow":
                    return ro_sub_dec, ro_sub_rsn
            else:
                non_flag_ro = [t.lower() for t in rest if not t.startswith("-")]
                if not rest:
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot invoke bare '{verb}'.",
                    )
                if all(t in {"--version", "-V", "-v", "--help", "-h"} for t in rest):
                    pass
                elif non_flag_ro and non_flag_ro[0] in {"version", "help", "check", "show", "about", "list"}:
                    pass
                else:
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute mutating '{verb}' subcommand.",
                    )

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
            agy_ro_dec, agy_ro_rsn = _check_readonly_agy_args(rest, active_role)
            if agy_ro_dec != "allow":
                return agy_ro_dec, agy_ro_rsn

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

        elif verb == "jj":
            if not rest:
                return (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot run bare 'jj' without '--ignore-working-copy'.",
                )
            for jtok in rest:
                jlow = jtok.lower()
                if jlow in {"--config", "--config-toml", "--config-file", "--tool"} or jlow.startswith(
                    ("--config=", "--config-toml=", "--config-file=", "--tool=")
                ):
                    return (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot override Jujutsu config or tool via '{jtok}'.",
                    )
            if all(t in {"--version", "-V", "--help", "-h"} for t in rest):
                pass
            else:
                has_ignore_wc = any(
                    t.lower() in {"--ignore-working-copy", "--no-commit-working-copy"} for t in rest
                )
                jj_subcmd: str | None = None
                jj_sub_args: list[str] = []
                idx_j = 0
                saw_jj_info = False
                while idx_j < len(rest):
                    jt = rest[idx_j]
                    jtl = jt.lower()
                    if jt == "--":
                        break
                    if jt == "-R" or jtl in {"--repository", "--at-op", "--at-operation", "--color"}:
                        idx_j += 2
                        continue
                    if jtl.startswith(
                        ("--repository=", "--at-op=", "--at-operation=", "--color=")
                    ) or (jt.startswith("-R") and not jt.startswith("--") and len(jt) > 2):
                        idx_j += 1
                        continue
                    if jt in {"-V", "-h"} or jtl in {"--version", "--help"}:
                        saw_jj_info = True
                        idx_j += 1
                        continue
                    if jtl in {
                        "--ignore-working-copy",
                        "--no-commit-working-copy",
                        "--ignore-immutable",
                        "--no-pager",
                        "--quiet",
                        "-q",
                        "--verbose",
                        "-v",
                        "--debug",
                    }:
                        idx_j += 1
                        continue
                    if jt.startswith("-"):
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot pass unsupported global flag '{jt}' to jj.",
                        )
                    jj_subcmd = jtl
                    jj_sub_args = rest[idx_j + 1 :]
                    break

                if jj_subcmd is None:
                    if not saw_jj_info:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' requires an allowlisted read-only jj subcommand.",
                        )
                elif jj_subcmd in {"version", "help"}:
                    pass
                else:
                    if not has_ignore_wc:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' must pass '--ignore-working-copy' to 'jj {jj_subcmd}'.",
                        )
                    if jj_subcmd in {"status", "st", "log", "diff", "show", "evolog", "obslog"}:
                        pass
                    elif jj_subcmd in {"file", "op", "operation"}:
                        sub_sub: str | None = None
                        s_i = 0
                        while s_i < len(jj_sub_args):
                            st_j = jj_sub_args[s_i]
                            stl_j = st_j.lower()
                            if st_j == "-R" or stl_j in {"--repository", "--at-op", "--at-operation", "--color"}:
                                s_i += 2
                                continue
                            if st_j.startswith("-"):
                                s_i += 1
                                continue
                            sub_sub = stl_j
                            break
                        allowed_sub_subs = (
                            {"list", "show", "annotate"}
                            if jj_subcmd == "file"
                            else {"log", "show"}
                        )
                        if sub_sub not in allowed_sub_subs:
                            return (
                                "deny",
                                f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute 'jj {jj_subcmd} {sub_sub or ''}'.",
                            )
                    else:
                        return (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute 'jj {jj_subcmd}'.",
                        )

        elif verb == "xargs":
            inner_tokens = _extract_xargs_command(rest)
            if inner_tokens:
                inner_cmd = " ".join(f'"{t}"' if any(c.isspace() for c in t) else t for t in inner_tokens)
                x_dec, x_rsn = check_readonly_role_command(
                    inner_cmd, active_role, _depth + 1, shell_mode=inherited_mode
                )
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
    if not isinstance(cmd, str):
        return "allow", ""
    if "\x00" in cmd:
        return (
            "deny",
            f"Read-Only Role Shell Mutation Violation: Active subagent role '{active_role}' cannot execute CommandLine containing NUL byte.",
        )
    if not cmd.strip():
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


def _tok_posix_escape(
    posix_quotes: bool, token_unquoted: list[bool] | None, idx: int
) -> bool:
    if not posix_quotes:
        return False
    if token_unquoted is None:
        return True
    return bool(0 <= idx < len(token_unquoted) and token_unquoted[idx])


def _tokenize_command_segment_rich(
    seg: str, posix_quotes: bool = True
) -> list[tuple[str, int, bool]]:
    tokens: list[tuple[str, int, bool]] = []
    cur: list[str] = []
    in_single = False
    in_double = False
    has_token = False
    saw_any_quote = False
    saw_unquoted_backslash = False
    tok_start = 0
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
                tokens.append(
                    (
                        "".join(cur),
                        tok_start,
                        (not saw_any_quote) or saw_unquoted_backslash,
                    )
                )
                cur = []
                has_token = False
                saw_any_quote = False
                saw_unquoted_backslash = False
            i += 1
            continue
        if ch == "'":
            if not has_token:
                tok_start = i
            in_single = True
            has_token = True
            saw_any_quote = True
            i += 1
            continue
        if ch == '"':
            if not has_token:
                tok_start = i
            in_double = True
            has_token = True
            saw_any_quote = True
            i += 1
            continue
        if not has_token:
            tok_start = i
        if ch == "\\":
            saw_unquoted_backslash = True
        cur.append(ch)
        has_token = True
        i += 1
    if has_token:
        tokens.append(
            (
                "".join(cur),
                tok_start,
                (not saw_any_quote) or saw_unquoted_backslash,
            )
        )
    return tokens


def _tokenize_command_segment_with_offsets(
    seg: str, posix_quotes: bool = True
) -> list[tuple[str, int]]:
    return [
        (tok, off)
        for tok, off, _ in _tokenize_command_segment_rich(seg, posix_quotes=posix_quotes)
    ]


def _tokenize_command_segment(seg: str, posix_quotes: bool = True) -> list[str]:
    return [t for t, _ in _tokenize_command_segment_with_offsets(seg, posix_quotes=posix_quotes)]


def _extract_posix_env_lhs(tok: str) -> str | None:
    if not isinstance(tok, str) or not tok or tok.startswith("-"):
        return None
    if ENV_ASSIGN_RE.match(tok) or ENV_BUILTIN_BASH_FUNC_RE.match(tok):
        return tok.split("=", 1)[0].rstrip("+").strip()
    return None


def _classify_env_var_name(
    var_name: str,
    is_readonly_role: bool,
    active_role: str = "",
    *,
    allow_ambiguous_exec: bool = False,
) -> tuple[str, str]:
    clean_var = var_name.strip()
    if not clean_var:
        return "allow", ""
    up = clean_var.upper()
    if up in CONTROL_PLANE_ENV_NAMES:
        return (
            "deny",
            f"Control-plane environment variable tampering blocked: assignment to '{clean_var}' is strictly denied.",
        )
    if (
        up in EXEC_HIJACK_ENV_NAMES
        or any(up.startswith(pref) for pref in EXEC_HIJACK_ENV_PREFIXES)
        or (allow_ambiguous_exec and up in AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES)
    ):
        if is_readonly_role:
            role_label = active_role or "read-only"
            return (
                "deny",
                f"Read-Only Role Execution-Hijack Env Violation: Active subagent role '{role_label}' cannot mutate execution-affecting environment variable '{clean_var}'.",
            )
        return (
            "force_ask",
            f"Execution-affecting environment variable '{clean_var}' requires one-time user confirmation.",
        )
    return "allow", ""


def _format_remaining_tokens(rem: list[str]) -> str:
    return " ".join(f'"{t}"' if any(c.isspace() for c in t) else t for t in rem)


def _consume_leading_env_and_wrappers(
    tokens: list[str],
    *,
    is_readonly_role: bool = False,
    active_role: str = "",
    cwd_mutated: bool = False,
    posix_quotes: bool = False,
    token_unquoted: list[bool] | None = None,
) -> tuple[int, list[str], list[str], list[tuple[str, str]], bool]:
    idx = 0
    n = len(tokens)
    assigned_env_vars: list[str] = []
    split_strings: list[str] = []
    wrapper_decisions: list[tuple[str, str]] = []
    local_cwd_mutated = cwd_mutated
    role_label = active_role or "read-only"

    while idx < n:
        lead = tokens[idx]
        lhs = _extract_posix_env_lhs(lead)
        if lhs is not None:
            assigned_env_vars.append(lhs)
            idx += 1
            continue

        if lead.startswith(("&$", ".$")) and len(lead) > 2:
            if is_readonly_role:
                wrapper_decisions.append(
                    (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot execute dynamic call operator target '{lead}'.",
                    )
                )
            else:
                wrapper_decisions.append(
                    (
                        "force_ask",
                        f"Dynamic PowerShell call operator target '{lead}' requires explicit user confirmation.",
                    )
                )
            return idx, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated

        if lead in {"&", "."}:
            if idx + 1 >= n:
                if lead == "." and is_readonly_role:
                    wrapper_decisions.append(
                        (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot invoke bare dot-source '.'.",
                        )
                    )
                idx += 1
                break
            next_tok = tokens[idx + 1]
            if next_tok.lstrip().startswith(("(", "{")):
                if lead == "." and is_readonly_role:
                    wrapper_decisions.append(
                        (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot dot-source subshell or scriptblock.",
                        )
                    )
                    return idx + 1, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated
                idx += 1
                break
            next_base = _extract_cmd_token_basename(next_tok)
            if "$" in next_base or "$(" in next_tok:
                if is_readonly_role:
                    wrapper_decisions.append(
                        (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot execute dynamic call operator target '{next_tok}'.",
                        )
                    )
                    return idx + 1, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated
                wrapper_decisions.append(
                    (
                        "force_ask",
                        f"Dynamic PowerShell call operator target '{next_tok}' requires explicit user confirmation.",
                    )
                )
                idx += 1
                continue
            if lead == "." and is_readonly_role:
                wrapper_decisions.append(
                    (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot dot-source script '{next_tok}'.",
                    )
                )
                return idx + 1, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated
            idx += 1
            continue

        if lead.lstrip().startswith(("(", "{", "$(")):
            break

        norm_lead = _normalize_cmd_verb(
            lead,
            posix_escape=_tok_posix_escape(posix_quotes, token_unquoted, idx),
        )

        if norm_lead == "env":
            idx += 1
            while idx < n:
                etok = tokens[idx]
                elow = etok.lower()
                if etok == "--":
                    idx += 1
                    while idx < n:
                        lhs_after = _extract_posix_env_lhs(tokens[idx])
                        if lhs_after is not None:
                            assigned_env_vars.append(lhs_after)
                            idx += 1
                            continue
                        break
                    break
                if elow in {"--help", "--version"}:
                    break
                if etok in {"-", "-i", "-0", "-v"} or elow in {
                    "--ignore-environment",
                    "--null",
                    "--debug",
                }:
                    idx += 1
                    continue
                if etok == "-C" or elow == "--chdir":
                    local_cwd_mutated = True
                    idx += 2
                    continue
                if elow.startswith("--chdir="):
                    local_cwd_mutated = True
                    idx += 1
                    continue
                if etok == "-u" or elow == "--unset":
                    if idx + 1 < n:
                        assigned_env_vars.append(tokens[idx + 1].strip())
                    idx += 2
                    continue
                if elow.startswith("--unset="):
                    assigned_env_vars.append(etok.split("=", 1)[1].strip())
                    idx += 1
                    continue
                if etok == "-P" or elow == "--altpath":
                    assigned_env_vars.append("PATH")
                    idx += 2
                    continue
                if elow.startswith("--altpath="):
                    assigned_env_vars.append("PATH")
                    idx += 1
                    continue
                if etok == "-a" or elow == "--argv0":
                    idx += 2
                    continue
                if elow.startswith("--argv0="):
                    idx += 1
                    continue
                if elow in {"--default-signal", "--ignore-signal", "--block-signal"}:
                    if idx + 1 < n:
                        cand_sig = tokens[idx + 1].strip().upper()
                        if (
                            cand_sig in _KNOWN_SIGNAL_NAMES
                            or cand_sig.startswith("SIG")
                            or cand_sig.isdigit()
                        ):
                            idx += 2
                            continue
                    idx += 1
                    continue
                if elow.startswith(("--default-signal=", "--ignore-signal=", "--block-signal=")):
                    idx += 1
                    continue
                if etok == "-S" or elow == "--split-string":
                    sp = tokens[idx + 1] if idx + 1 < n else ""
                    rem_str = _format_remaining_tokens(tokens[idx + 2 :])
                    split_strings.append(f"env {sp} {rem_str}".strip())
                    idx = n
                    break
                if elow.startswith("--split-string="):
                    sp = etok.split("=", 1)[1]
                    rem_str = _format_remaining_tokens(tokens[idx + 1 :])
                    split_strings.append(f"env {sp} {rem_str}".strip())
                    idx = n
                    break
                if etok.startswith("-") and not etok.startswith("--") and len(etok) > 1:
                    k = 1
                    consumed_short = False
                    while k < len(etok):
                        ch = etok[k]
                        if ch in ("i", "0", "v", "-"):
                            k += 1
                            continue
                        if ch == "C":
                            local_cwd_mutated = True
                            idx += 1 if (k + 1 < len(etok)) else 2
                            consumed_short = True
                            break
                        if ch == "u":
                            if k + 1 < len(etok):
                                assigned_env_vars.append(etok[k + 1 :].strip())
                                idx += 1
                            else:
                                if idx + 1 < n:
                                    assigned_env_vars.append(tokens[idx + 1].strip())
                                idx += 2
                            consumed_short = True
                            break
                        if ch == "P":
                            assigned_env_vars.append("PATH")
                            idx += 1 if (k + 1 < len(etok)) else 2
                            consumed_short = True
                            break
                        if ch == "a":
                            idx += 1 if (k + 1 < len(etok)) else 2
                            consumed_short = True
                            break
                        if ch == "S":
                            if k + 1 < len(etok):
                                sp = etok[k + 1 :]
                                rem = tokens[idx + 1 :]
                            else:
                                sp = tokens[idx + 1] if idx + 1 < n else ""
                                rem = tokens[idx + 2 :]
                            rem_str = _format_remaining_tokens(rem)
                            split_strings.append(f"env {sp} {rem_str}".strip())
                            idx = n
                            consumed_short = True
                            break
                        k += 1
                    if not consumed_short:
                        idx += 1
                    continue
                if etok.startswith("-"):
                    idx += 1
                    continue
                lhs_env = _extract_posix_env_lhs(etok)
                if lhs_env is not None:
                    assigned_env_vars.append(lhs_env)
                    idx += 1
                    continue
                break
            continue

        if norm_lead == "command":
            j = idx + 1
            has_lookup = False
            while j < n:
                ctok = tokens[j]
                if ctok == "--":
                    j += 1
                    break
                if ctok.startswith("-") and not ctok.startswith("--") and len(ctok) > 1:
                    if any(c in ctok[1:] for c in ("v", "V")):
                        has_lookup = True
                        break
                    if all(c == "p" for c in ctok[1:]):
                        j += 1
                        continue
                break
            if has_lookup:
                break
            idx = j
            continue

        if norm_lead == "builtin":
            j = idx + 1
            if j < n and tokens[j] == "--":
                j += 1
            idx = j
            continue

        if norm_lead == "exec":
            j = idx + 1
            while j < n:
                xtok = tokens[j]
                if xtok == "--":
                    j += 1
                    break
                if xtok == "-a":
                    j += 2
                    continue
                if xtok.startswith("-") and not xtok.startswith("--") and len(xtok) > 1:
                    rchars = xtok[1:]
                    if "a" in rchars:
                        apos = rchars.index("a")
                        if all(c in ("c", "l") for c in rchars[:apos]):
                            j += 1 if (apos + 1 < len(rchars)) else 2
                            continue
                    if all(c in ("c", "l") for c in rchars):
                        j += 1
                        continue
                break
            idx = j
            continue

        if norm_lead == "nice":
            j = idx + 1
            stop_nice = False
            while j < n:
                ntok = tokens[j]
                nlow = ntok.lower()
                if ntok == "--":
                    j += 1
                    break
                if nlow in {"--help", "--version"}:
                    stop_nice = True
                    break
                if ntok == "-n" or nlow == "--adjustment":
                    j += 2
                    continue
                if (
                    nlow.startswith("--adjustment=")
                    or (ntok.startswith("-n") and not ntok.startswith("--") and len(ntok) > 2)
                    or bool(re.fullmatch(r"-[+-]?\d+", ntok))
                ):
                    j += 1
                    continue
                break
            if stop_nice:
                break
            idx = j
            continue

        if norm_lead == "nohup":
            j = idx + 1
            if j < n and tokens[j].lower() in {"--help", "--version"}:
                break
            if j < n and tokens[j] == "--":
                j += 1
            idx = j
            continue

        if norm_lead == "setsid":
            j = idx + 1
            stop_setsid = False
            while j < n:
                stok = tokens[j]
                slow = stok.lower()
                if stok == "--":
                    j += 1
                    break
                if stok in {"-h", "-V"} or slow in {"--help", "--version"}:
                    stop_setsid = True
                    break
                if slow in {"--ctty", "--fork", "--wait"} or (
                    stok.startswith("-")
                    and not stok.startswith("--")
                    and len(stok) > 1
                    and all(c in ("c", "f", "w") for c in stok[1:])
                ):
                    j += 1
                    continue
                break
            if stop_setsid:
                break
            idx = j
            continue

        if norm_lead == "time":
            j = idx + 1
            stop_time = False
            while j < n:
                ttok = tokens[j]
                tlow = ttok.lower()
                if ttok == "--":
                    j += 1
                    break
                if tlow in {"--help", "--version"}:
                    stop_time = True
                    break
                if tlow in {"--output", "--append"} or tlow.startswith("--output="):
                    if is_readonly_role:
                        wrapper_decisions.append(
                            (
                                "deny",
                                f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot write timing output files via 'time {ttok}'.",
                            )
                        )
                        return j, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated
                    j += 2 if tlow == "--output" else 1
                    continue
                if tlow == "--format":
                    j += 2
                    continue
                if tlow.startswith("--format="):
                    j += 1
                    continue
                if tlow in {"--portability", "--verbose", "--quiet"}:
                    j += 1
                    continue
                if ttok.startswith("-") and not ttok.startswith("--") and len(ttok) > 1:
                    k = 1
                    consumed_short = False
                    unknown_short = False
                    while k < len(ttok):
                        ch = ttok[k]
                        if ch in ("p", "v", "q"):
                            k += 1
                            continue
                        if ch == "a":
                            if is_readonly_role:
                                wrapper_decisions.append(
                                    (
                                        "deny",
                                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot append timing output via 'time {ttok}'.",
                                    )
                                )
                                return j, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated
                            k += 1
                            continue
                        if ch == "o":
                            if is_readonly_role:
                                wrapper_decisions.append(
                                    (
                                        "deny",
                                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot write timing output files via 'time {ttok}'.",
                                    )
                                )
                                return j, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated
                            j += 1 if (k + 1 < len(ttok)) else 2
                            consumed_short = True
                            break
                        if ch == "f":
                            j += 1 if (k + 1 < len(ttok)) else 2
                            consumed_short = True
                            break
                        unknown_short = True
                        break
                    if unknown_short:
                        break
                    if not consumed_short:
                        j += 1
                    continue
                break
            if stop_time:
                break
            idx = j
            continue

        if norm_lead == "timeout":
            if idx + 1 < n and tokens[idx + 1].lower().startswith(("/t", "/nobreak", "/?")):
                break
            j = idx + 1
            stop_timeout = False
            while j < n:
                ttok = tokens[j]
                tlow = ttok.lower()
                if ttok == "--":
                    j += 1
                    break
                if tlow in {"--help", "--version"}:
                    stop_timeout = True
                    break
                if tlow in {"--kill-after", "--signal"}:
                    j += 2
                    continue
                if tlow.startswith(("--kill-after=", "--signal=")):
                    j += 1
                    continue
                if tlow in {"--foreground", "--preserve-status", "--verbose"}:
                    j += 1
                    continue
                if ttok.startswith("-") and not ttok.startswith("--") and len(ttok) > 1:
                    k = 1
                    consumed_short = False
                    unknown_short = False
                    while k < len(ttok):
                        ch = ttok[k]
                        if ch in ("f", "p", "v"):
                            k += 1
                            continue
                        if ch in ("k", "s"):
                            j += 1 if (k + 1 < len(ttok)) else 2
                            consumed_short = True
                            break
                        unknown_short = True
                        break
                    if unknown_short:
                        break
                    if not consumed_short:
                        j += 1
                    continue
                break
            if stop_timeout:
                break
            if j < n:
                j += 1
                idx = j
                continue
            idx = j
            break

        if norm_lead == "stdbuf":
            j = idx + 1
            stop_stdbuf = False
            while j < n:
                stok = tokens[j]
                slow = stok.lower()
                if stok == "--":
                    j += 1
                    break
                if slow in {"--help", "--version"}:
                    stop_stdbuf = True
                    break
                if stok in {"-i", "-o", "-e"} or slow in {"--input", "--output", "--error"}:
                    j += 2
                    continue
                if slow.startswith(("--input=", "--output=", "--error=")) or (
                    stok.startswith(("-i", "-o", "-e"))
                    and not stok.startswith("--")
                    and len(stok) > 2
                ):
                    j += 1
                    continue
                break
            if stop_stdbuf:
                break
            idx = j
            continue

        if norm_lead in {"sudo", "doas", "runas"}:
            if is_readonly_role:
                wrapper_decisions.append(
                    (
                        "deny",
                        f"Read-Only Role Privilege Escalation Violation: Active subagent role '{role_label}' cannot invoke '{norm_lead}'.",
                    )
                )
                return idx, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated
            wrapper_decisions.append(
                (
                    "force_ask",
                    f"Privilege escalation wrapper '{norm_lead}' requires explicit user confirmation.",
                )
            )
            if norm_lead == "sudo":
                j = idx + 1
                while j < n:
                    utok = tokens[j]
                    ulow = utok.lower()
                    if utok == "--":
                        j += 1
                        break
                    if ulow == "--chdir":
                        local_cwd_mutated = True
                        j += 2
                        continue
                    if ulow.startswith("--chdir="):
                        local_cwd_mutated = True
                        j += 1
                        continue
                    if ulow in {
                        "--user",
                        "--group",
                        "--close-from",
                        "--host",
                        "--prompt",
                        "--chroot",
                        "--command-timeout",
                        "--other-user",
                        "--role",
                        "--type",
                    }:
                        j += 2
                        continue
                    if utok.startswith("--"):
                        j += 1
                        continue
                    if utok.startswith("-") and len(utok) > 1:
                        k = 1
                        consumed_short = False
                        while k < len(utok):
                            ch = utok[k]
                            if ch in {
                                "A",
                                "b",
                                "E",
                                "e",
                                "H",
                                "i",
                                "K",
                                "k",
                                "l",
                                "n",
                                "P",
                                "S",
                                "s",
                                "V",
                                "v",
                            }:
                                k += 1
                                continue
                            if ch in {"u", "g", "C", "D", "h", "p", "R", "T", "U", "r", "t"}:
                                if ch == "D":
                                    local_cwd_mutated = True
                                j += 1 if (k + 1 < len(utok)) else 2
                                consumed_short = True
                                break
                            k += 1
                        if not consumed_short:
                            j += 1
                        continue
                    lhs_sudo = _extract_posix_env_lhs(utok)
                    if lhs_sudo is not None:
                        assigned_env_vars.append(lhs_sudo)
                        j += 1
                        continue
                    break
                idx = j
                continue
            if norm_lead == "doas":
                j = idx + 1
                while j < n:
                    dtok = tokens[j]
                    if dtok == "--":
                        j += 1
                        break
                    if dtok.startswith("-") and not dtok.startswith("--") and len(dtok) > 1:
                        k = 1
                        consumed_short = False
                        while k < len(dtok):
                            ch = dtok[k]
                            if ch in {"n", "s", "L"}:
                                k += 1
                                continue
                            if ch in {"u", "C", "a"}:
                                j += 1 if (k + 1 < len(dtok)) else 2
                                consumed_short = True
                                break
                            k += 1
                        if not consumed_short:
                            j += 1
                        continue
                    if dtok.startswith("-"):
                        j += 1
                        continue
                    break
                idx = j
                continue
            j = idx + 1
            while j < n and tokens[j].startswith("/"):
                j += 1
            if j < n and any(c.isspace() for c in tokens[j]):
                split_strings.append(tokens[j])
                idx = n
                break
            idx = j
            continue

        break

    return idx, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated


def _scan_env_assignments(
    clean_seg: str,
    seg_masked: str | None = None,
    tokens: list[str] | None = None,
    verb_idx: int = 0,
    leading_env_vars: list[str] | None = None,
    *,
    is_readonly_role: bool = False,
    active_role: str = "",
    posix_quotes: bool = True,
    token_unquoted: list[bool] | None = None,
) -> tuple[str, str]:
    if not isinstance(clean_seg, str) or not clean_seg.strip():
        return "allow", ""
    if seg_masked is None:
        seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)
    if tokens is None:
        rich_auto = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
        tokens = [t for t, _, _ in rich_auto]
        token_unquoted = [u for _, _, u in rich_auto]
        verb_idx, auto_vars, _, _, _ = _consume_leading_env_and_wrappers(
            tokens,
            is_readonly_role=is_readonly_role,
            active_role=active_role,
            posix_quotes=posix_quotes,
            token_unquoted=token_unquoted,
        )
        if leading_env_vars is None:
            leading_env_vars = auto_vars

    decisions: list[tuple[str, str]] = []
    role_label = active_role or "read-only"

    eq_assigned_upper: set[str] = set()
    saw_env_or_priv_wrapper = False
    for t_i, t_val in enumerate(tokens[: max(verb_idx, len(tokens))]):
        lhs_cand = _extract_posix_env_lhs(t_val)
        if lhs_cand is not None:
            eq_assigned_upper.add(lhs_cand.upper())
        elif t_i < verb_idx:
            nl = _normalize_cmd_verb(
                t_val,
                posix_escape=_tok_posix_escape(posix_quotes, token_unquoted, t_i),
            )
            if nl in {"env", "sudo", "doas", "runas"}:
                saw_env_or_priv_wrapper = True

    leading_propagates_to_child = (verb_idx < len(tokens)) or saw_env_or_priv_wrapper

    for v_name in leading_env_vars or []:
        allow_ambig_lead = leading_propagates_to_child and (
            v_name.strip().upper() in eq_assigned_upper
        )
        decisions.append(
            _classify_env_var_name(
                v_name,
                is_readonly_role,
                active_role,
                allow_ambiguous_exec=allow_ambig_lead,
            )
        )

    for m_ps in PS_ENV_ASSIGN_MASKED_RE.finditer(seg_masked):
        ps_var = m_ps.group(1) or m_ps.group(2) or ""
        decisions.append(
            _classify_env_var_name(
                ps_var, is_readonly_role, active_role, allow_ambiguous_exec=True
            )
        )

    for m_dn in DOTNET_SET_ENV_MASKED_RE.finditer(seg_masked):
        if is_readonly_role:
            decisions.append(
                (
                    "deny",
                    f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot invoke SetEnvironmentVariable.",
                )
            )
        tail = clean_seg[m_dn.end() :]
        tail_masked = seg_masked[m_dn.end() :]
        p_depth = 1
        close_pos = len(tail_masked)
        top_commas: list[int] = []
        for k_i, ch_m in enumerate(tail_masked):
            if ch_m == "(":
                p_depth += 1
            elif ch_m == ")":
                p_depth -= 1
                if p_depth == 0:
                    close_pos = k_i
                    break
            elif ch_m == "," and p_depth == 1:
                top_commas.append(k_i)
        arg0_end = top_commas[0] if top_commas else close_pos
        arg0 = tail[:arg0_end].strip()
        if len(arg0) >= 2 and (
            (arg0[0] == "'" and arg0[-1] == "'") or (arg0[0] == '"' and arg0[-1] == '"')
        ):
            dn_var = arg0[1:-1].strip()
            decisions.append(
                _classify_env_var_name(
                    dn_var, is_readonly_role, active_role, allow_ambiguous_exec=True
                )
            )
        else:
            decisions.append(
                (
                    "deny" if is_readonly_role else "force_ask",
                    "Dynamic [Environment]::SetEnvironmentVariable target requires confirmation.",
                )
            )
        if len(top_commas) >= 2:
            arg2_end = top_commas[2] if len(top_commas) > 2 else close_pos
            arg2 = tail[top_commas[1] + 1 : arg2_end].strip().strip('"').strip("'").lower()
            if arg2 and not arg2.endswith("process"):
                decisions.append(
                    (
                        "deny" if is_readonly_role else "force_ask",
                        "Persistent [Environment]::SetEnvironmentVariable target scope requires confirmation.",
                    )
                )

    if 0 <= verb_idx < len(tokens):
        verb = _normalize_cmd_verb(
            tokens[verb_idx],
            posix_escape=_tok_posix_escape(posix_quotes, token_unquoted, verb_idx),
        )
        rest = tokens[verb_idx + 1 :]

        if verb == "export":
            after_dd = False
            has_unexport_or_print = False
            for et in rest:
                if not after_dd and et == "--":
                    after_dd = True
                    continue
                if not after_dd and et.startswith("-") and "=" not in et:
                    if any(ch in et[1:] for ch in ("n", "p")):
                        has_unexport_or_print = True
                    continue
                has_eq_e = "=" in et
                lhs_e = et.split("=", 1)[0].rstrip("+").split("[", 1)[0].strip()
                if lhs_e:
                    decisions.append(
                        _classify_env_var_name(
                            lhs_e,
                            is_readonly_role,
                            active_role,
                            allow_ambiguous_exec=(has_eq_e and not has_unexport_or_print),
                        )
                    )

        elif verb in {"declare", "typeset", "local", "readonly"}:
            has_export_flag = False
            has_unexport_flag = False
            has_print_flag = False
            decl_items: list[tuple[str, bool]] = []
            after_dd = False
            for dt in rest:
                if not after_dd and dt == "--":
                    after_dd = True
                    continue
                if not after_dd and dt.startswith(("-", "+")) and "=" not in dt:
                    if dt.startswith("-") and "x" in dt[1:]:
                        has_export_flag = True
                    if dt.startswith("+") and "x" in dt[1:]:
                        has_unexport_flag = True
                    if dt.startswith("-") and "p" in dt[1:]:
                        has_print_flag = True
                    continue
                has_eq = "=" in dt
                lhs_d = dt.split("=", 1)[0].rstrip("+").split("[", 1)[0].strip()
                if lhs_d:
                    decl_items.append((lhs_d, has_eq))
            for dv, has_eq in decl_items:
                if has_eq or (has_export_flag and not has_print_flag):
                    allow_ambig_decl = bool(
                        has_eq
                        and has_export_flag
                        and not has_unexport_flag
                        and not has_print_flag
                        and verb in {"declare", "typeset"}
                    )
                    decisions.append(
                        _classify_env_var_name(
                            dv,
                            is_readonly_role,
                            active_role,
                            allow_ambiguous_exec=allow_ambig_decl,
                        )
                    )

        elif verb == "unset":
            is_func_unset = False
            after_dd = False
            unset_vars: list[str] = []
            for ut in rest:
                if not after_dd and ut == "--":
                    after_dd = True
                    continue
                if not after_dd and ut.startswith("-"):
                    if "f" in ut[1:] and "v" not in ut[1:]:
                        is_func_unset = True
                    continue
                unset_vars.append(ut.split("[", 1)[0].strip())
            if not is_func_unset:
                for uv in unset_vars:
                    decisions.append(_classify_env_var_name(uv, is_readonly_role, active_role))

        elif verb == "setx":
            sx_idx = 0
            sx_var = ""
            while sx_idx < len(rest):
                st = rest[sx_idx]
                sl = st.lower()
                if sl in {"/s", "/u", "/p", "/k"}:
                    sx_idx += 2
                    continue
                if sl in {"/m", "/?", "-h", "--help"} or sl.startswith("/"):
                    sx_idx += 1
                    continue
                sx_var = st.split("=", 1)[0].strip()
                break
            if sx_var:
                c_dec, c_rsn = _classify_env_var_name(
                    sx_var, is_readonly_role, active_role, allow_ambiguous_exec=True
                )
                if c_dec == "deny":
                    decisions.append((c_dec, c_rsn))
                elif is_readonly_role:
                    decisions.append(
                        (
                            "deny",
                            f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot run persistent 'setx'.",
                        )
                    )
                else:
                    decisions.append(
                        (
                            "force_ask",
                            f"Persistent Windows environment modification ('setx {sx_var}') requires user confirmation.",
                        )
                    )
            elif is_readonly_role and not any(a.lower() in {"/?", "-h", "--help"} for a in rest):
                decisions.append(
                    (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot run 'setx'.",
                    )
                )

        elif verb == "set":
            s_idx = 0
            saw_prompt_flag = False
            ps_set_var_name = ""
            while s_idx < len(rest):
                st = rest[s_idx]
                sl = st.lower()
                if sl == "/p":
                    saw_prompt_flag = True
                    s_idx += 1
                    continue
                if sl == "/a":
                    s_idx += 1
                    continue
                if sl in {"-name", "-n"} and s_idx + 1 < len(rest):
                    ps_set_var_name = rest[s_idx + 1].strip()
                    s_idx += 2
                    continue
                if sl.startswith(("-name:", "-n:")):
                    ps_set_var_name = st.split(":", 1)[1].strip()
                    s_idx += 1
                    continue
                break
            if saw_prompt_flag and is_readonly_role:
                decisions.append(
                    (
                        "deny",
                        f"Read-Only Role Shell Mutation Violation: Active subagent role '{role_label}' cannot run interactive 'set /p'.",
                    )
                )
            if ps_set_var_name:
                decisions.append(_classify_env_var_name(ps_set_var_name, is_readonly_role, active_role))
            elif s_idx < len(rest):
                rem_set = rest[s_idx:]
                found_eq = False
                for rt in rem_set:
                    if rt.startswith(("-", "+")) and "=" not in rt:
                        break
                    if "=" in rt:
                        lhs_s = rt.split("=", 1)[0].rstrip("+*/%-&|^<>").strip()
                        if lhs_s and not lhs_s.startswith(("-", "+")):
                            decisions.append(
                                _classify_env_var_name(
                                    lhs_s,
                                    is_readonly_role,
                                    active_role,
                                    allow_ambiguous_exec=True,
                                )
                            )
                        found_eq = True
                        break
                if (
                    not found_eq
                    and len(rem_set) >= 2
                    and not rem_set[0].startswith(("-", "+", "/"))
                    and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", rem_set[0])
                ):
                    decisions.append(
                        _classify_env_var_name(rem_set[0], is_readonly_role, active_role)
                    )

        elif verb in {"set-variable", "sv"}:
            sv_name = ""
            sv_i = 0
            while sv_i < len(rest):
                svt = rest[sv_i]
                svl = svt.lower()
                if svl in {"-name", "-n"} and sv_i + 1 < len(rest):
                    sv_name = rest[sv_i + 1].strip()
                    break
                if svl.startswith(("-name:", "-n:")):
                    sv_name = svt.split(":", 1)[1].strip()
                    break
                if svl in {
                    "-value",
                    "-val",
                    "-scope",
                    "-s",
                    "-option",
                    "-opt",
                    "-description",
                    "-desc",
                    "-visibility",
                }:
                    sv_i += 2
                    continue
                if svt.startswith("-"):
                    sv_i += 1
                    continue
                sv_name = svt.strip()
                break
            if sv_name:
                decisions.append(_classify_env_var_name(sv_name, is_readonly_role, active_role))

        elif verb in {
            "set-item",
            "si",
            "new-item",
            "ni",
            "set-content",
            "sc",
            "add-content",
            "ac",
            "remove-item",
            "ri",
            "del",
            "erase",
            "clear-item",
            "cli",
            "clear-content",
            "clc",
        }:
            is_env_set_op = verb in {
                "set-item",
                "si",
                "new-item",
                "ni",
                "set-content",
                "sc",
                "add-content",
                "ac",
            }
            saw_env_drive_only = False
            item_name_arg = ""
            pi = 0
            while pi < len(rest):
                pt = rest[pi]
                pl = pt.lower()
                if pl in {"-name", "-n"} and pi + 1 < len(rest):
                    item_name_arg = rest[pi + 1].strip().strip('"').strip("'")
                    pi += 2
                    continue
                if pl.startswith(("-name:", "-n:")):
                    item_name_arg = pt.split(":", 1)[1].strip().strip('"').strip("'")
                    pi += 1
                    continue
                cand_p = (
                    pt.split(":", 1)[1]
                    if pl.startswith(("-path:", "-literalpath:", "-lp:"))
                    else pt
                )
                cand_p = cand_p.strip().strip('"').strip("'")
                if re.fullmatch(r"env:[/\\]?", cand_p, re.IGNORECASE):
                    saw_env_drive_only = True
                else:
                    m_ep = PS_ENV_PATH_RE.match(cand_p)
                    if m_ep:
                        decisions.append(
                            _classify_env_var_name(
                                m_ep.group(1),
                                is_readonly_role,
                                active_role,
                                allow_ambiguous_exec=is_env_set_op,
                            )
                        )
                    elif re.match(r"^env:", cand_p, re.IGNORECASE):
                        decisions.append(
                            (
                                "deny" if is_readonly_role else "force_ask",
                                f"Dynamic Env: provider modification '{cand_p}' requires confirmation.",
                            )
                        )
                pi += 1
            if saw_env_drive_only and item_name_arg:
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", item_name_arg):
                    decisions.append(
                        _classify_env_var_name(
                            item_name_arg,
                            is_readonly_role,
                            active_role,
                            allow_ambiguous_exec=is_env_set_op,
                        )
                    )
                else:
                    decisions.append(
                        (
                            "deny" if is_readonly_role else "force_ask",
                            f"Dynamic Env: provider item name '{item_name_arg}' requires confirmation.",
                        )
                    )

    return _merge_hook_decisions(decisions)


_PS_ACTION_PREFERENCES = frozenset(
    {"stop", "continue", "silentlycontinue", "ignore", "inquire", "break", "suspend"}
)


def _check_compound_ambiguous_env_exports(
    segments: list[str],
    *,
    posix_quotes: bool,
    is_readonly_role: bool,
    active_role: str = "",
) -> tuple[str, str]:
    if not segments:
        return "allow", ""

    assigned_ambig: dict[str, str] = {}
    exported_ambig: set[str] = set()
    allexport_enabled = False

    def _inspect_seg(raw_s: str, depth: int = 0) -> None:
        nonlocal allexport_enabled
        if depth > 4:
            return
        clean_s = _strip_unquoted_safe_redirects(raw_s, posix_quotes=posix_quotes)
        if not clean_s:
            return
        unwrapped = _unwrap_grouping_segment(clean_s, posix_quotes=posix_quotes)
        if unwrapped is not None:
            if unwrapped:
                _, inner_segs = _mask_quoted_and_split_segments(unwrapped, posix_quotes=posix_quotes)
                for in_s in inner_segs:
                    _inspect_seg(in_s, depth + 1)
            return

        rich = _tokenize_command_segment_rich(clean_s, posix_quotes=posix_quotes)
        if not rich:
            return
        toks = [t for t, _, _ in rich]
        unq = [u for _, _, u in rich]

        lead_assigns: list[str] = []
        k = 0
        while k < len(toks):
            lhs_k = _extract_posix_env_lhs(toks[k])
            if lhs_k is None:
                break
            lead_assigns.append(lhs_k)
            k += 1
        if k >= len(toks):
            for la_name in lead_assigns:
                if la_name.upper() in AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES:
                    assigned_ambig.setdefault(la_name.upper(), la_name)
            return

        v_idx, _, _, _, _ = _consume_leading_env_and_wrappers(
            toks,
            is_readonly_role=is_readonly_role,
            active_role=active_role,
            posix_quotes=posix_quotes,
            token_unquoted=unq,
        )
        if v_idx >= len(toks):
            return
        v = _normalize_cmd_verb(
            toks[v_idx],
            posix_escape=_tok_posix_escape(posix_quotes, unq, v_idx),
        )
        r = toks[v_idx + 1 :]

        if v == "set":
            idx_s = 0
            while idx_s < len(r):
                rt = r[idx_s]
                rl = rt.lower()
                if rt == "--":
                    break
                if rl in {"-o", "--o"}:
                    opt_v = r[idx_s + 1].strip().lower() if idx_s + 1 < len(r) else ""
                    if opt_v == "allexport":
                        allexport_enabled = True
                    idx_s += 2
                    continue
                if rl == "+o":
                    idx_s += 2
                    continue
                if rt.startswith("-") and not rt.startswith("--") and len(rt) > 1 and "=" not in rt:
                    if rl == "-ea" and idx_s + 1 < len(r) and r[idx_s + 1].strip().lower() in _PS_ACTION_PREFERENCES:
                        idx_s += 2
                        continue
                    if all(ch in "abefhkmnptuvxBCEHPT" for ch in rt[1:]) and "a" in rt[1:]:
                        allexport_enabled = True
                idx_s += 1
        elif v == "shopt":
            low_r = [x.lower() for x in r]
            if "allexport" in low_r and any(
                t.startswith("-") and not t.startswith("--") and "s" in t[1:] for t in r
            ):
                allexport_enabled = True
        elif v == "setopt":
            for xt in r:
                xl = xt.lower().replace("_", "")
                if xl == "allexport" or (
                    xt.startswith("-") and not xt.startswith("--") and "a" in xt[1:]
                ):
                    allexport_enabled = True
        elif v == "export":
            after_dd = False
            has_np = False
            for et in r:
                if not after_dd and et == "--":
                    after_dd = True
                    continue
                if not after_dd and et.startswith("-") and "=" not in et:
                    if any(ch in et[1:] for ch in ("n", "p")):
                        has_np = True
                    continue
                lhs_e = et.split("=", 1)[0].rstrip("+").split("[", 1)[0].strip()
                if lhs_e.upper() in AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES and not has_np:
                    exported_ambig.add(lhs_e.upper())
                    if "=" in et:
                        assigned_ambig.setdefault(lhs_e.upper(), lhs_e)
        elif v in {"declare", "typeset", "local", "readonly"}:
            after_dd = False
            has_x = False
            has_plus_x = False
            has_p = False
            for dt in r:
                if not after_dd and dt == "--":
                    after_dd = True
                    continue
                if not after_dd and dt.startswith("-") and "=" not in dt:
                    if "x" in dt[1:]:
                        has_x = True
                    if "p" in dt[1:]:
                        has_p = True
                    continue
                if not after_dd and dt.startswith("+") and "=" not in dt:
                    if "x" in dt[1:]:
                        has_plus_x = True
                    continue
                lhs_d = dt.split("=", 1)[0].rstrip("+").split("[", 1)[0].strip()
                if lhs_d.upper() in AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES:
                    if "=" in dt:
                        assigned_ambig.setdefault(lhs_d.upper(), lhs_d)
                    if has_x and not has_plus_x and not has_p and v in {"declare", "typeset"}:
                        exported_ambig.add(lhs_d.upper())

    for seg_item in segments:
        _inspect_seg(seg_item, 0)

    decisions: list[tuple[str, str]] = []
    for amb_up, orig_name in assigned_ambig.items():
        if allexport_enabled or amb_up in exported_ambig:
            decisions.append(
                _classify_env_var_name(
                    orig_name,
                    is_readonly_role,
                    active_role,
                    allow_ambiguous_exec=True,
                )
            )
    return _merge_hook_decisions(decisions)


def _is_git_exec_config_key(raw_key: str) -> bool:
    k = raw_key.strip().lower()
    if not k:
        return False
    if "uploadpack" in k or "receivepack" in k:
        return True
    if "." not in k:
        return False
    parts = k.split(".")
    sec = parts[0]
    var = parts[-1]
    if sec == "core" and var in {
        "hookspath",
        "fsmonitor",
        "sshcommand",
        "gitproxy",
        "askpass",
        "pager",
        "editor",
    }:
        return True
    if sec == "sequence" and var == "editor":
        return True
    if sec == "diff" and var in {"external", "textconv", "command"}:
        return True
    if sec == "merge" and var == "driver":
        return True
    if sec == "credential" and var == "helper":
        return True
    if sec.startswith("gpg") and var == "program":
        return True
    if sec in {"alias", "filter", "include", "includeif"}:
        return True
    if sec == "protocol" and var == "allow":
        return True
    return False


def _is_git_exec_config_section(raw_sec: str) -> bool:
    s_low = raw_sec.strip().lower()
    if not s_low:
        return False
    if "uploadpack" in s_low or "receivepack" in s_low:
        return True
    s_top = s_low.split(".", 1)[0]
    return (
        s_top
        in {
            "core",
            "sequence",
            "diff",
            "merge",
            "credential",
            "alias",
            "filter",
            "include",
            "includeif",
            "protocol",
        }
        or s_top.startswith("gpg")
    )


def _is_jj_exec_config_key(raw_key: str) -> bool:
    k = raw_key.strip().lower()
    if not k:
        return False
    if k in {
        "ui.editor",
        "ui.diff-editor",
        "ui.merge-editor",
        "ui.pager",
        "ui.diff-formatter",
        "ui.command-wrapper",
        "git.subprocess",
    }:
        return True
    if k.startswith(("merge-tools.", "aliases.", "signing.", "fsmonitor.", "fix.tools.")):
        return True
    key_words = set(re.split(r"[._-]+", k))
    return bool(
        key_words
        & {
            "editor",
            "pager",
            "command",
            "program",
            "wrapper",
            "hook",
            "hooks",
            "ssh",
            "askpass",
            "helper",
        }
    )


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


def _is_vcs_internal_segment(seg: str) -> bool:
    clean = _canonical_segment_name(seg)
    return clean in VCS_INTERNAL_NAMES or bool(VCS_SHORTNAME_RE.fullmatch(clean))


def _is_git_internal_segment(seg: str) -> bool:
    return _is_vcs_internal_segment(seg)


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
    if "\x00" in cand_raw or "%00" in cand_raw.lower():
        return "deny", "NUL byte in deletion target path is strictly denied."

    if PS_REGISTRY_PROVIDER_RE.match(cand_raw):
        return "deny", f"Destructive Windows Registry deletion '{cand_raw}' is strictly denied."

    if PS_FILESYSTEM_PREFIX_RE.match(cand_raw):
        cand_raw = PS_FILESYSTEM_PREFIX_RE.sub("", cand_raw, count=1).strip()
        if not cand_raw:
            return "deny", "Empty PowerShell FileSystem:: deletion target is strictly denied."

    if cand_raw.lower().startswith("file:"):
        if not cand_raw.lower().startswith(("file://", "file:/")):
            return "deny", f"Malformed file: URI deletion target '{cand_raw}' is strictly denied."
        try:
            parsed_del_uri = urllib.parse.urlsplit(cand_raw)
        except Exception:
            return "deny", f"Malformed file: URI deletion target '{cand_raw}' is strictly denied."
        if parsed_del_uri.query or parsed_del_uri.fragment:
            return "deny", f"Ambiguous query/fragment in file: URI deletion target '{cand_raw}' is strictly denied."
        extracted_uri_path = _extract_workspace_path_str(cand_raw, is_windows=True)
        if (
            not extracted_uri_path
            or "\x00" in extracted_uri_path
            or "%00" in extracted_uri_path.lower()
        ):
            return "deny", f"Malformed or unsafe file: URI deletion target '{cand_raw}' is strictly denied."
        m_slash_drive = re.match(r"^/+([A-Za-z])[:|]([/\\].*)?$", extracted_uri_path)
        if m_slash_drive:
            tail_d = m_slash_drive.group(2) if m_slash_drive.group(2) else "/"
            extracted_uri_path = f"{m_slash_drive.group(1)}:{tail_d}"
        elif re.fullmatch(r"[A-Za-z][:|]", extracted_uri_path):
            extracted_uri_path = f"{extracted_uri_path[0]}:/"
        cand_raw = extracted_uri_path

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
    seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)
    for _ in range(5):
        m_m = PS_VAR_ASSIGN_SEG_RE.match(seg_masked)
        m_c = PS_VAR_ASSIGN_SEG_RE.match(clean_seg) if m_m else None
        if not (m_m and m_c):
            break
        seg_masked = seg_masked[m_m.end() :]
        clean_seg = clean_seg[m_c.end() :]
    clean_seg = clean_seg.strip()
    if not clean_seg:
        return False
    rich_cwd = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
    if not rich_cwd:
        return False
    tokens = [t for t, _, _ in rich_cwd]
    tok_unquoted = [u for _, _, u in rich_cwd]
    idx, _, _, _, local_cwd_mutated = _consume_leading_env_and_wrappers(
        tokens,
        posix_quotes=posix_quotes,
        token_unquoted=tok_unquoted,
    )
    if local_cwd_mutated:
        return True
    if idx >= len(tokens):
        return False
    return (
        _normalize_cmd_verb(
            tokens[idx],
            posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, idx),
        )
        in CWD_MUTATING_VERBS
    )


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

    rich_tokens = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
    if not rich_tokens:
        return _merge_hook_decisions(sub_results)
    tokens = [t for t, _, _ in rich_tokens]
    tok_offsets = [off for _, off, _ in rich_tokens]
    tok_unquoted = [u for _, _, u in rich_tokens]

    verb_idx, assigned_env_vars, split_strings, wrapper_decisions, local_cwd_mutated = (
        _consume_leading_env_and_wrappers(
            tokens,
            is_readonly_role=False,
            cwd_mutated=cwd_mutated,
            posix_quotes=posix_quotes,
            token_unquoted=tok_unquoted,
        )
    )
    for w_dec, w_rsn in wrapper_decisions:
        if w_dec == "deny":
            return "deny", w_rsn
        if w_dec != "allow":
            sub_results.append((w_dec, w_rsn))

    env_dec, env_rsn = _scan_env_assignments(
        clean_seg,
        seg_masked,
        tokens,
        verb_idx,
        assigned_env_vars,
        is_readonly_role=False,
        posix_quotes=posix_quotes,
        token_unquoted=tok_unquoted,
    )
    if env_dec == "deny":
        return "deny", env_rsn
    if env_dec != "allow":
        sub_results.append((env_dec, env_rsn))

    for sp_cmd in split_strings:
        s_dec, s_rsn = check_command_line(
            sp_cmd,
            repo_root_str,
            _depth + 1,
            shell_mode=inherited_mode,
            cwd_str=effective_cwd,
            _cwd_mutated=local_cwd_mutated,
        )
        if s_dec == "deny":
            return "deny", s_rsn
        if s_dec != "allow":
            sub_results.append((s_dec, s_rsn))

    m_ps_var_m = PS_VAR_ASSIGN_SEG_RE.match(seg_masked)
    m_ps_var_c = PS_VAR_ASSIGN_SEG_RE.match(clean_seg) if m_ps_var_m else None
    if m_ps_var_m and m_ps_var_c:
        rhs_masked = seg_masked[m_ps_var_m.end() :].strip()
        rhs_clean = clean_seg[m_ps_var_c.end() :].strip()
        if not rhs_masked or PS_PURE_SCALAR_RHS_MASKED_RE.fullmatch(rhs_masked):
            return _merge_hook_decisions(sub_results)
        rhs_res = check_command_line(
            rhs_clean,
            repo_root_str,
            _depth + 1,
            shell_mode=inherited_mode,
            cwd_str=effective_cwd,
            _cwd_mutated=local_cwd_mutated,
        )
        return _merge_hook_decisions([*sub_results, rhs_res])

    if verb_idx >= len(tokens):
        return _merge_hook_decisions(sub_results)

    if verb_idx > 0 and tokens[verb_idx].lstrip().startswith(("(", "{", "$(")):
        rem_sub = clean_seg[tok_offsets[verb_idx] :].strip()
        post_unwrapped = _unwrap_grouping_segment(rem_sub, posix_quotes=posix_quotes)
        if post_unwrapped is not None:
            if not post_unwrapped:
                return _merge_hook_decisions(sub_results)
            pu_res = check_command_line(
                post_unwrapped,
                repo_root_str,
                _depth + 1,
                shell_mode=inherited_mode,
                cwd_str=effective_cwd,
                _cwd_mutated=local_cwd_mutated,
            )
            return _merge_hook_decisions([*sub_results, pu_res])

    raw_w_verb = tokens[verb_idx]
    raw_w_base = _extract_cmd_token_basename(raw_w_verb)
    if "$" in raw_w_base and not re.fullmatch(
        r"\$(?:true|false|null|env:[A-Za-z_][A-Za-z0-9_]*)|\$\{env:[A-Za-z_][A-Za-z0-9_]*\}",
        raw_w_verb,
        re.IGNORECASE,
    ):
        sub_results.append(
            (
                "force_ask",
                f"Dynamic shell variable command execution '{raw_w_verb}' requires explicit user confirmation.",
            )
        )

    verb = _normalize_cmd_verb(
        raw_w_verb,
        posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, verb_idx),
    )
    rest = tokens[verb_idx + 1 :]

    tok_gate_dec, tok_gate_rsn = _check_tokenized_deny_or_force_ask(verb, rest)
    if tok_gate_dec == "deny":
        return "deny", tok_gate_rsn
    if tok_gate_dec != "allow":
        sub_results.append((tok_gate_dec, tok_gate_rsn))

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
                    nested_res = check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=ps_cwd_mutated,
                    )
                    return _merge_hook_decisions([*sub_results, nested_res])
                break
            if _is_pwsh_encoded_flag(low_scan):
                if scan_idx + 1 < len(rest):
                    try:
                        decoded_bytes = base64.b64decode(rest[scan_idx + 1].strip(), validate=True)
                        decoded_cmd = decoded_bytes.decode("utf-16-le")
                    except Exception:
                        return "deny", "Malformed or undecodable PowerShell -EncodedCommand payload."
                    nested_res = check_command_line(
                        decoded_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=ps_cwd_mutated,
                    )
                    return _merge_hook_decisions([*sub_results, nested_res])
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
                    nested_res = check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=ps_cwd_mutated,
                    )
                    return _merge_hook_decisions([*sub_results, nested_res])
                break
            if not low_tok.startswith("-"):
                inner_cmd = " ".join(rest[idx:]).strip()
                if inner_cmd:
                    nested_res = check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=ps_cwd_mutated,
                    )
                    return _merge_hook_decisions([*sub_results, nested_res])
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
                    nested_res = check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="windows",
                        cwd_str=effective_cwd,
                        _cwd_mutated=local_cwd_mutated,
                    )
                    return _merge_hook_decisions([*sub_results, nested_res])
                break
            idx += 1
    elif verb in {"bash", "sh", "zsh"}:
        idx = 0
        while idx < len(rest):
            tok = rest[idx]
            if re.match(r"^-[A-Za-z]*c$", tok):
                if idx + 1 < len(rest):
                    nested_res = check_command_line(
                        rest[idx + 1],
                        repo_root_str,
                        _depth + 1,
                        shell_mode="posix",
                        cwd_str=effective_cwd,
                        _cwd_mutated=local_cwd_mutated,
                    )
                    return _merge_hook_decisions([*sub_results, nested_res])
                break
            m_attached = re.match(r"^-[A-Za-z]*c(.+)$", tok)
            if m_attached:
                nested_res = check_command_line(
                    m_attached.group(1).strip(),
                    repo_root_str,
                    _depth + 1,
                    shell_mode="posix",
                    cwd_str=effective_cwd,
                    _cwd_mutated=local_cwd_mutated,
                )
                return _merge_hook_decisions([*sub_results, nested_res])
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
                    nested_res = check_command_line(
                        inner_cmd,
                        repo_root_str,
                        _depth + 1,
                        shell_mode="posix",
                        cwd_str=effective_cwd,
                        _cwd_mutated=wsl_cwd_mutated,
                    )
                    return _merge_hook_decisions([*sub_results, nested_res])
                break
            if tok.startswith("-"):
                idx += 1
                continue
            inner_cmd = " ".join(rest[idx:]).strip()
            if inner_cmd:
                nested_res = check_command_line(
                    inner_cmd,
                    repo_root_str,
                    _depth + 1,
                    shell_mode="posix",
                    cwd_str=effective_cwd,
                    _cwd_mutated=wsl_cwd_mutated,
                )
                return _merge_hook_decisions([*sub_results, nested_res])
            break
    elif verb in {"npx", "bunx", "npm", "yarn", "pnpm", "bun"}:
        for call_cmd in _extract_js_runner_call_strings(verb, rest):
            if call_cmd.strip():
                nested_res = check_command_line(
                    call_cmd,
                    repo_root_str,
                    _depth + 1,
                    shell_mode="auto",
                    cwd_str=effective_cwd,
                    _cwd_mutated=local_cwd_mutated,
                )
                if nested_res[0] == "deny":
                    return nested_res
                if nested_res[0] != "allow":
                    sub_results.append(nested_res)
    elif verb in {"uv", "uvx", "pipx", "poetry"}:
        py_seg = _extract_py_runner_inner(verb, rest)
        if py_seg is not None and py_seg[0] in {"pkg_exec", "cmd_exec"} and py_seg[1]:
            inner_py_cmd = _format_inner_tokens_command(py_seg[1])
            nested_res = check_command_line(
                inner_py_cmd,
                repo_root_str,
                _depth + 1,
                shell_mode=inherited_mode,
                cwd_str=effective_cwd,
                _cwd_mutated=local_cwd_mutated,
            )
            if nested_res[0] == "deny":
                return nested_res
            if nested_res[0] != "allow":
                sub_results.append(nested_res)

    if verb == "git":
        idx = 0
        git_subcmd = None
        sub_args: list[str] = []
        while idx < len(rest):
            tok = rest[idx]
            low_g = tok.lower()
            if git_subcmd is None:
                if tok == "--":
                    if idx + 1 < len(rest):
                        git_subcmd = rest[idx + 1].lower()
                        sub_args = rest[idx + 2 :]
                    break
                if tok == "-c" or (tok.startswith("-c") and not tok.startswith("--") and len(tok) > 2):
                    kv = (rest[idx + 1] if idx + 1 < len(rest) else "") if tok == "-c" else tok[2:]
                    cfg_k, has_eq_c, cfg_v = kv.partition("=")
                    k_low = cfg_k.strip().lower()
                    v_low = cfg_v.strip().lower()
                    is_safe_quotepath = k_low == "core.quotepath"
                    is_safe_fsmonitor = (
                        k_low == "core.fsmonitor"
                        and has_eq_c
                        and v_low in {"false", "0", "no", "off", ""}
                    )
                    if not (is_safe_quotepath or is_safe_fsmonitor) and _is_git_exec_config_key(k_low):
                        sub_results.append(
                            (
                                "force_ask",
                                f"Git inline execution config override '-c {kv}' requires explicit user confirmation.",
                            )
                        )
                    idx += 2 if tok == "-c" else 1
                    continue
                if low_g == "--config-env" or low_g.startswith("--config-env="):
                    sub_results.append(
                        (
                            "force_ask",
                            f"Git '--config-env' execution mapping '{tok}' requires explicit user confirmation.",
                        )
                    )
                    idx += 2 if low_g == "--config-env" else 1
                    continue
                if low_g == "--exec-path" or low_g.startswith("--exec-path="):
                    sub_results.append(
                        (
                            "force_ask",
                            f"Git '--exec-path' override '{tok}' requires explicit user confirmation.",
                        )
                    )
                    idx += 1
                    continue
                if tok in {"-C", "--git-dir", "--work-tree", "--namespace", "--super-prefix"}:
                    idx += 2
                    continue
                if (
                    tok.startswith("-C") and not tok.startswith("--") and len(tok) > 2
                ) or low_g.startswith(("--git-dir=", "--work-tree=", "--namespace=", "--super-prefix=")):
                    idx += 1
                    continue
                if tok.startswith("-"):
                    idx += 1
                    continue
                git_subcmd = low_g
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
            elif git_subcmd == "update-ref":
                if not any(a.lower() in {"-h", "--help"} for a in flag_args):
                    return "deny", "Direct git ref mutation ('git update-ref') is strictly denied."
            elif git_subcmd == "symbolic-ref":
                if not any(a.lower() in {"-h", "--help"} for a in flag_args):
                    sym_pos: list[str] = []
                    s_i = 0
                    after_dd = False
                    while s_i < len(sub_args):
                        sa = sub_args[s_i]
                        sal = sa.lower()
                        if not after_dd and sa == "--":
                            after_dd = True
                            s_i += 1
                            continue
                        if not after_dd and sa.startswith("-"):
                            if sal in {"-d", "--delete", "--stdin", "-m"} or (
                                sa.startswith("-m") and not sa.startswith("--")
                            ):
                                return "deny", "Mutating 'git symbolic-ref' is strictly denied."
                            if sal in {"-q", "--quiet", "--short", "--recurse", "--no-recurse"}:
                                s_i += 1
                                continue
                            return "deny", f"Unsupported or mutating 'git symbolic-ref' flag '{sa}' is strictly denied."
                        sym_pos.append(sa)
                        s_i += 1
                    if len(sym_pos) != 1:
                        return "deny", "Mutating 'git symbolic-ref' is strictly denied."
            elif git_subcmd == "config":
                if not any(a.lower() in {"-h", "--help"} for a in flag_args):
                    read_cfg_flags = {
                        "--get",
                        "--get-all",
                        "--get-regexp",
                        "--get-urlmatch",
                        "--get-color",
                        "--get-colorbool",
                        "-l",
                        "--list",
                    }
                    write_cfg_flags = {
                        "--add",
                        "--replace-all",
                        "--unset",
                        "--unset-all",
                        "--remove-section",
                        "--rename-section",
                        "-e",
                        "--edit",
                    }
                    two_arg_cfg_flags = {
                        "-f",
                        "--file",
                        "--blob",
                        "-t",
                        "--type",
                        "--default",
                        "--comment",
                    }
                    has_global_or_system = False
                    has_read_flag = False
                    seen_write_flags: set[str] = set()
                    cfg_files: list[str] = []
                    cfg_pos: list[str] = []
                    c_i = 0
                    after_dd = False
                    while c_i < len(sub_args):
                        ca = sub_args[c_i]
                        cal = ca.lower()
                        if not after_dd and ca == "--":
                            after_dd = True
                            c_i += 1
                            continue
                        if not after_dd and ca.startswith("-"):
                            if cal in {"--global", "--system"}:
                                has_global_or_system = True
                                c_i += 1
                                continue
                            if cal in read_cfg_flags:
                                has_read_flag = True
                                c_i += 1
                                continue
                            if cal in write_cfg_flags:
                                seen_write_flags.add(cal)
                                c_i += 1
                                continue
                            if ca == "-f" or cal == "--file":
                                if c_i + 1 < len(sub_args):
                                    cfg_files.append(sub_args[c_i + 1])
                                c_i += 2
                                continue
                            if cal.startswith("--file=") or (
                                ca.startswith("-f") and not ca.startswith("--") and len(ca) > 2
                            ):
                                f_val = ca.split("=", 1)[1] if "=" in ca else ca[2:]
                                cfg_files.append(f_val)
                                c_i += 1
                                continue
                            if cal in two_arg_cfg_flags:
                                c_i += 2
                                continue
                            c_i += 1
                            continue
                        cfg_pos.append(ca)
                        c_i += 1

                    modern_sub = cfg_pos[0].lower() if cfg_pos else ""
                    modern_known = {
                        "list",
                        "get",
                        "set",
                        "unset",
                        "remove-section",
                        "rename-section",
                        "edit",
                    }
                    is_modern = modern_sub in modern_known and not has_read_flag and not seen_write_flags

                    is_readonly_cfg = False
                    if is_modern:
                        if modern_sub in {"list", "get"}:
                            is_readonly_cfg = True
                    else:
                        if has_read_flag and not seen_write_flags:
                            is_readonly_cfg = True
                        elif not has_read_flag and not seen_write_flags and len(cfg_pos) == 1:
                            is_readonly_cfg = True

                    if not is_readonly_cfg:
                        if has_global_or_system:
                            return (
                                "deny",
                                "Global or system git config modification ('git config --global/--system') is strictly denied.",
                            )
                        repo_lex_c = normalize_path(os.path.abspath(repo_root_str))
                        repo_res_c = _clean_resolved_path(Path(repo_root_str))
                        for cf in cfg_files:
                            cf_s = cf.strip()
                            if (
                                not cf_s
                                or cf_s == "~"
                                or cf_s.startswith(("~/", "~\\"))
                                or _is_loopback_admin_share(cf_s)
                                or bool(NT_DEVICE_PREFIX_RE.match(cf_s))
                                or bool(re.match(r"^[A-Za-z]:(?![/\\])", cf_s))
                            ):
                                return (
                                    "deny",
                                    f"Modifying git config file '{cf}' outside repository root is strictly denied.",
                                )
                            cf_p = Path(cf_s) if Path(cf_s).is_absolute() else (Path(effective_cwd) / cf_s)
                            cf_lex = normalize_path(os.path.abspath(str(cf_p)))
                            cf_res = _clean_resolved_path(cf_p)
                            if not (
                                _is_within_prefix(cf_lex, repo_lex_c)
                                and _is_within_prefix(cf_res, repo_res_c)
                            ):
                                return (
                                    "deny",
                                    f"Modifying git config file '{cf}' outside repository root is strictly denied.",
                                )

                        if is_modern:
                            mod_tail = cfg_pos[1:]
                            if modern_sub == "remove-section":
                                if not mod_tail or _is_git_exec_config_section(mod_tail[0]):
                                    return (
                                        "deny",
                                        "Removing a git execution config section is strictly denied.",
                                    )
                            elif modern_sub == "rename-section":
                                if (
                                    len(mod_tail) < 2
                                    or _is_git_exec_config_section(mod_tail[0])
                                    or _is_git_exec_config_section(mod_tail[1])
                                ):
                                    return (
                                        "deny",
                                        "Renaming a git execution config section is strictly denied.",
                                    )
                            elif modern_sub in {"set", "unset"}:
                                target_k = mod_tail[0] if mod_tail else ""
                                if _is_git_exec_config_key(target_k):
                                    return (
                                        "deny",
                                        f"Persistent git execution config mutation ('{target_k}') is strictly denied.",
                                    )
                        else:
                            if "--remove-section" in seen_write_flags:
                                if not cfg_pos or _is_git_exec_config_section(cfg_pos[0]):
                                    return (
                                        "deny",
                                        "Removing a git execution config section is strictly denied.",
                                    )
                            elif "--rename-section" in seen_write_flags:
                                if (
                                    len(cfg_pos) < 2
                                    or _is_git_exec_config_section(cfg_pos[0])
                                    or _is_git_exec_config_section(cfg_pos[1])
                                ):
                                    return (
                                        "deny",
                                        "Renaming a git execution config section is strictly denied.",
                                    )
                            elif "-e" not in seen_write_flags and "--edit" not in seen_write_flags:
                                target_k = cfg_pos[0] if cfg_pos else ""
                                if _is_git_exec_config_key(target_k):
                                    return (
                                        "deny",
                                        f"Persistent git execution config mutation ('{target_k}') is strictly denied.",
                                    )

                        sub_results.append(
                            (
                                "force_ask",
                                "Local git configuration modification requires explicit user confirmation.",
                            )
                        )

    elif verb == "jj":
        idx_jw = 0
        jj_w_sub: str | None = None
        jj_w_tail: list[str] = []
        while idx_jw < len(rest):
            jt_w = rest[idx_jw]
            jtl_w = jt_w.lower()
            if jt_w == "--":
                break
            if jtl_w in {"--config-file"} or jtl_w.startswith("--config-file="):
                return "deny", "Jujutsu '--config-file' external configuration override is strictly denied."
            if jtl_w == "--config" or jtl_w.startswith("--config="):
                kv_j = (
                    jt_w.split("=", 1)[1]
                    if "=" in jt_w
                    else (rest[idx_jw + 1] if idx_jw + 1 < len(rest) else "")
                )
                jk = kv_j.split("=", 1)[0].strip()
                if _is_jj_exec_config_key(jk):
                    return "deny", f"Jujutsu execution config override ('{jk}') is strictly denied."
                idx_jw += 1 if "=" in jt_w else 2
                continue
            if jtl_w == "--config-toml" or jtl_w.startswith("--config-toml="):
                toml_j = (
                    jt_w.split("=", 1)[1]
                    if "=" in jt_w
                    else (rest[idx_jw + 1] if idx_jw + 1 < len(rest) else "")
                )
                for raw_ln in toml_j.splitlines():
                    if "=" in raw_ln:
                        tk = raw_ln.split("=", 1)[0].strip().strip('"').strip("'")
                        if _is_jj_exec_config_key(tk):
                            return "deny", f"Jujutsu execution config override ('{tk}') is strictly denied."
                idx_jw += 1 if "=" in jt_w else 2
                continue
            if jtl_w == "--tool" or jtl_w.startswith("--tool="):
                sub_results.append(
                    ("force_ask", "Jujutsu '--tool' external invocation requires explicit user confirmation.")
                )
                idx_jw += 1 if "=" in jt_w else 2
                continue
            if jt_w == "-R" or jtl_w in {"--repository", "--at-op", "--at-operation", "--color"}:
                idx_jw += 2
                continue
            if jt_w.startswith("-"):
                idx_jw += 1
                continue
            if jj_w_sub is None:
                jj_w_sub = jtl_w
                jj_w_tail = rest[idx_jw + 1 :]
            idx_jw += 1

        if jj_w_sub == "config" and not any(a.lower() in {"-h", "--help"} for a in jj_w_tail):
            jj_cfg_pos = [a for a in jj_w_tail if not a.startswith("-")]
            jj_cfg_act = jj_cfg_pos[0].lower() if jj_cfg_pos else ""
            if jj_cfg_act in {"set", "unset", "edit"}:
                if any(a.lower() == "--user" for a in jj_w_tail):
                    return (
                        "deny",
                        "User-global Jujutsu config modification ('jj config ... --user') is strictly denied.",
                    )
                if jj_cfg_act in {"set", "unset"}:
                    target_jk = jj_cfg_pos[1] if len(jj_cfg_pos) >= 2 else ""
                    if not target_jk or _is_jj_exec_config_key(target_jk):
                        return (
                            "deny",
                            f"Persistent Jujutsu execution config mutation ('{target_jk}') is strictly denied.",
                        )
                sub_results.append(
                    (
                        "force_ask",
                        "Local Jujutsu repository configuration modification requires explicit user confirmation.",
                    )
                )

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
        f_scan = 0
        while f_scan < len(rest):
            fla = low_rest[f_scan]
            if fla in {"-exec", "-execdir", "-ok", "-okdir"}:
                c_start = f_scan + 1
                c_end = c_start
                while c_end < len(rest):
                    rt_end = rest[c_end]
                    if rt_end in {";", "\\;"}:
                        break
                    if rt_end == "+" and (c_end > c_start and rest[c_end - 1] == "{}"):
                        break
                    c_end += 1
                if c_end > c_start:
                    abs_c_start = verb_idx + 1 + c_start
                    abs_c_end = verb_idx + 1 + c_end
                    clause_toks = rest[c_start:c_end]
                    clause_unquoted = tok_unquoted[abs_c_start:abs_c_end]
                    c_v_idx, _, _, _, _ = _consume_leading_env_and_wrappers(
                        clause_toks,
                        is_readonly_role=False,
                        active_role=None,
                        posix_quotes=posix_quotes,
                        token_unquoted=clause_unquoted,
                    )
                    exec_verb = (
                        _normalize_cmd_verb(
                            clause_toks[c_v_idx],
                            posix_escape=_tok_posix_escape(posix_quotes, clause_unquoted, c_v_idx),
                        )
                        if c_v_idx < len(clause_toks)
                        else ""
                    )
                    exec_cwd_mutated = local_cwd_mutated or (fla in {"-execdir", "-okdir"})
                    if exec_verb in DELETION_VERBS or exec_verb == "unlink":
                        has_delete_action = True
                        after_dd_f = False
                        e_i = c_v_idx + 1
                        while e_i < len(clause_toks):
                            et_arg = clause_toks[e_i]
                            et_low = et_arg.lower()
                            if not after_dd_f and et_arg == "--":
                                after_dd_f = True
                                e_i += 1
                                continue
                            if not after_dd_f:
                                if et_low in {"-path", "-literalpath", "-lp"}:
                                    if e_i + 1 < len(clause_toks):
                                        cand_f = clause_toks[e_i + 1]
                                        if cand_f not in {"{}", "%"}:
                                            fd_dec, fd_rsn = _evaluate_single_deletion_target(
                                                cand_f, repo_root_str, effective_cwd, exec_cwd_mutated
                                            )
                                            if fd_dec == "deny":
                                                return "deny", fd_rsn
                                        e_i += 2
                                        continue
                                    e_i += 1
                                    continue
                                if et_low.startswith(("-path:", "-literalpath:", "-lp:")):
                                    cand_f = et_arg.split(":", 1)[1]
                                    if cand_f and cand_f not in {"{}", "%"}:
                                        fd_dec, fd_rsn = _evaluate_single_deletion_target(
                                            cand_f, repo_root_str, effective_cwd, exec_cwd_mutated
                                        )
                                        if fd_dec == "deny":
                                            return "deny", fd_rsn
                                    e_i += 1
                                    continue
                                if exec_verb in {"del", "erase", "rd", "rmdir"} and re.fullmatch(
                                    r"/(?:[sqfp]|a(?::?[rhsda-z+-]+)?)", et_low
                                ):
                                    e_i += 1
                                    continue
                                if et_arg.startswith("-"):
                                    e_i += 1
                                    continue
                            if et_arg not in {"{}", "%", ","}:
                                for part_f in [p.strip().strip('"').strip("'") for p in et_arg.split(",")]:
                                    if part_f and part_f not in {"{}", "%"}:
                                        fd_dec, fd_rsn = _evaluate_single_deletion_target(
                                            part_f, repo_root_str, effective_cwd, exec_cwd_mutated
                                        )
                                        if fd_dec == "deny":
                                            return "deny", fd_rsn
                                        if fd_dec != "allow":
                                            sub_results.append((fd_dec, fd_rsn))
                            e_i += 1

                    slice_start_char = tok_offsets[abs_c_start]
                    slice_end_char = tok_offsets[abs_c_end] if abs_c_end < len(tok_offsets) else len(clean_seg)
                    raw_exec_slice = clean_seg[slice_start_char:slice_end_char].strip()
                    if raw_exec_slice:
                        fe_dec, fe_rsn = check_command_line(
                            raw_exec_slice,
                            repo_root_str,
                            _depth + 1,
                            shell_mode=inherited_mode,
                            cwd_str=effective_cwd,
                            _cwd_mutated=exec_cwd_mutated,
                        )
                        if fe_dec == "deny":
                            return "deny", fe_rsn
                        if fe_dec != "allow":
                            sub_results.append((fe_dec, fe_rsn))

                    if "{}" in clause_toks:
                        non_ph_parts: list[str] = []
                        for k_abs in range(abs_c_start, abs_c_end):
                            if tokens[k_abs] == "{}":
                                continue
                            k_start = tok_offsets[k_abs]
                            k_end = tok_offsets[k_abs + 1] if (k_abs + 1) < len(tok_offsets) else len(clean_seg)
                            piece = clean_seg[k_start:k_end].strip()
                            if piece:
                                non_ph_parts.append(piece)
                        stripped_exec_cmd = " ".join(non_ph_parts).strip()
                        if stripped_exec_cmd:
                            fe2_dec, fe2_rsn = check_command_line(
                                stripped_exec_cmd,
                                repo_root_str,
                                _depth + 1,
                                shell_mode=inherited_mode,
                                cwd_str=effective_cwd,
                                _cwd_mutated=exec_cwd_mutated,
                            )
                            if fe2_dec == "deny":
                                return "deny", fe2_rsn
                            if fe2_dec != "allow":
                                sub_results.append((fe2_dec, fe2_rsn))

                f_scan = c_end + 1
                continue
            f_scan += 1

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
            sub_results.append(("force_ask", "Dynamic deletion via 'find' requires explicit user confirmation."))

    elif verb == "xargs":
        inner_tokens, x_rel_idx = _extract_xargs_command_with_index(rest)
        if inner_tokens:
            x_verb = _normalize_cmd_verb(
                inner_tokens[0],
                posix_escape=_tok_posix_escape(
                    posix_quotes, tok_unquoted, verb_idx + 1 + x_rel_idx
                ),
            )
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
                shell_mode=inherited_mode,
                cwd_str=effective_cwd,
                _cwd_mutated=local_cwd_mutated,
            )
            if x_dec == "deny":
                return "deny", x_rsn
            if x_dec != "allow":
                sub_results.append((x_dec, x_rsn))

    if verb == "agy":
        agy_w_dec, agy_w_rsn = _check_write_role_agy_args(rest)
        if agy_w_dec == "deny":
            return "deny", agy_w_rsn
        if agy_w_dec != "allow":
            sub_results.append((agy_w_dec, agy_w_rsn))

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
            sub_results.append(
                ("force_ask", f"Production-impacting command: {description} requires explicit confirmation.")
            )
            break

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
    comp_amb_dec, comp_amb_rsn = _check_compound_ambiguous_env_exports(
        segments,
        posix_quotes=posix_quotes,
        is_readonly_role=False,
    )
    if comp_amb_dec == "deny":
        return "deny", comp_amb_rsn
    if comp_amb_dec != "allow":
        seg_results.append((comp_amb_dec, comp_amb_rsn))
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
    if not isinstance(cmd, str):
        return "allow", ""
    if "\x00" in cmd:
        return "deny", "NUL byte in CommandLine is strictly denied."
    if not cmd.strip():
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


def _is_symlink_or_junction(p: Path) -> bool:
    try:
        if p.is_symlink():
            return True
    except OSError:
        return True
    if hasattr(os.path, "isjunction"):
        try:
            if os.path.isjunction(p):
                return True
        except OSError:
            return True
    return False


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

    if any(b == "cli-server.lock" for b in (raw_base_clean, lex_base_clean, res_base_clean) if b):
        abs_lock = Path(os.path.abspath(str(target_path)))
        norm_root_boundaries = {
            normalize_path(p).rstrip("/").lower() if os.name == "nt" else normalize_path(p).rstrip("/")
            for p in (*allowed_prefixes, repo_root_str)
            if isinstance(p, str) and p.strip()
        }
        for cand_p in (target_path, abs_lock, *abs_lock.parents):
            cand_norm = normalize_path(str(cand_p)).rstrip("/")
            cand_key = cand_norm.lower() if os.name == "nt" else cand_norm
            if cand_p not in (target_path, abs_lock) and cand_key in norm_root_boundaries:
                break
            if _is_symlink_or_junction(cand_p):
                return (
                    "deny",
                    f"Security Violation: Writing to '{file_name}' via symlink or NTFS junction is strictly denied.",
                )
            if cand_key in norm_root_boundaries:
                break
        try:
            lock_lexists = os.path.lexists(target_path)
        except OSError:
            return "deny", f"Security Violation: Unable to inspect '{file_name}' safely."
        if lock_lexists:
            try:
                lock_st = os.lstat(target_path)
            except OSError:
                return "deny", f"Security Violation: Unable to lstat existing '{file_name}'."
            if not stat.S_ISREG(lock_st.st_mode) or bool(
                getattr(lock_st, "st_file_attributes", 0) & 0x400
            ):
                return (
                    "deny",
                    f"Security Violation: Existing '{file_name}' is not a regular file (or is a reparse point) and cannot be written.",
                )

    if any(
        b in {".env", "secrets", "credentials", "auth.json", "remote_auth.json"}
        for b in (raw_base_clean, lex_base_clean, res_base_clean)
        if b
    ):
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


def _codex_worker_args_require_slash(worker_args: list[str]) -> bool:
    if not worker_args:
        return True
    if all(a in {"-h", "--help"} for a in worker_args):
        return False

    two_arg_global = {
        "--cwd",
        "--codex-bin",
        "--store-dir",
        "--run-budget",
        "--idle-budget",
        "--model",
        "-m",
        "--reasoning",
    }
    eq_global_prefixes = (
        "--cwd=",
        "--codex-bin=",
        "--store-dir=",
        "--run-budget=",
        "--idle-budget=",
        "--model=",
        "--reasoning=",
    )
    subcmd: str | None = None
    sub_tail: list[str] = []
    idx = 0
    saw_help = False
    while idx < len(worker_args):
        tok = worker_args[idx]
        low = tok.lower()
        if tok in {"-h", "--help"}:
            saw_help = True
            idx += 1
            continue
        if low in two_arg_global:
            idx += 2
            continue
        if low.startswith(eq_global_prefixes):
            idx += 1
            continue
        if tok.startswith("-"):
            return True
        subcmd = low
        sub_tail = worker_args[idx + 1 :]
        break

    if subcmd is None:
        return not saw_help

    if subcmd == "preflight":
        preflight_two_arg_local = {
            "--cwd",
            "--codex-bin",
            "--store-dir",
            "--run-budget",
            "--idle-budget",
            "--timeout",
            "--model",
            "-m",
            "--reasoning",
        }
        preflight_eq_local_prefixes = (
            "--cwd=",
            "--codex-bin=",
            "--store-dir=",
            "--run-budget=",
            "--idle-budget=",
            "--timeout=",
            "--model=",
            "-m=",
            "--reasoning=",
        )
        p_idx = 0
        while p_idx < len(sub_tail):
            ptok = sub_tail[p_idx]
            plow = ptok.lower()
            if ptok in {"-h", "--help"}:
                p_idx += 1
                continue
            if plow in preflight_two_arg_local:
                if p_idx + 1 >= len(sub_tail):
                    return True
                p_idx += 2
                continue
            if plow.startswith(preflight_eq_local_prefixes):
                p_idx += 1
                continue
            # Fail-closed on --live-probe, abbreviated --live/--li*, unknown options, or positional args
            return True
        return False

    if subcmd in {"exec", "resume", "review"}:
        if sub_tail and all(a in {"-h", "--help"} for a in sub_tail):
            return False
        return True

    return True


def _command_requires_codex_slash_mode(
    cmd: str, _depth: int, posix_quotes: bool
) -> bool:
    if _depth > 5 or not cmd.strip():
        return False

    _, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_quotes)
    inherited_mode = "posix" if posix_quotes else "windows"

    for seg in segments:
        clean_seg = _strip_unquoted_safe_redirects(seg, posix_quotes=posix_quotes)
        if not clean_seg:
            continue

        unwrapped = _unwrap_grouping_segment(clean_seg, posix_quotes=posix_quotes)
        if unwrapped is not None:
            if unwrapped and _command_requires_codex_slash(
                unwrapped, _depth + 1, shell_mode=inherited_mode
            ):
                return True
            continue

        for sub_expr in _extract_command_substitutions(clean_seg, posix_quotes=posix_quotes):
            if _command_requires_codex_slash(
                sub_expr, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)
        rich_tokens = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
        if not rich_tokens:
            continue
        tokens = [t for t, _, _ in rich_tokens]
        tok_offsets = [off for _, off, _ in rich_tokens]
        tok_unquoted = [u for _, _, u in rich_tokens]

        verb_idx, _, split_strings, _, _ = _consume_leading_env_and_wrappers(
            tokens,
            is_readonly_role=False,
            active_role="",
            posix_quotes=posix_quotes,
            token_unquoted=tok_unquoted,
        )
        for sp_cmd in split_strings:
            if _command_requires_codex_slash(
                sp_cmd, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        m_ps_var_m = PS_VAR_ASSIGN_SEG_RE.match(seg_masked)
        m_ps_var_c = PS_VAR_ASSIGN_SEG_RE.match(clean_seg) if m_ps_var_m else None
        if m_ps_var_m and m_ps_var_c:
            rhs_masked = seg_masked[m_ps_var_m.end() :].strip()
            rhs_clean = clean_seg[m_ps_var_c.end() :].strip()
            if rhs_masked and not PS_PURE_SCALAR_RHS_MASKED_RE.fullmatch(rhs_masked):
                if _command_requires_codex_slash(
                    rhs_clean, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
            continue

        if verb_idx >= len(tokens):
            continue

        if verb_idx > 0 and tokens[verb_idx].lstrip().startswith(("(", "{", "$(")):
            rem_sub = clean_seg[tok_offsets[verb_idx] :].strip()
            post_unwrapped = _unwrap_grouping_segment(rem_sub, posix_quotes=posix_quotes)
            if post_unwrapped is not None:
                if post_unwrapped and _command_requires_codex_slash(
                    post_unwrapped, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
                continue

        raw_verb_tok = tokens[verb_idx]
        verb = _normalize_cmd_verb(
            raw_verb_tok,
            posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, verb_idx),
        )
        rest = tokens[verb_idx + 1 :]
        if not verb or _is_exempt_search_or_echo_or_radio_segment(verb, rest):
            continue

        if _is_codex_worker_script_token(verb) or _is_codex_worker_script_token(raw_verb_tok):
            if _codex_worker_args_require_slash(rest):
                return True
            continue

        if PYTHON_EXEC_RE.match(verb):
            idx_p = 0
            while idx_p < len(rest):
                pt = rest[idx_p]
                if pt == "-":
                    break
                if pt == "-c" or (pt.startswith("-c") and len(pt) > 2):
                    inline_code = (
                        (rest[idx_p + 1] if idx_p + 1 < len(rest) else "")
                        if pt == "-c"
                        else pt[2:]
                    )
                    if (
                        _inline_python_imports_or_executes_worker_bridge(
                            inline_code, ("codex_worker",)
                        )
                        is not None
                    ):
                        return True
                    break
                if pt == "-m" or (pt.startswith("-m") and len(pt) > 2):
                    if pt == "-m":
                        mod_name = rest[idx_p + 1].strip().lower() if idx_p + 1 < len(rest) else ""
                        mod_tail = rest[idx_p + 2 :] if idx_p + 1 < len(rest) else []
                    else:
                        mod_name = pt[2:].strip().strip('"').strip("'").lower()
                        mod_tail = rest[idx_p + 1 :]
                    if mod_name == "codex_worker" or mod_name.endswith(".codex_worker"):
                        if _codex_worker_args_require_slash(mod_tail):
                            return True
                    break
                if pt in {"-X", "-W", "--check-hash-based-pycs"}:
                    idx_p += 2
                    continue
                if pt.startswith("-"):
                    idx_p += 1
                    continue
                if _is_codex_worker_script_token(pt):
                    if _codex_worker_args_require_slash(rest[idx_p + 1 :]):
                        return True
                break
            continue

        if verb in {"powershell", "pwsh"}:
            for scan_idx, scan_tok in enumerate(rest):
                low_scan = scan_tok.lower()
                if low_scan in {"-f", "-file", "/f"}:
                    if scan_idx + 1 < len(rest) and _is_codex_worker_script_token(rest[scan_idx + 1]):
                        if _codex_worker_args_require_slash(rest[scan_idx + 2 :]):
                            return True
                    break
                if _is_pwsh_command_flag(low_scan):
                    inner_cmd = " ".join(rest[scan_idx + 1 :]).strip()
                    if inner_cmd and _command_requires_codex_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                if _is_pwsh_encoded_flag(low_scan) and scan_idx + 1 < len(rest):
                    try:
                        decoded_bytes = base64.b64decode(rest[scan_idx + 1].strip(), validate=True)
                        decoded_cmd = decoded_bytes.decode("utf-16-le")
                    except Exception:
                        return True
                    if _command_requires_codex_slash(
                        decoded_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
            idx_ps = 0
            while idx_ps < len(rest):
                tok_ps = rest[idx_ps]
                low_ps = tok_ps.lower()
                if low_ps in {
                    "-noprofile", "-nop", "-noninteractive", "-noni", "-nologo", "-nol",
                    "-noexit", "-noe", "-sta", "-mta", "-login", "-l",
                }:
                    idx_ps += 1
                    continue
                if low_ps in {
                    "-workingdirectory", "-wd", "-configurationfile", "-settingsfile",
                    "-custompipename", "-configurationname", "-cn", "-config", "-version",
                    "-v", "-executionpolicy", "-ep", "-windowstyle", "-w", "-inputformat",
                    "-if", "-outputformat", "-of",
                }:
                    idx_ps += 2
                    continue
                if low_ps in {"-f", "-file", "/f"} or _is_pwsh_command_flag(low_ps) or _is_pwsh_encoded_flag(low_ps):
                    break
                if not low_ps.startswith("-"):
                    inner_cmd = " ".join(rest[idx_ps:]).strip()
                    if inner_cmd and _command_requires_codex_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_ps += 1
            continue

        if verb == "cmd":
            idx_c = 0
            while idx_c < len(rest):
                tok_c = rest[idx_c]
                low_c = tok_c.lower()
                if low_c in {"/d", "/s", "/q", "/a", "/u"} or low_c.startswith(("/e:", "/v:", "/f:")):
                    idx_c += 1
                    continue
                if low_c in {"/c", "/k"} or (low_c.startswith(("/c", "/k")) and len(tok_c) > 2):
                    inner_parts = rest[idx_c + 1 :] if len(tok_c) == 2 else [tok_c[2:]] + rest[idx_c + 1 :]
                    inner_cmd = " ".join(inner_parts).strip()
                    if inner_cmd and _command_requires_codex_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_c += 1
            continue

        if verb in {"bash", "sh", "zsh"}:
            idx_b = 0
            while idx_b < len(rest):
                tok_b = rest[idx_b]
                if re.match(r"^-[A-Za-z]*c$", tok_b):
                    if idx_b + 1 < len(rest) and _command_requires_codex_slash(
                        rest[idx_b + 1], _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                m_att = re.match(r"^-[A-Za-z]*c(.+)$", tok_b)
                if m_att:
                    if _command_requires_codex_slash(
                        m_att.group(1).strip(), _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_b in {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}:
                    idx_b += 2
                    continue
                if tok_b.startswith(("-", "+")):
                    idx_b += 1
                    continue
                if _is_codex_worker_script_token(tok_b) and _codex_worker_args_require_slash(rest[idx_b + 1 :]):
                    return True
                break
            continue

        if verb == "wsl":
            idx_w = 0
            while idx_w < len(rest):
                tok_w = rest[idx_w]
                if tok_w in {"-d", "--distribution", "-u", "--user", "--cd"}:
                    idx_w += 2
                    continue
                if tok_w in {"-e", "--exec", "--"}:
                    inner_cmd = " ".join(rest[idx_w + 1 :]).strip()
                    if inner_cmd and _command_requires_codex_slash(
                        inner_cmd, _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_w.startswith("-"):
                    idx_w += 1
                    continue
                inner_cmd = " ".join(rest[idx_w:]).strip()
                if inner_cmd and _command_requires_codex_slash(
                    inner_cmd, _depth + 1, shell_mode="posix"
                ):
                    return True
                break
            continue

        if verb in {"npx", "bunx", "npm", "yarn", "pnpm", "bun"}:
            for call_cmd in _extract_js_runner_call_strings(verb, rest):
                if call_cmd.strip() and _command_requires_codex_slash(
                    call_cmd, _depth + 1, shell_mode="auto"
                ):
                    return True
            continue

        if verb in {"uv", "uvx", "pipx", "poetry"}:
            py_seg = _extract_py_runner_inner(verb, rest)
            if py_seg is not None and py_seg[0] in {"pkg_exec", "cmd_exec"} and py_seg[1]:
                if _command_requires_codex_slash(
                    _format_inner_tokens_command(py_seg[1]),
                    _depth + 1,
                    shell_mode=inherited_mode,
                ):
                    return True
            continue

        if verb == "xargs":
            x_toks = _extract_xargs_command(rest)
            if x_toks and _command_requires_codex_slash(
                _format_inner_tokens_command(x_toks),
                _depth + 1,
                shell_mode=inherited_mode,
            ):
                return True
            continue

        if verb == "find":
            f_i = 0
            while f_i < len(rest):
                if rest[f_i].lower() in {"-exec", "-execdir", "-ok", "-okdir"}:
                    end_i = f_i + 1
                    while end_i < len(rest) and rest[end_i] not in {";", "+"}:
                        end_i += 1
                    inner_f = [t for t in rest[f_i + 1 : end_i] if t != "{}"]
                    if inner_f and _command_requires_codex_slash(
                        _format_inner_tokens_command(inner_f),
                        _depth + 1,
                        shell_mode=inherited_mode,
                    ):
                        return True
                    f_i = end_i + 1
                    continue
                f_i += 1

    return False


def _command_requires_codex_slash(
    cmd: str, _depth: int = 0, shell_mode: str = "auto"
) -> bool:
    if not isinstance(cmd, str) or not cmd.strip() or _depth > 5:
        return False
    if shell_mode == "windows":
        return _command_requires_codex_slash_mode(cmd, _depth, posix_quotes=False)
    if shell_mode == "posix":
        return _command_requires_codex_slash_mode(cmd, _depth, posix_quotes=True)
    return _command_requires_codex_slash_mode(
        cmd, _depth, posix_quotes=False
    ) or _command_requires_codex_slash_mode(cmd, _depth, posix_quotes=True)


def check_codex_slash_command_gate(cmd: str, payload: dict) -> tuple[str, str]:
    if not _command_requires_codex_slash(cmd):
        return "allow", ""
    if _has_verified_user_codex_slash(payload):
        return "allow", ""
    return (
        "deny",
        "Slash-Command-Only Policy Violation: 'codex_worker.py' live GPT execution "
        "(exec/resume/review/--live-probe) CANNOT be triggered via natural language conversation. "
        "It requires an explicit '/codex' or '/codex-worker' user slash command.",
    )


def _hermes_worker_args_require_slash(worker_args: list[str]) -> bool:
    if not worker_args:
        return True
    if all(a in {"-h", "--help"} for a in worker_args):
        return False

    two_arg_global = {
        "--cwd",
        "--hermes-bin",
        "--store-dir",
        "--timeout",
        "--idle-timeout",
        "--max-turns",
        "--preset",
        "--provider",
        "--model",
        "-m",
        "--base-url",
        "--reasoning",
        "--profile",
    }
    eq_global_prefixes = (
        "--cwd=",
        "--hermes-bin=",
        "--store-dir=",
        "--timeout=",
        "--idle-timeout=",
        "--max-turns=",
        "--preset=",
        "--provider=",
        "--model=",
        "-m=",
        "--base-url=",
        "--reasoning=",
        "--profile=",
    )
    subcmd: str | None = None
    sub_tail: list[str] = []
    idx = 0
    saw_help = False
    while idx < len(worker_args):
        tok = worker_args[idx]
        low = tok.lower()
        if tok in {"-h", "--help"}:
            saw_help = True
            idx += 1
            continue
        if low in two_arg_global:
            if idx + 1 >= len(worker_args):
                return True
            idx += 2
            continue
        if low.startswith(eq_global_prefixes):
            idx += 1
            continue
        if tok.startswith("-"):
            return True
        subcmd = low
        sub_tail = worker_args[idx + 1 :]
        break

    if subcmd is None:
        return not saw_help

    if subcmd == "preflight":
        preflight_two_arg_local = {
            "--cwd",
            "--hermes-bin",
            "--store-dir",
            "--timeout",
            "--idle-timeout",
            "--max-turns",
            "--preset",
            "--provider",
            "--model",
            "-m",
            "--base-url",
            "--reasoning",
            "--profile",
        }
        preflight_eq_local_prefixes = (
            "--cwd=",
            "--hermes-bin=",
            "--store-dir=",
            "--timeout=",
            "--idle-timeout=",
            "--max-turns=",
            "--preset=",
            "--provider=",
            "--model=",
            "-m=",
            "--base-url=",
            "--reasoning=",
            "--profile=",
        )
        p_idx = 0
        while p_idx < len(sub_tail):
            ptok = sub_tail[p_idx]
            plow = ptok.lower()
            if ptok in {"-h", "--help"} or plow == "--check-local":
                p_idx += 1
                continue
            if plow in preflight_two_arg_local:
                if p_idx + 1 >= len(sub_tail):
                    return True
                p_idx += 2
                continue
            if plow.startswith(preflight_eq_local_prefixes):
                p_idx += 1
                continue
            # Fail-closed on --live-probe, abbreviated --live/--li*, unknown options, or positional args
            return True
        return False

    if subcmd in {"exec", "resume", "review"}:
        if sub_tail and all(a in {"-h", "--help"} for a in sub_tail):
            return False
        return True

    return True


def _command_requires_hermes_slash_mode(
    cmd: str, _depth: int, posix_quotes: bool
) -> bool:
    if _depth > 5 or not cmd.strip():
        return False

    _, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_quotes)
    inherited_mode = "posix" if posix_quotes else "windows"

    for seg in segments:
        clean_seg = _strip_unquoted_safe_redirects(seg, posix_quotes=posix_quotes)
        if not clean_seg:
            continue

        unwrapped = _unwrap_grouping_segment(clean_seg, posix_quotes=posix_quotes)
        if unwrapped is not None:
            if unwrapped and _command_requires_hermes_slash(
                unwrapped, _depth + 1, shell_mode=inherited_mode
            ):
                return True
            continue

        for sub_expr in _extract_command_substitutions(clean_seg, posix_quotes=posix_quotes):
            if _command_requires_hermes_slash(
                sub_expr, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)
        rich_tokens = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
        if not rich_tokens:
            continue
        tokens = [t for t, _, _ in rich_tokens]
        tok_offsets = [off for _, off, _ in rich_tokens]
        tok_unquoted = [u for _, _, u in rich_tokens]

        verb_idx, _, split_strings, _, _ = _consume_leading_env_and_wrappers(
            tokens,
            is_readonly_role=False,
            active_role="",
            posix_quotes=posix_quotes,
            token_unquoted=tok_unquoted,
        )
        for sp_cmd in split_strings:
            if _command_requires_hermes_slash(
                sp_cmd, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        m_ps_var_m = PS_VAR_ASSIGN_SEG_RE.match(seg_masked)
        m_ps_var_c = PS_VAR_ASSIGN_SEG_RE.match(clean_seg) if m_ps_var_m else None
        if m_ps_var_m and m_ps_var_c:
            rhs_masked = seg_masked[m_ps_var_m.end() :].strip()
            rhs_clean = clean_seg[m_ps_var_c.end() :].strip()
            if rhs_masked and not PS_PURE_SCALAR_RHS_MASKED_RE.fullmatch(rhs_masked):
                if _command_requires_hermes_slash(
                    rhs_clean, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
            continue

        if verb_idx >= len(tokens):
            continue

        if verb_idx > 0 and tokens[verb_idx].lstrip().startswith(("(", "{", "$(")):
            rem_sub = clean_seg[tok_offsets[verb_idx] :].strip()
            post_unwrapped = _unwrap_grouping_segment(rem_sub, posix_quotes=posix_quotes)
            if post_unwrapped is not None:
                if post_unwrapped and _command_requires_hermes_slash(
                    post_unwrapped, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
                continue

        raw_verb_tok = tokens[verb_idx]
        verb = _normalize_cmd_verb(
            raw_verb_tok,
            posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, verb_idx),
        )
        rest = tokens[verb_idx + 1 :]
        if not verb or _is_exempt_search_or_echo_or_radio_segment(verb, rest):
            continue

        if _is_hermes_worker_script_token(verb) or _is_hermes_worker_script_token(raw_verb_tok):
            if _hermes_worker_args_require_slash(rest):
                return True
            continue

        if PYTHON_EXEC_RE.match(verb):
            idx_p = 0
            while idx_p < len(rest):
                pt = rest[idx_p]
                if pt == "-":
                    break
                if pt == "-c" or (pt.startswith("-c") and len(pt) > 2):
                    inline_code = (
                        (rest[idx_p + 1] if idx_p + 1 < len(rest) else "")
                        if pt == "-c"
                        else pt[2:]
                    )
                    if (
                        _inline_python_imports_or_executes_worker_bridge(
                            inline_code, ("hermes_worker",)
                        )
                        is not None
                    ):
                        return True
                    break
                if pt == "-m" or (pt.startswith("-m") and len(pt) > 2):
                    if pt == "-m":
                        mod_name = rest[idx_p + 1].strip().lower() if idx_p + 1 < len(rest) else ""
                        mod_tail = rest[idx_p + 2 :] if idx_p + 1 < len(rest) else []
                    else:
                        mod_name = pt[2:].strip().strip('"').strip("'").lower()
                        mod_tail = rest[idx_p + 1 :]
                    if mod_name == "hermes_worker" or mod_name.endswith(".hermes_worker"):
                        if _hermes_worker_args_require_slash(mod_tail):
                            return True
                    break
                if pt in {"-X", "-W", "--check-hash-based-pycs"}:
                    idx_p += 2
                    continue
                if pt.startswith("-"):
                    idx_p += 1
                    continue
                if _is_hermes_worker_script_token(pt):
                    if _hermes_worker_args_require_slash(rest[idx_p + 1 :]):
                        return True
                break
            continue

        if verb in {"powershell", "pwsh"}:
            for scan_idx, scan_tok in enumerate(rest):
                low_scan = scan_tok.lower()
                if low_scan in {"-f", "-file", "/f"}:
                    if scan_idx + 1 < len(rest) and _is_hermes_worker_script_token(rest[scan_idx + 1]):
                        if _hermes_worker_args_require_slash(rest[scan_idx + 2 :]):
                            return True
                    break
                if _is_pwsh_command_flag(low_scan):
                    inner_cmd = " ".join(rest[scan_idx + 1 :]).strip()
                    if inner_cmd and _command_requires_hermes_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                if _is_pwsh_encoded_flag(low_scan) and scan_idx + 1 < len(rest):
                    try:
                        decoded_bytes = base64.b64decode(rest[scan_idx + 1].strip(), validate=True)
                        decoded_cmd = decoded_bytes.decode("utf-16-le")
                    except Exception:
                        return True
                    if _command_requires_hermes_slash(
                        decoded_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
            idx_ps = 0
            while idx_ps < len(rest):
                tok_ps = rest[idx_ps]
                low_ps = tok_ps.lower()
                if low_ps in {
                    "-noprofile", "-nop", "-noninteractive", "-noni", "-nologo", "-nol",
                    "-noexit", "-noe", "-sta", "-mta", "-login", "-l",
                }:
                    idx_ps += 1
                    continue
                if low_ps in {
                    "-workingdirectory", "-wd", "-configurationfile", "-settingsfile",
                    "-custompipename", "-configurationname", "-cn", "-config", "-version",
                    "-v", "-executionpolicy", "-ep", "-windowstyle", "-w", "-inputformat",
                    "-if", "-outputformat", "-of",
                }:
                    idx_ps += 2
                    continue
                if low_ps in {"-f", "-file", "/f"} or _is_pwsh_command_flag(low_ps) or _is_pwsh_encoded_flag(low_ps):
                    break
                if not low_ps.startswith("-"):
                    inner_cmd = " ".join(rest[idx_ps:]).strip()
                    if inner_cmd and _command_requires_hermes_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_ps += 1
            continue

        if verb == "cmd":
            idx_c = 0
            while idx_c < len(rest):
                tok_c = rest[idx_c]
                low_c = tok_c.lower()
                if low_c in {"/d", "/s", "/q", "/a", "/u"} or low_c.startswith(("/e:", "/v:", "/f:")):
                    idx_c += 1
                    continue
                if low_c in {"/c", "/k"} or (low_c.startswith(("/c", "/k")) and len(tok_c) > 2):
                    inner_parts = rest[idx_c + 1 :] if len(tok_c) == 2 else [tok_c[2:]] + rest[idx_c + 1 :]
                    inner_cmd = " ".join(inner_parts).strip()
                    if inner_cmd and _command_requires_hermes_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_c += 1
            continue

        if verb in {"bash", "sh", "zsh"}:
            idx_b = 0
            while idx_b < len(rest):
                tok_b = rest[idx_b]
                if re.match(r"^-[A-Za-z]*c$", tok_b):
                    if idx_b + 1 < len(rest) and _command_requires_hermes_slash(
                        rest[idx_b + 1], _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                m_att = re.match(r"^-[A-Za-z]*c(.+)$", tok_b)
                if m_att:
                    if _command_requires_hermes_slash(
                        m_att.group(1).strip(), _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_b in {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}:
                    idx_b += 2
                    continue
                if tok_b.startswith(("-", "+")):
                    idx_b += 1
                    continue
                if _is_hermes_worker_script_token(tok_b) and _hermes_worker_args_require_slash(rest[idx_b + 1 :]):
                    return True
                break
            continue

        if verb == "wsl":
            idx_w = 0
            while idx_w < len(rest):
                tok_w = rest[idx_w]
                if tok_w in {"-d", "--distribution", "-u", "--user", "--cd"}:
                    idx_w += 2
                    continue
                if tok_w in {"-e", "--exec", "--"}:
                    inner_cmd = " ".join(rest[idx_w + 1 :]).strip()
                    if inner_cmd and _command_requires_hermes_slash(
                        inner_cmd, _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_w.startswith("-"):
                    idx_w += 1
                    continue
                inner_cmd = " ".join(rest[idx_w:]).strip()
                if inner_cmd and _command_requires_hermes_slash(
                    inner_cmd, _depth + 1, shell_mode="posix"
                ):
                    return True
                break
            continue

        if verb in {"npx", "bunx", "npm", "yarn", "pnpm", "bun"}:
            for call_cmd in _extract_js_runner_call_strings(verb, rest):
                if call_cmd.strip() and _command_requires_hermes_slash(
                    call_cmd, _depth + 1, shell_mode="auto"
                ):
                    return True
            continue

        if verb in {"uv", "uvx", "pipx", "poetry"}:
            py_seg = _extract_py_runner_inner(verb, rest)
            if py_seg is not None and py_seg[0] in {"pkg_exec", "cmd_exec"} and py_seg[1]:
                if _command_requires_hermes_slash(
                    _format_inner_tokens_command(py_seg[1]),
                    _depth + 1,
                    shell_mode=inherited_mode,
                ):
                    return True
            continue

        if verb == "xargs":
            x_toks = _extract_xargs_command(rest)
            if x_toks and _command_requires_hermes_slash(
                _format_inner_tokens_command(x_toks),
                _depth + 1,
                shell_mode=inherited_mode,
            ):
                return True
            continue

        if verb == "find":
            f_i = 0
            while f_i < len(rest):
                if rest[f_i].lower() in {"-exec", "-execdir", "-ok", "-okdir"}:
                    end_i = f_i + 1
                    while end_i < len(rest) and rest[end_i] not in {";", "+"}:
                        end_i += 1
                    inner_f = [t for t in rest[f_i + 1 : end_i] if t != "{}"]
                    if inner_f and _command_requires_hermes_slash(
                        _format_inner_tokens_command(inner_f),
                        _depth + 1,
                        shell_mode=inherited_mode,
                    ):
                        return True
                    f_i = end_i + 1
                    continue
                f_i += 1

    return False


def _command_requires_hermes_slash(
    cmd: str, _depth: int = 0, shell_mode: str = "auto"
) -> bool:
    if not isinstance(cmd, str) or not cmd.strip() or _depth > 5:
        return False
    if shell_mode == "windows":
        return _command_requires_hermes_slash_mode(cmd, _depth, posix_quotes=False)
    if shell_mode == "posix":
        return _command_requires_hermes_slash_mode(cmd, _depth, posix_quotes=True)
    return _command_requires_hermes_slash_mode(
        cmd, _depth, posix_quotes=False
    ) or _command_requires_hermes_slash_mode(cmd, _depth, posix_quotes=True)


def check_hermes_slash_command_gate(cmd: str, payload: dict) -> tuple[str, str]:
    if not _command_requires_hermes_slash(cmd):
        return "allow", ""
    if _has_verified_user_hermes_slash(payload):
        return "allow", ""
    return (
        "deny",
        "Slash-Command-Only Policy Violation: 'hermes_worker.py' live inference execution "
        "(exec/resume/review/--live-probe) CANNOT be triggered via natural language conversation. "
        "It requires an explicit '/hermes' or '/hermes-worker' user slash command.",
    )


def main() -> int:
    try:
        try:
            payload = load_input_strict()
        except HookPayloadError as e:
            respond_pre_tool_decision("deny", f"Fail-closed PreToolUse input error: {e}")
            return 0

        if not isinstance(payload, dict):
            respond_pre_tool_decision(
                "deny", "Fail-closed PreToolUse input error: payload must be a JSON object."
            )
            return 0

        tool_call = payload.get("toolCall")
        if not isinstance(tool_call, dict):
            respond_pre_tool_decision(
                "deny",
                "Fail-closed PreToolUse schema error: 'toolCall' must be a JSON object.",
            )
            return 0

        raw_name = tool_call.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            respond_pre_tool_decision(
                "deny",
                "Fail-closed PreToolUse schema error: 'toolCall.name' must be a non-empty string.",
            )
            return 0

        raw_args = tool_call.get("args")
        if raw_args is not None and not isinstance(raw_args, dict):
            respond_pre_tool_decision(
                "deny",
                "Fail-closed PreToolUse schema error: 'toolCall.args' must be a JSON object or null.",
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
            respond_pre_tool_decision(decision, reason)
        elif tool_name_low == "define_subagent":
            decision, reason = check_define_subagent_invocation(args, payload)
            respond_pre_tool_decision(decision, reason)
        elif tool_name_low == "swarm":
            decision, reason = check_swarm_invocation(args, payload)
            respond_pre_tool_decision(decision, reason)
        elif tool_name_low == "run_command":
            raw_cmd = args.get("CommandLine", "")
            if raw_cmd is None:
                cmd = ""
            elif not isinstance(raw_cmd, str):
                respond_pre_tool_decision(
                    "deny",
                    "Fail-closed PreToolUse schema error: 'CommandLine' must be a string.",
                )
                return 0
            else:
                cmd = raw_cmd
            if "\x00" in cmd:
                respond_pre_tool_decision("deny", "NUL byte in CommandLine is strictly denied.")
                return 0
            raw_cwd = payload.get("cwd")
            effective_cwd = raw_cwd.strip() if isinstance(raw_cwd, str) and raw_cwd.strip() else repo_root_str
            codex_slash_dec, codex_slash_rsn = check_codex_slash_command_gate(cmd, payload)
            if codex_slash_dec != "allow":
                respond_pre_tool_decision(codex_slash_dec, codex_slash_rsn)
                return 0
            hermes_slash_dec, hermes_slash_rsn = check_hermes_slash_command_gate(cmd, payload)
            if hermes_slash_dec != "allow":
                respond_pre_tool_decision(hermes_slash_dec, hermes_slash_rsn)
                return 0
            active_role = _resolve_active_role(payload)
            if active_role in READ_ONLY_ROLES:
                ro_decision, ro_reason = check_readonly_role_command(cmd, active_role)
                if ro_decision != "allow":
                    respond_pre_tool_decision(ro_decision, ro_reason)
            decision, reason = check_command_line(cmd, repo_root_str, cwd_str=effective_cwd)
            respond_pre_tool_decision(decision, reason)
        elif tool_name_low in FILE_WRITE_TOOLS:
            active_role = _resolve_active_role(payload)
            if active_role in READ_ONLY_ROLES:
                respond_pre_tool_decision(
                    "deny",
                    f"Read-Only Role Boundary Violation: Active subagent role '{active_role}' is strictly read-only and cannot call '{tool_name}'.",
                )
            decision, reason = check_file_write(
                tool_name_low, args, repo_root_str, allowed_prefixes, payload=payload
            )
            respond_pre_tool_decision(decision, reason)
        elif tool_name_low == "invoke_subagent":
            decision, reason = check_subagent_invocation(args, payload)
            respond_pre_tool_decision(decision, reason)
        else:
            respond_pre_tool_decision("allow", "")

        return 0
    except SystemExit:
        raise
    except BaseException as exc:
        log_stderr(f"Unhandled PreToolUse error: {type(exc).__name__}: {exc}")
        respond_pre_tool_decision(
            "deny",
            f"Fail-closed PreToolUse guard: unhandled {type(exc).__name__}: {exc}",
        )
        return 0


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as exc:
        respond_pre_tool_decision(
            "deny",
            f"Fail-closed PreToolUse guard: unhandled {type(exc).__name__}: {exc}",
        )
