# Данные: откуда берутся и как обновляются

## Каталог

### Схема записи

```json
{
  "id": "rel_1257786",
  "osmType": "relation",
  "osmId": 1257786,
  "nameRaw": "Тверской район",
  "name": "Тверской",
  "category": "district",
  "okrug": "Центральный",
  "status": "pending | geometry_ok | rendered | skipped",
  "slug": "tverskoy",
  "source": "data/seed/districts_seed.csv"
}
```

`districts.json` и `micros.json` — объекты `{version, generatedAt, count, items}`. Скрипты читают и старый формат (просто список).

### Источники

1. **Основной путь по ТЗ** — сырые CSV `data/raw/moscow_admin.csv` (районы) и `data/raw/moscow_micros.csv` (микрорайоны/ЖК). Скрипт `01_build_catalog.py` понимает разные названия колонок (`osmType`/`osm_type`/`type`, `osmId`/`osm_id`/`id`/`@id`) и разделители `,`/`;`.
2. **Сид-каталог** `data/seed/districts_seed.csv` — 132 района Москвы после реформы 2024 года (12 округов). ID извлечены из снимка OSM `karen07/moscow-geo` (119 районов) и уточнены через Nominatim/OSM для ЗелАО и ТиНАО (13 объектов).
3. **Сид микрорайонов** `data/seed/micros_seed.csv` — 26 реальных объектов OSM (ЖК, СНТ, ТСЖ, микрорайоны, кварталы, точки), чтобы сразу видеть работу правил классификации.

## Геометрия

Скрипт `02_fetch_geometry.py` пробует источники по порядку:

| # | Источник | Когда | Особенности |
| --- | --- | --- | --- |
| 1 | **Overpass API** (`overpass-api.de`, kumi, private.coffee) | есть сеть | батчи по 12 ID, паузы, ретраи; relation собирается из way-сегментов с учётом ролей inner/outer |
| 2 | **Снимки в репозитории** `data/sources/` | `--snapshots` или `--no-overpass` | точность — состояние на момент снапшота; в свойствах пишется `source: snapshot(osm-dump)` |

Кэш: `data/geo/<id>.geojson` существует → повторно не качаем (`--force` перекачивает).

Граница Москвы: `data/sources/moscow_boundary.geojson` — OSM relation 102269 (RU-MOW). Обновить: `python scripts/02_fetch_geometry.py --boundary --force`.

## Валидация (03)

* контуры замкнуты, ≥ 4 точек;
* геометрия валидна (shapely), мультиполигоны допускаются;
* центр (`representative_point`) внутри границы Москвы — отсекает Химки/Видное/Дрожжино;
* упрощение Дугласа-Пекера с подбором tolerance: цель 120–250 точек, жёсткий предел 250;
* пересчёт `bbox`, `center`, `areaKm2`.

## props (04)

`data/props/<id>.json` — district (полигон в `[lon, lat]`), заглушки категорий/отзыва/ИИ-строки из `data/stub/content.json`, `meta.dataHash`.

Полигон — внешнее кольцо самого крупного полигона: этого достаточно для анимации контура; для отображения «дырок» (анклавов) можно расширить props полем `polygons`.

## Реестр (06)

`data/registry.json`:

```json
{
  "rel_1257786": {
    "name": "Тверской",
    "dataHash": "sha1:1427…",
    "propsFile": "data/props/rel_1257786.json",
    "renders": [
      {"file": "output/tverskoy_v1.mp4", "renderedAt": "2026-12-11T07:17:54Z",
       "dataHash": "sha1:1427…", "version": 1}
    ]
  }
}
```

## Лицензии и атрибуция

* Геометрия — © участники OpenStreetMap, [ODbL 1.0](https://www.openstreetmap.org/copyright).
* `data/sources/moscow-districts.karen07.geojson` — репозиторий [karen07/moscow-geo](https://github.com/karen07/moscow-geo), AGPL-3.0 (`data/sources/LICENSE.karen07.txt`).
* `data/sources/missinglink/*.geojson` — дамп границ [missinglink/osm-boundaries](https://github.com/missinglink/osm-boundaries) (ODbL).
* Иконки-эмодзи в видео — [Twemoji](https://github.com/twitter/twemoji), CC-BY 4.0.
* Шрифты Unbounded / Manrope — SIL Open Font License 1.1.

## Идемпотентность

Повторные прогоны 01/03/04/05 не должны создавать пустые диффы в git:

* `write_catalog` пропускает запись, если `items` не изменились (сравнение без `generatedAt`/`updatedAt`);
* `03_validate_geometry` не перезаписывает `data/geo/*.geojson`, если геометрия и её свойства не поменялись (не сдвигается `validatedAt`);
* `04_prepare_props` пишет props только при смене `dataHash`;
* `registry.register_render` не добавляет вторую запись для того же файла и хеша.

`render_one.py` берёт следующий номер версии из реестра: первый рендер → `_v1`,
новый `dataHash` → `_v2`, старые mp4 не удаляются.

## Ограничение workflow_dispatch

`gh workflow run` и кнопка «Run workflow» доступны только для workflow-файлов,
которые лежат в ветке по умолчанию. В этой ветке `render.yml` запускается
локально через `python scripts/render_one.py --id …`, а после мержа в `main`
появится и в Actions.

## Состояние кэша в codex/publish

Все 132 района и 19 объектов из micros прошли проверку. Для 10 микрорайонов и 7 жилых комплексов готовы отдельные контуры, для двух узлов OSM — подписи без контура. Пример для Windows — `windows\render_one.bat node_4379061181`. Кварталы и ЖК рендерятся по ID отдельно от очереди районов. Изумрудные холмы и Новая Трёхгорка находятся за пределами Москвы. Ещё пять записей исключены правилами классификации.

У объектов MultiPolygon в GeoJSON сохраняются части, в видео используется внешнее кольцо крупнейшей части. Уточняйте границы перед публикацией.
