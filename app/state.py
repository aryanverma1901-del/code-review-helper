# Defines the shared state that is passed between agents in the graph.
from typing import TypedDict

from app.schemas import Bug, ReviewReport, StyleIssue


class ReviewState(TypedDict, total=False):
    """A dictionary that every agent can read from and add to.

    total=False means keys can be missing until an agent fills them in.
    Each agent writes to its OWN key, so parallel agents never clash.
    """

    code: str  # the submitted code (set at the start)
    bugs: list[Bug]  # filled by bug_finder
    style_issues: list[StyleIssue]  # filled by style_checker
    report: ReviewReport  # filled by reviewer (the final answer)
