# SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT: Terukirdo v6.0 Full Engine, Hook, Rule-Surface & Validator Alignment for Antigravity CLI v1.5.23 & Python SDK v0.1.24

- **Spec ID**: `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`
- **Status**: `LOCKED` (Approved by Master via `/goal 승인` on 2026-12-04 for Zero-Tax Ralph Loop Execution on Branch `20261201a`)
- **Date**: 2026-12-04
- **Target Protocol**: `Terukirdo_Protocol_v6.0.md` (In-Place Constitutional Update on v6.0)
- **Research Bundle**: `docs/research/20261204_cli_v1523_sdk_v0124_alignment.md`
- **Risk Classification**: `Tier 3` (Modifies `.agents/hooks/*` runtime security boundaries and `.agents/rules/safety.md`)

---

## 1. Problem Definition

Following the upstream releases of **Antigravity CLI `v1.5.21` (`2026-12-01`), `v1.5.22` (`2026-12-02`), and `v1.5.23` (`2026-12-03`)** alongside the confirmed **`google-antigravity` Python SDK `v0.1.24`** baseline, five concrete engineering gaps exist in the Terukirdo v6.0 harness repository:

1. **Inline Rule Truncation & Missing `v1.5.23` Frontmatter on `AGENTS.md`**: `AGENTS.md` currently spans `36,636` UTF-8 bytes (`470` lines), exceeding Antigravity's `24,000`-byte per-rule inline ceiling. In live `v1.5.23` sessions, `12,904` bytes after byte `23,732` are truncated from the injected rule block, hiding Rework Handle Reuse, Agent Legion Flow, Write Exceptions, Turn-End Memory Sync, Approval Binding, Final Control, and the `PROJECT-CUSTOM` seam. In addition, `AGENTS.md` lacks the `v1.5.23` leading YAML `description` frontmatter used when active rules exceed the `20,000`-token `defaultRulesBudget`.
2. **Hook Security & `v1.5.21`–`v1.5.23` Payload Alignment Gaps**:
   - `_is_safe_conversation_id` in `.agents/hooks/pre_tool_use_policy.py` uses a partial substring denylist that permits `.`, `:`, whitespace, and NUL characters.
   - `pre_tool_use_policy.py` does not yet consume `v1.5.22` `rootConversationId` as a strictly isolated read-only parent intent fallback for nested subagents, does not inspect `edit_file` `Target` / `Edits[*].Target` for `FORCE_ASK` when removing or modifying existing hardcoded secrets (while `.agents/hooks/common.py` `SECRET_PATTERNS[0]` falsely flags `os.environ.get(...)` replacements as `deny`), and evaluates only `tokens[0]` of unsplit command strings in `check_command_line`.
   - `resolve_repo_root` across `.agents/hooks/*.py` unwraps `.agents` but omits `v1.5.21` singular `.agent` directories.
   - `.agents/hooks/post_tool_use_review.py` omits `Edits`/`path`/`file_path` target extraction and does not yet use `v1.5.21` `overwriteResult` + `v1.5.22` `result` payloads to sanitize raw x86/x64 disassembly leaks in `run_command` outputs before Issue `#2185` context summarization triggers `HTTP 400 content_filter` wedges.
3. **Validator & SSOT Version Pointer Drift**: `scripts/harness/validate_harness.py`, `Terukirdo_Protocol_v6.0.md`, `AGENTS.md`, `README.md`, `.agents/rules/safety.md`, `docs/harness/event-map.md`, `agents/README.md`, `reference/*`, and the 20 skills remain pinned to `v1.5.20` without `AGY_CLI_V1523_*` constants, `validate_agents_md` byte/frontmatter gates, or canonical documentation for `v1.5.21`–`v1.5.23` primitives (`agy usage`, atomic `edit_file(Edits=[...])`, ACP `session/fork` & `-32002`, `agy plugin validate` `1.1.0`, `colorScheme: "adaptive"`, `--remote-agent` `!` bash mode).

**Objective**: Align the entire Terukirdo v6.0 engine, hooks, validator, rule surface, skills, documentation, and regression suite to **Antigravity CLI `v1.5.23`** and **`google-antigravity` Python SDK `v0.1.24`** on branch `20261201a`, achieving zero inline truncation on `AGENTS.md` (`<= 20,000` template bytes), zero external Python dependencies, and strict `0-diff` preservation across all 19 pre-existing baseline test files (`106` tests) and `scripts/harness/sync_harness.py`.

