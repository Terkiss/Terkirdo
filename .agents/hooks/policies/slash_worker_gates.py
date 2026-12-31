from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import os
import re
from pathlib import Path

from common import normalize_path, resolve_repo_root
from policies._shared import (
    CROSS_REVIEW_EXEMPT_ROLES,
    NT_DEVICE_PREFIX_RE,
    PERMANENT_PROTECTED_FILES,
)
from policies.file_path_vcs import (
    _clean_resolved_path,
    _is_symlink_or_junction,
    _is_unc_or_device_path,
    _is_within_prefix,
    _norm_cmp_key,
    build_authorized_root_pairs,
)
from policies.shell_command import (
    ENV_ASSIGN_RE,
    PS_PURE_SCALAR_RHS_MASKED_RE,
    PS_VAR_ASSIGN_SEG_RE,
    PYTHON_EXEC_RE,
    _consume_leading_env_and_wrappers,
    _extract_command_substitutions,
    _extract_js_runner_call_strings,
    _extract_py_runner_inner,
    _extract_xargs_command,
    _format_inner_tokens_command,
    _inline_python_imports_or_executes_worker_bridge,
    _is_codex_worker_script_token,
    _is_exempt_search_or_echo_or_radio_segment,
    _is_hermes_worker_script_token,
    _is_multi_engine_review_script_token,
    _is_pwsh_command_flag,
    _is_pwsh_encoded_flag,
    _is_valid_hermes_loopback_base_url,
    _mask_quoted_and_split_segments,
    _normalize_cmd_verb,
    _strip_unquoted_safe_redirects,
    _tok_posix_escape,
    _tokenize_command_segment_rich,
    _unwrap_grouping_segment,
)
from policies.subagent_swarm import (
    _has_verified_user_codex_slash,
    _has_verified_user_hermes_slash,
    _resolve_active_role,
)

_EXEMPT_FORBIDDEN_RAW_CHARS = frozenset(";|&<>`$%\n\r\x00")
_EXEMPT_PYTHON_VERB_RE = re.compile(r"\A(?:python(?:\d+(?:\.\d+)?)?|py)\Z", re.IGNORECASE)
_EXEMPT_SAFE_GIT_REF_RE = re.compile(r"\A[A-Za-z0-9._/~^-]{1,200}\Z")
_EXEMPT_SAFE_IDENT_RE = re.compile(r"\A[A-Za-z0-9._:/-]{1,128}\Z")
_EXEMPT_SAFE_ENGINES_RE = re.compile(r"\A[A-Za-z0-9_,-]{1,64}\Z")
_EXEMPT_POS_NUM_RE = re.compile(r"\A\d+(?:\.\d+)?\Z")
_EXEMPT_POS_INT_RE = re.compile(r"\A\d+\Z")
_EXEMPT_REASONING_LEVELS = frozenset({"none", "low", "medium", "high", "xhigh", "max"})
_PROTECTED_FILES_LOWER = frozenset(p.lower() for p in PERMANENT_PROTECTED_FILES)

_WORKER_TARGET_FILENAMES = {
    "codex": "codex_worker.py",
    "hermes": "hermes_worker.py",
    "multi_engine_review": "multi_engine_review.py",
}


def _targets_protected_allowed_file(raw_path: str, repo_root_str: str = "") -> bool:
    if not isinstance(raw_path, str):
        return False
    cleaned = raw_path.strip().strip('"').strip("'").replace("\\", "/")
    if not cleaned:
        return False
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    norm = os.path.normpath(cleaned).replace("\\", "/")
    if norm.startswith("./"):
        norm = norm[2:]
    norm_low = norm.lstrip("/").lower()
    base_low = os.path.basename(norm_low)
    if base_low == ".gitmodules":
        return True
    if norm_low in _PROTECTED_FILES_LOWER:
        return True
    if "/" not in norm_low and base_low.startswith("terukirdo_protocol_") and base_low.endswith(".md"):
        return True
    if repo_root_str:
        try:
            repo_p = Path(repo_root_str).resolve(strict=False)
            cand_p = Path(cleaned) if os.path.isabs(cleaned) else (repo_p / cleaned)
            rel_p = cand_p.resolve(strict=False).relative_to(repo_p).as_posix().lower()
            if rel_p in _PROTECTED_FILES_LOWER:
                return True
            if "/" not in rel_p and rel_p.startswith("terukirdo_protocol_") and rel_p.endswith(".md"):
                return True
        except (OSError, RuntimeError, ValueError):
            pass
    return False


def _find_protected_allowed_file_in_cmd(cmd: str, repo_root_str: str = "") -> str | None:
    if "--allowed-file" not in cmd.lower():
        return None
    for posix_flag in (False, True):
        _, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_flag)
        for seg in segments:
            rich = _tokenize_command_segment_rich(seg, posix_quotes=posix_flag)
            tokens = [t for t, _, _ in rich]
            idx = 0
            while idx < len(tokens):
                tok = tokens[idx]
                low = tok.lower()
                if low == "--allowed-file" and idx + 1 < len(tokens):
                    val = tokens[idx + 1]
                    if _targets_protected_allowed_file(val, repo_root_str):
                        return val
                    idx += 2
                    continue
                if low.startswith("--allowed-file="):
                    val = tok.split("=", 1)[1]
                    if _targets_protected_allowed_file(val, repo_root_str):
                        return val
                idx += 1
    return None


def _is_safe_git_ref(val: str) -> bool:
    return bool(val) and not val.startswith("-") and bool(_EXEMPT_SAFE_GIT_REF_RE.fullmatch(val))


def _is_pos_number(val: str) -> bool:
    if not _EXEMPT_POS_NUM_RE.fullmatch(val):
        return False
    try:
        return float(val) > 0.0
    except ValueError:
        return False


def _is_pos_int(val: str) -> bool:
    return bool(_EXEMPT_POS_INT_RE.fullmatch(val)) and int(val) > 0


def _is_safe_raw_review_path(raw_path: str) -> bool:
    if not isinstance(raw_path, str):
        return False
    s = raw_path.strip()
    if not s or "\x00" in s or "%00" in s.lower() or s.startswith("~"):
        return False
    if s.lower().startswith("file:"):
        return False
    if _is_unc_or_device_path(s) or NT_DEVICE_PREFIX_RE.match(s):
        return False
    if re.match(r"^[A-Za-z]:(?![/\\])", s):
        return False
    ads_rem = re.sub(r"^[A-Za-z]:[/\\]", "", s, count=1)
    if ":" in ads_rem:
        return False
    raw_segs = s.replace("\\", "/").split("/")
    if ".." in raw_segs:
        return False
    return True


def _default_authorized_root_pairs(repo_root_path: Path) -> list[tuple[str, str]]:
    res = _clean_resolved_path(repo_root_path)
    if not res:
        return []
    lex = normalize_path(os.path.abspath(str(repo_root_path)))
    pairs: list[tuple[str, str]] = []
    if lex:
        pairs.append((lex, res))
    if _norm_cmp_key(lex) != _norm_cmp_key(res):
        pairs.append((res, res))
    return pairs


def _anchor_review_path_no_reparse(
    raw_path: str,
    authorized_root_pairs: list[tuple[str, str]],
) -> tuple[Path, str, str] | None:
    if not _is_safe_raw_review_path(raw_path) or not authorized_root_pairs:
        return None
    s = raw_path.strip()
    is_abs = bool(
        os.path.isabs(s) or re.match(r"^[A-Za-z]:[/\\]", s) or s.startswith("/")
    )

    if is_abs:
        cand_lex = normalize_path(s)
        matched = [
            (rl, rr)
            for rl, rr in authorized_root_pairs
            if rl and rr and _is_within_prefix(cand_lex, rl)
        ]
        if not matched:
            return None
        root_lex, root_res = max(matched, key=lambda pair: len(pair[0].rstrip("/")))
        root_prefix = root_lex.rstrip("/")
        tail = cand_lex[len(root_prefix) :].lstrip("/")
        rel_segs = [seg for seg in tail.split("/") if seg and seg != "."]
    else:
        valid_pairs = [(rl, rr) for rl, rr in authorized_root_pairs if rl and rr]
        if not valid_pairs:
            return None
        root_lex, root_res = valid_pairs[0]
        rel_segs = [seg for seg in s.replace("\\", "/").split("/") if seg and seg != "."]

    cur = Path(root_lex)
    for seg in rel_segs:
        cur = cur / seg
        if _is_symlink_or_junction(cur):
            return None

    cand = cur
    cand_res = _clean_resolved_path(cand)
    if not cand_res or not _is_within_prefix(cand_res, root_res):
        return None
    return cand, cand_res, root_res


