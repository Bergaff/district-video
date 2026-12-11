"""Гео-утилиты: сборка полигонов из Overpass, упрощение, bbox/центр.

Единственный источник геометрии — OSM (Overpass API). Сборка relation
реализована на чистом Python: склейка way-сегментов по узлам, сборка
контуров, учёт ролей inner/outer — без зависимости от osmium.
"""

from __future__ import annotations

import math
from typing import Any, Iterable

from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union


# --------------------------------------------------------------------------
# Overpass JSON → shapely
# --------------------------------------------------------------------------

def _assemble_rings(members: list[dict], nodes: dict[int, tuple[float, float]]) -> list[list[list[float]]]:
    """Склеивает way-сегменты relation'а в замкнутые кольца.

    members — список {ref, role, geometry?}. nodes — координаты по id.
    Возвращает список колец [[lon, lat], ...] (замкнутых).
    """
    rings: list[list[list[float]]] = []
    for outer in (True, False):
        segments: list[list[list[float]]] = []
        for member in members:
            role = member.get("role") or "outer"
            is_outer = role not in ("inner",)
            if is_outer != outer:
                continue
            geom = member.get("geometry")
            if not geom:
                continue
            seg = [[float(p["lon"]), float(p["lat"])] for p in geom if p]
            if len(seg) >= 2:
                segments.append(seg)

        # Склейка сегментов «голова к хвосту»
        used = [False] * len(segments)
        for i, seg in enumerate(segments):
            if used[i]:
                continue
            used[i] = True
            ring = list(seg)
            changed = True
            while changed and ring[0] != ring[-1]:
                changed = False
                for j, other in enumerate(segments):
                    if used[j]:
                        continue
                    if ring[-1] == other[0]:
                        ring.extend(other[1:])
                        used[j] = True
                        changed = True
                    elif ring[-1] == other[-1]:
                        ring.extend(reversed(other[:-1]))
                        used[j] = True
                        changed = True
                    elif ring[0] == other[-1]:
                        ring = other[:-1] + ring
                        used[j] = True
                        changed = True
                    elif ring[0] == other[0]:
                        ring = list(reversed(other[1:])) + ring
                        used[j] = True
                        changed = True
            if len(ring) >= 4 and ring[0] == ring[-1]:
                rings.append(ring)
            elif len(ring) >= 3:
                # Почти замкнуто (округление): принудительно закрываем
                rings.append(ring + [ring[0]])
        _ = nodes
    return rings


def _rings_to_polygons(rings: list[list[list[float]]]) -> list[list[list[list[float]]]]:
    """Группирует кольца в полигоны: внешнее + вложенные внутренние.

    Возвращает структуру coordinates для Polygon: [outer, hole1, hole2...].
    Алгоритм: внешние кольца — те, что не лежат внутри другого кольца;
    дырки назначаем по containment.
    """
    if not rings:
        return []
    polys = [Polygon(ring) for ring in rings]
    # Индексы внешних колец: не внутри ни одного другого
    outer_idx: list[int] = []
    for i, poly in enumerate(polys):
        if not poly.is_valid:
            poly = poly.buffer(0)
        is_hole = False
        for j, other in enumerate(polys):
            if i == j:
                continue
            other_valid = other if other.is_valid else other.buffer(0)
            if other_valid.area > poly.area and other_valid.contains(poly.representative_point()):
                is_hole = True
                break
        if not is_hole:
            outer_idx.append(i)
    result: list[list[list[list[float]]]] = []
    for i in outer_idx:
        outer_poly = polys[i] if polys[i].is_valid else polys[i].buffer(0)
        if outer_poly.is_empty:
            continue
        holes = []
        for j, poly in enumerate(polys):
            if j == i or j in outer_idx:
                continue
            if outer_poly.contains(poly.representative_point()):
                holes.append(rings[j])
        result.append([rings[i]] + holes)
    return result


def overpass_to_geometry(element: dict) -> BaseGeometry | None:
    """Превращает Overpass-элемент (relation/way) в shapely-геометрию."""
    etype = element.get("type")
    if etype == "way" and element.get("geometry"):
        coords = [[float(p["lon"]), float(p["lat"])] for p in element["geometry"] if p]
        if len(coords) < 4:
            return None
        if coords[0] != coords[-1]:
            coords.append(coords[0])
        poly = Polygon(coords)
        return poly if poly.is_valid else poly.buffer(0) or None
    if etype == "relation":
        rings = _assemble_rings(element.get("members", []), {})
        if not rings:
            return None
        polygons = _rings_to_polygons(rings)
        if not polygons:
            return None
        geom = MultiPolygon([Polygon(p[0], p[1:]) for p in polygons]) if len(polygons) > 1 else Polygon(polygons[0][0], polygons[0][1:])
        geom = geom if geom.is_valid else geom.buffer(0)
        return geom if not geom.is_empty else None
    return None


# --------------------------------------------------------------------------
# Геометрия → GeoJSON / упрощение
# --------------------------------------------------------------------------

