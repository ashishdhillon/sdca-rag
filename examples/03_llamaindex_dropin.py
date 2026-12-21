"""Drop-in LlamaIndex integration example using SDCANodeParser.

Install: pip install "sdca-rag[llamaindex]"
"""
import sys
from sdca import SDCANodeParser

pdf_path = sys.argv[1] if len(sys.argv) > 1 else "sample.pdf"
parser = SDCANodeParser(target_tokens=300)
nodes = parser.get_nodes_from_pdf(pdf_path)

for i, node in enumerate(nodes[:5], 1):
    print(f"[{i}] section={node.metadata.get('section_path_str')} | {node.text[:90]}...")
