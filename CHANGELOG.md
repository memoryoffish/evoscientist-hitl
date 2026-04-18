# EvoScientist Local Changelog

Changes made on top of the upstream EvoScientist framework.

---

## V134 — CHANGELOG/RETROSPECTIVE to V133 (2026-04-18)

CHANGELOG updated with V133-V134. RETROSPECTIVE updated to V134.

## V133 — crystallizer kill logging mandate (2026-04-18)

SKILL.md Phase 3 Loop Step 1 + prompts.py: added mandatory requirement to log
all crystallizer-killed ideas (CHARACTERIZATION/REPLICATION type) to
killed-ideas.md `## Crystallizer Kills (Phase 3)` section in table format
(idea name | original type | kill reason). Previously, crystallizer kills were
not explicitly logged, causing `_collect_funnel` to underestimate crystallizer
kills (relying on unreliable ❌ symbol detection in crystallized-methods.md).

## V132 — CHANGELOG/RETROSPECTIVE to V131 (2026-04-18)

CHANGELOG updated with V131-V132. RETROSPECTIVE updated to V132.

## V131 — `runs suggest --generate-prompt` workflow update (2026-04-18)

Updated `runs suggest --generate-prompt` launch workflow from 3 steps
(save prompt / runs prep-note / launch) to 2 steps + post-run:
(runs new / launch / runs reflect). Step 2 now uses `evoscientist runs new`
(V123) which combines directory creation + prep-note into one command. Added
`evoscientist runs reflect <name>` as a post-run step to complete the learn
loop lifecycle. The complete run lifecycle is now 3 commands: new → launch → reflect.

## V130 — CHANGELOG/RETROSPECTIVE to V129 (2026-04-18)

CHANGELOG updated with V129-V130. RETROSPECTIVE updated to V130.

## V129 — `runs promote`: curate methods into methods-library.md (2026-04-18)

New `runs promote <run-name> [method-num]` command. Without method-num: lists
all methods in the run's crystallized-methods.md with expert panel PASS status.
With method-num: extracts the full method section and appends it to
methods-library.md (workspace root), with run attribution and date. Completes
the method lifecycle: Phase 3.5 PASS → crystallized-methods.md (per-run) →
methods-library.md (cross-run curated portfolio). Parses 3 crystallized-methods
formats (METHOD N:, Idea N:, MN:).

## V128 — CHANGELOG/RETROSPECTIVE to V127 (2026-04-18)

CHANGELOG updated with V127-V128. RETROSPECTIVE updated to V128.

## V127 — `runs check --all`: "Reflected?" column (2026-04-18)

`runs check --all` output gains a 4th column "Reflected?" showing whether each
completed run has a corresponding entry in memory/ideation-memory.md (written by
`runs reflect`). Green ✓ = reflected, yellow – = complete but not yet reflected,
dim · = not yet complete. When unreflected completed runs are detected, a Tip
message is appended suggesting the runs reflect command. Makes the runs reflect
workflow discoverable from the most common diagnostic command.

## V126 — CHANGELOG/RETROSPECTIVE to V125 (2026-04-18)

CHANGELOG updated with V125-V126. RETROSPECTIVE updated to V126.

## V125 — `runs check` REVISE compliance guidance block (2026-04-18)

`runs check <run>` (single-run view) now appends a compliance block when
expert-panel-review.md has REVISE verdicts but expert-panel-review-revised.md
is missing. The block extracts REVISE'd method names (regex + fallback) and
shows the exact target file path. Closes the gap between "✗ mandatory check"
and "what to actually do" — eliminates need to manually search the review file.

## V124 — CHANGELOG/RETROSPECTIVE to V123 (2026-04-18)

CHANGELOG updated with V123-V124. RETROSPECTIVE updated to V124.

## V123 — `runs new`: one-command run setup (2026-04-18)

New `runs new <name>` command that combines mkdir + runs prep-note + launch hint
into a single command. Fails if the run already exists (with hint to use
`runs prep-note --force`). Internally calls `runs_prep_note()` directly, so it
benefits from all prep-note improvements (portfolio context, ideation-memory lessons
from V119). Prints a ready-to-paste launch command after setup.

## V122 — CHANGELOG/RETROSPECTIVE to V121 (2026-04-18)

CHANGELOG updated with V121-V122. RETROSPECTIVE updated to V122.

## V121 — questioner portfolio saturation constraint (2026-04-18)

SKILL.md Phase 2.5 Step 3 + prompts.py: added "Portfolio saturation constraint"
requiring questioner to read supervisor-note.md "Method Categories Already Tried"
before generating sketches. For any paradigm with ≥5 prior portfolio methods, cap
new sketches at 2 max and redirect budget to underexplored paradigms. Prevents
cross-run paradigm saturation where the questioner keeps generating quantization
variants when the portfolio already has 12 quantization methods.

## V120 — CHANGELOG/RETROSPECTIVE to V119 (2026-04-18)

CHANGELOG updated with V119-V120. RETROSPECTIVE updated to V120.

## V119 — runs prep-note: inject ideation-memory.md lessons (2026-04-18)

`runs prep-note` now reads `memory/ideation-memory.md` (populated by `runs reflect`)
and injects the most recent 3 lesson blocks into `supervisor-note.md` as a new
"Lessons from Past Runs" section. Console output now shows lesson block count.
If ideation-memory.md is absent, a tip is shown. Closes the learn loop consumption
side: lessons written by `runs reflect` are now automatically fed back into the
next run's agent context via supervisor-note.md.

