# EvoScientist Framework Improvements — V1-V60 Retrospective

**Period:** 2026-04-17 ~ 2026-04-18  
**Status:** Active (V134, loop continues)

This document summarizes all local improvements made on top of the upstream EvoScientist framework.
See `CHANGELOG.md` for the full change log.

---

## Why These Changes

The user identified two systemic problems:

1. **Missing real-time interaction model** — No way to communicate with a running research pipeline, inject guidance mid-run, or monitor progress without waiting for it to finish.

2. **Insufficient isolation** — Multiple concurrent runs could share SQLite databases, skill files, and state, leading to silent corruption.

---

## Changes by Theme

### Theme 1: Run Isolation

Each run now lives in a fully isolated `runs/<name>/` directory with no shared state.

| Version | Change |
|---------|--------|
| V1 | `sessions.db` per run (`runs/X/session.db`) instead of global `~/.config/evoscientist/sessions.db` |
| V6 | Skill snapshot at run start (`runs/X/.skills/`) — concurrent runs can't corrupt each other's skills |
| V8 | Auto log file (`runs/X/log.txt`) — Rich console tee'd via `_TeeStream`, ANSI stripped |
| V9 | Run lifecycle status (`runs/X/.run-status.json`) with `status/pid/started_at/ended_at` |
| V10 | PID liveness check — if PID dead but status=running → auto-rewrite to `crashed` |

**Result:** A complete, hermetic run directory. Two runs running simultaneously share nothing.

### Theme 2: Human-in-the-Loop (HITL) Supervision

A human can now monitor and guide a running pipeline from a second terminal window.

| Version | Change |
|---------|--------|
| V2 | Expert panel independence — 4 experts run in separate subagent contexts (no anchoring bias) |
| V3 | `supervisor-agent` + 5 tools: `list_runs`, `get_run_status`, `read_run_artifact`, `inject_research_note`, `get_run_log_tail` |
| V4 | Supervisor note protocol — agent reads `supervisor-note.md` at each Phase transition, treats as high-priority guidance |
| V5 | `evoscientist supervise` CLI — list all runs, watch one run, inject guidance, auto-stop on terminal state |
| V12 | `report_phase(phase)` tool — agent reports current Phase in real time to `.run-status.json` |
| V22 | `evoscientist status` — top-level quick dashboard, shows latest run status without needing subcommands |
| `evoscientist status` (V85 upgrade) | V85 | Shows Grade (A+ to F, color-coded) for completed runs with expert panel data |

**Workflow:**
```bash
# Terminal 1: start long run
uv run python -m EvoScientist -m run -n my-run --auto-approve --ui cli -p "$(cat prompt.txt)"

# Terminal 2: monitor + guide
evoscientist status                          # quick snapshot
evoscientist supervise my-run --watch        # live 10s refresh
evoscientist supervise my-run --inject "Focus on quantization methods only"
```

### Theme 3: Run Management CLI

A full suite of commands to manage the `runs/` directory.

| Command | Version | Function |
|---------|---------|----------|
| `runs list` | V7 | Table with Status/Phase/Age/Size |
| `runs delete` | V7 | Delete a single run |
| `runs cleanup` | V7 | Delete runs older than N days |
| `runs report` | V11 | Aggregate summaries → `RESULTS.md` |
| `runs report` (V75 upgrade) | V75 | Portfolio Analytics header: expert panel totals, critic avg, top topics by run count — RESULTS.md is now a full portfolio snapshot |
| `runs diff` | V13 | Compare two runs (metadata + artifact diff + summary diff) |
| `runs diff` (V73 upgrade) | V73 | New Quality Metrics table: Expert Panel PASS/REVISE/REJECT + Critic avg with Δ column (green/red); answers "which run is better?" without separate stats invocations |
| `runs open` | V19 | Open run directory in system file manager |
| `runs check` | V23-V24 | Pipeline completeness checklist per phase |
| `runs timeline` | V28-V29 | Phase start times + durations (V28: phase_log; V29: mtime fallback for old runs) |

### Theme 4: Analytics

Extract insight from completed runs without re-running them.

