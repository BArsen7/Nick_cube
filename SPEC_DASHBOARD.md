# 🖥️ SPEC_DASHBOARD.md — Техническое задание на Dashboard (dashboard-core)

## 📋 Содержание
1. [Обзор модуля](#1-обзор-модуля)
2. [Цели и ограничения](#2-цели-и-ограничения)
3. [Архитектура](#3-архитектура)
4. [Технологический стек UI](#4-технологический-стек-ui)
5. [Layout и навигация](#5-layout-и-навигация)
6. [Модуль управления сервисами](#6-модуль-управления-сервисами)
7. [Модуль AI-ассистента](#7-модуль-ai-ассистента)
8. [Модуль музыки](#8-модуль-музыки)
9. [Модуль календаря](#9-модуль-календаря)
10. [Модуль подсветки](#10-модуль-подсветки)
11. [Модуль часов и утилит](#11-модуль-часов-и-утилит)
12. [Модуль Bluetooth](#12-модуль-bluetooth)
13. [Модуль IoT](#13-модуль-iot)
14. [Глобальный плеер](#14-глобальный-плеер)
15. [WebSocket-хаб](#15-websocket-хаб)
16. [Модель данных](#16-модель-данных)
17. [API модуля](#17-api-модуля)
18. [Аутентификация и безопасность](#18-аутентификация-и-безопасность)
19. [Требования к ресурсам](#19-требования-к-ресурсам)
20. [Конфигурация](#20-конфигурация)
21. [Логирование и отладка](#21-логирование-и-отладка)
22. [Критерии приёмки](#22-критерии-приёмки)
23. [План реализации](#23-план-реализации)

---

## 1. Обзор модуля

**dashboard-core** — единая веб-точка входа в систему Чудо-Куб, выполняющая роль Command Center для владельца. Dashboard объединяет управление всеми сервисами, взаимодействие с AI-ассистентом, воспроизведение музыки, работу с календарём, настройку подсветки, управление часами и Bluetooth в одном интерфейсе.

**Ключевые возможности:**
- Управление жизненным циклом всех сервисов (старт/стоп/рестарт/автозапуск)
- Отображение путей к директориям сервисов для удобного SSH-доступа
- AI-чат со стримингом ответов через SSE
- Глобальный музыкальный плеер с выбором вывода (куб/клиент)
- Визуальный календарь с NLP-созданием событий
- Управление RGB-матрицей (эффекты, цвета, яркость)
- Секундомер, таймер, будильники, настройка времени
- Управление Bluetooth-сопряжениями
- Карточки IoT-устройств с автогенерацией контролов
- Мониторинг состояния системы (CPU, RAM, температура, SSD)

**Ключевой принцип:** единый интерфейс без необходимости переключаться между разными сервисами. Всё, что нужно владельцу, находится на расстоянии одного клика.

---

## 2. Цели и ограничения

### Цели
1. Дать владельцу единый UI для управления всеми компонентами куба
2. Обеспечить реактивный UX без перезагрузок страниц (HTMX + Alpine.js)
3. Минимизировать потребление ресурсов (без тяжёлых SPA-фреймворков)
4. Сделать интерфейс расширяемым (добавление модулей без переписывания ядра)
5. Обеспечить работу с мобильных устройств (responsive design)
6. Поддержать темную тему (единый стиль с photosite)

### Ограничения платформы
| Параметр | Значение | Следствие |
|----------|----------|-----------|
| RAM | 4 ГБ | Без Node.js-сборки, только server-side rendering |
| CPU | ARM64 4-core | Jinja2 рендеринг быстрый, HTMX минимизирует нагрузку |
| Сеть | Локальная | Без HTTPS (опционально), без CDN |
| Браузеры | Современные | Поддержка ES6, WebSocket, SSE, Web Audio API |

### Ограничения функциональности
- Нет multi-user (персональная система)
- Нет push-уведомлений вне браузера (только в открытой вкладке)
- Нет оффлайн-режима (всё через сеть)
- Нет PWA (можно добавить позже)

---

## 3. Архитектура

```
┌─────────────────────────────────────────────────────────────┐
│              dashboard-core (Docker, :80)                    │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              FastAPI Application                      │  │
│  │                                                       │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐       │  │
│  │  │  Pages     │ │  API       │ │  WebSocket │       │  │
│  │  │  (Jinja2)  │ │  (REST)    │ │  Hub       │       │  │
│  │  └────────────┘ └────────────┘ └────────────┘       │  │
│  └──────────────────────────────────────────────────────┘  │
│         │                │                │                 │
│         ▼                ▼                ▼                 │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Service Orchestrator                     │  │
│  │  ┌────────────────────────────────────────────────┐  │  │
│  │  │  Docker SDK (docker-py)                        │  │  │
│  │  │  • container.start() / .stop() / .restart()    │  │  │
│  │  │  • docker-compose через subprocess             │  │  │
│  │  │  • services.yaml reader                        │  │  │
│  │  └────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────┘  │
│         │                                                   │
│         ▼                                                   │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Proxy Layer (прокси к сервисам)          │  │
│  │  /proxy/ai/*     → http://ai-core:8002/*              │  │
│  │  /proxy/music/*  → http://music-core:8001/*           │  │
│  │  /proxy/calendar/* → http://calendar-core:8003/*      │  │
│  │  /proxy/iot/*    → http://iot-core:8004/*             │  │
│  │  /proxy/led/*    → http://led-core:8005/*             │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Static Assets                           │  │
│  │  • Tailwind CSS (собранная)                          │  │
│  │  • HTMX 1.9.x                                        │  │
│  │  • Alpine.js 3.x                                     │  │
│  │  • Иконки (Heroicons / Lucide)                       │  │
│  │  • Шрифты (Inter, JetBrains Mono)                    │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### Принципы работы

1. **Server-Side Rendering:** все страницы рендерятся на сервере через Jinja2
2. **HTMX:** обновление частей страницы без полной перезагрузки
3. **Alpine.js:** микро-интерактивность (плеер, таймер, секундомер)
4. **Proxy Layer:** Dashboard проксирует запросы к сервисам, чтобы клиент работал с единым origin (обход CORS, упрощение)
5. **WebSocket Hub:** единая точка для всех real-time событий

---

## 4. Технологический стек UI

### 4.1. FastAPI + Jinja2
- Рендеринг HTML на сервере
- Шаблоны с наследованием (`base.html` → страницы)
- Передача данных через контекст шаблонов

### 4.2. HTMX
- `hx-get`, `hx-post` для AJAX-запросов
- `hx-swap="innerHTML"` для обновления частей DOM
- `hx-trigger` для событий (click, change, load)
- `hx-indicator` для спиннеров
- `hx-confirm` для подтверждений опасных действий

### 4.3. Alpine.js
- Реактивные данные: `x-data="{ isPlaying: false }"`
- Обработчики: `@click="togglePlay()"`
- Двустороннее связывание: `x-model="volume"`
- Глобальные компоненты: `Alpine.data('musicPlayer', () => ({...}))`

### 4.4. Tailwind CSS
- Утилитарные классы для быстрой вёрстки
- Тёмная тема: `dark:` префиксы
- Конфигурация в `tailwind.config.js` (кастомные цвета под стиль photosite)
- Сборка через `tailwindcss` CLI (без Node.js в runtime)

### 4.5. Иконки
- **Lucide Icons** (SVG, lightweight)
- Инлайн в шаблонах через Jinja2-макросы
- Кастомные иконки для сервисов

### 4.6. Шрифты
- **Inter** — основной UI-шрифт
- **JetBrains Mono** — для кода, путей, технических данных
- Локальные файлы (без CDN)

---

## 5. Layout и навигация

### 5.1. Общая структура

```
┌─────────────────────────────────────────────────────────────┐
│  [Logo]  Open Executive Dashboard          [CPU] [RAM] [🌡] │  ← Top Bar (sticky)
├──────────┬──────────────────────────────────────────────────┤
│          │                                                  │
│  Sidebar │              Main Content                        │
│          │                                                  │
│  🏠 Обзор│  (динамически подгружается через HTMX)           │
│  🤖 AI   │                                                  │
│  🎵 Музыка│                                                 │
│  📅 Календарь│                                              │
│  💡 Свет │                                                  │
│  ⏱ Часы  │                                                  │
│  📡 BT   │                                                  │
│  🔌 IoT  │                                                  │
│          │                                                  │
│          │                                                  │
├──────────┴──────────────────────────────────────────────────┤
│  [🎵 Global Player]  ◀ ⏸ ▶  Track Name  ▬▬▬▬▬▬▬  🔊      │  ← Sticky Footer
└─────────────────────────────────────────────────────────────┘
```

### 5.2. Top Bar

- **Логотип** и название системы
- **Системные метрики** (обновляются через HTMX polling каждые 5 сек):
  - CPU: `42%` (с цветовой индикацией)
  - RAM: `2.1 / 4.0 GB`
  - Температура: `52°C`
  - SSD: `234 / 1000 GB`

### 5.3. Sidebar

- Навигация по модулям
- Активный пункт подсвечивается
- Сворачивается на мобильных (hamburger menu)
- Показывает статус сервисов (зелёная/красная точка)

### 5.4. Main Content

- Заголовки страниц
- Контент модуля
- HTMX-обновления без перезагрузки

### 5.5. Sticky Footer (Global Player)

- Всегда виден при навигации
- Сворачивается в мини-режим (только название + кнопки)
- Разворачивается в полный режим (обложка, прогресс, громкость)
- Сохраняет состояние при переходе между страницами

---

## 6. Модуль управления сервисами

### 6.1. Карточка сервиса

Каждый сервис представлен карточкой с информацией:

```
┌─────────────────────────────────────────────────────────┐
│  🟢 AI Ассистент                         [⚙] [❓]       │
│  ─────────────────────────────────────────────────────  │
│  Статус:    Running (uptime: 2h 15m)                    │
│  Порт:      :8002                                       │
│  Путь:      /mnt/ssd/projects/dashboard/ai-core         │
│  Контейнер: ai-core                                     │
│  CPU: 12%  RAM: 1.7 GB                                  │
│  ─────────────────────────────────────────────────────  │
│  [▶ Start]  [⏹ Stop]  [🔄 Restart]  [📋 Logs]          │
│  Автозапуск: [🟢 ON]                                    │
└─────────────────────────────────────────────────────────┘
```

### 6.2. Конфигурация сервисов (`services.yaml`)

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
    critical: true  # Критичный сервис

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
```

### 6.3. Service Orchestrator

```python
import docker
import subprocess
import yaml
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

@dataclass
class ServiceInfo:
    name: str
    status: str  # running | stopped | starting | stopping | error
    uptime: Optional[int]
    cpu_percent: float
    memory_mb: int
    port: int
    path: str
    autostart: bool
    health: str  # healthy | unhealthy | unknown

class ServiceOrchestrator:
    def __init__(self, config_path: str = "/app/services.yaml"):
        self.docker = docker.from_env()
        self.config = self._load_config(config_path)
    
    def _load_config(self, path: str) -> dict:
        with open(path) as f:
            return yaml.safe_load(f)
    
    def get_all_services(self) -> list[ServiceInfo]:
        """Получить статус всех сервисов."""
        result = []
        for slug, cfg in self.config['services'].items():
            info = self._get_service_info(slug, cfg)
            result.append(info)
        return result
    
    def _get_service_info(self, slug: str, cfg: dict) -> ServiceInfo:
        """Получить информацию об одном сервисе."""
        try:
            if cfg['type'] == 'docker_compose':
                return self._get_compose_info(slug, cfg)
            else:
                return self._get_container_info(slug, cfg)
        except Exception as e:
            return ServiceInfo(
                name=cfg['name'], status='error', uptime=None,
                cpu_percent=0, memory_mb=0, port=cfg['port'],
                path=cfg['project_dir'], autostart=cfg['autostart'],
                health='unknown'
            )
    
    def _get_compose_info(self, slug: str, cfg: dict) -> ServiceInfo:
        """Информация о docker-compose проекте."""
        project_dir = Path(cfg['project_dir'])
        
        # Проверка запущен ли
        result = subprocess.run(
            ['docker', 'compose', 'ps', '--format', 'json'],
            cwd=project_dir, capture_output=True, text=True
        )
        
        if result.returncode != 0 or not result.stdout.strip():
            return ServiceInfo(
                name=cfg['name'], status='stopped', uptime=None,
                cpu_percent=0, memory_mb=0, port=cfg['port'],
                path=str(project_dir), autostart=cfg['autostart'],
                health='unknown'
            )
        
        # Парсинг статуса контейнеров
        containers = [json.loads(line) for line in result.stdout.strip().split('\n') if line]
        main_container = next((c for c in containers if c.get('Service') == slug), containers[0])
        
        status = 'running' if 'Up' in main_container.get('State', '') else 'stopped'
        
        # Получение метрик через Docker SDK
        container_name = main_container.get('Name', slug)
        try:
            container = self.docker.containers.get(container_name)
            stats = container.stats(stream=False)
            cpu_percent = self._calculate_cpu_percent(stats)
            memory_mb = stats['memory_stats']['usage'] / 1024 / 1024
        except Exception:
            cpu_percent = 0
            memory_mb = 0
        
        return ServiceInfo(
            name=cfg['name'], status=status,
            uptime=self._parse_uptime(main_container.get('State', '')),
            cpu_percent=cpu_percent, memory_mb=int(memory_mb),
            port=cfg['port'], path=str(project_dir),
            autostart=cfg['autostart'], health='healthy' if status == 'running' else 'unknown'
        )
    
    async def start_service(self, slug: str) -> dict:
        """Запустить сервис."""
        cfg = self.config['services'][slug]
        project_dir = Path(cfg['project_dir'])
        
        if cfg['type'] == 'docker_compose':
            result = subprocess.run(
                ['docker', 'compose', 'up', '-d'],
                cwd=project_dir, capture_output=True, text=True
            )
            return {'status': 'ok' if result.returncode == 0 else 'error', 'output': result.stdout}
        else:
            container = self.docker.containers.get(slug)
            container.start()
            return {'status': 'ok'}
    
    async def stop_service(self, slug: str) -> dict:
        """Остановить сервис."""
        cfg = self.config['services'][slug]
        project_dir = Path(cfg['project_dir'])
        
        if cfg['type'] == 'docker_compose':
            result = subprocess.run(
                ['docker', 'compose', 'down'],
                cwd=project_dir, capture_output=True, text=True
            )
            return {'status': 'ok' if result.returncode == 0 else 'error'}
        else:
            container = self.docker.containers.get(slug)
            container.stop()
            return {'status': 'ok'}
    
    async def restart_service(self, slug: str) -> dict:
        """Перезапустить сервис."""
        cfg = self.config['services'][slug]
        project_dir = Path(cfg['project_dir'])
        
        if cfg['type'] == 'docker_compose':
            result = subprocess.run(
                ['docker', 'compose', 'restart'],
                cwd=project_dir, capture_output=True, text=True
            )
            return {'status': 'ok' if result.returncode == 0 else 'error'}
        else:
            container = self.docker.containers.get(slug)
            container.restart()
            return {'status': 'ok'}
    
    async def toggle_autostart(self, slug: str) -> dict:
        """Переключить автозапуск (меняет restart policy в compose файле)."""
        cfg = self.config['services'][slug]
        compose_path = Path(cfg['project_dir']) / cfg['compose_file']
        
        # Чтение compose файла
        with open(compose_path) as f:
            compose = yaml.safe_load(f)
        
        # Переключение restart policy
        service_name = list(compose['services'].keys())[0]
        current_restart = compose['services'][service_name].get('restart', 'no')
        new_restart = 'no' if current_restart == 'always' else 'always'
        compose['services'][service_name]['restart'] = new_restart
        
        # Запись обратно
        with open(compose_path, 'w') as f:
            yaml.dump(compose, f, default_flow_style=False, sort_keys=False)
        
        # Обновление конфига в памяти
        cfg['autostart'] = (new_restart == 'always')
        
        # Перезапуск для применения
        await self.restart_service(slug)
        
        return {'status': 'ok', 'autostart': cfg['autostart']}
    
    async def get_logs(self, slug: str, lines: int = 100) -> str:
        """Получить логи сервиса."""
        cfg = self.config['services'][slug]
        project_dir = Path(cfg['project_dir'])
        
        if cfg['type'] == 'docker_compose':
            result = subprocess.run(
                ['docker', 'compose', 'logs', '--tail', str(lines)],
                cwd=project_dir, capture_output=True, text=True
            )
            return result.stdout
        else:
            container = self.docker.containers.get(slug)
            return container.logs(tail=lines).decode('utf-8')
```

### 6.4. API управления сервисами

```python
@router.get("/api/services")
async def list_services():
    """Список всех сервисов с их статусом."""
    return orchestrator.get_all_services()

@router.post("/api/services/{slug}/start")
async def start_service(slug: str):
    return await orchestrator.start_service(slug)

@router.post("/api/services/{slug}/stop")
async def stop_service(slug: str):
    return await orchestrator.stop_service(slug)

@router.post("/api/services/{slug}/restart")
async def restart_service(slug: str):
    return await orchestrator.restart_service(slug)

@router.post("/api/services/{slug}/autostart")
async def toggle_autostart(slug: str):
    return await orchestrator.toggle_autostart(slug)

@router.get("/api/services/{slug}/logs")
async def get_logs(slug: str, lines: int = 100):
    logs = await orchestrator.get_logs(slug, lines)
    return HTMLResponse(f"<pre>{logs}</pre>")

@router.get("/api/services/{slug}/health")
async def health_check(slug: str):
    """Проверка здоровья через health_check_url."""
    cfg = orchestrator.config['services'][slug]
    url = f"http://localhost:{cfg['port']}{cfg['health_check_url']}"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(url)
            return {'status': 'healthy' if r.status_code == 200 else 'unhealthy'}
    except Exception:
        return {'status': 'unreachable'}
```

### 6.5. HTMX-шаблон карточки сервиса

```html
<!-- templates/components/service_card.html -->
<div class="bg-gray-800 rounded-lg p-4 border border-gray-700"
     id="service-{{ service.slug }}">
  
  <div class="flex items-center justify-between mb-3">
    <div class="flex items-center gap-2">
      <span class="w-3 h-3 rounded-full 
                   {% if service.status == 'running' %}bg-green-500
                   {% elif service.status == 'stopped' %}bg-gray-500
                   {% else %}bg-red-500{% endif %}"></span>
      <h3 class="text-lg font-semibold text-white">{{ service.name }}</h3>
    </div>
    <div class="flex gap-2">
      <a href="http://cube.local:{{ service.port }}" target="_blank"
         class="text-gray-400 hover:text-white" title="Открыть">
        <svg>...</svg>
      </a>
      <button hx-get="/api/services/{{ service.slug }}/logs"
              hx-target="#modal-content"
              class="text-gray-400 hover:text-white" title="Логи">
        <svg>...</svg>
      </button>
    </div>
  </div>
  
  <div class="text-sm text-gray-400 space-y-1 mb-3">
    <div><span class="text-gray-500">Статус:</span> 
         <span class="text-white">{{ service.status }}</span>
         {% if service.uptime %} ({{ service.uptime }}){% endif %}</div>
    <div><span class="text-gray-500">Порт:</span> 
         <span class="font-mono text-white">:{{ service.port }}</span></div>
    <div class="flex items-center gap-2">
      <span class="text-gray-500">Путь:</span>
      <code class="text-xs bg-gray-900 px-2 py-0.5 rounded text-blue-300">
        {{ service.path }}
      </code>
      <button onclick="navigator.clipboard.writeText('{{ service.path }}')"
              class="text-gray-400 hover:text-white" title="Копировать">
        <svg>...</svg>
      </button>
    </div>
    <div class="flex gap-4">
      <span><span class="text-gray-500">CPU:</span> 
            <span class="text-white">{{ service.cpu_percent|round(1) }}%</span></span>
      <span><span class="text-gray-500">RAM:</span> 
            <span class="text-white">{{ service.memory_mb }} MB</span></span>
    </div>
  </div>
  
  <div class="flex gap-2 mb-3">
    <button hx-post="/api/services/{{ service.slug }}/start"
            hx-target="#service-{{ service.slug }}"
            hx-swap="outerHTML"
            class="px-3 py-1 bg-green-600 hover:bg-green-700 rounded text-sm"
            {% if service.status == 'running' %}disabled{% endif %}>
      ▶ Start
    </button>
    <button hx-post="/api/services/{{ service.slug }}/stop"
            hx-target="#service-{{ service.slug }}"
            hx-swap="outerHTML"
            hx-confirm="Остановить {{ service.name }}?"
            class="px-3 py-1 bg-red-600 hover:bg-red-700 rounded text-sm"
            {% if service.status == 'stopped' %}disabled{% endif %}>
      ⏹ Stop
    </button>
    <button hx-post="/api/services/{{ service.slug }}/restart"
            hx-target="#service-{{ service.slug }}"
            hx-swap="outerHTML"
            class="px-3 py-1 bg-yellow-600 hover:bg-yellow-700 rounded text-sm">
      🔄 Restart
    </button>
  </div>
  
  <div class="flex items-center justify-between">
    <span class="text-sm text-gray-400">Автозапуск:</span>
    <button hx-post="/api/services/{{ service.slug }}/autostart"
            hx-target="#service-{{ service.slug }}"
            hx-swap="outerHTML"
            class="px-3 py-1 rounded text-sm
                   {% if service.autostart %}bg-green-600
                   {% else %}bg-gray-600{% endif %}">
      {% if service.autostart %}🟢 ON{% else %}⚪ OFF{% endif %}
    </button>
  </div>
</div>
```

---

## 7. Модуль AI-ассистента

### 7.1. Интерфейс чата

```
┌─────────────────────────────────────────────────────────┐
│  🤖 AI Ассистент                                         │
│  ─────────────────────────────────────────────────────  │
│                                                          │
│  [Сообщения чата...]                                     │
│                                                          │
│  👤 Поставь встречу с командой завтра в 15:00           │
│                                                          │
│  🤖 Встреча "Встреча с командой" добавлена на           │
│     завтра (14 ноября) в 15:00. Напоминание за           │
│     15 минут.                                            │
│                                                          │
│  ─────────────────────────────────────────────────────  │
│  [🎤] [Введите сообщение...                    ] [➤]    │
│                                                          │
│  [Очистить историю]  [Настройки]  [Функции]             │
└─────────────────────────────────────────────────────────┘
```

### 7.2. SSE-стриминг ответов

```html
<!-- templates/pages/ai_chat.html -->
<div x-data="aiChat()" class="h-full flex flex-col">
  
  <!-- История сообщений -->
  <div class="flex-1 overflow-y-auto p-4 space-y-4" id="chat-messages">
    <template x-for="msg in messages" :key="msg.id">
      <div :class="msg.role === 'user' ? 'flex justify-end' : 'flex justify-start'">
        <div :class="msg.role === 'user' 
                      ? 'bg-blue-600 text-white max-w-[70%]' 
                      : 'bg-gray-700 text-gray-100 max-w-[70%]'"
             class="rounded-lg px-4 py-2">
          <div x-html="msg.content"></div>
          <div x-show="msg.isStreaming" class="inline-block ml-1">▊</div>
        </div>
      </div>
    </template>
  </div>
  
  <!-- Поле ввода -->
  <div class="border-t border-gray-700 p-4 flex gap-2">
    <button @click="toggleVoiceInput()" 
            :class="isRecording ? 'bg-red-600' : 'bg-gray-600'"
            class="p-2 rounded-lg">
      🎤
    </button>
    <input x-model="inputText" 
           @keydown.enter="sendMessage()"
           type="text" 
           placeholder="Введите сообщение..."
           class="flex-1 bg-gray-800 text-white px-4 py-2 rounded-lg">
    <button @click="sendMessage()"
            :disabled="!inputText.trim() || isStreaming"
            class="px-4 py-2 bg-blue-600 hover:bg-blue-700 rounded-lg">
      ➤
    </button>
  </div>
</div>

<script>
function aiChat() {
  return {
    messages: [],
    inputText: '',
    isStreaming: false,
    isRecording: false,
    
    async sendMessage() {
      if (!this.inputText.trim() || this.isStreaming) return;
      
      const userMsg = { id: Date.now(), role: 'user', content: this.inputText };
      this.messages.push(userMsg);
      
      const assistantMsg = { id: Date.now() + 1, role: 'assistant', content: '', isStreaming: true };
      this.messages.push(assistantMsg);
      
      const text = this.inputText;
      this.inputText = '';
      this.isStreaming = true;
      
      try {
        const response = await fetch('/proxy/ai/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: text })
        });
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          
          const chunk = decoder.decode(value);
          const lines = chunk.split('\n').filter(l => l.startsWith('data: '));
          
          for (const line of lines) {
            const data = JSON.parse(line.slice(6));
            
            if (data.type === 'token') {
              assistantMsg.content += data.content;
            } else if (data.type === 'done') {
              assistantMsg.isStreaming = false;
            }
          }
        }
      } catch (e) {
        assistantMsg.content = 'Ошибка: ' + e.message;
        assistantMsg.isStreaming = false;
      }
      
      this.isStreaming = false;
    },
    
    async toggleVoiceInput() {
      if (this.isRecording) {
        this.stopRecording();
      } else {
        this.startRecording();
      }
    },
    
    async startRecording() {
      // Web Audio API для записи
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      this.mediaRecorder = new MediaRecorder(stream);
      this.audioChunks = [];
      
      this.mediaRecorder.ondataavailable = (e) => {
        this.audioChunks.push(e.data);
      };
      
      this.mediaRecorder.onstop = async () => {
        const blob = new Blob(this.audioChunks, { type: 'audio/wav' });
        await this.processVoiceInput(blob);
        stream.getTracks().forEach(t => t.stop());
      };
      
      this.mediaRecorder.start();
      this.isRecording = true;
      
      // Автоостановка через 10 секунд
      setTimeout(() => {
        if (this.isRecording) this.stopRecording();
      }, 10000);
    },
    
    stopRecording() {
      this.mediaRecorder.stop();
      this.isRecording = false;
    },
    
    async processVoiceInput(blob) {
      const formData = new FormData();
      formData.append('audio', blob);
      
      const response = await fetch('/proxy/ai/api/voice/process', {
        method: 'POST',
        body: formData
      });
      
      const result = await response.json();
      this.inputText = result.transcript;
      await this.sendMessage();
    }
  };
}
</script>
```

### 7.3. Настройки AI

```
┌─────────────────────────────────────────────────────────┐
│  ⚙️ Настройки AI                                         │
│  ─────────────────────────────────────────────────────  │
│                                                          │
│  Модель LLM:                                             │
│  [qwen2.5:1.5b-instruct-q4_K_M ▾]                       │
│                                                          │
│  Температура:                                            │
│  [▬▬▬▬▬▬▬▬▬▬▬▬▬▬] 0.7                                   │
│                                                          │
│  Голос TTS:                                              │
│  [xenia ▾]                                               │
│                                                          │
│  Скорость речи:                                          │
│  [▬▬▬▬▬▬▬▬▬▬▬▬▬▬] 1.0                                   │
│                                                          │
│  Wake Word:                                              │
│  [🟢 Включён]  Модель: [hey_jarvis ▾]                   │
│                                                          │
│  [💾 Сохранить]  [🔄 Сбросить]                           │
└─────────────────────────────────────────────────────────┘
```

---

## 8. Модуль музыки

### 8.1. Интерфейс библиотеки

```
┌─────────────────────────────────────────────────────────┐
│  🎵 Музыкальная библиотека                               │
│  ─────────────────────────────────────────────────────  │
│  [🔍 Поиск...]  [Жанр ▾]  [Год ▾]  [Сортировка ▾]      │
│                                                          │
│  ┌─────────────────────────────────────────────────┐   │
│  │ # │ Название           │ Артист        │ ⏱   │ ▶ │   │
│  │───┼────────────────────┼───────────────┼─────┼───│   │
│  │ 1 │ Comfortably Numb   │ Pink Floyd    │ 6:22│ ▶ │   │
│  │ 2 │ Wish You Were Here │ Pink Floyd    │ 5:34│ ▶ │   │
│  │ 3 │ Stairway to Heaven │ Led Zeppelin  │ 8:02│ ▶ │   │
│  └─────────────────────────────────────────────────┘   │
│                                                          │
│  📊 Статистика: 5420 треков | 342 артиста | 142 часа    │
│                                                          │
│  [🔄 Сканировать]  [🧠 Анализ признаков]                │
└─────────────────────────────────────────────────────────┘
```

### 8.2. Интерфейс рекомендаций

```
┌─────────────────────────────────────────────────────────┐
│  🧠 Рекомендации                                         │
│  ─────────────────────────────────────────────────────  │
│                                                          │
│  🎯 Похожие на "Comfortably Numb":                       │
│  [Карточки треков с обложками]                           │
│                                                          │
│  🔍 Открытия (новое для вас):                            │
│  [Карточки треков]                                       │
│                                                          │
│  😊 По настроению:                                       │
│  [Энергичное] [Спокойное] [Грустное] [Радостное]        │
│                                                          │
│  📋 На основе плейлиста "Вечерний рок":                  │
│  [Карточки треков]                                       │
└─────────────────────────────────────────────────────────┘
```

### 8.3. Переключатель вывода звука

```html
<!-- Компонент выбора вывода в глобальном плеере -->
<div class="flex items-center gap-2">
  <span class="text-xs text-gray-400">Вывод:</span>
  <div class="flex rounded-lg overflow-hidden border border-gray-600">
    <button @click="setTarget('client')"
            :class="target === 'client' ? 'bg-blue-600' : 'bg-gray-700'"
            class="px-3 py-1 text-xs">
      📱 Здесь
    </button>
    <button @click="setTarget('cube')"
            :class="target === 'cube' ? 'bg-blue-600' : 'bg-gray-700'"
            class="px-3 py-1 text-xs">
      🔊 На кубе
    </button>
  </div>
</div>
```

---

## 9. Модуль календаря

### 9.1. Визуальный календарь

```
┌─────────────────────────────────────────────────────────┐
│  📅 Календарь                  [Месяц ▾] [Неделя] [День]│
│  ─────────────────────────────────────────────────────  │
│                                                          │
│  Ноябрь 2026                                             │
│  ┌─────┬─────┬─────┬─────┬─────┬─────┬─────┐          │
│  │ Пн  │ Вт  │ Ср  │ Чт  │ Пт  │ Сб  │ Вс  │          │
│  ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤          │
│  │     │     │     │     │     │     │  1  │          │
│  │  2  │  3  │  4  │  5  │  6  │  7  │  8  │          │
│  │ ●   │     │ ●   │     │     │     │     │          │
│  ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤          │
│  │  9  │ 10  │ 11  │ 12  │ 13  │ 14  │ 15  │          │
│  │     │     │     │     │ ★   │ ●   │     │          │
│  ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤          │
│  │ ...                                                   │
│  └──────────────────────────────────────────────────┘  │
│                                                          │
│  [➕ Добавить событие]  [🗣 Голосом]                     │
│                                                          │
│  📝 Сегодня, 13 ноября:                                  │
│  • 15:00 Встреча с командой (Встречи)                   │
│  • 19:00 Тренировка (Спорт)                              │
└─────────────────────────────────────────────────────────┘
```

### 9.2. NLP-создание события

```html
<div x-data="nlpEventCreator()" class="mb-4">
  <div class="flex gap-2">
    <input x-model="text"
           @keydown.enter="parseAndPreview()"
           placeholder="Например: встреча с командой завтра в 15:00"
           class="flex-1 bg-gray-800 text-white px-4 py-2 rounded-lg">
    <button @click="parseAndPreview()"
            :disabled="!text.trim() || isParsing"
            class="px-4 py-2 bg-blue-600 rounded-lg">
      <span x-show="!isParsing">✨ Создать</span>
      <span x-show="isParsing">⏳</span>
    </button>
  </div>
  
  <!-- Предпросмотр распарсенного события -->
  <div x-show="preview" x-transition class="mt-2 bg-gray-800 rounded-lg p-3">
    <div class="text-sm text-gray-400 mb-1">Будет создано:</div>
    <div class="text-white">
      <strong x-text="preview?.title"></strong>
      <span class="text-gray-400">•</span>
      <span x-text="formatDateTime(preview?.start_time)"></span>
      <span class="text-gray-400">•</span>
      <span x-text="preview?.duration_minutes + ' мин'"></span>
    </div>
    <div class="flex gap-2 mt-2">
      <button @click="confirmCreate()" class="px-3 py-1 bg-green-600 rounded text-sm">
        ✓ Подтвердить
      </button>
      <button @click="preview = null" class="px-3 py-1 bg-gray-600 rounded text-sm">
        ✕ Отмена
      </button>
    </div>
  </div>
</div>
```

---

## 10. Модуль подсветки

### 10.1. Интерфейс управления

```
┌─────────────────────────────────────────────────────────┐
│  💡 Управление подсветкой                                │
│  ─────────────────────────────────────────────────────  │
│                                                          │
│  ┌─────────────────────────────────────────────────┐   │
│  │                                                 │   │
│  │          [Превью матрицы 8×8]                   │   │
│  │          (визуализация эффекта)                 │   │
│  │                                                 │   │
│  └─────────────────────────────────────────────────┘   │
│                                                          │
│  Эффект:                                                 │
│  [idle] [listening] [thinking] [speaking] [visualizer]  │
│  [notification] [error] [boot]                           │
│                                                          │
│  Основной цвет:                                          │
│  [🎨 Color picker]  #0088FF                             │
│                                                          │
│  Яркость:                                                │
│  [▬▬▬▬▬▬▬▬▬▬▬▬▬▬] 80%                                   │
│                                                          │
│  Скорость:                                               │
│  [▬▬▬▬▬▬▬▬▬▬▬▬▬▬] 1.0                                   │
│                                                          │
│  Длительность: [Бесконечно ▾]                            │
│                                                          │
│  [💾 Сохранить как пресет]                               │
│                                                          │
│  📋 Пресеты:                                             │
│  [Утро] [Кино] [Работа] [Сон] [+ Добавить]              │
└─────────────────────────────────────────────────────────┘
```

### 10.2. Превью матрицы

```html
<!-- Визуализация 8×8 матрицы в браузере -->
<div class="grid grid-cols-8 gap-1 w-64 h-64 mx-auto" 
     x-data="matrixPreview()"
     x-init="startPreview()">
  <template x-for="i in 64" :key="i">
    <div :style="`background-color: rgb(${pixels[i-1][0]}, ${pixels[i-1][1]}, ${pixels[i-1][2]})`"
         class="rounded-sm"></div>
  </template>
</div>
```

---

## 11. Модуль часов и утилит

### 11.1. Интерфейс

```
┌─────────────────────────────────────────────────────────┐
│  ⏱ Часы и утилиты                                        │
│  ─────────────────────────────────────────────────────  │
│  [Часы] [Секундомер] [Таймер] [Будильники]              │
│                                                          │
│  ═══════════════════════════════════════════════════    │
│                                                          │
│  🕐 Текущее время:                                       │
│  14:32:05  (Пятница, 13 ноября 2026)                    │
│  [🔄 Синхронизировать с NTP]  [✏️ Установить вручную]   │
│                                                          │
│  ⏱ Секундомер:                                           │
│  00:05:23.45                                             │
│  [▶ Старт] [⏸ Пауза] [🔄 Сброс] [🏁 Круг]              │
│                                                          │
│  Круги:                                                  │
│  #1: 00:02:15.32                                         │
│  #2: 00:03:08.13                                         │
│                                                          │
│  ⏲ Таймер:                                               │
│  [00] : [15] : [00]                                      │
│  [▶ Старт] [⏸ Пауза] [🔄 Сброс]                         │
│  Пресеты: [5 мин] [10 мин] [25 мин (Pomodoro)]          │
│                                                          │
│  ⏰ Будильники:                                          │
│  ┌─────────────────────────────────────────────────┐   │
│  │ 07:00  Пн-Пт  Зарядка            [🟢] [✏️] [🗑] │   │
│  │ 09:00  Ежедневно  Встреча         [🟢] [✏️] [🗑] │   │
│  │ 22:00  Ежедневно  Отбой           [⚪] [✏️] [🗑] │   │
│  └─────────────────────────────────────────────────┘   │
│  [➕ Добавить будильник]                                 │
└─────────────────────────────────────────────────────────┘
```

### 11.2. Реализация на Alpine.js

```javascript
// Секундомер (работает полностью в браузере)
Alpine.data('stopwatch', () => ({
  isRunning: false,
  startTime: 0,
  elapsed: 0,
  laps: [],
  intervalId: null,
  
  start() {
    if (this.isRunning) return;
    this.startTime = Date.now() - this.elapsed;
    this.isRunning = true;
    this.intervalId = setInterval(() => {
      this.elapsed = Date.now() - this.startTime;
    }, 10);  // Обновление каждые 10 мс
  },
  
  pause() {
    this.isRunning = false;
    clearInterval(this.intervalId);
  },
  
  reset() {
    this.pause();
    this.elapsed = 0;
    this.laps = [];
  },
  
  lap() {
    this.laps.unshift(this.elapsed);
  },
  
  format(ms) {
    const minutes = Math.floor(ms / 60000);
    const seconds = Math.floor((ms % 60000) / 1000);
    const centiseconds = Math.floor((ms % 1000) / 10);
    return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${String(centiseconds).padStart(2, '0')}`;
  }
}));

// Таймер (с уведомлением на сервере)
Alpine.data('timer', () => ({
  hours: 0,
  minutes: 15,
  seconds: 0,
  isRunning: false,
  remaining: 0,
  intervalId: null,
  
  start() {
    const total = (this.hours * 3600 + this.minutes * 60 + this.seconds) * 1000;
    if (total <= 0) return;
    
    this.remaining = total;
    this.isRunning = true;
    
    // Установка будильника на сервере (для голосового уведомления)
    fetch('/api/timer/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ duration_ms: total })
    });
    
    this.intervalId = setInterval(() => {
      this.remaining -= 100;
      if (this.remaining <= 0) {
        this.finish();
      }
    }, 100);
  },
  
  finish() {
    clearInterval(this.intervalId);
    this.isRunning = false;
    this.remaining = 0;
    // Уведомление через WebSocket
  },
  
  format(ms) {
    const h = Math.floor(ms / 3600000);
    const m = Math.floor((ms % 3600000) / 60000);
    const s = Math.floor((ms % 60000) / 1000);
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }
}));
```

---

## 12. Модуль Bluetooth

### 12.1. Интерфейс

```
┌─────────────────────────────────────────────────────────┐
│  📡 Bluetooth                                            │
│  ─────────────────────────────────────────────────────  │
│                                                          │
│  Статус: [🟢 Включён]  Видимость: [🟢 Видим для сопряж.]│
│                                                          │
│  Имя устройства: [Чудо-Куб]  [✏️]                       │
│                                                          │
│  🔍 Обнаруженные устройства:                             │
│  ┌─────────────────────────────────────────────────┐   │
│  │ 📱 iPhone Арсений      [Сопрячь]  [🔗 85%]      │   │
│  │ 🎧 AirPods Pro         [Сопрячь]  [🔗 62%]      │   │
│  └─────────────────────────────────────────────────┘   │
│  [🔄 Сканировать]                                      │
│                                                          │
│  ✓ Сопряжённые устройства:                               │
│  ┌─────────────────────────────────────────────────┐   │
│  │ 📱 iPhone Арсений      [🟢 Подключён] [⚙️] [🗑]  │   │
│  │ 🎧 MacBook Pro         [⚪ Отключён]   [⚙️] [🗑]  │   │
│  └─────────────────────────────────────────────────┘   │
│                                                          │
│  ⚙️ Настройки:                                           │
│  • A2DP Sink: [🟢 Включён] (куб как Bluetooth-колонка) │
│  • Аудио-вывод при подключении: [USB Audio 5.1 ▾]      │
│  • Автоподключение известных: [🟢 Включено]            │
└─────────────────────────────────────────────────────────┘
```

### 12.2. API управления Bluetooth

```python
import subprocess
import re

class BluetoothManager:
    async def get_status(self) -> dict:
        """Получить статус Bluetooth."""
        result = subprocess.run(['bluetoothctl', 'show'], capture_output=True, text=True)
        # Парсинг вывода
        powered = 'Powered: yes' in result.stdout
        discoverable = 'Discoverable: yes' in result.stdout
        name_match = re.search(r'Name: (.+)', result.stdout)
        name = name_match.group(1) if name_match else 'Unknown'
        
        return {
            'enabled': powered,
            'discoverable': discoverable,
            'name': name
        }
    
    async def set_discoverable(self, enabled: bool):
        subprocess.run(['bluetoothctl', 'discoverable', 'yes' if enabled else 'no'])
    
    async def scan(self, duration_sec: int = 10) -> list:
        """Сканирование устройств."""
        subprocess.run(['bluetoothctl', 'scan', 'on'])
        await asyncio.sleep(duration_sec)
        subprocess.run(['bluetoothctl', 'scan', 'off'])
        
        result = subprocess.run(['bluetoothctl', 'devices'], capture_output=True, text=True)
        devices = []
        for line in result.stdout.strip().split('\n'):
            if line:
                match = re.match(r'Device ([\w:]+) (.+)', line)
                if match:
                    devices.append({'mac': match.group(1), 'name': match.group(2)})
        return devices
    
    async def pair(self, mac: str) -> dict:
        """Сопряжение с устройством."""
        subprocess.run(['bluetoothctl', 'pair', mac])
        subprocess.run(['bluetoothctl', 'trust', mac])
        result = subprocess.run(['bluetoothctl', 'connect', mac], capture_output=True, text=True)
        return {'status': 'ok' if 'successful' in result.stdout else 'error'}
    
    async def disconnect(self, mac: str):
        subprocess.run(['bluetoothctl', 'disconnect', mac])
    
    async def remove(self, mac: str):
        subprocess.run(['bluetoothctl', 'remove', mac])
```

---

## 13. Модуль IoT

### 13.1. Обзор устройств

```
┌─────────────────────────────────────────────────────────┐
│  🔌 Умный дом                                            │
│  ─────────────────────────────────────────────────────  │
│  [Все] [Комната ▾] [Кухня ▾] [Спальня ▾]                │
│                                                          │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │
│  │ 💡 Свет  │ │ 🌡 Датчик│ │ 🔌 Розет.│ │ 🚪 Дверь │  │
│  │ Комната  │ │ Комната  │ │ Кухня    │ │ Входная  │  │
│  │          │ │          │ │          │ │          │  │
│  │ [🟢 ON]  │ │ 23.4°C   │ │ [🔴 OFF] │ │ [🟢 Закр]│  │
│  │ ▬▬▬▬▬ 80%│ │ 41%      │ │          │ │          │  │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘  │
│                                                          │
│  🎬 Сцены:                                               │
│  [🌅 Утро] [🎬 Кино] [💼 Работа] [🌙 Сон] [🏃 Ушёл]    │
│                                                          │
│  🤖 Активные автоматизации: 7                            │
│  [📋 Список]                                             │
└─────────────────────────────────────────────────────────┘
```

### 13.2. Автогенерация контролов

```python
def render_capability_control(capability: dict, device_id: int, current_value):
    """Генерация HTML-контрола по типу capability."""
    cap_type = capability['type']
    writable = capability.get('writable', False)
    
    if cap_type == 'bool' and writable:
        return f'''
        <label class="relative inline-flex items-center cursor-pointer">
          <input type="checkbox" 
                 hx-post="/proxy/iot/api/devices/{device_id}/state"
                 hx-vals='{{"values": {{"power": "${{event.target.checked}}"}}}}'
                 {"checked" if current_value else ""}
                 class="sr-only peer">
          <div class="w-11 h-6 bg-gray-700 peer-checked:bg-blue-600 rounded-full"></div>
        </label>
        '''
    
    elif cap_type == 'int' and writable:
        min_val = capability.get('min', 0)
        max_val = capability.get('max', 100)
        return f'''
        <input type="range" 
               min="{min_val}" max="{max_val}" 
               value="{current_value or 0}"
               hx-post="/proxy/iot/api/devices/{device_id}/state"
               hx-trigger="change"
               class="w-full">
        '''
    
    elif cap_type == 'rgb' and writable:
        return f'''
        <input type="color" 
               value="{current_value or '#ffffff'}"
               hx-post="/proxy/iot/api/devices/{device_id}/state"
               class="w-10 h-10 rounded cursor-pointer">
        '''
    
    elif cap_type == 'float' and not writable:
        # Read-only с sparkline
        return f'''
        <div class="text-2xl font-bold text-white">{current_value}</div>
        <div hx-get="/proxy/iot/api/devices/{device_id}/telemetry/sparkline"
             hx-trigger="load, every 30s"
             class="h-8 mt-1"></div>
        '''
    
    elif cap_type == 'enum' and writable:
        options = capability.get('values', [])
        options_html = ''.join(
            f'<option value="{v}" {"selected" if v == current_value else ""}>{v}</option>'
            for v in options
        )
        return f'''
        <select hx-post="/proxy/iot/api/devices/{device_id}/state"
                class="bg-gray-800 text-white px-2 py-1 rounded">
          {options_html}
        </select>
        '''
```

---

## 14. Глобальный плеер

### 14.1. Компонент

```html
<!-- templates/components/global_player.html -->
<div x-data="musicPlayer()" 
     x-init="init()"
     class="fixed bottom-0 left-0 right-0 bg-gray-900 border-t border-gray-700 z-50">
  
  <div class="container mx-auto px-4 py-2 flex items-center gap-4">
    
    <!-- Обложка -->
    <div class="w-12 h-12 bg-gray-800 rounded flex-shrink-0 overflow-hidden">
      <img x-show="currentTrack?.cover_url" 
           :src="currentTrack?.cover_url" 
           class="w-full h-full object-cover">
      <div x-show="!currentTrack" class="w-full h-full flex items-center justify-center text-gray-600">
        🎵
      </div>
    </div>
    
    <!-- Информация о треке -->
    <div class="flex-1 min-w-0">
      <div class="text-white text-sm truncate" 
           x-text="currentTrack?.title || 'Нет воспроизведения'"></div>
      <div class="text-gray-400 text-xs truncate" 
           x-text="currentTrack?.artist || '—'"></div>
    </div>
    
    <!-- Контроли -->
    <div class="flex items-center gap-2">
      <button @click="prev()" :disabled="!currentTrack" class="p-2 text-gray-400 hover:text-white">
        ⏮
      </button>
      <button @click="togglePlay()" :disabled="!currentTrack"
              class="p-2 w-10 h-10 bg-blue-600 hover:bg-blue-700 rounded-full">
        <span x-text="isPlaying ? '⏸' : '▶'"></span>
      </button>
      <button @click="next()" :disabled="!currentTrack" class="p-2 text-gray-400 hover:text-white">
        ⏭
      </button>
    </div>
    
    <!-- Прогресс -->
    <div class="flex-1 flex items-center gap-2">
      <span class="text-xs text-gray-400 w-10" x-text="formatTime(position)"></span>
      <input type="range" min="0" :max="duration" x-model="position"
             @change="seek(position)"
             class="flex-1">
      <span class="text-xs text-gray-400 w-10" x-text="formatTime(duration)"></span>
    </div>
    
    <!-- Выбор вывода -->
    <div class="flex items-center gap-1">
      <button @click="setTarget('client')"
              :class="target === 'client' ? 'bg-blue-600' : 'bg-gray-700'"
              class="px-2 py-1 text-xs rounded" title="На этом устройстве">
        📱
      </button>
      <button @click="setTarget('cube')"
              :class="target === 'cube' ? 'bg-blue-600' : 'bg-gray-700'"
              class="px-2 py-1 text-xs rounded" title="На колонках куба">
        🔊
      </button>
    </div>
    
    <!-- Громкость -->
    <div class="flex items-center gap-2">
      <span class="text-gray-400">🔊</span>
      <input type="range" min="0" max="100" x-model="volume"
             @change="setVolume(volume)"
             class="w-20">
    </div>
  </div>
  
  <!-- HTML5 audio для клиентского стриминга -->
  <audio x-ref="audioElement" 
         @timeupdate="position = $event.target.currentTime"
         @ended="next()"
         @loadedmetadata="duration = $event.target.duration"></audio>
</div>

<script>
Alpine.data('musicPlayer', () => ({
  currentTrack: null,
  isPlaying: false,
  position: 0,
  duration: 0,
  volume: 80,
  target: 'client',  // 'client' | 'cube'
  queue: [],
  queuePosition: 0,
  ws: null,
  
  async init() {
    // Получение текущего состояния
    const state = await fetch('/proxy/music/api/music/player/state').then(r => r.json());
    this.currentTrack = state.current_track;
    this.isPlaying = state.is_playing;
    this.position = state.position_seconds;
    this.volume = state.volume;
    this.target = state.target;
    this.queue = state.queue;
    
    // WebSocket для real-time обновлений
    this.connectWebSocket();
  },
  
  connectWebSocket() {
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    this.ws = new WebSocket(`${protocol}//${location.host}/proxy/music/ws/player`);
    
    this.ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data.type === 'state_changed') {
        this.currentTrack = data.track;
        this.isPlaying = data.is_playing;
        
        if (this.target === 'client' && data.stream_url) {
          this.$refs.audioElement.src = data.stream_url;
          if (data.is_playing) this.$refs.audioElement.play();
        }
      } else if (data.type === 'position_update') {
        this.position = data.position;
      }
    };
    
    this.ws.onclose = () => {
      // Переподключение через 5 секунд
      setTimeout(() => this.connectWebSocket(), 5000);
    };
  },
  
  async togglePlay() {
    if (this.isPlaying) {
      await fetch('/proxy/music/api/music/pause', { method: 'POST' });
    } else {
      await fetch('/proxy/music/api/music/resume', { method: 'POST' });
    }
  },
  
  async prev() {
    await fetch('/proxy/music/api/music/prev', { method: 'POST' });
  },
  
  async next() {
    await fetch('/proxy/music/api/music/next', { method: 'POST' });
  },
  
  async seek(position) {
    await fetch('/proxy/music/api/music/seek', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ position_seconds: position })
    });
  },
  
  async setVolume(level) {
    await fetch('/proxy/music/api/music/volume', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ level })
    });
  },
  
  async setTarget(target) {
    this.target = target;
    
    if (target === 'cube') {
      // Переключение на локальный вывод куба
      await fetch('/proxy/music/api/music/play', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          track_id: this.currentTrack?.id,
          target: 'cube'
        })
      });
      this.$refs.audioElement.pause();
    } else {
      // Переключение на клиентский стриминг
      const response = await fetch('/proxy/music/api/music/play', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          track_id: this.currentTrack?.id,
          target: 'client'
        })
      });
      const data = await response.json();
      if (data.url) {
        this.$refs.audioElement.src = data.url;
        if (this.isPlaying) this.$refs.audioElement.play();
      }
    }
  },
  
  formatTime(seconds) {
    if (!seconds) return '0:00';
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${String(s).padStart(2, '0')}`;
  }
}));
</script>
```

---

## 15. WebSocket-хаб

### 15.1. Архитектура

```python
from fastapi import WebSocket
from typing import Set
import asyncio
import json

class WebSocketHub:
    """Единый WebSocket-хаб для всех real-time событий."""
    
    def __init__(self):
        self.connections: Set[WebSocket] = set()
        self.subscriptions: dict[str, Set[WebSocket]] = {
            'player': set(),      # События плеера
            'services': set(),    # Изменения статуса сервисов
            'iot': set(),         # События IoT
            'calendar': set(),    # Напоминания календаря
            'led': set(),         # События подсветки
            'system': set(),      # Системные события
        }
    
    async def connect(self, websocket: WebSocket, channel: str = None):
        await websocket.accept()
        self.connections.add(websocket)
        if channel and channel in self.subscriptions:
            self.subscriptions[channel].add(websocket)
    
    def disconnect(self, websocket: WebSocket):
        self.connections.discard(websocket)
        for subs in self.subscriptions.values():
            subs.discard(websocket)
    
    async def broadcast(self, channel: str, message: dict):
        """Отправить сообщение всем подписчикам канала."""
        if channel not in self.subscriptions:
            return
        
        data = json.dumps(message)
        disconnected = set()
        
        for ws in self.subscriptions[channel]:
            try:
                await ws.send_text(data)
            except Exception:
                disconnected.add(ws)
        
        # Удаление отключённых
        for ws in disconnected:
            self.disconnect(ws)
    
    async def broadcast_all(self, message: dict):
        """Отправить всем подключённым клиентам."""
        data = json.dumps(message)
        for ws in list(self.connections):
            try:
                await ws.send_text(data)
            except Exception:
                self.disconnect(ws)

hub = WebSocketHub()

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, channel: str = None):
    await hub.connect(websocket, channel)
    try:
        while True:
            # Получение команд от клиента (опционально)
            data = await websocket.receive_text()
            # Обработка команд...
    except Exception:
        hub.disconnect(websocket)
```

### 15.2. Интеграция с сервисами

Каждый сервис отправляет события в хаб через HTTP-вызов:

```python
# В любом сервисе:
async def notify_dashboard(channel: str, event: dict):
    async with httpx.AsyncClient() as client:
        await client.post(
            "http://dashboard:80/api/internal/websocket/broadcast",
            json={"channel": channel, "message": event}
        )
```

---

## 16. Модель данных

### Схема SQLite (`dashboard.db`)

```sql
-- Пользовательские настройки
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Избранные пресеты (для быстрого доступа)
CREATE TABLE favorites (
    id INTEGER PRIMARY KEY,
    type TEXT NOT NULL,           -- 'preset' | 'scene' | 'playlist'
    ref_id INTEGER NOT NULL,      -- ID в соответствующем сервисе
    name TEXT NOT NULL,
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- История действий (для быстрого повтора)
CREATE TABLE action_history (
    id INTEGER PRIMARY KEY,
    action_type TEXT NOT NULL,    -- 'service_restart' | 'scene_activate' | ...
    target TEXT NOT NULL,
    payload_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Закладки (быстрые ссылки)
CREATE TABLE bookmarks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    icon TEXT,
    sort_order INTEGER DEFAULT 0
);

-- Индексы
CREATE INDEX idx_history_created ON action_history(created_at);
CREATE INDEX idx_favorites_type ON favorites(type);
```

---

## 17. API модуля

### 17.1. Системная информация

```python
@router.get("/api/system/status")
async def system_status():
    """Мониторинг системы."""
    import psutil
    import shutil
    
    cpu_percent = psutil.cpu_percent(interval=0.1)
    memory = psutil.virtual_memory()
    disk = shutil.disk_usage('/mnt/ssd')
    
    # Температура CPU (через sysfs)
    try:
        with open('/sys/class/thermal/thermal_zone0/temp') as f:
            temp = int(f.read().strip()) / 1000
    except Exception:
        temp = None
    
    return {
        'cpu_percent': cpu_percent,
        'memory_total_gb': memory.total / 1024**3,
        'memory_used_gb': memory.used / 1024**3,
        'memory_percent': memory.percent,
        'disk_total_gb': disk.total / 1024**3,
        'disk_used_gb': disk.used / 1024**3,
        'disk_percent': disk.percent * 100 / disk.total,
        'cpu_temp_c': temp,
        'uptime_sec': int(time.time() - psutil.boot_time())
    }
```

### 17.2. Прокси к сервисам

```python
@router.api_route("/proxy/{service}/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def proxy_to_service(service: str, path: str, request: Request):
    """Проксирование запросов к сервисам."""
    cfg = orchestrator.config['services'].get(service)
    if not cfg:
        raise HTTPException(404, "Service not found")
    
    target_url = f"http://localhost:{cfg['port']}/{path}"
    
    # WebSocket проксирование
    if request.headers.get('upgrade', '').lower() == 'websocket':
        return await proxy_websocket(request, target_url)
    
    # HTTP проксирование
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.request(
            method=request.method,
            url=target_url,
            headers={k: v for k, v in request.headers.items() 
                     if k.lower() not in ('host', 'connection')},
            content=await request.body()
        )
    
    return Response(
        content=response.content,
        status_code=response.status_code,
        headers=dict(response.headers)
    )
```

### 17.3. Внутренний API для сервисов

```python
@router.post("/api/internal/websocket/broadcast")
async def internal_broadcast(payload: dict):
    """Приём событий от сервисов для broadcast через WebSocket."""
    channel = payload.get('channel')
    message = payload.get('message')
    await hub.broadcast(channel, message)
    return {'status': 'ok'}
```

---

## 18. Аутентификация и безопасность

### 18.1. Модель угроз

Система работает в локальной доверенной сети, но:
- Нужна защита от случайного доступа других устройств в сети
- Нужна защита от CSRF при управлении критическими сервисами
- Нужна защита от XSS в чате AI

### 18.2. Реализация

**Простая HTTP-авторизация (для MVP):**
```python
from fastapi.security import HTTPBasic, HTTPBasicCredentials
import secrets

security = HTTPBasic()

ADMIN_USERNAME = os.getenv('DASHBOARD_USERNAME', 'admin')
ADMIN_PASSWORD_HASH = os.getenv('DASHBOARD_PASSWORD_HASH')  # bcrypt hash

async def verify_admin(credentials: HTTPBasicCredentials = Depends(security)):
    correct_username = secrets.compare_digest(credentials.username, ADMIN_USERNAME)
    correct_password = bcrypt.checkpw(
        credentials.password.encode(), 
        ADMIN_PASSWORD_HASH.encode()
    )
    if not (correct_username and correct_password):
        raise HTTPException(401, "Invalid credentials")
    return credentials.username
```

**CSRF-защита:**
- Все POST/PUT/DELETE запросы требуют CSRF-токен
- Токен генерируется при загрузке страницы и передаётся в meta-теге
- HTMX автоматически добавляет токен через заголовок

**XSS-защита:**
- Jinja2 по умолчанию экранирует все переменные
- AI-ответы очищаются от HTML перед отображением
- Markdown рендерится через безопасный парсер (markdown-it с отключённым HTML)

### 18.3. Переменные окружения

```bash
DASHBOARD_USERNAME=admin
DASHBOARD_PASSWORD_HASH=$2b$12$...  # bcrypt hash
DASHBOARD_SECRET_KEY=...            # Для подписи CSRF-токенов
```

---

## 19. Требования к ресурсам

### RAM (пиковое потребление)
| Компонент | RAM |
|-----------|-----|
| FastAPI + обработчики | ~100 МБ |
| Jinja2 шаблонизатор | ~10 МБ |
| WebSocket-хаб (10 клиентов) | ~5 МБ |
| Docker SDK клиент | ~20 МБ |
| HTTPX прокси-пул | ~15 МБ |
| SQLite (кэш) | ~10 МБ |
| **ИТОГО** | **~160 МБ** |

### CPU
- Idle: ~1%
- Рендеринг страницы: ~3% кратковременно
- Проксирование запросов: ~1% на запрос
- WebSocket broadcast: ~0.5%
- Мониторинг системы: ~1% (каждые 5 сек)

### Диск
- База данных: ~1 МБ
- Статические файлы (CSS, JS, шрифты): ~5 МБ
- Шаблоны: ~500 КБ
- Логи: ~2 МБ/день

### Сеть
- WebSocket: ~1 Кбит/с на клиент
- Проксирование: зависит от нагрузки сервисов
- HTMX-запросы: ~5-20 КБ на запрос

---

## 20. Конфигурация

### `config.yaml`
```yaml
service:
  name: "dashboard"
  port: 80
  log_level: "INFO"
  host: "0.0.0.0"

security:
  auth_enabled: true
  username: "${DASHBOARD_USERNAME}"
  password_hash: "${DASHBOARD_PASSWORD_HASH}"
  secret_key: "${DASHBOARD_SECRET_KEY}"
  csrf_enabled: true
  session_ttl_hours: 24

services_config: "/app/services.yaml"

system_monitor:
  enabled: true
  poll_interval_sec: 5
  temperature_path: "/sys/class/thermal/thermal_zone0/temp"

websocket:
  ping_interval_sec: 30
  ping_timeout_sec: 10
  max_connections: 20

proxy:
  timeout_sec: 30
  max_connections_per_service: 50

database:
  path: "/mnt/ssd/db/dashboard.db"
  wal_mode: true

ui:
  theme: "dark"
  default_page: "overview"
  sidebar_collapsed: false
  player_mini_mode: false
```

---

## 21. Логирование и отладка

### Структура логов
```
[2026-11-13 14:32:01] [INFO] [startup] Dashboard started on :80
[2026-11-13 14:32:01] [INFO] [services] Loaded 7 services from config
[2026-11-13 14:32:02] [INFO] [websocket] Client connected, total=1
[2026-11-13 14:32:05] [INFO] [proxy] GET /proxy/music/api/music/library/stats → 200 (43ms)
[2026-11-13 14:32:10] [INFO] [service] Restart requested: ai-core
[2026-11-13 14:32:12] [INFO] [service] ai-core restarted successfully
[2026-11-13 14:32:15] [INFO] [websocket] Broadcast to 'services' channel: 1 clients
[2026-11-13 14:32:20] [WARN] [proxy] GET /proxy/iot/api/devices → timeout after 30s
```

### Отладочные endpoints
- `GET /api/debug/services-raw` — сырой YAML-конфиг сервисов
- `GET /api/debug/websocket/clients` — список подключённых WS-клиентов
- `GET /api/debug/proxy/stats` — статистика прокси-запросов
- `POST /api/debug/reload-config` — перечитать services.yaml без рестарта

---

## 22. Критерии приёмки

### Функциональные
- [ ] Все 7 сервисов отображаются с корректным статусом
- [ ] Управление сервисами (старт/стоп/рестарт) работает для всех типов (docker / docker-compose)
- [ ] Автозапуск переключается и применяется после рестарта
- [ ] Пути к директориям сервисов копируются в буфер обмена
- [ ] AI-чат стримит ответы через SSE без задержек
- [ ] Голосовой ввод работает через Web Audio API
- [ ] Глобальный плеер сохраняет состояние при навигации
- [ ] Переключение вывода (куб/клиент) работает мгновенно
- [ ] Календарь отображает события и поддерживает NLP-создание
- [ ] LED-модуль управляет эффектами и показывает превью
- [ ] Часы, секундомер, таймер работают в браузере
- [ ] Будильники создаются и срабатывают
- [ ] Bluetooth-модуль показывает устройства и позволяет сопрягать
- [ ] IoT-модуль отображает устройства с автогенерацией контролов
- [ ] WebSocket-хаб доставляет события в реальном времени
- [ ] Системные метрики обновляются каждые 5 секунд

### Нефункциональные
- [ ] Пиковое потребление RAM < 200 МБ
- [ ] CPU в idle < 2%
- [ ] Docker-образ < 300 МБ
- [ ] Время холодного старта < 5 секунд
- [ ] Время рендеринга страницы < 200 мс
- [ ] HTMX-обновления < 100 мс
- [ ] Responsive design работает на мобильных (320px+)
- [ ] Тёмная тема консистентна с photosite

### Пользовательские
- [ ] Все действия выполняются без перезагрузки страниц
- [ ] Глобальный плеер не прерывается при навигации
- [ ] Копирование путей в буфер работает в один клик
- [ ] Логи сервисов читаемы и удобно просматриваются
- [ ] Мобильная версия удобна для управления с телефона
- [ ] Интерфейс интуитивный, не требует обучения

---

## 23. План реализации

### Этап 1: Базовый каркас (3 дня)
1. FastAPI + Jinja2 настройка
2. `base.html` с layout (sidebar, top bar, footer)
3. Tailwind CSS сборка (тёмная тема)
4. HTMX + Alpine.js подключение
5. Навигация между страницами через HTMX

### Этап 2: Модуль сервисов (4 дня)
1. `services.yaml` парсер
2. Service Orchestrator (Docker SDK + subprocess)
3. API управления сервисами
4. HTMX-карточка сервиса
5. Тесты на всех 7 сервисах

### Этап 3: Системный мониторинг (1 день)
1. API `/api/system/status` (psutil)
2. Виджет метрик в top bar
3. HTMX polling каждые 5 сек

### Этап 4: Модуль AI-чата (3 дня)
1. UI чата (Alpine.js)
2. SSE-стриминг ответов
3. Проксирование к ai-core
4. Голосовой ввод (Web Audio API)
5. Страница настроек AI

### Этап 5: Глобальный плеер (3 дня)
1. Alpine.js компонент плеера
2. WebSocket интеграция с music-core
3. Переключение вывода (куб/клиент)
4. Sticky footer
5. Тесты на разных браузерах

### Этап 6: Модуль музыки (2 дня)
1. Страница библиотеки (таблица + фильтры)
2. Страница рекомендаций
3. Проксирование к music-core
4. Интеграция с плеером

### Этап 7: Модуль календаря (3 дня)
1. Визуальный календарь (month/week/day view)
2. NLP-создание событий
3. Список событий на день
4. Проксирование к calendar-core

### Этап 8: Модуль подсветки (2 дня)
1. Страница управления эффектами
2. Превью матрицы 8×8
3. Color picker + слайдеры
4. Пресеты
5. Проксирование к led-core

### Этап 9: Модуль часов (2 дня)
1. Текущее время + NTP синхронизация
2. Секундомер (Alpine.js)
3. Таймер (Alpine.js + серверный будильник)
4. Будильники (CRUD + интеграция)

### Этап 10: Модуль Bluetooth (2 дня)
1. Bluetooth Manager (bluetoothctl wrapper)
2. UI управления (сканирование, сопряжение)
3. Настройки A2DP Sink
4. Интеграция с аудио-системой

### Этап 11: Модуль IoT (2 дня)
1. Обзор устройств (плитки)
2. Автогенерация контролов по capabilities
3. Сцены (список + активация)
4. Проксирование к iot-core

### Этап 12: WebSocket-хаб (2 дня)
1. Hub реализация
2. Каналы (player, services, iot, calendar, led, system)
3. Интеграция с сервисами (HTTP-нотификации)
4. Реализация real-time обновлений во всех модулях

### Этап 13: Аутентификация и безопасность (1 день)
1. HTTP Basic auth
2. CSRF-защита
3. XSS-защита (markdown-it)
4. Переменные окружения

### Этап 14: Прокси-слой (2 дня)
1. HTTP-проксирование к сервисам
2. WebSocket-проксирование
3. Обработка ошибок и таймаутов
4. Тесты на всех сервисах

### Этап 15: Полировка и оптимизация (3 дня)
1. Responsive design (мобильные)
2. Профилирование RAM/CPU
3. Логирование и debug-endpoints
4. Документация
5. End-to-end тесты

**Итого:** ~33 рабочих дня

---

## 📚 Связанные документы

- `SPEC_AI.md` — интеграция AI-чата
- `SPEC_MUSIC.md` — интеграция плеера и библиотеки
- `SPEC_CALENDAR.md` — интеграция календаря
- `SPEC_IOT.md` — интеграция IoT-контроллера
- `SPEC_LED.md` — интеграция управления подсветкой
- `SPEC_AUDIO.md` — интеграция аудио-системы и Bluetooth
- `ARCHITECTURE.md` — общая архитектура системы
- `INSTALL.md` — развёртывание Dashboard

