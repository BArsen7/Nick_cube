# IoT Контроллер (iot-core)

## Описание
Управление самодельными IoT-устройствами с поддержкой HTTP, MQTT, WebSocket, UDP.

## Компоненты
- **Драйверы:** HTTP, MQTT, WebSocket, UDP
- **Обнаружение:** UDP/mDNS
- **Сцены:** групповые команды
- **Автоматизации:** правила "если-то"
- **Телеметрия:** сбор данных с датчиков

## API Endpoints
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/` | Статус |
| GET | `/api/stats/overview` | Статистика |
| GET | `/api/rooms` | Комнаты |
| POST | `/api/devices` | Создать устройство |
| GET | `/api/devices` | Список устройств |
| GET | `/api/devices/{id}` | Детали устройства |
| PUT | `/api/devices/{id}` | Обновить устройство |
| DELETE | `/api/devices/{id}` | Удалить устройство |
| POST | `/api/devices/{id}/state` | Обновить состояние |
| POST | `/api/telemetry` | Добавить телеметрию |
| GET | `/api/devices/{id}/telemetry` | История телеметрии |
| POST | `/api/scenes` | Создать сцену |
| GET | `/api/scenes` | Список сцен |
| POST | `/api/scenes/{id}/execute` | Выполнить сцену |
| POST | `/api/automations` | Создать автоматизацию |
| GET | `/api/automations` | Список автоматизаций |
| WS | `/ws/devices` | WebSocket updates |

## Пресеты capabilities
| Тип | Capabilities |
|-----|--------------|
| light | power (bool), brightness (int 0–255) |
| relay | power (bool) |
| sensor | temperature, humidity, motion, illuminance |
| climate | temperature, target_temp, mode, fan_speed |
| display | power, text, brightness |

## Сцены (предопределённые)
good_morning, movie, away, sleep

## Запуск
```bash
docker compose up -d
```

## Порт
8004