## V118 — CHANGELOG/RETROSPECTIVE to V117 (2026-04-18)

CHANGELOG updated with V117-V118. RETROSPECTIVE updated to V118.

## V117 — runs reflect: post-run reflection + ideation-memory.md update (2026-04-18)

New `runs reflect [run-name] [--no-write-memory]` command. Reads killed-ideas.md
(kill counts by stage), crystallized-methods.md (surviving methods), and
expert-panel-review.md to produce a structured post-run reflection. With
--write-memory (default), appends a lesson block to memory/ideation-memory.md
(MEMORY_DIR from paths.py) — the file that planner-agent and code-agent claim
to read in subagent.yaml but was never automatically populated. Closes the
pre-injection→execution→post-reflection learning loop. Pure text parsing,
no LLM required.

## V116 — CHANGELOG/RETROSPECTIVE to V115 (2026-04-18)

CHANGELOG updated with V115-V116. RETROSPECTIVE updated to V116.

## V115 — runs compare: side-by-side metrics comparison of two runs (2026-04-18)

New `runs compare <run1> <run2>` command: structured side-by-side table showing
Grade / PASS% / Critic avg / Sketches / PA drops / Pre-triage / Cryst-K / Critic-K /
Phase 3 survivors / EP total / Final PASS / Kill% / Survival% for both runs.
Green highlights for PASS%≥40%, Critic≥7.0, Kill%≥30%, surv≥3, PASS≥1.
Uses existing helpers (_collect_funnel, _parse_expert_panel, _parse_critic_review,
_score_to_grade, _GRADE_COLORS). Completes the run comparison matrix:
runs diff (text) + runs compare (metrics) + runs trend (chronological) + runs funnel --all (portfolio).

## V114 — CHANGELOG/RETROSPECTIVE to V113 (2026-04-18)

CHANGELOG updated with V113-V114. RETROSPECTIVE updated to V114.

## V113 — runs funnel: health warnings for sketch count and Phase 3 entry cap (2026-04-18)

`runs funnel` single-run output: three new conditional warnings at the bottom.
⚠ (yellow) if sketches < 10 (below V85 target of 15-20, too few for ≥30% kill rate).
⚠ (yellow) if Phase 3 entry > 8 (V95 GATE may not have been applied).
Tip (dim) if PA drops = 0 and sketches > 5 (V89 Prior Art Vicinity check not recorded).
Upgrades `runs funnel` from pure data display to diagnostics tool. Complements
`runs suggest` Pipeline Health (portfolio-level) with per-run immediate warnings.

## V112 — CHANGELOG/RETROSPECTIVE to V111 (2026-04-18)

CHANGELOG updated with V111-V112. RETROSPECTIVE updated to V112.

## V111 — runs brief: quick one-screen run summary (2026-04-18)

New `runs brief [run-name] [--lines N]` command: shows PASS%/Critic/Sketches/Kill%/
Final-PASS stats, top 5 surviving method names from crystallized-methods.md, and
a configurable excerpt from summary-plain.md (or summary.md as fallback). Defaults
to most recent run. Kill%≥30% highlighted green. All data from existing helpers
(_collect_funnel, _parse_expert_panel, _parse_critic_review). Designed for quick
"do I need to intervene?" decision without opening any files.

## V110 — CHANGELOG/RETROSPECTIVE to V109 (2026-04-18)

CHANGELOG updated with V109-V110. RETROSPECTIVE updated to V110.

## V109 — REVISE cap: auto-kill zombie ideas after 2 stalled REVISE cycles (2026-04-18)

SKILL.md Phase 3 verdict handling: new REVISE cap — if the same idea receives REVISE
in ≥2 consecutive iterations with no score increase, it is auto-killed and logged to
killed-ideas.md `## Critic Kills` with note `[REVISE-capped]`. Prevents zombie ideas
from burning Phase 3 iteration budget indefinitely. prompts.py updated with same rule
for dual-layer enforcement. Each zombie idea killed early saves ~1 full iteration
(10-20 min) of Phase 3 time.

## V108 — CHANGELOG/RETROSPECTIVE to V107 (2026-04-18)

CHANGELOG updated with V107-V108. RETROSPECTIVE updated to V108.

## V107 — Prior Art Vicinity check: 3rd semantic alias search + false-negative mitigation (2026-04-18)

SKILL.md Phase 2.5 Step 4: expanded 2→3 arXiv searches per sketch — new 3rd query
targets semantic alias/synonym (the underlying idea, not the name you coined), with an
explicit note that arXiv paper titles often use different terminology. Added false-negative
mitigation: check method sections of top 3 results, not just titles; papers with different
names but identical mechanisms count as prior art. prompts.py updated to reflect 3-search
requirement and method-section checking.

## V106 — CHANGELOG/RETROSPECTIVE to V105 (2026-04-18)

CHANGELOG updated with V105-V106. RETROSPECTIVE updated to V106.

## V105 — killed-ideas.md content validation in runs check + status (2026-04-18)

