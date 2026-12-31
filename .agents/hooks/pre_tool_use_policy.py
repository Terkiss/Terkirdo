#!/usr/bin/env python3
import os
import sys

sys.dont_write_bytecode = True

_HOOKS_DIR = os.path.dirname(os.path.abspath(__file__))
if sys.path and os.path.abspath(sys.path[0]) == _HOOKS_DIR:
    sys.path.append(sys.path.pop(0))
elif _HOOKS_DIR not in sys.path:
    sys.path.append(_HOOKS_DIR)


def _emergency_deny(message: str) -> None:
    safe_chars: list[str] = []
    for ch in message:
        code = ord(ch)
        if ch in ('"', "\\"):
            safe_chars.append("\\" + ch)
        elif ch == "\n":
            safe_chars.append("\\n")
        elif ch == "\r":
            safe_chars.append("\\r")
        elif 0x20 <= code <= 0x7E:
            safe_chars.append(ch)
        else:
            safe_chars.append(f"\\u{code:04x}")
    payload = ('{"decision":"deny","reason":"' + "".join(safe_chars) + '"}\n').encode("ascii")
    try:
        os.write(1, payload)
    except OSError:
        pass
    os._exit(0)


_common_mod = None


def _get_common():
    global _common_mod
    if _common_mod is not None:
        return _common_mod
    try:
        import importlib

        if _HOOKS_DIR not in sys.path:
            sys.path.append(_HOOKS_DIR)
        _common_mod = importlib.import_module("common")
        return _common_mod
    except BaseException as _boot_exc:
        _emergency_deny(
            f"Fail-closed PreToolUse bootstrap error: {type(_boot_exc).__name__}: {_boot_exc}"
        )


_FILE_WRITE_TOOLS_FAST = frozenset(
    {
        "write_file",
        "edit_file",
        "notebook_edit",
        "write_to_file",
        "replace_file_content",
        "multi_replace_file_content",
    }
)

_READ_ONLY_ROLES_FAST = frozenset(
    {
        "legion-commander",
        "ralph-orchestrator",
        "terukirdo-plan",
        "first-reviewer",
        "tech-expert",
        "universal-final-controller",
        "final-approach-control",
    }
)

_COMMON_REEXPORTS = frozenset(
    {
        "BRAIN_APP_VARIANTS",
        "HookPayloadError",
        "VALID_PRE_TOOL_DECISIONS",
        "load_input",
        "load_input_strict",
        "respond_pre_tool_decision",
        "log_stderr",
        "normalize_path",
        "find_repo_root",
        "check_secret_in_content",
        "unwrap_customization_dir",
        "resolve_repo_root",
    }
)