| Command | Version | Function |
|---------|---------|----------|
| `runs stats` | V17 | Expert panel verdict statistics (PASS/REVISE/REJECT, B%/D% concern rates) |
| `runs stats <run>` (V81 upgrade) | V81 | Crystallizer kill rate: counts ✅/❌ markers in crystallized-methods.md, green if ≥30% target met |
| `runs stats --all` | V17 | Cross-run table |
| `runs critic` | V18 | Critic score evolution across Phase 3 iterations |
| `runs check <run>` | V23 | Per-phase deliverable checklist (16 checks across Phases 1-5) |
| `runs check --all` | V24→V27 | V24: wide 18-col matrix; V27: compact 3-col missing-items format |
| `runs timeline <run>` | V28-V29 | Phase duration timeline, retroactive mtime inference for pre-V28 runs |
| `runs log` | V77 | View/search run log.txt with tail/grep/phase filters; syntax highlighting for Phase transitions, verdicts, errors |
| `runs timeline --all` | V31 | Cross-run phase duration averages (Avg/Min/Max/Runs) with ⚠ bottleneck marker |
| `runs stats` — Critic# | V33 | Critic round count column in cross-run table; single-run critic file list |
| `runs critic` — formats | V35 | 5 score formats parsed; ASCII sparkline ▁▂▃▄▅▆▇█ after score trend |
| `runs stats --all` — Totals | V36 | Aggregate row: total methods, PASS/REVISE/REJECT counts, avg critic rounds |
| `runs similar` | V38 | Cross-run TF-IDF method deduplication; handles V3+ and early Idea N formats |
| `runs search` | V40 | Full-text regex search across all run artifacts, keyword highlighting, context lines |
| `runs search --type` | V42 | 10 predefined artifact type filters (critic, expert, summary, methods, …) |
| `runs export` | V44 | JSON export of run metadata + analytics (expert panel, critic scores, artifact list) |
| `runs export` (V87 upgrade) | V87 | New fields: crystallizer {survived/killed/kill_rate_pct/target_met} + grade {letter/composite_score/pass_rate_pct/critic_avg/artifact_pct} |
| `runs similar` — Format C | V46 | Lite Mode crystallized-methods support; 31 methods / 5 runs (was 18/3) |
| `runs topics` | V48 | Group runs by research area (9 keyword patterns), per-topic PASS stats |
| `runs leaderboard` | V50 | Composite quality score (critic avg + PASS×3 − REJECT×0.5 + artifact bonus); --sort/--top options |
| `runs leaderboard` (V83 upgrade) | V83 | Grade column (A+ to F, color-coded); `_score_to_grade` extracted as module-level helper |
| `runs method-patterns` | V52 | Classify methods by ML approach type (11 categories); critic-round survival rates + ASCII bar |
| `runs suggest` | V54 | Research portfolio gap recommendations: underexplored topics, rare method categories, cross-run gaps |
| `runs dashboard` | V56 | Single-screen overview: mini leaderboard + topic distribution + method survival + next-run suggestion |
| `runs suggest --generate-prompt` | V59 | Generates ready-to-paste run prompt from portfolio gap analysis; includes suggested run name + launch command |
| `runs suggest --generate-prompt` (V71 upgrade) | V71 | Launch workflow now shows 3-step pipeline: save prompt → `runs prep-note <name>` → launch; V59+V63+V67 portfolio chain surfaced as one copy-paste block |
| `runs suggest --generate-prompt` (V131 upgrade) | V131 | Launch workflow updated to use `runs new` (V123) + adds `runs reflect` post-run step; complete 3-command lifecycle: new → launch → reflect |
| `runs new` | V123 | One-command run setup: mkdir + runs prep-note + launch hint; fails if run exists; replaces 3-step workflow with 1 command |
| `runs dashboard --watch` | V61 | Dual-mode dashboard: CLI one-shot output OR Rich Live full-screen auto-refresh (`--interval`, default 30s) |
| `runs prep-note` | V63 | Pre-inject portfolio context supervisor note before run start; agent sees explored topics, tried methods, research gaps |
| `runs prep-note` (V67 upgrade) | V67 | Now includes specific method names (up to 30) explicitly off-limits; upgrades dedup from category-level to method-name-level |
| `runs prep-note` (V79 upgrade) | V79 | New "Quality Feedback" section: best/worst historical run with PASS%+critic avg, success-pattern threshold; closes analytics→agent feedback loop |
| `runs grade` | V69 | Letter grade (A+ to F) for completed runs: 40% panel PASS rate + 30% critic avg + 20% artifacts + 10% re-review compliance |
| `runs funnel` | V91 | Idea lifecycle funnel: ASCII bar chart from Phase 2.5 sketches → kills by stage → final PASS; shows V89 Prior Art pre-filter rate |
| `runs funnel --all` | V99 | Cross-run aggregate funnel table: all runs + TOTAL row; portfolio-level survival rate and kill stage breakdown |
| `runs trend` | V101 | Chronological quality trend table: Grade / PASS% / Critic / Kill% / Surv% per run oldest→newest; Kill%≥30% highlighted green |
| `runs suggest` (V103 upgrade) | V103 | New "Pipeline Health" section: aggregates `_collect_funnel` across all runs; flags low crystallizer kill rate, zero PA drops, Phase 3 entry >8, missing killed-ideas.md — prescribes specific V89/V93/V95 fixes |

