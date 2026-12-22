# Harness Docs

Antigravity/AGY harness의 routing, risk, quality, lifecycle, documentation ownership 정책을 기록한다. `AGENTS.md`, `.agents/`와 함께 동작 기준을 이룬다.

## Document Index

| Document | Role |
| --- | --- |
| `prompt-routing.md` | intent, scope, risk 분류와 skill/document 선택 순서, blocking question flow를 기록한다. |
| `risk-policy.md` | low/medium/high risk 기준, high-risk trigger, 사용자 확인이 필요한 작업을 기록한다. |
| `quality-gates.md` | 변경 유형별 완료 기준, 프로젝트 검증, skill verification script 기준을 기록한다. |
| `event-map.md` | user prompt부터 skill(`20,000`-token 사용자 커스터마이제이션 예산 [내장 스킬 제외] 및 `~`/`~/`/`~\` 홈 확장, `v1.5.32` `@[label](path)` 규칙 include 검증, `v1.6.1` Windows NTFS `os.path.isjunction`·심볼릭링크 탈출 차단 및 `admin_settings.json` MDM 거버넌스), docs(`24 MiB` 아티팩트 미디어 / `50`페이지 PDF 토큰 상한 및 `read_file` `<line>:` 생략·멀티모달 옵션), hooks(`v1.5.24`–`v1.6.1` fail-closed `respond_pre_tool_decision` `PreToolUse` 11-tool 매처, `15+4` 인라인 하이재킹 환경변수 매트릭스 및 `{HG, DIFF, MERGE, PWD}` `export`/`allexport` 가드, `agy` RO 플래그 허용 목록 및 Write 데몬/허브 `force_ask`, `auth.json`/`cli-server.lock` 방어, 포터블 `1.1.0` `UserPromptSubmit` 로컬 스크립트 검증, `.com`/`posix_escape`/토큰화 `DENY` & `FORCE_ASK`, `\x00`/`file:`/`FileSystem::`/`Registry::` 삭제 방어, Jujutsu `.jj` `_is_jj_root`/`VCS_INTERNAL_NAMES`/RO `jj --ignore-working-copy`/`-c core.fsmonitor=false`, 단독 대화 `scratch/` 격리 및 이중 모드 `StopHookResult`), scripts, completion(`agy conversations compact` `-shm`/`-wal` 원자적 롤백)까지 lifecycle 연결을 기록한다. |
| `multi-engine-dispatch.md` | Antigravity CLI `v1.6.1` (`v1.6.0` · `v1.5.32` · `v1.5.31` · `v1.5.30` · `v1.5.29` · `v1.5.28` · `v1.5.23` · `v1.5.20` · `v1.5.16` 하위 호환) `AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` 23슬러그 카탈로그(`Gemini Helium` 4종 신설·단독 Argon 오케스트레이터 퇴역, `AGY_ADC_AUTH` 라이브 default-config 카탈로그 포함), 6-Mode `inherit` 척추, `/codex` (`+ /codex-worker`) 슬래시 전용 2-Tier `Helium Codex Operator` 이종 OpenAI `codex exec` 워커 브리지(`.agents/skills.json` `sync_skills_json` 비파괴 병합 · `docs/harness/slash-skills/codex/SKILL.md` · `scripts/harness/codex_worker.py` · `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`) 및 `/hermes` (`+ /hermes-worker`) 슬래시 전용 2-Tier `Helium Hermes Operator` 무제한 CoralBricks(`--preset coral`/`coralbricks`, `-p uc790-ub3d9-01-ud300`, `--reasoning max` 기본, `Concurrency = 1` 스냅샷 선행 FIFO 잠금 `provider_coralbricks_concurrency_1.lock`)·다중 프로바이더 & 로컬 듀얼 GPU `llama-server` `Hermes Agent v1.0.7` 워커 브리지(`docs/harness/slash-skills/hermes/SKILL.md` · `scripts/harness/hermes_worker.py` · `.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md` · RFC 9457 `exit 0..4`), `v1.5.24`–`v1.6.1` `respond_pre_tool_decision`·`15+4`+`HERMES_*` 환경변수·`agy server`/`--hub`·NTFS `os.path.isjunction`·`UserPromptSubmit`·`.com`/`posix_escape`/토큰화 가드·`\x00`/`file:`/`FileSystem::`/`Registry::`·`.jj` VCS·`@[label](path)`·단독 `scratch/` Fail-Closed 4계층 훅 방패 및 이중 모드 `StopHookResult`, `swarm` `action="model"` `name="all"`/그룹 접두 & `stopped` 직통 기상, 비대화형 서브에이전트 `60s` 타임아웃 및 재사용 타이머/상태 리셋, `ctx 42%`/`AGY_CLI_AUTO_COMPACT_OVERRIDE`, `admin_settings.json`, `24 MiB`/PDF `50`p 상한, MCP `User-Agent: antigravity-client/<version>`(번들 Python MCP 폴백)·브라우저 `execute_url`/`actuation_allowed_urls`·`agy acp` `/usage` & `settings.json` `permissions`, Python SDK `v0.1.24`, 차분 동기화 상세 규격을 기록한다. |
| `documentation-ownership.md` | docs 폴더별 ownership, write timing, metadata, Antigravity/AGY write rule을 기록한다. |
| `skills-manual.md` | `.agents/skills/*` 기본 `20`종 + `docs/harness/slash-skills/{codex,hermes}` 슬래시 전용 `2`종 = 총 `22`종 전체 스킬의 **Option A 개별 심층 완전판 한글 운영 매뉴얼**(`### 1)`~`### 22)` 전 스킬 단독 가이드, 발동 규칙 [자동 19종 vs 슬래시 물리 잠금 3종], 프랙탈 `sub-skills/*.md` 카탈로그, `/hermes --preset coral` [`--reasoning max` · `Concurrency = 1` FIFO 잠금] 프리셋 표 및 6대 실전 워크플로우 조합 레시피)을 기록한다 (`0`-토큰 예산 · `sync_harness.py` 자동 미러링). |

## Rules

- Harness 정책 변경은 사용자 요청이나 승인 없이 진행하지 않는다.
- Runtime 우선순위는 `AGENTS.md`, 실제 config, skill, hook, script 구현을 우선한다.
- 이 폴더의 문서는 상세 기준이고, `AGENTS.md`는 항상 먼저 읽는 최상위 지침이다.
