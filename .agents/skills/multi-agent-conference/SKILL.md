---
name: multi-agent-conference
description: Orchestrate structured multi-model, multi-perspective collaborative meetings and adversarial debate roundtables (5 Native Personas or 9-Seat Grand Council: 9 seats (5 native + 4 guest)) to resolve complex design dilemmas, synthesize consensus, and author ADRs/specs.
---

# Multi-Agent Conference & Roundtable (다자간 에이전트 원탁회의 — Terukirdo v6.1)

복잡한 시스템 설계, 프론트-백엔드 간 인터페이스 합의, 보안 및 성능 트레이드오프 분석 등 단일 모델의 판단만으로 불확실성이 큰 의사결정을 해결하기 위해 **특화된 복수 모델 페르소나 간의 구조화된 원탁회의(Roundtable Conference)**를 주재하고 합의된 아키텍처 결정서(ADR) 및 사양서를 도출하는 스킬이다.

---

## 1. Use When (발동 조건)

- 2개 이상의 아키텍처/기술적 대안 사이에서 명확한 트레이드오프 분석이 필요할 때.
- UI/UX, 백엔드 데이터 엔진, 보안 경계가 얽힌 대규모 기능의 공동 설계가 필요할 때 (`UltimateMake` Phase 3 포함).
- 단일 모델의 인지 편향(Cognitive Bias)이나 맹점을 타파하기 위해 **적대적 레드팀 검증(Adversarial Red Teaming)**이 필요할 때.
- 사용자(주인님)가 다자간 회의, 브레인스토밍, 모델 간 토론을 명시적으로 요청했을 때.

---

## 2. Participant Personas & Role Matrix (Terukirdo v6.1 × CLI v1.6.6 Live 23-Slug Catalog)

회의는 호출 컨텍스트에 따라 두 모드 중 하나로 구성한다:
- **Mode A — Native `swarm` Zero-Copy Board Mode** (명시적 `/swarm` 슬래시 명령 또는 인가된 `UltimateMake` Phase 3 세션): `architect`, `implementer`, `red-team`, `ux-lead`, `qa-lead` 페르소나를 스웜 보드에 직접 스폰하며(`narrator`/`monitor` `0`명), 활성 23슬러그 `AGY_CLI_V166_CATALOG_MODELS`(`gemini-4-neon-xhigh`, `gemini-helium-xhigh`, `gemini-helium-high`, `gemini-4-carbon-high`, `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-low`, `claude-opus-5-5-high`, `claude-sonnet-5-5-high` 등)로 모델 핀닝하거나 세션 모델을 균일 적용한다.
  - **CLI `v1.6.5`–`v1.6.6` `/swarm` Board Protocol**: 비인용 `@mention`/`@name` 토큰은 브리프 및 보드 게시글에서 정상 허용되며 미등록 멤버를 멘션할 경우 하드 거부 대신 보드 경고가 표시된다(구 `v1.5.27` 플레이스홀더 멘션 하드 거부 대체). 코디네이터가 `swarm_wait`을 호출할 때는 `v1.6.6` 선택적 `since` 생략 기본값(`since` 미지정 시 현재 보드 커서 기준 대기)을 사용한다.
  - **Optional 9-Seat Grand Council Extension (`9 seats (5 native + 4 guest)`)**: Mode A 확장 시 `swarm(action="add")` 스폰 **전**에 반드시 `python -B -X utf8 scripts/hermes_guest.py --preflight --seats coral deepseek qwen gpt`로 병렬 가용성·쿼터를 사전 점검하고, `ready`로 통과한 좌석에 한해 `gemini-4-hydrogen-low` 브리지 워커 4석(`guest-coral` [`coralbricks:deepseek-v4.1-flash-abliterated-value`, `-p uc790-ub3d9-01-ud300`, `--reasoning max`, 공유 `provider_coralbricks_concurrency_1.klock`], `guest-deepseek` [`deepseek-v4.1-flash`], `guest-qwen` [`qwen4-max`], `guest-gpt` [`gpt-6-sol`])을 착석시킨다(`evicted` 좌석은 미스폰 자동 퇴출 후 1줄 보고; 클라우드 퇴출 시 선택적으로 로컬 듀얼 GPU 대체석 `local-12g` / `local-iq4` 투입 가능). 각 브리지 워커는 `python -B -X utf8 scripts/hermes_guest.py --seat <seat> --session um-<slug>-<seat> --prompt-file <scratch_file>`로 원문 중계하고, 중도 `exit code 2` 시 `[guest-unavailable]` 보고 후 즉시 `swarm(action="kill", name="guest-<seat>")`로 퇴출한다. 회의 종료 시 전원 `swarm(action="kill")`으로 완전 해체한다 (`0` active workers).
  - **Native Swarm Quota Hot-Swap Fallback (`swarm` `action="model"`)**: 핀닝된 네이티브 페르소나가 쿼터/용량 한계에 도달하면 `swarm(action="model", name="<worker>|<group-prefix>|all", model="gemini-4-carbon-high")` (또는 `gemini-4-neon-xhigh`)로 대화 히스토리를 보존한 채 즉시 핫스왑한다.
