"""Чудо-Куб — Музыкальный Сервер (music-core)
Hi-Fi воспроизведение, стриминг, рекомендации
"""

import os
import json
import asyncio
import logging
import subprocess
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from dataclasses import dataclass, field, asdict
from enum import Enum

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("music-core")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

class Config(BaseModel):
    service_name: str = "music-core"
    port: int = 8001
    log_level: str = "INFO"
    music_library_path: str = os.getenv("MUSIC_LIBRARY_PATH", "/music")
    db_path: str = os.getenv("DB_PATH", "/app/data/music.db")

config = Config()

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Чудо-Куб Музыкальный Сервер",
    description="Hi-Fi музыка с рекомендациями",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

class TrackType(str, Enum):
    FLAC = "flac"
    WAV = "wav"
    MP3 = "mp3"
    AAC = "aac"
    OGG = "ogg"
    ALAC = "alac"

@dataclass
class Track:
    id: int
    file_path: str
    filename: str
    title: str
    artist: str
    album: str
    duration_seconds: float
    track_type: str
    bitrate: Optional[int] = None
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    year: Optional[int] = None
    genre: Optional[str] = None
    play_count: int = 0
    has_cover: bool = False

@dataclass
class Artist:
    id: int
    name: str
    album_count: int = 0
    track_count: int = 0

@dataclass
class Album:
    id: int
    title: str
    artist_id: int
    artist_name: str
    year: Optional[int] = None
    genre: Optional[str] = None
    track_count: int = 0
    has_cover: bool = False

@dataclass
class Playlist:
    id: int
    name: str
    description: Optional[str] = None
    is_smart: bool = False
    track_ids: List[int] = field(default_factory=list)

@dataclass
class PlayerState:
    current_track: Optional[Track] = None
    is_playing: bool = False
    position_seconds: float = 0.0
    volume: int = 80
    target: str = "client"  # client | cube
    queue: List[Track] = field(default_factory=list)
    history: List[Track] = field(default_factory=list)

# ---------------------------------------------------------------------------
# In-Memory Store (SQLite integration later)
# ---------------------------------------------------------------------------

class MusicStore:
    """Хранилище музыкальной библиотеки"""

    def __init__(self):
        self.tracks: Dict[int, Track] = {}
        self.artists: Dict[int, Artist] = {}
        self.albums: Dict[int, Album] = {}
        self.playlists: Dict[int, Playlist] = {}
        self.next_track_id = 1
        self.next_artist_id = 1
        self.next_album_id = 1
        self.next_playlist_id = 1

    def add_track(self, track: Track) -> Track:
        track.id = self.next_track_id
        self.next_track_id += 1
        self.tracks[track.id] = track
        return track

    def get_track(self, track_id: int) -> Optional[Track]:
        return self.tracks.get(track_id)

    def get_tracks(self, **filters) -> List[Track]:
        result = list(self.tracks.values())

        if filters.get("artist"):
            result = [t for t in result if t.artist.lower() == filters["artist"].lower()]
        if filters.get("album"):
            result = [t for t in result if t.album.lower() == filters["album"].lower()]
        if filters.get("genre"):
            result = [t for t in result if t.genre and t.genre.lower() == filters["genre"].lower()]
        if filters.get("search"):
            search = filters["search"].lower()
            result = [t for t in result if search in t.title.lower() or search in t.artist.lower()]

        # Sorting
        sort_by = filters.get("sort", "title")
        reverse = filters.get("order", "asc") == "desc"

        if sort_by == "title":
            result.sort(key=lambda t: t.title, reverse=reverse)
        elif sort_by == "artist":
            result.sort(key=lambda t: t.artist, reverse=reverse)
        elif sort_by == "year":
            result.sort(key=lambda t: t.year or 0, reverse=reverse)
        elif sort_by == "duration":
            result.sort(key=lambda t: t.duration_seconds, reverse=reverse)
        elif sort_by == "play_count":
            result.sort(key=lambda t: t.play_count, reverse=reverse)

        # Pagination
        skip = filters.get("skip", 0)
        limit = filters.get("limit", 50)
        return result[skip:skip + limit]

    def get_total_tracks(self) -> int:
        return len(self.tracks)

    def get_artists(self) -> List[Artist]:
        return list(self.artarchs.values())

    def get_albums(self, **filters) -> List[Album]:
        result = list(self.albums.values())

        if filters.get("artist_id"):
            result = [a for a in result if a.artist_id == filters["artist_id"]]

        sort_by = filters.get("sort", "title")
        if sort_by == "title":
            result.sort(key=lambda a: a.title)
        elif sort_by == "year":
            result.sort(key=lambda a: a.year or 0)

        return result

    def add_playlist(self, playlist: Playlist) -> Playlist:
        playlist.id = self.next_playlist_id
        self.next_playlist_id += 1
        self.playlists[playlist.id] = playlist
        return playlist

