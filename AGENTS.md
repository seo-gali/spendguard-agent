# AGENTS.md

> SpendGuard 저장소 공통 작업 규칙

## Priority

전역 작업 지침을 공통으로 적용한다. 프로젝트 요구사항은 다음 순서로 판단한다.

1. 사용자의 현재 명시적 지시
2. `.project/plan.md`
3. 현재 작업에 해당하는 유효한 `docs/instructions/` 문서
4. `AGENTS.md`
5. `README.md`

Codex 런타임과 15개 질문 평가는 [Chapter B](docs/instructions/chapter-b-15-scenario-validation.md)를 따른다.
Phase 0~7, Chapter A, Track A, 중단된 설계는 사용자가 해당 이력을 요청한 경우에만 참조한다.
현재 동작은 구현과 실행 결과로 확인한다. `DESIGN.md`는 UI 기준으로만 사용한다.

## Runtime

- 현재 런타임은 `SpendGuard Web → FastAPI → Codex → Search / MCP / optional Jev` 구조를 따른다.
- OpenAI Platform API, `OPENAI_API_KEY`, `OPENAI_MODEL`을 현재 런타임에서 사용하지 않는다.
- 기존 Codex 인증을 재사용하며 실행 중 로그인·OAuth·브라우저 인증을 시작하지 않는다.
- 웹은 `jev`를 요청하고 API에서 `mode`를 생략하면 `baseline`을 적용한다.
- Jev에는 구매·교체 판단별로 허용된 최소 사실만 전달한다. 후속 질문에서는 입력이 바뀐 판단만 재평가한다.
- 결정적인 계산은 MCP 또는 코드로 처리한다.

## Work

- 사용자가 기획 변경을 명시한 경우에만 `.project/plan.md`를 수정한다.
- 테스트 케이스별 regex, if, 하드코딩으로 문제를 우회하지 않는다.
- 공통 원인은 공통 실행 경로에서 수정한다.
- 외부 사실·가격·출처·실행 결과를 만들지 않는다.
- 사용자 사실과 시스템 가정을 구분한다.
- 불완전한 입력도 합리적인 가정으로 답할 수 있으면 중단하지 않는다.
- 불필요한 추상화와 범용 framework를 추가하지 않는다.

## Verification

- 변경 범위와 해당 단계의 필수 검증을 수행한다. 실패 원인을 수정한 뒤 재검증한다.
- 로컬 E2E, 실제 외부 연동, 전체 품질 평가를 구분한다. 로컬 대역의 결과로 외부 답변 품질을 판단하지 않는다.
- 외부 호출은 승인 범위 안에서만 실행한다. Search·MCP·Jev의 실제 호출은 실행 기록으로 확인한다. `jev` 모드와 Jev 호출 횟수를 구분한다.
- 평가 기준을 결과에 맞춰 바꾸지 않는다. 실행하지 못한 필수 항목은 미확인 사유를 남기고 해당 단계의 완료를 선언하지 않는다.

## Documentation

- 계획, 작업 지침, 실제 결과를 구분한다.
- 현재 동작이 바뀌면 `README.md`를 갱신하고 실제 검증 결과는 `docs/results/`에 기록한다.
- 과거 OpenAI Agents / Responses 결과는 당시 구현의 이력으로 보존한다.

## Git

- 기능 단위로 작업을 완료하고 검증한 뒤 커밋한다.
- 서로 다른 기능을 하나의 커밋에 섞지 않는다.
- 커밋 메시지는 변경 기능을 명확하게 표현한다.
- 사용자의 명시적 지시 없이 push하지 않는다.
