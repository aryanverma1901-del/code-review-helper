# Tests for the FastAPI endpoints in app/main.py (LLM and sandbox are faked).
import openai
from fastapi.testclient import TestClient

from app import config
from app.agents import bug_finder
from app.main import MAX_CODE_CHARS, app
from app.schemas import Bug

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_empty_code_is_rejected(fake_llm):
    response = client.post("/review", json={"code": "   \n  "})
    assert response.status_code == 400
    assert fake_llm["calls"] == 0  # we never paid for an LLM call


def test_too_long_code_is_rejected(fake_llm):
    response = client.post("/review", json={"code": "x" * (MAX_CODE_CHARS + 1)})
    assert response.status_code == 413
    assert fake_llm["calls"] == 0


def test_missing_code_field_is_rejected():
    response = client.post("/review", json={})
    assert response.status_code == 422  # FastAPI/Pydantic validation error


def test_missing_api_key(monkeypatch):
    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    response = client.post("/review", json={"code": "x = 1"})
    assert response.status_code == 500
    assert "OPENAI_API_KEY" in response.json()["detail"]


def test_review_returns_report(fake_llm, fake_sandbox):
    fake_llm["bugs"] = [Bug(line=2, problem="divides by zero", fix="check len")]
    code = "import os\ndef avg(xs):\n    return sum(xs) / len(xs)\n"

    response = client.post("/review", json={"code": code})

    assert response.status_code == 200
    report = response.json()
    assert len(report["bugs"]) == 1
    assert report["bugs"][0]["status"] == "confirmed"
    assert report["bugs"][0]["test_code"]
    # ruff really ran and found the unused import on line 1.
    assert any("F401" in issue["message"] for issue in report["style_issues"])


def test_openai_error_becomes_502(fake_llm, monkeypatch):
    def broken_llm(*args):
        raise openai.OpenAIError("service unavailable")

    monkeypatch.setattr(bug_finder, "ask_llm", broken_llm)
    response = client.post("/review", json={"code": "x = 1"})
    assert response.status_code == 502
    assert "service unavailable" in response.json()["detail"]
