"""Typer command registrations — onboard, config, mcp, main callback."""

import json
import logging
import os
import queue
import re
from datetime import UTC, datetime
from importlib.metadata import version as _pkg_version
from pathlib import Path
from typing import Annotated, Any

import typer  # type: ignore[import-untyped]
from rich.markup import escape
from rich.table import Table

from ..paths import ensure_dirs, set_workspace_root
from ..stream.display import console
from ._app import app, channel_app, config_app, mcp_app, runs_app
from ._constants import build_metadata
from .agent import (
    _create_session_workspace,
    _deduplicate_run_name,
    _load_agent,
    _shorten_path,
    setup_run_log_file,
    snapshot_skills_for_run,
    teardown_run_log_file,
    write_run_status,
)
from .channel import (
    ChannelMessage,
    _channels_stop,
    _message_queue,
    _set_channel_response,
    _start_channels_bus_mode,
    channel_ask_user_prompt,
    channel_hitl_prompt,
)
from .interactive import cmd_interactive, cmd_run
from .mcp_ui import (
    _mcp_add_server_from_kwargs,
    _mcp_edit_server_fields,
    _mcp_list_servers,
    _mcp_remove_server,
    _show_mcp_config,
)
from .tui_runtime import run_streaming

# =============================================================================
# Onboard command
# =============================================================================


@app.command()
def onboard(
    skip_validation: bool = typer.Option(
        False, "--skip-validation", help="Skip API key validation during setup"
    ),
):
    """Interactive setup wizard for EvoScientist

    Guides you through configuring API keys, model selection,
    workspace settings, and agent parameters.
    """
    from ..config import run_onboard

    run_onboard(skip_validation=skip_validation)


# =============================================================================
# Channel setup command
# =============================================================================


@channel_app.command("setup")
def channel_setup():
    """Interactive channel configuration wizard.

    Guides you through selecting and configuring messaging channels
    (Telegram, Discord, or iMessage).
    """
    import asyncio

    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    from ..config import load_config, save_config
    from ..config.onboard import _step_channels

    config = load_config()
    updates = _step_channels(config)
    if updates:
        for key, value in updates.items():
            setattr(config, key, value)
        save_config(config)
        console.print("[green]Channel configuration saved.[/green]")
    else:
        console.print("[dim]No changes made.[/dim]")


# =============================================================================
# Compact helper
# =============================================================================


class CompactResult:
    """Structured result from compact_conversation.

    Attributes:
        status: "noop" (nothing to compact), "ok" (compacted), or "error".
        message: Short human-readable message (used as fallback / TUI text).
        messages_compacted: Number of messages summarized (0 for noop/error).
        messages_kept: Number of messages unchanged.
        tokens_before: Total tokens before compaction.
        tokens_after: Total tokens after compaction.
        tokens_summarized: Tokens in the summarized portion (before).
        tokens_summary: Tokens in the summary message (after).
        pct_decrease: Percentage decrease.
    """

    __slots__ = (
        "message",
        "messages_compacted",
        "messages_kept",
        "pct_decrease",
        "status",
        "tokens_after",
        "tokens_before",
        "tokens_summarized",
        "tokens_summary",
    )

    def __init__(
        self,
        status: str,
        message: str,
        *,
        messages_compacted: int = 0,
        messages_kept: int = 0,
        tokens_before: int = 0,
        tokens_after: int = 0,
        tokens_summarized: int = 0,
        tokens_summary: int = 0,
        pct_decrease: int = 0,
    ):
        self.status = status
        self.message = message
        self.messages_compacted = messages_compacted
        self.messages_kept = messages_kept
        self.tokens_before = tokens_before
        self.tokens_after = tokens_after
        self.tokens_summarized = tokens_summarized
        self.tokens_summary = tokens_summary
        self.pct_decrease = pct_decrease

    def __str__(self) -> str:
        return self.message


def render_compact_result(result: CompactResult):  # -> rich.text.Text
    """Render a CompactResult as styled Rich Text.

    Uses the same visual language as the token usage display:
    cyan for numbers, green for savings, dim for labels.
    """
    from rich.text import Text

    output = Text()

    if result.status == "noop":
        output.append("○ ", style="dim")
        output.append("Nothing to compact", style="dim")
        if result.tokens_before > 0:
            output.append(" — conversation is ~", style="dim")
            output.append(f"{result.tokens_before:,}", style="cyan")
            output.append(" tokens, within retention budget", style="dim")
        elif result.message:
            # Extract reason from message (e.g. "no messages")
            output.append(
                f" — {result.message.split('—')[-1].strip()}"
                if "—" in result.message
                else "",
                style="dim",
            )
        return output

    if result.status == "error":
        output.append("✗ ", style="red")
        output.append(result.message, style="red")
        return output

    # status == "ok"
    output.append("✓ ", style="green")
    output.append("Compacted ", style="dim")
    output.append(f"{result.messages_compacted}", style="bold")
    output.append(" messages", style="dim")
    output.append("  [", style="dim")
    output.append(f"{result.tokens_before:,}", style="cyan")
    output.append(" → ", style="dim")
    output.append(f"{result.tokens_after:,}", style="green")
    output.append(" tokens", style="dim")
    output.append(f"  ↓{result.pct_decrease}%", style="green bold")
    output.append("]", style="dim")

    # Second line: detail breakdown
    output.append("\n  ", style="")
    output.append("Summarized: ", style="dim")
    output.append(f"{result.tokens_summarized:,}", style="cyan")
    output.append(" → ", style="dim")
    output.append(f"{result.tokens_summary:,}", style="green")
    output.append("  │  ", style="dim")
    output.append("Kept: ", style="dim")
    output.append(f"{result.messages_kept}", style="cyan")
    output.append(" messages unchanged", style="dim")

    return output


async def compact_conversation(agent: Any, thread_id: str | None) -> CompactResult:
    """Compact the conversation by summarizing old messages.

    Reads the agent's checkpointed state, creates a temporary
    ``SummarizationMiddleware``, generates a summary, and writes
    the compacted state back via ``aupdate_state``.

    Returns a structured ``CompactResult``.
    """
    if not agent or not thread_id:
        return CompactResult("noop", "Nothing to compact — start a conversation first.")

    from langchain_core.messages.utils import count_tokens_approximately

    config = {"configurable": {"thread_id": thread_id}}

    try:
        state_snapshot = await agent.aget_state(config)
    except Exception as exc:
        return CompactResult("error", f"Failed to read state: {exc}")

    messages = state_snapshot.values.get("messages", [])
    if not messages:
        return CompactResult(
            "noop", "Nothing to compact — no messages in conversation."
        )

    from deepagents.middleware.summarization import (
        SummarizationEvent,
        SummarizationMiddleware,
        compute_summarization_defaults,
    )

    from ..EvoScientist import _ensure_chat_model, _get_default_backend

    try:
        model = _ensure_chat_model()
    except Exception as exc:
        return CompactResult(
            "error", f"Compaction requires a working model configuration: {exc}"
        )

    backend = _get_default_backend()

    defaults = compute_summarization_defaults(model)
    middleware = SummarizationMiddleware(
        model=model,
        backend=backend,
        keep=defaults["keep"],
        trim_tokens_to_summarize=None,
    )

    # Rebuild effective message list accounting for prior compaction
    event = state_snapshot.values.get("_summarization_event")
    effective = middleware._apply_event_to_messages(messages, event)

    cutoff = middleware._determine_cutoff_index(effective)
    if cutoff == 0:
        conv_tokens = count_tokens_approximately(effective)
        return CompactResult(
            "noop",
            f"Nothing to compact — conversation (~{conv_tokens:,} tokens) "
            f"is within the retention budget.",
            tokens_before=conv_tokens,
        )

    to_summarize, to_keep = middleware._partition_messages(effective, cutoff)

    tokens_summarized = count_tokens_approximately(to_summarize)
    tokens_kept = count_tokens_approximately(to_keep)
    tokens_before = tokens_summarized + tokens_kept

    # Skip if savings would be negligible — compacting ≤2 messages with
    # <2% of total tokens prevents the infinite 1-message-at-a-time loop
    # that occurs when the conversation sits just above the keep budget.
    _MIN_COMPACT_MESSAGES = 3
    _MIN_COMPACT_TOKEN_FRACTION = 0.02
    if (
        len(to_summarize) < _MIN_COMPACT_MESSAGES
        and tokens_summarized < tokens_before * _MIN_COMPACT_TOKEN_FRACTION
    ):
        return CompactResult(
            "noop",
            f"Nothing to compact — only {len(to_summarize)} message(s) "
            f"({tokens_summarized:,} tokens) would be summarized, "
            f"not worth the overhead.",
            tokens_before=tokens_before,
        )

    # Generate summary (LLM call)
    summary = await middleware._acreate_summary(to_summarize)

    # Inject thread_id into LangGraph contextvar so _get_thread_id() finds it
    # (compact runs outside a runnable context, so get_config() would fail
    # and the middleware would generate a random "session_xxx" filename instead
    # of reusing the real thread_id).
    from langgraph.config import var_child_runnable_config

    _token = var_child_runnable_config.set(config)

    # Offload old messages to backend
    file_path: str | None = None
    try:
        file_path = await middleware._aoffload_to_backend(backend, to_summarize)
    except Exception:
        pass  # non-fatal — proceed without offloaded history
    finally:
        var_child_runnable_config.reset(_token)

    summary_msg = middleware._build_new_messages_with_path(summary, file_path)[0]

    # Compute token savings
    tokens_summary = count_tokens_approximately([summary_msg])
    tokens_after = tokens_summary + tokens_kept
    pct = (
        round((tokens_before - tokens_after) / tokens_before * 100)
        if tokens_before > 0
        else 0
    )

    # Append savings note to summary message for model awareness
    savings_note = (
        f"\n\n{len(to_summarize)} messages were compacted "
        f"({tokens_summarized:,} → {tokens_summary:,} tokens). "
        f"Total context: {tokens_before:,} → {tokens_after:,} tokens "
        f"({pct}% decrease), "
        f"{len(to_keep)} messages unchanged."
    )
    summary_msg.content += savings_note

    state_cutoff = middleware._compute_state_cutoff(event, cutoff)

    new_event: SummarizationEvent = {
        "cutoff_index": state_cutoff,
        "summary_message": summary_msg,
        "file_path": file_path,
    }

    await agent.aupdate_state(config, {"_summarization_event": new_event})

    return CompactResult(
        "ok",
        f"Compacted {len(to_summarize)} messages "
        f"({tokens_before:,} → {tokens_after:,} tokens, {pct}% decrease)",
        messages_compacted=len(to_summarize),
        messages_kept=len(to_keep),
        tokens_before=tokens_before,
        tokens_after=tokens_after,
        tokens_summarized=tokens_summarized,
        tokens_summary=tokens_summary,
        pct_decrease=pct,
    )


# =============================================================================
# Serve helpers
# =============================================================================

_serve_logger = logging.getLogger(__name__)


def _serve_process_message(
    msg: ChannelMessage,
    *,
    agent: Any,
    thread_id: str,
    model: str | None,
    workspace_dir: str,
    show_thinking: bool,
) -> None:
    """Process a single channel message in headless serve mode.

    Headless equivalent of interactive.py's ``_process_channel_message``.
    No CLI prompt manipulation — just log lines for monitoring.
    """
    import asyncio

    from .channel import _bus_loop

    console.print(
        f"[dim][{msg.channel_type}] {msg.sender}: {escape(msg.content[:80])}[/dim]"
    )

    # -- channel callback helpers (same pattern as interactive.py) --

    def _send_to_channel(coro, label: str, timeout: int = 15) -> None:
        loop = _bus_loop
        if not loop:
            return
        try:
            asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=timeout)
        except Exception as e:
            _serve_logger.debug(f"{label} send failed: {e}")

    def _send_thinking(thinking: str) -> None:
        ch = msg.channel_ref
        if ch and ch.send_thinking:
            _send_to_channel(
                ch.send_thinking_message(
                    sender=msg.chat_id,
                    thinking=thinking,
                    metadata=msg.metadata,
                ),
                "Thinking",
            )

    def _send_todo(items: list[dict]) -> None:
        from ..channels.consumer import _format_todo_list

        if msg.channel_ref:
            _send_to_channel(
                msg.channel_ref.send_todo_message(
                    sender=msg.chat_id,
                    content=_format_todo_list(items),
                    metadata=msg.metadata,
                ),
                "Todo",
            )

    def _send_media(file_path: str) -> None:
        if msg.channel_ref:
            _send_to_channel(
                msg.channel_ref.send_media(
                    recipient=msg.chat_id,
                    file_path=file_path,
                    metadata=msg.metadata,
                ),
                "Media",
                timeout=30,
            )

    def _hitl_prompt(action_requests: list) -> list[dict] | None:
        return channel_hitl_prompt(action_requests, msg)

    def _ask_user_prompt(ask_user_data: dict) -> dict:
        return channel_ask_user_prompt(ask_user_data, msg)

    meta = build_metadata(workspace_dir, model)
    try:
        response = run_streaming(
            ui_backend="cli",
            agent=agent,
            message=msg.content,
            thread_id=thread_id,
            show_thinking=show_thinking,
            interactive=True,
            metadata=meta,
            on_thinking=_send_thinking,
            on_todo=_send_todo,
            on_file_write=_send_media,
            hitl_prompt_fn=_hitl_prompt,
            ask_user_prompt_fn=_ask_user_prompt,
        )
    except Exception as e:
        response = f"Error: {e}"
        console.print(f"[red]Serve error: {e}[/red]")

    _set_channel_response(msg.msg_id, response)
    console.print(f"[dim][{msg.channel_type}] Replied to {msg.sender}[/dim]")


# =============================================================================
# Serve command (headless mode)
# =============================================================================


@app.command()
def serve(
    no_thinking: bool = typer.Option(
        False, "--no-thinking", help="Disable thinking relay to channels"
    ),
    workdir: str | None = typer.Option(
        None, "--workdir", help="Override workspace directory"
    ),
    auto_approve: bool = typer.Option(
        False,
        "--auto-approve",
        help="Auto-approve all tool executions without prompting",
    ),
    ask_user: bool = typer.Option(
        False,
        "--ask-user",
        help="Enable agent to ask clarifying questions about your research preferences",
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="Enable debug logging (shows all log levels including DEBUG)",
    ),
):
    """Run EvoScientist in headless mode -- channels only, no interactive prompt.

    Starts all configured channels and processes messages via the agent.
    Press Ctrl+C to shut down.
    """
    from ..config import apply_config_to_env, get_effective_config

    cli_overrides = {}
    if auto_approve:
        cli_overrides["auto_approve"] = True
    if ask_user:
        cli_overrides["enable_ask_user"] = True
    config = get_effective_config(cli_overrides)
    apply_config_to_env(config)

    # Enable verbose logging when debug flag is set
    if debug:
        _configure_logging(debug=True)

    # Auto-start ccproxy if any provider uses OAuth mode
    _ccproxy_proc_serve = None
    if config.anthropic_auth_mode == "oauth" or config.openai_auth_mode == "oauth":
        try:
            from ..ccproxy_manager import maybe_start_ccproxy, stop_ccproxy

            _ccproxy_proc_serve = maybe_start_ccproxy(config)
            if _ccproxy_proc_serve:
                import atexit

                atexit.register(stop_ccproxy, _ccproxy_proc_serve)
        except RuntimeError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from exc

    if not config.channel_enabled:
        console.print("[red]No channels configured.[/red]")
        console.print("[dim]Run [bold]evosci channel setup[/bold] first.[/dim]")
        raise typer.Exit(1)

    effective_channel_thinking = config.channel_send_thinking and (not no_thinking)
    if workdir:
        ws = os.path.abspath(os.path.expanduser(workdir))
    elif config.default_workdir:
        ws = os.path.abspath(os.path.expanduser(config.default_workdir))
    else:
        ws = os.getcwd()
    os.makedirs(ws, exist_ok=True)
    set_workspace_root(ws)
    ensure_dirs()

    console.print("[dim]Loading agent...[/dim]")
    agent = _load_agent(workspace_dir=ws, config=config)
    from ..sessions import generate_thread_id

    tid = generate_thread_id()

    _start_channels_bus_mode(
        config,
        agent,
        tid,
        send_thinking=effective_channel_thinking,
    )
    console.print("[green]Serve mode started (bus mode).[/green]")

    console.print(f"[dim]Thread: {tid}[/dim]")
    console.print(f"[dim]Workspace: {_shorten_path(ws)}[/dim]")
    console.print("[dim]Press Ctrl+C to stop.[/dim]\n")

    try:
        while True:
            try:
                msg = _message_queue.get(timeout=1.0)
            except queue.Empty:
                continue
            _serve_process_message(
                msg,
                agent=agent,
                thread_id=tid,
                model=config.model,
                workspace_dir=ws,
                show_thinking=effective_channel_thinking,
            )
    except KeyboardInterrupt:
        console.print("\n[dim]Shutting down...[/dim]")
    finally:
        _channels_stop()
        console.print("[dim]Stopped.[/dim]")


# =============================================================================
# Status command (quick dashboard)
# =============================================================================


