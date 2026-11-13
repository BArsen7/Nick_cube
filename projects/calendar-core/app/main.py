"""
Чудо-Куб — Личный Календарь (calendar-core)
CRUD событий, NLP парсинг, напоминания, CalDAV
"""

import os
import json
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict
from enum import Enum

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import httpx

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("calendar-core")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

class Config(BaseModel):
    service_name: str = "calendar-core"
    port: int = 8003
    log_level: str = "INFO"
    db_path: str = os.getenv("DB_PATH", "/app/data/calendar.db")
    ollama_url: str = os.getenv("OLLAMA_URL", "http://ollama:11434")
    ollama_model: str = "qwen2.5:1.5b-instruct-q4_K_M"

config = Config()

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Чудо-Куб Календарь",
    description="Персональный календарь с NLP",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

class EventPriority(str, Enum):
    NONE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3

class EventStatus(str, Enum):
    TENTATIVE = "tentative"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

class RecurrenceType(str, Enum):
    NONE = "none"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"

@dataclass
class Recurrence:
    type: RecurrenceType = RecurrenceType.NONE
    interval: int = 1
    end_date: Optional[str] = None

@dataclass
class Event:
    id: int
    title: str
    description: Optional[str] = None
    start_time: str  # ISO format
    end_time: str    # ISO format
    is_all_day: bool = False
    location: Optional[str] = None
    priority: int = EventPriority.NONE
    status: str = EventStatus.CONFIRMED
    is_recurring: bool = False
    recurrence: Optional[Recurrence] = None
    created_at: str = ""
    updated_at: str = ""

@dataclass
class Reminder:
    id: int
    event_id: int
    minutes_before: int
    type: str  # push | voice | visual
    is_sent: bool = False

@dataclass
class Category:
    id: int
    name: str
    color: str = "#3b82f6"
    icon: str = "default"

@dataclass
class Tag:
    id: int
    name: str

# ---------------------------------------------------------------------------
# In-Memory Store
# ---------------------------------------------------------------------------

