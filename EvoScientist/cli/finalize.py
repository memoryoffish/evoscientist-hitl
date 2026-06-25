"""`evoscientist runs finalize` — programmatically produce missing Phase 4.5/5/6 artifacts.

Problem (diagnosed in V158):
    The main orchestrator agent sometimes stops at Phase 4 without producing
    Phase 4.5 (summary-plain.md), Phase 5 (zh translations), or Phase 6 (archive
    copy). These stages are SKILL-prompt-driven and thus non-deterministic.

Fix (this file):
    Deterministic post-pipeline finalizer that checks for expected artifacts and
    produces missing ones by calling the writing-agent's chat_model directly —
    no reliance on main-agent prompt obedience. For LLM-backed steps, we load
    the writing-agent system_prompt from subagent.yaml and invoke the per-mode
    configured chat model. The archive step is pure filesystem copy.

Typical usage:
    evoscientist runs finalize <run-name>
    evoscientist runs finalize <run-name> --skip-translate
    evoscientist runs finalize <run-name> --skip-archive --skip-explain
"""

from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml
from rich.console import Console

from ._app import runs_app

logger = logging.getLogger(__name__)
console = Console()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_writing_agent_prompt() -> str:
    """Read the writing-agent system_prompt from subagent.yaml."""
    pkg_dir = Path(__file__).parent.parent
    yaml_path = pkg_dir / "subagent.yaml"
    with yaml_path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data["writing-agent"]["system_prompt"]


def _resolve_mode_model(mode: str) -> tuple[str | None, str | None, dict[str, str]]:
    """Pick a chat model for a given writing-agent mode.

    Priority: legacy per-mode env vars (EXPLAINER / TRANSLATOR / WRITING) →
    generic WRITING. Returns (model, provider, extra_kwargs).
    """
    # Map mode → preferred env prefix (legacy compat) then fallback to WRITING
    prefixes = {
        "explain": ["EVOSCIENTIST_AGENT_EXPLAINER", "EVOSCIENTIST_AGENT_WRITING"],
        "translate": ["EVOSCIENTIST_AGENT_TRANSLATOR", "EVOSCIENTIST_AGENT_WRITING"],
        "report": ["EVOSCIENTIST_AGENT_WRITING"],
    }.get(mode, ["EVOSCIENTIST_AGENT_WRITING"])

    from ..llm.models import resolve_endpoint

    for prefix in prefixes:
        alias = os.environ.get(f"{prefix}_MODEL", "").strip()
        if not alias:
            continue
        provider = os.environ.get(f"{prefix}_PROVIDER", "").strip() or None
        # Resolve the alias (e.g. evo-code) → real model_id + sdk family + vendor
        # base_url/key via the vendor-separation layer. Explicit per-agent
        # *_API_KEY / *_BASE_URL still override if set (back-compat).
        model_id, family, base_url, api_key, reasoning = resolve_endpoint(alias, provider)
        api_key = os.environ.get(f"{prefix}_API_KEY", "").strip() or api_key
        base_url = os.environ.get(f"{prefix}_BASE_URL", "").strip() or base_url
        extra: dict[str, Any] = {
            "api_key": api_key,
            "base_url": base_url,
            "reasoning": reasoning,
        }
        return model_id, family, extra
    return None, None, {}