@app.command()
def status(
    run: str | None = typer.Argument(None, help="Run name (default: most recently modified run)"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    log_lines: int = typer.Option(8, "--lines", "-n", help="Number of log tail lines to show"),
):
    """Quick dashboard for the most recently active run.

    Without a run name, shows the most recently modified run.

    Examples:
      evoscientist status
      evoscientist status kv-cache-v2
    """
    from ..tools.run_inspector import _read_run_status_json

    runs_dir = _get_runs_dir(workdir)
    if not runs_dir.exists():
        console.print("[yellow]No runs directory found.[/yellow]")
        return

    if run:
        run_dir = runs_dir / run
        if not run_dir.exists():
            console.print(f"[red]Run not found: {run}[/red]")
            raise typer.Exit(1)
    else:
        # Find most recently modified run
        run_dirs = [d for d in runs_dir.iterdir() if d.is_dir()]
        if not run_dirs:
            console.print("[yellow]No runs found.[/yellow]")
            return
        run_dir = max(run_dirs, key=lambda d: d.stat().st_mtime)

    status_json = _read_run_status_json(run_dir)
    run_status = status_json.get("run_status", "unknown")
    current_phase = status_json.get("current_phase", "")
    started_at = status_json.get("started_at", "")
    ended_at = status_json.get("ended_at", "")
    pid = status_json.get("pid", "")

    _STATUS_STYLE = {
        "running": "bold green",
        "completed": "bold cyan",
        "failed": "bold red",
        "crashed": "bold red",
    }
    status_style = _STATUS_STYLE.get(run_status, "dim")

    # Artifact count
    arts_dir = run_dir / "artifacts"
    artifact_count = sum(1 for p in arts_dir.rglob("*") if p.is_file()) if arts_dir.exists() else 0

    console.print()
    console.print(f"[bold]{run_dir.name}[/bold]  [{status_style}]{run_status.upper()}[/{status_style}]")
    if current_phase:
        phase_updated_at = status_json.get("phase_updated_at", "")
        phase_elapsed = ""
        if phase_updated_at and run_status == "running":
            try:
                _t0 = datetime.strptime(phase_updated_at, "%Y-%m-%d %H:%M:%S")
                _secs = int((datetime.now() - _t0).total_seconds())
                phase_elapsed = f"  [dim]({_secs // 60}m elapsed)[/dim]" if _secs >= 60 else ""
            except ValueError:
                pass
        console.print(f"  Phase:     {current_phase}{phase_elapsed}")
    if started_at:
        console.print(f"  Started:   {started_at}")
    if ended_at:
        console.print(f"  Ended:     {ended_at}")
    if pid and run_status == "running":
        console.print(f"  PID:       {pid}")
    console.print(f"  Artifacts: {artifact_count} files  ({_format_size(_run_size(run_dir))})")

    # Pipeline check summary
    arts_path = run_dir / "artifacts"
    if arts_path.exists():
        topic_dirs = [d for d in arts_path.iterdir() if d.is_dir()]
        if topic_dirs:
            td = max(topic_dirs, key=lambda d: d.stat().st_mtime)
            has_revise = False
            panel_f = td / "expert-panel-review.md"
            if panel_f.exists():
                ptxt = panel_f.read_text(encoding="utf-8", errors="replace")
                has_revise = bool(re.search(r"\*\*Overall:\*\*\s+REVISE|Panel Verdict:.*REVISE", ptxt))

            def _has(glob: str) -> bool:
                return any(True for _ in td.glob(glob))

            ki_path_s = td / "killed-ideas.md"
            ki_text_s = ki_path_s.read_text(errors="replace") if ki_path_s.exists() else ""
            _checks = [
                ("landscape.md",                   True,       (td / "landscape.md").exists()),
                ("deep-analysis.md",               True,       (td / "deep-analysis.md").exists()),
                ("questions.md",                   True,       (td / "questions.md").exists()),
                ("crystallized-methods.md",        True,       _has_crystallized_methods(td)),
                ("killed-ideas.md",                True,       ki_path_s.exists()),
                ("killed-ideas.md §PA-drops",      False,      bool(re.search(r"^## Prior Art Vicinity", ki_text_s, re.MULTILINE))),
                ("killed-ideas.md §pre-triage",    False,      bool(re.search(r"^## Pre-Triage", ki_text_s, re.MULTILINE))),
                ("critic-reviews/",                True,       _has("critic-reviews/critic-*.md")),
                ("expert-panel-review.md",         True,       _expert_panel_present(td)),
                ("expert-panel-review-revised.md", has_revise, _expert_panel_revised_present(td)),
                ("summary.md",                     True,       (td / "summary.md").exists()),
                ("report.md",                      True,       (td / "report.md").exists()),
                ("summary-plain.md",               True,       (td / "summary-plain.md").exists()),
            ]
            n_mandatory = sum(1 for _, m, _ in _checks if m)
            n_passed = sum(1 for _, m, f in _checks if m and f)
            fails = [lbl for lbl, m, f in _checks if m and not f]
            if not fails:
                console.print(f"  Pipeline:  {n_passed}/{n_mandatory} mandatory  [green]✓ all passed[/green]")
            else:
                _pstyle = "yellow" if len(fails) <= 2 else "red"
                _fail_str = ", ".join(fails)
                console.print(
                    f"  Pipeline:  {n_passed}/{n_mandatory} mandatory  "
                    f"[{_pstyle}]{len(fails)} fail(s): {_fail_str}[/{_pstyle}]"
                )

    # Grade for completed runs
    if run_status == "completed" and arts_path.exists():
        topic_dirs_g = [d for d in arts_path.iterdir() if d.is_dir()]
        if topic_dirs_g:
            td_g = max(topic_dirs_g, key=lambda d: d.stat().st_mtime)
            ep_pass_g = ep_total_g = 0
            critic_scores_s: list[float] = []
            for epf in td_g.glob("expert-panel-review*.md"):
                vd = _parse_expert_panel(epf.read_text(errors="replace"))
                ep_pass_g += vd.get("pass_", 0)
                ep_total_g += vd.get("total", 0)
            for cf in td_g.rglob("critic-*.md"):
                pc = _parse_critic_review(cf.read_text(errors="replace"))
                s = pc.get("avg_score")
                if s is not None:
                    critic_scores_s.append(float(s))
            if ep_total_g > 0:
                pass_rate_s = ep_pass_g / ep_total_g * 100
                critic_avg_s = sum(critic_scores_s) / len(critic_scores_s) * 10 if critic_scores_s else 0.0
                _MANDATORY_G = ["landscape.md", "deep-analysis.md", "questions.md",
                                "crystallized-methods.md", "expert-panel-review.md",
                                "summary.md", "report.md", "summary-plain.md", "gap-map.md"]
                art_pres_g = sum(1 for f in _MANDATORY_G if (td_g / f).exists())
                art_score_g = art_pres_g / len(_MANDATORY_G) * 100
                composite_s = pass_rate_s * 0.40 + critic_avg_s * 0.30 + art_score_g * 0.20
                grade_s = _score_to_grade(composite_s)
                _GRADE_COLOR_MAP = {
                    "A+": "bold green", "A": "green", "A-": "green",
                    "B+": "cyan", "B": "cyan", "B-": "cyan",
                    "C+": "yellow", "C": "yellow", "C-": "yellow",
                    "D": "red", "F": "bold red",
                }
                gc = _GRADE_COLOR_MAP.get(grade_s, "dim")
                console.print(f"  Grade:     [{gc}]{grade_s}[/{gc}]  "
                              f"[dim](PASS {ep_pass_g}/{ep_total_g} = {int(pass_rate_s)}%, "
                              f"critic {critic_avg_s/10:.1f}/10)[/dim]")

    # Supervisor note
    note_file = run_dir / "supervisor-note.md"
    if note_file.exists():
        note_text = note_file.read_text(encoding="utf-8", errors="replace").strip()
        if note_text:
            console.print(f"\n[yellow bold]Supervisor note:[/yellow bold]")
            for line in note_text.splitlines()[:4]:
                console.print(f"  {line}")
            if len(note_text.splitlines()) > 4:
                console.print(f"  [dim]... (+{len(note_text.splitlines()) - 4} more lines)[/dim]")

    # Log tail
    log_file = run_dir / "log.txt"
    if log_file.exists():
        lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        tail = lines[-log_lines:] if len(lines) >= log_lines else lines
        if tail:
            console.print(f"\n[dim]── log tail ({log_file.name}) ──[/dim]")
            for line in tail:
                console.print(f"[dim]{line}[/dim]")
    console.print()


# =============================================================================
# Supervise command
# =============================================================================


@app.command()
def supervise(
    run_name: str | None = typer.Argument(
        None, help="Run name to monitor (shows list if omitted)"
    ),
    workdir: str | None = typer.Option(
        None, "--workdir", "-w", help="Workspace root (default: current directory)"
    ),
    watch: bool = typer.Option(
        False, "--watch", help="Poll for updates every 10 seconds; auto-stops when run completes/fails/crashes"
    ),
    inject: str | None = typer.Option(
        None, "--inject", "-i", help="Inject a supervisor note and exit"
    ),
):
    """Monitor and guide a running research session.

    Examples:
      # List all runs
      evoscientist supervise

      # Check status of a specific run
      evoscientist supervise kv-cache-v2

      # Inject guidance into a running run
      evoscientist supervise kv-cache-v2 --inject "Focus on quantization only, skip eviction"

      # Watch a run (updates every 10s, auto-stops on completion)
      evoscientist supervise kv-cache-v2 --watch
    """
    import asyncio
    import time

    from ..paths import set_workspace_root
    from ..tools.run_inspector import (
        get_run_log_tail,
        get_run_status,
        inject_research_note,
        list_runs,
    )

    if workdir:
        set_workspace_root(workdir)

    async def _run():
        if run_name is None:
            # List all runs
            runs = await list_runs.ainvoke({})
            if not runs:
                console.print("[yellow]No runs found in the current workspace.[/yellow]")
                return
            table = Table(title="EvoScientist Runs", show_header=True)
            table.add_column("Run", style="cyan")
            table.add_column("Phase")
            table.add_column("Age")
            table.add_column("Artifacts", justify="right")
            table.add_column("Note", style="yellow")
            for r in runs:
                note_flag = "📋" if r.get("has_supervisor_note") else ""
                table.add_row(
                    r["run_name"],
                    r["phase"],
                    r["age"],
                    str(r["artifact_count"]),
                    note_flag,
                )
            console.print(table)
            return

        if inject:
            result = await inject_research_note.ainvoke(
                {"run_name": run_name, "note": inject}
            )
            console.print(f"[green]{result}[/green]")
            return

        _STATUS_COLOR = {
            "running": "green",
            "completed": "cyan",
            "failed": "red",
            "crashed": "red",
            "unknown": "dim",
        }

        def _print_status(status: dict) -> None:
            if "error" in status:
                console.print(f"[red]{status['error']}[/red]")
                return
            run_status = status.get("run_status", "unknown")
            status_color = _STATUS_COLOR.get(run_status, "dim")
            started = status.get("started_at", "")
            ended = status.get("ended_at", "")
            time_info = f"  [dim]started {started}[/dim]" if started else ""
            if ended:
                time_info += f"  [dim]→ ended {ended}[/dim]"
            console.print(
                f"\n[bold cyan]Run:[/bold cyan] {status['run_name']}  "
                f"[{status_color}]● {run_status.upper()}[/{status_color}]{time_info}"
            )
            console.print(f"[bold]Phase:[/bold] {status['phase']}")
            files = status.get("artifact_files", [])
            if files:
                console.print(f"\n[bold]Artifacts ({len(files)}):[/bold]")
                for f in files[-10:]:
                    console.print(f"  [dim]{f['age']:>10}[/dim]  {f['path']}  [dim]{f['size']}[/dim]")
                if len(files) > 10:
                    console.print(f"  [dim]... and {len(files) - 10} more[/dim]")
            note = status.get("supervisor_note", "")
            if note:
                console.print(f"\n[yellow bold]Supervisor Note:[/yellow bold]\n{note.strip()}")
            log = status.get("log_tail", "")
            if log:
                console.print(f"\n[bold]Log (last 20 lines):[/bold]\n[dim]{log}[/dim]")

        if not watch:
            status = await get_run_status.ainvoke({"run_name": run_name})
            _print_status(status)
        else:
            console.print(f"[dim]Watching {run_name} every 10s (Ctrl+C to stop)...[/dim]")
            try:
                while True:
                    status = await get_run_status.ainvoke({"run_name": run_name})
                    console.clear()
                    console.print(f"[dim]Updated at {datetime.now().strftime('%H:%M:%S')}[/dim]")
                    _print_status(status)
                    # Stop watching automatically when run ends (any terminal state)
                    if status.get("run_status") in ("completed", "failed", "crashed"):
                        console.print(
                            f"\n[dim]Run {status.get('run_status')} — stopped watching.[/dim]"
                        )
                        break
                    await asyncio.sleep(10)
            except KeyboardInterrupt:
                console.print("\n[dim]Stopped watching.[/dim]")

    asyncio.run(_run())


# =============================================================================
# Runs commands
# =============================================================================


def _get_runs_dir(workdir: str | None) -> Path:
    from ..paths import RUNS_DIR, set_workspace_root

    if workdir:
        set_workspace_root(workdir)
    return Path(RUNS_DIR)


def _run_size(run_dir: Path) -> int:
    total = 0
    for f in run_dir.rglob("*"):
        if f.is_file():
            total += f.stat().st_size
    return total


def _format_size(n: int) -> str:
    if n < 1024:
        return f"{n}B"
    if n < 1024**2:
        return f"{n / 1024:.1f}KB"
    if n < 1024**3:
        return f"{n / 1024**2:.1f}MB"
    return f"{n / 1024**3:.1f}GB"


@runs_app.callback(invoke_without_command=True)
def runs_callback(ctx: typer.Context):
    """Manage and analyze research run directories.

    \b
    Management:
      list      List runs with status/phase/size
      delete    Delete a single run
      cleanup   Delete runs older than N days
      open      Open run directory in file manager
      report    Aggregate summaries into RESULTS.md
      diff      Compare two runs (artifacts + summary)
    \b
    Analytics:
      check     Pipeline completeness checklist (which phases ran?)
      stats     Expert panel verdict statistics across runs
      critic    Critic score evolution across Phase 3 rounds
      timeline  Phase duration timeline (--all for cross-run benchmarks)
      log       View/search a run's log.txt (LLM output, phase transitions)
      similar   Cross-run method deduplication via TF-IDF similarity
      search    Full-text search across run artifacts
      export    Export run metadata and analytics to JSON
      topics          Group runs by research area with per-topic statistics
      leaderboard     Rank runs by quality metrics (critic score, PASS rate)
      method-patterns Categorize methods by ML approach type, show survival rates
      suggest         Recommend next research directions based on portfolio gaps
      dashboard       Single-screen portfolio overview (leaderboard+topics+methods+suggestion)
      grade           Letter grade (A+ to F) for completed runs
      new             Create a new run directory + generate prep-note in one command
      prep-note       Pre-inject portfolio context before starting a new run
      promote         Add a surviving method from a run to methods-library.md
    """
    if ctx.invoked_subcommand is None:
        ctx.invoke(runs_list)


@runs_app.command("new")
def runs_new(
    run_name: Annotated[str, typer.Argument(help="Name for the new run (e.g. kv-routing-v3)")],
    workdir: Annotated[str | None, typer.Option("--workdir", "-w")] = None,
):
    """Create a new run directory and generate its portfolio context note.

    \b
    One-command run setup:
      1. Validates the run does not already exist
      2. Creates the run directory
      3. Generates supervisor-note.md with portfolio context + ideation lessons
      4. Prints the ready-to-paste launch command

    \b
    Examples:
      evoscientist runs new kv-routing-v3
      evoscientist runs new kv-routing-v3 --workdir /path/to/workspace
    """
    runs_root = _get_runs_dir(workdir)
    run_dir = runs_root / run_name

    if run_dir.exists():
        console.print(f"[red]Run '{run_name}' already exists:[/red] {run_dir}")
        console.print("  Use [bold]runs prep-note --force[/bold] to regenerate the supervisor note.")
        raise typer.Exit(1)

    run_dir.mkdir(parents=True, exist_ok=True)
    console.print(f"[green]✓ Created:[/green] {run_dir}")

    # Generate supervisor-note.md by delegating to runs_prep_note
    # (run_dir already exists, force=False since note doesn't exist yet)
    runs_prep_note(run_name=run_name, workdir=workdir, force=False)

    # Show launch command
    console.print("")
    console.print("[bold cyan]Ready to launch:[/bold cyan]")
    console.print(f"  [dim]evoscientist run {run_name}[/dim]")
    console.print(f"  [dim]# or open a new agent session pointed at: {run_dir}[/dim]")


@runs_app.command("list")
def runs_list(
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    all_runs: bool = typer.Option(False, "--all", "-a", help="Show all runs (default: 20 most recent)"),
):
    """List all run directories with Phase, size, and age."""
    import asyncio
    from ..tools.run_inspector import list_runs

    runs_dir = _get_runs_dir(workdir)
    if not runs_dir.exists():
        console.print(f"[yellow]Runs directory not found: {runs_dir}[/yellow]")
        return

    runs = asyncio.run(list_runs.ainvoke({"limit": 0 if all_runs else 20}))
    if not runs:
        console.print("[yellow]No runs found.[/yellow]")
        return

    _STATUS_STYLE = {"running": "green", "completed": "cyan", "failed": "red", "crashed": "red", "unknown": "dim"}

    table = Table(title=f"Runs — {runs_dir}", show_header=True)
    table.add_column("Run", style="cyan")
    table.add_column("Status")
    table.add_column("Phase")
    table.add_column("Age")
    table.add_column("Artifacts", justify="right")
    table.add_column("Size", justify="right")
    table.add_column("Note", style="yellow")

    for r in runs:
        rd = runs_dir / r["run_name"]
        size = _format_size(_run_size(rd)) if rd.exists() else "?"
        # V142: elevated icons for urgent pending notes
        if r.get("urgent_highest") == "critical":
            note_flag = "🚨"
        elif r.get("urgent_highest") == "high":
            note_flag = "⚠"
        elif r.get("has_supervisor_note"):
            note_flag = "📋"
        else:
            note_flag = ""
        rs = r.get("run_status", "unknown")
        # V141: override status styling when stuck
        if r.get("stuck"):
            rs_display = f"running ⚠ stuck"
            status_style = "red"
        else:
            rs_display = rs
            status_style = _STATUS_STYLE.get(rs, "dim")
        table.add_row(
            r["run_name"],
            f"[{status_style}]{rs_display}[/{status_style}]",
            r["phase"],
            r["age"],
            str(r["artifact_count"]),
            size,
            note_flag,
        )
    console.print(table)
    if not all_runs and len(runs) == 20:
        console.print("[dim]Use --all to see all runs.[/dim]")


@runs_app.command("delete")
def runs_delete(
    run_name: str = typer.Argument(..., help="Run name to delete"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation"),
):
    """Delete a run directory and all its contents."""
    import shutil

    runs_dir = _get_runs_dir(workdir)
    run_dir = runs_dir / run_name
    if not run_dir.exists():
        console.print(f"[red]Run '{run_name}' not found in {runs_dir}[/red]")
        raise typer.Exit(1)

    size = _format_size(_run_size(run_dir))
    if not yes:
        confirm = typer.confirm(f"Delete run '{run_name}' ({size})? This cannot be undone.")
        if not confirm:
            console.print("[dim]Cancelled.[/dim]")
            return

    shutil.rmtree(run_dir)
    console.print(f"[green]Deleted run '{run_name}' ({size}).[/green]")


@runs_app.command("cleanup")
def runs_cleanup(
    older_than: int = typer.Option(7, "--older-than", "-o", help="Delete runs older than N days"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be deleted without deleting"),
):
    """Delete run directories older than N days.

    Example: delete all runs older than 14 days:
      evoscientist runs cleanup --older-than 14
    """
    import shutil
    import time

    runs_dir = _get_runs_dir(workdir)
    if not runs_dir.exists():
        console.print(f"[yellow]Runs directory not found: {runs_dir}[/yellow]")
        return

    cutoff = time.time() - older_than * 86400
    candidates = []
    for child in sorted(runs_dir.iterdir(), key=lambda p: p.stat().st_mtime):
        if child.is_dir() and child.stat().st_mtime < cutoff:
            candidates.append(child)

    if not candidates:
        console.print(f"[green]No runs older than {older_than} days.[/green]")
        return

    total_size = sum(_run_size(c) for c in candidates)
    console.print(f"Found {len(candidates)} runs older than {older_than} days ({_format_size(total_size)} total):")
    for c in candidates:
        mtime_str = datetime.fromtimestamp(c.stat().st_mtime).strftime("%Y-%m-%d")
        console.print(f"  [dim]{mtime_str}[/dim]  {c.name}  ({_format_size(_run_size(c))})")

    if dry_run:
        console.print("[yellow]Dry run — nothing deleted.[/yellow]")
        return

    if not yes:
        confirm = typer.confirm(f"Delete {len(candidates)} runs ({_format_size(total_size)})? This cannot be undone.")
        if not confirm:
            console.print("[dim]Cancelled.[/dim]")
            return

    for c in candidates:
        shutil.rmtree(c)
    console.print(f"[green]Deleted {len(candidates)} runs ({_format_size(total_size)}).[/green]")


@runs_app.command("open")
def runs_open(
    run: str = typer.Argument(..., help="Run name to open in file manager"),
    artifacts: bool = typer.Option(False, "--artifacts", "-a", help="Open the artifacts/ subdirectory"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
):
    """Open a run directory in the system file manager.

    Example:
      evoscientist runs open kv-cache-v2
      evoscientist runs open kv-cache-v2 --artifacts
    """
    import subprocess
    import sys

    runs_dir = _get_runs_dir(workdir)
    run_dir = runs_dir / run
    if not run_dir.exists():
        console.print(f"[red]Run not found: {run}[/red]")
        raise typer.Exit(1)

    target = run_dir / "artifacts" if artifacts else run_dir
    if artifacts and not target.exists():
        console.print(f"[yellow]No artifacts/ directory in {run}[/yellow]")
        target = run_dir

    if sys.platform == "darwin":
        subprocess.run(["open", str(target)], check=False)
    elif sys.platform.startswith("linux"):
        subprocess.run(["xdg-open", str(target)], check=False)
    elif sys.platform == "win32":
        subprocess.run(["explorer", str(target)], check=False)
    else:
        console.print(f"[dim]{target}[/dim]")
        return

    console.print(f"[green]Opened:[/green] {target}")


@runs_app.command("check")
def runs_check(
    run: str | None = typer.Argument(None, help="Run name to check (omit for all-runs matrix)"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    all_runs: bool = typer.Option(False, "--all", "-a", help="Show matrix across all runs"),
):
    """Check pipeline completeness — verify all mandatory deliverables exist.

    Without a run name (or with --all), shows a cross-run compliance matrix.
    With a run name, shows a detailed per-phase checklist.

    Examples:
      evoscientist runs check kv-cache-v2
      evoscientist runs check --all
    """
    import re as _re

    runs_dir = _get_runs_dir(workdir)

    def _get_topic_dir(run_dir: Path) -> Path | None:
        arts = run_dir / "artifacts"
        if not arts.exists():
            return None
        topic_dirs = [d for d in arts.iterdir() if d.is_dir()]
        return max(topic_dirs, key=lambda d: d.stat().st_mtime) if topic_dirs else None

    def _build_checks(topic_dir: Path) -> list[tuple[str, bool, bool, str]]:
        def has_any(glob: str) -> bool:
            return any(True for _ in topic_dir.glob(glob))

        has_revise = False
        panel_file = topic_dir / "expert-panel-review.md"
        if panel_file.exists():
            text = panel_file.read_text(encoding="utf-8", errors="replace")
            has_revise = bool(_re.search(r"\*\*Overall:\*\*\s+REVISE|Panel Verdict:.*REVISE", text))

        # Content-level killed-ideas.md section checks (V105)
        ki_path = topic_dir / "killed-ideas.md"
        ki_text = ki_path.read_text(errors="replace") if ki_path.exists() else ""
        ki_has_pa_section = bool(_re.search(r"^## Prior Art Vicinity", ki_text, _re.MULTILINE))
        ki_has_pretriage_section = bool(_re.search(r"^## Pre-Triage", ki_text, _re.MULTILINE))

        return [
            ("landscape.md",                    True,       (topic_dir / "landscape.md").exists()),
            ("trend scout",                     False,      has_any("landscape*.md")),
            ("deep-analysis.md",                True,       (topic_dir / "deep-analysis.md").exists()),
            ("gap-map.md",                      False,      (topic_dir / "gap-map.md").exists()),
            ("questions.md",                    True,       (topic_dir / "questions.md").exists()),
            ("crystallized-methods.md",         True,       _has_crystallized_methods(topic_dir)),
            ("critic-reviews/",                 True,       has_any("critic-reviews/critic-*.md")),
            ("iterations/",                     False,      has_any("iterations/iteration-*.md")),
            ("killed-ideas.md",                 True,       ki_path.exists()),
            ("killed-ideas.md §PA-drops",       False,      ki_has_pa_section),
            ("killed-ideas.md §pre-triage",     False,      ki_has_pretriage_section),
            ("expert-panel-review.md",          True,       _expert_panel_present(topic_dir)),
            ("expert-panel-review-revised.md",  has_revise, _expert_panel_revised_present(topic_dir)),
            ("summary.md",                      True,       (topic_dir / "summary.md").exists()),
            ("report.md",                       True,       (topic_dir / "report.md").exists()),
            ("summary-plain.md ⭐",             True,       (topic_dir / "summary-plain.md").exists()),
            ("zh/summary.zh.md",                False,      (topic_dir / "zh" / "summary.zh.md").exists()),
            ("zh/summary-plain.zh.md",          False,      (topic_dir / "zh" / "summary-plain.zh.md").exists()),
        ]

    # ---- ALL RUNS COMPACT SUMMARY ----
    if all_runs or run is None:
        if not runs_dir.exists():
            console.print("[yellow]No runs directory found.[/yellow]")
            return
        run_dirs = sorted(
            [d for d in runs_dir.iterdir() if d.is_dir()],
            key=lambda d: d.stat().st_mtime, reverse=True,
        )

        # Load ideation-memory.md to check which runs have been reflected
        from ..paths import MEMORY_DIR as _MEM_DIR_CHK
        _mem_check_path = Path(_MEM_DIR_CHK) / "ideation-memory.md"
        _reflected_runs: set[str] = set()
        if _mem_check_path.exists():
            _mem_lines = _mem_check_path.read_text(errors="replace")
            for _hdr in re.finditer(r"^## \d{4}-\d{2}-\d{2} — (.+)$", _mem_lines, re.MULTILINE):
                _reflected_runs.add(_hdr.group(1).strip())

        rows: list[tuple] = []
        for run_dir in run_dirs:
            topic_dir = _get_topic_dir(run_dir)
            if not topic_dir:
                continue
            checks = _build_checks(topic_dir)
            total = len(checks)
            pass_count = sum(1 for _, _, f in checks if f)
            mandatory_fails = [lbl for lbl, m, f in checks if m and not f]
            is_complete = (topic_dir / "summary.md").exists()
            reflected = run_dir.name in _reflected_runs
            rows.append((run_dir.name, pass_count, total, mandatory_fails, is_complete, reflected))

        table = Table(title=f"Pipeline Completeness — {len(rows)} runs", show_header=True)
        table.add_column("Run", no_wrap=True)
        table.add_column("Pass", justify="right", no_wrap=True)
        table.add_column("Missing mandatory items")
        table.add_column("Reflected?", no_wrap=True)

        unreflected_complete: list[str] = []
        for name, passed, total, mfails, is_complete, reflected in rows:
            if not mfails:
                name_str = f"[green]{name}[/green]"
                miss_str = "[green]✓ all mandatory passed[/green]"
            elif len(mfails) <= 2:
                name_str = f"[yellow]{name}[/yellow]"
                miss_str = "[yellow]" + ", ".join(mfails) + "[/yellow]"
            else:
                name_str = f"[red]{name}[/red]"
                miss_str = "[red]" + ", ".join(mfails) + "[/red]"
            if reflected:
                refl_str = "[green]✓[/green]"
            elif is_complete:
                refl_str = "[yellow]–[/yellow]"
                unreflected_complete.append(name)
            else:
                refl_str = "[dim]·[/dim]"
            table.add_row(name_str, f"{passed}/{total}", miss_str, refl_str)

        console.print()
        console.print(table)
        if unreflected_complete:
            console.print(
                f"[yellow]Tip:[/yellow] {len(unreflected_complete)} completed run(s) not yet reflected — "
                f"run: [dim]evoscientist runs reflect {unreflected_complete[0]}[/dim]"
            )
        console.print("[dim]Use 'evoscientist runs check <run>' for per-phase detail[/dim]\n")
        return

    # ---- SINGLE RUN DETAIL ----
    run_dir = runs_dir / run
    if not run_dir.exists():
        console.print(f"[red]Run not found: {run}[/red]")
        raise typer.Exit(1)

    topic_dir = _get_topic_dir(run_dir)
    if not topic_dir:
        console.print(f"[yellow]No topic directory found in artifacts/[/yellow]")
        raise typer.Exit(1)

    phase_labels = [
        "Phase 1  — Landscape", "Phase 1.5 — Trend Scout", "Phase 2  — Deep Analysis",
        "Phase 2.25— Gap Map", "Phase 2.5 — Sketches", "Phase 3  — Crystallized",
        "Phase 3  — Critic ≥1", "Phase 3  — Iterations", "Phase 3  — Killed ideas",
        "Phase 3.5 — Expert Panel", "Phase 3.5 — Re-Review ⚠", "Phase 4  — Summary",
        "Phase 4  — Report", "Phase 4.5 — Plain summary", "Phase 5  — ZH summary",
        "Phase 5  — ZH plain",
    ]
    checks = _build_checks(topic_dir)
    console.print(f"\n[bold cyan]Pipeline Check:[/bold cyan] {run}  [dim]({topic_dir.name})[/dim]\n")

    passed = 0
    failed_mandatory = 0
    for (note, mandatory, found), label in zip(checks, phase_labels):
        if found:
            icon = "[green]✓[/green]"
            passed += 1
        elif mandatory:
            icon = "[red bold]✗[/red bold]"
            failed_mandatory += 1
        else:
            icon = "[yellow]–[/yellow]"
        mand_str = " [dim](mandatory)[/dim]" if mandatory else ""
        console.print(f"  {icon}  {label:<28} {note}{mand_str}")

    console.print()
    if failed_mandatory == 0:
        console.print(f"[green bold]All mandatory checks passed ({passed}/{len(checks)} total).[/green bold]")
    else:
        console.print(
            f"[red bold]{failed_mandatory} mandatory check(s) failed[/red bold] "
            f"({passed}/{len(checks)} total passed)."
        )

    # If re-review is missing, extract REVISE'd method names for actionable guidance
    panel_file = topic_dir / "expert-panel-review.md"
    revised_file = topic_dir / "expert-panel-review-revised.md"
    if panel_file.exists() and not revised_file.exists():
        panel_txt = panel_file.read_text(errors="replace")
        _ep = _parse_expert_panel(panel_txt)
        if _ep.get("revise", 0) > 0:
            # Extract method names with REVISE verdict
            _revise_pattern = re.compile(
                r"###\s+(?:Method\s+\d+:|Idea\s+\d+:|M\d+:)\s*(.+?)[\n].*?(?:Panel Verdict|Overall).*?REVISE",
                re.IGNORECASE | re.DOTALL,
            )
            _methods_revise = _revise_pattern.findall(panel_txt)
            # Simpler fallback: find lines near REVISE verdict
            if not _methods_revise:
                _lines = panel_txt.splitlines()
                _methods_revise = [
                    _lines[i - 1].lstrip("#").strip()
                    for i, l in enumerate(_lines)
                    if re.search(r"\bREVISE\b", l) and i > 0
                    and re.match(r"^#{2,4}\s+", _lines[i - 1])
                ]
            console.print()
            console.print("[bold yellow]⚠ COMPLIANCE: Unresolved REVISE verdicts require re-review[/bold yellow]")
            if _methods_revise:
                for m in _methods_revise[:5]:
                    console.print(f"  [yellow]·[/yellow] {m.strip()}")
            console.print(f"  [dim]Action: rewrite → re-run 4 experts → save to:[/dim]")
            console.print(f"  [dim]  {topic_dir / 'expert-panel-review-revised.md'}[/dim]")


@runs_app.command("report")
def runs_report(
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    output: str = typer.Option("RESULTS.md", "--output", "-o", help="Output file path"),
    completed_only: bool = typer.Option(
        True, "--completed-only/--all", help="Include only completed runs (default: True)"
    ),
):
    """Generate a cross-run research report.

    Collects summaries from all runs and writes a single RESULTS.md overview.

    Example:
      evoscientist runs report
      evoscientist runs report --all --output ALL_RUNS.md
    """
    runs_dir = _get_runs_dir(workdir)
    if not runs_dir.exists():
        console.print(f"[yellow]Runs directory not found: {runs_dir}[/yellow]")
        return

    from ..tools.run_inspector import _read_run_status_json, _rel_time

    sections: list[str] = []
    run_dirs = sorted(runs_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)

    found = 0
    skipped = 0
    for run_dir in run_dirs:
        if not run_dir.is_dir():
            continue
        status_data = _read_run_status_json(run_dir)
        rs = status_data.get("status", "unknown")
        if completed_only and rs not in ("completed", "unknown"):
            skipped += 1
            continue

        artifacts_dir = run_dir / "artifacts"
        if not artifacts_dir.exists():
            continue

        # Collect summaries: prefer summary-plain.*.md, fallback to summary.md
        summary_text = ""
        for pattern in ["**/summary-plain.*.md", "**/summary.md", "**/summary-plain.md"]:
            matches = sorted(artifacts_dir.glob(pattern))
            if matches:
                # Take the first match (usually the target-topic one)
                summary_text = matches[0].read_text(encoding="utf-8", errors="replace")
                break

        if not summary_text:
            continue

        mtime_str = _rel_time(run_dir.stat().st_mtime)
        started = status_data.get("started_at", "")
        ended = status_data.get("ended_at", "")
        time_str = f"started {started}" if started else f"last modified {mtime_str}"
        if ended:
            time_str += f" → ended {ended}"

        sections.append(
            f"## {run_dir.name}\n\n"
            f"**Status:** {rs}  |  **{time_str}**\n\n"
            + summary_text.strip()
        )
        found += 1

    if not sections:
        console.print("[yellow]No runs with summaries found.[/yellow]")
        return

    # --- Build analytics header ---
    total_pass = total_revise = total_reject = total_ep = 0
    all_critic_scores: list[float] = []
    topic_counts: dict[str, int] = {}
    method_counts: dict[str, int] = {}

    for run_dir in run_dirs:
        if not run_dir.is_dir():
            continue
        arts = run_dir / "artifacts"
        if not arts.exists():
            continue
        for ep_file in arts.rglob("expert-panel-review*.md"):
            ep = _parse_expert_panel(ep_file.read_text(errors="replace"))
            total_pass += ep.get("pass_", 0)
            total_revise += ep.get("revise", 0)
            total_reject += ep.get("reject", 0)
            total_ep += ep.get("total", 0)
        for cf in arts.rglob("critic-*.md"):
            pc = _parse_critic_review(cf.read_text(errors="replace"))
            s = pc.get("avg_score")
            if s is not None:
                all_critic_scores.append(float(s))
        # topic classification
        for kw, topics in _TOPIC_KEYWORDS.items():
            if any(t.lower() in run_dir.name.lower() for t in topics):
                topic_counts[kw] = topic_counts.get(kw, 0) + 1
                break
        else:
            topic_counts["other"] = topic_counts.get("other", 0) + 1
        # method counting
        for cm_file in arts.rglob("crystallized-methods.md"):
            for mc, keywords in _METHOD_CATEGORIES.items():
                txt = cm_file.read_text(errors="replace").lower()
                if any(k in txt for k in keywords):
                    method_counts[mc] = method_counts.get(mc, 0) + 1

    ep_line = "—"
    if total_ep > 0:
        ep_line = (
            f"{total_pass} PASS / {total_revise} REVISE / {total_reject} REJECT  "
            f"({int(total_pass / total_ep * 100)}% PASS rate)"
        )
    critic_line = (
        f"{sum(all_critic_scores) / len(all_critic_scores):.1f}/10  "
        f"({len(all_critic_scores)} critic files)"
        if all_critic_scores else "—"
    )
    top_topics = sorted(topic_counts.items(), key=lambda x: -x[1])[:5]
    topics_line = ", ".join(f"{t} ({n})" for t, n in top_topics) if top_topics else "—"

    analytics_header = (
        "## Portfolio Analytics\n\n"
        f"| Metric | Value |\n"
        f"|--------|-------|\n"
        f"| Runs with summaries | {found} |\n"
        f"| Expert panel verdicts | {ep_line} |\n"
        f"| Critic avg score | {critic_line} |\n"
        f"| Top research topics | {topics_line} |\n"
    )

    report_path = Path(output) if Path(output).is_absolute() else runs_dir.parent / output
    report = (
        f"# EvoScientist Research Report\n\n"
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n"
        f"**Runs included:** {found}  \n"
        f"**Workspace:** {runs_dir}\n\n"
        "---\n\n"
        + analytics_header
        + "\n\n---\n\n"
        + "\n\n---\n\n".join(sections)
    )
    report_path.write_text(report, encoding="utf-8")
    console.print(
        f"[green]Report written:[/green] {report_path}  "
        f"[dim]({found} runs, {skipped} skipped)[/dim]"
    )


@runs_app.command("diff")
def runs_diff(
    run_a: str = typer.Argument(..., help="First run name (older / baseline)"),
    run_b: str = typer.Argument(..., help="Second run name (newer / comparison)"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
):
    """Compare two runs: artifact counts, idea survival, and summary diff.

    Example:
      evoscientist runs diff kv-cache-v1 kv-cache-v2
    """
    import difflib

    runs_dir = _get_runs_dir(workdir)
    dir_a = runs_dir / run_a
    dir_b = runs_dir / run_b

    if not dir_a.exists():
        console.print(f"[red]Run not found: {run_a}[/red]")
        raise typer.Exit(1)
    if not dir_b.exists():
        console.print(f"[red]Run not found: {run_b}[/red]")
        raise typer.Exit(1)

    from ..tools.run_inspector import _read_run_status_json

    def _artifacts(run_dir: Path) -> list[str]:
        arts_dir = run_dir / "artifacts"
        if not arts_dir.exists():
            return []
        return sorted(str(p.relative_to(arts_dir)) for p in arts_dir.rglob("*") if p.is_file())

    def _read_best_summary(run_dir: Path) -> str:
        arts = run_dir / "artifacts"
        if not arts.exists():
            return ""
        for pattern in ["**/summary-plain.*.md", "**/summary.md", "**/summary-plain.md"]:
            matches = sorted(arts.glob(pattern))
            if matches:
                return matches[0].read_text(encoding="utf-8", errors="replace")
        return ""

    arts_a = _artifacts(dir_a)
    arts_b = _artifacts(dir_b)
    status_a = _read_run_status_json(dir_a)
    status_b = _read_run_status_json(dir_b)

    console.print(f"\n[bold cyan]Diff:[/bold cyan] {run_a}  →  {run_b}\n")

    # --- Status comparison ---
    table = Table(show_header=True, title="Run Metadata")
    table.add_column("Field")
    table.add_column(run_a, style="yellow")
    table.add_column(run_b, style="green")
    for key in ("run_status", "started_at", "ended_at", "current_phase"):
        table.add_row(key, status_a.get(key, "—"), status_b.get(key, "—"))
    table.add_row("artifacts", str(len(arts_a)), str(len(arts_b)))
    table.add_row("size", _format_size(_run_size(dir_a)), _format_size(_run_size(dir_b)))
    console.print(table)

    # --- Quality metrics comparison ---
    def _collect_quality(run_dir: Path) -> dict:
        arts = run_dir / "artifacts"
        ep = {"pass_": 0, "revise": 0, "reject": 0, "total": 0}
        critic_scores: list[float] = []
        critic_files = 0
        if arts.exists():
            for ep_file in arts.rglob("expert-panel-review*.md"):
                parsed = _parse_expert_panel(ep_file.read_text(errors="replace"))
                ep["pass_"] += parsed.get("pass_", 0)
                ep["revise"] += parsed.get("revise", 0)
                ep["reject"] += parsed.get("reject", 0)
                ep["total"] += parsed.get("total", 0)
            for cf in sorted(arts.rglob("critic-*.md")):
                parsed_c = _parse_critic_review(cf.read_text(errors="replace"))
                s = parsed_c.get("avg_score")
                if s is not None:
                    critic_scores.append(float(s))
                    critic_files += 1
        return {
            "ep": ep,
            "critic_avg": sum(critic_scores) / len(critic_scores) if critic_scores else None,
            "critic_rounds": critic_files,
        }

    def _fmt_ep(ep: dict) -> str:
        if ep["total"] == 0:
            return "—"
        pct = int(ep["pass_"] / ep["total"] * 100)
        return f"{ep['pass_']}P/{ep['revise']}R/{ep['reject']}X  ({pct}% PASS)"

    def _fmt_critic(q: dict) -> str:
        if q["critic_avg"] is None:
            return "—"
        return f"{q['critic_avg']:.1f}/10  ({q['critic_rounds']} rounds)"

    qa = _collect_quality(dir_a)
    qb = _collect_quality(dir_b)

    qtable = Table(show_header=True, title="Quality Metrics")
    qtable.add_column("Metric")
    qtable.add_column(run_a, style="yellow")
    qtable.add_column(run_b, style="green")
    qtable.add_column("Δ", style="bold")

    # Expert panel row
    ep_a_str = _fmt_ep(qa["ep"])
    ep_b_str = _fmt_ep(qb["ep"])
    ep_delta = "—"
    if qa["ep"]["total"] > 0 and qb["ep"]["total"] > 0:
        pct_a = qa["ep"]["pass_"] / qa["ep"]["total"] * 100
        pct_b = qb["ep"]["pass_"] / qb["ep"]["total"] * 100
        delta = pct_b - pct_a
        sign = "+" if delta >= 0 else ""
        color = "green" if delta > 0 else ("red" if delta < 0 else "dim")
        ep_delta = f"[{color}]{sign}{delta:.0f}%[/{color}]"
    qtable.add_row("Expert Panel", ep_a_str, ep_b_str, ep_delta)

    # Critic score row
    cr_a_str = _fmt_critic(qa)
    cr_b_str = _fmt_critic(qb)
    cr_delta = "—"
    if qa["critic_avg"] is not None and qb["critic_avg"] is not None:
        delta = qb["critic_avg"] - qa["critic_avg"]
        sign = "+" if delta >= 0 else ""
        color = "green" if delta > 0 else ("red" if delta < 0 else "dim")
        cr_delta = f"[{color}]{sign}{delta:.1f}[/{color}]"
    qtable.add_row("Critic avg", cr_a_str, cr_b_str, cr_delta)

    console.print(qtable)

    # --- Artifact diff (files added / removed) ---
    set_a = set(arts_a)
    set_b = set(arts_b)
    added = sorted(set_b - set_a)
    removed = sorted(set_a - set_b)
    if added:
        console.print(f"\n[green bold]Files added in {run_b} ({len(added)}):[/green bold]")
        for f in added[:20]:
            console.print(f"  [green]+  {f}[/green]")
    if removed:
        console.print(f"\n[red bold]Files removed from {run_a} ({len(removed)}):[/red bold]")
        for f in removed[:20]:
            console.print(f"  [red]-  {f}[/red]")

    # --- Summary text diff ---
    summary_a = _read_best_summary(dir_a)
    summary_b = _read_best_summary(dir_b)
    if summary_a and summary_b:
        lines_a = summary_a.splitlines(keepends=True)
        lines_b = summary_b.splitlines(keepends=True)
        diff = list(difflib.unified_diff(
            lines_a, lines_b,
            fromfile=f"{run_a}/summary",
            tofile=f"{run_b}/summary",
            n=2,
        ))
        if diff:
            console.print(f"\n[bold]Summary diff (first 60 lines):[/bold]")
            for line in diff[:60]:
                if line.startswith("+"):
                    console.print(f"[green]{line.rstrip()}[/green]")
                elif line.startswith("-"):
                    console.print(f"[red]{line.rstrip()}[/red]")
                else:
                    console.print(f"[dim]{line.rstrip()}[/dim]")
            if len(diff) > 60:
                console.print(f"[dim]... {len(diff) - 60} more diff lines[/dim]")
        else:
            console.print("\n[green]Summaries are identical.[/green]")
    elif not summary_a:
        console.print(f"\n[yellow]No summary found for {run_a}[/yellow]")
    elif not summary_b:
        console.print(f"\n[yellow]No summary found for {run_b}[/yellow]")


# ---------------------------------------------------------------------------
# Critic score helpers
# ---------------------------------------------------------------------------

def _parse_critic_review(text: str) -> dict:
    """Parse a critic-N.md file and return score/verdict summary."""
    import re

    scores = [float(m) for m in re.findall(r"\*\*Score:\s*(\d+(?:\.\d+)?)/10\*\*", text)]
    scores += [float(m) for m in re.findall(r"\*\*Score:\*\*\s+(\d+(?:\.\d+)?)/10", text)]
    # Format 3: "**Verdict Score:** 5.5/10"
    scores += [float(m) for m in re.findall(r"\*\*Verdict Score:\*\*\s+(\d+(?:\.\d+)?)/10", text)]
    # Format 4: JSON block with "overall": N.N
    if not scores:
        scores = [float(v) for v in re.findall(r'"overall":\s*(\d+(?:\.\d+)?)', text)]
    # Format 5: summary table "| Method | Score | ..." — only Overall/summary score column
    # Identify summary tables by looking for a header row with "Score" in col 1 or 2
    # then parse only those rows, avoiding per-dimension sub-tables.
    if not scores:
        _DIM_SKIP = {"novelty", "depth", "clarity", "action", "cross", "method_novelty",
                     "criterion", "actionability", "cross_insight", "figure", "paper",
                     "pilot", "dimension", "metric", "score", "evidence", "---", ""}
        _in_score_table = False
        _score_col: int | None = None
        for line in text.splitlines():
            line = line.strip()
            if not line.startswith("|") or not line.endswith("|"):
                _in_score_table = False
                _score_col = None
                continue
            cols = [p.strip().strip("*").strip() for p in line.split("|")][1:-1]
            if not cols:
                continue
            # Detect header row: "| Method | Score | ..." or "| Method | Novelty | Overall |..."
            c0 = cols[0].lower()
            if c0 in {"method", "run", "idea"}:
                # Find which column holds "Score" or "Overall"
                for ci, h in enumerate(cols[1:], 1):
                    if h.lower() in {"score", "overall", "avg score", "avg"}:
                        _in_score_table = True
                        _score_col = ci
                        break
                continue
            # Separator row
            if c0.startswith("-") or c0.startswith("="):
                continue
            # Data row — only parse if we're in a score table and col is known
            if _in_score_table and _score_col is not None and c0 not in _DIM_SKIP:
                if _score_col < len(cols):
                    cell = cols[_score_col]
                    if re.fullmatch(r"\d+(?:\.\d+)?", cell):
                        val = float(cell)
                        if 0.0 < val <= 10.0:
                            scores.append(val)
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0

    # Executive summary table counts
    def _count(label: str) -> int:
        m = re.search(rf"\|\s*\*{{0,2}}{re.escape(label)}\*{{0,2}}\s*\|\s*\*{{0,2}}(\d+)", text)
        return int(m.group(1)) if m else 0

    total = _count("Total methods evaluated")
    pass_ = _count("PASS")
    revise = _count("REVISE")
    fail = _count("FAIL")
    pivot = _count("PIVOT")

    # Fallback: count per-method verdicts if executive summary not found
    if total == 0 and len(scores) > 0:
        total = len(scores)
        per_verdicts = re.findall(r"\*\*Verdict:\*\*\s+(PASS|REVISE|FAIL|REJECT)", text)
        pass_ = per_verdicts.count("PASS")
        revise = per_verdicts.count("REVISE")
        fail = per_verdicts.count("FAIL") + per_verdicts.count("REJECT")

    kill_m = re.search(r"Kill rate[^|]*\|\s*\*{0,2}(\d+)%", text)
    kill_rate = int(kill_m.group(1)) if kill_m else None

    return {
        "total": total,
        "pass_": pass_,
        "revise": revise,
        "fail": fail,
        "pivot": pivot,
        "avg_score": avg_score,
        "kill_rate": kill_rate,
        "score_count": len(scores),
    }


@runs_app.command("critic")
def runs_critic(
    run: str = typer.Argument(..., help="Run name to show critic score evolution"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
):
    """Show critic score evolution across Phase 3 iterations for a run.

    Example:
      evoscientist runs critic loop-p2-r3
    """
    import re

    runs_dir = _get_runs_dir(workdir)
    run_dir = runs_dir / run
    if not run_dir.exists():
        console.print(f"[red]Run not found: {run}[/red]")
        raise typer.Exit(1)

    arts = run_dir / "artifacts"
    if not arts.exists():
        console.print(f"[yellow]No artifacts in {run}[/yellow]")
        raise typer.Exit(1)

    critic_files = sorted(arts.rglob("critic-*.md"))
    if not critic_files:
        console.print(f"[yellow]No critic review files found in {run}[/yellow]")
        raise typer.Exit(1)

    def _iter_label(p: Path) -> str:
        m = re.search(r"critic-(\w+)\.md$", p.name)
        return m.group(1) if m else p.name

    rounds = []
    for cf in critic_files:
        label = _iter_label(cf)
        text = cf.read_text(encoding="utf-8", errors="replace")
        stats = _parse_critic_review(text)
        rounds.append((label, stats))

    console.print(f"\n[bold cyan]Critic Score Evolution:[/bold cyan] {run}\n")

    table = Table(show_header=True)
    table.add_column("Round")
    table.add_column("Total", justify="right")
    table.add_column("Avg Score", justify="right")
    table.add_column("PASS", justify="right")
    table.add_column("REVISE", justify="right")
    table.add_column("FAIL/PIVOT", justify="right")
    table.add_column("Kill Rate", justify="right")

    for label, s in rounds:
        score_str = f"[bold]{s['avg_score']}[/bold]" if s["avg_score"] >= 7.0 else f"[yellow]{s['avg_score']}[/yellow]"
        kill_str = (f"[green]{s['kill_rate']}%[/green]" if s["kill_rate"] and s["kill_rate"] >= 30
                    else f"[yellow]{s['kill_rate']}%[/yellow]" if s["kill_rate"] is not None
                    else "[dim]—[/dim]")
        table.add_row(
            label,
            str(s["total"]) if s["total"] else str(s["score_count"]),
            score_str,
            f"[green]{s['pass_']}[/green]" if s["pass_"] else "0",
            f"[yellow]{s['revise']}[/yellow]" if s["revise"] else "0",
            str(s["fail"] + s["pivot"]) if (s["fail"] + s["pivot"]) else "0",
            kill_str,
        )

    console.print(table)

    # Score trend summary + sparkline
    scores_by_round = [s["avg_score"] for _, s in rounds if s["avg_score"] > 0]
    if len(scores_by_round) >= 2:
        delta = round(scores_by_round[-1] - scores_by_round[0], 1)
        trend = f"[green]+{delta}[/green]" if delta > 0 else f"[red]{delta}[/red]" if delta < 0 else "[dim]±0[/dim]"
        console.print(f"Score trend: {scores_by_round[0]} → {scores_by_round[-1]} ({trend} over {len(rounds)} rounds)")
        # ASCII sparkline (scale 0-10 across 8 block levels)
        _bars = "▁▂▃▄▅▆▇█"
        _spark = "".join(_bars[min(7, int(v / 10 * 8))] for v in scores_by_round)
        console.print(f"Sparkline:   {_spark}  (scale 0–10)")


# ---------------------------------------------------------------------------
# Expert panel stats helpers
# ---------------------------------------------------------------------------

def _parse_expert_panel(text: str) -> dict:
    """Parse expert-panel-review.md and return verdict counts.

    Returns dict with keys:
      total, pass_, revise, reject,
      concern_a, concern_b, concern_c, concern_d (counts of non-PASS per expert)
    """
    import re

    total = pass_ = revise = reject = 0
    concern = {"a": 0, "b": 0, "c": 0, "d": 0}

    # Format 1: newer per-method headers
    # "### Panel Verdict: ✅ PASS"  / "⚠️ REVISE" / "❌ REJECT"
    panel_verdicts = re.findall(
        r"###\s+Panel Verdict:\s+[✅⚠️❌🚫]*\s*(PASS|REVISE|REJECT)",
        text,
    )
    if panel_verdicts:
        for v in panel_verdicts:
            total += 1
            if v == "PASS":
                pass_ += 1
            elif v == "REVISE":
                revise += 1
            else:
                reject += 1
        # Individual expert verdicts: "### Expert A (Systems): ✅ PASS" / "⚠️ REVISE"
        for label, key in [("A", "a"), ("B", "b"), ("C", "c"), ("D", "d")]:
            hits = re.findall(
                rf"###\s+Expert {label}[^:]*:\s+[✅⚠️❌🚫]*\s*(PASS|REVISE|REJECT|CONCERN|DUPLICATE|CONFUSING)",
                text,
            )
            concern[key] = sum(1 for h in hits if h != "PASS")

    # Format 2.5: "**Final Verdict: REVISE**" (bold inline style used by long-video-efficiency run)
    if not panel_verdicts:
        final_inline = re.findall(
            r"\*\*Final Verdict:\s*[✅⚠️❌🚫]*\s*(PASS|REVISE|REJECT)\*\*",
            text,
        )
        if final_inline:
            for v in final_inline:
                total += 1
                if v == "PASS":
                    pass_ += 1
                elif v == "REVISE":
                    revise += 1
                else:
                    reject += 1
            _pass_like = {"PASS", "CLEAR", "CRYSTAL_CLEAR", "SOUND", "APPROVED", "OK",
                           "CONFIRMED_NOVEL", "MOSTLY_CLEAR", "NOVEL"}
            for label, key in [("A", "a"), ("B", "b"), ("C", "c"), ("D", "d")]:
                hits = re.findall(
                    rf"###\s+Expert {label}[^:]*:\s+(\w+)",
                    text,
                )
                concern[key] = sum(1 for h in hits if h.upper() not in _pass_like)
            panel_verdicts = final_inline

    # Format 3: "### FINAL VERDICT: REVISE" (val-kvcache-v3 style)
    if not panel_verdicts:
        final_verdicts = re.findall(r"###\s+FINAL VERDICT:\s*(PASS|REVISE|REJECT)", text)
        if final_verdicts:
            for v in final_verdicts:
                total += 1
                if v == "PASS":
                    pass_ += 1
                elif v == "REVISE":
                    revise += 1
                else:
                    reject += 1
            # Expert concerns: non-standard vocab (NEEDS_WORK, SHAKY, etc.) map to concern
            _pass_like = {"PASS", "CLEAR", "CRYSTAL_CLEAR", "SOUND", "APPROVED", "OK", "PASS_CONDITIONAL"}
            for label, key in [("A", "a"), ("B", "b"), ("C", "c"), ("D", "d")]:
                hits = re.findall(
                    rf"###\s+Expert {label}[^:]*:\s+(\w+)",
                    text,
                )
                concern[key] = sum(1 for h in hits if h.upper() not in _pass_like)
            panel_verdicts = final_verdicts  # mark as found so Format 2 is skipped

    # Format 2: "- **Overall:** REVISE/REJECT/PASS"
    if not panel_verdicts:
        overall_hits = re.findall(r"\*\*Overall:\*\*\s+(PASS|REVISE|REJECT)", text)
        for v in overall_hits:
            total += 1
            if v == "PASS":
                pass_ += 1
            elif v == "REVISE":
                revise += 1
            else:
                reject += 1
        # Parse the summary table — find the section, then parse line by line to
        # avoid cross-line regex confusion.
        # Table rows: | Method | PASS | **CONCERN** | PASS | PASS | REVISE |
        concern_keywords = {"CONCERN", "CONFUSING", "DUPLICATE", "REVISE", "REJECT"}
        header_keywords = {"Systems", "Theory", "Clarity", "Art", "Method", "Overall"}
        for line in text.splitlines():
            line = line.strip()
            if not line.startswith("|") or not line.endswith("|"):
                continue
            parts = [p.strip().strip("*").strip() for p in line.split("|")]
            # parts[0] = "" (before first |), parts[-1] = "" (after last |)
            # content parts = parts[1:-1]
            cols = parts[1:-1]
            # Expect at least 6 columns: Method, A, B, C, D, Overall
            if len(cols) < 6:
                continue
            # Skip header and separator rows
            if any(h in cols[0] for h in header_keywords):
                continue
            if cols[0].startswith("-") or cols[0].startswith("="):
                continue
            for i, key in enumerate(["a", "b", "c", "d"]):
                cell = cols[i + 1].upper()
                if any(kw in cell for kw in concern_keywords):
                    concern[key] += 1

    return {
        "total": total,
        "pass_": pass_,
        "revise": revise,
        "reject": reject,
        "concern_a": concern["a"],
        "concern_b": concern["b"],
        "concern_c": concern["c"],
        "concern_d": concern["d"],
    }


def _find_expert_panel_file(run_dir: Path) -> Path | None:
    arts = run_dir / "artifacts"
    if not arts.exists():
        return None
    # rglob already descends into subdirs, so this handles both
    # `{td}/expert-panel-review.md` and nested `{td}/expert-panel/expert-panel-review.md`
    matches = list(arts.rglob("expert-panel-review.md"))
    return matches[0] if matches else None


def _find_crystallized_methods(topic_dir: Path) -> list[Path]:
    """Return crystallized-methods files (single / batched / iterations subdir).

    Pipeline may produce any of:
      - flat: `crystallized-methods.md`
      - batched: `crystallized-methods-batch1.md`, `crystallized-methods-batch2.md`, ...
      - nested (V156+): `iterations/crystallized-methods.md`

    Search order: flat single → flat batched → iterations/ subdir.
    """
    single = topic_dir / "crystallized-methods.md"
    if single.exists():
        return [single]
    batched = sorted(topic_dir.glob("crystallized-methods-batch*.md"))
    if batched:
        return batched
    iter_single = topic_dir / "iterations" / "crystallized-methods.md"
    if iter_single.exists():
        return [iter_single]
    iter_batched = sorted((topic_dir / "iterations").glob("crystallized-methods-batch*.md"))
    return iter_batched


def _has_crystallized_methods(topic_dir: Path) -> bool:
    return bool(_find_crystallized_methods(topic_dir))


def _read_crystallized_methods(topic_dir: Path) -> str:
    """Return concatenated content of all crystallized-methods file(s)."""
    files = _find_crystallized_methods(topic_dir)
    if not files:
        return ""
    return "\n\n".join(p.read_text(errors="replace") for p in files)


def _expert_panel_present(topic_dir: Path) -> bool:
    """Panel review is present if any of: flat file, nested subdir file, or
    a reviews directory (expert-panel/ OR expert-reviews/) with ≥ 3 expert .md files.
    The reviews-directory layout counts because Phase 3.5 ran per-expert even if
    the aggregator file wasn't produced.
    """
    if (topic_dir / "expert-panel-review.md").exists():
        return True
    for subdir in (topic_dir / "expert-panel", topic_dir / "expert-reviews"):
        if not subdir.is_dir():
            continue
        if (subdir / "expert-panel-review.md").exists():
            return True
        # ≥ 3 per-expert review .md files qualifies as "panel ran"
        expert_files = list(subdir.glob("expert-*.md"))
        if len(expert_files) >= 3:
            return True
    return False


def _expert_panel_revised_present(topic_dir: Path) -> bool:
    if (topic_dir / "expert-panel-review-revised.md").exists():
        return True
    for subdir in (topic_dir / "expert-panel", topic_dir / "expert-reviews"):
        if (subdir / "expert-panel-review-revised.md").exists():
            return True
        # Any per-expert revised file also counts
        if subdir.is_dir() and list(subdir.glob("expert-*-revised.md")):
            return True
    return False


@runs_app.command("timeline")
def runs_timeline(
    run: str | None = typer.Argument(None, help="Run name (default: most recent run; omit with --all for cross-run averages)"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    all_runs: bool = typer.Option(False, "--all", "-a", help="Cross-run phase duration averages"),
):
    """Show phase timeline and durations for a run.

    Reads phase_log from .run-status.json (runs after V28), or infers phase
    start times from artifact file modification timestamps for older runs.
    With --all, shows average phase durations across all runs.

    Examples:
      evoscientist runs timeline my-run
      evoscientist runs timeline
      evoscientist runs timeline --all
    """
    import json as _json
    from datetime import datetime as _dt

    _fmt = "%Y-%m-%d %H:%M:%S"

    def _secs_to_str(secs: int) -> str:
        if secs >= 3600:
            return f"{secs // 3600}h {(secs % 3600) // 60}m"
        if secs >= 60:
            return f"{secs // 60}m {secs % 60}s"
        return f"{secs}s"

    runs_dir = _get_runs_dir(workdir)
    if not runs_dir.exists():
        console.print("[yellow]No runs directory found.[/yellow]")
        return

    # ---- ALL RUNS AVERAGE ----
    if all_runs:
        _PHASE_KEYS = [
            ("landscape.md",                 "Phase 1  Landscape"),
            ("deep-analysis.md",             "Phase 2  Deep Analysis"),
            ("gap-map.md",                   "Phase 2.25 Gap Map"),
            ("questions.md",                 "Phase 2.5 Sketches"),
            ("crystallized-methods.md",      "Phase 3  Crystallized"),
            ("critic-reviews/critic-*.md",   "Phase 3  Critic"),
            ("expert-panel-review.md",       "Phase 3.5 Expert Panel"),
            ("summary.md",                   "Phase 4  Summary"),
            ("summary-plain.md",             "Phase 4.5 Plain"),
            ("zh/summary.zh.md",             "Phase 5  Translation"),
        ]

        from collections import defaultdict
        phase_secs: dict[str, list[int]] = defaultdict(list)
        total_secs_list: list[int] = []

        all_run_dirs = sorted(
            [d for d in runs_dir.iterdir() if d.is_dir()],
            key=lambda d: d.stat().st_mtime, reverse=True,
        )
        processed = 0
        for rd in all_run_dirs:
            arts = rd / "artifacts"
            topic_dirs = [d for d in arts.iterdir() if d.is_dir()] if arts.exists() else []
            if not topic_dirs:
                continue
            td = max(topic_dirs, key=lambda d: d.stat().st_mtime)

            timestamps: list[tuple[str, _dt]] = []
            for glob_or_name, label in _PHASE_KEYS:
                if "*" in glob_or_name:
                    matches = sorted(td.glob(glob_or_name), key=lambda p: p.stat().st_mtime)
                    ts = _dt.fromtimestamp(matches[0].stat().st_mtime) if matches else None
                else:
                    p = td / Path(glob_or_name)
                    ts = _dt.fromtimestamp(p.stat().st_mtime) if p.exists() else None
                if ts:
                    timestamps.append((label, ts))

            if len(timestamps) < 3:
                continue
            timestamps.sort(key=lambda x: x[1])
            processed += 1

            for i, (label, ts) in enumerate(timestamps):
                next_ts = timestamps[i + 1][1] if i + 1 < len(timestamps) else None
                if next_ts:
                    phase_secs[label].append(int((next_ts - ts).total_seconds()))

            run_secs = int((timestamps[-1][1] - timestamps[0][1]).total_seconds())
            total_secs_list.append(run_secs)

        if not phase_secs:
            console.print("[yellow]No runs with sufficient artifact data.[/yellow]")
            return

        console.print()
        console.print(f"[bold]Phase Duration Averages — {processed} runs[/bold]")
        table = Table(show_header=True)
        table.add_column("Phase")
        table.add_column("Avg", justify="right")
        table.add_column("Min", justify="right")
        table.add_column("Max", justify="right")
        table.add_column("Runs", justify="right", style="dim")

        all_labels_seen: list[str] = []
        for _, label in _PHASE_KEYS:
            if label in phase_secs:
                all_labels_seen.append(label)

        # Identify bottleneck: phase with highest average duration
        avgs = {lbl: int(sum(phase_secs[lbl]) / len(phase_secs[lbl])) for lbl in all_labels_seen}
        bottleneck = max(avgs, key=avgs.__getitem__)

        for label in all_labels_seen:
            vals = phase_secs[label]
            avg = avgs[label]
            is_bottleneck = label == bottleneck
            avg_str = f"[bold red]{_secs_to_str(avg)} ⚠[/bold red]" if is_bottleneck else _secs_to_str(avg)
            table.add_row(label, avg_str, _secs_to_str(min(vals)), _secs_to_str(max(vals)), str(len(vals)))

        console.print(table)
        if total_secs_list:
            avg_total = int(sum(total_secs_list) / len(total_secs_list))
            console.print(f"\n  Average total run time: [bold]{_secs_to_str(avg_total)}[/bold]  (over {len(total_secs_list)} runs)")
        console.print("[dim](durations inferred from artifact modification times)[/dim]\n")
        return

    # ---- SINGLE RUN ----
    if run:
        run_dir = runs_dir / run
        if not run_dir.exists():
            console.print(f"[red]Run not found: {run}[/red]")
            raise typer.Exit(1)
    else:
        run_dirs = [d for d in runs_dir.iterdir() if d.is_dir()]
        if not run_dirs:
            console.print("[yellow]No runs found.[/yellow]")
            return
        run_dir = max(run_dirs, key=lambda d: d.stat().st_mtime)

    # Try .run-status.json phase_log first (V28+)
    status_path = run_dir / ".run-status.json"
    phase_log: list = []
    ended_at_str = ""
    started_at_str = ""
    data_source = "inferred from artifact timestamps"

    if status_path.exists():
        data = _json.loads(status_path.read_text(encoding="utf-8"))
        phase_log = data.get("phase_log", [])
        ended_at_str = data.get("ended_at", "")
        started_at_str = data.get("started_at", "")
        if phase_log:
            data_source = ".run-status.json phase_log"

    # Fallback: infer from artifact file mtimes
    if not phase_log:
        arts = run_dir / "artifacts"
        topic_dirs = [d for d in arts.iterdir() if d.is_dir()] if arts.exists() else []
        td = max(topic_dirs, key=lambda d: d.stat().st_mtime) if topic_dirs else None
        if not td:
            console.print(f"[yellow]No artifacts found for {run_dir.name}.[/yellow]")
            return

        def _mtime(p: Path) -> _dt | None:
            return _dt.fromtimestamp(p.stat().st_mtime) if p.exists() else None

        def _mtime_first(glob: str) -> _dt | None:
            matches = sorted(td.glob(glob), key=lambda p: p.stat().st_mtime)
            return _dt.fromtimestamp(matches[0].stat().st_mtime) if matches else None

        candidates = [
            ("Phase 1  — Landscape",     _mtime(td / "landscape.md")),
            ("Phase 2  — Deep Analysis", _mtime(td / "deep-analysis.md")),
            ("Phase 2.25 — Gap Map",     _mtime(td / "gap-map.md")),
            ("Phase 2.5 — Sketches",     _mtime(td / "questions.md")),
            ("Phase 3  — Crystallized",  _mtime(td / "crystallized-methods.md")),
            ("Phase 3  — Critic",        _mtime_first("critic-reviews/critic-*.md")),
            ("Phase 3.5 — Expert Panel", _mtime(td / "expert-panel-review.md")),
            ("Phase 4  — Summary",       _mtime(td / "summary.md")),
            ("Phase 4.5 — Plain",        _mtime(td / "summary-plain.md")),
            ("Phase 5  — Translation",   _mtime(td / "zh" / "summary.zh.md")),
        ]
        for label, ts in candidates:
            if ts:
                phase_log.append({"phase": label, "started_at": ts.strftime(_fmt)})

        phase_log.sort(key=lambda e: e["started_at"])
        if phase_log:
            started_at_str = phase_log[0]["started_at"]
            # Last artifact mtime = approximate end
            last_file = max(
                (p for p in td.rglob("*") if p.is_file()),
                key=lambda p: p.stat().st_mtime,
                default=None,
            )
            if last_file:
                ended_at_str = _dt.fromtimestamp(last_file.stat().st_mtime).strftime(_fmt)

    if not phase_log:
        console.print(f"[yellow]No phase data found for {run_dir.name}.[/yellow]")
        return

    console.print()
    console.print(f"[bold]Phase Timeline — {run_dir.name}[/bold]  [dim]({data_source})[/dim]")
    table = Table(show_header=True)
    table.add_column("#", justify="right", style="dim")
    table.add_column("Phase")
    table.add_column("Started at")
    table.add_column("Duration", justify="right")

    for i, entry in enumerate(phase_log):
        phase_name = entry.get("phase", "?")
        started = entry.get("started_at", "")
        next_ts = phase_log[i + 1].get("started_at", "") if i + 1 < len(phase_log) else ended_at_str
        duration_str = ""
        if started and next_ts:
            try:
                secs = int((_dt.strptime(next_ts, _fmt) - _dt.strptime(started, _fmt)).total_seconds())
                duration_str = _secs_to_str(secs) if secs >= 0 else ""
            except ValueError:
                pass
        table.add_row(str(i + 1), phase_name, started, duration_str)

    console.print(table)
    if started_at_str and ended_at_str:
        try:
            secs = int((_dt.strptime(ended_at_str, _fmt) - _dt.strptime(started_at_str, _fmt)).total_seconds())
            console.print(f"\n  Total run time: [bold]{_secs_to_str(secs)}[/bold]")
        except ValueError:
            pass
    console.print()


@runs_app.command("log")
def runs_log(
    run: str | None = typer.Argument(None, help="Run name (default: most recent run)"),
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root")] = None,
    tail: Annotated[int, typer.Option("--tail", "-n", help="Show last N lines")] = 80,
    grep: Annotated[str | None, typer.Option("--grep", "-g", help="Filter lines containing pattern")] = None,
    phase: Annotated[str | None, typer.Option("--phase", "-p", help="Filter lines containing phase name (e.g. 'Phase 3')")] = None,
):
    """View a run's log.txt (LLM output, phase transitions, decisions).

    \b
    Examples:
      evoscientist runs log                          # last 80 lines of most recent run
      evoscientist runs log kv-routing-v1 --tail 200
      evoscientist runs log kv-routing-v1 --grep "REVISE"
      evoscientist runs log kv-routing-v1 --phase "Phase 3"
    """
    import re as _re

    runs_dir = _get_runs_dir(workdir)
    if run:
        run_dir = runs_dir / run
        if not run_dir.exists():
            console.print(f"[red]Run not found: {run}[/red]")
            raise typer.Exit(1)
    else:
        dirs = [d for d in runs_dir.iterdir() if d.is_dir()]
        if not dirs:
            console.print("[yellow]No runs found.[/yellow]")
            return
        run_dir = max(dirs, key=lambda d: d.stat().st_mtime)

    log_path = run_dir / "log.txt"
    if not log_path.exists():
        console.print(f"[yellow]No log.txt found for {run_dir.name}[/yellow]")
        console.print(f"[dim](log.txt is created by V8+ runs; older runs don't have it)[/dim]")
        return

    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()

    pattern = grep or phase
    if pattern:
        lines = [l for l in lines if pattern.lower() in l.lower()]
        if not lines:
            console.print(f"[yellow]No lines matching '{pattern}' in {run_dir.name}/log.txt[/yellow]")
            return

    shown = lines[-tail:]
    total = len(lines)
    omitted = total - len(shown)

    console.print(f"\n[bold cyan]{run_dir.name}/log.txt[/bold cyan]  "
                  f"[dim]{total} lines total[/dim]"
                  + (f"  [dim](filter: '{pattern}')[/dim]" if pattern else ""))
    if omitted > 0:
        console.print(f"[dim]... {omitted} lines omitted (use --tail {total} to see all)[/dim]")
    console.print("[dim]" + "─" * 60 + "[/dim]")

    # highlight phase transitions and key terms
    highlight_patterns = [
        (r"Phase [0-9]+[\.\d]*", "bold cyan"),
        (r"\bPASS\b", "green"),
        (r"\bREVISE\b", "yellow"),
        (r"\bREJECT\b", "red"),
        (r"\bScore:\s*\d+", "bold"),
        (r"ERROR|Exception|Traceback", "bold red"),
    ]
    for line in shown:
        # apply first matching highlight
        styled = line
        applied = False
        for pat, style in highlight_patterns:
            if _re.search(pat, line, _re.IGNORECASE):
                console.print(f"[{style}]{line}[/{style}]")
                applied = True
                break
        if not applied:
            console.print(f"[dim]{line}[/dim]")

    console.print("[dim]" + "─" * 60 + "[/dim]\n")


@runs_app.command("watch")
def runs_watch(
    run: Annotated[str | None, typer.Argument(help="Run name (default: most recent running run)")] = None,
    workdir: Annotated[str | None, typer.Option("--workdir", "-w")] = None,
    interval: Annotated[float, typer.Option("--interval", "-i", help="Refresh interval in seconds")] = 3.0,
    tail: Annotated[int, typer.Option("--tail", "-n", help="Lines of log tail to show")] = 15,
):
    """Live dashboard for a running research session — refresh every N seconds.

    \b
    Shows on one screen:
      - Current phase + phase_updated_at age
      - All artifacts with age (newest first)
      - Last N lines of log.txt
      - Any supervisor-note.md entries
      - Heartbeat status (stuck detection)

    No LLM roundtrip — pure filesystem polling. Cheaper and faster than
    asking supervisor-agent every time. Use this in a second terminal
    while a run is in progress.

    \b
    Examples:
      evoscientist runs watch                      # most recent running run
      evoscientist runs watch kv-routing-v1        # specific run
      evoscientist runs watch --interval 1 -n 30   # fast refresh, more log
    """
    import time as _t
    from datetime import datetime as _dt

    runs_dir = _get_runs_dir(workdir)
    if run:
        run_dir = runs_dir / run
        if not run_dir.exists():
            console.print(f"[red]Run not found: {run}[/red]")
            raise typer.Exit(1)
    else:
        # Prefer runs that look active (status=running or newest .run-status.json)
        candidates = [d for d in runs_dir.iterdir() if d.is_dir()]
        if not candidates:
            console.print("[yellow]No runs found.[/yellow]")
            raise typer.Exit(1)

        def _activity_score(d: Path) -> float:
            status_p = d / ".run-status.json"
            if status_p.exists():
                try:
                    data = json.loads(status_p.read_text(encoding="utf-8"))
                    if data.get("status") == "running":
                        return 1e10  # running > anything else
                except Exception:
                    pass
            return d.stat().st_mtime

        run_dir = max(candidates, key=_activity_score)

    run_name = run_dir.name

    def _render() -> None:
        console.clear()
        now = _dt.now(UTC)

        # Load run status
        status_p = run_dir / ".run-status.json"
        status_data = {}
        if status_p.exists():
            try:
                status_data = json.loads(status_p.read_text(encoding="utf-8"))
            except Exception:
                pass

        status_val = status_data.get("status", "unknown")
        phase = status_data.get("current_phase", "—")
        phase_updated = status_data.get("phase_updated_at", "")
        started = status_data.get("started_at", "")
        ended = status_data.get("ended_at", "")

        status_color = {
            "running": "green",
            "completed": "cyan",
            "crashed": "red",
            "failed": "red",
            "unknown": "yellow",
        }.get(status_val, "white")

        # V141: effective last-activity heartbeat — max(phase_updated, artifact mtimes, log mtime)
        from ..tools.run_inspector import _compute_last_activity as _compute_la, _STUCK_THRESHOLD_SECONDS as _stuck_t
        last_activity_ts = _compute_la(run_dir)
        age_s = int(now.timestamp() - last_activity_ts)
        if age_s < 60:
            hb_age_str = f"{age_s}s ago"
        elif age_s < 3600:
            hb_age_str = f"{age_s // 60}m ago"
        else:
            hb_age_str = f"{age_s // 3600}h ago"
        hb_warn = f" [red]⚠ stuck for {hb_age_str}[/red]" if (status_val == "running" and age_s > _stuck_t) else ""

        # ── Header ───────────────────────────────────────────────────
        console.print(
            f"[bold cyan]{run_name}[/bold cyan]  "
            f"[{status_color}]● {status_val}[/{status_color}]  "
            f"[bold]{phase}[/bold]"
            f"{hb_warn}"
        )
        meta_bits = []
        if started:
            meta_bits.append(f"started {started}")
        if ended:
            meta_bits.append(f"ended {ended}")
        if phase_updated:
            meta_bits.append(f"phase updated {phase_updated}")
        if hb_age_str:
            meta_bits.append(f"last activity {hb_age_str}")
        if meta_bits:
            console.print(f"[dim]{'  •  '.join(meta_bits)}[/dim]")
        console.print(f"[dim]refresh every {interval}s  —  Ctrl+C to stop[/dim]")
        console.print("[dim]" + "─" * 72 + "[/dim]")

        # ── Artifacts (top 10 newest) ─────────────────────────────────
        arts_dir = run_dir / "artifacts"
        if arts_dir.exists():
            files: list[tuple[Path, float]] = []
            for root, _, fnames in os.walk(arts_dir):
                for f in fnames:
                    p = Path(root) / f
                    try:
                        files.append((p, p.stat().st_mtime))
                    except OSError:
                        continue
            files.sort(key=lambda x: x[1], reverse=True)
            console.print(f"[bold]Artifacts[/bold] [dim]({len(files)} total, newest first)[/dim]")
            for p, mt in files[:10]:
                rel = p.relative_to(arts_dir)
                age = int(now.timestamp() - mt)
                if age < 60:
                    age_s = f"{age}s ago"
                elif age < 3600:
                    age_s = f"{age // 60}m ago"
                elif age < 86400:
                    age_s = f"{age // 3600}h ago"
                else:
                    age_s = f"{age // 86400}d ago"
                size = p.stat().st_size
                size_s = f"{size}B" if size < 1024 else (
                    f"{size / 1024:.1f}KB" if size < 1024**2 else f"{size / 1024**2:.1f}MB"
                )
                console.print(f"  [green]{age_s:>8}[/green]  [dim]{size_s:>7}[/dim]  {rel}")
            if len(files) > 10:
                console.print(f"  [dim]... +{len(files) - 10} older[/dim]")
        else:
            console.print("[dim]No artifacts yet.[/dim]")

        # ── Supervisor notes ─────────────────────────────────────────
        note_p = run_dir / "supervisor-note.md"
        if note_p.exists():
            note_text = note_p.read_text(encoding="utf-8", errors="replace")
            # Only count timestamped `## Supervisor Note — …` sections
            note_sections = [
                s for s in re.split(r"^## ", note_text, flags=re.MULTILINE)
                if s.strip().startswith("Supervisor Note")
            ]
            if note_sections:
                console.print()
                console.print(f"[bold]Supervisor Notes[/bold] [dim]({len(note_sections)} section(s))[/dim]")
                for sec in note_sections[-3:]:
                    hdr = sec.split("\n", 1)[0].strip()[:60]
                    body = sec.split("\n", 1)[1].strip() if "\n" in sec else ""
                    body_first = body.split("\n", 1)[0][:80] if body else ""
                    console.print(f"  [magenta]## {hdr}[/magenta]")
                    if body_first:
                        console.print(f"     [dim]{body_first}[/dim]")

        # ── Log tail ─────────────────────────────────────────────────
        log_p = run_dir / "log.txt"
        if log_p.exists():
            try:
                lines = log_p.read_text(encoding="utf-8", errors="replace").splitlines()
            except Exception:
                lines = []
            if lines:
                console.print()
                console.print(f"[bold]log.txt[/bold] [dim](last {min(tail, len(lines))} of {len(lines)} lines)[/dim]")
                console.print("[dim]" + "─" * 72 + "[/dim]")
                for line in lines[-tail:]:
                    style = "dim"
                    if re.search(r"phase\s+\d", line, re.IGNORECASE):
                        style = "cyan"
                    elif re.search(r"\b(error|failed|exception|crash)\b", line, re.IGNORECASE):
                        style = "red"
                    elif re.search(r"\b(pass|✓|completed)\b", line, re.IGNORECASE):
                        style = "green"
                    console.print(f"[{style}]{line[:170]}[/{style}]")

    try:
        while True:
            _render()
            _t.sleep(interval)
            # Exit gracefully if the run has finished
            status_p = run_dir / ".run-status.json"
            if status_p.exists():
                try:
                    data = json.loads(status_p.read_text(encoding="utf-8"))
                    if data.get("status") in ("completed", "failed", "crashed"):
                        _render()  # final refresh
                        console.print(f"\n[cyan]Run finished with status: {data.get('status')}[/cyan]")
                        break
                except Exception:
                    pass
    except KeyboardInterrupt:
        console.print("\n[dim]watch stopped[/dim]")


@runs_app.command("stats")
def runs_stats(
    run: str | None = typer.Argument(None, help="Run name for detailed breakdown (omit for all runs)"),
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    all_runs: bool = typer.Option(False, "--all", help="Include non-completed runs"),
):
    """Show expert panel verdict statistics across runs.

    Without a run name: cross-run summary table.
    With a run name: detailed expert breakdown for that run.

    Example:
      evoscientist runs stats
      evoscientist runs stats kv-cache-v2
    """
    runs_dir = _get_runs_dir(workdir)
    if not runs_dir.exists():
        console.print("[yellow]No runs directory found.[/yellow]")
        return

    from ..tools.run_inspector import _read_run_status_json

    if run:
        # --- Detailed single-run breakdown ---
        run_dir = runs_dir / run
        if not run_dir.exists():
            console.print(f"[red]Run not found: {run}[/red]")
            raise typer.Exit(1)
        panel_file = _find_expert_panel_file(run_dir)
        if not panel_file:
            console.print(f"[yellow]No expert-panel-review.md found in {run}[/yellow]")
            raise typer.Exit(1)
        text = panel_file.read_text(encoding="utf-8", errors="replace")
        stats = _parse_expert_panel(text)
        total = stats["total"]
        if total == 0:
            console.print("[yellow]Could not parse any verdicts from expert panel review.[/yellow]")
            raise typer.Exit(1)

        console.print(f"\n[bold cyan]Expert Panel Stats:[/bold cyan] {run}\n")

        verdict_table = Table(title="Verdicts", show_header=True)
        verdict_table.add_column("Verdict")
        verdict_table.add_column("Count", justify="right")
        verdict_table.add_column("Rate", justify="right")
        verdict_table.add_row("[green]PASS[/green]", str(stats["pass_"]), f"{100*stats['pass_']//total}%")
        verdict_table.add_row("[yellow]REVISE[/yellow]", str(stats["revise"]), f"{100*stats['revise']//total}%")
        verdict_table.add_row("[red]REJECT[/red]", str(stats["reject"]), f"{100*stats['reject']//total}%")
        verdict_table.add_row("[bold]TOTAL[/bold]", str(total), "")
        console.print(verdict_table)

        expert_table = Table(title="Expert Concerns (non-PASS verdicts)", show_header=True)
        expert_table.add_column("Expert")
        expert_table.add_column("Concerns", justify="right")
        expert_table.add_column("Rate", justify="right")
        for label, key in [
            ("A — Systems", "concern_a"),
            ("B — Theory", "concern_b"),
            ("C — Clarity", "concern_c"),
            ("D — Prior Art", "concern_d"),
        ]:
            n = stats[key]
            expert_table.add_row(label, str(n), f"{100*n//total if total else 0}%")
        console.print(expert_table)

        # Compliance check: if any REVISE verdicts, re-review file should exist
        if stats["revise"] > 0:
            arts = run_dir / "artifacts"
            re_review_files = list(arts.rglob("expert-panel-review-revised.md")) if arts.exists() else []
            if re_review_files:
                console.print(f"[green]✓ Re-review file found:[/green] {re_review_files[0].name}")
            else:
                console.print(
                    f"[red bold]⚠ COMPLIANCE FAIL:[/red bold] "
                    f"{stats['revise']} REVISE verdict(s) but no expert-panel-review-revised.md found. "
                    f"The mandatory re-review step (SKILL.md §3.5) was skipped."
                )

        # Critic rounds
        arts = run_dir / "artifacts"
        critic_files = list(arts.rglob("critic-reviews/critic-*.md")) if arts.exists() else []
        if critic_files:
            console.print(f"\n  Critic rounds: [bold]{len(critic_files)}[/bold]  ({', '.join(sorted(f.name for f in critic_files))})")

        # Crystallizer kill rate
        import re as _re2
        _CM_PAT = _re2.compile(r"###\s+(✅|🔄|❌)")
        survived = killed = 0
        if arts.exists():
            for cm in arts.rglob("crystallized-methods.md"):
                for line in cm.read_text(errors="replace").splitlines():
                    m = _CM_PAT.match(line)
                    if m:
                        if m.group(1) in ("✅", "🔄"):
                            survived += 1
                        else:
                            killed += 1
        if survived + killed > 0:
            kill_rate = int(killed / (survived + killed) * 100)
            color = "green" if kill_rate >= 30 else "yellow"
            console.print(f"  Crystallizer kill rate: [{color}]{kill_rate}%[/{color}]  "
                          f"[dim]({killed} killed / {survived + killed} total — target ≥30%)[/dim]")
        return

    # --- Cross-run summary ---
    run_dirs = sorted(
        [d for d in runs_dir.iterdir() if d.is_dir()],
        key=lambda d: d.stat().st_mtime,
        reverse=True,
    )

    rows = []
    for run_dir in run_dirs:
        status_json = _read_run_status_json(run_dir)
        if not all_runs and status_json.get("run_status", "unknown") not in ("completed", "running"):
            continue
        panel_file = _find_expert_panel_file(run_dir)
        if not panel_file:
            continue
        text = panel_file.read_text(encoding="utf-8", errors="replace")
        stats = _parse_expert_panel(text)
        if stats["total"] == 0:
            continue
        # Compliance check: REVISE verdicts should have a re-review file
        has_re_review = False
        critic_count = 0
        arts_dir = run_dir / "artifacts"
        if arts_dir.exists():
            has_re_review = any(arts_dir.rglob("expert-panel-review-revised.md"))
            critic_count = len(list(arts_dir.rglob("critic-reviews/critic-*.md")))
        rows.append((run_dir.name, stats, status_json.get("run_status", "unknown"), has_re_review, critic_count))

    if not rows:
        console.print("[yellow]No runs with expert panel data found.[/yellow]")
        return

    table = Table(title="Expert Panel Statistics — All Runs", show_header=True)
    table.add_column("Run", no_wrap=True)
    table.add_column("Total", justify="right")
    table.add_column("PASS", justify="right")
    table.add_column("REVISE", justify="right")
    table.add_column("REJECT", justify="right")
    table.add_column("B%", justify="right", header_style="yellow", style="yellow")
    table.add_column("D%", justify="right", header_style="magenta", style="magenta")
    table.add_column("Re-Review", justify="center")
    table.add_column("Critic#", justify="right", style="dim")

    for run_name, stats, status, has_re_review, critic_count in rows:
        total = stats["total"]
        b_pct = f"{100*stats['concern_b']//total}%" if total else "—"
        d_pct = f"{100*stats['concern_d']//total}%" if total else "—"
        reject_style = "red" if stats["reject"] > 0 else ""
        if stats["revise"] > 0:
            re_review_str = "[green]✓[/green]" if has_re_review else "[red]✗[/red]"
        else:
            re_review_str = "[dim]n/a[/dim]"
        table.add_row(
            run_name,
            str(total),
            f"[green]{stats['pass_']}[/green]",
            f"[yellow]{stats['revise']}[/yellow]",
            f"[{reject_style}]{stats['reject']}[/{reject_style}]" if reject_style else str(stats["reject"]),
            b_pct,
            d_pct,
            re_review_str,
            str(critic_count) if critic_count else "—",
        )

    console.print()
    console.print(table)
    console.print(
        "[dim]B% = Expert B (Theory) concern rate  |  D% = Expert D (Prior Art) concern rate  |  "
        "Re-Review = mandatory re-review step completed[/dim]\n"
    )
    # Summary stats
    all_total = sum(s["total"] for _, s, *_ in rows)
    all_pass = sum(s["pass_"] for _, s, *_ in rows)
    all_revise = sum(s["revise"] for _, s, *_ in rows)
    all_reject = sum(s["reject"] for _, s, *_ in rows)
    critic_counts = [cc for *_, cc in rows if cc > 0]
    avg_critic = round(sum(critic_counts) / len(critic_counts), 1) if critic_counts else 0

    console.print(
        f"[dim]Totals across {len(rows)} runs: "
        f"{all_total} methods  —  {all_pass} PASS / {all_revise} REVISE / {all_reject} REJECT  "
        f"— avg critic rounds: {avg_critic}[/dim]"
    )

    # Compliance warning
    compliance_fails = [(n, s["revise"]) for n, s, _, has_re, _cc in rows if s["revise"] > 0 and not has_re]
    if compliance_fails:
        console.print(f"[red bold]⚠ {len(compliance_fails)} run(s) missing mandatory re-review:[/red bold]")
        for n, rv in compliance_fails:
            console.print(f"  [red]{n}[/red]: {rv} REVISE verdict(s) with no expert-panel-review-revised.md")


@runs_app.command("similar")
def runs_similar(
    threshold: Annotated[float, typer.Option("--threshold", "-t", help="Similarity threshold 0.0–1.0")] = 0.35,
    top: Annotated[int, typer.Option("--top", "-n", help="Max pairs to show")] = 20,
    survived_only: Annotated[bool, typer.Option("--survived/--all-methods", help="Only compare ✅ survived methods")] = True,
):
    """Cross-run method deduplication via TF-IDF cosine similarity.

    \b
    Reads crystallized-methods.md from every run, extracts method names and
    descriptions, and reports pairs that look suspiciously alike.

    \b
    Examples:
      evoscientist runs similar                    # threshold 0.35
      evoscientist runs similar --threshold 0.5   # stricter
      evoscientist runs similar --all-methods      # include killed ideas
    """
    import math

    # --- extract methods ---------------------------------------------------
    # Format A (V3+): ### ✅ METHOD N: Name  /  ### ❌ SKETCH N: Name
    _FMT_A = re.compile(
        r"###\s+(✅|🔄|❌)\s+(?:METHOD|SKETCH)\s+\d+:\s+(.+)"
    )
    # Format B (early): ### Idea N: Name — status determined by body
    _FMT_B = re.compile(r"###\s+Idea\s+\d+:\s+(.+)")
    # Format C (Lite mode): ### M1: Name — Description  (status in body: "- **Survive:** ✅")
    _FMT_C = re.compile(r"###\s+M\d+:\s+(.+)")
    _STATUS_SURVIVED = re.compile(r"\*\*Status:\*\*\s*(✅|🔄)\s*\*\*SURVIVED\*\*|\bSurvive:\s*✅|\bSURVIVED\b", re.IGNORECASE)
    _STATUS_KILLED = re.compile(r"\*\*Status:\*\*\s*❌\s*\*\*KILLED\*\*|\bKill:\s*✅|\bKILL(?:ED)?\b", re.IGNORECASE)
    # Check executive summary table for overall kill/survive status
    _SUMMARY_SURVIVED = re.compile(r"SURVIVED.*M(\d+).*\(([^)]+)\)|M(\d+).*SURVIVED")
    _SUMMARY_KILLED = re.compile(r"KILLED.*M(\d+)|M(\d+).*KILLED")
    _DESC_STOP = re.compile(r"^###\s+|^---")

    def _extract_methods(path: Path, survived_only: bool) -> list[tuple[str, str, str]]:
        """Return list of (run_name, method_name, description_text)."""
        run_name = path.parts[-4]  # runs/<run>/artifacts/<topic>/crystallized-methods.md
        try:
            text = path.read_text(errors="replace")
        except OSError:
            return []

        # Pre-build a killed-method-numbers set from executive summary for Format C
        killed_m_nums: set[str] = set()
        _EXEC_ROW = re.compile(r"\*\*KILLED\*\*[^|]*\|[^|]*\|([^|]+)\|")
        for row_match in _EXEC_ROW.finditer(text):
            for m_match in re.finditer(r"\bM(\d+)\b", row_match.group(1)):
                killed_m_nums.add(m_match.group(1))

        results = []
        lines = text.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            status_icon: str | None = None
            raw_name: str | None = None
            m_num: str | None = None

            ma = _FMT_A.match(line)
            mb = _FMT_B.match(line) if not ma else None
            mc = _FMT_C.match(line) if not ma and not mb else None

            if ma:
                status_icon, raw_name = ma.group(1), ma.group(2).strip()
            elif mb:
                raw_name = mb.group(1).strip()
                # scan body for status line
                k = i + 1
                while k < len(lines) and not _DESC_STOP.match(lines[k]):
                    if _STATUS_SURVIVED.search(lines[k]):
                        status_icon = "✅"
                        break
                    if _STATUS_KILLED.search(lines[k]):
                        status_icon = "❌"
                        break
                    k += 1
                if status_icon is None:
                    status_icon = "✅"  # assume survived if no explicit status
            elif mc:
                raw_name = mc.group(1).strip()
                # extract M number from header
                m_num_m = re.match(r"M(\d+):", line.lstrip("#").strip())
                m_num = m_num_m.group(1) if m_num_m else None
                # check executive summary first
                if m_num and m_num in killed_m_nums:
                    status_icon = "❌"
                else:
                    # scan body for survive/kill lines
                    k = i + 1
                    while k < len(lines) and not _DESC_STOP.match(lines[k]):
                        body = lines[k]
                        if re.search(r"Survive:\s*✅|Classification.*✅\s*METHOD", body):
                            status_icon = "✅"
                            break
                        if re.search(r"Kill:\s*✅|Classification.*❌\s*(?:KILL|REPLICATION|CHARACTERIZATION)", body):
                            status_icon = "❌"
                            break
                        k += 1
                    if status_icon is None:
                        status_icon = "✅"  # assume survived if no clear kill signal

            if raw_name is not None:
                if survived_only and status_icon not in ("✅", "🔄"):
                    i += 1
                    continue
                desc_lines = []
                j = i + 1
                while j < len(lines) and not _DESC_STOP.match(lines[j]):
                    desc_lines.append(lines[j])
                    j += 1
                desc = " ".join(desc_lines).strip()
                results.append((run_name, raw_name, f"{raw_name} {desc}"))
                i = j
            else:
                i += 1
        return results

    runs_root = Path("runs")
    if not runs_root.exists():
        console.print("[yellow]No runs/ directory found.[/yellow]")
        raise typer.Exit(1)

    all_methods: list[tuple[str, str, str]] = []
    n_runs_with_methods = 0
    for cm_path in sorted(runs_root.glob("*/artifacts/*/crystallized-methods.md")):
        extracted = _extract_methods(cm_path, survived_only)
        if extracted:
            n_runs_with_methods += 1
        all_methods.extend(extracted)

    if len(all_methods) < 2:
        console.print("[yellow]Not enough methods found to compare.[/yellow]")
        raise typer.Exit(0)

    # --- TF-IDF -----------------------------------------------------------
    _STOP = {
        "a", "an", "the", "and", "or", "of", "in", "to", "for", "on", "at",
        "is", "are", "with", "by", "from", "as", "be", "that", "this", "it",
        "can", "we", "which", "not", "but", "its", "our", "each", "new",
        "via", "per", "into", "over", "use", "using", "used", "based",
    }

    def _tokenize(text: str) -> list[str]:
        return [w for w in re.split(r"\W+", text.lower()) if len(w) > 2 and w not in _STOP]

    corpus_tokens = [_tokenize(m[2]) for m in all_methods]
    n_docs = len(corpus_tokens)

    # doc frequency
    df: dict[str, int] = {}
    for toks in corpus_tokens:
        for w in set(toks):
            df[w] = df.get(w, 0) + 1

    def _tfidf(toks: list[str]) -> dict[str, float]:
        tf: dict[str, int] = {}
        for w in toks:
            tf[w] = tf.get(w, 0) + 1
        total = len(toks) or 1
        vec: dict[str, float] = {}
        for w, c in tf.items():
            idf = math.log((n_docs + 1) / (df.get(w, 0) + 1)) + 1.0
            vec[w] = (c / total) * idf
        return vec

    def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
        dot = sum(a.get(w, 0.0) * v for w, v in b.items())
        na = math.sqrt(sum(v * v for v in a.values()))
        nb = math.sqrt(sum(v * v for v in b.values()))
        return dot / (na * nb) if na and nb else 0.0

    vecs = [_tfidf(toks) for toks in corpus_tokens]

    # pairwise cosine (only cross-run pairs)
    pairs: list[tuple[float, int, int]] = []
    for i in range(n_docs):
        for j in range(i + 1, n_docs):
            if all_methods[i][0] == all_methods[j][0]:
                continue  # same run — skip
            sim = _cosine(vecs[i], vecs[j])
            if sim >= threshold:
                pairs.append((sim, i, j))

    pairs.sort(reverse=True)
    pairs = pairs[:top]

    # --- display -----------------------------------------------------------
    label = "survived" if survived_only else "all"
    console.print(
        f"\n[bold]Cross-Run Method Similarity[/bold]  "
        f"[dim]({len(all_methods)} {label} methods across {n_runs_with_methods} runs, "
        f"threshold={threshold:.2f})[/dim]\n"
    )

    if not pairs:
        console.print(f"[green]No pairs above threshold {threshold:.2f}.[/green]  "
                      "(Try [dim]--threshold 0.2[/dim] for a wider net)")
        return

    tbl = Table(show_header=True, header_style="bold cyan", box=None)
    tbl.add_column("Sim", style="bold yellow", justify="right", width=5)
    tbl.add_column("Run A", style="cyan", no_wrap=True, max_width=22)
    tbl.add_column("Method A", no_wrap=False, max_width=30)
    tbl.add_column("Run B", style="cyan", no_wrap=True, max_width=22)
    tbl.add_column("Method B", no_wrap=False, max_width=30)

    for sim, i, j in pairs:
        ra, na, _ = all_methods[i]
        rb, nb, _ = all_methods[j]
        sim_str = f"{sim:.2f}"
        color = "red" if sim >= 0.65 else ("yellow" if sim >= 0.5 else "")
        if color:
            sim_str = f"[{color}]{sim_str}[/{color}]"
        tbl.add_row(sim_str, ra, na, rb, nb)

    console.print(tbl)
    console.print(
        f"\n[dim]{len(pairs)} pair(s) shown. "
        "Red ≥0.65 (likely duplicate), Yellow ≥0.50 (related), White ≥threshold.[/dim]"
    )


@runs_app.command("search")
def runs_search(
    keyword: Annotated[str, typer.Argument(help="Search term (regex supported)")],
    run: Annotated[str | None, typer.Argument(help="Specific run name (omit for all runs)")] = None,
    file_pattern: Annotated[str, typer.Option("--file", "-f", help="Glob pattern for artifact files")] = "*.md",
    artifact_type: Annotated[str | None, typer.Option("--type", "-t", help="Artifact type: critic, expert, summary, methods, landscape, gap, questions, iterations, killed, report")] = None,
    context_lines: Annotated[int, typer.Option("--context", "-C", help="Lines of context around match")] = 1,
    case_sensitive: Annotated[bool, typer.Option("--case/--no-case", help="Case-sensitive search")] = False,
    max_results: Annotated[int, typer.Option("--max", "-n", help="Max results to show")] = 50,
):
    """Full-text search across run artifacts.

    \b
    Searches markdown files in runs/*/artifacts/ for a keyword or regex.
    Results show the run, file, and matching line with context.

    \b
    Artifact types (--type):
      critic      critic-*.md files (Phase 3 critic reviews)
      expert      expert-panel-review*.md
      summary     summary.md / summary-plain*.md
      methods     crystallized-methods.md
      landscape   landscape.md / deep-analysis.md
      gap         gap-map.md
      questions   questions.md
      iterations  iterations/iteration-*.md
      killed      killed-ideas.md
      report      report.md

    \b
    Examples:
      evoscientist runs search "attention sink"            # all runs
      evoscientist runs search "DQKV" loop-p2-r3          # one run
      evoscientist runs search "outlier" --type critic     # critic files only
      evoscientist runs search "KV.*eviction" --case       # case-sensitive regex
    """
    _TYPE_GLOBS: dict[str, list[str]] = {
        "critic":     ["*/critic-reviews/critic-*.md", "critic-*.md"],
        "expert":     ["*/expert-panel-review*.md", "expert-panel-review*.md"],
        "summary":    ["*/summary*.md", "summary*.md"],
        "methods":    ["*/crystallized-methods*.md", "crystallized-methods*.md"],
        "landscape":  ["*/landscape.md", "*/deep-analysis.md", "landscape.md", "deep-analysis.md"],
        "gap":        ["*/gap-map.md", "gap-map.md"],
        "questions":  ["*/questions.md", "questions.md"],
        "iterations": ["*/iterations/iteration-*.md"],
        "killed":     ["*/killed-ideas.md", "killed-ideas.md"],
        "report":     ["*/report.md", "report.md"],
    }

    flags = 0 if case_sensitive else re.IGNORECASE
    try:
        pattern = re.compile(keyword, flags)
    except re.error as exc:
        console.print(f"[red]Invalid regex:[/red] {exc}")
        raise typer.Exit(1)

    if artifact_type and artifact_type not in _TYPE_GLOBS:
        known = ", ".join(sorted(_TYPE_GLOBS))
        console.print(f"[red]Unknown type '[/red]{artifact_type}[red]'. Known:[/red] {known}")
        raise typer.Exit(1)

    runs_root = Path("runs")
    if not runs_root.exists():
        console.print("[yellow]No runs/ directory found.[/yellow]")
        raise typer.Exit(1)

    if run:
        run_dirs = [runs_root / run]
        if not run_dirs[0].exists():
            console.print(f"[red]Run not found:[/red] {run}")
            raise typer.Exit(1)
    else:
        run_dirs = sorted(d for d in runs_root.iterdir() if d.is_dir())

    total_hits = 0
    current_run: str | None = None

    for run_dir in run_dirs:
        artifacts_dir = run_dir / "artifacts"
        if not artifacts_dir.exists():
            continue
        if artifact_type:
            globs = _TYPE_GLOBS[artifact_type]
            seen: set[Path] = set()
            md_files_set: list[Path] = []
            for g in globs:
                for p in artifacts_dir.glob(g):
                    if p not in seen:
                        seen.add(p)
                        md_files_set.append(p)
            md_files = sorted(md_files_set)
        else:
            md_files = sorted(artifacts_dir.rglob(file_pattern))
        for md_file in md_files:
            try:
                lines = md_file.read_text(errors="replace").splitlines()
            except OSError:
                continue

            file_hits: list[tuple[int, str]] = []
            for idx, line in enumerate(lines):
                if pattern.search(line):
                    file_hits.append((idx, line))

            if not file_hits:
                continue

            if total_hits >= max_results:
                break

            run_name = run_dir.name
            rel_path = md_file.relative_to(artifacts_dir)

            if run_name != current_run:
                console.print(f"\n[bold cyan]{run_name}[/bold cyan]")
                current_run = run_name

            console.print(f"  [dim]{rel_path}[/dim]")
            for lineno, line in file_hits[:5]:  # max 5 hits per file
                # context
                start = max(0, lineno - context_lines)
                end = min(len(lines), lineno + context_lines + 1)
                for ci in range(start, end):
                    prefix = f"  [green]{ci + 1:4d}[/green] " if ci == lineno else f"  [dim]{ci + 1:4d}[/dim] "
                    raw = lines[ci].rstrip()
                    # highlight match
                    if ci == lineno:
                        highlighted = pattern.sub(lambda m: f"[bold yellow]{escape(m.group())}[/bold yellow]", escape(raw))
                        console.print(f"{prefix}{highlighted}")
                    else:
                        console.print(f"{prefix}[dim]{escape(raw)}[/dim]")
                if len(file_hits) > 5:
                    console.print(f"  [dim]  … {len(file_hits) - 5} more match(es) in this file[/dim]")
            total_hits += len(file_hits)

        if total_hits >= max_results:
            break

    if total_hits == 0:
        console.print(f"[yellow]No matches for[/yellow] [bold]{escape(keyword)}[/bold]")
        if run is None:
            console.print("[dim]Try: --file '*.md' or check the pattern[/dim]")
    else:
        console.print(f"\n[dim]{total_hits} match(es) found.[/dim]")
        if total_hits >= max_results:
            console.print(f"[dim]Results capped at {max_results}. Use --max to see more.[/dim]")


@runs_app.command("export")
def runs_export(
    run: Annotated[str | None, typer.Argument(help="Run name (omit for all runs)")] = None,
    output: Annotated[str | None, typer.Option("--output", "-o", help="Output file path (default: stdout)")] = None,
    pretty: Annotated[bool, typer.Option("--pretty/--compact", help="Pretty-print JSON")] = True,
):
    """Export run metadata and analytics to JSON.

    \b
    Outputs a JSON array (or single object for one run) with:
      - name, status, phase, started_at, ended_at
      - artifact file list and count
      - expert panel verdict summary (PASS/REVISE/REJECT counts)
      - critic round count and scores
      - log size

    \b
    Examples:
      evoscientist runs export                          # all runs → stdout
      evoscientist runs export loop-p2-r3               # one run
      evoscientist runs export --output runs.json       # write to file
      evoscientist runs export loop-p2-r3 --compact     # minified JSON
    """
    import json

    runs_root = Path("runs")
    if not runs_root.exists():
        console.print("[yellow]No runs/ directory found.[/yellow]")
        raise typer.Exit(1)

    if run:
        run_dirs = [runs_root / run]
        if not run_dirs[0].exists():
            console.print(f"[red]Run not found:[/red] {run}")
            raise typer.Exit(1)
    else:
        run_dirs = sorted(d for d in runs_root.iterdir() if d.is_dir())

    def _export_run(run_dir: Path) -> dict:
        data: dict = {"name": run_dir.name}

        # .run-status.json
        status_file = run_dir / ".run-status.json"
        if status_file.exists():
            try:
                st = json.loads(status_file.read_text())
                for key in ("status", "current_phase", "started_at", "ended_at", "pid"):
                    if key in st:
                        data[key] = st[key]
                if "phase_log" in st:
                    data["phase_count"] = len(st["phase_log"])
            except (json.JSONDecodeError, OSError):
                pass

        # artifacts
        artifacts_dir = run_dir / "artifacts"
        if artifacts_dir.exists():
            md_files = list(artifacts_dir.rglob("*.md"))
            data["artifact_count"] = len(md_files)
            data["artifact_files"] = sorted(
                str(p.relative_to(artifacts_dir)) for p in md_files
            )
            # expert panel
            panel_texts = list(artifacts_dir.rglob("expert-panel-review.md"))
            if panel_texts:
                try:
                    panel_text = panel_texts[0].read_text(errors="replace")
                    vd = _parse_expert_panel(panel_text)
                    data["expert_panel"] = {
                        "pass": vd["pass_"],
                        "revise": vd["revise"],
                        "reject": vd["reject"],
                        "total": vd["total"],
                    }
                except Exception:
                    pass
            # critic rounds
            critic_files = sorted(artifacts_dir.rglob("critic-*.md"))
            data["critic_rounds"] = len(critic_files)
            if critic_files:
                all_scores: list[float] = []
                for cf in critic_files:
                    try:
                        parsed = _parse_critic_review(cf.read_text(errors="replace"))
                        v = parsed.get("avg_score")
                        if v is not None:
                            all_scores.append(float(v))
                    except Exception:
                        pass
                if all_scores:
                    data["critic_avg_score"] = round(sum(all_scores) / len(all_scores), 2)

        # crystallizer kill rate
        import re as _rex
        _CM_PAT2 = _rex.compile(r"###\s+(✅|🔄|❌)")
        cm_survived = cm_killed = 0
        if artifacts_dir.exists():
            for cm_file in artifacts_dir.rglob("crystallized-methods.md"):
                for line in cm_file.read_text(errors="replace").splitlines():
                    m = _CM_PAT2.match(line)
                    if m:
                        if m.group(1) in ("✅", "🔄"):
                            cm_survived += 1
                        else:
                            cm_killed += 1
        if cm_survived + cm_killed > 0:
            data["crystallizer"] = {
                "survived": cm_survived,
                "killed": cm_killed,
                "total": cm_survived + cm_killed,
                "kill_rate_pct": round(cm_killed / (cm_survived + cm_killed) * 100, 1),
                "target_met": (cm_killed / (cm_survived + cm_killed)) >= 0.30,
            }

        # grade
        if artifacts_dir.exists() and data.get("expert_panel", {}).get("total", 0) > 0:
            ep = data["expert_panel"]
            ep_total = ep["total"]
            pass_rate = ep["pass"] / ep_total * 100 if ep_total else 0.0
            critic_avg_g = data.get("critic_avg_score", 0.0) * 10
            topic_dirs_e = [d for d in artifacts_dir.iterdir() if d.is_dir()]
            td_e = max(topic_dirs_e, key=lambda d: d.stat().st_mtime) if topic_dirs_e else None
            _MANDATORY_E = ["landscape.md", "deep-analysis.md", "questions.md",
                            "crystallized-methods.md", "expert-panel-review.md",
                            "summary.md", "report.md", "summary-plain.md", "gap-map.md"]
            art_pres_e = sum(1 for f in _MANDATORY_E if td_e and (td_e / f).exists()) if td_e else 0
            art_score_e = art_pres_e / len(_MANDATORY_E) * 100
            composite_e = pass_rate * 0.40 + critic_avg_g * 0.30 + art_score_e * 0.20
            data["grade"] = {
                "letter": _score_to_grade(composite_e),
                "composite_score": round(composite_e, 1),
                "pass_rate_pct": round(pass_rate, 1),
                "critic_avg": round(data.get("critic_avg_score", 0.0), 2),
                "artifact_completeness_pct": round(art_score_e, 1),
            }

        # log size
        log_file = run_dir / "log.txt"
        if log_file.exists():
            data["log_bytes"] = log_file.stat().st_size

        return data

    results = [_export_run(d) for d in run_dirs]
    payload = results[0] if (run and len(results) == 1) else results

    indent = 2 if pretty else None
    json_str = json.dumps(payload, indent=indent, ensure_ascii=False, default=str)

    if output:
        Path(output).write_text(json_str)
        console.print(f"[green]Exported {len(results)} run(s) →[/green] {output}")
    else:
        console.print(json_str)


@runs_app.command("topics")
def runs_topics(
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
):
    """Group runs by research topic area and show per-topic statistics.

    \b
    Reads artifact directory names to infer research topics, groups runs,
    and shows per-topic: run count, total survived methods, PASS rate.

    Example:
      evoscientist runs topics
    """
    def _infer_topic(topic_dir_name: str) -> str:
        s = topic_dir_name.lower()
        for pattern, label in _TOPIC_KEYWORDS:
            if re.search(pattern, s):
                return label
        return "Other"

    runs_dir = _get_runs_dir(workdir)
    if not runs_dir.exists():
        console.print("[yellow]No runs/ directory found.[/yellow]")
        raise typer.Exit(1)

    # Collect per-topic stats
    from collections import defaultdict
    topic_runs: dict[str, list[str]] = defaultdict(list)
    topic_methods: dict[str, int] = defaultdict(int)
    topic_pass: dict[str, int] = defaultdict(int)
    topic_total: dict[str, int] = defaultdict(int)

    for run_dir in sorted(d for d in runs_dir.iterdir() if d.is_dir()):
        arts = run_dir / "artifacts"
        if not arts.exists():
            continue
        topic_dirs = [d for d in arts.iterdir() if d.is_dir()]
        if not topic_dirs:
            continue
        topic_label = _infer_topic(topic_dirs[0].name)
        topic_runs[topic_label].append(run_dir.name)

        # methods and expert panel from runs
        panel_files = list(arts.rglob("expert-panel-review.md"))
        if panel_files:
            try:
                vd = _parse_expert_panel(panel_files[0].read_text(errors="replace"))
                topic_methods[topic_label] += vd["total"]
                topic_pass[topic_label] += vd["pass_"]
                topic_total[topic_label] += vd["total"]
            except Exception:
                pass

    if not topic_runs:
        console.print("[yellow]No run artifacts found.[/yellow]")
        raise typer.Exit(0)

    console.print("\n[bold]Research Topics Overview[/bold]\n")
    tbl = Table(show_header=True, header_style="bold cyan", box=None)
    tbl.add_column("Topic", style="bold", no_wrap=True, max_width=35)
    tbl.add_column("Runs", justify="right", width=5)
    tbl.add_column("Methods", justify="right", width=8)
    tbl.add_column("PASS", justify="right", width=5)
    tbl.add_column("PASS%", justify="right", width=6)
    tbl.add_column("Run Names", style="dim", no_wrap=False, max_width=45)

    # Sort by run count descending
    for topic in sorted(topic_runs, key=lambda t: -len(topic_runs[t])):
        runs_list = topic_runs[topic]
        n_runs = len(runs_list)
        n_methods = topic_methods[topic]
        n_pass = topic_pass[topic]
        n_total = topic_total[topic]
        pass_pct = f"{n_pass * 100 // n_total}%" if n_total else "—"
        runs_str = " ".join(runs_list[:3])
        if len(runs_list) > 3:
            runs_str += f" … +{len(runs_list) - 3} more"
        tbl.add_row(topic, str(n_runs), str(n_methods) if n_methods else "—",
                    str(n_pass) if n_total else "—", pass_pct, runs_str)

    console.print(tbl)
    total_runs = sum(len(v) for v in topic_runs.values())
    console.print(f"\n[dim]{len(topic_runs)} topic(s), {total_runs} run(s) total.[/dim]")


@runs_app.command("leaderboard")
def runs_leaderboard(
    workdir: str | None = typer.Option(None, "--workdir", "-w", help="Workspace root"),
    top: Annotated[int, typer.Option("--top", "-n", help="Max runs to show")] = 20,
    sort_by: Annotated[str, typer.Option("--sort", "-s", help="Sort key: score | pass | critic | artifacts")] = "score",
):
    """Rank runs by quality metrics (critic score, PASS rate, artifact count).

    \b
    Composite score = 0.5 × avg_critic + 3 × PASS_count − 0.5 × REJECT_count
    Runs without critic data rank by artifact completeness only.

    \b
    Examples:
      evoscientist runs leaderboard           # top 20 by composite score
      evoscientist runs leaderboard --top 10  # top 10
      evoscientist runs leaderboard --sort critic   # sort by critic score
      evoscientist runs leaderboard --sort pass     # sort by PASS count
    """
    _SORT_KEYS = {"score", "pass", "critic", "artifacts"}
    if sort_by not in _SORT_KEYS:
        console.print(f"[red]Unknown sort key '{sort_by}'. Use:[/red] {', '.join(sorted(_SORT_KEYS))}")
        raise typer.Exit(1)

    runs_dir = _get_runs_dir(workdir)
    if not runs_dir.exists():
        console.print("[yellow]No runs/ directory found.[/yellow]")
        raise typer.Exit(1)

    rows: list[tuple[float, str, float, int, int, int, int, float, float]] = []
    # (score, name, critic_avg, n_pass, n_revise, n_reject, artifacts, pass_pct, grade_score)

    for run_dir in sorted(d for d in runs_dir.iterdir() if d.is_dir()):
        arts = run_dir / "artifacts"
        if not arts.exists():
            continue
        artifact_count = len(list(arts.rglob("*.md")))
        if artifact_count == 0:
            continue

        n_pass = n_revise = n_reject = 0
        critic_avg = 0.0
        has_panel = False
        has_critic = False

        # expert panel
        panel_files = list(arts.rglob("expert-panel-review.md"))
        if panel_files:
            try:
                vd = _parse_expert_panel(panel_files[0].read_text(errors="replace"))
                n_pass = vd["pass_"]
                n_revise = vd["revise"]
                n_reject = vd["reject"]
                has_panel = vd["total"] > 0
            except Exception:
                pass

        # critic avg
        critic_files = sorted(arts.rglob("critic-*.md"))
        if critic_files:
            scores: list[float] = []
            for cf in critic_files:
                try:
                    parsed = _parse_critic_review(cf.read_text(errors="replace"))
                    v = parsed.get("avg_score")
                    if v:
                        scores.append(float(v))
                except Exception:
                    pass
            if scores:
                critic_avg = sum(scores) / len(scores)
                has_critic = True

        # composite score
        score = critic_avg * 0.5 + n_pass * 3.0 - n_reject * 0.5
        # bonus for artifact completeness (normalized 0-1, capped at 20 files)
        score += min(artifact_count / 20.0, 1.0)

        pass_pct = (n_pass * 100.0 / (n_pass + n_revise + n_reject)) if (n_pass + n_revise + n_reject) > 0 else 0.0
        # Grade score (same formula as runs_grade, 0-100 scale)
        ep_total = n_pass + n_revise + n_reject
        ep_score = pass_pct if ep_total > 0 else 0.0
        _MANDATORY_FILES = ["landscape.md", "deep-analysis.md", "questions.md",
                            "crystallized-methods.md", "expert-panel-review.md",
                            "summary.md", "report.md", "summary-plain.md", "gap-map.md"]
        topic_dirs_lb = [d for d in arts.iterdir() if d.is_dir()] if arts.exists() else []
        topic_dir_lb = max(topic_dirs_lb, key=lambda d: d.stat().st_mtime) if topic_dirs_lb else None
        art_present = sum(1 for f in _MANDATORY_FILES if topic_dir_lb and (topic_dir_lb / f).exists()) if topic_dir_lb else 0
        artifact_score = (art_present / len(_MANDATORY_FILES)) * 100
        grade_composite = ep_score * 0.40 + critic_avg * 10 * 0.30 + artifact_score * 0.20
        rows.append((score, run_dir.name, critic_avg, n_pass, n_revise, n_reject, artifact_count, pass_pct, grade_composite))

    if not rows:
        console.print("[yellow]No runs with artifacts found.[/yellow]")
        raise typer.Exit(0)

    # Sort
    sort_idx = {"score": 0, "critic": 2, "pass": 3, "artifacts": 6}[sort_by]
    rows.sort(key=lambda r: -r[sort_idx])
    rows = rows[:top]

    console.print(f"\n[bold]Runs Leaderboard[/bold]  [dim](sorted by {sort_by}, top {len(rows)})[/dim]\n")

    tbl = Table(show_header=True, header_style="bold cyan", box=None)
    tbl.add_column("#", justify="right", width=3)
    tbl.add_column("Run", style="bold", no_wrap=True, max_width=28)
    tbl.add_column("Grade", justify="center", width=6)
    tbl.add_column("Score", justify="right", width=6)
    tbl.add_column("Critic", justify="right", width=6)
    tbl.add_column("PASS", justify="right", width=5)
    tbl.add_column("REVISE", justify="right", width=7)
    tbl.add_column("REJECT", justify="right", width=7)
    tbl.add_column("PASS%", justify="right", width=6)
    tbl.add_column("Files", justify="right", width=5)

    _GRADE_COLORS = {
        "A+": "bold green", "A": "green", "A-": "green",
        "B+": "cyan", "B": "cyan", "B-": "cyan",
        "C+": "yellow", "C": "yellow", "C-": "yellow",
        "D": "red", "F": "bold red",
    }

    for rank, (score, name, critic_avg, n_pass, n_revise, n_reject, artifacts, pass_pct, grade_composite) in enumerate(rows, 1):
        critic_str = f"{critic_avg:.1f}" if critic_avg else "—"
        ep_total = n_pass + n_revise + n_reject
        pass_str = str(n_pass) if ep_total > 0 else "—"
        revise_str = str(n_revise) if ep_total > 0 else "—"
        reject_str = str(n_reject) if ep_total > 0 else "—"
        pass_pct_str = f"{pass_pct:.0f}%" if ep_total > 0 else "—"
        score_str = f"{score:.1f}"
        grade = _score_to_grade(grade_composite) if ep_total > 0 else "—"
        grade_color = _GRADE_COLORS.get(grade, "dim")
        grade_str = f"[{grade_color}]{grade}[/{grade_color}]" if grade != "—" else "[dim]—[/dim]"

        # Color top 3
        rank_prefix = ""
        if rank == 1:
            rank_prefix = "[bold yellow]1[/bold yellow]"
        elif rank == 2:
            rank_prefix = "[bold cyan]2[/bold cyan]"
        elif rank == 3:
            rank_prefix = "[bold green]3[/bold green]"
        else:
            rank_prefix = str(rank)

        tbl.add_row(rank_prefix, name, grade_str, score_str, critic_str, pass_str, revise_str, reject_str, pass_pct_str, str(artifacts))

    console.print(tbl)
    console.print("\n[dim]Score = 0.5×AvgCritic + 3×PASS − 0.5×REJECT + artifact_bonus  |  "
                  "Grade = runs grade calibration (A+ ≥ 78)[/dim]")


def _score_to_grade(score: float) -> str:
    """Convert composite grade score (0-100) to letter grade. Calibrated for research evaluation."""
    if score >= 78: return "A+"
    if score >= 74: return "A"
    if score >= 70: return "A-"
    if score >= 65: return "B+"
    if score >= 60: return "B"
    if score >= 55: return "B-"
    if score >= 50: return "C+"
    if score >= 44: return "C"
    if score >= 37: return "C-"
    if score >= 28: return "D"
    return "F"


def _collect_funnel(art_dir: "Path") -> dict:
    """Extract funnel counts from one run's artifacts directory."""
    q_files = list(art_dir.rglob("questions.md"))
    total_sketches = sum(
        len(re.findall(r"\*\*Method sketch", qf.read_text(errors="replace")))
        for qf in q_files
    )
    prior_art_inline = sum(
        len(re.findall(r"(?i)\*\*.*DROP.*the sketch|Prior Art Vicinity.*\n.*DROP",
                       qf.read_text(errors="replace")))
        for qf in q_files
    )
    cm_files = list(art_dir.rglob("crystallized-methods.md"))
    phase3_survivors = sum(
        len(re.findall(r"^###\s+Method\s+\d+", cm.read_text(errors="replace"), re.MULTILINE))
        for cm in cm_files
    )
    cryst_kills_cm = sum(cm.read_text(errors="replace").count("❌") for cm in cm_files)
    ki_files = list(art_dir.rglob("killed-ideas.md"))
    cryst_kill_log = critic_kill_log = panel_kill_log = pretriage_kill_log = pa_drop_log = 0
    for ki in ki_files:
        txt = ki.read_text(errors="replace")
        for sec in re.split(r"^## ", txt, flags=re.MULTILINE):
            hdr = sec.split("\n", 1)[0].lower()
            rows_c = max(len(re.findall(r"^\|[^-]", sec, re.MULTILINE)) - 1, 0)
            h3_c = len(re.findall(r"^### ", sec, re.MULTILINE))
            cnt = rows_c or h3_c
            if "prior art vicinity" in hdr: pa_drop_log += cnt
            elif "pre-triage" in hdr or "pretriage" in hdr: pretriage_kill_log += cnt
            elif "crystallizer" in hdr: cryst_kill_log += cnt
            elif "critic" in hdr: critic_kill_log += cnt
            elif "expert" in hdr or "panel" in hdr: panel_kill_log += cnt
    ep_pass = ep_revise = ep_reject = 0
    for ep in art_dir.rglob("expert-panel-review.md"):
        vd = _parse_expert_panel(ep.read_text(errors="replace"))
        ep_pass += vd.get("pass_", 0); ep_revise += vd.get("revise", 0); ep_reject += vd.get("reject", 0)
    return {
        "sketches": total_sketches,
        "pa_drops": pa_drop_log or prior_art_inline,
        "pretriage": pretriage_kill_log,
        "cryst_k": cryst_kill_log or cryst_kills_cm,
        "critic_k": critic_kill_log,
        "phase3_surv": phase3_survivors,
        "panel_k": panel_kill_log or ep_reject,
        "ep_revise": ep_revise,
        "final_pass": ep_pass,
    }


# ---------------------------------------------------------------------------
# Topic keyword patterns (module-level so runs_suggest can share them)
# ---------------------------------------------------------------------------
_TOPIC_KEYWORDS: list[tuple[str, str]] = [
    ("kv.cache|kvcache|kv_cache", "KV Cache Compression"),
    ("kv.routing|kv_routing", "KV Routing"),
    ("speculative.decoding", "Speculative Decoding"),
    ("ssm|mamba|hybrid", "SSM / Mamba"),
    ("peft|lora|fine.tun", "PEFT / Fine-Tuning"),
    ("attention|long.context|ring", "Efficient Attention / Long Context"),
    ("long.video|video.generation|video.interac", "Long Video"),
    ("multimodal|vlm|vision", "Multimodal"),
    ("explainer|explain", "Explainer / Testing"),
]

# ---------------------------------------------------------------------------
# Method category patterns for runs method-patterns
# ---------------------------------------------------------------------------
_METHOD_CATEGORIES: list[tuple[str, str]] = [
    (r"quantiz|quant|precision|int\d|fp\d|\d-bit|mixed.precision|weight.*compress", "Quantization"),
    (r"evict|eviction|offload|swap|budget.*kv|kv.*budget|token.*drop|drop.*token", "KV Eviction / Offload"),
    (r"sparse|sparsit|window.*attn|local.*attn|pattern.*attn|attn.*pattern|block.*sparse", "Sparse Attention"),
    (r"specul|spec.*decod|draft|predict.*token|token.*predict", "Speculative Decoding"),
    (r"distill|knowledge.*transfer|teacher|student", "Knowledge Distillation"),
    (r"routing|head.*select|layer.*select|adaptive.*select|dynamic.*select", "Routing / Selection"),
    (r"hierarch|pyramid|multi.level|coarse.fine|progressive", "Hierarchical"),
    (r"retriev|rag|lookup|index.*kv|kv.*index|search.*cache", "Retrieval-Augmented"),
    (r"prefix|prompt.*cache|kv.*shar|shar.*kv|cross.*layer|layer.*shar", "KV Sharing / Prefix"),
    (r"compress|prune|pruning|low.rank|svd|factorize", "Compression / Pruning"),
    (r"merge|merging|token.*merg|merg.*token|pool|pooling", "Token Merging / Pooling"),
]


@runs_app.command("method-patterns")
def runs_method_patterns(
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root")] = None,
    min_count: Annotated[int, typer.Option("--min-count", help="Minimum methods to show category")] = 1,
):
    """Categorize methods by ML approach type and show survival rates.

    \b
    Reads crystallized-methods.md from all runs, classifies each method by
    keyword patterns (quantization, sparse attention, speculation, etc.) and
    reports survival rates per methodology category.

    \b
    Examples:
      evoscientist runs method-patterns          # all categories
      evoscientist runs method-patterns --min-count 3  # only frequent categories
    """
    import math

    _FMT_A = re.compile(r"###\s+(✅|🔄|❌)\s+(?:METHOD|SKETCH)\s+\d+:\s+(.+)")
    _FMT_B = re.compile(r"###\s+Idea\s+\d+:\s+(.+)")
    _FMT_C = re.compile(r"###\s+M\d+:\s+(.+)")
    _STATUS_SURVIVED = re.compile(r"\*\*Status:\*\*\s*(✅|🔄)\s*\*\*SURVIVED\*\*|\bSurvive:\s*✅|\bSURVIVED\b", re.IGNORECASE)
    _STATUS_KILLED = re.compile(r"\*\*Status:\*\*\s*❌\s*\*\*KILLED\*\*|\bKill:\s*✅|\bKILL(?:ED)?\b", re.IGNORECASE)
    _EXEC_ROW = re.compile(r"\*\*KILLED\*\*[^|]*\|[^|]*\|([^|]+)\|")
    _DESC_STOP = re.compile(r"^###\s+|^---")

    def _extract_all_methods(path: Path) -> list[tuple[str, str, bool]]:
        """Return (name, description, survived) for every method in the file."""
        try:
            text = path.read_text(errors="replace")
        except OSError:
            return []

        killed_m_nums: set[str] = set()
        for row_match in _EXEC_ROW.finditer(text):
            for m_match in re.finditer(r"\bM(\d+)\b", row_match.group(1)):
                killed_m_nums.add(m_match.group(1))

        results: list[tuple[str, str, bool]] = []
        lines = text.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            status_icon: str | None = None
            raw_name: str | None = None

            ma = _FMT_A.match(line)
            mb = _FMT_B.match(line) if not ma else None
            mc = _FMT_C.match(line) if not ma and not mb else None

            if ma:
                status_icon, raw_name = ma.group(1), ma.group(2).strip()
            elif mb:
                raw_name = mb.group(1).strip()
                k = i + 1
                while k < len(lines) and not _DESC_STOP.match(lines[k]):
                    if _STATUS_SURVIVED.search(lines[k]):
                        status_icon = "✅"
                        break
                    if _STATUS_KILLED.search(lines[k]):
                        status_icon = "❌"
                        break
                    k += 1
                if status_icon is None:
                    status_icon = "✅"
            elif mc:
                raw_name = mc.group(1).strip()
                m_num_m = re.match(r"M(\d+):", line.lstrip("#").strip())
                m_num = m_num_m.group(1) if m_num_m else None
                if m_num and m_num in killed_m_nums:
                    status_icon = "❌"
                else:
                    k = i + 1
                    while k < len(lines) and not _DESC_STOP.match(lines[k]):
                        body = lines[k]
                        if re.search(r"Survive:\s*✅|Classification.*✅\s*METHOD", body):
                            status_icon = "✅"
                            break
                        if re.search(r"Kill:\s*✅|Classification.*❌\s*(?:KILL|REPLICATION|CHARACTERIZATION)", body):
                            status_icon = "❌"
                            break
                        k += 1
                    if status_icon is None:
                        status_icon = "✅"

            if raw_name is not None:
                survived = status_icon in ("✅", "🔄")
                desc_lines = []
                j = i + 1
                while j < len(lines) and not _DESC_STOP.match(lines[j]):
                    desc_lines.append(lines[j])
                    j += 1
                desc = " ".join(desc_lines).strip()
                results.append((raw_name, f"{raw_name} {desc}", survived))
                i = j
            else:
                i += 1
        return results

    runs_root = _get_runs_dir(workdir)
    if not runs_root.is_dir():
        console.print("[yellow]No runs directory found.[/yellow]")
        raise typer.Exit(1)

    # Collect all methods across all runs
    all_methods: list[tuple[str, str, bool]] = []
    for cm_path in sorted(runs_root.rglob("crystallized-methods.md")):
        all_methods.extend(_extract_all_methods(cm_path))

    if not all_methods:
        console.print("[yellow]No crystallized-methods.md files found.[/yellow]")
        raise typer.Exit(0)

    # Classify each method
    cat_total: dict[str, int] = {}
    cat_survived: dict[str, int] = {}
    uncategorized: list[tuple[str, bool]] = []

    compiled_cats = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _METHOD_CATEGORIES]

    for name, text, survived in all_methods:
        matched = False
        for pat, label in compiled_cats:
            if pat.search(text):
                cat_total[label] = cat_total.get(label, 0) + 1
                if survived:
                    cat_survived[label] = cat_survived.get(label, 0) + 1
                matched = True
                break
        if not matched:
            uncategorized.append((name, survived))

    # Build sorted rows: by total desc
    rows = []
    for _, label in _METHOD_CATEGORIES:
        total = cat_total.get(label, 0)
        if total < min_count:
            continue
        surv = cat_survived.get(label, 0)
        killed = total - surv
        rate = surv / total * 100 if total else 0
        rows.append((label, total, surv, killed, rate))

    rows.sort(key=lambda r: -r[1])

    # Uncategorized bucket
    unc_total = len(uncategorized)
    unc_surv = sum(1 for _, s in uncategorized if s)
    if unc_total >= min_count:
        rows.append(("(other)", unc_total, unc_surv, unc_total - unc_surv, unc_surv / unc_total * 100 if unc_total else 0))

    grand_total = sum(r[1] for r in rows)
    grand_surv = sum(r[2] for r in rows)

    console.print(f"\n[bold]Method Patterns[/bold] — {grand_total} methods across {sum(1 for _ in runs_root.rglob('crystallized-methods.md'))} runs\n")

    tbl = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
    tbl.add_column("Category", min_width=28)
    tbl.add_column("Total", justify="right", width=6)
    tbl.add_column("Surv", justify="right", width=5)
    tbl.add_column("Kill", justify="right", width=5)
    tbl.add_column("Surv%", justify="right", width=6)
    tbl.add_column("Bar", min_width=20)

    for label, total, surv, killed, rate in rows:
        bar_filled = round(rate / 100 * 20)
        bar = "[green]" + "█" * bar_filled + "[/green]" + "[dim]" + "░" * (20 - bar_filled) + "[/dim]"
        rate_str = f"{rate:.0f}%"
        if rate >= 70:
            rate_str = f"[green]{rate_str}[/green]"
        elif rate <= 30:
            rate_str = f"[red]{rate_str}[/red]"
        tbl.add_row(label, str(total), str(surv), str(killed), rate_str, bar)

    tbl.add_section()
    total_rate = grand_surv / grand_total * 100 if grand_total else 0
    tbl.add_row("[bold]TOTAL[/bold]", str(grand_total), str(grand_surv), str(grand_total - grand_surv), f"[bold]{total_rate:.0f}%[/bold]", "")
    console.print(tbl)

    console.print(f"\n[dim]Surv% = survived critic kill rounds (does not include expert panel PASS rate)[/dim]")


@runs_app.command("suggest")
def runs_suggest(
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root")] = None,
    top_gaps: Annotated[int, typer.Option("--top-gaps", help="Max gap suggestions to show")] = 5,
    generate_prompt: Annotated[bool, typer.Option("--generate-prompt", "-g", help="Output a ready-to-paste run prompt")] = False,
):
    """Suggest next research directions based on portfolio gaps.

    \b
    Analyzes completed runs to identify:
    - Underexplored research topics (low run count or low PASS rate)
    - Method categories with few experiments
    - High-value gaps mentioned across gap-map.md files

    \b
    Examples:
      evoscientist runs suggest
      evoscientist runs suggest --top-gaps 3
      evoscientist runs suggest --generate-prompt
    """
    runs_root = _get_runs_dir(workdir)
    if not runs_root.is_dir():
        console.print("[yellow]No runs directory found.[/yellow]")
        raise typer.Exit(1)

    console.print("\n[bold]Research Portfolio Suggestions[/bold]\n")

    # ── Section 1: Topic coverage ──────────────────────────────────────────
    # Reuse topic logic inline (simplified)
    topic_runs: dict[str, list[str]] = {}
    topic_pass: dict[str, int] = {}
    topic_total: dict[str, int] = {}

    compiled_topics = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _TOPIC_KEYWORDS]

    for run_dir in sorted(runs_root.iterdir()):
        if not run_dir.is_dir():
            continue
        art_dir = run_dir / "artifacts"
        if not art_dir.is_dir():
            continue
        label_matched: str | None = None
        for subdir in art_dir.iterdir():
            if not subdir.is_dir():
                continue
            for pat, label in compiled_topics:
                if pat.search(subdir.name):
                    label_matched = label
                    break
            if label_matched:
                break
        cat = label_matched or "(other)"
        topic_runs.setdefault(cat, []).append(run_dir.name)

        # expert panel stats
        ep = art_dir.rglob("expert-panel-review.md")
        for epf in ep:
            vd = _parse_expert_panel(epf.read_text(errors="replace"))
            topic_pass[cat] = topic_pass.get(cat, 0) + vd.get("pass_", 0)
            topic_total[cat] = topic_total.get(cat, 0) + vd.get("total", 0)

    # Topics with 0–1 runs
    sparse_topics = [(label, len(runs)) for label, runs in topic_runs.items()
                     if len(runs) <= 1 and label != "(other)"]
    sparse_topics.sort(key=lambda x: x[1])

    # Topics with low PASS rate and ≥2 runs
    low_pass_topics = []
    for label, runs in topic_runs.items():
        if len(runs) < 2 or label == "(other)":
            continue
        total = topic_total.get(label, 0)
        if total == 0:
            continue
        rate = topic_pass.get(label, 0) / total * 100
        if rate < 25:
            low_pass_topics.append((label, rate, len(runs)))
    low_pass_topics.sort(key=lambda x: x[1])

    console.print("[bold cyan]1. Underexplored Topics[/bold cyan]")
    if sparse_topics:
        for label, cnt in sparse_topics[:4]:
            cnt_str = "0 runs" if cnt == 0 else f"only {cnt} run"
            console.print(f"   • [yellow]{label}[/yellow] — {cnt_str} so far")
    else:
        console.print("   [dim]All known topics have ≥2 runs.[/dim]")

    if low_pass_topics:
        console.print("\n[bold cyan]2. Topics Needing More Exploration (Low PASS Rate)[/bold cyan]")
        for label, rate, n_runs in low_pass_topics[:3]:
            console.print(f"   • [yellow]{label}[/yellow] — {rate:.0f}% PASS across {n_runs} runs  (consider fresh angle)")

    # ── Section 2: Method category gaps ───────────────────────────────────
    # Read method-patterns data inline
    _FMT_A = re.compile(r"###\s+(✅|🔄|❌)\s+(?:METHOD|SKETCH)\s+\d+:\s+(.+)")
    _FMT_B = re.compile(r"###\s+Idea\s+\d+:\s+(.+)")
    _FMT_C = re.compile(r"###\s+M\d+:\s+(.+)")
    _DESC_STOP2 = re.compile(r"^###\s+|^---")
    _EXEC_ROW2 = re.compile(r"\*\*KILLED\*\*[^|]*\|[^|]*\|([^|]+)\|")

    def _count_methods_by_category(cm_path: Path) -> list[str]:
        """Return list of method names (all statuses) from a crystallized-methods.md."""
        try:
            text = cm_path.read_text(errors="replace")
        except OSError:
            return []
        killed_m_nums: set[str] = set()
        for row_m in _EXEC_ROW2.finditer(text):
            for m_m in re.finditer(r"\bM(\d+)\b", row_m.group(1)):
                killed_m_nums.add(m_m.group(1))
        names = []
        for line in text.splitlines():
            for pat in (_FMT_A, _FMT_B, _FMT_C):
                m = pat.match(line)
                if m:
                    raw = m.group(2) if pat is _FMT_A else m.group(1)
                    names.append(raw.strip())
                    break
        return names

    all_method_names: list[str] = []
    for cm_path in runs_root.rglob("crystallized-methods.md"):
        all_method_names.extend(_count_methods_by_category(cm_path))

    compiled_cats = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _METHOD_CATEGORIES]
    cat_counts: dict[str, int] = {}
    for name in all_method_names:
        matched = False
        for pat, label in compiled_cats:
            if pat.search(name):
                cat_counts[label] = cat_counts.get(label, 0) + 1
                matched = True
                break
        if not matched:
            cat_counts["(other)"] = cat_counts.get("(other)", 0) + 1

    untried_cats = [label for _, label in _METHOD_CATEGORIES
                    if cat_counts.get(label, 0) == 0]
    rare_cats = [(label, cat_counts.get(label, 0)) for _, label in _METHOD_CATEGORIES
                 if 0 < cat_counts.get(label, 0) <= 2]

    console.print("\n[bold cyan]3. Method Categories with Few Experiments[/bold cyan]")
    shown = 0
    for label in untried_cats[:3]:
        console.print(f"   • [yellow]{label}[/yellow] — never tried yet")
        shown += 1
    for label, cnt in sorted(rare_cats, key=lambda x: x[1])[:3 - shown]:
        console.print(f"   • [yellow]{label}[/yellow] — only {cnt} method(s) tried")
    if shown == 0 and not rare_cats:
        console.print("   [dim]All method categories have ≥3 experiments.[/dim]")

    # ── Section 3: Top gaps from gap-map.md files ─────────────────────────
    _GAP_HDR = re.compile(r"###\s+Gap\s+\d+:\s+(.+)")
    gap_mentions: dict[str, int] = {}

    for gm_path in runs_root.rglob("gap-map.md"):
        for line in gm_path.read_text(errors="replace").splitlines():
            m = _GAP_HDR.match(line)
            if m:
                gap_name = m.group(1).strip()
                # Normalize: strip parenthetical axis info
                base = re.split(r"\s*\(", gap_name)[0].strip()
                gap_mentions[base] = gap_mentions.get(base, 0) + 1

    # Sort by frequency (cross-run mentions = higher priority)
    top_gaps_list = sorted(gap_mentions.items(), key=lambda x: -x[1])[:top_gaps]

    console.print(f"\n[bold cyan]4. High-Value Gaps from gap-map.md (cross-run)[/bold cyan]")
    if top_gaps_list:
        for gap_name, count in top_gaps_list:
            count_str = f"mentioned in {count} run{'s' if count > 1 else ''}"
            console.print(f"   • [yellow]{gap_name}[/yellow]  [dim]({count_str})[/dim]")
    else:
        console.print("   [dim]No gap-map.md files found.[/dim]")

    # ── Section 4.5: Pipeline health diagnostics ──────────────────────────
    run_dirs_all = [d for d in runs_root.iterdir() if d.is_dir() and (d / "artifacts").is_dir()]
    pipeline_warnings: list[str] = []
    pipeline_ok: list[str] = []

    if run_dirs_all:
        # Aggregate funnel across all runs with artifacts
        agg: dict[str, int] = {"sketches": 0, "cryst_k": 0, "critic_k": 0,
                                "pretriage": 0, "pa_drops": 0, "phase3_surv": 0, "final_pass": 0}
        runs_missing_ki = 0
        runs_high_p3_entry = 0
        for rd in run_dirs_all:
            art_dir = rd / "artifacts"
            f = _collect_funnel(art_dir)
            for k in agg:
                agg[k] += f.get(k, 0)
            # Check for missing killed-ideas.md
            if not list(art_dir.rglob("killed-ideas.md")):
                runs_missing_ki += 1
            # Check Phase 3 entry count > 8 (p3_entry = survivors + crystallizer kills)
            p3_entry = f.get("phase3_surv", 0) + f.get("cryst_k", 0) + f.get("critic_k", 0) + f.get("pretriage", 0)
            if p3_entry > 8:
                runs_high_p3_entry += 1

        # Crystallizer kill rate check (target ≥30%)
        p3_total = agg["cryst_k"] + agg["critic_k"] + agg["phase3_surv"] + agg["pretriage"]
        if p3_total > 0:
            cryst_kill_rate = agg["cryst_k"] / p3_total * 100
            if cryst_kill_rate < 30:
                pipeline_warnings.append(
                    f"Crystallizer kill rate is [red]{cryst_kill_rate:.0f}%[/red] (target ≥30%) — "
                    "Prior Art Vicinity check may be skipped or too lenient (see V89 SKILL.md Step 4)"
                )
            else:
                pipeline_ok.append(f"Crystallizer kill rate {cryst_kill_rate:.0f}% ✓ (≥30% target)")

        # PA drop rate (target >0 if Prior Art check is being run)
        if agg["sketches"] > 0:
            pa_rate = agg["pa_drops"] / agg["sketches"] * 100
            if pa_rate == 0 and agg["sketches"] > 5:
                pipeline_warnings.append(
                    "No Prior Art Vicinity drops recorded across all runs — "
                    "ensure V89 PA check is being executed (2 arXiv searches per sketch)"
                )
            elif pa_rate > 0:
                pipeline_ok.append(f"Prior Art drops {pa_rate:.0f}% of sketches ✓")

        # Phase 3 entry cap
        if runs_high_p3_entry > 0:
            pipeline_warnings.append(
                f"{runs_high_p3_entry} run(s) entered Phase 3 with >8 ideas — "
                "V95 Phase 3 GATE (pre-triage to ≤8) may not be enforced"
            )
        else:
            pipeline_ok.append("Phase 3 entry ≤8 per run ✓ (V95 GATE respected)")

        # killed-ideas.md presence
        if runs_missing_ki > 0:
            pipeline_warnings.append(
                f"{runs_missing_ki} run(s) missing killed-ideas.md — "
                "kill audit trail incomplete (required by V93)"
            )
        else:
            pipeline_ok.append("All runs have killed-ideas.md ✓")

        console.print("\n[bold cyan]5. Pipeline Health[/bold cyan]")
        for w in pipeline_warnings:
            console.print(f"   [red]⚠[/red]  {w}")
        for ok in pipeline_ok:
            console.print(f"   [green]✓[/green]  [dim]{ok}[/dim]")
        if not pipeline_warnings and not pipeline_ok:
            console.print("   [dim]No runs with artifacts to analyze.[/dim]")

    # ── Summary recommendation ─────────────────────────────────────────────
    console.print("\n[dim]─────────────────────────────────────────────────────[/dim]")
    console.print("[bold]Recommended next run prompt focus:[/bold]")

    # Build recommendation strings for use in prompt generation too
    rec_topic_str: str = ""
    rec_method_str: str = ""
    rec_gaps_str: str = ""

    if untried_cats:
        rec_cat = untried_cats[0]
        console.print(f"  → Try [bold yellow]{rec_cat}[/bold yellow] methods (never explored in this portfolio)")
        rec_method_str = rec_cat
        # Infer topic from first sparse topic or default to KV Cache
        rec_topic_str = sparse_topics[0][0] if sparse_topics else "KV Cache Compression"
    elif sparse_topics:
        rec_topic = sparse_topics[0][0]
        console.print(f"  → Explore [bold yellow]{rec_topic}[/bold yellow] topic (underrepresented in portfolio)")
        rec_topic_str = rec_topic
    elif top_gaps_list:
        rec_gap = top_gaps_list[0][0]
        console.print(f"  → Address gap: [bold yellow]{rec_gap}[/bold yellow]")
        rec_topic_str = "KV Cache Compression"
        rec_method_str = rec_gap
    else:
        console.print("  → Portfolio is well-rounded. Consider a new topic entirely.")
        rec_topic_str = "a new research area"

    if top_gaps_list:
        rec_gaps_str = "\n".join(f"- {g}" for g, _ in top_gaps_list[:3])

    # ── Generate prompt (--generate-prompt flag) ───────────────────────────
    if generate_prompt:
        from datetime import datetime as _dt
        ts = _dt.now().strftime("%Y%m%d-%H%M")
        topic_slug = re.sub(r"[^a-z0-9]+", "-", rec_topic_str.lower()).strip("-")

        gaps_section = f"\n\nHigh-value gaps to address:\n{rec_gaps_str}" if rec_gaps_str else ""
        method_section = f"\n\nPrioritize {rec_method_str} methods (underexplored in current portfolio)." if rec_method_str else ""

        run_prompt = f"""Survey the research landscape for: {rec_topic_str}

Focus: Identify genuinely novel METHOD-level contributions that have NOT been published.
Avoid characterization studies (measuring phenomena) — every idea must propose an algorithm or system.{method_section}{gaps_section}

Suggested run name: {topic_slug}-{ts}
Mode: Lite (no GPU required)
""".strip()

        console.print("\n[bold cyan]Generated Run Prompt[/bold cyan]  [dim](copy and paste below)[/dim]")
        console.print("[dim]─────────────────────────────────────────────────────[/dim]")
        # Print without markup so it's clean to copy
        import sys
        print(run_prompt)
        console.print("[dim]─────────────────────────────────────────────────────[/dim]")
        run_name = f"{topic_slug}-{ts}"
        console.print(f"\n[bold]Launch workflow:[/bold]")
        console.print(f"[dim]  # Step 1: create run + inject portfolio context[/dim]")
        console.print(f"[dim]  evoscientist runs new {run_name}[/dim]")
        console.print(f"[dim]  # Step 2: launch[/dim]")
        console.print(f"[dim]  uv run python -m EvoScientist -m run -n {run_name} --auto-approve --ui cli -p \"$(cat prompt.txt)\"[/dim]")
        console.print(f"[dim]  # (after run completes)[/dim]")
        console.print(f"[dim]  evoscientist runs reflect {run_name}   # extract lessons → ideation-memory.md[/dim]")


@runs_app.command("prep-note")
def runs_prep_note(
    run_name: Annotated[str, typer.Argument(help="Run name to inject portfolio context into")],
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root")] = None,
    force: Annotated[bool, typer.Option("--force", "-f", help="Overwrite existing supervisor-note.md")] = False,
):
    """Pre-inject portfolio context note into a run directory before starting.

    \b
    Creates runs/<name>/supervisor-note.md with:
    - Topics already explored (avoid duplication)
    - Method categories that are underexplored (prioritize)
    - High-value research gaps from cross-run gap-map.md files

    The agent reads this at every Phase transition as high-priority guidance.

    \b
    Examples:
      evoscientist runs prep-note kv-routing-v3
      evoscientist runs prep-note kv-routing-v3 --force   # overwrite existing note
    """
    runs_root = _get_runs_dir(workdir)
    run_dir = runs_root / run_name
    note_path = run_dir / "supervisor-note.md"

    # Read ideation-memory.md lessons — populated by `runs reflect`
    from ..paths import MEMORY_DIR as _MEM_DIR_PN
    _mem_path_pn = Path(_MEM_DIR_PN) / "ideation-memory.md"
    ideation_sections: list[str] = []
    if _mem_path_pn.exists():
        _mem_text = _mem_path_pn.read_text(errors="replace")
        _raw_secs = re.split(r"(?=^## \d{4}-\d{2}-\d{2})", _mem_text, flags=re.MULTILINE)
        for _sec in _raw_secs:
            _sec = _sec.strip()
            if _sec and re.match(r"## \d{4}-\d{2}-\d{2}", _sec):
                ideation_sections.append(_sec)
        ideation_sections = ideation_sections[-3:]  # keep most recent 3

    if note_path.exists() and not force:
        console.print(f"[yellow]supervisor-note.md already exists in '{run_name}'. Use --force to overwrite.[/yellow]")
        raise typer.Exit(1)

    # ── Gather portfolio data (same analysis as runs_suggest) ──────────────
    if not runs_root.is_dir():
        console.print("[yellow]No runs/ directory found — using empty portfolio context.[/yellow]")

    # Topic coverage
    topic_runs: dict[str, list[str]] = {}
    topic_pass: dict[str, int] = {}
    topic_total: dict[str, int] = {}
    compiled_topics = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _TOPIC_KEYWORDS]

    for rd in sorted(runs_root.iterdir()) if runs_root.is_dir() else []:
        if not rd.is_dir() or rd.name == run_name:
            continue
        art_dir = rd / "artifacts"
        if not art_dir.is_dir():
            continue
        label_matched: str | None = None
        for subdir in art_dir.iterdir():
            if not subdir.is_dir():
                continue
            for pat, label in compiled_topics:
                if pat.search(subdir.name):
                    label_matched = label
                    break
            if label_matched:
                break
        cat = label_matched or "(other)"
        topic_runs.setdefault(cat, []).append(rd.name)
        for epf in art_dir.rglob("expert-panel-review.md"):
            vd = _parse_expert_panel(epf.read_text(errors="replace"))
            topic_pass[cat] = topic_pass.get(cat, 0) + vd.get("pass_", 0)
            topic_total[cat] = topic_total.get(cat, 0) + vd.get("total", 0)

    sparse_topics = [(label, len(runs)) for label, runs in topic_runs.items()
                     if len(runs) <= 1 and label != "(other)"]
    sparse_topics.sort(key=lambda x: x[1])

    # Method category gaps
    _FMT_A2 = re.compile(r"###\s+(✅|🔄|❌)\s+(?:METHOD|SKETCH)\s+\d+:\s+(.+)")
    _FMT_B2 = re.compile(r"###\s+Idea\s+\d+:\s+(.+)")
    _FMT_C2 = re.compile(r"###\s+M\d+:\s+(.+)")

    def _method_names_from(cm_path: Path) -> list[str]:
        try:
            text = cm_path.read_text(errors="replace")
        except OSError:
            return []
        names = []
        for line in text.splitlines():
            for pat in (_FMT_A2, _FMT_B2, _FMT_C2):
                m = pat.match(line)
                if m:
                    names.append((m.group(2) if pat is _FMT_A2 else m.group(1)).strip())
                    break
        return names

    all_method_names: list[str] = []
    if runs_root.is_dir():
        for cm_path in runs_root.rglob("crystallized-methods.md"):
            if run_name not in str(cm_path):
                all_method_names.extend(_method_names_from(cm_path))

    compiled_cats = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _METHOD_CATEGORIES]
    cat_counts: dict[str, int] = {}
    for mname in all_method_names:
        for pat, label in compiled_cats:
            if pat.search(mname):
                cat_counts[label] = cat_counts.get(label, 0) + 1
                break

    untried_cats = [label for _, label in _METHOD_CATEGORIES if cat_counts.get(label, 0) == 0]
    tried_cats = sorted(
        [(label, cnt) for label, cnt in cat_counts.items() if label != "(other)"],
        key=lambda x: -x[1],
    )

    # Cross-run gaps
    _GAP_HDR2 = re.compile(r"###\s+Gap\s+\d+:\s+(.+)")
    gap_mentions: dict[str, int] = {}
    if runs_root.is_dir():
        for gm_path in runs_root.rglob("gap-map.md"):
            if run_name not in str(gm_path):
                for line in gm_path.read_text(errors="replace").splitlines():
                    m = _GAP_HDR2.match(line)
                    if m:
                        base = re.split(r"\s*\(", m.group(1).strip())[0].strip()
                        gap_mentions[base] = gap_mentions.get(base, 0) + 1
    top_gaps_list = sorted(gap_mentions.items(), key=lambda x: -x[1])[:5]

    # ── Build supervisor note content ──────────────────────────────────────
    lines = ["# Portfolio Context Note (auto-generated by `runs prep-note`)", ""]

    if topic_runs:
        lines += ["## Already Explored Topics (avoid repeating same angle)"]
        for label, runs in sorted(topic_runs.items(), key=lambda x: -len(x[1])):
            if label == "(other)":
                continue
            total = topic_total.get(label, 0)
            pass_ = topic_pass.get(label, 0)
            rate_str = f", {pass_}/{total} PASS" if total else ""
            lines.append(f"- **{label}** — {len(runs)} run{'s' if len(runs) > 1 else ''}{rate_str}")
        lines.append("")

    if tried_cats:
        lines += ["## Method Categories Already Tried"]
        for label, cnt in tried_cats[:8]:
            lines.append(f"- {label}: {cnt} method{'s' if cnt > 1 else ''}")
        lines.append("")

    if untried_cats:
        lines += ["## Underexplored Method Categories (PRIORITIZE these)"]
        for label in untried_cats:
            lines.append(f"- **{label}** — never tried in this portfolio")
        lines.append("")
    elif sparse_topics:
        lines += ["## Underexplored Topics (PRIORITIZE these)"]
        for label, cnt in sparse_topics[:4]:
            cnt_str = "never explored" if cnt == 0 else f"only {cnt} run"
            lines.append(f"- **{label}** — {cnt_str}")
        lines.append("")

    if all_method_names:
        lines += ["## Specific Methods Already in Portfolio (DO NOT REPRODUCE)"]
        lines.append("These method names are already explored — do not re-propose them or close variants:")
        for mname in all_method_names[:30]:
            lines.append(f"- {mname}")
        if len(all_method_names) > 30:
            lines.append(f"- *(+{len(all_method_names) - 30} more — see crystallized-methods.md in other runs)*")
        lines.append("")

    if top_gaps_list:
        lines += ["## High-Value Research Gaps (from cross-run gap-map analysis)"]
        for gap_name, count in top_gaps_list:
            count_str = f"{count} run{'s' if count > 1 else ''}"
            lines.append(f"- {gap_name}  *(mentioned in {count_str})*")
        lines.append("")

    if ideation_sections:
        lines += ["## Lessons from Past Runs (ideation-memory.md)",
                  "*Automatically extracted by `runs reflect` — use these to guide ideation:*", ""]
        for _ls in ideation_sections:
            lines.append(_ls)
            lines.append("")

    # Quality feedback from graded runs
    if runs_root.is_dir():
        run_grades: list[dict] = []
        for rd in runs_root.iterdir():
            if not rd.is_dir() or rd.name == run_name:
                continue
            art = rd / "artifacts"
            if not art.is_dir():
                continue
            ep_pass = ep_total = 0
            critic_scores_g: list[float] = []
            has_revise = False
            for epf in art.rglob("expert-panel-review.md"):
                vd = _parse_expert_panel(epf.read_text(errors="replace"))
                ep_pass += vd.get("pass_", 0)
                ep_total += vd.get("total", 0)
                if vd.get("revise", 0) > 0:
                    has_revise = True
            has_revised_md = any(True for _ in art.rglob("expert-panel-review-revised.md"))
            for cf in art.rglob("critic-*.md"):
                pc = _parse_critic_review(cf.read_text(errors="replace"))
                s = pc.get("avg_score")
                if s is not None:
                    critic_scores_g.append(float(s))
            if ep_total == 0:
                continue
            pass_rate = ep_pass / ep_total
            critic_avg_g = sum(critic_scores_g) / len(critic_scores_g) if critic_scores_g else 0.0
            rerev_ok = (not has_revise) or has_revised_md
            composite = pass_rate * 40 + critic_avg_g * 3 + (10 if rerev_ok else 0)
            run_grades.append({
                "name": rd.name, "pass_rate": pass_rate, "pass_": ep_pass,
                "total": ep_total, "critic_avg": critic_avg_g, "rerev_ok": rerev_ok,
                "composite": composite,
            })

        if run_grades:
            best = max(run_grades, key=lambda x: x["composite"])
            worst = min(run_grades, key=lambda x: x["composite"])
            lines += ["## Quality Feedback from Historical Runs"]
            lines.append(f"**Best run so far:** `{best['name']}` — "
                         f"{int(best['pass_rate']*100)}% PASS ({best['pass_']}/{best['total']}), "
                         f"critic avg {best['critic_avg']:.1f}/10"
                         + ("" if best["rerev_ok"] else ", ⚠ re-review skipped"))
            if worst["name"] != best["name"]:
                lines.append(f"**Weakest run:** `{worst['name']}` — "
                             f"{int(worst['pass_rate']*100)}% PASS ({worst['pass_']}/{worst['total']}), "
                             f"critic avg {worst['critic_avg']:.1f}/10"
                             + ("" if worst["rerev_ok"] else ", ⚠ re-review skipped"))
            # Identify what correlates with success
            good_runs = [r for r in run_grades if r["pass_rate"] >= 0.4]
            if good_runs:
                avg_critic_good = sum(r["critic_avg"] for r in good_runs) / len(good_runs)
                lines.append(f"**Pattern:** Runs with PASS rate ≥ 40% had avg critic score {avg_critic_good:.1f}/10. "
                             f"Aim for critic scores above this threshold.")
            lines.append("")

    lines += [
        "## Guidance for This Run",
        "- Strongly prefer ideas in the PRIORITIZE categories above",
        "- The 'Specific Methods' list above is off-limits — avoid reproposing them",
        "- For any gap listed above: the gap is real — design a method that directly addresses it",
        "- Every method must be an algorithm or system, not a characterization study",
    ]

    note_content = "\n".join(lines) + "\n"

    # ── Write note ─────────────────────────────────────────────────────────
    run_dir.mkdir(parents=True, exist_ok=True)
    note_path.write_text(note_content, encoding="utf-8")

    n_topics = len([l for l in topic_runs if l != "(other)"])
    n_methods = len(all_method_names)
    n_gaps = len(top_gaps_list)
    n_lessons = len(ideation_sections)
    console.print(f"[green]✓ Written:[/green] {note_path}")
    lessons_str = f", {n_lessons} lesson block{'s' if n_lessons != 1 else ''}" if n_lessons else ""
    console.print(f"  Portfolio context: {n_topics} topics, {n_methods} methods, {n_gaps} gaps{lessons_str}")
    if n_lessons == 0 and _mem_path_pn.exists() is False:
        console.print(f"  [dim]Tip: run `evoscientist runs reflect` after each run to populate ideation-memory.md[/dim]")
    console.print(f"  [dim]The agent will read this at every Phase transition.[/dim]")


@runs_app.command("grade")
def runs_grade(
    run_name: Annotated[str | None, typer.Argument(help="Run name (default: most recent run)")] = None,
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root")] = None,
    all_runs: Annotated[bool, typer.Option("--all", "-a", help="Grade all runs")] = False,
):
    """Automated quality grading for completed runs.

    \b
    Scores each run on 4 dimensions and produces a letter grade:
    - Expert panel PASS rate (40%)
    - Critic average score (30%)
    - Artifact completeness (20%)
    - Re-review compliance (10%)

    \b
    Examples:
      evoscientist runs grade kv-routing-v1
      evoscientist runs grade           # most recent run
      evoscientist runs grade --all     # grade all runs, sorted by grade
    """
    runs_root = _get_runs_dir(workdir)

    def _grade_run(run_dir: Path) -> dict:
        art_dir = run_dir / "artifacts"
        if not art_dir.is_dir():
            return {"grade": "N/A", "score": 0.0, "detail": {}}

        topic_dir: Path | None = None
        for td in art_dir.iterdir():
            if td.is_dir():
                topic_dir = td
                break

        # ── Expert panel score (40%) ───────────────────────────────────────
        ep_score = 0.0
        n_pass = n_total = 0
        ep_file = topic_dir / "expert-panel-review.md" if topic_dir else None
        ep_revised = topic_dir / "expert-panel-review-revised.md" if topic_dir else None
        if ep_file and ep_file.exists():
            vd = _parse_expert_panel(ep_file.read_text(errors="replace"))
            n_pass = vd.get("pass_", 0)
            n_revise = vd.get("revise", 0)
            n_total = vd.get("total", 0)
            if n_total > 0:
                ep_score = (n_pass / n_total) * 100

        # ── Critic avg score (30%) ─────────────────────────────────────────
        critic_scores: list[float] = []
        if topic_dir:
            for cf in sorted(topic_dir.glob("critic-reviews/critic-*.md")):
                parsed = _parse_critic_review(cf.read_text(errors="replace"))
                s = parsed.get("avg_score")
                if s is not None:
                    critic_scores.append(float(s))
        critic_avg = (sum(critic_scores) / len(critic_scores)) * 10 if critic_scores else 0.0

        # ── Artifact completeness (20%) ────────────────────────────────────
        has_revise_ep = n_revise > 0 if ep_file and ep_file.exists() else False
        mandatory_files = [
            topic_dir / "landscape.md",
            topic_dir / "deep-analysis.md",
            topic_dir / "questions.md",
            topic_dir / "crystallized-methods.md",
            topic_dir / "expert-panel-review.md",
            topic_dir / "summary.md",
            topic_dir / "report.md",
            topic_dir / "summary-plain.md",
        ] if topic_dir else []
        n_mandatory = len(mandatory_files)
        n_present = sum(1 for f in mandatory_files if f.exists())
        has_critic = any(True for _ in (topic_dir.glob("critic-reviews/critic-*.md") if topic_dir else []))
        if has_critic:
            n_mandatory += 1
            n_present += 1
        artifact_score = (n_present / n_mandatory * 100) if n_mandatory else 0.0

        # ── Re-review compliance (10%) ─────────────────────────────────────
        if not has_revise_ep:
            rerv_score = 100.0  # no REVISE → compliant by definition
        elif ep_revised and ep_revised.exists():
            rerv_score = 100.0
        else:
            rerv_score = 0.0

        # ── Weighted composite ─────────────────────────────────────────────
        composite = (ep_score * 0.40 + critic_avg * 0.30 + artifact_score * 0.20 + rerv_score * 0.10)

        return {
            "grade": _score_to_grade(composite),
            "score": composite,
            "ep_score": ep_score,
            "critic_avg": critic_avg,
            "artifact_score": artifact_score,
            "rerv_score": rerv_score,
            "n_pass": n_pass,
            "n_total": n_total,
            "critic_avg_raw": sum(critic_scores) / len(critic_scores) if critic_scores else 0.0,
            "n_present": n_present,
            "n_mandatory": n_mandatory,
            "has_revise": has_revise_ep,
            "has_rerv": bool(ep_revised and ep_revised.exists()),
        }

    _GRADE_COLORS = {"A+": "bold green", "A": "green", "A-": "green", "B+": "cyan", "B": "cyan", "B-": "cyan", "C+": "yellow", "C": "yellow", "C-": "yellow", "D": "red", "F": "bold red", "N/A": "dim"}

    if all_runs:
        if not runs_root.is_dir():
            console.print("[yellow]No runs/ directory found.[/yellow]")
            raise typer.Exit(1)
        rows = []
        n_skipped = 0
        for rd in sorted(runs_root.iterdir()):
            if not rd.is_dir():
                continue
            g = _grade_run(rd)
            if g["grade"] == "N/A":
                continue
            # Only grade runs that have an expert panel review
            if g["n_total"] == 0:
                n_skipped += 1
                continue
            rows.append((rd.name, g))
        rows.sort(key=lambda x: -x[1]["score"])
        from rich.table import Table as _Table
        t = _Table(title=f"Run Quality Grades ({len(rows)} completed runs)", show_header=True)
        t.add_column("Run", style="bold")
        t.add_column("Grade", justify="center")
        t.add_column("Score", justify="right")
        t.add_column("Panel", justify="right")
        t.add_column("Critic", justify="right")
        t.add_column("Artifacts", justify="right")
        t.add_column("Re-Rev", justify="center")
        for rname, g in rows:
            col = _GRADE_COLORS.get(g["grade"], "white")
            rerv_str = "✓" if g["rerv_score"] == 100 else ("⚠" if not g["has_revise"] else "✗")
            t.add_row(
                rname,
                f"[{col}]{g['grade']}[/{col}]",
                f"{g['score']:.0f}",
                f"{g['ep_score']:.0f}%" if g["n_total"] else "—",
                f"{g['critic_avg_raw']:.1f}" if g["critic_avg_raw"] else "—",
                f"{g['n_present']}/{g['n_mandatory']}",
                rerv_str,
            )
        console.print(t)
        if n_skipped:
            console.print(f"[dim]({n_skipped} runs without expert panel review not shown — use 'runs check' to see their status)[/dim]")
        return

    # Single run
    if not runs_root.is_dir():
        console.print("[yellow]No runs/ directory found.[/yellow]")
        raise typer.Exit(1)
    if run_name:
        run_dir = runs_root / run_name
        if not run_dir.is_dir():
            console.print(f"[red]Run not found: {run_name}[/red]")
            raise typer.Exit(1)
    else:
        run_dirs = [d for d in runs_root.iterdir() if d.is_dir()]
        if not run_dirs:
            console.print("[yellow]No runs found.[/yellow]")
            raise typer.Exit(1)
        run_dir = max(run_dirs, key=lambda d: d.stat().st_mtime)

    g = _grade_run(run_dir)
    col = _GRADE_COLORS.get(g["grade"], "white")
    console.print(f"\n[bold]Quality Grade:[/bold] {run_dir.name}")
    console.print(f"  Grade: [{col}]{g['grade']}[/{col}]  (composite score: {g['score']:.1f}/100)\n")

    rerv_str = "✓ compliant" if g["rerv_score"] == 100 else ("N/A (no REVISE)" if not g["has_revise"] else "✗ MISSING (compliance violation)")
    rerv_col = "green" if g["rerv_score"] == 100 else ("dim" if not g["has_revise"] else "red")

    console.print(f"  [bold]Expert Panel[/bold] (40%):  {g['ep_score']:.0f}%  "
                  f"([dim]{g['n_pass']}/{g['n_total']} PASS[/dim])  → {g['ep_score'] * 0.4:.0f}pts")
    console.print(f"  [bold]Critic Score[/bold] (30%):  {g['critic_avg_raw']:.2f}/10  → {g['critic_avg'] * 0.3:.0f}pts")
    console.print(f"  [bold]Artifacts[/bold]    (20%):  {g['n_present']}/{g['n_mandatory']} mandatory  → {g['artifact_score'] * 0.2:.0f}pts")
    console.print(f"  [bold]Re-Review[/bold]    (10%):  [{rerv_col}]{rerv_str}[/{rerv_col}]  → {g['rerv_score'] * 0.1:.0f}pts")
    console.print()


@runs_app.command("reflect")
def runs_reflect(
    run_name: Annotated[str | None, typer.Argument(help="Run name (default: most recent)")] = None,
    workdir: Annotated[str | None, typer.Option("--workdir", "-w")] = None,
    write_memory: Annotated[bool, typer.Option("--write-memory/--no-write-memory", help="Append lessons to memory/ideation-memory.md")] = True,
):
    """Post-run reflection: extract lessons learned and optionally update ideation memory.

    \b
    Reads kill logs (killed-ideas.md), expert panel results, and surviving methods.
    Summarizes: what got killed and why, what survived, pattern insights.
    With --write-memory (default): appends a lesson block to memory/ideation-memory.md
    so future agents can benefit from this run's findings.

    \b
    Example:
      evoscientist runs reflect kv-routing-v1
      evoscientist runs reflect --no-write-memory   # print only, don't update memory
    """
    from datetime import datetime as _dt

    runs_root = _get_runs_dir(workdir)

    if run_name:
        run_dir = runs_root / run_name
        if not run_dir.exists():
            console.print(f"[red]Run not found: {run_name}[/red]")
            raise typer.Exit(1)
    else:
        run_dirs = [d for d in runs_root.iterdir() if d.is_dir() and (d / "artifacts").is_dir()]
        if not run_dirs:
            console.print("[yellow]No runs with artifacts found.[/yellow]")
            raise typer.Exit(1)
        run_dir = max(run_dirs, key=lambda d: d.stat().st_mtime)

    run_name = run_dir.name
    art_dir = run_dir / "artifacts"
    topic_dirs = [d for d in art_dir.iterdir() if d.is_dir()] if art_dir.exists() else []
    td = max(topic_dirs, key=lambda d: d.stat().st_mtime) if topic_dirs else None

    console.print(f"\n[bold]Post-Run Reflection:[/bold] {run_name}\n")

    # ── Killed ideas by stage ──────────────────────────────────────────────
    # Section headers that are NOT kill listings (summary tables, glossaries, etc.)
    _NON_KILL_SECTIONS = {
        "summary statistics", "key prior art references", "statistics",
        "legend", "notes", "glossary",
    }
    kill_summary: dict[str, list[str]] = {}
    ki_path = (td / "killed-ideas.md") if td else None
    if ki_path and ki_path.exists():
        ki_text = ki_path.read_text(errors="replace")
        for sec in re.split(r"^## ", ki_text, flags=re.MULTILINE):
            hdr = sec.split("\n", 1)[0].strip()
            if not hdr:
                continue
            if hdr.lower() in _NON_KILL_SECTIONS:
                continue
            # Parse markdown table rows — extract idea name from the right column.
            # Supports two common layouts:
            #   (a) | # | Idea | Type | ... |      → idea is 2nd cell (when 1st is numeric)
            #   (b) | arXiv ID | Title | ... |    → idea is 1st cell
            table_ideas: list[str] = []
            for line in sec.splitlines():
                if not line.startswith("|"):
                    continue
                cells = [c.strip() for c in line.strip("|").split("|")]
                cells = [c for c in cells if c]
                if len(cells) < 2:
                    continue
                if all(re.match(r"[-:]+$", c) for c in cells):
                    continue
                if cells[0].lower() in ("#", "idx", "idea", "sketch", "name", "method", "arxiv id", "kill category"):
                    continue
                if re.match(r"(\*\*)?\d+(\*\*)?$", cells[0]):
                    if len(cells) >= 2:
                        table_ideas.append(cells[1])
                else:
                    table_ideas.append(cells[0])
            h3_names = re.findall(r"^### (.+)", sec, re.MULTILINE)
            # Filter out sub-section headings that indicate absence of kills
            h3_names = [n for n in h3_names if "no kill" not in n.lower()]
            bullet_names = [
                m.group(1).strip()
                for m in re.finditer(r"^\s*[-*]\s+(?:\*\*)?(.+?)(?:\*\*)?\s*$", sec, re.MULTILINE)
            ]
            names = h3_names or table_ideas or bullet_names
            names = [n for n in names if n and len(n) > 2 and not re.match(r"^[-=_—\s]+$", n)]
            if names:
                kill_summary[hdr] = names[:10]

    # ── Surviving methods ──────────────────────────────────────────────────
    surviving: list[str] = []
    if td:
        # Single-file layout OR batched layout (crystallized-methods-batch1.md, batch2.md, ...)
        cm_files = [td / "crystallized-methods.md"]
        cm_files += sorted(td.glob("crystallized-methods-batch*.md"))
        cm_text_parts = [p.read_text(errors="replace") for p in cm_files if p.exists()]
        cm_combined = "\n\n".join(cm_text_parts)
        if cm_combined:
            # Accept: ### Method N: Name   |   ### ✅ Name   |   ### M1: Name
            surviving = re.findall(
                r"^###\s+(?:(?:Method|Idea|M)\s*\d+|✅[^:]+):\s*(.+)",
                cm_combined,
                re.MULTILINE,
            )

    # ── Expert panel ──────────────────────────────────────────────────────
    ep_pass = ep_revise = ep_reject = ep_total = 0
    if td:
        # Accept both flat ({td}/expert-panel-review*.md) and nested ({td}/expert-panel/*.md) layouts
        ep_paths = list(td.glob("expert-panel-review*.md"))
        ep_subdir = td / "expert-panel"
        if ep_subdir.is_dir():
            ep_paths += list(ep_subdir.glob("expert-panel-review*.md"))
        for ep in ep_paths:
            vd = _parse_expert_panel(ep.read_text(errors="replace"))
            ep_pass += vd.get("pass_", 0)
            ep_revise += vd.get("revise", 0)
            ep_reject += vd.get("reject", 0)
    ep_total = ep_pass + ep_revise + ep_reject

    # ── Print reflection ───────────────────────────────────────────────────
    if kill_summary:
        console.print("[bold cyan]Ideas killed by stage:[/bold cyan]")
        for stage, ideas in kill_summary.items():
            console.print(f"  [yellow]{stage}[/yellow] ({len(ideas)} killed)")
            for idea in ideas[:3]:
                console.print(f"    – {idea[:80]}")
            if len(ideas) > 3:
                console.print(f"    [dim]... +{len(ideas) - 3} more[/dim]")
    else:
        console.print("  [dim]No killed-ideas.md found.[/dim]")

    if surviving:
        console.print(f"\n[bold cyan]Surviving methods ({len(surviving)}):[/bold cyan]")
        for m in surviving[:5]:
            console.print(f"  ✓ {m.strip()[:80]}")
        if len(surviving) > 5:
            console.print(f"  [dim]... +{len(surviving) - 5} more[/dim]")

    if ep_total > 0:
        pass_rate = ep_pass / ep_total * 100
        console.print(f"\n[bold cyan]Expert Panel:[/bold cyan] {ep_pass}/{ep_total} PASS ({pass_rate:.0f}%),  {ep_revise} REVISE,  {ep_reject} REJECT")

    # ── Key pattern insight ─────────────────────────────────────────────────
    total_killed = sum(len(v) for v in kill_summary.values())
    dominant_kill_stage = max(kill_summary, key=lambda k: len(kill_summary[k])) if kill_summary else None
    insight_lines = []
    if dominant_kill_stage:
        insight_lines.append(f"Most ideas killed at: {dominant_kill_stage} ({len(kill_summary[dominant_kill_stage])} ideas)")
    if surviving:
        insight_lines.append(f"Survivors ({len(surviving)}): {', '.join(m[:30] for m in surviving[:3])}")
    if ep_total > 0:
        insight_lines.append(f"Expert Panel pass rate: {ep_pass}/{ep_total} = {ep_pass/ep_total*100:.0f}%")

    # ── Write to ideation-memory.md ────────────────────────────────────────
    if write_memory and insight_lines:
        from ..paths import MEMORY_DIR, set_workspace_root as _swr
        if workdir:
            _swr(workdir)
        mem_dir = Path(MEMORY_DIR)
        mem_dir.mkdir(exist_ok=True)
        mem_path = mem_dir / "ideation-memory.md"
        ts = _dt.now().strftime("%Y-%m-%d")

        lesson_block = f"\n## {ts} — {run_name}\n"
        for line in insight_lines:
            lesson_block += f"- {line}\n"
        if kill_summary:
            dominant_stage_ideas = kill_summary.get(dominant_kill_stage, [])[:3] if dominant_kill_stage else []
            if dominant_stage_ideas:
                lesson_block += f"- Killed at {dominant_kill_stage}: {', '.join(str(i)[:40] for i in dominant_stage_ideas)}\n"
        if surviving:
            lesson_block += f"- Do explore: {', '.join(m[:40] for m in surviving[:2])}\n"
        lesson_block += f"- Total killed: {total_killed},  survivors: {len(surviving)},  final PASS: {ep_pass}\n"

        with open(mem_path, "a", encoding="utf-8") as f:
            f.write(lesson_block)

        console.print(f"\n[green]✓ Lessons appended to:[/green] {mem_path}")
        console.print(f"  [dim]Future runs (via planner-agent and runs prep-note) will read this.[/dim]")
    elif write_memory:
        console.print("\n[dim]Nothing to write to ideation-memory.md (no kill/survive data).[/dim]")
    else:
        console.print("\n[dim](--no-write-memory: skipping memory update)[/dim]")

    console.print()


@runs_app.command("funnel")
def runs_funnel(
    run_name: Annotated[str | None, typer.Argument(help="Run name (default: most recent run)")] = None,
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root")] = None,
    all_runs: Annotated[bool, typer.Option("--all", "-a", help="Show cross-run aggregate funnel")] = False,
):
    """Idea lifecycle funnel: attrition from Phase 2.5 sketches to final survivors.

    \b
    Shows how many ideas were generated vs killed at each pipeline stage:
      Phase 2.5 sketches → Prior Art drops → Phase 3 entry
      → Crystallizer kills → Critic kills → Expert Panel rejects
      → Final survivors

    \b
    Example:
      evoscientist runs funnel kv-routing-v1
      evoscientist runs funnel --all    # cross-run aggregate
    """
    import re as _re

    runs_root = _get_runs_dir(workdir)

    # ── ALL RUNS MODE ──────────────────────────────────────────────────────
    if all_runs:
        run_dirs_all = sorted(
            [d for d in runs_root.iterdir() if d.is_dir() and (d / "artifacts").is_dir()],
            key=lambda d: d.stat().st_mtime, reverse=True,
        )
        if not run_dirs_all:
            console.print("[yellow]No runs found.[/yellow]")
            raise typer.Exit(1)
        tbl = Table(title="Idea Lifecycle Funnel — All Runs", show_header=True, header_style="bold")
        tbl.add_column("Run", no_wrap=True, min_width=20)
        tbl.add_column("Sketches", justify="right")
        tbl.add_column("PA drop", justify="right")
        tbl.add_column("Pretriage", justify="right")
        tbl.add_column("P3 entry", justify="right")
        tbl.add_column("Cryst K", justify="right")
        tbl.add_column("Critic K", justify="right")
        tbl.add_column("Survived", justify="right")
        tbl.add_column("Final PASS", justify="right")
        tbl.add_column("Survival%", justify="right")
        totals: dict[str, int] = {k: 0 for k in ["sketches","pa_drops","pretriage","cryst_k","critic_k","phase3_surv","panel_k","ep_revise","final_pass"]}
        for rd in run_dirs_all:
            f = _collect_funnel(rd / "artifacts")
            if f["sketches"] == 0 and f["phase3_surv"] == 0:
                continue
            p3_entry = f["phase3_surv"] + f["cryst_k"] + f["critic_k"] + f["pretriage"]
            surv_pct = f"{f['phase3_surv']/f['sketches']*100:.0f}%" if f["sketches"] else "—"
            tbl.add_row(
                rd.name,
                str(f["sketches"]) if f["sketches"] else "—",
                f"[yellow]{f['pa_drops']}[/yellow]" if f["pa_drops"] else "—",
                f"[yellow]{f['pretriage']}[/yellow]" if f["pretriage"] else "—",
                str(p3_entry) if p3_entry else "—",
                f"[red]{f['cryst_k']}[/red]" if f["cryst_k"] else "—",
                f"[red]{f['critic_k']}[/red]" if f["critic_k"] else "—",
                f"[green]{f['phase3_surv']}[/green]" if f["phase3_surv"] else "—",
                f"[bold green]{f['final_pass']}[/bold green]" if f["final_pass"] else "—",
                surv_pct,
            )
            for k in totals:
                totals[k] += f.get(k, 0)
        tot_surv = f"{totals['phase3_surv']/totals['sketches']*100:.0f}%" if totals["sketches"] else "—"
        tbl.add_section()
        tbl.add_row("[bold]TOTAL[/bold]",
            str(totals["sketches"]), str(totals["pa_drops"]) or "—", str(totals["pretriage"]) or "—",
            str(totals["phase3_surv"]+totals["cryst_k"]+totals["critic_k"]+totals["pretriage"]),
            str(totals["cryst_k"]) or "—", str(totals["critic_k"]) or "—",
            str(totals["phase3_surv"]), str(totals["final_pass"]) or "—", tot_surv,
        )
        console.print()
        console.print(tbl)
        console.print()
        return

    if run_name:
        run_dir = runs_root / run_name
        if not run_dir.exists():
            console.print(f"[red]Run not found: {run_name}[/red]")
            raise typer.Exit(1)
    else:
        run_dirs = [d for d in runs_root.iterdir() if d.is_dir() and (d / "artifacts").is_dir()]
        if not run_dirs:
            console.print("[yellow]No runs found.[/yellow]")
            raise typer.Exit(1)
        run_dir = max(run_dirs, key=lambda d: d.stat().st_mtime)

    art_dir = run_dir / "artifacts"
    if not art_dir.is_dir():
        console.print(f"[red]No artifacts directory in {run_dir.name}[/red]")
        raise typer.Exit(1)

    # ── Parse questions.md: Phase 2.5 sketches + Prior Art drops ──────────
    q_files = list(art_dir.rglob("questions.md"))
    total_sketches = 0
    prior_art_drops = 0
    for qf in q_files:
        txt = qf.read_text(errors="replace")
        # Count method sketches — each Q with a Method sketch line
        total_sketches += len(_re.findall(r"\*\*Method sketch", txt))
        # Count V89+ Prior Art Vicinity drops (explicit DROP in vicinity block)
        prior_art_drops += len(_re.findall(r"(?i)\*\*.*DROP.*the sketch|Prior Art Vicinity.*\n.*DROP", txt))

    # ── Parse crystallized-methods.md: Phase 3 entry + crystallizer kills ─
    cm_files = list(art_dir.rglob("crystallized-methods.md"))
    phase3_survivors = 0
    cryst_kills = 0
    for cm in cm_files:
        txt = cm.read_text(errors="replace")
        phase3_survivors += len(_re.findall(r"^###\s+Method\s+\d+", txt, _re.MULTILINE))
        cryst_kills += txt.count("❌")

    # ── Parse killed-ideas.md: kills by stage ─────────────────────────────
    ki_files = list(art_dir.rglob("killed-ideas.md"))
    cryst_kill_log = 0
    critic_kill_log = 0
    panel_kill_log = 0
    pretriage_kill_log = 0
    pa_drop_log = 0
    for ki in ki_files:
        txt = ki.read_text(errors="replace")
        sections = _re.split(r"^## ", txt, flags=_re.MULTILINE)
        for sec in sections:
            header = sec.split("\n", 1)[0].lower()
            # count rows in tables (| col | col |) or ### entries
            row_count = len(_re.findall(r"^\|[^-]", sec, _re.MULTILINE))
            h3_count = len(_re.findall(r"^### ", sec, _re.MULTILINE))
            count = max(row_count - 1, 0) or h3_count  # -1 for header row
            if "prior art vicinity" in header:
                pa_drop_log += count
            elif "pre-triage" in header or "pretriage" in header:
                pretriage_kill_log += count
            elif "crystallizer" in header:
                cryst_kill_log += count
            elif "critic" in header:
                critic_kill_log += count
            elif "expert" in header or "panel" in header:
                panel_kill_log += count

    # ── Parse expert-panel-review.md ──────────────────────────────────────
    ep_files = list(art_dir.rglob("expert-panel-review.md"))
    ep_pass = ep_revise = ep_reject = 0
    for ep in ep_files:
        vd = _parse_expert_panel(ep.read_text(errors="replace"))
        ep_pass += vd.get("pass_", 0)
        ep_revise += vd.get("revise", 0)
        ep_reject += vd.get("reject", 0)
    ep_total = ep_pass + ep_revise + ep_reject

    # ── Derive funnel counts ───────────────────────────────────────────────
    # Prefer killed-ideas.md (V93+) over inline annotations for PA drops
    pa_k = pa_drop_log or prior_art_drops
    pretriage_k = pretriage_kill_log
    cryst_k = cryst_kill_log or cryst_kills
    critic_k = critic_kill_log
    panel_k = panel_kill_log or ep_reject
    # Phase 3 entry = survivors + all phase-3 kills
    phase3_entry = phase3_survivors + cryst_k + critic_k + pretriage_k
    final_pass = ep_pass

    # ── Render funnel ──────────────────────────────────────────────────────
    console.print()
    console.print(f"[bold]Idea Lifecycle Funnel[/bold]  [dim]{run_dir.name}[/dim]\n")

    def bar(n: int, total: int, width: int = 30) -> str:
        if total == 0:
            return "░" * width
        filled = round(n / total * width)
        return "█" * filled + "░" * (width - filled)

    max_n = total_sketches or phase3_entry or 1

    def row(label: str, n: int, style: str = "white", note: str = "") -> None:
        pct = f"{n/max_n*100:.0f}%" if max_n else "—"
        b = bar(n, max_n)
        note_s = f"  [dim]{note}[/dim]" if note else ""
        console.print(f"  [{style}]{label:<28}[/{style}] {b}  [bold]{n:>3}[/bold]  [dim]{pct:>4}[/dim]{note_s}")

    row("Phase 2.5 sketches", total_sketches, "cyan")
    if pa_k > 0:
        row("  Prior Art drops (V89)", pa_k, "yellow", "killed before Phase 3")
    if pretriage_k > 0:
        row("  Pre-triage cuts (V93)", pretriage_k, "yellow", "ranked out before critic loop")
    phase3_in = phase3_entry if (pa_k or pretriage_k or not total_sketches) else (total_sketches - pa_k - pretriage_k)
    row("Phase 3 entry", phase3_in, "cyan")
    if cryst_k:
        row("  Crystallizer kills", cryst_k, "red", "low novelty / trivial extension")
    if critic_k:
        row("  Critic kills", critic_k, "red", "failed to reach PASS score")
    row("Phase 3 survivors", phase3_survivors, "green")
    if ep_total > 0:
        if panel_k:
            row("  Expert Panel rejects", panel_k, "red", "Expert A-D rejection")
        if ep_revise > 0:
            row("  Expert Panel REVISE", ep_revise, "yellow", "needs re-review")
        row("Final PASS", final_pass, "bold green")

    console.print()
    if total_sketches > 0 and phase3_survivors > 0:
        overall_rate = phase3_survivors / total_sketches * 100
        console.print(f"  [dim]Overall survival rate: {phase3_survivors}/{total_sketches} = {overall_rate:.0f}%[/dim]")
    if total_sketches > 0 and pa_k > 0:
        pa_rate = pa_k / total_sketches * 100
        target_color = "green" if pa_rate >= 30 else "yellow"
        console.print(f"  [dim]Prior Art pre-filter (V89): [{target_color}]{pa_k}/{total_sketches} = {pa_rate:.0f}%[/{target_color}]  (target ≥30%)[/dim]")
    elif total_sketches > 0:
        console.print(f"  [dim]Prior Art pre-filter: no DROP annotations found (V89 data requires a new run)[/dim]")

    # V113: Funnel health warnings
    if total_sketches > 0 and total_sketches < 10:
        console.print(f"  [yellow]⚠ Only {total_sketches} sketches — target is 15-20 (V85). Too few to reach ≥30% kill rate with meaningful survivors.[/yellow]")
    if phase3_in > 8:
        console.print(f"  [yellow]⚠ Phase 3 entry = {phase3_in} ideas (> 8 cap). V95 Phase 3 GATE may not have been applied.[/yellow]")
    if total_sketches >= 10 and pa_k == 0 and total_sketches > 5:
        console.print(f"  [dim]Tip: Run V89 Prior Art Vicinity check to filter duplicates before Phase 3.[/dim]")
    console.print()


def _build_dashboard_renderables(runs_root: Path, top: int) -> tuple[list[object], str]:
    """Build all dashboard renderables.  Returns (renderables_list, timestamp_str)."""
    from rich.console import Group
    from rich.panel import Panel
    from rich.text import Text

    all_run_dirs = [d for d in sorted(runs_root.iterdir()) if d.is_dir() and (d / "artifacts").is_dir()]
    n_runs = len(all_run_dirs)
    ts = datetime.now().strftime("%H:%M:%S")

    parts: list[object] = []

    # ── Leaderboard ────────────────────────────────────────────────────────
    rows_lb: list[tuple] = []
    for run_dir in all_run_dirs:
        art_dir = run_dir / "artifacts"
        n_artifacts = sum(1 for _ in art_dir.rglob("*.md")) if art_dir.is_dir() else 0
        ep_files = list(art_dir.rglob("expert-panel-review.md")) if art_dir.is_dir() else []
        n_pass = n_revise = n_reject = 0
        for ep in ep_files:
            vd = _parse_expert_panel(ep.read_text(errors="replace"))
            n_pass += vd.get("pass_", 0); n_revise += vd.get("revise", 0); n_reject += vd.get("reject", 0)
        cr_files = sorted(art_dir.rglob("critic-*.md")) if art_dir.is_dir() else []
        all_scores: list[float] = []
        for cf in cr_files:
            p = _parse_critic_review(cf.read_text(errors="replace")); v = p.get("avg_score")
            if v is not None: all_scores.append(float(v))
        critic_avg = sum(all_scores) / len(all_scores) if all_scores else 0.0
        score = critic_avg * 0.5 + n_pass * 3.0 - n_reject * 0.5 + min(n_artifacts / 20.0, 1.0)
        pass_pct = n_pass / (n_pass + n_revise + n_reject) * 100 if (n_pass + n_revise + n_reject) > 0 else 0.0
        rows_lb.append((score, run_dir.name, critic_avg, n_pass, n_revise, n_reject, n_artifacts, pass_pct))
    rows_lb.sort(key=lambda r: -r[0])
    grand_pass = sum(r[3] for r in rows_lb)
    grand_total_methods = sum(r[3] + r[4] + r[5] for r in rows_lb)
    overall_pass_pct = grand_pass / grand_total_methods * 100 if grand_total_methods else 0

    tbl_lb = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
    tbl_lb.add_column("#", width=2); tbl_lb.add_column("Run", min_width=20)
    tbl_lb.add_column("Score", justify="right", width=6); tbl_lb.add_column("Critic", justify="right", width=6)
    tbl_lb.add_column("PASS%", justify="right", width=6)
    for rank, (score, name, critic_avg, n_pass, n_revise, n_reject, artifacts, pass_pct) in enumerate(rows_lb[:top], 1):
        rank_s = {1: "[bold yellow]1[/]", 2: "[bold cyan]2[/]", 3: "[bold green]3[/]"}.get(rank, str(rank))
        critic_s = f"{critic_avg:.1f}" if critic_avg else "—"
        pass_s = f"{pass_pct:.0f}%" if (n_pass + n_revise + n_reject) > 0 else "—"
        tbl_lb.add_row(rank_s, name, f"{score:.1f}", critic_s, pass_s)

    lb_footer = Text(f"Portfolio: {grand_pass}/{grand_total_methods} PASS ({overall_pass_pct:.0f}%)", style="dim")
    parts.append(Panel(Group(tbl_lb, lb_footer), title=f"[bold cyan]Top {top} Runs[/bold cyan]", border_style="dim cyan", padding=(0, 1)))

    # ── Topic distribution ─────────────────────────────────────────────────
    topic_counts: dict[str, int] = {}; topic_pass_d: dict[str, int] = {}; topic_total_d: dict[str, int] = {}
    compiled_topics = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _TOPIC_KEYWORDS]
    for run_dir in all_run_dirs:
        art_dir = run_dir / "artifacts"
        if not art_dir.is_dir(): continue
        label_matched: str | None = None
        for subdir in art_dir.iterdir():
            if not subdir.is_dir(): continue
            for pat, label in compiled_topics:
                if pat.search(subdir.name): label_matched = label; break
            if label_matched: break
        cat = label_matched or "(other)"
        topic_counts[cat] = topic_counts.get(cat, 0) + 1
        for ep in art_dir.rglob("expert-panel-review.md"):
            vd = _parse_expert_panel(ep.read_text(errors="replace"))
            topic_pass_d[cat] = topic_pass_d.get(cat, 0) + vd.get("pass_", 0)
            topic_total_d[cat] = topic_total_d.get(cat, 0) + vd.get("total", 0)

    tbl_top = Table(show_header=False, box=None, padding=(0, 1))
    tbl_top.add_column("Topic", min_width=30); tbl_top.add_column("Runs", justify="right", width=5)
    tbl_top.add_column("PASS%", justify="right", width=6); tbl_top.add_column("Bar", min_width=12)
    for label, cnt in sorted(topic_counts.items(), key=lambda x: -x[1])[:6]:
        tot = topic_total_d.get(label, 0); rate = topic_pass_d.get(label, 0) / tot * 100 if tot > 0 else None
        rate_s = f"{rate:.0f}%" if rate is not None else "—"
        tbl_top.add_row(label, str(cnt), rate_s, "[cyan]" + "▪" * min(cnt, 12) + "[/cyan]")
    parts.append(Panel(tbl_top, title="[bold cyan]Topics[/bold cyan]", border_style="dim cyan", padding=(0, 1)))

    # ── Method survival ────────────────────────────────────────────────────
    _FMT_A2 = re.compile(r"###\s+(✅|🔄|❌)\s+(?:METHOD|SKETCH)\s+\d+:\s+(.+)")
    _FMT_B2 = re.compile(r"###\s+Idea\s+\d+:\s+(.+)")
    _FMT_C2 = re.compile(r"###\s+M\d+:\s+(.+)")
    _DESC_STOP3 = re.compile(r"^###\s+|^---")
    _EXEC_ROW3 = re.compile(r"\*\*KILLED\*\*[^|]*\|[^|]*\|([^|]+)\|")
    _SURV3 = re.compile(r"\*\*Status:\*\*\s*(✅|🔄)\s*\*\*SURVIVED\*\*|\bSurvive:\s*✅|\bSURVIVED\b", re.IGNORECASE)
    _KILL3 = re.compile(r"\*\*Status:\*\*\s*❌\s*\*\*KILLED\*\*|\bKill:\s*✅|\bKILL(?:ED)?\b", re.IGNORECASE)
    cat_total2: dict[str, int] = {}; cat_surv2: dict[str, int] = {}
    compiled_cats2 = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _METHOD_CATEGORIES]
    for cm_path in runs_root.rglob("crystallized-methods.md"):
        try: text = cm_path.read_text(errors="replace")
        except OSError: continue
        killed_m: set[str] = {m.group(1) for row in _EXEC_ROW3.finditer(text) for m in re.finditer(r"\bM(\d+)\b", row.group(1))}
        lines = text.splitlines(); i = 0
        while i < len(lines):
            line = lines[i]; icon: str | None = None; name: str | None = None
            ma = _FMT_A2.match(line); mb = _FMT_B2.match(line) if not ma else None; mc = _FMT_C2.match(line) if not ma and not mb else None
            if ma: icon, name = ma.group(1), ma.group(2).strip()
            elif mb:
                name = mb.group(1).strip()
                for k in range(i + 1, min(i + 30, len(lines))):
                    if _DESC_STOP3.match(lines[k]): break
                    if _SURV3.search(lines[k]): icon = "✅"; break
                    if _KILL3.search(lines[k]): icon = "❌"; break
                if icon is None: icon = "✅"
            elif mc:
                name = mc.group(1).strip(); mn = re.match(r"M(\d+):", line.lstrip("#").strip())
                if mn and mn.group(1) in killed_m: icon = "❌"
                else:
                    for k in range(i + 1, min(i + 30, len(lines))):
                        if _DESC_STOP3.match(lines[k]): break
                        if re.search(r"Survive:\s*✅", lines[k]): icon = "✅"; break
                        if re.search(r"Kill:\s*✅", lines[k]): icon = "❌"; break
                    if icon is None: icon = "✅"
            if name:
                survived = icon in ("✅", "🔄"); desc_end = i + 1
                while desc_end < len(lines) and not _DESC_STOP3.match(lines[desc_end]): desc_end += 1
                desc = " ".join(lines[i + 1:desc_end]); search_text = f"{name} {desc}"
                for pat, lbl in compiled_cats2:
                    if pat.search(search_text):
                        cat_total2[lbl] = cat_total2.get(lbl, 0) + 1
                        if survived: cat_surv2[lbl] = cat_surv2.get(lbl, 0) + 1
                        break
                i = desc_end
            else: i += 1

    tbl_mc = Table(show_header=False, box=None, padding=(0, 1))
    tbl_mc.add_column("Category", min_width=26); tbl_mc.add_column("N", justify="right", width=4)
    tbl_mc.add_column("Surv%", justify="right", width=6); tbl_mc.add_column("Bar", min_width=12)
    for _, lbl in _METHOD_CATEGORIES:
        total = cat_total2.get(lbl, 0)
        if total == 0: continue
        surv = cat_surv2.get(lbl, 0); rate = surv / total * 100; bar_f = round(rate / 100 * 12)
        bar = "[green]" + "█" * bar_f + "[/green]" + "[dim]" + "░" * (12 - bar_f) + "[/dim]"
        rate_s = f"[green]{rate:.0f}%[/green]" if rate >= 70 else (f"[red]{rate:.0f}%[/red]" if rate <= 30 else f"{rate:.0f}%")
        tbl_mc.add_row(lbl, str(total), rate_s, bar)
    parts.append(Panel(tbl_mc, title="[bold cyan]Method Survival[/bold cyan]", border_style="dim cyan", padding=(0, 1)))

    # ── Suggestion ─────────────────────────────────────────────────────────
    untried = [lbl for _, lbl in _METHOD_CATEGORIES if cat_total2.get(lbl, 0) == 0]
    sparse_t = sorted([(lbl, cnt) for lbl, cnt in topic_counts.items() if cnt <= 1 and lbl != "(other)"], key=lambda x: x[1])
    if untried:
        sug = f"Try [bold yellow]{untried[0]}[/bold yellow] methods (never explored)"
    elif sparse_t:
        sug = f"Explore [bold yellow]{sparse_t[0][0]}[/bold yellow] ({sparse_t[0][1]} run so far)"
    else:
        sug = "Portfolio is well-rounded — consider a new topic entirely."
    parts.append(Panel(Text.from_markup(f"  → {sug}"), title="[bold cyan]Next Run[/bold cyan]", border_style="dim cyan", padding=(0, 1)))

    return parts, ts


@runs_app.command("dashboard")
def runs_dashboard(
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root")] = None,
    top: Annotated[int, typer.Option("--top", help="Runs to show in leaderboard section")] = 5,
    watch: Annotated[bool, typer.Option("--watch", help="Live-refresh dashboard every N seconds")] = False,
    interval: Annotated[int, typer.Option("--interval", "-i", help="Refresh interval in seconds (--watch only)")] = 30,
):
    """Single-screen portfolio overview: leaderboard + topics + method patterns + suggestion.

    \b
    Combines the key analytics into one compact dashboard. Two modes:
      CLI  (default): one-shot render, pipe-friendly
      Live (--watch): auto-refreshing Rich Live panel (Ctrl+C to exit)

    \b
    Example:
      evoscientist runs dashboard              # one-shot CLI
      evoscientist runs dashboard --watch      # live dashboard (30s refresh)
      evoscientist runs dashboard --watch -i 10 --top 3
    """
    runs_root = _get_runs_dir(workdir)
    if not runs_root.is_dir():
        console.print("[yellow]No runs directory found.[/yellow]")
        raise typer.Exit(1)

    if not watch:
        # ── CLI mode: one-shot ─────────────────────────────────────────────
        from rich.console import Group
        parts, ts = _build_dashboard_renderables(runs_root, top)
        n_runs = sum(1 for d in runs_root.iterdir() if d.is_dir() and (d / "artifacts").is_dir())
        console.print(f"\n[bold]EvoScientist Portfolio Dashboard[/bold]  [dim]({n_runs} runs)[/dim]\n")
        for part in parts:
            console.print(part)
        return

    # ── Watch mode: Rich Live ──────────────────────────────────────────────
    import time
    from rich.console import Group
    from rich.live import Live
    from rich.text import Text

    def _render() -> object:
        parts, ts = _build_dashboard_renderables(runs_root, top)
        n_runs = sum(1 for d in runs_root.iterdir() if d.is_dir() and (d / "artifacts").is_dir())
        header = Text(f"EvoScientist Portfolio Dashboard  ({n_runs} runs)  [refreshed {ts}  Ctrl+C to exit]", style="bold")
        return Group(header, *parts)

    console.print(f"[dim]Starting live dashboard (every {interval}s)...[/dim]")
    try:
        with Live(_render(), console=console, refresh_per_second=1, screen=True) as live:
            while True:
                time.sleep(interval)
                live.update(_render())
    except KeyboardInterrupt:
        pass
    console.print("\n[dim]Dashboard closed.[/dim]")

    # ── Section 1: Mini leaderboard ────────────────────────────────────────
    rows_lb: list[tuple] = []
    for run_dir in all_run_dirs:
        art_dir = run_dir / "artifacts"
        n_artifacts = sum(1 for _ in art_dir.rglob("*.md")) if art_dir.is_dir() else 0

        ep_files = list(art_dir.rglob("expert-panel-review.md")) if art_dir.is_dir() else []
        n_pass = n_revise = n_reject = 0
        for ep in ep_files:
            vd = _parse_expert_panel(ep.read_text(errors="replace"))
            n_pass += vd.get("pass_", 0)
            n_revise += vd.get("revise", 0)
            n_reject += vd.get("reject", 0)

        cr_files = sorted(art_dir.rglob("critic-*.md")) if art_dir.is_dir() else []
        all_scores: list[float] = []
        for cf in cr_files:
            parsed = _parse_critic_review(cf.read_text(errors="replace"))
            v = parsed.get("avg_score")
            if v is not None:
                all_scores.append(float(v))
        critic_avg = sum(all_scores) / len(all_scores) if all_scores else 0.0

        score = critic_avg * 0.5 + n_pass * 3.0 - n_reject * 0.5
        score += min(n_artifacts / 20.0, 1.0)
        pass_pct = n_pass / (n_pass + n_revise + n_reject) * 100 if (n_pass + n_revise + n_reject) > 0 else 0.0
        rows_lb.append((score, run_dir.name, critic_avg, n_pass, n_revise, n_reject, n_artifacts, pass_pct))

    rows_lb.sort(key=lambda r: -r[0])
    grand_pass = sum(r[3] for r in rows_lb)
    grand_total_methods = sum(r[3] + r[4] + r[5] for r in rows_lb)
    overall_pass_pct = grand_pass / grand_total_methods * 100 if grand_total_methods else 0

    console.print(f"[bold cyan]Top {top} Runs (by composite score)[/bold cyan]")
    tbl_lb = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
    tbl_lb.add_column("#", width=2)
    tbl_lb.add_column("Run", min_width=20)
    tbl_lb.add_column("Score", justify="right", width=6)
    tbl_lb.add_column("Critic", justify="right", width=6)
    tbl_lb.add_column("PASS%", justify="right", width=6)

    for rank, (score, name, critic_avg, n_pass, n_revise, n_reject, artifacts, pass_pct) in enumerate(rows_lb[:top], 1):
        rank_s = {1: "[bold yellow]1[/]", 2: "[bold cyan]2[/]", 3: "[bold green]3[/]"}.get(rank, str(rank))
        critic_s = f"{critic_avg:.1f}" if critic_avg else "—"
        pass_s = f"{pass_pct:.0f}%" if (n_pass + n_revise + n_reject) > 0 else "—"
        tbl_lb.add_row(rank_s, name, f"{score:.1f}", critic_s, pass_s)
    console.print(tbl_lb)
    console.print(f"[dim]Portfolio: {grand_pass}/{grand_total_methods} methods PASS ({overall_pass_pct:.0f}% overall)[/dim]\n")

    # ── Section 2: Topic distribution ──────────────────────────────────────
    console.print("[bold cyan]Topic Distribution[/bold cyan]")
    topic_counts: dict[str, int] = {}
    topic_pass_d: dict[str, int] = {}
    topic_total_d: dict[str, int] = {}
    compiled_topics = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _TOPIC_KEYWORDS]

    for run_dir in all_run_dirs:
        art_dir = run_dir / "artifacts"
        if not art_dir.is_dir():
            continue
        label_matched: str | None = None
        for subdir in art_dir.iterdir():
            if not subdir.is_dir():
                continue
            for pat, label in compiled_topics:
                if pat.search(subdir.name):
                    label_matched = label
                    break
            if label_matched:
                break
        cat = label_matched or "(other)"
        topic_counts[cat] = topic_counts.get(cat, 0) + 1
        for ep in art_dir.rglob("expert-panel-review.md"):
            vd = _parse_expert_panel(ep.read_text(errors="replace"))
            topic_pass_d[cat] = topic_pass_d.get(cat, 0) + vd.get("pass_", 0)
            topic_total_d[cat] = topic_total_d.get(cat, 0) + vd.get("total", 0)

    tbl_top = Table(show_header=False, box=None, padding=(0, 1))
    tbl_top.add_column("Topic", min_width=30)
    tbl_top.add_column("Runs", justify="right", width=5)
    tbl_top.add_column("PASS%", justify="right", width=6)
    tbl_top.add_column("Bar", min_width=12)

    for label, cnt in sorted(topic_counts.items(), key=lambda x: -x[1])[:6]:
        tot = topic_total_d.get(label, 0)
        rate = topic_pass_d.get(label, 0) / tot * 100 if tot > 0 else None
        rate_s = f"{rate:.0f}%" if rate is not None else "—"
        bar_len = min(cnt, 12)
        bar = "[cyan]" + "▪" * bar_len + "[/cyan]"
        tbl_top.add_row(label, str(cnt), rate_s, bar)
    console.print(tbl_top)
    console.print()

    # ── Section 3: Method survival by category ────────────────────────────
    console.print("[bold cyan]Method Category Survival[/bold cyan]")
    _FMT_A2 = re.compile(r"###\s+(✅|🔄|❌)\s+(?:METHOD|SKETCH)\s+\d+:\s+(.+)")
    _FMT_B2 = re.compile(r"###\s+Idea\s+\d+:\s+(.+)")
    _FMT_C2 = re.compile(r"###\s+M\d+:\s+(.+)")
    _DESC_STOP3 = re.compile(r"^###\s+|^---")
    _EXEC_ROW3 = re.compile(r"\*\*KILLED\*\*[^|]*\|[^|]*\|([^|]+)\|")
    _SURV3 = re.compile(r"\*\*Status:\*\*\s*(✅|🔄)\s*\*\*SURVIVED\*\*|\bSurvive:\s*✅|\bSURVIVED\b", re.IGNORECASE)
    _KILL3 = re.compile(r"\*\*Status:\*\*\s*❌\s*\*\*KILLED\*\*|\bKill:\s*✅|\bKILL(?:ED)?\b", re.IGNORECASE)

    cat_total2: dict[str, int] = {}
    cat_surv2: dict[str, int] = {}
    compiled_cats2 = [(re.compile(pat, re.IGNORECASE), label) for pat, label in _METHOD_CATEGORIES]

    for cm_path in runs_root.rglob("crystallized-methods.md"):
        try:
            text = cm_path.read_text(errors="replace")
        except OSError:
            continue
        killed_m: set[str] = {m.group(1) for row in _EXEC_ROW3.finditer(text) for m in re.finditer(r"\bM(\d+)\b", row.group(1))}
        lines = text.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            icon: str | None = None
            name: str | None = None
            ma = _FMT_A2.match(line)
            mb = _FMT_B2.match(line) if not ma else None
            mc = _FMT_C2.match(line) if not ma and not mb else None
            if ma:
                icon, name = ma.group(1), ma.group(2).strip()
            elif mb:
                name = mb.group(1).strip()
                for k in range(i + 1, min(i + 30, len(lines))):
                    if _DESC_STOP3.match(lines[k]):
                        break
                    if _SURV3.search(lines[k]):
                        icon = "✅"
                        break
                    if _KILL3.search(lines[k]):
                        icon = "❌"
                        break
                if icon is None:
                    icon = "✅"
            elif mc:
                name = mc.group(1).strip()
                mn = re.match(r"M(\d+):", line.lstrip("#").strip())
                if mn and mn.group(1) in killed_m:
                    icon = "❌"
                else:
                    for k in range(i + 1, min(i + 30, len(lines))):
                        if _DESC_STOP3.match(lines[k]):
                            break
                        if re.search(r"Survive:\s*✅", lines[k]):
                            icon = "✅"
                            break
                        if re.search(r"Kill:\s*✅", lines[k]):
                            icon = "❌"
                            break
                    if icon is None:
                        icon = "✅"
            if name:
                survived = icon in ("✅", "🔄")
                desc_end = i + 1
                while desc_end < len(lines) and not _DESC_STOP3.match(lines[desc_end]):
                    desc_end += 1
                desc = " ".join(lines[i + 1:desc_end])
                search_text = f"{name} {desc}"
                for pat, lbl in compiled_cats2:
                    if pat.search(search_text):
                        cat_total2[lbl] = cat_total2.get(lbl, 0) + 1
                        if survived:
                            cat_surv2[lbl] = cat_surv2.get(lbl, 0) + 1
                        break
                i = desc_end
            else:
                i += 1

    tbl_mc = Table(show_header=False, box=None, padding=(0, 1))
    tbl_mc.add_column("Category", min_width=26)
    tbl_mc.add_column("N", justify="right", width=4)
    tbl_mc.add_column("Surv%", justify="right", width=6)
    tbl_mc.add_column("Bar", min_width=12)

    for _, lbl in _METHOD_CATEGORIES:
        total = cat_total2.get(lbl, 0)
        if total == 0:
            continue
        surv = cat_surv2.get(lbl, 0)
        rate = surv / total * 100
        bar_f = round(rate / 100 * 12)
        bar = "[green]" + "█" * bar_f + "[/green]" + "[dim]" + "░" * (12 - bar_f) + "[/dim]"
        rate_s = f"[green]{rate:.0f}%[/green]" if rate >= 70 else (f"[red]{rate:.0f}%[/red]" if rate <= 30 else f"{rate:.0f}%")
        tbl_mc.add_row(lbl, str(total), rate_s, bar)
    console.print(tbl_mc)
    console.print()

    # ── Section 4: Top suggestion ──────────────────────────────────────────
    console.print("[bold cyan]Next Run Suggestion[/bold cyan]")
    untried = [lbl for _, lbl in _METHOD_CATEGORIES if cat_total2.get(lbl, 0) == 0]
    sparse_t = [(lbl, cnt) for lbl, cnt in topic_counts.items() if cnt <= 1 and lbl != "(other)"]
    sparse_t.sort(key=lambda x: x[1])
    if untried:
        console.print(f"   → Try [bold yellow]{untried[0]}[/bold yellow] methods (never explored)")
    elif sparse_t:
        console.print(f"   → Explore [bold yellow]{sparse_t[0][0]}[/bold yellow] topic ({sparse_t[0][1]} run so far)")
    else:
        console.print("   → Portfolio is well-rounded — consider a new topic entirely.")
    console.print()


