---
name: agent-legion
description: STRICT SLASH-COMMAND ONLY (/agent-legion or /legion). Autonomous 3-Tier Octa-Ralph Agent Legion skill where the Legion Commander spawns and manages up to 8 concurrent Ralph Orchestrator instances, each operating its own subordinate workers and verification agents with Peer Tactical Radio coordination. NEVER trigger via natural language conversation.
---

# Agent Legion (에이전트 군단 — 자동 검토 사령관 × 최대 8기 동시 Octa-Ralph 에이전트 × 전술 무전망 총괄 체계)

에이전트 군단(`agent-legion`)은 주인님께서 중간중간 일일이 검토하거나 승인 버튼을 누르지 않아도 대규모 작업을 병렬로 끝까지 완수할 수 있도록 설계된 **3계층 Octa-Ralph 무인 오케스트레이션 스킬**입니다:
1. **최상위 자동 검토 사령관 (`legion-commander`)**이 전체 과업을 비충돌 파티션으로 분할하고 공용 전술 무전망(`legion_radio.py`)을 개통하며,
2. **하위에 `ralph-orchestrator`(랄프 에이전트)를 최대 8기(Octa-Ralph: `Ralph #1` ~ `Ralph #8`, `MAX_CONCURRENT_RALPH = 8`)까지 동시에 생성·운용**하고, 분대장끼리 **2중 전술 교신 프로토콜(`legion_radio.py` 게시판 + `send_message` 직통 호출벨)**로 실시간 인터페이스를 조율하며,
3. **각각의 `ralph-orchestrator`는 자기 하위에 자체적인 워커(`legion-worker` / `agy-worker`)와 각종 검증관(`terukirdo-plan`, `first-reviewer`, `tech-expert`, `universal-final-controller`, `final-approach-control`) 분대를 생성·운용**합니다.

---

## 🚨 0. 절대 발동 규칙: 슬래시 명령 전용 (Slash-Command-Only Trigger Invariant)

> [!CAUTION]
> **대화(자연어) 발동 절대 금지!**
> 자동 검토 사령관(`legion-commander`) 및 `agent-legion` 스킬은 중간 수동 검토 없이 최대 8기의 랄프 에이전트와 산하 분대를 동시 가동하므로, **일반 자연어 대화로는 절대로 발동하지 않습니다.**

1. **오직 슬래시 명령으로만 발동**:
   - 주인님께서 명시적으로 **`/agent-legion`** 또는 **`/legion`** 슬래시 명령을 입력하신 경우에만 발동합니다.
2. **자연어 요청 시 행동 지침 (자동 발동 금지 & 슬래시 명령 안내)**:
   - 만약 주인님이 슬래시 명령 없이 일반 대화로 *"에이전트 군단 가동해줘"*, *"병렬로 다 구현해줘"*, *"중간 검토 없이 무인으로 끝내줘"*라고 말씀하시면, 테르키르도는 **절대로 `legion-commander`를 자동 호출하지 않고** 다음과 같이 안내합니다:
     > *"주인님, 자동 검토 사령관(`legion-commander`) 체제는 안전을 위해 대화로는 자동 발동되지 않으며, 오직 `/agent-legion` (또는 `/legion`) 슬래시 명령으로만 가동됩니다. `/agent-legion` 명령으로 발동해 주시겠어요?"*
