"""Utility functions for EvoScientist.

This module primarily contains helpers for displaying messages and prompts in
notebooks, and lightweight configuration loaders used by the agent runtime.
"""

import json
import logging
from pathlib import Path
from typing import Any

import yaml
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

logger = logging.getLogger(__name__)
console = Console()


def format_message_content(message):
    """Convert message content to displayable string.

    Args:
        message: A LangChain message object with content attribute.

    Returns:
        Formatted string representation of the message content.
    """
    parts = []
    tool_calls_processed = False

    # Handle main content
    if isinstance(message.content, str):
        parts.append(message.content)
    elif isinstance(message.content, list):
        # Handle complex content like tool calls (Anthropic format)
        for item in message.content:
            if item.get("type") == "text":
                parts.append(item["text"])
            elif item.get("type") == "tool_use":
                parts.append(f"\n🔧 Tool Call: {item['name']}")
                parts.append(f"   Args: {json.dumps(item['input'], indent=2)}")
                parts.append(f"   ID: {item.get('id', 'N/A')}")
                tool_calls_processed = True
    else:
        parts.append(str(message.content))

    # Handle tool calls attached to the message (OpenAI format) - only if not already processed
    if (
        not tool_calls_processed
        and hasattr(message, "tool_calls")
        and message.tool_calls
    ):
        for tool_call in message.tool_calls:
            parts.append(f"\n🔧 Tool Call: {tool_call['name']}")
            parts.append(f"   Args: {json.dumps(tool_call['args'], indent=2)}")
            parts.append(f"   ID: {tool_call['id']}")

    return "\n".join(parts)


def format_messages(messages):
    """Format and display a list of messages with Rich formatting.

    Args:
        messages: List of LangChain message objects to display.
    """
    for m in messages:
        msg_type = m.__class__.__name__.replace("Message", "")
        content = format_message_content(m)

        if msg_type == "Human":
            console.print(Panel(content, title="🧑 Human", border_style="blue"))
        elif msg_type == "Ai":
            console.print(Panel(content, title="🤖 Assistant", border_style="green"))
        elif msg_type == "Tool":
            console.print(Panel(content, title="🔧 Tool Output", border_style="yellow"))
        else:
            console.print(Panel(content, title=f"📝 {msg_type}", border_style="white"))


def show_prompt(prompt_text: str, title: str = "Prompt", border_style: str = "blue"):
    """Display a prompt with rich formatting and XML tag highlighting.

    Args:
        prompt_text: The prompt string to display
        title: Title for the panel (default: "Prompt")
        border_style: Border color style (default: "blue")
    """
    # Create a formatted display of the prompt
    formatted_text = Text(prompt_text)
    formatted_text.highlight_regex(r"<[^>]+>", style="bold blue")  # Highlight XML tags
    formatted_text.highlight_regex(
        r"##[^#\n]+", style="bold magenta"
    )  # Highlight headers
    formatted_text.highlight_regex(
        r"###[^#\n]+", style="bold cyan"
    )  # Highlight sub-headers

    # Display in a panel for better presentation
    console.print(
        Panel(
            formatted_text,
            title=f"[bold green]{title}[/bold green]",
            border_style=border_style,
            padding=(1, 2),
        )
    )


def _parse_agent_model_spec(spec: str) -> tuple[str, str | None]:
    """Parse a model spec like 'minimax-m2.7:minimax' into (model, provider).

    If no colon, returns (model, None) — provider will be auto-detected.
    """
    if ":" in spec:
        model, provider = spec.rsplit(":", 1)
        return model.strip(), provider.strip() or None
    return spec.strip(), None


def _agent_env_prefix(agent_name: str) -> str:
    """Build env-var prefix for a given agent.

    `critic-agent` → `EVOSCIENTIST_AGENT_CRITIC`
    `method-crystallizer-agent` → `EVOSCIENTIST_AGENT_METHOD_CRYSTALLIZER`
    The trailing `_AGENT` suffix is stripped so env vars read naturally.
    """
    name = agent_name.upper().replace("-", "_")
    if name.endswith("_AGENT"):
        name = name[: -len("_AGENT")]
    return f"EVOSCIENTIST_AGENT_{name}"