@runs_app.command("trend")
def runs_trend(
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root")] = None,
    top: Annotated[int, typer.Option("--top", "-n", help="Max runs to show (oldest-first)")] = 20,
):
    """Quality trend table — key metrics for each run in chronological order.

    \b
    Shows how grade, PASS rate, critic avg, and kill rate have changed across runs:
      Run | Grade | PASS% | Critic | Kill% | Surv%

    \b
    Sorted oldest-first so improvements (or regressions) are visible left-to-right.

    \b
    Example:
      evoscientist runs trend
      evoscientist runs trend --top 10
    """
    runs_root = _get_runs_dir(workdir)
    if not runs_root.is_dir():
        console.print("[yellow]No runs directory found.[/yellow]")
        raise typer.Exit(1)

    run_dirs = sorted(
        [d for d in runs_root.iterdir() if d.is_dir() and (d / "artifacts").is_dir()],
        key=lambda d: d.stat().st_mtime,  # oldest first
    )[:top]

    if not run_dirs:
        console.print("[yellow]No runs with artifacts found.[/yellow]")
        raise typer.Exit(1)

    tbl = Table(title="Quality Trend — Chronological", show_header=True, header_style="bold")
    tbl.add_column("#", width=3)
    tbl.add_column("Run", no_wrap=True, min_width=18)
    tbl.add_column("Grade", justify="center", width=6)
    tbl.add_column("PASS%", justify="right", width=6)
    tbl.add_column("Critic", justify="right", width=6)
    tbl.add_column("Kill%", justify="right", width=6)
    tbl.add_column("Surv%", justify="right", width=6)

    for i, run_dir in enumerate(run_dirs, 1):
        art_dir = run_dir / "artifacts"
        topic_dirs = [d for d in art_dir.iterdir() if d.is_dir()] if art_dir.exists() else []
        td = max(topic_dirs, key=lambda d: d.stat().st_mtime) if topic_dirs else None

        # Expert panel
        ep_pass = ep_total = 0
        if td:
            for ep in td.glob("expert-panel-review*.md"):
                vd = _parse_expert_panel(ep.read_text(errors="replace"))
                ep_pass += vd.get("pass_", 0)
                ep_total += vd.get("total", 0)
        pass_pct = ep_pass / ep_total * 100 if ep_total > 0 else None

        # Critic avg
        critic_scores: list[float] = []
        if td:
            for cf in td.rglob("critic-*.md"):
                p = _parse_critic_review(cf.read_text(errors="replace"))
                s = p.get("avg_score")
                if s is not None:
                    critic_scores.append(float(s))
        critic_avg = sum(critic_scores) / len(critic_scores) if critic_scores else None

        # Funnel data (kill rate + survival)
        f = _collect_funnel(art_dir) if art_dir.exists() else {}
        total_k = f.get("cryst_k", 0) + f.get("critic_k", 0) + f.get("pretriage", 0) + f.get("pa_drops", 0)
        denom = f.get("sketches", 0) or (f.get("phase3_surv", 0) + total_k)
        kill_pct = total_k / denom * 100 if denom > 0 else None
        surv_pct = f.get("phase3_surv", 0) / f.get("sketches", 1) * 100 if f.get("sketches") else None

        # Grade
        if ep_total > 0 and critic_avg is not None:
            artifact_score = sum(
                1 for fn in ["landscape.md", "deep-analysis.md", "questions.md",
                             "crystallized-methods.md", "expert-panel-review.md",
                             "summary.md", "report.md", "summary-plain.md"]
                if td and (td / fn).exists()
            ) / 8 * 100
            composite = (pass_pct or 0) * 0.40 + (critic_avg * 10) * 0.30 + artifact_score * 0.20
            grade = _score_to_grade(composite)
            grade_col = _GRADE_COLORS.get(grade, "white")
            grade_s = f"[{grade_col}]{grade}[/{grade_col}]"
        else:
            grade_s = "[dim]—[/dim]"

        pass_s = f"{pass_pct:.0f}%" if pass_pct is not None else "—"
        critic_s = f"{critic_avg * 10:.1f}" if critic_avg is not None else "—"
        kill_s = f"[green]{kill_pct:.0f}%[/green]" if (kill_pct or 0) >= 30 else (f"{kill_pct:.0f}%" if kill_pct is not None else "—")
        surv_s = f"{surv_pct:.0f}%" if surv_pct is not None else "—"

        tbl.add_row(str(i), run_dir.name, grade_s, pass_s, critic_s, kill_s, surv_s)

    console.print()
    console.print(tbl)
    console.print("[dim]Sorted oldest-first. Grade = 40% PASS + 30% Critic + 20% Artifacts. Kill% = all kills / all ideas.[/dim]\n")


