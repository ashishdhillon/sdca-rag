"""Zero-config CLI for sdca-rag (SDCA Tree).

Usage:
    sdca-rag chunk document.pdf --target-tokens 300 --out chunks.json
    sdca-rag compare document.pdf --target-tokens 300
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sdca-rag",
        description="SDCA Tree — Structure-Aware Document Chunking for RAG Systems",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_chunk = sub.add_parser("chunk", help="Chunk a PDF, Markdown, or text file with SDCA Tree")
    p_chunk.add_argument("path", help="Path to .pdf, .md, or .txt file")
    p_chunk.add_argument("--target-tokens", type=int, default=300, help="Target token budget per chunk (default: 300)")
    p_chunk.add_argument("--out", help="Optional output file path (.json)")
    p_chunk.add_argument("--format", choices=["json", "text"], default="text", help="Stdout format when --out is omitted")

    p_cmp = sub.add_parser("compare", help="Compare SDCA Tree vs. Recursive chunking on a PDF")
    p_cmp.add_argument("path", help="Path to .pdf file")
    p_cmp.add_argument("--target-tokens", type=int, default=300, help="Target token budget per chunk (default: 300)")

    return parser


def _run_chunk(args: argparse.Namespace) -> int:
    from sdca import chunk_document, chunk_text

    file_path = Path(args.path)
    if not file_path.exists():
        print(f"Error: file not found: {file_path}", file=sys.stderr)
        return 1

    if file_path.suffix.lower() == ".pdf":
        chunks = chunk_document(str(file_path), target_tokens=args.target_tokens)
    else:
        chunks = chunk_text(file_path.read_text(encoding="utf-8"), target_tokens=args.target_tokens)

    records = [c.to_dict() for c in chunks]

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {len(records)} SDCA Tree chunks to {out_path}")
        return 0

    if args.format == "json":
        print(json.dumps(records, indent=2, ensure_ascii=False))
    else:
        print(f"SDCA Tree produced {len(chunks)} chunks from {file_path.name}:\n")
        for i, c in enumerate(chunks, 1):
            sec = c.section or c.metadata.get("section_path_str") or "Preamble"
            preview = c.text.replace("\n", " ")[:110]
            print(f"  [{i:02d}] ({c.token_count} tok | p.{c.page_start}-{c.page_end}) [{sec}]")
            print(f"       {preview}{'...' if len(c.text) > 110 else ''}")
    return 0


def _run_compare(args: argparse.Namespace) -> int:
    from src.baselines.recursive_chunker import chunk_recursive
    from src.extraction.pdf_parser import load_pdf
    from src.sdca.v3.chunker import chunk_sdca_tree

    file_path = Path(args.path)
    if not file_path.exists():
        print(f"Error: file not found: {file_path}", file=sys.stderr)
        return 1

    doc = load_pdf(str(file_path))
    sdca_chunks = chunk_sdca_tree(doc, target_tokens=args.target_tokens)
    rec_chunks = chunk_recursive(doc, target_tokens=args.target_tokens)

    def _stats(chunks):
        toks = [c.token_count for c in chunks] or [0]
        with_sec = sum(1 for c in chunks if c.section or c.metadata.get("section_path_str"))
        return len(chunks), round(sum(toks) / len(toks), 1), min(toks), max(toks), with_sec

    s_n, s_avg, s_min, s_max, s_sec = _stats(sdca_chunks)
    r_n, r_avg, r_min, r_max, r_sec = _stats(rec_chunks)

    print(f"\nSDCA Tree vs. Recursive Comparison — {file_path.name} ({doc.total_pages} pages)\n")
    print(f"{'Metric':<28} {'SDCA Tree':>12} {'Recursive':>12}")
    print("-" * 54)
    print(f"{'Total chunks':<28} {s_n:>12} {r_n:>12}")
    print(f"{'Mean tokens / chunk':<28} {s_avg:>12} {r_avg:>12}")
    print(f"{'Min / Max tokens':<28} {f'{s_min}/{s_max}':>12} {f'{r_min}/{r_max}':>12}")
    print(f"{'Chunks with section path':<28} {f'{s_sec}/{s_n}':>12} {f'{r_sec}/{r_n}':>12}\n")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "chunk":
        return _run_chunk(args)
    if args.command == "compare":
        return _run_compare(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
