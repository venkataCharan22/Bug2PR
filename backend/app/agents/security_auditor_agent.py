"""SecurityAuditor Agent - reviews proposed fixes for new vulnerabilities.

The 8th agent in the Bug2PR pipeline. Acts as a gatekeeper: before any
PR is opened, the auditor scans the patch for:
  - Hardcoded secrets / credentials
  - SQL injection openings
  - Insecure deserialization
  - Command injection
  - Weak crypto
  - Disabled security checks
  - New attack surface (eval/exec/subprocess shell=True)

Returns an audit_passed boolean. If False, the orchestrator can either
block the PR or attach the audit findings as PR comments.

Priority: Google Gemini -> Ollama -> Rule-based regex scan.
"""

import logging
import re
from typing import Any, Dict, List

from app.config import settings
from app.services.llm_clients import get_bob_cli, bob_complete

logger = logging.getLogger(__name__)


# --- Rule-based security patterns --------------------------------------------

SECURITY_RULES = [
    {
        "id": "SEC-001",
        "name": "Hardcoded password / API key",
        "pattern": r"(?i)(password|passwd|pwd|api[_-]?key|secret|token)\s*[:=]\s*['\"][^'\"]{4,}['\"]",
        "severity": "critical",
        "category": "secrets",
        "remediation": "Move credentials to environment variables or a secrets manager.",
    },
    {
        "id": "SEC-002",
        "name": "SQL injection risk (string concatenation in query)",
        "pattern": r"(?i)(execute|query)\s*\(\s*['\"`].*\+|\.format\(.*\).*(SELECT|INSERT|UPDATE|DELETE)",
        "severity": "high",
        "category": "injection",
        "remediation": "Use parameterized queries / prepared statements.",
    },
    {
        "id": "SEC-003",
        "name": "Command injection via shell=True",
        "pattern": r"subprocess\.(call|run|Popen|check_output).*shell\s*=\s*True",
        "severity": "high",
        "category": "injection",
        "remediation": "Avoid shell=True; pass argument list and validate inputs.",
    },
    {
        "id": "SEC-004",
        "name": "Use of eval() / exec()",
        "pattern": r"\b(eval|exec)\s*\(",
        "severity": "high",
        "category": "code-execution",
        "remediation": "Avoid eval/exec — use ast.literal_eval or explicit parsing.",
    },
    {
        "id": "SEC-005",
        "name": "Insecure deserialization (pickle.loads on untrusted data)",
        "pattern": r"pickle\.loads?\s*\(",
        "severity": "high",
        "category": "deserialization",
        "remediation": "Use JSON or signed pickle; never deserialize untrusted input.",
    },
    {
        "id": "SEC-006",
        "name": "Weak hash (MD5 / SHA1) used for security",
        "pattern": r"hashlib\.(md5|sha1)\s*\(",
        "severity": "medium",
        "category": "crypto",
        "remediation": "Use SHA-256 or bcrypt/argon2 for security-sensitive hashing.",
    },
    {
        "id": "SEC-007",
        "name": "SSL verification disabled",
        "pattern": r"verify\s*=\s*False|CERT_NONE",
        "severity": "high",
        "category": "tls",
        "remediation": "Never disable certificate verification in production.",
    },
    {
        "id": "SEC-008",
        "name": "Broad exception swallowing (silent except)",
        "pattern": r"except[^:]*:\s*pass",
        "severity": "low",
        "category": "error-handling",
        "remediation": "Log the exception or handle it explicitly; do not swallow.",
    },
    {
        "id": "SEC-009",
        "name": "Open redirect / unsafe URL handling",
        "pattern": r"redirect\s*\(\s*request\.(args|GET|params)",
        "severity": "medium",
        "category": "redirect",
        "remediation": "Validate redirect targets against an allowlist.",
    },
    {
        "id": "SEC-010",
        "name": "Debug mode enabled",
        "pattern": r"debug\s*=\s*True|DEBUG\s*=\s*True",
        "severity": "medium",
        "category": "config",
        "remediation": "Never enable debug mode in production code.",
    },
]


