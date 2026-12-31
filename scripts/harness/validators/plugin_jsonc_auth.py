import sys

sys.dont_write_bytecode = True

import json
import math
import os
import re
import stat
from pathlib import Path

from validators.mcp_http import (
    _format_safe_header_name_diag,
    validate_mcp_server_http_security,
)
from validators.workspace_includes import (
    _check_containment,
    _check_reparse,
    _resolve_clean,
)

VALID_PLUGIN_AUTH_PROVIDER_TYPES = frozenset({"oauth2", "api_key", "ssoproxy"})
VALID_PLUGIN_AUTH_TOP_KEYS = frozenset({"providers"})
VALID_PLUGIN_AUTH_PROVIDER_KEYS = frozenset(
    {
        "type",
        "domains",
        "clis",
        "oauth2",
        "apiKey",
        "api_key",
        "ssoProxy",
        "ssoproxy",
        "delivery",
        "env",
        "headers",
        "header",
        "identity",
        "displayName",
        "description",
    }
)
MAX_PLUGIN_THEME_BYTES = 1048576

_IMPORT_MANIFEST_PROVENANCE_KEYS = frozenset({"source", "sourceUrl", "repository"})
_ISO8601_TIMESTAMP_RE = re.compile(
    r"\A\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})\Z"
)
_WIN_DRIVE_PREFIX_RE = re.compile(r"\A[A-Za-z]:[/\\]")

_FORBIDDEN_STRICT_BOMS: tuple[tuple[bytes, str], ...] = (
    (b"\xef\xbb\xbf", "UTF-8 BOM"),
    (b"\xff\xfe\x00\x00", "UTF-32 LE BOM"),
    (b"\x00\x00\xfe\xff", "UTF-32 BE BOM"),
    (b"\xff\xfe", "UTF-16 LE BOM"),
    (b"\xfe\xff", "UTF-16 BE BOM"),
)


def _reject_json_constant(token: str) -> object:
    raise ValueError(f"non-standard JSON constant {token!r} is prohibited by RFC 8259")


def _parse_finite_float(raw: str) -> float:
    val = float(raw)
    if not math.isfinite(val):
        raise ValueError("non-finite floating-point overflow literal is prohibited by RFC 8259")
    return val


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {}
    for key, val in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON object key {key!r} is prohibited")
        out[key] = val
    return out


def _has_lone_surrogate_str(text: str) -> bool:
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def _assert_no_lone_surrogates(obj: object, label: str) -> None:
    stack: list[object] = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, str):
            if _has_lone_surrogate_str(cur):
                raise ValueError(f"{label}: lone UTF-16 surrogate code point is prohibited by RFC 8259")
        elif isinstance(cur, dict):
            for k, v in cur.items():
                if isinstance(k, str) and _has_lone_surrogate_str(k):
                    raise ValueError(
                        f"{label}: lone UTF-16 surrogate code point in object key is prohibited by RFC 8259"
                    )
                stack.append(v)
        elif isinstance(cur, list):
            stack.extend(cur)


def loads_strict_rfc8259_bytes(
    raw_bytes: bytes,
    *,
    label: str = "<json>",
    reject_duplicate_keys: bool = False,
) -> object:
    """Decode strict RFC 8259 JSON bytes, rejecting NUL, BOMs, non-finite numbers, lone surrogates, and optional duplicate keys."""
    if not isinstance(raw_bytes, (bytes, bytearray)):
        raise ValueError(f"{label}: expected raw bytes, got {type(raw_bytes).__name__}")
    data = bytes(raw_bytes)
    for bom_bytes, bom_name in _FORBIDDEN_STRICT_BOMS:
        if data.startswith(bom_bytes):
            raise ValueError(f"{label}: {bom_name} is prohibited in strict RFC 8259 JSON")
    if b"\x00" in data:
        raise ValueError(f"{label}: embedded NUL byte prohibited in strict RFC 8259 JSON")
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label}: invalid UTF-8 encoding: {exc}") from exc
    if _has_lone_surrogate_str(text):
        raise ValueError(f"{label}: lone UTF-16 surrogate code point is prohibited by RFC 8259")

    kwargs: dict[str, object] = {
        "parse_constant": _reject_json_constant,
        "parse_float": _parse_finite_float,
    }
    if reject_duplicate_keys:
        kwargs["object_pairs_hook"] = _reject_duplicate_keys

    try:
        obj = json.loads(text, **kwargs)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(
            f"{label}: invalid strict RFC 8259 JSON (comments, trailing commas, non-finite numbers, "
            f"and duplicate keys are forbidden): {exc}"
        ) from exc

    _assert_no_lone_surrogates(obj, label)
    return obj


