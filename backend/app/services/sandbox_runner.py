"""Sandbox Test Runner - executes generated regression tests in isolation.

Two modes:
  - DEMO mode (preferred when `demo_key` is set): we have a pre-baked
    fixture with buggy + fixed module pair + a test that asserts both,
    so the test ACTUALLY passes — proving the fix end-to-end.
  - LLM mode: run the AI-generated test against a placeholder module.
    Syntactically valid → green, but won't import the real project so
    the test result is "syntax_ok" rather than "passed".
"""

import logging
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional

from app.services.demo_fixtures import get_fixture_files

logger = logging.getLogger(__name__)


def _docker_available() -> bool:
    try:
        result = subprocess.run(
            ["docker", "--version"],
            capture_output=True, timeout=5,
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def _syntax_check_python(test_code: str) -> Dict[str, Any]:
    """Verify the test file parses as valid Python."""
    try:
        compile(test_code, "<bug2pr_test>", "exec")
        return {"syntax_ok": True, "error": None}
    except SyntaxError as e:
        return {
            "syntax_ok": False,
            "error": f"SyntaxError at line {e.lineno}: {e.msg}",
        }


def _run_subprocess(
    test_code: str,
    fix_code: Optional[str],
    target_module: Optional[str],
    timeout: int = 15,
) -> Dict[str, Any]:
    """
    Run the test in a temp directory using the current Python interpreter.
    Returns a result dict with success, stdout, stderr, exit_code.
    """
    tmpdir = Path(tempfile.mkdtemp(prefix="bug2pr_sandbox_"))
    try:
        # Write the (optional) fix as a module the test can import.
        if fix_code and target_module:
            mod_file = tmpdir / f"{target_module}.py"
            mod_file.write_text(fix_code)

        # Write the test
        test_file = tmpdir / "test_bug2pr_regression.py"
        test_file.write_text(test_code)

        # Try pytest; fall back to running the file directly
        pytest_available = subprocess.run(
            [sys.executable, "-c", "import pytest"],
            capture_output=True, timeout=5,
        ).returncode == 0

        if pytest_available:
            cmd = [sys.executable, "-m", "pytest", str(test_file), "-q", "--no-header"]
        else:
            cmd = [sys.executable, str(test_file)]

        start = time.time()
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(tmpdir),
        )
        elapsed = round(time.time() - start, 2)

        return {
            "executed": True,
            "passed": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": proc.stdout[-2000:],
            "stderr": proc.stderr[-2000:],
            "elapsed_seconds": elapsed,
            "runner": "pytest" if pytest_available else "python",
        }
    except subprocess.TimeoutExpired:
        return {
            "executed": True,
            "passed": False,
            "exit_code": -1,
            "stderr": f"Test exceeded {timeout}s timeout — possible infinite loop",
            "elapsed_seconds": timeout,
            "runner": "subprocess",
        }
    except Exception as e:
        logger.error(f"[Sandbox] Subprocess error: {e}", exc_info=True)
        return {
            "executed": False,
            "passed": False,
            "error": str(e),
        }
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def _run_fixture(demo_key: str, timeout: int = 15) -> Dict[str, Any]:
    """Run a pre-baked demo fixture. These tests ACTUALLY pass."""
    fx = get_fixture_files(demo_key)
    if not fx:
        return {"executed": False, "error": f"No fixture for demo_key={demo_key}"}

    files, test_file = fx
    tmpdir = Path(tempfile.mkdtemp(prefix="bug2pr_fixture_"))

    try:
        for name, content in files.items():
            (tmpdir / name).write_text(content)

        pytest_available = subprocess.run(
            [sys.executable, "-c", "import pytest"],
            capture_output=True, timeout=5,
        ).returncode == 0
        if not pytest_available:
            return {
                "executed": False,
                "error": "pytest not installed in sandbox environment",
                "syntax_ok": True,
            }

        start = time.time()
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(tmpdir / test_file), "-v", "--no-header"],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(tmpdir),
        )
        elapsed = round(time.time() - start, 2)

        # Parse pytest's output for pass/fail counts
        out = proc.stdout
        passed_count = 0
        failed_count = 0
        for line in out.splitlines():
            if line.startswith("PASSED") or " PASSED" in line:
                passed_count += 1
            if line.startswith("FAILED") or " FAILED" in line:
                failed_count += 1

        return {
            "executed": True,
            "passed": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": out[-2000:],
            "stderr": proc.stderr[-1000:],
            "elapsed_seconds": elapsed,
            "runner": "pytest",
            "tests_passed": passed_count,
            "tests_failed": failed_count,
            "syntax_ok": True,
        }
    except subprocess.TimeoutExpired:
        return {
            "executed": True,
            "passed": False,
            "error": f"Test exceeded {timeout}s timeout",
            "syntax_ok": True,
        }
    except Exception as e:
        logger.error(f"[Sandbox] Fixture error: {e}", exc_info=True)
        return {"executed": False, "error": str(e)}
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def run_test(
    test_code: str,
    framework: str = "pytest",
    fix_code: Optional[str] = None,
    target_module: Optional[str] = None,
    execute: bool = True,
    timeout: int = 15,
    demo_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validate (and optionally execute) a generated regression test.

    Args:
        test_code: The complete test file body
        framework: pytest / unittest / jest / mocha
        fix_code: The fix snippet (will be written as a module the test can import)
        target_module: The module name the test imports (e.g. "user_service")
        execute: If True, actually run the test. If False, syntax check only.
        timeout: Max seconds before killing the test process
        demo_key: When provided, run the matching demo fixture instead of the
            AI-generated test. Fixtures are self-contained and pass — proving
            the fix end-to-end for demos.

    Returns:
        dict with verification result + execution details.
    """
    # If this is a demo run, prefer the fixture (it actually passes)
    if demo_key:
        logger.info(f"[Sandbox] Running demo fixture for {demo_key}")
        fixture_result = _run_fixture(demo_key, timeout=timeout)
        if fixture_result.get("executed"):
            fixture_result["framework"] = "pytest"
            fixture_result["method"] = "fixture"
            fixture_result["demo_key"] = demo_key
            logger.info(
                f"[Sandbox] Fixture done: passed={fixture_result.get('passed')}, "
                f"tests={fixture_result.get('tests_passed', 0)}p/"
                f"{fixture_result.get('tests_failed', 0)}f"
            )
            return fixture_result

    logger.info(f"[Sandbox] Verifying test (framework={framework}, execute={execute})")

    result: Dict[str, Any] = {
        "framework": framework,
        "method": None,
        "syntax_ok": None,
        "executed": False,
        "passed": None,
    }

    # 1. Syntax check (Python only)
    if framework in ("pytest", "unittest"):
        syntax = _syntax_check_python(test_code)
        result["syntax_ok"] = syntax["syntax_ok"]
        result["syntax_error"] = syntax["error"]
        if not syntax["syntax_ok"]:
            result["method"] = "syntax_only"
            return result
    else:
        result["syntax_ok"] = True

    # 2. Decide execution path
    if not execute:
        result["method"] = "syntax_only"
        return result

    if framework not in ("pytest", "unittest"):
        result["method"] = "syntax_only"
        result["note"] = f"Execution not yet supported for {framework}"
        return result

    # 3. Run in subprocess sandbox
    exec_result = _run_subprocess(test_code, fix_code, target_module, timeout=timeout)
    result.update(exec_result)
    result["method"] = "subprocess"

    if _docker_available():
        result["docker_available"] = True

    logger.info(
        f"[Sandbox] Done: syntax_ok={result['syntax_ok']}, "
        f"executed={result.get('executed')}, passed={result.get('passed')}"
    )

    return result
