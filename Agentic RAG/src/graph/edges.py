from src.graph.state import PlannerState
from src.config import MAX_REVISIONS


CATALOG_RETRIEVER = "catalog_retriever"
PLANNER = "planner"
VERIFIER = "verifier"
FINALIZE = "finalize"
SUGGEST_ADVISOR = "suggest_advisor"
END = "__end__"


def route_after_intake(state: PlannerState) -> str:
    if state.get("needs_clarification"):
        return END
    return CATALOG_RETRIEVER


def route_after_retriever(state: PlannerState) -> str:
    if state.get("should_refer_to_advisor"):
        return SUGGEST_ADVISOR
    if not state.get("retrieved_docs"):
        return SUGGEST_ADVISOR
    return PLANNER


def route_after_verifier(state: PlannerState) -> str:
    vr = state.get("verification_result")
    revision_count = state.get("revision_count", 0)


    if vr and vr.is_valid:
        return FINALIZE


    if revision_count < MAX_REVISIONS:
        return PLANNER


    return SUGGEST_ADVISOR
