"""Log Analysis Agent - parses raw logs and extracts debugging signals."""

import logging
from typing import Any, Dict

from app.services.log_parser import parse_logs

logger = logging.getLogger(__name__)


def log_analysis_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: Parse raw logs and extract structured signals.

    Input state keys:
        - logs (str): Raw log content
    Output state keys:
        - parsed_logs (dict): Structured log information
        - status (str): Current pipeline status
    """
    logger.info("[LogAnalysisAgent] Starting log analysis")

    raw_logs = state.get("logs", "")
    if not raw_logs:
        logger.warning("[LogAnalysisAgent] No logs provided")
        return {
            **state,
            "parsed_logs": {
                "error_message": "No logs provided",
                "error_type": "Unknown",
                "files": [],
                "line_numbers": [],
                "stack_trace": "",
                "severity": "UNKNOWN",
                "error_messages": [],
                "file_line_pairs": [],
            },
            "status": "log_analysis_complete",
            "progress": 15,
        }

    parsed = parse_logs(raw_logs)
    logger.info(
        f"[LogAnalysisAgent] Complete: type={parsed['error_type']}, "
        f"files={len(parsed['files'])}, lines={len(parsed['line_numbers'])}"
    )

    return {
        **state,
        "parsed_logs": parsed,
        "status": "log_analysis_complete",
        "progress": 15,
    }
