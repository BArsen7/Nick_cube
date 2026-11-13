"""
Комплексные тесты для Dashboard
Покрытие: ServiceManager, SystemMonitor, WebSocket, все модули
"""

import pytest
import asyncio
import json
import time
from unittest.mock import AsyncMock, patch, MagicMock, Mock
from datetime import datetime, timezone, timedelta
from fastapi import WebSocket, WebSocketDisconnect
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'dashboard-core', 'app'))

from main import (
    ServiceManager, ServiceInfo, SystemMonitor, DashboardState,
    WebSocketHub, TimerCreate, AlarmCreate, StopwatchStartRequest,
    service_manager, dashboard_state, hub,
    # API endpoints
    get_time, list_timers, create_timer, delete_timer,
    list_stopwatches, start_stopwatch, pause_stopwatch, reset_stopwatch,
    list_alarms, create_alarm, delete_alarm,
    bluetooth_status, bluetooth_pair, bluetooth_connect, bluetooth_disconnect,
    get_led_status, set_led, clear_led,
    audio_status, set_volume, toggle_mute,
    websocket_modules,
    # Helpers
    start_service, stop_service, restart_service, toggle_autostart,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_websocket():
    """Mock WebSocket для тестов"""
    ws = AsyncMock(spec=WebSocket)
    ws.accept = AsyncMock()
    ws.send_json = AsyncMock()
    ws.receive_text = AsyncMock(side_effect=[
        json.dumps({"type": "ping"}),
        json.dumps({"type": "led_set", "effect": "idle"}),
        Exception("Disconnect"),
    ])
    return ws

@pytest.fixture
def fresh_dashboard_state():
    """Свежий state для изолированных тестов"""
    original = DashboardState()
    yield original
    # Сброс после теста
    original.timers.clear()
    original.stopwatches.clear()
    original.alarms.clear()
    original.paired_devices.clear()
    original.connected_device = None
    original.current_led_effect = "idle"
    original.current_led_color = "#0088FF"
    original.current_led_brightness = 80
    original.muted = False
    original.volume = 80

# ---------------------------------------------------------------------------
# Tests: ServiceManager
# ---------------------------------------------------------------------------

def test_service_manager_initialization():
    """Инициализация ServiceManager"""
    manager = ServiceManager()
    assert len(manager.services) == 6  # ai-core, music, calendar, iot, led, ollama
    assert "ai-core" in manager.services
    assert "music-core" in manager.services
    assert "calendar-core" in manager.services
    assert "iot-core" in manager.services
    assert "led-core" in manager.services
    assert "ollama" in manager.services

def test_service_manager_load_services():
    """Загрузка конфигурации сервисов"""
    manager = ServiceManager()
    manager._load_services()
    
    # Проверка структуры каждого сервиса
    for slug, cfg in manager.services.items():
        assert "name" in cfg
        assert "slug" in cfg
        assert "port" in cfg
        assert "path" in cfg
        assert "autostart" in cfg

def test_service_manager_get_all_services():
    """Получение списка всех сервисов"""
    manager = ServiceManager()
    services = manager.get_all_services()
    
    assert len(services) == 6
    for service in services:
        assert isinstance(service, ServiceInfo)
        assert hasattr(service, 'name')
        assert hasattr(service, 'slug')
        assert hasattr(service, 'status')
        assert hasattr(service, 'port')
        assert hasattr(service, 'path')
        assert hasattr(service, 'autostart')
        assert hasattr(service, 'health')

def test_service_manager_check_status_running():
    """Проверка статуса running сервиса"""
    manager = ServiceManager()
    
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="running")
        status = manager._check_service_status("ai-core")
        
        assert status["status"] == "running"
        assert status["health"] == "healthy"
        mock_run.assert_called_once()

def test_service_manager_check_status_stopped():
    """Проверка статуса stopped сервиса"""
    manager = ServiceManager()
    
    with patch('subprocess.run') as mock_run:
        mock_run.side_effect = Exception("Container not found")
        status = manager._check_service_status("nonexistent")
        
        assert status["status"] == "stopped"
        assert status["health"] == "unknown"

def test_service_manager_start_service():
    """Запуск сервиса"""
    manager = ServiceManager()
    
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="Started")
        result = asyncio.run(manager.start_service("ai-core"))
        
        assert result["status"] == "ok"
        mock_run.assert_called_once()

