# AI 성능 평가 카드

> 실전 협업을 통해 검증된 AI별 성능 평가.  
> 주관적 평가가 아닌, 실제 작업 결과 기반.

---

## GPT 5.6 (OpenAI)

**검증일:** 2026-07-20  
**프로젝트:** Claude4Net agy-server  
**역할:** 리뷰어 + 구현자  

### 능력치

| 영역 | 점수 | 근거 |
|---|---|---|
| 코드 리뷰 | ⭐⭐⭐⭐⭐ | 파서 오류 재현, agy --help 확인, 상태 전이 추적 |
| 아키텍처 분석 | ⭐⭐⭐⭐⭐ | FIFO + 비동기Writer = 비원자적 판단 |
| 구현 (코드 생성) | ⭐⭐⭐⭐⭐ | 1번에 437줄 재설계 + 테스트 7개 |
| 보안 감사 | ⭐⭐⭐⭐☆ | --sandbox --mode=plan --print 3중 적용 |
| 테스트 설계 | ⭐⭐⭐⭐⭐ | 24 동시 요청 역순 응답, fake-agy E2E |
| MVP 판단력 | ⭐⭐⭐☆☆ | 의도적 미구현도 FAIL 처리 경향 |

### 특징

- **재현 기반 검증** — 증거를 만들어서 보여줌
- **패치보다 재설계** — 문제의 근본을 해결
- **주석 최소** — 구조로 의도를 표현
- **에이전트 도구 적극 활용** — 파서, 빌드, CLI를 직접 실행

### 최적 역할

1. 코드 리뷰어 (최고)
2. 전체 모듈 재설계 (매우 강)
3. 테스트 설계 및 구현 (매우 강)

### 주의점

- MVP 범위 밖 항목을 결함으로 지적하는 경향
- 코드 양이 많아도 주석이 최소 → 읽는 사람의 실력을 요구
- csc.exe 경로 하드코딩 등 환경 의존성이 가끔 보임

---

## Gemini 4, Gemini Helium & Multi-Provider Full-Spectrum Ecosystem (테르키르도 v6.1 Zero-Tax 9-Role Skill Engine — 6-Mode Adaptive Session Spine, Verifiers & Gatekeepers)

