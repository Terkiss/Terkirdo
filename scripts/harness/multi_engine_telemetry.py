#!/usr/bin/env python3
"""
Shared Persistent Kernel Locks (.klock), Zero-Secret NDJSON Telemetry,
Differentiated 3-State Circuit Breaker, RFC 9457 Envelope Serialization,
and Confined --prompt-file Security Validator (100% Python stdlib).
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import math
import os
import random
import re
import stat
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

KERNEL_LOCK_OFFSET = 0x7FFFFFF0
KERNEL_LOCK_META_SLOT_BYTES = 256

TELEMETRY_REL_PATH = Path(".agents") / "state" / "multi_engine_telemetry.jsonl"
TELEMETRY_BACKUP_REL_PATH = Path(".agents") / "state" / "multi_engine_telemetry.jsonl.1"
TELEMETRY_LOCK_REL_PATH = Path(".agents") / "state" / "multi_engine_telemetry.jsonl.klock"
CIRCUIT_REL_PATH = Path(".agents") / "state" / "multi_engine_circuit.json"
CIRCUIT_LOCK_REL_PATH = Path(".agents") / "state" / "multi_engine_circuit.json.klock"

DEFAULT_TELEMETRY_MAX_BYTES = 2_097_152  # 2 MiB
MAX_TELEMETRY_LINE_BYTES = 4096
MAX_TELEMETRY_ERROR_SUMMARY_BYTES = 256
MAX_ENVELOPE_BYTES = 16384
MIN_RFC9457_DETAIL_BYTES = 256

CB_QUOTA_MIN_TTL_S = 900.0
CB_QUOTA_MAX_TTL_S = 3600.0
CB_OFFLINE_TTL_S = 120.0
CB_REMOTE_FAILURE_WINDOW_S = 60.0
CB_REMOTE_FAILURE_THRESHOLD = 2
CB_HALF_OPEN_MAX_LEASE_S = 60.0
CB_MAX_CLOCK_SKEW_CLAMP_S = 3600.0

BRAIN_APP_VARIANTS = ("antigravity-cli", "antigravity", "antigravity-ide")
_SAFE_CONV_ID_RE = re.compile(r"\A[A-Za-z0-9_][A-Za-z0-9._-]{0,127}\Z")
_NT_DEVICE_PREFIX_RE = re.compile(r"^(?:\\\\[?.]\\|//[?.]/|\\\?\?\\|/\?\?/)")

SECRET_DENYLIST_DIRS = frozenset({".git", ".jj", ".hg", ".svn", ".ssh", ".codex", ".hermes"})
SECRET_DENYLIST_FILENAMES = frozenset(
    {
        ".env",
        "auth.json",
        "remote_auth.json",
        ".git-credentials",
        ".npmrc",
        ".pypirc",
        "config.toml",
        "config.yaml",
        "hermes_secret_port",
    }
)
SECRET_DENYLIST_EXTENSIONS = frozenset({".pem", ".key", ".p12", ".pfx"})
SECRET_KEY_PREFIXES = ("id_rsa", "id_ed25519", "id_ecdsa", "id_dsa")

ANSI_CSI_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")
ANSI_OSC_RE = re.compile(r"\x1B\][^\x07\x1B]*(?:\x07|\x1B\\)")

_SECRET_REDACT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(?<![A-Za-z0-9])Bearer\s+[A-Za-z0-9._~+/=-]{6,}"),
    re.compile(r"(?i)(?<![A-Za-z0-9])sk-[A-Za-z0-9._-]{8,}"),
    re.compile(r"(?<![A-Za-z0-9])gh[pousr]_[A-Za-z0-9_]{8,}"),
    re.compile(r"(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]{8,}"),
    re.compile(r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_-]{10,}"),
    re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{10,}"),
    re.compile(r"(?<![A-Za-z0-9])xoxb-[A-Za-z0-9-]{10,}"),
    re.compile(r"(?<![A-Za-z0-9])eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}(?:\.[A-Za-z0-9_-]*)?"),
    re.compile(r"(?i)(https?://)([^/\s:@]+:[^/\s@]+)(@)"),
)

TELEMETRY_ALLOWED_KEYS = frozenset(
    {
        "schema_version",
        "ts_utc",
        "run_id",
        "caller_role",
        "engine",
        "seat",
        "provider",
        "model",
        "route_key",
        "mode",
        "status",
        "exit_code",
        "problem",
        "duration_ms",
        "usage",
        "cb_state_before",
        "cb_state_after",
        "finding_counts",
        "error_summary_redacted",
    }
)

RETRY_AFTER_TEXT_RE = re.compile(
    r"(?i)(?:retry[-_\s]?after|try\s+again\s+in|wait)\s*[:=]?\s*(\d{1,7})\s*(?:s|sec|secs|seconds?)?\b"
)


class KernelLockTimeoutError(TimeoutError):
    """Raised when a persistent OS kernel byte-range lock cannot be acquired within wait_budget_s."""


class PromptFileSecurityError(PermissionError):
    """Raised when --prompt-file escapes repository/brain-scratch containment or targets a secret path."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_retry_after_seconds(text: str) -> int | None:
    """Extract an optional Retry-After duration in seconds clamped to [1, 3600]."""
    if not isinstance(text, str) or not text:
        return None
    m = RETRY_AFTER_TEXT_RE.search(text)
    if not m:
        return None
    try:
        val = int(m.group(1))
    except ValueError:
        return None
    if val <= 0:
        return None
    return max(1, min(3600, val))


