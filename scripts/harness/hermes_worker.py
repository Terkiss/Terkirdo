#!/usr/bin/env python3
"""
Helium-Controlled Multi-Provider & Local Dual-GPU Hermes Agent Worker Bridge.

100% Python standard-library CLI bridge driving `hermes chat -Q --format stream-json --source tool`
across `preflight`, `exec`, `resume`, and `review` with:
- Repo-stripped PATH & native binary discovery (`>= 1.0.0`, `.cmd`/`.bat` shim & PE `MZ` defense, CVE-2024-24576)
- Gateway CLI flag immunity (never emits `--no-restore-cwd` or `--run-budget`; uses `--in <cwd>` & `--query-file -`)
- Unified multi-provider frontier (`auto`, `coral*`, `deepseek*`, `qwen*`, `gpt*`, `luna*`) + local dual-GPU (`iq4`, `12g`, `8g`) routing
- Global CoralBricks single-concurrency (`Concurrency = 1`) FIFO serialization lock (`provider_coralbricks_concurrency_1.lock`)
- Python 3.14 literal loopback `--base-url` SSRF guard (`127.0.0.1` / `::1`, explicit port `1..65535`, CWE-918)
- Fast `< 1.5s` offline local `llama-server` health/model verification (`ProxyHandler({})`, `timeout=0.5s`, zero silent swap)
- Child environment scrubbing (`HERMES_*`, `ANTIGRAVITY_*`, `XAI_*` on read-only/review, isolated scratch `HERMES_HOME` on `custom`)
- Non-breakaway Win32 Job Object (`0x2000 | 0x0400`, omitting `0x800`/`0x1000` `BREAKAWAY_OK`) attached before stdin write
- Real-time `StreamJsonEmitter` NDJSON parser + `T12` zero-tool (`read-only`/`review`) & allowlist (`workspace-write`) kill-switch
- Out-of-repo atomic session persistence (`O_CREAT | O_EXCL` locks, frozen `resume` policy replay, max 3 rounds)
- Mandatory pre/post SHA-256 protected-surface (incl. `hermes_disasm.py` & `hermes_guest.py`), VCS, reparse/hardlink,
  post-kill `0.5s` quiescence double-audit, and `--allowed-file` enforcement
- Single-line 7-bit ASCII-safe JSON / IETF RFC 9457 Problem Details stdout envelope (`<= 16,384` UTF-8 bytes)
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import codecs
import collections
import ctypes
import hashlib
import importlib
import ipaddress
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

_HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if _HARNESS_DIR not in sys.path:
    sys.path.append(_HARNESS_DIR)
_met = importlib.import_module("multi_engine_telemetry")

SCHEMA_VERSION = 1
MIN_HERMES_VERSION = (1, 0, 0)

MAX_ENVELOPE_BYTES = 16384
MAX_LAST_MESSAGE_BYTES = 8192
MAX_STDERR_EXCERPT_BYTES = 1024
MAX_REVIEW_DIFF_BYTES = 96 * 1024

STDOUT_RING_MAX_BYTES = 512 * 1024
STDERR_RING_MAX_BYTES = 256 * 1024
MAX_LINE_BYTES = 256 * 1024

MAX_RESUME_ROUNDS = 3
SESSION_IDLE_TTL_SECONDS = 1800.0
SESSION_LOCK_STALE_SECONDS = 720.0
POST_KILL_QUIESCENCE_SECONDS = 0.5
DEFAULT_LOCAL_BASE_URL = "http://127.0.0.1:8899/v1"
LOCAL_PROBE_TIMEOUT_SECONDS = 0.5

CORALBRICKS_DEFAULT_PROFILE = "uc790-ub3d9-01-ud300"
CORALBRICKS_DEFAULT_PROVIDER = "coralbricks"
CORALBRICKS_DEFAULT_MODEL = "deepseek-v4.1-flash-abliterated-value"
CORALBRICKS_DEFAULT_REASONING = "max"
CORALBRICKS_CONCURRENCY_LOCK_NAME = "provider_coralbricks_concurrency_1.klock"
CORALBRICKS_LOCK_POLL_SECONDS = 0.05

MODE_BUDGETS: dict[str, tuple[float, float, float]] = {
    # mode -> (default_wall_s, max_wall_s, default_idle_s)
    "preflight": (20.0, 60.0, 15.0),
    "review": (180.0, 600.0, 90.0),
    "exec": (300.0, 900.0, 150.0),
    "resume": (240.0, 900.0, 150.0),
}

HIGH_REASONING_EFFORTS: frozenset[str] = frozenset({"xhigh", "max", "ultra"})
HIGH_REASONING_WORKSPACE_WRITE_DEFAULT_TURNS: int = 48
HIGH_REASONING_MODE_BUDGETS: dict[tuple[str, str], tuple[float, float, float]] = {
    # (mode, sandbox) -> (default_wall_s, max_wall_s, default_idle_s)
    ("preflight", "read-only"): (20.0, 60.0, 15.0),
    ("review", "read-only"): (360.0, 600.0, 240.0),
    ("exec", "read-only"): (360.0, 900.0, 240.0),
    ("exec", "workspace-write"): (600.0, 900.0, 300.0),
    ("resume", "read-only"): (360.0, 900.0, 240.0),
    ("resume", "workspace-write"): (480.0, 900.0, 300.0),
}

VALID_REASONING_LEVELS = frozenset(
    {"none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"}
)
VALID_SANDBOX_MODES = frozenset({"read-only", "workspace-write"})
ALLOWED_WORKSPACE_WRITE_TOOLSETS = frozenset({"file", "terminal"})
ALLOWED_WORKSPACE_WRITE_TOOLS = frozenset(
    {"read_file", "write_file", "patch", "search_files", "terminal", "process_manage"}
)
FORBIDDEN_SHIM_EXTENSIONS = frozenset({".cmd", ".bat", ".ps1", ".com"})

SESSION_SLUG_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
HERMES_SESSION_ID_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
STDERR_SESSION_ID_RE = re.compile(
    r"(?m)^[ \t]*(?:Session|session_id):[ \t]*([A-Za-z0-9][A-Za-z0-9._:-]{0,127})[ \t]*\r?$"
)
SEMVER_RE = re.compile(r"\bv?(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.-]+)?\b")
NT_DEVICE_PREFIX_RE = re.compile(r"^(?:\\\\[?.]\\|//[?.]/|\\\?\?\\|/\?\?/)")
LITERAL_LOOPBACK_NETLOC_RE = re.compile(r"\A(127\.0\.0\.1|\[::1\]):([0-9]{1,5})\Z")

ANSI_CSI_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")
ANSI_OSC_RE = re.compile(r"\x1B\][^\x07\x1B]*(?:\x07|\x1B\\)")
FENCED_JSON_RE = re.compile(r"\A```(?:json)?\s*([\s\S]*?)\s*```\Z", re.IGNORECASE)

WINDOWS_RESERVED_STEMS = frozenset(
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
VCS_INTERNAL_SEGMENTS = frozenset({".git", ".jj", ".hg", ".svn"})
VCS_SHORTNAME_RE = re.compile(r"^(?:git|jj|hg|svn)~\d+$", re.IGNORECASE)

PERMANENT_PROTECTED_FILES = (
    ".gitmodules",
    "AGENTS.md",
    "GEMINI.md",
    "Terukirdo_Protocol_v6.1.md",
    "MEMORY.md",
    "scripts/hermes_disasm.py",
    "scripts/hermes_guest.py",
)
PERMANENT_PROTECTED_DIRS = (
    ".agents",
    "scripts/harness",
)

FORBIDDEN_CLI_FLAGS = frozenset(
    {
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
)

STRIPPED_ENV_EXACT = frozenset(
    {
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GITLAB_TOKEN",
        "NPM_TOKEN",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_ACCESS_KEY_ID",
        "NODE_OPTIONS",
        "NODE_PATH",
        "PSMODULEPATH",
        "BASH_ENV",
        "ENV",
        "PROMPT_COMMAND",
        "DOTNET_STARTUP_HOOKS",
    }
)
STRIPPED_ENV_PREFIXES = (
    "HERMES_",
    "ANTIGRAVITY_",
    "AWS_",
    "AZURE_",
    "GOOGLE_",
    "GEMINI_",
    "GIT_",
    "PYTHON",
    "LD_",
    "DYLD_",
    "BASH_FUNC_",
    "COR_PROFILER",
    "CORECLR_PROFILER",
)
SECRET_ENV_HINT_TOKENS = (
    "KEY",
    "TOKEN",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "CREDENTIAL",
    "CSRF",
    "AUTH",
)

CLEAN_OS_ENV_ALLOWLIST = frozenset(
    {
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "USERPROFILE",
        "HOMEDRIVE",
        "HOMEPATH",
        "APPDATA",
        "LOCALAPPDATA",
        "PROGRAMDATA",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROGRAMW6432",
        "COMMONPROGRAMFILES",
        "COMMONPROGRAMFILES(X86)",
        "COMMONPROGRAMW6432",
        "ALLUSERSPROFILE",
        "PUBLIC",
        "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE",
        "PROCESSOR_IDENTIFIER",
        "PROCESSOR_LEVEL",
        "PROCESSOR_REVISION",
        "OS",
        "USERNAME",
        "USERDOMAIN",
        "COMPUTERNAME",
        "HOME",
        "USER",
        "LOGNAME",
        "SHELL",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "TZ",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
        "XDG_STATE_HOME",
        "XDG_RUNTIME_DIR",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "ALL_PROXY",
        "OPENAI_BASE_URL",
        "OPENAI_ORG_ID",
        "OPENAI_PROJECT_ID",
    }
)

CLOUD_PROVIDER_API_KEY_ALLOWLIST = frozenset(
    {
        "OPENAI_API_KEY",
        "CODEX_API_KEY",
        "ALIBABA_CODING_PLAN_API_KEY",
        "ALIBABA_TOKEN_PLAN_API_KEY",
        "DASHSCOPE_API_KEY",
        "DEEPSEEK_API_KEY",
        "OPENROUTER_API_KEY",
        "ANTHROPIC_API_KEY",
        "CORALBRICKS_API_KEY",
        "CORAL_SUBSCRIPTION_KEY",
    }
)

SECRET_REDACTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"-----BEGIN [A-Z0-9 _-]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 _-]*PRIVATE KEY-----"
    ),
    re.compile(r"-----BEGIN [A-Z0-9 _-]*PRIVATE KEY-----[^\r\n]*"),
    re.compile(r"(?i)\bBearer\s+[^\s\"',;)}\]]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bxai-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
)

AUTH_ERROR_RE = re.compile(
    r"(?i)(?:\b401\b|\b403\b\s*forbidden|unauthorized|invalid[ _-]?api[ _-]?key|not logged in|"
    r"authentication failed|missing api key|api key not configured|login required|token expired)"
)
QUOTA_ERROR_RE = re.compile(
    r"(?i)(?:\b429\b|rate[ _-]?limit(?:ed)?|too many requests|insufficient_quota|"
    r"quota[ _-]?exceeded|exceeded your current quota|usage limit|billing hard limit|"
    r"credit balance|token limit|out of quota)"
)
CONNECTION_OR_MODEL_UNAVAILABLE_RE = re.compile(
    r"(?i)(?:connection refused|connection error|connect timeout|network unreachable|"
    r"name or service not known|failed to establish a new connection|econnrefused|"
    r"service unavailable|\b503\b|model[ _-]?not[ _-]?found|unknown provider|provider unavailable)"
)

EMBEDDED_REVIEW_VERDICT_SCHEMA: dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "HermesReviewVerdict",
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "REWORK_REQUIRED"]},
        "summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "severity": {"type": "string", "enum": ["P1", "P2", "P3"]},
                    "violated_contract": {"type": "string"},
                    "concrete_trigger": {"type": "string"},
                    "file_path": {"type": "string"},
                    "line_number": {"type": ["integer", "null"]},
                    "material_consequence": {"type": "string"},
                },
                "required": [
                    "severity",
                    "violated_contract",
                    "concrete_trigger",
                    "file_path",
                    "line_number",
                    "material_consequence",
                ],
            },
        },
    },
    "required": ["verdict", "summary", "findings"],
}

FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 0x00000400
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
JOB_OBJECT_EXTENDED_LIMIT_INFO_CLASS = 9
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
ERROR_ACCESS_DENIED = 5


class HermesWorkerError(Exception):
    """Structured RFC 9457 error carrying exit_code, HTTP status, and problem slug."""

    def __init__(
        self,
        *,
        problem: str,
        title: str,
        detail: str,
        status: int,
        exit_code: int,
        retryable: bool = False,
        unavailable_tag: str | None = None,
        violations: list[dict[str, str]] | None = None,
        changed_files: list[str] | None = None,
        stderr_excerpt: str = "",
        hermes_session_id: str | None = None,
        retry_after_sec: int | None = None,
    ) -> None:
        if unavailable_tag and "[HERMES_WORKER_UNAVAILABLE:" not in detail:
            detail = f"[HERMES_WORKER_UNAVAILABLE: {unavailable_tag}] {detail}"
        super().__init__(detail)
        self.problem = problem
        self.title = title
        self.detail = detail
        self.status = status
        self.exit_code = exit_code
        self.retryable = retryable
        self.unavailable_tag = unavailable_tag
        self.violations = list(violations or [])
        self.changed_files = list(changed_files or [])
        self.stderr_excerpt = stderr_excerpt
        self.hermes_session_id = hermes_session_id
        self.retry_after_sec = retry_after_sec


class _HermesArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> None:  # type: ignore[override]
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid CLI arguments",
            detail=message,
            status=400,
            exit_code=1,
            retryable=False,
        )


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            "HTTP redirects are forbidden on local loopback probe",
            headers,
            fp,
        )


class ByteRingBuffer:
    """Bounded byte ring buffer preserving the most recent `max_bytes` bytes."""

    def __init__(self, max_bytes: int) -> None:
        self.max_bytes = max_bytes
        self._chunks: collections.deque[bytes] = collections.deque()
        self._size = 0
        self._lock = threading.Lock()

    def append(self, data: bytes) -> None:
        if not data:
            return
        with self._lock:
            if len(data) >= self.max_bytes:
                self._chunks.clear()
                tail = data[-self.max_bytes :]
                self._chunks.append(tail)
                self._size = len(tail)
                return
            self._chunks.append(data)
            self._size += len(data)
            while self._size > self.max_bytes and self._chunks:
                excess = self._size - self.max_bytes
                head = self._chunks[0]
                if len(head) <= excess:
                    self._chunks.popleft()
                    self._size -= len(head)
                else:
                    self._chunks[0] = head[excess:]
                    self._size -= excess

    def getvalue(self) -> bytes:
        with self._lock:
            return b"".join(self._chunks)


if os.name == "nt":

    class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_uint64),
            ("WriteOperationCount", ctypes.c_uint64),
            ("OtherOperationCount", ctypes.c_uint64),
            ("ReadTransferCount", ctypes.c_uint64),
            ("WriteTransferCount", ctypes.c_uint64),
            ("OtherTransferCount", ctypes.c_uint64),
        ]

    class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", _IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    assert ctypes.sizeof(_JOBOBJECT_EXTENDED_LIMIT_INFORMATION) in (112, 144), (
        f"Unexpected JOBOBJECT_EXTENDED_LIMIT_INFORMATION size: "
        f"{ctypes.sizeof(_JOBOBJECT_EXTENDED_LIMIT_INFORMATION)}"
    )


@dataclass
class TargetRoute:
    preset: str
    provider: str
    model: str
    local_gpu: bool
    base_url: str | None
    isolation_flag: str
    reasoning: str
    profile: str | None = None


@dataclass
class ProcessRunResult:
    returncode: int | None
    stdout_tail: bytes
    stderr_tail: bytes
    hermes_session_id: str | None = None
    stream_last_message: str = ""
    usage: dict[str, int] = field(
        default_factory=lambda: {
            "input_tokens": 0,
            "cached_input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
        }
    )
    tool_calls_observed: int = 0
    result_exit_code: int | None = None
    result_error_message: str | None = None
    timed_out_kind: str | None = None  # "wall" | "idle" | None
    kill_switch_reason: str | None = None
    kill_switch_tool: str | None = None
    invalid_session_id_error: str | None = None
    duration_ms: int = 0


@dataclass
class IntegritySnapshot:
    git_protected_hashes: dict[str, tuple[str, str]]
    worktree_protected_hashes: dict[str, tuple[str, str]]
    vcs_head: tuple[int, str]
    vcs_symref: tuple[int, str]
    vcs_refs_sha256: str
    vcs_stash_sha256: str
    vcs_staged_sha256: str
    vcs_index_entries_sha256: str
    vcs_index_flags_sha256: str
    pre_status_entries: dict[str, str]
    pre_ignored_dirs: set[str]
    pre_file_states: dict[str, tuple[str, str]]
    pre_reparse_paths: set[str]


def strip_ansi(text: str) -> str:
    if not text:
        return ""
    cleaned = ANSI_OSC_RE.sub("", text)
    return ANSI_CSI_RE.sub("", cleaned)


def _norm_cmp_path(path_obj: Path) -> str:
    try:
        resolved = str(path_obj.resolve(strict=False))
    except OSError:
        resolved = os.path.abspath(str(path_obj))
    if resolved.startswith("\\\\?\\UNC\\"):
        resolved = "\\\\" + resolved[8:]
    elif resolved.startswith("\\\\?\\"):
        resolved = resolved[4:]
    norm = resolved.replace("\\", "/").rstrip("/")
    return norm.lower() if os.name == "nt" else norm


def _is_subpath_or_equal(candidate: Path, parent: Path) -> bool:
    c_norm = _norm_cmp_path(candidate)
    p_norm = _norm_cmp_path(parent)
    if not p_norm:
        return True
    return c_norm == p_norm or c_norm.startswith(p_norm + "/")


def _is_lstat_reparse_or_symlink(st: os.stat_result) -> bool:
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def parse_semver(text: str) -> tuple[tuple[int, int, int], str] | None:
    if not text:
        return None
    m = SEMVER_RE.search(text)
    if not m:
        return None
    ver_tuple = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    ver_str = m.group(0).lstrip("vV")
    return ver_tuple, ver_str


def redact_secrets(text: str, extra_literals: Iterable[str] = ()) -> str:
    if not text:
        return ""
    redacted = strip_ansi(text)
    literals = sorted(
        {lit for lit in extra_literals if isinstance(lit, str) and len(lit) >= 8},
        key=len,
        reverse=True,
    )
    for lit in literals:
        if lit in redacted:
            redacted = redacted.replace(lit, "[REDACTED]")
    for pat in SECRET_REDACTION_PATTERNS:
        redacted = pat.sub("[REDACTED]", redacted)
    return redacted


def _truncate_utf8_bytes(text: str, max_bytes: int) -> tuple[str, bool]:
    raw = text.encode("utf-8", errors="replace")
    if len(raw) <= max_bytes:
        return text, False
    suffix = "...[truncated]"
    suffix_b = suffix.encode("utf-8")
    keep = max(0, max_bytes - len(suffix_b))
    trimmed = raw[:keep].decode("utf-8", errors="ignore")
    return trimmed + suffix, True


def validate_loopback_base_url(raw_url: str) -> tuple[str, str]:
    """
    Validate `--base-url` as strict literal loopback HTTP URL (`CWE-918`, Python 3.14 safe).
    Returns `(origin, normalized_base_url)` or raises `HermesWorkerError(status=403, exit_code=4)`.
    """
    if not isinstance(raw_url, str) or not raw_url:
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Empty or non-string --base-url rejected (CWE-918)",
            detail="--base-url must be a non-empty literal loopback http://127.0.0.1:<port>/... or http://[::1]:<port>/... URL.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    if (
        "\\" in raw_url
        or "%" in raw_url
        or "@" in raw_url
        or "?" in raw_url
        or "#" in raw_url
        or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in raw_url)
    ):
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Unsafe characters in --base-url rejected (CWE-918)",
            detail="--base-url contains prohibited backslash, percent-encoding, userinfo, query, fragment, or control/whitespace characters.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    if not raw_url.startswith("http://"):
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Non-HTTP --base-url scheme rejected (CWE-918)",
            detail="--base-url must use literal lowercase 'http://' loopback scheme.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    try:
        parsed = urllib.parse.urlsplit(raw_url)
    except ValueError as exc:
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Malformed --base-url rejected (CWE-918)",
            detail="Cannot parse --base-url as a valid literal loopback HTTP URL.",
            status=403,
            exit_code=4,
            retryable=False,
        ) from exc

    if (
        parsed.scheme != "http"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Invalid --base-url components rejected (CWE-918)",
            detail="--base-url must be pure http:// loopback without credentials, query, or fragment.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    m_netloc = LITERAL_LOOPBACK_NETLOC_RE.fullmatch(parsed.netloc)
    if m_netloc is None:
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Non-literal-loopback host or missing port in --base-url (CWE-918)",
            detail=(
                "--base-url must target exact literal '127.0.0.1:<port>' or '[::1]:<port>' "
                "(DNS 'localhost', IPv4-mapped IPv6 '::ffff:127.0.0.1', and implicit ports are forbidden)."
            ),
            status=403,
            exit_code=4,
            retryable=False,
        )

    host_literal = parsed.hostname
    if host_literal not in {"127.0.0.1", "::1"}:
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Non-loopback host in --base-url (CWE-918)",
            detail="--base-url host is not in literal allowlist {'127.0.0.1', '::1'}.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    ip_obj = ipaddress.ip_address(host_literal)
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="IPv4-mapped IPv6 loopback rejected (CWE-918)",
            detail="IPv4-mapped IPv6 addresses are strictly prohibited in --base-url.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    port_num = int(m_netloc.group(2))
    if port_num < 1 or port_num > 65535 or parsed.port != port_num:
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Out-of-range port in --base-url (CWE-918)",
            detail="Port in --base-url must be an explicit integer in 1..65535.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    raw_path = parsed.path or ""
    if raw_path and (not raw_path.startswith("/") or "//" in raw_path or ".." in raw_path.split("/")):
        raise HermesWorkerError(
            problem="ssrf-blocked-base-url",
            title="Unsafe path in --base-url (CWE-918)",
            detail="--base-url contains unsafe path traversal or double slashes.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    host_wire = "[::1]" if host_literal == "::1" else "127.0.0.1"
    origin = f"http://{host_wire}:{port_num}"
    clean_path = raw_path.rstrip("/")
    norm_base_url = f"{origin}{clean_path}" if clean_path else origin
    return origin, norm_base_url


def validate_toolsets_value(raw_toolsets: str, *, allow_workspace_write: bool) -> str:
    if not isinstance(raw_toolsets, str):
        raise HermesWorkerError(
            problem="forbidden-flag",
            title="Invalid --toolsets type",
            detail="--toolsets must be a string.",
            status=403,
            exit_code=4,
            retryable=False,
        )
    stripped = raw_toolsets.strip()
    if not stripped:
        return ""
    if not allow_workspace_write:
        raise HermesWorkerError(
            problem="forbidden-flag",
            title="Non-empty --toolsets forbidden in read-only/review mode",
            detail=f"Non-empty toolset '{raw_toolsets}' is prohibited outside '--sandbox workspace-write'.",
            status=403,
            exit_code=4,
            retryable=False,
        )
    items = [part.strip().lower() for part in stripped.split(",") if part.strip()]
    if not items:
        return ""
    disallowed = [it for it in items if it not in ALLOWED_WORKSPACE_WRITE_TOOLSETS]
    if disallowed:
        raise HermesWorkerError(
            problem="forbidden-flag",
            title="Forbidden Hermes toolset requested",
            detail=(
                f"Toolset(s) {disallowed} are strictly prohibited; "
                f"only {sorted(ALLOWED_WORKSPACE_WRITE_TOOLSETS)} are permitted in workspace-write."
            ),
            status=403,
            exit_code=4,
            retryable=False,
        )
    ordered = [t for t in ("file", "terminal") if t in items]
    return ",".join(ordered)


def check_forbidden_cli_args(raw_argv: Sequence[str]) -> None:
    idx = 0
    n = len(raw_argv)
    while idx < n:
        tok = raw_argv[idx]
        low = tok.lower()
        flag_name = low.split("=", 1)[0]

        if flag_name in FORBIDDEN_CLI_FLAGS:
            raise HermesWorkerError(
                problem="forbidden-flag",
                title="Forbidden or gateway-incompatible Hermes CLI flag",
                detail=f"Security/gateway policy forbids flag '{tok}'.",
                status=403,
                exit_code=4,
                retryable=False,
            )

        if (
            low == "danger-full-access"
            or low.endswith("=danger-full-access")
            or low == "-sdanger-full-access"
        ):
            raise HermesWorkerError(
                problem="forbidden-flag",
                title="Forbidden sandbox mode",
                detail="Sandbox mode 'danger-full-access' is strictly prohibited.",
                status=403,
                exit_code=4,
                retryable=False,
            )

        if flag_name == "--base-url":
            if "=" in tok:
                b_val = tok.split("=", 1)[1]
            else:
                if idx + 1 >= n:
                    raise HermesWorkerError(
                        problem="ssrf-blocked-base-url",
                        title="Missing value for --base-url",
                        detail="--base-url requires a literal loopback http://127.0.0.1:<port>/... value.",
                        status=403,
                        exit_code=4,
                        retryable=False,
                    )
                b_val = raw_argv[idx + 1]
                idx += 1
            validate_loopback_base_url(b_val)
            idx += 1
            continue

        if flag_name in {"-t", "--toolsets"} or (
            tok.startswith("-t") and not tok.startswith("--") and len(tok) > 2
        ):
            if "=" in tok and flag_name in {"-t", "--toolsets"}:
                t_val = tok.split("=", 1)[1]
            elif tok.startswith("-t") and not tok.startswith("--") and len(tok) > 2:
                t_val = tok[2:].lstrip("=")
            else:
                if idx + 1 >= n:
                    raise HermesWorkerError(
                        problem="invalid-arguments",
                        title="Missing value for --toolsets/-t",
                        detail="--toolsets/-t requires a toolset value.",
                        status=400,
                        exit_code=1,
                        retryable=False,
                    )
                t_val = raw_argv[idx + 1]
                idx += 1
            validate_toolsets_value(t_val, allow_workspace_write=True)
            idx += 1
            continue

        idx += 1


def validate_hermes_session_id(raw_sid: str) -> str:
    clean = raw_sid.strip() if isinstance(raw_sid, str) else ""
    if not clean or ".." in clean or not HERMES_SESSION_ID_RE.fullmatch(clean):
        raise HermesWorkerError(
            problem="invalid-hermes-session-id",
            title="Invalid Hermes session_id rejected",
            detail=(
                f"Hermes session_id {raw_sid!r} failed strict validation "
                r"(\A[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z without '..')."
            ),
            status=403,
            exit_code=4,
            retryable=False,
        )
    return clean


def _extract_stderr_session_id(stderr_text: str) -> str | None:
    if not isinstance(stderr_text, str) or not stderr_text:
        return None
    clean_err = strip_ansi(stderr_text)
    candidate: str | None = None
    for m in STDERR_SESSION_ID_RE.finditer(clean_err):
        try:
            candidate = validate_hermes_session_id(m.group(1))
        except HermesWorkerError:
            continue
    return candidate


def validate_hermes_binary_path(
    candidate: Path,
    repo_root: Path | None = None,
    *,
    _allow_test_script: bool = False,
) -> Path:
    try:
        st = os.stat(candidate)
    except OSError as exc:
        raise HermesWorkerError(
            problem="binary-unavailable",
            title="Hermes binary not found",
            detail=f"Hermes binary does not exist or is inaccessible: {candidate} ({exc})",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="binary_not_found",
        ) from exc

    if not stat.S_ISREG(st.st_mode) or st.st_size <= 0:
        raise HermesWorkerError(
            problem="binary-unavailable",
            title="Invalid Hermes binary",
            detail=f"Hermes binary is not a non-empty regular file: {candidate}",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="invalid_binary_file",
        )

    resolved = candidate.resolve(strict=False)
    if repo_root is not None and (
        _is_subpath_or_equal(candidate, repo_root) or _is_subpath_or_equal(resolved, repo_root)
    ):
        raise HermesWorkerError(
            problem="binary-unavailable",
            title="Untrusted repo-local Hermes binary",
            detail=f"Refusing to execute Hermes binary located inside repository root: {candidate}",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="repo_local_binary_rejected",
        )

    ext = candidate.suffix.lower()
    res_ext = resolved.suffix.lower()
    if ext in FORBIDDEN_SHIM_EXTENSIONS or res_ext in FORBIDDEN_SHIM_EXTENSIONS:
        raise HermesWorkerError(
            problem="binary-unavailable",
            title="Batch/script shim rejected (CVE-2024-24576)",
            detail=f"Refusing to execute non-native batch/script shim '{candidate.name}'. Resolve native hermes.exe instead.",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="batch_shim_rejected",
        )

    is_allowed_py = _allow_test_script and (ext == ".py" or res_ext == ".py")
    if os.name == "nt" and not is_allowed_py:
        if ext != ".exe" and res_ext != ".exe":
            raise HermesWorkerError(
                problem="binary-unavailable",
                title="Non-PE executable rejected on Windows",
                detail=f"Windows requires native '.exe' binary for Hermes, got '{candidate.name}'.",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="non_exe_rejected",
            )
        try:
            with open(resolved, "rb") as f:
                magic = f.read(2)
        except OSError as exc:
            raise HermesWorkerError(
                problem="binary-unavailable",
                title="Unreadable Hermes binary",
                detail=f"Cannot read PE header of Hermes binary: {candidate} ({exc})",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="unreadable_binary",
            ) from exc
        if magic != b"MZ":
            raise HermesWorkerError(
                problem="binary-unavailable",
                title="Invalid Windows PE header",
                detail=f"Hermes binary '{candidate.name}' lacks valid 'MZ' PE header.",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="invalid_pe_magic",
            )
    elif os.name != "nt" and not is_allowed_py:
        if not os.access(resolved, os.X_OK):
            raise HermesWorkerError(
                problem="binary-unavailable",
                title="Non-executable Hermes binary",
                detail=f"Hermes binary lacks execute permission: {candidate}",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="not_executable",
            )

    return resolved


def _build_safe_search_path(raw_path: str, repo_root: Path | None) -> str:
    kept: list[str] = []
    for entry in raw_path.split(os.pathsep):
        clean_entry = entry.strip().strip('"')
        if not clean_entry or clean_entry in {".", "./", ".\\"}:
            continue
        p_entry = Path(clean_entry)
        if not p_entry.is_absolute():
            continue
        if repo_root is not None and (
            _is_subpath_or_equal(p_entry, repo_root)
            or _is_subpath_or_equal(p_entry.resolve(strict=False), repo_root)
        ):
            continue
        kept.append(clean_entry)
    return os.pathsep.join(kept)


def discover_hermes_binary(
    explicit_bin: str | None = None,
    *,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
    _allow_test_script: bool = False,
) -> Path:
    src_env = os.environ if env is None else env
    raw_override = (
        explicit_bin
        if (isinstance(explicit_bin, str) and explicit_bin.strip())
        else src_env.get("HERMES_BIN", "")
    )
    if isinstance(raw_override, str) and raw_override.strip():
        return validate_hermes_binary_path(
            Path(raw_override.strip()).expanduser(),
            repo_root=repo_root,
            _allow_test_script=_allow_test_script,
        )

    raw_path = ""
    for k, v in src_env.items():
        if isinstance(k, str) and isinstance(v, str) and k.upper() == "PATH":
            raw_path = v
            break
    safe_path = _build_safe_search_path(raw_path, repo_root)

    probe_candidates: list[Path] = []
    if os.name == "nt":
        if safe_path:
            w_exe = shutil.which("hermes.exe", path=safe_path)
            if w_exe:
                probe_candidates.append(Path(w_exe))
            w_any = shutil.which("hermes", path=safe_path)
            if w_any and Path(w_any) not in probe_candidates:
                probe_candidates.append(Path(w_any))
        local_app = src_env.get("LOCALAPPDATA", "").strip()
        if local_app:
            probe_candidates.append(Path(local_app) / "hermes" / "bin" / "hermes.exe")
        elif "LOCALAPPDATA" not in src_env:
            probe_candidates.append(Path.home() / "AppData" / "Local" / "hermes" / "bin" / "hermes.exe")
    else:
        if safe_path:
            w_posix = shutil.which("hermes", path=safe_path)
            if w_posix:
                probe_candidates.append(Path(w_posix))
        home_str = src_env.get("HOME", "").strip()
        if home_str:
            probe_candidates.append(Path(home_str) / ".local" / "bin" / "hermes")
        elif "HOME" not in src_env:
            probe_candidates.append(Path.home() / ".local" / "bin" / "hermes")

    last_err: HermesWorkerError | None = None
    for cand in probe_candidates:
        try:
            return validate_hermes_binary_path(
                cand,
                repo_root=repo_root,
                _allow_test_script=_allow_test_script,
            )
        except HermesWorkerError as exc:
            if last_err is None or exc.unavailable_tag != "binary_not_found":
                last_err = exc
            continue

    if last_err is not None and last_err.unavailable_tag != "binary_not_found":
        raise last_err

    raise HermesWorkerError(
        problem="binary-unavailable",
        title="Hermes binary not found",
        detail=(
            "Unable to locate a valid native Hermes Agent CLI binary via --hermes-bin, HERMES_BIN, "
            "repo-stripped PATH, or standard user install path."
        ),
        status=503,
        exit_code=2,
        retryable=False,
        unavailable_tag="hermes_binary_not_found",
    )


def _exe_invocation_prefix(exe_path: Path, *, _allow_test_script: bool = False) -> list[str]:
    if _allow_test_script and exe_path.suffix.lower() == ".py":
        return [sys.executable, "-B", "-X", "utf8", str(exe_path)]
    return [str(exe_path)]


def verify_hermes_version(
    exe_path: Path,
    *,
    child_env: dict[str, str],
    wall_budget: float = 20.0,
    idle_budget: float = 15.0,
    _allow_test_script: bool = False,
) -> str:
    cmd = [*_exe_invocation_prefix(exe_path, _allow_test_script=_allow_test_script), "--version"]
    run_res = execute_hermes_process(
        cmd,
        cwd=Path(tempfile.gettempdir()),
        child_env=child_env,
        stdin_mode="devnull",
        sandbox="read-only",
        wall_budget=wall_budget,
        idle_budget=min(idle_budget, wall_budget),
        parse_jsonl=False,
    )
    if run_res.timed_out_kind is not None:
        is_idle = run_res.timed_out_kind == "idle"
        raise HermesWorkerError(
            problem="idle-timeout" if is_idle else "wall-timeout",
            title="Hermes version probe timed out",
            detail=f"'hermes --version' exceeded {run_res.timed_out_kind} timeout budget.",
            status=408 if is_idle else 504,
            exit_code=3,
            retryable=True,
            stderr_excerpt=run_res.stderr_tail.decode("utf-8", errors="replace"),
        )

    combined = strip_ansi(
        run_res.stdout_tail.decode("utf-8", errors="replace")
        + "\n"
        + run_res.stderr_tail.decode("utf-8", errors="replace")
    ).strip()
    if run_res.returncode != 0:
        raise HermesWorkerError(
            problem="binary-unavailable",
            title="Hermes version probe failed",
            detail=f"'hermes --version' exited with code {run_res.returncode}.",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag=f"version_probe_rc_{run_res.returncode}",
            stderr_excerpt=combined,
        )

    parsed = parse_semver(combined)
    if parsed is None:
        raise HermesWorkerError(
            problem="binary-unavailable",
            title="Unparseable Hermes CLI version",
            detail=f"Could not parse semantic version from 'hermes --version' output: {combined[:160]!r}",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="unparseable_version",
            stderr_excerpt=combined,
        )

    ver_tuple, ver_str = parsed
    if ver_tuple < MIN_HERMES_VERSION:
        min_str = ".".join(str(x) for x in MIN_HERMES_VERSION)
        raise HermesWorkerError(
            problem="binary-version-too-old",
            title="Hermes CLI version below minimum required floor",
            detail=f"Hermes CLI version {ver_str} is below minimum required {min_str}.",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag=f"version_below_floor_{ver_str}",
            stderr_excerpt=combined,
        )

    return ver_str


def _default_alibaba_provider(src_env: Mapping[str, str]) -> str:
    has_token_plan = bool(str(src_env.get("ALIBABA_TOKEN_PLAN_API_KEY", "")).strip())
    has_coding_or_dash = bool(str(src_env.get("ALIBABA_CODING_PLAN_API_KEY", "")).strip()) or bool(
        str(src_env.get("DASHSCOPE_API_KEY", "")).strip()
    )
    if has_token_plan and not has_coding_or_dash:
        return "alibaba-token-plan"
    return "alibaba-coding-plan"


def resolve_target_route(
    *,
    preset_opt: str | None,
    provider_opt: str | None,
    model_opt: str | None,
    base_url_opt: str | None,
    reasoning_opt: str | None,
    profile_opt: str | None = None,
    env: Mapping[str, str] | None = None,
    require_custom_model: bool = True,
) -> TargetRoute:
    src_env = os.environ if env is None else env
    clean_preset = preset_opt.strip().lower() if (isinstance(preset_opt, str) and preset_opt.strip()) else ""
    clean_provider = provider_opt.strip() if (isinstance(provider_opt, str) and provider_opt.strip()) else ""
    clean_model = model_opt.strip() if (isinstance(model_opt, str) and model_opt.strip()) else ""
    clean_base_url = base_url_opt.strip() if (isinstance(base_url_opt, str) and base_url_opt.strip()) else ""
    clean_reasoning = (
        reasoning_opt.strip().lower()
        if (isinstance(reasoning_opt, str) and reasoning_opt.strip())
        else ""
    )
    clean_profile = (
        profile_opt.strip()
        if (isinstance(profile_opt, str) and profile_opt.strip())
        else ""
    )

    if clean_provider.startswith("-"):
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --provider value",
            detail=f"Invalid provider identifier '{provider_opt}'.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    if clean_model.startswith("-"):
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --model value",
            detail=f"Invalid model identifier '{model_opt}'.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    if clean_profile.startswith("-"):
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --profile value",
            detail=f"Invalid profile identifier '{profile_opt}'.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    if clean_reasoning and clean_reasoning not in VALID_REASONING_LEVELS:
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --reasoning level",
            detail=f"Reasoning level '{reasoning_opt}' must be one of {sorted(VALID_REASONING_LEVELS)}.",
            status=400,
            exit_code=1,
            retryable=False,
        )

    norm_base_url: str | None = None
    if clean_base_url:
        _, norm_base_url = validate_loopback_base_url(clean_base_url)

    alibaba_def = _default_alibaba_provider(src_env)
    preset_table: dict[str, tuple[str, str, str, bool, str, str, str | None]] = {
        # key -> (canonical_preset, default_provider, default_model, local_gpu, isolation_flag, default_reasoning, default_profile)
        "auto": ("auto", "auto", "", False, "--ignore-rules", "medium", None),
        "coral": (
            "coral",
            CORALBRICKS_DEFAULT_PROVIDER,
            CORALBRICKS_DEFAULT_MODEL,
            False,
            "--ignore-rules",
            CORALBRICKS_DEFAULT_REASONING,
            CORALBRICKS_DEFAULT_PROFILE,
        ),
        "coralbricks": (
            "coralbricks",
            CORALBRICKS_DEFAULT_PROVIDER,
            CORALBRICKS_DEFAULT_MODEL,
            False,
            "--ignore-rules",
            CORALBRICKS_DEFAULT_REASONING,
            CORALBRICKS_DEFAULT_PROFILE,
        ),
        "deepseek": ("deepseek", alibaba_def, "deepseek-v4.1-flash", False, "--ignore-rules", "medium", None),
        "deepseek-1017": (
            "deepseek-1017",
            "alibaba-token-plan",
            "deepseek-v4.1-flash-1017",
            False,
            "--ignore-rules",
            "medium",
            None,
        ),
        "qwen": ("qwen", alibaba_def, "qwen4-max", False, "--ignore-rules", "medium", None),
        "qwen4-max": ("qwen4-max", alibaba_def, "qwen4-max", False, "--ignore-rules", "medium", None),
        "qwen3.8-max": ("qwen3.8-max", "alibaba-token-plan", "qwen3.8-max", False, "--ignore-rules", "medium", None),
        "qwen3.8-flash": (
            "qwen3.8-flash",
            "alibaba-token-plan",
            "qwen3.8-flash",
            False,
            "--ignore-rules",
            "medium",
            None,
        ),
        "gpt": ("gpt", "openai-codex", "gpt-6-sol", False, "--ignore-rules", "medium", None),
        "gpt-sol": ("gpt-sol", "openai-codex", "gpt-6-sol", False, "--ignore-rules", "medium", None),
        "gpt-6-sol": ("gpt-6-sol", "openai-codex", "gpt-6-sol", False, "--ignore-rules", "medium", None),
        "luna": ("luna", "openai-codex", "gpt-6-luna", False, "--ignore-rules", "medium", None),
        "gpt-luna": ("gpt-luna", "openai-codex", "gpt-6-luna", False, "--ignore-rules", "medium", None),
        "gpt-6-luna": ("gpt-6-luna", "openai-codex", "gpt-6-luna", False, "--ignore-rules", "medium", None),
        "iq4": ("iq4", "custom", "Qwen3.8-27B-IQ4_XS", True, "--safe-mode", "low", None),
        "12g": ("12g", "custom", "Offrail-27B-12G", True, "--safe-mode", "low", None),
        "8g": ("8g", "custom", "Offrail-27B-8G", True, "--safe-mode", "low", None),
        "custom": ("custom", "custom", "", True, "--safe-mode", "low", None),
    }

    def_prof: str | None = None
    if clean_preset:
        if clean_preset not in preset_table:
            raise HermesWorkerError(
                problem="invalid-arguments",
                title="Unknown --preset alias",
                detail=f"Unknown preset '{preset_opt}'. Valid presets: {sorted(preset_table.keys())}.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        can_preset, def_prov, def_mod, is_local, iso_flag, def_reas, def_prof = preset_table[clean_preset]
        resolved_provider = clean_provider or def_prov
        resolved_model = clean_model or def_mod
    else:
        if clean_provider.lower() == "custom" or (not clean_provider and norm_base_url is not None):
            can_preset = "custom"
            resolved_provider = "custom"
            resolved_model = clean_model
            is_local = True
            iso_flag = "--safe-mode"
            def_reas = "low"
        else:
            can_preset = "auto"
            resolved_provider = clean_provider or "auto"
            resolved_model = clean_model
            is_local = False
            iso_flag = "--ignore-rules"
            if (
                resolved_provider.lower() == CORALBRICKS_DEFAULT_PROVIDER
                or clean_profile.lower() == CORALBRICKS_DEFAULT_PROFILE
            ):
                def_reas = CORALBRICKS_DEFAULT_REASONING
            else:
                def_reas = "medium"

    resolved_profile: str | None = (clean_profile or def_prof) or None

    if resolved_provider.lower() == "custom":
        resolved_provider = "custom"
        is_local = True
        iso_flag = "--safe-mode" if not clean_profile else "--ignore-rules"
        if norm_base_url is None:
            _, norm_base_url = validate_loopback_base_url(DEFAULT_LOCAL_BASE_URL)
        if require_custom_model and not resolved_model:
            raise HermesWorkerError(
                problem="invalid-arguments",
                title="--provider custom requires explicit -m/--model",
                detail="Hermes '--safe-mode --provider custom' requires an explicit '-m <model>' (or local preset iq4/12g/8g).",
                status=400,
                exit_code=1,
                retryable=False,
            )
    else:
        is_local = False
        iso_flag = "--ignore-rules"

    resolved_reasoning = clean_reasoning or def_reas
    return TargetRoute(
        preset=can_preset,
        provider=resolved_provider,
        model=resolved_model,
        local_gpu=is_local,
        base_url=norm_base_url,
        isolation_flag=iso_flag,
        reasoning=resolved_reasoning,
        profile=resolved_profile,
    )


def probe_local_llama_server(
    base_url: str,
    expected_model: str | None = None,
    *,
    timeout_s: float = LOCAL_PROBE_TIMEOUT_SECONDS,
) -> list[str]:
    """
    Fast-fail (`< 1.5s`) literal-loopback `llama-server` health & loaded-model verification.
    Uses `ProxyHandler({})` + `_NoRedirectHandler` with `timeout=0.5s`. Never auto-spawns daemons
    and never swaps models silently.
    """
    origin, clean_base_url = validate_loopback_base_url(base_url)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirectHandler(),
    )

    health_url = f"{origin}/health"
    try:
        req_health = urllib.request.Request(health_url, method="GET")
        with opener.open(req_health, timeout=timeout_s) as resp_h:
            if resp_h.status not in (200, 204):
                raise HermesWorkerError(
                    problem="local-server-offline",
                    title="Local llama-server health check unhealthy",
                    detail=f"Local llama-server at {health_url} returned HTTP {resp_h.status}.",
                    status=503,
                    exit_code=2,
                    retryable=True,
                    unavailable_tag="local_server_offline",
                )
    except urllib.error.HTTPError as exc:
        # Minimal OpenAI-compatible mock servers may return 404 on /health while serving /v1/models;
        # 503/500 indicates llama-server is loading or unhealthy.
        if exc.code != 404:
            raise HermesWorkerError(
                problem="local-server-offline",
                title="Local llama-server health endpoint returned error",
                detail=f"Local llama-server at {health_url} returned HTTP {exc.code}.",
                status=503,
                exit_code=2,
                retryable=True,
                unavailable_tag="local_server_offline",
            ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HermesWorkerError(
            problem="local-server-offline",
            title="Local llama-server is offline or unreachable",
            detail=f"Local llama-server loopback probe failed at {health_url}: {exc}",
            status=503,
            exit_code=2,
            retryable=True,
            unavailable_tag="local_server_offline",
        ) from exc

    models_url = f"{clean_base_url}/models"
    try:
        req_models = urllib.request.Request(models_url, method="GET")
        with opener.open(req_models, timeout=timeout_s) as resp_m:
            if resp_m.status != 200:
                raise HermesWorkerError(
                    problem="local-server-offline",
                    title="Local llama-server /models endpoint non-200",
                    detail=f"GET {models_url} returned HTTP {resp_m.status}.",
                    status=503,
                    exit_code=2,
                    retryable=True,
                    unavailable_tag="local_server_offline",
                )
            raw_body = resp_m.read(256 * 1024)
    except HermesWorkerError:
        raise
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HermesWorkerError(
            problem="local-server-offline",
            title="Local llama-server /models probe failed",
            detail=f"GET {models_url} failed: {exc}",
            status=503,
            exit_code=2,
            retryable=True,
            unavailable_tag="local_server_offline",
        ) from exc

    try:
        parsed_models = json.loads(raw_body.decode("utf-8", errors="strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HermesWorkerError(
            problem="local-server-offline",
            title="Invalid JSON from local llama-server /models",
            detail=f"GET {models_url} returned malformed JSON: {exc}",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="local_server_offline",
        ) from exc

    if not isinstance(parsed_models, dict):
        raise HermesWorkerError(
            problem="local-server-offline",
            title="Unexpected /models payload shape",
            detail=f"GET {models_url} did not return a JSON object.",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="local_server_offline",
        )

    loaded_ids: list[str] = []
    data_list = parsed_models.get("data")
    if not isinstance(data_list, list):
        raise HermesWorkerError(
            problem="local-server-offline",
            title="Missing 'data' list in local llama-server /models payload",
            detail=f"GET {models_url} JSON object lacks a 'data' list.",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="local_server_invalid_models_payload",
        )
    for item in data_list:
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"].strip():
            loaded_ids.append(item["id"].strip())
    if expected_model and expected_model not in loaded_ids:
        raise HermesWorkerError(
            problem="local-model-not-loaded",
            title="Requested local GPU model is not loaded (zero silent swap)",
            detail=(
                f"Requested local model '{expected_model}' is not loaded on {clean_base_url} "
                f"(loaded models: {loaded_ids}). Silent model swapping is prohibited."
            ),
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="local_model_not_loaded",
        )

    return loaded_ids


def _is_stripped_env_key(key_upper: str, *, scrub_xai: bool) -> bool:
    if key_upper in STRIPPED_ENV_EXACT:
        return True
    if scrub_xai and key_upper.startswith("XAI_"):
        return True
    return any(key_upper.startswith(pref) for pref in STRIPPED_ENV_PREFIXES)


def build_child_env(
    repo_root: Path | None,
    run_temp_dir: Path,
    *,
    provider: str = "auto",
    sandbox: str = "read-only",
    mode: str = "preflight",
    isolated_hermes_home: Path | None = None,
    parent_env: Mapping[str, str] | None = None,
) -> tuple[dict[str, str], list[str]]:
    src = os.environ if parent_env is None else parent_env
    child_env: dict[str, str] = {}
    secret_literals: list[str] = []
    scrub_xai = (sandbox != "workspace-write") or (mode in {"review", "preflight"})
    is_custom_local = provider.lower() == "custom"

    for raw_k, raw_v in src.items():
        if not isinstance(raw_k, str) or not isinstance(raw_v, str):
            continue
        up_k = raw_k.upper()
        if (
            any(tok in up_k for tok in SECRET_ENV_HINT_TOKENS)
            or up_k.startswith(("HERMES_TUI_", "XAI_"))
        ) and len(raw_v.strip()) >= 8:
            secret_literals.append(raw_v.strip())

        if _is_stripped_env_key(up_k, scrub_xai=scrub_xai):
            continue
        if up_k in {"PATH", "TEMP", "TMP", "TMPDIR"}:
            continue
        if up_k in CLOUD_PROVIDER_API_KEY_ALLOWLIST:
            if not is_custom_local and raw_v:
                child_env[up_k] = raw_v
            continue
        if up_k.startswith("XAI_"):
            if not scrub_xai and not is_custom_local and raw_v:
                child_env[up_k] = raw_v
            continue
        if up_k in CLEAN_OS_ENV_ALLOWLIST:
            child_env[raw_k] = raw_v

    raw_path = ""
    for k, v in src.items():
        if isinstance(k, str) and isinstance(v, str) and k.upper() == "PATH":
            raw_path = v
            break

    child_env["PATH"] = _build_safe_search_path(raw_path, repo_root)
    if is_custom_local and isolated_hermes_home is not None:
        if repo_root is not None and _is_subpath_or_equal(isolated_hermes_home, repo_root):
            raise HermesWorkerError(
                problem="unsafe-hermes-home",
                title="Repo-local scratch HERMES_HOME rejected",
                detail=f"Scratch HERMES_HOME '{isolated_hermes_home}' cannot reside inside repository root.",
                status=403,
                exit_code=4,
                retryable=False,
            )
        isolated_hermes_home.mkdir(parents=True, exist_ok=True)
        child_env["HERMES_HOME"] = str(isolated_hermes_home)

    child_env["TEMP"] = str(run_temp_dir)
    child_env["TMP"] = str(run_temp_dir)
    child_env["TMPDIR"] = str(run_temp_dir)
    child_env["NO_COLOR"] = "1"
    child_env["TERM"] = "dumb"
    child_env["PYTHONUTF8"] = "1"

    return child_env, secret_literals


def _is_permanently_protected_relpath(rel_posix: str) -> bool:
    low = rel_posix.lower()
    if "/" not in low and low.startswith("terukirdo_protocol_") and low.endswith(".md"):
        return True
    for pf in PERMANENT_PROTECTED_FILES:
        if low == pf.lower():
            return True
    if low == ".agents/state" or low.startswith(".agents/state/"):
        return False
    for pd in PERMANENT_PROTECTED_DIRS:
        pd_low = pd.lower()
        if low == pd_low or low.startswith(pd_low + "/"):
            return True
    return False


def validate_allowed_file(raw_rel: str, repo_root: Path) -> str:
    if not isinstance(raw_rel, str) or not raw_rel.strip():
        raise HermesWorkerError(
            problem="invalid-allowed-file",
            title="Empty --allowed-file path",
            detail="--allowed-file must be a non-empty repository-relative path.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    s = raw_rel.strip()
    if "\x00" in s or "%00" in s.lower():
        raise HermesWorkerError(
            problem="invalid-allowed-file",
            title="NUL byte in --allowed-file",
            detail="NUL byte is prohibited in --allowed-file.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    if s.startswith("-"):
        raise HermesWorkerError(
            problem="invalid-allowed-file",
            title="Option-like --allowed-file rejected",
            detail=f"--allowed-file '{s}' cannot start with '-'.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    if (
        s.startswith(("/", "\\", "~"))
        or s.lower().startswith("file:")
        or bool(NT_DEVICE_PREFIX_RE.match(s))
        or ":" in s
    ):
        raise HermesWorkerError(
            problem="invalid-allowed-file",
            title="Non-relative or ADS --allowed-file rejected",
            detail=f"--allowed-file '{s}' must be strictly repository-relative without drive, URI, or ':' ADS.",
            status=400,
            exit_code=1,
            retryable=False,
        )

    raw_parts = re.split(r"[/\\]+", s)
    clean_parts: list[str] = []
    for seg in raw_parts:
        if seg in {"", ".", ".."}:
            raise HermesWorkerError(
                problem="invalid-allowed-file",
                title="Path traversal or empty segment in --allowed-file",
                detail=f"--allowed-file '{s}' contains forbidden traversal/empty segment '{seg}'.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        trimmed = seg.rstrip(". ")
        if not trimmed or trimmed != seg:
            raise HermesWorkerError(
                problem="invalid-allowed-file",
                title="Trailing dot/space segment in --allowed-file",
                detail=f"--allowed-file '{s}' contains ambiguous Windows trailing dot/space segment.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        stem = trimmed.split(".", 1)[0].lower()
        if stem in WINDOWS_RESERVED_STEMS:
            raise HermesWorkerError(
                problem="invalid-allowed-file",
                title="Windows reserved device name in --allowed-file",
                detail=f"--allowed-file '{s}' contains reserved Windows device stem '{seg}'.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        low_seg = trimmed.lower()
        if low_seg in VCS_INTERNAL_SEGMENTS or VCS_SHORTNAME_RE.fullmatch(low_seg):
            raise HermesWorkerError(
                problem="protected-path-violation",
                title="VCS metadata directory forbidden in --allowed-file",
                detail=f"--allowed-file '{s}' targets protected VCS metadata '{seg}'.",
                status=403,
                exit_code=4,
                retryable=False,
            )
        clean_parts.append(seg)

    norm_rel = "/".join(clean_parts)
    if _is_permanently_protected_relpath(norm_rel):
        raise HermesWorkerError(
            problem="protected-path-violation",
            title="Protected harness/SSOT/Hermes path forbidden in --allowed-file",
            detail=f"--allowed-file '{norm_rel}' targets a permanently protected harness/SSOT file.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    joined = repo_root.joinpath(*clean_parts)
    if not _is_subpath_or_equal(joined, repo_root) or _norm_cmp_path(joined) == _norm_cmp_path(repo_root):
        raise HermesWorkerError(
            problem="invalid-allowed-file",
            title="--allowed-file escapes repository root",
            detail=f"--allowed-file '{norm_rel}' resolves outside repository root.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    return norm_rel


def _validate_schema_node_strict(node: object, path: str) -> None:
    if not isinstance(node, dict):
        raise HermesWorkerError(
            problem="invalid-output-schema",
            title="Invalid output JSON Schema",
            detail=f"Schema node at '{path}' must be a JSON object.",
            status=422,
            exit_code=4,
            retryable=False,
        )

    forbidden_kw = {"allOf", "not", "if", "then", "else"} & set(node.keys())
    if forbidden_kw:
        raise HermesWorkerError(
            problem="invalid-output-schema",
            title="Unsupported JSON Schema composition keyword",
            detail=f"Schema node at '{path}' uses unsupported strict composition keyword(s): {sorted(forbidden_kw)}.",
            status=422,
            exit_code=4,
            retryable=False,
        )

    node_type = node.get("type")
    is_object_schema = (
        node_type == "object"
        or (isinstance(node_type, list) and "object" in node_type)
        or "properties" in node
    )
    if is_object_schema:
        if node.get("additionalProperties") is not False:
            raise HermesWorkerError(
                problem="invalid-output-schema",
                title="Missing strict additionalProperties: false",
                detail=f"Object schema at '{path}' must set 'additionalProperties': false.",
                status=422,
                exit_code=4,
                retryable=False,
            )
        props = node.get("properties")
        if not isinstance(props, dict):
            raise HermesWorkerError(
                problem="invalid-output-schema",
                title="Missing object 'properties' map",
                detail=f"Object schema at '{path}' must define a 'properties' object.",
                status=422,
                exit_code=4,
                retryable=False,
            )
        req = node.get("required")
        if (
            not isinstance(req, list)
            or not all(isinstance(k, str) for k in req)
            or len(req) != len(set(req))
            or set(props.keys()) != set(req)
        ):
            raise HermesWorkerError(
                problem="invalid-output-schema",
                title="Incomplete strict 'required' property list",
                detail=(
                    f"Object schema at '{path}' must list 100% of property keys in 'required' "
                    f"(properties={sorted(props.keys())}, required={req!r})."
                ),
                status=422,
                exit_code=4,
                retryable=False,
            )
        for prop_key, prop_schema in props.items():
            _validate_schema_node_strict(prop_schema, f"{path}.properties.{prop_key}")

    if "items" in node:
        items = node["items"]
        if isinstance(items, dict):
            _validate_schema_node_strict(items, f"{path}.items")
        elif isinstance(items, list):
            for idx, sub in enumerate(items):
                _validate_schema_node_strict(sub, f"{path}.items[{idx}]")
        else:
            raise HermesWorkerError(
                problem="invalid-output-schema",
                title="Invalid array 'items' schema",
                detail=f"'items' at '{path}' must be an object or array of objects.",
                status=422,
                exit_code=4,
                retryable=False,
            )

    for union_kw in ("anyOf", "oneOf"):
        if union_kw in node:
            variants = node[union_kw]
            if not isinstance(variants, list) or not variants:
                raise HermesWorkerError(
                    problem="invalid-output-schema",
                    title=f"Invalid '{union_kw}' schema list",
                    detail=f"'{union_kw}' at '{path}' must be a non-empty list.",
                    status=422,
                    exit_code=4,
                    retryable=False,
                )
            for idx, sub in enumerate(variants):
                _validate_schema_node_strict(sub, f"{path}.{union_kw}[{idx}]")

    for defs_kw in ("$defs", "definitions"):
        if defs_kw in node:
            defs_map = node[defs_kw]
            if not isinstance(defs_map, dict):
                raise HermesWorkerError(
                    problem="invalid-output-schema",
                    title=f"Invalid '{defs_kw}' container",
                    detail=f"'{defs_kw}' at '{path}' must be a JSON object.",
                    status=422,
                    exit_code=4,
                    retryable=False,
                )
            for def_name, def_schema in defs_map.items():
                _validate_schema_node_strict(def_schema, f"{path}.{defs_kw}.{def_name}")


def validate_output_schema(schema_path: Path) -> dict[str, Any]:
    try:
        raw_text = schema_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HermesWorkerError(
            problem="invalid-output-schema",
            title="Cannot read --output-schema file",
            detail=f"Failed to read output schema '{schema_path}': {exc}",
            status=422,
            exit_code=4,
            retryable=False,
        ) from exc

    try:
        schema = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise HermesWorkerError(
            problem="invalid-output-schema",
            title="Malformed JSON in --output-schema",
            detail=f"Output schema '{schema_path}' is not valid JSON: {exc}",
            status=422,
            exit_code=4,
            retryable=False,
        ) from exc

    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise HermesWorkerError(
            problem="invalid-output-schema",
            title="Root --output-schema must be type 'object'",
            detail="Structured output requires root JSON Schema to have \"type\": \"object\".",
            status=422,
            exit_code=4,
            retryable=False,
        )

    _validate_schema_node_strict(schema, "$")
    return schema


def _matches_json_primitive_type(val: object, expected_type: str) -> bool:
    if expected_type == "null":
        return val is None
    if expected_type == "boolean":
        return isinstance(val, bool)
    if expected_type == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if expected_type == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if expected_type == "string":
        return isinstance(val, str)
    if expected_type == "array":
        return isinstance(val, list)
    if expected_type == "object":
        return isinstance(val, dict)
    return True


def validate_instance_against_schema(
    instance: object,
    schema: dict[str, Any],
    path: str = "$",
    root_schema: dict[str, Any] | None = None,
) -> None:
    root = schema if root_schema is None else root_schema
    if "$ref" in schema and isinstance(schema["$ref"], str):
        ref = schema["$ref"]
        if ref.startswith("#/$defs/"):
            key = ref[len("#/$defs/") :]
            target = root.get("$defs", {}).get(key)
            if isinstance(target, dict):
                validate_instance_against_schema(instance, target, path, root)
                return
        elif ref.startswith("#/definitions/"):
            key = ref[len("#/definitions/") :]
            target = root.get("definitions", {}).get(key)
            if isinstance(target, dict):
                validate_instance_against_schema(instance, target, path, root)
                return

    if "anyOf" in schema and isinstance(schema["anyOf"], list):
        for sub in schema["anyOf"]:
            try:
                validate_instance_against_schema(instance, sub, path, root)
                return
            except HermesWorkerError:
                continue
        raise HermesWorkerError(
            problem="output-schema-validation-failed",
            title="Model output violated schema (anyOf)",
            detail=f"Value at '{path}' did not match any variant in 'anyOf'.",
            status=422,
            exit_code=4,
            retryable=True,
        )

    if "enum" in schema and isinstance(schema["enum"], list):
        if instance not in schema["enum"]:
            raise HermesWorkerError(
                problem="output-schema-validation-failed",
                title="Model output violated schema (enum)",
                detail=f"Value {instance!r} at '{path}' not in allowed enum {schema['enum']!r}.",
                status=422,
                exit_code=4,
                retryable=True,
            )

    expected_t = schema.get("type")
    if isinstance(expected_t, str):
        allowed_types = [expected_t]
    elif isinstance(expected_t, list):
        allowed_types = [t for t in expected_t if isinstance(t, str)]
    else:
        allowed_types = []

    if allowed_types and not any(_matches_json_primitive_type(instance, t) for t in allowed_types):
        raise HermesWorkerError(
            problem="output-schema-validation-failed",
            title="Model output violated schema (type)",
            detail=f"Value at '{path}' expected type {allowed_types!r}, got {type(instance).__name__}.",
            status=422,
            exit_code=4,
            retryable=True,
        )

    if isinstance(instance, dict) and ("properties" in schema or "object" in allowed_types):
        props = schema.get("properties", {})
        req = schema.get("required", [])
        for rk in req:
            if rk not in instance:
                raise HermesWorkerError(
                    problem="output-schema-validation-failed",
                    title="Model output missing required key",
                    detail=f"Object at '{path}' is missing required key '{rk}'.",
                    status=422,
                    exit_code=4,
                    retryable=True,
                )
        if schema.get("additionalProperties") is False and isinstance(props, dict):
            extra = sorted(set(instance.keys()) - set(props.keys()))
            if extra:
                raise HermesWorkerError(
                    problem="output-schema-validation-failed",
                    title="Model output contained unexpected keys",
                    detail=f"Object at '{path}' contained disallowed additional properties: {extra}.",
                    status=422,
                    exit_code=4,
                    retryable=True,
                )
        if isinstance(props, dict):
            for pk, pv in instance.items():
                if pk in props and isinstance(props[pk], dict):
                    validate_instance_against_schema(pv, props[pk], f"{path}.{pk}", root)

    if isinstance(instance, list) and isinstance(schema.get("items"), dict):
        item_schema = schema["items"]
        for idx, elem in enumerate(instance):
            validate_instance_against_schema(elem, item_schema, f"{path}[{idx}]", root)


def parse_structured_json_output(raw_text: str) -> object:
    cleaned = raw_text.strip()
    m_fence = FENCED_JSON_RE.match(cleaned)
    if m_fence is not None:
        cleaned = m_fence.group(1).strip()
    return json.loads(cleaned)


def build_hermes_cmd(
    *,
    exe_path: Path,
    cwd: Path,
    route: TargetRoute,
    sandbox: str,
    toolsets: str,
    max_turns: int,
    resume_session_id: str | None = None,
    profile: str | None = None,
    _allow_test_script: bool = False,
) -> list[str]:
    if sandbox not in VALID_SANDBOX_MODES:
        raise HermesWorkerError(
            problem="forbidden-flag",
            title="Unsupported sandbox mode",
            detail=f"Sandbox mode '{sandbox}' is not allowed.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    validated_toolsets = validate_toolsets_value(
        toolsets,
        allow_workspace_write=(sandbox == "workspace-write"),
    )
    if max_turns < 1 or max_turns > 64:
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --max-turns",
            detail=f"--max-turns must be in 1..64, got {max_turns}.",
            status=400,
            exit_code=1,
            retryable=False,
        )

    prefix = _exe_invocation_prefix(exe_path, _allow_test_script=_allow_test_script)
    cmd: list[str] = [*prefix]

    if profile is not None and profile.strip():
        clean_prof = profile.strip()
        if clean_prof.startswith("-"):
            raise HermesWorkerError(
                problem="invalid-arguments",
                title="Invalid --profile value",
                detail=f"Invalid profile identifier '{profile}'.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        cmd.extend(["-p", clean_prof])

    cmd.extend(
        [
            "chat",
            "-Q",
            "--format",
            "stream-json",
            "--source",
            "tool",
            "--in",
            str(cwd),
            route.isolation_flag,
            "-t",
            validated_toolsets,
            "--max-turns",
            str(max_turns),
            "--reasoning",
            route.reasoning,
        ]
    )

    if route.provider and route.provider != "auto":
        cmd.extend(["--provider", route.provider])
    if route.model:
        cmd.extend(["-m", route.model])
    if route.provider == "custom":
        assert route.base_url is not None
        cmd.extend(["--base-url", route.base_url, "--api-key", "local"])
    if sandbox == "workspace-write":
        cmd.append("--yolo")
    if resume_session_id is not None:
        clean_sid = validate_hermes_session_id(resume_session_id)
        cmd.extend(["--resume", clean_sid])

    cmd.extend(["--query-file", "-"])
    return cmd


def default_session_store_dir(env: Mapping[str, str] | None = None) -> Path:
    src = os.environ if env is None else env
    if os.name == "nt":
        local_app = src.get("LOCALAPPDATA", "").strip()
        base = Path(local_app) if local_app else (Path.home() / "AppData" / "Local")
        return base / "terukirdo" / "hermes_worker" / "sessions"
    xdg_state = src.get("XDG_STATE_HOME", "").strip()
    base = Path(xdg_state) if xdg_state else (Path.home() / ".local" / "state")
    return base / "terukirdo" / "hermes_worker" / "sessions"


def resolve_session_store_dir(
    override_dir: str | None,
    repo_root: Path | None,
    *,
    run_temp_dir: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Path:
    raw_dir = (
        Path(override_dir.strip()).expanduser()
        if (isinstance(override_dir, str) and override_dir.strip())
        else default_session_store_dir(env)
    )
    resolved = raw_dir.resolve(strict=False)
    if repo_root is not None and _is_subpath_or_equal(resolved, repo_root):
        raise HermesWorkerError(
            problem="unsafe-store-dir",
            title="Repo-local session store rejected",
            detail=f"Session store directory '{resolved}' must reside outside repository root '{repo_root}'.",
            status=403,
            exit_code=4,
            retryable=False,
        )
    if run_temp_dir is not None and _is_subpath_or_equal(resolved, run_temp_dir):
        raise HermesWorkerError(
            problem="unsafe-store-dir",
            title="Child TEMP session store rejected",
            detail="Session store directory cannot reside inside child per-run TEMP directory.",
            status=403,
            exit_code=4,
            retryable=False,
        )
    return resolved


def validate_session_slug(slug: str) -> str:
    clean = slug.strip() if isinstance(slug, str) else ""
    if not clean or ".." in clean or not SESSION_SLUG_RE.fullmatch(clean):
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --session slug",
            detail=f"Session slug '{slug}' must match ^[A-Za-z0-9][A-Za-z0-9._-]{{0,63}}$ without '..'.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    return clean


def session_record_key(norm_repo_root: str, session_slug: str) -> str:
    return hashlib.sha256(f"{norm_repo_root}:{session_slug}".encode("utf-8")).hexdigest()


def _is_pid_alive(pid: int) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        k32.OpenProcess.restype = ctypes.c_void_p
        k32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        k32.GetExitCodeProcess.restype = ctypes.c_int
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        k32.CloseHandle.restype = ctypes.c_int

        handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid)
        if not handle:
            return ctypes.get_last_error() == ERROR_ACCESS_DENIED
        try:
            exit_code = ctypes.c_uint32(0)
            ok = k32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
            if not ok:
                return True
            return exit_code.value == STILL_ACTIVE
        finally:
            k32.CloseHandle(handle)
    else:
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False


def acquire_excl_lock(
    lock_path: Path,
    *,
    problem_slug: str = "session-locked",
    stale_seconds: float = SESSION_LOCK_STALE_SECONDS,
) -> str:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    nonce = uuid.uuid4().hex
    now = time.time()
    payload = json.dumps({"pid": os.getpid(), "acquired_utc": now, "nonce": nonce}).encode("utf-8")

    win_perm_streak = 0
    for attempt in range(4):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except PermissionError as exc:
            if getattr(exc, "winerror", None) in (5, 32) and win_perm_streak < 3:
                win_perm_streak += 1
                time.sleep(0.02 * win_perm_streak)
                continue
            break
        except FileExistsError:
            if attempt == 1:
                break
            is_stale_or_dead = False
            try:
                raw = lock_path.read_text(encoding="utf-8")
                meta = json.loads(raw)
                holder_pid = int(meta.get("pid", -1))
                acquired = float(meta.get("acquired_utc", 0.0))
                if (time.time() - acquired) > stale_seconds or not _is_pid_alive(holder_pid):
                    is_stale_or_dead = True
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                try:
                    age = time.time() - lock_path.stat().st_mtime
                    if age > stale_seconds:
                        is_stale_or_dead = True
                except OSError:
                    is_stale_or_dead = True

            if is_stale_or_dead:
                try:
                    lock_path.unlink()
                except FileNotFoundError:
                    pass
                except OSError:
                    break
                continue
            break
        else:
            try:
                os.write(fd, payload)
                os.fsync(fd)
            finally:
                os.close(fd)
            return nonce

    raise HermesWorkerError(
        problem=problem_slug,
        title="Concurrent Hermes session/workspace lock contention",
        detail=f"Lock '{lock_path.name}' is currently held by another active process.",
        status=409,
        exit_code=4,
        retryable=True,
    )


def _is_coralbricks_route(route: TargetRoute, effective_profile: str | None) -> bool:
    if route.provider.strip().lower() == CORALBRICKS_DEFAULT_PROVIDER:
        return True
    if route.preset.strip().lower() in {"coral", "coralbricks"}:
        return True
    if (effective_profile or "").strip().lower() == CORALBRICKS_DEFAULT_PROFILE:
        return True
    return False


def acquire_excl_lock_with_wait(
    lock_path: Path,
    *,
    wait_budget: float,
    poll_interval: float = CORALBRICKS_LOCK_POLL_SECONDS,
    problem_slug: str = "provider-concurrency-locked",
    stale_seconds: float = SESSION_LOCK_STALE_SECONDS,
) -> str:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    nonce = uuid.uuid4().hex
    wait_start = time.monotonic()
    effective_budget = max(0.0, float(wait_budget))
    win_perm_streak = 0

    while True:
        now = time.time()
        payload = json.dumps(
            {"pid": os.getpid(), "acquired_utc": now, "nonce": nonce},
            allow_nan=False,
        ).encode("utf-8")
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except PermissionError as exc:
            if getattr(exc, "winerror", None) in (5, 32):
                win_perm_streak += 1
                if win_perm_streak >= 10:
                    raise
                elapsed = time.monotonic() - wait_start
                remaining = effective_budget - elapsed
                if remaining <= 0.0:
                    break
                time.sleep(min(max(0.005, poll_interval), remaining))
                continue
            raise
        except FileExistsError:
            win_perm_streak = 0
            is_stale_or_dead = False
            try:
                raw = lock_path.read_text(encoding="utf-8")
                meta = json.loads(raw)
                if not isinstance(meta, dict) or "pid" not in meta or "acquired_utc" not in meta:
                    raise ValueError("incomplete lock metadata")
                holder_pid = int(meta["pid"])
                acquired = float(meta["acquired_utc"])
                if (time.time() - acquired) > stale_seconds or not _is_pid_alive(holder_pid):
                    is_stale_or_dead = True
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                # CRITICAL RACE GUARD: never unlink a freshly created 0-byte or in-flight lock
                # file whose owner called os.open() and has not yet completed os.write()!
                try:
                    age = time.time() - lock_path.stat().st_mtime
                    if age > stale_seconds:
                        is_stale_or_dead = True
                except FileNotFoundError:
                    continue
                except OSError:
                    is_stale_or_dead = False

            if is_stale_or_dead:
                try:
                    lock_path.unlink()
                except FileNotFoundError:
                    continue
                except OSError:
                    pass
                else:
                    continue

            elapsed = time.monotonic() - wait_start
            remaining = effective_budget - elapsed
            if remaining <= 0.0:
                break
            time.sleep(min(max(0.005, poll_interval), remaining))
        else:
            try:
                os.write(fd, payload)
                os.fsync(fd)
            finally:
                os.close(fd)
            return nonce

    raise HermesWorkerError(
        problem=problem_slug,
        title="CoralBricks single-concurrency lock timeout",
        detail=(
            "CoralBricks enforces strict concurrency=1; another active CoralBricks request "
            "did not finish within the wait budget."
        ),
        status=409,
        exit_code=4,
        retryable=True,
    )


def release_excl_lock(lock_path: Path, nonce: str) -> None:
    try:
        raw = lock_path.read_text(encoding="utf-8")
        meta = json.loads(raw)
        if isinstance(meta, dict) and meta.get("nonce") == nonce:
            lock_path.unlink(missing_ok=True)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        pass


def atomic_write_json(target_path: Path, data: dict[str, Any]) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = (json.dumps(data, ensure_ascii=True, allow_nan=False, indent=2) + "\n").encode("utf-8")
    tmp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=str(target_path.parent),
            prefix=".tmp_hermes_",
            suffix=".json",
            delete=False,
        ) as tf:
            tmp_name = tf.name
            tf.write(serialized)
            tf.flush()
            os.fsync(tf.fileno())
        _met.win_safe_replace(tmp_name, str(target_path))
        tmp_name = None
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def load_and_validate_resume_session(
    *,
    record_path: Path,
    session_slug: str,
    norm_repo_root: str,
    requested_sandbox: str | None,
    requested_toolsets: str | None,
    requested_preset: str | None,
    requested_provider: str | None,
    requested_model: str | None,
    requested_base_url: str | None,
    requested_reasoning: str | None,
    requested_max_turns: int | None,
    requested_profile: str | None = None,
) -> dict[str, Any]:
    if not record_path.is_file():
        raise HermesWorkerError(
            problem="session-not-found",
            title="Session record not found for resume",
            detail=f"No persisted Hermes session found for '{session_slug}'. Run 'exec --session {session_slug}' first.",
            status=409,
            exit_code=4,
            retryable=False,
        )
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HermesWorkerError(
            problem="session-corrupted",
            title="Corrupted session record",
            detail=f"Cannot parse session record for '{session_slug}': {exc}",
            status=409,
            exit_code=4,
            retryable=False,
        ) from exc

    if not isinstance(record, dict):
        raise HermesWorkerError(
            problem="session-corrupted",
            title="Invalid session record payload",
            detail="Persisted session record is not a JSON object.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    rec_cwd = str(record.get("cwd", ""))
    if rec_cwd != norm_repo_root:
        raise HermesWorkerError(
            problem="session-cwd-mismatch",
            title="Session working directory mismatch",
            detail=f"Session '{session_slug}' belongs to '{rec_cwd}', not '{norm_repo_root}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    raw_hsid = str(record.get("hermes_session_id", ""))
    validate_hermes_session_id(raw_hsid)

    saved_sandbox = str(record.get("sandbox", "read-only"))
    if saved_sandbox not in VALID_SANDBOX_MODES:
        raise HermesWorkerError(
            problem="session-corrupted",
            title="Invalid sandbox in session record",
            detail=f"Session '{session_slug}' has unsupported sandbox '{saved_sandbox}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    if requested_sandbox is not None and requested_sandbox != saved_sandbox:
        if requested_sandbox == "workspace-write" and saved_sandbox == "read-only":
            raise HermesWorkerError(
                problem="sandbox-escalation",
                title="Session sandbox escalation denied",
                detail=f"Cannot escalate session '{session_slug}' from 'read-only' to 'workspace-write' on resume.",
                status=409,
                exit_code=4,
                retryable=False,
            )
        raise HermesWorkerError(
            problem="session-policy-mismatch",
            title="Session frozen sandbox policy mismatch",
            detail=f"Hermes gateway freezes creation policy; cannot switch '{session_slug}' from '{saved_sandbox}' to '{requested_sandbox}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    saved_toolsets = str(record.get("toolsets", ""))
    if requested_toolsets is not None:
        norm_req_ts = validate_toolsets_value(
            requested_toolsets,
            allow_workspace_write=(saved_sandbox == "workspace-write"),
        )
        if norm_req_ts != saved_toolsets:
            raise HermesWorkerError(
                problem="session-policy-mismatch",
                title="Session frozen toolset policy mismatch",
                detail=f"Session '{session_slug}' froze toolsets={saved_toolsets!r}, got {norm_req_ts!r}.",
                status=409,
                exit_code=4,
                retryable=False,
            )

    saved_preset = str(record.get("preset", "auto"))
    saved_provider = str(record.get("provider", "auto"))
    saved_model = str(record.get("model", ""))
    saved_base_url = record.get("base_url")
    saved_reasoning = str(record.get("reasoning", "medium"))
    saved_max_turns = int(record.get("max_turns", 1))

    if requested_preset is not None and requested_preset.strip().lower() != saved_preset.lower():
        raise HermesWorkerError(
            problem="session-policy-mismatch",
            title="Session frozen preset mismatch",
            detail=f"Session '{session_slug}' froze preset='{saved_preset}', got '{requested_preset}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )
    if requested_provider is not None and requested_provider.strip() != saved_provider:
        raise HermesWorkerError(
            problem="session-policy-mismatch",
            title="Session frozen provider mismatch",
            detail=f"Session '{session_slug}' froze provider='{saved_provider}', got '{requested_provider}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )
    if requested_model is not None and requested_model.strip() != saved_model:
        raise HermesWorkerError(
            problem="session-policy-mismatch",
            title="Session frozen model mismatch",
            detail=f"Session '{session_slug}' froze model='{saved_model}', got '{requested_model}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )
    if requested_base_url is not None:
        _, norm_req_url = validate_loopback_base_url(requested_base_url.strip())
        if norm_req_url != (saved_base_url or None):
            raise HermesWorkerError(
                problem="session-policy-mismatch",
                title="Session frozen base_url mismatch",
                detail=f"Session '{session_slug}' froze base_url={saved_base_url!r}, got {norm_req_url!r}.",
                status=409,
                exit_code=4,
                retryable=False,
            )
    if requested_reasoning is not None and requested_reasoning.strip().lower() != saved_reasoning.lower():
        raise HermesWorkerError(
            problem="session-policy-mismatch",
            title="Session frozen reasoning mismatch",
            detail=f"Session '{session_slug}' froze reasoning='{saved_reasoning}', got '{requested_reasoning}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )
    if requested_max_turns is not None and int(requested_max_turns) != saved_max_turns:
        raise HermesWorkerError(
            problem="session-policy-mismatch",
            title="Session frozen max_turns mismatch",
            detail=f"Session '{session_slug}' froze max_turns={saved_max_turns}, got {requested_max_turns}.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    raw_saved_prof = record.get("profile")
    saved_profile = (
        raw_saved_prof.strip() if (isinstance(raw_saved_prof, str) and raw_saved_prof.strip()) else None
    )
    if requested_profile is not None:
        norm_req_prof = requested_profile.strip() or None
        if norm_req_prof != saved_profile:
            raise HermesWorkerError(
                problem="session-policy-mismatch",
                title="Session frozen profile mismatch",
                detail=f"Session '{session_slug}' froze profile={saved_profile!r}, got {norm_req_prof!r}.",
                status=409,
                exit_code=4,
                retryable=False,
            )

    round_count = int(record.get("round_count", 1))
    if round_count >= MAX_RESUME_ROUNDS:
        raise HermesWorkerError(
            problem="session-round-limit",
            title="Maximum rework rounds reached",
            detail=f"Session '{session_slug}' already completed {round_count} rounds (max {MAX_RESUME_ROUNDS}).",
            status=409,
            exit_code=4,
            retryable=False,
        )

    updated_epoch = float(record.get("updated_epoch", 0.0))
    idle_age = time.time() - updated_epoch
    if idle_age >= SESSION_IDLE_TTL_SECONDS:
        raise HermesWorkerError(
            problem="session-expired",
            title="Session warm-cache TTL expired",
            detail=f"Session '{session_slug}' idle age {int(idle_age)}s exceeds {int(SESSION_IDLE_TTL_SECONDS)}s limit.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    return record


def _create_win32_job_object() -> tuple[object, int]:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    k32.CreateJobObjectW.restype = ctypes.c_void_p
    k32.SetInformationJobObject.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_uint32,
    ]
    k32.SetInformationJobObject.restype = ctypes.c_int
    k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    k32.AssignProcessToJobObject.restype = ctypes.c_int
    k32.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.TerminateJobObject.restype = ctypes.c_int
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    k32.CloseHandle.restype = ctypes.c_int

    job_handle = k32.CreateJobObjectW(None, None)
    if not job_handle:
        err = ctypes.get_last_error()
        raise OSError(err, f"CreateJobObjectW failed (WinError {err})")

    info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    # Non-breakaway containment: intentionally omit 0x0800 (BREAKAWAY_OK) and 0x1000 (SILENT_BREAKAWAY_OK)
    # so Hermes gateway auto-start falls back to in-job execution and cannot outlive parent termination.
    info.BasicLimitInformation.LimitFlags = (
        JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION
    )
    ok = k32.SetInformationJobObject(
        ctypes.c_void_p(job_handle),
        JOB_OBJECT_EXTENDED_LIMIT_INFO_CLASS,
        ctypes.byref(info),
        ctypes.sizeof(info),
    )
    if not ok:
        err = ctypes.get_last_error()
        k32.CloseHandle(ctypes.c_void_p(job_handle))
        raise OSError(err, f"SetInformationJobObject failed (WinError {err})")

    return k32, int(job_handle)


def _terminate_process_tree(
    proc: subprocess.Popen[bytes],
    *,
    win_k32: object | None = None,
    win_job_handle: int | None = None,
) -> None:
    if os.name == "nt":
        if win_k32 is not None and win_job_handle:
            try:
                win_k32.TerminateJobObject(ctypes.c_void_p(win_job_handle), 1)  # type: ignore[attr-defined]
            except Exception:
                pass
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except Exception:
            pass
        try:
            proc.kill()
        except Exception:
            pass
    else:
        try:
            pgid = os.getpgid(proc.pid)
            os.killpg(pgid, signal.SIGKILL)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


def execute_hermes_process(
    cmd: list[str],
    *,
    cwd: Path,
    child_env: dict[str, str],
    stdin_mode: str,
    sandbox: str,
    prompt_bytes: bytes = b"",
    wall_budget: float = 300.0,
    idle_budget: float = 150.0,
    parse_jsonl: bool = True,
) -> ProcessRunResult:
    start_mono = time.monotonic()
    stdout_ring = ByteRingBuffer(STDOUT_RING_MAX_BYTES)
    stderr_ring = ByteRingBuffer(STDERR_RING_MAX_BYTES)

    state_lock = threading.Lock()
    last_activity = [start_mono]
    parsed_session_id: list[str | None] = [None]
    invalid_sid_err: list[str | None] = [None]
    text_chunks: list[str] = []
    result_text: list[str | None] = [None]
    result_exit_code: list[int | None] = [None]
    result_error: list[str | None] = [None]
    tool_calls_count = [0]
    usage = {
        "input_tokens": 0,
        "cached_input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }
    kill_switch_reason: list[str | None] = [None]
    kill_switch_tool: list[str | None] = [None]
    wake_event = threading.Event()

    popen_kwargs: dict[str, object] = {
        "cwd": str(cwd),
        "env": child_env,
        "shell": False,
        "stdin": subprocess.PIPE if stdin_mode == "pipe" else subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
    }
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200) | getattr(
            subprocess, "CREATE_NO_WINDOW", 0x08000000
        )
        popen_kwargs["creationflags"] = creationflags
    else:
        popen_kwargs["start_new_session"] = True

    win_k32: object | None = None
    win_job_handle: int | None = None
    if os.name == "nt":
        try:
            win_k32, win_job_handle = _create_win32_job_object()
        except OSError as exc:
            raise HermesWorkerError(
                problem="job-object-unavailable",
                title="Win32 Job Object creation failed",
                detail=f"Failed to initialize Win32 Job Object containment: {exc}",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="win32_job_object_failed",
            ) from exc

    proc: subprocess.Popen[bytes] | None = None
    try:
        try:
            proc = subprocess.Popen(cmd, **popen_kwargs)  # type: ignore[arg-type]
        except OSError as exc:
            raise HermesWorkerError(
                problem="spawn-failed",
                title="Failed to spawn Hermes binary",
                detail=f"OS error spawning Hermes process: {exc}",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="spawn_failed",
            ) from exc

        # Attach non-breakaway Win32 Job Object BEFORE writing stdin so gateway_chat.py
        # (blocked on sys.stdin.read()) cannot spawn a gateway daemon outside the job.
        if os.name == "nt":
            assert win_k32 is not None and win_job_handle is not None
            proc_handle = int(getattr(proc, "_handle", 0))
            assigned = win_k32.AssignProcessToJobObject(  # type: ignore[attr-defined]
                ctypes.c_void_p(win_job_handle),
                ctypes.c_void_p(proc_handle),
            )
            if not assigned:
                err = ctypes.get_last_error()
                try:
                    proc.kill()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=3)
                except Exception:
                    pass
                raise HermesWorkerError(
                    problem="job-object-attach-failed",
                    title="Failed to attach Hermes process to Win32 Job Object",
                    detail=f"AssignProcessToJobObject failed (WinError {err}); aborted fail-closed before prompt transmission.",
                    status=503,
                    exit_code=2,
                    retryable=False,
                    unavailable_tag="win32_job_attach_failed",
                )

        def _touch_activity() -> None:
            with state_lock:
                last_activity[0] = time.monotonic()

        def _record_session_id_locked(raw_sid: object) -> None:
            if not isinstance(raw_sid, str) or not raw_sid:
                return
            clean = raw_sid.strip()
            if not clean or ".." in clean or not HERMES_SESSION_ID_RE.fullmatch(clean):
                if invalid_sid_err[0] is None:
                    invalid_sid_err[0] = f"Invalid or path-traversal Hermes session_id emitted: {raw_sid!r}"
                    wake_event.set()
                return
            parsed_session_id[0] = clean

        def _inspect_jsonl_line(raw_line: bytes) -> None:
            stripped = raw_line.strip()
            if not stripped or not stripped.startswith(b"{"):
                return
            try:
                evt = json.loads(stripped.decode("utf-8", errors="replace"))
            except (ValueError, TypeError):
                return
            if not isinstance(evt, dict):
                return
            etype = str(evt.get("type", ""))
            with state_lock:
                if etype == "system":
                    _record_session_id_locked(evt.get("session_id"))
                elif etype == "text":
                    txt = evt.get("text")
                    if isinstance(txt, str) and txt:
                        text_chunks.append(txt)
                elif etype == "tool_use":
                    tool_calls_count[0] += 1
                    tname = str(evt.get("name") or "").strip()
                    if sandbox != "workspace-write":
                        if kill_switch_reason[0] is None:
                            kill_switch_tool[0] = tname or "unknown"
                            kill_switch_reason[0] = (
                                f"Layer-3 zero-tool kill-switch (T12): forbidden tool_use '{tname or 'unknown'}' "
                                "detected during read-only/review execution."
                            )
                            wake_event.set()
                    elif tname not in ALLOWED_WORKSPACE_WRITE_TOOLS:
                        if kill_switch_reason[0] is None:
                            kill_switch_tool[0] = tname or "unknown"
                            kill_switch_reason[0] = (
                                f"Layer-3 toolset kill-switch: forbidden tool_use '{tname or 'unknown'}' "
                                f"outside allowlist {sorted(ALLOWED_WORKSPACE_WRITE_TOOLS)}."
                            )
                            wake_event.set()
                elif etype == "result":
                    _record_session_id_locked(evt.get("session_id"))
                    r_txt = evt.get("text")
                    if isinstance(r_txt, str):
                        result_text[0] = r_txt
                    r_ec = evt.get("exit_code")
                    if isinstance(r_ec, int) and not isinstance(r_ec, bool):
                        result_exit_code[0] = r_ec
                    r_err = evt.get("error")
                    if isinstance(r_err, str) and r_err.strip():
                        result_error[0] = r_err.strip()
                    toks = evt.get("tokens")
                    if isinstance(toks, dict):
                        in_t = toks.get("input", toks.get("input_tokens"))
                        cache_t = toks.get("cache_read", toks.get("cached_input_tokens"))
                        out_t = toks.get("output", toks.get("output_tokens"))
                        tot_t = toks.get("total", toks.get("total_tokens"))
                        if isinstance(in_t, int) and not isinstance(in_t, bool) and in_t >= 0:
                            usage["input_tokens"] = in_t
                        if isinstance(cache_t, int) and not isinstance(cache_t, bool) and cache_t >= 0:
                            usage["cached_input_tokens"] = cache_t
                        if isinstance(out_t, int) and not isinstance(out_t, bool) and out_t >= 0:
                            usage["output_tokens"] = out_t
                        if isinstance(tot_t, int) and not isinstance(tot_t, bool) and tot_t >= 0:
                            usage["total_tokens"] = tot_t
                        elif usage["input_tokens"] + usage["output_tokens"] > 0:
                            usage["total_tokens"] = usage["input_tokens"] + usage["output_tokens"]
                elif etype == "error":
                    msg = evt.get("message") or evt.get("error")
                    if isinstance(msg, str) and msg.strip():
                        result_error[0] = msg.strip()

        def _check_raw_chunk_kill_switch(raw_chunk: bytes) -> None:
            if not parse_jsonl:
                return
            if sandbox != "workspace-write":
                if b'"tool_use"' in raw_chunk:
                    with state_lock:
                        if kill_switch_reason[0] is None:
                            kill_switch_tool[0] = "oversized_tool_use"
                            kill_switch_reason[0] = (
                                "Layer-3 zero-tool kill-switch (T12): 'tool_use' token detected in oversized stdout stream."
                            )
                            wake_event.set()
            else:
                if b'"tool_use"' in raw_chunk and any(
                    bad in raw_chunk
                    for bad in (
                        b"delegate_task",
                        b"execute_code",
                        b"cronjob_manage",
                        b"browser_",
                        b"x_search",
                        b"computer_use",
                    )
                ):
                    with state_lock:
                        if kill_switch_reason[0] is None:
                            kill_switch_tool[0] = "oversized_forbidden_tool"
                            kill_switch_reason[0] = (
                                "Layer-3 toolset kill-switch: forbidden tool token detected in oversized stdout stream."
                            )
                            wake_event.set()

        def _stdout_reader(pipe: object) -> None:
            oversize_discarding = False
            prev_tail = b""
            try:
                while True:
                    chunk: bytes = pipe.readline(MAX_LINE_BYTES)  # type: ignore[attr-defined]
                    if not chunk:
                        break
                    _touch_activity()
                    stdout_ring.append(chunk)
                    ends_nl = chunk.endswith(b"\n")
                    if oversize_discarding:
                        _check_raw_chunk_kill_switch(prev_tail + chunk)
                        prev_tail = b"" if ends_nl else chunk[-64:]
                        if ends_nl:
                            oversize_discarding = False
                        continue
                    if not ends_nl and len(chunk) >= MAX_LINE_BYTES:
                        _check_raw_chunk_kill_switch(chunk)
                        prev_tail = chunk[-64:]
                        oversize_discarding = True
                        continue
                    if parse_jsonl:
                        _inspect_jsonl_line(chunk)
            except Exception:
                pass
            finally:
                wake_event.set()

        def _stderr_reader(pipe: object) -> None:
            try:
                while True:
                    chunk: bytes = pipe.readline(MAX_LINE_BYTES)  # type: ignore[attr-defined]
                    if not chunk:
                        break
                    _touch_activity()
                    stderr_ring.append(chunk)
            except Exception:
                pass
            finally:
                wake_event.set()

        t_out = threading.Thread(target=_stdout_reader, args=(proc.stdout,), daemon=True)
        t_err = threading.Thread(target=_stderr_reader, args=(proc.stderr,), daemon=True)
        t_out.start()
        t_err.start()

        if stdin_mode == "pipe" and proc.stdin is not None:

            def _stdin_writer(pipe: object, payload: bytes) -> None:
                try:
                    mv = memoryview(payload)
                    offset = 0
                    step = 65536
                    while offset < len(mv):
                        n_written = pipe.write(mv[offset : offset + step])  # type: ignore[attr-defined]
                        if not n_written:
                            offset += step
                        else:
                            offset += n_written
                        _touch_activity()
                    pipe.flush()  # type: ignore[attr-defined]
                except Exception:
                    pass
                finally:
                    try:
                        pipe.close()  # type: ignore[attr-defined]
                    except Exception:
                        pass

            t_in = threading.Thread(
                target=_stdin_writer, args=(proc.stdin, prompt_bytes), daemon=True
            )
            t_in.start()
        else:
            t_in = None

        timed_out_kind: str | None = None
        root_exited_at: float | None = None

        while True:
            now = time.monotonic()
            with state_lock:
                ks = kill_switch_reason[0] or invalid_sid_err[0]
                idle_elapsed = now - last_activity[0]
            if ks is not None:
                _terminate_process_tree(proc, win_k32=win_k32, win_job_handle=win_job_handle)
                break

            if (now - start_mono) >= wall_budget:
                timed_out_kind = "wall"
                _terminate_process_tree(proc, win_k32=win_k32, win_job_handle=win_job_handle)
                break

            if idle_elapsed >= idle_budget:
                timed_out_kind = "idle"
                _terminate_process_tree(proc, win_k32=win_k32, win_job_handle=win_job_handle)
                break

            rc = proc.poll()
            if rc is not None:
                if not t_out.is_alive() and not t_err.is_alive():
                    break
                if root_exited_at is None:
                    root_exited_at = now
                elif (now - root_exited_at) >= 0.4:
                    _terminate_process_tree(proc, win_k32=win_k32, win_job_handle=win_job_handle)
                    break

            wake_event.wait(timeout=0.025)
            wake_event.clear()

        try:
            proc.wait(timeout=3.0)
        except Exception:
            _terminate_process_tree(proc, win_k32=win_k32, win_job_handle=win_job_handle)
            try:
                proc.wait(timeout=2.0)
            except Exception:
                pass

        if t_in is not None:
            t_in.join(timeout=1.0)
        t_out.join(timeout=2.0)
        t_err.join(timeout=2.0)

        for stream in (proc.stdout, proc.stderr, proc.stdin):
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass

        duration_ms = max(0, int((time.monotonic() - start_mono) * 1000))
        with state_lock:
            final_stream_msg = (
                result_text[0]
                if (result_text[0] is not None and result_text[0] != "")
                else "".join(text_chunks)
            )
            return ProcessRunResult(
                returncode=proc.returncode,
                stdout_tail=stdout_ring.getvalue(),
                stderr_tail=stderr_ring.getvalue(),
                hermes_session_id=parsed_session_id[0],
                stream_last_message=final_stream_msg,
                usage=dict(usage),
                tool_calls_observed=tool_calls_count[0],
                result_exit_code=result_exit_code[0],
                result_error_message=result_error[0],
                timed_out_kind=timed_out_kind,
                kill_switch_reason=kill_switch_reason[0],
                kill_switch_tool=kill_switch_tool[0],
                invalid_session_id_error=invalid_sid_err[0],
                duration_ms=duration_ms,
            )
    finally:
        if os.name == "nt" and win_k32 is not None and win_job_handle:
            try:
                win_k32.TerminateJobObject(ctypes.c_void_p(win_job_handle), 0)  # type: ignore[attr-defined]
            except Exception:
                pass
            try:
                win_k32.CloseHandle(ctypes.c_void_p(win_job_handle))  # type: ignore[attr-defined]
            except Exception:
                pass


def _fingerprint_fs_entry(path: Path) -> tuple[str, str]:
    try:
        st = os.lstat(path)
    except OSError:
        return ("missing", "")
    if _is_lstat_reparse_or_symlink(st):
        try:
            target = os.readlink(path)
        except OSError:
            target = "reparse"
        return (
            "reparse",
            hashlib.sha256(str(target).encode("utf-8", errors="replace")).hexdigest(),
        )
    if stat.S_ISREG(st.st_mode):
        try:
            digest = _sha256_file(path)
        except OSError:
            digest = f"unreadable:{st.st_size}:{st.st_mtime_ns}"
        return (f"file:nlink={st.st_nlink}", digest)
    if stat.S_ISDIR(st.st_mode):
        return ("dir", "")
    return (f"other:{stat.S_IFMT(st.st_mode)}", "")


def _hash_tree_entries(
    base_root: Path,
    target_rel_posix: str,
    out: dict[str, tuple[str, str]],
    *,
    exclude_rel_prefixes: tuple[str, ...] = (),
    exclude_exact: frozenset[str] = frozenset(),
) -> None:
    target = base_root / Path(*target_rel_posix.split("/"))
    try:
        st = os.lstat(target)
    except OSError:
        return

    if target_rel_posix in exclude_exact or any(
        target_rel_posix == p or target_rel_posix.startswith(p + "/")
        for p in exclude_rel_prefixes
    ):
        return

    if _is_lstat_reparse_or_symlink(st) or not stat.S_ISDIR(st.st_mode):
        out[target_rel_posix] = _fingerprint_fs_entry(target)
        return

    stack: list[tuple[Path, str]] = [(target, target_rel_posix)]
    while stack:
        cur_dir, cur_rel = stack.pop()
        try:
            with os.scandir(cur_dir) as it:
                entries = sorted(list(it), key=lambda e: e.name)
        except OSError:
            continue
        for entry in entries:
            child_rel = f"{cur_rel}/{entry.name}"
            if child_rel in exclude_exact or any(
                child_rel == p or child_rel.startswith(p + "/") for p in exclude_rel_prefixes
            ):
                continue
            child_path = Path(entry.path)
            try:
                cst = os.lstat(child_path)
            except OSError:
                continue
            if _is_lstat_reparse_or_symlink(cst) or not stat.S_ISDIR(cst.st_mode):
                out[child_rel] = _fingerprint_fs_entry(child_path)
            else:
                stack.append((child_path, child_rel))


def _capture_git_protected_hashes(repo_root: Path) -> dict[str, tuple[str, str]]:
    hashes: dict[str, tuple[str, str]] = {}
    dot_git = repo_root / ".git"
    try:
        st = os.lstat(dot_git)
    except OSError:
        return hashes

    if _is_lstat_reparse_or_symlink(st):
        hashes[".git"] = _fingerprint_fs_entry(dot_git)
        return hashes

    if stat.S_ISREG(st.st_mode):
        hashes[".git"] = _fingerprint_fs_entry(dot_git)
        try:
            txt = dot_git.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            txt = ""
        if txt.lower().startswith("gitdir:"):
            raw_gd = txt.split(":", 1)[1].strip()
            git_dir = (repo_root / raw_gd).resolve(strict=False)
            for sub in ("config", "config.worktree", "hooks", "info", "packed-refs"):
                _hash_tree_entries(git_dir, sub, hashes)
            commondir_file = git_dir / "commondir"
            if commondir_file.is_file():
                try:
                    cd_rel = commondir_file.read_text(encoding="utf-8", errors="replace").strip()
                    common_dir = (git_dir / cd_rel).resolve(strict=False)
                    common_hashes: dict[str, tuple[str, str]] = {}
                    for sub in ("config", "config.worktree", "hooks", "info", "packed-refs"):
                        _hash_tree_entries(common_dir, sub, common_hashes)
                    for k, v in common_hashes.items():
                        hashes[f"commondir/{k}"] = v
                except OSError:
                    pass
        return hashes

    if stat.S_ISDIR(st.st_mode):
        for sub in (
            ".git/config",
            ".git/config.worktree",
            ".git/hooks",
            ".git/info",
            ".git/packed-refs",
        ):
            _hash_tree_entries(repo_root, sub, hashes)
    return hashes


def _capture_worktree_protected_hashes(
    repo_root: Path,
    allowed_set: frozenset[str],
) -> dict[str, tuple[str, str]]:
    hashes: dict[str, tuple[str, str]] = {}
    for pf in PERMANENT_PROTECTED_FILES:
        _hash_tree_entries(repo_root, pf, hashes)
    _hash_tree_entries(
        repo_root,
        ".agents",
        hashes,
        exclude_rel_prefixes=(".agents/state",),
    )
    _hash_tree_entries(repo_root, "scripts/harness", hashes)
    _hash_tree_entries(
        repo_root,
        "tests",
        hashes,
        exclude_exact=allowed_set,
    )
    return hashes


def _run_safe_git(
    repo_root: Path,
    empty_hooks_dir: Path,
    git_args: Sequence[str],
) -> subprocess.CompletedProcess[bytes]:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    cmd = [
        "git",
        "--no-optional-locks",
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.quotepath=false",
        "-c",
        f"core.hooksPath={empty_hooks_dir}",
        *git_args,
    ]
    return subprocess.run(
        cmd,
        cwd=str(repo_root),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
    )


def _parse_porcelain_z(raw_stdout: bytes) -> tuple[dict[str, str], set[str]]:
    entries: dict[str, str] = {}
    ignored_dirs: set[str] = set()
    tokens = raw_stdout.split(b"\x00")
    idx = 0
    n = len(tokens)
    while idx < n:
        rec = tokens[idx]
        idx += 1
        if len(rec) < 4:
            continue
        xy = rec[:2].decode("ascii", errors="replace")
        raw_path = rec[3:].decode("utf-8", errors="replace").replace("\\", "/")
        if xy == "!!" and raw_path.endswith("/"):
            ignored_dirs.add(raw_path.rstrip("/"))
        clean_path = raw_path.rstrip("/")
        if clean_path:
            entries[clean_path] = xy
        if ("R" in xy or "C" in xy) and idx < n:
            orig_path = tokens[idx].decode("utf-8", errors="replace").replace("\\", "/").rstrip("/")
            idx += 1
            if orig_path:
                entries.setdefault(orig_path, xy)
    return entries, ignored_dirs


def _scan_worktree_reparse_points(repo_root: Path, skip_rel_dirs: set[str]) -> set[str]:
    reparse_paths: set[str] = set()
    default_skip = {".git", ".jj", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__"}
    stack: list[tuple[Path, str]] = [(repo_root, "")]
    while stack:
        cur_dir, cur_rel = stack.pop()
        try:
            with os.scandir(cur_dir) as it:
                entries = list(it)
        except OSError:
            continue
        for entry in entries:
            rel_posix = f"{cur_rel}/{entry.name}" if cur_rel else entry.name
            if not cur_rel and entry.name in VCS_INTERNAL_SEGMENTS:
                continue
            try:
                st = os.lstat(entry.path)
            except OSError:
                continue
            if _is_lstat_reparse_or_symlink(st):
                reparse_paths.add(rel_posix)
                continue
            if stat.S_ISDIR(st.st_mode):
                if entry.name in default_skip or rel_posix in skip_rel_dirs:
                    continue
                stack.append((Path(entry.path), rel_posix))
    return reparse_paths


def resolve_git_repo_root(cwd_arg: str | None) -> Path:
    base = Path(cwd_arg).expanduser() if (cwd_arg and cwd_arg.strip()) else Path.cwd()
    if not base.exists() or not base.is_dir():
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --cwd directory",
            detail=f"--cwd directory does not exist: {base}",
            status=400,
            exit_code=1,
            retryable=False,
        )
    cur = base.resolve(strict=False)
    for candidate in (cur, *cur.parents):
        if (candidate / ".git").exists():
            return candidate
    raise HermesWorkerError(
        problem="invalid-arguments",
        title="--cwd is not inside a Git repository",
        detail=f"Hermes worker requires a Git repository for pre/post integrity auditing, got: {cur}",
        status=400,
        exit_code=1,
        retryable=False,
    )


def capture_integrity_snapshot(
    repo_root: Path,
    allowed_files: Iterable[str] = (),
    *,
    empty_hooks_dir: Path | None = None,
) -> IntegritySnapshot:
    allowed_set = frozenset(allowed_files)
    git_protected = _capture_git_protected_hashes(repo_root)
    wt_protected = _capture_worktree_protected_hashes(repo_root, allowed_set)

    own_hooks = empty_hooks_dir is None
    hooks_dir = Path(tempfile.mkdtemp(prefix="terukirdo_empty_hooks_")) if own_hooks else empty_hooks_dir
    assert hooks_dir is not None
    try:
        r_head = _run_safe_git(repo_root, hooks_dir, ["rev-parse", "--verify", "HEAD"])
        r_sym = _run_safe_git(repo_root, hooks_dir, ["symbolic-ref", "-q", "HEAD"])
        r_refs = _run_safe_git(
            repo_root,
            hooks_dir,
            ["for-each-ref", "--format=%(refname)%00%(objectname)%00%(symref)"],
        )
        r_stash = _run_safe_git(repo_root, hooks_dir, ["stash", "list"])
        r_staged = _run_safe_git(repo_root, hooks_dir, ["diff", "--cached", "--raw", "-z"])
        r_idx_entries = _run_safe_git(repo_root, hooks_dir, ["ls-files", "-s", "-z"])
        r_idx_flags = _run_safe_git(repo_root, hooks_dir, ["ls-files", "-v", "-z"])
        r_status = _run_safe_git(
            repo_root,
            hooks_dir,
            ["status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching"],
        )
        if r_status.returncode != 0 or r_idx_entries.returncode != 0 or r_idx_flags.returncode != 0:
            raise HermesWorkerError(
                problem="git-snapshot-failed",
                title="Pre-run git status snapshot failed",
                detail=r_status.stderr.decode("utf-8", errors="replace").strip() or "git status/ls-files failed",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="git_snapshot_failed",
            )
    finally:
        if own_hooks:
            shutil.rmtree(hooks_dir, ignore_errors=True)

    status_entries, ignored_dirs = _parse_porcelain_z(r_status.stdout)
    pre_file_states: dict[str, tuple[str, str]] = {}
    for rel_p in set(status_entries.keys()) | set(allowed_set):
        if rel_p in ignored_dirs:
            continue
        pre_file_states[rel_p] = _fingerprint_fs_entry(repo_root / Path(*rel_p.split("/")))

    reparse_paths = _scan_worktree_reparse_points(repo_root, ignored_dirs)

    return IntegritySnapshot(
        git_protected_hashes=git_protected,
        worktree_protected_hashes=wt_protected,
        vcs_head=(r_head.returncode, r_head.stdout.decode("utf-8", errors="replace").strip()),
        vcs_symref=(r_sym.returncode, r_sym.stdout.decode("utf-8", errors="replace").strip()),
        vcs_refs_sha256=hashlib.sha256(r_refs.stdout).hexdigest(),
        vcs_stash_sha256=hashlib.sha256(r_stash.stdout).hexdigest(),
        vcs_staged_sha256=hashlib.sha256(r_staged.stdout).hexdigest(),
        vcs_index_entries_sha256=hashlib.sha256(r_idx_entries.stdout).hexdigest(),
        vcs_index_flags_sha256=hashlib.sha256(r_idx_flags.stdout).hexdigest(),
        pre_status_entries=status_entries,
        pre_ignored_dirs=ignored_dirs,
        pre_file_states=pre_file_states,
        pre_reparse_paths=reparse_paths,
    )


def _inspect_touched_path_links(repo_root: Path, rel_posix: str) -> str | None:
    parts = [p for p in rel_posix.split("/") if p]
    cur = repo_root
    for idx, part in enumerate(parts):
        cur = cur / part
        try:
            st = os.lstat(cur)
        except OSError:
            return None
        if _is_lstat_reparse_or_symlink(st):
            return "reparse_escape"
        if idx == len(parts) - 1 and stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
            return "hardlink_escape"
    if not _is_subpath_or_equal(cur, repo_root):
        return "reparse_escape"
    return None


def diff_integrity_snapshot(
    repo_root: Path,
    pre: IntegritySnapshot,
    *,
    sandbox: str,
    allowed_files: Iterable[str] = (),
    empty_hooks_dir: Path | None = None,
) -> tuple[list[str], list[dict[str, str]]]:
    allowed_set = frozenset(allowed_files) if sandbox == "workspace-write" else frozenset()
    violations: list[dict[str, str]] = []
    seen_violations: set[tuple[str, str]] = set()

    def _add_violation(path_str: str, kind: str) -> None:
        key = (path_str, kind)
        if key not in seen_violations:
            seen_violations.add(key)
            violations.append({"path": path_str, "kind": kind})

    # Post-Step 1: Hash .git/** & PROTECTED_PATHS FIRST before invoking any `git` command!
    post_git_protected = _capture_git_protected_hashes(repo_root)
    git_tampered = False
    for gk in sorted(set(pre.git_protected_hashes.keys()) | set(post_git_protected.keys())):
        if pre.git_protected_hashes.get(gk) != post_git_protected.get(gk):
            _add_violation(gk, "protected_tamper")
            git_tampered = True

    post_wt_protected = _capture_worktree_protected_hashes(repo_root, allowed_set)
    for wk in sorted(set(pre.worktree_protected_hashes.keys()) | set(post_wt_protected.keys())):
        if pre.worktree_protected_hashes.get(wk) != post_wt_protected.get(wk):
            link_kind = _inspect_touched_path_links(repo_root, wk)
            if link_kind is not None:
                _add_violation(wk, link_kind)
            _add_violation(wk, "protected_tamper")

    # CRITICAL CVE-2024-32002 / CVE-2025-48384 GUARD: If .git/** mutated, NEVER invoke `git`!
    if git_tampered:
        changed_protected = sorted({v["path"] for v in violations})
        return changed_protected, violations

    # Post-Step 2: Verify VCS HEAD, symbolic-ref, refs, stash, and index via hardened git flags
    own_hooks = empty_hooks_dir is None
    hooks_dir = Path(tempfile.mkdtemp(prefix="terukirdo_empty_hooks_")) if own_hooks else empty_hooks_dir
    assert hooks_dir is not None
    try:
        r_head = _run_safe_git(repo_root, hooks_dir, ["rev-parse", "--verify", "HEAD"])
        r_sym = _run_safe_git(repo_root, hooks_dir, ["symbolic-ref", "-q", "HEAD"])
        r_refs = _run_safe_git(
            repo_root,
            hooks_dir,
            ["for-each-ref", "--format=%(refname)%00%(objectname)%00%(symref)"],
        )
        r_stash = _run_safe_git(repo_root, hooks_dir, ["stash", "list"])
        r_staged = _run_safe_git(repo_root, hooks_dir, ["diff", "--cached", "--raw", "-z"])
        r_idx_entries = _run_safe_git(repo_root, hooks_dir, ["ls-files", "-s", "-z"])
        r_idx_flags = _run_safe_git(repo_root, hooks_dir, ["ls-files", "-v", "-z"])
        r_status = _run_safe_git(
            repo_root,
            hooks_dir,
            ["status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching"],
        )
    finally:
        if own_hooks:
            shutil.rmtree(hooks_dir, ignore_errors=True)

    post_head = (r_head.returncode, r_head.stdout.decode("utf-8", errors="replace").strip())
    post_sym = (r_sym.returncode, r_sym.stdout.decode("utf-8", errors="replace").strip())
    if post_head != pre.vcs_head or post_sym != pre.vcs_symref:
        _add_violation(".git/HEAD", "vcs_state")
    if hashlib.sha256(r_refs.stdout).hexdigest() != pre.vcs_refs_sha256:
        _add_violation(".git/refs", "vcs_state")
    if hashlib.sha256(r_stash.stdout).hexdigest() != pre.vcs_stash_sha256:
        _add_violation(".git/refs/stash", "vcs_state")
    if (
        r_staged.returncode != 0
        or r_idx_entries.returncode != 0
        or r_idx_flags.returncode != 0
        or hashlib.sha256(r_staged.stdout).hexdigest() != pre.vcs_staged_sha256
        or hashlib.sha256(r_idx_entries.stdout).hexdigest() != pre.vcs_index_entries_sha256
        or hashlib.sha256(r_idx_flags.stdout).hexdigest() != pre.vcs_index_flags_sha256
    ):
        _add_violation(".git/index", "vcs_state")

    if r_status.returncode != 0:
        _add_violation(".git/status", "vcs_state")
        return sorted({v["path"] for v in violations}), violations

    # Post-Step 3: Compare porcelain status + pre-dirty digests + reparse/hardlink + --allowed-file scope
    post_status_entries, post_ignored_dirs = _parse_porcelain_z(r_status.stdout)
    post_reparse_paths = _scan_worktree_reparse_points(repo_root, pre.pre_ignored_dirs)

    touched_files: set[str] = set()
    for new_rp in sorted(post_reparse_paths - pre.pre_reparse_paths):
        touched_files.add(new_rp)
        _add_violation(new_rp, "reparse_escape")

    for new_ig_dir in sorted(post_ignored_dirs - pre.pre_ignored_dirs):
        touched_files.add(new_ig_dir)

    candidate_paths = (
        set(pre.pre_file_states.keys())
        | set(post_status_entries.keys())
        | set(allowed_set)
    )
    for rel_p in sorted(candidate_paths):
        if rel_p in pre.pre_ignored_dirs:
            continue
        if rel_p in pre.pre_file_states:
            post_fp = _fingerprint_fs_entry(repo_root / Path(*rel_p.split("/")))
            if post_fp != pre.pre_file_states[rel_p]:
                touched_files.add(rel_p)
        else:
            if rel_p in post_status_entries:
                touched_files.add(rel_p)

    for rel_p in sorted(touched_files):
        link_kind = _inspect_touched_path_links(repo_root, rel_p)
        if link_kind is not None:
            _add_violation(rel_p, link_kind)
        if _is_permanently_protected_relpath(rel_p) or (
            (rel_p == "tests" or rel_p.startswith("tests/")) and rel_p not in allowed_set
        ):
            _add_violation(rel_p, "protected_tamper")
        elif rel_p not in allowed_set:
            _add_violation(rel_p, "out_of_scope")

    all_changed = sorted(
        touched_files | {v["path"] for v in violations if not v["path"].startswith(".git")}
    )
    return all_changed, violations


def _collect_untracked_review_diff_bytes(
    repo_root: Path,
    empty_hooks_dir: Path,
    current_len: int,
) -> bytes:
    if current_len > MAX_REVIEW_DIFF_BYTES:
        return b""
    r_untracked = _run_safe_git(
        repo_root,
        empty_hooks_dir,
        ["ls-files", "--others", "--exclude-standard", "-z"],
    )
    if r_untracked.returncode != 0 or not r_untracked.stdout:
        return b""

    resolved_repo = repo_root.resolve(strict=False)
    seen_rel: set[str] = set()
    candidates: list[tuple[str, Path, int]] = []
    for raw_item in r_untracked.stdout.split(b"\x00"):
        if not raw_item:
            continue
        try:
            rel_raw = raw_item.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if "\x00" in rel_raw or rel_raw.startswith(("/", "\\")):
            continue
        rel_p = rel_raw.replace("\\", "/").strip("/")
        if not rel_p or rel_p in seen_rel or (len(rel_p) >= 2 and rel_p[1] == ":"):
            continue
        parts = rel_p.split("/")
        if any(
            p in {"", ".", ".."}
            or p.lower() in VCS_INTERNAL_SEGMENTS
            or VCS_SHORTNAME_RE.match(p) is not None
            for p in parts
        ):
            continue

        cur_p = repo_root
        unsafe_entry = False
        leaf_st: os.stat_result | None = None
        for idx_seg, seg in enumerate(parts):
            cur_p = cur_p / seg
            try:
                seg_st = os.lstat(cur_p)
            except OSError:
                unsafe_entry = True
                break
            if (
                _is_lstat_reparse_or_symlink(seg_st)
                or cur_p.is_symlink()
                or (hasattr(os.path, "isjunction") and os.path.isjunction(cur_p))
            ):
                unsafe_entry = True
                break
            if idx_seg < len(parts) - 1:
                if not stat.S_ISDIR(seg_st.st_mode):
                    unsafe_entry = True
                    break
            else:
                if not stat.S_ISREG(seg_st.st_mode):
                    unsafe_entry = True
                    break
                leaf_st = seg_st

        if unsafe_entry or leaf_st is None:
            continue
        if not _is_subpath_or_equal(cur_p.resolve(strict=False), resolved_repo):
            continue

        seen_rel.add(rel_p)
        candidates.append((rel_p, cur_p, int(leaf_st.st_size)))

    candidates.sort(
        key=lambda item: (1 if item[0].lower().endswith((".md", ".txt")) else 0, item[0])
    )

    read_cap = MAX_REVIEW_DIFF_BYTES * 2 + 4096
    chunks: list[bytes] = []
    total_len = current_len
    for rel_p, full_p, file_size in candidates:
        if total_len > MAX_REVIEW_DIFF_BYTES:
            break
        try:
            with open(full_p, "rb") as fh:
                raw_chunk = fh.read(read_cap)
        except OSError:
            continue

        is_binary = b"\x00" in raw_chunk
        decoded_text = ""
        if not is_binary:
            try:
                inc_dec = codecs.getincrementaldecoder("utf-8")("strict")
                decoded_text = inc_dec.decode(raw_chunk, final=(len(raw_chunk) < read_cap))
            except UnicodeDecodeError:
                is_binary = True

        if is_binary:
            block_str = (
                f"diff --git a/{rel_p} b/{rel_p}\n"
                f"new file mode 100644\n"
                f"Binary untracked file {rel_p} ({file_size} bytes) omitted\n"
            )
        else:
            norm_text = decoded_text.replace("\r\n", "\n").replace("\r", "\n")
            if not norm_text:
                block_str = (
                    f"diff --git a/{rel_p} b/{rel_p}\n"
                    f"new file mode 100644\n"
                    f"--- /dev/null\n"
                    f"+++ b/{rel_p}\n"
                    f"@@ -0,0 +0,0 @@\n"
                )
            else:
                lines = norm_text.splitlines()
                plus_body = "".join(f"+{ln}\n" for ln in lines)
                block_str = (
                    f"diff --git a/{rel_p} b/{rel_p}\n"
                    f"new file mode 100644\n"
                    f"--- /dev/null\n"
                    f"+++ b/{rel_p}\n"
                    f"@@ -0,0 +1,{len(lines)} @@\n"
                    f"{plus_body}"
                )

        block_bytes = block_str.encode("utf-8")
        chunks.append(block_bytes)
        total_len += len(block_bytes)

    return b"".join(chunks)


def build_bounded_review_prompt(
    repo_root: Path,
    empty_hooks_dir: Path,
    *,
    uncommitted: bool = False,
    base_ref: str | None = None,
    commit_sha: str | None = None,
    title: str | None = None,
    custom_prompt: str | None = None,
    review_schema: dict[str, Any] | None = None,
) -> str:
    schema_obj = EMBEDDED_REVIEW_VERDICT_SCHEMA if review_schema is None else review_schema
    schema_json = json.dumps(schema_obj, indent=2, ensure_ascii=True)
    header = (
        "You are an adversarial code reviewer enforcing Terukirdo's 4-Element Defect Contract "
        "(No Finding Quota: return verdict='PASS' and findings=[] if no concrete defect is proven; "
        "any P1/P2 finding MUST prove violated_contract, concrete_trigger, file_path, line_number, "
        "and material_consequence).\n"
        "Respond with ONLY a single raw JSON object (no markdown prose, no tool calls) strictly "
        f"matching this JSON Schema:\n{schema_json}\n\n"
    )

    if custom_prompt is not None:
        return f"{header}Review Instructions:\n{custom_prompt.lstrip('\ufeff').strip()}\n"

    diff_bytes = b""
    target_desc = ""
    if uncommitted:
        target_desc = "uncommitted working-tree and staged changes"
        r_diff = _run_safe_git(
            repo_root,
            empty_hooks_dir,
            ["diff", "--no-ext-diff", "--no-textconv", "--ignore-cr-at-eol", "HEAD", "--"],
        )
        if r_diff.returncode == 0:
            diff_bytes = r_diff.stdout
        else:
            r_wt = _run_safe_git(
                repo_root,
                empty_hooks_dir,
                ["diff", "--no-ext-diff", "--no-textconv", "--ignore-cr-at-eol"],
            )
            r_st = _run_safe_git(
                repo_root,
                empty_hooks_dir,
                ["diff", "--cached", "--no-ext-diff", "--no-textconv", "--ignore-cr-at-eol"],
            )
            diff_bytes = r_st.stdout + b"\n" + r_wt.stdout

        untracked_bytes = _collect_untracked_review_diff_bytes(
            repo_root,
            empty_hooks_dir,
            len(diff_bytes),
        )
        if untracked_bytes:
            if diff_bytes and not diff_bytes.endswith(b"\n"):
                diff_bytes = diff_bytes + b"\n" + untracked_bytes
            else:
                diff_bytes = diff_bytes + untracked_bytes
    elif base_ref is not None:
        target_desc = f"changes relative to base '{base_ref}'"
        r_diff = _run_safe_git(
            repo_root,
            empty_hooks_dir,
            [
                "diff",
                "--no-ext-diff",
                "--no-textconv",
                "--ignore-cr-at-eol",
                f"{base_ref}...HEAD",
                "--",
            ],
        )
        if r_diff.returncode != 0:
            r_diff = _run_safe_git(
                repo_root,
                empty_hooks_dir,
                ["diff", "--no-ext-diff", "--no-textconv", "--ignore-cr-at-eol", base_ref, "--"],
            )
        if r_diff.returncode != 0:
            raise HermesWorkerError(
                problem="invalid-review-target",
                title="Failed to compute git diff for --base",
                detail=r_diff.stderr.decode("utf-8", errors="replace").strip()
                or f"git diff failed for --base '{base_ref}'.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        diff_bytes = r_diff.stdout
    elif commit_sha is not None:
        target_desc = f"commit '{commit_sha}'" + (f" ({title})" if title else "")
        r_show = _run_safe_git(
            repo_root,
            empty_hooks_dir,
            [
                "show",
                "--no-ext-diff",
                "--no-textconv",
                "--ignore-cr-at-eol",
                "--format=medium",
                commit_sha,
                "--",
            ],
        )
        if r_show.returncode != 0:
            raise HermesWorkerError(
                problem="invalid-review-target",
                title="Failed to inspect --commit SHA",
                detail=r_show.stderr.decode("utf-8", errors="replace").strip()
                or f"git show failed for --commit '{commit_sha}'.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        diff_bytes = r_show.stdout

    if len(diff_bytes) > MAX_REVIEW_DIFF_BYTES:
        diff_text = (
            diff_bytes[:MAX_REVIEW_DIFF_BYTES].decode("utf-8", errors="ignore")
            + "\n...[diff truncated at 96 KiB]..."
        )
    else:
        diff_text = diff_bytes.decode("utf-8", errors="replace")

    if not diff_text.strip():
        diff_text = "(empty diff — zero lines changed)"

    return f"{header}Target: {target_desc}\n\nGit Diff:\n```diff\n{diff_text}\n```\n"


def serialize_envelope(envelope: dict[str, Any], secret_literals: Iterable[str] = ()) -> str:
    env_copy = dict(envelope)
    lits = list(secret_literals)

    if "stderr_excerpt" in env_copy and isinstance(env_copy["stderr_excerpt"], str):
        red_err = redact_secrets(env_copy["stderr_excerpt"], lits)
        trunc_err, _ = _truncate_utf8_bytes(red_err, MAX_STDERR_EXCERPT_BYTES)
        env_copy["stderr_excerpt"] = trunc_err

    if "detail" in env_copy and isinstance(env_copy["detail"], str):
        red_det = redact_secrets(env_copy["detail"], lits)
        trunc_det, _ = _truncate_utf8_bytes(red_det, 2048)
        env_copy["detail"] = trunc_det

    if "last_message" in env_copy and isinstance(env_copy["last_message"], str):
        red_msg = redact_secrets(env_copy["last_message"], lits)
        trunc_msg, was_trunc = _truncate_utf8_bytes(red_msg, MAX_LAST_MESSAGE_BYTES)
        env_copy["last_message"] = trunc_msg
        env_copy["last_message_truncated"] = bool(
            env_copy.get("last_message_truncated", False) or was_trunc
        )

    msg_budget = MAX_LAST_MESSAGE_BYTES
    err_budget = MAX_STDERR_EXCERPT_BYTES

    while True:
        line = json.dumps(env_copy, ensure_ascii=True, allow_nan=False)
        if len(line.encode("ascii")) + 1 <= MAX_ENVELOPE_BYTES:
            return line

        if "last_message" in env_copy and isinstance(env_copy["last_message"], str) and msg_budget > 256:
            msg_budget = max(256, msg_budget // 2)
            trunc_msg, _ = _truncate_utf8_bytes(env_copy["last_message"], msg_budget)
            env_copy["last_message"] = trunc_msg
            env_copy["last_message_truncated"] = True
            continue

        if "stderr_excerpt" in env_copy and isinstance(env_copy["stderr_excerpt"], str) and err_budget > 128:
            err_budget = max(128, err_budget // 2)
            trunc_err, _ = _truncate_utf8_bytes(env_copy["stderr_excerpt"], err_budget)
            env_copy["stderr_excerpt"] = trunc_err
            continue

        if env_copy.get("structured_output") is not None:
            env_copy["structured_output"] = None
            continue

        if isinstance(env_copy.get("changed_files"), list) and len(env_copy["changed_files"]) > 1:
            env_copy["changed_files"] = env_copy["changed_files"][
                : max(1, len(env_copy["changed_files"]) // 2)
            ]
            continue

        if isinstance(env_copy.get("violations"), list) and len(env_copy["violations"]) > 1:
            env_copy["violations"] = env_copy["violations"][
                : max(1, len(env_copy["violations"]) // 2)
            ]
            continue

        if isinstance(env_copy.get("changed_files"), list) and env_copy["changed_files"]:
            env_copy["changed_files"] = []
            continue

        if isinstance(env_copy.get("violations"), list) and env_copy["violations"]:
            env_copy["violations"] = []
            continue

        if "last_message" in env_copy and env_copy["last_message"]:
            env_copy["last_message"] = ""
            env_copy["last_message_truncated"] = True
            continue
        if "stderr_excerpt" in env_copy and env_copy["stderr_excerpt"]:
            env_copy["stderr_excerpt"] = ""
            continue
        if "detail" in env_copy and isinstance(env_copy["detail"], str) and len(env_copy["detail"]) > 256:
            env_copy["detail"] = env_copy["detail"][:256]
            continue
        return json.dumps(env_copy, ensure_ascii=True, allow_nan=False)


def _add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--cwd", default=None, help="Canonical Git repository root working directory.")
    parser.add_argument("--hermes-bin", default=None, help="Explicit native hermes binary path.")
    parser.add_argument("--store-dir", default=None, help="External directory for session records and locks.")
    parser.add_argument("--timeout", type=float, default=None, help="Wall-clock timeout budget in seconds.")
    parser.add_argument("--idle-timeout", type=float, default=None, help="Idle stream watchdog budget in seconds.")
    parser.add_argument("--max-turns", type=int, default=None, help="Maximum Hermes agent turns.")
    parser.add_argument(
        "--preset",
        default=None,
        help="Target route preset (auto|coral|coralbricks|deepseek|qwen|gpt|luna|iq4|12g|8g).",
    )
    parser.add_argument("--provider", default=None, help="Explicit Hermes provider override.")
    parser.add_argument("-m", "--model", default=None, help="Explicit Hermes model slug override.")
    parser.add_argument("--base-url", default=None, help="Literal loopback base URL for custom local provider.")
    parser.add_argument("--reasoning", default=None, help="Reasoning effort level.")
    parser.add_argument("--profile", default=None, help="Optional Hermes profile name.")
    parser.add_argument("--no-telemetry", action="store_true", default=False, help="Disable NDJSON telemetry & circuit updates.")


def _build_parser() -> _HermesArgumentParser:
    root_common = _HermesArgumentParser(add_help=False)
    _add_common_options(root_common)

    parser = _HermesArgumentParser(
        prog="hermes_worker.py",
        description="Helium-Controlled Multi-Provider & Local Dual-GPU Hermes Agent Worker Bridge (100% Python stdlib).",
        parents=[root_common],
    )
    subparsers = parser.add_subparsers(dest="subcommand", parser_class=_HermesArgumentParser)

    def _sub_common() -> _HermesArgumentParser:
        sp = _HermesArgumentParser(add_help=False)
        for flag, dest in (
            (("--cwd",), "sub_cwd"),
            (("--hermes-bin",), "sub_hermes_bin"),
            (("--store-dir",), "sub_store_dir"),
            (("--preset",), "sub_preset"),
            (("--provider",), "sub_provider"),
            (("-m", "--model"), "sub_model"),
            (("--base-url",), "sub_base_url"),
            (("--reasoning",), "sub_reasoning"),
            (("--profile",), "sub_profile"),
        ):
            sp.add_argument(*flag, dest=dest, default=None)
        sp.add_argument("--timeout", dest="sub_timeout", type=float, default=None)
        sp.add_argument("--idle-timeout", dest="sub_idle_timeout", type=float, default=None)
        sp.add_argument("--max-turns", dest="sub_max_turns", type=int, default=None)
        sp.add_argument("--no-telemetry", dest="sub_no_telemetry", action="store_true", default=False)
        return sp

    p_pre = subparsers.add_parser("preflight", parents=[_sub_common()], help="Verify native Hermes binary, semver & optional local GPU server.")
    p_pre.add_argument("--check-local", action="store_true", default=False, help="Probe local loopback llama-server /health and /v1/models.")
    p_pre.add_argument("--live-probe", action="store_true", default=False, help="Run a live 1-turn zero-tool probe against resolved route.")

    p_exec = subparsers.add_parser("exec", parents=[_sub_common()], help="Run a fresh non-interactive Hermes turn.")
    p_exec.add_argument("-s", "--sandbox", default="read-only", choices=["read-only", "workspace-write"])
    p_exec.add_argument("-t", "--toolsets", default=None, dest="toolsets_opt")
    p_exec.add_argument("--allowed-file", action="append", default=[], dest="allowed_files")
    p_exec.add_argument("--session", default=None)
    p_exec.add_argument("--ephemeral", action="store_true", default=False)
    p_exec.add_argument("--output-schema", default=None)
    p_exec.add_argument("-p", "--prompt", default=None)
    p_exec.add_argument("--prompt-file", default=None)

    p_res = subparsers.add_parser("resume", parents=[_sub_common()], help="Resume a persisted Hermes rework session.")
    p_res.add_argument("--session", required=True)
    p_res.add_argument("-s", "--sandbox", default=None, choices=["read-only", "workspace-write"])
    p_res.add_argument("-t", "--toolsets", default=None, dest="toolsets_opt")
    p_res.add_argument("--allowed-file", action="append", default=[], dest="allowed_files")
    p_res.add_argument("--output-schema", default=None)
    p_res.add_argument("-p", "--prompt", default=None)
    p_res.add_argument("--prompt-file", default=None)

    p_rev = subparsers.add_parser("review", parents=[_sub_common()], help="Run a zero-tool schema-validated 4-element Hermes diff review.")
    p_rev.add_argument("--uncommitted", action="store_true", default=False)
    p_rev.add_argument("--base", default=None)
    p_rev.add_argument("--commit", default=None)
    p_rev.add_argument("--title", default=None)
    p_rev.add_argument("-t", "--toolsets", default=None, dest="toolsets_opt")
    p_rev.add_argument("--output-schema", default=None)
    p_rev.add_argument("-p", "--prompt", default=None)
    p_rev.add_argument("--prompt-file", default=None)
    p_rev.add_argument("--session", default=None, dest="rejected_session")
    p_rev.add_argument("--allowed-file", action="append", default=[], dest="rejected_allowed_files")
    p_rev.add_argument("-s", "--sandbox", default=None, dest="review_sandbox")

    return parser


def _load_prompt_text_no_bom(
    prompt_arg: str | None,
    prompt_file_arg: str | None,
    stdin_text: str | None,
    *,
    required: bool = True,
    repo_root: Path | None = None,
) -> str | None:
    if prompt_arg is not None and prompt_file_arg is not None:
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Mutually exclusive --prompt and --prompt-file",
            detail="Pass either --prompt or --prompt-file, not both.",
            status=400,
            exit_code=1,
            retryable=False,
        )

    raw_text: str | None = None
    if prompt_file_arg is not None:
        try:
            confined_path = _met.validate_confined_prompt_file(prompt_file_arg, repo_root)
        except _met.PromptFileSecurityError as exc:
            raise HermesWorkerError(
                problem="forbidden-prompt-file",
                title="Denied --prompt-file path",
                detail=str(exc),
                status=403,
                exit_code=4,
                retryable=False,
            ) from exc
        if confined_path is None:
            if stdin_text is not None:
                raw_text = stdin_text
            else:
                raw_text = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        else:
            try:
                raw_text = confined_path.read_text(encoding="utf-8")
            except OSError as exc:
                raise HermesWorkerError(
                    problem="invalid-arguments",
                    title="Cannot read --prompt-file",
                    detail=f"Failed to read prompt file '{confined_path}': {exc}",
                    status=400,
                    exit_code=1,
                    retryable=False,
                ) from exc
    elif prompt_arg is not None:
        raw_text = prompt_arg
    elif stdin_text is not None:
        raw_text = stdin_text
    elif not sys.stdin.isatty():
        data = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        if data:
            raw_text = data

    if raw_text is None:
        if required:
            raise HermesWorkerError(
                problem="invalid-arguments",
                title="Missing prompt input",
                detail="Provide prompt instructions via --prompt-file, --prompt, or piped UTF-8 stdin.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        return None

    clean_no_bom = raw_text.lstrip("\ufeff")
    if required and not clean_no_bom.strip():
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Empty prompt input",
            detail="Prompt text cannot be empty or whitespace-only (after UTF-8 BOM stripping).",
            status=400,
            exit_code=1,
            retryable=False,
        )
    return clean_no_bom


def _resolve_budgets(
    mode: str,
    raw_wall: float | None,
    raw_idle: float | None,
    *,
    reasoning: str | None = None,
    sandbox: str = "read-only",
) -> tuple[float, float]:
    norm_reas = (reasoning or "").strip().lower()
    norm_sb = (sandbox or "read-only").strip().lower()
    if norm_reas in HIGH_REASONING_EFFORTS:
        def_wall, max_wall, def_idle = HIGH_REASONING_MODE_BUDGETS.get(
            (mode, norm_sb),
            MODE_BUDGETS[mode],
        )
    else:
        def_wall, max_wall, def_idle = MODE_BUDGETS[mode]
    wall_b = def_wall if raw_wall is None else float(raw_wall)
    if wall_b <= 0 or wall_b > max_wall:
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --timeout",
            detail=f"--timeout for '{mode}' must be in (0, {max_wall}], got {wall_b}.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    idle_b = min(def_idle, wall_b) if raw_idle is None else float(raw_idle)
    if idle_b <= 0 or idle_b > max_wall:
        raise HermesWorkerError(
            problem="invalid-arguments",
            title="Invalid --idle-timeout",
            detail=f"--idle-timeout for '{mode}' must be in (0, {max_wall}], got {idle_b}.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    return wall_b, min(idle_b, wall_b)


def _load_default_review_schema() -> dict[str, Any]:
    candidate = Path(__file__).resolve().parents[2] / ".agents" / "schemas" / "hermes_review_verdict.schema.json"
    if candidate.is_file():
        return validate_output_schema(candidate)
    return dict(EMBEDDED_REVIEW_VERDICT_SCHEMA)


def _make_problem_envelope(
    *,
    run_id: str,
    mode: str,
    preset: str,
    provider: str,
    model: str,
    session: str | None,
    err: HermesWorkerError,
    duration_ms: int,
) -> dict[str, Any]:
    env_obj: dict[str, Any] = {
        "type": f"urn:terukirdo:hermes-worker:problem:{err.problem}",
        "title": err.title,
        "status": err.status,
        "detail": err.detail,
        "instance": f"urn:terukirdo:hermes-worker:run:{run_id}",
        "ok": False,
        "schema_version": SCHEMA_VERSION,
        "exit_code": err.exit_code,
        "retryable": err.retryable,
        "mode": mode,
        "preset": preset,
        "provider": provider,
        "model": model,
        "session": session,
        "hermes_session_id": err.hermes_session_id,
        "duration_ms": max(0, duration_ms),
        "changed_files": err.changed_files,
        "violations": err.violations,
        "stderr_excerpt": err.stderr_excerpt,
    }
    if err.retry_after_sec is not None:
        env_obj["retry_after_sec"] = max(1, min(3600, int(err.retry_after_sec)))
    return env_obj


def run_hermes_worker(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    stdin_text: str | None = None,
    _allow_test_script: bool = False,
) -> tuple[int, dict[str, Any], list[str], str | None]:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    run_id = str(uuid.uuid4())
    t0 = time.monotonic()
    inferred_mode = "unknown"
    for tok in raw_args:
        if tok in MODE_BUDGETS:
            inferred_mode = tok
            break

    active_preset = "auto"
    active_provider = "auto"
    active_model = ""
    session_slug: str | None = None
    secret_literals: list[str] = []
    run_temp_dir = Path(tempfile.mkdtemp(prefix="terukirdo_hermes_run_"))
    acquired_locks: list[tuple[Path, str]] = []
    acquired_klocks: list[Any] = []
    result_tuple: tuple[int, dict[str, Any], list[str], str | None] | None = None

    try:
        check_forbidden_cli_args(raw_args)

        parser = _build_parser()
        ns = parser.parse_args(raw_args)
        if not ns.subcommand:
            raise HermesWorkerError(
                problem="invalid-arguments",
                title="Missing subcommand",
                detail="Specify one of: preflight, exec, resume, review.",
                status=400,
                exit_code=1,
                retryable=False,
            )

        mode = str(ns.subcommand)
        inferred_mode = mode
        cwd_opt = ns.sub_cwd if ns.sub_cwd is not None else ns.cwd
        bin_opt = ns.sub_hermes_bin if ns.sub_hermes_bin is not None else ns.hermes_bin
        store_opt = ns.sub_store_dir if ns.sub_store_dir is not None else ns.store_dir
        preset_opt = ns.sub_preset if ns.sub_preset is not None else ns.preset
        provider_opt = ns.sub_provider if ns.sub_provider is not None else ns.provider
        model_opt = ns.sub_model if ns.sub_model is not None else ns.model
        base_url_opt = ns.sub_base_url if ns.sub_base_url is not None else ns.base_url
        reasoning_opt = ns.sub_reasoning if ns.sub_reasoning is not None else ns.reasoning
        profile_opt = ns.sub_profile if ns.sub_profile is not None else ns.profile
        timeout_opt = ns.sub_timeout if ns.sub_timeout is not None else ns.timeout
        idle_opt = ns.sub_idle_timeout if ns.sub_idle_timeout is not None else ns.idle_timeout
        max_turns_opt = ns.sub_max_turns if ns.sub_max_turns is not None else ns.max_turns

        wall_budget, idle_budget = _resolve_budgets(mode, timeout_opt, idle_opt)

        if mode == "preflight" and not getattr(ns, "live_probe", False):
            try:
                repo_root: Path | None = resolve_git_repo_root(cwd_opt)
            except HermesWorkerError:
                if cwd_opt is not None:
                    p_cwd = Path(cwd_opt).expanduser()
                    if not p_cwd.is_dir():
                        raise
                    repo_root = p_cwd.resolve(strict=False)
                else:
                    repo_root = None
        else:
            repo_root = resolve_git_repo_root(cwd_opt)

        store_dir = resolve_session_store_dir(
            store_opt,
            repo_root,
            run_temp_dir=run_temp_dir,
            env=env,
        )

        require_custom_m = not (mode == "preflight" and not getattr(ns, "live_probe", False))
        route = resolve_target_route(
            preset_opt=preset_opt,
            provider_opt=provider_opt,
            model_opt=model_opt,
            base_url_opt=base_url_opt,
            reasoning_opt=reasoning_opt,
            profile_opt=profile_opt,
            env=env,
            require_custom_model=require_custom_m,
        )
        active_preset = route.preset
        active_provider = route.provider
        active_model = route.model

        parsed_schema: dict[str, Any] | None = None
        validated_allowed: list[str] = []
        prompt_text: str | None = None
        ephemeral = True
        effective_sandbox = "read-only"
        effective_toolsets = ""
        effective_max_turns = 1
        effective_profile: str | None = route.profile

        if mode == "review":
            assert repo_root is not None
            if ns.rejected_session is not None or bool(ns.rejected_allowed_files):
                raise HermesWorkerError(
                    problem="invalid-arguments",
                    title="Unsupported flags on review subcommand",
                    detail="'review' does not accept --session or --allowed-file.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if ns.review_sandbox is not None and str(ns.review_sandbox).strip().lower() != "read-only":
                raise HermesWorkerError(
                    problem="forbidden-flag",
                    title="review subcommand is strictly read-only",
                    detail="Cannot pass '--sandbox workspace-write' to 'review'.",
                    status=403,
                    exit_code=4,
                    retryable=False,
                )
            if ns.toolsets_opt is not None:
                validate_toolsets_value(ns.toolsets_opt, allow_workspace_write=False)

            chosen_targets = int(bool(ns.uncommitted)) + int(ns.base is not None) + int(ns.commit is not None)
            if chosen_targets > 1:
                raise HermesWorkerError(
                    problem="invalid-arguments",
                    title="Mutually exclusive review target flags",
                    detail="Specify at most one of --uncommitted, --base <branch>, or --commit <sha>.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if ns.base is not None and (not str(ns.base).strip() or str(ns.base).strip().startswith("-")):
                raise HermesWorkerError(
                    problem="invalid-arguments",
                    title="Invalid --base reference",
                    detail=f"Invalid --base value '{ns.base}'.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if ns.commit is not None and (not str(ns.commit).strip() or str(ns.commit).strip().startswith("-")):
                raise HermesWorkerError(
                    problem="invalid-arguments",
                    title="Invalid --commit SHA",
                    detail=f"Invalid --commit value '{ns.commit}'.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if chosen_targets == 1 and (ns.prompt is not None or ns.prompt_file is not None):
                raise HermesWorkerError(
                    problem="invalid-arguments",
                    title="Review target flags conflict with custom prompt",
                    detail="Cannot combine --uncommitted/--base/--commit with --prompt/--prompt-file on 'review'.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )

            if ns.output_schema is not None:
                parsed_schema = validate_output_schema(Path(ns.output_schema).expanduser().resolve(strict=False))
            else:
                parsed_schema = _load_default_review_schema()

            if chosen_targets == 0:
                prompt_text = _load_prompt_text_no_bom(
                    ns.prompt, ns.prompt_file, stdin_text, required=True, repo_root=repo_root
                )
            effective_sandbox = "read-only"
            effective_toolsets = ""
            effective_max_turns = 1 if max_turns_opt is None else int(max_turns_opt)

        elif mode == "exec":
            assert repo_root is not None
            if ns.session is not None:
                session_slug = validate_session_slug(ns.session)
                if ns.ephemeral:
                    raise HermesWorkerError(
                        problem="invalid-arguments",
                        title="Conflicting --session and --ephemeral",
                        detail="Cannot combine persistent --session with --ephemeral.",
                        status=400,
                        exit_code=1,
                        retryable=False,
                    )
                ephemeral = False
            else:
                ephemeral = True

            if ns.output_schema is not None:
                parsed_schema = validate_output_schema(Path(ns.output_schema).expanduser().resolve(strict=False))

            effective_sandbox = str(ns.sandbox)
            if ns.toolsets_opt is not None:
                effective_toolsets = validate_toolsets_value(
                    ns.toolsets_opt,
                    allow_workspace_write=(effective_sandbox == "workspace-write"),
                )
            else:
                effective_toolsets = "file,terminal" if effective_sandbox == "workspace-write" else ""

            validated_allowed = [validate_allowed_file(af, repo_root) for af in ns.allowed_files]
            if effective_sandbox == "workspace-write" and not validated_allowed:
                raise HermesWorkerError(
                    problem="missing-allowed-files",
                    title="workspace-write requires --allowed-file",
                    detail="At least one repository-relative --allowed-file is mandatory when --sandbox workspace-write is active.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if effective_sandbox == "read-only" and validated_allowed:
                raise HermesWorkerError(
                    problem="invalid-arguments",
                    title="--allowed-file not permitted with --sandbox read-only",
                    detail="Omit --allowed-file or pass --sandbox workspace-write.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )

            if effective_sandbox == "workspace-write":
                default_turns = (
                    HIGH_REASONING_WORKSPACE_WRITE_DEFAULT_TURNS
                    if route.reasoning.strip().lower() in HIGH_REASONING_EFFORTS
                    else 25
                )
            else:
                default_turns = 1
            effective_max_turns = default_turns if max_turns_opt is None else int(max_turns_opt)
            prompt_text = _load_prompt_text_no_bom(
                ns.prompt, ns.prompt_file, stdin_text, required=True, repo_root=repo_root
            )

        elif mode == "resume":
            assert repo_root is not None
            session_slug = validate_session_slug(ns.session)
            ephemeral = False
            if ns.output_schema is not None:
                parsed_schema = validate_output_schema(Path(ns.output_schema).expanduser().resolve(strict=False))
            prompt_text = _load_prompt_text_no_bom(
                ns.prompt, ns.prompt_file, stdin_text, required=True, repo_root=repo_root
            )

        scope_seed = f"{_norm_cmp_path(repo_root) if repo_root else 'global'}:{session_slug or run_id}"
        scope_hash = hashlib.sha256(scope_seed.encode("utf-8")).hexdigest()[:24]
        isolated_hermes_home = store_dir.parent / "homes" / scope_hash

        # Build initial scrubbed env for binary version check
        ver_env, secret_literals = build_child_env(
            repo_root,
            run_temp_dir,
            provider="auto",
            sandbox="read-only",
            mode="preflight",
            parent_env=env,
        )

        # PREFLIGHT_PROBE Stage 1: Native binary discovery (<1ms) + fast-fail (<1.5s) local llama-server check
        exe_path = discover_hermes_binary(
            bin_opt,
            repo_root=repo_root,
            env=env,
            _allow_test_script=_allow_test_script,
        )

        should_probe_local = route.provider == "custom" or (
            mode == "preflight" and bool(getattr(ns, "check_local", False))
        )
        if should_probe_local and mode != "resume":
            probe_url = route.base_url or DEFAULT_LOCAL_BASE_URL
            probe_local_llama_server(probe_url, route.model or None)

        ver_wall = min(20.0, wall_budget) if mode == "preflight" else 20.0
        if mode == "preflight" and not getattr(ns, "live_probe", False):
            binary_version = verify_hermes_version(
                exe_path,
                child_env=ver_env,
                wall_budget=ver_wall,
                idle_budget=min(15.0, ver_wall),
                _allow_test_script=_allow_test_script,
            )
            duration_ms = max(0, int((time.monotonic() - t0) * 1000))
            cwd_display = str(repo_root) if repo_root is not None else str(Path.cwd().resolve(strict=False))
            envelope: dict[str, Any] = {
                "ok": True,
                "schema_version": SCHEMA_VERSION,
                "run_id": run_id,
                "mode": "preflight",
                "status": 200,
                "exit_code": 0,
                "preset": route.preset,
                "provider": route.provider,
                "model": route.model,
                "local_gpu": route.local_gpu,
                "session": None,
                "hermes_session_id": None,
                "ephemeral": True,
                "round": 0,
                "binary_path": str(exe_path),
                "binary_version": binary_version,
                "sandbox": "read-only",
                "toolsets": "",
                "cwd": cwd_display,
                "duration_ms": duration_ms,
                "usage": {
                    "input_tokens": 0,
                    "cached_input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                },
                "tool_calls_observed": 0,
                "changed_files": [],
                "last_message": f"hermes-agent {binary_version} preflight OK",
                "last_message_truncated": False,
                "structured_output": None,
                "stderr_excerpt": "",
            }
            return 0, envelope, secret_literals, None

        assert repo_root is not None
        norm_repo = _norm_cmp_path(repo_root)

        round_num = 1
        resume_hermes_sid: str | None = None
        session_rec_path: Path | None = None
        prior_record: dict[str, Any] | None = None

        if session_slug is not None:
            s_key = session_record_key(norm_repo, session_slug)
            s_lock_path = store_dir / f"{s_key}.lock"
            s_nonce = acquire_excl_lock(s_lock_path, problem_slug="session-locked")
            acquired_locks.append((s_lock_path, s_nonce))
            session_rec_path = store_dir / f"{s_key}.json"

        if mode == "resume":
            assert session_rec_path is not None and session_slug is not None
            prior_record = load_and_validate_resume_session(
                record_path=session_rec_path,
                session_slug=session_slug,
                norm_repo_root=norm_repo,
                requested_sandbox=ns.sandbox,
                requested_toolsets=ns.toolsets_opt,
                requested_preset=preset_opt,
                requested_provider=provider_opt,
                requested_model=model_opt,
                requested_base_url=base_url_opt,
                requested_reasoning=reasoning_opt,
                requested_max_turns=max_turns_opt,
                requested_profile=profile_opt,
            )
            effective_sandbox = str(prior_record["sandbox"])
            effective_toolsets = str(prior_record.get("toolsets", ""))
            saved_reas_low = str(prior_record.get("reasoning", "medium")).strip().lower()
            fallback_turns = (
                (
                    HIGH_REASONING_WORKSPACE_WRITE_DEFAULT_TURNS
                    if saved_reas_low in HIGH_REASONING_EFFORTS
                    else 25
                )
                if effective_sandbox == "workspace-write"
                else 1
            )
            effective_max_turns = int(prior_record.get("max_turns", fallback_turns))
            raw_prior_prof = prior_record.get("profile")
            effective_profile = (
                raw_prior_prof.strip()
                if (isinstance(raw_prior_prof, str) and raw_prior_prof.strip())
                else None
            )
            resume_hermes_sid = str(prior_record["hermes_session_id"])
            round_num = int(prior_record.get("round_count", 1)) + 1

            saved_base = prior_record.get("base_url")
            if isinstance(saved_base, str) and saved_base:
                _, saved_base = validate_loopback_base_url(saved_base)
            else:
                saved_base = None
            route = TargetRoute(
                preset=str(prior_record.get("preset", "auto")),
                provider=str(prior_record.get("provider", "auto")),
                model=str(prior_record.get("model", "")),
                local_gpu=bool(prior_record.get("local_gpu", False)),
                base_url=saved_base,
                isolation_flag=str(prior_record.get("isolation_flag", "--ignore-rules")),
                reasoning=str(prior_record.get("reasoning", "medium")),
                profile=effective_profile,
            )
            active_preset = route.preset
            active_provider = route.provider
            active_model = route.model

            if route.provider == "custom":
                probe_local_llama_server(route.base_url or DEFAULT_LOCAL_BASE_URL, route.model or None)
                saved_home_str = prior_record.get("isolated_hermes_home")
                if isinstance(saved_home_str, str) and saved_home_str.strip():
                    cand_home = Path(saved_home_str).resolve(strict=False)
                    if not _is_subpath_or_equal(cand_home, repo_root):
                        isolated_hermes_home = cand_home

            if ns.allowed_files:
                validated_allowed = [validate_allowed_file(af, repo_root) for af in ns.allowed_files]
            else:
                saved_af = prior_record.get("allowed_files", [])
                validated_allowed = (
                    [validate_allowed_file(str(af), repo_root) for af in saved_af]
                    if isinstance(saved_af, list)
                    else []
                )
            if effective_sandbox == "workspace-write" and not validated_allowed:
                raise HermesWorkerError(
                    problem="missing-allowed-files",
                    title="workspace-write resume requires --allowed-file",
                    detail="No --allowed-file scope available for workspace-write resume.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if effective_sandbox == "read-only" and ns.allowed_files:
                raise HermesWorkerError(
                    problem="invalid-arguments",
                    title="--allowed-file not permitted with read-only resume",
                    detail="Cannot pass --allowed-file when resuming in read-only mode.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
        elif mode == "preflight":
            # preflight --live-probe
            effective_sandbox = "read-only"
            effective_toolsets = ""
            effective_max_turns = 1
            round_num = 0
            prompt_text = "Reply with exactly OK"

        wall_budget, idle_budget = _resolve_budgets(
            mode,
            timeout_opt,
            idle_opt,
            reasoning=route.reasoning,
            sandbox=effective_sandbox,
        )

        binary_version = verify_hermes_version(
            exe_path,
            child_env=ver_env,
            wall_budget=ver_wall,
            idle_budget=min(15.0, ver_wall),
            _allow_test_script=_allow_test_script,
        )

        if effective_sandbox == "workspace-write":
            w_key = hashlib.sha256(f"repo-writer:{norm_repo}".encode("utf-8")).hexdigest()
            w_lock_path = store_dir / f"writer_{w_key}.lock"
            w_nonce = acquire_excl_lock(w_lock_path, problem_slug="session-locked")
            acquired_locks.append((w_lock_path, w_nonce))

        exec_wall_budget = wall_budget
        exec_idle_budget = idle_budget
        if _is_coralbricks_route(route, effective_profile):
            cb_lock_path = store_dir / CORALBRICKS_CONCURRENCY_LOCK_NAME
            cb_wait_budget = max(0.05, wall_budget - (time.monotonic() - t0) - 0.5)
            if wall_budget - (time.monotonic() - t0) <= 0.1:
                raise HermesWorkerError(
                    problem="provider-concurrency-locked",
                    title="CoralBricks single-concurrency lock timeout",
                    detail=(
                        "CoralBricks enforces strict concurrency=1; another active CoralBricks request "
                        "did not finish within the wait budget."
                    ),
                    status=409,
                    exit_code=4,
                    retryable=True,
                )
            try:
                _met.assert_non_reparse_chain(cb_lock_path)
                cb_klock = _met.acquire_kernel_lock(
                    cb_lock_path,
                    wait_budget_s=cb_wait_budget,
                    poll_s=CORALBRICKS_LOCK_POLL_SECONDS,
                    run_id=run_id,
                )
            except _met.KernelLockTimeoutError as exc:
                raise HermesWorkerError(
                    problem="provider-concurrency-locked",
                    title="CoralBricks single-concurrency lock timeout",
                    detail=(
                        "CoralBricks enforces strict concurrency=1; another active CoralBricks request "
                        "did not finish within the wait budget."
                    ),
                    status=409,
                    exit_code=4,
                    retryable=True,
                ) from exc
            except OSError as exc:
                raise HermesWorkerError(
                    problem="provider-concurrency-locked",
                    title="CoralBricks kernel lock integrity error",
                    detail=f"Failed to acquire CoralBricks kernel lock safely: {exc}",
                    status=409,
                    exit_code=4,
                    retryable=True,
                ) from exc
            acquired_klocks.append(cb_klock)
            remaining_wall = wall_budget - (time.monotonic() - t0)
            if remaining_wall <= 0.1:
                raise HermesWorkerError(
                    problem="provider-concurrency-locked",
                    title="CoralBricks single-concurrency lock timeout",
                    detail=(
                        "CoralBricks enforces strict concurrency=1; another active CoralBricks request "
                        "did not finish within the wait budget."
                    ),
                    status=409,
                    exit_code=4,
                    retryable=True,
                )
            exec_wall_budget = remaining_wall
            exec_idle_budget = min(idle_budget, remaining_wall)

        # SNAPSHOT_PRE
        empty_hooks_dir = run_temp_dir / "empty_git_hooks"
        empty_hooks_dir.mkdir(parents=True, exist_ok=True)

        if mode == "review":
            prompt_text = build_bounded_review_prompt(
                repo_root,
                empty_hooks_dir,
                uncommitted=bool(ns.uncommitted),
                base_ref=str(ns.base).strip() if ns.base is not None else None,
                commit_sha=str(ns.commit).strip() if ns.commit is not None else None,
                title=str(ns.title).strip() if ns.title is not None else None,
                custom_prompt=prompt_text,
                review_schema=parsed_schema,
            )

        pre_snapshot = capture_integrity_snapshot(
            repo_root,
            validated_allowed if effective_sandbox == "workspace-write" else (),
            empty_hooks_dir=empty_hooks_dir,
        )

        child_env, secret_literals = build_child_env(
            repo_root,
            run_temp_dir,
            provider=route.provider,
            sandbox=effective_sandbox,
            mode=mode,
            isolated_hermes_home=isolated_hermes_home if route.provider == "custom" else None,
            parent_env=env,
        )

        cmd = build_hermes_cmd(
            exe_path=exe_path,
            cwd=repo_root,
            route=route,
            sandbox=effective_sandbox,
            toolsets=effective_toolsets,
            max_turns=effective_max_turns,
            resume_session_id=resume_hermes_sid,
            profile=effective_profile,
            _allow_test_script=_allow_test_script,
        )
        prompt_bytes = (prompt_text or "").lstrip("\ufeff").encode("utf-8")

        run_res: ProcessRunResult | None = None
        exec_err: HermesWorkerError | None = None
        try:
            run_res = execute_hermes_process(
                cmd,
                cwd=repo_root,
                child_env=child_env,
                stdin_mode="pipe",
                sandbox=effective_sandbox,
                prompt_bytes=prompt_bytes,
                wall_budget=exec_wall_budget,
                idle_budget=exec_idle_budget,
                parse_jsonl=True,
            )
        except HermesWorkerError as exc:
            exec_err = exc

        # Unconditional Post-Run Integrity Audit (+ 0.5s post-kill quiescence double-audit)
        changed_files, violations = diff_integrity_snapshot(
            repo_root,
            pre_snapshot,
            sandbox=effective_sandbox,
            allowed_files=validated_allowed,
            empty_hooks_dir=empty_hooks_dir,
        )
        if run_res is not None and (
            run_res.timed_out_kind is not None
            or run_res.kill_switch_reason is not None
            or run_res.invalid_session_id_error is not None
        ):
            time.sleep(POST_KILL_QUIESCENCE_SECONDS)
            changed_2, violations_2 = diff_integrity_snapshot(
                repo_root,
                pre_snapshot,
                sandbox=effective_sandbox,
                allowed_files=validated_allowed,
                empty_hooks_dir=empty_hooks_dir,
            )
            changed_files = sorted(set(changed_files) | set(changed_2))
            for v2 in violations_2:
                if v2 not in violations:
                    violations.append(v2)

        stderr_raw = run_res.stderr_tail.decode("utf-8", errors="replace") if run_res else ""
        fallback_stderr_sid = (
            _extract_stderr_session_id(stderr_raw)
            if (run_res is not None and run_res.invalid_session_id_error is None)
            else None
        )
        active_hsid = (
            (run_res.hermes_session_id if run_res and run_res.hermes_session_id else None)
            or resume_hermes_sid
            or fallback_stderr_sid
        )

        # Integrity violations ALWAYS override timeouts, kill-switch, and upstream errors (Exit Code 4)
        if violations:
            kinds = {v["kind"] for v in violations}
            if "protected_tamper" in kinds:
                prob = "protected-path-violation"
                title = "Protected harness/Git/Hermes surface tampered"
                status_code = 403
            elif "vcs_state" in kinds:
                prob = "vcs-state-tampered"
                title = "Unauthorized Git commit, ref, stash, or index mutation"
                status_code = 403
            elif "reparse_escape" in kinds or "hardlink_escape" in kinds:
                prob = "filesystem-escape-violation"
                title = "Symlink, NTFS reparse point, or hardlink escape detected"
                status_code = 403
            else:
                prob = "out-of-scope-write"
                title = "Modified file(s) outside authorized --allowed-file scope"
                status_code = 403 if effective_sandbox == "read-only" else 422
            raise HermesWorkerError(
                problem=prob,
                title=title,
                detail=f"Post-run integrity audit detected {len(violations)} violation(s); working tree left untouched for inspection.",
                status=status_code,
                exit_code=4,
                retryable=False,
                violations=violations,
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
                hermes_session_id=active_hsid,
            )

        if exec_err is not None:
            exec_err.changed_files = changed_files
            raise exec_err

        assert run_res is not None

        if run_res.invalid_session_id_error is not None:
            raise HermesWorkerError(
                problem="invalid-hermes-session-id",
                title="Invalid Hermes session_id rejected",
                detail=run_res.invalid_session_id_error,
                status=403,
                exit_code=4,
                retryable=False,
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
            )

        if run_res.kill_switch_reason is not None:
            tool_label = run_res.kill_switch_tool or "unknown"
            raise HermesWorkerError(
                problem="forbidden-tool-invocation",
                title="Forbidden Hermes tool invocation terminated",
                detail=run_res.kill_switch_reason,
                status=403,
                exit_code=4,
                retryable=False,
                violations=[{"path": f"<tool:{tool_label}>", "kind": "forbidden_tool"}],
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
                hermes_session_id=active_hsid,
            )

        def _persist_session_if_valid() -> None:
            if session_slug is None or session_rec_path is None or not active_hsid:
                return
            try:
                valid_sid = validate_hermes_session_id(active_hsid)
            except HermesWorkerError:
                return
            now_epoch = time.time()
            created_epoch = (
                float(prior_record.get("created_epoch", now_epoch))
                if prior_record is not None
                else now_epoch
            )
            atomic_write_json(
                session_rec_path,
                {
                    "schema_version": SCHEMA_VERSION,
                    "session": session_slug,
                    "hermes_session_id": valid_sid,
                    "cwd": norm_repo,
                    "preset": route.preset,
                    "provider": route.provider,
                    "model": route.model,
                    "base_url": route.base_url,
                    "local_gpu": route.local_gpu,
                    "isolation_flag": route.isolation_flag,
                    "sandbox": effective_sandbox,
                    "toolsets": effective_toolsets,
                    "reasoning": route.reasoning,
                    "max_turns": effective_max_turns,
                    "profile": effective_profile,
                    "allowed_files": validated_allowed,
                    "isolated_hermes_home": (
                        str(isolated_hermes_home) if route.provider == "custom" else None
                    ),
                    "binary_version": binary_version,
                    "round_count": round_num,
                    "created_epoch": created_epoch,
                    "updated_epoch": now_epoch,
                },
            )

        if run_res.timed_out_kind is not None:
            _persist_session_if_valid()
            is_idle = run_res.timed_out_kind == "idle"
            raise HermesWorkerError(
                problem="idle-timeout" if is_idle else "wall-timeout",
                title="Hermes execution timed out",
                detail=(
                    f"Hermes worker exceeded {'idle' if is_idle else 'wall-clock'} budget "
                    f"({idle_budget if is_idle else wall_budget}s); process tree terminated."
                ),
                status=408 if is_idle else 504,
                exit_code=3,
                retryable=True,
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
                hermes_session_id=active_hsid,
            )

        turn_failed = (
            run_res.returncode != 0
            or (run_res.result_exit_code is not None and run_res.result_exit_code != 0)
            or (run_res.result_error_message is not None)
        )
        if turn_failed:
            diag_blob = "\n".join(
                filter(
                    None,
                    [
                        run_res.result_error_message or "",
                        stderr_raw,
                        run_res.stream_last_message[:512] if len(run_res.stream_last_message) <= 512 else "",
                    ],
                )
            )
            if QUOTA_ERROR_RE.search(diag_blob):
                raise HermesWorkerError(
                    problem="quota-exhausted",
                    title="Hermes provider quota or rate limit exhausted",
                    detail=diag_blob.strip()[:512] or "Upstream 429 / quota exhausted.",
                    status=429,
                    exit_code=2,
                    retryable=True,
                    unavailable_tag="quota_exceeded",
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                    hermes_session_id=active_hsid,
                    retry_after_sec=_met.parse_retry_after_seconds(diag_blob),
                )
            if AUTH_ERROR_RE.search(diag_blob):
                raise HermesWorkerError(
                    problem="authentication-unavailable",
                    title="Hermes provider authentication missing or invalid",
                    detail=diag_blob.strip()[:512] or "Hermes provider credentials missing or unauthorized.",
                    status=401,
                    exit_code=2,
                    retryable=False,
                    unavailable_tag="authentication_failed",
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                    hermes_session_id=active_hsid,
                )
            if CONNECTION_OR_MODEL_UNAVAILABLE_RE.search(diag_blob):
                raise HermesWorkerError(
                    problem="provider-unavailable",
                    title="Hermes upstream endpoint or model unavailable",
                    detail=diag_blob.strip()[:512] or "Hermes provider connection or model unavailable.",
                    status=503,
                    exit_code=2,
                    retryable=True,
                    unavailable_tag="provider_unavailable",
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                    hermes_session_id=active_hsid,
                )
            _persist_session_if_valid()
            raise HermesWorkerError(
                problem="upstream-turn-failed",
                title="Hermes execution turn failed",
                detail=(
                    run_res.result_error_message
                    or f"Hermes process exited with code {run_res.returncode}."
                ),
                status=502,
                exit_code=4,
                retryable=True,
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
                hermes_session_id=active_hsid,
            )

        final_msg = strip_ansi(run_res.stream_last_message)
        structured_output: object = None
        if parsed_schema is not None:
            redacted_for_json = redact_secrets(final_msg, secret_literals)
            try:
                structured_output = parse_structured_json_output(redacted_for_json)
            except json.JSONDecodeError as exc:
                _persist_session_if_valid()
                raise HermesWorkerError(
                    problem="output-schema-validation-failed",
                    title="Final message is not valid JSON for structured schema",
                    detail=f"Failed to parse Hermes final message as JSON: {exc}",
                    status=422,
                    exit_code=4,
                    retryable=True,
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                    hermes_session_id=active_hsid,
                ) from exc
            try:
                validate_instance_against_schema(structured_output, parsed_schema)
            except HermesWorkerError as exc:
                if exc.problem == "output-schema-validation-failed":
                    _persist_session_if_valid()
                exc.changed_files = changed_files
                exc.stderr_excerpt = stderr_raw
                exc.hermes_session_id = active_hsid
                raise

        if session_slug is not None and session_rec_path is not None:
            if not active_hsid:
                raise HermesWorkerError(
                    problem="invalid-hermes-session-id",
                    title="Hermes did not emit a valid session_id for persistence",
                    detail=f"Cannot persist session '{session_slug}' without a valid Hermes session_id.",
                    status=502,
                    exit_code=4,
                    retryable=True,
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                )
            validate_hermes_session_id(active_hsid)
            _persist_session_if_valid()

        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        envelope = {
            "ok": True,
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "mode": mode,
            "status": 200,
            "exit_code": 0,
            "preset": route.preset,
            "provider": route.provider,
            "model": route.model,
            "local_gpu": route.local_gpu,
            "session": session_slug,
            "hermes_session_id": active_hsid,
            "ephemeral": ephemeral,
            "round": round_num,
            "binary_path": str(exe_path),
            "binary_version": binary_version,
            "sandbox": effective_sandbox,
            "toolsets": effective_toolsets,
            "cwd": str(repo_root),
            "duration_ms": duration_ms,
            "usage": run_res.usage,
            "tool_calls_observed": run_res.tool_calls_observed,
            "changed_files": changed_files,
            "last_message": final_msg,
            "last_message_truncated": False,
            "structured_output": structured_output,
            "stderr_excerpt": stderr_raw,
        }
        return 0, envelope, secret_literals, None

    except HermesWorkerError as err:
        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        problem_env = _make_problem_envelope(
            run_id=run_id,
            mode=inferred_mode,
            preset=active_preset,
            provider=active_provider,
            model=active_model,
            session=session_slug,
            err=err,
            duration_ms=duration_ms,
        )
        result_tuple = (err.exit_code, problem_env, secret_literals, err.unavailable_tag)
        return result_tuple
    finally:
        for kl in reversed(acquired_klocks):
            try:
                kl.release()
            except Exception:
                pass
        for lock_p, lock_nonce in reversed(acquired_locks):
            release_excl_lock(lock_p, lock_nonce)
        shutil.rmtree(run_temp_dir, ignore_errors=True)
        try:
            _ns_obj = locals().get("ns")
            _no_tel = bool(
                _ns_obj is not None
                and (getattr(_ns_obj, "no_telemetry", False) or getattr(_ns_obj, "sub_no_telemetry", False))
            )
            _rr = locals().get("repo_root")
            _mode_str = str(locals().get("mode", inferred_mode))
            _is_live = _mode_str in {"exec", "resume", "review"} or (
                _mode_str == "preflight" and _ns_obj is not None and bool(getattr(_ns_obj, "live_probe", False))
            )
            if (
                not _no_tel
                and _is_live
                and isinstance(_rr, Path)
                and (_rr / ".agents").is_dir()
            ):
                _env_out = locals().get("envelope") if result_tuple is None else result_tuple[1]
                if isinstance(_env_out, dict):
                    _st = int(_env_out.get("status", 500))
                    _ec = int(_env_out.get("exit_code", 1))
                    _prob = None
                    if not _env_out.get("ok"):
                        _t_urn = str(_env_out.get("type", ""))
                        _prob = _t_urn.rsplit(":", 1)[-1] if ":" in _t_urn else None
                    _rt = locals().get("route")
                    _prov = str(getattr(_rt, "provider", active_provider) or active_provider)
                    _mod = str(getattr(_rt, "model", active_model) or active_model or active_preset)
                    _is_loc = bool(getattr(_rt, "local_gpu", False))
                    _rk = f"hermes:{_prov}:{_mod}"
                    cb_res = _met.cb_record_outcome(
                        _rr,
                        _rk,
                        status=_st,
                        exit_code=_ec,
                        problem=_prob,
                        retry_after_sec=_env_out.get("retry_after_sec"),
                        is_local_or_binary=(_is_loc or _prob in {"binary-unavailable", "local-server-offline"}),
                    )
                    _met.append_telemetry_event(
                        _rr,
                        {
                            "schema_version": 1,
                            "run_id": run_id,
                            "engine": "hermes",
                            "provider": _prov,
                            "model": _mod,
                            "route_key": _rk,
                            "mode": _mode_str,
                            "status": _st,
                            "exit_code": _ec,
                            "problem": _prob,
                            "duration_ms": int(_env_out.get("duration_ms", 0)),
                            "usage": _env_out.get("usage"),
                            "cb_state_before": cb_res.get("state_before"),
                            "cb_state_after": cb_res.get("state_after"),
                            "error_summary_redacted": "" if _env_out.get("ok") else str(_env_out.get("detail", "")),
                        },
                        secret_literals=secret_literals,
                    )
        except Exception:
            pass


def main(
    argv: Sequence[str] | None = None,
    *,
    _allow_test_script: bool = False,
) -> int:
    exit_code, envelope, secret_literals, unavailable_tag = run_hermes_worker(
        argv,
        _allow_test_script=_allow_test_script,
    )
    if unavailable_tag is not None:
        safe_tag = redact_secrets(unavailable_tag, secret_literals)
        sys.stderr.write(f"[HERMES_WORKER_UNAVAILABLE: {safe_tag}]\n")
        sys.stderr.flush()
    out_line = serialize_envelope(envelope, secret_literals)
    sys.stdout.write(out_line + "\n")
    sys.stdout.flush()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
