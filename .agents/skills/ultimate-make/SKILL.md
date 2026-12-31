---
name: ultimate-make
description: >-
  Master Planning Harness and Spec-Freeze Entry Point for Terukirdo v6.1. Ingests raw product ideas and executes a 3-Pillar Triangulation Engine powered by Antigravity CLI v1.6.6 Native Swarm & Zero-Tax TypeName="self" fallback: (1) Socratic Master-Maid Dialogue & Roster Mode Selection, (2) Parallel Research Scouts on the Swarm Board (up to 1-hour deep research), and (3) 5-Persona or 9-Seat Grand Council (9 seats (5 native + 4 guest)) Adversarial Conference on the Swarm Board (with mandatory pre-Phase-4 kill teardown). After deterministic Python validation (validate_spec_lock.py), produces the final Frozen Spec Report for Master's review and approval. Never starts Ralph Loop implementation without Master's explicit permission.
---

# UltimateMake (마스터 기획 하네스 — Terukirdo v6.1 × CLI v1.6.6 Native Swarm & Zero-Tax Engine)

**UltimateMake**는 주인님의 모호한 아이디어를 **"3각 지능 검증(Triangular Verification)"**과 **Antigravity CLI `v1.6.6`**(라이브 23슬러그 `AGY_CLI_V166_CATALOG_MODELS`, `1-A` 4-Tier `Model` 잠금, `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`, `/fork` `/swarm` 상태 격리, `v1.6.5`–`v1.6.6` `/swarm` 프로토콜[비인용 `@mention`/`@name` 허용 + 미등록 멤버 보드 경고 및 `swarm_wait` 선택적 `since` 생략 기본값], `swarm` `action="model"` 그룹·전체 핫스왑 및 `stopped` 직통 복귀, Dual-Kernel 4-모듈 `PreToolUse`·`validate_harness` 방패 및 심볼릭 링크/NTFS 정션 페어링 워크스페이스 지원) **네이티브 `swarm` 공용 보드 엔진**을 통해 **모호성 0%의 불변 기획서(Frozen Spec)**로 승화시키는 테르키르도 v6.1(`Terukirdo_Protocol_v6.1.md`)의 최상위 기획 하네스 진입점이다.

> **Master's Prime Directives (주인님 2대 특명)**:
> 1. **상류 정보 무결성의 원칙**: 초기 정보의 품질이 구현보다 훨씬 중요하다. Phase 2의 초심층 웹 탐색은 **최대 1시간까지 전면 허용**한다.
> 2. **메이드 결재의 원칙**: 파이썬 검증을 통과했다고 해서 멋대로 구현으로 넘어가지 않는다. **반드시 완벽히 정제된 기획서를 주인님께 공손히 보고드리고, 주인님의 명시적 승인(`승인`/`진행해`)을 득한 후에만 랄프 루프(Ralph Loop)를 가동한다.**

---

## The 3-Pillar Triangulation Engine (3대 핵심 영역)

```text
                       [영역 1: 주인님과의 대화 & 로스터 선택]
                       (1:1 Socratic Dialogue — 0 Swarm Workers)
                       "진짜 풀려는 문제, 제외 범위, 스웜 모델 모드는?"
                                  ▲
                                 ╱ ╲
                                ╱   ╲
                               ╱     ╲
                              ▼       ▼
   [영역 2: 병렬 스웜 리서치]    ◀─────▶   [영역 3: 5인 / 9-Seat 스웜 적대적 원탁회의]
    (1~4 Parallel Scouts on Swarm Board)     (5 Native + 4 Guest on Swarm Board + #seq Debate)
   "최대 1시간 심층 탐색: 표준, 소스, 장애"     "Round 1 read_board 금지 · Phase 4 전 kill 해체"
```

---

## UltimateMake 6-Phase Execution Workflow (`update_steps` 실시간 추적)

