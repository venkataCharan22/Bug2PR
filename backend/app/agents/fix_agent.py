"""Fix Suggestion Agent - generates specific code fix recommendations."""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Fix template library for common error patterns
FIX_TEMPLATES = {
    "NullPointerError": {
        "description": "Add null check before accessing object",
        "snippet": "if obj is not None:\n    result = obj.attribute\nelse:\n    result = default_value",
        "explanation": "Always validate objects before accessing their attributes to prevent NullPointerErrors.",
    },
    "IndexError": {
        "description": "Add bounds check before list/array access",
        "snippet": "if 0 <= index < len(my_list):\n    value = my_list[index]\nelse:\n    value = None  # or raise a custom error",
        "explanation": "Validate array indices before accessing elements to prevent IndexErrors.",
    },
    "KeyError": {
        "description": "Use dict.get() with default value",
        "snippet": "# Instead of: value = my_dict[key]\nvalue = my_dict.get(key, default_value)\n\n# Or check first:\nif key in my_dict:\n    value = my_dict[key]",
        "explanation": "Use dict.get() or check key existence before accessing dictionary items.",
    },
    "ImportError": {
        "description": "Add try-except for graceful import handling",
        "snippet": "try:\n    import optional_module\nexcept ImportError:\n    optional_module = None\n    logger.warning('optional_module not available')",
        "explanation": "Wrap optional imports in try-except to handle missing packages gracefully.",
    },
    "DatabaseError": {
        "description": "Add connection error handling and retry logic",
        "snippet": "from contextlib import contextmanager\nimport time\n\n@contextmanager\ndef get_db_connection(max_retries=3):\n    for attempt in range(max_retries):\n        try:\n            conn = create_connection()\n            yield conn\n            conn.close()\n            return\n        except DatabaseError as e:\n            if attempt == max_retries - 1:\n                raise\n            time.sleep(2 ** attempt)  # Exponential backoff",
        "explanation": "Implement retry logic with exponential backoff for database connections.",
    },
    "ConnectionError": {
        "description": "Implement retry with exponential backoff",
        "snippet": "import time\nfrom functools import wraps\n\ndef retry(max_attempts=3, backoff_factor=2):\n    def decorator(func):\n        @wraps(func)\n        def wrapper(*args, **kwargs):\n            for attempt in range(max_attempts):\n                try:\n                    return func(*args, **kwargs)\n                except ConnectionError as e:\n                    if attempt == max_attempts - 1:\n                        raise\n                    wait = backoff_factor ** attempt\n                    logger.warning(f'Connection failed, retrying in {wait}s...')\n                    time.sleep(wait)\n        return wrapper\n    return decorator",
        "explanation": "Use decorator-based retry logic for operations that may fail due to transient connection issues.",
    },
    "TypeError": {
        "description": "Add type validation before operations",
        "snippet": "def process(value):\n    # Validate type before operation\n    if not isinstance(value, (int, float)):\n        raise TypeError(f'Expected numeric type, got {type(value).__name__}')\n    return value * 2\n\n# Or use type coercion:\ntry:\n    value = int(raw_value)\nexcept (TypeError, ValueError):\n    value = 0  # Default",
        "explanation": "Validate or coerce types before performing type-sensitive operations.",
    },
    "ZeroDivisionError": {
        "description": "Add divisor check before division",
        "snippet": "# Safe division\ndef safe_divide(numerator, denominator, default=0):\n    if denominator == 0:\n        logger.warning('Division by zero prevented, returning default')\n        return default\n    return numerator / denominator",
        "explanation": "Always check that the divisor is non-zero before division operations.",
    },
    "SyntaxError": {
        "description": "Fix syntax issues in code",
        "snippet": "# Common Python syntax fixes:\n# 1. Missing colon after if/for/def/class\nif condition:  # <- colon required\n    pass\n\n# 2. Unmatched brackets\nresult = (value1 + value2)  # <- balanced brackets\n\n# 3. Invalid indentation\ndef func():\n    return True  # <- consistent 4-space indentation",
        "explanation": "Address the syntax error at the indicated line. Common causes include missing colons, unmatched brackets, or incorrect indentation.",
    },
    "RecursionError": {
        "description": "Add recursion depth limit or convert to iterative",
        "snippet": "import sys\n\n# Option 1: Increase recursion limit (not recommended for production)\nsys.setrecursionlimit(5000)\n\n# Option 2: Convert to iterative with explicit stack\ndef iterative_solution(data):\n    stack = [data]\n    result = []\n    while stack:\n        item = stack.pop()\n        result.append(process(item))\n        for child in get_children(item):\n            stack.append(child)\n    return result",
        "explanation": "Deep recursion should be converted to iteration using an explicit stack.",
    },
}

GENERAL_FIX_TEMPLATE = {
    "description": "Add proper error handling",
    "snippet": "try:\n    # risky operation\n    result = perform_operation()\nexcept SpecificException as e:\n    logger.error(f'Operation failed: {e}')\n    # Handle gracefully\n    result = fallback_value()\nfinally:\n    cleanup_resources()",
    "explanation": "Wrap risky operations in try-except blocks with specific exception types and proper cleanup.",
}


def _generate_contextual_fix(
    error_type: str,
    root_cause: str,
    code_chunks: List[Dict],
    preliminary_fix: str,
) -> Dict:
    """Generate a fix suggestion based on error type and context."""
    template = FIX_TEMPLATES.get(error_type, GENERAL_FIX_TEMPLATE)

    # Enrich with context from code chunks if available
    context_snippet = ""
    if code_chunks:
        # Take the most relevant chunk (lowest distance score)
        best_chunk = min(code_chunks, key=lambda c: c.get("distance", 1.0))
        context_snippet = best_chunk.get("content", "")[:300]

    # Use preliminary fix from LLM if available and more specific
    if preliminary_fix and len(preliminary_fix) > 50:
        description = preliminary_fix
    else:
        description = template["description"]

    return {
        "fix_description": description,
        "code_snippet": template["snippet"],
        "explanation": template["explanation"],
        "affected_code_context": context_snippet,
        "fix_type": error_type,
    }


def fix_suggestion_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: Generate specific fix recommendations.

    Input state keys:
        - parsed_logs (dict): Log analysis results
        - root_cause (str): Root cause identified
        - code_chunks (list): Retrieved code context
        - preliminary_fix (str): Initial fix from root cause agent
    Output state keys:
        - suggested_fix (str): Human-readable fix description
        - fix_code_snippet (str): Example code fix
        - fix_explanation (str): Detailed explanation
    """
    logger.info("[FixSuggestionAgent] Generating fix suggestions")

    parsed_logs = state.get("parsed_logs", {})
    root_cause = state.get("root_cause", "")
    code_chunks = state.get("code_chunks", [])
    preliminary_fix = state.get("preliminary_fix", "")
    error_type = parsed_logs.get("error_type", "Unknown")

    fix_data = _generate_contextual_fix(
        error_type=error_type,
        root_cause=root_cause,
        code_chunks=code_chunks,
        preliminary_fix=preliminary_fix,
    )

    logger.info(f"[FixSuggestionAgent] Fix generated for error type: {error_type}")

    return {
        **state,
        "suggested_fix": fix_data["fix_description"],
        "fix_code_snippet": fix_data["code_snippet"],
        "fix_explanation": fix_data["explanation"],
        "fix_context": fix_data["affected_code_context"],
        "status": "fix_complete",
        "progress": 85,
    }
