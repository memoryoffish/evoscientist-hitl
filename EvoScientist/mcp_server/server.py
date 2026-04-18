"""EvoScientist HITL MCP server — HTTP (streamable) transport.

Exposes the run-inspector tools plus launch_run / reflect_run / promote_method
so that MCP-capable clients (Claude Code, Cursor, etc.) can drive the
EvoScientist research pipeline instead of relying on EvoScientist's own
planner-agent for ideation.

Typical use-case: Claude Code (or another strong model) proposes a research
topic; launch_run kicks off the Phase 1-5 pipeline; monitor via list_runs /
get_run_status / get_run_log_tail; inject CRITICAL guidance when the B-tier
planner drifts off-course; reflect + promote survivors when done.

Transport: streamable HTTP on localhost (default 8765). Run with:
    python -m EvoScientist.mcp_server
or:
    evoscientist mcp-server --host 127.0.0.1 --port 8765
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

# Import the existing run-inspector implementations and call their underlying
# functions directly — the @tool decorator wraps them for langchain use, which
# we don't want here. We'll re-expose with FastMCP's @mcp.tool() decorator.
from ..tools.run_inspector import (
    _compute_last_activity,
    _extract_new_notes,
    _read_run_status_json,
    _STUCK_THRESHOLD_SECONDS,
    _VALID_URGENCY,
)
from ..paths import RUNS_DIR as _RUNS_DIR, WORKSPACE_ROOT

mcp = FastMCP("evoscientist-hitl")

# =============================================================================
# Read-only monitoring tools
# =============================================================================


@mcp.tool()
def list_runs(limit: int = 20) -> list[dict[str, Any]]:
    """List all EvoScientist runs, most-recently-modified first.

    Each entry includes run_status (running/completed/crashed/stuck),
    current phase, age, artifact count, urgent-note status, and
    last_activity_age_s for stuck detection.
    """
    runs_dir = Path(_RUNS_DIR)
    if not runs_dir.exists():
        return []

    entries: list[dict[str, Any]] = []
    now_ts = datetime.now(UTC).timestamp()
    for child in runs_dir.iterdir():
        if not child.is_dir():
            continue
        artifacts_dir = child / "artifacts"
        artifact_count = 0
        if artifacts_dir.exists():
            for _, _, files in os.walk(artifacts_dir):
                artifact_count += len(files)

        run_status = _read_run_status_json(child)
        last_activity_ts = _compute_last_activity(child)
        activity_age_s = int(now_ts - last_activity_ts)
        status_val = run_status.get("status", "unknown")
        stuck = status_val == "running" and activity_age_s > _STUCK_THRESHOLD_SECONDS

        urgent_highest = ""
        urgent_pending = 0
        note_path = child / "supervisor-note.md"
        if note_path.exists():
            try:
                note_text = note_path.read_text(encoding="utf-8", errors="replace")
                seen_at = run_status.get("supervisor_note_seen_at", 0.0)
                unseen = _extract_new_notes(note_text, seen_at)
                if "[URGENCY: CRITICAL]" in unseen:
                    urgent_highest = "critical"
                    urgent_pending = unseen.count("[URGENCY: CRITICAL]")
                elif "[URGENCY: HIGH]" in unseen:
                    urgent_highest = "high"
                    urgent_pending = unseen.count("[URGENCY: HIGH]")
            except Exception:
                pass

        entries.append(
            {
                "run_name": child.name,
                "run_status": status_val,
                "stuck": stuck,
                "last_activity_age_s": activity_age_s,
                "phase": run_status.get("current_phase", "unknown"),
                "started_at": run_status.get("started_at", ""),
                "ended_at": run_status.get("ended_at", ""),
                "artifact_count": artifact_count,
                "has_supervisor_note": note_path.exists(),
                "urgent_pending": urgent_pending,
                "urgent_highest": urgent_highest,
            }
        )

    entries.sort(key=lambda e: e["last_activity_age_s"])
    return entries[:limit]


@mcp.tool()
def get_run_status(run_name: str) -> dict[str, Any]:
    """Get detailed status of a specific run: phase, artifact files, log tail."""
    run_dir = Path(_RUNS_DIR) / run_name
    if not run_dir.exists():
        return {"error": f"Run '{run_name}' not found"}

    artifacts_dir = run_dir / "artifacts"
    artifact_files: list[dict[str, Any]] = []
    if artifacts_dir.exists():
        for root, _, files in os.walk(artifacts_dir):
            rel_root = Path(root).relative_to(artifacts_dir)
            for f in sorted(files):
                fpath = Path(root) / f
                try:
                    stat = fpath.stat()
                except OSError:
                    continue
                size = stat.st_size
                size_s = (
                    f"{size}B"
                    if size < 1024
                    else (
                        f"{size / 1024:.1f}KB"
                        if size < 1024**2
                        else f"{size / 1024**2:.1f}MB"
                    )
                )
                artifact_files.append(
                    {
                        "path": str(rel_root / f),
                        "size": size_s,
                        "mtime": datetime.fromtimestamp(
                            stat.st_mtime, UTC
                        ).isoformat(),
                    }
                )

    run_status = _read_run_status_json(run_dir)
    supervisor_note = ""
    note_path = run_dir / "supervisor-note.md"
    if note_path.exists():
        supervisor_note = note_path.read_text(encoding="utf-8", errors="replace")

    log_tail = ""
    log_path = run_dir / "log.txt"
    if log_path.exists():
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        log_tail = "\n".join(lines[-20:])

    return {
        "run_name": run_name,
        "run_status": run_status.get("status", "unknown"),
        "phase": run_status.get("current_phase", "unknown"),
        "started_at": run_status.get("started_at", ""),
        "ended_at": run_status.get("ended_at", ""),
        "phase_log": run_status.get("phase_log", []),
        "last_heartbeat": run_status.get("last_heartbeat", ""),
        "pid": run_status.get("pid"),
        "artifact_files": artifact_files,
        "supervisor_note": supervisor_note,
        "log_tail": log_tail,
    }


@mcp.tool()
def read_run_artifact(run_name: str, filename: str) -> str:
    """Read a specific artifact file; truncated at 16000 chars.

    filename can be a relative path like 'topic-survey/summary.md'.
    Searches recursively under artifacts/ if not found directly.
    """
    run_dir = Path(_RUNS_DIR) / run_name
    if not run_dir.exists():
        return f"Error: Run '{run_name}' not found"

    artifacts_dir = run_dir / "artifacts"
    candidate = artifacts_dir / filename
    if not candidate.exists():
        candidate = run_dir / filename
    if not candidate.exists() and artifacts_dir.exists():
        matches = list(artifacts_dir.rglob(Path(filename).name))
        if matches:
            candidate = matches[0]

    if not candidate.exists():
        return f"Error: File '{filename}' not found in run '{run_name}'"

    content = candidate.read_text(encoding="utf-8", errors="replace")
    if len(content) > 16000:
        return (
            content[:16000]
            + f"\n\n[... truncated at 16000 chars, total {len(content)} chars ...]"
        )
    return content


@mcp.tool()
def get_run_log_tail(run_name: str, lines: int = 50) -> str:
    """Get the last N lines of a run's log.txt."""
    run_dir = Path(_RUNS_DIR) / run_name
    if not run_dir.exists():
        return f"Error: Run '{run_name}' not found"

    log_path = run_dir / "log.txt"
    if not log_path.exists():
        return f"No log.txt found for run '{run_name}'"

    content = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    tail = content[-lines:] if len(content) > lines else content
    return f"Log: {log_path}\n---\n" + "\n".join(tail)


