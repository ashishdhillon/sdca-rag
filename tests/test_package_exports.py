"""Lightweight verification tests for public API exports and experiment CSV artifacts."""
import csv
from pathlib import Path

import sdca
from sdca.langchain import SDCATextSplitter
from sdca.llamaindex import SDCANodeParser


def test_public_package_exports():
    assert hasattr(sdca, "chunk_document")
    assert callable(sdca.chunk_document)
    assert SDCATextSplitter is not None
    assert SDCANodeParser is not None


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
