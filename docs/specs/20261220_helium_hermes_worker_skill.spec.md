# SPEC-20261220-HELIUM-HERMES-WORKER-SKILL: `/hermes` (`+ /hermes-worker`) Helium-Controlled Multi-Provider & Local Dual-GPU Hermes Agent Worker Bridge (`scripts/harness/hermes_worker.py` & `docs/harness/slash-skills/hermes/SKILL.md`)

- **SPEC ID**: `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL`
- **Status**: `LOCKED (Master Confirmed Phase 1: 1-A, 2-A, 3-A, 4-A, 5-A, Mode 2 — Pending Phase 5 Implementation Approval)`
- **Baseline**: `Terukirdo Protocol v6.0 + Antigravity CLI v1.6.1 23-Slug Gemini Helium Baseline (HEAD = f7909a4 / Hermes Agent v1.0.7 [2026.9.24] · Python 3.14)`
- **Date**: `2026-12-20`
- **Target Branch**: `20261215a`
- **Research Bundle**: `docs/research/20261220_helium_hermes_worker_skill.md`
- **Risk Classification**: `Tier 3` (Introduces external multi-provider & local-GPU subprocess bridge `scripts/harness/hermes_worker.py`, extends `.agents/hooks/pre_tool_use_policy.py` Layer-2 slash/CLI/secret/env guardrails, updates `.agents/rules/safety.md`, `scripts/harness/validate_harness.py`, `.agents/skills/terukirdo-roles/SKILL.md`, and `AGENTS.md`)

---

## 1. Problem Definition

Following the completion of `/codex` (`SPEC-20261219-HELIUM-CODEX-WORKER-SKILL`) and the `Antigravity CLI v1.6.1` `Gemini Helium` alignment (`SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT`, `156/156` passing harness tests at `HEAD = f7909a4`), Master requested a twin slash-command-only worker bridge: **Terukirdo must command `Hermes Agent v1.0.7` (`hermes.exe`) across both external frontier providers (DeepSeek, Qwen, GPT-6) and local dual-GPU `llama-server` models (`Qwen3.8-27B-IQ4_XS`, `Offrail-27B-12G`, `Offrail-27B-8G`) as a disciplined limb via an explicit `/hermes` (`+ /hermes-worker`) slash skill driven by a Zero-Tax `TypeName="self"` `Helium Hermes Operator`.**

Source inspection of `Hermes Agent v1.0.7` (`C:\Users\dl200\AppData\Local\hermes\hermes-agent\hermes_cli\*`) and Phase 2/3 multi-model audits identified seven concrete technical and security gaps that must be solved deterministically:

1. **Gap 1 (`Hermes Agent v1.0.7` Gateway CLI Wire Traps & Resume Policy Locks)**:
   - Passing `--format stream-json`, `--safe-mode`, or `--ignore-user-config` routes `hermes chat` through `hermes_cli/gateway_chat.py`, which **rejects `--no-restore-cwd` and `--run-budget` with exit code `2`** (along with `--image`, `-w`/`--worktree`, `-v`, `--compact`). In addition, `--safe-mode` **rejects omitted `-m/--model` with exit code `2`** (`gateway_chat.py:129-132`) and skips user-defined `providers:` in `config.yaml`, `--query-file -` calls `sys.stdin.read()` under UTF-8 without BOM stripping (`empty -> exit 2`), `turn_exit_code()` collapses `429`/quota/auth/network failures into exit code `1`, and `check_resume_policy()` (`gateway_chat.py:326-350`) freezes every creation flag (including launch-only `--api-key`, `-t`, `--in`, `--provider`, `-m`, `--base-url`, `--reasoning`, `--max-turns`, and `--safe-mode`/`--ignore-rules`/`--yolo`) on non-UUID session slugs (`20260225_143052_a1b2c3`), failing with exit code `2` if any flag drifts on `--resume`.
2. **Gap 2 (Fragmented Hermes Bridges & Unblocked Raw `hermes` CLI / Secret Exposure)**:
   - Existing `scripts/hermes_disasm.py` (reverse-engineering sanitizer) and `scripts/hermes_guest.py` (`UltimateMake` 8-Seat read-only guest bridge) do not provide general `/hermes` multi-round implementation, structured 4-element diff review, or unified cloud + local dual-GPU routing (`local-llm-worker` is globally locked behind `POST-ULTIMATE-MAKE ONLY`). Meanwhile, `.agents/hooks/pre_tool_use_policy.py` has no Layer-2 block against direct `hermes chat --yolo` execution, `HERMES_TUI_GATEWAY_URL` remote WebSocket hijacking (`gateway_client.py:383-393`), `HERMES_YOLO_MODE=1` env escalation (`gateway_chat.py:44-45`), or shell commands (`Get-Content`, `type`, `Select-String`, `rg`) reading `~/.hermes/.env` and `auth.json`.
3. **Gap 3 (Uncontained `file` Toolset, `T12` `x_search` Zero-Tool Leak & Python 3.14 `--base-url` SSRF)**:
   - Hermes's `file` toolset (`read_file`, `write_file`, `patch`, `search_files`) enforces **zero workspace containment** and does not protect `.git/**` (`CVE-2024-32002`, `CVE-2025-48384`), `.agents/**`, `AGENTS.md`, `GEMINI.md`, or `scripts/harness/**`. Even with `-t ""`, `tools/toolsets.py:935-937` injects built-in `x_search` if xAI credentials exist (`T12`), while `--list-tools` is absent from `hermes_cli/_parser.py`. Furthermore, on Python 3.14, `ipaddress.ip_address("::ffff:127.0.0.1").is_loopback` evaluates to `True`, requiring strict literal loopback validation on `--base-url` (`CWE-918`) and fast `0.5s` offline probing to avoid Windows 11 `2,037` ms TCP SYN retry stalls.
