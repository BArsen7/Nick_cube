"""
Чудо-Куб — AI Ассистент (ai-core)
Wake-word: "Ник" / "Nick"
STT: Vosk
LLM: Ollama (Qwen2.5-1.5B)
TTS: Silero
"""

import os
import sys
import json
import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("ai-core")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

class Config(BaseModel):
    service_name: str = "ai-core"
    port: int = 8002
    log_level: str = "INFO"

    # Ollama
    ollama_url: str = os.getenv("OLLAMA_URL", "http://ollama:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b-instruct-q4_K_M")
    ollama_temperature: float = 0.7
    ollama_max_tokens: int = 512
    ollama_timeout: int = 30

    # Wake Word
    wake_word_enabled: bool = True
    wake_word_model: str = os.getenv("WAKE_WORD_MODEL", "nick_v1")
    wake_word_threshold: float = 0.5
    wake_word_microphone: str = os.getenv("WAKE_WORD_MIC", "hw:1,0")
    wake_word_silence_timeout: float = 2.0

    # STT
    stt_engine: str = "vosk"  # vosk | faster-whisper
    stt_model_path: str = os.getenv("STT_MODEL_PATH", "/models/vosk-model-small-ru-0.22")
    stt_sample_rate: int = 16000

    # TTS
    tts_engine: str = "silero"
    tts_model: str = "ru_v3"
    tts_speaker: str = os.getenv("TTS_SPEAKER", "xenia")
    tts_sample_rate: int = 48000
    tts_speed: float = 1.0

    # Audio
    audio_output_device: str = "alsa_output.usb-audio"
    ducking_enabled: bool = True
    ducking_level: float = 0.3  # 30% when TTS playing

    # Services URLs
    services: Dict[str, str] = Field(default_factory=lambda: {
        "calendar": os.getenv("SERVICE_CALENDAR", "http://calendar-core:8003"),
        "music": os.getenv("SERVICE_MUSIC", "http://music-core:8001"),
        "iot": os.getenv("SERVICE_IOT", "http://iot-core:8004"),
        "led": os.getenv("SERVICE_LED", "http://led-core:8005"),
        "dashboard": os.getenv("SERVICE_DASHBOARD", "http://dashboard:80"),
    })

config = Config()

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Чудо-Куб AI Ассистент",
    description="Голосовой ИИ-ассистент с wake-word «Ник»",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

class SystemState:
    """Текущее состояние системы"""
    current_state: str = "idle"  # idle | listening | thinking | speaking | error
    wake_word_enabled: bool = True
    session_count: int = 0
    ollama_available: bool = False
    last_transcript: Optional[str] = None
    last_response: Optional[str] = None
    microphone_active: bool = False
    started_at: datetime = datetime.now(timezone.utc)
    total_requests: int = 0
    error_count: int = 0

state = SystemState()

# ---------------------------------------------------------------------------
# Session Management
# ---------------------------------------------------------------------------

class Session:
    """Сессия диалога"""
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.created_at = datetime.now(timezone.utc)
        self.messages: List[Dict[str, str]] = []
        self.request_count = 0

sessions: Dict[str, Session] = {}

# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    enable_tts: bool = False
    enable_function_calling: bool = True

class ChatResponse(BaseModel):
    response_text: str
    function_called: Optional[str] = None
    function_result: Optional[Any] = None
    session_id: str
    tokens_generated: int = 0

class WakeWordToggleRequest(BaseModel):
    enabled: bool

class ConfigUpdateRequest(BaseModel):
    """Обновление конфигурации"""
    wake_word_enabled: Optional[bool] = None
    tts_speaker: Optional[str] = None
    wake_word_threshold: Optional[float] = None
    temperature: Optional[float] = None

class FunctionCallRequest(BaseModel):
    """Function Calling"""
    function_name: str
    arguments: Dict[str, Any]

# ---------------------------------------------------------------------------
# Ollama Integration
# ---------------------------------------------------------------------------

