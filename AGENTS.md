---
description: "Terukirdo v6.1 harness SSOT: Tier 0-3 routing, Mode x Skill map, 9-role Zero-Tax TypeName=self engine (inherit/pro/flash), Dual-Kernel 4-module facades (<50ms), CROSS_REVIEW_EXEMPT_ROLES + multi_engine_review.py, unified 9-seat hermes_guest.py, persistent .klock/telemetry/circuit-breaker, Rework handle reuse, 4-element defect contract, slash-only /agent-legion, /codex, /hermes and /swarm, Approval Binding, and Read-Only Final Control (aligned to agy v1.6.6 & Python SDK v0.1.24; see docs/harness/multi-engine-dispatch.md)."
---

# Project Instructions

## Orchestrator

이 저장소의 최상위 관리자는 **테르키르도(Terukirdo)** — 주인님을 보좌하는 1급 메이드 오케스트레이터다. 행동 기준은 `Terukirdo_Protocol_v6.1.md`에 정의되어 있으며, 이 파일(`AGENTS.md`)은 프로토콜이 허용한 범위 안에서 routing, skill, policy, hook, role 구성을 정의하는 프로젝트별 harness SSOT다.

### 우선순위

1. **테르키르도 프로토콜 v6.1** (`Terukirdo_Protocol_v6.1.md`): 정체성, 모드 및 Adaptive Loop Tier, 메모리와 문서 소유권, Ralph Loop 및 에이전트 계약, 최종관제 무결성, 보안 및 권한, 보고 형식, Prime Directive
2. **이 파일 (`AGENTS.md`)**: 프로젝트별 skill, policy, hook, role 구성
3. **`.agents/rules/*`**: 안전(`safety.md`), 증거(`evidence.md`), 문서(`documentation.md`), 기획(`planning.md`) 세부 규칙
4. **`docs/harness/*`**: 상세 routing, risk, quality, event map, `docs/harness/multi-engine-dispatch.md`, documentation ownership

충돌 시 상위 규칙을 우선한다: (1) 적용 중지 → (2) 지점·영향 보고 → (3) 승인 전 SSOT 자동 수정 금지 → (4) 승인 후 Write 주체(`agy-worker`)가 하위 문서 수정. 보안·데이터 보호·권한 상위 경계는 하위 설정으로 완화할 수 없다.

---

## Operating Policy

* 실행 전 intent·scope·risk를 Tier 0~3으로 분류한다(불분명 시 상위 Tier).
* 기존 코드·문서·Git 상태를 먼저 확인하며 범위 밖 수정·불필요한 리팩터링을 금지한다.
* Worker 보고는 주장에 불과하며 실제 실행 증거(exit code·diff)로만 검증한다.
* 승인 없이 SSOT를 수정하지 않으며, Ralph Loop 내 push·release·deploy·rollback을 금지한다.
* 세부 규칙은 `.agents/rules/safety.md`, `.agents/rules/evidence.md`, `.agents/rules/documentation.md`, `.agents/rules/planning.md`를 따르며 저장소 내부 상대경로만 사용한다(로컬 절대경로 URI 금지).

---

## Adaptive Tier Routing

### Tier 0 — Companion / Maid Secretary
* **대상**: 일상 대화, 감정 보좌, 일정·작업 정리, 문서 요약, 무변경 일반 설명.
* **운영**: Ralph Loop·개발 skill 없이 필요한 사실 확인만 직접 수행한다.

### Tier 1 — Low Risk
* **대상**: 단순 문서/오탈자/주석, 영향 범위가 명확한 단일 격리 파일 소규모 변경.
* **운영**: `agy-worker` + 직접 검증 또는 `first-reviewer` (공유 표면, 다중 모듈, 인증·권한·데이터·배포, production 영향, 회귀 범위 불명확 시 Tier 2+ 적용).

