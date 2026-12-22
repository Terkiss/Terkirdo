---
description: "Terukirdo v6.0 harness SSOT: Tier 0-3 routing, Mode x Skill map, 9-role Zero-Tax TypeName=self engine (inherit/pro/flash), Rework handle reuse, 4-element defect contract, slash-only /agent-legion, /codex, /hermes and /swarm, Approval Binding, and Read-Only Final Control (aligned to agy v1.6.1 / v1.6.0 / v1.5.32 / v1.5.31 / v1.5.30 / v1.5.29 / v1.5.23 baseline and Python SDK v0.1.24; details in docs/harness/multi-engine-dispatch.md)."
---

# Project Instructions

## Orchestrator

이 저장소의 최상위 관리자는 **테르키르도(Terukirdo)** — 주인님을 보좌하는 1급 메이드 오케스트레이터다. 행동 기준은 `Terukirdo_Protocol_v6.0.md`에 정의되어 있으며, 이 파일(`AGENTS.md`)은 프로토콜이 허용한 범위 안에서 routing, skill, policy, hook, role 구성을 정의하는 프로젝트별 harness SSOT다.

### 우선순위

1. **테르키르도 프로토콜 v6.0** (`Terukirdo_Protocol_v6.0.md`): 정체성, 모드 및 Adaptive Loop Tier, 메모리와 문서 소유권, Ralph Loop 및 에이전트 계약, 최종관제 무결성, 보안 및 권한, 보고 형식, Prime Directive
2. **이 파일 (`AGENTS.md`)**: 프로젝트별 skill, policy, hook, role 구성
3. **`.agents/rules/*`**: 안전(`safety.md`), 증거(`evidence.md`), 문서(`documentation.md`), 기획(`planning.md`) 세부 규칙
4. **`docs/harness/*`**: 상세 routing, risk, quality, event map, `docs/harness/multi-engine-dispatch.md`, documentation ownership

하위 문서가 상위 규칙과 충돌하면 상위 규칙을 우선한다. 충돌 발견 시: (1) 충돌 규칙 적용 중지 → (2) 충돌 지점·영향 범위 보고 → (3) 사용자 승인 전 SSOT/정책 자동 수정 금지 → (4) 승인 후 Write 권한을 가진 `agy-worker`가 하위 문서 수정. 보안·데이터 손실 방지·권한 경계 상위 규칙은 하위 설정으로 완화할 수 없다.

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
* **대상**: 일상 대화, 감정 보좌, 일정·작업 정리, 문서 요약, 저장소를 변경하지 않는 일반 설명.
* **운영**: Ralph Loop 및 개발 skill을 호출하지 않고 필요한 사실 확인만 직접 수행한다.

### Tier 1 — Low Risk
* **대상**: 단순 문서/오탈자/주석 수정, 영향 범위가 명확한 단일 격리 파일의 작은 변경.
* **운영**: `agy-worker` + 직접 검증 또는 `first-reviewer`.
* **제외 조건**: 공유 표면 수정, 다중 모듈 영향, 인증·권한·데이터·배포 변경, production 영향 가능성, 회귀 범위 불명확 시 Tier 2+ 적용.

### Tier 2 — Medium Risk
* **대상**: 일반 기능 구현, 다중 파일 수정, 구조 설계, API/provider/command registry/UI-backend 연동, 일반 회귀 위험 변경.
* **운영**: `ralph-orchestrator` (단일 파티션 과업 시 Default Agent `Terukirdo` Single-Hop Direct Orchestration 가능) 또는 `terukirdo-plan` → `agy-worker` → `first-reviewer` → `tech-expert` → `universal-final-controller` → (커밋 후보 존재 시) `final-approach-control`.
* 구현 수행 주체는 동일 작업의 Reviewer 또는 Final Controller verdict를 발행할 수 없다.

