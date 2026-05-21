"""Integration service for issue trackers (Jira, GitHub Issues, etc.)."""

import logging
from typing import Dict, List, Any, Optional
import json
import httpx
from datetime import datetime

logger = logging.getLogger(__name__)


class IssueTrackerIntegration:
    """Base class for issue tracker integrations."""
    
    def __init__(self, config: Dict[str, str]):
        self.config = config
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def create_issue(self, issue_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create an issue in the tracker."""
        raise NotImplementedError
    
    async def update_issue(self, issue_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing issue."""
        raise NotImplementedError
    
    async def get_issue(self, issue_id: str) -> Dict[str, Any]:
        """Get issue details."""
        raise NotImplementedError
    
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()


class JiraIntegration(IssueTrackerIntegration):
    """Jira issue tracker integration."""
    
    def __init__(self, config: Dict[str, str]):
        super().__init__(config)
        self.base_url = config.get('jira_url', '').rstrip('/')
        self.email = config.get('jira_email', '')
        self.api_token = config.get('jira_api_token', '')
        self.project_key = config.get('jira_project_key', '')
        
        # Set up authentication
        self.client.auth = (self.email, self.api_token)
        self.client.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
    
    async def create_issue(self, issue_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Jira issue."""
        try:
            # Map our issue data to Jira format
            jira_issue = {
                "fields": {
                    "project": {"key": self.project_key},
                    "summary": issue_data.get('title', 'Code Issue'),
                    "description": self._format_description(issue_data),
                    "issuetype": {"name": self._map_issue_type(issue_data.get('severity', 'medium'))},
                    "priority": {"name": self._map_priority(issue_data.get('severity', 'medium'))}
                }
            }
            
            # Add labels if provided
            if issue_data.get('labels'):
                jira_issue['fields']['labels'] = issue_data['labels']
            
            response = await self.client.post(
                f"{self.base_url}/rest/api/3/issue",
                json=jira_issue
            )
            
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Created Jira issue: {result.get('key')}")
            
            return {
                'success': True,
                'issue_id': result.get('key'),
                'issue_url': f"{self.base_url}/browse/{result.get('key')}",
                'raw_response': result
            }
        
        except Exception as e:
            logger.error(f"Failed to create Jira issue: {e}")
            return {'success': False, 'error': str(e)}
    
    async def update_issue(self, issue_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update a Jira issue."""
        try:
            jira_update = {"fields": {}}
            
            if 'status' in update_data:
                # Transition issue
                transitions_response = await self.client.get(
                    f"{self.base_url}/rest/api/3/issue/{issue_id}/transitions"
                )
                transitions = transitions_response.json().get('transitions', [])
                
                target_status = update_data['status']
                transition_id = None
                
                for transition in transitions:
                    if transition['name'].lower() == target_status.lower():
                        transition_id = transition['id']
                        break
                
                if transition_id:
                    await self.client.post(
                        f"{self.base_url}/rest/api/3/issue/{issue_id}/transitions",
                        json={"transition": {"id": transition_id}}
                    )
            
            if 'comment' in update_data:
                await self.client.post(
                    f"{self.base_url}/rest/api/3/issue/{issue_id}/comment",
                    json={"body": update_data['comment']}
                )
            
            return {'success': True, 'issue_id': issue_id}
        
        except Exception as e:
            logger.error(f"Failed to update Jira issue: {e}")
            return {'success': False, 'error': str(e)}
    
    async def get_issue(self, issue_id: str) -> Dict[str, Any]:
        """Get Jira issue details."""
        try:
            response = await self.client.get(
                f"{self.base_url}/rest/api/3/issue/{issue_id}"
            )
            response.raise_for_status()
            return {'success': True, 'issue': response.json()}
        
        except Exception as e:
            logger.error(f"Failed to get Jira issue: {e}")
            return {'success': False, 'error': str(e)}
    
    def _format_description(self, issue_data: Dict[str, Any]) -> str:
        """Format issue description for Jira."""
        description = f"*Automated issue created by AI Debugging Copilot*\n\n"
        description += f"*Severity:* {issue_data.get('severity', 'N/A').upper()}\n"
        description += f"*Category:* {issue_data.get('category', 'N/A')}\n"
        description += f"*File:* {issue_data.get('file', 'N/A')}\n"
        description += f"*Line:* {issue_data.get('line', 'N/A')}\n\n"
        description += f"h3. Description\n{issue_data.get('message', 'No description')}\n\n"
        
        if issue_data.get('code_snippet'):
            description += f"h3. Code Snippet\n{{code}}\n{issue_data['code_snippet']}\n{{code}}\n\n"
        
        if issue_data.get('suggestion'):
            description += f"h3. Suggested Fix\n{issue_data['suggestion']}\n"
        
        return description
    
    def _map_issue_type(self, severity: str) -> str:
        """Map severity to Jira issue type."""
        mapping = {
            'critical': 'Bug',
            'high': 'Bug',
            'medium': 'Task',
            'low': 'Task'
        }
        return mapping.get(severity.lower(), 'Task')
    
    def _map_priority(self, severity: str) -> str:
        """Map severity to Jira priority."""
        mapping = {
            'critical': 'Highest',
            'high': 'High',
            'medium': 'Medium',
            'low': 'Low'
        }
        return mapping.get(severity.lower(), 'Medium')


class GitHubIssuesIntegration(IssueTrackerIntegration):
    """GitHub Issues integration."""
    
    def __init__(self, config: Dict[str, str]):
        super().__init__(config)
        self.token = config.get('github_token', '')
        self.repo_owner = config.get('github_owner', '')
        self.repo_name = config.get('github_repo', '')
        
        self.client.headers.update({
            'Authorization': f'token {self.token}',
            'Accept': 'application/vnd.github.v3+json'
        })
    
    async def create_issue(self, issue_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a GitHub issue."""
        try:
            github_issue = {
                "title": issue_data.get('title', 'Code Issue'),
                "body": self._format_description(issue_data),
                "labels": self._get_labels(issue_data)
            }
            
            if issue_data.get('assignees'):
                github_issue['assignees'] = issue_data['assignees']
            
            response = await self.client.post(
                f"https://api.github.com/repos/{self.repo_owner}/{self.repo_name}/issues",
                json=github_issue
            )
            
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Created GitHub issue: #{result.get('number')}")
            
            return {
                'success': True,
                'issue_id': str(result.get('number')),
                'issue_url': result.get('html_url'),
                'raw_response': result
            }
        
        except Exception as e:
            logger.error(f"Failed to create GitHub issue: {e}")
            return {'success': False, 'error': str(e)}
    
    async def update_issue(self, issue_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update a GitHub issue."""
        try:
            github_update = {}
            
            if 'status' in update_data:
                github_update['state'] = 'closed' if update_data['status'] == 'closed' else 'open'
            
            if 'labels' in update_data:
                github_update['labels'] = update_data['labels']
            
            if github_update:
                response = await self.client.patch(
                    f"https://api.github.com/repos/{self.repo_owner}/{self.repo_name}/issues/{issue_id}",
                    json=github_update
                )
                response.raise_for_status()
            
            if 'comment' in update_data:
                await self.client.post(
                    f"https://api.github.com/repos/{self.repo_owner}/{self.repo_name}/issues/{issue_id}/comments",
                    json={"body": update_data['comment']}
                )
            
            return {'success': True, 'issue_id': issue_id}
        
        except Exception as e:
            logger.error(f"Failed to update GitHub issue: {e}")
            return {'success': False, 'error': str(e)}
    
    async def get_issue(self, issue_id: str) -> Dict[str, Any]:
        """Get GitHub issue details."""
        try:
            response = await self.client.get(
                f"https://api.github.com/repos/{self.repo_owner}/{self.repo_name}/issues/{issue_id}"
            )
            response.raise_for_status()
            return {'success': True, 'issue': response.json()}
        
        except Exception as e:
            logger.error(f"Failed to get GitHub issue: {e}")
            return {'success': False, 'error': str(e)}
    
    def _format_description(self, issue_data: Dict[str, Any]) -> str:
        """Format issue description for GitHub."""
        description = "**Automated issue created by AI Debugging Copilot**\n\n"
        description += f"**Severity:** {issue_data.get('severity', 'N/A').upper()}\n"
        description += f"**Category:** {issue_data.get('category', 'N/A')}\n"
        description += f"**File:** `{issue_data.get('file', 'N/A')}`\n"
        description += f"**Line:** {issue_data.get('line', 'N/A')}\n\n"
        description += f"### Description\n{issue_data.get('message', 'No description')}\n\n"
        
        if issue_data.get('code_snippet'):
            description += f"### Code Snippet\n```\n{issue_data['code_snippet']}\n```\n\n"
        
        if issue_data.get('suggestion'):
            description += f"### Suggested Fix\n{issue_data['suggestion']}\n"
        
        return description
    
    def _get_labels(self, issue_data: Dict[str, Any]) -> List[str]:
        """Get labels for the issue."""
        labels = ['automated', 'code-analysis']
        
        severity = issue_data.get('severity', '').lower()
        if severity in ['critical', 'high']:
            labels.append('priority:high')
        elif severity == 'medium':
            labels.append('priority:medium')
        else:
            labels.append('priority:low')
        
        category = issue_data.get('category', '').lower()
        if category:
            labels.append(f'category:{category}')
        
        return labels


class IssueTrackerManager:
    """Manager for multiple issue tracker integrations."""
    
    def __init__(self, db_connection):
        self.db = db_connection
        self.integrations: Dict[str, IssueTrackerIntegration] = {}
    
    def add_integration(self, project_id: int, tracker_type: str, config: Dict[str, str]) -> bool:
        """Add an issue tracker integration for a project."""
        try:
            if tracker_type.lower() == 'jira':
                integration = JiraIntegration(config)
            elif tracker_type.lower() == 'github':
                integration = GitHubIssuesIntegration(config)
            else:
                logger.error(f"Unsupported tracker type: {tracker_type}")
                return False
            
            key = f"{project_id}_{tracker_type}"
            self.integrations[key] = integration
            
            # Save to database
            cursor = self.db.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO issue_tracker_configs 
                (project_id, tracker_type, config, created_at)
                VALUES (?, ?, ?, ?)
            """, (project_id, tracker_type, json.dumps(config), datetime.utcnow().isoformat()))
            self.db.commit()
            
            logger.info(f"Added {tracker_type} integration for project {project_id}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to add integration: {e}")
            return False
    
    def get_integration(self, project_id: int, tracker_type: str) -> Optional[IssueTrackerIntegration]:
        """Get an issue tracker integration."""
        key = f"{project_id}_{tracker_type}"
        return self.integrations.get(key)
    
    async def create_issues_from_analysis(self, project_id: int, tracker_type: str, 
                                         issues: List[Dict[str, Any]], 
                                         severity_threshold: str = 'medium') -> Dict[str, Any]:
        """Create issues in tracker from analysis results."""
        integration = self.get_integration(project_id, tracker_type)
        
        if not integration:
            return {'success': False, 'error': 'Integration not found'}
        
        severity_levels = {'critical': 4, 'high': 3, 'medium': 2, 'low': 1}
        threshold_level = severity_levels.get(severity_threshold.lower(), 2)
        
        results = {
            'total_issues': len(issues),
            'created': 0,
            'failed': 0,
            'skipped': 0,
            'created_issues': []
        }
        
        for issue in issues:
            issue_severity = issue.get('severity', 'low').lower()
            issue_level = severity_levels.get(issue_severity, 1)
            
            if issue_level < threshold_level:
                results['skipped'] += 1
                continue
            
            # Create issue title
            issue['title'] = f"[{issue_severity.upper()}] {issue.get('type', 'Issue')} in {issue.get('file', 'unknown')}"
            
            result = await integration.create_issue(issue)
            
            if result.get('success'):
                results['created'] += 1
                results['created_issues'].append({
                    'issue_id': result.get('issue_id'),
                    'url': result.get('issue_url')
                })
            else:
                results['failed'] += 1
        
        return results
    
    async def sync_issue_status(self, project_id: int, tracker_type: str, 
                                issue_id: str, status: str) -> Dict[str, Any]:
        """Sync issue status with tracker."""
        integration = self.get_integration(project_id, tracker_type)
        
        if not integration:
            return {'success': False, 'error': 'Integration not found'}
        
        return await integration.update_issue(issue_id, {'status': status})
    
    async def close_all(self):
        """Close all integration clients."""
        for integration in self.integrations.values():
            await integration.close()


def create_issue_tracker_tables(db_connection):
    """Create issue tracker configuration tables."""
    cursor = db_connection.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS issue_tracker_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            tracker_type TEXT NOT NULL,
            config TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            UNIQUE(project_id, tracker_type)
        )
    """)
    
    db_connection.commit()
    logger.info("Issue tracker tables created/verified")

# Made with Bob
