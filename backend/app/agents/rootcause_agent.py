"""Root Cause Analysis Agent - uses LLM reasoning to determine root cause.

Priority: IBM Bob CLI -> Google Gemini -> Groq -> Ollama/gemma3 -> Rule-based
"""

import logging
from typing import Any, Dict, List, Optional

from app.config import settings
from app.services.llm_clients import get_bob_cli, bob_complete

logger = logging.getLogger(__name__)


# --- LLM Providers ------------------------------------------------------------

def _get_gemini():
    """Try Google Gemini API via the new google-genai SDK (online, no local setup needed)."""
    if not settings.GOOGLE_API_KEY:
        return None
    try:
        from google import genai
        client = genai.Client(api_key=settings.GOOGLE_API_KEY)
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
    """Try Groq (cloud, very fast - free tier)."""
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
    except Exception as e:
        logger.debug(f"Groq unavailable: {e}")
        return None


def _get_ollama():
    """Try local Ollama with gemma3 (fast, high quality)."""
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
        pass

    try:
        from langchain_community.llms import Ollama
        llm = Ollama(model=settings.OLLAMA_MODEL, base_url=settings.OLLAMA_BASE_URL)
        llm.invoke("ping")
        return llm
    except Exception:
        pass

    return None


# --- Prompt + response parsing ------------------------------------------------

def _build_prompt(parsed_logs: Dict, code_chunks: List[Dict]) -> str:
    error_msg = parsed_logs.get("error_message", "")
    error_type = parsed_logs.get("error_type", "Unknown")
    stack_trace = parsed_logs.get("stack_trace", "")
    files = parsed_logs.get("files", [])

    code_context = "\n\n".join(
        f"--- {c.get('file_path', 'unknown')} (line {c.get('start_line', 0)}) ---\n{c['content']}"
        for c in code_chunks[:5]
    )

    return f"""You are an expert software engineer performing root cause analysis.

ERROR INFORMATION:
- Error Type: {error_type}
- Error Message: {error_msg}
- Affected Files: {', '.join(files[:5])}

STACK TRACE:
{stack_trace[:800] if stack_trace else 'Not available'}

RELEVANT CODE CONTEXT:
{code_context[:2000] if code_context else 'Not available'}

Analyze the error and provide:
1. ROOT CAUSE: What specifically caused this error? (2-3 sentences)
2. SUGGESTED FIX: What code change would fix this? (be specific)
3. CONFIDENCE: How confident are you (0.0-1.0)?

Respond in this exact format:
ROOT_CAUSE: <your analysis>
SUGGESTED_FIX: <specific fix>
CONFIDENCE: <0.0-1.0>"""


def _parse_llm_response(text: str) -> Dict:
    result = {"root_cause": "", "suggested_fix": "", "confidence_score": 0.7}
    for line in text.strip().split("\n"):
        if line.startswith("ROOT_CAUSE:"):
            result["root_cause"] = line.replace("ROOT_CAUSE:", "").strip()
        elif line.startswith("SUGGESTED_FIX:"):
            result["suggested_fix"] = line.replace("SUGGESTED_FIX:", "").strip()
        elif line.startswith("CONFIDENCE:"):
            try:
                result["confidence_score"] = float(line.replace("CONFIDENCE:", "").strip())
            except ValueError:
                pass
    if not result["root_cause"]:
        result["root_cause"] = text[:500]
    return result


def _gemini_root_cause(client, parsed_logs: Dict, code_chunks: List[Dict]) -> Dict:
    """Use Google Gemini (new google-genai SDK) for root cause analysis."""
    prompt = _build_prompt(parsed_logs, code_chunks)
    try:
        from google.genai import types
        config = types.GenerateContentConfig(
            temperature=0.1,
            max_output_tokens=768,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )
    except Exception:
        config = {"temperature": 0.1, "max_output_tokens": 768}

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=config,
    )
    result = _parse_llm_response(response.text or "")
    result["analysis_method"] = f"gemini:{settings.GEMINI_MODEL}"
    return result


def _bob_root_cause(binary, parsed_logs: Dict, code_chunks: List[Dict]) -> Dict:
    """Use IBM Bob CLI for root cause analysis."""
    prompt = _build_prompt(parsed_logs, code_chunks)
    text = bob_complete(binary, prompt, max_tokens=768, temperature=0.1)
    result = _parse_llm_response(text)
    result["analysis_method"] = "bob:cli"
    return result


def _groq_root_cause(client, parsed_logs: Dict, code_chunks: List[Dict]) -> Dict:
    """Use Groq for root cause analysis."""
    prompt = _build_prompt(parsed_logs, code_chunks)
    response = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=768,
        temperature=0.1,
    )
    text = response.choices[0].message.content or ""
    result = _parse_llm_response(text)
    result["analysis_method"] = f"groq:{settings.GROQ_MODEL}"
    return result


def _ollama_root_cause(llm, parsed_logs: Dict, code_chunks: List[Dict]) -> Dict:
    prompt = _build_prompt(parsed_logs, code_chunks)
    response = llm.invoke(prompt)
    result = _parse_llm_response(response)
    result["analysis_method"] = f"ollama:{settings.OLLAMA_MODEL}"
    return result


