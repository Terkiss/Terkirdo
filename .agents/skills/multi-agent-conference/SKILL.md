---
name: multi-agent-conference
description: Orchestrate structured multi-model, multi-perspective collaborative meetings and adversarial debate roundtables (e.g. Architect, Implementer, Adversary, UX/UI, QA) to resolve complex design dilemmas, synthesize consensus, and author ADRs/specs.
---

# Multi-Agent Conference & Roundtable (다자간 에이전트 원탁회의)

복잡한 시스템 설계, 프론트-백엔드 간 인터페이스 합의, 보안 및 성능 트레이드오프 분석 등 단일 모델의 판단만으로 불확실성이 큰 의사결정을 해결하기 위해 **특화된 복수 모델 페르소나 간의 구조화된 원탁회의(Roundtable Conference)**를 주재하고 합의된 아키텍처 결정서(ADR) 및 사양서를 도출하는 스킬이다.

---

## 1. Use When (발동 조건)

- 2개 이상의 아키텍처/기술적 대안 사이에서 명확한 트레이드오프 분석이 필요할 때.
- UI/UX, 백엔드 데이터 엔진, 보안 경계가 얽힌 대규모 기능의 공동 설계가 필요할 때 (`UltimateMake` Phase 3 포함).
- 단일 모델의 인지 편향(Cognitive Bias)이나 맹점을 타파하기 위해 **적대적 레드팀 검증(Adversarial Red Teaming)**이 필요할 때.
- 사용자(주인님)가 다자간 회의, 브레인스토밍, 모델 간 토론을 명시적으로 요청했을 때.

---

## 2. Participant Personas & Role Matrix (v6.0 × CLI v1.6.4 / v1.6.3 / v1.6.2 / v1.6.1 / v1.6.0 / v1.5.32 / v1.5.31 / v1.5.30 / v1.5.29 / v1.5.23 / v1.5.20 [Live 23-Slug Catalog · v1.5.16 Heritage] 참여 모델 및 역할 체계)