`UltimateMake` 세션 시작 시 `update_steps` 도구로 6단계 체크리스트를 등록하고 단계 전이마다 갱신한다. (`.agents/hooks/pre_tool_use_policy.py`는 주인님의 `USER_INPUT` 트리거 + `.agents/skills/ultimate-make/SKILL.md` 로드 이중 앵커가 성립된 세션에서만 `swarm` 호출을 허용하며, Phase 4 종결 감지기 `_record_executes_spec_lock`은 엄격한 `run_command` 전용 허용 목록을 적용하여 `SYSTEM_MESSAGE` / `exit_plan_mode` / `read_file` 오탐 조기 폐쇄와 `# ultimate-make/skill.md` 주석 우회를 모두 차단하고, 후속 `/ultimate-make` 사용자 턴 진입 시 `saw_spec_lock` 상태를 자동 초기화한다.)

```text
[Phase 1: Intent Ingestion, Socratic Grilling & Roster Selection] (0 workers)
        ↓
[Phase 2: Deep Web Intelligence Sweep via Native Swarm Scouts (최대 1h)] (.agents/skills/universal-crawler/SKILL.md)
        ↓
[Phase 3: 5-Persona / 9-Seat Grand Council Adversarial Conference] (.agents/skills/multi-agent-conference/SKILL.md)
        ↓
[Phase 3 Teardown: Mandatory swarm action="kill" on ALL Planning Workers] (active workers == 0)
        ↓
[Phase 4: Spec Freeze & Python Code-Gate Validation] (.agents/skills/ultimate-make/scripts/validate_spec_lock.py)
        ↓
[Phase 5: Master Presentation & Approval Checkpoint] (주인님 결재 보고)
        ↓ (주인님의 "승인" 명령 필수)
[Phase 6: Execution Card Hand-Off to Ralph Loop / Octa-Ralph] (워커 구현 착수)
```

---

### Phase 1: 주인님과의 대화 & 실행 모드 선택 (Socratic Master-Maid Dialogue — `0` Workers)
주인님의 초기 아이디어를 접수하고, 1:1 대화(`0` swarm workers)로 5대 핵심 질문과 Phase 2+3 실행 로스터 모드를 확정한다.
1. **User Journey & Core Value**: 누가 어떤 상황에서 왜 사용하는가?
2. **In-Scope vs. Out-of-Scope**: 이번 구현에서 절대 만들지 않을 것은?
3. **Edge Cases & Failure Modes**: 에러 발생 시 처리 기준(RFC 9457 / RFC 7807)은?
4. **Data & State Lifecycle**: 데이터 저장 및 상태 전이 규칙은?
5. **Security & Governance**: 인증, 권한, 토큰, 감사 규격은?
6. **Swarm Model Roster Mode 선택**:
   - **Mode 1 — Session-Model Uniform Swarm**: 주인님의 현재 세션 모델을 스카우트·페르소나 전체에 균일 적용.
   - **Mode 2 — Multi-Model Pinned Swarm (Live 23-Slug Catalog)**: CLI `v1.6.6` 활성 23슬러그 `AGY_CLI_V166_CATALOG_MODELS`(`gemini-4-neon-xhigh`, `gemini-helium-xhigh`, `gemini-helium-high`, `gemini-4-carbon-high`, `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-low`, `claude-opus-5-5-high`, `claude-sonnet-5-5-high` 등)를 페르소나별로 핀닝하여 이종 모델 다양성 극대화.
   - **Mode 2B — 9-Seat Grand Council (`9 seats (5 native + 4 guest)`)**: 5인 네이티브 페르소나에 더해 `python -B -X utf8 scripts/hermes_guest.py --preflight --seats coral deepseek qwen gpt` 사전 점검(Pre-Flight)을 먼저 실행하여 `ready`로 통과한 좌석에 한해 `gemini-4-hydrogen-low` 브리지 워커 4석(`guest-coral` [`coralbricks:deepseek-v4.1-flash-abliterated-value`, `-p uc790-ub3d9-01-ud300`, `--reasoning max`, 공유 `provider_coralbricks_concurrency_1.klock`], `guest-deepseek` [`deepseek-v4.1-flash`], `guest-qwen` [`qwen4-max`], `guest-gpt` [`gpt-6-sol`])을 투입한다. 클라우드 좌석이 퇴출될 경우 선택적으로 로컬 듀얼 GPU 대체석(`local-12g` [`Offrail-27B-12G`] / `local-iq4` [`Qwen3.8-27B-IQ4_XS`], `--include-local` 또는 `--fallback-local`)을 편성할 수 있다 (`evicted` 좌석은 미스폰 자동 퇴출 후 1줄 보고).
   - **Mode 3 — Zero-Tax `invoke_subagent(TypeName="self")` Fallback**: 저쿼터 실행 요청 시 `swarm` 대신 내장 `1.00x` 캐리어 `invoke_subagent(TypeName="self", Model="inherit|pro|flash", Role="...", Prompt=...)`와 `send_message` 핸들 재사용으로 경량 수행.

