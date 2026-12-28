# Current State

다음 세션이 바로 이어가기 위해 필요한 최신 상태만 기록한다. 이 문서는 append-only log가 아니라 rolling snapshot이다.

## Snapshot

- Date: 2026-12-28 (Previous baseline: 2026-12-27 `SPEC-20261227-CLI-V164-ALIGNMENT` sealed at `0976fa8dc3553794c23e923da30bdb9cf687d2f8`; branch `20261228` base `c60a5f0`)
- Focus: **Terukirdo Protocol v6.1** 전면 업그레이드(`SPEC-20261228-TERUKIRDO-V61-UPGRADE`, `EC-01`..`EC-06`) 구현·검증·라이브 도그푸딩 완료 — 양대 커널 4모듈 PEP 562 지연 Facade(`< 50 ms`, `0` `__pycache__`), `CROSS_REVIEW_EXEMPT_ROLES` 무슬래시 Read-Only 교차 리뷰 & 3-Phase 무경합 병렬 `scripts/harness/multi_engine_review.py`, 영구 `.klock` 커널 바이트 잠금·`win_safe_replace`·`2 MiB` `.1` NDJSON 텔레메트리·3-State 서킷 브레이커(`scripts/harness/multi_engine_telemetry.py`), 통합 9-Seat `scripts/hermes_guest.py`(`9 seats (5 native + 4 guest)`), 엄격 RFC 8259/9457·`<= 64`자 마스킹 진단, 무손실 SSOT 슬림화(`AGENTS.md` `15,858 B`, `.agents/rules/safety.md` `14,452 B`, `Terukirdo_Protocol_v6.1.md`, `docs/archive/{Terukirdo_Protocol_v6.0.md,v2_specs/}`), 및 `30 -> 12` 도메인 계약 스위트 통합 + `< 60s` LPT 병렬 러너(`scripts/harness/run_harness_tests.py`: `87/87 PASS` in `29.62s`).
- Last changed: `Terukirdo_Protocol_v6.1.md`, `docs/archive/Terukirdo_Protocol_v6.0.md`, `docs/archive/v2_specs/*`, `AGENTS.md` (`15,858 B`), `.agents/rules/safety.md` (`14,452 B`), `.gitignore`, `.agents/hooks/{common.py,pre_tool_use_policy.py,policies/*}`, `scripts/harness/{validate_harness.py,validators/*,multi_engine_telemetry.py,multi_engine_review.py,codex_worker.py,hermes_worker.py,run_harness_tests.py,sync_harness.py}`, `scripts/hermes_guest.py`, `.agents/schemas/multi_engine_review.schema.json`, `.agents/skills/{ultimate-make,multi-agent-conference,terukirdo-roles,agent-legion}/SKILL.md`, `.agents/skills/terukirdo-roles/personas/{first-reviewer,tech-expert}.md`, `.agents/skills/terukirdo-roles/sub-skills/{codex-worker,hermes-worker}.md`, `docs/harness/slash-skills/{codex,hermes}/SKILL.md`, `docs/harness/{multi-engine-dispatch,README,event-map,skills-manual}.md`, `docs/archive/README.md`, `docs/development/commands.md`, `agents/README.md`, `reference/*`, `update_harness.bat`, `README.md` (`Harness_Tests-87_Passed`), `tests/harness/` (`12` consolidated suites, `30` legacy suites retired), `MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`.
- Last verified: 2026-12-28 (`validate_harness.py --strict` -> `exit 0` `Harness Validation PASSED.`, `run_harness_tests.py --json` -> `exit 0` `87/87 PASS` in `29.62s` [`wall_ms=29616.34`, `0` `__pycache__`], CoralBricks 0th-pass review -> `PASS` [`39.6s`], live `multi_engine_review.py review --uncommitted --json` -> `exit 0` `status=200` `verdict="PASS"` [`32.4s`, `0` findings, `0` `403` errors], Spec §4.2 untouched files `0-diff` verified).

## In Progress

