from typing import Annotated, Optional, TypedDict
from operator import add
from langchain_core.documents import Document
from src.models.schemas import StudentProfile, CoursePlan, VerificationResult


class PlannerState(TypedDict, total=False):

    user_message: str
    conversation_history: list[dict]


    student_profile: Optional[StudentProfile]
    student_query_parsed: str
    query_type: str
    intake_complete: bool
    needs_clarification: bool
    clarification_question: str


    retrieved_docs: list[Document]

    retrieval_queries: Annotated[list[str], add]


    current_plan: Optional[CoursePlan]


    verification_result: Optional[VerificationResult]
    revision_count: int
    max_revisions: int


    errors: Annotated[list[str], add]


    should_refer_to_advisor: bool
    advisor_reason: str


    final_response: str
    verification_status: str