3. **물리적 4-Layer 훅 및 인덱서 잠금 (`#1890` Post-Revert KV-Cache Shield, `v1.6.3` / `v1.6.2` / `v1.6.1` / `v1.6.0` / `v1.5.32` / `v1.5.31` / `v1.5.30` Explicit-Decision Funnel, `15+4` Env/Daemon/Plugin/JSONC/Junction Guards, Launcher/POSIX-Escape/Tokenized/URI/NUL Guards & Slash Lock)**:
   - `pre_tool_use_policy.py`(`respond_pre_tool_decision` 명시적 `"decision"` 단일 출구로 `v1.5.30` 워크스페이스 `"decision"` 생략 시 기본 `"allow"` fail-open 원천 봉쇄 및 `v1.5.32` `\x00`/`%00` NUL 바이트 즉시 차단): (1) `define_subagent` 및 내장 4종(`self`, `research`, `browser`, `image-generator`) 외의 레거시 커스텀 `TypeName` 호출을 `#1890` Post-Revert 방패(`2026-11-30` 서버 측 `4.00x` 과세 철회 이후에도 `86.8%` Turn-1 KV 캐시 공유·`6.4x` 미캐시 입력 절감 및 향후 안티어뷰징 정책 면역 보존)로 즉시 **`deny`** 차단하며(`1-A` 결정에 따라 9대 정규 역할 `Model`은 `inherit|pro|flash|flash_lite` 4종만 허용), (2) `invoke_subagent(TypeName="self", Model="inherit", Role="Legion Commander", Prompt="[TERUKIRDO_ROLE: legion-commander]\n...")` 호출 시 프롬프트, `lastUserInput`, 및 실제 대화 트랜스크립트(`transcript.jsonl`)의 최신 `USER_INPUT` 중 어느 하나라도 `/agent-legion`(또는 `/legion`)이 없으면 즉시 **`deny`**로 물리 차단하고, (3) 7대 Read-Only 역할(`legion-commander`, `ralph-orchestrator`, `terukirdo-plan`, `first-reviewer`, `tech-expert`, `UFC`, `FAC`) 및 Write 워커 경계에 대해 `v1.6.1` `15+4` 인라인 하이재킹 환경변수 매트릭스(`HGMERGE`..`CURL_HOME` + `{HG, DIFF, MERGE, PWD}` `export`/`set -a` 감시), RO `agy` 엄격 플래그 허용 목록(`plugins validate`·`agent(s)` 포함) 및 Write `agy`(`-c` 불리언 분리·23개 2인자 플래그 정합) `server`/`remote-control`/`--hub`/`--dangerously-skip-permissions`/`plugin(s) install|uninstall|enable|disable|import`/`mcp add|remove|enable|disable` 비위치적 `force_ask`, `auth.json`/`cli-server.lock` 보호, Windows NTFS `os.path.isjunction` 격리·`parse_jsonc_bytes` UTF-8 BOM/JSONC `mcp_config.json`·`plugin.json` 검증 및 포터블 `1.1.0` `UserPromptSubmit` 검증, Windows `.com` 런처 정규화(`.exe`/`.cmd`/`.bat`/`.com`/`.ps1`), 비인용 POSIX 역슬래시 이스케이프 동사(`g\it`, `r\m`, `c\url`) 대 Windows 역슬래시 경로(`D:\...\build_tmp`) 간 엄격 정책 조화(`posix_escape`), 정규화 `(verb, rest)` 토큰화 `DENY`/`FORCE_ASK`, `file:` URI 및 PowerShell `FileSystem::`·`Registry::`(`Env:` 보존) 루트/VCS 삭제 차단, 교차 셸 실행 하이재킹 환경변수(`ENV_ASSIGN_RE` 슬래시 값 프리픽스 및 투명 POSIX 래퍼 박리, `ANTIGRAVITY_LS_*` 전 역할 `deny`, `EXEC_HIJACK_ENV_*` 및 PowerShell 동적 `& $var` / `. $var` Read-Only `deny` / Write `force_ask`), 단독 대화 `scratch/` 격리(`_is_isolated_brain_scratch_dir` — `$HOME/.git`·`$HOME/.jj` 등반 차단), 워크스페이스 규칙 `@[label](path)` 인클루드 경계 검증(`validate_harness.py`), 및 VCS 내부 메타데이터(비공존 Jujutsu `.jj` 최근접 조상 루트 탐색, 대칭 `.git`/`.jj`/`.hg`/`.svn` [`GIT~1`/`JJ~1`/`HG~1`/`SVN~1`] 보호, 내부 훅 `-c core.fsmonitor=false` 및 `git config` / `git update-ref` / `git symbolic-ref` 가드) 변이를 트랜스크립트 기반으로 물리 차단합니다.
   - `skill_indexer.py`: 검색 쿼리에 `/agent-legion` 또는 `/legion`이 없으면 SAD 라우팅 후보에서 `agent-legion`을 자동 제외합니다.

---

## 1. 3-Tier Octa-Ralph Command Hierarchy & Tactical Radio Net (3계층 지휘 및 전술 무전 계통도)

