import sys

sys.dont_write_bytecode = True

import os
import re
from pathlib import Path

from validators.catalog_roles import (
    AGENTS_MD_TEMPLATE_BUDGET_BYTES,
    FLAT_HOOK_EVENTS,
    FORBIDDEN_SKILL_PATTERNS,
    GROUPED_HOOK_EVENTS,
    IGNORED_SKILL_SCAN_DIRS,
    MAX_RULE_FILE_BYTES,
    VALID_RULE_TRIGGERS,
    parse_frontmatter,
)

FENCE_RE = re.compile(r"^`{3,}")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MD_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
RULE_INCLUDE_RE = re.compile(r"@\[([^\]]*)\]\(([^)\n]*)\)")
SKILL_REL_PATH_RE = re.compile(r"\.agents/skills/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+")
PROJECT_CUSTOM_BLOCK_RE = re.compile(
    r"<!--\s*PROJECT-CUSTOM:START\s*-->[\s\S]*?(?:<!--\s*PROJECT-CUSTOM:END\s*-->|\Z)",
    re.IGNORECASE,
)

_HOOK_PYTHON_EXES = {"python", "python3", "py", "python.exe", "python3.exe", "py.exe"}
_HOOK_PYTHON_VERSIONED_RE = re.compile(r"^python3\.\d+(?:\.exe)?$", re.IGNORECASE)
_HOOK_SHELL_EXES = {"sh", "bash", "zsh", "pwsh", "pwsh.exe", "powershell", "powershell.exe", "cmd", "cmd.exe"}
_HOOK_NODE_EXES = {"node", "nodejs", "node.exe"}
_HOOK_DIRECT_SCRIPT_EXTS = (
    ".py",
    ".pyc",
    ".pyo",
    ".pyw",
    ".sh",
    ".bash",
    ".zsh",
    ".ps1",
    ".bat",
    ".cmd",
    ".js",
    ".mjs",
    ".cjs",
)
_WINDOWS_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")
_PLANTED_PYTHON_EXE_RE = re.compile(r"\Apython[^/\\]*\.(?:exe|bat|cmd|com)\Z", re.IGNORECASE)
_PLANTED_AGY_NODE_RE = re.compile(r"\Aagy-node(?:\.(?:exe|bat|cmd|com|ps1|sh))?\Z", re.IGNORECASE)


def _strip_win_extended_prefix(path_str: str) -> str:
    low = path_str.lower()
    if low.startswith("\\\\?\\unc\\"):
        return "\\\\" + path_str[8:]
    if low.startswith("//?/unc/"):
        return "//" + path_str[8:]
    if low.startswith(("\\\\?\\", "//?/")):
        return path_str[4:]
    return path_str


def _clean_path_obj(p: Path) -> Path:
    return Path(_strip_win_extended_prefix(str(p)))


def _resolve_clean(p: Path) -> Path:
    return Path(_strip_win_extended_prefix(str(p.resolve(strict=False))))


def _is_symlink_or_junction(p: Path) -> bool:
    try:
        if p.is_symlink():
            return True
    except OSError:
        return True
    is_junc = getattr(os.path, "isjunction", None)
    if callable(is_junc):
        try:
            if is_junc(p):
                return True
        except OSError:
            return True
    try:
        st = os.lstat(p)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return bool(getattr(st, "st_file_attributes", 0) & 0x400) and (
        getattr(st, "st_reparse_tag", 0) in (0, 0xA0000003, 0xA000000C)
    )


def _check_reparse(path_obj: Path) -> bool:
    vh_mod = sys.modules.get("validate_harness")
    if vh_mod is not None:
        fn = vh_mod.__dict__.get("_is_symlink_or_junction")
        if callable(fn) and fn is not _is_symlink_or_junction:
            return bool(fn(path_obj))
    return _is_symlink_or_junction(path_obj)


def _check_containment(
    path: Path,
    resolved_base: Path,
    label: str = "",
    *,
    reject_any_reparse: bool = False,
) -> list[str]:
    vh_mod = sys.modules.get("validate_harness")
    if vh_mod is not None:
        fn = vh_mod.__dict__.get("_check_workspace_containment_no_escape")
        if callable(fn) and fn is not _check_workspace_containment_no_escape:
            return fn(path, resolved_base, label, reject_any_reparse=reject_any_reparse)
    return _check_workspace_containment_no_escape(
        path, resolved_base, label, reject_any_reparse=reject_any_reparse
    )


def strip_code_blocks_and_inline(markdown_text):
    """Remove fenced code blocks and inline code spans before link extraction."""
    outside_fences = []
    in_fence = False
    fence_marker = None
    for line in markdown_text.splitlines():
        stripped = line.strip()
        m = FENCE_RE.match(stripped)
        if m:
            ticks = m.group(0)
            if not in_fence:
                in_fence = True
                fence_marker = ticks
            elif len(ticks) >= len(fence_marker):
                in_fence = False
                fence_marker = None
            continue
        if not in_fence:
            outside_fences.append(INLINE_CODE_RE.sub("", line))
    return "\n".join(outside_fences)


def _has_existing_or_symlink_chain(start_parent: Path, segments: list[str]) -> bool:
    cur = start_parent
    for seg in segments:
        cur = cur / seg
        try:
            if _check_reparse(cur):
                return True
        except OSError:
            return False
    try:
        return cur.exists()
    except OSError:
        return False


def _check_workspace_containment_no_escape(
    path: Path,
    resolved_base: Path,
    label: str = "",
    *,
    reject_any_reparse: bool = False,
) -> list[str]:
    eff_label = label or path.as_posix()
    clean_path = _clean_path_obj(path)
    clean_base = _clean_path_obj(resolved_base)
    try:
        norm_resolved_base = _resolve_clean(clean_base)
    except (OSError, RuntimeError):
        return [f"{eff_label} resolves outside workspace boundary"]

    walk_root: Path | None = None
    rel_parts: tuple[str, ...] = ()

    try:
        rel_parts = clean_path.relative_to(norm_resolved_base).parts
        walk_root = norm_resolved_base
    except ValueError:
        try:
            rel_parts = clean_path.relative_to(clean_base).parts
            walk_root = clean_base
        except ValueError:
            anc_chain = [clean_path, *clean_path.parents]
            for anc in reversed(anc_chain):
                try:
                    if _resolve_clean(anc) == norm_resolved_base:
                        walk_root = anc
                        rel_parts = clean_path.relative_to(anc).parts
                        break
                except (OSError, RuntimeError, ValueError):
                    continue

    if walk_root is None:
        return [f"{eff_label} resolves outside workspace boundary"]

    cur = walk_root
    for seg in rel_parts:
        cur = cur / seg
        if _check_reparse(cur):
            try:
                cur_res = _resolve_clean(cur)
                cur_res.relative_to(norm_resolved_base)
            except (OSError, RuntimeError, ValueError):
                return [
                    f"{eff_label} traverses escaping symlink or NTFS junction '{seg}' outside workspace boundary"
                ]
            cur_abs = Path(_strip_win_extended_prefix(os.path.abspath(str(cur))))
            cur_res_abs = Path(_strip_win_extended_prefix(os.path.abspath(str(cur_res))))
            if reject_any_reparse or cur_res_abs == cur_abs:
                return [
                    f"{eff_label} must not traverse symlink or NTFS junction '{seg}'"
                ]
        try:
            _resolve_clean(cur).relative_to(norm_resolved_base)
        except (OSError, RuntimeError, ValueError):
            return [f"{eff_label} resolves outside workspace boundary"]

    try:
        _resolve_clean(clean_path).relative_to(norm_resolved_base)
    except (OSError, RuntimeError, ValueError):
        return [f"{eff_label} resolves outside workspace boundary"]

    return []