def _rule_based_audit(fix_code: str) -> List[Dict]:
    """Scan fix code for known security anti-patterns."""
    findings = []
    if not fix_code:
        return findings

    for rule in SECURITY_RULES:
        try:
            matches = re.finditer(rule["pattern"], fix_code, re.MULTILINE)
            for m in matches:
                # Find line number
                line_no = fix_code[: m.start()].count("\n") + 1
                snippet = m.group(0)[:120]
                findings.append({
                    "rule_id": rule["id"],
                    "name": rule["name"],
                    "severity": rule["severity"],
                    "category": rule["category"],
                    "line": line_no,
                    "match": snippet,
                    "remediation": rule["remediation"],
                })
        except re.error:
            continue

    return findings


# --- LLM Providers ------------------------------------------------------------

def _get_gemini():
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
    except Exception:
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


def _build_audit_prompt(fix_code: str, error_type: str, language: str) -> str:
    return f"""You are a security engineer reviewing a proposed code fix.

CONTEXT:
- Original bug type: {error_type}
- Language: {language}

PROPOSED FIX CODE:
```{language}
{fix_code[:2000]}
```

Audit this fix for NEW security vulnerabilities it might introduce. Check for:
- Hardcoded secrets / credentials
- SQL/command/code injection
- Insecure deserialization
- Weak cryptography
- Disabled security checks (SSL verify=False, etc.)
- New attack surface from changed control flow

Respond in this exact format:
VERDICT: <PASS|FAIL>
SEVERITY: <none|low|medium|high|critical>
FINDINGS: <one finding per line, format: [SEVERITY] description>
RECOMMENDATION: <short action; or "Ship it" if clean>"""


def _parse_audit_response(text: str) -> Dict:
    verdict_match = re.search(r"VERDICT:\s*(\w+)", text)
    severity_match = re.search(r"SEVERITY:\s*(\w+)", text)
    rec_match = re.search(r"RECOMMENDATION:\s*(.+?)(?:\n\n|\Z)", text, re.DOTALL)
    findings_match = re.search(r"FINDINGS:\s*(.+?)(?:RECOMMENDATION:|\Z)", text, re.DOTALL)

    verdict = (verdict_match.group(1).upper() if verdict_match else "PASS")
    severity = (severity_match.group(1).lower() if severity_match else "none")
    recommendation = (rec_match.group(1).strip() if rec_match else "")

    findings_list = []
    if findings_match:
        raw = findings_match.group(1).strip()
        for line in raw.split("\n"):
            line = line.strip().lstrip("-").strip()
            if line and line.lower() != "none":
                findings_list.append({"description": line[:200]})

    return {
        "verdict": verdict,
        "severity": severity,
        "recommendation": recommendation[:300],
        "findings": findings_list,
    }


# --- LLM-backed audit ---------------------------------------------------------

def _gemini_audit(client, fix_code: str, error_type: str, language: str) -> Dict:
    prompt = _build_audit_prompt(fix_code, error_type, language)
    try:
        from google.genai import types
        config = types.GenerateContentConfig(
            temperature=0.0,
            max_output_tokens=512,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )
    except Exception:
        config = {"temperature": 0.0, "max_output_tokens": 512}

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=config,
    )
    result = _parse_audit_response(response.text or "")
    result["audit_method"] = f"gemini:{settings.GEMINI_MODEL}"
    return result


def _bob_audit(binary, fix_code: str, error_type: str, language: str) -> Dict:
    """Use IBM Bob CLI for the security audit."""
    prompt = _build_audit_prompt(fix_code, error_type, language)
    text = bob_complete(binary, prompt, max_tokens=512, temperature=0.0)
    result = _parse_audit_response(text)
    result["audit_method"] = "bob:cli"
    return result


def _groq_audit(client, fix_code: str, error_type: str, language: str) -> Dict:
    prompt = _build_audit_prompt(fix_code, error_type, language)
    response = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=512,
        temperature=0.0,
    )
    text = response.choices[0].message.content or ""
    result = _parse_audit_response(text)
    result["audit_method"] = f"groq:{settings.GROQ_MODEL}"
    return result


def _ollama_audit(llm, fix_code: str, error_type: str, language: str) -> Dict:
    prompt = _build_audit_prompt(fix_code, error_type, language)
    response = llm.invoke(prompt)
    result = _parse_audit_response(response)
    result["audit_method"] = f"ollama:{settings.OLLAMA_MODEL}"
    return result


