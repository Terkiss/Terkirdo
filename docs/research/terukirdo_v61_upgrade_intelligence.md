# Terukirdo v6.1 Upgrade — Phase 2 Deep Intelligence Research Bundle

- **Research Target**: Terukirdo Protocol `v6.1` (`SPEC-20261228-TERUKIRDO-V61-UPGRADE`)
- **Baseline Commit**: `0976fa8dc3553794c23e923da30bdb9cf687d2f8` (`20261215a`, final `v6.0` + Antigravity CLI `v1.6.4` baseline)
- **Generated**: `2026-12-28`
- **Collection Method**: 4-Scout Parallel Native Swarm Sweep (`rfc-scout`, `oss-scout`, `cve-scout`, `bench-scout`; `0` narrator/monitor; all 4 scouts cleanly terminated via `swarm(action="kill")` upon completion) under `.agents/skills/universal-crawler/SKILL.md` governance.

---

## 1. Authoritative External Standards, CVEs, CWEs & Official References

1. **IETF RFC 8259** — *The JavaScript Object Notation (JSON) Data Interchange Format* (STD 90): https://www.rfc-editor.org/rfc/rfc8259
2. **IETF RFC 9457** — *Problem Details for HTTP APIs* (obsoleting RFC 7807): https://www.rfc-editor.org/rfc/rfc9457
3. **IETF RFC 9110** — *HTTP Semantics* (STD 97): https://www.rfc-editor.org/rfc/rfc9110
4. **IETF RFC 9112** — *HTTP/1.1 Message Syntax and Routing* (STD 99): https://www.rfc-editor.org/rfc/rfc9112
5. **IETF RFC 3986** — *Uniform Resource Identifier (URI): Generic Syntax* (STD 66): https://www.rfc-editor.org/rfc/rfc3986
6. **OASIS SARIF v2.1.0 Specification** (§3.27.17 `partialFingerprints`): https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html
7. **OASIS SARIF v2.1.0 Errata 01 JSON Schema**: https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/schemas/sarif-schema-2.1.0.json
8. **JSON Lines / NDJSON Specification**: https://jsonlines.org/
9. **OpenAI Codex CLI Official Repository** (`codex exec`, `review`, `--json`, `--output-schema`): https://github.com/openai/codex
10. **CVE-2024-24576 ("BatBadBut", CWE-78 Windows `.cmd`/`.bat` argument injection)**: https://nvd.nist.gov/vuln/detail/CVE-2024-24576
11. **CVE-2025-59532 (Codex CLI `0.2.0–0.38.0` writable-cwd sandbox escape, fixed `0.39.0`)**: https://nvd.nist.gov/vuln/detail/CVE-2025-59532
12. **CVE-2025-61260 (Codex CLI `<= 0.23.0` implicit repo `.env`/`.codex/config.toml` RCE)**: https://nvd.nist.gov/vuln/detail/CVE-2025-61260
13. **CWE-918 (Server-Side Request Forgery / SSRF)**: https://cwe.mitre.org/data/definitions/918.html
14. **CWE-444 (Inconsistent Interpretation of HTTP Requests / Request Smuggling)**: https://cwe.mitre.org/data/definitions/444.html
15. **CWE-532 (Insertion of Sensitive Information into Log File)**: https://cwe.mitre.org/data/definitions/532.html
16. **CWE-367 (Time-of-Check Time-of-Use / TOCTOU Race Condition)**: https://cwe.mitre.org/data/definitions/367.html
17. **Microsoft Learn — `JOBOBJECT_BASIC_LIMIT_INFORMATION` (`0x2000 | 0x0400`)**: https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information
18. **Microsoft Learn — NTFS `FILE_ATTRIBUTE_REPARSE_POINT` (`0x0400`)**: https://learn.microsoft.com/en-us/windows/win32/fileio/file-attribute-constants
19. **Microsoft Learn — `MoveFileExW` (`MOVEFILE_REPLACE_EXISTING`, `WinError 5`/`32`)**: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw
20. **PEP 562 — Module `__getattr__` and `__dir__`**: https://peps.python.org/pep-0562/
21. **Python 3 Stdlib `json` (`parse_constant`, `allow_nan`)**: https://docs.python.org/3/library/json.html
22. **Python 3 Stdlib `urllib.parse`**: https://docs.python.org/3/library/urllib.parse.html
23. **Python 3 Stdlib `os.replace`**: https://docs.python.org/3/library/os.html#os.replace
24. **Python 3 Stdlib `sys.dont_write_bytecode`**: https://docs.python.org/3/library/sys.html#sys.dont_write_bytecode
25. **Python 3 Stdlib `concurrent.futures.ThreadPoolExecutor`**: https://docs.python.org/3/library/concurrent.futures.html#concurrent.futures.ThreadPoolExecutor
26. **Python 3 Stdlib `subprocess.run`**: https://docs.python.org/3/library/subprocess.html#subprocess.run
27. **Python 3 Stdlib `unittest.TestLoader.discover`**: https://docs.python.org/3/library/unittest.html#unittest.TestLoader.discover
28. **Python 3 Data Model — Customizing Module Attribute Access (`__getattr__`)**: https://docs.python.org/3/reference/datamodel.html#customizing-module-attribute-access
29. **Python 3 Stdlib `os.cpu_count`**: https://docs.python.org/3/library/os.html#os.cpu_count
30. **Python 3 Tutorial — Importing From a Package (`__all__`)**: https://docs.python.org/3/tutorial/modules.html#importing-from-a-package

