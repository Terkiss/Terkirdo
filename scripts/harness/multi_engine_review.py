#!/usr/bin/env python3
"""
Zero-Egress Parallel Heterologous Cross-Review Orchestrator (`Terukirdo v6.1`).

100% Python standard-library CLI orchestrator fanning out ONE bounded in-memory git diff
(`<= 96 KiB`, secret-denylist filtered & redacted, piped over child `stdin=PIPE` with ZERO
temp files on disk) across `scripts/harness/codex_worker.py review` and
`scripts/harness/hermes_worker.py review --preset coral` inside per-child non-breakaway
Win32 Job Objects (`0x2000 | 0x0400`), with automatic local dual-GPU (`127.0.0.1:8899`:
`12g` -> `iq4`) fallback, 3-state circuit breaker integration, OASIS SARIF v2.1.0 §3.27.17
`partialFingerprints` 4-Element deduplication, and single-line 7-bit ASCII RFC 9457 output
(`<= 16,384 B`).
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import concurrent.futures
import ctypes
import hashlib
import importlib
import json
import math
import os
import re
import signal
import stat
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Sequence

_HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if _HARNESS_DIR not in sys.path:
    sys.path.append(_HARNESS_DIR)

_met = importlib.import_module("multi_engine_telemetry")
_hw = importlib.import_module("hermes_worker")

SCHEMA_VERSION = 1
DEFAULT_WALL_TIMEOUT_SEC = 240.0
MIN_WALL_TIMEOUT_SEC = 5.0
MAX_WALL_TIMEOUT_SEC = 600.0
DEFAULT_MAX_DIFF_BYTES = 98304  # 96 KiB
MIN_MAX_DIFF_BYTES = 1024
MAX_MAX_DIFF_BYTES = 98304
MAX_UNTRACKED_FILE_BYTES = 32768
MAX_UNTRACKED_FILES = 32

SAFE_GIT_REF_RE = re.compile(r"\A[A-Za-z0-9._/~^-]{1,200}\Z")
ALLOWED_ENGINE_TOKENS = frozenset(
    {"auto", "codex", "coral", "local", "12g", "iq4", "deepseek", "qwen", "gpt"}
)
ALLOWED_FALLBACK_POLICIES = ("on-any-cloud-failure", "on-all-cloud-failure")
ALLOWED_ROLES = ("", "first-reviewer", "tech-expert")

LOCAL_FALLBACK_ORDER: tuple[tuple[str, str, str], ...] = (
    ("12g", "Offrail-27B-12G", "hermes:custom:Offrail-27B-12G"),
    ("iq4", "Qwen3.8-27B-IQ4_XS", "hermes:custom:Qwen3.8-27B-IQ4_XS"),
)

ENGINE_SPECS: dict[str, dict[str, Any]] = {
    "codex": {
        "kind": "codex",
        "preset": "default",
        "provider": "openai",
        "model": "default",
        "route_key": "codex:openai:default",
        "local_gpu": False,
    },
    "coral": {
        "kind": "hermes",
        "preset": "coral",
        "provider": "coralbricks",
        "model": "deepseek-v4.1-flash-abliterated-value",
        "route_key": "hermes:coralbricks:deepseek-v4.1-flash-abliterated-value",
        "local_gpu": False,
    },
    "deepseek": {
        "kind": "hermes",
        "preset": "deepseek",
        "provider": "alibaba-coding-plan",
        "model": "deepseek-v4.1-flash",
        "route_key": "hermes:alibaba-coding-plan:deepseek-v4.1-flash",
        "local_gpu": False,
    },
    "qwen": {
        "kind": "hermes",
        "preset": "qwen",
        "provider": "alibaba-coding-plan",
        "model": "qwen4-max",
        "route_key": "hermes:alibaba-coding-plan:qwen4-max",
        "local_gpu": False,
    },
    "gpt": {
        "kind": "hermes",
        "preset": "gpt",
        "provider": "openai-codex",
        "model": "gpt-6-sol",
        "route_key": "hermes:openai-codex:gpt-6-sol",
        "local_gpu": False,
    },
    "12g": {
        "kind": "hermes",
        "preset": "12g",
        "provider": "custom",
        "model": "Offrail-27B-12G",
        "route_key": "hermes:custom:Offrail-27B-12G",
        "local_gpu": True,
    },
    "iq4": {
        "kind": "hermes",
        "preset": "iq4",
        "provider": "custom",
        "model": "Qwen3.8-27B-IQ4_XS",
        "route_key": "hermes:custom:Qwen3.8-27B-IQ4_XS",
        "local_gpu": True,
    },
}

SECURITY_ABORT_PROBLEMS = frozenset(
    {
        "protected-path-violation",
        "vcs-state-tampered",
        "forbidden-tool-invocation",
        "filesystem-escape-violation",
        "out-of-scope-write",
        "forbidden-flag",
        "ssrf-blocked-base-url",
        "forbidden-prompt-file",
        "nested-subagent-blocked",
    }
)

SEVERITY_RANK = {"P1": 3, "P2": 2, "P3": 1}
DIFF_HEADER_RE = re.compile(r"^diff --git a/(.+?) b/(.+?)$")
FENCED_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)
WORD_TOKEN_RE = re.compile(r"[a-z0-9_]+")


class MultiEngineReviewError(Exception):
    """Structured RFC 9457 error raised by multi_engine_review.py."""

    def __init__(
        self,
        *,
        problem: str,
        title: str,
        detail: str,
        status: int,
        exit_code: int,
        retryable: bool = False,
        retry_after_sec: int | None = None,
        engines: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(detail)
        self.problem = problem
        self.title = title
        self.detail = detail
        self.status = status
        self.exit_code = exit_code
        self.retryable = retryable
        self.retry_after_sec = retry_after_sec
        self.engines = list(engines or [])


class _ReviewArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> None:  # type: ignore[override]
        raise MultiEngineReviewError(
            problem="invalid-arguments",
            title="Invalid CLI arguments",
            detail=message,
            status=400,
            exit_code=1,
            retryable=False,
        )


def _validate_git_ref(raw_ref: str, flag_name: str) -> str:
    if not isinstance(raw_ref, str) or not raw_ref.strip():
        raise MultiEngineReviewError(
            problem="invalid-arguments",
            title=f"Empty {flag_name} reference",
            detail=f"{flag_name} must be a non-empty git reference.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    ref = raw_ref.strip()
    if ref.startswith("-") or SAFE_GIT_REF_RE.fullmatch(ref) is None:
        raise MultiEngineReviewError(
            problem="invalid-arguments",
            title=f"Invalid {flag_name} reference",
            detail=f"{flag_name} value does not match strict git ref syntax ^[A-Za-z0-9._/~^-]{{1,200}}$ without leading '-'.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    return ref


def _resolve_repo_root(cwd_arg: str | None) -> Path:
    base = Path(cwd_arg).expanduser() if cwd_arg else Path.cwd()
    if not base.is_dir():
        raise MultiEngineReviewError(
            problem="invalid-arguments",
            title="Invalid --cwd directory",
            detail="Specified --cwd path does not exist or is not a directory.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    try:
        out = subprocess.check_output(
            ["git", "-c", "core.fsmonitor=false", "rev-parse", "--show-toplevel"],
            cwd=str(base),
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        ).strip()
        if out:
            return Path(os.path.realpath(out))
    except Exception:
        pass
    return Path(os.path.realpath(str(base)))


def _is_secret_diff_path(rel_path: str) -> bool:
    parts = [seg for seg in rel_path.replace("\\", "/").split("/") if seg]
    return _met._path_hits_secret_denylist(parts)


def _unescape_git_c_quoted(raw: str) -> str:
    """Decode Git C-style quoted path body (escapes + UTF-8 octal byte runs \\OOO)."""
    simple_map = {
        "a": 0x07,
        "b": 0x08,
        "f": 0x0C,
        "n": 0x0A,
        "r": 0x0D,
        "t": 0x09,
        "v": 0x0B,
        "\\": 0x5C,
        '"': 0x22,
    }
    buf = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "\\" and i + 1 < n:
            nxt = raw[i + 1]
            if nxt in simple_map:
                buf.append(simple_map[nxt])
                i += 2
                continue
            if i + 3 < n and all(c in "01234567" for c in raw[i + 1 : i + 4]):
                val = int(raw[i + 1 : i + 4], 8)
                if val <= 255:
                    buf.append(val)
                    i += 4
                    continue
        buf.extend(ch.encode("utf-8", errors="replace"))
        i += 1
    return buf.decode("utf-8", errors="replace")


def _scan_quoted_token(s: str, start: int) -> tuple[str, int] | None:
    """Parse a double-quoted Git C-style token starting at s[start] == '\"'."""
    if start >= len(s) or s[start] != '"':
        return None
    i = start + 1
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\":
            i += 2
            continue
        if ch == '"':
            return _unescape_git_c_quoted(s[start + 1 : i]), i + 1
        i += 1
    return None


def _parse_diff_git_header(line: str) -> tuple[str, str] | None:
    """
    Parse a `diff --git ...` header supporting C-quoted non-ASCII paths, mixed
    quoted/unquoted paths, and unquoted paths containing embedded ` b/`.
    Returns `(path_a, path_b)` stripped of `a/` and `b/` prefixes, or `None` if malformed.
    """
    prefix = "diff --git "
    if not line.startswith(prefix):
        return None
    body = line[len(prefix) :]
    if not body:
        return None

    if body.startswith('"'):
        parsed_a = _scan_quoted_token(body, 0)
        if parsed_a is None:
            return None
        raw_a, pos = parsed_a
        if pos >= len(body) or body[pos] != " ":
            return None
        tail = body[pos + 1 :]
        if not tail:
            return None
        if tail.startswith('"'):
            parsed_b = _scan_quoted_token(tail, 0)
            if parsed_b is None or parsed_b[1] != len(tail):
                return None
            raw_b = parsed_b[0]
        else:
            raw_b = tail
        if not (raw_a.startswith("a/") and raw_b.startswith("b/")):
            return None
        return raw_a[2:], raw_b[2:]

    if not body.startswith("a/"):
        return None

    # Unquoted token A + C-quoted token B (unquoted A never contains '"')
    if body.endswith('"'):
        quote_sep = body.find(' "')
        if quote_sep < 2:
            return None
        raw_a = body[:quote_sep]
        parsed_b = _scan_quoted_token(body, quote_sep + 1)
        if parsed_b is None or parsed_b[1] != len(body):
            return None
        raw_b = parsed_b[0]
        if not (raw_a.startswith("a/") and raw_b.startswith("b/")):
            return None
        return raw_a[2:], raw_b[2:]

    # Both tokens unquoted: check exact symmetric midpoint first (handles embedded ` b/`)
    if len(body) % 2 == 1:
        mid = len(body) // 2
        if body[mid] == " ":
            left = body[:mid]
            right = body[mid + 1 :]
            if left.startswith("a/") and right.startswith("b/") and left[2:] == right[2:]:
                return left[2:], right[2:]

    # Asymmetric / rename unquoted paths: collect all ` b/` split points
    splits: list[int] = []
    search_from = 2
    while True:
        idx = body.find(" b/", search_from)
        if idx == -1:
            break
        splits.append(idx)
        search_from = idx + 1
    if not splits:
        return None
    if len(splits) == 1:
        pos = splits[0]
        return body[2:pos], body[pos + 3 :]
    # Multiple ` b/` splits (ambiguous rename): fail-closed if ANY split hits secret denylist
    for pos in splits:
        cand_a, cand_b = body[2:pos], body[pos + 3 :]
        if _is_secret_diff_path(cand_a) or _is_secret_diff_path(cand_b):
            return cand_a, cand_b
    pos = splits[-1]
    return body[2:pos], body[pos + 3 :]


def _extract_diff_header_meta_path(stripped_line: str) -> str | None:
    """Extract repo-relative path from diff metadata lines (`---`, `+++`, `rename`, `copy`)."""
    for pfx, strip_ab in (
        ("--- ", True),
        ("+++ ", True),
        ("rename from ", False),
        ("rename to ", False),
        ("copy from ", False),
        ("copy to ", False),
    ):
        if stripped_line.startswith(pfx):
            raw = stripped_line[len(pfx) :]
            if strip_ab and "\t" in raw:
                raw = raw.split("\t", 1)[0]
            if not raw or raw == "/dev/null":
                return None
            if raw.startswith('"'):
                parsed = _scan_quoted_token(raw, 0)
                if parsed is None:
                    return None
                val = parsed[0]
            else:
                val = raw
            if strip_ab and (val.startswith("a/") or val.startswith("b/")):
                val = val[2:]
            return val
    return None


def _filter_unified_diff_secrets(raw_diff: str) -> tuple[str, int]:
    """
    Drop any unified diff block whose header paths hit the secret-name denylist.
    Fail-closed: any unparseable `diff --git ` header is also dropped and counted.
    """
    if not raw_diff:
        return "", 0
    kept_blocks: list[str] = []
    cur_block: list[str] = []
    cur_is_secret = False
    in_header = False
    excluded_count = 0

    for line in raw_diff.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        if stripped.startswith("diff --git "):
            if cur_block:
                if cur_is_secret:
                    excluded_count += 1
                else:
                    kept_blocks.append("".join(cur_block))
            parsed = _parse_diff_git_header(stripped)
            if parsed is None:
                # Fail-closed: drop unparseable diff --git block
                cur_is_secret = True
            else:
                path_a, path_b = parsed
                cur_is_secret = _is_secret_diff_path(path_a) or _is_secret_diff_path(path_b)
            in_header = True
            cur_block = [line]
        else:
            if in_header:
                if stripped.startswith(("@@ ", "Binary files ", "GIT binary patch")):
                    in_header = False
                elif not cur_is_secret:
                    meta_path = _extract_diff_header_meta_path(stripped)
                    if meta_path is not None and _is_secret_diff_path(meta_path):
                        cur_is_secret = True
            cur_block.append(line)

    if cur_block:
        if cur_is_secret:
            excluded_count += 1
        else:
            kept_blocks.append("".join(cur_block))

    return "".join(kept_blocks), excluded_count


def _build_untracked_diff_blocks(repo_root: Path, remaining_bytes: int) -> tuple[str, int]:
    """Build synthetic unified diff blocks for regular non-reparse non-secret untracked files."""
    if remaining_bytes <= 256:
        return "", 0
    try:
        raw_list = subprocess.check_output(
            ["git", "-c", "core.fsmonitor=false", "ls-files", "--others", "--exclude-standard", "-z"],
            cwd=str(repo_root),
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
    except Exception:
        return "", 0

    parts = [p.decode("utf-8", errors="replace") for p in raw_list.split(b"\x00") if p]
    blocks: list[str] = []
    used = 0
    excluded = 0
    for rel in sorted(parts)[:MAX_UNTRACKED_FILES]:
        norm_rel = rel.replace("\\", "/").lstrip("/")
        if _is_secret_diff_path(norm_rel):
            excluded += 1
            continue
        cand = repo_root / norm_rel
        try:
            _met.assert_non_reparse_chain(cand, anchor_root=repo_root)
            if _met.is_reparse_or_symlink(cand):
                continue
            st = os.lstat(cand)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                continue
            if st.st_size == 0 or st.st_size > MAX_UNTRACKED_FILE_BYTES:
                continue
            raw_b = cand.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw_b:
            continue  # skip binary files
        text = raw_b.decode("utf-8", errors="replace")
        lines = text.splitlines()
        hunk_lines = "\n".join("+" + ln for ln in lines)
        block = (
            f"diff --git a/{norm_rel} b/{norm_rel}\n"
            f"new file mode 100644\n"
            f"--- /dev/null\n"
            f"+++ b/{norm_rel}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n"
            f"{hunk_lines}\n"
        )
        block_b = len(block.encode("utf-8"))
        if used + block_b > remaining_bytes:
            break
        blocks.append(block)
        used += block_b
    return "".join(blocks), excluded


def generate_bounded_in_memory_diff(
    repo_root: Path,
    *,
    staged: bool = False,
    uncommitted: bool = False,
    base_ref: str | None = None,
    commit_ref: str | None = None,
    max_diff_bytes: int = DEFAULT_MAX_DIFF_BYTES,
) -> tuple[str, str, bool, int]:
    """
    Generate a bounded, secret-filtered, redacted git diff strictly in memory (zero temp files).
    Returns `(diff_text, target_desc, was_truncated, excluded_secret_files)`.
    """
    git_base = ["git", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false"]
    diff_flags = ["--no-ext-diff", "--no-textconv", "--ignore-cr-at-eol"]

    raw_diff = ""
    target_desc = "uncommitted"
    extra_untracked = ""
    excluded_total = 0

    if staged:
        target_desc = "staged"
        proc = subprocess.run(
            [*git_base, "diff", "--cached", *diff_flags],
            cwd=str(repo_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        raw_diff = proc.stdout.decode("utf-8", errors="replace")
    elif base_ref is not None:
        target_desc = f"base:{base_ref}"
        proc = subprocess.run(
            [*git_base, "diff", *diff_flags, f"{base_ref}...HEAD"],
            cwd=str(repo_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        if proc.returncode != 0:
            proc = subprocess.run(
                [*git_base, "diff", *diff_flags, base_ref],
                cwd=str(repo_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30,
            )
            if proc.returncode != 0:
                raise MultiEngineReviewError(
                    problem="invalid-arguments",
                    title="Failed to compute git diff for --base",
                    detail=f"git diff against --base '{base_ref}' exited with code {proc.returncode}.",
                    status=400,
                    exit_code=1,
                    retryable=False,
                )
        raw_diff = proc.stdout.decode("utf-8", errors="replace")
    elif commit_ref is not None:
        target_desc = f"commit:{commit_ref}"
        proc = subprocess.run(
            [*git_base, "show", *diff_flags, "--format=", commit_ref],
            cwd=str(repo_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        if proc.returncode != 0:
            raise MultiEngineReviewError(
                problem="invalid-arguments",
                title="Failed to compute git show for --commit",
                detail=f"git show for --commit '{commit_ref}' exited with code {proc.returncode}.",
                status=400,
                exit_code=1,
                retryable=False,
            )
        raw_diff = proc.stdout.decode("utf-8", errors="replace")
    else:
        target_desc = "uncommitted"
        proc = subprocess.run(
            [*git_base, "diff", *diff_flags, "HEAD"],
            cwd=str(repo_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        if proc.returncode != 0:
            proc = subprocess.run(
                [*git_base, "diff", *diff_flags],
                cwd=str(repo_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30,
            )
        raw_diff = proc.stdout.decode("utf-8", errors="replace")

    filtered_diff, exc1 = _filter_unified_diff_secrets(raw_diff)
    excluded_total += exc1

    if target_desc == "uncommitted":
        rem = max(0, max_diff_bytes - len(filtered_diff.encode("utf-8")))
        extra_untracked, exc2 = _build_untracked_diff_blocks(repo_root, rem)
        excluded_total += exc2

    combined = filtered_diff + extra_untracked
    redacted = _met.redact_secrets_shared(combined)
    raw_bytes = redacted.encode("utf-8")
    was_truncated = False
    if len(raw_bytes) > max_diff_bytes:
        marker = "\n...[DIFF TRUNCATED TO MAX_DIFF_BYTES]...\n"
        keep = max(0, max_diff_bytes - len(marker.encode("utf-8")))
        redacted = raw_bytes[:keep].decode("utf-8", errors="ignore") + marker
        was_truncated = True

    return redacted, target_desc, was_truncated, excluded_total


def build_cross_review_prompt(diff_text: str, target_desc: str, role: str = "") -> str:
    role_ctx = f"Caller Role: {role}\n" if role else ""
    return (
        "You are an independent read-only security and engineering reviewer operating under "
        "Terukirdo Protocol v6.1 (Zero Finding Quota & Mandatory 4-Element Defect Contract).\n"
        f"{role_ctx}"
        f"Review Target: {target_desc}\n"
        "Rules:\n"
        "1. Zero Finding Quota: if the diff cleanly meets requirements with no proven defects, "
        'return verdict "PASS" with findings: [].\n'
        "2. Every P1 or P2 finding MUST prove all 4 elements: violated_contract, concrete_trigger, "
        "exact repo-relative file_path + positive integer line_number, and material_consequence.\n"
        "3. Return ONLY a single valid JSON object matching:\n"
        '{"verdict":"PASS"|"REWORK_REQUIRED","summary":"...","findings":[{"severity":"P1"|"P2"|"P3",'
        '"violated_contract":"...","concrete_trigger":"...","file_path":"...","line_number":1,'
        '"material_consequence":"..."}]}\n\n'
        f"Git Diff:\n```diff\n{diff_text}\n```\n"
    )


def _spawn_worker_in_job(
    cmd: list[str],
    *,
    cwd: Path,
    prompt_bytes: bytes,
    wall_timeout_s: float,
) -> tuple[int, dict[str, Any]]:
    """
    Execute a child worker script (`codex_worker.py` or `hermes_worker.py`) with in-memory
    `stdin=PIPE` (zero temp files) inside its own non-breakaway Win32 Job Object (`0x2000 | 0x0400`)
    or POSIX process group (`start_new_session=True`).
    """
    popen_kwargs: dict[str, Any] = {
        "cwd": str(cwd),
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
    }
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True
    else:
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    win_k32: Any = None
    win_job_handle: int | None = None
    proc: subprocess.Popen[bytes] | None = None

    try:
        if os.name == "nt":
            try:
                win_k32, win_job_handle = _hw._create_win32_job_object()
            except Exception:
                win_k32, win_job_handle = None, None

        proc = subprocess.Popen(cmd, **popen_kwargs)
        if os.name == "nt" and win_k32 is not None and win_job_handle:
            try:
                win_k32.AssignProcessToJobObject(
                    ctypes.c_void_p(win_job_handle),
                    ctypes.c_void_p(int(proc._handle)),
                )
            except Exception:
                pass

        try:
            stdout_b, stderr_b = proc.communicate(input=prompt_bytes, timeout=max(1.0, float(wall_timeout_s)))
        except subprocess.TimeoutExpired:
            _hw._terminate_process_tree(proc, win_k32=win_k32, win_job_handle=win_job_handle)
            try:
                proc.communicate(timeout=3.0)
            except Exception:
                pass
            return 3, {
                "ok": False,
                "status": 504,
                "exit_code": 3,
                "problem": "wall-timeout",
                "detail": f"Child worker exceeded wall timeout ({wall_timeout_s:.1f}s).",
                "retryable": True,
            }

        rc = int(proc.returncode or 0)
        stdout_text = stdout_b.decode("utf-8", errors="replace").strip()
        stderr_text = stderr_b.decode("utf-8", errors="replace").strip()
        parsed_env: dict[str, Any] | None = None
        for line in reversed(stdout_text.splitlines()):
            s = line.strip()
            if s.startswith("{") and s.endswith("}"):
                try:
                    cand = json.loads(s)
                    if isinstance(cand, dict):
                        parsed_env = cand
                        break
                except json.JSONDecodeError:
                    continue

        if parsed_env is None:
            return (rc if rc != 0 else 2), {
                "ok": False,
                "status": 502 if rc != 0 else 503,
                "exit_code": rc if rc != 0 else 2,
                "problem": "invalid-worker-envelope",
                "detail": _met.redact_secrets_shared(stderr_text or stdout_text or f"Worker exited {rc} without JSON envelope.")[:512],
                "retryable": True,
            }

        return rc, parsed_env
    finally:
        if os.name == "nt" and win_k32 is not None and win_job_handle:
            try:
                win_k32.CloseHandle(ctypes.c_void_p(win_job_handle))
            except Exception:
                pass


def _extract_problem_slug(env_obj: dict[str, Any]) -> str:
    prob = env_obj.get("problem")
    if isinstance(prob, str) and prob.strip():
        return prob.strip().lower()
    t_urn = str(env_obj.get("type", ""))
    if ":" in t_urn:
        return t_urn.rsplit(":", 1)[-1].strip().lower()
    return ""


def _parse_json_candidates_from_text(text: str) -> dict[str, Any] | None:
    if not isinstance(text, str) or not text.strip():
        return None
    stripped = text.strip()
    try:
        obj = json.loads(stripped)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    for m in FENCED_JSON_BLOCK_RE.finditer(stripped):
        try:
            obj = json.loads(m.group(1).strip())
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue

    # Balanced brace scan for first JSON object containing "findings" or "verdict"
    start_idx = stripped.find("{")
    while start_idx != -1:
        depth = 0
        in_str = False
        esc = False
        for i in range(start_idx, len(stripped)):
            ch = stripped[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    cand_str = stripped[start_idx : i + 1]
                    try:
                        obj = json.loads(cand_str)
                        if isinstance(obj, dict) and ("findings" in obj or "verdict" in obj):
                            return obj
                    except json.JSONDecodeError:
                        pass
                    break
        start_idx = stripped.find("{", start_idx + 1)
    return None


def _extract_engine_raw_findings(child_env: dict[str, Any]) -> list[dict[str, Any]]:
    so = child_env.get("structured_output")
    if isinstance(so, dict) and isinstance(so.get("findings"), list):
        return [f for f in so["findings"] if isinstance(f, dict)]

    last_msg = child_env.get("last_message")
    if isinstance(last_msg, str) and last_msg.strip():
        parsed = _parse_json_candidates_from_text(last_msg)
        if isinstance(parsed, dict) and isinstance(parsed.get("findings"), list):
            return [f for f in parsed["findings"] if isinstance(f, dict)]
        # Conservative structured prose fallback for P1/P2/P3 bullet items
        prose_findings: list[dict[str, Any]] = []
        for m in re.finditer(
            r"(?im)^\s*[-*]?\s*\[?(P[123])\]?\s*[:\-]\s*(.+?)(?:\(([^():\s]+):(\d+)\))?\s*$",
            last_msg,
        ):
            sev = m.group(1).upper()
            body = m.group(2).strip()
            fpath = (m.group(3) or "").strip()
            lnum = int(m.group(4)) if m.group(4) else None
            prose_findings.append(
                {
                    "severity": sev,
                    "violated_contract": body,
                    "concrete_trigger": "",
                    "file_path": fpath,
                    "line_number": lnum,
                    "material_consequence": "",
                }
            )
        return prose_findings
    return []


def _normalize_repo_rel_path(raw_path: object) -> str:
    if not isinstance(raw_path, str):
        return ""
    p = raw_path.strip().strip('"').strip("'").replace("\\", "/")
    if not p or "\x00" in p or p.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", p):
        return ""
    while p.startswith("./"):
        p = p[2:]
    segs = [s for s in p.split("/") if s and s != "."]
    if not segs or ".." in segs:
        return ""
    return "/".join(segs)


def normalize_4_element_finding(
    raw_finding: dict[str, Any],
    engine_id: str,
) -> dict[str, Any] | None:
    """
    Normalize a raw finding to the 6-field 4-Element Defect Contract.
    - Returns None (counts as `dropped_unproven`) if BOTH `violated_contract` and `file_path` are missing.
    - Auto-demotes incomplete `P1`/`P2` findings to `P3` (`demotion_reason="incomplete_4_element"`).
    """
    sev_raw = str(raw_finding.get("severity", "P3")).strip().upper()
    severity = sev_raw if sev_raw in SEVERITY_RANK else "P3"

    vc = _met.redact_secrets_shared(str(raw_finding.get("violated_contract", "") or "").strip())
    ct = _met.redact_secrets_shared(str(raw_finding.get("concrete_trigger", "") or "").strip())
    fp = _normalize_repo_rel_path(raw_finding.get("file_path", ""))
    mc = _met.redact_secrets_shared(str(raw_finding.get("material_consequence", "") or "").strip())

    raw_ln = raw_finding.get("line_number")
    line_num: int | None = None
    if isinstance(raw_ln, int) and not isinstance(raw_ln, bool) and raw_ln >= 1:
        line_num = raw_ln
    elif isinstance(raw_ln, str) and raw_ln.strip().isdigit() and int(raw_ln.strip()) >= 1:
        line_num = int(raw_ln.strip())

    if not vc and not fp:
        return None

    complete_4 = (
        len(vc) >= 5
        and len(ct) >= 5
        and bool(fp)
        and (line_num is not None and line_num >= 1)
        and len(mc) >= 5
    )
    demotion_reason: str | None = None
    if severity in ("P1", "P2") and not complete_4:
        severity = "P3"
        demotion_reason = "incomplete_4_element"

    item: dict[str, Any] = {
        "severity": severity,
        "violated_contract": vc,
        "concrete_trigger": ct,
        "file_path": fp,
        "line_number": line_num,
        "material_consequence": mc,
        "sources": [engine_id],
    }
    if demotion_reason is not None:
        item["demotion_reason"] = demotion_reason
    return item


def _tokenize_for_jaccard(finding: dict[str, Any]) -> set[str]:
    blob = f"{finding.get('violated_contract', '')} {finding.get('concrete_trigger', '')}".lower()
    return set(WORD_TOKEN_RE.findall(blob))


def _jaccard_similarity(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def compute_sarif_partial_fingerprints(finding: dict[str, Any], repo_root: Path) -> dict[str, str]:
    """Compute OASIS SARIF v2.1.0 §3.27.17 `partialFingerprints` for deterministic deduplication."""
    norm_path = str(finding.get("file_path") or "").lower()
    line_num = finding.get("line_number")
    line_bucket = ((line_num or 0) // 5) * 5
    norm_contract = re.sub(r"\s+", " ", str(finding.get("violated_contract") or "").strip().lower())[:120]
    h1_seed = f"{norm_path}\x00{line_bucket}\x00{norm_contract}".encode("utf-8")
    primary_hash = hashlib.sha256(h1_seed).hexdigest()[:32]

    snippet_seed: str | None = None
    if norm_path and isinstance(line_num, int) and line_num >= 1:
        cand = repo_root / str(finding["file_path"])
        try:
            _met.assert_non_reparse_chain(cand, anchor_root=repo_root)
            if cand.is_file() and not _met.is_reparse_or_symlink(cand):
                st = os.lstat(cand)
                if stat.S_ISREG(st.st_mode) and st.st_size <= 2 * 1024 * 1024:
                    lines = cand.read_text(encoding="utf-8", errors="replace").splitlines()
                    lo = max(0, line_num - 3)
                    hi = min(len(lines), line_num + 2)
                    window = "\n".join(re.sub(r"\s+", " ", ln.strip()) for ln in lines[lo:hi])
                    if window.strip():
                        snippet_seed = f"{norm_path}\x00{window}"
        except OSError:
            snippet_seed = None

    if snippet_seed is None:
        norm_trig = re.sub(r"\s+", " ", str(finding.get("concrete_trigger") or "").strip().lower())[:160]
        snippet_seed = f"{norm_path}:{norm_trig}"
    context_hash = hashlib.sha256(snippet_seed.encode("utf-8")).hexdigest()[:32]

    return {
        "primaryLocationHunkHash/v1": primary_hash,
        "contextSnippetHash/v1": context_hash,
    }


def _merge_finding_into(target: dict[str, Any], incoming: dict[str, Any]) -> None:
    if SEVERITY_RANK[incoming["severity"]] > SEVERITY_RANK[target["severity"]]:
        target["severity"] = incoming["severity"]
        target.pop("demotion_reason", None)
        if "demotion_reason" in incoming:
            target["demotion_reason"] = incoming["demotion_reason"]
    for src in incoming.get("sources", []):
        if src not in target["sources"]:
            target["sources"].append(src)
    for field_name in ("violated_contract", "concrete_trigger", "material_consequence"):
        if len(str(incoming.get(field_name, ""))) > len(str(target.get(field_name, ""))):
            target[field_name] = incoming[field_name]
    if target.get("line_number") is None and incoming.get("line_number") is not None:
        target["line_number"] = incoming["line_number"]


def deduplicate_findings(
    normalized_findings: list[dict[str, Any]],
    repo_root: Path,
) -> list[dict[str, Any]]:
    """
    2-pass OASIS SARIF v2.1.0 §3.27.17 deduplication & sliding-window clustering:
    - Pass 1: exact `primaryLocationHunkHash/v1`, exact `(file_path, contextSnippetHash/v1)`,
      or exact `(file_path, line_number)` with Jaccard >= 0.50.
    - Pass 2: same `file_path` + `|line_a - line_b| <= 3` + Jaccard >= 0.50.
    """
    enriched: list[tuple[dict[str, Any], set[str]]] = []
    for f in normalized_findings:
        item = dict(f)
        item["sources"] = list(dict.fromkeys(item.get("sources", [])))
        item["partial_fingerprints"] = compute_sarif_partial_fingerprints(item, repo_root)
        enriched.append((item, _tokenize_for_jaccard(item)))

    # Pass 1: fingerprint & exact-location clustering
    clusters: list[tuple[dict[str, Any], set[str]]] = []
    for item, toks in enriched:
        fp1 = item["partial_fingerprints"]["primaryLocationHunkHash/v1"]
        fp2 = item["partial_fingerprints"]["contextSnippetHash/v1"]
        path_i = item["file_path"].lower()
        line_i = item["line_number"]
        matched_idx: int | None = None
        for idx, (c_item, c_toks) in enumerate(clusters):
            c_fp1 = c_item["partial_fingerprints"]["primaryLocationHunkHash/v1"]
            c_fp2 = c_item["partial_fingerprints"]["contextSnippetHash/v1"]
            c_path = c_item["file_path"].lower()
            c_line = c_item["line_number"]
            if fp1 == c_fp1:
                matched_idx = idx
                break
            if path_i and path_i == c_path and fp2 == c_fp2:
                matched_idx = idx
                break
            if path_i and path_i == c_path and line_i is not None and line_i == c_line:
                if _jaccard_similarity(toks, c_toks) >= 0.50:
                    matched_idx = idx
                    break
        if matched_idx is not None:
            _merge_finding_into(clusters[matched_idx][0], item)
            clusters[matched_idx] = (clusters[matched_idx][0], clusters[matched_idx][1] | toks)
        else:
            clusters.append((item, toks))

    # Pass 2: sliding-window |line_a - line_b| <= 3 + Jaccard >= 0.50 on same file_path
    merged_clusters: list[tuple[dict[str, Any], set[str]]] = []
    for item, toks in clusters:
        path_i = item["file_path"].lower()
        line_i = item["line_number"]
        matched_idx = None
        if path_i and line_i is not None:
            for idx, (m_item, m_toks) in enumerate(merged_clusters):
                if (
                    m_item["file_path"].lower() == path_i
                    and m_item["line_number"] is not None
                    and abs(line_i - m_item["line_number"]) <= 3
                    and _jaccard_similarity(toks, m_toks) >= 0.50
                ):
                    matched_idx = idx
                    break
        if matched_idx is not None:
            _merge_finding_into(merged_clusters[matched_idx][0], item)
            merged_clusters[matched_idx] = (
                merged_clusters[matched_idx][0],
                merged_clusters[matched_idx][1] | toks,
            )
        else:
            merged_clusters.append((item, toks))

    final_findings: list[dict[str, Any]] = []
    for item, _ in merged_clusters:
        sources_sorted = sorted(set(item["sources"]))
        item["sources"] = sources_sorted
        item["consensus_tag"] = (
            "CONSENSUS_CONFIRMED" if len(sources_sorted) >= 2 else "SINGLE_ENGINE_PROVEN"
        )
        final_findings.append(item)

    final_findings.sort(
        key=lambda f: (
            -SEVERITY_RANK[f["severity"]],
            0 if f["consensus_tag"] == "CONSENSUS_CONFIRMED" else 1,
            f["file_path"],
            f["line_number"] or 0,
        )
    )
    return final_findings


def _select_available_local_preset() -> str | None:
    """Fast-probe (<1.5s) local 127.0.0.1:8899 llama-server and choose 12g -> iq4 without silent swap."""
    try:
        loaded_ids = _hw.probe_local_llama_server(_hw.DEFAULT_LOCAL_BASE_URL, expected_model=None)
    except Exception:
        return None
    loaded_lower = {m.strip().lower() for m in loaded_ids if isinstance(m, str) and m.strip()}
    for preset_name, model_name, _rk in LOCAL_FALLBACK_ORDER:
        if model_name.lower() in loaded_lower:
            return preset_name
    for preset_name, model_name, _rk in LOCAL_FALLBACK_ORDER:
        if any(model_name.lower() in m or m in model_name.lower() for m in loaded_lower):
            return preset_name
    return None


def _parse_engines_arg(raw_engines: str) -> list[str]:
    cleaned = (raw_engines or "auto").strip().lower()
    if cleaned == "auto":
        return ["codex", "coral"]
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    if not parts:
        raise MultiEngineReviewError(
            problem="invalid-arguments",
            title="Empty --engines specification",
            detail="--engines must be 'auto' or a comma-separated list of supported engines.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    invalid = [p for p in parts if p not in ALLOWED_ENGINE_TOKENS]
    if invalid:
        raise MultiEngineReviewError(
            problem="invalid-arguments",
            title="Unsupported engine in --engines",
            detail=f"Unsupported --engines value(s): {', '.join(invalid)}.",
            status=400,
            exit_code=1,
            retryable=False,
        )
    if "auto" in parts:
        return ["codex", "coral"]
    resolved: list[str] = []
    for p in parts:
        if p == "local":
            if "12g" not in resolved:
                resolved.append("12g")
        elif p not in resolved:
            resolved.append(p)
    return resolved


def run_status(repo_root: Path) -> tuple[int, dict[str, Any]]:
    now = time.time()
    # Read-only snapshot via multi_engine_telemetry (single read, fail-safe)
    try:
        doc = _met._load_circuit_doc(repo_root / _met.CIRCUIT_REL_PATH, now)
    except Exception:
        doc = {"routes": {}}
    routes_out: dict[str, Any] = {}
    for rk, entry in sorted(doc["routes"].items()):
        open_until = float(entry.get("open_until", 0.0))
        retry_after = max(0, int(math.ceil(open_until - now))) if open_until > now else 0
        fail_ts = entry.get("failure_timestamps") or []
        consec = len(fail_ts) if isinstance(fail_ts, list) else 0
        if entry["state"] in ("OPEN_QUOTA", "OPEN_OFFLINE") and consec == 0:
            consec = 1
        last_prob = entry.get("last_problem")
        last_ec: int | None = None
        if last_prob in {"quota-exhausted", "binary-unavailable", "local-server-offline", "authentication-unavailable", "provider-unavailable"}:
            last_ec = 2
        elif last_prob in {"wall-timeout", "idle-timeout"}:
            last_ec = 3
        elif last_prob:
            last_ec = 4
        routes_out[rk] = {
            "state": entry["state"],
            "open_until_epoch": round(open_until, 3),
            "retry_after_sec": retry_after,
            "consecutive_failures": consec,
            "last_exit_code": last_ec,
            "last_problem": last_prob,
            "updated_utc": entry.get("updated_utc"),
        }
    return 0, {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "mode": "status",
        "status": 200,
        "exit_code": 0,
        "cwd": str(repo_root),
        "routes": routes_out,
    }


def _build_worker_cmd(engine_id: str, repo_root: Path, wall_timeout_s: float) -> list[str]:
    spec = ENGINE_SPECS[engine_id]
    if spec["kind"] == "codex":
        return [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            str(repo_root / "scripts" / "harness" / "codex_worker.py"),
            "--cwd",
            str(repo_root),
            "--run-budget",
            str(int(max(5.0, wall_timeout_s))),
            "--no-telemetry",
            "review",
        ]
    return [
        sys.executable,
        "-B",
        "-X",
        "utf8",
        str(repo_root / "scripts" / "harness" / "hermes_worker.py"),
        "--cwd",
        str(repo_root),
        "--preset",
        str(spec["preset"]),
        "--timeout",
        str(int(max(5.0, wall_timeout_s))),
        "--no-telemetry",
        "review",
    ]


def _spawn_engine_pure(
    cmd: Sequence[str],
    *,
    repo_root: Path,
    prompt_bytes: bytes,
    wall_timeout_s: float,
) -> tuple[int, dict[str, Any], int]:
    """Phase B worker: pure subprocess execution with ZERO repo_root / .agents/state/ mutations."""
    t_eng = time.monotonic()
    child_rc, child_env = _spawn_worker_in_job(
        cmd,
        cwd=repo_root,
        prompt_bytes=prompt_bytes,
        wall_timeout_s=wall_timeout_s,
    )
    dur = max(0, int((time.monotonic() - t_eng) * 1000))
    return child_rc, child_env, dur


def _execute_engine_wave(
    engines_list: Sequence[str],
    *,
    repo_root: Path,
    prompt_bytes: bytes,
    wall_timeout_s: float,
    run_id: str,
    caller_role: str,
    no_telemetry: bool,
) -> tuple[list[dict[str, Any]], list[tuple[str, list[dict[str, Any]]]], dict[str, Any] | None]:
    """
    Execute a wave of 1..N engines in 3 strict non-overlapping phases so ZERO
    `.agents/state/` mutations ever occur while ANY child worker subprocess is alive:
      - Phase A (Pre-Spawn): Sequentially run `cb_acquire(...)` for every engine in the wave,
        recording circuit-skipped engines and their deferred telemetry payloads without spawning.
      - Phase B (Parallel Subprocess Execution ONLY): Run ONLY `_spawn_worker_in_job(...)`
        for runnable engines in `ThreadPoolExecutor` and wait for ALL children to exit.
      - Phase C (Post-Spawn): Strictly AFTER all children have exited, flush deferred telemetry
        for skipped engines and record `cb_record_outcome(...)` + `append_telemetry_event(...)`
        for every executed engine.
    """
    telemetry_active = bool(not no_telemetry and (repo_root / ".agents").is_dir())

    # Phase A: Pre-Spawn sequential circuit-breaker acquisition
    plans: list[dict[str, Any]] = []
    for engine_id in engines_list:
        spec = ENGINE_SPECS[engine_id]
        route_key = str(spec["route_key"])
        t_plan = time.monotonic()
        cb_lease_id: str | None = None
        cb_before = "CLOSED"

        if telemetry_active:
            cb_check = _met.cb_acquire(
                repo_root,
                route_key,
                probe_timeout_s=min(wall_timeout_s, 60.0),
            )
            cb_before = str(cb_check.get("state_before", "CLOSED"))
            if not cb_check["allowed"]:
                dur = max(0, int((time.monotonic() - t_plan) * 1000))
                prob = str(cb_check.get("problem") or "circuit-open-offline")
                st = int(cb_check.get("status") or 503)
                ra = cb_check.get("retry_after_sec")
                plans.append(
                    {
                        "engine_id": engine_id,
                        "spec": spec,
                        "route_key": route_key,
                        "skipped": True,
                        "summary": {
                            "id": engine_id,
                            "route_key": route_key,
                            "state": "skipped",
                            "duration_ms": dur,
                            "exit_code": 2,
                            "status": st,
                            "problem": prob,
                            "retry_after_sec": ra,
                        },
                        "deferred_telemetry": {
                            "schema_version": 1,
                            "run_id": run_id,
                            "caller_role": caller_role,
                            "engine": engine_id,
                            "provider": spec["provider"],
                            "model": spec["model"],
                            "route_key": route_key,
                            "mode": "review",
                            "status": st,
                            "exit_code": 2,
                            "problem": prob,
                            "duration_ms": dur,
                            "cb_state_before": cb_before,
                            "cb_state_after": str(cb_check.get("state_after", cb_before)),
                            "error_summary_redacted": f"Skipped by circuit breaker ({prob})",
                        },
                    }
                )
                continue
            cb_lease_id = cb_check.get("lease_id")

        plans.append(
            {
                "engine_id": engine_id,
                "spec": spec,
                "route_key": route_key,
                "skipped": False,
                "cb_before": cb_before,
                "cb_lease_id": cb_lease_id,
                "cmd": _build_worker_cmd(engine_id, repo_root, wall_timeout_s),
            }
        )

    # Phase B: Pure parallel subprocess execution (ZERO .agents/state/ mutations)
    runnable_indices = [idx for idx, plan in enumerate(plans) if not plan["skipped"]]
    phase_b_results: dict[int, tuple[int, dict[str, Any], int]] = {}
    if runnable_indices:
        with concurrent.futures.ThreadPoolExecutor(
            max_workers=min(2, max(1, len(runnable_indices)))
        ) as pool:
            futs = [
                (
                    idx,
                    pool.submit(
                        _spawn_engine_pure,
                        plans[idx]["cmd"],
                        repo_root=repo_root,
                        prompt_bytes=prompt_bytes,
                        wall_timeout_s=wall_timeout_s,
                    ),
                )
                for idx in runnable_indices
            ]
            concurrent.futures.wait([fut for _, fut in futs])
            for idx, fut in futs:
                phase_b_results[idx] = fut.result()

    # Phase C: Post-Spawn circuit updates & telemetry flush (all children exited)
    engine_summaries: list[dict[str, Any]] = []
    raw_findings_by_engine: list[tuple[str, list[dict[str, Any]]]] = []
    security_abort_engine: dict[str, Any] | None = None

    for idx, plan in enumerate(plans):
        engine_id = str(plan["engine_id"])
        spec = plan["spec"]
        route_key = str(plan["route_key"])

        if plan["skipped"]:
            if telemetry_active and plan.get("deferred_telemetry"):
                _met.append_telemetry_event(repo_root, plan["deferred_telemetry"])
            engine_summaries.append(plan["summary"])
            continue

        child_rc, child_env, dur = phase_b_results[idx]
        cb_before = str(plan["cb_before"])
        cb_lease_id = plan["cb_lease_id"]

        child_status = int(child_env.get("status", 200 if child_rc == 0 else 503))
        child_prob = _extract_problem_slug(child_env)
        child_retry_after = child_env.get("retry_after_sec")
        if child_retry_after is None and child_status == 429:
            child_retry_after = _met.parse_retry_after_seconds(str(child_env.get("detail", "")))

        is_security_abort = bool(
            child_rc == 4
            and child_status != 409
            and (child_status in (403, 422) or child_prob in SECURITY_ABORT_PROBLEMS)
        )

        cb_after = cb_before
        if telemetry_active:
            cb_rec = _met.cb_record_outcome(
                repo_root,
                route_key,
                status=child_status,
                exit_code=child_rc,
                problem=child_prob or None,
                retry_after_sec=child_retry_after,
                is_local_or_binary=bool(
                    spec["local_gpu"] or child_prob in {"binary-unavailable", "local-server-offline"}
                ),
                lease_id=cb_lease_id,
            )
            cb_after = str(cb_rec.get("state_after", cb_before))

        if child_rc == 0 and bool(child_env.get("ok")):
            raw_findings = _extract_engine_raw_findings(child_env)
            if telemetry_active:
                _met.append_telemetry_event(
                    repo_root,
                    {
                        "schema_version": 1,
                        "run_id": run_id,
                        "caller_role": caller_role,
                        "engine": engine_id,
                        "provider": spec["provider"],
                        "model": spec["model"],
                        "route_key": route_key,
                        "mode": "review",
                        "status": 200,
                        "exit_code": 0,
                        "problem": None,
                        "duration_ms": dur,
                        "usage": child_env.get("usage"),
                        "cb_state_before": cb_before,
                        "cb_state_after": cb_after,
                        "finding_counts": {"raw": len(raw_findings)},
                        "error_summary_redacted": "",
                    },
                )
            engine_summaries.append(
                {
                    "id": engine_id,
                    "route_key": route_key,
                    "state": "completed",
                    "duration_ms": dur,
                    "exit_code": 0,
                    "status": 200,
                    "problem": None,
                }
            )
            raw_findings_by_engine.append((engine_id, raw_findings))
        else:
            if telemetry_active:
                _met.append_telemetry_event(
                    repo_root,
                    {
                        "schema_version": 1,
                        "run_id": run_id,
                        "caller_role": caller_role,
                        "engine": engine_id,
                        "provider": spec["provider"],
                        "model": spec["model"],
                        "route_key": route_key,
                        "mode": "review",
                        "status": child_status,
                        "exit_code": child_rc,
                        "problem": child_prob or "engine-failed",
                        "duration_ms": dur,
                        "cb_state_before": cb_before,
                        "cb_state_after": cb_after,
                        "error_summary_redacted": str(child_env.get("detail", "")),
                    },
                )
            fail_summary = {
                "id": engine_id,
                "route_key": route_key,
                "state": "aborted" if is_security_abort else "failed",
                "duration_ms": dur,
                "exit_code": child_rc,
                "status": child_status,
                "problem": child_prob or "engine-failed",
                "retry_after_sec": child_retry_after,
            }
            engine_summaries.append(fail_summary)
            if is_security_abort and security_abort_engine is None:
                security_abort_engine = fail_summary

    return engine_summaries, raw_findings_by_engine, security_abort_engine


def _execute_single_engine(
    engine_id: str,
    *,
    repo_root: Path,
    prompt_bytes: bytes,
    wall_timeout_s: float,
    run_id: str,
    caller_role: str,
    no_telemetry: bool,
) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    """
    Run one candidate engine (`codex`, `coral`, `12g`, `iq4`, etc.) via the 3-phase wave
    executor (`Phase A pre-spawn -> Phase B pure subprocess -> Phase C post-spawn`).
    Returns `(engine_summary_dict, raw_findings_list, is_security_abort)`.
    """
    summaries, raw_by_eng, sec_abort = _execute_engine_wave(
        [engine_id],
        repo_root=repo_root,
        prompt_bytes=prompt_bytes,
        wall_timeout_s=wall_timeout_s,
        run_id=run_id,
        caller_role=caller_role,
        no_telemetry=no_telemetry,
    )
    raw_list = raw_by_eng[0][1] if raw_by_eng else []
    return summaries[0], raw_list, (sec_abort is not None)


def _make_problem_envelope(
    *,
    run_id: str,
    err: MultiEngineReviewError,
    duration_ms: int,
) -> dict[str, Any]:
    env_obj: dict[str, Any] = {
        "type": f"urn:terukirdo:multi-engine-review:problem:{err.problem}",
        "title": err.title,
        "status": err.status,
        "detail": err.detail,
        "instance": f"urn:terukirdo:multi-engine-review:run:{run_id}",
        "ok": False,
        "schema_version": SCHEMA_VERSION,
        "exit_code": err.exit_code,
        "retryable": err.retryable,
        "advisory": True,
        "duration_ms": max(0, duration_ms),
        "engines": err.engines,
    }
    if err.retry_after_sec is not None:
        env_obj["retry_after_sec"] = max(1, min(3600, int(err.retry_after_sec)))
    return env_obj


def _build_parser() -> _ReviewArgumentParser:
    parser = _ReviewArgumentParser(
        prog="multi_engine_review.py",
        description="Zero-Egress Parallel Heterologous Cross-Review Orchestrator (Terukirdo v6.1).",
    )
    sub = parser.add_subparsers(dest="subcommand", parser_class=_ReviewArgumentParser)

    p_rev = sub.add_parser("review", help="Run parallel read-only cross-engine diff review.")
    tgt = p_rev.add_mutually_exclusive_group()
    tgt.add_argument("--staged", action="store_true", default=False)
    tgt.add_argument("--uncommitted", action="store_true", default=False)
    tgt.add_argument("--base", default=None)
    tgt.add_argument("--commit", default=None)
    p_rev.add_argument("--engines", default="auto")
    p_rev.add_argument(
        "--fallback-policy",
        choices=ALLOWED_FALLBACK_POLICIES,
        default="on-any-cloud-failure",
    )
    p_rev.add_argument("--role", choices=ALLOWED_ROLES, default="")
    p_rev.add_argument("--wall-timeout-sec", type=float, default=DEFAULT_WALL_TIMEOUT_SEC)
    p_rev.add_argument("--max-diff-bytes", type=int, default=DEFAULT_MAX_DIFF_BYTES)
    p_rev.add_argument("--cwd", default=".")
    p_rev.add_argument("--json", action="store_true", default=False)
    p_rev.add_argument("--no-telemetry", action="store_true", default=False)

    p_st = sub.add_parser("status", help="Inspect persisted circuit-breaker route states (read-only).")
    p_st.add_argument("--cwd", default=".")
    p_st.add_argument("--json", action="store_true", default=False)

    return parser


def run_multi_engine_review(argv: Sequence[str] | None = None) -> tuple[int, dict[str, Any], str | None]:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    run_id = str(uuid.uuid4())
    t0 = time.monotonic()

    try:
        parser = _build_parser()
        ns = parser.parse_args(raw_args)
        if not ns.subcommand:
            raise MultiEngineReviewError(
                problem="invalid-arguments",
                title="Missing subcommand",
                detail="Specify one of: review, status.",
                status=400,
                exit_code=1,
                retryable=False,
            )

        repo_root = _resolve_repo_root(ns.cwd)

        if ns.subcommand == "status":
            code, env_obj = run_status(repo_root)
            return code, env_obj, None

        # Validate review parameters
        base_ref = _validate_git_ref(ns.base, "--base") if ns.base is not None else None
        commit_ref = _validate_git_ref(ns.commit, "--commit") if ns.commit is not None else None
        engines_list = _parse_engines_arg(str(ns.engines))
        wall_timeout = min(MAX_WALL_TIMEOUT_SEC, max(MIN_WALL_TIMEOUT_SEC, float(ns.wall_timeout_sec)))
        max_diff_b = min(MAX_MAX_DIFF_BYTES, max(MIN_MAX_DIFF_BYTES, int(ns.max_diff_bytes)))
        no_telemetry = bool(ns.no_telemetry)
        caller_role = str(ns.role or "")
        fallback_policy = str(ns.fallback_policy)

        diff_text, target_desc, diff_truncated, excluded_secrets = generate_bounded_in_memory_diff(
            repo_root,
            staged=bool(ns.staged),
            uncommitted=bool(ns.uncommitted) or (not ns.staged and base_ref is None and commit_ref is None),
            base_ref=base_ref,
            commit_ref=commit_ref,
            max_diff_bytes=max_diff_b,
        )

        if not diff_text.strip():
            dur = max(0, int((time.monotonic() - t0) * 1000))
            return 0, {
                "ok": True,
                "schema_version": SCHEMA_VERSION,
                "run_id": run_id,
                "mode": "review",
                "status": 200,
                "exit_code": 0,
                "verdict": "PASS",
                "advisory": True,
                "degraded": False,
                "target": target_desc,
                "summary": "No diff to review.",
                "engines": [],
                "findings": [],
                "dropped_unproven": 0,
                "excluded_secret_files": excluded_secrets,
                "duration_ms": dur,
                "truncated": False,
                "truncation": [],
                "omitted": [],
            }, None

        prompt_text = build_cross_review_prompt(diff_text, target_desc, role=caller_role)
        prompt_bytes = prompt_text.encode("utf-8")

        # Fan out primary engines in 3 strict non-overlapping phases (Phase A -> B -> C)
        engine_summaries, raw_findings_by_engine, security_abort_engine = _execute_engine_wave(
            engines_list,
            repo_root=repo_root,
            prompt_bytes=prompt_bytes,
            wall_timeout_s=wall_timeout,
            run_id=run_id,
            caller_role=caller_role,
            no_telemetry=no_telemetry,
        )

        if security_abort_engine is not None:
            raise MultiEngineReviewError(
                problem="engine-security-abort",
                title="Cross-review aborted fail-closed on engine security violation",
                detail=(
                    f"Engine '{security_abort_engine['id']}' terminated with integrity/policy error "
                    f"'{security_abort_engine['problem']}' (exit_code=4). Fallback is prohibited."
                ),
                status=403,
                exit_code=4,
                retryable=False,
                engines=engine_summaries,
            )

        cloud_engines = [e for e in engine_summaries if not ENGINE_SPECS[e["id"]]["local_gpu"]]
        cloud_failed = [e for e in cloud_engines if e["state"] != "completed"]
        already_ran_local = any(ENGINE_SPECS[e["id"]]["local_gpu"] for e in engine_summaries)

        should_fallback = False
        if not already_ran_local and cloud_failed:
            if fallback_policy == "on-any-cloud-failure":
                should_fallback = True
            elif fallback_policy == "on-all-cloud-failure" and len(cloud_failed) == len(cloud_engines):
                should_fallback = True

        if should_fallback:
            rem_wall = wall_timeout - (time.monotonic() - t0)
            if rem_wall >= 5.0:
                chosen_local = _select_available_local_preset()
                if chosen_local is not None:
                    loc_summary, loc_raw, loc_sec_abort = _execute_single_engine(
                        chosen_local,
                        repo_root=repo_root,
                        prompt_bytes=prompt_bytes,
                        wall_timeout_s=rem_wall,
                        run_id=run_id,
                        caller_role=caller_role,
                        no_telemetry=no_telemetry,
                    )
                    engine_summaries.append(loc_summary)
                    if loc_sec_abort:
                        raise MultiEngineReviewError(
                            problem="engine-security-abort",
                            title="Local fallback review aborted fail-closed on security violation",
                            detail=f"Local engine '{chosen_local}' terminated with security error '{loc_summary['problem']}'.",
                            status=403,
                            exit_code=4,
                            retryable=False,
                            engines=engine_summaries,
                        )
                    if loc_summary["state"] == "completed":
                        raw_findings_by_engine.append((chosen_local, loc_raw))
                else:
                    if not no_telemetry and (repo_root / ".agents").is_dir():
                        _met.cb_record_outcome(
                            repo_root,
                            LOCAL_FALLBACK_ORDER[0][2],
                            status=503,
                            exit_code=2,
                            problem="local-server-offline",
                            is_local_or_binary=True,
                        )
                    engine_summaries.append(
                        {
                            "id": "local",
                            "route_key": LOCAL_FALLBACK_ORDER[0][2],
                            "state": "skipped",
                            "duration_ms": 0,
                            "exit_code": 2,
                            "status": 503,
                            "problem": "local-server-offline",
                        }
                    )

        completed_count = sum(1 for e in engine_summaries if e["state"] == "completed")
        if completed_count == 0:
            all_quota = bool(engine_summaries) and all(
                e.get("status") == 429 or e.get("problem") in {"quota-exhausted", "circuit-open-quota"}
                for e in engine_summaries
            )
            ra_vals = [int(e["retry_after_sec"]) for e in engine_summaries if isinstance(e.get("retry_after_sec"), int)]
            raise MultiEngineReviewError(
                problem="all-engines-unavailable",
                title="All heterologous cross-review engines unavailable",
                detail="Zero cross-review engines completed successfully; Ralph Loop reviewer may proceed native-only.",
                status=429 if all_quota else 503,
                exit_code=2,
                retryable=True,
                retry_after_sec=min(ra_vals) if ra_vals else None,
                engines=engine_summaries,
            )

        # Normalize 4-Element findings & deduplicate via OASIS SARIF v2.1.0 partialFingerprints
        normalized_all: list[dict[str, Any]] = []
        dropped_unproven = 0
        for eng_id, raw_list in raw_findings_by_engine:
            for rf in raw_list:
                norm = normalize_4_element_finding(rf, eng_id)
                if norm is None:
                    dropped_unproven += 1
                else:
                    normalized_all.append(norm)

        deduped = deduplicate_findings(normalized_all, repo_root)
        has_blocking = any(f["severity"] in ("P1", "P2") for f in deduped)
        verdict = "REWORK_REQUIRED" if has_blocking else "PASS"
        degraded = any(e["state"] != "completed" for e in engine_summaries)
        dur = max(0, int((time.monotonic() - t0) * 1000))

        truncation_list = ["diff"] if diff_truncated else []
        ok_env: dict[str, Any] = {
            "ok": True,
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "mode": "review",
            "status": 200,
            "exit_code": 0,
            "verdict": verdict,
            "advisory": True,
            "degraded": degraded,
            "target": target_desc,
            "summary": (
                f"{completed_count}/{len(engine_summaries)} engine(s) completed; "
                f"{len(deduped)} deduplicated finding(s) ({verdict})."
            ),
            "engines": engine_summaries,
            "findings": deduped,
            "dropped_unproven": dropped_unproven,
            "excluded_secret_files": excluded_secrets,
            "duration_ms": dur,
            "truncated": bool(diff_truncated),
            "truncation": truncation_list,
            "omitted": [],
        }
        return 0, ok_env, None

    except MultiEngineReviewError as err:
        dur = max(0, int((time.monotonic() - t0) * 1000))
        prob_env = _make_problem_envelope(run_id=run_id, err=err, duration_ms=dur)
        unavail_tag = "all_engines_unavailable" if err.problem == "all-engines-unavailable" else None
        return err.exit_code, prob_env, unavail_tag


def main(argv: Sequence[str] | None = None) -> int:
    code, env_obj, unavail_tag = run_multi_engine_review(argv)
    if unavail_tag is not None:
        sys.stderr.write(f"[MULTI_ENGINE_REVIEW_UNAVAILABLE: {unavail_tag}]\n")
        sys.stderr.flush()
    out_line = _met.serialize_rfc9457_envelope(env_obj)
    sys.stdout.write(out_line + "\n")
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