def _validate_workspace_rule_includes(
    rule_path: Path, text: str, base_dir: Path, rel_label: str
) -> list[str]:
    errors: list[str] = []
    base_root = Path(base_dir)
    stripped = strip_code_blocks_and_inline(text)
    for match in RULE_INCLUDE_RE.finditer(stripped):
        label = match.group(1)
        raw_target = match.group(2)
        if "\x00" in raw_target or "%00" in raw_target.lower():
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target!r})' in {rel_label} contains prohibited NUL byte"
            )
            continue

        target_clean = raw_target.strip()
        if not target_clean:
            errors.append(f"Workspace rule include '@[{label}]()' in {rel_label} has an empty target path")
            continue

        low_target = target_clean.lower()
        if low_target.startswith(("file:", "http:", "https:")):
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} must use a relative workspace path, not URI '{target_clean}'"
            )
            continue

        target_path_str = target_clean.split("#", 1)[0].strip()
        if not target_path_str:
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} has an empty file target"
            )
            continue

        if target_path_str.startswith("~"):
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} cannot use home-relative '~' path"
            )
            continue

        if (
            target_path_str.startswith(("\\\\", "//", "/", "\\"))
            or re.match(r"^[A-Za-z]:", target_path_str)
            or os.path.isabs(target_path_str)
        ):
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} must be a relative workspace path "
                "(absolute, Windows drive, and UNC paths are forbidden)"
            )
            continue

        norm_rel = target_path_str.replace("\\", "/")
        raw_segments = [seg for seg in norm_rel.split("/") if seg != ""]
        if not raw_segments or ".." in raw_segments:
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} escapes workspace boundary via '..' traversal"
            )
            continue

        segments = [seg for seg in raw_segments if seg != "."]
        if not segments:
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} does not reference a valid workspace file"
            )
            continue

        cand_from_rule = rule_path.parent.joinpath(*segments)
        cand_from_base = base_root.joinpath(*segments)
        if rule_path.parent != base_root and _has_existing_or_symlink_chain(rule_path.parent, segments):
            candidate_path = cand_from_rule
        else:
            candidate_path = cand_from_base

        resolved_base = _resolve_clean(base_root)
        inc_contain_errs = _check_containment(
            candidate_path,
            resolved_base,
            f"Workspace rule include '@[{label}]({raw_target})' in {rel_label}",
            reject_any_reparse=False,
        )
        if inc_contain_errs:
            errors.extend(inc_contain_errs)
            continue

        try:
            resolved_target = _resolve_clean(candidate_path)
            resolved_target.relative_to(resolved_base)
        except (OSError, RuntimeError, ValueError):
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} resolves outside workspace boundary"
            )
            continue

        if not candidate_path.is_file():
            errors.append(
                f"Workspace rule include '@[{label}]({raw_target})' in {rel_label} references missing file '{target_path_str}'"
            )

    return errors


def validate_rules_directory(base_dir):
    base_root = Path(base_dir)
    resolved_base = _resolve_clean(base_root)
    rules_dir = base_root / ".agents" / "rules"
    errors = []

    containment_errs = _check_containment(
        rules_dir, resolved_base, ".agents/rules", reject_any_reparse=True
    )
    if containment_errs:
        return containment_errs

    if not rules_dir.is_dir():
        errors.append(f"Directory not found: {rules_dir}")
        return errors

    rule_files = sorted(
        [
            p
            for p in rules_dir.iterdir()
            if p.name.lower().endswith(".md") and p.name.lower() != "readme.md"
        ],
        key=lambda p: p.name,
    )
    if not rule_files:
        errors.append("No rule markdown files found in .agents/rules")
        return errors

    for rule_path in rule_files:
        rel_rule = f".agents/rules/{rule_path.name}"
        rule_contain_errs = _check_containment(
            rule_path, resolved_base, rel_rule, reject_any_reparse=True
        )
        if rule_contain_errs:
            errors.extend(rule_contain_errs)
            continue
        if not rule_path.is_file():
            errors.append(f"Rule path is not a regular file: {rel_rule}")
            continue
        try:
            raw_bytes = rule_path.read_bytes()
        except Exception as e:
            errors.append(f"Failed to read {rel_rule}: {e}")
            continue

        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM detected in {rel_rule} (Antigravity CLI rule loader requires UTF-8 without BOM)")
            raw_bytes = raw_bytes[3:]

        if len(raw_bytes) > MAX_RULE_FILE_BYTES:
            errors.append(
                f"Rule file size {len(raw_bytes)} bytes exceeds {MAX_RULE_FILE_BYTES}-byte CLI limit in {rel_rule}"
            )

        try:
            content = raw_bytes.decode("utf-8")
        except Exception as e:
            errors.append(f"Invalid UTF-8 encoding in {rel_rule}: {e}")
            continue

        metadata, body = parse_frontmatter(content)
        if not isinstance(metadata, dict):
            errors.append(f"Invalid frontmatter in {rel_rule}: {metadata}")
            continue

        trigger = metadata.get("trigger")
        if not trigger or trigger not in VALID_RULE_TRIGGERS:
            errors.append(
                f"Invalid or missing trigger '{trigger}' in {rel_rule}: must be one of {sorted(VALID_RULE_TRIGGERS)}"
            )
        else:
            if trigger == "model_decision":
                desc = metadata.get("description")
                if not isinstance(desc, str) or not desc.strip():
                    errors.append(f"Missing required 'description' for trigger 'model_decision' in {rel_rule}")
            elif trigger == "glob":
                globs = metadata.get("globs")
                has_globs = (isinstance(globs, str) and bool(globs.strip())) or (
                    isinstance(globs, list) and len(globs) > 0
                )
                if not has_globs:
                    errors.append(f"Missing required 'globs' for trigger 'glob' in {rel_rule}")

        if not body.strip():
            errors.append(f"Empty rule body in {rel_rule}")

        errors.extend(_validate_workspace_rule_includes(rule_path, content, Path(base_dir), rel_rule))

    return errors