---

## 2. Protocol & Wire-Format Findings (`rfc-scout`)

### 2.1 RFC 8259 Strict JSON Compliance (`auth.json`, `themes/*.json`, `parse_jsonc_bytes`)
- **Gap Identified**: In `scripts/harness/validate_harness.py`, `validate_plugin_auth_json_bytes` (`L1690-L1709`) and `validate_optional_workspace_security_files` Step E (`themes/*.json`, `L2116-L2131`) reject raw NUL (`b"\x00"`) and UTF-8 BOM (`b"\xef\xbb\xbf"`), but invoke bare `json.loads(text)` without `parse_constant`. Python's default `json.loads` accepts IEEE 754 `NaN`, `Infinity`, and `-Infinity`, violating **RFC 8259 Section 6** and creating parser differentials against Go (`encoding/json`), Rust (`serde_json`), and ECMAScript (`JSON.parse`).
- **Normative Fix**:
  - Introduce `loads_strict_rfc8259_bytes(raw_bytes: bytes, *, label: str)` rejecting raw NUL and UTF-8/UTF-16 BOMs (`b"\xef\xbb\xbf"`, `b"\xff\xfe"`, `b"\xfe\xff"`), decoding strictly via UTF-8, and calling `json.loads(text, parse_constant=_reject_json_constant)` (catching `ValueError` alongside `json.JSONDecodeError`).
  - Also wire `parse_constant=_reject_json_constant` into `parse_jsonc_bytes` and enforce `allow_nan=False` on all JSON serializers (`serialize_envelope`, telemetry NDJSON writer, circuit-breaker persistence).

### 2.2 RFC 9457 Single-Line 7-Bit ASCII CLI Envelopes (`<= 16,384` Bytes) & Status Harmonization
- **Discrepancy Identified**: `scripts/harness/codex_worker.py` maps `quota-exhausted -> status=429` and `authentication-unavailable -> status=401`, whereas `scripts/harness/hermes_worker.py` (`L4969`, `L4982`) maps both to `status=503`. Meanwhile, `scripts/hermes_guest.py` emits unstructured stderr/stdout text.
- **Normative Fix**: Standardize HTTP status codes across `codex_worker.py`, `hermes_worker.py`, `multi_engine_review.py`, and `hermes_guest.py` (`--json` mode / shared envelope):
  - `400` (`invalid-arguments`, `exit_code=1`, `retryable=false`)
  - `401` (`authentication-unavailable`, `exit_code=2`, `retryable=false`, RFC 9110 §15.5.2)
  - `403` (`forbidden-flag`, `ssrf-blocked-base-url`, `protected-path-violation`, `vcs-state-tampered`, `forbidden-tool-invocation`, `exit_code=4`, `retryable=false`)
  - `408` / `504` (`idle-timeout` / `wall-timeout`, `exit_code=3`, `retryable=true`)
  - `409` (`session-locked`, `provider-concurrency-locked`, `exit_code=4`, `retryable=true`)
  - `422` (`output-schema-validation-failed`, `out-of-scope-write`, `exit_code=4`)
  - `429` (`quota-exhausted`, `circuit-open-quota`, `exit_code=2`, `retryable=true`, `retry_after_sec` extension, RFC 9110 §15.5.29)
  - `502` / `503` (`upstream-turn-failed` `502` `exit_code=4`; `binary-unavailable` `503` `exit_code=2` `retryable=false`; `provider-unavailable` & `circuit-open-offline` `503` `exit_code=2` `retryable=true`).
