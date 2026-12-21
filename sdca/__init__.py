"""SDCA: Structure-Aware Document Chunking Algorithm for Retrieval-Augmented Generation (RAG) Systems.

Developed by Subodh Bhatt & Ashish Dhillon.
"""

from __future__ import annotations

import re
from typing import List

from src.baselines.models import Chunk
from src.extraction.models import Document
from src.extraction.pdf_parser import load_pdf
from src.retrieval.hybrid import BM25, rrf, structure_guided_rrf
from src.sdca.chunker import chunk_sdca
from src.sdca.structure import CANONICAL_SECTION_TITLES, NUMBERED_HEADING_PATTERN
from src.sdca.v2.chunker import chunk_sdca_v2
from src.sdca.v3.chunker import V3Options, chunk_sdca_tree, chunk_sdca_v3

# Framework Integrations
from sdca.langchain import SDCATextSplitter
from sdca.llamaindex import SDCANodeParser

__version__ = "0.1.2"
__all__ = [
    "chunk_document",
    "chunk_text",
    "load_pdf",
    "chunk_sdca_tree",
    "chunk_sdca_v2",
    "chunk_sdca",
    "structure_guided_rrf",
    "SDCATextSplitter",
    "SDCANodeParser",
    "Chunk",
    "Document",
    "V3Options",
    "BM25",
    "rrf",
]


def chunk_document(pdf_path: str, target_tokens: int = 300, **kwargs) -> List[Chunk]:
    """High-level convenience API to load and chunk any PDF using SDCA Tree.

    Args:
        pdf_path: Path to the target PDF document.
        target_tokens: Desired target token size per chunk (default: 300).

    Returns:
        List of layout-aware Chunk objects.
    """
    doc = load_pdf(pdf_path)
    return chunk_sdca_tree(doc, target_tokens=target_tokens, **kwargs)


def _is_text_heading(line: str) -> bool:
    t = line.strip()
    if not t or len(t) > 140:
        return False
    if t.startswith("#"):
        return True
    clean = re.sub(r"[:.]\s*$", "", t).strip()
    if clean.lower() in CANONICAL_SECTION_TITLES:
        return True
    return bool(NUMBERED_HEADING_PATTERN.match(clean))


def chunk_text(
    text: str,
    target_tokens: int = 300,
    prepend_breadcrumb: bool = True,
) -> List[Chunk]:
    """Structure-aware chunking for plain text or Markdown without requiring a PDF.

    Detects canonical/numbered/Markdown headings, groups paragraphs under their
    parent section, and packs chunks up to ``target_tokens`` with optional
    ``[Section]`` breadcrumbs.
    """
    budget = max(20, int(target_tokens))
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text or "") if b.strip()]
    sections = []
    current = {"heading": "Preamble", "paragraphs": []}

    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if len(lines) == 1 and _is_text_heading(lines[0]):
            if current["paragraphs"]:
                sections.append(current)
            current = {"heading": re.sub(r"^#+\s*", "", lines[0]), "paragraphs": []}
        elif len(lines) > 1 and _is_text_heading(lines[0]):
            if current["paragraphs"]:
                sections.append(current)
            current = {
                "heading": re.sub(r"^#+\s*", "", lines[0]),
                "paragraphs": [" ".join(lines[1:])],
            }
        else:
            current["paragraphs"].append(blk)

    if current["paragraphs"]:
        sections.append(current)

    chunks: List[Chunk] = []
    idx = 0
    for sec in sections:
        buf: List[str] = []
        tok = 0
        for para in sec["paragraphs"]:
            pt = len(para.split())
            if buf and tok + pt > budget:
                body = "\n\n".join(buf)
                out = f"[{sec['heading']}]\n{body}" if prepend_breadcrumb else body
                chunks.append(
                    Chunk(
                        chunk_id=f"sdca_text_{idx}",
                        text=body,
                        retrieval_text=out,
                        page_start=1,
                        page_end=1,
                        token_count=len(out.split()),
                        strategy="sdca_tree_text",
                        section=sec["heading"],
                        metadata={"section_path_str": sec["heading"], "target_tokens": budget},
                    )
                )
                idx += 1
                buf = [para]
                tok = pt
            else:
                buf.append(para)
                tok += pt
        if buf:
            body = "\n\n".join(buf)
            out = f"[{sec['heading']}]\n{body}" if prepend_breadcrumb else body
            chunks.append(
                Chunk(
                    chunk_id=f"sdca_text_{idx}",
                    text=body,
                    retrieval_text=out,
                    page_start=1,
                    page_end=1,
                    token_count=len(out.split()),
                    strategy="sdca_tree_text",
                    section=sec["heading"],
                    metadata={"section_path_str": sec["heading"], "target_tokens": budget},
                )
            )
            idx += 1

    return chunks
