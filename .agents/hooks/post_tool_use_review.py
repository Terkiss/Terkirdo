#!/usr/bin/env python3
import sys

sys.dont_write_bytecode = True

import re
import subprocess
import json
from pathlib import Path
from common import (
    _is_isolated_brain_scratch_dir,
    _is_jj_root,
    load_input,
    respond_json,
    log_stderr,
    normalize_path,
    find_repo_root,
    unwrap_customization_dir,
    resolve_repo_root,
)

HIGH_RISK_PATH_HINTS = [
    "firebase.json",
    ".firebaserc",
    "google-services.json",
    "GoogleService-Info.plist",
    "Info.plist",
    "build.gradle",
    "build.gradle.kts",
    "pubspec.yaml",
    "package.json",
    "pyproject.toml",
    ".env",
    "secrets",
    "auth",
    "permission",
    "migration",
    "release",
    "rollback",
]


TARGET_PATH_KEYS = (
    "Path",
    "TargetFile",
    "AbsolutePath",
    "NotebookPath",
    "path",
    "file_path",
    "target_file",
)

FENCED_ASM_BLOCK_RE = re.compile(
    r"```(?:asm|x86|x64|nasm|assembly|disasm)\b[\s\S]*?```",
    re.IGNORECASE,
)

X86_NULLARY_MNEMONICS = (
    r"ret|retn|retq|retl|leave|nop|int3|syscall|sysenter|cdqe|cdq|cqo|cwde|cbw|endbr64|endbr32|ud2"
)

X86_MNEMONICS = (
    r"mov(?:zx|sx|sxd|aps|ups|dqa|dqu|sb|sd|sq|[bwlq])?"
    r"|cmov(?:e|ne|z|nz|g|ge|l|le|a|ae|b|be|s|ns)"
    r"|lea[bwlq]?|push[bwlq]?|pop[bwlq]?|call[wq]?|ret(?:n|q|l)?|leave|enter|nop|int3|syscall|sysenter|endbr64|endbr32|ud2"
    r"|add[bwlq]?|sub[bwlq]?|imul[bwlq]?|mul[bwlq]?|idiv[bwlq]?|div[bwlq]?|inc[bwlq]?|dec[bwlq]?|neg[bwlq]?|not[bwlq]?"
    r"|and[bwlq]?|or[bwlq]?|xor[bwlq]?|pxor|vpxor|vpand|vpor"
    r"|shl[bwlq]?|shr[bwlq]?|sar[bwlq]?|sal[bwlq]?|rol[bwlq]?|ror[bwlq]?"
    r"|cmp(?:xchg|[bwlq])?|test[bwlq]?|bt(?:s|r|c)?|bsf|bsr|tzcnt|lzcnt|popcnt"
    r"|jmp[q]?|j(?:e|ne|z|nz|g|ge|l|le|a|ae|b|be|s|ns|o|no|p|np|rcxz|ecxz)"
    r"|set(?:e|ne|z|nz|g|ge|l|le|a|ae|b|be)"
    r"|cdqe|cdq|cqo|cwde|cbw|xchg|bswap|stos(?:b|d|q)"
)

X86_32_64_REG_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])%?\b(?:e[a-d]x|e[sb]p|e[sd]i|eip|r[a-d]x|r[sb]p|r[sd]i|rip|r(?:[89]|1[0-5])[dwb]?|[xyz]mm(?:[0-9]|[12][0-9]|3[01]))\b"
)
X86_PTR_RE = re.compile(r"(?i)\b(?:dword|qword|word|byte|xmmword|ymmword|zmmword)\s+ptr\b")
X86_BARE_PTR_RE = re.compile(r"(?i)\b(?:dword|qword|word|byte|xmmword|ymmword|zmmword)\s+ptr\s*\[")

ADDR_INSN_LINE_RE = re.compile(
    rf"^[ \t]*(?:=>[ \t]*)?(?P<va>0x[0-9a-fA-F]{{4,16}}|[0-9a-fA-F]{{6,16}})"
    rf"(?P<sym>[ \t]*<[^>\r\n]+>)?[ \t]*:[ \t]*"
    rf"(?P<bytes>(?:[0-9a-fA-F]{{2}}[ \t]+){{1,16}}[ \t]*)?"
    rf"(?P<mnem>{X86_MNEMONICS})\b(?P<ops>[^\r\n]*)$",
    re.IGNORECASE,
)

