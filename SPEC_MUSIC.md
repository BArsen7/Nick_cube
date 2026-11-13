# 🎵 SPEC_MUSIC.md — Техническое задание на музыкальный сервер (music-core)

## 📋 Содержание
1. [Обзор модуля](#1-обзор-модуля)
2. [Цели и ограничения](#2-цели-и-ограничения)
3. [Архитектура](#3-архитектура)
4. [Компоненты системы](#4-компоненты-системы)
5. [Модель данных](#5-модель-данных)
6. [Система рекомендаций](#6-система-рекомендаций)
7. [Аудио-тракт и режимы вывода](#7-аудио-тракт-и-режимы-вывода)
8. [API модуля](#8-api-модуля)
9. [Интеграции](#9-интеграции)
10. [Требования к ресурсам](#10-требования-к-ресурсам)
11. [Конфигурация](#11-конфигурация)
12. [Логирование и отладка](#12-логирование-и-отладка)
13. [Критерии приёмки](#13-критерии-приёмки)
14. [План реализации](#14-план-реализации)

---

## 1. Обзор модуля

**music-core** — локальный музыкальный сервер с Hi-Fi воспроизведением, потоковой отдачей и интеллектуальной системой рекомендаций. Модуль обеспечивает:

- Сканирование и индексацию музыкальной библиотеки (FLAC/WAV/MP3/AAC/OGG)
- Bit-perfect стриминг без перекодирования
- Content-based рекомендации на основе аудио-признаков
- Локальное Hi-Fi воспроизведение через USB аудиокарту 5.1
- Клиентский стриминг в браузер или мобильное устройство
- Глобальный плеер в Dashboard с persistent-состоянием
- Управление через AI-ассистент (Function Calling)
- Интеграцию с Bluetooth A2DP Sink (куб как колонка)

**Ключевой принцип:** максимальное качество звука (Hi-Fi) при минимальной нагрузке на CPU. Никакого перекодирования — только bit-perfect отдача или прямой вывод через MPV.

---

## 2. Цели и ограничения

### Цели
1. Создать персональную музыкальную библиотеку с удобным доступом
2. Обеспечить Hi-Fi качество воспроизведения на уровне аудиосистем
3. Предоставить умные рекомендации без облачных зависимостей
4. Поддержать гибкие сценарии вывода (куб / клиент / Bluetooth)
5. Интегрироваться с AI-ассистентом для голосового управления

### Ограничения платформы
| Параметр | Значение | Следствие |
|----------|----------|-----------|
| CPU | ARM64 4-core | Анализ аудио (librosa) — тяжёлая операция, только по расписанию |
| RAM | 4 ГБ | Векторы признаков должны храниться компактно |
| Диск | SSD 1 ТБ | Библиотека любого разумного размера помещается |
| Сеть | Локальная Wi-Fi/Ethernet | Стриминг FLAC без проблем на 100 Мбит/с |

### Ограничения качества
- Bit-perfect только для форматов без потерь (FLAC, WAV, ALAC)
- Для MP3/AAC/OGG — прямая отдача файла (декодирование на клиенте)
- Частота дискретизации: до 192 kHz (ограничение USB аудиокарты)
- Разрядность: до 24 bit

---

## 3. Архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                   music-core (Docker)                        │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  Library     │    │  Metadata    │    │  Recommend-  │  │
│  │  Scanner     │───▶│  Extractor   │───▶│  ation       │  │
│  │  (watchdog)  │    │  (mutagen +  │    │  Engine      │  │
│  │              │    │   librosa)   │    │  (cosine)    │  │
│  └──────────────┘    └──────────────┘    └──────────────┘  │
│         │                    │                    │         │
│         ▼                    ▼                    ▼         │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              SQLite (music.db)                       │  │
│  │  tracks | albums | artists | playlists | features    │  │
│  └──────────────────────────────────────────────────────┘  │
│         │                                                   │
│         ▼                                                   │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  Streaming   │    │  Local       │    │  Player      │  │
│  │  Server      │    │  Player      │    │  State       │  │
│  │  (FileResp)  │    │  (MPV)       │    │  Manager     │  │
│  └──────┬───────┘    └──────┬───────┘    └──────────────┘  │
│         │                   │                               │
└─────────┼───────────────────┼───────────────────────────────┘
          │                   │
          ▼                   ▼
    HTTP-клиент        PipeWire → USB Audio 5.1
    (браузер/телефон)  (локальные колонки)
```

### Потоки данных

**Сценарий A: Клиентский стриминг (звук на устройстве пользователя)**
```
Dashboard UI → POST /api/music/play (target=client)
            → GET /api/music/stream/{id}
            → FileResponse (bit-perfect)
            → HTML5 <audio> в браузере
            → Динамики клиента
```

**Сценарий B: Локальное Hi-Fi (звук на кубе)**
```
Dashboard UI → POST /api/music/play (target=cube)
            → FastAPI запускает MPV subprocess
            → MPV → PipeWire → USB Audio 5.1
            → Колонки, подключённые к кубу
            ← WebSocket для статуса (позиция, громкость)
```

**Сценарий C: Bluetooth A2DP Sink (звук на кубе с телефона)**
```
Телефон → Bluetooth A2DP → BlueZ → PipeWire → USB Audio 5.1
(Этот сценарий работает независимо от music-core, на уровне ОС)
```

---

## 4. Компоненты системы

### 4.1. Library Scanner
**Задача:** отслеживать изменения в папке с музыкой и обновлять базу данных.

**Технология:** `watchdog` (filesystem events) + периодический полный скан

**Требования:**
- Поддерживаемые форматы: FLAC, WAV, MP3, AAC (M4A), OGG, ALAC, AIFF
- Автоматическое обнаружение новых файлов
- Автоматическое удаление записей о удалённых файлах
- Обновление записей при изменении файлов
- Игнорирование скрытых файлов и папок (`.`, `..`, `.DS_Store`)
- Поддержка вложенных папок (артист / альбом / трек)

**Стратегия сканирования:**
1. При старте — полный скан библиотеки
2. В процессе работы — watchdog отслеживает изменения
3. Раз в сутки — полный ре-скан для надёжности (cron)

**Конфигурация:**
```yaml
library:
  paths:
    - "/mnt/ssd/data/music_library"
  supported_formats: ["flac", "wav", "mp3", "m4a", "ogg", "aiff", "alac"]
  ignore_patterns: ["*.tmp", ".*", "Thumbs.db"]
  full_rescan_cron: "0 3 * * *"  # Каждую ночь в 03:00
```

### 4.2. Metadata Extractor
**Задача:** извлекать метаданные из аудиофайлов.

**Технология:** `mutagen` (основной) + `tinytag` (fallback)

**Извлекаемые данные:**
- **Базовые:** title, artist, album, album_artist, track_number, disc_number, year, genre
- **Технические:** duration, bitrate, sample_rate, channels, codec, file_size
- **Дополнительные:** composer, comment, lyrics (опционально)
- **Обложки:** извлечение embedded cover art (APIC для MP3,Picture для FLAC)

**Нормализация:**
- Удаление пробелов в начале/конце
- Приведение к UTF-8
- Объединение "Unknown Artist" / "Unknown Album" в отдельные сущности
- Извлечение года из даты (если формат "2026-11-13" → 2026)

### 4.3. Audio Feature Extractor
**Задача:** извлекать аудио-признаки для системы рекомендаций.

**Технология:** `librosa` + `numpy` + `soundfile`

**Извлекаемые признаки (на трек):**
| Признак | Метод | Размерность | Назначение |
|---------|-------|-------------|------------|
| **Tempo (BPM)** | `librosa.beat.beat_track` | 1 значение | Ритм-совместимость |
| **Key** | `librosa.feature.chroma_cqt` + Krumhansl | 1 значение (нота + мажор/минор) | Гармоническая совместимость |
| **Energy (RMS)** | `librosa.feature.rms` | среднее + std | Динамический диапазон |
| **Spectral Centroid** | `librosa.feature.spectral_centroid` | среднее | "Яркость" звука |
| **Zero Crossing Rate** | `librosa.feature.zero_crossing_rate` | среднее | Перкуссивность |
| **MFCC (13 коэффициентов)** | `librosa.feature.mfcc` | 13 средних | Тимбр |
| **Spectral Rolloff** | `librosa.feature.spectral_rolloff` | среднее | Распределение частот |

**Оптимизация для ARM64:**
- Анализ только первых 60 секунд трека (достаточно для признаков)
- Downsampling до 22050 Hz для анализа (оригинал не трогаем)
- Моно-микс для анализа (стерео не нужно для признаков)
- Обработка в фоновом потоке с низким приоритетом
- Прогресс-бар в API для отслеживания

**Ресурсы:**
- Время анализа одного трека: ~3–5 секунд на ARM64
- RAM при анализе: ~150 МБ (пиковое)
- CPU: ~80% одного ядра во время анализа

### 4.4. Recommendation Engine
**Задача:** подбирать похожие треки и формировать рекомендации.

**Алгоритм:** Content-based filtering через cosine similarity

**Математика:**
```
similarity(A, B) = dot(v_A, v_B) / (||v_A|| * ||v_B||)
```
где `v_A` и `v_B` — нормализованные векторы признаков треков.

**Вектор признаков (19 измерений):**
```
[BPM_norm, Key_encoded, Energy, SpectralCentroid, ZCR,
 MFCC_1..13, SpectralRolloff, Genre_encoded]
```

**Хранение:**
- Векторы хранятся в SQLite как BLOB (numpy array → bytes)
- При загрузке — десериализация в numpy array
- Для 10 000 треков: ~10 000 × 19 × 4 байта ≈ 760 КБ (вмещается в RAM)

**Стратегия рекомендаций:**
1. **Похожие треки:** top-20 по cosine similarity к текущему
2. **Рекомендации на основе плейлиста:** усреднение векторов треков плейлиста → top-20
3. **Рекомендации на основе жанра:** фильтрация по жанру + similarity
4. **Случайные открытия:** треки, которые пользователь ещё не слушал, с низкой схожестью к прослушанному

**Кэширование:**
- Top-50 рекомендаций для каждого трека предрассчитываются ночью
- Сохраняются в таблицу `recommendations_cache`
- При запросе — отдача из кэша (мгновенно)

### 4.5. Streaming Server
**Задача:** отдавать аудиофайлы клиентам по HTTP.

**Технология:** FastAPI `FileResponse` + `aiofiles`

**Требования:**
- **Bit-perfect:** никаких перекодирований, отдача исходного файла
- **Range requests:** поддержка HTTP Range для перемотки
- **MIME-типы:** корректные `audio/flac`, `audio/mpeg`, `audio/wav`, `audio/mp4`, `audio/ogg`
- **Кэширование:** заголовки `Cache-Control`, `ETag` для оптимизации
- **Обложки:** отдельный endpoint `/api/music/cover/{track_id}` с кэшированием
- **Chunked transfer:** для больших файлов (FLAC 50+ МБ)

**Пример:**
```python
@router.get("/stream/{track_id}")
async def stream_track(track_id: int):
    track = db.get_track(track_id)
    return FileResponse(
        path=track.file_path,
        media_type=track.mime_type,
        filename=track.filename,
        headers={
            "Cache-Control": "public, max-age=31536000",
            "Accept-Ranges": "bytes"
        }
    )
```

### 4.6. Local Player (MPV)
**Задача:** воспроизводить музыку на самом кубе через USB аудиокарту.

**Технология:** `mpv` через subprocess (или `python-mpv`)

**Обоснование MPV:**
- Bit-perfect воспроизведение (режим `gapless`)
- Поддержка всех форматов "из коробки"
- Интеграция с PipeWire
- Низкая задержка
- Управление через IPC (JSON protocol)

**Запуск:**
```python
import subprocess

def play_on_cube(track_path: str, device: str = "pulse"):
    subprocess.Popen([
        "mpv",
        "--no-video",
        f"--audio-device={device}",
        "--gapless=yes",
        "--audio-samplerate=no",  # Не ресемплировать
        "--audio-format=no",       # Не менять формат
        track_path
    ])
```

**Управление через MPV IPC:**
- Pause / Resume
- Seek (перемотка)
- Volume
- Playlist (next/prev)
- Get current position
- Get metadata

**Состояние плеера** хранится в памяти и синхронизируется с клиентами через WebSocket.

### 4.7. Player State Manager
**Задача:** хранить состояние плеера и синхронизировать его между клиентами.

**Состояние:**
```python
class PlayerState:
    current_track: Optional[Track]
    is_playing: bool
    position_seconds: float
    volume: int  # 0-100
    target: str  # "cube" | "client"
    queue: List[Track]
    queue_position: int
    shuffle: bool
    repeat: str  # "none" | "one" | "all"
    history: List[Track]  # Последние 50 треков
```

**Синхронизация:**
- WebSocket endpoint `/ws/player` для real-time обновлений
- Все клиенты Dashboard видят одинаковое состояние
- При подключении нового клиента — передача текущего состояния
- При изменении состояния — broadcast всем подключённым клиентам

---

## 5. Модель данных

### Схема SQLite (`music.db`)

```sql
-- Треки
CREATE TABLE tracks (
    id INTEGER PRIMARY KEY,
    file_path TEXT UNIQUE NOT NULL,
    filename TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    mime_type TEXT NOT NULL,
    duration_seconds REAL NOT NULL,
    bitrate INTEGER,
    sample_rate INTEGER,
    channels INTEGER,
    codec TEXT,
    title TEXT,
    artist_id INTEGER REFERENCES artists(id),
    album_id INTEGER REFERENCES albums(id),
    track_number INTEGER,
    disc_number INTEGER,
    year INTEGER,
    genre TEXT,
    composer TEXT,
    comment TEXT,
    has_cover BOOLEAN DEFAULT 0,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_played_at TIMESTAMP,
    play_count INTEGER DEFAULT 0,
    skip_count INTEGER DEFAULT 0,
    rating INTEGER CHECK(rating BETWEEN 0 AND 5)
);

-- Артисты
CREATE TABLE artists (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    sort_name TEXT,
    album_count INTEGER DEFAULT 0,
    track_count INTEGER DEFAULT 0
);

-- Альбомы
CREATE TABLE albums (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    artist_id INTEGER REFERENCES artists(id),
    year INTEGER,
    genre TEXT,
    cover_path TEXT,
    track_count INTEGER DEFAULT 0,
    duration_seconds REAL DEFAULT 0,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(title, artist_id)
);

-- Плейлисты
CREATE TABLE playlists (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    is_smart BOOLEAN DEFAULT 0,  -- Автообновляемый (рекомендации)
    smart_query TEXT,             -- JSON с правилами
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP
);

-- Связь плейлист-трек
CREATE TABLE playlist_tracks (
    playlist_id INTEGER REFERENCES playlists(id) ON DELETE CASCADE,
    track_id INTEGER REFERENCES tracks(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (playlist_id, track_id)
);

-- Аудио-признаки (для рекомендаций)
CREATE TABLE track_features (
    track_id INTEGER PRIMARY KEY REFERENCES tracks(id) ON DELETE CASCADE,
    tempo_bpm REAL,
    key_notation TEXT,         -- "C major", "A minor"
    key_code INTEGER,          -- 0-23 для быстрого сравнения
    energy REAL,
    spectral_centroid REAL,
    zero_crossing_rate REAL,
    spectral_rolloff REAL,
    mfcc_vector BLOB,          -- numpy array, 13 float32
    features_version INTEGER DEFAULT 1,
    analyzed_at TIMESTAMP
);

-- Кэш рекомендаций
CREATE TABLE recommendations_cache (
    track_id INTEGER REFERENCES tracks(id) ON DELETE CASCADE,
    recommended_track_ids BLOB,  -- numpy array of int32, top-50
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (track_id)
);

-- История прослушиваний
CREATE TABLE listen_history (
    id INTEGER PRIMARY KEY,
    track_id INTEGER REFERENCES tracks(id) ON DELETE CASCADE,
    played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    target TEXT,  -- "cube" | "client"
    completed BOOLEAN  # Прослушан до конца (>90%)
);

-- Индексы для производительности
CREATE INDEX idx_tracks_artist ON tracks(artist_id);
CREATE INDEX idx_tracks_album ON tracks(album_id);
CREATE INDEX idx_tracks_genre ON tracks(genre);
CREATE INDEX idx_tracks_year ON tracks(year);
CREATE INDEX idx_listen_history_track ON listen_history(track_id);
CREATE INDEX idx_listen_history_played ON listen_history(played_at);
```

---

## 6. Система рекомендаций

### 6.1. Архитектура

```
┌──────────────────────────────────────────────────────────┐
│               Recommendation Engine                      │
│                                                          │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────┐  │
│  │  Feature     │    │  Similarity  │    │  Strategy │  │
│  │  Normalizer  │───▶│  Matrix      │───▶│  Router   │  │
│  └──────────────┘    └──────────────┘    └───────────┘  │
│         │                   │                   │        │
│         ▼                   ▼                   ▼        │
│  ┌────────────────────────────────────────────────────┐ │
│  │          Strategy Implementations                  │ │
│  │  • Similar Tracks  • Playlist-based                │ │
│  │  • Genre Mix       • Discovery                     │ │
│  │  • Mood-based      • History-aware                 │ │
│  └────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────┘
```

### 6.2. Стратегии рекомендаций

#### A. Similar Tracks (похожие треки)
**Вход:** `track_id`
**Алгоритм:**
1. Загрузить вектор признаков запрошенного трека
2. Вычислить cosine similarity со всеми остальными треками
3. Вернуть top-20

#### B. Playlist-based (на основе плейлиста)
**Вход:** `playlist_id` или список `track_ids`
**Алгоритм:**
1. Усреднить векторы признаков всех треков
2. Нормализовать результирующий вектор
3. Найти top-20 ближайших треков (исключая уже в плейлисте)

#### C. Genre Mix (жанровый микс)
**Вход:** `genre` + опционально `track_id`
**Алгоритм:**
1. Фильтровать треки по жанру
2. Если указан `track_id` — ранжировать по similarity внутри жанра
3. Иначе — случайная выборка с весом по популярности

#### D. Discovery (открытия)
**Вход:** `limit`
**Алгоритм:**
1. Получить историю прослушиваний за последние 30 дней
2. Вычислить "профиль вкуса" (усреднённый вектор)
3. Найти треки с **умеренной** схожестью (0.4–0.6) — не слишком похожие, но и не чуждые
4. Исключить уже прослушанные
5. Вернуть top-N

#### E. Mood-based (по настроению)
**Вход:** `mood` (energy, valence)
**Алгоритм:**
1. Маппинг настроения на аудио-признаки:
   - **Энергичное:** высокий BPM, высокая energy, высокий spectral centroid
   - **Спокойное:** низкий BPM, низкая energy, низкий ZCR
   - **Грустное:** минорный ключ, низкая energy, низкий tempo
   - **Радостное:** мажорный ключ, высокий tempo, высокая energy
2. Фильтрация и ранжирование по соответствию

### 6.3. Нормализация признаков

Перед вычислением similarity все признаки нормализуются:

```python
import numpy as np

def normalize_features(features: dict) -> np.ndarray:
    """Приведение всех признаков к диапазону [0, 1]"""
    vector = np.zeros(19, dtype=np.float32)
    
    # BPM: 60-200 → [0, 1]
    vector[0] = np.clip((features['tempo_bpm'] - 60) / 140, 0, 1)
    
    # Key: 0-23 (хроматическая шкала)
    vector[1] = features['key_code'] / 23.0
    
    # Energy: RMS, типично 0.01-0.5
    vector[2] = np.clip(features['energy'] / 0.5, 0, 1)
    
    # Spectral centroid: 0-8000 Hz
    vector[3] = np.clip(features['spectral_centroid'] / 8000, 0, 1)
    
    # ZCR: 0-0.5
    vector[4] = np.clip(features['zero_crossing_rate'] / 0.5, 0, 1)
    
    # MFCC: 13 коэффициентов, каждый нормализуется отдельно
    for i, val in enumerate(features['mfcc_vector']):
        vector[5 + i] = np.tanh(val / 200)  # tanh для сжатия выбросов
    
    # Spectral rolloff: 0-20000 Hz
    vector[18] = np.clip(features['spectral_rolloff'] / 20000, 0, 1)
    
    return vector
```

### 6.4. Распределённые вычисления на ARM64

**Проблема:** при библиотеке 10 000 треков, вычисление матрицы similarity требует 10000 × 10000 × 19 операций ≈ 2 млрд FLOP.

**Решение:**
1. **Инкрементальный анализ:** новые треки анализируются сразу, старые — по расписанию
2. **Кэширование:** предрассчитанные top-50 для каждого трека
3. **Ночной recompute:** полная матрица пересчитывается раз в неделю
4. **Approximate NN:** для очень больших библиотек (>50k треков) можно добавить FAISS, но на 10k треков достаточно numpy

**Время пересчёта кэша для 10k треков:** ~20 минут на ARM64 (запускается ночью)

---

## 7. Аудио-тракт и режимы вывода

### 7.1. Режимы вывода

| Режим | Когда используется | Цепочка | Качество |
|-------|-------------------|---------|----------|
| **Client Streaming** | Пользователь слушает в браузере/телефоне | FastAPI → HTTP → Браузер → Динамики клиента | Исходный файл (браузер декодирует) |
| **Cube Local** | Пользователь слушает через колонки куба | FastAPI → MPV → PipeWire → USB Audio 5.1 | Bit-perfect |
| **Bluetooth A2DP** | Телефон стримит на куб как на колонку | Телефон → BlueZ → PipeWire → USB Audio 5.1 | SBC/aptX (ограничено BT) |

### 7.2. Переключение режимов

**API:**
```python
POST /api/music/play
{
    "track_id": 42,
    "target": "cube" | "client"
}
```

**Логика:**
- `target: "client"` → возвращает URL для стриминга, Dashboard проигрывает через `<audio>`
- `target: "cube"` → запускает MPV на кубе, Dashboard переходит в режим remote control

### 7.3. Hi-Fi параметры (локальный вывод)

**MPV конфигурация:**
```ini
# ~/.config/mpv/mpv.conf
audio-device=alsa/pipewire
gapless=yes
audio-samplerate=no       # Не ресемплировать
audio-format=no           # Не менять формат
audio-channels=no         # Не менять каналы
replaygain=track          # Нормализация громкости (опционально)
volume=100                # Полная громкость, регулируется через PipeWire
```

**PipeWire конфигурация:**
```ini
# ~/.config/pipewire/pipewire.conf.d/hi-fi.conf
context.properties = {
    default.clock.allowed-rates = [ 44100 48000 88200 96000 192000 ]
    default.clock.rate = 48000
    resample.quality = 11   # sinc-best
}
```

### 7.4. Ducking (приглушение музыки при TTS)

Когда AI-ассистент говорит, музыка должна приглушаться:

**Реализация через PipeWire:**
```python
import subprocess

def set_ducking(enabled: bool):
    """Приглушить музыку на 70% когда говорит TTS"""
    # Найти ID музыкального потока в PipeWire
    # wpctl status | grep mpv
    stream_id = get_mpv_stream_id()
    
    if enabled:
        subprocess.run(["wpctl", "set-volume", stream_id, "30%"])
    else:
        subprocess.run(["wpctl", "set-volume", stream_id, "100%"])
```

**Интеграция:**
- ai-core вызывает `POST /api/music/duck {"enabled": true}` перед TTS
- ai-core вызывает `POST /api/music/duck {"enabled": false}` после TTS

### 7.5. Громкость

**Управление громкостью куба:**
```python
@router.post("/api/music/volume")
async def set_volume(level: int):  # 0-100
    # Найти ID MPV потока
    stream_id = get_mpv_stream_id()
    subprocess.run(["wpctl", "set-volume", stream_id, f"{level}%"])
    player_state.volume = level
    return {"status": "ok", "volume": level}
```

---

## 8. API модуля

### 8.1. Библиотека

#### `GET /api/music/library/stats`
```json
{
    "total_tracks": 5420,
    "total_artists": 342,
    "total_albums": 489,
    "total_duration_seconds": 1234567,
    "total_size_bytes": 45678901234,
    "last_scan_at": "2026-11-13T03:00:00Z",
    "analysis_progress": 1.0
}
```

#### `POST /api/music/library/scan`
Запустить полное сканирование библиотеки.

#### `POST /api/music/library/analyze`
Запустить анализ аудио-признаков для всех треков без признаков.

#### `GET /api/music/library/analysis-status`
```json
{
    "is_running": true,
    "total_tracks": 5420,
    "analyzed_tracks": 3200,
    "progress": 0.59,
    "current_track": "Pink Floyd - Comfortably Numb.flac",
    "eta_seconds": 6600
}
```

### 8.2. Треки

#### `GET /api/music/tracks`
Список треков с пагинацией и фильтрами.

**Query параметры:**
- `skip`, `limit` (пагинация)
- `artist_id`, `album_id`, `genre`, `year` (фильтры)
- `search` (поиск по title/artist/album)
- `sort` (title, artist, album, year, duration, added_at, play_count)
- `order` (asc, desc)

**Response:**
```json
{
    "items": [
        {
            "id": 42,
            "title": "Comfortably Numb",
            "artist": {"id": 15, "name": "Pink Floyd"},
            "album": {"id": 23, "title": "The Wall"},
            "duration_seconds": 382,
            "track_number": 6,
            "year": 1979,
            "genre": "Progressive Rock",
            "has_cover": true,
            "play_count": 15,
            "rating": 5
        }
    ],
    "total": 5420,
    "skip": 0,
    "limit": 50
}
```

#### `GET /api/music/tracks/{id}`
Детальная информация о треке.

#### `PUT /api/music/tracks/{id}`
Обновить метаданные (title, artist, album, genre, rating).

#### `DELETE /api/music/tracks/{id}`
Удалить трек из библиотеки (файл остаётся).

#### `GET /api/music/tracks/{id}/stream`
Bit-perfect стриминг файла.

#### `GET /api/music/tracks/{id}/cover`
Обложка альбома (из embedded cover или fallback).

### 8.3. Артисты и альбомы

#### `GET /api/music/artists`
#### `GET /api/music/artists/{id}`
#### `GET /api/music/artists/{id}/tracks`
#### `GET /api/music/albums`
#### `GET /api/music/albums/{id}`
#### `GET /api/music/albums/{id}/tracks`

### 8.4. Плейлисты

#### `GET /api/music/playlists`
#### `POST /api/music/playlists`
Создать плейлист.

#### `GET /api/music/playlists/{id}`
#### `PUT /api/music/playlists/{id}`
#### `DELETE /api/music/playlists/{id}`
#### `POST /api/music/playlists/{id}/tracks`
Добавить треки в плейлист.

#### `DELETE /api/music/playlists/{id}/tracks/{track_id}`
#### `POST /api/music/playlists/smart`
Создать умный плейлист (автообновление по правилам).

### 8.5. Рекомендации

#### `GET /api/music/recommendations/similar/{track_id}`
Top-20 похожих треков.

#### `GET /api/music/recommendations/playlist/{playlist_id}`
Рекомендации на основе плейлиста.

#### `GET /api/music/recommendations/discovery`
Новые открытия (умеренно непохожие на прослушанное).

#### `GET /api/music/recommendations/mood`
**Query:** `mood=energetic|calm|sad|happy`

#### `GET /api/music/recommendations/mix`
Персональный микс на основе истории прослушиваний.

### 8.6. Плеер

#### `POST /api/music/play`
```json
{
    "track_id": 42,
    "target": "cube" | "client",
    "queue_after": [43, 44, 45]  // опционально
}
```

#### `POST /api/music/pause`
#### `POST /api/music/resume`
#### `POST /api/music/stop`
#### `POST /api/music/next`
#### `POST /api/music/prev`
#### `POST /api/music/seek`
```json
{"position_seconds": 120.5}
```

#### `POST /api/music/volume`
```json
{"level": 75}
```

#### `POST /api/music/duck`
```json
{"enabled": true}
```

#### `POST /api/music/shuffle`
```json
{"enabled": true}
```

#### `POST /api/music/repeat`
```json
{"mode": "none" | "one" | "all"}
```

#### `GET /api/music/player/state`
Текущее состояние плеера.

#### `WebSocket /ws/player`
Real-time обновления состояния плеера.

### 8.7. История

#### `GET /api/music/history`
История прослушиваний с пагинацией.

#### `GET /api/music/history/stats`
Статистика: топ артистов, жанров, время прослушивания.

---

## 9. Интеграции

### 9.1. Dashboard
- Глобальный плеер (Alpine.js) с persistent-состоянием
- WebSocket для real-time обновлений
- Страница библиотеки с фильтрами и поиском
- Страница рекомендаций
- Страница плейлистов

### 9.2. AI-ассистент (Function Calling)
- `play_music(query)` — поиск и воспроизведение
- `pause_music()` — пауза
- `next_track()` — следующий трек
- `get_recommendations()` — получить рекомендации
- `set_volume(level)` — громкость

### 9.3. LED-матрица
- Эффект `visualizer` — FFT-анализ аудио в реальном времени → бары на матрице
- Реализация: music-core стримит PCM-данные в led-core через WebSocket, led-core делает FFT и рисует

### 9.4. PipeWire
- Локальный вывод через MPV
- Управление громкостью через `wpctl`
- Ducking при TTS

### 9.5. BlueZ
- A2DP Sink работает независимо от music-core
- При подключении Bluetooth — автоматическая пауза локального плеера (опционально)

---

## 10. Требования к ресурсам

### RAM (пиковое потребление)
| Компонент | RAM |
|-----------|-----|
| FastAPI + обработчики | ~150 МБ |
| SQLite (кэш) | ~50 МБ |
| Recommendation Engine (векторы 10k треков) | ~10 МБ |
| Анализ аудио (librosa, пиковое) | ~150 МБ |
| **ИТОГО (без анализа)** | **~210 МБ** |
| **ИТОГО (во время анализа)** | **~360 МБ** |

### CPU
- Idle: ~1%
- Стриминг: ~2% (только I/O)
- Сканирование метаданных: ~15% одного ядра
- Анализ аудио-признаков: ~80% одного ядра
- FFT для визуализатора: ~5% одного ядра

### Диск
- Библиотека музыки: зависит от пользователя (до 500 ГБ)
- База данных: ~50 МБ на 10k треков
- Кэш обложек: ~100 МБ на 10k треков
- Логи: ~5 МБ/день

### Сеть
- Стриминг FLAC (16/44): ~1.5 Мбит/с
- Стриминг FLAC (24/192): ~9 Мбит/с
- Стриминг MP3 320: ~0.3 Мбит/с
- WebSocket (плеер): ~1 Кбит/с

---

## 11. Конфигурация

### `config.yaml`
```yaml
service:
  name: "music-core"
  port: 8001
  log_level: "INFO"

library:
  paths:
    - "/mnt/ssd/data/music_library"
  supported_formats: ["flac", "wav", "mp3", "m4a", "ogg", "aiff"]
  ignore_patterns: ["*.tmp", ".*", "Thumbs.db"]
  full_rescan_cron: "0 3 * * *"

analysis:
  enabled: true
  sample_duration_sec: 60       # Анализировать только первые 60 сек
  sample_rate: 22050            # Downsample для анализа
  nightly_recompute: true
  recompute_cron: "0 2 * * 0"   # Каждое воскресенье в 02:00

recommendations:
  cache_size: 50                # Top-N сохраняемых рекомендаций
  strategies:
    similar: true
    playlist_based: true
    genre_mix: true
    discovery: true
    mood_based: true

player:
  default_target: "client"
  mpv_binary: "/usr/bin/mpv"
  mpv_audio_device: "pulse"
  mpv_ipc_socket: "/tmp/mpv-socket"
  ducking_level: 0.3            # 30% громкости при TTS

streaming:
  enable_range_requests: true
  cache_control_max_age: 31536000
  enable_etag: true

database:
  path: "/mnt/ssd/db/music.db"
  wal_mode: true

integrations:
  ai_core: "http://ai-core:8002"
  led_core: "http://led-core:8005"
```

---

## 12. Логирование и отладка

### Структура логов
```
[2026-11-13 14:32:01] [INFO] [scanner] Library scan started
[2026-11-13 14:32:05] [INFO] [scanner] Found 5420 tracks, 342 artists, 489 albums
[2026-11-13 14:32:06] [INFO] [analysis] Starting audio analysis for 2220 new tracks
[2026-11-13 14:32:10] [INFO] [analysis] Analyzed: Pink Floyd - Comfortably Numb (BPM=67, Key=Bm)
[2026-11-13 14:35:00] [INFO] [player] Play requested: track_id=42, target=cube
[2026-11-13 14:35:00] [INFO] [mpv] Launched MPV subprocess, pid=12345
[2026-11-13 14:35:01] [INFO] [player] Now playing: Comfortably Numb (6:22)
[2026-11-13 14:41:23] [INFO] [player] Track completed, advancing to next
[2026-11-13 14:41:23] [INFO] [history] Recorded listen: track_id=42, duration=382s
```

### Отладочные endpoints
- `GET /api/debug/library/missing-tags` — треки без метаданных
- `GET /api/debug/library/duplicates` — возможные дубликаты
- `GET /api/debug/analysis/queue` — очередь на анализ
- `GET /api/debug/recommendations/matrix/{track_id}` — топ-10 похожих с distances
- `GET /api/debug/player/mpv-log` — логи MPV subprocess

---

## 13. Критерии приёмки

### Функциональные
- [ ] Сканирование библиотеки 10k треков за < 2 минуты
- [ ] Анализ аудио-признаков 10k треков за < 15 часов (фоновый режим)
- [ ] Стриминг FLAC 24/192 без буферизации на локальной сети
- [ ] Bit-perfect воспроизведение через MPV (проверка `mpv --msg-level=ao/alsa=v`)
- [ ] Рекомендации возвращаются за < 100 мс (из кэша)
- [ ] WebSocket плеера работает стабильно при 5+ подключённых клиентах
- [ ] Ducking работает синхронно с TTS (задержка < 200 мс)
- [ ] Все форматы (FLAC, WAV, MP3, AAC, OGG) воспроизводятся корректно

### Нефункциональные
- [ ] Пиковое потребление RAM < 400 МБ
- [ ] CPU в idle < 2%
- [ ] Docker-образ < 500 МБ
- [ ] Время холодного старта < 10 секунд
- [ ] База данных не блокируется при записи (WAL mode)

### Пользовательские
- [ ] Библиотека автоматически обнаруживает новые файлы в течение 30 секунд
- [ ] Рекомендации действительно похожи по звучанию (субъективная оценка)
- [ ] Переключение между треками gapless (без пауз)
- [ ] Громкость регулируется плавно, без щелчков
- [ ] Плеер в Dashboard не прерывается при навигации между страницами

---

## 14. План реализации

### Этап 1: Базовая библиотека (4 дня)
1. Модель данных + SQLite
2. Scanner с watchdog
3. Metadata extractor (mutagen)
4. API для треков, артистов, альбомов
5. Тесты на библиотеке 100 треков

### Этап 2: Стриминг (2 дня)
1. FileResponse с bit-perfect отдачей
2. Range requests
3. Cover extraction
4. MIME-типы и кэширование
5. Тесты на разных форматах

### Этап 3: Локальный плеер (3 дня)
1. MPV интеграция через subprocess
2. IPC для управления
3. Player State Manager
4. WebSocket для real-time
5. Ducking интеграция

### Этап 4: Анализ аудио (4 дня)
1. Audio Feature Extractor (librosa)
2. Нормализация признаков
3. Фоновая очередь анализа
4. Прогресс-бар в API
5. Оптимизация под ARM64

### Этап 5: Рекомендации (3 дня)
1. Cosine similarity
2. Стратегии (similar, playlist, genre, discovery, mood)
3. Кэширование
4. Ночной recompute
5. Тесты качества рекомендаций

### Этап 6: Плейлисты и история (2 дня)
1. CRUD плейлистов
2. Умные плейлисты
3. История прослушиваний
4. Статистика

### Этап 7: Интеграции (3 дня)
1. Dashboard UI (глобальный плеер, библиотека)
2. AI-ассистент (Function Calling)
3. LED-матрица (визуализатор)
4. Тесты end-to-end

### Этап 8: Оптимизация и полировка (3 дня)
1. Профилирование RAM/CPU
2. Индексы SQLite
3. Логирование и метрики
4. Документация

**Итого:** ~24 рабочих дня

---

## 📚 Связанные документы

- `SPEC_DASHBOARD.md` — интеграция плеера в Dashboard
- `SPEC_AI.md` — Function Calling для музыки
- `SPEC_LED.md` — визуализатор аудио
- `SPEC_AUDIO.md` — PipeWire и Hi-Fi тракт
- `ARCHITECTURE.md` — общая архитектура системы
