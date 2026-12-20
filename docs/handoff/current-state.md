# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-20 (Previous baselines: 2026-12-19 `SPEC-20261219-HELIUM-CODEX-WORKER-SKILL`, 2026-12-17 `SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT`, 2026-12-15 `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`, 2026-12-12 `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: Antigravity CLI `v1.6.1` (`v1.6.0` 패리티) `Gemini Helium` 23슬러그 카탈로그 (`AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` = `17` Gemini + `6` External, `v1.6.0+` 단독 퇴역 `gemini-pro-orchestrator-argon` 포함 `8`종 퇴역 슬러그 분리) & **6-Mode Adaptive Session Spine**, `PreToolUse` `15+4` 인라인 하이재킹 환경변수 매트릭스 및 `agy` 데몬/허브/플래그 스머글링 방어, `validate_harness.py` Windows NTFS `os.path.isjunction` 격리 및 포터블 `1.1.0` `UserPromptSubmit` 로컬 스크립트 검증, `sync_harness.py` `sync_skills_json` 비파괴 병합, `66+21` 고정 토큰 무손실 SSOT 압축 (`AGENTS.md` `18,739` B, `safety.md` `16,693` B), 및 2-Stage `156 / 156` 회귀 테스트 완비 (`SPEC-20261220-CLI-V161-HELIUM-ALIGNMENT`, 브랜치 `20261215a`)
- Last changed: `scripts/harness/validate_harness.py`, `scripts/harness/sync_harness.py`, `.agents/hooks/pre_tool_use_policy.py` (`0` direct `respond_json`; `.agents/hooks/common.py` `0-diff` 유지), `AGENTS.md` (`18,739` B `<= 19,200` B), `.agents/rules/safety.md` (`16,693` B `<= 21,500` B), `Terukirdo_Protocol_v6.0.md`, `README.md` (`Harness_Tests-156_Passed`), `docs/harness/{multi-engine-dispatch,event-map,README}.md`, `agents/README.md`, `reference/{ai-performance-cards,cross-ai-collaboration-guide}.md`, 9종 `.agents/skills/terukirdo-roles/personas/*.md`, `.agents/skills/{terukirdo-roles/SKILL.md,terukirdo-roles/sub-skills/codex-worker.md,agent-legion/SKILL.md,ultimate-make/SKILL.md,multi-agent-conference/SKILL.md}`, `docs/harness/slash-skills/codex/SKILL.md`, `skills_meta.json` (`20` 스킬), 7종 역사적 라이브 RPC 게이트 + `test_helium_codex_worker.py` 동적 배지 하한, `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, 및 신규 `tests/harness/test_cli_v161_helium_alignment.py` (`8` 테스트)
- Last verified: 2026-12-20 (`validate_harness.py --strict`, `skill_indexer.py --build`, `tests.harness.test_cli_v161_helium_alignment` [`8 / 8` passed], 2-Commit 임시 저장소 `156 / 156` 전체 테스트 스위트 [`25` test files, Stage-1 `148/148` 및 Stage-2 pre/post-commit `156/156` 전수 통과, `.agents/hooks/common.py`·`post_tool_use_review.py`·`stop_quality_gate.py`·`hooks.json`·`skills.json`·`codex_worker.py` `0-diff`, `.terkirdo_pre_cache.md` unstaged], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- `CARD-V161-01` (Stage-1 호환성·`sync_skills_json`·9종 페르소나 6-Mode Spine), `CARD-V161-02` (`PreToolUse` `15+4` 환경변수·`agy` 데몬/허브 가드·`validate_harness` NTFS 정션/`UserPromptSubmit` 하드닝), 및 `CARD-V161-03` (`5-A` 무손실 SSOT 압축·문서 동기화·`test_cli_v161_helium_alignment.py` `8`개 테스트 -> `156 / 156` 검증) 구현·검증 완료. 교차 모델 심사(`first-reviewer`, `tech-expert`), `universal-final-controller`, 및 `final-approach-control` 원시 Git 점검 후 주인님 2-Stage 커밋 승인 대기.

## Recently Changed

- `CARD-V161-01`: `validate_harness.py` `GEMINI_CLI_HELIUM_MODELS` & `AGY_CLI_V160_*`/`V161_*` 23슬러그 상수 추가, `sync_harness.py` `sync_skills_json` 비파괴 병합(심볼릭링크/NTFS 정션 탈출 차단, 2회차 `0` 드리프트) 구축, 7개 역사적 라이브 `agy models` RPC `ver_tuple >= (1, 6, 0)` 분기(`v1523`/`v1529` 줄수 변화 `0`줄), `test_helium_codex_worker.py` 동적 배지 하한(`>= 148`), 및 9종 `personas/*.md` `v1.6.1` 6-Mode Spine 정렬(활성 `gemini-pro-orchestrator-argon` `0`건).
- `CARD-V161-02`: `pre_tool_use_policy.py`(`0` direct `respond_json`) `15+4` 인라인 하이재킹 환경변수 매트릭스(`{HG, DIFF, MERGE, PWD}` 대소문자 무관 명시 할당·`export`/`set -a`/`allexport` 복합 전파 감시), RO `agy` 플래그 허용 목록 및 Write 비위치적 `agy server`/`remote-control`/`--hub`/`--dangerously-skip-permissions` `force_ask`, `auth.json`/`remote_auth.json` `force_ask` 및 `cli-server.lock` 리파스/비정규 `deny` 추가; `validate_harness.py` Windows NTFS `os.path.isjunction` 격리 및 포터블 `1.1.0` `UserPromptSubmit`(`require_local_script=True`) 검증 추가.
- `CARD-V161-03`: `AGENTS.md`(`18,739` B `<= 19,200` B, 앵커 `< 14,000` B, 66개 고정 토큰 보존) 및 `.agents/rules/safety.md`(`16,693` B `<= 21,500` B, 21개 고정 토큰 보존) 무손실 압축, 헌법·하네스·레퍼런스·스킬 문서 `v1.6.1` 전면 동기화, `skills_meta.json` 재빌드, 및 `tests/harness/test_cli_v161_helium_alignment.py`(`8`개 테스트 -> 총 `25`개 파일 `156 / 156` 테스트) 구축 완료.

## Next Continuation Point

- 교차 모델 심사(`first-reviewer`, `tech-expert`), `universal-final-controller`, `final-approach-control` 원시 Git 점검을 완료한 뒤 주인님의 명시적 승인 하에 Stage-1 (`CARD-V161-01` `19`개 기반 호환성/페르소나/동기화 파일) 및 Stage-2 (`CARD-V161-02` + `CARD-V161-03` 런타임/검증기/SSOT/`test_cli_v161_helium_alignment.py`) 2-Commit 클린 이력을 확정한다.

## Known Risks

- Stage-1과 Stage-2의 `0-diff` 역사적 베이스라인 가드(`test_cli_v1512..v1532`, `test_helium_codex_worker`, `test_cli_v161_helium_alignment`)가 모두 영구 그린(`156 / 156`)을 유지하려면 주인님 승인 후 실제 커밋 시 스펙(`ADR-04` / `2-A`)에 정의된 Stage-1 Commit -> Stage-2 Commit 순서를 준수해야 한다.
- `AGENTS.md`(`18,739` B `<= 19,200` B) 및 `.agents/rules/safety.md`(`16,693` B `<= 21,500` B)는 인라인 바이트 예산과 `66+21` 고정 토큰 계약을 유지하므로 후속 편집 시 바이트 상한과 `## Final Control` `< 14,000` B 오프셋을 계속 검증해야 한다.
