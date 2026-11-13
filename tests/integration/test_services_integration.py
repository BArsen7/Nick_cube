"""
Интеграционные тесты — проверка взаимодействия сервисов
"""

import pytest
import asyncio
import httpx
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'ai-core', 'app'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'music-core', 'app'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'calendar-core', 'app'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'iot-core', 'app'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'led-core', 'app'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'dashboard-core', 'app'))

# ---------------------------------------------------------------------------
# Mock HTTP Client for service communication
# ---------------------------------------------------------------------------

class MockHTTPClient:
    """Mock HTTP client для тестирования взаимодействия сервисов"""
    
    def __init__(self, timeout=5.0):
        self.timeout = timeout
        self.calls = []
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        pass
    
    async def get(self, url, **kwargs):
        self.calls.append({"method": "GET", "url": url})
        return self._mock_response(200, {"status": "ok"})
    
    async def post(self, url, **kwargs):
        self.calls.append({"method": "POST", "url": url, "json": kwargs.get("json")})
        return self._mock_response(200, {"status": "ok"})
    
    async def put(self, url, **kwargs):
        self.calls.append({"method": "PUT", "url": url})
        return self._mock_response(200, {"status": "ok"})
    
    def _mock_response(self, status_code, json_data):
        response = MagicMock()
        response.status_code = status_code
        response.json.return_value = json_data
        response.headers = {"content-type": "application/json"}
        return response

# ---------------------------------------------------------------------------
# Tests: AI-Call → Calendar
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ai_call_calendar():
    """AI вызывает календарь для создания события"""
    from ai_core.main import execute_function_call
    
    with patch('ai_core.main.httpx.AsyncClient', return_value=MockHTTPClient()):
        result = await execute_function_call("set_calendar_event", {
            "title": "Встреча",
            "start_time": "2026-11-14T15:00:00",
            "duration_minutes": 60,
        })
        
        assert result["status"] == "success"

@pytest.mark.asyncio
async def test_ai_call_music():
    """AI вызывает музыку для воспроизведения"""
    from ai_core.main import execute_function_call
    
    with patch('ai_core.main.httpx.AsyncClient', return_value=MockHTTPClient()):
        result = await execute_function_call("play_music", {
            "query": "rock",
            "target": "cube",
        })
        
        assert result["status"] == "success"

# ---------------------------------------------------------------------------
# Tests: Music → LED (Визуализатор)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_music_led_integration():
    """Музыка запускает LED-визуализатор"""
    from led_core.main import VisualizerEffect, driver
    import numpy as np
    
    # Создаём визуализатор
    effect = VisualizerEffect()
    
    # Имитируем аудио-данные
    audio_bands = np.array([0.5, 0.7, 0.3, 0.9, 0.4, 0.6, 0.2, 0.8])
    effect.update_audio(audio_bands)
    
    # Рендерим кадр
    pixels = effect.render(driver.pixels, time_sec=0.0)
    
    # Проверяем, что матрица заполнена
    assert pixels.shape == (8, 8, 3)
    assert np.any(pixels > 0)

# ---------------------------------------------------------------------------
# Tests: Dashboard → All Services
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_controls_services():
    """Dashboard управляет всеми сервисами"""
    from dashboard_core.main import service_manager
    
    services = service_manager.get_all_services()
    assert len(services) > 0
    
    # Проверка, что все ключевые сервисы есть
    service_slugs = [s.slug for s in services]
    assert "ai-core" in service_slugs
    assert "music-core" in service_slugs
    assert "dashboard" in service_slugs

