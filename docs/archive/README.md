# Archive Directory

> [!WARNING]
> **DO NOT USE AS CONTEXT / 메인 컨텍스트 포함 금지**

이 디렉토리는 과거의 규정, 프로토콜, 구조체 등을 보존하기 위해 존재하는 기록 보관소입니다.
테르키르도(에이전트)를 비롯한 어떠한 LLM도 현재 워크스페이스의 작동 규칙이나 SSOT(Single Source of Truth)를 파악할 목적으로 이 폴더의 문서를 참조하거나 메인 컨텍스트에 포함해서는 안 됩니다.

이곳에 있는 문서들은 더 이상 유효하지 않은 폐기된 규칙이므로, 오직 "과거에는 이랬다"는 역사적 기록 및 성장의 증거로서만 열람해야 합니다.

## Archived Protocol Versions

- `Terukirdo_Protocol_v5.2.md`
- `Terukirdo_Protocol_v5.3.md`
- `Terukirdo_Protocol_v5.4.md`
- `Terukirdo_Protocol_v5.5.md`
- `Terukirdo_Protocol_v5.6.md`
- `Terukirdo_Protocol_v5.7.md`
- `Terukirdo_Protocol_v5.8.md`
- [`Terukirdo_Protocol_v6.0.md`](./Terukirdo_Protocol_v6.0.md) — `Terukirdo Protocol v6.0 Final` (superseded by root [`Terukirdo_Protocol_v6.1.md`](../../Terukirdo_Protocol_v6.1.md))

## Archived V2 Draft Specs (Retired from root `docs/` in v6.1)

`v2_specs/` 디렉토리는 2026-08 작성된 V2 초안 스펙·기획 문서 6종을 보존하는 역사적 기록물이며, Terukirdo Protocol v6.1 승격과 함께 루트 `docs/`에서 퇴역했습니다.

- [`01_MCP_Security_Middleware.md`](./v2_specs/01_MCP_Security_Middleware.md)
- [`02_Memory_Scape.md`](./v2_specs/02_Memory_Scape.md)
- [`03_Predictive_Sync.md`](./v2_specs/03_Predictive_Sync.md)
- [`04_Ralph_Loop_Integration.md`](./v2_specs/04_Ralph_Loop_Integration.md)
- [`V2_Architecture_Spec.md`](./v2_specs/V2_Architecture_Spec.md)
- [`V2_Implementation_Plan.md`](./v2_specs/V2_Implementation_Plan.md)

## Archived Legacy Custom Agents (Retired in v6.0 — Issue #1890)

`legacy-custom-agents-v58/` 디렉토리는 Antigravity CLI `v1.5.17+` 커스텀 에이전트(`agentScript=true`) **4.00x 쿼터 과금 정책(`google-antigravity/antigravity-cli#1890`, KV 프리픽스 캐시 단절 포함 실측 5.74x 쿼터 소모)** 대응을 위해 **2026-11-29 Terukirdo Protocol v6.0 승격과 함께 영구 퇴역(Decommission)**된 구 v5.8 `.agents/agents/*/agent.md` 정의 원본 9종을 바이트 단위로 보존한 역사적 기록물입니다.

- [`legacy-custom-agents-v58/legion-commander/agent.md`](./legacy-custom-agents-v58/legion-commander/agent.md)
- [`legacy-custom-agents-v58/ralph-orchestrator/agent.md`](./legacy-custom-agents-v58/ralph-orchestrator/agent.md)
- [`legacy-custom-agents-v58/terukirdo-plan/agent.md`](./legacy-custom-agents-v58/terukirdo-plan/agent.md)
- [`legacy-custom-agents-v58/agy-worker/agent.md`](./legacy-custom-agents-v58/agy-worker/agent.md)
- [`legacy-custom-agents-v58/legion-worker/agent.md`](./legacy-custom-agents-v58/legion-worker/agent.md)
- [`legacy-custom-agents-v58/first-reviewer/agent.md`](./legacy-custom-agents-v58/first-reviewer/agent.md)
- [`legacy-custom-agents-v58/tech-expert/agent.md`](./legacy-custom-agents-v58/tech-expert/agent.md)
- [`legacy-custom-agents-v58/universal-final-controller/agent.md`](./legacy-custom-agents-v58/universal-final-controller/agent.md)
- [`legacy-custom-agents-v58/final-approach-control/agent.md`](./legacy-custom-agents-v58/final-approach-control/agent.md)

현재 활성 런타임(Terukirdo Protocol v6.1)에서는 `.agents/agents/` 경로를 일절 사용하지 않으며, 모든 9인 실무 역할 템플릿은 `.agents/skills/terukirdo-roles/` (`personas/<role>.md`) 스킬로 이관되어 1.00x 내장 `invoke_subagent(TypeName="self", ...)` 캐리어 위에서 구동됩니다.
