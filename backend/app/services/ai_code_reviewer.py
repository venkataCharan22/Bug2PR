"""AI-powered code review service using LLM for intelligent suggestions."""

import logging
from typing import Dict, List, Any, Optional
import re

logger = logging.getLogger(__name__)


class AICodeReviewer:
    """AI-powered code reviewer that provides intelligent suggestions."""
    
    def __init__(self, llm_client=None):
        self.llm = llm_client
        self.review_categories = [
            'security', 'performance', 'maintainability', 
            'best_practices', 'documentation', 'testing'
        ]
    
    async def review_code(self, code: str, file_path: str, language: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """Perform comprehensive AI code review."""
        review = {
            'file_path': file_path,
            'language': language,
            'suggestions': [],
            'score': 0,
            'summary': ''
        }
        
        # Run multiple review passes
        review['suggestions'].extend(await self._security_review(code, language))
        review['suggestions'].extend(await self._performance_review(code, language))
        review['suggestions'].extend(await self._maintainability_review(code, language))
        review['suggestions'].extend(await self._best_practices_review(code, language))
        review['suggestions'].extend(await self._documentation_review(code, language))
        
        # Calculate overall score
        review['score'] = self._calculate_code_score(review['suggestions'])
        
        # Generate summary
        review['summary'] = self._generate_review_summary(review)
        
        return review
    
    async def _security_review(self, code: str, language: str) -> List[Dict[str, Any]]:
        """Review code for security issues."""
        suggestions = []
        lines = code.split('\n')
        
        security_patterns = {
            'hardcoded_secret': {
                'pattern': r'(password|secret|api[_-]?key|token)\s*=\s*["\'][^"\']+["\']',
                'severity': 'critical',
                'message': 'Hardcoded credentials detected',
                'suggestion': 'Use environment variables or secure vaults'
            },
            'sql_injection': {
                'pattern': r'(execute|query)\s*\([^)]*\+[^)]*\)',
                'severity': 'critical',
                'message': 'Potential SQL injection vulnerability',
                'suggestion': 'Use parameterized queries'
            },
            'eval_usage': {
                'pattern': r'\beval\s*\(',
                'severity': 'high',
                'message': 'Use of eval() is dangerous',
                'suggestion': 'Avoid eval(), use safer alternatives'
            },
            'insecure_random': {
                'pattern': r'(Math\.random|random\.random)\s*\(',
                'severity': 'medium',
                'message': 'Insecure random number generation',
                'suggestion': 'Use cryptographically secure random'
            }
        }
        
        for i, line in enumerate(lines, 1):
            for issue_type, pattern_info in security_patterns.items():
                if re.search(pattern_info['pattern'], line, re.IGNORECASE):
                    suggestions.append({
                        'category': 'security',
                        'type': issue_type,
                        'severity': pattern_info['severity'],
                        'line': i,
                        'message': pattern_info['message'],
                        'suggestion': pattern_info['suggestion'],
                        'code_snippet': line.strip()
                    })
        
        return suggestions
    
    async def _performance_review(self, code: str, language: str) -> List[Dict[str, Any]]:
        """Review code for performance issues."""
        suggestions = []
        lines = code.split('\n')
        
        # Check for nested loops
        for i, line in enumerate(lines, 1):
            if re.search(r'for\s+.*:', line) or re.search(r'while\s+.*:', line):
                # Check if next few lines have another loop
                for j in range(i, min(i + 10, len(lines))):
                    if re.search(r'for\s+.*:', lines[j]) or re.search(r'while\s+.*:', lines[j]):
                        suggestions.append({
                            'category': 'performance',
                            'type': 'nested_loop',
                            'severity': 'medium',
                            'line': i,
                            'message': 'Nested loop detected - O(n²) complexity',
                            'suggestion': 'Consider using hash maps or optimized algorithms',
                            'code_snippet': line.strip()
                        })
                        break
        
        # Check for string concatenation in loops
        in_loop = False
        for i, line in enumerate(lines, 1):
            if re.search(r'(for|while)\s+.*:', line):
                in_loop = True
            elif in_loop and re.search(r'\+=\s*["\']', line):
                suggestions.append({
                    'category': 'performance',
                    'type': 'string_concat_in_loop',
                    'severity': 'medium',
                    'line': i,
                    'message': 'String concatenation in loop is inefficient',
                    'suggestion': 'Use list and join() or StringBuilder',
                    'code_snippet': line.strip()
                })
            elif not line.strip().startswith(' ') and not line.strip().startswith('\t'):
                in_loop = False
        
        return suggestions
    
    async def _maintainability_review(self, code: str, language: str) -> List[Dict[str, Any]]:
        """Review code for maintainability issues."""
        suggestions = []
        lines = code.split('\n')
        
        # Check function length
        function_start = None
        function_name = None
        
        for i, line in enumerate(lines, 1):
            # Detect function start
            func_match = re.search(r'def\s+(\w+)|function\s+(\w+)', line)
            if func_match:
                if function_start and (i - function_start) > 50:
                    suggestions.append({
                        'category': 'maintainability',
                        'type': 'long_function',
                        'severity': 'low',
                        'line': function_start,
                        'message': f'Function {function_name} is too long ({i - function_start} lines)',
                        'suggestion': 'Break down into smaller functions',
                        'code_snippet': f'def {function_name}...'
                    })
                function_start = i
                function_name = func_match.group(1) or func_match.group(2)
        
        # Check for magic numbers
        for i, line in enumerate(lines, 1):
            magic_numbers = re.findall(r'[^a-zA-Z_]\d{3,}[^a-zA-Z_]', line)
            if magic_numbers and not line.strip().startswith('#'):
                suggestions.append({
                    'category': 'maintainability',
                    'type': 'magic_number',
                    'severity': 'low',
                    'line': i,
                    'message': 'Magic number found',
                    'suggestion': 'Define as named constant',
                    'code_snippet': line.strip()
                })
        
        # Check for TODO comments
        for i, line in enumerate(lines, 1):
            if re.search(r'(#|//|/\*)\s*TODO', line, re.IGNORECASE):
                suggestions.append({
                    'category': 'maintainability',
                    'type': 'todo_comment',
                    'severity': 'low',
                    'line': i,
                    'message': 'TODO comment found',
                    'suggestion': 'Create a ticket and remove TODO',
                    'code_snippet': line.strip()
                })
        
        return suggestions
    
    async def _best_practices_review(self, code: str, language: str) -> List[Dict[str, Any]]:
        """Review code for best practices violations."""
        suggestions = []
        lines = code.split('\n')
        
        if language == 'python':
            # Check for bare except
            for i, line in enumerate(lines, 1):
                if re.search(r'except\s*:', line):
                    suggestions.append({
                        'category': 'best_practices',
                        'type': 'bare_except',
                        'severity': 'medium',
                        'line': i,
                        'message': 'Bare except catches all exceptions',
                        'suggestion': 'Catch specific exceptions',
                        'code_snippet': line.strip()
                    })
            
            # Check for mutable default arguments
            for i, line in enumerate(lines, 1):
                if re.search(r'def\s+\w+\([^)]*=\s*(\[\]|\{\})', line):
                    suggestions.append({
                        'category': 'best_practices',
                        'type': 'mutable_default',
                        'severity': 'high',
                        'line': i,
                        'message': 'Mutable default argument',
                        'suggestion': 'Use None as default and initialize inside function',
                        'code_snippet': line.strip()
                    })
        
        elif language == 'javascript':
            # Check for var usage
            for i, line in enumerate(lines, 1):
                if re.search(r'\bvar\s+\w+', line):
                    suggestions.append({
                        'category': 'best_practices',
                        'type': 'var_usage',
                        'severity': 'medium',
                        'line': i,
                        'message': 'Using var instead of let/const',
                        'suggestion': 'Use let or const',
                        'code_snippet': line.strip()
                    })
            
            # Check for == instead of ===
            for i, line in enumerate(lines, 1):
                if re.search(r'[^=!]==[^=]', line):
                    suggestions.append({
                        'category': 'best_practices',
                        'type': 'loose_equality',
                        'severity': 'medium',
                        'line': i,
                        'message': 'Using == instead of ===',
                        'suggestion': 'Use === for strict equality',
                        'code_snippet': line.strip()
                    })
        
        return suggestions
    
    async def _documentation_review(self, code: str, language: str) -> List[Dict[str, Any]]:
        """Review code documentation."""
        suggestions = []
        lines = code.split('\n')
        
        # Check for undocumented functions
        for i, line in enumerate(lines, 1):
            func_match = re.search(r'(def|function)\s+(\w+)', line)
            if func_match:
                # Check if previous line has docstring/comment
                if i > 1:
                    prev_line = lines[i-2].strip()
                    if not (prev_line.startswith('"""') or prev_line.startswith('/*') or 
                           prev_line.startswith('#') or prev_line.startswith('//')):
                        suggestions.append({
                            'category': 'documentation',
                            'type': 'missing_docstring',
                            'severity': 'low',
                            'line': i,
                            'message': f'Function {func_match.group(2)} lacks documentation',
                            'suggestion': 'Add docstring explaining purpose, parameters, and return value',
                            'code_snippet': line.strip()
                        })
        
        return suggestions
    
    def _calculate_code_score(self, suggestions: List[Dict]) -> int:
        """Calculate overall code quality score (0-100)."""
        base_score = 100
        
        severity_penalties = {
            'critical': 15,
            'high': 10,
            'medium': 5,
            'low': 2
        }
        
        for suggestion in suggestions:
            penalty = severity_penalties.get(suggestion['severity'], 2)
            base_score -= penalty
        
        return max(0, base_score)
    
    def _generate_review_summary(self, review: Dict) -> str:
        """Generate human-readable review summary."""
        suggestions = review['suggestions']
        score = review['score']
        
        if score >= 90:
            quality = "Excellent"
            emoji = "🌟"
        elif score >= 75:
            quality = "Good"
            emoji = "✅"
        elif score >= 60:
            quality = "Fair"
            emoji = "⚠️"
        else:
            quality = "Needs Improvement"
            emoji = "🔴"
        
        critical_count = len([s for s in suggestions if s['severity'] == 'critical'])
        high_count = len([s for s in suggestions if s['severity'] == 'high'])
        
        summary = f"{emoji} Code Quality: {quality} (Score: {score}/100)\n"
        summary += f"Total Issues: {len(suggestions)}"
        
        if critical_count > 0:
            summary += f" | Critical: {critical_count}"
        if high_count > 0:
            summary += f" | High: {high_count}"
        
        return summary
    
    async def review_pull_request(self, changed_files: List[Dict[str, str]]) -> Dict[str, Any]:
        """Review all files in a pull request."""
        pr_review = {
            'total_files': len(changed_files),
            'files_reviewed': 0,
            'total_suggestions': 0,
            'overall_score': 0,
            'file_reviews': [],
            'summary': ''
        }
        
        total_score = 0
        
        for file_info in changed_files:
            file_path = file_info['path']
            code = file_info['content']
            language = self._detect_language(file_path)
            
            review = await self.review_code(code, file_path, language)
            pr_review['file_reviews'].append(review)
            pr_review['files_reviewed'] += 1
            pr_review['total_suggestions'] += len(review['suggestions'])
            total_score += review['score']
        
        pr_review['overall_score'] = round(total_score / len(changed_files)) if changed_files else 0
        pr_review['summary'] = self._generate_pr_summary(pr_review)
        
        return pr_review
    
    def _detect_language(self, file_path: str) -> str:
        """Detect programming language from file extension."""
        ext_map = {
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
        
        for ext, lang in ext_map.items():
            if file_path.endswith(ext):
                return lang
        
        return 'unknown'
    
    def _generate_pr_summary(self, pr_review: Dict) -> str:
        """Generate pull request review summary."""
        score = pr_review['overall_score']
        total_suggestions = pr_review['total_suggestions']
        
        if score >= 85:
            verdict = "✅ APPROVED - Excellent code quality"
        elif score >= 70:
            verdict = "✅ APPROVED with minor suggestions"
        elif score >= 60:
            verdict = "⚠️ CHANGES REQUESTED - Address issues before merging"
        else:
            verdict = "🔴 CHANGES REQUIRED - Significant issues found"
        
        summary = f"{verdict}\n\n"
        summary += f"Overall Score: {score}/100\n"
        summary += f"Files Reviewed: {pr_review['files_reviewed']}\n"
        summary += f"Total Suggestions: {total_suggestions}\n"
        
        return summary


# Singleton instance
_ai_reviewer = None

def get_ai_code_reviewer(llm_client=None) -> AICodeReviewer:
    """Get or create the AI code reviewer instance."""
    global _ai_reviewer
    if _ai_reviewer is None:
        _ai_reviewer = AICodeReviewer(llm_client)
    return _ai_reviewer

# Made with Bob
