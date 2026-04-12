"""Semantic Scholar tools.

Provides ``semantic_scholar_search``, ``semantic_scholar_citations``,
and ``semantic_scholar_author`` for the research agent to find papers,
follow citation chains, and look up researcher profiles.
"""

from __future__ import annotations

import asyncio
import logging

import httpx
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

_S2_BASE = "https://api.semanticscholar.org/graph/v1"
_FIELDS = (
    "paperId,title,authors,year,abstract,citationCount,"
    "influentialCitationCount,url,externalIds,publicationDate,"
    "fieldsOfStudy,tldr"
)


def _s2_headers() -> dict[str, str]:
    """Build S2 request headers, including API key if available."""
    import os

    headers = {"User-Agent": "EvoScientist/0.1"}
    api_key = os.environ.get("S2_API_KEY", "")
    if api_key:
        headers["x-api-key"] = api_key
    return headers


async def _s2_get(path: str, params: dict | None = None, retries: int = 3) -> dict:
    """Make a GET request to the Semantic Scholar API with retry on 429."""
    import asyncio as _aio

    headers = _s2_headers()
    async with httpx.AsyncClient(timeout=15.0) as client:
        for attempt in range(retries):
            resp = await client.get(
                f"{_S2_BASE}{path}",
                params=params or {},
                headers=headers,
            )
            if resp.status_code == 429 and attempt < retries - 1:
                wait = 1.5 * (attempt + 1)
                logger.info("S2 rate-limited (429), retrying in %.1fs", wait)
                await _aio.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()
    return {}


def _format_paper(paper: dict, index: int) -> str:
    """Format a single paper dict into readable markdown."""
    title = paper.get("title", "Untitled")
    authors_list = paper.get("authors") or []
    authors = ", ".join(a.get("name", "") for a in authors_list[:5])
    if len(authors_list) > 5:
        authors += f" et al. ({len(authors_list)} authors)"

    year = paper.get("year") or "N/A"
    citations = paper.get("citationCount", 0)
    influential = paper.get("influentialCitationCount", 0)
    fields = ", ".join(paper.get("fieldsOfStudy") or [])
    pub_date = paper.get("publicationDate") or ""
    url = paper.get("url") or ""

    ext_ids = paper.get("externalIds") or {}
    arxiv_id = ext_ids.get("ArXiv", "")
    doi = ext_ids.get("DOI", "")

    tldr = paper.get("tldr")
    tldr_text = tldr.get("text", "") if isinstance(tldr, dict) else ""

    abstract = paper.get("abstract") or "(no abstract available)"

    lines = [f"## [{index}] {title}\n"]
    lines.append(f"**Authors:** {authors}")
    lines.append(f"**Year:** {year} | **Published:** {pub_date}")
    if fields:
        lines.append(f"**Fields:** {fields}")
    lines.append(f"**Citations:** {citations} (influential: {influential})")
    if arxiv_id:
        lines.append(f"**arXiv:** {arxiv_id}")
    if doi:
        lines.append(f"**DOI:** {doi}")
    if url:
        lines.append(f"**URL:** {url}")
    if tldr_text:
        lines.append(f"\n**TL;DR:** {tldr_text}")
    lines.append(f"\n### Abstract\n{abstract}")
    lines.append("\n---")
    return "\n".join(lines)


@tool(parse_docstring=True)
async def semantic_scholar_search(
    query: str,
    max_results: int = 5,
    year_range: str = "",
    fields_of_study: str = "",
) -> str:
    """Search Semantic Scholar for academic papers.

    Finds papers with citation counts, influence scores, and TL;DR summaries.
    Supports filtering by year range and field of study.

    Args:
        query: Natural language search query, e.g. KV cache compression for LLM.
        max_results: Number of results (1-20).
        year_range: Optional year filter, e.g. 2024-2026 or 2025- for 2025 onwards.
        fields_of_study: Optional comma-separated fields, e.g.
            Computer Science,Mathematics.

    Returns:
        Formatted papers with abstracts, citations, and TL;DR summaries.
    """
    max_results = min(max(max_results, 1), 20)
    params: dict[str, str | int] = {
        "query": query,
        "limit": max_results,
        "fields": _FIELDS,
    }
    if year_range:
        params["year"] = year_range
    if fields_of_study:
        params["fieldsOfStudy"] = fields_of_study

    try:
        data = await _s2_get("/paper/search", params)
        papers = data.get("data") or []
        if not papers:
            return f"No Semantic Scholar results for '{query}'"

        total = data.get("total", len(papers))
        parts = [f"Found {total} paper(s) for '{query}' (showing {len(papers)}):\n"]
        for i, p in enumerate(papers, 1):
            parts.append(_format_paper(p, i))

        return "\n".join(parts)

    except httpx.HTTPStatusError as e:
        return f"Semantic Scholar search failed (HTTP {e.response.status_code}): {e!s}"
    except Exception as e:
        return f"Semantic Scholar search failed: {e!s}"