- Preserve all 5 RFC 9457 §3.1 core fields (`type`, `title`, `status`, `detail` [min `256` B floor], `instance`) during progressive `<= 16,384`-byte ASCII truncation (`ensure_ascii=True, allow_nan=False, separators=(",", ":")`).

### 2.3 RFC 9110 / RFC 3986 Framing Headers & `<= 64`-Char Header-Name Diagnostics
- **Secret-Leakage Bug Identified**: In `scripts/harness/validate_harness.py:1867-1870`, `f"... headers['{h_name}'] exceeds ..."` echoes `h_name` verbatim without length bounds or secret redaction. Because RFC 9110 §5.6.2 `tchar` permits alphanumeric + `.-_+~`, an accidentally pasted key (`sk-...`, `ghp_...`, `AIza...`, `eyJ...`) in a header key passes regex validation and is echoed in full.
- **Normative Fix**: Add `_format_safe_header_name_diag(h_name: str, max_len: int = 64) -> str` applying control-char escaping, secret pattern redaction, and `<= 64`-char truncation (`clean[:61] + "..."`), never echoing header values or raw URLs/netlocs.

### 2.4 NDJSON Telemetry (`2 MiB` -> `.1` Atomic Rotation) & Differentiated 3-State Circuit Breaker
- **Telemetry Ledger (`.agents/state/multi_engine_telemetry.jsonl`)**:
  - Open in binary append mode (`"ab"`) writing pure 7-bit ASCII `json.dumps(..., ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"` (`<= 4,096` B per line, exact `\n` terminator on Windows).
  - Strict metadata-only allowlist schema (`schema_version`, `ts_utc`, `run_id`, `caller_role`, `engine`, `route_key`, `mode`, `status`, `exit_code`, `problem`, `duration_ms`, `usage`, `cb_state_before`, `cb_state_after`, `error_summary_redacted <= 256 B`). Zero prompts, git diffs, file contents, raw URLs, or headers.
  - Pre-append check under exclusive lock `.agents/state/multi_engine_telemetry.jsonl.lock` (`O_CREAT | O_EXCL`, stale reap `15.0s`, wait budget `2.0s`, zero open handle to `.jsonl` during rename): if `cur_size > 0 and cur_size + len(line_bytes) > 2_097_152`, rotate atomically via `_win_safe_replace(jsonl, jsonl + ".1")` (max total footprint `<= 4 MiB`). Degrade fail-open on telemetry I/O exhaustion so review verdicts are never aborted.
- **3-State Circuit Breaker (`.agents/state/multi_engine_circuit.json`)**:
  - Keyed by `route_key = f"{engine}:{provider}:{target}"`, serialized via `.agents/state/multi_engine_circuit.json.lock`.
  - `CLOSED -> OPEN_QUOTA` (`900s` TTL, honoring RFC 9110 §10.2.3 `Retry-After` clamped to `[900, 3600]`) on first `429` / `quota-exhausted`.
  - `CLOSED -> OPEN_OFFLINE` (`120s` TTL) on connection refusal / `binary-unavailable` / `provider-unavailable` / local `127.0.0.1:8899` down (threshold `1` for local loopback or binary missing; `2` within `60s` for transient remote `502`/`504`; `400`/`403`/`422` client/policy errors never trip the breaker).
  - `OPEN_* -> HALF_OPEN` (single-probe lease exclusivity with `probe_lease_id` and `probe_lease_until_epoch = now + min(probe_timeout, 60.0)` to prevent thundering herd; backward clock-skew clamp `open_until <= now + 3600`).

---

## 3. Heterologous Multi-AI & OSS Architecture Findings (`oss-scout`)

