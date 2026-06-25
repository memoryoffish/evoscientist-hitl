"""`evoscientist runs dispatch-pilots` — hand off a run's method pilots to paperclip.

For each crystallized method in a finished run, file its ``pilot_experiment`` as a
paperclip Issue assigned to a runner agent (one-way dispatch). paperclip then runs
the real GPU experiment under budgets/approvals/audit (see integrations/paperclip.py).

Dry-run (default) writes ``paperclip-dispatch.md`` with the exact dispatches — so you
can review them before paperclip is up; ``--live`` actually files the Issues.
"""

from __future__ import annotations

from typing import Annotated

import typer
from rich.console import Console

from ._app import runs_app

console = Console()


@runs_app.command("dispatch-pilots")
def runs_dispatch_pilots(
    run_name: Annotated[str, typer.Argument(help="Run name whose method pilots to dispatch")],
    workdir: Annotated[str | None, typer.Option("--workdir", "-w", help="Workspace root override")] = None,
    live: Annotated[bool, typer.Option("--live", help="Actually file Issues (default: dry-run preview)")] = False,
    api_url: Annotated[str | None, typer.Option("--api-url", help="paperclip base URL (else $PAPERCLIP_API_URL)")] = None,
    model: Annotated[str | None, typer.Option("--model", help="runner model (else $PAPERCLIP_RUNNER_MODEL)")] = None,
    budget_cents: Annotated[int | None, typer.Option("--budget-cents", help="runner monthly budget (cents)")] = None,
):
    """Dispatch the run's crystallized method pilots to paperclip for real experiments.

    \b
    Examples:
      evoscientist runs dispatch-pilots vlm-memory-longvideo-v2          # dry-run preview
      evoscientist runs dispatch-pilots vlm-memory-longvideo-v2 --live   # file Issues
      PAPERCLIP_API_URL=http://gpu-box:3100 evoscientist runs dispatch-pilots <run> --live
    """
    from .commands import _get_runs_dir
    from .finalize import _find_artifact, _topic_dir
    from ..integrations.paperclip import PaperclipConfig, PaperclipError, dispatch_run

    run_dir = _get_runs_dir(workdir) / run_name
    if not run_dir.exists():
        console.print(f"[red]Run not found: {run_name}[/red]")
        raise typer.Exit(1)

    topic_dir = _topic_dir(run_dir)
    if topic_dir is None:
        console.print(f"[red]No artifacts/<topic> directory in {run_dir}[/red]")
        raise typer.Exit(1)

    methods_md = _find_artifact(
        topic_dir,
        "crystallized-methods.md",
        "crystallized-methods-v3.md",
        "crystallized-methods-v2.md",
        "summary.md",
    )
    if methods_md is None:
        console.print(f"[red]No crystallized-methods.md / summary.md under {topic_dir}[/red]")
        raise typer.Exit(1)

    cfg = PaperclipConfig.from_env(
        api_url=(api_url.rstrip("/") if api_url else None),
        runner_model=model,
        runner_budget_cents=budget_cents,
    )
    out = topic_dir / "paperclip-dispatch.md"

    console.print(f"\n[bold]Dispatch pilots[/bold] {run_name}  [dim]({methods_md.name})[/dim]")
    try:
        manifest = dispatch_run(methods_md, cfg, dry_run=not live, out_manifest=out)
    except PaperclipError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)

    mode = "[green]LIVE[/green]" if live else "[yellow]DRY-RUN[/yellow]"
    console.print(f"{mode}: {manifest['count']} pilot dispatch(es) → [cyan]{out}[/cyan]")
    if live:
        for d in manifest["dispatches"]:
            console.print(f"  • {d['method']}  → issue [bold]{d.get('issue_id')}[/bold]")
        console.print(f"  [dim]monitor: evoscientist runs ... (or GET {cfg.api_url}/api/issues/<id>)[/dim]")
    else:
        console.print(
            f"  [dim]paperclip not called. Review {out.name}; then --live once paperclip is up "
            f"at {cfg.api_url} (npx -y paperclipai run).[/dim]"
        )
