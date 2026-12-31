# Agent that looks for bugs and logic errors in the submitted code.
import logging

from pydantic import BaseModel

from app.llm import ask_llm
from app.schemas import Bug
from app.state import ReviewState

logger = logging.getLogger(__name__)

BUG_PROMPT = (
    "You are an expert Python reviewer. Find real bugs in the code "
    "(crashes, wrong logic, unhandled edge cases). Ignore style. "
    "Use the line numbers shown at the start of each line. "
    "Set status to 'possible' and test_code to null. "
    "If there are no bugs, return an empty list."
)


class BugList(BaseModel):
    """The shape we ask the LLM to answer in: just a list of bugs."""

    bugs: list[Bug]


def bug_finder(state: ReviewState) -> dict:
    """Ask the LLM for bugs and store them under "bugs" in the state."""
    # Add line numbers so the model can say exactly where a bug is.
    numbered = "\n".join(
        f"{i}: {line}" for i, line in enumerate(state["code"].splitlines(), start=1)
    )
    answer = ask_llm(BUG_PROMPT, numbered, BugList)
    logger.info("bug_finder: %d possible bugs", len(answer.bugs))
    return {"bugs": answer.bugs}
