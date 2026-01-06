from llama_index.core.bridge.pydantic import BaseModel, Field
from pydantic import field_validator, ConfigDict
from typing import List, Optional, Literal, Any
from enum import Enum
import re

class SeverityLevel(str, Enum):
    """Standardized severity levels for industrial safety."""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"
    UNKNOWN = "UNKNOWN"

class Component(BaseModel):
    """Validated component information for critical industrial systems."""
    component: str = Field(..., min_length=1, max_length=200, description="The name of the component")
    identifier: str = Field(..., description="A unique identifier to the component, 'None' if not available")
    version: str = Field(..., min_length=1, max_length=50, description="The affected version of the component")
    
    @field_validator('component')
    @classmethod
    def component_not_empty(cls, v):
        if not v or v.strip() == "":
            raise ValueError("Component name cannot be empty")
        return v.strip()
    
    @field_validator('version')
    @classmethod
    def validate_version_format(cls, v):
        """Validate version follows semantic versioning or common patterns."""
        if v.strip().lower() == 'none' or v.strip() == '':
            raise ValueError("Version cannot be empty or 'none'")
        
        # Allow common phrases for version ranges
        allowed_phrases = ['all versions', 'all version', 'any version', 'multiple versions']
        if v.strip().lower() in allowed_phrases:
            return v.strip()
        
        # Allow common version patterns: 1.2.3, v1.2.3, 1.2, 1.x, version ranges, etc.
        # Patterns: < 1.0, >= 2.0, 1.0 - 2.0, 1.2.3, v1.2.3
        version_pattern = r'^v?\d+([\._\-]\d+)*([\._\-][a-zA-Z0-9]+)*$|^[<>=]+\s*v?\d+|^v?\d+[\._\-\d]*\s*-\s*v?\d+'
        if not re.match(version_pattern, v.strip()):
            raise ValueError(f"Invalid version format: {v}")
        return v.strip()

class CVEInfo(BaseModel):
    """Validated CVE information for industrial security tracking."""
    cve_id: str = Field(..., description="CVE identifier")
    severity: SeverityLevel = Field(default=SeverityLevel.UNKNOWN, description="Severity level")
    cvss_score: Optional[float] = Field(None, ge=0.0, le=10.0, description="CVSS score (0.0-10.0)")
    description: str = Field(..., min_length=10, max_length=2000, description="Vulnerability description")
    
    @field_validator('cve_id')
    @classmethod
    def validate_cve_id(cls, v):
        """Validate CVE ID format (CVE-YYYY-NNNNN)."""
        if not re.match(r'^CVE-\d{4}-\d{4,}$', v):
            raise ValueError(f"Invalid CVE ID format: {v}. Must be CVE-YYYY-NNNNN")
        return v.upper()

class Recommendation(BaseModel):
    """Validated security recommendation for critical industrial systems."""
    component_list: List[str] = Field(..., min_items=1, description="List of affected component names")
    cve_list: List[str] = Field(..., min_items=1, description="List of CVE IDs found")
    impact_of_vulnerability: str = Field(..., min_length=10, max_length=1000, description="Impact on system/devices")
    version_recommendation: str = Field(..., min_length=10, max_length=500, description="Version upgrade recommendations")
    recommendation_summary: str = Field(..., min_length=10, max_length=500, description="Brief summary of recommendations")
    
    @field_validator('cve_list')
    @classmethod
    def validate_cve_ids(cls, v):
        """Validate CVE IDs in the list."""
        for cve_id in v:
            if not re.match(r'^CVE-\d{4}-\d{4,}$', cve_id):
                raise ValueError(f"Invalid CVE ID format: {cve_id}. Must be CVE-YYYY-NNNNN")
        return v

class GeneralResponse(BaseModel):
    """Validated general response for queries."""
    response: str = Field(..., min_length=1, max_length=5000, description="The answer to the user's query")
    
    @field_validator('response')
    @classmethod
    def response_not_empty(cls, v):
        if not v or v.strip() == "":
            raise ValueError("Response cannot be empty")
        return v.strip()

class ToolCallResult(BaseModel):
    """Validated result from tool execution."""
    tool_name: str = Field(..., min_length=1, description="Name of the tool called")
    parameters: dict = Field(default_factory=dict, description="Parameters passed to the tool")
    result: Any = Field(..., description="Result from the tool")
    success: bool = Field(True, description="Whether the tool call succeeded")
    error_message: Optional[str] = Field(None, description="Error message if failed")
