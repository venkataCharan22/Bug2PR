"""Export service for generating PDF and Markdown reports."""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path
import json

logger = logging.getLogger(__name__)


class ExportService:
    """Service for exporting analysis reports in various formats."""
    
    def __init__(self):
        self.export_dir = Path("exports")
        self.export_dir.mkdir(exist_ok=True)
    
    def export_to_markdown(self, report_data: Dict[str, Any], project_name: str) -> str:
        """Export analysis report to Markdown format."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"{project_name}_{timestamp}_report.md"
        filepath = self.export_dir / filename
        
        markdown_content = self._generate_markdown_report(report_data, project_name)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        
        logger.info(f"Exported Markdown report to {filepath}")
        return str(filepath)
    
    def _generate_markdown_report(self, report_data: Dict[str, Any], project_name: str) -> str:
        """Generate Markdown formatted report."""
        md = []
        
        # Header
        md.append(f"# 🔍 Code Analysis Report: {project_name}")
        md.append(f"\n**Generated:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}\n")
        md.append("---\n")
        
        # Executive Summary
        md.append("## 📊 Executive Summary\n")
        summary = report_data.get('summary', {})
        md.append(f"- **Overall Score:** {summary.get('overall_score', 'N/A')}/100")
        md.append(f"- **Total Issues:** {summary.get('total_issues', 0)}")
        md.append(f"- **Critical Issues:** {summary.get('critical_issues', 0)}")
        md.append(f"- **High Priority Issues:** {summary.get('high_issues', 0)}")
        md.append(f"- **Code Quality:** {summary.get('quality_rating', 'N/A')}\n")
        
        # Project Metrics
        md.append("## 📈 Project Metrics\n")
        metrics = report_data.get('metrics', {})
        md.append(f"- **Total Files:** {metrics.get('total_files', 0)}")
        md.append(f"- **Total Lines of Code:** {metrics.get('total_lines', 0):,}")
        md.append(f"- **Languages:** {', '.join(metrics.get('languages', []))}")
        md.append(f"- **Functions:** {metrics.get('functions', 0)}")
        md.append(f"- **Classes:** {metrics.get('classes', 0)}\n")
        
        # Issues Breakdown
        md.append("## 🐛 Issues Breakdown\n")
        issues = report_data.get('issues', [])
        
        if issues:
            # Group by severity
            by_severity = {}
            for issue in issues:
                severity = issue.get('severity', 'unknown')
                if severity not in by_severity:
                    by_severity[severity] = []
                by_severity[severity].append(issue)
            
            for severity in ['critical', 'high', 'medium', 'low']:
                if severity in by_severity:
                    md.append(f"\n### {severity.upper()} Priority ({len(by_severity[severity])} issues)\n")
                    for issue in by_severity[severity][:10]:  # Limit to top 10
                        md.append(f"- **{issue.get('type', 'Unknown')}** in `{issue.get('file', 'N/A')}`:{issue.get('line', 'N/A')}")
                        md.append(f"  - {issue.get('message', 'No description')}")
                        if issue.get('suggestion'):
                            md.append(f"  - 💡 **Fix:** {issue['suggestion']}")
                        md.append("")
        else:
            md.append("✅ No issues found!\n")
        
        # Security Analysis
        if 'security' in report_data:
            md.append("## 🔒 Security Analysis\n")
            security = report_data['security']
            md.append(f"- **Security Score:** {security.get('score', 'N/A')}/100")
            md.append(f"- **Vulnerabilities Found:** {security.get('vulnerabilities', 0)}")
            
            if security.get('findings'):
                md.append("\n### Security Findings\n")
                for finding in security['findings'][:5]:
                    md.append(f"- **{finding.get('type')}:** {finding.get('description')}")
                md.append("")
        
        # Code Quality
        if 'code_quality' in report_data:
            md.append("## ✨ Code Quality\n")
            quality = report_data['code_quality']
            md.append(f"- **Maintainability Score:** {quality.get('maintainability', 'N/A')}/100")
            md.append(f"- **Complexity Score:** {quality.get('complexity', 'N/A')}/100")
            md.append(f"- **Documentation Coverage:** {quality.get('documentation', 'N/A')}%\n")
        
        # Recommendations
        if 'recommendations' in report_data:
            md.append("## 💡 Recommendations\n")
            for i, rec in enumerate(report_data['recommendations'], 1):
                md.append(f"{i}. {rec}")
            md.append("")
        
        # Trends (if available)
        if 'trends' in report_data:
            md.append("## 📉 Trends\n")
            trends = report_data['trends']
            for metric, trend in trends.items():
                direction = trend.get('direction', 'stable')
                emoji = '📈' if direction == 'increasing' else '📉' if direction == 'decreasing' else '➡️'
                md.append(f"- {emoji} **{metric}:** {direction} ({trend.get('change_percent', 0):.1f}%)")
            md.append("")
        
        # Footer
        md.append("---")
        md.append("\n*Generated by AI Debugging Copilot*")
        
        return '\n'.join(md)
    
    def export_to_pdf(self, report_data: Dict[str, Any], project_name: str) -> str:
        """Export analysis report to PDF format."""
        # First generate HTML
        html_content = self._generate_html_report(report_data, project_name)
        
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        html_filename = f"{project_name}_{timestamp}_report.html"
        html_filepath = self.export_dir / html_filename
        
        with open(html_filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"Exported HTML report to {html_filepath}")
        
        # Note: For actual PDF generation, you would use a library like weasyprint or pdfkit
        # For now, we'll return the HTML file path
        return str(html_filepath)
    
    def _generate_html_report(self, report_data: Dict[str, Any], project_name: str) -> str:
        """Generate HTML formatted report."""
        summary = report_data.get('summary', {})
        metrics = report_data.get('metrics', {})
        issues = report_data.get('issues', [])
        
        html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Code Analysis Report - {project_name}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .container {{
            background: white;
            padding: 40px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #34495e;
            margin-top: 30px;
            border-left: 4px solid #3498db;
            padding-left: 15px;
        }}
        .metric-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }}
        .metric-card {{
            background: #ecf0f1;
            padding: 20px;
            border-radius: 6px;
            text-align: center;
        }}
        .metric-value {{
            font-size: 2em;
            font-weight: bold;
            color: #3498db;
        }}
        .metric-label {{
            color: #7f8c8d;
            font-size: 0.9em;
            margin-top: 5px;
        }}
        .issue {{
            background: #fff;
            border-left: 4px solid #e74c3c;
            padding: 15px;
            margin: 10px 0;
            border-radius: 4px;
        }}
        .issue.critical {{ border-left-color: #c0392b; background: #fadbd8; }}
        .issue.high {{ border-left-color: #e74c3c; background: #f9ebea; }}
        .issue.medium {{ border-left-color: #f39c12; background: #fef5e7; }}
        .issue.low {{ border-left-color: #3498db; background: #ebf5fb; }}
        .issue-header {{
            font-weight: bold;
            color: #2c3e50;
        }}
        .issue-location {{
            color: #7f8c8d;
            font-size: 0.9em;
        }}
        .suggestion {{
            background: #d5f4e6;
            padding: 10px;
            margin-top: 10px;
            border-radius: 4px;
            border-left: 3px solid #27ae60;
        }}
        .footer {{
            margin-top: 40px;
            text-align: center;
            color: #95a5a6;
            font-size: 0.9em;
        }}
        .score {{
            font-size: 3em;
            font-weight: bold;
            text-align: center;
            margin: 20px 0;
        }}
        .score.excellent {{ color: #27ae60; }}
        .score.good {{ color: #3498db; }}
        .score.fair {{ color: #f39c12; }}
        .score.poor {{ color: #e74c3c; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🔍 Code Analysis Report: {project_name}</h1>
        <p><strong>Generated:</strong> {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}</p>
        
        <h2>📊 Executive Summary</h2>
        <div class="score {'excellent' if summary.get('overall_score', 0) >= 90 else 'good' if summary.get('overall_score', 0) >= 75 else 'fair' if summary.get('overall_score', 0) >= 60 else 'poor'}">
            {summary.get('overall_score', 'N/A')}/100
        </div>
        
        <div class="metric-grid">
            <div class="metric-card">
                <div class="metric-value">{summary.get('total_issues', 0)}</div>
                <div class="metric-label">Total Issues</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{summary.get('critical_issues', 0)}</div>
                <div class="metric-label">Critical</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{summary.get('high_issues', 0)}</div>
                <div class="metric-label">High Priority</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{metrics.get('total_files', 0)}</div>
                <div class="metric-label">Files Analyzed</div>
            </div>
        </div>
        
        <h2>🐛 Issues Found</h2>
"""
        
        # Add issues
        if issues:
            for issue in issues[:20]:  # Limit to top 20
                severity = issue.get('severity', 'low')
                html += f"""
        <div class="issue {severity}">
            <div class="issue-header">{issue.get('type', 'Unknown Issue')}</div>
            <div class="issue-location">📁 {issue.get('file', 'N/A')} : Line {issue.get('line', 'N/A')}</div>
            <p>{issue.get('message', 'No description available')}</p>
"""
                if issue.get('suggestion'):
                    html += f"""
            <div class="suggestion">
                💡 <strong>Suggestion:</strong> {issue['suggestion']}
            </div>
"""
                html += "        </div>\n"
        else:
            html += "        <p>✅ No issues found! Great job!</p>\n"
        
        html += """
        <div class="footer">
            <p>Generated by AI Debugging Copilot</p>
        </div>
    </div>
</body>
</html>
"""
        
        return html
    
    def export_to_json(self, report_data: Dict[str, Any], project_name: str) -> str:
        """Export analysis report to JSON format."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"{project_name}_{timestamp}_report.json"
        filepath = self.export_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Exported JSON report to {filepath}")
        return str(filepath)
    
    def export_to_csv(self, issues: List[Dict[str, Any]], project_name: str) -> str:
        """Export issues list to CSV format."""
        import csv
        
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"{project_name}_{timestamp}_issues.csv"
        filepath = self.export_dir / filename
        
        if not issues:
            return ""
        
        fieldnames = ['severity', 'type', 'file', 'line', 'message', 'suggestion', 'category']
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for issue in issues:
                writer.writerow({
                    'severity': issue.get('severity', ''),
                    'type': issue.get('type', ''),
                    'file': issue.get('file', ''),
                    'line': issue.get('line', ''),
                    'message': issue.get('message', ''),
                    'suggestion': issue.get('suggestion', ''),
                    'category': issue.get('category', '')
                })
        
        logger.info(f"Exported CSV report to {filepath}")
        return str(filepath)


# Singleton instance
_export_service = None

def get_export_service() -> ExportService:
    """Get or create the export service instance."""
    global _export_service
    if _export_service is None:
        _export_service = ExportService()
    return _export_service

# Made with Bob