**검증일:** 2026-12-31 (2026-12-27 · 2026-12-24 · 2026-12-20 기준 갱신; Protocol v6.1 × Antigravity CLI v1.6.6 / v1.6.5 / v1.6.4 / v1.6.3 / v1.6.2 / v1.6.1 / v1.6.0 [Live 23-Slug Catalog `AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V163_CATALOG_MODELS == AGY_CLI_V162_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` adding `Gemini Helium` `gemini-helium-{low,medium,high,xhigh}` & retiring `gemini-pro-orchestrator-argon` in `v1.6.0+`; `1-A` Canonical 4-Tier Lock vs `AGY_CLI_V166_SUBAGENT_PICKER_DISPLAY_MODELS` / `AGY_CLI_V162_SUBAGENT_PICKER_DISPLAY_MODELS` 17 Personal-Account Gemini Picker Display Names; `5`-level local subagent nesting depth cap `AGY_CLI_V166_MAX_LOCAL_SUBAGENT_DEPTH = 5`; `AGY_CLI_V166_CANONICAL_FILE_TOOLS`; `184` PreToolUse / `145` validate_harness lazy exports; `87` tests across `12` suites] & Historical v1.5.32 / v1.5.31 / v1.5.30 / v1.5.29 / v1.5.28 / v1.5.23 / v1.5.20 [20-Slug `AGY_CLI_V1532_CATALOG_MODELS == ... == AGY_CLI_V1520_CATALOG_MODELS` · `AGY_ADC_AUTH` Live Default-Config Catalog · v1.5.16 27-Slug Historical Alias · v1.5.12 Wire Baseline · Python SDK v0.1.24] Zero-Tax `TypeName="self"` 9-Role Skill Engine 전면 정렬)
**아키텍처:** Zero-Tax Built-in `TypeName="self"` Carrier (`1.00x` 쿼터 요율 + `86.8%` Turn-1 KV 캐시 적중 [`6.4x` 미캐시 입력 토큰 절감]; `#1890` `2026-11-30` 서버 측 `4.00x` 롤백 이후에도 KV 캐시 경제성 및 차세대 어뷰징 제재 면역을 위해 `.agents/agents/*` 영구 퇴역 유지) × `.agents/skills/terukirdo-roles/personas/<role>.md` × 6-Mode Adaptive Session Spine (`inherit`: `Gemini 4 Carbon` · `Gemini 4 Neon` · `Gemini Helium [gemini-helium-low|medium|high|xhigh]` · `Orchestrator [gemini-pro-orchestrator / gemini-pro-orchestrator-neon; 역사적 gemini-pro-orchestrator-argon은 v1.6.0+ 퇴역]` (`--effort none|low|medium|high|xhigh|max`, 기본 `high`, `v1.5.28`+ Gemini Enterprise/Vertex AI/ADC 동적 `Orchestrator` 해석 및 `customModels` `thinkingLevel` `xhigh|max` 지원) · `Gemini 4 Hydrogen [Low/Medium/High/XHigh]` · `Multi-Provider Cross-AI Spine [claude-opus-5-5-low|medium|high · claude-sonnet-5-5-low|medium|high]`, 총 23개 활성 슬러그 `AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V161_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` [`AGY_CLI_V166_GEMINI_MODELS` 17 + `AGY_CLI_V166_EXTERNAL_MODELS` 6]; `AGY_ADC_AUTH`/GCP pay-as-you-go 세션은 Google Cloud default-config 라이브 모델 카탈로그 동적 조회; `GEMINI_API_KEY` 단독 인증 시 CLI `v1.5.29`+ 기본값 `gemini-3.1-flash-lite` 폴백; `v1.6.2`–`v1.6.6` `PreToolUse` 페어드 `(root_lex, root_res)` 심볼릭링크/NTFS 정션 격리·`protected_roots` 핸들 삭제·`common.py` `scratch/` 천장·`MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5` 역할 계층 스폰 잠금·`agy` `-c` 불리언/비음수 `--print-timeout`/단일대시 Go 플래그/`status` 인자/`has_help`/Write `--settings`·`plugin(s)`·`mcp` `force_ask`·RO `plugins validate`·`agent(s)` 허용·`_record_executes_spec_lock` 엄격 `run_command` 허용 목록·`parse_jsonc_bytes` JSONC/UTF-8 BOM·`.antigravity-plugin`/`.gemini-plugin` 디렉터리 선행 격리·엄격 RFC 8259 `auth.json`/`themes/*.json`/Step F `import_manifest.json`·식재 `agy-node*` 위생·MCP HTTP URL(비에코)/프레이밍 헤더/최소 stdio 보안·`ask > allow` 저장 권한 우선·`16` 병렬 도구 호출·개인 계정 Gemini `64 MiB` 미디어 예산·`--dangerously-skip-permissions`/`--sandbox` 관리자 정책 경합 수정·중첩 비추적 Git 저장소 워크트리 스킵·`/fork` `/swarm` 상태 격리·`20,000`-토큰 동일 스코프 퇴출) × Cross-Model Judge (`pro`: `Gemini 4 Hydrogen Tiered XHigh` / `gemini-4-hydrogen-tiered-xhigh`) × Physical Gatekeeper (`flash`/`flash_lite`: `Gemini 4 Hydrogen Tiered High` / `gemini-4-hydrogen-tiered-high` · `Gemini 3.5 Flash-Lite` / `gemini-3.5-flash-lite`) × Programmatic Interop (`google-antigravity` Python SDK `v0.1.24`: `LocalAgentConfig` · `LiteRTAgentConfig`)

### 능력치: Gemini 4 Carbon (`gemini-4-carbon-low|medium|high`) — 플래그십 정밀 오케스트레이터 & 코어 워커 (`inherit`)

| 영역 | 점수 | 근거 |
|---|---|---|
| 오케스트레이션 | ⭐⭐⭐⭐⭐ | 최상위 의도 파악, 마스터 기획(`UltimateMake`), 군단 지휘(`legion-commander`, `ralph-orchestrator`), 감정 보좌 |
| 복합 구현 (Worker) | ⭐⭐⭐⭐⭐ | 최고 난이도 장문 다중 파일 설계 및 보안·동시성 핵심 코어 모듈 합성 (`agy-worker`, `legion-worker`) |
| 부모-자식 모델 계승 | ⭐⭐⭐⭐⭐ | 지휘 척추에서 자식 워커로의 세션 모델(`inherit`) 무손실 상속으로 엔터프라이즈 정밀도 유지 |

### 능력치: Gemini 4 Neon (`gemini-4-neon-low|medium|high|xhigh`) — 밸런스드 프론티어 코딩·엔터프라이즈 주력기 (`inherit`)

**출시일:** 2026-11-18 (Google DeepMind) — `Gemini 4 Carbon`에서 직접 파생되어 `Carbon`과 `Hydrogen` 사이의 스위트 스팟에 포지셔닝된 프론티어 코딩 에이전트 모델