회의는 문제의 성격과 호출 컨텍스트에 따라 테르키르도 v6.0 × Antigravity CLI `v1.6.4` (`v1.6.3` · `v1.6.2` · `v1.6.1` · `v1.6.0` 라이브 23슬러그 `AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` [`Gemini Helium` `gemini-helium-{low,medium,high,xhigh}` 4종 신설], `1-A` 4-Tier `Model` 잠금 및 `AGY_CLI_V164_SUBAGENT_PICKER_DISPLAY_MODELS` 17종 개인 계정 Gemini 피커 표시명 분리, `v1.6.4` 로컬 서브에이전트 중첩 깊이 `5`단계 제한[`MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5`]·`/fork` 시 `/swarm` 상태 격리·손상된 로컬 `/swarm` 로스터 비차단 복구·`20,000`-토큰 동일 스코프 퇴출[스킬/워크플로/서브에이전트 우선 퇴출·MCP 도구 보존]·`terminalTitle`·`showHeadlessSessions`·`model.id` 슬러그·`NotificationTimeoutSeconds`, 역사적 `v1.5.32` · `v1.5.31` · `v1.5.30` · `v1.5.29` · `v1.5.28` · `v1.5.23` · `v1.5.20` 20슬러그 `AGY_CLI_V1532_CATALOG_MODELS` · `v1.5.16` 27슬러그 이력 상수 · `v1.5.12` 서버 측 Wire Tier 베이스라인, 내장 스킬 제외 `20,000`-토큰 사용자 커스터마이제이션 예산, 최신 우선 `24 MiB` 아티팩트 미디어 한도 [개인 계정 Gemini `64 MiB`, `v1.6.2`] 및 `50`페이지 PDF 토큰 추정 상한, 턴당 최대 `16`개 병렬 안전 도구 호출·스킬 인지 컨텍스트 압축[`v1.6.2`], 중첩 비추적 Git 저장소 스웜/서브에이전트 워크트리 스킵[`v1.6.3`], 비대화형 서브에이전트 승인 프롬프트 `60s` 타임아웃, `read_file` `<line>:` 생략 및 멀티모달 옵션, MDM `admin_settings.json` [`agentControls`/`browserControls`/`mcpControls`/`featureControls`, `v1.6.2` `ask > allow` 및 `v1.6.3` 관리자 정책 경합 수정] 거버넌스, `v1.5.21` `read_board` 10 KB 커서 수정 및 모델 전환 압축 수정, `v1.5.27`~`v1.6.4` 비인용 플레이스홀더 `@mention` 거부·고속 버퍼링 보드 오픈·코디네이터 `swarm_wait` 프롬프트 가이드·`kill` 시 워커 `scratch/` 자동 정리·`v1.5.31` `swarm` `action="model"`의 `name="all"` 및 번호 그룹 프리픽스 일괄 전환과 `stopped` 워커 추가 기상 턴 없는 즉시 복귀·`v1.5.32` 재사용 서브에이전트[`send_message`] 경과 타이머 및 잔존 `stopped` 상태 자동 리셋과 요약 원시 UUID 은닉, `respond_pre_tool_decision` 명시적 `"decision"` `PreToolUse` 단일 출구, `15+4` 인라인 하이재킹 환경변수·`agy` `-c`/`--settings`/데몬/플러그인/허브 가드·Windows NTFS `os.path.isjunction` 격리·`.antigravity-plugin`/`.gemini-plugin` 디렉터리 선행 격리·`parse_jsonc_bytes` UTF-8 BOM/JSONC `mcp_config.json`·`plugin.json` 검증·`v1.6.4` 엄격 RFC 8259 `auth.json`/`themes/*.json`/MCP HTTP URL(비에코) 및 프레이밍 헤더 검증·포터블 `1.1.0` `UserPromptSubmit` 검증, `.com` 런처 정규화·`posix_escape` 동사 대 Windows 경로 조화·토큰화 `(verb, rest)` `DENY`/`FORCE_ASK`·`\x00` NUL 가드·`file:`/`FileSystem::`/`Registry::` 삭제 방어·단독 대화 `scratch/` 격리·`@[label](path)` 워크스페이스 규칙 인클루드 심볼릭링크/정션 경계 검증, 교차 셸 `ENV_ASSIGN_RE`/`EXEC_HIJACK_ENV_*`/래퍼/`& $var` 가드, 비공존 Jujutsu `.jj` 루트 탐색 및 `.git`/`.jj`/`.hg`/`.svn` VCS 격리 + `-c core.fsmonitor=false`/`git config` 가드, `v1.5.31`~`v1.5.32` `agy acp` `/usage` + 세션별 `AGY_CLI_AUTO_COMPACT_OVERRIDE` + `session/list` `cwd` 필터링, `v1.5.22` `send_message` 후 자동 기상, `v1.5.19` Quiet 세션 자동 재개 지원) 비대칭 멀티 엔진 페르소나 중 2~5인을 선별하여 구성한다:
- **Mode A — Native `swarm` Zero-Copy Board Mode** (명시적 `/swarm` 슬래시 명령 또는 인가된 `UltimateMake` Phase 3 세션): `architect`, `implementer`, `red-team`, `ux-lead`, `qa-lead` 페르소나를 스웜 보드에 직접 스폰하며(`narrator`/`monitor` 오버헤드 워커 `0`명), 활성 23슬러그 `AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS`(`gemini-4-neon-xhigh`, `gemini-helium-xhigh`, `gemini-helium-high`, `gemini-4-carbon-high`, `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-low`, `claude-opus-5-5-high`, `claude-sonnet-5-5-high` 등 — 서버 측 `agy models` 정비로 단독 `gemini-4-argon-*`, `gemini-3.8-flash-*`, `gpt-oss-120b-medium`, 및 구 Argon 단독 오케스트레이터 슬러그는 퇴역되었으나 서브에이전트 `Model="pro"` [`Gemini 4 Hydrogen Tiered XHigh` / `gemini-4-hydrogen-tiered-xhigh`] · `Model="flash"` [`Gemini 4 Hydrogen Tiered High` / `gemini-4-hydrogen-tiered-high`] Wire Tier는 그대로 활성 유지됨)로 페르소나별 모델을 개별 핀닝하거나 세션 모델을 균일 적용할 수 있다.
  - **Optional 8-Seat Grand Council Extension (Hermes Guest Bridge)**: Mode A 확장 시 `swarm(action="add")`로 브리지 워커를 스폰하기 **전**에 반드시 `python -X utf8 scripts/hermes_guest.py --preflight --seats deepseek qwen gpt`를 실행해 병렬 가용성·쿼터를 사전 점검하고, `ready`로 통과한 좌석에 한해 `gemini-4-hydrogen-low` 브리지 워커(`guest-deepseek` [`alibaba-coding-plan:deepseek-v4.1-flash`], `guest-qwen` [`alibaba-coding-plan:qwen4-max`], `guest-gpt` [`openai-codex:gpt-6-sol`])를 착석시킨다(`evicted` 좌석은 스폰 없이 자동 퇴출하고 1줄 보고). 각 브리지 워커는 `python -X utf8 scripts/hermes_guest.py --seat <deepseek|qwen|gpt> --session um-<slug>-<seat> --prompt-file <file>`로 외부 모델을 호출해 Round 2~3 세션 연속성을 유지하며 원문 그대로 게시하고, 중도 `exit code 2` 시 `[guest-unavailable]` 보고 후 즉시 `swarm(action="kill", name="guest-<seat>")`로 퇴출한다. 회의 종료 시 잔존 전원 `swarm(action="kill")`으로 완전 해체한다 (`0` active workers).
  - **Native Swarm Quota Hot-Swap Fallback (`swarm` `action="model"`, `v1.5.31` `name="all"` / Group-Prefix & Direct `stopped` Revival)**: 핀닝된 네이티브 페르소나(`claude-opus-5-5-high`, `claude-sonnet-5-5-high`, `gemini-pro-orchestrator-neon`, `gemini-helium-xhigh` 등)가 쿼터/용량 한계에 도달하면 워커를 종료하지 않고 `swarm(action="model", name="<worker>|<group-prefix>|all", model="gemini-4-carbon-high")` (또는 `gemini-4-neon-xhigh`)로 개별 워커, 번호 그룹 프리픽스(`<name>-1`..`<name>-<k>`의 기본명 `<name>`), 또는 관리 중인 전체 라이브 워커(`name="all"`)를 즉시 핫스왑하며, `v1.5.31`+에서는 `stopped` 워커도 추가 기상 턴 없이 새 모델 위에서 즉시 복귀시켜 대화 컨텍스트를 보존한 채 회의를 속행한다.
