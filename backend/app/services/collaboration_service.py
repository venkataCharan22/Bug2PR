"""Collaboration service for team workspaces, user management, and permissions."""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import hashlib
import secrets
import json

logger = logging.getLogger(__name__)


class CollaborationService:
    """Manages teams, users, permissions, and collaborative features."""
    
    def __init__(self, db_connection):
        self.db = db_connection
    
    # ==================== User Management ====================
    
    def create_user(self, email: str, username: str, password: str, full_name: Optional[str] = None) -> Dict[str, Any]:
        """Create a new user account."""
        cursor = self.db.cursor()
        
        # Check if user exists
        cursor.execute("SELECT id FROM users WHERE email = ? OR username = ?", (email, username))
        if cursor.fetchone():
            return {'error': 'User already exists'}
        
        # Hash password
        password_hash = self._hash_password(password)
        
        # Generate API key
        api_key = self._generate_api_key()
        
        cursor.execute("""
            INSERT INTO users (email, username, password_hash, full_name, api_key, created_at, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (email, username, password_hash, full_name, api_key, datetime.utcnow().isoformat(), True))
        
        self.db.commit()
        user_id = cursor.lastrowid
        
        logger.info(f"Created user: {username} (ID: {user_id})")
        
        return {
            'id': user_id,
            'email': email,
            'username': username,
            'full_name': full_name,
            'api_key': api_key
        }
    
    def authenticate_user(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """Authenticate user and return user info."""
        cursor = self.db.cursor()
        
        password_hash = self._hash_password(password)
        
        cursor.execute("""
            SELECT id, email, username, full_name, api_key, is_active
            FROM users
            WHERE (username = ? OR email = ?) AND password_hash = ? AND is_active = 1
        """, (username, username, password_hash))
        
        user = cursor.fetchone()
        
        if user:
            return {
                'id': user[0],
                'email': user[1],
                'username': user[2],
                'full_name': user[3],
                'api_key': user[4]
            }
        
        return None
    
    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            SELECT id, email, username, full_name, created_at, is_active
            FROM users WHERE id = ?
        """, (user_id,))
        
        user = cursor.fetchone()
        
        if user:
            return {
                'id': user[0],
                'email': user[1],
                'username': user[2],
                'full_name': user[3],
                'created_at': user[4],
                'is_active': user[5]
            }
        
        return None
    
    # ==================== Team/Workspace Management ====================
    
    def create_workspace(self, name: str, description: str, owner_id: int) -> Dict[str, Any]:
        """Create a new team workspace."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            INSERT INTO workspaces (name, description, owner_id, created_at)
            VALUES (?, ?, ?, ?)
        """, (name, description, owner_id, datetime.utcnow().isoformat()))
        
        self.db.commit()
        workspace_id = cursor.lastrowid
        
        # Add owner as admin member
        self.add_workspace_member(workspace_id, owner_id, 'admin')
        
        logger.info(f"Created workspace: {name} (ID: {workspace_id})")
        
        return {
            'id': workspace_id,
            'name': name,
            'description': description,
            'owner_id': owner_id
        }
    
    def get_workspace(self, workspace_id: int) -> Optional[Dict[str, Any]]:
        """Get workspace details."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            SELECT id, name, description, owner_id, created_at
            FROM workspaces WHERE id = ?
        """, (workspace_id,))
        
        workspace = cursor.fetchone()
        
        if workspace:
            # Get members
            members = self.get_workspace_members(workspace_id)
            
            return {
                'id': workspace[0],
                'name': workspace[1],
                'description': workspace[2],
                'owner_id': workspace[3],
                'created_at': workspace[4],
                'members': members
            }
        
        return None
    
    def get_user_workspaces(self, user_id: int) -> List[Dict[str, Any]]:
        """Get all workspaces a user belongs to."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            SELECT w.id, w.name, w.description, w.owner_id, wm.role
            FROM workspaces w
            JOIN workspace_members wm ON w.id = wm.workspace_id
            WHERE wm.user_id = ?
        """, (user_id,))
        
        workspaces = []
        for row in cursor.fetchall():
            workspaces.append({
                'id': row[0],
                'name': row[1],
                'description': row[2],
                'owner_id': row[3],
                'user_role': row[4]
            })
        
        return workspaces
    
    def add_workspace_member(self, workspace_id: int, user_id: int, role: str = 'member') -> bool:
        """Add a user to a workspace with a specific role."""
        cursor = self.db.cursor()
        
        # Check if already a member
        cursor.execute("""
            SELECT id FROM workspace_members
            WHERE workspace_id = ? AND user_id = ?
        """, (workspace_id, user_id))
        
        if cursor.fetchone():
            return False
        
        cursor.execute("""
            INSERT INTO workspace_members (workspace_id, user_id, role, joined_at)
            VALUES (?, ?, ?, ?)
        """, (workspace_id, user_id, role, datetime.utcnow().isoformat()))
        
        self.db.commit()
        logger.info(f"Added user {user_id} to workspace {workspace_id} as {role}")
        return True
    
    def remove_workspace_member(self, workspace_id: int, user_id: int) -> bool:
        """Remove a user from a workspace."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            DELETE FROM workspace_members
            WHERE workspace_id = ? AND user_id = ?
        """, (workspace_id, user_id))
        
        self.db.commit()
        return cursor.rowcount > 0
    
    def get_workspace_members(self, workspace_id: int) -> List[Dict[str, Any]]:
        """Get all members of a workspace."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            SELECT u.id, u.username, u.email, u.full_name, wm.role, wm.joined_at
            FROM users u
            JOIN workspace_members wm ON u.id = wm.user_id
            WHERE wm.workspace_id = ?
        """, (workspace_id,))
        
        members = []
        for row in cursor.fetchall():
            members.append({
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'full_name': row[3],
                'role': row[4],
                'joined_at': row[5]
            })
        
        return members
    
    # ==================== Project Sharing ====================
    
    def share_project(self, project_id: int, workspace_id: int, shared_by: int, permission: str = 'read') -> bool:
        """Share a project with a workspace."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            INSERT INTO shared_projects (project_id, workspace_id, shared_by, permission, shared_at)
            VALUES (?, ?, ?, ?, ?)
        """, (project_id, workspace_id, shared_by, permission, datetime.utcnow().isoformat()))
        
        self.db.commit()
        logger.info(f"Shared project {project_id} with workspace {workspace_id}")
        return True
    
    def unshare_project(self, project_id: int, workspace_id: int) -> bool:
        """Remove project sharing."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            DELETE FROM shared_projects
            WHERE project_id = ? AND workspace_id = ?
        """, (project_id, workspace_id))
        
        self.db.commit()
        return cursor.rowcount > 0
    
    def get_shared_projects(self, workspace_id: int) -> List[Dict[str, Any]]:
        """Get all projects shared with a workspace."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            SELECT p.id, p.name, p.description, sp.permission, sp.shared_at, u.username as shared_by
            FROM projects p
            JOIN shared_projects sp ON p.id = sp.project_id
            JOIN users u ON sp.shared_by = u.id
            WHERE sp.workspace_id = ?
        """, (workspace_id,))
        
        projects = []
        for row in cursor.fetchall():
            projects.append({
                'id': row[0],
                'name': row[1],
                'description': row[2],
                'permission': row[3],
                'shared_at': row[4],
                'shared_by': row[5]
            })
        
        return projects
    
    def check_project_permission(self, user_id: int, project_id: int, required_permission: str = 'read') -> bool:
        """Check if user has permission to access a project."""
        cursor = self.db.cursor()
        
        # Check if user owns the project
        cursor.execute("SELECT owner_id FROM projects WHERE id = ?", (project_id,))
        project = cursor.fetchone()
        
        if project and project[0] == user_id:
            return True
        
        # Check if project is shared with user's workspaces
        cursor.execute("""
            SELECT sp.permission
            FROM shared_projects sp
            JOIN workspace_members wm ON sp.workspace_id = wm.workspace_id
            WHERE sp.project_id = ? AND wm.user_id = ?
        """, (project_id, user_id))
        
        permissions = cursor.fetchall()
        
        if not permissions:
            return False
        
        # Check permission level
        permission_levels = {'read': 1, 'write': 2, 'admin': 3}
        required_level = permission_levels.get(required_permission, 1)
        
        for perm in permissions:
            user_level = permission_levels.get(perm[0], 0)
            if user_level >= required_level:
                return True
        
        return False
    
    # ==================== Comments ====================
    
    def add_comment(self, project_id: int, user_id: int, content: str, 
                   parent_id: Optional[int] = None, context: Optional[Dict] = None) -> Dict[str, Any]:
        """Add a comment to a project or analysis result."""
        cursor = self.db.cursor()
        
        context_json = json.dumps(context) if context else None
        
        cursor.execute("""
            INSERT INTO comments (project_id, user_id, content, parent_id, context, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (project_id, user_id, content, parent_id, context_json, datetime.utcnow().isoformat()))
        
        self.db.commit()
        comment_id = cursor.lastrowid
        
        return {
            'id': comment_id,
            'project_id': project_id,
            'user_id': user_id,
            'content': content,
            'parent_id': parent_id,
            'context': context
        }
    
    def get_comments(self, project_id: int) -> List[Dict[str, Any]]:
        """Get all comments for a project."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            SELECT c.id, c.user_id, u.username, u.full_name, c.content, 
                   c.parent_id, c.context, c.created_at
            FROM comments c
            JOIN users u ON c.user_id = u.id
            WHERE c.project_id = ?
            ORDER BY c.created_at DESC
        """, (project_id,))
        
        comments = []
        for row in cursor.fetchall():
            comments.append({
                'id': row[0],
                'user_id': row[1],
                'username': row[2],
                'full_name': row[3],
                'content': row[4],
                'parent_id': row[5],
                'context': json.loads(row[6]) if row[6] else None,
                'created_at': row[7]
            })
        
        return comments
    
    def delete_comment(self, comment_id: int, user_id: int) -> bool:
        """Delete a comment (only by owner)."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            DELETE FROM comments
            WHERE id = ? AND user_id = ?
        """, (comment_id, user_id))
        
        self.db.commit()
        return cursor.rowcount > 0
    
    # ==================== Helper Methods ====================
    
    def _hash_password(self, password: str) -> str:
        """Hash password using SHA-256."""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def _generate_api_key(self) -> str:
        """Generate a secure API key."""
        return secrets.token_urlsafe(32)


def create_collaboration_tables(db_connection):
    """Create all collaboration-related tables."""
    cursor = db_connection.cursor()
    
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            api_key TEXT UNIQUE,
            created_at TEXT NOT NULL,
            is_active INTEGER DEFAULT 1
        )
    """)
    
    # Workspaces table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS workspaces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            owner_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    
    # Workspace members table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS workspace_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            joined_at TEXT NOT NULL,
            FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(workspace_id, user_id)
        )
    """)
    
    # Shared projects table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shared_projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            workspace_id INTEGER NOT NULL,
            shared_by INTEGER NOT NULL,
            permission TEXT NOT NULL,
            shared_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
            FOREIGN KEY (shared_by) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(project_id, workspace_id)
        )
    """)
    
    # Comments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            parent_id INTEGER,
            context TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (parent_id) REFERENCES comments(id) ON DELETE CASCADE
        )
    """)
    
    # Add owner_id to projects table if not exists
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS projects_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            owner_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE SET NULL
        )
    """)
    
    db_connection.commit()
    logger.info("Collaboration tables created/verified")

# Made with Bob
