#!/usr/bin/env python3
import sys

sys.dont_write_bytecode = True

import os
import json
import subprocess
from pathlib import Path
from common import (
    HookPayloadError,
    _is_isolated_brain_scratch_dir,
    _is_jj_root,
    load_input,
    load_input_strict,
    respond_json,
    log_stderr,
    find_repo_root,
    unwrap_customization_dir,
    resolve_repo_root,
)

MAX_ATTEMPTS = 2
BYPASS_TERMINATION_REASONS = {"USER_CANCELED", "ERROR", "TERMINAL_CUSTOM_HOOK"}


def _is_live_stop_proto_payload(payload: object) -> bool:
    return isinstance(payload, dict) and (
        payload.get("hookEventName") == "Stop"
        or "executionNum" in payload
        or "fullyIdle" in payload
    )


def _emit_stop_decision(
    payload: object,
    decision: str,
    reason: str,
    legacy_status: str | None = None,
) -> None:
    out: dict[str, str] = {"decision": decision, "reason": reason}
    if not _is_live_stop_proto_payload(payload) and legacy_status is not None:
        out["status"] = legacy_status
    respond_json(out)


def get_state_file(root: Path) -> Path:
    if (root / ".agent").is_dir() and not (root / ".agents").exists():
        return root / ".agent" / "state" / "stop_gate_state.json"
    return root / ".agents" / "state" / "stop_gate_state.json"


def get_git_status_porcelain(root: Path) -> list:
    try:
        out = subprocess.check_output(
            ["git", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false", "status", "--porcelain", "-uall"],
            cwd=root,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        return [line.rstrip("\r\n") for line in out.splitlines() if line.strip()]
    except Exception:
        return []


def run_git_diff_check(root: Path) -> bool:
    try:
        res1 = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "diff", "--no-ext-diff", "--no-textconv", "--check"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
        )
        res2 = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "diff", "--cached", "--no-ext-diff", "--no-textconv", "--check"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
        )
        if res1.returncode != 0 or res2.returncode != 0:
            out1 = (res1.stdout or b"").decode("utf-8", errors="replace")
            err1 = (res1.stderr or b"").decode("utf-8", errors="replace")
            out2 = (res2.stdout or b"").decode("utf-8", errors="replace")
            err2 = (res2.stderr or b"").decode("utf-8", errors="replace")
            log_stderr(f"Git diff check failed: {out1} {err1} {out2} {err2}".strip())
            return False
        return True
    except Exception as e:
        log_stderr(f"Failed to run git diff --check: {e}")
        return False


