"""
Чудо-Куб — AI Ассистент API
"""

from fastapi import APIRouter

router = APIRouter()

# Импорт routes
from app.api import chat, status, config, functions

router.include_router(chat.router, prefix="/api/chat", tags=["chat"])
router.include_router(status.router, prefix="/api", tags=["status"])
router.include_router(config.router, prefix="/api/config", tags=["config"])
router.include_router(functions.router, prefix="/api/function", tags=["functions"])
