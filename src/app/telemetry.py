"""Privacy-safe telemetry & feedback recording for the SDCA Tree external validation demo.

Strictly lives in the demo layer (`src/app/`) — NEVER imported by core `sdca` library code.
Guarantees:
  - Zero PDF bytes, zero filenames, and zero extracted text are ever stored.
  - Records only anonymous structural metrics (`test_runs`) linked by `run_id` (UUID4)
    to explicit tester ratings (`test_feedback`).
  - Supports three persistence targets (all optional, non-blocking):
      1. Local JSONL (`validation_logs/test_runs.jsonl`, `validation_logs/test_feedback.jsonl`)
      2. Private Hugging Face Dataset repo (`HF_DATASET_REPO` + `HF_TOKEN` env vars)
         writing concurrency-safe per-run JSON files under `runs/` and `feedback/`.
      3. Optional HTTP webhook / Google Sheets Apps Script (`VALIDATION_WEBHOOK_URL`).
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence

import numpy as np

if TYPE_CHECKING:
    from src.baselines.models import Chunk
    from src.extraction.models import Document

DEFAULT_LOG_DIR = Path(__file__).resolve().parent.parent.parent / "validation_logs"

_HEADING_ONLY_RE = re.compile(
    r"^\s*(?:(?:\d+(?:\.\d+)*|[IVXLCDM]+|[A-Z])[.\s]+)?[A-Za-z][^\n]{1,90}\s*$"
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def count_detached_headings(chunks: Sequence[Chunk]) -> int:
    """Counts chunks that appear to contain only an orphaned heading (<= 15 tokens, 1 line)."""
    detached = 0
    for c in chunks:
        text = (c.text or "").strip()
        if not text:
            continue
        if c.token_count <= 15 and "\n" not in text and _HEADING_ONLY_RE.match(text):
            detached += 1
    return detached


def summarize_chunks_metrics(chunks: Sequence[Chunk], runtime_ms: float) -> Dict[str, Any]:
    """Computes privacy-safe structural statistics for a list of chunks."""
    if not chunks:
        return {
            "chunk_count": 0,
            "mean_tokens": 0.0,
            "std_tokens": 0.0,
            "min_tokens": 0,
            "max_tokens": 0,
            "detached_headings": 0,
            "breadcrumb_coverage_pct": 0.0,
            "runtime_ms": round(float(runtime_ms), 2),
        }

    tokens = [int(c.token_count) for c in chunks]
    with_crumbs = sum(
        1
        for c in chunks
        if (c.metadata or {}).get("section_path_str") or (c.section or "").strip()
    )
    return {
        "chunk_count": len(chunks),
        "mean_tokens": round(float(np.mean(tokens)), 2),
        "std_tokens": round(float(np.std(tokens)), 2),
        "min_tokens": int(min(tokens)),
        "max_tokens": int(max(tokens)),
        "detached_headings": count_detached_headings(chunks),
        "breadcrumb_coverage_pct": round(100.0 * with_crumbs / len(chunks), 1),
        "runtime_ms": round(float(runtime_ms), 2),
    }


def build_run_record(
    doc: Document,
    source: str,
    file_size_bytes: int,
    tree_chunks: Sequence[Chunk],
    tree_runtime_ms: float,
    recursive_chunks: Sequence[Chunk],
    recursive_runtime_ms: float,
    status: str = "ok",
    error_type: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Constructs a strictly anonymous test-run record (zero PDF bytes, filenames, or text)."""
    total_chars = sum(
        len(b.text or "") for p in doc.pages for b in p.blocks
    )
    avg_chars = round(total_chars / max(doc.page_count, 1), 1)
    return {
        "record_type": "test_run",
        "run_id": run_id or str(uuid.uuid4()),
        "timestamp_utc": _utc_now_iso(),
        "source": "sample_pdf" if source == "sample_pdf" else "user_upload",
        "pdf_profile": {
            "page_count": int(doc.page_count),
            "file_size_kb": round(file_size_bytes / 1024.0, 1),
            "avg_chars_per_page": avg_chars,
            "is_scanned_suspect": avg_chars < 50.0,
        },
        "sdca_tree": summarize_chunks_metrics(tree_chunks, tree_runtime_ms),
        "recursive": summarize_chunks_metrics(recursive_chunks, recursive_runtime_ms),
        "status": status,
        "error_type": error_type,
    }


