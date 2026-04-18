"""In-memory supervisor request queue with file-backed persistence.

When a pipeline agent uses provider=supervisor-mcp, its LLM call is routed
through this queue. Claude Code (or another MCP client) pulls pending
requests, generates a response, and pushes the answer back. The agent
unblocks and continues.

Design:
    - Each request has a unique ID, the serialized message list, and an
      asyncio.Event signaling completion.
    - Agents call `push_request()` and await `wait_for_response(request_id)`.
    - MCP client tools `pending_requests()` and `answer_request(id, content)`
      drain the queue and unblock waiters.
    - State is mirrored to `runs/supervisor-queue.json` for crash recovery
      and cross-process debugging (server subprocess vs pipeline subprocess).
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Singleton queue state
_state_lock = threading.Lock()
_pending: dict[str, dict[str, Any]] = {}
_responses: dict[str, dict[str, Any]] = {}
_events: dict[str, threading.Event] = {}


@dataclass
class SupervisorRequest:
    request_id: str
    agent_name: str
    messages: list[dict[str, Any]]
    model_hint: str
    created_at: float
    metadata: dict[str, Any] = field(default_factory=dict)


def push_request(
    agent_name: str,
    messages: list[dict[str, Any]],
    model_hint: str = "claude",
    metadata: dict[str, Any] | None = None,
    timeout_sec: float = 600.0,
) -> dict[str, Any]:
    """Enqueue a request from a pipeline agent and block until answered.

    Returns the response dict {content: str, model: str, ...} written by
    `answer_request()`.

    Raises TimeoutError if no answer arrives within `timeout_sec`.
    """
    rid = str(uuid.uuid4())[:12]
    req = {
        "request_id": rid,
        "agent_name": agent_name,
        "messages": messages,
        "model_hint": model_hint,
        "created_at": time.time(),
        "metadata": metadata or {},
    }
    event = threading.Event()
    with _state_lock:
        _pending[rid] = req
        _events[rid] = event
    _persist_pending()

    # Wait for Claude Code to respond
    got = event.wait(timeout=timeout_sec)
    if not got:
        with _state_lock:
            _pending.pop(rid, None)
            _events.pop(rid, None)
        _persist_pending()
        raise TimeoutError(
            f"supervisor-mcp: no response for request {rid} within {timeout_sec:.0f}s"
        )

    with _state_lock:
        resp = _responses.pop(rid, {"content": "", "error": "no response recorded"})
        _events.pop(rid, None)
    _persist_pending()
    return resp


def list_pending() -> list[dict[str, Any]]:
    """Return summaries of currently-pending requests."""
    with _state_lock:
        return [
            {
                "request_id": r["request_id"],
                "agent_name": r["agent_name"],
                "model_hint": r["model_hint"],
                "created_at": r["created_at"],
                "age_s": int(time.time() - r["created_at"]),
                "message_count": len(r["messages"]),
                "metadata": r.get("metadata", {}),
            }
            for r in sorted(_pending.values(), key=lambda x: x["created_at"])
        ]


def get_request(request_id: str) -> dict[str, Any] | None:
    """Return the full request payload (including messages) for review."""
    with _state_lock:
        req = _pending.get(request_id)
        return dict(req) if req else None


def answer_request(
    request_id: str,
    content: str,
    model: str = "claude-code-via-mcp",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record the supervisor's response and wake the waiting pipeline agent."""
    with _state_lock:
        if request_id not in _pending:
            return {
                "error": f"request {request_id} not pending "
                f"(already answered, expired, or never existed)"
            }
        _responses[request_id] = {
            "content": content,
            "model": model,
            "metadata": metadata or {},
            "answered_at": time.time(),
        }
        _pending.pop(request_id, None)
        event = _events.get(request_id)
    if event is not None:
        event.set()
    _persist_pending()
    return {"request_id": request_id, "status": "answered"}


def cancel_request(request_id: str) -> dict[str, Any]:
    """Cancel a pending request; the waiting agent gets an empty response."""
    with _state_lock:
        if request_id not in _pending:
            return {"error": f"request {request_id} not pending"}
        _responses[request_id] = {
            "content": "",
            "model": "cancelled",
            "cancelled": True,
            "answered_at": time.time(),
        }
        _pending.pop(request_id, None)
        event = _events.get(request_id)
    if event is not None:
        event.set()
    _persist_pending()
    return {"request_id": request_id, "status": "cancelled"}


# --- Persistence -----------------------------------------------------------

_QUEUE_FILE: Path | None = None


def _queue_file() -> Path:
    global _QUEUE_FILE
    if _QUEUE_FILE is None:
        from ..paths import WORKSPACE_ROOT

        p = Path(WORKSPACE_ROOT) / "runs" / "supervisor-queue.json"
        p.parent.mkdir(exist_ok=True)
        _QUEUE_FILE = p
    return _QUEUE_FILE


def _persist_pending() -> None:
    try:
        snapshot = list_pending()
        _queue_file().write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    except Exception:
        pass


# --- Asyncio-compatible wrapper -------------------------------------------


async def apush_request(
    agent_name: str,
    messages: list[dict[str, Any]],
    model_hint: str = "claude",
    metadata: dict[str, Any] | None = None,
    timeout_sec: float = 600.0,
) -> dict[str, Any]:
    """Async variant — runs the blocking wait in a thread."""
    return await asyncio.to_thread(
        push_request, agent_name, messages, model_hint, metadata, timeout_sec
    )
