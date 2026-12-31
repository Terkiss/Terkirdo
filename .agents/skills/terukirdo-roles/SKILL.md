---
name: terukirdo-roles
description: 'Zero-Tax 9-Role Operational Persona Engine & Slash-Only Helium Codex (/codex, /codex-worker) + Helium Hermes (/hermes, /hermes-worker) Operator Bridges for Terukirdo Protocol v6.1. Provides the 9 role persona templates (Legion Commander, Ralph Orchestrator, Terukirdo Plan, AGY Worker, Legion Worker, First Reviewer, Tech Expert, Universal Final Controller, Final Approach Control) plus STRICT SLASH-COMMAND ONLY Helium Codex Operator (sub-skills/codex-worker.md & scripts/harness/codex_worker.py for OpenAI Codex GPT codex exec, resume, review worker tasks), Helium Hermes Operator (sub-skills/hermes-worker.md & scripts/harness/hermes_worker.py for multi-provider frontier & local dual-GPU llama-server Hermes Agent worker orchestration), and CROSS_REVIEW_EXEMPT_ROLES multi_engine_review.py over Antigravity 1.00x TypeName="self" subagents (inherit, pro, flash).'
---

# Terukirdo Roles (Zero-Tax 9-Role Operational Persona Engine — Terukirdo Protocol v6.1)

`.agents/skills/terukirdo-roles/`는 **Terukirdo Protocol v6.1**의 9대 실무 연산 역할(Operational Personas)을 온디맨드 점진적 공개(Progressive Disclosure) 스킬로 정의하고, Antigravity CLI `v1.6.6`의 **1.00x 기본 내장 서브에이전트 캐리어(`TypeName="self"`)** 위에서 구동하는 핵심 역할 엔진이다.

---

## 1. `.agents/agents/*` 영구 퇴역 및 Zero-Tax `TypeName="self"` 유지 근거 (`#1890`)

`2026-11-30` 서버 측 `4.00x` 과금 배수 철회 이후에도 Antigravity CLI `v1.6.6`(라이브 23슬러그 `AGY_CLI_V166_CATALOG_MODELS`, `1-A` 4-Tier `Model` 물리 잠금, `AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH = 5`, `AGY_CLI_V166_CANONICAL_FILE_TOOLS`, Python SDK `0.1.24`) 하에서 `.agents/agents/*` 영구 퇴역(`docs/archive/legacy-custom-agents-v58/` 보존)과 내장 `invoke_subagent(TypeName="self", ...)` 아키텍처를 유지한다:
1. **`86.8%` Turn-1 KV 프리픽스 캐시 적중 (`6.4x` 미캐시 입력 토큰 절감)**: 부모 시스템 프롬프트·도구 스키마 프리픽스를 100% 공유.
2. **향후 어뷰징 억제 정책 재도입 면역**: 9인 역할을 온디맨드 스킬(`.agents/skills/terukirdo-roles/personas/<role>.md`) + 내장 `self` 캐리어에 고정.
3. **완전한 3-Tier 교차 모델 분리, 워크트리 격리 및 Dual-Kernel 4-모듈 훅 통제**.

---

## 2. 표준 `invoke_subagent` 디스패치 계약 (`[TERUKIRDO_ROLE: <role-id>]`)

```text
invoke_subagent(
  TypeName="self",
  Model="<inherit|pro|flash>",
  Role="<Display Name>",
  Workspace="<inherit|share|branch>",
  Prompt="[TERUKIRDO_ROLE: <role-id>]\nRead .agents/skills/terukirdo-roles/personas/<role-id>.md and execute:\n..."
)
```

