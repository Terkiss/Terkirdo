from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import os
import re
from pathlib import Path

_pycache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "__pycache__")
if os.path.isdir(_pycache_dir):
    import shutil

    shutil.rmtree(_pycache_dir, ignore_errors=True)

_DECISION_EMITTED: bool = False

VALID_PRE_TOOL_DECISIONS = frozenset({"allow", "deny", "ask", "force_ask"})
BRAIN_APP_VARIANTS = ("antigravity-cli", "antigravity", "antigravity-ide")
_SYMLINK_OR_JUNCTION_REPARSE_TAGS = (0, 0xA0000003, 0xA000000C)


def _is_symlink_or_junction(p: Path) -> bool:
    path_obj = p if isinstance(p, Path) else Path(p)
    try:
        if path_obj.is_symlink():
            return True
    except OSError:
        return True
    if hasattr(os.path, "isjunction"):
        try:
            if os.path.isjunction(path_obj):
                return True
        except OSError:
            return True
    try:
        st = os.lstat(path_obj)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return bool(getattr(st, "st_file_attributes", 0) & 0x400) and getattr(
        st, "st_reparse_tag", 0
    ) in _SYMLINK_OR_JUNCTION_REPARSE_TAGS


def _split_raw_path_root_and_segments(raw_path: Path | str) -> tuple[str, list[str]]:
    s = str(raw_path).strip()
    if not s:
        return "", []
    if not os.path.isabs(s) and not re.match(r"^[A-Za-z]:[/\\]", s) and not s.startswith(("/", "\\")):
        try:
            cwd_s = os.getcwd()
        except OSError:
            cwd_s = ""
        if cwd_s:
            sep = "\\" if os.name == "nt" else "/"
            s = cwd_s.rstrip("/\\") + sep + s
    s_slash = s.replace("\\", "/")
    if s_slash.startswith("//") and not s_slash.startswith("///"):
        parts = [p for p in s_slash[2:].split("/") if p]
        if len(parts) >= 2:
            return "//" + parts[0] + "/" + parts[1], [p for p in parts[2:] if p != "."]
        return "//" + "/".join(parts), []
    m_drv = re.match(r"^([A-Za-z]:)(?:/(.*))?$", s_slash)
    if m_drv:
        root = m_drv.group(1) + "/"
        tail = m_drv.group(2) or ""
        return root, [p for p in tail.split("/") if p and p != "."]
    if s_slash.startswith("/"):
        return "/", [p for p in s_slash.lstrip("/").split("/") if p and p != "."]
    return "", [p for p in s_slash.split("/") if p and p != "."]


def _join_raw_root_and_stack(root: str, stack: list[str]) -> Path:
    if not stack:
        return Path(root or ".")
    if root.endswith("/"):
        return Path(root + "/".join(stack))
    if root:
        return Path(root + "/" + "/".join(stack))
    return Path("/".join(stack))


def _is_brain_scratch_dir_shape(cand: Path) -> bool:
    if cand.name.lower() != "scratch":
        return False
    conv_dir = cand.parent
    brain_dir = conv_dir.parent
    variant_dir = brain_dir.parent
    gemini_dir = variant_dir.parent
    variants_low = {v.lower() for v in BRAIN_APP_VARIANTS}
    return (
        bool(conv_dir.name)
        and conv_dir.name not in {".", ".."}
        and brain_dir.name.lower() == "brain"
        and variant_dir.name.lower() in variants_low
        and gemini_dir.name.lower() == ".gemini"
    )


def _same_norm_path_common(a: Path | str, b: Path | str) -> bool:
    a_norm = normalize_path(os.path.abspath(str(a))).rstrip("/")
    b_norm = normalize_path(os.path.abspath(str(b))).rstrip("/")
    if os.name == "nt":
        return bool(a_norm) and a_norm.lower() == b_norm.lower()
    return bool(a_norm) and a_norm == b_norm


