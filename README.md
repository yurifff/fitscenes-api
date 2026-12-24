# FitScenes API

Бэкенд FitScenes: REST API, которое отдаёт мобильным клиентам (iOS / Android)
каталог 3D-сцен упражнений — метаданные, параметры камеры и HTTPS-ссылки
на файлы моделей в CDN вместе с SHA-256 хешами.

Клиенты забирают каталог целиком при запуске, кэшируют локально и работают
с ним офлайн; файлы моделей скачивают по требованию напрямую из CDN.

## Архитектура

```
┌────────────────────┐
│  Мобильные клиенты │  iOS / Android
└─────────┬──────────┘
          │ HTTPS, JSON
          ▼
┌───────────────────────────────────────────────┐
│  VPS (Yandex Cloud)                           │
│                                               │
│  Nginx :443  (sport.extract.moscow)           │
│    └─► 127.0.0.1:8001                         │
│          └─► Docker: api (FastAPI :8000)      │
│                └─► Docker: db (PostgreSQL 16) │
└───────────────────────────────────────────────┘
          │
          │ fileUrl из ответа API
          ▼
┌───────────────────────────────────────────────┐
│  Yandex Object Storage: бакет fitscenes-models │
│    └─► Yandex Cloud CDN: sport-cdn.extract.moscow │
└───────────────────────────────────────────────┘
```

- **API:** `https://sport.extract.moscow/api/v1`
- **CDN:** `https://sport-cdn.extract.moscow`
- **Swagger UI:** `https://sport.extract.moscow/docs` (read-only API, секретов нет)
- **БД:** PostgreSQL 16 в Docker, named volume `pgdata`
- **Модели:** бакет `fitscenes-models`, публичное чтение объектов

## Стек

| Компонент | Технология |
|---|---|
| Язык | Python 3.12 |
| Фреймворк | FastAPI, Pydantic v2 |
| ORM / драйвер | SQLAlchemy 2.0 (async), asyncpg |
| Миграции | Alembic (async-шаблон) |
| БД | PostgreSQL 16 |
| Контейнеризация | Docker, Docker Compose v2 |
| Веб-сервер | Nginx 1.18 (на хосте), Let's Encrypt (certbot) |
| Хранилище моделей | Yandex Object Storage (S3 API) |
| CDN | Yandex Cloud CDN |
| CI/CD | GitHub Actions |
| DNS | Yandex Cloud DNS, зона `extract.moscow` |

## API

Базовый URL: `https://sport.extract.moscow/api/v1`

### `GET /scenes?platform=ios|android`

Возвращает все активные сцены одним ответом.

**Параметры:**

| Параметр | Тип | Описание |
|---|---|---|
| `platform` | query, обязательный | `ios` → файлы `.usdz`; `android` → файлы `.glb` |

**Ответ `200 OK`** (фрагмент):

```json
{
  "catalogVersion": "2026-12-22T12:45:00.000000+00:00",
  "platform": "ios",
  "items": [
    {
      "id": 2,
      "code": "push_up",
      "title": {"ru": "Отжимания от пола", "en": "Push-Up"},
      "description": {
        "ru": "Упражнение для грудных мышц, трицепсов и плеч.",
        "en": "An exercise for chest, triceps, and shoulders."
      },
      "animationSpeed": 0.8,
      "radiusOrbitMul": 2.0,
      "azimuth": 0.0,
      "elevation": 0.262,
      "scaledCenterMulX": 0.0,
      "scaledCenterMulY": 0.0,
      "scaledCenterMulZ": 0.0,
      "fileUrl": "https://sport-cdn.extract.moscow/models/push_up/v2/ios.usdz",
      "fileHash": "0f45d53a581958c1d2a415488d1f92f0d9d69e0c0e326d902aba1e426735b847",
      "sizeBytes": 5579453,
      "version": 2
    }
  ]
}
```

**Заголовки ответа:**

- `ETag` — хеш версии каталога для платформы. Передайте его в `If-None-Match`
  при следующем запросе → `304 Not Modified` без тела, если каталог не менялся.
- `Cache-Control: public, max-age=60`

**Коды ответа:**

| Код | Когда | Тело |
|---|---|---|
| `200` | Успех | `SceneCatalog` JSON |
| `304` | `If-None-Match` совпал с текущим `ETag` | тела нет |
| `400` | Нет `platform` или невалидное значение | `{"code":"bad_request","message":"..."}` |
| `500` | Внутренняя ошибка | `{"code":"internal_error","message":"Something went wrong"}` |

