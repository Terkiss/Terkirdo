---
name: terukirdo-roles
description: >-
  Zero-Tax 9-Role Operational Persona Engine for Terukirdo Protocol v6.0. Provides the 9 practical role templates (Legion Commander, Ralph Orchestrator, Terukirdo Plan, AGY Worker, Legion Worker, First Reviewer, Tech Expert, Universal Final Controller, Final Approach Control) dispatched over Antigravity's 1.00x built-in TypeName="self" subagent carrier with Cross-Model tier separation (inherit, pro, flash) and PreToolUse hook read-only enforcement.
---

# Terukirdo Roles (Zero-Tax 9-Role Operational Persona Engine — Terukirdo Protocol v6.0)

`.agents/skills/terukirdo-roles/`는 **Terukirdo Protocol v6.0**의 9대 실무 연산 역할(Operational Personas)을 온디맨드 점진적 공개(Progressive Disclosure) 스킬로 정의하고, Antigravity CLI의 **1.00x 기본 내장 서브에이전트 캐리어(`TypeName="self"`)** 위에서 구동하는 핵심 역할 엔진이다.

---

## 1. `.agents/agents/*` 영구 퇴역 배경 및 `2026-11-30` 서버 측 Revert 이후 유지 근거 (`google-antigravity/antigravity-cli#1890`)

Antigravity CLI `v1.5.17+`~`v1.5.19` 당시 `.agents/agents/*`, 플러그인 에이전트, 또는 `define_subagent`로 정의된 커스텀 에이전트는 서버 측 궤적에 `agentScript=true` 플래그가 부여되어 토큰당 `4.00x`의 Gemini 쿼터 배수(KV 캐시 단절 합산 실측 `5.74x` 소모 — `google-antigravity/antigravity-cli#1890`)가 차감되었다. 비록 Google이 **`2026-11-30` (`2026-11-30T06:00:32Z`) 서버 측 `4.00x` 과금 배수를 공식 철회(Revert)**하였으나, 업스트림이 *"We will look into additional ways to curtail abuse"*라고 명시한 점과 구조적 캐시 효율 격차로 인해 **Antigravity CLI `v1.5.20` 하에서도 내장 `invoke_subagent(TypeName="self", ...)` 아키텍처를 영구 유지**한다:

1. **`86.8%` Turn-1 KV 프리픽스 캐시 적중 (`6.4x` 미캐시 입력 토큰 절감)**: `1.00x` 동일 요율 하에서도 내장 `TypeName="self"`는 부모 기본 에이전트의 시스템 프롬프트와 도구 스키마 프리픽스를 100% 공유하여 첫 턴부터 **`13,506` cached tokens (`86.8%` 적중, `$0.15/1M`) 대비 단 `2,062` uncached input tokens**만 발생시키는 반면, `.agents/agents/*` 커스텀 에이전트는 KV 프리픽스 불일치로 **`13,223` uncached input tokens (`6.4x` 더 많은 미캐시 프롬프트 비용)**를 유발한다.
2. **향후 어뷰징 억제 정책 재도입 면역 (Future Anti-Abuse Immunity)**: 모든 9인 역할을 온디맨드 스킬(`.agents/skills/terukirdo-roles/personas/<role>.md`) + 내장 `TypeName="self"` 캐리어 위에 유지함으로써 향후 서버 측 커스텀 에이전트 과금·속도 제한 정책 변화로부터 영구 격리된다.
3. **완전한 3-Tier 교차 모델 분리, 워크트리 격리 및 결정론적 훅 통제**: `Model` (`"inherit" | "pro" | "flash"`), `Role`, `Workspace` (`"inherit" | "share" | "branch"`) 파라미터와 `.agents/hooks/pre_tool_use_policy.py` 4계층 물리 잠금을 100% 유지한다 (`docs/archive/legacy-custom-agents-v58/` 보존).

---

## 2. 표준 `invoke_subagent` 디스패치 계약 (`[TERUKIRDO_ROLE: <role-id>]`)