def strip_ansi(text: str) -> str:
    if not text:
        return ""
    return ANSI_CSI_RE.sub("", ANSI_OSC_RE.sub("", text))


def redact_secrets_shared(text: str, extra_literals: Iterable[str] = ()) -> str:
    if not isinstance(text, str) or not text:
        return "" if text is None else str(text)
    out = text
    for lit in extra_literals:
        if isinstance(lit, str) and len(lit) >= 8 and lit in out:
            out = out.replace(lit, "[REDACTED]")
    for idx, pat in enumerate(_SECRET_REDACT_PATTERNS):
        if idx == len(_SECRET_REDACT_PATTERNS) - 1:
            out = pat.sub(r"\1[REDACTED]\3", out)
        else:
            out = pat.sub("[REDACTED]", out)
    return out


def _truncate_utf8_bytes(text: str, max_bytes: int, suffix: str = "...") -> tuple[str, bool]:
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text, False
    suf_b = suffix.encode("utf-8")
    keep = max(0, max_bytes - len(suf_b))
    trimmed = raw[:keep].decode("utf-8", errors="ignore")
    return trimmed + suffix, True


def win_safe_replace(src: str | os.PathLike[str], dst: str | os.PathLike[str], retries: int = 5) -> None:
    """Atomically replace dst with src, retrying Windows WinError 5/32 sharing/delete-pending contention."""
    max_retries = max(0, int(retries))
    src_s = os.fspath(src)
    dst_s = os.fspath(dst)
    for attempt in range(max_retries + 1):
        try:
            os.replace(src_s, dst_s)
            return
        except OSError as exc:
            winerr = getattr(exc, "winerror", None)
            is_retryable_win = winerr in (5, 32)
            if not is_retryable_win or attempt >= max_retries:
                raise
            delay = min(0.16, 0.01 * (2**attempt)) + random.uniform(0.0, 0.01)
            time.sleep(delay)


def is_reparse_or_symlink(path: Path) -> bool:
    """Return True if path is a symlink, NTFS junction, or Windows reparse point; fail-closed on stat error."""
    try:
        if path.is_symlink():
            return True
    except OSError:
        return True
    if hasattr(os.path, "isjunction"):
        try:
            if os.path.isjunction(path):
                return True
        except OSError:
            return True
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    if os.name == "nt" and bool(getattr(st, "st_file_attributes", 0) & 0x0400):
        return True
    return False


def _norm_cmp(path_str: str) -> str:
    norm = os.path.abspath(path_str).replace("\\", "/").rstrip("/")
    return norm.lower() if os.name == "nt" else norm


def _is_within_root(child_real: str, root_real: str) -> bool:
    c = _norm_cmp(child_real)
    r = _norm_cmp(root_real)
    return bool(r) and (c == r or c.startswith(r + "/"))


def assert_non_reparse_chain(target: Path, anchor_root: Path | None = None) -> Path:
    """Verify every existing path component from anchor_root down to target is non-reparse and contained."""
    target_abs = Path(os.path.abspath(str(target)))
    if anchor_root is not None:
        anchor_abs = Path(os.path.abspath(str(anchor_root)))
        anchor_real = os.path.realpath(str(anchor_abs))
        try:
            rel_parts = target_abs.relative_to(anchor_abs).parts
        except ValueError:
            target_real_check = os.path.realpath(str(target_abs))
            try:
                rel_parts = Path(target_real_check).relative_to(Path(anchor_real)).parts
                anchor_abs = Path(anchor_real)
            except ValueError as exc:
                raise OSError(
                    f"Path '{target_abs}' escapes containment anchor '{anchor_root}'."
                ) from exc
        cur = anchor_abs
        for seg in rel_parts:
            cur = cur / seg
            if is_reparse_or_symlink(cur):
                raise OSError(f"Reparse point or symlink prohibited along path component '{seg}'.")
        resolved = os.path.realpath(str(target_abs))
        if not _is_within_root(resolved, anchor_real):
            raise OSError(f"Resolved path escapes containment anchor '{anchor_root}'.")
        return Path(resolved)

    if is_reparse_or_symlink(target_abs):
        raise OSError(f"Reparse point or symlink prohibited at '{target_abs}'.")
    return Path(os.path.realpath(str(target_abs)))