### `GET /health`

Служебный эндпоинт вне `/api/v1`: `{"status":"ok"}`.

### Версионирование

Версия API — в пути (`/api/v1`). Внутри одной версии контракт не ломается:
новые поля/эндпоинты/опциональные параметры добавлять можно;
удалять и переименовывать поля, менять их тип и смысл — нельзя.
Breaking changes — только через `/api/v2` (отдельный роутер и схемы).

## Схема данных

### `scenes`

| Колонка | Тип | Примечание |
|---|---|---|
| `id` | BIGSERIAL PK | |
| `code` | VARCHAR(100) UNIQUE | часть URL модели (`squat_barbell`) |
| `title_ru`, `title_en`, `description_ru`, `description_en` | TEXT | локализация |
| `animation_speed`, `radius_orbit_mul`, `azimuth`, `elevation`, `scaled_center_mul_x/y/z` | DOUBLE PRECISION | параметры анимации и камеры |
| `storage_key_ios`, `storage_key_android` | TEXT | относительный ключ в бакете, напр. `models/push_up/v2/ios.usdz` |
| `file_hash_ios`, `file_hash_android` | VARCHAR(64) | SHA-256 hex (lowercase) |
| `size_bytes_ios`, `size_bytes_android` | BIGINT | размер файла |
| `version` | INT | версия модели, входит в URL (`/v2/`) → cache busting в CDN |
| `is_active` | BOOLEAN | мягкое удаление; в каталог попадают только `is_active = true` |
| `created_at`, `updated_at` | TIMESTAMPTZ | |

CHECK-ограничения на уровне БД: формат хешей (`^[a-f0-9]{64}$`),
неотрицательные размеры, `version >= 1`.

### `catalog_meta`

Таблица-одиночка: всегда одна строка `id = 1` (`CHECK (id = 1)`),
поле `version` — ISO-8601 UTC с микросекундами.
Меняется при любом изменении каталога (сцена, её файлы, `is_active`).
Используется для `catalogVersion` в ответе и расчёта `ETag`:

```
ETag = sha256(f"{catalog_version}:{platform}")
```

### Важно про `fileUrl`

В БД хранится только **относительный** `storage_key`. Полный URL собирается
в момент ответа: `CDN_BASE_URL.rstrip("/") + "/" + storage_key`.
Смена CDN-домена — правка одной переменной окружения, без миграций.

## Структура репозитория

```
app/
  main.py                 # FastAPI, exception handlers, /health, include v1 router
  core/
    config.py             # Pydantic Settings (.env)
    database.py           # async engine, SessionLocal, Base, get_session
  models/
    catalog_meta.py       # CatalogMeta
    scene.py              # Scene
  schemas/
    scene.py              # Pydantic-схемы (camelCase через alias_generator)
  api/v1/
    router.py
    scenes.py             # GET /scenes
alembic/
  env.py
  versions/
.github/workflows/
  deploy.yml              # CI/CD
Dockerfile
docker-compose.yml
requirements.txt
.env.example              # шаблон, в Git; реальный .env — только на сервере
```

## Конфигурация (env)

`.env.example` (в Git):

```
POSTGRES_USER=fitscenes
POSTGRES_PASSWORD=change_me
POSTGRES_DB=fitscenes
DATABASE_URL=postgresql+asyncpg://fitscenes:change_me@localhost:5432/fitscenes
CDN_BASE_URL=https://cdn.example.invalid
```

`.env` на сервере — реальные значения, в Git не коммитится (`.gitignore`),
в образ не попадает (`.dockerignore`). Сейчас на сервере:
`CDN_BASE_URL=https://sport-cdn.extract.moscow`.

В контейнере `api` `DATABASE_URL` переопределяется compose на хост `db`
(имя сервиса во внутренней сети Docker) — см. `docker-compose.yml`.

## Локальный запуск

```bash
cp .env.example .env       # заполнить значения
docker compose up -d db
docker compose up -d --build api
curl -i http://127.0.0.1:8001/health
curl -s "http://127.0.0.1:8001/api/v1/scenes?platform=ios" | python3 -m json.tool
```

## База данных и миграции

