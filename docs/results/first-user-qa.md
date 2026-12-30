# 첫 사용자 QA 수정 및 로컬 검증

2026년 12월 29~30일 · Windows 11 · Chrome 159 · 기준 커밋 `491af13`

[최초 보고서](../../artifacts/qa-first-user-20261229/report.md)의 오류 11건, 사용성 문제 15건, 화면 불일치 3건을 수정했다. [회귀 E2E 결과](../../artifacts/qa-first-user-20261229/verification/first_user.json)에서 01~29와 브라우저 오류 검사가 모두 통과했다. 최초 보고서와 PNG 41장은 보존했다.

## 주요 화면

| 동작 | 수정 전 | 수정 후 |
|---|---|---|
| 다크 모드에서 할부 양식 선택 | [320px에서 색만 바뀜](../../artifacts/qa-first-user-20261229/screenshots/selected-320.png) | [체크 표시 유지](../../artifacts/qa-first-user-20261229/after/selected-320.png) |
| 추천 질문 선택 | [입력한 조건이 바로 바뀜](../../artifacts/qa-first-user-20261229/screenshots/suggestion-after.png) | [교체 전에 취소 가능](../../artifacts/qa-first-user-20261229/after/draft-confirm.png) |
| 기록 열기 | [첫 출처와 중간 문맥이 사라짐](../../artifacts/qa-first-user-20261229/screenshots/edge-turns-reopen.png) | [양쪽 출처와 생략 안내](../../artifacts/qa-first-user-20261229/after/history-reopened.png) |
| 320px에서 4열 요금표 읽기 | [합계 일부 잘림](../../artifacts/qa-first-user-20261229/screenshots/edge-mobile-left.png) | [상품별로 항목과 합계 표시](../../artifacts/qa-first-user-20261229/after/table-320.png) |
| 지출 60건 입력 후 답변 확인 | [첫 화면을 넘는 질문](../../artifacts/qa-first-user-20261229/screenshots/edge-receipt-top.png) | [세 줄로 접힌 질문과 답변](../../artifacts/qa-first-user-20261229/after/receipt-collapsed.png) |

동일 유형의 합성 데이터를 사용했다. 사진 속 예시 문구와 상품 수는 일부 다르다. 수정 후 5장은 별도 프로필에서 로컬 정적 파일과 합성 응답으로 촬영하고 육안으로 확인했다.

## 항목별 결과

| 번호 | 변경과 확인 결과 |
|---|---|
| 01 | 두 입력창 모두 초과분을 유지하고 전송을 막는다. 4,124자 질문의 마지막 환불 조건과 4,001자 후속의 길이 안내를 확인했다. |
| 02~03 | 추천·새 질문으로 초안을 바꾸기 전 확인창을 띄운다. 취소 시 원문과 확인 후 교체를 검증했다. 홈으로 이동하거나 기록에서 이어 쓸 때도 같은 보호 절차를 사용한다. |
| 04~05 | 전체 텍스트 교체 시 기존 선택과 안내를 지운다. 분류를 바꾸거나 입력을 수정하면 보류 중인 양식 교체가 취소된다. |
| 06~07 | 미작성 대괄호를 선택해 입력을 안내하고, 빈 구독 목록에서 Enter를 눌러도 안내문만 보내지 않는다. |
| 08~09 | 입력을 고치면 이전 오류가 사라진다. 320·375·390px에서 선택 표시와 페이지 폭을 확인했다. |
| 10~11 | 첫 문답과 최신 문답의 출처를 각각 저장한다. 중간 문답을 생략한 기록에는 그 사실을 표시한다. |
| 12~13 | **이 기록 이어 쓰기**에 기존 기록을 갱신한다는 안내를 추가했다. 삭제한 대화에서 받은 새 답은 저장되지 않으며 이 상태를 표시한다. |
| 14~15 | 두 줄의 질문을 제목에 반영하고 삭제 창에 질문 전문을 표시한다. 본문이 있는 답변의 표는 미리보기에 중복되지 않는다. |
| 16~17 | 건너뛰기 링크는 기록 주소를 유지하며 현재 본문에 초점을 옮긴다. 초점을 받으면 로고 위 별도 줄에 나타난다. |
| 18~19 | 상품명 속 이스케이프한 세로줄을 셀 구분자에서 제외했다. 화면과 서버 금액 검사 양쪽에 반영했다. 빈 줄로 나뉜 순서는 1·2·3으로 나온다. |
| 20~21 | 굵은 문구 안의 링크와 URL의 닫는 괄호를 보존했다. 실제 링크 주소를 검사했다. |
| 22~23 | 좁은 화면에서 다열 표를 항목별로 펼친다. 60줄 질문은 높이 84px로 접혀 답변이 첫 화면에 보인다. 전체 보기와 다시 접기도 확인했다. |
| 24~26 | 서버 분석 시간 초과를 별도 코드로 전달한다. 429에 초기화 시각이 있으면 현지 시각으로 표시한다. 잘못된 저장 형식은 용량 부족과 구분하며 원본을 보존한다. |
| 27 | 100만 원 무이자 3개월의 마지막 납입액은 333,333.34원, 총액은 1,000,000원, 이자는 0원이다. 무이자 산식도 별도로 제공한다. |
| 28~29 | 이름이 중복될 때만 번호를 붙여 구분한다. 교통비 1,500원과 2,000원, 일반 요금제 두 건의 차액 0원과 2,000원을 모두 확인했다. 직접 계산과 stdio MCP 결과가 일치했다. |

