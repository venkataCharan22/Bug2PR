"""Webhook service for custom integrations and event notifications."""

import logging
from typing import Dict, List, Any, Optional
import json
from datetime import datetime
import hmac
import hashlib
import aiohttp

logger = logging.getLogger(__name__)


class WebhookService:
    """Service for managing and triggering webhooks."""
    
    def __init__(self, db_connection):
        self.db = db_connection
    
    def register_webhook(self, project_id: int, url: str, events: List[str], 
                        secret: Optional[str] = None, headers: Optional[Dict] = None) -> int:
        """Register a new webhook."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            INSERT INTO webhooks (project_id, url, events, secret, headers, created_at, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            project_id, url, json.dumps(events), secret, 
            json.dumps(headers) if headers else None,
            datetime.utcnow().isoformat(), True
        ))
        
        self.db.commit()
        webhook_id = cursor.lastrowid
        
        logger.info(f"Registered webhook {webhook_id} for project {project_id}")
        return webhook_id
    
    def get_webhooks(self, project_id: int, event: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get webhooks for a project, optionally filtered by event."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            SELECT id, url, events, secret, headers, is_active
            FROM webhooks
            WHERE project_id = ? AND is_active = 1
        """, (project_id,))
        
        webhooks = []
        for row in cursor.fetchall():
            webhook_events = json.loads(row[2])
            
            # Filter by event if specified
            if event and event not in webhook_events:
                continue
            
            webhooks.append({
                'id': row[0],
                'url': row[1],
                'events': webhook_events,
                'secret': row[3],
                'headers': json.loads(row[4]) if row[4] else {}
            })
        
        return webhooks
    
    def delete_webhook(self, webhook_id: int) -> bool:
        """Delete a webhook."""
        cursor = self.db.cursor()
        cursor.execute("DELETE FROM webhooks WHERE id = ?", (webhook_id,))
        self.db.commit()
        return cursor.rowcount > 0
    
    def toggle_webhook(self, webhook_id: int, is_active: bool) -> bool:
        """Enable or disable a webhook."""
        cursor = self.db.cursor()
        cursor.execute("""
            UPDATE webhooks SET is_active = ? WHERE id = ?
        """, (1 if is_active else 0, webhook_id))
        self.db.commit()
        return cursor.rowcount > 0
    
    async def trigger_webhooks(self, project_id: int, event: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Trigger all webhooks for a specific event."""
        webhooks = self.get_webhooks(project_id, event)
        
        results = {
            'event': event,
            'webhooks_triggered': len(webhooks),
            'successful': 0,
            'failed': 0,
            'details': []
        }
        
        for webhook in webhooks:
            success = await self._send_webhook(webhook, event, payload)
            
            if success:
                results['successful'] += 1
            else:
                results['failed'] += 1
            
            results['details'].append({
                'webhook_id': webhook['id'],
                'url': webhook['url'],
                'success': success
            })
            
            # Log webhook delivery
            self._log_webhook_delivery(webhook['id'], event, success)
        
        return results
    
    async def _send_webhook(self, webhook: Dict[str, Any], event: str, payload: Dict[str, Any]) -> bool:
        """Send a webhook request."""
        try:
            # Prepare payload
            webhook_payload = {
                'event': event,
                'timestamp': datetime.utcnow().isoformat(),
                'data': payload
            }
            
            # Prepare headers
            headers = webhook.get('headers', {}).copy()
            headers['Content-Type'] = 'application/json'
            headers['User-Agent'] = 'AI-Debugging-Copilot-Webhook/1.0'
            headers['X-Webhook-Event'] = event
            
            # Add signature if secret is provided
            if webhook.get('secret'):
                signature = self._generate_signature(webhook_payload, webhook['secret'])
                headers['X-Webhook-Signature'] = signature
            
            # Send request
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    webhook['url'],
                    json=webhook_payload,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if 200 <= response.status < 300:
                        logger.info(f"Webhook delivered successfully to {webhook['url']}")
                        return True
                    else:
                        logger.error(f"Webhook delivery failed: {response.status}")
                        return False
        
        except Exception as e:
            logger.error(f"Failed to send webhook to {webhook['url']}: {e}")
            return False
    
    def _generate_signature(self, payload: Dict[str, Any], secret: str) -> str:
        """Generate HMAC signature for webhook payload."""
        payload_bytes = json.dumps(payload, sort_keys=True).encode('utf-8')
        signature = hmac.new(
            secret.encode('utf-8'),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()
        return f"sha256={signature}"
    
    def _log_webhook_delivery(self, webhook_id: int, event: str, success: bool):
        """Log webhook delivery attempt."""
        cursor = self.db.cursor()
        cursor.execute("""
            INSERT INTO webhook_logs (webhook_id, event, success, delivered_at)
            VALUES (?, ?, ?, ?)
        """, (webhook_id, event, 1 if success else 0, datetime.utcnow().isoformat()))
        self.db.commit()
    
    def get_webhook_logs(self, webhook_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        """Get delivery logs for a webhook."""
        cursor = self.db.cursor()
        cursor.execute("""
            SELECT event, success, delivered_at
            FROM webhook_logs
            WHERE webhook_id = ?
            ORDER BY delivered_at DESC
            LIMIT ?
        """, (webhook_id, limit))
        
        logs = []
        for row in cursor.fetchall():
            logs.append({
                'event': row[0],
                'success': bool(row[1]),
                'delivered_at': row[2]
            })
        
        return logs
    
    # Predefined event triggers
    
    async def on_analysis_complete(self, project_id: int, analysis_results: Dict[str, Any]):
        """Trigger webhooks when analysis completes."""
        await self.trigger_webhooks(project_id, 'analysis.complete', analysis_results)
    
    async def on_critical_issue_found(self, project_id: int, issue: Dict[str, Any]):
        """Trigger webhooks when critical issue is found."""
        await self.trigger_webhooks(project_id, 'issue.critical', issue)
    
    async def on_deployment_started(self, project_id: int, deployment_info: Dict[str, Any]):
        """Trigger webhooks when deployment starts."""
        await self.trigger_webhooks(project_id, 'deployment.started', deployment_info)
    
    async def on_deployment_complete(self, project_id: int, deployment_info: Dict[str, Any]):
        """Trigger webhooks when deployment completes."""
        await self.trigger_webhooks(project_id, 'deployment.complete', deployment_info)
    
    async def on_code_review_complete(self, project_id: int, review_results: Dict[str, Any]):
        """Trigger webhooks when code review completes."""
        await self.trigger_webhooks(project_id, 'review.complete', review_results)


class CICDIntegration:
    """CI/CD pipeline integration service."""
    
    def __init__(self, db_connection):
        self.db = db_connection
        self.webhook_service = WebhookService(db_connection)
    
    def configure_pipeline(self, project_id: int, pipeline_config: Dict[str, Any]) -> bool:
        """Configure CI/CD pipeline for a project."""
        cursor = self.db.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO cicd_configs 
            (project_id, provider, config, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            project_id,
            pipeline_config.get('provider', 'generic'),
            json.dumps(pipeline_config),
            datetime.utcnow().isoformat()
        ))
        
        self.db.commit()
        logger.info(f"Configured CI/CD pipeline for project {project_id}")
        return True
    
    def get_pipeline_config(self, project_id: int) -> Optional[Dict[str, Any]]:
        """Get CI/CD pipeline configuration."""
        cursor = self.db.cursor()
        cursor.execute("""
            SELECT config FROM cicd_configs WHERE project_id = ?
        """, (project_id,))
        
        row = cursor.fetchone()
        if row:
            return json.loads(row[0])
        return None
    
    async def trigger_pipeline(self, project_id: int, trigger_type: str = 'manual') -> Dict[str, Any]:
        """Trigger CI/CD pipeline."""
        config = self.get_pipeline_config(project_id)
        
        if not config:
            return {'success': False, 'error': 'No pipeline configured'}
        
        provider = config.get('provider', 'generic')
        
        if provider == 'github_actions':
            return await self._trigger_github_actions(project_id, config)
        elif provider == 'gitlab_ci':
            return await self._trigger_gitlab_ci(project_id, config)
        elif provider == 'jenkins':
            return await self._trigger_jenkins(project_id, config)
        else:
            return {'success': False, 'error': f'Unsupported provider: {provider}'}
    
    async def _trigger_github_actions(self, project_id: int, config: Dict[str, Any]) -> Dict[str, Any]:
        """Trigger GitHub Actions workflow."""
        try:
            token = config.get('github_token', '')
            repo_owner = config.get('repo_owner', '')
            repo_name = config.get('repo_name', '')
            workflow_id = config.get('workflow_id', '')
            
            url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/actions/workflows/{workflow_id}/dispatches"
            
            headers = {
                'Authorization': f'token {token}',
                'Accept': 'application/vnd.github.v3+json'
            }
            
            payload = {
                'ref': config.get('branch', 'main'),
                'inputs': config.get('inputs', {})
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=headers) as response:
                    if response.status == 204:
                        logger.info(f"GitHub Actions workflow triggered for project {project_id}")
                        return {'success': True, 'provider': 'github_actions'}
                    else:
                        return {'success': False, 'error': f'Status: {response.status}'}
        
        except Exception as e:
            logger.error(f"Failed to trigger GitHub Actions: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _trigger_gitlab_ci(self, project_id: int, config: Dict[str, Any]) -> Dict[str, Any]:
        """Trigger GitLab CI pipeline."""
        try:
            token = config.get('gitlab_token', '')
            gitlab_url = config.get('gitlab_url', 'https://gitlab.com')
            project_path = config.get('project_path', '')
            
            url = f"{gitlab_url}/api/v4/projects/{project_path}/pipeline"
            
            headers = {
                'PRIVATE-TOKEN': token,
                'Content-Type': 'application/json'
            }
            
            payload = {
                'ref': config.get('branch', 'main'),
                'variables': config.get('variables', [])
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=headers) as response:
                    if response.status == 201:
                        logger.info(f"GitLab CI pipeline triggered for project {project_id}")
                        return {'success': True, 'provider': 'gitlab_ci'}
                    else:
                        return {'success': False, 'error': f'Status: {response.status}'}
        
        except Exception as e:
            logger.error(f"Failed to trigger GitLab CI: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _trigger_jenkins(self, project_id: int, config: Dict[str, Any]) -> Dict[str, Any]:
        """Trigger Jenkins job."""
        try:
            jenkins_url = config.get('jenkins_url', '')
            job_name = config.get('job_name', '')
            username = config.get('username', '')
            api_token = config.get('api_token', '')
            
            url = f"{jenkins_url}/job/{job_name}/build"
            
            auth = aiohttp.BasicAuth(username, api_token)
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, auth=auth) as response:
                    if response.status in [200, 201]:
                        logger.info(f"Jenkins job triggered for project {project_id}")
                        return {'success': True, 'provider': 'jenkins'}
                    else:
                        return {'success': False, 'error': f'Status: {response.status}'}
        
        except Exception as e:
            logger.error(f"Failed to trigger Jenkins: {e}")
            return {'success': False, 'error': str(e)}


def create_webhook_tables(db_connection):
    """Create webhook and CI/CD related tables."""
    cursor = db_connection.cursor()
    
    # Webhooks table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS webhooks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            url TEXT NOT NULL,
            events TEXT NOT NULL,
            secret TEXT,
            headers TEXT,
            created_at TEXT NOT NULL,
            is_active INTEGER DEFAULT 1,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
    """)
    
    # Webhook logs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS webhook_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            webhook_id INTEGER NOT NULL,
            event TEXT NOT NULL,
            success INTEGER NOT NULL,
            delivered_at TEXT NOT NULL,
            FOREIGN KEY (webhook_id) REFERENCES webhooks(id) ON DELETE CASCADE
        )
    """)
    
    # CI/CD configs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cicd_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            provider TEXT NOT NULL,
            config TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            UNIQUE(project_id)
        )
    """)
    
    db_connection.commit()
    logger.info("Webhook and CI/CD tables created/verified")

# Made with Bob
