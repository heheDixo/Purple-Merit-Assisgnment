import os
from dotenv import load_dotenv

load_dotenv()

# Groq API (groq.com) — set GROQ_API_KEY in your .env file
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY", "")

# Embeddings (runs fully locally via sentence-transformers)
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")
BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

# FAISS index
FAISS_INDEX_PATH = os.getenv("FAISS_INDEX_PATH", "./faiss_policy_index")

# Retrieval
RETRIEVER_SCORE_THRESHOLD = float(os.getenv("RETRIEVER_SCORE_THRESHOLD", "0.65"))
RETRIEVER_K = 8
RETRIEVER_FETCH_K = 20
RETRIEVER_LAMBDA = 0.7

# Compliance / hallucination control
MAX_REVISIONS = int(os.getenv("MAX_REVISIONS", "3"))

# Data paths
DATA_RAW_DIR = "./data/raw"
DATA_PROCESSED_DIR = "./data/processed"
TEST_TICKETS_PATH = "./data/test_tickets.json"

# Valid issue types
ISSUE_TYPES = ["refund", "shipping", "payment", "promo", "fraud", "cancellation", "other"]

# Policy categories (maps to issue types)
POLICY_CATEGORY_MAP = {
    "refund": "returns",
    "cancellation": "cancellations",
    "shipping": "shipping",
    "promo": "promotions",
    "fraud": "disputes",
    "payment": "disputes",
    "other": "returns",
}