def _is_same_repo_cwd(
    raw_cwd: str,
    repo_root_path: Path,
    *,
    authorized_root_pairs: list[tuple[str, str]] | None = None,
) -> bool:
    pairs = (
        list(authorized_root_pairs)
        if authorized_root_pairs is not None
        else _default_authorized_root_pairs(repo_root_path)
    )
    anchored = _anchor_review_path_no_reparse(raw_cwd, pairs)
    if anchored is None:
        return False
    cand, _, _ = anchored
    try:
        if not os.path.lexists(cand):
            return False
    except OSError:
        return False
    return True


def _is_exact_repo_worker_script(
    raw_script: str,
    repo_root_path: Path,
    expected_filename: str,
    *,
    authorized_root_pairs: list[tuple[str, str]] | None = None,
) -> bool:
    pairs = (
        list(authorized_root_pairs)
        if authorized_root_pairs is not None
        else _default_authorized_root_pairs(repo_root_path)
    )
    anchored = _anchor_review_path_no_reparse(raw_script, pairs)
    if anchored is None:
        return False
    cand, cand_res, root_res = anchored
    expected_res = _clean_resolved_path(Path(root_res) / "scripts" / "harness" / expected_filename)
    if not expected_res or _norm_cmp_key(cand_res) != _norm_cmp_key(expected_res):
        return False
    try:
        if not os.path.lexists(cand):
            return False
        if _is_symlink_or_junction(cand):
            return False
        import stat

        st = os.lstat(cand)
        if not stat.S_ISREG(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400):
            return False
    except OSError:
        return False
    return True


def _validate_exempt_worker_args(
    expected_worker: str,
    worker_args: list[str],
    repo_root_path: Path,
    *,
    authorized_root_pairs: list[tuple[str, str]] | None = None,
) -> bool:
    if not worker_args:
        return False

    if expected_worker == "codex":
        bool_flags = {"--uncommitted"}
        val_flags = {"--base", "--commit", "--cwd", "--timeout", "--idle-timeout", "-s", "--sandbox"}
        subcmd: str | None = None
        idx = 0
        while idx < len(worker_args):
            tok = worker_args[idx]
            if tok.startswith("-"):
                if tok.startswith("-s") and not tok.startswith("--") and len(tok) > 2:
                    sval = tok[2:].lstrip("=").strip().lower()
                    if sval != "read-only":
                        return False
                    idx += 1
                    continue
                if "=" in tok:
                    head, val = tok.split("=", 1)
                    if head not in val_flags:
                        return False
                elif tok in bool_flags:
                    idx += 1
                    continue
                elif tok in val_flags:
                    if idx + 1 >= len(worker_args):
                        return False
                    head = tok
                    val = worker_args[idx + 1]
                    idx += 1
                else:
                    return False

                if head in {"-s", "--sandbox"}:
                    if val.strip().lower() != "read-only":
                        return False
                elif head in {"--base", "--commit"}:
                    if not _is_safe_git_ref(val):
                        return False
                elif head == "--cwd":
                    if not _is_same_repo_cwd(
                        val, repo_root_path, authorized_root_pairs=authorized_root_pairs
                    ):
                        return False
                elif head in {"--timeout", "--idle-timeout"}:
                    if not _is_pos_number(val):
                        return False
                idx += 1
                continue
            if subcmd is None:
                subcmd = tok
                idx += 1
                continue
            return False
        return subcmd == "review"

    if expected_worker == "hermes":
        bool_flags = {"--uncommitted"}
        val_flags = {
            "--base",
            "--commit",
            "--preset",
            "--provider",
            "-m",
            "--model",
            "--reasoning",
            "--base-url",
            "--cwd",
            "--timeout",
            "--idle-timeout",
            "--max-turns",
            "-s",
            "--sandbox",
        }
        subcmd = None
        idx = 0
        while idx < len(worker_args):
            tok = worker_args[idx]
            if tok.startswith("-"):
                if tok.startswith("-s") and not tok.startswith("--") and len(tok) > 2:
                    sval = tok[2:].lstrip("=").strip().lower()
                    if sval != "read-only":
                        return False
                    idx += 1
                    continue
                if "=" in tok:
                    head, val = tok.split("=", 1)
                    if head not in val_flags:
                        return False
                elif tok in bool_flags:
                    idx += 1
                    continue
                elif tok in val_flags:
                    if idx + 1 >= len(worker_args):
                        return False
                    head = tok
                    val = worker_args[idx + 1]
                    idx += 1
                else:
                    return False

                if head in {"-s", "--sandbox"}:
                    if val.strip().lower() != "read-only":
                        return False
                elif head in {"--base", "--commit"}:
                    if not _is_safe_git_ref(val):
                        return False
                elif head in {"--preset", "--provider", "-m", "--model"}:
                    if not val or val.startswith("-") or _EXEMPT_SAFE_IDENT_RE.fullmatch(val) is None:
                        return False
                elif head == "--reasoning":
                    if val.strip().lower() not in _EXEMPT_REASONING_LEVELS:
                        return False
                elif head == "--base-url":
                    if not _is_valid_hermes_loopback_base_url(val):
                        return False
                elif head == "--cwd":
                    if not _is_same_repo_cwd(
                        val, repo_root_path, authorized_root_pairs=authorized_root_pairs
                    ):
                        return False
                elif head in {"--timeout", "--idle-timeout"}:
                    if not _is_pos_number(val):
                        return False
                elif head == "--max-turns":
                    if not _is_pos_int(val):
                        return False
                idx += 1
                continue
            if subcmd is None:
                subcmd = tok
                idx += 1
                continue
            return False
        return subcmd == "review"

    if expected_worker == "multi_engine_review":
        review_bool_flags = {"--staged", "--uncommitted", "--json", "--no-telemetry"}
        review_val_flags = {
            "--base",
            "--commit",
            "--engines",
            "--fallback-policy",
            "--role",
            "--wall-timeout-sec",
            "--max-diff-bytes",
            "--cwd",
        }
        status_bool_flags = {"--json"}
        status_val_flags = {"--cwd"}
        all_bool_flags = review_bool_flags | status_bool_flags
        all_val_flags = review_val_flags | status_val_flags

        subcmd = None
        parsed_flags: list[tuple[str, str | None]] = []
        idx = 0
        while idx < len(worker_args):
            tok = worker_args[idx]
            if tok.startswith("-"):
                if "=" in tok:
                    head, val = tok.split("=", 1)
                    if head not in all_val_flags:
                        return False
                    parsed_flags.append((head, val))
                    idx += 1
                    continue
                if tok in all_bool_flags:
                    parsed_flags.append((tok, None))
                    idx += 1
                    continue
                if tok in all_val_flags:
                    if idx + 1 >= len(worker_args):
                        return False
                    parsed_flags.append((tok, worker_args[idx + 1]))
                    idx += 2
                    continue
                return False
            if subcmd is None:
                subcmd = tok
                idx += 1
                continue
            return False

        if subcmd not in {"review", "status"}:
            return False

        allowed_bools = status_bool_flags if subcmd == "status" else review_bool_flags
        allowed_vals = status_val_flags if subcmd == "status" else review_val_flags
        for head, val in parsed_flags:
            if val is None:
                if head not in allowed_bools:
                    return False
                continue
            if head not in allowed_vals:
                return False
            if head in {"--base", "--commit"}:
                if not _is_safe_git_ref(val):
                    return False
            elif head == "--engines":
                if not val or val.startswith("-") or _EXEMPT_SAFE_ENGINES_RE.fullmatch(val) is None:
                    return False
            elif head == "--fallback-policy":
                if val not in {"on-any-cloud-failure", "on-all-cloud-failure"}:
                    return False
            elif head == "--role":
                if val not in {"first-reviewer", "tech-expert"}:
                    return False
            elif head == "--wall-timeout-sec":
                if not _is_pos_number(val):
                    return False
            elif head == "--max-diff-bytes":
                if not _is_pos_int(val):
                    return False
            elif head == "--cwd":
                if not _is_same_repo_cwd(
                    val, repo_root_path, authorized_root_pairs=authorized_root_pairs
                ):
                    return False
        return True

    return False