def _read_agent_env_overrides(agent_name: str) -> dict[str, str]:
    """Read per-agent env vars: MODEL, PROVIDER, API_KEY, BASE_URL.

    Returns a dict with only the keys that have non-empty values.
    """
    import os as _os

    prefix = _agent_env_prefix(agent_name)
    result: dict[str, str] = {}
    for suffix in ("MODEL", "PROVIDER", "API_KEY", "BASE_URL"):
        val = _os.environ.get(f"{prefix}_{suffix}", "").strip()
        if val:
            result[suffix.lower()] = val
    return result


def _resolve_model_for_agent(
    agent_name: str,
    yaml_model: str | None,
    model_overrides: dict[str, Any],
    worker_model: str,
    worker_provider: str,
    worker_agents: set[str],
    model_cache: dict[str, Any],
) -> Any | None:
    """Resolve a model instance for a subagent.

    Priority (highest to lowest):
        1. Per-agent env vars: ``EVOSCIENTIST_AGENT_<NAME>_{MODEL,PROVIDER,API_KEY,BASE_URL}``
           — each agent can use a different provider + endpoint + key. Only MODEL is required
           to trigger this path; other fields default (provider from model registry, key/url from
           provider env var).
        2. ``agent_models`` config: per-agent override as JSON dict. Each value is either a
           ``"model:provider"`` string (legacy) or a dict
           ``{"model": "...", "provider": "...", "api_key": "...", "base_url": "..."}``.
        3. ``worker_model`` config: applies to worker_agents (code-agent, debug-agent).
        4. ``model`` field in subagent.yaml.
        5. None — inherits the main agent's model.

    Returns a BaseChatModel instance or None (inherit main model).
    """
    from .llm import get_chat_model

    # 1. Per-agent env vars (highest — operator intent in .env wins)
    env_overrides = _read_agent_env_overrides(agent_name)
    if env_overrides.get("model"):
        cache_key = f"env:{agent_name}:{env_overrides.get('model')}:{env_overrides.get('provider','')}:{env_overrides.get('base_url','')}"
        if cache_key not in model_cache:
            extra: dict[str, Any] = {}
            if env_overrides.get("api_key"):
                extra["api_key"] = env_overrides["api_key"]
            if env_overrides.get("base_url"):
                extra["base_url"] = env_overrides["base_url"]
            # V149: forward agent_name so supervisor-mcp provider tags the queue
            # with the correct agent (e.g. "questioner-agent" instead of the
            # generic "supervisor-agent" fallback).
            if env_overrides.get("provider") == "supervisor-mcp":
                extra["agent_name"] = agent_name
            model_cache[cache_key] = get_chat_model(
                model=env_overrides["model"],
                provider=env_overrides.get("provider") or None,
                **extra,
            )
        return model_cache[cache_key]

    # 2. Per-agent override from agent_models JSON config
    if agent_name in model_overrides:
        spec = model_overrides[agent_name]
        # Support dict form: {"model": "...", "provider": "...", "api_key": "...", "base_url": "..."}
        if isinstance(spec, dict):
            cache_key = f"override-dict:{agent_name}:{sorted(spec.items())}"
            if cache_key not in model_cache:
                extra = {}
                if spec.get("api_key"):
                    extra["api_key"] = spec["api_key"]
                if spec.get("base_url"):
                    extra["base_url"] = spec["base_url"]
                model_cache[cache_key] = get_chat_model(
                    model=spec.get("model"),
                    provider=spec.get("provider") or None,
                    **extra,
                )
            return model_cache[cache_key]
        # Legacy string form: "model:provider"
        cache_key = f"override:{spec}"
        if cache_key not in model_cache:
            model, provider = _parse_agent_model_spec(str(spec))
            model_cache[cache_key] = get_chat_model(model=model, provider=provider)
        return model_cache[cache_key]

    # 3. Worker model for code/debug agents
    if worker_model and agent_name in worker_agents:
        cache_key = f"worker:{worker_model}:{worker_provider}"
        if cache_key not in model_cache:
            model_cache[cache_key] = get_chat_model(
                model=worker_model,
                provider=worker_provider or None,
            )
        return model_cache[cache_key]

    # 4. Model from YAML
    if yaml_model:
        cache_key = f"yaml:{yaml_model}"
        if cache_key not in model_cache:
            model, provider = _parse_agent_model_spec(yaml_model)
            model_cache[cache_key] = get_chat_model(model=model, provider=provider)
        return model_cache[cache_key]

    # 5. None — inherit main model
    return None


