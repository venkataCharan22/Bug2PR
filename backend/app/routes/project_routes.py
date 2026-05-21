"""Project management routes."""

import os
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app import database as db
from app.schemas import (
    ProjectCreate, ProjectUpdate, ProjectResponse,
    ProjectListResponse, FileTreeResponse,
    FileReadRequest, FileWriteRequest,
    ProjectGithubUpdate,
)
from app.utils.github_url import parse_github_url
from app.utils.file_utils import (
    build_file_tree, read_file_safe, write_file_safe,
    create_zip_archive, delete_directory,
)
from app.config import settings
from app.services.vector_store import delete_project_collection
from app.services.git_service import clone_repository
from pydantic import BaseModel

class AttachGitHubRequest(BaseModel):
    github_url: str
    branch: str = "main"

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
):
    """List all projects with optional search filter."""
    projects = db.get_all_projects()
    if search:
        search_lower = search.lower()
        projects = [
            p for p in projects
            if search_lower in p["name"].lower()
            or (p.get("description") and search_lower in p["description"].lower())
        ]
    return {"projects": projects[:limit], "total": len(projects)}


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: int):
    """Get a project by ID."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    return project


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(body: ProjectCreate):
    """Create an empty project."""
    project = db.create_project(body.name, body.description)
    return project


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: int, body: ProjectUpdate):
    """Update project metadata."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    updated = db.update_project(
        project_id,
        name=body.name,
        description=body.description,
    )
    return updated


@router.delete("/{project_id}")
async def delete_project(project_id: int):
    """Delete a project and all associated data."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Clean up files
    if project.get("repo_path") and os.path.exists(project["repo_path"]):
        delete_directory(project["repo_path"])

    # Clean up vector store
    delete_project_collection(project_id)

    db.delete_project(project_id)
    return {"message": f"Project {project_id} deleted"}


@router.get("/{project_id}/files", response_model=FileTreeResponse)
async def get_file_tree(project_id: int):
    """Get the file tree for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path or not os.path.isdir(repo_path):
        return {"tree": [], "project_id": project_id}

    tree = build_file_tree(repo_path, relative_to=repo_path)
    return {"tree": tree, "project_id": project_id}


@router.post("/{project_id}/read-file")
async def read_file(project_id: int, body: FileReadRequest):
    """Read a file from the project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path:
        raise HTTPException(status_code=400, detail="Project has no repository")

    # Security: prevent path traversal
    full_path = os.path.normpath(os.path.join(repo_path, body.file_path))
    if not full_path.startswith(os.path.normpath(repo_path)):
        raise HTTPException(status_code=400, detail="Invalid file path")

    content = read_file_safe(full_path)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found or unreadable")

    return {"file_path": body.file_path, "content": content}


@router.post("/{project_id}/write-file")
async def write_file(project_id: int, body: FileWriteRequest):
    """Write content to a file in the project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path:
        raise HTTPException(status_code=400, detail="Project has no repository")

    # Security: prevent path traversal
    full_path = os.path.normpath(os.path.join(repo_path, body.file_path))
    if not full_path.startswith(os.path.normpath(repo_path)):
        raise HTTPException(status_code=400, detail="Invalid file path")

    success = write_file_safe(full_path, body.content)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to write file")

    # Record modification
    original_content = ""
    db.save_modification(
        project_id=project_id,
        file_path=body.file_path,
        change_type="manual_edit",
        original=original_content,
        modified=body.content,
        description="Manual file edit via editor",
    )

    return {"message": "File saved", "file_path": body.file_path}


@router.get("/{project_id}/download")
async def download_project(project_id: int):
    """Download project as a ZIP archive."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path or not os.path.isdir(repo_path):
        raise HTTPException(status_code=400, detail="No repository to download")

    zip_path = os.path.join(settings.UPLOADS_DIR, f"project_{project_id}.zip")
    create_zip_archive(repo_path, zip_path)

    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{project['name'].replace(' ', '_')}.zip",
    )


@router.get("/{project_id}/risks")
async def get_project_risks(project_id: int):
    """Get risk analysis results for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    risks = db.get_risks(project_id)
    return {"project_id": project_id, "risks": risks, "total": len(risks)}


@router.post("/{project_id}/analyze-risks")
async def analyze_project_risks(project_id: int):
    """Run risk analysis on a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path or not os.path.isdir(repo_path):
        raise HTTPException(status_code=400, detail="No repository found for this project")

    from app.services.risk_analyzer import analyze_risks
    report = analyze_risks(project_id, repo_path)
    db.save_risks(project_id, report["risks"])

    return report


@router.get("/{project_id}/report")
async def get_analysis_report(project_id: int):
    """Get the latest analysis report for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    report = db.get_latest_report(project_id)
    if not report:
        raise HTTPException(status_code=404, detail="No analysis report found")

    return report


@router.get("/{project_id}/checkpoints")
async def get_checkpoints(project_id: int):
    """Get all checkpoints for a project."""
    checkpoints = db.get_checkpoints(project_id)
    return {"checkpoints": checkpoints, "total": len(checkpoints)}


@router.post("/{project_id}/checkpoints")
async def create_checkpoint(project_id: int, name: str, description: str = None):
    """Create a project checkpoint."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    checkpoint = db.create_checkpoint(project_id, name, description)
    return checkpoint


@router.patch("/{project_id}/github")
async def update_project_github(project_id: int, body: ProjectGithubUpdate):
    """
    Update a project's GitHub binding (owner/repo) used by Bug2PR for PRs.

    You can either pass a `github_url` (we'll parse owner/repo from it) or
    explicit `github_owner` + `github_repo`. Returns the updated project.
    """
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    payload = {}
    if body.github_url:
        payload["github_url"] = body.github_url
        parsed = parse_github_url(body.github_url)
        if parsed:
            payload["github_owner"], payload["github_repo"] = parsed
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Could not parse owner/repo from URL: {body.github_url}",
            )

    if body.github_owner:
        payload["github_owner"] = body.github_owner
    if body.github_repo:
        payload["github_repo"] = body.github_repo

    if not payload:
        raise HTTPException(
            status_code=400,
            detail="Provide github_url, or both github_owner and github_repo.",
        )

    updated = db.update_project(project_id, **payload)
    return {"status": "ok", "project": updated}


@router.post("/{project_id}/attach-zip")
async def attach_zip(project_id: int):
    """Attach a ZIP repository to an existing project.

    Use POST /upload/zip with project_id form-field to create+attach in one call.
    """
    raise HTTPException(
        status_code=400,
        detail="Use POST /upload/zip with `project_id` form field to attach to an existing project.",
    )


@router.post("/{project_id}/attach-github")
async def attach_github(project_id: int, body: AttachGitHubRequest):
    """Clone a GitHub repo and attach it to an existing project."""
    import shutil
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    project_dir = os.path.join(settings.UPLOADS_DIR, f"project_{project_id}")
    repo_path = os.path.join(project_dir, "repo")

    # Remove old repo if present
    if os.path.exists(repo_path):
        shutil.rmtree(repo_path, ignore_errors=True)

    try:
        db.update_project(project_id, status="cloning")
        clone_repository(url=body.github_url, destination=repo_path, branch=body.branch)
        db.update_project(project_id, repo_path=repo_path, status="ready")
        return {"message": "Repository attached", "repo_path": repo_path, "project": db.get_project(project_id)}
    except (ValueError, RuntimeError) as e:
        db.update_project(project_id, status="error")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.update_project(project_id, status="error")
        raise HTTPException(status_code=500, detail=f"Clone failed: {e}")
