# Terukirdo Agents Directory (Retired Notice — Terukirdo v6.0 / CLI v1.5.29 · v1.5.28 · v1.5.23 · v1.5.20)

> **공지 (Terukirdo v6.0 — Issue `#1890` 대응 및 `2026-11-30` 서버 측 Revert 이후 영구 퇴역 유지):** `agents/*.md` 및 `.agents/agents/*/agent.md` 커스텀 에이전트 발견 경로는 모두 영구 폐기(Retired)되었습니다.

Antigravity CLI `v1.5.17+`~`v1.5.19` 당시 발생했던 커스텀 에이전트(`agentScript=true`) `4.00x` 서버 측 과금 배수는 `2026-11-30` (`google-antigravity/antigravity-cli#1890`) 공식 철회(Revert)되었으나, **Antigravity CLI `v1.5.20` ~ `v1.5.29` (`AGY_CLI_V1529_CATALOG_MODELS` 20종 활성 프론티어 슬러그, `--effort none|low|medium|high|xhigh|max`, 동적 `Orchestrator` 해석, `GEMINI_API_KEY` 단독 인증 시 `gemini-3.1-flash-lite` 기본 폴백) 및 Terukirdo v6.0**에서도 부모 시스템 프롬프트와의 **`86.8%` Turn-1 KV 프리픽스 캐시 적중(`13,506` cached vs `2,062` uncached = 커스텀 에이전트 `13,223` uncached 대비 `6.4x` 미캐시 입력 토큰 절감)** 및 **향후 어뷰징 억제 정책 변화에 대한 영구 면역(Future Anti-Abuse Immunity)**을 보장하기 위해 모든 9인 운영 역할(Operational Roles)은 온디맨드 워크스페이스 스킬과 1.00x 기본 내장 서브에이전트 캐리어로 일원화되어 구동됩니다:

- **현행 9인 실무 역할 스킬 경로 (SSOT)**: `.agents/skills/terukirdo-roles/SKILL.md`, `.agents/skills/terukirdo-roles/personas/<role>.md`, 및 `docs/harness/multi-engine-dispatch.md`
- **현행 런타임 디스패치 방식**: 내장 `invoke_subagent(TypeName="self", Model="<inherit|pro|flash>", Role="<Display Name>", Prompt="[TERUKIRDO_ROLE: <role-id>]\n...")` (`#2194` 4-Tier 잠금) + `.agents/hooks/pre_tool_use_policy.py` Fail-Closed Exit-0 물리 권한 잠금 (`v1.5.19+` Quiet 서브에이전트 자동 재개, `v1.5.22` `send_message` 후 자동 기상 및 `rootConversationId` 읽기 전용 부모 의도 격리, `v1.5.25`~`v1.5.29` `load_input_strict()`·`sys.dont_write_bytecode = True`·Read-Only 루프백 `ConversationService` 및 포매터 차단·이중 모드 `StopHookResult` 지원)
- **역사적 보존 아카이브 (참조 전용, 메인 컨텍스트 로드 금지)**: `docs/archive/legacy-custom-agents-v58/<role>/agent.md`

상세한 9인 역할 명세와 디스패치 계약은 `.agents/skills/terukirdo-roles/SKILL.md` 문서를 참고해 주세요.
