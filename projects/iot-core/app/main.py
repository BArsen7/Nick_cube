"""
Чудо-Куб — IoT Контроллер (iot-core)
Управление самодельными IoT-устройствами
Драйверы: HTTP, MQTT, WebSocket, UDP
Автоматизации, телеметрия, обнаружение устройств
"""

import os
import json
import asyncio
import logging
import uuid
import time
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from abc import ABC, abstractmethod

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
import httpx

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("iot-core")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

class Config(BaseModel):
    service_name: str = "iot-core"
    port: int = 8004
    log_level: str = "INFO"
    db_path: str = os.getenv("DB_PATH", "/app/data/iot_devices.db")

config = Config()

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Чудо-Куб IoT Контроллер",
    description="Управление самодельными IoT-устройствами",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

class Protocol(str, Enum):
    HTTP = "http"
    MQTT = "mqtt"
    WEBSOCKET = "websocket"
    UDP = "udp"

class DeviceType(str, Enum):
    LIGHT = "light"
    RELAY = "relay"
    SENSOR = "sensor"
    CLIMATE = "climate"
    DISPLAY = "display"
    CUSTOM = "custom"

class EventType(str, Enum):
    STATE_CHANGED = "state_changed"
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"
    COMMAND = "command"

@dataclass
class DeviceCapability:
    name: str
    type: str  # bool, int, float, string, rgb, enum
    writable: bool = False
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    unit: Optional[str] = None
    values: Optional[List[str]] = None  # for enum

@dataclass
class DeviceState:
    device_id: int
    values: Dict[str, Any] = field(default_factory=dict)
    online: bool = False
    last_seen: Optional[str] = None
    last_error: Optional[str] = None
    rssi: Optional[int] = None

@dataclass
class Device:
    id: int
    slug: str
    name: str
    device_type: DeviceType
    room_id: Optional[int] = None
    protocol: Protocol = Protocol.HTTP
    address: Optional[str] = None
    port: Optional[int] = None
    auth_token: Optional[str] = None
    capabilities: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    driver_config: Dict[str, Any] = field(default_factory=dict)
    firmware_version: Optional[str] = None
    enabled: bool = True
    poll_interval_sec: int = 15
    heartbeat_timeout_sec: int = 60
    is_critical: bool = False
    created_at: str = ""
    updated_at: str = ""

@dataclass
class TelemetryPoint:
    id: int
    device_id: int
    capability: str
    value: float
    recorded_at: str = ""

@dataclass
class Scene:
    id: int
    slug: str
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None
    actions: List[Dict[str, Any]] = field(default_factory=list)

@dataclass
class AutomationRule:
    id: int
    slug: str
    name: str
    enabled: bool = True
    trigger: Dict[str, Any] = field(default_factory=dict)
    conditions: Optional[List[Dict[str, Any]]] = None
    actions: List[Dict[str, Any]] = field(default_factory=list)
    last_triggered_at: Optional[str] = None
    trigger_count: int = 0

# ---------------------------------------------------------------------------
# Base Driver
# ---------------------------------------------------------------------------

