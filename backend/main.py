import os
import secrets

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

app = FastAPI(title="AgencyFlow Business API")


class InquiryAnalysis(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    inquiry_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    email: str = Field(min_length=3)
    message: str = Field(min_length=1)

    budget_usd: float | None = Field(
        default=None, ge=0
    )

    classification: Literal[
        "QUALIFIED",
        "NEEDS_CLARIFICATION",
        "UNSUPPORTED",
        "MANUAL_REVIEW"
    ]

    requested_services: list[str]
    supported_services: list[str]
    unsupported_services: list[str]
    missing_information: list[str]
    sources: list[str]

    draft_response: str = Field(min_length=1)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/validate")
def validate_inquiry(
    data: InquiryAnalysis,
    x_internal_key: str = Header(default="")
):

    expected_key = os.environ["BACKEND_API_KEY"]

    if not secrets.compare_digest(
        x_internal_key, expected_key
    ):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized"
        )

    issues = []

    classification = data.classification

    # Rule 1: Company claims need evidence
    if not data.sources:
        issues.append("No source references")
        classification = "MANUAL_REVIEW"

    # Rule 2: Qualified leads must be complete
    if data.classification == "QUALIFIED":

        if data.missing_information:
            issues.append("Missing information")
            classification = "NEEDS_CLARIFICATION"

        if data.budget_usd is None:
            issues.append("Budget not confirmed")
            classification = "NEEDS_CLARIFICATION"

        if data.unsupported_services:
            issues.append("Unsupported services")
            classification = "MANUAL_REVIEW"

        if not data.supported_services:
            issues.append("No supported services")
            classification = "MANUAL_REVIEW"

    if not data.sources:
        classification = "MANUAL_REVIEW"

    return {
        **data.model_dump(),
        "classification": classification,
        "validation_issues": issues,
        "approval_required": True,
        "status": "pending_approval"
    }
from demo_routes import router as demo_router

app.include_router(demo_router)