BARE_INSN_LINE_RE = re.compile(
    rf"^[ \t]*(?P<mnem>{X86_MNEMONICS})\b[ \t]+(?P<ops>[^\r\n;#]+?)(?:[ \t]*[;#][^\r\n]*)?$",
    re.IGNORECASE,
)

BARE_NULLARY_LINE_RE = re.compile(
    rf"^[ \t]*(?:{X86_NULLARY_MNEMONICS})[ \t]*(?:[;#][^\r\n]*)?$",
    re.IGNORECASE,
)

DISASM_REDACTION_NOTICE = (
    "\n[Terukirdo PostToolUse Guard #2185] Raw x86/x64 disassembly redacted; "
    "use python -X utf8 scripts/hermes_disasm.py."
)


def _split_line_ending(line: str) -> tuple[str, str]:
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    if line.endswith("\r"):
        return line[:-1], "\r"
    return line, ""


def sanitize_disassembly_output(result: str) -> str | None:
    if not isinstance(result, str) or not result:
        return None

    has_fenced_asm = bool(FENCED_ASM_BLOCK_RE.search(result))
    working = FENCED_ASM_BLOCK_RE.sub("[REDACTED_ASM_BLOCK]", result) if has_fenced_asm else result

    lines = working.splitlines(keepends=True)
    rule_b_indices: set[int] = set()
    rule_b_reg_indices: set[int] = set()
    rule_c_indices: set[int] = set()
    bare_nullary_indices: set[int] = set()

    for idx, raw_line in enumerate(lines):
        body, _ = _split_line_ending(raw_line)
        if not body.strip() or body.lstrip().startswith(("[REDACTED_ASM_BLOCK]", "+", "-")):
            continue

        m_addr = ADDR_INSN_LINE_RE.match(body)
        if m_addr is not None:
            mnem = m_addr.group("mnem")
            ops_clean = m_addr.group("ops").split(";", 1)[0].split("#", 1)[0].strip()
            has_reg_or_ptr = bool(X86_32_64_REG_RE.search(ops_clean) or X86_PTR_RE.search(ops_clean))
            is_nullary = bool(re.fullmatch(X86_NULLARY_MNEMONICS, mnem, re.IGNORECASE)) and not ops_clean
            has_va_anchor = (
                m_addr.group("va").lower().startswith("0x")
                or bool(m_addr.group("sym"))
                or bool(m_addr.group("bytes"))
            )
            has_asm_operand = bool(
                re.search(r"(?:\$?0x[0-9a-fA-F]+|<[^>\r\n]+>|\[[^\]\r\n]+\])", ops_clean)
            )
            if is_nullary or has_reg_or_ptr or (ops_clean and (has_va_anchor or has_asm_operand)):
                rule_b_indices.add(idx)
                if has_reg_or_ptr:
                    rule_b_reg_indices.add(idx)
                continue

        m_bare = BARE_INSN_LINE_RE.match(body)
        if m_bare is not None:
            ops = m_bare.group("ops")
            if "=" not in ops and (X86_32_64_REG_RE.search(ops) or X86_BARE_PTR_RE.search(ops)):
                rule_c_indices.add(idx)
                continue

        if BARE_NULLARY_LINE_RE.match(body):
            bare_nullary_indices.add(idx)

    triggered = (
        has_fenced_asm
        or len(rule_b_indices) >= 2
        or len(rule_b_reg_indices) >= 1
        or len(rule_c_indices) >= 2
    )
    if not triggered:
        return None

    redact_indices = rule_b_indices | rule_c_indices
    if redact_indices:
        redact_indices |= bare_nullary_indices

    out_lines: list[str] = []
    for idx, raw_line in enumerate(lines):
        if idx in redact_indices:
            _, ending = _split_line_ending(raw_line)
            out_lines.append(f"[REDACTED_ASM_LINE]{ending}")
        else:
            out_lines.append(raw_line)

    redacted = "".join(out_lines)
    if DISASM_REDACTION_NOTICE.strip() not in redacted:
        redacted = redacted + DISASM_REDACTION_NOTICE
    return redacted


def check_python_file_syntax(filepath: Path) -> str:
    if filepath.suffix != ".py":
        return ""
    try:
        import ast
        content = filepath.read_text(encoding="utf-8")
        ast.parse(content, filename=filepath.name)
        return ""
    except SyntaxError as e:
        return f"Python syntax error in {filepath.name}: {e}"
    except Exception as e:
        return f"Failed to check syntax for {filepath.name}: {e}"