@tool(parse_docstring=True)
async def semantic_scholar_citations(
    paper_id: str,
    direction: str = "citations",
    max_results: int = 10,
) -> str:
    """Follow citation chains on Semantic Scholar.

    Given a paper ID (Semantic Scholar ID, arXiv ID prefixed with ARXIV,
    or DOI prefixed with DOI), find papers that cite it or that it references.

    Args:
        paper_id: Paper identifier — Semantic Scholar ID, arXiv ID
            prefixed with ARXIV, or DOI prefixed with DOI.
        direction: 'citations' for papers citing this one (forward),
            'references' for papers this one cites (backward).
        max_results: Number of results (1-50).

    Returns:
        Formatted list of citing or referenced papers with metadata.
    """
    max_results = min(max(max_results, 1), 50)
    endpoint = "citations" if direction == "citations" else "references"

    # Normalize arXiv IDs: strip version suffix (e.g. 2405.12532v2 → 2405.12532)
    # and ensure ARXIV: prefix for S2 API
    import re as _re

    if _re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", paper_id):
        paper_id = "ARXIV:" + _re.sub(r"v\d+$", "", paper_id)
    elif paper_id.upper().startswith("ARXIV:"):
        paper_id = "ARXIV:" + _re.sub(r"v\d+$", "", paper_id[6:])

    try:
        data = await _s2_get(
            f"/paper/{paper_id}/{endpoint}",
            {"fields": _FIELDS, "limit": max_results},
        )
        items = data.get("data") or []
        if not items:
            return f"No {endpoint} found for paper '{paper_id}'"

        label = "Citing papers" if direction == "citations" else "Referenced papers"
        parts = [f"{label} for '{paper_id}' ({len(items)} shown):\n"]
        for i, item in enumerate(items, 1):
            # citations returns {citingPaper: {...}}, references returns {citedPaper: {...}}
            paper = item.get("citingPaper") or item.get("citedPaper") or {}
            if paper.get("title"):
                parts.append(_format_paper(paper, i))

        return "\n".join(parts) if len(parts) > 1 else f"No valid {endpoint} found."

    except httpx.HTTPStatusError as e:
        return f"Citation lookup failed (HTTP {e.response.status_code}): {e!s}"
    except Exception as e:
        return f"Citation lookup failed: {e!s}"


# ---------------------------------------------------------------------------
# Author profile
# ---------------------------------------------------------------------------

# Author search supports fewer fields than paper search
_AUTHOR_SEARCH_FIELDS = "authorId,name,affiliations,paperCount,citationCount,hIndex,url"
# Author detail endpoint supports more fields
_AUTHOR_DETAIL_FIELDS = "authorId,name,affiliations,homepage,paperCount,citationCount,hIndex,aliases,url"
# Author papers endpoint does NOT support tldr — use a reduced field set
_AUTHOR_PAPER_FIELDS = (
    "paperId,title,year,citationCount,influentialCitationCount,"
    "publicationDate,fieldsOfStudy,url"
)


