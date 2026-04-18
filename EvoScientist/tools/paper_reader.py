"""Paper reader tools — PDF parsing and figure analysis.

Provides:
- ``parse_paper_pdf``: Extract structured text, tables, and images from a PDF.
- ``analyze_paper_figures``: Send extracted figure images to a vision-capable
  LLM for interpretation (ablation charts, architecture diagrams, attention
  heatmaps, etc.).
"""

from __future__ import annotations

import asyncio
import base64
import logging
import os
import re

import httpx
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

# Hard cap on tool output to prevent context window overflow.
# ~4000 tokens ≈ 16000 chars — safe for most models.
_MAX_OUTPUT_CHARS = 16_000


def _truncate(text: str, max_chars: int = _MAX_OUTPUT_CHARS) -> str:
    """Truncate *text* to *max_chars*, appending a notice if cut."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n...[OUTPUT TRUNCATED — use mode='sections' or reduce max_pages to stay within context limits]"


# ---------------------------------------------------------------------------
# PDF download helper
# ---------------------------------------------------------------------------

async def _download_pdf(url: str, timeout: float = 30.0) -> bytes:
    """Download a PDF from *url* and return raw bytes."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0 Safari/537.36"
        )
    }
    async with httpx.AsyncClient(follow_redirects=True) as client:
        resp = await client.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.content


# ---------------------------------------------------------------------------
# Structured PDF extraction
# ---------------------------------------------------------------------------

def _extract_pdf_content(pdf_bytes: bytes) -> dict:
    """Extract text, tables, and figure images from a PDF.

    Returns a dict with keys:
        - ``pages``: list of {page_number, text}
        - ``tables``: list of {page_number, table_index, rows}
        - ``figures``: list of {page_number, image_index, image_bytes, width, height}
    """
    import fitz  # pymupdf

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    pages: list[dict] = []
    tables: list[dict] = []
    figures: list[dict] = []

    for page_num in range(len(doc)):
        page = doc[page_num]

        # --- Text ---
        text = page.get_text("text")
        pages.append({"page_number": page_num + 1, "text": text})

        # --- Tables (pymupdf built-in) ---
        try:
            page_tables = page.find_tables()
            for t_idx, table in enumerate(page_tables.tables):
                rows = table.extract()
                if rows and any(any(cell for cell in row) for row in rows):
                    tables.append({
                        "page_number": page_num + 1,
                        "table_index": t_idx,
                        "rows": rows,
                    })
        except Exception:
            pass  # table extraction not critical

        # --- Figures (embedded images) ---
        image_list = page.get_images(full=True)
        for img_idx, img_info in enumerate(image_list):
            xref = img_info[0]
            try:
                base_image = doc.extract_image(xref)
                if base_image and base_image.get("image"):
                    img_bytes = base_image["image"]
                    w = base_image.get("width", 0)
                    h = base_image.get("height", 0)
                    if w >= 100 and h >= 100:
                        figures.append({
                            "page_number": page_num + 1,
                            "image_index": img_idx,
                            "image_bytes": img_bytes,
                            "width": w,
                            "height": h,
                            "ext": base_image.get("ext", "png"),
                        })
            except Exception:
                continue

    doc.close()
    return {"pages": pages, "tables": tables, "figures": figures}


def _format_tables(tables: list[dict], max_tables: int = 50) -> str:
    """Convert extracted tables to markdown."""
    if not tables:
        return ""

    parts: list[str] = ["\n## Extracted Tables\n"]
    for tbl in tables[:max_tables]:
        rows = tbl["rows"]
        parts.append(f"### Table (page {tbl['page_number']}, #{tbl['table_index']})\n")
        if not rows:
            continue
        header = rows[0]
        parts.append("| " + " | ".join(str(c or "") for c in header) + " |")
        parts.append("| " + " | ".join("---" for _ in header) + " |")
        for row in rows[1:]:
            parts.append("| " + " | ".join(str(c or "") for c in row) + " |")
        parts.append("")

    if len(tables) > max_tables:
        parts.append(f"\n(+{len(tables) - max_tables} more tables omitted)")

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Section detection for smart extraction
# ---------------------------------------------------------------------------

