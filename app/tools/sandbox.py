# Runs untrusted code and tests safely inside a Docker container.
#
# Safety: on YOUR machine we only write the code to a temp folder as text.
# It is executed ONLY inside a locked-down Docker container.
import logging
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

IMAGE_NAME = "code-review-sandbox"
DOCKERFILE = Path(__file__).resolve().parents[2] / "Dockerfile.sandbox"

# Temp folders go in your home folder because Docker (Colima / Docker Desktop)
# can only see folders it shares, and your home folder is shared by default.
WORK_DIR = Path.home() / ".code-review-sandbox"

TIMEOUT_SECONDS = 30  # kill the container after this long
MAX_OUTPUT_CHARS = 10_000  # don't return huge outputs


@dataclass
class SandboxResult:
    """What happened when the tests ran."""

    passed: bool  # True only if every test passed
    output: str  # what pytest printed (shortened if very long)
    timed_out: bool = False
    exit_code: int = -1  # pytest exit code (0 passed, 1 failed, 2+ errors)


def _docker(*args: str, timeout: int = 60) -> subprocess.CompletedProcess:
    """Run a docker command and capture its output (helper)."""
    try:
        return subprocess.run(
            ["docker", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        raise RuntimeError("Docker is not installed.")


def ensure_image() -> None:
    """Build the sandbox image the first time it is needed."""
    if _docker("image", "inspect", IMAGE_NAME).returncode == 0:
        return  # already built
    logger.info("Building sandbox image %s (first run only)...", IMAGE_NAME)
    build = _docker(
        "build", "-f", str(DOCKERFILE), "-t", IMAGE_NAME, str(DOCKERFILE.parent),
        timeout=600,
    )
    if build.returncode != 0:
        raise RuntimeError(f"Could not build sandbox image: {build.stderr[-500:]}")


def run_tests(code: str, test_code: str) -> SandboxResult:
    """Run pytest on the code inside Docker and report the result.

    The code is saved as solution.py, so tests should use
    "from solution import ...". Raises RuntimeError if Docker isn't working.
    """
    ensure_image()

    # A unique name lets us force-remove this exact container on timeout.
    container_name = f"sandbox-{uuid.uuid4().hex[:12]}"

    WORK_DIR.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK_DIR) as folder:
        # Write the files as plain text. Nothing is executed here.
        Path(folder, "solution.py").write_text(code, encoding="utf-8")
        Path(folder, "test_solution.py").write_text(test_code, encoding="utf-8")
        # Let the non-root container user read the files.
        Path(folder).chmod(0o755)
        for file in Path(folder).iterdir():
            file.chmod(0o644)

        command = [
            "run",
            "--rm",  # delete the container when it finishes
            "--name", container_name,
            "--network", "none",  # no internet or local network
            "--user", "10001:10001",  # non-root user from the Dockerfile
            "--memory", "256m",  # max RAM
            "--memory-swap", "256m",  # no extra swap memory
            "--cpus", "0.5",  # at most half a CPU core
            "--pids-limit", "64",  # stops "fork bombs"
            "--read-only",  # the container's own files can't be changed
            "--tmpfs", "/tmp:rw,size=16m",  # small scratch space that vanishes
            "--cap-drop", "ALL",  # remove all special Linux permissions
            "--security-opt", "no-new-privileges",  # can't become root later
            "-v", f"{folder}:/sandbox:ro",  # our files, mounted read-only
            IMAGE_NAME,
        ]

        start = time.perf_counter()
        try:
            result = _docker(*command, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            # Stopping the docker command doesn't stop the container,
            # so remove it ourselves.
            _docker("rm", "-f", container_name)
            logger.warning("Sandbox timed out after %ss", TIMEOUT_SECONDS)
            return SandboxResult(
                passed=False,
                output=f"Tests took longer than {TIMEOUT_SECONDS}s and were stopped.",
                timed_out=True,
            )

    # pytest exit codes: 0 = all passed, 1 = some failed, 2-5 = errors.
    # Anything else (like 125) means Docker itself had a problem.
    if result.returncode not in (0, 1, 2, 3, 4, 5, 137):
        raise RuntimeError(f"Docker error: {result.stderr.strip()[-500:]}")

    logger.info(
        "Sandbox finished in %.1fs with exit code %d",
        time.perf_counter() - start,
        result.returncode,
    )
    output = (result.stdout + result.stderr)[-MAX_OUTPUT_CHARS:]
    if result.returncode == 137:  # 137 = killed, usually out of memory
        output += "\nKilled: the code used too much memory."
    return SandboxResult(
        passed=result.returncode == 0, output=output, exit_code=result.returncode
    )
