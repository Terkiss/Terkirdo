# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-15 (Previous baselines: 2026-12-12 `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: Antigravity CLI `v1.5.30` (`v1.5.29` / `v1.5.28` / `v1.5.23` 하위 호환) & `google-antigravity` Python SDK `v0.1.24` 전면 정렬, 교차 셸 `ENV_ASSIGN_RE`·`EXEC_HIJACK_ENV_*`·투명 래퍼·PowerShell `& $var`/할당 RHS 보안, 비공존 Jujutsu (`.jj`) 루트·VCS 방패, 명시적 `respond_pre_tool_decision` 단일 출구 (`SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`, 신규 커밋 타겟 브랜치 `20261215a`)
- Last changed: `.agents/hooks/{common,pre_tool_use_policy,post_tool_use_review,stop_quality_gate}.py`, `.agents/rules/safety.md` (`20,685` B `<= 21,500` B), `scripts/harness/validate_harness.py` (`AGY_CLI_V1530_*` & `terukirdo-safety-policy.PreToolUse` 11-tool matcher guard), `AGENTS.md` (`18,614` B `<= 19,200` B), `Terukirdo_Protocol_v6.0.md`, `docs/harness/{multi-engine-dispatch,README,event-map}.md`, `agents/README.md`, `reference/*`, 9 `personas/*.md`, 4 코어 스킬·`skills_meta.json`, `README.md` (`Harness_Tests-130_Passed`), `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `tests/harness/test_cli_v1529_sdk_alignment.py` (lines `1146` & `1149` 인가된 2줄 완화), 및 신규 `tests/harness/test_cli_v1530_sdk_alignment.py`
- Last verified: 2026-12-15 (`validate_harness.py --strict`, `python -X utf8 -m unittest discover -s tests/harness -p "test_*.py" -t tests/harness` [`130 / 130` passed across `22` test files, `0-diff` across all `20` untouched baseline test files, `sync_harness.py`, & `.agents/hooks.json`, `.terkirdo_pre_cache.md` untouched at SHA-256 `b3626ffd7922b54e9184eec5845f493407c0194f545ee62da415101ee718ae06`], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- 2-Wave Octa-Ralph (`CARD-V1530-01`..`CARD-V1530-04`) 구현, `README.md` 전 구간 `v1.5.30` 현대화 및 `docs/harness/multi-engine-dispatch.md` `P3-DOC-001` 정화 완료. `Final Approach Control` 원시 Git 점검 및 주인님 최종 승인 시 신규 브랜치 `20261215a` 전환·커밋 대기.

## Recently Changed

- `CARD-V1530-01`: `common.py`에 `VALID_PRE_TOOL_DECISIONS`·`respond_pre_tool_decision` 명시적 `"decision"` 단일 출구(`v1.5.30` `"decision"` 생략 기본 `"allow"` fail-open 차단), 비공존 Jujutsu `.jj` `_is_jj_root` 최근접 조상 루트 탐색(1차 `.jj/repo/` 디렉터리 & 2차 `jj workspace add` 포인터 파일, 실패 `git` 프로브 `0`건), `-c core.fsmonitor=false` 탑재; `pre_tool_use_policy.py`에 LHS 식별자 `ENV_ASSIGN_RE`·투명 래퍼 박리·PowerShell 할당 RHS 및 동적 `& $var` 가드·교차 셸 `CONTROL_PLANE_ENV_NAMES`/`EXEC_HIJACK_ENV_*` 행렬·대칭 `VCS_INTERNAL_NAMES`(`.git`/`.jj`/`.hg`/`.svn`/`GIT~1`–`SVN~1`) 방패·RO `jj --ignore-working-copy`·Write `git config`/`update-ref`/`symbolic-ref` 가드 통합(직접 `respond_json` 호출 `0`건); `post_tool_use_review.py` & `stop_quality_gate.py` `-c core.fsmonitor=false` + `--no-ext-diff --no-textconv` + `.jj` 전용 Stop 우회; `safety.md` `20,685` B 압축; `validate_harness.py` `AGY_CLI_V1530_*`(20슬러그 `frozenset`) 및 `terukirdo-safety-policy.PreToolUse` 11종 도구 매처 검증 추가.
- `CARD-V1530-02`: `AGENTS.md`(`18,614` B `<= 19,200` B, 앵커 `< 14,000` B, `L895` Digest 제목 원문 보존), `Terukirdo_Protocol_v6.0.md`(`L845` 세 슬래시 예시 정화), `docs/harness/{multi-engine-dispatch,README,event-map}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md` CLI `v1.5.30` & SDK `v0.1.24` 정렬.
- `CARD-V1530-03`: `.agents/skills/terukirdo-roles/SKILL.md` + 9종 `personas/*.md`, `.agents/skills/{agent-legion,ultimate-make,multi-agent-conference}/SKILL.md`, `skills_meta.json`(`20` 스킬) 동기화.
- `CARD-V1530-04`: `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`, `README.md`(`Harness_Tests-130_Passed` 및 전 구간 `v1.5.30` 현대화) 갱신, `docs/harness/multi-engine-dispatch.md` `P3-DOC-001`(`VCS_INTERNAL_NAMES` `{".git", ".jj", ".hg", ".svn"}`) 정화, `tests/harness/test_cli_v1529_sdk_alignment.py` 인가된 2줄(`L1146`, `L1149`) 완화 및 `tests/harness/test_cli_v1530_sdk_alignment.py`(8개 테스트, 총 22개 파일 `130 / 130` 통과) 구축.

## Next Continuation Point

- `Final Approach Control`의 원시 Git 게이트 점검 완료 후 주인님 승인 시 신규 브랜치 `20261215a` 전환 및 커밋 진행 (`APPROVED FOR COMMIT ONLY` 경계 준수, 무단 `git checkout` / `git commit` / `git push` 금지).

## Known Risks

- Google 서버 측 `agy models` 카탈로그(및 `AGY_ADC_AUTH` / GCP pay-as-you-go 라이브 default-config 엔드포인트)는 실시간 RPC로 제공되므로 향후 신규 슬러그 추가·정리 시 `AGY_CLI_V1530_CATALOG_MODELS`를 후속 스펙으로 갱신하되 역사적 상수(`V1529`, `V1528`, `V1523`, `V1520`, `V1516`, `V1512`, `V157`)는 하위 호환용으로 보존해야 함.
- `AGENTS.md` 및 `.agents/rules/safety.md` 편집 시 템플릿·인라인 바이트 예산을 각각 `19,200` B (`< 20,000` B `AGENTS_MD_TEMPLATE_BUDGET_BYTES`) 및 `21,500` B (`< 24,000` B `MAX_RULE_FILE_BYTES`) 이하로 유지해야 함 (`validate_harness.py --strict` 및 회귀 스위트가 자동 검증).