def _has_reparse_at_or_below(raw_path: Path | str, anchor: Path) -> bool:
    if _is_symlink_or_junction(anchor):
        return True
    root, segs = _split_raw_path_root_and_segments(raw_path)
    stack: list[str] = []
    for seg in segs:
        if seg == "..":
            if stack:
                stack.pop()
            continue
        stack.append(seg)
        cur = _join_raw_root_and_stack(root, stack)
        if _path_is_same_or_descendant(cur, anchor):
            if _is_symlink_or_junction(cur):
                return True
    abs_p = Path(os.path.abspath(str(raw_path)))
    if _path_is_same_or_descendant(abs_p, anchor):
        for cand in (abs_p, *abs_p.parents):
            if _is_symlink_or_junction(cand):
                return True
            if _same_norm_path_common(cand, anchor):
                break
            if not _path_is_same_or_descendant(cand, anchor):
                break
    return False


def _find_lexical_scratch_ancestor(
    raw_path: Path | str, payload: dict | None = None
) -> Path | None:
    art_scratch_lex: Path | None = None
    if isinstance(payload, dict):
        art_val = payload.get("artifactDirectoryPath")
        if isinstance(art_val, str) and art_val.strip():
            art_scratch_lex = Path(os.path.abspath(art_val.strip())) / "scratch"

    abs_p = Path(os.path.abspath(str(raw_path)))
    for cand in (abs_p, *abs_p.parents):
        if _is_brain_scratch_dir_shape(cand):
            return cand
        if art_scratch_lex is not None and _same_norm_path_common(cand, art_scratch_lex):
            return art_scratch_lex

    root, segs = _split_raw_path_root_and_segments(raw_path)
    stack: list[str] = []
    for seg in segs:
        if seg == "..":
            if stack:
                stack.pop()
            continue
        stack.append(seg)
        cur = _join_raw_root_and_stack(root, stack)
        if _is_brain_scratch_dir_shape(cur):
            return cur
        if art_scratch_lex is not None and _same_norm_path_common(cur, art_scratch_lex):
            return art_scratch_lex
    return None


def _find_reparse_tainted_scratch_root(
    raw_path: Path | str, payload: dict | None = None
) -> Path | None:
    art_scratch_lex: Path | None = None
    if isinstance(payload, dict):
        art_val = payload.get("artifactDirectoryPath")
        if isinstance(art_val, str) and art_val.strip():
            art_scratch_lex = Path(os.path.abspath(art_val.strip())) / "scratch"

    root, segs = _split_raw_path_root_and_segments(raw_path)
    stack: list[str] = []
    active_scratch: Path | None = None
    for seg in segs:
        if seg == "..":
            if stack:
                stack.pop()
            continue
        stack.append(seg)
        cur = _join_raw_root_and_stack(root, stack)
        is_scratch_root = _is_brain_scratch_dir_shape(cur) or (
            art_scratch_lex is not None and _same_norm_path_common(cur, art_scratch_lex)
        )
        if is_scratch_root:
            active_scratch = cur
            if _is_symlink_or_junction(cur):
                return cur
        elif active_scratch is not None and _path_is_same_or_descendant(cur, active_scratch):
            if _is_symlink_or_junction(cur):
                return active_scratch

    lex_scratch = _find_lexical_scratch_ancestor(raw_path, payload=payload)
    if lex_scratch is not None and _has_reparse_at_or_below(raw_path, lex_scratch):
        return lex_scratch
    return None


def _safe_scratch_ceiling_dir(tainted_scratch: Path) -> Path:
    if _is_symlink_or_junction(tainted_scratch):
        return unwrap_customization_dir(tainted_scratch.parent)
    return unwrap_customization_dir(tainted_scratch)


def _get_subprocess():
    mod = globals().get("subprocess")
    if mod is not None:
        return mod
    import subprocess as _sp

    globals()["subprocess"] = _sp
    return _sp


def __getattr__(name: str):
    if name == "subprocess":
        return _get_subprocess()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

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


