"""LangChain ChatModel that routes LLM calls through an MCP supervisor queue.

When an EvoScientist agent (e.g. Expert D) is configured with
    EVOSCIENTIST_AGENT_EXPERT_D_PROVIDER=supervisor-mcp
its chat model becomes this class. Each `.invoke(messages)` call pushes the
messages to the supervisor queue in the running MCP server process and
blocks until the supervisor (Claude Code) calls `answer_supervisor_request`.

Two deployment modes:
    - **In-process queue** (default): pipeline and MCP server share Python
      process. Queue is shared via module-level dict. Use when starting the
      agent with `evoscientist -m run ...` and the MCP server is hosted by
      the same CLI.
    - **HTTP queue** (set EVOSCIENTIST_SUPERVISOR_MCP_URL): pipeline pushes
      via HTTP to a remote MCP server. Blocking done via short-poll. Use
      when MCP server runs as a separate launchctl daemon.

For simplicity V147 supports in-process only; HTTP mode is a V148 follow-up.
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Any

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult

logger = logging.getLogger(__name__)


def _messages_to_payload(messages: list[BaseMessage]) -> list[dict[str, Any]]:
    """Serialize BaseMessage list to a plain dict list for the queue."""
    out = []
    for m in messages:
        role = getattr(m, "type", None) or m.__class__.__name__
        content = m.content
        # Normalize LangChain-internal types to OpenAI-like roles
        role_map = {
            "human": "user",
            "ai": "assistant",
            "system": "system",
            "tool": "tool",
        }
        role = role_map.get(role, role)
        entry: dict[str, Any] = {"role": role, "content": content}
        if hasattr(m, "tool_calls") and m.tool_calls:
            entry["tool_calls"] = m.tool_calls
        if hasattr(m, "tool_call_id") and m.tool_call_id:
            entry["tool_call_id"] = m.tool_call_id
        out.append(entry)
    return out


class MCPSupervisorChatModel(BaseChatModel):
    """ChatModel that forwards calls to a human supervisor via an MCP queue.

    Each invocation blocks until `answer_supervisor_request` is called from
    the MCP client (Claude Code, Cursor, etc.). Timeout defaults to 10
    minutes — override via EVOSCIENTIST_SUPERVISOR_MCP_TIMEOUT.
    """

    agent_name: str = "supervisor-agent"
    model_hint: str = "claude"
    timeout_sec: float = 600.0
    metadata_: dict[str, Any] = {}
    # V154: record bound tools so the supervisor sees them in metadata,
    # but human response is free-form text (no actual tool invocation).
    _bound_tools: list[Any] = []

    @property
    def _llm_type(self) -> str:
        return "supervisor-mcp"

    def bind_tools(
        self,
        tools: list[Any],
        *,
        tool_choice: Any = None,
        **kwargs: Any,
    ) -> "MCPSupervisorChatModel":
        """V154: no-op bind_tools — required by LangChain agent scaffolding.

        When a deepagents subagent is compiled, the framework calls
        `chat_model.bind_tools([...])` to attach the subagent's tools to the
        model. The default BaseChatModel.bind_tools raises NotImplementedError,
        which crashed every supervisor-mcp subagent at dispatch time.

        Our model routes LLM output to a human supervisor via MCP; the human
        writes free-form text, no tool calls. So we accept the tools list
        (record it in metadata so the supervisor knows what tools the agent
        *could* call), and return self. The human can describe intended tool
        usage in their response, and the downstream agent loop interprets
        plain text as the final turn.
        """
        # Shallow clone keeps LangChain happy; we still share queue state.
        new = self.__class__(
            agent_name=self.agent_name,
            model_hint=self.model_hint,
            timeout_sec=self.timeout_sec,
            metadata_=dict(self.metadata_),
        )
        tool_names = [getattr(t, "name", repr(t)) for t in (tools or [])]
        new._bound_tools = list(tools or [])
        new.metadata_["bound_tool_names"] = tool_names
        if tool_choice is not None:
            new.metadata_["tool_choice"] = str(tool_choice)
        return new

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        payload = _messages_to_payload(messages)
        request_id_hint = str(uuid.uuid4())[:8]
        metadata = dict(self.metadata_)
        metadata.setdefault("stop", stop)
        metadata.setdefault("request_hint", request_id_hint)

        logger.info(
            "MCPSupervisorChatModel: pushing request for agent=%s (messages=%d)",
            self.agent_name,
            len(payload),
        )

        # V148: HTTP bridge when URL env var is set; else in-process queue
        url = os.environ.get("EVOSCIENTIST_SUPERVISOR_MCP_URL", "").rstrip("/")
        try:
            if url:
                response = _http_push_and_wait(
                    url=url,
                    agent_name=self.agent_name,
                    messages=payload,
                    model_hint=self.model_hint,
                    metadata=metadata,
                    timeout_sec=self.timeout_sec,
                )
            else:
                from ..mcp_server import supervisor_queue as _sq

                response = _sq.push_request(
                    agent_name=self.agent_name,
                    messages=payload,
                    model_hint=self.model_hint,
                    metadata=metadata,
                    timeout_sec=self.timeout_sec,
                )
        except TimeoutError as exc:
            logger.error("MCPSupervisorChatModel timeout: %s", exc)
            return ChatResult(
                generations=[
                    ChatGeneration(
                        message=AIMessage(
                            content=(
                                "[MCP supervisor timeout — no human response within "
                                f"{self.timeout_sec:.0f}s. Proceeding with empty output.]"
                            )
                        )
                    )
                ]
            )

        content = response.get("content", "")
        ai_message = AIMessage(
            content=content,
            response_metadata={
                "model": response.get("model", "claude-code-via-mcp"),
                "supervisor_metadata": response.get("metadata", {}),
            },
        )
        return ChatResult(generations=[ChatGeneration(message=ai_message)])

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        import asyncio

        payload = _messages_to_payload(messages)
        metadata = dict(self.metadata_)
        metadata.setdefault("stop", stop)

        url = os.environ.get("EVOSCIENTIST_SUPERVISOR_MCP_URL", "").rstrip("/")
        try:
            if url:
                response = await asyncio.to_thread(
                    _http_push_and_wait,
                    url,
                    self.agent_name,
                    payload,
                    self.model_hint,
                    metadata,
                    self.timeout_sec,
                )
            else:
                from ..mcp_server import supervisor_queue as _sq

                response = await _sq.apush_request(
                    agent_name=self.agent_name,
                    messages=payload,
                    model_hint=self.model_hint,
                    metadata=metadata,
                    timeout_sec=self.timeout_sec,
                )
        except TimeoutError:
            return ChatResult(
                generations=[
                    ChatGeneration(
                        message=AIMessage(
                            content=(
                                "[MCP supervisor timeout — no human response within "
                                f"{self.timeout_sec:.0f}s. Proceeding with empty output.]"
                            )
                        )
                    )
                ]
            )

        content = response.get("content", "")
        ai_message = AIMessage(
            content=content,
            response_metadata={
                "model": response.get("model", "claude-code-via-mcp"),
                "supervisor_metadata": response.get("metadata", {}),
            },
        )
        return ChatResult(generations=[ChatGeneration(message=ai_message)])


def _http_push_and_wait(
    url: str,
    agent_name: str,
    messages: list[dict[str, Any]],
    model_hint: str,
    metadata: dict[str, Any],
    timeout_sec: float,
    poll_interval_ms: int = 5000,
) -> dict[str, Any]:
    """Bridge for MCPSupervisorChatModel when the MCP server is a separate process.

    Sends the request to <url>/queue/push, then long-polls /queue/poll until an
    answer arrives or timeout_sec elapses.
    """
    import time

    import httpx

    base = url.rstrip("/")
    with httpx.Client(timeout=max(30.0, poll_interval_ms / 1000.0 + 5)) as client:
        push = client.post(
            f"{base}/queue/push",
            json={
                "agent_name": agent_name,
                "messages": messages,
                "model_hint": model_hint,
                "metadata": metadata,
            },
        )
        push.raise_for_status()
        rid = push.json()["request_id"]

        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            # Cap server wait so we can also honour the overall deadline
            wait_ms = min(poll_interval_ms, int(remaining * 1000))
            r = client.get(
                f"{base}/queue/poll",
                params={"request_id": rid, "wait_ms": wait_ms},
            )
            if r.status_code == 200:
                return r.json()
            if r.status_code == 202:
                continue  # still pending, loop
            if r.status_code == 404:
                raise RuntimeError(
                    f"Supervisor MCP bridge lost request {rid}: {r.text}"
                )
            r.raise_for_status()

        raise TimeoutError(
            f"Supervisor MCP bridge timed out waiting for request {rid} "
            f"({timeout_sec:.0f}s)"
        )


def build_supervisor_mcp_chat_model(
    agent_name: str = "supervisor-agent",
    model_hint: str = "claude",
    timeout_sec: float | None = None,
) -> MCPSupervisorChatModel:
    """Factory for MCPSupervisorChatModel reading env defaults."""
    if timeout_sec is None:
        timeout_sec = float(
            os.environ.get("EVOSCIENTIST_SUPERVISOR_MCP_TIMEOUT", "600")
        )
    return MCPSupervisorChatModel(
        agent_name=agent_name,
        model_hint=model_hint,
        timeout_sec=timeout_sec,
    )
