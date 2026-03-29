import re
import json
import logging
from typing import Optional, Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from src.config import (
    FAISS_INDEX_PATH,
    RETRIEVER_SCORE_THRESHOLD,
    POLICY_CATEGORY_MAP,
)
from src.ingestion.indexer import retrieve_policy, load_chunk_metadata, format_chunks_for_agent
from src.models.schemas import PolicySearchResult, ComplianceCheckResult, ComplianceIssue

log = logging.getLogger(__name__)


class PolicySearchInput(BaseModel):
    query: str = Field(..., description="Search query describing the policy situation")
    policy_category: Optional[str] = Field(
        None,
        description="Policy category filter: returns | cancellations | shipping | promotions | disputes"
    )
    region: Optional[str] = Field(None, description="Region filter, e.g. 'US', 'EU', 'IN'")


class PolicySearchTool(BaseTool):
    name: str = "PolicySearchTool"
    description: str = (
        "Search the e-commerce policy knowledge base using semantic MMR retrieval. "
        "Returns relevant policy excerpts with chunk_ids for citation. "
        "Use policy_category to filter by issue type (returns, cancellations, shipping, promotions, disputes)."
    )
    args_schema: Type[BaseModel] = PolicySearchInput

    def _run(self, query: str, policy_category: Optional[str] = None, region: Optional[str] = None) -> str:
        try:
            result: PolicySearchResult = retrieve_policy(
                query=query,
                policy_category=policy_category,
                region=region,
                index_path=FAISS_INDEX_PATH,
            )
            if result.below_threshold:
                return (
                    f"BELOW_THRESHOLD: No relevant policy found (max score: {result.max_score:.3f}, "
                    f"threshold: {RETRIEVER_SCORE_THRESHOLD}). Escalation recommended."
                )
            return format_chunks_for_agent(result)
        except Exception as e:
            log.error(f"PolicySearchTool error: {e}")
            return f"ERROR: Policy search failed — {e}"


class CitationVerifierInput(BaseModel):
    resolution_json: str = Field(..., description="JSON string of the ResolutionOutput to verify")
    retrieved_chunk_ids: list[str] = Field(
        ..., description="List of chunk_ids that were actually retrieved in this session"
    )


class CitationVerifierTool(BaseTool):
    name: str = "CitationVerifierTool"
    description: str = (
        "Programmatically verify citations in a resolution draft. "
        "Checks: (1) chunk_id existence in retrieved set, "
        "(2) verbatim_text accuracy against source chunk, "
        "(3) basic policy contradiction scan. "
        "Returns a ComplianceCheckResult JSON."
    )
    args_schema: Type[BaseModel] = CitationVerifierInput

    def _run(self, resolution_json: str, retrieved_chunk_ids: list[str]) -> str:
        issues: list[ComplianceIssue] = []


        try:
            resolution = json.loads(resolution_json)
        except json.JSONDecodeError as e:
            return json.dumps({
                "status": "REWRITE_NEEDED",
                "issues": [{"issue_type": "parse_error", "detail": f"Invalid JSON: {e}"}],
                "revision_feedback": "The resolution output is not valid JSON. Please output a valid ResolutionOutput JSON.",
            })

        citations = resolution.get("citations", [])
        decision = resolution.get("decision", "")
        rationale = resolution.get("rationale", "")


        chunk_meta = load_chunk_metadata(FAISS_INDEX_PATH)


        for cit in citations:
            cid = cit.get("chunk_id", "")
            if cid not in retrieved_chunk_ids:
                issues.append(ComplianceIssue(
                    issue_type="missing_citation",
                    detail=f"chunk_id '{cid}' was not in the retrieved document set.",
                    chunk_id=cid,
                ))


        for cit in citations:
            cid = cit.get("chunk_id", "")
            verbatim = cit.get("verbatim_text", "").strip().lower()
            if cid in chunk_meta and verbatim:
                source_text = chunk_meta[cid].get("text", "").lower()

                words = verbatim.split()
                if words:
                    found = sum(1 for w in words if w in source_text)
                    accuracy = found / len(words)
                    if accuracy < 0.75:
                        issues.append(ComplianceIssue(
                            issue_type="inaccurate_citation",
                            detail=(
                                f"verbatim_text for '{cid}' does not match source "
                                f"(accuracy: {accuracy:.0%}). Ensure you copy text verbatim."
                            ),
                            chunk_id=cid,
                        ))
            elif cid in chunk_meta and not verbatim:
                issues.append(ComplianceIssue(
                    issue_type="inaccurate_citation",
                    detail=f"verbatim_text is empty for citation '{cid}'.",
                    chunk_id=cid,
                ))


        if decision not in ("needs_escalation",) and not citations:
            issues.append(ComplianceIssue(
                issue_type="missing_citation",
                detail="Resolution makes a decision without any citations. At least one citation is required.",
            ))


        contradiction_patterns = [
            (r"\bno refund\b", r"\bapprove.{0,30}refund\b"),
            (r"\bfinal sale\b", r"\bapprove\b"),
            (r"\bnon.returnable\b", r"\bapprove.{0,30}return\b"),
        ]
        for policy_pat, decision_pat in contradiction_patterns:
            chunk_texts = " ".join(
                chunk_meta.get(cid, {}).get("text", "") for cid in retrieved_chunk_ids
            ).lower()
            if re.search(policy_pat, chunk_texts) and re.search(decision_pat, rationale.lower()):
                issues.append(ComplianceIssue(
                    issue_type="policy_violation",
                    detail=f"Resolution decision may contradict policy rule: '{policy_pat}'.",
                ))


        if not issues:
            status = "PASS"
            feedback = ""
        else:
            critical = [i for i in issues if i.issue_type in ("policy_violation",)]
            status = "ESCALATE" if critical else "REWRITE_NEEDED"
            feedback = "Fix the following issues:\n" + "\n".join(
                f"- [{i.issue_type}] {i.detail}" for i in issues
            )

        result = ComplianceCheckResult(status=status, issues=issues, revision_feedback=feedback)
        return result.model_dump_json(indent=2)
