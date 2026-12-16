# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-17 (Previous baselines: 2026-12-15 `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`, 2026-12-12 `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: Antigravity CLI `v1.5.32` (`v1.5.31` / `v1.5.30` / `v1.5.29` / `v1.5.28` / `v1.5.23` 하위 호환) & `google-antigravity` Python SDK `v0.1.24` 전면 정렬, `.com`/`posix_escape`/토큰화 `DENY`·`FORCE_ASK` 가드, `\x00`/`file:`/`FileSystem::`/`Registry::` 삭제 하드닝, `` `@[label](path)` `` 워크스페이스 규칙 include 경계 검증 및 단독 대화 `scratch/` 루트 격리 (`SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT`, 브랜치 `20261215a`)
- Last changed: `.agents/hooks/{common,pre_tool_use_policy,post_tool_use_review,stop_quality_gate}.py`, `.agents/rules/safety.md` (`21,011` B `<= 21,500` B), `scripts/harness/validate_harness.py` (`AGY_CLI_V1531_*` / `AGY_CLI_V1532_*` & `_validate_workspace_rule_includes` across `AGENTS.md`/`GEMINI.md`/`.agents/rules/*.md`), `AGENTS.md` (`<= 19,200` B), `Terukirdo_Protocol_v6.0.md`, `docs/harness/{multi-engine-dispatch,README,event-map}.md`, `agents/README.md`, `reference/*`, 9 `personas/*.md`, 4 코어 스킬·`skills_meta.json`, `README.md` (`Harness_Tests-138_Passed`), `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/research/20261217_cli_v1532_sdk_v0124_alignment.md`, `docs/specs/20261217_cli_v1532_sdk_v0124_alignment.spec.md`, 및 신규 `tests/harness/test_cli_v1532_sdk_alignment.py`
- Last verified: 2026-12-17 (`validate_spec_lock.py`, `validate_harness.py --strict`, `python -X utf8 -m unittest discover -s tests/harness -p "test_*.py" -t tests/harness` [`138 / 138` passed across `23` test files, `0-diff` across all `22` untouched baseline test files, `sync_harness.py`, & `.agents/hooks.json`, `.terkirdo_pre_cache.md` left unstaged], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- 2-Wave (`CARD-V1532-01`..`CARD-V1532-04`) 구현 및 `138 / 138` 단위 테스트 검증 완료. 교차 모델 리뷰어(`first-reviewer`, `tech-expert`), `universal-final-controller`, 및 `final-approach-control` 원시 Git 점검 후 주인님 최종 승인 대기.

## Recently Changed

- `CARD-V1532-01`: `common.py`에 `BRAIN_APP_VARIANTS`, `_find_isolated_brain_scratch_root`, `_is_isolated_brain_scratch_dir`(`$HOME/.git`·`$HOME/.jj` 상승 차단) 추가 및 `stop_quality_gate.py`·`post_tool_use_review.py` 단독 대화 `scratch/` 우회 연동; `pre_tool_use_policy.py`(`0`건 직접 `respond_json` 유지)에 `.com` 런처 제거·비드라이브/비UNC 동사 전용 `posix_escape`(`_tokenize_command_segment_rich`)·정규화 `(verb, rest)` `_check_tokenized_deny_or_force_ask`(`pip3 install`, `dart pub add|get` 포함)·`\x00`/`%00` 차단·`Registry::`/`HKLM:`/`HKCU:` 차단(`Env:` 보존)·`FileSystem::` 박리·RFC 8089 `file:` URI 삭제 정규화 탑재; `safety.md` `21,011` B 갱신; `validate_harness.py`에 `AGY_CLI_V1531_*`/`AGY_CLI_V1532_*`(20슬러그 `frozenset`) 및 `AGENTS.md`·`GEMINI.md`·`.agents/rules/*.md` 대상 `_validate_workspace_rule_includes` 탑재.
- `CARD-V1532-02`: `AGENTS.md`(`<= 19,200` B, 앵커 `< 14,000` B, Digest 제목 원문 유지), `Terukirdo_Protocol_v6.0.md`, `docs/harness/{multi-engine-dispatch,README,event-map}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md` CLI `v1.5.31`–`v1.5.32` & SDK `v0.1.24` 정렬.
- `CARD-V1532-03`: `.agents/skills/terukirdo-roles/SKILL.md` + 9종 `personas/*.md`, `.agents/skills/{agent-legion,ultimate-make,multi-agent-conference}/SKILL.md`, `skills_meta.json`(`20` 스킬) 동기화.
- `CARD-V1532-04` & Cross-Model Rework 1/3: `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`, `README.md`(`Harness_Tests-138_Passed`, `AGENTS.md` `18,921` B 정렬 및 `v1.5.32` 현대화) 갱신; `_normalize_cmd_verb` 다중 슬래시 POSIX 경로(`///...`, `//...`) `posix_escape` 해제, `common.py` `workspacePaths` 첨부 세션 vs 단독 `scratch/` 격리 및 중첩 `scratch/<repo>` VCS 경계 중단, `pre_tool_use_policy.py` `find -exec`/`-execdir`/`-ok`/`-okdir` 내부 명령·삭제 타겟 재귀 검증 강화; 22개 베이스라인 테스트 파일 `0-diff` 보존 하에 `tests/harness/test_cli_v1532_sdk_alignment.py`(8개 테스트, 총 23개 파일 `138 / 138` 통과) 완비.

## Next Continuation Point

- `Final Approach Control`의 원시 Git 게이트 점검 완료 후 주인님 승인 시 브랜치 `20261215a`에서 커밋 진행 (`APPROVED FOR COMMIT ONLY` 경계 준수, 무단 `git checkout` / `git commit` / `git push` 금지).

## Known Risks

- Google 서버 측 `agy models` 카탈로그(및 `AGY_ADC_AUTH` / GCP pay-as-you-go 라이브 default-config 엔드포인트)는 실시간 RPC로 제공되므로 향후 신규 슬러그 추가·정리 시 `AGY_CLI_V1532_CATALOG_MODELS`를 후속 스펙으로 갱신하되 역사적 상수(`V1531`, `V1530`, `V1529`, `V1528`, `V1523`, `V1520`, `V1516`, `V1512`, `V157`)는 하위 호환용으로 보존해야 함.
- `AGENTS.md` 및 `.agents/rules/safety.md` 편집 시 템플릿·인라인 바이트 예산을 각각 `19,200` B (`< 20,000` B `AGENTS_MD_TEMPLATE_BUDGET_BYTES`) 및 `21,500` B (`< 24,000` B `MAX_RULE_FILE_BYTES`) 이하로 유지하고 `` `@[label](path)` `` 예시를 반드시 백틱/코드펜스 안에 감싸야 함 (`validate_harness.py --strict` 및 회귀 스위트가 자동 검증).
