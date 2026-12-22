# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-23 (Previous baselines: 2026-12-20 `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL`, 2026-12-20 `SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT`, 2026-12-19 `SPEC-20261219-HELIUM-CODEX-WORKER-SKILL`, 2026-12-17 `SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT`, 2026-12-15 `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`, 2026-12-12 `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: CoralBricks `$9.99/month` 무제한 토큰 Hermes 격리 프로필(`uc790-ub3d9-01-ud300` · `coralbricks` · `deepseek-v4.1-flash-abliterated-value`, 기본 최대 추론 `--reasoning max`)을 위한 `/hermes --preset coral` (`--preset coralbricks`) 추가(`--preset deepseek` `0-diff` 유지), 계정 전역 `Concurrency = 1` 스냅샷 선행 FIFO 직렬화 잠금(`provider_coralbricks_concurrency_1.lock`, `409` `provider-concurrency-locked` 타임아웃 및 죽은 PID 회수), `CORALBRICKS_API_KEY`/`CORAL_SUBSCRIPTION_KEY` 클라우드 허용·로컬 스크럽, **Option A 22종 하네스 전 스킬 개별 심층 완전판 `docs/harness/skills-manual.md` 확장**, 및 기존 `26`개 테스트 파일 `0-diff` 보존 하 `173 / 173` 회귀 테스트 완비 (`SPEC-20261223-CORALBRICKS-HERMES-PRESET` on top of `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL`, 브랜치 `20261215a`)
- Last changed: `docs/specs/20261223_coralbricks_hermes_preset.spec.md`, `scripts/harness/hermes_worker.py`, `docs/harness/slash-skills/hermes/SKILL.md` (`<= 450` B 프론트매터), `.agents/skills/terukirdo-roles/{SKILL.md,sub-skills/hermes-worker.md}` (`body_lstrip < 24,000` B), `.agents/skills/self-evolution/scripts/index/skills_meta.json` (`20` 스킬), `docs/harness/skills-manual.md` (**Option A 22종 전 스킬 개별 심층 완전판 & 시나리오 F**), `docs/harness/{multi-engine-dispatch,README}.md`, `README.md` (`Harness_Tests-173_Passed`), `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`, 및 신규 `tests/harness/test_coralbricks_hermes_preset.py` (`7` 테스트)
- Last verified: 2026-12-23 (`validate_spec_lock.py --spec docs/specs/20261223_coralbricks_hermes_preset.spec.md`, `skill_indexer.py --build`, `hermes_worker.py preflight --preset coral`, `validate_harness.py --strict`, `tests.harness.test_coralbricks_hermes_preset` [`7 / 7` passed], `unittest discover -s tests/harness -p "test_*.py"` [`173 / 173` passed across `27` test files; 기존 `26`개 테스트 파일·`AGENTS.md`·`safety.md`·`Terukirdo_Protocol_v6.0.md`·`.agents/hooks/*`·`sync_harness.py`·`codex_worker.py`·`validate_harness.py`·`hermes_disasm.py`·`hermes_guest.py`·`hooks.json`·`skills.json`·9종 `personas/*.md` 무수정 보존, `.terkirdo_pre_cache.md` unstaged], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- `CARD-CORAL-SPEC` (`docs/specs/20261223_coralbricks_hermes_preset.spec.md`), `CARD-CORAL-IMPL` (`scripts/harness/hermes_worker.py` `coral`/`coralbricks` 프리셋·`provider_coralbricks_concurrency_1.lock` 스냅샷 선행 FIFO 잠금·문서/인덱스·`test_coralbricks_hermes_preset.py` `7`개 테스트), 및 `CARD-SKILLS-MANUAL-A` (`docs/harness/skills-manual.md` 22종 전 스킬 개별 심층 완전판 확장) 구현·검증 완료. 교차 모델 심사(`first-reviewer`, `tech-expert`), `universal-final-controller`, 및 `final-approach-control` 원시 Git 점검 후 주인님 커밋 승인 대기.

## Recently Changed

- `CARD-CORAL-SPEC`: `docs/specs/20261223_coralbricks_hermes_preset.spec.md` 수립 및 `validate_spec_lock.py` 물리 검증 통과(`exit_code == 0`).
- `CARD-CORAL-IMPL`: `scripts/harness/hermes_worker.py`에 `--preset coral` / `--preset coralbricks` (`-p uc790-ub3d9-01-ud300`, `coralbricks`, `deepseek-v4.1-flash-abliterated-value`, 기본 최대 추론 `CORALBRICKS_DEFAULT_REASONING = "max"`), `CORALBRICKS_API_KEY`/`CORAL_SUBSCRIPTION_KEY` 클라우드 허용 목록, 및 `capture_integrity_snapshot` 직전 `provider_coralbricks_concurrency_1.lock` 전역 `Concurrency = 1` FIFO 직렬화 잠금 추가; `/hermes` 스킬·디스패치 문서·`docs/harness/README.md`·`skills_meta.json`·`README.md`(`Harness_Tests-173_Passed`) 및 `tests/harness/test_coralbricks_hermes_preset.py`(`7`개 테스트 -> 총 `27`개 파일 `173 / 173` 테스트) 동기화.
- `CARD-SKILLS-MANUAL-A (Option A)`: `docs/harness/skills-manual.md`를 `### 1)`~`### 22)` 전 스킬 단독 심층 섹션 + 프랙탈 서브스킬 카탈로그 + 시나리오 F(CoralBricks `--preset coral` × Gemini `pro`/`flash` 하이브리드) 완전판으로 확장.

## Next Continuation Point

- 교차 모델 심사(`first-reviewer`, `tech-expert`), `universal-final-controller`, 및 `final-approach-control` 원시 Git 점검을 완료한 뒤 주인님의 명시적 승인 하에 `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL` 및 `SPEC-20261223-CORALBRICKS-HERMES-PRESET` 변경분을 커밋한다.

## Known Risks

- `AGENTS.md`(`18,998` B `<= 19,200` B), `.agents/rules/safety.md`(`17,529` B `<= 21,500` B), 및 `.agents/skills/terukirdo-roles/SKILL.md`(`body_lstrip < 24,000` B)는 인라인/플러그인 바이트 예산과 고정 토큰 계약을 유지하므로 후속 편집 시 바이트 상한과 `## Final Control` `< 14,000` B 오프셋을 계속 검증해야 한다.
- CoralBricks 프로필(`--preset coral` / `--preset coralbricks`)은 계정 전역 `Concurrency = 1` 정책을 따르므로 장시간 실행 중인 CoralBricks 요청이 `--timeout` 대기 예산을 초과해 잠금을 점유하고 있으면 후속 라이브 요청이 `exit 4` (`status = 409`, `problem = "provider-concurrency-locked"`, `retryable = true`)로 안전하게 fail-closed 종료된다.
