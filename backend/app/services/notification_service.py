"""Notification service for Slack, Discord, and other platforms."""

import logging
from typing import Dict, List, Any, Optional
import json
from datetime import datetime
import aiohttp

logger = logging.getLogger(__name__)


class NotificationService:
    """Base class for notification services."""
    
    def __init__(self, config: Dict[str, str]):
        self.config = config
    
    async def send_notification(self, message: Dict[str, Any]) -> bool:
        """Send a notification."""
        raise NotImplementedError


class SlackNotification(NotificationService):
    """Slack notification integration."""
    
    def __init__(self, config: Dict[str, str]):
        super().__init__(config)
        self.webhook_url = config.get('slack_webhook_url', '')
        self.channel = config.get('slack_channel', '#general')
        self.username = config.get('slack_username', 'AI Debugging Copilot')
    
    async def send_notification(self, message: Dict[str, Any]) -> bool:
        """Send notification to Slack."""
        try:
            slack_message = self._format_slack_message(message)
            
            async with aiohttp.ClientSession() as session:
                async with session.post(self.webhook_url, json=slack_message) as response:
                    if response.status == 200:
                        logger.info("Slack notification sent successfully")
                        return True
                    else:
                        logger.error(f"Slack notification failed: {response.status}")
                        return False
        
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")
            return False
    
    def _format_slack_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Format message for Slack."""
        event_type = message.get('event_type', 'notification')
        
        if event_type == 'analysis_complete':
            return self._format_analysis_complete(message)
        elif event_type == 'critical_issue':
            return self._format_critical_issue(message)
        elif event_type == 'deployment':
            return self._format_deployment(message)
        else:
            return self._format_generic(message)
    
    def _format_analysis_complete(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Format analysis complete notification."""
        data = message.get('data', {})
        project_name = data.get('project_name', 'Unknown')
        total_issues = data.get('total_issues', 0)
        critical_issues = data.get('critical_issues', 0)
        score = data.get('score', 0)
        
        color = 'good' if score >= 80 else 'warning' if score >= 60 else 'danger'
        
        return {
            "channel": self.channel,
            "username": self.username,
            "icon_emoji": ":robot_face:",
            "attachments": [{
                "color": color,
                "title": f"✅ Analysis Complete: {project_name}",
                "fields": [
                    {"title": "Score", "value": f"{score}/100", "short": True},
                    {"title": "Total Issues", "value": str(total_issues), "short": True},
                    {"title": "Critical Issues", "value": str(critical_issues), "short": True},
                    {"title": "Status", "value": "Ready for Review", "short": True}
                ],
                "footer": "AI Debugging Copilot",
                "ts": int(datetime.utcnow().timestamp())
            }]
        }
    
    def _format_critical_issue(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Format critical issue notification."""
        data = message.get('data', {})
        
        return {
            "channel": self.channel,
            "username": self.username,
            "icon_emoji": ":rotating_light:",
            "attachments": [{
                "color": "danger",
                "title": f"🚨 Critical Issue Detected",
                "text": data.get('message', 'A critical issue was found'),
                "fields": [
                    {"title": "File", "value": data.get('file', 'N/A'), "short": True},
                    {"title": "Line", "value": str(data.get('line', 'N/A')), "short": True},
                    {"title": "Type", "value": data.get('type', 'Unknown'), "short": False}
                ],
                "footer": "AI Debugging Copilot",
                "ts": int(datetime.utcnow().timestamp())
            }]
        }
    
    def _format_deployment(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Format deployment notification."""
        data = message.get('data', {})
        status = data.get('status', 'unknown')
        
        color = 'good' if status == 'success' else 'danger'
        emoji = '🚀' if status == 'success' else '❌'
        
        return {
            "channel": self.channel,
            "username": self.username,
            "icon_emoji": ":rocket:",
            "attachments": [{
                "color": color,
                "title": f"{emoji} Deployment {status.title()}",
                "fields": [
                    {"title": "Environment", "value": data.get('environment', 'N/A'), "short": True},
                    {"title": "Version", "value": data.get('version', 'N/A'), "short": True}
                ],
                "footer": "AI Debugging Copilot",
                "ts": int(datetime.utcnow().timestamp())
            }]
        }
    
    def _format_generic(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Format generic notification."""
        return {
            "channel": self.channel,
            "username": self.username,
            "text": message.get('text', 'Notification from AI Debugging Copilot'),
            "icon_emoji": ":bell:"
        }


class DiscordNotification(NotificationService):
    """Discord notification integration."""
    
    def __init__(self, config: Dict[str, str]):
        super().__init__(config)
        self.webhook_url = config.get('discord_webhook_url', '')
    
    async def send_notification(self, message: Dict[str, Any]) -> bool:
        """Send notification to Discord."""
        try:
            discord_message = self._format_discord_message(message)
            
            async with aiohttp.ClientSession() as session:
                async with session.post(self.webhook_url, json=discord_message) as response:
                    if response.status in [200, 204]:
                        logger.info("Discord notification sent successfully")
                        return True
                    else:
                        logger.error(f"Discord notification failed: {response.status}")
                        return False
        
        except Exception as e:
            logger.error(f"Failed to send Discord notification: {e}")
            return False
    
    def _format_discord_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Format message for Discord."""
        event_type = message.get('event_type', 'notification')
        data = message.get('data', {})
        
        if event_type == 'analysis_complete':
            return self._format_analysis_complete(data)
        elif event_type == 'critical_issue':
            return self._format_critical_issue(data)
        else:
            return {"content": message.get('text', 'Notification from AI Debugging Copilot')}
    
    def _format_analysis_complete(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Format analysis complete notification for Discord."""
        project_name = data.get('project_name', 'Unknown')
        score = data.get('score', 0)
        total_issues = data.get('total_issues', 0)
        critical_issues = data.get('critical_issues', 0)
        
        color = 0x00ff00 if score >= 80 else 0xffaa00 if score >= 60 else 0xff0000
        
        return {
            "embeds": [{
                "title": f"✅ Analysis Complete: {project_name}",
                "color": color,
                "fields": [
                    {"name": "Score", "value": f"{score}/100", "inline": True},
                    {"name": "Total Issues", "value": str(total_issues), "inline": True},
                    {"name": "Critical Issues", "value": str(critical_issues), "inline": True}
                ],
                "footer": {"text": "AI Debugging Copilot"},
                "timestamp": datetime.utcnow().isoformat()
            }]
        }
    
    def _format_critical_issue(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Format critical issue notification for Discord."""
        return {
            "embeds": [{
                "title": "🚨 Critical Issue Detected",
                "description": data.get('message', 'A critical issue was found'),
                "color": 0xff0000,
                "fields": [
                    {"name": "File", "value": data.get('file', 'N/A'), "inline": True},
                    {"name": "Line", "value": str(data.get('line', 'N/A')), "inline": True},
                    {"name": "Type", "value": data.get('type', 'Unknown'), "inline": False}
                ],
                "footer": {"text": "AI Debugging Copilot"},
                "timestamp": datetime.utcnow().isoformat()
            }]
        }


class EmailNotification(NotificationService):
    """Email notification service."""
    
    def __init__(self, config: Dict[str, str]):
        super().__init__(config)
        self.smtp_host = config.get('smtp_host', '')
        self.smtp_port = int(config.get('smtp_port', 587))
        self.smtp_user = config.get('smtp_user', '')
        self.smtp_password = config.get('smtp_password', '')
        self.from_email = config.get('from_email', '')
    
    async def send_notification(self, message: Dict[str, Any]) -> bool:
        """Send email notification."""
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            to_email = message.get('to_email', '')
            subject = message.get('subject', 'Notification from AI Debugging Copilot')
            body = message.get('body', '')
            
            msg = MIMEMultipart()
            msg['From'] = self.from_email
            msg['To'] = to_email
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'html'))
            
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)
            
            logger.info(f"Email sent to {to_email}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False


class NotificationManager:
    """Manager for multiple notification services."""
    
    def __init__(self, db_connection):
        self.db = db_connection
        self.services: Dict[str, NotificationService] = {}
    
    def add_service(self, project_id: int, service_type: str, config: Dict[str, str]) -> bool:
        """Add a notification service for a project."""
        try:
            if service_type.lower() == 'slack':
                service = SlackNotification(config)
            elif service_type.lower() == 'discord':
                service = DiscordNotification(config)
            elif service_type.lower() == 'email':
                service = EmailNotification(config)
            else:
                logger.error(f"Unsupported service type: {service_type}")
                return False
            
            key = f"{project_id}_{service_type}"
            self.services[key] = service
            
            # Save to database
            cursor = self.db.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO notification_configs 
                (project_id, service_type, config, created_at)
                VALUES (?, ?, ?, ?)
            """, (project_id, service_type, json.dumps(config), datetime.utcnow().isoformat()))
            self.db.commit()
            
            logger.info(f"Added {service_type} notification for project {project_id}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to add notification service: {e}")
            return False
    
    async def send_to_project(self, project_id: int, message: Dict[str, Any]) -> Dict[str, Any]:
        """Send notification to all configured services for a project."""
        cursor = self.db.cursor()
        cursor.execute("""
            SELECT service_type, config FROM notification_configs
            WHERE project_id = ?
        """, (project_id,))
        
        results = {'sent': 0, 'failed': 0, 'services': []}
        
        for row in cursor.fetchall():
            service_type = row[0]
            key = f"{project_id}_{service_type}"
            
            if key not in self.services:
                config = json.loads(row[1])
                self.add_service(project_id, service_type, config)
            
            service = self.services.get(key)
            if service:
                success = await service.send_notification(message)
                if success:
                    results['sent'] += 1
                else:
                    results['failed'] += 1
                
                results['services'].append({
                    'type': service_type,
                    'success': success
                })
        
        return results
    
    async def notify_analysis_complete(self, project_id: int, project_name: str, 
                                      analysis_results: Dict[str, Any]) -> Dict[str, Any]:
        """Send analysis complete notification."""
        message = {
            'event_type': 'analysis_complete',
            'data': {
                'project_name': project_name,
                'score': analysis_results.get('score', 0),
                'total_issues': analysis_results.get('total_issues', 0),
                'critical_issues': analysis_results.get('critical_issues', 0)
            }
        }
        
        return await self.send_to_project(project_id, message)
    
    async def notify_critical_issue(self, project_id: int, issue: Dict[str, Any]) -> Dict[str, Any]:
        """Send critical issue notification."""
        message = {
            'event_type': 'critical_issue',
            'data': issue
        }
        
        return await self.send_to_project(project_id, message)


def create_notification_tables(db_connection):
    """Create notification configuration tables."""
    cursor = db_connection.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notification_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            service_type TEXT NOT NULL,
            config TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            UNIQUE(project_id, service_type)
        )
    """)
    
    db_connection.commit()
    logger.info("Notification tables created/verified")

# Made with Bob
