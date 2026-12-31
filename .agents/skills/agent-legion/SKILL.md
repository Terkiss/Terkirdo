---
name: agent-legion
description: STRICT SLASH-COMMAND ONLY (/agent-legion or /legion). Autonomous 3-Tier Octa-Ralph Agent Legion skill where the Legion Commander spawns and manages up to 8 concurrent Ralph Orchestrator instances, each operating its own subordinate workers and verification agents with Peer Tactical Radio coordination. NEVER trigger via natural language conversation.
---

# Agent Legion (에이전트 군단 — Terukirdo Protocol v6.1 × CLI v1.6.6 × Octa-Ralph × 전술 무전망 총괄 체계)

에이전트 군단(`agent-legion`)은 주인님께서 중간 승인 버튼을 누르지 않아도 대규모 작업을 병렬 완수하도록 설계된 **3계층 Octa-Ralph 무인 오케스트레이션 스킬**입니다:
1. **최상위 자동 검토 사령관 (`legion-commander`)**이 전체 과업을 비충돌 파티션으로 분할하고 공용 전술 무전망(`legion_radio.py`)을 개통하며,
2. **하위에 `ralph-orchestrator`를 최대 8기(Octa-Ralph: `Ralph #1` ~ `Ralph #8`, `MAX_CONCURRENT_RALPH = 8`)까지 동시 운용**하고 **2중 전술 교신 프로토콜(`legion_radio.py` 게시판 + `send_message` 직통 호출벨)**로 인터페이스를 조율하며,
3. **각 `ralph-orchestrator`는 자기 하위에 자체 워커(`legion-worker` / `agy-worker`)와 검증관(`terukirdo-plan`, `first-reviewer`, `tech-expert`, `universal-final-controller`, `final-approach-control`) 분대를 운용**합니다.

---

## 0. 절대 발동 규칙: 슬래시 명령 전용 (Slash-Command-Only Trigger Invariant)

> [!CAUTION]
> **대화(자연어) 발동 절대 금지!**
> `legion-commander` 및 `agent-legion` 스킬은 **오직 주인님께서 명시적으로 `/agent-legion` 또는 `/legion` 슬래시 명령을 입력하신 경우에만 발동**합니다. 자연어 요청 시 절대로 자동 호출하지 말고 `"/agent-legion <지시사항>"` 입력을 안내하십시오.

- **물리적 4-Layer 훅 및 인덱서 잠금 (`v6.1` × `v1.6.6` Dual-Kernel Facade & Depth-5 Lock)**:
  - `.agents/hooks/pre_tool_use_policy.py`(`policies/*` 4-모듈 Fail-Closed Facade, `respond_pre_tool_decision` 단일 출구): (1) `define_subagent`·`run_workflow`·비내장 `TypeName` 즉시 `deny`(`#1890`, `1-A` 4-Tier `Model` 고정), (2) `legion-commander` 호출 시 `Prompt`·`lastUserInput`·`transcript.jsonl` 최신 `USER_INPUT` 3중 슬래시 검증 실패 시 즉시 `deny`, (3) Antigravity CLI `v1.6.6` `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5` (`AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH = 5`) 역할 계층 잠금(`Terukirdo [0] -> legion-commander [1] -> ralph-orchestrator [2] -> leaf role [3] -> pure research [4]`, 깊이 `4 <= 5`), (4) 7대 Read-Only 역할 격리, 페어링된 `(root_lex, root_res)` 심볼릭 링크/NTFS 정션 워크스페이스 경계 및 `CROSS_REVIEW_EXEMPT_ROLES` 앵커링을 물리 집행합니다.
  - `skill_indexer.py`: 검색 쿼리에 `/agent-legion` 또는 `/legion`이 없으면 `agent-legion`을 자동 제외합니다.

---

## 1. 3-Tier Octa-Ralph Command Hierarchy & Tactical Radio Net