def _invoke_writing_agent(mode: str, user_content: str, max_tokens: int = 16000) -> str:
    """Invoke the writing-agent chat model for a given MODE. Returns the text.

    Uses the provider-native SDK (anthropic / openai) directly rather than
    the langchain wrapper — finalize is single-turn text generation with no
    tool calling, so skipping the langchain layer (a) avoids its http_client
    limitations, (b) lets us use verify=False for proxy environments via
    EVOSCIENTIST_INSECURE_TLS=1.
    """
    model, provider, extra = _resolve_mode_model(mode)
    if model is None:
        raise RuntimeError(
            f"No writing model configured. Set EVOSCIENTIST_AGENT_WRITING_MODEL in .env "
            f"(optionally per-mode EVOSCIENTIST_AGENT_{{EXPLAINER,TRANSLATOR}}_MODEL)."
        )

    sys_prompt = _load_writing_agent_prompt()
    user_msg = f"MODE: {mode}\n\n{user_content}"

    # TLS override for proxy environments (CERTIFICATE_VERIFY_FAILED).
    insecure = os.environ.get("EVOSCIENTIST_INSECURE_TLS", "").strip() in ("1", "true", "True")
    http_client = None
    if insecure:
        import httpx

        http_client = httpx.Client(verify=False, timeout=180)
        logger.warning(
            "EVOSCIENTIST_INSECURE_TLS=1 — TLS cert verification disabled for finalize"
        )

    api_key = extra.get("api_key", "")
    base_url = extra.get("base_url", "")
    # finalize is single-turn PROSE generation (explain/translate). Heavy
    # reasoning (xhigh / large thinking budgets) makes a long generation slow
    # enough to trip gateway/origin timeouts (Cloudflare 524) and adds no quality
    # for writing — so skip it here. Reasoning depth is for the pipeline's
    # reasoning agents (critic/planner/crystallizer), applied via get_chat_model.
    reasoning: dict[str, Any] = {}

    # Route by provider family
    anthropic_providers = {"anthropic", "custom-anthropic"}
    openai_providers = {"openai", "custom-openai", "siliconflow", "deepseek", "openrouter"}

    if provider in anthropic_providers:
        import anthropic

        kwargs: dict[str, Any] = {}
        if api_key:
            kwargs["api_key"] = api_key
        if base_url:
            kwargs["base_url"] = base_url
        if http_client is not None:
            kwargs["http_client"] = http_client
        client = anthropic.Anthropic(**kwargs)
        create_kw: dict[str, Any] = {}
        _think = reasoning.get("thinking")
        _max = max_tokens
        if _think:
            create_kw["thinking"] = _think
            if reasoning.get("temperature") is not None:
                create_kw["temperature"] = reasoning["temperature"]
            _max = max(
                max_tokens,
                int(reasoning.get("max_tokens", 0)),
                int(_think.get("budget_tokens", 0)) + 1024,
            )
        resp = client.messages.create(
            model=model,
            max_tokens=_max,
            system=sys_prompt,
            messages=[{"role": "user", "content": user_msg}],
            timeout=180,
            **create_kw,
        )
        # resp.content is a list of ContentBlock; gather text blocks
        parts: list[str] = []
        for block in resp.content:
            t = getattr(block, "text", None)
            if t:
                parts.append(t)
        return "\n".join(parts).strip()

    if provider in openai_providers or provider is None:
        import openai

        kwargs = {}
        if api_key:
            kwargs["api_key"] = api_key
        if base_url:
            kwargs["base_url"] = base_url
        if http_client is not None:
            kwargs["http_client"] = http_client
        client = openai.OpenAI(**kwargs)
        create_kw = {}
        if reasoning.get("reasoning_effort"):
            create_kw["reasoning_effort"] = reasoning["reasoning_effort"]
        resp = client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_msg},
            ],
            timeout=180,
            **create_kw,
        )
        return resp.choices[0].message.content or ""

    raise RuntimeError(f"finalize: unsupported provider '{provider}' for writing-agent")


def _topic_dir(run_dir: Path) -> Path | None:
    """Return the single topic subdirectory under artifacts/, or None."""
    arts = run_dir / "artifacts"
    if not arts.exists():
        return None
    dirs = [d for d in arts.iterdir() if d.is_dir()]
    if not dirs:
        return None
    # Pick the newest if multiple
    return max(dirs, key=lambda d: d.stat().st_mtime)


def _find_artifact(topic_dir: Path, *candidates: str) -> Path | None:
    """Find the first existing artifact by candidate relative paths."""
    for name in candidates:
        p = topic_dir / name
        if p.exists():
            return p
    return None


# ---------------------------------------------------------------------------
# Individual finalizer steps
# ---------------------------------------------------------------------------


def _ensure_summary_plain(topic_dir: Path) -> tuple[bool, str]:
    """Produce summary-plain.md via writing-agent MODE=explain if missing."""
    out_path = topic_dir / "summary-plain.md"
    if out_path.exists():
        return False, f"exists (skip): {out_path}"

    summary = _find_artifact(topic_dir, "summary.md")
    crystallized = _find_artifact(
        topic_dir,
        "crystallized-methods.md",
        "iterations/crystallized-methods.md",
    )
    killed = _find_artifact(topic_dir, "killed-ideas.md", "killed-ideas/killed-ideas.md")
    if summary is None:
        return False, "ABORT: summary.md not found — cannot produce summary-plain.md"

    parts = [f"## Source: summary.md\n\n{summary.read_text(errors='replace')}"]
    if crystallized:
        parts.append(
            f"## Source: crystallized-methods.md\n\n{crystallized.read_text(errors='replace')}"
        )
    if killed:
        parts.append(f"## Source: killed-ideas.md\n\n{killed.read_text(errors='replace')}")

    user_msg = (
        "Produce summary-plain.md (mechanism-level explainer for ML peers, TriAttention "
        "五段论 + Mermaid + ASCII).\n\n"
        "Context (read carefully, preserve all numbers and arXiv IDs):\n\n"
        + "\n\n---\n\n".join(parts)
    )
    console.print(f"[cyan]→ invoking writing-agent (MODE=explain), {len(user_msg)} char context...[/cyan]")
    out_text = _invoke_writing_agent("explain", user_msg)
    out_path.write_text(out_text, encoding="utf-8")
    return True, f"wrote {out_path} ({len(out_text)} chars)"


_TRANSLATE_SOURCES = [
    "summary.md",
    "summary-plain.md",
    "killed-ideas.md",
    "report.md",
]


