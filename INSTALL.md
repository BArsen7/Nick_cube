# 🛠️ INSTALL.md — Пошаговая инструкция по установке и настройке Чудо-Куба

## 📋 Содержание
1. [Требования к оборудованию](#1-требования-к-оборудованию)
2. [Подготовка Banana Pi](#2-подготовка-banana-pi)
3. [Настройка SSD и хранилища](#3-настройка-ssd-и-хранилища)
4. [Решение проблем с питанием USB-OTG](#4-решение-проблем-с-питанием-usb-otg)
5. [Базовая настройка ОС](#5-базовая-настройка-ос)
6. [Установка Docker](#6-установка-docker)
7. [Настройка PipeWire и аудио](#7-настройка-pipewire-и-аудио)
8. [Настройка Bluetooth A2DP Sink](#8-настройка-bluetooth-a2dp-sink)
9. [Включение SPI для LED-матрицы](#9-включение-spi-для-led-матрицы)
10. [Подключение RGB-матрицы](#10-подключение-rgb-матрицы)
11. [Подготовка файловой структуры](#11-подготовка-файловой-структуры)
12. [Развёртывание photosite](#12-развёртывание-photosite)
13. [Развёртывание kontent-zavod](#13-развёртывание-kontent-zavod)
14. [Развёртывание новых сервисов](#14-развёртывание-новых-сервисов)
15. [Развёртывание Dashboard](#15-развёртывание-dashboard)
16. [Первый запуск и проверка](#16-первый-запуск-и-проверка)
17. [Настройка mDNS (cube.local)](#17-настройка-mdns-cubelocal)
18. [Резервное копирование](#18-резервное-копирование)
19. [Мониторинг и обслуживание](#19-мониторинг-и-обслуживание)
20. [Типовые проблемы и решения](#20-типовые-проблемы-и-решения)
21. [Чек-лист готовности](#21-чек-лист-готовности)

---

## 1. Требования к оборудованию

### 1.1. Обязательные компоненты

| Компонент | Минимальные требования | Рекомендуемые |
|-----------|------------------------|---------------|
| **Одноплатник** | Banana Pi M4 Zero (4 GB RAM) | Banana Pi M4 Zero (4 GB RAM) |
| **microSD** | 16 GB, Class 10 | 32 GB Samsung EVO |
| **SSD** | 1 TB SATA/NVMe | Samsung 870 EVO 1 TB |
| **USB-хаб** | Активный, ≥ 4 порта | Hub с PD 60W+ |
| **USB аудиокарта** | 5.1 канал, USB 2.0+ | Creative Sound Blaster X3 |
| **RGB матрица** | 8×8 WS2812B, 5V | Любая 8×8 WS2812B |
| **Level shifter** | 4-канальный, 3.3V→5V | TXS0108E или аналог |
| **Колонки** | Активные, 5.1 или стерео | Logitech Z906 |
| **Микрофон** | USB | Fifine K669 |
| **Питание** | 5V 4A+ (через хаб) | БП 5V 6A с PD |

### 1.2. Дополнительные компоненты

- Ethernet-кабель (для стабильной сети) или Wi-Fi адаптер
- Радиатор + вентилятор для Banana Pi
- Конденсатор 470 мкФ 10V (для матрицы)
- Резистор 330 Ом (для DIN линии)
- Провода M-F для подключения матрицы

### 1.3. Программные требования

- Образ Armbian (Debian Bookworm или Ubuntu Jammy) для Banana Pi M4 Zero
- Ноутбук/ПК для первичной настройки
- Кардридер для microSD
- SSH-клиент (например, Termius, PuTTY)

---

## 2. Подготовка Banana Pi

### 2.1. Запись образа Armbian

```bash
# На ноутбуке/ПК
# 1. Скачать образ Armbian для Banana Pi M4 Zero
#    https://www.armbian.com/bananapi-m4-zero/
#    Выбрать: "Bookworm" (Debian 12) или "Jammy" (Ubuntu 22.04)
#    Вариант: "Server" (без GUI) — экономит RAM

# 2. Записать на microSD (Linux/macOS)
sudo dd if=Armbian_*.img of=/dev/sdX bs=4M status=progress
sync

# Или использовать Balena Etcher (кроссплатформенный GUI)
```

### 2.2. Первый запуск

```bash
# 1. Вставить microSD в Banana Pi
# 2. Подключить Ethernet
# 3. Подключить питание (пока БЕЗ SSD и периферии)
# 4. Дождаться загрузки (~1 минута)

# 5. Найти IP платы (через роутер или nmap)
nmap -sn 192.168.1.0/24 | grep banana

# 6. Подключиться по SSH (первый вход)
ssh root@<ip-адрес>
# Пароль: 1234

# 7. Первоначальная настройка (интерактивный мастер)
# - Сменить пароль root
# - Создать обычного пользователя (например, 'pi')
# - Выбрать shell (bash)
# - Настроить locale (ru_RU.UTF-8)
# - Настроить часовой пояс (Europe/Moscow)
```

### 2.3. Базовое обновление

```bash
# Обновление системы
sudo apt update && sudo apt upgrade -y

# Установка базовых утилит
sudo apt install -y \
    git \
    curl \
    wget \
    htop \
    iotop \
    ncdu \
    tmux \
    vim \
    net-tools \
    usbutils \
    pciutils \
    lsb-release \
    python3 \
    python3-pip \
    python3-venv

# Перезагрузка
sudo reboot
```

---

## 3. Настройка SSD и хранилища

### 3.1. Подключение SSD

```bash
# 1. Выключить Banana Pi
sudo shutdown now

# 2. Подключить SSD через USB-OTG хаб
# 3. Включить питание

# 4. Проверить, что SSD виден
lsblk
# Должен появиться /dev/sda (или sdb)

# 5. Посмотреть информацию о диске
sudo fdisk -l /dev/sda
```

### 3.2. Форматирование SSD (если новый)

```bash
# ВНИМАНИЕ: Все данные на SSD будут удалены!

# Создать раздел
sudo fdisk /dev/sda
# Команды: n (новый) → p (primary) → 1 → Enter → Enter → w (записать)

# Форматировать в ext4
sudo mkfs.ext4 -L "cube_ssd" /dev/sda1

# Получить UUID
sudo blkid /dev/sda1
# Запомнить UUID: XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX
```

### 3.3. Монтирование SSD

```bash
# Создать точку монтирования
sudo mkdir -p /mnt/ssd

# Добавить в /etc/fstab для авто-монтирования
sudo nano /etc/fstab

# Добавить строку (заменить UUID на ваш):
UUID=XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX /mnt/ssd ext4 defaults,nofail,x-systemd.device-timeout=5 0 2

# Смонтировать
sudo mount -a

# Проверить
df -h /mnt/ssd

# Задать владельца
sudo chown -R pi:pi /mnt/ssd
```

### 3.4. Создание структуры директорий

```bash
# Базовая структура
sudo -u pi mkdir -p /mnt/ssd/{projects,data,db,backups,logs}

# Проекты
sudo -u pi mkdir -p /mnt/ssd/projects/{dashboard,kontent-zavod,photosite,shared}
sudo -u pi mkdir -p /mnt/ssd/projects/dashboard/{ai-core,music-core,calendar-core,iot-core,led-core,dashboard}
sudo -u pi mkdir -p /mnt/ssd/projects/shared/ollama

# Данные
sudo -u pi mkdir -p /mnt/ssd/data/{music_library,photos,media_kz,caldav}

# Базы данных
sudo -u pi mkdir -p /mnt/ssd/db

# Бэкапы
sudo -u pi mkdir -p /mnt/ssd/backups/{daily,weekly}

# Логи
sudo -u pi mkdir -p /mnt/ssd/logs

# Проверка структуры
tree -L 2 /mnt/ssd
```

### 3.5. Создание shared/ollama проекта

```bash
# Скопировать compose-файл
cp /home/pi/shared-ollama-docker-compose.yml /mnt/ssd/projects/shared/ollama/docker-compose.yml

# Проверить
cat /mnt/ssd/projects/shared/ollama/docker-compose.yml
```

---

## 4. Решение проблем с питанием USB-OTG

### 4.1. Диагностика

```bash
# Проверить напряжение USB
cat /sys/kernel/debug/regulator/regulator_summary

# Проверить undervoltage
dmesg | grep -i under
dmesg | grep -i voltage

# Проверить ток на USB портах
sudo apt install -y sysfsutils
ls /sys/class/power_supply/
```

### 4.2. Рекомендуемая схема питания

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

### 4.3. Подключение RGB матрицы

**ВАЖНО:** Матрица 8×8 WS2812 потребляет до 3.8 А при максимальной яркости. **Не питайте её от GPIO Banana Pi!**

```bash
# Питание 5V → от свободного разъёма USB-хаба (через преобразователь USB→5V)
# или от отдельного БП 5V 4A
# GND → общий с Banana Pi
# DIN → через level shifter от SPI MOSI (GPIO1)
```

---

## 5. Базовая настройка ОС

### 5.1. Настройка hostname

```bash
sudo hostnamectl set-hostname cube
# Проверить
hostname
```

### 5.2. Настройка статического IP (опционально)

```bash
# Узнать имя интерфейса
ip link show

# Для NetworkManager (Armbian по умолчанию)
sudo nmcli connection modify "ethernet" \
    ipv4.addresses 192.168.1.100/24 \
    ipv4.gateway 192.168.1.1 \
    ipv4.dns "8.8.8.8,1.1.1.1" \
    ipv4.method manual

sudo nmcli connection up "ethernet"
```

### 5.3. Настройка SSH-ключей (без пароля)

```bash
# На ноутбуке
ssh-keygen -t ed25519 -C "pi@cube"
ssh-copy-id pi@192.168.1.100

# Проверить вход без пароля
ssh pi@192.168.1.100
```

### 5.4. Отключение пароля для sudo (опционально, для удобства)

```bash
sudo visudo

# Добавить строку в конец:
pi ALL=(ALL) NOPASSWD:ALL
```

### 5.5. Настройка swap (опционально)

```bash
# Проверить текущий swap
free -h

# Если swap на microSD — перенести на SSD
sudo swapoff -a
sudo sed -i '/swap/d' /etc/fstab

# Создать swap-файл на SSD
sudo fallocate -l 2G /mnt/ssd/swapfile
sudo chmod 600 /mnt/ssd/swapfile
sudo mkswap /mnt/ssd/swapfile
sudo swapon /mnt/ssd/swapfile

# Добавить в fstab
echo '/mnt/ssd/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Проверить
free -h
```

### 5.6. Оптимизация для SSD

```bash
# Включить TRIM (еженедельно)
sudo systemctl enable fstrim.timer
sudo systemctl start fstrim.timer

# Проверить
sudo systemctl status fstrim.timer
```

---

## 6. Установка Docker

### 6.1. Установка Docker Engine

```bash
# Удалить старые версии (если есть)
sudo apt remove -y docker docker-engine docker.io containerd runc

# Установить зависимости
sudo apt install -y \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

# Добавить GPG-ключ Docker
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/debian/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# Добавить репозиторий (для Debian)
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian \
  $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Для Ubuntu заменить "debian" на "ubuntu" в пути выше

# Установка
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Проверить
docker --version
docker compose version
```

### 6.2. Настройка пользователя

```bash
# Добавить пользователя pi в группу docker
sudo usermod -aG docker pi

# Перелогиниться или:
newgrp docker

# Проверить (должен выполниться без sudo)
docker run --rm hello-world
```

### 6.3. Оптимизация Docker

```bash
# Создать конфигурацию Docker
sudo mkdir -p /etc/docker
sudo nano /etc/docker/daemon.json
```

```json
{
  "data-root": "/mnt/ssd/docker",
  "storage-driver": "overlay2",
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  },
  "default-address-pools": [
    {"base": "172.80.0.0/16", "size": 24}
  ],
  "metrics-addr": "127.0.0.1:9323",
  "experimental": true
}
```

```bash
# Создать директорию для Docker данных
sudo mkdir -p /mnt/ssd/docker
sudo chown -R root:docker /mnt/ssd/docker

# Перезапустить Docker
sudo systemctl restart docker
sudo systemctl enable docker

# Проверить
docker info | grep "Docker Root Dir"
# Должно быть: /mnt/ssd/docker
```

### 6.4. Создание Docker-сети для сервисов

```bash
# Создать пользовательскую сеть для межконтейнерного взаимодействия
docker network create cube-net

# Проверить
docker network ls | grep cube-net
```

---

## 7. Настройка PipeWire и аудио

### 7.1. Установка PipeWire

```bash
# Удалить PulseAudio (если есть)
sudo apt remove -y pulseaudio pulseaudio-utils

# Установить PipeWire
sudo apt install -y \
    pipewire \
    pipewire-alsa \
    pipewire-pulse \
    pipewire-audio-client-libraries \
    libspa-0.2-bluetooth \
    wireplumber \
    pipewire-media-session- \
    mpv \
    alsa-utils

# Перезагрузиться
sudo reboot
```

### 7.2. Проверка установки

```bash
# После перезагрузки
pw-cli info 0
# Должна появиться информация о PipeWire сервере

# Проверить аудио-устройства
wpctl status
# Должна появиться USB аудиокарта

# Проверить ALSA-устройства
aplay -l
# Список воспроизводящих устройств

arecord -l
# Список записывающих устройств (микрофон)
```

### 7.3. Конфигурация Hi-Fi

```bash
# Создать директорию конфигурации
mkdir -p ~/.config/pipewire/pipewire.conf.d

# Создать Hi-Fi конфиг
nano ~/.config/pipewire/pipewire.conf.d/hi-fi.conf
```

```ini
context.properties = {
    default.clock.allowed-rates = [ 44100 48000 88200 96000 192000 ]
    default.clock.rate = 48000
    default.clock.min-quantum = 32
    default.clock.max-quantum = 1024
    resample.quality = 11
}
```

### 7.4. Тест воспроизведения

```bash
# Скачать тестовый FLAC
wget https://www2.cs.uic.edu/~i101/SoundFiles/CantinaBand3.wav -O /tmp/test.wav

# Воспроизвести через MPV
mpv --audio-device=pulse /tmp/test.wav

# Или через pw-play
pw-play /tmp/test.wav

# Проверить, что звук идёт на USB аудиокарту
wpctl status | grep -A 5 "Sinks:"
```

### 7.5. Установка USB аудиокарты как устройства по умолчанию

```bash
# Найти ID USB аудиокарты
wpctl status | grep -i "usb"

# Установить как default
wpctl set-default <ID>

# Проверить
wpctl get-default
```

### 7.6. Настройка MPV

```bash
mkdir -p ~/.config/mpv
nano ~/.config/mpv/mpv.conf
```

```ini
audio-device=alsa/pipewire
gapless=yes
audio-samplerate=no
audio-format=no
audio-channels=no
volume=100
volume-max=100
replaygain=track
msg-level=ao/alsa=v
```

---

## 8. Настройка Bluetooth A2DP Sink

### 8.1. Установка BlueZ

```bash
# BlueZ должен быть уже установлен с PipeWire
# Проверить
bluetoothctl --version

# Если нет:
sudo apt install -y bluez bluez-tools
```

### 8.2. Конфигурация BlueZ

```bash
sudo nano /etc/bluetooth/main.conf
```

Найти и изменить/добавить:
```ini
[General]
Name = Чудо-Куб
Class = 0x240404
Enable=Source,Sink,Media,Socket

[AVRCP]
AutoConnect=true

[A2DP]
SBCSources=1
AACSources=1
```

### 8.3. Запуск и настройка

```bash
# Перезапустить Bluetooth
sudo systemctl restart bluetooth
sudo systemctl enable bluetooth

# Проверить статус
sudo systemctl status bluetooth

# Включить Bluetooth
bluetoothctl power on

# Сделать видимым
bluetoothctl discoverable on
bluetoothctl pairable on

# Включить агент
bluetoothctl agent on
bluetoothctl default-agent

# Проверить статус
bluetoothctl show
```

### 8.4. Автозапуск видимости при загрузке

```bash
# Создать systemd-сервис
sudo nano /etc/systemd/system/bluetooth-setup.service
```

```ini
[Unit]
Description=Bluetooth A2DP Sink setup
After=bluetooth.service
Requires=bluetooth.service

[Service]
Type=oneshot
ExecStart=/usr/bin/bluetoothctl power on
ExecStart=/usr/bin/bluetoothctl discoverable on
ExecStart=/usr/bin/bluetoothctl pairable on
ExecStart=/usr/bin/bluetoothctl agent on
ExecStart=/usr/bin/bluetoothctl default-agent
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable bluetooth-setup.service
sudo systemctl start bluetooth-setup.service
```

### 8.5. Тест подключения с телефона

```bash
# На телефоне:
# 1. Включить Bluetooth
# 2. Найти устройство "Чудо-Куб"
# 3. Сопрячь

# На кубе следить за событиями:
bluetoothctl monitor
```

---

## 9. Включение SPI для LED-матрицы

### 9.1. Проверка доступности SPI

```bash
# Проверить, есть ли SPI
ls /dev/spidev*
# Если пусто — SPI не включён
```

### 9.2. Включение SPI в Armbian

```bash
# Редактировать armbianEnv.txt
sudo nano /boot/armbianEnv.txt
```

Добавить/изменить:
```
extraargs=spidev.bufsiz=8192
overlays=spi-spidev
param_spidev_spi_bus=0
```

### 9.3. Перезагрузка и проверка

```bash
sudo reboot

# После перезагрузки
ls /dev/spidev*
# Должно появиться: /dev/spidev0.0

# Проверить права
ls -l /dev/spidev0.0
# crw-rw---- 1 root gpio ...

# Добавить пользователя pi в группу gpio (если нужно)
sudo usermod -aG gpio pi
```

### 9.4. Тест SPI

```bash
# Установить Python библиотеку
pip3 install spidev --break-system-packages
# или в venv: pip install spidev

# Создать тестовый скрипт
nano /tmp/test_spi.py
```

```python
import spidev

spi = spidev.SpiDev()
spi.open(0, 0)
spi.max_speed_hz = 2400000
spi.mode = 0

# Отправить тестовые данные
data = [0xFF] * 10
result = spi.xfer2(data)
print(f"Sent: {data}")
print(f"Received: {result}")

spi.close()
```

```bash
python3 /tmp/test_spi.py
# Не должно быть ошибок
```

---

## 10. Подключение RGB-матрицы

### 10.1. Схема подключения

```
Banana Pi M4 Zero          Level Shifter           RGB матрица 8×8
┌──────────────┐          ┌──────────────┐         ┌──────────────┐
│  GPIO1 (MOSI)├──────────┤LV1        HV1├─────────┤DIN           │
│  3.3V        ├──────────┤LV         HV ├───┐     │              │
│  GND         ├──────────┤GND           │   │     │              │
└──────────────┘          └──────────────┘   │     │              │
                                             │     │              │
USB-хаб 5V ──────────────────────────────────┼─────┤VCC           │
GND (общий) ─────────────────────────────────┴─────┤GND           │
                                                    └──────────────┘
```

### 10.2. Защита DIN линии

```
GPIO1 ──[330Ω]──┬──▶ Level Shifter LV1
                │
           [470μF] (между VCC и GND матрицы)
```

### 10.3. Проверка подключения

```bash
# Перед включением питания матрицы:
# 1. Проверить мультиметром: VCC = 5V, GND = 0V
# 2. Проверить отсутствие КЗ между VCC и GND
# 3. Проверить сигнал на DIN (должен быть ~3.3V в покое)

# После подключения:
# 1. Включить питание
# 2. Измерить ток: в покое ~60 мА, при макс яркости до 3.8 А
```

### 10.4. Тест матрицы

```bash
# Создать тестовый скрипт
nano /tmp/test_matrix.py
```

```python
import spidev
import time

class WS2812Test:
    def __init__(self, num_leds=64):
        self.num_leds = num_leds
        self.spi = spidev.SpiDev()
        self.spi.open(0, 0)
        self.spi.max_speed_hz = 2400000
        self.spi.mode = 0
        
        # Таблица кодирования
        self.encode_table = self._build_table()
    
    def _build_table(self):
        table = []
        for byte in range(256):
            encoded = []
            for bit_pos in range(7, -1, -1):
                bit = (byte >> bit_pos) & 1
                if bit:
                    encoded.extend([1, 1, 0])
                else:
                    encoded.extend([1, 0, 0])
            
            bytes_out = []
            for i in range(3):
                val = 0
                for j in range(8):
                    val = (val << 1) | encoded[i * 8 + j]
                bytes_out.append(val)
            table.append(bytes_out)
        return table
    
    def set_all(self, r, g, b):
        spi_data = bytearray()
        for _ in range(self.num_leds):
            spi_data.extend(self.encode_table[g])
            spi_data.extend(self.encode_table[r])
            spi_data.extend(self.encode_table[b])
        spi_data.extend([0] * 128)  # Reset
        self.spi.xfer2(spi_data)
    
    def close(self):
        self.spi.close()

# Тест
matrix = WS2812Test()
print("Red...")
matrix.set_all(255, 0, 0)
time.sleep(2)

print("Green...")
matrix.set_all(0, 255, 0)
time.sleep(2)

print("Blue...")
matrix.set_all(0, 0, 255)
time.sleep(2)

print("Off")
matrix.set_all(0, 0, 0)
matrix.close()
```

```bash
# Запустить (от root или пользователя в группе gpio)
sudo python3 /tmp/test_matrix.py
# Матрица должна загореться красным, зелёным, синим
```

---

## 11. Подготовка файловой структуры

### 11.1. Создание services.yaml

```bash
nano /mnt/ssd/projects/dashboard/services.yaml
```

```yaml
services:
  ai-core:
    name: "AI Ассистент"
    icon: "bot"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/dashboard/ai-core"
    compose_file: "docker-compose.yml"
    port: 8002
    description: "Локальный голосовой ИИ-ассистент"
    autostart: true
    health_check_url: "/api/status"
    critical: true

  music-core:
    name: "Музыкальный сервер"
    icon: "music"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/dashboard/music-core"
    compose_file: "docker-compose.yml"
    port: 8001
    description: "Hi-Fi музыка с рекомендациями"
    autostart: true
    health_check_url: "/api/music/library/stats"

  calendar-core:
    name: "Личный календарь"
    icon: "calendar"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/dashboard/calendar-core"
    compose_file: "docker-compose.yml"
    port: 8003
    description: "Календарь с NLP и напоминаниями"
    autostart: true
    health_check_url: "/api/stats/overview"

  iot-core:
    name: "IoT Контроллер"
    icon: "plug"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/dashboard/iot-core"
    compose_file: "docker-compose.yml"
    port: 8004
    description: "Управление умным домом"
    autostart: true
    health_check_url: "/api/stats/overview"

  led-core:
    name: "LED Контроллер"
    icon: "lightbulb"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/dashboard/led-core"
    compose_file: "docker-compose.yml"
    port: 8005
    description: "RGB матрица 8×8"
    autostart: true
    health_check_url: "/api/led/status"
    privileged: true  # Для доступа к SPI

  kontent-zavod:
    name: "Контент-Завод"
    icon: "factory"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/kontent-zavod"
    compose_file: "docker-compose.yml"
    port: 8000
    description: "Автопилот для соцсетей"
    autostart: false
    health_check_url: "/api/status"
    external_url: "http://cube.local:8000"

  photosite:
    name: "Фото Портфолио"
    icon: "camera"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/photosite"
    compose_file: "docker-compose.yml"
    port: 8080
    description: "Сайт-портфолио фотографа"
    autostart: false
    health_check_url: "/"
    external_url: "http://cube.local:8080"

  dashboard:
    name: "Dashboard"
    icon: "layout-dashboard"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/dashboard/dashboard"
    compose_file: "docker-compose.yml"
    port: 80
    description: "Центр управления системой"
    autostart: true
    health_check_url: "/api/system/status"
    critical: true
```

---

## 12. Развёртывание photosite

### 12.1. Клонирование репозитория

```bash
cd /mnt/ssd/projects/photosite
git clone https://github.com/BArsen7/photosite.git .
```

### 12.2. Настройка .env

```bash
cp .env.example .env
nano .env
```

```bash
# Учётные данные администратора
ADMIN_EMAIL=arseniy.babanov@yandex.ru
ADMIN_PASSWORD=<ваш_пароль>

# Порт (внутри контейнера)
APP_PORT=3000
```

### 12.3. Проверка docker-compose.yml

```bash
cat docker-compose.yml
# Должен быть готовый compose файл из репо
```

### 12.4. Первый запуск

```bash
docker compose up -d --build

# Проверить логи
docker compose logs -f

# Проверить доступность
curl http://localhost:8080
```

### 12.5. Настройка порта

Если в `docker-compose.yml` порт не 8080, исправить:

```bash
nano docker-compose.yml
# В секции web:
#   ports:
#     - "8080:80"
```

---

## 13. Развёртывание kontent-zavod

### 13.1. Клонирование репозитория

```bash
cd /mnt/ssd/projects/kontent-zavod
git clone https://github.com/BArsen7/kontent-zavod.git .
```

### 13.2. Создание Dockerfile

```bash
nano Dockerfile
```

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Системные зависимости
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Python зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Код приложения
COPY . .

# Директории для данных
RUN mkdir -p /app/data /app/data/media

EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 13.3. Создание docker-compose.yml

```bash
nano docker-compose.yml
```

```yaml
services:
  app:
    build: .
    container_name: kontent-zavod-app
    restart: always
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - /mnt/ssd/data/media_kz:/app/data/media
    environment:
      - TZ=Europe/Moscow
      - DB_PATH=/app/data/autopilot.db
    env_file:
      - .env
```

### 13.4. Настройка .env

```bash
cp .env.example .env
nano .env
```

Заполнить необходимые переменные:
```bash
# База данных
DB_PATH=/app/data/autopilot.db

# Ollama (локальный LLM)
OLLAMA_URL=http://ollama:11434

# GigaChat (опционально)
GIGACHAT_CLIENT_ID=
GIGACHAT_CLIENT_SECRET=

# VK API
VK_TOKEN=
VK_GROUP_ID=

# Прочее
LOG_LEVEL=INFO
```

### 13.5. Первый запуск

```bash
docker compose up -d --build
docker compose logs -f

# Инициализация БД
docker compose exec app python scripts/setup_db.py --with-test-data

# Проверка
curl http://localhost:8000/api/status
```

---

## 14. Развёртывание новых сервисов

### 14.1. Общий шаблон Dockerfile

Для всех новых сервисов (ai-core, music-core, calendar-core, iot-core, led-core, dashboard) используется единый базовый шаблон:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Системные зависимости (опционально, зависит от сервиса)
# RUN apt-get update && apt-get install -y ...

# Python зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Код
COPY . .

# Данные
RUN mkdir -p /app/data

EXPOSE <PORT>

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "<PORT>"]
```

### 14.2. ai-core

```bash
cd /mnt/ssd/projects/dashboard/ai-core

# Создать структуру
mkdir -p models
```

**requirements.txt:**
```
fastapi==0.109.0
uvicorn[standard]==0.27.0
pydantic==2.5.3
pydantic-settings==2.1.0
python-dotenv==1.0.0
httpx==0.26.0
vosk==0.3.45
openwakeword==0.6.0
silero==4.0.1
torch==2.1.0
torchaudio==2.1.0
numpy==1.26.3
sounddevice==0.4.6
websockets==12.0
```

**docker-compose.yml:**
```yaml
services:
  ai-core:
    build: .
    container_name: ai-core
    restart: always
    ports:
      - "8002:8002"
    volumes:
      - ./models:/app/models
      - /mnt/ssd/db/ai_context.db:/app/data/ai_context.db
      - /dev/snd:/dev/snd
    devices:
      - /dev/snd:/dev/snd
    group_add:
      - audio
    environment:
      - TZ=Europe/Moscow
      - OLLAMA_URL=http://ollama:11434
    env_file:
      - .env
    networks:
      - cube-net

  ollama:
    image: ollama/ollama:latest
    container_name: ollama
    restart: always
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    environment:
      - OLLAMA_HOST=0.0.0.0
      - OLLAMA_KEEP_ALIVE=-1
    networks:
      - cube-net

volumes:
  ollama_data:
```

**.env:**
```
WAKE_WORD_MODEL=hey_jarvis_v0.1
TTS_SPEAKER=xenia
LOG_LEVEL=INFO
```

**Загрузка модели Ollama:**
```bash
cd /mnt/ssd/projects/dashboard/ai-core
docker compose up -d
sleep 15
docker compose exec ollama ollama pull qwen2.5:1.5b-instruct-q4_K_M
docker compose exec ollama ollama list
```

### 14.3. music-core

**requirements.txt:**
```
fastapi==0.109.0
uvicorn[standard]==0.27.0
pydantic==2.5.3
sqlalchemy==2.0.25
aiosqlite==0.19.0
mutagen==1.47.0
librosa==0.10.1
soundfile==0.12.1
numpy==1.26.3
scipy==1.12.0
watchdog==3.0.0
aiofiles==23.2.1
websockets==12.0
```

**docker-compose.yml:**
```yaml
services:
  music-core:
    build: .
    container_name: music-core
    restart: always
    ports:
      - "8001:8001"
    volumes:
      - /mnt/ssd/data/music_library:/music:ro
      - /mnt/ssd/db/music.db:/app/data/music.db
      # PipeWire socket — монтируется только если доступен
      - /run/pipewire-0:/run/pipewire-0:ro
      # MPV IPC socket (для локального воспроизведения)
      - /tmp/mpv-socket:/tmp/mpv-socket
    environment:
      - TZ=Europe/Moscow
      # PipeWire/Pulse адрес (сольется с хоста)
      - PULSE_SERVER=unix:/run/pipewire-0
      - PULSE_SERVER_ADDRESS=host.docker.internal
    # MPV установлен на хост-машине, запускается через nsenter
    privileged: true
    extra_hosts:
      - "ollama:host-gateway"
    networks:
      - cube-net
```

### 14.4. calendar-core

**requirements.txt:**
```
fastapi==0.109.0
uvicorn[standard]==0.27.0
pydantic==2.5.3
sqlalchemy==2.0.25
aiosqlite==0.19.0
apscheduler==3.10.4
httpx==0.26.0
icalendar==5.0.11
```

**docker-compose.yml:**
```yaml
services:
  calendar-core:
    build: .
    container_name: calendar-core
    restart: always
    ports:
      - "8003:8003"
    volumes:
      - /mnt/ssd/db/calendar.db:/app/data/calendar.db
    environment:
      - TZ=Europe/Moscow
      - OLLAMA_URL=http://ollama:11434
    env_file:
      - .env
    networks:
      - cube-net
```

**.env:**
```
OLLAMA_URL=http://ollama:11434
LOG_LEVEL=INFO
```

### 14.5. iot-core

**requirements.txt:**
```
fastapi==0.109.0
uvicorn[standard]==0.27.0
pydantic==2.5.3
sqlalchemy==2.0.25
aiosqlite==0.19.0
httpx==0.26.0
aiomqtt==2.0.1
websockets==12.0
apscheduler==3.10.4
zeroconf==0.131.0
rapidfuzz==3.6.1
pyyaml==6.0.1
```

**docker-compose.yml:**
```yaml
services:
  iot-core:
    build: .
    container_name: iot-core
    restart: always
    ports:
      - "8004:8004"
    volumes:
      - /mnt/ssd/db/iot_devices.db:/app/data/iot_devices.db
    environment:
      - TZ=Europe/Moscow
    env_file:
      - .env
    depends_on:
      - mosquitto
    networks:
      - cube-net

  mosquitto:
    image: eclipse-mosquitto:2
    container_name: mosquitto
    restart: always
    ports:
      - "1883:1883"
    volumes:
      - ./mosquitto/config:/mosquitto/config
      - ./mosquitto/data:/mosquitto/data
      - ./mosquitto/log:/mosquitto/log
    networks:
      - cube-net
```

**mosquitto/config/mosquitto.conf:**
```
listener 1883
allow_anonymous true
persistence true
persistence_location /mosquitto/data/
log_dest stdout
```

### 14.6. led-core

**ВАЖНО:** Этот сервис требует доступа к SPI, поэтому запускается с привилегиями.

**requirements.txt:**
```
fastapi==0.109.0
uvicorn[standard]==0.27.0
pydantic==2.5.3
sqlalchemy==2.0.25
aiosqlite==0.19.0
spidev==3.5
numpy==1.26.3
scipy==1.12.0
websockets==12.0
```

**docker-compose.yml:**
```yaml
services:
  led-core:
    build: .
    container_name: led-core
    restart: always
    privileged: true  # Для доступа к SPI
    ports:
      - "8005:8005"
    volumes:
      - /mnt/ssd/db/led.db:/app/data/led.db
      - /dev/spidev0.0:/dev/spidev0.0
    devices:
      - /dev/spidev0.0:/dev/spidev0.0
    environment:
      - TZ=Europe/Moscow
    env_file:
      - .env
    networks:
      - cube-net
```

**Dockerfile (важно: нужны системные зависимости для компиляции spidev):**
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Системные зависимости для spidev и numpy
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    python3-dev \
    libspidev-dev 2>/dev/null || true \
    && rm -rf /var/lib/apt/lists/*

# Python зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Код
COPY . .

# Данные
RUN mkdir -p /app/data

EXPOSE 8005

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8005"]
```

---

## 15. Развёртывание Dashboard

### 15.1. Создание структуры

```bash
cd /mnt/ssd/projects/dashboard/dashboard
mkdir -p templates/{pages,components} static/{css,js,fonts,icons}
```

### 15.2. requirements.txt

```
fastapi==0.109.0
uvicorn[standard]==0.27.0
jinja2==3.1.3
python-multipart==0.0.6
pydantic==2.5.3
pydantic-settings==2.1.0
docker==7.0.0
httpx==0.26.0
psutil==5.9.8
bcrypt==4.1.2
pyyaml==6.0.1
websockets==12.0
```

### 15.3. docker-compose.yml

```yaml
services:
  dashboard:
    build: .
    container_name: dashboard
    restart: always
    ports:
      - "80:80"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ../services.yaml:/app/services.yaml:ro
      - /mnt/ssd/db/dashboard.db:/app/data/dashboard.db
      - /sys/class/thermal:/sys/class/thermal:ro
    environment:
      - TZ=Europe/Moscow
      - DASHBOARD_USERNAME=admin
      - DASHBOARD_PASSWORD_HASH=<bcrypt_hash>
      - DASHBOARD_SECRET_KEY=<random_secret>
    env_file:
      - .env
    # DOCKER_GID берётся из .env (см. шаг 15.5)
    group_add:
      - ${DOCKER_GID}
    networks:
      - cube-net
```

### 15.4. Генерация bcrypt hash для пароля

```bash
# На хост-машине
python3 -c "import bcrypt; print(bcrypt.hashpw(b'ваш_пароль', bcrypt.gensalt()).decode())"
# Вставить результат в .env
```

### 15.5. Получение GID группы docker

```bash
getent group docker | cut -d: -f3
# Вставить в .env как DOCKER_GID
```

### 15.6. Сборка Tailwind CSS

```bash
# На хост-машине (не в Docker)
# Установить Tailwind CLI
curl -sLO https://github.com/tailwindlabs/tailwindcss/releases/latest/download/tailwindcss-linux-arm64
chmod +x tailwindcss-linux-arm64
sudo mv tailwindcss-linux-arm64 /usr/local/bin/tailwindcss

# Создать конфиг
nano tailwind.config.js
```

```javascript
/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./templates/**/*.{html,js}"],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: '#3b82f6',
        accent: '#8b5cf6',
      }
    },
  },
  plugins: [],
}
```

```bash
# Собрать CSS
tailwindcss -i ./static/css/input.css -o ./static/css/output.css --minify

# input.css:
# @tailwind base;
# @tailwind components;
# @tailwind utilities;
```

### 15.7. Скачивание HTMX и Alpine.js

```bash
cd static/js

# HTMX
wget https://unpkg.com/htmx.org@1.9.10/dist/htmx.min.js

# Alpine.js
wget https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js -O alpine.min.js

# Проверить
ls -la
```

---

## 16. Первый запуск и проверка

### 16.1. Запуск всех сервисов

```bash
# Порядок запуска важен:
# 1. Сеть (если ещё не создана)
docker network create cube-net

# 2. Ollama (общий LLM-сервис — запускаем первым)
cd /mnt/ssd/projects/shared/ollama
docker compose up -d
sleep 15  # Подождать загрузки Ollama

# Загрузить модель
docker compose exec ollama ollama pull qwen2.5:1.5b-instruct-q4_K_M

# 3. AI-ассистент (использует Ollama)
cd /mnt/ssd/projects/dashboard/ai-core
docker compose up -d

# 4. Mosquitto (для IoT)
cd /mnt/ssd/projects/dashboard/iot-core
docker compose up -d

# 5. Остальные сервисы
for service in music-core calendar-core led-core; do
    cd /mnt/ssd/projects/dashboard/$service
    docker compose up -d
    sleep 5
done

# 6. Внешние проекты
cd /mnt/ssd/projects/photosite
docker compose up -d

cd /mnt/ssd/projects/kontent-zavod
docker compose up -d

# 7. Dashboard (последним, так как управляет другими)
cd /mnt/ssd/projects/dashboard/dashboard
docker compose up -d
```

### 16.2. Проверка статуса

```bash
# Все контейнеры
docker ps

# Должны быть запущены:
# - dashboard
# - ai-core, ollama
# - music-core
# - calendar-core
# - iot-core, mosquitto
# - led-core
# - kontent-zavod-app
# - photosite-web, photosite-app
```

### 16.3. Проверка доступности сервисов

```bash
# Dashboard
curl -I http://localhost/

# AI
curl http://localhost:8002/api/status

# Music
curl http://localhost:8001/api/music/library/stats

# Calendar
curl http://localhost:8003/api/stats/overview

# IoT
curl http://localhost:8004/api/stats/overview

# LED
curl http://localhost:8005/api/led/status

# Photosite
curl -I http://localhost:8080/

# Kontent-zavod
curl http://localhost:8000/api/status
```

### 16.4. Проверка через браузер

Открыть на ноутбуке/телефоне в локальной сети:
```
http://<ip-куба>/
```

Должен открыться Dashboard со всеми сервисами.

### 16.5. Проверка LED-матрицы

```bash
# Через API
curl -X POST http://localhost:8005/api/led/set \
  -H "Content-Type: application/json" \
  -d '{"effect": "boot", "brightness": 50}'

# Матрица должна показать радужный градиент
```

### 16.6. Проверка звука

```bash
# Воспроизвести тестовый звук на кубе
curl -X POST http://localhost:8001/api/music/play \
  -H "Content-Type: application/json" \
  -d '{"track_id": 1, "target": "cube"}'

# Должен заиграть звук из колонок куба
```

### 16.7. Проверка Bluetooth

```bash
# С телефона:
# 1. Включить Bluetooth
# 2. Найти "Чудо-Куб"
# 3. Сопрячь
# 4. Включить музыку на телефоне
# 5. Звук должен заиграть из колонок куба
```

---

## 17. Настройка mDNS (cube.local)

### 17.1. Установка Avahi

```bash
sudo apt install -y avahi-daemon avahi-utils

# Включить сервис
sudo systemctl enable avahi-daemon
sudo systemctl start avahi-daemon

# Проверить
avahi-browse -a | grep cube
```

### 17.2. Проверка доступа

```bash
# С ноутбука в той же сети
ping cube.local
# Должен отвечать

# Открыть в браузере
# http://cube.local/
```

### 17.3. Настройка mDNS для сервисов

```bash
# Создать сервис-файлы для каждого порта
sudo nano /etc/avahi/services/dashboard.service
```

```xml
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name>Open Executive Dashboard</name>
  <service>
    <type>_http._tcp</type>
    <port>80</port>
    <txt-record>path=/</txt-record>
  </service>
</service-group>
```

```bash
sudo systemctl restart avahi-daemon
```

---

## 18. Резервное копирование

### 18.1. Скрипт бэкапа

```bash
nano /mnt/ssd/scripts/backup.sh
```

```bash
#!/bin/bash

BACKUP_DIR="/mnt/ssd/backups"
DATE=$(date +%Y%m%d)
DAY_OF_WEEK=$(date +%u)

# Создание директории
mkdir -p $BACKUP_DIR/daily
mkdir -p $BACKUP_DIR/weekly

# Бэкап баз данных
for db in /mnt/ssd/db/*.db; do
    name=$(basename $db)
    sqlite3 $db ".backup '$BACKUP_DIR/daily/${name%.db}_$DATE.db'"
done

# Бэкап конфигов
tar -czf $BACKUP_DIR/daily/configs_$DATE.tar.gz \
    /mnt/ssd/projects/dashboard/services.yaml \
    /mnt/ssd/projects/*/.env \
    /etc/bluetooth/main.conf \
    ~/.config/pipewire \
    ~/.config/mpv

# Еженедельный полный бэкап (по воскресеньям)
if [ "$DAY_OF_WEEK" -eq 7 ]; then
    tar -czf $BACKUP_DIR/weekly/full_$DATE.tar.gz \
        /mnt/ssd/db \
        /mnt/ssd/projects/*/data \
        /mnt/ssd/projects/*/.env
fi

# Удаление старых бэкапов (старше 30 дней для daily, 90 дней для weekly)
find $BACKUP_DIR/daily -type f -mtime +30 -delete
find $BACKUP_DIR/weekly -type f -mtime +90 -delete

echo "[$(date)] Backup completed" >> /mnt/ssd/logs/backup.log
```

```bash
chmod +x /mnt/ssd/scripts/backup.sh
mkdir -p /mnt/ssd/scripts
```

### 18.2. Настройка cron

```bash
crontab -e

# Добавить строку (ежедневно в 03:00):
0 3 * * * /mnt/ssd/scripts/backup.sh
```

### 18.3. Удалённое копирование (опционально)

```bash
# Копирование на внешний сервер
rsync -avz /mnt/ssd/backups/ user@backup-server:/backups/cube/
```

---

## 19. Мониторинг и обслуживание

### 19.1. Скрипт проверки здоровья

```bash
nano /mnt/ssd/scripts/healthcheck.sh
```

```bash
#!/bin/bash

echo "=== Чудо-Куб Health Check ==="
echo "Дата: $(date)"
echo ""

# Система
echo "--- Система ---"
echo "Uptime: $(uptime -p)"
echo "CPU: $(top -bn1 | grep 'Cpu(s)' | awk '{print $2}')%"
echo "RAM: $(free -h | awk '/Mem:/ {print $3 "/" $2}')"
echo "Temp: $(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null | awk '{print $1/1000 "°C"}')"
echo "SSD: $(df -h /mnt/ssd | awk 'NR==2 {print $3 "/" $2 " (" $5 " used)"}')"
echo ""

# Docker
echo "--- Docker контейнеры ---"
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" | column -t
echo ""

# Сервисы
echo "--- Сервисы ---"
for port in 80 8000 8001 8002 8003 8004 8005 8080; do
    if curl -s -o /dev/null -w "%{http_code}" http://localhost:$port/ | grep -q "200\|301\|302\|401"; then
        echo "✓ Порт $port: OK"
    else
        echo "✗ Порт $port: FAIL"
    fi
done
echo ""

# Bluetooth
echo "--- Bluetooth ---"
bluetoothctl show | grep -E "Powered|Discoverable|Name"
echo ""

# PipeWire
echo "--- Audio ---"
wpctl status | head -20
```

```bash
chmod +x /mnt/ssd/scripts/healthcheck.sh
```

### 19.2. Обновление сервисов

```bash
# Обновить один сервис
cd /mnt/ssd/projects/dashboard/ai-core
git pull  # если это git-репозиторий
docker compose pull
docker compose up -d --build

# Обновить все
for dir in /mnt/ssd/projects/dashboard/*/; do
    if [ -f "$dir/docker-compose.yml" ]; then
        echo "=== Обновление $(basename $dir) ==="
        cd "$dir"
        docker compose pull
        docker compose up -d --build
    fi
done
```

### 19.3. Просмотр логов

```bash
# Логи конкретного сервиса
docker logs -f ai-core --tail 100

# Логи всех сервисов
docker compose -f /mnt/ssd/projects/dashboard/ai-core/docker-compose.yml logs -f

# Системные логи
journalctl -u docker -f
journalctl -u bluetooth -f
journalctl --user -u pipewire -f
```

### 19.4. Очистка места

```bash
# Удалить неиспользуемые Docker образы
docker system prune -a --volumes

# Найти большие файлы
sudo ncdu /mnt/ssd

# Очистить старые логи
find /mnt/ssd/logs -name "*.log" -mtime +30 -delete
```

---

## 20. Типовые проблемы и решения

### 20.1. Banana Pi не загружается

| Симптом | Причина | Решение |
|---------|---------|---------|
| Нет реакции на питание | Неисправный БП | Замерить напряжение, заменить БП |
| Мигает красный светодиод | Проблема с microSD | Перезаписать образ, заменить карту |
| Загружается, но нет SSH | Не настроена сеть | Подключить монитор и клавиатуру |

### 20.2. Docker проблемы

| Симптом | Причина | Решение |
|---------|---------|---------|
| `permission denied` | Пользователь не в группе docker | `sudo usermod -aG docker pi` + relogin |
| Контейнер не стартует | Конфликт портов | `sudo lsof -i :<port>`, убить процесс |
| `no space left` | Место на SSD | `docker system prune -a` |
| Образ не собирается | Нет интернета | Проверить DNS, proxy |

### 20.3. Аудио проблемы

| Симптом | Причина | Решение |
|---------|---------|---------|
| Нет звука | Не выбран sink | `wpctl set-default <ID>` |
| Хрипы/щелчки | Маленький буфер | Увеличить `min-quantum` в pipewire.conf |
| Bluetooth не работает | BlueZ не запущен | `sudo systemctl start bluetooth` |
| MPV не выводит | Нет PulseAudio socket | Проверить `PULSE_SERVER` в env |

### 20.4. LED-матрица проблемы

| Симптом | Причина | Решение |
|---------|---------|---------|
| Матрица мерцает | Неверная SPI скорость | Проверить `max_speed_hz = 2400000` |
| Не все LED горят | Неверный порядок GRB | Проверить кодирование в драйвере |
| Матрица не включается | Нет питания 5V | Проверить БП, соединения |
| Случайные цвета | Нет level shifter | Установить 3.3V→5V преобразователь |

### 20.5. Сеть проблемы

| Симптом | Причина | Решение |
|---------|---------|---------|
| `cube.local` не работает | Avahi не запущен | `sudo systemctl start avahi-daemon` |
| Нет доступа извне | Firewall | `sudo ufw allow 80,8000:8005,8080` |
| Медленная работа | Wi-Fi | Перейти на Ethernet |

### 20.6. Производительность

| Симптом | Причина | Решение |
|---------|---------|---------|
| Высокий CPU | Ollama генерирует | Нормально, ждать окончания |
| Мало RAM | Много сервисов | Отключить ненужные через Dashboard |
| Тормозит UI | Браузер | Очистить кэш, попробовать другой |

---

## 21. Чек-лист готовности

### 21.1. Аппаратная часть

- [ ] Banana Pi M4 Zero загружается
- [ ] SSD смонтирован в `/mnt/ssd`
- [ ] USB-хаб с активным питанием
- [ ] USB аудиокарта определена
- [ ] Микрофон работает
- [ ] Колонки подключены
- [ ] RGB матрица подключена через level shifter
- [ ] Питание матрицы 5V от USB-хаба
- [ ] Температура CPU < 70°C в нагрузке

### 21.2. Программная часть

- [ ] Armbian установлен и обновлён
- [ ] Docker установлен и настроен
- [ ] Docker данные на SSD
- [ ] Пользователь в группе docker
- [ ] PipeWire установлен и настроен
- [ ] Hi-Fi конфигурация применена
- [ ] Bluetooth включён и видим
- [ ] SPI включён, `/dev/spidev0.0` доступен
- [ ] Avahi установлен, `cube.local` работает
- [ ] Swap на SSD (опционально)

### 21.3. Сервисы

- [ ] photosite развёрнут и доступен на :8080
- [ ] kontent-zavod развёрнут и доступен на :8000
- [ ] ai-core развёрнут, Ollama с моделью
- [ ] music-core развёрнут, библиотека просканирована
- [ ] calendar-core развёрнут
- [ ] iot-core развёрнут, mosquitto работает
- [ ] led-core развёрнут, матрица реагирует
- [ ] dashboard развёрнут на :80

### 21.4. Функциональные тесты

- [ ] Dashboard открывается в браузере
- [ ] Все сервисы видны в Dashboard
- [ ] Можно запустить/остановить сервисы
- [ ] AI-чат отвечает на сообщения
- [ ] Голосовой ввод работает
- [ ] Музыка играет на кубе
- [ ] Музыка стримится в браузер
- [ ] Bluetooth A2DP работает
- [ ] Календарь создаёт события через NLP
- [ ] LED-матрица меняет эффекты
- [ ] IoT устройства обнаруживаются
- [ ] Ducking работает при TTS

### 21.5. Обслуживание

- [ ] Бэкапы настроены (cron)
- [ ] Логи ротируются
- [ ] Мониторинг здоровья работает
- [ ] Документация по обновлению
- [ ] SSH-ключи настроены

---

## 📚 Связанные документы

- `ARCHITECTURE.md` — общая архитектура системы
- `SPEC_AI.md` — спецификация AI-ассистента
- `SPEC_MUSIC.md` — спецификация музыкального сервера
- `SPEC_CALENDAR.md` — спецификация календаря
- `SPEC_IOT.md` — спецификация IoT-контроллера
- `SPEC_LED.md` — спецификация LED-матрицы
- `SPEC_DASHBOARD.md` — спецификация Dashboard
- `SPEC_AUDIO.md` — спецификация аудио-подсистемы

---

## 🎯 Поздравляем!

Если все пункты чек-листа отмечены — ваш **Чудо-Куб** полностью готов к работе! Это автономный edge-сервер, который:

- 🤖 Управляется голосом через локальный AI
- 🎵 Воспроизводит Hi-Fi музыку с умными рекомендациями
- 📅 Ведёт календарь с NLP-созданием событий
- 💡 Управляет самодельными IoT-устройствами
- 🌈 Визуализирует состояния на RGB-матрице
- 📱 Работает как Bluetooth-колонка
- 🖥️ Имеет единый веб-интерфейс для управления

Теперь можно переходить к использованию и развитию системы. Удачи! 🚀