4. **Gap 4 (Gateway `CREATE_BREAKAWAY_FROM_JOB` Daemon Escape & Late-Write TOCTOU)**:
   - `gateway_chat.py:424` detaches on `SIGINT`/`CTRL_BREAK` (`"Detached; accepted work continues at the gateway"`), and `gateway.py:1027-1061` attempts `CREATE_BREAKAWAY_FROM_JOB` when auto-starting a session gateway, falling back to in-job execution only when the parent Win32 Job Object omits `JOB_OBJECT_LIMIT_BREAKAWAY_OK` (`0x800`) and `JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK` (`0x1000`).
5. **Gap 5 (`agy 1.6.1` `24,000` B `SKILL.md` Ceiling & `6`-Suite AST/`0-Diff` Baseline Gates)**:
   - `.agents/skills/terukirdo-roles/SKILL.md` is at `23,794` B (`body_lstrip = 22,957 / 24,000` B; `agy 1.6.1 plugin validate --strict` fails at `24,001` B), `AGENTS.md` is at `18,739 / 19,200` B (`461` B headroom), `6` baseline suites (`test_cli_v1520..v161`) AST-audit `scripts/harness/*.py` against fixed `allowed_modules` sets excluding `"hermes_worker"`, and all `25` existing test suites plus `.agents/hooks.json`, `.agents/skills.json`, `.agents/hooks/common.py`, `scripts/harness/sync_harness.py`, `scripts/harness/codex_worker.py`, `scripts/hermes_disasm.py`, and `scripts/hermes_guest.py` must remain at **`0-diff` vs `HEAD` (`f7909a4`)**.

---

## 2. Research & Global Benchmark

Full primary-source evidence (`24` verified HTTP 200 `https://` citations, `Hermes Agent v1.0.7` source line audits, CVE/CWE mappings, and Windows 11 latency measurements) is archived in `docs/research/20261220_helium_hermes_worker_skill.md`.

1. **`Hermes Agent v1.0.7` Source & Wire Verification (`hermes_cli/_parser.py`, `gateway_chat.py`, `stream_json.py`, `toolsets.py`)**:
   - Verified `StreamJsonEmitter` 5-event NDJSON contract (`system`/`init`, `text`, `tool_use`, `tool_result`, `result`), confirmed `gateway_chat.py:403` blocks on `sys.stdin.read()` (`--query-file -`) **before** `connect_gateway()` (enabling race-free Win32 Job Object attachment prior to gateway daemon spawn), and confirmed `_parser.py` does not expose `--list-tools`, making Layer-3 `StreamJsonEmitter` `tool_use` interception + `XAI_*` env scrubbing + isolated local scratch `HERMES_HOME` the authoritative `T12` defense.
2. **Security & Containment Standards (`RFC 9457`, `CVE-2024-24576`, `CVE-2024-32002`, `CVE-2025-48384`, `CWE-918`, `CWE-426`)**:
   - Verified IETF RFC 9457 Problem Details error serialization, repo-stripped `PATH` + Windows PE `MZ` native `.exe` verification against planted `hermes.cmd` shims (`CVE-2024-24576` / `CWE-426`), Python 3.14 literal `{"127.0.0.1", "::1"}` loopback validation (`CWE-918`), and non-breakaway Win32 Job Object (`0x2000 | 0x400`) + post-kill `0.5s` quiescence double SHA-256 re-audit.
3. **Latency & Customization Budget Benchmarks (`Antigravity CLI v1.6.1`, `Python 3.14.6`, Win11)**:
   - Measured `hermes.exe --version` at `1,287.2` ms P50 (`1,525.2` ms P95 -> `preflight` budget `20s`), offline loopback `127.0.0.1:8899` fast-fail at `~450` ms with `timeout=0.5s` + `ProxyHandler({})` (vs `2,037.6` ms at `3.0s`), `docs/harness/slash-skills/hermes/SKILL.md` frontmatter cost at `~110` tokens (`+0.55%` of the `20,000`-token budget), and `> 2,100` B lossless deduplication savings in `.agents/skills/terukirdo-roles/SKILL.md`.

---

## 3. Architecture & Conference Decisions

### 3.1 Master's Confirmed Phase 1 Decisions (`확정 결정:`)

- **확정 결정 1-A (Strict `/hermes` | `/hermes-worker` Slash-Command-Only Trigger + 2-Tier `TypeName="self"` `Helium Hermes Operator`)**: Exclusively when Master enters an explicit **`/hermes`** (primary slash command) or **`/hermes-worker`** (alias) directive, `Terukirdo` dispatches an untagged `invoke_subagent(TypeName="self", Model="inherit"|"flash", Role="Helium Hermes Operator", Prompt="/hermes ...\n...")` controller (`Model="inherit"` on `Gemini Helium` sessions; `Model="flash"` on `Gemini 4 Carbon`/`Neon`/`Orchestrator`/`Hydrogen` or `Claude 5.5` sessions) and reuses its `conversationId` via `send_message` across up to `3` rework rounds (`0` `/ultimate-make` prerequisite). Conversational activation without `/hermes` or `/hermes-worker` is physically denied by `.agents/hooks/pre_tool_use_policy.py`.
- **확정 결정 2-A (Unified Multi-Provider Frontier + Local Dual-GPU Routing, Zero Silent Model Swap)**: Route `auto`, external cloud presets (`deepseek`, `deepseek-1017`, `qwen`, `qwen4-max`, `qwen3.8-max`, `qwen3.8-flash`, `gpt`, `gpt-6-sol`, `luna`, `gpt-6-luna`, plus arbitrary `--provider <p> -m <m>`), and zero-cloud-quota local dual-GPU `llama-server` presets (`iq4` -> `Qwen3.8-27B-IQ4_XS`, `12g` -> `Offrail-27B-12G`, `8g` -> `Offrail-27B-8G` on `http://127.0.0.1:8899/v1`) through `scripts/harness/hermes_worker.py` (`preflight | exec | resume | review`). Explicit `--provider` / `-m` always wins; unavailable targets fail closed with `exit_code = 2` (`status = 503`, `[HERMES_WORKER_UNAVAILABLE: <cause>]`) and never swap models silently.
- **확정 결정 3-A (`<= 16,384` B 7-Bit ASCII RFC 9457 JSON Envelope, UTF-8 No-BOM Stdin & Non-Breakaway Job Object)**: Pipe prompts via `--query-file -` (UTF-8 without BOM), parse `-Q --format stream-json --source tool`, contain process trees inside a non-breakaway Win32 Job Object (`0x2000 | 0x400`), and emit deterministic exit codes `0..4` with `<= 16,384` B 7-bit ASCII JSON envelopes.
- **확정 결정 4-A (Out-of-Repo Atomic Session Store + `0-Diff` Coexistence with `hermes_disasm.py` & `hermes_guest.py`)**: Persist repo-scoped session records outside the repository and outside child `TEMP` (`%LOCALAPPDATA%\terukirdo\hermes_worker\sessions` on Windows; `$XDG_STATE_HOME/terukirdo/hermes_worker/sessions` or `~/.local/state/terukirdo/hermes_worker/sessions` on POSIX; overridable via `--store-dir`) with `O_CREAT | O_EXCL` locks (`max 3` rounds), keeping `scripts/hermes_disasm.py` and `scripts/hermes_guest.py` at `0-diff`.
- **확정 결정 5-A (4-Layer `/hermes` Slash Lock, Raw `hermes` & Secret-Read Block, Zero-Tool `-t ""` Isolation, Loopback SSRF Guard & Pre/Post SHA-256 Audit)**: Enforce Layer-2 slash/CLI/secret/env locks in `pre_tool_use_policy.py` and Layer-3 literal-loopback `--base-url` checks, zero-tool `tool_use` kill-switches, and unconditional pre/post SHA-256 + VCS + reparse/hardlink + `--allowed-file` audits in `hermes_worker.py`.

