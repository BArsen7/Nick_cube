"""
Комплексные тесты для AI-ассистента
Покрытие: LLM, Function Calling, Sessions, State, Config
"""

import pytest
import asyncio
import json
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'ai-core', 'app'))

from main import (
    Config, SystemState, Session,
    FUNCTION_REGISTRY, SYSTEM_PROMPT,
    check_ollama, chat_with_llm, execute_function_call,
    state,
    # Pydantic models
    ChatRequest, WakeWordToggleRequest, ConfigUpdateRequest, FunctionCallRequest,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def fresh_state():
    """Свежий SystemState для изолированных тестов"""
    original = SystemState()
    yield original
    # Сброс после теста
    original.current_state = "idle"
    original.wake_word_enabled = True
    original.session_count = 0
    original.ollama_available = False
    original.last_transcript = None
    original.last_response = None
    original.microphone_active = False
    original.total_requests = 0
    original.error_count = 0

@pytest.fixture
def sample_session():
    """Пример сессии"""
    return Session("test-session-id")

@pytest.fixture
def mock_ollama_response():
    """Mock ответ от Ollama"""
    return {
        "model": "qwen2.5:1.5b-instruct-q4_K_M",
        "created_at": "2026-11-13T10:00:00Z",
        "message": {
            "role": "assistant",
            "content": "Встреча с командой добавлена на завтра в 15:00"
        },
        "done": True
    }

# ---------------------------------------------------------------------------
# Tests: Config
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Конфигурация по умолчанию"""
    cfg = Config()
    
    assert cfg.service_name == "ai-core"
    assert cfg.port == 8002
    assert cfg.log_level == "INFO"
    assert cfg.ollama_url == "http://ollama:11434"
    assert cfg.ollama_model == "qwen2.5:1.5b-instruct-q4_K_M"
    assert cfg.ollama_temperature == 0.7
    assert cfg.ollama_max_tokens == 512
    assert cfg.ollama_timeout == 30
    assert cfg.wake_word_enabled == True
    assert cfg.wake_word_model == "nick_v1"
    assert cfg.wake_word_threshold == 0.5
    assert cfg.stt_engine == "vosk"
    assert cfg.stt_sample_rate == 16000
    assert cfg.tts_engine == "silero"
    assert cfg.tts_model == "ru_v3"
    assert cfg.tts_speaker == "xenia"
    assert cfg.tts_sample_rate == 48000
    assert cfg.tts_speed == 1.0
    assert cfg.audio_output_device == "alsa_output.usb-audio"
    assert cfg.ducking_enabled == True
    assert cfg.ducking_level == 0.3

def test_config_from_env():
    """Конфигурация из переменных окружения"""
    os.environ["OLLAMA_URL"] = "http://custom-ollama:11434"
    os.environ["OLLAMA_MODEL"] = "custom-model"
    os.environ["WAKE_WORD_MODEL"] = "custom_wake"
    os.environ["TTS_SPEAKER"] = "baya"
    
    cfg = Config()
    
    assert cfg.ollama_url == "http://custom-ollama:11434"
    assert cfg.ollama_model == "custom-model"
    assert cfg.wake_word_model == "custom_wake"
    assert cfg.tts_speaker == "baya"
    
    # Очистка
    del os.environ["OLLAMA_URL"]
    del os.environ["OLLAMA_MODEL"]
    del os.environ["WAKE_WORD_MODEL"]
    del os.environ["TTS_SPEAKER"]

def test_config_services_urls():
    """URL сервисов"""
    cfg = Config()
    
    assert "calendar" in cfg.services
    assert "music" in cfg.services
    assert "iot" in cfg.services
    assert "led" in cfg.services
    assert "dashboard" in cfg.services
    
    assert cfg.services["calendar"] == "http://calendar-core:8003"
    assert cfg.services["music"] == "http://music-core:8001"

# ---------------------------------------------------------------------------
# Tests: System State
# ---------------------------------------------------------------------------

def test_system_state_initialization(fresh_state):
    """Инициализация SystemState"""
    assert fresh_state.current_state == "idle"
    assert fresh_state.wake_word_enabled == True
    assert fresh_state.session_count == 0
    assert fresh_state.ollama_available == False
    assert fresh_state.last_transcript is None
    assert fresh_state.last_response is None
    assert fresh_state.microphone_active == False
    assert fresh_state.total_requests == 0
    assert fresh_state.error_count == 0

def test_system_state_update():
    """Обновление состояния системы"""
    state.current_state = "thinking"
    assert state.current_state == "thinking"
    
    state.current_state = "speaking"
    assert state.current_state == "speaking"
    
    state.current_state = "listening"
    assert state.current_state == "listening"

def test_system_state_error_handling():
    """Обработка ошибок в состоянии"""
    state.error_count = 0
    state.error_count += 1
    assert state.error_count == 1
    
    state.error_count += 5
    assert state.error_count == 6

def test_system_state_request_counting():
    """Подсчёт запросов"""
    state.total_requests = 0
    state.total_requests += 1
    assert state.total_requests == 1
    
    state.total_requests += 10
    assert state.total_requests == 11

# ---------------------------------------------------------------------------
# Tests: Session Management
# ---------------------------------------------------------------------------

def test_session_creation(sample_session):
    """Создание сессии"""
    assert sample_session.session_id == "test-session-id"
    assert len(sample_session.messages) == 0
    assert sample_session.request_count == 0

def test_session_add_user_message(sample_session):
    """Добавление сообщения пользователя"""
    sample_session.messages.append({"role": "user", "content": "Привет"})
    
    assert len(sample_session.messages) == 1
    assert sample_session.messages[0]["role"] == "user"
    assert sample_session.messages[0]["content"] == "Привет"

def test_session_add_assistant_message(sample_session):
    """Добавление сообщения ассистента"""
    sample_session.messages.append({"role": "assistant", "content": "Привет! Чем помочь?"})
    
    assert len(sample_session.messages) == 1
    assert sample_session.messages[0]["role"] == "assistant"

def test_session_increment_request_count(sample_session):
    """Инкремент счётчика запросов"""
    sample_session.request_count += 1
    assert sample_session.request_count == 1
    
    sample_session.request_count += 5
    assert sample_session.request_count == 6

def test_session_message_limit():
    """Ограничение истории сообщений"""
    session = Session("limit-test")
    
    # Добавить 25 сообщений
    for i in range(25):
        session.messages.append({"role": "user", "content": f"Message {i}"})
    
    # Должно остаться только последние 20
    session.messages = session.messages[-20:]
    assert len(session.messages) == 20
    assert session.messages[0]["content"] == "Message 5"

# ---------------------------------------------------------------------------
# Tests: Ollama Integration
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_check_ollama_available(mock_ollama_response):
    """Проверка доступности Ollama"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "models": [{"name": "qwen2.5:1.5b-instruct-q4_K_M"}]
        }
        mock_client.get = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        
        result = await check_ollama()
        
        assert result == True
        assert state.ollama_available == True