@runs_app.command("compare")
def runs_compare(
    run_a: Annotated[str, typer.Argument(help="First run (baseline)")],
    run_b: Annotated[str, typer.Argument(help="Second run (comparison)")],
    workdir: Annotated[str | None, typer.Option("--workdir", "-w")] = None,
):
    """Side-by-side metrics comparison of two runs.

    \b
    Shows funnel stats, grade, PASS%, critic avg, kill rates — one column per run.
    Use to compare different topic configs, prompt versions, or topic choices.

    \b
    Example:
      evoscientist runs compare kv-cache-v1 kv-routing-v1
    """
    runs_root = _get_runs_dir(workdir)

    def _collect_run_stats(run_name: str) -> dict:
        run_dir = runs_root / run_name
        if not run_dir.exists():
            return {"error": f"Run not found: {run_name}"}
        art_dir = run_dir / "artifacts"
        if not art_dir.exists():
            return {"error": f"No artifacts in {run_name}"}
        topic_dirs = [d for d in art_dir.iterdir() if d.is_dir()]
        td = max(topic_dirs, key=lambda d: d.stat().st_mtime) if topic_dirs else None

        ep_pass = ep_total = 0
        critic_scores: list[float] = []
        if td:
            for ep in td.glob("expert-panel-review*.md"):
                vd = _parse_expert_panel(ep.read_text(errors="replace"))
                ep_pass += vd.get("pass_", 0)
                ep_total += vd.get("total", 0)
            for cf in td.rglob("critic-*.md"):
                p = _parse_critic_review(cf.read_text(errors="replace"))
                s = p.get("avg_score")
                if s is not None:
                    critic_scores.append(float(s))

        f = _collect_funnel(art_dir)
        total_k = f.get("cryst_k", 0) + f.get("critic_k", 0) + f.get("pretriage", 0) + f.get("pa_drops", 0)
        denom = f.get("sketches", 0) or (f.get("phase3_surv", 0) + total_k)

        pass_pct = ep_pass / ep_total * 100 if ep_total > 0 else None
        critic_avg = sum(critic_scores) / len(critic_scores) if critic_scores else None
        kill_pct = total_k / denom * 100 if denom > 0 else None
        surv_pct = f.get("phase3_surv", 0) / f["sketches"] * 100 if f.get("sketches") else None

        # Grade
        grade = None
        if ep_total > 0 and critic_avg is not None:
            artifact_score = sum(
                1 for fn in ["landscape.md", "deep-analysis.md", "questions.md",
                             "crystallized-methods.md", "expert-panel-review.md",
                             "summary.md", "report.md", "summary-plain.md"]
                if td and (td / fn).exists()
            ) / 8 * 100
            composite = (pass_pct or 0) * 0.40 + (critic_avg * 10) * 0.30 + artifact_score * 0.20
            grade = _score_to_grade(composite)

        return {
            "grade": grade, "pass_pct": pass_pct, "critic_avg": critic_avg,
            "kill_pct": kill_pct, "surv_pct": surv_pct,
            "sketches": f.get("sketches", 0), "pa_drops": f.get("pa_drops", 0),
            "pretriage": f.get("pretriage", 0), "cryst_k": f.get("cryst_k", 0),
            "critic_k": f.get("critic_k", 0), "phase3_surv": f.get("phase3_surv", 0),
            "final_pass": f.get("final_pass", 0), "ep_total": ep_total,
        }

    def _fmt(val: object, suffix: str = "", hi_color: str = "green", lo_thresh: float | None = None) -> str:
        if val is None:
            return "[dim]—[/dim]"
        if isinstance(val, float):
            s = f"{val:.0f}{suffix}"
        else:
            s = f"{val}{suffix}"
        if lo_thresh is not None and isinstance(val, (int, float)) and val >= lo_thresh:
            return f"[{hi_color}]{s}[/{hi_color}]"
        return s

    sa = _collect_run_stats(run_a)
    sb = _collect_run_stats(run_b)

    if "error" in sa:
        console.print(f"[red]{sa['error']}[/red]")
        raise typer.Exit(1)
    if "error" in sb:
        console.print(f"[red]{sb['error']}[/red]")
        raise typer.Exit(1)

    tbl = Table(title=f"Run Comparison: {run_a}  vs  {run_b}", show_header=True, header_style="bold")
    tbl.add_column("Metric", min_width=22)
    tbl.add_column(run_a, justify="right", min_width=14)
    tbl.add_column(run_b, justify="right", min_width=14)

    def row(label: str, key: str, suffix: str = "", lo_thresh: float | None = None) -> None:
        va = sa.get(key)
        vb = sb.get(key)
        tbl.add_row(label, _fmt(va, suffix, lo_thresh=lo_thresh), _fmt(vb, suffix, lo_thresh=lo_thresh))

    grade_a = sa.get("grade") or "—"
    grade_b = sb.get("grade") or "—"
    ga_col = _GRADE_COLORS.get(grade_a, "white")
    gb_col = _GRADE_COLORS.get(grade_b, "white")
    tbl.add_row("Grade", f"[{ga_col}]{grade_a}[/{ga_col}]", f"[{gb_col}]{grade_b}[/{gb_col}]")

    row("PASS%",              "pass_pct",     "%",  lo_thresh=40)
    row("Critic avg",         "critic_avg",   "",   lo_thresh=7.0)
    row("Sketches",           "sketches")
    row("Prior Art drops",    "pa_drops")
    row("Pre-triage cuts",    "pretriage")
    row("Crystallizer kills", "cryst_k")
    row("Critic kills",       "critic_k")
    row("Phase 3 survivors",  "phase3_surv",  "",   lo_thresh=3)
    row("Expert Panel total", "ep_total")
    row("Final PASS",         "final_pass",   "",   lo_thresh=1)
    row("Kill%",              "kill_pct",     "%",  lo_thresh=30)
    row("Survival%",          "surv_pct",     "%")

    console.print()
    console.print(tbl)
    console.print("[dim]Grade = 40% PASS + 30% Critic + 20% Artifacts. Kill%≥30% and PASS%≥40% are highlighted green.[/dim]\n")


