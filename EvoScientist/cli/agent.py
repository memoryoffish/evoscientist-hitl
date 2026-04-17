"""Agent loading and workspace helpers."""

import json
import logging
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import IO

from ..paths import new_run_dir

# ---------------------------------------------------------------------------
# Run log file support
# ---------------------------------------------------------------------------

_LOG_FILE_HANDLE: "IO[str] | None" = None  # kept open for duration of run


class _TeeStream:
    """Write to both the original stream and a log file, stripping ANSI for the file."""

    _ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\x1b\].*?\x07|\r")

    def __init__(self, original, log_file):
        self._orig = original
        self._log = log_file

    def write(self, data: str) -> int:
        self._orig.write(data)
        clean = self._ANSI_RE.sub("", data)
        if clean:
            self._log.write(clean)
            self._log.flush()
        return len(data)

    def flush(self):
        self._orig.flush()
        try:
            self._log.flush()
        except Exception:
            pass

    def fileno(self):
        return self._orig.fileno()

    def isatty(self):
        return False

    def __getattr__(self, name: str):
        return getattr(self._orig, name)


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


def setup_run_log_file(workspace_dir: str, debug: bool = False, run_name: str | None = None) -> Path:
    """Create and activate a run-scoped log file at ``{workspace_dir}/log.txt``.

    Strategy:
    - Patches the shared Rich ``console._file`` with a ``_TeeStream`` so all
      Rich-rendered output (agent stream, tool calls, phase banners) goes to the
      log file as plain text.
    - Also adds a ``FileHandler`` to the root Python logger to capture framework
      messages from LangGraph / LangChain.
    - Writes a "Run Started" header; ``teardown_run_log_file()`` writes the footer.
    """
    global _LOG_FILE_HANDLE

    log_path = Path(workspace_dir) / "log.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    _LOG_FILE_HANDLE = open(log_path, "w", encoding="utf-8", buffering=1)  # noqa: WPS515
    _LOG_FILE_HANDLE.write(
        f"=== EvoScientist Run Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===\n"
        f"Workspace: {workspace_dir}\n\n"
    )
    _LOG_FILE_HANDLE.flush()

    # Write initial status: running
    write_run_status(workspace_dir, "running", run_name=run_name or Path(workspace_dir).name)

    # Patch the shared Rich console so all console.print() calls tee to the log.
    # Rich stores its output target in self._file and calls self._file.write() at
    # render time — replacing it is safe and affects all subsequent writes.
    try:
        from ..stream.display import console as _rich_console

        # Use the `file` property (not `_file`) to get the resolved stream; when
        # `_file` is None Rich falls back to sys.stdout via the property getter.
        _rich_console._file = _TeeStream(_rich_console.file, _LOG_FILE_HANDLE)
    except Exception:
        pass  # non-fatal: logging FileHandler still captures framework output

    # Capture Python logger output (LangGraph / LangChain framework events)
    fh = logging.FileHandler(str(log_path), mode="a", encoding="utf-8")
    fh.setLevel(logging.DEBUG if debug else logging.INFO)
    fh.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )
    )
    logging.getLogger().addHandler(fh)

    return log_path


def teardown_run_log_file(workspace_dir: str | None = None, failed: bool = False) -> None:
    """Write footer, update run status, restore Rich console, and close the log handle."""
    global _LOG_FILE_HANDLE
    if _LOG_FILE_HANDLE is None:
        return
    try:
        # Restore the Rich console to its original output stream
        from ..stream.display import console as _rich_console

        if isinstance(getattr(_rich_console, "_file", None), _TeeStream):
            _rich_console._file = _rich_console._file._orig

        status = "failed" if failed else "completed"
        _LOG_FILE_HANDLE.write(
            f"\n=== EvoScientist Run {status.capitalize()}: "
            f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===\n"
        )
        _LOG_FILE_HANDLE.flush()
        _LOG_FILE_HANDLE.close()

        if workspace_dir:
            write_run_status(workspace_dir, status)
    except Exception:
        pass
    finally:
        _LOG_FILE_HANDLE = None


def write_run_status(workspace_dir: str, status: str, **extra) -> None:
    """Write ``{workspace_dir}/.run-status.json`` with lifecycle metadata.

    Called at run start (``status="running"``), completion (``"completed"``),
    and failure (``"failed"``). The supervisor reads this to show accurate state.
    """
    path = Path(workspace_dir) / ".run-status.json"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data: dict = {"status": status, **extra}
    if status == "running":
        data.setdefault("started_at", now)
        data["pid"] = os.getpid()
    else:
        data["ended_at"] = now

    try:
        # Preserve existing fields (e.g. started_at when writing completed)
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            existing.update(data)
            data = existing
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass  # non-fatal; status file is best-effort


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