class KernelFileLock:
    """Persistent OS-kernel byte-range lock handle (never unlinks .klock file)."""

    def __init__(self, lock_path: Path, fd: int) -> None:
        self.lock_path = lock_path
        self.fd: int | None = fd
        self._released = False

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        fd = self.fd
        self.fd = None
        if fd is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                try:
                    os.lseek(fd, KERNEL_LOCK_OFFSET, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
            else:
                import fcntl

                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
        finally:
            try:
                os.close(fd)
            except OSError:
                pass

    def __enter__(self) -> KernelFileLock:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


def acquire_kernel_lock(
    lock_path: Path,
    *,
    wait_budget_s: float = 10.0,
    poll_s: float = 0.02,
    anchor_root: Path | None = None,
    run_id: str = "",
) -> KernelFileLock:
    """
    Acquire a persistent kernel byte-range lock on `lock_path` (never unlinked).
    - Windows: `msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)` at offset `0x7FFFFFF0` (offset 0 stays readable).
    - POSIX: `fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)`.
    OS kernel automatically releases lock on process death or Job Object termination.
    """
    lp = Path(lock_path)
    lp.parent.mkdir(parents=True, exist_ok=True)
    assert_non_reparse_chain(lp, anchor_root=anchor_root)

    deadline = time.monotonic() + max(0.0, float(wait_budget_s))
    poll_step = max(0.005, float(poll_s))
    open_flags = os.O_RDWR | os.O_CREAT
    if hasattr(os, "O_BINARY"):
        open_flags |= os.O_BINARY

    fd: int | None = None
    win_perm_errors = 0
    while True:
        try:
            assert_non_reparse_chain(lp, anchor_root=anchor_root)
            fd = os.open(str(lp), open_flags, 0o600)
            break
        except PermissionError as exc:
            winerr = getattr(exc, "winerror", None)
            if winerr in (5, 32):
                win_perm_errors += 1
                if win_perm_errors >= 10:
                    raise
                rem = deadline - time.monotonic()
                if rem <= 0.0:
                    raise KernelLockTimeoutError(
                        f"Timed out opening kernel lock '{lp.name}' due to transient permission contention."
                    ) from exc
                time.sleep(min(poll_step, rem))
                continue
            raise

    assert fd is not None
    try:
        fst = os.fstat(fd)
        lst = os.lstat(lp)
        if not stat.S_ISREG(fst.st_mode) or fst.st_nlink != 1:
            raise OSError(f"Kernel lock '{lp.name}' must be a regular single-link file.")
        if (fst.st_ino, fst.st_dev) != (lst.st_ino, lst.st_dev):
            raise OSError(f"Kernel lock '{lp.name}' failed fstat/lstat identity verification.")
        if is_reparse_or_symlink(lp):
            raise OSError(f"Kernel lock '{lp.name}' must not be a symlink or reparse point.")

        if os.name == "nt":
            import msvcrt

            while True:
                try:
                    os.lseek(fd, KERNEL_LOCK_OFFSET, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    rem = deadline - time.monotonic()
                    if rem <= 0.0:
                        raise KernelLockTimeoutError(
                            f"Kernel lock '{lp.name}' timed out after {wait_budget_s:.2f}s."
                        ) from exc
                    time.sleep(min(poll_step, rem))
        else:
            import fcntl

            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except (BlockingIOError, OSError) as exc:
                    rem = deadline - time.monotonic()
                    if rem <= 0.0:
                        raise KernelLockTimeoutError(
                            f"Kernel lock '{lp.name}' timed out after {wait_budget_s:.2f}s."
                        ) from exc
                    time.sleep(min(poll_step, rem))

        # Write compact fixed-slot diagnostic metadata at offset 0 (well below 0x7FFFFFF0).
        meta = json.dumps(
            {"pid": os.getpid(), "run_id": run_id[:64], "ts_utc": utc_now_iso()},
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("ascii")
        slot = (meta[: KERNEL_LOCK_META_SLOT_BYTES - 1] + b"\n").ljust(
            KERNEL_LOCK_META_SLOT_BYTES, b" "
        )
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            os.write(fd, slot)
        except OSError:
            pass

        return KernelFileLock(lp, fd)
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def _match_verified_brain_scratch_root(path_abs: Path) -> Path | None:
    variants_low = {v.lower() for v in BRAIN_APP_VARIANTS}
    for cand in (path_abs, *path_abs.parents):
        if cand.name.lower() != "scratch":
            continue
        conv_dir = cand.parent
        brain_dir = conv_dir.parent
        variant_dir = brain_dir.parent
        gemini_dir = variant_dir.parent
        if (
            conv_dir.name
            and ".." not in conv_dir.name
            and not conv_dir.name.endswith(".")
            and _SAFE_CONV_ID_RE.fullmatch(conv_dir.name)
            and brain_dir.name.lower() == "brain"
            and variant_dir.name.lower() in variants_low
            and gemini_dir.name.lower() == ".gemini"
        ):
            return cand
    return None


def _path_hits_secret_denylist(parts: Iterable[str]) -> bool:
    for raw_seg in parts:
        seg = raw_seg.strip()
        if not seg:
            continue
        low = seg.lower()
        if low in SECRET_DENYLIST_DIRS:
            return True
        if low in SECRET_DENYLIST_FILENAMES or low.startswith(".env."):
            return True
        for ext in SECRET_DENYLIST_EXTENSIONS:
            if low.endswith(ext) and len(low) > len(ext):
                return True
        for pref in SECRET_KEY_PREFIXES:
            if low == pref or low.startswith(pref + ".") or low.startswith(pref + "_") or low.startswith(pref + "-"):
                return True
    return False


def validate_confined_prompt_file(raw_path: str, repo_root: Path | None) -> Path | None:
    """
    Validate --prompt-file path containment & secret-denylist before any disk read.
    Returns `None` for `'-'` (stdin), or the verified regular non-reparse `Path`.
    Raises `PromptFileSecurityError` (mapped by callers to RFC 9457 status=403, exit_code=4).
    """
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise PromptFileSecurityError("Prompt file path must be a non-empty string.")
    cleaned = raw_path.strip()
    if cleaned == "-":
        return None
    if "\x00" in cleaned or "%00" in cleaned.lower():
        raise PromptFileSecurityError("NUL byte in --prompt-file path is strictly denied.")
    if cleaned.lower().startswith("file:"):
        raise PromptFileSecurityError("URI scheme in --prompt-file path is strictly denied.")
    if _NT_DEVICE_PREFIX_RE.match(cleaned) or cleaned.startswith(("\\\\", "//")):
        raise PromptFileSecurityError("UNC or NT device path in --prompt-file is strictly denied.")

    raw_parts = [seg for seg in re.split(r"[/\\]+", cleaned) if seg]
    if _path_hits_secret_denylist(raw_parts):
        raise PromptFileSecurityError(
            "Denied --prompt-file targeting secret, credential, or VCS internal path."
        )

    expanded = Path(cleaned).expanduser()
    if not expanded.is_absolute():
        if repo_root is None:
            raise PromptFileSecurityError(
                "Relative --prompt-file cannot be resolved without a canonical repository root."
            )
        cand = Path(os.path.abspath(str(Path(repo_root) / expanded)))
    else:
        cand = Path(os.path.abspath(str(expanded)))

    if _path_hits_secret_denylist(cand.parts):
        raise PromptFileSecurityError(
            "Denied --prompt-file targeting secret, credential, or VCS internal path."
        )

    # Determine containment anchor: repo_root OR verified Antigravity brain scratch.
    anchor: Path | None = None
    if repo_root is not None:
        repo_abs = Path(os.path.abspath(str(repo_root)))
        repo_real = os.path.realpath(str(repo_abs))
        cand_real = os.path.realpath(str(cand))
        if _is_within_root(str(cand), str(repo_abs)) and _is_within_root(cand_real, repo_real):
            anchor = repo_abs

    if anchor is None:
        scratch_root = _match_verified_brain_scratch_root(cand)
        if scratch_root is not None:
            scratch_real = os.path.realpath(str(scratch_root))
            cand_real = os.path.realpath(str(cand))
            if _is_within_root(cand_real, scratch_real):
                anchor = scratch_root

    if anchor is None:
        raise PromptFileSecurityError(
            "Denied --prompt-file outside repository root and verified Antigravity brain scratch directory."
        )

    try:
        resolved_path = assert_non_reparse_chain(cand, anchor_root=anchor)
    except OSError as exc:
        raise PromptFileSecurityError(
            f"Denied --prompt-file traversing symlink, NTFS junction, or escaping boundary: {exc}"
        ) from exc

    if _path_hits_secret_denylist(resolved_path.parts):
        raise PromptFileSecurityError(
            "Denied --prompt-file resolving to secret, credential, or VCS internal path."
        )

    if os.path.lexists(cand):
        if is_reparse_or_symlink(cand):
            raise PromptFileSecurityError("Denied --prompt-file: leaf must not be a symlink or reparse point.")
        try:
            st = os.lstat(cand)
        except OSError as exc:
            raise PromptFileSecurityError(f"Denied --prompt-file: unable to stat target: {exc}") from exc
        if not stat.S_ISREG(st.st_mode):
            raise PromptFileSecurityError("Denied --prompt-file: target must be a regular file.")
        if st.st_nlink != 1:
            raise PromptFileSecurityError("Denied --prompt-file: hardlinked files are strictly denied.")

    return resolved_path


def serialize_rfc9457_envelope(
    envelope: dict[str, Any],
    *,
    secret_literals: Iterable[str] = (),
    max_bytes: int = MAX_ENVELOPE_BYTES,
) -> str:
    """
    Serialize an RFC 9457 / CLI JSON envelope as a single-line 7-bit ASCII JSON string
    (`<= max_bytes`, `allow_nan=False`), progressively truncating large non-core fields
    while preserving RFC 9457 §3.1 fields (`type`, `title`, `status`, `detail >= 256 B`, `instance`).
    """
    env_copy = json.loads(json.dumps(envelope, ensure_ascii=True, allow_nan=False))
    lits = list(secret_literals)
    truncation_notes: list[str] = list(env_copy.get("truncation", [])) if isinstance(env_copy.get("truncation"), list) else []
    omitted_fields: list[str] = list(env_copy.get("omitted", [])) if isinstance(env_copy.get("omitted"), list) else []

    for key in ("detail", "last_message", "stderr_excerpt", "title"):
        if isinstance(env_copy.get(key), str):
            env_copy[key] = redact_secrets_shared(env_copy[key], lits)

    def _dump(obj: dict[str, Any]) -> str:
        return json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(",", ":"))

    line = _dump(env_copy)
    if len(line.encode("ascii")) + 1 <= max_bytes:
        return line

    # Progressive truncation ladder.
    for field_name, floor_b in (("last_message", 256), ("stderr_excerpt", 128)):
        while isinstance(env_copy.get(field_name), str) and len(env_copy[field_name].encode("utf-8")) > floor_b:
            cur_len = len(env_copy[field_name].encode("utf-8"))
            next_budget = max(floor_b, cur_len // 2)
            env_copy[field_name], _ = _truncate_utf8_bytes(env_copy[field_name], next_budget)
            if field_name not in truncation_notes:
                truncation_notes.append(field_name)
            env_copy["truncated"] = True
            env_copy["truncation"] = truncation_notes
            line = _dump(env_copy)
            if len(line.encode("ascii")) + 1 <= max_bytes:
                return line

    for droppable in ("structured_output", "findings", "engines", "changed_files", "violations"):
        if droppable in env_copy and env_copy[droppable]:
            if isinstance(env_copy[droppable], list) and len(env_copy[droppable]) > 1:
                while len(env_copy[droppable]) > 1:
                    env_copy[droppable] = env_copy[droppable][: max(1, len(env_copy[droppable]) // 2)]
                    if droppable not in truncation_notes:
                        truncation_notes.append(droppable)
                    env_copy["truncated"] = True
                    env_copy["truncation"] = truncation_notes
                    line = _dump(env_copy)
                    if len(line.encode("ascii")) + 1 <= max_bytes:
                        return line
            env_copy[droppable] = [] if isinstance(env_copy[droppable], list) else None
            if droppable not in omitted_fields:
                omitted_fields.append(droppable)
            env_copy["truncated"] = True
            env_copy["omitted"] = omitted_fields
            line = _dump(env_copy)
            if len(line.encode("ascii")) + 1 <= max_bytes:
                return line

    if isinstance(env_copy.get("detail"), str) and len(env_copy["detail"].encode("utf-8")) > MIN_RFC9457_DETAIL_BYTES:
        env_copy["detail"], _ = _truncate_utf8_bytes(env_copy["detail"], MIN_RFC9457_DETAIL_BYTES)
        if "detail" not in truncation_notes:
            truncation_notes.append("detail")
        env_copy["truncated"] = True
        env_copy["truncation"] = truncation_notes

    return _dump(env_copy)


def _sanitize_scalar_counts(raw: object) -> dict[str, int] | None:
    if not isinstance(raw, dict):
        return None
    out: dict[str, int] = {}
    for k, v in raw.items():
        if isinstance(k, str) and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
            out[k[:48]] = int(v)
            if len(out) >= 16:
                break
    return out


def append_telemetry_event(
    repo_root: Path | None,
    record: dict[str, Any],
    *,
    max_bytes: int = DEFAULT_TELEMETRY_MAX_BYTES,
    secret_literals: Iterable[str] = (),
) -> bool:
    """
    Append one metadata-only 7-bit ASCII NDJSON event to `.agents/state/multi_engine_telemetry.jsonl`
    under `.klock` with `<= max_bytes` atomic `.1` rotation via `win_safe_replace`.
    Strictly fail-open: never raises to abort caller execution.
    """
    if repo_root is None or os.environ.get("TERUKIRDO_DISABLE_TELEMETRY") == "1":
        return False
    try:
        root_path = Path(repo_root)
        if not root_path.is_dir():
            return False

        clean: dict[str, Any] = {}
        for k in TELEMETRY_ALLOWED_KEYS:
            if k not in record:
                continue
            v = record[k]
            if k == "error_summary_redacted":
                if isinstance(v, str) and v.strip():
                    s_clean = strip_ansi(v).replace("\r", " ").replace("\n", " ").strip()
                    s_clean = re.sub(r"\s+", " ", s_clean)
                    s_clean = redact_secrets_shared(s_clean, secret_literals)
                    s_clean, _ = _truncate_utf8_bytes(s_clean, MAX_TELEMETRY_ERROR_SUMMARY_BYTES)
                    clean[k] = s_clean
                else:
                    clean[k] = ""
            elif k in ("usage", "finding_counts"):
                clean[k] = _sanitize_scalar_counts(v)
            elif isinstance(v, str):
                clean[k] = redact_secrets_shared(strip_ansi(v).replace("\r", " ").replace("\n", " "), secret_literals)[:256]
            elif isinstance(v, (int, float)):
                if isinstance(v, float) and not math.isfinite(v):
                    continue
                clean[k] = v
            elif v is None or isinstance(v, bool):
                clean[k] = v

        clean.setdefault("schema_version", 1)
        clean.setdefault("ts_utc", utc_now_iso())

        line_str = json.dumps(clean, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"
        line_bytes = line_str.encode("ascii")
        if len(line_bytes) > MAX_TELEMETRY_LINE_BYTES:
            clean["error_summary_redacted"] = ""
            clean.pop("usage", None)
            clean.pop("finding_counts", None)
            line_str = json.dumps(clean, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"
            line_bytes = line_str.encode("ascii")
            if len(line_bytes) > MAX_TELEMETRY_LINE_BYTES:
                return False

        state_dir = root_path / ".agents" / "state"
        assert_non_reparse_chain(root_path / ".agents", anchor_root=root_path)
        state_dir.mkdir(parents=True, exist_ok=True)
        assert_non_reparse_chain(state_dir, anchor_root=root_path)

        jsonl_path = root_path / TELEMETRY_REL_PATH
        backup_path = root_path / TELEMETRY_BACKUP_REL_PATH
        lock_path = root_path / TELEMETRY_LOCK_REL_PATH

        with acquire_kernel_lock(lock_path, wait_budget_s=2.0, anchor_root=root_path, run_id=str(clean.get("run_id", ""))):
            assert_non_reparse_chain(jsonl_path, anchor_root=root_path)
            if os.path.lexists(jsonl_path):
                if is_reparse_or_symlink(jsonl_path):
                    return False
                lst = os.lstat(jsonl_path)
                if not stat.S_ISREG(lst.st_mode) or lst.st_nlink != 1:
                    return False
                cur_size = lst.st_size
                if cur_size > 0 and cur_size + len(line_bytes) > int(max_bytes):
                    # Verify backup target .1 is non-reparse and regular before rotation; never unlink .1.
                    assert_non_reparse_chain(backup_path, anchor_root=root_path)
                    if os.path.lexists(backup_path):
                        if is_reparse_or_symlink(backup_path):
                            return False
                        st1 = os.lstat(backup_path)
                        if not stat.S_ISREG(st1.st_mode) or st1.st_nlink != 1:
                            return False
                    win_safe_replace(jsonl_path, backup_path)

            open_flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
            if hasattr(os, "O_BINARY"):
                open_flags |= os.O_BINARY
            fd = os.open(str(jsonl_path), open_flags, 0o600)
            try:
                fst = os.fstat(fd)
                lst_after = os.lstat(jsonl_path)
                if (
                    not stat.S_ISREG(fst.st_mode)
                    or fst.st_nlink != 1
                    or (fst.st_ino, fst.st_dev) != (lst_after.st_ino, lst_after.st_dev)
                ):
                    return False
                os.write(fd, line_bytes)
            finally:
                os.close(fd)
        return True
    except Exception:
        return False


def _default_circuit_doc() -> dict[str, Any]:
    return {"schema_version": 1, "routes": {}}


def _normalize_route_entry(raw_entry: object, now: float) -> dict[str, Any]:
    if not isinstance(raw_entry, dict):
        return {
            "state": "CLOSED",
            "open_until": 0.0,
            "prior_open_kind": None,
            "probe_lease_id": None,
            "probe_lease_until": 0.0,
            "failure_timestamps": [],
            "last_problem": None,
            "updated_utc": utc_now_iso(),
        }
    state = str(raw_entry.get("state", "CLOSED"))
    if state not in {"CLOSED", "OPEN_QUOTA", "OPEN_OFFLINE", "HALF_OPEN"}:
        state = "CLOSED"
    try:
        open_until = float(raw_entry.get("open_until", 0.0) or 0.0)
    except (TypeError, ValueError):
        open_until = 0.0
    if not math.isfinite(open_until) or open_until < 0.0:
        open_until = 0.0
    if open_until > now + CB_MAX_CLOCK_SKEW_CLAMP_S:
        open_until = now + CB_MAX_CLOCK_SKEW_CLAMP_S

    try:
        probe_lease_until = float(raw_entry.get("probe_lease_until", 0.0) or 0.0)
    except (TypeError, ValueError):
        probe_lease_until = 0.0
    if not math.isfinite(probe_lease_until) or probe_lease_until < 0.0:
        probe_lease_until = 0.0
    if probe_lease_until > now + CB_HALF_OPEN_MAX_LEASE_S:
        probe_lease_until = now + CB_HALF_OPEN_MAX_LEASE_S

    prior_open = raw_entry.get("prior_open_kind")
    if prior_open not in {"OPEN_QUOTA", "OPEN_OFFLINE"}:
        prior_open = "OPEN_QUOTA" if state == "OPEN_QUOTA" else ("OPEN_OFFLINE" if state == "OPEN_OFFLINE" else None)

    raw_ts = raw_entry.get("failure_timestamps")
    cleaned_ts: list[float] = []
    if isinstance(raw_ts, list):
        for t in raw_ts:
            try:
                ft = float(t)
            except (TypeError, ValueError):
                continue
            if math.isfinite(ft) and (now - CB_REMOTE_FAILURE_WINDOW_S) <= ft <= (now + 5.0):
                cleaned_ts.append(ft)

    lease_id = raw_entry.get("probe_lease_id")
    if not isinstance(lease_id, str) or not lease_id.strip():
        lease_id = None

    return {
        "state": state,
        "open_until": open_until,
        "prior_open_kind": prior_open,
        "probe_lease_id": lease_id,
        "probe_lease_until": probe_lease_until,
        "failure_timestamps": cleaned_ts[-16:],
        "last_problem": raw_entry.get("last_problem") if isinstance(raw_entry.get("last_problem"), str) else None,
        "updated_utc": raw_entry.get("updated_utc") if isinstance(raw_entry.get("updated_utc"), str) else utc_now_iso(),
    }


def _load_circuit_doc(circuit_path: Path, now: float) -> dict[str, Any]:
    if not os.path.lexists(circuit_path):
        return _default_circuit_doc()
    if is_reparse_or_symlink(circuit_path):
        return _default_circuit_doc()
    try:
        raw = circuit_path.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        return _default_circuit_doc()
    if not isinstance(data, dict):
        return _default_circuit_doc()
    raw_routes = data.get("routes")
    routes: dict[str, Any] = {}
    if isinstance(raw_routes, dict):
        for rk, rv in raw_routes.items():
            if isinstance(rk, str) and rk.strip():
                routes[rk] = _normalize_route_entry(rv, now)
    return {"schema_version": 1, "routes": routes}


def _save_circuit_doc_atomic(circuit_path: Path, doc: dict[str, Any], anchor_root: Path) -> None:
    assert_non_reparse_chain(circuit_path, anchor_root=anchor_root)
    circuit_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = (
        json.dumps(doc, ensure_ascii=True, allow_nan=False, indent=2, sort_keys=True) + "\n"
    ).encode("ascii")
    tmp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=str(circuit_path.parent),
            prefix=".tmp_circuit_",
            suffix=".json",
            delete=False,
        ) as tf:
            tmp_name = tf.name
            tf.write(serialized)
            tf.flush()
            os.fsync(tf.fileno())
        win_safe_replace(tmp_name, circuit_path)
        tmp_name = None
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def cb_acquire(
    repo_root: Path | None,
    route_key: str,
    *,
    probe_timeout_s: float = 30.0,
    now: float | None = None,
) -> dict[str, Any]:
    """
    Check circuit state for `route_key` under `.klock`.
    Returns `{allowed, state_before, state_after, lease_id, problem, status, retry_after_sec}`.
    Degrades fail-open (`allowed=True`) if state storage is inaccessible.
    """
    if repo_root is None or not route_key:
        return {
            "allowed": True,
            "state_before": "CLOSED",
            "state_after": "CLOSED",
            "lease_id": None,
            "problem": None,
            "status": None,
            "retry_after_sec": None,
        }
    ts_now = time.time() if now is None else float(now)
    root_path = Path(repo_root)
    try:
        state_dir = root_path / ".agents" / "state"
        assert_non_reparse_chain(root_path / ".agents", anchor_root=root_path)
        state_dir.mkdir(parents=True, exist_ok=True)
        assert_non_reparse_chain(state_dir, anchor_root=root_path)
        circuit_path = root_path / CIRCUIT_REL_PATH
        lock_path = root_path / CIRCUIT_LOCK_REL_PATH

        with acquire_kernel_lock(lock_path, wait_budget_s=2.0, anchor_root=root_path):
            doc = _load_circuit_doc(circuit_path, ts_now)
            entry = _normalize_route_entry(doc["routes"].get(route_key), ts_now)
            state_before = entry["state"]

            if state_before == "CLOSED":
                return {
                    "allowed": True,
                    "state_before": "CLOSED",
                    "state_after": "CLOSED",
                    "lease_id": None,
                    "problem": None,
                    "status": None,
                    "retry_after_sec": None,
                }

            if state_before in ("OPEN_QUOTA", "OPEN_OFFLINE"):
                open_until = float(entry["open_until"])
                if ts_now < open_until:
                    rem_s = max(1, min(3600, int(math.ceil(open_until - ts_now))))
                    is_quota = state_before == "OPEN_QUOTA"
                    return {
                        "allowed": False,
                        "state_before": state_before,
                        "state_after": state_before,
                        "lease_id": None,
                        "problem": "circuit-open-quota" if is_quota else "circuit-open-offline",
                        "status": 429 if is_quota else 503,
                        "retry_after_sec": rem_s,
                    }
                # TTL expired -> transition to HALF_OPEN with exclusive single-probe lease.
                lease_id = uuid.uuid4().hex
                lease_dur = min(max(float(probe_timeout_s), 1.0), CB_HALF_OPEN_MAX_LEASE_S)
                entry["state"] = "HALF_OPEN"
                entry["prior_open_kind"] = state_before
                entry["probe_lease_id"] = lease_id
                entry["probe_lease_until"] = ts_now + lease_dur
                entry["updated_utc"] = utc_now_iso()
                doc["routes"][route_key] = entry
                _save_circuit_doc_atomic(circuit_path, doc, root_path)
                return {
                    "allowed": True,
                    "state_before": state_before,
                    "state_after": "HALF_OPEN",
                    "lease_id": lease_id,
                    "problem": None,
                    "status": None,
                    "retry_after_sec": None,
                }

            # HALF_OPEN
            lease_until = float(entry["probe_lease_until"])
            if entry.get("probe_lease_id") and ts_now < lease_until:
                rem_s = max(1, min(60, int(math.ceil(lease_until - ts_now))))
                is_quota = entry.get("prior_open_kind") == "OPEN_QUOTA"
                return {
                    "allowed": False,
                    "state_before": "HALF_OPEN",
                    "state_after": "HALF_OPEN",
                    "lease_id": None,
                    "problem": "circuit-open-quota" if is_quota else "circuit-open-offline",
                    "status": 429 if is_quota else 503,
                    "retry_after_sec": rem_s,
                }

            # Abandoned/expired HALF_OPEN lease -> grant new exclusive lease.
            lease_id = uuid.uuid4().hex
            lease_dur = min(max(float(probe_timeout_s), 1.0), CB_HALF_OPEN_MAX_LEASE_S)
            entry["probe_lease_id"] = lease_id
            entry["probe_lease_until"] = ts_now + lease_dur
            entry["updated_utc"] = utc_now_iso()
            doc["routes"][route_key] = entry
            _save_circuit_doc_atomic(circuit_path, doc, root_path)
            return {
                "allowed": True,
                "state_before": "HALF_OPEN",
                "state_after": "HALF_OPEN",
                "lease_id": lease_id,
                "problem": None,
                "status": None,
                "retry_after_sec": None,
            }
    except Exception:
        return {
            "allowed": True,
            "state_before": "CLOSED",
            "state_after": "CLOSED",
            "lease_id": None,
            "problem": None,
            "status": None,
            "retry_after_sec": None,
        }


def cb_record_outcome(
    repo_root: Path | None,
    route_key: str,
    *,
    status: int,
    exit_code: int,
    problem: str | None = None,
    retry_after_sec: int | None = None,
    is_local_or_binary: bool = False,
    lease_id: str | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Update circuit state for `route_key` atomically under `.klock`. Degrades fail-open on I/O error."""
    if repo_root is None or not route_key:
        return {"state_before": "CLOSED", "state_after": "CLOSED", "open_until": 0.0}
    ts_now = time.time() if now is None else float(now)
    root_path = Path(repo_root)
    try:
        state_dir = root_path / ".agents" / "state"
        assert_non_reparse_chain(root_path / ".agents", anchor_root=root_path)
        state_dir.mkdir(parents=True, exist_ok=True)
        assert_non_reparse_chain(state_dir, anchor_root=root_path)
        circuit_path = root_path / CIRCUIT_REL_PATH
        lock_path = root_path / CIRCUIT_LOCK_REL_PATH

        with acquire_kernel_lock(lock_path, wait_budget_s=2.0, anchor_root=root_path):
            doc = _load_circuit_doc(circuit_path, ts_now)
            entry = _normalize_route_entry(doc["routes"].get(route_key), ts_now)
            state_before = entry["state"]

            if state_before == "HALF_OPEN":
                active_lease = entry.get("probe_lease_id")
                if active_lease and lease_id != active_lease:
                    return {
                        "state_before": "HALF_OPEN",
                        "state_after": "HALF_OPEN",
                        "open_until": float(entry.get("open_until", 0.0)),
                        "ignored_stale_lease": True,
                    }

            prob = (problem or "").strip().lower()
            if status == 200 and exit_code == 0:
                entry["state"] = "CLOSED"
                entry["open_until"] = 0.0
                entry["prior_open_kind"] = None
                entry["probe_lease_id"] = None
                entry["probe_lease_until"] = 0.0
                entry["failure_timestamps"] = []
                entry["last_problem"] = None
            elif status in (400, 403, 422):
                # Client/policy errors never trip a CLOSED circuit; during HALF_OPEN restore prior open state.
                if state_before == "HALF_OPEN":
                    prior = entry.get("prior_open_kind") or "OPEN_OFFLINE"
                    ttl = CB_QUOTA_MIN_TTL_S if prior == "OPEN_QUOTA" else CB_OFFLINE_TTL_S
                    entry["state"] = prior
                    entry["open_until"] = ts_now + ttl
                    entry["probe_lease_id"] = None
                    entry["probe_lease_until"] = 0.0
                entry["last_problem"] = prob or entry.get("last_problem")
            elif status == 429 or prob == "quota-exhausted":
                raw_ttl = float(retry_after_sec) if retry_after_sec is not None else CB_QUOTA_MIN_TTL_S
                ttl = min(CB_QUOTA_MAX_TTL_S, max(CB_QUOTA_MIN_TTL_S, raw_ttl))
                entry["state"] = "OPEN_QUOTA"
                entry["prior_open_kind"] = "OPEN_QUOTA"
                entry["open_until"] = ts_now + ttl
                entry["probe_lease_id"] = None
                entry["probe_lease_until"] = 0.0
                entry["failure_timestamps"] = []
                entry["last_problem"] = prob or "quota-exhausted"
            elif (
                status == 401
                or is_local_or_binary
                or prob in {"binary-unavailable", "local-server-offline", "authentication-unavailable", "provider-unavailable"}
            ):
                entry["state"] = "OPEN_OFFLINE"
                entry["prior_open_kind"] = "OPEN_OFFLINE"
                entry["open_until"] = ts_now + CB_OFFLINE_TTL_S
                entry["probe_lease_id"] = None
                entry["probe_lease_until"] = 0.0
                entry["failure_timestamps"] = []
                entry["last_problem"] = prob or "provider-unavailable"
            elif status in (408, 502, 503, 504) or exit_code in (2, 3):
                if state_before == "HALF_OPEN":
                    entry["state"] = "OPEN_OFFLINE"
                    entry["prior_open_kind"] = "OPEN_OFFLINE"
                    entry["open_until"] = ts_now + CB_OFFLINE_TTL_S
                    entry["probe_lease_id"] = None
                    entry["probe_lease_until"] = 0.0
                    entry["failure_timestamps"] = []
                else:
                    ts_list = list(entry["failure_timestamps"])
                    ts_list.append(ts_now)
                    entry["failure_timestamps"] = ts_list[-16:]
                    if len(ts_list) >= CB_REMOTE_FAILURE_THRESHOLD:
                        entry["state"] = "OPEN_OFFLINE"
                        entry["prior_open_kind"] = "OPEN_OFFLINE"
                        entry["open_until"] = ts_now + CB_OFFLINE_TTL_S
                        entry["failure_timestamps"] = []
                entry["last_problem"] = prob or f"http-{status}"

            entry["updated_utc"] = utc_now_iso()
            doc["routes"][route_key] = entry
            _save_circuit_doc_atomic(circuit_path, doc, root_path)
            return {
                "state_before": state_before,
                "state_after": entry["state"],
                "open_until": float(entry.get("open_until", 0.0)),
            }
    except Exception:
        return {"state_before": "CLOSED", "state_after": "CLOSED", "open_until": 0.0}


def cb_read_all_routes(repo_root: Path | None, *, now: float | None = None) -> dict[str, Any]:
    """Read-only snapshot of all persisted circuit-breaker routes (never creates or mutates files)."""
    if repo_root is None:
        return {"schema_version": 1, "routes": {}}
    ts_now = time.time() if now is None else float(now)
    root_path = Path(repo_root)
    circuit_path = root_path / CIRCUIT_REL_PATH
    try:
        doc = _load_circuit_doc(circuit_path, ts_now)
    except Exception:
        return {"schema_version": 1, "routes": {}}
    out_routes: dict[str, Any] = {}
    for rk, entry in sorted(doc["routes"].items()):
        open_until = float(entry.get("open_until", 0.0))
        rem = max(0, int(math.ceil(open_until - ts_now))) if open_until > ts_now else 0
        out_routes[rk] = {
            "state": entry["state"],
            "remaining_ttl_sec": rem,
            "last_problem": entry.get("last_problem"),
            "updated_utc": entry.get("updated_utc"),
        }
    return {"schema_version": 1, "routes": out_routes}