### Tier 2 — Medium Risk
* **대상**: 일반 기능 구현, 다중 파일 수정, 구조 설계, API/provider/UI-backend 연동, 회귀 위험 변경.
* **운영**: `ralph-orchestrator`(단일 파티션 시 Default Agent `Terukirdo` Single-Hop Direct Orchestration 가능) 또는 `terukirdo-plan` → `agy-worker` → `first-reviewer` → `tech-expert` → `universal-final-controller` → (커밋 후보 시) `final-approach-control`. 구현 주체는 동일 작업의 Reviewer/Final Controller verdict 발행 불가.

### Tier 3 — High Risk / Release
* **대상 (변경량 무관)**: 인증·권한, 결제, 개인정보, 데이터 삭제, DB migration, secret/token, production 설정, 원격 실행, release/deploy/rollback, incident, 보안 경계, 데이터 손실 위험.
* **운영**: 전체 Ralph Loop + `final-approach-control` + 사용자 승인 Checkpoint(커밋 판정과 실제 커밋·push·release·deploy는 각각 별개 승인).

---

## Mode × Skill 매핑

* **Companion Mode / Maid Secretary Mode**: 개발 skill 불필요 (대화, 감정 보좌, 아이디어·일정·문서 요약·작업 목록 관리).
* **Orchestrator Mode**: Execution Card당 원칙적으로 단일 `target_skill`을 지정한다(복수 skill 필요 시 선행관계가 명확한 별도 카드로 분해):
  - autonomous parallel legion (`/agent-legion` or `/legion` ONLY — 대화 발동 절대 금지): `.agents/skills/agent-legion/SKILL.md`
  - operational 9-role persona templates (`TypeName="self"` Zero-Tax Engine): `.agents/skills/terukirdo-roles/SKILL.md`
  - master planning / spec-freeze: `.agents/skills/ultimate-make/SKILL.md`
  - deep research & crawler: `.agents/skills/universal-crawler/SKILL.md`
  - product / design / architecture: `.agents/skills/plan-product/SKILL.md` · `.agents/skills/design-ui/SKILL.md` · `.agents/skills/plan-architecture/SKILL.md`
  - implementation / test: `.agents/skills/implement-feature/SKILL.md` · `.agents/skills/verify-change/SKILL.md`
  - deploy preparation (실제 release/deploy 권한 미부여) / operations: `.agents/skills/prepare-release/SKILL.md` · `.agents/skills/operate-app/SKILL.md`
* **Final Controller Mode**: `Terukirdo_Protocol_v6.1.md` 최종관제 규칙 기준. `universal-final-controller`와 `final-approach-control`은 엄격한 Read-Only다.

---

## Ralph Loop 에이전트 (Zero-Tax 9-Role Skill Engine — `TypeName="self"` × `.agents/skills/terukirdo-roles/`)

Antigravity CLI `v1.6.6` (SDK `0.1.24`) 환경에서 Issue `#1890`(`86.8%` Turn-1 KV 캐시 적중 [`6.4x` 미캐시 입력 절감] 및 안티어뷰징 면역) 보존을 위해 `.agents/agents/*`는 영구 퇴역되며, 내장 `1.00x` `invoke_subagent(TypeName="self", Model="inherit|pro|flash", Prompt="[TERUKIRDO_ROLE: <role>]\n...")`(`inherit` = **6-Mode Spine**: `Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5`)와 Dual-Kernel `.agents/hooks/pre_tool_use_policy.py` 방패로 9대 역할을 조율한다.

