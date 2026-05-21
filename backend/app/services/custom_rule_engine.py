"""Custom rule engine for domain-specific bug detection."""

import logging
import re
import json
from typing import Dict, List, Any, Optional, Callable
from pathlib import Path
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)


@dataclass
class Rule:
    """Represents a custom detection rule."""
    id: str
    name: str
    description: str
    severity: str  # critical, high, medium, low
    category: str  # security, performance, maintainability, etc.
    pattern: str  # regex pattern or code pattern
    language: str  # python, javascript, java, go, all
    enabled: bool = True
    fix_suggestion: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return asdict(self)


class RuleEngine:
    """Engine for executing custom rules against code."""
    
    def __init__(self):
        self.rules: Dict[str, Rule] = {}
        self.load_default_rules()
    
    def load_default_rules(self):
        """Load default security and quality rules."""
        
        # Security rules
        self.add_rule(Rule(
            id="SEC001",
            name="Hardcoded Password",
            description="Detected hardcoded password in code",
            severity="critical",
            category="security",
            pattern=r'password\s*=\s*["\'][\w@#$%^&*]+["\']',
            language="all",
            fix_suggestion="Use environment variables or secure vaults for passwords"
        ))
        
        self.add_rule(Rule(
            id="SEC002",
            name="SQL Injection Risk",
            description="Potential SQL injection vulnerability",
            severity="critical",
            category="security",
            pattern=r'execute\s*\(\s*["\'].*\+.*["\']',
            language="all",
            fix_suggestion="Use parameterized queries or ORM"
        ))
        
        self.add_rule(Rule(
            id="SEC003",
            name="Hardcoded API Key",
            description="API key or token hardcoded in source",
            severity="critical",
            category="security",
            pattern=r'(api[_-]?key|token|secret)\s*=\s*["\'][a-zA-Z0-9]{20,}["\']',
            language="all",
            fix_suggestion="Store API keys in environment variables"
        ))
        
        self.add_rule(Rule(
            id="SEC004",
            name="Insecure Random",
            description="Using insecure random number generator",
            severity="high",
            category="security",
            pattern=r'Math\.random\(\)|random\.random\(\)',
            language="all",
            fix_suggestion="Use cryptographically secure random (crypto.randomBytes, secrets module)"
        ))
        
        # Performance rules
        self.add_rule(Rule(
            id="PERF001",
            name="Inefficient Loop",
            description="Nested loop with O(n²) complexity",
            severity="medium",
            category="performance",
            pattern=r'for\s+.*:\s*\n\s+for\s+.*:',
            language="python",
            fix_suggestion="Consider using hash maps or optimized algorithms"
        ))
        
        self.add_rule(Rule(
            id="PERF002",
            name="String Concatenation in Loop",
            description="String concatenation inside loop is inefficient",
            severity="medium",
            category="performance",
            pattern=r'for\s+.*:\s*\n\s+.*\+=\s*["\']',
            language="all",
            fix_suggestion="Use string builder or join() method"
        ))
        
        # Code quality rules
        self.add_rule(Rule(
            id="QUAL001",
            name="Long Function",
            description="Function exceeds recommended length",
            severity="low",
            category="maintainability",
            pattern=r'def\s+\w+.*:\s*\n(.*\n){50,}',
            language="python",
            fix_suggestion="Break down into smaller functions"
        ))
        
        self.add_rule(Rule(
            id="QUAL002",
            name="Magic Number",
            description="Magic number used without explanation",
            severity="low",
            category="maintainability",
            pattern=r'[^a-zA-Z_]\d{3,}[^a-zA-Z_]',
            language="all",
            fix_suggestion="Define as named constant"
        ))
        
        self.add_rule(Rule(
            id="QUAL003",
            name="TODO Comment",
            description="TODO comment found",
            severity="low",
            category="maintainability",
            pattern=r'#\s*TODO|//\s*TODO|/\*\s*TODO',
            language="all",
            fix_suggestion="Create a ticket and remove TODO"
        ))
        
        # Python-specific rules
        self.add_rule(Rule(
            id="PY001",
            name="Mutable Default Argument",
            description="Mutable default argument can cause bugs",
            severity="high",
            category="bugs",
            pattern=r'def\s+\w+\([^)]*=\s*\[\]',
            language="python",
            fix_suggestion="Use None as default and initialize inside function"
        ))
        
        self.add_rule(Rule(
            id="PY002",
            name="Bare Except",
            description="Bare except catches all exceptions",
            severity="medium",
            category="bugs",
            pattern=r'except\s*:',
            language="python",
            fix_suggestion="Catch specific exceptions"
        ))
        
        # JavaScript-specific rules
        self.add_rule(Rule(
            id="JS001",
            name="Var Usage",
            description="Using var instead of let/const",
            severity="medium",
            category="maintainability",
            pattern=r'\bvar\s+\w+',
            language="javascript",
            fix_suggestion="Use let or const instead of var"
        ))
        
        self.add_rule(Rule(
            id="JS002",
            name="Loose Equality",
            description="Using == instead of ===",
            severity="medium",
            category="bugs",
            pattern=r'[^=!]==[^=]',
            language="javascript",
            fix_suggestion="Use === for strict equality"
        ))
        
        logger.info(f"Loaded {len(self.rules)} default rules")
    
    def add_rule(self, rule: Rule):
        """Add a custom rule to the engine."""
        self.rules[rule.id] = rule
        logger.debug(f"Added rule: {rule.id} - {rule.name}")
    
    def remove_rule(self, rule_id: str) -> bool:
        """Remove a rule from the engine."""
        if rule_id in self.rules:
            del self.rules[rule_id]
            logger.info(f"Removed rule: {rule_id}")
            return True
        return False
    
    def enable_rule(self, rule_id: str):
        """Enable a rule."""
        if rule_id in self.rules:
            self.rules[rule_id].enabled = True
    
    def disable_rule(self, rule_id: str):
        """Disable a rule."""
        if rule_id in self.rules:
            self.rules[rule_id].enabled = False
    
    def get_rules_for_language(self, language: str) -> List[Rule]:
        """Get all enabled rules for a specific language."""
        return [
            rule for rule in self.rules.values()
            if rule.enabled and (rule.language == language or rule.language == "all")
        ]
    
    def analyze_code(self, code: str, file_path: str, language: str) -> List[Dict[str, Any]]:
        """Analyze code against all applicable rules."""
        findings = []
        rules = self.get_rules_for_language(language)
        
        lines = code.split('\n')
        
        for rule in rules:
            try:
                # Check each line
                for line_num, line in enumerate(lines, 1):
                    if re.search(rule.pattern, line, re.IGNORECASE):
                        findings.append({
                            'rule_id': rule.id,
                            'rule_name': rule.name,
                            'description': rule.description,
                            'severity': rule.severity,
                            'category': rule.category,
                            'line': line_num,
                            'file': file_path,
                            'code_snippet': line.strip(),
                            'fix_suggestion': rule.fix_suggestion
                        })
                
                # Check multi-line patterns
                if '\n' in rule.pattern:
                    matches = re.finditer(rule.pattern, code, re.MULTILINE)
                    for match in matches:
                        line_num = code[:match.start()].count('\n') + 1
                        findings.append({
                            'rule_id': rule.id,
                            'rule_name': rule.name,
                            'description': rule.description,
                            'severity': rule.severity,
                            'category': rule.category,
                            'line': line_num,
                            'file': file_path,
                            'code_snippet': match.group(0)[:100],
                            'fix_suggestion': rule.fix_suggestion
                        })
            
            except re.error as e:
                logger.error(f"Invalid regex in rule {rule.id}: {e}")
        
        return findings
    
    def analyze_project(self, project_path: str) -> Dict[str, Any]:
        """Analyze entire project with custom rules."""
        results = {
            'total_files_scanned': 0,
            'total_findings': 0,
            'findings_by_severity': {
                'critical': 0,
                'high': 0,
                'medium': 0,
                'low': 0
            },
            'findings_by_category': {},
            'all_findings': []
        }
        
        language_map = {
            '.py': 'python',
            '.js': 'javascript',
            '.jsx': 'javascript',
            '.ts': 'javascript',
            '.tsx': 'javascript',
            '.java': 'java',
            '.go': 'go',
            '.rb': 'ruby',
            '.php': 'php'
        }
        
        project_dir = Path(project_path)
        
        for file_path in project_dir.rglob('*'):
            if file_path.is_file() and file_path.suffix in language_map:
                results['total_files_scanned'] += 1
                
                try:
                    code = file_path.read_text(encoding='utf-8', errors='ignore')
                    language = language_map[file_path.suffix]
                    
                    findings = self.analyze_code(code, str(file_path), language)
                    
                    for finding in findings:
                        results['total_findings'] += 1
                        results['findings_by_severity'][finding['severity']] += 1
                        
                        category = finding['category']
                        if category not in results['findings_by_category']:
                            results['findings_by_category'][category] = 0
                        results['findings_by_category'][category] += 1
                        
                        results['all_findings'].append(finding)
                
                except Exception as e:
                    logger.error(f"Error analyzing {file_path}: {e}")
        
        return results
    
    def export_rules(self, file_path: str):
        """Export rules to JSON file."""
        rules_data = [rule.to_dict() for rule in self.rules.values()]
        with open(file_path, 'w') as f:
            json.dump(rules_data, f, indent=2)
        logger.info(f"Exported {len(rules_data)} rules to {file_path}")
    
    def import_rules(self, file_path: str):
        """Import rules from JSON file."""
        with open(file_path, 'r') as f:
            rules_data = json.load(f)
        
        for rule_dict in rules_data:
            rule = Rule(**rule_dict)
            self.add_rule(rule)
        
        logger.info(f"Imported {len(rules_data)} rules from {file_path}")


# Singleton instance
_rule_engine = None

def get_rule_engine() -> RuleEngine:
    """Get or create the rule engine instance."""
    global _rule_engine
    if _rule_engine is None:
        _rule_engine = RuleEngine()
    return _rule_engine

# Made with Bob
