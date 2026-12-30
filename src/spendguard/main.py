"""FastAPI application for SpendGuard decisions and deterministic tools."""

import asyncio
import json
import logging
import re
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from spendguard.calculations import CALCULATION_TOOLS, CalculationResult
from spendguard.codex_runtime import CodexRunner, CodexRuntimeError, CodexTimeoutError, CodexUsageLimitError
from spendguard.decision_state import DecisionDelta, JevError, persist_decision_result, prepare_followup
from spendguard.lifecycle import PROGRESS_TTL, Progress, Session, remember, reserve
from spendguard.mcp_client import call_calculation_tool
from spendguard.models import CalculationExecutionResult, CalculationRequest
from spendguard.numeric_consistency import correct_numeric_answer
from spendguard.verification import align_cashflow_claim, verify_calculation_trace


class DecisionTurn(BaseModel):
    question: str = Field(max_length=4000)
    answer: str = Field(max_length=12000)


class DecisionRequest(BaseModel):
    question: str = Field(max_length=4000)
    mode: Literal["baseline", "jev"] = "baseline"
    jev_candidate: Literal["subscription_audit", "quote_audit", "annual_leaks", "purchase_review"] | None = None
    candidate_text: str | None = None
    history: list[DecisionTurn] = Field(default_factory=list, max_length=6)
    request_id: UUID | None = None
    conversation_id: UUID | None = None


class DecisionResponse(BaseModel):
    status: Literal["ready"] = "ready"
    answer: str
    suggested_followups: list[str] = Field(default_factory=list, max_length=3)
    sources: list[dict[str, str]] = Field(default_factory=list)
    metadata: dict


STATIC_DIR = Path(__file__).parent / "static"
logger = logging.getLogger("uvicorn.error")


class ProgressAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        return not (
            isinstance(args, tuple)
            and len(args) >= 3
            and str(args[2]).startswith("/api/decisions/progress/")
        )


progress_access_filter = ProgressAccessFilter()


@asynccontextmanager
async def lifespan(app: FastAPI):
    runner = CodexRunner()
    await runner.check_authentication()
    app.state.codex_runner = runner
    app.state.decision_progress = {}
    app.state.decision_sessions = {}
    app.state.mcp_slots = asyncio.Semaphore(4)
    state_directory = tempfile.TemporaryDirectory(prefix="spendguard-states-")
    app.state.decision_state_dir = Path(state_directory.name)
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.addFilter(progress_access_filter)
    try:
        yield
    finally:
        access_logger.removeFilter(progress_access_filter)
        state_directory.cleanup()


