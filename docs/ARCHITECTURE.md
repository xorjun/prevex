# MCP LlamaIndex Architecture

## Overview

This project implements a Model Context Protocol (MCP) agent using LlamaIndex and a local Llama.cpp server. It exposes a REST API to interact with the agent and manage its tools dynamically.

## Components

### 1. Core LLM (Orchestrator)
- **Implementation**: `src/agent.py` (`MCPAgent` class)
- **Library**: `llama-index`
- **Model**: Connects to a local `llama.cpp` server via `OpenAILike` interface.
- **Role**: Receives queries, decides which tools to call, and synthesizes the final response.

### 2. MCP Server (Tool Registry)
- **Implementation**: `src/agent.py` (Tool management methods) & `src/tools.py`
- **Role**: Provides a set of tools that the LLM can use.
- **Dynamic Capability**: Tools can be added or removed at runtime via the API.

### 3. REST API Wrapper
- **Implementation**: `src/api.py`
- **Framework**: FastAPI
- **Endpoints**:
    - `POST /analyze`: Send a query to the agent.
    - `GET /tools`: List available tools.
    - `POST /tools/register`: Add a new tool from a Python file.
    - `DELETE /tools/{name}`: Remove a tool.

## Directory Structure

```
.
├── docs/                   # Documentation
│   ├── ARCHITECTURE.md     # This file
│   ├── API_README.md       # API usage examples
│   └── ...
├── src/                    # Source code
│   ├── agent.py            # LlamaIndex agent orchestration
│   ├── api.py              # FastAPI server
│   ├── models.py           # Pydantic data models
│   └── tools.py            # Core tool implementations (CVEs, etc.)
├── main.py                 # Entry point
└── requirements.txt        # Dependencies
```

## Data Flow

1.  **User** sends a POST request to `/analyze` with a query (e.g., "Is version 1.0 newer than 2.0?").
2.  **FastAPI** receives the request and passes it to the `MCPAgent`.
3.  **MCPAgent** forwards the query to the **Llama.cpp** server.
4.  **Llama.cpp** (acting as the LLM) analyzes the query and determines if a tool needs to be called.
5.  If a tool call is needed, **LlamaIndex** executes the corresponding function in `src/tools.py`.
6.  The tool result is fed back to the LLM.
7.  The LLM generates the final structured response (JSON).
8.  **FastAPI** returns the result to the user.

## Extensibility

To add a new tool:
1.  Create a Python file with a function (must have type hints and docstring).
2.  Call `POST /tools/register` with the file path and function name.
3.  The agent immediately has access to this new capability.