def test_service_manager_start_service_not_found():
    """Запуск несуществующего сервиса"""
    manager = ServiceManager()
    
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(manager.start_service("nonexistent"))
    
    assert exc_info.value.status_code == 404

def test_service_manager_stop_service():
    """Остановка сервиса"""
    manager = ServiceManager()
    
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        result = asyncio.run(manager.stop_service("ai-core"))
        
        assert result["status"] == "ok"

def test_service_manager_stop_service_not_found():
    """Остановка несуществующего сервиса"""
    manager = ServiceManager()
    
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(manager.stop_service("nonexistent"))
    
    assert exc_info.value.status_code == 404

def test_service_manager_restart_service():
    """Перезапуск сервиса"""
    manager = ServiceManager()
    
    with patch.object(manager, 'stop_service') as mock_stop, \
         patch.object(manager, 'start_service') as mock_start:
        
        mock_stop.return_value = asyncio.sleep(0, result={"status": "ok"})
        mock_start.return_value = asyncio.sleep(0, result={"status": "ok"})
        
        result = asyncio.run(manager.restart_service("ai-core"))
        
        assert result["status"] == "ok"

def test_service_manager_toggle_autostart():
    """Переключение автозапуска"""
    manager = ServiceManager()
    
    original_autostart = manager.services["ai-core"]["autostart"]
    result = asyncio.run(manager.toggle_autostart("ai-core"))
    
    assert result["status"] == "ok"
    assert result["autostart"] == (not original_autostart)
    assert manager.services["ai-core"]["autostart"] == (not original_autostart)
    
    # Восстановить
    manager.services["ai-core"]["autostart"] = original_autostart

def test_service_manager_toggle_autostart_not_found():
    """Переключение автозапуска несуществующего сервиса"""
    manager = ServiceManager()
    
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(manager.toggle_autostart("nonexistent"))
    
    assert exc_info.value.status_code == 404

# ---------------------------------------------------------------------------
# Tests: SystemMonitor
# ---------------------------------------------------------------------------

def test_system_monitor_get_system_info():
    """Получение системной информации"""
    info = SystemMonitor.get_system_info()
    
    # Проверка всех полей
    assert "cpu_percent" in info
    assert "memory" in info
    assert "temperature" in info
    assert "disk" in info
    assert "uptime" in info
    assert "timestamp" in info
    
    # Проверка типов
    assert isinstance(info["cpu_percent"], float)
    assert isinstance(info["memory"], dict)
    assert isinstance(info["temperature"], (int, float))
    assert isinstance(info["disk"], dict)
    assert isinstance(info["uptime"], str)
    assert isinstance(info["timestamp"], str)

def test_system_monitor_memory_info():
    """Проверка информации о памяти"""
    info = SystemMonitor.get_system_info()
    mem = info["memory"]
    
    assert "total" in mem
    assert "used" in mem
    assert "free" in mem
    assert "percent" in mem
    
    # Проверка значений
    assert mem["total"] >= 0
    assert mem["used"] >= 0
    assert mem["free"] >= 0
    assert 0 <= mem["percent"] <= 100

def test_system_monitor_cpu_info():
    """Проверка информации о CPU"""
    info = SystemMonitor.get_system_info()
    
    assert 0 <= info["cpu_percent"] <= 100

def test_system_monitor_temperature():
    """Проверка температуры"""
    info = SystemMonitor.get_system_info()
    
    # Температура должна быть >= 0
    assert info["temperature"] >= 0

def test_system_monitor_disk():
    """Проверка информации о диске"""
    info = SystemMonitor.get_system_info()
    disk = info["disk"]
    
    assert "total" in disk
    assert "used" in disk
    assert "free" in disk
    assert "percent" in disk
    
    assert disk["total"] >= 0
    assert 0 <= disk["percent"] <= 100

def test_system_monitor_uptime():
    """Проверка uptime"""
    info = SystemMonitor.get_system_info()
    
    # Uptime должен быть в формате "Xh Ym" или "--"
    assert isinstance(info["uptime"], str)
    assert len(info["uptime"]) > 0

def test_system_monitor_timestamp():
    """Проверка timestamp"""
    info = SystemMonitor.get_system_info()
    
    # Должен быть валидный ISO формат
    try:
        datetime.fromisoformat(info["timestamp"])
    except ValueError:
        pytest.fail("Невалидный timestamp формат")

