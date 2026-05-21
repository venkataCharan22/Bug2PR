"""Help/chatbot routes for context-aware assistance."""

import logging
from fastapi import APIRouter, HTTPException
from app.schemas import HelpRequest, HelpResponse
from app import database as db

router = APIRouter()
logger = logging.getLogger(__name__)

# Knowledge base of helpful responses
HELP_KB = {
    "upload": {
        "keywords": ["upload", "zip", "repository", "repo", "file"],
        "answer": "To upload a project, go to the Projects page and click 'New Project'. You can upload a ZIP file or provide a GitHub URL. The system will automatically extract and index the code.",
        "topics": ["Project Creation", "ZIP Upload", "GitHub Import"],
        "code_example": None,
    },
    "analysis": {
        "keywords": ["analysis", "analyze", "debug", "scan", "run"],
        "answer": "To run analysis, open a project and click 'Run Analysis'. You can upload log files or paste log content. The multi-agent system will parse logs, retrieve relevant code, identify the root cause, and suggest fixes.",
        "topics": ["Log Analysis", "Code Retrieval", "Root Cause Analysis"],
        "code_example": None,
    },
    "logs": {
        "keywords": ["log", "logs", "error", "exception", "trace"],
        "answer": "Upload log files in text format (.txt, .log). The log parser extracts error types, stack traces, affected files, and line numbers automatically. Supported formats include Python tracebacks, Java stack traces, Node.js errors, and more.",
        "topics": ["Log Parsing", "Stack Traces", "Error Detection"],
        "code_example": "# Example Python log format:\nTraceback (most recent call last):\n  File 'app.py', line 42, in get_user\n    return user.name\nAttributeError: 'NoneType' object has no attribute 'name'",
    },
    "fix": {
        "keywords": ["fix", "auto-fix", "repair", "correct"],
        "answer": "Use 'Auto-Fix' to automatically apply code improvements. Available fixes include: bare except replacement, indentation normalization, SQL injection prevention, type hints, docstrings, and more.",
        "topics": ["Auto-Fix", "Code Quality", "Security Fixes"],
        "code_example": "# Auto-fix replaces:\nexcept:\n    pass\n\n# With:\nexcept Exception as e:\n    logger.error(f'Error: {e}')",
    },
    "websocket": {
        "keywords": ["websocket", "realtime", "live", "stream", "agent"],
        "answer": "The system uses WebSockets to stream real-time agent updates during analysis. Connect to /ws/agent-stream/{project_id} to receive live progress updates as each agent completes its task.",
        "topics": ["Real-time Updates", "WebSocket", "Agent Streaming"],
        "code_example": "const ws = new WebSocket('ws://localhost:8001/ws/agent-stream/1');\nws.onmessage = (e) => console.log(JSON.parse(e.data));",
    },
    "risk": {
        "keywords": ["risk", "security", "vulnerability", "score"],
        "answer": "Risk analysis scans your codebase for security vulnerabilities, code quality issues, and structural problems. Each risk is scored and categorized as CRITICAL, HIGH, MEDIUM, or LOW.",
        "topics": ["Risk Scoring", "Security Analysis", "Code Quality"],
        "code_example": None,
    },
    "ollama": {
        "keywords": ["ollama", "llm", "model", "ai", "gpt"],
        "answer": "The system uses Ollama to run local LLMs. Install Ollama from https://ollama.com and run 'ollama pull llama3'. If Ollama is not running, the system falls back to rule-based analysis.",
        "topics": ["Ollama Setup", "LLM Configuration", "Fallback Mode"],
        "code_example": "# Install and start Ollama:\ncurl -fsSL https://ollama.com/install.sh | sh\nollama pull llama3\nollama serve",
    },
    "default": {
        "answer": "I can help you with: uploading repositories, running analysis, understanding results, applying auto-fixes, and configuring the system. Ask me about any specific feature!",
        "topics": ["Getting Started", "Features Overview", "Troubleshooting"],
        "code_example": None,
    },
}


def find_best_answer(question: str) -> dict:
    """Find the most relevant answer from the knowledge base."""
    question_lower = question.lower()
    best_match = None
    best_score = 0

    for key, entry in HELP_KB.items():
        if key == "default":
            continue
        keywords = entry.get("keywords", [])
        score = sum(1 for kw in keywords if kw in question_lower)
        if score > best_score:
            best_score = score
            best_match = entry

    return best_match or HELP_KB["default"]


@router.post("/ask", response_model=HelpResponse)
async def ask_help(body: HelpRequest):
    """Get contextual help based on a question."""
    answer_data = find_best_answer(body.question)

    # Enrich with project context if available
    answer = answer_data["answer"]
    if body.project_id:
        project = db.get_project(body.project_id)
        if project:
            answer += f"\n\nFor your project '{project['name']}': current status is '{project['status']}'."

    return HelpResponse(
        answer=answer,
        related_topics=answer_data.get("topics", []),
        code_example=answer_data.get("code_example"),
    )


@router.get("/topics")
async def list_topics():
    """List all available help topics."""
    topics = []
    for key, entry in HELP_KB.items():
        if key != "default":
            topics.append({
                "topic": key,
                "keywords": entry.get("keywords", []),
                "description": entry["answer"][:100] + "...",
            })
    return {"topics": topics}


@router.get("/quickstart")
async def quickstart_guide():
    """Get the quickstart guide."""
    return {
        "title": "AI Debugging Copilot - Quick Start",
        "steps": [
            {
                "step": 1,
                "title": "Create a Project",
                "description": "Go to Projects page, click 'New Project', and upload a ZIP or clone from GitHub",
            },
            {
                "step": 2,
                "title": "Upload Logs",
                "description": "Upload your error logs (.txt or .log file) or paste the log content directly",
            },
            {
                "step": 3,
                "title": "Run Analysis",
                "description": "Click 'Run Analysis' to start the multi-agent debugging pipeline",
            },
            {
                "step": 4,
                "title": "Review Results",
                "description": "View the root cause, affected files, and suggested fixes in the Report page",
            },
            {
                "step": 5,
                "title": "Apply Fixes",
                "description": "Use 'Auto-Fix' to automatically apply safe code improvements",
            },
        ],
        "tips": [
            "Install Ollama for enhanced AI-powered analysis",
            "Upload both logs AND code for best results",
            "Check the Risk Report for security vulnerabilities",
            "Use the Code Editor to manually review and edit files",
        ],
    }