def _strip_outer_quotes(token: str) -> str:
    if len(token) >= 2 and ((token[0] == '"' and token[-1] == '"') or (token[0] == "'" and token[-1] == "'")):
        return token[1:-1]
    return token


def _validate_hook_handler(handler, ctx_label, agents_root, errors, require_local_script: bool = False):
    import shlex

    if not isinstance(handler, dict):
        errors.append(f"Hook handler in {ctx_label} must be a JSON object")
        return

    h_type = handler.get("type")
    if h_type != "command":
        errors.append(f"Hook handler in {ctx_label} must specify type 'command' (got '{h_type}')")

    cmd = handler.get("command")
    if not isinstance(cmd, str) or not cmd.strip():
        errors.append(f"Hook handler in {ctx_label} missing non-empty 'command'")
        return

    try:
        raw_tokens = shlex.split(cmd, posix=False)
    except ValueError:
        raw_tokens = cmd.split()

    tokens = [_strip_outer_quotes(tok) for tok in raw_tokens]
    if not tokens or not tokens[0]:
        errors.append(f"Hook handler in {ctx_label} missing executable token in 'command'")
        return

    first_tok = tokens[0]
    exe_base = first_tok.replace("\\", "/").rsplit("/", 1)[-1].lower()
    is_python_exe = exe_base in _HOOK_PYTHON_EXES or bool(_HOOK_PYTHON_VERSIONED_RE.match(exe_base))

    script_arg = None
    if is_python_exe:
        i = 1
        while i < len(tokens):
            tok = tokens[i]
            if not tok:
                i += 1
                continue
            if tok == "--":
                if i + 1 < len(tokens) and tokens[i + 1]:
                    script_arg = tokens[i + 1]
                break
            if tok in ("-c", "-m") or (
                not tok.startswith("--") and (tok.startswith("-c") or tok.startswith("-m"))
            ):
                errors.append(
                    f"Hook command in {ctx_label} must invoke a relative hook script under .agents/, "
                    f"not inline '{tok}'"
                )
                return
            if tok in ("-X", "-W", "--check-hash-based-pycs"):
                i += 2 if i + 1 < len(tokens) else 1
                continue
            if tok.startswith("-"):
                i += 1
                continue
            script_arg = tok
            break

        if not script_arg:
            errors.append(f"Hook command in {ctx_label} missing target hook script path after '{first_tok}'")
            return
    elif exe_base in _HOOK_SHELL_EXES:
        i = 1
        while i < len(tokens):
            tok = tokens[i]
            if not tok:
                i += 1
                continue
            tok_low = tok.lower()
            if (
                tok_low in ("-c", "-command", "-encodedcommand", "-e", "-enc", "/c", "/k")
                or tok_low.startswith(("/c", "/k"))
                or (
                    tok_low.startswith("-")
                    and not tok_low.startswith("--")
                    and "c" in tok_low[1:]
                    and exe_base in {"sh", "bash", "zsh"}
                )
            ):
                script_arg = None
                break
            if tok_low in ("-file", "-f"):
                if i + 1 < len(tokens) and tokens[i + 1]:
                    script_arg = tokens[i + 1]
                break
            if tok_low in ("-executionpolicy", "-ep", "-o", "-workingdirectory"):
                i += 2 if i + 1 < len(tokens) else 1
                continue
            if tok.startswith("-") or (exe_base in {"cmd", "cmd.exe"} and tok.startswith("/")):
                i += 1
                continue
            script_arg = tok
            break
    elif exe_base in _HOOK_NODE_EXES:
        i = 1
        while i < len(tokens):
            tok = tokens[i]
            if not tok:
                i += 1
                continue
            tok_low = tok.lower()
            if tok_low in ("-e", "--eval", "-p", "--print", "-i", "--interactive") or tok_low.startswith(
                ("--eval=", "--print=")
            ):
                script_arg = None
                break
            if tok_low in ("-r", "--require", "--import", "--loader"):
                i += 2 if i + 1 < len(tokens) else 1
                continue
            if tok.startswith("-"):
                i += 1
                continue
            script_arg = tok
            break
    elif (
        exe_base.endswith(_HOOK_DIRECT_SCRIPT_EXTS)
        or first_tok.lower().startswith("file:")
        or first_tok.startswith((".", "\\\\", "//"))
        or "/" in first_tok
        or "\\" in first_tok
        or bool(_WINDOWS_DRIVE_PREFIX_RE.match(first_tok))
    ):
        script_arg = first_tok

    if script_arg is None:
        if require_local_script:
            errors.append(
                f"Hook command '{cmd}' in {ctx_label} must resolve to an existing workspace-contained "
                "local hook script under .agents/hooks/ (inline shell/interpreter commands and external binaries are forbidden)"
            )
        return

    # Rule 1 (Relative-Only): reject absolute, root (/ or \), Windows drive, UNC, or file:// paths.
    if (
        script_arg.lower().startswith("file:")
        or script_arg.startswith(("\\\\", "//", "/", "\\"))
        or bool(_WINDOWS_DRIVE_PREFIX_RE.match(script_arg))
        or os.path.isabs(script_arg)
    ):
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} must be a relative path under .agents/ "
            "(absolute, Windows drive, UNC, and file:// paths are forbidden)"
        )
        return

    # Rule 2 ('..' Traversal & Symlink Escape): keep resolved target strictly inside .agents/.
    norm_rel = script_arg.replace("\\", "/")
    segments = [seg for seg in norm_rel.split("/") if seg != ""]
    if not segments or ".." in segments:
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} escapes .agents/ via '..' parent traversal"
        )
        return

    if require_local_script and len(segments) >= 2 and segments[0] == ".agents" and segments[1].lower() == "hooks":
        segments = segments[1:]

    agents_root_path = Path(agents_root)
    candidate_path = agents_root_path.joinpath(*segments)
    try:
        resolved_agents_root = _resolve_clean(agents_root_path)
        resolved_script = _resolve_clean(candidate_path)
        resolved_script.relative_to(resolved_agents_root)
    except (OSError, RuntimeError, ValueError):
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} resolves outside .agents/ boundary"
        )
        return

    seg_contain_errs = _check_containment(
        candidate_path,
        resolved_agents_root,
        f"Hook command script '{script_arg}' in {ctx_label}",
        reject_any_reparse=require_local_script,
    )
    if seg_contain_errs:
        errors.extend(seg_contain_errs)
        return

    if require_local_script and segments[0].lower() != "hooks":
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} must reside under .agents/hooks/"
        )

    # Rule 3 (CLI v1.5.28+ Bundle Hygiene): flag dot-prefixed and __pycache__ segments WITHOUT early return
    # so Rule 4 still appends "does not exist relative to .agents/" when the target file is missing.
    hygiene_segments = [seg for seg in segments if seg.startswith(".") or seg.lower() == "__pycache__"]
    if hygiene_segments:
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} contains dot-prefixed or '__pycache__' "
            f"segment(s) {hygiene_segments} rejected by CLI v1.5.28+ plugin bundle hygiene"
        )

    # Rule 4 (Existence relative to .agents/):
    if not candidate_path.is_file():
        errors.append(
            f"Hook command script '{script_arg}' in {ctx_label} does not exist relative to .agents/ "
            f"(expected {candidate_path.as_posix()})"
        )


