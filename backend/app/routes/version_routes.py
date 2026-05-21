"""Version/checkpoint management routes."""

import logging
from fastapi import APIRouter, HTTPException
from app import database as db
from app.schemas import CheckpointCreate

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/projects/{project_id}/checkpoints")
async def list_checkpoints(project_id: int):
    """List all checkpoints for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    checkpoints = db.get_checkpoints(project_id)
    return {"project_id": project_id, "checkpoints": checkpoints, "total": len(checkpoints)}


@router.post("/projects/{project_id}/checkpoints")
async def create_checkpoint(project_id: int, body: CheckpointCreate):
    """Create a named checkpoint for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    checkpoint = db.create_checkpoint(project_id, body.name, body.description)
    return checkpoint


@router.get("/projects/{project_id}/modifications")
async def list_modifications(project_id: int):
    """List all file modifications for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    with db.get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM modifications WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
        modifications = [dict(r) for r in rows]

    return {"project_id": project_id, "modifications": modifications, "total": len(modifications)}