# Heading prefix: "1.", "1 ", "IV.", "IV ", "A.", or bare heading
_HEADING_NUM = r"(?:\d+\.?\s+|[IVXLC]+\.?\s+|[A-H]\.?\s+)?"

_SECTION_PATTERNS = [
    # Standard academic sections (case-insensitive)
    # Matches: "1. Abstract", "IV. Experiments", "Abstract", "ABSTRACT" etc.
    re.compile(rf"^\s*{_HEADING_NUM}(abstract)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(introduction)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(related\s+work)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(background)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(method(?:ology|s)?)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(approach)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(experiment(?:s|al)?(?:\s+(?:setup|results|details))?)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(evaluation)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(results?(?:\s+and\s+(?:discussion|analysis))?)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(ablation(?:\s+stud(?:y|ies))?)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(analysis)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(discussion)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(conclusion(?:s)?)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(limitation(?:s)?(?:\s+and\s+future\s+work)?)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(future\s+work)\b", re.IGNORECASE),
    # Terminal sections we want to detect to *stop* extraction
    re.compile(rf"^\s*{_HEADING_NUM}(references|bibliography)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(appendi(?:x|ces))\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(supplementary(?:\s+material)?)\b", re.IGNORECASE),
    re.compile(rf"^\s*{_HEADING_NUM}(acknowledgment(?:s)?)\b", re.IGNORECASE),
]

# Sections that signal end of useful content — skip everything after these
_TERMINAL_SECTIONS = {
    "references", "bibliography", "appendix", "appendices",
    "supplementary", "supplementary material", "acknowledgments",
    "acknowledgment",
}

# Sections to keep in "sections" mode (the most information-dense parts)
_KEY_SECTIONS = {
    "abstract", "introduction",
    "experiment", "experiments", "experimental",
    "experimental setup", "experimental results", "experimental details",
    "evaluation", "results",
    "results and discussion", "results and analysis",
    "ablation", "ablation study", "ablation studies",
    "analysis", "conclusion", "conclusions",
    "discussion", "limitation", "limitations",
    "limitations and future work", "future work",
}


