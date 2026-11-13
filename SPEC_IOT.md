# 🔌 SPEC_IOT.md — Техническое задание на IoT-контроллер (iot-core)

## 📋 Содержание
1. [Обзор модуля](#1-обзор-модуля)
2. [Цели и ограничения](#2-цели-и-ограничения)
3. [Архитектура](#3-архитектура)
4. [Компоненты системы](#4-компоненты-системы)
5. [Абстракция драйверов устройств](#5-абстракция-драйверов-устройств)
6. [Модель данных](#6-модель-данных)
7. [Обнаружение и регистрация устройств](#7-обнаружение-и-регистрация-устройств)
8. [Сцены и автоматизации](#8-сцены-и-автоматизации)
9. [API модуля](#9-api-модуля)
10. [Интеграции](#10-интеграции)
11. [Безопасность](#11-безопасность)
12. [Требования к ресурсам](#12-требования-к-ресурсам)
13. [Конфигурация](#13-конфигурация)
14. [Логирование и отладка](#14-логирование-и-отладка)
15. [Критерии приёмки](#15-критерии-приёмки)
16. [План реализации](#16-план-реализации)

---

## 1. Обзор модуля

**iot-core** — контроллер самодельных устройств умного дома, работающий без Home Assistant и иных тяжёлых платформ. Все устройства спроектированы и построены владельцем с нуля, поэтому контроллер строится вокруг **гибкой абстракции драйверов**, а не вокруг зоопарка готовых интеграций.

Модуль обеспечивает:

- Единый реестр устройств с описанию возможностей (capabilities)
- Абстрактный слой драйверов для разных протоколов (HTTP, MQTT, WebSocket, UDP)
- Управление состоянием устройств через единый REST API
- Real-time обновления состояния через WebSocket
- Автообнаружение устройств в локальной сети
- Мониторинг доступности (health check) и деградации связи
- Сбор телеметрии (температура, влажность, потребление и т.д.)
- Сцены (групповые команды) и правила автоматизации
- Управление через AI-ассистент (Function Calling)
- Визуальную индикацию событий на LED-матрице

**Ключевой принцип:** устройства «свои», протоколы простые и известные. Контроллер не пытается быть универсальной платформой — он делает ровно то, что нужно владельцу, с минимальным оверхедом и полной прозрачностью кода.

---

## 2. Цели и ограничения

### Цели
1. Дать единый API для управления всеми самодельными устройствами
2. Изолировать различия протоколов за абстракцией драйвера
3. Обеспечить отклик управления < 200 мс в локальной сети
4. Собирать телеметрию для последующего анализа и автоматизаций
5. Позволить добавлять новое устройство без изменения ядра (конфиг + драйвер)
6. Интегрироваться с AI-ассистентом для голосового управления

### Ограничения платформы
| Параметр | Значение | Следствие |
|----------|----------|-----------|
| RAM | 4 ГБ | Никаких тяжёлых брокеров/платформ; MQTT — только mosquitto (~10 МБ) |
| CPU | ARM64 4-core | Опрос устройств асинхронный, без блокирующих циклов |
| Сеть | Локальная Wi-Fi/Ethernet | Устройства могут быть на Wi-Fi (ESP) с нестабильной связью |
| Устройства | ESP32/ESP8266, самодельные | Протоколы простые, часто без TLS и аутентификации |

### Ограничения функциональности
- Нет поддержки Zigbee/Z-Wave/Thread (нет соответствующего радио)
- Нет облачных интеграций (Tuya, Xiaomi, Yeelight) — только свои устройства
- Нет multi-user и разграничения прав (персональная система)
- Нет визуального конструктора автоматизаций в MVP (правила задаются YAML/JSON)

---

## 3. Архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                    iot-core (Docker)                         │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  Discovery   │    │  Device      │    │  Automation  │  │
│  │  Service     │───▶│  Registry    │◀───│  Engine      │  │
│  │  (UDP/mDNS)  │    │              │    │  (rules)     │  │
│  └──────────────┘    └──────┬───────┘    └──────────────┘  │
│                             │                               │
│                             ▼                               │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Driver Manager (абстракция)             │  │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐        │  │
│  │  │ HTTP   │ │ MQTT   │ │  WS    │ │  UDP   │        │  │
│  │  │Driver  │ │Driver  │ │Driver  │ │Driver  │        │  │
│  │  └────────┘ └────────┘ └────────┘ └────────┘        │  │
│  └──────────────────────────────────────────────────────┘  │
│                             │                               │
│         ┌───────────────────┼───────────────────┐           │
│         ▼                   ▼                   ▼           │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │ State Cache  │    │ Telemetry    │    │ Health       │  │
│  │ (in-memory)  │    │ Writer       │    │ Monitor      │  │
│  └──────────────┘    └──────────────┘    └──────────────┘  │
│         │                   │                   │           │
│         ▼                   ▼                   ▼           │
│  ┌──────────────────────────────────────────────────────┐  │
│  │           SQLite (iot_devices.db) + WebSocket Hub    │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                             │
                             ▼
              Локальная сеть: ESP32/ESP8266 устройства
```

### Потоки данных

**Сценарий A: Управление устройством из Dashboard**
```
Dashboard → POST /api/devices/{id}/state {"power": true}
→ Driver Manager → выбор драйвера по device.protocol
→ HTTPDriver.set_state() → POST http://192.168.1.50/api/relay {"on": true}
→ Устройство отвечает {"ok": true, "state": {...}}
→ State Cache обновляется
→ WebSocket broadcast всем клиентам Dashboard
→ Ответ Dashboard: 200 OK с новым состоянием
```

**Сценарий B: Голосовое управление**
```
"Ярик, выключи свет в комнате"
→ ai-core → Function Calling: control_device(device_name="свет в комнате", action="off")
→ GET /api/devices?search=свет+комната → device_id=7
→ POST /api/devices/7/state {"power": false}
→ Драйвер → устройство → подтверждение
→ ai-core: "Свет в комнате выключен" → TTS
```

**Сценарий C: Телеметрия от MQTT-устройства**
```
ESP32 (датчик) → MQTT publish "cube/sensors/room1/telemetry"
   {"temp": 23.4, "hum": 41, "rssi": -62}
→ MQTTDriver (подписан на cube/sensors/+/telemetry)
→ Telemetry Writer → INSERT INTO telemetry
→ State Cache: обновление last_seen и текущих значений
→ Automation Engine: проверка правил (например, temp > 28 → включить вентилятор)
→ WebSocket broadcast → Dashboard обновляет плитку датчика
```

---

## 4. Компоненты системы

### 4.1. Device Registry
**Задача:** хранить описание всех устройств и их возможностей.

**Функционал:**
- Регистрация устройства (вручную или через discovery)
- Хранение параметров подключения (IP, порт, протокол, токен, topic)
- Описание capabilities (что устройство умеет)
- Группировка по помещениям и типам
- Включение/отключение устройства (без удаления истории)

**Capability-модель:**
Каждое устройство описывает набор возможностей с типами и диапазонами:

```json
{
  "capabilities": {
    "power": {"type": "bool", "writable": true},
    "brightness": {"type": "int", "min": 0, "max": 255, "writable": true},
    "color": {"type": "rgb", "writable": true},
    "temperature": {"type": "float", "unit": "°C", "writable": false},
    "humidity": {"type": "float", "unit": "%", "writable": false},
    "mode": {"type": "enum", "values": ["auto", "manual", "off"], "writable": true}
  }
}
```

Это позволяет Dashboard **автоматически генерировать UI** для любого устройства: toggle для `bool`, слайдер для `int`, color picker для `rgb`, график для read-only `float`.

### 4.2. Driver Manager
**Задача:** маршрутизировать команды к нужному драйверу и унифицировать ответы.

**Функционал:**
- Реестр драйверов по имени протокола
- Создание/переиспользование соединений (пул HTTP-сессий, MQTT-клиент)
- Унификация ошибок (`DeviceUnavailable`, `UnsupportedCapability`, `Timeout`)
- Retry с экспоненциальной задержкой (по умолчанию 2 попытки)
- Таймаут на команду (по умолчанию 3 секунды)

### 4.3. State Cache
**Задача:** держать актуальное состояние устройств в памяти для мгновенных ответов UI.

**Реализация:** `dict[device_id] -> DeviceState` в памяти процесса

**Содержимое записи:**
```python
@dataclass
class DeviceState:
    device_id: int
    values: dict            # {"power": True, "brightness": 128}
    online: bool
    last_seen: datetime
    last_error: Optional[str]
    rssi: Optional[int]     # Для Wi-Fi устройств
```

**Стратегия обновления:**
- Push-протоколы (MQTT, WebSocket): обновление по факту события
- Pull-протоколы (HTTP, UDP): периодический опрос (интервал настраивается per-device)
- При старте сервиса — первичный опрос всех устройств
- Запись в SQLite только при изменении значений (не каждый опрос)

### 4.4. Health Monitor
**Задача:** отслеживать доступность устройств и деградацию связи.

**Логика:**
- Каждое устройство имеет `last_seen` и `heartbeat_timeout`
- Если `now - last_seen > heartbeat_timeout` → `online = false`
- При переходе online → offline: WebSocket-событие + LED-эффект `error` (кратко)
- При переходе offline → online: WebSocket-событие + лог
- Для Wi-Fi устройств отслеживается RSSI, при значении ниже −80 dBm — предупреждение

**Конфигурация per-device:**
```yaml
health:
  heartbeat_timeout_sec: 60
  poll_interval_sec: 15
  rssi_warning_threshold: -80
```

### 4.5. Telemetry Writer
**Задача:** сохранять историю измерений для графиков и анализа.

**Стратегия записи:**
- Пишется только числовая телеметрия (read-only float/int capabilities)
- Батчинг: накопление в буфере и запись раз в 10 секунд (снижает износ SSD и блокировки SQLite)
- Агрегация: старше 30 дней данные прореживаются до часовых средних
- Старше 180 дней — до суточных средних

**Retention:**
| Возраст данных | Разрешение |
|----------------|------------|
| 0–30 дней | Исходное (каждое измерение) |
| 30–180 дней | Часовые средние |
| > 180 дней | Суточные средние |

### 4.6. Automation Engine
**Задача:** выполнять правила «если условие — то действие».

**Типы триггеров:**
- Изменение состояния устройства (`device.state_changed`)
- Порог телеметрии (`telemetry.threshold`)
- Расписание (`schedule.cron`)
- Событие календаря (`calendar.event_start`)
- Восход/закат (вычисляется по координатам, без внешних API)

**Формат правила:**
```yaml
- id: "night_light"
  name: "Ночник при движении"
  enabled: true
  trigger:
    type: "state_changed"
    device_id: 12          # Датчик движения
    capability: "motion"
    equals: true
  conditions:
    - type: "time_range"
      from: "23:00"
      to: "07:00"
    - type: "device_state"
      device_id: 3
      capability: "power"
      equals: false
  actions:
    - type: "set_state"
      device_id: 7
      values: {"power": true, "brightness": 30}
    - type: "delay"
      seconds: 120
    - type: "set_state"
      device_id: 7
      values: {"power": false}
```

**Исполнение:** асинхронные задачи в event loop, с защитой от циклов (max глубина цепочки правил = 5).

---

## 5. Абстракция драйверов устройств

### 5.1. Базовый класс

```python
from abc import ABC, abstractmethod
from typing import Any, Dict

class DeviceDriver(ABC):
    """Базовый драйвер устройства. Все протоколы наследуются от него."""

    def __init__(self, device: "Device", config: dict):
        self.device = device
        self.config = config

    @abstractmethod
    async def connect(self) -> None:
        """Установить соединение (или проверить доступность)."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Закрыть соединение и освободить ресурсы."""

    @abstractmethod
    async def get_state(self) -> Dict[str, Any]:
        """Прочитать текущее состояние устройства."""

    @abstractmethod
    async def set_state(self, values: Dict[str, Any]) -> Dict[str, Any]:
        """Записать значения capabilities. Возвращает подтверждённое состояние."""

    @abstractmethod
    async def ping(self) -> bool:
        """Быстрая проверка доступности."""

    async def subscribe(self, callback) -> None:
        """Подписка на push-обновления (для MQTT/WS). Опционально."""
        raise NotImplementedError("Driver does not support push updates")

    def validate_values(self, values: Dict[str, Any]) -> None:
        """Валидация значений против capabilities устройства."""
        for key, value in values.items():
            cap = self.device.capabilities.get(key)
            if cap is None:
                raise UnsupportedCapability(f"{self.device.name}: {key}")
            if not cap.get("writable", False):
                raise ReadOnlyCapability(f"{self.device.name}: {key}")
            # Проверка типов и диапазонов...
```

### 5.2. HTTPDriver

Для устройств с собственным REST API (ESP32 с веб-сервером).

```python
class HTTPDriver(DeviceDriver):
    async def get_state(self) -> dict:
        url = f"http://{self.device.address}:{self.device.port}{self.config['state_path']}"
        async with httpx.AsyncClient(timeout=self.config.get("timeout", 3.0)) as client:
            r = await client.get(url, headers=self._auth_headers())
            r.raise_for_status()
            return self._map_response(r.json())

    async def set_state(self, values: dict) -> dict:
        self.validate_values(values)
        url = f"http://{self.device.address}:{self.device.port}{self.config['command_path']}"
        payload = self._map_request(values)
        async with httpx.AsyncClient(timeout=self.config.get("timeout", 3.0)) as client:
            r = await client.post(url, json=payload, headers=self._auth_headers())
            r.raise_for_status()
            return self._map_response(r.json())

    async def ping(self) -> bool:
        try:
            await self.get_state()
            return True
        except Exception:
            return False
```

**Mapping-конфигурация** (позволяет не менять код под разные прошивки):
```yaml
driver_config:
  state_path: "/api/state"
  command_path: "/api/set"
  timeout: 3.0
  auth_header: "X-Token"
  request_map:
    power: "relay_on"       # наше имя → имя в прошивке
    brightness: "pwm"
  response_map:
    relay_on: "power"
    pwm: "brightness"
```

### 5.3. MQTTDriver

Для устройств, публикующих состояние в брокер.

**Топики (соглашение):**
```
cube/devices/{device_slug}/state       # устройство публикует состояние (retained)
cube/devices/{device_slug}/set         # контроллер публикует команду
cube/devices/{device_slug}/telemetry   # числовая телеметрия
cube/devices/{device_slug}/status      # "online" / "offline" (LWT)
```

```python
class MQTTDriver(DeviceDriver):
    async def connect(self):
        self.client = aiomqtt.Client(hostname=self.config["broker_host"],
                                     port=self.config.get("broker_port", 1883))
        await self.client.__aenter__()
        await self.client.subscribe(f"cube/devices/{self.device.slug}/state")
        await self.client.subscribe(f"cube/devices/{self.device.slug}/status")

    async def set_state(self, values: dict) -> dict:
        self.validate_values(values)
        await self.client.publish(
            f"cube/devices/{self.device.slug}/set",
            json.dumps(values),
            qos=1
        )
        # Ожидание подтверждения через state-топик с таймаутом
        return await self._wait_for_state_update(timeout=3.0)

    async def get_state(self) -> dict:
        # Для push-устройств состояние берётся из retained-сообщения / кэша
        return state_cache.get(self.device.id).values
```

**LWT (Last Will and Testament):** устройство при подключении задаёт will на топик `status` со значением `offline`, что даёт мгновенную детекцию обрыва без опроса.

### 5.4. WebSocketDriver

Для устройств с постоянным WebSocket-соединением (низкая задержка).

```python
class WebSocketDriver(DeviceDriver):
    async def connect(self):
        self.ws = await websockets.connect(
            f"ws://{self.device.address}:{self.device.port}/ws",
            ping_interval=20,
            ping_timeout=10
        )
        asyncio.create_task(self._listen_loop())

    async def _listen_loop(self):
        async for message in self.ws:
            data = json.loads(message)
            await self._on_state_update(data)

    async def set_state(self, values: dict) -> dict:
        self.validate_values(values)
        await self.ws.send(json.dumps({"cmd": "set", "values": values}))
        return await self._wait_for_ack(timeout=3.0)
```

**Автопереподключение:** при обрыве — exponential backoff (1, 2, 4, 8, 16, 30 сек, далее каждые 30 сек).

### 5.5. UDPDriver

Для простейших устройств с бинарным или JSON-протоколом по UDP (минимальная прошивка).

```python
class UDPDriver(DeviceDriver):
    async def set_state(self, values: dict) -> dict:
        self.validate_values(values)
        payload = self._encode(values)  # JSON или бинарный формат из конфига
        transport, protocol = await asyncio.get_event_loop().create_datagram_endpoint(
            lambda: UDPProtocol(payload, self._on_response),
            remote_addr=(self.device.address, self.device.port)
        )
        return await self._wait_for_response(timeout=1.0)
```

**Особенности:** UDP ненадёжен → обязательный retry (3 попытки) и подтверждение от устройства.

### 5.6. Сравнение драйверов

| Драйвер | Задержка | Надёжность | Push | Когда использовать |
|---------|----------|------------|------|--------------------|
| **HTTP** | 20–100 мс | Высокая | Нет | Простые устройства, редкие команды |
| **MQTT** | 5–30 мс | Высокая (QoS 1) | Да | Датчики, много устройств, телеметрия |
| **WebSocket** | 2–10 мс | Средняя | Да | Управление в реальном времени (свет, эффекты) |
| **UDP** | 1–5 мс | Низкая | Нет | Минимальные прошивки, локальные команды |

---

## 6. Модель данных

### Схема SQLite (`iot_devices.db`)

```sql
-- Устройства
CREATE TABLE devices (
    id INTEGER PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,          -- "room1_light"
    name TEXT NOT NULL,                 -- "Свет в комнате"
    device_type TEXT NOT NULL,          -- light | relay | sensor | climate | display | custom
    room_id INTEGER REFERENCES rooms(id),
    protocol TEXT NOT NULL,             -- http | mqtt | websocket | udp
    address TEXT,                       -- IP или hostname
    port INTEGER,
    auth_token TEXT,                    -- Токен устройства (если есть)
    driver_config TEXT,                 -- JSON: пути, mapping, таймауты
    capabilities TEXT NOT NULL,         -- JSON: описание возможностей
    firmware_version TEXT,
    hardware_model TEXT,                -- "ESP32-WROOM", "ESP8266-12F"
    enabled BOOLEAN DEFAULT 1,
    poll_interval_sec INTEGER DEFAULT 15,
    heartbeat_timeout_sec INTEGER DEFAULT 60,
    is_critical BOOLEAN DEFAULT 0,      -- Требует подтверждения опасных команд
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP
);

-- Помещения
CREATE TABLE rooms (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    icon TEXT,
    sort_order INTEGER DEFAULT 0
);

-- Текущее состояние (снапшот, для восстановления после рестарта)
CREATE TABLE device_states (
    device_id INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
    values_json TEXT NOT NULL,
    online BOOLEAN DEFAULT 0,
    last_seen TIMESTAMP,
    last_error TEXT,
    rssi INTEGER,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Телеметрия (временной ряд)
CREATE TABLE telemetry (
    id INTEGER PRIMARY KEY,
    device_id INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    capability TEXT NOT NULL,           -- "temperature", "humidity"
    value REAL NOT NULL,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Агрегированная телеметрия
CREATE TABLE telemetry_aggregated (
    id INTEGER PRIMARY KEY,
    device_id INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    capability TEXT NOT NULL,
    period TEXT NOT NULL,               -- "hour" | "day"
    bucket_start TIMESTAMP NOT NULL,
    value_avg REAL,
    value_min REAL,
    value_max REAL,
    sample_count INTEGER,
    UNIQUE(device_id, capability, period, bucket_start)
);

-- Сцены
CREATE TABLE scenes (
    id INTEGER PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    icon TEXT,
    actions_json TEXT NOT NULL,         -- JSON: список действий
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Правила автоматизации
CREATE TABLE automation_rules (
    id INTEGER PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    enabled BOOLEAN DEFAULT 1,
    trigger_json TEXT NOT NULL,
    conditions_json TEXT,
    actions_json TEXT NOT NULL,
    last_triggered_at TIMESTAMP,
    trigger_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Журнал событий устройств
CREATE TABLE device_events (
    id INTEGER PRIMARY KEY,
    device_id INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,           -- state_changed | online | offline | error | command
    payload_json TEXT,
    source TEXT,                        -- dashboard | ai | automation | device
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Индексы
CREATE INDEX idx_devices_room ON devices(room_id);
CREATE INDEX idx_devices_type ON devices(device_type);
CREATE INDEX idx_devices_enabled ON devices(enabled);
CREATE INDEX idx_telemetry_device_cap_time ON telemetry(device_id, capability, recorded_at);
CREATE INDEX idx_device_events_device_time ON device_events(device_id, created_at);
CREATE INDEX idx_rules_enabled ON automation_rules(enabled);
```

### Пример записи устройства

```json
{
  "id": 7,
  "slug": "room1_light",
  "name": "Свет в комнате",
  "device_type": "light",
  "room_id": 1,
  "protocol": "http",
  "address": "192.168.1.50",
  "port": 80,
  "capabilities": {
    "power": {"type": "bool", "writable": true},
    "brightness": {"type": "int", "min": 0, "max": 255, "writable": true}
  },
  "driver_config": {
    "state_path": "/api/state",
    "command_path": "/api/set",
    "request_map": {"power": "relay_on", "brightness": "pwm"},
    "response_map": {"relay_on": "power", "pwm": "brightness"}
  },
  "poll_interval_sec": 30,
  "heartbeat_timeout_sec": 90
}
```

---

## 7. Обнаружение и регистрация устройств

### 7.1. UDP-Discovery (основной способ)

Устройства при старте отвечают на broadcast-запрос контроллера.

**Протокол:**
```
Контроллер → 255.255.255.255:4210  {"cmd": "discover", "controller": "cube"}
Устройство → контроллер            {
  "slug": "room1_light",
  "model": "ESP32-WROOM",
  "firmware": "1.2.0",
  "protocol": "http",
  "port": 80,
  "capabilities": {...},
  "mac": "AA:BB:CC:DD:EE:FF"
}
```

**Логика:**
1. Контроллер отправляет broadcast при старте и по кнопке «Найти устройства»
2. Ждёт ответы 3 секунды
3. Сопоставляет с реестром по `mac` или `slug`
4. Новые устройства — в список «Обнаружено, ожидает регистрации»
5. Известные устройства — обновляет IP (защита от смены адреса DHCP)

### 7.2. mDNS-Discovery (альтернатива)

Устройства анонсируют сервис `_cube-iot._tcp.local`.

```python
from zeroconf import Zeroconf, ServiceBrowser

class CubeIoTListener:
    def add_service(self, zc, type_, name):
        info = zc.get_service_info(type_, name)
        # Извлечение IP, порта и TXT-записи с capabilities
```

### 7.3. Ручная регистрация

Для устройств без discovery-поддержки — форма в Dashboard:
- Имя, помещение, тип
- Протокол, IP, порт
- Capabilities (JSON-редактор или пресеты по типу устройства)
- Тест соединения перед сохранением

### 7.4. Пресеты capabilities по типам

| Тип | Capabilities |
|-----|--------------|
| `light` | power (bool), brightness (int 0–255), color (rgb, опц.) |
| `relay` | power (bool) |
| `sensor` | temperature (float), humidity (float), motion (bool), illuminance (float) |
| `climate` | temperature (float), target_temp (float), mode (enum), fan_speed (int) |
| `display` | power (bool), text (string), brightness (int) |
| `custom` | задаётся вручную |

---

## 8. Сцены и автоматизации

### 8.1. Сцены

Сцена — именованный набор действий, применяемый одной командой.

**Пример сцены «Кино»:**
```json
{
  "slug": "movie",
  "name": "Кино",
  "icon": "film",
  "actions": [
    {"type": "set_state", "device_id": 7, "values": {"power": true, "brightness": 20}},
    {"type": "set_state", "device_id": 8, "values": {"power": false}},
    {"type": "led_effect", "effect": "visualizer", "brightness": 40},
    {"type": "music_play", "playlist_id": 5, "target": "cube"},
    {"type": "delay", "seconds": 1},
    {"type": "set_state", "device_id": 12, "values": {"power": false}}
  ]
}
```

**Выполнение:** действия выполняются последовательно, ошибки отдельных действий не прерывают сцену (логируются, возвращаются в ответе).

**Предустановленные сцены:**
- `good_morning` — свет gradual on, музыка бодрая, LED-эффект sunrise
- `movie` — приглушённый свет, визуализатор, любимый плейлист
- `work` — яркий свет, тишина, LED `idle`
- `away` — всё выключено, датчики в режиме охраны
- `sleep` — всё выключено, ночник 5%, LED выключена

### 8.2. Правила автоматизации

**Движок правил:**
```python
class AutomationEngine:
    async def on_event(self, event: Event):
        """Вызывается при любом изменении состояния/телеметрии"""
        rules = await self.get_enabled_rules_for_trigger(event)
        for rule in rules:
            if await self.check_conditions(rule.conditions, event):
                asyncio.create_task(self.execute_actions(rule, event))

    async def check_conditions(self, conditions: list, event: Event) -> bool:
        for cond in conditions or []:
            if cond["type"] == "time_range":
                if not self._in_time_range(cond["from"], cond["to"]):
                    return False
            elif cond["type"] == "device_state":
                state = state_cache.get(cond["device_id"])
                if state.values.get(cond["capability"]) != cond["equals"]:
                    return False
            elif cond["type"] == "weekday":
                if datetime.now().weekday() not in cond["days"]:
                    return False
        return True
```

**Защита от циклов:**
- Счётчик глубины цепочки в контексте исполнения (max 5)
- Debounce: правило не может сработать чаще раза в N секунд (по умолчанию 5)
- Логирование цепочек для отладки

### 8.3. Интеграция с календарём

Правило может реагировать на события календаря:
```yaml
trigger:
  type: "calendar_event_start"
  category: "Встречи"
  minutes_before: 5
actions:
  - type: "set_state"
    device_id: 9         # Индикатор "занят"
    values: {"power": true, "color": "#FF0000"}
```

---

## 9. API модуля

### 9.1. Устройства

#### `GET /api/devices`
Список устройств с состоянием.

**Query:** `room_id`, `device_type`, `online`, `search`, `enabled`

**Response:**
```json
{
  "items": [
    {
      "id": 7,
      "slug": "room1_light",
      "name": "Свет в комнате",
      "device_type": "light",
      "room": {"id": 1, "name": "Комната"},
      "protocol": "http",
      "address": "192.168.1.50",
      "capabilities": {...},
      "state": {"power": true, "brightness": 128},
      "online": true,
      "last_seen": "2026-11-13T14:32:00Z",
      "rssi": -58
    }
  ],
  "total": 14
}
```

#### `GET /api/devices/{id}`
Детальная информация + последние события.

#### `POST /api/devices`
Зарегистрировать устройство.

#### `PUT /api/devices/{id}`
Обновить параметры устройства.

#### `DELETE /api/devices/{id}`
Удалить устройство (телеметрия удаляется каскадно).

#### `POST /api/devices/{id}/test`
Проверить соединение и вернуть сырой ответ устройства (для отладки прошивки).

### 9.2. Управление состоянием

#### `POST /api/devices/{id}/state`
```json
{
  "values": {"power": true, "brightness": 200},
  "confirm": false
}
```

**Response:**
```json
{
  "device_id": 7,
  "state": {"power": true, "brightness": 200},
  "latency_ms": 43,
  "source": "dashboard"
}
```

**Ошибки:**
- `409 Conflict` — устройство offline
- `422 Unprocessable` — значение вне диапазона capability
- `504 Gateway Timeout` — устройство не ответило
- `428 Precondition Required` — `is_critical=true` и не передан `confirm=true`

#### `GET /api/devices/{id}/state`
Текущее состояние из кэша (мгновенно).

#### `POST /api/devices/批量` → `POST /api/devices/bulk/state`
Групповая команда нескольким устройствам.
```json
{
  "device_ids": [7, 8, 9],
  "values": {"power": false}
}
```

### 9.3. Телеметрия

#### `GET /api/devices/{id}/telemetry`
**Query:** `capability`, `from`, `to`, `resolution` (`raw` | `hour` | `day`)

```json
{
  "device_id": 12,
  "capability": "temperature",
  "resolution": "hour",
  "points": [
    {"t": "2026-11-13T10:00:00Z", "avg": 23.1, "min": 22.8, "max": 23.5},
    {"t": "2026-11-13T11:00:00Z", "avg": 23.4, "min": 23.0, "max": 23.9}
  ]
}
```

#### `GET /api/telemetry/latest`
Последние значения всех датчиков (для дашборд-плиток).

### 9.4. Помещения

#### `GET /api/rooms`
#### `POST /api/rooms`
#### `PUT /api/rooms/{id}`
#### `DELETE /api/rooms/{id}`

### 9.5. Сцены

#### `GET /api/scenes`
#### `POST /api/scenes`
#### `PUT /api/scenes/{id}`
#### `DELETE /api/scenes/{id}`
#### `POST /api/scenes/{id}/activate`

**Response:**
```json
{
  "scene": "movie",
  "executed": 5,
  "failed": 1,
  "results": [
    {"device_id": 7, "status": "ok", "latency_ms": 38},
    {"device_id": 12, "status": "offline"}
  ]
}
```

### 9.6. Автоматизации

#### `GET /api/rules`
#### `POST /api/rules`
#### `PUT /api/rules/{id}`
#### `DELETE /api/rules/{id}`
#### `POST /api/rules/{id}/toggle`
#### `POST /api/rules/{id}/test` — сухой прогон условий без выполнения действий

### 9.7. Discovery

#### `POST /api/discovery/scan`
Запустить UDP/mDNS сканирование.

**Response:**
```json
{
  "found": [
    {"slug": "room2_sensor", "mac": "AA:BB:CC:11:22:33", "ip": "192.168.1.61",
     "model": "ESP8266-12F", "registered": false}
  ],
  "scan_duration_ms": 3012
}
```

#### `POST /api/discovery/register`
Зарегистрировать обнаруженное устройство (с выбором помещения и имени).

### 9.8. Real-time

#### `WebSocket /ws/devices`

**События:**
```json
{"type": "state_changed", "device_id": 7, "values": {"power": false}, "source": "ai"}
{"type": "online", "device_id": 12}
{"type": "offline", "device_id": 12, "last_seen": "..."}
{"type": "telemetry", "device_id": 12, "capability": "temperature", "value": 23.4}
{"type": "scene_activated", "scene_id": 3}
{"type": "rule_triggered", "rule_id": 5, "name": "Ночник при движении"}
{"type": "discovery_found", "count": 2}
```

### 9.9. Статистика

#### `GET /api/stats/overview`
```json
{
  "total_devices": 14,
  "online_devices": 12,
  "offline_devices": 2,
  "devices_by_type": {"light": 5, "sensor": 6, "relay": 3},
  "active_rules": 7,
  "commands_last_24h": 342,
  "avg_command_latency_ms": 47
}
```

---

## 10. Интеграции

### 10.1. AI-ассистент (Function Calling)

| Функция | Endpoint | Описание |
|---------|----------|----------|
| `control_device(device_name, action, params)` | `POST /api/devices/{id}/state` | Управление по имени |
| `get_device_status(device_name)` | `GET /api/devices?search=` | Статус устройства |
| `get_room_temperature(room)` | `GET /api/telemetry/latest` | Показания датчиков |
| `activate_scene(scene_name)` | `POST /api/scenes/{id}/activate` | Активировать сцену |
| `list_devices(room)` | `GET /api/devices` | Список устройств |
| `toggle_rule(rule_name, enabled)` | `POST /api/rules/{id}/toggle` | Вкл/выкл автоматизацию |

**Разрешение имён (fuzzy matching):**
```python
async def resolve_device(name: str) -> Device:
    """'свет в комнате' → device_id=7"""
    # 1. Точное совпадение по name или slug
    # 2. Совпадение по подстроке
    # 3. Нечёткое сравнение (rapidfuzz, threshold=70)
    # 4. Если несколько кандидатов — вернуть список для уточнения
```

**Пример диалога:**
```
"Ярик, выключи весь свет"
→ control_device(device_name="весь свет", action="off")
→ Резолвер понимает "весь" → bulk-команда всем device_type=light
→ "Выключил свет в 5 устройствах"
```

### 10.2. Dashboard

**Страницы:**
- **Обзор:** плитки по помещениям, статус online/offline, быстрые сцены
- **Устройства:** таблица с фильтрами, автогенерируемые контролы по capabilities
- **Устройство:** детальная карточка, графики телеметрии, журнал событий, тест соединения
- **Сцены:** список, редактор действий
- **Автоматизации:** список правил, toggle, тест условий
- **Discovery:** найденные устройства, кнопка регистрации

**Автогенерация UI по capabilities:**
| Тип capability | Компонент |
|----------------|-----------|
| `bool` (writable) | Toggle switch |
| `int` с min/max (writable) | Slider + числовое поле |
| `rgb` (writable) | Color picker |
| `enum` (writable) | Select / segmented buttons |
| `float` (read-only) | Значение + мини-график (sparkline) |
| `bool` (read-only) | Индикатор (иконка) |
| `string` (writable) | Text input |

### 10.3. LED-матрица

| Событие | Эффект |
|---------|--------|
| Устройство offline | `error` — короткая красная вспышка |
| Сработала автоматизация | `notification` — жёлтая вспышка |
| Сцена активирована | `scene` — бегущая волна цвета сцены |
| Кнопка/датчик движения | `pulse` — одиночный импульс |

### 10.4. Календарь

- Триггер `calendar_event_start` для правил
- Сцена «Встреча» при начале события категории «Встречи»
- Индикация «занят» на внешнем индикаторе

### 10.5. MQTT-брокер

**Mosquitto** в отдельном лёгком контейнере (~10 МБ RAM):
```
eclipse-mosquitto:2
listener 1883
allow_anonymous true    # локальная сеть; для продакшена — пароль
persistence true
persistence_location /mosquitto/data/
```

Опционален: если все устройства на HTTP/WS, брокер не поднимается.

---

## 11. Безопасность

### Модель угроз
Система работает в доверенной локальной сети, устройства самодельные. Тем не менее:

| Угроза | Мера |
|--------|------|
| Случайное опасное действие (обогреватель, замок) | Флаг `is_critical` + обязательный `confirm=true` |
| Голосовая команда распознана неверно | Подтверждение голосом для critical-устройств |
| Устройство «сошло с ума» и спамит | Rate limit на входящую телеметрию (10 msg/sec per device) |
| Циклическая автоматизация | Ограничение глубины цепочки (5) + debounce |
| Доступ извне | Сервис слушает только локальный интерфейс, наружу не публикуется |
| Утечка токенов устройств | Токены в БД, не в логах; маскирование при выводе |

### Подтверждение критических действий

```python
@router.post("/api/devices/{device_id}/state")
async def set_state(device_id: int, payload: StateRequest):
    device = await registry.get(device_id)
    if device.is_critical and not payload.confirm:
        raise HTTPException(
            status_code=428,
            detail={
                "message": f"Устройство '{device.name}' помечено как критическое. Требуется подтверждение.",
                "requires_confirm": True
            }
        )
    ...
```

Для AI-ассистента: при `428` он не выполняет команду, а переспрашивает: «Вы уверены, что хотите выключить обогреватель?»

---

## 12. Требования к ресурсам

### RAM (пиковое потребление)
| Компонент | RAM |
|-----------|-----|
| FastAPI + обработчики | ~110 МБ |
| State Cache (50 устройств) | ~5 МБ |
| MQTT-клиент + буферы | ~15 МБ |
| Automation Engine | ~10 МБ |
| SQLite (кэш) | ~20 МБ |
| Mosquitto (отдельный контейнер, опц.) | ~10 МБ |
| **ИТОГО** | **~170 МБ** |

### CPU
- Idle (50 устройств, опрос 15 сек): ~3%
- Обработка команды: ~2% кратковременно
- Срабатывание правила: ~1%
- Батч-запись телеметрии: ~3% раз в 10 сек
- Discovery-сканирование: ~5% на 3 секунды

### Диск
- БД устройств и правил: ~2 МБ
- Телеметрия: ~15 МБ/год на 10 датчиков с интервалом 30 сек (после агрегации)
- Журнал событий: ~5 МБ/месяц
- Логи: ~3 МБ/день

### Сеть
- Опрос HTTP-устройства: ~1 КБ на запрос
- MQTT-телеметрия: ~200 Б на сообщение
- WebSocket-события в Dashboard: ~1 Кбит/с при активной работе

---

## 13. Конфигурация

### `config.yaml`
```yaml
service:
  name: "iot-core"
  port: 8004
  log_level: "INFO"

database:
  path: "/mnt/ssd/db/iot_devices.db"
  wal_mode: true

drivers:
  http:
    default_timeout_sec: 3.0
    retry_attempts: 2
    retry_backoff_sec: 0.5
    connection_pool_size: 20
  mqtt:
    enabled: true
    broker_host: "mosquitto"
    broker_port: 1883
    username: null
    password: null
    topic_prefix: "cube/devices"
    qos: 1
  websocket:
    ping_interval_sec: 20
    ping_timeout_sec: 10
    reconnect_max_backoff_sec: 30
  udp:
    timeout_sec: 1.0
    retry_attempts: 3

state:
  default_poll_interval_sec: 15
  default_heartbeat_timeout_sec: 60
  persist_on_change_only: true

telemetry:
  enabled: true
  batch_interval_sec: 10
  batch_max_size: 100
  rate_limit_per_device_per_sec: 10
  retention:
    raw_days: 30
    hourly_days: 180
    daily_days: 3650

discovery:
  udp:
    enabled: true
    port: 4210
    broadcast_address: "255.255.255.255"
    wait_timeout_sec: 3.0
  mdns:
    enabled: true
    service_type: "_cube-iot._tcp.local."
  auto_scan_on_startup: true

automation:
  enabled: true
  max_chain_depth: 5
  debounce_sec: 5
  rules_file: "/mnt/ssd/projects/iot-core/rules.yaml"

safety:
  critical_devices_require_confirm: true
  ai_confirm_for_critical: true

integrations:
  ai_core: "http://ai-core:8002"
  led_core: "http://led-core:8005"
  calendar_core: "http://calendar-core:8003"
  dashboard: "http://dashboard:80"
```

---

## 14. Логирование и отладка

### Структура логов
```
[2026-11-13 14:32:01] [INFO] [registry] Loaded 14 devices (12 enabled)
[2026-11-13 14:32:01] [INFO] [driver:http] Initialized pool, size=20
[2026-11-13 14:32:01] [INFO] [driver:mqtt] Connected to mosquitto:1883
[2026-11-13 14:32:02] [INFO] [health] Device 7 (room1_light) online, rssi=-58
[2026-11-13 14:32:05] [WARN] [health] Device 12 (room2_sensor) offline, last_seen=14:30:12
[2026-11-13 14:32:10] [INFO] [command] device=7 source=dashboard values={'power': True} latency=43ms
[2026-11-13 14:32:11] [INFO] [command] device=7 source=ai values={'brightness': 200} latency=38ms
[2026-11-13 14:32:15] [INFO] [telemetry] Flushed 42 points to DB
[2026-11-13 14:32:20] [INFO] [automation] Rule 'night_light' triggered by device 12 (motion=true)
[2026-11-13 14:32:20] [INFO] [automation] Rule 'night_light' executed 2 actions, depth=1
[2026-11-13 14:32:25] [ERROR] [driver:http] Device 9 timeout after 3.0s (attempt 2/2)
```

### Отладочные endpoints
- `GET /api/debug/devices/{id}/raw` — сырой ответ устройства без mapping
- `POST /api/debug/devices/{id}/command` — отправить произвольный payload (обход валидации)
- `GET /api/debug/state-cache` — полный дамп кэша состояний
- `GET /api/debug/drivers` — статус драйверов и соединений
- `GET /api/debug/automation/chain/{event_id}` — цепочка сработавших правил
- `GET /api/debug/mqtt/topics` — список подписок и последние сообщения
- `POST /api/debug/telemetry/flush` — принудительная запись буфера

### Диагностика типовых проблем

| Симптом | Проверка |
|---------|----------|
| Устройство offline | `GET /api/debug/devices/{id}/raw`, ping IP, проверить питание ESP |
| Команда не применяется | Проверить `request_map` в driver_config, прошивку устройства |
| Значения «прыгают» | Проверить rate limit, дубликаты slug, два контроллера в сети |
| Правило не срабатывает | `POST /api/rules/{id}/test`, проверить conditions и debounce |
| Телеметрия не пишется | Проверить `telemetry.enabled`, буфер, права на файл БД |

---

## 15. Критерии приёмки

### Функциональные
- [ ] Реестр поддерживает ≥ 50 устройств без деградации
- [ ] Все 4 драйвера (HTTP, MQTT, WS, UDP) работают с реальными устройствами
- [ ] Команда управления выполняется за < 200 мс (HTTP в локальной сети)
- [ ] Push-обновления (MQTT/WS) доходят до Dashboard за < 100 мс
- [ ] Автообнаружение находит устройства за < 5 секунд
- [ ] Capabilities валидируются: некорректные значения отклоняются с 422
- [ ] Offline-детекция срабатывает в течение `heartbeat_timeout`
- [ ] Сцены выполняются последовательно, частичные ошибки не прерывают выполнение
- [ ] Правила автоматизации срабатывают корректно, циклы блокируются
- [ ] Critical-устройства требуют подтверждения (428 без confirm)
- [ ] Телеметрия пишется батчами, графики строятся за < 300 мс
- [ ] WebSocket-хаб держит ≥ 5 одновременных клиентов

### Нефункциональные
- [ ] Пиковое потребление RAM < 200 МБ
- [ ] CPU в idle (50 устройств) < 5%
- [ ] Docker-образ < 250 МБ
- [ ] Время холодного старта < 8 секунд
- [ ] Добавление нового устройства не требует изменения кода ядра
- [ ] Автопереподключение WS/MQTT работает после перезагрузки роутера

### Пользовательские
- [ ] Управление светом голосом работает в 9/10 случаев
- [ ] UI автоматически строит контролы для нового устройства по capabilities
- [ ] Плитки датчиков обновляются в реальном времени без перезагрузки
- [ ] Сцена «Кино» выключает свет и включает музыку одной кнопкой
- [ ] Отладка прошивки удобна через `/api/debug/devices/{id}/raw`

---

## 16. План реализации

### Этап 1: Реестр и модель данных (3 дня)
1. SQLite схема + SQLAlchemy модели
2. Capability-модель и валидация
3. CRUD API устройств и помещений
4. Пресеты capabilities по типам
5. Тесты на 20 фиктивных устройствах

### Этап 2: Абстракция драйверов + HTTP (3 дня)
1. `DeviceDriver` базовый класс
2. Driver Manager с реестром и retry
3. HTTPDriver с mapping-конфигурацией
4. State Cache
5. Тесты на реальном ESP32 с REST API

### Этап 3: MQTT и WebSocket драйверы (3 дня)
1. Mosquitto в docker-compose
2. MQTTDriver с LWT и retained-состоянием
3. WebSocketDriver с автопереподключением
4. Subscribe-механизм и push-обновления
5. Тесты на ESP32 с MQTT

### Этап 4: Health Monitor и телеметрия (3 дня)
1. Health Monitor с online/offline-переходами
2. Периодический опрос pull-устройств
3. Telemetry Writer с батчингом
4. Агрегация и retention (cron-задачи)
5. API графиков

### Этап 5: WebSocket Hub и real-time (2 дня)
1. WebSocket endpoint `/ws/devices`
2. Broadcast событий всем клиентам
3. Reconnect-логика на клиенте
4. Тесты с 5 клиентами

### Этап 6: Сцены (2 дня)
1. Модель сцен и executor
2. API активации
3. Предустановленные сцены
4. Интеграция с LED и музыкой

### Этап 7: Automation Engine (4 дня)
1. Модель правил (trigger/conditions/actions)
2. Движок проверки условий
3. Типы триггеров (state, threshold, cron, calendar)
4. Защита от циклов и debounce
5. YAML-загрузка правил + API

### Этап 8: Discovery (2 дня)
1. UDP broadcast-сканирование
2. mDNS через zeroconf
3. API регистрации обнаруженных устройств
4. Обновление IP известных устройств

### Этап 9: Dashboard UI (4 дня)
1. Обзор с плитками по помещениям
2. Автогенерация контролов по capabilities
3. Графики телеметрии
4. Редактор сцен и правил
5. Страница Discovery

### Этап 10: Интеграции и безопасность (3 дня)
1. AI Function Calling + fuzzy-резолвинг имён
2. Critical-подтверждения
3. LED-индикация событий
4. Rate limiting телеметрии
5. End-to-end тесты

### Этап 11: Оптимизация и полировка (2 дня)
1. Профилирование RAM/CPU
2. Индексы SQLite, батч-запись
3. Логирование и debug-endpoints
4. Документация по добавлению нового устройства

**Итого:** ~31 рабочий день

---

## 📚 Связанные документы

- `SPEC_DASHBOARD.md` — UI устройств, сцен и автоматизаций
- `SPEC_AI.md` — Function Calling для управления устройствами
- `SPEC_LED.md` — индикация событий IoT
- `SPEC_CALENDAR.md` — триггеры по событиям календаря
- `ARCHITECTURE.md` — общая архитектура системы
- `INSTALL.md` — развёртывание mosquitto и настройка сети

