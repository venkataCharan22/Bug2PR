"""Log parsing service - extracts structured information from raw logs."""

import re
import logging
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Common error type patterns
ERROR_PATTERNS = [
    (r"NullPointerException|NullReferenceException|AttributeError.*NoneType",
     "NullPointerError"),
    (r"IndexError|ArrayIndexOutOfBoundsException|IndexOutOfRangeException",
     "IndexError"),
    (r"KeyError|NoSuchElementException",
     "KeyError"),
    (r"TypeError|ClassCastException",
     "TypeError"),
    (r"ValueError|IllegalArgumentException",
     "ValueError"),
    (r"ImportError|ModuleNotFoundError|ClassNotFoundException",
     "ImportError"),
    (r"FileNotFoundError|IOException|NoSuchFileException",
     "FileNotFoundError"),
    (r"PermissionError|AccessDeniedException|SecurityException",
     "PermissionError"),
    (r"ConnectionError|ConnectionRefusedError|SocketException",
     "ConnectionError"),
    (r"TimeoutError|SocketTimeoutException",
     "TimeoutError"),
    (r"MemoryError|OutOfMemoryError",
     "MemoryError"),
    (r"ZeroDivisionError|ArithmeticException",
     "ZeroDivisionError"),
    (r"RecursionError|StackOverflowError",
     "RecursionError"),
    (r"SyntaxError|ParseError|SyntaxException",
     "SyntaxError"),
    (r"DatabaseError|SQLException|OperationalError",
     "DatabaseError"),
    (r"RuntimeError|RuntimeException",
     "RuntimeError"),
    (r"AssertionError|AssertionException",
     "AssertionError"),
]

# Stack trace patterns for multiple languages
STACK_TRACE_PATTERNS = [
    # Python: File "...", line N, in function
    re.compile(r'File "([^"]+)", line (\d+)(?:, in (.+))?'),
    # Java/Kotlin: at package.Class.method(File.java:N)
    re.compile(r'at [\w.$<>]+\(([\w.]+):(\d+)\)'),
    # JavaScript: at functionName (file:line:col)
    re.compile(r'at (?:[\w.<>]+\s+)?\(?([^)]+):(\d+):\d+\)?'),
    # C/C++: #N ... in functionName at file:line
    re.compile(r'#\d+\s+.*?(?:at|in)\s+([\w/._-]+\.(?:c|cpp|h)):(\d+)'),
    # Go: goroutine trace
    re.compile(r'([\w/._-]+\.go):(\d+)'),
]

LINE_SEVERITY_MAP = {
    "critical": "CRITICAL",
    "fatal": "CRITICAL",
    "error": "ERROR",
    "err": "ERROR",
    "exception": "ERROR",
    "warn": "WARNING",
    "warning": "WARNING",
    "info": "INFO",
    "debug": "DEBUG",
    "trace": "TRACE",
}


def detect_error_type(text: str) -> Optional[str]:
    """Detect the error type from log text."""
    for pattern, error_type in ERROR_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return error_type

    # Generic exception detection
    match = re.search(
        r'(\w+(?:Error|Exception|Fault|Panic))', text, re.IGNORECASE
    )
    if match:
        return match.group(1)

    return "UnknownError"


def detect_severity(line: str) -> str:
    """Detect severity level of a log line."""
    lower = line.lower()
    for keyword, severity in LINE_SEVERITY_MAP.items():
        if keyword in lower:
            return severity
    return "INFO"


def extract_stack_trace_files(text: str) -> List[Tuple[str, int]]:
    """Extract (filename, line_number) pairs from stack traces."""
    results = []
    seen = set()
    for pattern in STACK_TRACE_PATTERNS:
        for match in pattern.finditer(text):
            filename = match.group(1)
            try:
                lineno = int(match.group(2))
            except (IndexError, ValueError):
                lineno = 0
            key = (filename, lineno)
            if key not in seen:
                seen.add(key)
                results.append(key)
    return results


def extract_error_messages(text: str) -> List[str]:
    """Extract distinct error/exception messages."""
    messages = []
    seen = set()

    # Line-by-line severity filtering
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        severity = detect_severity(stripped)
        if severity in ("ERROR", "CRITICAL") and stripped not in seen:
            seen.add(stripped)
            messages.append(stripped)

    # Also grab explicit exception declarations
    for match in re.finditer(
        r'((?:\w+\.)*\w+(?:Error|Exception|Fault)[^\n]*)', text
    ):
        msg = match.group(1).strip()
        if msg not in seen:
            seen.add(msg)
            messages.append(msg)

    return messages[:20]  # Cap at 20 messages


def parse_logs(raw_logs: str) -> Dict:
    """
    Parse raw log text and return structured information.

    Returns:
        {
          "error_message": str,
          "error_type": str,
          "files": [str],
          "line_numbers": [int],
          "stack_trace": str,
          "severity": str,
          "error_messages": [str],
          "file_line_pairs": [(str, int)]
        }
    """
    if not raw_logs or not raw_logs.strip():
        return {
            "error_message": "No logs provided",
            "error_type": "Unknown",
            "files": [],
            "line_numbers": [],
            "stack_trace": "",
            "severity": "UNKNOWN",
            "error_messages": [],
            "file_line_pairs": [],
        }

    error_type = detect_error_type(raw_logs)
    file_line_pairs = extract_stack_trace_files(raw_logs)
    error_messages = extract_error_messages(raw_logs)

    files = list({pair[0] for pair in file_line_pairs})
    line_numbers = [pair[1] for pair in file_line_pairs if pair[1] > 0]

    # Find the dominant severity
    severities = [detect_severity(line) for line in raw_logs.split("\n") if line.strip()]
    severity = "ERROR"
    for sev in ("CRITICAL", "ERROR", "WARNING", "INFO"):
        if sev in severities:
            severity = sev
            break

    # Extract stack trace block
    stack_match = re.search(
        r'(Traceback.*?(?:\n\S|\Z)|at\s+[\w.$]+\(.*?\n(?:(?:\tat|\s+at).*\n)*)',
        raw_logs,
        re.DOTALL,
    )
    stack_trace = stack_match.group(0) if stack_match else ""

    # Primary error message
    primary_message = error_messages[0] if error_messages else "Unknown error"

    logger.info(f"Parsed logs: type={error_type}, files={len(files)}, lines={len(line_numbers)}")

    return {
        "error_message": primary_message,
        "error_type": error_type,
        "files": files,
        "line_numbers": line_numbers,
        "stack_trace": stack_trace,
        "severity": severity,
        "error_messages": error_messages,
        "file_line_pairs": file_line_pairs,
    }
