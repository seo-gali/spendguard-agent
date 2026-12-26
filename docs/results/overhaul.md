# SpendGuard 전면 정비 검증

## 변경 전 기준선

기준 커밋은 `045a9e2`다. 브라우저에서 확인할 흐름과 API 검증 범위를 구현 전에 다음과 같이 정했다.

| 영역 | 사용자 흐름 |
| --- | --- |
| 시작 | 직접 입력, 입력 높이 조절, 5개 분류와 15개 질문 양식, 빈칸 선택과 Tab 이동, 작성 중인 질문 보호와 교체 |
| 분석 | 첫 질문 전송, 진행 단계와 경과 시간, 중복 전송 방지, 중단, 네트워크 오류와 사용 한도 후 재시도 |
| 결과 | 첫 질문, 본문 강조와 표, 링크와 출처, 검색·계산 횟수, 제안 선택, 후속 답변 누적, 새 질문 |
| 기록 | 성공만 브라우저에 최대 30건 보관, 새로고침과 상세 주소, 첫 답변과 마지막 후속 답변, 현재 대화 복귀, 저장된 내용으로 새 대화, 개별·전체 삭제 |
| 서버 | baseline과 Jev 요청, 대화 재개, 진행 조회, 취소와 한도 전달, 계산 결과 검증, 금액 보정, 8종 직접 계산과 stdio MCP |
| 경계 | 동일 대화·요청 동시 제출, 대량 요청, 지연과 종료, 잘못된 값, 저장소 오류, 작은 화면과 키보드 |

수정 전 `uv build --out-dir tmp/overhaul/before-dist`는 성공했다. `uv run pytest -q`는 uv 실행 파일 경로 해석 오류로 시작하지 못했다. `uv run python -m pytest -q`로 기존 40개가 통과했다. FastMCP의 정규식 변환 경고 1건이 있었다.

제품 수정 전 작성한 `uv run --with playwright python tests/e2e/workspace.py tmp/overhaul/before.json`은 37항목 중 27개 통과, 10개 실패로 종료했다(종료 코드 1). 동시 제출과 과부하 방어는 새로 정한 안정성 목표다. 잘못된 CLI 이벤트와 큰 금액, 동일 대화와 요청 ID 동시 제출, 분석 대기열 제한, 양식 Tab, 출처, 320·390px 표, 긴 후속 문맥이 실패했다.

브라우저와 API는 실제 로컬 서버에 연결했다. 외부 Codex는 별도 프로세스에서 JSONL을 읽고 쓰는 로컬 대역으로 교체했다. 직접 계산 100개씩 10회는 16.915초에 1,000건 모두 200, 분석 48개 동시 요청은 6.901초에 전부 대기 후 200이었다. 8개 계산은 각각 실제 stdio MCP와 직접 계산이 일치했다.

## 변경 결과

첫 화면은 사용자가 선택한 2안을 적용했다. 왼쪽에는 5개 분류를 두고 오른쪽에 선택한 분류의 질문을 나열한다. 직접 입력부터 결과, 추가 질문, 저장된 기록까지 한 화면에서 이어진다. 시안에 추가한 다크 모드는 기기 설정을 따르며 선택한 모드는 브라우저에 보관한다.

| 영역 | 확인한 변경 |
| --- | --- |
| 질문 | 제목을 ‘무엇을 비교할까요?’로, 전송 버튼을 ‘비교하기’로 바꿨다. 반복되는 안내와 고정 상태 문구를 덜어냈다. 방향키와 Tab, Enter와 Shift+Enter를 지원한다. |
| 진행 | 질문 확인, 검색, 계산, 답변 정리 단계와 경과 시간을 표시한다. 중단 버튼과 Escape로 취소한다. |
| 결과 | 본문에 없는 출처도 링크로 제공한다. 첫 질문 상단에 자동 스크롤이 걸리는 문제를 수정했다. 검색과 계산은 실제 실행 횟수가 있을 때만 표시한다. |
| 기록 | 첫 질문과 마지막 후속 답변을 보관한다. 개별·전체 삭제에는 같은 확인창을 사용한다. 저장 오류를 알리고 이전 기록을 보존한다. |
| 접근성 | 키보드로 분류와 질문을 선택하고 대화상자를 닫을 수 있다. 모션 감소 설정을 지원한다. 표가 넓을 때는 표 안에서만 가로 이동한다. |

