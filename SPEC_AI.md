# 🧠 SPEC_AI.md — Техническое задание на AI-ассистент (ai-core)

## 📋 Содержание
1. [Обзор модуля](#1-обзор-модуля)
2. [Цели и ограничения](#2-цели-и-ограничения)
3. [Архитектура](#3-архитектура)
4. [Компоненты системы](#4-компоненты-системы)
5. [Жизненный цикл обработки запроса](#5-жизненный-цикл-обработки-запроса)
6. [API модуля](#6-api-модуля)
7. [Function Calling](#7-function-calling)
8. [Интеграции](#8-интеграции)
9. [Требования к ресурсам](#9-требования-к-ресурсам)
10. [Конфигурация](#10-конфигурация)
11. [Логирование и отладка](#11-логирование-и-отладка)
12. [Критерии приёмки](#12-критерии-приёмки)
13. [План реализации](#13-план-реализации)

---

## 1. Обзор модуля

**ai-core** — локальный голосовой ИИ-ассистент, работающий полностью автономно на Banana Pi M4 Zero. Модуль обеспечивает:

- Активное прослушивание окружения с детекцией wake-word
- Распознавание русской и английской речи (STT)
- Генерацию ответов через локальную LLM
- Синтез русской речи (TTS)
- Управление другими сервисами через Function Calling
- Стриминг текстовых ответов в Dashboard через SSE
- Визуальную индикацию состояний через LED-матрицу

**Ключевой принцип:** ни один байт голосовых данных не покидает локальную сеть. Все модели работают локально.

---

## 2. Цели и ограничения

### Цели
1. Обеспечить hands-free взаимодействие с системой через голос
2. Предоставить текстовый чат-интерфейс в Dashboard
3. Делегировать рутинные задачи другим сервисам (календарь, музыка, IoT, LED)
4. Работать в условиях ограниченных ресурсов (4 ГБ RAM, ARM64 CPU)

### Ограничения платформы
| Параметр | Значение | Следствие |
|----------|----------|-----------|
| RAM | 4 ГБ | Максимальный размер модели — 3B параметров (Q4) |
| CPU | ARM64 4-core | Инференс должен быть оптимизирован |
| Хранилище | SSD 1 ТБ | Модели хранятся на SSD, быстрый доступ |
| Аудио I/O | USB 5.1 + микрофон | Требуется работа с ALSA/PipeWire |

### Ограничения модели
- Контекстное окно: 4096 токенов (Qwen2.5-1.5B)
- Скорость генерации: ~10–15 токенов/сек на ARM64
- Отсутствие нативного Function Calling → реализуется через промпт-инжиниринг + парсинг JSON

---

## 3. Архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                     ai-core (Docker)                         │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │ Wake Word    │───▶│  Audio       │───▶│  STT         │  │
│  │ Detector     │    │  Recorder    │    │  (Vosk)      │  │
│  └──────────────┘    └──────────────┘    └──────┬───────┘  │
│                                                 │          │
│                                                 ▼          │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  TTS         │◀───│  LLM         │◀───│  Intent      │  │
│  │  (Silero)    │    │  (Ollama)    │    │  Parser      │  │
│  └──────┬───────┘    └──────────────┘    └──────────────┘  │
│         │                                                   │
│         ▼                                                   │
│  ┌──────────────┐    ┌──────────────┐                       │
│  │  Audio       │    │  Function    │                       │
│  │  Player      │    │  Executor    │──────▶ Другие сервисы │
│  └──────────────┘    └──────────────┘                       │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              FastAPI + SSE + WebSocket               │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### Потоки данных

**Голосовой ввод (локальный):**
```
Микрофон → Wake Word → Запись фразы → STT → Intent Parser → LLM → Function Executor / TTS → Динамики
```

**Текстовый ввод (Dashboard):**
```
Dashboard → SSE подключение → Отправка сообщения → LLM → SSE стриминг токенов → Function Executor (опционально) → TTS (опционально)
```

---

## 4. Компоненты системы

### 4.1. Wake Word Detector
**Задача:** постоянно слушать микрофон и активировать систему при обнаружении ключевого слова.

**Технология:** OpenWakeWord (модель `hey_jarvis` или кастомная на русском)

**Требования:**
- Потребление CPU в режиме ожидания: < 3%
- Задержка детекции: < 500 мс
- Ложные срабатывания: < 1 раза в час
- Возможность отключения через API

**Конфигурация:**
```yaml
wake_word:
  enabled: true
  model: "hey_jarvis_v0.1"
  threshold: 0.5
  microphone_device: "hw:1,0"  # USB микрофон
  silence_timeout_sec: 2.0
```

### 4.2. Audio Recorder
**Задача:** записывать фразу пользователя после активации wake-word.

**Технология:** `sounddevice` + `numpy` (через ALSA/PipeWire)

**Требования:**
- Формат: 16-bit PCM, 16 kHz, mono
- VAD (Voice Activity Detection): автоматическое окончание записи по тишине
- Длительность записи: 1–15 секунд
- Нормализация громкости

### 4.3. STT (Speech-to-Text)
**Задача:** транскрибировать аудио в текст.

**Технология:** **Vosk** (основной) или **faster-whisper** (альтернатива)

**Обоснование выбора Vosk:**
- Потребление RAM: ~50 МБ (модель `vosk-model-small-ru-0.22`)
- Скорость: real-time на ARM64
- Поддержка русского и английского
- Оффлайн-работа

**Конфигурация:**
```yaml
stt:
  engine: "vosk"
  model_path: "/models/vosk-model-small-ru-0.22"
  sample_rate: 16000
  language: "ru"
  alternative_languages: ["en"]
```

### 4.4. LLM (Large Language Model)
**Задача:** генерация ответов и извлечение намерений.

**Технология:** Ollama + модель **Qwen2.5-1.5B-Instruct** (Q4_K_M)

**Обоснование выбора:**
- Размер: ~1 ГБ на диске, ~1.2 ГБ в RAM
- Скорость: 10–15 токенов/сек на ARM64
- Качество: достаточное для диалогов и извлечения JSON
- Поддержка Function Calling через structured output

**Конфигурация Ollama:**
```yaml
llm:
  provider: "ollama"
  base_url: "http://localhost:11434"
  model: "qwen2.5:1.5b-instruct-q4_K_M"
  temperature: 0.7
  max_tokens: 512
  context_window: 4096
  timeout_sec: 30
```

**Запуск Ollama:**
- Ollama работает **отдельным контейнером** или **системным сервисом** (не внутри ai-core)
- ai-core обращается к нему через HTTP API

### 4.5. Intent Parser
**Задача:** определить, требует ли запрос вызова функции, и извлечь параметры.

**Технология:** Промпт-инжиниринг + JSON-парсинг

**Стратегия:**
1. Системный промпт описывает доступные функции в формате JSON Schema
2. LLM возвращает либо обычный текст, либо JSON с вызовом функции
3. Парсер определяет тип ответа и маршрутизирует его

**Пример системного промпта:**
```
Ты — голосовой ассистент Open Executive. Отвечай кратко на русском языке.
Если пользователь просит выполнить действие, верни JSON в формате:
{"function": "имя_функции", "arguments": {...}}

Доступные функции:
- set_calendar_event(title, start_time, duration_minutes)
- play_music(query)
- control_device(device_name, action, params)
- set_led_effect(effect, brightness, color)
- set_timer(seconds)
- set_alarm(time, label)

Если функция не нужна, верни обычный текст.
```

### 4.6. Function Executor
**Задача:** выполнить вызов функции через API соответствующего сервиса.

**Реализация:**
- Таблица функций → HTTP endpoints других сервисов
- Обработка ошибок и таймаутов
- Возврат результата в LLM для формирования финального ответа

### 4.7. TTS (Text-to-Speech)
**Задача:** озвучить текстовый ответ.

**Технология:** **Silero TTS** (модель `ru_v3`)

**Обоснование:**
- Нативный русский язык высокого качества
- Размер модели: ~60 МБ
- Скорость генерации: real-time на ARM64
- Возможность выбора голоса и скорости

**Конфигурация:**
```yaml
tts:
  engine: "silero"
  model: "ru_v3"
  speaker: "xenia"  # или "baya", "kseniya"
  sample_rate: 48000
  speed: 1.0
  device: "pulse"  # вывод через PipeWire
```

### 4.8. Audio Player
**Задача:** воспроизвести сгенерированную речь на USB-аудиокарте.

**Технология:** `sounddevice` или `mpv` через PipeWire

**Требования:**
- Gapless playback не требуется (для речи)
- Приоритет над музыкальным плеером (ducking)
- Возможность отмены воспроизведения

---

## 5. Жизненный цикл обработки запроса

### Сценарий 1: Голосовой запрос с функцией

```
1. Пользователь: "Ярик, поставь встречу с командой завтра в 15:00"
2. Wake Word Detector: обнаружен "Ярик" → активация
3. LED-матрица: эффект "listening" (пульсирующий голубой)
4. Audio Recorder: записывает фразу, VAD определяет конец
5. LED-матрица: эффект "thinking" (бегущие точки)
6. STT: транскрибация → "поставь встречу с командой завтра в 15:00"
7. Intent Parser: LLM возвращает JSON:
   {"function": "set_calendar_event", "arguments": {
     "title": "Встреча с командой",
     "start_time": "2026-11-14T15:00:00",
     "duration_minutes": 60
   }}
8. Function Executor: POST /api/calendar/events → 201 Created
9. LLM: формирует ответ "Встреча с командой добавлена на завтра в 15:00"
10. TTS: синтез речи → WAV
11. Audio Player: воспроизведение через PipeWire
12. LED-матрица: эффект "speaking" → затем "idle"
```

### Сценарий 2: Текстовый запрос из Dashboard

```
1. Пользователь вводит текст в чат Dashboard
2. FastAPI: SSE подключение устанавливается
3. Intent Parser: LLM стримит токены через SSE
4. Если обнаружен JSON с функцией → Function Executor выполняет
5. Финальный ответ стримится в UI
6. Опционально: TTS + воспроизведение на кубе
```

### Сценарий 3: Обычный диалог (без функции)

```
1. Wake Word → запись → STT
2. "Какая сегодня погода?"
3. LLM: "Сегодня 13 ноября 2026 года, пятница. Я не имею доступа к данным о погоде, так как работаю полностью локально."
4. TTS → воспроизведение
```

---

## 6. API модуля

### 6.1. Текстовый чат

#### `POST /api/chat`
Отправить сообщение и получить стриминг ответа.

**Request:**
```json
{
  "message": "Поставь встречу завтра в 15:00",
  "session_id": "uuid-optional",
  "enable_tts": false
}
```

**Response:** SSE stream
```
data: {"type": "token", "content": "Встреча"}
data: {"type": "token", "content": " добавлена"}
data: {"type": "function_call", "name": "set_calendar_event", "arguments": {...}}
data: {"type": "function_result", "status": "success", "data": {...}}
data: {"type": "token", "content": " на завтра в 15:00"}
data: {"type": "done"}
```

### 6.2. Голосовой ввод

#### `POST /api/voice/process`
Отправить записанное аудио на обработку.

**Request:** `multipart/form-data` с полем `audio` (WAV 16kHz)

**Response:**
```json
{
  "transcript": "поставь встречу завтра в 15:00",
  "response_text": "Встреча добавлена на завтра в 15:00",
  "audio_response_url": "/api/voice/audio/uuid.wav",
  "function_called": "set_calendar_event",
  "function_result": {"status": "success"}
}
```

### 6.3. Управление состоянием

#### `GET /api/status`
```json
{
  "wake_word_enabled": true,
  "microphone_active": true,
  "current_state": "idle",  // idle | listening | thinking | speaking
  "ollama_available": true,
  "loaded_model": "qwen2.5:1.5b-instruct-q4_K_M",
  "session_count": 3
}
```

#### `POST /api/wake_word/toggle`
```json
{"enabled": true}
```

#### `POST /api/session/clear`
Очистить контекст текущей сессии.

### 6.4. Конфигурация

#### `GET /api/config`
#### `PUT /api/config`
Параметры: модель LLM, голос TTS, порог wake-word, язык STT.

---

## 7. Function Calling

### 7.1. Реестр функций

| Функция | Сервис | Endpoint | Описание |
|---------|--------|----------|----------|
| `set_calendar_event` | calendar-core | `POST /api/events` | Создать событие |
| `get_calendar_events` | calendar-core | `GET /api/events` | Получить события |
| `play_music` | music-core | `POST /api/music/play` | Воспроизвести трек/плейлист |
| `pause_music` | music-core | `POST /api/music/pause` | Пауза |
| `next_track` | music-core | `POST /api/music/next` | Следующий трек |
| `get_recommendations` | music-core | `GET /api/music/recommendations` | Рекомендации |
| `control_device` | iot-core | `POST /api/devices/{id}/state` | Управление устройством |
| `get_device_status` | iot-core | `GET /api/devices` | Статус устройств |
| `set_led_effect` | led-core | `POST /api/led/set` | Эффект подсветки |
| `set_timer` | dashboard | `POST /api/timer/start` | Таймер |
| `set_alarm` | dashboard | `POST /api/alarm/create` | Будильник |
| `get_time` | dashboard | `GET /api/time` | Текущее время |
| `get_system_status` | dashboard | `GET /api/system/status` | Статус системы |

### 7.2. Механизм вызова

```python
FUNCTION_REGISTRY = {
    "set_calendar_event": {
        "service": "calendar-core",
        "method": "POST",
        "path": "/api/events",
        "schema": {
            "title": {"type": "string", "required": True},
            "start_time": {"type": "datetime", "required": True},
            "duration_minutes": {"type": "integer", "default": 60}
        }
    },
    # ...
}

async def execute_function(name: str, arguments: dict) -> dict:
    func = FUNCTION_REGISTRY[name]
    url = f"http://{func['service']}{func['path']}"
    async with httpx.AsyncClient() as client:
        response = await client.request(func['method'], url, json=arguments)
        return response.json()
```

### 7.3. Обработка ошибок
- Таймаут вызова: 5 секунд
- При ошибке: LLM получает сообщение об ошибке и формирует ответ пользователю
- Логирование всех вызовов в `ai_context.db`

---

## 8. Интеграции

### 8.1. Dashboard
- SSE-стриминг текстовых ответов
- WebSocket для голосового режима (опционально)
- Передача аудио-блобов для обработки
- Получение статуса ассистента в реальном времени

### 8.2. LED-матрица
ai-core отправляет события смены состояния в led-core:
```python
POST http://led-core:8005/api/led/set
{"effect": "thinking", "brightness": 80, "color": "#0088FF"}
```

Состояния:
- `idle` → мягкое дыхание
- `listening` → пульсация
- `thinking` → бегущие огни
- `speaking` → волны
- `error` → красный мигающий

### 8.3. Ollama
- HTTP API на `http://localhost:11434`
- Модель загружается один раз при старте
- Поддержка streaming через `/api/generate` с `stream=true`

### 8.4. PipeWire
- Микрофон: захват через ALSA-совместимый интерфейс
- Динамики: вывод через PipeWire sink
- Ducking: при воспроизведении TTS музыка автоматически приглушается (через PipeWire rules)

---

## 9. Требования к ресурсам

### RAM (пиковое потребление)
| Компонент | RAM |
|-----------|-----|
| Ollama + модель Qwen2.5-1.5B | ~1200 МБ |
| Vosk (модель small-ru) | ~80 МБ |
| Silero TTS | ~150 МБ |
| FastAPI + обработчики | ~200 МБ |
| Wake Word Detector | ~50 МБ |
| **ИТОГО** | **~1680 МБ** |

Остаётся ~2.3 ГБ на остальные сервисы системы.

### CPU
- Idle (wake word only): ~3% одного ядра
- STT (real-time): ~15% одного ядра
- LLM inference: ~80–100% всех ядер (10–15 сек на ответ)
- TTS: ~20% одного ядра

### Диск
- Ollama модели: ~1.5 ГБ
- Vosk модели: ~50 МБ
- Silero модели: ~60 МБ
- Логи и контексты: ~10 МБ/день

---

## 10. Конфигурация

### `config.yaml`
```yaml
service:
  name: "ai-core"
  port: 8002
  log_level: "INFO"

wake_word:
  enabled: true
  model: "hey_jarvis_v0.1"
  threshold: 0.5
  microphone_device: "hw:1,0"

stt:
  engine: "vosk"
  model_path: "/models/vosk-model-small-ru-0.22"
  sample_rate: 16000
  language: "ru"

llm:
  provider: "ollama"
  base_url: "http://ollama:11434"
  model: "qwen2.5:1.5b-instruct-q4_K_M"
  temperature: 0.7
  max_tokens: 512
  timeout_sec: 30

tts:
  engine: "silero"
  model: "ru_v3"
  speaker: "xenia"
  sample_rate: 48000
  device: "pulse"

audio:
  output_device: "alsa_output.usb-audio"
  ducking_enabled: true
  ducking_level: 0.3

services:
  calendar: "http://calendar-core:8003"
  music: "http://music-core:8001"
  iot: "http://iot-core:8004"
  led: "http://led-core:8005"
  dashboard: "http://dashboard:80"
```

---

## 11. Логирование и отладка

### Структура логов
```
[2026-11-13 14:32:01] [INFO] [wake_word] Detected: "hey_jarvis" (confidence=0.87)
[2026-11-13 14:32:02] [INFO] [stt] Recording started
[2026-11-13 14:32:04] [INFO] [stt] Recording ended, duration=2.1s
[2026-11-13 14:32:05] [INFO] [stt] Transcript: "поставь встречу завтра в 15:00"
[2026-11-13 14:32:05] [INFO] [intent] Function call detected: set_calendar_event
[2026-11-13 14:32:06] [INFO] [executor] Calling calendar-core: POST /api/events
[2026-11-13 14:32:06] [INFO] [executor] Result: success, event_id=42
[2026-11-13 14:32:07] [INFO] [tts] Synthesizing response, length=45 chars
[2026-11-13 14:32:08] [INFO] [audio] Playing response on USB audio
```

### Метрики (опционально)
- Количество запросов в час
- Среднее время ответа LLM
- Точность wake-word (по логам)
- Использование RAM/CPU

### Отладочные endpoints
- `GET /api/debug/audio/last` — скачать последнюю запись
- `GET /api/debug/transcript/last` — последняя транскрибация
- `GET /api/debug/llm/prompt` — последний промпт к LLM
- `GET /api/debug/llm/response` — последний ответ LLM

---

## 12. Критерии приёмки

### Функциональные
- [ ] Wake-word активирует систему с задержкой < 500 мс
- [ ] STT распознаёт русскую речь с точностью > 85% (на чистых записях)
- [ ] LLM генерирует ответ за < 10 секунд (первые токены)
- [ ] TTS воспроизводит речь с естественным звучанием
- [ ] Function Calling корректно вызывает все зарегистрированные функции
- [ ] SSE-стриминг работает в Dashboard без разрывов
- [ ] LED-матрица меняет эффекты синхронно с состоянием

### Нефункциональные
- [ ] Пиковое потребление RAM < 1.8 ГБ
- [ ] Система работает стабильно 24/7 без перезапусков
- [ ] Все голосовые данные обрабатываются локально
- [ ] Docker-образ < 3 ГБ (включая модели)
- [ ] Время холодного старта < 30 секунд

### Пользовательские
- [ ] Голосовой ассистент понимает запросы с первого раза в 8/10 случаев
- [ ] Текстовый чат отвечает в течение 3 секунд (первые токены)
- [ ] Интеграция с календарём работает через естественный язык
- [ ] Управление музыкой и IoT работает голосом

---

## 13. План реализации

### Этап 1: Базовый текстовый чат (3 дня)
1. FastAPI + Ollama интеграция
2. SSE-стриминг ответов
3. Промпт-инжиниринг для диалога
4. Интеграция с Dashboard (UI чата)

### Этап 2: Function Calling (3 дня)
1. Реестр функций
2. Парсинг JSON из ответов LLM
3. HTTP-клиент для вызова сервисов
4. Обработка ошибок и таймаутов
5. Тесты на все функции

### Этап 3: STT + Wake Word (4 дня)
1. Vosk интеграция
2. Запись аудио с VAD
3. OpenWakeWord интеграция
4. Тесты на разные микрофоны
5. Оптимизация под ARM64

### Этап 4: TTS + Audio I/O (3 дня)
1. Silero интеграция
2. Вывод через PipeWire
3. Ducking с музыкальным плеером
4. Тесты качества звука

### Этап 5: LED-индикация (2 дня)
1. Интеграция с led-core
2. Машина состояний
3. Тесты синхронизации

### Этап 6: Оптимизация и полировка (3 дня)
1. Профилирование RAM/CPU
2. Кэширование моделей
3. Логирование и метрики
4. Документация

**Итого:** ~18 рабочих дней

---

## 📚 Связанные документы

- `SPEC_DASHBOARD.md` — интеграция чата в Dashboard
- `SPEC_LED.md` — протокол индикации состояний
- `SPEC_CALENDAR.md` — API календаря для Function Calling
- `SPEC_MUSIC.md` — API музыки для Function Calling
- `SPEC_IOT.md` — API IoT для Function Calling
- `SPEC_AUDIO.md` — аудио-подсистема PipeWire

