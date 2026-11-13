# 💡 SPEC_LED.md — Техническое задание на LED-контроллер (led-core)

## 📋 Содержание
1. [Обзор модуля](#1-обзор-модуля)
2. [Цели и ограничения](#2-цели-и-ограничения)
3. [Архитектура](#3-архитектура)
4. [Аппаратная часть и подключение](#4-аппаратная-часть-и-подключение)
5. [SPI-драйвер WS2812](#5-spi-драйвер-ws2812)
6. [Система эффектов](#6-система-эффектов)
7. [Модель данных](#7-модель-данных)
8. [Аудио-визуализатор](#8-аудио-визуализатор)
9. [API модуля](#9-api-модуля)
10. [Интеграции](#10-интеграции)
11. [Требования к ресурсам](#11-требования-к-ресурсам)
12. [Конфигурация](#12-конфигурация)
13. [Логирование и отладка](#13-логирование-и-отладка)
14. [Критерии приёмки](#14-критерии-приёмки)
15. [План реализации](#15-план-реализации)

---

## 1. Обзор модуля

**led-core** — контроллер адресной RGB-матрицы 8×8 (64 WS2812-светодиода), выполняющий роль визуального интерфейса Чудо-Куба. Модуль отвечает за:

- Прямое управление матрицей через SPI Banana Pi (без промежуточных контроллеров)
- Систему предустановленных эффектов, отражающих состояние системы
- Аудио-визуализатор (FFT-анализ → бары на матрице)
- Плавные переходы между эффектами
- Приоритетную систему отображения (critical-эффекты прерывают обычные)
- API для управления из Dashboard и других сервисов
- Интеграцию с AI-ассистентом (состояния listening/thinking/speaking)
- Интеграцию с IoT (события устройств), календарём (напоминания), музыкой (визуализатор)

**Ключевой принцип:** матрица — это «лицо» куба. Она должна мгновенно реагировать на события системы, быть визуально привлекательной и при этом потреблять минимум CPU (чтобы не мешать работе других сервисов).

---

## 2. Цели и ограничения

### Цели
1. Обеспечить управление 64 WS2812-светодиодами напрямую с Banana Pi
2. Реализовать систему эффектов с плавными переходами
3. Создать аудио-визуализатор в реальном времени
4. Дать другим сервисам простой API для индикации состояний
5. Работать в фоновом режиме с минимальным потреблением CPU
6. Поддержать приоритеты эффектов (critical прерывает normal)

### Ограничения платформы
| Параметр | Значение | Следствие |
|----------|----------|-----------|
| CPU | ARM64 4-core | FFT-анализ должен быть оптимизирован |
| RAM | 4 ГБ | Буферы аудио — компактные |
| GPIO | SPI доступен | WS2812 через SPI-эмуляцию (не через bit-bang) |
| Реальное время | Linux не RT | Точные тайминги WS2812 через SPI (не через GPIO) |

### Ограничения WS2812
- Протокол: 800 KHz, бит кодируется длительностью high/low
- Linux не real-time → bit-bang через GPIO даёт мерцание
- **Решение:** SPI на 2.4 MHz (3×800 KHz), каждый бит WS2812 = 3 бита SPI
- Максимальная частота обновления: ~30 FPS (достаточно для плавных эффектов)
- Ток: до 60 мА на светодиод при максимальной яркости (64 × 60 мА = 3.8 А пиковое)
- Питание 5V обязательно от USB-хаба (не от GPIO Banana Pi)

---

## 3. Архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                    led-core (Docker)                         │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  Effect      │    │  Transition  │    │  Priority    │  │
│  │  Engine      │───▶│  Manager     │◀───│  Queue       │  │
│  │  (rendering) │    │  (blending)  │    │              │  │
│  └──────┬───────┘    └──────┬───────┘    └──────────────┘  │
│         │                   │                               │
│         ▼                   ▼                               │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  Audio       │    │  SPI         │    │  API         │  │
│  │  Analyzer    │    │  Driver      │    │  (FastAPI)   │  │
│  │  (FFT)       │    │  (WS2812)    │    │              │  │
│  └──────────────┘    └──────┬───────┘    └──────────────┘  │
│                             │                               │
└─────────────────────────────┼───────────────────────────────┘
                              │
                              ▼
                    SPI MOSI → DIN матрицы
                    (через level shifter 3.3V → 5V)
```

### Потоки данных

**Сценарий A: AI-ассистент слушает**
```
ai-core → POST /api/led/set {"effect": "listening", "priority": "high"}
→ Priority Queue: эффект "listening" становится активным
→ Effect Engine: рендерит кадры пульсирующего голубого круга
→ Transition Manager: плавный переход от предыдущего эффекта (200 мс)
→ SPI Driver: отправка кадров на матрицу (30 FPS)
→ Матрица: пульсирующий голубой круг
```

**Сценарий B: Музыка играет → визуализатор**
```
music-core → WebSocket /ws/audio-stream (PCM данные)
→ Audio Analyzer: FFT → 8 полос (по числу столбцов матрицы)
→ Effect Engine: рендерит бары (высота = амплитуда, цвет = градиент)
→ SPI Driver: отправка кадров
→ Матрица: танцующие бары
```

**Сценарий C: Напоминание календаря**
```
calendar-core → POST /api/led/set {"effect": "notification", "color": "#FF0000"}
→ Priority Queue: "notification" (priority=high) прерывает текущий эффект
→ Effect Engine: вспышка + затухание (5 секунд)
→ После завершения: возврат к предыдущему эффекту
```

---

## 4. Аппаратная часть и подключение

### 4.1. Схема подключения

```
Banana Pi M4 Zero              RGB матрица 8×8 (WS2812)
┌──────────────┐               ┌──────────────┐
│          3V3 │               │          DIN │◀──── SPI MOSI (через level shifter)
│        GPIO1 │──[SPI MOSI]──▶│              │
│              │               │          VCC │──── 5V (от USB-хаба)
│          GND │───────────────▶│          GND │──── GND (общий)
└──────────────┘               └──────────────┘

Level Shifter (3.3V → 5V)
┌──────────────┐
│          LV1 │◀──── GPIO1 (SPI MOSI, 3.3V)
│          HV1 │────▶ DIN матрицы (5V)
│           LV │──── 3V3 Banana Pi
│           HV │──── 5V (от USB-хаба)
│          GND │──── GND (общий)
└──────────────┘
```

### 4.2. Требования к компонентам

| Компонент | Характеристики | Обоснование |
|-----------|----------------|-------------|
| **Матрица** | 8×8 WS2812B, 5V, 64 LED | Стандартная, легко купить |
| **Level Shifter** | 4-канальный, 3.3V→5V, 10 MHz+ | WS2812 требует 5V логика, Banana Pi даёт 3.3V |
| **Питание 5V** | От USB-хаба, ≥ 4 А | Пиковое потребление 64 LED × 60 мА = 3.8 А |
| **Провода** | Короткие (< 20 см), сечение ≥ 0.5 мм² для VCC/GND | Избежать падения напряжения |
| **Конденсатор** | 100–470 мкФ, 10V, между VCC и GND матрицы | Сглаживание пиков тока |
| **Резистор** | 330–470 Ом последовательно с DIN | Защита первого LED от бросков |

### 4.3. Распиновка Banana Pi M4 Zero

**SPI0:**
- **MOSI:** GPIO1 (pin 19, BCM numbering)
- **SCLK:** GPIO3 (pin 23) — не используется для WS2812
- **CE0:** GPIO4 (pin 24) — не используется

**Включение SPI:**
```bash
# /boot/armbianEnv.txt
extraargs=spidev.bufsiz=8192
overlays=spi-spidev
param_spidev_spi_bus=0
```

После перезагрузки:
```bash
ls /dev/spidev0.0  # Должен появиться
```

---

## 5. SPI-драйвер WS2812

### 5.1. Принцип работы

WS2812 протокол:
- Бит '0': 350 ns high, 800 ns low
- Бит '1': 700 ns high, 600 ns low
- Reset: > 50 мкс low

SPI на 2.4 MHz (период 417 нс):
- 1 SPI бит = 417 нс
- 1 WS2812 бит = 3 SPI бита = 1250 нс

**Кодирование:**
```
WS2812 '0' (350/800 ns) → SPI 100 (417/833 ns) ≈ 350/850 ns ✓
WS2812 '1' (700/600 ns) → SPI 110 (833/417 ns) ≈ 850/350 ns ✓
Reset (>50 мкс low)     → SPI 0x00 × 128 байт ≈ 427 мкс ✓
```

### 5.2. Реализация на Python

```python
import spidev
import numpy as np
from typing import Tuple

class WS2812Driver:
    """SPI-драйвер для WS2812 матрицы."""
    
    def __init__(self, width: int = 8, height: int = 8, 
                 spi_bus: int = 0, spi_device: int = 0):
        self.width = width
        self.height = height
        self.num_leds = width * height
        
        # Буфер пикселей (RGB)
        self.pixels = np.zeros((height, width, 3), dtype=np.uint8)
        
        # SPI инициализация
        self.spi = spidev.SpiDev()
        self.spi.open(spi_bus, spi_device)
        self.spi.max_speed_hz = 2400000  # 2.4 MHz
        self.spi.mode = 0  # CPOL=0, CPHA=0
        self.spi.lsbfirst = False  # MSB first
        
        # Таблица кодирования байта → 3 SPI байта
        self._encode_table = self._build_encode_table()
    
    def _build_encode_table(self) -> np.ndarray:
        """Предварительный расчёт таблицы кодирования для скорости."""
        table = np.zeros((256, 3), dtype=np.uint8)
        for byte in range(256):
            encoded = []
            for bit_pos in range(7, -1, -1):
                bit = (byte >> bit_pos) & 1
                if bit:
                    encoded.extend([1, 1, 0])  # WS2812 '1'
                else:
                    encoded.extend([1, 0, 0])  # WS2812 '0'
            # Группируем в байты
            for i in range(3):
                val = 0
                for j in range(8):
                    val = (val << 1) | encoded[i * 8 + j]
                table[byte, i] = val
        return table
    
    def set_pixel(self, x: int, y: int, r: int, g: int, b: int):
        """Установить цвет пикселя."""
        if 0 <= x < self.width and 0 <= y < self.height:
            self.pixels[y, x] = [r, g, b]
    
    def set_all(self, r: int, g: int, b: int):
        """Залить всю матрицу одним цветом."""
        self.pixels[:, :] = [r, g, b]
    
    def clear(self):
        """Выключить все светодиоды."""
        self.pixels[:] = 0
    
    def show(self):
        """Отправить буфер на матрицу."""
        spi_data = bytearray()
        
        # Кодирование пикселей (GRB порядок для WS2812)
        for row in self.pixels:
            for r, g, b in row:
                # WS2812 ожидает GRB, не RGB
                spi_data.extend(self._encode_table[g])
                spi_data.extend(self._encode_table[r])
                spi_data.extend(self._encode_table[b])
        
        # Reset код (низкий уровень > 50 мкс)
        spi_data.extend([0] * 128)
        
        # Отправка
        self.spi.xfer2(spi_data)
    
    def close(self):
        """Закрыть SPI соединение."""
        self.spi.close()
```

### 5.3. Оптимизация производительности

**Проблема:** кодирование 64 LED × 3 байта × 3 SPI байта = 576 SPI байт на кадр. При 30 FPS это 17 280 байт/сек. SPI на 2.4 MHz передаёт 300 КБ/с, так что пропускной способности достаточно.

**Оптимизации:**
1. **Таблица кодирования:** предвычисленная, O(1) на байт
2. **NumPy буфер:** векторные операции для эффектов
3. **Батчинг:** отправка кадра одним `xfer2` вызовом
4. **Background thread:** рендеринг в отдельном потоке, SPI в своём

**Замер производительности:**
- Кодирование 64 LED: ~0.5 мс
- SPI передача: ~2 мс
- Итого на кадр: ~2.5 мс → 400 FPS теоретически
- Ограничение: 30 FPS (достаточно для глаза, экономит CPU)

---

## 6. Система эффектов

### 6.1. Архитектура Effect Engine

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
import asyncio

class EffectPriority(Enum):
    LOW = 1        # Фоновые (idle)
    NORMAL = 2     # Обычные (visualizer)
    HIGH = 3       # Важные (listening, notification)
    CRITICAL = 4   # Прерывающие (error, alarm)

@dataclass
class EffectConfig:
    name: str
    priority: EffectPriority
    duration_sec: Optional[float] = None  # None = бесконечно
    brightness: int = 100                 # 0-100
    primary_color: Tuple[int, int, int] = (255, 255, 255)
    secondary_color: Optional[Tuple[int, int, int]] = None
    speed: float = 1.0                    # Множитель скорости

class Effect(ABC):
    """Базовый класс эффекта."""
    
    def __init__(self, config: EffectConfig):
        self.config = config
        self.start_time = None
        self.frame_count = 0
    
    @abstractmethod
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        """Рендер одного кадра. Возвращает обновлённый буфер пикселей."""
        pass
    
    def is_finished(self, time_sec: float) -> bool:
        """Проверка завершения (для эффектов с длительностью)."""
        if self.config.duration_sec is None:
            return False
        return (time_sec - self.start_time) >= self.config.duration_sec
```

### 6.2. Предустановленные эффекты

#### A. `idle` — Ожидание системы
```python
class IdleEffect(Effect):
    """Мягкое дыхание, синий цвет."""
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        # Синусоидальная модуляция яркости (период 4 секунды)
        phase = (time_sec % 4.0) / 4.0
        brightness = 0.3 + 0.2 * math.sin(phase * 2 * math.pi)
        
        color = np.array(self.config.primary_color) * brightness
        pixels[:, :] = color.astype(np.uint8)
        return pixels
```

#### B. `listening` — Активен wake-word
```python
class ListeningEffect(Effect):
    """Пульсирующий голубой круг от центра."""
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        center_x, center_y = 3.5, 3.5
        phase = (time_sec % 1.5) / 1.5
        
        for y in range(8):
            for x in range(8):
                dist = math.sqrt((x - center_x)**2 + (y - center_y)**2)
                max_dist = 5.0
                normalized_dist = dist / max_dist
                
                # Волна от центра
                wave = math.exp(-((normalized_dist - phase) ** 2) * 10)
                brightness = wave * 0.8
                
                color = np.array(self.config.primary_color) * brightness
                pixels[y, x] = color.astype(np.uint8)
        
        return pixels
```

#### C. `thinking` — LLM генерирует ответ
```python
class ThinkingEffect(Effect):
    """Бегущие точки по периметру."""
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        pixels[:] = 0
        
        # Позиция точки (0-28 по периметру 8×8)
        pos = int((time_sec * 8 * self.config.speed) % 28)
        
        # Координаты периметра
        perimeter = self._get_perimeter_coords()
        x, y = perimeter[pos]
        
        # Яркая точка + затухающий хвост
        for i in range(5):
            tail_pos = (pos - i) % 28
            tx, ty = perimeter[tail_pos]
            brightness = 1.0 - (i * 0.2)
            color = np.array(self.config.primary_color) * brightness
            pixels[ty, tx] = color.astype(np.uint8)
        
        return pixels
```

#### D. `speaking` — TTS воспроизводит
```python
class SpeakingEffect(Effect):
    """Волны от центра."""
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        center_x, center_y = 3.5, 3.5
        
        for y in range(8):
            for x in range(8):
                dist = math.sqrt((x - center_x)**2 + (y - center_y)**2)
                
                # Несколько волн с разной фазой
                wave1 = math.sin(dist * 2 - time_sec * 5)
                wave2 = math.sin(dist * 3 - time_sec * 7)
                combined = (wave1 + wave2) / 2
                
                brightness = max(0, combined) * 0.7
                color = np.array(self.config.primary_color) * brightness
                pixels[y, x] = color.astype(np.uint8)
        
        return pixels
```

#### E. `visualizer` — Аудио-визуализатор
```python
class VisualizerEffect(Effect):
    """Бары по столбцам (FFT → 8 полос)."""
    
    def __init__(self, config: EffectConfig):
        super().__init__(config)
        self.bars = np.zeros(8)  # Высота баров (0-8)
        self.smoothing = 0.7
    
    def update_audio(self, fft_bands: np.ndarray):
        """Обновление от Audio Analyzer (8 полос)."""
        # fft_bands: нормализованные амплитуды (0-1) для 8 частотных полос
        self.bars = self.bars * self.smoothing + fft_bands * (1 - self.smoothing)
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        pixels[:] = 0
        
        for col in range(8):
            bar_height = int(self.bars[col] * 8)
            
            for row in range(bar_height):
                # Градиент от зелёного (низ) к красному (верх)
                t = row / 8.0
                r = int(255 * t)
                g = int(255 * (1 - t))
                b = 0
                
                brightness = self.config.brightness / 100.0
                pixels[7 - row, col] = [
                    int(r * brightness),
                    int(g * brightness),
                    int(b * brightness)
                ]
        
        return pixels
```

#### F. `notification` — Уведомление
```python
class NotificationEffect(Effect):
    """Вспышка + затухание."""
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        elapsed = time_sec - self.start_time
        
        if elapsed < 0.2:
            # Вспышка (200 мс)
            brightness = 1.0
        elif elapsed < 2.0:
            # Затухание (1.8 сек)
            t = (elapsed - 0.2) / 1.8
            brightness = 1.0 - t
        else:
            brightness = 0
        
        color = np.array(self.config.primary_color) * brightness
        pixels[:, :] = color.astype(np.uint8)
        return pixels
```

#### G. `error` — Ошибка
```python
class ErrorEffect(Effect):
    """Мигающий красный."""
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        # Мигание с частотой 2 Hz
        phase = (time_sec * 2) % 1.0
        brightness = 1.0 if phase < 0.5 else 0.0
        
        color = np.array(self.config.primary_color) * brightness
        pixels[:, :] = color.astype(np.uint8)
        return pixels
```

#### H. `boot` — Загрузка системы
```python
class BootEffect(Effect):
    """Радужный градиент, бегущий слева направо."""
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        offset = (time_sec * 2) % 8
        
        for y in range(8):
            for x in range(8):
                hue = ((x + offset) % 8) / 8.0
                r, g, b = self._hsv_to_rgb(hue, 1.0, 0.7)
                pixels[y, x] = [r, g, b]
        
        return pixels
```

### 6.3. Transition Manager

Плавные переходы между эффектами (200 мс blending):

```python
class TransitionManager:
    def __init__(self, transition_duration_sec: float = 0.2):
        self.duration = transition_duration_sec
        self.current_effect = None
        self.previous_frame = None
        self.transition_start = None
    
    def set_effect(self, effect: Effect):
        """Переключение на новый эффект с плавным переходом."""
        self.previous_frame = self.current_frame.copy() if self.current_effect else None
        self.current_effect = effect
        self.transition_start = time.time()
    
    def render(self, pixels: np.ndarray, time_sec: float) -> np.ndarray:
        if self.transition_start and self.previous_frame is not None:
            elapsed = time_sec - self.transition_start
            if elapsed < self.duration:
                # Blending
                t = elapsed / self.duration
                new_frame = self.current_effect.render(pixels.copy(), time_sec)
                blended = (self.previous_frame * (1 - t) + new_frame * t).astype(np.uint8)
                return blended
        
        # Обычный рендеринг
        return self.current_effect.render(pixels, time_sec)
```

### 6.4. Priority Queue

Приоритетная очередь эффектов:

```python
import heapq

class PriorityEffectQueue:
    def __init__(self):
        self.queue = []  # heap: (-priority, timestamp, effect)
        self.current_effect = None
    
    def push(self, effect: Effect):
        """Добавить эффект в очередь."""
        priority = -effect.config.priority.value  # min-heap → max-priority
        heapq.heappush(self.queue, (priority, time.time(), effect))
    
    def get_active(self) -> Optional[Effect]:
        """Получить активный эффект (с наивысшим приоритетом)."""
        # Удаление завершённых эффектов
        while self.queue:
            _, _, effect = self.queue[0]
            if effect.is_finished(time.time()):
                heapq.heappop(self.queue)
            else:
                break
        
        if self.queue:
            _, _, top_effect = self.queue[0]
            return top_effect
        return None
```

**Логика приоритетов:**
- `CRITICAL` (error, alarm) прерывает всё
- `HIGH` (listening, notification) прерывает normal/low
- `NORMAL` (visualizer) прерывает low
- `LOW` (idle) — фоновый, никогда не прерывает

После завершения high-priority эффекта — возврат к предыдущему.

---

## 7. Модель данных

### Схема SQLite (`led.db`)

```sql
-- Пользовательские эффекты
CREATE TABLE custom_effects (
    id INTEGER PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    effect_type TEXT NOT NULL,  -- preset | script
    config_json TEXT NOT NULL,  -- JSON: параметры эффекта
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Пресеты (быстрые настройки)
CREATE TABLE presets (
    id INTEGER PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    effect_slug TEXT NOT NULL REFERENCES custom_effects(slug),
    brightness INTEGER DEFAULT 100,
    primary_color TEXT DEFAULT '#FFFFFF',
    secondary_color TEXT,
    speed REAL DEFAULT 1.0,
    is_favorite BOOLEAN DEFAULT 0
);

-- Журнал событий (для отладки и статистики)
CREATE TABLE effect_events (
    id INTEGER PRIMARY KEY,
    effect_slug TEXT NOT NULL,
    source TEXT NOT NULL,  -- dashboard | ai | iot | calendar | music | system
    priority TEXT NOT NULL,
    duration_sec REAL,
    triggered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Настройки
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Индексы
CREATE INDEX idx_events_triggered ON effect_events(triggered_at);
CREATE INDEX idx_events_source ON effect_events(source);
```

### Примеры данных

**Предустановленные эффекты (insert при инициализации):**
```sql
INSERT INTO custom_effects (slug, name, effect_type, config_json) VALUES
('idle', 'Ожидание', 'preset', '{"class": "IdleEffect", "default_color": "#0088FF"}'),
('listening', 'Слушает', 'preset', '{"class": "ListeningEffect", "default_color": "#00FFFF"}'),
('thinking', 'Думает', 'preset', '{"class": "ThinkingEffect", "default_color": "#FFAA00"}'),
('speaking', 'Говорит', 'preset', '{"class": "SpeakingEffect", "default_color": "#00FF00"}'),
('visualizer', 'Визуализатор', 'preset', '{"class": "VisualizerEffect"}'),
('notification', 'Уведомление', 'preset', '{"class": "NotificationEffect", "default_duration": 5}'),
('error', 'Ошибка', 'preset', '{"class": "ErrorEffect", "default_color": "#FF0000"}'),
('boot', 'Загрузка', 'preset', '{"class": "BootEffect", "default_duration": 10}');
```

**Настройки:**
```sql
INSERT INTO settings (key, value) VALUES
('default_brightness', '80'),
('transition_duration_sec', '0.2'),
('fps_limit', '30'),
('audio_visualizer_enabled', 'true');
```

---

## 8. Аудио-визуализатор

### 8.1. Архитектура Audio Analyzer

```python
import numpy as np
from scipy import signal

class AudioAnalyzer:
    """FFT-анализ аудио для визуализатора."""
    
    def __init__(self, sample_rate: int = 44100, fft_size: int = 1024):
        self.sample_rate = sample_rate
        self.fft_size = fft_size
        self.num_bands = 8  # По числу столбцов матрицы
        
        # Частотные полосы (логарифмическое распределение)
        self.band_edges = self._compute_band_edges()
        
        # Окно Hann для уменьшения утечки спектра
        self.window = np.hanning(fft_size)
        
        # Буфер аудио (кольцевой)
        self.buffer = np.zeros(fft_size)
        self.buffer_pos = 0
    
    def _compute_band_edges(self) -> np.ndarray:
        """Вычисление границ частотных полос (логарифмически)."""
        # От 60 Hz до 10 kHz (человеческий слух)
        min_freq = 60
        max_freq = 10000
        edges = np.logspace(
            np.log10(min_freq),
            np.log10(max_freq),
            self.num_bands + 1
        )
        return edges
    
    def process_audio(self, audio_chunk: np.ndarray) -> np.ndarray:
        """Обработка порции аудио → 8 нормализованных амплитуд."""
        # Добавление в буфер
        chunk_len = len(audio_chunk)
        if self.buffer_pos + chunk_len > self.fft_size:
            # Переполнение → сдвиг
            self.buffer = np.roll(self.buffer, -chunk_len)
            self.buffer_pos = self.fft_size - chunk_len
        
        self.buffer[self.buffer_pos:self.buffer_pos + chunk_len] = audio_chunk
        self.buffer_pos = (self.buffer_pos + chunk_len) % self.fft_size
        
        # FFT
        windowed = self.buffer * self.window
        spectrum = np.abs(np.fft.rfft(windowed)) ** 2
        
        # Интеграция по полосам
        bands = np.zeros(self.num_bands)
        freqs = np.fft.rfftfreq(self.fft_size, 1 / self.sample_rate)
        
        for i in range(self.num_bands):
            mask = (freqs >= self.band_edges[i]) & (freqs < self.band_edges[i + 1])
            bands[i] = np.sum(spectrum[mask])
        
        # Нормализация (log scale + clipping)
        bands = np.log1p(bands)
        bands = bands / (np.max(bands) + 1e-6)
        bands = np.clip(bands, 0, 1)
        
        return bands
```

### 8.2. Интеграция с music-core

**music-core** стримит PCM-данные в **led-core** через WebSocket:

```python
# music-core (отправитель)
async def stream_audio_to_led():
    async with websockets.connect("ws://led-core:8005/ws/audio-stream") as ws:
        while player.is_playing:
            # Чтение PCM из MPV (через pipe или shared memory)
            pcm_chunk = await mpv.read_audio_chunk(sample_rate=44100, format='float32')
            await ws.send(pcm_chunk.tobytes())
            await asyncio.sleep(0.02)  # 50 Hz
```

**led-core (получатель):**
```python
@router.websocket("/ws/audio-stream")
async def audio_stream(websocket: WebSocket):
    await websocket.accept()
    analyzer = AudioAnalyzer()
    
    try:
        while True:
            data = await websocket.receive_bytes()
            pcm = np.frombuffer(data, dtype=np.float32)
            bands = analyzer.process_audio(pcm)
            
            # Обновление визуализатора
            if current_effect and isinstance(current_effect, VisualizerEffect):
                current_effect.update_audio(bands)
    except WebSocketDisconnect:
        pass
```

### 8.3. Производительность

- FFT 1024 точек: ~0.1 мс на ARM64
- Обработка 50 раз/сек: ~5 мс/сек CPU
- Влияние на систему: пренебрежимо малое

---

## 9. API модуля

### 9.1. Управление эффектами

#### `POST /api/led/set`
Установить эффект.

**Request:**
```json
{
  "effect": "listening",
  "priority": "high",
  "brightness": 80,
  "primary_color": "#00FFFF",
  "secondary_color": null,
  "speed": 1.0,
  "duration_sec": null
}
```

**Response:**
```json
{
  "status": "ok",
  "active_effect": "listening",
  "priority": "high",
  "queued_effects": 2
}
```

#### `POST /api/led/clear`
Очистить очередь и вернуть к `idle`.

#### `GET /api/led/status`
Текущее состояние.

**Response:**
```json
{
  "active_effect": "visualizer",
  "priority": "normal",
  "brightness": 80,
  "fps": 30,
  "uptime_sec": 3600,
  "queued_effects": 0,
  "audio_stream_connected": true
}
```

### 9.2. Пресеты

#### `GET /api/presets`
Список пресетов.

#### `POST /api/presets`
Создать пресет.

#### `POST /api/presets/{id}/activate`
Активировать пресет.

### 9.3. Настройки

#### `GET /api/settings`
#### `PUT /api/settings`
Параметры: `default_brightness`, `transition_duration_sec`, `fps_limit`, `audio_visualizer_enabled`.

### 9.4. Тестирование

#### `POST /api/test/pixel`
Установить один пиксель (для отладки).

**Request:**
```json
{
  "x": 3,
  "y": 4,
  "r": 255,
  "g": 0,
  "b": 0
}
```

#### `POST /api/test/pattern`
Залить матрицу паттерном (solid, gradient, checkerboard).

#### `GET /api/test/fps`
Замер реальной частоты обновления.

### 9.5. Журнал

#### `GET /api/events`
История активаций эффектов.

**Query:** `source`, `limit`, `from_date`

---

## 10. Интеграции

### 10.1. AI-ассистент

| Событие | Эффект | Приоритет |
|---------|--------|-----------|
| Wake-word detected | `listening` | HIGH |
| LLM генерирует | `thinking` | HIGH |
| TTS воспроизводит | `speaking` | HIGH |
| Ошибка распознавания | `error` | CRITICAL (кратко) |

**Вызов:**
```python
POST http://led-core:8005/api/led/set
{"effect": "listening", "priority": "high", "duration_sec": null}
```

### 10.2. Музыкальный сервер

| Событие | Эффект | Приоритет |
|---------|--------|-----------|
| Музыка играет | `visualizer` | NORMAL |
| Пауза | возврат к `idle` | — |

**Поток аудио:** WebSocket `/ws/audio-stream` от music-core.

### 10.3. IoT-контроллер

| Событие | Эффект | Приоритет |
|---------|--------|-----------|
| Устройство offline | `error` (кратко) | HIGH |
| Сработала автоматизация | `notification` | HIGH |
| Сцена активирована | кастомный эффект сцены | NORMAL |

### 10.4. Календарь

| Событие | Эффект | Приоритет |
|---------|--------|-----------|
| Напоминание | `notification` | HIGH |
| Начало события | `notification` | HIGH |

### 10.5. Dashboard

- Страница «Подсветка»: выбор эффекта, цвета, яркости
- Пресеты: быстрые настройки
- Тестовые кнопки: «Тест пикселя», «Тест паттерна»

### 10.6. Системные события

| Событие | Эффект | Приоритет |
|---------|--------|-----------|
| Загрузка куба | `boot` | LOW (10 сек) |
| Критическая ошибка сервиса | `error` | CRITICAL |
| Обновление ПО | `notification` (зелёный) | NORMAL |

---

## 11. Требования к ресурсам

### RAM (пиковое потребление)
| Компонент | RAM |
|-----------|-----|
| FastAPI + обработчики | ~80 МБ |
| WS2812 буфер (64 × 3 байта) | ~1 КБ |
| Audio Analyzer (FFT буферы) | ~10 МБ |
| Transition Manager | ~1 КБ |
| SQLite (кэш) | ~5 МБ |
| **ИТОГО** | **~95 МБ** |

### CPU
- Idle (эффект `idle`, 30 FPS): ~2% одного ядра
- Визуализатор (FFT 50 Hz): ~5% одного ядра
- Сложные эффекты (thinking, speaking): ~3% одного ядра
- SPI передача: ~1% (фоновый поток)

### Диск
- База данных: ~1 МБ
- Логи: ~2 МБ/день

### Сеть
- WebSocket аудио-поток: ~700 Кбит/с (44.1 kHz, float32, mono)
- API вызовы: пренебрежимо мало

---

## 12. Конфигурация

### `config.yaml`
```yaml
service:
  name: "led-core"
  port: 8005
  log_level: "INFO"

hardware:
  matrix_width: 8
  matrix_height: 8
  spi_bus: 0
  spi_device: 0
  spi_speed_hz: 2400000

rendering:
  fps_limit: 30
  transition_duration_sec: 0.2
  default_brightness: 80
  gamma_correction: 2.2  # Для более естественных цветов

effects:
  idle:
    default_color: "#0088FF"
    period_sec: 4.0
  listening:
    default_color: "#00FFFF"
    pulse_period_sec: 1.5
  thinking:
    default_color: "#FFAA00"
    speed: 1.0
  speaking:
    default_color: "#00FF00"
    wave_speed: 5.0
  visualizer:
    smoothing: 0.7
    color_gradient: "green_to_red"
  notification:
    default_duration_sec: 5.0
    flash_duration_sec: 0.2
  error:
    default_color: "#FF0000"
    blink_frequency_hz: 2.0
  boot:
    default_duration_sec: 10.0

audio:
  enabled: true
  sample_rate: 44100
  fft_size: 1024
  num_bands: 8
  min_freq_hz: 60
  max_freq_hz: 10000

database:
  path: "/mnt/ssd/db/led.db"
  wal_mode: true

integrations:
  ai_core: "http://ai-core:8002"
  music_core: "http://music-core:8001"
  iot_core: "http://iot-core:8004"
  calendar_core: "http://calendar-core:8003"
  dashboard: "http://dashboard:80"
```

---

## 13. Логирование и отладка

### Структура логов
```
[2026-11-13 14:32:01] [INFO] [driver] SPI initialized, bus=0, device=0, speed=2.4MHz
[2026-11-13 14:32:01] [INFO] [engine] Effect engine started, fps=30
[2026-11-13 14:32:02] [INFO] [effect] Activated: idle (priority=LOW)
[2026-11-13 14:32:05] [INFO] [effect] Activated: listening (priority=HIGH) source=ai
[2026-11-13 14:32:07] [INFO] [effect] Activated: thinking (priority=HIGH) source=ai
[2026-11-13 14:32:08] [INFO] [effect] Activated: speaking (priority=HIGH) source=ai
[2026-11-13 14:32:10] [INFO] [effect] Returned to: idle
[2026-11-13 14:32:15] [INFO] [audio] Audio stream connected from music-core
[2026-11-13 14:32:15] [INFO] [effect] Activated: visualizer (priority=NORMAL) source=music
[2026-11-13 14:35:00] [WARN] [audio] Audio stream disconnected
[2026-11-13 14:35:00] [INFO] [effect] Returned to: idle
```

### Отладочные endpoints
- `GET /api/debug/matrix` — текущий буфер пикселей (JSON)
- `GET /api/debug/fps` — реальная частота обновления
- `GET /api/debug/spi` — статус SPI соединения
- `POST /api/debug/raw` — отправка сырых SPI данных (для тестов)
- `GET /api/debug/queue` — содержимое priority queue
- `GET /api/debug/audio` — статус аудио-потока и последние FFT-полосы

### Диагностика типовых проблем

| Симптом | Проверка |
|---------|----------|
| Матрица мерцает | Проверить SPI speed (должен быть 2.4 MHz), level shifter |
| Не все LED горят | Проверить порядок GRB, подключение DIN |
| Эффекты тормозят | Проверить CPU load, fps_limit, отключить визуализатор |
| Визуализатор не реагирует | Проверить WebSocket подключение от music-core |
| Цвета искажены | Проверить gamma correction, primary_color формат |

---

## 14. Критерии приёмки

### Функциональные
- [ ] SPI-драйвер корректно управляет 64 WS2812 (нет мерцания)
- [ ] Все 8 предустановленных эффектов работают и выглядят привлекательно
- [ ] Плавные переходы между эффектами (200 мс blending)
- [ ] Priority queue корректно обрабатывает прерывания
- [ ] Аудио-визуализатор реагирует на музыку в реальном времени
- [ ] API принимает запросы от всех интеграций (ai, music, iot, calendar)
- [ ] Настройки (яркость, FPS) применяются мгновенно
- [ ] Пресеты сохраняются и активируются
- [ ] Журнал событий ведётся корректно

### Нефункциональные
- [ ] Пиковое потребление RAM < 100 МБ
- [ ] CPU в idle < 3% одного ядра
- [ ] Частота обновления стабильно 30 FPS
- [ ] Docker-образ < 150 МБ
- [ ] Время холодного старта < 5 секунд
- [ ] SPI передача не блокирует основной event loop

### Пользовательские
- [ ] Матрица мгновенно реагирует на голосовые команды (задержка < 100 мс)
- [ ] Визуализатор выглядит синхронно с музыкой (задержка < 50 мс)
- [ ] Эффекты визуально приятные, без дёрганья
- [ ] Настройка яркости удобна (не слишком тускло/ярко)
- [ ] Отладка через test-endpoints удобна для разработки прошивок

---

## 15. План реализации

### Этап 1: Аппаратная часть и SPI-драйвер (3 дня)
1. Сборка схемы (матрица + level shifter + питание)
2. Включение SPI в Armbian
3. Реализация WS2812Driver (таблица кодирования)
4. Тесты: один пиксель, вся матрица, паттерны
5. Замер производительности SPI

### Этап 2: Effect Engine (4 дня)
1. Базовый класс Effect
2. Реализация 8 предустановленных эффектов
3. Transition Manager (blending)
4. Priority Queue
5. Тесты всех эффектов

### Этап 3: Audio Analyzer (3 дня)
1. FFT-реализация (scipy)
2. Частотные полосы (логарифмические)
3. Интеграция с VisualizerEffect
4. WebSocket для приёма аудио от music-core
5. Тесты на разной музыке

### Этап 4: FastAPI + модель данных (2 дня)
1. API endpoints (set, clear, status)
2. SQLite схема
3. Пресеты
4. Настройки
5. Журнал событий

### Этап 5: Интеграции (3 дня)
1. AI-ассистент (listening, thinking, speaking)
2. Музыкальный сервер (визуализатор)
3. IoT-контроллер (события)
4. Календарь (напоминания)
5. End-to-end тесты

### Этап 6: Dashboard UI (2 дня)
1. Страница «Подсветка» (выбор эффекта, цвета)
2. Пресеты (список, активация)
3. Тестовые кнопки
4. Настройки (яркость, FPS)

### Этап 7: Оптимизация и полировка (2 дня)
1. Профилирование CPU/RAM
2. Gamma correction
3. Логирование и debug-endpoints
4. Документация по подключению матрицы

**Итого:** ~19 рабочих дней

---

## 📚 Связанные документы

- `SPEC_AI.md` — интеграция состояний AI-ассистента
- `SPEC_MUSIC.md` — аудио-поток для визуализатора
- `SPEC_IOT.md` — события устройств
- `SPEC_CALENDAR.md` — напоминания
- `SPEC_DASHBOARD.md` — UI управления подсветкой
- `INSTALL.md` — подключение матрицы и настройка SPI

