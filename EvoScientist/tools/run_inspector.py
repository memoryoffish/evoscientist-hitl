"""Run inspector tools for the supervisor agent.

Provides read-only visibility into ongoing EvoScientist runs:
  - list_runs()             — list all runs sorted by recency
  - get_run_status()        — infer current Phase from artifact files
  - read_run_artifact()     — read a specific artifact file
  - inject_research_note()  — write a supervisor note the main agent will see
  - get_run_log_tail()      — tail the run's log file
"""

import json
import os
from datetime import datetime, UTC
from pathlib import Path
from typing import Any

from langchain_core.tools import tool

from ..paths import RUNS_DIR as _RUNS_DIR


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _runs_dir() -> Path:
    return Path(_RUNS_DIR)


def _run_dir(run_name: str) -> Path:
    return _runs_dir() / run_name


def _format_size(n_bytes: int) -> str:
    if n_bytes < 1024:
        return f"{n_bytes}B"
    if n_bytes < 1024 ** 2:
        return f"{n_bytes / 1024:.1f}KB"
    return f"{n_bytes / 1024 ** 2:.1f}MB"


def _rel_time(mtime: float) -> str:
    delta = int(datetime.now(UTC).timestamp() - mtime)
    if delta < 60:
        return "just now"
    if delta < 3600:
        return f"{delta // 60}m ago"
    if delta < 86400:
        return f"{delta // 3600}h ago"
    return f"{delta // 86400}d ago"


_PHASE_SIGNALS = [
    ("Phase 5", ["translation", "translated"]),
    ("Phase 4.5", ["explainer", "plain", "summary-plain"]),
    ("Phase 4", ["summary.md", "report.md"]),
    ("Phase 3.5", ["expert-panel-review"]),
    ("Phase 3", ["critic-", "crystalliz"]),
    ("Phase 2.5", ["questioner", "questions"]),
    ("Phase 2", ["iteration", "research-iter"]),
    ("Phase 1", ["papers", "search", "arxiv"]),
]


def _infer_phase(artifact_files: list[str]) -> str:
    names = " ".join(f.lower() for f in artifact_files)
    for phase, signals in _PHASE_SIGNALS:
        if any(s in names for s in signals):
            return phase
    return "Phase 0 (starting)"


def _pid_alive(pid: int | None) -> bool:
    """Return True if *pid* is a live process on this machine."""
    if pid is None:
        return False
    try:
        os.kill(pid, 0)  # signal 0 = probe only; raises OSError if dead
        return True
    except (OSError, PermissionError):
        return False


def _read_run_status_json(run_dir: Path) -> dict:
    """Read .run-status.json if present; returns {} otherwise.

    If status is "running" but the recorded PID is no longer alive, the status
    is rewritten as "crashed" and the updated dict is returned.
    """
    status_path = run_dir / ".run-status.json"
    if not status_path.exists():
        return {}
    try:
        data = json.loads(status_path.read_text(encoding="utf-8"))
    except Exception:
        return {}

    if data.get("status") == "running" and not _pid_alive(data.get("pid")):
        data["status"] = "crashed"
        data["ended_at"] = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        try:
            status_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    return data


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


def _compute_last_activity(run_dir: Path) -> float:
    """Return the newest mtime across all live-activity signals.

    Signals (take max):
      - phase_updated_at in .run-status.json (if parseable)
      - Newest file mtime under artifacts/
      - log.txt mtime

    This gives a robust "is this run actually doing something" heartbeat that
    doesn't rely on the agent remembering to call report_phase periodically.
    """
    candidates: list[float] = []

    status_p = run_dir / ".run-status.json"
    if status_p.exists():
        try:
            data = json.loads(status_p.read_text(encoding="utf-8"))
            ts_str = data.get("phase_updated_at") or data.get("last_heartbeat") or data.get("started_at")
            if ts_str:
                ts = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
                candidates.append(ts.timestamp())
        except Exception:
            pass
        try:
            candidates.append(status_p.stat().st_mtime)
        except OSError:
            pass

    artifacts_dir = run_dir / "artifacts"
    if artifacts_dir.exists():
        for root, _, files in os.walk(artifacts_dir):
            for f in files:
                try:
                    candidates.append((Path(root) / f).stat().st_mtime)
                except OSError:
                    continue

    log_p = run_dir / "log.txt"
    if log_p.exists():
        try:
            candidates.append(log_p.stat().st_mtime)
        except OSError:
            pass

    return max(candidates) if candidates else run_dir.stat().st_mtime


