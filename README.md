# District Video

**[Серии, оформление, Instagram, TikTok и Telegram](docs/CHANNELS.md)**

**[Выбор округа, 97 районов Берлина и индекс Portrait](docs/PORTRAIT.md)**

[Обновление студии, история и выпуск Reels / Shorts](docs/SOCIAL.md) · Берлин, Вена, Париж, Мадрид и Москва. Основной шаблон студии — 21 секунда, 1080 × 1920. Ниже описаны также предыдущие шаблоны для Москвы.

**После установки откройте START.bat двойным щелчком.** В локальной студии можно выбрать район, создать видео и открыть готовый MP4.

**[Первый запуск на Windows 10 и переменные окружения](docs/WINDOWS-START.md)**

Пайплайн рекламных вертикальных видео про районы Москвы: **OSM → каталог → геометрия → props → Remotion → mp4 → реестр**.

Московский шаблон DistrictAd — 8 секунд, 1080×1920, 30 fps: вылет карты → отрисовка контура района → заливка → карточки категорий → отзыв и ИИ-строка → CTA. Повторный запуск не рендерит одно и то же: сравнение по `dataHash` и реестру версий `{slug}_v{n}.mp4`.

```
data/raw/*.csv ──▶ 01 каталог ──▶ data/catalog/*.json
                                   │
                    02 геометрия ◀─┘  (Overpass или локальные снимки OSM)
                                   │
                    03 валидация ◀─┘  (замкнутость, внутри Москвы, ≤250 точек)
                                   │
                    04 props ──────┘  (sha1 dataHash, «skip: no changes»)
                                   │
                    05 render (Remotion 4) ──▶ output/{slug}_v{n}.mp4
                                   │
                    06 registry ◀──┘  (дедупликация, история версий, git-коммит)
```

## Три команды, которые нужны чаще всего

```bash
# 1) обновить каталог (районы + микрорайоны)
python scripts/01_build_catalog.py && python scripts/01_build_catalog.py --check

# 2) подготовить один район: геометрия → валидация → props
python scripts/02_fetch_geometry.py --only rel_1257786
python scripts/03_validate_geometry.py --only rel_1257786
python scripts/04_prepare_props.py --id rel_1257786

# 3) отрендерить один район (Remotion 4, Node 20)
python scripts/render_one.py --id rel_1257786 --commit
```

Одной командой всё вместе: `python scripts/render_one.py --id Тверской` (или `windows\render_one.bat Тверской`).

Горизонтальный формат 1920×1080: `python scripts/render_one.py --id Тверской --format phone`
(или `windows\render_phone.bat Тверской`); оба формата — `--format both`.

Установка без записи на системный диск: `python scripts/setup_local.py` создаёт `.venv`,
ставит пакеты в `remotion/node_modules` и Chromium в `remotion/node_modules/.remotion`.
Кэши — в `.npm-cache/` и `.cache/pip/`, логи — в `logs/`.

После установки выполните **`windows\finish_mvp.bat`**. Он рендерит недостающие версии трёх контрольных районов и запускает строгую проверку `python scripts/check_acceptance.py`. Для проверки данных до рендера служит `python scripts/check_acceptance.py --data-only`
(каталог 132, ноль дублей, контрольные районы, дедуп, версии, 1080×1920/8 c, mp4 не в git).

## Что внутри

| Путь | Назначение |
| --- | --- |
| `scripts/01_build_catalog.py` | CSV → `data/catalog/districts.json` и `micros.json`: нормализация имён, классификация, дедупликация |
| `scripts/02_fetch_geometry.py` | Overpass пачками по 10–15 ID, кэш по файлу; снимки OSM по флагу --snapshots |
| `scripts/03_validate_geometry.py` | замкнутость контуров, мультиполигоны, центр внутри Москвы, Дуглас-Пекер до 120–250 точек, bbox/центр |
| `scripts/04_prepare_props.py` | props для Remotion + `dataHash` (sha1) и сверка с реестром |
| `scripts/05_register_render.py` | запись в `data/registry.json`, версии, опциональный git-коммит |
| `scripts/render_one.py` | сквозной запуск: 02 → 03 → 04 → Remotion → 05 |
| `remotion/` | шаблон `DistrictAd` (1080×1920, 30 fps, 240 кадров) |
| `windows/` | батники для Windows 10: `setup`, `build_catalog`, `render_one`, `check_acceptance` (с `pause` и CRLF) |
| `notebooks/colab_pipeline.ipynb` | задачи 1–4 в Colab, ячейка за ячейкой |
| `data/seed/` | стартовый каталог: 132 района Москвы (после реформы 2024) и 26 микрорайонов/ЖК |
| `data/sources/` | снимки OSM (граница Москвы RU-MOW, 119 районов, 13 объектов ТиНАО/ЗелАО) |

## Данные

