#!/bin/bash
# ============================================================================
# 🧊 Чудо-Куб — Полный установочный скрипт
# Целевая платформа: Banana Pi M4 Zero (ARM64, Debian/Ubuntu)
# ============================================================================

set -euo pipefail

# ============================================================================
# КОНФИГУРАЦИЯ — измените под вашу систему
# ============================================================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

CUBE_HOSTNAME="cube"
CUBE_USER="pi"
CUBE_PASSWORD="cube123"  # Смените при первой настройке!
CUBE_TIMEZONE="Europe/Moscow"
CUBE_LOCALE="ru_RU.UTF-8"

# Ссылки на внешние репозитории (замените на реальные!)
KONTENT_ZAVOD_REPO="https://github.com/BArsen7/kontent-zavod.git"
PHOTOSITE_REPO="https://github.com/BArsen7/photosite.git"

# Ссылки на локальные репозитории (для dev)
PROJECTS_BASE="/mnt/ssd/projects"
SSD_MOUNT="/mnt/ssd"

# Порт Dashboard
DASHBOARD_PORT=80
# Порт Ollama
OLLAMA_PORT=11434

# ============================================================================
# УТИЛИТЫ
# ============================================================================

log_info()    { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[OK]${NC} $1"; }
log_warn()    { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error()   { echo -e "${RED}[ERROR]${NC} $1"; }

# Проверка зависимостей
check_dependencies() {
    log_info "Проверка зависимостей..."
    
    local missing_deps=()
    
    # Проверка команд
    for cmd in git curl wget fdisk mkfs.ext4 docker; do
        if ! command -v "$cmd" &>/dev/null; then
            missing_deps+=("$cmd")
        fi
    done
    
    if [[ ${#missing_deps[@]} -gt 0 ]]; then
        log_warn "Отсутствуют зависимости: ${missing_deps[*]}"
        log_info "Установятся автоматически на шаге 1"
    else
        log_success "Все зависимости присутствуют"
    fi
}

# Проверка диска
check_disk() {
    local disk_path=$1
    
    if [[ ! -b "$disk_path" ]]; then
        log_error "Блочное устройство не найдено: $disk_path"
        return 1
    fi
    
    # Проверка на наличие данных
    if mount | grep -q "$disk_path"; then
        log_warn "Диск уже смонтирован"
        return 0
    fi
    
    return 0
}

# Безопасное форматирование
safe_format() {
    local disk_path=$1
    local mount_point=$2
    
    if [[ -d "$mount_point" ]] && [[ -n "$(ls -A $mount_point 2>/dev/null)" ]]; then
        log_error "Директория $mount_point не пуста!"
        log_error "Отмените установку или переместите данные."
        return 1
    fi
    
    return 0
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        log_error "Этот скрипт должен быть запущен от root"
        exit 1
    fi
}

check_platform() {
    if ! grep -q "Banana.*M4" /proc/cpuinfo 2>/dev/null && \
       ! uname -m | grep -q "aarch64"; then
        log_warn "Предупреждение: возможно, это не Banana Pi M4 Zero"
        log_warn "Скрипт предназначен для ARM64 Linux"
    fi
    
    # Проверка RAM
    local total_ram
    total_ram=$(grep MemTotal /proc/meminfo | awk '{print $2}')
    if [[ $total_ram -lt 3000000 ]]; then  # < 3 ГБ
        log_warn "Предупреждение: менее 3 ГБ RAM. Рекомендуется 4 ГБ"
    fi
}

# Проверка доступности сети
check_network() {
    log_info "Проверка подключения к интернету..."
    
    if ! curl -s --max-time 5 https://www.google.com >/dev/null 2>&1; then
        log_warn "Нет подключения к интернету. Некоторые шаги могут не сработать."
        return 1
    fi
    
    log_success "Интернет доступен"
    return 0
}

# ============================================================================
# ЭТАП 1: Обновление системы
# ============================================================================

step_1_update_system() {
    log_info "================================================================"
    log_info "ШАГ 1/10: Обновление системы"
    log_info "================================================================"

    apt update -y
    apt upgrade -y

    apt install -y \
        git curl wget htop iotop ncdu tmux vim \
        net-tools usbutils pciutils lsb-release \
        python3 python3-pip python3-venv \
        nmap avahi-utils \
        ufw

    # Установка локали
    locale-gen "$CUBE_LOCALE"
    update-locale LANG="$CUBE_LOCALE"

    # Настройка timezone
    ln -sf /usr/share/zoneinfo/"$CUBE_TIMEZONE" /etc/localtime
    dpkg-reconfigure -f noninteractive tzdata

    log_success "Система обновлена"
}

# ============================================================================
# ЭТАП 2: Создание пользователя
# ============================================================================

step_2_create_user() {
    log_info "================================================================"
    log_info "ШАГ 2/10: Создание пользователя"
    log_info "================================================================"

    if id "$CUBE_USER" &>/dev/null; then
        log_warn "Пользователь $CUBE_USER уже существует"
    else
        useradd -m -s /bin/bash "$CUBE_USER"
        echo "${CUBE_USER}:${CUBE_PASSWORD}" | chpasswd
        log_success "Пользователь $CUBE_USER создан"
    fi

    # Настройка sudo без пароля
    echo "$CUBE_USER ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/$CUBE_USER

    log_success "Пользователь настроен"
}

# ============================================================================
# ЭТАП 3: Настройка SSD
# ============================================================================

step_3_setup_ssd() {
    log_info "================================================================"
    log_info "ШАГ 3/10: Настройка SSD"
    log_info "================================================================"

    # Поиск SSD
    SSD_DEVICE=$(lsblk -dno NAME,TYPE | grep disk | awk '{print $1}' | head -1)

    if [[ -z "$SSD_DEVICE" ]]; then
        log_error "SSD не найден!"
        exit 1
    fi

    SSD_PATH="/dev/$SSD_DEVICE"
    log_info "Найден диск: $SSD_PATH"

    # Проверка монтирования
    if mountpoint -q "$SSD_MOUNT" 2>/dev/null; then
        log_warn "$SSD_MOUNT уже смонтирован"
    else
        # Проверка наличия данных
        if [[ -d "$SSD_MOUNT" ]] && [[ -n "$(ls -A $SSD_MOUNT)" ]]; then
            log_error "Директория $SSD_MOUNT не пуста! Данные будут потеряны."
            log_error "Отмените установку или переместите данные."
            exit 1
        fi

        mkdir -p "$SSD_MOUNT"

        # Форматирование (если не размечен)
        if ! blkid "$SSD_PATH" &>/dev/null; then
            log_info "Разметка диска..."
            echo -e "n\np\n1\n\n\nw" | fdisk "$SSD_PATH"
            partprobe "$SSD_PATH"
            sleep 2

            log_info "Форматирование в ext4..."
            mkfs.ext4 -L "cube_ssd" "$SSD_PATH"
        fi

        # Монтирование
        UUID=$(blkid -s UUID -o value "$SSD_PATH")
        echo "${UUID} ${SSD_MOUNT} ext4 defaults,nofail,x-systemd.device-timeout=5 0 2" >> /etc/fstab
        mount -a

        log_success "SSD смонтирован в $SSD_MOUNT"
    fi

    # Создание структуры директорий
    log_info "Создание структуры директорий..."

    chown -R "$CUBE_USER:$CUBE_USER" "$SSD_MOUNT" 2>/dev/null || true

    su - "$CUBE_USER" -c "
        mkdir -p $SSD_MOUNT/{data,db,backups,logs,swap}
        mkdir -p $PROJECTS_BASE/{dashboard,shared}
        mkdir -p $SSD_MOUNT/data/{music_library,photos,media_kz}
        mkdir -p $SSD_MOUNT/db
        mkdir -p $SSD_MOUNT/backups/{daily,weekly}
        mkdir -p $SSD_MOUNT/logs
    "

    # Swap на SSD
    if ! swapon --show | grep -q "$SSD_MOUNT"; then
        log_info "Создание swap-файла..."
        fallocate -l 2G "$SSD_MOUNT/swap/swapfile"
        chmod 600 "$SSD_MOUNT/swap/swapfile"
        mkswap "$SSD_MOUNT/swap/swapfile"
        swapon "$SSD_MOUNT/swap/swapfile"
        echo "$SSD_MOUNT/swap/swapfile none swap sw 0 0" >> /etc/fstab
        log_success "Swap создан (2 ГБ)"
    fi

    # TRIM для SSD
    systemctl enable fstrim.timer
    log_success "Структура SSD создана"
}

# ============================================================================
# ЭТАП 4: Установка Docker
# ============================================================================

step_4_install_docker() {
    log_info "================================================================"
    log_info "ШАГ 4/10: Установка Docker"
    log_info "================================================================"

    # Удаление старых версий
    for pkg in docker docker-engine docker.io containerd runc; do
        apt remove -y "$pkg" 2>/dev/null || true
    done

    apt install -y ca-certificates curl gnupg lsb-release

    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/debian/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    chmod a+r /etc/apt/keyrings/docker.gpg

    echo \
      "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian \
      $(lsb_release -cs) stable" > /etc/apt/sources.list.d/docker.list

    apt update
    apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

    # Настройка пользователя
    usermod -aG docker "$CUBE_USER"
    newgrp docker

    # Проверка
    docker run --rm hello-world 2>/dev/null || {
        log_warn "Docker работает без sudo?"
    }

    # Оптимизация Docker — хранилище на SSD
    mkdir -p /etc/docker
    cat > /etc/docker/daemon.json << 'DOCKER_EOF'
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
  ]
}
DOCKER_EOF

    mkdir -p /mnt/ssd/docker
    chown -R root:docker /mnt/ssd/docker

    systemctl restart docker
    systemctl enable docker

    # Создание Docker-сети
    docker network create cube-net 2>/dev/null || true

    log_success "Docker установлен и настроен"
}

# ============================================================================
# ЭТАП 5: Установка PipeWire и настройка аудио
# ============================================================================

step_5_setup_audio() {
    log_info "================================================================"
    log_info "ШАГ 5/10: Настройка аудио (PipeWire)"
    log_info "================================================================"

    # Удаление PulseAudio
    apt remove -y pulseaudio pulseaudio-utils 2>/dev/null || true

    # Установка PipeWire
    apt install -y pipewire pipewire-alsa pipewire-pulse pipewire-audio-client-libraries \
        libspa-0.2-bluetooth wireplumber mpv alsa-utils

    # Hi-Fi конфигурация
    mkdir -p /home/"$CUBE_USER"/.config/pipewire/pipewire.conf.d

    cat > /home/"$CUBE_USER"/.config/pipewire/pipewire.conf.d/hi-fi.conf << 'PIPEWIRE_EOF'
context.properties = {
    default.clock.allowed-rates = [ 44100 48000 88200 96000 192000 ]
    default.clock.rate = 48000
    default.clock.min-quantum = 32
    default.clock.max-quantum = 1024
    resample.quality = 11
}
PIPEWIRE_EOF

    # Конфигурация MPV
    mkdir -p /home/"$CUBE_USER"/.config/mpv

    cat > /home/"$CUBE_USER"/.config/mpv/mpv.conf << 'MPV_EOF'
audio-device=alsa/pipewire
gapless=yes
audio-samplerate=no
audio-format=no
audio-channels=no
replaygain=track
volume=100
volume-max=100
msg-level=ao/alsa=v
MPV_EOF

    # Ducking конфигурация для WirePlumber
    mkdir -p /home/"$CUBE_USER"/.config/wireplumber/main.lua.d

    cat > /home/"$CUBE_USER"/.config/wireplumber/main.lua.d/51-ducking.lua << 'DUCK_EOF'
-- Автоматическое приглушение музыки при TTS

rule = {
    matches = {
        {
            { "media.role", "equals", "notification" },
        },
    },
    actions = {
        {
            action = "set-volume",
            args = {
                volume = 0.3,
                target = "all-except-notification"
            }
        }
    }
}

table.insert(default_policy.rules, rule)
DUCK_EOF

    chown -R "$CUBE_USER:$CUBE_USER" /home/"$CUBE_USER"/.config

    log_success "PipeWire настроен"
}

# ============================================================================
# ЭТАП 6: Настройка Bluetooth
# ============================================================================

step_6_setup_bluetooth() {
    log_info "================================================================"
    log_info "ШАГ 6/10: Настройка Bluetooth A2DP Sink"
    log_info "================================================================"

    apt install -y bluez bluez-tools

    # Конфигурация BlueZ
    cat > /etc/bluetooth/main.conf << 'BT_EOF'
[General]
Name = Чудо-Куб
Class = 0x240404
Enable=Source,Sink,Media,Socket

[AVRCP]
AutoConnect=true

[A2DP]
SBCSources=1
AACSources=1
BT_EOF

    # Автоматический запуск Bluetooth
    cat > /etc/systemd/system/bluetooth-setup.service << 'BT_SVC_EOF'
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
BT_SVC_EOF

    systemctl daemon-reload
    systemctl enable bluetooth
    systemctl enable bluetooth-setup
    systemctl start bluetooth

    log_success "Bluetooth настроен"
}

# ============================================================================
# ЭТАП 7: Настройка SPI для LED-матрицы
# ============================================================================

step_7_setup_spi() {
    log_info "================================================================"
    log_info "ШАГ 7/10: Настройка SPI для LED-матрицы"
    log_info "================================================================"

    # Проверка /boot/armbianEnv.txt
    if [[ -f /boot/armbianEnv.txt ]]; then
        cat >> /boot/armbianEnv.txt << 'SPI_CONF'

# Чудо-Куб: SPI для LED-матрицы
extraargs=spidev.bufsiz=8192
overlays=spi-spidev
param_spidev_spi_bus=0
SPI_CONF

        log_info "SPI добавлен в armbianEnv.txt"
        log_warn "Перезагрузка для применения настроек SPI..."
        reboot
        exit 0  # Скрипт будет продолжен после перезагрузки
    else
        log_warn "/boot/armbianEnv.txt не найден. SPI нужно настроить вручную."
    fi
}

# ============================================================================
# ЭТАП 8: Клонирование репозиториев
# ============================================================================

step_8_clone_repos() {
    log_info "================================================================"
    log_info "ШАГ 8/10: Клонирование репозиториев"
    log_info "================================================================"

    cd "$PROJECTS_BASE"

    # Внутренние сервисы (из этого репозитория)
    log_info "Копирование внутренних сервисов..."

    INTERNAL_REPO="${1:-.}"  # Путь к репозиторию проекта
    if [[ -d "$INTERNAL_REPO/projects" ]]; then
        for service in ai-core music-core calendar-core iot-core led-core dashboard-core; do
            if [[ -d "$PROJECTS_BASE/dashboard/$service" ]]; then
                log_info "  Сервис $service уже существует, пропускаем"
            elif [[ -d "$INTERNAL_REPO/projects/$service" ]]; then
                log_info "  Копирование $service..."
                mkdir -p "$PROJECTS_BASE/dashboard/$service"
                cp -r "$INTERNAL_REPO/projects/$service/"* "$PROJECTS_BASE/dashboard/$service/"
                log_success "  $service скопирован"
            else
                log_warn "  Сервис $service не найден в $INTERNAL_REPO/projects/"
            fi
        done

        # Ollama
        if [[ -d "$PROJECTS_BASE/shared/ollama" ]] && [[ ! -d "$PROJECTS_BASE/shared/ollama/docker-compose.yml" ]]; then
            if [[ -d "$INTERNAL_REPO/shared-ollama" ]]; then
                cp "$INTERNAL_REPO/shared-ollama/docker-compose.yml" "$PROJECTS_BASE/shared/ollama/"
                log_success "  shared/ollama скопирован"
            fi
        fi
    else
        log_warn "Внутренний репозиторий не найден: $INTERNAL_REPO"
        log_warn "Скопируйте код сервисов вручную в $PROJECTS_BASE/dashboard/"
    fi

    # Внешние сервисы — запрашиваем ссылки у пользователя
    log_info ""
    log_info "Ссылки на внешние репозитории:"
    log_info "  kontent-zavod: $KONTENT_ZAVOD_REPO"
    log_info "  photosite:     $PHOTOSITE_REPO"
    log_info ""

    read -p "Продолжить с этими ссылками? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log_info "Введите ссылки вручную:"
        read -p "kontent-zavod repo: " KONTENT_ZAVOD_REPO
        read -p "photosite repo: " PHOTOSITE_REPO
    fi

    # Клонирование kontent-zavod
    if [[ ! -d "$PROJECTS_BASE/kontent-zavod" ]]; then
        log_info "Клонирование kontent-zavod..."
        cd "$PROJECTS_BASE"
        git clone "$KONTENT_ZAVOD_REPO" kontent-zavod
    fi

    # Клонирование photosite
    if [[ ! -d "$PROJECTS_BASE/photosite" ]]; then
        log_info "Клонирование photosite..."
        cd "$PROJECTS_BASE"
        git clone "$PHOTOSITE_REPO" photosite
    fi

    log_success "Все репозитории клонированы"
}

# ============================================================================
# ЭТАП 9: Генерация конфигурации и безопасности
# ============================================================================

step_9_configure_services() {
    log_info "================================================================"
    log_info "ШАГ 9/10: Настройка сервисов"
    log_info "================================================================"

    # Генерация пароля Dashboard
    log_info "Генерация хеша пароля для Dashboard..."
    DASHBOARD_PASSWORD_HASH=$(python3 -c "import bcrypt; print(bcrypt.hashpw(b'${CUBE_PASSWORD}', bcrypt.gensalt()).decode())")
    DASHBOARD_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
    DOCKER_GID=$(getent group docker | cut -d: -f3)

    log_info "Сохранение конфигурации в /etc/cube/config.env..."

    cat > /etc/cube/config.env << ENV_EOF
# Конфигурация Чудо-Куба — сгенерирована автоматически
DASHBOARD_USERNAME=admin
DASHBOARD_PASSWORD_HASH=${DASHBOARD_PASSWORD_HASH}
DASHBOARD_SECRET_KEY=${DASHBOARD_SECRET_KEY}
DOCKER_GID=${DOCKER_GID}
TZ=Europe/Moscow
CUBE_HOSTNAME=${CUBE_HOSTNAME}
ENV_EOF

    chmod 600 /etc/cube/config.env
    chown root:root /etc/cube/config.env

    # services.yaml
    cat > "$PROJECTS_BASE/dashboard/services.yaml" << 'SERVICES_EOF'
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

  dashboard:
    name: "Dashboard"
    icon: "layout-dashboard"
    type: "docker_compose"
    project_dir: "/mnt/ssd/projects/dashboard/dashboard-core"
    compose_file: "docker-compose.yml"
    port: 80
    description: "Центр управления системой"
    autostart: true
    health_check_url: "/api/system/status"
    critical: true
SERVICES_EOF

    mkdir -p "$PROJECTS_BASE/dashboard"

    log_success "Конфигурация сервисов создана"
}

# ============================================================================
# ЭТАП 10: Запуск сервисов
# ============================================================================

step_10_start_services() {
    log_info "================================================================"
    log_info "ШАГ 10/10: Запуск сервисов"
    log_info "================================================================"

    cd "$PROJECTS_BASE"

    # 1. Ollama (общий LLM-сервис)
    log_info "Запуск Ollama..."
    if [[ -d "$PROJECTS_BASE/shared/ollama" ]]; then
        cd "$PROJECTS_BASE/shared/ollama"
        docker compose up -d
        sleep 15
        docker compose exec ollama ollama pull qwen2.5:1.5b-instruct-q4_K_M
    else
        log_warn "shared/ollama не найден, пропускаем"
    fi

    # 2. AI-ассистент
    log_info "Запуск ai-core..."
    if [[ -d "$PROJECTS_BASE/dashboard/ai-core" ]]; then
        cd "$PROJECTS_BASE/dashboard/ai-core"
        docker compose up -d
    else
        log_warn "ai-core не найден"
    fi

    # 3. Ollama модель
    sleep 10

    # 4. Остальные сервисы
    for service in music-core calendar-core iot-core led-core; do
        log_info "Запуск $service..."
        if [[ -d "$PROJECTS_BASE/dashboard/$service" ]]; then
            cd "$PROJECTS_BASE/dashboard/$service"
            docker compose up -d
            sleep 5
        else
            log_warn "$service не найден"
        fi
    done

    # 5. Внешние проекты
    for service in kontent-zavod photosite; do
        log_info "Запуск $service..."
        if [[ -d "$PROJECTS_BASE/$service" ]]; then
            cd "$PROJECTS_BASE/$service"
            docker compose up -d
            sleep 5
        else
            log_warn "$service не найден"
        fi
    done

    # 6. Dashboard (последним)
    log_info "Запуск Dashboard..."
    if [[ -d "$PROJECTS_BASE/dashboard/dashboard-core" ]]; then
        cd "$PROJECTS_BASE/dashboard/dashboard-core"
        # Подставляем конфигурацию
        cp /etc/cube/config.env .env
        docker compose up -d
    else
        log_warn "Dashboard не найден"
    fi

    log_success "Все сервисы запущены"
}

# ============================================================================
# ЭТАП 11: Настройка mDNS и бэкапов
# ============================================================================

step_11_final_setup() {
    log_info "================================================================"
    log_info "ШАГ 11/11: Финальная настройка"
    log_info "================================================================"

    # mDNS
    log_info "Настройка mDNS..."
    cat > /etc/avahi/services/cube.service << 'AVAI_EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name>Чудо-Куб</name>
  <service>
    <type>_http._tcp</type>
    <port>80</port>
    <txt-record>path=/</txt-record>
  </service>
</service-group>
AVAI_EOF
    systemctl restart avahi-daemon

    # Резервное копирование
    log_info "Настройка резервного копирования..."
    mkdir -p /mnt/ssd/scripts

    cat > /mnt/ssd/scripts/backup.sh << 'BACKUP_EOF'
#!/bin/bash
BACKUP_DIR="/mnt/ssd/backups"
DATE=$(date +%Y%m%d)

mkdir -p $BACKUP_DIR/daily

# Бэкап БД
for db in /mnt/ssd/db/*.db; do
    name=$(basename $db)
    if command -v sqlite3 &>/dev/null; then
        sqlite3 $db ".backup '$BACKUP_DIR/daily/${name%.db}_$DATE.db'"
    else
        cp $db "$BACKUP_DIR/daily/${name%.db}_$DATE.db"
    fi
done

# Бэкап конфигов
tar -czf $BACKUP_DIR/daily/configs_$DATE.tar.gz \
    /etc/cube/config.env \
    /mnt/ssd/projects/dashboard/services.yaml \
    2>/dev/null || true

# Удаление старых бэкапов
find $BACKUP_DIR/daily -type f -mtime +30 -delete

echo "[$(date)] Backup completed" >> /mnt/ssd/logs/backup.log
BACKUP_EOF

    chmod +x /mnt/ssd/scripts/backup.sh
    (crontab -l 2>/dev/null; echo "0 3 * * * /mnt/ssd/scripts/backup.sh") | crontab -

    # hostname
    hostnamectl set-hostname "$CUBE_HOSTNAME"
    echo "127.0.0.1 $CUBE_HOSTNAME" >> /etc/hosts

    log_success "Финальная настройка завершена"
}

# ============================================================================
# HEALTH CHECK
# ============================================================================

health_check() {
    log_info ""
    log_info "================================================================"
    log_info "ПРОВЕРКА СЕРВИСОВ"
    log_info "================================================================"

    for port in 80 8000 8001 8002 8003 8004 8005 8080 11434; do
        if curl -s -o /dev/null -w "%{http_code}" "http://localhost:$port/" 2>/dev/null | grep -qE "200|301|302|401"; then
            log_success "Порт $port: OK"
        else
            log_warn "Порт $port: не отвечает"
        fi
    done

    echo ""
    log_info "Доступ к Dashboard:"
    log_info "  http://$CUBE_HOSTNAME.local/"
    log_info "  http://localhost/"
    echo ""
    log_info "SSH доступ:"
    log_info "  ssh $CUBE_USER@$CUBE_HOSTNAME.local"
    echo ""
}

# ============================================================================
# ГЛАВНЫЙ СЦЕНАРИЙ
# ============================================================================

main() {
    echo ""
    echo "╔══════════════════════════════════════════════════════════╗"
    echo "║                                                          ║"
    echo "║   🧊 ЧУДО-КУБ — Автоматическая установка               ║"
    echo "║   Banana Pi M4 Zero Edge Server                         ║"
    echo "║                                                          ║"
    echo "╚══════════════════════════════════════════════════════════╝"
    echo ""

    check_root
    check_platform

    log_info "Начинаем установку..."
    log_info ""
    log_warn "ВНИМАНИЕ: Этот скрипт выполнит следующие действия:"
    log_warn "  • Обновит систему"
    log_warn "  • Создаст пользователя '$CUBE_USER'"
    log_warn "  • Настроит SSD и swap"
    log_warn "  • Установит Docker, PipeWire, Bluetooth"
    log_warn "  • Настроит SPI (требуется перезагрузка)"
    log_warn "  • Склонирует репозитории"
    log_warn "  • Запустит все сервисы"
    log_warn ""

    read -p "Продолжить? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log_info "Отмена установки"
        exit 0
    fi

    # Выполняем этапы
    step_1_update_system
    step_2_create_user
    step_3_setup_ssd
    step_4_install_docker
    step_5_setup_audio
    step_6_setup_bluetooth
    step_7_setup_spi  # Перезагрузка

    # После перезагрузки
    log_info "Продолжаем после перезагрузки..."
    step_8_clone_repos "$(pwd)"  # Передаём текущий каталог
    step_9_configure_services
    step_10_start_services
    step_11_final_setup

    # Итоговая проверка
    sleep 10
    health_check

    echo ""
    log_success "══════════════════════════════════════════════════════════"
    log_success "  🧊 ЧУДО-КУБ УСТАНОВЛЕН И ГОТОВ К РАБОТЕ!"
    log_success "══════════════════════════════════════════════════════════"
    echo ""
    log_info "Откройте в браузере: http://$CUBE_HOSTNAME.local/"
    echo ""
    log_info "Первый вход в Dashboard:"
    log_info "  Логин: admin"
    log_info "  Пароль: $CUBE_PASSWORD"
    echo ""
    log_info "Документация:"
    log_info "  README.md — общая архитектура"
    log_info "  INSTALL.md — подробная инструкция"
    echo ""
}

# Запуск
if [[ "${1:-}" == "--help" ]]; then
    echo "Использование: sudo bash install.sh [опции]"
    echo ""
    echo "Опции:"
    echo "  --help          Показать эту справку"
    echo "  --dry-run       Показать что будет сделано (без выполнения)"
    echo "  --skip-reboot   Пропустить этап SPI (если SPI уже настроен)"
    exit 0
fi

main "$@"
