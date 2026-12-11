#!/usr/bin/env python3
"""Задача 2 — загрузка геометрии объектов из OSM.

Приоритет источников (все — OSM):
1. Overpass API, батчами по 10–15 ID, с паузами (основной путь по ТЗ);
2. Nominatim /details (актуальный снимок OSM, 1 запрос/сек) — если Overpass
   недоступен из окружения (частая история в CI/Colab);
3. data/sources/ — оффлайн-снимки OSM, лежащие в репозитории (Last resort).

Кэш: если data/geo/<id>.geojson уже существует — объект не скачивается повторно.
Для node сохраняется только центр (Point) и hasPolygon: false.

Использование:
    python scripts/02_fetch_geometry.py                 # все pending-объекты
    python scripts/02_fetch_geometry.py --only rel_1257786 rel_1255987
    python scripts/02_fetch_geometry.py --category district --force
    python scripts/02_fetch_geometry.py --boundary      # обновить границу Москвы
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from shapely.geometry import MultiPolygon, Point, Polygon, shape

from lib import catalog, config, geo, nominatim, overpass, sources
from lib.catalog import now_iso
from lib.jsonio import write_json_compact


def item_status_target(item: dict) -> bool:
    """Нужно ли качать геометрию для записи."""
    if item.get("category") == "excluded":
        return False
    if item.get("status") == "skipped":
        return False
    return True


def make_feature(item: dict, geometry: dict, source: str, extra: dict | None = None) -> dict:
    geom = shape(geometry)
    has_polygon = geom.geom_type in ("Polygon", "MultiPolygon")
    if has_polygon:
        geom_for_stats = geom if geom.is_valid else geom.buffer(0)
        bbox = geo.bbox_of(geom_for_stats)
        center = geo.centroid_lonlat(geom_for_stats)
        points = geo.count_points(geom_for_stats)
        area = geo.geojson_area_km2(geom_for_stats)
        simplified = False
    else:
        center_pt = geom.centroid
        bbox = [round(center_pt.x, 6), round(center_pt.y, 6), round(center_pt.x, 6), round(center_pt.y, 6)]
        center = [round(center_pt.x, 6), round(center_pt.y, 6)]
        points = 1
        area = 0.0
        simplified = True

    properties = {
        "id": item["id"],
        "name": item["name"],
        "nameRaw": item.get("nameRaw"),
        "osmType": item["osmType"],
        "osmId": item["osmId"],
        "category": item.get("category"),
        "okrug": item.get("okrug"),
        "hasPolygon": has_polygon,
        "simplified": simplified,
        "pointsCount": points,
        "bbox": bbox,
        "center": center,
        "areaKm2": area,
        "source": source,
        "fetchedAt": now_iso(),
    }
    if extra:
        properties.update(extra)
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": properties,
                "geometry": geometry,
            }
        ],
    }


def point_geometry(element: dict) -> dict | None:
    if element.get("type") == "node" and "lat" in element and "lon" in element:
        return {"type": "Point", "coordinates": [float(element["lon"]), float(element["lat"])]}
    return None


def save_feature(item: dict, feature: dict) -> Path:
    path = catalog.geo_path(item["id"])
    write_json_compact(path, feature)
    props = feature["features"][0]["properties"]
    item["geometryFile"] = f"data/geo/{item['id']}.geojson"
    item["hasPolygon"] = props["hasPolygon"]
    item["pointsCount"] = props["pointsCount"]
    item["bbox"] = props["bbox"]
    item["center"] = props["center"]
    item["areaKm2"] = props.get("areaKm2")
    item["simplified"] = props["simplified"]
    item["geometrySource"] = props["source"]
    item.pop("geometryNote", None)
    return path


def mark_missing(item: dict, note: str = "не нашли геометрию в OSM (Nominatim/Overpass)") -> None:
    """Геометрии нет — запоминаем причину для 03_validate_geometry."""
    item["geometryNote"] = note


def fetch_batch(items: list[dict], use_overpass: bool, use_nominatim: bool, use_snapshots: bool) -> dict[str, dict]:
    """Возвращает карту item_id → feature. Пустые — не удалось."""
    results: dict[str, dict] = {}
    nodes = [i for i in items if i["osmType"] == "node"]
    with_geometry = [i for i in items if i["osmType"] != "node"]

    # 1) Overpass
    if use_overpass and with_geometry:
        try:
            elements = overpass.fetch_elements(
                [{"osmType": i["osmType"], "osmId": i["osmId"]} for i in with_geometry]
            )
            for item in with_geometry:
                element = elements.get((item["osmType"], int(item["osmId"])))
                if not element:
                    continue
                element_geometry = geo.overpass_to_geometry(element)
                if element_geometry is None:
                    continue
                geometry = geo.geom_to_geojson_geometry(element_geometry)
                results[item["id"]] = make_feature(item, geometry, source="overpass")
        except Exception as exc:  # noqa: BLE001
            print(f"  ! Overpass недоступен ({exc.__class__.__name__}): переключаюсь на Nominatim/снимки")

    # 2) Nominatim для оставшихся
    if use_nominatim:
        for item in items:
            if item["id"] in results:
                continue
            try:
                data = nominatim.details(item["osmType"], item["osmId"])
            except Exception as exc:  # noqa: BLE001
                print(f"  ! Nominatim: {item['id']} — {exc}")
                continue
            if not data:
                continue
            if item["osmType"] == "node":
                centroid = data.get("centroid") or {}
                coords = centroid.get("coordinates")
                if coords:
                    results[item["id"]] = make_feature(
                        item, {"type": "Point", "coordinates": coords}, source="nominatim"
                    )
                continue
            geometry = data.get("geometry")
            if geometry and geometry.get("type") in ("Polygon", "MultiPolygon"):
                results[item["id"]] = make_feature(item, geometry, source="nominatim")

    # 3) Оффлайн-снимки
    if use_snapshots:
        for item in items:
            if item["id"] in results:
                continue
            if item["osmType"] == "node":
                continue
            snapshot = sources.load_snapshot_geometry(item["osmType"], item["osmId"])
            if snapshot and snapshot.get("type") in ("Polygon", "MultiPolygon"):
                results[item["id"]] = make_feature(
                    item, snapshot, source="snapshot(osm-dump)", extra={"snapshotNote": "оффлайн-снимок OSM, может отставать от live"}
                )

    # Одиночные ноды без Nominatim: точка из поиска не нужна — пропускаем
    for item in nodes:
        if item["id"] not in results:
            item.setdefault("statusReason", "node: нет координат")
    return results


def update_boundary(refresh: bool) -> int:
    path = config.MOSCOW_BOUNDARY
    if path.exists() and not refresh:
        print(f"Граница Москвы уже есть: {path} (--boundary --force для перекачки)")
        return 0
    print("Обновляю границу Москвы (RU-MOW, relation 102269)…")
    element = None
    try:
        element = overpass.fetch_boundary()
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Overpass: {exc}. Пробую Nominatim…")
    if element is not None:
        geometry = geo.overpass_to_geometry(element)
        if geometry is not None:
            feature = {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": "RU-MOW", "name": "Москва", "source": "overpass", "fetchedAt": now_iso()},
                        "geometry": geo.geom_to_geojson_geometry(geometry),
                    }
                ],
            }
            write_json_compact(path, feature)
            print(f"  сохранено: {path}")
            return 0
    try:
        data = nominatim.details("relation", config.MOSCOW_RELATION_ID)
        if data and data.get("geometry"):
            feature = {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {
                            "id": "RU-MOW",
                            "name": "Москва",
                            "source": "nominatim",
                            "fetchedAt": now_iso(),
                        },
                        "geometry": data["geometry"],
                    }
                ],
            }
            write_json_compact(path, feature)
            print(f"  сохранено: {path}")
            return 0
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Nominatim: {exc}")
    print("  Граница не обновлена: используем файл из репозитория.")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Задача 2: геометрия из OSM")
    parser.add_argument("--only", nargs="*", help="ID/slug/имена объектов")
    parser.add_argument("--limit", type=int, default=0, help="скачать не больше N объектов за раз (0 = все)")
    parser.add_argument("--okrug", help="только один округ (например, Центральный)")
    parser.add_argument("--category", default="district", help="district | micros | all")
    parser.add_argument("--force", action="store_true", help="качать заново, игнорируя кэш файлов")
    parser.add_argument("--boundary", action="store_true", help="обновить границу Москвы")
    parser.add_argument("--no-overpass", action="store_true", help="не использовать Overpass")
    parser.add_argument("--no-nominatim", action="store_true", help="не использовать Nominatim")
    parser.add_argument("--no-snapshots", action="store_true", help="не использовать оффлайн-снимки")
    args = parser.parse_args()

    config.ensure_dirs()

    if args.boundary:
        if not config.MOSCOW_BOUNDARY.exists():
            print("В репозитории нет data/sources/moscow_boundary.geojson — перекачиваю.")
        return update_boundary(refresh=args.force)

    catalog_paths = []
    if args.category in ("district", "all"):
        catalog_paths.append(config.DISTRICTS_CATALOG)
    if args.category in ("micros", "micro", "all"):
        catalog_paths.append(config.MICROS_CATALOG)

    total_ok = total_cached = total_empty = 0
    for path in catalog_paths:
        if not path.exists():
            print(f"Нет каталога {path} — пропускаю (запустите 01_build_catalog.py)")
            continue
        data = catalog.read_catalog(path)
        items = data["items"]

        if args.only:
            selected = []
            for ident in args.only:
                item = catalog.find_item(items, ident)
                if not item:
                    print(f"  ! не найдено в {path.name}: {ident}")
                elif item["id"] not in [s["id"] for s in selected]:
                    selected.append(item)
        else:
            selected = [i for i in items if item_status_target(i)]
            if args.okrug:
                selected = [i for i in selected if i.get("okrug") == args.okrug]

        # Кэш по имени файла
        pending = []
        for item in selected:
            geo_file = catalog.geo_path(item["id"])
            if geo_file.exists() and not args.force:
                total_cached += 1
                continue
            pending.append(item)

        if args.limit and len(pending) > args.limit:
            print(f"  ограничение --limit {args.limit}: остальные объекты будут в следующий раз")
            pending = pending[: args.limit]

        print(f"{path.name}: выбрано {len(selected)}, кэш {len(selected) - len(pending)}, качать {len(pending)}")

        batch_size = config.OVERPASS_BATCH_SIZE
        for start in range(0, len(pending), batch_size):
            batch = pending[start : start + batch_size]
            print(f"  батч {start // batch_size + 1}: {len(batch)} объектов…")
            results = fetch_batch(
                batch,
                use_overpass=not args.no_overpass,
                use_nominatim=not args.no_nominatim,
                use_snapshots=not args.no_snapshots,
            )
            for item in batch:
                feature = results.get(item["id"])
                if feature:
                    save_feature(item, feature)
                    total_ok += 1
                else:
                    mark_missing(item)
                    total_empty += 1
            if start + batch_size < len(pending):
                time.sleep(config.OVERPASS_PAUSE_SECONDS)

        catalog.write_catalog(path, items, extra={k: v for k, v in data.items() if k not in ("items", "count", "generatedAt")})

    print(f"Готово: скачано {total_ok}, из кэша {total_cached}, без геометрии {total_empty}")
    return 0 if total_empty == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
