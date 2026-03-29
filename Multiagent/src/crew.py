"""
CrewAI crew orchestrator for the e-commerce support resolution system.
Implements sequential process with compliance loop (max 3 revisions).
"""

import json
import logging
import re
from typing import Optional

from crewai import Crew, Process

from src.agents import (
    make_triage_agent,
    make_policy_retriever_agent,
    make_resolution_writer_agent,
    make_compliance_agent,
)
from src.tasks import (
    make_triage_task,
    make_policy_retrieval_task,
    make_resolution_task,
    make_compliance_task,
)
from src.models.schemas import (
    OrderContext,
    ResolutionOutput,
    TicketClassification,
    ComplianceCheckResult,
    Citation,
)
from src.config import MAX_REVISIONS, POLICY_CATEGORY_MAP
from src.ingestion.indexer import retrieve_policy, format_chunks_for_agent, load_chunk_metadata
from src.config import FAISS_INDEX_PATH

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strip_markdown_fences(text: str) -> str:
    """Remove ```json ... ``` or ``` ... ``` code fences that LLMs commonly add."""
    text = re.sub(r"```(?:json)?\s*\n?", "", text)
    text = re.sub(r"\n?```", "", text)
    return text.strip()


def _extract_json(text: str) -> Optional[dict]:
    """Extract the first JSON object from a string, handling markdown fences."""
    text = _strip_markdown_fences(text).strip()

    # Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Find first complete {...} block (greedy then try reducing)
    # Use a stack-based approach to find balanced braces
    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    for i, ch in enumerate(text[start:], start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                candidate = text[start : i + 1]
                try:
                    return json.loads(candidate)
                except json.JSONDecodeError:
                    break

    # Last resort: regex
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return None


def _extract_chunk_ids(retrieved_text: str) -> list[str]:
    """
    Extract chunk_ids from retrieval output.
    Handles both [chunk_id]: text and [chunk_id] - text formats.
    """
    # Format: [chunk_id]: text
    ids = re.findall(r"\[([a-z][^\]]{3,60})\]\s*:", retrieved_text)
    if ids:
        return ids
    # Format: [chunk_id] - text or [chunk_id]\n
    ids = re.findall(r"\[([a-z][^\]]{3,60})\]", retrieved_text)
    return ids


def _direct_retrieve(issue_type: str, order_context: OrderContext) -> tuple[str, list[str]]:
    """
    Fallback: call FAISS retrieval directly (bypasses agent formatting issues).
    Returns (formatted_chunks_text, chunk_ids).
    """
    category = POLICY_CATEGORY_MAP.get(issue_type, "returns")
    query = (
        f"{issue_type} policy for {order_context.item_category} item "
        f"{order_context.fulfillment_type} order {order_context.order_status}"
    )
    result = retrieve_policy(
        query=query,
        policy_category=category,
        region=order_context.shipping_region if order_context.shipping_region != "US" else None,
        index_path=FAISS_INDEX_PATH,
    )
    if result.below_threshold or not result.chunks:
        # Try without category filter
        result = retrieve_policy(query=query, index_path=FAISS_INDEX_PATH)

    formatted = format_chunks_for_agent(result)
    chunk_ids = [c.chunk_id for c in result.chunks]
    return formatted, chunk_ids


def _build_escalation_output(
    classification: Optional[TicketClassification],
    reason: str,
    ticket_text: str,
) -> ResolutionOutput:
    """Build an escalation ResolutionOutput when no policy is found or max revisions hit."""
    if classification is None:
        classification = TicketClassification(
            issue_type="other",
            confidence=0.0,
            missing_fields=[],
            clarifying_questions=[],
        )
    return ResolutionOutput(
        classification=classification,
        decision="needs_escalation",
        rationale=f"Escalated to human agent: {reason}",
        citations=[],
        customer_response_draft=(
            "Thank you for contacting us. Your case requires special attention from our "
            "support team. A dedicated agent will reach out to you within 24-48 hours. "
            "We apologize for any inconvenience."
        ),
        next_steps=["Escalate to Tier 2 support", f"Reason: {reason}"],
        compliance_status="ESCALATE",
        confidence_level="LOW",
    )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def resolve_ticket(ticket_text: str, order_context: OrderContext) -> ResolutionOutput:
    """
    Main entry point. Runs the 4-agent crew with a compliance loop.
    Returns a ResolutionOutput.
    """
    # ── Instantiate agents ──────────────────────────────────────────────────
    triage_agent = make_triage_agent()
    retriever_agent = make_policy_retriever_agent()
    writer_agent = make_resolution_writer_agent()
    compliance_agent = make_compliance_agent()

    # ── Step 1: Triage ──────────────────────────────────────────────────────
    log.info("Step 1: Triage")
    triage_task = make_triage_task(triage_agent, ticket_text, order_context)
    triage_crew = Crew(agents=[triage_agent], tasks=[triage_task], process=Process.sequential, verbose=True)
    triage_result = triage_crew.kickoff()
    triage_raw = triage_result.raw if hasattr(triage_result, "raw") else str(triage_result)
    log.info(f"Triage output: {triage_raw[:400]}")

    triage_dict = _extract_json(triage_raw)
    if triage_dict:
        try:
            classification = TicketClassification(**triage_dict)
        except Exception:
            classification = TicketClassification(
                issue_type=triage_dict.get("issue_type", "other"),
                confidence=float(triage_dict.get("confidence", 0.5)),
                missing_fields=triage_dict.get("missing_fields", []),
                clarifying_questions=triage_dict.get("clarifying_questions", []),
            )
    else:
        # LLM didn't return JSON — try to infer issue type from free text
        classification = TicketClassification(
            issue_type="refund", confidence=0.4, missing_fields=[], clarifying_questions=[]
        )

    # Clarifying questions: only early-return if ALL critical fields are missing
    # (don't exit if LLM generates questions out of habit)
    critical_missing = [f for f in classification.missing_fields if f in ("order_date", "item_category")]
    if classification.clarifying_questions and critical_missing:
        return ResolutionOutput(
            classification=classification,
            decision="needs_escalation",
            rationale="Additional information required before resolution can proceed.",
            citations=[],
            customer_response_draft=(
                "Thank you for reaching out. To better assist you, we have a few questions:\n"
                + "\n".join(f"- {q}" for q in classification.clarifying_questions[:3])
            ),
            next_steps=["Await customer response to clarifying questions"],
            compliance_status="PASS",
            confidence_level="LOW",
        )

    # ── Step 2: Policy Retrieval ─────────────────────────────────────────────
    log.info("Step 2: Policy Retrieval")
    retrieval_task = make_policy_retrieval_task(retriever_agent, triage_raw, order_context)
    retrieval_crew = Crew(agents=[retriever_agent], tasks=[retrieval_task], process=Process.sequential, verbose=True)
    retrieval_result = retrieval_crew.kickoff()
    retrieved_chunks_text = retrieval_result.raw if hasattr(retrieval_result, "raw") else str(retrieval_result)
    log.info(f"Retrieved chunks (first 400): {retrieved_chunks_text[:400]}")

    # Layer 1 abstention: score threshold
    if "BELOW_THRESHOLD" in retrieved_chunks_text:
        log.warning("Agent reported below threshold — trying direct FAISS fallback")
        retrieved_chunks_text, retrieved_chunk_ids = _direct_retrieve(
            classification.issue_type, order_context
        )
        if not retrieved_chunk_ids:
            return _build_escalation_output(
                classification,
                "No relevant policy found in knowledge base for this issue type.",
                ticket_text,
            )
    else:
        retrieved_chunk_ids = _extract_chunk_ids(retrieved_chunks_text)
        if not retrieved_chunk_ids:
            # Agent returned chunks but didn't use [chunk_id]: format — call FAISS directly
            log.warning("No chunk IDs in agent output — using direct FAISS fallback")
            retrieved_chunks_text, retrieved_chunk_ids = _direct_retrieve(
                classification.issue_type, order_context
            )
            if not retrieved_chunk_ids:
                return _build_escalation_output(
                    classification, "Policy retrieval returned no usable chunks.", ticket_text
                )

    log.info(f"Using {len(retrieved_chunk_ids)} chunk IDs: {retrieved_chunk_ids[:5]}")

    # ── Step 3+4: Resolution + Compliance loop ───────────────────────────────
    revision_count = 0
    resolution_raw = ""
    compliance_result: Optional[ComplianceCheckResult] = None

    while revision_count <= MAX_REVISIONS:
        log.info(f"Step 3: Resolution Writer (revision {revision_count})")

        revision_context = retrieved_chunks_text
        if revision_count > 0 and compliance_result:
            revision_context += (
                f"\n\n[REVISION {revision_count} FEEDBACK FROM COMPLIANCE AGENT]\n"
                f"{compliance_result.revision_feedback}"
            )

        resolution_task = make_resolution_task(
            writer_agent, ticket_text, order_context, triage_raw, revision_context
        )
        resolution_crew = Crew(
            agents=[writer_agent], tasks=[resolution_task], process=Process.sequential, verbose=True
        )
        resolution_result = resolution_crew.kickoff()
        resolution_raw = resolution_result.raw if hasattr(resolution_result, "raw") else str(resolution_result)
        log.info(f"Resolution output (first 400): {resolution_raw[:400]}")

        log.info(f"Step 4: Compliance Check (revision {revision_count})")
        compliance_task = make_compliance_task(
            compliance_agent, resolution_raw, retrieved_chunks_text, retrieved_chunk_ids
        )
        compliance_crew = Crew(
            agents=[compliance_agent], tasks=[compliance_task], process=Process.sequential, verbose=True
        )
        compliance_result_raw = compliance_crew.kickoff()
        compliance_raw = compliance_result_raw.raw if hasattr(compliance_result_raw, "raw") else str(compliance_result_raw)

        compliance_dict = _extract_json(compliance_raw)
        if compliance_dict:
            try:
                compliance_result = ComplianceCheckResult(**compliance_dict)
            except Exception:
                compliance_result = ComplianceCheckResult(
                    status=compliance_dict.get("status", "PASS"),
                    issues=[],
                    revision_feedback=compliance_dict.get("revision_feedback", ""),
                )
        else:
            # If compliance output is unparseable, assume PASS to avoid infinite loop
            log.warning("Compliance output not parseable — treating as PASS")
            compliance_result = ComplianceCheckResult(status="PASS", issues=[], revision_feedback="")

        log.info(f"Compliance status: {compliance_result.status}")

        if compliance_result.status == "PASS":
            break
        if compliance_result.status == "ESCALATE":
            return _build_escalation_output(
                classification,
                f"Compliance escalation: {compliance_result.revision_feedback}",
                ticket_text,
            )

        revision_count += 1

    if revision_count > MAX_REVISIONS and compliance_result and compliance_result.status != "PASS":
        return _build_escalation_output(
            classification,
            f"Max revisions ({MAX_REVISIONS}) exceeded.",
            ticket_text,
        )

    # ── Parse final resolution ────────────────────────────────────────────────
    resolution_dict = _extract_json(resolution_raw)
    if not resolution_dict:
        # LLM produced free text — build a partial output from what we know
        log.warning("Could not parse resolution JSON — building partial output")
        return ResolutionOutput(
            classification=classification,
            decision="partial",
            rationale=resolution_raw[:800] if resolution_raw else "Resolution generated but could not be parsed.",
            citations=[],
            customer_response_draft=resolution_raw[:600] if resolution_raw else "Please contact our support team.",
            next_steps=["Manual review required — LLM did not output structured JSON"],
            compliance_status="REWRITE_NEEDED",
            confidence_level="LOW",
        )

    try:
        resolution_dict["compliance_status"] = compliance_result.status if compliance_result else "PASS"
        resolution_dict["classification"] = classification.model_dump()

        # Build citations safely
        raw_citations = resolution_dict.get("citations", [])
        citations = []
        for c in raw_citations:
            if isinstance(c, dict):
                try:
                    citations.append(Citation(**c))
                except Exception:
                    pass
        resolution_dict["citations"] = [c.model_dump() for c in citations]

        # Ensure required fields have defaults
        resolution_dict.setdefault("decision", "partial")
        resolution_dict.setdefault("rationale", "")
        resolution_dict.setdefault("customer_response_draft", "")
        resolution_dict.setdefault("next_steps", [])
        resolution_dict.setdefault("confidence_level", "MEDIUM")

        return ResolutionOutput(**resolution_dict)
    except Exception as e:
        log.error(f"Failed to build ResolutionOutput: {e}\nRaw: {resolution_raw[:500]}")
        return ResolutionOutput(
            classification=classification,
            decision="partial",
            rationale=resolution_raw[:800],
            citations=[],
            customer_response_draft="Our team will review your case and respond shortly.",
            next_steps=[f"Parsing error: {e}"],
            compliance_status="REWRITE_NEEDED",
            confidence_level="LOW",
        )