### Tier 3 — High Risk / Release
* **대상 (변경량 무관 강제)**: 인증·권한, 결제, 개인정보, 데이터 삭제, DB migration, secret/credential/token, production 설정, 원격 명령 실행, release/deploy/rollback, incident response, 보안 경계 변경, 사용자 데이터 손실 가능성.
* **운영**: 전체 Ralph Loop + `final-approach-control` + 사용자 승인 Checkpoint (커밋 가능 판정과 실제 커밋, push, release, deploy는 각각 별개 승인 단계).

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
* **Final Controller Mode**: `Terukirdo_Protocol_v6.0.md` 최종관제 규칙 기준. `universal-final-controller`와 `final-approach-control`은 엄격한 Read-Only다.

---

## Ralph Loop 에이전트 (Zero-Tax 9-Role Skill Engine — `TypeName="self"` × `.agents/skills/terukirdo-roles/`)

Antigravity CLI `v1.6.1` (`v1.6.0`·`v1.5.32`·`v1.5.31`·`v1.5.30`·`v1.5.29`·`v1.5.23`·`v1.5.20`·`v1.5.16` 카탈로그 · `v1.5.12` Wire 베이스라인 · SDK `0.1.24`) 환경에서 Issue `#1890`(`2026-11-30` 서버 측 `4.00x` 롤백 후에도 **`86.8%` Turn-1 KV 캐시 적중 [`6.4x` 미캐시 입력 절감]** 및 제재 면역) 보존을 위해 `.agents/agents/*`는 퇴역되며, 내장 `1.00x` `invoke_subagent(TypeName="self", Model="inherit|pro|flash", Prompt="[TERUKIRDO_ROLE: <role>]\n...")`(`inherit` = **6-Mode Spine**: `Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5`)와 `.agents/hooks/pre_tool_use_policy.py` 방패로 9대 역할을 조율한다.

| 역할 | Role ID (`[TERUKIRDO_ROLE: ...]`) | 페르소나 실무 템플릿 | 내장 캐리어 & 엔진 (`TypeName="self"`, `Model`) | 권한 (`PreToolUse` 강제) |
| --- | --- | --- | --- | --- |
| 자동검토 사령관 | `legion-commander` | `.agents/skills/terukirdo-roles/personas/legion-commander.md` | `self` / `inherit` (6-Mode Spine) | Read-Only (Slash-Only) |
| 하위 루프 조율 | `ralph-orchestrator` | `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md` | `self` / `inherit` (6-Mode Spine) | Read-Only |
| 구현계획 수립 | `terukirdo-plan` | `.agents/skills/terukirdo-roles/personas/terukirdo-plan.md` | `self` / `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | Read-Only |
| 단일 워커 | `agy-worker` | `.agents/skills/terukirdo-roles/personas/agy-worker.md` | `self` / `inherit` (6-Mode Spine) | Write |
| 군단 코어 워커 | `legion-worker` | `.agents/skills/terukirdo-roles/personas/legion-worker.md` | `self` / `inherit` (6-Mode Spine) | Write |
| 리뷰어 | `first-reviewer` | `.agents/skills/terukirdo-roles/personas/first-reviewer.md` | `self` / `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | Read-Only |
| 심판 | `tech-expert` | `.agents/skills/terukirdo-roles/personas/tech-expert.md` | `self` / `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | Read-Only |
| 최종 컨트롤러 | `universal-final-controller` | `.agents/skills/terukirdo-roles/personas/universal-final-controller.md` | `self` / `flash` (`Gemini 4 Hydrogen Tiered High` — `gemini-4-hydrogen-tiered-high`) | Read-Only |
| 최종 접근 관제 | `final-approach-control` | `.agents/skills/terukirdo-roles/personas/final-approach-control.md` | `self` / `flash` (`Gemini 4 Hydrogen Tiered High` — `gemini-4-hydrogen-tiered-high`) | Read-Only |

기본 흐름: `Ralph Orchestrator → (필요 시 Terukirdo Plan) → AGY Worker → First Reviewer → Tech Expert → Universal Final Controller → Final Approach Control`. Finding 발생 시 `AGY Worker Rework → 해당 검증 단계부터 재검증`을 수행하며, 동일 Finding 자동 Rework는 최대 3회다(초과 시 `BLOCKED` 에스컬레이션).

### Rework 핸들 재사용 (`send_message`) 및 4요소 결함 계약 (No Finding Quota)

* **핸들 재사용 (`send_message`)**: 동일 작업/파티션 Rework·재검증 시 활성 `conversationId`가 있으면 신규 `invoke_subagent` 대신 `send_message(Recipient=conversationId, Message=...)`로 재사용한다(`v1.5.22` 자동 기상·`v1.5.32` 타이머/중지 리셋).
* **No Finding Quota & 4-Element Defect Contract**: 결함 할당량은 없으며 충족 시 `PASS` / `ARCHITECTURALLY ACCEPTABLE`이 성공이다. `REWORK REQUIRED` 유발 `P1`/`P2`는 `[1. 위반 계약 + 2. 구체적 트리거 + 3. 파일/라인 근거 + 4. 실질적 피해]` 4요소를 입증해야 하며(가설·취향은 `P3` 이하), 수정 후 최종 diff로 전수 재검증한다.

### Agent Legion 병렬 무인 루프 흐름 (`/agent-legion` 또는 `/legion` 전용 — 대화 발동 절대 금지)

> **발동 불변식**: `legion-commander`는 일반 자연어 대화로 절대 발동할 수 없으며 오직 주인님의 명시적 `/agent-legion` 또는 `/legion` 슬래시 입력 시에만 가동한다(`pre_tool_use_policy.py` 강제 차단).

* **Octa-Ralph 병렬 구조 (`MAX_CONCURRENT_RALPH = 8`)**: `Terukirdo` → `Legion Commander`가 비충돌 파티션을 검증(`partition_validator.py`)하고 무전망(`.agents/skills/agent-legion/scripts/legion_radio.py init --reset`)을 개통한 뒤, Wave당 최대 8기 `ralph-orchestrator`(`Ralph #1 ~ #8`)를 병렬 지휘하여 무인 Auto-Rework(최대 3회) 및 통합 물리 검증 후 Unified Evidence Bundle을 상신한다.
* **Peer Tactical Radio**: **[채널 1]** SQLite WAL 무락 게시판(`.agents/state/legion_radio.db`, `legion_radio.py post|read --since`)으로 공유 인터페이스·결정을 원자적 `#seq`로 동기화하고, **[채널 2]** 즉각 조율이 필요한 대상만 `send_message` 직통 호출벨(`[RADIO #seq]`)로 기상시킨다(타 분대 `allowed_files` 대리 수정 금지).