_STUCK_THRESHOLD_SECONDS = int(os.environ.get("EVOSCIENTIST_STUCK_THRESHOLD", "900"))  # 15 min default


@tool
def list_runs(limit: int = 20) -> list[dict[str, Any]]:
    """List all EvoScientist runs, most-recently-modified first.

    Returns a list of dicts with keys:
      run_name, last_modified, age, artifact_count, phase, has_supervisor_note,
      run_status, started_at, ended_at, last_activity_age_s, stuck

    A run is flagged `stuck: True` when status='running' but last_activity_age_s
    exceeds EVOSCIENTIST_STUCK_THRESHOLD (default 900s / 15min). This covers the
    case where the agent hasn't produced an artifact or log line recently — a
    much stronger signal than phase_updated_at alone (which only bumps on
    phase transitions).
    """
    runs_dir = _runs_dir()
    if not runs_dir.exists():
        return []

    entries = []
    now_ts = datetime.now(UTC).timestamp()
    for child in runs_dir.iterdir():
        if not child.is_dir():
            continue
        artifacts_dir = child / "artifacts"
        artifact_files: list[str] = []
        if artifacts_dir.exists():
            for root, _, files in os.walk(artifacts_dir):
                artifact_files.extend(files)
        mtime = child.stat().st_mtime
        has_note = (child / "supervisor-note.md").exists()
        run_status = _read_run_status_json(child)

        # V141: compute effective last-activity + stuck flag
        last_activity_ts = _compute_last_activity(child)
        activity_age_s = int(now_ts - last_activity_ts)
        status_val = run_status.get("status", "unknown")
        stuck = status_val == "running" and activity_age_s > _STUCK_THRESHOLD_SECONDS

        # V142: count pending urgent notes (in supervisor-note.md, newer than seen_at)
        urgent_pending = 0
        urgent_highest = ""
        if has_note:
            try:
                note_text = (child / "supervisor-note.md").read_text(
                    encoding="utf-8", errors="replace"
                )
                seen_at = run_status.get("supervisor_note_seen_at", 0.0)
                unseen = _extract_new_notes(note_text, seen_at)
                if "[URGENCY: CRITICAL]" in unseen:
                    urgent_highest = "critical"
                    urgent_pending = unseen.count("[URGENCY: CRITICAL]")
                elif "[URGENCY: HIGH]" in unseen:
                    urgent_highest = "high"
                    urgent_pending = unseen.count("[URGENCY: HIGH]")
            except Exception:
                pass

        entries.append({
            "run_name": child.name,
            "last_modified": datetime.fromtimestamp(mtime, UTC).isoformat(),
            "age": _rel_time(mtime),
            "artifact_count": len(artifact_files),
            "phase": run_status.get("current_phase") or _infer_phase(artifact_files),
            "has_supervisor_note": has_note,
            "run_status": status_val,
            "started_at": run_status.get("started_at", ""),
            "ended_at": run_status.get("ended_at", ""),
            "last_activity_age_s": activity_age_s,
            "stuck": stuck,
            "urgent_pending": urgent_pending,
            "urgent_highest": urgent_highest,
        })

    entries.sort(key=lambda e: e["last_modified"], reverse=True)
    return entries[:limit]


