---
trigger: always_on
---

# Safety Policies and Invariants

This document outlines the safety guardrails, commands classifications, and permission priorities.

## Permission Hierarchy

1. **Platform Permission Engine** (1st line of defense)
2. **PreToolUse Hook** (2nd line of defense - runtime command & subagent invocation checking)
3. **Execution Card Scope** (3rd line of defense - allowed/forbidden files check)
4. **Review/Controller Gates** (4th line of defense - evidence validation)

## Command Classification Rules

### 1. DENY (Strictly Prohibited)
The following actions must be blocked by hooks immediately:
- **`run_workflow` Tool Invocation**: Unconditionally **DENIED** across all modes and prompts.
- **`define_subagent` & Non-Built-in `invoke_subagent` (`#1890`)**: Any `define_subagent` call or `invoke_subagent` outside `self | research | browser | image-generator` is **DENIED**.
- **Unprompted `swarm` Tool Invocation**: **DENIED** outside explicit `/swarm` sessions or dual-anchored `UltimateMake` Phase 2+3 planning sessions.
- **Conversational `legion-commander` (`agent-legion`)**: **DENIED** without an explicit `/agent-legion` or `/legion` user slash command.
- `rm -rf /` or `rm -rf <workspace root>`
- `git reset --hard`, `git checkout -- <path>`, `git update-ref`, mutating `git symbolic-ref`, and `--global`/`--system`/RCE `git config`
- `git clean` in any form except pure dry-run (`-n` / `--dry-run` without `-f`, `--force`, or `--no-dry-run`)
- `Format-Volume`, `dotnet ef database drop` / `Drop-Database`, `terraform destroy`
- Direct modifications or deletions under `.git/`, `.jj/`, `.hg/`, or `.svn/` (`VCS_INTERNAL_NAMES`, `GIT~1`/`JJ~1`/`HG~1`/`SVN~1`)
- Control-plane env tampering (`ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CSRF_TOKEN`) across all roles, and `EXEC_HIJACK_ENV_*` / dynamic `& $var` in `READ_ONLY_ROLES`
- Workspace escape (modifying files outside allowed workspace folders)
- Writing literal API keys / secret tokens directly into code files (except documentation; existing hardcoded secret removal/modification follows `FORCE_ASK`)

### 2. FORCE_ASK (Explicit Confirmation Required)
The following actions require explicit user review and confirmation before execution:
- Removing or modifying existing hardcoded API keys / secret tokens, including `edit_file` `Target` / `Edits[*].Target` matches on non-`.md` files (사용자가 의도적으로 배치한 기본값일 수 있음)
- `terraform apply`, `kubectl apply/delete/rollout/scale`, `firebase deploy`, `gcloud app deploy`, `fastlane deliver/supply/pilot`
- `git commit`, local benign `git config` writes, and inline `git -c <exec_key>=...` / `--exec-path` / `--config-env`
- Write-role execution-hijacking env assignments (`EXEC_HIJACK_ENV_*`), privilege wrappers (`sudo`/`doas`/`runas`), and dynamic PowerShell `& $var` / `. $var`
- Database migrations (`supabase db push`, `dotnet ef database update`), production config changes, and package installs (`npm install`, `pip install`, `pub get`)
- **Hermes CLI 미설치·미구동 시 역공학 요청 (`Exit Code 2`)**: 직접 디스어셈블 폴백을 금지하고 즉시 멈춰 `[FORCE_ASK: HERMES_UNAVAILABLE]`로 주인님께 질문한다.

### 3. ALLOW (Automatically Permitted)
- Read-only actions (`git status`, `git diff`, `git diff --check`, `git clean -n`)
- Local build, lint, and test runs
- Filesystem editing within the authorized workspace scope

## Native Swarm & Workflow Guardrails (Terukirdo Protocol v6.0 / CLI v1.5.16+ Alignment)

