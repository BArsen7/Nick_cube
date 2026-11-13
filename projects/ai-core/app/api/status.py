"""Status API"""

from fastapi import APIRouter
from app.main import state, config

router = APIRouter()

@router.get("/status")
async def status():
    return {
        "service": config.service_name,
        "state": state.current_state,
        "wake_word_enabled": state.wake_word_enabled,
        "ollama_available": state.ollama_available,
        "model": config.ollama_model,
    }
