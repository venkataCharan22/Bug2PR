#!/usr/bin/env python3
"""Script to run AI code analysis from CI/CD pipeline."""

import argparse
import json
import os
import sys
import time
import requests
from pathlib import Path


def run_analysis(api_url: str, api_key: str, project_id: str, analysis_type: str = 'full'):
    """Run code analysis via API."""
    print(f"🔍 Starting {analysis_type} analysis for project {project_id}...")
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # Trigger analysis
    response = requests.post(
        f"{api_url}/comprehensive/projects/{project_id}/full-analysis",
        headers=headers,
        json={'analysis_type': analysis_type},
        timeout=300
    )
    
    if response.status_code != 200:
        print(f"❌ Failed to start analysis: {response.status_code}")
        print(response.text)
        sys.exit(1)
    
    print("✅ Analysis started successfully")
    
    # Poll for results
    max_wait = 300  # 5 minutes
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        time.sleep(10)
        
        # Check analysis status
        status_response = requests.get(
            f"{api_url}/comprehensive/projects/{project_id}/analysis-report",
            headers=headers,
            timeout=30
        )
        
        if status_response.status_code == 200:
            report = status_response.json()
            
            if report.get('status') == 'completed':
                print("✅ Analysis completed")
                
                # Save report
                with open('analysis-report.json', 'w') as f:
                    json.dump(report, f, indent=2)
                
                # Print summary
                print(f"\n📊 Analysis Summary:")
                print(f"   Score: {report.get('score', 'N/A')}/100")
                print(f"   Total Issues: {report.get('total_issues', 0)}")
                print(f"   Critical: {report.get('critical_issues', 0)}")
                print(f"   High: {report.get('high_issues', 0)}")
                print(f"   Medium: {report.get('medium_issues', 0)}")
                print(f"   Low: {report.get('low_issues', 0)}")
                
                return report
            
            elif report.get('status') == 'failed':
                print(f"❌ Analysis failed: {report.get('error', 'Unknown error')}")
                sys.exit(1)
            
            else:
                print(f"⏳ Analysis in progress... ({report.get('progress', 0)}%)")
    
    print("❌ Analysis timeout")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description='Run AI code analysis')
    parser.add_argument('--api-url', required=True, help='API base URL')
    parser.add_argument('--api-key', required=True, help='API key')
    parser.add_argument('--project-id', required=True, help='Project ID')
    parser.add_argument('--analysis-type', default='full', help='Analysis type')
    
    args = parser.parse_args()
    
    run_analysis(args.api_url, args.api_key, args.project_id, args.analysis_type)


if __name__ == '__main__':
    main()

# Made with Bob
