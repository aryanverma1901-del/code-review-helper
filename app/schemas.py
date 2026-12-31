# Pydantic models describing the shape of API requests and responses.
from pydantic import BaseModel


class ReviewRequest(BaseModel):
    """What the user sends us: the Python code to review."""

    code: str


class Bug(BaseModel):
    """One bug found in the code."""

    line: int  # line number where the bug is
    problem: str  # what is wrong
    fix: str  # how to fix it
    status: str = "possible"  # e.g. "possible" until a test confirms it
    test_code: str | None = None  # optional pytest code that shows the bug


class StyleIssue(BaseModel):
    """One style problem (for example, from ruff)."""

    line: int
    message: str


class ReviewReport(BaseModel):
    """The final result we send back to the user."""

    bugs: list[Bug] = []
    style_issues: list[StyleIssue] = []
