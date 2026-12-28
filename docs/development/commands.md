# Commands

## Purpose

이 문서는 앱 개발 중 반복 실행하는 명령을 기록한다.

## Read When

- dependency 설치, 분석, 테스트, 포맷, 빌드 명령을 실행할 때
- 프로젝트 코드 생성(code generation) 명령이 필요할 때 (예: build_runner, prisma generate 등)
- asset 변경 후 필요한 명령을 고를 때
- harness 또는 skill verification script를 실행할 때

## Update Policy

Antigravity/AGY는 사용자 요청이 있거나, 실제 프로젝트 명령이 코드/설정/script에서 확인되었고 사용자 승인을 받은 경우에만 이 문서를 수정한다.
확인되지 않은 flavor, target, signing, deploy 명령은 추측으로 기록하지 않는다.

## Related Docs

| Topic | Source |
| --- | --- |
| Terukirdo Protocol v6.1 | [Terukirdo_Protocol_v6.1.md](../../Terukirdo_Protocol_v6.1.md) |
| Development conventions | `docs/development/conventions.md` |
| Test strategy | `docs/development/testing.md` |
| Setup requirements | `docs/development/setup.md` |
| Release commands and readiness | `docs/operations/release-checklist.md` |
| Verification gates | `docs/harness/quality-gates.md` |
| Multi-engine dispatch & CLI history | [docs/harness/multi-engine-dispatch.md](../harness/multi-engine-dispatch.md) |

## Baseline Commands

```bash
# Project dependency install command (예: flutter pub get, npm install, dotnet restore)
# Project analyze command (예: flutter analyze, npm run lint, dotnet format)
# Project test command (예: flutter test, npm test, dotnet test)
```

## Focused Verification

가장 작은 유효 검증부터 실행한다.

```bash
# Project test command for specific file (예: flutter test test/path/to_test.dart, npm test path/to/test.js)
# Project test command for specific name (예: flutter test --name "test name", npm test -t "test name")
```

## Formatting

```bash
# Project format command (예: dart format ., prettier --write .)
```

## Code Generation

프로젝트가 code generation을 사용하면 실제 명령을 기록한다. 기본 명령은 다음과 같다.

```bash
# Project-specific code generation command
# (예: dart run build_runner build, npm run codegen 등)
```

Run code generation when:

- 상태 관리 코드(예: Riverpod provider, Redux slice 등)를 추가/삭제/이름 변경할 때
- 생성된 코드(generated code)의 선언에 영향을 주는 source를 바꿀 때
- 코드 생성과 관련된 지시어(예: part '*.g.dart';)를 추가하거나 변경할 때
- 생성된 파일이 없거나 stale/conflicting 상태일 때
- analyze/build가 generated code mismatch를 보고할 때

Usually do not run code generation when:

- 기존 상태를 소비하는 UI 코드만 바뀔 때
- 내부 로직(메서드 본문 등)만 바뀌고 선언부가 그대로일 때
- 테스트나 문서만 바뀔 때

생성된 파일(예: *.g.dart, *.generated.ts 등)은 직접 수정하지 않는다. Project-specific command가 확인되면 이 section에 추가하고 그 명령을 우선한다.

## Build

앱별 build, flavor, signing 명령은 확인된 뒤에만 기록한다. Release나 deploy 목적의 명령은 `docs/operations/release-checklist.md`와 `docs/harness/quality-gates.md`도 함께 확인한다.

```bash
# Project-specific build commands go here.
```

## Asset Changes

Asset을 추가, 삭제, 이동하거나 프로젝트 설정 파일의 asset entry를 바꾸면 다음을 고려한다.

```bash
# Project dependency install command (예: flutter pub get, npm install)
# Project analyze command (예: flutter analyze, npm run lint)
```

관련 화면이 있으면 UI 컴포넌트 test, screenshot, manual visual verification 중 가능한 검증을 함께 고려한다.

## Harness Verification

Terukirdo Protocol v6.1 하네스 계약 검증 명령(`python -B`로 `__pycache__`/`.pyc` 생성을 차단).

```bash
python -B -X utf8 scripts/harness/validate_harness.py --strict
python -B -X utf8 scripts/harness/run_harness_tests.py --json
python -B -X utf8 scripts/harness/multi_engine_review.py review --uncommitted --json
python -B -X utf8 scripts/harness/multi_engine_review.py status --json
python -B -X utf8 scripts/hermes_guest.py --preflight --json
```

- `validate_harness.py --strict`: Dual-Kernel 4-Module Facade(`scripts/harness/validators/*`) 정적 계약, 9종 페르소나, 23슬러그 카탈로그, `AGENTS.md`/`safety.md` 예산, 엄격 RFC 8259 JSON 검증.
- `run_harness_tests.py --json`: 12개 도메인 계약 스위트(`tests/harness/`) 병렬 실행(`< 60s` 하드 캡, Phase 2 단독 레이턴시 레인 포함).
- `multi_engine_review.py review --uncommitted --json`: `codex` + `coral` 병렬 제로-이그레스 교차 리뷰(인메모리 `<= 96 KiB` diff, `stdin=PIPE`, SARIF v2.1.0 중복 제거, 클라우드 실패 시 `127.0.0.1:8899` `12g -> iq4` 폴백).
- `multi_engine_review.py status --json`: 3-State 서킷 브레이커(`multi_engine_telemetry.py`) 상태 조회(Read-Only).
- `hermes_guest.py --preflight --json`: 9-Seat(`5` native + `4` guest: `coral`, `deepseek`, `qwen`, `gpt` + 선택적 `local-12g`/`local-iq4`) 게스트 좌석 사전 점검.

스킬별 검증 스크립트:

```bash
.agents/skills/implement-feature/scripts/verify.ps1
.agents/skills/verify-change/scripts/verify.ps1
.agents/skills/design-ui/scripts/verify.ps1
.agents/skills/prepare-release/scripts/verify.ps1
```

## Diagnostics

진단 명령은 원인 파악에 필요한 경우에만 실행한다.

```bash
# Project environment check command (예: flutter doctor, npm doctor)
# Project device list command (예: flutter devices, adb devices)
# Project dependency check command (예: flutter pub outdated, npm outdated)
```

## Command Rules

- 가장 좁고 빠른 명령부터 실행한다.
- 실패한 명령은 command, failure summary, next step을 함께 보고한다.
- deploy, delete, reset, migration, signing, production config 명령은 명시적 확인 없이 실행하지 않는다.
- 앱별 flavor, target, env file을 추측해서 명령에 넣지 않는다.