* **Каталог районов — 132 записи** (12 округов, реформа ТиНАО 2024 года), ноль дублей имени, у каждой записи `osmType`/`osmId`.
* **Микрорайоны (26)** классифицируются по правилам ТЗ: СНТ/ДНТ/ЖСК/ТСЖ/КП → `excluded` (5), ЖК/апарт → `residential_complex` (8), `node` → `point` (2), остальное → `micro` (11). Подмосковье отсекается не ручной пометкой, а проверкой «центр внутри границы Москвы».
* **Сырые CSV**: скрипт 01 читает оба файла из `data/raw/`. Они содержат импортированные данные OSM, происхождение указано в колонке source. Подробности — [docs/DATA.md](docs/DATA.md).

## Рендер

* Remotion 4, Node 20, `DistrictAd`: `1080×1920`, `30 fps`, `240` кадров.
* Шрифты (Unbounded, Manrope) и иконки Twemoji встроены base64 — рендеру не нужна сеть.
* Тайминги — только через `useCurrentFrame()`; проекция Web Mercator + fit считается в `remotion/src/lib/projection.ts`.
* Имя файла: `{slug}_v{n}.mp4`. Версия привязана к данным: тот же `dataHash` → тот же файл
  (`--force` перезаписывает его после правок шаблона), новые данные → `n + 1`.
  Старые версии не удаляются.

## Логи

Каждый скрипт пишет и в консоль, и в `logs/<имя>_<дата>.log` (`scripts/lib/runlog.py`).
`render_one.py` дублирует туда весь вывод Remotion, но прогресс-бар прореживается —
файл остаётся читаемым. Интерактивные батники заканчиваются `pause`, поэтому окно
не закрывается до нажатия клавиши.

## Дедупликация

* `dataHash = sha1(нормализованный props без meta)` записан в props и в реестр.
* Если такой хеш уже рендерился — `04_prepare_props.py` печатает `skip: no changes`, `render_one.py` не запускает Remotion.
* Изменили счётчик категории в `data/stub/content.json` → новый хеш → следующая версия, предыдущие файлы сохраняются.

## Массовый прогон на своём ПК

```bash
# границы порциями (уже скачанное не трогается)
python scripts/02_fetch_geometry.py --limit 12
python scripts/03_validate_geometry.py

# план и пакетный рендер с продолжением
python scripts/render_all.py --dry-run
python scripts/render_all.py --limit 10
python scripts/render_all.py                 # доделать всё остальное
```

Пакет идёт по каталогу, пропускает уже отрендеренное, пишет сводку в
`logs/render_all_report.txt` и останавливается после 5 ошибок подряд.
Ctrl+C безопасен: при следующем запуске продолжит с того же места.

Оценка: ~70 с на район → 132 района ≈ 2.5 часа на 4-ядерном ПК.

## Windows 10 и бюджет

Для работы с лимитом $5 проект не запускает Cloudflare Browser Run, Containers или другие службы Cloudflare. Он не меняет тариф и не ограничивает расходы других проектов. Расписания нет. GitHub Actions для рендера запускается вручную, артефакт хранится три дня.

1. Установите Git, Python 3.11, Node.js 20 и FFmpeg с ffprobe в PATH. В папке проекта запустите `windows\setup.bat`.
2. Выполните `windows\publish.bat --id rel_1257786`. Получите MP4 и подпись TXT в output. Без флага `--send` отправки нет.
3. Проверьте ролик и подключите выбранную площадку по [инструкции](docs/PUBLISH.md).

У всех 132 районов есть кэш геометрии и props. Для 123 добавленных районов использованы локальные снимки OSM. Для обновления одного контура через Overpass запустите `python scripts/02_fetch_geometry.py --only rel_1257786 --force`, затем повторите шаги 03 и 04. Для микрорайонов есть отдельный `windows\micros.bat`.

Инструкция: [windows/README.md](windows/README.md). Ручной workflow: `.github/workflows/render.yml` (`workflow_dispatch` → ID района → mp4 в artifacts).

> **Важно про workflow_dispatch.** GitHub показывает в API кнопку «Run workflow»
> только для файлов, которые есть в ветке по умолчанию (`main`). Поэтому
> `render.yml` появится в списке после мержа этой ветки в `main` — до этого
> рендерьте через `windows\render_one.bat` или локально:
> `python scripts/render_one.py --id <район>`.

## CI

* `.github/workflows/ci.yml` — тесты Python, проверка каталога, TypeScript + рендер одного кадра в Remotion.
* `.github/workflows/render.yml` — ручной рендер района (второй этап; cron подключать после стабильных ручных прогонов).

## Требования

* Python 3.11+, `requests`, `shapely` (`pip install -r requirements.txt`)
* Node.js 20, `npm ci` в `remotion/`
* Видео в git не коммитятся: `output/` в `.gitignore`.

Лицензии данных: OSM ODbL (геометрия), karen07/moscow-geo — AGPL-3.0 (снимок границ), Twemoji — CC-BY 4.0. См. [docs/DATA.md](docs/DATA.md).