기획서대로 최근 기록은 최대 30건이고 같은 기록의 후속 질문은 해당 기록을 갱신한다. **이 기록 이어 쓰기**는 저장한 문답을 사용해 새 서버 대화를 시작한다. 예전 기록에서 이미 유실된 출처와 중간 문답은 복원할 수 없다.

## 실행 결과

| 검사 | 결과 |
|---|---|
| `uv lock --check --offline` | 종료 0. 잠금 파일 일치 |
| `uv build --offline --no-build-isolation --python .venv/Scripts/python.exe --out-dir tmp/qa-first-user-fixes/dist` | 종료 0. 로컬 캐시의 Hatchling과 빌드 의존성을 해당 프로세스에서 참조했다. 소스 배포본과 wheel 생성, wheel의 정적 파일 7개와 현재 소스 일치 |
| `uv run --offline --no-sync python -B -m pytest -q` | 종료 0. 40건 통과, FastMCP가 생성한 정규식 하나를 Pydantic에서 적용하지 않는다는 경고 1건 |
| `uv run --offline --no-sync --with playwright python -B tests/e2e/first_user.py tmp/qa-first-user-fixes/first_user.json` | 종료 0. QA 29건 및 페이지 오류 검사 1건 통과 |
| 같은 옵션으로 `tests/e2e/workspace.py` 실행 | 다음 세션의 오프라인 캐시에서 Python Playwright 해석 실패. 종료 1, 앱 시작 전 중단 |
| `uv run --offline --no-sync python -B tmp/qa-first-user-fixes/local_only.py api` | 종료 0. 기존 [API 18건](../../artifacts/qa-first-user-20261229/verification/api.json)과 [예외·부하 5건](../../artifacts/qa-first-user-20261229/verification/exceptional.json) 통과 |
| `uv run --offline --no-sync python -B tmp/qa-first-user-fixes/local_only.py browser` | 종료 0. [화면 51건](../../artifacts/qa-first-user-20261229/verification/browser.json) 통과. 15개 양식별 질문 전송, 결과 제목·저장·모바일 폭 포함 |
| `node tmp/qa-first-user-fixes/screens.cjs` | 종료 0. 수정 후 대표 화면 5장 확인, 브라우저 종료 |

기존 Python E2E 두 파일을 원래 명령으로 끝까지 실행하지는 못했다. 임시 실행 도구에서 브라우저 모듈 가져오기만 제외하고 두 파일의 HTTP 검증 함수를 실행했다. 화면 검사는 설치된 Node Playwright로 같은 사용자 흐름을 재구성해 로컬 FastAPI에 연결했다. 패키지를 새로 내려받지 않았다. 재실행용 표준 명령은 [README](../../README.md)에 있다.

### 부하와 복구

| 대상 | 동시 요청과 횟수 | 시간 | 결과 |
|---|---|---|---|
| 직접 계산 | 100건씩 10회 | 10.937초 | 1,000건 모두 HTTP 200 |
| 로컬 분석 | 48건 1회 | 1.159초 | 200 11건, 503 37건. 초과 요청에 재시도 안내, 다음 요청 성공 |
| stdio MCP | 20건 1회 | 2.781초 | 200 4건, 503 16건. 초과 요청에 재시도 안내, 다음 요청 성공 |
| 세션 보관 | 70건 순차 생성 및 양 끝 조회 | 7.440초 | 64건 유지, 가장 오래된 세션 404, 최신 세션 200 |

브라우저는 한 번에 한 인스턴스만 사용했고 로컬 시험 서버와 함께 종료했다. 실제 인증 및 Codex·Search·Jev 연동, 실시간 답변 정확성, 실기기 터치는 검증하지 않았다. 실제 사용자 데이터와 설정은 변경하지 않았다.