@runs_app.command("brief")
def runs_brief(
    run_name: Annotated[str | None, typer.Argument(help="Run name (defaults to most recent)")] = None,
    workdir: Annotated[str | None, typer.Option("--workdir", "-w")] = None,
    lines: Annotated[int, typer.Option("--lines", "-n", help="Lines of summary to show")] = 8,
):
    """Quick one-screen summary of a run: stats + summary excerpt.

    \b
    Shows: grade, PASS%, critic avg, kill rate, top surviving methods, and
    the first N lines of summary-plain.md (or summary.md as fallback).

    \b
    Example:
      evoscientist runs brief
      evoscientist runs brief kv-routing-v1
      evoscientist runs brief --lines 15
    """
    runs_root = _get_runs_dir(workdir)
    if not runs_root.is_dir():
        console.print("[yellow]No runs directory found.[/yellow]")
        raise typer.Exit(1)

    if run_name:
        run_dir = runs_root / run_name
        if not run_dir.exists():
            console.print(f"[red]Run not found: {run_name}[/red]")
            raise typer.Exit(1)
    else:
        run_dirs = [d for d in runs_root.iterdir() if d.is_dir() and (d / "artifacts").is_dir()]
        if not run_dirs:
            console.print("[yellow]No runs with artifacts found.[/yellow]")
            raise typer.Exit(1)
        run_dir = max(run_dirs, key=lambda d: d.stat().st_mtime)

    art_dir = run_dir / "artifacts"
    topic_dirs = [d for d in art_dir.iterdir() if d.is_dir()] if art_dir.exists() else []
    td = max(topic_dirs, key=lambda d: d.stat().st_mtime) if topic_dirs else None

    console.print(f"\n[bold]Run: {run_dir.name}[/bold]\n")

    # ── Stats row ──────────────────────────────────────────────────────────
    ep_pass = ep_total = 0
    critic_scores: list[float] = []
    if td:
        for ep in td.glob("expert-panel-review*.md"):
            vd = _parse_expert_panel(ep.read_text(errors="replace"))
            ep_pass += vd.get("pass_", 0)
            ep_total += vd.get("total", 0)
        for cf in td.rglob("critic-*.md"):
            p = _parse_critic_review(cf.read_text(errors="replace"))
            s = p.get("avg_score")
            if s is not None:
                critic_scores.append(float(s))

    f = _collect_funnel(art_dir) if art_dir.exists() else {}
    total_k = f.get("cryst_k", 0) + f.get("critic_k", 0) + f.get("pretriage", 0) + f.get("pa_drops", 0)
    denom = f.get("sketches", 0) or (f.get("phase3_surv", 0) + total_k)

    pass_pct = ep_pass / ep_total * 100 if ep_total > 0 else None
    critic_avg = sum(critic_scores) / len(critic_scores) if critic_scores else None
    kill_pct = total_k / denom * 100 if denom > 0 else None

    stats_parts = []
    if pass_pct is not None:
        stats_parts.append(f"PASS {pass_pct:.0f}%")
    if critic_avg is not None:
        stats_parts.append(f"Critic {critic_avg * 10:.1f}")
    if f.get("sketches"):
        stats_parts.append(f"Sketches {f['sketches']}")
    if kill_pct is not None:
        kc = "[green]" if kill_pct >= 30 else ""
        ke = "[/green]" if kill_pct >= 30 else ""
        stats_parts.append(f"{kc}Kill {kill_pct:.0f}%{ke}")
    if f.get("final_pass"):
        stats_parts.append(f"[bold green]Final PASS {f['final_pass']}[/bold green]")

    if stats_parts:
        console.print("  " + "  |  ".join(stats_parts))
    else:
        console.print("  [dim]No stats available[/dim]")

    # ── Surviving methods ──────────────────────────────────────────────────
    if td:
        cm_path = td / "crystallized-methods.md"
        if cm_path.exists():
            method_names = re.findall(r"^###\s+(?:Method\s+\d+|✅[^:]+):\s*(.+)", cm_path.read_text(errors="replace"), re.MULTILINE)
            if method_names:
                console.print(f"\n[bold cyan]Surviving methods ({len(method_names)}):[/bold cyan]")
                for mn in method_names[:5]:
                    console.print(f"  • {mn.strip()}")
                if len(method_names) > 5:
                    console.print(f"  [dim]... +{len(method_names) - 5} more[/dim]")

    # ── Summary excerpt ────────────────────────────────────────────────────
    summary_path: Path | None = None
    if td:
        for fn in ("summary-plain.md", "summary.md"):
            p = td / fn
            if p.exists():
                summary_path = p
                break

    if summary_path:
        text_lines = summary_path.read_text(errors="replace").splitlines()
        # Skip leading blank lines and the title line
        start = 0
        for i, line in enumerate(text_lines):
            if line.strip() and not line.startswith("#"):
                start = i
                break
        excerpt = text_lines[start: start + lines]
        console.print(f"\n[bold cyan]Summary excerpt ({summary_path.name}):[/bold cyan]")
        console.print("[dim]" + "─" * 60 + "[/dim]")
        for line in excerpt:
            console.print(f"  {line}")
        if len(text_lines) - start > lines:
            console.print(f"  [dim]... ({len(text_lines) - start - lines} more lines — open {summary_path.name} for full text)[/dim]")
    else:
        console.print("\n  [dim]No summary file found.[/dim]")

    console.print()


