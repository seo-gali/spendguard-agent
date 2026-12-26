"""Run with uv run --with playwright python tests/e2e/workspace.py OUTPUT.json."""

import asyncio
import json
import socket
import sys
import threading
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
import uvicorn
from playwright.sync_api import sync_playwright

from spendguard import main
from spendguard.codex_runtime import CodexRunner


class LocalRunner(CodexRunner):
    async def check_authentication(self):
        self.executable = sys.executable
        self.timeout_seconds = 5

    def _command(self, workdir, *, thread_id=None, search=True, state_path=None):
        return [sys.executable, str(Path(__file__).resolve().with_name("cli_fixture.py")), thread_id or ""]


@contextmanager
def local_server():
    with socket.socket() as sock, patch.object(main, "CodexRunner", LocalRunner):
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(main.app, log_level="critical", access_log=False))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            worker.join(15)
            assert not worker.is_alive()


KEY = "spendguard:decision-history:v1"
DECIDE = "/api/decisions"
CASES = {
    "calculate_installment": dict(principal=1200, annual_interest_rate_pct=12, term_months=12),
    "calculate_refinance": dict(remaining_principal=1200, current_annual_interest_rate_pct=12,
        current_remaining_months=12, new_annual_interest_rate_pct=6, new_term_months=12, refinancing_fee=10),
    "calculate_usage_cost": dict(total_cost=10, units=3),
    "calculate_repeated_cost": dict(unit_cost=100, quantity=3, unit="개"),
    "sum_costs": dict(items=[dict(name="구독", amount=12000)], budget=18000),
    "annualize_expense": dict(amount=12000, period_months=1),
    "calculate_tco": dict(purchase_cost=1000, monthly_ownership_cost=100, ownership_months=12, additional_cost=50),
    "compare_costs": dict(options=[dict(name="A", total_cost=100), dict(name="B", total_cost=80)]),
}


async def api(base, report):
    async with httpx.AsyncClient(base_url=base, timeout=45, trust_env=False) as client:
        async def post(path, **params):
            return await client.post(path, json=params)

        direct = "/api/calculations/direct"
        mcp = "/api/calculations/mcp"
        for name, data in CASES.items():
            params = dict(tool=name, data=dict(data, currency="KRW"))
            a, b = await asyncio.gather(post(direct, **params), post(mcp, **params))
            report["mcp/" + name] = a.status_code == b.status_code == 200 and (
                a.json()["calculation"] == b.json()["calculation"]
            )
        report["validation"] = all(r.status_code == code for r, code in [
            (await post(DECIDE, question=" "), 422),
            (await post(DECIDE, question="질문", conversation_id=str(uuid4())), 404),
            (await client.get(f"{DECIDE}/progress/{uuid4()}"), 404),
            (await post(direct, tool="calculate_usage_cost", data=dict(total_cost=1, units=0, currency="KRW")), 422),
        ])
        huge = await post(direct, tool="annualize_expense", data=dict(amount="1e100", period_months=1, currency="KRW"))
        report["decimal_range"] = huge.status_code == 422
        report["bad_output"] = (await post(DECIDE, question="잘못된 응답")).status_code == 502
        report["timeout"] = (await post(DECIDE, question="대기")).status_code == 502
        first = await post(DECIDE, question="구독료")
        conversation = first.json()["metadata"]["conversation_id"]
        for key, value in [("conversation_id", conversation), ("request_id", str(uuid4()))]:
            pair = await asyncio.gather(*(post(DECIDE, question="동시 요청", **{key: value}) for _ in range(2)))
            report[key + "_conflict"] = sorted(r.status_code for r in pair) == [200, 409]
        start = time.perf_counter()
        stats = Counter()
        for _ in range(10):
            results = await asyncio.gather(*(post(direct, tool="annualize_expense",
                data=dict(amount=12000, period_months=1, currency="KRW")) for _ in range(100)))
            stats.update(r.status_code for r in results)
        report["direct_load"] = {"concurrency": 100, "seconds": round(time.perf_counter()-start, 3),
                                 "status": dict(stats), "ok": stats == {200: 1000}}
        start = time.perf_counter()
        results = await asyncio.gather(*(post(DECIDE, question="구독료") for _ in range(48)))
        stats = Counter(r.status_code for r in results)
        report["decision_load"] = {"concurrency": 48, "seconds": round(time.perf_counter()-start, 3),
                                   "status": dict(stats), "ok": set(stats) == {200, 503} and
                                   all("retry-after" in r.headers for r in results if r.status_code == 503)}
        report["recovery"] = (await post(DECIDE, question="구독료")).status_code == 200
        start = time.perf_counter()
        results = [await post(DECIDE, mode="jev", question="기록 유지") for _ in range(70)]
        oldest, newest = [results[i].json()["metadata"]["conversation_id"] for i in (0, -1)]
        expired = await post(DECIDE, question="이어서", conversation_id=oldest)
        current = await post(DECIDE, question="이어서", conversation_id=newest)
        state_files = list(main.app.state.decision_state_dir.glob("*.json"))
        report["session_retention"] = {
            "created": len(results), "seconds": round(time.perf_counter() - start, 3),
            "files": len(state_files), "expired": expired.status_code, "latest": current.status_code,
            "ok": expired.status_code == 404 and current.status_code == 200 and len(state_files) == 64,
        }


