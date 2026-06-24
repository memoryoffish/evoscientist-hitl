#!/usr/bin/env bash
#
# install_skill_profiles.sh
# -------------------------------------------------------------------------
# Materialize per-role skill loadouts for EvoScientist's subagents from the
# knowledge_for_ai hub cloned at refer/knowledge_for_ai.
#
# WHY: EvoScientist's subagents are grouped into three roles (orchestrator /
# worker / verifier). The hub ships hand-curated per-role skill loadouts in
#   refer/knowledge_for_ai/skills/profiles/{orchestrator,worker,verifier}.md
# plus an external->role table in refer/knowledge_for_ai/skills/index.md.
# This script copies exactly those skills into role buckets that the
# deepagents SkillsMiddleware can read (it scans ONE directory level deep):
#
#   skills/profiles/orchestrator/<skill>/SKILL.md
#   skills/profiles/worker/<skill>/SKILL.md
#   skills/profiles/verifier/<skill>/SKILL.md
#
# subagent.yaml then points each agent at "/skills/profiles/<role>/" (plus the
# shared "/skills/" for EvoScientist's own skills). skills/ is gitignored and
# snapshotted per run (snapshot_skills_for_run -> copytree), so this output is
# a LOCAL, regenerable artifact. Re-run after a fresh checkout or a hub update.
#
# OMITTED on purpose (EvoScientist has no UI/aesthetic surface): the worker
# profile's frontend-state-matrix and the verifier profile's aesthetic skills
# (anthropics/{frontend-design,canvas-design,brand-guidelines,theme-factory},
# addyosmani/frontend-ui-engineering). Add them if a UI surface appears.
#
# Idempotent: wipes and rebuilds skills/profiles/ on every run.
# -------------------------------------------------------------------------
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HUB="$ROOT/refer/knowledge_for_ai/skills"
DEST="$ROOT/skills/profiles"

if [[ ! -d "$HUB" ]]; then
  echo "ERROR: hub not found at $HUB" >&2
  echo "Clone it first: git clone git@github.com:memoryoffish/knowledge_for_ai.git refer/knowledge_for_ai" >&2
  exit 1
fi

# External submodule skill roots
SP="$HUB/external/superpowers/src/skills"
MP="$HUB/external/mattpocock-skills/src/skills/engineering"
AO="$HUB/external/addyosmani-skills/src/skills"
SV="$HUB/external/supervisor-skills/src/plugins/phd-research/skills"

missing=0
copy_skill() {  # <role> <src-skill-dir>
  local role="$1" src="$2" name
  name="$(basename "$src")"
  if [[ ! -f "$src/SKILL.md" ]]; then
    echo "  MISSING SKILL.md: $src" >&2
    missing=$((missing + 1))
    return 0
  fi
  mkdir -p "$DEST/$role"
  rm -rf "$DEST/$role/$name"
  cp -R "$src" "$DEST/$role/$name"
  echo "  + $role/$name"
}

echo "Rebuilding $DEST"
rm -rf "$DEST"

# ---- orchestrator (planner-agent, supervisor-agent) ---------------------
echo "[orchestrator]"
copy_skill orchestrator "$HUB/prompting/writing-agent-prompts"
copy_skill orchestrator "$HUB/engineering/acceptance-criteria-first"
copy_skill orchestrator "$HUB/evaluation/baseline-vs-equipped"
copy_skill orchestrator "$HUB/engineering/gpu-discipline"
copy_skill orchestrator "$SP/dispatching-parallel-agents"
copy_skill orchestrator "$SP/subagent-driven-development"
copy_skill orchestrator "$MP/to-prd"
copy_skill orchestrator "$MP/to-issues"
copy_skill orchestrator "$MP/triage"

# ---- worker (research, questioner, method-crystallizer, code, writing) ---
echo "[worker]"
copy_skill worker "$HUB/engineering/acceptance-criteria-first"
copy_skill worker "$HUB/engineering/evidence-ledger"
copy_skill worker "$HUB/engineering/gpu-discipline"
copy_skill worker "$HUB/research/reproduce-official"
copy_skill worker "$HUB/research/pipeline-sanity-checks"
copy_skill worker "$HUB/research/find-discriminative-signal"
copy_skill worker "$HUB/engineering/characterization-before-refactor"
copy_skill worker "$SP/test-driven-development"
copy_skill worker "$SP/systematic-debugging"
copy_skill worker "$AO/incremental-implementation"
copy_skill worker "$AO/spec-driven-development"
copy_skill worker "$MP/diagnosing-bugs"

# ---- verifier (critic, expert-a/b/c/d, expert-panel) --------------------
echo "[verifier]"
copy_skill verifier "$HUB/engineering/acceptance-criteria-first"
copy_skill verifier "$HUB/research/pipeline-sanity-checks"
copy_skill verifier "$HUB/engineering/evidence-ledger"
copy_skill verifier "$HUB/evaluation/baseline-vs-equipped"
copy_skill verifier "$SP/verification-before-completion"
copy_skill verifier "$SP/requesting-code-review"
copy_skill verifier "$SP/receiving-code-review"
copy_skill verifier "$AO/code-review-and-quality"
copy_skill verifier "$AO/doubt-driven-development"
copy_skill verifier "$SV/pre-submission-reviewer"

echo
echo "Summary:"
for role in orchestrator worker verifier; do
  n=$(find "$DEST/$role" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')
  echo "  $role: $n skills"
done
if [[ "$missing" -gt 0 ]]; then
  echo "WARNING: $missing skill source(s) missing — did you run 'git submodule update --init' in the hub?" >&2
  exit 1
fi
echo "Done."