- **Mode B — Zero-Tax `invoke_subagent(TypeName="self")` + `send_message` Handle Reuse Mode** (일반 대화형 원탁회의 요청 또는 `UltimateMake` 저쿼터 폴백): `.agents/hooks/pre_tool_use_policy.py`(`respond_pre_tool_decision` 명시적 `"decision"` 단일 출구 및 `15+4` 환경변수/`agy` 데몬/NTFS 정션/`.com`/`posix_escape`/토큰화/`file:`/`FileSystem::`/NUL/`scratch/`/교차 셸 환경변수/래퍼/`.jj` VCS 가드)가 비슬래시 일반 대화의 `swarm` 호출 및 비내장 커스텀 `TypeName`(`#1890` `2026-11-30` 서버 측 `4.00x` 철회 이후에도 `86.8%` Turn-1 KV 캐시 공유·`6.4x` 미캐시 입력 절감 및 향후 안티어뷰징 면역을 유지하는 방패)을 물리 차단하므로, 일반 대화에서는 반드시 내장 `1.00x` 캐리어 `invoke_subagent(TypeName="self", Model="inherit|pro|flash", Role="...", Prompt=...)`(`v1.5.19` Quiet 세션 자동 재개, `v1.5.22` `send_message` 자동 기상, `v1.5.32` 재사용 서브에이전트 경과 타이머·잔존 `stopped` 상태 자동 리셋 및 `send_message` 요약 원시 UUID 은닉 포함)와 `.agents/skills/terukirdo-roles/personas/<role>.md` 실무 페르소나(예: `[TERUKIRDO_ROLE: tech-expert]` + `Model="pro"` [`Gemini 4 Hydrogen Tiered XHigh`], `[TERUKIRDO_ROLE: universal-final-controller]` + `Model="flash"` [`Gemini 4 Hydrogen Tiered High`], 또는 아키텍트/구현자 토론용 `TypeName="self"` + `Model="inherit"` [`Gemini 4 Carbon` / `Gemini 4 Neon` / `Gemini Helium` / `Orchestrator (gemini-pro-orchestrator / gemini-pro-orchestrator-neon)` / `Gemini 4 Hydrogen (High/XHigh)` / `Claude 5.5`]) 및 `send_message` 핸들 재사용으로 운용한다.