### 3.1 Critical Codex vs. Hermes Review Contract Asymmetry
- **`scripts/harness/codex_worker.py` (`build_codex_cmd`, `L1423-L1607`, `_build_parser`, `L2970-L2983`)**: `codex_worker.py review` explicitly **rejects** `--output-schema`, `--session`, and `--allowed-file` (`status=400, exit_code=1`, because upstream `codex exec review` does not accept `--output-schema`).
- **`scripts/harness/hermes_worker.py`**: `hermes_worker.py review` natively enforces `EMBEDDED_REVIEW_VERDICT_SCHEMA` (6-field strict 4-Element findings) and caps diffs at `MAX_REVIEW_DIFF_BYTES = 96 * 1024` using safe git flags (`--no-ext-diff --no-textconv --ignore-cr-at-eol`).
- **Normative Fan-Out Contract for `scripts/harness/multi_engine_review.py`**:
  - MUST invoke `codex_worker.py review` (strictly read-only, WITHOUT `--output-schema`) so `first-reviewer`/`tech-expert` remain inside the `review`-only non-slash gate, and parse Codex's `last_message` with a deterministic JSON/structured 4-Element parser (prompting Codex via `--prompt` to emit strict JSON matching the 4-Element schema, with fail-closed demotion of incomplete `P1`/`P2` items to `P3` or `dropped_unproven`).
  - Simultaneously invoke `hermes_worker.py review --preset coral` (serialized through `provider_coralbricks_concurrency_1.lock`), falling back to local dual-GPU `hermes_worker.py review --preset 12g` (then `iq4`) at `http://127.0.0.1:8899/v1` whenever cloud engines are unavailable or circuit-open.
  - Deduplicate findings via OASIS SARIF v2.1.0 §3.27.17 `partialFingerprints` (`primaryLocationHunkHash/v1` + `contextSnippetHash/v1`) and 2-pass sliding-window clustering (`same norm_path`, `|line_a - line_b| <= 3`, Jaccard `>= 0.50` on contract + trigger). Classify merged items as `CONSENSUS_CONFIRMED` (`>= 2` engines, max severity wins) or `SINGLE_ENGINE_PROVEN` (preserving single-engine proven `P1`/`P2` security defects without silencing them). Return `exit_code = 2` (`all-engines-unavailable`) gracefully if zero engines complete.

### 3.2 `scripts/hermes_guest.py` Unification onto `hermes_worker.py` & 9-Seat Grand Council
- **Current Divergence**: `scripts/hermes_guest.py` (`608 L`, `20,570 B`) emits deprecated pre-v1.0 flags (`--run-budget`, `--no-restore-cwd`) explicitly banned in `hermes_worker.py`'s `FORBIDDEN_CLI_FLAGS`, uses raw `shutil.which` + `subprocess.run` without PE `MZ` validation, env scrubbing, Win32 Job Object, `stream-json`, or `provider_coralbricks_concurrency_1.lock`, and only supports `3` seats (`deepseek`, `qwen`, `gpt`).
- **Normative Unification**: Refactor `scripts/hermes_guest.py` into a thin Read-Only adapter importing `scripts/harness/hermes_worker.py`'s hardened core (`discover_hermes_binary`, `verify_hermes_version >= 1.0.0`, `build_hermes_cmd` with `--in <cwd>` & `--query-file -`, `execute_hermes_process` with non-breakaway Win32 Job Object + `T12` zero-tool kill-switch + `StreamJson`, and `acquire_excl_lock_with_wait` for `provider_coralbricks_concurrency_1.lock`). Map caller `--run-budget`/`--preflight-budget` internally to wall timeout without forwarding `--run-budget` to `hermes`. Expand `GUEST_SEATS` to **4 active cloud seats** (`coral`, `deepseek`, `qwen`, `gpt` -> **9-Seat Grand Council** alongside 5 native personas) plus optional local dual-GPU fallback presets (`local-12g`, `local-iq4` probed via `< 1.5s` `probe_local_llama_server`).

### 3.3 Facade Package Modularization & `sync_harness.py` Compatibility
- `scripts/harness/sync_harness.py` (`KERNEL_MIRROR_DIRS`, `L25-L34`) already recursively mirrors `.agents/hooks` and `scripts/harness` while skipping `__pycache__` and `.pyc`, so `.agents/hooks/policies/*` and `scripts/harness/validators/*` mirror 1:1 automatically.
- `scripts/harness/validate_harness.py` (`2,437 L`, `100,520 B`) currently omits `sys.dont_write_bytecode = True` and exposes `97` distinct symbols imported across `20` test suites (plus `os.path.dirname(__file__), "..", ".."` at `L2262`). Keeping `validate_harness.py` and `pre_tool_use_policy.py` as top-level Facades with `__all__` preserves exact `__file__` depth and 100% import compatibility.

