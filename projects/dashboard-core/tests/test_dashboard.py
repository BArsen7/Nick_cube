"""
Тесты для Dashboard
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from main import (
    ServiceManager, ServiceInfo, SystemMonitor,
    service_manager, hub,
)

# ---------------------------------------------------------------------------
# Tests: Service Manager
# ---------------------------------------------------------------------------

def test_service_manager_initialization():
    """Инициализация ServiceManager"""
    manager = ServiceManager()
    assert len(manager.services) > 0
    assert "ai-core" in manager.services
    assert "music-core" in manager.services

def test_service_info():
    """ServiceInfo"""
    info = ServiceInfo(
        name="Test", slug="test", status="running",
        port=8001, path="/test", autostart=True,
        health="healthy", cpu_percent=10.0, memory_mb=100,
    )
    assert info.name == "Test"
    assert info.status == "running"
    assert info.cpu_percent == 10.0

# ---------------------------------------------------------------------------
# Tests: System Monitor
# ---------------------------------------------------------------------------

def test_get_system_info():
    """Получение системной информации"""
    info = SystemMonitor.get_system_info()
    assert "cpu_percent" in info
    assert "memory" in info
    assert "temperature" in info
    assert "disk" in info
    assert "uptime" in info
    assert "timestamp" in info

def test_memory_info():
    """Проверка информации о памяти"""
    info = SystemMonitor.get_system_info()
    mem = info["memory"]
    assert "total" in mem
    assert "used" in mem
    assert "free" in mem
    assert "percent" in mem
    assert mem["total"] >= 0

def test_cpu_info():
    """Проверка информации о CPU"""
    info = SystemMonitor.get_system_info()
    assert 0 <= info["cpu_percent"] <= 100

def test_temperature_info():
    """Проверка температуры"""
    info = SystemMonitor.get_system_info()
    assert info["temperature"] >= 0

def test_uptime_info():
    """Проверка uptime"""
    info = SystemMonitor.get_system_info()
    # Должен быть не пустой строкой
    assert isinstance(info["uptime"], str)

# ---------------------------------------------------------------------------
# Tests: WebSocket Hub
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_websocket_hub():
    """WebSocket Hub"""
    assert hub is not None
    assert isinstance(hub.connections, list)

# ---------------------------------------------------------------------------
# Tests: App Initialization
# ---------------------------------------------------------------------------

def test_app_initialization():
    """Инициализация FastAPI"""
    from main import app
    assert app.title == "Чудо-Куб Dashboard"
    assert app.version == "1.0.0"

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
