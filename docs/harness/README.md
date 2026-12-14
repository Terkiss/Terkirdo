# Harness Docs

Antigravity/AGY harness의 routing, risk, quality, lifecycle, documentation ownership 정책을 기록한다. `AGENTS.md`, `.agents/`와 함께 동작 기준을 이룬다.

## Document Index

| Document | Role |
| --- | --- |
| `prompt-routing.md` | intent, scope, risk 분류와 skill/document 선택 순서, blocking question flow를 기록한다. |
| `risk-policy.md` | low/medium/high risk 기준, high-risk trigger, 사용자 확인이 필요한 작업을 기록한다. |
| `quality-gates.md` | 변경 유형별 완료 기준, 프로젝트 검증, skill verification script 기준을 기록한다. |
| `event-map.md` | user prompt부터 skill(`20,000`-token 사용자 커스터마이제이션 예산 [내장 스킬 제외] 및 `~`/`~/`/`~\` 홈 확장), docs, hooks(`v1.5.24`–`v1.5.30` fail-closed `respond_pre_tool_decision` `PreToolUse` 11-tool 매처, 교차 셸 `ENV_ASSIGN_RE`/`EXEC_HIJACK_ENV_*`/래퍼/`& $var` 가드, Jujutsu `.jj` `_is_jj_root`/`VCS_INTERNAL_NAMES`/RO `jj --ignore-working-copy`/`-c core.fsmonitor=false` 및 이중 모드 `StopHookResult`), scripts, completion(`agy conversations compact` `-shm`/`-wal` 원자적 롤백)까지 lifecycle 연결을 기록한다. |
| `multi-engine-dispatch.md` | Antigravity CLI `v1.5.30` (`v1.5.29` · `v1.5.28` · `v1.5.23` · `v1.5.20` · `v1.5.16` 하위 호환) `AGY_CLI_V1530_CATALOG_MODELS` 20슬러그 카탈로그(`AGY_ADC_AUTH` 라이브 default-config 카탈로그 포함), 5-Mode `inherit` 척추, `v1.5.24`–`v1.5.30` `respond_pre_tool_decision`·교차 셸 환경변수/래퍼·`.jj` VCS Fail-Closed 4계층 훅 방패 및 이중 모드 `StopHookResult`, `ctx 42%`/`AGY_CLI_AUTO_COMPACT_OVERRIDE`, MCP `User-Agent: antigravity-client/<version>`(번들 Python MCP 폴백)·브라우저 `execute_url`/`actuation_allowed_urls`·`agy acp` `settings.json` `permissions`, Python SDK `v0.1.24`, 차분 동기화 상세 규격을 기록한다. |
| `documentation-ownership.md` | docs 폴더별 ownership, write timing, metadata, Antigravity/AGY write rule을 기록한다. |

## Rules

- Harness 정책 변경은 사용자 요청이나 승인 없이 진행하지 않는다.
- Runtime 우선순위는 `AGENTS.md`, 실제 config, skill, hook, script 구현을 우선한다.
- 이 폴더의 문서는 상세 기준이고, `AGENTS.md`는 항상 먼저 읽는 최상위 지침이다.
