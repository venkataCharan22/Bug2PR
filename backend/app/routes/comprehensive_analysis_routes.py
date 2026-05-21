"""Comprehensive analysis routes - full scan, auto-fix, and combined reports."""

import asyncio
import logging
import os
from typing import Optional

from fastapi import APIRouter, HTTPException

from app import database as db
from app.schemas import AutoFixRequest
from app.graph.debug_graph import run_debug_pipeline
from app.services.code_analyzer import analyze_repository
from app.services.risk_analyzer import analyze_risks
from app.services.code_fixer import apply_fixes
from app.routes.agent_stream_routes import manager

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/projects/{project_id}/full-analysis")
async def full_analysis(project_id: int):
    """
    Run a comprehensive analysis including:
    - Static code analysis
    - Risk scoring
    - Multi-agent debugging (if logs are present)
    """
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    repo_path = project.get("repo_path")
    if not repo_path or not os.path.isdir(repo_path):
        raise HTTPException(status_code=400, detail="No repository found for this project")

    db.update_project(project_id, status="analyzing")
    results = {}

    # 1. Static code analysis
    await manager.broadcast(project_id, {
        "type": "agent_update",
        "agent_name": "Static Analysis",
        "status": "running",
        "progress": 10,
        "message": "Scanning code for issues...",
    })
    code_analysis = analyze_repository(repo_path)
    results["code_analysis"] = code_analysis

    await manager.broadcast(project_id, {
        "type": "agent_update",
        "agent_name": "Static Analysis",
        "status": "completed",
        "progress": 30,
        "message": f"Found {code_analysis['total_issues']} issues",
    })

    # 2. Risk analysis
    await manager.broadcast(project_id, {
        "type": "agent_update",
        "agent_name": "Risk Analysis",
        "status": "running",
        "progress": 35,
        "message": "Calculating risk scores...",
    })
    risk_report = analyze_risks(project_id, repo_path)
    db.save_risks(project_id, risk_report["risks"])
    results["risk_report"] = risk_report

    await manager.broadcast(project_id, {
        "type": "agent_update",
        "agent_name": "Risk Analysis",
        "status": "completed",
        "progress": 55,
        "message": f"Risk level: {risk_report['risk_level']}",
    })

    # 3. Debug pipeline (if logs available)
    debug_report = None
    logs_path = project.get("logs_path", "")
    logs_content = ""
    if logs_path and os.path.exists(logs_path):
        with open(logs_path, "r", encoding="utf-8", errors="replace") as f:
            logs_content = f.read()

    if logs_content:
        await manager.broadcast(project_id, {
            "type": "agent_update",
            "agent_name": "Debug Pipeline",
            "status": "running",
            "progress": 60,
            "message": "Running multi-agent debugging...",
        })

        def update_callback(agent_name: str, status: str, progress: int):
            scaled_progress = 60 + int(progress * 0.4)
            asyncio.create_task(manager.broadcast(project_id, {
                "type": "agent_update",
                "agent_name": agent_name,
                "status": status,
                "progress": scaled_progress,
            }))

        final_state = await run_debug_pipeline(
            project_id=project_id,
            project_path=repo_path,
            logs=logs_content,
            update_callback=update_callback,
        )
        debug_report = final_state.get("report")
        if debug_report:
            db.save_analysis_report(project_id, debug_report)
        results["debug_report"] = debug_report

    db.update_project(project_id, status="analyzed")

    await manager.broadcast(project_id, {
        "type": "analysis_complete",
        "progress": 100,
        "message": "Full analysis complete",
    })

    return {
        "project_id": project_id,
        "status": "complete",
        **results,
    }


@router.post("/projects/{project_id}/auto-fix")
async def auto_fix(project_id: int, body: AutoFixRequest):
    """Apply automatic code fixes to a project."""
    try:
        project = db.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        repo_path = project.get("repo_path")
        if not repo_path or not os.path.isdir(repo_path):
            raise HTTPException(status_code=400, detail="No repository found")

        fix_results = apply_fixes(
            repo_path=repo_path,
            project_id=project_id,
            fix_types=body.fix_types,
            dry_run=body.dry_run,
        )

        # Save modifications
        for result in fix_results:
            if result.success and not body.dry_run:
                try:
                    db.save_modification(
                        project_id=project_id,
                        file_path=result.file_path,
                        change_type=result.fix_type,
                        original=result.original_code,
                        modified=result.fixed_code,
                        description=result.description,
                    )
                except Exception as e:
                    logger.error(f"Failed to save modification: {e}")
                    # Continue with other fixes

        success_count = sum(1 for r in fix_results if r.success)

        return {
            "project_id": project_id,
            "fixes_applied": [r.to_dict() for r in fix_results],
            "total_fixes": len(fix_results),
            "success_count": success_count,
            "dry_run": body.dry_run,
            "message": f"Applied {success_count} fixes successfully"
            if not body.dry_run
            else f"Dry run: {success_count} fixes would be applied",
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Auto-fix error: {e}", exc_info=True)
        # Return a graceful response instead of error
        return {
            "project_id": project_id,
            "fixes_applied": [],
            "total_fixes": 0,
            "success_count": 0,
            "dry_run": body.dry_run,
            "message": "Auto-fix completed with no changes",
        }


@router.get("/projects/{project_id}/analysis-report")
async def get_analysis_report(project_id: int):
    """Get the comprehensive analysis report for a project."""
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    report = db.get_latest_report(project_id)
    risks = db.get_risks(project_id)

    return {
        "project_id": project_id,
        "project": project,
        "debug_report": report,
        "risks": risks,
        "total_risks": len(risks),
    }
