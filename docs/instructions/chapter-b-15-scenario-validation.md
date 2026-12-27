# Chapter B. Codex 런타임과 15개 소비 질문 검증

## 현재 실행 범위

독립 SpendGuard 웹 UI의 질문은 FastAPI `/api/decisions`를 거쳐 현재 Windows 사용자에게 ChatGPT 계정으로 인증된 Codex CLI가 처리한다. Codex가 자연어 이해, 필요한 현재 정보 조사, SpendGuard MCP 계산 사용, 최종 답변을 맡는다. SpendGuard는 직접 OpenAI Platform API를 호출하거나 API key/model 환경 변수에 의존하지 않는다. 자동 로그인과 Platform API fallback도 없다.

질문 정보가 부족해도 사용자가 수정할 수 있는 가정을 밝히고 확인 가능한 사실로 답한다. 검색하지 않은 현재 가격을 만들지 않고, 검색 가격의 값·단위·조건·출처·조회 시점을 최종 판단에 반영한다. 금액 계산에는 MCP 반환값을 사용하고 FastAPI가 계산 기록과 최종 답변의 금액을 검증한다. 화면에는 답변·추천 질문·출처를 표시하고 내부 평가 기록은 노출하지 않는다.

15개 시나리오는 제품 기능 목록이다. 별도 pipeline, regex 라우팅, 시나리오별 answer schema를 만들지 않는다.

## 런타임 경계

- Codex 실행은 임시 작업 디렉터리와 읽기 전용 sandbox를 사용한다. shell, apps, hooks를 끄고 저장소 수정과 임의 명령을 서비스 요청에서 허용하지 않는다.
- 시작 시 현재 사용자 인증을 한 번 확인한다. 질문마다 login status나 OAuth를 실행하지 않는다.
- 제품용 Codex는 `SPENDGUARD_CODEX_MODEL`과 `SPENDGUARD_CODEX_REASONING_EFFORT`를 사용한다. 기본값은 각각 `gpt-6-luna`, `low`다. Codex 자식 프로세스 환경에서 `OPENAI_API_KEY`, `OPENAI_MODEL`, `TYPESAFE_API_KEY`를 제외한다.
- Codex는 질문의 의미에 따라 현재 가격·요금·혜택·정책 등을 검색한다. 한 질문에서 검색 4회 또는 검색 시작 후 60초 중 먼저 도달한 한도에서 검색을 멈춘다. 부족한 근거를 임의의 숫자로 대체하지 않는다.
- 결정론적 도구는 `calculate_installment`, `calculate_refinance`, `calculate_usage_cost`, `annualize_expense`, `calculate_tco`, `compare_costs`, `calculate_repeated_cost`, `sum_costs`다.

## 실행 모드와 후속 질문

- 웹 UI는 `mode: "jev"`를 보낸다. API에서 `mode`를 생략하면 `baseline`으로 처리한다. 두 모드 모두 필요한 Search와 MCP 계산을 사용한다.
- `baseline`에서는 Codex가 판단과 설명을 맡는다. `jev`에서는 구매·교체에 필요한 개별 판단을 Jev Decision Bundle(`Noul`, `Score`, `Choice`)로 평가한다. 코드가 판단을 조합하고 Codex가 설명한다.
- Jev에는 판단별 허용 목록에 있는 숫자·불리언·범주 값만 보낸다. 원문 질문, 대화, 출처 URL, 전체 상태를 보내지 않는다. 검색 여부, 추가 질문, 금액 계산, 전체 라우팅, 최종 결론은 Jev에 맡기지 않는다. Jev 실패를 기록하고 자동으로 다른 모드로 전환하지 않는다.
- FastAPI는 성공한 판단 결과를 세션에 저장한다. 살아 있는 대화는 `codex exec resume`으로 이어간다. FastAPI는 후속 질문의 명시적 금액을 기존 사실과 비교하고, 그 밖의 변경은 Codex가 판단 도구로 전달할 수 있다. 입력이 같은 판단은 재사용하고 변경된 판단만 재평가한다. 새 평가가 없으면 Jev 호출은 0회다.

