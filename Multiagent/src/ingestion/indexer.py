"""
FAISS index builder using BAAI/bge-base-en-v1.5 embeddings.
Persists the index to disk; loads it for retrieval with MMR search.
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional

from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceBgeEmbeddings

from src.config import (
    EMBEDDING_MODEL,
    BGE_QUERY_INSTRUCTION,
    FAISS_INDEX_PATH,
    RETRIEVER_K,
    RETRIEVER_FETCH_K,
    RETRIEVER_LAMBDA,
    RETRIEVER_SCORE_THRESHOLD,
    DATA_PROCESSED_DIR,
)
from src.ingestion.chunker import chunk_all_documents, PolicyChunk
from src.models.schemas import RetrievedChunk, PolicySearchResult

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Embeddings (singleton)
# ---------------------------------------------------------------------------

_embeddings: Optional[HuggingFaceBgeEmbeddings] = None


def get_embeddings() -> HuggingFaceBgeEmbeddings:
    global _embeddings
    if _embeddings is None:
        log.info(f"Loading embedding model: {EMBEDDING_MODEL}")
        _embeddings = HuggingFaceBgeEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
            query_instruction=BGE_QUERY_INSTRUCTION,
        )
    return _embeddings


# ---------------------------------------------------------------------------
# Index building
# ---------------------------------------------------------------------------

def chunks_to_documents(chunks: list[PolicyChunk]) -> list[Document]:
    """Convert PolicyChunk list to LangChain Documents."""
    docs = []
    for chunk in chunks:
        doc = Document(
            page_content=chunk.text,
            metadata={
                "chunk_id": chunk.chunk_id,
                "company": chunk.company,
                "policy_category": chunk.policy_category,
                "section": chunk.section,
                "region": chunk.region,
                "source_url": chunk.source_url,
                "doc_type": chunk.doc_type,
            },
        )
        docs.append(doc)
    return docs


def build_index(processed_dir: str = DATA_PROCESSED_DIR, index_path: str = FAISS_INDEX_PATH) -> FAISS:
    """Chunk all processed policy docs and build a FAISS index."""
    log.info(f"Building FAISS index from: {processed_dir}")
    chunks = chunk_all_documents(Path(processed_dir))
    if not chunks:
        raise ValueError(f"No chunks found in {processed_dir}. Run scraper first.")

    log.info(f"Total chunks: {len(chunks)}")
    docs = chunks_to_documents(chunks)
    embeddings = get_embeddings()

    vectorstore = FAISS.from_documents(docs, embeddings)
    vectorstore.save_local(index_path)
    log.info(f"FAISS index saved to: {index_path}")

    # Save chunk metadata separately for citation verification
    meta_path = Path(index_path) / "chunk_metadata.json"
    metadata = {c.chunk_id: {"text": c.text, "source_url": c.source_url, "section": c.section, "company": c.company} for c in chunks}
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    log.info(f"Chunk metadata saved to: {meta_path}")

    return vectorstore


# ---------------------------------------------------------------------------
# Index loading
# ---------------------------------------------------------------------------

_vectorstore: Optional[FAISS] = None
_chunk_metadata: Optional[dict] = None


def load_index(index_path: str = FAISS_INDEX_PATH) -> FAISS:
    global _vectorstore
    if _vectorstore is None:
        log.info(f"Loading FAISS index from: {index_path}")
        embeddings = get_embeddings()
        _vectorstore = FAISS.load_local(index_path, embeddings, allow_dangerous_deserialization=True)
    return _vectorstore


def load_chunk_metadata(index_path: str = FAISS_INDEX_PATH) -> dict:
    global _chunk_metadata
    if _chunk_metadata is None:
        meta_path = Path(index_path) / "chunk_metadata.json"
        if meta_path.exists():
            _chunk_metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        else:
            _chunk_metadata = {}
    return _chunk_metadata


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------

def retrieve_policy(
    query: str,
    policy_category: Optional[str] = None,
    region: Optional[str] = None,
    index_path: str = FAISS_INDEX_PATH,
) -> PolicySearchResult:
    """
    MMR retrieval from FAISS with optional metadata filtering.
    Returns PolicySearchResult with below_threshold flag.
    """
    vectorstore = load_index(index_path)

    # Build metadata filter
    filter_dict: Optional[dict] = None
    if policy_category and region:
        filter_dict = {"policy_category": policy_category, "region": region}
    elif policy_category:
        filter_dict = {"policy_category": policy_category}
    elif region:
        filter_dict = {"region": region}

    # Use similarity_search_with_score for score-gating, then MMR for diversity
    # Step 1: score gate check
    score_docs = vectorstore.similarity_search_with_score(
        query, k=RETRIEVER_FETCH_K, filter=filter_dict
    )

    if not score_docs:
        # Try without filter if no results
        score_docs = vectorstore.similarity_search_with_score(query, k=RETRIEVER_FETCH_K)

    if not score_docs:
        return PolicySearchResult(chunks=[], max_score=0.0, below_threshold=True)

    # FAISS returns L2 distance; convert to cosine-like score (lower = better for L2)
    # We use 1 - (distance / 2) as a proxy for cosine similarity when embeddings are normalized
    max_score = max(1.0 - (d / 2.0) for _, d in score_docs)
    below_threshold = max_score < RETRIEVER_SCORE_THRESHOLD

    # Step 2: MMR retrieval for diverse results
    mmr_docs = vectorstore.max_marginal_relevance_search(
        query,
        k=RETRIEVER_K,
        fetch_k=RETRIEVER_FETCH_K,
        lambda_mult=RETRIEVER_LAMBDA,
        filter=filter_dict,
    )

    if not mmr_docs and filter_dict:
        mmr_docs = vectorstore.max_marginal_relevance_search(
            query, k=RETRIEVER_K, fetch_k=RETRIEVER_FETCH_K, lambda_mult=RETRIEVER_LAMBDA
        )

    chunks = []
    seen_ids = set()
    for doc in mmr_docs:
        cid = doc.metadata.get("chunk_id", "")
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        chunks.append(
            RetrievedChunk(
                chunk_id=cid,
                company=doc.metadata.get("company", ""),
                policy_category=doc.metadata.get("policy_category", ""),
                section=doc.metadata.get("section", ""),
                region=doc.metadata.get("region", "US"),
                source_url=doc.metadata.get("source_url", ""),
                doc_type=doc.metadata.get("doc_type", "policy"),
                text=doc.page_content,
                score=max_score,
            )
        )

    return PolicySearchResult(chunks=chunks, max_score=max_score, below_threshold=below_threshold)


def format_chunks_for_agent(result: PolicySearchResult) -> str:
    """Format retrieved chunks as [chunk_id]: text blocks for agent consumption."""
    if not result.chunks:
        return "No relevant policy documents found."
    lines = []
    for chunk in result.chunks:
        lines.append(f"[{chunk.chunk_id}]: {chunk.text}\n")
    return "\n---\n".join(lines)