`runs check` and `status` command: two new optional checks for killed-ideas.md content —
`§PA-drops` (verifies `## Prior Art Vicinity Drops` section exists, per V93 requirement)
and `§pre-triage` (verifies `## Pre-Triage Kills` section exists). Optional (not
mandatory-fail) so old runs from before V93 don't fail, but the warnings are visible in
per-run detailed output. Complements `runs suggest` Pipeline Health (portfolio-level
aggregate warnings) with per-run content-level diagnosis.

## V104 — CHANGELOG/RETROSPECTIVE to V103 (2026-04-18)

CHANGELOG updated with V103-V104. RETROSPECTIVE updated to V104.

## V103 — runs suggest: Pipeline Health section (2026-04-18)

`runs suggest` now includes a "Pipeline Health" section (Section 5) that aggregates
`_collect_funnel` data across all runs and flags: crystallizer kill rate <30% (V89
Prior Art check may be skipped), zero PA drops across all runs, Phase 3 entries >8
(V95 GATE not enforced), and runs missing killed-ideas.md (V93 audit trail required).
Closes the analytics→action loop: `runs trend`/`runs funnel --all` surface problems;
`runs suggest` now also prescribes pipeline process fixes alongside topic suggestions.

## V102 — CHANGELOG/RETROSPECTIVE to V101 (2026-04-18)

CHANGELOG updated with V101-V102. RETROSPECTIVE updated to V102.

## V101 — runs trend + _collect_funnel module-level extraction (2026-04-18)

`_collect_funnel()` extracted from nested scope inside `runs_funnel()` to module level
(alongside `_score_to_grade`), using the top-level `import re` instead of a local alias.
New `runs trend` command: chronological quality-trend table showing Grade / PASS% / Critic /
Kill% / Surv% per run (oldest → newest), with Kill% ≥30% highlighted green.

## V100 — CHANGELOG/RETROSPECTIVE to V99 (2026-04-18)

CHANGELOG updated with V99-V100. RETROSPECTIVE updated to V100.

## V99 — killed-ideas.md mandatory in runs check + runs funnel --all (2026-04-18)

`runs check`: `killed-ideas.md` promoted to mandatory (was optional — V93 made it the
complete kill audit trail). `runs funnel --all`: new cross-run aggregate table shows
all runs' sketches/PA-drops/pre-triage/crystallizer-kills/critic-kills/survivors/PASS and
a portfolio TOTAL row. `_collect_funnel()` extracted as shared helper.

## V98 — CHANGELOG/RETROSPECTIVE to V97 (2026-04-18)

CHANGELOG updated with V97-V98. RETROSPECTIVE updated to V98.

## V97 — prompts.py: sync V89 Prior Art check + V95 Phase 3 GATE to main prompt (2026-04-18)

prompts.py Phase 2.5 and Phase 3 descriptions now reference the V89 Prior Art Vicinity
check (⚠️ MANDATORY 2-arXiv-searches per sketch, ≥30% kill target, log to killed-ideas.md)
and V95 Phase 3 pre-triage GATE (cut to ≤8 before iteration 1). Creates dual enforcement:
prompts.py (seen by orchestrator before SKILL.md) + SKILL.md (detailed instructions).

## V96 — CHANGELOG/RETROSPECTIVE to V95 (2026-04-18)

CHANGELOG updated with V95-V96. RETROSPECTIVE updated to V96.

## V95 — Phase 3 entry GATE box: pre-triage enforcement (2026-04-18)

SKILL.md Phase 3 now starts with a prominent ASCII GATE box (same visual pattern as V65
Phase 4 gate) requiring orchestrator to count Phase 2.5 ideas, subtract Prior Art drops,
and cut to ≤8 before iteration 1. Logs pre-triage cuts to killed-ideas.md. Completes
the V58 pre-triage enforcement that was previously a buried text rule.

## V94 — CHANGELOG/RETROSPECTIVE to V93 (2026-04-18)

CHANGELOG updated with V93-V94. RETROSPECTIVE updated to V94.

## V93 — Complete kill audit trail: pre-triage + Prior Art drops in killed-ideas.md (2026-04-18)

SKILL.md: Pre-triage kills and Prior Art Vicinity drops now logged to killed-ideas.md
(new `## Prior Art Vicinity Drops (Phase 2.5)` and `## Pre-Triage Kills` sections).
`runs funnel` updated to parse both sections — Phase 3 entry count now accurate even
when pre-triage cuts from 30 sketches down to 8 before critic loop.

## V92 — CHANGELOG/RETROSPECTIVE to V91 (2026-04-18)

CHANGELOG updated with V91-V92. RETROSPECTIVE updated to V92.

## V91 — `runs funnel`: idea lifecycle funnel (2026-04-18)

New command `evoscientist runs funnel <run>` — ASCII bar chart of idea attrition from
Phase 2.5 sketches through expert panel final PASS. Pulls data from questions.md,
killed-ideas.md, crystallized-methods.md, and expert-panel-review.md. Shows Prior Art
pre-filter rate (V89) in green if ≥30% target met; for pre-V89 runs, notes that DROP
annotations require a new run.

## V90 — CHANGELOG/RETROSPECTIVE to V89 (2026-04-18)

CHANGELOG updated with V89-V90. RETROSPECTIVE updated to V90.

## V89 — Phase 2.5 Prior Art Vicinity check (MANDATORY) (2026-04-18)