### 3.2 Phase 3 Multi-Model Swarm Roundtable Consensus ADRs (`#65`–`#76`, `5/5` Unanimous Convergence, `0` Active Workers Verified Before Phase 4)

1. **ADR-01: `0-Diff` Slash-Skill Discovery & 100% Stdlib AST-Pure `KERNEL_MIRROR_DIRS` Topology**:
   - Place `scripts/harness/hermes_worker.py` inside `KERNEL_MIRROR_DIRS["scripts/harness"]` importing **exclusively `sys.stdlib_module_names`** (`0` cross-imports of `codex_worker`, `hermes_guest`, or `hermes_disasm`), and never `import hermes_worker` inside `validate_harness.py` or `pre_tool_use_policy.py` so all `6` `allowed_modules` AST baseline tests (`test_cli_v1520..v161`) pass with `0-diff`.
   - Place `docs/harness/slash-skills/hermes/SKILL.md` (`name: hermes`, frontmatter `<= 450` B), automatically discovered via the existing `.agents/skills.json` `"docs/harness/slash-skills"` 1-level scan (`0-diff` on `.agents/skills.json`, `.agents/hooks.json`, and `scripts/harness/sync_harness.py`; `.agents/skills/` stays at exact `20` top-level folders).
   - Place `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`, `.agents/schemas/hermes_worker_envelope.schema.json`, and `.agents/schemas/hermes_review_verdict.schema.json`, all automatically mirrored by `sync_harness.py`.
2. **ADR-02: `Hermes v1.0.7` Gateway Flag Contract, Dual-Alibaba/Codex/Local Preset Resolution & Schema-Validated Review**:
   - Enforce `_HermesArgumentParser(allow_abbrev=False)` on the root parser and all subparsers (`preflight`, `exec`, `resume`, `review`).
   - Never pass `--no-restore-cwd` or `--run-budget` to `hermes chat`; pass `--in <repo_root>`, `-Q`, `--format stream-json`, `--source tool`, `--query-file -`, and `--max-turns <N>`.
   - For local dual-GPU presets (`iq4` -> `Qwen3.8-27B-IQ4_XS`, `12g` -> `Offrail-27B-12G`, `8g` -> `Offrail-27B-8G`, or explicit `--provider custom`), probe `GET <origin>/health` and `GET <base_url>/models` (`ProxyHandler({})`, no redirects, `timeout=0.5s`), pass `--safe-mode --provider custom --base-url <loopback_url> --api-key local` (`default_reasoning="low"`), and pin an isolated scratch `HERMES_HOME` (`<store_parent>/homes/<scope_hash>`, `0` credential files copied).
   - For `auto` and external cloud presets (`deepseek`, `deepseek-1017`, `qwen`/`qwen4-max`, `qwen3.8-max`, `qwen3.8-flash`, `gpt`/`gpt-6-sol`, `luna`/`gpt-6-luna`, or explicit `--provider <p> -m <m>`), pass `--ignore-rules` (`default_reasoning="medium"`). When `--provider` is omitted on `deepseek` or `qwen`/`qwen4-max`, select `alibaba-token-plan` if `ALIBABA_TOKEN_PLAN_API_KEY` is present in `os.environ` while `ALIBABA_CODING_PLAN_API_KEY` and `DASHSCOPE_API_KEY` are absent, otherwise default to `alibaba-coding-plan` (without ever opening `.hermes/.env` or `auth.json`).
   - On `resume --session <slug>`, replay the exact frozen creation policy persisted in `<session_hash>.json` (including `--api-key local` for `custom` endpoints) so `gateway_chat.check_resume_policy()` succeeds deterministically while rejecting `cwd` drift, sandbox/toolset escalation, `round_count >= 3`, or idle TTL `>= 1800s` with `exit_code = 4` (`status = 409`).
   - On `review` (`--uncommitted | --base <ref> | --commit <sha>`), compute the bounded diff (`<= 96 KiB`) inside `hermes_worker.py` using safe read-only `git`, embed the schema contract from `.agents/schemas/hermes_review_verdict.schema.json`, run zero-tool `-t ""` inference, and deterministically parse/validate `structured_output` (`verdict`, 4-element `findings[]`, `summary`; malformed schema output returns `exit_code = 4`, `status = 422`).