```text
[Master (주인님): "/agent-legion" 또는 "/legion" 슬래시 명령 입력]
                                  │
                                  ▼ (슬래시 명령 물리 검증 통과 시에만 기동)
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│              ⚔️ Legion Commander (자동 검토 사령관 / Meta-Review Supervisor)               │
│  - 전체 과업 DAG 분해 & 비충돌 파티셔닝 (`partition_validator.py`: Wave당 최대 8개 제한)   │
│  - 전술 무전망 개통 (`legion_radio.py init --reset`) & 분대 호출부호표(`roster-set`) 관리  │
│  - 하위에 `ralph-orchestrator`를 최대 8기(Octa-Ralph: Ralph #1 ~ #8) 동시 생성·총괄 운용   │
│  - 무전 열람(`read --since`) + 결과물 무인 자동 검토 & 결함 시 즉시 Auto-Rework 지시       │
└────┬──────────┬──────────┬──────────┬──────────┬──────────┬──────────┬──────────┬─────────┘
     │ #1       │ #2       │ #3       │ #4       │ #5       │ #6       │ #7       │ #8
     ▼ [Part 1] ▼ [Part 2] ▼ [Part 3] ▼ [Part 4] ▼ [Part 5] ▼ [Part 6] ▼ [Part 7] ▼ [Part 8]
┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐┌─────────┐
│Ralph #1 ││Ralph #2 ││Ralph #3 ││Ralph #4 ││Ralph #5 ││Ralph #6 ││Ralph #7 ││Ralph #8 │
└────┬────┘└────┬────┘└────┬────┘└────┬────┘└────┬────┘└────┬────┘└────┬────┘└────┬────┘
     │◄═════════╬══════════╬══════════╬══════════╬══════════╬══════════╬══════════►│
     │  📻 Peer Tactical Radio: `legion_radio.py` (SQLite WAL Board) + `send_message` │
     ▼          ▼          ▼          ▼          ▼          ▼          ▼          ▼
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│ [Ralph #1 ~ #8 Independent Subordinate Squads]                                            │
│ • terukirdo-plan (실행 카드 설계)     • legion-worker / agy-worker (배타적 파티션 구현)    │
│ • first-reviewer (1차 마이크로 리뷰)  • tech-expert (2차 적대적 교차 심판)                 │
│ • universal-final-controller (UFC)    • final-approach-control (FAC)                      │
└─────────────────────────────────────────────┬─────────────────────────────────────────────┘
                                              │ (결함 시 사령관이 해당 Ralph #k에 무인 Auto-Rework 하달)
                                              ▼ (전 파티션·Wave 완수 시)
                     ┌────────────────────────────────────────────────────────┐
                     │      Consolidated Universal Final Verification         │
                     │   (사령관 통합 빌드·전역 테스트·Git 무결성 직접 검증)    │
                     └────────────────────────────┬───────────────────────────┘
                                                  ▼
                                  [완결된 단일 Evidence Bundle 상신]
```

---

## 2. Five Immutable Legion Protocols (5대 불변 원칙)

### Protocol 1: Disjoint Partitioning & Max 8 Concurrency (비충돌 배타적 파티셔닝 & 최대 8기 동시 제한)
- 사령관(`legion-commander`)은 동시에 운용할 하위 `ralph-orchestrator` 파티션(Wave)을 구성할 때:
  1. **Wave당 동시 실행 파티션 수를 최대 8개(`MAX_CONCURRENT_RALPH = 8`)로 엄격히 제한**합니다. 파티션이 9개 이상인 경우 Wave 1(최대 8개), Wave 2(최대 8개) 형태로 순차 배치합니다.
  2. 동일 Wave 내 각 파티션의 `allowed_files` 교집합이 **반드시 공집합($\emptyset$)**이 되도록 분할합니다.
- 디스패치 전 반드시 `.agents/skills/agent-legion/scripts/partition_validator.py`를 실행하여 **동시 8기 이하 여부**와 **파일 충돌 0건**을 결정론적으로 검증합니다.