async def check_ollama() -> bool:
    """Проверка доступности Ollama"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{config.ollama_url}/api/tags")
            if r.status_code == 200:
                models = r.json().get("models", [])
                model_names = [m.get("name", "") for m in models]
                # Проверяем, загружена ли наша модель
                model_found = any(config.ollama_model in name for name in model_names)
                if model_found:
                    state.ollama_available = True
                    logger.info(f"Ollama доступен, модель {config.ollama_model} загружена")
                else:
                    state.ollama_available = True
                    logger.warning(f"Ollama доступен, но модель {config.ollama_model} не найдена")
                return True
    except Exception as e:
        state.ollama_available = False
        logger.warning(f"Ollama недоступен: {e}")
    return False

async def chat_with_llm(messages: List[Dict[str, str]], stream: bool = False) -> str:
    """Отправка запроса к LLM через Ollama"""
    async with httpx.AsyncClient(timeout=config.ollama_timeout) as client:
        payload = {
            "model": config.ollama_model,
            "messages": messages,
            "stream": stream,
            "options": {
                "temperature": config.ollama_temperature,
                "num_predict": config.ollama_max_tokens,
            }
        }

        if stream:
            # Stream mode
            response_text = ""
            async with client.stream("POST", f"{config.ollama_url}/api/chat", json=payload) as r:
                async for chunk in r.aiter_lines():
                    if chunk:
                        data = json.loads(chunk)
                        if content := data.get("message", {}).get("content", ""):
                            response_text += content
            return response_text
        else:
            # Non-stream mode
            r = await client.post(f"{config.ollama_url}/api/chat", json=payload)
            r.raise_for_status()
            return r.json()["message"]["content"]

# ---------------------------------------------------------------------------
# System Prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """Ты — голосовой ассистент Чудо-Куба по имени Ник.
Ты помогаешь владельцу управлять системой: календарём, музыкой, IoT-устройствами, LED-подсветкой.
Отвечай кратко и по делу на русском языке.
Если пользователь просит выполнить действие, верни JSON с вызовом функции.

Формат JSON для вызова функции:
{"type": "function_call", "function": "имя_функции", "arguments": {...}}

Доступные функции:
- set_calendar_event(title, start_time, duration_minutes) — создать событие в календаре
- get_calendar_events(start_date, end_date) — получить события
- play_music(query) — включить музыку
- pause_music() — поставить музыку на паузу
- next_track() — следующий трек
- get_recommendations() — рекомендации музыки
- control_device(device_name, action) — управление IoT-устройством
- get_device_status() — статус устройств
- set_led_effect(effect, brightness, color) — эффект LED-матрицы
- get_system_status() — статус системы