3. **ADR-03: Layer-2 `PreToolUse` `/hermes` Fail-Closed Slash Gate, Raw `hermes` & Secret-Read Shield, and `HERMES_` Env Guard**:
   - In `.agents/hooks/pre_tool_use_policy.py` (`0` direct `respond_json` calls):
     1. Gate untagged `Helium Hermes Operator` `invoke_subagent` calls and `run_command` `hermes_worker.py` (`exec`, `resume`, `review`, `preflight --live-probe`, `--li*`, unknown options) behind verified `HERMES_SLASH_TRIGGER_PATTERN` (`/hermes` | `/hermes-worker`) in `lastUserInput` / `transcript.jsonl` / `rootConversationId` (allowing only `--help`/`-h` and local-option-allowlisted `preflight` without slash; exact basename matching leaves `scripts/hermes_disasm.py` and `scripts/hermes_guest.py` untouched; canonical `[TERUKIRDO_ROLE: ...]` roles and `UltimateMake` `guest-*` workers remain exempt).
     2. Block direct `hermes`, `hermes-agent`, and `hermes-acp` CLI verbs (across `.exe/.cmd/.bat/.com/.ps1`, `posix_escape`, `python -m hermes_cli*|agent.legacy_cli|acp_adapter*`, `hermes-agent/(cli|run_agent|batch_runner).py`, and `uvx`/`pipx` `hermes-agent`) unless all arguments belong to `{"--version", "-V", "-v", "--help", "-h"}`.
     3. Block shell read/search/copy verbs (`cat`, `type`, `Get-Content`, `gc`, `more`, `head`, `tail`, `Select-String`, `sls`, `grep`, `rg`, `findstr`, `Copy-Item`, `cp`, `certutil`) targeting `.hermes/.env`, `hermes/**/.env`, `hermes/**/auth.json`, `hermes/**/config.yaml`, or `hermes_secret_port` across all roles.
     4. Append `"HERMES_"` to `EXEC_HIJACK_ENV_PREFIXES` (`deny` in `READ_ONLY_ROLES`, `force_ask` in write roles; zero `check_file_write` `force_ask` on `hermes_worker.py` to avoid `v1.6.0` `60s` subagent permission timeouts), block forbidden toolset/SSRF flags on `hermes_worker.py` at Layer 2, and restrict `READ_ONLY_ROLES` on `hermes_worker.py` to `preflight`, `review`, `--help`, and explicit `--sandbox read-only` `exec`/`resume`.