| 역할 | 페르소나 모델 (Subagent Tier / Optional Swarm Slug) | 주요 전문 영역 및 책임 |
| :--- | :--- | :--- |
| 👑 **주재관 (Host / Moderator)** | **테르키르도 (Terukirdo Orchestrator — Gemini 4 Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5, `inherit`)** | 안건 상정, 발언권 조율, 논점 이탈 방지, 갈등 중재, 최종 합의안/ADR 종합 작성 및 스웜 `kill` 정리 |
| 🏛️ **수석 아키텍트 (`architect`)** | **Gemini 4 Carbon / Gemini 4 Neon / Orchestrator (`inherit` 또는 `gemini-4-carbon-high` · `gemini-pro-orchestrator-neon` · `claude-opus-5-5-high`)** | 거시적 시스템 구조, 도메인 경계, 인터페이스(SSOT), 데이터 흐름, ADR 초안 설계 |
| 🛠️ **실행/구현 엔지니어 (`implementer`)** | **Gemini 4 Neon (High/XHigh) / Gemini Helium (High/XHigh) / Gemini 4 Carbon / Gemini 4 Hydrogen (High/XHigh) (`inherit` 또는 `gemini-4-neon-xhigh` · `gemini-helium-xhigh` · `gemini-4-hydrogen-high` · `claude-sonnet-5-5-high`)** | 코드 수준 구현 가능성, 고속 프로토타이핑 검증, 프로젝트 언어/아키텍처 관례 준수, 리팩터링 정밀도 |
| 🛡️ **적대적 심판관 / 레드팀 (`red-team`)** | **Gemini 4 Hydrogen Tiered XHigh (`pro`, Wire `gemini-4-hydrogen-tiered-xhigh` — 퇴역된 단독 Gemini 4 Argon 슬롯 대체; 스웜 핀닝은 `claude-opus-5-5-high` · `gemini-pro-orchestrator-neon`)** | 침투 테스트 관점 공격, 보안 취약점, 경쟁 상태(Race Condition), 락프리 동시성·성능 병목 적발 |
| 🎨 **UX/UI & 접근성 리드 (`ux-lead`)** | **Gemini 4 Carbon / Neon / Hydrogen / Hydrogen Tiered XHigh (`pro`)** | 사용자 여정, 화면 흐름, 로딩/빈/에러 상태, 접근성(WCAG) 및 디자인 시스템 정합성 검토 |
| 🧪 **QA & 검증 전략가 (`qa-lead`)** | **Gemini 4 Hydrogen Tiered XHigh (`pro`) / Gemini 4 Hydrogen Tiered High (`flash`)** | Given-When-Then 인수조건, 회귀 테스트 경계, 엣지 케이스 검증 매트릭스 및 물리 게이트(`verify.ps1`, 단위 테스트) 설계 |
| ⚖️ **최종 관제 게이트키퍼 (Universal Controller)** | **Gemini 4 Hydrogen Tiered High (`flash`, Wire `gemini-4-hydrogen-tiered-high` — 퇴역된 단독 Gemini 3.8 Flash 슬롯 대체)** | 스펙 정합성, 빌드·테스트 게이트 및 규정 준수 신속 판정 |
| 🌐 **외부 게스트 3석 (`guest-deepseek` / `guest-qwen` / `guest-gpt`)** | **`gemini-4-hydrogen-low` + `scripts/hermes_guest.py` (`deepseek-v4.1-flash`, `qwen4-max`, `gpt-6-sol`)** | *(선택적 8-Seat Grand Council)* 알고리즘 효율·분산 상태 일관성·재현성 기반 비원자성 적대적 레드팀 검증 (Read-Only `-t ""` 샌드박스) |

---

## 3. Standard 5-Stage Conference Protocol (표준 5단계 회의 프로토콜)

```mermaid
sequenceDiagram
    autonumber
    actor Master as 👑 Master (주인님)
    participant Host as 🎀 Host (Terukirdo / Carbon)
    participant Arch as 🏛️ Architect (Carbon / Neon)
    participant Impl as 🛠️ Implementer (Neon / Claude 5.5)
    participant Red as 🛡️ Red Team (Hydrogen Tiered XHigh / pro)
    participant Flash as ⚖️ Controller (Hydrogen Tiered High / flash)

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
    Host->>Master: 👑 최종 회의록 및 ADR 결재 상정
```

### [Stage 1] 안건 및 제약조건 프레이밍 (Agenda Framing & Mode Selection)
- 해결하고자 하는 문제의 본질, 성공 기준, 불변의 전제 조건(하네스 격리, 성능 목표, `Terukirdo_Protocol_v6.0.md` 준수 등)을 명문화한다.
- 활성 컨텍스트가 `/swarm` 또는 인가된 `UltimateMake` 세션이면 **Mode A (Native `swarm` Board)**를, 일반 대화 요청이나 저쿼터 모드이면 **Mode B (`invoke_subagent(TypeName="self", Model="inherit|pro|flash", ...)` + `send_message`)**를 선택한다.

