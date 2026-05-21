"""SQLite database initialization and connection management."""

import sqlite3
import logging
from contextlib import contextmanager
from typing import Generator

from app.config import settings

logger = logging.getLogger(__name__)


def get_connection() -> sqlite3.Connection:
    """Create a new SQLite connection with row factory."""
    conn = sqlite3.connect(settings.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def get_db() -> Generator[sqlite3.Connection, None, None]:
    """Context manager for database connections."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Initialize the database schema."""
    with get_db() as conn:
        cursor = conn.cursor()

        # Projects table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                repo_path TEXT,
                logs_path TEXT,
                status TEXT DEFAULT 'created',
                github_url TEXT,
                github_owner TEXT,
                github_repo TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)

        # Migration: add github columns to existing tables that pre-date them.
        # SQLite ignores ADD COLUMN errors when the column already exists.
        for col in ("github_url TEXT", "github_owner TEXT", "github_repo TEXT"):
            try:
                cursor.execute(f"ALTER TABLE projects ADD COLUMN {col}")
            except sqlite3.OperationalError:
                pass  # column already exists

        # Risks table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS risks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                risk_type TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                description TEXT NOT NULL,
                file_path TEXT,
                line_number INTEGER,
                recommendation TEXT,
                risk_score REAL DEFAULT 0.0,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
        """)

        # Modifications/checkpoints table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS modifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                file_path TEXT,
                change_type TEXT,
                original_content TEXT,
                modified_content TEXT,
                description TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
        """)

        # Analysis reports table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analysis_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                error_type TEXT,
                root_cause TEXT,
                affected_files TEXT,
                suggested_fix TEXT,
                confidence_score REAL DEFAULT 0.0,
                code_snippet TEXT,
                full_report TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
        """)

        # Checkpoints table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS checkpoints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                snapshot_path TEXT,
                snapshot_data TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
        """)

        conn.commit()
        logger.info("Core database tables initialized")
        
        # Initialize new feature tables
        _init_new_feature_tables(conn)


def _init_new_feature_tables(conn: sqlite3.Connection) -> None:
    """Initialize all new feature tables."""
    from app.services.collaboration_service import create_collaboration_tables
    from app.services.trend_analyzer import create_snapshots_table
    from app.services.version_comparator import create_version_comparison_tables
    from app.services.issue_tracker_integration import create_issue_tracker_tables
    from app.services.notification_service import create_notification_tables
    from app.services.webhook_service import create_webhook_tables
    
    try:
        create_collaboration_tables(conn)
        create_snapshots_table(conn)
        create_version_comparison_tables(conn)
        create_issue_tracker_tables(conn)
        create_notification_tables(conn)
        create_webhook_tables(conn)
        logger.info("✅ All new feature tables initialized successfully!")
    except Exception as e:
        logger.error(f"Error initializing new feature tables: {e}")


# ─── Project CRUD ────────────────────────────────────────────────────────────

def create_project(
    name: str,
    description: str = None,
    github_url: str = None,
    github_owner: str = None,
    github_repo: str = None,
) -> dict:
    """Create a new project record."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO projects (name, description, github_url, github_owner, github_repo)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, description, github_url, github_owner, github_repo),
        )
        project_id = cursor.lastrowid
    return get_project(project_id)


def get_project(project_id: int) -> dict:
    """Retrieve a project by ID."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        return dict(row) if row else None


def get_all_projects() -> list:
    """Retrieve all projects."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def update_project(project_id: int, **kwargs) -> dict:
    """Update project fields."""
    allowed = {
        "name", "description", "repo_path", "logs_path", "status",
        "github_url", "github_owner", "github_repo",
    }
    updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
    if not updates:
        return get_project(project_id)
    updates["updated_at"] = "datetime('now')"
    set_clause = ", ".join(
        f"{k} = datetime('now')" if k == "updated_at" else f"{k} = ?"
        for k in updates
    )
    values = [v for k, v in updates.items() if k != "updated_at"]
    values.append(project_id)
    with get_db() as conn:
        conn.execute(
            f"UPDATE projects SET {set_clause} WHERE id = ?", values
        )
    return get_project(project_id)


def delete_project(project_id: int) -> bool:
    """Delete a project and all associated data."""
    with get_db() as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return True


def save_analysis_report(project_id: int, report: dict) -> int:
    """Save an analysis report to the database."""
    import json
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO analysis_reports
                (project_id, error_type, root_cause, affected_files,
                 suggested_fix, confidence_score, code_snippet, full_report)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            project_id,
            report.get("error_type"),
            report.get("root_cause"),
            json.dumps(report.get("affected_files", [])),
            report.get("suggested_fix"),
            report.get("confidence_score", 0.0),
            report.get("code_snippet"),
            json.dumps(report),
        ))
        return cursor.lastrowid


def get_latest_report(project_id: int) -> dict:
    """Get the most recent analysis report for a project."""
    import json
    with get_db() as conn:
        row = conn.execute("""
            SELECT * FROM analysis_reports
            WHERE project_id = ?
            ORDER BY created_at DESC LIMIT 1
        """, (project_id,)).fetchone()
        if row:
            data = dict(row)
            data["affected_files"] = json.loads(data.get("affected_files") or "[]")
            data["full_report"] = json.loads(data.get("full_report") or "{}")
            return data
        return None


def save_risks(project_id: int, risks: list) -> None:
    """Save risk records for a project (clears existing first)."""
    with get_db() as conn:
        conn.execute("DELETE FROM risks WHERE project_id = ?", (project_id,))
        for risk in risks:
            conn.execute("""
                INSERT INTO risks
                    (project_id, risk_type, risk_level, description,
                     file_path, line_number, recommendation, risk_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                project_id,
                risk.get("risk_type", "unknown"),
                risk.get("risk_level", "LOW"),
                risk.get("description", ""),
                risk.get("file_path"),
                risk.get("line_number"),
                risk.get("recommendation", ""),
                risk.get("risk_score", 0.0),
            ))


def get_risks(project_id: int) -> list:
    """Get all risks for a project."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM risks WHERE project_id = ? ORDER BY risk_score DESC",
            (project_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def save_modification(project_id: int, file_path: str, change_type: str,
                      original: str, modified: str, description: str) -> int:
    """Save a file modification record."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO modifications
                (project_id, file_path, change_type, original_content,
                 modified_content, description)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (project_id, file_path, change_type, original, modified, description))
        return cursor.lastrowid


def create_checkpoint(project_id: int, name: str, description: str = None) -> dict:
    """Create a checkpoint for a project."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO checkpoints (project_id, name, description)
            VALUES (?, ?, ?)
        """, (project_id, name, description))
        cp_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM checkpoints WHERE id = ?", (cp_id,)
        ).fetchone()
        return dict(row)


def get_checkpoints(project_id: int) -> list:
    """Get all checkpoints for a project."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM checkpoints WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
        return [dict(r) for r in rows]
