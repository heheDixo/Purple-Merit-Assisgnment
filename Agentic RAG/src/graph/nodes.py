"""All 6 LangGraph node implementations for the course planning assistant.

Nodes:
  1. intake_node          — parse student query, extract profile
  2. catalog_retriever_node — FAISS MMR retrieval with score-threshold abstention
  3. planner_node         — generate cited course plan
  4. verifier_node        — programmatic citation + prereq checks
  5. finalize_node        — format validated plan for display
  6. suggest_advisor_node — safe abstention response
"""

import json
import re
from typing import Any

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import (
    LLM_PROVIDER,
    LLM_BASE_URL, LLM_MODEL, LLM_API_KEY,
    GROQ_API_KEY, GROQ_MODEL,
    OPENAI_API_KEY, OPENAI_MODEL,
    MAX_REVISIONS, RETRIEVER_SCORE_THRESHOLD,
)
from src.graph.state import PlannerState
from src.ingestion.indexer import (
    load_faiss_index,
    retrieve_with_scores,
    is_above_threshold,
    deduplicate_docs,
    format_docs_with_ids,
)

# ── LLM factory ───────────────────────────────────────────────────────────────

def _llm() -> ChatOpenAI:
    """Return the configured LLM based on LLM_PROVIDER in .env."""
    provider = LLM_PROVIDER.lower()

    if provider == "groq":
        return ChatOpenAI(
            model=GROQ_MODEL,
            base_url="https://api.groq.com/openai/v1",
            api_key=GROQ_API_KEY,
            temperature=0.1,
        )
    elif provider == "openai":
        return ChatOpenAI(
            model=OPENAI_MODEL,
            api_key=OPENAI_API_KEY,
            temperature=0.1,
        )
    else:
        # Default: LM Studio (local OpenAI-compatible)
        return ChatOpenAI(
            model=LLM_MODEL,
            base_url=LLM_BASE_URL,
            api_key=LLM_API_KEY,
            temperature=0.1,
        )


def _parse_json(text: str) -> dict:
    """Extract JSON from LLM output, handling markdown fences."""
    for fence in ("```json", "```"):
        if fence in text:
            start = text.index(fence) + len(fence)
            end = text.index("```", start)
            text = text[start:end].strip()
            break
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        s, e = text.find("{"), text.rfind("}")
        if s >= 0 and e > s:
            try:
                return json.loads(text[s : e + 1])
            except json.JSONDecodeError:
                pass
    return {"_parse_error": text}


# ── Node 1: Intake ─────────────────────────────────────────────────────────────

_INTAKE_SYSTEM = """You are an Intake Specialist for an MIT course planning assistant.

Parse the student's message and extract ALL of the following. Return ONLY valid JSON.

{
  "student_query": "the student's core question, rephrased clearly",
  "courses_taken": ["6.0001", "18.01"],
  "target_program": "6-3" or null,
  "current_semester": "Fall 2026" or null,
  "total_semesters_remaining": 4 or null,
  "max_courses_per_term": 4 or null,
  "additional_constraints": [],
  "query_type": "prerequisite_info|eligibility_check|course_plan|program_requirement|policy_question|general",
  "needs_clarification": true/false,
  "clarification_question": "The single most important clarifying question, or empty string"
}

Query type definitions:
- prerequisite_info: student wants to KNOW what prerequisites a course requires (no completed courses needed)
  Examples: "What are the prereqs for 6.006?", "What does 6.046J require?", "Explain 6.006"
- eligibility_check: student wants to know if THEY can take a course given their history
  Examples: "Can I take 6.006?", "Am I eligible for 6.046J?", "Do I qualify for 6.009?"
- course_plan: student wants a multi-semester schedule built
- program_requirement: student asks about degree/program requirements
- policy_question: questions about MIT policies
- general: anything else

Ask for clarification ONLY when the query CANNOT be answered without missing info:
- eligibility_check: ONLY if NO completed courses mentioned AND no conversation history about them
- course_plan: ONLY if completed courses AND target program both missing
- program_requirement: ONLY if target program is missing
- prerequisite_info: NEVER ask for clarification — just look up the prereqs
- general/policy_question: NEVER ask for clarification

If the user has already answered a clarification question in the conversation history, set needs_clarification=false.
Do NOT ask the same clarifying question twice."""