- **`run_workflow` Unconditional Hard-Deny**: `.agents/hooks/pre_tool_use_policy.py` unconditionally returns `decision: "deny"` for every `run_workflow` call, and `validate_harness.py` rejects any `personas/<role>.md` or `SKILL.md` declaring or invoking `run_workflow`.
- **`swarm` Slash-Only (`/swarm`) Lock & Dual-Anchored `UltimateMake` Exception**:
  - Permitted **ONLY** under: (1) explicit `/swarm` trigger in the current turn or active multi-turn `/swarm` session; or (2) authorized `UltimateMake` Phase 2+3 session where both `lastUserInput`/`transcript.jsonl` `USER_INPUT` has a Master `UltimateMake` (`/ultimate-make`, `ultimatemake`, `얼티밋 메이크`) trigger **and** `.agents/skills/ultimate-make/SKILL.md` is loaded (all planning workers must be terminated via `swarm{action:"kill"}` before Phase 4 `validate_spec_lock.py`).
- **CLI `v1.5.16` Outside-VCS Write Defense & Worktree Containment**: `pre_tool_use_policy.py` enforces lexical + symlink-resolved containment: writes to external VCS repositories outside active workspaces are **DENIED**, while subagent `workspace: "share" | "branch"` worktrees in `workspacePaths` remain permitted within their assigned boundaries.

## Zero-Tax Built-in Subagent Carrier, Hook Security & Role Lock (CLI v1.5.32 / v1.5.31 / v1.5.30 / v1.5.29 / v1.5.23 / v1.5.20 / Issue #1890)