app = FastAPI(title="SpendGuard", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    """Serve the SpendGuard UI."""

    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/decisions/progress/{request_id}")
async def decision_progress(request_id: UUID, request: Request) -> dict:
    """Return a small, user-facing progress snapshot for one request."""

    progress = request.app.state.decision_progress.get(str(request_id))
    if progress is None or (progress.finished_at and time.perf_counter() - progress.finished_at >= PROGRESS_TTL):
        raise HTTPException(status_code=404, detail="Decision progress unavailable.")
    return {
        "stage": progress.stage,
        "elapsed_seconds": round(progress.seconds(), 1),
        "search_calls": progress.search_calls,
        "mcp_calls": progress.mcp_calls,
    }


async def wait_for_disconnect(request: Request) -> None:
    while not await request.is_disconnected():
        await asyncio.sleep(0.5)


async def run_turn(payload: DecisionRequest, runner: CodexRunner, progress: Progress,
                   thread_id: str | None, state_path: Path | None):
    server_decision = server_delta = None
    if payload.mode == "jev" and thread_id and state_path and state_path.exists():
        server_delta, server_decision = await asyncio.to_thread(prepare_followup, state_path, payload.question)
    codex_started = time.perf_counter()
    result = await runner.run(
        payload.question,
        history=[(turn.question, turn.answer) for turn in payload.history],
        thread_id=thread_id,
        state_path=state_path,
        decision_mode=payload.mode,
        precomputed_decision=server_decision,
        on_progress=progress.update,
    )
    return result, server_delta, server_decision, codex_started


@app.post("/api/decisions", response_model=DecisionResponse)
async def decide(payload: DecisionRequest, request: Request) -> DecisionResponse:
    """Answer a question or continue a previous decision."""

    if not payload.question.strip():
        raise HTTPException(422, "Question is required.")
    state = request.app.state
    request_id = str(payload.request_id or uuid4())
    conversation_id = str(payload.conversation_id) if payload.conversation_id else None
    previous = state.decision_sessions.get(conversation_id)
    if conversation_id and not previous:
        raise HTTPException(404, "Decision conversation unavailable.")
    previous_thread = previous.thread_id if previous else None
    state_path = previous.state_path if previous else None
    if payload.mode == "jev" and state_path is None:
        state_path = state.decision_state_dir / f"{uuid4()}.json"
    progress = reserve(state.decision_progress, request_id, conversation_id)
    started = progress.started_at
    outcome = "failed"
    turn = asyncio.create_task(run_turn(payload, state.codex_runner, progress, previous_thread, state_path))
    disconnect = asyncio.create_task(wait_for_disconnect(request))
    try:
        while True:
            done, _ = await asyncio.wait({turn, disconnect}, timeout=15, return_when=asyncio.FIRST_COMPLETED)
            if disconnect in done:
                outcome = "cancelled"
                raise HTTPException(499, "Decision request cancelled.")
            if turn in done:
                break
            progress.log()
        result, server_delta, server_decision, codex_started = await turn
        verified_calculations = verify_calculation_trace(result.mcp_calls)
        prior_sources = previous.sources if previous else []
        response_sources = result.sources or prior_sources
        if previous_thread and prior_sources and not re.search(r"https?://", result.answer) and re.search(r"\d[\d,]*\s*원", result.answer):
            source = prior_sources[0]
            result.answer += f"\n\n기존 가격 출처: [{source['title'] or source['url']}]({source['url']})"
        if result.thread_id:
            conversation_id = conversation_id or str(uuid4())
        completed_decision = next((call for call in reversed(result.mcp_calls)
                                   if call["tool"] == "update_decision_state" and call["status"] == "completed"), None)
        result.answer, cashflow_corrected = align_cashflow_claim(
            result.answer,
            server_decision.get("composition") if server_decision else
            completed_decision["result"].get("composition")
            if completed_decision and isinstance(completed_decision.get("result"), dict) else None,
        )
        try:
            result.answer, numeric_corrections = correct_numeric_answer(
                result.answer, result.mcp_calls,
            )
        except ValueError as error:
            raise CodexRuntimeError("Final monetary claims could not be reconciled.") from error
        state_snapshot = {}
        if state_path and result.decision_delta and completed_decision and isinstance(completed_decision["result"], dict):
            state_snapshot = persist_decision_result(
                state_path, DecisionDelta.model_validate(result.decision_delta), completed_decision["result"],
            )
        elif state_path and server_delta and server_decision:
            state_snapshot = persist_decision_result(state_path, server_delta, server_decision)
        elif state_path and state_path.exists():
            state_snapshot = json.loads(state_path.read_text(encoding="utf-8"))
        jev_update = server_decision["update"] if server_decision else (
            state_snapshot.get("last_update", {}) if completed_decision else {}
        )
        jev_results = state_snapshot.get("jev_results", {})
        judgment_count = sum(bool(item.get("evaluated")) for item in jev_results.values())
        logger.info(
            "Decision %s jev requests=%d judgments=%d reused=%d recomputed=%d state_changed=%s",
            request_id, jev_update.get("jev_calls", 0),
            judgment_count,
            len(jev_update.get("reused_judgments", [])), len(jev_update.get("new_judgments", [])),
            bool(jev_update.get("changed_keys")),
        )
        response = DecisionResponse(
            answer=result.answer,
            suggested_followups=result.suggested_followups,
            sources=response_sources,
            metadata={
                "request_id": request_id,
                "conversation_id": conversation_id,
                "resumed": result.resumed,
                "mode": payload.mode,
                "latency_ms": round((time.perf_counter() - started) * 1000),
                "first_visible_event_ms": (round((codex_started - started) * 1000) + result.first_visible_event_ms)
                if result.first_visible_event_ms is not None else None,
                "codex_thinking_ms": result.thinking_ms,
                "codex_runs": result.codex_runs,
                "codex_model_turns": result.model_turns,
                "search_calls": result.search_calls,
                "search_sources": result.search_sources,
                "mcp_calls": result.mcp_calls,
                "verified_calculations": verified_calculations,
                "cashflow_corrected": cashflow_corrected,
                "numeric_corrections": numeric_corrections,
                "jev_calls": jev_update.get("jev_calls", 0),
                "jev_judgment_count": judgment_count,
                "jev_new_judgments": jev_update.get("new_judgments", []),
                "jev_reused_judgments": jev_update.get(
                    "reused_judgments", [name for name, item in jev_results.items() if item.get("evaluated")]
                ),
                "jev_transmitted_fields": jev_update.get("transmitted_fields", {}),
                "jev_state_changed": bool(jev_update.get("changed_keys")),
                "jev_judgment": None,
            },
        )
        if result.thread_id:
            remember(state.decision_sessions, state.decision_progress, conversation_id,
                     Session(result.thread_id, state_path, response.sources))
        outcome = "completed"
        return response
    except asyncio.CancelledError:
        outcome = "cancelled"
        raise
    except JevError as error:
        raise HTTPException(502, "Judgment could not be completed.") from error
    except (OSError, ValidationError, json.JSONDecodeError) as error:
        raise HTTPException(502, "Decision state unavailable.") from error
    except CodexUsageLimitError as error:
        detail = {"code": "codex_usage_limit", "message": "현재 Codex 사용 한도에 도달했습니다. 초기화 후 다시 시도해 주세요."}
        if error.reset_at:
            detail["reset_at"] = error.reset_at
        raise HTTPException(status_code=429, detail=detail) from error
    except CodexTimeoutError as error:
        raise HTTPException(502, detail={"code": "analysis_timeout", "message": "분석 시간이 초과됐습니다."}) from error
    except CodexRuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    finally:
        disconnect.cancel()
        turn.cancel()
        progress.finish(outcome)
        await asyncio.gather(turn, disconnect, return_exceptions=True)


def run_calculation(payload: CalculationRequest) -> CalculationResult:
    """Validate direct input before applying the selected calculator."""

    input_model, calculator = CALCULATION_TOOLS[payload.tool]
    try:
        return calculator(input_model.model_validate(payload.data))
    except ArithmeticError as error:
        raise HTTPException(422, "Calculation outside supported numeric range.") from error
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=jsonable_encoder(error.errors())) from error


@app.post("/api/calculations/direct", response_model=CalculationExecutionResult)
async def calculate_direct(payload: CalculationRequest) -> CalculationExecutionResult:
    """Direct Phase 3 calculation result."""

    return CalculationExecutionResult(
        tool=payload.tool,
        execution="direct",
        calculation=run_calculation(payload),
    )


@app.post("/api/calculations/mcp", response_model=CalculationExecutionResult)
async def calculate_via_mcp(payload: CalculationRequest, request: Request) -> CalculationExecutionResult:
    """Phase 4 stdio MCP calculation result."""

    slots = request.app.state.mcp_slots
    if slots.locked():
        raise HTTPException(503, "MCP busy.", headers={"Retry-After": "5"})
    try:
        async with slots, asyncio.timeout(30):
            calculation = await call_calculation_tool(payload.tool, payload.data)
        return CalculationExecutionResult(
            tool=payload.tool,
            execution="mcp",
            calculation=CalculationResult.model_validate(calculation),
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail="MCP calculation could not be completed.") from error
