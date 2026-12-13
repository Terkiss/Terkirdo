# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-12 (Previous baseline: 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: Antigravity CLI `v1.5.29` (`v1.5.28` / `v1.5.23` 하위 호환) & `google-antigravity` Python SDK `v0.1.24` 전면 정렬, Fail-Closed `PreToolUse` & Dual-Mode `StopHookResult` 하드닝 (`SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 브랜치 `20261201a`)
- Last changed: `.agents/hooks/{common,pre_tool_use_policy,post_tool_use_review,stop_quality_gate}.py`, `.agents/rules/safety.md` (`<= 21,500` B), `scripts/harness/validate_harness.py` (`AGY_CLI_V1528_*` & `AGY_CLI_V1529_*`, `_validate_hook_handler` `posix=False` & dot/`__pycache__` hygiene), `AGENTS.md` (`<= 19,200` B `< 20,000` B 예산), `docs/harness/{multi-engine-dispatch,README,event-map}.md`, `Terukirdo_Protocol_v6.0.md`, `README.md` (`Harness_Tests-122_Passed`), `agents/README.md`, 9 `personas/*.md`, 스킬·레퍼런스·장부, `tests/harness/test_cli_v1523_sdk_alignment.py` (line `1044` 1-line `assertGreaterEqual`), 및 신규 `tests/harness/test_cli_v1529_sdk_alignment.py`
- Last verified: 2026-12-12 (`validate_harness.py --strict`, `validate_spec_lock.py`, `skill_indexer.py --build` [`20` skills], `pytest tests/harness -q` [`122 / 122` passed across `21` test files, `0-diff` across all `19` baseline test files, `sync_harness.py`, & `.agents/hooks.json`], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- 구현 완료. Ralph Loop 검증 체인(`first-reviewer` → `tech-expert` → `universal-final-controller` → `final-approach-control`) 및 주인님 최종 커밋 승인 대기.

## Recently Changed

- `CARD-V1529-01`: 4개 훅 전원 `sys.dont_write_bytecode = True` + `common.py` `.agents/hooks/__pycache__` 자동 소거·UTF-8-sig `load_input_strict()`·ASCII `respond_json(ensure_ascii=True)`·최상위 `BaseException -> exit 0 {"decision": "deny"}` 트랩(`v1.5.25` fail-open 봉쇄); `stop_quality_gate.py` 이중 모드 `StopHookResult` protojson(`{"decision", "reason"}`, `fullyIdle=false` 유예, 자식 `rootConversationId` `MEMORY.md` 면제, `core.quotepath=false` UTF-8, fail-closed `run_git_diff_check`); `pre_tool_use_policy.py` `cwd_str` 삭제 정규화, NTFS ADS/`COM0`–`LPT9`/RFC 8089 `file://` 방어, `READ_ONLY_ROLES` 루프백 `ConversationService`·포매터·스냅샷·`( cmd )`/`$( cmd )` 그룹핑 격리, `safety.md` `<= 21,500` B 갱신.
- `CARD-V1529-02`: `validate_harness.py` `AGY_CLI_V1528_*`·`AGY_CLI_V1529_*`(20슬러그 `frozenset`) 및 `_validate_hook_handler` `posix=False`·점 접두/`__pycache__` 위생 검사 추가, `AGENTS.md` `<= 19,200` B Digest 및 `docs/harness/{multi-engine-dispatch,README}.md` 갱신.
- `CARD-V1529-03`: `Terukirdo_Protocol_v6.0.md`, `README.md`(`Harness_Tests-122_Passed` 전면 `v1.5.29` 현대화), `docs/harness/event-map.md`, `agents/README.md`, 9종 페르소나, 스킬, 레퍼런스, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt` 동기화, `test_cli_v1523_sdk_alignment.py:1044` 1줄 완화 및 `tests/harness/test_cli_v1529_sdk_alignment.py`(8개 테스트) 추가 (2026-12-04 `CARD-V1523-01..03` 불변식 100% 승계).

## Next Continuation Point

- `Final Approach Control`의 원시 Git 게이트 점검 완료 후 주인님 승인 시 브랜치 `20261201a` 커밋 진행 (`APPROVED FOR COMMIT ONLY` 경계 준수, 무단 `git commit` / `git push` 금지).

## Known Risks

- Google 서버 측 `agy models` 카탈로그는 실시간 RPC로 제공되므로 향후 신규 슬러그 추가·정리 시 `AGY_CLI_V1529_CATALOG_MODELS`를 후속 스펙으로 갱신하되 역사적 상수(`V1528`, `V1523`, `V1520`, `V1516`, `V1512`, `V157`)는 하위 호환용으로 보존해야 함.
- `AGENTS.md` 편집 시 파생 프로젝트 `PROJECT-CUSTOM` 여유분 확보를 위해 템플릿 바이트 크기를 항상 `AGENTS_MD_TEMPLATE_BUDGET_BYTES` (`20,000` B) 이하로 유지해야 함 (`validate_harness.py --strict`가 자동 검증).