def parse_jsonc_bytes(raw_bytes: bytes, label: str = "<jsonc>") -> object:
    """Parse JSON with Comments (JSONC) and optional UTF-8 BOM using 100% Python stdlib."""
    if not isinstance(raw_bytes, (bytes, bytearray)):
        raise ValueError(f"{label}: expected raw bytes, got {type(raw_bytes).__name__}")
    data = bytes(raw_bytes)
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ValueError(f"{label}: UTF-16/UTF-32 BOM is prohibited in JSONC file")
    if b"\x00" in data:
        raise ValueError(f"{label}: embedded NUL byte prohibited in JSONC file")
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label}: invalid UTF-8 encoding: {exc}") from exc
    if _has_lone_surrogate_str(text):
        raise ValueError(f"{label}: lone UTF-16 surrogate code point is prohibited in JSONC file")

    no_comments_chars: list[str] = []
    in_string = False
    escape = False
    idx = 0
    n = len(text)
    while idx < n:
        ch = text[idx]
        if in_string:
            no_comments_chars.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            idx += 1
            continue

        if ch == '"':
            in_string = True
            no_comments_chars.append(ch)
            idx += 1
            continue

        if ch == "/" and idx + 1 < n:
            nxt = text[idx + 1]
            if nxt == "/":
                idx += 2
                while idx < n and text[idx] not in "\r\n":
                    idx += 1
                continue
            if nxt == "*":
                idx += 2
                closed = False
                while idx < n:
                    if text[idx] == "*" and idx + 1 < n and text[idx + 1] == "/":
                        idx += 2
                        no_comments_chars.append(" ")
                        closed = True
                        break
                    if text[idx] in "\r\n":
                        no_comments_chars.append(text[idx])
                    idx += 1
                if not closed:
                    raise ValueError(f"{label}: unclosed block comment '/*'")
                continue

        no_comments_chars.append(ch)
        idx += 1

    no_comments = "".join(no_comments_chars)
    m = len(no_comments)
    next_non_ws = [""] * m
    seen = ""
    for k in range(m - 1, -1, -1):
        next_non_ws[k] = seen
        if no_comments[k] not in " \t\r\n":
            seen = no_comments[k]

    cleaned_chars: list[str] = []
    in_string = False
    escape = False
    prev_non_ws = ""
    for k, ch in enumerate(no_comments):
        if in_string:
            cleaned_chars.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
                prev_non_ws = '"'
            continue

        if ch == '"':
            in_string = True
            cleaned_chars.append(ch)
            continue

        if (
            ch == ","
            and prev_non_ws
            and prev_non_ws not in "[{,:"
            and next_non_ws[k] in "}]"
        ):
            continue

        cleaned_chars.append(ch)
        if ch not in " \t\r\n":
            prev_non_ws = ch

    cleaned = "".join(cleaned_chars)
    try:
        obj = json.loads(
            cleaned,
            parse_constant=_reject_json_constant,
            parse_float=_parse_finite_float,
        )
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"{label}: invalid JSON/JSONC syntax: {exc}") from exc

    _assert_no_lone_surrogates(obj, label)
    return obj