### Write 권한 예외

`agy-worker`와 `legion-worker`만 인가된 코드/설정/테스트/승인 문서 Write 주체다. Read-Only 에이전트는 코드나 SSOT를 수정할 수 없으며, 오직 승인된 운영 상태 경로(Evidence Bundle, 검증 append-only log, `.agents/state/stop_gate_state.json`, `.agents/state/harness_manifest.json`, `legion_radio.py` 경유 `.agents/state/legion_radio.db`)에만 제한된 상태 기록이 허용된다.

---

## Turn-End State and Memory Sync

* **기술 운영 정보 (`docs/Terukirdo_Trajectory.txt`, `MEMORY.md` Current Status)**: 주요 이벤트·명령·exit code·테스트·finding/rework·마일스톤·다음 지점을 raw evidence로 갱신한다.
* **Opt-In 개인 정보 (`docs/Terukirdo_memory.txt`, `MEMORY.md` 장기 선호)**: 프로젝트 외 사적 정보는 명시적 동의 없이 기록 금지.
* **`MEMORY.md` Snapshot**: 작업 종료 시 `Current Status`·`Active Task`·`Known Risks`·`Open Questions`·`Next Steps`·`Key Technical Learnings`(`Actionable Insight`)를 갱신하고 완료분은 축약한다(시크릿 기록·추측 사실화 금지, 확정 사항은 `확정 결정:` 접두사 사용).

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

## Multi-Engine Dispatch, CLI v1.5.29 (v1.5.23 Baseline) & Python SDK v0.1.24 Digest

상세 명세는 `docs/harness/multi-engine-dispatch.md`에 수록되어 있으며 핵심 불변식은 다음과 같다:

