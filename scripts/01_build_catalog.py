#!/usr/bin/env python3
"""Задача 1 — сборка каталогов районов и микрорайонов.

Что делает:
1. Читает сырые CSV из data/raw/ (moscow_admin.csv, moscow_micros.csv),
   а если их нет — использует сид-каталог data/seed/*.csv (снимок OSM,
   см. docs/DATA.md).
2. Нормализует имена: убирает «район», «посёлок», кавычки, схлопывает
   пробелы, ё → е для ключа дедупликации.
3. Определяет category по правилам ТЗ (раздел 6) для микрорайонов.
4. Дедуплицирует по name внутри каждой категории.
5. Пишет data/catalog/districts.json и data/catalog/micros.json.

Готово, когда: у района и микрорайона нет дублей имени,
у каждой записи есть osmType и osmId.

Использование:
    python scripts/01_build_catalog.py
    python scripts/01_build_catalog.py --check     # только проверить каталоги
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import catalog, config, text
from lib.jsonio import read_json

# ---------------------------------------------------------------------------
# Правила классификации микрорайонов (ТЗ, раздел 6)
# ---------------------------------------------------------------------------
EXCLUDE_PATTERN = re.compile(
    r"снт|днт|дпк|жск|тсж|киз|ст\s|садовое товарищество|коттеджный посёлок",
    re.IGNORECASE,
)
RESIDENTIAL_PATTERN = re.compile(
    r"жк\b|жилой комплекс|жилой квартал|жилой город|апарт",
    re.IGNORECASE,
)
# Префиксы, которые не мешают residential_complex (проверяются по исходному raw-имени)
_RC_PREFIX = re.compile(r"^\s*(жк|жилой комплекс|жилой квартал)\s*", re.IGNORECASE)


def classify_micro(name_raw: str, osm_type: str, place: str = "") -> str:
    """Категория микрорайона по правилам ТЗ, порядок важен.

    1. СНТ|ДНТ|ДПК|ЖСК|ТСЖ|КИЗ|СТ |садовое товарищество|коттеджный посёлок → excluded
    2. ЖК|Жилой комплекс|жилой квартал|апарт → residential_complex
    3. node → point
    4. остальное way/relation → micro
    """
    probe = f" {name_raw} {place} ".lower()
    if EXCLUDE_PATTERN.search(probe):
        return "excluded"
    if RESIDENTIAL_PATTERN.search(probe):
        return "residential_complex"
    if osm_type == "node":
        return "point"
    return "micro"


def micro_display_name(name_raw: str, category: str) -> str:
    """Чистое имя для показа в видео.

    «Жилой комплекс «ЗИЛАРТ»» → «ЗИЛАРТ», «СНТ «Речник»» → «Речник» (excluded не рендерим),
    остальное — как есть без кавычек.
    """
    name = text.strip_quotes(text.clean_spaces(name_raw))
    if category == "residential_complex":
        name = _RC_PREFIX.sub("", name)
    name = re.sub(r"^(микрорайон|мкр\.?)\s+", "", name, flags=re.IGNORECASE)
    return text.clean_spaces(name) or text.strip_quotes(name_raw)


# ---------------------------------------------------------------------------
# Чтение источников
# ---------------------------------------------------------------------------
def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        sample = fh.read(4096)
        fh.seek(0)
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.DictReader(fh, delimiter=delimiter)
        rows = []
        for raw in reader:
            rows.append({(k or "").strip(): (v or "").strip() for k, v in raw.items()})
        return rows


def pick_field(row: dict, *names: str) -> str:
    for name in names:
        for key in row:
            if text.name_key(key) == text.name_key(name):
                value = row[key]
                if value:
                    return value
    return ""


def normalize_osm_type(value: str) -> str:
    value = (value or "").strip().lower()
    if value in ("r", "relation", "rel"):
        return "relation"
    if value in ("w", "way"):
        return "way"
    if value in ("n", "node"):
        return "node"
    return ""


def parse_id(row: dict) -> tuple[str, int | None]:
    """Достаёт (osmType, osmId) из разных вариантов колонок CSV."""
    otype = normalize_osm_type(pick_field(row, "osmType", "osm_type", "type", "@type"))
    oid_raw = pick_field(row, "osmId", "osm_id", "id", "@id")
    if oid_raw and not oid_raw.isdigit():
        # @id = "relation/1257786"
        match = re.match(r"(\w+)/(\d+)", oid_raw)
        if match:
            otype = otype or normalize_osm_type(match.group(1))
            oid_raw = match.group(2)
    if otype and oid_raw.isdigit():
        return otype, int(oid_raw)
    return "", None


# ---------------------------------------------------------------------------
# Сборка каталогов
# ---------------------------------------------------------------------------
def build_districts() -> list[dict]:
    rows = read_csv_rows(config.RAW_DIR / "moscow_admin.csv")
    source = "data/raw/moscow_admin.csv"
    if not rows:
        rows = read_csv_rows(config.SEED_DIR / "districts_seed.csv")
        source = "data/seed/districts_seed.csv"

    items: list[dict] = []
    for row in rows:
        otype, oid = parse_id(row)
        raw_name = pick_field(row, "nameRaw", "name", "Название", "район")
        if not otype or not oid or not raw_name:
            continue
        _kind, name = text.normalize_name(raw_name, kind="district")
        okrug = pick_field(row, "okrug", "Округ", "admin_okrug") or None
        items.append(
            {
                "id": catalog.object_id(otype, oid),
                "osmType": otype,
                "osmId": oid,
                "nameRaw": raw_name,
                "name": name,
                "category": "district",
                "okrug": okrug,
                "status": "pending",
                "slug": text.slugify(name),
                "source": source,
            }
        )
    return dedupe(items)


def build_micros() -> list[dict]:
    rows = read_csv_rows(config.RAW_DIR / "moscow_micros.csv")
    source = "data/raw/moscow_micros.csv"
    if not rows:
        rows = read_csv_rows(config.SEED_DIR / "micros_seed.csv")
        source = "data/seed/micros_seed.csv"

    items: list[dict] = []
    for row in rows:
        otype, oid = parse_id(row)
        raw_name = pick_field(row, "nameRaw", "name", "Название")
        if not otype or not oid or not raw_name:
            continue
        place = pick_field(row, "place", "place_type")
        preset = pick_field(row, "category")  # если категория задана в CSV — уважаем
        category = preset if preset in ("excluded", "residential_complex", "point", "micro") else classify_micro(raw_name, otype, place)
        name = micro_display_name(raw_name, category)
        okrug = pick_field(row, "okrug", "Округ") or None
        items.append(
            {
                "id": catalog.object_id(otype, oid),
                "osmType": otype,
                "osmId": oid,
                "nameRaw": raw_name,
                "name": name,
                "category": category,
                "okrug": okrug,
                "status": "skipped" if category == "excluded" else "pending",
                "statusReason": "excluded by rules (СНТ/ТСЖ/КП)" if category == "excluded" else None,
                "slug": text.slugify(name),
                "source": source,
            }
        )
    return dedupe(items)


def dedupe(items: list[dict]) -> list[dict]:
    """Дедупликация по name (внутри списка) и по id.

    Побеждает запись с более «полными» данными: сначала relation/way над node,
    затем запись с okrug.
    """
    priority = {"relation": 0, "way": 1, "node": 2}
    items = sorted(items, key=lambda i: (priority.get(i["osmType"], 9), 0 if i.get("okrug") else 1))
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    result: list[dict] = []
    for item in items:
        key = text.name_key(item["name"])
        if item["id"] in seen_ids or key in seen_names:
            continue
        seen_ids.add(item["id"])
        seen_names.add(key)
        result.append(item)
    # Сохраняем порядок поступления, но чистим возможные дубли по key
    result.sort(key=lambda i: (i["id"]))
    return result


def merge_existing(new_items: list[dict], path: Path) -> list[dict]:
    """Не теряем статусы/геометрию из уже существующего каталога."""
    if not path.exists():
        return new_items
    try:
        old = catalog.read_catalog(path)
    except Exception:
        return new_items
    old_by_id = {i["id"]: i for i in old["items"]}
    merged = []
    for item in new_items:
        prev = old_by_id.get(item["id"])
        # Переносим состояние геометрии/рендера, пока не изменились ни имя,
        # ни категория записи (иначе старые статусы недействительны).
        same_entity = bool(prev) and text.name_key(prev.get("name", "")) == text.name_key(item["name"])
        same_entity = same_entity and prev.get("category") == item.get("category")
        if same_entity:
            for field in (
                "status",
                "statusReason",
                "geometryFile",
                "pointsCount",
                "bbox",
                "center",
                "hasPolygon",
                "areaKm2",
                "simplified",
                "updatedAt",
                "propsFile",
                "propsHash",
                "lastRender",
                "rendersByFormat",
                "geometrySource",
            ):
                if field in prev:
                    item[field] = prev[field]
        merged.append(item)
    return merged


def check_catalog(path: Path, label: str) -> list[str]:
    data = catalog.read_catalog(path)
    items = data["items"]
    problems: list[str] = []
    names = [text.name_key(i["name"]) for i in items]
    duplicates = {n for n in names if names.count(n) > 1}
    if duplicates:
        problems.append(f"{label}: дубли имён: {sorted(duplicates)[:10]}")
    for item in items:
        if not item.get("osmType") or not item.get("osmId"):
            problems.append(f"{label}: нет osmType/osmId у {item.get('id')}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Задача 1: каталог районов и микрорайонов")
    parser.add_argument("--check", action="store_true", help="только проверить существующие каталоги")
    args = parser.parse_args()

    config.ensure_dirs()

    if args.check:
        problems = []
        for path, label in ((config.DISTRICTS_CATALOG, "districts"), (config.MICROS_CATALOG, "micros")):
            if not path.exists():
                problems.append(f"{label}: файл не найден ({path})")
                continue
            problems.extend(check_catalog(path, label))
        if problems:
            print("ПРОБЛЕМЫ:")
            for problem in problems:
                print(" -", problem)
            return 1
        print("OK: каталоги валидны")
        return 0

    districts = build_districts()
    districts = merge_existing(districts, config.DISTRICTS_CATALOG)
    catalog.write_catalog(config.DISTRICTS_CATALOG, districts)

    micros = build_micros()
    micros = merge_existing(micros, config.MICROS_CATALOG)
    catalog.write_catalog(config.MICROS_CATALOG, micros)

    by_category: dict[str, int] = {}
    for item in micros:
        by_category[item["category"]] = by_category.get(item["category"], 0) + 1

    print(f"districts.json: {len(districts)} записей → {config.DISTRICTS_CATALOG}")
    print(f"micros.json:    {len(micros)} записей → {config.MICROS_CATALOG}")
    print("  по категориям:", ", ".join(f"{k}={v}" for k, v in sorted(by_category.items())))
    print(f"  исключено (СНТ/ТСЖ/КП): {by_category.get('excluded', 0)}")
    print(f"  ЖК (отдельная серия):   {by_category.get('residential_complex', 0)}")

    problems = check_catalog(config.DISTRICTS_CATALOG, "districts")
    problems += check_catalog(config.MICROS_CATALOG, "micros")
    if problems:
        print("ПРЕДУПРЕЖДЕНИЯ:")
        for problem in problems:
            print(" -", problem)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
