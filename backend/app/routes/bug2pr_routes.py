"""Bug2PR Orchestrator Routes - the autonomous bug-to-PR pipeline.

These endpoints power the headline Bug2PR feature: a single call that
takes an error log and walks it all the way to an open pull request.

Endpoints:
  POST /bug2pr/run           — Run the full autonomous pipeline
  POST /bug2pr/sentry        — Sentry webhook receiver
  GET  /bug2pr/agents        — Static metadata for the War Room UI
  POST /bug2pr/inject-bug    — Stage a demo bug for the killer-demo scene
  GET  /bug2pr/mttr/stats    — Aggregate MTTR stats for the dashboard
"""

import asyncio
import hashlib
import hmac
import json
import logging
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, HTTPException, Request

from app import database as db
from app.config import settings
from app.graph.debug_graph import run_debug_pipeline
from app.routes.agent_stream_routes import manager
from app.services.github_pr_service import create_bug_fix_pr
from app.services.sandbox_runner import run_test
from app.services.slack_notifier import notify_bug2pr_complete

router = APIRouter()
logger = logging.getLogger(__name__)


# --- In-memory MTTR tracking (resets on restart) ------------------------------

_run_history: List[Dict[str, Any]] = []
MAX_HISTORY = 100


def _record_run(
    state: Dict[str, Any],
    pr_result: Dict[str, Any],
    elapsed: float,
    project_id: Optional[int] = None,
    project_name: Optional[str] = None,
    target_repo: Optional[str] = None,
):
    parsed_logs = state.get("parsed_logs", {})
    entry = {
        "timestamp": time.time(),
        "project_id": project_id,
        "project_name": project_name,
        "target_repo": target_repo,  # "owner/repo" string for display
        "error_type": parsed_logs.get("error_type", "Unknown"),
        "error_message": parsed_logs.get("error_message", "")[:200],
        "elapsed_seconds": round(elapsed, 2),
        "confidence_score": state.get("confidence_score", 0),
        "audit_verdict": state.get("security_audit", {}).get("verdict", "PASS"),
        "pr_status": pr_result.get("status"),
        "pr_url": pr_result.get("pr_url"),
        "pr_number": pr_result.get("pr_number"),
    }
    _run_history.insert(0, entry)
    if len(_run_history) > MAX_HISTORY:
        _run_history.pop()


# --- War Room agent metadata --------------------------------------------------

AGENT_PERSONAS = [
    {
        "id": "log_analyst",
        "display_name": "Log Analyst",
        "role": "Parses raw logs and isolates the error signal",
        "avatar": "🔍",
        "color": "#3B82F6",
        "order": 1,
        "progress_at": 15,
    },
    {
        "id": "code_reader",
        "display_name": "Code Reader",
        "role": "Locates the offending files and line numbers",
        "avatar": "📂",
        "color": "#8B5CF6",
        "order": 2,
        "progress_at": 30,
    },
    {
        "id": "code_retrieval",
        "display_name": "Code Retrieval",
        "role": "Semantic search over the repo for context",
        "avatar": "🧭",
        "color": "#06B6D4",
        "order": 3,
        "progress_at": 50,
    },
    {
        "id": "root_cause_analyst",
        "display_name": "Root Cause Analyst",
        "role": "Reasons about WHY the bug happened",
        "avatar": "🧠",
        "color": "#F59E0B",
        "order": 4,
        "progress_at": 70,
    },
    {
        "id": "fix_engineer",
        "display_name": "Fix Engineer",
        "role": "Writes the patch",
        "avatar": "🔧",
        "color": "#10B981",
        "order": 5,
        "progress_at": 85,
    },
    {
        "id": "test_writer",
        "display_name": "Test Writer",
        "role": "Generates a regression test for the fix",
        "avatar": "🧪",
        "color": "#EC4899",
        "order": 6,
        "progress_at": 90,
    },
    {
        "id": "security_auditor",
        "display_name": "Security Auditor",
        "role": "Audits the patch for new vulnerabilities",
        "avatar": "🛡️",
        "color": "#EF4444",
        "order": 7,
        "progress_at": 95,
    },
    {
        "id": "reporter",
        "display_name": "Reporter",
        "role": "Compiles findings, opens the PR, pings Slack",
        "avatar": "📤",
        "color": "#6366F1",
        "order": 8,
        "progress_at": 100,
    },
]


