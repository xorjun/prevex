# System Diagrams

## 1. High-Level System Architecture

This diagram shows how the different components (API, Agent, LLM, Tools) interact with each other.

```mermaid
graph TD
    subgraph Client_Side ["Client Side"]
        User[("User / Team")]
        Curl["Curl / HTTP Client"]
    end

    subgraph Application_Server ["MCP Application Server (Port 8000)"]
        API["FastAPI Wrapper<br>(src/api.py)"]
        Agent["MCP Agent Orchestrator<br>(src/agent.py)"]
        ToolReg["Tool Registry"]
        Config["tools_config.json"]
        
        subgraph Tools ["Tool Sandbox"]
            T1["Default Tools<br>(src/tools.py)"]
            T2["Dynamic Tools<br>(tools/extra_tools.py)"]
        end
    end

    subgraph AI_Backend ["Llama.cpp Server (Port 8080)"]
        LLM["Llama 3 Model<br>(LLM)"]
    end

    User --> Curl
    Curl -- "POST /analyze" --> API
    Curl -- "POST /tools/register" --> API
    
    API --> Agent
    Agent --> ToolReg
    ToolReg --> Config
    ToolReg --> T1
    ToolReg --> T2
    
    Agent -- "ReAct Loop (Prompt)" --> LLM
    LLM -- "Thought / Action" --> Agent
    Agent -- "Execute Tool" --> Tools
    Tools -- "Observation (Result)" --> Agent
```

## 2. The "Analyze" Request Flow (Sequence Diagram)

This details exactly what happens when you send a query like "Calculate 50 * 3". It illustrates the **ReAct (Reasoning + Acting)** loop.

```mermaid
sequenceDiagram
    participant User
    participant API as FastAPI
    participant Agent as MCPAgent (ReAct)
    participant LLM as Llama.cpp
    participant Tool as Python Tool

    User->>API: POST /analyze {"query": "Calculate 50 * 3"}
    API->>Agent: process_query("Calculate 50 * 3")
    
    Note over Agent, LLM: Start ReAct Loop
    
    Agent->>LLM: Send System Prompt + User Query
    LLM-->>Agent: "Thought: I need to multiply.<br>Action: multiply<br>Action Input: {'a': 50, 'b': 3}"
    
    Agent->>Agent: Parse Action
    Agent->>Tool: multiply(a=50, b=3)
    Tool-->>Agent: Returns 150
    
    Agent->>LLM: Send Tool Result (Observation: 150)
    LLM-->>Agent: "Final Answer: The result is 150."
    
    Note over Agent, LLM: End ReAct Loop
    
    Agent->>Agent: Parse JSON (Pydantic)
    Agent-->>API: Return Structured Result
    API-->>User: 200 OK (JSON Response)
```

## 3. Dynamic Tool Registration Flow

This shows the unique feature of your system: adding code on the fly without stopping the server.

```mermaid
graph LR
    A[User] -->|POST /tools/register| B(FastAPI Endpoint)
    B --> C{File Exists?}
    C -- No --> D[Return 404 Error]
    C -- Yes --> E[MCPAgent]
    
    subgraph Agent_Logic [Agent Logic]
        E --> F[Load Python Module]
        F --> G[Extract Function]
        G --> H[Register with LlamaIndex]
        H --> I[Update tools_config.json]
        I --> J[Re-Initialize Agent]
    end
    
    J --> K[Tool Ready for Use]
    K --> L[Return Success]
```