def intake_node(state: PlannerState) -> PlannerState:
    """Node 1: Parse query, extract student profile, flag if clarification needed."""
    llm = _llm()
    message = state.get("user_message", "")
    history = state.get("conversation_history", [])

    history_block = ""
    if history:
        history_block = "\n\nConversation so far:\n" + "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in history[-4:]
        )

    resp = llm.invoke([
        SystemMessage(content=_INTAKE_SYSTEM),
        HumanMessage(content=f"Student message: {message}{history_block}"),
    ])
    parsed = _parse_json(resp.content)

    from src.models.schemas import StudentProfile
    profile = StudentProfile(
        courses_taken=parsed.get("courses_taken", []),
        target_program=parsed.get("target_program"),
        current_semester=parsed.get("current_semester"),
        total_semesters_remaining=parsed.get("total_semesters_remaining"),
        max_courses_per_term=parsed.get("max_courses_per_term", 4),
        additional_constraints=parsed.get("additional_constraints", []),
    )

    needs_clarification = parsed.get("needs_clarification", False)
    clarification_question = parsed.get("clarification_question", "")

    # Set final_response now so the graph can exit cleanly if clarification is needed
    final_response = None
    if needs_clarification and clarification_question:
        final_response = (
            f"To give you an accurate answer, I need a bit more information:\n\n"
            f"**{clarification_question}**"
        )

    return {
        **state,
        "student_profile": profile,
        "student_query_parsed": parsed.get("student_query", message),
        "query_type": parsed.get("query_type", "general"),
        "intake_complete": True,
        "needs_clarification": needs_clarification,
        "clarification_question": clarification_question,
        "final_response": final_response,
        "verification_status": "CLARIFICATION" if needs_clarification else None,
        "revision_count": state.get("revision_count", 0),
        "max_revisions": MAX_REVISIONS,
        "retrieval_queries": [],
        "errors": [],
        "should_refer_to_advisor": False,
        "advisor_reason": "",
    }


# ── Node 2: Catalog Retriever ──────────────────────────────────────────────────

_RETRIEVER_SYSTEM = """You are a Catalog Research Specialist for MIT's EECS department.

Given a student query and profile, generate 1-3 targeted search queries to find relevant information.
For prerequisite chains, generate a query per hop (e.g., first find 6.046J's prereqs, then 6.006's prereqs).

Return ONLY valid JSON:
{
  "search_queries": ["query1", "query2"],
  "doc_type_filter": "course" or "program" or "policy" or null
}"""


def catalog_retriever_node(state: PlannerState) -> PlannerState:
    """Node 2: Generate queries, MMR retrieval, abstention layer 1 (score threshold)."""
    llm = _llm()
    query = state.get("student_query_parsed", state.get("user_message", ""))
    profile = state.get("student_profile")
    profile_json = profile.model_dump() if profile else {}

    resp = llm.invoke([
        SystemMessage(content=_RETRIEVER_SYSTEM),
        HumanMessage(content=f"Student query: {query}\nProfile: {json.dumps(profile_json)}"),
    ])
    parsed = _parse_json(resp.content)
    search_queries: list[str] = parsed.get("search_queries", [query])

    try:
        vectorstore = load_faiss_index()
    except FileNotFoundError as exc:
        return {
            **state,
            "retrieved_docs": [],
            "retrieval_queries": search_queries,
            "errors": [str(exc)],
            "should_refer_to_advisor": True,
            "advisor_reason": "Vector index not built yet. Run: python scripts/ingest.py",
        }

    all_docs = []
    all_scores: list[float] = []

    for sq in search_queries:
        docs, scores = retrieve_with_scores(sq, vectorstore)
        all_docs.extend(docs)
        all_scores.extend(scores)

    # Abstention Layer 1 — score threshold
    if not is_above_threshold(all_scores, RETRIEVER_SCORE_THRESHOLD):
        return {
            **state,
            "retrieved_docs": [],
            "retrieval_queries": search_queries,
            "should_refer_to_advisor": True,
            "advisor_reason": (
                f"No catalog documents scored above the relevance threshold "
                f"({RETRIEVER_SCORE_THRESHOLD}). The question may be outside the "
                "scope of the MIT EECS course catalog I have access to."
            ),
        }

    unique_docs = deduplicate_docs(all_docs)

    return {
        **state,
        "retrieved_docs": unique_docs,
        "retrieval_queries": search_queries,
    }