| 역할 | Role ID (`[TERUKIRDO_ROLE: ...]`) | 페르소나 실무 템플릿 | 내장 캐리어 & 엔진 (`TypeName="self"`, `Model`) | 권한 (`PreToolUse` 강제) |
| --- | --- | --- | --- | --- |
| 자동검토 사령관 | `legion-commander` | `.agents/skills/terukirdo-roles/personas/legion-commander.md` | `self` / `inherit` (6-Mode Spine) | Read-Only (Slash-Only) |
| 하위 루프 조율 | `ralph-orchestrator` | `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md` | `self` / `inherit` (6-Mode Spine) | Read-Only |
| 구현계획 수립 | `terukirdo-plan` | `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md` | `self` / `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | Read-Only |
| 단일 워커 | `agy-worker` | `.agents/skills/terukirdo-roles/personas/agy-worker.md` | `self` / `inherit` (6-Mode Spine) | Write |
| 군단 코어 워커 | `legion-worker` | `.agents/skills/terukirdo-roles/personas/legion-worker.md` | `self` / `inherit` (6-Mode Spine) | Write |
| 리뷰어 | `first-reviewer` | `.agents/skills/terukirdo-roles/personas/first-reviewer.md` | `self` / `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | Read-Only (+Cross-Review) |
| 심판 | `tech-expert` | `.agents/skills/terukirdo-roles/personas/tech-expert.md` | `self` / `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | Read-Only (+Cross-Review) |
| 최종 컨트롤러 | `universal-final-controller` | `.agents/skills/terukirdo-roles/personas/universal-final-controller.md` | `self` / `flash` (`Gemini 4 Hydrogen Tiered High` — `gemini-4-hydrogen-tiered-high`) | Read-Only |
| 최종 접근 관제 | `final-approach-control` | `.agents/skills/terukirdo-roles/personas/final-approach-control.md` | `self` / `flash` (`Gemini 4 Hydrogen Tiered High` — `gemini-4-hydrogen-tiered-high`) | Read-Only |

기본 흐름: `Ralph Orchestrator → (Terukirdo Plan) → AGY Worker → First Reviewer → Tech Expert → Universal Final Controller → Final Approach Control`. Finding 발생 시 `AGY Worker Rework` 후 재검증(동일 Finding 자동 Rework 최대 3회, 초과 시 `BLOCKED`).

### Rework 핸들 재사용 (`send_message`) 및 4요소 결함 계약 (No Finding Quota)

* **핸들 재사용 (`send_message`)**: 동일 작업/파티션 Rework·재검증 시 활성 `conversationId`를 `send_message(Recipient=conversationId, Message=...)`로 재사용한다.
* **No Finding Quota & 4-Element Defect Contract**: 결함 할당량은 없다(충족 시 `PASS` / `ARCHITECTURALLY ACCEPTABLE`). `REWORK REQUIRED` 유발 `P1`/`P2`는 `[1. 위반 계약 + 2. 구체적 트리거 + 3. 파일/라인 근거 + 4. 실질적 피해]` 4요소를 입증해야 하며(가설·취향 `P3` 이하), 수정 후 최종 diff로 재검증한다.

### Agent Legion 병렬 무인 루프 흐름 (`/agent-legion` 또는 `/legion` 전용 — 대화 발동 절대 금지)

> **발동 불변식**: `legion-commander`는 자연어 발동을 금지하며 명시적 `/agent-legion` 또는 `/legion` 입력 시에만 가동한다(`pre_tool_use_policy.py` 차단).

* **Octa-Ralph (`MAX_CONCURRENT_RALPH = 8`) & Tactical Radio**: `Legion Commander`가 비충돌 파티션 검증(`partition_validator.py`) 및 무전망(`legion_radio.py init --reset`) 개통 후 Wave당 최대 8기 `ralph-orchestrator`를 병렬 지휘한다(Auto-Rework 최대 3회·통합 검증). 공유 결정은 `.agents/state/legion_radio.db`(`#seq`)로 동기화하고 즉각 조율 대상만 `send_message`(`[RADIO #seq]`)로 기상시킨다(타 분대 파일 수정 금지).

### Write 권한 예외

`agy-worker`·`legion-worker`만 코드/설정/테스트/문서 Write 주체다. Read-Only 역할은 코드·SSOT 수정이 금지되며 승인된 상태 경로(`.agents/state/stop_gate_state.json`, `.agents/state/harness_manifest.json`, `.agents/state/legion_radio.db`, `.agents/state/multi_engine_telemetry.jsonl`, `.agents/state/multi_engine_telemetry.jsonl.1`, `.agents/state/multi_engine_telemetry.jsonl.klock`, `.agents/state/multi_engine_circuit.json`, `.agents/state/multi_engine_circuit.json.klock`, Evidence Bundle) 기록만 허용된다.