def validate_plugin_auth_json_bytes(
    raw_bytes: bytes,
    label: str = "auth.json",
    *,
    require_plugin_schema: bool = True,
) -> list[str]:
    """Validate plugin auth.json using strict RFC 8259 JSON (no BOM, NUL, non-finite numbers, duplicate keys, or JSONC)."""
    try:
        obj = loads_strict_rfc8259_bytes(
            raw_bytes,
            label=label,
            reject_duplicate_keys=True,
        )
    except ValueError as exc:
        return [str(exc)]

    if not isinstance(obj, dict):
        return [f"{label}: must decode to a top-level JSON object (got {type(obj).__name__})"]

    errors: list[str] = []
    if require_plugin_schema or "providers" in obj:
        unknown_top = sorted(set(obj.keys()) - VALID_PLUGIN_AUTH_TOP_KEYS)
        if unknown_top:
            errors.append(
                f"{label}: unknown top-level key(s) {unknown_top}; allowed keys: {sorted(VALID_PLUGIN_AUTH_TOP_KEYS)}"
            )
        if "providers" not in obj:
            errors.append(f"{label}: missing required top-level 'providers' object")
            return errors
        providers = obj["providers"]
        if not isinstance(providers, dict) or not providers:
            errors.append(f"{label}: 'providers' must be a non-empty JSON object")
            return errors

        for prov_name, prov_cfg in providers.items():
            if not isinstance(prov_name, str) or not prov_name.strip():
                errors.append(f"{label}: provider key must be a non-empty string")
                continue
            if not isinstance(prov_cfg, dict):
                errors.append(
                    f"{label}: provider '{prov_name}' must be a JSON object (got {type(prov_cfg).__name__})"
                )
                continue
            unknown_prov = sorted(set(prov_cfg.keys()) - VALID_PLUGIN_AUTH_PROVIDER_KEYS)
            if unknown_prov:
                errors.append(
                    f"{label}: provider '{prov_name}' contains unknown key(s) {unknown_prov}"
                )
            domains = prov_cfg.get("domains")
            if not isinstance(domains, list) or not domains:
                errors.append(
                    f"{label}: provider '{prov_name}' must define a non-empty 'domains' list"
                )
            else:
                for d_idx, dom in enumerate(domains):
                    if (
                        not isinstance(dom, str)
                        or not dom.strip()
                        or any(ch.isspace() for ch in dom)
                        or "\x00" in dom
                    ):
                        errors.append(
                            f"{label}: provider '{prov_name}' domains[{d_idx}] must be a non-empty string without whitespace or NUL"
                        )
            prov_type = prov_cfg.get("type")
            if not isinstance(prov_type, str) or prov_type not in VALID_PLUGIN_AUTH_PROVIDER_TYPES:
                errors.append(
                    f"{label}: provider '{prov_name}' has invalid 'type' {prov_type!r}; "
                    f"must be one of {sorted(VALID_PLUGIN_AUTH_PROVIDER_TYPES)}"
                )

    return errors


def _validate_https_provenance_url(val: str, ctx_label: str) -> list[str]:
    import urllib.parse

    if (
        "\x00" in val
        or "%00" in val.lower()
        or any(ch.isspace() for ch in val)
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in val)
    ):
        return [
            f"{ctx_label}: provenance URL contains prohibited whitespace, NUL, or control characters"
        ]
    if "\\" in val:
        return [f"{ctx_label}: provenance URL must not contain backslashes"]
    try:
        parsed = urllib.parse.urlsplit(val)
    except ValueError:
        return [f"{ctx_label}: malformed provenance URL"]
    if parsed.scheme.lower() != "https":
        return [f"{ctx_label}: provenance URL must use 'https://' scheme"]
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        return [f"{ctx_label}: provenance URL must not contain embedded credentials"]
    if not parsed.netloc or not parsed.hostname:
        return [f"{ctx_label}: provenance URL is missing a valid host"]
    if not parsed.hostname.isascii():
        return [f"{ctx_label}: provenance URL hostname must be ASCII-only"]

    hostport = parsed.netloc
    if hostport.startswith("["):
        bracket_end = hostport.find("]")
        if bracket_end == -1:
            return [f"{ctx_label}: provenance URL has malformed IPv6 host syntax"]
        remainder = hostport[bracket_end + 1 :]
        if remainder == ":" or (remainder and not remainder.startswith(":")):
            return [f"{ctx_label}: provenance URL has malformed host/port syntax"]
    elif ":" in hostport and hostport.rsplit(":", 1)[1] == "":
        return [f"{ctx_label}: provenance URL has an empty trailing port separator ':'"]

    try:
        port_val = parsed.port
    except ValueError:
        return [f"{ctx_label}: provenance URL has an invalid port number"]
    if port_val is not None and not (1 <= port_val <= 65535):
        return [f"{ctx_label}: provenance URL port must be between 1 and 65535"]

    raw_path = parsed.path
    dec_once = urllib.parse.unquote(raw_path)
    dec_twice = urllib.parse.unquote(dec_once)
    for candidate_path in (raw_path, dec_once, dec_twice):
        if "\x00" in candidate_path:
            return [f"{ctx_label}: provenance URL path contains prohibited NUL byte"]
        if "\\" in candidate_path:
            return [f"{ctx_label}: provenance URL path must not contain backslashes"]
        segs = [seg for seg in candidate_path.split("/") if seg != ""]
        if ".." in segs:
            return [f"{ctx_label}: provenance URL path must not contain '..' traversal"]
    return []


