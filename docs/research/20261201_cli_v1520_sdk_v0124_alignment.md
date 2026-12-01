# Research Bundle: Antigravity CLI v1.5.20, Issue #1890 Server Revert & Python SDK v0.1.24 Alignment

- **Date**: 2026-12-01
- **Spec Reference**: `docs/specs/20261201_cli_v1520_sdk_v0124_alignment.spec.md`
- **Local Verified CLI Binary**: `agy --version` = `1.5.20` (Windows x64)
- **Primary Upstream Sources**:
  - Antigravity CLI GitHub Repository & Issues: https://github.com/google-antigravity/antigravity-cli
  - Issue `#1890` Custom-Agent Quota Usage & Official Revert (`2026-11-30T06:00:32Z`): https://github.com/google-antigravity/antigravity-cli/issues/1890
  - Issue `#1886` Safety Monitor Quota Consumption (`agy_tool_safety` / `sir_flash_lite` / `severe_internal_risks_agy`): https://github.com/google-antigravity/antigravity-cli/issues/1886
  - Antigravity Python SDK (`v0.1.24` Official Tag & Source): https://github.com/google-antigravity/antigravity-sdk-python
  - Antigravity Official Documentation: https://antigravity.google/docs

---

## 1. Local `agy 1.5.20` Runtime & Live 20-Slug Server Catalog Consolidation (`2026-12-01`)

Direct execution of `agy --version`, `agy models`, `agy changelog`, and `agy conversations --help` on the local host confirmed:

1. **CLI Version**: `1.5.20` (released `2026-11-29T03:17:42Z`, succeeding `1.5.19` released `2026-11-28T08:03:00Z`).
2. **Live `2026-12-01` Server-Side `agy models` Consolidation (`27 -> 20` Active Frontier Slugs — `AGY_CLI_V1520_CATALOG_MODELS`)**:
   - On `2026-12-01` (between `03:13 KST` and `10:06 KST`), Google's server-side `agy models` catalog RPC pruned 7 standalone CLI slugs (`gemini-4-argon-low|medium|high`, `gemini-3.8-flash-low|medium|high`, `gpt-oss-120b-medium`) and consolidated `AGY_CLI_V1520_CATALOG_MODELS` to **20 active frontier slugs** (while preserving legacy `AGY_CLI_V1516_CATALOG_MODELS` [27 slugs] and `GEMINI_CLI_V1512_CATALOG_MODELS` [20 Gemini slugs] constants in `validate_harness.py` for historical compatibility):
   - **14 Active Gemini 4 Slugs (`AGY_CLI_V1520_GEMINI_MODELS`)**:
     - `Gemini 4 Carbon`: `gemini-4-carbon-low`, `gemini-4-carbon-medium`, `gemini-4-carbon-high`
     - `Gemini 4 Neon`: `gemini-4-neon-low`, `gemini-4-neon-medium`, `gemini-4-neon-high`, `gemini-4-neon-xhigh`
     - `Orchestrator`: `gemini-pro-orchestrator`, `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator-argon`
     - `Gemini 4 Hydrogen`: `gemini-4-hydrogen-low`, `gemini-4-hydrogen-medium`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-xhigh`
   - **6 Active External Claude 5.5 Slugs (`AGY_CLI_V1520_EXTERNAL_MODELS`)**:
     - `claude-opus-5-5-low`, `claude-opus-5-5-medium`, `claude-opus-5-5-high`
     - `claude-sonnet-5-5-low`, `claude-sonnet-5-5-medium`, `claude-sonnet-5-5-high`
   - **Built-in Subagent `Model` Enum (`VALID_MODELS`) Unchanged**: Remains `{"inherit", "pro", "flash", "flash_lite"}`, with server-side wire tier resolution `inherit` -> parent slug, `pro` -> `gemini-4-hydrogen-tiered-xhigh` (conceptual Gemini 4 Argon slot), `flash` -> `gemini-4-hydrogen-tiered-high` (conceptual Gemini 3.8 Flash slot), and `flash_lite` -> `gemini-3.5-flash-lite` remaining 100% active.

---

## 2. Antigravity CLI `v1.5.19` & `v1.5.20` Feature Breakdown

### `v1.5.20` (`2026-11-29`)
1. **Conversation Storage Compaction (`agy conversations compact`)**:
   - Shrinks idle saved conversations on disk by deduplicating repeated turn metadata while preserving original files as backups (`--dry-run`, `--yes`/`-y`, `--undo`, `--delete-backups`).
   - `agy conversations list` reports backup disk usage; `agy conversations clean` deletes associated backups alongside removed conversations.
2. **Custom Model High-Reasoning Effort Codec (`xhigh`, `max`)**:
   - `customModels` entries and model URLs (`gemini-api://...`) now accept `xhigh` and `max` reasoning effort values via `--effort` and `thinkingLevel`.
   - `max` is mapped directly in the Gemini Developer API request codec rather than being rejected locally.
