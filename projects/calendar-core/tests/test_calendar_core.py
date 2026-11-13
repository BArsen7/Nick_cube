"""
Тесты для Личного Календаря
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from main import (
    Event, EventCreate, NLPParser, CalendarStore,
    Category, Tag, Reminder, config,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def store():
    return CalendarStore()

@pytest.fixture
def sample_event():
    return Event(
        id=0,
        title="Test Event",
        start_time="2026-11-14T15:00:00",
        end_time="2026-11-14T16:00:00",
        is_all_day=False,
        priority=2,
    )

# ---------------------------------------------------------------------------
# Tests: Data Models
# ---------------------------------------------------------------------------

def test_event_creation(sample_event):
    """Создание события"""
    assert sample_event.title == "Test Event"
    assert sample_event.priority == 2
    assert sample_event.status == "confirmed"

# ---------------------------------------------------------------------------
# Tests: Calendar Store
# ---------------------------------------------------------------------------

def test_add_event(store, sample_event):
    """Добавление события"""
    added = store.add_event(sample_event)
    assert added.id > 0
    assert len(store.events) == 1
    assert len(store.reminders) > 0  # По умолчанию создаются напоминания

def test_get_event(store, sample_event):
    """Получение события"""
    added = store.add_event(sample_event)
    event = store.get_event(added.id)
    assert event is not None
    assert event.title == "Test Event"

def test_update_event(store, sample_event):
    """Обновление события"""
    added = store.add_event(sample_event)
    updated = store.update_event(added.id, {"title": "Updated Event"})
    assert updated is not None
    assert updated.title == "Updated Event"

def test_delete_event(store, sample_event):
    """Удаление события"""
    added = store.add_event(sample_event)
    result = store.delete_event(added.id)
    assert result == True
    assert store.get_event(added.id) is None

def test_list_events(store, sample_event):
    """Список событий"""
    store.add_event(sample_event)
    events = store.get_events()
    assert len(events) == 1

def test_list_events_with_search(store, sample_event):
    """Поиск событий"""
    store.add_event(sample_event)
    events = store.get_events(search="Test")
    assert len(events) == 1

    events = store.get_events(search="NotFound")
    assert len(events) == 0

def test_categories_initialization(store):
    """Предопределённые категории"""
    assert len(store.categories) == 7
    assert "Работа" in [c.name for c in store.categories.values()]

# ---------------------------------------------------------------------------
# Tests: Tags
# ---------------------------------------------------------------------------

def test_add_tag(store):
    """Создание тега"""
    tag = store.add_tag("work")
    assert tag.id == 1
    assert tag.name == "work"

def test_add_duplicate_tag(store):
    """Добавление дубликата тега"""
    tag1 = store.add_tag("work")
    tag2 = store.add_tag("Work")  # Другой регистр
    # Тег должен вернуться существующий
    assert tag1.id == tag2.id

def test_add_event_tag(store, sample_event):
    """Добавление тега к событию"""
    event = store.add_event(sample_event)
    tag = store.add_tag("important")
    store.add_event_tag(event.id, tag.id)

    assert tag.id in store.event_tags.get(event.id, [])

# ---------------------------------------------------------------------------
# Tests: NLP Parser
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_nlp_parse_success():
    """Успешный NLP парсинг"""
    # Mock Ollama response
    mock_response = {
        "response": '{"title": "Встреча", "start_time": "2026-11-14T15:00:00", "duration_minutes": 60}'
    }

    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_response_obj = AsyncMock()
        mock_response_obj.status_code = 200
        mock_response_obj.json.return_value = mock_response
        mock_client.post = AsyncMock(return_value=asyncio.sleep(0, result=mock_response_obj))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)

        result = await NLPParser.parse("встреча завтра в 15:00")
        assert "title" in result
        assert "start_time" in result

@pytest.mark.asyncio
async def test_nlp_parse_failure():
    """Неудачный NLP парсинг"""
    with patch('main.httpx.AsyncClient') as mock_client_class:
        mock_client_class.side_effect = Exception("Connection refused")

        result = await NLPParser.parse("тест")
        assert result == {}

# ---------------------------------------------------------------------------
# Tests: Reminders
# ---------------------------------------------------------------------------

def test_default_reminders(store, sample_event):
    """Напоминания по умолчанию"""
    added = store.add_event(sample_event)
    reminders = store.get_reminders_for_event(added.id)
    assert len(reminders) >= 2  # 15 мин и 60 мин

# ---------------------------------------------------------------------------
# Tests: Configuration
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Конфигурация по умолчанию"""
    assert config.port == 8003
    assert config.service_name == "calendar-core"
    assert config.ollama_url == "http://ollama:11434"

# ---------------------------------------------------------------------------
# Tests: App Initialization
# ---------------------------------------------------------------------------

def test_app_initialization():
    """Инициализация FastAPI"""
    from main import app
    assert app.title == "Чудо-Куб Календарь"
    assert app.version == "1.0.0"

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
