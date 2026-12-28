#!/usr/bin/env python3
"""
Hermes External Guest AI Bridge (Read-Only Zero-Tool Sandbox — 9-Seat Grand Council)

Thin Read-Only adapter unified onto `scripts/harness/hermes_worker.py` (v1.0+ security core)
and `scripts/harness/multi_engine_telemetry.py` (persistent `.klock`, 3-state circuit breaker,
zero-secret NDJSON telemetry, RFC 9457 serialization).
Supports 9 seats (5 native + 4 guest: coral, deepseek, qwen, gpt) plus optional local
dual-GPU fallback seats (`local-12g`, `local-iq4`).
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import concurrent.futures
import hashlib
import importlib
import json
import os
import re
import shutil
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

_HARNESS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness")
if _HARNESS_DIR not in sys.path:
    sys.path.append(_HARNESS_DIR)

_hw = importlib.import_module("hermes_worker")
_met = importlib.import_module("multi_engine_telemetry")

GUEST_SEATS: dict[str, dict[str, Any]] = {
    "coral": {
        "provider": _hw.CORALBRICKS_DEFAULT_PROVIDER,
        "model": _hw.CORALBRICKS_DEFAULT_MODEL,
        "profile": _hw.CORALBRICKS_DEFAULT_PROFILE,
        "reasoning": _hw.CORALBRICKS_DEFAULT_REASONING,
        "swarm_name": "guest-coral",
        "role": "CoralBricks DeepSeek High-Reasoning Adversarial Strategist",
    },
    "deepseek": {
        "provider": "alibaba-coding-plan",
        "model": "deepseek-v4.1-flash",
        "swarm_name": "guest-deepseek",
        "role": "Algorithmic Efficiency, Edge-Case & High-Density Systems Challenger",
    },
    "qwen": {
        "provider": "alibaba-coding-plan",
        "model": "qwen4-max",
        "swarm_name": "guest-qwen",
        "role": "Distributed Data, State Consistency & Enterprise Architecture Critic",
    },
    "gpt": {
        "provider": "openai-codex",
        "model": "gpt-6-sol",
        "swarm_name": "guest-gpt",
        "role": "Reproducibility-Driven Adversarial Red-Team & Non-Atomicity Auditor",
    },
}

LOCAL_FALLBACK_SEATS: dict[str, dict[str, Any]] = {
    "local-12g": {
        "provider": "custom",
        "model": "Offrail-27B-12G",
        "base_url": _hw.DEFAULT_LOCAL_BASE_URL,
        "reasoning": "medium",
        "local_gpu": True,
        "swarm_name": "guest-local-12g",
        "role": "Local Dual-GPU 12G Uncensored Adversarial Reviewer",
    },
    "local-iq4": {
        "provider": "custom",
        "model": "Qwen3.8-27B-IQ4_XS",
        "base_url": _hw.DEFAULT_LOCAL_BASE_URL,
        "reasoning": "medium",
        "local_gpu": True,
        "swarm_name": "guest-local-iq4",
        "role": "Local Dual-GPU IQ4 High-Precision Systems Analyst",
    },
}

ALL_SEATS: dict[str, dict[str, Any]] = {**GUEST_SEATS, **LOCAL_FALLBACK_SEATS}

DEFAULT_REASONING = "medium"
DEFAULT_RUN_BUDGET = 180
DEFAULT_PREFLIGHT_BUDGET = 25
DEFAULT_PREFLIGHT_PROMPT = "Reply with exactly OK"
VALID_REASONING_LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra")
DEFAULT_SESSION_STORE_DIR = Path(tempfile.gettempdir()) / "terukirdo_hermes_guest_sessions"
MAX_GRAND_COUNCIL_GUEST_SEATS = 4

ANSI_CSI_RE = _hw.ANSI_CSI_RE
ANSI_OSC_RE = _hw.ANSI_OSC_RE
SESSION_ID_RE = re.compile(r"(?:session_id|Session):\s*(\S+)")
QUOTA_ERROR_RE = _hw.QUOTA_ERROR_RE
AUTH_ERROR_RE = _hw.AUTH_ERROR_RE
FAILURE_LINE_RE = re.compile(
    r"^\s*(?:error\s*:|api call failed|connection error|invalid_params\b)",
    re.IGNORECASE,
)


def _find_repo_root_safe() -> Path | None:
    try:
        return _hw.resolve_git_repo_root(None)
    except Exception:
        cwd = Path.cwd()
        if (cwd / ".agents").is_dir():
            return cwd
        return None


def resolve_seat(
    seat: str | None,
    provider: str | None = None,
    model: str | None = None,
) -> tuple[str, str, str]:
    """Resolve (seat_label, provider, model) from a preset cloud/local seat or explicit pair."""
    clean_provider = provider.strip() if isinstance(provider, str) else ""
    clean_model = model.strip() if isinstance(model, str) else ""

    if seat is not None and seat.strip():
        norm_seat = seat.strip().lower()
        if norm_seat not in ALL_SEATS:
            raise ValueError(
                f"Unknown guest seat '{seat}'. Valid seats: {', '.join(sorted(ALL_SEATS.keys()))}"
            )
        preset = ALL_SEATS[norm_seat]
        resolved_provider = clean_provider or str(preset["provider"])
        resolved_model = clean_model or str(preset["model"])
        return norm_seat, resolved_provider, resolved_model

    if not clean_provider or not clean_model:
        raise ValueError("Either --seat or both --provider and --model must be provided.")

    return f"{clean_provider}/{clean_model}", clean_provider, clean_model


def strip_ansi(text: str) -> str:
    return _met.strip_ansi(text)


def _session_record_path(session_name: str, store_dir: Path) -> Path:
    digest = hashlib.sha256(session_name.encode("utf-8")).hexdigest()
    return store_dir / f"{digest}.json"


def load_session_id(
    session_name: str,
    provider: str,
    model: str,
    store_dir: Path = DEFAULT_SESSION_STORE_DIR,
) -> str | None:
    record_path = _session_record_path(session_name, store_dir)
    if not record_path.is_file() or _met.is_reparse_or_symlink(record_path):
        return None
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(record, dict):
        return None
    if record.get("provider") != provider or record.get("model") != model:
        return None
    sid = record.get("session_id")
    return sid.strip() if isinstance(sid, str) and sid.strip() else None


def save_session_id(
    session_name: str,
    seat_label: str,
    provider: str,
    model: str,
    session_id: str,
    store_dir: Path = DEFAULT_SESSION_STORE_DIR,
) -> None:
    """Atomically persist a named thread's Hermes session_id using win_safe_replace and allow_nan=False."""
    store_dir.mkdir(parents=True, exist_ok=True)
    record_path = _session_record_path(session_name, store_dir)
    payload = {
        "session": session_name,
        "seat": seat_label,
        "provider": provider,
        "model": model,
        "session_id": session_id,
    }
    serialized = (json.dumps(payload, indent=2, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=str(store_dir),
            prefix=".tmp_guest_sess_",
            suffix=".json",
            delete=False,
        ) as tf:
            tmp_path = tf.name
            tf.write(serialized)
            tf.flush()
            os.fsync(tf.fileno())
        _met.win_safe_replace(tmp_path, record_path)
        tmp_path = None
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def build_hermes_cmd(
    query_file: str = "-",
    provider: str = "alibaba-coding-plan",
    model: str = "deepseek-v4.1-flash",
    resume_session_id: str | None = None,
    reasoning: str = DEFAULT_REASONING,
    run_budget: int = DEFAULT_RUN_BUDGET,
    profile: str | None = None,
    hermes_bin: str = "hermes",
    *,
    cwd: Path | None = None,
    base_url: str | None = None,
    local_gpu: bool = False,
) -> list[str]:
    """
    Build the v1.0+ zero-tool Read-Only Hermes CLI invocation via `hermes_worker.build_hermes_cmd`.
    Never emits deprecated `--no-restore-cwd` or `--run-budget` (`run_budget` maps internally to wall timeout).
    Always locks `-t ""`, `--format stream-json`, `--source tool`, `--in <cwd>`, `--max-turns 1`, and `--query-file -`.
    """
    del query_file, run_budget  # Stdin piped via '--query-file -'; budget enforced by Job Object watchdog.
    eff_cwd = Path(cwd) if cwd is not None else Path.cwd()
    eff_base_url: str | None = None
    if local_gpu or provider.strip().lower() == "custom":
        _, eff_base_url = _hw.validate_loopback_base_url(base_url or _hw.DEFAULT_LOCAL_BASE_URL)
    eff_reasoning = reasoning.strip() if isinstance(reasoning, str) and reasoning.strip() else DEFAULT_REASONING
    isolation_flag = "--no-project-context" if (local_gpu or provider.strip().lower() == "custom") else "--ignore-rules"
    route = _hw.TargetRoute(
        preset=provider,
        provider=provider,
        model=model,
        local_gpu=bool(local_gpu or provider.strip().lower() == "custom"),
        base_url=eff_base_url,
        isolation_flag=isolation_flag,
        reasoning=eff_reasoning,
        profile=profile.strip() if isinstance(profile, str) and profile.strip() else None,
    )
    return _hw.build_hermes_cmd(
        exe_path=Path(hermes_bin),
        cwd=eff_cwd,
        route=route,
        sandbox="read-only",
        toolsets="",
        max_turns=1,
        resume_session_id=resume_session_id.strip() if isinstance(resume_session_id, str) and resume_session_id.strip() else None,
        profile=route.profile,
    )


def _summarize_error(stderr_text: str, stdout_text: str) -> str:
    combined = strip_ansi(stderr_text or "") + "\n" + strip_ansi(stdout_text or "")
    for line in combined.splitlines():
        stripped = line.strip()
        if stripped:
            return _met.redact_secrets_shared(stripped)[:240]
    return "No diagnostic output returned."


def classify_failure(returncode: int, cleaned_stdout: str, cleaned_stderr: str) -> str | None:
    """Classify Hermes CLI failure as 'quota_exceeded', 'authentication_failed', 'unavailable', or None."""
    stripped_stdout = cleaned_stdout.strip()
    if QUOTA_ERROR_RE.search(cleaned_stderr) or (
        (returncode != 0 or len(stripped_stdout) <= 400) and QUOTA_ERROR_RE.search(cleaned_stdout)
    ):
        return "quota_exceeded"
    if AUTH_ERROR_RE.search(cleaned_stderr) or (
        (returncode != 0 or len(stripped_stdout) <= 400) and AUTH_ERROR_RE.search(cleaned_stdout)
    ):
        return "authentication_failed"
    if returncode != 0:
        return "unavailable"
    if not stripped_stdout:
        return "unavailable"
    if any(marker in cleaned_stderr for marker in ("API call failed", "Connection error", "invalid_params")):
        return "unavailable"
    if len(stripped_stdout) <= 400 and any(FAILURE_LINE_RE.match(line) for line in cleaned_stdout.splitlines()):
        return "unavailable"
    return None


def _is_coral_seat(seat_label: str, provider: str, profile: str | None) -> bool:
    return (
        seat_label.strip().lower() == "coral"
        or provider.strip().lower() == _hw.CORALBRICKS_DEFAULT_PROVIDER
        or (profile or "").strip().lower() == _hw.CORALBRICKS_DEFAULT_PROFILE
    )


def _guest_problem_envelope(
    *,
    run_id: str,
    seat_label: str,
    provider: str,
    model: str,
    problem: str,
    title: str,
    detail: str,
    status: int,
    exit_code: int,
    retryable: bool,
    duration_ms: int,
    retry_after_sec: int | None = None,
) -> dict[str, Any]:
    env_obj: dict[str, Any] = {
        "type": f"urn:terukirdo:hermes-guest:problem:{problem}",
        "title": title,
        "status": status,
        "detail": detail,
        "instance": f"urn:terukirdo:hermes-guest:run:{run_id}",
        "ok": False,
        "schema_version": 1,
        "exit_code": exit_code,
        "retryable": retryable,
        "seat": seat_label,
        "provider": provider,
        "model": model,
        "duration_ms": max(0, duration_ms),
    }
    if retry_after_sec is not None:
        env_obj["retry_after_sec"] = max(1, min(3600, int(retry_after_sec)))
    return env_obj


def run_guest_query_detailed(
    seat_label: str,
    provider: str,
    model: str,
    prompt_text: str,
    *,
    session: str | None = None,
    resume_session_id: str | None = None,
    session_store_dir: Path | None = None,
    reasoning: str | None = None,
    run_budget: int = DEFAULT_RUN_BUDGET,
    profile: str | None = None,
    hermes_bin: str | None = None,
    emit_session_id: bool = False,
    base_url: str | None = None,
    local_gpu: bool = False,
    repo_root: Path | None = None,
    no_telemetry: bool = False,
) -> tuple[int, str, str, dict[str, Any]]:
    """
    Execute a zero-tool Read-Only guest AI query via `hermes_worker.py` v1.0+ security core.
    Enforces strict lock order: `circuit -> release -> provider .klock -> release -> telemetry/circuit`.
    Returns `(exit_code, cleaned_stdout, stderr_or_session_line, rfc9457_envelope)`.
    """
    run_id = str(uuid.uuid4())
    t0 = time.monotonic()
    seat_meta = ALL_SEATS.get(seat_label.strip().lower(), {})
    eff_profile = profile if (isinstance(profile, str) and profile.strip()) else seat_meta.get("profile")
    eff_reasoning = (
        reasoning.strip()
        if isinstance(reasoning, str) and reasoning.strip()
        else str(seat_meta.get("reasoning") or DEFAULT_REASONING)
    )
    eff_local = bool(local_gpu or seat_meta.get("local_gpu") or provider.strip().lower() == "custom")
    eff_base_url = base_url or (str(seat_meta.get("base_url")) if seat_meta.get("base_url") else (_hw.DEFAULT_LOCAL_BASE_URL if eff_local else None))
    eff_repo = repo_root if repo_root is not None else _find_repo_root_safe()
    route_key = f"hermes-guest:{provider}:{model}"

    def _finish(
        code: int,
        out_txt: str,
        err_txt: str,
        env_obj: dict[str, Any],
        *,
        record_cb: bool = True,
        lease_id: str | None = None,
        secret_lits: list[str] | None = None,
    ) -> tuple[int, str, str, dict[str, Any]]:
        if not no_telemetry and eff_repo is not None and (eff_repo / ".agents").is_dir():
            prob = None
            if not env_obj.get("ok"):
                t_urn = str(env_obj.get("type", ""))
                prob = t_urn.rsplit(":", 1)[-1] if ":" in t_urn else None
            cb_out = {"state_before": "CLOSED", "state_after": "CLOSED"}
            if record_cb:
                cb_out = _met.cb_record_outcome(
                    eff_repo,
                    route_key,
                    status=int(env_obj.get("status", 500)),
                    exit_code=code,
                    problem=prob,
                    retry_after_sec=env_obj.get("retry_after_sec"),
                    is_local_or_binary=(eff_local or prob in {"binary-unavailable", "local-server-offline"}),
                    lease_id=lease_id,
                )
            _met.append_telemetry_event(
                eff_repo,
                {
                    "schema_version": 1,
                    "run_id": run_id,
                    "engine": "hermes-guest",
                    "seat": seat_label,
                    "provider": provider,
                    "model": model,
                    "route_key": route_key,
                    "mode": "guest",
                    "status": int(env_obj.get("status", 500)),
                    "exit_code": code,
                    "problem": prob,
                    "duration_ms": int(env_obj.get("duration_ms", 0)),
                    "usage": env_obj.get("usage"),
                    "cb_state_before": cb_out.get("state_before"),
                    "cb_state_after": cb_out.get("state_after"),
                    "error_summary_redacted": "" if env_obj.get("ok") else str(env_obj.get("detail", "")),
                },
                secret_literals=secret_lits or (),
            )
        return code, out_txt, err_txt, env_obj

    # 1. Circuit breaker pre-check (lock acquired & released immediately BEFORE provider lock).
    cb_lease_id: str | None = None
    if not no_telemetry and eff_repo is not None and (eff_repo / ".agents").is_dir():
        cb_check = _met.cb_acquire(eff_repo, route_key, probe_timeout_s=min(float(run_budget), 60.0))
        if not cb_check["allowed"]:
            dur = max(0, int((time.monotonic() - t0) * 1000))
            prob = str(cb_check["problem"] or "circuit-open-offline")
            st = int(cb_check["status"] or 503)
            ra = cb_check.get("retry_after_sec")
            tag = "(quota_exceeded) " if st == 429 else ""
            err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] {tag}Circuit breaker open ({prob}, retry_after={ra}s).\n"
            env_obj = _guest_problem_envelope(
                run_id=run_id,
                seat_label=seat_label,
                provider=provider,
                model=model,
                problem=prob,
                title=f"Guest seat '{seat_label}' circuit breaker open",
                detail=err_msg.strip(),
                status=st,
                exit_code=2,
                retryable=True,
                duration_ms=dur,
                retry_after_sec=ra,
            )
            return _finish(2, "", err_msg, env_obj, record_cb=False)
        cb_lease_id = cb_check.get("lease_id")

    # 2. Fast-fail local llama-server probe (< 1.5s) before binary/process launch.
    if eff_local:
        try:
            _hw.probe_local_llama_server(eff_base_url or _hw.DEFAULT_LOCAL_BASE_URL, expected_model=model)
        except _hw.HermesWorkerError as exc:
            dur = max(0, int((time.monotonic() - t0) * 1000))
            err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] {exc.detail}\n"
            env_obj = _guest_problem_envelope(
                run_id=run_id,
                seat_label=seat_label,
                provider=provider,
                model=model,
                problem=exc.problem,
                title=exc.title,
                detail=exc.detail,
                status=exc.status,
                exit_code=exc.exit_code,
                retryable=exc.retryable,
                duration_ms=dur,
            )
            return _finish(exc.exit_code, "", err_msg, env_obj, lease_id=cb_lease_id)

    # 3. Native Hermes binary discovery + semver >= 1.0.0 verification via hermes_worker.
    run_temp_dir = Path(tempfile.mkdtemp(prefix="terukirdo_guest_run_"))
    cb_klock = None
    secret_literals: list[str] = []
    try:
        try:
            explicit_bin = hermes_bin if (isinstance(hermes_bin, str) and hermes_bin.strip() and hermes_bin != "hermes") else None
            exe_path = _hw.discover_hermes_binary(explicit_bin, repo_root=eff_repo)
        except _hw.HermesWorkerError as exc:
            dur = max(0, int((time.monotonic() - t0) * 1000))
            err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] {exc.detail}\n"
            env_obj = _guest_problem_envelope(
                run_id=run_id,
                seat_label=seat_label,
                provider=provider,
                model=model,
                problem=exc.problem,
                title=exc.title,
                detail=exc.detail,
                status=exc.status,
                exit_code=exc.exit_code,
                retryable=exc.retryable,
                duration_ms=dur,
            )
            return _finish(exc.exit_code, "", err_msg, env_obj, lease_id=cb_lease_id)

        isolated_home = (run_temp_dir / "isolated_home") if eff_local else None
        child_env, secret_literals = _hw.build_child_env(
            eff_repo,
            run_temp_dir,
            provider=provider,
            sandbox="read-only",
            mode="review",
            isolated_hermes_home=isolated_home,
        )

        try:
            _hw.verify_hermes_version(
                exe_path,
                child_env=child_env,
                wall_budget=min(20.0, float(run_budget)),
                idle_budget=min(15.0, float(run_budget)),
            )
        except _hw.HermesWorkerError as exc:
            dur = max(0, int((time.monotonic() - t0) * 1000))
            err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] {exc.detail}\n"
            env_obj = _guest_problem_envelope(
                run_id=run_id,
                seat_label=seat_label,
                provider=provider,
                model=model,
                problem=exc.problem,
                title=exc.title,
                detail=exc.detail,
                status=exc.status,
                exit_code=exc.exit_code,
                retryable=exc.retryable,
                duration_ms=dur,
            )
            return _finish(exc.exit_code, "", err_msg, env_obj, lease_id=cb_lease_id, secret_lits=secret_literals)

        # 4. Shared global CoralBricks Concurrency=1 persistent kernel lock (.klock).
        if _is_coral_seat(seat_label, provider, eff_profile):
            shared_store = _hw.default_session_store_dir()
            klock_path = shared_store / _hw.CORALBRICKS_CONCURRENCY_LOCK_NAME
            wait_s = max(0.1, float(run_budget) - (time.monotonic() - t0) - 0.5)
            try:
                cb_klock = _met.acquire_kernel_lock(
                    klock_path,
                    wait_budget_s=wait_s,
                    poll_s=_hw.CORALBRICKS_LOCK_POLL_SECONDS,
                    run_id=run_id,
                )
            except (_met.KernelLockTimeoutError, OSError) as exc:
                dur = max(0, int((time.monotonic() - t0) * 1000))
                err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] CoralBricks concurrency=1 lock timeout: {exc}\n"
                env_obj = _guest_problem_envelope(
                    run_id=run_id,
                    seat_label=seat_label,
                    provider=provider,
                    model=model,
                    problem="provider-concurrency-locked",
                    title="CoralBricks single-concurrency lock timeout",
                    detail=err_msg.strip(),
                    status=409,
                    exit_code=2,
                    retryable=True,
                    duration_ms=dur,
                )
                return _finish(2, "", err_msg, env_obj, record_cb=False, secret_lits=secret_literals)

        store_dir = session_store_dir or DEFAULT_SESSION_STORE_DIR
        clean_session = session.strip() if isinstance(session, str) and session.strip() else None
        target_resume_id = (
            resume_session_id.strip()
            if isinstance(resume_session_id, str) and resume_session_id.strip()
            else (load_session_id(clean_session, provider, model, store_dir) if clean_session else None)
        )

        eff_cwd = eff_repo if eff_repo is not None else Path.cwd()
        cmd = build_hermes_cmd(
            query_file="-",
            provider=provider,
            model=model,
            resume_session_id=target_resume_id,
            reasoning=eff_reasoning,
            run_budget=run_budget,
            profile=eff_profile,
            hermes_bin=str(exe_path),
            cwd=eff_cwd,
            base_url=eff_base_url,
            local_gpu=eff_local,
        )

        rem_wall = max(5.0, float(run_budget) - (time.monotonic() - t0))
        run_res = _hw.execute_hermes_process(
            cmd,
            cwd=eff_cwd,
            child_env=child_env,
            stdin_mode="pipe",
            sandbox="read-only",
            prompt_bytes=prompt_text.encode("utf-8"),
            wall_budget=rem_wall,
            idle_budget=min(rem_wall, max(30.0, rem_wall * 0.8)),
            parse_jsonl=True,
        )
    finally:
        if cb_klock is not None:
            try:
                cb_klock.release()
            except Exception:
                pass
        shutil.rmtree(run_temp_dir, ignore_errors=True)

    dur = max(0, int((time.monotonic() - t0) * 1000))
    if run_res.timed_out_kind is not None:
        is_idle = run_res.timed_out_kind == "idle"
        err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] Hermes CLI timed out ({run_res.timed_out_kind}).\n"
        env_obj = _guest_problem_envelope(
            run_id=run_id,
            seat_label=seat_label,
            provider=provider,
            model=model,
            problem="idle-timeout" if is_idle else "wall-timeout",
            title=f"Guest seat '{seat_label}' timed out",
            detail=err_msg.strip(),
            status=408 if is_idle else 504,
            exit_code=2,
            retryable=True,
            duration_ms=dur,
        )
        return _finish(2, "", err_msg, env_obj, lease_id=cb_lease_id, secret_lits=secret_literals)

    if run_res.kill_switch_reason is not None:
        ks_detail = f"{run_res.kill_switch_reason} ({run_res.kill_switch_tool})" if run_res.kill_switch_tool else str(run_res.kill_switch_reason)
        err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] T12 zero-tool kill-switch triggered ({ks_detail}).\n"
        env_obj = _guest_problem_envelope(
            run_id=run_id,
            seat_label=seat_label,
            provider=provider,
            model=model,
            problem="forbidden-tool-invocation",
            title="Zero-tool sandbox violation terminated by T12 kill-switch",
            detail=err_msg.strip(),
            status=403,
            exit_code=4,
            retryable=False,
            duration_ms=dur,
        )
        return _finish(4, "", err_msg, env_obj, lease_id=cb_lease_id, secret_lits=secret_literals)

    cleaned_stdout = strip_ansi(run_res.stream_last_message or "")
    raw_stderr_str = run_res.stderr_tail.decode("utf-8", errors="replace") if isinstance(run_res.stderr_tail, (bytes, bytearray)) else str(run_res.stderr_tail or "")
    cleaned_stderr = strip_ansi(raw_stderr_str)
    if run_res.result_error_message:
        cleaned_stderr = f"{run_res.result_error_message}\n{cleaned_stderr}".strip()

    eff_rc = run_res.result_exit_code if (run_res.result_exit_code is not None and run_res.result_exit_code != 0) else run_res.returncode
    failure_kind = classify_failure(eff_rc, cleaned_stdout, cleaned_stderr)
    if failure_kind == "quota_exceeded":
        detail = _summarize_error(cleaned_stderr, cleaned_stdout)
        ra = _met.parse_retry_after_seconds(cleaned_stderr + "\n" + cleaned_stdout)
        err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] (quota_exceeded) {detail}\n"
        env_obj = _guest_problem_envelope(
            run_id=run_id,
            seat_label=seat_label,
            provider=provider,
            model=model,
            problem="quota-exhausted",
            title=f"Guest seat '{seat_label}' quota exhausted",
            detail=detail,
            status=429,
            exit_code=2,
            retryable=True,
            duration_ms=dur,
            retry_after_sec=ra,
        )
        return _finish(2, "", err_msg, env_obj, lease_id=cb_lease_id, secret_lits=secret_literals)

    if failure_kind == "authentication_failed":
        detail = _summarize_error(cleaned_stderr, cleaned_stdout)
        err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] (authentication_failed) {detail}\n"
        env_obj = _guest_problem_envelope(
            run_id=run_id,
            seat_label=seat_label,
            provider=provider,
            model=model,
            problem="authentication-unavailable",
            title=f"Guest seat '{seat_label}' authentication unavailable",
            detail=detail,
            status=401,
            exit_code=2,
            retryable=False,
            duration_ms=dur,
        )
        return _finish(2, "", err_msg, env_obj, lease_id=cb_lease_id, secret_lits=secret_literals)

    if failure_kind == "unavailable":
        detail = _summarize_error(cleaned_stderr, cleaned_stdout)
        err_msg = f"[HERMES_GUEST_UNAVAILABLE: {seat_label}] Hermes CLI exited with code {eff_rc}: {detail}\n"
        env_obj = _guest_problem_envelope(
            run_id=run_id,
            seat_label=seat_label,
            provider=provider,
            model=model,
            problem="provider-unavailable",
            title=f"Guest seat '{seat_label}' provider unavailable",
            detail=detail,
            status=503,
            exit_code=2,
            retryable=True,
            duration_ms=dur,
        )
        return _finish(2, "", err_msg, env_obj, lease_id=cb_lease_id, secret_lits=secret_literals)

    parsed_sid = (run_res.session_id or "").strip()
    if not parsed_sid:
        m_sid = SESSION_ID_RE.search(cleaned_stderr)
        parsed_sid = m_sid.group(1).strip() if m_sid else ""
    if clean_session and parsed_sid and parsed_sid != target_resume_id:
        save_session_id(clean_session, seat_label, provider, model, parsed_sid, store_dir)

    session_line = f"session_id: {parsed_sid}" if (emit_session_id and parsed_sid) else ""
    ok_env = {
        "ok": True,
        "schema_version": 1,
        "run_id": run_id,
        "status": 200,
        "exit_code": 0,
        "seat": seat_label,
        "provider": provider,
        "model": model,
        "session_id": parsed_sid or target_resume_id,
        "duration_ms": dur,
        "usage": run_res.usage,
        "last_message": cleaned_stdout,
    }
    return _finish(0, cleaned_stdout, session_line, ok_env, lease_id=cb_lease_id, secret_lits=secret_literals)


