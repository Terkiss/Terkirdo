# Phase 2 Deep Intelligence Report: `/hermes` (`+ /hermes-worker`) Helium-Controlled Multi-Provider & Local Dual-GPU Hermes Agent Worker Bridge

- **Spec Target**: `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL`
- **Date**: `2026-12-20`
- **Harness Baseline**: `Terukirdo Protocol v6.0` × `Antigravity CLI v1.6.1` (`23`-slug `Gemini Helium` catalog, `156` baseline tests across `25` suites, branch `20261215a`, `HEAD = f7909a4`)
- **Local Runtime**: `Hermes Agent v1.0.7 (2026.9.24) · stable` (`C:\Users\dl200\AppData\Local\hermes\bin\hermes.exe`, Python `3.14.9`, OpenAI SDK `2.54.0`)
- **Phase 2 Swarm Scouts (`0` narrator/monitor, zero credential files touched, all `killed` post-sweep)**:
  - `rfc-hm` (`gemini-helium-xhigh` — `#54`, `#56`): `Hermes Agent v1.0.7` `gateway_chat.py` / `stream_json.py` / `toolsets.py` wire contract & RFC 9457 / NDJSON standards
  - `cve-hm` (`claude-opus-5-5-high` — `#55`, `#57`): 4-layer `/hermes` slash lock, raw `hermes` & credential read blocking, `--base-url` SSRF defense, `x_search` leak (`T12`), and post-run integrity audit
  - `oss-hm` (`gemini-4-neon-xhigh` — `#58`): `codex_worker.py` / `hermes_guest.py` / `local_worker.py` architecture map, dual Alibaba/OpenAI/Local-GPU provider routing, and `25`-suite `0-diff` & `allowed_modules` AST audit
  - `bench-hm` (`gemini-4-hydrogen-xhigh` — `#59`): `AGENTS.md` / `safety.md` / `terukirdo-roles/SKILL.md` (`24,000` B `body_lstrip` cap) headroom, `20,000`-token budget, and `hermes.exe` / Win11 loopback SYN-retry latency benchmarks

---

## 1. `Hermes Agent v1.0.7` Programmatic Wire Contract & CLI Traps (`rfc-hm` `#54`, `#56`)

### 1.1 Gateway Routing vs Classic CLI Path (`hermes_cli/main.py:1399–1404`)
Passing `--format stream-json`, `--safe-mode`, or `--ignore-user-config` (without `--tui`) routes execution through `launch_gateway_chat(args)` (`hermes_cli/gateway_chat.py:361–428`), which speaks WebSocket RPC to a local finite-run session gateway (`sessions_only=True`). Five critical implementation consequences were proven directly from source:
1. **Forbidden Flags on Gateway Path (`exit 2` Refusal)**: `gateway_chat.py:20–37, 114–124` explicitly **rejects `--no-restore-cwd` and `--run-budget` with `exit 2`** (along with `--image`, `--worktree`/`-w`, `-v`/`--verbose`, `--compact`). Workspace root pinning MUST use **`--in <repo_root>`**, and wall-clock/idle budgets MUST be enforced by `hermes_worker.py`'s parent watchdog + Win32 Job Object.
2. **`--safe-mode` vs `--provider auto` (`gateway_chat.py:129–132`)**: `--safe-mode` (implies `--ignore-user-config` and `--ignore-rules`, strips plugins/MCP, blocks `-s/--skills`) **requires an explicit `-m/--model`** (unless `--resume` is used). Therefore:
   - When an explicit model ID is resolved (e.g., presets `deepseek`, `qwen`, `gpt`, `iq4`, `12g`, `8g`, or explicit `-m <model>`), pass `--safe-mode` (unless `--profile` is explicitly requested, in which case pass `--ignore-rules` so profile provider definitions remain readable!).
   - Wait — note that user-defined providers in `config.yaml` (`providers:`) are skipped if `--ignore-user-config` / `--safe-mode` is set! Passing **`--ignore-rules`** (skips `AGENTS.md`, `SOUL.md`, `.cursorrules`, memory, and preloaded skills while keeping `config.yaml` provider endpoints intact) works uniformly across `auto`, built-in plugins, and user `config.yaml` providers, while `--safe-mode` can be used for `--provider custom` (`127.0.0.1:8899/v1`) where `config.yaml` is unnecessary.