# =============================================================================
# HITL intervention tools
# =============================================================================


@mcp.tool()
def inject_research_note(
    run_name: str, note: str, urgency: str = "normal"
) -> str:
    """Inject guidance into a running research session.

    urgency:
        - "normal" (default): surfaced at next phase boundary (~phase latency)
        - "high": surfaced before next LLM call via middleware (~seconds)
        - "critical": high + re-surfaces ALL pending unread notes +
          STOP AND READ banner that overrides current phase plan
    """
    if urgency not in _VALID_URGENCY:
        return f"Error: urgency must be one of {sorted(_VALID_URGENCY)}, got {urgency!r}"

    run_dir = Path(_RUNS_DIR) / run_name
    if not run_dir.exists():
        return f"Error: Run '{run_name}' not found"

    note_path = run_dir / "supervisor-note.md"
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    urgency_tag = "" if urgency == "normal" else f" [URGENCY: {urgency.upper()}]"
    header = f"\n\n---\n## Supervisor Note — {ts}{urgency_tag}\n\n"

    with open(note_path, "a", encoding="utf-8") as f:
        if note_path.stat().st_size == 0:
            f.write(f"# Supervisor Notes for run: {run_name}\n")
        f.write(header + note.strip() + "\n")

    if urgency == "critical":
        status_path = run_dir / ".run-status.json"
        if status_path.exists():
            try:
                data = json.loads(status_path.read_text(encoding="utf-8"))
                data["supervisor_note_seen_at"] = 0.0
                status_path.write_text(
                    json.dumps(data, indent=2), encoding="utf-8"
                )
            except Exception:
                pass

    latency = {
        "normal": "delivered at next phase boundary (~5-30 min depending on phase)",
        "high": "delivered before next LLM call (~seconds)",
        "critical": "delivered before next LLM call + re-surfaces all pending notes + STOP banner (~seconds)",
    }[urgency]
    return f"Note injected to {note_path}. Urgency={urgency}; {latency}."


