# Музыкальный Сервер (music-core)

## Описание
Hi-Fi музыкальный сервер с bit-perfect стримингом и рекомендациями.

## Компоненты
- **Сканер библиотеки:** watchdog + mutagen
- **Плеер:** MPV (локально), HTTP стриминг (клиент)
- **Рекомендации:** cosine similarity (music-core)

## API Endpoints
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/` | Статус |
| GET | `/api/music/library/stats` | Статистика библиотеки |
| POST | `/api/music/library/scan` | Сканировать библиотеку |
| GET | `/api/music/tracks` | Список треков |
| GET | `/api/music/tracks/{id}` | Детали трека |
| GET | `/api/music/stream/{id}` | Bit-perfect стриминг |
| POST | `/api/music/play` | Воспроизведение |
| POST | `/api/music/pause` | Пауза |
| POST | `/api/music/resume` | Возобновление |
| POST | `/api/music/next` | Следующий трек |
| GET | `/api/music/recommendations/similar/{id}` | Похожие треки |
| GET | `/api/music/recommendations/discovery` | Открытия |
| GET | `/api/music/player/state` | Состояние плеера |
| POST | `/api/music/volume` | Установка громкости |

## Поддерживаемые форматы
FLAC, WAV, MP3, AAC, OGG, ALAC, AIFF

## Запуск
```bash
docker compose up -d
```

## Порт
8001
