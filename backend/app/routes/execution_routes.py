"""Code execution routes (sandboxed)."""

import logging
import os
import subprocess
import tempfile

from fastapi import APIRouter, HTTPException
from app import database as db
from app.schemas import ExecutionRequest, ExecutionResponse

router = APIRouter()
logger = logging.getLogger(__name__)

ALLOWED_COMMANDS = {"python", "python3", "node", "npm", "pip", "pytest", "black", "ruff"}
TIMEOUT_SECONDS = 30


@router.post("/projects/{project_id}/run")
async def execute_command(project_id: int, body: ExecutionRequest) -> ExecutionResponse:
    """
    Execute a whitelisted command in the project directory.
    Only safe commands are allowed.
    """
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Extract the base command and validate
    parts = body.command.strip().split()
    if not parts:
        raise HTTPException(status_code=400, detail="Empty command")

    base_cmd = parts[0].lower()
    if base_cmd not in ALLOWED_COMMANDS:
        raise HTTPException(
            status_code=403,
            detail=f"Command '{base_cmd}' is not allowed. Allowed: {sorted(ALLOWED_COMMANDS)}",
        )

    # Determine working directory
    working_dir = body.working_dir
    if working_dir:
        # Validate it's within project bounds
        repo_path = project.get("repo_path", "")
        if repo_path:
            full_wd = os.path.normpath(os.path.join(repo_path, working_dir))
            if not full_wd.startswith(os.path.normpath(repo_path)):
                raise HTTPException(status_code=400, detail="Invalid working directory")
            working_dir = full_wd
    else:
        working_dir = project.get("repo_path") or tempfile.gettempdir()

    try:
        result = subprocess.run(
            parts,
            cwd=working_dir,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
        return ExecutionResponse(
            stdout=result.stdout[:10000],
            stderr=result.stderr[:5000],
            return_code=result.returncode,
            success=result.returncode == 0,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=408, detail=f"Command timed out after {TIMEOUT_SECONDS}s")
    except Exception as e:
        logger.error(f"Execution error: {e}")
        raise HTTPException(status_code=500, detail=f"Execution failed: {str(e)}")