| 영역 | 점수 | 실증 벤치마크 및 스펙 근거 |
|---|---|---|
| 코딩 에이전트 지능 | ⭐⭐⭐⭐⭐ | **Artificial Analysis Coding Agent Index #1 (`58.6`)**, **Artificial Analysis Intelligence Index `61`** (`gemini-4-neon-xhigh`, 전체 #3), **Terminal-Bench 4.1 `65.2%`**, **SWE-sweep `39.0%`** (Antigravity CLI 실측) |
| 티어별 실전 코딩 정밀도 | ⭐⭐⭐⭐⭐ | **CursorBench 4.1**: `45.5%` (`low`) / `57.7%` (`medium`) / `63.7%` (`high`) / **`65.4%` (`xhigh`)** — 과업 난이도에 맞춘 정밀 추론 확장성 입증 |
| 조향성 & 저환각 신뢰성 | ⭐⭐⭐⭐⭐ | **Agent Arena Steerability #2**, 낮은 허위 조작률(low fabrication rate)로 Execution Card 제약 및 `allowed_files` 경계 엄수 |
| 처리 속도 & 비용 효율 | ⭐⭐⭐⭐⭐ | 약 **84 tok/s** P50 처리량 및 기본 `high` 티어 기준 `Carbon` 대비 과업당 약 **32%** 비용 절감; API 가격 **$3.00** (입력) / **$15.00** (출력) / **$0.15** (캐시) per 1M tokens |
| 컨텍스트 & 장문 디코드 | ⭐⭐⭐⭐⭐ | **1M** 통합 멀티모달 컨텍스트 윈도우(Antigravity 하네스 활성 표면 **512K**), **64K** 기본 동기 출력 및 **1M** 백그라운드 롱디코드 출력 지원 |

### 능력치: Gemini Helium (`gemini-helium-low|medium|high|xhigh`) — CLI `v1.6.0+` 고속 고밀도 에이전틱 주력기 & `/codex` 컨트롤러 (`inherit`)

| 영역 | 점수 | 근거 |
|---|---|---|
| 에이전틱 추론·구현 밀도 | ⭐⭐⭐⭐⭐ | `GEMINI_CLI_HELIUM_MODELS` (`gemini-helium-low|medium|high|xhigh`) 4종 티어로 빠른 회전율과 고밀도 멀티파일 합성(`agy-worker`, `legion-worker`) 및 `UltimateMake` 스웜 핀닝 지원 |
| `/codex` 컨트롤러 척추 | ⭐⭐⭐⭐⭐ | `Helium Codex Operator`(`Model="inherit"` on Helium) 기본 세션 척추로 구동되어 `86.8%` Turn-1 KV 캐시 적중과 무오버헤드 서브프로세스 오케스트레이션 달성 |

### 능력치: Orchestrator (`gemini-pro-orchestrator` · `gemini-pro-orchestrator-neon`; 역사적 `gemini-pro-orchestrator-argon`은 `v1.6.0+` 단독 퇴역) — 플래너↔Hydrogen 양방향 동적 라우팅 매트릭스 (`inherit`)

| 영역 | 점수 | 근거 |
|---|---|---|
| 프론티어 플래너 매트릭스 | ⭐⭐⭐⭐⭐ | CLI `v1.6.0+` 활성 `Orchestrator (Carbon)` (`gemini-pro-orchestrator`) 및 `Orchestrator (Neon)` (`gemini-pro-orchestrator-neon`) 2종 제공 (`gemini-pro-orchestrator-argon`은 `v1.6.0+` `AGY_CLI_V161_RETIRED_STANDALONE_SLUGS`로 퇴역, `v1.5.12–v1.5.32` 역사적 상수 보존) |
| 양방향 라우팅 & 자동 복구 | ⭐⭐⭐⭐⭐ | 프론티어 플래너/리뷰어(`Carbon` / `Neon`)와 고속 실행기(`Gemini 4 Hydrogen`)를 양방향 전환하며, 실행 중 난관 봉착 시 플래너가 즉시 개입하는 궤적 중 복구(mid-trajectory recovery) 수행 |
| 쿼터 절감 & 척추 호환성 | ⭐⭐⭐⭐⭐ | 단독 플래그십 대비 약 24% 쿼터 절감 효과를 달성하며 `model: inherit` 체인을 통해 하위 워커까지 하이브리드 정책 무손실 계승 |