def browser(base, report):
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome")
        page = chrome.new_page(reduced_motion="reduce")
        page.set_default_timeout(7000)
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.append(r.post_data_json) if r.method == "POST" else None)
        page.on("dialog", lambda d: d.accept())
        loc = page.locator

        def submit(text, follow=False):
            loc("#follow-up-question" if follow else "#question").fill(text)
            loc(("#follow-up-form" if follow else "#decision-form") + " button[type=submit]").click()

        def reset():
            loc("[data-new-decision]").click()
            loc("#question").wait_for()

        def records():
            return page.evaluate("k => JSON.parse(localStorage.getItem(k) || '[]')", KEY)

        def confirm():
            if loc("dialog[open]").count():
                loc("dialog[open] button[value=confirm]").click()
                loc("dialog[open]").wait_for(state="hidden")
                loc("#history-empty").wait_for()

        page.emulate_media(color_scheme="dark")
        page.goto(base)
        report["system_dark"] = loc("#theme").get_attribute("aria-pressed") == "true"
        loc("#theme").click()
        page.reload()
        report["theme_saved"] = loc("html").get_attribute("data-theme") == "light"
        loc("#theme").click()
        page.reload()
        report["dark_saved"] = loc("#theme").get_attribute("aria-pressed") == "true"
        loc('[role="tab"]').first.press("ArrowDown")
        report["keyboard_tabs"] = loc('[role="tab"]').nth(1).get_attribute("aria-selected") == "true"
        for width in (320, 390, 1440):
            page.set_viewport_size(dict(width=width, height=850))
            report[f"home_{width}"] = page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")
        seen = set()
        for group in loc("[data-scenario-group]").all_text_contents():
            loc(f'[data-scenario-group="{group}"]').click()
            for card in loc("[data-scenario-id]").all():
                card.click()
                assert loc("#question").input_value()
                seen.add(card.get_attribute("data-scenario-id"))
        report["templates"] = len(seen) == 15
        loc('[data-scenario-group="큰돈 계산"]').click()
        loc('[data-scenario-id="installment"]').click()
        page.keyboard.insert_text("900000")
        page.keyboard.press("Tab")
        report["template_tab"] = loc("#question").evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)") == "[금리]"
        loc('[data-scenario-id="refinance"]').click()
        report["draft"] = "900000" in loc("#question").input_value()
        loc("#template-guidance button").first.click()
        report["replace"] = "[잔액]" in loc("#question").input_value()
        reset()
        submit("대기")
        loc("#cancel-request").wait_for()
        page.evaluate("document.querySelector('#decision-form').requestSubmit()")
        page.wait_for_function("()=>document.querySelector('#processing-message').textContent.includes('검토')")
        report["single_submission"] = len(requests) == 1
        progress = page.request.get(base + DECIDE + "/progress/" + requests[-1]["request_id"])
        loc("#cancel-request").click()
        loc("#error").wait_for()
        report["cancel"] = progress.ok and "중단" in loc("#error").inner_text() and not records()
        cancelled_url = base + DECIDE + "/progress/" + requests[-1]["request_id"]
        submit("한도")
        page.get_by_text("사용 한도", exact=False).first.wait_for()
        report["limit"] = not records()
        report["server_cancel"] = page.request.get(cancelled_url).json()["stage"] == "cancelled"
        page.context.set_offline(True)
        submit("연결 오류")
        loc("#processing-blocker").wait_for(state="hidden")
        page.context.set_offline(False)
        report["offline"] = loc("#error").is_visible() and not records()
        submit("월 구독료가 12,000원이면 1년에 얼마야?")
        loc("#decision-cards table").wait_for()
        report["answer"] = "144,000원" in loc("#decision-cards strong").first.inner_text()
        report["source"] = loc('#decision-result a[href="https://example.org/cost"]:visible').count() > 0
        loc("#open-history").click()
        loc("[data-history-id]").first.wait_for()
        report["table_preview"] = "---" not in loc("#history-list").inner_text()
        loc("#close-history").click()
        loc("#follow-up-question").wait_for()
        for width in (320, 390, 1440):
            page.set_viewport_size(dict(width=width, height=850))
            report[f"result_{width}"] = page.evaluate(
                "()=>document.documentElement.scrollWidth<=innerWidth && document.querySelector('td:last-child').getBoundingClientRect().right<=innerWidth"
            )
        loc("#follow-up-suggestions button").first.click()
        assert loc("#follow-up-question").input_value() == "6개월 비용은?"
        loc("#follow-up-form button[type=submit]").click()
        page.get_by_text("6개월은", exact=False).first.wait_for()
        report["resume"] = bool(requests[-1]["conversation_id"]) and len(records()) == 1
        loc("#open-history").click()
        loc("[data-history-id]").first.wait_for()
        report["summary"] = "---" not in loc("#history-list").inner_text()
        loc("[data-history-id]").first.click()
        loc("#return-active-decision").click()
        loc("#follow-up-question").wait_for()
        count = len(requests)
        loc("#open-history").click()
        loc("[data-history-id]").first.click()
        loc("#continue-history").wait_for()
        page.reload()
        loc("#continue-history").click()
        submit("이어서", True)
        loc("#processing-blocker").wait_for(state="hidden")
        report["history_resume"] = len(requests) == count + 1 and requests[-1]["conversation_id"] is None and len(requests[-1]["history"]) == 2
        loc("#open-history").click()
        loc("[data-delete-history-id]").first.click()
        loc("#confirm-delete").press("Escape")
        loc("#confirm-delete").wait_for(state="hidden")
        report["cancel_delete"] = len(records()) == 1
        loc("[data-delete-history-id]").first.click()
        confirm()
        report["remove"] = not records()
        reset()
        submit("긴 답변")
        loc("#follow-up-question").wait_for()
        submit("후속", True)
        loc("#processing-blocker").wait_for(state="hidden")
        report["long_resume"] = not loc("#error").is_visible()
        def expire(route):
            body = route.request.post_data_json
            body["conversation_id"] = str(uuid4())
            route.continue_(post_data=json.dumps(body))

        page.route("**/api/decisions", expire, times=1)
        count = len(requests)
        submit("새 조건으로 이어서", True)
        loc("#processing-blocker").wait_for(state="hidden")
        report["expired_recovery"] = (
            len(requests) == count + 2 and requests[-1]["conversation_id"] is None
            and len(requests[-1]["history"]) == 2 and not loc("#error").is_visible()
        )
        page.evaluate("k=>{const r=JSON.parse(localStorage.getItem(k))[0];localStorage.setItem(k,JSON.stringify(Array.from({length:30},(_,i)=>({...r,id:String(i)}))))}", KEY)
        reset()
        submit("구독료")
        loc("#decision-cards table").wait_for()
        report["limit_30"] = len(records()) == 30 and records()[-1]["id"] == "28"
        loc("#open-history").click()
        loc("#clear-history").click()
        confirm()
        report["clear"] = not records()
        loc("#close-history").click()
        submit("삭제 후 대화", True)
        loc("#processing-blocker").wait_for(state="hidden")
        report["no_resurrection"] = not records() and not loc("#error").is_visible()
        reset()
        page.evaluate("k=>localStorage.setItem(k,'{invalid')", KEY)
        submit("저장소 오류")
        loc("#decision-cards table").wait_for()
        report["storage"] = loc("#error").is_visible() and page.evaluate("k=>localStorage.getItem(k)", KEY) == "{invalid"
        report["page_errors"] = {"ok": not errors, "errors": errors}
        chrome.close()


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    results = {}
    with local_server() as origin:
        for flow in (api, browser):
            try:
                if flow is api:
                    asyncio.run(api(origin, results))
                else:
                    browser(origin, results)
            except Exception as error:
                results[flow.__name__] = {"ok": False, "error": str(error)[:800]}
                raise
            finally:
                output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    failures = [key for key, value in results.items() if not (value.get("ok") if isinstance(value, dict) else value)]
    print(f"{len(results)} checks, failures: {failures}")
    sys.exit(bool(failures))
