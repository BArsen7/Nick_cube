# Dashboard (dashboard-core)

## Описание
Центр управления Чудо-Кубом — единый веб-интерфейс.

## Модули
- **Сервисы** — управление (старт/стоп/рестарт/автозапуск)
- **Система** — мониторинг CPU, RAM, температуры, диск
- **AI Чат** — интерфейс для AI-ассистента
- **Музыка** — глобальный плеер
- **Календарь** — просмотр событий
- **LED** — управление подсветкой
- **IoT** — управление устройствами

## API Endpoints
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/` | Главная страница |
| GET | `/api/system/status` | Статус системы |
| GET | `/api/services` | Список сервисов |
| POST | `/api/services/{slug}/start` | Запустить сервис |
| POST | `/api/services/{slug}/stop` | Остановить сервис |
| POST | `/api/services/{slug}/restart` | Перезапустить сервис |
| POST | `/api/services/{slug}/autostart` | Переключить автозапуск |
| GET | `/api/proxy/health/{service}` | Проверка здоровья |
| WS | `/ws/status` | WebSocket updates |

## Запуск
```bash
docker compose up -d
```

## Порт
80

## Технологии
- **Backend:** FastAPI + Jinja2
- **Frontend:** HTMX + Alpine.js + Tailwind CSS
- **Тема:** тёмная
- **Шрифты:** Inter, JetBrains Mono
