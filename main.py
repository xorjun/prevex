import uvicorn
import os
import sys

if __name__ == "__main__":
    # Ensure the current directory is in the python path
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    
    print("Starting MCP LlamaIndex API Server...")
    print("Documentation available at http://localhost:8000/docs")
    
    uvicorn.run("src.api:app", host="0.0.0.0", port=8000, reload=True)