---

## 2. Research & Global Benchmark

Primary-source findings verified in `docs/research/20261204_cli_v1523_sdk_v0124_alignment.md` establish five empirical pillars:

1. **CLI `v1.5.23` Live 20-Slug Catalog Parity & New Operational Primitives**:
   - Live `agy models` on `agy 1.5.23` exposes the exact `20` active frontier slugs (`14` Gemini 4 + `6` Claude 5.5) matching `AGY_CLI_V1520_CATALOG_MODELS` with `0` overlap against the `7` retired standalone slugs, while subagent `Model` tiers (`inherit`, `pro`, `flash`, `flash_lite`) remain locked per upstream Issue `#2194`.
   - `v1.5.21`–`v1.5.23` ship `agy usage [--json] [--output-format text|json|stream-json]`, atomic multi-hunk `edit_file(Path, Edits=[...])`, ACP `session/fork` (`agentCapabilities.sessionCapabilities.fork: {}`) and `-32002` unknown-session error semantics, `agy plugin validate` Agent Plugins `1.1.0` checks, standalone `AGENTS.md`/`GEMINI.md` YAML `description`/`summary` extraction, `colorScheme: "adaptive"`, `--remote-agent` `!` bash mode, Swarm `read_board` 10 KB cursor fix, subagent post-`send_message` wakeup fix, and model-switch thinking-signature compaction fix.
2. **Hook Wire Contract Verification (`v1.5.21`–`v1.5.23`)**:
   - Native `.agents/hooks.json` (`camelCase` protojson) `PostToolUse` hooks return `{}` or `{"overwriteResult": "<string>"}` on stdout (`additional_context` is restricted to portable Agent Plugins `1.1.0` `hooks.json`).
   - `v1.5.22` restored `rootConversationId` in hook stdin metadata (including inside subagents) and `result` in `PostToolUse` stdin payloads; `v1.5.23` fixed `force_ask` and `Ask` prompts to apply strictly to that single call and enforced subcommand `Ask` rules on compound commands.
3. **Issue `#1890`, `#1886`, `#1892` & `#2185` Operational Telemetry**:
   - `#1890`: Server-side `4.00x` custom-agent surcharge was reverted on `2026-11-30`, while built-in `TypeName="self"` retains `86.8%` Turn-1 KV prefix cache sharing (`6.4x` lower uncached input tokens) and future anti-abuse immunity.
   - `#1886` & `#1892`: Client-side Stage-1/2/3 safety monitors (`agy_tool_safety` -> `sir_flash_lite` -> `severe_internal_risks_agy` / `gemini-4-hydrogen-sonar`) remain active in `v1.5.23` even without HTTP 429s, flagging `edit_file` and unquoted shell operators; batching multi-hunk edits into one atomic `edit_file(Path, Edits=[...])` call cuts safety-monitor evaluations by `N - 1` per file.
   - `#2185`: Pre-invocation context summarization at `~195k–205k` tokens can wedge conversations with `HTTP 400 content_filter` if raw x86/x64 disassembly lines enter conversation history.
4. **Rule Byte Budgets & `AGENTS.md` Inline Cap**:
   - `.agents/rules/*.md` total `23,499` B (`safety.md` = `15,663` B, `8,337` B headroom under `MAX_RULE_FILE_BYTES = 24,000`). Extracting verbose engine-dispatch prose from `AGENTS.md` (`36,636` B) into `docs/harness/multi-engine-dispatch.md` brings `AGENTS.md` below `20,000` B with `0` bytes truncated.
5. **Python SDK `google-antigravity` `v0.1.24` Surface**:
   - Confirmed `0.1.24` is the latest release on PyPI (`39` top-level exports + `25` `hooks` exports; `Python >= 3.10`). Core Terukirdo scripts remain 100% Python stdlib-only.

---

## 3. Architecture & Conference Decisions

