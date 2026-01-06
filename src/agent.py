import logging
import json
import os
import re
import importlib.util
import traceback
from typing import List, Optional, Dict, Any
from llama_index.llms.openai_like import OpenAILike
from llama_index.core.tools import FunctionTool
import instructor
from openai import OpenAI
from pydantic import BaseModel

from src.tools import get_cves, version_is_newer, extract_cve_ids
from src.tool_handlers import ToolActionHandler
from tools.extra_tools import my_custom_tool, multiply, subtract

logger = logging.getLogger(__name__)

CONFIG_FILE = "tools_config.json"

class MCPAgent:
    def __init__(self, api_base: str = "http://localhost:8080/v1", model: str = "llama3"):
        self.api_base = api_base
        self.model = model
        self.agent = None
        self.init_error = None
        self.tools: Dict[str, FunctionTool] = {}
        self.dynamic_tools_config = []
        self.removed_default_tools = []
        self.instructor_client = None
        self.tool_handler = None
        
        self._load_config()
        self._initialize_default_tools()
        self._load_dynamic_tools()
        self._initialize_agent()
        self._initialize_tool_handler()

    def _load_config(self):
        """Load tool configuration from file."""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    config = json.load(f)
                    self.dynamic_tools_config = config.get("dynamic_tools", [])
                    self.removed_default_tools = config.get("removed_default_tools", [])
            except Exception as e:
                logger.error(f"Failed to load config: {e}")

    def _save_config(self):
        """Save tool configuration to file."""
        try:
            config = {
                "dynamic_tools": self.dynamic_tools_config,
                "removed_default_tools": self.removed_default_tools
            }
            with open(CONFIG_FILE, "w") as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save config: {e}")

    def _initialize_default_tools(self):
        """Register the default tools."""
        defaults = [
            (get_cves, "get_cves"),
            (version_is_newer, "version_is_newer"),
            (extract_cve_ids, "extract_cve_ids"),
            (my_custom_tool, "my_custom_tool"),
            (multiply, "multiply"),
            (subtract, "subtract")
        ]
        
        for func, name in defaults:
            if name not in self.removed_default_tools:
                self.register_tool(func, name=name)

    def _load_dynamic_tools(self):
        """Load dynamic tools from config."""
        for tool_conf in self.dynamic_tools_config:
            try:
                self._load_tool_from_file(tool_conf["file_path"], tool_conf["function_name"])
            except Exception as e:
                logger.error(f"Failed to load dynamic tool {tool_conf['function_name']}: {e}")

    def _load_tool_from_file(self, file_path: str, function_name: str):
        """Helper to load a tool from a file path."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        spec = importlib.util.spec_from_file_location("dynamic_tool_module", file_path)
        if spec is None or spec.loader is None:
             raise ImportError(f"Could not load module from {file_path}")
             
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        func = getattr(module, function_name, None)
        if not func or not callable(func):
            raise ValueError(f"Function {function_name} not found or not callable")

        self.register_tool(func, name=function_name)

    def register_dynamic_tool(self, file_path: str, function_name: str):
        """Register a dynamic tool and persist it."""
        try:
            self._load_tool_from_file(file_path, function_name)
            
            # Update config if not already present
            exists = any(t["file_path"] == file_path and t["function_name"] == function_name 
                         for t in self.dynamic_tools_config)
            if not exists:
                self.dynamic_tools_config.append({
                    "file_path": file_path,
                    "function_name": function_name
                })
                self._save_config()
                
            return True
        except Exception as e:
            logger.error(f"Failed to register dynamic tool: {e}")
            raise

    def register_tool(self, func: callable, name: Optional[str] = None, description: Optional[str] = None):
        """Register a new tool."""
        try:
            tool = FunctionTool.from_defaults(fn=func, name=name, description=description)
            self.tools[tool.metadata.name] = tool
            
            if self.agent:
                self._initialize_agent()
            
            # Reinitialize tool handler with updated tools
            self._initialize_tool_handler()
            logger.info(f"Registered tool: {tool.metadata.name}")
        except Exception as e:
            logger.error(f"Failed to register tool: {e}")
            raise

    def remove_tool(self, name: str) -> bool:
        """Remove a tool by name."""
        if name in self.tools:
            del self.tools[name]
            
            self.dynamic_tools_config = [t for t in self.dynamic_tools_config if t["function_name"] != name]
            
            if name not in self.removed_default_tools:
                self.removed_default_tools.append(name)
            
            # Reinitialize tool handler with updated tools
            self._initialize_tool_handler()
            
            self._save_config()
            self._initialize_agent()
            return True
        return False

    def get_tools_metadata(self) -> List[Dict[str, Any]]:
        """Get metadata for all registered tools."""
        return [
            {
                "name": t.metadata.name,
                "description": t.metadata.description,
                "fn_schema": t.metadata.fn_schema.schema() if t.metadata.fn_schema else {}
            }
            for t in self.tools.values()
        ]

    def _initialize_agent(self):
        """Initialize or re-initialize the LlamaIndex agent."""
        try:
            self.llm = OpenAILike(
                model=self.model,
                api_key="fake",
                api_base=self.api_base,
                is_chat_model=True,
                is_function_calling_model=False,
                reuse_client=False,
                temperature=0.1,
                timeout=600.0,
                max_retries=3,
                max_tokens=2048,
            )

            openai_client = OpenAI(
                api_key="fake",
                base_url=self.api_base
            )
            self.instructor_client = instructor.from_openai(
                openai_client,
                mode=instructor.Mode.JSON
            )

            self.agent = True
            logger.info("Agent initialized successfully")
            self.init_error = None
        except Exception as e:
            logger.error(f"Failed to initialize agent: {e}")
            logger.error(traceback.format_exc())
            self.init_error = f"{type(e).__name__}: {str(e)}"
            self.agent = None
    
    def _initialize_tool_handler(self):
        """Initialize the tool action handler."""
        self.tool_handler = ToolActionHandler(self.tools)

    def _clean_response(self, content: str) -> str:
        """Clean special tokens and noise from model response."""
        patterns = [
            r'<\|[^|>]+\|>',  # Remove <|token|> patterns
            r'<\|[^>]+>',  # Remove malformed tokens
        ]
        
        for pattern in patterns:
            content = re.sub(pattern, '', content, flags=re.DOTALL)
        
        final_answer_match = re.search(r'assistant\s*final\s*(.+)', content, re.IGNORECASE | re.DOTALL)
        if final_answer_match:
            return final_answer_match.group(1).strip()
        
        # Check if response contains Chain-of-Thought reasoning patterns
        cot_indicators = ["The question:", "The user might", "Let's search", "We can respond", "We need to answer"]
        has_cot = any(ind in content for ind in cot_indicators)
        
        if has_cot:
            paragraphs = content.split('\n\n')
            reasoning_markers = [
                "The question", "The user", "Let's", "We can", "We should", "We need",
                "Thus,", "could be", "might be", "Or maybe", "Could say", "Provide concise"
            ]
            
            for paragraph in reversed(paragraphs):
                para_stripped = paragraph.strip()
                para_lower = para_stripped.lower()
                
                if any(marker.lower() in para_lower for marker in reasoning_markers):
                    continue
                
                if len(para_stripped) < 30:
                    continue
                
                return para_stripped
        
        cleaned = content.strip()
        cleaned = re.sub(r' +', ' ', cleaned)
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        
        return cleaned

    async def process_query(self, query: str) -> Dict[str, Any]:
        """Process a query using tool handlers and pattern matching."""
        if not self.agent:
            return {
                "error": "Agent not initialized", 
                "details": self.init_error or "Unknown error during initialization"
            }

        try:
            # Delegate to tool handler for pattern matching and tool invocation
            result, tool_calls = self.tool_handler.process_query(query)
            
            # If no tool matched, fall back to LLM
            if result is None:
                tool_desc = "\n".join([
                    f"- {name}: {tool.metadata.description}"
                    for name, tool in self.tools.items()
                ])
                
                prompt = f"""Answer this question: {query}