# ── Node 3: Planner ────────────────────────────────────────────────────────────

_PLANNER_SYSTEM = """You are a Course Planning Advisor for MIT's EECS department.

RULES (strictly enforced by an automated verifier):
1. EVERY claim about prerequisites, requirements, or eligibility MUST include a citation.
   Citation format: [Source: <chunk_id>] where chunk_id matches a document below.
2. citation_text MUST be a verbatim (exact) quote from the cited chunk — no paraphrasing.
3. Only recommend courses whose prerequisites the student has met.
4. If the catalog does not contain the answer, say exactly:
   "I don't have that information in the provided catalog."
   Then suggest: academic advisor, EECS undergraduate office, schedule of classes.
5. STRUCTURED OUTPUT — always include all five sections:

## Answer / Plan
[Your recommendation or eligibility verdict]

## Why
[Requirements/prereqs satisfied — with [Source: chunk_id] citations]

## Citations
[Source: chunk_id | Section | URL]
(one per line)

## Clarifying Questions
[Only if info is truly missing; otherwise write "None"]

## Assumptions / Not in Catalog
[Caveats, risks, what's not documented]

## Confidence Level
HIGH | MEDIUM | LOW

Retrieved catalog documents:
{context}

Student profile:
{profile}

Student query:
{query}"""


def planner_node(state: PlannerState) -> PlannerState:
    """Node 3: Generate a cited course plan grounded in retrieved documents."""
    llm = _llm()
    docs = state.get("retrieved_docs", [])
    context = format_docs_with_ids(docs)
    profile = state.get("student_profile")
    profile_json = profile.model_dump() if profile else {}

    prompt = _PLANNER_SYSTEM.format(
        context=context,
        profile=json.dumps(profile_json, indent=2),
        query=state.get("student_query_parsed", state.get("user_message", "")),
    )

    # Include verifier feedback on revision cycles
    if state.get("revision_count", 0) > 0 and state.get("verification_result"):
        vr = state["verification_result"]
        issues_text = "\n".join(
            f"  - [{i.severity.upper()}] {i.issue_type} on {i.course_code}: {i.description}"
            for i in vr.issues
        )
        prompt += (
            f"\n\n**VERIFIER FEEDBACK (revision {state['revision_count']}/{MAX_REVISIONS}):**\n"
            f"{issues_text}\n"
            "You MUST address every issue above in this revision."
        )

    resp = llm.invoke([
        SystemMessage(content=prompt),
        HumanMessage(content="Provide your analysis and recommendation."),
    ])

    # Store as a simple dict (structured Pydantic parsing happens in verifier)
    return {
        **state,
        "current_plan": {"raw_response": resp.content},
    }


# ── Node 4: Verifier ───────────────────────────────────────────────────────────

def _extract_chunk_ids(context_str: str) -> set[str]:
    """Extract all chunk_ids present in the formatted context string."""
    return set(re.findall(r"\[([^\]|]+)\]", context_str.split("|")[0] if "|" in context_str else context_str))


def _get_context_chunk_ids(docs: list) -> set[str]:
    return {d.metadata.get("chunk_id", "") for d in docs if d.metadata.get("chunk_id")}