# --- Rule-based fallback ------------------------------------------------------

def _rule_based_root_cause(parsed_logs: Dict, code_chunks: List[Dict]) -> Dict:
    """Fallback root cause analysis using rules when LLM is unavailable."""
    error_type = parsed_logs.get("error_type", "Unknown")
    files = parsed_logs.get("files", [])
    line_numbers = parsed_logs.get("line_numbers", [])

    rule_map = {
        "NullPointerError": (
            "A variable is being accessed when it has a None/null value. "
            "The object was not properly initialized before use.",
            "Add null/None checks before accessing object attributes or methods.",
            0.75,
        ),
        "IndexError": (
            "An attempt was made to access an index outside the valid range of a collection.",
            "Validate array/list bounds before access, or use safe indexing with default values.",
            0.80,
        ),
        "KeyError": (
            "A dictionary key that does not exist was accessed.",
            "Use dict.get(key, default) instead of dict[key], or check key existence first.",
            0.82,
        ),
        "ImportError": (
            "A required module or package could not be imported.",
            "Install the missing package (pip install <package>) or fix the import path.",
            0.90,
        ),
        "DatabaseError": (
            "A database operation failed due to connection issues, schema mismatch, or invalid queries.",
            "Check database connection, query syntax, and table/column names.",
            0.70,
        ),
        "ConnectionError": (
            "A network connection failed. The remote service may be unavailable.",
            "Add retry logic, check service availability, and validate connection parameters.",
            0.78,
        ),
        "TypeError": (
            "An operation was performed on an object of an inappropriate type.",
            "Check argument types and add type validation or conversion before the operation.",
            0.77,
        ),
        "SyntaxError": (
            "The code contains a syntax error that prevents it from being parsed.",
            "Fix the syntax error at the indicated line. Check for missing colons, brackets, or quotes.",
            0.95,
        ),
        "ZeroDivisionError": (
            "Division or modulo was attempted with a zero divisor.",
            "Add a check to ensure the divisor is not zero before performing the operation.",
            0.95,
        ),
    }

    root_cause, suggested_fix, confidence = rule_map.get(
        error_type,
        (
            f"An error of type {error_type} occurred. Review the stack trace for details.",
            "Examine the error message and stack trace to identify the failing code path.",
            0.5,
        ),
    )

    if files:
        root_cause += f" The error originates in: {', '.join(files[:3])}."
    if line_numbers:
        root_cause += f" First occurrence at line {line_numbers[0]}."

    return {
        "root_cause": root_cause,
        "suggested_fix": suggested_fix,
        "confidence_score": confidence,
        "analysis_method": "rule_based",
    }


# --- Main Node ----------------------------------------------------------------

def root_cause_analysis_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: Determine the root cause of the bug.

    Tries providers in order:
      1. Google Gemini (online, fastest - set GOOGLE_API_KEY in .env)
      2. Ollama with gemma3 (local, fast)
      3. Rule-based (always works, no LLM needed)
    """
    logger.info("[RootCauseAgent] Starting root cause analysis")

    parsed_logs = state.get("parsed_logs", {})
    code_chunks = state.get("code_chunks", [])
    result = None

    # 1. IBM Bob CLI (primary — hackathon eligibility)
    bob = get_bob_cli()
    if bob:
        try:
            result = _bob_root_cause(bob, parsed_logs, code_chunks)
            logger.info("[RootCauseAgent] Bob CLI analysis complete")
        except Exception as e:
            logger.warning(f"[RootCauseAgent] Bob CLI failed: {e}")

    # 2. Google Gemini (online)
    if not result:
        gemini = _get_gemini()
        if gemini:
            try:
                result = _gemini_root_cause(gemini, parsed_logs, code_chunks)
                logger.info(f"[RootCauseAgent] Gemini analysis complete ({settings.GEMINI_MODEL})")
            except Exception as e:
                logger.warning(f"[RootCauseAgent] Gemini failed: {e}")

    # 2. Groq (cloud, very fast)
    if not result:
        groq = _get_groq()
        if groq:
            try:
                result = _groq_root_cause(groq, parsed_logs, code_chunks)
                logger.info(f"[RootCauseAgent] Groq analysis complete ({settings.GROQ_MODEL})")
            except Exception as e:
                logger.warning(f"[RootCauseAgent] Groq failed: {e}")

    # 3. Ollama / gemma3 (local)
    if not result:
        ollama = _get_ollama()
        if ollama:
            try:
                result = _ollama_root_cause(ollama, parsed_logs, code_chunks)
                logger.info(f"[RootCauseAgent] Ollama/{settings.OLLAMA_MODEL} analysis complete")
            except Exception as e:
                logger.warning(f"[RootCauseAgent] Ollama failed: {e}")

    # 4. Rule-based fallback
    if not result:
        logger.info("[RootCauseAgent] Using rule-based analysis (no LLM available)")
        result = _rule_based_root_cause(parsed_logs, code_chunks)

    return {
        **state,
        "root_cause": result["root_cause"],
        "confidence_score": result.get("confidence_score", 0.7),
        "analysis_method": result.get("analysis_method", "rule_based"),
        "preliminary_fix": result.get("suggested_fix", ""),
        "status": "root_cause_complete",
        "progress": 70,
    }
