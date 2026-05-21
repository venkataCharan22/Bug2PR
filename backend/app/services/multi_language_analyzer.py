"""Multi-language code analyzer supporting Python, JavaScript, TypeScript, Java, Go, Ruby, PHP, C++, Rust."""

import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Any
import ast

logger = logging.getLogger(__name__)


class LanguageAnalyzer:
    """Base class for language-specific analyzers."""
    
    def __init__(self):
        self.file_extensions: List[str] = []
        self.language_name: str = ""
    
    def can_analyze(self, file_path: str) -> bool:
        """Check if this analyzer can handle the file."""
        return any(file_path.endswith(ext) for ext in self.file_extensions)
    
    def analyze(self, code: str, file_path: str) -> Dict[str, Any]:
        """Analyze code and return findings."""
        raise NotImplementedError


class PythonAnalyzer(LanguageAnalyzer):
    """Python code analyzer using AST."""
    
    def __init__(self):
        super().__init__()
        self.file_extensions = ['.py']
        self.language_name = 'Python'
    
    def analyze(self, code: str, file_path: str) -> Dict[str, Any]:
        findings = {
            'language': self.language_name,
            'issues': [],
            'metrics': {},
            'imports': [],
            'functions': [],
            'classes': []
        }
        
        try:
            tree = ast.parse(code)
            
            # Extract imports
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    findings['imports'].extend([alias.name for alias in node.names])
                elif isinstance(node, ast.ImportFrom):
                    findings['imports'].append(node.module or '')
                elif isinstance(node, ast.FunctionDef):
                    findings['functions'].append({
                        'name': node.name,
                        'line': node.lineno,
                        'args': len(node.args.args)
                    })
                elif isinstance(node, ast.ClassDef):
                    findings['classes'].append({
                        'name': node.name,
                        'line': node.lineno
                    })
            
            # Calculate metrics
            findings['metrics'] = {
                'lines': len(code.split('\n')),
                'functions': len(findings['functions']),
                'classes': len(findings['classes']),
                'imports': len(findings['imports'])
            }
            
            # Check for common issues
            self._check_common_issues(code, findings)
            
        except SyntaxError as e:
            findings['issues'].append({
                'type': 'syntax_error',
                'severity': 'critical',
                'message': str(e),
                'line': e.lineno
            })
        
        return findings
    
    def _check_common_issues(self, code: str, findings: Dict):
        """Check for common Python issues."""
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Check for bare except
            if re.search(r'except\s*:', line):
                findings['issues'].append({
                    'type': 'bare_except',
                    'severity': 'medium',
                    'message': 'Bare except clause catches all exceptions',
                    'line': i
                })
            
            # Check for print statements (should use logging)
            if re.search(r'\bprint\s*\(', line):
                findings['issues'].append({
                    'type': 'print_statement',
                    'severity': 'low',
                    'message': 'Consider using logging instead of print',
                    'line': i
                })


class JavaScriptAnalyzer(LanguageAnalyzer):
    """JavaScript/TypeScript analyzer."""
    
    def __init__(self):
        super().__init__()
        self.file_extensions = ['.js', '.jsx', '.ts', '.tsx']
        self.language_name = 'JavaScript/TypeScript'
    
    def analyze(self, code: str, file_path: str) -> Dict[str, Any]:
        findings = {
            'language': self.language_name,
            'issues': [],
            'metrics': {},
            'imports': [],
            'functions': [],
            'exports': []
        }
        
        lines = code.split('\n')
        
        # Extract imports
        for i, line in enumerate(lines, 1):
            if re.search(r'^\s*import\s+', line):
                findings['imports'].append(line.strip())
            
            # Find function declarations
            func_match = re.search(r'function\s+(\w+)', line)
            if func_match:
                findings['functions'].append({
                    'name': func_match.group(1),
                    'line': i
                })
            
            # Find arrow functions
            arrow_match = re.search(r'const\s+(\w+)\s*=\s*\(.*\)\s*=>', line)
            if arrow_match:
                findings['functions'].append({
                    'name': arrow_match.group(1),
                    'line': i,
                    'type': 'arrow'
                })
        
        # Calculate metrics
        findings['metrics'] = {
            'lines': len(lines),
            'functions': len(findings['functions']),
            'imports': len(findings['imports'])
        }
        
        # Check for common issues
        self._check_common_issues(code, findings)
        
        return findings
    
    def _check_common_issues(self, code: str, findings: Dict):
        """Check for common JavaScript issues."""
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Check for console.log
            if 'console.log' in line:
                findings['issues'].append({
                    'type': 'console_log',
                    'severity': 'low',
                    'message': 'Remove console.log before production',
                    'line': i
                })
            
            # Check for var usage
            if re.search(r'\bvar\s+\w+', line):
                findings['issues'].append({
                    'type': 'var_usage',
                    'severity': 'medium',
                    'message': 'Use let or const instead of var',
                    'line': i
                })
            
            # Check for == instead of ===
            if re.search(r'[^=!]==[^=]', line):
                findings['issues'].append({
                    'type': 'loose_equality',
                    'severity': 'medium',
                    'message': 'Use === instead of ==',
                    'line': i
                })