@pytest.mark.asyncio
async def test_check_ollama_model_not_loaded(mock_ollama_response):
    """Ollama доступен, но модель не загружена"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "models": [{"name": "other-model"}]
        }
        mock_client.get = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        
        result = await check_ollama()
        
        assert result == True
        assert state.ollama_available == True  # Доступен, но модель не найдена

@pytest.mark.asyncio
async def test_check_ollama_unavailable():
    """Ollama недоступен"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client_class.side_effect = Exception("Connection refused")
        
        result = await check_ollama()
        
        assert result == False
        assert state.ollama_available == False

@pytest.mark.asyncio
async def test_check_ollama_timeout():
    """Таймаут при проверке Ollama"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client_class.side_effect = TimeoutError()
        
        result = await check_ollama()
        
        assert result == False

# ---------------------------------------------------------------------------
# Tests: Function Registry
# ---------------------------------------------------------------------------

def test_function_registry_content():
    """Содержание FUNCTION_REGISTRY"""
    assert len(FUNCTION_REGISTRY) >= 10
    
    # Проверка ключевых функций
    expected_functions = [
        "set_calendar_event",
        "get_calendar_events",
        "play_music",
        "pause_music",
        "next_track",
        "get_recommendations",
        "control_device",
        "get_device_status",
        "set_led_effect",
        "get_system_status",
    ]
    
    for func in expected_functions:
        assert func in FUNCTION_REGISTRY, f"Функция {func} не найдена в registry"

def test_function_registry_structure():
    """Структура FUNCTION_REGISTRY"""
    for func_name, func_config in FUNCTION_REGISTRY.items():
        assert "service" in func_config
        assert "method" in func_config
        assert "path" in func_config
        assert func_config["method"] in ["GET", "POST", "PUT", "DELETE"]

def test_function_registry_services():
    """Сервисы в FUNCTION_REGISTRY"""
    services = set()
    for func_config in FUNCTION_REGISTRY.values():
        services.add(func_config["service"])
    
    assert "calendar" in services
    assert "music" in services
    assert "iot" in services
    assert "led" in services

# ---------------------------------------------------------------------------
# Tests: System Prompt
# ---------------------------------------------------------------------------

def test_system_prompt_contains_nick():
    """Системный промпт содержит имя 'Ник'"""
    assert "Ник" in SYSTEM_PROMPT

def test_system_prompt_contains_functions():
    """Системный промпт содержит список функций"""
    assert "set_calendar_event" in SYSTEM_PROMPT
    assert "play_music" in SYSTEM_PROMPT
    assert "control_device" in SYSTEM_PROMPT
    assert "set_led_effect" in SYSTEM_PROMPT

def test_system_prompt_contains_json_format():
    """Системный промпт содержит формат JSON"""
    assert "function_call" in SYSTEM_PROMPT.lower()
    assert "function" in SYSTEM_PROMPT.lower()

def test_system_prompt_language():
    """Системный промпт на русском языке"""
    assert any(word in SYSTEM_PROMPT for word in ["русском", "俄罗斯", "язык"])

# ---------------------------------------------------------------------------
# Tests: Function Calling
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_function_calendar():
    """Вызов функции календаря"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"id": 1, "status": "created"}
        mock_client.post = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        
        result = await execute_function_call("set_calendar_event", {
            "title": "Встреча",
            "start_time": "2026-11-14T15:00:00",
            "duration_minutes": 60,
        })
        
        assert result["status"] == "success"
        assert "data" in result

