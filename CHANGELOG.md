# EvoScientist Local Changelog

Changes made on top of the upstream EvoScientist framework.

---

## V13 — `evoscientist runs diff` (2026-04-18)

Compare two research runs: metadata table, artifact file diff, and unified summary text diff.

```bash
evoscientist runs diff kv-cache-v1 kv-cache-v2
```

## V12 — Real-time Phase Tracking (2026-04-18)

New `report_phase(phase)` tool. Agent calls it at each Phase boundary → supervisor sees actual Phase, not artifact-inferred estimate. Written to `.run-status.json["current_phase"]`.

## V11 — `evoscientist runs report` (2026-04-18)

Cross-run summary aggregation → `RESULTS.md`. Collects `summary-plain.*.md` / `summary.md` from all completed runs.

```bash
evoscientist runs report
```

## V10 — PID Liveness Check (2026-04-18)

If a run's `.run-status.json` shows `"running"` but the recorded PID is dead, status is auto-rewritten as `"crashed"`. Uses `os.kill(pid, 0)` probe.

## V9 — Run Lifecycle Status (2026-04-18)

`.run-status.json` written at run start/end. Status ∈ `{running, completed, failed, crashed}`. `evoscientist runs list` shows **Status** column (green/cyan/red). `supervise --watch` auto-stops on terminal states.

## V8 — Auto Log File (2026-04-18)

`--mode run` now writes `runs/X/log.txt`. Patches Rich console `_file` with a `_TeeStream` that tees all output to the log file (ANSI stripped). Python logging `FileHandler` also added for framework messages.

## V7 — Run Management CLI (2026-04-18)

```bash
evoscientist runs list
evoscientist runs delete <name>
evoscientist runs cleanup --older-than N [--dry-run] [--yes]
```

## V6 — Skill Snapshot Isolation (2026-04-18)

At `--mode run` startup, `USER_SKILLS_DIR` is snapshotted to `runs/X/.skills/`. The in-process global is redirected to the snapshot. Concurrent runs can't interfere with each other's skills mid-run.

## V5 — `evoscientist supervise` CLI (2026-04-18)

New CLI command for human-on-the-loop supervision of running sessions.

```bash
evoscientist supervise                          # list all runs
evoscientist supervise kv-cache-v2             # status of one run
evoscientist supervise kv-cache-v2 --watch     # live 10s refresh
evoscientist supervise kv-cache-v2 --inject "..." # inject guidance
```

## V4 — Supervisor Note Protocol (2026-04-18)

Agent checks `{workspace}/supervisor-note.md` at every Phase transition. If present, announces it and treats as HIGH-PRIORITY guidance overriding the plan. `report_phase()` is called first.

## V3 — Supervisor Agent & Tools (2026-04-18)

New `supervisor-agent` subagent with 5 tools in `EvoScientist/tools/run_inspector.py`:

- `list_runs()` — all runs with status/phase/age
- `get_run_status(run_name)` — detailed status + log tail
- `read_run_artifact(run_name, filename)` — read artifact content
- `inject_research_note(run_name, note)` — write supervisor-note.md
- `get_run_log_tail(run_name)` — last N log lines
- `report_phase(phase)` — agent reports current phase

## V2 — Expert Panel Independence (2026-04-18)

Replaced single-context multi-role `expert-panel-agent` with 4 independent subagents (A, B, C, D) + 1 aggregator. Each expert reviews in isolation — no anchoring bias between experts.

```
expert-a-agent  → Systems Engineer
expert-b-agent  → Theory Reviewer  
expert-c-agent  → Clarity Reviewer
expert-d-agent  → Prior Art Assassin (has arxiv_search)
expert-panel-agent  → AGGREGATOR ONLY (no re-review)
```

## V1 — Per-Run Session DB Isolation (2026-04-18)

`--mode run` now creates `runs/X/session.db` instead of using the global `~/.config/evoscientist/sessions.db`. Concurrent runs no longer share a single SQLite file.