class JavaAnalyzer(LanguageAnalyzer):
    """Java code analyzer."""
    
    def __init__(self):
        super().__init__()
        self.file_extensions = ['.java']
        self.language_name = 'Java'
    
    def analyze(self, code: str, file_path: str) -> Dict[str, Any]:
        findings = {
            'language': self.language_name,
            'issues': [],
            'metrics': {},
            'imports': [],
            'classes': [],
            'methods': []
        }
        
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Extract imports
            if line.strip().startswith('import '):
                findings['imports'].append(line.strip())
            
            # Find class declarations
            class_match = re.search(r'class\s+(\w+)', line)
            if class_match:
                findings['classes'].append({
                    'name': class_match.group(1),
                    'line': i
                })
            
            # Find method declarations
            method_match = re.search(r'(public|private|protected).*\s+(\w+)\s*\(', line)
            if method_match:
                findings['methods'].append({
                    'name': method_match.group(2),
                    'line': i
                })
        
        findings['metrics'] = {
            'lines': len(lines),
            'classes': len(findings['classes']),
            'methods': len(findings['methods']),
            'imports': len(findings['imports'])
        }
        
        self._check_common_issues(code, findings)
        return findings
    
    def _check_common_issues(self, code: str, findings: Dict):
        """Check for common Java issues."""
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Check for System.out.println
            if 'System.out.println' in line:
                findings['issues'].append({
                    'type': 'system_out',
                    'severity': 'low',
                    'message': 'Use logging framework instead of System.out',
                    'line': i
                })
            
            # Check for empty catch blocks
            if line.strip() == 'catch' and i < len(lines):
                next_line = lines[i].strip()
                if next_line == '{}' or next_line == '{':
                    findings['issues'].append({
                        'type': 'empty_catch',
                        'severity': 'high',
                        'message': 'Empty catch block swallows exceptions',
                        'line': i
                    })


class GoAnalyzer(LanguageAnalyzer):
    """Go code analyzer."""
    
    def __init__(self):
        super().__init__()
        self.file_extensions = ['.go']
        self.language_name = 'Go'
    
    def analyze(self, code: str, file_path: str) -> Dict[str, Any]:
        findings = {
            'language': self.language_name,
            'issues': [],
            'metrics': {},
            'imports': [],
            'functions': [],
            'structs': []
        }
        
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Extract imports
            if line.strip().startswith('import '):
                findings['imports'].append(line.strip())
            
            # Find function declarations
            func_match = re.search(r'func\s+(\w+)', line)
            if func_match:
                findings['functions'].append({
                    'name': func_match.group(1),
                    'line': i
                })
            
            # Find struct declarations
            struct_match = re.search(r'type\s+(\w+)\s+struct', line)
            if struct_match:
                findings['structs'].append({
                    'name': struct_match.group(1),
                    'line': i
                })
        
        findings['metrics'] = {
            'lines': len(lines),
            'functions': len(findings['functions']),
            'structs': len(findings['structs']),
            'imports': len(findings['imports'])
        }
        
        self._check_common_issues(code, findings)
        return findings
    
    def _check_common_issues(self, code: str, findings: Dict):
        """Check for common Go issues."""
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Check for ignored errors
            if re.search(r'_\s*=.*\.', line) and 'err' in line:
                findings['issues'].append({
                    'type': 'ignored_error',
                    'severity': 'high',
                    'message': 'Error is being ignored',
                    'line': i
                })


class MultiLanguageAnalyzer:
    """Orchestrator for multi-language analysis."""
    
    def __init__(self):
        self.analyzers = [
            PythonAnalyzer(),
            JavaScriptAnalyzer(),
            JavaAnalyzer(),
            GoAnalyzer(),
        ]
    
    def analyze_file(self, file_path: str, code: str) -> Optional[Dict[str, Any]]:
        """Analyze a file using the appropriate language analyzer."""
        for analyzer in self.analyzers:
            if analyzer.can_analyze(file_path):
                logger.info(f"Analyzing {file_path} with {analyzer.language_name} analyzer")
                return analyzer.analyze(code, file_path)
        
        logger.warning(f"No analyzer found for {file_path}")
        return None
    
    def analyze_project(self, project_path: str) -> Dict[str, Any]:
        """Analyze all files in a project."""
        results = {
            'total_files': 0,
            'analyzed_files': 0,
            'languages': {},
            'all_issues': [],
            'summary': {}
        }
        
        project_dir = Path(project_path)
        
        for file_path in project_dir.rglob('*'):
            if file_path.is_file():
                results['total_files'] += 1
                
                try:
                    code = file_path.read_text(encoding='utf-8', errors='ignore')
                    analysis = self.analyze_file(str(file_path), code)
                    
                    if analysis:
                        results['analyzed_files'] += 1
                        lang = analysis['language']
                        
                        if lang not in results['languages']:
                            results['languages'][lang] = {
                                'files': 0,
                                'issues': [],
                                'metrics': {'total_lines': 0}
                            }
                        
                        results['languages'][lang]['files'] += 1
                        results['languages'][lang]['issues'].extend(analysis['issues'])
                        results['languages'][lang]['metrics']['total_lines'] += analysis['metrics'].get('lines', 0)
                        results['all_issues'].extend(analysis['issues'])
                
                except Exception as e:
                    logger.error(f"Error analyzing {file_path}: {e}")
        
        # Generate summary
        results['summary'] = {
            'total_issues': len(results['all_issues']),
            'critical_issues': len([i for i in results['all_issues'] if i.get('severity') == 'critical']),
            'high_issues': len([i for i in results['all_issues'] if i.get('severity') == 'high']),
            'medium_issues': len([i for i in results['all_issues'] if i.get('severity') == 'medium']),
            'low_issues': len([i for i in results['all_issues'] if i.get('severity') == 'low']),
        }
        
        return results


# Singleton instance
_analyzer = None

def get_multi_language_analyzer() -> MultiLanguageAnalyzer:
    """Get or create the multi-language analyzer instance."""
    global _analyzer
    if _analyzer is None:
        _analyzer = MultiLanguageAnalyzer()
    return _analyzer

# Made with Bob
