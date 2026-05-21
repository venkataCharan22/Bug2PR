"""Pydantic schemas for API request/response models."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime


# ─── Project Schemas ────────────────────────────────────────────────────────

class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    repo_path: Optional[str]
    logs_path: Optional[str]
    status: str
    github_url: Optional[str] = None
    github_owner: Optional[str] = None
    github_repo: Optional[str] = None
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class ProjectGithubUpdate(BaseModel):
    """Request body for updating a project's GitHub binding."""
    github_url: Optional[str] = None
    github_owner: Optional[str] = None
    github_repo: Optional[str] = None


class ProjectListResponse(BaseModel):
    projects: List[ProjectResponse]
    total: int


# ─── GitHub Clone Schemas ────────────────────────────────────────────────────

class GitHubCloneRequest(BaseModel):
    github_url: str = Field(..., description="GitHub repository URL")
    project_name: Optional[str] = None
    branch: Optional[str] = "main"


# ─── File Operation Schemas ──────────────────────────────────────────────────

class FileReadRequest(BaseModel):
    file_path: str = Field(..., description="Relative path to file in project")


class FileWriteRequest(BaseModel):
    file_path: str = Field(..., description="Relative path to file in project")
    content: str = Field(..., description="File content to write")


class FileNode(BaseModel):
    name: str
    path: str
    type: str  # "file" or "directory"
    children: Optional[List["FileNode"]] = None
    size: Optional[int] = None
    extension: Optional[str] = None


FileNode.model_rebuild()


class FileTreeResponse(BaseModel):
    tree: List[FileNode]
    project_id: int


# ─── Analysis Schemas ────────────────────────────────────────────────────────

class AnalysisRequest(BaseModel):
    logs_content: Optional[str] = None
    additional_context: Optional[str] = None


class ParsedLog(BaseModel):
    error_message: str
    error_type: Optional[str]
    files: List[str]
    line_numbers: List[int]
    stack_trace: Optional[str]
    severity: str = "ERROR"


class AnalysisReport(BaseModel):
    project_id: int
    error_type: Optional[str]
    root_cause: Optional[str]
    affected_files: List[str]
    suggested_fix: Optional[str]
    confidence_score: float
    code_snippet: Optional[str]
    analysis_steps: List[Dict[str, Any]]
    created_at: str


class FullAnalysisResponse(BaseModel):
    project_id: int
    status: str
    report: Optional[AnalysisReport]
    logs_analysis: Optional[Dict[str, Any]]
    code_issues: Optional[List[Dict[str, Any]]]
    risks: Optional[List[Dict[str, Any]]]
    message: str


# ─── Code Issue Schemas ──────────────────────────────────────────────────────

class CodeIssue(BaseModel):
    file_path: str
    line_number: Optional[int]
    issue_type: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    description: str
    suggested_fix: Optional[str]


class CodeAnalysisResponse(BaseModel):
    project_id: int
    issues: List[CodeIssue]
    total_issues: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int


# ─── Risk Schemas ────────────────────────────────────────────────────────────

class Risk(BaseModel):
    id: Optional[int] = None
    risk_type: str
    risk_level: str  # CRITICAL, HIGH, MEDIUM, LOW
    description: str
    file_path: Optional[str]
    line_number: Optional[int]
    recommendation: str
    risk_score: float


class RiskReport(BaseModel):
    project_id: int
    overall_risk_score: float
    risk_level: str
    risks: List[Risk]
    total_risks: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    generated_at: str


# ─── Auto-Fix Schemas ────────────────────────────────────────────────────────

class AutoFixRequest(BaseModel):
    fix_types: Optional[List[str]] = None  # None means all fix types
    dry_run: bool = False


class FixResult(BaseModel):
    file_path: str
    fix_type: str
    description: str
    original_code: Optional[str]
    fixed_code: Optional[str]
    success: bool


class AutoFixResponse(BaseModel):
    project_id: int
    fixes_applied: List[FixResult]
    total_fixes: int
    success_count: int
    message: str


# ─── WebSocket Schemas ───────────────────────────────────────────────────────

class AgentUpdate(BaseModel):
    agent_name: str
    status: str  # "running", "completed", "error"
    message: str
    data: Optional[Dict[str, Any]] = None
    progress: int = 0
    timestamp: str


# ─── Help Schemas ────────────────────────────────────────────────────────────

class HelpRequest(BaseModel):
    question: str
    context: Optional[str] = None
    project_id: Optional[int] = None


class HelpResponse(BaseModel):
    answer: str
    related_topics: List[str]
    code_example: Optional[str]


# ─── Version/Checkpoint Schemas ──────────────────────────────────────────────

class CheckpointCreate(BaseModel):
    name: str
    description: Optional[str] = None


class CheckpointResponse(BaseModel):
    id: int
    project_id: int
    name: str
    description: Optional[str]
    created_at: str


# ─── Execution Schemas ───────────────────────────────────────────────────────

class ExecutionRequest(BaseModel):
    command: str
    working_dir: Optional[str] = None


class ExecutionResponse(BaseModel):
    stdout: str
    stderr: str
    return_code: int
    success: bool
