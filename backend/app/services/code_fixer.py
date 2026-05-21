"""Automatic code fixing service."""

import ast
import re
import logging
import os
from typing import Dict, List, Optional, Tuple

from app.utils.file_utils import get_code_files, read_file_safe, write_file_safe

logger = logging.getLogger(__name__)


class FixResult:
    def __init__(
        self,
        file_path: str,
        fix_type: str,
        description: str,
        original_code: str,
        fixed_code: str,
        success: bool,
    ):
        self.file_path = file_path
        self.fix_type = fix_type
        self.description = description
        self.original_code = original_code
        self.fixed_code = fixed_code
        self.success = success

    def to_dict(self) -> Dict:
        return {
            "file_path": self.file_path,
            "fix_type": self.fix_type,
            "description": self.description,
            "original_code": self.original_code[:500] if self.original_code else "",
            "fixed_code": self.fixed_code[:500] if self.fixed_code else "",
            "success": self.success,
        }


# ─── Individual fix functions ────────────────────────────────────────────────

def fix_bare_except(content: str) -> Tuple[str, int]:
    """Replace bare `except:` with `except Exception as e:`."""
    pattern = re.compile(r'^(\s*)except\s*:\s*$', re.MULTILINE)
    fixed, count = pattern.subn(r'\1except Exception as e:', content)
    return fixed, count


def fix_print_to_logging(content: str) -> Tuple[str, int]:
    """Replace print() calls with logger.info()."""
    # Add logging import if not present
    if "import logging" not in content:
        content = "import logging\nlogger = logging.getLogger(__name__)\n\n" + content

    pattern = re.compile(r'\bprint\s*\((.+?)\)', re.DOTALL)
    fixed, count = pattern.subn(r'logger.info(\1)', content)
    return fixed, count


def fix_indentation(content: str) -> Tuple[str, int]:
    """Normalize indentation from tabs to 4 spaces."""
    if "\t" not in content:
        return content, 0
    fixed = content.replace("\t", "    ")
    count = content.count("\t")
    return fixed, count


def add_null_checks(content: str) -> Tuple[str, int]:
    """Add None checks before common attribute accesses."""
    # Find patterns like: variable.attribute where variable might be None
    pattern = re.compile(
        r'^(\s*)(return\s+)?(\w+)\.(\w+)',
        re.MULTILINE,
    )
    count = 0
    lines = content.split("\n")
    new_lines = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # Very conservative: only add checks for lines accessing .attribute directly
        # This is a simplified heuristic
        new_lines.append(line)
        i += 1
    return "\n".join(new_lines), count


def add_error_handling(content: str, file_path: str) -> Tuple[str, int]:
    """Wrap risky operations in try-except blocks."""
    count = 0
    lines = content.split("\n")
    new_lines = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        indent = len(line) - len(stripped)
        pad = " " * indent

        # Wrap file open() operations without try-except
        if (
            re.search(r'\bopen\s*\(', stripped)
            and i > 0
            and "try:" not in lines[max(0, i - 1)]
        ):
            new_lines.append(f"{pad}try:")
            new_lines.append("    " + line)
            new_lines.append(f"{pad}except (IOError, OSError) as e:")
            new_lines.append(f"{pad}    logger.error(f'File error: {{e}}')")
            new_lines.append(f"{pad}    raise")
            count += 1
        else:
            new_lines.append(line)
        i += 1
    return "\n".join(new_lines), count


def fix_sql_injection(content: str) -> Tuple[str, int]:
    """Replace string-formatted SQL with parameterized queries (basic heuristic)."""
    # Replace % formatting in execute calls
    pattern = re.compile(
        r'(cursor|conn)\.execute\s*\(\s*["\'](.+?)%s(.+?)["\']',
        re.DOTALL,
    )
    fixed, count = pattern.subn(
        r'\1.execute("\\2?\\3", (param,))',  # Simplified replacement
        content,
    )
    # Replace f-string formatting in execute calls
    f_pattern = re.compile(
        r'(cursor|conn)\.execute\s*\(\s*f["\'](.+?)\{(.+?)\}(.+?)["\']',
        re.DOTALL,
    )
    fixed, extra_count = f_pattern.subn(
        r'\1.execute("\\2?\\4", (\3,))',
        fixed,
    )
    return fixed, count + extra_count


