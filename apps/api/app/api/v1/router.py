from fastapi import APIRouter

from app.api.v1.routes.chat import router as chat_router
from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.memory import router as memory_router

router = APIRouter()
router.include_router(health_router, tags=["health"])
router.include_router(memory_router)
router.include_router(chat_router)
