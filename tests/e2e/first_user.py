"""First-use regression flows. Run with uv run --with playwright python tests/e2e/first_user.py OUTPUT.json."""

import json
import sys
from pathlib import Path
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright

from workspace import DECIDE, KEY, local_server


def calculations(base, results):
    cases = {
        "27": ("calculate_installment", dict(principal=1000000, annual_interest_rate_pct=0, term_months=3)),
        "28": ("sum_costs", dict(items=[dict(name="교통비", amount=1500), dict(name="교통비", amount=2000)])),
        "29": ("compare_costs", dict(options=[dict(name="일반", total_cost=8000), dict(name="일반", total_cost=10000)])),
    }
    with httpx.Client(base_url=base, trust_env=False, timeout=45) as client:
        for key, (tool, data) in cases.items():
            pair = []
            for path in ("direct", "mcp"):
                response = client.post("/api/calculations/" + path, json=dict(tool=tool, data=dict(data, currency="KRW")))
                pair.append(response.raise_for_status().json()["calculation"])
            result, trace = pair[0]["result"], pair[0]["intermediate"]
            if key == "27":
                valid = (result["total_payment"] == "1000000.00" and result["total_interest"] == "0.00"
                         and trace["last_payment"] == "333333.34" and "P/n" in pair[0]["formula"])
            elif key == "28":
                valid = result["total_cost"] == "3500.00" and sorted(map(int, trace.values())) == [1500, 2000]
            else:
                valid = (len(trace) == 2 and int(trace[result["lowest_cost_option"]]) == 8000
                         and all(float(result["difference_from_" + k]) == float(v) - 8000 for k, v in trace.items()))
            results[key] = {"ok": valid and pair[0] == pair[1], "result": result, "trace": trace}