def validate_hooks_config(base_dir):
    import json

    base_root = Path(base_dir)
    resolved_base = _resolve_clean(base_root)
    agents_root = base_root / ".agents"
    hooks_json_path = agents_root / "hooks.json"
    errors = []

    contain_errs = _check_containment(
        hooks_json_path, resolved_base, ".agents/hooks.json", reject_any_reparse=True
    )
    if contain_errs:
        return contain_errs

    if not hooks_json_path.is_file():
        errors.append("Missing hooks configuration file: .agents/hooks.json")
        return errors

    try:
        raw_bytes = hooks_json_path.read_bytes()
    except Exception as e:
        errors.append(f"Failed to read .agents/hooks.json: {e}")
        return errors

    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        errors.append("UTF-8 BOM detected in .agents/hooks.json")
        raw_bytes = raw_bytes[3:]

    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as e:
        errors.append(f"Invalid JSON in .agents/hooks.json: {e}")
        return errors

    if not isinstance(data, dict):
        errors.append(".agents/hooks.json root must be a JSON object")
        return errors

    if "hooks" in data:
        errors.append(".agents/hooks.json must not wrap root definitions inside a top-level 'hooks' key")
        return errors

    safety_cfg = data.get("terukirdo-safety-policy")
    if not isinstance(safety_cfg, dict):
        errors.append("Missing required 'terukirdo-safety-policy' object in .agents/hooks.json")
    else:
        if safety_cfg.get("enabled") is not True:
            errors.append("Hook policy 'terukirdo-safety-policy.enabled' in .agents/hooks.json must be true")
        if "PreToolUse" not in safety_cfg:
            errors.append("Hook policy 'terukirdo-safety-policy' in .agents/hooks.json must define 'PreToolUse'")

    for policy_name, policy_cfg in data.items():
        if not isinstance(policy_cfg, dict):
            errors.append(f"Hook policy '{policy_name}' in .agents/hooks.json must be an object")
            continue

        for key, val in policy_cfg.items():
            if key == "enabled":
                if not isinstance(val, bool):
                    errors.append(f"Hook policy '{policy_name}.enabled' must be a boolean")
            elif key in GROUPED_HOOK_EVENTS:
                if not isinstance(val, list) or not val:
                    errors.append(f"Grouped hook event '{policy_name}.{key}' must be a non-empty list")
                    continue
                union_matcher_tokens = set()
                has_valid_group_matcher = False
                for idx, group in enumerate(val):
                    ctx = f"{policy_name}.{key}[{idx}]"
                    if not isinstance(group, dict):
                        errors.append(f"{ctx} must be an object with 'matcher' and 'hooks'")
                        continue
                    matcher = group.get("matcher")
                    if not isinstance(matcher, str) or not matcher.strip():
                        errors.append(f"{ctx} missing non-empty 'matcher'")
                    else:
                        has_valid_group_matcher = True
                        matcher_tokens = {tok.strip() for tok in matcher.split("|") if tok.strip()}
                        union_matcher_tokens |= matcher_tokens
                        for req_tool in ("write_file", "edit_file"):
                            if req_tool not in matcher_tokens:
                                errors.append(
                                    f"{ctx} matcher must include CLI v1.5.7 tool '{req_tool}' (got '{matcher}')"
                                )
                    nested_hooks = group.get("hooks")
                    if not isinstance(nested_hooks, list) or not nested_hooks:
                        errors.append(f"{ctx} missing non-empty 'hooks' handler list")
                        continue
                    for h_idx, handler in enumerate(nested_hooks):
                        _validate_hook_handler(handler, f"{ctx}.hooks[{h_idx}]", agents_root, errors)
                if policy_name == "terukirdo-safety-policy" and key == "PreToolUse" and has_valid_group_matcher:
                    for req_pre_tool in (
                        "run_command",
                        "write_file",
                        "edit_file",
                        "notebook_edit",
                        "write_to_file",
                        "replace_file_content",
                        "multi_replace_file_content",
                        "invoke_subagent",
                        "define_subagent",
                        "run_workflow",
                        "swarm",
                    ):
                        if req_pre_tool not in union_matcher_tokens:
                            errors.append(
                                f"{policy_name}.PreToolUse matchers must include Terukirdo v6.1 gated tool '{req_pre_tool}'"
                            )
            elif key in FLAT_HOOK_EVENTS:
                if not isinstance(val, list) or not val:
                    errors.append(f"Flat hook event '{policy_name}.{key}' must be a non-empty list of handlers")
                    continue
                is_user_prompt_submit = key == "UserPromptSubmit"
                for idx, handler in enumerate(val):
                    ctx = f"{policy_name}.{key}[{idx}]"
                    if isinstance(handler, dict) and "hooks" in handler:
                        if not is_user_prompt_submit:
                            errors.append(
                                f"Flat hook event '{ctx}' must NOT wrap handlers inside a nested 'hooks' key "
                                "(Antigravity CLI v1.5.7 requires flat handler objects for Stop/SessionStart/PreInvocation/PostInvocation)"
                            )
                            continue
                        if "matcher" in handler and handler["matcher"] is not None and not isinstance(handler["matcher"], str):
                            errors.append(f"{ctx}.matcher must be a string when specified on UserPromptSubmit")
                        nested_ups = handler.get("hooks")
                        if not isinstance(nested_ups, list) or not nested_ups:
                            errors.append(f"{ctx} missing non-empty 'hooks' handler list")
                            continue
                        for h_idx, sub_h in enumerate(nested_ups):
                            _validate_hook_handler(
                                sub_h,
                                f"{ctx}.hooks[{h_idx}]",
                                agents_root,
                                errors,
                                require_local_script=True,
                            )
                        continue
                    _validate_hook_handler(
                        handler,
                        ctx,
                        agents_root,
                        errors,
                        require_local_script=is_user_prompt_submit,
                    )
            else:
                errors.append(f"Unsupported hook event or field '{key}' in '{policy_name}' (.agents/hooks.json)")

    return errors


