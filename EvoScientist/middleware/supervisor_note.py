"""Middleware that surfaces new supervisor notes on every LLM call.

Without this middleware, supervisor notes only reach the main agent when
``report_phase`` is called (phase boundaries). Long phases (e.g. Phase 3
Critic Loop) can run 15+ minutes with no phase transition, making CRITICAL
urgency notes useless.

This middleware hooks ``before_model`` and reads
``{active_workspace}/supervisor-note.md``. When new notes exist since the
watermark stored in ``.run-status.json:supervisor_note_seen_at``, a
SystemMessage carrying the note content is appended to the conversation
state before the next LLM call. The watermark is advanced atomically so
the note is injected exactly once.

Latency guarantee: at most one LLM-call worth of delay (seconds), vs.
one phase worth (minutes) before this middleware.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from langchain.agents.middleware.types import AgentMiddleware
from langchain_core.messages import HumanMessage
from langgraph.runtime import Runtime

logger = logging.getLogger(__name__)


class SupervisorNoteMiddleware(AgentMiddleware):
    """Inject new supervisor notes into the conversation on every LLM call.

    Notes of any urgency (normal / high / critical) are surfaced, but the
    system message format adapts to the highest urgency detected in the
    new block. HIGH and CRITICAL get prominent banners; normal uses the
    same gentle wording as ``report_phase``.
    """

    name = "supervisor_note"

    def before_model(
        self,
        state: Any,
        runtime: Runtime,
    ) -> dict[str, Any] | None:
        return self._check_and_inject(state)

    async def abefore_model(
        self,
        state: Any,
        runtime: Runtime,
    ) -> dict[str, Any] | None:
        return self._check_and_inject(state)

    def _check_and_inject(self, state: Any) -> dict[str, Any] | None:
        try:
            from ..paths import _active_workspace
        except Exception:
            return None

        workspace = _active_workspace
        if not workspace:
            return None

        note_path = workspace / "supervisor-note.md"
        status_path = workspace / ".run-status.json"
        if not note_path.exists():
            return None

        # Load status and watermark
        status_data: dict[str, Any] = {}
        if status_path.exists():
            try:
                status_data = json.loads(status_path.read_text(encoding="utf-8"))
            except Exception:
                status_data = {}

        last_seen = float(status_data.get("supervisor_note_seen_at", 0.0))
        try:
            note_mtime = note_path.stat().st_mtime
        except OSError:
            return None

        if note_mtime <= last_seen:
            return None  # nothing new

        # Extract new sections
        try:
            from ..tools.run_inspector import _extract_new_notes
        except Exception:
            return None

        try:
            raw = note_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return None

        new_notes = _extract_new_notes(raw, last_seen)
        if not new_notes.strip():
            # Advance watermark anyway so we don't keep re-checking the same file
            self._advance_watermark(status_path, status_data, note_mtime)
            return None

        # Determine highest urgency in the new block
        if "[URGENCY: CRITICAL]" in new_notes:
            banner_top = "🚨 🚨 🚨  CRITICAL SUPERVISOR NOTES — STOP AND READ  🚨 🚨 🚨"
            trailer = (
                "CRITICAL-urgency notes OVERRIDE the current plan. Before your next "
                "tool call, revise your approach to address the supervisor's concerns. "
                "If the guidance conflicts with current work, the supervisor's instruction wins."
            )
        elif "[URGENCY: HIGH]" in new_notes:
            banner_top = "⚠ ⚠ ⚠  HIGH-URGENCY SUPERVISOR NOTES  ⚠ ⚠ ⚠"
            trailer = (
                "HIGH-urgency notes mean the supervisor has identified a correction "
                "that should be applied before continuing. Adjust your plan and acknowledge "
                "in your reasoning."
            )
        else:
            banner_top = "── ⚠ NEW SUPERVISOR NOTES (read carefully before continuing) ──"
            trailer = (
                "These notes were injected by a human supervisor while this run was active. "
                "Incorporate the guidance into your current work."
            )

        # NB: Anthropic's chat binding disallows non-consecutive SystemMessages,
        # so we deliver the note as a HumanMessage with a distinctive banner the
        # model will treat as out-of-band supervisor input.
        msg_content = (
            f"[SUPERVISOR OUT-OF-BAND MESSAGE — read before responding]\n"
            f"{banner_top}\n{new_notes.strip()}\n── end of supervisor notes ──\n\n{trailer}"
        )
        logger.info(
            "SupervisorNoteMiddleware: injecting %d chars of new notes (mtime %.0f > seen %.0f)",
            len(msg_content),
            note_mtime,
            last_seen,
        )

        # Advance the watermark so the same notes don't re-fire next call
        self._advance_watermark(status_path, status_data, note_mtime)

        messages = state.get("messages", []) if isinstance(state, dict) else []
        return {"messages": messages + [HumanMessage(content=msg_content)]}

    @staticmethod
    def _advance_watermark(
        status_path: Path,
        status_data: dict[str, Any],
        new_ts: float,
    ) -> None:
        try:
            status_data["supervisor_note_seen_at"] = new_ts
            status_path.write_text(json.dumps(status_data, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.debug("SupervisorNoteMiddleware: could not advance watermark: %s", exc)
