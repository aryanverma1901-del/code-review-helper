# FastAPI entry point: defines the HTTP endpoints that start a code review.
# Run with: uvicorn app.main:app --reload
import logging
import time

import openai
from fastapi import FastAPI, HTTPException

from app import config
from app.graph import run_review
from app.schemas import ReviewReport, ReviewRequest

# Set up logging once for the whole app. Every module then uses
# logging.getLogger(__name__) and its messages appear in the terminal.
logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Biggest piece of code we accept (in characters), to keep cost and time low.
MAX_CODE_CHARS = 20_000

app = FastAPI(title="code-review-helper")


@app.get("/health")
def health():
    """Simple check that the server is running."""
    return {"status": "ok"}


@app.post("/review", response_model=ReviewReport)
def review(request: ReviewRequest):
    """Run all review agents on the code and return the combined report."""
    code = request.code
    # Never log the code itself: it could contain secrets.
    logger.info("Review requested (%d characters)", len(code))

    # 1. Check the input before spending money on an API call.
    if not code.strip():
        logger.warning("Rejected: empty code")
        raise HTTPException(status_code=400, detail="Code must not be empty.")
    if len(code) > MAX_CODE_CHARS:
        logger.warning("Rejected: code too long (%d characters)", len(code))
        raise HTTPException(
            status_code=413,
            detail=f"Code is too long (max {MAX_CODE_CHARS} characters).",
        )
    if not config.OPENAI_API_KEY:
        logger.error("Rejected: OPENAI_API_KEY is missing")
        raise HTTPException(
            status_code=500, detail="OPENAI_API_KEY is missing from .env."
        )

    # 2. Run the agent graph. Turn OpenAI or ruff failures into a clear 502.
    start = time.perf_counter()
    try:
        report = run_review(code)
    except openai.OpenAIError as error:
        logger.error("LLM error: %s", error)
        raise HTTPException(status_code=502, detail=f"LLM error: {error}")
    except RuntimeError as error:
        logger.error("Review failed: %s", error)
        raise HTTPException(status_code=502, detail=f"Review failed: {error}")

    logger.info(
        "Review done in %.1fs: %d bugs, %d style issues",
        time.perf_counter() - start,
        len(report.bugs),
        len(report.style_issues),
    )
    return report
