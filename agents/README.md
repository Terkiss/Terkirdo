# Terukirdo Agents Directory (Retired Notice — Terukirdo v6.0)

> **공지 (Terukirdo v6.0 — Issue `#1890` 대응 영구 퇴역):** `agents/*.md` 및 `.agents/agents/*/agent.md` 커스텀 에이전트 발견 경로는 모두 영구 폐기(Retired)되었습니다.

Antigravity CLI `v1.5.17+`부터 도입된 커스텀 에이전트(`agentScript=true`) **4.00x 쿼터 과금 배수 및 부모 KV 프리픽스 캐시 단절(실측 5.74x 쿼터 소모 — `google-antigravity/antigravity-cli#1890`)**을 원천 제거하기 위해, **Terukirdo v6.0**부터 모든 9인 운영 역할(Operational Roles)은 커스텀 에이전트 로더 대신 온디맨드 워크스페이스 스킬과 1.00x 기본 내장 서브에이전트 캐리어로 완전히 전환되었습니다:

- **현행 9인 실무 역할 스킬 경로 (SSOT)**: `.agents/skills/terukirdo-roles/SKILL.md` 및 `.agents/skills/terukirdo-roles/personas/<role>.md`
- **현행 런타임 디스패치 방식**: 내장 `invoke_subagent(TypeName="self", Model="<inherit|pro|flash>", Role="<Display Name>", Prompt="[TERUKIRDO_ROLE: <role-id>]\n...")` + `.agents/hooks/pre_tool_use_policy.py` 물리 권한 잠금
- **역사적 보존 아카이브 (참조 전용, 메인 컨텍스트 로드 금지)**: `docs/archive/legacy-custom-agents-v58/<role>/agent.md`

상세한 9인 역할 명세와 디스패치 계약은 `.agents/skills/terukirdo-roles/SKILL.md` 문서를 참고해 주세요.
