# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-19 (Previous baselines: 2026-12-17 `SPEC-20261217-CLI-V1532-SDK-V0124-ALIGNMENT`, 2026-12-15 `SPEC-20261215-CLI-V1530-SDK-V0124-ALIGNMENT`, 2026-12-12 `SPEC-20261212-CLI-V1529-SDK-V0124-ALIGNMENT`, 2026-12-04 `SPEC-20261204-CLI-V1523-SDK-V0124-ALIGNMENT`)
- Focus: `/codex` (`+ /codex-worker`) 슬래시 전용 2-Tier `Helium Codex Operator` (`TypeName="self"`, `Model="inherit"|"flash"`, `.agents/skills.json` -> `docs/harness/slash-skills/codex/SKILL.md`) & 100% Python stdlib 이종 OpenAI Codex GPT 워커 브리지 (`scripts/harness/codex_worker.py` · `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`), Layer-2 `PreToolUse` Fail-Closed 슬래시 3중 잠금·원시 `codex` 차단 및 `READ_ONLY_ROLES` 격리, Win32 Job Object 프로세스 트리 회수, 실행 전후 `.git`/VCS/인덱스/정션/`--allowed-file` 무결성 감사 및 RFC 9457 JSON 봉투 구축 (`SPEC-20261219-HELIUM-CODEX-WORKER-SKILL`, 브랜치 `20261215a`)
- Last changed: `.agents/skills.json`, `docs/harness/slash-skills/codex/SKILL.md`, `scripts/harness/codex_worker.py`, `.agents/schemas/{codex_worker_envelope,codex_review_verdict}.schema.json`, `.agents/hooks/pre_tool_use_policy.py` (`0` direct `respond_json`), `.agents/rules/safety.md` (`21,457` B `<= 21,500` B), `scripts/harness/validate_harness.py`, `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`, `.agents/skills/terukirdo-roles/SKILL.md`, `.agents/skills/self-evolution/scripts/index/skills_meta.json` (`20` 스킬), `AGENTS.md` (`19,179` B `<= 19,200` B), `docs/harness/{multi-engine-dispatch,README}.md`, `README.md` (`Harness_Tests-148_Passed`), `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/research/20261219_helium_codex_worker_skill.md`, `docs/specs/20261219_helium_codex_worker_skill.spec.md`, 및 신규 `tests/harness/test_helium_codex_worker.py` (`10` 테스트)
- Last verified: 2026-12-19 (`codex_worker.py preflight` [`codex-cli 0.179.0-alpha.5.1`], `validate_harness.py --strict`, `skill_indexer.py --build`, `tests.harness.test_helium_codex_worker` [`10 / 10` passed, `148` total discovered tests across `24` test files, `0-diff` across all `23` pre-existing test files, `sync_harness.py`, `.agents/hooks.json`, & 9 `personas/*.md`, `.terkirdo_pre_cache.md` left unstaged], `git diff --check` — 전수 `exit_code == 0`)

## In Progress

- `CARD-CODEX-01`..`CARD-CODEX-03`, 교차 모델 심사 Rework 1/3, 및 주인님 추가 지시(`1-1 + 2-A`: `.agents/skills.json` + `docs/harness/slash-skills/codex/SKILL.md` 네이티브 `/codex` [`+ /codex-worker`] 등록 및 `pre_tool_use_policy.py` Fail-Closed 슬래시 전용 3중 잠금) 구현·`148`개 하네스 테스트 검증 완료. 교차 모델 재검증, `universal-final-controller`, 및 `final-approach-control` 원시 Git 점검 후 주인님 최종 승인 대기.

## Recently Changed

- `CARD-CODEX-01`: 100% Python stdlib `scripts/harness/codex_worker.py`(`winreg` `OpenAI.Codex_*` 네이티브 PE `.exe >= 0.39.0` 탐색, `.cmd`/`.bat` 거부, 위험 플래그 사전 차단, `codex-rs` 충돌 방지 `argv` + `> 32 KiB` UTF-8 `stdin`, 자식 `env` 정화·외부 `CODEX_HOME`·시크릿 마스킹, 외부 원자적 세션 저장소 & `O_CREAT|O_EXCL` 잠금, Win32 Job Object `0x2000|0x400` & Layer-3 서브에이전트 킬스위치, 실행 전후 `.git/config` 선행 중단·VCS ref·NTFS 정션/심볼릭링크/하드링크·`--allowed-file` 감사, `<= 16,384` B ASCII RFC 9457 봉투), `.agents/schemas/codex_{worker_envelope,review_verdict}.schema.json`, `.agents/hooks/pre_tool_use_policy.py` 원시 `codex` 차단 및 RO 격리, `.agents/rules/safety.md`(`21,423` B), `scripts/harness/validate_harness.py` `--strict` 검증 추가.
- `CARD-CODEX-02`: `.agents/skills/terukirdo-roles/sub-skills/codex-worker.md` 신설, `.agents/skills/terukirdo-roles/SKILL.md` 연결 및 `skills_meta.json`(`20` 스킬, `"codex"` 검색 1위) 재빌드, `AGENTS.md`(`19,153` B `<= 19,200` B, 앵커 `< 14,000` B), `docs/harness/{multi-engine-dispatch,README}.md` 동기화.
- `CARD-CODEX-03`, `Rework 1/3` & `Master Directive (1-1 + 2-A)`: 기존 23개 테스트 파일·`sync_harness.py`·`.agents/hooks.json` `0-diff` 보존 하에 `tests/harness/test_helium_codex_worker.py`(`10`개 테스트 -> 총 `148`개 테스트) 구축, Rework 1/3 반영, 및 `.agents/skills.json` + `docs/harness/slash-skills/codex/SKILL.md` 네이티브 `/codex` 등록과 `pre_tool_use_policy.py` Fail-Closed `/codex`|`/codex-worker` 슬래시 잠금(`invoke_subagent` & `run_command` `exec|resume|review|--live-probe`) 구축 완료.

## Next Continuation Point

- `Final Approach Control`의 원시 Git 게이트 점검 및 주인님 커밋 승인 완료 후, 주인님 지시에 따라 차기 마일스톤인 `Antigravity CLI v1.6.1` (`Gemini Helium` 23슬러그 카탈로그 정렬 및 퇴역 `gemini-pro-orchestrator-argon` 정리) 정식 하네스 업그레이드를 착수한다.

## Known Risks

- 호스트에 `agy 1.6.1`이 설치된 환경에서 기존 `v1.5.20`..`v1.5.32` 라이브 `agy models` RPC 비교 테스트(`test_01` in `test_cli_v1520`..`v1532`)는 서버 카탈로그의 신규 `gemini-helium-*` 추가 및 `gemini-pro-orchestrator-argon` 퇴역 드리프트를 감지하며, 이는 주인님께서 확정하신 순서에 따라 본 `SPEC-20261219-HELIUM-CODEX-WORKER-SKILL` 완수 직후 차기 `CLI v1.6.1` 하네스 업그레이드에서 일괄 갱신한다.
- `AGENTS.md`(`19,179` B `<= 19,200` B) 및 `.agents/rules/safety.md`(`21,457` B `<= 21,500` B)는 타이트한 인라인 바이트 예산을 유지하므로 후속 편집 시 바이트 상한과 `## Final Control` `< 14,000` B 오프셋을 반드시 측정해야 한다.
