"""File utility functions for project management."""

import os
import shutil
import zipfile
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Extensions to include in code analysis
CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".cpp", ".c",
    ".h", ".cs", ".go", ".rb", ".php", ".swift", ".kt", ".rs",
    ".html", ".css", ".scss", ".sql", ".sh", ".yaml", ".yml",
    ".json", ".xml", ".md", ".txt",
}

# Directories to skip
SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".env", "dist", "build", ".next", ".nuxt", "coverage",
    ".pytest_cache", ".mypy_cache", "eggs", ".eggs",
}


def extract_zip(zip_path: str, extract_to: str) -> str:
    """Extract a ZIP archive and return the extraction path."""
    os.makedirs(extract_to, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_to)
    logger.info(f"Extracted {zip_path} -> {extract_to}")
    return extract_to


def get_code_files(root_path: str) -> List[str]:
    """Recursively collect all code files in a directory."""
    files = []
    for dirpath, dirnames, filenames in os.walk(root_path):
        # Prune skip directories in-place
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            ext = Path(fname).suffix.lower()
            if ext in CODE_EXTENSIONS:
                files.append(os.path.join(dirpath, fname))
    return sorted(files)


def read_file_safe(file_path: str, max_bytes: int = 500_000) -> Optional[str]:
    """Read a file safely, returning None on error or if too large."""
    try:
        size = os.path.getsize(file_path)
        if size > max_bytes:
            logger.warning(f"Skipping large file: {file_path} ({size} bytes)")
            return None
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception as e:
        logger.error(f"Error reading {file_path}: {e}")
        return None


def write_file_safe(file_path: str, content: str) -> bool:
    """Write content to a file, creating parent dirs as needed."""
    try:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    except Exception as e:
        logger.error(f"Error writing {file_path}: {e}")
        return False


def build_file_tree(root_path: str, relative_to: str = None) -> List[Dict]:
    """Build a nested file tree structure."""
    if relative_to is None:
        relative_to = root_path

    result = []
    try:
        entries = sorted(os.scandir(root_path), key=lambda e: (not e.is_dir(), e.name))
        for entry in entries:
            if entry.name in SKIP_DIRS or entry.name.startswith("."):
                continue
            rel_path = os.path.relpath(entry.path, relative_to)
            if entry.is_dir():
                children = build_file_tree(entry.path, relative_to)
                result.append({
                    "name": entry.name,
                    "path": rel_path,
                    "type": "directory",
                    "children": children,
                })
            else:
                ext = Path(entry.name).suffix.lower()
                result.append({
                    "name": entry.name,
                    "path": rel_path,
                    "type": "file",
                    "size": entry.stat().st_size,
                    "extension": ext,
                    "children": None,
                })
    except PermissionError:
        pass
    return result


def create_zip_archive(source_dir: str, output_path: str) -> str:
    """Create a ZIP archive of a directory."""
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in get_code_files(source_dir):
            arcname = os.path.relpath(file_path, source_dir)
            zf.write(file_path, arcname)
    logger.info(f"Created archive: {output_path}")
    return output_path


def delete_directory(path: str) -> bool:
    """Safely delete a directory tree."""
    try:
        if os.path.exists(path):
            shutil.rmtree(path)
        return True
    except Exception as e:
        logger.error(f"Error deleting {path}: {e}")
        return False


def get_relative_path(file_path: str, base_path: str) -> str:
    """Get relative path from base, normalizing separators."""
    try:
        return os.path.relpath(file_path, base_path).replace("\\", "/")
    except ValueError:
        return file_path


def chunk_code(content: str, chunk_size: int = 1000, overlap: int = 100) -> List[str]:
    """Split code content into overlapping chunks."""
    lines = content.split("\n")
    chunks = []
    i = 0
    while i < len(lines):
        chunk_lines = lines[i:i + chunk_size]
        chunks.append("\n".join(chunk_lines))
        i += chunk_size - overlap
        if i >= len(lines):
            break
    return chunks