def build_feedback_record(
    run_id: str,
    domain: str,
    winner: str,
    table_rating: str,
    heading_rating: int,
    failure_tags: Sequence[str],
    notes: str = "",
    credit_handle: str = "",
) -> Dict[str, Any]:
    """Constructs a structured tester feedback record linked to a run_id."""
    return {
        "record_type": "test_feedback",
        "run_id": run_id,
        "timestamp_utc": _utc_now_iso(),
        "domain": domain,
        "winner": winner,
        "table_rating": table_rating,
        "heading_rating": int(heading_rating),
        "failure_tags": list(failure_tags),
        "notes": (notes or "").strip()[:1000],
        "credit_handle": (credit_handle or "").strip()[:80],
    }


def format_metrics_markdown(run_record: Dict[str, Any]) -> str:
    """Formats a copy-pasteable anonymous summary for GitHub Issues / Discussions."""
    prof = run_record["pdf_profile"]
    t = run_record["sdca_tree"]
    r = run_record["recursive"]
    return (
        f"Pages: {prof['page_count']} | "
        f"SDCA Tree: {t['chunk_count']} chunks (mean {t['mean_tokens']} tok, std {t['std_tokens']}, "
        f"detached {t['detached_headings']}, breadcrumbs {t['breadcrumb_coverage_pct']}%, {t['runtime_ms']} ms) vs "
        f"Recursive: {r['chunk_count']} chunks (mean {r['mean_tokens']} tok, std {r['std_tokens']}, "
        f"detached {r['detached_headings']}, {r['runtime_ms']} ms) | run_id: `{run_record['run_id'][:8]}`"
    )


def _persist_local(record: Dict[str, Any], filename: str, log_dir: Path = DEFAULT_LOG_DIR) -> bool:
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        out = log_dir / filename
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False


def _persist_hf_dataset(record: Dict[str, Any], subdir: str) -> bool:
    repo_id = os.environ.get("HF_DATASET_REPO", "").strip()
    token = os.environ.get("HF_TOKEN", "").strip()
    if not repo_id or not token:
        return False
    try:
        from huggingface_hub import HfApi

        date_prefix = record["timestamp_utc"][:10]
        run_id = record["run_id"]
        path_in_repo = f"{subdir}/{date_prefix}/{run_id}.json"
        payload = json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8")
        HfApi(token=token).upload_file(
            path_or_fileobj=payload,
            path_in_repo=path_in_repo,
            repo_id=repo_id,
            repo_type="dataset",
            commit_message=f"log {subdir}: {run_id[:8]}",
        )
        return True
    except Exception:
        return False


def _persist_webhook(record: Dict[str, Any]) -> bool:
    url = os.environ.get("VALIDATION_WEBHOOK_URL", "").strip()
    if not url:
        return False
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(record, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=3):
            return True
    except Exception:
        return False


def persist_run(record: Dict[str, Any], enabled: bool = True, log_dir: Path = DEFAULT_LOG_DIR) -> Dict[str, bool]:
    """Safely persists a test_run record across configured backends."""
    if not enabled:
        return {"local": False, "hf_dataset": False, "webhook": False}
    return {
        "local": _persist_local(record, "test_runs.jsonl", log_dir=log_dir),
        "hf_dataset": _persist_hf_dataset(record, "runs"),
        "webhook": _persist_webhook(record),
    }


def persist_feedback(record: Dict[str, Any], log_dir: Path = DEFAULT_LOG_DIR) -> Dict[str, bool]:
    """Safely persists an explicit user feedback record across configured backends."""
    return {
        "local": _persist_local(record, "test_feedback.jsonl", log_dir=log_dir),
        "hf_dataset": _persist_hf_dataset(record, "feedback"),
        "webhook": _persist_webhook(record),
    }