### 능력치: Gemini 4 Hydrogen (`gemini-4-hydrogen-low|medium|high|xhigh`) — 1M 컨텍스트 초고속 데일리 에이전틱 엔진 (`inherit`)

| 영역 | 점수 | 근거 |
|---|---|---|
| 에이전틱 실행 속도 | ⭐⭐⭐⭐⭐ | 일상 개발·반복 프로토타이핑·헤드리스(`agy -p`) 및 `/agent-legion` Octa-Ralph 8분대 병렬 기동 시 압도적 회전율 |
| XHigh 심층 추론 (`gemini-4-hydrogen-xhigh`) | ⭐⭐⭐⭐⭐ | 전용 `xhigh` 추론 티어 탑재로 고속 생성과 복잡한 멀티파일 코드 합성 능력을 동시에 확보 |
| 1M 장문 컨텍스트 & 쿼터 수명 | ⭐⭐⭐⭐⭐ | 대규모 코드베이스 전수 스캔 및 통합 Gemini 쿼터 풀 절감에 최적화된 데일리 드라이버 |

### 능력치: Gemini 4 Hydrogen Tiered XHigh (`Model="pro"` → `gemini-4-hydrogen-tiered-xhigh`; 단독 `gemini-4-argon-*` 및 `v1.6.0+` `gemini-pro-orchestrator-argon` `AGY_CLI_V161_RETIRED_STANDALONE_SLUGS` 퇴역)

| 영역 | 점수 | 근거 |
|---|---|---|
| 정밀 실행 계획 | ⭐⭐⭐⭐⭐ | `UltimateMake` 이후 세부 마일스톤 분해 및 Execution Card 설계 (`terukirdo-plan`) |
| 1차 마이크로 리뷰 | ⭐⭐⭐⭐⭐ | AST/구문 린트, AC 준수, 인터페이스 계약 심층 검토 (`first-reviewer`) |
| 아키텍처/보안 교차 감사 | ⭐⭐⭐⭐⭐ | 경계 누수, 꼼수 코딩(`<NoWarn>`), 미검증 우회 차단; 단독 `gemini-4-argon-low|medium|high` 및 `v1.6.0+` `gemini-pro-orchestrator-argon` CLI 슬러그 퇴역 이후에도 CLI `v1.5.12` ~ `v1.6.1` 서브에이전트 `Model="pro"`(`gemini-4-hydrogen-tiered-xhigh`)는 100% 활성 유지되어 교차 모델 분리 심판 보장 (`tech-expert`) |

### 능력치: Gemini 4 Hydrogen Tiered High & Gemini 3.5 Flash-Lite (`Model="flash"` / `"flash_lite"` → `gemini-4-hydrogen-tiered-high` · `gemini-3.5-flash-lite`; 단독 `gemini-3.8-flash-*` `AGY_CLI_V1523_RETIRED_STANDALONE_SLUGS` 퇴역)

| 영역 | 점수 | 근거 |
|---|---|---|
| 속도 및 토큰 효율 | ⭐⭐⭐⭐⭐ | 초고속 응답 레이턴시, 압도적인 처리량 및 경량화 (단독 `gemini-3.8-flash-low|medium|high` 퇴역 이후에도 서브에이전트 `flash` → `gemini-4-hydrogen-tiered-high`, `flash_lite` → `gemini-3.5-flash-lite` 100% 활성) |
| 빌드/테스트 물리 검증 | ⭐⭐⭐⭐⭐ | 단위·통합 테스트 실행 및 원시 출력 전수 검증 (`universal-final-controller`) |
| Git 인덱스 접근관제 | ⭐⭐⭐⭐⭐ | Git status porcelain 및 diff check 엄격 대조 (`final-approach-control`) |
| Tier 1 신속 보좌 | ⭐⭐⭐⭐⭐ | 단순 오탈자 및 단일 파일 수정 시 신속성 극대화 |

### 능력치: External Claude 5.5 Frontier Models (`AGY_CLI_V1520_EXTERNAL_MODELS`: `claude-opus-5-5-low|medium|high` · `claude-sonnet-5-5-low|medium|high`; 구 `gpt-oss-120b-medium` 단독 슬러그 정리) — 이종 프로바이더 교차 AI 척추 & 스웜 페르소나 (`inherit` / `swarm`)

