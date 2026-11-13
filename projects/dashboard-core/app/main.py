"""
Чудо-Куб — Dashboard (dashboard-core)
Центр управления системой
- Управление сервисами
- AI-чат
- Музыкальный плеер
- Календарь
- LED-подсветка
- IoT-устройства
- Часы, таймер, секундомер, будильники
- Bluetooth
- Мониторинг системы
"""

import os
import json
import asyncio
import logging
import subprocess
import math
import bcrypt
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, Depends
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import httpx

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("dashboard-core")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

class Config(BaseModel):
    service_name: str = "dashboard-core"
    port: int = 80
    log_level: str = "INFO"
    docker_socket: str = "/var/run/docker.sock"
    services_yaml_path: str = "/app/services.yaml"
    db_path: str = "/app/data/dashboard.db"

config = Config()

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Чудо-Куб Dashboard",
    description="Центр управления Чудо-Кубом",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory="/app/static"), name="static")
templates = Jinja2Templates(directory="/app/templates")

# Custom dependency to pass request
async def get_request(request: Request) -> Request:
    return request

# ---------------------------------------------------------------------------
# Service Management
# ---------------------------------------------------------------------------

@dataclass
class ServiceInfo:
    name: str
    slug: str
    status: str  # running | stopped | error
    port: int
    path: str
    autostart: bool
    health: str
    cpu_percent: float = 0.0
    memory_mb: int = 0
    uptime: str = ""