def _is_strict_non_slash_exempt_review_cmd(
    cmd: str,
    repo_root_str: str,
    expected_worker: str,
    *,
    authorized_root_pairs: list[tuple[str, str]] | None = None,
) -> bool:
    """Strictly verify a single-segment Python read-only cross-review invocation under BOTH Windows AND POSIX quote modes."""
    if expected_worker not in _WORKER_TARGET_FILENAMES:
        return False
    if not isinstance(cmd, str) or not cmd.strip() or not repo_root_str:
        return False
    if any(ch in _EXEMPT_FORBIDDEN_RAW_CHARS for ch in cmd):
        return False

    resolved_repo = _clean_resolved_path(Path(repo_root_str))
    if not resolved_repo:
        return False
    repo_root_path = Path(resolved_repo)
    eff_pairs = (
        list(authorized_root_pairs)
        if authorized_root_pairs is not None
        else _default_authorized_root_pairs(Path(repo_root_str))
    )
    if not eff_pairs:
        return False
    expected_filename = _WORKER_TARGET_FILENAMES[expected_worker]

    for posix_flag in (False, True):
        _, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_flag)
        if len(segments) != 1:
            return False
        rich_tokens = _tokenize_command_segment_rich(cmd, posix_quotes=posix_flag)
        if len(rich_tokens) < 3:
            return False
        tokens = [t for t, _, _ in rich_tokens]
        tok_unquoted = [u for _, _, u in rich_tokens]

        if ENV_ASSIGN_RE.match(tokens[0]):
            return False

        verb = _normalize_cmd_verb(
            tokens[0],
            posix_escape=_tok_posix_escape(posix_flag, tok_unquoted, 0),
        )
        if not verb or _EXEMPT_PYTHON_VERB_RE.fullmatch(verb) is None:
            return False

        idx = 1
        while idx < len(tokens) and tokens[idx].startswith("-"):
            pt = tokens[idx]
            pt_low = pt.lower()
            if pt_low in {"-b", "-u"}:
                idx += 1
                continue
            if pt == "-X":
                if idx + 1 >= len(tokens) or tokens[idx + 1].lower() != "utf8":
                    return False
                idx += 2
                continue
            if pt_low == "-xutf8":
                idx += 1
                continue
            return False

        if idx >= len(tokens):
            return False

        script_tok = tokens[idx]
        if not _is_exact_repo_worker_script(
            script_tok,
            repo_root_path,
            expected_filename,
            authorized_root_pairs=eff_pairs,
        ):
            return False

        worker_args = tokens[idx + 1 :]
        if not _validate_exempt_worker_args(
            expected_worker,
            worker_args,
            repo_root_path,
            authorized_root_pairs=eff_pairs,
        ):
            return False

    return True


def _codex_worker_args_require_slash(worker_args: list[str]) -> bool:
    if not worker_args:
        return True
    if all(a in {"-h", "--help"} for a in worker_args):
        return False

    two_arg_global = {
        "--cwd",
        "--codex-bin",
        "--store-dir",
        "--run-budget",
        "--idle-budget",
        "--model",
        "-m",
        "--reasoning",
    }
    eq_global_prefixes = (
        "--cwd=",
        "--codex-bin=",
        "--store-dir=",
        "--run-budget=",
        "--idle-budget=",
        "--model=",
        "--reasoning=",
    )
    subcmd: str | None = None
    sub_tail: list[str] = []
    idx = 0
    saw_help = False
    while idx < len(worker_args):
        tok = worker_args[idx]
        low = tok.lower()
        if tok in {"-h", "--help"}:
            saw_help = True
            idx += 1
            continue
        if low in two_arg_global:
            idx += 2
            continue
        if low.startswith(eq_global_prefixes):
            idx += 1
            continue
        if tok.startswith("-"):
            return True
        subcmd = low
        sub_tail = worker_args[idx + 1 :]
        break

    if subcmd is None:
        return not saw_help

    if subcmd == "preflight":
        preflight_two_arg_local = {
            "--cwd",
            "--codex-bin",
            "--store-dir",
            "--run-budget",
            "--idle-budget",
            "--timeout",
            "--model",
            "-m",
            "--reasoning",
        }
        preflight_eq_local_prefixes = (
            "--cwd=",
            "--codex-bin=",
            "--store-dir=",
            "--run-budget=",
            "--idle-budget=",
            "--timeout=",
            "--model=",
            "-m=",
            "--reasoning=",
        )
        p_idx = 0
        while p_idx < len(sub_tail):
            ptok = sub_tail[p_idx]
            plow = ptok.lower()
            if ptok in {"-h", "--help"}:
                p_idx += 1
                continue
            if plow in preflight_two_arg_local:
                if p_idx + 1 >= len(sub_tail):
                    return True
                p_idx += 2
                continue
            if plow.startswith(preflight_eq_local_prefixes):
                p_idx += 1
                continue
            # Fail-closed on --live-probe, abbreviated --live/--li*, unknown options, or positional args
            return True
        return False

    if subcmd in {"exec", "resume", "review"}:
        if sub_tail and all(a in {"-h", "--help"} for a in sub_tail):
            return False
        return True

    return True