3. **`--query-file -` UTF-8 No-BOM Requirement**: `gateway_chat.py:402–406` reads `sys.stdin.read()` under UTF-8 (`apply_windows_utf8_bootstrap()`) **without** `utf-8-sig` BOM stripping; `hermes_worker.py` must pipe raw UTF-8 bytes without BOM (`empty/whitespace -> exit 2`).
4. **`StreamJsonEmitter` JSONL Schema (`hermes_cli/stream_json.py:37–111`)**:
   - `{"type": "system", "subtype": "init", "model": str, "session_id": str, "timestamp": int}` (emitted before gateway connect)
   - `{"type": "text", "text": str, "timestamp": int}`
   - `{"type": "tool_use", "name": str, "tool_call_id"?: str, "input"?: dict, "timestamp": int}`
   - `{"type": "tool_result", "name": str, "tool_call_id"?: str, "output": str, "duration_ms": int, "is_error": bool, "timestamp": int}`
   - `{"type": "result", "session_id": str, "exit_code": int, "text": str, "tokens": {"input": int, "output": int, "total": int, "cache_read": int, "cache_write": int}, "duration_ms": int, "error"?: str, "replay_gap"?: true, "timestamp": int}`
   - Because `turn_exit_code(..., kanban_worker=False)` collapses quota/rate-limit/auth/model-not-found/max-turns into exit `1`, `hermes_worker.py` must classify `result.error` + `stderr` (`429`/quota/auth/connection -> `exit 2`, `[HERMES_WORKER_UNAVAILABLE]`).
5. **`--resume <session_id>` Policy Lock (`gateway_chat.py:326–350` & `session_policy.py:162–198`)**:
   - Hermes session IDs are non-UUID slugs (e.g., `20260225_143052_a1b2c3`, matching `^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$` without `..`).
   - `check_resume_policy()` permits repeating identical creation flags (`-t`, `--in`, `--provider`, `-m`, `--base-url`, `--reasoning`, `--max-turns`, `--yolo`/`--ignore-rules`/`--safe-mode`) and **exits `2` fail-closed** if any flag differs — preventing a `read-only` `-t ""` call from resuming a `file,terminal` session!

### 1.2 Toolset Registry & `T12` (`x_search` Leak on `-t ""`)
- **`file` toolset**: `read_file`, `write_file`, `patch`, `search_files` (**mutating**; enforces NO workspace containment and does NOT protect `.git/**`, `.agents/**`, or `GEMINI.md`!).
- **`terminal` toolset**: `terminal`, `process_manage`.
- **Forbidden / Recursive Toolsets**: `delegation` (`delegate_task`), `code_execution` (`execute_code`), `browser` (`browser_*`), `cronjob` (`cronjob_manage`), `computer_use`, `skills`, MCP/plugin toolsets.
- **`T12` Zero-Tool Leak (`tools/toolsets.py:935–937`)**: Even with `-t ""`, Hermes injects built-in `x_search` whenever `XAI_API_KEY` or xAI OAuth is present in the environment! Scrubbing `XAI_*` from child env in `read-only`/`review` mode AND aborting via Layer-3 kill-switch on **any** `tool_use` JSONL event during `read-only`/`review` closes `T12` completely.

---

## 2. Multi-Provider + Local Dual-GPU Routing & `0-Diff` Baseline Architecture (`oss-hm` `#58`)

### 2.1 Binary Discovery & Unified Provider/Model Routing (`2-A`)
- **Binary Discovery (`hermes.exe`)**: `--hermes-bin` / `HERMES_BIN` -> `shutil.which("hermes.exe")` / `shutil.which("hermes")` (with repo-root & `.` stripped from search `PATH` to defeat planted `hermes.cmd` `CVE-2024-24576`!) -> `%LOCALAPPDATA%\hermes\bin\hermes.exe` (Windows) / `~/.local/bin/hermes` (POSIX); verify regular file, non-repo path, non-shim extension (reject `.cmd`/`.bat`/`.ps1`/`.com`), Windows PE `MZ` magic, and semver `>= (1, 0, 0)` (`1.0.7` verified live).
- **Provider & Model Preset Routing (Explicit `--provider` / `-m` Always Wins; Zero Silent Model Swap)**:
  1. **Local Dual-GPU `llama-server` (`--provider custom --base-url http://127.0.0.1:8899/v1 --api-key local --safe-mode`)**:
     - `iq4` -> `Qwen3.8-27B-IQ4_XS` (default reasoning `low`)
     - `12g` -> `Offrail-27B-12G` (default reasoning `low`)
     - `8g` -> `Offrail-27B-8G` (default reasoning `low`)
     - Fast pre-launch loopback health check (`GET /health` + `GET /v1/models` with `ProxyHandler({})` and `timeout=0.5s`, no auto-daemon-spawn; returns `exit 2` `503` `[HERMES_WORKER_UNAVAILABLE]` if local `llama-server` is offline or model absent).
  2. **External Hermes Frontier Presets (`0` local VRAM, `--ignore-rules`, default reasoning `medium`)**:
     - `auto` (default when no model/alias given) -> uses Hermes's configured default provider/model.
     - **Alibaba Dual-Plugin Resolution**: `Hermes v1.0.7` ships both `alibaba-token-plan` (`ALIBABA_TOKEN_PLAN_API_KEY`, used by `local_worker.py` for `deepseek-v4.1-flash-1017`, `deepseek-v4.1-flash`, `qwen3.8-flash`, `qwen3.8-max`, `qwen4-max`) and `alibaba-coding-plan` (`ALIBABA_CODING_PLAN_API_KEY` / `DASHSCOPE_API_KEY`, used by `scripts/hermes_guest.py` for `deepseek-v4.1-flash`, `qwen4-max`). Explicit `--provider <name>` always overrides; when `--provider` is omitted on `deepseek` / `qwen*` aliases, detect which Alibaba env/provider is configured or allow clean preset mapping (to be finalized in Phase 3 Conference!).
     - **OpenAI Codex Plugin (`openai-codex`)**: `gpt` / `gpt-sol` / `gpt-6-sol` -> `gpt-6-sol`; `gpt-luna` / `luna` / `gpt-6-luna` -> `gpt-6-luna`.
     - **Pass-Through**: Any `--provider <p> -m <exact_id>` works directly.

