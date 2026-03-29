import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ingestion.chunker import (
    CourseCatalogSplitter,
    load_processed_documents,
    load_markdown_documents,
)
from src.ingestion.indexer import build_faiss_index
from src.config import DATA_PROCESSED_DIR


def main():
    print("=" * 60)
    print("MIT Course Catalog — Ingestion Pipeline")
    print("=" * 60)
    print()


    print("[1/3] Loading documents...")

    processed_docs = load_processed_documents(DATA_PROCESSED_DIR)
    if processed_docs:
        print(f"  Found {len(processed_docs)} processed scraped files in data/processed/")
        documents = processed_docs
    else:
        print("  No scraped data found — using static markdown files from data/")
        documents = load_markdown_documents()

    if not documents:
        print("  ERROR: No documents found. Run scripts/scrape.py first, or add markdown files to data/")
        sys.exit(1)

    doc_types: dict[str, int] = {}
    for d in documents:
        t = d.metadata.get("doc_type", d.metadata.get("document_type", "unknown"))
        doc_types[t] = doc_types.get(t, 0) + 1

    total_words = sum(len(d.page_content.split()) for d in documents)
    print(f"  Types: {doc_types}")
    print(f"  Total words: {total_words:,}")


    print()
    print("[2/3] Chunking (CourseCatalogSplitter)...")

    splitter = CourseCatalogSplitter()
    chunks = splitter.split_documents(documents)

    print(f"  {len(documents)} documents → {len(chunks)} chunks")


    if chunks:
        sample = chunks[0]
        print(f"  Sample chunk: [{sample.metadata.get('chunk_id', 'N/A')}]")
        print(f"    doc_type: {sample.metadata.get('doc_type', '')}")
        print(f"    course_id: {sample.metadata.get('course_id', '')}")
        print(f"    section: {sample.metadata.get('section', '')}")
        print(f"    content preview: {sample.page_content[:80]}...")


    print()
    print("[3/3] Building FAISS index (BAAI/bge-base-en-v1.5 embeddings, running locally)...")
    print("  This may take a few minutes on first run — downloading the model if needed.")

    vectorstore = build_faiss_index(chunks)

    print()
    print("=" * 60)
    print("Ingestion complete!")
    print(f"  Documents: {len(documents)}")
    print(f"  Chunks:    {len(chunks)}")
    print(f"  Words:     {total_words:,}")
    print()
    print("Next step: streamlit run app/streamlit_app.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
