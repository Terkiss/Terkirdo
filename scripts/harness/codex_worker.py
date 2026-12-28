#!/usr/bin/env python3
"""
Helium-Controlled Heterologous OpenAI Codex GPT Worker Bridge.

100% Python standard-library CLI bridge driving `codex exec`, `codex exec resume`,
and `codex exec review` non-interactively with:
- 5-step Windows Appx (`winreg`) / npm vendor native `.exe` resolution (CVE-2024-24576 defense)
- Minimum Codex CLI semver floor `>= 0.39.0` (CVE-2025-59532 / CVE-2025-61260 defense)
- Hard-denied dangerous bypass flags (`--yolo`, `--dangerously-bypass-*`, `--approve-for-me`, `danger-full-access`)
- Child environment sanitization, external `CODEX_HOME` pinning, and secret redaction
- Out-of-repo atomic session persistence (`O_CREAT | O_EXCL` lockfile + `resume` guards)
- Win32 Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) / POSIX `killpg` process-tree containment
- Layer-3 real-time JSONL recursive subagent kill-switch (`collab_tool_call` / `sub_agent_activity`)
- Mandatory pre/post SHA-256 protected-surface, VCS ref/HEAD, symlink/reparse/hardlink, and `--allowed-file` audits
- Single-line 7-bit ASCII-safe JSON / IETF RFC 9457 Problem Details stdout envelope (`<= 16,384` UTF-8 bytes)
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import collections
import ctypes
import glob
import hashlib
import importlib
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
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

_HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if _HARNESS_DIR not in sys.path:
    sys.path.append(_HARNESS_DIR)
_met = importlib.import_module("multi_engine_telemetry")

try:
    import winreg
except ImportError:  # pragma: no cover - POSIX platforms
    winreg = None  # type: ignore[assignment]

SCHEMA_VERSION = 1
MIN_CODEX_VERSION = (0, 39, 0)

MAX_ENVELOPE_BYTES = 16384
MAX_LAST_MESSAGE_BYTES = 8192
MAX_STDERR_EXCERPT_BYTES = 1024

STDOUT_RING_MAX_BYTES = 512 * 1024
STDERR_RING_MAX_BYTES = 256 * 1024
MAX_LINE_BYTES = 256 * 1024

MAX_RESUME_ROUNDS = 3
SESSION_IDLE_TTL_SECONDS = 1500.0
SESSION_LOCK_STALE_SECONDS = 720.0
MAX_ROLLOUT_BYTES = 32 * 1024 * 1024

MODE_BUDGETS: dict[str, tuple[float, float, float]] = {
    # mode -> (default_run_s, max_run_s, default_idle_s)
    "preflight": (25.0, 30.0, 20.0),
    "review": (180.0, 300.0, 90.0),
    "exec": (300.0, 600.0, 150.0),
    "resume": (240.0, 600.0, 150.0),
}

VALID_REASONING_LEVELS = frozenset({"none", "minimal", "low", "medium", "high", "xhigh"})
VALID_SANDBOX_MODES = frozenset({"read-only", "workspace-write"})
FORBIDDEN_SHIM_EXTENSIONS = frozenset({".cmd", ".bat", ".ps1", ".com"})

SESSION_SLUG_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
UUID_RE = re.compile(
    r"\A[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z"
)
SEMVER_RE = re.compile(r"\b(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.-]+)?\b")
NT_DEVICE_PREFIX_RE = re.compile(r"^(?:\\\\[?.]\\|//[?.]/|\\\?\?\\|/\?\?/)")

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
)
PERMANENT_PROTECTED_DIRS = (
    ".agents",
    "scripts/harness",
)

FORBIDDEN_CLI_FLAGS = frozenset(
    {
        "--yolo",
        "--dangerously-bypass-approvals-and-sandbox",
        "--dangerously-bypass-hook-trust",
        "--approve-for-me",
        "--full-auto",
        "--subagents",
        "--cloud",
        "--remote",
    }
)
FORBIDDEN_CONFIG_KEYS = frozenset(
    {
        "sandbox_mode",
        "approval_policy",
        "approvals_reviewer",
        "features.multi_agent",
        "features.multi_agent_v2",
        "multi_agent",
        "multi_agent_v2",
    }
)

STRIPPED_ENV_EXACT = frozenset(
    {
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GITLAB_TOKEN",
        "NPM_TOKEN",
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
    "ANTIGRAVITY_",
    "AWS_",
    "AZURE_",
    "GOOGLE_",
    "GEMINI_",
    "ANTHROPIC_",
    "GIT_",
    "PYTHON",
    "LD_",
    "DYLD_",
    "BASH_FUNC_",
    "COR_PROFILER",
    "CORECLR_PROFILER",
)
SECRET_ENV_HINT_TOKENS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL", "CSRF", "AUTH")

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

SECRET_REDACTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"-----BEGIN [A-Z0-9 _-]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 _-]*PRIVATE KEY-----"
    ),
    re.compile(r"-----BEGIN [A-Z0-9 _-]*PRIVATE KEY-----[^\r\n]*"),
    re.compile(r"(?i)\bBearer\s+[^\s\"',;)}\]]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
)

AUTH_ERROR_RE = re.compile(
    r"(?i)(?:\b401\b|unauthorized|invalid[ _-]?api[ _-]?key|not logged in|"
    r"run `codex login`|authentication failed|missing api key|login required|token expired)"
)
QUOTA_ERROR_RE = re.compile(
    r"(?i)(?:\b429\b|rate[ _-]?limit(?:ed)?|too many requests|insufficient_quota|"
    r"quota[ _-]?exceeded|exceeded your current quota|usage limit|billing hard limit|out of quota)"
)

FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 0x00000400
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
JOB_OBJECT_EXTENDED_LIMIT_INFO_CLASS = 9
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
ERROR_ACCESS_DENIED = 5


class CodexWorkerError(Exception):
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
        thread_id: str | None = None,
    ) -> None:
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
        self.thread_id = thread_id


class _CodexArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> None:  # type: ignore[override]
        raise CodexWorkerError(
            problem="invalid-arguments",
            title="Invalid CLI arguments",
            detail=message,
            status=400,
            exit_code=1,
            retryable=False,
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
class ProcessRunResult:
    returncode: int | None
    stdout_tail: bytes
    stderr_tail: bytes
    thread_id: str | None = None
    stream_last_message: str = ""
    usage: dict[str, int] = field(
        default_factory=lambda: {
            "input_tokens": 0,
            "cached_input_tokens": 0,
            "output_tokens": 0,
            "reasoning_output_tokens": 0,
        }
    )
    turn_failed_message: str | None = None
    stream_error_message: str | None = None
    timed_out_kind: str | None = None  # "wall" | "idle" | None
    kill_switch_reason: str | None = None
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
    return ver_tuple, m.group(0)


def redact_secrets(text: str, extra_literals: Iterable[str] = ()) -> str:
    if not text:
        return ""
    redacted = text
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


def check_forbidden_cli_args(raw_argv: Sequence[str]) -> None:
    idx = 0
    n = len(raw_argv)
    while idx < n:
        tok = raw_argv[idx]
        low = tok.lower()
        flag_name = low.split("=", 1)[0]
        if flag_name in FORBIDDEN_CLI_FLAGS:
            raise CodexWorkerError(
                problem="forbidden-flag",
                title="Forbidden Codex CLI flag",
                detail=f"Security policy forbids dangerous bypass/escalation flag '{tok}'.",
                status=403,
                exit_code=4,
                retryable=False,
            )
        if (
            low == "danger-full-access"
            or low.endswith("=danger-full-access")
            or low == "-sdanger-full-access"
        ):
            raise CodexWorkerError(
                problem="forbidden-flag",
                title="Forbidden sandbox mode",
                detail="Sandbox mode 'danger-full-access' is strictly prohibited.",
                status=403,
                exit_code=4,
                retryable=False,
            )
        if flag_name in {"-c", "--config"} or (
            tok.startswith("-c") and not tok.startswith("--") and len(tok) > 2
        ):
            if "=" in tok and flag_name in {"-c", "--config"}:
                kv = tok.split("=", 1)[1]
            elif tok.startswith("-c") and not tok.startswith("--") and len(tok) > 2:
                kv = tok[2:]
            else:
                kv = raw_argv[idx + 1] if idx + 1 < n else ""
            cfg_key = kv.split("=", 1)[0].strip().lower()
            if cfg_key in FORBIDDEN_CONFIG_KEYS or cfg_key.startswith(
                ("sandbox_mode.", "approval_policy.")
            ):
                raise CodexWorkerError(
                    problem="forbidden-flag",
                    title="Forbidden Codex config override",
                    detail=f"Config override '{cfg_key}' is strictly prohibited.",
                    status=403,
                    exit_code=4,
                    retryable=False,
                )
        idx += 1


def validate_codex_binary_path(
    candidate: Path,
    repo_root: Path | None = None,
    *,
    _allow_test_script: bool = False,
) -> Path:
    try:
        st = os.stat(candidate)
    except OSError as exc:
        raise CodexWorkerError(
            problem="binary-unavailable",
            title="Codex binary not found",
            detail=f"Codex binary does not exist or is inaccessible: {candidate} ({exc})",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="binary_not_found",
        ) from exc

    if not stat.S_ISREG(st.st_mode) or st.st_size <= 0:
        raise CodexWorkerError(
            problem="binary-unavailable",
            title="Invalid Codex binary",
            detail=f"Codex binary is not a non-empty regular file: {candidate}",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="invalid_binary_file",
        )

    resolved = candidate.resolve(strict=False)
    if repo_root is not None and (
        _is_subpath_or_equal(candidate, repo_root) or _is_subpath_or_equal(resolved, repo_root)
    ):
        raise CodexWorkerError(
            problem="binary-unavailable",
            title="Untrusted repo-local Codex binary",
            detail=f"Refusing to execute Codex binary located inside repository root: {candidate}",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="repo_local_binary_rejected",
        )

    ext = candidate.suffix.lower()
    res_ext = resolved.suffix.lower()
    if ext in FORBIDDEN_SHIM_EXTENSIONS or res_ext in FORBIDDEN_SHIM_EXTENSIONS:
        raise CodexWorkerError(
            problem="binary-unavailable",
            title="Batch/script shim rejected (CVE-2024-24576)",
            detail=f"Refusing to execute non-native batch/script shim '{candidate.name}'. Resolve native codex.exe instead.",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="batch_shim_rejected",
        )

    is_allowed_py = _allow_test_script and ext == ".py"
    if os.name == "nt" and not is_allowed_py:
        if ext != ".exe":
            raise CodexWorkerError(
                problem="binary-unavailable",
                title="Non-PE executable rejected on Windows",
                detail=f"Windows requires native '.exe' binary for Codex, got '{candidate.name}'.",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="non_exe_rejected",
            )
        try:
            with open(resolved, "rb") as f:
                magic = f.read(2)
        except OSError as exc:
            raise CodexWorkerError(
                problem="binary-unavailable",
                title="Unreadable Codex binary",
                detail=f"Cannot read PE header of Codex binary: {candidate} ({exc})",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="unreadable_binary",
            ) from exc
        if magic != b"MZ":
            raise CodexWorkerError(
                problem="binary-unavailable",
                title="Invalid Windows PE header",
                detail=f"Codex binary '{candidate.name}' lacks valid 'MZ' PE header.",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="invalid_pe_magic",
            )
    elif os.name != "nt" and not is_allowed_py:
        if not os.access(resolved, os.X_OK):
            raise CodexWorkerError(
                problem="binary-unavailable",
                title="Non-executable Codex binary",
                detail=f"Codex binary lacks execute permission: {candidate}",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="not_executable",
            )

    return resolved


def _unwrap_npm_vendor_exe(base_dir: Path) -> list[Path]:
    patterns = [
        str(
            base_dir
            / "node_modules"
            / "@openai"
            / "codex"
            / "node_modules"
            / "@openai"
            / "codex-win32-*"
            / "vendor"
            / "*"
            / "codex"
            / "codex.exe"
        ),
        str(
            base_dir
            / "node_modules"
            / "@openai"
            / "codex"
            / "vendor"
            / "*"
            / "codex"
            / "codex.exe"
        ),
        str(
            base_dir
            / "node_modules"
            / "@openai"
            / "codex-win32-*"
            / "vendor"
            / "*"
            / "codex"
            / "codex.exe"
        ),
    ]
    found: list[Path] = []
    for pat in patterns:
        for match in sorted(glob.glob(pat), reverse=True):
            found.append(Path(match))
    return found


def _parse_appx_version_tuple(pkg_full_name: str) -> tuple[int, ...]:
    parts = pkg_full_name.split("_")
    if len(parts) < 2:
        return (0,)
    nums: list[int] = []
    for piece in parts[1].split("."):
        if piece.isdigit():
            nums.append(int(piece))
        else:
            m = re.match(r"^(\d+)", piece)
            nums.append(int(m.group(1)) if m else 0)
    return tuple(nums)


def _discover_winreg_appx_codex() -> list[Path]:
    if os.name != "nt" or winreg is None:
        return []
    reg_path = (
        r"Software\Classes\Local Settings\Software\Microsoft\Windows"
        r"\CurrentVersion\AppModel\Repository\Packages"
    )
    candidates: list[tuple[tuple[int, ...], str, Path]] = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path) as repo_key:
            subkey_count = winreg.QueryInfoKey(repo_key)[0]
            for idx in range(subkey_count):
                try:
                    sub_name = winreg.EnumKey(repo_key, idx)
                except OSError:
                    continue
                if not sub_name.startswith("OpenAI.Codex_"):
                    continue
                ver_tuple = _parse_appx_version_tuple(sub_name)
                try:
                    with winreg.OpenKey(repo_key, sub_name) as pkg_key:
                        root_folder, _ = winreg.QueryValueEx(pkg_key, "PackageRootFolder")
                except OSError:
                    continue
                if isinstance(root_folder, str) and root_folder.strip():
                    exe_candidate = Path(root_folder.strip()) / "app" / "resources" / "codex.exe"
                    candidates.append((ver_tuple, sub_name, exe_candidate))
    except OSError:
        return []

    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in candidates]


def _discover_powershell_appx_codex() -> list[Path]:
    if os.name != "nt":
        return []
    pwsh = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
    if not pwsh:
        return []
    ps_cmd = (
        "(Get-AppxPackage -Name 'OpenAI.Codex' | "
        "Sort-Object { [version]$_.Version } -Descending | "
        "Select-Object -First 1).InstallLocation"
    )
    try:
        res = subprocess.run(
            [pwsh, "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if res.returncode != 0:
        return []
    loc = res.stdout.strip()
    if not loc:
        return []
    return [Path(loc) / "app" / "resources" / "codex.exe"]


def resolve_codex_binary(
    explicit_bin: str | None = None,
    *,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
    _allow_test_script: bool = False,
) -> Path:
    src_env = os.environ if env is None else env
    raw_override = explicit_bin if (explicit_bin and explicit_bin.strip()) else src_env.get("CODEX_BIN", "")
    if isinstance(raw_override, str) and raw_override.strip():
        return validate_codex_binary_path(
            Path(raw_override.strip()),
            repo_root=repo_root,
            _allow_test_script=_allow_test_script,
        )

    search_path = src_env.get("PATH")
    probe_candidates: list[Path] = []

    if os.name == "nt":
        which_exe = shutil.which("codex.exe", path=search_path)
        if which_exe:
            probe_candidates.append(Path(which_exe))
        which_any = shutil.which("codex", path=search_path)
        if which_any:
            p_any = Path(which_any)
            if p_any.suffix.lower() in {".cmd", ".bat", ".ps1"}:
                probe_candidates.extend(_unwrap_npm_vendor_exe(p_any.parent))
            else:
                probe_candidates.append(p_any)

        appdata = src_env.get("APPDATA", "")
        if appdata:
            probe_candidates.extend(_unwrap_npm_vendor_exe(Path(appdata) / "npm"))

        probe_candidates.extend(_discover_winreg_appx_codex())
    else:
        which_posix = shutil.which("codex", path=search_path)
        if which_posix:
            probe_candidates.append(Path(which_posix))

    for cand in probe_candidates:
        try:
            return validate_codex_binary_path(
                cand,
                repo_root=repo_root,
                _allow_test_script=_allow_test_script,
            )
        except CodexWorkerError:
            continue

    if os.name == "nt":
        for cand in _discover_powershell_appx_codex():
            try:
                return validate_codex_binary_path(
                    cand,
                    repo_root=repo_root,
                    _allow_test_script=_allow_test_script,
                )
            except CodexWorkerError:
                continue

    raise CodexWorkerError(
        problem="binary-unavailable",
        title="Codex binary not found",
        detail=(
            "Unable to locate a valid native OpenAI Codex CLI binary via CODEX_BIN, PATH, "
            "npm vendor packages, winreg OpenAI.Codex_* Appx repository, or Get-AppxPackage."
        ),
        status=503,
        exit_code=2,
        retryable=False,
        unavailable_tag="codex_binary_not_found",
    )


def _exe_invocation_prefix(exe_path: Path, *, _allow_test_script: bool = False) -> list[str]:
    if _allow_test_script and exe_path.suffix.lower() == ".py":
        return [sys.executable, "-X", "utf8", str(exe_path)]
    return [str(exe_path)]


def verify_codex_version(
    exe_path: Path,
    *,
    child_env: dict[str, str],
    run_budget: float = 25.0,
    idle_budget: float = 20.0,
    _allow_test_script: bool = False,
) -> str:
    cmd = [*_exe_invocation_prefix(exe_path, _allow_test_script=_allow_test_script), "--version"]
    run_res = execute_codex_process(
        cmd,
        cwd=Path(tempfile.gettempdir()),
        child_env=child_env,
        stdin_mode="devnull",
        run_budget=run_budget,
        idle_budget=min(idle_budget, run_budget),
        parse_jsonl=False,
    )
    if run_res.timed_out_kind is not None:
        is_idle = run_res.timed_out_kind == "idle"
        raise CodexWorkerError(
            problem="idle-timeout" if is_idle else "wall-timeout",
            title="Codex version probe timed out",
            detail=f"'codex --version' exceeded {run_res.timed_out_kind} timeout budget.",
            status=408 if is_idle else 504,
            exit_code=3,
            retryable=True,
            stderr_excerpt=run_res.stderr_tail.decode("utf-8", errors="replace"),
        )

    combined = (
        run_res.stdout_tail.decode("utf-8", errors="replace")
        + "\n"
        + run_res.stderr_tail.decode("utf-8", errors="replace")
    ).strip()
    if run_res.returncode != 0:
        raise CodexWorkerError(
            problem="binary-unavailable",
            title="Codex version probe failed",
            detail=f"'codex --version' exited with code {run_res.returncode}.",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag=f"version_probe_rc_{run_res.returncode}",
            stderr_excerpt=combined,
        )

    parsed = parse_semver(combined)
    if parsed is None:
        raise CodexWorkerError(
            problem="binary-unavailable",
            title="Unparseable Codex CLI version",
            detail=f"Could not parse semantic version from 'codex --version' output: {combined[:160]!r}",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag="unparseable_version",
            stderr_excerpt=combined,
        )

    ver_tuple, ver_str = parsed
    if ver_tuple < MIN_CODEX_VERSION:
        min_str = ".".join(str(x) for x in MIN_CODEX_VERSION)
        raise CodexWorkerError(
            problem="binary-version-too-old",
            title="Codex CLI version below security floor",
            detail=f"Codex CLI version {ver_str} is below minimum required {min_str} (CVE-2025-59532).",
            status=503,
            exit_code=2,
            retryable=False,
            unavailable_tag=f"version_below_floor_{ver_str}",
            stderr_excerpt=combined,
        )

    return ver_str


def _is_stripped_env_key(key_upper: str) -> bool:
    if key_upper in STRIPPED_ENV_EXACT:
        return True
    return any(key_upper.startswith(pref) for pref in STRIPPED_ENV_PREFIXES)


def build_child_env(
    repo_root: Path | None,
    run_temp_dir: Path,
    parent_env: Mapping[str, str] | None = None,
) -> tuple[dict[str, str], Path, list[str]]:
    src = os.environ if parent_env is None else parent_env
    child_env: dict[str, str] = {}
    secret_literals: list[str] = []

    raw_codex_home = src.get("CODEX_HOME", "").strip()
    if raw_codex_home:
        codex_home = Path(raw_codex_home).expanduser().resolve(strict=False)
    else:
        home_str = src.get("USERPROFILE") or src.get("HOME") or str(Path.home())
        codex_home = (Path(home_str).expanduser() / ".codex").resolve(strict=False)

    if repo_root is not None and _is_subpath_or_equal(codex_home, repo_root):
        raise CodexWorkerError(
            problem="unsafe-codex-home",
            title="Repo-local CODEX_HOME rejected (CVE-2025-61260)",
            detail=f"CODEX_HOME '{codex_home}' resolves inside repository root '{repo_root}'.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    for raw_k, raw_v in src.items():
        if not isinstance(raw_k, str) or not isinstance(raw_v, str):
            continue
        up_k = raw_k.upper()
        if any(tok in up_k for tok in SECRET_ENV_HINT_TOKENS) and len(raw_v.strip()) >= 8:
            secret_literals.append(raw_v.strip())

        if _is_stripped_env_key(up_k):
            continue
        if up_k in {"PATH", "TEMP", "TMP", "TMPDIR", "CODEX_HOME"}:
            continue
        if up_k in {"OPENAI_API_KEY", "CODEX_API_KEY"}:
            if raw_v:
                child_env[up_k] = raw_v
            continue
        if up_k in CLEAN_OS_ENV_ALLOWLIST:
            child_env[raw_k] = raw_v

    raw_path = ""
    for k, v in src.items():
        if k.upper() == "PATH":
            raw_path = v
            break
    kept_paths: list[str] = []
    for entry in raw_path.split(os.pathsep):
        clean_entry = entry.strip().strip('"')
        if not clean_entry or clean_entry in {".", "./", ".\\"}:
            continue
        p_entry = Path(clean_entry)
        if not p_entry.is_absolute():
            continue
        if repo_root is not None and _is_subpath_or_equal(p_entry, repo_root):
            continue
        kept_paths.append(clean_entry)

    child_env["PATH"] = os.pathsep.join(kept_paths)
    child_env["CODEX_HOME"] = str(codex_home)
    child_env["TEMP"] = str(run_temp_dir)
    child_env["TMP"] = str(run_temp_dir)
    child_env["TMPDIR"] = str(run_temp_dir)
    child_env["NO_COLOR"] = "1"
    child_env["TERM"] = "dumb"

    return child_env, codex_home, secret_literals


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
        raise CodexWorkerError(
            problem="invalid-allowed-file",
            title="Empty --allowed-file path",
            detail="--allowed-file must be a non-empty repository-relative path.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    s = raw_rel.strip()
    if "\x00" in s or "%00" in s.lower():
        raise CodexWorkerError(
            problem="invalid-allowed-file",
            title="NUL byte in --allowed-file",
            detail="NUL byte is prohibited in --allowed-file.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    if s.startswith("-"):
        raise CodexWorkerError(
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
        raise CodexWorkerError(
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
            raise CodexWorkerError(
                problem="invalid-allowed-file",
                title="Path traversal or empty segment in --allowed-file",
                detail=f"--allowed-file '{s}' contains forbidden traversal/empty segment '{seg}'.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        trimmed = seg.rstrip(". ")
        if not trimmed or trimmed != seg:
            raise CodexWorkerError(
                problem="invalid-allowed-file",
                title="Trailing dot/space segment in --allowed-file",
                detail=f"--allowed-file '{s}' contains ambiguous Windows trailing dot/space segment.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        stem = trimmed.split(".", 1)[0].lower()
        if stem in WINDOWS_RESERVED_STEMS:
            raise CodexWorkerError(
                problem="invalid-allowed-file",
                title="Windows reserved device name in --allowed-file",
                detail=f"--allowed-file '{s}' contains reserved Windows device stem '{seg}'.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        low_seg = trimmed.lower()
        if low_seg in VCS_INTERNAL_SEGMENTS or VCS_SHORTNAME_RE.fullmatch(low_seg):
            raise CodexWorkerError(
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
        raise CodexWorkerError(
            problem="protected-path-violation",
            title="Protected harness/SSOT path forbidden in --allowed-file",
            detail=f"--allowed-file '{norm_rel}' targets a permanently protected harness/SSOT file.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    joined = repo_root.joinpath(*clean_parts)
    if not _is_subpath_or_equal(joined, repo_root) or _norm_cmp_path(joined) == _norm_cmp_path(repo_root):
        raise CodexWorkerError(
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
        raise CodexWorkerError(
            problem="invalid-output-schema",
            title="Invalid output JSON Schema",
            detail=f"Schema node at '{path}' must be a JSON object.",
            status=422,
            exit_code=4,
            retryable=False,
        )

    forbidden_kw = {"allOf", "not", "if", "then", "else"} & set(node.keys())
    if forbidden_kw:
        raise CodexWorkerError(
            problem="invalid-output-schema",
            title="Unsupported JSON Schema composition keyword",
            detail=f"Schema node at '{path}' uses unsupported OpenAI Structured Outputs keyword(s): {sorted(forbidden_kw)}.",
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
            raise CodexWorkerError(
                problem="invalid-output-schema",
                title="Missing strict additionalProperties: false",
                detail=f"Object schema at '{path}' must set 'additionalProperties': false.",
                status=422,
                exit_code=4,
                retryable=False,
            )
        props = node.get("properties")
        if not isinstance(props, dict):
            raise CodexWorkerError(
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
            raise CodexWorkerError(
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
            raise CodexWorkerError(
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
                raise CodexWorkerError(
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
                raise CodexWorkerError(
                    problem="invalid-output-schema",
                    title=f"Invalid '{defs_kw}' container",
                    detail=f"'{defs_kw}' at '{path}' must be a JSON object.",
                    status=422,
                    exit_code=4,
                    retryable=False,
                )
            for def_name, def_schema in defs_map.items():
                _validate_schema_node_strict(def_schema, f"{path}.{defs_kw}.{def_name}")


def validate_output_schema(schema_path: Path) -> dict:
    try:
        raw_text = schema_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CodexWorkerError(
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
        raise CodexWorkerError(
            problem="invalid-output-schema",
            title="Malformed JSON in --output-schema",
            detail=f"Output schema '{schema_path}' is not valid JSON: {exc}",
            status=422,
            exit_code=4,
            retryable=False,
        ) from exc

    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise CodexWorkerError(
            problem="invalid-output-schema",
            title="Root --output-schema must be type 'object'",
            detail="OpenAI Structured Outputs requires root JSON Schema to have \"type\": \"object\".",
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
    schema: dict,
    path: str = "$",
    root_schema: dict | None = None,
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
            except CodexWorkerError:
                continue
        raise CodexWorkerError(
            problem="output-schema-validation-failed",
            title="Model output violated --output-schema (anyOf)",
            detail=f"Value at '{path}' did not match any variant in 'anyOf'.",
            status=422,
            exit_code=4,
            retryable=True,
        )

    if "enum" in schema and isinstance(schema["enum"], list):
        if instance not in schema["enum"]:
            raise CodexWorkerError(
                problem="output-schema-validation-failed",
                title="Model output violated --output-schema (enum)",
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
        raise CodexWorkerError(
            problem="output-schema-validation-failed",
            title="Model output violated --output-schema (type)",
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
                raise CodexWorkerError(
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
                raise CodexWorkerError(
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


def build_codex_cmd(
    *,
    exe_path: Path,
    mode: str,
    cwd: Path,
    sandbox: str,
    last_msg_tmp: Path,
    ephemeral: bool = True,
    thread_id: str | None = None,
    model: str | None = None,
    reasoning: str | None = None,
    output_schema: Path | None = None,
    review_target_args: list[str] | None = None,
    review_custom_prompt: bool = False,
    _allow_test_script: bool = False,
) -> tuple[list[str], str]:
    if sandbox not in VALID_SANDBOX_MODES:
        raise CodexWorkerError(
            problem="forbidden-flag",
            title="Unsupported sandbox mode",
            detail=f"Sandbox mode '{sandbox}' is not allowed.",
            status=403,
            exit_code=4,
            retryable=False,
        )

    prefix = _exe_invocation_prefix(exe_path, _allow_test_script=_allow_test_script)
    model_args: list[str] = []
    if model is not None:
        clean_model = model.strip()
        if not clean_model or clean_model.startswith("-"):
            raise CodexWorkerError(
                problem="invalid-arguments",
                title="Invalid --model value",
                detail=f"Invalid model identifier '{model}'.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        model_args = ["-m", clean_model]

    reasoning_args: list[str] = []
    if reasoning is not None:
        clean_reasoning = reasoning.strip().lower()
        if clean_reasoning not in VALID_REASONING_LEVELS:
            raise CodexWorkerError(
                problem="invalid-arguments",
                title="Invalid --reasoning level",
                detail=f"Reasoning level '{reasoning}' must be one of {sorted(VALID_REASONING_LEVELS)}.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        reasoning_args = ["-c", f'model_reasoning_effort="{clean_reasoning}"']

    net_guard_args: list[str] = (
        ["-c", "sandbox_workspace_write.network_access=false"]
        if sandbox == "workspace-write"
        else []
    )
    schema_args: list[str] = (
        ["--output-schema", str(output_schema)] if output_schema is not None else []
    )

    if mode == "exec":
        cmd = [
            *prefix,
            "exec",
            "--json",
            "-C",
            str(cwd),
            "-s",
            sandbox,
            *net_guard_args,
            *(["--ephemeral"] if ephemeral else []),
            "--no-subagents",
            "--disable",
            "multi_agent",
            "--disable",
            "multi_agent_v2",
            *model_args,
            *reasoning_args,
            *schema_args,
            "-o",
            str(last_msg_tmp),
            "-",
        ]
        return cmd, "pipe"

    if mode == "resume":
        if not thread_id or not UUID_RE.fullmatch(thread_id):
            raise CodexWorkerError(
                problem="invalid-session-thread",
                title="Invalid resume thread UUID",
                detail=f"Resume requires a canonical UUID thread_id, got {thread_id!r}.",
                status=409,
                exit_code=4,
                retryable=False,
            )
        cmd = [
            *prefix,
            "exec",
            "--json",
            "-C",
            str(cwd),
            "-s",
            sandbox,
            *net_guard_args,
            "--disable",
            "multi_agent",
            "--disable",
            "multi_agent_v2",
            *model_args,
            *reasoning_args,
            *schema_args,
            "-o",
            str(last_msg_tmp),
            "resume",
            thread_id,
            "-",
        ]
        return cmd, "pipe"

    if mode == "review":
        if output_schema is not None:
            raise CodexWorkerError(
                problem="invalid-arguments",
                title="--output-schema unsupported on review",
                detail="'codex exec review' does not support '--output-schema'; use 'exec --sandbox read-only --output-schema' instead.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        targets = list(review_target_args or [])
        if targets and review_custom_prompt:
            raise CodexWorkerError(
                problem="invalid-arguments",
                title="Mutually exclusive review target and custom prompt",
                detail="'review' target flags (--uncommitted/--base/--commit) cannot be combined with a custom prompt.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        if not targets and not review_custom_prompt:
            raise CodexWorkerError(
                problem="invalid-arguments",
                title="Missing review target or prompt",
                detail="'review' requires one of --uncommitted, --base <branch>, --commit <sha>, or a custom prompt.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        base_cmd = [
            *prefix,
            "exec",
            "--json",
            "-C",
            str(cwd),
            "-s",
            "read-only",
            "--ephemeral",
            "--disable",
            "multi_agent",
            "--disable",
            "multi_agent_v2",
            *model_args,
            *reasoning_args,
            "-o",
            str(last_msg_tmp),
            "review",
        ]
        if review_custom_prompt:
            return [*base_cmd, "-"], "pipe"
        return [*base_cmd, *targets], "devnull"

    raise CodexWorkerError(
        problem="invalid-arguments",
        title="Unsupported execution mode",
        detail=f"Unknown Codex worker mode '{mode}'.",
        status=400,
        exit_code=1,
        retryable=False,
    )


def default_session_store_dir(env: Mapping[str, str] | None = None) -> Path:
    src = os.environ if env is None else env
    if os.name == "nt":
        local_app = src.get("LOCALAPPDATA", "").strip()
        base = Path(local_app) if local_app else (Path.home() / "AppData" / "Local")
        return base / "terukirdo" / "codex_worker" / "sessions"
    xdg_state = src.get("XDG_STATE_HOME", "").strip()
    base = Path(xdg_state) if xdg_state else (Path.home() / ".local" / "state")
    return base / "terukirdo" / "codex_worker" / "sessions"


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
        raise CodexWorkerError(
            problem="unsafe-store-dir",
            title="Repo-local session store rejected",
            detail=f"Session store directory '{resolved}' must reside outside repository root '{repo_root}'.",
            status=403,
            exit_code=4,
            retryable=False,
        )
    if run_temp_dir is not None and _is_subpath_or_equal(resolved, run_temp_dir):
        raise CodexWorkerError(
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
        raise CodexWorkerError(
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

    for attempt in range(2):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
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

    raise CodexWorkerError(
        problem=problem_slug,
        title="Concurrent Codex session/workspace lock contention",
        detail=f"Lock '{lock_path.name}' is currently held by another active process.",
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
        # Never unlink on parse error: another process may be between O_CREAT|O_EXCL and os.write.
        pass


def atomic_write_json(target_path: Path, data: dict) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = (json.dumps(data, ensure_ascii=True, allow_nan=False, indent=2) + "\n").encode("utf-8")
    tmp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=str(target_path.parent),
            prefix=".tmp_codex_",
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


def _find_rollout_size_bytes(codex_home: Path, thread_id: str, recorded_path: str | None) -> int:
    max_found = 0
    if recorded_path:
        try:
            max_found = max(max_found, os.path.getsize(recorded_path))
        except OSError:
            pass
    sessions_dir = codex_home / "sessions"
    if sessions_dir.is_dir():
        try:
            for root, _, files in os.walk(sessions_dir):
                for fname in files:
                    if thread_id in fname and fname.endswith(".jsonl"):
                        try:
                            sz = os.path.getsize(os.path.join(root, fname))
                            max_found = max(max_found, sz)
                        except OSError:
                            continue
        except OSError:
            pass
    return max_found


def load_and_validate_resume_session(
    *,
    record_path: Path,
    session_slug: str,
    norm_repo_root: str,
    requested_sandbox: str | None,
    codex_home: Path,
) -> dict:
    if not record_path.is_file():
        raise CodexWorkerError(
            problem="session-not-found",
            title="Session record not found for resume",
            detail=f"No persisted Codex session found for '{session_slug}'. Run 'exec --session {session_slug}' first.",
            status=409,
            exit_code=4,
            retryable=False,
        )
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CodexWorkerError(
            problem="session-corrupted",
            title="Corrupted session record",
            detail=f"Cannot parse session record for '{session_slug}': {exc}",
            status=409,
            exit_code=4,
            retryable=False,
        ) from exc

    if not isinstance(record, dict):
        raise CodexWorkerError(
            problem="session-corrupted",
            title="Invalid session record payload",
            detail="Persisted session record is not a JSON object.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    rec_cwd = str(record.get("cwd", ""))
    if rec_cwd != norm_repo_root:
        raise CodexWorkerError(
            problem="session-cwd-mismatch",
            title="Session working directory mismatch",
            detail=f"Session '{session_slug}' belongs to '{rec_cwd}', not '{norm_repo_root}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    thread_id = str(record.get("thread_id", ""))
    if not UUID_RE.fullmatch(thread_id):
        raise CodexWorkerError(
            problem="invalid-session-thread",
            title="Invalid thread_id in session record",
            detail=f"Session '{session_slug}' has non-UUID thread_id '{thread_id}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    saved_sandbox = str(record.get("sandbox", "read-only"))
    if saved_sandbox not in VALID_SANDBOX_MODES:
        raise CodexWorkerError(
            problem="session-corrupted",
            title="Invalid sandbox in session record",
            detail=f"Session '{session_slug}' has unsupported sandbox '{saved_sandbox}'.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    if requested_sandbox == "workspace-write" and saved_sandbox == "read-only":
        raise CodexWorkerError(
            problem="sandbox-escalation",
            title="Session sandbox escalation denied",
            detail=f"Cannot escalate session '{session_slug}' from 'read-only' to 'workspace-write' on resume.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    round_count = int(record.get("round_count", 1))
    if round_count >= MAX_RESUME_ROUNDS:
        raise CodexWorkerError(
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
        raise CodexWorkerError(
            problem="session-expired",
            title="Session warm-cache TTL expired",
            detail=f"Session '{session_slug}' idle age {int(idle_age)}s exceeds {int(SESSION_IDLE_TTL_SECONDS)}s limit.",
            status=409,
            exit_code=4,
            retryable=False,
        )

    rollout_sz = _find_rollout_size_bytes(
        codex_home,
        thread_id,
        record.get("rollout_path") if isinstance(record.get("rollout_path"), str) else None,
    )
    if rollout_sz > MAX_ROLLOUT_BYTES:
        raise CodexWorkerError(
            problem="session-rollout-too-large",
            title="Session rollout exceeds 32 MiB cap",
            detail=f"Session '{session_slug}' rollout size {rollout_sz} B exceeds {MAX_ROLLOUT_BYTES} B cap.",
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


def execute_codex_process(
    cmd: list[str],
    *,
    cwd: Path,
    child_env: dict[str, str],
    stdin_mode: str,
    prompt_bytes: bytes = b"",
    run_budget: float = 300.0,
    idle_budget: float = 150.0,
    parse_jsonl: bool = True,
) -> ProcessRunResult:
    start_mono = time.monotonic()
    stdout_ring = ByteRingBuffer(STDOUT_RING_MAX_BYTES)
    stderr_ring = ByteRingBuffer(STDERR_RING_MAX_BYTES)

    state_lock = threading.Lock()
    last_activity = [start_mono]
    parsed_thread_id: list[str | None] = [None]
    last_agent_msg: list[str] = [""]
    usage = {
        "input_tokens": 0,
        "cached_input_tokens": 0,
        "output_tokens": 0,
        "reasoning_output_tokens": 0,
    }
    turn_failed_msg: list[str | None] = [None]
    stream_err_msg: list[str | None] = [None]
    kill_switch_reason: list[str | None] = [None]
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
            raise CodexWorkerError(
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
            raise CodexWorkerError(
                problem="spawn-failed",
                title="Failed to spawn Codex binary",
                detail=f"OS error spawning Codex process: {exc}",
                status=503,
                exit_code=2,
                retryable=False,
                unavailable_tag="spawn_failed",
            ) from exc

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
                raise CodexWorkerError(
                    problem="job-object-attach-failed",
                    title="Failed to attach Codex process to Win32 Job Object",
                    detail=f"AssignProcessToJobObject failed (WinError {err}); aborted fail-closed before prompt transmission.",
                    status=503,
                    exit_code=2,
                    retryable=False,
                    unavailable_tag="win32_job_attach_failed",
                )

        def _touch_activity() -> None:
            with state_lock:
                last_activity[0] = time.monotonic()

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
                if etype == "thread.started":
                    tid = evt.get("thread_id")
                    if isinstance(tid, str) and tid:
                        parsed_thread_id[0] = tid
                elif etype in {"item.started", "item.updated", "item.completed"}:
                    item = evt.get("item")
                    if isinstance(item, dict):
                        itype = str(item.get("type", ""))
                        if itype in {"collab_tool_call", "sub_agent_activity"}:
                            if kill_switch_reason[0] is None:
                                kill_switch_reason[0] = (
                                    f"Layer-3 kill-switch: forbidden recursive subagent event '{itype}' detected."
                                )
                                wake_event.set()
                        elif itype == "agent_message":
                            txt = item.get("text")
                            if isinstance(txt, str) and txt:
                                last_agent_msg[0] = txt
                elif etype == "turn.completed":
                    u = evt.get("usage")
                    if isinstance(u, dict):
                        for uk in (
                            "input_tokens",
                            "cached_input_tokens",
                            "output_tokens",
                            "reasoning_output_tokens",
                        ):
                            val = u.get(uk)
                            if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
                                usage[uk] = val
                elif etype == "turn.failed":
                    err_obj = evt.get("error")
                    if isinstance(err_obj, dict) and isinstance(err_obj.get("message"), str):
                        turn_failed_msg[0] = err_obj["message"]
                    else:
                        turn_failed_msg[0] = str(err_obj or "Codex turn.failed event")
                elif etype == "error":
                    msg = evt.get("message")
                    if isinstance(msg, str) and msg:
                        stream_err_msg[0] = msg
                if "collab_tool_call" in etype or "sub_agent" in etype:
                    if kill_switch_reason[0] is None:
                        kill_switch_reason[0] = (
                            f"Layer-3 kill-switch: forbidden recursive subagent event '{etype}' detected."
                        )
                        wake_event.set()

        def _check_raw_chunk_kill_switch(raw_chunk: bytes) -> None:
            if not parse_jsonl:
                return
            if b"collab_tool_call" in raw_chunk or b"sub_agent_activity" in raw_chunk:
                with state_lock:
                    if kill_switch_reason[0] is None:
                        kill_switch_reason[0] = (
                            "Layer-3 kill-switch: forbidden recursive subagent token detected in oversized stdout stream."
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
                ks = kill_switch_reason[0]
                idle_elapsed = now - last_activity[0]
            if ks is not None:
                _terminate_process_tree(proc, win_k32=win_k32, win_job_handle=win_job_handle)
                break

            if (now - start_mono) >= run_budget:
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
            return ProcessRunResult(
                returncode=proc.returncode,
                stdout_tail=stdout_ring.getvalue(),
                stderr_tail=stderr_ring.getvalue(),
                thread_id=parsed_thread_id[0],
                stream_last_message=last_agent_msg[0],
                usage=dict(usage),
                turn_failed_message=turn_failed_msg[0],
                stream_error_message=stream_err_msg[0],
                timed_out_kind=timed_out_kind,
                kill_switch_reason=kill_switch_reason[0],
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
        return ("reparse", hashlib.sha256(str(target).encode("utf-8", errors="replace")).hexdigest())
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
        raise CodexWorkerError(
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
    raise CodexWorkerError(
        problem="invalid-arguments",
        title="--cwd is not inside a Git repository",
        detail=f"Codex worker requires a Git repository for pre/post integrity auditing, got: {cur}",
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
            raise CodexWorkerError(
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

    # Post-Step 2: Verify VCS HEAD, symbolic-ref, refs, and stash via hardened git flags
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

    all_changed = sorted(touched_files | {v["path"] for v in violations if not v["path"].startswith(".git")})
    return all_changed, violations


def serialize_envelope(envelope: dict, secret_literals: Iterable[str] = ()) -> str:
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
    parser.add_argument("--codex-bin", default=None, help="Explicit native codex.exe binary path.")
    parser.add_argument("--store-dir", default=None, help="External directory for session records and locks.")
    parser.add_argument("--run-budget", type=float, default=None, help="Wall-clock timeout budget in seconds.")
    parser.add_argument("--idle-budget", type=float, default=None, help="Idle stream watchdog budget in seconds.")
    parser.add_argument("-m", "--model", default=None, help="Optional Codex model slug.")
    parser.add_argument("--reasoning", default=None, help="Optional model_reasoning_effort level.")
    parser.add_argument("--no-telemetry", action="store_true", default=False, help="Disable NDJSON telemetry & circuit updates.")


def _build_parser() -> _CodexArgumentParser:
    root_common = _CodexArgumentParser(add_help=False)
    _add_common_options(root_common)

    parser = _CodexArgumentParser(
        prog="codex_worker.py",
        description="Helium-Controlled OpenAI Codex GPT Worker Bridge (100% Python stdlib).",
        parents=[root_common],
    )
    subparsers = parser.add_subparsers(dest="subcommand", parser_class=_CodexArgumentParser)

    def _sub_common() -> _CodexArgumentParser:
        sp = _CodexArgumentParser(add_help=False)
        for flag, dest in (
            (("--cwd",), "sub_cwd"),
            (("--codex-bin",), "sub_codex_bin"),
            (("--store-dir",), "sub_store_dir"),
            (("-m", "--model"), "sub_model"),
            (("--reasoning",), "sub_reasoning"),
        ):
            sp.add_argument(*flag, dest=dest, default=None)
        sp.add_argument("--run-budget", dest="sub_run_budget", type=float, default=None)
        sp.add_argument("--idle-budget", dest="sub_idle_budget", type=float, default=None)
        sp.add_argument("--no-telemetry", dest="sub_no_telemetry", action="store_true", default=False)
        return sp

    p_pre = subparsers.add_parser("preflight", parents=[_sub_common()], help="Verify native Codex binary & semver.")
    p_pre.add_argument("--live-probe", action="store_true", help="Run a live ephemeral read-only probe turn.")

    p_exec = subparsers.add_parser("exec", parents=[_sub_common()], help="Run a fresh non-interactive Codex turn.")
    p_exec.add_argument("-s", "--sandbox", default="read-only", choices=["read-only", "workspace-write"])
    p_exec.add_argument("--allowed-file", action="append", default=[], dest="allowed_files")
    p_exec.add_argument("--session", default=None)
    p_exec.add_argument("--ephemeral", action="store_true", default=False)
    p_exec.add_argument("--output-schema", default=None)
    p_exec.add_argument("-p", "--prompt", default=None)
    p_exec.add_argument("--prompt-file", default=None)

    p_res = subparsers.add_parser("resume", parents=[_sub_common()], help="Resume a persisted Codex rework session.")
    p_res.add_argument("--session", required=True)
    p_res.add_argument("-s", "--sandbox", default=None, choices=["read-only", "workspace-write"])
    p_res.add_argument("--allowed-file", action="append", default=[], dest="allowed_files")
    p_res.add_argument("--output-schema", default=None)
    p_res.add_argument("-p", "--prompt", default=None)
    p_res.add_argument("--prompt-file", default=None)

    p_rev = subparsers.add_parser("review", parents=[_sub_common()], help="Run a read-only Codex code review.")
    p_rev.add_argument("--uncommitted", action="store_true", default=False)
    p_rev.add_argument("--base", default=None)
    p_rev.add_argument("--commit", default=None)
    p_rev.add_argument("--title", default=None)
    p_rev.add_argument("-p", "--prompt", default=None)
    p_rev.add_argument("--prompt-file", default=None)
    # Explicitly parse & reject incompatible flags on review with exit_code=1, status=400
    p_rev.add_argument("--output-schema", default=None, dest="rejected_output_schema")
    p_rev.add_argument("--session", default=None, dest="rejected_session")
    p_rev.add_argument("--allowed-file", action="append", default=[], dest="rejected_allowed_files")

    return parser


def _load_prompt_text(
    prompt_arg: str | None,
    prompt_file_arg: str | None,
    stdin_text: str | None,
    *,
    required: bool = True,
    repo_root: Path | None = None,
) -> str | None:
    if prompt_arg is not None and prompt_file_arg is not None:
        raise CodexWorkerError(
            problem="invalid-arguments",
            title="Mutually exclusive --prompt and --prompt-file",
            detail="Pass either --prompt or --prompt-file, not both.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    if prompt_file_arg is not None:
        try:
            confined_path = _met.validate_confined_prompt_file(prompt_file_arg, repo_root)
        except _met.PromptFileSecurityError as exc:
            raise CodexWorkerError(
                problem="forbidden-prompt-file",
                title="Denied --prompt-file path",
                detail=str(exc),
                status=403,
                exit_code=4,
                retryable=False,
            ) from exc
        if confined_path is None:
            if stdin_text is not None:
                text = stdin_text
            else:
                text = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        else:
            try:
                text = confined_path.read_text(encoding="utf-8")
            except OSError as exc:
                raise CodexWorkerError(
                    problem="invalid-arguments",
                    title="Cannot read --prompt-file",
                    detail=f"Failed to read prompt file '{confined_path}': {exc}",
                    status=400,
                    exit_code=1,
                    retryable=False,
                ) from exc
        if required and not text.strip():
            raise CodexWorkerError(
                problem="invalid-arguments",
                title="Empty --prompt-file",
                detail="Prompt file is empty.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        return text

    if prompt_arg is not None:
        if required and not prompt_arg.strip():
            raise CodexWorkerError(
                problem="invalid-arguments",
                title="Empty --prompt",
                detail="--prompt cannot be empty.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        return prompt_arg

    if stdin_text is not None:
        if required and not stdin_text.strip():
            raise CodexWorkerError(
                problem="invalid-arguments",
                title="Empty stdin prompt",
                detail="Stdin prompt cannot be empty.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        return stdin_text

    if not sys.stdin.isatty():
        data = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        if data.strip():
            return data

    if required:
        raise CodexWorkerError(
            problem="invalid-arguments",
            title="Missing prompt input",
            detail="Provide prompt instructions via --prompt-file, --prompt, or piped UTF-8 stdin.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    return None


def _resolve_budgets(
    mode: str,
    raw_run: float | None,
    raw_idle: float | None,
) -> tuple[float, float]:
    def_run, max_run, def_idle = MODE_BUDGETS[mode]
    run_b = def_run if raw_run is None else float(raw_run)
    if run_b <= 0 or run_b > max_run:
        raise CodexWorkerError(
            problem="invalid-arguments",
            title="Invalid --run-budget",
            detail=f"--run-budget for '{mode}' must be in (0, {max_run}], got {run_b}.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    idle_b = min(def_idle, run_b) if raw_idle is None else float(raw_idle)
    if idle_b <= 0 or idle_b > max_run:
        raise CodexWorkerError(
            problem="invalid-arguments",
            title="Invalid --idle-budget",
            detail=f"--idle-budget for '{mode}' must be in (0, {max_run}], got {idle_b}.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    return run_b, idle_b


def _make_problem_envelope(
    *,
    run_id: str,
    mode: str,
    session: str | None,
    err: CodexWorkerError,
    duration_ms: int,
) -> dict:
    return {
        "type": f"urn:terukirdo:codex-worker:problem:{err.problem}",
        "title": err.title,
        "status": err.status,
        "detail": err.detail,
        "instance": f"urn:terukirdo:codex-worker:run:{run_id}",
        "ok": False,
        "schema_version": SCHEMA_VERSION,
        "exit_code": err.exit_code,
        "retryable": err.retryable,
        "mode": mode,
        "session": session,
        "thread_id": err.thread_id,
        "duration_ms": max(0, duration_ms),
        "changed_files": err.changed_files,
        "violations": err.violations,
        "stderr_excerpt": err.stderr_excerpt,
    }


def run_codex_worker(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    stdin_text: str | None = None,
    _allow_test_script: bool = False,
) -> tuple[int, dict, list[str], str | None]:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    run_id = str(uuid.uuid4())
    t0 = time.monotonic()
    inferred_mode = "unknown"
    for tok in raw_args:
        if tok in MODE_BUDGETS:
            inferred_mode = tok
            break
    session_slug: str | None = None
    secret_literals: list[str] = []
    run_temp_dir = Path(tempfile.mkdtemp(prefix="terukirdo_codex_run_"))
    acquired_locks: list[tuple[Path, str]] = []
    telemetry_repo_root: Path | None = None
    telemetry_disabled = False
    telemetry_live_mode = False
    telemetry_model = ""
    result_tuple: tuple[int, dict, list[str], str | None] | None = None

    try:
        check_forbidden_cli_args(raw_args)

        parser = _build_parser()
        ns = parser.parse_args(raw_args)
        if not ns.subcommand:
            raise CodexWorkerError(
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
        bin_opt = ns.sub_codex_bin if ns.sub_codex_bin is not None else ns.codex_bin
        store_opt = ns.sub_store_dir if ns.sub_store_dir is not None else ns.store_dir
        model_opt = ns.sub_model if ns.sub_model is not None else ns.model
        reasoning_opt = ns.sub_reasoning if ns.sub_reasoning is not None else ns.reasoning
        run_b_opt = ns.sub_run_budget if ns.sub_run_budget is not None else ns.run_budget
        idle_b_opt = ns.sub_idle_budget if ns.sub_idle_budget is not None else ns.idle_budget

        run_budget, idle_budget = _resolve_budgets(mode, run_b_opt, idle_b_opt)

        if mode == "preflight" and not getattr(ns, "live_probe", False):
            try:
                repo_root: Path | None = resolve_git_repo_root(cwd_opt)
            except CodexWorkerError:
                if cwd_opt is not None:
                    p_cwd = Path(cwd_opt).expanduser()
                    if not p_cwd.is_dir():
                        raise
                    repo_root = p_cwd.resolve(strict=False)
                else:
                    repo_root = None
        else:
            repo_root = resolve_git_repo_root(cwd_opt)

        child_env, codex_home, secret_literals = build_child_env(
            repo_root,
            run_temp_dir,
            parent_env=env,
        )

        # Validate mode-specific arguments BEFORE binary execution so argument/schema errors fail fast & deterministically
        parsed_schema: dict | None = None
        schema_path_obj: Path | None = None
        validated_allowed: list[str] = []
        prompt_text: str | None = None
        review_targets: list[str] = []
        review_custom_prompt = False
        ephemeral = True

        if mode == "review":
            if (
                ns.rejected_output_schema is not None
                or ns.rejected_session is not None
                or bool(ns.rejected_allowed_files)
            ):
                raise CodexWorkerError(
                    problem="invalid-arguments",
                    title="Unsupported flags on review subcommand",
                    detail="'review' does not accept --output-schema, --session, or --allowed-file.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            chosen_targets = int(bool(ns.uncommitted)) + int(ns.base is not None) + int(ns.commit is not None)
            if chosen_targets > 1:
                raise CodexWorkerError(
                    problem="invalid-arguments",
                    title="Mutually exclusive review target flags",
                    detail="Specify at most one of --uncommitted, --base <branch>, or --commit <sha>.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if ns.uncommitted:
                review_targets = ["--uncommitted"]
            elif ns.base is not None:
                b_val = str(ns.base).strip()
                if not b_val or b_val.startswith("-"):
                    raise CodexWorkerError(
                        problem="invalid-arguments",
                        title="Invalid --base branch",
                        detail=f"Invalid --base value '{ns.base}'.",
                        status=400,
                        exit_code=1,
                        retryable=False,
                    )
                review_targets = ["--base", b_val]
            elif ns.commit is not None:
                c_val = str(ns.commit).strip()
                if not c_val or c_val.startswith("-"):
                    raise CodexWorkerError(
                        problem="invalid-arguments",
                        title="Invalid --commit SHA",
                        detail=f"Invalid --commit value '{ns.commit}'.",
                        status=400,
                        exit_code=1,
                        retryable=False,
                    )
                review_targets = ["--commit", c_val]
                if ns.title is not None:
                    review_targets.extend(["--title", str(ns.title)])

            if review_targets:
                if ns.prompt is not None or ns.prompt_file is not None:
                    raise CodexWorkerError(
                        problem="invalid-arguments",
                        title="Review target flags conflict with custom prompt",
                        detail="Cannot combine --uncommitted/--base/--commit with --prompt/--prompt-file on 'review'.",
                        status=400,
                        exit_code=1,
                        retryable=False,
                    )
            else:
                prompt_text = _load_prompt_text(
                    ns.prompt, ns.prompt_file, stdin_text, required=True, repo_root=repo_root
                )
                review_custom_prompt = True

        elif mode == "exec":
            assert repo_root is not None
            if ns.session is not None:
                session_slug = validate_session_slug(ns.session)
                if ns.ephemeral:
                    raise CodexWorkerError(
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
                schema_path_obj = Path(ns.output_schema).expanduser().resolve(strict=False)
                parsed_schema = validate_output_schema(schema_path_obj)

            validated_allowed = [validate_allowed_file(af, repo_root) for af in ns.allowed_files]
            if ns.sandbox == "workspace-write" and not validated_allowed:
                raise CodexWorkerError(
                    problem="missing-allowed-files",
                    title="workspace-write requires --allowed-file",
                    detail="At least one repository-relative --allowed-file is mandatory when --sandbox workspace-write is active.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if ns.sandbox == "read-only" and validated_allowed:
                raise CodexWorkerError(
                    problem="invalid-arguments",
                    title="--allowed-file not permitted with --sandbox read-only",
                    detail="Omit --allowed-file or pass --sandbox workspace-write.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            prompt_text = _load_prompt_text(
                ns.prompt, ns.prompt_file, stdin_text, required=True, repo_root=repo_root
            )

        elif mode == "resume":
            assert repo_root is not None
            session_slug = validate_session_slug(ns.session)
            ephemeral = False
            if ns.output_schema is not None:
                schema_path_obj = Path(ns.output_schema).expanduser().resolve(strict=False)
                parsed_schema = validate_output_schema(schema_path_obj)
            prompt_text = _load_prompt_text(
                ns.prompt, ns.prompt_file, stdin_text, required=True, repo_root=repo_root
            )

        # Validate --store-dir even on preflight if explicitly supplied
        store_dir = resolve_session_store_dir(
            store_opt,
            repo_root,
            run_temp_dir=run_temp_dir,
            env=env,
        )

        # PREFLIGHT_PROBE: Resolve native binary + verify version >= 0.39.0
        exe_path = resolve_codex_binary(
            bin_opt,
            repo_root=repo_root,
            env=env,
            _allow_test_script=_allow_test_script,
        )
        ver_budget = min(25.0, run_budget) if mode == "preflight" else 25.0
        binary_version = verify_codex_version(
            exe_path,
            child_env=child_env,
            run_budget=ver_budget,
            idle_budget=min(20.0, ver_budget),
            _allow_test_script=_allow_test_script,
        )

        if mode == "preflight" and not getattr(ns, "live_probe", False):
            duration_ms = max(0, int((time.monotonic() - t0) * 1000))
            cwd_display = str(repo_root) if repo_root is not None else str(Path.cwd().resolve(strict=False))
            envelope = {
                "ok": True,
                "schema_version": SCHEMA_VERSION,
                "run_id": run_id,
                "mode": "preflight",
                "status": 200,
                "exit_code": 0,
                "session": None,
                "thread_id": None,
                "ephemeral": True,
                "round": 0,
                "binary_path": str(exe_path),
                "binary_version": binary_version,
                "sandbox": "read-only",
                "cwd": cwd_display,
                "duration_ms": duration_ms,
                "usage": {
                    "input_tokens": 0,
                    "cached_input_tokens": 0,
                    "output_tokens": 0,
                    "reasoning_output_tokens": 0,
                },
                "changed_files": [],
                "last_message": f"codex-cli {binary_version} preflight OK",
                "last_message_truncated": False,
                "structured_output": None,
                "stderr_excerpt": "",
            }
            return 0, envelope, secret_literals, None

        assert repo_root is not None
        norm_repo = _norm_cmp_path(repo_root)

        # SESSION_LOCK & resume record validation
        effective_sandbox = "read-only"
        round_num = 1
        resume_thread_id: str | None = None
        session_rec_path: Path | None = None
        prior_record: dict | None = None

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
                codex_home=codex_home,
            )
            effective_sandbox = ns.sandbox if ns.sandbox is not None else str(prior_record["sandbox"])
            resume_thread_id = str(prior_record["thread_id"])
            round_num = int(prior_record.get("round_count", 1)) + 1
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
                raise CodexWorkerError(
                    problem="missing-allowed-files",
                    title="workspace-write resume requires --allowed-file",
                    detail="No --allowed-file scope available for workspace-write resume.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
            if effective_sandbox == "read-only" and ns.allowed_files:
                raise CodexWorkerError(
                    problem="invalid-arguments",
                    title="--allowed-file not permitted with read-only resume",
                    detail="Cannot pass --allowed-file when resuming in read-only mode.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
        elif mode == "exec":
            effective_sandbox = str(ns.sandbox)
            round_num = 1
        elif mode == "review":
            effective_sandbox = "read-only"
            round_num = 1
        else:
            # preflight --live-probe
            effective_sandbox = "read-only"
            round_num = 0
            prompt_text = "Reply with exactly OK"

        if effective_sandbox == "workspace-write":
            w_key = hashlib.sha256(f"repo-writer:{norm_repo}".encode("utf-8")).hexdigest()
            w_lock_path = store_dir / f"writer_{w_key}.lock"
            w_nonce = acquire_excl_lock(w_lock_path, problem_slug="session-locked")
            acquired_locks.append((w_lock_path, w_nonce))

        # SNAPSHOT_PRE
        empty_hooks_dir = run_temp_dir / "empty_git_hooks"
        empty_hooks_dir.mkdir(parents=True, exist_ok=True)
        pre_snapshot = capture_integrity_snapshot(
            repo_root,
            validated_allowed if effective_sandbox == "workspace-write" else (),
            empty_hooks_dir=empty_hooks_dir,
        )

        last_msg_tmp = run_temp_dir / "codex_last_message.txt"
        exec_mode_for_cmd = "exec" if mode == "preflight" else mode
        cmd, stdin_mode = build_codex_cmd(
            exe_path=exe_path,
            mode=exec_mode_for_cmd,
            cwd=repo_root,
            sandbox=effective_sandbox,
            last_msg_tmp=last_msg_tmp,
            ephemeral=ephemeral,
            thread_id=resume_thread_id,
            model=model_opt,
            reasoning=reasoning_opt,
            output_schema=schema_path_obj,
            review_target_args=review_targets,
            review_custom_prompt=review_custom_prompt,
            _allow_test_script=_allow_test_script,
        )
        prompt_bytes = (prompt_text or "").encode("utf-8") if stdin_mode == "pipe" else b""

        # SPAWN_AND_CONTAIN -> STREAM_MONITOR -> SNAPSHOT_POST_AUDIT (always executes!)
        run_res: ProcessRunResult | None = None
        exec_err: CodexWorkerError | None = None
        try:
            run_res = execute_codex_process(
                cmd,
                cwd=repo_root,
                child_env=child_env,
                stdin_mode=stdin_mode,
                prompt_bytes=prompt_bytes,
                run_budget=run_budget,
                idle_budget=idle_budget,
                parse_jsonl=True,
            )
        except CodexWorkerError as exc:
            exec_err = exc

        # Unconditional Post-Run Integrity Audit
        changed_files, violations = diff_integrity_snapshot(
            repo_root,
            pre_snapshot,
            sandbox=effective_sandbox,
            allowed_files=validated_allowed,
            empty_hooks_dir=empty_hooks_dir,
        )

        stderr_raw = run_res.stderr_tail.decode("utf-8", errors="replace") if run_res else ""
        active_tid = (run_res.thread_id if run_res and run_res.thread_id else None) or resume_thread_id

        # Integrity violations ALWAYS override timeouts and upstream errors (Exit Code 4)
        if violations:
            kinds = {v["kind"] for v in violations}
            if "protected_tamper" in kinds:
                prob = "protected-path-violation"
                title = "Protected harness/Git surface tampered"
                status_code = 403
            elif "vcs_state" in kinds:
                prob = "vcs-state-tampered"
                title = "Unauthorized Git commit, ref, or stash mutation"
                status_code = 403
            elif "reparse_escape" in kinds or "hardlink_escape" in kinds:
                prob = "filesystem-escape-violation"
                title = "Symlink, NTFS reparse point, or hardlink escape detected"
                status_code = 403
            else:
                prob = "out-of-scope-write"
                title = "Modified file(s) outside authorized --allowed-file scope"
                status_code = 403 if effective_sandbox == "read-only" else 422
            raise CodexWorkerError(
                problem=prob,
                title=title,
                detail=f"Post-run integrity audit detected {len(violations)} violation(s); working tree left untouched for inspection.",
                status=status_code,
                exit_code=4,
                retryable=False,
                violations=violations,
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
                thread_id=active_tid,
            )

        if exec_err is not None:
            exec_err.changed_files = changed_files
            raise exec_err

        assert run_res is not None

        if run_res.kill_switch_reason is not None:
            raise CodexWorkerError(
                problem="subagent-policy-violation",
                title="Recursive Codex subagent activity terminated",
                detail=run_res.kill_switch_reason,
                status=403,
                exit_code=4,
                retryable=False,
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
                thread_id=active_tid,
            )

        if run_res.timed_out_kind is not None:
            is_idle = run_res.timed_out_kind == "idle"
            raise CodexWorkerError(
                problem="idle-timeout" if is_idle else "wall-timeout",
                title="Codex execution timed out",
                detail=(
                    f"Codex worker exceeded {'idle' if is_idle else 'wall-clock'} budget "
                    f"({idle_budget if is_idle else run_budget}s); process tree terminated."
                ),
                status=408 if is_idle else 504,
                exit_code=3,
                retryable=True,
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
                thread_id=active_tid,
            )

        if run_res.returncode != 0 or run_res.turn_failed_message is not None:
            diag_blob = "\n".join(
                filter(
                    None,
                    [
                        run_res.turn_failed_message or "",
                        run_res.stream_error_message or "",
                        stderr_raw,
                    ],
                )
            )
            if QUOTA_ERROR_RE.search(diag_blob):
                raise CodexWorkerError(
                    problem="quota-exhausted",
                    title="OpenAI Codex quota or rate limit exhausted",
                    detail=diag_blob.strip()[:512] or "Upstream 429 / quota exhausted.",
                    status=429,
                    exit_code=2,
                    retryable=True,
                    unavailable_tag="quota_exceeded",
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                    thread_id=active_tid,
                )
            if AUTH_ERROR_RE.search(diag_blob):
                raise CodexWorkerError(
                    problem="authentication-unavailable",
                    title="OpenAI Codex authentication missing or invalid",
                    detail=diag_blob.strip()[:512] or "Codex CLI is not authenticated.",
                    status=401,
                    exit_code=2,
                    retryable=False,
                    unavailable_tag="authentication_failed",
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                    thread_id=active_tid,
                )
            raise CodexWorkerError(
                problem="upstream-turn-failed",
                title="Codex execution turn failed",
                detail=(
                    run_res.turn_failed_message
                    or run_res.stream_error_message
                    or f"Codex process exited with code {run_res.returncode}."
                ),
                status=502,
                exit_code=4,
                retryable=True,
                changed_files=changed_files,
                stderr_excerpt=stderr_raw,
                thread_id=active_tid,
            )

        final_msg = ""
        if last_msg_tmp.is_file():
            try:
                final_msg = last_msg_tmp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                final_msg = ""
        if not final_msg and run_res.stream_last_message:
            final_msg = run_res.stream_last_message

        structured_output: object = None
        if parsed_schema is not None:
            redacted_for_json = redact_secrets(final_msg, secret_literals)
            try:
                structured_output = json.loads(redacted_for_json)
            except json.JSONDecodeError as exc:
                raise CodexWorkerError(
                    problem="output-schema-validation-failed",
                    title="Final message is not valid JSON for --output-schema",
                    detail=f"Failed to parse Codex final message as JSON: {exc}",
                    status=422,
                    exit_code=4,
                    retryable=True,
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                    thread_id=active_tid,
                ) from exc
            try:
                validate_instance_against_schema(structured_output, parsed_schema)
            except CodexWorkerError as exc:
                exc.changed_files = changed_files
                exc.stderr_excerpt = stderr_raw
                exc.thread_id = active_tid
                raise

        if session_slug is not None and session_rec_path is not None:
            if not active_tid or not UUID_RE.fullmatch(active_tid):
                raise CodexWorkerError(
                    problem="invalid-session-thread",
                    title="Codex did not emit a valid thread UUID for session persistence",
                    detail=f"Cannot persist session '{session_slug}' without valid UUID thread_id (got {active_tid!r}).",
                    status=502,
                    exit_code=4,
                    retryable=True,
                    changed_files=changed_files,
                    stderr_excerpt=stderr_raw,
                )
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
                    "thread_id": active_tid,
                    "cwd": norm_repo,
                    "sandbox": effective_sandbox,
                    "allowed_files": validated_allowed,
                    "model": model_opt or (prior_record.get("model") if prior_record else None),
                    "binary_version": binary_version,
                    "round_count": round_num,
                    "created_epoch": created_epoch,
                    "updated_epoch": now_epoch,
                    "rollout_path": None,
                },
            )

        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        envelope = {
            "ok": True,
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "mode": mode,
            "status": 200,
            "exit_code": 0,
            "session": session_slug,
            "thread_id": active_tid,
            "ephemeral": ephemeral,
            "round": round_num,
            "binary_path": str(exe_path),
            "binary_version": binary_version,
            "sandbox": effective_sandbox,
            "cwd": str(repo_root),
            "duration_ms": duration_ms,
            "usage": run_res.usage,
            "changed_files": changed_files,
            "last_message": final_msg,
            "last_message_truncated": False,
            "structured_output": structured_output,
            "stderr_excerpt": stderr_raw,
        }
        return 0, envelope, secret_literals, None

    except CodexWorkerError as err:
        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        problem_env = _make_problem_envelope(
            run_id=run_id,
            mode=inferred_mode,
            session=session_slug,
            err=err,
            duration_ms=duration_ms,
        )
        result_tuple = (err.exit_code, problem_env, secret_literals, err.unavailable_tag)
        return result_tuple
    finally:
        for lock_p, lock_nonce in reversed(acquired_locks):
            release_excl_lock(lock_p, lock_nonce)
        shutil.rmtree(run_temp_dir, ignore_errors=True)
        try:
            _ns_obj = locals().get("ns")
            _no_tel = bool(
                telemetry_disabled
                or (_ns_obj is not None and (getattr(_ns_obj, "no_telemetry", False) or getattr(_ns_obj, "sub_no_telemetry", False)))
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
                    _rk = f"codex:openai-codex:{locals().get('model_opt') or 'default'}"
                    cb_res = _met.cb_record_outcome(
                        _rr,
                        _rk,
                        status=_st,
                        exit_code=_ec,
                        problem=_prob,
                        retry_after_sec=_met.parse_retry_after_seconds(str(_env_out.get("detail", ""))),
                        is_local_or_binary=(_prob == "binary-unavailable"),
                    )
                    _met.append_telemetry_event(
                        _rr,
                        {
                            "schema_version": 1,
                            "run_id": run_id,
                            "engine": "codex",
                            "provider": "openai-codex",
                            "model": str(locals().get("model_opt") or "default"),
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
    exit_code, envelope, secret_literals, unavailable_tag = run_codex_worker(
        argv,
        _allow_test_script=_allow_test_script,
    )
    if unavailable_tag is not None:
        safe_tag = redact_secrets(unavailable_tag, secret_literals)
        sys.stderr.write(f"[CODEX_WORKER_UNAVAILABLE: {safe_tag}]\n")
        sys.stderr.flush()
    out_line = serialize_envelope(envelope, secret_literals)
    sys.stdout.write(out_line + "\n")
    sys.stdout.flush()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
