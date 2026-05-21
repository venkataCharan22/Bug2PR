"""Bug Report Agent - compiles all agent outputs into a final structured report."""

import logging
from datetime import datetime
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def _build_analysis_steps(state: Dict[str, Any]) -> List[Dict]:
    """Build a list of analysis steps from agent state."""
    steps = []

    parsed_logs = state.get("parsed_logs", {})
    if parsed_logs:
        steps.append({
            "step": "Log Analysis",
            "status": "completed",
            "result": {
                "error_type": parsed_logs.get("error_type"),
                "severity": parsed_logs.get("severity"),
                "files_in_logs": len(parsed_logs.get("files", [])),
                "error_messages": parsed_logs.get("error_messages", [])[:3],
            },
        })

    affected_files = state.get("affected_files", [])
    if affected_files is not None:
        steps.append({
            "step": "Error Localization",
            "status": "completed",
            "result": {"affected_files": affected_files[:10]},
        })

    code_chunks = state.get("code_chunks", [])
    steps.append({
        "step": "Code Retrieval",
        "status": "completed",
        "result": {
            "chunks_retrieved": len(code_chunks),
            "files_covered": list({c.get("file_path", "") for c in code_chunks}),
        },
    })

    root_cause = state.get("root_cause")
    if root_cause:
        steps.append({
            "step": "Root Cause Analysis",
            "status": "completed",
            "result": {
                "root_cause_summary": root_cause[:200],
                "method": state.get("analysis_method", "rule_based"),
                "confidence": state.get("confidence_score", 0.0),
            },
        })

    suggested_fix = state.get("suggested_fix")
    if suggested_fix:
        steps.append({
            "step": "Fix Suggestion",
            "status": "completed",
            "result": {
                "fix_summary": suggested_fix[:200],
                "has_code_snippet": bool(state.get("fix_code_snippet")),
            },
        })

    return steps


def bug_report_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: Compile the final debugging report.

    Aggregates all previous agent outputs into a structured report.
    """
    logger.info("[BugReportAgent] Compiling final report")

    parsed_logs = state.get("parsed_logs", {})
    error_type = parsed_logs.get("error_type", "Unknown")
    affected_files = state.get("affected_files", [])
    root_cause = state.get("root_cause", "Could not determine root cause")
    suggested_fix = state.get("suggested_fix", "Manual investigation required")
    confidence_score = state.get("confidence_score", 0.5)
    fix_code_snippet = state.get("fix_code_snippet", "")
    fix_explanation = state.get("fix_explanation", "")
    analysis_method = state.get("analysis_method", "rule_based")

    # Pick the best code snippet from retrieved chunks
    code_chunks = state.get("code_chunks", [])
    best_snippet = ""
    if code_chunks:
        best = min(code_chunks, key=lambda c: c.get("distance", 1.0))
        best_snippet = best.get("content", "")[:500]

    analysis_steps = _build_analysis_steps(state)

    report = {
        "project_id": state.get("project_id"),
        "error_type": error_type,
        "error_message": parsed_logs.get("error_message", ""),
        "severity": parsed_logs.get("severity", "ERROR"),
        "root_cause": root_cause,
        "affected_files": affected_files,
        "suggested_fix": suggested_fix,
        "fix_code_snippet": fix_code_snippet,
        "fix_explanation": fix_explanation,
        "confidence_score": round(confidence_score, 3),
        "code_snippet": best_snippet,
        "analysis_method": analysis_method,
        "stack_trace": parsed_logs.get("stack_trace", ""),
        "analysis_steps": analysis_steps,
        "generated_at": datetime.utcnow().isoformat(),
    }

    logger.info(
        f"[BugReportAgent] Report compiled: type={error_type}, "
        f"confidence={confidence_score:.2f}, files={len(affected_files)}"
    )

    return {
        **state,
        "report": report,
        "status": "complete",
        "progress": 100,
    }
