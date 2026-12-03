# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-04
- Focus: Antigravity CLI `v1.5.23` & `google-antigravity` Python SDK `v0.1.24` 전면 정렬 (`SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`, 브랜치 `20261201a`)
- Last changed: `AGENTS.md` (`17,639` B `< 20,000` B 무절단 예산 + YAML `description` Frontmatter), `docs/harness/multi-engine-dispatch.md`, `scripts/harness/validate_harness.py` (`AGY_CLI_V1523_*` & `validate_agents_md`), `.agents/hooks/{common,pre_tool_use_policy,post_tool_use_review,stop_quality_gate}.py`, `.agents/rules/safety.md`, `Terukirdo_Protocol_v6.0.md`, `README.md`, 9 `personas/*.md`, 스킬·레퍼런스·장부, 및 신규 `tests/harness/test_cli_v1523_sdk_alignment.py`
- Last verified: 2026-12-04 (`validate_harness.py --strict`, `validate_spec_lock.py`, `skill_indexer.py --build` [`20` skills], `pytest tests/harness -q` [`114 / 114` passed across `20` test files, `0-diff` across all `19` baseline test files & `sync_harness.py`], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- 구현 완료. Ralph Loop 검증 체인(`first-reviewer` → `tech-expert` → `universal-final-controller` → `final-approach-control`) 및 주인님 최종 커밋 승인 대기.

## Recently Changed

- `CARD-V1523-01`: `common.py` 시크릿 정규식 오탐 제거 및 `.agent`/`.agents` 루트 언래핑, `pre_tool_use_policy.py` `_is_safe_conversation_id` 정규식·`rootConversationId` 읽기 전용 부모 의도 폴백 격리·비-`.md` `edit_file` 기존 시크릿 `force_ask`·OS 무관 이중 패스 복합 셸 세그먼트 및 순수 dry-run `git clean` 검증, `post_tool_use_review.py` `Edits` 경로 추출 및 `#2185` `overwriteResult` 원시 x86/x64 디스어셈블리 마스킹, `stop_quality_gate.py` `.agent` 대응, `safety.md` `< 24 KB` 갱신.
- `CARD-V1523-02`: `validate_harness.py` `AGY_CLI_V1523_CATALOG_MODELS`(20슬러그) 및 `validate_agents_md` 추가, `docs/harness/multi-engine-dispatch.md` 분리 생성, `AGENTS.md` `17,639` B 압축 및 YAML `description` Frontmatter 적용.
- `CARD-V1523-03`: `Terukirdo_Protocol_v6.0.md`, `README.md`(`Harness_Tests-114_Passed` 전면 `v1.5.23` 현대화), 9종 페르소나, 스킬, 레퍼런스, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt` 활성 서브에이전트 Wire 모델 표기 정리(`pro` → `Gemini 4 Hydrogen Tiered XHigh`, `flash` → `Gemini 4 Hydrogen Tiered High`, `flash_lite` → `Gemini 3.5 Flash-Lite`, `inherit` Mode 5 `Claude 5.5`) 및 `tests/harness/test_cli_v1523_sdk_alignment.py`(8개 테스트) 추가.

## Next Continuation Point

- `Final Approach Control`의 원시 Git 게이트 점검 완료 후 주인님 승인 시 브랜치 `20261201a` 커밋 진행 (`APPROVED FOR COMMIT ONLY` 경계 준수, 무단 `git commit` / `git push` 금지).

## Known Risks

- Google 서버 측 `agy models` 카탈로그는 실시간 RPC로 제공되므로 향후 신규 슬러그 추가·정리 시 `AGY_CLI_V1523_CATALOG_MODELS`를 후속 스펙으로 갱신하되 역사적 상수(`V1520`, `V1516`, `V1512`, `V157`)는 하위 호환용으로 보존해야 함.
- `AGENTS.md` 편집 시 파생 프로젝트 `PROJECT-CUSTOM` 여유분 확보를 위해 템플릿 바이트 크기를 항상 `AGENTS_MD_TEMPLATE_BUDGET_BYTES` (`20,000` B) 이하로 유지해야 함 (`validate_harness.py --strict`가 자동 검증).
