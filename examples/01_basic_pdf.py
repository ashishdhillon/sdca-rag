"""Minimal 5-line example: chunk any PDF or Markdown text with SDCA Tree."""
import sys
from sdca import chunk_document, chunk_text

if len(sys.argv) > 1:
    chunks = chunk_document(sys.argv[1], target_tokens=300)
else:
    sample = (
        "1. Payment Terms\n\nInvoices are payable within 30 days.\n\n"
        "2. Limitation of Liability\n\nTotal liability is capped at 12 months of fees."
    )
    chunks = chunk_text(sample, target_tokens=100)

for i, chunk in enumerate(chunks, 1):
    print(f"[{i}] {chunk.section} ({chunk.token_count} tok) -> {chunk.text[:80]}...")
