"""Middleware that caps tool output size to prevent context window overflow.

When a tool returns a ToolMessage whose content exceeds ``max_chars``, this
middleware truncates it and appends a notice.  This acts as a safety net —
individual tools should also cap their own output, but this middleware
catches anything that slips through.

Typical context window budgets:
- MiniMax M2.7: ~240k chars (~60k tokens)
- Claude Opus 4.5: ~800k chars (~200k tokens)
- Codex: ~1.6M chars (~400k tokens)

A single tool call returning 50k chars can consume 25% of a small context
window.  This middleware prevents that.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from langchain.agents.middleware.types import AgentMiddleware
from langchain_core.messages import ToolMessage
from langgraph.types import Command

if TYPE_CHECKING:
    from langchain.agents.middleware.types import ToolCallRequest

logger = logging.getLogger(__name__)

# Default cap: ~4000 tokens ≈ 16000 chars.
# This is conservative; most models can handle more, but the research-agent
# may call 5-10 tools per session, and their outputs accumulate.
_DEFAULT_MAX_CHARS = 16_000


class ToolOutputCapMiddleware(AgentMiddleware):
    """Truncate tool outputs that exceed a character limit.

    Args:
        max_chars: Maximum characters per tool output. Defaults to 16000
            (~4000 tokens). Set via ``EVOSCIENTIST_TOOL_OUTPUT_CAP`` env var.
    """

    name = "tool_output_cap"

    def __init__(self, max_chars: int | None = None) -> None:
        import os

        if max_chars is not None:
            self._max_chars = max_chars
        else:
            env_val = os.environ.get("EVOSCIENTIST_TOOL_OUTPUT_CAP", "")
            self._max_chars = int(env_val) if env_val.isdigit() else _DEFAULT_MAX_CHARS

    def _cap(self, result: ToolMessage | Command[Any]) -> ToolMessage | Command[Any]:
        if not isinstance(result, ToolMessage):
            return result
        content = result.content
        if not isinstance(content, str) or len(content) <= self._max_chars:
            return result

        original_len = len(content)
        truncated = content[: self._max_chars]

        # Try to cut at the last markdown section boundary for cleaner output
        last_heading = truncated.rfind("\n## ")
        if last_heading > self._max_chars // 2:
            truncated = truncated[:last_heading]

        notice = (
            f"\n\n---\n**[OUTPUT TRUNCATED]** Original: {original_len} chars → "
            f"Kept: {len(truncated)} chars. "
            "Use more specific queries or mode='sections' to reduce output size."
        )
        logger.info(
            "Tool %r output truncated: %d → %d chars",
            result.name,
            original_len,
            len(truncated),
        )

        return ToolMessage(
            content=truncated + notice,
            tool_call_id=result.tool_call_id,
            name=result.name,
            status=result.status,
        )

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]],
    ) -> ToolMessage | Command[Any]:
        return self._cap(handler(request))

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command[Any]]],
    ) -> ToolMessage | Command[Any]:
        return self._cap(await handler(request))