@tool(parse_docstring=True)
async def semantic_scholar_author(
    query: str,
    max_papers: int = 10,
) -> str:
    """Look up a researcher's profile and recent publications on Semantic Scholar.

    Searches for an author by name, returns their h-index, citation count,
    affiliations, and top/recent papers. Use this to understand a researcher's
    trajectory, influence, and current focus areas.

    Args:
        query: Author name to search for, e.g. Tri Dao or Yann LeCun.
        max_papers: Number of recent papers to include (1-20).

    Returns:
        Researcher profile with metrics and publication list.
    """
    max_papers = min(max(max_papers, 1), 20)

    try:
        # Step 1: search for the author — fetch top 5 and pick best match by citation count
        data = await _s2_get(
            "/author/search",
            {"query": query, "limit": 5, "fields": _AUTHOR_SEARCH_FIELDS},
        )
        authors = data.get("data") or []
        if not authors:
            return f"No author found for '{query}' on Semantic Scholar."

        # Pick the author with most citations (most likely the intended researcher)
        author = max(authors, key=lambda a: a.get("citationCount", 0))
        author_id = author.get("authorId", "")

        # Step 1b: fetch full author details (homepage, aliases) from detail endpoint
        try:
            detail = await _s2_get(f"/author/{author_id}", {"fields": _AUTHOR_DETAIL_FIELDS})
            author.update(detail)
        except Exception:
            pass  # search fields are enough

        # Step 2: fetch their papers
        papers_data = await _s2_get(
            f"/author/{author_id}/papers",
            {
                "fields": _AUTHOR_PAPER_FIELDS,
                "limit": min(max_papers * 2, 40),  # fetch extra, sort client-side
            },
        )
        papers_raw = papers_data.get("data") or []
        # Sort by citation count descending (API doesn't support sort)
        papers_raw.sort(key=lambda p: p.get("citationCount") or 0, reverse=True)
        papers = papers_raw[:max_papers]

        # Format author profile
        name = author.get("name", query)
        affiliations = ", ".join(author.get("affiliations") or []) or "N/A"
        aliases = ", ".join(author.get("aliases") or [])
        homepage = author.get("homepage") or ""
        h_index = author.get("hIndex", "N/A")
        total_citations = author.get("citationCount", "N/A")
        paper_count = author.get("paperCount", "N/A")
        s2_url = author.get("url") or ""

        parts: list[str] = [
            f"# Researcher Profile: {name}\n",
            f"**Affiliations:** {affiliations}",
            f"**h-index:** {h_index} | **Total citations:** {total_citations} | **Papers:** {paper_count}",
        ]
        if aliases:
            parts.append(f"**Also known as:** {aliases}")
        if homepage:
            parts.append(f"**Homepage:** {homepage}")
        if s2_url:
            parts.append(f"**Semantic Scholar:** {s2_url}")

        # Format papers
        if papers:
            parts.append(f"\n## Top Publications ({len(papers)} shown)\n")
            for i, p in enumerate(papers, 1):
                title = p.get("title", "Untitled")
                year = p.get("year") or "N/A"
                cites = p.get("citationCount", 0)
                influential = p.get("influentialCitationCount", 0)
                pub_date = p.get("publicationDate") or ""
                fields = ", ".join(p.get("fieldsOfStudy") or [])
                tldr = p.get("tldr")
                tldr_text = tldr.get("text", "") if isinstance(tldr, dict) else ""
                url = p.get("url") or ""

                parts.append(f"### [{i}] {title}")
                parts.append(f"**Year:** {year} | **Published:** {pub_date} | **Citations:** {cites} (influential: {influential})")
                if fields:
                    parts.append(f"**Fields:** {fields}")
                if url:
                    parts.append(f"**URL:** {url}")
                if tldr_text:
                    parts.append(f"**TL;DR:** {tldr_text}")
                parts.append("")

            # Compute research trajectory summary
            years = [p.get("year") for p in papers if p.get("year")]
            if years:
                field_counts: dict[str, int] = {}
                for p in papers:
                    for f in p.get("fieldsOfStudy") or []:
                        field_counts[f] = field_counts.get(f, 0) + 1
                top_fields = sorted(field_counts.items(), key=lambda x: -x[1])[:5]
                parts.append("## Research Focus Areas\n")
                for field, count in top_fields:
                    parts.append(f"- **{field}**: {count} paper(s)")
                parts.append(f"\n**Active period:** {min(years)}–{max(years)}")

        result = "\n".join(parts)
        # Cap output
        if len(result) > 16_000:
            result = result[:16_000] + "\n\n...[OUTPUT TRUNCATED]"
        return result

    except httpx.HTTPStatusError as e:
        return f"Author lookup failed (HTTP {e.response.status_code}): {e!s}"
    except Exception as e:
        return f"Author lookup failed: {e!s}"