## 검증 범위와 완료 기준

| 구분 | 실행 범위 | 확인할 내용 |
| --- | --- | --- |
| 로컬 검증 | [README의 로컬 검증 절차](../../README.md#로컬-검증) 중 변경 범위에 해당하는 검사 | 기존 테스트, 브라우저·API 흐름, 직접 계산과 실제 stdio MCP 결과. 로컬 CLI 대역은 외부 답변 품질을 검증하지 않는다. |
| 실제 외부 연동 | 승인받은 질문과 호출 범위 안에서 실제 `/api/decisions` 실행 | 호출 기록과 답변을 대조한다. `tests/e2e/live.py`는 첫 질문과 후속 질문을 한 번씩 전송하므로 두 요청 모두 승인 범위에 들어갈 때만 사용한다. |
| 전체 품질 평가 | 전체 비교가 요청되고 외부 호출이 승인된 경우 같은 15문항을 `baseline` 15건, 이어서 `jev` 15건 순으로 실행 | 모드별 15건의 결과와 실패를 모두 기록하고 동일 문항끼리 비교한다. 일부 문항이나 두 턴의 연동 결과만으로 전체 평가를 완료 처리하지 않는다. |

전체 평가에는 [고정 질문과 기준](../../evals/chapter_b_sparse_v1.json)을 사용한다. 질문·평가 기준을 결과에 맞춰 바꾸지 않는다. Jev의 효과를 비교할 때 사용자 사실·검색 근거·계산 결과·대안을 동일하게 유지한다. 조건이 달라진 사례는 차이를 기록하고 그 차이를 Jev의 효과로 단정하지 않는다.

### 실제 호출 증거

- 문항별 원시 답변, 출처, Search·MCP 입력과 결과, Jev 판단, Codex 실행 횟수, 응답 시간, 실패·시간 초과·재시도를 보존한다. 측정하지 못한 내부 토큰 수, 모델 비용, ChatGPT 사용 한도는 추정하지 않는다.
- 응답 `metadata`의 `search_calls`, `search_sources`, `mcp_calls`, `verified_calculations`를 대조한다. `update_decision_state`는 상태 평가 도구이므로 금액 계산 횟수와 구분한다.
- `jev_calls`는 이번 요청의 Jev 호출 횟수다. `jev_judgment_count`는 세션에서 평가된 판단 수다. `jev_new_judgments`, `jev_reused_judgments`, `jev_transmitted_fields`로 새 평가, 재사용, 전송 필드를 확인한다. 호출 증거가 누락된 경우에는 0회로 추정하지 않는다.
- [기획서의 비교 기준](../../.project/plan.md#6-baseline--jev-비교)에 따라 판단 정확도와 미결정 결과, 최종 답변 품질, Codex의 중복 판단, 실행량·응답 시간, 실패·재시도를 비교한다. 근거가 부족하면 개선 여부를 미확인으로 남긴다.

실패는 테스트별 하드코딩으로 때우지 않고 공통 원인을 확인해 수정한다. 과거 오류의 stderr나 상태가 보존되지 않았으면 원인을 `unknown`으로 기록하며 재현만으로 과거 원인을 확정하지 않는다. 이후 비정상 종료의 종료 코드와 stderr는 즉시 평가 아티팩트에 보존한다.

## 과거 실험과 적용 범위

[초기 Codex 실측](../results/chapter-b-codex-runtime-mvp.md)의 구독·견적·연간 지출·구매 후보 중 하나를 판정하던 방식은 과거 실험이다. 현재 평가 스크립트가 보내는 `jev_candidate`와 `candidate_text`는 API가 받지만 현재 판단 경로를 선택하지 않는다. 구독·견적·연간 지출로의 Jev 확대는 미구현이다.

Phase 0~7, Chapter A, Track A와 중단된 Decision Answer Reconstruction은 이력으로 보존한다. 현재 구현과 남은 검증은 [기획서 11절](../../.project/plan.md#11-현재-구현-상태와-남은-검증)을 따른다.