_LAZY_EXPORTS: dict[str, str] = {
    "FILE_WRITE_TOOLS": "_shared",
    "_LAUNCHER_EXT_RE": "shell_command",
    "DENY_CMD_REGEX": "shell_command",
    "FORCE_ASK_CMD_REGEX": "shell_command",
    "SLASH_TRIGGER_PATTERN": "subagent_swarm",
    "CODEX_SLASH_TRIGGER_PATTERN": "subagent_swarm",
    "CODEX_OPERATOR_PROMPT_RE": "subagent_swarm",
    "HERMES_SLASH_TRIGGER_PATTERN": "subagent_swarm",
    "HERMES_OPERATOR_ROLE_RE": "subagent_swarm",
    "HERMES_OPERATOR_PROMPT_RE": "subagent_swarm",
    "HERMES_LOOPBACK_NETLOC_RE": "shell_command",
    "HERMES_SECRET_READ_VERBS": "shell_command",
    "HERMES_SEARCH_VERBS": "shell_command",
    "HERMES_SECRET_TARGET_RE": "shell_command",
    "SWARM_SLASH_PATTERN": "subagent_swarm",
    "ULTIMATE_MAKE_SLASH_PATTERN": "subagent_swarm",
    "ULTIMATE_MAKE_USER_PATTERN": "subagent_swarm",
    "BUILTIN_SUBAGENT_TYPES": "_shared",
    "CANONICAL_ROLE_MODELS": "_shared",
    "READ_ONLY_ROLES": "_shared",
    "CROSS_REVIEW_EXEMPT_ROLES": "_shared",
    "MAX_LOCAL_SUBAGENT_NESTING_DEPTH": "_shared",
    "ORCHESTRATOR_ROLES": "_shared",
    "LEAF_CANONICAL_ROLES": "_shared",
    "PERMANENT_PROTECTED_FILES": "_shared",
    "TERUKIRDO_ROLE_RE": "subagent_swarm",
    "PERSONA_PATH_RE": "subagent_swarm",
    "CANONICAL_ROLE_DISPLAY_PREFIXES": "subagent_swarm",
    "READONLY_GIT_SUBCOMMANDS": "shell_command",
    "SAFE_GIT_BRANCH_ARGS": "shell_command",
    "MUTATING_SHELL_VERBS": "shell_command",
    "UNQUOTED_FILE_REDIRECT_RE": "shell_command",
    "SAFE_NULL_OR_FD_REDIRECT_STRIP_RE": "shell_command",
    "DOTNET_STATIC_CALL_RE": "shell_command",
    "PS_SCRIPTBLOCK_RE": "shell_command",
    "PS_EVAL_OR_SPAWN_RE": "shell_command",
    "PYTHON_EXEC_RE": "shell_command",
    "READONLY_PYTHON_MODULES": "shell_command",
    "PYTHON_INLINE_WRITE_RE": "shell_command",
    "LS_CONTROL_PLANE_RO_RE": "shell_command",
    "CONVERSATION_MUTATION_WRITE_RE": "shell_command",
    "CWD_MUTATING_VERBS": "shell_command",
    "DELETION_VERBS": "shell_command",
    "WINDOWS_RESERVED_DEVICE_STEMS": "_shared",
    "NT_DEVICE_PREFIX_RE": "_shared",
    "ADMIN_SHARE_NAME_RE": "_shared",
    "VCS_INTERNAL_NAMES": "_shared",
    "VCS_SHORTNAME_RE": "_shared",
    "GIT_SHORTNAME_RE": "_shared",
    "ENV_ASSIGN_RE": "shell_command",
    "ENV_BUILTIN_BASH_FUNC_RE": "shell_command",
    "CONTROL_PLANE_ENV_NAMES": "shell_command",
    "EXEC_HIJACK_ENV_PREFIXES": "shell_command",
    "EXEC_HIJACK_ENV_NAMES": "shell_command",
    "AMBIGUOUS_UPPERCASE_EXEC_ENV_NAMES": "shell_command",
    "AGY_FORCE_ASK_FLAGS": "shell_command",
    "AGY_TWO_ARG_FLAGS": "shell_command",
    "AGY_RO_ALLOWED_FLAGS": "shell_command",
    "PS_ENV_ASSIGN_MASKED_RE": "shell_command",
    "PS_VAR_ASSIGN_SEG_RE": "shell_command",
    "PS_PURE_SCALAR_RHS_MASKED_RE": "shell_command",
    "DOTNET_SET_ENV_MASKED_RE": "shell_command",
    "PS_ENV_PATH_RE": "shell_command",
    "PS_REGISTRY_PROVIDER_RE": "_shared",
    "PS_FILESYSTEM_PREFIX_RE": "_shared",
    "_KNOWN_SIGNAL_NAMES": "shell_command",
    "BLANKET_WILDCARD_SEGMENTS": "_shared",
    "NPM_MUTATING_SUBCOMMANDS": "shell_command",
    "SAFE_CONV_ID_RE": "_shared",
    "_is_safe_conversation_id": "_shared",
    "_resolve_transcript_for_conversation_id": "subagent_swarm",
    "_resolve_transcript_path": "subagent_swarm",
    "_resolve_root_transcript_path": "subagent_swarm",
    "_record_is_swarm_call": "subagent_swarm",
    "_record_executes_spec_lock": "subagent_swarm",
    "_extract_role_tags": "subagent_swarm",
    "_select_bootstrap_role": "subagent_swarm",
    "_infer_implied_role": "subagent_swarm",
    "_parse_transcript_signals": "subagent_swarm",
    "_resolve_active_role": "subagent_swarm",
    "check_run_workflow_invocation": "subagent_swarm",
    "check_define_subagent_invocation": "subagent_swarm",
    "check_swarm_invocation": "subagent_swarm",
    "_has_verified_user_codex_slash": "subagent_swarm",
    "_has_verified_user_hermes_slash": "subagent_swarm",
    "check_subagent_invocation": "subagent_swarm",
    "_mask_quoted_and_split_segments": "shell_command",
    "_strip_unquoted_safe_redirects": "shell_command",
    "_tokenize_segment": "shell_command",
    "_extract_cmd_token_basename": "shell_command",
    "_normalize_cmd_verb": "shell_command",
    "_merge_hook_decisions": "_shared",
    "_extract_git_subcommand": "shell_command",
    "_is_exempt_search_or_echo_or_radio_segment": "shell_command",
    "_extract_xargs_command_with_index": "shell_command",
    "_extract_xargs_command": "shell_command",
    "_extract_positional_cli_subcommands": "shell_command",
    "_is_codex_package_spec": "shell_command",
    "_is_safe_codex_info_only_args": "shell_command",
    "_is_codex_worker_script_token": "shell_command",
    "_is_hermes_package_spec": "shell_command",
    "_is_hermes_worker_script_token": "shell_command",
    "_is_multi_engine_review_script_token": "shell_command",
    "_check_readonly_multi_engine_review_args": "shell_command",
    "_is_raw_hermes_agent_script_token": "shell_command",
    "_is_raw_hermes_python_module": "shell_command",
    "_targets_hermes_secret_file": "shell_command",
    "_inline_python_targets_hermes_secret": "shell_command",
    "_inline_python_imports_or_executes_worker_bridge": "shell_command",
    "_check_hermes_secret_read_tokens": "shell_command",
    "_is_valid_hermes_loopback_base_url": "shell_command",
    "_extract_hermes_worker_positional_subcommand": "shell_command",
    "_has_forbidden_hermes_worker_flag": "shell_command",
    "_check_readonly_hermes_worker_args": "shell_command",
    "_format_inner_tokens_command": "shell_command",
    "_extract_js_runner_call_strings": "shell_command",
    "_extract_py_runner_inner": "shell_command",
    "_has_forbidden_codex_worker_flag": "shell_command",
    "_check_readonly_codex_worker_args": "shell_command",
    "_validate_agy_print_timeout_value": "shell_command",
    "_check_write_role_agy_args": "shell_command",
    "_check_readonly_agy_args": "shell_command",
    "_check_tokenized_deny_or_force_ask": "shell_command",
    "_check_readonly_tool_or_formatter": "shell_command",
    "_check_readonly_role_command_mode": "shell_command",
    "check_readonly_role_command": "shell_command",
    "_tok_posix_escape": "shell_command",
    "_tokenize_command_segment_rich": "shell_command",
    "_tokenize_command_segment_with_offsets": "shell_command",
    "_tokenize_command_segment": "shell_command",
    "_extract_posix_env_lhs": "shell_command",
    "_classify_env_var_name": "shell_command",
    "_format_remaining_tokens": "shell_command",
    "_consume_leading_env_and_wrappers": "shell_command",
    "_scan_env_assignments": "shell_command",
    "_PS_ACTION_PREFERENCES": "shell_command",
    "_check_compound_ambiguous_env_exports": "shell_command",
    "_is_git_exec_config_key": "shell_command",
    "_is_git_exec_config_section": "shell_command",
    "_is_jj_exec_config_key": "shell_command",
    "LEADING_GROUP_OPEN_RE": "shell_command",
    "_scan_dollar_paren_end": "shell_command",
    "_extract_command_substitutions": "shell_command",
    "_unwrap_grouping_segment": "shell_command",
    "_is_pwsh_command_flag": "shell_command",
    "_is_pwsh_encoded_flag": "shell_command",
    "_is_loopback_host": "file_path_vcs",
    "_is_loopback_admin_share": "file_path_vcs",
    "_canonical_segment_name": "file_path_vcs",
    "_is_vcs_internal_segment": "file_path_vcs",
    "_is_git_internal_segment": "file_path_vcs",
    "_clean_win_nav_segment": "file_path_vcs",
    "_is_root_or_repo_or_ancestor": "file_path_vcs",
    "_evaluate_single_deletion_target": "file_path_vcs",
    "_segment_mutates_cwd": "shell_command",
    "_check_command_segment": "shell_command",
    "_check_command_line_mode": "shell_command",
    "check_command_line": "shell_command",
    "_extract_target_content": "file_path_vcs",
    "_extract_written_content": "file_path_vcs",
    "_clean_resolved_path": "file_path_vcs",
    "_is_unc_or_device_path": "file_path_vcs",
    "_extract_workspace_path_str": "file_path_vcs",
    "_find_reserved_device_segment": "file_path_vcs",
    "_append_unique_prefix": "file_path_vcs",
    "_is_within_prefix": "file_path_vcs",
    "_is_symlink_or_junction": "file_path_vcs",
    "_resolve_workspace_handle_root": "file_path_vcs",
    "build_allowed_root_pairs": "file_path_vcs",
    "build_authorized_root_pairs": "file_path_vcs",
    "build_protected_roots": "file_path_vcs",
    "check_file_write": "file_path_vcs",
    "build_allowed_prefixes": "file_path_vcs",
    "_codex_worker_args_require_slash": "slash_worker_gates",
    "_command_requires_codex_slash_mode": "slash_worker_gates",
    "_command_requires_codex_slash": "slash_worker_gates",
    "check_codex_slash_command_gate": "slash_worker_gates",
    "_hermes_worker_args_require_slash": "slash_worker_gates",
    "_command_requires_hermes_slash_mode": "slash_worker_gates",
    "_command_requires_hermes_slash": "slash_worker_gates",
    "check_hermes_slash_command_gate": "slash_worker_gates",
    "_is_strict_non_slash_exempt_review_cmd": "slash_worker_gates",
    "check_multi_engine_review_gate": "slash_worker_gates",
}

