"""Оффлайн-источники геометрии (снимки OSM), когда Overpass недоступен.

Два зеркала данных, оба — снимки OSM:
* data/sources/moscow-districts.karen07.geojson — 119 районов «старой» Москвы
  (репозиторий karen07/moscow-geo, AGPL-3.0, свойства содержат @id OSM);
* data/sources/missinglink/<relation_id>.geojson — по одному файлу на объект
  (репозиторий missinglink/osm-boundaries, дамп границ OSM, ODbL).

Используются только как легальный offline-кэш OSM: основной путь —
data/raw/*.csv + Overpass API.
"""

from __future__ import annotations

from pathlib import Path

from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.ops import unary_union

from . import config
from .jsonio import read_json


def _first_feature(data: dict) -> dict | None:
    if data.get("type") == "FeatureCollection":
        features = data.get("features") or []
        return features[0] if features else None
    if data.get("type") == "Feature":
        return data
    return None


def load_snapshot_geometry(osm_type: str, osm_id: int) -> dict | None:
    """Ищет геометрию объекта в оффлайн-снимках OSM.

    Возвращает GeoJSON geometry (Polygon/MultiPolygon) или None.
    """
    if osm_type != "relation":
        return None

    # 1) персональный файл missinglink
    personal = config.SOURCES_DIR / "missinglink" / f"{int(osm_id)}.geojson"
    data = read_json(personal, default=None)
    if data:
        feature = _first_feature(data)
        if feature and feature.get("geometry"):
            props = feature.get("properties") or {}
            if int(props.get("id", -1)) == int(osm_id):
                return feature["geometry"]

    # 2) общий снимок 119 районов
    big = config.SOURCES_DIR / "moscow-districts.karen07.geojson"
    data = read_json(big, default=None)
    if data:
        for feature in data.get("features", []):
            props = feature.get("properties") or {}
            if props.get("admin_level") != "8":
                continue
            ref = str(props.get("@id", ""))
            if ref == f"relation/{int(osm_id)}" and feature.get("geometry"):
                return feature["geometry"]
    return None


def load_snapshot_names() -> list[dict]:
    """Список объектов из снимков: [{osmType, osmId, nameRaw, okrug?}]."""
    result: list[dict] = []
    big = config.SOURCES_DIR / "moscow-districts.karen07.geojson"
    data = read_json(big, default=None) or {}
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        if props.get("admin_level") != "8":
            continue
        ref = str(props.get("@id", ""))
        if not ref.startswith("relation/"):
            continue
        result.append(
            {
                "osmType": "relation",
                "osmId": int(ref.split("/", 1)[1]),
                "nameRaw": props.get("name") or props.get("name:ru") or "",
                "source": "karen07/moscow-geo",
            }
        )
    for path in sorted((config.SOURCES_DIR / "missinglink").glob("*.geojson")):
        data = read_json(path, default=None) or {}
        feature = _first_feature(data)
        if not feature:
            continue
        props = feature.get("properties") or {}
        tags = props.get("tags") or {}
        result.append(
            {
                "osmType": "relation",
                "osmId": int(props.get("id", path.stem)),
                "nameRaw": tags.get("name") or "",
                "source": "missinglink/osm-boundaries",
            }
        )
    return result


def geometry_from_geojson(geometry: dict):
    geom = shape(geometry)
    if geom.geom_type == "Polygon":
        return MultiPolygon([geom])
    return unary_union([geom]) if geom.geom_type == "GeometryCollection" else geom
