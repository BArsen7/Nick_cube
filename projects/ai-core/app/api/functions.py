"""Functions API"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Dict, Any
import json
import httpx

router = APIRouter()

# Функция registry (копия из main.py для доступа)
FUNCTION_REGISTRY = {
    "set_calendar_event": {"service": "calendar", "method": "POST", "path": "/api/events"},
    "get_calendar_events": {"service": "calendar", "method": "GET", "path": "/api/events"},
    "play_music": {"service": "music", "method": "POST", "path": "/api/music/play"},
    "pause_music": {"service": "music", "method": "POST", "path": "/api/music/pause"},
    "next_track": {"service": "music", "method": "POST", "path": "/api/music/next"},
    "get_recommendations": {"service": "music", "method": "GET", "path": "/api/music/recommendations/discovery"},
    "control_device": {"service": "iot", "method": "POST", "path": "/api/devices/{device_id}/state"},
    "get_device_status": {"service": "iot", "method": "GET", "path": "/api/devices"},
    "set_led_effect": {"service": "led", "method": "POST", "path": "/api/led/set"},
}

SERVICE_URLS = {
    "calendar": "http://calendar-core:8003",
    "music": "http://music-core:8001",
    "iot": "http://iot-core:8004",
    "led": "http://led-core:8005",
}

class FunctionCallRequest(BaseModel):
    function: str
    arguments: Dict[str, Any]

@router.post("/call")
async def call_function(request: FunctionCallRequest):
    """Вызов функции"""
    func_name = request.function
    arguments = request.arguments

    if func_name not in FUNCTION_REGISTRY:
        return {"error": f"Функция '{func_name}' не найдена"}

    func = FUNCTION_REGISTRY[func_name]
    service_url = SERVICE_URLS.get(func["service"])

    if not service_url:
        return {"error": f"Сервис '{func['service']}' недоступен"}

    path = func["path"]
    if "device_id" in arguments:
        path = path.replace("{device_id}", str(arguments["device_id"]))

    url = f"{service_url}{path}"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            if func["method"] == "GET":
                r = await client.get(url, params=arguments)
            else:
                r = await client.post(url, json=arguments)

            r.raise_for_status()
            return {
                "function": func_name,
                "status": "success",
                "data": r.json() if "json" in str(r.headers.get("content-type")) else r.text,
            }
    except Exception as e:
        return {"error": str(e)}
