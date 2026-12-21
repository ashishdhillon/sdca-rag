"""Drop-in LangChain integration example using SDCATextSplitter.

Install: pip install "sdca-rag[langchain]"
"""
import sys
from sdca import SDCATextSplitter

pdf_path = sys.argv[1] if len(sys.argv) > 1 else "sample.pdf"
splitter = SDCATextSplitter(target_tokens=300)
docs = splitter.load_and_split_pdf(pdf_path)

for i, doc in enumerate(docs[:5], 1):
    print(f"[{i}] section={doc.metadata.get('section_path_str')} | {doc.page_content[:90]}...")
