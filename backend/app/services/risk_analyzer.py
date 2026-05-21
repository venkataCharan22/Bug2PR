"""Risk analysis service - calculates overall project risk scores."""

import logging
import os
from datetime import datetime
from typing import Dict, List

from app.services.code_analyzer import analyze_repository
from app.utils.file_utils import get_code_files

logger = logging.getLogger(__name__)

# Risk score weights by severity
SEVERITY_SCORES = {
    "CRITICAL": 10.0,
    "HIGH": 5.0,
    "MEDIUM": 2.0,
    "LOW": 0.5,
}

RISK_LEVEL_THRESHOLDS = [
    (30.0, "CRITICAL"),
    (15.0, "HIGH"),
    (7.0, "MEDIUM"),
    (0.0, "LOW"),
]


def calculate_risk_score(issues: List[Dict]) -> float:
    """Calculate normalized risk score (0-100) from issue list."""
    raw = sum(SEVERITY_SCORES.get(i.get("severity", "LOW"), 0.5) for i in issues)
    return min(round(raw, 2), 100.0)


def determine_risk_level(score: float) -> str:
    """Map a numeric score to a risk level label."""
    for threshold, level in RISK_LEVEL_THRESHOLDS:
        if score >= threshold:
            return level
    return "LOW"


def build_risks_from_issues(issues: List[Dict]) -> List[Dict]:
    """Convert code analysis issues into risk records."""
    risks = []
    for issue in issues:
        severity = issue.get("severity", "LOW")
        risk_score = SEVERITY_SCORES.get(severity, 0.5)
        risks.append({
            "risk_type": issue.get("issue_type", "UNKNOWN"),
            "risk_level": severity,
            "description": issue.get("description", ""),
            "file_path": issue.get("file_path"),
            "line_number": issue.get("line_number"),
            "recommendation": issue.get("suggested_fix", "Review and fix this issue"),
            "risk_score": risk_score,
        })
    return risks


def add_structural_risks(repo_path: str, risks: List[Dict]) -> List[Dict]:
    """Add repository-level structural risks."""
    files = get_code_files(repo_path)
    extra_risks = []

    # Check for missing essential files
    important_files = {
        "requirements.txt": ("MISSING_REQUIREMENTS", "No requirements.txt found"),
        ".gitignore": ("MISSING_GITIGNORE", "No .gitignore file"),
        "README.md": ("MISSING_README", "No README.md documentation"),
    }
    existing_names = {os.path.basename(f) for f in files}
    for fname, (risk_type, desc) in important_files.items():
        if fname.lower() not in {n.lower() for n in existing_names}:
            extra_risks.append({
                "risk_type": risk_type,
                "risk_level": "LOW",
                "description": desc,
                "file_path": None,
                "line_number": None,
                "recommendation": f"Create a {fname} file",
                "risk_score": 0.5,
            })

    # Check for very large files
    for fpath in files:
        size = os.path.getsize(fpath)
        if size > 500_000:
            extra_risks.append({
                "risk_type": "LARGE_FILE",
                "risk_level": "MEDIUM",
                "description": f"File is very large ({size // 1024}KB): {os.path.basename(fpath)}",
                "file_path": os.path.relpath(fpath, repo_path),
                "line_number": None,
                "recommendation": "Consider breaking this file into smaller modules",
                "risk_score": 2.0,
            })

    # Too many files might indicate poor organization
    if len(files) > 200:
        extra_risks.append({
            "risk_type": "HIGH_COMPLEXITY",
            "risk_level": "MEDIUM",
            "description": f"Repository has {len(files)} files - high complexity",
            "file_path": None,
            "line_number": None,
            "recommendation": "Consider restructuring into modules or microservices",
            "risk_score": 2.0,
        })

    return risks + extra_risks


def analyze_risks(project_id: int, repo_path: str, use_bob: bool = True) -> Dict:
    """
    Full risk analysis for a project repository.

    When `use_bob` is True (the default), we additionally ask IBM Bob CLI
    to review each source file and merge its findings into the risks list.
    Bob is the primary LLM but degrades gracefully to Gemini → Groq if
    unavailable. See bob_repo_scanner for details.

    Returns a structured risk report.
    """
    logger.info(f"Analyzing risks for project {project_id} at {repo_path}")

    # 1. Legacy rule-based code analysis
    analysis_result = analyze_repository(repo_path)
    issues = analysis_result.get("issues", [])

    # 2. Convert issues to risks
    risks = build_risks_from_issues(issues)

    # 3. Add structural risks (large files, complexity, missing files…)
    risks = add_structural_risks(repo_path, risks)

    # 4. NEW: Add Bob-powered AI insights (semantic bug review per file)
    if use_bob:
        try:
            from app.services.bob_repo_scanner import scan_repository_with_bob
            ai_risks = scan_repository_with_bob(repo_path)
            risks.extend(ai_risks)
            logger.info(f"Bob scanner added {len(ai_risks)} AI-driven risks")
        except Exception as e:
            logger.warning(f"Bob scanner failed (continuing without AI risks): {e}")

    # Sort by risk score descending
    risks.sort(key=lambda r: r["risk_score"], reverse=True)

    # Calculate scores
    overall_score = calculate_risk_score(risks)
    risk_level = determine_risk_level(overall_score)

    # Count by level
    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for r in risks:
        lvl = r.get("risk_level", "LOW")
        counts[lvl] = counts.get(lvl, 0) + 1

    report = {
        "project_id": project_id,
        "overall_risk_score": overall_score,
        "risk_level": risk_level,
        "risks": risks,
        "total_risks": len(risks),
        "critical_count": counts["CRITICAL"],
        "high_count": counts["HIGH"],
        "medium_count": counts["MEDIUM"],
        "low_count": counts["LOW"],
        "generated_at": datetime.utcnow().isoformat(),
    }

    logger.info(f"Risk analysis complete: score={overall_score}, level={risk_level}")
    return report