def _validate_import_manifest_string(
    val: str,
    ctx_label: str,
    *,
    allow_https_provenance: bool = False,
) -> list[str]:
    if "\x00" in val or "%00" in val.lower():
        return [f"{ctx_label}: contains prohibited NUL byte"]

    stripped = val.strip()
    low = stripped.lower()

    if allow_https_provenance and low.startswith("https://"):
        return _validate_https_provenance_url(val, ctx_label)

    if any(ord(ch) < 32 or ord(ch) == 127 for ch in val):
        return [f"{ctx_label}: contains prohibited control characters"]

    if low.startswith("file:") or "file://" in low:
        return [f"{ctx_label}: 'file:' URIs are prohibited in import manifest"]

    if allow_https_provenance and (low.startswith(("http://", "http:")) or "://" in low):
        return [
            f"{ctx_label}: provenance URL must use 'https://' scheme (non-HTTPS URI rejected)"
        ]

    if stripped.startswith(("\\\\", "//")) or "\\\\" in val or "//" in val:
        return [f"{ctx_label}: UNC or '//' paths are prohibited in import manifest"]

    norm_slash = val.replace("\\", "/")
    raw_segs = [seg for seg in norm_slash.split("/") if seg != ""]
    for seg in raw_segs:
        seg_clean = seg.split(":", 1)[0].rstrip(" ")
        if seg == ".." or seg_clean == "..":
            return [f"{ctx_label}: local path traversal '..' is prohibited in import manifest"]

    if ":" in val and not _ISO8601_TIMESTAMP_RE.fullmatch(stripped):
        remainder = _WIN_DRIVE_PREFIX_RE.sub("", stripped, count=1)
        if ":" in remainder:
            return [
                f"{ctx_label}: Windows Alternate Data Stream or prohibited ':' detected in import manifest"
            ]

    return []


def validate_import_manifest_json_bytes(
    raw_bytes: bytes,
    label: str = "import_manifest.json",
    *,
    max_bytes: int = MAX_PLUGIN_THEME_BYTES,
) -> list[str]:
    """Validate optional plugin import_manifest.json using strict RFC 8259 JSON and path/provenance guards."""
    if not isinstance(raw_bytes, (bytes, bytearray)):
        return [f"{label}: expected raw bytes, got {type(raw_bytes).__name__}"]
    data = bytes(raw_bytes)
    eff_max = max(1, int(max_bytes))
    if len(data) > eff_max:
        return [f"{label}: file size {len(data)} bytes exceeds {eff_max}-byte limit"]

    try:
        obj = loads_strict_rfc8259_bytes(
            data,
            label=label,
            reject_duplicate_keys=True,
        )
    except ValueError as exc:
        return [str(exc)]

    if not isinstance(obj, dict):
        return [f"{label}: must decode to a top-level JSON object (got {type(obj).__name__})"]

    errors: list[str] = []
    stack: list[tuple[object, str, bool]] = [(obj, label, False)]
    while stack:
        cur, cur_ctx, is_prov = stack.pop()
        if isinstance(cur, dict):
            for k, v in cur.items():
                if not isinstance(k, str):
                    continue
                safe_k = _format_safe_header_name_diag(k)
                errors.extend(
                    _validate_import_manifest_string(
                        k, f"{cur_ctx}['{safe_k}'] key", allow_https_provenance=False
                    )
                )
                child_is_prov = k in _IMPORT_MANIFEST_PROVENANCE_KEYS
                stack.append((v, f"{cur_ctx}['{safe_k}']", child_is_prov))
        elif isinstance(cur, list):
            for idx, item in enumerate(cur):
                stack.append((item, f"{cur_ctx}[{idx}]", False))
        elif isinstance(cur, str):
            errors.extend(
                _validate_import_manifest_string(
                    cur, cur_ctx, allow_https_provenance=is_prov
                )
            )

    return errors


