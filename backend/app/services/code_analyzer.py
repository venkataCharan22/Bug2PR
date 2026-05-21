"""Static code analysis service using AST and pattern matching."""

import ast
import re
import logging
import os
from typing import Dict, List, Optional, Tuple

from app.utils.file_utils import get_code_files, read_file_safe

logger = logging.getLogger(__name__)


class CodeIssue:
    def __init__(
        self,
        file_path: str,
        line_number: Optional[int],
        issue_type: str,
        severity: str,
        description: str,
        suggested_fix: Optional[str] = None,
    ):
        self.file_path = file_path
        self.line_number = line_number
        self.issue_type = issue_type
        self.severity = severity
        self.description = description
        self.suggested_fix = suggested_fix

    def to_dict(self) -> Dict:
        return {
            "file_path": self.file_path,
            "line_number": self.line_number,
            "issue_type": self.issue_type,
            "severity": self.severity,
            "description": self.description,
            "suggested_fix": self.suggested_fix,
        }


# ─── Pattern-based checks ───────────────────────────────────────────────────

SECURITY_PATTERNS = [
    (
        re.compile(r'password\s*=\s*["\'][^"\']+["\']', re.IGNORECASE),
        "HARDCODED_PASSWORD",
        "CRITICAL",
        "Hardcoded password detected",
        "Use environment variables or a secrets manager",
    ),
    (
        re.compile(r'(?:secret|api_key|token|passwd)\s*=\s*["\'][^"\']{8,}["\']', re.IGNORECASE),
        "HARDCODED_SECRET",
        "CRITICAL",
        "Hardcoded secret/API key detected",
        "Use environment variables: os.environ.get('SECRET_KEY')",
    ),
    (
        re.compile(r'execute\s*\(\s*["\'].*?%s|execute\s*\(\s*f["\'].*?\{', re.IGNORECASE),
        "SQL_INJECTION",
        "HIGH",
        "Potential SQL injection via string formatting",
        "Use parameterized queries: cursor.execute(sql, (param,))",
    ),
    (
        re.compile(r'eval\s*\(', re.IGNORECASE),
        "DANGEROUS_EVAL",
        "HIGH",
        "Use of eval() is dangerous and can lead to code injection",
        "Avoid eval(); use ast.literal_eval() for safe evaluation",
    ),
    (
        re.compile(r'subprocess\.(call|run|Popen)\s*\(.*shell\s*=\s*True', re.IGNORECASE),
        "SHELL_INJECTION",
        "HIGH",
        "subprocess with shell=True is vulnerable to command injection",
        "Use shell=False and pass arguments as a list",
    ),
    (
        re.compile(r'open\s*\([^)]*["\']w["\']', re.IGNORECASE),
        "INSECURE_FILE_WRITE",
        "MEDIUM",
        "File write operation without path validation",
        "Validate and sanitize file paths before writing",
    ),
    (
        re.compile(r'pickle\.load|pickle\.loads', re.IGNORECASE),
        "INSECURE_DESERIALIZATION",
        "HIGH",
        "Insecure deserialization using pickle",
        "Use safer formats like JSON or define a custom deserializer",
    ),
    (
        re.compile(r'md5\s*\(|hashlib\.md5', re.IGNORECASE),
        "WEAK_HASH",
        "MEDIUM",
        "MD5 is a weak hashing algorithm",
        "Use hashlib.sha256() or bcrypt for password hashing",
    ),
]

CODE_QUALITY_PATTERNS = [
    (
        re.compile(r'except\s*:', re.MULTILINE),
        "BARE_EXCEPT",
        "MEDIUM",
        "Bare except clause catches all exceptions including system errors",
        "Use 'except Exception as e:' or catch specific exceptions",
    ),
    (
        re.compile(r'print\s*\(', re.IGNORECASE),
        "PRINT_STATEMENT",
        "LOW",
        "print() statement found in production code",
        "Use logging module instead: logger.info(...)",
    ),
    (
        re.compile(r'TODO|FIXME|HACK|XXX', re.IGNORECASE),
        "TODO_COMMENT",
        "LOW",
        "TODO/FIXME comment found",
        "Address the TODO comment or create a tracked issue",
    ),
    (
        re.compile(r'time\.sleep\s*\(\d+\)', re.IGNORECASE),
        "HARDCODED_SLEEP",
        "LOW",
        "Hardcoded sleep duration",
        "Use a configurable timeout instead of a hardcoded value",
    ),
]


