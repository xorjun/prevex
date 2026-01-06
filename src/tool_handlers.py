"""
Tool Action Handlers
Separates tool-specific pattern matching and invocation logic from agent orchestration.
"""

import re
import ast
import logging
from typing import Dict, Optional, Any
from llama_index.core.tools import FunctionTool

logger = logging.getLogger(__name__)


class ToolActionHandler:
    """Handles pattern matching and invocation for registered tools."""
    
    def __init__(self, tools: Dict[str, FunctionTool]):
        self.tools = tools
    
    def handle_cve_search(self, query: str) -> Optional[str]:
        """Handle CVE search queries."""
        if not ("search" in query.lower() or "find cve for" in query.lower() or "cve for" in query.lower()):
            return None
        if "cve" not in query.lower() or "get_cves" not in self.tools:
            return None
        
        # Extract keywords
        keyword_match = re.search(r'(?:for|about|related to)[:\s]+(.+)', query, re.IGNORECASE)
        if keyword_match:
            keywords = keyword_match.group(1).strip()
        else:
            keyword_match = re.search(r'(?:search|find).*?cve.*?[:\s]+(.+)', query, re.IGNORECASE)
            if keyword_match:
                keywords = keyword_match.group(1).strip()
            else:
                keywords = query
        
        if not keywords or len(keywords) <= 3:
            return None
        
        # Invoke tool
        tool = self.tools["get_cves"]
        cve_results = tool.fn(keywords=keywords)
        
        # Parse and format results
        try:
            cve_list = ast.literal_eval(cve_results)
            if cve_list and isinstance(cve_list, list):
                result = f"Found {len(cve_list)} CVE(s) for '{keywords}':\n\n"
                for idx, cve_data in enumerate(cve_list[:5], 1):
                    source = cve_data.get('_source', {})
                    cve_id = source.get('cve_id', 'Unknown')
                    desc = source.get('description', 'No description')
                    severity = source.get('severity', 'Unknown')
                    cvss = source.get('cvss_score', 'N/A')
                    
                    result += f"{idx}. **{cve_id}** (Severity: {severity}, CVSS: {cvss})\n"
                    result += f"   {desc}\n\n"
                
                if len(cve_list) > 5:
                    result += f"... and {len(cve_list) - 5} more CVEs found."
                return result
            else:
                return f"No CVEs found for keywords: '{keywords}'"
        except Exception as e:
            logger.warning(f"Failed to parse CVE results: {e}")
            # Fallback: extract CVE IDs with regex
            cve_pattern = r'CVE-\d{4}-\d+'
            found_cves = re.findall(cve_pattern, str(cve_results))
            
            if found_cves:
                unique_cves = list(set(found_cves))[:5]
                return f"Found {len(found_cves)} CVE(s) for '{keywords}': {', '.join(unique_cves)}"
            else:
                return f"No CVEs found for keywords: '{keywords}'"
    
    def handle_cve_extraction(self, query: str) -> Optional[str]:
        """Handle CVE ID extraction queries."""
        if not ("extract" in query.lower() and "cve" in query.lower()):
            return None
        if "extract_cve_ids" not in self.tools:
            return None
        
        # Extract text to search
        text_match = re.search(r'(?:from|in)[:\s]+["\']?([^"\']+)["\']?', query, re.IGNORECASE)
        if text_match:
            text = text_match.group(1)
        else:
            text_match = re.search(r'(?:extract|find).*?cve.*?[:\s]+(.+)', query, re.IGNORECASE)
            if text_match:
                text = text_match.group(1)
            else:
                text = query
        
        if not text:
            return None
        
        # Invoke tool
        tool = self.tools["extract_cve_ids"]
        cve_ids = tool.fn(text=text.strip())
        
        if cve_ids:
            return f"Found CVE IDs: {', '.join(cve_ids)}"
        else:
            return "No CVE IDs found in the provided text."
    
    def handle_multiply(self, query: str) -> Optional[str]:
        """Handle multiplication queries."""
        if "multiply" not in self.tools:
            return None
        
        multiply_patterns = [
            r'multiply\s+(\d+)\s+(?:and|by|with)\s+(\d+)',
            r'(\d+)\s+(?:times|x|\*)\s+(\d+)',
            r'what\s+is\s+(\d+)\s+(?:times|multiplied by|\*)\s+(\d+)',
        ]
        
        for pattern in multiply_patterns:
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                a, b = int(match.group(1)), int(match.group(2))
                tool = self.tools["multiply"]
                product = tool.fn(a=a, b=b)
                return f"{a} × {b} = {product}"
        
        return None
    
    def handle_subtract(self, query: str) -> Optional[str]:
        """Handle subtraction queries."""
        if "subtract" not in self.tools:
            return None
        
        subtract_patterns = [
            r'subtract\s+(\d+)\s+from\s+(\d+)',
            r'(\d+)\s+(?:minus|-)\s+(\d+)',
            r'what\s+is\s+(\d+)\s+(?:minus|-)\s+(\d+)',
        ]
        
        for pattern in subtract_patterns:
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                if "from" in pattern:
                    b, a = int(match.group(1)), int(match.group(2))
                else:
                    a, b = int(match.group(1)), int(match.group(2))
                
                tool = self.tools["subtract"]
                difference = tool.fn(a=a, b=b)
                return f"{a} - {b} = {difference}"
        
        return None
    
    def handle_square(self, query: str) -> Optional[str]:
        """Handle squaring queries using custom tool."""
        if "my_custom_tool" not in self.tools:
            return None
        
        square_patterns = [
            r'square\s+(\d+)',
            r'(\d+)\s+squared',
            r'what\s+is\s+(\d+)\s+squared',
        ]
        
        for pattern in square_patterns:
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                x = int(match.group(1))
                tool = self.tools["my_custom_tool"]
                squared = tool.fn(x=x)
                return f"{x}² = {squared}"
        
        return None
    
    def handle_version_comparison(self, query: str) -> Optional[str]:
        """Handle version comparison queries."""
        if "version_is_newer" not in self.tools:
            return None
        
        # Extract version numbers
        version_numbers = re.findall(r'\b([0-9]+(?:\.[0-9]+)+)\b', query)
        
        if len(version_numbers) < 2:
            return None
        
        v1, v2 = version_numbers[0], version_numbers[1]
        
        # Determine which version is reference and which is candidate
        if "newer" in query.lower():
            reference = v2  # the "than" version
            candidate = v1  # the first version mentioned
        elif "older" in query.lower():
            reference = v2
            candidate = v1
        else:
            reference = v1
            candidate = v2
        
        # Invoke tool
        tool = self.tools["version_is_newer"]
        is_newer = tool.fn(reference=reference, candidate=candidate)
        
        # Format response based on query type
        if "newer" in query.lower():
            if is_newer:
                return f"Yes, version {candidate} is newer than version {reference}."
            else:
                return f"No, version {candidate} is not newer than version {reference}."
        elif "older" in query.lower():
            if is_newer:
                return f"No, version {candidate} is not older than version {reference}."
            else:
                return f"Yes, version {candidate} is older than version {reference}."
        else:
            if is_newer:
                return f"Version {candidate} is newer than version {reference}."
            else:
                return f"Version {candidate} is not newer than version {reference}."
    
    def process_query(self, query: str) -> tuple[Optional[str], list[str]]:
        """
        Process a query through all registered handlers.
        
        Returns:
            tuple: (result_string, list_of_tool_names_called)
        """
        tool_calls = []
        
        # Try each handler in sequence
        handlers = [
            ("get_cves", self.handle_cve_search),
            ("extract_cve_ids", self.handle_cve_extraction),
            ("multiply", self.handle_multiply),
            ("subtract", self.handle_subtract),
            ("my_custom_tool", self.handle_square),
            ("version_is_newer", self.handle_version_comparison),
        ]
        
        for tool_name, handler in handlers:
            result = handler(query)
            if result is not None:
                # Determine which tool was actually called
                if tool_name in self.tools:
                    tool_calls.append(tool_name)
                return result, tool_calls
        
        return None, tool_calls