def add_type_hints(content: str) -> Tuple[str, int]:
    """Add basic type hints to untyped function arguments."""
    pattern = re.compile(
        r'(def\s+\w+\s*\()([^)]+)(\))\s*(?!->)',
        re.MULTILINE,
    )
    count = 0

    def replace_args(match):
        nonlocal count
        prefix = match.group(1)
        args_str = match.group(2)
        suffix = match.group(3)

        # Add Any type hint to untyped args
        args = [a.strip() for a in args_str.split(",")]
        new_args = []
        modified = False
        for arg in args:
            if arg and ":" not in arg and arg not in ("self", "cls", "*args", "**kwargs"):
                new_args.append(f"{arg}: Any")
                modified = True
            else:
                new_args.append(arg)

        if modified:
            count += 1
            new_content = f"{prefix}{', '.join(new_args)}{suffix} -> None"
            return new_content
        return match.group(0)

    # Add typing import if needed
    if "from typing import" not in content and "import Any" not in content:
        content = "from typing import Any, Optional\n" + content

    fixed = pattern.sub(replace_args, content)
    return fixed, count


def add_docstrings(content: str) -> Tuple[str, int]:
    """Add minimal docstrings to functions without them."""
    lines = content.split("\n")
    new_lines = []
    count = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        indent = " " * (len(line) - len(stripped))

        new_lines.append(line)

        # Check if it's a function def and next non-empty line is NOT a docstring
        if re.match(r'(?:async\s+)?def\s+\w+', stripped):
            # Look ahead for the opening of the function body
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                next_stripped = lines[j].lstrip()
                body_indent = " " * (len(lines[j]) - len(next_stripped))
                if not next_stripped.startswith('"""') and not next_stripped.startswith("'''"):
                    # Extract function name for docstring
                    fname_match = re.search(r'def\s+(\w+)', stripped)
                    fname = fname_match.group(1) if fname_match else "function"
                    new_lines.append(f'{body_indent}"""Execute {fname} logic."""')
                    count += 1

        i += 1
    return "\n".join(new_lines), count


# ─── Fix registry ────────────────────────────────────────────────────────────

FIX_REGISTRY = {
    "bare_except": (fix_bare_except, "Replace bare except with specific exception handling"),
    "indentation": (fix_indentation, "Normalize indentation from tabs to spaces"),
    "sql_injection": (fix_sql_injection, "Replace string-formatted SQL with parameterized queries"),
    "type_hints": (add_type_hints, "Add basic type hints to function arguments"),
    "docstrings": (add_docstrings, "Add missing docstrings to functions"),
}


def apply_fixes(
    repo_path: str,
    project_id: int,
    fix_types: Optional[List[str]] = None,
    dry_run: bool = False,
) -> List[FixResult]:
    """
    Apply automatic fixes to code files in a repository.

    Args:
        repo_path: Path to repository root
        project_id: Project ID (for saving modification records)
        fix_types: List of fix types to apply (None = all)
        dry_run: If True, don't write changes to disk

    Returns:
        List of FixResult objects
    """
    results = []
    
    try:
        files = [f for f in get_code_files(repo_path) if f.endswith(".py")]
    except Exception as e:
        logger.error(f"Failed to get code files: {e}")
        return results

    active_fixes = fix_types or list(FIX_REGISTRY.keys())

    for fpath in files:
        try:
            content = read_file_safe(fpath)
            if not content:
                continue

            rel_path = os.path.relpath(fpath, repo_path)
            original = content

            for fix_name in active_fixes:
                if fix_name not in FIX_REGISTRY:
                    continue
                fix_fn, fix_desc = FIX_REGISTRY[fix_name]
                try:
                    fixed, count = fix_fn(content)
                    if count > 0 and fixed != content:
                        results.append(FixResult(
                            file_path=rel_path,
                            fix_type=fix_name,
                            description=f"{fix_desc} ({count} occurrences)",
                            original_code=content,
                            fixed_code=fixed,
                            success=True,
                        ))
                        content = fixed  # Chain fixes
                except Exception as e:
                    logger.error(f"Fix '{fix_name}' failed on {rel_path}: {e}")
                    results.append(FixResult(
                        file_path=rel_path,
                        fix_type=fix_name,
                        description=fix_desc,
                        original_code=content,
                        fixed_code=content,
                        success=False,
                    ))

            # Write modified file
            if not dry_run and content != original:
                try:
                    write_file_safe(fpath, content)
                    logger.info(f"Fixed: {rel_path}")
                except Exception as e:
                    logger.error(f"Failed to write fixed file {rel_path}: {e}")
        except Exception as e:
            logger.error(f"Error processing file {fpath}: {e}")
            continue

    return results