class CalendarStore:
    """Хранилище календаря"""

    def __init__(self):
        self.events: Dict[int, Event] = {}
        self.reminders: Dict[int, Reminder] = {}
        self.categories: Dict[int, Category] = {}
        self.tags: Dict[int, Tag] = {}
        self.event_tags: Dict[int, List[int]] = {}  # event_id -> [tag_ids]
        self.next_event_id = 1
        self.next_reminder_id = 1
        self.next_category_id = 1
        self.next_tag_id = 1

        # Предопределённые категории
        self._init_categories()

    def _init_categories(self):
        default_categories = [
            ("Работа", "#3b82f6", "briefcase"),
            ("Личное", "#ef4444", "user"),
            ("Здоровье", "#22c55e", "heart"),
            ("Учёба", "#a855f7", "book"),
            ("Встречи", "#f59e0b", "users"),
            ("Спорт", "#14b8a6", "dumbbell"),
            ("Дом", "#6b7280", "home"),
        ]
        for name, color, icon in default_categories:
            cat = Category(id=self.next_category_id, name=name, color=color, icon=icon)
            self.next_category_id += 1
            self.categories[cat.id] = cat

    def add_event(self, event: Event) -> Event:
        event.id = self.next_event_id
        self.next_event_id += 1
        event.created_at = datetime.now(timezone.utc).isoformat()
        event.updated_at = event.created_at
        self.events[event.id] = event

        # Создание напоминаний по умолчанию
        if event.start_time:
            self._create_default_reminders(event.id, event.start_time)

        return event

    def get_event(self, event_id: int) -> Optional[Event]:
        return self.events.get(event_id)

    def get_events(self, **filters) -> List[Event]:
        events = list(self.events.values())

        # Статус фильтрации
        if filters.get("status"):
            events = [e for e in events if e.status == filters["status"]]

        # Диапазон дат
        start_date = filters.get("start_date")
        end_date = filters.get("end_date")
        if start_date:
            events = [e for e in events if e.start_time >= start_date]
        if end_date:
            events = [e for e in events if e.end_time <= end_date]

        # Категория
        if filters.get("category_id"):
            # Пока заглушка — фильтруем по названию
            pass

        # Тег
        if filters.get("tag"):
            tag_id = None
            for tid, tag in self.tags.items():
                if tag.name.lower() == filters["tag"].lower():
                    tag_id = tid
                    break
            if tag_id and tag_id in self.event_tags:
                event_ids = self.event_tags[tag_id]
                events = [e for e in events if e.id in event_ids]

        # Поиск
        if filters.get("search"):
            search = filters["search"].lower()
            events = [e for e in events if search in e.title.lower() or
                      (e.description and search in e.description.lower())]

        # Сортировка
        sort_by = filters.get("sort", "start_time")
        reverse = filters.get("order", "asc") == "desc"
        events.sort(key=lambda e: getattr(e, sort_by, ""), reverse=reverse)

        # Пагинация
        skip = filters.get("skip", 0)
        limit = filters.get("limit", 50)
        return events[skip:skip + limit]

    def update_event(self, event_id: int, updates: dict) -> Optional[Event]:
        event = self.events.get(event_id)
        if not event:
            return None

        for key, value in updates.items():
            if hasattr(event, key) and key not in ["id", "created_at"]:
                setattr(event, key, value)
        event.updated_at = datetime.now(timezone.utc).isoformat()
        return event

    def delete_event(self, event_id: int) -> bool:
        if event_id in self.events:
            del self.events[event_id]
            # Удаление напоминаний
            self.reminders = {k: v for k, v in self.reminders.items() if v.event_id != event_id}
            return True
        return False

    def add_tag(self, name: str) -> Tag:
        # Проверка существования
        for tag in self.tags.values():
            if tag.name.lower() == name.lower():
                return tag

        tag = Tag(id=self.next_tag_id, name=name)
        self.next_tag_id += 1
        self.tags[tag.id] = tag
        return tag

    def add_event_tag(self, event_id: int, tag_id: int):
        if event_id not in self.event_tags:
            self.event_tags[event_id] = []
        if tag_id not in self.event_tags[event_id]:
            self.event_tags[event_id].append(tag_id)

    def _create_default_reminders(self, event_id: int, start_time_str: str):
        """Создание напоминаний по умолчанию"""
        default_reminders = [15, 60]  # минуты до события

        for minutes in default_reminders:
            reminder = Reminder(
                id=self.next_reminder_id,
                event_id=event_id,
                minutes_before=minutes,
                type="push",
            )
            self.next_reminder_id += 1
            self.reminders[reminder.id] = reminder

    def get_reminders_for_event(self, event_id: int) -> List[Reminder]:
        return [r for r in self.reminders.values() if r.event_id == event_id]

store = CalendarStore()

# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------

class EventCreate(BaseModel):
    title: str
    start_time: str
    duration_minutes: int = 60
    description: Optional[str] = None
    category_id: Optional[int] = None
    tags: List[str] = []
    is_all_day: bool = False
    priority: int = EventPriority.NONE
    location: Optional[str] = None

class EventUpdate(BaseModel):
    title: Optional[str] = None
    start_time: Optional[str] = None
    duration_minutes: Optional[int] = None
    description: Optional[str] = None
    is_all_day: Optional[bool] = None
    priority: Optional[int] = None
    status: Optional[str] = None

class NLPCreate(BaseModel):
    text: str

class ReminderCreate(BaseModel):
    minutes_before: int
    type: str = "push"

# ---------------------------------------------------------------------------
# NLP Parser
# ---------------------------------------------------------------------------