### 구조와 의존성

- `calculations.py`에 계산 함수와 입력 모델을 모았다. `mcp_server.py`의 8개 전달 함수를 제거했고 직접 계산과 MCP, Codex 도구 목록이 같은 등록 정보를 사용한다. `verification.py`는 금액과 계산 결과를 검증한다.
- `main.py`에서 요청 진행 상태와 대화 보관을 `lifecycle.py`로 분리했다. 완료된 진행 정보는 60초간 조회할 수 있고 다음 요청에서 만료 항목을 정리한다. 진행 정보는 최대 256개, 대화는 사용 순서로 64개까지 보관한다. 진행 중인 세션은 보관 한도 정리에서 제외한다. 정리 대상 파일은 서버가 생성한 임시 상태에 한정된다.
- `codex_runtime.py`에서 질문과 실험용 render의 프로세스 입출력·종료 처리를 통합했다. 프로세스를 시작하거나 입력을 쓰는 동안 취소해도 종료와 파이프 정리를 거친다. CLI 상태 파일 경로를 요청마다 전달하고 스키마를 원자적으로 교체한다.
- `decision_state.py`에서 후속 질문의 사실 비교와 판단 재사용을 처리한다. 현재 호출 경로에 없는 단일 후보 평가 모듈 `jev_judgments.py`를 삭제하고 실제 사용하는 키 로더와 예외는 유지했다. 기존 요청 필드와 실험 스크립트는 보존했다.
- `static/index.html`, `styles.css`, `app.js`를 정비하고 양식은 `scenarios.js`, 통신은 `api.js`, 본문은 `answer.js`, 최근 기록은 `history.js`로 분리했다. 항상 숨겨지던 추가 질문 버튼과 고정 완료 단계, 중복 설명을 제거했다.
- 직접 의존성 5개와 개발 의존성 2개는 모두 사용처를 확인했다. 삭제한 패키지는 없다. `pyproject.toml`과 `uv.lock`은 유지했다. 브라우저 검증에만 uv의 임시 Playwright 환경과 설치된 Chrome을 사용한다.
- `tests/e2e/`에 로컬 CLI 대역, 브라우저·서버 검증, 15개 질문과 예외 검증, 선택 실행하는 외부 연동 검증을 추가했다. 기존 유닛 테스트는 변경하지 않았다.

### 재현과 회귀 검증

| 재현 방법 | 수정 후 |
| --- | --- |
| 할부 양식의 가격을 입력한 후 Tab | 다음 금리 빈칸을 선택한다. 교체 전 초안을 보존한다. |
| 320·390px에서 기간과 금액 두 열을 가진 답변 조회 | 두 열이 모두 보인다. 기록 요약에서는 표 구분 기호를 제거한다. |
| 본문 밖에만 출처가 있는 응답 수신 | 첫 결과에서 링크를 제공한다. |
| 12,001자 답변 뒤 추가 질문 | 표시한 답변은 유지하고 전송할 문맥만 턴당 12,000자로 제한한다. |
| 대화가 만료된 뒤 추가 질문 | 404일 때 기존 문맥으로 새 대화를 한 번 시작한다. |
| 분석 중 재전송, 같은 대화나 같은 ID로 동시 요청 | UI는 한 번만 전송한다. 서버 충돌은 409로 알린다. |
| 분석 중 중단하거나 CLI가 입력을 읽지 않음 | 서버에서 취소 상태를 확인했다. 5초 제한을 둔 시험에서 입력 지연 요청은 5.333초에 502로 종료했다. |
| 금액 `1e100`으로 연환산, 배열 형태의 CLI 이벤트 및 잘못된 도구 결과 | 계산 범위 초과는 422, 잘못된 CLI·도구 응답은 502로 처리한다. |
| 매일 사용한다는 구매 사실을 세션에 저장 | 문자열인 사용 빈도를 허용된 범주와 비교해 저장한다. |
| 손상된 브라우저 기록, 삭제 취소, 전체 삭제 뒤 추가 질문 | 손상된 원본은 덮어쓰지 않는다. 취소하면 기록이 남고 삭제한 기록은 되살아나지 않는다. |

## 실행 증거