def _extract_key_sections(pages: list[dict]) -> str:
    """Extract only key sections from the full text.

    Keeps: abstract, introduction, experiments, results, ablation, analysis,
    conclusion, limitations.
    Drops: related work, methodology details, references, appendices.
    """
    full_text = "\n".join(p["text"] for p in pages)
    lines = full_text.split("\n")

    # Find section boundaries
    sections: list[tuple[str, int]] = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        # Skip very long lines — real headings are short
        if len(stripped) > 80:
            continue
        for pat in _SECTION_PATTERNS:
            m = pat.match(stripped)
            if m:
                sections.append((m.group(1).lower().strip(), i))
                break

    if not sections:
        # Fallback: return first + last third of text (abstract + results area)
        n = len(lines)
        kept = lines[: n // 4] + ["", "...[middle sections omitted]...", ""] + lines[2 * n // 3 :]
        return "\n".join(kept)

    # Extract text for key sections, stopping at terminal sections
    parts: list[str] = []
    skipped_sections: list[str] = []

    for idx, (name, start) in enumerate(sections):
        # Stop at references / appendix / acknowledgments
        if name in _TERMINAL_SECTIONS:
            break

        # Check if this is a key section
        is_key = any(name.startswith(k) for k in _KEY_SECTIONS)
        if not is_key:
            skipped_sections.append(name)
            continue

        # Find end of section (next section start or end of text)
        end = sections[idx + 1][1] if idx + 1 < len(sections) else len(lines)
        section_text = "\n".join(lines[start:end]).strip()

        if section_text:
            parts.append(f"## {name.title()}\n")
            parts.append(section_text)
            parts.append("")

    if skipped_sections:
        parts.append(f"\n*[Skipped sections: {', '.join(skipped_sections)}]*")

    return "\n".join(parts) if parts else "\n".join(lines[:200])


# ---------------------------------------------------------------------------
# parse_paper_pdf tool
# ---------------------------------------------------------------------------

@tool(parse_docstring=True)
async def parse_paper_pdf(
    pdf_url: str,
    mode: str = "sections",
    max_pages: int = 30,
) -> str:
    """Download and parse an academic PDF into structured text and tables.

    Extracts text, tables (as markdown), and counts embedded figures.
    Use this after finding a paper via arxiv_search or semantic_scholar_search
    to deeply read its content.

    IMPORTANT: Use mode='sections' (default) to stay within context limits.
    Only use mode='full' when you need the complete text of a short paper.

    Args:
        pdf_url: Direct URL to the PDF file.
        mode: Extraction mode. 'sections' (default) extracts only key sections
            (abstract, experiments, results, ablation, conclusion) plus all
            tables — saves ~70% context. 'full' returns the complete text.
            'tables_only' returns only extracted tables and figure inventory.
        max_pages: Maximum pages to parse (default 30, capped at 60).

    Returns:
        Structured markdown with text, tables, and figure inventory.
    """
    max_pages = min(max(max_pages, 1), 60)

    try:
        pdf_bytes = await _download_pdf(pdf_url)
    except Exception as e:
        return f"Failed to download PDF from {pdf_url}: {e!s}"

    try:
        content = await asyncio.to_thread(_extract_pdf_content, pdf_bytes)
    except ImportError:
        return (
            "PDF parsing requires PyMuPDF. Install it with: "
            "pip install pymupdf"
        )
    except Exception as e:
        return f"Failed to parse PDF: {e!s}"

    pages = content["pages"][:max_pages]
    tables = content["tables"]
    figures = content["figures"]

    # Build output
    parts: list[str] = [
        f"# PDF Parsed: {pdf_url}\n",
        f"**Pages:** {len(pages)} | "
        f"**Tables:** {len(tables)} | "
        f"**Figures:** {len(figures)} | "
        f"**Mode:** {mode}\n",
    ]

    # Text content based on mode
    if mode == "full":
        parts.append("## Full Text\n")
        for page in pages:
            parts.append(f"### Page {page['page_number']}\n")
            parts.append(page["text"].strip())
            parts.append("")
    elif mode == "tables_only":
        parts.append("(Text omitted — tables_only mode)\n")
    else:  # "sections" (default)
        parts.append("## Key Sections (abstract, experiments, results, ablation, conclusion)\n")
        parts.append(_extract_key_sections(pages))
        parts.append("")

    # Tables (always included — they're the most valuable structured data)
    parts.append(_format_tables(tables))

    # Figure inventory
    if figures:
        parts.append("\n## Figure Inventory\n")
        parts.append(
            "Use `analyze_paper_figures` to interpret these visually:\n"
        )
        for fig in figures:
            parts.append(
                f"- **Page {fig['page_number']}, Image #{fig['image_index']}**: "
                f"{fig['width']}×{fig['height']}px"
            )

    result = "\n".join(parts)
    return _truncate(result)


# ---------------------------------------------------------------------------
# analyze_paper_figures tool
# ---------------------------------------------------------------------------

def _get_vision_model():
    """Get a vision-capable LLM for figure analysis.

    Priority:
      1. Explicit ``EVOSCIENTIST_VISION_*`` override (MODEL/PROVIDER/API_KEY/BASE_URL)
      2. Google Gemini Flash (if GOOGLE_API_KEY)
      3. Anthropic Claude (ANTHROPIC_API_KEY or CUSTOM_ANTHROPIC_API_KEY)
      4. OpenAI (OPENAI_API_KEY or CUSTOM_OPENAI_API_KEY)
    """
    # 1. Explicit override — lets users pin vision to e.g. gpt-5.4 via ziplab
    _vision_model = os.environ.get("EVOSCIENTIST_VISION_MODEL", "").strip()
    if _vision_model:
        _vision_provider = os.environ.get("EVOSCIENTIST_VISION_PROVIDER", "").strip().lower()
        _vision_key = os.environ.get("EVOSCIENTIST_VISION_API_KEY", "").strip()
        _vision_base = os.environ.get("EVOSCIENTIST_VISION_BASE_URL", "").strip()
        try:
            if _vision_provider in ("openai", "custom-openai", "") and (
                "gpt" in _vision_model.lower() or _vision_provider.endswith("openai")
            ):
                from langchain_openai import ChatOpenAI

                kw: dict = {"model": _vision_model, "temperature": 0, "max_tokens": 4096}
                if _vision_key:
                    kw["api_key"] = _vision_key
                elif os.environ.get("CUSTOM_OPENAI_API_KEY"):
                    kw["api_key"] = os.environ["CUSTOM_OPENAI_API_KEY"]
                elif os.environ.get("OPENAI_API_KEY"):
                    kw["api_key"] = os.environ["OPENAI_API_KEY"]
                if _vision_base:
                    kw["base_url"] = _vision_base.rstrip("/")
                elif os.environ.get("CUSTOM_OPENAI_BASE_URL"):
                    kw["base_url"] = os.environ["CUSTOM_OPENAI_BASE_URL"].rstrip("/")
                return ChatOpenAI(**kw)
            if _vision_provider in ("anthropic", "custom-anthropic") or "claude" in _vision_model.lower():
                from langchain_anthropic import ChatAnthropic

                kw = {"model": _vision_model, "temperature": 0, "max_tokens": 4096}
                if _vision_key:
                    kw["api_key"] = _vision_key
                elif os.environ.get("CUSTOM_ANTHROPIC_API_KEY"):
                    kw["api_key"] = os.environ["CUSTOM_ANTHROPIC_API_KEY"]
                elif os.environ.get("ANTHROPIC_API_KEY"):
                    kw["api_key"] = os.environ["ANTHROPIC_API_KEY"]
                if _vision_base:
                    kw["base_url"] = _vision_base.rstrip("/")
                elif os.environ.get("CUSTOM_ANTHROPIC_BASE_URL"):
                    kw["base_url"] = os.environ["CUSTOM_ANTHROPIC_BASE_URL"].rstrip("/")
                return ChatAnthropic(**kw)
        except Exception:
            pass

    # 2. Google Gemini Flash (cheap, great at vision)
    if os.environ.get("GOOGLE_API_KEY"):
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                model="gemini-2.5-flash",
                temperature=0,
            )
        except Exception:
            pass

    # Try Anthropic Claude — native or custom endpoint
    _anthropic_key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get(
        "CUSTOM_ANTHROPIC_API_KEY"
    )
    _anthropic_base = os.environ.get("CUSTOM_ANTHROPIC_BASE_URL") or os.environ.get(
        "ANTHROPIC_BASE_URL"
    )
    if _anthropic_key:
        try:
            from langchain_anthropic import ChatAnthropic

            kw: dict = {
                "model": "claude-sonnet-4-6",
                "temperature": 0,
                "max_tokens": 4096,
                "api_key": _anthropic_key,
            }
            if _anthropic_base:
                kw["base_url"] = _anthropic_base.rstrip("/")
            return ChatAnthropic(**kw)
        except Exception:
            pass

    # Try OpenAI — native or custom endpoint
    _openai_key = os.environ.get("OPENAI_API_KEY") or os.environ.get(
        "CUSTOM_OPENAI_API_KEY"
    )
    _openai_base = os.environ.get("CUSTOM_OPENAI_BASE_URL") or os.environ.get(
        "OPENAI_BASE_URL"
    )
    if _openai_key:
        try:
            from langchain_openai import ChatOpenAI

            kw2: dict = {
                "model": "gpt-5-mini",
                "temperature": 0,
                "max_tokens": 4096,
                "api_key": _openai_key,
            }
            if _openai_base:
                kw2["base_url"] = _openai_base.rstrip("/")
            return ChatOpenAI(**kw2)
        except Exception:
            pass

    return None