- **Mode B — Zero-Tax `invoke_subagent(TypeName="self")` + `send_message` Handle Reuse Mode** (일반 대화형 원탁회의 요청 또는 `UltimateMake` 저쿼터 폴백): 비슬래시 일반 대화에서는 `.agents/hooks/pre_tool_use_policy.py`가 `swarm` 호출을 물리 차단하므로 내장 `1.00x` 캐리어 `invoke_subagent(TypeName="self", Model="inherit|pro|flash", Role="...", Prompt=...)`와 `send_message` 핸들 재사용으로 운용한다.

| 역할 | 페르소나 모델 (Subagent Tier / Optional Swarm Slug) | 주요 전문 영역 및 책임 |
| :--- | :--- | :--- |
| **주재관 (Host / Moderator)** | **테르키르도 (Terukirdo Orchestrator — Gemini 4 Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5, `inherit`)** | 안건 상정, 발언권 조율, 논점 이탈 방지, 갈등 중재, 최종 합의안/ADR 종합 작성 및 스웜 `kill` 정리 |
| **수석 아키텍트 (`architect`)** | **Gemini 4 Carbon / Gemini 4 Neon / Orchestrator (`inherit` 또는 `gemini-4-carbon-high` · `gemini-pro-orchestrator-neon` · `claude-opus-5-5-high`)** | 거시적 시스템 구조, 도메인 경계, 인터페이스(SSOT), 데이터 흐름, ADR 초안 설계 |
| **실행/구현 엔지니어 (`implementer`)** | **Gemini 4 Neon / Gemini Helium / Gemini 4 Carbon / Gemini 4 Hydrogen (`inherit` 또는 `gemini-4-neon-xhigh` · `gemini-helium-xhigh` · `claude-sonnet-5-5-high`)** | 코드 수준 구현 가능성, 고속 프로토타이핑 검증, 프로젝트 언어/아키텍처 관례 준수, 리팩터링 정밀도 |
| **적대적 심판관 / 레드팀 (`red-team`)** | **Gemini 4 Hydrogen Tiered XHigh (`pro`, Wire `gemini-4-hydrogen-tiered-xhigh`; 스웜 핀닝 `claude-opus-5-5-high` · `gemini-pro-orchestrator-neon`)** | 침투 테스트 관점 공격, 보안 취약점, 경쟁 상태(Race Condition), 락프리 동시성·성능 병목 적발 |
| **UX/UI & 접근성 리드 (`ux-lead`)** | **Gemini 4 Carbon / Neon / Hydrogen / Hydrogen Tiered XHigh (`pro`)** | 사용자 여정, 화면 흐름, 로딩/빈/에러 상태, 접근성(WCAG) 및 디자인 시스템 정합성 검토 |
| **QA & 검증 전략가 (`qa-lead`)** | **Gemini 4 Hydrogen Tiered XHigh (`pro`) / Gemini 4 Hydrogen Tiered High (`flash`)** | Given-When-Then 인수조건, 회귀 테스트 경계, 엣지 케이스 검증 매트릭스 및 물리 게이트 설계 |
| **최종 관제 게이트키퍼 (Universal Controller)** | **Gemini 4 Hydrogen Tiered High (`flash`, Wire `gemini-4-hydrogen-tiered-high`)** | 스펙 정합성, 빌드·테스트 게이트 및 규정 준수 신속 판정 |
| **외부 게스트 4석 (`guest-coral` / `guest-deepseek` / `guest-qwen` / `guest-gpt` + 선택적 `local-12g` / `local-iq4`)** | **`gemini-4-hydrogen-low` + `scripts/hermes_guest.py` (`coralbricks`, `deepseek-v4.1-flash`, `qwen4-max`, `gpt-6-sol`)** | *(선택적 9-Seat Grand Council: `9 seats (5 native + 4 guest)`)* 고추론 전략·알고리즘 효율·분산 상태 일관성·재현성 적대적 레드팀 검증 (Read-Only `-t ""` 샌드박스) |

