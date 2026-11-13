"""
Тесты для IoT Контроллера
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from main import (
    Device, DeviceCreate, DeviceType, Protocol,
    IoTStore, DeviceController, Scene,
    store as iot_store, config,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def store():
    return IoTStore()

@pytest.fixture
def sample_device():
    return Device(
        id=0,
        slug="test_light",
        name="Test Light",
        device_type=DeviceType.LIGHT,
        room_id=1,
        protocol=Protocol.HTTP,
        address="192.168.1.50",
        port=80,
        capabilities={
            "power": {"type": "bool", "writable": True},
            "brightness": {"type": "int", "min": 0, "max": 255, "writable": True},
        },
    )

# ---------------------------------------------------------------------------
# Tests: Data Models
# ---------------------------------------------------------------------------

def test_device_creation(sample_device):
    """Создание устройства"""
    assert sample_device.slug == "test_light"
    assert sample_device.device_type == DeviceType.LIGHT
    assert sample_device.protocol == Protocol.HTTP
    assert "power" in sample_device.capabilities

# ---------------------------------------------------------------------------
# Tests: IoT Store
# ---------------------------------------------------------------------------

def test_add_device(store, sample_device):
    """Добавление устройства"""
    added = store.add_device(sample_device)
    assert added.id > 0
    assert len(store.devices) == 1
    assert added.id in store.states

def test_get_device(store, sample_device):
    """Получение устройства"""
    added = store.add_device(sample_device)
    device = store.get_device(added.id)
    assert device is not None
    assert device.name == "Test Light"

def test_list_devices(store, sample_device):
    """Список устройств"""
    store.add_device(sample_device)
    devices = store.get_devices()
    assert len(devices) == 1

def test_list_devices_by_type(store, sample_device):
    """Фильтрация по типу"""
    store.add_device(sample_device)
    devices = store.get_devices(device_type=DeviceType.LIGHT)
    assert len(devices) == 1

def test_update_device(store, sample_device):
    """Обновление устройства"""
    added = store.add_device(sample_device)
    updated = store.update_device(added.id, {"name": "Updated"})
    assert updated.name == "Updated"

def test_delete_device(store, sample_device):
    """Удаление устройства"""
    added = store.add_device(sample_device)
    result = store.delete_device(added.id)
    assert result == True
    assert store.get_device(added.id) is None

# ---------------------------------------------------------------------------
# Tests: Rooms
# ---------------------------------------------------------------------------

def test_rooms_initialization(store):
    """Предопределённые комнаты"""
    assert 1 in store.rooms
    assert store.rooms[1] == "Гостиная"
    assert 4 in store.rooms

# ---------------------------------------------------------------------------
# Tests: Scenes
# ---------------------------------------------------------------------------

def test_scenes_initialization(store):
    """Предопределённые сцены"""
    assert len(store.scenes) == 4
    scene_slugs = [s.slug for s in store.scenes.values()]
    assert "good_morning" in scene_slugs
    assert "movie" in scene_slugs
    assert "away" in scene_slugs
    assert "sleep" in scene_slugs

def test_add_scene(store):
    """Создание сцены"""
    scene = Scene(
        id=0,
        slug="custom_scene",
        name="Custom Scene",
        actions=[{"type": "set_state", "device_type": "light", "values": {"power": True}}],
    )
    added = store.add_scene(scene)
    assert added.id > 0
    assert len(store.scenes) == 5  # 4 default + 1

# ---------------------------------------------------------------------------
# Tests: Device Controller
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_scene_away():
    """Выполнение сцены 'Ушёл'"""
    # Устройство для теста
    device = Device(
        id=1, slug="test", name="Test",
        device_type=DeviceType.LIGHT,
        capabilities={"power": {"type": "bool", "writable": True}},
    )
    iot_store.add_device(device)

    scene = Scene(
        id=1, slug="test", name="Test",
        actions=[{"type": "set_state", "device_type": "light", "values": {"power": False}}],
    )
    result = await DeviceController.execute_scene(scene)
    assert "scene" in result
    assert result["scene"] == "test"

# ---------------------------------------------------------------------------
# Tests: Telemetry
# ---------------------------------------------------------------------------

def test_add_telemetry(store):
    """Добавление телеметрии"""
    device = Device(
        id=0, slug="sensor", name="Sensor",
        device_type=DeviceType.SENSOR,
        capabilities={"temperature": {"type": "float", "writable": False}},
    )
    store.add_device(device)

    telemetry = {
        "device_id": 1,
        "capability": "temperature",
        "value": 23.5,
    }
    point = store.add_telemetry(type('TelemetryPoint', (), telemetry)())

def test_get_telemetry(store):
    """Получение телеметрии"""
    # Заглушка — проверка что метод существует и возвращает list
    points = store.get_telemetry(999)  # несуществующее устройство
    assert isinstance(points, list)

# ---------------------------------------------------------------------------
# Tests: WebSocket Hub
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_websocket_hub():
    """WebSocket Hub"""
    from main import hub
    assert hub is not None
    assert isinstance(hub.connections, list)

# ---------------------------------------------------------------------------
# Tests: Configuration
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Конфигурация по умолчанию"""
    assert config.port == 8004
    assert config.service_name == "iot-core"

# ---------------------------------------------------------------------------
# Tests: App Initialization
# ---------------------------------------------------------------------------

def test_app_initialization():
    """Инициализация FastAPI"""
    from main import app
    assert app.title == "Чудо-Куб IoT Контроллер"
    assert app.version == "1.0.0"

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