def _archive_run_markdown(run_dir: Path, results_root: Path) -> list[Path]:
    """Copy every ``.md`` under ``runs/{name}/{artifacts,memory}/`` into
    ``results/{name}/`` preserving relative structure.

    The per-run ``runs/`` tree is gitignored scratch — without this archival
    step, the raw ``landscape.md`` / ``crystallized-methods.md`` /
    ``expert-panel-review.md`` etc. vanish once the run directory is cleaned,
    leaving ``methods-library.md`` with dangling ``Source:`` pointers. Figures
    and binaries are skipped to keep the versioned ``results/`` lean.

    Returns the list of archived destination paths (already existed or freshly
    copied). Idempotent: subsequent calls overwrite with ``shutil.copy2`` so
    the most recent on-disk content wins.
    """
    import shutil

    archived: list[Path] = []
    dest_root = results_root / run_dir.name
    for sub in ("artifacts", "memory"):
        src_root = run_dir / sub
        if not src_root.exists():
            continue
        for md in src_root.rglob("*.md"):
            rel = md.relative_to(run_dir)
            dst = dest_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(md, dst)
            archived.append(dst)
    return archived


@runs_app.command("promote")
def runs_promote(
    run_name: Annotated[str, typer.Argument(help="Run name containing the method to promote")],
    method_num: Annotated[int | None, typer.Argument(help="Method number (1-based). Omit to list methods.")] = None,
    workdir: Annotated[str | None, typer.Option("--workdir", "-w")] = None,
    library: Annotated[str, typer.Option("--library", "-l", help="Output library file")] = "methods-library.md",
    no_archive: Annotated[bool, typer.Option("--no-archive", help="Skip copying raw artifacts to results/{run_name}/")] = False,
):
    """Promote a surviving method from a run into the portfolio methods-library.md.

    \b
    Extracts a method section from crystallized-methods.md and appends it to
    methods-library.md (workspace root), creating a cross-run curated method list.

    \b
    Examples:
      evoscientist runs promote kv-routing-v1          # list available methods
      evoscientist runs promote kv-routing-v1 2        # promote Method 2
    """
    runs_root = _get_runs_dir(workdir)
    run_dir = runs_root / run_name
    if not run_dir.exists():
        console.print(f"[red]Run not found: {run_name}[/red]")
        raise typer.Exit(1)

    # Find crystallized-methods.md (single or batched). When batched, each batch
    # is parsed independently to preserve per-batch method numbering, then method
    # numbers are re-indexed globally so the user sees a flat 1..N list.
    art_dir = run_dir / "artifacts"
    cm_files: list[Path] = []
    if art_dir.exists():
        for topic in art_dir.iterdir():
            if not topic.is_dir():
                continue
            cm_files.extend(_find_crystallized_methods(topic))
    if not cm_files:
        console.print(f"[yellow]No crystallized-methods.md found in {run_name}[/yellow]")
        raise typer.Exit(1)

    # Use the first file's directory for locating expert-panel-review.md
    cm_path = cm_files[0]

    # Method header: colon/period separator is mandatory to avoid matching
    # "### Method 1 (ESK) - HIGH PRIORITY" in Recommendations sections.
    _METHOD_HDR = re.compile(
        r"^(?P<hdr>#{2,4}\s+(?:(?:✅|🔄|❌)\s+)?(?:METHOD|Idea|M)\s*(?P<num>\d+)[:\.]\s*(?P<name>.+))$",
        re.IGNORECASE | re.MULTILINE,
    )
    # Sections after these level-2 headings are secondary (recommendations,
    # killed tables, summaries) — strip them before parsing method headers.
    _STOP_SECTIONS = re.compile(
        r"^##\s+(Killed Ideas|Summary|Recommendations?|Key Prior Art|Notes|Legend)\b",
        re.IGNORECASE | re.MULTILINE,
    )

    sections: list[tuple[int, str, str]] = []  # (num_global, name, content)
    global_num = 0
    for f in cm_files:
        cm_text = f.read_text(errors="replace")
        stop_match = _STOP_SECTIONS.search(cm_text)
        method_scope = cm_text[:stop_match.start()] if stop_match else cm_text
        matches = list(_METHOD_HDR.finditer(method_scope))
        for i, m in enumerate(matches):
            global_num += 1
            name = m.group("name").strip()
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(method_scope)
            content = method_scope[start:end].strip()
            sections.append((global_num, name, content))
    # For single-file backward compat, keep cm_text defined (used by PASS detection)
    cm_text = "\n\n".join(p.read_text(errors="replace") for p in cm_files)

    if not sections:
        console.print(f"[yellow]No parseable method sections found in {cm_path.name}[/yellow]")
        raise typer.Exit(1)

    if method_num is None:
        # List available methods
        cm_label = cm_path.name if len(cm_files) == 1 else f"{len(cm_files)} batched files"
        console.print(f"\n[bold]Methods in {run_name}[/bold]  [dim]({cm_label})[/dim]\n")
        # Collect expert-panel text (flat + nested layouts)
        ep_texts: list[str] = []
        for candidate in [
            cm_path.parent / "expert-panel-review.md",
            cm_path.parent / "expert-panel-review-revised.md",
            cm_path.parent / "expert-panel" / "expert-panel-review.md",
            cm_path.parent / "expert-panel" / "expert-panel-review-revised.md",
        ]:
            if candidate.exists():
                ep_texts.append(candidate.read_text(errors="replace"))
        ep_txt_all = "\n\n".join(ep_texts)
        for num, name, _ in sections:
            ep_icon = ""
            if ep_txt_all:
                name_key = name[:20].lower()
                idx = ep_txt_all.lower().find(name_key)
                if idx >= 0 and re.search(r"\bPASS\b", ep_txt_all[idx:idx + 300]):
                    ep_icon = "  [green]★ PASS[/green]"
            console.print(f"  [bold]{num}[/bold]  {name}{ep_icon}")
        console.print(f"\n[dim]Run: evoscientist runs promote {run_name} <number>[/dim]")
        return

    # Find the requested method
    match_sec = next(((n, nm, c) for n, nm, c in sections if n == method_num), None)
    if not match_sec:
        console.print(f"[red]Method {method_num} not found. Available: {[n for n, _, _ in sections]}[/red]")
        raise typer.Exit(1)

    _, method_name, method_content = match_sec

    # Determine library path (workspace root)
    from ..paths import WORKSPACE_ROOT
    workspace = Path(WORKSPACE_ROOT)
    lib_path = workspace / library

    # Archive raw markdown artifacts to results/{run_name}/ BEFORE writing the
    # library entry, so the Source: pointer always resolves to a git-tracked
    # file even after runs/ is cleaned. The run's own crystallized-methods.md
    # path is the preferred Source pointer; fall back to the runs/ path if
    # archival is disabled or fails.
    archived: list[Path] = []
    if not no_archive:
        archived = _archive_run_markdown(run_dir, workspace / "results")

    archived_cm = next(
        (p for p in archived if p.name == cm_path.name and p.parent.name == cm_path.parent.name),
        None,
    )
    source_path = archived_cm if archived_cm is not None else cm_path
    source_rel = source_path.relative_to(workspace)

    date_str = datetime.now().strftime("%Y-%m-%d")
    entry = (
        f"\n---\n\n"
        f"## [{run_name}] {method_name}\n\n"
        f"*Promoted: {date_str} | Source: {source_rel}*\n\n"
        f"{method_content}\n"
    )

    # Create or append to library
    if not lib_path.exists():
        lib_path.write_text(f"# Methods Library\n\n*Curated surviving methods from EvoScientist runs.*\n", encoding="utf-8")

    with open(lib_path, "a", encoding="utf-8") as f:
        f.write(entry)

    console.print(f"[green]✓ Promoted:[/green] {method_name}")
    console.print(f"  Run: {run_name}  →  {lib_path}")
    if archived:
        console.print(f"  [dim]Archived {len(archived)} markdown file(s) → results/{run_name}/[/dim]")
    n_methods = cm_text.count("## [")
    total = len(list(lib_path.read_text(errors="replace").split("## [")) ) - 1
    console.print(f"  Library now has {total} method(s): {lib_path.name}")