# ---------------------------------------------------------------------------
# Tests: Dashboard State
# ---------------------------------------------------------------------------

def test_dashboard_state_initialization():
    """Инициализация DashboardState"""
    state = DashboardState()
    
    assert len(state.timers) == 0
    assert len(state.stopwatches) == 0
    assert len(state.alarms) == 0
    assert len(state.paired_devices) == 0
    assert state.connected_device is None
    assert state.current_led_effect == "idle"
    assert state.current_led_color == "#0088FF"
    assert state.current_led_brightness == 80
    assert state.muted == False
    assert state.volume == 80

# ---------------------------------------------------------------------------
# Tests: WebSocket Hub
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_websocket_hub_connect():
    """Подключение WebSocket"""
    hub_instance = WebSocketHub()
    mock_ws = AsyncMock(spec=WebSocket)
    mock_ws.accept = AsyncMock()
    
    await hub_instance.connect(mock_ws)
    
    assert len(hub_instance.connections) == 1
    mock_ws.accept.assert_called_once()

@pytest.mark.asyncio
async def test_websocket_hub_disconnect():
    """Отключение WebSocket"""
    hub_instance = WebSocketHub()
    mock_ws = AsyncMock(spec=WebSocket)
    
    hub_instance.connections.append(mock_ws)
    hub_instance.disconnect(mock_ws)
    
    assert len(hub_instance.connections) == 0

@pytest.mark.asyncio
async def test_websocket_hub_broadcast():
    """Рассылка сообщений"""
    hub_instance = WebSocketHub()
    mock_ws1 = AsyncMock(spec=WebSocket)
    mock_ws1.send_json = AsyncMock()
    mock_ws2 = AsyncMock(spec=WebSocket)
    mock_ws2.send_json = AsyncMock(side_effect=Exception("Connection error"))
    
    hub_instance.connections = [mock_ws1, mock_ws2]
    
    await hub_instance.broadcast({"type": "test", "data": "message"})
    
    # mock_ws1 должен получить сообщение
    mock_ws1.send_json.assert_called_once_with({"type": "test", "data": "message"})
    
    # mock_ws2 должен быть удалён
    assert len(hub_instance.connections) == 1
    assert mock_ws2 not in hub_instance.connections

# ---------------------------------------------------------------------------
# Tests: Time API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_time():
    """Получение текущего времени"""
    result = await get_time()
    
    assert "time" in result
    assert "date" in result
    assert "timezone" in result
    assert result["timezone"] == "Europe/Moscow"
    
    # Проверка формата времени
    try:
        datetime.strptime(result["time"], "%H:%M:%S")
    except ValueError:
        pytest.fail("Невалидный формат времени")

# ---------------------------------------------------------------------------
# Tests: Timers API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_timer(fresh_dashboard_state):
    """Создание таймера"""
    request = TimerCreate(name="Таймер 1", duration_minutes=5)
    result = await create_timer(request)
    
    assert result["status"] == "created"
    assert "id" in result
    assert len(fresh_dashboard_state.timers) == 1
    
    timer = list(fresh_dashboard_state.timers.values())[0]
    assert timer["name"] == "Таймер 1"
    assert timer["duration_minutes"] == 5
    assert timer["is_countdown"] == True
    assert timer["completed"] == False

@pytest.mark.asyncio
async def test_list_timers_empty(fresh_dashboard_state):
    """Список пустых таймеров"""
    result = await list_timers()
    assert result["timers"] == []

@pytest.mark.asyncio
async def test_list_timers_with_items(fresh_dashboard_state):
    """Список таймеров с элементами"""
    await create_timer(TimerCreate(name="Timer 1", duration_minutes=5))
    await create_timer(TimerCreate(name="Timer 2", duration_minutes=10))
    
    result = await list_timers()
    assert len(result["timers"]) == 2

@pytest.mark.asyncio
async def test_delete_timer(fresh_dashboard_state):
    """Удаление таймера"""
    # Создать таймер
    result = await create_timer(TimerCreate(name="Timer 1", duration_minutes=5))
    timer_id = result["id"]
    
    assert len(fresh_dashboard_state.timers) == 1
    
    # Удалить
    result = await delete_timer(timer_id)
    assert result["status"] == "deleted"
    assert len(fresh_dashboard_state.timers) == 0

@pytest.mark.asyncio
async def test_delete_timer_not_found(fresh_dashboard_state):
    """Удаление несуществующего таймера"""
    with pytest.raises(HTTPException) as exc_info:
        await delete_timer("nonexistent-id")
    
    assert exc_info.value.status_code == 404

