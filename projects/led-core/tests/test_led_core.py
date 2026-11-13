"""
Тесты для LED Контроллера
"""

import pytest
import asyncio
import math
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from main import (
    WS2812Driver, EffectEngine, EffectQueue, EffectPriority,
    VisualizerEffect, IdleEffect, ListeningEffect, ThinkingEffect,
    BootEffect, config, driver as led_driver, engine as led_engine,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def driver():
    return WS2812Driver(8, 8)

@pytest.fixture
def effect_engine(driver):
    return EffectEngine(driver)

# ---------------------------------------------------------------------------
# Tests: WS2812 Driver
# ---------------------------------------------------------------------------

def test_driver_initialization(driver):
    """Инициализация драйвера"""
    assert driver.width == 8
    assert driver.height == 8
    assert driver.num_leds == 64
    assert driver.pixels.shape == (8, 8, 3)

def test_set_pixel(driver):
    """Установка цвета пикселя"""
    driver.set_pixel(0, 0, 255, 0, 0)
    assert driver.pixels[0, 0, 0] == 255
    assert driver.pixels[0, 0, 1] == 0
    assert driver.pixels[0, 0, 2] == 0

def test_set_all(driver):
    """Залить всю матрицу"""
    driver.set_all(0, 255, 0)
    assert driver.pixels[0, 0, 1] == 255

def test_clear(driver):
    """Выключить все LED"""
    driver.set_all(255, 255, 255)
    driver.clear()
    assert driver.pixels.sum() == 0

def test_pixel_clamping(driver):
    """Clamping координат и цветов"""
    driver.set_pixel(100, 100, 300, -10, 200)  # out of bounds + overflow
    # Не должно вызвать ошибку

def test_encode_table(driver):
    """Таблица кодирования"""
    assert driver._encode_table.shape == (256, 3)

# ---------------------------------------------------------------------------
# Tests: Effects
# ---------------------------------------------------------------------------

def test_idle_effect():
    """Эффект idle"""
    effect = IdleEffect(priority=EffectPriority.LOW)
    pixels = effect.render(driver.pixels, time_sec=0)
    assert pixels.shape == (8, 8, 3)

def test_listening_effect():
    """Эффект listening"""
    effect = ListeningEffect()
    pixels = effect.render(driver.pixels, time_sec=1.0)
    assert pixels.shape == (8, 8, 3)

def test_thinking_effect():
    """Эффект thinking"""
    effect = ThinkingEffect()
    pixels = effect.render(driver.pixels, time_sec=0.5)
    assert pixels.shape == (8, 8, 3)

def test_boot_effect():
    """Эффект boot"""
    effect = BootEffect()
    pixels = effect.render(driver.pixels, time_sec=0.0)
    assert pixels.shape == (8, 8, 3)

def test_effect_finished():
    """Проверка завершения эффекта"""
    effect = IdleEffect(duration_sec=1.0)
    assert effect.is_finished() == False
    # Simulate time passing
    import time
    time.sleep(1.1)
    assert effect.is_finished() == True

def test_hex_to_rgb():
    """Конвертация HEX в RGB"""
    result = BootEffect._hex_to_rgb("#FF0000")
    assert result == (255, 0, 0)

    result = BootEffect._hex_to_rgb("#00FF00")
    assert result == (0, 255, 0)

    result = BootEffect._hex_to_rgb("#FFFFFF")
    assert result == (255, 255, 255)

# ---------------------------------------------------------------------------
# Tests: Effect Queue
# ---------------------------------------------------------------------------

def test_effect_queue_push_and_pop(effect_engine):
    """Добавление и получение из очереди"""
    effect1 = IdleEffect(priority=EffectPriority.LOW)
    effect2 = ListeningEffect(priority=EffectPriority.HIGH)

    effect_engine.effect_queue.push(effect1)
    effect_engine.effect_queue.push(effect2)

    # HIGH priority should come first
    popped = effect_engine.effect_queue.pop()
    assert isinstance(popped, ListeningEffect)

def test_effect_queue_is_empty(effect_engine):
    """Проверка пустоты очереди"""
    assert effect_engine.effect_queue.is_empty() == True

    effect = IdleEffect()
    effect_engine.effect_queue.push(effect)
    assert effect_engine.effect_queue.is_empty() == False

# ---------------------------------------------------------------------------
# Tests: Visualizer
# ---------------------------------------------------------------------------

def test_visualizer_effect():
    """Эффект визуализатора"""
    effect = VisualizerEffect()
    pixels = effect.render(driver.pixels, time_sec=0.0)
    assert pixels.shape == (8, 8, 3)

def test_visualizer_update_audio():
    """Обновление аудио-данных"""
    import numpy as np
    effect = VisualizerEffect()
    bands = np.array([0.5, 0.7, 0.3, 0.9, 0.4, 0.6, 0.2, 0.8])
    effect.update_audio(bands)
    #-bars should update
    assert effect.bars is not None

# ---------------------------------------------------------------------------
# Tests: Effect Engine
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_set_effect(effect_engine):
    """Установка эффекта"""
    await effect_engine.set_effect("idle", brightness=50)
    assert effect_engine.effect_queue.is_empty() == False

@pytest.mark.asyncio
async def test_set_unknown_effect(effect_engine):
    """Установка неизвестного эффекта"""
    with pytest.raises(ValueError):
        await effect_engine.set_effect("nonexistent_effect")

# ---------------------------------------------------------------------------
# Tests: Configuration
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Конфигурация по умолчанию"""
    assert config.port == 8005
    assert config.num_leds == 64
    assert config.default_brightness == 80
    assert config.fps_limit == 30

# ---------------------------------------------------------------------------
# Tests: App Initialization
# ---------------------------------------------------------------------------

def test_app_initialization():
    """Инициализация FastAPI"""
    from main import app
    assert app.title == "Чудо-Куб LED Контроллер"
    assert app.version == "1.0.0"

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
