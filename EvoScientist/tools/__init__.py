"""Tools package — re-exports all public tool symbols.

External imports like ``from EvoScientist.tools import tavily_search`` continue
to work unchanged thanks to these re-exports.
"""

from .arxiv_search import arxiv_search
from .paper_reader import analyze_paper_figures, compare_papers, extract_paper_figures, parse_paper_pdf
from .run_inspector import (
    get_run_log_tail,
    get_run_status,
    inject_research_note,
    list_runs,
    read_run_artifact,
    report_phase,
)
from .search import fetch_webpage_content, tavily_search
from .semantic_scholar import (
    semantic_scholar_author,
    semantic_scholar_citations,
    semantic_scholar_search,
)
from .skill_manager import skill_manager
from .think import think_tool

__all__ = [
    "analyze_paper_figures",
    "arxiv_search",
    "compare_papers",
    "extract_paper_figures",
    "fetch_webpage_content",
    "get_run_log_tail",
    "get_run_status",
    "inject_research_note",
    "list_runs",
    "parse_paper_pdf",
    "read_run_artifact",
    "report_phase",
    "semantic_scholar_author",
    "semantic_scholar_citations",
    "semantic_scholar_search",
    "skill_manager",
    "tavily_search",
    "think_tool",
]
