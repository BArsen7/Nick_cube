"""
Чудо-Куб — LED Контроллер (led-core)
SPI-драйвер для WS2812 матрицы 8×8
Система эффектов, приоритетов, аудио-визуализатор
"""

import os
import json
import math
import asyncio
import logging
import time
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod

import numpy as np
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("led-core")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

class Config(BaseModel):
    service_name: str = "led-core"
    port: int = 8005
    log_level: str = "INFO"
    matrix_width: int = 8
    matrix_height: int = 8
    num_leds: int = 64
    default_brightness: int = 80
    transition_duration_sec: float = 0.2
    fps_limit: int = 30
    spi_bus: int = 0
    spi_device: int = 0

config = Config()

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Чудо-Куб LED Контроллер",
    description="Управление RGB матрицей 8×8 WS2812",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

class EffectPriority(str, Enum):
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4

# ---------------------------------------------------------------------------
# SPI Driver for WS2812
# ---------------------------------------------------------------------------

class WS2812Driver:
    """SPI-драйвер для WS2812 матрицы"""

    def __init__(self, width: int = 8, height: int = 8):
        self.width = width
        self.height = height
        self.num_leds = width * height
        self.pixels = np.zeros((height, width, 3), dtype=np.uint8)

        # Предварительный расчёт таблицы кодирования
        self._encode_table = self._build_encode_table()

        # SPI инициализация (если доступна)
        self.spi_available = False
        self._init_spi()

    def _init_spi(self):
        """Инициализация SPI"""
        try:
            import spidev
            self.spi = spidev.SpiDev()
            self.spi.open(config.spi_bus, config.spi_device)
            self.spi.max_speed_hz = 2400000
            self.spi.mode = 0
            self.spi.lsbfirst = False
            self.spi_available = True
            logger.info("SPI инициализирован")
        except Exception as e:
            logger.warning(f"SPI недоступен (мок-режим): {e}")
            self.spi_available = False

    def _build_encode_table(self) -> np.ndarray:
        """Предварительный расчёт таблицы кодирования WS2812"""
        table = np.zeros((256, 3), dtype=np.uint8)
        for byte in range(256):
            encoded = []
            for bit_pos in range(7, -1, -1):
                bit = (byte >> bit_pos) & 1
                if bit:
                    encoded.extend([1, 1, 0])  # WS2812 '1'
                else:
                    encoded.extend([1, 0, 0])  # WS2812 '0'
            for i in range(3):
                val = 0
                for j in range(8):
                    val = (val << 1) | encoded[i * 8 + j]
                table[byte, i] = val
        return table

    def set_pixel(self, x: int, y: int, r: int, g: int, b: int):
        """Установить цвет пикселя (автоккоррекция clamp)"""
        x = max(0, min(x, self.width - 1))
        y = max(0, min(y, self.height - 1))
        self.pixels[y, x] = [
            min(255, max(0, r)),
            min(255, max(0, g)),
            min(255, max(0, b)),
        ]

    def set_all(self, r: int, g: int, b: int):
        """Залить всю матрицу"""
        self.pixels[:, :] = [
            min(255, max(0, r)),
            min(255, max(0, g)),
            min(255, max(0, b)),
        ]

    def clear(self):
        """Выключить все LED"""
        self.pixels[:] = 0

    def show(self):
        """Отправить буфер на матрицу"""
        if not self.spi_available:
            return  # Мок-режим

        spi_data = bytearray()

        for row in self.pixels:
            for r, g, b in row:
                spi_data.extend(self._encode_table[g])
                spi_data.extend(self._encode_table[r])
                spi_data.extend(self._encode_table[b])

        # Reset код
        spi_data.extend([0] * 128)

        self.spi.xfer2(spi_data)

# ---------------------------------------------------------------------------
# Effect System
# ---------------------------------------------------------------------------

class Effect:
    """Базовый класс эффекта"""

    def __init__(self, priority: EffectPriority = EffectPriority.NORMAL,
                 brightness: int = 100,
                 primary_color: Tuple[int, int, int] = (255, 255, 255),
                 duration_sec: Optional[float] = None,
                 speed: float = 1.0):
        self.priority = priority
        self.brightness = brightness
        self.primary_color = primary_color
        self.duration_sec = duration_sec
        self.speed = speed
        self.start_time = time.time()
        self.frame_count = 0

    def is_finished(self) -> bool:
        if self.duration_sec is None:
            return False
        return (time.time() - self.start_time) >= self.duration_sec

    @abstractmethod
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        """Рендеринг кадра"""
        pass

