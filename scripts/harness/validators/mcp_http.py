import sys

sys.dont_write_bytecode = True

import re

FORBIDDEN_MCP_HTTP_FRAMING_HEADERS = frozenset(
    {
        "host",
        "content-length",
        "transfer-encoding",
        "connection",
        "keep-alive",
        "upgrade",
        "te",
        "trailer",
    }
)
MAX_MCP_HTTP_HEADER_BYTES = 8192
_MCP_HTTP_HEADER_NAME_RE = re.compile(r"\A[!#$%&'*+\-.^_`|~0-9A-Za-z]+\Z")

_FORBIDDEN_MCP_STDIO_ENV_KEYS = frozenset(
    {
        "ANTIGRAVITY_LS_ADDRESS",
        "ANTIGRAVITY_CSRF_TOKEN",
        "PYTHONPATH",
        "PYTHONSTARTUP",
        "PYTHONINSPECT",
        "NODE_OPTIONS",
        "BASH_ENV",
        "DOTNET_STARTUP_HOOKS",
        "COR_PROFILER",
        "CORECLR_PROFILER",
    }
)
_FORBIDDEN_MCP_STDIO_ENV_PREFIXES = ("LD_", "DYLD_", "HERMES_")

_SECRET_DIAG_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(?<![A-Za-z0-9])Bearer\s+[A-Za-z0-9._~+/=-]+"),
    re.compile(r"(?i)(?<![A-Za-z0-9])sk-[A-Za-z0-9._-]+"),
    re.compile(r"(?<![A-Za-z0-9])gh[pousr]_[A-Za-z0-9_]+"),
    re.compile(r"(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]+"),
    re.compile(r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_-]+"),
    re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{4,}"),
    re.compile(r"(?<![A-Za-z0-9])eyJ[A-Za-z0-9_-]{4,}(?:\.[A-Za-z0-9_-]*)*"),
)


def _escape_control_and_non_ascii(text: str) -> str:
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if ch == "\r":
            out.append("\\r")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif code < 0x20 or code == 0x7F:
            out.append(f"\\x{code:02x}")
        elif code >= 0x80:
            if code <= 0xFFFF:
                out.append(f"\\u{code:04x}")
            else:
                out.append(f"\\U{code:08x}")
        else:
            out.append(ch)
    return "".join(out)


def _format_safe_header_name_diag(raw_name: str, max_len: int = 64) -> str:
    """Redact secret-like tokens, escape control/non-ASCII chars, and cap to <= max_len ASCII chars."""
    text = raw_name if isinstance(raw_name, str) else str(raw_name)
    redacted = text
    for pat in _SECRET_DIAG_PATTERNS:
        redacted = pat.sub("[REDACTED]", redacted)
    safe = _escape_control_and_non_ascii(redacted)
    eff_max = max(1, int(max_len))
    if len(safe) > eff_max:
        if eff_max <= 3:
            return safe[:eff_max]
        return safe[: eff_max - 3] + "..."
    return safe


