"""Repository scanner — Groq primary, Bob fallback.

Walks a project tree, asks an LLM to review each source file, and
returns findings in the same shape as the legacy rule-based risk
analyzer. This is what powers the "AI Error Analysis" sidebar in the
Code Editor.

DESIGN NOTE on LLM order:
The Code Editor sidebar runs across every file in the repo, so we use
**Groq first** here (~2s per file vs ~25s for Bob CLI). The War Room
keeps Bob as primary — that's where judges watch the live debate and
Bob's slow, deliberate reasoning is the showcase. Sidebar = fast scan,
War Room = deep Bob analysis.

Findings shape (matches risk_analyzer.build_risks_from_issues, so the
existing UI just picks them up without any frontend changes):

    {
      "risk_type":    "AI_INSIGHT",
      "risk_score":   0-100,
      "risk_level":   "CRITICAL" | "HIGH" | "MEDIUM" | "LOW",
      "file_path":    "relative/path.py",
      "line_number":  int | None,
      "description":  "what's wrong",
      "recommendation": "how to fix it"
    }
"""

import logging
import os
import re
from pathlib import Path
from typing import Dict, List, Optional

from app.config import settings
from app.services.llm_clients import (
    get_bob_cli, bob_complete,
    get_gemini, gemini_complete,
    get_groq, groq_complete,
)

logger = logging.getLogger(__name__)

# Only scan these extensions (avoid binaries, vendored, etc.)
CODE_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go"}

# Skip these directories entirely
SKIP_DIRS = {
    "node_modules", "venv", ".venv", "__pycache__", ".git",
    "dist", "build", ".pytest_cache", "chroma_db", "uploads",
}

# Cap so a scan finishes in a reasonable time, especially with Bob CLI
MAX_FILES = 8
MAX_FILE_BYTES = 6000  # truncate larger files


SEVERITY_TO_SCORE = {"critical": 95, "high": 75, "medium": 55, "low": 30}


def _walk_code_files(repo_path: str) -> List[Path]:
    """Find code files in the repo, deepest-last (stable sort by size desc)."""
    root = Path(repo_path)
    if not root.exists():
        return []

    found: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        # Mutate dirnames in-place to skip entire trees
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            p = Path(dirpath) / f
            if p.suffix.lower() in CODE_EXTENSIONS and p.is_file():
                found.append(p)

    # Prefer richer files first (typically more interesting), then alpha
    found.sort(key=lambda p: (-p.stat().st_size if p.exists() else 0, str(p)))
    return found[:MAX_FILES]


def _build_review_prompt(rel_path: str, content: str) -> str:
    return f"""You are a senior code reviewer. Audit this file for real bugs,
security issues, error-handling gaps, and obvious quality problems.

DO NOT flag style nits, missing type hints, or docstring formatting.
Only call out things that could plausibly break in production.

FILE: {rel_path}
```
{content[:MAX_FILE_BYTES]}
```

For each issue, respond in EXACTLY this format (one block per issue, max 5):

ISSUE
LINE: <line number, or 0 if unknown>
SEVERITY: <critical|high|medium|low>
WHAT: <one short sentence — what's wrong>
FIX:  <one short sentence — how to fix it>
END

If the file looks clean, respond with the single line: CLEAN
"""


def _parse_findings(text: str, file_path: str) -> List[Dict]:
    """Pull ISSUE blocks out of Bob/Gemini/Groq's response."""
    if not text or "CLEAN" in text.split("\n")[0]:
        return []

    findings: List[Dict] = []
    # Split into blocks delimited by ISSUE … END
    pattern = re.compile(
        r"ISSUE\s*\n(.*?)(?:\nEND|\Z)",
        re.DOTALL | re.IGNORECASE,
    )
    for m in pattern.finditer(text):
        block = m.group(1)

        def grab(label: str) -> str:
            mm = re.search(rf"^{label}:\s*(.+?)$", block, re.MULTILINE | re.IGNORECASE)
            return mm.group(1).strip() if mm else ""

        line_raw = grab("LINE")
        try:
            line = int(re.search(r"\d+", line_raw).group(0)) if line_raw else None
            if line == 0:
                line = None
        except (AttributeError, ValueError):
            line = None

        sev = grab("SEVERITY").lower() or "medium"
        if sev not in SEVERITY_TO_SCORE:
            sev = "medium"
        what = grab("WHAT")
        fix = grab("FIX")

        if not what:
            continue

        findings.append({
            "risk_type": "AI_INSIGHT",
            "risk_score": SEVERITY_TO_SCORE[sev],
            "risk_level": sev.upper(),
            "file_path": file_path,
            "line_number": line,
            "description": what[:300],
            "recommendation": fix[:300] if fix else "Review the affected code path.",
        })

    return findings


def _review_one_file(rel_path: str, content: str) -> List[Dict]:
    """Run a single file through the LLM chain: Groq → Gemini → Bob.

    Groq is primary HERE because the sidebar scans every file in the repo
    and we don't want each click of "Analyze" to take 3+ minutes. Bob is
    still the showcase LLM in the War Room (which judges actually watch).
    """
    prompt = _build_review_prompt(rel_path, content)

    # 1. Groq (very fast, ~2s per file)
    groq = get_groq()
    if groq:
        try:
            text = groq_complete(groq, prompt, max_tokens=900, temperature=0.2)
            findings = _parse_findings(text, rel_path)
            if findings or "CLEAN" in (text or ""):
                logger.info(f"[RepoScanner] {rel_path}: groq → {len(findings)} findings")
                return findings
        except Exception as e:
            logger.warning(f"[RepoScanner] Groq failed on {rel_path}: {e}")

    # 2. Gemini (fast cloud)
    gemini = get_gemini()
    if gemini:
        try:
            text = gemini_complete(gemini, prompt, max_tokens=900, temperature=0.2)
            findings = _parse_findings(text, rel_path)
            if findings or "CLEAN" in (text or ""):
                logger.info(f"[RepoScanner] {rel_path}: gemini → {len(findings)} findings")
                return findings
        except Exception as e:
            logger.warning(f"[RepoScanner] Gemini failed on {rel_path}: {e}")

    # 3. Bob CLI (last resort — slow but always works)
    bob = get_bob_cli()
    if bob:
        try:
            text = bob_complete(bob, prompt, max_tokens=900, temperature=0.2)
            findings = _parse_findings(text, rel_path)
            if findings or "CLEAN" in (text or ""):
                logger.info(f"[RepoScanner] {rel_path}: bob:cli → {len(findings)} findings")
                return findings
        except Exception as e:
            logger.warning(f"[RepoScanner] Bob failed on {rel_path}: {e}")

    return []


def scan_repository_with_bob(repo_path: str) -> List[Dict]:
    """
    Walk the repo and ask the LLM (Bob preferred) to find real bugs in
    each file. Returns a list of risk-shaped findings ready to merge into
    `risk_analyzer.analyze_risks`.

    Bounded by MAX_FILES so it returns in finite time, especially with
    Bob CLI (~25s per file).
    """
    files = _walk_code_files(repo_path)
    if not files:
        logger.info(f"[BobScanner] No code files under {repo_path}")
        return []

    root = Path(repo_path)
    all_findings: List[Dict] = []

    for path in files:
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            logger.debug(f"[BobScanner] Cannot read {path}: {e}")
            continue

        if not content.strip():
            continue

        rel = str(path.relative_to(root)) if path.is_relative_to(root) else path.name
        findings = _review_one_file(rel, content)
        all_findings.extend(findings)

    logger.info(
        f"[BobScanner] Scanned {len(files)} files → {len(all_findings)} findings"
    )
    return all_findings
