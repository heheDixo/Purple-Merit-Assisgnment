import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluation.runner import run_evaluation, load_test_queries
from src.evaluation.metrics import compute_all_metrics


def main():
    parser = argparse.ArgumentParser(description="Run evaluation on 25 test queries")
    parser.add_argument("--ragas", action="store_true", help="Include RAGAS evaluation")
    parser.add_argument("--delay", type=float, default=0.0, help="Delay between queries (s)")
    parser.add_argument("--queries", type=str, default=None, help="Path to test_queries.json")
    args = parser.parse_args()

    print("=" * 60)
    print("Course Planning Assistant — Evaluation Suite")
    print("=" * 60)
    print()


    report = run_evaluation(
        test_query_path=args.queries,
        delay=args.delay,
    )


    metrics = compute_all_metrics(report.get("detailed_results", []))

    print("\n" + "=" * 60)
    print("AGGREGATE METRICS")
    print("=" * 60)
    for k, v in metrics.items():
        if k != "category_breakdown":
            print(f"  {k:<30} {v}")

    print("\nCategory breakdown:")
    for cat, stats in metrics.get("category_breakdown", {}).items():
        pct = 100 * stats["with_citations"] / stats["total"] if stats["total"] else 0
        print(f"  {cat:<25} {stats['with_citations']}/{stats['total']} citations ({pct:.0f}%)")


    if args.ragas:
        print("\n" + "=" * 60)
        print("RAGAS EVALUATION")
        print("=" * 60)

        from src.evaluation.ragas_eval import run_ragas_evaluation
        test_cases = load_test_queries(args.queries)
        ragas_scores = run_ragas_evaluation(
            results=report.get("detailed_results", []),
            test_cases=test_cases,
        )
        if ragas_scores:
            print("\nTarget thresholds: Faithfulness > 0.85, ContextRecall > 0.80")


if __name__ == "__main__":
    main()
