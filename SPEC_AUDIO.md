# 🎧 SPEC_AUDIO.md — Техническое задание на аудио-подсистему

## 📋 Содержание
1. [Обзор модуля](#1-обзор-модуля)
2. [Цели и ограничения](#2-цели-и-ограничения)
3. [Архитектура аудио-тракта](#3-архитектура-аудио-тракта)
4. [PipeWire конфигурация](#4-pipewire-конфигурация)
5. [Режимы вывода звука](#5-режимы-вывода-звука)
6. [Bluetooth A2DP Sink](#6-bluetooth-a2dp-sink)
7. [Ducking и приоритеты](#7-ducking-и-приоритеты)
8. [Управление громкостью](#8-управление-громкостью)
9. [Интеграция с сервисами](#9-интеграция-с-сервисами)
10. [Аппаратные требования](#10-аппаратные-требования)
11. [API аудио-контроллера](#11-api-аудио-контроллера)
12. [Требования к ресурсам](#12-требования-к-ресурсам)
13. [Конфигурация](#13-конфигурация)
14. [Логирование и отладка](#14-логирование-и-отладка)
15. [Критерии приёмки](#15-критерии-приёмки)
16. [План реализации](#16-план-реализации)

---

## 1. Обзор модуля

**Аудио-подсистема** — централизованное управление звуковым трактом Чудо-Куба, обеспечивающее:

- Hi-Fi воспроизведение через USB аудиокарту 5.1 (bit-perfect до 192 kHz / 24 bit)
- Гибкую маршрутизацию звука: локально на кубе / на клиентском устройстве / через Bluetooth
- Режим Bluetooth A2DP Sink (куб как Bluetooth-колонка для телефона)
- Автоматическое приглушение (ducking) музыки при голосовых уведомлениях AI-ассистента
- Приоритетную систему аудио-событий (музыка < TTS < будильник < критическое уведомление)
- Управление громкостью через единый API
- Мониторинг состояния аудио-устройств

**Ключевой принцип:** максимальное качество звука (Hi-Fi) при минимальной задержке и полной прозрачности управления для пользователя. Аудио-подсистема не кодирует/декодирует звук — она только маршрутизирует потоки.

---

## 2. Цели и ограничения

### Цели
1. Обеспечить Hi-Fi качество воспроизведения (bit-perfect для lossless форматов)
2. Поддержать три режима вывода: локальный (куб), клиентский (браузер), Bluetooth
3. Реализовать Bluetooth A2DP Sink (приём звука с телефона)
4. Автоматическое ducking при голосовых уведомлениях
5. Приоритетная система аудио-событий
6. Единый API для управления громкостью и маршрутизацией
7. Мониторинг состояния аудио-устройств (online/offline, sample rate, format)

### Ограничения платформы
| Параметр | Значение | Следствие |
|----------|----------|-----------|
| CPU | ARM64 4-core | Без тяжёлого DSP, только маршрутизация |
| RAM | 4 ГБ | Буферы PipeWire компактные |
| USB Audio | 5.1 канал | Поддержка многоканального звука |
| Bluetooth | BlueZ + PipeWire | A2DP Sink требует правильной настройки |
| Реальное время | Linux не RT | Задержка ~10-20 мс приемлема |

### Ограничения качества
- Bit-perfect только для форматов без потерь (FLAC, WAV, ALAC)
- Для MP3/AAC/OGG — прямая отдача файла (декодирование на клиенте или в MPV)
- Максимальная частота дискретизации: 192 kHz (ограничение USB аудиокарты)
- Максимальная разрядность: 24 bit
- Bluetooth A2DP: кодеки SBC (обязательно), aptX/ AAC (опционально, зависит от устройства)

---

## 3. Архитектура аудио-тракта

```
┌─────────────────────────────────────────────────────────────┐
│                    Banana Pi M4 Zero                         │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              PipeWire Audio Server                    │  │
│  │                                                       │  │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐    │  │
│  │  │  Sink:     │  │  Sink:     │  │  Source:   │    │  │
│  │  │  USB Audio │  │  Bluetooth │  │  Microphone│    │  │
│  │  │  5.1       │  │  A2DP      │  │  (USB)     │    │  │
│  │  │  (output)  │  │  (input)   │  │  (input)   │    │  │
│  │  └────────────┘  └────────────┘  └────────────┘    │  │
│  │         ▲                ▲               │          │  │
│  │         │                │               │          │  │
│  │  ┌──────┴────────────────┴───────────────┼──────┐  │  │
│  │  │         Audio Streams (потоки)        │      │  │  │
│  │  │  ┌─────────┐  ┌─────────┐  ┌────────┐│      │  │  │
│  │  │  │  MPV    │  │  TTS    │  │  BT    ││      │  │  │
│  │  │  │ (music) │  │ (ai-    │  │ A2DP   ││      │  │  │
│  │  │  │         │  │  core)  │  │ input  ││      │  │  │
│  │  │  └─────────┘  └─────────┘  └────────┘│      │  │  │
│  │  └───────────────────────────────────────┼──────┘  │  │
│  │                                          │          │  │
│  │  ┌───────────────────────────────────────┴──────┐  │  │
│  │  │         WirePlumber (менеджер сессий)        │  │  │
│  │  │  • Маршрутизация потоков                     │  │  │
│  │  │  • Ducking (приглушение)                     │  │  │
│  │  │  • Приоритеты streams                        │  │  │
│  │  │  • Управление громкостью                     │  │  │
│  │  └──────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  USB Audio   │  │  Bluetooth   │  │  Microphone  │     │
│  │  Card 5.1    │  │  Adapter     │  │  (USB)       │     │
│  │  (output)    │  │  (BT + A2DP) │  │  (input)     │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
```

### Потоки данных

**Сценарий A: Локальное Hi-Fi воспроизведение**
```
music-core → POST /api/music/play (target=cube)
→ FastAPI запускает MPV subprocess
→ MPV → PipeWire sink (USB Audio 5.1)
→ USB Audio Card → Колонки 5.1
→ Звук на колонках куба
```

**Сценарий B: Клиентский стриминг**
```
Dashboard UI → POST /api/music/play (target=client)
→ FastAPI возвращает URL: /api/music/stream/{track_id}
→ Браузер → <audio src="..."> → HTTP GET
→ FileResponse (bit-perfect) → Браузер декодирует
→ Динамики клиента (телефон/ноутбук)
```

**Сценарий C: Bluetooth A2DP Sink**
```
Телефон → Bluetooth A2DP → BlueZ → PipeWire sink (Bluetooth A2DP)
→ WirePlumber маршрутизирует → PipeWire sink (USB Audio 5.1)
→ USB Audio Card → Колонки 5.1
→ Звук с телефона на колонках куба
```

**Сценарий D: Ducking при TTS**
```
AI-ассистент → POST /api/audio/duck (enabled=true)
→ WirePlumber: приглушить MPV stream до 30%
→ TTS генерирует речь → PipeWire sink (USB Audio)
→ Звук: музыка тихо + речь громко
→ AI-ассистент → POST /api/audio/duck (enabled=false)
→ WirePlumber: вернуть громкость MPV к 100%
```

---

## 4. PipeWire конфигурация

### 4.1. Установка пакетов (Armbian)

```bash
sudo apt update
sudo apt install -y \
    pipewire \
    pipewire-alsa \
    pipewire-pulse \
    pipewire-audio-client-libraries \
    libspa-0.2-bluetooth \
    wireplumber \
    bluez \
    bluez-tools
```

### 4.2. Основная конфигурация PipeWire

**Файл:** `~/.config/pipewire/pipewire.conf.d/hi-fi.conf`

```ini
context.properties = {
    # Поддерживаемые частоты дискретизации
    default.clock.allowed-rates = [ 44100 48000 88200 96000 192000 ]
    
    # Частота по умолчанию (если устройство не поддерживает другую)
    default.clock.rate = 48000
    
    # Минимальный квант (буфер) для низкой задержки
    default.clock.min-quantum = 32
    
    # Максимальный квант для стабильности
    default.clock.max-quantum = 1024
    
    # Качество ресемплинга (11 = sinc-best, высшее качество)
    resample.quality = 11
    
    # Включить профессиональный режим (больше контроля)
    mem.warn-mlock = true
    mem.allow-mlock = true
}

context.spa-libs = {
    audio.convert.* = audioconvert/libspa-audioconvert
    avb.*           = avb/libspa-avb
    api.alsa.*      = alsa/libspa-alsa
    api.bluez5.*    = bluez5/libspa-bluez5
    api.v4l2.*      = v4l2/libspa-v4l2
    api.libcamera.* = libcamera/libspa-libcamera
}

context.modules = [
    { name = libpipewire-module-rtkit
        args = {
            nice.level = -11
            rt.prio = 88
            rt.time.soft = 2000000
            rt.time.hard = 2000000
        }
        flags = [ ifexists nofail ]
    }
    { name = libpipewire-module-protocol-native }
    { name = libpipewire-module-profiler }
    { name = libpipewire-module-metadata }
    { name = libpipewire-module-protocol-pulse }
]
```

### 4.3. Конфигурация WirePlumber для ducking

**Файл:** `~/.config/wireplumber/main.lua.d/51-ducking.lua`

```lua
-- Автоматическое приглушение музыки при голосовых уведомлениях

rule = {
    matches = {
        {
            -- Матч для TTS потоков (ai-core)
            { "media.role", "equals", "notification" },
        },
    },
    actions = {
        -- Приглушить все другие потоки на 70%
        {
            action = "set-volume",
            args = {
                volume = 0.3,  -- 30% громкости
                target = "all-except-notification"
            }
        }
    }
}

-- Применение правила
table.insert(default_policy.rules, rule)
```

### 4.4. Приоритеты аудио-потоков

**Файл:** `~/.config/wireplumber/main.lua.d/50-priorities.lua`

```lua
-- Приоритеты аудио-потоков (чем выше, тем важнее)

priorities = {
    ["critical"] = 100,    -- Будильники, критические уведомления
    ["notification"] = 80, -- TTS, обычные уведомления
    ["music"] = 50,        -- Музыка
    ["ambient"] = 30,      -- Фоновые звуки
}

-- Назначение приоритетов по media.role
rule = {
    matches = {
        {
            { "media.role", "equals", "critical" },
        },
    },
    actions = {
        {
            action = "set-priority",
            args = { priority = priorities["critical"] }
        }
    }
}

table.insert(default_policy.rules, rule)
```

---

## 5. Режимы вывода звука

### 5.1. Режим A: Локальный Hi-Fi (куб)

**Когда используется:** Пользователь слушает музыку через колонки, подключённые к кубу.

**Цепочка:**
```
music-core → MPV → PipeWire → USB Audio 5.1 → Колонки
```

**Реализация:**

```python
# music-core
import subprocess
import asyncio

class LocalPlayer:
    def __init__(self):
        self.mpv_process = None
        self.mpv_socket = "/tmp/mpv-socket"
    
    async def play(self, track_path: str, device: str = "pulse"):
        """Запустить локальное воспроизведение через MPV."""
        
        # Остановка предыдущего воспроизведения
        if self.mpv_process:
            await self.stop()
        
        # Запуск MPV с bit-perfect параметрами
        self.mpv_process = await asyncio.create_subprocess_exec(
            "mpv",
            "--no-video",
            f"--audio-device={device}",
            "--gapless=yes",
            "--audio-samplerate=no",      # Не ресемплировать
            "--audio-format=no",          # Не менять формат
            "--audio-channels=no",        # Не менять каналы
            f"--input-ipc-server={self.mpv_socket}",
            track_path,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL
        )
        
        return {"status": "playing", "pid": self.mpv_process.pid}
    
    async def pause(self):
        """Пауза через MPV IPC."""
        await self._mpv_command("set", "pause", True)
    
    async def resume(self):
        """Возобновление через MPV IPC."""
        await self._mpv_command("set", "pause", False)
    
    async def stop(self):
        """Остановка MPV."""
        if self.mpv_process:
            self.mpv_process.terminate()
            await self.mpv_process.wait()
            self.mpv_process = None
    
    async def seek(self, position_seconds: float):
        """Перемотка через MPV IPC."""
        await self._mpv_command("seek", position_seconds, "absolute")
    
    async def set_volume(self, level: int):
        """Установка громкости (0-100)."""
        await self._mpv_command("set", "volume", level)
    
    async def _mpv_command(self, *args):
        """Отправка команды в MPV через IPC."""
        import socket
        import json
        
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.connect(self.mpv_socket)
            command = {"command": list(args)}
            sock.sendall(json.dumps(command).encode() + b"\n")
            response = sock.recv(4096)
            return json.loads(response)
        finally:
            sock.close()
    
    async def get_position(self) -> float:
        """Получить текущую позицию воспроизведения."""
        result = await self._mpv_command("get_property", "time-pos")
        return result.get("data", 0.0)
    
    async def get_duration(self) -> float:
        """Получить длительность трека."""
        result = await self._mpv_command("get_property", "duration")
        return result.get("data", 0.0)
```

**MPV конфигурация** (`~/.config/mpv/mpv.conf`):
```ini
# Hi-Fi параметры
audio-device=alsa/pipewire
gapless=yes
audio-samplerate=no
audio-format=no
audio-channels=no

# Нормализация громкости (опционально)
replaygain=track
replaygain-preamp=0

# Полная громкость (регулируется через PipeWire)
volume=100
volume-max=100

# Логирование (для отладки)
msg-level=ao/alsa=v
```

### 5.2. Режим B: Клиентский стриминг

**Когда используется:** Пользователь слушает через браузер на телефоне/ноутбуке.

**Цепочка:**
```
Dashboard UI → HTTP GET /api/music/stream/{id} → FileResponse → <audio> → Динамики клиента
```

**Реализация:**

```python
# music-core
from fastapi import APIRouter
from fastapi.responses import FileResponse
import mimetypes

router = APIRouter()

@router.get("/api/music/stream/{track_id}")
async def stream_track(track_id: int):
    """Bit-perfect стриминг аудиофайла."""
    
    track = await db.get_track(track_id)
    if not track:
        raise HTTPException(404, "Track not found")
    
    # Определение MIME-типа
    mime_type, _ = mimetypes.guess_type(track.file_path)
    if not mime_type:
        mime_type = "application/octet-stream"
    
    # Отдача файла с поддержкой Range requests
    return FileResponse(
        path=track.file_path,
        media_type=mime_type,
        filename=track.filename,
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "public, max-age=31536000",
            "Content-Disposition": f'inline; filename="{track.filename}"'
        }
    )
```

**Frontend (Dashboard):**
```html
<audio x-ref="audioElement"
       @timeupdate="position = $event.target.currentTime"
       @loadedmetadata="duration = $event.target.duration"
       @ended="next()">
</audio>

<script>
// При выборе target=client
async function playOnClient(trackId) {
    const url = `/proxy/music/api/music/stream/${trackId}`;
    this.$refs.audioElement.src = url;
    await this.$refs.audioElement.play();
}
</script>
```

### 5.3. Режим C: Bluetooth A2DP Sink

**Когда используется:** Телефон стримит музыку на куб как на Bluetooth-колонку.

**Цепочка:**
```
Телефон → Bluetooth A2DP → BlueZ → PipeWire → USB Audio 5.1 → Колонки
```

**Реализация:** См. раздел [6. Bluetooth A2DP Sink](#6-bluetooth-a2dp-sink)

---

## 6. Bluetooth A2DP Sink

### 6.1. Настройка BlueZ

**Файл:** `/etc/bluetooth/main.conf`

```ini
[General]
# Имя устройства
Name = Чудо-Куб

# Класс устройства (аудио-колонка)
Class = 0x240404

# Включить A2DP Sink
Enable=Source,Sink,Media,Socket

# Поддерживаемые кодеки
[AVRCP]
# Автоматическое воспроизведение при подключении
AutoConnect=true

[A2DP]
# Приоритет кодеков (SBC обязательно, aptX/AAC опционально)
SBCSources=1
AACSources=1
aptXSources=1
```

### 6.2. Настройка PipeWire для Bluetooth

**Файл:** `~/.config/pipewire/pipewire.conf.d/bluetooth.conf`

```ini
context.modules = [
    { name = libpipewire-module-bluez5
        args = {
            # Роль Bluetooth аудио
            bluez5.roles = [ a2dp_sink a2dp_source hfp_hf hfp_ag ]
            
            # Кодирование
            bluez5.codecs = [ sbc sbc_xq aac aptx aptx_hd aptx_ll aptx_ll_duplex faststream faststream_duplex ]
            
            # Автоподключение
            bluez5.autoswitch-profile = true
            
            # A2DP Sink (приём звука)
            bluez5.a2dp.sink = true
        }
    }
]
```

### 6.3. Управление Bluetooth через Python

```python
import subprocess
import re
import asyncio
from typing import List, Dict

class BluetoothManager:
    def __init__(self):
        self.discoverable = False
    
    async def get_status(self) -> Dict:
        """Получить статус Bluetooth."""
        result = subprocess.run(
            ['bluetoothctl', 'show'],
            capture_output=True, text=True
        )
        
        powered = 'Powered: yes' in result.stdout
        discoverable = 'Discoverable: yes' in result.stdout
        name_match = re.search(r'Name: (.+)', result.stdout)
        name = name_match.group(1) if name_match else 'Unknown'
        
        return {
            'enabled': powered,
            'discoverable': discoverable,
            'name': name
        }
    
    async def set_powered(self, enabled: bool):
        """Включить/выключить Bluetooth."""
        subprocess.run(['bluetoothctl', 'power', 'yes' if enabled else 'no'])
    
    async def set_discoverable(self, enabled: bool):
        """Сделать видимым для сопряжения."""
        subprocess.run(['bluetoothctl', 'discoverable', 'yes' if enabled else 'no'])
        self.discoverable = enabled
    
    async def set_name(self, name: str):
        """Установить имя устройства."""
        subprocess.run(['bluetoothctl', 'system-alias', name])
    
    async def scan(self, duration_sec: int = 10) -> List[Dict]:
        """Сканирование устройств."""
        subprocess.run(['bluetoothctl', 'scan', 'on'])
        await asyncio.sleep(duration_sec)
        subprocess.run(['bluetoothctl', 'scan', 'off'])
        
        result = subprocess.run(
            ['bluetoothctl', 'devices'],
            capture_output=True, text=True
        )
        
        devices = []
        for line in result.stdout.strip().split('\n'):
            if line:
                match = re.match(r'Device ([\w:]+) (.+)', line)
                if match:
                    devices.append({
                        'mac': match.group(1),
                        'name': match.group(2)
                    })
        return devices
    
    async def pair(self, mac: str) -> Dict:
        """Сопряжение с устройством."""
        # Сопряжение
        result = subprocess.run(
            ['bluetoothctl', 'pair', mac],
            capture_output=True, text=True
        )
        
        if 'Failed' in result.stdout:
            return {'status': 'error', 'message': result.stdout}
        
        # Доверие
        subprocess.run(['bluetoothctl', 'trust', mac])
        
        # Подключение
        result = subprocess.run(
            ['bluetoothctl', 'connect', mac],
            capture_output=True, text=True
        )
        
        if 'successful' in result.stdout:
            return {'status': 'ok', 'mac': mac}
        else:
            return {'status': 'error', 'message': result.stdout}
    
    async def disconnect(self, mac: str):
        """Отключить устройство."""
        subprocess.run(['bluetoothctl', 'disconnect', mac])
    
    async def remove(self, mac: str):
        """Удалить устройство из списка сопряжённых."""
        subprocess.run(['bluetoothctl', 'remove', mac])
    
    async def get_connected_devices(self) -> List[Dict]:
        """Получить список подключённых устройств."""
        result = subprocess.run(
            ['bluetoothctl', 'devices', 'Connected'],
            capture_output=True, text=True
        )
        
        devices = []
        for line in result.stdout.strip().split('\n'):
            if line:
                match = re.match(r'Device ([\w:]+) (.+)', line)
                if match:
                    devices.append({
                        'mac': match.group(1),
                        'name': match.group(2)
                    })
        return devices
    
    async def get_paired_devices(self) -> List[Dict]:
        """Получить список сопряжённых устройств."""
        result = subprocess.run(
            ['bluetoothctl', 'devices', 'Paired'],
            capture_output=True, text=True
        )
        
        devices = []
        for line in result.stdout.strip().split('\n'):
            if line:
                match = re.match(r'Device ([\w:]+) (.+)', line)
                if match:
                    devices.append({
                        'mac': match.group(1),
                        'name': match.group(2)
                    })
        return devices
```

### 6.4. Автоматическая маршрутизация Bluetooth → USB Audio

**Файл:** `~/.config/wireplumber/main.lua.d/52-bluetooth-routing.lua`

```lua
-- Автоматическая маршрутизация Bluetooth A2DP Sink → USB Audio

rule = {
    matches = {
        {
            -- Матч для Bluetooth A2DP Sink
            { "device.name", "matches", "bluez_*" },
            { "media.class", "equals", "Audio/Sink" },
        },
    },
    apply_properties = {
        -- Приоритет ниже USB Audio
        ["priority.session"] = 500,
    },
    actions = {
        {
            -- При появлении Bluetooth sink, маршрутизировать на USB Audio
            action = "route-to",
            args = {
                target = "alsa_output.usb-audio"
            }
        }
    }
}

table.insert(default_policy.rules, rule)
```

---

## 7. Ducking и приоритеты

### 7.1. Система приоритетов

| Приоритет | Роль | Пример |
|-----------|------|--------|
| 100 | `critical` | Будильник, критическое уведомление |
| 80 | `notification` | TTS, напоминание календаря |
| 50 | `music` | Музыка |
| 30 | `ambient` | Фоновые звуки |

### 7.2. Ducking при TTS

**Сценарий:** AI-ассистент говорит, музыка должна приглушаться.

**Реализация:**

```python
# audio-controller (отдельный сервис или часть dashboard)
import subprocess

class AudioController:
    async def set_ducking(self, enabled: bool, level: float = 0.3):
        """Приглушить музыку при TTS."""
        
        # Найти ID MPV потока в PipeWire
        mpv_stream_id = await self._find_stream_by_name("mpv")
        if not mpv_stream_id:
            return {"status": "error", "message": "MPV stream not found"}
        
        if enabled:
            # Приглушить до level (30%)
            volume = str(int(level * 100)) + "%"
            subprocess.run(['wpctl', 'set-volume', mpv_stream_id, volume])
        else:
            # Вернуть к 100%
            subprocess.run(['wpctl', 'set-volume', mpv_stream_id, "100%"])
        
        return {"status": "ok", "ducking": enabled, "level": level}
    
    async def _find_stream_by_name(self, name: str) -> str:
        """Найти ID потока по имени."""
        result = subprocess.run(
            ['wpctl', 'status'],
            capture_output=True, text=True
        )
        
        # Парсинг вывода wpctl status
        for line in result.stdout.split('\n'):
            if name in line and 'Sink' in line:
                # Извлечение ID (например, "42. mpv [vol=1.0]")
                match = re.match(r'\s*(\d+)\.', line)
                if match:
                    return match.group(1)
        
        return None
```

**Интеграция с AI-ассистентом:**

```python
# ai-core
async def speak_with_ducking(text: str):
    """TTS с автоматическим ducking музыки."""
    
    # Приглушить музыку
    await httpx.post("http://audio-controller:8006/api/audio/duck", json={
        "enabled": True,
        "level": 0.3
    })
    
    # Генерация и воспроизведение TTS
    audio_data = await tts.synthesize(text)
    await audio_player.play(audio_data, priority="notification")
    
    # Вернуть громкость музыки
    await httpx.post("http://audio-controller:8006/api/audio/duck", json={
        "enabled": False
    })
```

### 7.3. Приоритетные прерывания

**Сценарий:** Будильник прерывает музыку и TTS.

**Реализация:**

```python
async def play_critical_alarm(alarm_sound_path: str):
    """Воспроизведение критического будильника с прерыванием всего."""
    
    # Остановка музыки
    await music_player.stop()
    
    # Воспроизведение будильника с высоким приоритетом
    subprocess.Popen([
        "mpv",
        "--no-video",
        "--audio-device=pulse",
        "--volume=100",
        alarm_sound_path
    ], env={
        **os.environ,
        "PULSE_PROP_media.role": "critical"
    })
```

---

## 8. Управление громкостью

### 8.1. Глобальная громкость

```python
class VolumeController:
    async def set_master_volume(self, level: int):
        """Установка глобальной громкости (0-100)."""
        # Найти ID default sink
        result = subprocess.run(
            ['wpctl', 'status'],
            capture_output=True, text=True
        )
        
        # Поиск USB Audio sink
        for line in result.stdout.split('\n'):
            if 'USB Audio' in line and 'Sink' in line:
                match = re.match(r'\s*(\d+)\.', line)
                if match:
                    sink_id = match.group(1)
                    volume = str(level / 100.0)
                    subprocess.run(['wpctl', 'set-volume', sink_id, volume])
                    return {"status": "ok", "volume": level}
        
        return {"status": "error", "message": "USB Audio sink not found"}
    
    async def get_master_volume(self) -> int:
        """Получить текущую громкость."""
        result = subprocess.run(
            ['wpctl', 'status'],
            capture_output=True, text=True
        )
        
        for line in result.stdout.split('\n'):
            if 'USB Audio' in line and 'Sink' in line:
                match = re.search(r'vol:([\d.]+)', line)
                if match:
                    volume = float(match.group(1))
                    return int(volume * 100)
        
        return 0
    
    async def set_stream_volume(self, stream_name: str, level: int):
        """Установка громкости конкретного потока."""
        stream_id = await self._find_stream_by_name(stream_name)
        if stream_id:
            volume = str(level / 100.0)
            subprocess.run(['wpctl', 'set-volume', stream_id, volume])
            return {"status": "ok", "stream": stream_name, "volume": level}
        return {"status": "error", "message": f"Stream '{stream_name}' not found"}
```

### 8.2. API управления громкостью

```python
@router.post("/api/audio/volume/master")
async def set_master_volume(level: int):
    """Установка глобальной громкости."""
    return await volume_controller.set_master_volume(level)

@router.get("/api/audio/volume/master")
async def get_master_volume():
    """Получить текущую громкость."""
    volume = await volume_controller.get_master_volume()
    return {"volume": volume}

@router.post("/api/audio/volume/stream")
async def set_stream_volume(stream_name: str, level: int):
    """Установка громкости потока."""
    return await volume_controller.set_stream_volume(stream_name, level)

@router.post("/api/audio/duck")
async def set_ducking(enabled: bool, level: float = 0.3):
    """Приглушить музыку при TTS."""
    return await audio_controller.set_ducking(enabled, level)
```

---

## 9. Интеграция с сервисами

### 9.1. music-core

**Функции:**
- Локальное воспроизведение через MPV
- Клиентский стриминг через HTTP
- Управление громкостью
- Ducking при TTS

**Вызовы:**
```python
# Локальное воспроизведение
POST /api/music/play {"track_id": 42, "target": "cube"}

# Клиентский стриминг
POST /api/music/play {"track_id": 42, "target": "client"}
→ Response: {"url": "/api/music/stream/42"}

# Управление громкостью
POST /api/music/volume {"level": 75}

# Ducking
POST /api/music/duck {"enabled": true}
```

### 9.2. ai-core

**Функции:**
- TTS воспроизведение с приоритетом `notification`
- Ducking музыки при TTS
- Воспроизведение звуковых эффектов (wake-word detected, error)

**Вызовы:**
```python
# TTS с ducking
POST /api/ai/tts/speak {"text": "Привет!", "priority": "notification"}

# Звуковой эффект
POST /api/ai/audio/play {"sound": "wake_word_detected", "priority": "normal"}
```

### 9.3. calendar-core

**Функции:**
- Голосовые напоминания через TTS
- Звуковые уведомления

**Вызовы:**
```python
# Голосовое напоминание
POST /api/ai/tts/speak {
    "text": "Напоминаю: Встреча с командой через 15 минут",
    "priority": "notification"
}
```

### 9.4. dashboard

**Функции:**
- Глобальный плеер с выбором вывода
- Управление громкостью
- Настройки аудио-системы

**Вызовы:**
```python
# Переключение вывода
POST /api/audio/output/set {"target": "cube" | "client" | "bluetooth"}

# Управление громкостью
POST /api/audio/volume/master {"level": 80}

# Получение статуса
GET /api/audio/status
```

---

## 10. Аппаратные требования

### 10.1. USB аудиокарта 5.1

**Требования:**
- Поддержка Linux (ALSA/PipeWire)
- Частоты дискретизации: 44.1 / 48 / 88.2 / 96 / 192 kHz
- Разрядность: 16 / 24 bit
- Каналы: 5.1 (6 каналов)
- Подключение: USB 2.0+

**Рекомендуемые модели:**
- Creative Sound Blaster X3 (Hi-Fi, 7.1)
- ASUS Xonar U7 (5.1, хорошее качество)
- Бюджетные: USB 5.1 карты на чипе C-Media

### 10.2. Bluetooth адаптер

**Требования:**
- Bluetooth 4.0+ (поддержка A2DP Sink)
- Поддержка Linux (BlueZ)
- Поддержка кодеков: SBC (обязательно), aptX/AAC (опционально)

**Рекомендуемые модели:**
- Встроенный Bluetooth Banana Pi (если есть)
- USB Bluetooth 5.0 адаптеры (Realtek RTL8761B, Intel AX200)

### 10.3. Микрофон (для AI-ассистента)

**Требования:**
- USB микрофон или USB гарнитура
- Поддержка Linux (ALSA/PipeWire)
- Частота дискретизации: 16 kHz (достаточно для STT)

**Рекомендуемые модели:**
- USB-микрофоны (Blue Yeti, Fifine)
- Веб-камеры с микрофоном
- USB гарнитуры

### 10.4. Колонки

**Требования:**
- Активные колонки с входом 5.1 (или стерео)
- Для Hi-Fi: хорошие аудиопараметры (частотный диапазон, искажения)

**Рекомендуемые модели:**
- 5.1: Logitech Z906, Creative Inspire T6160
- Стерео: Edifier R1280T, PreSonus Eris E3.5

---

## 11. API аудио-контроллера

### 11.1. Управление выводом

```python
@router.post("/api/audio/output/set")
async def set_output(target: str):
    """Установить целевой вывод."""
    # target: "cube" | "client" | "bluetooth"
    return {"status": "ok", "target": target}

@router.get("/api/audio/output/current")
async def get_current_output():
    """Получить текущий вывод."""
    return {"target": "cube"}
```

### 11.2. Управление громкостью

```python
@router.post("/api/audio/volume/master")
async def set_master_volume(level: int):
    """Глобальная громкость (0-100)."""
    return await volume_controller.set_master_volume(level)

@router.get("/api/audio/volume/master")
async def get_master_volume():
    """Текущая громкость."""
    volume = await volume_controller.get_master_volume()
    return {"volume": volume}

@router.post("/api/audio/volume/stream")
async def set_stream_volume(stream_name: str, level: int):
    """Громкость потока."""
    return await volume_controller.set_stream_volume(stream_name, level)
```

### 11.3. Ducking

```python
@router.post("/api/audio/duck")
async def set_ducking(enabled: bool, level: float = 0.3):
    """Приглушить музыку."""
    return await audio_controller.set_ducking(enabled, level)
```

### 11.4. Bluetooth

```python
@router.get("/api/audio/bluetooth/status")
async def bluetooth_status():
    """Статус Bluetooth."""
    return await bluetooth_manager.get_status()

@router.post("/api/audio/bluetooth/discoverable")
async def set_discoverable(enabled: bool):
    """Видимость для сопряжения."""
    await bluetooth_manager.set_discoverable(enabled)
    return {"status": "ok"}

@router.post("/api/audio/bluetooth/scan")
async def scan_devices(duration_sec: int = 10):
    """Сканирование устройств."""
    devices = await bluetooth_manager.scan(duration_sec)
    return {"devices": devices}

@router.post("/api/audio/bluetooth/pair")
async def pair_device(mac: str):
    """Сопряжение."""
    return await bluetooth_manager.pair(mac)

@router.post("/api/audio/bluetooth/disconnect")
async def disconnect_device(mac: str):
    """Отключение."""
    await bluetooth_manager.disconnect(mac)
    return {"status": "ok"}

@router.get("/api/audio/bluetooth/connected")
async def get_connected_devices():
    """Подключённые устройства."""
    return await bluetooth_manager.get_connected_devices()
```

### 11.5. Статус

```python
@router.get("/api/audio/status")
async def audio_status():
    """Полный статус аудио-системы."""
    
    # PipeWire статус
    pipewire_status = subprocess.run(
        ['pw-cli', 'info', '0'],
        capture_output=True, text=True
    )
    
    # USB Audio статус
    usb_audio_info = await _get_usb_audio_info()
    
    # Bluetooth статус
    bluetooth_status = await bluetooth_manager.get_status()
    
    # Громкость
    master_volume = await volume_controller.get_master_volume()
    
    return {
        "pipewire_running": pipewire_status.returncode == 0,
        "usb_audio": usb_audio_info,
        "bluetooth": bluetooth_status,
        "master_volume": master_volume,
        "active_streams": await _get_active_streams()
    }
```

---

## 12. Требования к ресурсам

### RAM (пиковое потребление)
| Компонент | RAM |
|-----------|-----|
| PipeWire сервер | ~30 МБ |
| WirePlumber | ~15 МБ |
| BlueZ | ~10 МБ |
| MPV (при воспроизведении) | ~50 МБ |
| Audio Controller (FastAPI) | ~50 МБ |
| **ИТОГО** | **~155 МБ** |

### CPU
- Idle: ~1%
- Воспроизведение музыки (MPV): ~3%
- Bluetooth A2DP декодирование: ~5%
- Ducking переключение: < 1% кратковременно

### Диск
- Конфигурационные файлы: ~100 КБ
- Логи: ~2 МБ/день

### Сеть
- Bluetooth A2DP: ~300 Кбит/с (SBC), ~500 Кбит/с (aptX)
- Клиентский стриминг: зависит от формата (FLAC ~1.5 Мбит/с, MP3 ~0.3 Мбит/с)

---

## 13. Конфигурация

### `config.yaml` (audio-controller)

```yaml
service:
  name: "audio-controller"
  port: 8006
  log_level: "INFO"

pipewire:
  config_dir: "/home/pi/.config/pipewire"
  wireplumber_dir: "/home/pi/.config/wireplumber"

bluetooth:
  enabled: true
  adapter: "hci0"
  name: "Чудо-Куб"
  discoverable_on_startup: false
  autoconnect_known: true

ducking:
  enabled: true
  default_level: 0.3  # 30% громкости
  fade_duration_ms: 200  # Плавное затухание

volumes:
  master_default: 80
  music_default: 100
  tts_default: 100
  alarm_default: 100

devices:
  usb_audio:
    name: "USB Audio 5.1"
    priority: 1000
  bluetooth:
    name: "Bluetooth A2DP"
    priority: 500

integrations:
  music_core: "http://music-core:8001"
  ai_core: "http://ai-core:8002"
  dashboard: "http://dashboard:80"
```

---

## 14. Логирование и отладка

### Структура логов

```
[2026-11-13 14:32:01] [INFO] [audio] Audio controller started on :8006
[2026-11-13 14:32:02] [INFO] [pipewire] PipeWire running, version 0.3.65
[2026-11-13 14:32:02] [INFO] [bluetooth] BlueZ running, adapter hci0
[2026-11-13 14:32:05] [INFO] [volume] Master volume set to 80%
[2026-11-13 14:32:10] [INFO] [ducking] Music ducked to 30% (TTS active)
[2026-11-13 14:32:15] [INFO] [ducking] Music restored to 100%
[2026-11-13 14:32:20] [INFO] [bluetooth] Device paired: AA:BB:CC:DD:EE:FF (iPhone)
[2026-11-13 14:32:25] [INFO] [bluetooth] A2DP Sink connected, routing to USB Audio
[2026-11-13 14:32:30] [INFO] [output] Output switched to: cube
```

### Отладочные команды

```bash
# Статус PipeWire
pw-cli info 0
pw-top

# Список аудио-устройств
wpctl status

# Громкость устройств
wpctl get-volume @DEFAULT_AUDIO_SINK@

# Логи PipeWire
journalctl --user -u pipewire -f

# Логи BlueZ
journalctl -u bluetooth -f

# Тест воспроизведения
mpv --audio-device=pulse test.flac
```

### Диагностика типовых проблем

| Симптом | Проверка |
|---------|----------|
| Нет звука | `wpctl status` — проверить sink, `wpctl set-default` |
| Хрипы/щелчки | Проверить `default.clock.min-quantum`, увеличить до 256 |
| Bluetooth не подключается | `bluetoothctl power on`, `discoverable on`, проверить BlueZ логи |
| Ducking не работает | Проверить WirePlumber правила, `media.role` в MPV |
| Низкая громкость | `wpctl set-volume` > 1.0 (усиление), проверить replaygain |

---

## 15. Критерии приёмки

### Функциональные
- [ ] Hi-Fi воспроизведение FLAC 24/192 без артефактов
- [ ] Bit-perfect для lossless форматов (проверка через `mpv --msg-level=ao/alsa=v`)
- [ ] Gapless playback (без пауз между треками)
- [ ] Клиентский стриминг работает в браузере (Chrome, Safari, Firefox)
- [ ] Bluetooth A2DP Sink принимает звук с iPhone/Android
- [ ] Ducking работает синхронно с TTS (задержка < 200 мс)
- [ ] Приоритеты работают (будильник прерывает музыку)
- [ ] Управление громкостью через API работает
- [ ] Переключение вывода (куб/клиент/Bluetooth) работает
- [ ] Мониторинг состояния аудио-устройств работает

### Нефункциональные
- [ ] Пиковое потребление RAM < 200 МБ
- [ ] CPU в idle < 2%
- [ ] Задержка воспроизведения < 50 мс (локально)
- [ ] Задержка Bluetooth A2DP < 200 мс
- [ ] Docker-образ audio-controller < 150 МБ
- [ ] Время холодного старта < 5 секунд

### Пользовательские
- [ ] Звук Hi-Fi качества (субъективная оценка)
- [ ] Переключение между треками незаметно (gapless)
- [ ] Громкость регулируется плавно, без щелчков
- [ ] Bluetooth-подключение устанавливается за < 5 секунд
- [ ] Ducking происходит естественно, не раздражает
- [ ] Будильник гарантированно слышно (прерывает всё)
- [ ] UI управления аудио отзывчивый (задержка < 100 мс)

---

## 16. План реализации

### Этап 1: Базовая настройка PipeWire (2 дня)
1. Установка пакетов PipeWire, WirePlumber, BlueZ
2. Конфигурация Hi-Fi (частоты, качество ресемплинга)
3. Проверка USB аудиокарты через `wpctl status`
4. Тест воспроизведения через `mpv` и `pw-play`
5. Настройка ALSA-совместимости для старых приложений

### Этап 2: MPV интеграция (2 дня)
1. Реализация `LocalPlayer` класса
2. IPC-сокет для управления MPV
3. Bit-perfect параметры в `mpv.conf`
4. Gapless playback между треками
5. Тесты на FLAC 24/192, MP3 320, WAV

### Этап 3: Клиентский стриминг (1 день)
1. `FileResponse` с Range requests
2. MIME-типы для разных форматов
3. Кэширование и ETag
4. Тесты в Chrome, Safari, Firefox

### Этап 4: Bluetooth A2DP Sink (3 дня)
1. Конфигурация BlueZ (`main.conf`)
2. Конфигурация PipeWire для Bluetooth
3. `BluetoothManager` класс (pair, connect, scan)
4. Автоматическая маршрутизация BT → USB Audio
5. Тесты с iPhone и Android

### Этап 5: Ducking и приоритеты (2 дня)
1. WirePlumber правила для ducking
2. `AudioController` с `set_ducking()`
3. Приоритеты потоков (critical > notification > music)
4. Интеграция с ai-core (TTS с ducking)
5. Тесты прерываний

### Этап 6: Управление громкостью (1 день)
1. `VolumeController` через `wpctl`
2. API master volume и stream volume
3. Сохранение громкости между перезагрузками
4. Тесты плавной регулировки

### Этап 7: Audio Controller сервис (2 дня)
1. FastAPI приложение на порту 8006
2. Объединение всех компонентов
3. Docker-контейнер с доступом к PipeWire/BlueZ
4. Health check и мониторинг
5. Логирование

### Этап 8: Интеграция с сервисами (3 дня)
1. music-core: выбор target (cube/client)
2. ai-core: TTS с ducking
3. calendar-core: голосовые напоминания
4. dashboard: глобальный плеер с переключателем
5. End-to-end тесты всех сценариев

### Этап 9: Отладка и полировка (2 дня)
1. Debug endpoints
2. Диагностика типовых проблем
3. Документация по аппаратным требованиям
4. Тесты стабильности (24/7)

**Итого:** ~18 рабочих дней

---

## 📚 Связанные документы

- `SPEC_MUSIC.md` — интеграция с музыкальным сервером
- `SPEC_AI.md` — TTS и ducking при голосовых уведомлениях
- `SPEC_DASHBOARD.md` — UI управления аудио и Bluetooth
- `SPEC_LED.md` — визуализатор (получает PCM-поток)
- `ARCHITECTURE.md` — общая архитектура системы
- `INSTALL.md` — установка PipeWire и BlueZ на Armbian
