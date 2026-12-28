from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import os
import re
from pathlib import Path

from common import BRAIN_APP_VARIANTS, check_secret_in_content, normalize_path
from policies._shared import (
    ADMIN_SHARE_NAME_RE,
    BLANKET_WILDCARD_SEGMENTS,
    NT_DEVICE_PREFIX_RE,
    PS_FILESYSTEM_PREFIX_RE,
    PS_REGISTRY_PROVIDER_RE,
    VCS_INTERNAL_NAMES,
    VCS_SHORTNAME_RE,
    WINDOWS_RESERVED_DEVICE_STEMS,
    _is_safe_conversation_id,
)

def _is_loopback_host(host: str) -> bool:
    import ipaddress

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
        import urllib.parse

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
        import urllib.parse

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

    import urllib.parse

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
            import stat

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