def validate_mcp_server_http_security(
    server_name: str,
    server_cfg: object,
    rel_label: str,
) -> list[str]:
    """Validate MCP server HTTP/HTTPS URL and header security without echoing raw URLs, netlocs, or secrets."""
    import urllib.parse

    safe_srv = _format_safe_header_name_diag(str(server_name))

    if not isinstance(server_cfg, dict):
        return [
            f"{rel_label}: mcpServers['{safe_srv}'] must be a JSON object (got {type(server_cfg).__name__})"
        ]

    errors: list[str] = []
    for url_key in ("url", "serverUrl", "httpUrl"):
        if url_key not in server_cfg or server_cfg[url_key] is None:
            continue
        val = server_cfg[url_key]
        if not isinstance(val, str):
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} must be a string (got {type(val).__name__})"
            )
            continue
        if not val or not val.strip():
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} must not be empty or whitespace-only"
            )
            continue
        if (
            "\x00" in val
            or any(ch.isspace() for ch in val)
            or any(ord(ch) < 32 or ord(ch) == 127 for ch in val)
        ):
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} contains prohibited whitespace, NUL, or control characters"
            )
            continue

        try:
            parsed = urllib.parse.urlsplit(val)
        except ValueError:
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} is not a valid URL"
            )
            continue

        scheme = parsed.scheme.lower()
        if scheme == "unix":
            continue
        if scheme not in {"http", "https"}:
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} uses unsupported URL scheme (only http, https, or unix allowed)"
            )
            continue

        if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} must not contain embedded userinfo credentials"
            )
            continue

        if not parsed.netloc or not parsed.hostname:
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} is missing a valid host"
            )
            continue

        hostport = parsed.netloc
        has_empty_trailing_port = False
        if hostport.startswith("["):
            bracket_end = hostport.find("]")
            if bracket_end == -1:
                errors.append(
                    f"{rel_label}: mcpServers['{safe_srv}'].{url_key} has malformed IPv6 host syntax"
                )
                continue
            remainder = hostport[bracket_end + 1 :]
            if remainder == ":":
                has_empty_trailing_port = True
            elif remainder and not remainder.startswith(":"):
                errors.append(
                    f"{rel_label}: mcpServers['{safe_srv}'].{url_key} has malformed IPv6 host syntax"
                )
                continue
        elif ":" in hostport and hostport.rsplit(":", 1)[1] == "":
            has_empty_trailing_port = True

        if has_empty_trailing_port:
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} has an empty trailing port separator ':'"
            )
            continue

        try:
            port_val = parsed.port
        except ValueError:
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} has an invalid port number"
            )
            continue
        if port_val is not None and not (1 <= port_val <= 65535):
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} port must be between 1 and 65535"
            )
            continue

        if not parsed.hostname.isascii():
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].{url_key} hostname must be ASCII-only (use punycode)"
            )
            continue

    if "headers" in server_cfg and server_cfg["headers"] is not None:
        headers = server_cfg["headers"]
        if not isinstance(headers, dict):
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].headers must be a JSON object (got {type(headers).__name__})"
            )
        else:
            for h_name, h_val in headers.items():
                if not isinstance(h_name, str) or not isinstance(h_val, str):
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].headers entries must have string names and string values"
                    )
                    continue
                safe_hdr = _format_safe_header_name_diag(h_name)
                if (
                    "\r" in h_name
                    or "\n" in h_name
                    or "\x00" in h_name
                    or "\r" in h_val
                    or "\n" in h_val
                    or "\x00" in h_val
                ):
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].headers['{safe_hdr}'] contains prohibited CR, LF, or NUL character"
                    )
                    continue
                if _MCP_HTTP_HEADER_NAME_RE.fullmatch(h_name) is None:
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].headers contains invalid HTTP header name '{safe_hdr}'"
                    )
                    continue
                if len(h_name.encode("utf-8")) + len(h_val.encode("utf-8")) > MAX_MCP_HTTP_HEADER_BYTES:
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].headers['{safe_hdr}'] exceeds {MAX_MCP_HTTP_HEADER_BYTES}-byte limit"
                    )
                    continue
                if h_name.lower() in FORBIDDEN_MCP_HTTP_FRAMING_HEADERS:
                    safe_framing = _format_safe_header_name_diag(h_name.lower())
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].headers forbids HTTP framing header '{safe_framing}'"
                    )

    if "command" in server_cfg and server_cfg["command"] is not None:
        cmd_val = server_cfg["command"]
        if not isinstance(cmd_val, str):
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].command must be a non-empty string (got {type(cmd_val).__name__})"
            )
        elif not cmd_val.strip():
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].command must not be empty or whitespace-only"
            )
        elif any(ord(ch) < 32 or ord(ch) == 127 for ch in cmd_val):
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].command contains prohibited NUL, CR, LF, or control characters"
            )

    if "args" in server_cfg and server_cfg["args"] is not None:
        args_val = server_cfg["args"]
        if not isinstance(args_val, list):
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].args must be a JSON array of strings (got {type(args_val).__name__})"
            )
        else:
            for a_idx, arg_item in enumerate(args_val):
                if not isinstance(arg_item, str):
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].args[{a_idx}] must be a string (got {type(arg_item).__name__})"
                    )
                    continue
                if any(ord(ch) < 32 or ord(ch) == 127 for ch in arg_item):
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].args[{a_idx}] contains prohibited NUL or control characters"
                    )

    if "env" in server_cfg and server_cfg["env"] is not None:
        env_val = server_cfg["env"]
        if not isinstance(env_val, dict):
            errors.append(
                f"{rel_label}: mcpServers['{safe_srv}'].env must be a JSON object (got {type(env_val).__name__})"
            )
        else:
            for e_key, e_val in env_val.items():
                if not isinstance(e_key, str) or not isinstance(e_val, str):
                    safe_ek = _format_safe_header_name_diag(str(e_key))
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].env['{safe_ek}'] must have string key and string value"
                    )
                    continue
                safe_ek = _format_safe_header_name_diag(e_key)
                if not e_key.strip():
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].env contains an empty environment variable name"
                    )
                    continue
                if (
                    any(ord(ch) < 32 or ord(ch) == 127 for ch in e_key)
                    or "=" in e_key
                    or any(ord(ch) < 32 or ord(ch) == 127 for ch in e_val)
                ):
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].env['{safe_ek}'] contains prohibited control characters or '='"
                    )
                    continue
                ek_upper = e_key.strip().upper()
                if ek_upper in _FORBIDDEN_MCP_STDIO_ENV_KEYS or ek_upper.startswith(
                    _FORBIDDEN_MCP_STDIO_ENV_PREFIXES
                ):
                    errors.append(
                        f"{rel_label}: mcpServers['{safe_srv}'].env forbids control-plane or loader-hijack key '{safe_ek}'"
                    )

    return errors