---

## 4. Security, Vulnerability & Post-Mortem Findings (`cve-scout`)

1. **Supply-Chain & Native Binary Floors (`CVE-2024-24576`, `CVE-2025-59532`, `CVE-2025-61260`)**: `multi_engine_review.py` MUST never invoke raw `codex` or `hermes`; it must delegate strictly to `codex_worker.py` (`>= 0.39.0`, native PE `.exe`, external `CODEX_HOME`) and `hermes_worker.py` (`>= 1.0.0`, native PE `.exe`, scrubbed env). Unified `hermes_guest.py` inherits the identical `hermes_worker.py` shield.
2. **Concrete Windows NTFS Contention Bugs Discovered in Current Repo**:
   - `hermes_worker.py:2424`, `codex_worker.py:1795`, and `hermes_guest.py:157` invoke bare `os.replace()` without retrying Windows `WinError 5` (`ERROR_ACCESS_DENIED`) / `WinError 32` (`ERROR_SHARING_VIOLATION`) caused by concurrent readers or AV/indexer scans.
   - `hermes_worker.py:2338-2339` (`acquire_excl_lock_with_wait` for `provider_coralbricks_concurrency_1.lock`) catches ONLY `FileExistsError`, omitting `PermissionError(WinError 5)` raised by NTFS `STATUS_DELETE_PENDING` during rapid lock handoff between contending workers.
   - **Fix**: Introduce shared `_win_safe_replace(src, dst)` (`5` retries, bounded exponential backoff `10–160ms` + jitter on `winerror in (5, 32)`) and treat `PermissionError` with `winerror in (5, 32)` as retryable contention inside `acquire_excl_lock_with_wait` (preserving the `0`-byte in-flight race guard).
3. **Win32 Job Object Isolation**: Each parallel child reviewer launched by `multi_engine_review.py` runs inside its own non-breakaway Job Object (`0x2000 | 0x0400`, omitting `0x0800`/`0x1000` `BREAKAWAY_OK`) attached before stdin write so a single-engine timeout terminates its entire descendant tree without affecting sibling reviewers.
4. **Non-Slash Read-Only Cross-Review Threat Model (`first-reviewer` & `tech-expert`)**:
   - Bind `CROSS_REVIEW_EXEMPT_ROLES = frozenset({"first-reviewer", "tech-expert"})` strictly to `_resolve_active_role(payload)` (local transcript only — NEVER `rootConversationId`, NEVER `lastUserInput`).
   - Evaluate exemption strictly **per shell segment** inside both `posix_quotes=False` and `posix_quotes=True` passes (`depth <= 5`), allowing ONLY `codex_worker.py review`, `hermes_worker.py review`, and `scripts/harness/multi_engine_review.py` with strictly read-only flags (`allow_abbrev=False`).
   - `exec`, `resume`, `preflight --live-probe`, `--sandbox workspace-write`, `--allowed-file`, `--profile`, non-empty `-t`/`--toolsets`, `-c` forbidden config keys, inline `python -c` imports of worker modules, and non-literal-loopback `--base-url` remain unconditionally **DENIED** without explicit `/codex` or `/hermes` (and `READ_ONLY_ROLES` still deny write/mutation flags even with slash).
   - Keep `first-reviewer` and `tech-expert` locked in `LEAF_CANONICAL_ROLES` (`MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`).

---

## 5. Quantitative Benchmarks, 30-Suite Inventory & Byte-Budget Projections (`bench-scout`)

