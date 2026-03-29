# MIT Course Planning Assistant — Agentic RAG

Purple Merit AI/ML Engineer Intern Assessment · Assessment 1

An agentic RAG system that helps MIT students plan courses by reasoning over the EECS course catalog. Every recommendation is grounded in citations, prerequisite chains are traced automatically, and off-topic questions trigger a safe abstention response.

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure LM Studio

Copy `.env.example` to `.env` and start LM Studio with any OpenAI-compatible model:

```bash
cp .env.example .env
# Edit .env if your LM Studio runs on a different port
```

### 3. Scrape MIT catalog data (optional — uses static markdown files if skipped)

```bash
python scripts/scrape.py
```

Fetches course pages from `catalog.mit.edu`, saves HTML to `data/raw/` and cleaned text to `data/processed/`.

### 4. Build the FAISS index

```bash
python scripts/ingest.py
```

Embeds all documents with **BAAI/bge-base-en-v1.5** (downloads locally on first run, ~440 MB) and builds the FAISS index at `faiss_course_index/`.

### 5. Launch the Streamlit UI

```bash
streamlit run app/streamlit_app.py
```

### 6. Run evaluation

```bash
python scripts/evaluate.py
# With RAGAS faithfulness scores:
python scripts/evaluate.py --ragas
```

---

## Architecture

```
START → [Intake] ──────────────────────────────────────────┐
           │                                               │
     (needs clarification?)                           END (clarify)
           │ No
           ▼
    [Catalog Retriever] ─── (score < 0.65) ──→ [Suggest Advisor] → END
           │
           ▼
       [Planner] ◄─────────────────────────────────────────┐
           │                                               │
           ▼                                               │
       [Verifier]                                          │
       ╱         ╲                                         │
  (valid)   (invalid, retries < 3) ────────────────────────┘
     │
     ▼
  [Finalize] → END
```

**6 nodes, 3 conditional edges.** The Planner↔Verifier loop is bounded at **max 3 revisions**.

### Key Design Decisions

| Component | Choice | Reason |
|-----------|--------|--------|
| Embeddings | BAAI/bge-base-en-v1.5 | Outperforms MiniLM on MTEB academic benchmarks; asymmetric query prefix |
| Vector Store | FAISS + MMR | Faster than ChromaDB; diverse retrieval; better for small corpora |
| Retrieval | k=8, fetch_k=20, λ=0.7 | MMR balances relevance + diversity |
| Chunking | CourseCatalogSplitter | Never splits Prereq: lines across chunks |
| Abstention | 3 layers | Score threshold + sufficiency + verifier groundedness |
| Max revisions | 3 | Research shows 3 cycles catch most hallucinations |

---

## 3-Layer Abstention System

**Layer 1 — Score threshold (before LLM):**
If all retrieved documents score below **0.65**, route directly to `suggest_advisor` without any generation.

**Layer 2 — Context sufficiency check (in planner prompt):**
Planner is instructed to say "I don't have that information" if context is insufficient.

**Layer 3 — Verifier groundedness check (programmatic):**
Citation existence + verbatim quote verification. Unsupported claims trigger revision; persistent failures after 3 retries → advisor referral.

---

## Project Structure

```
Agentic RAG/
├── app/
│   └── streamlit_app.py          # Streamlit chat UI
├── src/
│   ├── config.py                 # Model names, thresholds
│   ├── ingestion/
│   │   ├── scraper.py            # MIT catalog scraper (requests + BS4)
│   │   ├── chunker.py            # CourseCatalogSplitter
│   │   └── indexer.py            # FAISS builder + BAAI embeddings
│   ├── models/
│   │   ├── schemas.py            # Pydantic models
│   │   └── graders.py            # Document relevance grader
│   ├── graph/
│   │   ├── state.py              # PlannerState TypedDict
│   │   ├── nodes.py              # 6 node implementations
│   │   ├── edges.py              # 3 conditional routing functions
│   │   └── workflow.py           # StateGraph assembly
│   └── evaluation/
│       ├── runner.py             # Test runner (25 queries)
│       ├── metrics.py            # Citation precision, chain accuracy
│       └── ragas_eval.py         # RAGAS faithfulness integration
├── data/
│   ├── raw/                      # Scraped HTML
│   ├── processed/                # Cleaned text blocks
│   ├── courses/                  # Static markdown course data
│   ├── programs/                 # Degree chart markdown
│   ├── policies/                 # Academic policy markdown
│   └── test_queries.json         # 25 eval queries + ground truth
├── faiss_course_index/           # FAISS index (built by ingest.py)
├── evaluation/
│   ├── results/                  # Evaluation JSON reports
│   └── transcripts/              # Example conversation transcripts
├── scripts/
│   ├── scrape.py                 # Run MIT catalog scraper
│   ├── ingest.py                 # Build FAISS index
│   └── evaluate.py               # Run evaluation suite
├── requirements.txt
├── .env.example
├── README.md
├── WRITEUP.md
└── SOURCES.md
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_BASE_URL` | `http://localhost:1234/v1` | LM Studio API endpoint |
| `LLM_MODEL` | `local-model` | Model name in LM Studio |
| `LLM_API_KEY` | `lm-studio` | LM Studio API key (any string) |
| `EMBEDDING_MODEL` | `BAAI/bge-base-en-v1.5` | HuggingFace embedding model |
| `EMBEDDING_DEVICE` | `cpu` | `cpu` or `cuda` |

---

## Evaluation Targets

| Metric | Target |
|--------|--------|
| Faithfulness (RAGAS) | > 0.85 |
| Abstention accuracy | 100% |
| Citation precision | > 0.80 |
| Structured format rate | > 0.90 |
