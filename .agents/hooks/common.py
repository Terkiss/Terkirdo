import sys

sys.dont_write_bytecode = True

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

shutil.rmtree(Path(__file__).resolve().parent / "__pycache__", ignore_errors=True)

VALID_PRE_TOOL_DECISIONS = frozenset({"allow", "deny", "ask", "force_ask"})

SECRET_PATTERNS = [
    (
        r"(?i)(api[_-]?key|secret_key|auth_token|access_token|password)\s*[:=]\s*(?:['\"][A-Za-z0-9_\-\.]{10,}|[A-Za-z0-9_\-]{10,}(?![A-Za-z0-9_\-\.\(\[]))",
        "possible secret literal",
    ),
    (r"AIza[0-9A-Za-z\-_]{10,}", "possible Google API key"),
    (r"sk-[A-Za-z0-9_\-]{10,}", "possible OpenAI/API key"),
    (r"ghp_[A-Za-z0-9]{10,}", "possible GitHub personal access token"),
    (r"xoxb-[A-Za-z0-9\-]{10,}", "possible Slack bot token"),
]

class HookPayloadError(ValueError):
    """Raised when hook stdin cannot be decoded or is not a JSON object."""


def log_stderr(message: str) -> None:
    line = f"[harness-debug] {message}\n"
    try:
        sys.stderr.write(line)
        sys.stderr.flush()
    except UnicodeEncodeError:
        try:
            buf = getattr(sys.stderr, "buffer", None)
            if buf is not None:
                buf.write(line.encode("utf-8", errors="backslashreplace"))
                buf.flush()
            else:
                enc = getattr(sys.stderr, "encoding", None) or "ascii"
                safe = line.encode(enc, errors="backslashreplace").decode(enc, errors="replace")
                sys.stderr.write(safe)
                sys.stderr.flush()
        except Exception:
            pass
    except OSError:
        pass
    except Exception:
        pass


def _read_stdin_utf8() -> str:
    buf = getattr(sys.stdin, "buffer", None)
    if buf is not None:
        raw_bytes = buf.read()
        if isinstance(raw_bytes, str):
            return raw_bytes[1:] if raw_bytes.startswith("\ufeff") else raw_bytes
        return bytes(raw_bytes).decode("utf-8-sig")
    raw_text = sys.stdin.read()
    if raw_text.startswith("\ufeff"):
        return raw_text[1:]
    return raw_text


def load_input_strict() -> Dict[str, Any]:
    try:
        raw = _read_stdin_utf8()
    except Exception as e:
        log_stderr(f"Error decoding stdin UTF-8: {e}")
        raise HookPayloadError(f"Invalid UTF-8 stdin payload: {e}") from e
    if not isinstance(raw, str) or not raw.strip():
        log_stderr("Empty input payload received.")
        raise HookPayloadError("Empty stdin payload received.")
    try:
        data = json.loads(raw)
    except Exception as e:
        log_stderr(f"Error parsing input JSON: {e}")
        raise HookPayloadError(f"Malformed JSON stdin payload: {e}") from e
    if not isinstance(data, dict):
        log_stderr(f"Input is not a JSON object: {type(data)}")
        raise HookPayloadError(f"JSON root must be an object, got {type(data).__name__}.")
    return data


def load_input() -> Dict[str, Any]:
    try:
        raw = _read_stdin_utf8()
        if not raw.strip():
            log_stderr("Empty input payload received.")
            return {}
        data = json.loads(raw)
        if not isinstance(data, dict):
            log_stderr(f"Input is not a JSON object: {type(data)}")
            return {"raw": data}
        return data
    except Exception as e:
        log_stderr(f"Error parsing input JSON: {e}")
        return {"error": str(e)}


