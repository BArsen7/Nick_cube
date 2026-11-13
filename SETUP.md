# 🧊 Чудо-Куб — Установка

## 📋 Содержание
1. [Быстрый старт](#1-быстрый-старт)
2. [Установка](#2-установка)
3. [Проверка](#3-проверка)
4. [Обслуживание](#4-обслуживание)
5. [Устранение проблем](#5-устранение-проблем)

---

## 1. Быстрый старт

**Требования:**
- Banana Pi M4 Zero (ARM64)
- SSD 1TB
- USB аудиокарта 5.1
- RGB LED матрица 8×8 WS2812
- Активный USB-хаб с питанием

**Установка одной командой:**
```bash
sudo bash install.sh
```

---

## 2. Установка

### 2.1. Предварительная подготовка

1. Запишите Armbian на microSD:
```bash
# Скачать образ для Banana Pi M4 Zero
# https://www.armbian.com/bananapi-m4-zero/
# Записать:
sudo dd if=Armbian_*.img of=/dev/sdX bs=4M status=progress
```

2. Подключите Banana Pi:
- Ethernet
- Питание (без SSD и периферии)
- SSH: `ssh root@<IP>` (пароль: 1234)

3. Обновите систему:
```bash
apt update && apt upgrade -y
apt install -y git curl wget
```

### 2.2. Запуск install.sh

```bash
# Клонировать репозиторий
git clone <ваш-репозиторий>
cd Nick-cube

# Запустить установку
sudo bash install.sh
```

Скрипт автоматически:
- Обновит систему
- Создаст пользователя `pi`
- Настроит SSD и swap
- Установит Docker, PipeWire, Bluetooth
- Настроит SPI для LED-матрицы
- Склонирует внешние репозитории
- Запустит все сервисы

---

## 3. Проверка

### 3.1. Проверка сервисов

```bash
# Все контейнеры
docker ps

# Доступ к Dashboard
curl http://localhost/
curl http://localhost:8002/api/status  # AI
curl http://localhost:8001/api/music/library/stats  # Music
curl http://localhost:8005/api/led/status  # LED
```

### 3.2. Доступ из браузера

```
http://cube.local/  # или http://<IP-куба>/
```

**Логин:** admin  
**Пароль:** cube123

---

## 4. Обслуживание

### 4.1. Обновление сервисов

```bash
cd /mnt/ssd/projects/dashboard/ai-core
docker compose pull && docker compose up -d --build

# Или все сразу
cd /mnt/ssd
for dir in dashboard/*/; do
    if [[ -f "$dir/docker-compose.yml" ]]; then
        cd "$dir"
        docker compose pull && docker compose up -d --build
        cd /mnt/ssd
    fi
done
```

### 4.2. Логи

```bash
docker logs -f ai-core --tail 100
docker logs -f dashboard --tail 100
```

### 4.3. Бэкап

```bash
# Ручной бэкап
/mnt/ssd/scripts/backup.sh

# Бэкап БД
sqlite3 /mnt/ssd/db/calendar.db ".backup /mnt/ssd/backups/calendar_backup.db"
```

### 4.4. Обновление системы

```bash
apt update && apt upgrade -y
docker system prune -a --volumes  # Очистка
```

---

## 5. Устранение проблем

### 5.1. Сервис не стартует

```bash
# Проверить логи
docker logs <container-name> --tail 50

# Перезапустить
docker restart <container-name>
```

### 5.2. LED-матрица не работает

```bash
# Проверить SPI
ls -l /dev/spidev0.0

# Включить если отключён
echo "spidev" | sudo tee -a /etc/modules
```

### 5.3. Нет звука

```bash
# Проверить PipeWire
pw-cli info 0

# Проверить устройства
wpctl status

# Установить по умолчанию
wpctl set-default <ID>
```

### 5.4. Ошибка Docker

```bash
# Проверить группу
groups pi | grep docker

# Перелогиниться
newgrp docker

# Проверить
docker run --rm hello-world
```

---

## Структура проекта

```
/mnt/ssd/projects/
├── dashboard/
│   ├── ai-core/          # AI-ассистент
│   ├── music-core/       # Музыкальный сервер
│   ├── calendar-core/    # Календарь
│   ├── iot-core/         # IoT-контроллер
│   ├── led-core/         # LED-контроллер
│   ├── dashboard-core/   # Dashboard
│   └── services.yaml     # Конфигурация сервисов
├── shared/
│   └── ollama/           # Общий LLM-сервис
├── kontent-zavod/        # Контент-завод (внешний)
└── photosite/            # Фото-портфолио (внешний)
```

---

## Порты сервисов

| Сервис | Порт | Описание |
|--------|------|----------|
| Dashboard | 80 | Веб-интерфейс |
| AI | 8002 | Голосовой ассистент |
| Music | 8001 | Музыкальный сервер |
| Calendar | 8003 | Календарь |
| IoT | 8004 | IoT-контроллер |
| LED | 8005 | LED-контроллер |
| Ollama | 11434 | LLM-сервис |
| Kontent | 8000 | Контент-завод |
| Photosite | 8080 | Портфолио |

---

## Связанные документы

- `README.md` — общая архитектура
- `SPEC_AI.md` — спецификация AI-ассистента
- `SPEC_MUSIC.md` — спецификация музыкального сервера
- `SPEC_CALENDAR.md` — спецификация календаря
- `SPEC_IOT.md` — спецификация IoT-контроллера
- `SPEC_LED.md` — спецификация LED-матрицы
- `SPEC_DASHBOARD.md` — спецификация Dashboard
- `SPEC_AUDIO.md` — спецификация аудио-подсистемы
