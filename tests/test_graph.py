# Tests for the LangGraph workflow in app/graph.py (LLM and sandbox are faked).
from app.agents.test_writer import MAX_BUGS_TO_TEST
from app.graph import review_graph, run_review
from app.schemas import Bug
from app.tools.sandbox import SandboxResult


def test_graph_has_all_agents():
    nodes = set(review_graph.get_graph().nodes)
    assert {"bug_finder", "style_checker", "test_writer", "reviewer"} <= nodes


def test_no_bugs(fake_llm, fake_sandbox):
    report = run_review("x = 1\n")
    assert report.bugs == []
    assert report.style_issues == []


def test_duplicate_bugs_are_removed(fake_llm, fake_sandbox):
    fake_llm["bugs"] = [
        Bug(line=3, problem="Divides by zero", fix="a"),
        Bug(line=3, problem="divides  by ZERO", fix="b"),  # same, different case/spaces
        Bug(line=1, problem="Something else", fix="c"),
    ]
    report = run_review("a = 1\nb = 2\nc = a / 0\n")
    assert [bug.line for bug in report.bugs] == [1, 3]  # deduplicated and sorted


def test_failing_test_confirms_bug(fake_llm, fake_sandbox):
    fake_llm["bugs"] = [Bug(line=1, problem="p", fix="f")]
    report = run_review("x = 1\n")
    assert report.bugs[0].status == "confirmed"


def test_passing_test_keeps_bug_possible(fake_llm, fake_sandbox):
    fake_llm["bugs"] = [Bug(line=1, problem="p", fix="f")]
    fake_sandbox["result"] = SandboxResult(passed=True, output="1 passed", exit_code=0)
    report = run_review("x = 1\n")
    assert report.bugs[0].status == "possible"


def test_only_first_bugs_are_tested(fake_llm, fake_sandbox):
    fake_llm["bugs"] = [Bug(line=i, problem=f"bug {i}", fix="f") for i in range(1, 8)]
    report = run_review("x = 1\n")
    tested = [bug for bug in report.bugs if bug.test_code]
    assert len(tested) == MAX_BUGS_TO_TEST
    # 1 call to find bugs + 1 call per tested bug.
    assert fake_llm["calls"] == 1 + MAX_BUGS_TO_TEST


def test_style_issues_come_from_ruff(fake_llm, fake_sandbox):
    report = run_review("import os\n")
    assert any("F401" in issue.message for issue in report.style_issues)