@router.get("/agents")
async def list_agents():
    """Return the agent personas for the War Room UI."""
    return {"agents": AGENT_PERSONAS, "count": len(AGENT_PERSONAS)}


# --- Demo bug catalogue -------------------------------------------------------

DEMO_BUGS: Dict[str, Dict[str, Any]] = {
    "null_user": {
        "name": "NoneType in user lookup",
        "error_type": "AttributeError",
        "logs": (
            "Traceback (most recent call last):\n"
            "  File \"app/users.py\", line 47, in get_username\n"
            "    return user.username.lower()\n"
            "AttributeError: 'NoneType' object has no attribute 'username'\n"
        ),
        "explanation": "The user lookup returns None when the ID is missing, then we touch .username.",
    },
    "div_zero": {
        "name": "Division by zero in pricing",
        "error_type": "ZeroDivisionError",
        "logs": (
            "Traceback (most recent call last):\n"
            "  File \"app/pricing.py\", line 23, in average_price\n"
            "    return total / count\n"
            "ZeroDivisionError: division by zero\n"
        ),
        "explanation": "When the cart is empty, count is zero, but we still try to divide.",
    },
    "missing_key": {
        "name": "Missing dict key in checkout",
        "error_type": "KeyError",
        "logs": (
            "Traceback (most recent call last):\n"
            "  File \"app/checkout.py\", line 89, in apply_coupon\n"
            "    discount = order[\"coupon\"][\"amount\"]\n"
            "KeyError: 'coupon'\n"
        ),
        "explanation": "Order has no 'coupon' field if the customer didn't enter one.",
    },
    "index_error": {
        "name": "Index out of range",
        "error_type": "IndexError",
        "logs": (
            "Traceback (most recent call last):\n"
            "  File \"app/orders.py\", line 112, in latest_item\n"
            "    return items[0]\n"
            "IndexError: list index out of range\n"
        ),
        "explanation": "An empty `items` list is indexed unconditionally.",
    },
}


@router.get("/inject-bug")
async def list_demo_bugs():
    """List all pre-staged demo bugs."""
    return {"demo_bugs": [{"key": k, **v} for k, v in DEMO_BUGS.items()]}


@router.post("/inject-bug")
async def inject_demo_bug(payload: Dict[str, Any] = Body(...)):
    """Trigger one of the demo bugs by key (for the killer-demo scene)."""
    key = payload.get("key")
    if not key or key not in DEMO_BUGS:
        raise HTTPException(status_code=400, detail=f"Unknown demo bug: {key}")
    return {
        "status": "bug_injected",
        "key": key,
        "logs": DEMO_BUGS[key]["logs"],
        "error_type": DEMO_BUGS[key]["error_type"],
        "explanation": DEMO_BUGS[key]["explanation"],
    }


# --- Main Bug2PR pipeline -----------------------------------------------------

# Mapping of human agent names -> persona ids used by the frontend
_AGENT_NAME_TO_ID = {p["display_name"]: p["id"] for p in AGENT_PERSONAS}


def _make_broadcaster(project_id: Optional[int]):
    """Build a sync callback for LangGraph that schedules async broadcasts.

    The pipeline runs in an executor thread, so we capture the FastAPI
    event loop here and use `run_coroutine_threadsafe` from the worker
    thread to push WebSocket messages back to connected clients.
    """
    if project_id is None:
        return None

    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        return None

    def _callback(agent_name: str, status: str, progress: int):
        agent_id = _AGENT_NAME_TO_ID.get(agent_name)
        msg = {
            "type": "agent_update",
            "agent_id": agent_id,
            "agent_name": agent_name,
            "status": status,
            "progress": progress,
            "timestamp": time.time(),
        }
        try:
            asyncio.run_coroutine_threadsafe(
                manager.broadcast(project_id, msg), loop,
            )
        except Exception as e:
            logger.debug(f"Broadcast skipped: {e}")

    return _callback