# --- Main Node ----------------------------------------------------------------

def _detect_language(affected_files: List[str]) -> str:
    if not affected_files:
        return "python"
    first = affected_files[0].lower()
    if first.endswith(".py"):
        return "python"
    if first.endswith((".js", ".jsx")):
        return "javascript"
    if first.endswith((".ts", ".tsx")):
        return "typescript"
    return "python"


def security_auditor_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: Audit the proposed fix for new security vulnerabilities.

    Reads from state:
        - fix_code_snippet (str): The proposed fix
        - parsed_logs (dict): For error_type context
        - affected_files (list): For language detection

    Writes to state:
        - security_audit (dict):
            - verdict: "PASS" | "FAIL"
            - severity: "none" | "low" | "medium" | "high" | "critical"
            - findings: list of issues
            - rule_findings: regex-based findings
            - recommendation: short action
            - audit_method: how the audit was done
        - audit_passed (bool): Whether PR should proceed
    """
    logger.info("[SecurityAuditorAgent] Auditing proposed fix")

    fix_code = state.get("fix_code_snippet", "")
    parsed_logs = state.get("parsed_logs", {})
    error_type = parsed_logs.get("error_type", "Unknown")
    affected_files = state.get("affected_files", [])
    language = _detect_language(affected_files)

    # Always run rule-based scan (cheap, deterministic)
    rule_findings = _rule_based_audit(fix_code)

    # Try LLM for nuanced review (Bob CLI → Gemini → Groq → Ollama)
    llm_result = None
    bob = get_bob_cli()
    if bob:
        try:
            llm_result = _bob_audit(bob, fix_code, error_type, language)
        except Exception as e:
            logger.warning(f"[SecurityAuditorAgent] Bob CLI failed: {e}")

    if not llm_result:
        gemini = _get_gemini()
        if gemini:
            try:
                llm_result = _gemini_audit(gemini, fix_code, error_type, language)
            except Exception as e:
                logger.warning(f"[SecurityAuditorAgent] Gemini failed: {e}")

    if not llm_result:
        groq = _get_groq()
        if groq:
            try:
                llm_result = _groq_audit(groq, fix_code, error_type, language)
            except Exception as e:
                logger.warning(f"[SecurityAuditorAgent] Groq failed: {e}")

    if not llm_result:
        ollama = _get_ollama()
        if ollama:
            try:
                llm_result = _ollama_audit(ollama, fix_code, error_type, language)
            except Exception as e:
                logger.warning(f"[SecurityAuditorAgent] Ollama failed: {e}")

    # Combine results: rule findings always trump LLM if critical/high
    has_critical_rule = any(f["severity"] in ("critical", "high") for f in rule_findings)

    if llm_result:
        verdict = llm_result["verdict"]
        severity = llm_result["severity"]
        findings = llm_result["findings"]
        recommendation = llm_result["recommendation"]
        audit_method = llm_result["audit_method"]
    else:
        verdict = "FAIL" if has_critical_rule else "PASS"
        severity = max(
            (f["severity"] for f in rule_findings),
            default="none",
            key=lambda s: ["none", "low", "medium", "high", "critical"].index(s),
        )
        findings = []
        recommendation = (
            "Block PR; fix security findings."
            if has_critical_rule
            else "No security issues found by static rules."
        )
        audit_method = "rule_based"

    # Force FAIL if rules found anything critical/high, regardless of LLM
    if has_critical_rule and verdict == "PASS":
        logger.warning("[SecurityAuditorAgent] Overriding LLM PASS — critical rule hit")
        verdict = "FAIL"
        severity = "high"

    audit_passed = verdict == "PASS"

    security_audit = {
        "verdict": verdict,
        "severity": severity,
        "findings": findings,
        "rule_findings": rule_findings,
        "recommendation": recommendation,
        "audit_method": audit_method,
    }

    logger.info(
        f"[SecurityAuditorAgent] Audit complete: verdict={verdict}, "
        f"severity={severity}, rule_hits={len(rule_findings)}"
    )

    return {
        **state,
        "security_audit": security_audit,
        "audit_passed": audit_passed,
        "status": "security_audit_complete",
        "progress": 95,
    }
