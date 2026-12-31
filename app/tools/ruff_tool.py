# Runs the ruff linter on code and returns its findings.
#
# Safety: ruff only READS the code as text. We never import, exec or run it.
import json
import logging
import subprocess
import sys
import tempfile
from pathlib import Path

from app.schemas import StyleIssue

logger = logging.getLogger(__name__)

# Stop ruff if it takes longer than this many seconds.
RUFF_TIMEOUT_SECONDS = 10


def run_ruff(code: str) -> list[StyleIssue]:
    """Lint the code with ruff and return a list of StyleIssue objects.

    Raises RuntimeError if ruff times out or crashes.
    """
    # A temporary folder is deleted automatically when the "with" block ends.
    with tempfile.TemporaryDirectory() as folder:
        file_path = Path(folder) / "submitted_code.py"
        file_path.write_text(code, encoding="utf-8")

        command = [
            sys.executable, "-m", "ruff", "check",  # use the ruff from our venv
            "--output-format=json",  # machine-readable output
            "--isolated",  # ignore any ruff config files on this computer
            "--no-cache",  # don't write a .ruff_cache folder
            str(file_path),
        ]

        try:
            result = subprocess.run(
                command,
                capture_output=True,  # collect stdout/stderr instead of printing
                text=True,  # give us strings, not bytes
                timeout=RUFF_TIMEOUT_SECONDS,
                check=False,  # exit code 1 just means "issues found", not an error
            )
        except subprocess.TimeoutExpired:
            logger.error("ruff timed out after %ss", RUFF_TIMEOUT_SECONDS)
            raise RuntimeError(f"ruff took longer than {RUFF_TIMEOUT_SECONDS}s")

    # Ruff exit codes: 0 = clean, 1 = issues found, 2+ = ruff itself failed.
    if result.returncode not in (0, 1):
        raise RuntimeError(f"ruff failed: {result.stderr.strip()}")

    # Turn each JSON item into a StyleIssue, e.g. "F401: `os` imported but unused".
    issues = []
    for item in json.loads(result.stdout or "[]"):
        issues.append(
            StyleIssue(
                line=item["location"]["row"],
                message=f"{item['code']}: {item['message']}",
            )
        )
    return issues
