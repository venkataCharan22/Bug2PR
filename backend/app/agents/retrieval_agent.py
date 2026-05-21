"""Code Retrieval Agent - fetches relevant code using semantic search."""

import logging
import os
from typing import Any, Dict, List

from app.services.repo_processor import get_all_code_chunks
from app.services.vector_store import index_code_chunks, search_code, get_collection_stats

logger = logging.getLogger(__name__)


def _build_search_query(parsed_logs: Dict, affected_files: List[str]) -> str:
    """Build a semantic search query from log analysis results."""
    parts = []

    error_type = parsed_logs.get("error_type", "")
    if error_type:
        parts.append(error_type)

    error_msg = parsed_logs.get("error_message", "")
    if error_msg:
        parts.append(error_msg[:200])

    # Include top affected file names
    for f in affected_files[:3]:
        parts.append(os.path.basename(f))

    stack_trace = parsed_logs.get("stack_trace", "")
    if stack_trace:
        parts.append(stack_trace[:200])

    return " ".join(parts) if parts else "error exception bug"


def code_retrieval_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: Index repository code and retrieve relevant chunks.

    Input state keys:
        - project_id (int): Project ID for vector store namespace
        - project_path (str): Repository path
        - parsed_logs (dict): Log analysis results
        - affected_files (list): Localized affected files
    Output state keys:
        - code_chunks (list): Relevant code snippets
    """
    logger.info("[RetrievalAgent] Starting code retrieval")

    project_id = state.get("project_id")
    project_path = state.get("project_path", "")
    parsed_logs = state.get("parsed_logs", {})
    affected_files = state.get("affected_files", [])

    if not project_path or not os.path.isdir(project_path):
        logger.warning(f"[RetrievalAgent] Invalid project path: {project_path}")
        return {
            **state,
            "code_chunks": [],
            "status": "retrieval_complete",
            "progress": 50,
        }

    # Check if we need to index (or re-index)
    stats = get_collection_stats(project_id)
    if stats.get("total_chunks", 0) == 0:
        logger.info("[RetrievalAgent] Indexing repository code...")
        chunks = get_all_code_chunks(project_path)
        indexed = index_code_chunks(project_id, chunks)
        logger.info(f"[RetrievalAgent] Indexed {indexed} chunks")

    # Build search query
    query = _build_search_query(parsed_logs, affected_files)
    logger.info(f"[RetrievalAgent] Search query: {query[:100]}")

    # Semantic search
    results = search_code(project_id, query, top_k=8)

    # Also do targeted searches for each affected file
    for af in affected_files[:3]:
        fname = os.path.basename(af)
        file_results = search_code(project_id, f"code in {fname}", top_k=3)
        results.extend(file_results)

    # Deduplicate by content
    seen_content = set()
    unique_results = []
    for r in results:
        content_key = r["content"][:100]
        if content_key not in seen_content:
            seen_content.add(content_key)
            unique_results.append(r)

    logger.info(f"[RetrievalAgent] Retrieved {len(unique_results)} code chunks")

    return {
        **state,
        "code_chunks": unique_results[:12],  # Cap at 12 chunks
        "status": "retrieval_complete",
        "progress": 50,
    }