def analyze_python_ast(file_path: str, content: str) -> List[CodeIssue]:
    """Analyze Python file using AST for deeper issues."""
    issues = []
    rel_path = file_path

    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        issues.append(CodeIssue(
            file_path=rel_path,
            line_number=e.lineno,
            issue_type="SYNTAX_ERROR",
            severity="CRITICAL",
            description=f"Syntax error: {e.msg}",
            suggested_fix="Fix the syntax error on this line",
        ))
        return issues

    for node in ast.walk(tree):
        # Division by zero risk
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            if isinstance(node.right, ast.Constant) and node.right.value == 0:
                issues.append(CodeIssue(
                    file_path=rel_path,
                    line_number=getattr(node, "lineno", None),
                    issue_type="ZERO_DIVISION",
                    severity="HIGH",
                    description="Division by zero literal detected",
                    suggested_fix="Check divisor before performing division",
                ))

        # Unused variable heuristic (assignments not used)
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.startswith("_"):
                    pass  # Convention for intentionally unused

        # Missing return type annotation
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.returns is None and not node.name.startswith("_"):
                issues.append(CodeIssue(
                    file_path=rel_path,
                    line_number=node.lineno,
                    issue_type="MISSING_TYPE_HINT",
                    severity="LOW",
                    description=f"Function '{node.name}' missing return type annotation",
                    suggested_fix=f"Add return type hint: def {node.name}(...) -> ReturnType:",
                ))

        # Empty except blocks
        if isinstance(node, ast.ExceptHandler):
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                issues.append(CodeIssue(
                    file_path=rel_path,
                    line_number=getattr(node, "lineno", None),
                    issue_type="EMPTY_EXCEPT",
                    severity="MEDIUM",
                    description="Empty except block silently swallows exceptions",
                    suggested_fix="Log or handle the exception properly",
                ))

    return issues


def analyze_file(file_path: str, relative_path: str, content: str) -> List[CodeIssue]:
    """Run all checks on a single file."""
    issues = []
    lines = content.split("\n")

    # Pattern-based checks (security + quality)
    all_patterns = SECURITY_PATTERNS + CODE_QUALITY_PATTERNS
    for pattern, issue_type, severity, description, fix in all_patterns:
        for i, line in enumerate(lines, start=1):
            if pattern.search(line):
                issues.append(CodeIssue(
                    file_path=relative_path,
                    line_number=i,
                    issue_type=issue_type,
                    severity=severity,
                    description=description,
                    suggested_fix=fix,
                ))

    # Python-specific AST analysis
    if file_path.endswith(".py"):
        issues.extend(analyze_python_ast(relative_path, content))

    return issues


def analyze_repository(repo_path: str) -> Dict:
    """
    Run static analysis on all code files in a repository.

    Returns structured analysis results with issue counts by severity.
    """
    files = get_code_files(repo_path)
    all_issues: List[CodeIssue] = []

    for fpath in files:
        content = read_file_safe(fpath)
        if not content:
            continue
        rel_path = os.path.relpath(fpath, repo_path)
        file_issues = analyze_file(fpath, rel_path, content)
        all_issues.extend(file_issues)

    severity_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for issue in all_issues:
        severity_counts[issue.severity] = severity_counts.get(issue.severity, 0) + 1

    logger.info(f"Found {len(all_issues)} issues in {len(files)} files")

    return {
        "total_issues": len(all_issues),
        "critical_count": severity_counts["CRITICAL"],
        "high_count": severity_counts["HIGH"],
        "medium_count": severity_counts["MEDIUM"],
        "low_count": severity_counts["LOW"],
        "issues": [i.to_dict() for i in all_issues],
        "files_analyzed": len(files),
    }
