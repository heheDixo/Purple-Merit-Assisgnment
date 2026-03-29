import os
from dotenv import load_dotenv

load_dotenv()

# ── LLM Provider ──────────────────────────────────────────────────────────────
# Set LLM_PROVIDER in .env to switch between backends:
#   "lmstudio"  — local LM Studio (default, requires running LM Studio)
#   "groq"      — Groq cloud API (free tier, fast; set GROQ_API_KEY)
#   "openai"    — OpenAI API (set OPENAI_API_KEY)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "lmstudio")

# LM Studio (OpenAI-compatible local API)
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:1234/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "local-model")
LLM_API_KEY = os.getenv("LLM_API_KEY", "lm-studio")

# Groq
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

# OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# ── Embeddings ────────────────────────────────────────────────────────────────
# BAAI/bge-base-en-v1.5 runs fully locally via sentence-transformers — no API key needed
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")

# ── Paths ──────────────────────────────────────────────────────────────────────
FAISS_INDEX_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "faiss_course_index")

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DATA_RAW_DIR = os.path.join(DATA_DIR, "raw")
DATA_PROCESSED_DIR = os.path.join(DATA_DIR, "processed")

# ── Chunking ───────────────────────────────────────────────────────────────────
CHUNK_SIZE = 700
CHUNK_OVERLAP = 120

# ── Retriever ──────────────────────────────────────────────────────────────────
RETRIEVER_SCORE_THRESHOLD = 0.30   # Below this → route to suggest_advisor (FAISS euclidean scoring range is lower than cosine)
RETRIEVER_K = 8
RETRIEVER_FETCH_K = 20
RETRIEVER_LAMBDA = 0.7

# ── Verification ───────────────────────────────────────────────────────────────
MAX_REVISIONS = 3
