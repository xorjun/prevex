from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
from typing import Union
import uvicorn
import logging
import os
import re
import json

from src.agent import MCPAgent
from src.models import Recommendation, Component, CVEInfo, SeverityLevel, GeneralResponse

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="MCP LlamaIndex API", 
    description="API for Industrial Vulnerability Analysis Agent",
    version="1.0.0"
)

agent = MCPAgent()

class QueryRequest(BaseModel):
    """Validated query request with industrial safety constraints."""
    query: str = Field(
        ..., 
        min_length=1, 
        max_length=1000,
        description="User query for vulnerability analysis"
    )
    
    @field_validator('query')
    @classmethod
    def sanitize_query(cls, v):
        """Sanitize input to prevent injection attacks."""
        if not v or v.strip() == "":
            raise ValueError("Query cannot be empty")
        
        dangerous_patterns = [
            r'<script[^>]*>.*?</script>',  # XSS
            r'javascript:',  # JavaScript injection
            r'on\w+\s*=',  # Event handlers
            r'eval\s*\(',  # Eval injection
        ]
        
        for pattern in dangerous_patterns:
            if re.search(pattern, v, re.IGNORECASE):
                raise ValueError("Query contains potentially unsafe content")
        
        if len(re.findall(r'[^a-zA-Z0-9\s\-_.,?!:()\[\]{}]', v)) > 20:
            raise ValueError("Query contains too many special characters")
        
        return v.strip()
    
    class Config:
        schema_extra = {
            "example": {
                "query": "Find CVE for Hilscher netX"
            }
        }

class ToolRegistrationRequest(BaseModel):
    """Validated tool registration request."""
    file_path: str = Field(..., min_length=1, description="Path to Python file containing the tool")
    function_name: str = Field(..., min_length=1, max_length=100, description="Name of the function to register")
    
    @field_validator('file_path')
    @classmethod
    def validate_file_path(cls, v):
        """Validate file path for security."""
        if '..' in v or v.startswith('/'):
            raise ValueError("Invalid file path: potential directory traversal")
        if not v.endswith('.py'):
            raise ValueError("File must be a Python file (.py)")
        return v
    
    @field_validator('function_name')
    @classmethod
    def validate_function_name(cls, v):
        if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', v):
            raise ValueError("Invalid function name")
        return v

@app.get("/health")
async def health_check():
    return {"status": "healthy", "agent_initialized": agent.agent is not None}

@app.post("/analyze")
async def analyze(request: QueryRequest):
    """Analyze query for vulnerabilities."""
    if not request.query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    
    result = await agent.process_query(request.query)
    return result

@app.post("/analyze/structured", response_model=Union[Recommendation, GeneralResponse])
async def analyze_structured(request: QueryRequest):
    """Analyze vulnerabilities with structured Pydantic response."""
    if not request.query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    
    try:
        schema = Recommendation.model_json_schema()
        result = await agent.process_query_structured(request.query, schema)
        
        if result.get("status") == "error":
            error_detail = {
                "error": result.get('error'),
                "raw_response": result.get('raw_response', '')[:500],
                "extracted_text": result.get('extracted_text', '')[:300],
                "parse_error": result.get('parse_error', '')
            }
            raise HTTPException(
                status_code=500, 
                detail=f"LLM failed to generate structured output. Debug info: {json.dumps(error_detail, indent=2)}"
            )
        
        try:
            structured_data = result.get("structured_data", {})
            recommendation = Recommendation(**structured_data)
            return recommendation
        except Exception as validation_error:
            logger.error(f"Pydantic validation failed: {validation_error}")
            raise HTTPException(
                status_code=422,
                detail=f"LLM output failed Pydantic validation: {str(validation_error)}\nRaw output: {result.get('raw_response', '')[:200]}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in structured analysis: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@app.get("/tools")
async def list_tools(simple: bool = False):
    """List all registered tools."""
    tools = agent.get_tools_metadata()
    if simple:
        return {"tools": [{"name": t["name"], "description": t["description"]} for t in tools]}
    return {"tools": tools}

@app.post("/tools/register")
async def register_tool(request: ToolRegistrationRequest):
    """Register a tool from a file."""
    if not os.path.exists(request.file_path):
        raise HTTPException(status_code=404, detail=f"File not found: {request.file_path}")

    try:
        agent.register_dynamic_tool(request.file_path, request.function_name)
        return {"status": "success", "message": f"Tool '{request.function_name}' registered successfully"}
        
    except Exception as e:
        logger.error(f"Error registering tool: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/tools/{name}")
async def remove_tool(name: str):
    """Remove a tool by name."""
    if agent.remove_tool(name):
        return {"status": "success", "message": f"Tool '{name}' removed"}
    else:
        raise HTTPException(status_code=404, detail=f"Tool '{name}' not found")

def start():
    uvicorn.run("src.api:app", host="0.0.0.0", port=8000, reload=True)
