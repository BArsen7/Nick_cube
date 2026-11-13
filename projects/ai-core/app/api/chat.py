"""AI Chat API"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, Dict, Any

router = APIRouter()

@router.post("")
async def chat(message: str, session_id: Optional[str] = None):
    """Обработка чата"""
    return {
        "message": "Заглушка — подключите LLM",
        "session_id": session_id or "new",
    }
