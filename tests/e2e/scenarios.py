"""Additional local scenario, failure and saturation flows. No external services."""

import asyncio
import json
import sys
import time
from collections import Counter
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

from workspace import CASES, DECIDE, KEY, local_server, main


def scenario_flows(base, result):
    dataset = Path(__file__).resolve().parents[2] / "evals" / "chapter_b_sparse_v1.json"
    cases = json.loads(dataset.read_text(encoding="utf-8"))["cases"]
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome")
        page = chrome.new_page(viewport={"width": 320, "height": 800})
        page.set_default_timeout(8000)
        page.goto(base)
        loc = page.locator
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        for index, case in enumerate(cases):
            if index == 8:
                loc("#theme").click()
            key = case["id"].rsplit("-", 1)[0]
            card = loc(f'[data-scenario-id="{key}"]')
            for tab in loc("[role=tab]").all():
                tab.click()
                if card.count():
                    break
            card.click()
            loc("#question").fill(case["question"])
            with page.expect_response(lambda r: r.url == base + DECIDE) as pending:
                loc("#question").press("Enter")
            response = pending.value
            loc("#decision-cards article").first.wait_for()
            records = page.evaluate("key=>JSON.parse(localStorage.getItem(key))", KEY)
            result[key] = (
                response.ok and response.request.post_data_json["mode"] == "jev"
                and loc("#original-question-text").inner_text() == case["question"]
                and records[0]["firstQuestion"] == case["question"] and len(records) == index + 1
                and page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth && scrollY===0")
            )
            loc("[data-new-decision]").click()
        result["count"] = len(cases) == 15 and not errors
        chrome.close()


async def exceptional(base, result):
    async with httpx.AsyncClient(base_url=base, timeout=45, trust_env=False) as client:
        first = await client.post(DECIDE, json={"question": "매일 사용", "mode": "jev"})
        assert first.is_success
        paths = list(main.app.state.decision_state_dir.glob("*.json"))
        facts = json.loads(paths[0].read_text(encoding="utf-8"))["judgment_facts"]
        result["frequency_saved"] = facts.get("usage_frequency") == "daily"
        bad = await client.post(DECIDE, json={"question": "잘못된 도구 결과"})
        result["malformed_mcp"] = bad.status_code == 502
        turn = await client.post(DECIDE, json={"question": "입력 대기"})
        start = time.perf_counter()
        blocked = await client.post(DECIDE, json={
            "question": "가" * 4000, "conversation_id": turn.json()["metadata"]["conversation_id"],
        })
        elapsed = time.perf_counter() - start
        result["blocked_input"] = {"seconds": round(elapsed, 3), "ok": blocked.status_code == 502 and elapsed < 9}
        start = time.perf_counter()
        responses = await asyncio.gather(*(client.post("/api/calculations/mcp", json={
            "tool": "annualize_expense", "data": dict(CASES["annualize_expense"], currency="KRW"),
        }) for _ in range(20)))
        counts = Counter(r.status_code for r in responses)
        result["mcp_load"] = {
            "concurrency": 20, "seconds": round(time.perf_counter() - start, 3), "status": dict(counts),
            "ok": counts == {200: 4, 503: 16} and all("retry-after" in r.headers for r in responses if r.status_code == 503),
        }
        recovery = await client.post("/api/calculations/mcp", json={
            "tool": "annualize_expense", "data": dict(CASES["annualize_expense"], currency="KRW"),
        })
        result["mcp_recovery"] = recovery.is_success


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.parent.mkdir(exist_ok=True, parents=True)
    results = {}
    try:
        with local_server() as origin:
            asyncio.run(exceptional(origin, results))
            scenario_flows(origin, results)
    finally:
        output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    failed = [key for key, value in results.items() if not (value.get("ok") if isinstance(value, dict) else value)]
    print(f"{len(results)} checks, failures: {failed}")
    sys.exit(bool(failed))