### Dual-Kernel 4-Module Fail-Closed Facade & 4-Layer `PreToolUse` 방패 (`< 50 ms`, CLI `v1.6.6`)
- **Dual-Kernel Facades**: `.agents/hooks/pre_tool_use_policy.py` (`184` lazy exports) -> `.agents/hooks/policies/{_shared,file_path_vcs,subagent_swarm,shell_command,slash_worker_gates}.py` 및 `scripts/harness/validate_harness.py` (`145` lazy exports) -> `scripts/harness/validators/{catalog_roles,mcp_http,workspace_includes,plugin_jsonc_auth}.py` (`sys.dont_write_bytecode = True`, `0` `__pycache__`, `SystemExit` 센티넬 + `stdout` 격리, `sys.path[0]` 후순위 stdlib-shadowing 방어, `respond_pre_tool_decision` 단일 출구, `validate_kernel_hygiene` + 심어진 `agy-node*` 차단, `import_manifest.json` 엄격 RFC 8259 및 stdio MCP 환경변수 위생 검증).
- **Layer A–B (캐리어·`1-A` 4-Tier·깊이 5 역할 계층, 슬래시 잠금 & `_record_executes_spec_lock`)**: `define_subagent`·`run_workflow` 영구 `deny`; 내장 4종(`self|research|browser|image-generator`) 외 `deny`; 9대 정규 역할 `Model`은 `inherit|pro|flash|flash_lite` 4종 잠금; `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5` 로컬 트랜스크립트 계층 잠금(`LEAF_CANONICAL_ROLES`는 순수 무태그 `research`만 허용); `/agent-legion`, `/codex`, `/hermes` 3중 슬래시 검증; `UltimateMake` Phase 4 종결은 엄격한 `run_command`-전용 `_record_executes_spec_lock` 허용 목록으로 판정.
- **Layer C (Read-Only 격리 + `CROSS_REVIEW_EXEMPT_ROLES` + `v1.6.6` 심볼릭링크/NTFS 정션·`agy` 가드)**: 7대 Read-Only 역할은 파일·셸 변이·포매터·스냅샷 갱신·HTTP 파일 쓰기·`ConversationService` RPC를 `deny`하며, 전 역할에 페어링된 `(root_lex, root_res)` 심볼릭링크/NTFS 정션(`mklink /J`) 워크스페이스 지원(내부 리파스 탈출·워크스페이스 핸들 삭제 `protected_roots`·`scratch/` 리파스 천장 `deny`) 및 `v1.6.6` `agy --print-timeout` 비음수 Go duration·단일 대시 Go 플래그·`status` 인자 수 가드를 집행한다. 로컬 트랜스크립트에 바인딩된 `CROSS_REVIEW_EXEMPT_ROLES = {"first-reviewer", "tech-expert"}`는 Windows/POSIX 양면 검증 및 `authorized_root_pairs` 앵커링을 통과하는 단일 청정 명령에 한해 `/codex`·`/hermes` 없이도 `scripts/harness/multi_engine_review.py review|status`, `codex_worker.py review`, `hermes_worker.py review`를 읽기 전용 호출할 수 있다(권한 상승/파이프/환경변수/`--prompt-file`/외부 정션 스푸핑 전면 `deny`).

---

## 3. Single-Hop Tier 2 최적화 vs Multi-Partition 스폰 규칙

- **Single-Hop Tier 2 Optimization**: 단일 파티션 일반 Tier 2 작업에서는 최상위 `Terukirdo`가 중간 `ralph-orchestrator` 홉을 생략하고 직접 `terukirdo-plan`(`pro`), `agy-worker`(`inherit`), `first-reviewer`(`pro`), `tech-expert`(`pro`), `universal-final-controller`(`flash`), `final-approach-control`(`flash`)을 직할 디스패치할 수 있다.
- **Spawned `ralph-orchestrator`**: `/agent-legion` Octa-Ralph(`MAX_CONCURRENT_RALPH = 8`) 또는 대규모 Tier 3 격리 실행 시 독립 `ralph-orchestrator`를 스폰한다.

---

## 4. 9-Role Operational Persona Matrix (Antigravity CLI `v1.6.6`)

| Role ID (`role_id`) | Display Name | Carrier | `Model` Tier & Active Runtime Engine (`#2194`) | Access Mode | Slash-Only | Persona Template |
|---|---|---|---|---|---|---|
| `legion-commander` | Legion Commander | `self` | `inherit` (6-Mode Spine: `Carbon / Neon / Helium / Orchestrator / Hydrogen / Claude 5.5`) | `read_only` | `true` (`/agent-legion`, `/legion`) | [legion-commander.md](./personas/legion-commander.md) |
| `ralph-orchestrator` | Ralph Orchestrator | `self` | `inherit` (6-Mode Spine) | `read_only` | `false` | [ralph-orchestrator.md](./personas/ralph-orchestrator.md) |
| `terukirdo-plan` | Terukirdo Plan | `self` | `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | `read_only` | `false` | [terukirdo-plan.md](./personas/terukirdo-plan.md) |
| `agy-worker` | AGY Worker | `self` | `inherit` (6-Mode Spine) | `write` | `false` | [agy-worker.md](./personas/agy-worker.md) |
| `legion-worker` | Legion Worker | `self` | `inherit` (6-Mode Spine) | `write` | `false` | [legion-worker.md](./personas/legion-worker.md) |
| `first-reviewer` | First Reviewer | `self` | `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | `read_only` (+Cross-Review) | `false` | [first-reviewer.md](./personas/first-reviewer.md) |
| `tech-expert` | Tech Expert | `self` | `pro` (`Gemini 4 Hydrogen Tiered XHigh` — `gemini-4-hydrogen-tiered-xhigh`) | `read_only` (+Cross-Review) | `false` | [tech-expert.md](./personas/tech-expert.md) |
| `universal-final-controller` | Universal Final Controller | `self` | `flash` (`Gemini 4 Hydrogen Tiered High` — `gemini-4-hydrogen-tiered-high`) | `read_only` | `false` | [universal-final-controller.md](./personas/universal-final-controller.md) |
| `final-approach-control` | Final Approach Control | `self` | `flash` (`Gemini 4 Hydrogen Tiered High` — `gemini-4-hydrogen-tiered-high`) | `read_only` | `false` | [final-approach-control.md](./personas/final-approach-control.md) |