SKILL.md Phase 2.5: new mandatory Step 4 — each Q3 method sketch must run 2 targeted
arXiv searches before finalizing. DROP sketch immediately if a full duplicate is found;
note `Novelty Delta:` if only partial overlap. Target: ≥30% pre-Phase-3 kill rate.
Eliminates obvious prior-art duplicates before entering the expensive Phase 3 loop.

## V88 — CHANGELOG/RETROSPECTIVE to V87 (2026-04-18)

CHANGELOG updated with V87-V88. RETROSPECTIVE updated to V88.

## V87 — `runs export` enriched with grade + crystallizer kill rate (2026-04-18)

`runs export` JSON now includes:
- `crystallizer`: {survived, killed, total, kill_rate_pct, target_met} from ✅/❌ markers in crystallized-methods.md
- `grade`: {letter, composite_score, pass_rate_pct, critic_avg, artifact_completeness_pct}

External tools and scripts no longer need to recompute these metrics from raw artifacts.

## V86 — CHANGELOG/RETROSPECTIVE to V85 (2026-04-18)

CHANGELOG updated with V85-V86. RETROSPECTIVE updated to V86.

## V85 — `evoscientist status` shows Grade for completed runs (2026-04-18)

`evoscientist status` now shows a Grade line (A+ to F, color-coded) for completed runs
with expert panel data: `Grade: B-  (PASS 3/6 = 50%, critic 6.0/10)`.
Eliminates need to run `runs grade` separately after checking status.

## V84 — CHANGELOG/RETROSPECTIVE to V83 (2026-04-18)

CHANGELOG updated with V83-V84. RETROSPECTIVE updated to V84.

## V83 — `runs leaderboard` Grade column + `_score_to_grade` extracted (2026-04-18)

`runs leaderboard` now shows a Grade column (A+ to F, color-coded) computed from
PASS rate + critic avg + artifact completeness. Eliminates need to run `runs grade --all`
separately to see letter grades. `_score_to_grade` extracted from `runs_grade` nested
function to module-level helper, shared by both commands.

## V82 — CHANGELOG/RETROSPECTIVE to V81 (2026-04-18)

CHANGELOG updated with V81-V82. RETROSPECTIVE updated to V82.

## V81 — `runs stats` crystallizer kill rate (2026-04-18)

`runs stats <run>` now shows crystallizer kill rate: counts ✅/🔄 (survived) and ❌ (killed)
markers in crystallized-methods.md and shows the kill rate vs the ≥30% target (green if met,
yellow if below). Verifies that the Phase 3 crystallizer enforcement is actually working.

## V80 — CHANGELOG/RETROSPECTIVE to V79 (2026-04-18)

CHANGELOG updated with V79-V80. RETROSPECTIVE updated to V80.

## V79 — `runs prep-note` quality feedback from historical grades (2026-04-18)

`runs prep-note` now injects a "Quality Feedback from Historical Runs" section into
supervisor-note.md:
- Best run: name, PASS%, critic avg
- Weakest run: name, PASS%, critic avg, re-review violation flag
- Pattern: avg critic score of PASS-rate-≥40% runs (sets the target threshold)

Closes the analytics→agent feedback loop: runs grade → prep-note → next run is guided
by what made previous runs succeed or fail.

## V78 — CHANGELOG/RETROSPECTIVE to V77 (2026-04-18)

CHANGELOG updated with V77-V78. RETROSPECTIVE updated to V78.

## V77 — `runs log` view/search run log.txt (2026-04-18)

New `evoscientist runs log` command to view and search a run's `log.txt`:
- Default: last 80 lines (`--tail N` to adjust)
- `--grep PATTERN`: filter lines by case-insensitive pattern
- `--phase PATTERN`: alias for --grep, semantically clearer for phase filtering
- Syntax highlighting: Phase transitions (cyan), PASS/REVISE/REJECT (green/yellow/red),
  ERROR/Exception (red), ordinary lines dimmed to reduce noise

Also updated `runs --help` to list all 22 subcommands including log, grade, prep-note.

## V76 — CHANGELOG/RETROSPECTIVE to V75 (2026-04-18)

CHANGELOG updated with V75-V76. RETROSPECTIVE updated to V76.

## V75 — `runs report` Portfolio Analytics header (2026-04-18)

`runs report` now prepends a Portfolio Analytics table to RESULTS.md:
- Expert panel aggregate (total PASS/REVISE/REJECT + PASS%)
- Critic avg score across all runs
- Top research topics by run count (using _TOPIC_KEYWORDS classification)

Previously only appended per-run summary text. Now RESULTS.md is a full portfolio
snapshot — no need to separately run `runs stats --all` + `runs topics`.

## V74 — CHANGELOG/RETROSPECTIVE to V73 (2026-04-18)

CHANGELOG updated with V73-V74. RETROSPECTIVE updated to V74.

## V73 — `runs diff` Quality Metrics comparison table (2026-04-18)

`runs diff` now shows a Quality Metrics table alongside the existing Run Metadata table:
- Expert Panel row: PASS/REVISE/REJECT counts + PASS% with Δ (green/red)
- Critic avg row: average score + round count with Δ (green/red)

Previously only showed artifact file counts and summary text diff. Now directly answers
"which run performed better?" without needing separate `runs stats` + `runs critic` invocations.

## V72 — CHANGELOG/RETROSPECTIVE to V71 (2026-04-18)

