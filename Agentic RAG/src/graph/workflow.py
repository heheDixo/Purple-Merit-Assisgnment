from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from src.graph.state import PlannerState
from src.graph.nodes import (
    intake_node,
    catalog_retriever_node,
    planner_node,
    verifier_node,
    finalize_node,
    suggest_advisor_node,
)
from src.graph.edges import (
    route_after_intake,
    route_after_retriever,
    route_after_verifier,
    CATALOG_RETRIEVER,
    PLANNER,
    SUGGEST_ADVISOR,
    FINALIZE,
)


def build_graph(use_checkpointer: bool = True):
    workflow = StateGraph(PlannerState)


    workflow.add_node("intake", intake_node)
    workflow.add_node("catalog_retriever", catalog_retriever_node)
    workflow.add_node("planner", planner_node)
    workflow.add_node("verifier", verifier_node)
    workflow.add_node("finalize", finalize_node)
    workflow.add_node("suggest_advisor", suggest_advisor_node)


    workflow.add_edge(START, "intake")


    workflow.add_conditional_edges(
        "intake",
        route_after_intake,
        {CATALOG_RETRIEVER: "catalog_retriever", END: END},
    )


    workflow.add_conditional_edges(
        "catalog_retriever",
        route_after_retriever,
        {PLANNER: "planner", SUGGEST_ADVISOR: "suggest_advisor"},
    )


    workflow.add_edge("planner", "verifier")


    workflow.add_conditional_edges(
        "verifier",
        route_after_verifier,
        {PLANNER: "planner", FINALIZE: "finalize", SUGGEST_ADVISOR: "suggest_advisor"},
    )


    workflow.add_edge("finalize", END)
    workflow.add_edge("suggest_advisor", END)

    checkpointer = MemorySaver() if use_checkpointer else None
    return workflow.compile(checkpointer=checkpointer)


def run_agent(
    user_message: str,
    conversation_history: list[dict] | None = None,
    thread_id: str = "default",
) -> dict:
    graph = build_graph()

    initial_state: PlannerState = {
        "user_message": user_message,
        "conversation_history": conversation_history or [],
        "revision_count": 0,
        "max_revisions": 3,
        "retrieval_queries": [],
        "errors": [],
        "should_refer_to_advisor": False,
        "advisor_reason": "",
    }

    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke(initial_state, config=config)
    return result