class NLPParser:
    """Парсер естественного языка для создания событий"""

    SYSTEM_PROMPT = """Ты — парсер календаря. Извлеки из текста данные события в формате JSON.

Формат ответа:
{{
  "title": "название",
  "start_time": "YYYY-MM-DDTHH:MM:SS",
  "duration_minutes": 60,
  "description": "описание (опционально)",
  "category": "категория (опционально)",
  "tags": ["тег1", "тег2"],
  "is_all_day": false,
  "location": "место (опционально)"
}}

Сегодня: {current_date}. Время: {current_time}.

Примеры:
"Встреча с командой завтра в 15:00" →
{{"title": "Встреча с командой", "start_time": "2026-11-14T15:00:00", "duration_minutes": 60}}

"Зубровка в субботу в 10:00 на 2 часа" →
{{"title": "Зубровка", "start_time": "2026-11-16T10:00:00", "duration_minutes": 120}}

"Ежедневная зарядка в 7 утра" →
{{"title": "Зарядка", "start_time": "2026-11-14T07:00:00", "duration_minutes": 30}}
"""

    @staticmethod
    async def parse(text: str) -> dict:
        """Парсинг текста через Ollama"""
        current_date = datetime.now().strftime("%Y-%m-%d")
        current_time = datetime.now().strftime("%H:%M")

        system_prompt = NLPParser.SYSTEM_PROMPT.format(
            current_date=current_date,
            current_time=current_time,
        )

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.post(
                    f"{config.ollama_url}/api/generate",
                    json={
                        "model": config.ollama_model,
                        "prompt": f"{system_prompt}\n\nТекст: {text}\n\nJSON:",
                        "stream": False,
                        "format": "json",
                        "options": {
                            "temperature": 0.3,
                            "num_predict": 256,
                        }
                    }
                )
                r.raise_for_status()
                response = r.json()["response"]

                # Извлечение JSON из ответа
                json_start = response.find("{")
                json_end = response.rfind("}") + 1

                if json_start >= 0 and json_end > json_start:
                    return json.loads(response[json_start:json_end])

                return {}

        except Exception as e:
            logger.error(f"NLP парсинг ошибся: {e}")
            return {}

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
        "total_events": len(store.events),
        "total_reminders": len(store.reminders),
        "total_categories": len(store.categories),
        "total_tags": len(store.tags),
    }

# --- События ---

@app.post("/api/events")
async def create_event(request: EventCreate):
    """Создание события"""
    # Вычисление end_time
    start = datetime.fromisoformat(request.start_time)
    end = start + timedelta(minutes=request.duration_minutes)

    event = Event(
        id=0,  # будет присвоен store
        title=request.title,
        description=request.description,
        start_time=request.start_time,
        end_time=end.isoformat(),
        is_all_day=request.is_all_day,
        location=request.location,
        priority=request.priority,
    )

    event = store.add_event(event)

    # Теги
    for tag_name in request.tags:
        tag = store.add_tag(tag_name)
        store.add_event_tag(event.id, tag.id)

    return {
        "id": event.id,
        "title": event.title,
        "start_time": event.start_time,
        "end_time": event.end_time,
        "status": "created",
    }

@app.post("/api/events/nlp")
async def create_event_nlp(request: NLPCreate):
    """Создание события из NLP"""
    parsed = await NLPParser.parse(request.text)

    if not parsed:
        raise HTTPException(status_code=400, detail="Не удалось распознать событие")

    # Подготовка данных
    duration = parsed.get("duration_minutes", 60)
    start_time = parsed.get("start_time")

    if not start_time:
        raise HTTPException(status_code=400, detail="Не удалось определить время события")

    event_request = EventCreate(
        title=parsed.get("title", "Без названия"),
        start_time=start_time,
        duration_minutes=duration,
        description=parsed.get("description"),
        tags=parsed.get("tags", []),
        is_all_day=parsed.get("is_all_day", False),
        location=parsed.get("location"),
    )

    result = await create_event(event_request)
    return {
        **result,
        "parsed": parsed,
    }