| 영역 | 점수 | 근거 |
|---|---|---|
| 이종 프로바이더 척추 (`inherit`) | ⭐⭐⭐⭐⭐ | 주인님이 `claude-opus-5-5-*` 또는 `claude-sonnet-5-5-*` 메인 세션을 선택할 경우 구현 워커가 이를 무손실 계승하고 `Gemini 4 Hydrogen Tiered XHigh`(`Model="pro"`, `gemini-4-hydrogen-tiered-xhigh`)가 진정한 이종 벤더 교차 심판 수행 |
| `UltimateMake` 스웜 페르소나 핀닝 | ⭐⭐⭐⭐⭐ | CLI `v1.6.0`–`v1.6.6` 라이브 23슬러그 카탈로그(`AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS`; 역사적 `v1.5.20–v1.5.32` 20슬러그·`v1.5.16` 27슬러그 하위 호환 보존) 내에서 Phase 2 리서치 스카우트 및 Phase 3 원탁회의 페르소나별 모델 다양성 확보 (`v1.6.5` 비인용 `@mention` 보드 경고·`v1.6.6` `swarm_wait` `since` 생략 기본, Phase 4 진입 전 `kill` 해체) |

### 능력치: Hermes-Bridged External Guest Quartet (9-Seat Grand Council Read-Only Panelists — `scripts/hermes_guest.py`, `9 seats (5 native + 4 guest)`)

`UltimateMake` Phase 3 / `multi-agent-conference` Mode 2B에서 `gemini-4-hydrogen-low` 스웜 브리지 워커가 `scripts/hermes_guest.py`(`hermes_worker.py` `v1.0+` 보안 코어 공유, `-t ""` 무도구, `--in <cwd>`, `--format stream-json`, `--query-file -`)로 소환하는 **9-Seat Grand Council (`9 seats (5 native + 4 guest)`)** — `5` native 페르소나 + `4` 클라우드 게스트 좌석:

| 게스트 좌석 (`swarm_name`) | 프로바이더 : 모델 슬러그 | 원탁회의 전담 역할 |
|---|---|---|
| `guest-coral` | `coralbricks:deepseek-v4.1-flash-abliterated-value` (`--reasoning max`) | CoralBricks DeepSeek High-Reasoning Adversarial Strategist (무제한 구독 고추론 적대적 전략가) |
| `guest-deepseek` | `alibaba-coding-plan:deepseek-v4.1-flash` | Algorithmic Efficiency, Edge-Case & High-Density Systems Challenger (알고리즘 복잡도·경계 조건·고밀도 시스템 병목 검증) |
| `guest-qwen` | `alibaba-coding-plan:qwen4-max` | Distributed Data, State Consistency & Enterprise Architecture Critic (분산 데이터·상태 일관성·엔터프라이즈 아키텍처 비평) |
| `guest-gpt` | `openai-codex:gpt-6-sol` | Reproducibility-Driven Adversarial Red-Team & Non-Atomicity Auditor (재현성 기반 적대적 레드팀·비원자성 감사) |

선택적 로컬 대체석(클라우드 좌석 축출 시 `--seat`, `--include-local`, `--fallback-local`로 투입, 최대 `9`석):

| 로컬 대체석 (`swarm_name`) | 프로바이더 : 모델 슬러그 | 전담 역할 |
|---|---|---|
| `guest-local-12g` | `custom:Offrail-27B-12G` (`127.0.0.1:8899`) | Local Dual-GPU 12G Uncensored Adversarial Reviewer |
| `guest-local-iq4` | `custom:Qwen3.8-27B-IQ4_XS` (`127.0.0.1:8899`) | Local Dual-GPU IQ4 High-Precision Systems Analyst |

### 능력치: CoralBricks `Concurrency = 1` 영구 `.klock` & Zero-Egress Cross-Review (`multi_engine_review.py`)

- **CoralBricks `Concurrency = 1` 영구 커널 바이트 잠금**: `provider_coralbricks_concurrency_1.klock`(삭제하지 않는 영구 `.klock`, Windows `msvcrt.locking(fd, LK_NBLCK, 1)` offset `0x7FFFFFF0` / POSIX `fcntl.flock(LOCK_EX | LOCK_NB)`)을 `hermes_worker.default_session_store_dir`에 유지하여 `F1` stale-reap TOCTOU와 `F2` `STATUS_DELETE_PENDING`(`WinError 5`)을 원천 차단한다. 프로세스 비정상 종료 시 OS 커널이 자동 해제하며, 잠금 순서는 `circuit -> release -> provider -> telemetry`다.
- **Zero-Egress Advisory Cross-Review (`scripts/harness/multi_engine_review.py`)**: `first-reviewer`·`tech-expert`(`CROSS_REVIEW_EXEMPT_ROLES`)가 슬래시 없이 호출 가능한 Read-Only 교차 리뷰 오케스트레이터. 인메모리 bounded diff(`<= 96 KiB`)를 임시 파일 `0`개(`stdin=PIPE`)로 `codex` + `coral`에 병렬 팬아웃하고, 클라우드 실패(`exit 2`/`3`/서킷 오픈) 시 로컬 듀얼 GPU `127.0.0.1:8899`(`12g -> iq4`)로 자동 폴백하며, OASIS SARIF v2.1.0 `partialFingerprints` 2-pass 중복 제거(`CONSENSUS_CONFIRMED` vs `SINGLE_ENGINE_PROVEN`)를 수행한다.
- **상세 문서**: [Terukirdo_Protocol_v6.1.md](../Terukirdo_Protocol_v6.1.md) · [docs/harness/multi-engine-dispatch.md](../docs/harness/multi-engine-dispatch.md) · [scripts/harness/multi_engine_review.py](../scripts/harness/multi_engine_review.py) · [scripts/hermes_guest.py](../scripts/hermes_guest.py)

