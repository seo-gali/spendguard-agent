"""Opt-in smoke test using the existing local Codex and Jev credentials."""

import argparse
import json
from pathlib import Path

from fastapi.testclient import TestClient

from spendguard.main import app


def run(output: Path):
    questions = [
        "3년 쓴 무선 이어폰은 아직 작동하지만 배터리가 짧아. 매일 쓰고 두 달은 더 기다릴 수 있어. "
        "에어팟 4 일반형을 179,000원에 살까? 한국 애플 공식 판매가를 검색해 링크와 차액을 알려줘. "
        "보유 현금은 43만원이고 고정 지출은 30만원, 예정 수입은 0원이야. 교체할지 판단해 줘.",
        "보유 현금을 65만원으로 바꾸면 고정 지출과 구입비를 모두 내고 얼마 남아? 교체 판단이 바뀌어?",
    ]
    turns = []
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    with TestClient(app) as client:
        conversation = None
        for question in questions:
            response = client.post("/api/decisions", json={
                "question": question, "mode": "jev", "conversation_id": conversation,
            })
            data = response.json()
            info = data.get("metadata", {})
            conversation = info.get("conversation_id")
            turns.append({
                "status": response.status_code, "question": question, "answer": data.get("answer"),
                "sources": data.get("sources"), "detail": data.get("detail"),
                "tools": [(item["tool"], item["status"]) for item in info.get("mcp_calls", [])],
                **{key: info.get(key) for key in [
                    "resumed", "latency_ms", "codex_runs", "search_calls", "verified_calculations",
                    "jev_calls", "jev_new_judgments", "jev_reused_judgments",
                ]},
            })
            output.write_text(json.dumps(turns, ensure_ascii=False, indent=2), encoding="utf-8")
            print(response.status_code, info.get("latency_ms"), info.get("search_calls"),
                  info.get("verified_calculations"), info.get("jev_calls"), flush=True)
            if not response.is_success or not conversation:
                raise RuntimeError("Live conversation unavailable")
    first, follow = turns
    assert first["search_calls"] and first["sources"] and first["verified_calculations"]
    assert first["jev_calls"] and follow["resumed"] and follow["jev_reused_judgments"]
    assert follow["jev_calls"] and follow["jev_new_judgments"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", type=Path, required=True, help="Write two live turns to a new local file")
    run(parser.parse_args().live)
