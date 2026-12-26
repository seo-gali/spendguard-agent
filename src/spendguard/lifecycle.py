"""Process-local decision admission, progress and conversation retention."""

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import HTTPException


MAX_PENDING = 8
MAX_SESSIONS = 64
PROGRESS_TTL = 60
MAX_FINISHED = 256
logger = logging.getLogger("uvicorn.error")


@dataclass
class Session:
    thread_id: str
    state_path: Path | None
    sources: list[dict[str, str]]


@dataclass
class Progress:
    id: str
    conversation_id: str | None
    started_at: float = field(default_factory=time.perf_counter)
    stage: str = "queued"
    search_calls: int = 0
    mcp_calls: int = 0
    finished_at: float | None = None

    def seconds(self) -> float:
        return (self.finished_at or time.perf_counter()) - self.started_at

    def log(self) -> None:
        logger.info(
            "Decision %s stage=%s elapsed=%.1fs search=%d mcp=%d",
            self.id, self.stage, self.seconds(), self.search_calls, self.mcp_calls,
        )

    def update(self, stage: str) -> None:
        if self.finished_at is not None:
            return
        if stage == "search_completed":
            self.search_calls += 1
            stage = "thinking"
        elif stage == "calculation_completed":
            self.mcp_calls += 1
            stage = "thinking"
        self.stage = stage
        self.log()

    def finish(self, outcome: str) -> None:
        self.stage = outcome
        self.finished_at = time.perf_counter()
        self.log()


def reserve(entries: dict[str, Progress], request_id: str, conversation_id: str | None) -> Progress:
    """Reserve before the first await on the ASGI event loop."""

    now = time.perf_counter()
    finished = [p for p in entries.values() if p.finished_at is not None]
    active = len(entries) - len(finished)
    if len(entries) >= MAX_FINISHED:
        finished.sort(key=lambda p: p.finished_at)
    excess = len(entries) - MAX_FINISHED + 1
    for index, item in enumerate(finished):
        if now - item.finished_at >= PROGRESS_TTL or index < excess:
            entries.pop(item.id)
    if request_id in entries:
        raise HTTPException(409, "Decision request ID already in use.")
    if conversation_id and any(p.finished_at is None and p.conversation_id == conversation_id for p in entries.values()):
        raise HTTPException(409, "Decision conversation busy.")
    if active >= MAX_PENDING:
        raise HTTPException(503, "Decision queue full.", headers={"Retry-After": "5"})
    entries[request_id] = progress = Progress(request_id, conversation_id)
    return progress


def remember(sessions: dict[str, Session], entries: dict[str, Progress], key: str, session: Session) -> None:
    """Retain the most recently used conversations and protect pending turns."""

    sessions.pop(key, None)
    sessions[key] = session
    if len(sessions) <= MAX_SESSIONS:
        return
    busy = {p.conversation_id for p in entries.values() if p.finished_at is None}
    oldest = next(k for k in sessions if k not in busy)
    evicted = sessions.pop(oldest)
    if evicted.state_path:
        try:
            evicted.state_path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Expired decision state retained until shutdown.")