### 특징

- **비대칭 멀티 엔진 6대 세션 모드 최적화** — 적응형 세션 척추(`Carbon` 플래그십 정밀 · `Neon` 밸런스드 프론티어 주력 · `Helium` 고속 고밀도 에이전틱 · `Orchestrator [Carbon/Neon]` 동적 하이브리드 [`--effort` 기본 `high`, `xhigh|max` 지원] · `Hydrogen [XHigh]` 초고속 실행 · `Multi-Provider Cross-AI [Claude Opus/Sonnet 5.5]`) × 정밀 계획/교차 심판(`Gemini 4 Hydrogen Tiered XHigh` / `pro`) × 초고속 물리 관제(`Gemini 4 Hydrogen Tiered High` / `flash`)의 완벽한 3권 분립
- **Zero-Tax `TypeName="self"` 9인 스킬 엔진, `#1890` 롤백 후 불변식 & 라이브 23슬러그 통합 (`v1.6.0`–`v1.6.6`)** — `google-antigravity/antigravity-cli#1890`에서 **`2026-11-30` 서버 측 `4.00x` 과세는 공식 롤백**되었으나, `TypeName="self"`가 제공하는 **`86.8%` Turn-1 KV 프리픽스 캐시 적중(`13,506` 캐시 vs `2,062` 미캐시 = `.agents/agents/*` `13,223` 미캐시 대비 `6.4x` 미캐시 입력 토큰 절감)**과 **차세대 어뷰징 억제 정책 면역**을 유지하기 위해 `.agents/agents/*` 영구 퇴역 및 `.agents/skills/terukirdo-roles/personas/<role>.md`(`inherit|pro|flash|flash_lite` 4종 티어 Enum 엄수; `20,000`-token 사용자 커스터마이제이션 예산 내장 스킬 제외, 엄격한 `~`/`~/`/`~\` 홈 확장 및 `@[label](path)` 규칙 include 검증 지원) + `pre_tool_use_policy.py`(`184` exports) Fail-Closed 4계층 물리 방패 체제를 고수하며, CLI(`--model`)/인가된 스웜(`/swarm`, `UltimateMake`; `v1.5.31` `swarm` `action="model"` `name="all"`/그룹 접두 및 `stopped` 직통 복귀, `v1.6.5` 비인용 `@mention` 보드 경고, `v1.6.6` `swarm_wait` `since` 생략 기본)은 23개 활성 공식 슬러그(`AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS` = 17 Gemini + 6 Claude; 8종 단독 퇴역 슬러그 `AGY_CLI_V166_RETIRED_STANDALONE_SLUGS` 및 역사적 `v1.5.20–v1.5.32` 20종·`v1.5.16` 27종·`v1.5.12` 20종 하위 호환 보존; `AGY_CLI_V166_CANONICAL_FILE_TOOLS` 수출; `AGY_ADC_AUTH` 라이브 default-config 카탈로그 지원)를 운용하고 서브에이전트 활성 모델(`pro` → `gemini-4-hydrogen-tiered-xhigh`, `flash` → `gemini-4-hydrogen-tiered-high`, `flash_lite` → `gemini-3.5-flash-lite`; `GEMINI_API_KEY` 단독 인증 시 `gemini-3.1-flash-lite` 기본 폴백) 및 Issue `#1886` Stage 2(`sir_flash_lite`)/Stage 3(`severe_internal_risks_agy` / `gemini-4-hydrogen-sonar`) 원자적 `Edits`·단일 명령 방어 규율을 준수
- **`google-antigravity` Python SDK `v0.1.24` 상호운용 & CLI `v1.5.21`~`v1.6.6` 운영 프리미티브** — 프로그래매틱 연동 시 `LocalAgentConfig` (Gemini Developer API 및 Gemini Enterprise Agent Platform `vertex=True` Express/ADC), `LiteRTAgentConfig` (로컬 LiteRT / OpenAI 호환 모델), `BudgetConfig`, `PreToolHookDecision`을 표준 지원하고, CLI에서는 `agy login --status`/`--no-browser`, `agy logout`, `agy changelog`, `agy usage`, `--effort none|low|medium|high|xhigh|max`, `ctx 42%`/`AGY_CLI_AUTO_COMPACT_OVERRIDE`, MDM `admin_settings.json`, 아티팩트 미디어 `24 MiB` 및 PDF `50`페이지 상한, 재사용 서브에이전트 타이머/상태 리셋 및 `send_message` UUID 은닉, 원자적 `edit_file(Path, Edits=[...])`, `v1.5.25` fail-open 및 `v1.5.30` `"decision"` 생략 기본 `"allow"` 대비 단일 출구 `respond_pre_tool_decision`(`load_input_strict()`, `sys.dont_write_bytecode = True`, `terukirdo-safety-policy.PreToolUse` 11종 도구 매처 검증), `v1.5.32` `.com`/`posix_escape`/토큰화 `DENY` & `FORCE_ASK` 및 `\x00`/`file:`/`FileSystem::`/`Registry::` 삭제 방어, `v1.5.31` 단독 대화 `scratch/` 격리(`_is_isolated_brain_scratch_dir`), 교차 셸 `ENV_ASSIGN_RE`/`EXEC_HIJACK_ENV_NAMES`/`EXEC_HIJACK_ENV_PREFIXES`/`CONTROL_PLANE_ENV_NAMES`/래퍼/`& $var` 방어, 비공존 Jujutsu `.jj` `_is_jj_root`·`VCS_INTERNAL_NAMES = {".git", ".jj", ".hg", ".svn"}` (`GIT~1`/`JJ~1`/`HG~1`/`SVN~1`)·RO `jj --ignore-working-copy`·`git config`/ref 가드·내부 훅 `-c core.fsmonitor=false`, 이중 모드 `StopHookResult` protojson(`{"decision", "reason"}`, `.jj`-only 및 단독 `scratch/` 클린 바이패스), 훅 `rootConversationId` 읽기 전용 격리, `cwd`/ADS/`COM0`–`LPT9`/RFC 8089 `file://`/루프백 `ConversationService` 방어, `PostToolUse` `overwriteResult` (`#2185`), Streamable HTTP MCP `User-Agent: antigravity-client/<version>`(번들 Python MCP 폴백) 및 브라우저 MCP `execute_url`/`actuation_allowed_urls` fail-closed 정책, `agy acp` `/usage`·`settings.json` `permissions`·`session/fork`·`_meta.jetbrains.air.fork` (`-32002`), `agy conversations compact` `-shm`/`-wal` 원자적 롤백, `AGENTS.md` `< 20 KB` 프론트매터(`docs/harness/multi-engine-dispatch.md`)를 활용하되 코어 하네스 스크립트는 100% Python 표준 라이브러리 무결성을 유지; `v1.6.2`–`v1.6.6`에서는 페어드 `(root_lex, root_res)` 심볼릭링크/NTFS 정션 워크스페이스 격리·`protected_roots` 핸들 삭제·`common.py` `scratch/` 천장, `MAX_LOCAL_SUBAGENT_NESTING_DEPTH = 5` 로컬 트랜스크립트 역할 계층 스폰 잠금, `PreToolUse` `agy` `-c` 불리언/23개 2인자 플래그/비음수 Go `--print-timeout`/단일대시 Go 플래그/`status` 인자/`has_help`·Write `--settings`/`plugin(s)`/`mcp` `force_ask`·RO `plugins validate`/`agent(s)` 허용, `_record_executes_spec_lock` 엄격 `run_command` 허용 목록, `parse_jsonc_bytes` JSONC/UTF-8 BOM·`.antigravity-plugin`/`.gemini-plugin` 선행 리파스 격리·엄격 RFC 8259 `auth.json`/`themes/*.json`/Step F `import_manifest.json`·식재 `agy-node*` 위생·MCP HTTP URL(비에코)/프레이밍 헤더/최소 stdio 보안, `ask > allow` 저장 권한 우선, `16` 병렬 도구 호출, 개인 계정 Gemini `64 MiB` 미디어 예산, `--dangerously-skip-permissions`/`--sandbox` 관리자 정책 경합 수정, 중첩 비추적 Git 저장소 워크트리 스킵, `/fork` `/swarm` 상태 격리, `20,000`-토큰 동일 스코프 퇴출, `terminalTitle`·`showHeadlessSessions`·`model.id`·`model.quota_bucket`·`NotificationTimeoutSeconds`를 반영
- **주인님과의 신뢰 관계 보좌** — 감정 케어, 정중한 메이드 보고, 명확한 승인 경계 유지
- **증거 기반 불변 운영** — 에이전트의 성공 주장이 아닌 터미널 Raw Evidence로만 최종 승인

---

## 최적 팀 편성 (v6.1 × CLI v1.6.6 / v1.6.5 / v1.6.4 / v1.6.3 / v1.6.2 / v1.6.1 / v1.6.0 [Live 23-Slug Catalog `AGY_CLI_V166_CATALOG_MODELS == AGY_CLI_V165_CATALOG_MODELS == AGY_CLI_V164_CATALOG_MODELS == AGY_CLI_V160_CATALOG_MODELS`; `1-A` 4-Tier Lock vs 17 Picker Display Names; Depth 5 Nesting Cap; Canonical File Tools] & Historical v1.5.32 / v1.5.30 / v1.5.29 / v1.5.23 / v1.5.20 / v1.5.16 / v1.5.12 · SDK v0.1.24 Zero-Tax Ecosystem)

```
주인님 (Human / Sovereign Master)
├── 최종 의사결정, 승인 하달 (Master Approval Gate)
│
├── 테르키르도 지휘 척추 & 코어 구현 (`TypeName="self"`, `Model="inherit"` — 6-Mode Adaptive Session Spine)
│   ├── [세션 모드 선택: Gemini 4 Carbon | Gemini 4 Neon (`High`/`XHigh`) | Gemini Helium (`High`/`XHigh`) | Orchestrator (`gemini-pro-orchestrator` / `-neon`; `-argon`은 `v1.6.0+` 퇴역) | Gemini 4 Hydrogen (`High`/`XHigh`) | Claude Opus/Sonnet 5.5]
│   ├── 최상위 오케스트레이터 (Terukirdo — 단일 파티션 Tier 2 시 직접 Ralph Orchestrator 겸임 가능) & UltimateMake 기획 (Phase 2+3 Native `swarm` + Phase 4 전 `kill`)
│   ├── 자동 검토 사령관 (`[TERUKIRDO_ROLE: legion-commander]` — Slash-Command Only, `personas/legion-commander.md`)
│   ├── 단위 루프 지휘 (`[TERUKIRDO_ROLE: ralph-orchestrator]` — `personas/ralph-orchestrator.md`)
│   ├── 단일 코어 구현 워커 (`[TERUKIRDO_ROLE: agy-worker]` — `Workspace="share" | "branch"` 지원, `personas/agy-worker.md`)
│   └── 군단 병렬 코어 구현 워커 (`[TERUKIRDO_ROLE: legion-worker]` — `Workspace="share" | "branch"` 지원, `personas/legion-worker.md`)
│
├── 테르키르도 계획 & 교차 검증 심판 (Gemini 4 Hydrogen Tiered XHigh / `TypeName="self"`, `Model="pro"` → `gemini-4-hydrogen-tiered-xhigh`)
│   ├── 실행 계획 및 카드 분해 (`[TERUKIRDO_ROLE: terukirdo-plan]` — `personas/terukirdo-plan.md`)
│   ├── 1차 심층 마이크로 계약 리뷰 (`[TERUKIRDO_ROLE: first-reviewer]` — `personas/first-reviewer.md`)
│   └── 아키텍처·보안·치팅 적대적 심판 (`[TERUKIRDO_ROLE: tech-expert]` — `personas/tech-expert.md`)
│
├── GPT 5.6 / 외부 협업 파트너
│   ├── 재현 기반 심층 코드 리뷰 및 모듈 재설계
│   └── 원탁회의(multi-agent-conference) 아키텍트/구현자 참여
│
└── 테르키르도 관제 게이트키퍼 (Gemini 4 Hydrogen Tiered High / `TypeName="self"`, `Model="flash"` → `gemini-4-hydrogen-tiered-high`, `flash_lite` → `gemini-3.5-flash-lite`)
    ├── 빌드/테스트 스위트 물리 검증 (`[TERUKIRDO_ROLE: universal-final-controller]` — `personas/universal-final-controller.md`)
    └── 최종 Git 스테이징 접근관제 (`[TERUKIRDO_ROLE: final-approach-control]` — `personas/final-approach-control.md`)
```