3. **ACP Cross-App Session Isolation (`agy acp` JSON-RPC `-32002`)**:
   - `agy acp` `session/list` hides conversations created by other applications (such as Antigravity Desktop App), and `session/load` / `session/resume` reject foreign-app sessions immediately with JSON-RPC error `-32002` instead of crashing later with `trajectory not found`.
4. **Headless `-p` / `stream-json` Unknown `--conversation` Strict Exit**:
   - Passing a non-existent `--conversation <id>` in `-p` or `--input-format stream-json` headless automation now exits immediately with a non-zero exit code (`conversation "<id>" not found`) instead of silently starting a fresh conversation with exit code `0`.
5. **Interactive UI Polish**:
   - `/config` groups multi-setting sections (`Editor Mode`, `Voice`) into `Settings > <Group>` sub-pages while keeping root-level search across nested items; inline terminal redraw preserves reprinted lines without resize.

### `v1.5.19` (`2026-11-28`)
1. **Conversation Lifecycle CLI (`agy conversations list | clean`)**:
   - Supports `--dry-run`, `--older-than`, `--keep-recent`, `--min-size`, and explicit conversation IDs, cleaning child subagent conversations alongside parent conversations.
2. **Quiet Session Auto-Resume During Background Tasks & Subagents**:
   - Sessions that become quiet while background tasks or subagents are still running now resume automatically instead of stalling indefinitely — directly hardening Terukirdo Tier 2/3 Ralph Loops and `/agent-legion` Octa-Ralph waves.
3. **Full-Screen Transcript Browser & Chat-Only Rewind**:
   - `Esc` twice on an empty prompt opens full-screen transcript search (`/`, `[`/`]`), and `r` rewinds a prior prompt into the input box without mutating workspace files.
4. **Explicit Sandbox Unavailable Diagnostics & ACP MCP Tool Output Fix**:
   - `-p --mode auto` and `/config` `Agent Mode` surface exact OS/AppArmor sandbox fallback reasons; `agy acp` includes MCP tool and file-read outputs cleanly without timestamp header leaks.

---

## 3. Upstream Post-Mortem on Issue `#1890` (`2026-11-30`) & Active Issue `#1886`

