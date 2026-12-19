# External Validation Guide — SDCA Tree (`sdca-rag`)

**Validation Window:** December 22, 2026 – January 20, 2027  
**Goal:** Stress-test **SDCA Tree** (`sdca-rag` v0.1.2) on real-world, born-digital PDFs across diverse industries so we can measure where deterministic typography/hierarchy chunking beats naive baselines—and where it breaks.

Every validation report and reproducible edge case directly shapes **v0.2** and our public **External Validation Report** (published January 20, 2027).

---

## 1. Three Ways to Test (Takes 3–5 Minutes)

1. **Live PDF Sandbox (Fastest — Zero Setup):** Open our Hugging Face Space (linked in `README.md`), upload any born-digital PDF (up to 10 MB / 30 pages) or pick one of the built-in samples, compare **SDCA Tree** vs. **LangChain Recursive** side-by-side, and submit the 10-second feedback card right below the results.
2. **Browser Text & Benchmark Explorer (Zero Backend):** Visit [ashishdhillon.github.io/sdca-rag](https://ashishdhillon.github.io/sdca-rag/) to test text-level structure chunking and inspect the Qasper benchmark locally in your browser.
3. **Private / Confidential PDFs (Local or Colab):** Never upload sensitive documents to a public Space. Instead, run `pip install sdca-rag` locally or open [`notebooks/sdca_tree_validation.ipynb`](notebooks/sdca_tree_validation.ipynb) in Google Colab, run the side-by-side check, and share only the anonymous metrics summary (no document text).

---

## 2. Six Target Use Cases to Test

Pick whichever PDF archetype matches your real work—we want **both** sweet spots and hard edge cases:

| # | Document Archetype | What to Check |
|---|---|---|
| **1** | **Financial & Annual Reports** (SEC 10-K, SEBI / Indian Annual Reports, earnings releases) | Do multi-year financial tables stay intact with headers and year labels, or do rows split mid-table? |
| **2** | **Legal Contracts & Policy Docs** (SaaS MSA, Privacy Policies, DPDP Act / Government Gazettes) | Do nested clauses (`Section 4.2(b)`) keep parent section breadcrumbs with zero orphaned headings? |
| **3** | **2-Column Academic Papers** (arXiv, IEEE, Springer) | Does reading order survive two-column layouts, and do result tables/captions stay with surrounding text? |
| **4** | **Technical Manuals & Enterprise SOPs** (API guides, runbooks, handbooks) | Do numbered step-by-step procedures stay coherent within ~300–600 tokens without cutting steps in half? |
| **5** | **Audit & Compliance Reports** (heavy headers, footers, footnotes) | Do repeating page headers/footers or footnotes bleed into chunks or trigger false headings? |
| **6** | **Boundary / Negative Test** (scanned PDFs, slide decks, brochures) | *Expected scope:* SDCA Tree targets **born-digital PDFs only (no OCR)**. Check whether it warns clearly instead of failing silently. |

---

## 3. Pass / Fail Evaluation Rubric

Inspect 3–5 chunks from **SDCA Tree** vs. **Recursive** on the same PDF and check four concrete signals:

1. **Table Integrity:** Are rows, column headers, and numeric units kept together?
2. **Heading-to-Body Binding:** Are section titles attached to their content (0 orphaned headings)?
3. **Breadcrumb Accuracy:** Does `section_path_str` reflect the real document hierarchy (e.g., `Article 4 > 4.2 Payment Terms`)?
4. **Chunk Size Coherence:** Are chunks comfortably sized (~120–420 tokens) without tiny 15-token fragments or bloated 900-token walls?

---

## 4. How to Submit Your Feedback

- **Inside the Live PDF Demo:** Click **Submit Feedback** right below the side-by-side diff (automatically links your ratings to anonymous structural metrics).
- **On GitHub:** Open the **Issues** tab and choose either **External Validation Report** or **Layout / Chunking Edge Case**, or post your anonymous metrics summary in the pinned **External Validation Mega-Thread** under **Discussions**.

---

## 5. Privacy & Contributor Credit

- **Privacy:** The live PDF demo processes uploaded PDFs strictly in memory and discards them immediately. When telemetry is enabled (opt-out toggle provided), we record **only anonymous structural metrics** (chunk counts, token stats, detached headings, runtime) and your explicit feedback—never PDF bytes, filenames, or extracted text.
- **Credit:** Every tester who submits a validation report or reproducible edge case (with an optional GitHub/LinkedIn handle) will be credited in [`ACKNOWLEDGMENTS.md`](ACKNOWLEDGMENTS.md), the `v0.2` release notes, and our January 20 public validation summary.
