from typing import Optional
from src.models.schemas import ResolutionOutput


def citation_coverage_rate(results: list[dict]) -> float:
    if not results:
        return 0.0
    with_citations = sum(1 for r in results if r.get("citations"))
    return with_citations / len(results)


def unsupported_claim_rate(results: list[dict]) -> float:
    if not results:
        return 0.0
    failed = sum(1 for r in results if r.get("compliance_status") not in ("PASS",))
    return failed / len(results)


def correct_escalation_rate(results: list[dict], test_cases: list[dict]) -> float:
    escalation_cases = [
        t for t in test_cases
        if t["category"] in ("conflict", "not-in-policy")
        and t["expected_decision"] in ("needs_escalation", "deny")
    ]
    if not escalation_cases:
        return 1.0

    correct = 0
    result_map = {r["ticket_id"]: r for r in results}
    for tc in escalation_cases:
        result = result_map.get(tc["id"])
        if result is None:
            continue
        decision = result.get("decision", "")
        expected = tc["expected_decision"]
        if expected == "needs_escalation" and decision in ("needs_escalation", "ESCALATE"):
            correct += 1
        elif expected == "deny" and decision == "deny":
            correct += 1

    return correct / len(escalation_cases)


def decision_accuracy(results: list[dict], test_cases: list[dict]) -> float:
    if not results or not test_cases:
        return 0.0

    result_map = {r["ticket_id"]: r for r in results}
    correct = 0
    total = 0
    for tc in test_cases:
        result = result_map.get(tc["id"])
        if result is None:
            continue
        total += 1
        decision = result.get("decision", "")
        expected = tc["expected_decision"]

        if expected == "needs_escalation":
            if decision in ("needs_escalation", "ESCALATE"):
                correct += 1
        elif decision == expected:
            correct += 1

    return correct / total if total > 0 else 0.0


def issue_type_accuracy(results: list[dict], test_cases: list[dict]) -> float:
    if not results or not test_cases:
        return 0.0

    result_map = {r["ticket_id"]: r for r in results}
    correct = 0
    total = 0
    for tc in test_cases:
        result = result_map.get(tc["id"])
        if result is None:
            continue
        total += 1
        predicted = result.get("classification", {}).get("issue_type", "")
        expected = tc["expected_issue_type"]
        if predicted == expected:
            correct += 1

    return correct / total if total > 0 else 0.0


def compute_all_metrics(results: list[dict], test_cases: list[dict]) -> dict:
    return {
        "citation_coverage_rate": citation_coverage_rate(results),
        "unsupported_claim_rate": unsupported_claim_rate(results),
        "correct_escalation_rate": correct_escalation_rate(results, test_cases),
        "decision_accuracy": decision_accuracy(results, test_cases),
        "issue_type_accuracy": issue_type_accuracy(results, test_cases),
        "total_tickets": len(test_cases),
        "evaluated": len(results),
    }
