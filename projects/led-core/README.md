# LED Контроллер (led-core)

## Описание
Управление RGB матрицей 8×8 WS2812 через SPI.

## Компоненты
- **SPI-драйвер:** WS2812 (2.4 MHz)
- **Эффекты:** idle, listening, thinking, speaking, visualizer, notification, error, boot
- **Приоритеты:** LOW, NORMAL, HIGH, CRITICAL
- **Аудио-визуализатор:** FFT → 8 полос

## API Endpoints
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/` | Статус |
| GET | `/api/led/status` | Статус LED |
| POST | `/api/led/set` | Установить эффект |
| GET | `/api/led/effects` | Список эффектов |
| POST | `/api/led/clear` | Выключить матрицу |
| WS | `/ws/audio-stream` | Аудио-данные для визуализатора |

## Эффекты
- **idle** — мягкое дыхание (синий)
- **listening** — пульсирующий круг (голубой)
- **thinking** — бегущие точки (жёлтый)
- **speaking** — волны от центра (зелёный)
- **visualizer** — FFT бары (градиент зелёный→красный)
- **notification** — вспышка + затухание
- **error** — мигающий красный
- **boot** — радужный градиент

## Запуск
```bash
# Требует привилегий для SPI
docker compose up -d
```

## Порт
8005