@tool
def get_run_status(run_name: str) -> dict[str, Any]:
    """Get detailed status of a specific run.

    Returns current phase, list of artifact files with sizes and ages,
    supervisor note content (if any), and log file tail (last 20 lines).
    """
    run_dir = _run_dir(run_name)
    if not run_dir.exists():
        return {"error": f"Run '{run_name}' not found"}

    artifacts_dir = run_dir / "artifacts"
    artifact_files = []
    if artifacts_dir.exists():
        for root, _, files in os.walk(artifacts_dir):
            rel_root = Path(root).relative_to(artifacts_dir)
            for f in sorted(files):
                fpath = Path(root) / f
                stat = fpath.stat()
                artifact_files.append({
                    "path": str(rel_root / f),
                    "size": _format_size(stat.st_size),
                    "age": _rel_time(stat.st_mtime),
                })

    run_status_json = _read_run_status_json(run_dir)
    # Use agent-reported phase if available (more accurate than artifact inference)
    explicit_phase = run_status_json.get("current_phase", "")
    phase = explicit_phase or _infer_phase([a["path"] for a in artifact_files])

    supervisor_note = ""
    note_path = run_dir / "supervisor-note.md"
    if note_path.exists():
        supervisor_note = note_path.read_text(encoding="utf-8")

    log_tail = ""
    # V8: primary log is run_dir/log.txt; fall back to legacy locations
    log_candidates = [
        run_dir / "log.txt",
        run_dir / "run.log",
        run_dir.parent / f"{run_name}-log.txt",
        run_dir.parent / f"{run_name}.log",
    ]
    for log_path in log_candidates:
        if log_path.exists():
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            log_tail = "\n".join(lines[-20:])
            break

    return {
        "run_name": run_name,
        "run_status": run_status_json.get("status", "unknown"),
        "started_at": run_status_json.get("started_at", ""),
        "ended_at": run_status_json.get("ended_at", ""),
        "pid": run_status_json.get("pid"),
        "phase": phase,
        "artifact_files": artifact_files,
        "supervisor_note": supervisor_note,
        "log_tail": log_tail,
    }


@tool
def read_run_artifact(run_name: str, filename: str) -> str:
    """Read the content of a specific artifact file from a run.

    filename can be a relative path like 'kv-routing-test/summary.md'.
    Returns the file content as a string (truncated to 8000 chars if very large).
    """
    run_dir = _run_dir(run_name)
    if not run_dir.exists():
        return f"Error: Run '{run_name}' not found"

    artifacts_dir = run_dir / "artifacts"
    candidate = artifacts_dir / filename
    if not candidate.exists():
        # Try without artifacts prefix
        candidate = run_dir / filename
    if not candidate.exists():
        # Search for filename inside artifacts_dir
        matches = list(artifacts_dir.rglob(Path(filename).name)) if artifacts_dir.exists() else []
        if not matches:
            return f"Error: File '{filename}' not found in run '{run_name}'"
        candidate = matches[0]

    content = candidate.read_text(encoding="utf-8", errors="replace")
    if len(content) > 8000:
        return content[:8000] + f"\n\n[... truncated at 8000 chars, total {len(content)} chars ...]"
    return content


_VALID_URGENCY = {"normal", "high", "critical"}


