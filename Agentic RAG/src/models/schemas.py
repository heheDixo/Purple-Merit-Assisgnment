from typing import Optional
from pydantic import BaseModel, Field


class StudentProfile(BaseModel):
    courses_taken: list[str] = Field(
        default_factory=list,
        description="Completed course codes, e.g. ['6.100A', '18.01']",
    )
    target_program: Optional[str] = Field(
        default=None,
        description="Target degree program, e.g. '6-3', '6-2'",
    )
    current_semester: Optional[str] = Field(
        default=None,
        description="Current planning semester, e.g. 'Fall 2026'",
    )
    total_semesters_remaining: Optional[int] = Field(
        default=None,
        description="Number of semesters remaining",
    )
    max_courses_per_term: Optional[int] = Field(
        default=4,
        description="Maximum courses per semester",
    )
    additional_constraints: list[str] = Field(
        default_factory=list,
        description="Any other constraints or preferences",
    )


class PlannedCourse(BaseModel):
    course_code: str = Field(description="MIT course code, e.g. '6.006'")
    course_name: str = Field(description="Full course name")
    semester: str = Field(description="Semester when this course is planned")
    citation_chunk_id: str = Field(
        description="chunk_id from a retrieved document that supports this recommendation"
    )
    citation_text: str = Field(
        description="Verbatim quote from the cited chunk supporting this recommendation"
    )
    prerequisites: list[str] = Field(
        default_factory=list,
        description="List of prerequisite course codes",
    )
    credits: int = Field(default=12, description="Course credit units")
    rationale: str = Field(description="Why this course is recommended")


class CoursePlan(BaseModel):
    planned_courses: list[PlannedCourse] = Field(
        description="Ordered list of planned courses with citations"
    )
    summary: str = Field(description="Plain-language summary of the plan")
    assumptions: list[str] = Field(
        default_factory=list,
        description="Assumptions or information not in the catalog",
    )
    confidence: str = Field(
        default="MEDIUM",
        description="Confidence level: HIGH | MEDIUM | LOW",
    )


class VerificationIssue(BaseModel):
    issue_type: str = Field(
        description="One of: invalid_citation | unsupported_claim | prerequisite_violation | missing_prereq"
    )
    course_code: str = Field(description="Course code related to the issue")
    description: str = Field(description="Detailed description of the issue")
    severity: str = Field(description="error | warning")


class VerificationResult(BaseModel):
    is_valid: bool = Field(description="True if the plan passes all checks")
    issues: list[VerificationIssue] = Field(default_factory=list)
    summary: str = Field(description="Summary of verification outcome")


class IntakeResult(BaseModel):
    student_query: str = Field(description="The student's core question, rephrased clearly")
    student_profile: StudentProfile
    query_type: str = Field(
        description="One of: prerequisite_check | course_plan | program_requirement | policy_question | general"
    )
    needs_clarification: bool = Field(description="True if critical info is missing")
    clarification_question: str = Field(
        default="",
        description="The single most important clarifying question (if needed)",
    )


class RetrieverQueries(BaseModel):
    search_queries: list[str] = Field(
        description="1-3 targeted search queries to retrieve relevant catalog information"
    )
    doc_type_filter: Optional[str] = Field(
        default=None,
        description="Optional filter: course | program | policy",
    )