| 검증 명령 | 결과 |
| --- | --- |
| `uv lock --check` | 종료 0, 83개 패키지 해석 |
| `uv build --out-dir tmp/overhaul/final-dist` | 종료 0, 소스 배포본과 wheel 생성. Python으로 wheel의 소스 18개를 대조했고 정적 파일 7개 포함, 삭제한 모듈 및 소스 배포본의 .env·tmp 제외 확인 |
| `uv run python -m pytest -q` | 서버 변경 직후 40개, 예외 수정 후 40개 통과, 종료 0. FastMCP에서 Pydantic이 지원하지 않는 정규식 경고 1건 유지 |
| `node --check` | JavaScript 5개 구문 검사 통과 |
| `uv run --with playwright python tests/e2e/workspace.py tmp/overhaul/final.json` | [기준선 27/37](overhaul/before.json) → [변경 후 49/49](overhaul/after.json) → [최종 52/52](overhaul/final.json), 마지막 종료 0. 중복 전송·만료 복구·삭제 후 추가 질문을 최종 검사에 추가 |
| `uv run --with playwright python tests/e2e/scenarios.py tmp/overhaul/scenarios-after.json` | [첫 실행 19/21](overhaul/scenarios-before.json), 종료 1. 사용 빈도 저장과 잘못된 MCP 결과 처리 수정 뒤 [21/21](overhaul/scenarios-after.json), 종료 0 |
| `uv run python tests/e2e/live.py --live tmp/overhaul/live.json` | 승인된 외부 연동 2턴 모두 200, 종료 0. [호출 내역](overhaul/live-metrics.json) |
| `node tmp/overhaul/screens/check-after.cjs` | 화면 검수 전용 임시 스크립트. 첫 결과 공백과 스크롤을 수정하고 재촬영해 종료 0 |

### 최종 부하 시험

Windows 로컬 Uvicorn 한 프로세스에서 실행했다. 각 행은 별도 시험이다. 동시 수는 클라이언트가 동시에 보낸 요청 수다.

| 대상 | 동시 수 × 횟수 | 경과 시간 | 결과 |
| --- | ---: | ---: | --- |
| 직접 계산 | 100 × 10 | 11.463초 | 1,000건 모두 200 |
| 분석 API와 로컬 CLI 대역 | 48 × 1 | 1.380초 | 200 응답 11건, 503 응답 37건. 부하 직후 정상 요청 성공 |
| 실제 stdio MCP 계산 API | 20 × 1 | 2.912초 | 200 응답 4건, 503 응답 16건. 부하 직후 정상 요청 성공 |
| 새 대화와 상태 보관 | 1 × 70 및 이전·최신 대화 조회 | 9.681초 | 임시 파일 64개, 가장 오래된 대화 404, 최신 대화 200 |

분석은 실행과 대기를 합해 최대 8건을 허용하며 Codex는 한 번에 한 건씩 실행한다. MCP 계산 API는 최대 4건을 동시에 허용한다. 이 값은 로컬 자원 사용을 제한하기 위해 정했다. 초과 요청은 `Retry-After: 5`와 503을 반환했다. 거절된 요청은 완료 수에 포함하지 않았다. 요청이 도착하는 동안 앞선 처리가 끝나 총 완료 수는 동시 상한을 넘을 수 있다.

### 외부 연동과 확인 한계

- 합성 구매 질문은 34.043초에 완료됐다. Codex 실행 1회, Search 2회, MCP 합계 계산 1회와 상태 평가 1회, Jev 1회로 판단 8개를 생성했다. 요청한 공식 판매가는 해당 답변에서 확인하지 못했다.
- 현금 조건을 바꾼 후속 질문은 기존 대화에서 6.912초에 완료됐다. Codex 실행 1회, 추가 Search·MCP 호출 0회, Jev 1회로 4개를 재평가하고 4개를 재사용했다. 잔액은 합성 입력과 대조했다. 이 실연동은 마지막 사용 빈도·비정상 이벤트 수정 전에 실행했다. 승인 한도를 지켜 다시 호출하지 않았다.
- 15개 고정 질문은 임시 Chrome과 로컬 CLI 대역으로 전송, 결과 렌더링, 기록 저장을 확인했다. 실제 외부 답변 품질에 대한 15개 baseline과 Jev 비교, 외부 서비스 부하, 장시간 메모리 추이, 물리 모바일 기기와 다른 브라우저는 미확인이다.
- 화면 캡처는 임시 프로필의 고정 예제 응답을 사용했다. 첫 화면·진행·결과·기록의 변경 전 8장, 최종 40장을 검수했다. 최종 검수는 1440·390px 두 테마와 320px 밝은 화면으로 진행했다. 320px 다크 모드는 자동 텍스트·폭 검사로 확인했다. 320×740에서는 추가 질문 입력칸 전체를 보려면 아래로 이동해야 한다.