def load_input_strict() -> dict:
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


def load_input() -> dict:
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


def respond_json(decision_data: dict) -> None:
    global _DECISION_EMITTED
    output = json.dumps(decision_data, ensure_ascii=True, allow_nan=False) + "\n"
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
    _DECISION_EMITTED = True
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


def _has_direct_vcs_marker(cand: Path) -> bool:
    try:
        if (Path(cand) / ".git").exists() or _is_jj_root(cand):
            return True
    except OSError:
        pass
    try:
        resolved = Path(cand).resolve(strict=False)
        if (resolved / ".git").exists() or _is_jj_root(resolved):
            return True
    except OSError:
        pass
    return False


def _match_brain_scratch_ancestor(start_path: Path) -> Path | None:
    raw_str = str(start_path)
    abs_path = Path(os.path.abspath(raw_str))
    matched_cand: Path | None = None
    for cand in (abs_path, *abs_path.parents):
        if _is_brain_scratch_dir_shape(cand):
            matched_cand = cand
            break
    if matched_cand is None:
        return None
    if _has_reparse_at_or_below(raw_str, matched_cand):
        return None
    for cand in (abs_path, *abs_path.parents):
        if _has_direct_vcs_marker(cand):
            return None
        if _same_norm_path_common(cand, matched_cand):
            break
    return matched_cand


def _path_is_same_or_descendant(child: Path, root_cand: Path) -> bool:
    c_norm = normalize_path(os.path.abspath(str(child))).rstrip("/")
    r_norm = normalize_path(os.path.abspath(str(root_cand))).rstrip("/")
    if os.name == "nt":
        c_norm = c_norm.lower()
        r_norm = r_norm.lower()
    return bool(r_norm) and (c_norm == r_norm or c_norm.startswith(r_norm + "/"))


def _payload_has_non_empty_workspace(payload: dict | None) -> bool:
    if not isinstance(payload, dict):
        return False
    ws_raw = payload.get("workspacePaths")
    if not isinstance(ws_raw, list):
        return False
    for entry in ws_raw:
        if isinstance(entry, str) and entry.strip():
            return True
        if isinstance(entry, dict) and str(entry.get("path") or entry.get("uri") or "").strip():
            return True
    return False


def _decode_workspace_entry_to_path_str(entry: object) -> str:
    raw = ""
    if isinstance(entry, str):
        raw = entry.strip()
    elif isinstance(entry, dict):
        val = entry.get("path") or entry.get("uri") or ""
        if isinstance(val, str):
            raw = val.strip()
    if not raw or "\x00" in raw or "%00" in raw.lower():
        return ""
    if not raw.lower().startswith(("file://", "file:/")):
        return raw
    import urllib.parse

    try:
        parsed = urllib.parse.urlsplit(raw)
        netloc = urllib.parse.unquote(parsed.netloc)
        upath = urllib.parse.unquote(parsed.path)
    except Exception:
        return ""
    if "\x00" in netloc or "\x00" in upath:
        return ""
    netloc_low = netloc.lower().rstrip(".")
    if netloc_low in ("", "localhost"):
        m_drv = re.match(r"^/+([A-Za-z])[:|]([/\\].*)?$", upath)
        if m_drv:
            return f"{m_drv.group(1)}:{m_drv.group(2) or '/'}"
        return upath
    if len(netloc) == 2 and netloc[0].isalpha() and netloc[1] in (":", "|") and os.name == "nt":
        return f"{netloc[0]}:{upath or '/'}"
    return f"//{netloc}{upath}" if upath else ""


def _extract_first_existing_workspace_dir(payload: dict) -> Path | None:
    ws_raw = payload.get("workspacePaths")
    if not isinstance(ws_raw, list):
        return None
    for entry in ws_raw:
        wp_str = _decode_workspace_entry_to_path_str(entry)
        if not wp_str:
            continue
        wp_path = Path(wp_str)
        if not wp_path.is_absolute():
            wp_path = Path(os.path.abspath(str(wp_path)))
        if wp_path.is_dir():
            return wp_path
    return None


