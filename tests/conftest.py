# Shared test helpers ("fixtures"). pytest loads this file automatically.
import pytest

from app import config
from app.agents import bug_finder, test_writer
from app.tools.sandbox import SandboxResult


@pytest.fixture
def fake_llm(monkeypatch):
    """Replace OpenAI with fake answers, so tests are free, fast and repeatable.

    Tests change fake["bugs"] and fake["test_code"] to control the answers.
    """
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")
    fake = {
        "bugs": [],
        "test_code": "def test_bug():\n    assert False\n",
        "calls": 0,  # how many times the LLM was asked
    }

    def fake_ask_llm(system_prompt, user_prompt, output_model):
        fake["calls"] += 1
        if output_model is bug_finder.BugList:
            return output_model(bugs=fake["bugs"])
        return output_model(test_code=fake["test_code"])

    monkeypatch.setattr(bug_finder, "ask_llm", fake_ask_llm)
    monkeypatch.setattr(test_writer, "ask_llm", fake_ask_llm)
    return fake


@pytest.fixture
def fake_sandbox(monkeypatch):
    """Replace Docker with a fake result, so graph/API tests don't need Docker.

    Tests change fake["result"] to control what the "sandbox" returns.
    """
    fake = {"result": SandboxResult(passed=False, output="1 failed", exit_code=1)}
    monkeypatch.setattr(test_writer, "run_tests", lambda code, tests: fake["result"])
    return fake