store = MusicStore()
player_state = PlayerState()

# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------

class TrackCreate(BaseModel):
    file_path: str
    title: str
    artist: str
    album: str = "Unknown"
    duration_seconds: float
    track_type: TrackType
    bitrate: Optional[int] = None
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    year: Optional[int] = None
    genre: Optional[str] = None

class TrackUpdate(BaseModel):
    title: Optional[str] = None
    artist: Optional[str] = None
    album: Optional[str] = None
    genre: Optional[str] = None
    year: Optional[int] = None

class PlayRequest(BaseModel):
    track_id: int
    target: str = "client"  # client | cube

class PlaylistCreate(BaseModel):
    name: str
    description: Optional[str] = None
    is_smart: bool = False
    track_ids: List[int] = []

# ---------------------------------------------------------------------------
# Library Scanner
# ---------------------------------------------------------------------------

SUPPORTED_FORMATS = {".flac", ".wav", ".mp3", ".m4a", ".ogg", ".alac", ".aiff"}

class LibraryScanner:
    """Сканирование музыкальной библиотеки"""

    @staticmethod
    def scan_library(library_path: str) -> List[Track]:
        """Сканирование директории и возврат треков"""
        tracks = []
        lib_dir = Path(library_path)

        if not lib_dir.exists():
            logger.warning(f"Библиотека не найдена: {library_path}")
            return tracks

        for file_path in lib_dir.rglob("*"):
            if file_path.suffix.lower() not in SUPPORTED_FORMATS:
                continue
            if file_path.name.startswith("."):
                continue

            track = LibraryScanner._parse_file(file_path)
            if track:
                tracks.append(track)

        return tracks

    @staticmethod
    def _parse_file(file_path: Path) -> Optional[Track]:
        """Извлечение метаданных из файла"""
        try:
            # Попытка извлечения метаданных через mutagen
            try:
                from mutagen import File as MutagenFile
                audio = MutagenFile(str(file_path))
                if audio is None:
                    return None

                title = audio.get("TIT2", file_path.stem)
                artist = audio.get("TPE1", ["Unknown"])[0] if audio.get("TPE1") else "Unknown"
                album = audio.get("TALB", "Unknown")[0] if audio.get("TALB") else "Unknown"
                year_str = audio.get("TDRC", [""])[0] if audio.get("TDRC") else ""
                genre = audio.get("TCON", [""])[0] if audio.get("TCON") else ""
                duration = float(audio.info.length) if audio.info else 0
                bitrate = audio.info.bitrate // 1000 if audio.info else None
                sample_rate = audio.info.sample_rate if hasattr(audio.info, 'sample_rate') else None
                channels = audio.info.nchannels if hasattr(audio.info, 'nchannels') else None

            except ImportError:
                # Fallback — базовые данные из имени файла
                title = file_path.stem
                artist = "Unknown"
                album = "Unknown"
                duration = 0
                bitrate = None
                sample_rate = None
                channels = None
                year = None
                genre = None

            track_type = file_path.suffix.lower().replace(".", "")
            if track_type == "m4a":
                track_type = "aac"

            return Track(
                id=0,
                file_path=str(file_path),
                filename=file_path.name,
                title=title,
                artist=artist,
                album=album,
                duration_seconds=duration,
                track_type=track_type,
                bitrate=bitrate,
                sample_rate=sample_rate,
                channels=channels,
                year=int(year_str) if year_str and year_str.isdigit() else None,
                genre=genre or None,
            )

        except Exception as e:
            logger.error(f"Ошибка парсинга {file_path}: {e}")
            return None

# ---------------------------------------------------------------------------
# Player Control (MPV)
# ---------------------------------------------------------------------------

