# Multi-Agent E-commerce Support Resolution Agent

Assessment 2 — Purple Merit AI/ML Engineer Intern

A 4-agent CrewAI system that resolves e-commerce customer support tickets using real scraped policy documents, FAISS vector search, and 3-layer hallucination controls.

## Tech Stack

| Component | Choice |
|-----------|--------|
| Framework | CrewAI (sequential multi-agent) |
| LLM | LM Studio (local, OpenAI-compatible) |
| Embeddings | BAAI/bge-base-en-v1.5 (local, HuggingFace) |
| Vector Store | FAISS with MMR retrieval |
| UI | Streamlit |

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env — set LLM_MODEL to your LM Studio model name
```

### 3. Start LM Studio

- Open LM Studio, load your preferred model (e.g., Mistral-7B, Llama-3-8B)
- Start the local server on `http://localhost:1234`

### 4. Scrape e-commerce policies

```bash
python scripts/scrape.py
```

This fetches policy pages from Amazon, eBay, and Walmart and saves them to `data/processed/`.

### 5. Build the FAISS index

```bash
python scripts/ingest.py
```

Downloads BAAI/bge-base-en-v1.5 (first run only) and builds the vector index.

### 6. Launch the Streamlit UI

```bash
streamlit run app/streamlit_app.py
```

Open `http://localhost:8501` in your browser.

### 7. Run evaluation

```bash
python scripts/evaluate.py
```

Runs all 20 test tickets and saves results + RAGAS scores to `evaluation/results/`.

## Project Structure

```
Multiagent/
├── app/streamlit_app.py          # Streamlit UI
├── src/
│   ├── config.py                 # LLM/FAISS/retrieval config
│   ├── ingestion/
│   │   ├── scraper.py            # E-commerce policy scraper
│   │   ├── chunker.py            # Policy-boundary aware chunker
│   │   └── indexer.py            # FAISS builder + BAAI embeddings
│   ├── models/schemas.py         # All Pydantic models
│   ├── agents.py                 # 4 CrewAI agents
│   ├── tasks.py                  # CrewAI task definitions
│   ├── crew.py                   # Orchestrator + compliance loop
│   ├── tools.py                  # PolicySearchTool, CitationVerifierTool
│   ├── prompts.py                # System prompts per agent
│   └── evaluation/
│       ├── runner.py             # Evaluation runner
│       ├── metrics.py            # Custom metrics
│       └── ragas_eval.py         # RAGAS integration
├── data/
│   ├── raw/                      # Scraped HTML
│   ├── processed/                # Cleaned policy markdown
│   └── test_tickets.json         # 20 test tickets + ground truth
├── faiss_policy_index/           # Persisted FAISS index
├── evaluation/
│   ├── results/                  # Evaluation reports
│   └── example_runs/             # 3 full example runs
├── scripts/
│   ├── scrape.py
│   ├── ingest.py
│   └── evaluate.py
├── README.md
├── WRITEUP.md
└── SOURCES.md
```

## Agent Pipeline

```
Ticket + Order Context
        │
        ▼
[1] Triage Agent          → classify issue type, confidence, clarifying questions
        │
        ▼
[2] Policy Retriever      → FAISS MMR search, score threshold gate, [chunk_id]: text
        │
        ▼
[3] Resolution Writer     → ResolutionOutput JSON (citations with verbatim text)
        │
        ▼
[4] Compliance Agent      → programmatic + LLM checks → PASS / REWRITE (×3) / ESCALATE
        │
        ▼
Structured Resolution Output
```

## Anti-Hallucination Controls

1. **Score threshold (retrieval):** Skip generation if max similarity < 0.65
2. **Evidence-only prompt:** Writer forbidden from using external knowledge
3. **Programmatic checks:** chunk_id existence + verbatim text matching (deterministic)

## Configuration

Edit `src/config.py` or set environment variables in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_BASE_URL` | `http://localhost:1234/v1` | LM Studio API endpoint |
| `LLM_MODEL` | `local-model` | Model name in LM Studio |
| `RETRIEVER_SCORE_THRESHOLD` | `0.65` | Min similarity to proceed |
| `MAX_REVISIONS` | `3` | Max compliance rewrite iterations |
