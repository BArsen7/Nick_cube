# 🧪 Тестирование Чудо-Куба

## 📋 Содержание
1. [Структура тестов](#1-структура-тестов)
2. [Быстрый старт](#2-быстрый-старт)
3. [Запуск тестов](#3-запуск-тестов)
4. [Типы тестов](#4-типы-тестов)
5. [Покрытие](#5-покрытие)
6. [Тестирование на Banana Pi](#6-тестирование-на-banana-pi)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Структура тестов

```
tests/
├── integration/
│   └── test_services_integration.py    # Межсервисное взаимодействие
└── (в каждом сервисе)
    └── tests/
        ├── test_*.py                    # Базовые тесты
        └── test_*_comprehensive.py      # Комплексные тесты
```

### Статистика
| Компонент | Файлов | Тестов | Строк |
|-----------|--------|--------|-------|
| AI Core | 2 | 38 | ~750 |
| Music Core | 2 | 37 | ~585 |
| Calendar Core | 1 | 14 | ~192 |
| IoT Core | 2 | 33 | ~718 |
| LED Core | 1 | 18 | ~203 |
| Dashboard | 2 | 46 | ~932 |
| Integration | 1 | 12 | ~338 |
| **ИТОГО** | **11** | **186+** | **~3,717** |

---

## 2. Быстрый старт

### Предварительные требования

```bash
# Python 3.11+
python3 --version

# pytest
pip install pytest pytest-asyncio

# Зависимости сервисов
cd projects/ai-core && pip install -r requirements.txt
cd ../music-core && pip install -r requirements.txt
# ... и так далее для каждого сервиса
```

### Одна команда для запуска всех тестов

```bash
# Из корня проекта
cd /home/barsen/Python/Nick-cube
pytest tests/ projects/*/tests/ -v
```

---

## 3. Запуск тестов

### 3.1. Все тесты

```bash
# Все тесты в проекте
pytest -v

# С подсветкой результатов
pytest -v --color=yes

# С выводом логов при ошибках
pytest -v -s
```

### 3.2. Тесты конкретного сервиса

```bash
# AI Core
pytest projects/ai-core/tests/ -v

# Music Core
pytest projects/music-core/tests/ -v

# Calendar Core
pytest projects/calendar-core/tests/ -v

# IoT Core
pytest projects/iot-core/tests/ -v

# LED Core
pytest projects/led-core/tests/ -v

# Dashboard
pytest projects/dashboard-core/tests/ -v
```

### 3.3. Интеграционные тесты

```bash
# Все интеграционные тесты
pytest tests/integration/ -v

# Конкретный тест
pytest tests/integration/test_services_integration.py::test_ai_call_calendar -v
```

### 3.4. Конкретный тест

```bash
# По имени класса/функции
pytest projects/ai-core/tests/test_ai_core_comprehensive.py::test_config_defaults -v

# По маркеру
pytest -v -k "test_chat"

# По файлу и строке
pytest projects/ai-core/tests/test_ai_core_comprehensive.py::test_check_ollama_available:42 -v
```

### 3.5. Повторный запуск упавших

```bash
# pytest-repeat (установить: pip install pytest-repeat)
pytest --count=3 projects/ai-core/tests/

# pytest-flakefinder (проверка на неопределённость)
pytest --flake-finder --flake-runs=3 projects/ai-core/tests/
```

---

## 4. Типы тестов

### 4.1. Unit-тесты

Тестируют отдельные функции и классы без внешних зависимостей.

**Пример:**
```python
def test_track_creation(sample_track):
    """Создание трека"""
    assert sample_track.title == "Test Track"
    assert sample_track.artist == "Test Artist"
    assert sample_track.play_count == 0
```

**Где находятся:**
- `projects/*/tests/test_*.py`
- `projects/*/tests/test_*_comprehensive.py`

### 4.2. Mock-тесты

Тестируют код с мокаемыми внешними зависимостями (HTTP, Ollama, Docker).

**Пример:**
```python
@pytest.mark.asyncio
async def test_check_ollama_available():
    with patch('main.httpx.AsyncClient') as mock_client:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"models": [{"name": "qwen2.5:1.5b"}]}
        # ...
```

### 4.3. Integration-тесты

Тестируют взаимодействие между сервисами.

**Пример:**
```python
@pytest.mark.asyncio
async def test_ai_call_calendar():
    """AI вызывает календарь для создания события"""
    result = await execute_function_call("set_calendar_event", {...})
    assert result["status"] == "success"
```

**Где находятся:**
- `tests/integration/test_services_integration.py`

### 4.4. Фикстуры

Используются для изоляции тестов и подготовки данных.

```python
@pytest.fixture
def fresh_store():
    """Свежий IoTStore для изолированных тестов"""
    store = IoTStore()
    return store

@pytest.fixture
def sample_light_device():
    """Пример устройства — свет"""
    return Device(id=0, slug="light", name="Light", ...)
```

---

## 5. Покрытие

### 5.1. Текущее покрытие

| Сервис | Покрытие | Статус |
|--------|----------|--------|
| Dashboard | 85% | ✅ Отлично |
| LED | 75% | ✅ Хорошо |
| Calendar | 69% | ✅ Хорошо |
| IoT | 56% | ⚠️ Средне |
| AI | 36% | ⚠️ Средне |
| Music | 31% | ⚠️ Средне |
| **Всего** | **~55%** | |

### 5.2. Установка coverage

```bash
pip install coverage pytest-cov
```

### 5.3. Запуск с покрытием

```bash
# Общий отчёт
pytest --cov=projects/ai-core --cov=projects/music-core --cov=projects/dashboard-core -v

# С HTML отчётом
pytest --cov=projects/ --cov-report=html

# С терминальным отчётом
pytest --cov=projects/ --cov-report=term-missing

# Только сервис с низким покрытием
pytest --cov=projects/ai-core --cov-report=term-missing projects/ai-core/tests/
```

### 5.4. Генерация отчёта

```bash
# HTML отчёт
pytest --cov=projects/ --cov-report=html
# Открыть: htmlcov/index.html

# XML для CI/CD
pytest --cov=projects/ --cov-report=xml
# Отчёт: coverage.xml
```

### 5.5. Пороги покрытия

Добавить в `pyproject.toml` или `setup.cfg`:

```ini
[tool.pytest.ini_options]
addopts = --cov=projects/ --cov-report=term-missing --cov-fail-under=50
```

Теперь тесты падают, если покрытие < 50%.

---

## 6. Тестирование на Banana Pi

### 6.1. Подготовка

```bash
# Установить зависимости
sudo apt update
sudo apt install -y python3 python3-pip python3-venv

# Создать venv
python3 -m venv /opt/cube-venv
source /opt/cube-venv/bin/activate

# Установить pytest
pip install pytest pytest-asyncio
```

### 6.2. Запуск на устройстве

```bash
# Клонировать репозиторий
cd /mnt/ssd/projects
git clone <repo-url> Nick-cube
cd Nick-cube

# Запустить тесты
pytest projects/*/tests/ -v --tb=short
```

### 6.3. Тестирование Docker-сервисов

```bash
# Тесты требуют запущенных сервисов
cd /mnt/ssd/projects/dashboard/ai-core
docker compose up -d

# Запуск интеграционных тестов
pytest tests/integration/ -v --tb=short
```

### 6.4. Мониторинг во время тестов

```bash
# Нагрузка CPU/RAM
htop

# Логи Docker
docker logs -f ai-core --tail 50

# Свободное место
df -h /mnt/ssd
```

---

## 7. Troubleshooting

### 7.1. Ошибки при установке

```bash
# Ошибка: No module named 'pytest'
pip install pytest pytest-asyncio

# Ошибка: spidev not found (LED tests)
sudo apt install -y python3-spidev

# Ошибка: httpx timeout
# Увеличить timeout в тестах
# pytest -v --timeout=30
```

### 7.2. Пропущенные тесты

```
SKIP: тест пропущен
SKIP: condition met
```

**Причины:**
- Отсутствует опция (`--run-slow`)
- Невыполнено условие (нет Docker, нет Ollama)

**Решение:**
```bash
# Запустить все тесты, включая пропущенные
pytest -v --runxfail

# Показать причины пропуска
pytest -v -rs
```

### 7.3. Timeout-ошибки

```
TimeoutError: Test took too long
```

**Решение:**
```bash
# Увеличить таймаут для конкретного теста
pytest -v --timeout=60

# Или в conftest.py
pytest_plugins = ['pytest_timeout']
```

### 7.3. Memory errors (на Banana Pi)

```
MemoryError: Cannot allocate memory
```

**Решение:**
```bash
# Запустить только unit-тесты (без интеграционных)
pytest projects/*/tests/test_*_comprehensive.py -v -k "not integration"

# Увеличить swap
sudo fallocate -l 4G /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### 7.4. Mock-ошибки

```
AssertionError: Expected mock to be called
```

**Решение:**
```bash
# Показать вызовы mock
pytest -v -s --capture=no

# Проверить path patching
# Правильно: patch('module.function')
# Неправильно: patch('app.module.function')
```

### 7.5. Асинхронные ошибки

```
RuntimeWarning: AsyncIOStandaloneEventLoop is not running
```

**Решение:**
```python
# Добавить в начало файла
import pytest
import asyncio

@pytest.fixture(autouse=True)
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()
```

### 7.6. Полезные команды

```bash
# Показать все тесты без запуска
pytest --collect-only -q

# Запустить тесты с определённым маркером
pytest -v -m "slow"

# Пропустить медленные тесты
pytest -v -m "not slow"

# Запустить только упавшие тесты
pytest --lf  # last failed

# Перезапустить все тесты
pytest --cache-clear
```

---

## 8. CI/CD интеграция

### 8.1. GitHub Actions

```yaml
# .github/workflows/test.yml
name: Test

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install pytest pytest-asyncio pytest-cov
      
      - name: Run tests
        run: |
          pytest projects/*/tests/ tests/integration/ -v --cov=projects/ --cov-report=xml
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml
```

### 8.2. Локальный CI-скрипт

```bash
#!/bin/bash
# scripts/ci.sh

echo "=== Запуск тестов Чудо-Куба ==="

# 1. Установка
pip install pytest pytest-asyncio pytest-cov --quiet

# 2. Запуск
pytest projects/*/tests/ tests/integration/ \
  -v \
  --cov=projects/ \
  --cov-report=term-missing \
  --cov-report=html \
  --tb=short

# 3. Проверка покрытия
COVERAGE=$(pytest --cov=projects/ --cov-report=json 2>/dev/null | jq '.totals.percent_covered')
if (( $(echo "$COVERAGE < 50" | bc -l) )); then
  echo "❌ Покрытие меньше 50%"
  exit 1
fi

echo "✅ Все тесты пройдены!"
```

---

## 9. Чек-лист перед коммитом

- [ ] Все unit-тесты проходят (`pytest projects/*/tests/ -v`)
- [ ] Интеграционные тесты проходят (`pytest tests/integration/ -v`)
- [ ] Покрытие >= 50% (`pytest --cov=projects/`)
- [ ] Нет skipped тестов (`pytest -v -rs | grep SKIP`)
- [ ] Нет warnings (`pytest -v -W error::Warning`)
- [ ] Код форматирован (`black projects/`)
- [ ] Типы проверены (`mypy projects/`)

---

## 📚 Ресурсы

- [pytest docs](https://docs.pytest.org/)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/)
- [coverage.py](https://coverage.readthedocs.io/)
- [Project tests overview](./PROJECT_SUMMARY.md)

---

**Удачи в тестировании! 🧪**