class PlayerController:
    """Управление локальным воспроизведением через MPV"""

    def __init__(self):
        self.mpv_process = None
        self.mpv_socket = "/tmp/mpv-cube-socket"

    async def play(self, track_path: str):
        """Запуск воспроизведения через MPV"""
        # Остановка предыдущего
        await self.stop()

        # Запуск MPV
        self.mpv_process = await asyncio.create_subprocess_exec(
            "mpv",
            "--no-video",
            "--audio-device=pulse",
            "--gapless=yes",
            "--audio-samplerate=no",
            "--audio-format=no",
            f"--input-ipc-server={self.mpv_socket}",
            track_path,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )

    async def pause(self):
        """Пауза"""
        await self._send_command(["cycle", "pause"])

    async def resume(self):
        """Возобновление"""
        await self._send_command(["set", "pause", "no"])

    async def stop(self):
        """Остановка"""
        if self.mpv_process:
            self.mpv_process.terminate()
            await self.mpv_process.wait()
            self.mpv_process = None

    async def seek(self, position: float):
        """Перемотка"""
        await self._send_command(["seek", position, "absolute"])

    async def set_volume(self, volume: int):
        """Установка громкости"""
        await self._send_command(["set", "volume", str(volume)])

    async def get_position(self) -> float:
        """Текущая позиция"""
        result = await self._send_command(["get_property", "time-pos"])
        return float(result.get("data", 0)) if result else 0

    async def _send_command(self, command: list) -> Optional[dict]:
        """Отправка команды MPV через IPC socket"""
        try:
            import socket
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect(self.mpv_socket)
            cmd_json = json.dumps(command) + "\n"
            sock.sendall(cmd_json.encode())
            response = sock.recv(4096)
            sock.close()
            return json.loads(response)
        except Exception as e:
            logger.debug(f"MPV command error: {e}")
            return None

player = PlayerController()

# ---------------------------------------------------------------------------
# Recommendations Engine
# ---------------------------------------------------------------------------

class RecommendationEngine:
    """Система рекомендаций на основе相似度 треков"""

    @staticmethod
    def get_similar_tracks(track_id: int, limit: int = 20) -> List[Track]:
        """Похожие треки (по артисту/жанру/альбому)"""
        track = store.get_track(track_id)
        if not track:
            return []

        # Простая相似度 на основе метаданных
        similar = []
        for t in store.get_tracks():
            if t.id == track_id:
                continue

            score = 0
            if t.artist == track.artist:
                score += 3
            if t.genre and track.genre and t.genre == track.genre:
                score += 2
            if t.album == track.album:
                score += 1

            if score > 0:
                similar.append((score, t))

        similar.sort(key=lambda x: x[0], reverse=True)
        return [t for _, t in similar[:limit]]

    @staticmethod
    def get_discovery(limit: int = 10) -> List[Track]:
        """Открытия — треки которые пользователь мало слушал"""
        tracks = store.get_tracks(limit=limit * 3, sort="play_count", order="asc")
        return tracks[:limit]

# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup():
    """Инициализация"""
    logger.info(f"Запуск {config.service_name}...")
    logger.info(f"Библиотека: {config.music_library_path}")

    # Сканирование библиотеки
    await scan_library()
    logger.info(f"Найдено треков: {store.get_total_tracks()}")

@app.post("/api/music/library/scan")
async def trigger_scan():
    """Запуск сканирования библиотеки"""
    tracks = await scan_library()
    return {
        "status": "ok",
        "scanned": len(tracks),
        "total": store.get_total_tracks(),
    }

async def scan_library() -> List[Track]:
    """Сканирование библиотеки"""
    tracks = LibraryScanner.scan_library(config.music_library_path)
    for track in tracks:
        store.add_track(track)
    return tracks

@app.get("/api/music/library/stats")
async def library_stats():
    """Статистика библиотеки"""
    return {
        "total_tracks": store.get_total_tracks(),
        "total_artists": len(store.artarchs),
        "total_albums": len(store.albums),
        "total_playlists": len(store.playlists),
    }

@app.get("/api/music/tracks")
async def list_tracks(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    artist: Optional[str] = None,
    album: Optional[str] = None,
    genre: Optional[str] = None,
    search: Optional[str] = None,
    sort: str = Query("title", regex="^(title|artist|album|year|duration|play_count)$"),
    order: str = Query("asc", regex="^(asc|desc)$"),
):
    """Список треков"""
    filters = {
        "skip": skip,
        "limit": limit,
        "artist": artist,
        "album": album,
        "genre": genre,
        "search": search,
        "sort": sort,
        "order": order,
    }

    tracks = store.get_tracks(**filters)

    return {
        "items": [
            {
                "id": t.id,
                "title": t.title,
                "artist": t.artist,
                "album": t.album,
                "duration_seconds": t.duration_seconds,
                "track_type": t.track_type,
                "year": t.year,
                "genre": t.genre,
                "play_count": t.play_count,
            }
            for t in tracks
        ],
        "total": store.get_total_tracks(),
        "skip": skip,
        "limit": limit,
    }