def _has_vcs_between_child_and_root(child: Path, anc_root: Path) -> bool:
    for cand in (child, *child.parents):
        if _path_is_same_or_descendant(anc_root, cand) and not _path_is_same_or_descendant(cand, anc_root):
            break
        if _has_direct_vcs_marker(cand):
            return True
        c_norm = normalize_path(os.path.abspath(str(cand))).rstrip("/")
        r_norm = normalize_path(os.path.abspath(str(anc_root))).rstrip("/")
        if (c_norm.lower() == r_norm.lower()) if os.name == "nt" else (c_norm == r_norm):
            break
    return False


def _match_artifact_scratch_ancestor(
    base_lex: Path,
    base_res: Path,
    payload: dict | None,
    raw_path: Path | str | None = None,
) -> Path | None:
    if not isinstance(payload, dict):
        return None
    art_val = payload.get("artifactDirectoryPath")
    if not isinstance(art_val, str) or not art_val.strip():
        return None
    art_scratch_lex = Path(os.path.abspath(art_val.strip())) / "scratch"
    if _is_symlink_or_junction(art_scratch_lex):
        return None
    try:
        art_scratch_res = art_scratch_lex.resolve(strict=False)
    except OSError:
        art_scratch_res = art_scratch_lex
    raw_src = raw_path if raw_path is not None else base_lex
    if _path_is_same_or_descendant(base_lex, art_scratch_lex):
        if _has_reparse_at_or_below(raw_src, art_scratch_lex):
            return None
        if _has_direct_vcs_marker(art_scratch_lex) or _has_vcs_between_child_and_root(
            base_lex, art_scratch_lex
        ):
            return None
        return art_scratch_lex
    if _has_reparse_at_or_below(raw_src, art_scratch_lex):
        return None
    if _is_symlink_or_junction(art_scratch_res):
        return None
    if _has_direct_vcs_marker(art_scratch_res):
        return None
    if _path_is_same_or_descendant(base_res, art_scratch_res):
        if _has_reparse_at_or_below(base_res, art_scratch_res):
            return None
        if not _has_vcs_between_child_and_root(base_res, art_scratch_res):
            return art_scratch_res
    return None


def _is_non_vcs_scratch_location(
    path: Path, payload: dict | None = None
) -> bool:
    if _find_reparse_tainted_scratch_root(path, payload=payload) is not None:
        return False
    base_lex = Path(os.path.abspath(str(path)))
    try:
        base_res = Path(path).resolve(strict=False)
    except OSError:
        base_res = base_lex
    if _match_brain_scratch_ancestor(Path(path)) is not None:
        return True
    if _match_brain_scratch_ancestor(base_res) is not None:
        return True
    if _match_artifact_scratch_ancestor(base_lex, base_res, payload, raw_path=path) is not None:
        return True
    return False


def _find_isolated_brain_scratch_root(
    path: Path, payload: dict | None = None
) -> Path | None:
    if isinstance(payload, dict) and _payload_has_non_empty_workspace(payload):
        return None

    if _find_reparse_tainted_scratch_root(path, payload=payload) is not None:
        return None

    raw_path = Path(path)
    base_lex = Path(os.path.abspath(str(raw_path)))
    try:
        base_res = raw_path.resolve(strict=False)
    except OSError:
        base_res = base_lex

    lex_hit = _match_brain_scratch_ancestor(raw_path)
    if lex_hit is not None:
        return lex_hit
    res_hit = _match_brain_scratch_ancestor(base_res)
    if res_hit is not None:
        return res_hit

    art_hit = _match_artifact_scratch_ancestor(base_lex, base_res, payload, raw_path=raw_path)
    if art_hit is not None:
        return art_hit

    return None


def _is_isolated_brain_scratch_dir(
    path: Path, payload: dict | None = None
) -> bool:
    return _find_isolated_brain_scratch_root(path, payload=payload) is not None