Available tools:
{tool_desc}

Provide a clear, concise answer."""
                
                response = await self.llm.acomplete(prompt)
                result = self._clean_response(str(response).strip())

            return {
                "status": "success",
                "result": result,
                "tool_calls": tool_calls,
            }

        except Exception as e:
            logger.error(f"Error processing query: {e}")
            logger.error(traceback.format_exc())
            return {
                "error": f"{type(e).__name__}: {str(e)}",
                "status": "error",
                "traceback": traceback.format_exc()
            }

    async def process_query_structured(self, query: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Force LLM to generate structured output using instructor library."""
        if not self.agent or not self.instructor_client:
            return {
                "error": "Agent not initialized", 
                "details": self.init_error or "Unknown error during initialization"
            }

        try:
            from src.models import Recommendation
            
            real_cve_data = None
            keywords = None
            
            if "get_cves" in self.tools:
                # Improved keyword extraction - capture full vendor/product names
                keyword_patterns = [
                    r'(?:analyze|about|for)\s+([A-Za-z0-9\s\-]+?)\s+(?:security|vulnerabilities?)',
                    r'([A-Za-z0-9]+(?:\s+[A-Za-z0-9]+)*)\s+(?:security|vulnerabilities?|CVE)',
                ]
                
                for pattern in keyword_patterns:
                    match = re.search(pattern, query, re.IGNORECASE)
                    if match:
                        keywords = match.group(1).strip()
                        # If keywords contain multiple words, take the first 2 (e.g., "Siemens PLCnext")
                        keyword_words = keywords.split()
                        if len(keyword_words) > 2:
                            keywords = ' '.join(keyword_words[:2])
                        break
                
                if not keywords:
                    words = [w for w in query.split() if len(w) > 3 and w.lower() not in ['analyze', 'find', 'search', 'show', 'security', 'vulnerabilities', 'firmware']]
                    keywords = ' '.join(words[:2])
                
                if keywords:
                    logger.info(f"Fetching REAL CVE data for keywords: {keywords}")
                    tool = self.tools["get_cves"]
                    real_cve_data = tool.fn(keywords=keywords)
                    logger.info(f"Retrieved CVE data (length: {len(real_cve_data) if real_cve_data else 0})")
            
            if real_cve_data and real_cve_data.strip():
                system_content = f"""You are a cybersecurity data formatter. Extract structured information from the CVE data below.

REAL CVE DATA:
{real_cve_data}

Extract and format as JSON with these exact fields:
- component_list: Array of component names (e.g., ["Siemens PLCnext Control", "Siemens PLCnext Engineer"])
- cve_list: Array of CVE IDs found (e.g., ["CVE-2024-23456", "CVE-2024-23457"])
- impact_of_vulnerability: Describe the security impact
- version_recommendation: State which versions to upgrade to
- recommendation_summary: Brief summary of what to do

IMPORTANT:
- Extract ONLY data from the CVE DATA above
- Do NOT use placeholder text like "..." or "…"
- Output ONLY valid JSON, no explanations"""
            else:
                system_content = """No CVE data found. Provide general security guidance as JSON with fields: component_list, cve_list, impact_of_vulnerability, version_recommendation, recommendation_summary."""
            
            try:
                response = self.instructor_client.chat.completions.create(
                    model=self.model,
                    response_model=Recommendation,
                    messages=[
                        {"role": "system", "content": system_content},
                        {"role": "user", "content": f"Extract data for: {query}. Output JSON only."}
                    ],
                    max_retries=3,
                    temperature=0.2  # Slightly higher for better generation
                )
                
                return {
                    "status": "success",
                    "structured_data": response.model_dump(),
                    "used_real_cve_data": bool(real_cve_data and real_cve_data.strip())
                }
            except Exception as e:
                logger.error(f"Instructor failed: {e}")
                return {
                    "status": "error",
                    "error": f"Instructor validation failed: {str(e)}",
                    "details": traceback.format_exc()
                }

        except Exception as e:
            logger.error(f"Error in structured query: {e}")
            logger.error(traceback.format_exc())
            return {
                "error": f"{type(e).__name__}: {str(e)}",
                "status": "error",
                "traceback": traceback.format_exc()
            }
