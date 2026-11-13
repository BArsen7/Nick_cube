"""
Тесты для Музыкального Сервера
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from main import (
    Track, Artist, Album, Playlist, PlayerState,
    MusicStore, LibraryScanner, RecommendationEngine,
    PlayerController, config,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_track():
    return Track(
        id=0,
        file_path="/music/test.flac",
        filename="test.flac",
        title="Test Track",
        artist="Test Artist",
        album="Test Album",
        duration_seconds=180.5,
        track_type="flac",
        bitrate=1411,
        sample_rate=44100,
        channels=2,
        year=2024,
        genre="Rock",
    )

@pytest.fixture
def store():
    s = MusicStore()
    for i in range(10):
        track = Track(
            id=0,
            file_path=f"/music/track{i}.flac",
            filename=f"track{i}.flac",
            title=f"Track {i}",
            artist="Artist 1",
            album="Album 1",
            duration_seconds=180.0,
            track_type="flac",
            year=2024,
            genre="Rock",
        )
        s.add_track(track)
    return s

# ---------------------------------------------------------------------------
# Tests: Data Models
# ---------------------------------------------------------------------------

def test_track_creation(sample_track):
    """Создание трека"""
    assert sample_track.title == "Test Track"
    assert sample_track.artist == "Test Artist"
    assert sample_track.duration_seconds == 180.5
    assert sample_track.play_count == 0

def test_player_state():
    """Состояние плеера"""
    ps = PlayerState()
    assert ps.is_playing == False
    assert ps.position_seconds == 0.0
    assert ps.volume == 80
    assert ps.target == "client"

# ---------------------------------------------------------------------------
# Tests: Music Store
# ---------------------------------------------------------------------------

def test_add_track(store, sample_track):
    """Добавление трека в хранилище"""
    initial_count = store.get_total_tracks()
    added = store.add_track(sample_track)
    assert store.get_total_tracks() == initial_count + 1
    assert added.id > 0

def test_get_track_by_id(store):
    """Получение трека по ID"""
    track = store.get_track(1)
    assert track is not None
    assert track.title == "Track 1"

def test_list_tracks(store):
    """Список треков"""
    tracks = store.get_tracks()
    assert len(tracks) == 10

def test_list_tracks_with_filters(store):
    """Фильтрация треков"""
    tracks = store.get_tracks(artist="Artist 1")
    assert len(tracks) == 10

    tracks = store.get_tracks(search="Track 5")
    assert len(tracks) == 1

def test_list_tracks_pagination(store):
    """Пагинация треков"""
    tracks = store.get_tracks(skip=0, limit=5)
    assert len(tracks) == 5

    tracks = store.get_tracks(skip=5, limit=5)
    assert len(tracks) == 5
    assert tracks[0].title == "Track 5"

def test_list_tracks_sorting(store):
    """Сортировка треков"""
    tracks = store.get_tracks(sort="title", order="asc")
    assert tracks[0].title <= tracks[-1].title

    tracks = store.get_tracks(sort="title", order="desc")
    assert tracks[0].title >= tracks[-1].title

# ---------------------------------------------------------------------------
# Tests: Library Scanner
# ---------------------------------------------------------------------------

def test_scan_library_nonexistent_path():
    """Сканирование несуществующей директории"""
    tracks = LibraryScanner.scan_library("/nonexistent/path")
    assert len(tracks) == 0

# ---------------------------------------------------------------------------
# Tests: Recommendations
# ---------------------------------------------------------------------------

def test_get_similar_tracks(store):
    """Получение похожих треков"""
    similar = RecommendationEngine.get_similar_tracks(1, limit=5)
    assert len(similar) <= 5

def test_get_discovery(store):
    """Получение открытий"""
    discovery = RecommendationEngine.get_discovery(limit=5)
    assert len(discovery) <= 5

# ---------------------------------------------------------------------------
# Tests: Player Controller
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_player_controller_stop():
    """Остановка плеера"""
    player = PlayerController()
    result = await player.stop()  # Не должно вызвать ошибку

# ---------------------------------------------------------------------------
# Tests: Configuration
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Конфигурация по умолчанию"""
    assert config.port == 8001
    assert config.service_name == "music-core"
    assert config.music_library_path == "/music"

# ---------------------------------------------------------------------------
# Tests: App Initialization
# ---------------------------------------------------------------------------

def test_app_initialization():
    """Инициализация FastAPI"""
    from main import app
    assert app.title == "Чудо-Куб Музыкальный Сервер"
    assert app.version == "1.0.0"

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
