"""Agent loading and workspace helpers."""

import os
import shutil
from datetime import datetime
from pathlib import Path

from ..paths import new_run_dir


def _shorten_path(path: str) -> str:
    """Shorten absolute path to relative path from current directory."""
    if not path:
        return path
    try:
        cwd = os.getcwd()
        if path.startswith(cwd):
            rel = path[len(cwd) :].lstrip(os.sep)
            return (
                os.path.join(os.path.basename(cwd), rel)
                if rel
                else os.path.basename(cwd)
            )
        return path
    except Exception:
        return path


def _deduplicate_run_name(name: str, runs_dir: Path | None = None) -> str:
    """Return *name* if available, otherwise *name_1*, *name_2*, etc."""
    if runs_dir is None:
        from ..paths import RUNS_DIR

        runs_dir = RUNS_DIR
    if not (runs_dir / name).exists():
        return name
    i = 1
    while (runs_dir / f"{name}_{i}").exists():
        i += 1
    return f"{name}_{i}"


def _create_session_workspace(name: str | None = None) -> str:
    """Create a per-session workspace directory and return its path.

    Args:
        name: Optional human-friendly run name.  Duplicates are resolved
              by appending ``_1``, ``_2``, etc.  Falls back to a timestamp
              if *name* is None.
    """
    if name:
        from ..paths import RUNS_DIR

        session_id = _deduplicate_run_name(name, RUNS_DIR)
    else:
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    workspace_dir = str(new_run_dir(session_id))
    os.makedirs(workspace_dir, exist_ok=True)
    return workspace_dir


def snapshot_skills_for_run(workspace_dir: str) -> str | None:
    """Snapshot the current USER_SKILLS_DIR into {workspace_dir}/.skills/ and
    redirect USER_SKILLS_DIR to the snapshot for the lifetime of this process.

    Returns the snapshot path, or None if the skills directory is empty/absent.
    Skills that come bundled with EvoScientist (the read-only /skills/ backend)
    are NOT snapshotted — only the user's mutable skills are.
    """
    from ..paths import USER_SKILLS_DIR, set_user_skills_dir

    src = Path(USER_SKILLS_DIR)
    if not src.exists():
        return None
    entries = list(src.iterdir())
    if not entries:
        return None

    dst = Path(workspace_dir) / ".skills"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(str(src), str(dst))
    set_user_skills_dir(dst)
    return str(dst)


def _load_agent(workspace_dir: str | None = None, checkpointer=None, config=None):
    """Load the CLI agent with optional persistent checkpointer.

    Args:
        workspace_dir: Optional per-session workspace directory.
        checkpointer: Optional LangGraph checkpointer (e.g. ``AsyncSqliteSaver``).
            Falls back to ``InMemorySaver`` when ``None``.
        config: Optional pre-loaded ``EvoScientistConfig``.  Forwarded to
            ``create_cli_agent`` to avoid double config loading.
    """
    from ..EvoScientist import create_cli_agent

    return create_cli_agent(
        workspace_dir=workspace_dir, checkpointer=checkpointer, config=config
    )