def run_guest_query(
    seat_label: str,
    provider: str,
    model: str,
    prompt_text: str,
    session: str | None = None,
    resume_session_id: str | None = None,
    session_store_dir: Path | None = None,
    reasoning: str = DEFAULT_REASONING,
    run_budget: int = DEFAULT_RUN_BUDGET,
    profile: str | None = None,
    hermes_bin: str = "hermes",
    emit_session_id: bool = False,
    *,
    base_url: str | None = None,
    local_gpu: bool = False,
    no_telemetry: bool = False,
) -> tuple[int, str, str]:
    """Backward-compatible 3-tuple wrapper around `run_guest_query_detailed`."""
    code, out_txt, extra, _env = run_guest_query_detailed(
        seat_label=seat_label,
        provider=provider,
        model=model,
        prompt_text=prompt_text,
        session=session,
        resume_session_id=resume_session_id,
        session_store_dir=session_store_dir,
        reasoning=reasoning,
        run_budget=run_budget,
        profile=profile,
        hermes_bin=hermes_bin,
        emit_session_id=emit_session_id,
        base_url=base_url,
        local_gpu=local_gpu,
        no_telemetry=no_telemetry,
    )
    return code, out_txt, extra


def run_preflight(
    seats: list[str] | None = None,
    run_budget: int = DEFAULT_PREFLIGHT_BUDGET,
    profile: str | None = None,
    hermes_bin: str = "hermes",
    *,
    include_local: bool = False,
    fallback_local: bool = False,
    no_telemetry: bool = False,
) -> dict[str, Any]:
    """Probe target guest seats in parallel and classify ready vs evicted seats (with optional local dual-GPU fallback)."""
    raw_seats = [s.strip().lower() for s in seats if s and s.strip()] if seats else list(GUEST_SEATS.keys())
    if include_local:
        for loc_name in LOCAL_FALLBACK_SEATS:
            if loc_name not in raw_seats:
                raw_seats.append(loc_name)
    target_seats = list(dict.fromkeys(raw_seats))

    def _probe_one(seat_name: str) -> tuple[str, dict[str, Any]]:
        seat_label, provider, model = resolve_seat(seat_name)
        meta = ALL_SEATS[seat_name]
        t0 = time.monotonic()
        code, _out, err, env_obj = run_guest_query_detailed(
            seat_label=seat_label,
            provider=provider,
            model=model,
            prompt_text=DEFAULT_PREFLIGHT_PROMPT,
            reasoning="none",
            run_budget=run_budget,
            profile=profile or meta.get("profile"),
            hermes_bin=hermes_bin,
            base_url=meta.get("base_url"),
            local_gpu=bool(meta.get("local_gpu", False)),
            no_telemetry=no_telemetry,
        )
        latency_ms = round((time.monotonic() - t0) * 1000)
        swarm_name = str(meta["swarm_name"])
        if code == 0:
            ok = True
            status_label = "ready"
            reason = ""
        else:
            ok = False
            if int(env_obj.get("status", 503)) == 429 or "(quota_exceeded)" in err:
                status_label = "quota_exceeded"
            elif int(env_obj.get("status", 503)) == 401 or "(authentication_failed)" in err:
                status_label = "authentication_failed"
            else:
                status_label = "unavailable"
            reason = err.strip()
        return seat_name, {
            "ok": ok,
            "status": status_label,
            "http_status": int(env_obj.get("status", 200 if ok else 503)),
            "swarm_name": swarm_name,
            "provider": provider,
            "model": model,
            "local_gpu": bool(meta.get("local_gpu", False)),
            "latency_ms": latency_ms,
            "reason": reason,
        }

    probe_map: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(target_seats))) as executor:
        for seat_name, entry in executor.map(_probe_one, target_seats):
            probe_map[seat_name] = entry

    ready: list[str] = []
    evicted: list[dict[str, Any]] = []
    results: dict[str, dict[str, Any]] = {}
    for seat_name in target_seats:
        entry = probe_map[seat_name]
        results[seat_name] = entry
        if entry["ok"]:
            ready.append(seat_name)
        else:
            evicted.append(
                {
                    "seat": seat_name,
                    "swarm_name": entry["swarm_name"],
                    "provider": entry["provider"],
                    "model": entry["model"],
                    "status": entry["status"],
                    "reason": entry["reason"],
                }
            )

    substitutes: list[str] = []
    if fallback_local and evicted and len(ready) < MAX_GRAND_COUNCIL_GUEST_SEATS:
        for loc_name in LOCAL_FALLBACK_SEATS:
            if len(ready) >= MAX_GRAND_COUNCIL_GUEST_SEATS:
                break
            if loc_name in results:
                continue
            _, loc_entry = _probe_one(loc_name)
            results[loc_name] = loc_entry
            if loc_entry["ok"]:
                ready.append(loc_name)
                substitutes.append(loc_name)
            else:
                evicted.append(
                    {
                        "seat": loc_name,
                        "swarm_name": loc_entry["swarm_name"],
                        "provider": loc_entry["provider"],
                        "model": loc_entry["model"],
                        "status": loc_entry["status"],
                        "reason": loc_entry["reason"],
                    }
                )

    return {
        "council_capacity": "9 seats (5 native + 4 guest)",
        "ready": ready[:MAX_GRAND_COUNCIL_GUEST_SEATS],
        "evicted": evicted,
        "local_substitutes": substitutes,
        "results": results,
    }


