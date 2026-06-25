"""Bridge to **paperclip** — hand off EvoScientist method pilots as governed experiments.

EvoScientist ideates in Lite Mode (its numbers are "pilot-needed"); paperclip
(an agent-company control plane: file Issues → a runner agent checks out → runs
the work in an isolated workspace → emits a work product, all under
budgets/approvals/audit) executes the pilots on GPU. This module is the **thin
REST bridge** for the one-way dispatch: for each crystallized method, file its
``pilot_experiment`` as a paperclip Issue assigned to a runner agent.

Built against the documented API (refer/.../paperclip/INTERFACE.md):
  POST /api/companies                      → company
  GET/POST /api/companies/{C}/agents       → runner agent (adapter + model + budget)
  POST /api/companies/{C}/issues           → file the pilot dispatch (assigneeAgentId)
  POST /api/agents/{id}/wakeup             → make it act now
  GET  /api/issues/{id} · /activity        → poll status / audit (results phase, later)

Endpoint via ``PAPERCLIP_API_URL`` (default http://127.0.0.1:3100). paperclip
runs on the GPU box, not necessarily this host — so ``dry_run`` writes the exact
dispatches it WOULD file (reviewable now; flip to live when paperclip is up).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

DEFAULT_API_URL = "http://127.0.0.1:3100"


class PaperclipError(RuntimeError):
    """paperclip API / connectivity failure."""


@dataclass
class PaperclipConfig:
    api_url: str = DEFAULT_API_URL
    company_name: str = "EvoScientist-Experiments"
    runner_name: str = "pilot-runner"
    runner_adapter: str = "codex_local"  # code/experiment work → the codex CLI on the GPU box
    runner_model: str = "gpt-5.5"
    runner_budget_cents: int = 50000  # per-agent monthly cap
    company_budget_cents: int = 200000
    timeout: float = 30.0

    @classmethod
    def from_env(cls, **overrides: Any) -> PaperclipConfig:
        cfg = cls(
            api_url=os.environ.get("PAPERCLIP_API_URL", DEFAULT_API_URL).rstrip("/"),
            company_name=os.environ.get("PAPERCLIP_COMPANY", "EvoScientist-Experiments"),
            runner_name=os.environ.get("PAPERCLIP_RUNNER_NAME", "pilot-runner"),
            runner_adapter=os.environ.get("PAPERCLIP_RUNNER_ADAPTER", "codex_local"),
            runner_model=os.environ.get("PAPERCLIP_RUNNER_MODEL", "gpt-5.5"),
            runner_budget_cents=int(os.environ.get("PAPERCLIP_RUNNER_BUDGET_CENTS", "50000")),
        )
        for k, v in overrides.items():
            if v is not None and hasattr(cfg, k):
                setattr(cfg, k, v)
        return cfg


# ── REST client ───────────────────────────────────────────────────────────


class PaperclipClient:
    """Minimal REST client for the paperclip control plane."""

    def __init__(self, cfg: PaperclipConfig):
        self.cfg = cfg
        self._c = httpx.Client(base_url=cfg.api_url, timeout=cfg.timeout)

    def _get(self, path: str) -> Any:
        try:
            r = self._c.get(path)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError as e:
            raise PaperclipError(f"GET {path} failed: {e}") from e

    def _post(self, path: str, body: dict) -> Any:
        try:
            r = self._c.post(path, json=body)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError as e:
            raise PaperclipError(f"POST {path} failed: {e}") from e

    def health(self) -> bool:
        try:
            self._c.get("/api/companies").raise_for_status()
            return True
        except httpx.HTTPError:
            return False

    def ensure_company(self) -> str:
        """Return the id of the EvoScientist company, creating it if absent."""
        for co in self._get("/api/companies") or []:
            if co.get("name") == self.cfg.company_name:
                return co["id"]
        co = self._post(
            "/api/companies",
            {"name": self.cfg.company_name, "budgetMonthlyCents": self.cfg.company_budget_cents},
        )
        return co["id"]

    def _ceo_id(self, company_id: str) -> str | None:
        for a in self._get(f"/api/companies/{company_id}/agents") or []:
            if not a.get("reportsTo"):
                return a["id"]
        return None

    def ensure_runner(self, company_id: str) -> str:
        """Return the id of the pilot-runner agent, creating it if absent."""
        for a in self._get(f"/api/companies/{company_id}/agents") or []:
            if a.get("name") == self.cfg.runner_name:
                return a["id"]
        agent = self._post(
            f"/api/companies/{company_id}/agents",
            {
                "name": self.cfg.runner_name,
                "role": "engineer",
                "adapterType": self.cfg.runner_adapter,
                "adapterConfig": {"model": self.cfg.runner_model},
                "reportsTo": self._ceo_id(company_id),
                "budgetMonthlyCents": self.cfg.runner_budget_cents,
            },
        )
        return agent["id"]

    def file_issue(self, company_id: str, title: str, description: str, assignee_id: str, priority: str = "high") -> str:
        issue = self._post(
            f"/api/companies/{company_id}/issues",
            {
                "title": title,
                "description": description,
                "status": "todo",
                "priority": priority,
                "assigneeAgentId": assignee_id,
            },
        )
        return issue["id"]

    def wakeup(self, agent_id: str, reason: str = "pilot dispatched") -> None:
        self._post(
            f"/api/agents/{agent_id}/wakeup",
            {"source": "assignment", "triggerDetail": "evoscientist", "reason": reason},
        )

    def get_issue(self, issue_id: str) -> Any:
        return self._get(f"/api/issues/{issue_id}")

    def get_activity(self, issue_id: str) -> Any:
        return self._get(f"/api/issues/{issue_id}/activity")


# ── pilot → dispatch ────────────────────────────────────────────────────────

_H2 = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
_H3 = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)
# Section-meta headers that are NOT methods (crystallizer/summary scaffolding).
_SKIP_HEADER = re.compile(
    r"\b(kill|killed|source.?check|summary|scoreboard|funnel|triage|gate|verdict|"
    r"note|overview|legend|tier\b|contradiction|insight|recommend|next step|what was)\b"
    r"|phase\s*\d",
    re.I,
)


def split_methods(md: str) -> list[tuple[str, str]]:
    """Split a crystallized-methods / summary markdown into [(name, section)].

    Matches ``## <Method>`` headers (the crystallizer uses bare names like
    ``## KVSeesaw``; some formats prefix a number — both work). Section-meta
    headers (Killed by Crystallizer, Kill Summary, Source-check gate, Tier table,
    …) are filtered out. Falls back to ``### `` headers if there are no ``##``.
    """
    matches = list(_H2.finditer(md)) or list(_H3.finditer(md))
    out: list[tuple[str, str]] = []
    for i, m in enumerate(matches):
        name = m.group(1).strip()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(md)
        if _SKIP_HEADER.search(name):
            continue
        out.append((name, md[m.start():end].strip()))
    return out


def build_pilot_dispatch(method_name: str, method_section: str) -> tuple[str, str]:
    """Build (title, description) for a paperclip Issue from one method section.

    The description is a well-formed experiment dispatch (role + the method + the
    non-negotiable controls + an evidence output contract + GPU discipline) — so
    the runner agent measures REAL numbers instead of restating estimates.
    """
    short = method_name if len(method_name) <= 70 else method_name[:67] + "…"
    title = f"[EvoScientist pilot] {short}"
    description = f"""ROLE: ML experiment engineer. Run the PILOT for the method below and report \
