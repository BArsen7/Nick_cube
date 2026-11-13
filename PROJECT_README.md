# 🧊 Чудо-Куб — Edge Server на Banana Pi M4 Zero

## 📋 Содержание
1. [Обзор](#1-обзор)
2. [Быстрый старт](#2-быстрый-старт)
3. [Установка](#3-установка)
4. [Архитектура](#4-архитектура)
5. [Сервисы](#5-сервисы)
6. [API Endpoints](#6-api-endpoints)
7. [Обслуживание](#7-обслуживание)
8. [Устранение проблем](#8-устранение-проблем)

---

## 1. Обзор

**Чудо-Куб** — автономный edge-сервер с локальным AI-ассистентом, музыкальным сервером, календарём, IoT-контроллером и LED-подсветкой.

### Ключевые принципы
- ✅ Полная автономность (без облаков)
- ✅ Локальный AI (Ollama + Vosk + Silero)
- ✅ Hi-Fi аудио (PipeWire + MPV)
- ✅ Единый веб-интерфейс (Dashboard)

### Целевая аудитория
Владелец-разработчик (CEO/инженер), использующий систему как:
- Рабочий инструмент для управления контентом и IoT
- Демонстрационный стенд для питча Open Executive
- Пет-проект для full-stack разработки

---

## 2. Быстрый старт

**Требования:**
- Banana Pi M4 Zero (ARM64, 4GB RAM)
- SSD 1TB
- USB аудиокарта 5.1
- RGB LED матрица 8×8 WS2812
- Активный USB-хаб с питанием

**Установка одной командой:**
```bash
sudo bash install.sh
```

---

## 3. Установка

### 3.1. Предварительная подготовка

```bash
# 1. Записать Armbian на microSD
sudo dd if=Armbian_*.img of=/dev/sdX bs=4M status=progress

# 2. Подключить Banana Pi
#    - Ethernet
#    - Питание

# 3. SSH
ssh root@<IP>  # пароль: 1234

# 4. Обновить систему
apt update && apt upgrade -y
apt install -y git curl wget
```

### 3.2. Запуск install.sh

```bash
# Клонировать репозиторий
git clone <ваш-репозиторий>
cd Nick-cube

# Запустить установку
sudo bash install.sh
```

### 3.3. Первый вход

```
URL: http://cube.local/  или  http://<IP>/
Логин: admin
Пароль: cube123
```

---

## 4. Архитектура

```
┌─────────────────────────────────────────────────────┐
│              Banana Pi M4 Zero                        │
│                                                       │
│  ┌───────────────────────────────────────────────┐  │
│  │         Docker Engine + cube-net               │  │
│  │                                               │  │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐   │  │
│  │  │ ai-core  │  │music-core│  │calendar  │   │  │
│  │  │ :8002    │  │ :8001    │  │  :8003   │   │  │
│  │  └──────────┘  └──────────┘  └──────────┘   │  │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐   │  │
│  │  │ iot-core │  │ led-core │  │ dashboard│   │  │
│  │  │ :8004    │  │ :8005    │  │   :80    │   │  │
│  │  └──────────┘  └──────────┘  └──────────┘   │  │
│  │  ┌──────────┐                                │  │
│  │  │ ollama   │                                │  │
│  │  │ :11434   │                                │  │
│  │  └──────────┘                                │  │
│  └───────────────────────────────────────────────┘  │
│                                                       │
│  USB Audio 5.1 ←→ PipeWire ←→ MPV / TTS             │
│  SPI MOSI ←→ WS2812 8×8 Matrix                      │
│  SSD 1TB ←→ /mnt/ssd                                 │
└─────────────────────────────────────────────────────┘
```

---

## 5. Сервисы

| Сервис | Порт | Описание | Репо |
|--------|------|----------|------|
| Dashboard | 80 | Центр управления | [dashboard-core](projects/dashboard-core/) |
| AI Ассистент | 8002 | Голосовой ИИ | [ai-core](projects/ai-core/) |
| Музыка | 8001 | Hi-Fi сервер | [music-core](projects/music-core/) |
| Календарь | 8003 | NLP календарь | [calendar-core](projects/calendar-core/) |
| IoT | 8004 | IoT-контроллер | [iot-core](projects/iot-core/) |
| LED | 8005 | LED-контроллер | [led-core](projects/led-core/) |
| Ollama | 11434 | LLM-сервис | [shared-ollama](shared-ollama/) |

### Внешние сервисы (склонировать отдельно)
- **Контент-завод:** `https://github.com/BArsen7/kontent-zavod.git`
- **Фото-портфолио:** `https://github.com/BArsen7/photosite.git`

---

## 6. API Endpoints

### AI Ассистент (`:8002`)
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/api/status` | Статус AI |
| POST | `/api/chat` | Отправить сообщение |
| POST | `/api/function/call` | Вызов функции |
| WS | `/ws/chat` | WebSocket чат |

### Музыка (`:8001`)
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/api/music/library/stats` | Статистика |
| GET | `/api/music/tracks` | Список треков |
| GET | `/api/music/stream/{id}` | Bit-perfect стриминг |
| POST | `/api/music/play` | Воспроизведение |

### Календарь (`:8003`)
| Метод | Endpoint | Описание |
|-------|----------|----------|
| POST | `/api/events` | Создать событие |
| POST | `/api/events/nlp` | NLP-создание |
| GET | `/api/events` | Список событий |

### IoT (`:8004`)
| Метод | Endpoint | Описание |
|-------|----------|----------|
| POST | `/api/devices` | Создать устройство |
| GET | `/api/devices` | Список устройств |
| POST | `/api/scenes/{id}/execute` | Выполнить сцену |

### LED (`:8005`)
| Метод | Endpoint | Описание |
|-------|----------|----------|
| POST | `/api/led/set` | Установить эффект |
| GET | `/api/led/effects` | Список эффектов |

### Dashboard (`:80`)
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/` | Главная страница |
| GET | `/api/system/status` | Статус системы |
| POST | `/api/services/{slug}/start` | Запустить сервис |

---

## 7. Обслуживание

### 7.1. Обновление сервисов

```bash
cd /mnt/ssd/projects/dashboard/ai-core
docker compose pull && docker compose up -d --build
```

### 7.2. Логи

```bash
docker logs -f ai-core --tail 100
```

### 7.3. Бэкап

```bash
/mnt/ssd/scripts/backup.sh
```

---

## 8. Устранение проблем

### Сервис не стартует
```bash
docker logs <container> --tail 50
docker restart <container>
```

### LED-матрица не работает
```bash
ls -l /dev/spidev0.0
```

### Нет звука
```bash
wpctl status
wpctl set-default <ID>
```

---

## 📚 Документация

- `README.md` — эта документация
- `SETUP.md` — подробная инструкция по установке
- `INSTALL.md` — пошаговая установка
- `SPEC_AI.md` — AI-ассистент
- `SPEC_MUSIC.md` — Музыкальный сервер
- `SPEC_CALENDAR.md` — Календарь
- `SPEC_IOT.md` — IoT-контроллер
- `SPEC_LED.md` — LED-контроллер
- `SPEC_DASHBOARD.md` — Dashboard
- `SPEC_AUDIO.md` — Аудио-подсистема

---

## 📁 Структура проекта

```
Nick-cube/
├── install.sh           # Установочный скрипт
├── README.md            # Эта документация
├── SETUP.md             # Быстрый старт
├── shared-ollama/       # Ollama compose
└── projects/
    ├── ai-core/         # AI-ассистент
    ├── music-core/      # Музыкальный сервер
    ├── calendar-core/   # Календарь
    ├── iot-core/        # IoT-контроллер
    ├── led-core/        # LED-контроллер
    ├── dashboard-core/  # Dashboard
    └── dashboard/       # services.yaml
```

---

## 📝 License

MIT

---

## 🤝 Contributing

Это pet-проект. Pull requests welcome!