def _ensure_zh_translations(topic_dir: Path) -> list[tuple[bool, str]]:
    """For each English source artifact, produce zh/<name>.zh.md via MODE=translate."""
    zh_dir = topic_dir / "zh"
    zh_dir.mkdir(exist_ok=True)
    results: list[tuple[bool, str]] = []
    for src_name in _TRANSLATE_SOURCES:
        src = topic_dir / src_name
        if not src.exists():
            results.append((False, f"skip: source missing ({src_name})"))
            continue
        dst = zh_dir / src_name.replace(".md", ".zh.md")
        if dst.exists():
            results.append((False, f"skip: already translated ({dst.name})"))
            continue
        src_text = src.read_text(errors="replace")
        user_msg = (
            f"Translate the following file to Chinese per MODE=translate rules.\n\n"
            f"## File: {src_name}\n\n{src_text}"
        )
        console.print(f"[cyan]→ translating {src_name} ({len(src_text)} chars)...[/cyan]")
        out_text = _invoke_writing_agent("translate", user_msg)
        dst.write_text(out_text, encoding="utf-8")
        results.append((True, f"wrote {dst} ({len(out_text)} chars)"))
    return results


def _ensure_archive(run_dir: Path, topic_dir: Path) -> tuple[bool, str]:
    """Copy topic artifact dir to top-level /artifacts/<topic>/ for browsing."""
    from ..paths import WORKSPACE_ROOT

    dest_root = Path(WORKSPACE_ROOT) / "artifacts"
    dest_root.mkdir(exist_ok=True)
    dest = dest_root / topic_dir.name
    if dest.exists():
        return False, f"exists (skip): {dest}"
    shutil.copytree(topic_dir, dest)
    return True, f"archived to {dest}"


# ---------------------------------------------------------------------------
# CLI command
# ---------------------------------------------------------------------------


@runs_app.command("finalize")
def runs_finalize(
    run_name: Annotated[str, typer.Argument(help="Run name to finalize")],
    workdir: Annotated[
        str | None, typer.Option("--workdir", "-w", help="Workspace root override")
    ] = None,
    skip_explain: Annotated[
        bool, typer.Option("--skip-explain", help="Do not produce summary-plain.md")
    ] = False,
    skip_translate: Annotated[
        bool, typer.Option("--skip-translate", help="Do not produce zh/*.zh.md")
    ] = False,
    skip_archive: Annotated[
        bool, typer.Option("--skip-archive", help="Do not archive to top-level artifacts/")
    ] = False,
):
    """Produce any missing Phase 4.5 / 5 / 6 artifacts by invoking subagents programmatically.

    \b
    Steps:
      1. summary-plain.md  — via writing-agent(MODE=explain) on summary + crystallized + killed
      2. zh/*.zh.md        — via writing-agent(MODE=translate) on each English source
      3. Archive copy      — filesystem copy to top-level /artifacts/<topic>/

    \b
    Examples:
      evoscientist runs finalize kv-cache-v3
      evoscientist runs finalize kv-cache-v3 --skip-translate
      evoscientist runs finalize kv-cache-v3 --skip-translate --skip-archive
    """
    # Load .env so EVOSCIENTIST_AGENT_* env vars are available to _resolve_mode_model
    try:
        from dotenv import load_dotenv, find_dotenv

        load_dotenv(find_dotenv(usecwd=True), override=True)
    except Exception:
        pass  # best effort

    from .commands import _get_runs_dir

    runs_root = _get_runs_dir(workdir)
    run_dir = runs_root / run_name
    if not run_dir.exists():
        console.print(f"[red]Run not found: {run_name}[/red]")
        raise typer.Exit(1)

    topic_dir = _topic_dir(run_dir)
    if topic_dir is None:
        console.print(f"[red]No artifacts/<topic> directory found in {run_dir}[/red]")
        raise typer.Exit(1)

    console.print(f"\n[bold]Finalizing[/bold] {run_name}")
    console.print(f"  topic dir: [dim]{topic_dir}[/dim]\n")

    # Step 1: summary-plain.md
    if not skip_explain:
        console.print("[bold]Step 1.[/bold] summary-plain.md (writing-agent MODE=explain)")
        produced, msg = _ensure_summary_plain(topic_dir)
        icon = "✓" if produced else "·"
        color = "green" if produced else "dim"
        console.print(f"  [{color}]{icon}[/{color}] {msg}")
    else:
        console.print("[dim]Step 1. summary-plain.md — SKIPPED via --skip-explain[/dim]")

    # Step 2: zh translations
    if not skip_translate:
        console.print("\n[bold]Step 2.[/bold] zh/*.zh.md (writing-agent MODE=translate)")
        for produced, msg in _ensure_zh_translations(topic_dir):
            icon = "✓" if produced else "·"
            color = "green" if produced else "dim"
            console.print(f"  [{color}]{icon}[/{color}] {msg}")
    else:
        console.print("\n[dim]Step 2. zh translations — SKIPPED via --skip-translate[/dim]")

    # Step 3: archive
    if not skip_archive:
        console.print("\n[bold]Step 3.[/bold] Archive to top-level /artifacts/")
        produced, msg = _ensure_archive(run_dir, topic_dir)
        icon = "✓" if produced else "·"
        color = "green" if produced else "dim"
        console.print(f"  [{color}]{icon}[/{color}] {msg}")
    else:
        console.print("\n[dim]Step 3. archive — SKIPPED via --skip-archive[/dim]")

    console.print("\n[bold green]✓ finalize done[/bold green]")
