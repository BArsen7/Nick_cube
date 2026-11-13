"""Config API"""

from fastapi import APIRouter
from app.main import config, state

router = APIRouter()

@router.get("")
async def get_config():
    return {
        "config": config.model_dump(),
        "wake_word_enabled": state.wake_word_enabled,
    }

@router.put("")
async def update_config(
    wake_word_enabled: bool = None,
    tts_speaker: str = None,
    temperature: float = None,
):
    if wake_word_enabled is not None:
        state.wake_word_enabled = wake_word_enabled
    if tts_speaker:
        config.tts_speaker = tts_speaker
    if temperature:
        config.ollama_temperature = temperature
    return {"status": "ok", "config": config.model_dump()}
