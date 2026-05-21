"""Repository processing service - scans and prepares code for analysis."""

import os
import logging
from pathlib import Path
from typing import Dict, List, Optional

from app.utils.file_utils import (
    get_code_files, read_file_safe, chunk_code, CODE_EXTENSIONS
)

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 200_000  # 200KB per file


def scan_repository(repo_path: str) -> Dict:
    """
    Scan a repository and return metadata.

    Returns:
        {
          "total_files": int,
          "languages": {ext: count},
          "file_list": [str],
          "total_lines": int
        }
    """
    files = get_code_files(repo_path)
    languages: Dict[str, int] = {}
    total_lines = 0

    for fpath in files:
        ext = Path(fpath).suffix.lower()
        languages[ext] = languages.get(ext, 0) + 1
        content = read_file_safe(fpath, max_bytes=MAX_FILE_SIZE)
        if content:
            total_lines += content.count("\n")

    logger.info(f"Scanned {len(files)} files in {repo_path}")
    return {
        "total_files": len(files),
        "languages": languages,
        "file_list": files,
        "total_lines": total_lines,
    }


def read_relevant_files(repo_path: str, target_files: List[str]) -> Dict[str, str]:
    """
    Read content of specific files within a repository.
    target_files may be bare filenames or relative paths.
    """
    all_files = get_code_files(repo_path)
    result: Dict[str, str] = {}

    for target in target_files:
        target_name = Path(target).name.lower()
        for candidate in all_files:
            candidate_name = Path(candidate).name.lower()
            if candidate_name == target_name or candidate.endswith(target):
                content = read_file_safe(candidate, max_bytes=MAX_FILE_SIZE)
                if content:
                    rel = os.path.relpath(candidate, repo_path)
                    result[rel] = content
                break

    return result


def get_all_code_chunks(repo_path: str) -> List[Dict]:
    """
    Read all code files and split them into chunks for embedding.

    Returns list of:
        {
          "chunk_id": str,
          "file_path": str,
          "relative_path": str,
          "content": str,
          "start_line": int
        }
    """
    files = get_code_files(repo_path)
    chunks = []

    for fpath in files:
        content = read_file_safe(fpath, max_bytes=MAX_FILE_SIZE)
        if not content:
            continue

        rel_path = os.path.relpath(fpath, repo_path)
        file_chunks = chunk_code(content, chunk_size=80, overlap=10)

        for idx, chunk_content in enumerate(file_chunks):
            if not chunk_content.strip():
                continue
            start_line = idx * (80 - 10)
            chunk_id = f"{rel_path}::chunk_{idx}"
            chunks.append({
                "chunk_id": chunk_id,
                "file_path": fpath,
                "relative_path": rel_path,
                "content": chunk_content,
                "start_line": start_line,
            })

    logger.info(f"Created {len(chunks)} code chunks from {repo_path}")
    return chunks


def extract_function_signatures(content: str, language: str = "python") -> List[str]:
    """Extract function/class signatures from code."""
    import re
    signatures = []

    if language in ("python", ".py"):
        pattern = re.compile(
            r'^(?:async\s+)?def\s+\w+\s*\([^)]*\)|^class\s+\w+',
            re.MULTILINE,
        )
    elif language in ("javascript", "typescript", ".js", ".ts", ".jsx", ".tsx"):
        pattern = re.compile(
            r'(?:function\s+\w+\s*\([^)]*\)|(?:const|let|var)\s+\w+\s*=\s*(?:async\s+)?\([^)]*\)\s*=>|class\s+\w+)',
            re.MULTILINE,
        )
    elif language in ("java", ".java"):
        pattern = re.compile(
            r'(?:public|private|protected|static|\s)+[\w<>[\],\s]+\s+\w+\s*\([^)]*\)',
            re.MULTILINE,
        )
    else:
        return []

    for match in pattern.finditer(content):
        signatures.append(match.group(0).strip())

    return signatures[:50]  # Limit
