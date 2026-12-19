"""Unit tests for privacy-safe external validation telemetry and feedback recording."""

import json

from src.app.telemetry import (
    build_feedback_record,
    build_run_record,
    format_metrics_markdown,
    persist_feedback,
    persist_run,
)
from src.baselines.models import Chunk
from src.extraction.models import Document, Page, TextBlock, TextSpan


def _make_doc(secret_text: str = "CONFIDENTIAL_SALARY_99999") -> Document:
    span = TextSpan(text=secret_text, bbox=(50.0, 50.0, 400.0, 70.0), font="Helvetica", font_size=10.0, flags=0)
    block = TextBlock(block_id=0, bbox=span.bbox, text=span.text, block_type=0, spans=[span])
    page = Page(page_number=1, width=595.0, height=842.0, blocks=[block])
    return Document(source_path="/tmp/secret_filename_2026.pdf", page_count=1, pages=[page])


def test_run_record_contains_zero_raw_text_or_filename(tmp_path):
    secret_text = "CONFIDENTIAL_SALARY_99999"
    doc = _make_doc(secret_text)
    tree_chunks = [
        Chunk(
            chunk_id="sdca_v3_0",
            text=secret_text,
            page_start=1,
            page_end=1,
            token_count=120,
            strategy="sdca_v3",
            section="1. Compensation",
            metadata={"section_path_str": "1. Compensation"},
        )
    ]
    rec_chunks = [
        Chunk(
            chunk_id="rec_0",
            text="1. Compensation",
            page_start=1,
            page_end=1,
            token_count=3,
            strategy="recursive",
        )
    ]

    record = build_run_record(
        doc=doc,
        source="user_upload",
        file_size_bytes=20480,
        tree_chunks=tree_chunks,
        tree_runtime_ms=12.4,
        recursive_chunks=rec_chunks,
        recursive_runtime_ms=3.1,
    )
    serialized = json.dumps(record)

    assert secret_text not in serialized
    assert "secret_filename_2026.pdf" not in serialized
    assert record["sdca_tree"]["chunk_count"] == 1
    assert record["sdca_tree"]["breadcrumb_coverage_pct"] == 100.0
    assert record["recursive"]["detached_headings"] == 1

    res = persist_run(record, enabled=True, log_dir=tmp_path)
    assert res["local"] is True
    assert (tmp_path / "test_runs.jsonl").is_file()

    md = format_metrics_markdown(record)
    assert "SDCA Tree: 1 chunks" in md
    assert secret_text not in md


def test_feedback_links_to_run_id_and_opt_out_disables_logging(tmp_path):
    doc = _make_doc("Some text")
    record = build_run_record(doc, "sample_pdf", 4096, [], 1.0, [], 1.0)
    res_off = persist_run(record, enabled=False, log_dir=tmp_path)
    assert res_off["local"] is False
    assert not (tmp_path / "test_runs.jsonl").exists()

    fb = build_feedback_record(
        run_id=record["run_id"],
        domain="Financial / Annual Report",
        winner="SDCA Tree clearly better",
        table_rating="5 - All tables intact",
        heading_rating=5,
        failure_tags=["None — worked cleanly"],
        notes="Kept 3-year revenue table intact.",
        credit_handle="@tester",
    )
    res_fb = persist_feedback(fb, log_dir=tmp_path)
    assert res_fb["local"] is True
    saved = json.loads((tmp_path / "test_feedback.jsonl").read_text(encoding="utf-8").strip())
    assert saved["run_id"] == record["run_id"]
    assert saved["heading_rating"] == 5