def validate_optional_workspace_security_files(base_dir: Path | str) -> list[str]:
    base_root = Path(base_dir)
    resolved_base = _resolve_clean(base_root)
    errors: list[str] = []

    # Step A: Confine .antigravity-plugin and .gemini-plugin directories before reading nested files.
    rejected_plugin_dirs: set[str] = set()
    for dlabel, pdir in (
        (".antigravity-plugin", base_root / ".antigravity-plugin"),
        (".gemini-plugin", base_root / ".gemini-plugin"),
    ):
        try:
            present = os.path.lexists(pdir) or _check_reparse(pdir)
        except OSError:
            present = False
        if not present:
            continue
        dir_errs = _check_containment(
            pdir, resolved_base, dlabel, reject_any_reparse=True
        )
        if dir_errs:
            errors.extend(dir_errs)
            rejected_plugin_dirs.add(dlabel)
            continue
        if _check_reparse(pdir) or not pdir.is_dir():
            errors.append(f"{dlabel} must be a regular directory inside workspace boundary")
            rejected_plugin_dirs.add(dlabel)
            continue
        try:
            dir_st = os.lstat(pdir)
        except OSError as exc:
            errors.append(f"Failed to stat {dlabel}: {exc}")
            rejected_plugin_dirs.add(dlabel)
            continue
        if not stat.S_ISDIR(dir_st.st_mode) or bool(getattr(dir_st, "st_file_attributes", 0) & 0x400):
            errors.append(
                f"{dlabel} must be a regular non-reparse directory inside workspace boundary"
            )
            rejected_plugin_dirs.add(dlabel)

    # Step B: Optional MCP configs (including confined plugin MCP configs) + HTTP URL/header security.
    optional_mcp_files = (
        ("mcp_config.json", base_root / "mcp_config.json", None),
        ("mcp.json", base_root / "mcp.json", None),
        (".agents/mcp_config.json", base_root / ".agents" / "mcp_config.json", None),
        (".agents/mcp.json", base_root / ".agents" / "mcp.json", None),
        (
            ".antigravity-plugin/mcp_config.json",
            base_root / ".antigravity-plugin" / "mcp_config.json",
            ".antigravity-plugin",
        ),
        (
            ".gemini-plugin/mcp_config.json",
            base_root / ".gemini-plugin" / "mcp_config.json",
            ".gemini-plugin",
        ),
    )
    for rel_label, mcp_path, parent_pdir in optional_mcp_files:
        if parent_pdir and parent_pdir in rejected_plugin_dirs:
            continue
        try:
            present = os.path.lexists(mcp_path) or _check_reparse(mcp_path)
        except OSError:
            present = False
        if not present:
            continue
        c_errs = _check_containment(
            mcp_path, resolved_base, rel_label, reject_any_reparse=True
        )
        if c_errs:
            errors.extend(c_errs)
            continue
        if _check_reparse(mcp_path):
            errors.append(f"{rel_label} must be a regular file inside workspace boundary")
            continue
        try:
            st = os.lstat(mcp_path)
        except OSError as exc:
            errors.append(f"Failed to stat {rel_label}: {exc}")
            continue
        if (
            not stat.S_ISREG(st.st_mode)
            or bool(getattr(st, "st_file_attributes", 0) & 0x400)
            or not mcp_path.is_file()
        ):
            errors.append(f"{rel_label} must be a regular file inside workspace boundary")
            continue
        try:
            parsed_mcp = parse_jsonc_bytes(mcp_path.read_bytes(), rel_label)
        except (OSError, ValueError) as exc:
            errors.append(f"Invalid JSONC in {rel_label}: {exc}")
            continue
        if not isinstance(parsed_mcp, dict):
            errors.append(
                f"{rel_label} must decode to a top-level JSON object (got {type(parsed_mcp).__name__})"
            )
            continue
        if "mcpServers" in parsed_mcp:
            if not isinstance(parsed_mcp["mcpServers"], dict):
                errors.append(f"{rel_label} field 'mcpServers' must be a JSON object when present")
            else:
                for srv_name, srv_cfg in parsed_mcp["mcpServers"].items():
                    errors.extend(
                        validate_mcp_server_http_security(str(srv_name), srv_cfg, rel_label)
                    )

    # Step C: Optional Plugin manifests.
    optional_plugin_files = (
        ("plugin.json", base_root / "plugin.json", None),
        (
            ".antigravity-plugin/plugin.json",
            base_root / ".antigravity-plugin" / "plugin.json",
            ".antigravity-plugin",
        ),
        (
            ".gemini-plugin/plugin.json",
            base_root / ".gemini-plugin" / "plugin.json",
            ".gemini-plugin",
        ),
    )
    has_any_plugin_manifest = False
    for rel_label, plugin_path, parent_pdir in optional_plugin_files:
        if parent_pdir and parent_pdir in rejected_plugin_dirs:
            continue
        try:
            present = os.path.lexists(plugin_path) or _check_reparse(plugin_path)
        except OSError:
            present = False
        if not present:
            continue
        has_any_plugin_manifest = True
        c_errs = _check_containment(
            plugin_path, resolved_base, rel_label, reject_any_reparse=True
        )
        if c_errs:
            errors.extend(c_errs)
            continue
        if _check_reparse(plugin_path):
            errors.append(f"{rel_label} must be a regular file inside workspace boundary")
            continue
        try:
            st = os.lstat(plugin_path)
        except OSError as exc:
            errors.append(f"Failed to stat {rel_label}: {exc}")
            continue
        if (
            not stat.S_ISREG(st.st_mode)
            or bool(getattr(st, "st_file_attributes", 0) & 0x400)
            or not plugin_path.is_file()
        ):
            errors.append(f"{rel_label} must be a regular file inside workspace boundary")
            continue
        try:
            parsed_plugin = parse_jsonc_bytes(plugin_path.read_bytes(), rel_label)
        except (OSError, ValueError) as exc:
            errors.append(f"Invalid JSONC in {rel_label}: {exc}")
            continue
        if not isinstance(parsed_plugin, dict):
            errors.append(
                f"{rel_label} must decode to a top-level JSON object (got {type(parsed_plugin).__name__})"
            )

    # Step D: Optional Plugin auth.json files (strict RFC 8259 JSON).
    optional_auth_files = (
        (
            ".antigravity-plugin/auth.json",
            base_root / ".antigravity-plugin" / "auth.json",
            ".antigravity-plugin",
            True,
        ),
        (
            ".gemini-plugin/auth.json",
            base_root / ".gemini-plugin" / "auth.json",
            ".gemini-plugin",
            True,
        ),
        ("auth.json", base_root / "auth.json", None, has_any_plugin_manifest),
        (".agents/auth.json", base_root / ".agents" / "auth.json", None, False),
    )
    for rel_label, auth_path, parent_pdir, req_schema in optional_auth_files:
        if parent_pdir and parent_pdir in rejected_plugin_dirs:
            continue
        try:
            present = os.path.lexists(auth_path) or _check_reparse(auth_path)
        except OSError:
            present = False
        if not present:
            continue
        c_errs = _check_containment(
            auth_path, resolved_base, rel_label, reject_any_reparse=True
        )
        if c_errs:
            errors.extend(c_errs)
            continue
        if _check_reparse(auth_path):
            errors.append(f"{rel_label} must be a regular non-reparse file inside workspace boundary")
            continue
        try:
            st = os.lstat(auth_path)
        except OSError as exc:
            errors.append(f"Failed to stat {rel_label}: {exc}")
            continue
        if (
            not stat.S_ISREG(st.st_mode)
            or bool(getattr(st, "st_file_attributes", 0) & 0x400)
            or not auth_path.is_file()
        ):
            errors.append(f"{rel_label} must be a regular non-reparse file inside workspace boundary")
            continue
        try:
            raw_auth = auth_path.read_bytes()
        except OSError as exc:
            errors.append(f"Failed to read {rel_label}: {exc}")
            continue
        errors.extend(
            validate_plugin_auth_json_bytes(
                raw_auth, rel_label, require_plugin_schema=req_schema
            )
        )

    # Step E: Optional Plugin themes/*.json directories (strict RFC 8259 JSON, <= 1 MiB, unique IDs).
    candidate_theme_dirs: list[tuple[str, Path]] = []
    if has_any_plugin_manifest:
        candidate_theme_dirs.append(("themes", base_root / "themes"))
    candidate_theme_dirs.append((".agents/themes", base_root / ".agents" / "themes"))

    for tlabel, tdir in candidate_theme_dirs:
        try:
            present = os.path.lexists(tdir) or _check_reparse(tdir)
        except OSError:
            present = False
        if not present:
            continue
        tdir_errs = _check_containment(
            tdir, resolved_base, tlabel, reject_any_reparse=True
        )
        if tdir_errs:
            errors.extend(tdir_errs)
            continue
        if _check_reparse(tdir) or not tdir.is_dir():
            errors.append(f"{tlabel} must be a regular directory inside workspace boundary")
            continue
        try:
            tdir_st = os.lstat(tdir)
        except OSError as exc:
            errors.append(f"Failed to stat {tlabel}: {exc}")
            continue
        if not stat.S_ISDIR(tdir_st.st_mode) or bool(getattr(tdir_st, "st_file_attributes", 0) & 0x400):
            errors.append(f"{tlabel} must be a regular non-reparse directory inside workspace boundary")
            continue

        seen_theme_ids: dict[str, str] = {}
        try:
            theme_entries = sorted(tdir.iterdir(), key=lambda p: p.name)
        except OSError as exc:
            errors.append(f"Failed to list {tlabel}: {exc}")
            continue

        for entry in theme_entries:
            entry_label = f"{tlabel}/{entry.name}"
            if _check_reparse(entry):
                e_errs = _check_containment(
                    entry, resolved_base, entry_label, reject_any_reparse=True
                )
                if e_errs:
                    errors.extend(e_errs)
                else:
                    errors.append(f"{entry_label} must not be a symlink or NTFS junction")
                continue
            if not entry.name.lower().endswith(".json"):
                continue
            e_errs = _check_containment(
                entry, resolved_base, entry_label, reject_any_reparse=True
            )
            if e_errs:
                errors.extend(e_errs)
                continue
            try:
                est = os.lstat(entry)
            except OSError as exc:
                errors.append(f"Failed to stat {entry_label}: {exc}")
                continue
            if (
                not stat.S_ISREG(est.st_mode)
                or bool(getattr(est, "st_file_attributes", 0) & 0x400)
                or not entry.is_file()
            ):
                errors.append(
                    f"{entry_label} must be a regular non-reparse file inside workspace boundary"
                )
                continue
            if est.st_size > MAX_PLUGIN_THEME_BYTES:
                errors.append(
                    f"{entry_label}: theme file size {est.st_size} bytes exceeds {MAX_PLUGIN_THEME_BYTES}-byte limit"
                )
                continue
            try:
                raw_b = entry.read_bytes()
            except OSError as exc:
                errors.append(f"Failed to read {entry_label}: {exc}")
                continue
            if len(raw_b) > MAX_PLUGIN_THEME_BYTES:
                errors.append(
                    f"{entry_label}: theme file size {len(raw_b)} bytes exceeds {MAX_PLUGIN_THEME_BYTES}-byte limit"
                )
                continue
            try:
                theme_obj = loads_strict_rfc8259_bytes(
                    raw_b,
                    label=entry_label,
                    reject_duplicate_keys=True,
                )
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if not isinstance(theme_obj, dict):
                errors.append(
                    f"{entry_label}: must decode to a top-level JSON object (got {type(theme_obj).__name__})"
                )
                continue
            if "id" in theme_obj:
                raw_id = theme_obj["id"]
                if not isinstance(raw_id, str) or not raw_id.strip():
                    errors.append(f"{entry_label}: 'id' field must be a non-empty string when present")
                    continue
                eff_id = raw_id.strip()
            else:
                eff_id = entry.stem.strip()
                if not eff_id:
                    errors.append(
                        f"{entry_label}: theme filename stem must be non-empty when 'id' is omitted"
                    )
                    continue
            if eff_id in seen_theme_ids:
                errors.append(
                    f"{entry_label}: duplicate theme id '{eff_id}' (already defined in {seen_theme_ids[eff_id]})"
                )
            else:
                seen_theme_ids[eff_id] = entry_label

    # Step F: Optional Plugin import_manifest.json files (strict RFC 8259 JSON, <= 1 MiB, traversal/provenance guards).
    optional_import_manifests = (
        ("import_manifest.json", base_root / "import_manifest.json", None),
        (
            ".antigravity-plugin/import_manifest.json",
            base_root / ".antigravity-plugin" / "import_manifest.json",
            ".antigravity-plugin",
        ),
        (
            ".gemini-plugin/import_manifest.json",
            base_root / ".gemini-plugin" / "import_manifest.json",
            ".gemini-plugin",
        ),
    )
    for rel_label, manifest_path, parent_pdir in optional_import_manifests:
        if parent_pdir and parent_pdir in rejected_plugin_dirs:
            continue
        try:
            present = os.path.lexists(manifest_path) or _check_reparse(manifest_path)
        except OSError:
            present = False
        if not present:
            continue
        c_errs = _check_containment(
            manifest_path, resolved_base, rel_label, reject_any_reparse=True
        )
        if c_errs:
            errors.extend(c_errs)
            continue
        if _check_reparse(manifest_path):
            errors.append(
                f"{rel_label} must be a regular non-reparse file inside workspace boundary"
            )
            continue
        try:
            st = os.lstat(manifest_path)
        except OSError as exc:
            errors.append(f"Failed to stat {rel_label}: {exc}")
            continue
        if (
            not stat.S_ISREG(st.st_mode)
            or bool(getattr(st, "st_file_attributes", 0) & 0x400)
            or not manifest_path.is_file()
        ):
            errors.append(
                f"{rel_label} must be a regular non-reparse file inside workspace boundary"
            )
            continue
        if st.st_size > MAX_PLUGIN_THEME_BYTES:
            errors.append(
                f"{rel_label}: file size {st.st_size} bytes exceeds {MAX_PLUGIN_THEME_BYTES}-byte limit"
            )
            continue
        try:
            raw_manifest = manifest_path.read_bytes()
        except OSError as exc:
            errors.append(f"Failed to read {rel_label}: {exc}")
            continue
        errors.extend(
            validate_import_manifest_json_bytes(
                raw_manifest, rel_label, max_bytes=MAX_PLUGIN_THEME_BYTES
            )
        )

    optional_lock_files = (
        ("cli-server.lock", base_root / "cli-server.lock"),
        (".agents/cli-server.lock", base_root / ".agents" / "cli-server.lock"),
    )
    for rel_label, lock_path in optional_lock_files:
        try:
            present = os.path.lexists(lock_path) or _check_reparse(lock_path)
        except OSError:
            present = False
        if not present:
            continue
        c_errs = _check_containment(
            lock_path, resolved_base, rel_label, reject_any_reparse=True
        )
        if c_errs:
            errors.extend(c_errs)
            continue
        if _check_reparse(lock_path):
            errors.append(f"{rel_label} must not be a symlink or NTFS junction")
            continue
        try:
            st = os.lstat(lock_path)
        except OSError as exc:
            errors.append(f"Failed to stat {rel_label}: {exc}")
            continue
        if not stat.S_ISREG(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400):
            errors.append(f"{rel_label} must be a regular non-reparse file inside workspace boundary")

    return errors