@tool
def inject_research_note(run_name: str, note: str, urgency: str = "normal") -> str:
    """Write a supervisor note to a running research session.

    The note is saved to {run_dir}/supervisor-note.md and surfaced to the main
    agent via `report_phase` on its next phase boundary (see V139). Successive
    calls APPEND to the note file with a timestamp header.

    Args:
        run_name: Name of the run to inject into (e.g. 'kv-routing-v2')
        note: The guidance to inject (e.g. 'Focus on layer-adaptive methods only')
        urgency: One of:
            - "normal" (default) — routine guidance, surfaced next phase
            - "high" — marked [URGENCY: HIGH], agent told to prioritize
            - "critical" — marked [URGENCY: CRITICAL], re-surfaced even if
              previously seen, agent told to halt current work and address
    """
    if urgency not in _VALID_URGENCY:
        return f"Error: urgency must be one of {sorted(_VALID_URGENCY)}, got {urgency!r}"

    run_dir = _run_dir(run_name)
    if not run_dir.exists():
        return f"Error: Run '{run_name}' not found"

    note_path = run_dir / "supervisor-note.md"
    # Seconds precision — minute-only timestamps collide with sub-second
    # supervisor_note_seen_at watermarks and cause notes to be dropped.
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    urgency_tag = "" if urgency == "normal" else f" [URGENCY: {urgency.upper()}]"
    header = f"\n\n---\n## Supervisor Note — {ts}{urgency_tag}\n\n"
    with open(note_path, "a", encoding="utf-8") as f:
        if not note_path.exists() or note_path.stat().st_size == 0:
            f.write(f"# Supervisor Notes for run: {run_name}\n")
        f.write(header + note.strip() + "\n")

    # For critical urgency, clear the seen_at watermark so report_phase
    # re-surfaces the note even if the agent already saw earlier content.
    if urgency == "critical":
        status_path = run_dir / ".run-status.json"
        if status_path.exists():
            try:
                data = json.loads(status_path.read_text(encoding="utf-8"))
                data["supervisor_note_seen_at"] = 0.0
                status_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            except Exception:
                pass

    msg = f"Note injected to {note_path}"
    if urgency == "normal":
        msg += ". Agent will see it on next phase boundary."
    elif urgency == "high":
        msg += ". Marked HIGH urgency — agent told to prioritize on next phase boundary."
    else:  # critical
        msg += ". Marked CRITICAL — watermark cleared so it will re-surface; agent told to halt current work."
    return msg


@tool
def get_run_log_tail(run_name: str, lines: int = 50) -> str:
    """Get the last N lines of a run's log file.

    Looks for log files in the runs parent directory (e.g. runs/{run_name}-log.txt)
    and inside the run directory. Returns a message if no log file is found.
    """
    run_dir = _run_dir(run_name)
    if not run_dir.exists():
        return f"Error: Run '{run_name}' not found"

    candidates = [
        run_dir / "log.txt",  # V8: primary location written by setup_run_log_file()
        run_dir / "run.log",
        run_dir.parent / f"{run_name}-log.txt",
        run_dir.parent / f"{run_name}.log",
    ]
    for log_path in candidates:
        if log_path.exists():
            content = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            tail = content[-lines:] if len(content) > lines else content
            return f"Log: {log_path}\n---\n" + "\n".join(tail)

    return f"No log file found for run '{run_name}'. Checked: {[str(c) for c in candidates]}"


