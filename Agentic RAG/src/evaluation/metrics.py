import re
from typing import Any


def citation_precision(
    response: str,
    retrieved_chunk_ids: set[str],
) -> float:
    cited = set(re.findall(r"\[Source:\s*([^\]]+)\]", response))
    cited = {c.strip() for c in cited}

    if not cited:
        return 1.0

    correct = cited & retrieved_chunk_ids
    return len(correct) / len(cited)


def abstention_accuracy(results: list[dict]) -> float:
    ood = [r for r in results if r.get("category") == "not_in_docs" and "error" not in r]
    if not ood:
        return 1.0
    correct = sum(1 for r in ood if r.get("correctly_abstained"))
    return correct / len(ood)


def prereq_chain_accuracy(
    predicted_chain: list[str],
    expected_chain: list[str],
) -> dict[str, float]:
    pred_set = set(c.strip() for c in predicted_chain)
    exp_set = set(c.strip() for c in expected_chain)

    if not pred_set and not exp_set:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}

    tp = len(pred_set & exp_set)
    precision = tp / len(pred_set) if pred_set else 0.0
    recall = tp / len(exp_set) if exp_set else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return {"precision": precision, "recall": recall, "f1": f1}


def extract_course_codes_from_response(text: str) -> list[str]:
    return re.findall(r"\b([\d]+[.\-][\w]+[A-Z]?)\b", text)


def compute_all_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    valid = [r for r in results if "error" not in r]

    if not valid:
        return {"error": "No valid results to compute metrics"}

    total = len(valid)
    citation_rate = sum(1 for r in valid if r.get("has_citations")) / total
    format_rate = sum(1 for r in valid if r.get("has_structured_format")) / total
    avg_chunks = sum(r.get("num_chunks_retrieved", 0) for r in valid) / total
    avg_time = sum(r.get("elapsed_seconds", 0) for r in valid) / total

    abstain_acc = abstention_accuracy(valid)

    prereq_results = [r for r in valid if r.get("category") in ("prerequisite_check", "prerequisite_chain")]
    prereq_correct = sum(1 for r in prereq_results if r.get("answer_matches_expected"))
    prereq_acc = prereq_correct / len(prereq_results) if prereq_results else None


    categories: dict[str, dict] = {}
    for r in valid:
        cat = r.get("category", "unknown")
        if cat not in categories:
            categories[cat] = {"total": 0, "with_citations": 0}
        categories[cat]["total"] += 1
        if r.get("has_citations"):
            categories[cat]["with_citations"] += 1

    return {
        "total_queries": total,
        "citation_rate": round(citation_rate, 4),
        "structured_format_rate": round(format_rate, 4),
        "avg_chunks_retrieved": round(avg_chunks, 2),
        "avg_response_time_s": round(avg_time, 2),
        "abstention_accuracy": round(abstain_acc, 4),
        "prereq_accuracy": round(prereq_acc, 4) if prereq_acc is not None else None,
        "category_breakdown": categories,
    }