Миграции применяются автоматически при старте контейнера `api`
(`CMD`: `alembic upgrade head && uvicorn ...`).

Ручные команды (из `~/fitscenes-api`):

```bash
# новая миграция по изменениям моделей
docker compose run --rm \
  --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD":/app \
  api alembic revision --autogenerate -m "описание"

# применить
docker compose run --rm \
  --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD":/app \
  api alembic upgrade head
```

Перед применением **просматривайте** сгенерированный файл в `alembic/versions/`:
autogenerate иногда добавляет лишнее.

`psql` через контейнер (с `-P pager=off`, чтобы не попадать в `less`):

```bash
docker compose exec db psql -U fitscenes -d fitscenes -P pager=off -c "\dt"
```

## Публикация моделей (текущий ручной процесс)

1. Посчитать SHA-256 и размер:

   ```bash
   sha256sum ios.usdz android.glb
   stat -c '%n %s' ios.usdz android.glb
   ```

2. Загрузить файлы в бакет `fitscenes-models` в консоли Object Storage:
   - `models/{code}/v{version}/ios.usdz`
   - `models/{code}/v{version}/android.glb`

3. Обновить запись в `scenes` (ключи, хеши, размеры, при необходимости `version`):

   ```bash
   docker compose exec -T db psql -U fitscenes -d fitscenes -v ON_ERROR_STOP=1 <<'SQL'
   UPDATE scenes
   SET storage_key_ios   = 'models/.../vN/ios.usdz',
       file_hash_ios     = '<sha256>',
       size_bytes_ios    = <size>,
       storage_key_android = 'models/.../vN/android.glb',
       file_hash_android = '<sha256>',
       size_bytes_android= <size>
   WHERE code = '<code>';

   UPDATE catalog_meta
   SET version = '<UTC ISO-8601, строго новее предыдущего>'
   WHERE id = 1;
   SQL
   ```

4. Проверить: `curl -s "https://sport.extract.moscow/api/v1/scenes?platform=ios"`,
   скачать `fileUrl` и сверить `sha256sum` с `fileHash`.

> Планируется скрипт `scripts/publish_scene.py` (boto3 + статические ключи
> сервисного аккаунта), который автоматизирует шаги 1–3 и выставляет
> корректный `Content-Type` (`model/vnd.usdz+zip`, `model/gltf-binary`).

## Деплой

- Сервер: VPS в Yandex Cloud, проект в `~/fitscenes-api`.
- Nginx: `/etc/nginx/sites-available/sport.extract.moscow` (симлинк в `sites-enabled`):
  `443 ssl` → `proxy_pass http://127.0.0.1:8001`; `80` → 301 на HTTPS (certbot).
  Сертификат: `/etc/letsencrypt/live/sport.extract.moscow/`, автопродление certbot.
  Старый проект на этом же сервере использует порты 8080/8088/8008 — не пересекается.
- Контейнеры: `db` (порт только `127.0.0.1:5432`) и `api` (порт только `127.0.0.1:8001`).
- Обновление после правок кода:

  ```bash
  cd ~/fitscenes-api
  docker compose up -d --build api
  docker compose logs --tail=30 api
  ```

  `--build` обязателен: код копируется в образ (`COPY . .`), volume с кодом не монтируется.

## CI/CD

Workflow: `.github/workflows/deploy.yml`.

- **Триггеры:** push в `main`; `workflow_dispatch` (ручной запуск из вкладки Actions).
- **Джоба `check`:** сборка Docker-образа и smoke-check `import app.main`
  (ловит синтаксис и ошибки импорта; полноценных тестов пока нет).
- **Джоба `deploy`:** `appleboy/ssh-action@v1` заходит по SSH и выполняет на сервере:

  ```bash
  cd ~/fitscenes-api
  git pull --ff-only
  docker compose up -d --build api
  docker compose ps
  ```

- **Секреты GitHub** (Settings → Secrets and variables → Actions):
  - `SSH_HOST` — адрес сервера
  - `SSH_USER` — пользователь
  - `SSH_PRIVATE_KEY` — приватный ключ ed25519 (публичная часть в
    `~/.ssh/authorized_keys` на сервере, комментарий `github-actions-deploy`)

**Правила работы с CI/CD:**