def validate_skills_directory(base_dir, strict=False):
    skills_dir = Path(base_dir) / ".agents" / "skills"
    errors = []

    if not skills_dir.is_dir():
        errors.append(f"Directory not found: {skills_dir}")
        return errors

    skill_folders = sorted(
        [
            d
            for d in skills_dir.iterdir()
            if d.is_dir() and d.name not in IGNORED_SKILL_SCAN_DIRS and not d.name.startswith(".")
        ],
        key=lambda p: p.name,
    )
    if not skill_folders:
        errors.append("No skill directories found in .agents/skills")
        return errors

    for folder in skill_folders:
        skill_md = folder / "SKILL.md"
        rel_skill = f".agents/skills/{folder.name}/SKILL.md"
        if not skill_md.is_file():
            errors.append(f"Missing skill definition file: {rel_skill}")
            continue

        try:
            raw_bytes = skill_md.read_bytes()
            if raw_bytes.startswith(b"\xef\xbb\xbf"):
                errors.append(f"UTF-8 BOM detected in {rel_skill}")
                raw_bytes = raw_bytes[3:]
            content = raw_bytes.decode("utf-8")
        except Exception as e:
            errors.append(f"Failed to read {rel_skill}: {e}")
            continue

        metadata, _ = parse_frontmatter(content)
        if not isinstance(metadata, dict):
            errors.append(f"Invalid frontmatter in {rel_skill}: {metadata}")
            continue

        name = metadata.get("name")
        if name != folder.name:
            errors.append(f"Skill name mismatch in {rel_skill}: frontmatter name '{name}' != folder name '{folder.name}'")

        description = metadata.get("description")
        if not isinstance(description, str) or not description.strip():
            errors.append(f"Missing or empty description in {rel_skill} frontmatter")
        elif description.strip().endswith("implementa"):
            errors.append(f"Truncated description detected in {rel_skill}")

    if strict:
        for md_path in sorted(skills_dir.rglob("*.md")):
            if any(
                part in IGNORED_SKILL_SCAN_DIRS or part.startswith(".")
                for part in md_path.relative_to(skills_dir).parts
            ):
                continue
            rel_md = md_path.relative_to(base_dir).as_posix()
            try:
                text = md_path.read_text(encoding="utf-8")
            except Exception as e:
                errors.append(f"Failed to read {rel_md}: {e}")
                continue

            for forbidden in FORBIDDEN_SKILL_PATTERNS:
                if forbidden in text:
                    errors.append(f"Forbidden pattern '{forbidden}' found in {rel_md}")

            if rel_md == ".agents/skills/cluedoc/SKILL.md":
                for cluedoc_forbidden in ("<!-- cluedoc:start -->", "without being asked"):
                    if cluedoc_forbidden in text:
                        errors.append(f"Protocol-conflicting pattern '{cluedoc_forbidden}' found in {rel_md}")

            stripped = strip_code_blocks_and_inline(text)
            for match in MD_LINK_RE.finditer(stripped):
                raw_target = match.group(2).strip()
                target = raw_target.split("#", 1)[0].strip()
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                resolved = (md_path.parent / target).resolve()
                if not resolved.exists():
                    errors.append(f"Broken relative markdown link '{raw_target}' in {rel_md}")

            for match in SKILL_REL_PATH_RE.finditer(stripped):
                ref_rel = match.group(0).rstrip(".,;:)")
                if not (Path(base_dir) / ref_rel).exists():
                    errors.append(f"Missing referenced skill path '{ref_rel}' in {rel_md}")

    return errors


def validate_skills_json(base_dir: Path | str) -> list[str]:
    import json

    base_root = Path(base_dir)
    resolved_base = _resolve_clean(base_root)
    agents_dir = base_root / ".agents"
    skills_json_path = agents_dir / "skills.json"

    if _check_reparse(agents_dir):
        contain_agents = _check_containment(
            agents_dir, resolved_base, ".agents", reject_any_reparse=True
        )
        if contain_agents:
            return contain_agents

    try:
        exists_or_link = os.path.lexists(skills_json_path) or _check_reparse(skills_json_path)
    except OSError:
        exists_or_link = False
    if not exists_or_link:
        return []

    contain_errs = _check_containment(
        skills_json_path, resolved_base, ".agents/skills.json", reject_any_reparse=True
    )
    if contain_errs:
        return contain_errs

    if _check_reparse(skills_json_path) or not skills_json_path.is_file():
        return [".agents/skills.json must be a regular file inside workspace boundary"]

    errors: list[str] = []
    try:
        raw_bytes = skills_json_path.read_bytes()
    except Exception as e:
        return [f"Failed to read .agents/skills.json: {e}"]

    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        errors.append("UTF-8 BOM detected in .agents/skills.json")
        raw_bytes = raw_bytes[3:]

    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as e:
        return [*errors, f"Invalid JSON in .agents/skills.json: {e}"]

    if not isinstance(data, dict):
        return [*errors, ".agents/skills.json root must be a JSON object"]

    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        errors.append(".agents/skills.json must define a non-empty 'entries' list")
        return errors

    resolved_base = _resolve_clean(base_root)
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f".agents/skills.json entries[{idx}] must be a JSON object")
            continue
        raw_p = entry.get("path")
        if not isinstance(raw_p, str) or not raw_p.strip():
            errors.append(f".agents/skills.json entries[{idx}] missing non-empty string 'path'")
            continue
        clean_p = raw_p.strip()
        if (
            clean_p.lower().startswith("file:")
            or clean_p.startswith(("~", "/", "\\", "\\\\", "//"))
            or bool(_WINDOWS_DRIVE_PREFIX_RE.match(clean_p))
            or os.path.isabs(clean_p)
        ):
            errors.append(
                f".agents/skills.json entries[{idx}].path '{raw_p}' must be a workspace-relative path inside repository root"
            )
            continue
        segments = [seg for seg in clean_p.replace("\\", "/").split("/") if seg != ""]
        if not segments or ".." in segments or "." in segments:
            errors.append(
                f".agents/skills.json entries[{idx}].path '{raw_p}' must not contain '..' or '.' traversal segments"
            )
            continue
        cand_dir = base_root.joinpath(*segments)
        entry_contain_errs = _check_containment(
            cand_dir,
            resolved_base,
            f".agents/skills.json entries[{idx}].path '{raw_p}'",
            reject_any_reparse=True,
        )
        if entry_contain_errs:
            errors.extend(entry_contain_errs)
            continue
        if _check_reparse(cand_dir) or not cand_dir.is_dir():
            errors.append(
                f".agents/skills.json entries[{idx}].path '{raw_p}' does not exist as a directory"
            )

    return errors


