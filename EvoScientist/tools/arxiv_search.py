"""arXiv search tool.

Provides ``arxiv_search`` for the research agent to find the latest
academic papers, sorted by submission date with full abstract and metadata.
"""

from __future__ import annotations

import asyncio
import logging

from langchain_core.tools import tool

logger = logging.getLogger(__name__)


@tool(parse_docstring=True)
async def arxiv_search(
    query: str,
    max_results: int = 5,
    sort_by: str = "submitted_date",
) -> str:
    """Search arXiv for academic papers.

    Finds papers on arXiv sorted by relevance or submission date.
    Returns titles, authors, abstracts, PDF links, and categories.

    Args:
        query: Search query — supports arXiv search syntax like
            title search (ti) and category filters (cat).
        max_results: Maximum number of papers to return (1-20).
        sort_by: Sort order — 'submitted_date' for newest first,
            'relevance' for best match, 'last_updated' for recently updated.

    Returns:
        Formatted list of papers with metadata, abstracts, and PDF links.
    """
    import arxiv

    max_results = min(max(max_results, 1), 20)

    sort_map = {
        "submitted_date": arxiv.SortCriterion.SubmittedDate,
        "relevance": arxiv.SortCriterion.Relevance,
        "last_updated": arxiv.SortCriterion.LastUpdatedDate,
    }
    criterion = sort_map.get(sort_by, arxiv.SortCriterion.SubmittedDate)

    try:
        client = arxiv.Client()
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=criterion,
            sort_order=arxiv.SortOrder.Descending,
        )

        results = await asyncio.to_thread(lambda: list(client.results(search)))

        if not results:
            return f"No arXiv papers found for '{query}'"

        parts: list[str] = [f"Found {len(results)} arXiv paper(s) for '{query}':\n"]
        for i, paper in enumerate(results, 1):
            authors = ", ".join(a.name for a in paper.authors[:5])
            if len(paper.authors) > 5:
                authors += f" et al. ({len(paper.authors)} authors)"
            categories = ", ".join(paper.categories)
            published = paper.published.strftime("%Y-%m-%d")
            updated = paper.updated.strftime("%Y-%m-%d")

            parts.append(f"""## [{i}] {paper.title}

**Authors:** {authors}
**Published:** {published} | **Updated:** {updated}
**Categories:** {categories}
**arXiv ID:** {paper.entry_id.split("/")[-1]}
**PDF:** {paper.pdf_url}

### Abstract
{paper.summary}

---
""")

        output = "\n".join(parts)
        # Hard cap to prevent context overflow
        if len(output) > 16_000:
            output = output[:16_000] + "\n\n...[OUTPUT TRUNCATED]"
        return output

    except Exception as e:
        return f"arXiv search failed: {e!s}"