4. **ADR-04: Non-Breakaway Win32 Job Object (`P1-A`), `T12` Zero-Tool Kill-Switch (`P1-B`), Python 3.14 Loopback Guard & Post-Kill Quiescence Double Audit**:
   - Validate `--base-url` strictly as `scheme == "http"`, exact host literal in `{"127.0.0.1", "::1"}`, explicit integer port `1..65535`, no userinfo `@`, no `\`, `%`, whitespace, query, or fragment (defeating Python 3.14 `::ffff:127.0.0.1` `.is_loopback` quirks and DNS rebinding).
   - Scrub `HERMES_*` (preventing `HERMES_TUI_GATEWAY_URL` and `HERMES_YOLO_MODE` leaks), `ANTIGRAVITY_*`, `GITHUB_TOKEN`, `GH_TOKEN`, `AWS_SECRET_ACCESS_KEY`, `GOOGLE_API_KEY`, and (in `read-only`/`review`) `XAI_*` from child `env`.
   - Attach Win32 Job Object with `0x2000 | 0x400` (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION`, omitting `0x800`/`0x1000` `BREAKAWAY_OK`) **before** writing UTF-8 no-BOM prompt bytes to `proc.stdin`.
   - Kill immediately (`exit_code = 4`, `status = 403`) if ANY `tool_use` event (or oversized-line `"tool_use"` token) appears in `read-only`/`review` mode (`T12` closure), or if any tool outside `{"read_file", "write_file", "patch", "search_files", "terminal", "process_manage"}` appears in `workspace-write` mode.
   - Run unconditional `finally` post-audit (with a `0.5s` quiescence pause + double SHA-256 re-verification after any timeout/kill-switch termination so `exit 4` integrity violations always override `exit 3`): Step 1 `.git/**` + `PERMANENT_PROTECTED_*` (including `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `scripts/harness/**`, `.agents/**` excl. `state`, `AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.0.md`, `MEMORY.md`, and unallowed `tests/**`), Step 2 safe-`git` `HEAD`/refs/stash/`ls-files -s -z`/`ls-files -v -z`, Step 3 `status -z --ignored=matching`, pre-dirty SHA-256s, `os.lstat` reparse (`0x400`)/symlink/hardlink (`st_nlink > 1`), and `--allowed-file` membership.
5. **ADR-05: Lossless `terukirdo-roles/SKILL.md` Compaction (`< 24,000` B `body_lstrip`) & SSOT Byte Budgets**:
   - Compact duplicate prose in `.agents/skills/terukirdo-roles/SKILL.md` (`L086`/`L088`) while preserving 100% of pinned tokens/links so `body_lstrip` stays `< 23,500` B (`< 24,000` B `agy 1.6.1 plugin validate --strict` cap) after adding Section 8 (`Helium Hermes Operator`). Keep `AGENTS.md <= 19,200` B (anchors `< 14,000` B) and `.agents/rules/safety.md <= 21,500` B.

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (`18` Disjoint Files Across `3` Execution Cards + `2` Phase 4 Planning Artifacts)

- **Card 1 (`CARD-HERMES-01` — Tier 3 Core `hermes_worker.py` Bridge, Schemas, `PreToolUse` Guard & Static Validator, `6` Files)**:
  - `scripts/harness/hermes_worker.py` (new 100% Python stdlib CLI bridge, zero non-stdlib imports)
  - `.agents/schemas/hermes_worker_envelope.schema.json` (new RFC 9457 / success envelope schema)
  - `.agents/schemas/hermes_review_verdict.schema.json` (new strict 4-element review verdict schema)
  - `.agents/hooks/pre_tool_use_policy.py` (`0` direct `respond_json` calls; `/hermes` slash gate + raw `hermes` CLI block + `.hermes/.env` shell-read block + `"HERMES_"` hijack prefix + `READ_ONLY_ROLES` guard)
  - `.agents/rules/safety.md` (`<= 21,500` UTF-8 bytes, no BOM)
  - `scripts/harness/validate_harness.py` (`strict=True` checks for `scripts/harness/hermes_worker.py`, `sub-skills/hermes-worker.md`, and `docs/harness/slash-skills/hermes/SKILL.md` symlink/junction containment & slash trigger)
- **Card 2 (`CARD-HERMES-02` — Tier 2 `/hermes` Slash Skill, Sub-Skill Manual, `< 24,000` B `terukirdo-roles/SKILL.md` Compaction, SSOT & Skill Index, `7` Files)**:
  - `docs/harness/slash-skills/hermes/SKILL.md` (new `/hermes` | `/hermes-worker` native CLI slash skill, frontmatter `<= 450` B)
  - `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md` (new `Helium Hermes Operator` workflow manual)
  - `.agents/skills/terukirdo-roles/SKILL.md` (`body_lstrip < 24,000` B, lossless `L086`/`L088` deduplication + Section 8 `Helium Hermes Operator`)
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json` (`20` indexed `.agents/skills/*` entries rebuilt via `skill_indexer.py --build`)
  - `AGENTS.md` (`<= 19,200` UTF-8 bytes, no BOM, zero `<!--`, anchors `< 14,000` B, verbatim `v1.5.29` Digest heading)
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
- **Card 3 (`CARD-HERMES-03` — Tier 2 Canonical Regression Suite `test_helium_hermes_worker.py`, `README.md` `166` Badge, Protocol Sync & Operational Ledgers, `5` Files)**:
  - `tests/harness/test_helium_hermes_worker.py` (new `10`-test deterministic regression suite -> `156 + 10 = 166` total harness tests)
  - `Terukirdo_Protocol_v6.0.md` (`/hermes` `Helium Hermes Operator` & `hermes_worker.py` synchronization)
  - `README.md` (`Harness_Tests-166_Passed` + `/hermes` `Helium Hermes Operator` documentation)
  - `MEMORY.md`
  - `docs/handoff/current-state.md`
- **Phase 4 Planning & Trajectory Artifacts**:
  - `docs/research/20261220_helium_hermes_worker_skill.md`
  - `docs/specs/20261220_helium_hermes_worker_skill.spec.md`
  - `docs/Terukirdo_Trajectory.txt`

### 4.2 Out-of-Scope & Strictly Protected `0-Diff` Baseline Files

- Auto-launching or managing `llama-server.exe` GPU processes, interactive `hermes --tui` sessions, remote WebSocket gateways, MCP/browser/delegation toolsets inside `hermes_worker.py`, and third-party PyPI packages.
- All `25` existing test files in `tests/harness/` (`156` tests), `.agents/hooks/common.py`, `.agents/hooks/post_tool_use_review.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks.json`, `.agents/skills.json`, `scripts/harness/codex_worker.py`, `scripts/harness/sync_harness.py`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, and all `9` `.agents/skills/terukirdo-roles/personas/*.md` -> strictly **`0-diff` vs `HEAD` (`f7909a4`)** (pre-existing unstaged `.terkirdo_pre_cache.md` left untouched and unstaged).

---

## 5. Data & Deterministic State Machine

### 5.1 Deterministic Execution State Machine (`scripts/harness/hermes_worker.py`)

| Current State | Trigger / Guard Condition | Action Performed | Next State | Exit Code / HTTP-Semantic `status` |
| --- | --- | --- | --- | --- |
| `INIT` | CLI entry (`preflight`, `exec`, `resume`, `review`) | Parse `_HermesArgumentParser(allow_abbrev=False)`; canonicalize `--cwd`; reject gateway-unsupported/forbidden flags (`--no-restore-cwd`, `--run-budget` forwarded flag, `--tui`, `--worktree`, `-w`, `-s/--skills`, forbidden toolsets, non-loopback `--base-url`); enforce `workspace-write` requires `>= 1` repo-relative `--allowed-file`; validate `--output-schema` JSON; resolve preset/provider/model (`auto`, cloud frontier, or local `iq4\|12g\|8g`); load non-empty UTF-8 no-BOM prompt (or compute bounded `git diff` on `review`) | `PREFLIGHT_PROBE` or `TERMINATED_BAD_ARGS` or `TERMINATED_POLICY` | `0` (continue) / `1` (`400` bad CLI args or empty prompt) / `4` (`403` forbidden flag/SSRF or `422` invalid schema) |
| `PREFLIGHT_PROBE` | Validated CLI config | Discover native `hermes` binary (`--hermes-bin`/`HERMES_BIN` -> repo-stripped `PATH` `which` -> `%LOCALAPPDATA%\hermes\bin\hermes.exe` / `~/.local/bin/hermes`); reject `.cmd`/`.bat`/`.ps1`/`.com`, repo-internal paths, or missing PE `MZ` header on Windows; run `[exe, "--version"]` (`20s` wall / `15s` idle, scrubbed env) & verify `semver >= (1, 0, 0)`; if `--provider custom` (or `preflight --check-local`), probe `GET /health` + `GET <base_url>/models` (`ProxyHandler({})`, `timeout=0.5s`) | `COMPLETED_OK` (if `preflight` without `--live-probe`) or `SESSION_LOCK` or `TERMINATED_UNAVAILABLE` or `TERMINATED_TIMEOUT` | `0` (`200`) / `2` (`503` `[HERMES_WORKER_UNAVAILABLE]` missing binary, `<1.0.0`, or offline `llama-server`/missing model) / `3` (`504`/`408` probe timeout) |
| `SESSION_LOCK` | `exec`, `resume`, `review`, or `preflight --live-probe` | Acquire repo-level `O_CREAT\|O_EXCL` writer lock on `workspace-write`; if `--session <slug>` or `resume`, acquire per-session `.lock` in `%LOCALAPPDATA%\terukirdo\hermes_worker\sessions` (or `--store-dir`); on `resume`, verify matching `cwd`, matching frozen policy (`provider`, `model`, `base_url`, `sandbox`, `toolsets`, `isolation_mode`), `round_count < 3`, and idle age `< 1800s` | `SNAPSHOT_PRE` or `TERMINATED_POLICY` | `0` (continue) / `4` (`409` locked, stale, policy/cwd mismatch, or `round >= 3`) |
| `SNAPSHOT_PRE` | Locks acquired | Hash `.git/**` (`config`, `config.worktree`, `hooks/**`, `info/**`, `packed-refs`), `PERMANENT_PROTECTED_DIRS` (`.agents/**` excl. `state`, `scripts/harness/**`), `PERMANENT_PROTECTED_FILES` (`AGENTS.md`, `GEMINI.md`, `Terukirdo_Protocol_v6.0.md`, `MEMORY.md`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`), and `tests/**` (excl. `--allowed-file`); capture safe-`git` `HEAD`/refs/stash, `ls-files -s -z`, `ls-files -v -z`, `status -z`, and pre-dirty SHA-256s | `SPAWN_AND_CONTAIN` | `0` (continue) |
| `SPAWN_AND_CONTAIN` | Pre-snapshot recorded | Build gateway-safe `argv` (`chat -Q --format stream-json --source tool --in <cwd> --query-file -`, `-t ""` on `read-only`/`review` vs `-t file,terminal --yolo` on `workspace-write`, `--safe-mode` + isolated scratch `HERMES_HOME` on `custom` vs `--ignore-rules` on cloud/`auto`, repeating frozen flags on `--resume <session_id>`); scrub `HERMES_*`, `ANTIGRAVITY_*`, secrets, and `XAI_*` (`read-only`/`review`); spawn `Popen` -> attach non-breakaway Win32 Job Object (`0x2000\|0x400`) BEFORE writing UTF-8 no-BOM prompt bytes & closing `stdin` | `STREAM_MONITOR` or `TERMINATED_UNAVAILABLE` | `0` (continue) / `2` (`503` spawn or Job Object attach failure) |
| `STREAM_MONITOR` | Child running inside Job Object / process group | Drain `stdout` (`512 KiB` ring) & `stderr` (`256 KiB` ring); parse `StreamJsonEmitter` NDJSON (`system/init`, `text`, `tool_use`, `tool_result`, `result`); terminate Job Object / process group immediately if ANY `tool_use` occurs in `read-only`/`review` (`T12` kill-switch), if a non-allowlisted `tool_use.name` occurs in `workspace-write`, or if wall/idle budget expires | `SNAPSHOT_POST_AUDIT` (always executes in `finally`) | Records `run_outcome` (`ok`, `timeout`, `kill_switch`, `unavailable_quota_or_auth`, `turn_failed`) |
| `SNAPSHOT_POST_AUDIT` | Child reaped (with `0.5s` quiescence settle + double SHA-256 check after kill/timeout) | Step 1: hash `.git/**` & `PERMANENT_PROTECTED_*` (halt `git` calls if `.git/**` mutated); Step 2: verify `HEAD`/refs/stash/`ls-files -s/-v -z`; Step 3: verify `status -z --ignored=matching`, pre-dirty SHA-256s, `os.lstat` reparse (`0x400`)/symlink/hardlink (`st_nlink > 1`), and `--allowed-file` membership; validate `--output-schema` / `review` JSON; persist session record on clean `0`; release locks | `COMPLETED_OK` or `TERMINATED_POLICY` or `TERMINATED_TIMEOUT` or `TERMINATED_UNAVAILABLE` | Integrity/kill-switch breach -> `4` (`403`/`422`, overrides `3`); timeout -> `3` (`504`/`408`); `429`/quota/auth/conn -> `2` (`503`); schema/turn error -> `4` (`422`/`502`); clean pass -> `0` (`200`) |

### 5.2 Canonical JSON Stdout Envelope (`<= 16,384` UTF-8 Bytes, 7-Bit ASCII-Safe, Secrets & ANSI Stripped)

- **Success (`ok: true`, `exit_code: 0`, `status: 200`)**:
  `{"ok": true, "schema_version": 1, "run_id": "<uuid>", "mode": "preflight|exec|resume|review", "status": 200, "exit_code": 0, "preset": "auto|deepseek|qwen|gpt|luna|iq4|12g|8g|custom", "provider": "<provider>", "model": "<model>", "local_gpu": false, "session": "<slug|null>", "hermes_session_id": "<id|null>", "ephemeral": true, "round": 1, "binary_path": "<path>", "binary_version": "1.0.7", "sandbox": "read-only|workspace-write", "toolsets": ""|"file,terminal", "cwd": "<repo_root>", "duration_ms": 1234, "usage": {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "total_tokens": 0}, "tool_calls_observed": 0, "changed_files": [], "last_message": "<redacted <=8192B>", "last_message_truncated": false, "structured_output": null, "stderr_excerpt": "<redacted <=1024B>"}`
- **Failure (`ok: false`, RFC 9457 Problem Details, `exit_code in {1, 2, 3, 4}`)**:
  `{"type": "urn:terukirdo:hermes-worker:problem:<slug>", "title": "<summary>", "status": 403, "detail": "<redacted explanation>", "instance": "urn:terukirdo:hermes-worker:run:<uuid>", "ok": false, "schema_version": 1, "exit_code": 4, "retryable": false, "mode": "exec", "preset": "<preset>", "provider": "<provider>", "model": "<model>", "session": "<slug|null>", "hermes_session_id": "<id|null>", "duration_ms": 1234, "changed_files": [], "violations": [{"path": "<rel>", "kind": "out_of_scope|protected_tamper|vcs_state|reparse_escape|hardlink_escape|forbidden_tool"}], "stderr_excerpt": "<redacted <=1024B>"}`

---

## 6. Machine-Verifiable Acceptance Criteria

- **AC-01 (Native `hermes` Binary Discovery, Repo-Stripped `PATH`, `.cmd` Shim Rejection & Semver `>= 1.0.0`)**:
  - **Given** a Windows or POSIX host where `--hermes-bin` / `HERMES_BIN` / system paths resolve either to a valid native `hermes.exe` (`>= 1.0.0`), a `.cmd`/`.bat` batch shim, a repo-internal binary, or a `< 1.0.0` binary
  - **When** `python -B -X utf8 scripts/harness/hermes_worker.py preflight` is executed
  - **Then** valid native `hermes` (`>= 1.0.0`) exits `0` with `"ok": true` and `binary_version`, whereas `.cmd`/`.bat` shims, repo-internal executables, missing binaries, and `< 1.0.0` versions fail closed with exit code `2`, RFC 9457 `"status": 503`, and `[HERMES_WORKER_UNAVAILABLE: ...]` in `detail`.

- **AC-02 (`Hermes v1.0.7` Gateway Flag Immunity, Unified Multi-Provider + Local Dual-GPU Routing & `> 32 KiB` UTF-8 No-BOM Stdin)**:
  - **Given** a `36,000`-character UTF-8 prompt (including a leading `\ufeff` BOM test case) across `auto`, cloud presets (`deepseek`, `qwen`, `gpt`, `luna`), and local dual-GPU presets (`iq4`, `12g`, `8g`) across `exec`, `resume`, and `review`
  - **When** `hermes_worker.py` builds the `hermes chat` command and executes against a deterministic mock `hermes` + mock loopback `127.0.0.1` HTTP server (both online and offline)
  - **Then** `argv` never includes `--no-restore-cwd`, `--run-budget`, or prompt text, strips any leading UTF-8 BOM before piping all `36,000` characters via `--query-file -`, uses `--safe-mode` + isolated scratch `HERMES_HOME` + `--api-key local` for `iq4|12g|8g` and `--ignore-rules` for cloud/`auto`, fails closed with exit code `2` (`status = 503`) in `< 1.5s` when the local loopback server is offline or lacks the requested model (zero silent model swap), and replays identical frozen creation flags on `resume`.

- **AC-03 (Strict `/hermes` | `/hermes-worker` Slash-Command-Only Gate, Raw `hermes` & `.hermes/.env` Read Block, `"HERMES_"` Env Guard & Zero Impact on `hermes_disasm.py`/`hermes_guest.py`)**:
  - **Given** `.agents/hooks/pre_tool_use_policy.py` and `docs/harness/slash-skills/hermes/SKILL.md`
  - **When** any agent (a) invokes `Helium Hermes Operator` or `hermes_worker.py exec|resume|review|preflight --live-probe|preflight --li` without a verified `/hermes` or `/hermes-worker` user slash command, (b) runs raw `hermes chat ...`, `hermes.cmd chat`, `python -m hermes_cli.main chat`, or shell secret-read commands (`Get-Content ~/.hermes/.env`, `rg API_KEY AppData/Local/hermes/auth.json`), (c) sets `HERMES_TUI_GATEWAY_URL=...` or `HERMES_HOME=...` inline, (d) runs `hermes_worker.py exec --sandbox workspace-write` from a Read-Only role, or (e) runs `scripts/hermes_disasm.py` / `scripts/hermes_guest.py --preflight` without `/hermes`
  - **Then** cases (a)–(d) return explicit `{"decision": "deny"}` (with `HERMES_*` env returning `"deny"` in `READ_ONLY_ROLES` and `"force_ask"` in write roles, `0` direct `respond_json` calls in AST, and `0` `.agents/hooks/__pycache__` artifacts), while case (e), zero-token `hermes_worker.py preflight`, and verified `/hermes` | `/hermes-worker` invocations are permitted according to role isolation.

- **AC-04 (Python 3.14 Literal Loopback `--base-url` SSRF Guard, Child Env Sanitization, Secret Redaction & `<= 16,384` B ASCII Envelope)**:
  - **Given** SSRF test URLs (`http://169.254.169.254/v1`, `https://evil.example/v1`, `http://localhost:8899/v1`, `http://[::ffff:127.0.0.1]:8899/v1`, `http://user@127.0.0.1:8899/v1`, `http://127.0.0.1:8899/v1\x`), a parent environment containing `HERMES_TUI_GATEWAY_URL`, `HERMES_YOLO_MODE`, `XAI_API_KEY`, `ANTIGRAVITY_CSRF_TOKEN`, and `GITHUB_TOKEN`, and `100 KiB` of child output containing ANSI escapes and API tokens
  - **When** `hermes_worker.py` validates `--base-url`, spawns the child, and serializes stdout
  - **Then** all non-literal-loopback `--base-url` values fail closed with exit code `4` (`status = 403`) before any socket connects, forbidden env vars never reach the child, secrets and ANSI codes are stripped/redacted to `[REDACTED]`, and stdout is valid 7-bit ASCII JSON strictly `<= 16,384` bytes.

- **AC-05 (Pre/Post SHA-256 Integrity Audit: `.git/**` First-Check, Protected Files incl. `hermes_disasm.py`/`hermes_guest.py`, Pre-Dirty Files, VCS Index/Refs & `--allowed-file` Scope)**:
  - **Given** a temporary Git repository with pre-existing dirty `notes.txt` and `--allowed-file src/ok.py`
  - **When** a mock Hermes run either (a) modifies only `src/ok.py`, (b) modifies `src/other.py`, `notes.txt`, `AGENTS.md`, `scripts/hermes_guest.py`, `tests/base.py`, or `.git/config`, (c) plants a symlink/reparse point or hardlink, or (d) mutates `git update-index --skip-worktree` or `HEAD`
  - **Then** case (a) exits `0` (`"ok": true`, `"changed_files": ["src/ok.py"]`), whereas cases (b)–(d) exit `4` (`"ok": false`, `"status"` in `{403, 422}`, populated `violations[]`) without invoking `git` after `.git/**` mutation and without running destructive `git reset --hard` or `git clean -f`.

- **AC-06 (`T12` Zero-Tool Kill-Switch, Forbidden-Tool Kill-Switch, Process-Tree Timeout & Post-Kill Quiescence Re-Audit)**:
  - **Given** a mock Hermes process that either (a) emits `{"type": "tool_use", "name": "x_search"}` during `read-only` or `review`, (b) emits `{"type": "tool_use", "name": "delegate_task"}` during `workspace-write`, or (c) spawns a grandchild process holding `stdout` open past `--timeout` (and optionally attempting a delayed out-of-scope write)
  - **When** `hermes_worker.py` monitors and reaps the process tree
  - **Then** cases (a) and (b) immediately terminate the process tree and exit `4` (`status = 403`, `forbidden-tool-invocation`), and case (c) terminates the grandchild process tree without hanging on pipe drain, returning `exit 4` if any post-kill quiescence file mutation occurred or `exit 3` (`status` in `{408, 504}`) on clean timeout.

- **AC-07 (Out-of-Repo Atomic Session Persistence, Non-UUID `hermes_session_id`, Lock Contention & `resume` Policy Freeze)**:
  - **Given** an isolated session store directory outside `repo_root` and child `TEMP`
  - **When** Round 1 runs `exec --session task-h1` returning non-UUID `hermes_session_id` `20261220_143000_ab12cd` and Round 2 runs `resume --session task-h1` (followed by tests for `cwd` mismatch, `read-only -> workspace-write` escalation, `provider`/`model` mismatch, `round_count >= 3`, invalid `../escape` session IDs, and live-PID `.lock` contention)
  - **Then** valid Round 2 `resume` replays the exact frozen creation flags with `--resume 20261220_143000_ab12cd` and increments `round` to `2` (`exit 0`), while all mismatch, traversal, overflow, and lock-contention cases fail closed with exit code `4` (`status` in `{403, 409}`).

- **AC-08 (`0-Diff` Baseline Preservation across `25` Suites, `< 24,000` B `terukirdo-roles/SKILL.md`, `sync_harness.py` Propagation & `166/166` Full Green Verification)**:
  - **Given** the complete implementation across Cards 1–3
  - **When** `validate_harness.py --strict`, `agy plugin validate --strict --json`, `sync_harness.py` two-pass round-trip into a temporary downstream workspace, `git diff --check`, and full `unittest discover -s tests/harness -p "test_*.py"` are executed
  - **Then** `AGENTS.md <= 19,200` B (anchors `< 14,000` B), `.agents/rules/safety.md <= 21,500` B, `.agents/skills/terukirdo-roles/SKILL.md` `body_lstrip < 24,000` B (`agy plugin validate --strict` `exit 0`), `skills_meta.json` indexes `20` top-level skills with `terukirdo-roles` rank `#1` for both `"codex exec helium gpt worker"` and `"hermes helium multi provider local gpu worker"`, `sync_harness.py` mirrors `hermes_worker.py`, `slash-skills/hermes/SKILL.md`, `sub-skills/hermes-worker.md`, and `hermes_*.schema.json` with `0` drift on Run 2, all `25` pre-existing test files + `.agents/hooks.json` + `.agents/skills.json` + `.agents/hooks/common.py` + `sync_harness.py` + `codex_worker.py` + `hermes_disasm.py` + `hermes_guest.py` + `9` `personas/*.md` remain at **`0-diff` vs `HEAD`**, `README.md` displays `Harness_Tests-166_Passed`, and all **`166 / 166`** harness tests pass (`exit_code == 0`).

---

## 7. Execution Cards

### Card 1: `CARD-HERMES-01` — Tier 3 Core `hermes_worker.py` Bridge, Schemas, `PreToolUse` Guard & Static Validator
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Allowed Files**:
  - `scripts/harness/hermes_worker.py`
  - `.agents/schemas/hermes_worker_envelope.schema.json`
  - `.agents/schemas/hermes_review_verdict.schema.json`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/rules/safety.md`
  - `scripts/harness/validate_harness.py`
- **Forbidden Files**: `scripts/harness/sync_harness.py`, `scripts/harness/codex_worker.py`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `.agents/hooks/common.py`, `.agents/hooks.json`, `.agents/skills.json`, `tests/**`, `.agents/skills/terukirdo-roles/personas/**`, `.terkirdo_pre_cache.md`
- **Verification Commands**:
  - `python -B -X utf8 scripts/harness/hermes_worker.py preflight`
  - `python -B -X utf8 scripts/harness/validate_harness.py --strict`

### Card 2: `CARD-HERMES-02` — Tier 2 `/hermes` Slash Skill, Sub-Skill Manual, `< 24,000` B `terukirdo-roles/SKILL.md` Compaction, SSOT & Skill Index
- **Target Skill**: `.agents/skills/implement-feature/SKILL.md`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")`
- **Allowed Files**:
  - `docs/harness/slash-skills/hermes/SKILL.md`
  - `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `AGENTS.md`
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
- **Forbidden Files**: `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `.agents/skills.json`, `tests/**`, `.agents/skills/terukirdo-roles/personas/**`, `.terkirdo_pre_cache.md`
- **Verification Commands**:
  - `python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`
  - `python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --search "hermes helium multi provider local gpu worker"`
  - `python -B -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --search "codex exec helium gpt worker"`
  - `agy plugin validate --strict --json`

### Card 3: `CARD-HERMES-03` — Tier 2 Canonical Regression Suite (`test_helium_hermes_worker.py`), `Terukirdo_Protocol_v6.0.md`, `README.md` `166` Badge & Operational Ledgers
- **Target Skill**: `.agents/skills/verify-change/SKILL.md`
- **Carrier**: `invoke_subagent(TypeName="self", Model="inherit", Role="AGY Worker", Prompt="[TERUKIRDO_ROLE: agy-worker]\n...")` -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`)
- **Allowed Files**:
  - `tests/harness/test_helium_hermes_worker.py`
  - `Terukirdo_Protocol_v6.0.md`
  - `README.md`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
- **Forbidden Files**: All `25` existing test files in `tests/harness/`, `scripts/harness/sync_harness.py`, `scripts/harness/codex_worker.py`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `.agents/hooks/common.py`, `.agents/hooks.json`, `.agents/skills.json`, `.agents/skills/terukirdo-roles/personas/**`, `.terkirdo_pre_cache.md`
- **Verification Commands**:
  - `python -B -X utf8 -m unittest tests.harness.test_helium_hermes_worker -v`
  - `python -B -X utf8 -m unittest discover -s tests/harness -p "test_*.py"`
  - `python -B -X utf8 scripts/harness/validate_harness.py --strict`
  - `git diff --check`
