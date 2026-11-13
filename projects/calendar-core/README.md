# Личный Календарь (calendar-core)

## Описание
Персональный календарь с NLP-созданием событий и напоминаниями.

## Компоненты
- **NLP Parser:** Ollama (Qwen2.5-1.5B)
- **Напоминания:** push, voice, visual
- **Категории:** предопределённые + пользовательские
- **Теги:** для организации событий

## API Endpoints
| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/` | Статус |
| GET | `/api/stats/overview` | Статистика |
| POST | `/api/events` | Создать событие |
| POST | `/api/events/nlp` | NLP-создание |
| GET | `/api/events` | Список событий |
| GET | `/api/events/{id}` | Детали события |
| PUT | `/api/events/{id}` | Обновить событие |
| DELETE | `/api/events/{id}` | Удалить событие |
| POST | `/api/events/{id}/reminders` | Добавить напоминание |
| GET | `/api/categories` | Категории |
| GET | `/api/tags` | Теги |
| POST | `/api/tags` | Создать тег |

## API Endpoints

## Категории (предопределённые)
Работа, Личное, Здоровье, Учёба, Встречи, Спорт, Дом

## Запуск
```bash
docker compose up -d
```

## Порт
8003
