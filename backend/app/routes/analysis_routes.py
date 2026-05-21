"""Analysis routes - trigger and retrieve debugging analysis."""

import asyncio
import logging
import os

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app import database as db
from app.schemas import AnalysisRequest, AnalysisReport
from app.graph.debug_graph import run_debug_pipeline
from app.services.code_analyzer import analyze_repository
from app.routes.agent_stream_routes import manager

router = APIRouter()
logger = logging.getLogger(__name__)


async def _broadcast_progress(project_id: int, agent_name: str, status: str, progress: int):
    """Send WebSocket progress update."""
    from datetime import datetime
    await manager.broadcast(project_id, {
        "type": "agent_update",
        "agent_name": agent_name,
        "status": status,
        "progress": progress,
        "timestamp": datetime.utcnow().isoformat(),
    })


@router.post("/projects/{project_id}/run")
async def run_analysis(project_id: int, body: AnalysisRequest):
    """
    Run full multi-agent debugging analysis on a project.
    """
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path", "")
    logs_path = project.get("logs_path", "")

    # Read logs from file or request body
    logs_content = body.logs_content or ""
    if not logs_content and logs_path and os.path.exists(logs_path):
        with open(logs_path, "r", encoding="utf-8", errors="replace") as f:
            logs_content = f.read()

    if not logs_content and not repo_path:
        raise HTTPException(
            status_code=400,
            detail="Provide logs content or upload logs file, and optionally a repository",
        )

    db.update_project(project_id, status="analyzing")

    # Callback for real-time WebSocket updates
    def update_callback(agent_name: str, status: str, progress: int):
        asyncio.create_task(
            _broadcast_progress(project_id, agent_name, status, progress)
        )

    try:
        final_state = await run_debug_pipeline(
            project_id=project_id,
            project_path=repo_path or "",
            logs=logs_content,
            additional_context=body.additional_context or "",
            update_callback=update_callback,
        )

        report = final_state.get("report", {})

        # Persist report
        report_id = db.save_analysis_report(project_id, report)
        db.update_project(project_id, status="analyzed")

        # Broadcast completion
        await manager.broadcast(project_id, {
            "type": "analysis_complete",
            "report": report,
            "progress": 100,
        })

        return {
            "project_id": project_id,
            "report_id": report_id,
            "status": "complete",
            "report": report,
        }

    except Exception as e:
        logger.error(f"Analysis failed for project {project_id}: {e}", exc_info=True)
        db.update_project(project_id, status="error")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@router.get("/projects/{project_id}/report")
async def get_report(project_id: int):
    """Get the latest analysis report for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    report = db.get_latest_report(project_id)
    if not report:
        raise HTTPException(status_code=404, detail="No analysis report found")

    return report


@router.post("/projects/{project_id}/code-scan")
async def scan_code(project_id: int):
    """Run static code analysis on a project's repository."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path or not os.path.isdir(repo_path):
        raise HTTPException(status_code=400, detail="No repository found")

    result = analyze_repository(repo_path)
    return {"project_id": project_id, **result}


@router.post("/projects/{project_id}/analyze-risks")
async def analyze_risks_endpoint(project_id: int):
    """Analyze security and quality risks in the project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path or not os.path.isdir(repo_path):
        raise HTTPException(status_code=400, detail="No repository found")

    try:
        # Run risk analysis
        from app.services.risk_analyzer import analyze_risks
        report = analyze_risks(project_id, repo_path)
        
        # Save risks to database
        risks_list = report.get("risks", [])
        db.save_risks(project_id, risks_list)
        
        return report
    except Exception as e:
        logger.error(f"Risk analysis failed for project {project_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Risk analysis failed: {str(e)}")


@router.get("/projects/{project_id}/risks")
async def get_risks(project_id: int):
    """Get all risks for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    risks = db.get_risks(project_id)
    return {
        "project_id": project_id,
        "total_risks": len(risks),
        "risks": risks
    }