# ---------------------------------------------------------------------------
# Tests: Stopwatches API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_start_stopwatch(fresh_dashboard_state):
    """Запуск секундомера"""
    request = StopwatchStartRequest(name="Мой секундомер")
    result = await start_stopwatch(request)
    
    assert result["status"] == "started"
    assert "id" in result
    assert len(fresh_dashboard_state.stopwatches) == 1
    
    sw = list(fresh_dashboard_state.stopwatches.values())[0]
    assert sw["name"] == "Мой секундомер"
    assert sw["is_running"] == True
    assert sw["elapsed_seconds"] == 0

@pytest.mark.asyncio
async def test_list_stopwatches_empty(fresh_dashboard_state):
    """Список пустых секундомеров"""
    result = await list_stopwatches()
    assert result["stopwatches"] == []

@pytest.mark.asyncio
async def test_pause_stopwatch(fresh_dashboard_state):
    """Пауза секундомера"""
    # Создать
    result = await start_stopwatch(StopwatchStartRequest())
    sw_id = result["id"]
    
    # Пауза
    result = await pause_stopwatch(sw_id)
    assert result["status"] == "paused"
    
    sw = fresh_dashboard_state.stopwatches[sw_id]
    assert sw["is_running"] == False

@pytest.mark.asyncio
async def test_pause_stopwatch_not_found(fresh_dashboard_state):
    """Пауза несуществующего секундомера"""
    with pytest.raises(HTTPException) as exc_info:
        await pause_stopwatch("nonexistent-id")
    
    assert exc_info.value.status_code == 404

@pytest.mark.asyncio
async def test_reset_stopwatch(fresh_dashboard_state):
    """Сброс секундомера"""
    # Создать
    result = await start_stopwatch(StopwatchStartRequest())
    sw_id = result["id"]
    
    # Установить некоторое время
    fresh_dashboard_state.stopwatches[sw_id]["elapsed_seconds"] = 100
    
    # Сброс
    result = await reset_stopwatch(sw_id)
    assert result["status"] == "reset"
    
    sw = fresh_dashboard_state.stopwatches[sw_id]
    assert sw["elapsed_seconds"] == 0
    assert sw["is_running"] == True

# ---------------------------------------------------------------------------
# Tests: Alarms API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_alarm(fresh_dashboard_state):
    """Создание будильника"""
    request = AlarmCreate(time="07:00", label="Проснуться", enabled=True)
    result = await create_alarm(request)
    
    assert result["status"] == "created"
    assert "id" in result
    assert len(fresh_dashboard_state.alarms) == 1
    
    alarm = fresh_dashboard_state.alarms[0]
    assert alarm["time"] == "07:00"
    assert alarm["label"] == "Проснуться"
    assert alarm["enabled"] == True
    assert alarm["triggered"] == False

@pytest.mark.asyncio
async def test_list_alarms_empty(fresh_dashboard_state):
    """Список пустых будильников"""
    result = await list_alarms()
    assert result["alarms"] == []

@pytest.mark.asyncio
async def test_list_alarms_with_items(fresh_dashboard_state):
    """Список будильников с элементами"""
    await create_alarm(AlarmCreate(time="07:00", label="Будильник 1"))
    await create_alarm(AlarmCreate(time="08:00", label="Будильник 2"))
    
    result = await list_alarms()
    assert len(result["alarms"]) == 2

@pytest.mark.asyncio
async def test_delete_alarm(fresh_dashboard_state):
    """Удаление будильника"""
    # Создать
    result = await create_alarm(AlarmCreate(time="07:00"))
    alarm_id = result["id"]
    
    assert len(fresh_dashboard_state.alarms) == 1
    
    # Удалить
    result = await delete_alarm(alarm_id)
    assert result["status"] == "deleted"
    assert len(fresh_dashboard_state.alarms) == 0

# ---------------------------------------------------------------------------
# Tests: Bluetooth API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_bluetooth_status_empty(fresh_dashboard_state):
    """Статус Bluetooth без устройств"""
    result = await bluetooth_status()
    
    assert result["enabled"] == True
    assert result["paired_devices"] == []
    assert result["connected_device"] is None