모든 9인 역할 서브에이전트 호출은 반드시 내장 `TypeName="self"` 캐리어와 `Prompt` 최상단 `[TERUKIRDO_ROLE: <role-id>]` 헤더를 사용해야 한다:

```text
invoke_subagent(
  TypeName="self",
  Model="<inherit|pro|flash>",
  Role="<Display Name>",
  Workspace="<inherit|share|branch>",
  Prompt="[TERUKIRDO_ROLE: <role-id>]\nRead .agents/skills/terukirdo-roles/personas/<role-id>.md and execute:\n..."
)
```

### 4-Layer `PreToolUse` 런타임 방패 (`.agents/hooks/pre_tool_use_policy.py`)
1. **Layer A (`define_subagent` 무조건 차단)**: 동적 커스텀 서브에이전트 정의 시도를 `deny`로 원천 차단한다 (`#1890` Post-Revert KV-Cache & Anti-Abuse Shield).
2. **Layer B (`invoke_subagent` 캐리어 & 교차 모델 게이트)**: `TypeName`이 내장 4종(`self`, `research`, `browser`, `image-generator`) 이외이면 `#1890` 방패로 즉시 `deny`한다. `Prompt`에 `[TERUKIRDO_ROLE: <role-id>]`가 포함된 경우, 등록된 9개 정규 `role-id` 여부와 역할별 필수 `Model` 티어 일치 여부를 결정론적으로 검증한다.
3. **Layer B-Slash (`legion-commander` 슬래시 전용 3중 잠금)**: `role-id == "legion-commander"` 또는 `Role == "Legion Commander"` 호출 시 `Prompt`, `lastUserInput`, `transcript.jsonl` 최신 `USER_INPUT` 3곳에 `/agent-legion` 또는 `/legion` 슬래시 명령이 없으면 즉시 `deny`한다.
4. **Layer C (서브에이전트 트랜스크립트 Read-Only 물리 잠금)**: 서브에이전트 `transcript.jsonl`의 최초 `USER_INPUT`에서 `[TERUKIRDO_ROLE: <role-id>]`를 추출하여, 7개 Read-Only 역할(`legion-commander`, `ralph-orchestrator`, `terukirdo-plan`, `first-reviewer`, `tech-expert`, `universal-final-controller`, `final-approach-control`)이 `write_file`, `edit_file`, `notebook_edit` 또는 파일/Git 변이 셸 명령을 호출하면 즉시 `deny`로 물리 차단한다.

---

## 3. Single-Hop Tier 2 최적화 vs Multi-Partition 스폰 규칙

- **Single-Hop Tier 2 Optimization (단일 파티션 Tier 2 직할 조율)**:
  - 단일 파티션 일반 Tier 2 작업에서는 최상위 기본 에이전트 `Terukirdo`가 불필요한 중간 홉(`ralph-orchestrator` 별도 서브에이전트 스폰)을 생략하고 **직접 `Ralph Orchestrator` 역할을 겸임**하여 `terukirdo-plan`(`pro`), `agy-worker`(`inherit`), `first-reviewer`(`pro`), `tech-expert`(`pro`), `universal-final-controller`(`flash`), `final-approach-control`(`flash`)을 `TypeName="self"`로 직할 디스패치할 수 있다. 이를 통해 불필요한 컨텍스트 왕복 1홉과 쿼터를 절감하면서도 구현 주체와 검증 주체 간 교차 모델 분리 불변식을 100% 유지한다.
- **Spawned `ralph-orchestrator` (다중 파티션 `/agent-legion` Octa-Ralph & 격리 실행)**:
  - `/agent-legion`(또는 `/legion`) 슬래시 명령으로 가동되는 3계층 Octa-Ralph 군단 작전에서는 `legion-commander`(`self`, `Model="inherit"`)가 하위에 최대 8기의 독립 `ralph-orchestrator`(`self`, `Model="inherit"`, `MAX_CONCURRENT_RALPH = 8`) 인스턴스를 동시 스폰하여 각 파티션 분대를 지휘하게 한다. 대규모 Tier 3 과업 등에서 명시적 컨텍스트 격리가 필요한 경우에도 독립 `ralph-orchestrator`를 스폰할 수 있다.

