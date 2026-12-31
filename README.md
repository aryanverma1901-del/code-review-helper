# code-review-helper

A multi-agent Python code reviewer. Paste a Python snippet and it:

1. asks an LLM (OpenAI) to find bugs,
2. lints the code with [ruff](https://docs.astral.sh/ruff/),
3. writes a pytest test for each suspected bug and runs it in a locked-down Docker sandbox,
4. merges everything into one report with **confirmed bugs**, **possible bugs** and **style issues**.

Built with FastAPI, Pydantic, LangGraph, OpenAI, Streamlit, ruff, pytest and Docker.

## How it works

```mermaid
flowchart TD
    UI["Streamlit UI<br/>ui/streamlit_app.py"] -->|POST /review| API["FastAPI<br/>app/main.py"]
    API -->|"checks: not empty, ≤ 20,000 chars, API key set"| START((start))
    START --> BF["bug_finder<br/>LLM finds possible bugs"]
    START --> SC["style_checker<br/>ruff, JSON output"]
    BF --> TW["test_writer<br/>LLM writes a test per bug (max 5)"]
    TW -->|"test + code"| SB[["Docker sandbox<br/>pytest, no network, non-root"]]
    SB -->|"failed because of the bug → confirmed"| TW
    TW --> RV["reviewer<br/>removes duplicates, sorts by line"]
    SC --> RV
    RV -->|ReviewReport JSON| API
```

`bug_finder` and `style_checker` run in parallel. `reviewer` waits for both branches.

A bug is marked **confirmed** only if its test ran and **failed** in the sandbox
(pytest exit code 1) and the output shows no `SyntaxError`, `IndentationError`,
`ImportError` or `ModuleNotFoundError`. Otherwise it stays **possible**.

### Project layout

```
app/
  main.py          FastAPI app: GET /health, POST /review, logging setup
  config.py        reads OPENAI_API_KEY, MODEL_NAME, LOG_LEVEL from .env
  schemas.py       Pydantic models: ReviewRequest, Bug, StyleIssue, ReviewReport
  llm.py           ask_llm(): one OpenAI structured-output call
  state.py         shared LangGraph state
  graph.py         wires the agents together; run_review(code)
  agents/          bug_finder, style_checker, test_writer, reviewer
  tools/           ruff_tool (lint), sandbox (Docker pytest runner)
ui/streamlit_app.py  web page
eval/              20 sample functions + answers.json + evaluate.py
tests/             pytest suite (LLM is mocked)
Dockerfile.sandbox image used by the sandbox
```

## Setup

Requires Python 3.10+ (developed on 3.12) and Docker.

```bash
# 1. Python packages
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Docker (macOS without Docker Desktop: Colima is a free alternative)
brew install colima docker
colima start
docker info            # should print server details

# 3. Settings: create/edit .env in the project folder
OPENAI_API_KEY=sk-...
MODEL_NAME=gpt-4o-mini   # optional, this is the default
LOG_LEVEL=INFO           # optional: DEBUG, INFO, WARNING, ERROR
```

The sandbox image (`code-review-sandbox`) is built automatically the first time
a test runs. To build it yourself:
`docker build -f Dockerfile.sandbox -t code-review-sandbox .`

## Running

Start the API and the UI in two terminals (with the venv activated):

```bash
uvicorn app.main:app --reload            # API on http://localhost:8000 (docs at /docs)
streamlit run ui/streamlit_app.py        # UI on http://localhost:8501
```

Set `API_URL` if the UI should call an API somewhere other than `http://localhost:8000`.

Or call the API directly:

```bash
curl -X POST http://localhost:8000/review \
  -H "Content-Type: application/json" \
  -d '{"code": "def avg(xs):\n    return sum(xs) / len(xs)\n"}'
```

| Status | Meaning |
|---|---|
| 200 | `{"bugs": [...], "style_issues": [...]}` |
| 400 | code is empty |
| 413 | code is longer than 20,000 characters |
| 422 | request body is missing `code` |
| 500 | `OPENAI_API_KEY` is missing |
| 502 | OpenAI or ruff failed (the message says which) |

Logs (request size, agent results, LLM call times, sandbox exit codes) are printed
to the API terminal. The submitted code and the API key are never logged.

## Tests

```bash
python -m pytest -q
```

The LLM is replaced with fake answers, so the tests are free and need no API key.
The sandbox tests use the real Docker sandbox and are skipped if Docker isn't running.
When this README was written, all 29 tests passed with Docker running.

## Evaluation

`eval/samples/` has 20 small functions: 15 with one known bug and 5 correct ones.
`eval/samples/answers.json` lists the line(s) where each bug is.

```bash
python -m eval.evaluate
```

It reports **bugs caught** (a reported bug lands on an expected line), how many of
those were **confirmed** by a sandbox test, **false alarms** (bugs reported on correct
files) and extra reports on buggy files. It needs a real `OPENAI_API_KEY` and makes
roughly 20–35 OpenAI calls.

**Results:** none yet. The evaluation has not been run with a real model.
The scoring logic was only checked with a fake LLM, and the sample answers were checked
by running hand-written tests in the sandbox (all 15 buggy samples fail, all 5 correct
ones pass).

## Limitations

- **The LLM is not reliable.** It can miss bugs, invent bugs, or give the wrong line.
  "Possible" bugs are unproven.
- **"Confirmed" depends on the LLM's test.** A failing test proves the code doesn't do
  what the *test* expects. If the LLM misunderstood the intended behaviour, a wrong
  expectation can still "confirm" a bug.
- **Only the first 5 bugs are tested**, to limit time and cost. The rest stay "possible".
- **Duplicates are removed only when they're on the same line with the same text**
  (ignoring case and spaces). Reworded duplicates are kept.
- **Single snippet only.** The code is saved as `solution.py`. The sandbox has only the
  standard library and pytest, so code that imports other packages can't be confirmed.
- **If Docker isn't running**, bugs silently stay "possible" (a warning is logged).
- **Sandbox limits:** no network, non-root user, 256 MB RAM, 0.5 CPU, 64 processes,
  read-only filesystem, 30 s timeout. Containers are not as strong a boundary as a
  separate VM. On macOS, Docker itself runs inside a VM (Colima or Docker Desktop).
  Temporary files go in `~/.code-review-sandbox` because Docker on macOS can only see
  shared folders such as your home folder.
- **ruff runs with its default rules** (`--isolated`), not your project's config.
- **No authentication or rate limiting** on the API, and each review is synchronous
  and can take a while. Don't expose it to the internet as-is.
- **The evaluation set is tiny** (20 one-function samples) and matches bugs by exact
  line number, so its scores won't reflect real-world code.
- **Automated tests mock OpenAI**, so the real OpenAI call is not covered by the test suite.