CHANGELOG updated with V71-V72. RETROSPECTIVE updated to V72.

## V71 — `runs suggest --generate-prompt` integrates prep-note step (2026-04-18)

`runs suggest --generate-prompt` output now shows a 3-step portfolio-aware launch workflow:

```
Launch workflow:
  # Step 1: save prompt
  cat > prompt.txt << 'EOF'
  ...
  EOF
  # Step 2: pre-inject portfolio context
  evoscientist runs prep-note <run-name>
  # Step 3: launch
  uv run python -m EvoScientist -m run -n <run-name> --auto-approve ...
```

Previously showed only the launch command. Now the V59→V63→V67 pipeline is surfaced as a single copy-paste workflow.

## V70 — CHANGELOG/RETROSPECTIVE to V69 (2026-04-18)

CHANGELOG updated with V69-V70. RETROSPECTIVE updated to V70.

## V69 — `runs grade` Automated Quality Letter Grading (2026-04-18)

New `evoscientist runs grade <run-name>` command that assigns letter grades (A+ to F)
to completed runs based on 4 weighted dimensions:

| Dimension | Weight | Scoring |
|-----------|--------|---------|
| Expert Panel PASS rate | 40% | PASS/total × 100 |
| Critic avg score | 30% | avg × 10 |
| Artifact completeness | 20% | mandatory files present/total |
| Re-review compliance | 10% | REVISE without revised.md → 0pts |

Grade thresholds calibrated for research evaluation (50% PASS + 6.0 critic = B-).
`--all` flag shows all completed runs sorted by grade; omits runs without expert panel.

```bash
evoscientist runs grade kv-routing-v1
evoscientist runs grade --all
```

## V68 — CHANGELOG/RETROSPECTIVE to V67 (2026-04-18)

CHANGELOG updated with V67-V68. RETROSPECTIVE updated to V68.

## V67 — `runs prep-note` Lists Specific Method Names (2026-04-18)

Updated `runs prep-note` to include a "Specific Methods Already in Portfolio (DO NOT REPRODUCE)"
section with up to 30 exact method names from all other runs' `crystallized-methods.md` files.

This upgrades portfolio deduplication from category-level to method-name-level:
- Before: "Quantization: 6 methods (avoid)" — agent could still re-propose named variants
- After: Lists each method by name — "CRAQ", "MABA", "HybridKV", etc. explicitly off-limits

## V66 — CHANGELOG/RETROSPECTIVE to V65 (2026-04-18)

CHANGELOG updated with V65-V66. RETROSPECTIVE updated to V66.

## V65 — Phase 4 Gate: Re-Review Compliance Enforcement (2026-04-18)

5/5 historical runs skipped Phase 3.5 re-review when REVISE verdicts were present.
Root cause: the enforcement box was at Phase 3.5 *exit*, but the failure happens at Phase 4 *entry*.

Added explicit "⛔ PHASE 4 GATE" check box at the top of `## Phase 4` in SKILL.md:
- Agent must open `expert-panel-review.md` and count REVISE verdicts
- IF any REVISE verdict AND `expert-panel-review-revised.md` is missing → STOP, do re-review
- Must `call report_phase("Phase 3.5-rerev")` to signal re-review phase

Also added brief gate reminder in `prompts.py` Phase 3.5 description.

## V64 — CHANGELOG/RETROSPECTIVE to V63 (2026-04-18)

CHANGELOG updated with V63-V64. RETROSPECTIVE updated to V64.

## V63 — `runs prep-note` Portfolio Context Auto-Injection (2026-04-18)

New `evoscientist runs prep-note <run-name>` command that pre-injects portfolio context
into a run directory before starting. Creates `runs/<name>/supervisor-note.md` containing:
- Topics already explored with PASS rates
- Method categories tried vs. untried (prioritize untried)
- High-value research gaps from cross-run gap-map.md analysis
- Explicit "PRIORITIZE / AVOID" guidance instructions

Completes the V59→V63 portfolio-aware pipeline:
1. `runs suggest --generate-prompt` → pick next topic
2. `runs prep-note <name>` → inject portfolio context
3. `evoscientist run -n <name>` → agent runs with portfolio awareness

```bash
evoscientist runs prep-note kv-routing-v3
# creates runs/kv-routing-v3/supervisor-note.md with cross-run context
```

## V62 — CHANGELOG/RETROSPECTIVE to V61 (2026-04-18)

CHANGELOG updated with V61-V62. RETROSPECTIVE updated to V62.

## V61 — `runs dashboard --watch` Dual-Mode Dashboard (2026-04-18)

Refactored `runs dashboard` to support two modes:
- **CLI mode** (default): one-shot output of all panels, returns to shell
- **Watch mode** (`--watch`): Rich Live full-screen auto-refresh every `--interval` seconds (default 30s)

Extracted `_build_dashboard_renderables()` helper shared by both modes. Ctrl+C exits watch mode cleanly.

```bash
evoscientist runs dashboard               # CLI one-shot
evoscientist runs dashboard --watch       # live 30s refresh
evoscientist runs dashboard --watch -i 10 # live 10s refresh
```

## V60 — CHANGELOG/RETROSPECTIVE to V59 (2026-04-18)

CHANGELOG updated with V58-V60. RETROSPECTIVE updated to V60.

## V59 — `runs suggest --generate-prompt` Ready-to-Paste Run Prompt (2026-04-18)