---

## 4. 9-Role Operational Persona Matrix (Antigravity CLI `v1.5.12` / `v1.5.16` / `v1.5.20` Wire Baseline)

| Role ID (`role_id`) | Display Name | Carrier | `Model` Tier & Server Wire Resolution | Access Mode | Slash-Only | Persona Template |
|---|---|---|---|---|---|---|
| `legion-commander` | Legion Commander | `self` | `inherit` (5-Mode Spine: `Gemini 4 Carbon` / `Gemini 4 Neon` / `Orchestrator` [`gemini-pro-orchestrator-neon`] / `Gemini 4 Hydrogen` / `Claude 5.5` · `GPT-OSS`) | `read_only` | `true` (`/agent-legion`, `/legion`) | [legion-commander.md](./personas/legion-commander.md) |
| `ralph-orchestrator` | Ralph Orchestrator | `self` | `inherit` (5-Mode Spine: parent session engine lossless propagation) | `read_only` | `false` | [ralph-orchestrator.md](./personas/ralph-orchestrator.md) |
| `terukirdo-plan` | Terukirdo Plan | `self` | `pro` (`Gemini 4 Argon` — wire `gemini-4-hydrogen-tiered-xhigh`) | `read_only` | `false` | [terukirdo-plan.md](./personas/terukirdo-plan.md) |
| `agy-worker` | AGY Worker | `self` | `inherit` (5-Mode Spine implementation engine) | `write` | `false` | [agy-worker.md](./personas/agy-worker.md) |
| `legion-worker` | Legion Worker | `self` | `inherit` (5-Mode Spine Octa-Ralph partition worker) | `write` | `false` | [legion-worker.md](./personas/legion-worker.md) |
| `first-reviewer` | First Reviewer | `self` | `pro` (`Gemini 4 Argon` — wire `gemini-4-hydrogen-tiered-xhigh`) | `read_only` | `false` | [first-reviewer.md](./personas/first-reviewer.md) |
| `tech-expert` | Tech Expert | `self` | `pro` (`Gemini 4 Argon` — wire `gemini-4-hydrogen-tiered-xhigh`) | `read_only` | `false` | [tech-expert.md](./personas/tech-expert.md) |
| `universal-final-controller` | Universal Final Controller | `self` | `flash` (`Gemini 3.8 Flash` — wire `gemini-4-hydrogen-tiered-high`) | `read_only` | `false` | [universal-final-controller.md](./personas/universal-final-controller.md) |
| `final-approach-control` | Final Approach Control | `self` | `flash` (`Gemini 3.8 Flash` — wire `gemini-4-hydrogen-tiered-high`) | `read_only` | `false` | [final-approach-control.md](./personas/final-approach-control.md) |

> **Multi-Provider Cross-AI Spine Reference**: 상위 세션이 외부 카탈로그 모델(`Claude 5.5` [`claude-opus-5-5-*` / `claude-sonnet-5-5-*`] 또는 `GPT-OSS` [`gpt-oss-120b-medium`])로 기동된 경우, `Model="inherit"` 역할들이 해당 엔진을 그대로 계승하고 `Model="pro"`(`Gemini 4 Argon`) 및 `Model="flash"`(`Gemini 3.8 Flash`)가 이종 프로바이더 교차 검증을 수행한다.

---

## 5. Dual-Brain, Rework & Tactical Radio Core Invariants