## 화면 전후

아래 이미지를 누르면 원본 크기로 확인할 수 있다. 전후 비교에 사용한 동일 질문은 월 구독료 12,000원의 연간 비용이다.

### 데스크톱 화면

| 상태 | 정비 전 | 2안 · 밝은 화면 | 2안 · 다크 모드 |
| --- | --- | --- | --- |
| 질문 입력 | ![데스크톱 질문 입력 정비 전](overhaul/before-desktop-home.png) | ![데스크톱 질문 입력 밝은 화면](overhaul/after-desktop-home.png) | ![데스크톱 질문 입력 다크 모드](overhaul/dark-desktop-home.png) |
| 분석 중 | ![데스크톱 분석 중 정비 전](overhaul/before-desktop-progress.png) | ![데스크톱 분석 중 밝은 화면](overhaul/after-desktop-progress.png) | ![데스크톱 분석 중 다크 모드](overhaul/dark-desktop-progress.png) |
| 첫 결과 | ![데스크톱 첫 결과 정비 전](overhaul/before-desktop-result.png) | ![데스크톱 첫 결과 밝은 화면](overhaul/after-desktop-result.png) | ![데스크톱 첫 결과 다크 모드](overhaul/dark-desktop-result.png) |
| 최근 기록 | ![데스크톱 최근 기록 정비 전](overhaul/before-desktop-history.png) | ![데스크톱 최근 기록 밝은 화면](overhaul/after-desktop-history.png) | ![데스크톱 최근 기록 다크 모드](overhaul/dark-desktop-history.png) |
| 후속 답변 | 전 화면 미촬영 | ![데스크톱 후속 답변 밝은 화면](overhaul/after-desktop-follow.png) | ![데스크톱 후속 답변 다크 모드](overhaul/dark-desktop-follow.png) |
| 기록 상세 | 전 화면 미촬영 | ![데스크톱 기록 상세 밝은 화면](overhaul/after-desktop-detail.png) | ![데스크톱 기록 상세 다크 모드](overhaul/dark-desktop-detail.png) |

### 모바일 화면

| 상태 | 정비 전 | 2안 · 밝은 화면 | 2안 · 다크 모드 |
| --- | --- | --- | --- |
| 질문 입력 | ![모바일 질문 입력 정비 전](overhaul/before-mobile-home.png) | ![모바일 질문 입력 밝은 화면](overhaul/after-mobile-home.png) | ![모바일 질문 입력 다크 모드](overhaul/dark-mobile-home.png) |
| 분석 중 | ![모바일 분석 중 정비 전](overhaul/before-mobile-progress.png) | ![모바일 분석 중 밝은 화면](overhaul/after-mobile-progress.png) | ![모바일 분석 중 다크 모드](overhaul/dark-mobile-progress.png) |
| 첫 결과 | ![모바일 첫 결과 정비 전](overhaul/before-mobile-result.png) | ![모바일 첫 결과 밝은 화면](overhaul/after-mobile-result.png) | ![모바일 첫 결과 다크 모드](overhaul/dark-mobile-result.png) |
| 최근 기록 | ![모바일 최근 기록 정비 전](overhaul/before-mobile-history.png) | ![모바일 최근 기록 밝은 화면](overhaul/after-mobile-history.png) | ![모바일 최근 기록 다크 모드](overhaul/dark-mobile-history.png) |
| 후속 답변 | 전 화면 미촬영 | ![모바일 후속 답변 밝은 화면](overhaul/after-mobile-follow.png) | ![모바일 후속 답변 다크 모드](overhaul/dark-mobile-follow.png) |
| 기록 상세 | 전 화면 미촬영 | ![모바일 기록 상세 밝은 화면](overhaul/after-mobile-detail.png) | ![모바일 기록 상세 다크 모드](overhaul/dark-mobile-detail.png) |