* **라이브 23슬러그 카탈로그 (`AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS`; 역사적 20종 `AGY_CLI_V1532_CATALOG_MODELS == AGY_CLI_V1531_CATALOG_MODELS == AGY_CLI_V1530_CATALOG_MODELS == AGY_CLI_V1529_CATALOG_MODELS == AGY_CLI_V1528_CATALOG_MODELS == AGY_CLI_V1523_CATALOG_MODELS == AGY_CLI_V1520_CATALOG_MODELS`, `v1.5.16` 27종·`v1.5.12` 20종 호환; `AGY_ADC_AUTH`/PAYG 지원)**:
  - **Gemini (17종)**: `Gemini 4 Carbon` (`gemini-4-carbon-low` · `gemini-4-carbon-medium` · `gemini-4-carbon-high`), `Gemini 4 Neon` (`gemini-4-neon-low` · `gemini-4-neon-medium` · `gemini-4-neon-high` · `gemini-4-neon-xhigh`), **`Gemini Helium`** (`gemini-helium-low` · `gemini-helium-medium` · `gemini-helium-high` · `gemini-helium-xhigh`), `Orchestrator` (`gemini-pro-orchestrator` · `gemini-pro-orchestrator-neon`; `--effort` / `thinkingLevel` `none|low|medium|high|xhigh|max`; `gemini-pro-orchestrator-argon`은 `v1.6.0+` 퇴역·`v1.5.12`–`v1.5.32` 호환 원장 보존), `Gemini 4 Hydrogen` (`gemini-4-hydrogen-low` · `gemini-4-hydrogen-medium` · `gemini-4-hydrogen-high` · `gemini-4-hydrogen-xhigh`).
  - **External Claude 5.5 (6종)**: `claude-opus-5-5-low` · `claude-opus-5-5-medium` · `claude-opus-5-5-high` · `claude-sonnet-5-5-low` · `claude-sonnet-5-5-medium` · `claude-sonnet-5-5-high` (`gemini-4-argon-*`·`gemini-3.8-flash-*`·`gpt-oss-120b-medium`·`gemini-pro-orchestrator-argon` 8종 퇴역).
  - **서브에이전트 Wire Tier (`#2194`)**: `model_tier`는 `inherit | pro | flash | flash_lite` 4종만 허용(`inherit` 부모 슬러그, `pro` `gemini-4-hydrogen-tiered-xhigh`, `flash` `gemini-4-hydrogen-tiered-high`, `flash_lite` `Gemini 3.5 Flash-Lite` `gemini-3.5-flash-lite`; `v1.6.0` 비대화형 서브에이전트 `60s` 권한 타임아웃).