def _validate_slash_codex_skill_md(base_dir: Path | str) -> list[str]:
    base_root = Path(base_dir)
    resolved_base = _resolve_clean(base_root)
    rel_skill = "docs/harness/slash-skills/codex/SKILL.md"
    skill_md = base_root / "docs" / "harness" / "slash-skills" / "codex" / "SKILL.md"
    contain_errs = _check_containment(
        skill_md, resolved_base, rel_skill, reject_any_reparse=True
    )
    if contain_errs:
        return contain_errs
    if _check_reparse(skill_md):
        return [f"Symlinked or junctioned slash-skill definition is forbidden: {rel_skill}"]
    if not skill_md.is_file():
        return [f"Missing required slash-skill definition: {rel_skill}"]

    errors: list[str] = []
    try:
        raw_bytes = skill_md.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM detected in {rel_skill}")
            raw_bytes = raw_bytes[3:]
        text = raw_bytes.decode("utf-8")
    except Exception as e:
        return [f"Failed to read {rel_skill}: {e}"]

    metadata, _ = parse_frontmatter(text)
    if not isinstance(metadata, dict):
        errors.append(f"Invalid frontmatter in {rel_skill}: {metadata}")
    else:
        if metadata.get("name") != "codex":
            errors.append(
                f"Slash-skill name mismatch in {rel_skill}: frontmatter name '{metadata.get('name')}' != 'codex'"
            )
        desc = metadata.get("description")
        if not isinstance(desc, str) or not desc.strip():
            errors.append(f"Missing or empty description in {rel_skill} frontmatter")
        elif "/codex" not in desc:
            errors.append(f"Slash-skill {rel_skill} frontmatter description must document '/codex'")

    for forbidden in FORBIDDEN_SKILL_PATTERNS:
        if forbidden in text:
            errors.append(f"Forbidden pattern '{forbidden}' found in {rel_skill}")

    stripped = strip_code_blocks_and_inline(text)
    for match in MD_LINK_RE.finditer(stripped):
        raw_target = match.group(2).strip()
        target = raw_target.split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        resolved = (skill_md.parent / target).resolve(strict=False)
        try:
            resolved.relative_to(resolved_base)
        except (OSError, RuntimeError, ValueError):
            errors.append(
                f"Relative markdown link '{raw_target}' in {rel_skill} resolves outside workspace boundary"
            )
            continue
        if not resolved.exists():
            errors.append(f"Broken relative markdown link '{raw_target}' in {rel_skill}")

    for match in SKILL_REL_PATH_RE.finditer(stripped):
        ref_rel = match.group(0).rstrip(".,;:)")
        if not (base_root / ref_rel).exists():
            errors.append(f"Missing referenced skill path '{ref_rel}' in {rel_skill}")

    return errors


def _validate_slash_hermes_skill_md(base_dir: Path | str) -> list[str]:
    base_root = Path(base_dir)
    resolved_base = _resolve_clean(base_root)
    rel_skill = "docs/harness/slash-skills/hermes/SKILL.md"
    skill_md = base_root / "docs" / "harness" / "slash-skills" / "hermes" / "SKILL.md"
    contain_errs = _check_containment(
        skill_md, resolved_base, rel_skill, reject_any_reparse=True
    )
    if contain_errs:
        return contain_errs
    if _check_reparse(skill_md):
        return [f"Symlinked or junctioned slash-skill definition is forbidden: {rel_skill}"]
    if not skill_md.is_file():
        return [f"Missing required slash-skill definition: {rel_skill}"]

    errors: list[str] = []
    try:
        raw_bytes = skill_md.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM detected in {rel_skill}")
            raw_bytes = raw_bytes[3:]
        text = raw_bytes.decode("utf-8")
    except Exception as e:
        return [f"Failed to read {rel_skill}: {e}"]

    metadata, _ = parse_frontmatter(text)
    if not isinstance(metadata, dict):
        errors.append(f"Invalid frontmatter in {rel_skill}: {metadata}")
    else:
        if metadata.get("name") != "hermes":
            errors.append(
                f"Slash-skill name mismatch in {rel_skill}: frontmatter name '{metadata.get('name')}' != 'hermes'"
            )
        desc = metadata.get("description")
        if not isinstance(desc, str) or not desc.strip():
            errors.append(f"Missing or empty description in {rel_skill} frontmatter")
        elif "/hermes" not in desc:
            errors.append(f"Slash-skill {rel_skill} frontmatter description must document '/hermes'")

    for forbidden in FORBIDDEN_SKILL_PATTERNS:
        if forbidden in text:
            errors.append(f"Forbidden pattern '{forbidden}' found in {rel_skill}")

    stripped = strip_code_blocks_and_inline(text)
    for match in MD_LINK_RE.finditer(stripped):
        raw_target = match.group(2).strip()
        target = raw_target.split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        resolved = (skill_md.parent / target).resolve(strict=False)
        try:
            resolved.relative_to(resolved_base)
        except (OSError, RuntimeError, ValueError):
            errors.append(
                f"Relative markdown link '{raw_target}' in {rel_skill} resolves outside workspace boundary"
            )
            continue
        if not resolved.exists():
            errors.append(f"Broken relative markdown link '{raw_target}' in {rel_skill}")

    for match in SKILL_REL_PATH_RE.finditer(stripped):
        ref_rel = match.group(0).rstrip(".,;:)")
        if not (base_root / ref_rel).exists():
            errors.append(f"Missing referenced skill path '{ref_rel}' in {rel_skill}")

    return errors


