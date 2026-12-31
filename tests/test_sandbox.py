# Tests for app/tools/sandbox.py. These use the REAL Docker sandbox and are
# skipped automatically if Docker isn't running.
import shutil
import subprocess

import pytest

from app.agents.test_writer import is_confirmed
from app.tools import sandbox
from app.tools.sandbox import SandboxResult, run_tests


def docker_is_running() -> bool:
    if shutil.which("docker") is None:
        return False
    result = subprocess.run(["docker", "info"], capture_output=True, check=False)
    return result.returncode == 0


needs_docker = pytest.mark.skipif(not docker_is_running(), reason="Docker not running")

CODE = "def add(a, b):\n    return a + b\n"


@needs_docker
def test_passing_test():
    result = run_tests(CODE, "from solution import add\ndef test_ok():\n    assert add(2, 3) == 5\n")
    assert result.passed
    assert result.exit_code == 0


@needs_docker
def test_failing_test():
    result = run_tests(CODE, "from solution import add\ndef test_bad():\n    assert add(2, 3) == 6\n")
    assert not result.passed
    assert result.exit_code == 1


@needs_docker
def test_no_network():
    test = (
        "import socket\n"
        "def test_net():\n"
        "    socket.create_connection(('1.1.1.1', 80), timeout=3)\n"
    )
    result = run_tests("", test)
    assert not result.passed
    assert "Network is unreachable" in result.output


@needs_docker
def test_not_root_and_read_only():
    test = (
        "import os, pytest\n"
        "def test_user():\n"
        "    assert os.getuid() != 0\n"
        "def test_read_only():\n"
        "    with pytest.raises(OSError):\n"
        "        open('/sandbox/new.txt', 'w')\n"
    )
    assert run_tests("", test).passed


@needs_docker
def test_timeout_stops_and_removes_container(monkeypatch):
    monkeypatch.setattr(sandbox, "TIMEOUT_SECONDS", 5)
    result = run_tests("", "def test_loop():\n    while True:\n        pass\n")
    assert result.timed_out
    leftover = subprocess.run(
        ["docker", "ps", "-a", "-q", "--filter", "name=sandbox-"],
        capture_output=True, text=True, check=False,
    )
    assert leftover.stdout.strip() == ""


# is_confirmed() needs no Docker: it only reads a SandboxResult.

def test_confirmed_when_test_fails_normally():
    result = SandboxResult(passed=False, output="E assert 1 == 2\n1 failed in 0.01s", exit_code=1)
    assert is_confirmed(result)


def test_not_confirmed_when_test_passes():
    result = SandboxResult(passed=True, output="1 passed in 0.01s", exit_code=0)
    assert not is_confirmed(result)


def test_not_confirmed_on_import_error():
    result = SandboxResult(
        passed=False, output="E ImportError: cannot import name 'x'\n1 failed", exit_code=1
    )
    assert not is_confirmed(result)


def test_not_confirmed_on_collection_error():
    result = SandboxResult(passed=False, output="1 error in 0.01s", exit_code=2)
    assert not is_confirmed(result)


def test_not_confirmed_on_timeout():
    result = SandboxResult(passed=False, output="", timed_out=True)
    assert not is_confirmed(result)
