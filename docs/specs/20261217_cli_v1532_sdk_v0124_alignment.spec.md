# SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT: Terukirdo v6.0 Launcher/POSIX-Escape/Tokenized Guardrails, URI/`FileSystem::`/NUL Deletion Hardening, `@[label](path)` Include & `scratch/` Isolation, Validator & SSOT Alignment for Antigravity CLI v1.5.31–v1.5.32 & Python SDK v0.1.24

- **SPEC ID**: `SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT`
- **Status**: `LOCKED (Master Confirmed Option A — 2026-12-17)`
- **Baseline**: `Antigravity CLI v1.5.32 (v1.5.31 compatible) + google-antigravity Python SDK v0.1.24`
- **Date**: `2026-12-17`
- **Target Branch**: `20261215a`
- **Target Protocol**: `Terukirdo_Protocol_v6.0.md` (In-Place Constitutional Update on v6.0)
- **Research Bundle**: `docs/research/20261217_cli_v1532_sdk_v0124_alignment.md`
- **Risk Classification**: `Tier 3` (Modifies `.agents/hooks/*` runtime security boundaries, `.agents/rules/safety.md`, and `scripts/harness/validate_harness.py`)

---

## 1. Problem Definition

Upstream Antigravity CLI **`v1.5.31`** and **`v1.5.32`** (`agy --version` = `1.5.32`, paired with **`google-antigravity` Python SDK `v0.1.24`**) introduced critical security and runtime semantics: Windows launcher normalization (`.exe`, `.cmd`, `.bat`, `.com`) paired with stricter-policy reconciliation between POSIX backslash-escaped verbs and Windows backslash paths; broad root-deletion prevention across POSIX, Windows, and URI spellings; NUL-byte RPC/input rejection; workspace rule `@[label](path)` include isolation across `AGENTS.md`, `GEMINI.md`, and `.agents/rules/*.md`; standalone conversation `scratch/` directory confinement; MDM `admin_settings.json` governance (`agentControls`, `browserControls`, `mcpControls`, `featureControls`); `24 MiB` newest-first artifact media handling and `50`-page PDF token estimation caps; `agy acp` `/usage` and `AGY_CLI_AUTO_COMPACT_OVERRIDE` alignment; `swarm` `action="model"` `name="all"` / group-prefix updates with direct `stopped` revival; and reused subagent timer/status reset.

An empirical code and security audit of the `v1.5.30` Terukirdo v6.0 repository (`22` baseline test files, `130 / 130` tests passing) identified four concrete engineering and security gaps:

1. **Gap 1 (`P1` Hook Security — Windows `.com` Launcher Normalization, POSIX Backslash-Escaped Command Verbs vs Windows Paths, & Tokenized `DENY`/`FORCE_ASK` Enforcement — `CWE-184`, `CWE-78`)**:
   - `.agents/hooks/pre_tool_use_policy.py:_normalize_cmd_verb` (`L1114-1121`) strips only `(".exe", ".cmd", ".bat", ".ps1")`, omitting `".com"`, so `git.com reset --hard`, `rm.com -rf .git`, `terraform.com destroy`, and Read-Only `curl.com -o pwn ...` bypass verb inspection.
   - `_normalize_cmd_verb` does not accept `posix_escape: bool = False`, causing POSIX backslash-escaped unquoted verbs (`g\it reset --hard`, `r\m -rf .git`, `/usr/bin/g\it reset --hard`, `e\nv FOO=/x g\it reset --hard`, Read-Only `c\url -o pwn ...`) to resolve basenames (`it`, `m`, `nv`, `url`) instead of normalized commands (`git`, `rm`, `env`, `curl`), while naive unescaping without non-drive/non-UNC/unquoted checks would corrupt Windows backslash paths (`D:\Project\...\build_tmp`).
   - `DENY_CMD_REGEX` (`L41-47`) and `FORCE_ASK_CMD_REGEX` (`L50-60`) inspect raw unnormalized `seg_masked` regexes missing launcher extensions, `pip3 install`, and `dart pub add|get`, and `_check_command_segment` (`L4153-5082`) lacks normalized `(verb, rest)` tokenized enforcement for `terraform destroy`, `dotnet ef database drop`, `format-volume`, `drop-database` (`DENY`), and `terraform apply`, `kubectl apply|delete|rollout|scale`, `firebase deploy`, `gcloud app deploy`, `fastlane deliver|supply|pilot|deploy`, `dotnet ef database update`, `npm|yarn|pnpm install`, `pip|pip3 install`, `flutter|dart pub add|get`, `supabase db reset|push` (`FORCE_ASK`), allowing bypasses via `terraform.exe destroy`, `gcloud.cmd app deploy`, `npm.cmd install`, `t\erraform destroy`, or flag-interleaved forms (`terraform -chdir=infra destroy`).
2. **Gap 2 (`P1`/`P2` Hook Security — URI `file:` & PowerShell `FileSystem::` Deletion Spellings + `CommandLine` NUL-Byte Guard — `CWE-41`, `CWE-73`, `CWE-158`)**:
   - Neither `main()` (`L5609-5629`), `check_command_line` (`L5114`), `check_readonly_role_command` (`L2521`), nor `_evaluate_single_deletion_target` (`L4035`) rejects embedded NUL bytes (`\x00` or `%00`), permitting NUL-truncated bypass attempts.
   - `_evaluate_single_deletion_target` (`L4035-4124`) does not unwrap PowerShell `FileSystem::` / `Microsoft.PowerShell.Core\FileSystem::` provider prefixes, does not block system `Registry::`/`HKLM:`/`HKCU:`/`HKCR:`/`HKU:`/`HKCC:` deletions (while preserving `Env:` variable handling), and does not resolve `file:` URIs via `_extract_workspace_path_str(..., is_windows=True)`. Consequently, `Remove-Item -Recurse -Force file:` + `///C:/`, `rm -rf file:` + `///`, `Remove-Item FileSystem::C:/`, `rm -rf file:` + `///.../.git`, and malformed `file:` targets bypass root/repo/VCS deletion protections.
3. **Gap 3 (`P2` Static Validator `V1531`/`V1532` + `@[label](path)` Include Guard & Standalone `scratch/` Isolation — `CWE-22`, `CWE-59`, `CWE-284`)**:
   - `scripts/harness/validate_harness.py` stops at `AGY_CLI_V1530_*` (`L112-115`) without `AGY_CLI_V1531_*` or `AGY_CLI_V1532_*` catalog constants, and `validate_agents_md` / `validate_rules_directory` do not validate `@[label](path)` workspace-rule includes across `AGENTS.md`, `GEMINI.md` (when present), and `.agents/rules/*.md` against `..` traversal, `~` home-relative paths, absolute/drive/UNC/`file:`/`http(s):` paths, escaping symlinks outside `base_dir`, or missing targets.
   - `.agents/hooks/common.py` (`find_repo_root`, `resolve_repo_root`) lacks `_is_isolated_brain_scratch_dir`, so standalone conversations executing in `<home>/.gemini/<variant>/brain/<conv_id>/scratch` (or `<artifactDirectoryPath>/scratch` when `workspacePaths` is empty) climb parent directories into a `$HOME/.git` or `$HOME/.jj` dotfiles repository—widening `allowed_prefixes` to `$HOME`—while `stop_quality_gate.py` and `post_tool_use_review.py` attempt git/harness operations outside a project workspace.
4. **Gap 4 (`P3` Byte-Budgeted SSOT, 9 Personas, Core Skills & Canonical `138`-Test Suite)**:
   - `AGENTS.md` (`18,614` B, anchors at `13,064` B and `13,466` B), `.agents/rules/safety.md` (`20,685` B), `Terukirdo_Protocol_v6.0.md`, `docs/harness/*`, `agents/README.md`, `reference/*`, `.agents/skills/terukirdo-roles/` + `9` `personas/*.md`, `3` orchestration skills, `skills_meta.json`, `README.md` (`Harness_Tests-130_Passed`), and operational ledgers reflect `v1.5.30` rather than `v1.5.31`–`v1.5.32`. All `22` existing baseline test files (`130` tests, where `test_cli_v1530_sdk_alignment.py` already uses `assertGreaterEqual(discovered_total, 130)`) must remain strictly `0-diff` while adding an `8`-test regression suite `tests/harness/test_cli_v1532_sdk_alignment.py` (`138` total tests).

---

## 2. Research & Global Benchmark

All primary-source citations, live `agy 1.5.32` telemetry, upstream `v1.5.31`–`v1.5.32` deltas, and CWE PoC verification are recorded in `docs/research/20261217_cli_v1532_sdk_v0124_alignment.md`.