### Protocol 2: Zero-Tax Octa-Ralph Concurrent Dispatch (`TypeName="self"`), 6-Mode Adaptive Session Spine & Squad Execution (최대 8기 랄프 동시 생성 및 분대 운용)
- 사령관은 `.agents/skills/terukirdo-roles/personas/legion-commander.md` 및 `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md` 실무 규격에 따라 내장 `1.00x` 캐리어 `invoke_subagent(TypeName="self", Model="inherit", Role="Ralph Orchestrator #k", Prompt="[TERUKIRDO_ROLE: ralph-orchestrator]\n...")`로 **최대 8기의 `ralph-orchestrator`(`Ralph #1` ~ `Ralph #8`)를 동시에 병렬 호출**하며(`#1890` `2026-11-30` 서버 측 `4.00x` 과세 철회 이후에도 `86.8%` Turn-1 KV 캐시 적중 [`13,506` cached vs `2,062` uncached = `6.4x` 절감] 및 향후 안티어뷰징 면역 보장), CLI `v1.5.16` ~ `v1.6.1` (`v1.6.0` 23슬러그 `AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` 및 역사적 `v1.5.32` · `v1.5.31` · `v1.5.30` · `v1.5.29` · `v1.5.28` · `v1.5.23` · `v1.5.20` 20슬러그 `AGY_CLI_V1532_CATALOG_MODELS` 호환, 내장 스킬 제외 `20,000`-토큰 사용자 커스터마이제이션 예산, 최신 우선 `24 MiB` 아티팩트 미디어 한도 및 `50`페이지 PDF 토큰 상한, 비대화형 서브에이전트 승인 프롬프트 `60s` 타임아웃, `read_file` `<line>:` 생략 및 멀티모달 옵션, MDM `admin_settings.json` [`agentControls`/`browserControls`/`mcpControls`/`featureControls`] 거버넌스, `agy acp` `/usage` · 세션별 `AGY_CLI_AUTO_COMPACT_OVERRIDE` · `session/list` `cwd` 필터링)의 `update_steps` 실시간 체크리스트, `v1.5.19` Quiet 세션 자동 재개, `v1.5.22` `send_message` 후 자동 기상 및 `rootConversationId` 읽기 전용 부모 슬래시 의도 격리, `v1.5.32` 서브에이전트 핸들 재사용(`send_message`) 시 경과 타이머·잔존 `stopped` 상태 자동 리셋 및 요약 원시 UUID 은닉, `v1.5.25`~`v1.6.1` Fail-Closed `PreToolUse`(`respond_pre_tool_decision` 명시적 `"decision"` 단일 출구, `15+4` 환경변수·`agy` 데몬/허브 가드, Windows NTFS `os.path.isjunction` 격리 및 `UserPromptSubmit` 검증, `.com` 런처 정규화, `posix_escape` 동사 대 Windows 경로 조화, 토큰화 `(verb, rest)` `DENY`/`FORCE_ASK`, `\x00` NUL 가드, `file:`/`FileSystem::`/`Registry::` 삭제 방어, 단독 대화 `scratch/` 격리, `@[label](path)` 규칙 인클루드 검증, 교차 셸 `ENV_ASSIGN_RE`/`EXEC_HIJACK_ENV_*`/래퍼/`& $var` 가드, 비공존 `.jj` 루트 및 `.git`/`.jj`/`.hg`/`.svn` VCS 메타데이터·`-c core.fsmonitor=false`·`git config` 가드)·이중 모드 `StopHookResult`(자식 `rootConversationId` `MEMORY.md` 면제 및 `.jj` 전용 루트·단독 `scratch/` 청정 통과)·Read-Only 루프백 `ConversationService`/포매터 차단, 그리고 선택적 `Workspace="share" | "branch"` 격리 워크트리(`workspacePaths` 기반 `pre_tool_use_policy.py` 물리 격리)를 함께 활용합니다.
- **6-Mode Adaptive Session Spine (`Model="inherit"` 무손실 전파 — Terukirdo v6.0 × Antigravity CLI v1.6.3 / v1.6.2 / v1.6.1 / v1.6.0 / v1.5.32 / v1.5.31 / v1.5.30 / v1.5.29 / v1.5.28 / v1.5.23 / v1.5.20 [v1.5.16 Catalog · v1.5.12 Wire Tier baseline])**: `legion-commander` → `ralph-orchestrator`(#1~#8) → `legion-worker`/`agy-worker`로 이어지는 지휘 척추 전체가 `TypeName="self", Model="inherit"`으로 연결되어(`v1.6.3` 격리 Git 워크트리 생성 시 중첩 비추적 Git 저장소 자동 스킵 및 `v1.6.2` 턴당 최대 `16`개 병렬 안전 도구 호출·개인 계정 Gemini `64 MiB` 미디어 예산·스킬 인지 컨텍스트 압축 지원), 주인님의 6대 전략 세션 모드(**1. Gemini 4 Carbon** 플래그십 정밀 모드, **2. Gemini 4 Neon [`High`/`XHigh`/`Medium`]** 밸런스드 프론티어 코딩 주력 모드, **3. Gemini Helium [`gemini-helium-low|medium|high|xhigh`]** 고밀도 고속 프론티어 모드, **4. Orchestrator [`gemini-pro-orchestrator` / `gemini-pro-orchestrator-neon`, `--effort` 기본 `high`]** 동적 하이브리드 모드, **5. Gemini 4 Hydrogen [`High`/`XHigh`]** 초고속 병렬 실행 모드, 또는 **6. Multi-Provider Cross-AI Spine [`claude-opus-5-5-high` / `claude-sonnet-5-5-high`]** 이종 프로바이더 척추 모드; 단독 `gpt-oss-120b-medium` 및 구 Argon 단독 오케스트레이터 슬러그는 퇴역)를 8개 분대 전체에 손실 없이 전파합니다.
- 각각의 `ralph-orchestrator`는 배정받은 파티션 내부에서 독립적으로 `.agents/skills/terukirdo-roles/personas/<role>.md` 실무 템플릿과 `TypeName="self"` 캐리어(`terukirdo-plan [Model="pro" → Gemini 4 Hydrogen Tiered XHigh gemini-4-hydrogen-tiered-xhigh]` → `legion-worker`/`agy-worker [Model="inherit"]` → `first-reviewer [Model="pro" → Gemini 4 Hydrogen Tiered XHigh gemini-4-hydrogen-tiered-xhigh]` → `tech-expert [Model="pro" → Gemini 4 Hydrogen Tiered XHigh gemini-4-hydrogen-tiered-xhigh]` → `universal-final-controller [Model="flash" → Gemini 4 Hydrogen Tiered High gemini-4-hydrogen-tiered-high]` → `final-approach-control [Model="flash" → Gemini 4 Hydrogen Tiered High gemini-4-hydrogen-tiered-high]`)로 산하 분대를 운용하며, 셸 실행 시 Issue `#1886` Stage 2(`sir_flash_lite` `HTTP 429`) 및 Stage 3(`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar`) 안전 모니터 쿼터 보호를 위한 단일 명령 규율(불필요한 `&&` / `;` 체인 배제)을 준수합니다.

### Protocol 3: Autonomous Meta-Review & Auto-Rework Gate (사령관 무인 자동 검토 및 자동 재작업)
- 각 `ralph-orchestrator`가 자기 파티션의 구현 및 산하 검증관 판정 결과를 사령관에게 보고하면, 사령관이 주인님을 대신하여 무인으로 자동 검토(Meta-Review)합니다.
- **판정 및 무인 제어**:
  - **합격**: 해당 `ralph-orchestrator` 슬롯을 완료 승인하고, 대기 중인 다음 Wave 파티션이 있으면 즉시 투입합니다.
  - **불합격 (결함/테스트 실패/경계 누수)**: 사령관이 사람에게 묻지 않고 즉시 구체적인 Finding과 수정 지침을 내려 기존 `conversationId` 핸들(`send_message` — `v1.5.32`에서 경과 타이머·잔존 `stopped` 상태 자동 리셋 및 요약 원시 UUID 은닉)로 해당 `ralph-orchestrator`가 산하 워커와 검증관을 다시 돌려 **Auto-Rework**(동일 이슈 최대 3회)를 수행하도록 명령합니다.

### Protocol 4: Consolidated Universal Verification (최종 통합 물리 검증)
- 모든 Wave의 `ralph-orchestrator`들이 완수되면, 사령관이 최종적으로 프로젝트 전체 빌드, 전역 테스트 스위트, Git 작업 트리 무결성을 직접 실행(`run_command`)하여 파티션 간 통합 회귀 결함이 0건임을 보증한 뒤 주인님께 단일 Evidence Bundle로 보고합니다.

### Protocol 5: Tactical Radio Net & Shared Radio Board (전술 무전망 및 공용 무전 게시판)
병렬 가동 중인 최대 8개 분대(`Ralph-1` ~ `Ralph-8`) 및 사령관(`Commander`)이 파일 충돌이나 컨텍스트 낭비 없이 실시간으로 공유 인터페이스·스키마·블로커를 조율하기 위해 **2중 전술 교신 체계**를 운용합니다:
1. **[채널 1] 공용 무전 게시판 (`.agents/skills/agent-legion/scripts/legion_radio.py`)**:
   - SQLite WAL + `busy_timeout=5000` + `BEGIN IMMEDIATE` 트랜잭션 기반의 무락(Lock-free) 런타임 상태 DB(`.agents/state/legion_radio.db`)를 사용합니다.
   - 작전 개시 시 사령관이 `init --mission "<미션명>" --reset`으로 초기화하고, 각 분대장 스폰 직후 `roster-set --squad Ralph-<k> --conv-id <id> --partition <id> --scope "..."`로 호출부호표를 등록합니다.
   - 각 분대장(`ralph-orchestrator`) 및 산하 워커(`legion-worker`)는 공유 규격 확정 시 `post --from Ralph-<k> --to ALL|Ralph-<m> --tag INTERFACE|SCHEMA|DECISION|BLOCKER|DONE --msg "..."`로 게시하여 원자적 일련번호(`#1`, `#2`, ...)를 발급받고, `read --since <last_seq> --to Ralph-<k>`로 증분 열람합니다.
2. **[채널 2] 직통 무전 호출벨 (`send_message` Peer 통신 — Zero-Waste Wakeup)**:
   - 대기(유휴) 상태인 특정 형제 분대장이나 사령관의 즉각 확인·조율이 꼭 필요한 경우에만, 먼저 `legion_radio.py post`로 `#seq`를 발급받은 뒤 `roster`에서 확인한 대상 `conv_id`로 `send_message(Recipient=<대상 conv_id>, Message="[RADIO #seq] 핵심 용건 1줄")`을 호출하여 **해당 분대장 1기만 선택적으로 기상**시킵니다.
3. **2,000자 상한 가드 & 타 분대 파일 대리 수정 절대 금지**:
   - 무전 메시지 길이는 최대 **2,000자(`MAX_MSG_LENGTH = 2000`)**로 물리 제한되며, 전체 코드 복붙 없이 시그니처·스키마·경로 요약만 게시합니다.
   - 어떤 분대도 타 분대의 `allowed_files`를 직접/대리 수정할 수 없으며, 변경이 필요하면 반드시 담당 분대장에게 무전(`[RADIO #seq]` + `send_message`)으로 요청합니다.

---

## 3. Step-by-Step Execution Flow (슬래시 명령 발동 시)

1. **Step 0 (슬래시 명령 확인 및 Zero-Tax 사령관 소환)**:
   - 주인님의 입력에 `/agent-legion` 또는 `/legion`이 있는지 확인 후, `invoke_subagent(TypeName="self", Model="inherit", Role="Legion Commander", Prompt="[TERUKIRDO_ROLE: legion-commander]\n[SLASH_TRIGGER: /agent-legion]\nRead `.agents/skills/terukirdo-roles/personas/legion-commander.md` and execute ...")`로 소환.
2. **Step 1 (사령관 파티셔닝, 최대 8기 무충돌 물리 검증 및 전술 무전망 개통 — Issue `#1886` 단일 명령 규율)**:
   ```powershell
   python .agents/skills/agent-legion/scripts/partition_validator.py partitions.json
   ```
   ```powershell
   python .agents/skills/agent-legion/scripts/legion_radio.py init --mission "<미션명>" --reset
   ```
3. **Step 2 (최대 8기 `ralph-orchestrator` 동시 생성, 호출부호 등록 및 산하 분대 가동)**:
   - 사령관이 `invoke_subagent(TypeName="self", Model="inherit", Role="Ralph Orchestrator #1", Prompt="[TERUKIRDO_ROLE: ralph-orchestrator]\nRead `.agents/skills/terukirdo-roles/personas/ralph-orchestrator.md` ...")`로 `Ralph #1` ~ `Ralph #8`을 동시 생성·운용하고 반환된 `conversationId`를 즉시 등록:
   ```powershell
   python .agents/skills/agent-legion/scripts/legion_radio.py roster-set --squad Ralph-1 --conv-id <conv_id> --partition P1 --scope "<담당 파일>"
   ```
   - 각 랄프 에이전트는 `legion_radio.py roster` 및 `post / read --since` + 필요 시 `send_message` 직통 호출벨로 형제 분대와 인터페이스를 맞추며 `TypeName="self"` + `[TERUKIRDO_ROLE: <role>]`로 자기 산하 분대(`legion-worker`/`agy-worker` [`Model="inherit"`], `first-reviewer`/`tech-expert` [`Model="pro"`], `UFC`/`FAC` [`Model="flash"`])를 가동.
4. **Step 3 (사령관 무인 자동 검토, 무전 중재 & Auto-Rework)**:
   - 사령관이 `legion_radio.py read --since <last_seq>`와 각 랄프 에이전트의 보고를 자동 심사하고 결함 시 즉시 Auto-Rework 지시.
5. **Step 4 (최종 통합 검증 및 완료 상신)**:
   - 전 과정 무인 완주 후 통합 Evidence Bundle을 주인님께 일괄 보고.
