"""Parity, fixture integrity, and privacy checks for web/index.html in sdca-rag."""
import csv
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import ast

def _load_structure_constants():
    tree = ast.parse((Path(__file__).resolve().parent.parent / "src" / "sdca" / "structure.py").read_text(encoding="utf-8"))
    titles = set()
    pattern = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == "CANONICAL_SECTION_TITLES":
                titles = ast.literal_eval(node.value)
            elif node.targets[0].id == "NUMBERED_HEADING_PATTERN" and isinstance(node.value, ast.Call):
                pattern = re.compile(ast.literal_eval(node.value.args[0]), re.IGNORECASE)
    return titles, pattern

CANONICAL_SECTION_TITLES, NUMBERED_HEADING_PATTERN = _load_structure_constants()

ROOT = Path(__file__).resolve().parent.parent
WEB_HTML = ROOT / "web" / "index.html"
README_MD = ROOT / "README.md"


def _extract_engine_js() -> str:
    html = WEB_HTML.read_text(encoding="utf-8")
    m = re.search(
        r"/\* SDCA_ENGINE_START \*/(.*?)/\* SDCA_ENGINE_END \*/",
        html,
        re.DOTALL,
    )
    assert m, "Could not locate SDCA_ENGINE markers in web/index.html"
    return m.group(1)


def test_web_embedded_csv_fixtures_and_heading_parity():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available in PATH")

    headings = [
        "Abstract",
        "1. Introduction",
        "ITEM 8. FINANCIAL STATEMENTS",
        "Section 4.2 Payment Terms",
        "Article 1. Definitions",
        "Methodology",
        "This is an ordinary body sentence without a numbered prefix.",
    ]

    runner = (
        _extract_engine_js()
        + "\n"
        + "const headings = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
        + "const S = globalThis.SdcaWeb;\n"
        + "process.stdout.write(JSON.stringify({\n"
        + "  counts: {\n"
        + "    qasper_tree: S.DATASETS.qasper_tree.length,\n"
        + "    results_v3: S.DATASETS.results_v3.length,\n"
        + "    qasper_dense: S.DATASETS.qasper_dense.length,\n"
        + "    qasper_b1500: S.DATASETS.qasper_b1500.length,\n"
        + "    multi_domain: S.DATASETS.multi_domain.length\n"
        + "  },\n"
        + "  heading_flags: headings.map(h => S.isHeading(h)),\n"
        + "  sample_chunks: S.sdcaChunkText('1. Introduction\\n\\nHello world.\\n\\n2. Results\\n\\nAll passed.', 50, true)\n"
        + "}));\n"
    )
    proc = subprocess.run([node, "-e", runner], input=json.dumps(headings), text=True, capture_output=True, check=True)
    res = json.loads(proc.stdout)

    def csv_len(rel):
        with open(ROOT / rel, encoding="utf-8") as fh:
            return sum(1 for _ in csv.DictReader(fh))

    assert res["counts"]["qasper_tree"] == csv_len("experiments/qasper_dev_tree/experiment_summary.csv")
    assert res["counts"]["results_v3"] == csv_len("experiments/results_v3/experiment_summary.csv")
    assert res["counts"]["qasper_dense"] == csv_len("experiments/qasper_dev_dense/experiment_summary.csv")
    assert res["counts"]["qasper_b1500"] == csv_len("experiments/qasper_dev_b1500/experiment_summary.csv")
    assert res["counts"]["multi_domain"] == csv_len("experiments/multi_domain_results.csv")

    py_flags = [
        (h.strip().lower() in CANONICAL_SECTION_TITLES or bool(NUMBERED_HEADING_PATTERN.match(h.strip())))
        for h in headings
    ]
    assert res["heading_flags"] == py_flags
    assert len(res["sample_chunks"]) == 2
    assert res["sample_chunks"][0]["section"] == "1. Introduction"
    assert res["sample_chunks"][1]["section"] == "2. Results"


def test_web_privacy_and_copy_rules():
    html = WEB_HTML.read_text(encoding="utf-8")
    readme = README_MD.read_text(encoding="utf-8")

    assert not re.search(r"<script[^>]+src=", html, re.IGNORECASE)
    assert not re.search(r"<link[^>]+href=", html, re.IGNORECASE)
    assert "fetch(" not in html
    assert "XMLHttpRequest" not in html
    assert "sendBeacon" not in html

    privacy_line = "Runs locally in your browser; nothing is sent anywhere."
    assert privacy_line in html
    assert privacy_line in readme
    assert "https://ashishdhillon.github.io/sdca-rag/" in readme
    assert "<fieldset>" in html and "<legend>" in html
    assert 'aria-live="polite"' in html

    for pat in [r"\bexpert\b", r"\bspecialist\b", r"\bcertified\b", r"\bauthority\b", r"\bcompliant\b", r"nightowlschool"]:
        assert not re.search(pat, html, re.IGNORECASE), f"Forbidden term {pat!r} in web/index.html"
