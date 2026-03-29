"""
CrewAI task definitions for the e-commerce support resolution crew.
"""

import json
from crewai import Task, Agent

from src.models.schemas import OrderContext


def make_triage_task(agent: Agent, ticket_text: str, order_context: OrderContext) -> Task:
    return Task(
        description=f"""
Classify the following customer support ticket.

TICKET:
{ticket_text}

ORDER CONTEXT:
{order_context.model_dump_json(indent=2)}

YOUR RESPONSE MUST BE ONLY THE FOLLOWING JSON OBJECT — NO OTHER TEXT BEFORE OR AFTER IT:

{{
  "issue_type": "refund",
  "confidence": 0.95,
  "missing_fields": [],
  "clarifying_questions": []
}}

issue_type must be one of: refund | shipping | payment | promo | cancellation | fraud | other
confidence is 0.0 to 1.0. Start your response with {{ and end with }}.
""",
        expected_output=(
            "A JSON object starting with { and ending with } containing: "
            "issue_type, confidence (float), missing_fields (list), clarifying_questions (list)."
        ),
        agent=agent,
    )


def make_policy_retrieval_task(agent: Agent, triage_output: str, order_context: OrderContext) -> Task:
    return Task(
        description=f"""
Based on the triage classification below, retrieve relevant policy excerpts from the knowledge base.

TRIAGE CLASSIFICATION:
{triage_output}

ORDER CONTEXT (for query construction):
{order_context.model_dump_json(indent=2)}

Instructions:
1. Extract issue_type from the triage output.
2. Map issue_type to a policy_category filter:
   refund → returns | cancellation → cancellations | shipping → shipping | promo → promotions | fraud/payment → disputes
3. Construct a targeted search query that includes item_category and fulfillment_type.
4. Call PolicySearchTool with the query and policy_category filter.
5. If region is not US, include region filter.
6. Return all retrieved chunks in format: [chunk_id]: <text>

If you get BELOW_THRESHOLD, return that message verbatim — do not retry more than once.
""",
        expected_output=(
            "A list of retrieved policy chunks formatted as [chunk_id]: <text>, "
            "or a BELOW_THRESHOLD message if no relevant policies found."
        ),
        agent=agent,
    )


def make_resolution_task(
    agent: Agent,
    ticket_text: str,
    order_context: OrderContext,
    triage_output: str,
    retrieved_chunks: str,
) -> Task:
    return Task(
        description=f"""
Draft a policy-grounded resolution for this customer support ticket.

TICKET:
{ticket_text}

ORDER CONTEXT:
{order_context.model_dump_json(indent=2)}

TRIAGE CLASSIFICATION:
{triage_output}

RETRIEVED POLICY EXCERPTS:
{retrieved_chunks}

RULES (MANDATORY):
1. Use ONLY the information in the retrieved policy excerpts above.
2. Every factual claim in rationale MUST reference a [chunk_id: <id>].
3. Every citation MUST include verbatim_text copied exactly from the source chunk.
4. If retrieved chunks are insufficient, set decision = "needs_escalation".
5. Never invent policy terms, timelines, or amounts.
6. customer_response_draft must be professional and empathetic.

YOUR RESPONSE MUST BE ONLY THE FOLLOWING JSON OBJECT — NO OTHER TEXT BEFORE OR AFTER IT:

{{
  "decision": "approve",
  "rationale": "Based on policy [chunk_id: CHUNK_ID_HERE], ...",
  "citations": [
    {{
      "chunk_id": "CHUNK_ID_HERE",
      "company": "walmart",
      "section": "Section Name Here",
      "source_url": "https://...",
      "verbatim_text": "Exact quote copied from the chunk above"
    }}
  ],
  "customer_response_draft": "Dear customer, ...",
  "next_steps": ["Step 1", "Step 2"],
  "compliance_status": "PASS",
  "confidence_level": "HIGH"
}}

Replace all placeholder values with real content. decision must be one of: approve | deny | partial | needs_escalation. confidence_level must be: HIGH | MEDIUM | LOW. Start your response with {{ and end with }}.
""",
        expected_output=(
            "A JSON object starting with { and ending with } containing: decision, rationale, "
            "citations (list with chunk_id/company/section/source_url/verbatim_text), "
            "customer_response_draft, next_steps, compliance_status, confidence_level."
        ),
        agent=agent,
    )


def make_compliance_task(
    agent: Agent,
    resolution_draft: str,
    retrieved_chunks: str,
    retrieved_chunk_ids: list[str],
) -> Task:
    chunk_ids_str = json.dumps(retrieved_chunk_ids)
    return Task(
        description=f"""
Review this resolution draft for compliance and quality.

RESOLUTION DRAFT:
{resolution_draft}

RETRIEVED POLICY CHUNKS (ground truth):
{retrieved_chunks}

RETRIEVED CHUNK IDS (the only valid references):
{chunk_ids_str}

Steps:
1. Call CitationVerifierTool with:
   - resolution_json = the resolution draft JSON string above
   - retrieved_chunk_ids = {chunk_ids_str}
2. Review the programmatic check results.
3. Perform additional LLM checks:
   - PII leakage in customer_response_draft?
   - Legally risky or aggressive language?
   - Does decision contradict the retrieved policy text?

YOUR RESPONSE MUST BE ONLY THE FOLLOWING JSON OBJECT — NO OTHER TEXT BEFORE OR AFTER IT:

{{
  "status": "PASS",
  "issues": [],
  "revision_feedback": ""
}}

status must be exactly one of: PASS | REWRITE_NEEDED | ESCALATE
If status is REWRITE_NEEDED, fill issues with objects like: {{"issue_type": "missing_citation", "detail": "...", "chunk_id": null}}
If PASS, leave issues as [] and revision_feedback as "".
Start your response with {{ and end with }}.
""",
        expected_output=(
            "A JSON object starting with { and ending with } containing: "
            "status (PASS|REWRITE_NEEDED|ESCALATE), issues (list), revision_feedback (string)."
        ),
        agent=agent,
    )