def _find_closest_jj_root_before_git(start_dir: Path) -> Path | None:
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
    tainted_scratch = _find_reparse_tainted_scratch_root(cwd)
    if tainted_scratch is not None:
        return _safe_scratch_ceiling_dir(tainted_scratch)
    scratch_root = _find_isolated_brain_scratch_root(cwd)
    if scratch_root is not None:
        return unwrap_customization_dir(scratch_root)
    jj_root = _find_closest_jj_root_before_git(cwd)
    if jj_root is not None:
        return unwrap_customization_dir(jj_root)
    try:
        sp = _get_subprocess()
        out = sp.check_output(
            ["git", "-c", "core.fsmonitor=false", "rev-parse", "--show-toplevel"],
            stderr=sp.DEVNULL,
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


def _resolve_vcs_or_dir_root(dir_path: Path) -> Path:
    jj_root = _find_closest_jj_root_before_git(dir_path)
    if jj_root is not None:
        return unwrap_customization_dir(jj_root)
    try:
        sp = _get_subprocess()
        out = sp.check_output(
            ["git", "-c", "core.fsmonitor=false", "rev-parse", "--show-toplevel"],
            cwd=dir_path,
            stderr=sp.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        ).strip()
        if out:
            return unwrap_customization_dir(Path(out))
    except Exception:
        pass
    return unwrap_customization_dir(dir_path)


def resolve_repo_root(payload: dict) -> Path:
    if isinstance(payload, dict):
        has_attached_ws = _payload_has_non_empty_workspace(payload)
        cwd_val = payload.get("cwd")
        if isinstance(cwd_val, str) and cwd_val.strip():
            raw_cwd_str = cwd_val.strip()
            raw_cwd_path = Path(raw_cwd_str)
            cwd_path = (
                raw_cwd_path
                if raw_cwd_path.is_absolute()
                else Path(os.path.abspath(raw_cwd_str))
            )
            tainted_scratch = _find_reparse_tainted_scratch_root(raw_cwd_str, payload=payload)
            if tainted_scratch is not None:
                if has_attached_ws:
                    ws_dir = _extract_first_existing_workspace_dir(payload)
                    if ws_dir is not None:
                        return _resolve_vcs_or_dir_root(ws_dir)
                return _safe_scratch_ceiling_dir(tainted_scratch)
            scratch_root = _find_isolated_brain_scratch_root(raw_cwd_path, payload=payload)
            if scratch_root is not None:
                return unwrap_customization_dir(scratch_root)
            if has_attached_ws and _is_non_vcs_scratch_location(raw_cwd_path, payload=payload):
                ws_dir = _extract_first_existing_workspace_dir(payload)
                if ws_dir is not None:
                    return _resolve_vcs_or_dir_root(ws_dir)
            if cwd_path.is_dir():
                return _resolve_vcs_or_dir_root(cwd_path)
        else:
            cur_cwd = Path.cwd()
            tainted_cwd = _find_reparse_tainted_scratch_root(cur_cwd, payload=payload)
            if tainted_cwd is not None:
                if has_attached_ws:
                    ws_dir = _extract_first_existing_workspace_dir(payload)
                    if ws_dir is not None:
                        return _resolve_vcs_or_dir_root(ws_dir)
                return _safe_scratch_ceiling_dir(tainted_cwd)
            scratch_cwd = _find_isolated_brain_scratch_root(cur_cwd, payload=payload)
            if scratch_cwd is not None:
                return unwrap_customization_dir(scratch_cwd)
            if has_attached_ws:
                ws_dir = _extract_first_existing_workspace_dir(payload)
                if ws_dir is not None:
                    return _resolve_vcs_or_dir_root(ws_dir)
    return unwrap_customization_dir(find_repo_root())

def check_secret_in_content(content: str) -> str:
    for pattern, reason in SECRET_PATTERNS:
        if re.search(pattern, content):
            return reason
    return ""