- `SPEC-20261228-TERUKIRDO-V61-UPGRADE` (`EC-01`..`EC-06`, Part 3A/3B, live dogfooding & parallel `.agents/state/` race fix) 구현 및 전수 검증 완료. 정규 4단계 Read-Only 최종 관제(`first-reviewer` [`pro`] -> `tech-expert` [`pro`] -> `universal-final-controller` [`flash`] -> `final-approach-control` [`flash`]) 진입 및 주인님의 별도 `git commit` / `git push` 승인 대기 중.

## Recently Changed

- **`EC-01` & `EC-02` (Dual-Kernel 4-Module Facades `< 50 ms`)**: `scripts/harness/validate_harness.py` (`18.84 ms`, `128` exports -> `validators/*`) + `loads_strict_rfc8259_bytes` / `_format_safe_header_name_diag` / `validate_kernel_hygiene`; `.agents/hooks/common.py` (`22.38 ms`) + `.agents/hooks/pre_tool_use_policy.py` (`25.81 ms`, warm P50 `217.79 ms`, `179` exports -> `policies/*`, `0` direct `respond_json`, `0` banned AST calls) + `CROSS_REVIEW_EXEMPT_ROLES` non-slash read-only gate.
- **`EC-03` & `EC-04` (Observability Core, Unified 9-Seat Guest & Parallel Cross-Review)**: `scripts/harness/multi_engine_telemetry.py` (`.klock`, `win_safe_replace`, `2 MiB` `.1` telemetry, 3-state CB, confined `--prompt-file` `403`), hardened `codex_worker.py` & `hermes_worker.py`, unified 9-seat `scripts/hermes_guest.py` (`9 seats (5 native + 4 guest)`), and `scripts/harness/multi_engine_review.py` + `.agents/schemas/multi_engine_review.schema.json` with strict Phase A -> Phase B -> Phase C parallel wave isolation (preventing sibling `403 out-of-scope-write` races).
- **`EC-05` & `EC-06` (`< 60s` Runner, 12 Suites, Constitutional `v6.1` & Docs)**: `scripts/harness/run_harness_tests.py` + `12` domain contract suites (`87/87 PASS` in `29.62s`), `Terukirdo_Protocol_v6.1.md` promotion, `docs/archive/{Terukirdo_Protocol_v6.0.md,v2_specs/}` archival, lossless SSOT slimming (`AGENTS.md` `15,858 B`, `safety.md` `14,452 B`), Part 3B CoralBricks documentation updates, and Turn-End Ledger Sync (`MEMORY.md`, `docs/Terukirdo_Trajectory.txt`, `docs/handoff/current-state.md`).

## Next Continuation Point

- 정규 4단계 Read-Only 최종 관제(`first-reviewer` -> `tech-expert` -> `universal-final-controller` -> `final-approach-control`)를 완수해 `APPROVED FOR COMMIT ONLY` 판정을 확정한 뒤, 주인님의 명시적 승인 하에 로컬 `git commit` 및 별도 승인 하에 `git push`를 수행한다.

## Known Risks

- `AGENTS.md`(`15,858 B <= 19,200 B`, `## Final Control` `11,389 B` / `APPROVED FOR COMMIT ONLY` `11,803 B < 14,000 B`), `.agents/rules/safety.md`(`14,452 B <= 21,500 B`), `.agents/skills/terukirdo-roles/SKILL.md`(`body_lstrip = 8,791 B < 24,000 B`), 및 `docs/harness/slash-skills/hermes/SKILL.md`(`frontmatter = 384 B <= 450 B`)는 후속 변경 시 바이트 예산과 고정 계약을 지속 검증해야 한다.
- `multi_engine_review.py` 병렬 실행 중에는 Phase A(Pre-Spawn) -> Phase B(Pure Subprocess, `.agents/state/` 쓰기 `0`건) -> Phase C(Post-Exit) 분리 불변식을 유지해야 형제 읽기 전용 워커의 무결성 스냅샷 충돌을 영구 방지할 수 있다.
- 외부 클라우드 API(`codex` 쿼터 `429`, `coral` 단일 동시성 `.klock`) 및 로컬 `llama-server`(`127.0.0.1:8899`) 가용성은 환경에 따라 변동되므로 서킷 브레이커 및 `exit 2` 자문 스킵 폴백을 유지한다.