class DeviceDriver(ABC):
    """Базовый класс драйвера устройства"""

    def __init__(self, device: Device):
        self.device = device
        self.connected = False

    @abstractmethod
    async def connect(self) -> None:
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        pass

    @abstractmethod
    async def get_state(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def set_state(self, values: Dict[str, Any]) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def ping(self) -> bool:
        pass

    def validate_values(self, values: Dict[str, Any]) -> None:
        """Валидация значений против capabilities"""
        for key, value in values.items():
            cap = self.device.capabilities.get(key)
            if cap is None:
                raise ValueError(f"Неизвестная capability: {key}")
            if not cap.get("writable", False):
                raise ValueError(f"Capability {key} только для чтения")

# ---------------------------------------------------------------------------
# HTTP Driver
# ---------------------------------------------------------------------------

class HTTPDriver(DeviceDriver):
    """Драйвер для устройств с HTTP API"""

    async def connect(self) -> None:
        self.connected = await self.ping()

    async def disconnect(self) -> None:
        self.connected = False

    async def get_state(self) -> Dict[str, Any]:
        url = self._build_url(self.device.driver_config.get("state_path", "/api/state"))
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(url, headers=self._auth_headers())
            r.raise_for_status()
            return self._map_response(r.json())

    async def set_state(self, values: Dict[str, Any]) -> Dict[str, Any]:
        self.validate_values(values)
        url = self._build_url(self.device.driver_config.get("command_path", "/api/set"))
        payload = self._map_request(values)
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.post(url, json=payload, headers=self._auth_headers())
            r.raise_for_status()
            return self._map_response(r.json())

    async def ping(self) -> bool:
        try:
            await self.get_state()
            return True
        except Exception:
            return False

    def _build_url(self, path: str) -> str:
        base = f"http://{self.device.address}"
        if self.device.port:
            base += f":{self.device.port}"
        return base + path

    def _auth_headers(self) -> Dict[str, str]:
        if self.device.auth_token:
            return {"X-Token": self.device.auth_token}
        return {}

    def _map_request(self, values: Dict[str, Any]) -> Dict[str, Any]:
        """Маппинг имён полей"""
        req_map = self.device.driver_config.get("request_map", {})
        return {req_map.get(k, k): v for k, v in values.items()}

    def _map_response(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Маппинг имён полей ответа"""
        resp_map = self.device.driver_config.get("response_map", {})
        return {resp_map.get(k, k): v for k, v in data.items()}

# ---------------------------------------------------------------------------
# MQTT Driver (заглушка для MVP)
# ---------------------------------------------------------------------------

class MQTTDriver(DeviceDriver):
    """Драйвер для MQTT-устройств (заглушка)"""

    async def connect(self) -> None:
        logger.info(f"MQTT connection to {self.device.address}")
        self.connected = True

    async def disconnect(self) -> None:
        self.connected = False

    async def get_state(self) -> Dict[str, Any]:
        return {}  # Из кэша

    async def set_state(self, values: Dict[str, Any]) -> Dict[str, Any]:
        return {"status": "ok", "values": values}

    async def ping(self) -> bool:
        return self.connected

# ---------------------------------------------------------------------------
# WebSocket Driver (заглушка для MVP)
# ---------------------------------------------------------------------------

class WebSocketDriver(DeviceDriver):
    """Драйвер для WebSocket-устройств (заглушка)"""

    async def connect(self) -> None:
        self.connected = True

    async def disconnect(self) -> None:
        self.connected = False

    async def get_state(self) -> Dict[str, Any]:
        return {}

    async def set_state(self, values: Dict[str, Any]) -> Dict[str, Any]:
        return {"status": "ok", "values": values}

    async def ping(self) -> bool:
        return self.connected

# ---------------------------------------------------------------------------
# Driver Factory
# ---------------------------------------------------------------------------

class DriverFactory:
    """Создание драйверов по протоколу"""

    @staticmethod
    def create(device: Device) -> DeviceDriver:
        if device.protocol == Protocol.HTTP:
            return HTTPDriver(device)
        elif device.protocol == Protocol.MQTT:
            return MQTTDriver(device)
        elif device.protocol == Protocol.WEBSOCKET:
            return WebSocketDriver(device)
        else:
            raise ValueError(f"Неподдерживаемый протокол: {device.protocol}")

# ---------------------------------------------------------------------------
# In-Memory Store
# ---------------------------------------------------------------------------

class IoTStore:
    """Хранилище IoT-устройств"""

    def __init__(self):
        self.devices: Dict[int, Device] = {}
        self.states: Dict[int, DeviceState] = {}
        self.telemetry: List[TelemetryPoint] = []
        self.scenes: Dict[int, Scene] = {}
        self.automations: Dict[int, AutomationRule] = {}
        self.rooms: Dict[int, str] = {}
        self.next_device_id = 1
        self.next_telemetry_id = 1
        self.next_scene_id = 1
        self.next_automation_id = 1

        # Предопределённые комнаты
        self.rooms[1] = "Гостиная"
        self.rooms[2] = "Спальня"
        self.rooms[3] = "Кухня"
        self.rooms[4] = "Офис"

        # Предопределённые сцены
        self._init_scenes()

    def _init_scenes(self):
        default_scenes = [
            ("good_morning", "Доброе утро", "Свет gradual on, музыка бодрая", "sunrise",
             [{"type": "set_state", "device_type": "light", "values": {"power": True, "brightness": 80}},
              {"type": "set_state", "device_type": "display", "values": {"power": True, "text": "Доброе утро!"}}]),
            ("movie", "Кино", "Приглушённый свет, визуализатор", "film",
             [{"type": "set_state", "device_type": "light", "values": {"power": True, "brightness": 20}},
              {"type": "set_state", "device_type": "display", "values": {"power": False}}]),
            ("away", "Ушёл", "Всё выключено, датчики в режиме охраны", "lock",
             [{"type": "set_state", "device_type": "light", "values": {"power": False}},
              {"type": "set_state", "device_type": "relay", "values": {"power": False}}]),
            ("sleep", "Сон", "Всё выключено, ночник 5%", "moon",
             [{"type": "set_state", "device_type": "light", "values": {"power": False}},
              {"type": "set_state", "device_type": "light", "values": {"power": True, "brightness": 5}}]),
        ]
        for slug, name, desc, icon, actions in default_scenes:
            scene = Scene(id=self.next_scene_id, slug=slug, name=name,
                         description=desc, icon=icon, actions=actions)
            self.next_scene_id += 1
            self.scenes[scene.id] = scene

    def add_device(self, device: Device) -> Device:
        device.id = self.next_device_id
        self.next_device_id += 1
        device.created_at = datetime.now(timezone.utc).isoformat()
        device.updated_at = device.created_at
        self.devices[device.id] = device
        self.states[device.id] = DeviceState(device_id=device.id)
        return device

    def get_device(self, device_id: int) -> Optional[Device]:
        return self.devices.get(device_id)

    def get_devices(self, **filters) -> List[Device]:
        devices = list(self.devices.values())

        if filters.get("enabled") is not None:
            devices = [d for d in devices if d.enabled == filters["enabled"]]
        if filters.get("room_id"):
            devices = [d for d in devices if d.room_id == filters["room_id"]]
        if filters.get("device_type"):
            devices = [d for d in devices if d.device_type == filters["device_type"]]
        if filters.get("protocol"):
            devices = [d for d in devices if d.protocol == filters["protocol"]]

        return devices

    def update_device(self, device_id: int, updates: dict) -> Optional[Device]:
        device = self.devices.get(device_id)
        if not device:
            return None
        for key, value in updates.items():
            if hasattr(device, key) and key not in ["id", "created_at"]:
                setattr(device, key, value)
        device.updated_at = datetime.now(timezone.utc).isoformat()
        return device

    def delete_device(self, device_id: int) -> bool:
        if device_id in self.devices:
            del self.devices[device_id]
            self.states.pop(device_id, None)
            return True
        return False

    def add_telemetry(self, telemetry: TelemetryPoint) -> TelemetryPoint:
        telemetry.id = self.next_telemetry_id
        self.next_telemetry_id += 1
        self.telemetry.append(telemetry)
        return telemetry

    def get_telemetry(self, device_id: int, capability: Optional[str] = None,
                     limit: int = 100) -> List[TelemetryPoint]:
        points = [t for t in self.telemetry if t.device_id == device_id]
        if capability:
            points = [t for t in points if t.capability == capability]
        return points[-limit:]

    def add_scene(self, scene: Scene) -> Scene:
        scene.id = self.next_scene_id
        self.next_scene_id += 1
        self.scenes[scene.id] = scene
        return scene

    def add_automation(self, rule: AutomationRule) -> AutomationRule:
        rule.id = self.next_automation_id
        self.next_automation_id += 1
        self.automations[rule.id] = rule
        return rule

store = IoTStore()

# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------

class DeviceCreate(BaseModel):
    slug: str
    name: str
    device_type: DeviceType
    room_id: Optional[int] = None
    protocol: Protocol = Protocol.HTTP
    address: Optional[str] = None
    port: Optional[int] = None
    auth_token: Optional[str] = None
    capabilities: Dict[str, Dict[str, Any]] = {}
    driver_config: Dict[str, Any] = {}

class DeviceUpdate(BaseModel):
    name: Optional[str] = None
    enabled: Optional[bool] = None
    address: Optional[str] = None
    port: Optional[int] = None
    capabilities: Optional[Dict[str, Dict[str, Any]]] = None

class StateUpdate(BaseModel):
    values: Dict[str, Any]

class SceneCreate(BaseModel):
    slug: str
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None
    actions: List[Dict[str, Any]] = []

class TelemetryCreate(BaseModel):
    device_id: int
    capability: str
    value: float

# ---------------------------------------------------------------------------
# Device Controller
# ---------------------------------------------------------------------------

class DeviceController:
    """Контроллер управления устройствами"""

    @staticmethod
    async def get_state(device: Device) -> Dict[str, Any]:
        """Получение состояния устройства"""
        try:
            driver = DriverFactory.create(device)
            return await driver.get_state()
        except Exception as e:
            logger.error(f"Ошибка получения состояния {device.slug}: {e}")
            return {}

    @staticmethod
    async def set_state(device: Device, values: Dict[str, Any]) -> Dict[str, Any]:
        """Установка состояния устройства"""
        try:
            driver = DriverFactory.create(device)
            result = await driver.set_state(values)
            # Обновление кэша
            if device.id in store.states:
                store.states[device.id].values.update(values)
                store.states[device.id].online = True
                store.states[device.id].last_seen = datetime.now(timezone.utc).isoformat()
            return result
        except Exception as e:
            logger.error(f"Ошибка установки состояния {device.slug}: {e}")
            if device.id in store.states:
                store.states[device.id].last_error = str(e)
            return {"error": str(e)}

    @staticmethod
    async def execute_scene(scene: Scene) -> Dict[str, Any]:
        """Выполнение сцены"""
        results = []
        for action in scene.actions:
            action_type = action.get("type")
            if action_type == "set_state":
                device_type = action.get("device_type")
                values = action.get("values", {})

                # Находим устройства нужного типа
                devices = [d for d in store.get_devices() if d.device_type == device_type]
                for device in devices:
                    result = await DeviceController.set_state(device, values)
                    results.append({"device": device.slug, "result": result})

        return {"scene": scene.slug, "results": results}

# ---------------------------------------------------------------------------
# WebSocket Hub
# ---------------------------------------------------------------------------

class WebSocketHub:
    """Hub для WebSocket подключений"""

    def __init__(self):
        self.connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.connections.remove(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        disconnected = []
        for conn in self.connections:
            try:
                await conn.send_json(message)
            except Exception:
                disconnected.append(conn)
        for conn in disconnected:
            self.disconnect(conn)

hub = WebSocketHub()

# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup():
    """Инициализация"""
    logger.info(f"Запуск {config.service_name}...")

@app.get("/")
async def root():
    return {
        "service": config.service_name,
        "version": "1.0.0",
        "status": "running",
    }

@app.get("/api/stats/overview")
async def stats():
    """Статистика"""
    return {
        "total_devices": len(store.devices),
        "online_devices": sum(1 for s in store.states.values() if s.online),
        "total_scenes": len(store.scenes),
        "total_automations": len(store.automations),
        "telemetry_points": len(store.telemetry),
    }

# --- Комнаты ---

@app.get("/api/rooms")
async def list_rooms():
    """Список комнат"""
    return {
        "items": [
            {"id": room_id, "name": name}
            for room_id, name in store.rooms.items()
        ]
    }

# --- Устройства ---

@app.post("/api/devices")
async def create_device(request: DeviceCreate):
    """Создание устройства"""
    device = Device(
        id=0,
        slug=request.slug,
        name=request.name,
        device_type=request.device_type,
        room_id=request.room_id,
        protocol=request.protocol,
        address=request.address,
        port=request.port,
        auth_token=request.auth_token,
        capabilities=request.capabilities,
        driver_config=request.driver_config,
    )
    device = store.add_device(device)
    return {**asdict(device), "id": device.id}

@app.get("/api/devices")
async def list_devices(
    room_id: Optional[int] = None,
    device_type: Optional[str] = None,
    protocol: Optional[str] = None,
    enabled: Optional[bool] = None,
):
    """Список устройств"""
    filters = {}
    if room_id: filters["room_id"] = room_id
    if device_type: filters["device_type"] = device_type
    if protocol: filters["protocol"] = protocol
    if enabled is not None: filters["enabled"] = enabled

    devices = store.get_devices(**filters)
    return {
        "items": [
            {
                "id": d.id,
                "slug": d.slug,
                "name": d.name,
                "device_type": d.device_type.value,
                "room_id": d.room_id,
                "protocol": d.protocol.value,
                "address": d.address,
                "port": d.port,
                "enabled": d.enabled,
                "capabilities": d.capabilities,
                "state": asdict(store.states.get(d.id)) if d.id in store.states else None,
            }
            for d in devices
        ]
    }

@app.get("/api/devices/{device_id}")
async def get_device(device_id: int):
    """Детали устройства"""
    device = store.get_device(device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Устройство не найдено")

    return {
        **asdict(device),
        "state": asdict(store.states.get(device_id)) if device_id in store.states else None,
    }

@app.put("/api/devices/{device_id}")
async def update_device(device_id: int, request: DeviceUpdate):
    """Обновление устройства"""
    updates = request.model_dump(exclude_none=True)
    device = store.update_device(device_id, updates)
    if not device:
        raise HTTPException(status_code=404, detail="Устройство не найдено")
    return {**asdict(device), "id": device.id}

@app.delete("/api/devices/{device_id}")
async def delete_device(device_id: int):
    """Удаление устройства"""
    if not store.delete_device(device_id):
        raise HTTPException(status_code=404, detail="Устройство не найдено")
    return {"status": "deleted"}

@app.post("/api/devices/{device_id}/state")
async def update_device_state(device_id: int, request: StateUpdate):
    """Обновление состояния устройства"""
    device = store.get_device(device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Устройство не найдено")

    result = await DeviceController.set_state(device, request.values)
    return result

# --- Телеметрия ---

@app.post("/api/telemetry")
async def add_telemetry(request: TelemetryCreate):
    """Добавление точки телеметрии"""
    device = store.get_device(request.device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Устройство не найдено")

    telemetry = TelemetryPoint(
        id=0,
        device_id=request.device_id,
        capability=request.capability,
        value=request.value,
        recorded_at=datetime.now(timezone.utc).isoformat(),
    )
    store.add_telemetry(telemetry)
    return {"id": telemetry.id, "status": "ok"}

@app.get("/api/devices/{device_id}/telemetry")
async def get_telemetry(
    device_id: int,
    capability: Optional[str] = None,
    limit: int = Query(100, ge=1, le=1000),
):
    """История телеметрии"""
    device = store.get_device(device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Устройство не найдено")

    points = store.get_telemetry(device_id, capability, limit)
    return {
        "items": [
            {"capability": t.capability, "value": t.value, "recorded_at": t.recorded_at}
            for t in points
        ]
    }

# --- Сцены ---

@app.post("/api/scenes")
async def create_scene(request: SceneCreate):
    """Создание сцены"""
    scene = Scene(
        id=0,
        slug=request.slug,
        name=request.name,
        description=request.description,
        icon=request.icon,
        actions=request.actions,
    )
    scene = store.add_scene(scene)
    return {**asdict(scene), "id": scene.id}

@app.get("/api/scenes")
async def list_scenes():
    """Список сцен"""
    return {
        "items": [
            {
                "id": s.id,
                "slug": s.slug,
                "name": s.name,
                "description": s.description,
                "icon": s.icon,
                "action_count": len(s.actions),
            }
            for s in store.scenes.values()
        ]
    }

@app.post("/api/scenes/{scene_id}/execute")
async def execute_scene(scene_id: int):
    """Выполнение сцены"""
    scene = store.scenes.get(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Сцена не найдена")

    result = await DeviceController.execute_scene(scene)
    return result

# --- Автоматизации ---

@app.post("/api/automations")
async def create_automation(rule_data: dict):
    """Создание правила автоматизации"""
    rule = AutomationRule(
        id=0,
        slug=rule_data.get("slug", f"auto_{uuid.uuid4().hex[:8]}"),
        name=rule_data.get("name", "Автоматизация"),
        enabled=rule_data.get("enabled", True),
        trigger=rule_data.get("trigger", {}),
        conditions=rule_data.get("conditions"),
        actions=rule_data.get("actions", []),
    )
    rule = store.add_automation(rule)
    return {**asdict(rule), "id": rule.id}

@app.get("/api/automations")
async def list_automations():
    """Список автоматизаций"""
    return {
        "items": [
            {
                "id": a.id,
                "slug": a.slug,
                "name": a.name,
                "enabled": a.enabled,
                "trigger_count": a.trigger_count,
            }
            for a in store.automations.values()
        ]
    }

# --- WebSocket ---

@app.websocket("/ws/devices")
async def websocket_devices(websocket: WebSocket):
    """WebSocket для real-time обновлений состояния устройств"""
    await hub.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Обработка команд от клиента
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        hub.disconnect(websocket)