# ---------------------------------------------------------------------------
# Tests: Calendar NLP → AI
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_calendar_nlp_parsing():
    """NLP парсинг календаря"""
    from calendar_core.main import NLPParser
    
    # Mock Ollama response
    mock_response = {
        "response": '{"title": "Встреча", "start_time": "2026-11-14T15:00:00", "duration_minutes": 60}'
    }
    
    with patch('calendar_core.main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response_obj = AsyncMock()
        mock_response_obj.status_code = 200
        mock_response_obj.json.return_value = mock_response
        mock_client.post = AsyncMock(return_value=asyncio.sleep(0, result=mock_response_obj))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        
        result = await NLPParser.parse("встреча завтра в 15:00")
        
        assert "title" in result
        assert result["title"] == "Встреча"
        assert "start_time" in result

# ---------------------------------------------------------------------------
# Tests: IoT → LED (Сцены)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_iot_scene_execution():
    """IoT выполняет сцену, которая включает LED"""
    from iot_core.main import DeviceController, Scene, Device, DeviceType
    from led_core.main import driver
    
    # Создаём сцену
    scene = Scene(
        id=1,
        slug="movie",
        name="Кино",
        actions=[
            {"type": "set_state", "device_type": "light", "values": {"power": True, "brightness": 20}},
            {"type": "set_led", "effect": "visualizer", "brightness": 40},
        ],
    )
    
    # Добавляем устройство в store
    device = Device(
        id=1,
        slug="test",
        name="Test",
        device_type=DeviceType.LIGHT,
        capabilities={"power": {"type": "bool", "writable": True}},
    )
    from iot_core.main import store as iot_store
    iot_store.add_device(device)
    
    # Выполняем сцену
    result = await DeviceController.execute_scene(scene)
    
    assert "scene" in result
    assert result["scene"] == "movie"

# ---------------------------------------------------------------------------
# Tests: LED → Audio (Визуализатор)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_led_audio_visualizer():
    """LED визуализатор реагирует на аудио"""
    from led_core.main import VisualizerEffect, driver
    import numpy as np
    
    effect = VisualizerEffect()
    
    # Разные аудио-сигналы
    test_signals = [
        np.array([0.1, 0.2, 0.1, 0.2, 0.1, 0.2, 0.1, 0.2]),  # Низкая энергия
        np.array([0.9, 0.8, 0.9, 0.8, 0.9, 0.8, 0.9, 0.8]),  # Высокая энергия
        np.array([0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]),  # Средняя энергия
    ]
    
    for signal in test_signals:
        effect.update_audio(signal)
        pixels = effect.render(driver.pixels, time_sec=0.0)
        
        # Проверяем, что матрица обновлена
        assert pixels.shape == (8, 8, 3)
        # Проверяем, что есть非零值
        assert np.any(pixels > 0)

# ---------------------------------------------------------------------------
# Tests: Dashboard LED Control
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_led_control():
    """Dashboard управляет LED"""
    from dashboard_core.main import dashboard_state, set_led
    
    # Устанавливаем эффект
    result = await set_led(effect="thinking", color="#FFAA00", brightness=80)
    
    assert result["status"] == "ok"
    assert dashboard_state.current_led_effect == "thinking"
    assert dashboard_state.current_led_color == "#FFAA00"
    assert dashboard_state.current_led_brightness == 80

# ---------------------------------------------------------------------------
# Tests: Dashboard Audio Control
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_audio_control():
    """Dashboard управляет аудио"""
    from dashboard_core.main import dashboard_state, set_volume, toggle_mute
    
    # Установка громкости
    result = await set_volume(75)
    assert result["status"] == "ok"
    assert dashboard_state.volume == 75
    
    # Мьют
    result = await toggle_mute()
    assert result["status"] == "ok"
    assert dashboard_state.muted == True
    
    # Снять мьют
    result = await toggle_mute()
    assert dashboard_state.muted == False

# ---------------------------------------------------------------------------
# Tests: Dashboard Timers
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_timers():
    """Dashboard создаёт и удаляет таймеры"""
    from dashboard_core.main import dashboard_state, create_timer, delete_timer
    from pydantic import BaseModel
    
    class TimerRequest(BaseModel):
        name: str = "Test Timer"
        duration_minutes: int = 5
        is_countdown: bool = True
    
    result = await create_timer(TimerRequest())
    assert result["status"] == "created"
    assert len(dashboard_state.timers) > 0
    
    # Удаляем первый созданный таймер
    timer_id = list(dashboard_state.timers.keys())[0]
    result = await delete_timer(timer_id)
    assert result["status"] == "deleted"

# ---------------------------------------------------------------------------
# Tests: WebSocket Hub
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_websocket_hub_broadcast():
    """WebSocket Hub рассылает сообщения"""
    from dashboard_core.main import hub
    from fastapi import WebSocket
    
    # Создаём мок WebSocket
    mock_ws = AsyncMock(spec=WebSocket)
    mock_ws.accept = AsyncMock()
    mock_ws.send_json = AsyncMock()
    
    # Подключаем
    await hub.connect(mock_ws)
    assert len(hub.connections) == 1
    
    # Рассылаем сообщение
    await hub.broadcast({"type": "test", "data": "test"})
    mock_ws.send_json.assert_called_once()
    
    # Отключаем
    hub.disconnect(mock_ws)
    assert len(hub.connections) == 0

# ---------------------------------------------------------------------------
# Tests: Service Manager
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_service_manager_operations():
    """Service Manager выполняет операции"""
    from dashboard_core.main import service_manager
    
    # Получаем все сервисы
    services = service_manager.get_all_services()
    assert len(services) > 0
    
    # Проверяем структуру
    for service in services:
        assert hasattr(service, 'name')
        assert hasattr(service, 'slug')
        assert hasattr(service, 'status')
        assert hasattr(service, 'port')

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