__all__ = sorted([*_LAZY_EXPORTS.keys(), "main"])


def _load_policy(submod_name: str):
    import importlib

    if _HOOKS_DIR not in sys.path:
        sys.path.append(_HOOKS_DIR)
    return importlib.import_module(f"policies.{submod_name}")


def __getattr__(name: str):
    if name.startswith("__") and name.endswith("__"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if name == "_common":
        return _get_common()
    if name in _COMMON_REEXPORTS:
        val = getattr(_get_common(), name)
        globals()[name] = val
        return val
    submod_name = _LAZY_EXPORTS.get(name)
    if submod_name is not None:
        mod = _load_policy(submod_name)
        val = getattr(mod, name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY_EXPORTS) | _COMMON_REEXPORTS)


def _emit(orig_stdout, decision: str, reason: str = "") -> int:
    sys.stdout = orig_stdout
    _get_common().respond_pre_tool_decision(decision, reason)
    return 0


def main() -> int:
    cm = _get_common()
    cm._DECISION_EMITTED = False
    orig_stdout = sys.stdout
    try:
        try:
            payload = cm.load_input_strict()
        except cm.HookPayloadError as e:
            return _emit(orig_stdout, "deny", f"Fail-closed PreToolUse input error: {e}")

        if not isinstance(payload, dict):
            return _emit(
                orig_stdout,
                "deny",
                "Fail-closed PreToolUse input error: payload must be a JSON object.",
            )

        tool_call = payload.get("toolCall")
        if not isinstance(tool_call, dict):
            return _emit(
                orig_stdout,
                "deny",
                "Fail-closed PreToolUse schema error: 'toolCall' must be a JSON object.",
            )

        raw_name = tool_call.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            return _emit(
                orig_stdout,
                "deny",
                "Fail-closed PreToolUse schema error: 'toolCall.name' must be a non-empty string.",
            )

        raw_args = tool_call.get("args")
        if raw_args is not None and not isinstance(raw_args, dict):
            return _emit(
                orig_stdout,
                "deny",
                "Fail-closed PreToolUse schema error: 'toolCall.args' must be a JSON object or null.",
            )

        tool_name = raw_name.strip()
        tool_name_low = tool_name.lower()
        args = raw_args if isinstance(raw_args, dict) else {}

        cm.log_stderr(f"Evaluating tool call '{tool_name}'")

        # Redirect stdout to stderr while policy modules execute so stray writes never corrupt JSON stdout.
        sys.stdout = sys.stderr

        if tool_name_low == "run_workflow":
            sub = _load_policy("subagent_swarm")
            decision, reason = sub.check_run_workflow_invocation(args, payload)
            return _emit(orig_stdout, decision, reason)

        if tool_name_low == "define_subagent":
            sub = _load_policy("subagent_swarm")
            decision, reason = sub.check_define_subagent_invocation(args, payload)
            return _emit(orig_stdout, decision, reason)

        if tool_name_low == "swarm":
            sub = _load_policy("subagent_swarm")
            decision, reason = sub.check_swarm_invocation(args, payload)
            return _emit(orig_stdout, decision, reason)

        if tool_name_low == "invoke_subagent":
            sub = _load_policy("subagent_swarm")
            decision, reason = sub.check_subagent_invocation(args, payload)
            return _emit(orig_stdout, decision, reason)

        if tool_name_low in _FILE_WRITE_TOOLS_FAST:
            sub = _load_policy("subagent_swarm")
            active_role = sub._resolve_active_role(payload)
            if active_role in _READ_ONLY_ROLES_FAST:
                return _emit(
                    orig_stdout,
                    "deny",
                    f"Read-Only Role Boundary Violation: Active subagent role '{active_role}' is strictly read-only and cannot call '{tool_name}'.",
                )
            repo_root = cm.resolve_repo_root(payload)
            repo_root_str = cm.normalize_path(str(repo_root))
            fv = _load_policy("file_path_vcs")
            allowed_root_pairs = fv.build_allowed_root_pairs(payload, repo_root_str)
            allowed_prefixes = fv.build_allowed_prefixes(payload, repo_root_str)
            decision, reason = fv.check_file_write(
                tool_name_low,
                args,
                repo_root_str,
                allowed_prefixes,
                payload=payload,
                allowed_root_pairs=allowed_root_pairs,
            )
            return _emit(orig_stdout, decision, reason)

        if tool_name_low == "run_command":
            raw_cmd = args.get("CommandLine", "")
            if raw_cmd is None:
                cmd = ""
            elif not isinstance(raw_cmd, str):
                return _emit(
                    orig_stdout,
                    "deny",
                    "Fail-closed PreToolUse schema error: 'CommandLine' must be a string.",
                )
            else:
                cmd = raw_cmd
            if "\x00" in cmd:
                return _emit(orig_stdout, "deny", "NUL byte in CommandLine is strictly denied.")

            repo_root = cm.resolve_repo_root(payload)
            repo_root_str = cm.normalize_path(str(repo_root))
            raw_cwd = payload.get("cwd")
            effective_cwd = (
                raw_cwd.strip()
                if isinstance(raw_cwd, str) and raw_cwd.strip()
                else repo_root_str
            )

            swg = _load_policy("slash_worker_gates")
            codex_slash_dec, codex_slash_rsn = swg.check_codex_slash_command_gate(
                cmd, payload, repo_root_str
            )
            if codex_slash_dec != "allow":
                return _emit(orig_stdout, codex_slash_dec, codex_slash_rsn)

            hermes_slash_dec, hermes_slash_rsn = swg.check_hermes_slash_command_gate(
                cmd, payload, repo_root_str
            )
            if hermes_slash_dec != "allow":
                return _emit(orig_stdout, hermes_slash_dec, hermes_slash_rsn)

            mer_dec, mer_rsn = swg.check_multi_engine_review_gate(cmd, payload, repo_root_str)
            if mer_dec != "allow":
                return _emit(orig_stdout, mer_dec, mer_rsn)

            sub = _load_policy("subagent_swarm")
            active_role = sub._resolve_active_role(payload)
            sh = _load_policy("shell_command")
            if active_role in _READ_ONLY_ROLES_FAST:
                ro_decision, ro_reason = sh.check_readonly_role_command(cmd, active_role)
                if ro_decision != "allow":
                    return _emit(orig_stdout, ro_decision, ro_reason)

            fv = _load_policy("file_path_vcs")
            protected_roots = fv.build_protected_roots(
                payload, repo_root_str, cwd_str=effective_cwd
            )
            decision, reason = sh.check_command_line(
                cmd,
                repo_root_str,
                cwd_str=effective_cwd,
                protected_roots=protected_roots,
            )
            return _emit(orig_stdout, decision, reason)

        return _emit(orig_stdout, "allow", "")

    except SystemExit:
        sys.stdout = orig_stdout
        if _common_mod is None or not getattr(_common_mod, "_DECISION_EMITTED", False):
            _emergency_deny(
                "Fail-closed PreToolUse guard: unexpected SystemExit before decision emission."
            )
        raise
    except BaseException as exc:
        sys.stdout = orig_stdout
        if _common_mod is not None:
            _common_mod.log_stderr(f"Unhandled PreToolUse error: {type(exc).__name__}: {exc}")
            try:
                _common_mod.respond_pre_tool_decision(
                    "deny",
                    f"Fail-closed PreToolUse guard: unhandled {type(exc).__name__}: {exc}",
                )
            except SystemExit:
                raise
            except BaseException:
                _emergency_deny(
                    f"Fail-closed PreToolUse guard: unhandled {type(exc).__name__}: {exc}"
                )
        else:
            _emergency_deny(
                f"Fail-closed PreToolUse guard: unhandled {type(exc).__name__}: {exc}"
            )
        return 0


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        if _common_mod is None or not getattr(_common_mod, "_DECISION_EMITTED", False):
            _emergency_deny(
                "Fail-closed PreToolUse guard: unexpected SystemExit before decision emission."
            )
        raise
    except BaseException as _top_exc:
        if _common_mod is not None:
            try:
                _common_mod.respond_pre_tool_decision(
                    "deny",
                    f"Fail-closed PreToolUse guard: unhandled {type(_top_exc).__name__}: {_top_exc}",
                )
            except SystemExit:
                raise
            except BaseException:
                _emergency_deny(
                    f"Fail-closed PreToolUse guard: unhandled {type(_top_exc).__name__}: {_top_exc}"
                )
        else:
            _emergency_deny(
                f"Fail-closed PreToolUse guard: unhandled {type(_top_exc).__name__}: {_top_exc}"
            )