```text
[Master (주인님): "/agent-legion" 또는 "/legion" 슬래시 명령 입력]
                                  │
                                  ▼
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│              Legion Commander (자동 검토 사령관 / Meta-Review Supervisor)                 │
│  - 비충돌 파티셔닝 (`partition_validator.py`: Wave당 최대 8개 제한)                        │
│  - 전술 무전망 개통 (`legion_radio.py init --reset`) & 호출부호표(`roster-set`) 관리       │
│  - 하위 `ralph-orchestrator` 최대 8기(Ralph #1 ~ #8) 동시 생성·총괄 & Auto-Rework 지시     │
└────┬──────────┬──────────┬──────────┬──────────┬──────────┬──────────┬──────────┬─────────┘
     ▼ [Part 1] ▼ [Part 2] ▼ [Part 3] ▼ [Part 4] ▼ [Part 5] ▼ [Part 6] ▼ [Part 7] ▼ [Part 8]
┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐
│Ralph #1 ││Ralph #2 ││Ralph #3 ││Ralph #4 ││Ralph #5 ││Ralph #6 ││Ralph #7 ││Ralph #8 │
└────┬────┘└────┬────┘└────┬────┘└────┬────┘└────┬────┘└────┬────┘└────┬────┘└────┬────┘
     │◄═════════╬══════════╬══════════╬══════════╬══════════╬══════════╬══════════►│
     │  Peer Tactical Radio: `legion_radio.py` (SQLite WAL Board) + `send_message` │
     ▼          ▼          ▼          ▼          ▼          ▼          ▼          ▼
[Independent Subordinate Squads: terukirdo-plan -> legion-worker -> first-reviewer -> tech-expert -> UFC -> FAC]
                                              │
                                              ▼
                     [Consolidated Universal Final Verification -> Evidence Bundle]
```

---

## 2. Five Immutable Legion Protocols (5대 불변 원칙)

1. **Protocol 1 — Disjoint Partitioning & Max 8 Concurrency**: Wave당 동시 파티션 최대 8개(`MAX_CONCURRENT_RALPH = 8`) 및 `allowed_files` 교집합 공집합을 `.agents/skills/agent-legion/scripts/partition_validator.py`로 사전 검증합니다.
2. **Protocol 2 — Zero-Tax Octa-Ralph Concurrent Dispatch (`TypeName="self"`)**: `legion-commander` -> `ralph-orchestrator`(#1~#8) -> `legion-worker`/`agy-worker` 지휘 척추 전체를 `TypeName="self", Model="inherit"`(6-Mode Spine: `Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5`)으로 연결하고, `first-reviewer`/`tech-expert`(`pro`, 선택적 `multi_engine_review.py` 자문 교차 리뷰 가능) 및 `UFC`/`FAC`(`flash`)로 독립 검증하며, Issue `#1886` 단일 명령 규율을 준수합니다.
3. **Protocol 3 — Autonomous Meta-Review & Auto-Rework Gate**: 결함 발견 시 기존 `conversationId`에 `send_message`로 즉각 Auto-Rework(동일 이슈 최대 3회)를 지시합니다.
4. **Protocol 4 — Consolidated Universal Verification**: 전 Wave 완료 후 사령관이 전체 빌드, 전역 테스트(`scripts/harness/run_harness_tests.py` 등), Git 작업 트리 무결성을 직접 검증하여 단일 Evidence Bundle로 상신합니다.
5. **Protocol 5 — Peer Tactical Radio Net**: `.agents/skills/agent-legion/scripts/legion_radio.py` SQLite WAL 게시판(`.agents/state/legion_radio.db`, 메시지 최대 2,000자)에 `#seq` 규격을 게시하고, 즉각 조율이 필요한 분대장만 `send_message(Recipient=<conv_id>, Message="[RADIO #seq] ...")`로 선택 기상시킵니다(타 분대 `allowed_files` 대리 수정 금지).

---

## 3. Step-by-Step Execution Flow (슬래시 명령 발동 시)

1. **Step 0**: 주인님 입력 `/agent-legion` 또는 `/legion` 확인 후 `invoke_subagent(TypeName="self", Model="inherit", Role="Legion Commander", Prompt="[TERUKIRDO_ROLE: legion-commander]\n[SLASH_TRIGGER: /agent-legion]\nRead `.agents/skills/terukirdo-roles/personas/legion-commander.md` and execute ...")` 소환.
2. **Step 1 (단일 명령 규율)**:
   ```powershell
   python -B -X utf8 .agents/skills/agent-legion/scripts/partition_validator.py partitions.json
   ```
   ```powershell
   python -B -X utf8 .agents/skills/agent-legion/scripts/legion_radio.py init --mission "<미션명>" --reset
   ```
3. **Step 2**: 최대 8기 `ralph-orchestrator` 병렬 스폰 및 `legion_radio.py roster-set --squad Ralph-<k> --conv-id <id> --partition P<k> --scope "<담당 파일>"` 등록.
4. **Step 3**: `legion_radio.py read --since <last_seq>` 및 각 분대 보고 무인 자동 심사 · 결함 시 `send_message` Auto-Rework.
5. **Step 4**: 통합 빌드·전역 테스트·Git 무결성 검증 후 단일 Evidence Bundle 상신.
