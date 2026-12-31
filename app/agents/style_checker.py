# Agent that checks code style, using ruff results as input.
import logging

from app.state import ReviewState
from app.tools.ruff_tool import run_ruff

logger = logging.getLogger(__name__)


def style_checker(state: ReviewState) -> dict:
    """Run ruff on the code and store the results under "style_issues"."""
    issues = run_ruff(state["code"])
    logger.info("style_checker: %d style issues", len(issues))
    return {"style_issues": issues}
