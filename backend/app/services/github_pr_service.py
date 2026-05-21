"""GitHub PR Generator Service - the autonomous '2PR' in Bug2PR.

Takes the fix output from the agent pipeline and:
  1. Creates a new branch
  2. Commits the fix (and the generated regression test)
  3. Opens a pull request with a structured description

When no GITHUB_TOKEN is configured, this falls back to "dry-run mode":
it returns a fully-formed PR payload (title, body, diff) without
calling the GitHub API, so the UI can still show the user what *would*
have been opened.
"""

import base64
import logging
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com"


# --- Helpers ------------------------------------------------------------------

def _headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _slug(text: str, max_len: int = 30) -> str:
    """Sanitize a string for use in a git branch name."""
    out = "".join(c if c.isalnum() else "-" for c in text.lower())
    out = "-".join(filter(None, out.split("-")))
    return out[:max_len] or "fix"


def _build_pr_title(error_type: str, affected_files: List[str]) -> str:
    file_hint = affected_files[0].split("/")[-1] if affected_files else "module"
    return f"fix({_slug(file_hint, 20)}): {error_type} regression"


def _build_pr_body(state: Dict[str, Any]) -> str:
    """Compose a structured PR body from the full agent state."""
    parsed_logs = state.get("parsed_logs", {})
    audit = state.get("security_audit", {})

    error_type = parsed_logs.get("error_type", "Unknown")
    error_msg = parsed_logs.get("error_message", "")
    root_cause = state.get("root_cause", "")
    fix_explanation = state.get("fix_explanation", "")
    test_name = state.get("test_name", "")
    test_framework = state.get("test_framework", "pytest")
    confidence = state.get("confidence_score", 0)
    method = state.get("analysis_method", "unknown")
    elapsed = state.get("elapsed_seconds", "—")

    audit_block = ""
    if audit:
        verdict = audit.get("verdict", "—")
        emoji = "✅" if verdict == "PASS" else "⚠️"
        audit_block = (
            f"\n### 🛡️ Security Audit\n\n"
            f"- **Verdict:** {emoji} `{verdict}`\n"
            f"- **Severity:** `{audit.get('severity', 'none')}`\n"
            f"- **Method:** `{audit.get('audit_method', '—')}`\n"
        )
        rule_findings = audit.get("rule_findings", [])
        if rule_findings:
            audit_block += "\n**Static findings:**\n"
            for f in rule_findings[:5]:
                audit_block += f"- `{f['rule_id']}` ({f['severity']}): {f['name']}\n"

    return f"""## 🤖 Bug2PR — Autonomous Fix

This pull request was generated automatically by **Bug2PR**.

### 🐛 The Bug
- **Type:** `{error_type}`
- **Message:** `{error_msg[:200]}`
- **Pipeline time:** {elapsed} seconds (error → PR)

### 🧠 Root Cause
{root_cause[:600]}

### 🔧 The Fix
{fix_explanation[:600]}

### 🧪 Regression Test
- Test name: `{test_name}`
- Framework: `{test_framework}`

### 📊 Confidence
- Score: **{round(float(confidence) * 100)}%**
- Method: `{method}`
{audit_block}
---

> ⚠️ **Human review required.** Bug2PR is a development partner, not a replacement.
> Review the diff, run the test suite, and merge if everything looks good.

*Generated at {datetime.utcnow().isoformat()}Z*
"""


# --- GitHub API calls ---------------------------------------------------------

async def _gh_get(client: httpx.AsyncClient, path: str) -> Optional[Dict]:
    r = await client.get(f"{GITHUB_API}{path}", headers=_headers(), timeout=15.0)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


async def _gh_post(client: httpx.AsyncClient, path: str, payload: Dict) -> Dict:
    r = await client.post(
        f"{GITHUB_API}{path}", headers=_headers(), json=payload, timeout=20.0,
    )
    r.raise_for_status()
    return r.json()


async def _gh_put(client: httpx.AsyncClient, path: str, payload: Dict) -> Dict:
    r = await client.put(
        f"{GITHUB_API}{path}", headers=_headers(), json=payload, timeout=20.0,
    )
    r.raise_for_status()
    return r.json()


async def _get_default_branch_sha(
    client: httpx.AsyncClient, owner: str, repo: str, branch: str,
) -> Tuple[str, str]:
    """Return (branch_name, head_sha)."""
    ref = await _gh_get(client, f"/repos/{owner}/{repo}/git/ref/heads/{branch}")
    if ref:
        return branch, ref["object"]["sha"]
    # Fall back to the repo's default branch
    repo_info = await _gh_get(client, f"/repos/{owner}/{repo}")
    if not repo_info:
        raise ValueError(f"Repo {owner}/{repo} not accessible")
    default = repo_info["default_branch"]
    ref = await _gh_get(client, f"/repos/{owner}/{repo}/git/ref/heads/{default}")
    return default, ref["object"]["sha"]


async def _create_branch(
    client: httpx.AsyncClient, owner: str, repo: str, branch: str, sha: str,
) -> Dict:
    return await _gh_post(
        client,
        f"/repos/{owner}/{repo}/git/refs",
        {"ref": f"refs/heads/{branch}", "sha": sha},
    )


