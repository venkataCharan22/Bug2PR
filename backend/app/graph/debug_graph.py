"""LangGraph multi-agent debugging workflow (Bug2PR 8-agent pipeline)."""

import asyncio
import logging
from typing import Any, Callable, Dict, List, Optional

from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict

from app.agents.log_agent import log_analysis_node
from app.agents.localization_agent import error_localization_node
from app.agents.retrieval_agent import code_retrieval_node
from app.agents.rootcause_agent import root_cause_analysis_node
from app.agents.fix_agent import fix_suggestion_node
from app.agents.test_writer_agent import test_writer_node
from app.agents.security_auditor_agent import security_auditor_node
from app.agents.report_agent import bug_report_node

logger = logging.getLogger(__name__)


class DebugState(TypedDict, total=False):
    """Shared state passed between all debugging agents."""

    # Inputs
    project_id: int
    project_path: str
    logs: str
    additional_context: str

    # Log Analysis output
    parsed_logs: Dict[str, Any]

    # Localization output
    affected_files: List[str]

    # Retrieval output
    code_chunks: List[Dict[str, Any]]

    # Root cause output
    root_cause: str
    confidence_score: float
    analysis_method: str
    preliminary_fix: str

    # Fix output
    suggested_fix: str
    fix_code_snippet: str
    fix_explanation: str
    fix_context: str

    # TestWriter output (NEW)
    generated_test: str
    test_name: str
    test_framework: str
    test_explanation: str
    test_method: str

    # SecurityAuditor output (NEW)
    security_audit: Dict[str, Any]
    audit_passed: bool

    # Report output
    report: Dict[str, Any]

    # Pipeline control
    status: str
    progress: int
    error: str
    elapsed_seconds: float

    # Optional callback for real-time updates
    update_callback: Optional[Callable]


def _wrap_with_callback(node_fn: Callable, agent_name: str) -> Callable:
    """Wrap a node function to emit progress callbacks."""

    def wrapper(state: Dict[str, Any]) -> Dict[str, Any]:
        callback = state.get("update_callback")
        if callback:
            try:
                callback(agent_name, "running", state.get("progress", 0))
            except Exception:
                pass

        result = node_fn(state)

        if callback:
            try:
                callback(agent_name, "completed", result.get("progress", 0))
            except Exception:
                pass

        return result

    return wrapper


def build_debug_graph() -> Any:
    """
    Build and compile the LangGraph debugging workflow (Bug2PR 8-agent).

    Graph:
        START
          └─> log_analysis              ( 15%)
                └─> error_localization  ( 30%)
                      └─> code_retrieval ( 50%)
                            └─> root_cause_analysis (70%)
                                  └─> fix_suggestion (85%)
                                        └─> test_writer (90%) [NEW]
                                              └─> security_auditor (95%) [NEW]
                                                    └─> bug_report (100%)
                                                          └─> END
    """
    graph = StateGraph(DebugState)

    # Register nodes
    graph.add_node("log_analysis", _wrap_with_callback(log_analysis_node, "Log Analyst"))
    graph.add_node("error_localization", _wrap_with_callback(error_localization_node, "Code Reader"))
    graph.add_node("code_retrieval", _wrap_with_callback(code_retrieval_node, "Code Retrieval"))
    graph.add_node("root_cause_analysis", _wrap_with_callback(root_cause_analysis_node, "Root Cause Analyst"))
    graph.add_node("fix_suggestion", _wrap_with_callback(fix_suggestion_node, "Fix Engineer"))
    graph.add_node("test_writer", _wrap_with_callback(test_writer_node, "Test Writer"))
    graph.add_node("security_auditor", _wrap_with_callback(security_auditor_node, "Security Auditor"))
    graph.add_node("bug_report", _wrap_with_callback(bug_report_node, "Reporter"))

    # Sequential edges
    graph.add_edge(START, "log_analysis")
    graph.add_edge("log_analysis", "error_localization")
    graph.add_edge("error_localization", "code_retrieval")
    graph.add_edge("code_retrieval", "root_cause_analysis")
    graph.add_edge("root_cause_analysis", "fix_suggestion")
    graph.add_edge("fix_suggestion", "test_writer")
    graph.add_edge("test_writer", "security_auditor")
    graph.add_edge("security_auditor", "bug_report")
    graph.add_edge("bug_report", END)

    compiled = graph.compile()
    logger.info("Debug graph compiled successfully (8-agent Bug2PR pipeline)")
    return compiled


# Singleton compiled graph
_debug_graph = None


def get_debug_graph():
    """Get or create the compiled debug graph (singleton)."""
    global _debug_graph
    if _debug_graph is None:
        _debug_graph = build_debug_graph()
    return _debug_graph


async def run_debug_pipeline(
    project_id: int,
    project_path: str,
    logs: str,
    additional_context: str = "",
    update_callback: Optional[Callable] = None,
) -> Dict[str, Any]:
    """
    Execute the full debugging pipeline.

    Args:
        project_id: Database project ID
        project_path: Path to the repository on disk
        logs: Raw log content
        additional_context: Optional extra context
        update_callback: Optional (agent_name, status, progress) -> None

    Returns:
        Final state dict with 'report' key containing the debugging report
    """
    graph = get_debug_graph()

    initial_state: DebugState = {
        "project_id": project_id,
        "project_path": project_path,
        "logs": logs,
        "additional_context": additional_context,
        "status": "starting",
        "progress": 0,
        "update_callback": update_callback,
    }

    logger.info(f"Starting debug pipeline for project {project_id}")
    try:
        # Run the (sync) LangGraph in an executor thread so the FastAPI
        # event loop stays free to flush WebSocket broadcasts in real time.
        loop = asyncio.get_event_loop()
        final_state = await loop.run_in_executor(None, graph.invoke, initial_state)
        logger.info(f"Pipeline complete: status={final_state.get('status')}")
        return final_state
    except Exception as e:
        logger.error(f"Pipeline error: {e}", exc_info=True)
        raise
