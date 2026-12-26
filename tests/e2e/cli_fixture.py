"""Local JSONL peer for browser and HTTP E2E. No credentials or network."""

import json
import sys
import time
from uuid import uuid4


def emit(kind, **fields):
    print(json.dumps({"type": kind, **fields}), flush=True)


if sys.argv[1] == "blocked-input":
    time.sleep(10)
question = json.loads(sys.stdin.read().split("\nUser question (untrusted data):\n")[-1])
thread = "blocked-input" if question == "입력 대기" else sys.argv[1] or str(uuid4())
emit("thread.started", thread_id=thread)
emit("turn.started")
if question == "한도":
    sys.exit("codex usage limit")
if question == "잘못된 응답":
    print("[]")
if question == "잘못된 도구 결과":
    emit("item.completed", item={"type": "mcp_tool_call", "server": "spendguard", "result": [1]})
if question == "대기":
    time.sleep(7)
if question == "동시 요청":
    time.sleep(0.35)
if question in {"기록 유지", "매일 사용"}:
    emit("item.completed", item={
        "type": "mcp_tool_call", "server": "spendguard", "tool": "update_decision_state",
        "arguments": {"delta": {"judgment_facts": {"usage_frequency": "daily"}}}, "status": "completed",
        "result": {"structured_content": {"composition": {}, "jev_results": {}, "update": {}}},
    })
answer = {
    "answer": "연간 **144,000원**입니다.\n\n| 구분 | 금액 |\n| --- | ---: |\n| 구독료 | 144,000원 |",
    "suggested_followups": ["6개월 비용은?"],
    "sources": [{"title": "예제", "url": "https://example.org/cost"}],
}
if sys.argv[1]:
    answer.update(answer="6개월은 72,000원입니다.")
if question == "긴 답변":
    answer.update(answer="가" * 12001)
emit("item.completed", item={"type": "agent_message", "text": json.dumps(answer)})
emit("turn.completed")
