# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-24 (Previous baselines: 2026-12-24 `SPEC-20261224-CLI-V163-ALIGNMENT`, 2026-12-23 `SPEC-20261223-CORALBRICKS-HERMES-PRESET`, 2026-12-20 `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL`, 2026-12-20 `SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT`, 2026-12-19 `SPEC-20261219-HELIUM-CODEX-WORKER-SKILL`, 2026-12-17 `SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT`, 2026-12-15 `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`, 2026-12-12 `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: 실측 CoralBricks 텔레메트리 기반 `scripts/harness/hermes_worker.py` 고추론(`xhigh`/`max`/`ultra`) 예산·턴 자동 스케일링(`exec workspace-write` `600s`/`300s`/`48`턴, `resume workspace-write` `480s`/`300s`, `read-only` 및 `review` `360s`/`240s`; 일반 추론 `0-diff`), ANSI 제거 `stderr` 세션 ID 폴백 추출(`STDERR_SESSION_ID_RE`) 및 무위반(`408`/`504`/`502`/`422`) 시 복구용 `<session_key>.json` 선행 영속화, `build_bounded_review_prompt` 전 경로 `--ignore-cr-at-eol` 및 코드 우선 정규 비리파스 미추적(`??`) 파일 diff 병합, 그리고 라이브 `/hermes --preset coral`(`Hermes v1.0.7` & `agy 1.6.3`) 도그푸딩 완주(`htune-coral-tests` `458.4s` `200 OK`, `review --uncommitted` `PASS`) + `188 / 188` 회귀 테스트 완비 (`SPEC-20261224-HERMES-TELEMETRY-TUNING` on branch `20261215a`, baseline `HEAD 7453e4e928c9c9ddc52d29d7a8fc7895dd9d7172`)
- Last changed: `docs/specs/20261224_hermes_telemetry_tuning.spec.md`, `scripts/harness/hermes_worker.py`, `tests/harness/test_cli_v163_alignment.py` (`V163_ALIGNMENT_COMMIT_HEAD` 스코프 가드), `.agents/skills/terukirdo-roles/{SKILL.md,sub-skills/hermes-worker.md}` (`body_lstrip < 24,000` B), `docs/harness/slash-skills/hermes/SKILL.md` (frontmatter `384` B `<= 450` B), `.agents/skills/self-evolution/scripts/index/skills_meta.json`, `docs/harness/multi-engine-dispatch.md`, `docs/harness/skills-manual.md` (`### 1)`~`### 22)` 보존), `README.md` (`Harness_Tests-188_Passed`), `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`, 및 신규 `tests/harness/test_hermes_telemetry_tuning.py` (`7` 테스트)
- Last verified: 2026-12-24 (`validate_spec_lock.py --spec docs/specs/20261224_hermes_telemetry_tuning.spec.md`, `skill_indexer.py --build`, `validate_harness.py --strict`, 라이브 `hermes_worker.py exec --preset coral` [`htune-coral-tests`: `status: 200`, `duration_ms: 458360`, `63` tool calls, `94.2%` cached], 라이브 `hermes_worker.py review --preset coral --reasoning high --timeout 300 --idle-timeout 300 --uncommitted` [`status: 200`, `verdict: "PASS"`, `findings: []`, `0` CRLF noise, untracked `test_hermes_telemetry_tuning.py` visible], `tests.harness.test_hermes_telemetry_tuning` [`7 / 7` passed], `unittest discover -s tests/harness -p "test_*.py"` [`188 / 188` passed across `29` test suites in `293.895s`; 기존 `27`개 pre-`v1.6.3` 베이스라인 스위트 및 `AGENTS.md`·`safety.md`·`Terukirdo_Protocol_v6.0.md`·`validate_harness.py`·`pre_tool_use_policy.py`·`common.py`·`sync_harness.py`·`codex_worker.py`·`hermes_disasm.py`·`hermes_guest.py`·9종 `personas/*.md` 전원 `0-diff` 보존, `.terkirdo_pre_cache.md` unstaged], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- `CARD-HTUNE-SPEC`, `CARD-HTUNE-KERNEL`, 및 `CARD-HTUNE-CORAL` (라이브 `/hermes --preset coral` 도그푸딩 구현 + 0차 4요소 diff 리뷰 `PASS`) 전 과정 완료. 정규 교차 모델 심사 게이트(`first-reviewer` [`pro`] -> `tech-expert` [`pro`] -> `universal-final-controller` [`flash`] -> `final-approach-control` [`flash`]) 진행 및 주인님 커밋 승인 대기.

## Recently Changed

- `CARD-HTUNE-SPEC`: `docs/specs/20261224_hermes_telemetry_tuning.spec.md` 수립 및 `validate_spec_lock.py` 물리 검증 통과(`exit_code == 0`).
- `CARD-HTUNE-KERNEL`: `scripts/harness/hermes_worker.py`(고추론 `600s/300s/48t` 스케일링, ANSI 제거 `STDERR_SESSION_ID_RE` 폴백 및 무위반 `408`/`504`/`502`/`422` 복구용 세션 영속화, `--ignore-cr-at-eol` + 코드 우선 미추적 파일 unified diff 병합), `tests/harness/test_cli_v163_alignment.py`(`V163_ALIGNMENT_COMMIT_HEAD` 스코프 가드), `/hermes` 스킬 문서·인덱스 및 운영 원장 동기화.
- `CARD-HTUNE-CORAL`: 방금 튜닝된 `hermes_worker.py --preset coral` 라이브 도그푸딩으로 `docs/harness/{multi-engine-dispatch,skills-manual}.md`, `README.md`(`Harness_Tests-188_Passed`), 및 `tests/harness/test_hermes_telemetry_tuning.py`(`7`개 테스트 -> 총 `29`개 스위트 `188 / 188` 테스트)를 구현하고 라이브 `hermes_worker.py review --preset coral --reasoning high --timeout 300 --idle-timeout 300 --uncommitted` 4요소 diff 감사 `PASS`(`findings: []`)를 완료.

## Next Continuation Point

- 정규 교차 모델 심사 게이트(`first-reviewer` -> `tech-expert` -> `universal-final-controller` -> `final-approach-control`) 원시 검증을 완료하고 `APPROVED FOR COMMIT ONLY` 판정 후 주인님의 명시적 승인 하에 `SPEC-20261224-HERMES-TELEMETRY-TUNING` 변경분을 커밋한다.

## Known Risks

- `AGENTS.md`(`18,859` B `<= 19,200` B, `## Final Control` `11,274` B `< 14,000` B), `.agents/rules/safety.md`(`19,871` B `<= 21,500` B), `.agents/skills/terukirdo-roles/SKILL.md`(`body_lstrip < 24,000` B), 및 `docs/harness/slash-skills/hermes/SKILL.md`(`frontmatter = 384` B `<= 450` B)는 인라인/플러그인 바이트 예산과 고정 토큰 계약을 유지하므로 후속 편집 시 바이트 상한과 고정 토큰 보존을 계속 검증해야 한다.
- `~35K` 토큰 이상의 고밀도 순수 코드 diff를 1턴 무도구 `hermes_worker.py review --preset coral`로 감사할 때 `--reasoning max`는 `> 480s` 무스트리밍 CoT 침묵을 유발할 수 있으므로, 대규모 코드 diff 리뷰에는 `--reasoning high --timeout 300 --idle-timeout 300`(`~286s` 완주)을 권장한다.
- CLI `v1.6.2+`의 개인 Google 계정 Gemini 전용 서브에이전트 피커 표시명(`AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` 17종)은 `Claude 5.5`·Enterprise·Workspace·Vertex AI 세션에서 비가용하므로, 9대 정규 `[TERUKIRDO_ROLE: <role>]` 서브에이전트는 `1-A` 결정에 따라 `VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` 4-Tier 물리 잠금을 영구 유지한다.