def _command_requires_codex_slash_mode(
    cmd: str, _depth: int, posix_quotes: bool
) -> bool:
    if _depth > 5 or not cmd.strip():
        return False

    _, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_quotes)
    inherited_mode = "posix" if posix_quotes else "windows"

    for seg in segments:
        clean_seg = _strip_unquoted_safe_redirects(seg, posix_quotes=posix_quotes)
        if not clean_seg:
            continue

        unwrapped = _unwrap_grouping_segment(clean_seg, posix_quotes=posix_quotes)
        if unwrapped is not None:
            if unwrapped and _command_requires_codex_slash(
                unwrapped, _depth + 1, shell_mode=inherited_mode
            ):
                return True
            continue

        for sub_expr in _extract_command_substitutions(clean_seg, posix_quotes=posix_quotes):
            if _command_requires_codex_slash(
                sub_expr, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)
        rich_tokens = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
        if not rich_tokens:
            continue
        tokens = [t for t, _, _ in rich_tokens]
        tok_offsets = [off for _, off, _ in rich_tokens]
        tok_unquoted = [u for _, _, u in rich_tokens]

        verb_idx, _, split_strings, _, _ = _consume_leading_env_and_wrappers(
            tokens,
            is_readonly_role=False,
            active_role="",
            posix_quotes=posix_quotes,
            token_unquoted=tok_unquoted,
        )
        for sp_cmd in split_strings:
            if _command_requires_codex_slash(
                sp_cmd, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        m_ps_var_m = PS_VAR_ASSIGN_SEG_RE.match(seg_masked)
        m_ps_var_c = PS_VAR_ASSIGN_SEG_RE.match(clean_seg) if m_ps_var_m else None
        if m_ps_var_m and m_ps_var_c:
            rhs_masked = seg_masked[m_ps_var_m.end() :].strip()
            rhs_clean = clean_seg[m_ps_var_c.end() :].strip()
            if rhs_masked and not PS_PURE_SCALAR_RHS_MASKED_RE.fullmatch(rhs_masked):
                if _command_requires_codex_slash(
                    rhs_clean, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
            continue

        if verb_idx >= len(tokens):
            continue

        if verb_idx > 0 and tokens[verb_idx].lstrip().startswith(("(", "{", "$(")):
            rem_sub = clean_seg[tok_offsets[verb_idx] :].strip()
            post_unwrapped = _unwrap_grouping_segment(rem_sub, posix_quotes=posix_quotes)
            if post_unwrapped is not None:
                if post_unwrapped and _command_requires_codex_slash(
                    post_unwrapped, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
                continue

        raw_verb_tok = tokens[verb_idx]
        verb = _normalize_cmd_verb(
            raw_verb_tok,
            posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, verb_idx),
        )
        rest = tokens[verb_idx + 1 :]
        if not verb or _is_exempt_search_or_echo_or_radio_segment(verb, rest):
            continue

        if _is_codex_worker_script_token(verb) or _is_codex_worker_script_token(raw_verb_tok):
            if _codex_worker_args_require_slash(rest):
                return True
            continue

        if PYTHON_EXEC_RE.match(verb):
            idx_p = 0
            while idx_p < len(rest):
                pt = rest[idx_p]
                if pt == "-":
                    break
                if pt == "-c" or (pt.startswith("-c") and len(pt) > 2):
                    inline_code = (
                        (rest[idx_p + 1] if idx_p + 1 < len(rest) else "")
                        if pt == "-c"
                        else pt[2:]
                    )
                    if (
                        _inline_python_imports_or_executes_worker_bridge(
                            inline_code, ("codex_worker",)
                        )
                        is not None
                    ):
                        return True
                    break
                if pt == "-m" or (pt.startswith("-m") and len(pt) > 2):
                    if pt == "-m":
                        mod_name = rest[idx_p + 1].strip().lower() if idx_p + 1 < len(rest) else ""
                        mod_tail = rest[idx_p + 2 :] if idx_p + 1 < len(rest) else []
                    else:
                        mod_name = pt[2:].strip().strip('"').strip("'").lower()
                        mod_tail = rest[idx_p + 1 :]
                    if mod_name == "codex_worker" or mod_name.endswith(".codex_worker"):
                        if _codex_worker_args_require_slash(mod_tail):
                            return True
                    break
                if pt in {"-X", "-W", "--check-hash-based-pycs"}:
                    idx_p += 2
                    continue
                if pt.startswith("-"):
                    idx_p += 1
                    continue
                if _is_codex_worker_script_token(pt):
                    if _codex_worker_args_require_slash(rest[idx_p + 1 :]):
                        return True
                break
            continue

        if verb in {"powershell", "pwsh"}:
            for scan_idx, scan_tok in enumerate(rest):
                low_scan = scan_tok.lower()
                if low_scan in {"-f", "-file", "/f"}:
                    if scan_idx + 1 < len(rest) and _is_codex_worker_script_token(rest[scan_idx + 1]):
                        if _codex_worker_args_require_slash(rest[scan_idx + 2 :]):
                            return True
                    break
                if _is_pwsh_command_flag(low_scan):
                    inner_cmd = " ".join(rest[scan_idx + 1 :]).strip()
                    if inner_cmd and _command_requires_codex_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                if _is_pwsh_encoded_flag(low_scan) and scan_idx + 1 < len(rest):
                    import base64

                    try:
                        decoded_bytes = base64.b64decode(rest[scan_idx + 1].strip(), validate=True)
                        decoded_cmd = decoded_bytes.decode("utf-16-le")
                    except Exception:
                        return True
                    if _command_requires_codex_slash(
                        decoded_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
            idx_ps = 0
            while idx_ps < len(rest):
                tok_ps = rest[idx_ps]
                low_ps = tok_ps.lower()
                if low_ps in {
                    "-noprofile", "-nop", "-noninteractive", "-noni", "-nologo", "-nol",
                    "-noexit", "-noe", "-sta", "-mta", "-login", "-l",
                }:
                    idx_ps += 1
                    continue
                if low_ps in {
                    "-workingdirectory", "-wd", "-configurationfile", "-settingsfile",
                    "-custompipename", "-configurationname", "-cn", "-config", "-version",
                    "-v", "-executionpolicy", "-ep", "-windowstyle", "-w", "-inputformat",
                    "-if", "-outputformat", "-of",
                }:
                    idx_ps += 2
                    continue
                if low_ps in {"-f", "-file", "/f"} or _is_pwsh_command_flag(low_ps) or _is_pwsh_encoded_flag(low_ps):
                    break
                if not low_ps.startswith("-"):
                    inner_cmd = " ".join(rest[idx_ps:]).strip()
                    if inner_cmd and _command_requires_codex_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_ps += 1
            continue

        if verb == "cmd":
            idx_c = 0
            while idx_c < len(rest):
                tok_c = rest[idx_c]
                low_c = tok_c.lower()
                if low_c in {"/d", "/s", "/q", "/a", "/u"} or low_c.startswith(("/e:", "/v:", "/f:")):
                    idx_c += 1
                    continue
                if low_c in {"/c", "/k"} or (low_c.startswith(("/c", "/k")) and len(tok_c) > 2):
                    inner_parts = rest[idx_c + 1 :] if len(tok_c) == 2 else [tok_c[2:]] + rest[idx_c + 1 :]
                    inner_cmd = " ".join(inner_parts).strip()
                    if inner_cmd and _command_requires_codex_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_c += 1
            continue

        if verb in {"bash", "sh", "zsh"}:
            idx_b = 0
            while idx_b < len(rest):
                tok_b = rest[idx_b]
                if re.match(r"^-[A-Za-z]*c$", tok_b):
                    if idx_b + 1 < len(rest) and _command_requires_codex_slash(
                        rest[idx_b + 1], _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                m_att = re.match(r"^-[A-Za-z]*c(.+)$", tok_b)
                if m_att:
                    if _command_requires_codex_slash(
                        m_att.group(1).strip(), _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_b in {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}:
                    idx_b += 2
                    continue
                if tok_b.startswith(("-", "+")):
                    idx_b += 1
                    continue
                if _is_codex_worker_script_token(tok_b) and _codex_worker_args_require_slash(rest[idx_b + 1 :]):
                    return True
                break
            continue

        if verb == "wsl":
            idx_w = 0
            while idx_w < len(rest):
                tok_w = rest[idx_w]
                if tok_w in {"-d", "--distribution", "-u", "--user", "--cd"}:
                    idx_w += 2
                    continue
                if tok_w in {"-e", "--exec", "--"}:
                    inner_cmd = " ".join(rest[idx_w + 1 :]).strip()
                    if inner_cmd and _command_requires_codex_slash(
                        inner_cmd, _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_w.startswith("-"):
                    idx_w += 1
                    continue
                inner_cmd = " ".join(rest[idx_w:]).strip()
                if inner_cmd and _command_requires_codex_slash(
                    inner_cmd, _depth + 1, shell_mode="posix"
                ):
                    return True
                break
            continue

        if verb in {"npx", "bunx", "npm", "yarn", "pnpm", "bun"}:
            for call_cmd in _extract_js_runner_call_strings(verb, rest):
                if call_cmd.strip() and _command_requires_codex_slash(
                    call_cmd, _depth + 1, shell_mode="auto"
                ):
                    return True
            continue

        if verb in {"uv", "uvx", "pipx", "poetry"}:
            py_seg = _extract_py_runner_inner(verb, rest)
            if py_seg is not None and py_seg[0] in {"pkg_exec", "cmd_exec"} and py_seg[1]:
                if _command_requires_codex_slash(
                    _format_inner_tokens_command(py_seg[1]),
                    _depth + 1,
                    shell_mode=inherited_mode,
                ):
                    return True
            continue

        if verb == "xargs":
            x_toks = _extract_xargs_command(rest)
            if x_toks and _command_requires_codex_slash(
                _format_inner_tokens_command(x_toks),
                _depth + 1,
                shell_mode=inherited_mode,
            ):
                return True
            continue

        if verb == "find":
            f_i = 0
            while f_i < len(rest):
                if rest[f_i].lower() in {"-exec", "-execdir", "-ok", "-okdir"}:
                    end_i = f_i + 1
                    while end_i < len(rest) and rest[end_i] not in {";", "+"}:
                        end_i += 1
                    inner_f = [t for t in rest[f_i + 1 : end_i] if t != "{}"]
                    if inner_f and _command_requires_codex_slash(
                        _format_inner_tokens_command(inner_f),
                        _depth + 1,
                        shell_mode=inherited_mode,
                    ):
                        return True
                    f_i = end_i + 1
                    continue
                f_i += 1

    return False


def _command_requires_codex_slash(
    cmd: str, _depth: int = 0, shell_mode: str = "auto"
) -> bool:
    if not isinstance(cmd, str) or not cmd.strip() or _depth > 5:
        return False
    if shell_mode == "windows":
        return _command_requires_codex_slash_mode(cmd, _depth, posix_quotes=False)
    if shell_mode == "posix":
        return _command_requires_codex_slash_mode(cmd, _depth, posix_quotes=True)
    return _command_requires_codex_slash_mode(
        cmd, _depth, posix_quotes=False
    ) or _command_requires_codex_slash_mode(cmd, _depth, posix_quotes=True)


def check_codex_slash_command_gate(
    cmd: str, payload: dict, repo_root_str: str = ""
) -> tuple[str, str]:
    if not _command_requires_codex_slash(cmd):
        return "allow", ""
    protected_hit = _find_protected_allowed_file_in_cmd(cmd, repo_root_str)
    if protected_hit is not None:
        return (
            "deny",
            f"Protected File Violation: '--allowed-file' on 'codex_worker.py' cannot target permanent protected file '{protected_hit}'.",
        )
    if _has_verified_user_codex_slash(payload):
        return "allow", ""
    caller_role = _resolve_active_role(payload)
    if caller_role in CROSS_REVIEW_EXEMPT_ROLES:
        eff_repo = repo_root_str or normalize_path(str(resolve_repo_root(payload)))
        auth_pairs = build_authorized_root_pairs(payload, eff_repo)
        if _is_strict_non_slash_exempt_review_cmd(
            cmd, eff_repo, "codex", authorized_root_pairs=auth_pairs
        ):
            return "allow", ""
    return (
        "deny",
        "Slash-Command-Only Policy Violation: 'codex_worker.py' live GPT execution "
        "(exec/resume/review/--live-probe) CANNOT be triggered via natural language conversation. "
        "It requires an explicit '/codex' or '/codex-worker' user slash command "
        "(or a strict single-segment read-only 'review' invocation by local-transcript bound 'first-reviewer' / 'tech-expert').",
    )


def _hermes_worker_args_require_slash(worker_args: list[str]) -> bool:
    if not worker_args:
        return True
    if all(a in {"-h", "--help"} for a in worker_args):
        return False

    two_arg_global = {
        "--cwd",
        "--hermes-bin",
        "--store-dir",
        "--timeout",
        "--idle-timeout",
        "--max-turns",
        "--preset",
        "--provider",
        "--model",
        "-m",
        "--base-url",
        "--reasoning",
        "--profile",
    }
    eq_global_prefixes = (
        "--cwd=",
        "--hermes-bin=",
        "--store-dir=",
        "--timeout=",
        "--idle-timeout=",
        "--max-turns=",
        "--preset=",
        "--provider=",
        "--model=",
        "-m=",
        "--base-url=",
        "--reasoning=",
        "--profile=",
    )
    subcmd: str | None = None
    sub_tail: list[str] = []
    idx = 0
    saw_help = False
    while idx < len(worker_args):
        tok = worker_args[idx]
        low = tok.lower()
        if tok in {"-h", "--help"}:
            saw_help = True
            idx += 1
            continue
        if low in two_arg_global:
            if idx + 1 >= len(worker_args):
                return True
            idx += 2
            continue
        if low.startswith(eq_global_prefixes):
            idx += 1
            continue
        if tok.startswith("-"):
            return True
        subcmd = low
        sub_tail = worker_args[idx + 1 :]
        break

    if subcmd is None:
        return not saw_help

    if subcmd == "preflight":
        preflight_two_arg_local = {
            "--cwd",
            "--hermes-bin",
            "--store-dir",
            "--timeout",
            "--idle-timeout",
            "--max-turns",
            "--preset",
            "--provider",
            "--model",
            "-m",
            "--base-url",
            "--reasoning",
            "--profile",
        }
        preflight_eq_local_prefixes = (
            "--cwd=",
            "--hermes-bin=",
            "--store-dir=",
            "--timeout=",
            "--idle-timeout=",
            "--max-turns=",
            "--preset=",
            "--provider=",
            "--model=",
            "-m=",
            "--base-url=",
            "--reasoning=",
            "--profile=",
        )
        p_idx = 0
        while p_idx < len(sub_tail):
            ptok = sub_tail[p_idx]
            plow = ptok.lower()
            if ptok in {"-h", "--help"} or plow == "--check-local":
                p_idx += 1
                continue
            if plow in preflight_two_arg_local:
                if p_idx + 1 >= len(sub_tail):
                    return True
                p_idx += 2
                continue
            if plow.startswith(preflight_eq_local_prefixes):
                p_idx += 1
                continue
            # Fail-closed on --live-probe, abbreviated --live/--li*, unknown options, or positional args
            return True
        return False

    if subcmd in {"exec", "resume", "review"}:
        if sub_tail and all(a in {"-h", "--help"} for a in sub_tail):
            return False
        return True

    return True


def _command_requires_hermes_slash_mode(
    cmd: str, _depth: int, posix_quotes: bool
) -> bool:
    if _depth > 5 or not cmd.strip():
        return False

    _, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_quotes)
    inherited_mode = "posix" if posix_quotes else "windows"

    for seg in segments:
        clean_seg = _strip_unquoted_safe_redirects(seg, posix_quotes=posix_quotes)
        if not clean_seg:
            continue

        unwrapped = _unwrap_grouping_segment(clean_seg, posix_quotes=posix_quotes)
        if unwrapped is not None:
            if unwrapped and _command_requires_hermes_slash(
                unwrapped, _depth + 1, shell_mode=inherited_mode
            ):
                return True
            continue

        for sub_expr in _extract_command_substitutions(clean_seg, posix_quotes=posix_quotes):
            if _command_requires_hermes_slash(
                sub_expr, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)
        rich_tokens = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
        if not rich_tokens:
            continue
        tokens = [t for t, _, _ in rich_tokens]
        tok_offsets = [off for _, off, _ in rich_tokens]
        tok_unquoted = [u for _, _, u in rich_tokens]

        verb_idx, _, split_strings, _, _ = _consume_leading_env_and_wrappers(
            tokens,
            is_readonly_role=False,
            active_role="",
            posix_quotes=posix_quotes,
            token_unquoted=tok_unquoted,
        )
        for sp_cmd in split_strings:
            if _command_requires_hermes_slash(
                sp_cmd, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        m_ps_var_m = PS_VAR_ASSIGN_SEG_RE.match(seg_masked)
        m_ps_var_c = PS_VAR_ASSIGN_SEG_RE.match(clean_seg) if m_ps_var_m else None
        if m_ps_var_m and m_ps_var_c:
            rhs_masked = seg_masked[m_ps_var_m.end() :].strip()
            rhs_clean = clean_seg[m_ps_var_c.end() :].strip()
            if rhs_masked and not PS_PURE_SCALAR_RHS_MASKED_RE.fullmatch(rhs_masked):
                if _command_requires_hermes_slash(
                    rhs_clean, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
            continue

        if verb_idx >= len(tokens):
            continue

        if verb_idx > 0 and tokens[verb_idx].lstrip().startswith(("(", "{", "$(")):
            rem_sub = clean_seg[tok_offsets[verb_idx] :].strip()
            post_unwrapped = _unwrap_grouping_segment(rem_sub, posix_quotes=posix_quotes)
            if post_unwrapped is not None:
                if post_unwrapped and _command_requires_hermes_slash(
                    post_unwrapped, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
                continue

        raw_verb_tok = tokens[verb_idx]
        verb = _normalize_cmd_verb(
            raw_verb_tok,
            posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, verb_idx),
        )
        rest = tokens[verb_idx + 1 :]
        if not verb or _is_exempt_search_or_echo_or_radio_segment(verb, rest):
            continue

        if _is_hermes_worker_script_token(verb) or _is_hermes_worker_script_token(raw_verb_tok):
            if _hermes_worker_args_require_slash(rest):
                return True
            continue

        if PYTHON_EXEC_RE.match(verb):
            idx_p = 0
            while idx_p < len(rest):
                pt = rest[idx_p]
                if pt == "-":
                    break
                if pt == "-c" or (pt.startswith("-c") and len(pt) > 2):
                    inline_code = (
                        (rest[idx_p + 1] if idx_p + 1 < len(rest) else "")
                        if pt == "-c"
                        else pt[2:]
                    )
                    if (
                        _inline_python_imports_or_executes_worker_bridge(
                            inline_code, ("hermes_worker",)
                        )
                        is not None
                    ):
                        return True
                    break
                if pt == "-m" or (pt.startswith("-m") and len(pt) > 2):
                    if pt == "-m":
                        mod_name = rest[idx_p + 1].strip().lower() if idx_p + 1 < len(rest) else ""
                        mod_tail = rest[idx_p + 2 :] if idx_p + 1 < len(rest) else []
                    else:
                        mod_name = pt[2:].strip().strip('"').strip("'").lower()
                        mod_tail = rest[idx_p + 1 :]
                    if mod_name == "hermes_worker" or mod_name.endswith(".hermes_worker"):
                        if _hermes_worker_args_require_slash(mod_tail):
                            return True
                    break
                if pt in {"-X", "-W", "--check-hash-based-pycs"}:
                    idx_p += 2
                    continue
                if pt.startswith("-"):
                    idx_p += 1
                    continue
                if _is_hermes_worker_script_token(pt):
                    if _hermes_worker_args_require_slash(rest[idx_p + 1 :]):
                        return True
                break
            continue

        if verb in {"powershell", "pwsh"}:
            for scan_idx, scan_tok in enumerate(rest):
                low_scan = scan_tok.lower()
                if low_scan in {"-f", "-file", "/f"}:
                    if scan_idx + 1 < len(rest) and _is_hermes_worker_script_token(rest[scan_idx + 1]):
                        if _hermes_worker_args_require_slash(rest[scan_idx + 2 :]):
                            return True
                    break
                if _is_pwsh_command_flag(low_scan):
                    inner_cmd = " ".join(rest[scan_idx + 1 :]).strip()
                    if inner_cmd and _command_requires_hermes_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                if _is_pwsh_encoded_flag(low_scan) and scan_idx + 1 < len(rest):
                    import base64

                    try:
                        decoded_bytes = base64.b64decode(rest[scan_idx + 1].strip(), validate=True)
                        decoded_cmd = decoded_bytes.decode("utf-16-le")
                    except Exception:
                        return True
                    if _command_requires_hermes_slash(
                        decoded_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
            idx_ps = 0
            while idx_ps < len(rest):
                tok_ps = rest[idx_ps]
                low_ps = tok_ps.lower()
                if low_ps in {
                    "-noprofile", "-nop", "-noninteractive", "-noni", "-nologo", "-nol",
                    "-noexit", "-noe", "-sta", "-mta", "-login", "-l",
                }:
                    idx_ps += 1
                    continue
                if low_ps in {
                    "-workingdirectory", "-wd", "-configurationfile", "-settingsfile",
                    "-custompipename", "-configurationname", "-cn", "-config", "-version",
                    "-v", "-executionpolicy", "-ep", "-windowstyle", "-w", "-inputformat",
                    "-if", "-outputformat", "-of",
                }:
                    idx_ps += 2
                    continue
                if low_ps in {"-f", "-file", "/f"} or _is_pwsh_command_flag(low_ps) or _is_pwsh_encoded_flag(low_ps):
                    break
                if not low_ps.startswith("-"):
                    inner_cmd = " ".join(rest[idx_ps:]).strip()
                    if inner_cmd and _command_requires_hermes_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_ps += 1
            continue

        if verb == "cmd":
            idx_c = 0
            while idx_c < len(rest):
                tok_c = rest[idx_c]
                low_c = tok_c.lower()
                if low_c in {"/d", "/s", "/q", "/a", "/u"} or low_c.startswith(("/e:", "/v:", "/f:")):
                    idx_c += 1
                    continue
                if low_c in {"/c", "/k"} or (low_c.startswith(("/c", "/k")) and len(tok_c) > 2):
                    inner_parts = rest[idx_c + 1 :] if len(tok_c) == 2 else [tok_c[2:]] + rest[idx_c + 1 :]
                    inner_cmd = " ".join(inner_parts).strip()
                    if inner_cmd and _command_requires_hermes_slash(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_c += 1
            continue

        if verb in {"bash", "sh", "zsh"}:
            idx_b = 0
            while idx_b < len(rest):
                tok_b = rest[idx_b]
                if re.match(r"^-[A-Za-z]*c$", tok_b):
                    if idx_b + 1 < len(rest) and _command_requires_hermes_slash(
                        rest[idx_b + 1], _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                m_att = re.match(r"^-[A-Za-z]*c(.+)$", tok_b)
                if m_att:
                    if _command_requires_hermes_slash(
                        m_att.group(1).strip(), _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_b in {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}:
                    idx_b += 2
                    continue
                if tok_b.startswith(("-", "+")):
                    idx_b += 1
                    continue
                if _is_hermes_worker_script_token(tok_b) and _hermes_worker_args_require_slash(rest[idx_b + 1 :]):
                    return True
                break
            continue

        if verb == "wsl":
            idx_w = 0
            while idx_w < len(rest):
                tok_w = rest[idx_w]
                if tok_w in {"-d", "--distribution", "-u", "--user", "--cd"}:
                    idx_w += 2
                    continue
                if tok_w in {"-e", "--exec", "--"}:
                    inner_cmd = " ".join(rest[idx_w + 1 :]).strip()
                    if inner_cmd and _command_requires_hermes_slash(
                        inner_cmd, _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_w.startswith("-"):
                    idx_w += 1
                    continue
                inner_cmd = " ".join(rest[idx_w:]).strip()
                if inner_cmd and _command_requires_hermes_slash(
                    inner_cmd, _depth + 1, shell_mode="posix"
                ):
                    return True
                break
            continue

        if verb in {"npx", "bunx", "npm", "yarn", "pnpm", "bun"}:
            for call_cmd in _extract_js_runner_call_strings(verb, rest):
                if call_cmd.strip() and _command_requires_hermes_slash(
                    call_cmd, _depth + 1, shell_mode="auto"
                ):
                    return True
            continue

        if verb in {"uv", "uvx", "pipx", "poetry"}:
            py_seg = _extract_py_runner_inner(verb, rest)
            if py_seg is not None and py_seg[0] in {"pkg_exec", "cmd_exec"} and py_seg[1]:
                if _command_requires_hermes_slash(
                    _format_inner_tokens_command(py_seg[1]),
                    _depth + 1,
                    shell_mode=inherited_mode,
                ):
                    return True
            continue

        if verb == "xargs":
            x_toks = _extract_xargs_command(rest)
            if x_toks and _command_requires_hermes_slash(
                _format_inner_tokens_command(x_toks),
                _depth + 1,
                shell_mode=inherited_mode,
            ):
                return True
            continue

        if verb == "find":
            f_i = 0
            while f_i < len(rest):
                if rest[f_i].lower() in {"-exec", "-execdir", "-ok", "-okdir"}:
                    end_i = f_i + 1
                    while end_i < len(rest) and rest[end_i] not in {";", "+"}:
                        end_i += 1
                    inner_f = [t for t in rest[f_i + 1 : end_i] if t != "{}"]
                    if inner_f and _command_requires_hermes_slash(
                        _format_inner_tokens_command(inner_f),
                        _depth + 1,
                        shell_mode=inherited_mode,
                    ):
                        return True
                    f_i = end_i + 1
                    continue
                f_i += 1

    return False


def _command_requires_hermes_slash(
    cmd: str, _depth: int = 0, shell_mode: str = "auto"
) -> bool:
    if not isinstance(cmd, str) or not cmd.strip() or _depth > 5:
        return False
    if shell_mode == "windows":
        return _command_requires_hermes_slash_mode(cmd, _depth, posix_quotes=False)
    if shell_mode == "posix":
        return _command_requires_hermes_slash_mode(cmd, _depth, posix_quotes=True)
    return _command_requires_hermes_slash_mode(
        cmd, _depth, posix_quotes=False
    ) or _command_requires_hermes_slash_mode(cmd, _depth, posix_quotes=True)


def check_hermes_slash_command_gate(
    cmd: str, payload: dict, repo_root_str: str = ""
) -> tuple[str, str]:
    if not _command_requires_hermes_slash(cmd):
        return "allow", ""
    protected_hit = _find_protected_allowed_file_in_cmd(cmd, repo_root_str)
    if protected_hit is not None:
        return (
            "deny",
            f"Protected File Violation: '--allowed-file' on 'hermes_worker.py' cannot target permanent protected file '{protected_hit}'.",
        )
    if _has_verified_user_hermes_slash(payload):
        return "allow", ""
    caller_role = _resolve_active_role(payload)
    if caller_role in CROSS_REVIEW_EXEMPT_ROLES:
        eff_repo = repo_root_str or normalize_path(str(resolve_repo_root(payload)))
        auth_pairs = build_authorized_root_pairs(payload, eff_repo)
        if _is_strict_non_slash_exempt_review_cmd(
            cmd, eff_repo, "hermes", authorized_root_pairs=auth_pairs
        ):
            return "allow", ""
    return (
        "deny",
        "Slash-Command-Only Policy Violation: 'hermes_worker.py' live inference execution "
        "(exec/resume/review/--live-probe) CANNOT be triggered via natural language conversation. "
        "It requires an explicit '/hermes' or '/hermes-worker' user slash command "
        "(or a strict single-segment read-only 'review' invocation by local-transcript bound 'first-reviewer' / 'tech-expert').",
    )


def _multi_engine_review_args_require_gate(worker_args: list[str]) -> bool:
    if not worker_args:
        return True
    if all(a in {"-h", "--help"} for a in worker_args):
        return False
    return True


def _command_targets_multi_engine_review_mode(
    cmd: str, _depth: int, posix_quotes: bool
) -> bool:
    if _depth > 5 or not cmd.strip():
        return False

    _, segments = _mask_quoted_and_split_segments(cmd, posix_quotes=posix_quotes)
    inherited_mode = "posix" if posix_quotes else "windows"

    for seg in segments:
        clean_seg = _strip_unquoted_safe_redirects(seg, posix_quotes=posix_quotes)
        if not clean_seg:
            continue

        unwrapped = _unwrap_grouping_segment(clean_seg, posix_quotes=posix_quotes)
        if unwrapped is not None:
            if unwrapped and _command_targets_multi_engine_review(
                unwrapped, _depth + 1, shell_mode=inherited_mode
            ):
                return True
            continue

        for sub_expr in _extract_command_substitutions(clean_seg, posix_quotes=posix_quotes):
            if _command_targets_multi_engine_review(
                sub_expr, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        seg_masked, _ = _mask_quoted_and_split_segments(clean_seg, posix_quotes=posix_quotes)
        rich_tokens = _tokenize_command_segment_rich(clean_seg, posix_quotes=posix_quotes)
        if not rich_tokens:
            continue
        tokens = [t for t, _, _ in rich_tokens]
        tok_offsets = [off for _, off, _ in rich_tokens]
        tok_unquoted = [u for _, _, u in rich_tokens]

        verb_idx, _, split_strings, _, _ = _consume_leading_env_and_wrappers(
            tokens,
            is_readonly_role=False,
            active_role="",
            posix_quotes=posix_quotes,
            token_unquoted=tok_unquoted,
        )
        for sp_cmd in split_strings:
            if _command_targets_multi_engine_review(
                sp_cmd, _depth + 1, shell_mode=inherited_mode
            ):
                return True

        m_ps_var_m = PS_VAR_ASSIGN_SEG_RE.match(seg_masked)
        m_ps_var_c = PS_VAR_ASSIGN_SEG_RE.match(clean_seg) if m_ps_var_m else None
        if m_ps_var_m and m_ps_var_c:
            rhs_masked = seg_masked[m_ps_var_m.end() :].strip()
            rhs_clean = clean_seg[m_ps_var_c.end() :].strip()
            if rhs_masked and not PS_PURE_SCALAR_RHS_MASKED_RE.fullmatch(rhs_masked):
                if _command_targets_multi_engine_review(
                    rhs_clean, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
            continue

        if verb_idx >= len(tokens):
            continue

        if verb_idx > 0 and tokens[verb_idx].lstrip().startswith(("(", "{", "$(")):
            rem_sub = clean_seg[tok_offsets[verb_idx] :].strip()
            post_unwrapped = _unwrap_grouping_segment(rem_sub, posix_quotes=posix_quotes)
            if post_unwrapped is not None:
                if post_unwrapped and _command_targets_multi_engine_review(
                    post_unwrapped, _depth + 1, shell_mode=inherited_mode
                ):
                    return True
                continue

        raw_verb_tok = tokens[verb_idx]
        verb = _normalize_cmd_verb(
            raw_verb_tok,
            posix_escape=_tok_posix_escape(posix_quotes, tok_unquoted, verb_idx),
        )
        rest = tokens[verb_idx + 1 :]
        if not verb or _is_exempt_search_or_echo_or_radio_segment(verb, rest):
            continue

        if _is_multi_engine_review_script_token(verb) or _is_multi_engine_review_script_token(raw_verb_tok):
            if _multi_engine_review_args_require_gate(rest):
                return True
            continue

        if PYTHON_EXEC_RE.match(verb):
            idx_p = 0
            while idx_p < len(rest):
                pt = rest[idx_p]
                if pt == "-":
                    break
                if pt == "-c" or (pt.startswith("-c") and len(pt) > 2):
                    inline_code = (
                        (rest[idx_p + 1] if idx_p + 1 < len(rest) else "")
                        if pt == "-c"
                        else pt[2:]
                    )
                    if (
                        _inline_python_imports_or_executes_worker_bridge(
                            inline_code, ("multi_engine_review",)
                        )
                        is not None
                    ):
                        return True
                    break
                if pt == "-m" or (pt.startswith("-m") and len(pt) > 2):
                    if pt == "-m":
                        mod_name = rest[idx_p + 1].strip().lower() if idx_p + 1 < len(rest) else ""
                        mod_tail = rest[idx_p + 2 :] if idx_p + 1 < len(rest) else []
                    else:
                        mod_name = pt[2:].strip().strip('"').strip("'").lower()
                        mod_tail = rest[idx_p + 1 :]
                    if mod_name == "multi_engine_review" or mod_name.endswith(".multi_engine_review"):
                        if _multi_engine_review_args_require_gate(mod_tail):
                            return True
                    break
                if pt in {"-X", "-W", "--check-hash-based-pycs"}:
                    idx_p += 2
                    continue
                if pt.startswith("-"):
                    idx_p += 1
                    continue
                if _is_multi_engine_review_script_token(pt):
                    if _multi_engine_review_args_require_gate(rest[idx_p + 1 :]):
                        return True
                break
            continue

        if verb in {"powershell", "pwsh"}:
            for scan_idx, scan_tok in enumerate(rest):
                low_scan = scan_tok.lower()
                if low_scan in {"-f", "-file", "/f"}:
                    if scan_idx + 1 < len(rest) and _is_multi_engine_review_script_token(rest[scan_idx + 1]):
                        if _multi_engine_review_args_require_gate(rest[scan_idx + 2 :]):
                            return True
                    break
                if _is_pwsh_command_flag(low_scan):
                    inner_cmd = " ".join(rest[scan_idx + 1 :]).strip()
                    if inner_cmd and _command_targets_multi_engine_review(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                if _is_pwsh_encoded_flag(low_scan) and scan_idx + 1 < len(rest):
                    import base64

                    try:
                        decoded_bytes = base64.b64decode(rest[scan_idx + 1].strip(), validate=True)
                        decoded_cmd = decoded_bytes.decode("utf-16-le")
                    except Exception:
                        return True
                    if _command_targets_multi_engine_review(
                        decoded_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
            idx_ps = 0
            while idx_ps < len(rest):
                tok_ps = rest[idx_ps]
                low_ps = tok_ps.lower()
                if low_ps in {
                    "-noprofile", "-nop", "-noninteractive", "-noni", "-nologo", "-nol",
                    "-noexit", "-noe", "-sta", "-mta", "-login", "-l",
                }:
                    idx_ps += 1
                    continue
                if low_ps in {
                    "-workingdirectory", "-wd", "-configurationfile", "-settingsfile",
                    "-custompipename", "-configurationname", "-cn", "-config", "-version",
                    "-v", "-executionpolicy", "-ep", "-windowstyle", "-w", "-inputformat",
                    "-if", "-outputformat", "-of",
                }:
                    idx_ps += 2
                    continue
                if low_ps in {"-f", "-file", "/f"} or _is_pwsh_command_flag(low_ps) or _is_pwsh_encoded_flag(low_ps):
                    break
                if not low_ps.startswith("-"):
                    inner_cmd = " ".join(rest[idx_ps:]).strip()
                    if inner_cmd and _command_targets_multi_engine_review(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_ps += 1
            continue

        if verb == "cmd":
            idx_c = 0
            while idx_c < len(rest):
                tok_c = rest[idx_c]
                low_c = tok_c.lower()
                if low_c in {"/d", "/s", "/q", "/a", "/u"} or low_c.startswith(("/e:", "/v:", "/f:")):
                    idx_c += 1
                    continue
                if low_c in {"/c", "/k"} or (low_c.startswith(("/c", "/k")) and len(tok_c) > 2):
                    inner_parts = rest[idx_c + 1 :] if len(tok_c) == 2 else [tok_c[2:]] + rest[idx_c + 1 :]
                    inner_cmd = " ".join(inner_parts).strip()
                    if inner_cmd and _command_targets_multi_engine_review(
                        inner_cmd, _depth + 1, shell_mode="windows"
                    ):
                        return True
                    break
                idx_c += 1
            continue

        if verb in {"bash", "sh", "zsh"}:
            idx_b = 0
            while idx_b < len(rest):
                tok_b = rest[idx_b]
                if re.match(r"^-[A-Za-z]*c$", tok_b):
                    if idx_b + 1 < len(rest) and _command_targets_multi_engine_review(
                        rest[idx_b + 1], _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                m_att = re.match(r"^-[A-Za-z]*c(.+)$", tok_b)
                if m_att:
                    if _command_targets_multi_engine_review(
                        m_att.group(1).strip(), _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_b in {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}:
                    idx_b += 2
                    continue
                if tok_b.startswith(("-", "+")):
                    idx_b += 1
                    continue
                if _is_multi_engine_review_script_token(tok_b) and _multi_engine_review_args_require_gate(
                    rest[idx_b + 1 :]
                ):
                    return True
                break
            continue

        if verb == "wsl":
            idx_w = 0
            while idx_w < len(rest):
                tok_w = rest[idx_w]
                if tok_w in {"-d", "--distribution", "-u", "--user", "--cd"}:
                    idx_w += 2
                    continue
                if tok_w in {"-e", "--exec", "--"}:
                    inner_cmd = " ".join(rest[idx_w + 1 :]).strip()
                    if inner_cmd and _command_targets_multi_engine_review(
                        inner_cmd, _depth + 1, shell_mode="posix"
                    ):
                        return True
                    break
                if tok_w.startswith("-"):
                    idx_w += 1
                    continue
                inner_cmd = " ".join(rest[idx_w:]).strip()
                if inner_cmd and _command_targets_multi_engine_review(
                    inner_cmd, _depth + 1, shell_mode="posix"
                ):
                    return True
                break
            continue

        if verb in {"npx", "bunx", "npm", "yarn", "pnpm", "bun"}:
            for call_cmd in _extract_js_runner_call_strings(verb, rest):
                if call_cmd.strip() and _command_targets_multi_engine_review(
                    call_cmd, _depth + 1, shell_mode="auto"
                ):
                    return True
            continue

        if verb in {"uv", "uvx", "pipx", "poetry"}:
            py_seg = _extract_py_runner_inner(verb, rest)
            if py_seg is not None and py_seg[0] in {"pkg_exec", "cmd_exec"} and py_seg[1]:
                if _command_targets_multi_engine_review(
                    _format_inner_tokens_command(py_seg[1]),
                    _depth + 1,
                    shell_mode=inherited_mode,
                ):
                    return True
            continue

        if verb == "xargs":
            x_toks = _extract_xargs_command(rest)
            if x_toks and _command_targets_multi_engine_review(
                _format_inner_tokens_command(x_toks),
                _depth + 1,
                shell_mode=inherited_mode,
            ):
                return True
            continue

        if verb == "find":
            f_i = 0
            while f_i < len(rest):
                if rest[f_i].lower() in {"-exec", "-execdir", "-ok", "-okdir"}:
                    end_i = f_i + 1
                    while end_i < len(rest) and rest[end_i] not in {";", "+"}:
                        end_i += 1
                    inner_f = [t for t in rest[f_i + 1 : end_i] if t != "{}"]
                    if inner_f and _command_targets_multi_engine_review(
                        _format_inner_tokens_command(inner_f),
                        _depth + 1,
                        shell_mode=inherited_mode,
                    ):
                        return True
                    f_i = end_i + 1
                    continue
                f_i += 1

    return False


def _command_targets_multi_engine_review(
    cmd: str, _depth: int = 0, shell_mode: str = "auto"
) -> bool:
    if not isinstance(cmd, str) or not cmd.strip() or _depth > 5:
        return False
    if shell_mode == "windows":
        return _command_targets_multi_engine_review_mode(cmd, _depth, posix_quotes=False)
    if shell_mode == "posix":
        return _command_targets_multi_engine_review_mode(cmd, _depth, posix_quotes=True)
    return _command_targets_multi_engine_review_mode(
        cmd, _depth, posix_quotes=False
    ) or _command_targets_multi_engine_review_mode(cmd, _depth, posix_quotes=True)


def check_multi_engine_review_gate(
    cmd: str, payload: dict, repo_root_str: str = ""
) -> tuple[str, str]:
    if not _command_targets_multi_engine_review(cmd):
        return "allow", ""
    if _has_verified_user_codex_slash(payload) or _has_verified_user_hermes_slash(payload):
        return "allow", ""
    caller_role = _resolve_active_role(payload)
    if caller_role not in CROSS_REVIEW_EXEMPT_ROLES:
        return (
            "deny",
            "Cross-Review Policy Violation: 'multi_engine_review.py' requires an explicit '/codex' or '/hermes' user slash command, or a local-transcript bound 'first-reviewer' / 'tech-expert' role.",
        )
    eff_repo = repo_root_str or normalize_path(str(resolve_repo_root(payload)))
    auth_pairs = build_authorized_root_pairs(payload, eff_repo)
    if _is_strict_non_slash_exempt_review_cmd(
        cmd, eff_repo, "multi_engine_review", authorized_root_pairs=auth_pairs
    ):
        return "allow", ""
    return (
        "deny",
        "Cross-Review Exemption Violation: Non-slash 'multi_engine_review.py' invocation by bound reviewer must be a single clean Python command targeting exact repo scripts/harness/multi_engine_review.py with strictly allowlisted read-only review/status flags.",
    )
