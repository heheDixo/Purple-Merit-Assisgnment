from typing import Any

try:
    from ragas import evaluate
    from ragas.metrics import Faithfulness, FactualCorrectness, LLMContextRecall
    from datasets import Dataset
    RAGAS_AVAILABLE = True
except ImportError:
    RAGAS_AVAILABLE = False


def prepare_ragas_dataset(
    results: list[dict[str, Any]],
    test_cases: list[dict],
) -> "Dataset | None":
    if not RAGAS_AVAILABLE:
        print("RAGAS not installed. Run: pip install ragas datasets")
        return None

    rows = []
    tc_by_id = {tc["id"]: tc for tc in test_cases}

    for result in results:
        tc_id = result.get("id")
        tc = tc_by_id.get(tc_id, {})

        question = result.get("query", "")
        answer = result.get("output_preview", "")
        ground_truth = tc.get("expected_answer", "")


        retrieved_docs = result.get("retrieved_docs_text", [])
        contexts = retrieved_docs if retrieved_docs else [answer]

        if not question or not answer:
            continue

        rows.append({
            "question": question,
            "answer": answer,
            "contexts": contexts,
            "ground_truth": ground_truth,
        })

    if not rows:
        return None

    return Dataset.from_list(rows)


def run_ragas_evaluation(
    results: list[dict[str, Any]],
    test_cases: list[dict],
    llm=None,
    embeddings=None,
) -> dict[str, Any] | None:
    if not RAGAS_AVAILABLE:
        print("RAGAS not available. Skipping RAGAS evaluation.")
        return None

    dataset = prepare_ragas_dataset(results, test_cases)
    if dataset is None or len(dataset) == 0:
        print("No valid data for RAGAS evaluation.")
        return None

    metrics = [Faithfulness(), FactualCorrectness(), LLMContextRecall()]

    kwargs: dict = {"metrics": metrics, "dataset": dataset}
    if llm:
        kwargs["llm"] = llm
    if embeddings:
        kwargs["embeddings"] = embeddings

    try:
        ragas_result = evaluate(**kwargs)
        scores = ragas_result.to_pandas().mean().to_dict()
        print("\nRAGAS Scores:")
        for k, v in scores.items():
            print(f"  {k}: {v:.4f}")
        return scores
    except Exception as exc:
        print(f"RAGAS evaluation error: {exc}")
        return {"error": str(exc)}
