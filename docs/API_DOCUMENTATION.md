# MCP LlamaIndex API Documentation

This API exposes a Model Context Protocol (MCP) agent powered by LlamaIndex and a local Llama.cpp instance. It allows for vulnerability analysis and dynamic tool management.

**Base URL**: `http://localhost:8000`

## Endpoints

### 1. Health Check
Checks if the API server is running and the agent is initialized.

- **URL**: `/health`
- **Method**: `GET`
- **Response**:
  ```json
  {
    "status": "healthy",
    "agent_initialized": true
  }
  ```

**Example**:
```bash
curl -X GET http://localhost:8000/health
```

### 2. Analyze Query
Sends a natural language query to the agent for analysis. The agent may use registered tools to answer the query.

- **URL**: `/analyze`
- **Method**: `POST`
- **Request Body**:
  ```json
  {
    "query": "Is there a vulnerability in the Profinet Master Stack of Hilscher? I am using V3.14.0.6?"
  }
  ```
- **Response**:
  ```json
  {
    "status": "success",
    "result": {
      "title": "...",
      "description": "...",
      "impact_of_vulnerability": "...",
      "mitigation_of_vulnerability": "...",
      "component_list": [...],
      "sources": [...]
    },
    "tool_calls": "[...]"
  }
  ```

**Example**:
```bash
curl -X POST http://localhost:8000/analyze \
     -H "Content-Type: application/json" \
     -d '{"query": "Is there a vulnerability in the Profinet Master Stack of Hilscher? I am using V3.14.0.6?"}'
```

### 3. List Tools
Retrieves a list of all currently registered tools that the agent can use.

- **URL**: `/tools`
- **Method**: `GET`
- **Query Parameters**:
  - `simple` (optional): Set to `true` to get a simplified list (name and description only), omitting the verbose JSON schema.
- **Response** (Default):
  ```json
  {
    "tools": [
      {
        "name": "get_cves",
        "description": "Query the CERT@VDE databank...",
        "fn_schema": { ... }
      },
      ...
    ]
  }
  ```
- **Response** (`?simple=true`):
  ```json
  {
    "tools": [
      {
        "name": "get_cves",
        "description": "Query the CERT@VDE databank..."
      },
      ...
    ]
  }
  ```

**Example**:
```bash
# Get full details
curl -X GET http://localhost:8000/tools

# Get simplified list
curl -X GET "http://localhost:8000/tools?simple=true"
```

### 4. Register Tool
Dynamically registers a new tool from a local Python file. The function must be self-contained or importable.

- **URL**: `/tools/register`
- **Method**: `POST`
- **Request Body**:
  ```json
  {
    "file_path": "C:/absolute/path/to/your/tools.py",
    "function_name": "my_custom_function"
  }
  ```
- **Response**:
  ```json
  {
    "status": "success",
    "message": "Tool 'my_custom_function' registered successfully"
  }
  ```
- **Error Responses**:
  - `404`: File not found.
  - `400`: Function not found or not callable.
  - `500`: Import error or other internal error.

**Example**:
```bash
curl -X POST http://localhost:8000/tools/register \
     -H "Content-Type: application/json" \
     -d '{"file_path": "C:/Users/hilscher/Desktop/my_tools.py", "function_name": "my_custom_function"}'
```

### 5. Remove Tool
Removes a tool from the agent's registry.

- **URL**: `/tools/{name}`
- **Method**: `DELETE`
- **URL Parameters**:
  - `name`: The name of the tool to remove (e.g., `get_cves`).
- **Response**:
  ```json
  {
    "status": "success",
    "message": "Tool 'get_cves' removed"
  }
  ```
- **Error Responses**:
  - `404`: Tool not found.

**Example**:
```bash
curl -X DELETE http://localhost:8000/tools/get_cves
```

## Interactive Documentation

When the server is running, you can access the auto-generated Swagger UI documentation at:
`http://localhost:8000/docs`
