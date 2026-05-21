"""TestWriter Agent - generates regression tests for the proposed fix.

This is the 7th agent in the Bug2PR pipeline. It ensures every auto-fix
ships with a regression test that proves the bug is gone.

Priority: IBM Bob CLI -> Google Gemini -> Groq -> Ollama/gemma3 -> Template
"""

import logging
import re
from typing import Any, Dict, List

from app.config import settings
from app.services.llm_clients import get_bob_cli, bob_complete

logger = logging.getLogger(__name__)


# --- LLM Providers ------------------------------------------------------------

def _get_gemini():
    if not settings.GOOGLE_API_KEY:
        return None
    try:
        from google import genai
        client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        # Use thinking_budget=0 in the warmup so the ping fits in 5 tokens
        try:
            from google.genai import types
            client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents="ping",
                config=types.GenerateContentConfig(
                    max_output_tokens=5,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                ),
            )
        except Exception:
            # Older SDK or model that doesn't support thinking_config
            client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents="ping",
                config={"max_output_tokens": 5},
            )
        return client
    except Exception as e:
        logger.debug(f"Gemini unavailable: {e}")
        return None


def _get_groq():
    if not settings.GROQ_API_KEY:
        return None
    try:
        from groq import Groq
        client = Groq(api_key=settings.GROQ_API_KEY)
        client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=5,
        )
        return client
    except Exception:
        return None


def _get_ollama():
    try:
        from langchain_ollama import OllamaLLM
        llm = OllamaLLM(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=0.1,
        )
        llm.invoke("ping")
        return llm
    except Exception:
        return None


# --- Test generation prompt ---------------------------------------------------

def _build_test_prompt(
    error_type: str,
    error_message: str,
    root_cause: str,
    fix_snippet: str,
    affected_files: List[str],
    language: str,
) -> str:
    file_list = ", ".join(affected_files[:3]) if affected_files else "unknown"

    return f"""Generate a short regression test that proves this bug is fixed.

Bug: {error_type} — {error_message[:200]}
File: {file_list}
Root cause: {root_cause[:300]}

Respond in EXACTLY this format (no extra prose, keep the test under 30 lines):

NAME: test_<short_descriptive_name>
FRAMEWORK: pytest
CODE:
```{language}
<short {language} test code here, max 30 lines>
```
WHY: <one sentence>"""


def _parse_test_response(text: str, language: str) -> Dict:
    result = {
        "test_name": "test_regression",
        "test_framework": "pytest" if language == "python" else "jest",
        "test_code": "",
        "test_explanation": "",
    }

    # Accept both new (NAME/FRAMEWORK/CODE/WHY) and old (TEST_NAME/...) formats
    name_match = (
        re.search(r"^NAME:\s*(\S+)", text, re.MULTILINE)
        or re.search(r"^TEST_NAME:\s*(\S+)", text, re.MULTILINE)
    )
    if name_match:
        result["test_name"] = name_match.group(1).strip()

    fw_match = (
        re.search(r"^FRAMEWORK:\s*(\S+)", text, re.MULTILINE)
        or re.search(r"^TEST_FRAMEWORK:\s*(\S+)", text, re.MULTILINE)
    )
    if fw_match:
        result["test_framework"] = fw_match.group(1).strip()

    # Most robust: find ANY fenced code block (Gemini sometimes returns multiple)
    code_match = re.search(r"```(?:\w+)?\s*\n(.+?)```", text, re.DOTALL)
    if code_match:
        result["test_code"] = code_match.group(1).strip()
    else:
        # Last-ditch: look for indented test_ block (no fences)
        bare_match = re.search(
            r"(?:^|\n)(def test_\w+.+?)(?:\n\n[A-Z]+:|\Z)",
            text, re.DOTALL,
        )
        if bare_match:
            result["test_code"] = bare_match.group(1).strip()

    # Extract explanation (WHY or EXPLANATION)
    exp_match = (
        re.search(r"^WHY:\s*(.+?)(?:\n\n|\Z)", text, re.MULTILINE | re.DOTALL)
        or re.search(r"^EXPLANATION:\s*(.+?)(?:\n\n|\Z)", text, re.MULTILINE | re.DOTALL)
    )
    if exp_match:
        result["test_explanation"] = exp_match.group(1).strip()[:300]

    return result


# --- Template-based fallback --------------------------------------------------