def geom_to_geojson_geometry(geom: BaseGeometry, precision: int = 6) -> dict:
    """shapely → GeoJSON-словарь с округлением координат."""
    if geom.geom_type == "Polygon":
        coords = [_round_ring(geom.exterior.coords, precision)] + [
            _round_ring(r.coords, precision) for r in geom.interiors
        ]
        return {"type": "Polygon", "coordinates": coords}
    if geom.geom_type == "MultiPolygon":
        return {
            "type": "MultiPolygon",
            "coordinates": [
                [_round_ring(p.exterior.coords, precision)]
                + [_round_ring(r.coords, precision) for r in p.interiors]
                for p in geom.geoms
            ],
        }
    raise ValueError(f"Unsupported geometry: {geom.geom_type}")


def _round_ring(coords: Iterable[Any], precision: int) -> list[list[float]]:
    ring = [[round(float(x), precision), round(float(y), precision)] for x, y, *_ in coords]
    if ring and ring[0] != ring[-1]:
        ring.append(ring[0])
    return ring


def count_points(geom: BaseGeometry) -> int:
    """Суммарное число точек контуров (без дублей замыкания)."""
    total = 0
    for poly in _iter_polygons(geom):
        total += max(len(poly.exterior.coords) - 1, 0)
        total += sum(max(len(r.coords) - 1, 0) for r in poly.interiors)
    return total


def _iter_polygons(geom: BaseGeometry):
    if geom.geom_type == "Polygon":
        yield geom
    elif geom.geom_type == "MultiPolygon":
        yield from geom.geoms


def simplify_to_target(
    geom: BaseGeometry,
    min_points: int = 120,
    max_points: int = 250,
    tolerance_scale: float = 1e-5,
) -> tuple[BaseGeometry, bool]:
    """Дуглас-Пекер с подбором tolerance: цель min_points..max_points.

    Возвращает (geometry, simplified_flag). Если геометрия и так укладывается
    в лимит, возвращаем исходную (simplified=False).
    """
    if count_points(geom) <= max_points:
        return geom, False

    prev = None
    for _ in range(40):
        candidate = geom.simplify(tolerance_scale, preserve_topology=True)
        if candidate.is_empty:
            tolerance_scale /= 2
            continue
        pts = count_points(candidate)
        if min_points <= pts <= max_points:
            return candidate, True
        if pts > max_points:
            prev = candidate
            tolerance_scale *= 1.6
        else:  # слишком грубо — уменьшаем шаг
            if prev is not None:
                return prev, True
            tolerance_scale /= 1.6
    candidate = geom.simplify(tolerance_scale, preserve_topology=True)
    return (candidate if not candidate.is_empty else geom), True


def bbox_of(geom: BaseGeometry) -> list[float]:
    """bbox [minLon, minLat, maxLon, maxLat], округлённый до 6 знаков."""
    minx, miny, maxx, maxy = geom.bounds
    return [round(minx, 6), round(miny, 6), round(maxx, 6), round(maxy, 6)]


def centroid_lonlat(geom: BaseGeometry) -> list[float]:
    """Центр: representative point внешнего контура (стабилен для мультиполигонов)."""
    polys = sorted(_iter_polygons(geom), key=lambda p: p.area, reverse=True)
    main = polys[0] if polys else geom
    point = main.representative_point()
    return [round(point.x, 6), round(point.y, 6)]


def geojson_area_km2(geom: BaseGeometry) -> float:
    """Площадь в км² (приближённо, через градусную сетку на широте Москвы)."""
    lat = geom.centroid.y
    m_per_deg_lat = 111_320.0
    m_per_deg_lon = 111_320.0 * math.cos(math.radians(lat))
    # shapely считает площадь в квадратных градусах
    return round(geom.area * m_per_deg_lat * m_per_deg_lon / 1_000_000, 3)


def load_geojson_geometry(data: dict) -> BaseGeometry:
    """Feature/FeatureCollection/geometry → shapely."""
    if data.get("type") == "FeatureCollection":
        geoms = [shape(f["geometry"]) for f in data.get("features", []) if f.get("geometry")]
        return unary_union(geoms)
    if data.get("type") == "Feature":
        return shape(data["geometry"])
    return shape(data)


def ensure_multipolygon(geom: BaseGeometry) -> BaseGeometry:
    if geom.geom_type == "Polygon":
        return MultiPolygon([geom])
    return geom


def is_ring_closed(ring: list[list[float]]) -> bool:
    return len(ring) >= 4 and ring[0] == ring[-1]


def validate_rings(geometry: dict) -> list[str]:
    """Проверки контуров GeoJSON: замкнутость, минимум точек, валидность."""
    errors: list[str] = []
    gtype = geometry.get("type")
    if gtype == "Polygon":
        polygons = [geometry.get("coordinates", [])]
    elif gtype == "MultiPolygon":
        polygons = geometry.get("coordinates", [])
    else:
        return [f"unsupported geometry type: {gtype}"]

    if not polygons:
        errors.append("empty geometry")

    for p_idx, polygon in enumerate(polygons):
        if not polygon:
            errors.append(f"polygon {p_idx}: no rings")
            continue
        for r_idx, ring in enumerate(polygon):
            if len(ring) < 4:
                errors.append(f"polygon {p_idx} ring {r_idx}: <4 points")
            if not is_ring_closed(ring):
                errors.append(f"polygon {p_idx} ring {r_idx}: not closed")
    if not errors:
        try:
            geom = shape(geometry)
            if not geom.is_valid:
                errors.append("invalid geometry (self-intersection?)")
        except Exception as exc:  # pragma: no cover - defensive
            errors.append(f"cannot parse geometry: {exc}")
    return errors
