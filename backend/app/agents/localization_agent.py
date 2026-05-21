"""Error Localization Agent - identifies which files are most likely the root cause."""

import logging
import os
from typing import Any, Dict, List

from app.utils.file_utils import get_code_files

logger = logging.getLogger(__name__)


def _score_file_relevance(file_path: str, parsed_logs: Dict) -> float:
    """Score a file's relevance to the error (0.0 - 1.0)."""
    score = 0.0
    fname = os.path.basename(file_path).lower()
    fpath_lower = file_path.lower()

    # Match files mentioned in logs
    log_files = [f.lower() for f in parsed_logs.get("files", [])]
    for lf in log_files:
        lf_name = os.path.basename(lf).lower()
        if lf_name in fname or fname in lf_name:
            score += 0.5
        if lf in fpath_lower:
            score += 0.3

    # Match error types to common file patterns
    error_type = parsed_logs.get("error_type", "")
    if "database" in error_type.lower() and any(
        k in fname for k in ("db", "database", "model", "repository", "dao")
    ):
        score += 0.2
    if "auth" in error_type.lower() and any(
        k in fname for k in ("auth", "login", "user", "account", "session")
    ):
        score += 0.2
    if "null" in error_type.lower() and any(
        k in fname for k in ("service", "model", "controller", "handler")
    ):
        score += 0.1

    # Boost score for source files over config/test files
    if any(fname.endswith(ext) for ext in (".py", ".js", ".ts", ".java")):
        score += 0.1
    if any(k in fname for k in ("test_", "_test", "spec.", ".test.")):
        score -= 0.1

    return min(score, 1.0)


def error_localization_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: Identify which files likely caused the error.

    Input state keys:
        - parsed_logs (dict): Output from log analysis agent
        - project_path (str): Path to the repository
    Output state keys:
        - affected_files (list): Ranked list of affected file paths
    """
    logger.info("[LocalizationAgent] Starting error localization")

    parsed_logs = state.get("parsed_logs", {})
    project_path = state.get("project_path", "")

    # Start with files explicitly mentioned in logs
    log_files: List[str] = parsed_logs.get("files", [])
    affected = list(log_files)

    # If project path is available, cross-reference against actual files
    if project_path and os.path.isdir(project_path):
        repo_files = get_code_files(project_path)
        scored = [
            (f, _score_file_relevance(f, parsed_logs))
            for f in repo_files
        ]
        scored.sort(key=lambda x: x[1], reverse=True)

        # Add top-scored files not already in the list
        for fpath, score in scored[:10]:
            rel = os.path.relpath(fpath, project_path)
            if rel not in affected and score > 0.1:
                affected.append(rel)

    # Deduplicate while preserving order
    seen = set()
    unique_affected = []
    for f in affected:
        if f not in seen:
            seen.add(f)
            unique_affected.append(f)

    logger.info(f"[LocalizationAgent] Identified {len(unique_affected)} affected files")

    return {
        **state,
        "affected_files": unique_affected[:15],  # Cap at 15 files
        "status": "localization_complete",
        "progress": 30,
    }
