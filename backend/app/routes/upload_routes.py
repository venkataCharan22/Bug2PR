"""File upload routes - ZIP and log file handling."""

import os
import logging
import shutil
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app import database as db
from app.config import settings
from app.utils.file_utils import extract_zip

router = APIRouter()
logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@router.post("/zip")
async def upload_zip(
    file: UploadFile = File(...),
    project_name: str = Form(...),
    description: Optional[str] = Form(None),
    project_id: Optional[int] = Form(None),   # If set, attach to existing project
):
    """
    Upload a ZIP archive containing a code repository.
    Creates a new project (or attaches to existing if project_id provided).
    """
    if not file.filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip files are accepted")

    # Use existing project or create new
    if project_id:
        project = db.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    else:
        project = db.create_project(project_name, description)
        project_id = project["id"]

    # Set up extraction path
    project_dir = os.path.join(settings.UPLOADS_DIR, f"project_{project_id}")
    os.makedirs(project_dir, exist_ok=True)

    zip_save_path = os.path.join(project_dir, "repo.zip")

    try:
        # Save ZIP with size limit check
        total_bytes = 0
        with open(zip_save_path, "wb") as f:
            while chunk := await file.read(65536):  # 64KB chunks
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    os.remove(zip_save_path)
                    raise HTTPException(
                        status_code=413,
                        detail=f"File too large. Max size: {settings.MAX_UPLOAD_SIZE_MB}MB",
                    )
                f.write(chunk)

        # Extract ZIP
        repo_path = os.path.join(project_dir, "repo")
        extract_zip(zip_save_path, repo_path)

        # Handle case where ZIP extracted to a single subdirectory
        contents = os.listdir(repo_path)
        if len(contents) == 1 and os.path.isdir(os.path.join(repo_path, contents[0])):
            repo_path = os.path.join(repo_path, contents[0])

        # Update project with repo path
        db.update_project(project_id, repo_path=repo_path, status="ready")

        # Clean up zip
        os.remove(zip_save_path)

        logger.info(f"Project {project_id} created from ZIP: {repo_path}")

        return {
            "project_id": project_id,
            "message": "Repository uploaded and extracted successfully",
            "repo_path": repo_path,
            "project": db.get_project(project_id),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error for project {project_id}: {e}")
        db.delete_project(project_id)
        if os.path.exists(project_dir):
            shutil.rmtree(project_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.post("/logs/{project_id}")
async def upload_logs(
    project_id: int,
    file: UploadFile = File(...),
):
    """Upload a log file to an existing project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    project_dir = os.path.join(settings.UPLOADS_DIR, f"project_{project_id}")
    os.makedirs(project_dir, exist_ok=True)

    logs_path = os.path.join(project_dir, "logs.txt")

    try:
        content = await file.read()
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Log file too large")

        with open(logs_path, "wb") as f:
            f.write(content)

        db.update_project(project_id, logs_path=logs_path)

        return {
            "project_id": project_id,
            "logs_path": logs_path,
            "message": "Logs uploaded successfully",
            "size_bytes": len(content),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Log upload error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to upload logs: {str(e)}")


@router.post("/logs-text/{project_id}")
async def upload_logs_text(
    project_id: int,
    logs_content: str = Form(...),
):
    """Upload log content as plain text."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    project_dir = os.path.join(settings.UPLOADS_DIR, f"project_{project_id}")
    os.makedirs(project_dir, exist_ok=True)

    logs_path = os.path.join(project_dir, "logs.txt")
    with open(logs_path, "w", encoding="utf-8") as f:
        f.write(logs_content)

    db.update_project(project_id, logs_path=logs_path)

    return {
        "project_id": project_id,
        "logs_path": logs_path,
        "message": "Logs saved successfully",
    }


@router.post("/parse-log-preview")
async def parse_log_preview(logs_content: str = Form(...)):
    """
    Instantly parse log text and return structured info (files, lines, error type).
    Used by the frontend to show a live preview while the user types/pastes logs.
    """
    from app.services.log_parser import parse_logs
    result = parse_logs(logs_content)
    return {
        "error_type": result["error_type"],
        "error_message": result["error_message"],
        "severity": result["severity"],
        "files": result["files"],
        "line_numbers": result["line_numbers"],
        "file_line_pairs": [
            {"file": f, "line": ln} for f, ln in result["file_line_pairs"]
        ],
    }