---

## 5. Dual-Brain, Cross-Review, Rework & Issue `#1886`/`#2185` Invariants

1. **Subagent Handle Reuse (`send_message`)**: 동일 과업/파티션 Rework·재검증 시 기존 `conversationId`로 `send_message`를 재사용한다.
2. **No Finding Quota & 4-Element Defect Contract**: `first-reviewer`·`tech-expert`는 의무 결함 할당량이 없으며, `REWORK REQUIRED` 유발 `P1`/`P2`는 `[1. 위반 계약 + 2. 구체적 트리거 + 3. 파일·라인 근거 + 4. 실질적 피해]` 4요소를 입증한다. 필요 시 `multi_engine_review.py review --uncommitted --role <first-reviewer|tech-expert> --json`으로 이종 모델 자문 2차 의견을 조회할 수 있다.
3. **Baseline Test Integrity & Evidence Scope Isolation**: 인가 없이 기존 `tests/**`를 변조·약화할 수 없으며, 오직 프로덕션 diff와 원시 실행 출력(`exit_code == 0`, `< 60s` `run_harness_tests.py`)만을 완료 증거로 인정한다.
4. **Issue `#1886`·`#2185` Defense**: 다중 헝크 수정은 원자적 `edit_file(Path, Edits=[...])`로 배치하고 `run_command`는 독립 단일 명령 규율을 유지하며, 원시 어셈블리는 `post_tool_use_review.py` `overwriteResult`로 정화한다.

---

## 6. Helium Codex Operator (`/codex` | `/codex-worker`) & Helium Hermes Operator (`/hermes` | `/hermes-worker`)

- **Helium Codex Operator** ([codex-worker.md](./sub-skills/codex-worker.md), `scripts/harness/codex_worker.py`, [slash-skills/codex/SKILL.md](../../../docs/harness/slash-skills/codex/SKILL.md)): `/codex` 또는 `/codex-worker` 슬래시 전용 무태그 `TypeName="self"` (`inherit`/`flash`) 브리지로 OpenAI Codex GPT `exec`/`resume`/`review`를 수행한다 (`--prompt-file` 저장소/스크래치 격리 `403`, `win_safe_replace`, Win32 Job Object `0x2000 | 0x0400`, RFC 9457 `<= 16,384 B`).
- **Helium Hermes Operator** ([hermes-worker.md](./sub-skills/hermes-worker.md), `scripts/harness/hermes_worker.py`, [slash-skills/hermes/SKILL.md](../../../docs/harness/slash-skills/hermes/SKILL.md)): `/hermes` 또는 `/hermes-worker` 슬래시 전용 무태그 `TypeName="self"` (`inherit`/`flash`) 브리지로 다중 프론티어(`auto`, `coral`/`coralbricks`, `deepseek*`, `qwen*`, `gpt*`, `luna*`) 및 로컬 듀얼 GPU(`iq4`, `12g`, `8g` on `127.0.0.1:8899`) `Hermes Agent v1.0.7` 워커를 구동한다 (`provider_coralbricks_concurrency_1.klock` 비삭제 커널 잠금, RFC 9457 `429`/`401` 통일, `--prompt-file` 격리 `403`, `raw_url` 비에코 루프백 SSRF 가드, `T12` 킬스위치, `2 MiB` `.1` 텔레메트리 & 3-State 서킷 브레이커).