### 5.1 Measured Baseline (Windows 11 `10.0.26300`, Python `3.14.6`, `os.cpu_count() = 12`, `-X utf8 -B`)
| Artifact | Measured Size | Lines | Current Import / Gate Latency | v6.1 Target |
| --- | ---: | ---: | --- | --- |
| `.agents/hooks/pre_tool_use_policy.py` | `377,313 B` | `9,390` | `exec_module med=489.56ms` (`proc_total med=533.39ms`, breaches `500ms` budget!) | `< 50ms` `exec_module` via PEP 562 lazy `__getattr__` + `tool_name` dispatch + deferred stdlib imports + `@lru_cache` regexes |
| `scripts/harness/validate_harness.py` | `100,520 B` | `2,437` | `exec_module med=54.17ms` (`proc_total med=111.97ms`) | `< 50ms` `exec_module` (`~15–25ms` across 4 submodules + `sys.dont_write_bytecode = True`) |
| `AGENTS.md` | `18,148 B` | `154` | `1,052 B` free (`94.5%` of `19,200 B` cap) | `~12,550–12,950 B` (`> 6,200 B` free; `## Final Control` & `APPROVED FOR COMMIT ONLY` `< 14,000 B`) |
| `.agents/rules/safety.md` | `21,099 B` | `108` | `401 B` free (`98.1%` of `21,500 B` cap) | `~11,300–11,700 B` (`> 9,800 B` free) |
| `Terukirdo_Protocol_v6.0.md` | `121,817 B` | `1,913` | Root SSOT (`v6.0`) | Promoted to `Terukirdo_Protocol_v6.1.md`; `v6.0` archived to `docs/archive/Terukirdo_Protocol_v6.0.md` |
| `docs/v2_specs/*` (`4` files) | `40,217 B` | `854` | Active in `KERNEL_MIRROR_DIRS` | Archived to `docs/archive/v2_specs/` (+ `V2_Architecture_Spec.md`, `V2_Implementation_Plan.md`) & removed from mirror |

- **Critical Performance Discovery**: `cProfile` on `.agents/hooks/pre_tool_use_policy.py` (`0.621s` total) revealed `builtins.compile = 325ms` (`52.3%`) + `_io.open_code = 203ms` (`32.7%`) + `subprocess = 49ms` + `re.compile = 34ms` because `sys.dont_write_bytecode = True` recompiles all `377 KB` on every hook call. **Eagerly importing all 4 submodules inside the facade would STILL compile `377 KB` and FAIL `< 50ms`.** Therefore, `.agents/hooks/pre_tool_use_policy.py` MUST combine (1) **PEP 562 lazy `__getattr__` + `__dir__`** for top-level backward-compat symbol access, (2) **`tool_name`-routed lazy dispatch in `main()`** so non-shell tool calls compile only their single target policy module (`~35–60 KB`), (3) deferred imports (`subprocess`, `ipaddress`, `urllib.parse`, `base64`), and (4) `@functools.lru_cache` around non-hot compiled regex tables.

### 5.2 Complete 30-Suite `tests/harness/` Inventory (`835,774 B`, `19,119 L`, `196` Tests)
- **Total Suites**: `30` (`14` suites contain obsolete `git diff --name-only HEAD` file-freeze locks; `18` suites assert historical `v1.5.7`..`v1.6.4` prose substrings in `AGENTS.md`/`safety.md`/`multi-engine-dispatch.md`; `12` suites are pure functional).
- **Measured Module-Level Parallel Run (`WORKERS=12`)**: `WALL = 140.42s`, `SUM = 1,120.25s`, `PASSED = 29/30` (`1` contention flake on `test_cli_v161_helium_alignment.py` `601.1ms > 500ms`). Single-module straggler `test_helium_codex_worker.py` alone takes `92.04s` unloaded (`120.22s` under load), proving **module-level parallelism hits an Amdahl's Law wall above `60s`**.
- **Normative Parallel Runner (`scripts/harness/run_harness_tests.py`)**:
  1. **Method-Level (`TestCase.id()`) Sharding + LPT Scheduling**: Enumerate individual `unittest` test methods via `unittest.TestLoader().discover(...)`, ordering heavy worker/sync/hook tests first to cut single-task critical path from `92–120s` down to `~15–25s`.
  2. **Worker Isolation**: `ThreadPoolExecutor(max_workers=min(8, max(2, os.cpu_count() or 4)))` invoking `[sys.executable, "-X", "utf8", "-B", "-m", "unittest", test_id]` with `PYTHONDONTWRITEBYTECODE=1` and per-worker isolated `TEMP`/`TMP`/`TMPDIR`.
  3. **2-Phase Latency Lane**: Execute latency-sensitive hook timing tests (`@latency_sensitive` / `test_*latency*`) solo after the parallel pool drains (`~2–3s`) so concurrent CPU saturation never flakes the `PreToolUse` latency gate.
  4. **Projected Wall Time**: `~28–42s` (`< 45s` target, strictly `< 60s` hard cap).
