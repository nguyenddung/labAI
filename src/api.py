import os
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

# Tự động nạp file .env vào os.environ
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
if os.path.exists(env_path):
    try:
        with open(env_path, encoding="utf-8-sig") as f:
            for line in f:
                if line.strip() and not line.startswith("#"):
                    key, _, value = line.partition("=")
                    if key.strip() not in os.environ:
                        os.environ[key.strip()] = value.strip()
    except Exception as e:
        print(f"Warning: Failed to parse .env file: {e}")


sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.config import Settings
from retrieval.index import LocalEmbeddingIndex
from retrieval.agent import build_agent, run_agent_question

# Global state
class AppState:
    settings = None
    index = None
    agent = None

state = AppState()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load on startup
    state.settings = Settings()
    state.settings.prepare()
    try:
        state.index = LocalEmbeddingIndex.load(state.settings)
        state.agent = build_agent(state.settings, state.index)
        print("RAG Agent loaded successfully.")
    except Exception as e:
        print(f"Warning: Could not load index or build agent. {e}")
    yield
    # Cleanup on shutdown
    pass

app = FastAPI(lifespan=lifespan)

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    if not state.agent:
        raise HTTPException(status_code=500, detail="Agent not initialized. Ensure data pipeline (phase1) has been run.")
    
    try:
        response = run_agent_question(state.agent, request.message)
        return ChatResponse(response=response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Mount static files
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
async def root():
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "index.html not found in static folder."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="127.0.0.1", port=8000, reload=True)
