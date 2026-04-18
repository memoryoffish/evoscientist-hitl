"""Middleware that enforces subagent dispatch for mandatory phases.

Problem (diagnosed in V149):
    deep-survey SKILL.md says "Send to questioner-agent" for Phase 2.5, but
    the main agent interprets that loosely and writes `questions.md` inline
    using its OWN model — completely bypassing the `EVOSCIENTIST_AGENT_QUESTIONER_*`
    configuration (including `supervisor-mcp` routing to Claude Code).

Fix:
    Intercept `write_file` / `edit_file` tool calls whose target path matches
    a PROTECTED pattern. If the caller is the main agent (detected by the
    absence of an `in_subagent` marker in state), reject the write with a
    concrete error telling the agent to use `task(subagent_type="...")`.

    Sub-agents themselves do NOT share this middleware (they have their own
    compiled graphs). So when `task(subagent_type="questioner-agent")`
    fires, the subagent writes `questions.md` freely.

    Implementation detail: we detect "main-agent context" by checking for
    a state key `__in_subagent__`. This is not set by default in deepagents,
    so middleware attached only to the main agent graph treats every call
    as main-agent. Subagents receive middleware via a separate injection
    path (`_inject_subagent_middleware` in EvoScientist.py). We register
    this middleware ONLY on the main agent's list — subagents never see it.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from langchain.agents.middleware.types import AgentMiddleware
from langchain_core.messages import ToolMessage
from langgraph.types import Command

if TYPE_CHECKING:
    from langchain.agents.middleware.types import ToolCallRequest

logger = logging.getLogger(__name__)

# Artifact paths that can ONLY be written by a specific subagent.
# Pattern: (regex on the file path, required subagent name).
#
# DESIGN NOTE (V151): patterns guard DIRECTORIES AND FILE-STEMS, not just
# exact filenames. Earlier (V150) we used `.*/questions\.md$` and discovered
# the main agent simply renamed its output to `iterations/questioner-output.md`
# to bypass the gate. The broader patterns below catch common synonyms
# (question/questioner/sketches/ideas) and entire subagent-owned directories.
_PROTECTED_ARTIFACTS: list[tuple[re.Pattern[str], str]] = [
    # Phase 2.5 questioner: any file whose basename or path mentions
    # question(s)/questioner/sketches/ideas AND ends in .md or .json
    (
        re.compile(
            r".*/(questions?|questioner|questioner-output|method-sketches?|ideas?)(\.md|\.json|-[^/]+\.md)$",
            re.IGNORECASE,
        ),
        "questioner-agent",
    ),
    # Phase 3 crystallizer: anything under crystallized-methods* or named
    # crystallized-methods*.md (covers batched + per-iteration variants)
    (
        re.compile(
            r".*/(crystallized-methods|crystallized-output|method-crystals?)(-batch\d+|-iter\d+|-v\d+)?\.md$",
            re.IGNORECASE,
        ),
        "method-crystallizer-agent",
    ),
    # Phase 3 critic: any file inside critic-reviews/ OR named critic-*.md
    (
        re.compile(
            r".*/(critic-reviews?/[^/]+\.md|critic(-\d+|-iter\d+|-final)?\.md|critic-output\.md)$",
            re.IGNORECASE,
        ),
        "critic-agent",
    ),
    # Phase 3.5 expert panel: anything under expert-reviews?/ or matching
    # expert-(a|b|c|d|panel)* variants
    (
        re.compile(
            r".*/(expert-reviews?/[^/]+\.md|expert-(a|b|c|d|panel)[^/]*\.md|expert-panel-review(-revised)?\.md)$",
            re.IGNORECASE,
        ),
        "expert-panel-agent",  # any of the 4 experts OR the aggregator
    ),
    # Phase 4.5 explainer: summary-plain / plain-english explainer
    # MUST come before the broader `summary` pattern below, otherwise
    # `summary-plain.md` would be matched first by the writing-agent rule.
    (
        re.compile(
            r".*/(summary-plain|explainer-output|plain-summary|mechanism-explainer)(\.md|-[^/]+\.md)$",
            re.IGNORECASE,
        ),
        "explainer-agent",
    ),
    # Phase 4 writing agent: final summary / report (non-plain variants)
    (
        re.compile(
            r".*/(summary|report|experiment-report|final-report)(\.md|-[^/]+\.md)$",
            re.IGNORECASE,
        ),
        "writing-agent",
    ),
]

# Per-subagent alternate names / families that also satisfy the gate.
# e.g., any of expert-a/b/c/d-agent can write expert-reviews files (V151).
_AGENT_ALIASES: dict[str, set[str]] = {
    "expert-panel-agent": {
        "expert-panel-agent",
        "expert-a-agent",
        "expert-b-agent",
        "expert-c-agent",
        "expert-d-agent",
    },
}

# Tool names that can write files (covers deepagents + common variants)
_FILE_WRITE_TOOLS = {"write_file", "edit_file", "create_file"}


class PhaseGateMiddleware(AgentMiddleware):
    """Reject main-agent writes to artifacts reserved for specific subagents.

    Emits a helpful error message with the exact `task(subagent_type=...)`
    call the agent should make instead.
    """

    name = "phase_gate"

    def _check_request(
        self, request: "ToolCallRequest"
    ) -> ToolMessage | Command[Any] | None:
        """Return a blocking ToolMessage if the call violates a phase gate, else None."""
        tool_name = request.tool_call.get("name", "")
        if tool_name not in _FILE_WRITE_TOOLS:
            return None

        # Extract the target file path (different tools use different arg names)
        args = request.tool_call.get("args") or {}
        path = (
            args.get("file_path")
            or args.get("path")
            or args.get("file")
            or args.get("filename")
            or ""
        )
        if not path:
            return None

        for pattern, required_agent in _PROTECTED_ARTIFACTS:
            if not pattern.search(path):
                continue
            # Gate applies. Build the rejection message.
            logger.warning(
                "PhaseGate: blocked direct write to %s; requires %s",
                path,
                required_agent,
            )
            # Accepted agent list for the error message (some slots accept
            # multiple subagents — e.g., any expert-*-agent for expert-reviews).
            accepted = _AGENT_ALIASES.get(required_agent, {required_agent})
            accepted_list = ", ".join(f'"{a}"' for a in sorted(accepted))
            guidance = (
                f"❌ REFUSED: `{tool_name}` was called directly on a protected artifact.\n\n"
                f"  Path: {path}\n"
                f"  This file can ONLY be written by one of: {accepted_list}\n"
                f"  so that its per-agent model configuration "
                f"(EVOSCIENTIST_AGENT_<NAME>_*) takes effect — including\n"
                f"  supervisor-mcp routing to a human-in-the-loop.\n\n"
                f"  Required action — delegate via the `task` tool:\n"
                f"      task(\n"
                f"        subagent_type=\"{required_agent}\",\n"
                f"        description=\"<full task description with required context>\"\n"
                f"      )\n\n"
                f"  DO NOT rename the output path to bypass the gate.\n"
                f"  The gate matches: questions/questioner/sketches, crystallized-methods,\n"
                f"  critic-reviews, expert-reviews, summary, report, summary-plain —\n"
                f"  and all common variants. If your desired filename matches any of\n"
                f"  these patterns, you MUST delegate."
            )
            return ToolMessage(
                content=guidance,
                tool_call_id=request.tool_call.get("id", ""),
                name=tool_name,
                status="error",
            )
        return None

    def wrap_tool_call(
        self,
        request: "ToolCallRequest",
        handler: Callable[["ToolCallRequest"], ToolMessage | Command[Any]],
    ) -> ToolMessage | Command[Any]:
        blocked = self._check_request(request)
        if blocked is not None:
            return blocked
        return handler(request)

    async def awrap_tool_call(
        self,
        request: "ToolCallRequest",
        handler: Callable[["ToolCallRequest"], Awaitable[ToolMessage | Command[Any]]],
    ) -> ToolMessage | Command[Any]:
        blocked = self._check_request(request)
        if blocked is not None:
            return blocked
        return await handler(request)
