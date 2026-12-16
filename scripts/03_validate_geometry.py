#!/usr/bin/env python3
"""Задача 3 — валидация геометрии и упрощение.

Для каждого объекта из data/geo/:
* замкнутость контуров, корректность (мульти)полигона;
* центр внутри границы Москвы (shapely + data/sources/moscow_boundary.geojson);
* упрощение Дугласа-Пекера до ~120–250 точек на полигон;
* пересчёт bbox и центра.

Результат пишется в каталог: status = geometry_ok | skipped (+ statusReason),
а также pointsCount, bbox, center, areaKm2, simplified.

Готово, когда у Тверского, Арбата и Хамовников status=geometry_ok и точек ≤ 250.

Использование:
    python scripts/03_validate_geometry.py
    python scripts/03_validate_geometry.py --only rel_1257786
    python scripts/03_validate_geometry.py --max-points 250 --force
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from shapely.geometry import shape
from shapely.prepared import prep

from lib import catalog, config, geo
from lib.catalog import now_iso
from lib.jsonio import read_json, write_json_compact


def load_moscow_boundary():
    if not config.MOSCOW_BOUNDARY.exists():
        print(f"! Нет границы Москвы: {config.MOSCOW_BOUNDARY}")
        print("  Запустите: python scripts/02_fetch_geometry.py --boundary")
        return None
    data = read_json(config.MOSCOW_BOUNDARY)
    geom = geo.load_geojson_geometry(data)
    return prep(geom) if not geom.is_empty else None


def validate_item(item: dict, prepared_boundary, max_points: int) -> dict:
    """Валидирует один объект. Возвращает обновлённые поля + статус."""
    path = catalog.geo_path(item["id"])
    if not path.exists():
        # Три разных состояния, их нельзя смешивать:
        # * geometryNote — 02 ходил в OSM и не нашёл объект → skipped (терминально);
        # * файла нет, но 02 ещё не запускали → pending (лечится, это не ошибка).
        note = item.get("geometryNote")
        if note:
            return {"status": "skipped", "statusReason": note}
        return {"status": "pending", "statusReason": "геометрия ещё не скачана (запустите 02)"}

    data = read_json(path)
    features = data.get("features") or []
    if not features:
        return {"status": "skipped", "statusReason": "пустой FeatureCollection"}

    feature = features[0]
    properties = feature.get("properties") or {}
    geometry_json = feature.get("geometry") or {}
    gtype = geometry_json.get("type")

    # Точки (node) — без контура: валидируем только попадание в Москву
    if gtype == "Point":
        point = shape(geometry_json)
        inside = bool(prepared_boundary.contains(point)) if prepared_boundary else True
        if not inside:
            return {"status": "skipped", "statusReason": "точка вне границ Москвы", "hasPolygon": False}
        feature["properties"].update(
            {
                "hasPolygon": False,
                "simplified": True,
                "pointsCount": 1,
                "bbox": [round(point.x, 6), round(point.y, 6), round(point.x, 6), round(point.y, 6)],
                "center": [round(point.x, 6), round(point.y, 6)],
                "areaKm2": 0.0,
                "validatedAt": now_iso(),
            }
        )
        write_json_compact(path, data)
        return {
            "status": "geometry_ok",
            "statusReason": None,
            "hasPolygon": False,
            "pointsCount": 1,
            "bbox": feature["properties"]["bbox"],
            "center": feature["properties"]["center"],
            "areaKm2": 0.0,
            "simplified": True,
            "geometryFile": f"data/geo/{item['id']}.geojson",
            "updatedAt": now_iso(),
        }

    errors = geo.validate_rings(geometry_json)
    if errors:
        return {"status": "skipped", "statusReason": "; ".join(errors[:3])}

    geom = shape(geometry_json)
    if geom.is_empty:
        return {"status": "skipped", "statusReason": "пустая геометрия"}

    # Центр внутри Москвы
    if prepared_boundary is not None:
        center_point = geom.representative_point()
        if not prepared_boundary.contains(center_point) and not prepared_boundary.intersects(center_point):
            return {"status": "skipped", "statusReason": "центр вне границ Москвы (Подмосковье?)"}

    # Упрощение
    simplified_geom, was_simplified = geo.simplify_to_target(
        geom,
        min_points=config.SIMPLIFY_MIN_POINTS,
        max_points=max_points,
    )
    if geo.count_points(simplified_geom) > max_points:
        simplified_geom, was_simplified = geo.simplify_to_target(
            simplified_geom, min_points=60, max_points=max_points, tolerance_scale=5e-5
        )
    if geo.count_points(simplified_geom) > config.MAX_POINTS_HARD_LIMIT:
        return {
            "status": "skipped",
            "statusReason": f"не удалось упростить до {config.MAX_POINTS_HARD_LIMIT} точек "
            f"(получилось {geo.count_points(simplified_geom)})",
        }

    new_geometry = geo.geom_to_geojson_geometry(simplified_geom)
    geometry_unchanged = new_geometry == feature.get("geometry")
    points_count = geo.count_points(simplified_geom)
    bbox = geo.bbox_of(simplified_geom)
    center = geo.centroid_lonlat(simplified_geom)
    area = geo.geojson_area_km2(simplified_geom)

    updated_props = {
        "hasPolygon": True,
        "simplified": was_simplified,
        "pointsCount": points_count,
        "pointsBeforeSimplify": geo.count_points(geom),
        "bbox": bbox,
        "center": center,
        "areaKm2": area,
    }
    # Пишем файл, только если поменялась геометрия или свойства (validatedAt
    # не считаем: иначе повторный прогон даёт пустой дифф в git).
    props_changed = any(feature["properties"].get(k) != v for k, v in updated_props.items())
    if geometry_unchanged and not props_changed:
        write_needed = False
    else:
        write_needed = True
    if write_needed:
        feature["geometry"] = new_geometry
        feature["properties"].update(updated_props)
        feature["properties"]["validatedAt"] = now_iso()
        write_json_compact(path, data)

    status = "geometry_ok"
    reason = None
    if item.get("category") in ("excluded",):
        status = "skipped"
        reason = "excluded by rules"

    return {
        "status": status,
        "statusReason": reason,
        "hasPolygon": True,
        "pointsCount": points_count,
        "bbox": bbox,
        "center": center,
        "areaKm2": area,
        "simplified": was_simplified,
        "geometryFile": f"data/geo/{item['id']}.geojson",
        "geometrySource": properties.get("source"),
        "updatedAt": now_iso(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Задача 3: валидация геометрии")
    parser.add_argument("--only", nargs="*", help="ID/slug/имена объектов")
    parser.add_argument("--category", default="district", help="district | micros | all")
    parser.add_argument("--max-points", type=int, default=config.MAX_POINTS_HARD_LIMIT)
    parser.add_argument("--force", action="store_true", help="пере-валидировать даже geometry_ok")
    args = parser.parse_args()

    prepared = load_moscow_boundary()
    if prepared is None:
        print("Проверка «внутри Москвы» недоступна — валидирую без неё.")

    paths = []
    if args.category in ("district", "all"):
        paths.append(config.DISTRICTS_CATALOG)
    if args.category in ("micros", "micro", "all"):
        paths.append(config.MICROS_CATALOG)

    totals = {"geometry_ok": 0, "skipped": 0, "pending": 0, "rendered": 0}
    for path in paths:
        if not path.exists():
            print(f"Нет каталога {path} — пропускаю")
            continue
        data = catalog.read_catalog(path)
        items = data["items"]

        for entry in items:
            if entry["category"] == "excluded":
                entry.update(status="skipped", statusReason="excluded by rules (СНТ/ТСЖ/КП)")
        if args.only:
            selected = [catalog.find_item(items, i) for i in args.only]
            selected = [s for s in selected if s and s["category"] != "excluded"]
        else:
            # «skipped» из-за отсутствия файла — это не терминальный статус:
            # такой район просто ещё не скачан, возвращаем его в работу.
            for i in items:
                if i.get("category") != "excluded" and i.get("status") == "skipped" and not catalog.geo_path(i["id"]).exists() and not i.get("geometryNote"):
                    i["status"] = "pending"
                    i["statusReason"] = None

            selected = [
                i
                for i in items
                if i.get("category") != "excluded"
                and (args.force or i.get("status") not in ("geometry_ok", "rendered"))
            ]

        for item in selected:
            # Без файла геометрии всё равно фиксируем причину в каталоге:
            # «не нашли в OSM» или «файл потерян/битый».
            if not catalog.geo_path(item["id"]).exists():
                result = validate_item(item, prepared, args.max_points)
                status = result.pop("status")
                item["status"] = status
                item["statusReason"] = result.pop("statusReason", None)
                totals[status] = totals.get(status, 0) + 1
                continue
            prev = {k: item.get(k) for k in ("pointsCount", "bbox", "center", "areaKm2", "status")}
            result = validate_item(item, prepared, args.max_points)
            status = result.pop("status")
            reason = result.pop("statusReason", None)
            geometry_same = all(result.get(k) == prev.get(k) for k in ("pointsCount", "bbox", "center", "areaKm2"))
            item.update(result)
            # Отрендеренный район, у которого границы не поменялись, остаётся rendered.
            if prev["status"] == "rendered" and status == "geometry_ok" and geometry_same:
                status = "rendered"
            item["status"] = status
            item["statusReason"] = reason
            totals[status] = totals.get(status, 0) + 1

        catalog.write_catalog(path, items, extra={k: v for k, v in data.items() if k not in ("items", "count", "generatedAt")})

    print(
        f"Итог: geometry_ok={totals.get('geometry_ok', 0)}, "
        f"skipped={totals.get('skipped', 0)}, "
        f"pending={totals.get('pending', 0)}"
    )

    # Контрольные районы из ТЗ
    if config.DISTRICTS_CATALOG.exists():
        data = catalog.read_catalog(config.DISTRICTS_CATALOG)
        checks = ["Тверской", "Арбат", "Хамовники"]
        print("Контрольные районы:")
        for name in checks:
            item = catalog.find_item(data["items"], name)
            if not item:
                print(f"  - {name}: НЕ НАЙДЕН")
                continue
            print(
                f"  - {item['name']}: status={item.get('status')}, "
                f"points={item.get('pointsCount')}, bbox={item.get('bbox')}, center={item.get('center')}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