def web(page, base, results):
    page.set_default_timeout(8000)
    loc, press = page.locator, page.keyboard.press
    q, follow = loc("#question"), loc("#follow-up-question")
    error, submit = loc("#error"), loc("#decision-form button[type=submit]")
    requests, errors = [], []
    page.on("request", lambda r: requests.append(r.post_data_json) if r.url == base + DECIDE else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())

    def check(key, ok, **details):
        results[key] = {"ok": bool(ok), **details}

    def click(selector):
        loc(selector).first.click()

    def home():
        page.goto(base + "/?test=" + str(uuid4()))
        loc("#category-0").wait_for()

    def records():
        return page.evaluate("k=>JSON.parse(localStorage.getItem(k)||'[]')", KEY)

    def history():
        click("#open-history")
        loc("#history-heading").wait_for()

    def detail():
        history()
        click("[data-history-id]")
        loc("#continue-history").wait_for()

    def send(text, answer=None, source=None, extra=False):
        field = follow if extra else q
        count = loc(".answer-body").count() if extra else 0
        field.fill(text)
        if answer is not None:
            data = dict(status="ready", answer=answer, metadata=dict(conversation_id=str(uuid4())),
                        sources=[source] if source else [], suggested_followups=["6개월 비용은?"])
            page.route(base + DECIDE, lambda r: r.fulfill(json=data), times=1)
        field.press("Enter")
        loc(".answer-body").nth(count).wait_for()

    home()
    click("#category-1")
    click("[data-scenario-id=annual-leaks]")
    suffix = "이 결제는 환불됐으니 제외해 줘."
    page.keyboard.insert_text("정기결제 12,000원\n" * 310 + suffix)
    submit.click()
    check("01", q.input_value().endswith(suffix) and not requests and "4,000" in loc("#question-limit").inner_text(),
          length=len(q.input_value()))
    q.fill("이사 견적 A 95만 원, B 105만 원")
    click("[data-new-decision]")
    loc("#confirm-change button[value=cancel]").click()
    check("03", "이사 견적" in q.input_value())
    click("[data-new-decision]")
    click("#confirm-change button[value=confirm]")
    page.wait_for_function("!document.getElementById('question').value")
    click("#category-2")
    click("[data-scenario-id=installment]")
    q.fill("부산 여행 2박 숙박비로 25만 원은 충분할까?")
    check("04", loc("#template-guidance").is_hidden() and not loc(".scenario-card[aria-pressed=true]").count())
    click("[data-scenario-id=refinance]")
    loc("#template-guidance button").first.wait_for()
    click("#category-4")
    check("05", loc("#template-guidance").is_hidden() and "부산" in q.input_value())
    q.fill("")
    click("#category-2")
    click("[data-scenario-id=installment]")
    submit.click()
    check("06", not requests and error.is_visible() and q.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)") == "[가격]")
    click("#theme")
    widths = []
    for width in [390, 375, 320]:
        page.set_viewport_size(dict(width=width, height=844))
        widths.append(loc(".scenario-card[aria-pressed=true]").evaluate("""e=>{
            const s=getComputedStyle(e,'::after');
            return s.display!='none' && s.content.includes('✓') && document.documentElement.scrollWidth<=innerWidth;
        }"""))
    check("09", all(widths), widths=widths)
    click("#category-1")
    click("[data-scenario-id=subscription-audit]")
    q.press("Enter")
    check("07", not requests and q.is_visible() and "목록" in error.inner_text())
    q.fill("   ")
    submit.click()
    error.wait_for()
    q.fill("구독료 12,000원")
    check("08", error.is_hidden())
    page.set_viewport_size(dict(width=1100, height=900))
    q.fill("대기")
    q.press("Enter")
    error.wait_for(timeout=12000)
    check("24", "시간" in error.inner_text() and "초과" in error.inner_text(), notice=error.inner_text())
    reset = dict(code="codex_usage_limit", reset_at="2026-12-30T09:00:00+09:00")
    page.route(base + DECIDE, lambda r: r.fulfill(status=429, json=dict(detail=reset)), times=1)
    q.fill("월 구독료는?")
    q.press("Enter")
    page.get_by_text("사용 한도", exact=False).first.wait_for()
    check("25", "2026" in error.inner_text() and "9:00" in error.inner_text(), notice=error.inner_text())

    send("A안 월 이용료는?", "A안은 월 12,000원입니다.", dict(title="A안 가격표", url="https://example.org/a"))
    follow.fill("할인은 두 달이야.")
    click("#follow-up-suggestions button")
    click("#confirm-change button[value=cancel]")
    check("02", follow.input_value() == "할인은 두 달이야.")
    click("#follow-up-suggestions button")
    click("#confirm-change button[value=confirm]")
    page.wait_for_function("document.getElementById('follow-up-question').value==='6개월 비용은?'")
    follow.fill("나" * 4001)
    follow.press("Enter")
    assert follow.input_value().endswith("나") and "4,000" in loc("#follow-up-limit").inner_text()
    send("B안은?", "B안은 월 9,000원입니다.", dict(title="B안 가격표", url="https://example.org/b"), True)
    detail()
    links = loc("#decision-cards .sources a").all_text_contents()
    check("10", links == ["A안 가격표", "B안 가격표"], links=links)
    click("#return-active-decision")
    send("차이는?", "월 3,000원입니다.", extra=True)
    detail()
    check("11", "생략" in loc("#decision-cards").inner_text() and loc(".answer-body").count() == 2)
    old = records()[0]["id"]
    notice = loc("#history-detail").inner_text()
    click("#continue-history")
    send("다시 비교해줘", "A안보다 B안이 저렴합니다.", extra=True)
    check("12", "갱신" in notice and "새 대화" not in notice and records()[0]["id"] == old
          and records()[0]["latestFollowup"]["question"] == "다시 비교해줘", notice=notice)
    history()
    click("[data-delete-history-id]")
    click("#confirm-delete button[value=confirm]")
    loc("#history-empty").wait_for()
    click("#close-history")
    follow.wait_for()
    send("두 달이면?", "6,000원입니다.", extra=True)
    check("13", not records() and "저장되지 않" in loc("#save-notice").inner_text() and loc("#save-notice").is_visible())

    for service in ["영상", "음악"]:
        click("[data-new-decision]")
        send("1년에 얼마야?\n" + service + " 월 12,000원", "연간 144,000원입니다.\n\n| 구분 | 금액 |\n| --- | --- |\n| 구독료 | 144,000원 |")
    history()
    titles = loc("#history-list strong").all_text_contents()
    dialogs = []
    for button in loc("[data-delete-history-id]").all():
        button.click()
        dialogs.append(loc("#delete-target").inner_text())
        press("Escape")
        loc("#confirm-delete").wait_for(state="hidden")
    check("14", all("음악" in pair[0] and "영상" in pair[1] for pair in [dialogs, titles]), titles=titles, dialogs=dialogs)
    check("15", loc("#history-list span").first.inner_text().count("144,000원") == 1)
    page.reload()
    loc("#history-heading").wait_for()
    for _ in range(5):
        press("Shift+Tab")
    skip = loc(".skip-link:focus")
    check("17", skip.bounding_box()["y"] + skip.bounding_box()["height"] <= loc(".brand").bounding_box()["y"])
    press("Enter")
    check("16", page.url.endswith("#history") and loc("#history-heading").is_visible() and loc("#workspace:focus").count())

    home()
    send("비교표와 순서", r"""| 상품 | 월 요금 | 연 요금 |
| --- | ---: | ---: |
| 기본 \| 가족 | 12,000원 | 144,000원 |
| 개인 | 9,000원 | 108,000원 |

1. 기간

2. 조건

3. 금액

**[공식 요금표](https://example.org/rates)** · [가족 약관](https://example.org/terms_(family))""")
    cells = loc("tr").nth(1).locator("td").all_text_contents()
    check("18", cells == ["기본 | 가족", "12,000원", "144,000원"], row=cells)
    numbers = loc(".answer-body li").evaluate_all("els=>els.map(e=>e.value || e.parentNode.start+[...e.parentNode.children].indexOf(e))")
    check("19", numbers == [1, 2, 3], numbers=numbers)
    check("20", loc(".answer-body strong a").first.get_attribute("href") == "https://example.org/rates")
    check("21", loc(".answer-body a").last.get_attribute("href") == "https://example.org/terms_(family)")
    click("[data-new-decision]")
    page.set_viewport_size(dict(width=320, height=700))
    send("2년 금액은?", "| 항목 | 월 금액 | 연 금액 | 2년 합계 |\n| --- | --- | --- | --- |\n| 기본형 | 12,000원 | 144,000원 | 288,000원 |")
    check("22", loc("td").evaluate_all("""els=>els.every(e=>e.getBoundingClientRect().right<=innerWidth &&
        e.getBoundingClientRect().left>=0 && e.scrollWidth<=e.clientWidth && e.clientHeight>0)""")
          and loc(".answer-table-wrap").evaluate("e=>e.scrollWidth<=e.clientWidth"))
    click("[data-new-decision]")
    page.set_viewport_size(dict(width=390, height=844))
    send("교통비 1,500원\n" * 60, "90,000원입니다.")
    height = loc("#original-question-text").bounding_box()["height"]
    visible = loc(".answer-body").bounding_box()["y"] < 800
    click("#toggle-question")
    check("23", visible and loc("#original-question-text").bounding_box()["height"] > height)
    click("[data-new-decision]")
    page.evaluate("key=>localStorage.setItem(key,'[')", KEY)
    history()
    assert "기록" in error.inner_text()
    click("#close-history")
    send("저장 확인", "시험 답변")
    check("26", "형식" in error.inner_text() and page.evaluate("key=>localStorage.getItem(key)", KEY) == "[",
          notice=error.inner_text())
    check("page_errors", not errors, errors=errors)


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.parent.mkdir(exist_ok=True, parents=True)
    results = {}
    try:
        with local_server() as base:
            calculations(base, results)
            with sync_playwright() as pw:
                chrome = pw.chromium.launch(channel="chrome", args=["--disable-background-networking"])
                try:
                    web(chrome.new_page(locale="ko-KR", timezone_id="Asia/Seoul", reduced_motion="reduce",
                                        color_scheme="light", service_workers="block"), base, results)
                finally:
                    chrome.close()
    finally:
        output.write_text(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    failed = [key for key, value in results.items() if not value["ok"]]
    missing = {f"{i:02d}" for i in range(1, 30)} - set(results)
    print(f"{len(results)} checks, failures: {failed}, missing: {sorted(missing)}")
    sys.exit(bool(failed or missing))