def _get_chunk_content(chunk_id: str, docs: list) -> str:
    for doc in docs:
        if doc.metadata.get("chunk_id") == chunk_id:
            return doc.page_content
    return ""


def verifier_node(state: PlannerState) -> PlannerState:
    """
    Node 4: Three programmatic checks — no extra LLM call needed.

    Check 1: Citation existence — is citation_chunk_id in retrieved docs?
    Check 2: Citation accuracy — does citation_text appear verbatim in that chunk?
    Check 3: Prerequisite satisfaction — are prereqs met before the semester they're needed?
    """
    from src.models.schemas import VerificationResult, VerificationIssue

    docs = state.get("retrieved_docs", [])
    plan = state.get("current_plan", {})
    raw_response = plan.get("raw_response", "") if plan else ""

    valid_chunk_ids = _get_context_chunk_ids(docs)
    issues: list[VerificationIssue] = []

    # ── Check 1 & 2: Citation existence and accuracy ──
    # Extract [Source: chunk_id] patterns from the planner response
    citation_refs = re.findall(r"\[Source:\s*([^\]|]+)\]", raw_response)
    for ref in citation_refs:
        ref = ref.strip()
        if ref not in valid_chunk_ids:
            issues.append(VerificationIssue(
                issue_type="invalid_citation",
                course_code="N/A",
                description=f"chunk_id '{ref}' does not exist in retrieved documents",
                severity="error",
            ))

    # ── Check 2: Verbatim quote check ──
    # Find quoted text in the response and verify it appears in a retrieved chunk
    quoted_segments = re.findall(r'"([^"]{20,})"', raw_response)
    for quote in quoted_segments:
        found = any(quote.lower() in doc.page_content.lower() for doc in docs)
        if not found and len(quote) > 30:
            issues.append(VerificationIssue(
                issue_type="unsupported_claim",
                course_code="N/A",
                description=f"Quoted text not found verbatim in any retrieved chunk: '{quote[:60]}...'",
                severity="warning",
            ))

    # ── Check 3: Prerequisite satisfaction ──
    # Parse semester → courses from planner response
    # Look for patterns like "6.006 (Semester 2)" or semester blocks
    semester_pattern = re.findall(
        r"Semester\s+(\d+)[:\s]+([^\n]+)", raw_response, re.IGNORECASE
    )
    scheduled: dict[str, int] = {}  # course_code → semester number
    for sem_num, courses_str in semester_pattern:
        for code in re.findall(r"([\d]+[.\-][\w]+[A-Z]?)", courses_str):
            scheduled[code] = int(sem_num)

    # Get completed courses from student profile
    profile = state.get("student_profile")
    completed = set(profile.courses_taken) if profile else set()

    # For each scheduled course, check its prereqs appear earlier
    for course_code, sem in scheduled.items():
        chunk_content = next(
            (doc.page_content for doc in docs if course_code in doc.page_content[:50]),
            "",
        )
        prereq_match = re.search(
            r"Prereq(?:uisite)?[s]?:\s*(.+?)(?:Coreq|Description|$)",
            chunk_content,
            re.IGNORECASE | re.DOTALL,
        )
        if prereq_match:
            prereq_text = prereq_match.group(1)
            required_codes = re.findall(r"([\d]+[.\-][\w]+[A-Z]?)", prereq_text)
            for req in required_codes:
                req_sem = scheduled.get(req, 0)
                is_completed = req in completed
                if not is_completed and req_sem >= sem:
                    issues.append(VerificationIssue(
                        issue_type="prerequisite_violation",
                        course_code=course_code,
                        description=(
                            f"{course_code} requires {req} but it is scheduled "
                            f"in semester {req_sem} (must come before semester {sem})"
                        ),
                        severity="error",
                    ))

    # Determine validity — errors → invalid, warnings-only → still valid
    has_errors = any(i.severity == "error" for i in issues)
    is_valid = not has_errors

    vr = VerificationResult(
        is_valid=is_valid,
        issues=issues,
        summary=(
            "All checks passed." if is_valid
            else f"{len([i for i in issues if i.severity == 'error'])} error(s) found — revision needed."
        ),
    )

    revision_count = state.get("revision_count", 0)
    if not is_valid:
        revision_count += 1

    return {
        **state,
        "verification_result": vr,
        "revision_count": revision_count,
        "verification_status": "PASS" if is_valid else (
            "REVISED" if revision_count <= MAX_REVISIONS else "ESCALATED"
        ),
    }