def _configure_utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _read_prompt(args: argparse.Namespace, repo_root: Path | None) -> str:
    if args.prompt is not None:
        return str(args.prompt)

    if args.prompt_file is not None:
        confined = _met.validate_confined_prompt_file(str(args.prompt_file), repo_root)
        if confined is None:
            return sys.stdin.read()
        return confined.read_text(encoding="utf-8")

    if not sys.stdin.isatty():
        return sys.stdin.read()

    raise ValueError("No prompt provided. Use --prompt, --prompt-file, or pipe via stdin.")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Bridge external frontier guest models via Hermes CLI v1.0+ zero-tool Read-Only sandbox "
            "for 9 seats (5 native + 4 guest) Grand Council debates plus optional local dual-GPU substitutes."
        )
    )
    parser.add_argument(
        "--seat",
        choices=sorted(ALL_SEATS.keys()),
        help="Preset guest seat identifier (cloud: coral, deepseek, qwen, gpt; local: local-12g, local-iq4).",
    )
    parser.add_argument("--provider", help="Override or specify Hermes provider.")
    parser.add_argument("--model", help="Override or specify Hermes model slug.")
    parser.add_argument("--profile", help="Optional Hermes profile (-p).")
    parser.add_argument("--base-url", help="Optional literal loopback base URL for local custom seats.")

    prompt_group = parser.add_mutually_exclusive_group()
    prompt_group.add_argument("--prompt", help="Inline prompt text.")
    prompt_group.add_argument(
        "--prompt-file",
        help="Path to UTF-8 prompt file inside repository/brain-scratch (or '-' for stdin).",
    )

    session_group = parser.add_mutually_exclusive_group()
    session_group.add_argument(
        "--session",
        help="Named thread identifier mapped to a Hermes session_id for multi-round continuity.",
    )
    session_group.add_argument(
        "--resume",
        help="Explicit Hermes session_id to resume.",
    )
    parser.add_argument(
        "--reasoning",
        default=None,
        choices=VALID_REASONING_LEVELS,
        help=f"Reasoning effort level (default: seat preset or {DEFAULT_REASONING}).",
    )
    parser.add_argument(
        "--run-budget",
        type=int,
        default=DEFAULT_RUN_BUDGET,
        help=f"Internal wall timeout budget in seconds (minimum 10, default: {DEFAULT_RUN_BUDGET}; never forwarded as --run-budget).",
    )
    parser.add_argument(
        "--emit-session-id",
        action="store_true",
        help="Emit extracted session_id line to stderr on success.",
    )
    parser.add_argument(
        "--list-seats",
        action="store_true",
        help="Print preset GUEST_SEATS (and LOCAL_FALLBACK_SEATS) JSON and exit.",
    )
    parser.add_argument(
        "--preflight",
        action="store_true",
        help="Probe target guest seats in parallel and print ready/evicted JSON.",
    )
    parser.add_argument(
        "--seats",
        nargs="+",
        choices=sorted(ALL_SEATS.keys()),
        help="Target guest seats for --preflight (default: all 4 cloud GUEST_SEATS).",
    )
    parser.add_argument(
        "--include-local",
        action="store_true",
        help="Include local dual-GPU seats (local-12g, local-iq4) during --preflight.",
    )
    parser.add_argument(
        "--fallback-local",
        action="store_true",
        help="Probe local dual-GPU seats as substitutes for evicted cloud seats during --preflight.",
    )
    parser.add_argument(
        "--preflight-budget",
        type=int,
        default=DEFAULT_PREFLIGHT_BUDGET,
        help=f"Per-seat Hermes preflight wall budget in seconds (minimum 10, default: {DEFAULT_PREFLIGHT_BUDGET}).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit single-line 7-bit ASCII RFC 9457 JSON envelope (<= 16,384 B).",
    )
    parser.add_argument(
        "--no-telemetry",
        action="store_true",
        help="Disable NDJSON telemetry and circuit-breaker state updates.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_streams()
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    repo_root = _find_repo_root_safe()

    if args.list_seats:
        listing = {
            "council_capacity": "9 seats (5 native + 4 guest)",
            "guest_seats": GUEST_SEATS,
            "local_fallback_seats": LOCAL_FALLBACK_SEATS,
        }
        sys.stdout.write(json.dumps(listing, indent=2, ensure_ascii=True, allow_nan=False) + "\n")
        return 0

    if args.preflight:
        if args.preflight_budget < 10:
            parser.error("--preflight-budget must be >= 10")
        report = run_preflight(
            seats=args.seats,
            run_budget=args.preflight_budget,
            profile=args.profile,
            include_local=bool(args.include_local),
            fallback_local=bool(args.fallback_local),
            no_telemetry=bool(args.no_telemetry),
        )
        evicted_names = [f"{e['seat']}({e['status']})" for e in report["evicted"]]
        sys.stderr.write(
            f"[tkd] preflight ready={report['ready']} evicted={evicted_names}\n"
        )
        if args.json:
            sys.stdout.write(
                _met.serialize_rfc9457_envelope({"ok": True, "status": 200, "exit_code": 0, **report}) + "\n"
            )
        else:
            sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False) + "\n")
        return 0

    if args.run_budget < 10:
        parser.error("--run-budget must be >= 10")

    try:
        seat_label, provider, model = resolve_seat(args.seat, args.provider, args.model)
        prompt_text = _read_prompt(args, repo_root)
    except _met.PromptFileSecurityError as exc:
        env_obj = _guest_problem_envelope(
            run_id=str(uuid.uuid4()),
            seat_label=str(args.seat or "unknown"),
            provider=str(args.provider or "unknown"),
            model=str(args.model or "unknown"),
            problem="forbidden-prompt-file",
            title="Denied --prompt-file path",
            detail=str(exc),
            status=403,
            exit_code=4,
            retryable=False,
            duration_ms=0,
        )
        if args.json:
            sys.stdout.write(_met.serialize_rfc9457_envelope(env_obj) + "\n")
        else:
            sys.stderr.write(f"[ERROR] {exc}\n")
        return 4
    except (ValueError, OSError) as exc:
        env_obj = _guest_problem_envelope(
            run_id=str(uuid.uuid4()),
            seat_label=str(args.seat or "unknown"),
            provider=str(args.provider or "unknown"),
            model=str(args.model or "unknown"),
            problem="invalid-arguments",
            title="Invalid CLI arguments",
            detail=str(exc),
            status=400,
            exit_code=1,
            retryable=False,
            duration_ms=0,
        )
        if args.json:
            sys.stdout.write(_met.serialize_rfc9457_envelope(env_obj) + "\n")
        else:
            sys.stderr.write(f"[ERROR] {exc}\n")
        return 1

    if not prompt_text.strip():
        msg = "Prompt text is empty."
        if args.json:
            env_obj = _guest_problem_envelope(
                run_id=str(uuid.uuid4()),
                seat_label=seat_label,
                provider=provider,
                model=model,
                problem="invalid-arguments",
                title="Empty prompt",
                detail=msg,
                status=400,
                exit_code=1,
                retryable=False,
                duration_ms=0,
            )
            sys.stdout.write(_met.serialize_rfc9457_envelope(env_obj) + "\n")
        else:
            sys.stderr.write(f"[ERROR] {msg}\n")
        return 1

    exit_code, stdout_text, extra, env_obj = run_guest_query_detailed(
        seat_label=seat_label,
        provider=provider,
        model=model,
        prompt_text=prompt_text,
        session=args.session,
        resume_session_id=args.resume,
        reasoning=args.reasoning,
        run_budget=args.run_budget,
        profile=args.profile,
        emit_session_id=bool(args.emit_session_id),
        base_url=args.base_url,
        repo_root=repo_root,
        no_telemetry=bool(args.no_telemetry),
    )

    if args.json:
        if exit_code != 0 and extra:
            sys.stderr.write(extra)
        sys.stdout.write(_met.serialize_rfc9457_envelope(env_obj) + "\n")
        return exit_code

    if exit_code != 0:
        sys.stderr.write(extra)
        return exit_code

    if stdout_text:
        sys.stdout.write(stdout_text)
        if not stdout_text.endswith("\n"):
            sys.stdout.write("\n")

    if extra:
        sys.stderr.write(extra + "\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