@pytest.mark.asyncio
async def test_bluetooth_pair(fresh_dashboard_state):
    """Сопряжение с устройством"""
    result = await bluetooth_pair(mac="AA:BB:CC:DD:EE:FF", name="Phone")
    
    assert result["status"] == "paired"
    assert "device" in result
    assert len(fresh_dashboard_state.paired_devices) == 1
    
    device = fresh_dashboard_state.paired_devices[0]
    assert device["mac"] == "AA:BB:CC:DD:EE:FF"
    assert device["name"] == "Phone"
    assert device["connected"] == False

@pytest.mark.asyncio
async def test_bluetooth_pair_default_name(fresh_dashboard_state):
    """Сопряжение с именем по умолчанию"""
    result = await bluetooth_pair(mac="AA:BB:CC:DD:EE:FF")
    
    device = fresh_dashboard_state.paired_devices[0]
    assert device["name"] == "AA:BB:CC:DD:EE:FF"

@pytest.mark.asyncio
async def test_bluetooth_connect(fresh_dashboard_state):
    """Подключение устройства"""
    # Сначала сопрячь
    await bluetooth_pair(mac="AA:BB:CC:DD:EE:FF", name="Phone")
    
    # Подключить
    result = await bluetooth_connect("AA:BB:CC:DD:EE:FF")
    
    assert result["status"] == "connected"
    assert result["mac"] == "AA:BB:CC:DD:EE:FF"
    assert fresh_dashboard_state.connected_device == "AA:BB:CC:DD:EE:FF"
    
    device = fresh_dashboard_state.paired_devices[0]
    assert device["connected"] == True

@pytest.mark.asyncio
async def test_bluetooth_disconnect(fresh_dashboard_state):
    """Отключение устройства"""
    # Сначала подключить
    await bluetooth_pair(mac="AA:BB:CC:DD:EE:FF", name="Phone")
    await bluetooth_connect("AA:BB:CC:DD:EE:FF")
    
    # Отключить
    result = await bluetooth_disconnect()
    
    assert result["status"] == "disconnected"
    assert fresh_dashboard_state.connected_device is None

# ---------------------------------------------------------------------------
# Tests: LED API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_led_status(fresh_dashboard_state):
    """Статус LED"""
    result = await get_led_status()
    
    assert result["effect"] == "idle"
    assert result["color"] == "#0088FF"
    assert result["brightness"] == 80

@pytest.mark.asyncio
async def test_set_led_effect(fresh_dashboard_state):
    """Установка эффекта LED"""
    result = await set_led(effect="thinking", color="#FFAA00", brightness=90)
    
    assert result["status"] == "ok"
    assert fresh_dashboard_state.current_led_effect == "thinking"
    assert fresh_dashboard_state.current_led_color == "#FFAA00"
    assert fresh_dashboard_state.current_led_brightness == 90

@pytest.mark.asyncio
async def test_set_led_defaults(fresh_dashboard_state):
    """Установка LED с параметрами по умолчанию"""
    result = await set_led()
    
    assert result["status"] == "ok"
    assert fresh_dashboard_state.current_led_effect == "idle"
    assert fresh_dashboard_state.current_led_color == "#0088FF"
    assert fresh_dashboard_state.current_led_brightness == 80

@pytest.mark.asyncio
async def test_clear_led(fresh_dashboard_state):
    """Выключение LED"""
    # Сначала включить
    await set_led(effect="thinking", brightness=80)
    
    # Выключить
    result = await clear_led()
    
    assert result["status"] == "ok"
    assert fresh_dashboard_state.current_led_effect == "idle"
    assert fresh_dashboard_state.current_led_brightness == 0

# ---------------------------------------------------------------------------
# Tests: Audio API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_audio_status(fresh_dashboard_state):
    """Статус аудио"""
    result = await audio_status()
    
    assert result["muted"] == False
    assert result["volume"] == 80
    assert result["device"] == "USB Audio 5.1"

@pytest.mark.asyncio
async def test_set_volume(fresh_dashboard_state):
    """Установка громкости"""
    result = await set_volume(75)
    
    assert result["status"] == "ok"
    assert result["volume"] == 75
    assert fresh_dashboard_state.volume == 75

@pytest.mark.asyncio
async def test_set_volume_clamping_min(fresh_dashboard_state):
    """Громкость не ниже 0"""
    result = await set_volume(-10)
    
    assert result["volume"] == 0
    assert fresh_dashboard_state.volume == 0