@tool(parse_docstring=True)
async def analyze_paper_figures(
    pdf_url: str,
    analysis_focus: str = "",
    max_figures: int = 5,
) -> str:
    """Extract figures from a paper PDF and analyze them with a vision model.

    Downloads the PDF, extracts embedded images (charts, diagrams, heatmaps),
    and sends them to a vision-capable LLM for interpretation. Particularly
    useful for understanding ablation charts, attention heatmaps, and
    performance curves.

    Args:
        pdf_url: Direct URL to the PDF file.
        analysis_focus: Optional focus for the analysis, e.g.
            ablation results, attention sparsity, performance comparison.
        max_figures: Maximum number of figures to analyze (1-8, default 5).

    Returns:
        Detailed interpretation of each figure with quantitative findings.
    """
    max_figures = min(max(max_figures, 1), 8)

    # Download and extract
    try:
        pdf_bytes = await _download_pdf(pdf_url)
    except Exception as e:
        return f"Failed to download PDF from {pdf_url}: {e!s}"

    try:
        content = await asyncio.to_thread(_extract_pdf_content, pdf_bytes)
    except ImportError:
        return "Figure analysis requires PyMuPDF. Install: pip install pymupdf"
    except Exception as e:
        return f"Failed to parse PDF: {e!s}"

    figures = content["figures"][:max_figures]
    if not figures:
        return f"No figures (>=100x100px) found in the PDF at {pdf_url}"

    # Get vision model
    vision_model = _get_vision_model()
    if vision_model is None:
        return (
            "No vision-capable model available. Set one of: "
            "GOOGLE_API_KEY (Gemini Flash), ANTHROPIC_API_KEY (Claude), "
            "or OPENAI_API_KEY (GPT-4o)."
        )

    focus_instruction = ""
    if analysis_focus:
        focus_instruction = (
            f"\n\nPay special attention to: **{analysis_focus}**. "
            "Extract all quantitative data related to this focus."
        )

    parts: list[str] = [
        f"# Figure Analysis: {pdf_url}\n",
        f"**Figures analyzed:** {len(figures)}\n",
    ]

    for fig in figures:
        img_bytes = fig["image_bytes"]
        ext = fig.get("ext", "png")
        b64 = base64.b64encode(img_bytes).decode("utf-8")
        mime = f"image/{ext}" if ext != "jpg" else "image/jpeg"

        prompt = (
            "You are analyzing a figure from an academic paper. "
            "Be CONCISE but precise. Report:\n"
            "1. **Type**: chart/plot/diagram/heatmap/table\n"
            "2. **Key data**: ALL numbers, metrics, comparisons\n"
            "3. **Trends**: Main patterns or takeaways\n"
            "4. **Surprise**: Anything unexpected\n\n"
            "Keep response under 300 words. Be exact with numbers."
            f"{focus_instruction}"
        )

        try:
            from langchain_core.messages import HumanMessage

            message = HumanMessage(
                content=[
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"},
                    },
                ]
            )
            response = await vision_model.ainvoke([message])
            analysis = response.content
            # content can be a list of blocks; flatten to string
            if isinstance(analysis, list):
                analysis = "\n".join(
                    b["text"] if isinstance(b, dict) and "text" in b else str(b)
                    for b in analysis
                )

        except Exception as e:
            analysis = f"(Analysis failed: {e!s})"

        parts.append(
            f"## Figure: Page {fig['page_number']}, "
            f"Image #{fig['image_index']} "
            f"({fig['width']}×{fig['height']}px)\n"
        )
        parts.append(analysis)
        parts.append("\n---\n")

    result = "\n".join(parts)
    return _truncate(result)