### [Stage 2] 도메인별 독립 제안 발제 (Round 1: Anti-Anchoring Independent Proposals)
- **Mode A (`swarm` Board)**: 8-Seat Grand Council 확장 시 스폰 전 `python -X utf8 scripts/hermes_guest.py --preflight --seats deepseek qwen gpt`로 `ready` 좌석만 선별(`evicted` 좌석은 미스폰 퇴출)한 뒤, 페르소나 스폰(`action="add"`) 시 초기 브리프에 **"자신의 독립 1차 제안서를 `post_message`로 게시하기 전에는 절대로 `read_board`를 호출하지 말 것"**을 명시하여 앵커링 편향(Anchoring Bias)을 원천 차단한다.
- **Mode B (`invoke_subagent(TypeName="self")`)**: 병렬 `invoke_subagent(TypeName="self", Model="inherit|pro|flash", Role="...", Prompt=...)` 스폰(예: 적대적 레드팀은 `[TERUKIRDO_ROLE: tech-expert]` + `Model="pro"` + `.agents/skills/terukirdo-roles/personas/tech-expert.md`)으로 각 전문가가 `1.00x` 무과세 요율로 독립 제안서를 제출한다.

### [Stage 3] 적대적 교차 비판 및 결함 공격 (Round 2: `#seq` Cross-Critique & Red Teaming)
- 적대적 심판관(`Gemini 4 Hydrogen Tiered XHigh` [`pro`] 등)이 제안서들의 보안 취약점, 경쟁 상태, 성능 병목, 도메인 경계 침범을 교차 검증한다.
- **Mode A (`swarm` Board)**: 참가자들이 `read_board`로 동료의 `#seq` 엔트리를 열람하고 번호를 직접 인용하여 반론·보완안을 게시한다. Round 2~3 중 게스트 브리지 워커가 `exit code 2`를 반환하면 `[guest-unavailable]` 보고 후 즉시 `swarm(action="kill", name="guest-<seat>")`로 퇴출하고, 네이티브 핀닝 워커(`claude-opus-5-5-high` 등)의 쿼터 한계 시 `swarm(action="model", name="<worker>|<group-prefix>|all", model="gemini-4-carbon-high")` (또는 `gemini-4-neon-xhigh`)로 개별 워커·번호 그룹·전체 워커를 핫스왑(`v1.5.31` `stopped` 워커 추가 기상 턴 없는 즉시 복귀 포함)하여 컨텍스트를 유지한다.
- **Mode B (`invoke_subagent(TypeName="self")`)**: 중복 서브에이전트를 새로 스폰하지 않고 기존 `conversationId`에 `send_message(Recipient=conv_id, Message=...)`를 호출하여 핸들과 컨텍스트를 재사용한다 (`v1.5.32`에서 경과 타이머·잔존 `stopped` 상태 자동 리셋 및 요약 원시 UUID 은닉).

### [Stage 4] 갈등 중재, 통합 합의안(ADR) 도출 및 스웜 해체 (Round 3: Consensus, ADR Synthesis & Swarm Teardown)
- 주재관(테르키르도) 및 수석 아키텍트(`read_board` 수합 또는 `send_message` 핸들 재사용)가 입증된 지적사항과 각 의견의 합리적 요소를 융합하여 단일 진실 공급원(SSOT) 아키텍처 결정서(ADR)를 작성한다.
- **Swarm Clean Teardown 불변식**: Mode A(`swarm`)를 사용한 경우, ADR 초안 도출 직후 반드시 스폰한 모든 회의 워커에 대해 `swarm`(`action="kill"`)을 실행하여 활성 스웜 워커 `0`명 상태를 확인한 뒤 다음 단계(`validate_spec_lock.py` 또는 주인님 보고)로 전진한다.

### [Stage 5] 주인님 결재 상정 및 실행 위임 (Stage 5: Master Review & Actionable Handoff)
- 최종 회의록 및 ADR 문서를 아티팩트로 렌더링하여 주인님께 보고하고 명시적 승인을 구한다.
- **실행 이관 경로**:
  - **일반/단일 범위**: 표준 `Ralph Loop` (`implement-feature` / `TypeName="self", Model="inherit", [TERUKIRDO_ROLE: agy-worker]` + `.agents/skills/terukirdo-roles/personas/agy-worker.md`)로 이관하여 구현 착수.
  - **대규모 비충돌 다중 모듈**: 주인님이 `/agent-legion` 슬래시 명령을 명시적으로 승인·발동할 경우 **Octa-Ralph(`MAX_CONCURRENT_RALPH = 8`)** 배타적 파티션 분해 및 `.agents/skills/agent-legion/scripts/legion_radio.py` 공용 무전 게시판 초기 `INTERFACE`/`SCHEMA` 규격 시딩으로 이관 가능하다.

