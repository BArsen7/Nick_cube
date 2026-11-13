"""
Комплексные тесты для IoT Core
Покрытие: Drivers, Factory, Scenes, Automation
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'iot-core', 'app'))

from main import (
    Device, DeviceCreate, DeviceType, Protocol,
    IoTStore, DeviceController, DriverFactory,
    HTTPDriver, MQTTDriver, WebSocketDriver,
    DeviceCapability, Scene, AutomationRule,
    store as iot_store, config,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def fresh_store():
    """Свежий IoTStore для изолированных тестов"""
    store = IoTStore()
    return store

@pytest.fixture
def sample_light_device():
    """Пример устройства — свет"""
    return Device(
        id=0,
        slug="living_room_light",
        name="Свет в гостиной",
        device_type=DeviceType.LIGHT,
        room_id=1,
        protocol=Protocol.HTTP,
        address="192.168.1.50",
        port=80,
        capabilities={
            "power": {"type": "bool", "writable": True},
            "brightness": {"type": "int", "min": 0, "max": 255, "writable": True},
        },
        driver_config={
            "state_path": "/api/state",
            "command_path": "/api/set",
        },
    )

@pytest.fixture
def sample_sensor_device():
    """Пример устройства — датчик"""
    return Device(
        id=0,
        slug="temp_sensor",
        name="Датчик температуры",
        device_type=DeviceType.SENSOR,
        room_id=2,
        protocol=Protocol.MQTT,
        address="192.168.1.60",
        capabilities={
            "temperature": {"type": "float", "unit": "°C", "writable": False},
            "humidity": {"type": "float", "unit": "%", "writable": False},
        },
    )

@pytest.fixture
def populated_store(sample_light_device, sample_sensor_device):
    """Store с заполненными данными"""
    store = IoTStore()
    store.add_device(sample_light_device)
    store.add_device(sample_sensor_device)
    return store

# ---------------------------------------------------------------------------
# Tests: Data Models
# ---------------------------------------------------------------------------

def test_device_creation(sample_light_device):
    """Создание устройства"""
    assert sample_light_device.slug == "living_room_light"
    assert sample_light_device.device_type == DeviceType.LIGHT
    assert sample_light_device.protocol == Protocol.HTTP
    assert sample_light_device.address == "192.168.1.50"
    assert sample_light_device.port == 80
    assert "power" in sample_light_device.capabilities
    assert "brightness" in sample_light_device.capabilities

def test_device_type_enum():
    """Enum DeviceType"""
    assert DeviceType.LIGHT.value == "light"
    assert DeviceType.RELAY.value == "relay"
    assert DeviceType.SENSOR.value == "sensor"
    assert DeviceType.CLIMATE.value == "climate"
    assert DeviceType.DISPLAY.value == "display"
    assert DeviceType.CUSTOM.value == "custom"

def test_protocol_enum():
    """Enum Protocol"""
    assert Protocol.HTTP.value == "http"
    assert Protocol.MQTT.value == "mqtt"
    assert Protocol.WEBSOCKET.value == "websocket"
    assert Protocol.UDP.value == "udp"

# ---------------------------------------------------------------------------
# Tests: IoTStore
# ---------------------------------------------------------------------------

def test_store_initialization(fresh_store):
    """Инициализация IoTStore"""
    assert len(fresh_store.devices) == 0
    assert len(fresh_store.states) == 0
    assert len(fresh_store.telemetry) == 0
    assert len(fresh_store.scenes) == 4  # 4 предустановленные сцены
    assert len(fresh_store.automations) == 0
    assert len(fresh_store.rooms) == 4  # 4 комнаты

def test_add_device(populated_store, sample_light_device):
    """Добавление устройства"""
    initial_count = len(populated_store.devices)
    added = populated_store.add_device(sample_light_device)
    
    assert len(populated_store.devices) == initial_count + 1
    assert added.id > 0
    assert added.id in populated_store.states

def test_get_device(populated_store):
    """Получение устройства"""
    device = populated_store.get_device(1)
    assert device is not None
    assert device.slug == "living_room_light"

def test_get_device_not_found(populated_store):
    """Получение несуществующего устройства"""
    device = populated_store.get_device(9999)
    assert device is None

def test_list_devices(populated_store):
    """Список устройств"""
    devices = populated_store.get_devices()
    assert len(devices) == 2

def test_list_devices_by_type(populated_store):
    """Фильтрация по типу"""
    devices = populated_store.get_devices(device_type=DeviceType.LIGHT)
    assert len(devices) == 1
    assert devices[0].device_type == DeviceType.LIGHT

def test_list_devices_by_protocol(populated_store):
    """Фильтрация по протоколу"""
    http_devices = populated_store.get_devices(protocol=Protocol.HTTP)
    assert len(http_devices) == 1
    assert http_devices[0].protocol == Protocol.HTTP
    
    mqtt_devices = populated_store.get_devices(protocol=Protocol.MQTT)
    assert len(mqtt_devices) == 1
    assert mqtt_devices[0].protocol == Protocol.MQTT

def test_list_devices_by_room(populated_store):
    """Фильтрация по комнате"""
    room1_devices = populated_store.get_devices(room_id=1)
    assert len(room1_devices) == 1
    assert room1_devices[0].room_id == 1

def test_list_devices_enabled_filter(populated_store):
    """Фильтрация по enabled"""
    enabled_devices = populated_store.get_devices(enabled=True)
    assert len(enabled_devices) == 2
    
    disabled_devices = populated_store.get_devices(enabled=False)
    assert len(disabled_devices) == 0

def test_update_device(populated_store, sample_light_device):
    """Обновление устройства"""
    updated = populated_store.update_device(1, {"name": "Updated Name"})
    assert updated is not None
    assert updated.name == "Updated Name"

def test_update_device_not_found(populated_store):
    """Обновление несуществующего устройства"""
    updated = populated_store.update_device(9999, {"name": "Test"})
    assert updated is None

def test_delete_device(populated_store):
    """Удаление устройства"""
    initial_count = len(populated_store.devices)
    result = populated_store.delete_device(1)
    
    assert result == True
    assert len(populated_store.devices) == initial_count - 1
    assert 1 not in populated_store.devices
    assert 1 not in populated_store.states

def test_delete_device_not_found(populated_store):
    """Удаление несуществующего устройства"""
    result = populated_store.delete_device(9999)
    assert result == False

# ---------------------------------------------------------------------------
# Tests: Rooms
# ---------------------------------------------------------------------------

def test_rooms_initialization(fresh_store):
    """Предопределённые комнаты"""
    assert 1 in fresh_store.rooms
    assert fresh_store.rooms[1] == "Гостиная"
    assert 2 in fresh_store.rooms
    assert fresh_store.rooms[2] == "Спальня"
    assert 3 in fresh_store.rooms
    assert fresh_store.rooms[3] == "Кухня"
    assert 4 in fresh_store.rooms
    assert fresh_store.rooms[4] == "Офис"

# ---------------------------------------------------------------------------
# Tests: Scenes
# ---------------------------------------------------------------------------

def test_scenes_initialization(fresh_store):
    """Предопределённые сцены"""
    assert len(fresh_store.scenes) == 4
    
    scene_slugs = [s.slug for s in fresh_store.scenes.values()]
    assert "good_morning" in scene_slugs
    assert "movie" in scene_slugs
    assert "away" in scene_slugs
    assert "sleep" in scene_slugs

def test_get_scene(fresh_store):
    """Получение сцены"""
    scene = fresh_store.scenes.get(1)
    assert scene is not None
    assert scene.name == "Доброе утро"

def test_add_scene(fresh_store):
    """Добавление сцены"""
    scene = Scene(
        id=0,
        slug="custom_scene",
        name="Custom Scene",
        actions=[{"type": "set_state", "device_type": "light", "values": {"power": True}}],
    )
    added = fresh_store.add_scene(scene)
    
    assert added.id > 0
    assert len(fresh_store.scenes) == 5

def test_scene_actions_structure():
    """Структура действий сцены"""
    scene = Scene(
        id=1,
        slug="test",
        name="Test",
        actions=[
            {"type": "set_state", "device_type": "light", "values": {"power": True}},
            {"type": "delay", "seconds": 5},
            {"type": "set_state", "device_type": "light", "values": {"power": False}},
        ],
    )
    
    assert len(scene.actions) == 3
    assert scene.actions[0]["type"] == "set_state"
    assert scene.actions[1]["type"] == "delay"
    assert scene.actions[2]["type"] == "set_state"

# ---------------------------------------------------------------------------
# Tests: Telemetry
# ---------------------------------------------------------------------------

def test_add_telemetry(populated_store):
    """Добавление точки телеметрии"""
    from main import TelemetryPoint
    
    telemetry = TelemetryPoint(
        id=0,
        device_id=1,
        capability="temperature",
        value=23.5,
        recorded_at="2026-11-13T10:00:00Z",
    )
    added = populated_store.add_telemetry(telemetry)
    
    assert added.id > 0
    assert len(populated_store.telemetry) == 1

def test_get_telemetry(populated_store):
    """Получение телеметрии"""
    # Добавить точки
    from main import TelemetryPoint
    for i in range(5):
        populated_store.add_telemetry(TelemetryPoint(
            id=0, device_id=1, capability="temperature",
            value=20.0 + i, recorded_at="2026-11-13T10:00:00Z",
        ))
    
    points = populated_store.get_telemetry(1, limit=3)
    assert len(points) == 3

def test_get_telemetry_by_capability(populated_store):
    """Получение телеметрии по capability"""
    # Добавить точки разных capability
    from main import TelemetryPoint
    populated_store.add_telemetry(TelemetryPoint(
        id=0, device_id=1, capability="temperature", value=20.0,
        recorded_at="2026-11-13T10:00:00Z",
    ))
    populated_store.add_telemetry(TelemetryPoint(
        id=0, device_id=1, capability="humidity", value=50.0,
        recorded_at="2026-11-13T10:00:00Z",
    ))
    
    temp_points = populated_store.get_telemetry(1, capability="temperature")
    assert len(temp_points) == 1
    assert temp_points[0].capability == "temperature"
    
    hum_points = populated_store.get_telemetry(1, capability="humidity")
    assert len(hum_points) == 1
    assert hum_points[0].capability == "humidity"

def test_get_telemetry_not_found(populated_store):
    """Получение телеметрии для несуществующего устройства"""
    points = populated_store.get_telemetry(9999)
    assert points == []

# ---------------------------------------------------------------------------
# Tests: Automation
# ---------------------------------------------------------------------------

def test_add_automation(fresh_store):
    """Добавление автоматизации"""
    rule = AutomationRule(
        id=0,
        slug="auto_test",
        name="Test Automation",
        trigger={"type": "state_changed"},
        actions=[{"type": "set_state"}],
    )
    added = fresh_store.add_automation(rule)
    
    assert added.id > 0
    assert len(fresh_store.automations) == 1

def test_list_automations(fresh_store):
    """Список автоматизаций"""
    # Добавить автоматизации
    fresh_store.add_automation(AutomationRule(id=0, slug="auto1", name="Auto 1"))
    fresh_store.add_automation(AutomationRule(id=0, slug="auto2", name="Auto 2"))
    
    rules = fresh_store.get_devices if False else list(fresh_store.automations.values())
    assert len(rules) == 2

# ---------------------------------------------------------------------------
# Tests: Device Driver
# ---------------------------------------------------------------------------

def test_validate_values_writable():
    """Валидация writable capabilities"""
    device = Device(
        id=1,
        slug="test",
        name="Test",
        device_type=DeviceType.CUSTOM,
        capabilities={
            "power": {"type": "bool", "writable": True},
        },
    )
    driver = HTTPDriver(device)
    
    # Не должно вызвать ошибку
    driver.validate_values({"power": True})

def test_validate_values_not_writable():
    """Валидация not writable capabilities"""
    device = Device(
        id=1,
        slug="test",
        name="Test",
        device_type=DeviceType.SENSOR,
        capabilities={
            "temperature": {"type": "float", "writable": False},
        },
    )
    driver = HTTPDriver(device)
    
    with pytest.raises(ValueError):
        driver.validate_values({"temperature": 23.5})

def test_validate_values_unknown_capability():
    """Валидация неизвестной capability"""
    device = Device(
        id=1,
        slug="test",
        name="Test",
        device_type=DeviceType.CUSTOM,
        capabilities={},
    )
    driver = HTTPDriver(device)
    
    with pytest.raises(ValueError):
        driver.validate_values({"unknown": True})

# ---------------------------------------------------------------------------
# Tests: Driver Factory
# ---------------------------------------------------------------------------

def test_driver_factory_http():
    """Создание HTTP драйвера"""
    device = Device(
        id=1, slug="test", name="Test",
        device_type=DeviceType.CUSTOM, protocol=Protocol.HTTP,
    )
    driver = DriverFactory.create(device)
    assert isinstance(driver, HTTPDriver)

def test_driver_factory_mqtt():
    """Создание MQTT драйвера"""
    device = Device(
        id=1, slug="test", name="Test",
        device_type=DeviceType.CUSTOM, protocol=Protocol.MQTT,
    )
    driver = DriverFactory.create(device)
    assert isinstance(driver, MQTTDriver)

def test_driver_factory_websocket():
    """Создание WebSocket драйвера"""
    device = Device(
        id=1, slug="test", name="Test",
        device_type=DeviceType.CUSTOM, protocol=Protocol.WEBSOCKET,
    )
    driver = DriverFactory.create(device)
    assert isinstance(driver, WebSocketDriver)

def test_driver_factory_invalid_protocol():
    """Создание драйвера с невалидным протоколом"""
    device = Device(
        id=1, slug="test", name="Test",
        device_type=DeviceType.CUSTOM, protocol="invalid",
    )
    with pytest.raises(ValueError):
        DriverFactory.create(device)

# ---------------------------------------------------------------------------
# Tests: Device Controller
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_execute_scene_with_light():
    """Выполнение сцены с устройством light"""
    # Добавить устройство
    device = Device(
        id=1, slug="test", name="Test",
        device_type=DeviceType.LIGHT,
        capabilities={"power": {"type": "bool", "writable": True}},
    )
    iot_store.add_device(device)
    
    # Создать сцену
    scene = Scene(
        id=1, slug="test", name="Test",
        actions=[{"type": "set_state", "device_type": "light", "values": {"power": True}}],
    )
    
    result = await DeviceController.execute_scene(scene)
    
    assert "scene" in result
    assert result["scene"] == "test"
    assert "results" in result

@pytest.mark.asyncio
async def test_execute_scene_no_devices():
    """Выполнение сцены без устройств"""
    # Очистить store
    iot_store.devices.clear()
    iot_store.states.clear()
    
    scene = Scene(
        id=1, slug="test", name="Test",
        actions=[{"type": "set_state", "device_type": "light", "values": {"power": True}}],
    )
    
    result = await DeviceController.execute_scene(scene)
    assert "scene" in result

# ---------------------------------------------------------------------------
# Tests: Configuration
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Конфигурация по умолчанию"""
    assert config.port == 8004
    assert config.service_name == "iot-core"

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