@app.get("/api/music/tracks/{track_id}")
async def get_track(track_id: int):
    """Детали трека"""
    track = store.get_track(track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Трек не найден")

    return {
        "id": track.id,
        "title": track.title,
        "artist": track.artist,
        "album": track.album,
        "duration_seconds": track.duration_seconds,
        "track_type": track.track_type,
        "bitrate": track.bitrate,
        "sample_rate": track.sample_rate,
        "channels": track.channels,
        "year": track.year,
        "genre": track.genre,
        "play_count": track.play_count,
    }

@app.get("/api/music/stream/{track_id}")
async def stream_track(track_id: int):
    """Bit-perfect стриминг трека"""
    track = store.get_track(track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Трек не найден")

    # Увеличение счётчика played
    track.play_count += 1

    file_path = Path(track.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Файл не найден")

    mime_types = {
        "flac": "audio/flac",
        "wav": "audio/wav",
        "mp3": "audio/mpeg",
        "aac": "audio/aac",
        "ogg": "audio/ogg",
        "alac": "audio/x-alac",
    }

    mime = mime_types.get(track.track_type, "application/octet-stream")

    return FileResponse(
        path=track.file_path,
        media_type=mime,
        filename=track.filename,
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "public, max-age=31536000",
        },
    )

@app.post("/api/music/play")
async def play_music(request: PlayRequest):
    """Воспроизведение трека"""
    track = store.get_track(request.track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Трек не найден")

    player_state.current_track = track
    player_state.target = request.target
    player_state.is_playing = True

    if request.target == "cube":
        # Локальное воспроизведение через MPV
        await player.play(track.file_path)
    # Для client — клиент сам стримит через /api/music/stream/{id}

    return {
        "status": "playing",
        "track": {
            "id": track.id,
            "title": track.title,
            "artist": track.artist,
        },
        "target": request.target,
    }

@app.post("/api/music/pause")
async def pause_music():
    """Пауза"""
    if player_state.target == "cube":
        await player.pause()
    player_state.is_playing = False
    return {"status": "paused"}

@app.post("/api/music/resume")
async def resume_music():
    """Возобновление"""
    if player_state.target == "cube":
        await player.resume()
    player_state.is_playing = True
    return {"status": "playing"}

@app.post("/api/music/next")
async def next_track():
    """Следующий трек"""
    if player_state.current_track:
        current_id = player_state.current_track.id
        all_tracks = store.get_tracks(skip=current_id, limit=1, sort="id")
        if all_tracks:
            next_track_obj = all_tracks[0]
            return await play_music(PlayRequest(track_id=next_track_obj.id, target=player_state.target))
    return {"status": "end_of_queue"}

@app.get("/api/music/recommendations/similar/{track_id}")
async def get_similar_tracks(track_id: int, limit: int = 20):
    """Похожие треки"""
    tracks = RecommendationEngine.get_similar_tracks(track_id, limit)
    return {
        "items": [
            {
                "id": t.id,
                "title": t.title,
                "artist": t.artist,
                "album": t.album,
            }
            for t in tracks
        ]
    }

@app.get("/api/music/recommendations/discovery")
async def get_discovery(limit: int = 10):
    """Открытия"""
    tracks = RecommendationEngine.get_discovery(limit)
    return {
        "items": [
            {
                "id": t.id,
                "title": t.title,
                "artist": t.artist,
            }
            for t in tracks
        ]
    }

@app.get("/api/music/player/state")
async def get_player_state():
    """Состояние плеера"""
    track_data = None
    if player_state.current_track:
        t = player_state.current_track
        track_data = {
            "id": t.id,
            "title": t.title,
            "artist": t.artist,
            "album": t.album,
            "duration_seconds": t.duration_seconds,
        }

    return {
        "current_track": track_data,
        "is_playing": player_state.is_playing,
        "position_seconds": player_state.position_seconds,
        "volume": player_state.volume,
        "target": player_state.target,
    }

@app.post("/api/music/volume")
async def set_volume(volume: int = Query(ge=0, le=100)):
    """Установка громкости"""
    player_state.volume = volume
    if player_state.target == "cube":
        await player.set_volume(volume)
    return {"status": "ok", "volume": volume}

@app.post("/api/music/library/analyze")
async def trigger_analysis():
    """Запуск анализа аудио-признаков (заглушка)"""
    return {
        "status": "ok",
        "message": "Анализ аудио-признаков будет реализован позже",
        "total_tracks": store.get_total_tracks(),
    }

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=config.port,
        reload=False,
    )
