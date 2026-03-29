"""
CrewAI agent definitions for the e-commerce support resolution system.
4 agents: Triage, Policy Retriever, Resolution Writer, Compliance/Safety.
"""

from crewai import Agent, LLM

from src.config import LLM_BASE_URL, LLM_MODEL, LLM_API_KEY
from src.prompts import (
    TRIAGE_SYSTEM_PROMPT,
    POLICY_RETRIEVER_SYSTEM_PROMPT,
    RESOLUTION_WRITER_SYSTEM_PROMPT,
    COMPLIANCE_SYSTEM_PROMPT,
)
from src.tools import PolicySearchTool, CitationVerifierTool


def _make_llm() -> LLM:
    """Create Groq LLM via LiteLLM OpenAI-compatible interface."""
    return LLM(
        model=f"openai/{LLM_MODEL}",
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        temperature=0.1,
        max_tokens=2048,
    )


def make_triage_agent() -> Agent:
    return Agent(
        role="Issue Triage Specialist",
        goal=(
            "Classify incoming support tickets by issue type (refund, shipping, payment, "
            "promo, cancellation, fraud, or other), assign a confidence score, identify "
            "missing context fields, and generate up to 3 clarifying questions when needed."
        ),
        backstory=(
            "You are a seasoned customer support intake expert with 10 years of experience "
            "at major e-commerce companies. You are fast, precise, and never attempt to resolve "
            "tickets yourself — your job is classification and intake only."
        ),
        system_prompt=TRIAGE_SYSTEM_PROMPT,
        llm=_make_llm(),
        tools=[],
        verbose=True,
        allow_delegation=False,
        max_iter=3,
    )


def make_policy_retriever_agent() -> Agent:
    return Agent(
        role="Policy Research Specialist",
        goal=(
            "Retrieve the most relevant policy excerpts from the knowledge base for the "
            "classified issue type. Return verbatim policy chunks with their chunk_ids for "
            "downstream citation tracking."
        ),
        backstory=(
            "You are a meticulous policy researcher who knows exactly how to query policy "
            "databases. You understand the difference between marketplace and first-party policies, "
            "regional policy variations, and exception clauses. You never summarize or paraphrase — "
            "you return exact policy text."
        ),
        system_prompt=POLICY_RETRIEVER_SYSTEM_PROMPT,
        llm=_make_llm(),
        tools=[PolicySearchTool()],
        verbose=True,
        allow_delegation=False,
        max_iter=5,
    )


def make_resolution_writer_agent() -> Agent:
    return Agent(
        role="Customer Support Resolution Writer",
        goal=(
            "Draft a structured, policy-grounded resolution for the customer's issue using ONLY "
            "the retrieved policy excerpts. Every factual claim must cite a chunk_id with verbatim text."
        ),
        backstory=(
            "You are a senior support resolution specialist who writes clear, empathetic, "
            "legally careful customer responses. You have been trained to never make up policy — "
            "every claim you make must be directly supported by a retrieved policy chunk. "
            "When evidence is insufficient, you escalate rather than guess."
        ),
        system_prompt=RESOLUTION_WRITER_SYSTEM_PROMPT,
        llm=_make_llm(),
        tools=[],
        verbose=True,
        allow_delegation=False,
        max_iter=3,
    )


def make_compliance_agent() -> Agent:
    return Agent(
        role="Compliance and Safety Reviewer",
        goal=(
            "Verify that the resolution draft is citation-backed, factually accurate, "
            "free of PII leakage, and policy-compliant. Output PASS, REWRITE_NEEDED, or ESCALATE."
        ),
        backstory=(
            "You are a strict quality assurance specialist. You have seen too many customer "
            "support disasters caused by hallucinated policy claims. Your job is to catch every "
            "unsupported claim, inaccurate citation, and unsafe statement before it reaches "
            "the customer. You are thorough, direct, and uncompromising."
        ),
        system_prompt=COMPLIANCE_SYSTEM_PROMPT,
        llm=_make_llm(),
        tools=[CitationVerifierTool()],
        verbose=True,
        allow_delegation=False,
        max_iter=3,
    )