### 3.1 Issue `#1890` Server-Side Revert vs Structural Retention of `TypeName="self"`
- On `2026-11-30T06:00:32Z` (Comment #48 on `google-antigravity/antigravity-cli#1890`), Google Collaborator `@yaoshengzhe` confirmed:
  > *"We have reverted this change, no update required on your end. We will look into additional ways to curtail abuse, and continue to invite feedback."*
- **Why Terukirdo v6.0 Retains `TypeName="self"` + `terukirdo-roles` + 4-Layer `PreToolUse` Shield**:
  1. **Turn-1 KV Prefix Cache Economics (`6.4x` Lower Uncached Input Tokens)**: Even at `1.00x` quota parity, our `2026-11-29` empirical SQLite telemetry proved that `invoke_subagent(TypeName="self")` shares 100% of the Default Agent's system prompt and tool schema prefix, yielding **`13,506` cached tokens (`86.8%` cache hit, `$0.15/1M`) and only `2,062` uncached input tokens** on Turn 1, whereas `.agents/agents/*` custom agents incur **`13,223` uncached input tokens** (`6.4x` higher uncached prompt cost on spawn).
  2. **Future Anti-Abuse Policy Immunity**: Upstream explicitly stated *"We will look into additional ways to curtail abuse."* Keeping all 9 personas in `.agents/skills/terukirdo-roles/personas/<role>.md` over built-in `TypeName="self"` permanently insulates Terukirdo against future server-side custom-agent surcharges or rate limits.
  3. **Deterministic Hook Safety over Prompt-Only Trust**: Retaining the 4-Layer `PreToolUse` shield guarantees deterministic `transcript.jsonl` Read-Only enforcement and Cross-Model `Model` tier verification (`inherit` / `pro` / `flash`).

### 3.2 Issue `#1886` Client-Side Safety Monitor Quota Drain (Still Open on `v1.5.20`)
- Community and trace telemetry on `google-antigravity/antigravity-cli#1886` (verified across CLI `1.5.18`–`1.5.20` and Desktop `v2.36.0`) demonstrates a 3-stage client-side safety pipeline:
  - **Stage 1 (`agy_tool_safety`)**: Local rule matcher; returns `unsupported_tool` or risk triggers on complex shell pipelines, MCP calls, or large multi-step mutations.
  - **Stage 2 (`sir_flash_lite`)**: Synchronous client-side `streamGenerateContent` call billed to user quota; subject to `HTTP 429` throttling under burst tool calls.
  - **Stage 3 (`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar`)**: Escalated synchronous model audit resending up to ~300K uncached trajectory characters against the user's 5-hour/weekly quota pool.
- **Operational Countermeasure**: Strictly enforce Terukirdo's Single-Command / Python Batch Script execution discipline (avoiding chained `&&` / `;` shell pipelines and redundant micro-command bursts).

---

## 4. `google-antigravity` Python SDK `v0.1.24` Specification & Interoperability

Inspection of `google-antigravity/antigravity-sdk-python` (`pyproject.toml` version `0.1.24`, `requires-python = ">=3.10"`) establishes the canonical programmatic SDK surface aligned with CLI `v1.5.20`:

1. **Package & Core Dependencies**:
   - PyPI / GitHub Package: `google-antigravity==0.1.24` (`from google.antigravity import Agent, LocalAgentConfig, CapabilitiesConfig, LiteRTAgentConfig, BudgetConfig, RunCommandConfig, PreToolHookDecision, pre_tool, post_tool`).
   - Runtime Stack: `google-genai>=1.0`, `mcp>=1.0,<3.0`, `pydantic>=2.0`, `uvicorn>=0.46`, `websockets>=12.0`, `protobuf>=7.35` (optional `[otel]` OpenTelemetry exporters).
2. **Execution Backends (`LocalAgentConfig` & `LiteRTAgentConfig`)**:
   - **Gemini Developer API**: `GEMINI_API_KEY` or `LocalAgentConfig(api_key=...)`.
   - **Gemini Enterprise Agent Platform (formerly Vertex AI)**:
     - Express Mode: `LocalAgentConfig(vertex=True, api_key=...)` (`GOOGLE_GENAI_USE_VERTEXAI=true`).
     - Standard ADC Mode: `LocalAgentConfig(vertex=True, project=..., location=...)` (`GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`).
   - **Local / OpenAI-Compatible Models (`LiteRTAgentConfig`)**: Connects programmatic agents to local LiteRT or OpenAI-compatible endpoints (aligning with Terukirdo's local `Offrail-27B-12G` / Hermes ecosystem).
3. **Hook, Budget & Subagent Alignment with Terukirdo Harness**:
   - SDK `@pre_tool` (`PreToolHookDecision` supporting `deny`, `allow`, and `modified_args`) and `@post_tool` map 1:1 to `.agents/hooks/pre_tool_use_policy.py` and `.agents/hooks/post_tool_use_review.py`.
   - `on_compaction` lifecycle callback and `BudgetConfig` (`max_turns`, `max_tokens`, `StopReason`) complement CLI `v1.5.20` `AGY_CLI_AUTO_COMPACT_OVERRIDE` and `agy conversations compact`.
   - Subagent independent model selection and subagent-scoped custom tools map cleanly to Terukirdo's 3-Tier Cross-Model routing (`inherit` Spine, `pro` Argon Judge, `flash` Physical Gatekeeper) while keeping the Terukirdo template itself 100% zero-external-dependency Python stdlib.
