"""Lightweight verification tests for public API exports and experiment CSV artifacts."""
import csv
from pathlib import Path

import sdca
from sdca.langchain import SDCATextSplitter
from sdca.llamaindex import SDCANodeParser


def test_public_package_exports():
    assert hasattr(sdca, "chunk_document")
    assert callable(sdca.chunk_document)
    assert hasattr(sdca, "chunk_text")
    assert callable(sdca.chunk_text)
    assert SDCATextSplitter is not None
    assert SDCANodeParser is not None

    chunks = sdca.chunk_text(
        "1. Payment Terms\n\nInvoices are due in 30 days.\n\n2. Liability\n\nCapped at 12 months.",
        target_tokens=60,
    )
    assert len(chunks) == 2
    assert chunks[0].section == "1. Payment Terms"
    as_dict = chunks[0].to_dict()
    assert as_dict["section"] == "1. Payment Terms"
    assert "text" in as_dict and "token_count" in as_dict


def test_cli_parser_builds():
    from sdca.cli import build_parser

    parser = build_parser()
    args = parser.parse_args(["chunk", "sample.pdf", "--target-tokens", "250"])
    assert args.command == "chunk"
    assert args.target_tokens == 250


def test_multi_domain_results_csv_integrity():
    csv_path = Path("experiments/multi_domain_results.csv")
    assert csv_path.exists()
    with csv_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) > 0
    required_cols = {"domain", "query_id", "query", "strategy", "context_complete", "token_count"}
    assert required_cols.issubset(rows[0].keys())
    strategies = {r["strategy"] for r in rows}
    assert {"Recursive", "Fixed"}.issubset(strategies)