def respond_json(decision_data: Dict[str, Any]) -> None:
    output = json.dumps(decision_data, ensure_ascii=True) + "\n"
    buf = getattr(sys.stdout, "buffer", None)
    if buf is not None:
        try:
            sys.stdout.flush()
        except Exception:
            pass
        buf.write(output.encode("ascii"))
        buf.flush()
    else:
        sys.stdout.write(output)
        sys.stdout.flush()
    sys.exit(0)


def respond_pre_tool_decision(decision: str, reason: str = "") -> None:
    raw_reason = reason if isinstance(reason, str) else ("" if reason is None else str(reason))
    if not isinstance(decision, str) or decision not in VALID_PRE_TOOL_DECISIONS:
        final_decision = "deny"
        final_reason = (
            raw_reason
            if raw_reason.strip()
            else f"Fail-closed PreToolUse guard: invalid or omitted decision {decision!r} coerced to 'deny'."
        )
    else:
        final_decision = decision
        if final_decision != "allow" and not raw_reason.strip():
            final_reason = f"PreToolUse policy returned '{final_decision}'."
        else:
            final_reason = raw_reason
    respond_json({"decision": final_decision, "reason": final_reason})

def normalize_path(path_str: str) -> str:
    if not path_str:
        return ""
    norm = os.path.normpath(path_str)
    return norm.replace('\\', '/')

def unwrap_customization_dir(path: Path) -> Path:
    p = Path(path)
    if not p.is_absolute():
        p = Path(os.path.abspath(str(p)))
    if p.name.lower() == "hooks" and p.parent.name.lower() in {".agents", ".agent"}:
        return p.parent.parent
    if p.name.lower() in {".agents", ".agent"}:
        return p.parent
    return p


def _is_jj_root(cand: Path) -> bool:
    try:
        jj_dir = Path(cand) / ".jj"
        return jj_dir.is_dir() and (
            (jj_dir / "repo").exists() or (jj_dir / "working_copy").is_dir()
        )
    except OSError:
        return False


def _find_closest_jj_root_before_git(start_dir: Path) -> Optional[Path]:
    base = Path(start_dir)
    if not base.is_absolute():
        base = Path(os.path.abspath(str(base)))
    for cand in (base, *base.parents):
        try:
            has_git = (cand / ".git").exists()
        except OSError:
            has_git = False
        if has_git:
            return None
        if _is_jj_root(cand):
            return cand
    return None


def find_repo_root() -> Path:
    cwd = Path.cwd()
    jj_root = _find_closest_jj_root_before_git(cwd)
    if jj_root is not None:
        return unwrap_customization_dir(jj_root)
    try:
        out = subprocess.check_output(
            ["git", "-c", "core.fsmonitor=false", "rev-parse", "--show-toplevel"],
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        ).strip()
        if out:
            return Path(out)
    except Exception:
        pass
    return cwd


def resolve_repo_root(payload: Dict[str, Any]) -> Path:
    if isinstance(payload, dict):
        cwd_val = payload.get("cwd")
        if isinstance(cwd_val, str) and cwd_val.strip():
            cwd_path = Path(cwd_val.strip())
            if not cwd_path.is_absolute():
                cwd_path = Path(os.path.abspath(str(cwd_path)))
            if cwd_path.is_dir():
                jj_root = _find_closest_jj_root_before_git(cwd_path)
                if jj_root is not None:
                    return unwrap_customization_dir(jj_root)
                try:
                    out = subprocess.check_output(
                        ["git", "-c", "core.fsmonitor=false", "rev-parse", "--show-toplevel"],
                        cwd=cwd_path,
                        stderr=subprocess.DEVNULL,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=15,
                    ).strip()
                    if out:
                        return unwrap_customization_dir(Path(out))
                except Exception:
                    pass
                return unwrap_customization_dir(cwd_path)
    return unwrap_customization_dir(find_repo_root())

def check_secret_in_content(content: str) -> str:
    for pattern, reason in SECRET_PATTERNS:
        if re.search(pattern, content):
            return reason
    return ""