---

## 3. Standard 5-Stage Conference Protocol (표준 5단계 회의 프로토콜)

```mermaid
sequenceDiagram
    autonumber
    actor Master as Master (주인님)
    participant Host as Host (Terukirdo / Carbon)
    participant Arch as Architect (Carbon / Neon)
    participant Impl as Implementer (Neon / Claude 5.5)
    participant Red as Red Team (Hydrogen Tiered XHigh / pro)
    participant Flash as Controller (Hydrogen Tiered High / flash)

    Host->>Host: 1단계: 안건 프레이밍 및 토폴로지 선택 (Swarm Board vs Subagent)
    par Round 1 병렬 독립 발제 (Swarm: read_board 금지 / Subagent: invoke_subagent)
        Host->>Arch: 2단계: 아키텍처 제안 독립 발제 요청
        Host->>Impl: 2단계: 구현/실용 관점 독립 제안 요청
    end
    Arch-->>Host: 아키텍처 및 SSOT 설계안 게시 (#seq 또는 응답)
    Impl-->>Host: 구현 전략 및 인터페이스 게시 (#seq 또는 응답)
    Host->>Red: 3단계: 적대적 교차 비판 및 결함 공격 요청 (Zero Quota & 4-Element Proof)
    Red-->>Host: 입증된 취약점/병목 보고 (#seq 인용) 또는 Clean Pass
    Host->>Arch: 4단계: #seq 보드 합의 또는 send_message 핸들 재사용으로 ADR 종합 (Swarm 시 즉시 kill 해체)
    Arch-->>Host: 최종 통합 사양서(ADR) 완성
    Host->>Flash: 5단계: 스펙 정합성 및 검증 게이트 심사
    Flash-->>Host: 검증 통과 (VERIFIED)
    Host->>Master: 최종 회의록 및 ADR 결재 상정
```

### [Stage 1] 안건 및 제약조건 프레이밍 (Agenda Framing & Mode Selection)
- 해결하고자 하는 문제의 본질, 성공 기준, 불변의 전제 조건(`Terukirdo_Protocol_v6.1.md` 준수 등)을 명문화한다.
- `/swarm` 또는 인가된 `UltimateMake` 세션이면 **Mode A (Native `swarm` Board)**를, 일반 대화나 저쿼터 모드이면 **Mode B (`invoke_subagent(TypeName="self")` + `send_message`)**를 선택한다.

