# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-24 (Previous baselines: 2026-12-23 `SPEC-20261223-CORALBRICKS-HERMES-PRESET`, 2026-12-20 `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL`, 2026-12-20 `SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT`, 2026-12-19 `SPEC-20261219-HELIUM-CODEX-WORKER-SKILL`, 2026-12-17 `SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT`, 2026-12-15 `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`, 2026-12-12 `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: Antigravity CLI `v1.6.2`–`v1.6.3` 보안·검증기·운영 프리미티브 1-Stage 무변경 베이스라인 정렬(`1-A` 9대 정규 서브에이전트 4-Tier `Model` 물리 잠금 보존 + `AGY_CLI_V162_*`/`AGY_CLI_V163_*` 23슬러그 및 `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` 17종 피커 표시명 수출; `PreToolUse` `agy` `-c` 불리언 탈동기화 봉쇄·23개 2인자 플래그 정합·Write `plugin(s)`/`mcp` `force_ask`·RO `plugins validate`/`agent(s)` 허용; `validate_harness.py` 100% stdlib `parse_jsonc_bytes` UTF-8 BOM/JSONC 파서 및 `mcp_config.json`·`plugin.json` 리파스 격리; `AGENTS.md` `18,859` B·`safety.md` `19,871` B 무손실 압축) 및 `Gemini Carbon High` (`CARD-V163-KERNEL`) × `/hermes --preset coral` (`CARD-V163-HERMES`, `deepseek-v4.1-flash-abliterated-value`, `--reasoning max`) 하이브리드 구현·0차 4요소 diff 리뷰 통과 + `181 / 181` 회귀 테스트 완비 (`SPEC-20261224-CLI-V163-ALIGNMENT` on branch `20261215a`)
- Last changed: `docs/specs/20261224_cli_v163_alignment.spec.md`, `.agents/hooks/pre_tool_use_policy.py`, `scripts/harness/validate_harness.py`, `AGENTS.md` (`18,859` B `<= 19,200` B), `.agents/rules/safety.md` (`19,871` B `<= 21,500` B), `Terukirdo_Protocol_v6.0.md`, `.agents/skills/terukirdo-roles/{SKILL.md,sub-skills/codex-worker.md,sub-skills/hermes-worker.md}` (`body_lstrip = 22,998` B `< 24,000` B), `.agents/skills/{agent-legion,ultimate-make,multi-agent-conference}/SKILL.md`, `docs/harness/slash-skills/{codex,hermes}/SKILL.md` (`hermes` frontmatter `384` B `<= 450` B), `.agents/skills/self-evolution/scripts/index/skills_meta.json` (`20` 스킬), `docs/harness/{multi-engine-dispatch,README,event-map}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `README.md` (`Harness_Tests-181_Passed`), `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`, 및 신규 `tests/harness/test_cli_v163_alignment.py` (`8` 테스트)
- Last verified: 2026-12-24 (`validate_spec_lock.py --spec docs/specs/20261224_cli_v163_alignment.spec.md`, `skill_indexer.py --build`, `validate_harness.py --strict`, `hermes_worker.py review --preset coral --uncommitted` [`verdict: "PASS"`, `findings: []`], `tests.harness.test_cli_v163_alignment` [`8 / 8` passed], `unittest discover -s tests/harness -p "test_*.py"` [`181 / 181` passed across `28` test files in `280.665s`; 기존 `27`개 베이스라인 테스트 파일·`sync_harness.py`·`codex_worker.py`·`hermes_worker.py`·`hermes_disasm.py`·`hermes_guest.py`·`common.py`·`post_tool_use_review.py`·`stop_quality_gate.py`·`hooks.json`·`skills.json`·9종 `personas/*.md` 전원 `0-diff` 보존, `.terkirdo_pre_cache.md` unstaged], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- `CARD-V163-SPEC`, `CARD-V163-KERNEL` (`S1_KERNEL_IMPL` + `S4_LEDGER_SYNC`), 및 `CARD-V163-HERMES` (`S2_HERMES_IMPL` + `S3_HERMES_0TH_REVIEW` CoralBricks 0차 4요소 diff 리뷰 `PASS`) 전 과정 완료. 정규 교차 모델 심사 게이트(`S5_CANONICAL_GATES`: `first-reviewer` [`pro`] -> `tech-expert` [`pro`] -> `universal-final-controller` [`flash`] -> `final-approach-control` [`flash`]) 진행 및 주인님 커밋 승인 대기.

## Recently Changed

- `CARD-V163-SPEC`: `docs/specs/20261224_cli_v163_alignment.spec.md` 수립 및 `validate_spec_lock.py` 물리 검증 통과(`exit_code == 0`).
- `CARD-V163-KERNEL`: `.agents/hooks/pre_tool_use_policy.py`(`agy` `-c` 불리언 분리·23개 2인자 플래그·Write `plugin(s)`/`mcp` `force_ask`·RO `plugins validate`/`agent(s)` 허용·직접 `respond_json` `0`건), `scripts/harness/validate_harness.py`(`AGY_CLI_V162_*`/`V163_*` 23슬러그·`AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` 17종·100% stdlib `parse_jsonc_bytes` 및 `mcp_config.json`/`plugin.json` 리파스 격리), `AGENTS.md`(`18,859` B), `.agents/rules/safety.md`(`19,871` B), `Terukirdo_Protocol_v6.0.md`, 스킬/인덱스 및 운영 원장 동기화.
- `CARD-V163-HERMES`: `/hermes --preset coral` (`deepseek-v4.1-flash-abliterated-value`, `--reasoning max`, `Concurrency = 1` FIFO 잠금) 기반으로 비커널 문서 7종·`README.md`(`Harness_Tests-181_Passed`)·`tests/harness/test_cli_v163_alignment.py`(`8`개 테스트 -> 총 `28`개 스위트 `181 / 181` 테스트)를 구현하고 0차 `hermes_worker.py review --preset coral --uncommitted` 4요소 diff 감사 `PASS`(`findings: []`)를 완료.

## Next Continuation Point

- `S5_CANONICAL_GATES`(`first-reviewer` -> `tech-expert` -> `universal-final-controller` -> `final-approach-control`) 원시 검증을 완료하고 `APPROVED FOR COMMIT ONLY` 판정 후 주인님의 명시적 승인 하에 `SPEC-20261224-CLI-V163-ALIGNMENT` 변경분을 커밋한다.

## Known Risks

- `AGENTS.md`(`18,859` B `<= 19,200` B, `## Final Control` `11,274` B `< 14,000` B), `.agents/rules/safety.md`(`19,871` B `<= 21,500` B), `.agents/skills/terukirdo-roles/SKILL.md`(`body_lstrip = 22,998` B `< 24,000` B), 및 `docs/harness/slash-skills/hermes/SKILL.md`(`frontmatter = 384` B `<= 450` B)는 인라인/플러그인 바이트 예산과 고정 토큰 계약을 유지하므로 후속 편집 시 바이트 상한과 고정 토큰 보존을 계속 검증해야 한다.
- CLI `v1.6.2+`의 개인 Google 계정 Gemini 전용 서브에이전트 피커 표시명(`AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` 17종)은 `Claude 5.5`·Enterprise·Workspace·Vertex AI 세션에서 비가용하므로, 9대 정규 `[TERUKIRDO_ROLE: <role>]` 서브에이전트는 `1-A` 결정에 따라 `VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` 4-Tier 물리 잠금을 영구 유지한다.
