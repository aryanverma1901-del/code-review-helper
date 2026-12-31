# Agent that combines all findings into one final review.
import logging

from app.schemas import ReviewReport
from app.state import ReviewState

logger = logging.getLogger(__name__)


def reviewer(state: ReviewState) -> dict:
    """Remove duplicate bugs and build the final ReviewReport."""
    unique_bugs = []
    seen = set()
    for bug in state.get("bugs", []):
        # Two bugs are "the same" if they are on the same line and describe
        # the same problem (ignoring upper/lower case and extra spaces).
        key = (bug.line, " ".join(bug.problem.lower().split()))
        if key not in seen:
            seen.add(key)
            unique_bugs.append(bug)

    removed = len(state.get("bugs", [])) - len(unique_bugs)
    logger.info("reviewer: kept %d bugs, removed %d duplicates", len(unique_bugs), removed)

    # Sort by line number so the report reads top to bottom.
    unique_bugs.sort(key=lambda bug: bug.line)

    report = ReviewReport(
        bugs=unique_bugs,
        style_issues=state.get("style_issues", []),
    )
    return {"report": report}