@pytest.mark.asyncio
async def test_set_volume_clamping_max(fresh_dashboard_state):
    """Громкость не выше 100"""
    result = await set_volume(150)
    
    assert result["volume"] == 100
    assert fresh_dashboard_state.volume == 100

@pytest.mark.asyncio
async def test_toggle_mute(fresh_dashboard_state):
    """Вкл/выкл мьют"""
    # Сначала выкл
    result = await toggle_mute()
    assert result["status"] == "ok"
    assert result["muted"] == True
    assert fresh_dashboard_state.muted == True
    
    # Потом вкл
    result = await toggle_mute()
    assert result["muted"] == False
    assert fresh_dashboard_state.muted == False

# ---------------------------------------------------------------------------
# Tests: WebSocket Modules
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_websocket_modules_ping(mock_websocket):
    """WebSocket ping/pong"""
    # Перезапустить side_effect для этого теста
    mock_websocket.receive_text = AsyncMock(side_effect=[
        json.dumps({"type": "ping"}),
        Exception("Disconnect"),
    ])
    
    await websocket_modules(mock_websocket)
    
    # Должен получить pong
    calls = mock_websocket.send_json.call_args_list
    assert len(calls) >= 1
    first_call = calls[0][0][0]
    assert first_call["type"] == "pong"

@pytest.mark.asyncio
async def test_websocket_modules_led_set(mock_websocket):
    """WebSocket LED control"""
    fresh_state = DashboardState()
    
    # Мокаем set_led
    with patch('main.set_led', new_callable=AsyncMock) as mock_set_led, \
         patch('main.get_led_status', new_callable=AsyncMock) as mock_get_status, \
         patch('main.hub', fresh_state):
        
        mock_set_led.return_value = asyncio.sleep(0, result={"status": "ok"})
        mock_get_status.return_value = asyncio.sleep(0, result={"effect": "idle"})
        
        mock_websocket.receive_text = AsyncMock(side_effect=[
            json.dumps({"type": "led_set", "effect": "thinking", "color": "#FF0000", "brightness": 100}),
            Exception("Disconnect"),
        ])
        
        await websocket_modules(mock_websocket)
        
        mock_set_led.assert_called_once()
        call_args = mock_set_led.call_args[1]
        assert call_args["effect"] == "thinking"
        assert call_args["color"] == "#FF0000"
        assert call_args["brightness"] == 100

@pytest.mark.asyncio
async def test_websocket_modules_disconnect(mock_websocket):
    """WebSocket disconnect"""
    hub_instance = WebSocketHub()
    hub_instance.connections.append(mock_websocket)
    
    mock_websocket.receive_text = AsyncMock(side_effect=Exception("Disconnect"))
    
    await websocket_modules(mock_websocket)
    
    assert len(hub_instance.connections) == 0

# ---------------------------------------------------------------------------
# Tests: API Helpers (start, stop, restart, autostart)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_start_service():
    """API helper: start_service"""
    with patch('main.service_manager') as mock_manager:
        mock_manager.start_service = AsyncMock(return_value={"status": "ok"})
        
        result = await start_service("ai-core")
        
        assert result["status"] == "ok"
        mock_manager.start_service.assert_called_once_with("ai-core")

@pytest.mark.asyncio
async def test_stop_service():
    """API helper: stop_service"""
    with patch('main.service_manager') as mock_manager:
        mock_manager.stop_service = AsyncMock(return_value={"status": "ok"})
        
        result = await stop_service("ai-core")
        
        assert result["status"] == "ok"
        mock_manager.stop_service.assert_called_once_with("ai-core")

@pytest.mark.asyncio
async def test_restart_service():
    """API helper: restart_service"""
    with patch('main.service_manager') as mock_manager:
        mock_manager.restart_service = AsyncMock(return_value={"status": "ok"})
        
        result = await restart_service("ai-core")
        
        assert result["status"] == "ok"
        mock_manager.restart_service.assert_called_once_with("ai-core")

@pytest.mark.asyncio
async def test_toggle_autostart():
    """API helper: toggle_autostart"""
    with patch('main.service_manager') as mock_manager:
        mock_manager.toggle_autostart = AsyncMock(return_value={"status": "ok", "autostart": True})
        
        result = await toggle_autostart("ai-core")
        
        assert result["status"] == "ok"
        assert result["autostart"] == True
        mock_manager.toggle_autostart.assert_called_once_with("ai-core")

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
