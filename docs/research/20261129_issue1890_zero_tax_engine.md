# Research & Empirical Benchmark Bundle: Antigravity CLI Issue #1890 Custom-Agent 4.00x Quota Multiplier & Zero-Tax `self` Carrier Architecture

- **Date**: 2026-11-29
- **Target Runtime**: Antigravity CLI `v1.5.18` (reproduced across `v1.5.17` ~ `v1.5.19`)
- **Primary Sources**:
  1. https://github.com/google-antigravity/antigravity-cli/issues/1890 (`[Bug]: agy acp --agent <custom-agent> consumes 4x Gemini quota per token in 1.5.17 vs 1.5.16`)
  2. https://github.com/google-antigravity/antigravity-cli/issues/1998 (`[Feedback]: Lack of transparency and blanket 4x quota multiplier on Custom Agents (.agents/agents/*)`)
  3. https://github.com/google-antigravity/antigravity-cli/issues/1886 (`[Bug]: agy CLI: when the background safety pre-check hits HTTP 429, every tool call is re-reviewed by a larger model`)
  4. https://antigravity.google/docs/subagents.md (Official Built-in vs Custom Subagents specification)
  5. https://antigravity.google/docs/skills.md (Progressive disclosure workspace skills specification)

---

## 1. Upstream Policy Change Confirmation (`#1890`)

On 2026-11-27T21:40:52Z, Google Collaborator `@yaoshengzhe` officially closed `google-antigravity/antigravity-cli#1890` as an intentional billing/quota policy change introduced in `v1.5.17`:

> *"This is intentional, not a regression. Conversations run by a custom agent (`.agents/agents/*`, plugin agents, and their subagents) are billed as custom-agent requests, which draw quota at a higher rate than the default agent. The default agent and built-in agents are unchanged. For the standard rate, run without `--agent` and put your instructions in rules (`AGENTS.md`/`GEMINI.md`) or skills."*

### Key Technical Implications
1. **Cascade Trajectory Flag (`agentScript=true`)**: Launching any custom agent from `.agents/agents/*` (either top-level via `--agent <name>` or as a subagent via `invoke_subagent(TypeName="<custom>")`) marks the server trajectory `agentScript=true` and applies an exact **`4.00x`** multiplier to Gemini 5-hour (`gemini-5h`) and weekly (`gemini-weekly`) quota deductions.
2. **Subtree Taint Propagation (`"and their subagents"`)**: Any subagent spawned underneath a custom orchestrator (`legion-commander` or `ralph-orchestrator` when defined in `.agents/agents/*`) inherits custom-agent billing across the entire child tree.
3. **Built-in Exemption (`agentScript=false`)**: Both the Default Agent (invoked without `--agent`) and Built-in Subagents (`self`, `research`, `browser`, `image-generator`) remain at the **`1.00x` standard quota rate**.

---

## 2. Live Local Empirical Verification on `agy 1.5.18` (2026-11-29)

Controlled experiments were executed on local Windows 11 (`agy 1.5.18`, model `gemini-4-neon-low`: `$3.00/1M` uncached input, `$0.15/1M` cache read, `$15.00/1M` total output) using `agy models` forced `doRefreshQuota(force=true)` server synchronization + `agy -p "/usage" --output-format json` (16-digit float precision) + SQLite `steps.metadata` protobuf token ledger verification.

### Experiment A: Top-Level `Default Agent` vs `Custom --agent`
| Trial | Trajectory Log Flag | Uncached Input | Output (incl. Thinking) | 1x API Cost | `gemini-5h` Delta | `gemini-weekly` Delta | API Work per `1%p` (5h) | Measured Multiplier |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `Default Agent` | `agentScript=false` | `15,373` | `1,914` | `$0.074829` | `-0.012469%p` | `-0.003117%p` | **`$6.0011`** | **`1.000x`** |
| `Custom --agent` | `agentScript=true` | `746` | `2,226` | `$0.035628` | `-0.023746%p` | `-0.005943%p` | **`$1.5003`** | **`3.999x` (`4.00x`)** |

### Experiment B: Isolated Full-Settlement Subagent Comparison (`invoke_subagent`)
Identical task delegated by Default Parent Agent: *"List the first 75 prime numbers, compute their exact sum, and write a 220-word detailed explanation of the Sieve of Eratosthenes and twin primes."* Each run waited `100s+` until three consecutive server-refreshed reads (`+25s/+76s/+100s` and `+39s/+77s/+115s`) matched identically.

| Subagent Carrier | Parent 1x Cost | Child Tokens (`uncached_in` / `cache_in` / `out`) | Child 1x Cost | Settled `gemini-5h` Delta | Settled `gemini-weekly` Delta | Billed USD Equiv (`Δ5h * $6`) | Effective Result |
|---|---:|---|---:|---:|---:|---:|---|
| **`TypeName="self"` (Built-in)** | `$0.072329` | `2,062` / **`13,506` (86.8% KV Cache Hit)** / `3,547` | `$0.061417` | **`-0.013912%p`** | **`-0.003475%p`** | **`$0.083470`** | **Zero Penalty + KV Cache Sharing** |
| **`TypeName="bench-custom-sub"` (`.agents/agents/*`)** | `$0.047132` | `13,223` / `8,824` / `4,334` | `$0.106003` | **`-0.079787%p`** | **`-0.019944%p`** | **`$0.478721`** | **Child `4.00x` (`5.74x` higher burn than `self`!)** |

### Key Empirical Findings
1. **5.74x Compounding Penalty on Custom Subagents**: `.agents/agents/*` subagents suffer both the `4.00x` quota multiplier (`$0.1060 * 4 = $0.4240`) AND prefix KV cache invalidation (`13,223` uncached input tokens vs `2,062` on `self`), consuming **`5.74x` more real quota (`0.079787%p` vs `0.013912%p`)** than `TypeName="self"` on identical work.
2. **`self` Beats `research` on Turn-1 KV Cache**: In our 5-way sweep, `TypeName="research"` had `0` Turn-1 cache read tokens (`9,539` uncached input) because its built-in system prompt differs from the parent Default Agent, whereas `TypeName="self"` achieved `13,506` cache-read tokens immediately on Turn 1.
3. **Secondary Issue `#1886` Mitigation**: Avoiding unnecessary compound shell chains (`&&`, `;`) reduces `sir_flash_lite` background monitor invocations and prevents fallback escalation to heavier safety review models on `HTTP 429`.