MEASURED results (not estimates). EvoScientist designed this in Lite Mode — your job is the real number.

== METHOD ==
{method_section}

== TASK ==
1. Implement the smallest pilot the method describes (its `pilot_experiment` / "<10-min pilot" field).
2. Reproduce any baseline you compare against FIRST, then perturb (skill: reproduce-official).
3. Run the two non-negotiable controls (skill: pipeline-sanity-checks): a leakage-free split and an
   input-independent / label-shuffle null — the null MUST collapse to chance, or the pipeline is buggy
   ("chance" != "no signal").
4. Measure the method's expected metric vs the baseline at EQUAL budget.

== OUTPUT CONTRACT (skill: evidence-ledger; "done" = a persisted trail, not prose) ==
- A runnable script + the exact command to reproduce.
- The measured metric(s) with a confidence interval, vs the baseline.
- A per-sample prediction table (csv head sample).
- A PASS / FAIL verdict against the method's falsification criteria, with the numbers.
- An honest residual-risk note.

== ENV (skill: gpu-discipline) ==
Confirm `nvidia-smi` + `torch.cuda.is_available()` before any heavy step; don't orphan GPU jobs;
attribute VRAM honestly on a shared node.
"""
    return title, description


def dispatch_run(
    methods_md_path: Path,
    cfg: PaperclipConfig,
    *,
    dry_run: bool = True,
    out_manifest: Path | None = None,
) -> dict:
    """Dispatch every method's pilot in ``methods_md_path`` to paperclip.

    Returns a manifest dict. In ``dry_run`` it builds + records the exact
    dispatches WITHOUT calling the API (reviewable before paperclip is up).
    """
    md = methods_md_path.read_text(encoding="utf-8")
    methods = split_methods(md)
    if not methods:
        raise PaperclipError(f"No method sections found in {methods_md_path}")

    dispatches = [
        {"method": name, **dict(zip(("title", "description"), build_pilot_dispatch(name, sec)))}
        for name, sec in methods
    ]

    manifest: dict[str, Any] = {
        "api_url": cfg.api_url,
        "company": cfg.company_name,
        "runner": f"{cfg.runner_name} ({cfg.runner_adapter}:{cfg.runner_model})",
        "dry_run": dry_run,
        "count": len(dispatches),
        "dispatches": dispatches,
    }

    if not dry_run:
        client = PaperclipClient(cfg)
        if not client.health():
            raise PaperclipError(
                f"paperclip not reachable at {cfg.api_url} — start it (npx -y paperclipai run) "
                f"or set PAPERCLIP_API_URL. Use dry_run to preview dispatches."
            )
        company_id = client.ensure_company()
        runner_id = client.ensure_runner(company_id)
        manifest.update(company_id=company_id, runner_id=runner_id)
        for d in dispatches:
            issue_id = client.file_issue(company_id, d["title"], d["description"], runner_id)
            client.wakeup(runner_id, reason=f"pilot: {d['method']}")
            d["issue_id"] = issue_id

    if out_manifest is not None:
        _write_manifest(out_manifest, manifest)
        manifest["manifest_path"] = str(out_manifest)
    return manifest


def _write_manifest(path: Path, manifest: dict) -> None:
    lines = [
        f"# paperclip dispatch manifest\n",
        f"- api: `{manifest['api_url']}`  ·  company: `{manifest['company']}`  ·  runner: `{manifest['runner']}`",
        f"- mode: {'DRY-RUN (no issues filed)' if manifest['dry_run'] else 'LIVE'}  ·  pilots: {manifest['count']}",
        "",
    ]
    for i, d in enumerate(manifest["dispatches"], 1):
        iid = d.get("issue_id")
        lines.append(f"## {i}. {d['method']}" + (f"  — issue `{iid}`" if iid else ""))
        lines.append(f"**Title:** {d['title']}\n")
        lines.append("<details><summary>dispatch</summary>\n")
        lines.append("```\n" + d["description"].strip() + "\n```")
        lines.append("</details>\n")
    path.write_text("\n".join(lines), encoding="utf-8")