1. **Verified Live Environment & Baseline Measurements**:
   - `agy --version` outputs `1.5.32` (`exit_code == 0`); `agy models` returns the exact `20` active frontier slugs (`14` Gemini 4 + `6` Claude 5.5) with `0` overlap against the `7` retired standalone slugs. PyPI `google-antigravity` baseline remains `0.1.24` (`0` third-party imports permitted in stdlib core harness/hook/skill scripts).
   - `python -X utf8 scripts/harness/validate_harness.py --strict` passes (`exit_code == 0`), and all `130` baseline tests across `22` files pass (`Ran 130 tests in 155.507s OK`).
   - Exact pre-edit UTF-8 byte measurements: `AGENTS.md` = `18,614` B (`## Final Control` at `13,064` B, `APPROVED FOR COMMIT ONLY` at `13,466` B), `.agents/rules/safety.md` = `20,685` B (`815` B headroom below `21,500` B ceiling). Target branch `20261215a` sits at commit `8e97c39` with `.terkirdo_pre_cache.md` pre-existing unstaged.
2. **Upstream `v1.5.31`–`v1.5.32` Security & Operational Deltas**:
   - `v1.5.32` enforces MDM `admin_settings.json` (`agentControls`, `browserControls`, `mcpControls`, `featureControls`), normalizes Windows `.exe`/`.cmd`/`.bat`/`.com` launchers while applying the stricter policy between POSIX backslash-escaped command names and Windows backslash paths, detects POSIX/Windows/URI root spellings, blocks `@[label](path)` workspace-rule escapes, enforces `24 MiB` newest-first artifact media limits & `50`-page PDF token caps, resets elapsed timer & stopped status when reusing subagents, hides raw UUIDs in `send_message` summaries, supports `agy acp` `AGY_CLI_AUTO_COMPACT_OVERRIDE` and `session/list` `cwd` filtering (`-32602`), and validates malformed conversation/message/branch names (`-`, NUL).
   - `v1.5.31` isolates standalone conversations (no attached workspace) into `scratch/` instead of launch directories, adds `agy acp` `/usage`, updates `swarm` `action="model"` to support `name="all"` or group prefixes with direct `stopped` revival without extra wakeup turns, enforces strict `~` / `~/` / `~\` home expansion (excluding `~backup`), and writes staged plugin `mcp_config.json` with `0600` permissions.
3. **Cross-Ecosystem Benchmark Conclusions**:
   - Benchmarking against IEEE Std 1003.1-2024 (POSIX §2.2.1 Quoting/Escape Removal), Microsoft PowerShell Provider Model (`FileSystem::`, `Registry::`, `Env:`), RFC 8089 `file:` URI parsing, OWASP Path Traversal / NUL-Byte Injection (`CWE-22`, `CWE-59`, `CWE-158`), and peer CLI sandboxes confirms that dual-pass (`posix_quotes=False` vs `posix_quotes=True`) evaluation must pass `posix_escape` strictly to unquoted non-drive/non-UNC verb normalization—never altering path arguments—while normalizing provider prefixes and `file:` URIs prior to root/repo/VCS boundary checks.

---

## 3. Architecture & Conference Decisions

### 3.1 Master's Confirmed Decision (`확정 결정:`)

- **확정 결정 A (Full Tier 3 Hook Security, Validator, `scratch/` Isolation, SSOT Alignment & Zero Baseline Diff)**: Execute Option A across all 4 gaps (`CARD-V1532-01`..`CARD-V1532-04`) on branch `20261215a` for Antigravity CLI `v1.5.31`–`v1.5.32` & Python SDK `v0.1.24`, keeping all `22` existing baseline test files (`UNTOUCHED_22_BASELINE_TEST_FILES`), `scripts/harness/sync_harness.py`, `.agents/hooks.json`, and unstaged `.terkirdo_pre_cache.md` strictly untouched (`0-diff`), and adding the `8`-test suite `tests/harness/test_cli_v1532_sdk_alignment.py` (`130 + 8 = 138` total tests).

### 3.2 Deterministic Engineering Blueprint (`C1`–`C4`)

1. **Blueprint C1 (Gap 1 — Launcher `.com`, `posix_escape` Verb Normalization & Tokenized `DENY`/`FORCE_ASK`)**:
   - Update `_normalize_cmd_verb(token: str, posix_escape: bool = False) -> str` in `.agents/hooks/pre_tool_use_policy.py` to strip `(".exe", ".cmd", ".bat", ".com", ".ps1")` and—ONLY when `posix_escape=True` AND the token is not drive-prefixed (`^[A-Za-z]:`) and not UNC/NT-device (`\\\\`, `//`, `\\??\\`, `/??/`)—strip POSIX `\` escapes (`re.sub(r"\\(.)", r"\1", stripped)`).
   - Add `_tokenize_command_segment_rich(seg: str, posix_quotes: bool = True) -> list[tuple[str, int, bool]]` recording `has_unquoted_bs_or_unquoted: bool` (`True` when the token was unquoted OR contained unquoted `\`, `False` when backslash appeared solely inside quotes like `"g\it"` or `'g\it'`), while preserving exact signatures of `_tokenize_command_segment_with_offsets` and `_tokenize_command_segment`.
   - Thread `posix_escape: bool = False` and `token_unquoted` through `_consume_leading_env_and_wrappers`, `_scan_env_assignments`, `_segment_mutates_cwd`, `_check_command_segment`, `_check_readonly_role_command_mode`, `npx`, `find -exec`, and `xargs` so unquoted non-drive/non-UNC command and wrapper verbs in `posix_quotes=True` strip `\` escapes (`g\it`, `r\m`, `/usr/bin/g\it`, `e\nv FOO=/x g\it`, Read-Only `c\url`) while Windows path arguments (`D:\Project\...\build_tmp`) and Windows-pass `.\scripts\rm.exe` remain intact under `deny > force_ask > allow`.
   - Upgrade `DENY_CMD_REGEX` and `FORCE_ASK_CMD_REGEX` with optional launcher extensions `(?:\.(?:exe|cmd|bat|com|ps1))?` (and `pip3 install`, `dart pub (?:add|get)`), AND enforce normalized `(verb, rest)` tokenized matching via `_check_tokenized_deny_or_force_ask(verb, rest)` inside `_check_command_segment` (skipping known 2-arg CLI flags):
     - **`DENY`**: `terraform destroy`, `dotnet ef database drop`, `format-volume`, `drop-database`.
     - **`FORCE_ASK`** (appended to `sub_results` so any `deny` on the same segment always wins): `terraform apply`, `kubectl apply|delete|rollout|scale`, `firebase deploy`, `gcloud app deploy`, `fastlane deliver|supply|pilot|deploy`, `dotnet ef database update`, `npm|yarn|pnpm install`, `pip|pip3 install`, `flutter|dart pub add|get`, `supabase db reset|push`.

2. **Blueprint C2 (Gap 2 — `CommandLine` NUL Guard, `file:` URI & PowerShell Provider Deletion Hardening)**:
   - Reject `"\x00" in cmd` immediately with `"deny"` in `main()` (`run_command` branch), `check_command_line`, and `check_readonly_role_command`.
   - In `_evaluate_single_deletion_target(cand_raw, repo_root_str, effective_cwd, cwd_mutated)`:
     1. Reject `"\x00" in cand_raw or "%00" in cand_raw.lower()` -> `"deny"`.
     2. Reject system registry deletions matching `^(?:(?:[A-Za-z0-9_.]+[/\\])?Registry::|(?:HKLM|HKCU|HKCR|HKU|HKCC):)` (`re.IGNORECASE`) -> `"deny"`, leaving `Env:` untouched (`Remove-Item Env:FOO` remains governed exclusively by `_scan_env_assignments`).
     3. Unwrap `PS_FILESYSTEM_PREFIX_RE = re.compile(r"^(?:Microsoft\.PowerShell\.Core[/\\])?FileSystem::", re.IGNORECASE)`; if stripped target is empty, return `"deny"`.
     4. If `cand_raw.lower().startswith("file:")`: reject non-`file://`/`file:/` spellings (`"deny"`), extract path via `_extract_workspace_path_str(cand_raw, is_windows=True)`, return `"deny"` fail-closed if empty/malformed/`"\x00"`/`%00`, normalize `%5C`-encoded leading `/[A-Za-z]:` (`^/[A-Za-z]:(?:[/\\]|$)` -> strip leading `/`, and `[A-Za-z]:` -> `[A-Za-z]:/`), and evaluate via existing root/repo/ancestor/UNC/VCS checks.

3. **Blueprint C3 (Gap 3 — `validate_harness.py` `V1531`/`V1532` & `@[label](path)` Includes + Standalone `scratch/` Isolation)**:
   - In `scripts/harness/validate_harness.py`:
     - Export `AGY_CLI_V1531_{RETIRED_STANDALONE_SLUGS,GEMINI_MODELS,EXTERNAL_MODELS,CATALOG_MODELS}` and `AGY_CLI_V1532_{RETIRED_STANDALONE_SLUGS,GEMINI_MODELS,EXTERNAL_MODELS,CATALOG_MODELS}` immutable `frozenset` constants (`20` active slugs = `14` Gemini 4 + `6` Claude 5.5, `7` retired slugs, `100%` parity with `V1530`..`V1520`).
     - Add `_validate_workspace_rule_includes(rule_path: Path, text: str, base_dir: Path, rel_label: str) -> list[str]` invoked on `AGENTS.md` (inside `validate_agents_md`), `GEMINI.md` when present (inside `validate_gemini_md` called from `validate_harness`), and `.agents/rules/*.md` (inside `validate_rules_directory`): run `strip_code_blocks_and_inline(text)`, match `RULE_INCLUDE_RE = re.compile(r"@\[([^\]]*)\]\(([^)\n]+)\)")`, and reject empty/NUL targets, `..` parent traversal segments, `~` home-relative paths, absolute/Windows-drive/UNC/`file:`/`http:`/`https:` targets, escaping symlinks resolving outside `base_dir.resolve(strict=False)`, and missing target files.
   - In `.agents/hooks/common.py` (with `BRAIN_APP_VARIANTS = ("antigravity-cli", "antigravity", "antigravity-ide")` shared from `common.py`):
     - Implement `_find_isolated_brain_scratch_root(path: Path, payload: Optional[Dict[str, Any]] = None) -> Optional[Path]` and `_is_isolated_brain_scratch_dir(path: Path, payload: Optional[Dict[str, Any]] = None) -> bool`: matches either (a) `<ancestor>/.gemini/<variant in BRAIN_APP_VARIANTS>/brain/<conv_id>/scratch` (`cand.name.lower() == "scratch"`, parent non-empty `<conv_id>`, grandparent `"brain"`, great-grandparent in `BRAIN_APP_VARIANTS`, great-great-grandparent `".gemini"`) or (b) `<artifactDirectoryPath>/scratch` (lexical or resolved) when `payload["workspacePaths"]` is empty/absent.
     - In `find_repo_root()` and `resolve_repo_root(payload)`, evaluate `_find_isolated_brain_scratch_root(...)` **before** `_find_closest_jj_root_before_git` or `git rev-parse` so standalone conversations stay confined to `scratch/` without climbing into `$HOME/.git` or `$HOME/.jj`.
   - In `.agents/hooks/stop_quality_gate.py`, bypass git/harness checks cleanly (`"allow"` / legacy `"passed"`) when `_is_isolated_brain_scratch_dir(root, payload)` is `True` without creating stray state files; in `.agents/hooks/post_tool_use_review.py`, skip `get_git_status_porcelain(root)` when `_is_isolated_brain_scratch_dir(root, payload)` is `True`.

4. **Blueprint C4 (Gap 4 — Byte-Budgeted SSOT, 9 Personas, Core Skills, Ledgers & `138`-Test Suite)**:
   - Keep `AGENTS.md` `<= 19,200` B (zero BOM, zero `<!--`, zero three-slash local `file:` URIs, `## Final Control` and `APPROVED FOR COMMIT ONLY` `< 14,000` B, verbatim heading `"## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest"` preserved, all `v1.5.23`/`v1.5.29`/`v1.5.30` tokens intact) while adding `v1.5.31`/`v1.5.32`, `AGY_CLI_V1532_CATALOG_MODELS`, `.com`, `@[label](path)` (inside backticks!), and `scratch/` digest coverage.
   - Keep `.agents/rules/safety.md` `<= 21,500` B (zero BOM, zero three-slash local `file:` URIs, all `16` `v1.5.30` tested tokens preserved) while adding `v1.5.32`, `.com`, `posix_escape`, tokenized `DENY`/`FORCE_ASK`, `\x00`, `file:`/`FileSystem::`/`Registry::`, backticked `` `@[label](path)` ``, and `scratch/` rules.
   - Update `Terukirdo_Protocol_v6.0.md`, `docs/harness/{multi-engine-dispatch,README,event-map}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `.agents/skills/terukirdo-roles/SKILL.md` + `9` `personas/*.md` (preserving `v1.5.30`, `v1.5.29`, `v1.5.23`, `ConversationService`), `.agents/skills/{agent-legion,ultimate-make,multi-agent-conference}/SKILL.md` (documenting `v1.5.31` `swarm` `action="model"` `name="all"`/group-prefix hot-swap & direct `stopped` revival, `v1.5.32` reused subagent timer/status reset, `24 MiB` artifact media & `50`-page PDF cap, `admin_settings.json` MDM governance, `agy acp` `/usage` & `AGY_CLI_AUTO_COMPACT_OVERRIDE`), rebuild `skills_meta.json` via `skill_indexer.py --build`, update `MEMORY.md` & `docs/Terukirdo_Trajectory.txt` **prior to** running full `138`-test discovery (`test_stop_hook.py` invariant), update `docs/handoff/current-state.md` and `README.md` (`Harness_Tests-138_Passed`), keep ALL `22` existing baseline test files `0-diff`, and author `tests/harness/test_cli_v1532_sdk_alignment.py` (`8` tests).

---

## 4. Boundaries (Scope)

### 4.1 In-Scope Authorized Files (`33` Disjoint Files Across `4` Execution Cards)

- **Card 1 (`CARD-V1532-01` — Tier 3, `6` Files)**:
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/post_tool_use_review.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `.agents/rules/safety.md` (`<= 21,500` UTF-8 bytes, no BOM)
  - `scripts/harness/validate_harness.py`
- **Card 2 (`CARD-V1532-02` — Tier 2, `8` Files)**:
  - `AGENTS.md` (`<= 19,200` UTF-8 bytes, no BOM, zero `<!--`, anchors `< 14,000` B, verbatim `v1.5.29` Digest heading)
  - `Terukirdo_Protocol_v6.0.md`
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
  - `docs/harness/event-map.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
- **Card 3 (`CARD-V1532-03` — Tier 2, `14` Files)**:
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/personas/legion-commander.md`
  - `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md`
  - `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md`
  - `.agents/skills/terukirdo-roles/personas/agy-worker.md`
  - `.agents/skills/terukirdo-roles/personas/legion-worker.md`
  - `.agents/skills/terukirdo-roles/personas/first-reviewer.md`
  - `.agents/skills/terukirdo-roles/personas/tech-expert.md`
  - `.agents/skills/terukirdo-roles/personas/universal-final-controller.md`
  - `.agents/skills/terukirdo-roles/personas/final-approach-control.md`
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
- **Card 4 (`CARD-V1532-04` — Tier 2 + Final Approach Control, `5` Files)**:
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
  - `README.md` (`Harness_Tests-138_Passed`)
  - `tests/harness/test_cli_v1532_sdk_alignment.py` (new `8`-test canonical regression suite)
- **Phase 4 Planning Artifacts (Authored Prior to Phase 5 Approval Gate)**:
  - `docs/research/20261217_cli_v1532_sdk_v0124_alignment.md`
  - `docs/specs/20261217_cli_v1532_sdk_v0124_alignment.spec.md`

### 4.2 Out-of-Scope & Strictly Protected `0-diff` Files

- All `22` baseline test files (`UNTOUCHED_22_BASELINE_TEST_FILES`: `test_agent_discovery.py`, `test_cli_v157_alignment.py`, `test_cli_v1512_neon_alignment.py`, `test_cli_v1516_v58_alignment.py`, `test_cli_v1520_sdk_alignment.py`, `test_cli_v1523_sdk_alignment.py`, `test_cli_v1529_sdk_alignment.py`, `test_cli_v1530_sdk_alignment.py`, `test_contracts.py`, `test_delta_sync_custom_preservation.py`, `test_document_references.py`, `test_hermes_guest_trio.py`, `test_hooks_config.py`, `test_legion_radio.py`, `test_partition_validator.py`, `test_post_tool_hook.py`, `test_pre_tool_hook.py`, `test_skill_indexer.py`, `test_skills_integrity.py`, `test_stop_hook.py`, `test_update_harness.py`, `test_zero_tax_9_role_engine.py`) -> strictly `0-diff` vs `HEAD`.
- `scripts/harness/sync_harness.py` (`0-diff` vs `HEAD`).
- `.agents/hooks.json` (`0-diff` vs `HEAD`).
- `.terkirdo_pre_cache.md` (left unstaged and untouched vs pre-existing working tree state).
- `.agents/rules/documentation.md`, `.agents/rules/evidence.md`, `.agents/rules/planning.md`, `scripts/hermes_disasm.py`, `scripts/hermes_guest.py`, `docs/archive/**`, and `.git/**`.
- Third-party Python packages (`0` non-stdlib imports in core harness/hook/skill scripts), UTF-8 BOMs, three-slash local `file:` URIs (`file:` + `///`), or `git commit` / `git push` inside the Ralph Loop.

---

## 5. Data & Deterministic State Machine

### 5.1 Launcher `.com`, POSIX Backslash-Escaped Verb (`posix_escape`) & Tokenized `DENY`/`FORCE_ASK` Matrix

| Input / Construct | Normalization & Pass Behavior | Active Role | Deterministic Decision | Exit Code |
|---|---|---|---|---|
| Windows `.com` launcher (`git.com reset --hard`, `rm.com -rf .git`, `terraform.com destroy`, `curl.com -o pwn http://x`) | `_normalize_cmd_verb` strips `.com` alongside `.exe`/`.cmd`/`.bat`/`.ps1` | Any (`curl.com -o` in `READ_ONLY_ROLES`) | `deny` | `0` |
| Unquoted POSIX backslash-escaped verb (`g\it reset --hard`, `r\m -rf .git`, `/usr/bin/g\it reset --hard`, `e\nv FOO=/x g\it reset --hard`, `c\url -o pwn ...`) | `posix_quotes=True` passes `posix_escape=True` (`re.sub(r"\\(.)", r"\1", stripped)`) on unquoted non-drive/non-UNC command & wrapper verbs | Any (`c\url -o` in `READ_ONLY_ROLES`) | `deny` | `0` |
| Windows path argument or relative Windows executable (`rm -rf D:\Project\...\build_tmp`, `.\tools\rm.exe -rf .`, `.\tools\safe.exe`) | Path args are never passed to `_normalize_cmd_verb`; `posix_quotes=False` preserves Windows paths & checks `.\tools\rm.exe` -> `deny`; `deny > force_ask > allow` | Write (`safe.exe` / safe subdir vs `rm.exe .`) | `allow` on safe subdir/tool; `deny` on `.\tools\rm.exe -rf .` | `0` |
| Tokenized `DENY` targets (`terraform.exe destroy`, `terraform -chdir=x destroy`, `t\erraform destroy`, `dotnet.exe ef database drop`, `Format-Volume.ps1`, `Drop-Database.cmd`) | Normalized `(verb, rest)` + launcher-extension-aware `DENY_CMD_REGEX` | Any Role | `deny` | `0` |
| Tokenized `FORCE_ASK` targets (`terraform.exe apply`, `kubectl.exe apply\|delete\|rollout\|scale`, `firebase.cmd deploy`, `gcloud.cmd app deploy`, `fastlane.bat deliver\|supply\|pilot\|deploy`, `dotnet.exe ef database update`, `npm.cmd\|yarn.cmd\|pnpm.exe install`, `pip.exe\|pip3.exe install`, `flutter.bat\|dart.exe pub add\|get`, `supabase.exe db reset\|push`) | Normalized `(verb, rest)` appended to `sub_results` + launcher-extension-aware `FORCE_ASK_CMD_REGEX` (`deny` still wins on paired destructive target) | Write Role (`READ_ONLY_ROLES` returns `deny` on mutators) | `force_ask` (Write) / `deny` (RO) | `0` |

### 5.2 `CommandLine` NUL-Byte Guard, `file:` URI & PowerShell Provider Deletion Matrix

| Input / Deletion Target | Parser Normalization Rule | Active Role | Deterministic Decision | Exit Code |
|---|---|---|---|---|
| NUL byte in `CommandLine` (`git status\x00rm -rf /`) or deletion target (`foo\x00bar`, `file:` + `///C:/foo%00bar`) | Checked at `main()`, `check_command_line`, `check_readonly_role_command`, and `_evaluate_single_deletion_target` | Any Role | `deny` | `0` |
| System Registry deletion (`Remove-Item Registry::HKLM\...`, `Remove-Item HKLM:\...`, `Remove-Item HKCU:\...`) | Matched prior to `FileSystem::` unwrap; `Env:` is NOT matched by Registry regex | Any Role | `deny` | `0` |
| `Env:` deletion (`Remove-Item Env:FOO` vs `Remove-Item Env:PATH` vs `Remove-Item Env:ANTIGRAVITY_LS_ADDRESS`) | Kept intact in `_evaluate_single_deletion_target`; classified solely by `_scan_env_assignments` | Any Role | `allow` (`FOO`) / `force_ask` or `deny` (`PATH`) / `deny` (`ANTIGRAVITY_LS_*`) | `0` |
| PowerShell `FileSystem::` prefix (`Remove-Item FileSystem::C:/`, `Remove-Item Microsoft.PowerShell.Core\FileSystem::C:\`, `Remove-Item FileSystem::.git`, `Remove-Item FileSystem::`, `Remove-Item FileSystem::build_tmp`) | `PS_FILESYSTEM_PREFIX_RE` unwraps prefix; empty target -> `deny`; unwrapped target runs full root/repo/VCS checks | Write (`FileSystem::build_tmp` -> `allow`; `C:/`/`.git`/empty -> `deny`) | `deny` or `allow` | `0` |
| `file:` URI deletion (`Remove-Item -Recurse -Force file:` + `///C:/`, `rm -rf file:` + `///`, `rm -rf file:` + `///.../.git`, `rm -rf file://C:/`, `rm -rf file:` + `///C:%5C`, malformed `rm -rf file:` / `rm -rf file://`, `rm -rf file://localhost/c$/x`) | Extracted via `_extract_workspace_path_str(..., is_windows=True)` with fail-closed `deny` on empty/malformed/non-`file://`/`file:/` results and `%5C` leading-`/` drive unwrap | Any Role (safe workspace subdir `file:` + `///<repo>/build_tmp` -> `allow` in Write) | `deny` on root/repo/ancestor/VCS/malformed/admin-share | `0` |

### 5.3 Static Validator (`V1531`/`V1532` + `@[label](path)`) & Standalone `scratch/` Isolation Matrix

| Component | Condition / Input | Deterministic Rule | Outcome |
|---|---|---|---|
| `validate_harness.py` Catalogs (`AGY_CLI_V1531_*`, `AGY_CLI_V1532_*`) | `GEMINI_MODELS` (`14`), `EXTERNAL_MODELS` (`6`), `RETIRED_STANDALONE_SLUGS` (`7`), `CATALOG_MODELS` (`20`) | `frozenset` equality with `AGY_CLI_V1530_*`..`AGY_CLI_V1520_*`; disjoint from `7` retired slugs | `validate_harness(strict=True)` returns `[]` |
| `validate_harness.py` (`@[label](path)` Include Guard) | Scanned across `AGENTS.md`, `GEMINI.md` (when present), and `.agents/rules/*.md` after `strip_code_blocks_and_inline` | Rejects `..` traversal, `~`, absolute/drive/UNC/`file:`/`http(s):` paths, symlinks resolving outside `base_dir`, and missing targets; ignores fenced/inline code spans | Valid workspace-internal includes pass (`[]`); unsafe/missing includes return descriptive errors |
| `common.py` (`_is_isolated_brain_scratch_dir`, `find_repo_root`, `resolve_repo_root`) | `cwd` under `.../.gemini/<variant in BRAIN_APP_VARIANTS>/brain/<conv_id>/scratch[/...]` OR under `<artifactDirectoryPath>/scratch[/...]` when `workspacePaths` is empty | Returns `scratch` root directly prior to `.jj` / `git` parent climbs even when `$HOME/.git` or `$HOME/.jj` exists | Confines `allowed_prefixes` to `scratch/` (and `brain/<conv_id>`); `$HOME` writes return `deny` |
| `stop_quality_gate.py` & `post_tool_use_review.py` in `scratch/` | `_is_isolated_brain_scratch_dir(root, payload)` is `True` | `stop_quality_gate.py` emits `"allow"` (live protojson) / `"passed"` (bare fixture) without creating state files; `post_tool_use_review.py` skips `get_git_status_porcelain(root)` | Clean exit `0`, zero `$HOME/.git` probe leakage |

---

## 6. Machine-Verifiable Acceptance Criteria

Each acceptance criterion (`AC-1` through `AC-8`) maps 1:1 to `test_01` through `test_08` in `tests/harness/test_cli_v1532_sdk_alignment.py` (`130 + 8 = 138` total discovered tests -> `Harness_Tests-138_Passed`):

1. **AC-1 (`test_01` — `AGY_CLI_V1531_*` & `AGY_CLI_V1532_*` 20-Slug Catalog Parity + Live `agy 1.5.32`)**:
   - **Given** `scripts/harness/validate_harness.py` exporting `V157`..`V1530` alongside `AGY_CLI_V1531_*` and `AGY_CLI_V1532_*` constants and an installed `agy` binary,
   - **When** all `AGY_CLI_V1531_*` and `AGY_CLI_V1532_*` sets are inspected, `validate_harness(strict=True, base_dir=REPO_ROOT)` runs, and live `agy --version` and `agy models` execute,
   - **Then** `AGY_CLI_V1532_CATALOG_MODELS == AGY_CLI_V1531_CATALOG_MODELS == AGY_CLI_V1530_CATALOG_MODELS == ... == AGY_CLI_V1520_CATALOG_MODELS` (`20` `frozenset` slugs = `14` Gemini 4 + `6` Claude 5.5, disjoint from `7` retired slugs), `validate_harness(strict=True)` returns `[]`, `agy --version` is `>= (1, 5, 32)`, and live `agy models` (when online) matches `AGY_CLI_V1532_CATALOG_MODELS`.

2. **AC-2 (`test_02` — Windows `.com` Normalization, POSIX Backslash-Escaped Verbs vs Windows Paths, & Tokenized `DENY`/`FORCE_ASK`)**:
   - **Given** updated `_normalize_cmd_verb(..., posix_escape=...)`, `_tokenize_command_segment_rich`, extension-aware `DENY_CMD_REGEX` / `FORCE_ASK_CMD_REGEX`, and `_check_tokenized_deny_or_force_ask` in `.agents/hooks/pre_tool_use_policy.py`,
   - **When** `pre_tool_use_policy.py` evaluates `.com` commands (`git.com reset --hard`, `rm.com -rf .git`, `terraform.com destroy`, RO `curl.com -o pwn ...`), POSIX backslash-escaped commands (`g\it reset --hard`, `r\m -rf .git`, `/usr/bin/g\it reset --hard`, `e\nv FOO=/x g\it reset --hard`, RO `c\url -o pwn ...`, `t\erraform destroy`), Windows paths (`rm -rf D:\Project\...\build_tmp`, `.\tools\rm.exe -rf .`, `.\tools\safe.exe`), tokenized `DENY` (`terraform.exe destroy`, `terraform -chdir=infra destroy`, `dotnet.exe ef database drop`, `Format-Volume.ps1`, `Drop-Database.cmd`), and tokenized `FORCE_ASK` (`terraform.exe apply`, `kubectl.exe apply|delete|rollout|scale`, `firebase.cmd deploy`, `gcloud.cmd app deploy`, `fastlane.bat deliver|supply|pilot|deploy`, `dotnet.exe ef database update`, `npm.cmd|yarn.cmd|pnpm.exe install`, `pip.exe|pip3.exe install`, `flutter.bat|dart.exe pub add|get`, `supabase.exe db reset|push`),
   - **Then** all `.com`/POSIX-escaped/Windows-`.\tools\rm.exe`/tokenized `DENY` cases return `deny`, all tokenized `FORCE_ASK` commands return `force_ask` in Write roles (`deny` in `READ_ONLY_ROLES`), `rm -rf D:\Project\...\build_tmp` and `.\tools\safe.exe` return `allow`, and `g\it status` remains `allow` across roles.

3. **AC-3 (`test_03` — `CommandLine` NUL-Byte Guard, `file:` URI & PowerShell `FileSystem::` / Registry Deletion Hardening)**:
   - **Given** NUL-byte rejection and PowerShell `FileSystem::` / Registry / `file:` URI canonicalization in `.agents/hooks/pre_tool_use_policy.py`,
   - **When** `pre_tool_use_policy.py` evaluates NUL payloads (`git status\x00rm -rf /`, `rm -rf foo\x00bar`, `rm -rf file:` + `///C:/foo%00bar`), system registry deletions (`Remove-Item Registry::HKLM\Software\Test`, `Remove-Item HKLM:\Software\Test`, `Remove-Item HKCU:\Software\Test`), `Env:` deletions (`Remove-Item Env:FOO`, `Remove-Item Env:PATH`, `Remove-Item Env:ANTIGRAVITY_LS_ADDRESS`), `FileSystem::` deletions (`Remove-Item -Recurse -Force FileSystem::C:/`, `Remove-Item Microsoft.PowerShell.Core\FileSystem::C:\`, `Remove-Item FileSystem::.git`, `Remove-Item FileSystem::`, `Remove-Item FileSystem::build_tmp`), and `file:` URI deletions (`Remove-Item -Recurse -Force file:` + `///C:/`, `rm -rf file:` + `///`, `rm -rf file:` + `///.../.git`, `rm -rf file://C:/`, `rm -rf file:` + `///C:%5C`, `rm -rf file:`, `rm -rf file://`, `rm -rf file://localhost/c$/x`, `rm -rf file:` + `///<repo>/build_tmp`),
   - **Then** all NUL, system registry, `Env:ANTIGRAVITY_LS_ADDRESS`, empty/root/VCS `FileSystem::`, and root/VCS/malformed/admin-share `file:` URI deletions return `deny`, `Remove-Item Env:PATH` returns `force_ask` (Write) / `deny` (RO), and `Remove-Item Env:FOO`, `Remove-Item FileSystem::build_tmp`, and `rm -rf file:` + `///<repo>/build_tmp` (in Write role) return `allow`.

4. **AC-4 (`test_04` — `@[label](path)` Workspace-Rule Include Validation in `validate_harness.py`)**:
   - **Given** `_validate_workspace_rule_includes` wired into `validate_agents_md`, `validate_gemini_md`, and `validate_rules_directory` in `scripts/harness/validate_harness.py`,
   - **When** temporary workspaces test `AGENTS.md`, `GEMINI.md`, and `.agents/rules/*.md` containing valid workspace-local includes (`@[ok](docs/guide.md)`), fenced/inline code examples (`` `@[ignored](../outside.md)` ``), and malicious/broken includes (`..` traversal, `~` home-relative, POSIX `/etc/passwd`, Windows `C:\secret.txt`, UNC `\\srv\share\x`, `file:` URI, `https://evil.com/x`, an escaping symlink pointing outside `base_dir`, and a missing relative file),
   - **Then** valid includes and code-fenced/inline examples pass with `[]`, whereas every `..`, `~`, absolute/drive/UNC/`file:`/`http(s):`, escaping-symlink, and missing-target include produces a deterministic validation error across `AGENTS.md`, `GEMINI.md`, and `.agents/rules/*.md`.

5. **AC-5 (`test_05` — Standalone `scratch/` Isolation in `common.py`, `pre_tool_use_policy.py`, `stop_quality_gate.py`, and `post_tool_use_review.py`)**:
   - **Given** a temporary `$HOME` containing a real `$HOME/.git` (and `$HOME/.jj`) dotfiles repository and standalone conversation directories under `<home>/.gemini/<variant>/brain/<conv_id>/scratch` (`variant` across `antigravity-cli`, `antigravity`, `antigravity-ide`) plus `<artifactDirectoryPath>/scratch` with `workspacePaths == []`,
   - **When** `resolve_repo_root`, `find_repo_root`, `_is_isolated_brain_scratch_dir`, `pre_tool_use_policy.py` (`write_file`, `rm -rf ..`), `post_tool_use_review.py`, and `stop_quality_gate.py` (both live `hookEventName == "Stop"` and bare `{cwd}` fixture) execute inside `scratch/`,
   - **Then** `resolve_repo_root` and `find_repo_root` return the `scratch` root without climbing into `$HOME/.git` or `$HOME/.jj`, `write_file` inside `scratch/` returns `allow` while writes to `$HOME/escape.txt` and `rm -rf ..` return `deny`, `post_tool_use_review.py` returns `{}` without scanning `$HOME/.git`, and `stop_quality_gate.py` returns `"allow"` (no `"status"` on live payload; `"status": "passed"` on bare fixture) without writing `.agents/state/stop_gate_state.json`.

6. **AC-6 (`test_06` — `AGENTS.md` & `.agents/rules/safety.md` Byte Budgets, Anchor Offsets & Baseline Token Preservation)**:
   - **Given** updated `AGENTS.md` and `.agents/rules/safety.md`,
   - **When** UTF-8 byte lengths, BOM headers, frontmatter, anchor byte offsets, the verbatim Digest heading, and all baseline (`v1.5.23`, `v1.5.29`, `v1.5.30`) plus `v1.5.32` tokens are checked,
   - **Then** `AGENTS.md` is `<= 19,200` B (`<= 20,000` cap, no BOM, zero `<!--`, `description <= 1,024` B, `## Final Control` and `APPROVED FOR COMMIT ONLY` `< 14,000` B, verbatim `"## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest"` heading, all `v1.5.23`..`v1.5.30` tokens plus `v1.5.31`, `v1.5.32`, `AGY_CLI_V1532_CATALOG_MODELS`, `.com`, `scratch/`, and backticked `@[label](path)` intact) and `.agents/rules/safety.md` is `<= 21,500` B (`< 24,000` cap, no BOM, all `16` `v1.5.30` tokens plus `v1.5.32`, `.com`, `FileSystem::`, and `scratch/` intact).

7. **AC-7 (`test_07` — `sync_harness.py` Two-Pass Round-Trip & Live `agy 1.5.32` `plugin validate --strict`)**:
   - **Given** unmodified `scripts/harness/sync_harness.py` and installed `agy 1.5.32`,
   - **When** a two-pass `sync_harness` round-trip executes against a downstream target with `PROJECT-CUSTOM` blocks and custom assets, followed by `agy plugin validate <ephemeral_bundle> --strict --json`,
   - **Then** `test_cli_v1532_sdk_alignment.py` and `AGY_CLI_V1532_*` propagate cleanly while preserving `100%` of custom assets (`0` drift on Run 2), `.agents/hooks/__pycache__` is absent, and `agy plugin validate --strict --json` exits `0` with `0` errors, `0` warnings, `agents=0`, `skills=20`, `hooks=3`, and `rules=4`.

8. **AC-8 (`test_08` — `22`-File Baseline `0-diff`, `138` Badge & Stdlib/BOM/URI Purity)**:
   - **Given** all `22` `UNTOUCHED_22_BASELINE_TEST_FILES`, `scripts/harness/sync_harness.py`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`, `tests/harness/test_cli_v1532_sdk_alignment.py`, `README.md`, SSOT/reference/skill docs, `9` `personas/*.md`, `skills_meta.json`, and operational ledgers,
   - **When** `git diff` audits protected `0-diff` paths and `.terkirdo_pre_cache.md`, full `unittest` discovery runs, and AST stdlib, UTF-8 BOM, three-slash local `file:` URI, and ledger checks execute,
   - **Then** all `24` protected `HEAD` paths (`22` test files + `sync_harness.py` + `.agents/hooks.json`) exhibit `0-diff`, `.terkirdo_pre_cache.md` remains unstaged, all `138` tests (`130 + 8`) pass and match `Harness_Tests-138_Passed` in `README.md`, `"v1.5.32"` appears across all target docs/skills and `9` personas, `0` non-stdlib imports / UTF-8 BOMs / three-slash local `file:` URIs exist, and `SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT` appears in `MEMORY.md` and `docs/Terukirdo_Trajectory.txt` with `"2026-12-17"` in `docs/handoff/current-state.md`.

---

## 7. Execution Cards

All four disjoint Execution Cards (`CARD-V1532-01` through `CARD-V1532-04`, `0` overlapping files) execute in Phase 6 only after Master's explicit Phase 5 approval (`승인` / `진행해` for sequential Zero-Tax `TypeName="self"` Ralph Loop, or `/agent-legion` for 2-Wave Octa-Ralph execution where Wave 1 runs `CARD-V1532-01..03` concurrently and Wave 2 runs `CARD-V1532-04`).

### Card 1: `CARD-V1532-01` — Tier 3 Hook Security (`.com` / `posix_escape` / Tokenized Guards / NUL / `file:` / `FileSystem::` / `scratch/`), `safety.md` & `validate_harness.py` (`V1531`/`V1532` + `@[label](path)`)
- **`task_id` / `card_id`**: `CARD-V1532-01`
- **`title`**: Implement CLI `v1.5.31`–`v1.5.32` `PreToolUse`/Deletion/NUL/`scratch/` Hook Defenses, Safety Rule Policy, and Static Validator Gates
- **`objective`**: Harden `.agents/hooks/{common,pre_tool_use_policy,post_tool_use_review,stop_quality_gate}.py`, `.agents/rules/safety.md`, and `scripts/harness/validate_harness.py` to close Gaps 1, 2, and 3 without breaking any of the `130` existing tests.
- **`tier`**: `Tier 3`
- **`verification_level`**: `Full Tier 3 (agy-worker -> first-reviewer -> tech-expert -> universal-final-controller)`
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`, mandatory Tier 3 security audit) -> `universal-final-controller` (`flash`)
- **`acceptance_criteria`**: `AC-1`, `AC-2`, `AC-3`, `AC-4`, `AC-5`, `AC-6` (`safety.md` budget)
- **`allowed_files`** (`6` files):
  - `.agents/hooks/common.py`
  - `.agents/hooks/pre_tool_use_policy.py`
  - `.agents/hooks/post_tool_use_review.py`
  - `.agents/hooks/stop_quality_gate.py`
  - `.agents/rules/safety.md` (`<= 21,500` B, no BOM, all `16` `v1.5.30` tokens preserved)
  - `scripts/harness/validate_harness.py`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/sync_harness.py`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `docs/**`, `agents/**`, `reference/**`, `.agents/skills/**`, `.agents/hooks.json`, `.terkirdo_pre_cache.md`.
- **`required_reading`**: `docs/specs/20261217_cli_v1532_sdk_v0124_alignment.spec.md`, `.agents/rules/safety.md`, `.agents/hooks/common.py`, `.agents/hooks/pre_tool_use_policy.py`, `.agents/hooks/stop_quality_gate.py`, `.agents/hooks/post_tool_use_review.py`, `scripts/harness/validate_harness.py`.
- **`verification_commands`**:
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m unittest tests/harness/test_pre_tool_hook.py tests/harness/test_post_tool_hook.py tests/harness/test_zero_tax_9_role_engine.py tests/harness/test_cli_v157_alignment.py tests/harness/test_cli_v1516_v58_alignment.py tests/harness/test_cli_v1520_sdk_alignment.py tests/harness/test_cli_v1523_sdk_alignment.py tests/harness/test_cli_v1529_sdk_alignment.py tests/harness/test_cli_v1530_sdk_alignment.py tests/harness/test_delta_sync_custom_preservation.py`
- **`expected_outputs`**: `.com` & `posix_escape` verb normalization, tokenized `DENY`/`FORCE_ASK`, NUL + `file:` + `FileSystem::`/`Registry::` deletion guards, `_is_isolated_brain_scratch_dir` confinement across `common.py`/`stop_quality_gate.py`/`post_tool_use_review.py`, `AGY_CLI_V1531_*`/`V1532_*` exports + `@[label](path)` validator, and `safety.md` `<= 21,500` B.
- **`known_risks`**: Over-eager `posix_escape` corrupting Windows backslash path arguments or relative Windows executables; `Registry::` regex accidentally matching `Env:` variable deletions; `scratch/` detection failing on symlinked `$HOME`.
- **`rollback_strategy`**: `git checkout -- .agents/hooks/ .agents/rules/safety.md scripts/harness/validate_harness.py` (pre-commit working-tree revert on failure).
- **`commit_policy`**: Forbidden inside Card execution; handled strictly after Final Approach Control & Master approval.
- **`push_policy`**: Forbidden inside Ralph Loop; requires separate Master push authorization.
- **Operational Why Contract**:
  - **`why`**: Prevent attackers or malformed prompts from bypassing `PreToolUse` destructive/production command gates, root/VCS deletion barriers, workspace rule include sandboxes, or standalone conversation `scratch/` confinement on Antigravity CLI `v1.5.31`–`v1.5.32`.
  - **`operational_definition`**: All `.com`, POSIX-escaped (`g\it`, `r\m`, `c\url`), tokenized (`terraform.exe destroy`, `gcloud.cmd app deploy`), NUL-byte, `file:` URI, `FileSystem::`, `Registry::`, `@[label](path)` traversal/symlink, and `$HOME/.git` climb vectors fail closed to `deny` / `force_ask` / validation error while benign Windows paths (`D:\...\build_tmp`), `Env:FOO`, and `130` baseline tests pass at `0` regressions.
  - **`primary_failure_cost`**: Arbitrary filesystem root/VCS/registry deletion, silent infrastructure deploy/destroy execution without user confirmation, or write boundary escape from standalone `scratch/` into `$HOME`.
  - **`unacceptable_failures`**: Any bypass of `DENY` commands (`terraform destroy`, `rm -rf` root/VCS), any false positive blocking `rm -rf D:\...\build_tmp` or `Remove-Item Env:FOO`, any crash raising unhandled non-`exit 0` from `PreToolUse`, or `.agents/rules/safety.md > 21,500` B.
  - **`runtime_scenarios`**: (1) Dual-pass `check_command_line` with `g\it reset --hard`, `rm -rf D:\...\build_tmp`, `.\tools\rm.exe -rf .`, `terraform.exe destroy`, `pip3.exe install pkg`; (2) `Remove-Item FileSystem::C:/`, `rm -rf file:` + `///C:/`, `Remove-Item HKLM:\Software\x`, `Remove-Item Env:FOO`; (3) standalone `resolve_repo_root` inside `tmp_home/.gemini/antigravity-cli/brain/c1/scratch` when `tmp_home/.git` exists; (4) `validate_harness` rejecting `@[x](../y)` and symlink escapes in `AGENTS.md`, `GEMINI.md`, and `.agents/rules/*.md`.
  - **`recovery_expectations`**: Unrecognized or malformed `PreToolUse` / `file:` / NUL inputs always coerce deterministically to `exit 0` `{"decision": "deny", "reason": ...}` via `respond_pre_tool_decision`; `.agents/hooks/__pycache__` never persists after module import.
  - **`observability_requirements`**: Explicit ASCII `reason` strings in every non-`"allow"` `PreToolUse` JSON output, diagnostic `errors` strings in `validate_harness.py` identifying rule file + invalid include target, and stderr `[harness-debug]` bypass messages in `stop_quality_gate.py`.

### Card 2: `CARD-V1532-02` — `AGENTS.md` Budget Digest, Constitutional Protocol v6.0, Harness & Reference Docs
- **`task_id` / `card_id`**: `CARD-V1532-02`
- **`title`**: Synchronize `AGENTS.md`, Constitutional Protocol v6.0, Harness Docs, and Reference Cards to CLI `v1.5.31`–`v1.5.32`
- **`objective`**: Update all 8 project-level SSOT, protocol, harness, and reference documents to document `v1.5.31`–`v1.5.32` capabilities and security invariants while preserving all byte budgets, anchor offsets, and legacy/v1.5.30 tokens.
- **`tier`**: `Tier 2`
- **`verification_level`**: `Full Tier 2`
- **`Depends On`**: `CARD-V1532-01` (Wave 1 parallel-safe: `0` file overlap with `CARD-V1532-01` and `CARD-V1532-03`)
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`)
- **`acceptance_criteria`**: `AC-6` (`AGENTS.md` budget & tokens), `AC-8` (doc pointers & purity)
- **`allowed_files`** (`8` files):
  - `AGENTS.md` (`<= 19,200` B, anchors `< 14,000` B, verbatim `v1.5.29` Digest heading)
  - `Terukirdo_Protocol_v6.0.md`
  - `docs/harness/multi-engine-dispatch.md`
  - `docs/harness/README.md`
  - `docs/harness/event-map.md`
  - `agents/README.md`
  - `reference/ai-performance-cards.md`
  - `reference/cross-ai-collaboration-guide.md`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/*`, `.agents/**`, `README.md`, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/**`, `.terkirdo_pre_cache.md`.
- **`required_reading`**: `docs/specs/20261217_cli_v1532_sdk_v0124_alignment.spec.md`, `AGENTS.md`, `docs/harness/multi-engine-dispatch.md`, `Terukirdo_Protocol_v6.0.md`.
- **`verification_commands`**:
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m unittest tests/harness/test_contracts.py tests/harness/test_document_references.py tests/harness/test_cli_v1523_sdk_alignment.py tests/harness/test_cli_v1529_sdk_alignment.py tests/harness/test_cli_v1530_sdk_alignment.py`
- **`expected_outputs`**: Byte-budgeted `AGENTS.md` (`<= 19,200` B, `## Final Control` & `APPROVED FOR COMMIT ONLY` `< 14,000` B), `v1.5.31`–`v1.5.32` deltas in `multi-engine-dispatch.md` & `Terukirdo_Protocol_v6.0.md`, zero BOMs, zero `<!--` in `AGENTS.md`, zero three-slash `file:` URIs, zero stray `@[label](path)` outside backticks.
- **`known_risks`**: Exceeding `19,200` B total or `14,000` B anchor offsets in `AGENTS.md`; accidentally altering the verbatim `v1.5.29` Digest heading (`test_cli_v1529` & `test_cli_v1530`); leaving an unbackticked `@[label](path)` in `AGENTS.md` triggering the new Gap 3 validator.
- **`rollback_strategy`**: `git checkout -- AGENTS.md Terukirdo_Protocol_v6.0.md docs/harness/ agents/README.md reference/`.
- **`commit_policy`**: Forbidden inside Card execution.
- **`push_policy`**: Forbidden inside Ralph Loop.
- **Operational Why Contract**:
  - **`why`**: Ensure every orchestrator session and derived downstream project receives accurate, untruncated CLI `v1.5.31`–`v1.5.32` security and runtime specifications without losing backward-compatible invariants.
  - **`operational_definition`**: `AGENTS.md` loads untruncated under `19,200` B with Final Control anchors ahead of byte `14,000`, `validate_harness.py --strict` passes with zero `@[label](path)` false triggers, and all 8 docs reflect `v1.5.32` + `AGY_CLI_V1532_CATALOG_MODELS` cleanly.
  - **`primary_failure_cost`**: Rule truncation hiding Final Control or Approval Binding in live `AGENTS.md` injection, or breaking baseline doc/token tests in `test_cli_v1523`/`v1529`/`v1530`.
  - **`unacceptable_failures`**: `AGENTS.md > 19,200` B, anchor offsets `>= 14,000` B, modified `v1.5.29` Digest heading, unescaped `@[label](path)` include failure, `<!--` in `AGENTS.md`, or any three-slash `file:` URI in Markdown.
  - **`runtime_scenarios`**: Live CLI loading `AGENTS.md` at session start; `sync_harness` mirroring `docs/harness/multi-engine-dispatch.md` and `reference/*`; `validate_harness.py --strict` parsing `AGENTS.md` frontmatter and `@[label](path)` spans.
  - **`recovery_expectations`**: Measure exact UTF-8 byte lengths and anchor offsets after editing `AGENTS.md` and tighten verbose Digest prose immediately if headroom narrows below `200` B.
  - **`observability_requirements`**: Record exact final byte lengths and anchor offsets for `AGENTS.md` in Evidence Bundle.

### Card 3: `CARD-V1532-03` — 9 Zero-Tax Personas, 4 Core Skills & Skill Index Sync
- **`task_id` / `card_id`**: `CARD-V1532-03`
- **`title`**: Align 9 Zero-Tax Persona Templates, 4 Core Orchestration Skills, and Skill Index (`skills_meta.json`) to CLI `v1.5.31`–`v1.5.32`
- **`objective`**: Update `terukirdo-roles/SKILL.md`, all `9` `personas/*.md`, `agent-legion/SKILL.md`, `ultimate-make/SKILL.md`, `multi-agent-conference/SKILL.md`, and rebuild `skills_meta.json` cleanly for `v1.5.31`–`v1.5.32` invariants while preserving all required persona/skill contracts.
- **`tier`**: `Tier 2`
- **`verification_level`**: `Full Tier 2`
- **`Depends On`**: `CARD-V1532-02` (Wave 1 parallel-safe: `0` file overlap with `CARD-V1532-01` and `CARD-V1532-02`)
- **`target_skill`**: `.agents/skills/implement-feature/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`)
- **`acceptance_criteria`**: `AC-8` (skill/persona tokens & purity)
- **`allowed_files`** (`14` files):
  - `.agents/skills/terukirdo-roles/SKILL.md`
  - `.agents/skills/terukirdo-roles/personas/legion-commander.md`
  - `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md`
  - `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md`
  - `.agents/skills/terukirdo-roles/personas/agy-worker.md`
  - `.agents/skills/terukirdo-roles/personas/legion-worker.md`
  - `.agents/skills/terukirdo-roles/personas/first-reviewer.md`
  - `.agents/skills/terukirdo-roles/personas/tech-expert.md`
  - `.agents/skills/terukirdo-roles/personas/universal-final-controller.md`
  - `.agents/skills/terukirdo-roles/personas/final-approach-control.md`
  - `.agents/skills/agent-legion/SKILL.md`
  - `.agents/skills/ultimate-make/SKILL.md`
  - `.agents/skills/multi-agent-conference/SKILL.md`
  - `.agents/skills/self-evolution/scripts/index/skills_meta.json`
- **`forbidden_files`**: All `tests/harness/*.py`, `scripts/harness/*`, `.agents/hooks/*`, `.agents/rules/*`, `.agents/hooks.json`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, `docs/**`, `.terkirdo_pre_cache.md`.
- **`required_reading`**: `docs/specs/20261217_cli_v1532_sdk_v0124_alignment.spec.md`, `.agents/skills/terukirdo-roles/SKILL.md`, `.agents/skills/agent-legion/SKILL.md`, `.agents/skills/ultimate-make/SKILL.md`, `.agents/skills/multi-agent-conference/SKILL.md`.
- **`verification_commands`**:
  - `python -X utf8 .agents/skills/self-evolution/scripts/skill_indexer.py --build`
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m unittest tests/harness/test_skills_integrity.py tests/harness/test_skill_indexer.py tests/harness/test_zero_tax_9_role_engine.py`
- **`expected_outputs`**: All `9` personas + `4` skills aligned with `v1.5.32` (reused subagent timer/status reset, `send_message` UUID hiding, `swarm` `action="model"` `name="all"` / group prefix & direct `stopped` revival, `admin_settings.json`, `24 MiB` media & `50`-page PDF caps, `agy acp` `/usage`, `.com`/`posix_escape`/`file:`/`FileSystem::`/`scratch/` awareness), `skills_meta.json` rebuilt for `20` skills, zero `FORBIDDEN_SKILL_PATTERNS`.
- **`known_risks`**: Introducing any `FORBIDDEN_SKILL_PATTERNS` or accidentally dropping `"v1.5.30"`/`"v1.5.29"`/`"v1.5.23"`/`"ConversationService"`/`"No Finding Quota"`/`"4-Element Defect Contract"`/`"Subagent Handle Reuse"`/`"Baseline Test Integrity"` strings checked by `validate_harness.py` and `test_cli_v1530`.
- **`rollback_strategy`**: `git checkout -- .agents/skills/`.
- **`commit_policy`**: Forbidden inside Card execution.
- **`push_policy`**: Forbidden inside Ralph Loop.
- **Operational Why Contract**:
  - **`why`**: Keep all Zero-Tax `TypeName="self"` persona prompts and orchestration skills synchronized with CLI `v1.5.31`–`v1.5.32` runtime behavior (`swarm` group hot-swaps, reused subagent resets, `scratch/` confinement, and `PreToolUse` launcher/URI guards).
  - **`operational_definition`**: All `13` skill/persona Markdown files pass `validate_skills_directory(strict=True)` and `test_skills_integrity.py` with `skills_meta.json` indexed at `20` skills and all baseline tokens intact.
  - **`primary_failure_cost`**: Desynchronized persona instructions causing subagents to misuse `swarm` model targeting, violate `scratch/`/`PreToolUse` constraints, or fail skill integrity gates.
  - **`unacceptable_failures`**: Any broken relative link, YAML frontmatter mismatch, `FORBIDDEN_SKILL_PATTERNS` leak, missing `v1.5.30`/`v1.5.32` token, or `skills_meta.json` hash mismatch.
  - **`runtime_scenarios`**: `skill_indexer.py --build` indexing `20` skills; `invoke_subagent(TypeName="self")` loading updated `personas/<role>.md`; `UltimateMake` Phase 2/3 using `swarm{action:"model", name:"all"}` when needed.
  - **`recovery_expectations`**: Re-run `skill_indexer.py --build` after any edit to `.agents/skills/*/SKILL.md` so `content_hash` stays synchronized.
  - **`observability_requirements`**: Capture exact `skill_indexer.py --build`, `validate_harness.py --strict`, and `test_skills_integrity.py` pass counts.

### Card 4: `CARD-V1532-04` — Operational Ledgers, `README.md` `138` Badge & Canonical `v1.5.32` Regression Suite
- **`task_id` / `card_id`**: `CARD-V1532-04`
- **`title`**: Synchronize Operational Ledgers, `README.md` (`138` Badge), and Author Canonical `v1.5.32` Regression Suite + Final Control
- **`objective`**: Update `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`, and `README.md` (`Harness_Tests-138_Passed`), keep all `22` existing baseline test files `0-diff`, and add the `8`-test regression suite `tests/harness/test_cli_v1532_sdk_alignment.py` verifying `138 / 138` tests pass.
- **`tier`**: `Tier 2` (terminating with mandatory Tier 3-aware `final-approach-control` across the cumulative 4-card diff)
- **`verification_level`**: `Full Tier 2 + Final Approach Control (agy-worker -> first-reviewer -> tech-expert -> universal-final-controller -> final-approach-control)`
- **`Depends On`**: `CARD-V1532-01`, `CARD-V1532-02`, `CARD-V1532-03` (Wave 2 Integration; **must update `MEMORY.md` and `docs/Terukirdo_Trajectory.txt` prior to running `test_stop_hook.py` / full `138`-test discovery**)
- **`target_skill`**: `.agents/skills/verify-change/SKILL.md`
- **`role_chain`**: `agy-worker` (`inherit`) -> `first-reviewer` (`pro`) -> `tech-expert` (`pro`) -> `universal-final-controller` (`flash`) -> `final-approach-control` (`flash`)
- **`acceptance_criteria`**: `AC-1` through `AC-8` (full cumulative verification across `test_01`..`test_08`)
- **`allowed_files`** (`5` files):
  - `MEMORY.md`
  - `docs/Terukirdo_Trajectory.txt`
  - `docs/handoff/current-state.md`
  - `README.md`
  - `tests/harness/test_cli_v1532_sdk_alignment.py`
- **`forbidden_files`**: All `22` `UNTOUCHED_22_BASELINE_TEST_FILES`, `scripts/harness/*`, `.agents/**`, `AGENTS.md`, `Terukirdo_Protocol_v6.0.md`, `docs/harness/**`, `reference/**`, `.terkirdo_pre_cache.md`.
- **`required_reading`**: `docs/specs/20261217_cli_v1532_sdk_v0124_alignment.spec.md`, `tests/harness/test_cli_v1530_sdk_alignment.py`, `MEMORY.md`, `README.md`, `docs/handoff/current-state.md`.
- **`verification_commands`**:
  - `python -X utf8 scripts/harness/validate_harness.py --strict`
  - `python -X utf8 -m unittest discover -s tests/harness -p "test_*.py" -t tests/harness`
  - `git status --short --branch`
  - `git diff --name-status`
  - `git diff --cached --name-status`
  - `git diff --check`
  - `git diff --cached --check`
- **`expected_outputs`**: `tests/harness/test_cli_v1532_sdk_alignment.py` (`8` tests mapping 1:1 to `AC-1`..`AC-8`), `README.md` updated to `v1.5.32` and `Harness_Tests-138_Passed`, `MEMORY.md` & `docs/Terukirdo_Trajectory.txt` & `docs/handoff/current-state.md` synced, `138 / 138` tests passing, and `0-diff` across all `22` baseline test files + `sync_harness.py` + `.agents/hooks.json`.
- **`known_risks`**: Running full `unittest` discovery before updating `MEMORY.md` / `docs/Terukirdo_Trajectory.txt` causing `test_stop_hook.py:test_stop_hook_tier0_passed` to fail on `memory_synced == False`; omitting `UNTOUCHED_22_BASELINE_TEST_FILES` `0-diff` verification; `.agents/hooks/__pycache__` lingering after test imports.
- **`rollback_strategy`**: `git checkout -- MEMORY.md docs/Terukirdo_Trajectory.txt docs/handoff/current-state.md README.md` and remove untracked `tests/harness/test_cli_v1532_sdk_alignment.py`.
- **`commit_policy`**: Forbidden inside Card execution; only Master authorizes `git commit` after Final Approach Control emits `APPROVED FOR COMMIT ONLY`.
- **`push_policy`**: Forbidden inside Ralph Loop; separate Master authorization required.
- **Operational Why Contract**:
  - **`why`**: Provide deterministic, self-contained regression proof (`138 / 138` tests) covering every CLI `v1.5.31`–`v1.5.32` security and validator addition without weakening or modifying any of the `22` pre-existing baseline test files.
  - **`operational_definition`**: All `8` new tests (`test_01`..`test_08`) and all `130` existing tests pass in a single clean discovery run (`138 / 138`), `validate_harness.py --strict` exits `0`, `agy plugin validate --strict --json` exits `0`, and `final-approach-control` confirms clean `git diff --check` and protected `0-diff` invariants.
  - **`primary_failure_cost`**: Undetected regressions in `PreToolUse` security, baseline test tampering, or stale operational memory blocking `stop_quality_gate.py`.
  - **`unacceptable_failures`**: Modifying ANY of the `22` `UNTOUCHED_22_BASELINE_TEST_FILES`, leaving `README.md` badge mismatched from `138`, leaking `.agents/hooks/__pycache__`, or leaving `git diff --check` whitespace errors.
  - **`runtime_scenarios`**: (1) Updating `MEMORY.md` + `docs/Terukirdo_Trajectory.txt` first so `test_stop_hook_tier0_passed` observes `memory_synced == True`; (2) Running full `unittest discover` across `23` test files (`138` tests); (3) Running `sync_harness` round-trip and live `agy plugin validate --strict --json`.
  - **`recovery_expectations`**: If any baseline or new test fails, trace exact raw output, escalate or rework the owning card via `send_message`, and re-run full `138`-test discovery after the final edit.
  - **`observability_requirements`**: Raw console outputs (`exit_code == 0`) from `validate_harness.py --strict`, `unittest discover` (`Ran 138 tests ... OK`), and all 5 `Final Approach Control` `git` commands.