class IdleEffect(Effect):
    """Мягкое дыхание, синий"""
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        phase = (time_sec % 4.0) / 4.0
        brightness = 0.3 + 0.2 * math.sin(phase * 2 * math.pi)
        color = np.array(self.primary_color) * brightness * (self.brightness / 100)
        pixels[:, :] = color.astype(np.uint8)
        return pixels

class ListeningEffect(Effect):
    """Пульсирующий голубой круг от центра"""
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        center_x, center_y = 3.5, 3.5
        phase = (time_sec % 1.5) / 1.5
        for y in range(8):
            for x in range(8):
                dist = math.sqrt((x - center_x)**2 + (y - center_y)**2)
                wave = math.exp(-((dist / 5.0 - phase) ** 2) * 10)
                brightness = wave * 0.8
                pixels[y, x] = (np.array(self.primary_color) * brightness).astype(np.uint8)
        return pixels

class ThinkingEffect(Effect):
    """Бегущие точки по периметру"""
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        pixels[:] = 0
        perimeter_coords = []
        for x in range(8):
            perimeter_coords.append((x, 0))
        for y in range(1, 8):
            perimeter_coords.append((7, y))
        for x in range(6, -1, -1):
            perimeter_coords.append((x, 7))
        for y in range(6, 0, -1):
            perimeter_coords.append((0, y))

        pos = int((time_sec * 8 * self.speed) % 28)
        x, y = perimeter_coords[pos % len(perimeter_coords)]
        for i in range(5):
            tail_pos = (pos - i) % len(perimeter_coords)
            tx, ty = perimeter_coords[tail_pos]
            brightness = (1.0 - i * 0.2)
            pixels[ty, tx] = (np.array(self.primary_color) * brightness).astype(np.uint8)
        return pixels

class SpeakingEffect(Effect):
    """Волны от центра"""
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        center_x, center_y = 3.5, 3.5
        for y in range(8):
            for x in range(8):
                dist = math.sqrt((x - center_x)**2 + (y - center_y)**2)
                wave = math.sin(dist * 2 - time_sec * 5) + math.sin(dist * 3 - time_sec * 7)
                brightness = max(0, wave / 2) * 0.7
                pixels[y, x] = (np.array(self.primary_color) * brightness).astype(np.uint8)
        return pixels