@tool
def report_phase(phase: str) -> str:
    """Report the current research Phase to the run status tracker.

    Call this at the start of each Phase so that the supervisor can see
    real-time progress without having to infer Phase from artifact filenames.

    **Also returns any new supervisor-note.md content** appended since the last
    phase transition. When the supervisor injects a note via `inject_research_note`,
    this is how the main agent surfaces that guidance on its next phase boundary
    — no longer dependent on ambient workspace context reloads.

    Args:
        phase: Phase label, e.g. "Phase 1", "Phase 2", "Phase 3.5", "Phase 4",
               "Phase 4.5", "Phase 5", or any free-form string.

    This writes ``phase`` into the active workspace's ``.run-status.json``
    under the key ``current_phase``.  The active workspace is determined by
    ``paths._active_workspace`` (set when the agent is created).
    """
    try:
        from ..paths import _active_workspace

        status_path = _active_workspace / ".run-status.json"
        if status_path.exists():
            data = json.loads(status_path.read_text(encoding="utf-8"))
        else:
            data = {}
        now_str = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        now_ts = datetime.now(UTC).timestamp()
        data["current_phase"] = phase
        data["phase_updated_at"] = now_str
        data["last_heartbeat"] = now_str  # V141: updated on every phase boundary
        # Accumulate timeline log for duration analysis
        log: list = data.get("phase_log", [])
        log.append({"phase": phase, "started_at": now_str})
        data["phase_log"] = log

        # ── V139: surface new supervisor notes since last phase boundary ──
        note_surfaced = ""
        note_path = _active_workspace / "supervisor-note.md"
        if note_path.exists():
            note_mtime = note_path.stat().st_mtime
            last_seen = data.get("supervisor_note_seen_at", 0.0)
            if note_mtime > last_seen:
                raw = note_path.read_text(encoding="utf-8", errors="replace")
                # Extract only the sections newer than last_seen, i.e. the
                # `## Supervisor Note — …` entries the agent hasn't seen.
                # Simple strategy: if agent never saw it, surface the full file;
                # otherwise surface everything after the last "seen" marker.
                new_section = _extract_new_notes(raw, last_seen)
                if new_section.strip():
                    note_surfaced = new_section.strip()
                data["supervisor_note_seen_at"] = now_ts

        status_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

        msg = f"Phase reported: {phase}"
        if note_surfaced:
            # Detect the highest-urgency marker in the surfaced block
            has_critical = "[URGENCY: CRITICAL]" in note_surfaced
            has_high = "[URGENCY: HIGH]" in note_surfaced
            if has_critical:
                banner_top = "🚨 🚨 🚨  CRITICAL SUPERVISOR NOTES — STOP AND READ  🚨 🚨 🚨"
                trailer = (
                    "CRITICAL-urgency notes OVERRIDE the current phase plan. "
                    "Before proceeding with any tool call, revise your approach to address "
                    "the supervisor's concerns. If the guidance conflicts with current work, "
                    "the supervisor's instruction wins."
                )
            elif has_high:
                banner_top = "⚠ ⚠ ⚠  HIGH-URGENCY SUPERVISOR NOTES  ⚠ ⚠ ⚠"
                trailer = (
                    "HIGH-urgency notes mean the supervisor has identified a correction that "
                    "should be applied before the current phase continues. Adjust your plan "
                    "accordingly and acknowledge in your reasoning."
                )
            else:
                banner_top = "── ⚠ NEW SUPERVISOR NOTES (read carefully before continuing) ──"
                trailer = (
                    "These notes were injected by a human supervisor while this run was active. "
                    "Incorporate the guidance into the current phase — do not treat it as optional."
                )
            msg += (
                f"\n\n{banner_top}\n"
                f"{note_surfaced}\n"
                "── end of supervisor notes ──\n"
                "\n"
                f"{trailer}"
            )
        return msg
    except Exception as exc:
        return f"Warning: could not write phase ({exc})"


def _extract_new_notes(raw: str, last_seen_ts: float) -> str:
    """Return supervisor-note.md sections newer than *last_seen_ts*.

    Sections are delimited by `## Supervisor Note — YYYY-MM-DD HH:MM UTC`
    headers. Preamble (e.g. the top-level `# notes` header, portfolio context)
    is excluded — only structured note sections are returned.
    """
    import re as _re

    sections = _re.split(r"(?m)^(?=## Supervisor Note)", raw)
    kept: list[str] = []
    # Support both "YYYY-MM-DD HH:MM UTC" (legacy) and "YYYY-MM-DD HH:MM:SS UTC"
    _ts_pattern = _re.compile(
        r"## Supervisor Note\s*[—-]\s*(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}(?::\d{2})?)\s*UTC",
    )
    for sec in sections:
        m = _ts_pattern.search(sec)
        if not m:
            continue  # skip preamble / non-note sections
        try:
            tstr = m.group(2)
            fmt = "%Y-%m-%d %H:%M:%S" if tstr.count(":") == 2 else "%Y-%m-%d %H:%M"
            dt = datetime.strptime(f"{m.group(1)} {tstr}", fmt).replace(tzinfo=UTC)
            if last_seen_ts <= 0 or dt.timestamp() > last_seen_ts:
                kept.append(sec.strip())
        except Exception:
            kept.append(sec.strip())
    return "\n\n".join(kept)
