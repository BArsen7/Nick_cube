# 🚀 Деплой Чудо-Куба

## 📋 Содержание
1. [Требования](#1-требования)
2. [Подготовка оборудования](#2-подготовка-оборудования)
3. [Установка Armbian](#3-установка-armbian)
4. [Первый запуск](#4-первый-запуск)
5. [Запуск install.sh](#5-запуск-installsh)
6. [Первая настройка](#6-первая-настройка)
7. [Проверка работы](#7-проверка-работы)
8. [Обслуживание](#8-обслуживание)
9. [Troubleshooting](#9-troubleshooting)
10. [Безопасность](#10-безопасность)

---

## 1. Требования

### Аппаратные
| Компонент | Минимум | Рекомендуемое |
|-----------|---------|---------------|
| **Плата** | Banana Pi M4 Zero | Banana Pi M4 Zero 4GB |
| **RAM** | 3 ГБ | 4 ГБ |
| **Хранилище** | SSD 256GB | SSD 1TB |
| **Аудио** | USB аудиокарта | USB 5.1 карта |
| **LED** | Матрица 8×8 WS2812 | Матрица 8×8 + level shifter |
| **Питание** | USB-хаб с питанием | Active hub 5V 6A+ |
| **Сеть** | Ethernet/Wi-Fi | Ethernet |

### Программные
- **OS:** Armbian (Debian Bookworm) для Banana Pi M4 Zero
- **Доступ:** SSH
- **Интернет:** для установки зависимостей

---

## 2. Подготовка оборудования

### 2.1. Сборка

```
Розетка 220V
    │
    ▼
БП 5V 6A (или PD 60W+)
    │
    ▼
USB-хаб с активным питанием
    │
    ├──▶ Banana Pi M4 Zero (через USB-C power)
    ├──▶ SSD 1TB (через USB-A)
    ├──▶ USB аудиокарта 5.1 (через USB-A)
    └──▶ RGB матрица 5V (через отдельный разъём хаба)
```

### 2.2. Подключение LED-матрицы

```
Banana Pi M4 Zero          Level Shifter           RGB матрица 8×8
┌──────────────┐          ┌──────────────┐         ┌──────────────┐
│          3V3 │          │          LV1 │◀──── GPIO1 (SPI MOSI, 3.3V)
│        GPIO1 │──[SPI]──▶│          HV1 │────▶ DIN матрицы (5V)
│           GND │─────────▶│          GND │──── GND (общий)
└──────────────┘          └──────────────┘
                               │
USB-хаб 5V ────────────────────┼──── VCC матрицы
GND (общий) ───────────────────┼──── GND матрицы
                               │
                          [330Ω] + [470μF]
```

**Компоненты:**
- Level shifter 3.3V→5V (TXS0108E или аналог)
- Резистор 330Ω на DIN линии
- Конденсатор 470μF между VCC и GND матрицы
- Короткие провода (< 20 см)

### 2.3. Проверка перед включением

```bash
# 1. Проверить напряжение на VCC матрицы: должно быть 5V
# 2. Проверить отсутствие КЗ между VCC и GND (мультиметром)
# 3. Проверить сигнал на DIN (~3.3V в покое)
# 4. Убедиться в хорошем питании (активный USB-хаб!)
```

---

## 3. Установка Armbian

### 3.1. Скачать образ

```bash
# Сайт: https://www.armbian.com/bananapi-m4-zero/
# Выбрать:
#   - Версия: Bookworm (Debian 12)
#   - Вариант: Server (без GUI — экономит RAM)
#   - Скачать .img.xz
```

### 3.2. Записать на microSD

```bash
# Linux/macOS
unzip Armbian_*.img.xz
sudo dd if=Armbian_*.img of=/dev/sdX bs=4M status=progress
sync

# Или использовать Balena Etcher (GUI)
```

### 3.3. Первая загрузка

```bash
# 1. Вставить microSD в Banana Pi
# 2. Подключить Ethernet
# 3. Подать питание (БЕЗ SSD и периферии)
# 4. Подождать 1-2 минуты до полной загрузки
```

### 3.4. Найти IP адреса

```bash
# Через роутер или:
nmap -sn 192.168.1.0/24 | grep -i banana

# Или через avahi:
avahi-browse -a | grep armbian
```

### 3.5. SSH вход

```bash
# Первый вход
ssh root@<IP>
# Пароль: 1234

# Первоначальная настройка (интерактивный мастер):
# - Сменить пароль root
# - Создать пользователя 'pi'
# - Настроить locale (ru_RU.UTF-8)
# - Настроить timezone (Europe/Moscow)
```

---

## 4. Первый запуск

### 4.1. Базовое обновление

```bash
# Обновить систему
sudo apt update && sudo apt upgrade -y

# Установить базовые утилиты
sudo apt install -y git curl wget htop tmux vim

# Перезагрузка
sudo reboot
```

### 4.2. Подготовка к install.sh

```bash
# Подключиться как root
ssh root@<IP>

# Создать пользователя pi (если не создано в мастерe)
sudo useradd -m -s /bin/bash pi
echo "pi:cube123" | sudo chpasswd
echo "pi ALL=(ALL) NOPASSWD:ALL" | sudo tee /etc/sudoers.d/pi

# Добавить в группу docker (понадобится позже)
sudo groupadd docker
```

---

## 5. Запуск install.sh

### 5.1. Клонирование репозитория

```bash
# Способ 1: через SSH
git clone git@github.com:your-org/nick-cube.git
cd nick-cube

# Способ 2: через HTTPS
git clone https://github.com/your-org/nick-cube.git
cd nick-cube

# Способ 3: скопировать файлы вручную
# scp -r /path/to/nick-cube pi@cube:/home/pi/
```

### 5.2. Запуск

```bash
# Сделать скрипт исполняемым
chmod +x install.sh

# Запустить от root
sudo bash install.sh
```

### 5.3. Сценарий установки

Скрипт автоматически:
1. ✅ Обновит систему
2. ✅ Создаст пользователя `pi`
3. ✅ Настроит SSD и swap
4. ✅ Установит Docker + Docker Compose
5. ✅ Настроит PipeWire (Hi-Fi аудио)
6. ✅ Настроит Bluetooth A2DP Sink
7. ✅ Включит SPI для LED-матрицы
8. ⚠️ **Попросит перезагрузку** (для SPI)
9. ✅ Скопирует код сервисов
10. ✅ Введёт ссылки на внешние репозитории
11. ✅ Запустит все сервисы

### 5.4. Перезагрузка после SPI

```bash
# Скрипт запросит перезагрузку
sudo reboot

# После перезагрузки подключиться
ssh pi@cube.local
# или
ssh pi@<IP>
```

### 5.5. Ввод ссылок на репозитории

```bash
# Скрипт спросит ссылки на внешние репозитории:
# kontent-zavod repo: https://github.com/BArsen7/kontent-zavod.git
# photosite repo: https://github.com/BArsen7/photosite.git

# Или ввести позже вручную
```

---

## 6. Первая настройка

### 6.1. Вход в Dashboard

```bash
# Открыть в браузере:
# http://cube.local/  (через mDNS)
# или
# http://<IP-куба>/
```

**Учетные данные:**
- Логин: `admin`
- Пароль: `cube123`

### 6.2. Смена пароля

```bash
# Через API
curl -X POST http://localhost:80/api/users/change-password \
  -H "Content-Type: application/json" \
  -d '{"old_password": "cube123", "new_password": "new_secure_password"}'
```

### 6.3. Настройка Bluetooth

```bash
# Включить видимость
bluetoothctl discoverable on
bluetoothctl pairable on

# Сопряжение с телефоном
bluetoothctl scan on
# Найти MAC телефона
bluetoothctl pair <MAC>
bluetoothctl trust <MAC>
bluetoothctl connect <MAC>

# Проверить
bluetoothctl devices Connected
```

### 6.4. Настройка LED

```bash
# Проверить матрицу
curl -X POST http://localhost:8005/api/led/set \
  -H "Content-Type: application/json" \
  -d '{"effect": "boot", "brightness": 50}'

# Должен появиться радужный градиент
```

### 6.5. Загрузка музыки

```bash
# Скопировать музыку на SSD
mkdir -p /mnt/ssd/data/music_library
cp /path/to/music/*.flac /mnt/ssd/data/music_library/

# Пересканировать библиотеку
curl -X POST http://localhost:8001/api/music/library/scan
```

---

## 7. Проверка работы

### 7.1. Проверка Docker

```bash
# Все контейнеры
docker ps

# Должны быть запущены:
# - dashboard
# - ai-core, ollama
# - music-core
# - calendar-core
# - iot-core
# - led-core
# - kontent-zavod-app (если установлен)
# - photosite-web (если установлен)
```

### 7.2. Проверка портов

```bash
# 80 - Dashboard
# 8000 - Kontent-zavod
# 8001 - Music-core
# 8002 - AI-core
# 8003 - Calendar-core
# 8004 - IoT-core
# 8005 - LED-core
# 8080 - Photosite
# 11434 - Ollama
```

### 7.3. API проверки

```bash
# Dashboard
curl -s http://localhost:80/api/system/status | python3 -m json.tool

# AI
curl -s http://localhost:8002/api/status | python3 -m json.tool

# Music
curl -s http://localhost:8001/api/music/library/stats | python3 -m json.tool

# Calendar
curl -s http://localhost:8003/api/stats/overview | python3 -m json.tool

# IoT
curl -s http://localhost:8004/api/stats/overview | python3 -m json.tool

# LED
curl -s http://localhost:8005/api/led/status | python3 -m json.tool
```

### 7.4. Функциональные тесты

```bash
# 1. AI-чат
curl -X POST http://localhost:8002/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Привет, как дела?"}'

# 2. Музыка
curl -X POST http://localhost:8001/api/music/play \
  -H "Content-Type: application/json" \
  -d '{"track_id": 1, "target": "cube"}'

# 3. Календарь
curl -X POST http://localhost:8003/api/events \
  -H "Content-Type: application/json" \
  -d '{"title": "Тест", "start_time": "2026-11-14T15:00:00", "duration_minutes": 60}'

# 4. LED
curl -X POST http://localhost:8005/api/led/set \
  -H "Content-Type: application/json" \
  -d '{"effect": "idle", "brightness": 80}'
```

### 7.5. Health check скрипт

```bash
# Использовать встроенный скрипт
/mnt/ssd/scripts/healthcheck.sh

# Или самостоятельно:
for port in 80 8000 8001 8002 8003 8004 8005 8080 11434; do
    if curl -s -o /dev/null -w "%{http_code}" "http://localhost:$port/" | grep -q "200"; then
        echo "✓ Порт $port: OK"
    else
        echo "✗ Порт $port: FAIL"
    fi
done
```

---

## 8. Обслуживание

### 8.1. Обновление сервисов

```bash
# Обновить один сервис
cd /mnt/ssd/projects/dashboard/ai-core
docker compose pull
docker compose up -d --build

# Обновить все сервисы
cd /mnt/ssd
for dir in projects/dashboard/*/; do
    if [[ -f "$dir/docker-compose.yml" ]]; then
        cd "$dir"
        docker compose pull
        docker compose up -d --build
        cd /mnt/ssd
    fi
done
```

### 8.2. Логи

```bash
# Логи конкретного сервиса
docker logs -f ai-core --tail 100

# Логи всех сервисов
docker compose -f /mnt/ssd/projects/dashboard/ai-core/docker-compose.yml logs -f

# Системные логи
journalctl -u docker -f
```

### 8.3. Бэкап

```bash
# Ручной бэкап
/mnt/ssd/scripts/backup.sh

# Автоматический — каждый день в 3:00
# Настроен в crontab:
crontab -l
# 0 3 * * * /mnt/ssd/scripts/backup.sh

# Проверить бэкапы
ls -la /mnt/ssd/backups/daily/
```

### 8.4. Очистка

```bash
# Docker
docker system prune -a --volumes

# Логи
find /mnt/ssd/logs -name "*.log" -mtime +30 -delete

# Старые бэкапы
find /mnt/ssd/backups -type f -mtime +30 -delete

# неиспользуемые образы
docker image prune -a
```

### 8.5. Мониторинг

```bash
# CPU/RAM через htop
htop

# Температура
cat /sys/class/thermal/thermal_zone0/temp | awk '{print $1/1000 "°C"}'

# Дисковое пространство
df -h /mnt/ssd

# Сеть
nmap -sn 192.168.1.0/24
```

---

## 9. Troubleshooting

### 9.1. Сервис не стартует

```bash
# Проверить логи
docker logs <container> --tail 100

# Перезапустить
docker restart <container>

# Удалить и создать заново
docker compose down
docker compose up -d --build
```

### 9.2. LED-матрица не работает

```bash
# Проверить SPI
ls -l /dev/spidev0.0

# Если нет — включить
echo "spidev" | sudo tee -a /etc/modules
sudo reboot

# Проверить права
sudo usermod -aG gpio pi
sudo reboot
```

### 9.3. Нет звука

```bash
# Проверить PipeWire
pw-cli info 0

# Проверить устройства
wpctl status

# Установить устройство по умолчанию
wpctl set-default <ID>

# Проверить MPV
mpv --audio-device=pulse /tmp/test.wav
```

### 9.4. Ошибка Docker

```bash
# Проверить группу
groups pi | grep docker

# Перелогиниться
newgrp docker

# Проверить
docker run --rm hello-world

# Очистить Docker
docker system prune -a --volumes
```

### 9.5. Высокая нагрузка CPU

```bash
# Проверить процессы
htop

# Перезапустить нагруженный сервис
docker restart <container>

# Проверить Ollama
docker exec ollama ollama list

# Перезапустить Ollama
docker restart ollama
docker compose exec ollama ollama pull qwen2.5:1.5b-instruct-q4_K_M
```

### 9.6. Нет подключения к интернету

```bash
# Проверить сеть
ping 8.8.8.8
ping google.com

# Перезапустить сеть
sudo nmcli connection up <connection-name>

# Проверить DNS
cat /etc/resolv.conf
```

### 9.7. Проблемы с SSD

```bash
# Проверить монтирование
mount | grep ssd

# Проверить TRIM
sudo fstrim -v /mnt/ssd

# Проверить SMART
sudo smartctl -a /dev/sda
```

### 9.8. Проблемы с Bluetooth

```bash
# Проверить статус
bluetoothctl show

# Перезапустить
sudo systemctl restart bluetooth

# Включить
bluetoothctl power on
bluetoothctl discoverable on
```

### 9.9. Матрица мерцает

```bash
# Проверить SPI скорость
# В docker-compose.yml led-core:
# spidev.max_speed_hz = 2400000

# Проверить питание матрицы (должно быть стабильное 5V)
# Проверить level shifter
```

### 9.10. Не хватает памяти

```bash
# Проверить использование
free -h

# Остановить ненужные сервисы
docker stop <container>

# Увеличить swap
sudo fallocate -l 4G /mnt/ssd/swap/swapfile
sudo mkswap /mnt/ssd/swap/swapfile
sudo swapon /mnt/ssd/swap/swapfile

# Очистить Docker
docker system prune -a --volumes
```

---

## 10. Безопасность

### 10.1. Смена паролей

```bash
# Dashboard
curl -X POST http://localhost:80/api/users/change-password \
  -H "Content-Type: application/json" \
  -d '{"old_password": "cube123", "new_password": "new_secure_password"}'

# SSH
sudo passwd pi
```

### 10.2. Firewall

```bash
# Разрешить только нужные порты
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # Dashboard
sudo ufw allow 443/tcp   # HTTPS (опционально)
sudo ufw enable
sudo ufw status
```

### 10.3. SSH ключи

```bash
# На ноутбуке
ssh-keygen -t ed25519 -C "pi@cube"

# На кубе
ssh-copy-id pi@cube.local

# Отключить парольный вход
sudo nano /etc/ssh/sshd_config
# PasswordAuthentication no
sudo systemctl restart sshd
```

### 10.4. Регулярные обновления

```bash
# Настроить автоматические обновления
sudo apt install -y unattended-upgrades
sudo dpkg-reconfigure -f noninteractive unattended-upgrades

# Проверить
sudo unattended-upgrade --dry-run -v
```

---

## 📁 Полезные пути

```
/mnt/ssd/projects/          # Код сервисов
/mnt/ssd/data/              # Данные (музыка, фото)
/mnt/ssd/db/                # Базы данных
/mnt/ssd/backups/           # Бэкапы
/mnt/ssd/logs/              # Логи
/home/pi/.config/           # Конфиги PipeWire, MPV, Bluetooth
/etc/cube/config.env        # Конфигурация куба
```

---

## 🔗 Документация

- `README.md` — общая архитектура
- `INSTALL.md` — подробная установка
- `SETUP.md` — быстрый старт
- `TESTING.md` — тестирование
- `SPEC_*.md` — спецификации сервисов
- `PROJECT_README.md` — полная документация проекта

---

## 🆘 Поддержка

При возникновении проблем:
1. Проверьте логи сервисов (`docker logs`)
2. Запустите healthcheck (`/mnt/ssd/scripts/healthcheck.sh`)
3. Убедитесь, что все зависимости установлены
4. Проверьте подключение к интернету
5. Перезагрузите куб (`sudo reboot`)

**Контакты:** [ваш email/github]

---

**Успешного деплоя! 🧊**