# =============================================================================
# Config commands
# =============================================================================


@config_app.callback(invoke_without_command=True)
def config_callback(ctx: typer.Context):
    """Configuration management commands"""
    if ctx.invoked_subcommand is None:
        config_list()


@config_app.command("list")
def config_list():
    """List all configuration values"""
    from ..config import get_config_path, list_config

    config_data = list_config()

    table = Table(title="EvoScientist Configuration", show_header=True)
    table.add_column("Setting", style="cyan")
    table.add_column("Value")

    # Mask API keys
    def format_value(key: str, value: Any) -> str:
        if "api_key" in key and value:
            return "***" + str(value)[-4:] if len(str(value)) > 4 else "***"
        if value == "":
            return "[dim](not set)[/dim]"
        return str(value)

    for key, value in config_data.items():
        table.add_row(key, format_value(key, value))

    console.print(table)
    console.print(f"\n[dim]Config file: {get_config_path()}[/dim]")


@config_app.command("get")
def config_get(key: str = typer.Argument(..., help="Configuration key to get")):
    """Get a single configuration value"""
    from ..config import get_config_value

    value = get_config_value(key)
    if value is None:
        console.print(f"[red]Unknown key: {key}[/red]")
        raise typer.Exit(1)

    # Mask API keys
    if "api_key" in key and value:
        display_value = "***" + str(value)[-4:] if len(str(value)) > 4 else "***"
    elif value == "":
        display_value = "(not set)"
    else:
        display_value = str(value)

    console.print(f"[cyan]{key}[/cyan]: {display_value}")