def validate_agents_md(base_dir: Path | str, strict: bool = False) -> list[str]:
    base_root = Path(base_dir)
    resolved_base = _resolve_clean(base_root)
    agents_md_path = base_root / "AGENTS.md"
    try:
        exists_or_link = os.path.lexists(agents_md_path) or _check_reparse(agents_md_path)
    except OSError:
        exists_or_link = False
    if not exists_or_link:
        return []

    contain_errs = _check_containment(
        agents_md_path, resolved_base, "AGENTS.md", reject_any_reparse=True
    )
    if contain_errs:
        return contain_errs

    if not agents_md_path.is_file():
        return ["AGENTS.md is not a readable regular file inside workspace boundary"]

    errors: list[str] = []
    try:
        raw = agents_md_path.read_bytes()
    except Exception as e:
        return [f"Failed to read AGENTS.md: {e}"]

    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("UTF-8 BOM detected in AGENTS.md (must be UTF-8 without BOM)")
        raw = raw[3:]

    try:
        text = raw.decode("utf-8")
    except Exception as e:
        errors.append(f"Invalid UTF-8 encoding in AGENTS.md: {e}")
        return errors

    stripped = PROJECT_CUSTOM_BLOCK_RE.sub("", text)
    template_bytes = len(stripped.encode("utf-8"))
    if template_bytes > AGENTS_MD_TEMPLATE_BUDGET_BYTES:
        errors.append(
            f"AGENTS.md template size {template_bytes} bytes exceeds "
            f"{AGENTS_MD_TEMPLATE_BUDGET_BYTES}-byte template budget"
        )

    if strict and len(raw) > MAX_RULE_FILE_BYTES:
        errors.append(
            f"AGENTS.md total size {len(raw)} bytes exceeds {MAX_RULE_FILE_BYTES}-byte CLI inline rule limit"
        )

    has_leading_fm = text.startswith("---") or text.lstrip().startswith("---")
    if has_leading_fm or strict:
        if not text.startswith("---"):
            errors.append("AGENTS.md missing leading YAML frontmatter delimiter '---' at byte 0")
        else:
            fm_match = re.match(r"\A---[ \t]*\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n([\s\S]*)|\Z)", text)
            if fm_match is None:
                errors.append(
                    "Invalid YAML frontmatter in AGENTS.md: File does not contain closing line-anchored '---' delimiter"
                )
            else:
                fm_block = fm_match.group(1)
                if "---" in fm_block:
                    errors.append("AGENTS.md frontmatter 'description' must not contain '---'")
                sanitized_text = (
                    text
                    if "---" not in fm_block
                    else ("---\n" + fm_block.replace("---", "___") + "\n---\n" + (fm_match.group(2) or ""))
                )
                meta, body = parse_frontmatter(sanitized_text)
                if not isinstance(meta, dict):
                    errors.append(f"Invalid YAML frontmatter in AGENTS.md: {meta}")
                else:
                    raw_fm_lines = [
                        ln for ln in fm_block.splitlines() if ln.strip() and not ln.strip().startswith("#")
                    ]
                    has_multiline_raw = any(
                        ln.startswith((" ", "\t"))
                        or ln.split(":", 1)[-1].strip() in (">", "|", ">-", "|-")
                        for ln in raw_fm_lines
                    )
                    raw_desc = meta.get("description") if "description" in meta else meta.get("summary")
                    if not isinstance(raw_desc, str) or not raw_desc.strip():
                        errors.append(
                            "AGENTS.md frontmatter must define a non-empty string 'description' (or 'summary')"
                        )
                    else:
                        if "\n" in raw_desc or "\r" in raw_desc or has_multiline_raw:
                            errors.append("AGENTS.md frontmatter 'description' must be a single-line string")
                        if len(raw_desc.encode("utf-8")) > 1024:
                            errors.append(
                                f"AGENTS.md frontmatter 'description' exceeds 1024 UTF-8 bytes ({len(raw_desc.encode('utf-8'))} B)"
                            )
                        if "PROJECT-CUSTOM" in raw_desc.upper():
                            errors.append("AGENTS.md frontmatter 'description' must not contain 'PROJECT-CUSTOM'")
                    if not isinstance(body, str) or not body.strip():
                        errors.append("Empty body in AGENTS.md")

    errors.extend(_validate_workspace_rule_includes(agents_md_path, text, Path(base_dir), "AGENTS.md"))
    return errors


def validate_gemini_md(base_dir: Path | str) -> list[str]:
    base_root = Path(base_dir)
    resolved_base = _resolve_clean(base_root)
    gemini_md_path = base_root / "GEMINI.md"
    try:
        exists_or_link = os.path.lexists(gemini_md_path) or _check_reparse(gemini_md_path)
    except OSError:
        exists_or_link = False
    if not exists_or_link:
        return []

    errors: list[str] = []
    contain_errs = _check_containment(
        gemini_md_path, resolved_base, "GEMINI.md", reject_any_reparse=True
    )
    if contain_errs:
        return contain_errs

    if not gemini_md_path.is_file():
        return ["GEMINI.md is not a readable regular file inside workspace boundary"]

    try:
        raw = gemini_md_path.read_bytes()
    except Exception as e:
        return [f"Failed to read GEMINI.md: {e}"]

    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("UTF-8 BOM detected in GEMINI.md (must be UTF-8 without BOM)")
        raw = raw[3:]

    try:
        text = raw.decode("utf-8")
    except Exception as e:
        errors.append(f"Invalid UTF-8 encoding in GEMINI.md: {e}")
        return errors

    errors.extend(_validate_workspace_rule_includes(gemini_md_path, text, base_root, "GEMINI.md"))
    return errors


