"""
FastAPI application: exposes POST /review for AI code review.
"""

from __future__ import annotations

import os
import sys
import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Ensure project root is on PYTHONPATH when launching from varying directories.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import Base, engine
from backend.reviewer import ReviewerError, review_code

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Code Reviewer API",
    description="Review code with OpenAI: issues, suggestions, refactored code, and score.",
    version="1.0.0",
)
Base.metadata.create_all(bind=engine)

# Allow Streamlit (and local dev tools) to call the API from the browser or another origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ReviewRequest(BaseModel):
    """Incoming payload: raw source code to review."""

    code: str = Field(..., description="Source code to analyze")


class ReviewResponse(BaseModel):
    """Structured review result returned to clients."""

    score: float = Field(..., ge=0, le=10, description="Quality score 0–10")
    issues: list[str]
    suggestions: list[str]
    refactored_code: str
    problematic_lines: list[dict[str, str | int]] = Field(default_factory=list)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check for load balancers and local debugging."""
    return {"status": "ok"}


@app.post("/review", response_model=ReviewResponse)
def review_endpoint(body: ReviewRequest) -> ReviewResponse:
    """
    Run AI code review on the submitted code.

    Returns issues, suggestions, a refactored version when applicable, and a 0–10 score.
    """
    try:
        result = review_code(body.code)
        return ReviewResponse(**result)
    except ReviewerError as e:
        logger.warning("Review failed: %s", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message) from e