# ---------------------------------------------------------------------------
# extract_paper_figures tool — download figures to disk + analyze
# ---------------------------------------------------------------------------

def _sanitize_name(name: str) -> str:
    """Turn a string into a safe directory/file name."""
    return re.sub(r"[^\w\-]", "_", name.strip())[:80]


def _arxiv_id_from_url(url: str) -> str | None:
    """Try to extract an arXiv ID from a URL like https://arxiv.org/pdf/2402.02750."""
    m = re.search(r"(\d{4}\.\d{4,5})", url)
    return m.group(1) if m else None


@tool(parse_docstring=True)
async def extract_paper_figures(
    pdf_url: str,
    paper_name: str = "",
    output_dir: str = "",
    analysis_focus: str = "",
    min_size: int = 150,
    max_figures: int = 10,
) -> str:
    """Extract figures from a paper PDF, save them to disk, and optionally analyze with vision model.

    Downloads the PDF, extracts embedded images, saves each as a PNG/JPEG file
    under the output directory, and generates an index.md linking each figure
    to its vision-model analysis.

    This is the tool to use when you want to KEEP the actual figures, not just
    describe them. The saved images can be referenced in reports and summaries.

    Args:
        pdf_url: Direct URL to the PDF file (e.g. https://arxiv.org/pdf/2402.02750).
        paper_name: Short name for the paper (used as folder name). If empty,
            tries to extract arXiv ID from URL.
        output_dir: Base directory for saving. Defaults to /artifacts/figures/.
            Figures are saved under {output_dir}/{paper_name}/.
        analysis_focus: Optional focus for vision analysis (e.g. 'ablation results',
            'attention patterns'). If empty, figures are saved without analysis.
        min_size: Minimum pixel dimension (width AND height) to keep a figure.
            Default 150 — filters out logos, icons, and decorative elements.
        max_figures: Maximum figures to extract (1-20, default 10).

    Returns:
        Markdown summary with saved file paths and analysis (if requested).
    """
    max_figures = min(max(max_figures, 1), 20)
    min_size = max(min_size, 50)

    # Determine paper name and output path
    if not paper_name:
        arxiv_id = _arxiv_id_from_url(pdf_url)
        paper_name = arxiv_id if arxiv_id else "paper"
    safe_name = _sanitize_name(paper_name)

    # Resolve output_dir via the active workspace (same root the LLM agent
    # uses for file writes) so figures land alongside summary.md, etc.
    from EvoScientist.paths import resolve_virtual_path

    if not output_dir:
        output_dir = str(resolve_virtual_path("/artifacts/figures"))
    elif output_dir.startswith("/"):
        # Agent may pass absolute virtual paths like /artifacts/...
        output_dir = str(resolve_virtual_path(output_dir))
    fig_dir = os.path.join(output_dir, safe_name)
    os.makedirs(fig_dir, exist_ok=True)

    # Download and extract
    try:
        pdf_bytes = await _download_pdf(pdf_url)
    except Exception as e:
        return f"Failed to download PDF from {pdf_url}: {e!s}"

    try:
        content = await asyncio.to_thread(_extract_pdf_content, pdf_bytes)
    except ImportError:
        return "Figure extraction requires PyMuPDF. Install: pip install pymupdf"
    except Exception as e:
        return f"Failed to parse PDF: {e!s}"

    # Filter figures by size
    figures = [
        f for f in content["figures"]
        if f.get("width", 0) >= min_size and f.get("height", 0) >= min_size
    ][:max_figures]

    if not figures:
        return f"No figures (>={min_size}x{min_size}px) found in {pdf_url}"

    # Always try to get vision model — needed for relevance filtering
    vision_model = _get_vision_model()

    # Save figures and build index
    saved: list[dict] = []
    index_parts: list[str] = [
        f"# Figures: {paper_name}\n",
        f"**Source:** {pdf_url}  ",
        f"**Extracted:** {len(figures)} figures  ",
        f"**Min size filter:** {min_size}px\n",
    ]

    focus_instruction = ""
    if analysis_focus:
        focus_instruction = (
            f"\n\nPay special attention to: **{analysis_focus}**. "
            "Extract all quantitative data related to this focus."
        )

    fig_counter = 0
    for fig in figures:
        img_bytes = fig["image_bytes"]
        ext = fig.get("ext", "png")
        b64 = base64.b64encode(img_bytes).decode("utf-8")
        mime = f"image/{ext}" if ext != "jpg" else "image/jpeg"

        # --- Step 1: Relevance filter via vision model ---
        # Only keep figures that contain data, results, architecture, or analysis.
        # Skip logos, decorative images, author photos, LaTeX artifacts.
        is_relevant = True  # default to keeping if no vision model
        if vision_model:
            try:
                from langchain_core.messages import HumanMessage

                filter_msg = HumanMessage(
                    content=[
                        {
                            "type": "text",
                            "text": (
                                "Is this image from an academic paper a MEANINGFUL figure? "
                                "Answer ONLY 'YES' or 'NO'.\n"
                                "YES = chart, plot, diagram, architecture, heatmap, attention map, "
                                "performance table, ablation result, data visualization, pipeline figure\n"
                                "NO = logo, icon, author photo, decorative element, LaTeX artifact, "
                                "watermark, single letter/number, equation screenshot, "
                                "very small fragment, color bar alone"
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"},
                        },
                    ]
                )
                filter_resp = await vision_model.ainvoke([filter_msg])
                is_relevant = "YES" in filter_resp.content.upper()
            except Exception:
                is_relevant = True  # keep on failure

        if not is_relevant:
            logger.debug(
                "Skipping irrelevant figure: page %d, %dx%d",
                fig["page_number"], fig["width"], fig["height"],
            )
            continue

        fig_counter += 1
        filename = f"fig_{fig_counter}_p{fig['page_number']}.{ext}"
        filepath = os.path.join(fig_dir, filename)

        # Write image to disk
        with open(filepath, "wb") as f:
            f.write(img_bytes)

        entry = {
            "filename": filename,
            "path": filepath,
            "page": fig["page_number"],
            "width": fig["width"],
            "height": fig["height"],
        }

        # --- Step 2: Deep analysis if focus is specified ---
        analysis_text = ""
        if vision_model and analysis_focus:
            try:
                from langchain_core.messages import HumanMessage

                prompt = (
                    "You are analyzing a figure from an academic paper. "
                    "Be CONCISE but precise. Report:\n"
                    "1. **Type**: chart/plot/diagram/heatmap/table/architecture\n"
                    "2. **Key data**: ALL numbers, metrics, comparisons visible\n"
                    "3. **Trends**: Main patterns or takeaways\n"
                    "4. **Surprise**: Anything unexpected or counterintuitive\n"
                    "5. **Research gap / Inspiration**: What research opportunity "
                    "does this figure reveal? What new method or experiment could "
                    "be designed based on the patterns or gaps shown here?\n\n"
                    "Keep response under 400 words. Be exact with numbers."
                    f"{focus_instruction}"
                )

                message = HumanMessage(
                    content=[
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"},
                        },
                    ]
                )
                response = await vision_model.ainvoke([message])
                analysis_text = response.content
            except Exception as e:
                analysis_text = f"(Analysis failed: {e!s})"

        entry["analysis"] = analysis_text
        saved.append(entry)

        # Build index entry
        index_parts.append(f"\n## Figure {fig_counter} (Page {fig['page_number']})\n")
        index_parts.append(f"![fig_{fig_counter}]({filename})")
        index_parts.append(
            f"\n**Size:** {fig['width']}×{fig['height']}px | "
            f"**File:** `{filepath}`\n"
        )
        if analysis_text:
            index_parts.append(f"### Analysis\n\n{analysis_text}\n")

    # Write index.md
    index_path = os.path.join(fig_dir, "index.md")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write("\n".join(index_parts))

    # Return summary
    summary_parts = [
        f"# Figures Extracted: {paper_name}\n",
        f"**Saved to:** `{fig_dir}/`  ",
        f"**Index:** `{index_path}`  ",
        f"**Count:** {len(saved)} figures\n",
        "| # | Page | Size | File |",
        "|---|------|------|------|",
    ]
    for i, s in enumerate(saved):
        summary_parts.append(
            f"| {i+1} | {s['page']} | {s['width']}×{s['height']} | "
            f"`{s['filename']}` |"
        )

    if any(s["analysis"] for s in saved):
        summary_parts.append("\n## Key Findings from Figures\n")
        for s in saved:
            if s["analysis"]:
                summary_parts.append(
                    f"**{s['filename']}** (p.{s['page']}): "
                    f"{s['analysis'][:200]}...\n"
                )

    return "\n".join(summary_parts)


