"""Analyze recorded SDCA Tree external validation runs and feedback.

Usage:
  python scripts/analyze_validation.py --input validation_logs --out VALIDATION_SUMMARY.md
  python scripts/analyze_validation.py --input downloaded_hf_dataset_dir --out VALIDATION_SUMMARY.md

Supports both JSONL files (`test_runs.jsonl`, `test_feedback.jsonl`) and per-run
JSON directories (`runs/**/*.json`, `feedback/**/*.json`) exported from a Hugging Face Dataset.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


def _load_records(root: Path, jsonl_name: str, subdir: str) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    jsonl_path = root / jsonl_name
    if jsonl_path.is_file():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                records.append(json.loads(line))
    sub = root / subdir
    if sub.is_dir():
        for fp in sorted(sub.rglob("*.json")):
            records.append(json.loads(fp.read_text(encoding="utf-8")))
    # Deduplicate by run_id (latest wins)
    dedup: Dict[str, Dict[str, Any]] = {}
    for rec in records:
        rid = rec.get("run_id")
        if rid:
            dedup[rid] = rec
    return list(dedup.values())


def generate_summary(runs: List[Dict[str, Any]], feedbacks: List[Dict[str, Any]]) -> str:
    lines: List[str] = [
        "# SDCA Tree — External Validation Summary",
        "",
        f"- **Total Recorded PDF Runs:** {len(runs)}",
        f"- **Total Feedback Submissions:** {len(feedbacks)}",
    ]

    if runs:
        run_rows = []
        for r in runs:
            prof = r.get("pdf_profile", {})
            t = r.get("sdca_tree", {})
            b = r.get("recursive", {})
            run_rows.append(
                {
                    "run_id": r["run_id"],
                    "source": r.get("source"),
                    "pages": prof.get("page_count", 0),
                    "scanned": prof.get("is_scanned_suspect", False),
                    "tree_chunks": t.get("chunk_count", 0),
                    "tree_mean_tok": t.get("mean_tokens", 0.0),
                    "tree_std_tok": t.get("std_tokens", 0.0),
                    "tree_detached": t.get("detached_headings", 0),
                    "tree_crumb_pct": t.get("breadcrumb_coverage_pct", 0.0),
                    "tree_ms": t.get("runtime_ms", 0.0),
                    "rec_chunks": b.get("chunk_count", 0),
                    "rec_std_tok": b.get("std_tokens", 0.0),
                    "rec_detached": b.get("detached_headings", 0),
                    "status": r.get("status", "ok"),
                }
            )
        df_r = pd.DataFrame(run_rows)
        ok_df = df_r[df_r["status"] == "ok"]
        lines.extend(
            [
                f"- **User-Uploaded PDFs:** {int((df_r['source'] == 'user_upload').sum())} | **Sample PDFs:** {int((df_r['source'] == 'sample_pdf').sum())}",
                f"- **Scanned / Image-Only Suspects:** {int(df_r['scanned'].sum())}",
                f"- **Error Rate:** {100.0 * (df_r['status'] != 'ok').mean():.1f}%",
                "",
                "## Automated Structural Comparison (SDCA Tree vs. Recursive)",
                "",
                "| Metric | SDCA Tree | Recursive |",
                "|---|---:|---:|",
                f"| Mean Chunks / Doc | {ok_df['tree_chunks'].mean():.1f} | {ok_df['rec_chunks'].mean():.1f} |",
                f"| Mean Token Std Dev | {ok_df['tree_std_tok'].mean():.1f} | {ok_df['rec_std_tok'].mean():.1f} |",
                f"| Mean Detached Headings / Doc | {ok_df['tree_detached'].mean():.2f} | {ok_df['rec_detached'].mean():.2f} |",
                f"| Mean Breadcrumb Coverage | {ok_df['tree_crumb_pct'].mean():.1f}% | 0.0% |",
                f"| Median Runtime (ms) | {ok_df['tree_ms'].median():.1f} | — |",
            ]
        )

    if feedbacks:
        df_f = pd.DataFrame(feedbacks)
        lines.extend(["", "## Tester Verdict Breakdown", ""])
        for verdict, cnt in df_f["winner"].value_counts().items():
            pct = 100.0 * cnt / len(df_f)
            lines.append(f"- **{verdict}:** {cnt} ({pct:.1f}%)")

        lines.extend(["", "## Domains Tested", ""])
        for dom, cnt in df_f["domain"].value_counts().items():
            lines.append(f"- **{dom}:** {cnt}")

        tag_counts: Counter = Counter()
        for tags in df_f["failure_tags"]:
            if isinstance(tags, list):
                tag_counts.update(tags)
        if tag_counts:
            lines.extend(["", "## Top Reported Failure Modes", ""])
            for tag, cnt in tag_counts.most_common():
                lines.append(f"- **{tag}:** {cnt}")

        handles = [h for h in df_f["credit_handle"].dropna().tolist() if str(h).strip()]
        if handles:
            lines.extend(["", "## Validators to Credit", "", ", ".join(sorted(set(handles)))])

    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description="Summarize SDCA Tree external validation logs.")
    ap.add_argument("--input", default="validation_logs", help="Directory containing JSONL or HF Dataset runs/feedback.")
    ap.add_argument("--out", default="VALIDATION_SUMMARY.md", help="Output Markdown report path.")
    args = ap.parse_args()

    root = Path(args.input)
    runs = _load_records(root, "test_runs.jsonl", "runs")
    feedbacks = _load_records(root, "test_feedback.jsonl", "feedback")

    report = generate_summary(runs, feedbacks)
    Path(args.out).write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