**Key finding from analytics:** 5/5 historical runs with REVISE expert panel verdicts never executed the mandatory re-review step (Phase 3.5 compliance violation). Cross-run: 30 methods, 20% PASS, avg 3.0 critic rounds; Phase 3 Critic is the pipeline bottleneck (avg 23m, max 54m).

### Theme 5: Pipeline Quality

Improvements to the research pipeline's output quality and compliance.

| Version | Change |
|---------|--------|
| V9-V12 | Expert panel re-review compliance tracking (via `runs stats`) |
| V20 | `Re-Review` compliance column in `runs stats --all` table |
| V21 | SKILL.md Phase 3.5 step 5 — ASCII warning box + checklist to prevent re-review skipping |
| V21 | `prompts.py` — inline RE-REVIEW MANDATORY reminder at Phase 3.5 |
| V28 | `report_phase()` accumulates `phase_log` array for per-phase duration analysis |
| V58 | Phase 3 optimization: Fast-PASS (iter1 ≥ 8 → skip), dig_deeper cap (≤3 items), convergence kill (delta<0.3), pre-triage (≤8 ideas before iter1) |
| V65 | Phase 4 gate: explicit GATE box at Phase 4 entry in SKILL.md — agent must check for unresolved REVISE before proceeding; root-cause fix for 5/5 re-review violation |
| V89 | Phase 2.5 Prior Art Vicinity check (MANDATORY): each Q3 method sketch runs 2 arXiv searches before finalizing; DROP if full duplicate found; target ≥30% pre-Phase-3 kill rate |
| V93 | Complete kill audit trail: pre-triage cuts + Prior Art Vicinity drops now logged to killed-ideas.md (new sections); `runs funnel` Phase 3 entry count now accurate |
| V95 | Phase 3 entry GATE box (same pattern as V65 Phase 4 gate): count Phase 2.5 ideas → subtract PA drops → cut to ≤8 before iteration 1; completes V58 pre-triage enforcement |
| V97 | prompts.py: sync V89 Prior Art Vicinity check + V95 Phase 3 GATE to main orchestrator prompt — dual-layer enforcement (prompts.py + SKILL.md) |
| V99 | `killed-ideas.md` promoted to mandatory in `runs check`; `runs funnel --all` cross-run aggregate table with TOTAL row |
| V101 | `_collect_funnel()` extracted to module level (shared by `runs funnel` + `runs trend`); `runs trend` new command — quality trend table chronological per run |
| V103 | `runs suggest` Pipeline Health section: cross-run funnel diagnostics → actionable V89/V93/V95 fix recommendations; closes analytics→action loop |
| V105 | `runs check` + `status`: optional content-level checks for killed-ideas.md sections `§PA-drops` (## Prior Art Vicinity Drops) and `§pre-triage` (## Pre-Triage Kills) — per-run diagnosis complementing portfolio-level Pipeline Health |
| V107 | SKILL.md + prompts.py: Prior Art Vicinity check expanded 2→3 searches; 3rd query = semantic alias/synonym of the mechanism; false-negative mitigation: check method sections, not just titles |
| V109 | SKILL.md + prompts.py: REVISE cap — same idea REVISE'd ≥2 consecutive iterations with no score increase → auto-kill (zombie idea prevention); saves ~1 full iteration per zombie |
| `runs brief` | V111 | Quick one-screen run summary: PASS%/Critic/Kill%/Final-PASS stats + top 5 surviving methods + summary-plain.md excerpt; defaults to most recent run |
| `runs funnel` (V113 upgrade) | V113 | Health warnings at funnel bottom: ⚠ if sketches <10 (V85 target 15-20), ⚠ if Phase 3 entry >8 (V95 GATE), Tip if no PA drops (V89 check); per-run immediate diagnostics |
| `runs compare` | V115 | Side-by-side metrics comparison: Grade/PASS%/Critic/funnel counts/Kill%/Surv% for two runs; completes matrix with runs diff + runs trend + runs funnel --all |
| `runs reflect` | V117 | Post-run reflection: extracts kill patterns + surviving methods → appends lesson block to memory/ideation-memory.md; closes pre-inject→execute→post-reflect learn loop |
| `runs prep-note` (V119 upgrade) | V119 | Now reads memory/ideation-memory.md and injects most recent 3 lesson blocks into supervisor-note.md; closes learn loop consumption side — lessons from runs reflect feed back into next run's agent context |
| Phase 2.5 portfolio saturation constraint | V121 | SKILL.md + prompts.py: questioner must read supervisor-note.md "Method Categories Already Tried" — paradigms with ≥5 portfolio methods capped at 2 new sketches; budget redirected to underexplored paradigms |
| Crystallizer kill logging | V133 | SKILL.md + prompts.py: crystallizer must log CHARACTERIZATION/REPLICATION kills to killed-ideas.md `## Crystallizer Kills (Phase 3)` (table format); fixes _collect_funnel undercount of crystallizer stage |
| `runs check` REVISE guidance | V125 | Single-run check appends compliance block when re-review missing: extracts REVISE'd method names + target file path; eliminates gap between "✗ mandatory" and "what to do" |
| `runs check --all` "Reflected?" | V127 | 4th column shows whether each completed run has been processed by `runs reflect` (entry in ideation-memory.md); Tip message when unreflected runs detected |
| `runs promote` | V129 | Curate surviving methods into methods-library.md: list methods from crystallized-methods.md (with PASS detection) or promote a specific method to cross-run library |

### Theme 6: UX Polish (V26-V36)

Smaller improvements to the human-in-the-loop experience.

| Version | Change |
|---------|--------|
| V26 | `evoscientist status` shows pipeline check summary (mandatory fails inline) |
| V27 | `runs check --all` redesigned from wide matrix → compact 3-col missing-items format |
| V28 | `runs timeline` command — phase log + duration table |
| V29 | `runs timeline` retroactive mtime inference for pre-V28 runs; `status` shows phase elapsed time |
| V31 | `runs timeline --all` — cross-run phase benchmarks, ⚠ bottleneck marker (Phase 3 Critic avg 23m) |
| V33 | `runs timeline --all` slowest phase highlighted; `runs stats` Critic# column added |
| V34 | `_parse_expert_panel` Format 3 — handles `### FINAL VERDICT:` + non-standard verdict vocab |
| V35 | `_parse_critic_review` Formats 3-5 — Verdict Score, JSON overall, summary table; sparkline |
| V36 | `runs stats --all` cross-run totals row (total methods, PASS/REVISE/REJECT, avg critic rounds) |

### Theme 7: Documentation

| Version | Change |
|---------|--------|
| V14 | End-to-end integration validation of V8-V13 features |
| V15 | `docs/new/usage-guide.md` Sections 10-11: supervisor/monitoring commands |
| V16 | Fixed `--watch` help text; initial `CHANGELOG.md` |
| V22 | `CHANGELOG.md` updated to V22; `evoscientist status` added |
| V25 | `loop/RETROSPECTIVE.md` — V1-V24 full retrospective |
| V30 | `RETROSPECTIVE.md` updated to V30 |
| V32 | `CHANGELOG.md` updated to V31 (9 missing entries added) |
| V37 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V36 |
| V39 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V38; `runs --help` lists all 10 commands |
| V41 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V40; `runs --help` lists `search` |
| V43 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V42 |
| V45 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V44 |
| V47 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V46 |
| V49 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V48 |
| V51 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V50 |
| V53 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V52 |
| V55 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V54 |
| V57 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V56 |
| V60 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V59 |
| V62 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V61 |
| V64 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V63 |
| V66 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V65 |
| V68 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V67 |
| V70 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V69 |
| V72 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V71 |
| V74 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V73 |
| V76 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V75 |
| V78 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V77 |
| V80 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V79 |
| V82 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V81 |
| V84 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V83 |
| V86 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V85 |
| V88 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V87 |
| V90 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V89 |
| V92 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V91 |
| V94 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V93 |
| V96 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V95 |
| V98 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V97 |
| V100 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V99 |
| V102 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V101 |
| V104 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V103 |
| V106 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V105 |
| V108 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V107 |
| V110 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V109 |
| V112 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V111 |
| V114 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V113 |
| V116 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V115 |
| V118 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V117 |
| V120 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V119 |
| V122 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V121 |
| V124 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V123 |
| V126 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V125 |
| V128 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V127 |
| V130 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V129 |
| V132 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V131 |
| V134 | `CHANGELOG.md` and `RETROSPECTIVE.md` updated to V133 |

---

## Complete Run Directory Structure (V1-V12)

```
runs/<name>/
├── artifacts/              ← research output
│   └── <topic>/
│       ├── landscape.md
│       ├── deep-analysis.md
│       ├── gap-map.md
│       ├── questions.md
│       ├── crystallized-methods.md
│       ├── critic-reviews/critic-N.md
│       ├── iterations/iteration-N.md
│       ├── killed-ideas.md
│       ├── expert-panel-review.md
│       ├── expert-panel-review-revised.md  ← mandatory if any REVISE
│       ├── summary.md
│       ├── report.md
│       ├── summary-plain.md               ← ⭐ Phase 4.5
│       └── zh/
│           ├── summary.zh.md
│           └── summary-plain.zh.md
├── session.db              ← LangGraph checkpoint (V1)
├── .skills/                ← frozen skills snapshot (V6)
├── .run-status.json        ← {status, pid, started_at, current_phase, ended_at} (V9+V12)
├── log.txt                 ← full console output, ANSI-stripped (V8)
└── supervisor-note.md      ← human injection target (V4)
```

---

## Useful Commands Reference

```bash
# Start a run
uv run python -m EvoScientist -m run -n <name> --auto-approve --ui cli -p "..."

# Monitor
evoscientist status                          # latest run quick view
evoscientist supervise <run>                 # detailed status
evoscientist supervise <run> --watch         # live refresh
evoscientist supervise <run> --inject "..."  # inject guidance

# Manage runs
evoscientist runs list
evoscientist runs check <run>               # completeness checklist
evoscientist runs check --all               # compact missing-items table
evoscientist runs timeline <run>            # phase duration timeline
evoscientist runs stats --all               # expert panel stats
evoscientist runs critic <run>              # critic score evolution
evoscientist runs diff <a> <b>              # compare two runs
evoscientist runs report                    # aggregate → RESULTS.md
evoscientist runs open <run>                # open in Finder
evoscientist runs leaderboard               # quality-ranked cross-run table
evoscientist runs leaderboard --sort pass   # sort by PASS count
```

---

## Remaining Gaps

1. **Re-review compliance** — SKILL.md V21 strengthens enforcement, but only verifiable by running a new run
2. **Cross-run idea deduplication** — V38 `runs similar` implemented TF-IDF (3 runs parseable); `runs search` (V40) can find related ideas across all 32 runs by keyword
3. **Phase timeline accuracy** — V29/V31 mtime inference is approximate; exact per-phase data requires a new run with V28's `phase_log` instrumentation
4. **Expert panel re-review rate** — 5/5 historical runs non-compliant; V21 enforcement only applies to future runs