New `--generate-prompt` / `-g` flag for `evoscientist runs suggest`: synthesizes
analysis results (underexplored topic, untried method categories, cross-run gaps)
into a complete, ready-to-paste run prompt with suggested run name and launch command.

```bash
evoscientist runs suggest --generate-prompt
evoscientist runs suggest -g
```

## V58 — Phase 3 Critic Loop Performance Optimization (2026-04-18)

Four targeted improvements to reduce Phase 3 average time (currently 23m avg, 54m max):

1. **⚡ Fast-PASS shortcut**: If iteration 1 score ≥ 8.0 AND checklist gate passes
   AND ≥2 METHOD ideas → skip remaining iterations, go directly to Phase 3.5.
2. **🔴 dig_deeper item cap**: Critic may list MAX 3 items per idea. Eliminates
   scope creep that caused research-agent to write 3000+ words per revision.
3. **📉 Convergence Kill**: If a REVISE idea's score delta < 0.3 across 2 iterations
   → auto-kill. Stops wasting iterations on stalled ideas.
4. **Pre-triage before Phase 3**: If Phase 2.5 produces >8 ideas, cut to top 8
   before first iteration (not after, which was the old behavior).

Changes in: `SKILL.md` (loop protocol), `subagent.yaml` (critic-agent JSON schema),
`prompts.py` (Phase 3 summary).

## V57 — CHANGELOG/RETROSPECTIVE to V56 (2026-04-18)

CHANGELOG updated with V56-V57. RETROSPECTIVE updated to V57.

## V56 — `runs dashboard` Single-Screen Portfolio Overview (2026-04-18)

New `evoscientist runs dashboard` command: combines the four key portfolio
analytics (mini leaderboard, topic distribution, method category survival,
next-run suggestion) into a single compact screen. Eliminates the need to
run 4–5 separate commands for a daily portfolio review.

```bash
evoscientist runs dashboard          # top 5 runs + full overview
evoscientist runs dashboard --top 3  # shorter leaderboard
```

## V55 — CHANGELOG/RETROSPECTIVE to V54 (2026-04-18)

CHANGELOG updated with V54-V55. RETROSPECTIVE updated to V55.

## V54 — `runs suggest` Research Portfolio Gap Recommendations (2026-04-18)

New `evoscientist runs suggest` command: analyzes the run portfolio from four
angles — underexplored topics (≤1 run), low-PASS topics (need fresh angle),
method categories with few experiments, and high-value gaps from gap-map.md
files — then gives a single top recommendation for the next run.

Also promoted `_TOPIC_KEYWORDS` to module level (was local to `runs_topics`)
so `runs suggest` can reuse it without duplication.

```bash
evoscientist runs suggest              # full recommendation report
evoscientist runs suggest --top-gaps 3  # fewer gap suggestions
```

## V53 — CHANGELOG/RETROSPECTIVE to V52 (2026-04-18)

CHANGELOG updated with V52-V53. RETROSPECTIVE updated to V53.

## V52 — `runs method-patterns` ML Method Category Survival Rates (2026-04-18)

New `evoscientist runs method-patterns` command: classifies all methods from
`crystallized-methods.md` across all runs into 11 methodology categories
(quantization, sparse attention, KV eviction, speculation, distillation, etc.)
and reports critic-round survival rates per category with an ASCII bar chart.

Key finding: Sparse Attention 100% survival (6/6), Quantization 82% (14/17);
Hierarchical and Retrieval-Augmented 0% survival — likely not suited to the
current deep-survey pipeline focus area.

```bash
evoscientist runs method-patterns                    # all categories
evoscientist runs method-patterns --min-count 3      # only frequent categories
```

## V51 — CHANGELOG/RETROSPECTIVE to V50 (2026-04-18)

CHANGELOG updated with V50-V51. RETROSPECTIVE updated to V51.

## V50 — `runs leaderboard` Multi-Metric Quality Ranking (2026-04-18)

New `evoscientist runs leaderboard` command: ranks all runs by a composite
quality score combining critic average, expert PASS count, REJECT penalties,
and artifact completeness bonus.

```
Score = 0.5 × avg_critic + 3 × PASS_count − 0.5 × REJECT_count + artifact_bonus
```

Sort options: `--sort score|critic|pass|artifacts`, `--top N`. Top 3 runs
color-coded gold/cyan/green. Key finding: kv-routing-v1 ranks #1 (50% PASS,
score 9.8); loop-p2-r3 has highest critic (6.9) but 0 PASS and ranks #4.

```bash
evoscientist runs leaderboard               # composite score (default)
evoscientist runs leaderboard --sort critic # by critic avg
evoscientist runs leaderboard --sort pass   # by PASS count
evoscientist runs leaderboard --top 5
```

## V49 — CHANGELOG/RETROSPECTIVE to V48 (2026-04-18)

CHANGELOG updated to V48. RETROSPECTIVE updated to V49.

## V48 — `runs topics` Research Area Grouping (2026-04-18)

New `evoscientist runs topics` command: groups runs by research topic inferred
from artifact directory names (9 keyword patterns). Shows per-topic run count,
total methods evaluated, PASS count, and PASS%. Key finding: 15/26 runs target
KV Cache Compression; only loop-p2-r3 covers Efficient Attention/Long Context.

```bash
evoscientist runs topics
```