---

## 4. Operating Rules & v6.0 Conference Contract (운영 원칙 및 v6.0 회의 규약)

1. **Anti-Echo Chamber & Round 1 Anti-Anchoring**: 모든 주요 회의에는 최소 1개 이상의 적대적 비판자(`Gemini 4 Hydrogen Tiered XHigh` [`pro`] 등)를 필수 배치하며, 스웜 보드 운용 시 Round 1 초기 게시 전 `read_board` 호출을 금지한다.
2. **Subagent Handle Reuse & Swarm Clean Teardown**: Mode B에서는 Round 2~3 교차 반론 시 기존 `conversationId`에 `send_message(Recipient=conv_id, Message=...)`를 호출하여 핸들을 재사용하고, Mode A(`swarm`)에서는 `narrator`/`monitor` 없이 핵심 페르소나만 가동한 뒤 회의 종료 즉시 전원 `swarm`(`action="kill"`)로 정리한다.
3. **Zero Finding Quota & 4-Element Defect Contract (결함 할당량 없음 및 4요소 입증 계약)**: 적대적 레드팀 발언에는 의무적 결함 발굴 할당량이 없으며(Zero Finding Quota), 설계가 안전하고 완전하면 이를 인정하는 것이 성공이다. 설계 변경이나 블로킹 수정을 요구하는 중대 결함 제기 시에는 반드시 **(1) 위반된 계약/요구사항 + (2) 구체적 트리거 시나리오 + (3) 현재 코드/설계 근거 + (4) 실질적 피해/영향**의 4요소를 입증해야 한다.
4. **Evidence-Based Arguments (증거 기반 주장)**: 모든 찬반 의견은 막연한 주관이 아닌 구체적인 코드/설계 근거, 벤치마크 수치, 기술 스펙, 보안 표준을 근거로 제시해야 한다.
5. **Bounded Iteration (라운드 상한)**: 토론이 무한 루프에 빠지지 않도록 최대 3라운드 이내에 주재관이 합의안을 종합하며, 해결되지 않는 가치 판단은 주인님께 옵션별 득실로 에스컬레이션한다.
6. **Domain Boundary Preservation**: 회의 산출물은 반드시 개발 하네스(`.agents/`)와 대상 프로젝트 런타임 소스 코드 간의 도메인 경계를 엄격히 준수해야 한다.
7. **Master Sovereignty (주인님 주권)**: 최종 설계 확정 및 아키텍처 변경 권한은 오직 주인님의 승인에 귀속된다.

---

## 5. Output Artifacts (산출물 형식)

회의 종료 시 다음 구조의 마크다운 아티팩트를 생성한다.

```markdown
# 🏛️ [Conference Minutes & ADR] <안건명>

- **일시**: <Timestamp>
- **주재관**: 테르키르도 (Terukirdo Orchestrator — Gemini 4 Carbon / inherit)
- **참석 페르소나**: <참여 Tri-Engine 모델 및 역할 목록>

## 1. 안건 및 핵심 쟁점 (Agenda & Core Dilemma)
## 2. 페르소나별 핵심 입장 및 논거 (Proposals by Persona)
## 3. 적대적 레드팀 검증 및 보완책 (Adversarial Red Team Findings [4-Element Proof] & Remediations)
## 4. 최종 합의 아키텍처 결정서 (Consensus ADR)
   - Status: Proposed / Approved
   - Context: <배경>
   - Decision: <확정 결정>
   - Consequences: <긍정적/부정적 파급 효과>
## 5. 다음 실행 계획 및 태스크 분해 (Actionable Handoff)
   - 단일/일반 범위: 표준 Ralph Loop (`implement-feature` / `agy-worker`) Execution Card 이관
   - 대규모 다중 모듈 (주인님 `/agent-legion` 명시적 승인·발동 시): Octa-Ralph (`MAX_CONCURRENT_RALPH = 8`) 비충돌 파티션 분해 및 `.agents/skills/agent-legion/scripts/legion_radio.py` 초기 `INTERFACE`/`SCHEMA` 무전 시딩 계획
```