@router.post("/run")
async def run_bug2pr(payload: Dict[str, Any] = Body(...)):
    """
    Run the full autonomous Bug2PR pipeline.

    Request body:
        {
            "logs": str,                # required: raw error/log
            "project_id": int,          # optional: for WebSocket broadcasting
            "project_path": str,        # optional: repo on disk
            "additional_context": str,  # optional
            "github_owner": str,        # optional: override default
            "github_repo": str,         # optional: override default
            "run_test": bool,           # default true: actually exec the test
            "open_pr": bool,            # default true: try to open PR
            "notify_slack": bool        # default true: ping Slack on complete
        }

    Returns the full pipeline state, PR info, test execution result,
    and a single elapsed-seconds metric for the MTTR timer.
    """
    logs = payload.get("logs")
    if not logs:
        raise HTTPException(status_code=400, detail="`logs` is required")

    project_id = payload.get("project_id")
    project_path = payload.get("project_path", "")
    additional_context = payload.get("additional_context", "")
    # demo_key activates the matching pre-baked fixture so the sandbox test
    # actually passes — used by the War Room's "Inject demo bug" buttons.
    demo_key = payload.get("demo_key")

    do_run_test = payload.get("run_test", True)
    do_open_pr = payload.get("open_pr", True)
    do_notify = payload.get("notify_slack", True)

    start = time.time()

    # 1. Run the 8-agent pipeline
    callback = _make_broadcaster(project_id)
    try:
        final_state = await run_debug_pipeline(
            project_id=project_id or 0,
            project_path=project_path,
            logs=logs,
            additional_context=additional_context,
            update_callback=callback,
        )
    except Exception as e:
        logger.error(f"[Bug2PR] Pipeline failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Pipeline error: {e}")

    # 2. Optionally run the generated test (or demo fixture) in the sandbox
    test_result = None
    if do_run_test:
        try:
            test_result = run_test(
                test_code=final_state.get("generated_test", ""),
                framework=final_state.get("test_framework", "pytest"),
                fix_code=final_state.get("fix_code_snippet"),
                target_module="module_under_test",
                execute=True,
                timeout=15,
                demo_key=demo_key,
            )
        except Exception as e:
            logger.warning(f"[Bug2PR] Sandbox failed: {e}")
            test_result = {"executed": False, "error": str(e)}

    final_state["test_result"] = test_result

    # Stamp elapsed time BEFORE the PR is opened so the PR body
    # shows the real "error → PR" timer instead of "—".
    final_state["elapsed_seconds"] = round(time.time() - start, 2)

    # Resolve which GitHub repo this PR should land in.
    # Priority: explicit override in payload > project's saved repo > .env defaults
    target_owner = payload.get("github_owner")
    target_repo = payload.get("github_repo")
    if (not target_owner or not target_repo) and project_id:
        try:
            proj = db.get_project(project_id)
            if proj:
                target_owner = target_owner or proj.get("github_owner")
                target_repo = target_repo or proj.get("github_repo")
        except Exception as e:
            logger.debug(f"[Bug2PR] Could not resolve project {project_id}: {e}")

    # 3. Optionally open a PR
    pr_result: Dict[str, Any] = {"status": "skipped"}
    if do_open_pr:
        try:
            pr_result = await create_bug_fix_pr(
                state=final_state,
                owner=target_owner,
                repo=target_repo,
            )
        except Exception as e:
            logger.error(f"[Bug2PR] PR creation failed: {e}")
            pr_result = {"status": "error", "error": str(e)}

    # Re-stamp with the *final* elapsed (now including PR creation time)
    elapsed = round(time.time() - start, 2)
    final_state["elapsed_seconds"] = elapsed

    # 4. Slack notification (best-effort)
    notified = False
    if do_notify:
        try:
            notified = await notify_bug2pr_complete(final_state, pr_result)
        except Exception as e:
            logger.warning(f"[Bug2PR] Slack notify failed: {e}")

    # 5. Track in MTTR history (per-project for filtering)
    project_name = None
    if project_id:
        try:
            p = db.get_project(project_id)
            if p:
                project_name = p.get("name")
        except Exception:
            pass
    target_repo_label = (
        f"{target_owner}/{target_repo}"
        if target_owner and target_repo else None
    )
    _record_run(
        final_state, pr_result, elapsed,
        project_id=project_id,
        project_name=project_name,
        target_repo=target_repo_label,
    )

    # 6. Broadcast completion
    if project_id is not None:
        await manager.broadcast(project_id, {
            "type": "bug2pr_complete",
            "elapsed_seconds": elapsed,
            "pr": pr_result,
            "audit": final_state.get("security_audit"),
            "report": final_state.get("report"),
        })

    return {
        "status": "ok",
        "elapsed_seconds": elapsed,
        "pipeline": {
            "parsed_logs": final_state.get("parsed_logs"),
            "affected_files": final_state.get("affected_files"),
            "root_cause": final_state.get("root_cause"),
            "confidence_score": final_state.get("confidence_score"),
            "analysis_method": final_state.get("analysis_method"),
            "fix_code_snippet": final_state.get("fix_code_snippet"),
            "fix_explanation": final_state.get("fix_explanation"),
            "generated_test": final_state.get("generated_test"),
            "test_name": final_state.get("test_name"),
            "test_framework": final_state.get("test_framework"),
            "test_method": final_state.get("test_method"),
        },
        "security_audit": final_state.get("security_audit"),
        "test_result": test_result,
        "pull_request": pr_result,
        "slack_notified": notified,
        "report": final_state.get("report"),
    }