# ---------------------------------------------------------------------------
# compare_papers tool
# ---------------------------------------------------------------------------

@tool(parse_docstring=True)
async def compare_papers(
    papers_json: str,
    comparison_axes: str = "",
) -> str:
    """Build a structured comparison table across multiple papers.

    Takes a JSON array of paper summaries and generates a markdown comparison
    matrix. Use this after reading multiple papers to synthesize findings.

    Each paper object should have at minimum 'title' and 'method'. Optional
    fields include 'dataset', 'metrics', 'key_finding', 'limitation', 'year'.

    Args:
        papers_json: JSON array of paper objects. Each object should contain
            title, method, and optionally dataset, metrics, key_finding,
            limitation, year. Example format — an array of objects with
            those keys.
        comparison_axes: Optional comma-separated axes to compare on, e.g.
            method,dataset,BLEU score,latency. If empty, auto-detects
            from paper fields.

    Returns:
        Structured markdown comparison table with cross-paper analysis hints.
    """
    import json as _json

    try:
        papers = _json.loads(papers_json)
    except _json.JSONDecodeError as e:
        return f"Invalid JSON input: {e!s}. Please provide a valid JSON array of paper objects."

    if not isinstance(papers, list) or not papers:
        return "Expected a non-empty JSON array of paper objects."

    # Determine comparison axes
    if comparison_axes:
        axes = [a.strip() for a in comparison_axes.split(",") if a.strip()]
    else:
        # Auto-detect from all keys across papers (skip 'title')
        all_keys: list[str] = []
        seen: set[str] = set()
        for p in papers:
            for k in p:
                if k != "title" and k not in seen:
                    all_keys.append(k)
                    seen.add(k)
        axes = all_keys or ["method", "key_finding"]

    # Build header
    header = "| Paper | " + " | ".join(axes) + " |"
    separator = "| --- | " + " | ".join("---" for _ in axes) + " |"

    rows: list[str] = []
    for i, p in enumerate(papers, 1):
        title = p.get("title", f"Paper {i}")
        if len(title) > 50:
            title = title[:47] + "..."
        cells = []
        for ax in axes:
            val = p.get(ax, p.get(ax.lower(), p.get(ax.replace(" ", "_"), "—")))
            if isinstance(val, (list, dict)):
                val = str(val)
            cells.append(str(val) if val else "—")
        rows.append(f"| {title} | " + " | ".join(cells) + " |")

    parts: list[str] = [
        f"# Paper Comparison ({len(papers)} papers)\n",
        f"**Axes:** {', '.join(axes)}\n",
        header,
        separator,
        *rows,
        "",
    ]

    # Add analysis prompts
    parts.append("## Cross-Paper Analysis Prompts\n")
    parts.append("Consider these when synthesizing:\n")
    parts.append("1. **Consensus:** Where do all papers agree?")
    parts.append("2. **Disagreement:** Any contradictory findings or claims?")
    parts.append("3. **Gaps:** What hasn't any paper addressed?")
    parts.append("4. **Trends:** Is there a clear direction (newer → better at X)?")
    parts.append("5. **Surprise:** Any finding that challenges conventional wisdom?")

    years = [p.get("year") for p in papers if p.get("year")]
    if years:
        parts.append(f"\n**Timeline:** {min(years)}–{max(years)}")

    return "\n".join(parts)