def load_subagents(
    config_path: Path,
    *,
    tool_registry: dict[str, Any],
    prompt_refs: dict[str, str] | None = None,
    worker_model: str = "",
    worker_provider: str = "",
    agent_models: str = "",
) -> list[dict[str, Any]]:
    """Load subagent definitions from YAML and wire up tools.

    NOTE: This is a custom utility. deepagents does not natively load subagents
    from files - they're normally defined inline in the create_deep_agent() call.
    We externalize to YAML here to keep configuration separate from code.

    Multi-model support:
        - ``worker_model`` / ``worker_provider``: assigns a separate model
          to worker agents (code-agent, debug-agent) for large-context tasks.
        - ``agent_models``: JSON string of per-agent overrides, e.g.
          ``{"research-agent": "minimax-m2.7:minimax", "code-agent": "gpt-5.3-codex:openai"}``

    Supported YAML schemas:

    1) Mapping style (recommended):
       planner-agent:
         description: "..."
         tools: [think_tool]
         system_prompt: |
           ...
       research-agent:
         description: "..."
         tools: [tavily_search, think_tool]
         system_prompt_ref: RESEARCHER_INSTRUCTIONS

    2) List style (legacy):
       subagents:
         - name: planner-agent
           description: "..."
           tools: [think_tool]
           system_prompt: |
             ...
    """
    import json as _json

    prompt_refs = prompt_refs or {}

    # Parse per-agent model overrides. Each value may be a "model:provider" string
    # or a dict {"model": ..., "provider": ..., "api_key": ..., "base_url": ...}.
    model_overrides: dict[str, Any] = {}
    if agent_models:
        try:
            model_overrides = _json.loads(agent_models)
        except (ValueError, TypeError):
            logger.warning("Invalid agent_models JSON: %r, ignoring", agent_models)

    # Agents that default to the worker model (large context, code-heavy tasks)
    worker_agents = {"code-agent", "debug-agent"}

    # Cache model instances to avoid creating duplicates
    model_cache: dict[str, Any] = {}

    with config_path.open(encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    if not isinstance(config, dict) or not config:
        raise ValueError("subagent.yaml must be a mapping or contain 'subagents:'")

    subagents: list[dict[str, Any]] = []

    def _build_one(name: str, spec: dict[str, Any]) -> dict[str, Any]:
        subagent: dict[str, Any] = {
            "name": name,
            "description": spec.get("description", ""),
        }

        if "system_prompt_ref" in spec:
            ref = spec["system_prompt_ref"]
            if ref not in prompt_refs:
                raise ValueError(
                    f"Unknown system_prompt_ref '{ref}' for subagent '{name}'"
                )
            subagent["system_prompt"] = prompt_refs[ref]
        else:
            subagent["system_prompt"] = spec.get("system_prompt", "")

        # Resolve model: config overrides > worker model > YAML model > inherit
        resolved_model = _resolve_model_for_agent(
            agent_name=name,
            yaml_model=spec.get("model"),
            model_overrides=model_overrides,
            worker_model=worker_model,
            worker_provider=worker_provider,
            worker_agents=worker_agents,
            model_cache=model_cache,
        )
        if resolved_model is not None:
            subagent["model"] = resolved_model

        if "skills" in spec:
            subagent["skills"] = spec["skills"]

        if "tools" in spec:
            resolved = []
            for t in spec["tools"]:
                if t in tool_registry:
                    resolved.append(tool_registry[t])
                else:
                    logger.warning(
                        "Subagent %r: tool %r not in registry, skipping", name, t
                    )
            subagent["tools"] = resolved

        return subagent

    # Legacy list style
    if "subagents" in config:
        items = config.get("subagents")
        if not isinstance(items, list) or not items:
            raise ValueError("subagent.yaml must contain a non-empty 'subagents:' list")
        for item in items:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            if not name:
                raise ValueError("Each subagent entry must have a 'name'")
            subagents.append(_build_one(name, item))
        return subagents

    # Mapping style: {<name>: <spec>}
    for name, spec in config.items():
        if not isinstance(spec, dict):
            continue
        subagents.append(_build_one(name, spec))

    return subagents


def load_subagent(
    config_path: Path,
    name: str,
    *,
    tool_registry: dict[str, Any],
    prompt_refs: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Load a single sub-agent by name from YAML."""
    for agent in load_subagents(
        config_path,
        tool_registry=tool_registry,
        prompt_refs=prompt_refs,
    ):
        if agent.get("name") == name:
            return agent
    raise KeyError(f"Sub-agent not found: {name}")