# --- "Fix this risk" — one-click bug fix from a Risk Report finding ----------

@router.post("/fix-risk")
async def fix_risk(payload: Dict[str, Any] = Body(...)):
    """
    Take a single risk-shaped finding (typically from the Risk Report
    sidebar in the Code Editor) and run the full Bug2PR pipeline against it.

    The frontend doesn't need to construct a stack trace itself — we
    synthesise one from the risk's file/line/description so the agents
    have something to bite on.

    Request body:
        {
          "project_id": 1,
          "risk": {
            "file_path":   "app/users.py",
            "line_number": 47,
            "description": "user_endpoint doesn't handle missing user",
            "recommendation": "Add error handling…",
            "risk_level":  "CRITICAL",
            "risk_type":   "AI_INSIGHT"
          },
          "open_pr":     true,
          "notify_slack": true
        }
    """
    risk = payload.get("risk") or {}
    project_id = payload.get("project_id")
    if not risk.get("description"):
        raise HTTPException(status_code=400, detail="`risk.description` is required")

    file_path = risk.get("file_path") or "unknown.py"
    line = risk.get("line_number") or 1
    description = risk.get("description", "")
    recommendation = risk.get("recommendation", "")
    level = (risk.get("risk_level") or "MEDIUM").upper()

    # Guess at an exception class from the description so the LogParser
    # / RootCause agents have a hint. Falls back to a generic label.
    error_keywords = {
        "AttributeError": ["AttributeError", "None", "attribute"],
        "KeyError": ["KeyError", "missing key", "dict key"],
        "IndexError": ["IndexError", "out of range", "index"],
        "ZeroDivisionError": ["ZeroDivisionError", "division by zero"],
        "TypeError": ["TypeError"],
        "ValueError": ["ValueError"],
    }
    guessed = "RuntimeError"
    desc_lower = description.lower()
    for cls, keys in error_keywords.items():
        if any(k.lower() in desc_lower for k in keys):
            guessed = cls
            break

    synthetic_log = (
        f"Risk Report finding ({level}) — {description}\n"
        f"Traceback (most recent call last):\n"
        f'  File "{file_path}", line {line}, in <flagged_function>\n'
        f"    # see surrounding code\n"
        f"{guessed}: {description[:160]}"
    )

    # Reuse the main /run handler so behaviour is identical to a regular
    # Bug2PR pipeline run. project_id drives the GitHub repo resolution.
    return await run_bug2pr({
        "logs": synthetic_log,
        "project_id": project_id,
        "additional_context": f"User-requested fix for risk: {description}\n"
                              f"Recommended approach: {recommendation}",
        "run_test": payload.get("run_test", True),
        "open_pr": payload.get("open_pr", True),
        "notify_slack": payload.get("notify_slack", True),
    })