## V47 — CHANGELOG/RETROSPECTIVE to V46 (2026-04-18)

CHANGELOG updated with V46-V47. RETROSPECTIVE updated to V47.

## V46 — `runs similar` Format C (Lite Mode) Support (2026-04-18)

Extended `_extract_methods()` to handle Format C (Lite Mode crystallized-methods):
`### M1: Name — Description` with status from body (`Survive: ✅`) or executive
summary table. Result: 31 survived methods across 5 runs (up from 18 across 3).
Key finding: HybridKV ↔ CRAQ similarity 0.35 — genuine duplicate.

## V45 — CHANGELOG/RETROSPECTIVE to V44 (2026-04-18)

CHANGELOG updated with V44-V45. RETROSPECTIVE updated to V45.

## V44 — `runs export` Run Metadata JSON Export (2026-04-18)

New `evoscientist runs export [run]` command: exports run metadata + analytics
to JSON. Fields: name, status, phase, artifact_count, expert_panel verdicts,
critic_rounds, critic_avg_score, log_bytes. `--output` writes to file,
`--compact` for minified JSON.

```bash
evoscientist runs export                     # all runs → stdout
evoscientist runs export loop-p2-r3          # single run
evoscientist runs export --output runs.json  # write to file
```

## V43 — CHANGELOG/RETROSPECTIVE to V42 (2026-04-18)

CHANGELOG updated with V42-V43 entries. RETROSPECTIVE updated to V43.

## V42 — `runs search --type` Artifact Type Filter (2026-04-18)

Added `--type / -t` option to `runs search`: 10 predefined artifact types
(critic, expert, summary, methods, landscape, gap, questions, iterations,
killed, report) each mapped to glob patterns. Unknown type shows error list.

```bash
evoscientist runs search "eviction" --type critic     # critic files only
evoscientist runs search "PASS" --type expert         # expert panels only
```

## V41 — CHANGELOG/RETROSPECTIVE to V40 (2026-04-18)

CHANGELOG updated to V40. RETROSPECTIVE updated to V41: Theme 4 extends
to V40 `runs search`, Remaining Gaps revised.

## V40 — `runs search` Full-Text Artifact Search (2026-04-18)

New `evoscientist runs search <keyword> [run]` command: full-text search
across `runs/*/artifacts/*.md` with regex support, keyword highlighting,
context lines, file glob filter, and per-run grouping. Results capped at 50
by default. Updated `runs --help` to list `search`.

```bash
evoscientist runs search "attention sink"          # all runs
evoscientist runs search "DQKV" loop-p2-r3         # one run
evoscientist runs search "KV.*eviction" --case     # regex
```

## V39 — `runs --help` Updated + CHANGELOG/RETROSPECTIVE to V38 (2026-04-18)

`runs` callback help text now lists all 10 subcommands including `timeline` and
`similar` added in V31/V38. CHANGELOG updated to V38. RETROSPECTIVE updated to V38.

## V38 — `runs similar` Cross-Run TF-IDF Method Deduplication (2026-04-18)

New `evoscientist runs similar` command: reads `crystallized-methods.md` from all
runs, extracts method names + descriptions, computes TF-IDF cosine similarity, and
reports cross-run pairs above a threshold. Handles two file formats (V3+ icon format
and early `### Idea N:` format). Color-coded output: red ≥0.65, yellow ≥0.50.

```bash
evoscientist runs similar                     # threshold 0.35
evoscientist runs similar --threshold 0.2    # wider net
evoscientist runs similar --all-methods       # include killed ideas
```

## V37 — CHANGELOG to V36 + RETROSPECTIVE to V36 (2026-04-18)

CHANGELOG updated with V32-V36 (5 missing versions). RETROSPECTIVE updated:
Theme 4 and Theme 6 extended to V36, Remaining Gaps revised, header updated.

## V36 — `runs stats --all` Cross-Run Totals Summary (2026-04-18)

Cross-run aggregate row below `runs stats --all` table: total methods, PASS/REVISE/REJECT
counts, and average critic rounds across all runs with expert panel data.
Historical data: 30 methods across 6 runs, 20% PASS rate, avg 3.0 critic rounds.

## V35 — `runs critic` Multi-Format Score Parsing + ASCII Sparkline (2026-04-18)

`_parse_critic_review` now handles 5 score formats (Format 3: `**Verdict Score:** X/10`,
Format 4: JSON `"overall"`, Format 5: summary table header detection). Fixed
val-kvcache-v3 showing 0 scores for all rounds. Added ASCII sparkline (▁▂▃▄▅▆▇█)
after score trend line.

## V34 — Expert Panel Format 3 Parser Fix (2026-04-18)

`_parse_expert_panel` now handles `### FINAL VERDICT: REVISE` format (val-kvcache-v3
style) with non-standard expert verdict vocabulary (NEEDS_WORK, SHAKY, MOSTLY_CLEAR).
val-kvcache-v3 correctly identified as the only run with expert panel re-review ✓.

## V33 — Timeline Bottleneck Marker + Critic# Column (2026-04-18)

`runs timeline --all`: slowest phase marked with `⚠` in red (Phase 3 Critic, avg 23m).
`runs stats` single-run: new "Critic rounds" line showing critic file names.
`runs stats --all`: new "Critic#" column.

## V32 — CHANGELOG Updated to V31 (2026-04-18)

