#!/usr/bin/env python3
"""Задача 4 — сборка props-JSON для Remotion + dataHash.

Собирает data/props/<id>.json:
  * district: id, name, polygon (упрощённый контур [lon, lat]), bbox, center;
  * categories / review / aiHook / cta — заглушки из data/stub/content.json
    (API сайта подключится позже);
  * meta.dataHash — sha1 от нормализованного JSON (без meta).

Перед записью hash сверяется с data/registry.json: если такой hash уже
отрендерен — печатаем «skip: no changes» и не перезаписываем props.

Использование:
    python scripts/04_prepare_props.py --id rel_1257786
    python scripts/04_prepare_props.py --id Тверской
    python scripts/04_prepare_props.py --id rel_1257786 --force
    python scripts/04_prepare_props.py --all  # все geometry_ok
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import catalog, config, props as propslib, registry
from lib.jsonio import read_json, write_json


def load_stub() -> dict:
    stub = read_json(config.DATA_DIR / "stub" / "content.json", default=None)
    if not stub:
        return {
            "categories": [{"name": "Еда", "count": 12, "emoji": "🍕", "icon": "food"}],
            "review": "«Тестовый отзыв о районе»",
            "reviewAuthor": "Гость",
            "aiHook": "ИИ-анализ появится позже",
            "cta": {"title": "Открыть карту", "subtitle": "Районы Москвы", "button": "Смотреть"},
        }
    return stub


def polygon_from_geo(geo_data: dict) -> list[list[float]]:
    feature = geo_data["features"][0]
    geometry = feature["geometry"]
    if geometry["type"] == "Polygon":
        return geometry["coordinates"][0]
    if geometry["type"] == "MultiPolygon":
        # Берём внешнее кольцо самого крупного полигона — для анимации контура
        def ring_area(ring):
            s = 0.0
            for i in range(len(ring) - 1):
                s += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
            return abs(s) / 2

        rings = [polygon[0] for polygon in geometry["coordinates"]]
        return max(rings, key=ring_area)
    raise ValueError(f"unsupported geometry: {geometry['type']}")


def build_props(item: dict, stub: dict) -> dict:
    geo_path = catalog.geo_path(item["id"])
    geo_data = read_json(geo_path)
    if not geo_data:
        raise FileNotFoundError(f"Нет геометрии {geo_path}. Запустите 02_fetch_geometry.py")

    feature_props = geo_data["features"][0]["properties"]
    has_polygon = bool(feature_props.get("hasPolygon"))
    is_point = item.get("category") == "point" and feature_props.get("center")
    if not has_polygon and not is_point:
        raise ValueError(f"{item['id']}: точка без полигона — видео с контуром не построить")

    polygon = [] if is_point else polygon_from_geo(geo_data)
    if len(polygon) > config.MAX_POINTS_HARD_LIMIT + 1:
        raise ValueError(
            f"{item['id']}: {len(polygon)} точек — сначала запустите 03_validate_geometry.py (лимит {config.MAX_POINTS_HARD_LIMIT})"
        )

    district = {
        "id": item["id"],
        "name": item["name"],
        "nameRaw": item.get("nameRaw"),
        "okrug": item.get("okrug"),
        "kind": item.get("category", "district"),
        "polygon": polygon,
        "bbox": feature_props.get("bbox") or item.get("bbox"),
        "center": feature_props.get("center") or item.get("center"),
        "areaKm2": feature_props.get("areaKm2"),
        "pointsCount": feature_props.get("pointsCount"),
    }

    if is_point:
        return {"district": district, "categories": [], "review": "", "aiHook": ""}
    return {
        "district": district,
        "categories": stub.get("categories", []),
        "review": stub.get("review", ""),
        "reviewAuthor": stub.get("reviewAuthor"),
        "aiHook": stub.get("aiHook", ""),
        "cta": stub.get("cta", {}),
    }


def prepare_one(item: dict, stub: dict, reg: dict, force: bool = False, quiet: bool = False) -> str:
    """Готовит props для одного объекта. Возвращает статус: created|updated|skip."""
    try:
        new_props = build_props(item, stub)
    except (FileNotFoundError, ValueError) as exc:
        print(f"  ! {item['id']}: {exc}")
        return "error"

    new_hash = propslib.compute_hash(new_props)
    existing_hash = propslib.props_hash_from_file(item["id"])
    # Готовность «по данным»: если есть хоть один формат с этим hash — не
    # трогаем файл, но и не блокируем рендер другого формата.
    rendered = any(
        registry.is_rendered(reg, item["id"], new_hash, fmt) for fmt in propslib.FORMATS
    )

    if rendered and not force:
        # Контент уже рендерился: не заставляем рендерить снова, но держим
        # файл props в соответствии с текущими данными.
        if existing_hash != new_hash:
            propslib.save_props(item["id"], new_props)
            _mark_catalog_props(item["id"], rendered)
        if not quiet:
            print(f"skip: no changes — {item['id']} ({new_hash}) уже отрендерен")
        return "skip"

    if existing_hash == new_hash and not force:
        if not quiet:
            print(f"skip: no changes — props {item['id']} не изменились ({new_hash})")
        return "skip"

    existed = propslib.load_props(item["id"]) is not None
    path = propslib.save_props(item["id"], new_props)
    status = "updated" if existed else "created"
    if not quiet:
        rel = propslib.rel(path) if hasattr(propslib, "rel") else path
        print(f"props: {rel} — hash {new_hash}")
    _mark_catalog_props(item["id"], rendered)
    return status


def _mark_catalog_props(item_id: str, rendered: bool) -> None:
    for catalog_path in (config.DISTRICTS_CATALOG, config.MICROS_CATALOG):
        if not catalog_path.exists():
            continue
        data = catalog.read_catalog(catalog_path)
        changed = False
        for item in data["items"]:
            if item["id"] == item_id:
                item["status"] = "rendered" if rendered else "geometry_ok"
                item["propsFile"] = propslib.props_relative(item_id)
                item["propsHash"] = propslib.props_hash_from_file(item_id)
                changed = True
        if changed:
            catalog.write_catalog(
                catalog_path,
                data["items"],
                extra={k: v for k, v in data.items() if k not in ("items", "count", "generatedAt")},
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Задача 4: props для Remotion")
    parser.add_argument("--id", help="ID (rel_1257786), slug или имя района")
    parser.add_argument("--all", action="store_true", help="все geometry_ok из каталога districts")
    parser.add_argument("--force", action="store_true", help="перезаписать props даже при совпадении hash")
    args = parser.parse_args()

    if not args.id and not args.all:
        parser.error("нужен --id или --all")

    config.ensure_dirs()
    stub = load_stub()
    reg = registry.load()

    if args.all:
        data = catalog.read_catalog(config.DISTRICTS_CATALOG)
        targets = [i for i in data["items"] if i.get("status") == "geometry_ok"]
        stats = {"created": 0, "updated": 0, "skip": 0, "error": 0}
        for item in targets:
            stats[prepare_one(item, stub, reg, force=args.force, quiet=True)] += 1
        print(f"Готово: создано {stats['created']}, обновлено {stats['updated']}, skip {stats['skip']}, ошибок {stats['error']}")
        return 0

    data = catalog.read_catalog(config.DISTRICTS_CATALOG)
    item = catalog.find_item(data["items"], args.id)
    if not item:
        micros = catalog.read_catalog(config.MICROS_CATALOG) if config.MICROS_CATALOG.exists() else {"items": []}
        item = catalog.find_item(micros["items"], args.id)
    if not item:
        print(f"Объект не найден: {args.id}")
        return 1
    if item.get("status") not in ("geometry_ok", "rendered", None):
        print(f"{item['id']}: статус {item.get('status')} — сначала 02 и 03")
        return 1

    status = prepare_one(item, stub, reg, force=args.force)
    if status == "error":
        return 1
    props_file = propslib.load_props(item["id"]) or {}
    print("district:", props_file.get("district", {}).get("name"))
    print("points:  ", len(props_file.get("district", {}).get("polygon", [])))
    print("next version:", registry.next_version(reg, item["id"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