async def _put_file(
    client: httpx.AsyncClient,
    owner: str,
    repo: str,
    branch: str,
    path: str,
    content: str,
    message: str,
) -> Dict:
    """Create or update a file on the branch."""
    encoded = base64.b64encode(content.encode()).decode()

    # Check if file exists to get SHA for update
    existing = await _gh_get(
        client, f"/repos/{owner}/{repo}/contents/{path}?ref={branch}",
    )
    payload = {
        "message": message,
        "content": encoded,
        "branch": branch,
    }
    if existing and isinstance(existing, dict) and "sha" in existing:
        payload["sha"] = existing["sha"]

    return await _gh_put(
        client, f"/repos/{owner}/{repo}/contents/{path}", payload,
    )


async def _open_pr(
    client: httpx.AsyncClient,
    owner: str,
    repo: str,
    head: str,
    base: str,
    title: str,
    body: str,
) -> Dict:
    return await _gh_post(
        client,
        f"/repos/{owner}/{repo}/pulls",
        {"title": title, "head": head, "base": base, "body": body, "draft": False},
    )


# --- Main entry point ---------------------------------------------------------

async def create_bug_fix_pr(
    state: Dict[str, Any],
    owner: Optional[str] = None,
    repo: Optional[str] = None,
    target_file: Optional[str] = None,
    base_branch: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create a pull request that contains the proposed fix + regression test.

    Args:
        state: Final agent pipeline state (has fix_code_snippet, generated_test, etc.)
        owner: GitHub owner (falls back to settings.GITHUB_DEFAULT_OWNER)
        repo:  GitHub repo  (falls back to settings.GITHUB_DEFAULT_REPO)
        target_file: Path inside repo to apply the fix to (defaults to state.affected_files[0])
        base_branch: Base branch (defaults to repo's default branch)

    Returns:
        dict with status, pr_url, pr_number, branch, and optionally dry_run payload.
    """
    parsed_logs = state.get("parsed_logs", {})
    error_type = parsed_logs.get("error_type", "Unknown")
    fix_code = state.get("fix_code_snippet", "")
    generated_test = state.get("generated_test", "")
    affected_files = state.get("affected_files", [])

    owner = owner or settings.GITHUB_DEFAULT_OWNER
    repo = repo or settings.GITHUB_DEFAULT_REPO

    target_file = target_file or (affected_files[0] if affected_files else "src/fix.py")
    test_file = "tests/test_bug2pr_regression.py"

    title = _build_pr_title(error_type, affected_files)
    body = _build_pr_body(state)
    branch_name = f"bug2pr/{_slug(error_type, 25)}-{int(time.time())}"

    # --- Dry-run mode: no token or missing owner/repo -------------------------
    if not settings.GITHUB_TOKEN or not owner or not repo:
        logger.info("[GitHubPR] Dry-run mode (no token or owner/repo set)")
        return {
            "status": "dry_run",
            "reason": "GITHUB_TOKEN or owner/repo not configured",
            "preview": {
                "title": title,
                "body": body,
                "branch": branch_name,
                "target_file": target_file,
                "test_file": test_file,
                "fix_diff": fix_code,
                "test_diff": generated_test,
            },
            "pr_url": None,
            "pr_number": None,
        }

    # --- Live mode: actually call GitHub --------------------------------------
    try:
        async with httpx.AsyncClient() as client:
            # 1. Resolve base branch + sha
            base, base_sha = await _get_default_branch_sha(
                client, owner, repo, base_branch or "main",
            )

            # 2. Create new branch
            await _create_branch(client, owner, repo, branch_name, base_sha)

            # 3. Commit fix file
            commit_msg = f"fix: address {error_type}\n\nGenerated by Bug2PR"
            if fix_code:
                await _put_file(
                    client, owner, repo, branch_name,
                    target_file, fix_code, commit_msg,
                )

            # 4. Commit regression test
            if generated_test:
                await _put_file(
                    client, owner, repo, branch_name,
                    test_file,
                    generated_test,
                    f"test: regression for {error_type}",
                )

            # 5. Open PR
            pr = await _open_pr(
                client, owner, repo, branch_name, base, title, body,
            )

            logger.info(
                f"[GitHubPR] PR #{pr['number']} opened: {pr['html_url']}"
            )

            return {
                "status": "opened",
                "pr_url": pr["html_url"],
                "pr_number": pr["number"],
                "branch": branch_name,
                "base_branch": base,
                "target_file": target_file,
                "test_file": test_file,
            }

    except httpx.HTTPStatusError as e:
        logger.error(f"[GitHubPR] GitHub API error: {e.response.status_code} {e.response.text[:200]}")
        return {
            "status": "error",
            "error": f"GitHub API {e.response.status_code}",
            "detail": e.response.text[:500],
            "preview": {
                "title": title,
                "body": body,
                "branch": branch_name,
            },
        }
    except Exception as e:
        logger.error(f"[GitHubPR] Unexpected error: {e}", exc_info=True)
        return {
            "status": "error",
            "error": str(e),
            "preview": {
                "title": title,
                "body": body,
                "branch": branch_name,
            },
        }
