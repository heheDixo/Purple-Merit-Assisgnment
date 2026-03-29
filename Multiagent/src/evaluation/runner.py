import json
import logging
import time
from pathlib import Path
from typing import Optional

from src.config import TEST_TICKETS_PATH
from src.models.schemas import OrderContext, ResolutionOutput
from src.crew import resolve_ticket
from src.evaluation.metrics import compute_all_metrics
from src.evaluation.ragas_eval import run_ragas_evaluation, save_ragas_report

log = logging.getLogger(__name__)

RESULTS_DIR = Path("evaluation/results")
EXAMPLE_RUNS_DIR = Path("evaluation/example_runs")


def load_test_tickets(path: str = TEST_TICKETS_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def run_single_ticket(ticket: dict) -> dict:
    order_ctx = OrderContext(**ticket["order_context"])
    try:
        resolution: ResolutionOutput = resolve_ticket(
            ticket_text=ticket["ticket_text"],
            order_context=order_ctx,
        )
        result = resolution.model_dump()
        result["ticket_id"] = ticket["id"]
        result["ticket_text"] = ticket["ticket_text"]
        result["expected_decision"] = ticket["expected_decision"]
        result["expected_issue_type"] = ticket["expected_issue_type"]
        result["expected_behavior"] = ticket["expected_behavior"]
        result["category"] = ticket["category"]
        result["error"] = None
    except Exception as e:
        log.error(f"Error on ticket {ticket['id']}: {e}")
        result = {
            "ticket_id": ticket["id"],
            "ticket_text": ticket["ticket_text"],
            "expected_decision": ticket["expected_decision"],
            "expected_issue_type": ticket["expected_issue_type"],
            "expected_behavior": ticket["expected_behavior"],
            "category": ticket["category"],
            "decision": "error",
            "compliance_status": "ERROR",
            "citations": [],
            "error": str(e),
        }
    return result


def save_example_run(result: dict, label: str) -> None:
    EXAMPLE_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = EXAMPLE_RUNS_DIR / f"{label}.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    log.info(f"Example run saved: {path}")


def run_evaluation(
    ticket_path: str = TEST_TICKETS_PATH,
    save_results: bool = True,
    run_ragas: bool = True,
) -> dict:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    test_cases = load_test_tickets(ticket_path)
    log.info(f"Loaded {len(test_cases)} test tickets")

    results = []
    retrieved_chunks_map = {}


    example_ticket_ids = {"T009", "T015", "T018"}

    for i, ticket in enumerate(test_cases):
        log.info(f"[{i+1}/{len(test_cases)}] Running ticket {ticket['id']}: {ticket['category']}")
        result = run_single_ticket(ticket)
        results.append(result)


        if ticket["id"] in example_ticket_ids:
            labels = {"T009": "example_exception_perishable", "T015": "example_conflict_marketplace", "T018": "example_abstention_keep_and_refund"}
            save_example_run(result, labels[ticket["id"]])


        time.sleep(0.5)


    results_path = RESULTS_DIR / "all_results.json"
    results_path.write_text(json.dumps(results, indent=2), encoding="utf-8")


    metrics = compute_all_metrics(results, test_cases)
    log.info(f"Metrics: {json.dumps(metrics, indent=2)}")

    metrics_path = RESULTS_DIR / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")


    ragas_scores = None
    if run_ragas:
        ragas_scores = run_ragas_evaluation(results, retrieved_chunks_map)
        if ragas_scores:
            save_ragas_report(ragas_scores)


    summary = {
        "metrics": metrics,
        "ragas_scores": ragas_scores,
        "results_file": str(results_path),
    }
    summary_path = RESULTS_DIR / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    _print_summary(metrics, ragas_scores)
    return summary


def _print_summary(metrics: dict, ragas_scores: Optional[dict]) -> None:
    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Total tickets evaluated:     {metrics['evaluated']}/{metrics['total_tickets']}")
    print(f"Decision accuracy:           {metrics['decision_accuracy']:.1%}")
    print(f"Issue type accuracy:         {metrics['issue_type_accuracy']:.1%}")
    print(f"Citation coverage rate:      {metrics['citation_coverage_rate']:.1%}  (target >90%)")
    print(f"Unsupported claim rate:      {metrics['unsupported_claim_rate']:.1%}  (target <10%)")
    print(f"Correct escalation rate:     {metrics['correct_escalation_rate']:.1%}  (target >80%)")
    if ragas_scores:
        print("\nRAGAS Scores:")
        for k, v in ragas_scores.items():
            print(f"  {k}: {v:.3f}")
    print("=" * 60)