- **확정 결정 1 (Full Engine, Hook, Validator & SSOT Alignment — Master Phase 1 Decision A1)**: Execute full alignment across `.agents/hooks/*`, `scripts/harness/validate_harness.py`, `.agents/rules/safety.md`, `AGENTS.md`, `docs/harness/multi-engine-dispatch.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `reference/*`, `.agents/skills/*`, and `tests/harness/test_cli_v1523_sdk_alignment.py`.
- **확정 결정 2 (In-Place `Terukirdo_Protocol_v6.0.md` + `AGENTS.md` Frontmatter & `< 20 KB` Zero-Truncation Compaction — Master Phase 1 Decision A2 & Conference Consensus)**:
  - Update `Terukirdo_Protocol_v6.0.md` in-place (retaining major version `v6.0`).
  - Add leading YAML frontmatter (`description`, single-line UTF-8 without BOM, CRLF preserved) to `AGENTS.md`, reorder governance sections (`Approval Binding`, `Final Control`, `Write 권한 예외`, `Rework`, `Agent Legion`) ahead of the engine digest, and extract verbose catalog/SDK prose to `docs/harness/multi-engine-dispatch.md` (`KERNEL_MIRROR_DIRS`) so `AGENTS.md` template size is `<= 20,000` bytes (`>= 4,000` bytes headroom for downstream `PROJECT-CUSTOM` blocks under `24,000` bytes), keeping all 30 baseline-tested tokens intact and zero literal `<!--` HTML comments in master `AGENTS.md` (`sync_harness.py` remains `0-diff`).
- **확정 결정 3 (Baseline Test `0-diff` Integrity & Branch `20261201a` — Master Phase 1 Decision A3 & Conference Consensus)**:
  - Keep branch `20261201a` and leave `.terkirdo_pre_cache.md` untouched.
  - Maintain strict `0-diff` across all 19 pre-existing `tests/harness/test_*.py` files (`106` tests) and add one canonical suite `tests/harness/test_cli_v1523_sdk_alignment.py` (`8` test methods -> `114` total tests matched in `README.md` badge).
- **확정 결정 4 (5-Persona Conference Security Resolutions)**:
  1. `_is_safe_conversation_id`: Enforce `^[A-Za-z0-9_][A-Za-z0-9._-]{0,127}$` with `".." not in conv_id` and `not conv_id.endswith(".")` (blocking `.`, `:`, NUL, `/`, `\`, and whitespace).
  2. `rootConversationId` Isolation: `_resolve_root_transcript_path(payload)` is consulted strictly read-only for parent slash/session intent ONLY when the child payload has neither `lastUserInput` nor local transcript `user_inputs`, checking `root_user_inputs[-1]` for `/agent-legion`|`/legion` and open window state (`um_window_open` / `swarm_window_open` without local `saw_spec_lock`). `_resolve_active_role` and `build_allowed_prefixes` NEVER inspect `rootConversationId`.
  3. `edit_file` Secret Removal `force_ask` & `common.py` Refinement: Tighten `SECRET_PATTERNS[0]` in `.agents/hooks/common.py` to `(?:['"][A-Za-z0-9_\-\.]{10,}|[A-Za-z0-9_\-]{10,}(?![A-Za-z0-9_\-\.\(\[]))` so `os.environ.get("API_KEY")` / `settings.default_api_key` do not false-positive as `deny`, and add `_extract_target_content(args)` in `pre_tool_use_policy.py` returning `force_ask` when non-`.md` `Target` / `Edits[*].Target` contains an existing secret and `Replacement` contains no literal secret.
  4. Segment-Wise `check_command_line` & Pure Dry-Run `git clean` Allowlist: Split commands via `_mask_quoted_and_split_segments(cmd)` (`deny > force_ask > allow` across segments and bounded `cmd`/`powershell`/`pwsh`/`bash`/`sh` `-c`/`-Command` wrappers while keeping Read-Only `cmd /c "git status >nul"` allowed). In `git clean`, allow a segment ONLY when `flag_args` (before `--`) has `-n`/`--dry-run` AND has neither `-f`/`--force` nor `--no-dry-run`; deny all other `git clean` forms and synchronize `.agents/rules/safety.md` wording.
  5. High-Precision Stdlib `overwriteResult` Disassembly Sanitizer (`post_tool_use_review.py`): Engage `{"overwriteResult": redacted}` ONLY when `tool_name == "run_command"` and `isinstance(payload.get("result"), str)` matches (a) fenced `asm|x86|x64|nasm|assembly|disasm` code blocks, (b) `>= 2` address-prefixed instruction lines (or `1` line with explicit 32/64-bit/SIMD register or `* ptr`), or (c) `>= 2` bare instruction lines strictly containing 32/64-bit/SIMD registers or `* ptr [...]` (zero 2-letter `al/sp/di` tokens, zero `hermes_disasm` imports); return `{}` in all other cases.

---

## 4. Boundaries (Scope)

### Allowed Scope
- **Card 1 (`CARD-V1523-01` — Tier 3: Hook Security, Runtime Hardening & Safety Policy)**:
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/post_tool_use_review.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `.agents/rules/safety.md` (must remain `< 24,000` UTF-8 bytes without BOM)
- **Card 2 (`CARD-V1523-02` — Tier 2: Validator `V1523` Catalog, `validate_agents_md` & `AGENTS.md` `< 20 KB` Compaction)**:
  - `scripts/harness/validate_harness.py`
  - `AGENTS.md` (must remain `<= 20,000` UTF-8 bytes without BOM and without literal `<!--`)
  - `docs/harness/multi-engine-dispatch.md` (new file)
  - `docs/harness/README.md`
- **Card 3 (`CARD-V1523-03` — Tier 2: Constitutional SSOT, Skills, Reference, Ledgers & Canonical Test Suite)**:
  - `Terukirdo_Protocol_v6.0.md`
  - `README.md`
  - `docs/harness/event-map.md`, `agents/README.md`
  - `reference/ai-performance-cards.md`, `reference/cross-ai-collaboration-guide.md`
  - `.agents/skills/terukirdo-roles/SKILL.md` and `.agents/skills/terukirdo-roles/personas/*.md` (9 files)
  - `.agents/skills/agent-legion/SKILL.md`, `.agents/skills/ultimate-make/SKILL.md`, `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`
  - `tests/harness/test_cli_v1523_sdk_alignment.py` (new file)
- **Planning Artifacts**:
  - `docs/research/20261204_cli_v1523_sdk_v0124_alignment.md`
  - `docs/specs/20261204_cli_v1523_sdk_v0124_alignment.spec.md`

### Out-of-Scope / Forbidden
- Modifying, deleting, or weakening ANY of the 19 existing test files under `tests/harness/test_*.py` (`0-diff` invariant)
- Modifying `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`, `.git/` internals, `docs/archive/**`, `scripts/hermes_disasm.py`, or `scripts/hermes_guest.py`
- Adding third-party Python package imports (`google.antigravity`, `google.genai`, `pefile`, `capstone`, etc.) to any hook, harness, or skill script
- Introducing UTF-8 BOMs, `FORBIDDEN_SKILL_PATTERNS`, or repository-local absolute URI schemes in markdown files
- Executing `git commit` or `git push` without separate explicit Master authorization after Final Approach Control

---

## 5. Data & Deterministic State Machine

### 5.1 CLI Catalog, Rule Budget & SDK Mapping Matrix (`v1.5.23` × `SDK v0.1.24`)

| Layer / Constant | Target Version | Deterministic Contract | Verification Gate |
|---|---|---|---|
| `GEMINI_CLI_CATALOG_MODELS` | CLI `v1.5.7` legacy | `14` Gemini slugs preserved unchanged | `validate_harness.py` + `test_cli_v157_alignment.py` |
| `GEMINI_CLI_V1512_CATALOG_MODELS` | CLI `v1.5.12` legacy | `20` Gemini slugs preserved unchanged | `validate_harness.py` + `test_cli_v1512_neon_alignment.py` |
| `AGY_CLI_V1516_CATALOG_MODELS` | CLI `v1.5.16` historical | `27` total slugs preserved unchanged | `validate_harness.py` + `test_cli_v1516_v58_alignment.py` |
| `AGY_CLI_V1520_CATALOG_MODELS` | CLI `v1.5.20` baseline | `20` active slugs (`14` Gemini 4 + `6` Claude 5.5) preserved unchanged | `validate_harness.py` + `test_cli_v1520_sdk_alignment.py` |
| `AGY_CLI_V1523_CATALOG_MODELS` | CLI `v1.5.23` current | `frozenset` of `20` active slugs (`AGY_CLI_V1523_GEMINI_MODELS` [14] \| `AGY_CLI_V1523_EXTERNAL_MODELS` [6]), disjoint from `AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS` [7] | `validate_harness.py` + `test_cli_v1523_sdk_alignment.py` |
| `AGENTS_MD_TEMPLATE_BUDGET_BYTES` | CLI `v1.5.23` rule cap | `AGENTS.md` template `<= 20,000` B (total `<= 24,000` B in `--strict`), UTF-8 no BOM, single-line YAML `description` `<= 1,024` B, skipped when `AGENTS.md` absent | `validate_agents_md` + `test_cli_v1523_sdk_alignment.py` |
| `google-antigravity` Python SDK | `v0.1.24` (`>= 3.10`) | Documented `39` core + `25` hook symbols (`LocalAgentConfig` `vertex=True`, `LiteRTAgentConfig`, `ThinkingLevel.EXTRA_HIGH="xhigh"`, `PreToolHookDecision`) with 0 runtime coupling | `docs/harness/multi-engine-dispatch.md` + `test_cli_v1523_sdk_alignment.py` |

### 5.2 Runtime Hook & Validator Deterministic State Transitions

| Event / Input | Condition | Deterministic Outcome |
|---|---|---|
| `_is_safe_conversation_id(id)` | Contains `/`, `\`, `..`, `:`, `\x00`, whitespace, trailing `.`, or `id == "."` | Returns `False` (blocks path traversal, Windows drive-relative, and NTFS ADS injection) |
| Read-Only Subagent Tool Call with `rootConversationId` | Child transcript has `[TERUKIRDO_ROLE: <ro_role>]` and parent `rootConversationId` has `active_role=None` | `DENY` (`_resolve_active_role` and `build_allowed_prefixes` ignore `rootConversationId`) |
| Nested Subagent Slash / Swarm Check with `rootConversationId` | Child has zero local user inputs (`not has_last_input and not local_user_inputs`) and valid `rootConversationId` transcript has active latest trigger | `ALLOW` if parent window/trigger is active and local `saw_spec_lock` is `False`; `DENY` if parent latest turn is non-slash or window closed |
| `edit_file` (`Target` or `Edits[*].Target`) on non-`.md` file | `Replacement`/`Edits[*].Replacement` has no literal secret (incl. `os.environ.get(...)`) AND `Target`/`Edits[*].Target` contains an existing hardcoded secret | `FORCE_ASK` (`Removing or modifying existing hardcoded secret requires explicit user approval`) |
| `run_command` Compound Command (`check_command_line`) | Unquoted segments separated by `;`, `&&`, `\|\|`, `\|`, or newline | Evaluates every segment + inline shell wrapper with precedence `DENY > FORCE_ASK > ALLOW` |
| `run_command` `git clean` Segment | `flag_args` before `--` | `ALLOW` only when dry-run (`-n`/`--dry-run`) is set AND no `-f`/`--force`/`--no-dry-run` is present; otherwise `DENY` |
| `PostToolUse` `post_tool_use_review.py` | `tool_name == "run_command"` and string `result` matches high-precision x86/x64 disassembly rules (fenced `asm` block, VA-prefixed insns, or `>= 2` 32/64-bit reg/`ptr` insns) | Emits `{"overwriteResult": "<redacted_output>"}` (Issue `#2185` defense); all other calls emit `{}` |

---

## 6. Machine-Verifiable Acceptance Criteria

1. **AC-1 (`V1523` Catalog Constants & Validator Parity)**:
   - **Given** `scripts/harness/validate_harness.py` containing legacy `V157`, `V1512`, `V1516`, and `V1520` model sets,
   - **When** `AGY_CLI_V1523_GEMINI_MODELS`, `AGY_CLI_V1523_EXTERNAL_MODELS`, `AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS`, and `AGY_CLI_V1523_CATALOG_MODELS` are imported and `validate_harness(strict=True, base_dir=REPO_ROOT)` runs,
   - **Then** `AGY_CLI_V1523_GEMINI_MODELS` has `14` slugs, `AGY_CLI_V1523_EXTERNAL_MODELS` has `6` slugs, `AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS` has `7` slugs, `AGY_CLI_V1523_CATALOG_MODELS` equals `AGY_CLI_V1520_CATALOG_MODELS` (`20` `frozenset` slugs disjoint from the `7` retired slugs), all legacy constants remain identical, `validate_harness(strict=True, base_dir=REPO_ROOT)` returns `[]`, and `validate_harness(strict=False, base_dir=temp_fixture_without_agents_md)` returns `[]`.

2. **AC-2 (`AGENTS.md` Frontmatter, `< 20,000`-Byte Zero-Truncation & `sync_harness.py` Round-Trip)**:
   - **Given** root `AGENTS.md`, extracted `docs/harness/multi-engine-dispatch.md`, and unmodified `scripts/harness/sync_harness.py`,
   - **When** `AGENTS.md` is inspected and synced twice into downstream targets with closed and unclosed `PROJECT-CUSTOM` blocks,
   - **Then** `AGENTS.md` has zero UTF-8 BOM, valid leading YAML frontmatter with single-line non-empty `description`, byte size `<= 20,000` bytes (`## Final Control` and `APPROVED FOR COMMIT ONLY` positioned before byte `20,000`), zero literal `<!--` comments, 100% retention of all 30 baseline-tested tokens plus `v1.5.23` tokens, and `sync_harness` Run 1 + Run 2 preserves downstream `PROJECT-CUSTOM` blocks with zero drift on Run 2.

3. **AC-3 (`pre_tool_use_policy.py` `rootConversationId` Isolation & `_is_safe_conversation_id` Allowlist)**:
   - **Given** `.agents/hooks/pre_tool_use_policy.py` evaluating hook stdin payloads with `conversationId` and `rootConversationId`,
   - **When** `_is_safe_conversation_id` and hook handlers process malformed IDs (`.`, `..`, `C:foo`, `id:stream`, `a\x00b`, `a b`, `a/b`, `a\b`), a Read-Only subagent (`first-reviewer`) with a root parent `rootConversationId`, a `write_file` call targeting the parent `rootConversationId` brain path, and nested `legion-commander` / `swarm` calls with valid vs stale/contradicted root transcripts,
   - **Then** all malformed IDs return `False`, Read-Only subagent write/mutating-shell calls and parent-brain writes return `deny`, and `rootConversationId` fallback authorizes `legion-commander` or `swarm` strictly when local user inputs are absent and the parent transcript's latest turn / active window satisfies all trigger gates.

4. **AC-4 (`edit_file` Existing-Secret `force_ask`, `common.py` Regex Fix, Compound `check_command_line` & `.agent` Root)**:
   - **Given** `.agents/hooks/common.py`, `.agents/hooks/pre_tool_use_policy.py`, `.agents/hooks/post_tool_use_review.py`, and `.agents/hooks/stop_quality_gate.py`,
   - **When** `pre_tool_use_policy.py` evaluates `edit_file` replacing an existing secret in `Target` or `Edits[*].Target` with `os.environ.get("API_KEY")` on a `.py` file (vs writing a new secret literal vs editing a `.md` file), evaluates compound shell strings (`echo ok ; git reset --hard`, `git status && git commit -m "x"`, `git clean -n -fd`, `git clean -n --no-dry-run`, `git clean -n`, `echo "git reset --hard"`), and `resolve_repo_root` runs with `cwd="<non-git>/.agent"`,
   - **Then** non-`.md` secret removal/replacement to `os.environ.get("API_KEY")` returns `force_ask`, new secret literals return `deny`, `.md` edits return `allow`, destructive compound segments and non-pure-dry-run `git clean` commands return `deny`, `git status && git commit -m "x"` returns `force_ask`, `git clean -n` and quoted strings return `allow`, and `resolve_repo_root` resolves `<non-git>/.agent` to `<non-git>`.

5. **AC-5 (`post_tool_use_review.py` `Edits` Path Extraction & High-Precision `overwriteResult` Sanitization)**:
   - **Given** `.agents/hooks/post_tool_use_review.py` receiving `PostToolUse` payloads,
   - **When** invoked with normal `write_file`/`edit_file` (`Path`, `path`, `file_path`, `Edits`), `run_command` with benign stdout (`pytest` logs, `git diff` lines, `"test with al and bl\ncall sp helper"`), and `run_command` with raw x86/x64 disassembly (`0x00401000: push rbp` / `mov rbp, rsp` or fenced `asm` blocks),
   - **Then** all file-edit and benign `run_command` payloads emit `{}` (`exit_code == 0`, logging high-risk/syntax warnings to stderr), and raw x86/x64 disassembly `run_command` payloads emit `{"overwriteResult": ...}` with instruction lines redacted and zero `hermes_disasm` imports.

6. **AC-6 (Live `agy 1.5.23` CLI, `agy usage`, 20-Slug Parity & `agy plugin validate --strict --json`)**:
   - **Given** `agy` installed on `PATH` and an ephemeral plugin directory staging `.agents/rules`, `.agents/hooks`, `.agents/hooks.json`, and all 20 `.agents/skills/*/SKILL.md`,
   - **When** `agy --version`, `agy usage --help`, `agy models`, and `agy plugin validate <dir> --strict --json` execute,
   - **Then** `agy --version` parses to `>= (1, 5, 23)`, `agy usage --help` exits `0` with `--json` and `--output-format`, `agy models` (when online) matches `AGY_CLI_V1523_CATALOG_MODELS` (`20` slugs, `0` retired overlap), and `agy plugin validate --strict --json` exits `0` with `errors == []` and `warnings == []`.

7. **AC-7 (`0-diff` Baseline Test Integrity, Pure Stdlib, Zero BOM / Local URI & Exact `README.md` Badge)**:
   - **Given** the 19 existing `tests/harness/test_*.py` files (`106` tests), `scripts/harness/sync_harness.py`, `tests/harness/test_cli_v1523_sdk_alignment.py` (`8` tests), and `README.md`,
   - **When** `git diff --name-only HEAD` on the 19 baseline test files and `sync_harness.py`, full `pytest tests/harness -q` / `unittest discover`, AST import inspection, BOM scan, and markdown URI scan run,
   - **Then** all 19 baseline test files and `sync_harness.py` have `0-diff`, all `114` tests (`106 + 8`) pass (`exit_code == 0`), `README.md` badge `Harness_Tests-114_Passed` matches the discovered count, zero non-stdlib imports exist in core scripts, zero UTF-8 BOMs exist, and zero local file URI strings exist across repository markdown files.

---

## 7. Execution Cards

All three Execution Cards run sequentially (`Card 1 -> Card 2 -> Card 3`) under Zero-Tax `Ralph Loop` (`invoke_subagent(TypeName="self")`) so disjoint file scopes never collide and the final test/badge count is verified atomically.

### Card 1: `CARD-V1523-01` — Hook Security, Runtime Hardening & Safety Policy (`Tier 3`)
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **Role Chain**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`, mandatory Tier 3 security audit) -> `universal-final-controller` (`flash`)
- **`allowed_files`**:
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/post_tool_use_review.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `.agents/rules/safety.md`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/*`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`.
- **Verification Commands**:
  - `python scripts/harness/validate_harness.py --strict`
  - `python -m pytest tests/harness/test_pre_tool_hook.py tests/harness/test_post_tool_hook.py tests/harness/test_stop_hook.py tests/harness/test_zero_tax_9_role_engine.py tests/harness/test_cli_v157_alignment.py tests/harness/test_cli_v1516_v58_alignment.py tests/harness/test_cli_v1520_sdk_alignment.py -q`

### Card 2: `CARD-V1523-02` — Validator `V1523` Catalog, `validate_agents_md` & `AGENTS.md` `< 20 KB` Compaction (`Tier 2`)
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **Depends On**: `CARD-V1523-01`
- **Role Chain**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`)
- **`allowed_files`**:
  - `scripts/harness/validate_harness.py`
  - `AGENTS.md`
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/sync_harness.py`, `.agents/hooks/*`, `.terkirdo_pre_cache.md`.
- **Verification Commands**:
  - `python scripts/harness/validate_harness.py --strict`
  - `python -m pytest tests/harness -q`

### Card 3: `CARD-V1523-03` — Constitutional SSOT, 9 Personas, Skills, Ledgers & Canonical `v1.5.23` Regression Suite (`Tier 2`)
- **`target_skill`**: `.agents/skills/verify-change/SKILL.md` (paired doc synchronization + new regression test suite)
- **Depends On**: `CARD-V1523-02`
- **Role Chain**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`)
- **`allowed_files`**:
  - `Terukirdo_Protocol_v6.0.md`
  - `README.md`
  - `docs/harness/event-map.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/personas/*.md`
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
  - `tests/harness/test_cli_v1523_sdk_alignment.py`
- **`forbidden_files`**: All 19 existing `tests/harness/test_*.py` baseline files, `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`.
- **Verification Commands**:
  - `python .agents/skills/self-evolution/scripts/skill_indexer.py --build`
  - `python scripts/harness/validate_harness.py --strict`
  - `python -m pytest tests/harness -q`