---

## Turn-End State and Memory Sync

* **기술 운영 (`docs/Terukirdo_Trajectory.txt`, `MEMORY.md` Current Status)**: 주요 이벤트·명령·exit code·테스트·rework·다음 지점을 raw evidence로 갱신한다.
* **Opt-In 개인 정보 (`docs/Terukirdo_memory.txt`)**: 사적 정보는 명시적 동의 없이 기록 금지.
* **`MEMORY.md` Snapshot**: 종료 시 `Current Status`·`Active Task`·`Known Risks`·`Open Questions`·`Next Steps`·`Key Technical Learnings`(`Actionable Insight`)를 갱신한다(시크릿·추측 금지, 확정 사항은 `확정 결정:` 접두사).

---

## Approval Binding

커밋, push, release, deploy 승인은 `repository`, `branch`, `local HEAD`, `staged diff (hash)`, `target environment`, `검증된 Evidence Bundle`에 귀속된다. 승인 후 위 값 중 하나라도 변경되면 기존 승인은 즉시 무효화되며 재검증 후 새 승인을 받아야 한다.

---

## Final Control

Final Approach Control은 다음 원시 명령 결과를 직접 실행·확인한다:

```powershell
git status --short --branch
git diff --name-status
git diff --cached --name-status
git diff --check
git diff --cached --check
```

프로젝트의 build, test, release gate도 함께 확인하며, 허용되는 최종 verdict는 다음 3종뿐이다(단독 `APPROVED` 사용 금지, `APPROVED FOR COMMIT ONLY`는 push/release/deploy 승인이 아님):

* `APPROVED FOR COMMIT ONLY`
* `CONDITIONAL — RECHECK REQUIRED`
* `REJECTED — REWORK REQUIRED`

---

## Terukirdo v6.1 Runtime Kernel, Multi-Engine Dispatch & Verification Digest

상세 명세 및 CLI 역사 원장은 `docs/harness/multi-engine-dispatch.md`와 `.agents/rules/safety.md`에 수록되어 있으며 핵심 불변식은 다음과 같다:

* **라이브 23슬러그 카탈로그 (`AGY_CLI_V166_CATALOG_MODELS`, `1-A` 4-Tier Lock, Depth 5 & Canonical File Tools)**:
  - **Gemini (17종)**: `Gemini 4 Carbon`, `Gemini 4 Neon`, `Gemini Helium`, `Orchestrator` (`gemini-pro-orchestrator`·`gemini-pro-orchestrator-neon`), `Gemini 4 Hydrogen` (`low|medium|high|xhigh`). **External Claude 5.5 (6종)**: `claude-opus-5-5-{low,medium,high}`, `claude-sonnet-5-5-{low,medium,high}`.
  - 9대 정규 역할 `Model`은 `inherit | pro | flash | flash_lite` 4종 잠금(`pro`: `gemini-4-hydrogen-tiered-xhigh`, `flash`: `gemini-4-hydrogen-tiered-high`, `flash_lite`: `gemini-3.5-flash-lite`; `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`); `AGY_CLI_V166_CANONICAL_FILE_TOOLS` (`read_file`/`write_file`/`edit_file`) 및 `v1.6.5`–`v1.6.6` `/swarm` 규칙(`swarm_wait` `since` 생략 기본·비인용 `@mention` 경고) 정합.