@config_app.command("set")
def config_set(
    key: str = typer.Argument(..., help="Configuration key to set"),
    value: str = typer.Argument(..., help="New value"),
):
    """Set a single configuration value"""
    from ..config import set_config_value

    if set_config_value(key, value):
        console.print(f"[green]Set {escape(key)}[/green]")
    else:
        console.print(f"[red]Invalid key: {escape(key)}[/red]")
        raise typer.Exit(1)


@config_app.command("reset")
def config_reset(
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
):
    """Reset configuration to defaults"""
    from ..config import get_config_path, reset_config

    config_path = get_config_path()

    if not config_path.exists():
        console.print("[yellow]No config file to reset.[/yellow]")
        return

    if not yes:
        confirm = typer.confirm("Reset configuration to defaults?")
        if not confirm:
            console.print("[dim]Cancelled.[/dim]")
            return

    reset_config()
    console.print("[green]Configuration reset to defaults.[/green]")


@config_app.command("path")
def config_path():
    """Show the configuration file path"""
    from ..config import get_config_path

    path = get_config_path()
    exists = path.exists()
    status = "[green]exists[/green]" if exists else "[dim]not created yet[/dim]"
    console.print(f"{path} ({status})")


# =============================================================================
# MCP commands
# =============================================================================


@mcp_app.callback(invoke_without_command=True)
def mcp_callback(ctx: typer.Context):
    """MCP server management commands"""
    if ctx.invoked_subcommand is None:
        mcp_list()


@mcp_app.command("list")
def mcp_list():
    """List configured MCP servers"""
    _mcp_list_servers()


@mcp_app.command("config")
def mcp_config(
    name: str | None = typer.Argument(None, help="Server name (omit to show all)"),
):
    """Show detailed configuration for MCP servers

    \b
    Examples:
      evosci mcp config             # Show all servers in detail
      evosci mcp config filesystem  # Show one server
    """
    status = _show_mcp_config(name or "", show_blank_line=False)
    if status == "empty":
        console.print(
            "[dim]Add one with:[/dim] EvoSci mcp add <name> <transport> <command-or-url> [args...]"
        )
        return
    if status == "missing":
        raise typer.Exit(1)


@mcp_app.command("add")
def mcp_add(
    name: Annotated[str, typer.Argument(help="Server name")],
    target: Annotated[str, typer.Argument(help="Command (stdio) or URL (http/sse)")],
    args: Annotated[
        list[str] | None, typer.Argument(help="Extra args for stdio command")
    ] = None,
    transport: Annotated[
        str | None,
        typer.Option("--transport", "-T", help="Transport type (default: auto-detect)"),
    ] = None,
    tools: Annotated[
        str | None,
        typer.Option(
            "--tools",
            "-t",
            help="Comma-separated tool allowlist (supports wildcards: *_exa, read_*)",
        ),
    ] = None,
    expose_to: Annotated[
        str | None,
        typer.Option("--expose-to", "-e", help="Comma-separated target agents"),
    ] = None,
    header: Annotated[
        list[str] | None,
        typer.Option("--header", "-H", help="HTTP header as Key:Value (repeatable)"),
    ] = None,
    env: Annotated[
        list[str] | None,
        typer.Option("--env", help="Env var as KEY=VALUE for stdio (repeatable)"),
    ] = None,
    env_ref: Annotated[
        list[str] | None,
        typer.Option(
            "--env-ref", help="Env var name as ${NAME} runtime ref (repeatable)"
        ),
    ] = None,
):
    """Add an MCP server to user config

    \b
    Transport is auto-detected: URLs default to http, commands default to stdio.

    \b
    Examples:
      evosci mcp add sequential-thinking npx -- -y @modelcontextprotocol/server-sequential-thinking
      evosci mcp add docs-langchain https://docs.langchain.com/mcp
      evosci mcp add my-sse https://example.com/sse --transport sse -e research-agent
      evosci mcp add brave-search npx --env-ref BRAVE_API_KEY -- -y @modelcontextprotocol/server-brave-search
    """
    from ..mcp import build_mcp_add_kwargs

    # Merge env and env_ref into a single dict
    env_dict: dict[str, str] = {}
    for e in env or []:
        if "=" in e:
            k, v = e.split("=", 1)
            env_dict[k.strip()] = v.strip()
    for ref in env_ref or []:
        env_dict[ref] = "${" + ref + "}"

    kwargs = build_mcp_add_kwargs(
        name=name,
        target=target,
        extra_args=list(args) if args else None,
        transport=transport,
        tools=[t.strip() for t in tools.split(",") if t.strip()] if tools else None,
        expose_to=[a.strip() for a in expose_to.split(",") if a.strip()]
        if expose_to
        else None,
        headers={
            k.strip(): v.strip()
            for h in (header or [])
            for k, v in [h.split(":", 1)]
            if ":" in h
        }
        or None,
        env=env_dict or None,
    )

    if not _mcp_add_server_from_kwargs(kwargs, show_reload_hint=False):
        raise typer.Exit(1)


@mcp_app.command("edit")
def mcp_edit(
    name: Annotated[str, typer.Argument(help="Server name to edit")],
    transport: Annotated[
        str | None, typer.Option("--transport", help="New transport type")
    ] = None,
    command: Annotated[
        str | None, typer.Option("--command", help="New command (stdio)")
    ] = None,
    url: Annotated[
        str | None, typer.Option("--url", help="New URL (http/sse/websocket)")
    ] = None,
    tools: Annotated[
        str | None,
        typer.Option(
            "--tools",
            "-t",
            help="Comma-separated tool allowlist, supports wildcards ('none' to clear)",
        ),
    ] = None,
    expose_to: Annotated[
        str | None,
        typer.Option(
            "--expose-to",
            "-e",
            help="Comma-separated target agents ('none' to clear)",
        ),
    ] = None,
    header: Annotated[
        list[str] | None,
        typer.Option("--header", "-H", help="HTTP header as Key:Value (repeatable)"),
    ] = None,
    env: Annotated[
        list[str] | None,
        typer.Option("--env", help="Env var as KEY=VALUE for stdio (repeatable)"),
    ] = None,
):
    """Edit an existing MCP server in user config

    \b
    Examples:
      evosci mcp edit filesystem --expose-to main,code-agent
      evosci mcp edit filesystem -t read_file,write_file
      evosci mcp edit my-api --url http://new-host:9090/mcp
      evosci mcp edit my-api --tools none
    """
    from ..mcp import build_mcp_edit_fields

    fields = build_mcp_edit_fields(
        transport=transport,
        command=command,
        url=url,
        tools=tools,
        expose_to=expose_to,
        headers=header,
        env=env,
    )

    if not _mcp_edit_server_fields(name, fields, show_reload_hint=False):
        raise typer.Exit(1)


@mcp_app.command("remove")
def mcp_remove(
    name: str = typer.Argument(..., help="Server name to remove"),
):
    """Remove an MCP server from user config"""
    if not _mcp_remove_server(name, show_reload_hint=False):
        raise typer.Exit(1)


@mcp_app.command("install")
def mcp_install(
    source: Annotated[
        str | None, typer.Argument(help="Server name or tag filter")
    ] = None,
):
    """Browse and install MCP servers from the registry and marketplace

    \b
    Examples:
      evosci mcp install                       # Interactive browser
      evosci mcp install search                # Filter by 'search' tag
      evosci mcp install sequential-thinking   # Install by name
    """
    from .mcp_install_cmd import _cmd_install_mcp

    _cmd_install_mcp(source or "")


# =============================================================================
# Main callback (default behavior)
# =============================================================================


def _version_callback(value: bool):
    if value:
        typer.echo(f"EvoScientist {_pkg_version('EvoScientist')}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def _main_callback(
    ctx: typer.Context,
    version: bool | None = typer.Option(
        None,
        "-V",
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
    mode: str | None = typer.Option(
        None,
        "-m",
        "--mode",
        help="Workspace mode: 'daemon' (persistent, default) or 'run' (isolated per-session)",
    ),
    name: str | None = typer.Option(
        None,
        "-n",
        "--name",
        help="Name for this run (used as directory name instead of timestamp; requires --mode run)",
    ),
    prompt: str | None = typer.Option(
        None, "-p", "--prompt", help="Query to execute (single-shot mode)"
    ),
    thread_id: str | None = typer.Option(
        None, "--thread-id", help="Thread ID for conversation persistence"
    ),
    workdir: str | None = typer.Option(
        None, "--workdir", help="Override workspace directory for this session"
    ),
    use_cwd: bool = typer.Option(
        False, "--use-cwd", help="Use current working directory as workspace"
    ),
    no_thinking: bool = typer.Option(
        False, "--no-thinking", help="Disable thinking display"
    ),
    auto_approve: bool = typer.Option(
        False,
        "--auto-approve",
        help="Auto-approve all tool executions without prompting",
    ),
    ask_user: bool = typer.Option(
        False,
        "--ask-user",
        help="Enable agent to ask clarifying questions about your research preferences",
    ),
    auth_mode: str | None = typer.Option(
        None,
        "--auth-mode",
        help="Auth mode for Anthropic/OpenAI: api_key (default) or oauth (ccproxy).",
    ),
    ui: str | None = typer.Option(
        None,
        "--ui",
        help="UI backend: tui (default) or cli.",
    ),
):
    """EvoScientist Agent - AI-powered research & code execution CLI"""
    # If a subcommand was invoked, don't run the default behavior
    if ctx.invoked_subcommand is not None:
        return

    # Load and apply configuration
    from ..config import apply_config_to_env, get_effective_config

    # Build CLI overrides dict
    cli_overrides = {}
    if mode:
        cli_overrides["default_mode"] = mode
    if workdir:
        cli_overrides["default_workdir"] = workdir
    if no_thinking:
        cli_overrides["show_thinking"] = False
    if ui:
        cli_overrides["ui_backend"] = ui
    if auto_approve:
        cli_overrides["auto_approve"] = True
    if ask_user:
        cli_overrides["enable_ask_user"] = True
    if auth_mode:
        if auth_mode not in ("api_key", "oauth"):
            raise typer.BadParameter("--auth-mode must be 'api_key' or 'oauth'")
        cli_overrides["anthropic_auth_mode"] = auth_mode
        cli_overrides["openai_auth_mode"] = auth_mode

    config = get_effective_config(cli_overrides)
    apply_config_to_env(config)

    # Auto-start ccproxy if any provider uses OAuth mode
    _ccproxy_proc = None
    if config.anthropic_auth_mode == "oauth" or config.openai_auth_mode == "oauth":
        try:
            from ..ccproxy_manager import maybe_start_ccproxy, stop_ccproxy

            _ccproxy_proc = maybe_start_ccproxy(config)
            if _ccproxy_proc:
                import atexit

                atexit.register(stop_ccproxy, _ccproxy_proc)
        except RuntimeError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from exc

    show_thinking = config.show_thinking if not no_thinking else False
    effective_channel_thinking = config.channel_send_thinking and (not no_thinking)

    # Validate mutually exclusive options
    if workdir and use_cwd:
        raise typer.BadParameter("Use either --workdir or --use-cwd, not both.")

    if mode and (workdir or use_cwd):
        raise typer.BadParameter(
            "--mode cannot be combined with --workdir or --use-cwd"
        )

    if mode and mode not in ("run", "daemon"):
        raise typer.BadParameter("--mode must be 'run' or 'daemon'")
    if ui and ui.lower() not in ("cli", "tui"):
        raise typer.BadParameter("--ui must be 'tui' or 'cli'")

    # --name only makes sense in run mode
    if name and not (
        mode == "run"
        or (not mode and not workdir and not use_cwd and config.default_mode == "run")
    ):
        raise typer.BadParameter("--name can only be used with --mode run")

    # Sanitize run name: allow alphanumeric, hyphens, underscores
    if name:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise typer.BadParameter(
                "--name may only contain letters, digits, hyphens, and underscores"
            )

    # Resolve effective mode from config (CLI mode already applied via overrides)
    effective_mode: str | None = (
        None  # None means explicit --workdir/--use-cwd was used
    )

    # Resolve workspace directory for this session
    # Priority: --workdir > --mode (explicit) > default_workdir > default_mode > cwd
    # --use-cwd is kept for backward compat but is now the default behavior
    if use_cwd:
        workspace_dir = os.getcwd()
        set_workspace_root(workspace_dir)
        workspace_fixed = True
    elif workdir:
        workspace_dir = os.path.abspath(os.path.expanduser(workdir))
        os.makedirs(workspace_dir, exist_ok=True)
        set_workspace_root(workspace_dir)
        workspace_fixed = True
    elif mode:
        # Explicit --mode overrides default_workdir
        effective_mode = mode
        workspace_root = config.default_workdir or os.getcwd()
        workspace_root = os.path.abspath(os.path.expanduser(workspace_root))
        set_workspace_root(workspace_root)
        if effective_mode == "run":
            runs_dir = Path(workspace_root, "runs")
            session_id = (
                _deduplicate_run_name(name, runs_dir)
                if name
                else datetime.now().strftime("%Y%m%d_%H%M%S")
            )
            workspace_dir = os.path.join(runs_dir, session_id)
            os.makedirs(workspace_dir, exist_ok=True)
            workspace_fixed = False
        else:  # daemon
            workspace_dir = workspace_root
            workspace_fixed = True
    elif config.default_workdir:
        # Use configured default workdir with configured mode
        workspace_root = os.path.abspath(os.path.expanduser(config.default_workdir))
        set_workspace_root(workspace_root)
        effective_mode = config.default_mode
        if effective_mode == "run":
            runs_dir = Path(workspace_root, "runs")
            session_id = (
                _deduplicate_run_name(name, runs_dir)
                if name
                else datetime.now().strftime("%Y%m%d_%H%M%S")
            )
            workspace_dir = os.path.join(runs_dir, session_id)
            os.makedirs(workspace_dir, exist_ok=True)
            workspace_fixed = False
        else:  # daemon
            workspace_dir = workspace_root
            workspace_fixed = True
    else:
        effective_mode = config.default_mode
        workspace_root = os.getcwd()
        set_workspace_root(workspace_root)
        if effective_mode == "run":
            workspace_dir = _create_session_workspace(name)
            workspace_fixed = False
        else:  # daemon mode (default) — use current directory
            workspace_dir = workspace_root
            workspace_fixed = True

    # Ensure memory and skills subdirs exist in workspace
    ensure_dirs()

    # Snapshot skills into run directory for per-run isolation
    if effective_mode == "run" and workspace_dir:
        snapshot_skills_for_run(workspace_dir)
        setup_run_log_file(workspace_dir, debug=False, run_name=name)

    if prompt:
        # Single-shot mode: wrap in persistent checkpointer
        import asyncio

        from ..sessions import generate_thread_id, get_checkpointer

        async def _single_shot():
            async with get_checkpointer(workspace_dir if effective_mode == "run" else None) as checkpointer:
                console.print("[dim]Loading agent...[/dim]")
                agent = _load_agent(
                    workspace_dir=workspace_dir,
                    checkpointer=checkpointer,
                    config=config,
                )
                tid = thread_id or generate_thread_id()
                cmd_run(
                    agent,
                    prompt,
                    thread_id=tid,
                    show_thinking=show_thinking,
                    workspace_dir=workspace_dir,
                    model=config.model,
                    ui_backend=config.ui_backend,
                )

        import nest_asyncio  # type: ignore[import-untyped]

        nest_asyncio.apply()
        _run_failed = False
        try:
            asyncio.get_event_loop().run_until_complete(_single_shot())
        except Exception:
            _run_failed = True
            raise
        finally:
            if effective_mode == "run":
                teardown_run_log_file(workspace_dir=workspace_dir, failed=_run_failed)
    else:
        # Interactive mode (default) — checkpointer managed inside cmd_interactive
        _run_failed = False
        try:
            cmd_interactive(
                show_thinking=show_thinking,
                channel_send_thinking=effective_channel_thinking,
                workspace_dir=workspace_dir,
                workspace_fixed=workspace_fixed,
                mode=effective_mode,
                model=config.model,
                provider=config.provider,
                run_name=name,
                thread_id=thread_id,
                ui_backend=config.ui_backend,
                config=config,
            )
        except Exception:
            _run_failed = True
            raise
        finally:
            if effective_mode == "run":
                teardown_run_log_file(workspace_dir=workspace_dir, failed=_run_failed)


def _configure_logging(debug: bool = False):
    """Configure logging with warning symbols for better visibility."""
    from rich.logging import RichHandler

    log_level = logging.DEBUG if debug else logging.WARNING

    class DimWarningHandler(RichHandler):
        """Custom handler that renders warnings in dim style."""

        def emit(self, record: logging.LogRecord) -> None:
            if record.levelno == logging.WARNING:
                # Use Rich console to print dim warning
                msg = record.getMessage()
                console.print(
                    f"[dim yellow]\u26a0\ufe0f  Warning:[/dim yellow] [dim]{escape(msg)}[/dim]"
                )
            else:
                super().emit(record)

    # Configure root logger to use our handler for WARNING and above
    handler = DimWarningHandler(
        console=console, show_time=debug, show_path=debug, show_level=debug
    )
    handler.setLevel(log_level)

    # Apply to root logger (catches all loggers including deepagents)
    root_logger = logging.getLogger()
    # Remove existing handlers to avoid duplicate output
    for h in root_logger.handlers[:]:
        root_logger.removeHandler(h)
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level)

    # Suppress noisy schema warnings from langchain_google_genai
    # (e.g. "Key '$schema' is not supported in schema, ignoring")
    logging.getLogger("langchain_google_genai._function_utils").setLevel(logging.ERROR)
