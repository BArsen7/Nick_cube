# 📅 SPEC_CALENDAR.md — Техническое задание на личный календарь (calendar-core)

## 📋 Содержание
1. [Обзор модуля](#1-обзор-модуля)
2. [Цели и ограничения](#2-цели-и-ограничения)
3. [Архитектура](#3-архитектура)
4. [Компоненты системы](#4-компоненты-системы)
5. [Модель данных](#5-модель-данных)
6. [Обработка естественного языка](#6-обработка-естественного-языка)
7. [Система напоминаний](#7-система-напоминаний)
8. [API модуля](#8-api-модуля)
9. [Интеграции](#9-интеграции)
10. [CalDAV синхронизация](#10-caldav-синхронизация)
11. [Требования к ресурсам](#11-требования-к-ресурсам)
12. [Конфигурация](#12-конфигурация)
13. [Логирование и отладка](#13-логирование-и-отладка)
14. [Критерии приёмки](#14-критерии-приёмки)
15. [План реализации](#15-план-реализации)

---

## 1. Обзор модуля

**calendar-core** — персональный календарь с поддержкой естественного языка, интеграцией с AI-ассистентом и системой умных напоминаний. Модуль обеспечивает:

- Создание, чтение, обновление и удаление событий
- Обработку запросов на естественном языке ("встреча с командой завтра в 15:00")
- Интеграцию с AI-ассистентом через Function Calling
- Гибкую систему напоминаний (push, голос, визуальные)
- Повторяющиеся события (ежедневные, еженедельные, ежемесячные)
- Категории и теги для организации
- Опциональную CalDAV-синхронизацию с внешними клиентами
- Интеграцию с Dashboard (визуальный интерфейс)
- Интеграцию с LED-матрицей и аудио-системой для уведомлений

**Ключевой принцип:** максимальная простота создания событий через голос или текст с естественным языком, при этом сохранение полной мощности традиционного календаря для ручного управления.

---

## 2. Цели и ограничения

### Цели
1. Обеспечить быстрое создание событий голосом или текстом на естественном языке
2. Предоставить удобный визуальный интерфейс в Dashboard
3. Интегрироваться с AI-ассистентом для hands-free управления
4. Поддержать гибкие напоминания с разными каналами уведомлений
5. Обеспечить совместимость с внешними календарями через CalDAV
6. Работать полностью локально (без облачных зависимостей)

### Ограничения платформы
| Параметр | Значение | Следствие |
|----------|----------|-----------|
| RAM | 4 ГБ | NLP-обработка должна быть легкой |
| CPU | ARM64 4-core | Парсинг естественного языка через LLM |
| Диск | SSD 1 ТБ | Хранение неограниченного количества событий |
| Сеть | Локальная | CalDAV только в локальной сети |

### Ограничения функциональности
- Нет поддержки вложений (файлов) к событиям
- Нет поддержки приглашений участников (только персональный календарь)
- Нет интеграции с внешними API (Google Calendar, Outlook) — только CalDAV
- Напоминания работают только когда Dashboard открыт или через AI-ассистент

---

## 3. Архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                 calendar-core (Docker)                       │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  NLP         │    │  Event       │    │  Reminder    │  │
│  │  Parser      │───▶│  Manager     │───▶│  Scheduler   │  │
│  │  (LLM)       │    │  (CRUD)      │    │  (APScheduler│  │
│  └──────────────┘    └──────────────┘    └──────────────┘  │
│         │                    │                    │         │
│         ▼                    ▼                    ▼         │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              SQLite (calendar.db)                    │  │
│  │  events | reminders | categories | tags              │  │
│  └──────────────────────────────────────────────────────┘  │
│         │                                                   │
│         ▼                                                   │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  CalDAV      │    │  WebSocket   │    │  Notification│  │
│  │  Server      │    │  Hub         │    │  Dispatcher  │  │
│  │  (Radicale)  │    │              │    │              │  │
│  └──────────────┘    └──────────────┘    └──────────────┘  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Потоки данных

**Сценарий A: Создание события через AI-ассистент**
```
Пользователь: "Ярик, поставь встречу с командой завтра в 15:00"
→ AI-ассистент (ai-core)
→ Function Calling: POST /api/calendar/events/nlp
   {"text": "встреча с командой завтра в 15:00"}
→ NLP Parser (LLM) → извлечение {title, start_time, duration}
→ Event Manager → сохранение в SQLite
→ Reminder Scheduler → создание напоминания (по умолчанию за 15 мин)
→ Ответ AI-ассистенту: "Встреча с командой добавлена на завтра в 15:00"
→ TTS → воспроизведение
```

**Сценарий B: Создание события через Dashboard**
```
Пользователь открывает Dashboard → вкладка "Календарь"
→ Вводит в поле: "Зубровка в субботу в 10:00 на 2 часа"
→ POST /api/calendar/events/nlp
→ NLP Parser → {title, start_time, duration}
→ UI показывает предпросмотр: "Зубровка, суббота 10:00–12:00"
→ Пользователь нажимает "Подтвердить"
→ POST /api/calendar/events (с подтверждёнными данными)
→ Событие создано, список обновляется через HTMX
```

**Сценарий C: Напоминание**
```
Reminder Scheduler (APScheduler) → срабатывает за 15 мин до события
→ Notification Dispatcher:
   1. WebSocket → Dashboard (показывает уведомление)
   2. LED-матрица → эффект "notification" (вспышка)
   3. Audio → TTS "Через 15 минут встреча с командой"
   4. Опционально: push-уведомление (если реализовано)
```

---

## 4. Компоненты системы

### 4.1. NLP Parser
**Задача:** преобразовать текст на естественном языке в структурированные данные события.

**Технология:** Ollama + Qwen2.5-1.5B (та же модель, что в ai-core)

**Стратегия:**
1. Системный промпт описывает формат JSON для события
2. Пользовательский текст отправляется в LLM
3. LLM возвращает JSON с извлечёнными данными
4. Парсер валидирует и нормализует данные

**Системный промпт:**
```
Ты — парсер календаря. Извлеки из текста данные события в формате JSON.

Формат:
{
  "title": "название события (строка)",
  "start_time": "ISO 8601 datetime (YYYY-MM-DDTHH:MM:SS)",
  "duration_minutes": "длительность в минутах (число, по умолчанию 60)",
  "description": "описание (строка, опционально)",
  "category": "категория (строка, опционально)",
  "tags": ["список тегов"],
  "is_all_day": "true/false (если событие на весь день)",
  "recurrence": {
    "type": "none|daily|weekly|monthly|yearly",
    "interval": "число (каждые N дней/недель/месяцев)",
    "end_date": "дата окончания (опционально)"
  }
}

Если какое-то поле не указано, используй значения по умолчанию или null.
Сегодня: {current_date}. Время: {current_time}.

Примеры:
"Встреча с командой завтра в 15:00" →
{"title": "Встреча с командой", "start_time": "2026-11-14T15:00:00", "duration_minutes": 60}

"Зубровка в субботу в 10:00 на 2 часа" →
{"title": "Зубровка", "start_time": "2026-11-15T10:00:00", "duration_minutes": 120}

"Ежедневная зарядка в 7:00 утра" →
{"title": "Зарядка", "start_time": "2026-11-14T07:00:00", "duration_minutes": 30, 
 "recurrence": {"type": "daily", "interval": 1}}
```

**Обработка относительных дат:**
- "завтра" → текущая дата + 1 день
- "послезавтра" → текущая дата + 2 дня
- "в понедельник" → ближайший понедельник
- "через неделю" → текущая дата + 7 дней
- "в конце месяца" → последний день текущего месяца

**Валидация:**
- Проверка корректности datetime
- Проверка длительности (> 0, < 24 часа для не all-day)
- Проверка категории (если есть предопределённые)
- Нормализация тегов (lowercase, trim)

### 4.2. Event Manager
**Задача:** CRUD операции с событиями.

**Функционал:**
- Создание события (из NLP или прямых данных)
- Чтение событий (с фильтрами по дате, категории, тегам)
- Обновление события
- Удаление события
- Поиск событий (по title, description)
- Получение событий на день/неделю/месяц
- Обработка повторяющихся событий (генерация экземпляров)

**Логика повторяющихся событий:**
- Хранится "родительское" событие с правилами повторения
- При запросе диапазона дат генерируются "экземпляры" (виртуальные события)
- Экземпляры можно редактировать индивидуально (создаётся копия с `recurrence_id`)
- Удаление экземпляра → создание исключения (exception)

### 4.3. Reminder Scheduler
**Задача:** планировать и отправлять напоминания.

**Технология:** APScheduler (AsyncIOScheduler)

**Типы напоминаний:**
| Тип | Когда срабатывает | Канал |
|-----|-------------------|-------|
| **Push** | За N минут до события | WebSocket → Dashboard |
| **Voice** | За N минут до события | TTS через AI-ассистент |
| **Visual** | За N минут до события | LED-матрица (эффект) |
| **Email** | За N минут до события | (опционально, через SMTP) |

**Напоминания по умолчанию:**
- 15 минут до события (push + visual)
- 1 час до события (push)
- 1 день до события (push, для важных событий)

**Пользовательские напоминания:**
- Пользователь может добавить несколько напоминаний с разными интервалами
- Каждое напоминание имеет свой тип (push/voice/visual)

**Хранение:**
- Напоминания хранятся в таблице `reminders`
- При создании события автоматически создаются напоминания по умолчанию
- APScheduler загружает все будущие напоминания при старте
- При изменении события — пересоздание напоминаний

### 4.4. Notification Dispatcher
**Задача:** отправлять уведомления через разные каналы.

**Каналы:**

#### A. WebSocket (Dashboard)
```python
async def send_push_notification(reminder: Reminder):
    event = db.get_event(reminder.event_id)
    message = {
        "type": "reminder",
        "event_id": event.id,
        "title": event.title,
        "start_time": event.start_time.isoformat(),
        "minutes_before": reminder.minutes_before
    }
    await websocket_hub.broadcast(message)
```

#### B. Voice (AI-ассистент)
```python
async def send_voice_notification(reminder: Reminder):
    event = db.get_event(reminder.event_id)
    text = f"Напоминаю: {event.title} через {reminder.minutes_before} минут"
    
    # Вызов TTS через ai-core
    await httpx.post("http://ai-core:8002/api/tts/speak", json={
        "text": text,
        "priority": "high"  # Прервать текущее воспроизведение
    })
```

#### C. Visual (LED-матрица)
```python
async def send_visual_notification(reminder: Reminder):
    # Вспышка матрицы
    await httpx.post("http://led-core:8005/api/led/set", json={
        "effect": "notification",
        "brightness": 100,
        "color": "#FF0000",
        "duration_seconds": 5
    })
```

### 4.5. CalDAV Server (опционально)
**Задача:** предоставить доступ к календарю через стандартный протокол CalDAV.

**Технология:** Radicale (легковесный CalDAV сервер)

**Интеграция:**
- Radicale работает в отдельном контейнере
- Синхронизация с calendar-core через webhook или периодический polling
- Поддержка клиентов: Thunderbird, DAVx⁵ (Android), iOS Calendar

**Ограничения:**
- Только чтение из calendar-core → CalDAV (односторонняя синхронизация)
- Изменения в CalDAV-клиентах не синхронизируются обратно (можно добавить позже)

---

## 5. Модель данных

### Схема SQLite (`calendar.db`)

```sql
-- События
CREATE TABLE events (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    is_all_day BOOLEAN DEFAULT 0,
    location TEXT,
    category_id INTEGER REFERENCES categories(id),
    priority INTEGER DEFAULT 0 CHECK(priority BETWEEN 0 AND 3),  -- 0=none, 1=low, 2=medium, 3=high
    is_recurring BOOLEAN DEFAULT 0,
    recurrence_rule TEXT,  -- JSON с правилами повторения
    recurrence_parent_id INTEGER REFERENCES events(id),  -- Для экземпляров
    recurrence_exception BOOLEAN DEFAULT 0,  -- Это исключение из серии
    status TEXT DEFAULT 'confirmed' CHECK(status IN ('tentative', 'confirmed', 'cancelled')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP,
    caldav_uid TEXT UNIQUE,  -- UID для CalDAV синхронизации
    caldav_etag TEXT  -- ETag для CalDAV
);

-- Категории
CREATE TABLE categories (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    color TEXT,  -- HEX цвет для UI
    icon TEXT,  -- Название иконки
    description TEXT
);

-- Теги
CREATE TABLE tags (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);

-- Связь событие-тег
CREATE TABLE event_tags (
    event_id INTEGER REFERENCES events(id) ON DELETE CASCADE,
    tag_id INTEGER REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (event_id, tag_id)
);

-- Напоминания
CREATE TABLE reminders (
    id INTEGER PRIMARY KEY,
    event_id INTEGER REFERENCES events(id) ON DELETE CASCADE,
    minutes_before INTEGER NOT NULL,  -- За сколько минут до события
    type TEXT NOT NULL CHECK(type IN ('push', 'voice', 'visual', 'email')),
    is_sent BOOLEAN DEFAULT 0,
    scheduled_at TIMESTAMP,  -- Когда должно сработать
    sent_at TIMESTAMP,  -- Когда фактически сработало
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Исключения из повторяющихся событий
CREATE TABLE recurrence_exceptions (
    id INTEGER PRIMARY KEY,
    parent_event_id INTEGER REFERENCES events(id) ON DELETE CASCADE,
    exception_date DATE NOT NULL,  -- Дата, которая исключена
    reason TEXT,
    UNIQUE(parent_event_id, exception_date)
);

-- Индексы для производительности
CREATE INDEX idx_events_start ON events(start_time);
CREATE INDEX idx_events_end ON events(end_time);
CREATE INDEX idx_events_category ON events(category_id);
CREATE INDEX idx_events_recurring ON events(is_recurring);
CREATE INDEX idx_reminders_scheduled ON reminders(scheduled_at) WHERE is_sent = 0;
CREATE INDEX idx_event_tags_event ON event_tags(event_id);
CREATE INDEX idx_event_tags_tag ON event_tags(tag_id);
```

### Примеры данных

**Категории (предопределённые):**
```sql
INSERT INTO categories (name, color, icon) VALUES
('Работа', '#3498db', 'briefcase'),
('Личное', '#e74c3c', 'user'),
('Здоровье', '#2ecc71', 'heart'),
('Учёба', '#9b59b6', 'book'),
('Встречи', '#f39c12', 'users'),
('Спорт', '#1abc9c', 'dumbbell'),
('Дом', '#34495e', 'home');
```

**Повторяющееся событие (еженедельная зарядка):**
```sql
INSERT INTO events (title, start_time, end_time, is_recurring, recurrence_rule)
VALUES (
    'Зарядка',
    '2026-11-14 07:00:00',
    '2026-11-14 07:30:00',
    1,
    '{"type": "weekly", "interval": 1, "days_of_week": [1, 3, 5], "end_date": null}'
);
```

**Напоминания для события:**
```sql
INSERT INTO reminders (event_id, minutes_before, type) VALUES
(42, 15, 'push'),
(42, 15, 'visual'),
(42, 60, 'push'),
(42, 1440, 'push');  -- За день
```

---

## 6. Обработка естественного языка

### 6.1. Архитектура NLP-пайплайна

```
┌──────────────────────────────────────────────────────────┐
│                  NLP Parser Pipeline                     │
│                                                          │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────┐  │
│  │  Pre-        │    │  LLM         │    │  Post-    │  │
│  │  processing  │───▶│  (Ollama)    │───▶│  process  │  │
│  │  (normalize) │    │  extraction  │    │  (validate│  │
│  └──────────────┘    └──────────────┘    └───────────┘  │
│         │                   │                   │        │
│         ▼                   ▼                   ▼        │
│  • Lowercase         • JSON parsing       • Date valid. │
│  • Remove noise      • Field extraction   • Duration    │
│  • Expand abbr.      • Default values     • Normalize   │
└──────────────────────────────────────────────────────────┘
```

### 6.2. Предобработка текста

```python
import re
from datetime import datetime

def preprocess_text(text: str) -> str:
    """Нормализация текста перед отправкой в LLM"""
    # Lowercase
    text = text.lower()
    
    # Удаление лишних пробелов
    text = re.sub(r'\s+', ' ', text).strip()
    
    # Раскрытие аббревиатур
    abbreviations = {
        'встр': 'встреча',
        'собес': 'собеседование',
        'созвон': 'созвон',
        'сегодня': datetime.now().strftime('%Y-%m-%d'),
        'завтра': (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d'),
        'послезавтра': (datetime.now() + timedelta(days=2)).strftime('%Y-%m-%d'),
    }
    
    for abbr, full in abbreviations.items():
        text = text.replace(abbr, full)
    
    return text
```

### 6.3. Извлечение данных через LLM

```python
import os
import httpx
import json

async def extract_event_data(text: str) -> dict:
    """Извлечение данных события из текста через LLM"""
    
    system_prompt = """Ты — парсер календаря. Извлеки из текста данные события в формате JSON.
    
Формат:
{
  "title": "название события (строка)",
  "start_time": "ISO 8601 datetime (YYYY-MM-DDTHH:MM:SS)",
  "duration_minutes": "длительность в минутах (число, по умолчанию 60)",
  "description": "описание (строка, опционально)",
  "category": "категория (строка, опционально)",
  "tags": ["список тегов"],
  "is_all_day": "true/false (если событие на весь день)",
  "recurrence": {
    "type": "none|daily|weekly|monthly|yearly",
    "interval": "число (каждые N дней/недель/месяцев)",
    "end_date": "дата окончания (опционально)"
  }
}

Сегодня: 2026-11-13. Время: 14:30.
"""

    # OLLAMA_URL берётся из окружения: http://ollama:11434
    ollama_url = os.getenv("OLLAMA_URL", "http://ollama:11434")

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{ollama_url}/api/generate",
            json={
                "model": "qwen2.5:1.5b-instruct-q4_K_M",
                "prompt": f"{system_prompt}\n\nТекст: {text}\n\nJSON:",
                "stream": False,
                "format": "json"
            },
            timeout=10.0
        )
        
        result = response.json()
        event_data = json.loads(result['response'])
        
        return event_data
```

### 6.4. Постобработка и валидация

```python
from datetime import datetime, timedelta
from pydantic import BaseModel, ValidationError

class EventData(BaseModel):
    title: str
    start_time: datetime
    duration_minutes: int = 60
    description: Optional[str] = None
    category: Optional[str] = None
    tags: List[str] = []
    is_all_day: bool = False
    recurrence: Optional[dict] = None

def validate_and_normalize(event_data: dict) -> EventData:
    """Валидация и нормализация данных события"""
    
    # Парсинг datetime
    if isinstance(event_data['start_time'], str):
        event_data['start_time'] = datetime.fromisoformat(event_data['start_time'])
    
    # Вычисление end_time
    end_time = event_data['start_time'] + timedelta(minutes=event_data['duration_minutes'])
    event_data['end_time'] = end_time
    
    # Валидация через Pydantic
    try:
        validated = EventData(**event_data)
        return validated
    except ValidationError as e:
        raise ValueError(f"Invalid event data: {e}")
```

### 6.5. Примеры обработки

**Вход:** "встреча с командой завтра в 15:00"
**Выход:**
```json
{
  "title": "Встреча с командой",
  "start_time": "2026-11-14T15:00:00",
  "duration_minutes": 60,
  "category": "Встречи",
  "tags": ["команда"],
  "is_all_day": false,
  "recurrence": null
}
```

**Вход:** "ежедневная зарядка в 7 утра"
**Выход:**
```json
{
  "title": "Зарядка",
  "start_time": "2026-11-14T07:00:00",
  "duration_minutes": 30,
  "category": "Здоровье",
  "tags": ["утро", "спорт"],
  "is_all_day": false,
  "recurrence": {
    "type": "daily",
    "interval": 1,
    "end_date": null
  }
}
```

**Вход:** "день рождения мамы 15 декабря"
**Выход:**
```json
{
  "title": "День рождения мамы",
  "start_time": "2026-12-15T00:00:00",
  "duration_minutes": 1440,
  "category": "Личное",
  "tags": ["семья", "праздник"],
  "is_all_day": true,
  "recurrence": {
    "type": "yearly",
    "interval": 1,
    "end_date": null
  }
}
```

---

## 7. Система напоминаний

### 7.1. Архитектура Reminder Scheduler

```python
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger

class ReminderScheduler:
    def __init__(self, db, notification_dispatcher):
        self.db = db
        self.dispatcher = notification_dispatcher
        self.scheduler = AsyncIOScheduler()
        
    async def start(self):
        """Запуск планировщика"""
        # Загрузка всех будущих напоминаний из БД
        reminders = await self.db.get_upcoming_reminders()
        
        for reminder in reminders:
            self._schedule_reminder(reminder)
        
        self.scheduler.start()
    
    def _schedule_reminder(self, reminder: Reminder):
        """Планирование одного напоминания"""
        self.scheduler.add_job(
            self._send_reminder,
            trigger=DateTrigger(run_date=reminder.scheduled_at),
            args=[reminder.id],
            id=f"reminder_{reminder.id}",
            replace_existing=True
        )
    
    async def _send_reminder(self, reminder_id: int):
        """Отправка напоминания"""
        reminder = await self.db.get_reminder(reminder_id)
        event = await self.db.get_event(reminder.event_id)
        
        # Отправка через разные каналы
        await self.dispatcher.dispatch(reminder, event)
        
        # Пометка как отправленное
        await self.db.mark_reminder_sent(reminder_id)
    
    async def reschedule_for_event(self, event_id: int):
        """Перепланирование напоминаний при изменении события"""
        # Удаление старых напоминаний
        old_reminders = await self.db.get_reminders_for_event(event_id)
        for reminder in old_reminders:
            self.scheduler.remove_job(f"reminder_{reminder.id}")
        
        # Создание новых напоминаний
        event = await self.db.get_event(event_id)
        new_reminders = await self.create_default_reminders(event)
        
        for reminder in new_reminders:
            self._schedule_reminder(reminder)
```

### 7.2. Напоминания по умолчанию

```python
DEFAULT_REMINDERS = [
    {"minutes_before": 15, "type": "push"},
    {"minutes_before": 15, "type": "visual"},
    {"minutes_before": 60, "type": "push"},
]

async def create_default_reminders(event: Event) -> List[Reminder]:
    """Создание напоминаний по умолчанию для события"""
    reminders = []
    
    for default in DEFAULT_REMINDERS:
        scheduled_at = event.start_time - timedelta(minutes=default['minutes_before'])
        
        # Не создавать напоминания в прошлом
        if scheduled_at > datetime.now():
            reminder = Reminder(
                event_id=event.id,
                minutes_before=default['minutes_before'],
                type=default['type'],
                scheduled_at=scheduled_at
            )
            reminder = await db.create_reminder(reminder)
            reminders.append(reminder)
    
    return reminders
```

### 7.3. Пользовательские напоминания

**API:**
```python
POST /api/events/{event_id}/reminders
{
    "minutes_before": 30,
    "type": "voice"
}
```

**Логика:**
- Пользователь может добавить любое количество напоминаний
- Каждое напоминание имеет свой тип (push/voice/visual)
- Напоминания можно удалять индивидуально

### 7.4. Отложенные напоминания

**Функционал:** когда срабатывает напоминание, пользователь может отложить его.

**API:**
```python
POST /api/reminders/{reminder_id}/snooze
{
    "minutes": 10
}
```

**Логика:**
- Напоминание помечается как `is_sent = true`
- Создаётся новое напоминание с `scheduled_at = now() + 10 минут`
- Новое напоминание планируется в APScheduler

---

## 8. API модуля

### 8.1. События

#### `POST /api/events`
Создать событие (прямые данные).

**Request:**
```json
{
  "title": "Встреча с командой",
  "start_time": "2026-11-14T15:00:00",
  "duration_minutes": 60,
  "description": "Обсуждение проекта Open Executive",
  "category_id": 5,
  "tags": ["команда", "проект"],
  "is_all_day": false,
  "priority": 2,
  "reminders": [
    {"minutes_before": 15, "type": "push"},
    {"minutes_before": 60, "type": "voice"}
  ]
}
```

**Response:**
```json
{
  "id": 42,
  "title": "Встреча с командой",
  "start_time": "2026-11-14T15:00:00",
  "end_time": "2026-11-14T16:00:00",
  "status": "created",
  "reminders_created": 2
}
```

#### `POST /api/events/nlp`
Создать событие из текста на естественном языке.

**Request:**
```json
{
  "text": "встреча с командой завтра в 15:00"
}
```

**Response:**
```json
{
  "parsed": {
    "title": "Встреча с командой",
    "start_time": "2026-11-14T15:00:00",
    "duration_minutes": 60,
    "category": "Встречи",
    "tags": ["команда"]
  },
  "event_id": 42,
  "status": "created"
}
```

#### `GET /api/events`
Получить список событий с фильтрами.

**Query параметры:**
- `start_date`, `end_date` (диапазон дат)
- `category_id` (фильтр по категории)
- `tag` (фильтр по тегу)
- `search` (поиск по title/description)
- `include_recurring` (включать ли повторяющиеся, default: true)

**Response:**
```json
{
  "items": [
    {
      "id": 42,
      "title": "Встреча с командой",
      "start_time": "2026-11-14T15:00:00",
      "end_time": "2026-11-14T16:00:00",
      "is_all_day": false,
      "category": {"id": 5, "name": "Встречи", "color": "#f39c12"},
      "tags": ["команда", "проект"],
      "priority": 2,
      "is_recurring": false,
      "reminders": [
        {"id": 1, "minutes_before": 15, "type": "push"},
        {"id": 2, "minutes_before": 60, "type": "voice"}
      ]
    }
  ],
  "total": 15
}
```

#### `GET /api/events/{id}`
Получить детальную информацию о событии.

#### `PUT /api/events/{id}`
Обновить событие (перепланирует напоминания).

#### `DELETE /api/events/{id}`
Удалить событие (и все его напоминания).

#### `POST /api/events/{id}/snooze`
Отложить напоминание.

### 8.2. Категории

#### `GET /api/categories`
#### `POST /api/categories`
#### `PUT /api/categories/{id}`
#### `DELETE /api/categories/{id}`

### 8.3. Теги

#### `GET /api/tags`
#### `POST /api/tags`
#### `DELETE /api/tags/{id}`

### 8.4. Напоминания

#### `GET /api/events/{event_id}/reminders`
#### `POST /api/events/{event_id}/reminders`
#### `DELETE /api/reminders/{id}`
#### `POST /api/reminders/{id}/snooze`

### 8.5. Представления

#### `GET /api/events/today`
События на сегодня.

#### `GET /api/events/week`
События на текущую неделю (понедельник–воскресенье).

#### `GET /api/events/month`
События на текущий месяц.

#### `GET /api/events/upcoming`
Ближайшие 10 событий.

### 8.6. Статистика

#### `GET /api/stats/overview`
```json
{
  "total_events": 156,
  "events_this_week": 8,
  "events_this_month": 34,
  "categories_distribution": {
    "Работа": 45,
    "Личное": 32,
    "Здоровье": 28
  },
  "busiest_day": "2026-11-15",
  "busiest_day_events": 5
}
```

---

## 9. Интеграции

### 9.1. AI-ассистент (Function Calling)

**Функции:**
- `set_calendar_event(title, start_time, duration_minutes, description, category, tags)`
- `get_calendar_events(start_date, end_date, category)`
- `get_today_events()`
- `get_upcoming_events(limit)`
- `delete_calendar_event(event_id)`
- `snooze_reminder(reminder_id, minutes)`

**Пример вызова:**
```python
# AI-ассистент вызывает:
POST http://calendar-core:8003/api/events/nlp
{"text": "встреча с командой завтра в 15:00"}

# Получает ответ:
{
  "event_id": 42,
  "status": "created",
  "message": "Встреча с командой добавлена на завтра в 15:00"
}
```

### 9.2. Dashboard

**Страницы:**
- **Главная:** календарь на месяц (grid view)
- **Список:** события на день/неделю/месяц (list view)
- **Создание:** форма с NLP-полем и ручным вводом
- **Категории:** управление категориями
- **Статистика:** графики и сводка

**Компоненты:**
- Календарь (month/week/day view)
- Карточка события (с напоминаниями)
- Форма создания (с NLP-парсингом в реальном времени)
- Фильтры (по категории, тегам, дате)

### 9.3. LED-матрица

**Эффекты:**
- `notification` — вспышка при напоминании
- `event_starting` — пульсация за 5 минут до события
- `busy_day` — индикация загруженного дня (опционально)

### 9.4. Audio-система

**Голосовые напоминания:**
- Вызов TTS через ai-core
- Текст: "Напоминаю: {title} через {minutes} минут"
- Приоритет: high (прерывает текущее воспроизведение)

### 9.5. CalDAV (опционально)

**Синхронизация:**
- Radicale работает как CalDAV сервер
- Периодический экспорт событий из calendar-core → Radicale
- Поддержка клиентов: Thunderbird, DAVx⁵, iOS Calendar

---

## 10. CalDAV синхронизация

### 10.1. Архитектура

```
┌──────────────────────────────────────────────────────────┐
│                                                          │
│  calendar-core ───(экспорт)───▶ Radicale (CalDAV)       │
│                                        │                 │
│                                        ▼                 │
│                              Thunderbird / DAVx⁵         │
│                              iOS Calendar / etc.         │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

### 10.2. Конфигурация Radicale

```ini
# /etc/radicale/config
[server]
hosts = 0.0.0.0:5232

[auth]
type = none  # Для локальной сети без авторизации

[storage]
filesystem_folder = /mnt/ssd/data/caldav

[logging]
level = info
```

### 10.3. Экспорт событий

```python
import httpx
from icalendar import Calendar, Event as ICalEvent

async def export_to_caldav():
    """Экспорт всех событий в Radicale"""
    
    # Получение всех событий из calendar-core
    events = await db.get_all_events()
    
    # Создание iCalendar
    cal = Calendar()
    cal.add('prodid', '-//Open Executive//Calendar//RU')
    cal.add('version', '2.0')
    
    for event in events:
        ical_event = ICalEvent()
        ical_event.add('uid', event.caldav_uid or str(uuid.uuid4()))
        ical_event.add('summary', event.title)
        ical_event.add('dtstart', event.start_time)
        ical_event.add('dtend', event.end_time)
        if event.description:
            ical_event.add('description', event.description)
        if event.location:
            ical_event.add('location', event.location)
        
        cal.add_component(ical_event)
    
    # Загрузка в Radicale через CalDAV PUT
    async with httpx.AsyncClient() as client:
        await client.put(
            "http://radicale:5232/user/calendar/",
            content=cal.to_ical(),
            headers={"Content-Type": "text/calendar"}
        )
```

### 10.4. Периодичность синхронизации

- Автоматический экспорт при создании/изменении/удалении события
- Периодический полный экспорт раз в час (на случай рассинхронизации)

---

## 11. Требования к ресурсам

### RAM (пиковое потребление)
| Компонент | RAM |
|-----------|-----|
| FastAPI + обработчики | ~100 МБ |
| SQLite (кэш) | ~20 МБ |
| APScheduler | ~10 МБ |
| NLP Parser (LLM вызовы) | ~0 МБ (использует ai-core) |
| **ИТОГО** | **~130 МБ** |

### CPU
- Idle: ~1%
- NLP парсинг: ~0% (делает ai-core)
- CRUD операции: ~5% одного ядра
- Напоминания: ~1% (фоновые задачи)

### Диск
- База данных: ~1 МБ на 1000 событий
- CalDAV данные: ~5 МБ на 1000 событий
- Логи: ~2 МБ/день

---

## 12. Конфигурация

### `config.yaml`
```yaml
service:
  name: "calendar-core"
  port: 8003
  log_level: "INFO"

database:
  path: "/mnt/ssd/db/calendar.db"
  wal_mode: true

nlp:
  ollama_url: "http://ollama:11434"
  model: "qwen2.5:1.5b-instruct-q4_K_M"
  timeout_sec: 10

reminders:
  default_reminders:
    - minutes_before: 15
      type: "push"
    - minutes_before: 15
      type: "visual"
    - minutes_before: 60
      type: "push"
  
  snooze_options: [5, 10, 15, 30, 60]

caldav:
  enabled: false
  radicale_url: "http://radicale:5232"
  sync_interval_hours: 1

integrations:
  ai_core: "http://ai-core:8002"
  led_core: "http://led-core:8005"
  dashboard: "http://dashboard:80"

categories:
  predefined:
    - name: "Работа"
      color: "#3498db"
      icon: "briefcase"
    - name: "Личное"
      color: "#e74c3c"
      icon: "user"
    - name: "Здоровье"
      color: "#2ecc71"
      icon: "heart"
    - name: "Учёба"
      color: "#9b59b6"
      icon: "book"
    - name: "Встречи"
      color: "#f39c12"
      icon: "users"
    - name: "Спорт"
      color: "#1abc9c"
      icon: "dumbbell"
    - name: "Дом"
      color: "#34495e"
      icon: "home"
```

---

## 13. Логирование и отладка

### Структура логов
```
[2026-11-13 14:32:01] [INFO] [nlp] Parsing text: "встреча с командой завтра в 15:00"
[2026-11-13 14:32:02] [INFO] [nlp] Extracted: title="Встреча с командой", start=2026-11-14T15:00:00
[2026-11-13 14:32:02] [INFO] [events] Created event id=42
[2026-11-13 14:32:02] [INFO] [reminders] Created 3 reminders for event 42
[2026-11-13 14:32:02] [INFO] [scheduler] Scheduled reminder id=1 at 2026-11-14T14:45:00
[2026-11-13 14:45:00] [INFO] [reminders] Sending reminder id=1 for event 42
[2026-11-13 14:45:00] [INFO] [notifications] Sent push notification via WebSocket
[2026-11-13 14:45:00] [INFO] [notifications] Sent visual notification to LED matrix
```

### Отладочные endpoints
- `GET /api/debug/events/missing-reminders` — события без напоминаний
- `GET /api/debug/reminders/pending` — все запланированные напоминания
- `GET /api/debug/nlp/test` — тест NLP парсинга (POST с текстом)
- `GET /api/debug/caldav/status` — статус CalDAV синхронизации

---

## 14. Критерии приёмки

### Функциональные
- [ ] NLP парсинг работает для русских фраз с точностью > 90%
- [ ] Создание события через NLP занимает < 3 секунды
- [ ] Напоминания срабатывают с точностью ± 5 секунд
- [ ] Повторяющиеся события корректно генерируются и отображаются
- [ ] CalDAV экспорт работает (если включён)
- [ ] WebSocket уведомления доставляются мгновенно
- [ ] Голосовые напоминания воспроизводятся через TTS

### Нефункциональные
- [ ] Пиковое потребление RAM < 150 МБ
- [ ] CPU в idle < 2%
- [ ] Docker-образ < 200 МБ
- [ ] Время холодного старта < 5 секунд
- [ ] База данных поддерживает 100 000 событий без деградации

### Пользовательские
- [ ] Создание события голосом работает в 9/10 случаев
- [ ] Напоминания не пропускаются
- [ ] UI календаря отзывчивый и интуитивный
- [ ] Интеграция с AI-ассистентом работает seamlessly

---

## 15. План реализации

### Этап 1: Базовая модель данных и CRUD (3 дня)
1. SQLite схема + SQLAlchemy модели
2. CRUD API для событий
3. Категории и теги
4. Тесты на 100 событий

### Этап 2: NLP парсинг (4 дня)
1. Интеграция с Ollama
2. Системный промпт и extraction
3. Валидация и нормализация
4. Тесты на 50 примерах фраз

### Этап 3: Напоминания (3 дня)
1. APScheduler интеграция
2. Напоминания по умолчанию
3. Пользовательские напоминания
4. Отложенные напоминания (snooze)

### Этап 4: Уведомления (3 дня)
1. Notification Dispatcher
2. WebSocket интеграция
3. LED-матрица интеграция
4. Voice уведомления через ai-core

### Этап 5: Повторяющиеся события (3 дня)
1. Модель повторений (daily/weekly/monthly/yearly)
2. Генерация экземпляров
3. Исключения из серии
4. Тесты на разных паттернах

### Этап 6: Dashboard UI (4 дня)
1. Календарь (month/week/day view)
2. Форма создания с NLP
3. Список событий с фильтрами
4. Управление категориями

### Этап 7: CalDAV (опционально, 2 дня)
1. Radicale настройка
2. Экспорт событий
3. Тесты с Thunderbird

### Этап 8: Интеграции (2 дня)
1. AI-ассистент Function Calling
2. Тесты end-to-end
3. Документация

**Итого:** ~24 рабочих дня (или ~22 без CalDAV)

---

## 📚 Связанные документы

- `SPEC_DASHBOARD.md` — интеграция календаря в Dashboard
- `SPEC_AI.md` — Function Calling для календаря
- `SPEC_LED.md` — визуальные уведомления
- `SPEC_AUDIO.md` — голосовые напоминания
- `ARCHITECTURE.md` — общая архитектура системы