### 2.2 Mandatory `0-Diff` & `allowed_modules` AST Purity Constraints (`25` Baseline Suites)
- **AST Purity Invariant (`test_cli_v1520..v161`)**: `6` baseline tests AST-scan `scripts/harness/*.py` against fixed `allowed_modules` sets that do **NOT** include `"hermes_worker"` (and `v1520..v1532` do NOT include `"codex_worker"`). Therefore:
  1. `scripts/harness/hermes_worker.py` MUST import **100% `sys.stdlib_module_names` ONLY** (zero `import codex_worker`, `hermes_guest`, or `hermes_disasm`).
  2. Neither `scripts/harness/validate_harness.py` nor `.agents/hooks/pre_tool_use_policy.py` may `import hermes_worker` (only `tests/harness/test_helium_hermes_worker.py` imports `hermes_worker`).
- **Hard `0-Diff` Locked Files vs `HEAD` (`f7909a4`)**:
  - ALL `25` existing `tests/harness/test_*.py` files (`test_cli_v161_helium_alignment.py` already asserts `discovered_total >= 156` and dynamic `Harness_Tests-{discovered_total}_Passed`!),
  - `.agents/hooks/common.py`, `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks.json` (`11`-tool matcher locked!), `.agents/skills.json` (`{"entries": [{"path": "docs/harness/slash-skills"}]}` 1-level scan automatically discovers `docs/harness/slash-skills/hermes/SKILL.md`!),
  - `scripts/harness/codex_worker.py`, `scripts/harness/sync_harness.py` (`KERNEL_MIRROR_DIRS` + `sync_skills_json` automatically mirror `hermes_worker.py` and `docs/harness/slash-skills/hermes/SKILL.md`!), `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, and all `9` `.agents/skills/terukirdo-roles/personas/*.md`.

---

## 3. 4-Layer Security, Slash-Lock & Sandbox Containment (`cve-hm` `#55`, `#57`)

1. **Layer 1 & 2 (`/hermes` | `/hermes-worker` Fail-Closed Slash Gate in `.agents/hooks/pre_tool_use_policy.py`)**:
   - `HERMES_SLASH_TRIGGER_PATTERN`: matches `/hermes-worker` or `/hermes` on clean token boundaries (rejecting `/hermes.exe`, `/hermes.py`, `scripts/hermes_guest.py`, `https://.../hermes/...`, `/hermesfoo`).
   - **Gate 1 (`check_subagent_invocation`)**: For untagged `Helium Hermes Operator` dispatches (`explicit_role_id is None and implied_role is None` + role matching `hermes operator`/`hermes-operator`/`hermes worker` or prompt referencing `hermes_worker.py` / `sub-skills/hermes-worker.md` / `slash-skills/hermes/SKILL.md`), require BOTH `HERMES_SLASH_TRIGGER_PATTERN` in `Prompt` AND verified user `/hermes` | `/hermes-worker` in `lastUserInput` / `transcript.jsonl` / `rootConversationId`. Canonical `[TERUKIRDO_ROLE: ...]` roles and `UltimateMake` `guest-*` workers remain exempt!
   - **Gate 2 (`run_command` Slash Gate)**: Generalize wrapper/inline command unwrapping (`python`, `-m`, `-c`, `pwsh`, `cmd /c`, `bash -c`, `uv`, `npm exec -c`, direct script) to block `hermes_worker.py` `exec`, `resume`, `review`, and `preflight --live-probe` (plus abbreviated `--li*` / unknown flags under `allow_abbrev=False`) without a verified `/hermes` | `/hermes-worker` trigger, while allowing zero-token local `preflight` and `--help`. **Exact basename match (`hermes_worker.py` / `hermes_worker`) leaves `scripts/hermes_disasm.py` and `scripts/hermes_guest.py` 100% unaffected!**
2. **Layer 2 Raw `hermes` CLI, SSRF & Credential Read Shield (`pre_tool_use_policy.py`)**:
   - Hard-`deny` direct `hermes`, `hermes-agent`, `hermes-acp` verbs (after `.exe/.cmd/.bat/.com/.ps1` & `posix_escape` normalization), `python -m hermes_cli*|agent.legacy_cli|acp_adapter*`, `python .../hermes-agent/(cli|run_agent|batch_runner).py`, and `uvx`/`pipx` `hermes-agent` across all roles EXCEPT `--version`/`-V`/`--help`/`-h`.
   - Hard-`deny` shell secret-read commands (`cat`, `type`, `Get-Content`, `gc`, `more`, `head`, `tail`, `Select-String`, `sls`, `grep`, `rg`, `findstr`, `Copy-Item`, `certutil`) targeting `.hermes/.env`, `hermes/**/.env`, `hermes/config.yaml`, `hermes/auth.json`, or `hermes_secret_port` (overriding search-verb exemptions!).
   - Add `HERMES_HOME` (and `HERMES_CONFIG*`) to `EXEC_HIJACK_ENV_NAMES` / `EXEC_HIJACK_ENV_PREFIXES` (`deny` in `READ_ONLY_ROLES`, `force_ask` in write roles).
   - Restrict `READ_ONLY_ROLES` on `hermes_worker.py` strictly to `preflight`, `review`, `--help`, and `exec`/`resume` with explicit `--sandbox read-only` (forbidding `workspace-write`, `--allowed-file`, or non-empty `-t`).
   - *(Note on `check_file_write`: remember `v1.6.0` non-interactive `60s` subagent timeout — Phase 3 must verify whether `check_file_write` should avoid `force_ask` on `hermes_worker.py` during implementation while `hermes_worker.py` protects itself + `hermes_disasm.py` + `hermes_guest.py` inside `PERMANENT_PROTECTED_FILES`/`DIRS`!)*
3. **Layer 3 (`hermes_worker.py` Process, SSRF, Toolset & Post-Run SHA-256 Integrity Audit)**:
   - **Loopback-Only `--base-url` SSRF Guard (`CWE-918`)**: Parse via `urllib.parse` + `ipaddress`; allow ONLY literal IPv4/IPv6 loopback `http://127.0.0.1:<port>/...` or `http://[::1]:<port>/...` (no `localhost` DNS rebinding, no `169.254.169.254` metadata, no userinfo `@`, no redirects).
   - **Toolset & Kill-Switch**: `read-only` / `review` forces `-t ""` + scrubs `XAI_*` + kills child Job Object immediately (`exit 4`, `403`) if ANY `tool_use` event appears! `workspace-write` requires `--allowed-file`, uses `-t "file,terminal" --yolo --in <repo_root>`, and kills immediately if any `tool_use` outside `{read_file, write_file, patch, search_files, terminal, process_manage}` appears.
   - **Unconditional Post-Run Audit (`exit 4` overrides timeout `exit 3`)**: Hashes `.git/**` (`config`, `config.worktree`, `hooks/**`, `info/**`), `PERMANENT_PROTECTED_DIRS` (`.agents`, `scripts/harness`) + `PERMANENT_PROTECTED_FILES` (`AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.0.md`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`) FIRST before invoking safe `git`, then audits `HEAD`/refs/`ls-files -s/-v -z`/`status -z`, NTFS reparse points (`0x400`), hardlinks (`st_nlink > 1`), and `--allowed-file` scope!

---

## 4. Byte Budgets, `24,000` B `SKILL.md` Cap & Latency Benchmarks (`bench-hm` `#59`)

1. **SSOT & `SKILL.md` Byte Headroom**:
   - `AGENTS.md`: `18,739 / 19,200` B (`461` B free; `## Final Control` @ `12,401` B, `APPROVED FOR COMMIT ONLY` @ `12,815` B `< 14,000` B) -> adding `, /hermes` (`+9` B) + a `~250` B `/hermes` bullet leaves `~200` B headroom without compacting `AGENTS.md`!
   - `.agents/rules/safety.md`: `16,693 / 21,500` B (`4,807` B free) -> ample headroom for `/hermes` safety rules.
   - **CRITICAL `terukirdo-roles/SKILL.md` Cap**: Currently `23,794` B (`body_lstrip` = `22,957 / 24,000` B; empirically proven `agy 1.6.1 plugin validate --strict` fails with `rc=1` at `24,001` B `body_lstrip`!). Compacting duplicate Layer A/C repetition in `L086`/`L088` frees **`~2,144` B** (`0` of `29` pinned tokens/links lost), giving `> 3,100` B headroom for the `/hermes` section and `[hermes-worker.md](./sub-skills/hermes-worker.md)` link!
   - **`20,000`-Token Customization Budget**: Adding `docs/harness/slash-skills/hermes/SKILL.md` with a compact `<= 420` B frontmatter (`codex/SKILL.md` FM is `389` B) adds only `~105–120` tokens (`+0.6%`).
2. **Live Latency Measurements (`Python 3.14.6`, Win11)**:
   - `hermes.exe --version` (`N=10`): Cold `1,330.8` ms, Warm P50 `1,287.2` ms, P95 `1,525.2` ms -> `preflight` subprocess timeout must be `>= 15s`.
   - Loopback `http://127.0.0.1:8899/v1/models` when local `llama-server` is offline: `timeout=3.0s` stalls **`2,037.6` ms** on Win11 TCP SYN retries, whereas `timeout=0.4–0.5s` + `ProxyHandler({})` returns cleanly in **`~410–510` ms**!
   - `pre_tool_use_policy.py` subprocess P50 = `159.2` ms (Write) / `166.4` ms (RO), well below `500` ms SLA.

---

## 5. Verified Primary References (`24` HTTP 200 `https://` Citations)

1. `https://datatracker.ietf.org/doc/rfc9457/` — IETF RFC 9457: Problem Details for HTTP APIs
2. `https://www.rfc-editor.org/rfc/rfc9457.html` — RFC 9457 Canonical Specification
3. `https://jsonlines.org/` — JSON Lines (UTF-8 No-BOM Newline-Delimited JSON) Specification
4. `https://github.com/ndjson/ndjson-spec` — NDJSON Streaming Specification
5. `https://github.com/NousResearch/hermes-agent` — Official NousResearch `hermes-agent` Repository
6. `https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md` — `llama.cpp` `llama-server` HTTP API (`/health`, `/v1/models`, `/v1/chat/completions`)
7. `https://developers.openai.com/api/docs/guides/streaming-responses` — OpenAI Streaming Responses Specification
8. `https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects` — Win32 Job Objects Architecture
9. `https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-createjobobjectw` — Win32 `CreateJobObjectW` API
10. `https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject` — Win32 `AssignProcessToJobObject` API
11. `https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information` — `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`
12. `https://docs.python.org/3/library/subprocess.html` — Python `subprocess` Standard Library Documentation
13. `https://docs.python.org/3/library/ctypes.html` — Python `ctypes` Foreign Function Library Documentation
14. `https://docs.python.org/3/library/urllib.request.html` — Python `urllib.request` (`ProxyHandler`, `urlopen` Timeouts)
15. `https://git-scm.com/docs/git-ls-files` — Git `git-ls-files` (`-s`, `-v`, `-z`) Index Inspection
16. `https://blog.rust-lang.org/2024/04/09/cve-2024-24576.html` — `CVE-2024-24576` Windows Batch/Shim Command Injection Advisory
17. `https://nvd.nist.gov/vuln/detail/CVE-2024-24576` — NVD `CVE-2024-24576`
18. `https://nvd.nist.gov/vuln/detail/CVE-2024-32002` — NVD `CVE-2024-32002` Git Case-Insensitive Symlink/Submodule Hook RCE
19. `https://nvd.nist.gov/vuln/detail/CVE-2025-48384` — NVD `CVE-2025-48384` Git Control-Character Path Hook Injection
20. `https://cwe.mitre.org/data/definitions/918.html` — MITRE CWE-918: Server-Side Request Forgery (SSRF)
21. `https://cwe.mitre.org/data/definitions/78.html` — MITRE CWE-78: OS Command Injection
22. `https://cwe.mitre.org/data/definitions/59.html` — MITRE CWE-59: Improper Link Resolution Before File Access
23. `https://cwe.mitre.org/data/definitions/200.html` — MITRE CWE-200: Exposure of Sensitive Information
24. `https://cwe.mitre.org/data/definitions/426.html` — MITRE CWE-426: Untrusted Search Path