@pytest.mark.asyncio
async def test_execute_function_music():
    """Вызов функции музыки"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "playing"}
        mock_client.post = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        
        result = await execute_function_call("play_music", {
            "query": "rock",
            "target": "cube",
        })
        
        assert result["status"] == "success"

@pytest.mark.asyncio
async def test_execute_function_music_pause():
    """Вызов функции паузы музыки"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "paused"}
        mock_client.post = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        
        result = await execute_function_call("pause_music", {})
        
        assert result["status"] == "success"

@pytest.mark.asyncio
async def test_execute_function_next_track():
    """Вызов функции следующего трека"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "next"}
        mock_client.post = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        
        result = await execute_function_call("next_track", {})
        
        assert result["status"] == "success"

@pytest.mark.asyncio
async def test_execute_function_led():
    """Вызов функции LED"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "ok"}
        mock_client.post = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        
        result = await execute_function_call("set_led_effect", {
            "effect": "thinking",
            "brightness": 80,
            "color": "#FFAA00",
        })
        
        assert result["status"] == "success"

@pytest.mark.asyncio
async def test_execute_function_not_found():
    """Вызов неизвестной функции"""
    result = await execute_function_call("nonexistent_function", {})
    
    assert "error" in result
    assert "not found" in result["error"].lower() or "не найдена" in result["error"]

@pytest.mark.asyncio
async def test_execute_function_timeout():
    """Таймаут при вызове функции"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client_class.side_effect = TimeoutError()
        
        result = await execute_function_call("set_calendar_event", {
            "title": "Встреча",
            "start_time": "2026-11-14T15:00:00",
        })
        
        assert "error" in result
        assert "timeout" in result["error"].lower() or "таймаут" in result["error"]

@pytest.mark.asyncio
async def test_execute_function_service_unavailable():
    """Сервис недоступен"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client_class.side_effect = Exception("Connection refused")
        
        result = await execute_function_call("set_calendar_event", {
            "title": "Встреча",
            "start_time": "2026-11-14T15:00:00",
        })
        
        assert "error" in result

# ---------------------------------------------------------------------------
# Tests: Pydantic Models
# ---------------------------------------------------------------------------

def test_chat_request():
    """Модель запроса чата"""
    req = ChatRequest(
        message="Привет",
        session_id="test-session",
        enable_tts=False,
        enable_function_calling=True,
    )
    
    assert req.message == "Привет"
    assert req.session_id == "test-session"
    assert req.enable_tts == False
    assert req.enable_function_calling == True

def test_chat_request_defaults():
    """Модель запроса чата по умолчанию"""
    req = ChatRequest(message="Тест")
    
    assert req.message == "Тест"
    assert req.session_id is None
    assert req.enable_tts == False
    assert req.enable_function_calling == True

def test_wake_word_toggle_request():
    """Модель переключения wake-word"""
    req = WakeWordToggleRequest(enabled=True)
    assert req.enabled == True
    
    req = WakeWordToggleRequest(enabled=False)
    assert req.enabled == False

def test_function_call_request():
    """Модель вызова функции"""
    req = FunctionCallRequest(
        function_name="set_calendar_event",
        arguments={"title": "Тест"},
    )
    
    assert req.function_name == "set_calendar_event"
    assert req.arguments["title"] == "Тест"

# ---------------------------------------------------------------------------
# Tests: State Updates
# ---------------------------------------------------------------------------

def test_state_wake_word_toggle():
    """Переключение wake-word"""
    assert state.wake_word_enabled == True
    state.wake_word_enabled = False
    assert state.wake_word_enabled == False
    state.wake_word_enabled = True
    assert state.wake_word_enabled == True

def test_state_microphone_toggle():
    """Переключение микрофона"""
    assert state.microphone_active == False
    state.microphone_active = True
    assert state.microphone_active == True
    state.microphone_active = False
    assert state.microphone_active == False

def test_state_transcript():
    """Установка транскрипта"""
    assert state.last_transcript is None
    state.last_transcript = "Распознанный текст"
    assert state.last_transcript == "Распознанный текст"

def test_state_response():
    """Установка ответа"""
    assert state.last_response is None
    state.last_response = "Ответ AI"
    assert state.last_response == "Ответ AI"

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