CHANGELOG.md updated to cover V23-V31 (9 missing versions added).

## V31 — `runs timeline --all` (2026-04-18)

Cross-run phase duration averages using mtime inference. Shows Avg/Min/Max/Runs
for each pipeline phase across all 22 historical runs. Key finding: Phase 3 Critic
is the bottleneck (avg 23m, max 54m); average total run time is 58 minutes.

```bash
evoscientist runs timeline --all    # cross-run phase benchmarks
evoscientist runs timeline my-run   # single run detail
```

## V30 — RETROSPECTIVE.md Update (2026-04-18)

Updated `loop/RETROSPECTIVE.md` to cover V26-V30: new Theme 6 (UX Polish) and
Theme 7 (Documentation), updated commands reference, revised remaining gaps.

## V29 — Timeline Retroactive Inference + Status Phase Elapsed (2026-04-18)

Two improvements: (1) `runs timeline` now infers phase start times from artifact
file modification timestamps for pre-V28 runs, making it useful for all 26 historical
runs; (2) `evoscientist status` shows elapsed time since current phase started when
the run is active (e.g., `Phase 3  (23m elapsed)`).

## V28 — Phase Timeline Instrumentation + `runs timeline` Command (2026-04-18)

`report_phase()` now accumulates a `phase_log` array in `.run-status.json` instead
of overwriting `current_phase`. New `evoscientist runs timeline` command reads this
log and shows start times and durations for each phase.

## V27 — `runs check --all` Compact Format (2026-04-18)

Redesigned `runs check --all` from a wide 18-column matrix (unreadable in most
terminals, headers truncated to `…`) to a compact 3-column format:
Run | Pass | Missing mandatory items. Immediate legibility at any terminal width.

## V26 — Pipeline Check in `evoscientist status` (2026-04-18)

`evoscientist status` now shows a pipeline completeness summary after the artifact
count line. Shows mandatory pass count and lists any missing mandatory files.

```
  Pipeline:  9/10 mandatory  1 fail(s): expert-panel-review-revised.md
```

## V25 — RETROSPECTIVE.md — V1-V24 Full Retrospective (2026-04-18)

New `loop/RETROSPECTIVE.md`: 5 themes, version speed-table, complete run directory
structure, useful commands reference, and remaining gaps.

## V24 — `evoscientist runs check --all` Cross-Run Compliance Matrix (2026-04-18)

Extended `runs check` with `--all` flag: scans all 26 historical runs, shows
a compliance matrix with ✓/✗/· for each of 16 deliverables. Shared
`_build_checks()` helper used by both single-run and batch modes.

## V23 — `evoscientist runs check` Pipeline Completeness Checker (2026-04-18)

New `evoscientist runs check <run>` command: 16-point pipeline checklist covering
Phase 1 through Phase 5. Smart re-review detection (mandatory only if REVISE
verdicts exist in expert-panel-review.md). Shows ✓/✗/– with mandatory/optional
distinction.

## V22 — `evoscientist status` + CHANGELOG update (2026-04-18)

New `evoscientist status` top-level command: quick dashboard of the most recently
modified run (status, phase, artifact count, size, log tail). No subcommand needed.

```bash
evoscientist status          # latest run dashboard
evoscientist status kv-v2   # specific run
```

## V21 — Expert Panel Re-Review Enforcement (2026-04-18)

SKILL.md Phase 3.5 step 5 now has an ASCII border warning box + checklist to make
the mandatory re-review step impossible to overlook. `prompts.py` adds inline
RE-REVIEW MANDATORY reminder at Phase 3.5 description.

## V20 — Expert Panel Re-Review Compliance Checker (2026-04-18)

`evoscientist runs stats` now includes a "Re-Review" column: `✓` if re-review file
exists for REVISE verdicts, `✗` if missing (compliance violation). Compliance
summary at bottom. Detected 5/5 historical runs missing mandatory re-review.

## V19 — `evoscientist runs open` (2026-04-18)

Open a run directory in the system file manager (Finder on macOS, xdg-open on Linux).
`--artifacts` flag opens the artifacts/ subdirectory directly.
Improved `runs --help` to list all 8 subcommands.

```bash
evoscientist runs open kv-cache-v2
evoscientist runs open kv-cache-v2 --artifacts
```

## V18 — `evoscientist runs critic` (2026-04-18)

Parse critic-N.md files and show critic score evolution across Phase 3 iterations.
Handles two score formats (integer and decimal). Shows avg score, PASS/REVISE/FAIL
distribution, kill rate per round, and overall score trend.

```bash
evoscientist runs critic loop-p2-r3
```

## V17 — `evoscientist runs stats` (2026-04-18)

Parse expert-panel-review.md across all runs. Shows PASS/REVISE/REJECT counts,
Expert B% (Theory concern rate), Expert D% (Prior Art concern rate) per run.
Handles two expert panel formats (summary table and per-method headers).

```bash
evoscientist runs stats          # cross-run table
evoscientist runs stats kv-v2   # single run detail
```

## V14-V16 — Docs, Validation, CHANGELOG (2026-04-18)

- V14: End-to-end integration validation of V8-V13 features
- V15: `docs/new/usage-guide.md` Sections 10-11 — supervisor/monitoring commands
- V16: Fixed `--watch` help text, initial CHANGELOG.md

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