class ServiceManager:
    """Управление Docker-сервисами"""

    def __init__(self):
        self.services: Dict[str, Dict[str, Any]] = {}
        self._load_services()

    def _load_services(self):
        """Загрузка конфигурации сервисов"""
        # По умолчанию все сервисы в stopped (пока не запущены)
        self.services = {
            "ai-core": {
                "name": "AI Ассистент",
                "slug": "ai-core",
                "port": 8002,
                "path": "/mnt/ssd/projects/dashboard/ai-core",
                "autostart": True,
            },
            "music-core": {
                "name": "Музыкальный Сервер",
                "slug": "music-core",
                "port": 8001,
                "path": "/mnt/ssd/projects/dashboard/music-core",
                "autostart": True,
            },
            "calendar-core": {
                "name": "Личный Календарь",
                "slug": "calendar-core",
                "port": 8003,
                "path": "/mnt/ssd/projects/dashboard/calendar-core",
                "autostart": True,
            },
            "iot-core": {
                "name": "IoT Контроллер",
                "slug": "iot-core",
                "port": 8004,
                "path": "/mnt/ssd/projects/dashboard/iot-core",
                "autostart": True,
            },
            "led-core": {
                "name": "LED Контроллер",
                "slug": "led-core",
                "port": 8005,
                "path": "/mnt/ssd/projects/dashboard/led-core",
                "autostart": True,
            },
            "ollama": {
                "name": "Ollama LLM",
                "slug": "ollama",
                "port": 11434,
                "path": "/mnt/ssd/projects/shared/ollama",
                "autostart": True,
            },
        }

    def get_all_services(self) -> List[ServiceInfo]:
        services = []
        for slug, cfg in self.services.items():
            status = self._check_service_status(slug)
            services.append(ServiceInfo(
                name=cfg["name"],
                slug=slug,
                status=status["status"],
                port=cfg["port"],
                path=cfg["path"],
                autostart=cfg["autostart"],
                health=status["health"],
                cpu_percent=status["cpu"],
                memory_mb=status["mem"],
            ))
        return services

    def _check_service_status(self, slug: str) -> Dict[str, Any]:
        """Проверка статуса сервиса"""
        try:
            result = subprocess.run(
                ["docker", "inspect", "--format", "{{.State.Status}}", slug],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                status = result.stdout.strip()
                health = "healthy" if status == "running" else "unhealthy"
                return {"status": status, "health": health, "cpu": 0.0, "mem": 0}
        except Exception:
            pass
        return {"status": "stopped", "health": "unknown", "cpu": 0.0, "mem": 0}

    async def start_service(self, slug: str) -> Dict[str, Any]:
        cfg = self.services.get(slug)
        if not cfg:
            raise HTTPException(status_code=404, detail="Сервис не найден")

        project_dir = cfg["path"]
        result = subprocess.run(
            ["docker", "compose", "up", "-d"],
            cwd=project_dir, capture_output=True, text=True, timeout=30
        )
        return {"status": "ok" if result.returncode == 0 else "error", "output": result.stdout}

    async def stop_service(self, slug: str) -> Dict[str, Any]:
        cfg = self.services.get(slug)
        if not cfg:
            raise HTTPException(status_code=404, detail="Сервис не найден")

        project_dir = cfg["path"]
        result = subprocess.run(
            ["docker", "compose", "down"],
            cwd=project_dir, capture_output=True, text=True, timeout=30
        )
        return {"status": "ok" if result.returncode == 0 else "error"}

    async def restart_service(self, slug: str) -> Dict[str, Any]:
        return await self.stop_service(slug) or await self.start_service(slug)

    async def toggle_autostart(self, slug: str) -> Dict[str, Any]:
        cfg = self.services.get(slug)
        if not cfg:
            raise HTTPException(status_code=404, detail="Сервис не найден")
        cfg["autostart"] = not cfg["autostart"]
        return {"status": "ok", "autostart": cfg["autostart"]}

service_manager = ServiceManager()

# ---------------------------------------------------------------------------
# System Monitor
# ---------------------------------------------------------------------------

class SystemMonitor:
    """Мониторинг системы"""

    @staticmethod
    def get_system_info() -> Dict[str, Any]:
        info = {
            "cpu_percent": 0.0,
            "memory": {"total": 0, "used": 0, "free": 0, "percent": 0.0},
            "temperature": 0.0,
            "disk": {"total": 0, "used": 0, "free": 0, "percent": 0.0},
            "uptime": "",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # CPU
        try:
            with open("/proc/stat") as f:
                line = f.readline()
                parts = line.split()
                total = sum(int(x) for x in parts[1:])
                idle = int(parts[4])
                info["cpu_percent"] = round(100 * (1 - idle / total), 1)
        except Exception:
            pass

        # Memory
        try:
            with open("/proc/meminfo") as f:
                meminfo = {}
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2:
                        meminfo[parts[0]] = int(parts[1])
                total = meminfo.get("MemTotal", 0)
                free = meminfo.get("MemFree", 0) + meminfo.get("Buffers", 0) + meminfo.get("Cached", 0)
                used = total - free
                info["memory"] = {
                    "total": round(total / 1024 / 1024, 1),
                    "used": round(used / 1024 / 1024, 1),
                    "free": round(free / 1024 / 1024, 1),
                    "percent": round(100 * used / total, 1) if total else 0,
                }
        except Exception:
            pass

        # Temperature
        try:
            temp_files = [
                "/sys/class/thermal/thermal_zone0/temp",
                "/sys/class/thermal/thermal_zone1/temp",
            ]
            for tf in temp_files:
                if os.path.exists(tf):
                    with open(tf) as f:
                        info["temperature"] = round(int(f.read().strip()) / 1000, 1)
                    break
        except Exception:
            pass

        # Disk
        try:
            st = os.statvfs("/mnt/ssd")
            total = st.f_blocks * st.f_frsize
            free = st.f_bavail * st.f_frsize
            used = total - free
            info["disk"] = {
                "total": round(total / 1024**3, 1),
                "used": round(used / 1024**3, 1),
                "free": round(free / 1024**3, 1),
                "percent": round(100 * used / total, 1) if total else 0,
            }
        except Exception:
            pass

        # Uptime
        try:
            with open("/proc/uptime") as f:
                uptime_sec = float(f.read().split()[0])
                hours = int(uptime_sec // 3600)
                minutes = int((uptime_sec % 3600) // 60)
                info["uptime"] = f"{hours}h {minutes}m"
        except Exception:
            pass

        return info

# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------

class ServiceStartRequest(BaseModel):
    pass

class ConfigUpdateRequest(BaseModel):
    autostart: bool

# ---------------------------------------------------------------------------
# WebSocket Hub
# ---------------------------------------------------------------------------

class WebSocketHub:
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
# Module State
# ---------------------------------------------------------------------------

class DashboardState:
    """Глобальное состояние dashboard"""
    
    def __init__(self):
        # Часы и таймеры
        self.timers: Dict[str, Dict] = {}  # {id: {name, end_time, interval}}
        self.stopwatches: Dict[str, Dict] = {}  # {id: {start_time, elapsed}}
        self.alarms: List[Dict] = []  # [{id, time, enabled, label}]
        
        # Bluetooth
        self.paired_devices: List[Dict] = []  # [{mac, name, connected}]
        self.connected_device: Optional[str] = None
        
        # LED
        self.current_led_effect: str = "idle"
        self.current_led_color: str = "#0088FF"
        self.current_led_brightness: int = 80
        
        # Audio
        self.muted: bool = False
        self.volume: int = 80

dashboard_state = DashboardState()

# ---------------------------------------------------------------------------
# Module API Endpoints
# ---------------------------------------------------------------------------

# --- Часы, Таймеры, Будильники ---

class TimerCreate(BaseModel):
    name: str
    duration_minutes: int
    is_countdown: bool = True

class TimerUpdate(BaseModel):
    name: Optional[str] = None
    duration_minutes: Optional[int] = None

class AlarmCreate(BaseModel):
    time: str  # HH:MM
    label: str = ""
    enabled: bool = True

class StopwatchStartRequest(BaseModel):
    name: str = "Stopwatch"

@app.get("/api/time")
async def get_time():
    """Текущее время"""
    now = datetime.now()
    return {
        "time": now.strftime("%H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "timezone": "Europe/Moscow",
    }

@app.get("/api/timers")
async def list_timers():
    """Список таймеров"""
    return {"timers": list(dashboard_state.timers.values())}

@app.post("/api/timers")
async def create_timer(request: TimerCreate):
    """Создание таймера"""
    import uuid
    timer_id = str(uuid.uuid4())[:8]
    
    end_time = datetime.now() + timedelta(minutes=request.duration_minutes)
    
    dashboard_state.timers[timer_id] = {
        "id": timer_id,
        "name": request.name,
        "start_time": datetime.now().isoformat(),
        "end_time": end_time.isoformat(),
        "duration_minutes": request.duration_minutes,
        "is_countdown": request.is_countdown,
        "completed": False,
    }
    
    return {"id": timer_id, "status": "created"}

@app.delete("/api/timers/{timer_id}")
async def delete_timer(timer_id: str):
    """Удаление таймера"""
    if timer_id in dashboard_state.timers:
        del dashboard_state.timers[timer_id]
        return {"status": "deleted"}
    raise HTTPException(status_code=404, detail="Таймер не найден")

@app.get("/api/stopwatches")
async def list_stopwatches():
    """Список секундомеров"""
    return {"stopwatches": list(dashboard_state.stopwatches.values())}

@app.post("/api/stopwatches/start")
async def start_stopwatch(request: StopwatchStartRequest):
    """Запуск секундомера"""
    import uuid
    sw_id = str(uuid.uuid4())[:8]
    
    dashboard_state.stopwatches[sw_id] = {
        "id": sw_id,
        "name": request.name,
        "start_time": datetime.now().isoformat(),
        "elapsed_seconds": 0,
        "is_running": True,
    }
    
    return {"id": sw_id, "status": "started"}

@app.post("/api/stopwatches/{sw_id}/pause")
async def pause_stopwatch(sw_id: str):
    """Пауза секундомера"""
    if sw_id not in dashboard_state.stopwatches:
        raise HTTPException(status_code=404, detail="Секундомер не найден")
    
    dashboard_state.stopwatches[sw_id]["is_running"] = False
    return {"status": "paused"}

@app.post("/api/stopwatches/{sw_id}/reset")
async def reset_stopwatch(sw_id: str):
    """Сброс секундомера"""
    if sw_id not in dashboard_state.stopwatches:
        raise HTTPException(status_code=404, detail="Секундомер не найден")
    
    dashboard_state.stopwatches[sw_id]["elapsed_seconds"] = 0
    dashboard_state.stopwatches[sw_id]["is_running"] = True
    return {"status": "reset"}

@app.get("/api/alarms")
async def list_alarms():
    """Список будильников"""
    return {"alarms": dashboard_state.alarms}

@app.post("/api/alarms")
async def create_alarm(request: AlarmCreate):
    """Создание будильника"""
    import uuid
    alarm_id = str(uuid.uuid4())[:8]
    
    dashboard_state.alarms.append({
        "id": alarm_id,
        "time": request.time,
        "label": request.label or "Будильник",
        "enabled": request.enabled,
        "triggered": False,
    })
    
    return {"id": alarm_id, "status": "created"}

@app.delete("/api/alarms/{alarm_id}")
async def delete_alarm(alarm_id: str):
    """Удаление будильника"""
    dashboard_state.alarms = [a for a in dashboard_state.alarms if a["id"] != alarm_id]
    return {"status": "deleted"}

# --- Bluetooth ---

@app.get("/api/bluetooth/status")
async def bluetooth_status():
    """Статус Bluetooth"""
    return {
        "enabled": True,
        "paired_devices": dashboard_state.paired_devices,
        "connected_device": dashboard_state.connected_device,
    }

@app.post("/api/bluetooth/pair")
async def bluetooth_pair(mac: str, name: str = ""):
    """Сопряжение с устройством"""
    device = {
        "mac": mac,
        "name": name or mac,
        "connected": False,
    }
    dashboard_state.paired_devices.append(device)
    return {"status": "paired", "device": device}

@app.post("/api/bluetooth/connect")
async def bluetooth_connect(mac: str):
    """Подключение устройства"""
    dashboard_state.connected_device = mac
    for device in dashboard_state.paired_devices:
        if device["mac"] == mac:
            device["connected"] = True
    return {"status": "connected", "mac": mac}

@app.post("/api/bluetooth/disconnect")
async def bluetooth_disconnect():
    """Отключение устройства"""
    dashboard_state.connected_device = None
    return {"status": "disconnected"}

# --- LED ---

@app.get("/api/led/status")
async def get_led_status():
    """Статус LED"""
    return {
        "effect": dashboard_state.current_led_effect,
        "color": dashboard_state.current_led_color,
        "brightness": dashboard_state.current_led_brightness,
    }

@app.post("/api/led/set")
async def set_led(effect: str = "idle", color: str = "#0088FF", brightness: int = 80):
    """Установка эффекта LED"""
    dashboard_state.current_led_effect = effect
    dashboard_state.current_led_color = color
    dashboard_state.current_led_brightness = brightness
    
    # Отправка на led-core
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post("http://localhost:8005/api/led/set", json={
                "effect": effect,
                "primary_color": color,
                "brightness": brightness,
            })
    except Exception:
        pass  # LED может быть недоступен
    
    return {"status": "ok"}

@app.post("/api/led/clear")
async def clear_led():
    """Выключение LED"""
    dashboard_state.current_led_effect = "idle"
    dashboard_state.current_led_brightness = 0
    return {"status": "ok"}

# --- Audio ---

@app.get("/api/audio/status")
async def audio_status():
    """Статус аудио"""
    return {
        "muted": dashboard_state.muted,
        "volume": dashboard_state.volume,
        "device": "USB Audio 5.1",
    }

@app.post("/api/audio/volume")
async def set_volume(level: int):
    """Установка громкости"""
    dashboard_state.volume = max(0, min(100, level))
    return {"status": "ok", "volume": dashboard_state.volume}

@app.post("/api/audio/toggle-mute")
async def toggle_mute():
    """Вкл/выкл мьют"""
    dashboard_state.muted = not dashboard_state.muted
    return {"status": "ok", "muted": dashboard_state.muted}

# --- WebSocket для всех модулей ---

@app.websocket("/ws/modules")
async def websocket_modules(websocket: WebSocket):
    """WebSocket для всех модулей"""
    await hub.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
            
            elif message.get("type") == "led_set":
                await set_led(
                    effect=message.get("effect", "idle"),
                    color=message.get("color", "#0088FF"),
                    brightness=message.get("brightness", 80),
                )
                await hub.broadcast({
                    "type": "led_update",
                    "data": await get_led_status(),
                })
            
            elif message.get("type") == "volume_set":
                await set_volume(message.get("volume", 80))
                await hub.broadcast({
                    "type": "audio_update",
                    "data": await audio_status(),
                })
    except WebSocketDisconnect:
        hub.disconnect(websocket)

# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup():
    logger.info(f"Запуск {config.service_name}...")

@app.get("/")
async def dashboard_index(request: Request):
    """Главная страница Dashboard"""
    services = service_manager.get_all_services()
    system = SystemMonitor.get_system_info()
    return templates.TemplateResponse("index.html", {
        "request": request,
        "services": services,
        "system": system,
    })

@app.get("/api/system/status")
async def system_status():
    """Статус системы"""
    return SystemMonitor.get_system_info()

# --- Сервисы ---

@app.get("/api/services")
async def list_services():
    return [asdict(s) for s in service_manager.get_all_services()]

@app.post("/api/services/{slug}/start")
async def start_service(slug: str):
    return await service_manager.start_service(slug)

@app.post("/api/services/{slug}/stop")
async def stop_service(slug: str):
    return await service_manager.stop_service(slug)

@app.post("/api/services/{slug}/restart")
async def restart_service(slug: str):
    return await service_manager.restart_service(slug)

@app.post("/api/services/{slug}/autostart")
async def toggle_autostart(slug: str):
    return await service_manager.toggle_autostart(slug)

# --- Proxy к сервисам ---

@app.get("/api/proxy/health/{service}")
async def health_check(service: str):
    """Проверка здоровья сервиса"""
    port_map = {
        "ai-core": 8002,
        "music-core": 8001,
        "calendar-core": 8003,
        "iot-core": 8004,
        "led-core": 8005,
    }
    port = port_map.get(service)
    if not port:
        raise HTTPException(status_code=404, detail="Сервис не найден")

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"http://localhost:{port}/api/status")
            return {"status": "healthy" if r.status_code == 200 else "unhealthy"}
    except Exception:
        return {"status": "unreachable"}

# --- WebSocket ---

@app.websocket("/ws/status")
async def websocket_status(websocket: WebSocket):
    """WebSocket для real-time обновления статуса"""
    await hub.connect(websocket)
    try:
        while True:
            await asyncio.sleep(5)
            system = SystemMonitor.get_system_info()
            await websocket.send_json({
                "type": "system_update",
                "data": system,
            })
    except WebSocketDisconnect:
        hub.disconnect(websocket)
