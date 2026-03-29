import json
import logging
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)


def build_ragas_dataset(results: list[dict], retrieved_chunks_map: dict) -> Optional[object]:
    try:
        from datasets import Dataset
    except ImportError:
        log.warning("datasets package not installed. Run: pip install datasets")
        return None

    rows = []
    for result in results:
        ticket_id = result.get("ticket_id", "")
        question = result.get("ticket_text", "")
        answer = result.get("rationale", "") + "\n" + result.get("customer_response_draft", "")
        contexts = retrieved_chunks_map.get(ticket_id, [])
        ground_truth = result.get("expected_behavior", "")

        rows.append({
            "question": question,
            "answer": answer,
            "contexts": contexts if contexts else ["No context available"],
            "ground_truth": ground_truth,
        })

    if not rows:
        return None

    return Dataset.from_list(rows)


def run_ragas_evaluation(results: list[dict], retrieved_chunks_map: dict) -> Optional[dict]:
    try:
        from ragas import evaluate
        from ragas.metrics import Faithfulness, FactualCorrectness, LLMContextRecall
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings
        from src.config import LLM_BASE_URL, LLM_MODEL, LLM_API_KEY
    except ImportError as e:
        log.warning(f"RAGAS evaluation skipped — missing dependency: {e}")
        return None

    dataset = build_ragas_dataset(results, retrieved_chunks_map)
    if dataset is None:
        return None


    try:
        llm = ChatOpenAI(
            model=LLM_MODEL,
            base_url=LLM_BASE_URL,
            api_key=LLM_API_KEY,
            temperature=0.0,
        )
        embeddings = OpenAIEmbeddings(
            model="text-embedding-ada-002",
            base_url=LLM_BASE_URL,
            api_key=LLM_API_KEY,
        )
    except Exception as e:
        log.warning(f"Could not initialize RAGAS LLM: {e}")
        return None

    try:
        metrics = [Faithfulness(), FactualCorrectness(), LLMContextRecall()]
        ragas_result = evaluate(dataset, metrics=metrics, llm=llm, embeddings=embeddings)
        scores = ragas_result.to_pandas().mean().to_dict()
        log.info(f"RAGAS scores: {scores}")
        return scores
    except Exception as e:
        log.warning(f"RAGAS evaluation failed: {e}")
        return None


def save_ragas_report(scores: dict, output_path: str = "evaluation/results/ragas_scores.json") -> None:
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(json.dumps(scores, indent=2), encoding="utf-8")
    log.info(f"RAGAS report saved to: {output_path}")