def get_git_status_porcelain(root: Path) -> list[str]:
    if (_is_jj_root(root) or _is_isolated_brain_scratch_dir(root)) and not (root / ".git").exists():
        return []
    try:
        output = subprocess.check_output(
            ["git", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false", "status", "--porcelain"],
            cwd=root,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        paths = []
        for raw_line in output.splitlines():
            line = raw_line.rstrip("\r\n")
            if not line.strip():
                continue
            path = line[3:].strip() if len(line) > 3 and line[2] == " " else line.strip()
            if " -> " in path:
                path = path.split(" -> ", 1)[1].strip()
            if len(path) >= 2 and path[0] == '"' and path[-1] == '"':
                path = path[1:-1]
            if path:
                paths.append(path)
        return paths
    except Exception:
        return []


def main() -> int:
    try:
        try:
            payload = load_input()
        except Exception as e:
            log_stderr(f"Post Hook payload error: {e}")
            respond_json({})
            return 0

        if not isinstance(payload, dict):
            respond_json({})
            return 0

        root = resolve_repo_root(payload)
        tool_call = payload.get("toolCall", {})
        raw_tool_name = tool_call.get("name") if isinstance(tool_call, dict) else None
        tool_name = raw_tool_name.strip().lower() if isinstance(raw_tool_name, str) else None
        args = tool_call.get("args", {}) if isinstance(tool_call, dict) else {}
        if not isinstance(args, dict):
            args = {}

        raw_paths: list[str] = []
        for key in TARGET_PATH_KEYS:
            val = args.get(key)
            if isinstance(val, str) and val.strip():
                raw_paths.append(val.strip())

        edits = args.get("Edits")
        if isinstance(edits, list):
            for item in edits:
                if isinstance(item, dict):
                    for key in TARGET_PATH_KEYS:
                        eval_str = item.get(key)
                        if isinstance(eval_str, str) and eval_str.strip():
                            raw_paths.append(eval_str.strip())

        analyzed_paths: list[str] = []
        seen_paths: set[str] = set()
        if raw_paths:
            for raw_p in raw_paths:
                target_path = Path(raw_p)
                if not target_path.is_absolute():
                    target_path = root / target_path
                norm_p = normalize_path(str(target_path))
                cmp_p = norm_p.lower() if sys.platform.startswith("win") else norm_p
                if cmp_p not in seen_paths:
                    seen_paths.add(cmp_p)
                    analyzed_paths.append(norm_p)
        elif not _is_isolated_brain_scratch_dir(root, payload):
            changed = get_git_status_porcelain(root)
            for p in changed:
                norm_p = normalize_path(str(root / p))
                cmp_p = norm_p.lower() if sys.platform.startswith("win") else norm_p
                if cmp_p not in seen_paths:
                    seen_paths.add(cmp_p)
                    analyzed_paths.append(norm_p)

        warnings = []
        for path_str in analyzed_paths:
            path = Path(path_str)
            raw_base = path.name
            clean_base = raw_base.split(":", 1)[0].rstrip(". ")
            candidate_names = (raw_base.lower(), clean_base.lower())
            for hint in HIGH_RISK_PATH_HINTS:
                h_low = hint.lower()
                if any(h_low in cname for cname in candidate_names if cname):
                    label = f"{raw_base} ({clean_base})" if clean_base and clean_base != raw_base else raw_base
                    warnings.append(f"Modification to sensitive/config path: {label}")
                    break
            try:
                is_reg_file = path.is_file()
            except OSError:
                is_reg_file = False
            if is_reg_file:
                syntax_err = check_python_file_syntax(path)
                if syntax_err:
                    warnings.append(syntax_err)

        if warnings:
            log_stderr("[post-tool-review] WARNINGS:")
            for w in warnings:
                log_stderr(f"  - {w}")

        raw_result = payload.get("result")
        if tool_name == "run_command" and isinstance(raw_result, str) and raw_result:
            redacted_result = sanitize_disassembly_output(raw_result)
            if redacted_result is not None:
                log_stderr(
                    "[post-tool-review] WARNING: Raw x86/x64 disassembly detected in run_command output; "
                    "applying PostToolUse overwriteResult sanitization (#2185)."
                )
                respond_json({"overwriteResult": redacted_result})
                return 0

        respond_json({})
        return 0
    except SystemExit:
        raise
    except BaseException as exc:
        log_stderr(f"Post Hook internal error: {exc}")
        respond_json({})
        return 0


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        respond_json({})
