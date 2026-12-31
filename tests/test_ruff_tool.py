# Tests for app/tools/ruff_tool.py (runs the real ruff, no LLM involved).
import pytest

from app.tools import ruff_tool
from app.tools.ruff_tool import run_ruff


def test_clean_code_has_no_issues():
    assert run_ruff("x = 1\n") == []


def test_finds_issue_on_the_right_line():
    issues = run_ruff("x = 1\nimport os\n")
    unused = [issue for issue in issues if issue.message.startswith("F401")]
    assert len(unused) == 1
    assert unused[0].line == 2


def test_syntax_error_is_reported_not_crashed():
    issues = run_ruff("def broken(:\n")
    assert issues
    assert "invalid-syntax" in issues[0].message


def test_code_is_never_executed(tmp_path):
    marker = tmp_path / "ran.txt"
    run_ruff(f"open({str(marker)!r}, 'w').write('ran')\n")
    assert not marker.exists()


def test_timeout_raises(monkeypatch):
    monkeypatch.setattr(ruff_tool, "RUFF_TIMEOUT_SECONDS", 0.001)
    with pytest.raises(RuntimeError, match="longer than"):
        run_ruff("x = 1\n")
