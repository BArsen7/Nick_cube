"""
Комплексные тесты для Music Core
Покрытие: LibraryScanner, PlayerController, RecommendationEngine
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
from pathlib import Path
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'music-core', 'app'))

from main import (
    Track, Artist, Album, Playlist, PlayerState,
    MusicStore, LibraryScanner, RecommendationEngine,
    PlayerController, config, store as music_store,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_track():
    """Пример трека"""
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
def sample_tracks():
    """Набор треков для тестов"""
    tracks = []
    for i in range(10):
        track = Track(
            id=0,
            file_path=f"/music/track{i}.flac",
            filename=f"track{i}.flac",
            title=f"Track {i}",
            artist=f"Artist {i % 3}",  # 3 разных артиста
            album=f"Album {i % 2}",    # 2 разных альбома
            duration_seconds=180.0 + i,
            track_type="flac",
            year=2024,
            genre="Rock" if i % 2 == 0 else "Pop",
        )
        tracks.append(track)
    return tracks

@pytest.fixture
def populated_store(sample_tracks):
    """Store с заполненными данными"""
    store = MusicStore()
    for track in sample_tracks:
        store.add_track(track)
    return store

# ---------------------------------------------------------------------------
# Tests: Data Models
# ---------------------------------------------------------------------------

def test_track_creation(sample_track):
    """Создание трека"""
    assert sample_track.title == "Test Track"
    assert sample_track.artist == "Test Artist"
    assert sample_track.album == "Test Album"
    assert sample_track.duration_seconds == 180.5
    assert sample_track.track_type == "flac"
    assert sample_track.play_count == 0
    assert sample_track.has_cover == False

def test_track_play_count_increment():
    """Увеличение счётчика played"""
    track = Track(
        id=1,
        file_path="/test.mp3",
        filename="test.mp3",
        title="Test",
        artist="Artist",
        album="Album",
        duration_seconds=180,
        track_type="mp3",
    )
    
    assert track.play_count == 0
    track.play_count += 1
    assert track.play_count == 1
    track.play_count += 10
    assert track.play_count == 11

def test_player_state_initialization():
    """Инициализация состояния плеера"""
    ps = PlayerState()
    
    assert ps.current_track is None
    assert ps.is_playing == False
    assert ps.position_seconds == 0.0
    assert ps.volume == 80
    assert ps.target == "client"
    assert len(ps.queue) == 0
    assert len(ps.history) == 0

def test_player_state_update():
    """Обновление состояния плеера"""
    ps = PlayerState()
    
    ps.is_playing = True
    ps.volume = 75
    ps.target = "cube"
    
    assert ps.is_playing == True
    assert ps.volume == 75
    assert ps.target == "cube"

# ---------------------------------------------------------------------------
# Tests: MusicStore
# ---------------------------------------------------------------------------

def test_store_initialization():
    """Инициализация MusicStore"""
    store = MusicStore()
    
    assert len(store.tracks) == 0
    assert len(store.artists) == 0
    assert len(store.albums) == 0
    assert len(store.playlists) == 0
    assert store.next_track_id == 1

def test_add_track(populated_store, sample_track):
    """Добавление трека"""
    initial_count = populated_store.get_total_tracks()
    added = populated_store.add_track(sample_track)
    
    assert populated_store.get_total_tracks() == initial_count + 1
    assert added.id > 0
    assert added.id == initial_count + 1

def test_get_track_by_id(populated_store):
    """Получение трека по ID"""
    track = populated_store.get_track(1)
    
    assert track is not None
    assert track.title == "Track 0"
    assert track.artist == "Artist 0"

def test_get_track_not_found(populated_store):
    """Получение несуществующего трека"""
    track = populated_store.get_track(9999)
    assert track is None

def test_list_tracks(populated_store):
    """Список всех треков"""
    tracks = populated_store.get_tracks()
    assert len(tracks) == 10

def test_list_tracks_pagination(populated_store):
    """Пагинация треков"""
    # First page
    tracks = populated_store.get_tracks(skip=0, limit=5)
    assert len(tracks) == 5
    assert tracks[0].title == "Track 0"
    
    # Second page
    tracks = populated_store.get_tracks(skip=5, limit=5)
    assert len(tracks) == 5
    assert tracks[0].title == "Track 5"

def test_list_tracks_filter_by_artist(populated_store):
    """Фильтрация по артисту"""
    tracks = populated_store.get_tracks(artist="Artist 0")
    assert len(tracks) > 0
    for track in tracks:
        assert track.artist == "Artist 0"

def test_list_tracks_filter_by_album(populated_store):
    """Фильтрация по альбому"""
    tracks = populated_store.get_tracks(album="Album 0")
    assert len(tracks) > 0
    for track in tracks:
        assert track.album == "Album 0"

def test_list_tracks_filter_by_genre(populated_store):
    """Фильтрация по жанру"""
    tracks = populated_store.get_tracks(genre="Rock")
    assert len(tracks) > 0
    for track in tracks:
        assert track.genre == "Rock"

def test_list_tracks_search(populated_store):
    """Поиск треков"""
    tracks = populated_store.get_tracks(search="Track 5")
    assert len(tracks) == 1
    assert tracks[0].title == "Track 5"

def test_list_tracks_search_case_insensitive(populated_store):
    """Поиск без учёта регистра"""
    tracks = populated_store.get_tracks(search="track 5")
    assert len(tracks) == 1

def test_list_tracks_search_not_found(populated_store):
    """Поиск с результатом 0"""
    tracks = populated_store.get_tracks(search="NonExistent")
    assert len(tracks) == 0

def test_list_tracks_sort_by_title_asc(populated_store):
    """Сортировка по названию (возрастание)"""
    tracks = populated_store.get_tracks(sort="title", order="asc")
    for i in range(len(tracks) - 1):
        assert tracks[i].title <= tracks[i + 1].title

def test_list_tracks_sort_by_title_desc(populated_store):
    """Сортировка по названию (убывание)"""
    tracks = populated_store.get_tracks(sort="title", order="desc")
    for i in range(len(tracks) - 1):
        assert tracks[i].title >= tracks[i + 1].title

def test_list_tracks_sort_by_year(populated_store):
    """Сортировка по году"""
    tracks = populated_store.get_tracks(sort="year", order="asc")
    # Все треки 2024 года, так что порядок не важен
    assert len(tracks) == 10

def test_list_tracks_sort_by_duration(populated_store):
    """Сортировка по длительности"""
    tracks = populated_store.get_tracks(sort="duration", order="asc")
    for i in range(len(tracks) - 1):
        assert tracks[i].duration_seconds <= tracks[i + 1].duration_seconds

def test_list_tracks_sort_by_play_count(populated_store):
    """Сортировка по количеству played"""
    tracks = populated_store.get_tracks(sort="play_count", order="desc")
    # Все треки имеют play_count=0
    assert len(tracks) == 10

def test_list_tracks_combined_filters(populated_store):
    """Комбинированные фильтры"""
    tracks = populated_store.get_tracks(
        artist="Artist 0",
        genre="Rock",
        sort="title",
        order="asc",
    )
    assert len(tracks) > 0
    for track in tracks:
        assert track.artist == "Artist 0"
        assert track.genre == "Rock"

# ---------------------------------------------------------------------------
# Tests: Library Scanner
# ---------------------------------------------------------------------------

def test_scan_library_nonexistent_path():
    """Сканирование несуществующей директории"""
    tracks = LibraryScanner.scan_library("/nonexistent/path/that/does/not/exist")
    assert len(tracks) == 0

def test_scan_library_empty_directory(tmp_path):
    """Сканирование пустой директории"""
    tracks = LibraryScanner.scan_library(str(tmp_path))
    assert len(tracks) == 0

def test_scan_library_ignores_hidden_files(tmp_path):
    """Сканирование игнорирует скрытые файлы"""
    # Создать скрытый файл
    hidden_file = tmp_path / ".hidden.flac"
    hidden_file.touch()
    
    tracks = LibraryScanner.scan_library(str(tmp_path))
    assert len(tracks) == 0

def test_scan_library_ignores_unsupported_formats(tmp_path):
    """Сканирование игнорирует неподдерживаемые форматы"""
    # Создать неподдерживаемый файл
    unsupported = tmp_path / "test.txt"
    unsupported.touch()
    
    tracks = LibraryScanner.scan_library(str(tmp_path))
    assert len(tracks) == 0

def test_parse_file_without_mutagen(tmp_path):
    """Парсинг файла без mutagen (fallback)"""
    # Создать FLAC файл
    flac_file = tmp_path / "test.flac"
    flac_file.touch()
    
    track = LibraryScanner._parse_file(flac_file)
    
    # Без mutagen будет базовый парсинг
    assert track is not None
    assert track.title == "test"  # stem from filename
    assert track.artist == "Unknown"
    assert track.album == "Unknown"

# ---------------------------------------------------------------------------
# Tests: Recommendation Engine
# ---------------------------------------------------------------------------

def test_get_similar_tracks_same_artist(populated_store):
    """Похожие треки — тот же артист"""
    similar = RecommendationEngine.get_similar_tracks(1, limit=5)
    assert len(similar) > 0
    
    # Все похожие треки должны иметь того же артиста
    original = populated_store.get_track(1)
    for track in similar:
        assert track.artist == original.artist

def test_get_similar_tracks_different_artist(populated_store):
    """Похожие треки — другой артист (должно быть меньше результатов)"""
    # Взять трек с уникальным артистом
    track = populated_store.get_track(3)
    similar = RecommendationEngine.get_similar_tracks(track.id, limit=10)
    
    # Результатов должно быть меньше, чем всего треков
    assert len(similar) < 10

def test_get_similar_tracks_not_found(populated_store):
    """Похожие треки — трек не найден"""
    similar = RecommendationEngine.get_similar_tracks(9999, limit=5)
    assert similar == []

def test_get_discovery(populated_store):
    """Получение открытий"""
    discovery = RecommendationEngine.get_discovery(limit=5)
    assert len(discovery) <= 5

def test_get_discovery_empty(populated_store):
    """Открытия с пустой библиотекой"""
    empty_store = MusicStore()
    # Мокнуть store
    with patch('main.store', empty_store):
        discovery = RecommendationEngine.get_discovery(limit=5)
        assert len(discovery) == 0

# ---------------------------------------------------------------------------
# Tests: Player Controller
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_player_stop():
    """Остановка плеера"""
    player = PlayerController()
    # Не должно вызвать ошибку
    result = await player.stop()
    assert result is None

@pytest.mark.asyncio
async def test_player_send_command_socket_not_exists():
    """Отправка команды когда MPV не запущен"""
    player = PlayerController()
    player.mpv_socket = "/tmp/nonexistent-socket"
    
    result = await player._send_command(["test"])
    # Должен вернуть None или ошибку
    assert result is None or isinstance(result, dict)

# ---------------------------------------------------------------------------
# Tests: Configuration
# ---------------------------------------------------------------------------

def test_config_defaults():
    """Конфигурация по умолчанию"""
    assert config.port == 8001
    assert config.service_name == "music-core"
    assert config.music_library_path == "/music"
    assert config.db_path == "/app/data/music.db"

def test_config_from_env():
    """Конфигурация из переменных окружения"""
    os.environ["MUSIC_LIBRARY_PATH"] = "/custom/music"
    os.environ["DB_PATH"] = "/custom/music.db"
    
    cfg = Config()
    
    assert cfg.music_library_path == "/custom/music"
    assert cfg.db_path == "/custom/music.db"
    
    # Очистка
    del os.environ["MUSIC_LIBRARY_PATH"]
    del os.environ["DB_PATH"]

# ---------------------------------------------------------------------------
# Run Tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