# =============================================================================
# Pipeline lifecycle tools
# =============================================================================


@mcp.tool()
def launch_run(
    run_name: str,
    prompt: str,
    auto_approve: bool = True,
    background: bool = True,
) -> dict[str, Any]:
    """Launch a new EvoScientist research pipeline.

    Spawns `evoscientist -m run -n <run_name> --auto-approve --ui cli -p <prompt>`.
    By default runs in background (background=True) — returns immediately with PID
    so the caller can monitor via list_runs / get_run_status.

    Example:
        launch_run(
            run_name="speculative-decoding-v1",
            prompt="Survey speculative decoding for LLM inference, 2024-2026...",
        )
    """
    if not run_name.replace("-", "").replace("_", "").isalnum():
        return {"error": f"run_name must be alphanumeric (with - or _): {run_name!r}"}

    workspace = Path(WORKSPACE_ROOT)
    evoscientist_bin = workspace / ".venv" / "bin" / "evoscientist"
    if not evoscientist_bin.exists():
        return {
            "error": f"evoscientist CLI not found at {evoscientist_bin}. "
            "Ensure you're running the MCP server from the EvoScientist project root "
            "with .venv/ installed."
        }

    cmd = [str(evoscientist_bin), "-m", "run", "-n", run_name]
    if auto_approve:
        cmd.append("--auto-approve")
    cmd += ["--ui", "cli", "-p", prompt]

    logs_dir = workspace / "runs"
    logs_dir.mkdir(exist_ok=True)
    log_file = logs_dir / f"{run_name}-launch.log"

    if background:
        # Detach: new session, stdout/stderr to log file
        log_fh = open(log_file, "w", encoding="utf-8")
        proc = subprocess.Popen(
            cmd,
            cwd=str(workspace),
            stdout=log_fh,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {
            "run_name": run_name,
            "pid": proc.pid,
            "launch_log": str(log_file),
            "workdir": str(workspace / "runs" / run_name),
            "status": "launched",
            "hint": (
                f"Use list_runs / get_run_status('{run_name}') to monitor. "
                f"Use inject_research_note('{run_name}', '...', urgency='critical') "
                f"to steer mid-run."
            ),
        }

    # Foreground (blocking) — useful for testing
    result = subprocess.run(
        cmd,
        cwd=str(workspace),
        capture_output=True,
        text=True,
        timeout=3600,
    )
    return {
        "run_name": run_name,
        "returncode": result.returncode,
        "stdout_tail": result.stdout[-4000:] if result.stdout else "",
        "stderr_tail": result.stderr[-2000:] if result.stderr else "",
    }


@mcp.tool()
def reflect_run(run_name: str, write_memory: bool = True) -> str:
    """Extract lessons from a completed run and optionally append to ideation-memory.md.

    Reads killed-ideas.md (all sections: Crystallizer Kills, Critic Kills,
    Convergence Auto-Kill, Pre-Triage, Prior Art Discovered), surviving methods
    from crystallized-methods*.md (single or batched), and expert panel verdicts.

    Returns a human-readable summary.
    """
    workspace = Path(WORKSPACE_ROOT)
    evoscientist_bin = workspace / ".venv" / "bin" / "evoscientist"
    if not evoscientist_bin.exists():
        return f"Error: evoscientist CLI not found at {evoscientist_bin}"

    cmd = [str(evoscientist_bin), "runs", "reflect", run_name]
    if not write_memory:
        cmd.append("--no-write-memory")

    result = subprocess.run(
        cmd, cwd=str(workspace), capture_output=True, text=True, timeout=120
    )
    if result.returncode != 0:
        return f"Error: {result.stderr[:2000] or result.stdout[:2000]}"
    return result.stdout


@mcp.tool()
def promote_method(run_name: str, method_num: int | None = None) -> str:
    """List or promote a crystallized method to portfolio methods-library.md.

    Called without method_num: lists all methods in the run with ★ PASS marker.
    Called with method_num: appends that method's full content to methods-library.md.
    """
    workspace = Path(WORKSPACE_ROOT)
    evoscientist_bin = workspace / ".venv" / "bin" / "evoscientist"
    if not evoscientist_bin.exists():
        return f"Error: evoscientist CLI not found at {evoscientist_bin}"

    cmd = [str(evoscientist_bin), "runs", "promote", run_name]
    if method_num is not None:
        cmd.append(str(method_num))

    result = subprocess.run(
        cmd, cwd=str(workspace), capture_output=True, text=True, timeout=60
    )
    if result.returncode != 0:
        return f"Error: {result.stderr[:2000] or result.stdout[:2000]}"
    return result.stdout


# =============================================================================
# Supervisor-as-LLM queue (V147) — let the MCP client BE an EvoScientist agent
# =============================================================================

from . import supervisor_queue as _sq


@mcp.tool()
def pending_supervisor_requests() -> list[dict[str, Any]]:
    """List pending supervisor-as-LLM requests waiting for the client to answer.

    When a pipeline agent is configured with provider=supervisor-mcp, its LLM
    calls are routed to this queue. This tool returns summaries so the MCP
    client (e.g., Claude Code) can pick one to handle.

    Returns a list sorted by age (oldest first). Each entry contains:
        request_id, agent_name, model_hint, created_at, age_s, message_count,
        metadata (phase, run_name, etc. if supplied by caller).

    To see the full messages for a request, call `get_supervisor_request`.
    To answer, call `answer_supervisor_request`.
    """
    return _sq.list_pending()


@mcp.tool()
def get_supervisor_request(request_id: str) -> dict[str, Any]:
    """Fetch full message list + metadata for a pending supervisor request."""
    req = _sq.get_request(request_id)
    if req is None:
        return {"error": f"request {request_id} not pending"}
    return req


@mcp.tool()
def answer_supervisor_request(request_id: str, content: str) -> dict[str, Any]:
    """Submit your response to a supervisor-as-LLM request.

    Unblocks the waiting pipeline agent immediately. After this call, the
    request disappears from the pending queue; if the agent had already
    timed out, this is a no-op and returns an error.

    Args:
        request_id: ID from `pending_supervisor_requests()`
        content: Your response text — this becomes the agent's LLM output
    """
    return _sq.answer_request(request_id, content, model="claude-code-via-mcp")


@mcp.tool()
def cancel_supervisor_request(request_id: str) -> dict[str, Any]:
    """Cancel a pending request — the waiting agent receives an empty response.

    Use when you intentionally want the pipeline agent to proceed with nothing
    (treat the LLM call as a no-op).
    """
    return _sq.cancel_request(request_id)


# =============================================================================
# HTTP bridge for cross-process supervisor-mcp (V148)
# =============================================================================
# Plain REST endpoints so MCPSupervisorChatModel running in a SEPARATE process
# (e.g. the evoscientist pipeline subprocess) can push requests and poll for
# answers without speaking the MCP protocol itself. The MCP tools above still
# drive the same queue, so Claude Code's view is identical to in-process mode.

try:
    from starlette.requests import Request
    from starlette.responses import JSONResponse

    @mcp.custom_route("/queue/push", methods=["POST"])
    async def _bridge_push(request: "Request") -> "JSONResponse":
        """Accept a supervisor-mcp request from a pipeline subprocess.

        Body JSON: {agent_name, messages, model_hint?, metadata?, timeout_sec?}
        Returns immediately with {request_id}. The caller then polls /queue/poll.
        Actual blocking wait happens in the caller; the server keeps request
        state in the in-process queue where the MCP tools can see it.
        """
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "invalid JSON"}, status_code=400)

        agent_name = body.get("agent_name", "unknown")
        messages = body.get("messages", [])
        model_hint = body.get("model_hint", "claude")
        metadata = body.get("metadata") or {}

        # Enqueue WITHOUT blocking — register state and return request_id.
        import threading
        import time
        import uuid

        rid = str(uuid.uuid4())[:12]
        req = {
            "request_id": rid,
            "agent_name": agent_name,
            "messages": messages,
            "model_hint": model_hint,
            "created_at": time.time(),
            "metadata": metadata,
        }
        event = threading.Event()
        with _sq._state_lock:
            _sq._pending[rid] = req
            _sq._events[rid] = event
        _sq._persist_pending()
        return JSONResponse({"request_id": rid})

    @mcp.custom_route("/queue/poll", methods=["GET"])
    async def _bridge_poll(request: "Request") -> "JSONResponse":
        """Poll for the answer to a previously-pushed request.

        Query: ?request_id=abc123&wait_ms=1000
        Returns:
            - 200 {content, model, metadata, answered_at} when answered
            - 202 {status: "pending", age_s} when still waiting
            - 404 {error} when request_id unknown (either never existed or
              already consumed)
        """
        rid = request.query_params.get("request_id", "")
        if not rid:
            return JSONResponse({"error": "request_id required"}, status_code=400)

        try:
            wait_ms = int(request.query_params.get("wait_ms", "0"))
        except ValueError:
            wait_ms = 0

        import asyncio
        import time

        with _sq._state_lock:
            event = _sq._events.get(rid)
            is_pending = rid in _sq._pending
            already_answered = rid in _sq._responses

        if not is_pending and not already_answered:
            return JSONResponse(
                {"error": f"request_id {rid} not found"}, status_code=404
            )

        # If still pending, wait up to wait_ms for an answer
        if is_pending and event is not None and wait_ms > 0:
            # Translate threading.Event.wait to asyncio-friendly
            await asyncio.to_thread(event.wait, wait_ms / 1000.0)

        with _sq._state_lock:
            if rid in _sq._responses:
                resp = _sq._responses.pop(rid)
                _sq._events.pop(rid, None)
                _sq._persist_pending_unlocked() if hasattr(
                    _sq, "_persist_pending_unlocked"
                ) else None
                return JSONResponse(resp)
            # still pending
            if rid in _sq._pending:
                age_s = int(time.time() - _sq._pending[rid]["created_at"])
                return JSONResponse(
                    {"status": "pending", "age_s": age_s, "request_id": rid},
                    status_code=202,
                )

        return JSONResponse({"error": "unknown state"}, status_code=500)

    @mcp.custom_route("/queue/health", methods=["GET"])
    async def _bridge_health(request: "Request") -> "JSONResponse":
        with _sq._state_lock:
            pending_count = len(_sq._pending)
            pending_responses = len(_sq._responses)
        return JSONResponse(
            {
                "ok": True,
                "pending_requests": pending_count,
                "pending_responses": pending_responses,
            }
        )

except ImportError:  # starlette not installed — skip bridge
    pass


# =============================================================================
# Server entrypoint
# =============================================================================


def main() -> None:
    """Start the HTTP (streamable) MCP server."""
    import argparse

    parser = argparse.ArgumentParser(description="EvoScientist HITL MCP server")
    parser.add_argument(
        "--host", default=os.environ.get("EVOSCIENTIST_MCP_HOST", "127.0.0.1")
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("EVOSCIENTIST_MCP_PORT", "8765")),
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="http",
        help="MCP transport: http (streamable) or stdio",
    )
    args = parser.parse_args()

    if args.transport == "stdio":
        mcp.run(transport="stdio")
        return

    # FastMCP.run with streamable-http transport. Older versions of mcp may use
    # "sse" as the key; newer ones use "streamable-http". Try both.
    mcp.settings.host = args.host
    mcp.settings.port = args.port
    try:
        mcp.run(transport="streamable-http")
    except Exception as exc:  # noqa: BLE001
        print(
            f"streamable-http failed ({exc}); falling back to sse",
            file=sys.stderr,
        )
        mcp.run(transport="sse")


if __name__ == "__main__":
    main()
