"""
Тесты для AI-ассистента
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

# Добавляем путь к приложению
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from main import (
    FunctionCallRequest,
    execute_function_call,
    chat_with_llm,
    SYSTEM_PROMPT,
    FUNCTION_REGISTRY,
    Config,
    SystemState,
    Session,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def config():
    return Config()

@pytest.fixture
def sample_session():
    return Session("test-session-id")

# ---------------------------------------------------------------------------
# Tests: Configuration
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Проверка значений по умолчанию конфигурации"""
    cfg = Config()
    assert cfg.service_name == "ai-core"
    assert cfg.port == 8002
    assert cfg.ollama_url == "http://ollama:11434"
    assert cfg.ollama_model == "qwen2.5:1.5b-instruct-q4_K_M"
    assert cfg.wake_word_enabled == True
    assert cfg.tts_speaker == "xenia"

def test_config_from_env():
    """Проверка чтения из переменных окружения"""
    os.environ["OLLAMA_URL"] = "http://custom-ollama:11434"
    cfg = Config()
    assert cfg.ollama_url == "http://custom-ollama:11434"
    del os.environ["OLLAMA_URL"]

# ---------------------------------------------------------------------------
# Tests: Session Management
# ---------------------------------------------------------------------------

def test_session_creation(sample_session):
    """Создание сессии"""
    assert sample_session.session_id == "test-session-id"
    assert len(sample_session.messages) == 0
    assert sample_session.request_count == 0

def test_session_add_message(sample_session):
    """Добавление сообщения в сессию"""
    sample_session.messages.append({"role": "user", "content": "test"})
    assert len(sample_session.messages) == 1
    assert sample_session.messages[0]["role"] == "user"

# ---------------------------------------------------------------------------
# Tests: Function Calling
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_function_calendar():
    """Тест вызова функции календаря"""
    # Mock httpx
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

@pytest.mark.asyncio
async def test_execute_function_music():
    """Тест вызова функции музыки"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "playing"}
        mock_client.post = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)

        result = await execute_function_call("play_music", {"query": "rock"})

        assert result["status"] == "success"

@pytest.mark.asyncio
async def test_execute_unknown_function():
    """Тест вызова неизвестной функции"""
    result = await execute_function_call("nonexistent_function", {})
    assert "error" in result
    assert "not found" in result["error"].lower() or "не найдена" in result["error"]

# ---------------------------------------------------------------------------
# Tests: System Prompt
# ---------------------------------------------------------------------------

def test_system_prompt_content():
    """Проверка содержания системного промпта"""
    assert "Ник" in SYSTEM_PROMPT
    assert "function_call" in SYSTEM_PROMPT.lower() or "функци" in SYSTEM_PROMPT.lower()
    assert "set_calendar_event" in SYSTEM_PROMPT
    assert "play_music" in SYSTEM_PROMPT

# ---------------------------------------------------------------------------
# Tests: Pydantic Models
# ---------------------------------------------------------------------------

def test_chat_request():
    """Тест модели запроса чата"""
    req = FunctionCallRequest(
        function_name="set_calendar_event",
        arguments={"title": "Тест"},
    )
    assert req.function_name == "set_calendar_event"
    assert req.arguments["title"] == "Тест"

# ---------------------------------------------------------------------------
# Tests: Ollama Integration
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ollama_health_check():
    """Проверка доступности Ollama"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"models": [{"name": "qwen2.5:1.5b-instruct-q4_K_M"}]}
        mock_client.get = AsyncMock(return_value=asyncio.sleep(0, result=mock_response))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)

        result = await check_ollama()
        assert result == True

@pytest.mark.asyncio
async def test_ollama_unavailable():
    """Проверка недоступности Ollama"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client_class.side_effect = Exception("Connection refused")

        result = await check_ollama()
        assert result == False

# ---------------------------------------------------------------------------
# Tests: State Management
# ---------------------------------------------------------------------------

def test_system_state():
    """Проверка состояния системы"""
    assert state.current_state == "idle"
    assert state.wake_word_enabled == True
    assert state.ollama_available == False

# ---------------------------------------------------------------------------
# Tests: Main App
# ---------------------------------------------------------------------------

def test_app_initialization():
    """Проверка инициализации FastAPI"""
    assert app.title == "Чудо-Куб AI Ассистент"
    assert app.version == "1.0.0"

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