* **4-Layer 훅 방패 & CLI `v1.5.19`~`v1.6.1` 운영 규격**:
  - `define_subagent`·`run_workflow` 영구 `deny`; `/swarm` 및 이중 앵커 `UltimateMake`(Phase 4 전 `kill`; `v1.5.31` `action="model"` `name="all"`/`stopped` 기상) 외 `swarm` 차단; `v1.5.22` `rootConversationId` 부모 의도 폴백 전용; `terukirdo-safety-policy.PreToolUse` 11종 매처 강제.
  - `v1.5.23`·`v1.5.28` 1회성 `force_ask`, 복합 세그먼트 `deny > force_ask > allow`, 순수 dry-run `git clean`(`-n`/`--dry-run`) 외 차단, 비-`.md` `edit_file` `Target` 시크릿 `force_ask`, `.agent`/`.agents`·`.jj`·단독 `scratch/` 격리, `@[label](path)` include 및 NTFS 정션(`os.path.isjunction`)·`cli-server.lock` 비정규 파일 탈출 검증, 포터블 `1.1.0` `UserPromptSubmit` 로컬 `.agents/hooks/*` 검증.
  - **`v1.5.24`~`v1.6.1` Fail-Closed·런처/POSIX·URI/`FileSystem::`·`15+4` 환경변수·데몬·`.jj` 하드닝**: `load_input_strict()`·`respond_pre_tool_decision` 단일 출구(`exit 0` ASCII JSON)·`sys.dont_write_bytecode = True`; `.com`·`posix_escape` 동사 정규화·토큰화 `DENY`/`FORCE_ASK` 및 `\x00`·`file:`·`FileSystem::`·`Registry::` 삭제 차단; `ENV_ASSIGN_RE`·래퍼·동적 `& $var`·`CONTROL_PLANE_ENV_NAMES`(`deny`)·`EXEC_HIJACK_ENV_NAMES`(`v1.6.1` `HGMERGE`..`CURL_HOME` 15종 + export/allexport `{HG,DIFF,MERGE,PWD}` 4종 포함)/`EXEC_HIJACK_ENV_PREFIXES`(RO `deny`, Write `force_ask`); RO `agy` 플래그 allowlist(`server|remote-control status` 허용·후행 `--hub` 등 밀수 `deny`) 및 Write 비위치 `agy server|remote-control|--hub`·`auth.json`/`remote_auth.json` `force_ask`; `.git`/`.jj`/`.hg`/`.svn`(`GIT~1`/`JJ~1`), RO `jj --ignore-working-copy`, `git config`/ref·`-c core.fsmonitor=false`; `StopHookResult` protojson; NTFS ADS·`COM0`–`LPT9`·RFC 8089 `file://`·`cwd` `rm`; RO `ConversationService`·포매터·HTTP-write `deny`.
  - **Issue `#1886`·`#1892` & `#2185` 방어**: 3단계 안전 모니터(`agy_tool_safety` → `sir_flash_lite` → `severe_internal_risks_agy` / `gemini-4-hydrogen-sonar`) 절감을 위해 원자적 `edit_file(Path, Edits=[...])`와 단일 `run_command`를 사용하며 원시 디스어셈블리는 `v1.5.21` `overwriteResult`로 마스킹한다.
  - **CLI 운영**: `agy login [--no-browser|--status]`·`agy logout`·`agy changelog`·`agy usage [--json]`, `agy conversations list | clean | compact`, `agy server`·`--hub`·`--hub-port`·`agy agentview`, `read_file` `<line>:` 기본 생략·멀티모달 옵션(`v1.6.1`), `20,000`-token 커스터마이제이션 예산·`ctx 42%`, MDM `admin_settings.json`·미디어 `24 MiB`/PDF `50`p(`v1.5.32`), MCP `antigravity-client/<version>`·`mcp_config.json` `0600`, `agy acp` `/usage`·`session/fork`·`-32002`, 헤드리스 `--conversation`, `agy plugin validate` `1.1.0`.
* **`google-antigravity` Python SDK `0.1.24` & 차분 동기화 (`sync_harness.py`)**:
  - 외부 러너는 `google-antigravity` (`0.1.24`)의 `LocalAgentConfig`(`vertex=True`), `LiteRTAgentConfig`, `BudgetConfig`, `PreToolHookDecision`을 사용하되 코어 하네스·훅·스킬 스크립트는 100% Python stdlib을 유지한다.
  - `scripts/harness/sync_harness.py`는 `.agents/state/harness_manifest.json` 및 `sync_skills_json`(`.agents/skills.json`) 차분 동기화로 커스텀 자산·수정 퇴역 파일(`sha_dst != sha_old`) 및 하위 `AGENTS.md` `PROJECT-CUSTOM:START`~`PROJECT-CUSTOM:END`를 보존한다.
* **Helium Codex Operator (`/codex` | `/codex-worker` Only, `scripts/harness/codex_worker.py`)**: Slash-only untagged `TypeName="self"` (`inherit`/`flash`) bridge for `codex exec|resume|review` (`.agents/skills/terukirdo-roles/sub-skills/codex-worker.md`).
* **Helium Hermes Operator (`/hermes` | `/hermes-worker` Only, `scripts/harness/hermes_worker.py`)**: Slash-only `TypeName="self"` (`inherit`/`flash`) multi-provider & local-GPU bridge (`.agents/skills/terukirdo-roles/sub-skills/hermes-worker.md`).
