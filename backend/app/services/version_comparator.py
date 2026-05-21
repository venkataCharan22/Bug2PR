"""Version comparison service for analyzing changes between code versions."""

import logging
import difflib
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import json
from datetime import datetime

logger = logging.getLogger(__name__)


class VersionComparator:
    """Compare different versions of code to track changes and their impact."""
    
    def __init__(self, db_connection):
        self.db = db_connection
    
    def compare_versions(self, project_id: int, version1_id: int, version2_id: int) -> Dict[str, Any]:
        """Compare two versions of a project."""
        cursor = self.db.cursor()
        
        # Get version details
        cursor.execute("""
            SELECT id, name, description, created_at, snapshot_data
            FROM checkpoints
            WHERE project_id = ? AND id IN (?, ?)
        """, (project_id, version1_id, version2_id))
        
        versions = cursor.fetchall()
        
        if len(versions) != 2:
            return {'error': 'One or both versions not found'}
        
        v1_data = json.loads(versions[0][4]) if versions[0][4] else {}
        v2_data = json.loads(versions[1][4]) if versions[1][4] else {}
        
        comparison = {
            'project_id': project_id,
            'version1': {
                'id': versions[0][0],
                'name': versions[0][1],
                'created_at': versions[0][3]
            },
            'version2': {
                'id': versions[1][0],
                'name': versions[1][1],
                'created_at': versions[1][3]
            },
            'file_changes': self._compare_files(v1_data, v2_data),
            'metric_changes': self._compare_metrics(v1_data, v2_data),
            'issue_changes': self._compare_issues(v1_data, v2_data),
            'summary': {}
        }
        
        # Generate summary
        comparison['summary'] = self._generate_comparison_summary(comparison)
        
        return comparison
    
    def _compare_files(self, v1_data: Dict, v2_data: Dict) -> Dict[str, Any]:
        """Compare file changes between versions."""
        v1_files = set(v1_data.get('files', []))
        v2_files = set(v2_data.get('files', []))
        
        return {
            'added': list(v2_files - v1_files),
            'removed': list(v1_files - v2_files),
            'modified': list(v1_files & v2_files),
            'total_changes': len(v2_files - v1_files) + len(v1_files - v2_files)
        }
    
    def _compare_metrics(self, v1_data: Dict, v2_data: Dict) -> Dict[str, Any]:
        """Compare code metrics between versions."""
        v1_metrics = v1_data.get('metrics', {})
        v2_metrics = v2_data.get('metrics', {})
        
        changes = {}
        
        for metric in ['total_lines', 'total_files', 'functions', 'classes', 'complexity']:
            v1_val = v1_metrics.get(metric, 0)
            v2_val = v2_metrics.get(metric, 0)
            
            if v1_val != 0:
                change_percent = ((v2_val - v1_val) / v1_val) * 100
            else:
                change_percent = 100 if v2_val > 0 else 0
            
            changes[metric] = {
                'v1': v1_val,
                'v2': v2_val,
                'change': v2_val - v1_val,
                'change_percent': round(change_percent, 2)
            }
        
        return changes
    
    def _compare_issues(self, v1_data: Dict, v2_data: Dict) -> Dict[str, Any]:
        """Compare issues between versions."""
        v1_issues = v1_data.get('issues', [])
        v2_issues = v2_data.get('issues', [])
        
        # Create issue signatures for comparison
        v1_signatures = {self._issue_signature(issue): issue for issue in v1_issues}
        v2_signatures = {self._issue_signature(issue): issue for issue in v2_issues}
        
        v1_sigs = set(v1_signatures.keys())
        v2_sigs = set(v2_signatures.keys())
        
        return {
            'fixed': [v1_signatures[sig] for sig in (v1_sigs - v2_sigs)],
            'new': [v2_signatures[sig] for sig in (v2_sigs - v1_sigs)],
            'persistent': [v2_signatures[sig] for sig in (v1_sigs & v2_sigs)],
            'summary': {
                'fixed_count': len(v1_sigs - v2_sigs),
                'new_count': len(v2_sigs - v1_sigs),
                'persistent_count': len(v1_sigs & v2_sigs)
            }
        }
    
    def _issue_signature(self, issue: Dict) -> str:
        """Create a unique signature for an issue."""
        return f"{issue.get('file', '')}:{issue.get('line', 0)}:{issue.get('type', '')}"
    
    def _generate_comparison_summary(self, comparison: Dict) -> Dict[str, Any]:
        """Generate a human-readable summary of the comparison."""
        file_changes = comparison['file_changes']
        issue_changes = comparison['issue_changes']['summary']
        
        summary = {
            'overall_status': 'improved',
            'highlights': [],
            'concerns': [],
            'recommendations': []
        }
        
        # Determine overall status
        if issue_changes['new_count'] > issue_changes['fixed_count']:
            summary['overall_status'] = 'degraded'
        elif issue_changes['new_count'] < issue_changes['fixed_count']:
            summary['overall_status'] = 'improved'
        else:
            summary['overall_status'] = 'stable'
        
        # Generate highlights
        if issue_changes['fixed_count'] > 0:
            summary['highlights'].append(
                f"✅ Fixed {issue_changes['fixed_count']} issues"
            )
        
        if file_changes['added']:
            summary['highlights'].append(
                f"📁 Added {len(file_changes['added'])} new files"
            )
        
        # Generate concerns
        if issue_changes['new_count'] > 0:
            summary['concerns'].append(
                f"⚠️ {issue_changes['new_count']} new issues introduced"
            )
        
        if issue_changes['persistent_count'] > 5:
            summary['concerns'].append(
                f"🔴 {issue_changes['persistent_count']} issues remain unresolved"
            )
        
        # Generate recommendations
        if issue_changes['persistent_count'] > 0:
            summary['recommendations'].append(
                "Focus on resolving persistent issues before adding new features"
            )
        
        if file_changes['total_changes'] > 10:
            summary['recommendations'].append(
                "Large number of file changes - ensure adequate testing"
            )
        
        return summary
    
    def compare_with_baseline(self, project_id: int, current_version_id: int) -> Dict[str, Any]:
        """Compare current version with the baseline (first checkpoint)."""
        cursor = self.db.cursor()
        
        # Get baseline (first checkpoint)
        cursor.execute("""
            SELECT id FROM checkpoints
            WHERE project_id = ?
            ORDER BY created_at ASC
            LIMIT 1
        """, (project_id,))
        
        baseline = cursor.fetchone()
        
        if not baseline:
            return {'error': 'No baseline version found'}
        
        return self.compare_versions(project_id, baseline[0], current_version_id)
    
    def get_version_history(self, project_id: int) -> List[Dict[str, Any]]:
        """Get the complete version history with metrics."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            SELECT id, name, description, created_at, snapshot_data
            FROM checkpoints
            WHERE project_id = ?
            ORDER BY created_at DESC
        """, (project_id,))
        
        history = []
        
        for row in cursor.fetchall():
            snapshot_data = json.loads(row[4]) if row[4] else {}
            
            history.append({
                'id': row[0],
                'name': row[1],
                'description': row[2],
                'created_at': row[3],
                'metrics': snapshot_data.get('metrics', {}),
                'issue_count': len(snapshot_data.get('issues', []))
            })
        
        return history
    
    def diff_files(self, file1_content: str, file2_content: str, file_path: str) -> Dict[str, Any]:
        """Generate a detailed diff between two file versions."""
        diff = difflib.unified_diff(
            file1_content.splitlines(keepends=True),
            file2_content.splitlines(keepends=True),
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
            lineterm=''
        )
        
        diff_lines = list(diff)
        
        # Parse diff to extract changes
        additions = len([line for line in diff_lines if line.startswith('+')])
        deletions = len([line for line in diff_lines if line.startswith('-')])
        
        return {
            'file_path': file_path,
            'diff': ''.join(diff_lines),
            'additions': additions,
            'deletions': deletions,
            'total_changes': additions + deletions,
            'change_type': self._classify_change(additions, deletions)
        }
    
    def _classify_change(self, additions: int, deletions: int) -> str:
        """Classify the type of change based on additions and deletions."""
        if additions == 0 and deletions > 0:
            return 'deletion'
        elif additions > 0 and deletions == 0:
            return 'addition'
        elif additions > deletions * 2:
            return 'major_addition'
        elif deletions > additions * 2:
            return 'major_deletion'
        else:
            return 'modification'
    
    def analyze_change_impact(self, project_id: int, version1_id: int, version2_id: int) -> Dict[str, Any]:
        """Analyze the impact of changes between versions."""
        comparison = self.compare_versions(project_id, version1_id, version2_id)
        
        if 'error' in comparison:
            return comparison
        
        impact = {
            'risk_level': 'low',
            'affected_areas': [],
            'testing_recommendations': [],
            'deployment_notes': []
        }
        
        # Assess risk level
        issue_changes = comparison['issue_changes']['summary']
        file_changes = comparison['file_changes']
        
        risk_score = 0
        
        if issue_changes['new_count'] > 5:
            risk_score += 3
        if file_changes['total_changes'] > 20:
            risk_score += 2
        if issue_changes['fixed_count'] < issue_changes['new_count']:
            risk_score += 2
        
        if risk_score >= 5:
            impact['risk_level'] = 'high'
        elif risk_score >= 3:
            impact['risk_level'] = 'medium'
        
        # Identify affected areas
        for file in file_changes['modified']:
            if 'auth' in file.lower() or 'security' in file.lower():
                impact['affected_areas'].append('Authentication/Security')
            if 'api' in file.lower() or 'route' in file.lower():
                impact['affected_areas'].append('API Endpoints')
            if 'database' in file.lower() or 'model' in file.lower():
                impact['affected_areas'].append('Database/Models')
        
        # Generate testing recommendations
        if impact['risk_level'] == 'high':
            impact['testing_recommendations'].append('Full regression testing required')
            impact['testing_recommendations'].append('Security audit recommended')
        
        if 'Authentication/Security' in impact['affected_areas']:
            impact['testing_recommendations'].append('Test all authentication flows')
        
        if file_changes['total_changes'] > 10:
            impact['testing_recommendations'].append('Integration tests for modified components')
        
        # Deployment notes
        if issue_changes['new_count'] > 0:
            impact['deployment_notes'].append(
                f'Monitor for {issue_changes["new_count"]} newly introduced issues'
            )
        
        if impact['risk_level'] == 'high':
            impact['deployment_notes'].append('Consider staged rollout')
            impact['deployment_notes'].append('Prepare rollback plan')
        
        return impact


def create_version_comparison_tables(db_connection):
    """Create tables for version comparison if they don't exist."""
    cursor = db_connection.cursor()
    
    # Issues table for tracking
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            checkpoint_id INTEGER,
            file_path TEXT,
            line_number INTEGER,
            issue_type TEXT,
            severity TEXT,
            category TEXT,
            description TEXT,
            created_at TEXT NOT NULL,
            resolved_at TEXT,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY (checkpoint_id) REFERENCES checkpoints(id) ON DELETE SET NULL
        )
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_issues_project 
        ON issues(project_id, created_at)
    """)
    
    db_connection.commit()
    logger.info("Version comparison tables created/verified")

# Made with Bob