def validate_kernel_hygiene(base_dir: Path | str) -> list[str]:
    """Enforce v6.1 dual-kernel stdlib-shadow, bytecode, planted-exe, policy AST, and protocol invariants."""
    import ast

    base_root = Path(base_dir)
    errors: list[str] = []

    stdlib_names = set(sys.stdlib_module_names)
    stdlib_names_lower = {name.lower() for name in stdlib_names}

    # (a) Zero stdlib-shadowing .py stems in kernel directories.
    shadow_scan_dirs = (
        base_root / ".agents" / "hooks",
        base_root / ".agents" / "hooks" / "policies",
        base_root / "scripts" / "harness",
        base_root / "scripts" / "harness" / "validators",
    )
    for scan_dir in shadow_scan_dirs:
        if not scan_dir.is_dir():
            continue
        try:
            entries = sorted(scan_dir.iterdir(), key=lambda p: p.name)
        except OSError as exc:
            errors.append(f"Failed to scan {scan_dir.relative_to(base_root).as_posix()}: {exc}")
            continue
        for entry in entries:
            if entry.suffix.lower() != ".py":
                continue
            if entry.stem in stdlib_names or entry.stem.lower() in stdlib_names_lower:
                rel_p = entry.relative_to(base_root).as_posix()
                errors.append(
                    f"Stdlib-shadowing module '{rel_p}' collides with Python stdlib module '{entry.stem}'"
                )

    # (b) Zero __pycache__ directories or .pyc/.pyo files under .agents/hooks/ or scripts/harness/validators/.
    bytecode_scan_dirs = (
        base_root / ".agents" / "hooks",
        base_root / "scripts" / "harness" / "validators",
    )
    for scan_dir in bytecode_scan_dirs:
        if not scan_dir.is_dir():
            continue
        for root_str, dirnames, filenames in os.walk(scan_dir, followlinks=False):
            root_path = Path(root_str)
            kept_dirs: list[str] = []
            for dname in sorted(dirnames):
                if dname.lower() == "__pycache__":
                    rel_d = (root_path / dname).relative_to(base_root).as_posix()
                    errors.append(f"Bytecode cache directory '{rel_d}' is prohibited under kernel directory")
                else:
                    kept_dirs.append(dname)
            dirnames[:] = kept_dirs
            for fname in sorted(filenames):
                if fname.lower().endswith((".pyc", ".pyo")):
                    rel_f = (root_path / fname).relative_to(base_root).as_posix()
                    errors.append(f"Compiled bytecode file '{rel_f}' is prohibited under kernel directory")

    # (c) Zero planted python*.exe|bat|cmd|com or agy-node* executables inside .agents/
    # (excluding .venv, skillopt-engine/venv, node_modules, __pycache__) plus direct non-recursive
    # non-directory children of base_root, scripts/, scripts/harness/, scripts/harness/validators/.
    agents_dir = base_root / ".agents"
    if agents_dir.is_dir():
        for root_str, dirnames, filenames in os.walk(agents_dir, followlinks=False):
            root_path = Path(root_str)
            kept_dirs = []
            for dname in sorted(dirnames):
                dlow = dname.lower()
                if (
                    dlow in (".venv", "node_modules", "__pycache__")
                    or (dlow == "venv" and root_path.name.lower() == "skillopt-engine")
                ):
                    continue
                kept_dirs.append(dname)
            dirnames[:] = kept_dirs
            for fname in sorted(filenames):
                if _PLANTED_PYTHON_EXE_RE.match(fname):
                    rel_f = (root_path / fname).relative_to(base_root).as_posix()
                    errors.append(
                        f"Planted Python executable '{rel_f}' is prohibited inside .agents/"
                    )
                elif _PLANTED_AGY_NODE_RE.match(fname):
                    rel_f = (root_path / fname).relative_to(base_root).as_posix()
                    errors.append(
                        f"Planted agy-node executable '{rel_f}' is prohibited inside .agents/"
                    )

    agy_node_direct_dirs = (
        base_root,
        base_root / "scripts",
        base_root / "scripts" / "harness",
        base_root / "scripts" / "harness" / "validators",
    )
    for scan_dir in agy_node_direct_dirs:
        if not scan_dir.is_dir():
            continue
        try:
            entries = sorted(scan_dir.iterdir(), key=lambda p: p.name)
        except OSError as exc:
            rel_d = "." if scan_dir == base_root else scan_dir.relative_to(base_root).as_posix()
            errors.append(f"Failed to scan {rel_d}: {exc}")
            continue
        for entry in entries:
            if entry.is_dir() and not _check_reparse(entry):
                continue
            if _PLANTED_AGY_NODE_RE.match(entry.name):
                rel_f = entry.relative_to(base_root).as_posix()
                errors.append(
                    f"Planted agy-node executable '{rel_f}' is prohibited in workspace kernel path"
                )

    # (d) AST check over .agents/hooks/policies/*.py banning direct wire-emission / exit / stdout calls.
    policies_dir = base_root / ".agents" / "hooks" / "policies"
    if policies_dir.is_dir():
        for py_path in sorted(policies_dir.glob("*.py"), key=lambda p: p.name):
            rel_py = py_path.relative_to(base_root).as_posix()
            try:
                src = py_path.read_text(encoding="utf-8")
                tree = ast.parse(src, filename=rel_py)
            except (OSError, SyntaxError, UnicodeDecodeError) as exc:
                errors.append(f"Failed to AST-parse policy module '{rel_py}': {exc}")
                continue

            sys_aliases = {"sys"}
            os_aliases = {"os"}
            builtins_aliases = {"builtins"}
            hits: list[str] = []

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        bound = alias.asname or alias.name
                        if alias.name == "sys":
                            sys_aliases.add(bound)
                        elif alias.name == "os":
                            os_aliases.add(bound)
                        elif alias.name == "builtins":
                            builtins_aliases.add(bound)
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    lineno = getattr(node, "lineno", 0)
                    for alias in node.names:
                        nm = alias.name
                        if nm in ("respond_json", "respond_pre_tool_decision"):
                            hits.append(f"{nm}@L{lineno}")
                        elif mod == "sys" and nm in ("exit", "stdout"):
                            hits.append(f"sys.{nm}@L{lineno}")
                        elif mod == "os" and nm == "_exit":
                            hits.append(f"os._exit@L{lineno}")
                        elif mod == "builtins" and nm == "print":
                            hits.append(f"print@L{lineno}")

            for node in ast.walk(tree):
                lineno = getattr(node, "lineno", 0)
                if isinstance(node, ast.Name):
                    if node.id in ("respond_json", "respond_pre_tool_decision", "print"):
                        hits.append(f"{node.id}@L{lineno}")
                elif isinstance(node, ast.Attribute):
                    if node.attr in ("respond_json", "respond_pre_tool_decision"):
                        hits.append(f"{node.attr}@L{lineno}")
                    elif isinstance(node.value, ast.Name):
                        if node.value.id in sys_aliases and node.attr in ("exit", "stdout"):
                            hits.append(f"sys.{node.attr}@L{lineno}")
                        elif node.value.id in os_aliases and node.attr == "_exit":
                            hits.append(f"os._exit@L{lineno}")
                        elif node.value.id in builtins_aliases and node.attr == "print":
                            hits.append(f"print@L{lineno}")

            if hits:
                unique_hits = sorted(set(hits))
                errors.append(
                    f"Prohibited direct output/exit symbol(s) in policy module '{rel_py}': {', '.join(unique_hits)}"
                )

    # (e) Root protocol consistency: v6.1 and stale v6.0 must never coexist;
    # full repos with AGENTS.md + .agents/hooks.json must contain a root Terukirdo_Protocol_v6.*.md.
    v61_proto = base_root / "Terukirdo_Protocol_v6.1.md"
    v60_proto = base_root / "Terukirdo_Protocol_v6.0.md"
    has_v61 = os.path.lexists(v61_proto)
    has_v60 = os.path.lexists(v60_proto)
    if has_v61 and has_v60:
        errors.append(
            "Conflicting root protocols: stale 'Terukirdo_Protocol_v6.0.md' must not coexist with "
            "'Terukirdo_Protocol_v6.1.md' (archive v6.0 under docs/archive/)"
        )
    elif (base_root / "AGENTS.md").is_file() and (base_root / ".agents" / "hooks.json").is_file():
        root_v6_protocols = [
            p for p in base_root.glob("Terukirdo_Protocol_v6.*.md") if p.is_file()
        ]
        if not root_v6_protocols:
            errors.append(
                "Missing root protocol file 'Terukirdo_Protocol_v6.*.md' in workspace containing "
                "AGENTS.md and .agents/hooks.json"
            )

    return errors
