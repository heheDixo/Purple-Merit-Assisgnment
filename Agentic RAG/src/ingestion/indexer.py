"""FAISS index builder and loader with BAAI/bge-base-en-v1.5 embeddings.

The BAAI model runs fully locally via sentence-transformers — no API key needed.
Asymmetric retrieval: query prefix improves precision by 5-10% on academic text.
"""

import os
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document
from src.config import (
    EMBEDDING_MODEL,
    EMBEDDING_DEVICE,
    FAISS_INDEX_PATH,
    RETRIEVER_K,
    RETRIEVER_FETCH_K,
    RETRIEVER_LAMBDA,
    RETRIEVER_SCORE_THRESHOLD,
)


def get_embeddings() -> HuggingFaceEmbeddings:
    """
    Load BAAI/bge-base-en-v1.5 embeddings.

    sentence-transformers >= 3.x handles the BGE query prompt internally
    via the model's own prompt template — no manual query_instruction needed.
    """
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": EMBEDDING_DEVICE},
        encode_kwargs={"normalize_embeddings": True},
    )


def build_faiss_index(documents: list[Document]) -> FAISS:
    """
    Embed documents and build a FAISS index, then persist to disk.

    Args:
        documents: Chunked Document objects with full metadata.

    Returns:
        The built FAISS vectorstore.
    """
    print(f"Building FAISS index from {len(documents)} chunks ...")
    print(f"Embedding model: {EMBEDDING_MODEL} (running locally)")

    embeddings = get_embeddings()

    vectorstore = FAISS.from_documents(documents, embeddings)
    vectorstore.save_local(FAISS_INDEX_PATH)

    print(f"FAISS index saved to: {FAISS_INDEX_PATH}")
    return vectorstore


def load_faiss_index() -> FAISS:
    """Load the persisted FAISS index from disk."""
    if not os.path.isdir(FAISS_INDEX_PATH):
        raise FileNotFoundError(
            f"FAISS index not found at {FAISS_INDEX_PATH}. "
            "Run: python scripts/ingest.py"
        )

    embeddings = get_embeddings()
    vectorstore = FAISS.load_local(
        FAISS_INDEX_PATH,
        embeddings,
        allow_dangerous_deserialization=True,
    )
    return vectorstore


def retrieve_with_scores(
    query: str,
    vectorstore: FAISS,
    k: int = RETRIEVER_K,
    fetch_k: int = RETRIEVER_FETCH_K,
    lambda_mult: float = RETRIEVER_LAMBDA,
) -> tuple[list[Document], list[float]]:
    """
    MMR retrieval returning (documents, scores).

    Uses Maximal Marginal Relevance to return diverse, non-redundant results.
    Returns relevance scores in [0, 1] where 1 = most similar.
    """
    # Get scores for abstention threshold check
    scored = vectorstore.similarity_search_with_relevance_scores(query, k=fetch_k)
    if not scored:
        return [], []

    scores = [s for _, s in scored]

    # MMR retrieval for diversity
    docs = vectorstore.max_marginal_relevance_search(
        query,
        k=k,
        fetch_k=fetch_k,
        lambda_mult=lambda_mult,
    )

    return docs, scores


def is_above_threshold(scores: list[float], threshold: float = RETRIEVER_SCORE_THRESHOLD) -> bool:
    """Return True if the top retrieval score exceeds the abstention threshold."""
    if not scores:
        return False
    return max(scores) >= threshold


def deduplicate_docs(docs: list[Document]) -> list[Document]:
    """Remove duplicate chunks by chunk_id."""
    seen = set()
    unique = []
    for doc in docs:
        cid = doc.metadata.get("chunk_id", "")
        if cid not in seen:
            seen.add(cid)
            unique.append(doc)
    return unique


def format_docs_with_ids(docs: list[Document]) -> str:
    """
    Format retrieved docs with chunk IDs for citation tracking.
    The planner references these IDs when generating citations.
    """
    parts = []
    for doc in docs:
        chunk_id = doc.metadata.get("chunk_id", "unknown")
        source_url = doc.metadata.get("source_url", "")
        doc_type = doc.metadata.get("doc_type", doc.metadata.get("document_type", ""))
        section = doc.metadata.get("section", "")

        header = f"[{chunk_id}] | type={doc_type} | section={section} | url={source_url}"
        parts.append(f"{header}\n{doc.page_content}")

    return "\n\n---\n\n".join(parts)
