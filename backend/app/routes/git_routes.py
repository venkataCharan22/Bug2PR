"""Git/GitHub repository import routes."""

import os
import logging
import shutil

from fastapi import APIRouter, HTTPException

from app import database as db
from app.schemas import GitHubCloneRequest
from app.services.git_service import clone_repository, get_repo_info
from app.utils.github_url import parse_github_url
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/clone")
async def clone_github_repo(body: GitHubCloneRequest):
    """Clone a GitHub repository and create a project."""
    # Derive project name from URL if not provided
    project_name = body.project_name
    if not project_name:
        repo_part = body.github_url.rstrip("/").split("/")[-1]
        project_name = repo_part.replace(".git", "") or "imported-project"

    # Derive owner/repo from URL so Bug2PR knows where to push PRs back
    parsed = parse_github_url(body.github_url)
    owner, repo = (parsed if parsed else (None, None))

    # Create project
    project = db.create_project(
        project_name,
        f"Imported from {body.github_url}",
        github_url=body.github_url,
        github_owner=owner,
        github_repo=repo,
    )
    project_id = project["id"]

    project_dir = os.path.join(settings.UPLOADS_DIR, f"project_{project_id}")
    repo_path = os.path.join(project_dir, "repo")

    try:
        db.update_project(project_id, status="cloning")

        clone_repository(
            url=body.github_url,
            destination=repo_path,
            branch=body.branch or "main",
        )

        db.update_project(project_id, repo_path=repo_path, status="ready")

        repo_info = get_repo_info(repo_path)

        logger.info(f"Cloned {body.github_url} for project {project_id}")

        return {
            "project_id": project_id,
            "message": "Repository cloned successfully",
            "repo_path": repo_path,
            "repo_info": repo_info,
            "project": db.get_project(project_id),
        }

    except (ValueError, RuntimeError) as e:
        db.update_project(project_id, status="error")
        # Clean up failed clone
        if os.path.exists(project_dir):
            shutil.rmtree(project_dir, ignore_errors=True)
        db.delete_project(project_id)
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as e:
        logger.error(f"Clone error for project {project_id}: {e}")
        db.delete_project(project_id)
        if os.path.exists(project_dir):
            shutil.rmtree(project_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Clone failed: {str(e)}")


@router.get("/info/{project_id}")
async def get_git_info(project_id: int):
    """Get git information for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path or not os.path.isdir(repo_path):
        raise HTTPException(status_code=400, detail="No repository found")

    info = get_repo_info(repo_path)
    return {"project_id": project_id, **info}