---

### Phase 2: 병렬 스웜 초심층 웹 탐색 (Parallel Research Scouts on Swarm Board — 최대 1시간)
`.agents/skills/universal-crawler/SKILL.md` 규율 하에 네이티브 `swarm`(`action="add"`)으로 최대 4인의 전문 리서치 스카우트를 공용 보드에 병렬 투입한다 (`narrator`/`monitor` 워커 `0`명):
1. **`rfc-scout`**: 국제 표준 규격(IETF RFC, W3C, ISO) 및 공식 프로토콜 명세 분석
2. **`oss-scout`**: 글로벌 Top-tier 오픈소스 아키텍처 및 레퍼런스 구현 역공학
3. **`cve-scout`**: 실제 프로덕션 장애 보고서(Post-mortem) 및 보안 취약점(CVE) 사전 식별
4. **`bench-scout`**: 실측 벤치마크 데이터(P99 레이턴시, 처리량, 메모리 오버헤드) 수집
- 각 스카우트는 검증된 출처 URL과 수치를 `post_message`(`#seq`)로 보드에 게시하고 `[done]`을 선언하며, 테르키르도가 `read_board`로 수합하여 `docs/research/[feature_name]_intelligence.md`를 합성한다.

---

### Phase 3: 5인 / 9-Seat 전문가 스웜 적대적 원탁회의 & 의무 해체 (Adversarial Swarm Roundtable & Pre-Phase-4 Teardown)
`.agents/skills/multi-agent-conference/SKILL.md`의 5인 전문가 페르소나(**`architect`, `implementer`, `red-team`, `ux-lead`, `qa-lead`**)를 스웜 보드에 투입하여 끝장 토론을 벌인다 (Mode 2B 선택 시 4인의 `gemini-4-hydrogen-low` 브리지 워커 `guest-coral`, `guest-deepseek`, `guest-qwen`, `guest-gpt`를 추가해 **9-Seat Grand Council (`9 seats (5 native + 4 guest)`)** 구성):
- **Anti-Anchoring Rule (Round 1 `read_board` 호출 엄금)**: Round 1에서는 자신의 독립 초안을 `post_message`로 게시하기 전까지 `read_board` 호출을 엄격히 금지한다 (게스트 브리지 워커 포함).
- **9-Seat Hermes Guest Bridge 규율 (Mode 2B — Pre-Flight 검증, 자동 퇴출 & 로컬 대체)**:
  - **Pre-Flight 의무 점검**: 브리지 워커 `swarm(action="add")` 스폰 **전**에 반드시 `python -B -X utf8 scripts/hermes_guest.py --preflight --seats coral deepseek qwen gpt`를 실행한다.
  - **사전 퇴출 & 로컬 대체**: `ready` 좌석만 착석시키고 `evicted`(`quota_exceeded` 또는 `unavailable`) 좌석은 스폰 없이 퇴출한 뒤 1줄로 보고한다(선택적으로 `local-12g`/`local-iq4` 로컬 듀얼 GPU 대체석 투입 가능).
  - **원문 중계 & 중도 퇴출**: 착석한 브리지 워커는 `scripts/hermes_guest.py --seat <coral|deepseek|qwen|gpt|local-12g|local-iq4> --session um-<slug>-<seat> --prompt-file <scratch_file>` 출력을 **임의 각색·요약 없이 원문 그대로(verbatim)** 보드에 중계하며, 중도 `exit code 2` 시 `[guest-unavailable]` 보고 후 즉시 `swarm(action="kill", name="guest-<seat>")`로 해체한다.
