"""Git service for cloning and managing repositories."""

import logging
import os
import re
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)


def validate_github_url(url: str) -> bool:
    """Validate that the URL looks like a GitHub/GitLab/Bitbucket URL."""
    pattern = re.compile(
        r'^https?://(github\.com|gitlab\.com|bitbucket\.org)/[\w.\-]+/[\w.\-]+(\.git)?/?$'
    )
    return bool(pattern.match(url))


def clone_repository(url: str, destination: str, branch: str = "main") -> str:
    """
    Clone a git repository to destination.

    Returns the path where the repo was cloned.
    Raises RuntimeError on failure.
    """
    try:
        import git as gitpython
    except ImportError:
        raise RuntimeError("GitPython is not installed. Run: pip install GitPython")

    if not validate_github_url(url):
        raise ValueError(f"Invalid repository URL: {url}")

    os.makedirs(destination, exist_ok=True)

    try:
        logger.info(f"Cloning {url} -> {destination} (branch: {branch})")
        repo = gitpython.Repo.clone_from(
            url,
            destination,
            branch=branch,
            depth=1,  # Shallow clone for speed
        )
        logger.info(f"Successfully cloned repository")
        return destination
    except gitpython.exc.GitCommandError as e:
        # Try without specific branch (use default)
        try:
            logger.warning(f"Branch '{branch}' not found, cloning default branch")
            repo = gitpython.Repo.clone_from(url, destination, depth=1)
            return destination
        except Exception as inner_e:
            raise RuntimeError(f"Failed to clone repository: {inner_e}")
    except Exception as e:
        raise RuntimeError(f"Git clone error: {e}")


def get_repo_info(repo_path: str) -> dict:
    """Get basic information about a repository."""
    try:
        import git as gitpython
        repo = gitpython.Repo(repo_path)
        try:
            branch = repo.active_branch.name
        except TypeError:
            branch = "detached HEAD"

        try:
            commit = repo.head.commit
            last_commit = {
                "hash": commit.hexsha[:8],
                "message": commit.message.strip(),
                "author": str(commit.author),
                "date": commit.committed_datetime.isoformat(),
            }
        except Exception:
            last_commit = None

        return {
            "branch": branch,
            "last_commit": last_commit,
            "is_dirty": repo.is_dirty(),
            "remotes": [r.url for r in repo.remotes],
        }
    except Exception as e:
        logger.error(f"Error getting repo info: {e}")
        return {"error": str(e)}


def get_changed_files(repo_path: str) -> list:
    """Get list of modified files in a repository."""
    try:
        import git as gitpython
        repo = gitpython.Repo(repo_path)
        changed = []
        for item in repo.index.diff(None):
            changed.append(item.a_path)
        for item in repo.untracked_files:
            changed.append(item)
        return changed
    except Exception as e:
        logger.error(f"Error getting changed files: {e}")
        return []
