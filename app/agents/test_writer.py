# Agent that writes pytest tests for the submitted code.
#
# For each bug, the LLM writes a test that checks the CORRECT behaviour.
# We run it in the Docker sandbox: if it fails because of the bug,
# the bug is "confirmed".
#
# Note: names here avoid starting with "test" so pytest never mistakes
# them for real tests.
import logging

from pydantic import BaseModel

from app.llm import ask_llm
from app.schemas import Bug
from app.state import ReviewState
from app.tools.sandbox import SandboxResult, run_tests

logger = logging.getLogger(__name__)

# Only test this many bugs, to keep time and cost low.
MAX_BUGS_TO_TEST = 5

# If any of these appear, the TEST is broken, so it proves nothing about the bug.
BROKEN_TEST_ERRORS = (
    "SyntaxError",
    "IndentationError",
    "ImportError",
    "ModuleNotFoundError",
)

TEST_PROMPT = (
    "You write pytest tests that prove a bug exists. "
    "The user's code is saved in a file called solution.py, so import from it, "
    "for example: from solution import my_function. "
    "Write ONE short test function named test_bug that asserts the CORRECT, "
    "expected behaviour. It must FAIL while the bug exists and PASS once the "
    "bug is fixed. Use only pytest and the Python standard library. "
    "No network, no files, no randomness. Return only Python code, no markdown."
)


class GeneratedTest(BaseModel):
    """The shape we ask the LLM to answer in: just the test file."""

    test_code: str


def is_confirmed(result: SandboxResult) -> bool:
    """True only if the test failed because of the bug itself."""
    if result.timed_out:
        return False
    # Exit code 1 = tests ran and failed. 2+ = pytest couldn't even run them.
    if result.exit_code != 1:
        return False
    # A failing import or typo in the test doesn't prove the bug.
    if any(error in result.output for error in BROKEN_TEST_ERRORS):
        return False
    # pytest's last line looks like "1 failed in 0.01s" or "1 error in 0.01s".
    lines = [line for line in result.output.splitlines() if line.strip()]
    summary = lines[-1] if lines else ""
    return "failed" in summary and "error" not in summary


def check_bug(code: str, bug: Bug) -> Bug:
    """Write a test for one bug, run it, and return the updated bug."""
    question = (
        f"Code in solution.py:\n{code}\n\n"
        f"Bug on line {bug.line}: {bug.problem}\n"
        f"Correct behaviour after the fix: {bug.fix}"
    )
    answer = ask_llm(TEST_PROMPT, question, GeneratedTest)

    try:
        result = run_tests(code, answer.test_code)
        status = "confirmed" if is_confirmed(result) else bug.status
    except RuntimeError as error:
        # Docker isn't working: keep the old status instead of failing the review.
        logger.warning("test_writer: sandbox unavailable (%s)", error)
        status = bug.status

    logger.info("test_writer: bug on line %d -> %s", bug.line, status)

    # model_copy makes a new Bug with some fields changed.
    return bug.model_copy(update={"test_code": answer.test_code, "status": status})


def write_tests(state: ReviewState) -> dict:
    """Test the first MAX_BUGS_TO_TEST bugs; leave the rest unchanged."""
    bugs = state.get("bugs", [])
    tested = [check_bug(state["code"], bug) for bug in bugs[:MAX_BUGS_TO_TEST]]
    untested = bugs[MAX_BUGS_TO_TEST:]
    return {"bugs": tested + untested}