def _template_test(error_type: str, affected_files: List[str], language: str) -> Dict:
    """Generate a generic regression test when no LLM is available."""

    module = "module_under_test"
    if affected_files:
        # Strip path & extension: backend/app/foo.py -> foo
        first = affected_files[0]
        module = first.split("/")[-1].rsplit(".", 1)[0]

    templates = {
        "NullPointerError": {
            "name": f"test_{module}_handles_none_input",
            "code": f"""import pytest
from {module} import target_function


def test_{module}_handles_none_input():
    \"\"\"Regression: ensure None input does not raise NullPointerError.\"\"\"
    # Before fix: this raised AttributeError on None.attribute
    # After fix: should return safe default or raise specific exception
    result = target_function(None)
    assert result is not None or result == ""  # adjust to fix's contract
""",
        },
        "IndexError": {
            "name": f"test_{module}_handles_out_of_bounds",
            "code": f"""import pytest
from {module} import target_function


def test_{module}_handles_out_of_bounds():
    \"\"\"Regression: out-of-range index must not crash.\"\"\"
    empty_list = []
    # Before fix: target_function(empty_list, 5) raised IndexError
    # After fix: should return None / default / raise IndexError clearly
    result = target_function(empty_list, 5)
    assert result is None or result == "default"
""",
        },
        "KeyError": {
            "name": f"test_{module}_missing_key_returns_default",
            "code": f"""import pytest
from {module} import target_function


def test_{module}_missing_key_returns_default():
    \"\"\"Regression: missing dict key must not raise KeyError.\"\"\"
    data = {{}}
    # Before fix: data['missing'] raised KeyError
    # After fix: should use .get() with a default
    result = target_function(data, "missing")
    assert result is None or result == "default"
""",
        },
        "ZeroDivisionError": {
            "name": f"test_{module}_zero_divisor_safe",
            "code": f"""import pytest
from {module} import target_function


def test_{module}_zero_divisor_safe():
    \"\"\"Regression: zero divisor must not raise ZeroDivisionError.\"\"\"
    # Before fix: target_function(10, 0) raised ZeroDivisionError
    # After fix: returns 0 or raises a domain-specific exception
    result = target_function(10, 0)
    assert result == 0 or result is None
""",
        },
    }

    chosen = templates.get(
        error_type,
        {
            "name": f"test_{module}_does_not_raise_{error_type.lower()}",
            "code": f"""import pytest
from {module} import target_function


def test_{module}_does_not_raise_{error_type.lower()}():
    \"\"\"Regression test for {error_type}.\"\"\"
    # Reproduce the original failure condition, then assert the fix holds.
    try:
        result = target_function(buggy_input)
        assert result is not None
    except {error_type}:
        pytest.fail("{error_type} was raised - fix did not hold")
""",
        },
    )

    return {
        "test_name": chosen["name"],
        "test_framework": "pytest" if language == "python" else "jest",
        "test_code": chosen["code"],
        "test_explanation": (
            f"Regression test for {error_type}. "
            "Verifies the buggy code path no longer raises the original error."
        ),
    }


# --- LLM call helpers ---------------------------------------------------------

def _detect_language(affected_files: List[str]) -> str:
    if not affected_files:
        return "python"
    first = affected_files[0].lower()
    if first.endswith((".py",)):
        return "python"
    if first.endswith((".js", ".jsx")):
        return "javascript"
    if first.endswith((".ts", ".tsx")):
        return "typescript"
    if first.endswith((".java",)):
        return "java"
    if first.endswith((".go",)):
        return "go"
    return "python"


def _gemini_write_test(client, parsed_logs: Dict, state: Dict) -> Dict:
    affected_files = state.get("affected_files", [])
    language = _detect_language(affected_files)
    prompt = _build_test_prompt(
        error_type=parsed_logs.get("error_type", "Unknown"),
        error_message=parsed_logs.get("error_message", ""),
        root_cause=state.get("root_cause", ""),
        fix_snippet=state.get("fix_code_snippet", ""),
        affected_files=affected_files,
        language=language,
    )
    try:
        from google.genai import types
        config = types.GenerateContentConfig(
            temperature=0.2,
            max_output_tokens=1024,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )
    except Exception:
        config = {"temperature": 0.2, "max_output_tokens": 1024}

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=config,
    )
    result = _parse_test_response(response.text or "", language)
    result["test_method"] = f"gemini:{settings.GEMINI_MODEL}"
    return result


def _bob_write_test(binary, parsed_logs: Dict, state: Dict) -> Dict:
    affected_files = state.get("affected_files", [])
    language = _detect_language(affected_files)
    prompt = _build_test_prompt(
        error_type=parsed_logs.get("error_type", "Unknown"),
        error_message=parsed_logs.get("error_message", ""),
        root_cause=state.get("root_cause", ""),
        fix_snippet=state.get("fix_code_snippet", ""),
        affected_files=affected_files,
        language=language,
    )
    text = bob_complete(binary, prompt, max_tokens=1024, temperature=0.2)
    result = _parse_test_response(text, language)
    result["test_method"] = "bob:cli"
    return result