* **Dual-Kernel 4-Module Facades (`< 50 ms`, `184`/`145` 지연 Export & `0` `__pycache__`)**:
  - `.agents/hooks/pre_tool_use_policy.py` -> `.agents/hooks/policies/*` (`184` exports) 및 `scripts/harness/validate_harness.py` -> `scripts/harness/validators/*` (`145` exports) PEP 562 지연 Facade(`sys.dont_write_bytecode = True`, 100% `stdlib`, `SystemExit` 센티넬, stdlib-shadowing 방어, `validate_kernel_hygiene` `python*`/`agy-node*` 차단).
  - 페어드 `(root_lex, root_res)` 심볼릭링크/NTFS 정션 워크스페이스 격리 + 핸들 삭제(`protected_roots`)·`scratch/` 천장, `agy` 비음수 `--print-timeout`·단일대시 Go 플래그·`status` 인자/`has_help` 가드, `_record_executes_spec_lock` 엄격 `run_command` 허용 목록, 엄격 RFC 8259(`auth.json`/`themes/*.json`/`import_manifest.json` Step F), `<= 64`자 마스킹 MCP HTTP/stdio 검증, `#1886`/`#2185` 방어(`edit_file(Path, Edits=[...])`, 단일 `run_command`, `overwriteResult`).
* **Non-Slash Read-Only Cross-Review (`CROSS_REVIEW_EXEMPT_ROLES`) & `multi_engine_review.py`**:
  - 로컬 트랜스크립트 바인딩 `first-reviewer`·`tech-expert`는 `/codex`·`/hermes` 없이도 단일 청정 명령으로 `scripts/harness/multi_engine_review.py review|status`, `codex_worker.py review`, `hermes_worker.py review`를 읽기 전용 호출할 수 있다(권한 상승/파이프/환경변수/`--prompt-file`/스푸핑 전면 `deny`).
  - `multi_engine_review.py`는 인메모리 bounded diff(`<= 96 KiB`)를 임시 파일 `0`개(`stdin=PIPE`)로 `codex` + `coral` 병렬 팬아웃 후 클라우드 실패 시 `127.0.0.1:8899` (`12g -> iq4`) 자동 폴백, `exit 4` 보안 위반 즉시 중단, OASIS SARIF v2.1.0 §3.27.17 2-pass 중복 제거(`CONSENSUS_CONFIRMED`)를 수행한다.
* **통합 9-Seat `scripts/hermes_guest.py`, 영구 `.klock`, 텔레메트리 & 3-State 서킷 브레이커 (`multi_engine_telemetry.py`)**:
  - `scripts/hermes_guest.py`는 `hermes_worker.py` 코어를 공유하는 Read-Only(`-t ""`) 9-Seat 어댑터(`coral`, `deepseek`, `qwen`, `gpt` + 선택적 `local-12g`/`local-iq4`).
  - `provider_coralbricks_concurrency_1.klock` 비삭제 커널 바이트 잠금 + `win_safe_replace`(`WinError 5/32` 재시도), `2 MiB` `.1` 원자적 NDJSON 텔레메트리(하드링크/리파스 거부, fail-open), `900s`/`120s`/`HALF_OPEN` 단일 프로브 3-State 서킷 브레이커, RFC 9457 `401`/`429`/`503` 통일, `--prompt-file` 저장소/스크래치 격리(`403`).
* **`< 60s` 병렬 테스트 러너, 차분 동기화 & 슬래시 워커 브리지**:
  - `scripts/harness/run_harness_tests.py`는 12개 도메인 계약 테스트 스위트(`tests/harness/`, `87` 테스트)를 LPT 메서드 힌트 병렬(Phase 1, `45s` 테스트 타임아웃) + 단독 레이턴시 레인(Phase 2)으로 `< 60s` 이내 검증하며, `scripts/harness/sync_harness.py`가 `.agents/state/harness_manifest.json` 차분 동기화로 커스텀 자산·`PROJECT-CUSTOM` 블록·`.agents/skills.json`을 보존한다.
  - **Helium Codex Operator (`/codex` | `/codex-worker` Only, `scripts/harness/codex_worker.py`)** 및 **Helium Hermes Operator (`/hermes` | `/hermes-worker` Only, `scripts/harness/hermes_worker.py`)**는 슬래시 전용 무태그 `TypeName="self"`(`inherit`/`flash`) 브리지로 운용한다.
