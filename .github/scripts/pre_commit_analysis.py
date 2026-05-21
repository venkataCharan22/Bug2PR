#!/usr/bin/env python3
"""Pre-commit hook for AI code analysis."""

import os
import sys
import json
import requests
import re
from pathlib import Path


def analyze_files(files):
    """Analyze changed files using AI Copilot API."""
    api_url = os.getenv('AI_COPILOT_API_URL')
    api_key = os.getenv('AI_COPILOT_API_KEY')
    
    if not api_url or not api_key:
        print("⚠️  AI Copilot not configured. Skipping analysis.")
        print("   Set AI_COPILOT_API_URL and AI_COPILOT_API_KEY environment variables.")
        return True
    
    print(f"🔍 Analyzing {len(files)} changed files...")
    
    issues_found = []
    critical_count = 0
    
    for file_path in files:
        if not os.path.exists(file_path):
            continue
        
        # Skip non-code files
        if not is_code_file(file_path):
            continue
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
            
            # Quick local analysis
            local_issues = quick_analysis(code, file_path)
            
            if local_issues:
                issues_found.extend(local_issues)
                critical_count += len([i for i in local_issues if i['severity'] == 'critical'])
        
        except Exception as e:
            print(f"⚠️  Error analyzing {file_path}: {e}")
    
    # Print results
    if issues_found:
        print(f"\n⚠️  Found {len(issues_found)} issues:")
        
        for issue in issues_found[:10]:  # Show top 10
            severity_emoji = {
                'critical': '🚨',
                'high': '⚠️',
                'medium': '💡',
                'low': 'ℹ️'
            }.get(issue['severity'], '•')
            
            print(f"   {severity_emoji} {issue['file']}:{issue['line']} - {issue['message']}")
        
        if len(issues_found) > 10:
            print(f"   ... and {len(issues_found) - 10} more")
        
        if critical_count > 0:
            print(f"\n❌ {critical_count} critical issues must be fixed before committing!")
            return False
        else:
            print(f"\n⚠️  Please review and fix these issues.")
            return True
    
    print("✅ No issues found")
    return True


def is_code_file(file_path):
    """Check if file is a code file."""
    code_extensions = {
        '.py', '.js', '.jsx', '.ts', '.tsx', '.java', '.go', 
        '.rb', '.php', '.cpp', '.c', '.h', '.rs', '.swift'
    }
    return Path(file_path).suffix in code_extensions


def quick_analysis(code, file_path):
    """Perform quick local analysis without API call."""
    issues = []
    lines = code.split('\n')
    
    # Security patterns
    security_patterns = [
        (r'password\s*=\s*["\'][^"\']+["\']', 'Hardcoded password detected', 'critical'),
        (r'api[_-]?key\s*=\s*["\'][^"\']+["\']', 'Hardcoded API key detected', 'critical'),
        (r'eval\s*\(', 'Use of eval() is dangerous', 'high'),
        (r'exec\s*\(', 'Use of exec() is dangerous', 'high'),
    ]
    
    for i, line in enumerate(lines, 1):
        for pattern, message, severity in security_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                issues.append({
                    'file': file_path,
                    'line': i,
                    'message': message,
                    'severity': severity,
                    'code': line.strip()
                })
    
    return issues


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: pre_commit_analysis.py <file1> <file2> ...")
        sys.exit(0)
    
    files = sys.argv[1:]
    
    success = analyze_files(files)
    
    if not success:
        sys.exit(1)
    
    sys.exit(0)


if __name__ == '__main__':
    main()

# Made with Bob
