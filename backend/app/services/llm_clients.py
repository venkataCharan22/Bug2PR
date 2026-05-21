"""Shared LLM client helpers.

Each agent (root cause, test writer, security auditor) can call into these
to avoid duplicating provider-specific connection logic. Provider order is:

    Bob CLI  →  Gemini  →  Groq  →  Ollama  →  rule-based / template

Bob CLI is the PRIMARY for the IBM Bob Hackathon — every successful
LLM call shows `analysis_method = "bob:cli"` in the response. The others
are fallbacks for resilience (e.g. Bob is rate-limited or offline).

Each `get_*` returns a ready-to-use client object (or None if unavailable).
Each `*_complete` function runs a single prompt and returns the raw text.
"""

import logging
import os
import re
import shutil
import subprocess
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)


# --- IBM Bob CLI (subprocess-based) -----------------------------------------

def _clean_bob_output(raw: str) -> str:
    """Bob wraps real output between `---output---` markers when present.

    Some versions emit YOLO-mode banners, status lines, or chat formatting
    before/after the actual answer. We strip the obvious noise.
    """
    if not raw:
        return ""

    # Preferred: explicit output markers
    m = re.search(r"---output---\s*([\s\S]*?)\s*---output---", raw)
    if m:
        return m.group(1).strip()

    # Otherwise drop the well-known status lines and trim
    cleaned_lines = []
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            cleaned_lines.append(line)
            continue
        if s.startswith("YOLO mode is enabled"):
            continue
        if s.startswith(("✔", "ℹ", "⏳", "→")):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


def get_bob_cli() -> Optional[str]:
    """Return the path to the `bob` CLI if installed and the API key is set."""
    if not settings.BOBSHELL_API_KEY:
        return None
    binary = shutil.which(settings.BOB_CLI_PATH) or shutil.which("bob")
    if not binary:
        logger.debug("Bob CLI not in PATH — install with: npm install -g bobshell")
        return None
    # Quick version check; cheaper than a real prompt
    try:
        subprocess.run(
            [binary, "--version"],
            capture_output=True, check=True, timeout=5,
        )
        return binary
    except Exception as e:
        logger.debug(f"Bob CLI version check failed: {e}")
        return None


def bob_complete(binary: str, prompt: str, max_tokens: int = 1024, temperature: float = 0.1) -> str:
    """
    Invoke `bob` as a subprocess and return the cleaned response text.

    Args:
        binary: Path to the bob CLI (returned by get_bob_cli)
        prompt: The full prompt
        max_tokens: Ignored — bob CLI doesn't expose this knob today
        temperature: Ignored — bob CLI doesn't expose this knob today

    Raises:
        subprocess.CalledProcessError / TimeoutExpired on failure.
    """
    env = {**os.environ, "BOBSHELL_API_KEY": settings.BOBSHELL_API_KEY}
    result = subprocess.run(
        [
            binary,
            "--chat-mode", "ask",
            "--hide-intermediary-output",
            "-y",  # auto-approve any tool calls
            "-p", prompt,
        ],
        capture_output=True,
        text=True,
        timeout=settings.BOB_TIMEOUT_SECONDS,
        env=env,
    )
    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode,
            "bob",
            output=result.stdout,
            stderr=result.stderr,
        )
    return _clean_bob_output(result.stdout)


# --- Gemini (Google) ---------------------------------------------------------

def get_gemini():
    """Return a Gemini client if GOOGLE_API_KEY is set and reachable."""
    if not settings.GOOGLE_API_KEY:
        return None
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents="ping",
            config=types.GenerateContentConfig(
                max_output_tokens=5,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        return client
    except Exception as e:
        logger.debug(f"Gemini unavailable: {e}")
        return None


def gemini_complete(client, prompt: str, max_tokens: int = 1024, temperature: float = 0.1) -> str:
    """Run a prompt against Gemini with thinking disabled (so output isn't truncated)."""
    from google.genai import types
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    return response.text or ""


# --- Groq --------------------------------------------------------------------

def get_groq():
    """Return a Groq client if GROQ_API_KEY is set and reachable."""
    if not settings.GROQ_API_KEY:
        return None
    try:
        from groq import Groq
        client = Groq(api_key=settings.GROQ_API_KEY)
        # Quick ping to validate the key works
        client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=5,
        )
        return client
    except Exception as e:
        logger.debug(f"Groq unavailable: {e}")
        return None


def groq_complete(client, prompt: str, max_tokens: int = 1024, temperature: float = 0.1) -> str:
    """Run a single user prompt against Groq."""
    response = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=max_tokens,
        temperature=temperature,
    )
    return response.choices[0].message.content or ""


# --- Ollama (local) ----------------------------------------------------------

def get_ollama():
    """Return an Ollama LLM wrapper if the local server is reachable."""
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
        return None


def ollama_complete(llm, prompt: str) -> str:
    """Run a prompt against an Ollama LLM."""
    return llm.invoke(prompt) or ""


# --- Provider metadata for tagging analysis_method / test_method / audit_method

def provider_tag(provider: str) -> str:
    """Return a human-readable tag for state['..._method'] fields."""
    return {
        "bob":    "bob:cli",
        "gemini": f"gemini:{settings.GEMINI_MODEL}",
        "groq":   f"groq:{settings.GROQ_MODEL}",
        "ollama": f"ollama:{settings.OLLAMA_MODEL}",
        "rule":   "rule_based",
        "template": "template",
    }.get(provider, provider)