def _groq_write_test(client, parsed_logs: Dict, state: Dict) -> Dict:
    affected_files = state.get("affected_files", [])
    language = _detect_language(affected_files)
    prompt = _build_test_prompt(
        error_type=parsed_logs.get("error_type", "Unknown"),
        error_message=parsed_logs.get("error_message", ""),
        root_cause=state.get("root_cause", ""),
        fix_snippet=state.get("fix_code_snippet", ""),
        affected_files=affected_files,
        language=language,
    )
    response = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1024,
        temperature=0.2,
    )
    text = response.choices[0].message.content or ""
    result = _parse_test_response(text, language)
    result["test_method"] = f"groq:{settings.GROQ_MODEL}"
    return result


def _ollama_write_test(llm, parsed_logs: Dict, state: Dict) -> Dict:
    affected_files = state.get("affected_files", [])
    language = _detect_language(affected_files)
    prompt = _build_test_prompt(
        error_type=parsed_logs.get("error_type", "Unknown"),
        error_message=parsed_logs.get("error_message", ""),
        root_cause=state.get("root_cause", ""),
        fix_snippet=state.get("fix_code_snippet", ""),
        affected_files=affected_files,
        language=language,
    )
    response = llm.invoke(prompt)
    result = _parse_test_response(response, language)
    result["test_method"] = f"ollama:{settings.OLLAMA_MODEL}"
    return result


# --- Main Node ----------------------------------------------------------------

def test_writer_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: Generate a regression test for the proposed fix.

    Reads from state:
        - parsed_logs (dict): Log analysis (for error_type)
        - root_cause (str): Why the bug happened
        - fix_code_snippet (str): The proposed fix
        - affected_files (list): Files being modified

    Writes to state:
        - generated_test (str): The complete test code
        - test_name (str): Function name of the test
        - test_framework (str): pytest / jest / unittest etc.
        - test_explanation (str): What the test verifies
        - test_method (str): How it was generated (gemini/ollama/template)
    """
    logger.info("[TestWriterAgent] Generating regression test")

    parsed_logs = state.get("parsed_logs", {})
    error_type = parsed_logs.get("error_type", "Unknown")
    result = None

    # 1. IBM Bob CLI (primary)
    bob = get_bob_cli()
    if bob:
        try:
            result = _bob_write_test(bob, parsed_logs, state)
            logger.info("[TestWriterAgent] Bob CLI test generated")
        except Exception as e:
            logger.warning(f"[TestWriterAgent] Bob CLI failed: {e}")

    # 2. Gemini
    if not result or not result.get("test_code"):
        gemini = _get_gemini()
        if gemini:
            try:
                result = _gemini_write_test(gemini, parsed_logs, state)
                logger.info(f"[TestWriterAgent] Gemini test generated ({settings.GEMINI_MODEL})")
            except Exception as e:
                logger.warning(f"[TestWriterAgent] Gemini failed: {e}")

    # 3. Groq
    if not result or not result.get("test_code"):
        groq = _get_groq()
        if groq:
            try:
                result = _groq_write_test(groq, parsed_logs, state)
                logger.info(f"[TestWriterAgent] Groq test generated ({settings.GROQ_MODEL})")
            except Exception as e:
                logger.warning(f"[TestWriterAgent] Groq failed: {e}")

    # 4. Ollama
    if not result or not result.get("test_code"):
        ollama = _get_ollama()
        if ollama:
            try:
                result = _ollama_write_test(ollama, parsed_logs, state)
                logger.info(f"[TestWriterAgent] Ollama test generated")
            except Exception as e:
                logger.warning(f"[TestWriterAgent] Ollama failed: {e}")

    # 5. Template fallback
    if not result or not result.get("test_code"):
        logger.info("[TestWriterAgent] Using template-based test (no LLM available)")
        language = _detect_language(state.get("affected_files", []))
        result = _template_test(error_type, state.get("affected_files", []), language)
        result["test_method"] = "template"

    logger.info(
        f"[TestWriterAgent] Test ready: name={result.get('test_name')}, "
        f"framework={result.get('test_framework')}"
    )

    return {
        **state,
        "generated_test": result.get("test_code", ""),
        "test_name": result.get("test_name", "test_regression"),
        "test_framework": result.get("test_framework", "pytest"),
        "test_explanation": result.get("test_explanation", ""),
        "test_method": result.get("test_method", "template"),
        "status": "test_writer_complete",
        "progress": 90,
    }