1. **Subagent Handle Reuse (`send_message`)**: 동일 과업/파티션 내 Rework 또는 재검증 시 기존 활성 서브에이전트의 `conversationId`에 `send_message(Recipient=conversationId, Message=...)`를 전송하여 파일 컨텍스트와 히스토리를 재사용한다 (`invoke_subagent` 중복 스폰 금지).
2. **No Finding Quota & 4-Element Defect Contract**: `first-reviewer`와 `tech-expert`는 의무 결함 할당량이 없으며(`Zero Finding Quota`), `REWORK REQUIRED`를 유발하는 모든 `P1`/`P2` 결함은 반드시 `[1. 위반된 계약/경계 + 2. 구체적 트리거 + 3. 현재 코드 파일·라인 근거 + 4. 실질적 피해]`의 4요소를 입증해야 한다.
3. **Baseline Test Integrity & Evidence Scope Isolation**: `agy-worker`, `legion-worker`, `universal-final-controller`, `final-approach-control`은 인가 없이 기존 `tests/**` 베이스라인 테스트를 변조·약화하는 행위를 엄격히 금지·적발하며, 오직 실제 프로덕션 diff와 원시 명령 실행 출력(`exit_code == 0`)만을 완료 증거로 인정한다.
4. **Peer Tactical Radio & Disjoint Partitioning**: Octa-Ralph 병렬 작전 시 `.agents/skills/agent-legion/scripts/partition_validator.py`로 `MAX_CONCURRENT_RALPH = 8` 및 파일 무충돌을 검증하고, `.agents/skills/agent-legion/scripts/legion_radio.py` SQLite WAL 게시판과 `send_message` 직통 호출벨로 분대 간 인터페이스를 동기화한다.

---

## 6. Issue `#1886` 3-Stage Safety Monitor Defense & CLI `v1.5.19 ~ v1.5.20` Operational Primitives

1. **Issue `#1886` 3단계 클라이언트 안전 모니터 방어 (Single-Command Shell Discipline)**:
   - Antigravity CLI `v1.5.20`에서도 복합 셸 파이프라인이나 과도한 연속 도구 호출 시 사용자 쿼터로 동기 청구되는 3단계 클라이언트 안전 점검 파이프라인 — **Stage 1 (`agy_tool_safety` 로컬 매처) -> Stage 2 (`sir_flash_lite` 사전 점검, 버스트 시 `HTTP 429` 발생) -> Stage 3 (`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar` 최대 약 300K 미캐시 궤적 문자 재전송 심사)** — 이 작동한다 (`google-antigravity/antigravity-cli#1886`).
   - 모든 9인 역할은 `run_command` 호출 시 불필요한 복합 셸 체이닝(`&&`, `;`) 남발을 지양하고 **독립 단일 명령(Standalone Command) 또는 전용 Python 검증 스크립트 1회 호출** 규율을 준수한다.
2. **CLI `v1.5.19 ~ v1.5.20` 운영 프리미티브 정합성**:
   - **Quiet Subagent Auto-Resume (`v1.5.19+`)**: 백그라운드 태스크나 하위 서브에이전트가 실행 중인 동안 유휴(Quiet) 상태가 된 세션이 무기한 멈추지 않고 자동 재개(Auto-Resume)되어 다단계 Ralph Loop 및 `/agent-legion` Octa-Ralph 웨이브 안정성을 보장한다.
   - **Conversation Lifecycle & Storage Compaction (`agy conversations list | clean | compact`)**: 유휴 저장 대화 및 자식 서브에이전트 궤적 조회·정리(`list`, `clean`)와 백업 보존형 턴 메타데이터 중복 제거 압축(`compact`)을 지원한다.
   - **Custom Model High-Effort Reasoning (`--effort xhigh | max`)**: `customModels` 및 `gemini-api://` 엔드포인트에서 `--effort` / `thinkingLevel`의 `xhigh` 및 `max` 추론 강도가 Gemini Developer API 코덱에 직접 매핑된다.
   - **ACP Cross-App Session Isolation (`agy acp` JSON-RPC `-32002`) & Headless `--conversation` Fail-Fast**: `agy acp`는 타 앱 세션을 목록에서 숨기고 로드/재개 시 즉시 `-32002` 에러로 격리하며, 헤드리스 `-p` / `stream-json` 실행 시 존재하지 않는 `--conversation <id>`에 대해 새 세션을 암묵 생성하지 않고 즉시 비-0 종료 코드(Non-Zero Fail-Fast)로 실패한다.