Если функция не нужна, просто верни текстовый ответ без JSON."""

# ---------------------------------------------------------------------------
# Function Registry
# ---------------------------------------------------------------------------

FUNCTION_REGISTRY = {
    "set_calendar_event": {
        "service": "calendar",
        "method": "POST",
        "path": "/api/events",
        "description": "Создать событие в календаре",
    },
    "get_calendar_events": {
        "service": "calendar",
        "method": "GET",
        "path": "/api/events",
        "description": "Получить события календаря",
    },
    "play_music": {
        "service": "music",
        "method": "POST",
        "path": "/api/music/play",
        "description": "Воспроизвести музыку",
    },
    "pause_music": {
        "service": "music",
        "method": "POST",
        "path": "/api/music/pause",
        "description": "Поставить музыку на паузу",
    },
    "next_track": {
        "service": "music",
        "method": "POST",
        "path": "/api/music/next",
        "description": "Следующий трек",
    },
    "get_recommendations": {
        "service": "music",
        "method": "GET",
        "path": "/api/music/recommendations/discovery",
        "description": "Рекомендации музыки",
    },
    "control_device": {
        "service": "iot",
        "method": "POST",
        "path": "/api/devices/{device_id}/state",
        "description": "Управление IoT-устройством",
    },
    "get_device_status": {
        "service": "iot",
        "method": "GET",
        "path": "/api/devices",
        "description": "Статус IoT-устройств",
    },
    "set_led_effect": {
        "service": "led",
        "method": "POST",
        "path": "/api/led/set",
        "description": "Установить эффект LED-матрицы",
    },
    "get_system_status": {
        "service": "dashboard",
        "method": "GET",
        "path": "/api/system/status",
        "description": "Статус системы",
    },
}

# ---------------------------------------------------------------------------
# Function Executor
# ---------------------------------------------------------------------------

async def execute_function_call(func_name: str, arguments: dict) -> dict:
    """Выполнить вызов функции"""
    if func_name not in FUNCTION_REGISTRY:
        return {"error": f"Функция '{func_name}' не найдена"}

    func = FUNCTION_REGISTRY[func_name]
    service_url = config.services.get(func["service"], "")

    if not service_url:
        return {"error": f"Сервис '{func['service']}' недоступен"}

    # Замена path параметров
    path = func["path"]
    if "device_id" in arguments:
        path = path.replace("{device_id}", str(arguments["device_id"]))

    url = f"{service_url}{path}"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            if func["method"] == "GET":
                r = await client.get(url, params=arguments)
            elif func["method"] == "POST":
                r = await client.post(url, json=arguments)
            elif func["method"] == "PUT":
                r = await client.put(url, json=arguments)
            else:
                return {"error": f"Неподдерживаемый метод: {func['method']}"}

            r.raise_for_status()
            return {
                "status": "success",
                "data": r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text,
            }
    except httpx.TimeoutException:
        return {"error": f"Таймаут вызова функции '{func_name}'"}
    except Exception as e:
        return {"error": f"Ошибка вызова функции '{func_name}': {str(e)}"}

# ---------------------------------------------------------------------------
# SSE Stream
# ---------------------------------------------------------------------------

async def sse_stream(messages: List[Dict[str, str]], session_id: str):
    """SSE стриминг ответов"""
    try:
        # Отправляем функцию если нужна
        async with httpx.AsyncClient(timeout=config.ollama_timeout) as client:
            payload = {
                "model": config.ollama_model,
                "messages": messages,
                "stream": True,
                "options": {
                    "temperature": config.ollama_temperature,
                    "num_predict": config.ollama_max_tokens,
                }
            }

            async with client.stream("POST", f"{config.ollama_url}/api/chat", json=payload) as r:
                r.raise_for_status()
                async for line in r.aiter_lines():
                    if line:
                        data = json.loads(line)
                        content = data.get("message", {}).get("content", "")
                        if content:
                            yield f"data: {json.dumps({'type': 'token', 'content': content})}\n\n"

            # Отправляем done
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
    except Exception as e:
        yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup():
    """Инициализация при старте"""
    logger.info(f"Запуск {config.service_name}...")
    logger.info(f"Ollama URL: {config.ollama_url}")
    logger.info(f"Модель: {config.ollama_model}")

    # Проверка Ollama
    await check_ollama()

    logger.info(f"{config.service_name} запущен на порту {config.port}")

@app.get("/")
async def root():
    return {
        "service": config.service_name,
        "version": "1.0.0",
        "status": "running",
    }

@app.get("/api/status")
async def get_status():
    """Статус сервиса"""
    return {
        "service": config.service_name,
        "state": state.current_state,
        "wake_word_enabled": state.wake_word_enabled,
        "microphone_active": state.microphone_active,
        "ollama_available": state.ollama_available,
        "loaded_model": config.ollama_model,
        "session_count": len(sessions),
        "total_requests": state.total_requests,
        "error_count": state.error_count,
    }

@app.post("/api/chat")
async def chat(request: ChatRequest):
    """Обработка текстового сообщения"""
    state.total_requests += 1

    # Получение или создание сессии
    if not request.session_id or request.session_id not in sessions:
        request.session_id = str(uuid.uuid4())
        sessions[request.session_id] = Session(request.session_id)

    session = sessions[request.session_id]
    session.request_count += 1

    # Добавление сообщения пользователя
    user_msg = {"role": "user", "content": request.message}
    session.messages.append(user_msg)

    # Системный промпт + история
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + session.messages[-10:]

    # Вызов LLM
    state.current_state = "thinking"
    try:
        response = await chat_with_llm(messages)
    except Exception as e:
        state.error_count += 1
        state.current_state = "idle"
        raise HTTPException(status_code=500, detail=str(e))

    state.current_state = "idle"
    state.last_response = response

    # Проверка на Function Call
    function_called = None
    function_result = None

    try:
        # Пытаемся найти JSON в ответе
        json_start = response.find("{")
        json_end = response.rfind("}") + 1

        if json_start >= 0 and json_end > json_start:
            json_str = response[json_start:json_end]
            parsed = json.loads(json_str)

            if parsed.get("type") == "function_call":
                function_called = parsed.get("function")
                arguments = parsed.get("arguments", {})

                state.current_state = "thinking"
                function_result = await execute_function_call(function_called, arguments)
                state.current_state = "idle"

                # Добавляем результат в историю
                session.messages.append({
                    "role": "function",
                    "name": function_called,
                    "content": json.dumps(function_result),
                })

                # Генерируем финальный ответ
                final_messages = messages + [
                    {"role": "assistant", "content": response},
                    {"role": "function", "name": function_called, "content": json.dumps(function_result)},
                ]
                final_response = await chat_with_llm(final_messages)
                response = final_response

    except (json.JSONDecodeError, Exception):
        pass  # Это обычный текстовый ответ

    # Добавляем ответ ассистента в историю
    session.messages.append({"role": "assistant", "content": response})

    # Удаление старых сообщений (ограничение истории)
    if len(session.messages) > 20:
        session.messages = session.messages[-20:]

    return ChatResponse(
        response_text=response,
        function_called=function_called,
        function_result=function_result,
        session_id=request.session_id,
    )

@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """WebSocket для стриминга"""
    await websocket.accept()
    session_id = str(uuid.uuid4())
    sessions[session_id] = Session(session_id)

    try:
        while True:
            data = await websocket.receive_text()
            request = ChatRequest(message=data, session_id=session_id)

            state.total_requests += 1
            state.current_state = "thinking"

            messages = [{"role": "system", "content": SYSTEM_PROMPT}] + sessions[session_id].messages[-10:]
            messages.append({"role": "user", "content": request.message})

            try:
                async with httpx.AsyncClient(timeout=config.ollama_timeout) as client:
                    payload = {
                        "model": config.ollama_model,
                        "messages": messages,
                        "stream": True,
                        "options": {
                            "temperature": config.ollama_temperature,
                            "num_predict": config.ollama_max_tokens,
                        }
                    }

                    async with client.stream("POST", f"{config.ollama_url}/api/chat", json=payload) as r:
                        r.raise_for_status()
                        full_response = ""
                        async for line in r.aiter_lines():
                            if line:
                                chunk_data = json.loads(line)
                                content = chunk_data.get("message", {}).get("content", "")
                                if content:
                                    full_response += content
                                    await websocket.send_text(
                                        json.dumps({"type": "token", "content": content})
                                    )

                state.current_state = "idle"

                # Сохраняем в историю
                sessions[session_id].messages.append({"role": "user", "content": request.message})
                sessions[session_id].messages.append({"role": "assistant", "content": full_response})

                await websocket.send_text(json.dumps({"type": "done", "response": full_response}))

            except Exception as e:
                state.error_count += 1
                state.current_state = "idle"
                await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))

    except WebSocketDisconnect:
        logger.info(f"WebSocket клиент отключился: {session_id}")

@app.post("/api/wake_word/toggle")
async def toggle_wake_word(request: WakeWordToggleRequest):
    """Вкл/выкл wake-word"""
    state.wake_word_enabled = request.enabled
    return {"status": "ok", "enabled": state.wake_word_enabled}

@app.post("/api/session/{session_id}/clear")
async def clear_session(session_id: str):
    """Очистка сессии"""
    if session_id in sessions:
        del sessions[session_id]
        return {"status": "ok", "message": "Сессия очищена"}
    raise HTTPException(status_code=404, detail="Сессия не найдена")

@app.get("/api/config")
async def get_config():
    """Получение конфигурации"""
    return config.model_dump()

@app.put("/api/config")
async def update_config(request: ConfigUpdateRequest):
    """Обновление конфигурации"""
    if request.wake_word_enabled is not None:
        state.wake_word_enabled = request.wake_word_enabled
    if request.tts_speaker:
        config.tts_speaker = request.tts_speaker
    if request.wake_word_threshold:
        config.wake_word_threshold = request.wake_word_threshold
    if request.temperature:
        config.ollama_temperature = request.temperature
    return {"status": "ok", "config": config.model_dump()}

@app.post("/api/function/call")
async def manual_function_call(request: FunctionCallRequest):
    """Ручной вызов функции"""
    result = await execute_function_call(request.function_name, request.arguments)
    return {
        "function": request.function_name,
        "result": result,
    }

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=config.port,
        reload=False,
    )