# --- Sentry webhook receiver --------------------------------------------------

def _verify_sentry_signature(body: bytes, signature: str) -> bool:
    """Verify Sentry HMAC signature when SENTRY_WEBHOOK_SECRET is set."""
    if not settings.SENTRY_WEBHOOK_SECRET:
        return True  # accept all when no secret configured (dev mode)
    expected = hmac.new(
        settings.SENTRY_WEBHOOK_SECRET.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def _extract_sentry_logs(payload: Dict[str, Any]) -> str:
    """Turn a Sentry event payload into a synthetic log we can feed the pipeline."""
    event = payload.get("event", payload)
    title = event.get("title") or payload.get("message", "Unknown error")
    exc = (event.get("exception") or {}).get("values") or []
    frames_text = ""
    if exc and isinstance(exc, list):
        first = exc[0]
        exc_type = first.get("type", "Error")
        exc_value = first.get("value", "")
        stacktrace = first.get("stacktrace") or {}
        frames = stacktrace.get("frames") or []
        frame_lines = []
        for f in frames[-6:]:
            file = f.get("filename", "?")
            line = f.get("lineno", "?")
            func = f.get("function", "?")
            frame_lines.append(f'  File "{file}", line {line}, in {func}')
        frames_text = "\n".join(frame_lines)
        return f"{title}\nTraceback (most recent call last):\n{frames_text}\n{exc_type}: {exc_value}"
    return title


@router.post("/sentry")
async def sentry_webhook(request: Request):
    """
    Receive a Sentry error event and trigger Bug2PR.

    Configure in Sentry: Settings → Integrations → Webhooks → Add URL:
        http://your-host:8001/bug2pr/sentry
    """
    raw = await request.body()
    sig = request.headers.get("sentry-hook-signature", "")
    if not _verify_sentry_signature(raw, sig):
        raise HTTPException(status_code=401, detail="Invalid Sentry signature")

    try:
        payload = json.loads(raw.decode() or "{}")
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    synthetic_logs = _extract_sentry_logs(payload)
    logger.info(f"[Sentry] Received event — running Bug2PR")

    # Fire-and-forget the pipeline; respond quickly to Sentry
    asyncio.create_task(
        run_bug2pr({"logs": synthetic_logs, "open_pr": True, "notify_slack": True})
    )

    return {"status": "accepted", "message": "Bug2PR pipeline started"}


# --- MTTR stats for dashboard -------------------------------------------------

@router.get("/mttr/stats")
async def mttr_stats(project_id: Optional[int] = None):
    """Aggregate Bug2PR run stats. Optional `?project_id=N` filter."""
    history = _run_history
    if project_id is not None:
        history = [r for r in history if r.get("project_id") == project_id]

    if not history:
        return {
            "total_runs": 0,
            "avg_seconds": 0,
            "fastest_seconds": 0,
            "slowest_seconds": 0,
            "manual_mttr_hours": 5.0,
            "speedup_percent": 0,
            "recent": [],
            "filtered_by_project": project_id,
        }

    elapsed = [r["elapsed_seconds"] for r in history]
    avg = sum(elapsed) / len(elapsed)
    manual_seconds = 5 * 3600  # 5 hour baseline
    speedup = round((1 - (avg / manual_seconds)) * 100, 2) if avg > 0 else 0

    return {
        "total_runs": len(history),
        "avg_seconds": round(avg, 2),
        "fastest_seconds": min(elapsed),
        "slowest_seconds": max(elapsed),
        "manual_mttr_hours": 5.0,
        "speedup_percent": speedup,
        "recent": history[:10],
        "filtered_by_project": project_id,
    }
