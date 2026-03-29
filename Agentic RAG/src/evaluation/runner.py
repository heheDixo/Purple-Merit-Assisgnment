"""Evaluation runner — runs 25 test queries and collects metrics."""

import json
import os
import time
from datetime import datetime
from typing import Any

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_test_queries(path: str | None = None) -> list[dict]:
    if path is None:
        path = os.path.join(BASE_DIR, "data", "test_queries.json")
    with open(path) as f:
        data = json.load(f)
    return data.get("queries", [])


def evaluate_single(result: dict, test_case: dict) -> dict[str, Any]:
    """Score a single agent response against expected outcomes."""
    output: str = result.get("final_response", "")
    status: str = result.get("verification_status", "UNKNOWN")
    docs: list = result.get("retrieved_docs", [])
    category: str = test_case.get("category", "")

    metrics: dict[str, Any] = {
        "id": test_case.get("id"),
        "category": category,
        "verification_status": status,
        "num_chunks_retrieved": len(docs),
        "response_length": len(output),
        "has_citations": bool(
            any(kw in output for kw in ("[Source:", "Chunk:", "chunk_id", "catalog.mit.edu"))
        ),
        "has_structured_format": bool(
            any(kw in output for kw in ("Answer", "Plan", "Why", "Citations", "Confidence"))
        ),
    }

    # Abstention accuracy
    if category == "not_in_docs":
        abstain_phrases = [
            "don't have",
            "not in the catalog",
            "not documented",
            "recommend checking",
            "academic advisor",
            "i don't have sufficient",
        ]
        metrics["correctly_abstained"] = any(p in output.lower() for p in abstain_phrases)

    # Eligibility correctness
    if category in ("prerequisite_check", "prerequisite_chain"):
        expected = test_case.get("expected_answer", "").lower()
        if expected:
            metrics["answer_matches_expected"] = expected in output.lower()

    # Citation coverage
    expected_chunk_ids: list[str] = test_case.get("expected_citation_chunk_ids", [])
    if expected_chunk_ids:
        found = [cid for cid in expected_chunk_ids if cid in output]
        metrics["citation_coverage"] = len(found) / len(expected_chunk_ids)
    else:
        metrics["citation_coverage"] = None

    return metrics


def run_evaluation(
    test_query_path: str | None = None,
    output_dir: str | None = None,
    delay: float = 0.0,
) -> dict[str, Any]:
    """
    Run all test queries through the agent and compute aggregate metrics.

    Args:
        test_query_path: Path to test_queries.json
        output_dir: Where to save evaluation_report.json and transcripts
        delay: Seconds between queries (useful if rate-limited)

    Returns:
        Aggregated metrics dict
    """
    import sys
    sys.path.insert(0, BASE_DIR)
    from src.agent import run_agent

    if output_dir is None:
        output_dir = os.path.join(BASE_DIR, "evaluation", "results")
    transcript_dir = os.path.join(BASE_DIR, "evaluation", "transcripts")
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(transcript_dir, exist_ok=True)

    queries = load_test_queries(test_query_path)
    print(f"Running {len(queries)} evaluation queries...\n")

    all_metrics: list[dict] = []
    saved_transcripts: dict[str, dict] = {}

    for i, tc in enumerate(queries, 1):
        query = tc["query"]
        context = tc.get("context", "")
        full_query = f"{query}\n\nContext: {context}" if context else query
        category = tc.get("category", "general")

        print(f"[{i:02d}/{len(queries)}] ({category}) {query[:70]}...")

        try:
            t0 = time.time()
            result = run_agent(
                user_message=full_query,
                thread_id=f"eval-{i}",
            )
            elapsed = round(time.time() - t0, 2)

            m = evaluate_single(result, tc)
            m["elapsed_seconds"] = elapsed
            m["query"] = query
            m["output_preview"] = result.get("final_response", "")[:400]
            all_metrics.append(m)

            citation_ok = "✓" if m.get("has_citations") else "✗"
            print(
                f"  {citation_ok} cit | {m['num_chunks_retrieved']} chunks | "
                f"{m['verification_status']} | {elapsed}s"
            )

            # Save transcripts for first example of each category
            if category not in saved_transcripts:
                saved_transcripts[category] = {
                    "query": query,
                    "full_output": result.get("final_response", ""),
                    "verification_status": result.get("verification_status", ""),
                    "retrieved_docs": [
                        {
                            "chunk_id": d.metadata.get("chunk_id"),
                            "title": d.metadata.get("page_title", ""),
                            "preview": d.page_content[:200],
                        }
                        for d in result.get("retrieved_docs", [])[:3]
                    ],
                }

        except Exception as exc:
            print(f"  ERROR: {exc}")
            all_metrics.append({"id": tc.get("id"), "category": category, "error": str(exc)})

        if delay:
            time.sleep(delay)

    # Compute aggregate stats
    total = len(all_metrics)
    valid = [m for m in all_metrics if "error" not in m]

    with_citations = sum(1 for m in valid if m.get("has_citations"))
    with_format = sum(1 for m in valid if m.get("has_structured_format"))

    abstentions = [m for m in valid if m.get("category") == "not_in_docs"]
    correct_abstentions = sum(1 for m in abstentions if m.get("correctly_abstained"))

    prereq = [m for m in valid if m.get("category") in ("prerequisite_check", "prerequisite_chain")]
    correct_prereq = sum(1 for m in prereq if m.get("answer_matches_expected"))

    report = {
        "timestamp": datetime.now().isoformat(),
        "total_queries": total,
        "errors": total - len(valid),
        "citation_coverage_rate": round(with_citations / len(valid), 4) if valid else 0,
        "structured_format_rate": round(with_format / len(valid), 4) if valid else 0,
        "abstention_accuracy": f"{correct_abstentions}/{len(abstentions)}" if abstentions else "N/A",
        "prereq_correctness": f"{correct_prereq}/{len(prereq)}" if prereq else "N/A",
        "detailed_results": all_metrics,
    }

    # Save report
    report_path = os.path.join(output_dir, "evaluation_report.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved: {report_path}")

    # Save transcripts
    for cat, transcript in saved_transcripts.items():
        path = os.path.join(transcript_dir, f"{cat}_transcript.md")
        with open(path, "w") as f:
            f.write(f"# Transcript: {cat.replace('_', ' ').title()}\n\n")
            f.write(f"## Query\n{transcript['query']}\n\n")
            f.write(f"## Response\n{transcript['full_output']}\n\n")
            f.write(f"## Verification Status\n{transcript['verification_status']}\n\n")
            if transcript.get("retrieved_docs"):
                f.write("## Retrieved Sources\n")
                for d in transcript["retrieved_docs"]:
                    f.write(f"- **{d['chunk_id']}** {d['title']}\n  > {d['preview']}\n")
        print(f"Transcript saved: {path}")

    # Print summary
    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Total queries:       {total}")
    print(f"Citation rate:       {with_citations}/{len(valid)} ({100*with_citations/len(valid):.0f}%)")
    print(f"Structured format:   {with_format}/{len(valid)} ({100*with_format/len(valid):.0f}%)")
    print(f"Abstention accuracy: {correct_abstentions}/{len(abstentions)} (target: 100%)")
    print(f"Prereq correctness:  {correct_prereq}/{len(prereq)}")

    return report
