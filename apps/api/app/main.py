from fastapi import FastAPI

from app.api.v1.router import router as v1_router
from app.orchestration import build_orchestrator
from app.services import build_memory_service

app = FastAPI(title="Veloq AI API", version="0.1.0")
app.state.memory_service = build_memory_service()
app.state.orchestrator = build_orchestrator(app.state.memory_service)
app.include_router(v1_router, prefix="/api/v1")