def run_harness_validator(root: Path) -> bool:
    try:
        res = subprocess.run(
            [sys.executable, "-B", "scripts/harness/validate_harness.py", "--strict"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        if res.returncode != 0:
            log_stderr(f"validate_harness.py failed:\n{res.stderr}")
            return False
        return True
    except Exception as e:
        log_stderr(f"Failed to run validate_harness.py: {e}")
        return False


def load_stop_state(state_file: Path) -> dict:
    if state_file.is_file():
        try:
            return json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"attempt": 0}


def save_stop_state(state_file: Path, state: dict) -> None:
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except Exception as e:
        log_stderr(f"Failed to save stop gate state: {e}")


def main() -> int:
    try:
        try:
            payload = load_input_strict()
        except (HookPayloadError, Exception) as e:
            log_stderr(f"Stop Hook input parse exception: {e}")
            respond_json({"decision": "allow", "reason": f"Input parse error: {e}"})
            return 0

        root = resolve_repo_root(payload)
        if _is_isolated_brain_scratch_dir(root, payload) and not (root / ".git").exists():
            log_stderr("Isolated standalone conversation scratch directory detected; workspace stop checks bypassed.")
            _emit_stop_decision(
                payload,
                "allow",
                "Isolated standalone conversation scratch directory detected; workspace stop checks bypassed.",
                legacy_status="passed",
            )
            return 0

        state_file = get_state_file(root)

        termination_reason = payload.get("terminationReason")
        if termination_reason in BYPASS_TERMINATION_REASONS:
            log_stderr(f"Bypassing stop gate due to terminationReason={termination_reason}")
            if state_file.is_file():
                save_stop_state(state_file, {"attempt": 0})
            _emit_stop_decision(
                payload,
                "allow",
                f"Stop gate bypassed due to terminationReason={termination_reason}.",
                legacy_status="passed",
            )
            return 0

        if payload.get("fullyIdle") is False:
            log_stderr("Background tasks active (fullyIdle=false); deferring final stop gate.")
            _emit_stop_decision(
                payload,
                "allow",
                "Background tasks active (fullyIdle=false); deferring final stop gate.",
                legacy_status="passed",
            )
            return 0

        if _is_jj_root(root) and not (root / ".git").exists():
            log_stderr("Non-colocated Jujutsu (.jj) workspace detected; git stop checks bypassed.")
            if state_file.is_file():
                save_stop_state(state_file, {"attempt": 0})
            _emit_stop_decision(
                payload,
                "allow",
                "Non-colocated Jujutsu (.jj) workspace detected; git stop checks bypassed.",
                legacy_status="passed",
            )
            return 0

        raw_root_cid = payload.get("rootConversationId")
        is_subagent_stop = (
            isinstance(raw_root_cid, str)
            and bool(raw_root_cid.strip())
            and raw_root_cid != payload.get("conversationId")
        )

        continuation_active = payload.get("continuationActive") is True

        # 1. Check if workspace has meaningful modifications
        status_lines = get_git_status_porcelain(root)
        code_modified = False
        meaningful_work = False
        memory_synced = False
        meaningful_paths: list[str] = []

        for line in status_lines:
            if len(line) > 3 and line[2] == " ":
                path_str = line[3:].strip()
            else:
                parts = line.split(None, 1)
                if len(parts) < 2:
                    continue
                path_str = parts[1].strip()
            if " -> " in path_str:
                path_str = path_str.split(" -> ", 1)[1].strip()
            if len(path_str) >= 2 and path_str[0] == '"' and path_str[-1] == '"':
                path_str = path_str[1:-1]
            p_norm = path_str.replace("\\", "/").strip("/")
            p_lower = p_norm.lower()

            if (
                p_lower in {
                    ".agents/state/stop_gate_state.json",
                    ".agent/state/stop_gate_state.json",
                    ".agents/state/harness_manifest.json",
                    ".agent/state/harness_manifest.json",
                    ".terkirdo_pre_cache.md",
                    ".agents/skills/self-evolution/scripts/index",
                    ".agent/skills/self-evolution/scripts/index",
                }
                or p_lower.startswith(
                    (
                        ".agents/skills/self-evolution/scripts/index/",
                        ".agent/skills/self-evolution/scripts/index/",
                    )
                )
                or p_lower.startswith((".agents/state/legion_radio.db", ".agent/state/legion_radio.db"))
            ):
                continue

            if p_lower in ["memory.md", "docs/terukirdo_trajectory.txt"]:
                memory_synced = True
                continue

            meaningful_work = True
            meaningful_paths.append(p_norm)

            # Harness files prefixes
            is_harness = p_lower in {".agents", ".agent"} or any(
                p_lower.startswith(pref)
                for pref in [
                    ".agents/",
                    ".agent/",
                    "scripts/",
                    "tests/",
                    "docs/",
                    "agents/",
                    "reference/",
                    "terukirdo_protocol_",
                    "agents.md",
                    "readme.md",
                    "테르키르도.zip",
                    ".gitignore",
                ]
            )
            if not is_harness and not path_str.endswith(".md"):
                code_modified = True

        if not meaningful_work and not memory_synced:
            log_stderr("No files modified. Tier 0/1 chat/query bypass active.")
            _emit_stop_decision(payload, "allow", "No modifications detected.", legacy_status="passed")
            return 0

        # 2. Track attempts to prevent infinite loop
        state = load_stop_state(state_file)
        state["attempt"] = int(state.get("attempt", 0)) + 1
        save_stop_state(state_file, state)

        log_stderr(f"Evaluating Stop Gate (Attempt {state['attempt']}/{MAX_ATTEMPTS}, continuationActive={continuation_active})")

        failures = []

        # Check 1: validate_harness.py
        if not run_harness_validator(root):
            failures.append("Harness structural validation failed (validate_harness.py)")

        # Check 2: Git diff --check
        if not run_git_diff_check(root):
            failures.append("Git diff whitespace or conflict checks failed (git diff --check)")

        # Check 3: Deterministic Memory Sync (skipped for child subagent stops)
        if meaningful_work and not memory_synced and not is_subagent_stop:
            preview = ", ".join(meaningful_paths[:5])
            if len(meaningful_paths) > 5:
                preview += f" (+{len(meaningful_paths) - 5} more)"
            failures.append(
                f"Turn-End Memory Sync required: You have modified files ({preview}) but didn't update MEMORY.md or docs/Terukirdo_Trajectory.txt."
            )

        if failures:
            reason = "; ".join(failures)
            if continuation_active:
                log_stderr(f"Continuation already active; allowing stop to prevent loop: {reason}")
                save_stop_state(state_file, {"attempt": 0})
                _emit_stop_decision(
                    payload,
                    "allow",
                    f"Gate blocked while continuationActive=true: {reason}",
                    legacy_status="blocked",
                )
            elif state["attempt"] >= MAX_ATTEMPTS:
                log_stderr(f"Max attempts exceeded. Stop Hook BLOCKED: {reason}")
                save_stop_state(state_file, {"attempt": 0})
                _emit_stop_decision(
                    payload,
                    "allow",
                    f"Gate blocked after repeated failure: {reason}",
                    legacy_status="blocked",
                )
            else:
                log_stderr(f"Stop Hook CONTINUE requested: {reason}")
                _emit_stop_decision(
                    payload,
                    "continue",
                    f"Quality gate checks failed. Please resolve: {reason}",
                    legacy_status="continue",
                )
        else:
            log_stderr("Stop Hook PASSED.")
            save_stop_state(state_file, {"attempt": 0})
            _emit_stop_decision(
                payload,
                "allow",
                "All checks passed successfully.",
                legacy_status="passed",
            )

        return 0
    except SystemExit:
        raise
    except BaseException as exc:
        log_stderr(f"Stop hook internal error: {exc}")
        respond_json({"decision": "allow", "reason": f"Stop hook internal error: {exc}"})
        return 0


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as exc:
        respond_json({"decision": "allow", "reason": f"Stop hook internal error: {exc}"})
