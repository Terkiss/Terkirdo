# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-27 (Previous baselines: 2026-12-24 `SPEC-20261224-HERMES-TELEMETRY-TUNING`, 2026-12-24 `SPEC-20261224-CLI-V163-ALIGNMENT`, 2026-12-23 `SPEC-20261223-CORALBRICKS-HERMES-PRESET`, 2026-12-20 `SPEC-20261220-HELIUM-HERMES-WORKER-SKILL`, 2026-12-20 `SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT`, 2026-12-19 `SPEC-20261219-HELIUM-CODEX-WORKER-SKILL`, 2026-12-17 `SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT`, 2026-12-15 `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`, 2026-12-12 `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: Antigravity CLI `v1.6.4` 전면 정렬(`AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V163_CATALOG_MODELS` 23슬러그 · `1-A` 4-Tier 서브에이전트 `Model` 잠금 vs `AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS` 17종 피커 표시명), `5`-단계 로컬 서브에이전트 중첩 상한(`MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`) & 로컬 트랜스크립트 `_resolve_active_role` 기반 리프/오케스트레이터 역할 계층 스폰 잠금, Write `agy --settings` `force_ask`(`len(AGY_TWO_ARG_FLAGS) == 23`, `0` 직접 `respond_json`), 정션 인지 `@[label](path)` 규칙 include 검증, 선행 `.antigravity-plugin`/`.gemini-plugin` 디렉터리 리파스 격리, 엄격 RFC 8259 플러그인 `auth.json`(`oauth2|api_key|ssoproxy`) 및 `themes/*.json`(`<= 1 MiB`, 유일 ID), 원시 URL/`netloc` 비에코 MCP HTTP URL 및 프레이밍 헤더(`<= 8192` B) 보안 검증, SSOT/스킬/디스패치 동기화 및 `30`개 스위트 `196 / 196` 회귀 테스트 완비 (`SPEC-20261227-CLI-V164-ALIGNMENT` on branch `20261215a`, baseline `HEAD 74a62d40a6f1858cd15c30433ce57a2d0cd6aaf6`)
- Last changed: `docs/specs/20261227_cli_v164_alignment.spec.md`, `.agents/hooks/pre_tool_use_policy.py`, `scripts/harness/validate_harness.py`, `AGENTS.md` (`18,148` B `<= 19,200` B), `.agents/rules/safety.md` (`21,099` B `<= 21,500` B), `Terukirdo_Protocol_v6.0.md`, `.agents/skills/terukirdo-roles/{SKILL.md [body_lstrip=23,026 B], sub-skills/{codex-worker,hermes-worker}.md}`, `.agents/skills/{agent-legion [body_lstrip=20,528 B], ultimate-make, multi-agent-conference}/SKILL.md`, `docs/harness/slash-skills/{codex,hermes}/SKILL.md` (`hermes` frontmatter `385` B `<= 450` B), `.agents/skills/self-evolution/scripts/index/skills_meta.json`, `docs/harness/{multi-engine-dispatch,README,event-map,skills-manual}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, `README.md` (`Harness_Tests-196_Passed`), `tests/harness/test_hermes_telemetry_tuning.py` (`HTUNE_PRE_COMMIT_BASE_HEAD` 스코프 가드), `tests/harness/test_cli_v164_alignment.py` (`8` 테스트), `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`
- Last verified: 2026-12-27 (`validate_spec_lock.py --spec docs/specs/20261227_cli_v164_alignment.spec.md`, `skill_indexer.py --check`, `validate_harness.py --strict`, `tests.harness.test_cli_v164_alignment` [`8 / 8` passed], `unittest discover -s tests/harness -p "test_*.py"` [`196 / 196` passed across `30` suites; 기존 `28`개 미수정 베이스라인 스위트 및 보호 커널/훅/스키마/규칙/9종 `personas/*.md` 전원 `0-diff` 보존, `.terkirdo_pre_cache.md` unstaged], `implement-feature/scripts/verify.ps1`, `verify-change/scripts/verify.ps1`, `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- `CARD-V164-ALIGNMENT` Phases A, B, and C (`28`개 인가 파일) 구현 및 `196 / 196` 단위 테스트 검증 완료. 정규 교차 모델 심사 게이트(`first-reviewer` [`pro`] -> `tech-expert` [`pro`] -> `universal-final-controller` [`flash`] -> `final-approach-control` [`flash`]) 진행 및 주인님 커밋 승인 대기.

## Recently Changed

- **Phase A**: `docs/specs/20261227_cli_v164_alignment.spec.md` 수립(`validate_spec_lock.py` exit `0`), `.agents/hooks/pre_tool_use_policy.py`(`MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, `ORCHESTRATOR_ROLES`/`LEAF_CANONICAL_ROLES` 로컬 트랜스크립트 계층 잠금, Write `agy --settings` `force_ask`), `scripts/harness/validate_harness.py`(`AGY_CLI_V164_*`, 정션 인지 rule-include 격리, Step A `.antigravity-plugin`/`.gemini-plugin` 선행 격리, 엄격 RFC 8259 `validate_plugin_auth_json_bytes`, 비에코 `validate_mcp_server_http_security`, `themes/*.json` 검증).
- **Phase B**: `19`개 SSOT·스킬·인덱스·디스패치·레퍼런스 문서 동기화(`AGENTS.md` `18,148` B, `safety.md` `21,099` B, `terukirdo-roles/SKILL.md` `23,026` B, `agent-legion/SKILL.md` `20,528` B, `hermes/SKILL.md` frontmatter `385` B, `skills-manual.md` `140` 상대 링크).
- **Phase C**: `README.md`(`Harness_Tests-196_Passed`), `tests/harness/test_hermes_telemetry_tuning.py`(`HTUNE_PRE_COMMIT_BASE_HEAD` 스코프 가드), `tests/harness/test_cli_v164_alignment.py`(`8` 테스트 -> 총 `30` 스위트 `196 / 196` 테스트), 및 `MEMORY.md`·`docs/Terukirdo_Trajectory.txt`·`docs/handoff/current-state.md` 동기화.

## Next Continuation Point

- 정규 교차 모델 심사 게이트(`first-reviewer` -> `tech-expert` -> `universal-final-controller` -> `final-approach-control`) 원시 검증을 완료하고 `APPROVED FOR COMMIT ONLY` 판정 후 주인님의 명시적 승인 하에 `SPEC-20261227-CLI-V164-ALIGNMENT` 변경분을 커밋한다.

## Known Risks

- `AGENTS.md`(`18,148` B `<= 19,200` B, `## Final Control` `11,216` B `< 14,000` B), `.agents/rules/safety.md`(`21,099` B `<= 21,500` B), `.agents/skills/terukirdo-roles/SKILL.md`(`body_lstrip = 23,026` B `< 24,000` B), `.agents/skills/agent-legion/SKILL.md`(`body_lstrip = 20,528` B `< 24,000` B), 및 `docs/harness/slash-skills/hermes/SKILL.md`(`frontmatter = 385` B `<= 450` B)는 인라인/플러그인 바이트 예산과 고정 토큰 계약을 유지하므로 후속 편집 시 바이트 상한과 고정 토큰 보존을 계속 검증해야 한다.
- `~35K` 토큰 이상의 고밀도 순수 코드 diff를 1턴 무도구 `hermes_worker.py review --preset coral`로 감사할 때 `--reasoning max`는 `> 480s` 무스트리밍 CoT 침묵을 유발할 수 있으므로, 대규모 코드 diff 리뷰에는 `--reasoning high --timeout 300 --idle-timeout 300`(`~286s` 완주)을 권장한다.
- CLI `v1.6.2`–`v1.6.4`의 개인 Google 계정 Gemini 전용 서브에이전트 피커 표시명(`AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS` 17종)은 `Claude 5.5`·Enterprise·Workspace·Vertex AI 세션에서 비가용하므로, 9대 정규 `[TERUKIRDO_ROLE: <role>]` 서브에이전트는 `1-A` 결정에 따라 `VALID_MODELS = {"inherit", "pro", "flash", "flash_lite"}` 4-Tier 물리 잠금 및 `5`-단계 중첩 상한(`MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`)을 영구 유지한다.
