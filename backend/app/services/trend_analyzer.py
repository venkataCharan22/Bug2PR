"""Historical trend analysis for tracking code quality and issues over time."""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from collections import defaultdict
import json

logger = logging.getLogger(__name__)


class TrendAnalyzer:
    """Analyzes trends in code quality, issues, and metrics over time."""
    
    def __init__(self, db_connection):
        self.db = db_connection
    
    def record_analysis_snapshot(self, project_id: int, analysis_data: Dict[str, Any]) -> int:
        """Record a snapshot of analysis results for trend tracking."""
        cursor = self.db.cursor()
        
        snapshot = {
            'project_id': project_id,
            'timestamp': datetime.utcnow().isoformat(),
            'total_issues': analysis_data.get('total_issues', 0),
            'critical_issues': analysis_data.get('critical_issues', 0),
            'high_issues': analysis_data.get('high_issues', 0),
            'medium_issues': analysis_data.get('medium_issues', 0),
            'low_issues': analysis_data.get('low_issues', 0),
            'code_quality_score': analysis_data.get('code_quality_score', 0),
            'security_score': analysis_data.get('security_score', 0),
            'maintainability_score': analysis_data.get('maintainability_score', 0),
            'total_lines': analysis_data.get('total_lines', 0),
            'total_files': analysis_data.get('total_files', 0),
            'languages': json.dumps(analysis_data.get('languages', {})),
            'categories': json.dumps(analysis_data.get('categories', {}))
        }
        
        cursor.execute("""
            INSERT INTO analysis_snapshots (
                project_id, timestamp, total_issues, critical_issues, high_issues,
                medium_issues, low_issues, code_quality_score, security_score,
                maintainability_score, total_lines, total_files, languages, categories
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            snapshot['project_id'], snapshot['timestamp'], snapshot['total_issues'],
            snapshot['critical_issues'], snapshot['high_issues'], snapshot['medium_issues'],
            snapshot['low_issues'], snapshot['code_quality_score'], snapshot['security_score'],
            snapshot['maintainability_score'], snapshot['total_lines'], snapshot['total_files'],
            snapshot['languages'], snapshot['categories']
        ))
        
        self.db.commit()
        snapshot_id = cursor.lastrowid
        logger.info(f"Recorded analysis snapshot {snapshot_id} for project {project_id}")
        return snapshot_id
    
    def get_trend_data(self, project_id: int, days: int = 30) -> Dict[str, Any]:
        """Get trend data for the last N days."""
        cursor = self.db.cursor()
        cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        cursor.execute("""
            SELECT * FROM analysis_snapshots
            WHERE project_id = ? AND timestamp >= ?
            ORDER BY timestamp ASC
        """, (project_id, cutoff_date))
        
        snapshots = cursor.fetchall()
        
        if not snapshots:
            return {'error': 'No historical data available'}
        
        # Process snapshots into trend data
        trend_data = {
            'project_id': project_id,
            'period_days': days,
            'snapshots_count': len(snapshots),
            'timestamps': [],
            'metrics': {
                'total_issues': [],
                'critical_issues': [],
                'high_issues': [],
                'medium_issues': [],
                'low_issues': [],
                'code_quality_score': [],
                'security_score': [],
                'maintainability_score': [],
                'total_lines': [],
                'total_files': []
            },
            'trends': {},
            'insights': []
        }
        
        for snapshot in snapshots:
            trend_data['timestamps'].append(snapshot[2])  # timestamp
            trend_data['metrics']['total_issues'].append(snapshot[3])
            trend_data['metrics']['critical_issues'].append(snapshot[4])
            trend_data['metrics']['high_issues'].append(snapshot[5])
            trend_data['metrics']['medium_issues'].append(snapshot[6])
            trend_data['metrics']['low_issues'].append(snapshot[7])
            trend_data['metrics']['code_quality_score'].append(snapshot[8])
            trend_data['metrics']['security_score'].append(snapshot[9])
            trend_data['metrics']['maintainability_score'].append(snapshot[10])
            trend_data['metrics']['total_lines'].append(snapshot[11])
            trend_data['metrics']['total_files'].append(snapshot[12])
        
        # Calculate trends
        trend_data['trends'] = self._calculate_trends(trend_data['metrics'])
        
        # Generate insights
        trend_data['insights'] = self._generate_insights(trend_data)
        
        return trend_data
    
    def _calculate_trends(self, metrics: Dict[str, List]) -> Dict[str, Any]:
        """Calculate trend direction and percentage change."""
        trends = {}
        
        for metric_name, values in metrics.items():
            if len(values) < 2:
                trends[metric_name] = {'direction': 'stable', 'change_percent': 0}
                continue
            
            first_value = values[0] if values[0] != 0 else 1
            last_value = values[-1]
            
            change_percent = ((last_value - first_value) / first_value) * 100
            
            if abs(change_percent) < 5:
                direction = 'stable'
            elif change_percent > 0:
                direction = 'increasing'
            else:
                direction = 'decreasing'
            
            trends[metric_name] = {
                'direction': direction,
                'change_percent': round(change_percent, 2),
                'first_value': first_value,
                'last_value': last_value
            }
        
        return trends
    
    def _generate_insights(self, trend_data: Dict[str, Any]) -> List[str]:
        """Generate human-readable insights from trend data."""
        insights = []
        trends = trend_data['trends']
        
        # Issue trends
        if trends['total_issues']['direction'] == 'increasing':
            insights.append(
                f"⚠️ Total issues increased by {abs(trends['total_issues']['change_percent']):.1f}% "
                f"over the last {trend_data['period_days']} days"
            )
        elif trends['total_issues']['direction'] == 'decreasing':
            insights.append(
                f"✅ Total issues decreased by {abs(trends['total_issues']['change_percent']):.1f}% "
                f"over the last {trend_data['period_days']} days"
            )
        
        # Critical issues
        if trends['critical_issues']['last_value'] > 0:
            if trends['critical_issues']['direction'] == 'increasing':
                insights.append(
                    f"🚨 Critical issues are increasing - immediate attention required"
                )
            elif trends['critical_issues']['direction'] == 'decreasing':
                insights.append(
                    f"✅ Critical issues are being addressed effectively"
                )
        
        # Code quality
        if trends['code_quality_score']['direction'] == 'increasing':
            insights.append(
                f"📈 Code quality score improved by {trends['code_quality_score']['change_percent']:.1f}%"
            )
        elif trends['code_quality_score']['direction'] == 'decreasing':
            insights.append(
                f"📉 Code quality score declined by {abs(trends['code_quality_score']['change_percent']):.1f}%"
            )
        
        # Security
        if trends['security_score']['direction'] == 'decreasing':
            insights.append(
                f"🔒 Security score needs attention - declined by {abs(trends['security_score']['change_percent']):.1f}%"
            )
        
        # Codebase growth
        if trends['total_lines']['direction'] == 'increasing':
            growth = trends['total_lines']['change_percent']
            if growth > 20:
                insights.append(
                    f"📊 Codebase growing rapidly ({growth:.1f}%) - consider refactoring"
                )
        
        return insights
    
    def compare_periods(self, project_id: int, period1_days: int, period2_days: int) -> Dict[str, Any]:
        """Compare two time periods to identify changes."""
        period1_data = self.get_trend_data(project_id, period1_days)
        period2_data = self.get_trend_data(project_id, period2_days)
        
        if 'error' in period1_data or 'error' in period2_data:
            return {'error': 'Insufficient data for comparison'}
        
        comparison = {
            'period1': {
                'days': period1_days,
                'avg_issues': sum(period1_data['metrics']['total_issues']) / len(period1_data['metrics']['total_issues'])
            },
            'period2': {
                'days': period2_days,
                'avg_issues': sum(period2_data['metrics']['total_issues']) / len(period2_data['metrics']['total_issues'])
            },
            'changes': {}
        }
        
        # Calculate changes between periods
        for metric in ['total_issues', 'critical_issues', 'code_quality_score']:
            p1_avg = sum(period1_data['metrics'][metric]) / len(period1_data['metrics'][metric])
            p2_avg = sum(period2_data['metrics'][metric]) / len(period2_data['metrics'][metric])
            
            change = ((p2_avg - p1_avg) / p1_avg * 100) if p1_avg != 0 else 0
            
            comparison['changes'][metric] = {
                'period1_avg': round(p1_avg, 2),
                'period2_avg': round(p2_avg, 2),
                'change_percent': round(change, 2)
            }
        
        return comparison
    
    def get_issue_velocity(self, project_id: int, days: int = 30) -> Dict[str, Any]:
        """Calculate the rate of issue resolution vs creation."""
        cursor = self.db.cursor()
        cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        cursor.execute("""
            SELECT timestamp, total_issues FROM analysis_snapshots
            WHERE project_id = ? AND timestamp >= ?
            ORDER BY timestamp ASC
        """, (project_id, cutoff_date))
        
        snapshots = cursor.fetchall()
        
        if len(snapshots) < 2:
            return {'error': 'Insufficient data'}
        
        # Calculate velocity
        issues_created = 0
        issues_resolved = 0
        
        for i in range(1, len(snapshots)):
            prev_issues = snapshots[i-1][1]
            curr_issues = snapshots[i][1]
            
            if curr_issues > prev_issues:
                issues_created += (curr_issues - prev_issues)
            else:
                issues_resolved += (prev_issues - curr_issues)
        
        velocity = {
            'period_days': days,
            'issues_created': issues_created,
            'issues_resolved': issues_resolved,
            'net_change': issues_created - issues_resolved,
            'resolution_rate': round((issues_resolved / (issues_created + issues_resolved) * 100), 2) if (issues_created + issues_resolved) > 0 else 0,
            'avg_daily_created': round(issues_created / days, 2),
            'avg_daily_resolved': round(issues_resolved / days, 2)
        }
        
        # Add interpretation
        if velocity['net_change'] > 0:
            velocity['status'] = 'backlog_growing'
            velocity['message'] = f"Issue backlog is growing by {velocity['net_change']} issues"
        elif velocity['net_change'] < 0:
            velocity['status'] = 'backlog_shrinking'
            velocity['message'] = f"Issue backlog is shrinking by {abs(velocity['net_change'])} issues"
        else:
            velocity['status'] = 'balanced'
            velocity['message'] = "Issue creation and resolution are balanced"
        
        return velocity
    
    def get_hotspots(self, project_id: int, days: int = 30) -> List[Dict[str, Any]]:
        """Identify files or areas with recurring issues."""
        cursor = self.db.cursor()
        cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        # Get all issues from the period
        cursor.execute("""
            SELECT file_path, COUNT(*) as issue_count, 
                   GROUP_CONCAT(DISTINCT category) as categories
            FROM issues
            WHERE project_id = ? AND created_at >= ?
            GROUP BY file_path
            ORDER BY issue_count DESC
            LIMIT 10
        """, (project_id, cutoff_date))
        
        hotspots = []
        for row in cursor.fetchall():
            hotspots.append({
                'file_path': row[0],
                'issue_count': row[1],
                'categories': row[2].split(',') if row[2] else [],
                'severity': 'high' if row[1] > 10 else 'medium' if row[1] > 5 else 'low'
            })
        
        return hotspots


def create_snapshots_table(db_connection):
    """Create the analysis_snapshots table if it doesn't exist."""
    cursor = db_connection.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            total_issues INTEGER DEFAULT 0,
            critical_issues INTEGER DEFAULT 0,
            high_issues INTEGER DEFAULT 0,
            medium_issues INTEGER DEFAULT 0,
            low_issues INTEGER DEFAULT 0,
            code_quality_score REAL DEFAULT 0,
            security_score REAL DEFAULT 0,
            maintainability_score REAL DEFAULT 0,
            total_lines INTEGER DEFAULT 0,
            total_files INTEGER DEFAULT 0,
            languages TEXT,
            categories TEXT,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_snapshots_project_timestamp 
        ON analysis_snapshots(project_id, timestamp)
    """)
    
    db_connection.commit()
    logger.info("Analysis snapshots table created/verified")

# Made with Bob