- Любой push в `main` = деплой в прод. Пушьте только проверенный код.
- Не редактируйте на сервере файлы, отслеживаемые Git: `git pull --ff-only`
  упадёт при локальных правках. Все изменения — через репозиторий.
- `.env` на сервере не в Git — `git pull` его не трогает.
- Откат: `git revert <sha> && git push`. Если откат затрагивает миграцию —
  сначала `alembic downgrade -1` (вручную), затем revert.

## CDN и Object Storage

- **Бакет:** `fitscenes-models` (класс Standard), анонимное чтение объектов
  (запись — только через консоль/сервисный аккаунт).
- **CDN-ресурс:** `sport-cdn.extract.moscow` в Yandex Cloud CDN:
  - origin — бакет, HTTPS, Host: `fitscenes-models.storage.yandexcloud.net`;
  - кэш CDN — 7 дней; browser cache — включён; query-параметры игнорируются;
    cookies игнорируются; gzip выключен; сегментация больших файлов включена;
  - CNAME в Cloud DNS: `sport-cdn.extract.moscow` →
    `9dbdc58b3ca0ceeb.topology.gslb.yccdn.ru`;
  - TLS: сертификат Let's Encrypt выпущен вручную (DNS-проверка `_acme-challenge.sport-cdn`),
    загружен в Certificate Manager как пользовательский
    `sport-cdn-extract-moscow-acme` и привязан к CDN-ресурсу.
    Действует до 2027-03-21 — перевыпуск вручную.
- Инвалидация кэша не нужна: версия модели входит в URL (`/vN/`), новая версия — новый URL.

## Эксплуатация (runbook)

**Проверить здоровье:**

```bash
curl -i https://sport.extract.moscow/health
```

**Логи API:**

```bash
cd ~/fitscenes-api
docker compose logs --tail=50 api
docker compose logs -f api
```

**Проверить ответ API:**

```bash
curl -i "https://sport.extract.moscow/api/v1/scenes?platform=ios"
```

**Проверить CDN-файл:**

```bash
curl -I "https://sport-cdn.extract.moscow/models/push_up/v2/ios.usdz"
curl -s "https://sport-cdn.extract.moscow/models/push_up/v2/ios.usdz" | sha256sum
```

**Обновить `catalog_meta.version`** (после любых изменений, меняющих ответ):

```bash
docker compose exec -T db psql -U fitscenes -d fitscenes -P pager=off -c "
UPDATE catalog_meta SET version = 'YYYY-MM-DDTHH:MM:SS.ffffff+00:00' WHERE id = 1;"
```

Значение должно быть строго больше предыдущего. Последнее известное:
`2026-12-22T12:45:00.000000+00:00`.

**Скрыть / показать сцену:**

```bash
docker compose exec -T db psql -U fitscenes -d fitscenes -P pager=off -c "
UPDATE scenes SET is_active = false WHERE code = '<code>';"
# затем обязательно обновить catalog_meta.version
```

**Бэкап БД (пока вручную):**

```bash
docker compose exec -T db pg_dump -U fitscenes -d fitscenes | gzip > backup_$(date +%F).sql.gz
```

**Проверить деплой-ключ:**

```bash
ssh-keygen -lf ~/.ssh/gh_deploy.pub
ssh -i ~/.ssh/gh_deploy -o StrictHostKeyChecking=no user@<host> "echo ok"
```

## Текущее состояние данных

- `push_up` (v2) — рабочие файлы для iOS (`.usdz`) и Android (`.glb`).
- `squat_barbell` (v1) — **заглушка**: файлов в бакете нет, ссылки вернут 404.
  До появления файлов сцену рекомендуется скрыть (`is_active = false`).

## Известные ограничения и планы

- `squat_barbell` — нет реальных файлов (см. выше).
- Нет автотестов (в CI только `import`-проверка). Планируется покрыть
  эндпоинт тестами (200/304/400, структура JSON).
- `Content-Type` у объектов `.usdz`/`.glb` сейчас дефолтный
  (`application/x-www-form-urlencoded`) — на скачивание и SHA-256 не влияет;
  исправить при внедрении скрипта публикации.
- Сертификат CDN-домена продлевается вручную (до 2027-03-21).
- Бэкапы БД — вручную; планируется cron + выгрузка в приватный бакет.
- Нет Container Registry и отката по тегу (один сервер, сборка на месте).
- Пуш в `main` сразу деплоит в прод; branch protection не включён.