class VisualizerEffect(Effect):
    """FFT визуализатор"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bars = np.zeros(8)
        self.smoothing = 0.7

    def update_audio(self, fft_bands: np.ndarray):
        self.bars = self.bars * self.smoothing + fft_bands * (1 - self.smoothing)

    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        pixels[:] = 0
        for col in range(8):
            bar_height = int(self.bars[col] * 8)
            for row in range(bar_height):
                t = row / 8.0
                r = int(255 * t)
                g = int(255 * (1 - t))
                brightness = self.brightness / 100.0
                pixels[7 - row, col] = [int(r * brightness), int(g * brightness), 0]
        return pixels

class NotificationEffect(Effect):
    """Вспышка + затухание"""
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        elapsed = time_sec - self.start_time
        if elapsed < 0.2:
            brightness = 1.0
        elif elapsed < 2.0:
            brightness = 1.0 - (elapsed - 0.2) / 1.8
        else:
            brightness = 0
        pixels[:, :] = (np.array(self.primary_color) * brightness).astype(np.uint8)
        return pixels

class ErrorEffect(Effect):
    """Мигающий красный"""
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        phase = (time_sec * 2) % 1.0
        brightness = 1.0 if phase < 0.5 else 0.0
        pixels[:, :] = (np.array(self.primary_color) * brightness).astype(np.uint8)
        return pixels

class BootEffect(Effect):
    """Радужный градиент"""
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        offset = (time_sec * 2) % 8
        for y in range(8):
            for x in range(8):
                hue = ((x + offset) % 8) / 8.0
                r, g, b = self._hsv_to_rgb(hue, 1.0, 0.7)
                pixels[y, x] = [r, g, b]
        return pixels

    @staticmethod
    def _hsv_to_rgb(h: float, s: float, v: float) -> Tuple[int, int, int]:
        """HSV в RGB"""
        if s == 0:
            return (int(v*255), int(v*255), int(v*255))
        i = int(h * 6)
        f = h * 6 - i
        p = v * (1 - s)
        q = v * (1 - f * s)
        t = v * (1 - (1 - f) * s)
        r, g, b = [v, t, p, p, q, v][i%6], [t, v, v, p, p, q][i%6], [p, p, q, v, v, t][i%6]
        return (int(r*255), int(g*255), int(b*255))

EFFECT_REGISTRY = {
    "idle": IdleEffect,
    "listening": ListeningEffect,
    "thinking": ThinkingEffect,
    "speaking": SpeakingEffect,
    "visualizer": VisualizerEffect,
    "notification": NotificationEffect,
    "error": ErrorEffect,
    "boot": BootEffect,
}

# ---------------------------------------------------------------------------
# Priority Queue
# ---------------------------------------------------------------------------

class EffectQueue:
    """Приоритетная очередь эффектов"""

    def __init__(self):
        self.queue: List[Tuple[int, float, Effect]] = []
        self.current_effect: Optional[Effect] = None
        self._peek_count = 0

    def push(self, effect: Effect):
        priority = -effect.priority.value
        self.queue.append((priority, time.time(), effect))
        self.queue.sort()

    def pop(self) -> Optional[Effect]:
        if not self.queue:
            return None
        return self.queue.pop(0)[2]

    def peek(self) -> Optional[Effect]:
        if not self.queue:
            return None
        self._peek_count += 1
        if self._peek_count > 1000:
            self.queue.sort()
            self._peek_count = 0
        return self.queue[0][2]

    def is_empty(self) -> bool:
        return len(self.queue) == 0

# ---------------------------------------------------------------------------
# Effect Engine
# ---------------------------------------------------------------------------

class EffectEngine:
    """Движок эффектов"""

    def __init__(self, driver: WS2812Driver):
        self.driver = driver
        self.effect_queue = EffectQueue()
        self.current_effect: Optional[Effect] = None
        self.running = False
        self.audio_analyzer = AudioAnalyzer()

    async def start(self):
        """Запуск рендеринга"""
        self.running = True
        logger.info("Effect Engine запущен")

    async def stop(self):
        self.running = False
        self.driver.clear()
        self.driver.show()

    async def set_effect(self, effect_name: str, **kwargs):
        """Установка эффекта"""
        cls = EFFECT_REGISTRY.get(effect_name)
        if not cls:
            raise ValueError(f"Неизвестный эффект: {effect_name}")

        priority = kwargs.get("priority", EffectPriority.NORMAL)
        brightness = kwargs.get("brightness", config.default_brightness)
        primary_color = kwargs.get("primary_color", (255, 255, 255))
        duration_sec = kwargs.get("duration_sec")
        speed = kwargs.get("speed", 1.0)

        # Конвертация HEX в RGB
        if isinstance(primary_color, str) and primary_color.startswith("#"):
            primary_color = self._hex_to_rgb(primary_color)

        effect = cls(
            priority=priority,
            brightness=brightness,
            primary_color=primary_color,
            duration_sec=duration_sec,
            speed=speed,
        )
        self.effect_queue.push(effect)

    async def render_loop(self):
        """Основной цикл рендеринга"""
        while self.running:
            try:
                # Проверка завершённости текущего эффекта
                if self.current_effect and self.current_effect.is_finished():
                    self.current_effect = None

                # Получение следующего эффекта
                if not self.current_effect and not self.effect_queue.is_empty():
                    self.current_effect = self.effect_queue.pop()

                if self.current_effect:
                    pixels = self.driver.pixels.copy()
                    time_sec = time.time()
                    self.current_effect.render(pixels, time_sec)
                    np.copyto(self.driver.pixels, pixels)
                    self.driver.show()
                    self.current_effect.frame_count += 1

                await asyncio.sleep(1.0 / config.fps_limit)

            except Exception as e:
                logger.error(f"Ошибка рендеринга: {e}")
                await asyncio.sleep(0.1)

    @staticmethod
    def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
        hex_color = hex_color.lstrip("#")
        return (
            int(hex_color[0:2], 16),
            int(hex_color[2:4], 16),
            int(hex_color[4:6], 16),
        )

# ---------------------------------------------------------------------------
# Audio Analyzer
# ---------------------------------------------------------------------------

class AudioAnalyzer:
    """FFT-анализатор для визуализатора"""

    def __init__(self, sample_rate: int = 44100, fft_size: int = 1024, num_bands: int = 8):
        self.sample_rate = sample_rate
        self.fft_size = fft_size
        self.num_bands = num_bands
        self.band_edges = self._compute_band_edges()
        self.window = np.hanning(fft_size)
        self.buffer = np.zeros(fft_size)
        self.buffer_pos = 0

    def _compute_band_edges(self) -> np.ndarray:
        return np.logspace(np.log10(60), np.log10(10000), self.num_bands + 1)

    def process_audio(self, audio_chunk: np.ndarray) -> np.ndarray:
        """Обработка аудио → 8 полос"""
        chunk_len = len(audio_chunk)
        if self.buffer_pos + chunk_len > self.fft_size:
            self.buffer = np.roll(self.buffer, -chunk_len)
            self.buffer_pos = self.fft_size - chunk_len
        self.buffer[self.buffer_pos:self.buffer_pos + chunk_len] = audio_chunk
        self.buffer_pos = (self.buffer_pos + chunk_len) % self.fft_size

        windowed = self.buffer * self.window
        spectrum = np.abs(np.fft.rfft(windowed)) ** 2
        freqs = np.fft.rfftfreq(self.fft_size, 1 / self.sample_rate)

        bands = np.zeros(self.num_bands)
        for i in range(self.num_bands):
            mask = (freqs >= self.band_edges[i]) & (freqs < self.band_edges[i + 1])
            bands[i] = np.sum(spectrum[mask])

        bands = np.log1p(bands)
        bands = bands / (np.max(bands) + 1e-6)
        return np.clip(bands, 0, 1)

# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------

class EffectSetRequest(BaseModel):
    effect: str
    priority: EffectPriority = EffectPriority.NORMAL
    brightness: int = 100
    primary_color: str = "#FFFFFF"
    duration_sec: Optional[float] = None
    speed: float = 1.0

class StatusResponse(BaseModel):
    effect: str = ""
    priority: str = "none"
    brightness: int = 0
    frame_count: int = 0

# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

# Глобальные объекты
driver = WS2812Driver(config.matrix_width, config.matrix_height)
engine = EffectEngine(driver)

@app.on_event("startup")
async def startup():
    logger.info(f"Запуск {config.service_name}...")
    await engine.start()
    asyncio.create_task(engine.render_loop())

@app.on_event("shutdown")
async def shutdown():
    await engine.stop()

@app.get("/")
async def root():
    return {
        "service": config.service_name,
        "version": "1.0.0",
        "status": "running",
    }

@app.get("/api/led/status")
async def get_status():
    return {
        "effect": "",
        "frame_count": engine.current_effect.frame_count if engine.current_effect else 0,
        "queue_size": len(engine.effect_queue.queue),
    }

@app.post("/api/led/set")
async def set_effect(request: EffectSetRequest):
    """Установка эффекта"""
    try:
        await engine.set_effect(
            effect_name=request.effect,
            priority=request.priority,
            brightness=request.brightness,
            primary_color=request.primary_color,
            duration_sec=request.duration_sec,
            speed=request.speed,
        )
        return {"status": "ok", "effect": request.effect}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Ошибка установки эффекта: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/led/effects")
async def list_effects():
    """Список доступных эффектов"""
    return {
        "effects": [
            {
                "name": name,
                "class": cls.__name__,
                "priority": cls.__bases__[0].__name__,
            }
            for name, cls in EFFECT_REGISTRY.items()
        ]
    }

@app.post("/api/led/clear")
async def clear_led():
    """Выключение матрицы"""
    engine.current_effect = None
    driver.clear()
    driver.show()
    return {"status": "ok"}

@app.websocket("/ws/audio-stream")
async def websocket_audio_stream(websocket: WebSocket):
    """WebSocket для передачи аудио-данных визуализатору"""
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_bytes()
            audio_chunk = np.frombuffer(data, dtype=np.float32)
            bands = engine.audio_analyzer.process_audio(audio_chunk)
            if isinstance(engine.current_effect, VisualizerEffect):
                engine.current_effect.update_audio(bands)
    except WebSocketDisconnect:
        logger.info("Аудио-клиент отключился")