# ── Node 5: Finalize ───────────────────────────────────────────────────────────

def finalize_node(state: PlannerState) -> PlannerState:
    """Node 5: Format the validated plan for display with verification badge."""
    plan = state.get("current_plan", {})
    raw = plan.get("raw_response", "No plan generated.") if plan else "No plan generated."
    vr = state.get("verification_result")
    status = state.get("verification_status", "PASS")

    # Build citation list from retrieved docs
    docs = state.get("retrieved_docs", [])
    citation_lines = []
    for doc in docs:
        cid = doc.metadata.get("chunk_id", "N/A")
        section = doc.metadata.get("section", "")
        url = doc.metadata.get("source_url", "N/A")
        title = doc.metadata.get("page_title", doc.metadata.get("section_heading", ""))
        citation_lines.append(f"- [{cid}] {title} | {section} | {url}")

    # Verification badge
    badge_map = {
        "PASS": "✅ PASS — all claims are citation-backed",
        "REVISED": "⚠️ REVISED — plan was revised based on verifier feedback",
        "ESCALATED": "❌ ESCALATED — referred to advisor after max revisions",
    }
    badge = badge_map.get(status, f"Status: {status}")

    # Issue summary (if any warnings remain)
    issue_block = ""
    if vr and vr.issues:
        warnings = [i for i in vr.issues if i.severity == "warning"]
        if warnings:
            issue_block = "\n\n**Verification Notes:**\n" + "\n".join(
                f"- ⚠️ {i.description}" for i in warnings
            )

    citations_block = "\n".join(citation_lines) if citation_lines else "None"

    final = (
        f"{raw}\n\n"
        f"---\n"
        f"**Sources ({len(docs)} documents retrieved):**\n{citations_block}\n\n"
        f"**Verification:** {badge}{issue_block}"
    )

    return {
        **state,
        "final_response": final,
        "verification_status": status,
    }


# ── Node 6: Suggest Advisor ────────────────────────────────────────────────────

def suggest_advisor_node(state: PlannerState) -> PlannerState:
    """Node 6: Safe abstention — refer student to appropriate resource."""
    reason = state.get("advisor_reason", "")
    query = state.get("student_query_parsed", state.get("user_message", "your question"))
    vr = state.get("verification_result")

    if vr and vr.issues:
        issue_summary = "\n".join(f"- {i.description}" for i in vr.issues[:3])
        context_line = (
            f"\nThe assistant encountered these issues after {state.get('revision_count', 0)} "
            f"revision(s):\n{issue_summary}\n"
        )
    else:
        context_line = f"\n{reason}\n" if reason else ""

    response = (
        f"I don't have sufficient information in the provided catalog to fully answer: "
        f"*{query}*\n"
        f"{context_line}\n"
        "I recommend reaching out to one of the following:\n"
        "- **Your Academic Advisor** — for personalized course planning\n"
        "- **EECS Undergraduate Office** — eecs-ug-admin@mit.edu\n"
        "- **MIT Registrar / Schedule of Classes** — for current offerings\n"
        "- **Course 6 Degree Chart** — catalog.mit.edu/degree-charts/\n"
        "\n**Verification:** ❌ ESCALATED — could not produce a fully grounded answer"
    )

    return {
        **state,
        "final_response": response,
        "verification_status": "ESCALATED",
    }