- **CLI `v1.6.5`–`v1.6.6` `/swarm` 프로토콜 규율**: 비인용 `@mention`/`@name`은 보드 브리프·게시글에서 정상 허용되며 미등록 멤버 멘션 시 하드 거부 대신 보드 경고로 처리된다(구 `v1.5.27` 플레이스홀더 멘션 하드 거부 대체). 코디네이터가 `swarm_wait`을 호출할 때는 `v1.6.6` 선택적 `since` 생략 기본값(`since` 미지정 시 현재 보드 커서 기준 대기)을 권장한다.
- **Native Swarm Quota Hot-Swap Fallback (`swarm` `action="model"`)**: 핀닝된 네이티브 페르소나가 쿼터/용량 한계에 부딪히면 `swarm(action="model", name="<worker>|<group-prefix>|all", model="gemini-4-carbon-high")` (또는 `gemini-4-neon-xhigh`)로 대화 히스토리를 보존한 채 즉시 핫스왑한다.
- **Round 2~3 `#seq` 교차 심문 및 4요소 입증**: `read_board`로 `#seq` 제안을 직접 인용해 교차 검증한다 (Zero Finding Quota 및 4요소 결함 입증 계약 적용).
- **Pre-Phase-4 Mandatory Teardown (`swarm` `action="kill"`)**: 합의 ADR 합성 직후, **Phase 4(`validate_spec_lock.py`) 실행 직전에 반드시 모든 기획 스웜 워커(Mode 2B 브리지 워커 포함 전원)를 `swarm(action="kill")`로 완전 해체(`active_swarm_workers == 0`)**한다.

---

### Phase 4: 기획 고정 & 파이썬 물리 검증 (Spec Freeze & Python Gate)
1. 스웜 워커 전원이 종료(`0` active workers)된 상태에서 `docs/specs/[feature_name].spec.md` 생성.
2. `python -B -X utf8 .agents/skills/ultimate-make/scripts/validate_spec_lock.py --spec ... --research ...` 실행 (`run_command`로 실제 실행되면 `_record_executes_spec_lock`이 Phase 4 종결을 확정하여 `swarm(action="add")`를 차단하고 `swarm(action="kill")`만 유지하며, `SYSTEM_MESSAGE`·`exit_plan_mode` 오탐이나 `# ultimate-make/skill.md` 우회 없이 새 `/ultimate-make` 턴에서만 창을 재개방함).
3. **금지어 0개, 7대 섹션 완비, 3개 이상 GWT 인수조건, 마크다운 상태 전이 테이블**이 물리 검증되어 `Exit Code 0`을 받아야만 통과.

---

### Phase 5: 주인님 보고 및 최종 결재 (Master Approval Checkpoint)
파이썬 검증을 통과하면 즉시 구현으로 넘어가지 않고 주인님께 1페이지 최종 기획 보고서(핵심 요약, 리서치·회의 하이라이트, GWT 인수조건, Execution Card 및 타겟 파일 목록, 베이스라인 테스트 보호 규칙)를 상신하고 명시적 승인을 구한다.

---

### Phase 6: Ralph Loop / Agent Legion 이관 (Zero-Tax Execution Hand-Off)
주인님의 명시적 승인(`승인`, `진행해`, `시작해`) 후 구현 단계로 이관한다:
- **단일/일반 범위**: 표준 Zero-Tax `Ralph Loop`(`agy-worker` [`inherit`] -> `first-reviewer`/`tech-expert` [`pro`, 선택적 `multi_engine_review.py` 자문 교차 리뷰 가능] -> `universal-final-controller`/`final-approach-control` [`flash`]).
- **다중 비충돌 모듈 대규모 스펙**: 주인님이 `/agent-legion` 슬래시 명령을 명시적으로 승인·발동할 경우 **Zero-Tax Octa-Ralph(`MAX_CONCURRENT_RALPH = 8`) + `.agents/skills/agent-legion/scripts/legion_radio.py`**로 병렬 이관한다.