- **Post-Revert Custom-Agent KV-Cache & Anti-Abuse Shield (`#1890`)**: Originating in CLI `v1.5.17+`, custom agents (`.agents/agents/*`, plugin agents, `define_subagent`) set `agentScript=true` (`4.00x` surcharge). Even after Google reverted the server-side `4.00x` surcharge on `2026-11-30`, `.agents/agents/` stays retired under `Terukirdo Protocol v6.0` on CLI `v1.5.20`–`v1.5.32`: `define_subagent` and `invoke_subagent` outside `self | research | browser | image-generator` stay **DENIED** to preserve `86.8%` Turn-1 KV prefix cache sharing (`6.4x` uncached reduction) and anti-abuse immunity.
- **9-Role Skill Engine & Transcript-Anchored Read-Only Role Lock (`.agents/skills/terukirdo-roles/`)**: All 9 roles (`legion-commander`, `ralph-orchestrator`, `terukirdo-plan`, `agy-worker`, `legion-worker`, `first-reviewer`, `tech-expert`, `universal-final-controller`, `final-approach-control`) run via `invoke_subagent(TypeName="self", ...)` at `1.00x` quota with `[TERUKIRDO_ROLE: <role>]` and enforced `Model` tiers (`inherit` / `pro` / `flash`). When `transcript.jsonl` binds any of the 7 `READ_ONLY_ROLES`, all `FILE_WRITE_TOOLS`, mutating shell/git commands, and file redirections are **DENIED**; `agy-worker` and `legion-worker` retain write access inside `workspacePaths`.
- **`v1.5.22` `rootConversationId` Read-Only Parent-Intent Isolation**: `_is_safe_conversation_id` enforces `^[A-Za-z0-9_][A-Za-z0-9._-]{0,127}$` without `..` or trailing `.` (blocking `.`, `:`, drive-relative/ADS paths, NUL, whitespace, `/`, `\`). `_resolve_root_transcript_path` reads `rootConversationId` strictly for parent `/agent-legion`|`/legion`, `/swarm`, and `UltimateMake` triggers **only** when child local `lastUserInput` and `user_inputs` are both absent (closing `um_window_open` if local `saw_spec_lock` is true), and is **never** consulted in `_resolve_active_role` or `build_allowed_prefixes`.
- **`v1.5.23` Single-Call `force_ask`, Compound Segments & `.agent/` Root**: In CLI `v1.5.23`, `force_ask` and `Ask` apply strictly to that single call. `pre_tool_use_policy.py` evaluates unquoted command segments (`;`, `&&`, `||`, `|`, newlines, `-c`/`-Command`/`/c` wrappers) under `deny > force_ask > allow`, enforces pure dry-run `git clean` (`-n`/`--dry-run` without `-f`/`--force`/`--no-dry-run`), gates `edit_file` `Target` / `Edits[*].Target` secrets (`FORCE_ASK` after `Replacement` `DENY`), and unwraps `.agents` and `.agent` roots in `resolve_repo_root`.
- **Issue `#1886` & `#1892` 3-Stage Safety Monitor Defense**: Complex shell chains or burst edits trigger Stage 1 (`agy_tool_safety`) -> Stage 2 (`sir_flash_lite`, prone to `HTTP 429`) -> Stage 3 (`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` ~300K uncached trajectory resend). Batch multi-hunk changes into one atomic `edit_file(Path, Edits=[...])` (`v1.5.22`) call and run standalone `run_command` calls instead of compound `&&` / `;` chains.
- **`v1.5.23` ACP `session/fork` & `-32002` Boundary**: `agy acp` `session/fork` (`agentCapabilities.sessionCapabilities.fork`) and `-32002` unknown-session errors (extended in `v1.5.29` with `_meta.jetbrains.air.fork` and `-32602` checks) apply strictly to external ACP host sessions; inside Terukirdo conversations, subagents remain governed by `invoke_subagent(TypeName="self")` and `pre_tool_use_policy.py`.
- **`v1.5.24`–`v1.5.28` Fail-Closed `PreToolUse` Exit-0 Shield, One-Time `force_ask` & Bytecode Hygiene**: Since CLI `v1.5.25+` fails open on `PreToolUse` crash/non-JSON, `common.py` uses UTF-8-sig `load_input_strict()` (`HookPayloadError`), ASCII `respond_json(ensure_ascii=True)`, and `sys.dont_write_bytecode = True` (purging `__pycache__` for `v1.5.28` `agy plugin validate --strict`), while `pre_tool_use_policy.py` traps `BaseException` -> `exit 0` `{"decision": "deny"}`. `v1.5.28` `force_ask` is strictly one-time (`v1.5.27` headless `-p` auto-denies static-resource-less prompts); `v1.5.29` sets `mcp_config.json` `0600`.
- **Dual-Mode `StopHookResult` & Fail-Closed Git Checks**: Live `Stop` payloads (`hookEventName == "Stop"`, `executionNum`, `fullyIdle`, or parse error) emit `StopHookResult` protojson `{"decision": "allow"|"continue", "reason": "..."}` without `"status"` (deferring `fullyIdle=false`, skipping `MEMORY.md` sync on child `rootConversationId`); bare test fixtures keep `"status"`. `get_git_status_porcelain` uses `git -c core.quotepath=false` UTF-8; `run_git_diff_check` returns `False` on error.
- **`cwd`-Plumbed Deletion Canonicalization & Writer Interpreter Boundary**: `check_command_line(..., *, cwd_str=None)` resolves `rm`/`Remove-Item`/`del`/`rmdir`/`find`/`xargs` via `cwd`: `/`, drive roots, `repo_root` (`.`, `./*`, `<repo>.`), ancestors (`..`), loopback admin shares (`\\localhost\d$`), NT/drive-relative, `.git` (`.git.`, `.git::$INDEX_ALLOCATION`), and `GIT~1` -> `deny`; pipe/no-path, `cd`-shifted relative, `$VAR`/`%VAR%`/`~`, non-root `find -delete`, and `xargs rm` -> `force_ask`. Writer-role (`agy-worker`, `legion-worker`) Python execution in `workspacePaths` is a residual boundary governed by Card scope and Final Control `git diff`.
- **`v1.5.29` NTFS ADS, `COM0`–`LPT9` Reserved Devices & RFC 8089 `file://` URIs**: `check_file_write` denies `:stream`/`::$DATA` ADS (`src/app.py:stream.md`, `.env::$DATA`), drive-relative, loopback admin shares, and stems (`CON`, `PRN`, `AUX`, `NUL`, `CONIN$`, `CONOUT$`, `CLOCK$`, `COM0`–`COM9`, `LPT0`–`LPT9`, `COM¹²³`, `LPT¹²³`), allowing lookalikes (`com10.txt`, `console.py`, `CONTRIBUTING.md`). `_extract_workspace_path_str` enforces single-unquote RFC 8089 `file://`, `localhost` unwrap, Windows-only two-slash drives, UNC `//host/share`, and NUL/admin-share rejection.
- **`READ_ONLY_ROLES` Control-Plane, Formatter & CLI-Write Isolation**: Read-Only roles allow `npm test`, `node --test`, `flutter test`, read-only `agy`, and `legion_radio.py` script `argv`, but `deny` `node -e/-p`/REPL, `npx -y/-c`, mutating `npm`, formatters (`ruff format`, `prettier --write`, `eslint --fix`), snapshot updaters (`--snapshot-update`, `--update-goldens`), file-writing CLIs (`curl -o`, `wget`, `iwr -OutFile`, `tar -xf`, `Expand-Archive`, `agy -p`), and dequoted `ConversationService` / `ANTIGRAVITY_LS_ADDRESS` / `ANTIGRAVITY_CSRF_TOKEN` RPCs (write roles get `force_ask` on `ConversationService` and `agy conversations clean`).
- **`v1.5.30` Explicit-`"decision"` Funnel, Cross-Shell Env/Wrapper Peeling & Jujutsu (`.jj`) VCS Shield**:
  - **Explicit-`"decision"` Wire Funnel & 11-Tool Matcher Guard**: Because `v1.5.30` workspace `PreToolUse` JSON omitting `"decision"` defaults to `"allow"`, `common.respond_pre_tool_decision` (`VALID_PRE_TOOL_DECISIONS`) funnels `100%` of `pre_tool_use_policy.py` exits (`0` direct `respond_json` calls, coalescing invalid/empty decisions to `"deny"`), and `validate_harness.py` requires all `11` gated tools strictly on `terukirdo-safety-policy.PreToolUse`.
  - **Cross-Shell LHS Env/Wrapper Peeling & Hijack Matrix**: `_consume_leading_env_and_wrappers` (`ENV_ASSIGN_RE`) unwraps slash-valued POSIX prefixes, transparent wrappers (`env` incl. `--`/`-a`/`-S`, `command`, `builtin`, `exec`, `nice`, `nohup`, `setsid`, `time`, `timeout`, `stdbuf`, `sudo`/`doas`/`runas`), and dynamic PowerShell `& $var`/`. $var` (`deny` in RO, `force_ask` in write); `_scan_env_assignments` blocks `CONTROL_PLANE_ENV_NAMES` (`deny` all roles) and gates `EXEC_HIJACK_ENV_NAMES`/`EXEC_HIJACK_ENV_PREFIXES` (`deny` in `READ_ONLY_ROLES`, `force_ask` in write roles, `0` false positives on `$env:` reads).
  - **Jujutsu (`.jj`) Root Discovery, Multi-VCS Shield & `git config`/Ref Guards**: `common._is_jj_root` resolves closest-ancestor non-colocated `.jj` primary/secondary workspaces without failing `git` probes (`stop_quality_gate.py` bypasses git checks cleanly on `.jj`-only roots); `VCS_INTERNAL_NAMES` protects `.git`/`.jj`/`.hg`/`.svn` (`GIT~1`–`SVN~1`); RO `jj` requires `--ignore-working-copy` read subcommands without `--config*`; write roles `deny` `--global`/`--system`/RCE `git config`, `git update-ref`, and mutating `git symbolic-ref`; and internal hook `git` calls pass `-c core.fsmonitor=false` (plus `--no-ext-diff --no-textconv` on diff checks).
- **`v1.5.31`–`v1.5.32` `.com`/`posix_escape`/Tokenized Guards, NUL/`file:`/`FileSystem::` Deletions, `@[label](path)` Includes & `scratch/` Isolation**: `_normalize_cmd_verb` strips `.com` and unescapes unquoted non-drive/non-UNC POSIX `\` verbs (`posix_escape`, `_tokenize_command_segment_rich`) without altering Windows path args; `_check_tokenized_deny_or_force_ask` + launcher-aware regexes gate `DENY`/`FORCE_ASK` CLIs (incl. `pip3 install`, `dart pub add|get`); `CommandLine` and deletion targets reject `\x00`/`%00`, `Registry::`/`HKLM:`/`HKCU:` (preserving `Env:`), unwrap `FileSystem::`, and decode RFC 8089 `file:` URIs fail-closed; `validate_harness.py` (`AGY_CLI_V1531_*`/`AGY_CLI_V1532_*`) blocks escaping/missing `@[label](path)` workspace-rule includes across `AGENTS.md`, `GEMINI.md`, and `.agents/rules/*.md`; and `common._is_isolated_brain_scratch_dir` confines standalone `scratch/` sessions from climbing into `$HOME/.git` or `$HOME/.jj`.

## Agent Legion Slash-Command-Only Trigger Invariant (`legion-commander`)

- **절대 대화(자연어) 발동 금지**: 자동 검토 사령관(`legion-commander`) 및 `agent-legion` 스킬은 중간 수동 검토 없이 대규모 병렬 구현과 무인 Auto-Rework 루프를 끝까지 가동하므로, 일반 대화("병렬로 구현해줘", "에이전트 군단 가동해줘", "무인으로 끝내줘" 등 자연어 발화)로는 **절대로 발동할 수 없다.**
- **슬래시 명령 전용 (`/agent-legion` 또는 `/legion`)**: 오직 주인님께서 채팅창에 명시적으로 **`/agent-legion` 또는 `/legion` 슬래시 명령**을 입력하신 경우에만 발동이 허용된다.
- **물리적 3중 차단**:
  1. `skill_indexer.py`: 쿼리에 `/agent-legion` 또는 `/legion`이 없으면 후보 스킬 검색 결과에서 `agent-legion`을 원천 제외한다.
  2. `pre_tool_use_policy.py`: `invoke_subagent(TypeName="self", ...)` (`[TERUKIRDO_ROLE: legion-commander]` 또는 `Role="Legion Commander"`) 및 레거시 `TypeName="legion-commander"` 호출 시 프롬프트, `lastUserInput`, 및 실제 대화 트랜스크립트(`transcript.jsonl`)의 최신 `USER_INPUT`에 `/agent-legion` 또는 `/legion` 슬래시 명령이 없으면 즉시 `deny`로 차단한다.
  3. 자연어로 군단 가동을 요청받았을 경우, 에이전트는 사령관을 소환하지 않고 주인님께 `"/agent-legion <지시사항>"` 슬래시 명령 사용을 정중히 안내해야 한다.

## Binary Disassembly & Reverse Engineering Guardrail (Hermes CLI & Sanitizer)

- **Do NOT dump raw x86/x64 native disassembly directly into the main agent context**, as raw assembly dumps trigger upstream model safety filter false positives.
- **NEVER run direct disassembly tools or raw `hermes chat` in the main shell without sanitization**, because if the model output contains assembly instruction lines or code blocks, `run_command` stdout will capture them and trip the safety filter.
- **Mandatory Disassembly Pipeline**:
  Always invoke the deterministic sanitizer wrapper `scripts/hermes_disasm.py`, which prompts the local `Offrail-27B-12G` model via Hermes CLI and deterministically redacts any remaining x86/x64 assembly instructions via regex before printing to stdout:
  - **Mode A (Fast In-Memory Capstone + Hermes)**:
    ```powershell
    python -X utf8 scripts/hermes_disasm.py --binary <path/to/binary.exe> --va <VA> -q "<역공학 분석 질의>"
    ```
  - **Mode B (Hermes + REA MCP Explicit Tool Mode)**:
    ```powershell
    python -X utf8 scripts/hermes_disasm.py --use-rea --binary <path/to/binary.exe> [--va <VA>] -q "<REA MCP 도구를 사용해 의사코드/교차참조 분석 질의>"
    ```
- **Hermes CLI 미설치 또는 미구동 시 (`FORCE_ASK`)**:
  환경에 `hermes`가 설치되어 있지 않거나 로컬 `Offrail-27B-12G` 모델(`http://127.0.0.1:8899/v1`) 호출이 실패할 경우(`Exit Code 2`), **절대로 직접 디스어셈블러를 콘솔에 실행하거나 원시 코드를 덤프하는 폴백(Fallback)을 수행해서는 안 된다.** 즉시 멈추고 `[FORCE_ASK: HERMES_UNAVAILABLE]` 상태로 주인님께 보고하여 어떻게 진행할지 명시적 지침을 질문해야 한다.
- The wrapper guarantees that zero raw assembly mnemonics or byte dumps reach the orchestrator's context, returning only high-level pseudocode, struct offsets, and packet field specifications.
- **Issue `#2185` `PostToolUse` `overwriteResult` Raw-Disassembly Redaction (`v1.5.21`–`v1.5.22` Defense-in-Depth)**: `.agents/hooks/post_tool_use_review.py` inspects `run_command` `result` payloads with pure-stdlib high-precision x86/x64 disassembly matchers (fenced `asm` blocks, VA-prefixed instruction lines, or `>= 2` 32/64-bit/SIMD register or `* ptr [...]` instruction lines) and emits `{"overwriteResult": ...}` to redact leaked raw assembly before context summarization (`~195k–205k` tokens) can trigger `HTTP 400 content_filter` wedges.

### Hermes Local LLM Performance & Anti-Hallucination Invariants (`Offrail-27B-12G`)

- **실행 플래그 최적화 (25배 속도 향상 & 컨텍스트 주입 제거)**:
  - **Mode A (기본 Capstone 메모리 디스어셈블 모드)**: 실행 시 반드시 `--ignore-rules --reasoning none -t "" --max-turns 1`이 적용되어야 한다 (Hermes `v0.23.1`에서는 도구 비활성화에 빈 문자열 `-t ""`가 필수이며, 규칙 자동 주입 및 불필요한 도구 스키마/추론 오버헤드를 제거해 질의당 27분 소요되던 지연을 45~60초 수준으로 단축, 약 25x 속도 향상).
  - **Mode B (`--use-rea` REA MCP 명시적 도구 모드)**: `--yolo --ignore-rules --reasoning low` 플래그를 사용하여 규칙 주입 오버헤드를 방지하고 신속한 도구 호출 루프를 유지한다.
- **바이트 단위 `--size` 윈도우 정렬 & `--no-stop-at-ret`**:
  - `--size` 인자는 명령어 개수가 아닌 **바이트(bytes) 단위**이므로, 명령어 중간이 잘리지 않도록 함수 시작 주소(VA)에 정렬하고 충분한 바이트 크기(예: `400`~`750` bytes)와 `--no-stop-at-ret`를 함께 지정한다.
- **안티 환각 C 의사코드 추출 규칙**:
  - `--question` 질의 시 내부 추론 과정(Thinking/Scratchpad)이나 불필요한 더미 `struct` 정의(flags1..flagsN 등), 디스어셈블리에 없는 추측성 필드명을 절대 출력하지 않도록 지시한다.
  - 오직 각 함수의 진입 주소(VA), 정확한 호출 대상 주소(`func_0x...`), 분기 조건(switch/if), 실제 참조된 구조체/스택 오프셋(`+0x...`), 상수(hex)만 간결한 C 의사코드로 즉시 출력하도록 엄격히 제한한다.

### Hermes External Guest AI Bridge (`scripts/hermes_guest.py`)

- **Zero-Tool Read-Only Sandbox**: `UltimateMake` / `multi-agent-conference` 8-Seat Grand Council에서 외부 게스트 AI(`deepseek-v4.1-flash`, `qwen4-max`, `gpt-6-sol`)를 호출할 때는 반드시 `scripts/hermes_guest.py`를 통해 `-t "" --ignore-rules --source tool --max-turns 1` 무도구 읽기 전용 샌드박스로만 실행한다.
- **Zero-Secret-Leakage & Graceful Fallback**: Hermes 환경 설정(`.env`, `auth.json`)의 키·토큰을 읽거나 로그에 노출하지 않으며, CLI 미설치·네트워크 오류 시 `[HERMES_GUEST_UNAVAILABLE: <seat>]` 메시지와 함께 `exit(2)`로 우아하게 실패하여 오케스트레이터가 `[guest-unavailable]`로 처리할 수 있게 한다.
- **Pre-Flight Quota Verification & Eviction (`--preflight`)**: 스웜 브리지 워커 스폰 전 `scripts/hermes_guest.py --preflight --seats deepseek qwen gpt`로 병렬 가용성을 사전 점검하여 `ready` 좌석만 착석시키고, `429`/rate-limit/quota 초과 시 `(quota_exceeded)` 태그와 함께 `exit(2)`로 분류해 스폰 없이 자동 퇴출(Pre-Seating Eviction)한다.

### Helium Codex GPT Worker Bridge (`/codex` · `scripts/harness/codex_worker.py`)

- **Slash-Only (`/codex` | `/codex-worker`) & No Raw `codex` CLI**: Conversational activation without `/codex` or `/codex-worker`, direct `codex` CLI (except `--version`/`--help`), and `--yolo`/`--dangerously-bypass-*`/`--approve-for-me`/`danger-full-access` are **DENIED** by `pre_tool_use_policy.py` (`READ_ONLY_ROLES`: read-only `codex_worker.py` only).
