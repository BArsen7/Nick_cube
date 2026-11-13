# AI Ассистент (ai-core)

## Описание
Голосовой ИИ-ассистент с wake-word "Ник"/"Nick".

## Компоненты
- **Wake-word:** OpenWakeWord (модель "nick_v1")
- **STT:** Vosk (vosk-model-small-ru-0.22)
- **LLM:** Ollama (Qwen2.5-1.5B)
- **TTS:** Silero (ru_v3, speaker: xenia)

## API Endpoints
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/` | Статус сервиса |
| GET | `/api/status` | Статус AI |
| POST | `/api/chat` | Отправить сообщение |
| POST | `/api/wake_word/toggle` | Вкл/выкл wake-word |
| GET | `/api/config` | Получить конфигурацию |
| PUT | `/api/config` | Обновить конфигурацию |
| POST | `/api/function/call` | Вызов функции |
| WS | `/ws/chat` | WebSocket чат |

## Функции Function Calling
- `set_calendar_event` — создать событие в календаре
- `get_calendar_events` — получить события
- `play_music` — включить музыку
- `pause_music` — поставить музыку на паузу
- `next_track` — следующий трек
- `get_recommendations` — рекомендации
- `control_device` — управление IoT
- `get_device_status` — статус устройств
- `set_led_effect` — эффект LED
- `get_system_status` — статус системы

## Запуск
```bash
docker compose up -d
docker compose exec ollama ollama pull qwen2.5:1.5b-instruct-q4_K_M
```

## Порт
8002