### [Stage 2] 도메인별 독립 제안 발제 (Round 1: Anti-Anchoring Independent Proposals)
- **Mode A (`swarm` Board)**: 9-Seat Grand Council(`9 seats (5 native + 4 guest)`) 확장 시 스폰 전 `python -B -X utf8 scripts/hermes_guest.py --preflight --seats coral deepseek qwen gpt`로 `ready` 좌석만 선별한 뒤, 초기 브리프에 **"자신의 독립 1차 제안서를 `post_message`로 게시하기 전에는 절대로 `read_board`를 호출하지 말 것"**을 명시한다.
- **Mode B (`invoke_subagent(TypeName="self")`)**: 병렬 `invoke_subagent(TypeName="self", Model="inherit|pro|flash", ...)`로 독립 제안서를 제출한다.

### [Stage 3] 적대적 교차 비판 및 결함 공격 (Round 2: `#seq` Cross-Critique & Red Teaming)
- 적대적 심판관(`Gemini 4 Hydrogen Tiered XHigh` [`pro`] 등)과 게스트 좌석이 보안 취약점, 경쟁 상태, 성능 병목, 도메인 경계 침범을 교차 검증한다.
- Mode A에서는 `#seq` 인용 반론·`swarm(action="model")` 핫스왑·`[guest-unavailable]` 중도 퇴출을 수행하며, Mode B에서는 `send_message(Recipient=conv_id, Message=...)` 핸들을 재사용한다.

### [Stage 4] 갈등 중재, 통합 합의안(ADR) 도출 및 스웜 해체 (Round 3: Consensus, ADR Synthesis & Swarm Teardown)
- 주재관(테르키르도) 및 수석 아키텍트가 입증된 지적사항과 합리적 요소를 융합하여 단일 진실 공급원(SSOT) 아키텍처 결정서(ADR)를 작성한다.
- **Swarm Clean Teardown 불변식**: Mode A(`swarm`)를 사용한 경우, ADR 초안 도출 직후 반드시 스폰한 모든 회의 워커에 대해 `swarm(action="kill")`을 실행하여 활성 스웜 워커 `0`명 상태를 확인한다.

### [Stage 5] 주인님 결재 상정 및 실행 위임 (Stage 5: Master Review & Actionable Handoff)
- 최종 회의록 및 ADR 문서를 아티팩트로 주인님께 보고하고 명시적 승인을 구한 뒤, 일반 범위는 표준 `Ralph Loop`(`agy-worker`), 대규모 비충돌 다중 모듈은 주인님 `/agent-legion` 승인 시 Octa-Ralph(`MAX_CONCURRENT_RALPH = 8`) + `.agents/skills/agent-legion/scripts/legion_radio.py`로 이관한다.

---

## 4. Operating Rules & v6.1 Conference Contract (운영 원칙 및 v6.1 회의 규약)

1. **Anti-Echo Chamber & Round 1 Anti-Anchoring**: 최소 1개 이상의 적대적 비판자(`pro`)를 필수 배치하며, 스웜 보드 Round 1 초기 게시 전 `read_board` 호출을 금지한다.
2. **Subagent Handle Reuse & Swarm Clean Teardown**: Mode B에서는 `send_message` 핸들을 재사용하고, Mode A(`swarm`)에서는 `narrator`/`monitor` 없이 핵심 페르소나만 가동한 뒤 종료 즉시 전원 `swarm(action="kill")`로 정리한다.
3. **Zero Finding Quota & 4-Element Defect Contract**: 의무 결함 할당량은 없으며, 블로킹 결함 제기 시 `[1. 위반 계약 + 2. 구체적 트리거 + 3. 코드/설계 근거 + 4. 실질적 피해]` 4요소를 입증한다.
4. **Evidence-Based Arguments & Bounded Iteration**: 모든 주장은 구체적 근거에 기반하며 최대 3라운드 이내에 합의안을 종합한다.
5. **Domain Boundary Preservation & Master Sovereignty**: 하네스(`.agents/`)와 대상 프로젝트 런타임 경계를 준수하며, 최종 확정 권한은 오직 주인님께 귀속된다.