@app.get("/api/events")
async def list_events(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category_id: Optional[int] = None,
    tag: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    sort: str = Query("start_time"),
    order: str = Query("asc"),
):
    """Список событий"""
    filters = {
        "start_date": start_date,
        "end_date": end_date,
        "category_id": category_id,
        "tag": tag,
        "search": search,
        "skip": skip,
        "limit": limit,
        "sort": sort,
        "order": order,
    }

    events = store.get_events(**filters)
    return {
        "items": [
            {
                "id": e.id,
                "title": e.title,
                "start_time": e.start_time,
                "end_time": e.end_time,
                "is_all_day": e.is_all_day,
                "priority": e.priority,
                "status": e.status,
                "description": e.description,
                "location": e.location,
            }
            for e in events
        ],
        "total": len(store.events),
        "skip": skip,
        "limit": limit,
    }

@app.get("/api/events/{event_id}")
async def get_event(event_id: int):
    """Детали события"""
    event = store.get_event(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Событие не найдено")

    reminders = store.get_reminders_for_event(event_id)
    tags = []
    if event_id in store.event_tags:
        for tid in store.event_tags[event_id]:
            tag = store.tags.get(tid)
            if tag:
                tags.append({"id": tag.id, "name": tag.name})

    return {
        "id": event.id,
        "title": event.title,
        "start_time": event.start_time,
        "end_time": event.end_time,
        "is_all_day": event.is_all_day,
        "priority": event.priority,
        "status": event.status,
        "description": event.description,
        "location": event.location,
        "reminders": [
            {"id": r.id, "minutes_before": r.minutes_before, "type": r.type}
            for r in reminders
        ],
        "tags": tags,
    }

@app.put("/api/events/{event_id}")
async def update_event(event_id: int, request: EventUpdate):
    """Обновление события"""
    updates = request.model_dump(exclude_none=True)
    if not updates:
        return {"status": "ok"}

    # Обработка duration_minutes
    if "duration_minutes" in updates and updates["duration_minutes"] is not None:
        event = store.get_event(event_id)
        if event:
            start = datetime.fromisoformat(event.start_time)
            duration = updates.pop("duration_minutes")
            end = start + timedelta(minutes=duration)
            updates["end_time"] = end.isoformat()

    event = store.update_event(event_id, updates)
    if not event:
        raise HTTPException(status_code=404, detail="Событие не найдено")

    return {"status": "updated", "event_id": event.id}

@app.delete("/api/events/{event_id}")
async def delete_event(event_id: int):
    """Удаление события"""
    if not store.delete_event(event_id):
        raise HTTPException(status_code=404, detail="Событие не найдено")
    return {"status": "deleted", "event_id": event_id}

# --- Напоминания ---

@app.post("/api/events/{event_id}/reminders")
async def add_reminder(event_id: int, request: ReminderCreate):
    """Добавление напоминания"""
    if event_id not in store.events:
        raise HTTPException(status_code=404, detail="Событие не найдено")

    reminder = Reminder(
        id=store.next_reminder_id,
        event_id=event_id,
        minutes_before=request.minutes_before,
        type=request.type,
    )
    store.next_reminder_id += 1
    store.reminders[reminder.id] = reminder

    return {"id": reminder.id, "status": "created"}

# --- Категории ---

@app.get("/api/categories")
async def list_categories():
    """Список категорий"""
    return {
        "items": [
            {"id": c.id, "name": c.name, "color": c.color, "icon": c.icon}
            for c in store.categories.values()
        ]
    }

# --- Теги ---

@app.get("/api/tags")
async def list_tags():
    """Список тегов"""
    return {
        "items": [
            {"id": t.id, "name": t.name}
            for t in store.tags.values()
        ]
    }

@app.post("/api/tags")
async def create_tag(name: str):
    """Создание тега"""
    tag = store.add_tag(name)
    return {"id": tag.id, "name": tag.name}
