"""Чтение и запись каталогов районов и микрорайонов.

Схема записи (ТЗ, раздел 4):
  id, osmType, osmId, nameRaw, name, category, okrug, status
Дополнительно (необязательные, но полезные поля):
  slug, source, statusReason, geometryFile, pointsCount, bbox, center,
  hasPolygon, areaKm2, updatedAt.

Файл districts.json — объект с метаданными:
  {"version": 1, "generatedAt": ..., "count": N, "items": [...]}
То же для micros.json. Совместимо: если на входе просто список — читаем.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config, text
from .jsonio import read_json, write_json


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def object_id(osm_type: str, osm_id: int) -> str:
    prefix = {"relation": "rel", "way": "way", "node": "node"}.get(osm_type, osm_type)
    return f"{prefix}_{int(osm_id)}"


def read_catalog(path: Path) -> dict:
    data = read_json(path, default=None)
    if data is None:
        raise FileNotFoundError(f"Каталог не найден: {path}. Сначала запустите 01_build_catalog.py")
    if isinstance(data, list):
        items = data
        meta: dict[str, Any] = {}
    else:
        items = data.get("items", [])
        meta = {k: v for k, v in data.items() if k != "items"}
    for item in items:
        _ensure_item_fields(item)
    meta.setdefault("version", 1)
    meta["count"] = len(items)
    return {**meta, "items": items}


_VOLATILE_FIELDS = ("updatedAt", "generatedAt")


def _stable(items: list[dict]) -> list[dict]:
    """Записи без «плавающих» полей — чтобы сравнивать содержимое каталога."""
    return [{k: v for k, v in item.items() if k not in _VOLATILE_FIELDS} for item in items]


def write_catalog(path: Path, items: list[dict], extra: dict | None = None) -> None:
    """Пишет каталог, не трогая файл, если содержимое не изменилось.

    Это важно для git: повторный прогон 01/03/04 не должен создавать
    диффы из-за одного только generatedAt/updatedAt.
    """
    for item in items:
        _ensure_item_fields(item)
    payload = {
        "version": 1,
        "generatedAt": now_iso(),
        "count": len(items),
        **(extra or {}),
        "items": items,
    }
    previous = read_json(path, default=None)
    if isinstance(previous, dict) and isinstance(previous.get("items"), list):
        prev_meta = {k: v for k, v in previous.items() if k not in ("items", "generatedAt", "count")}
        new_meta = {k: v for k, v in payload.items() if k not in ("items", "generatedAt", "count")}
        if prev_meta == new_meta and _stable(previous["items"]) == _stable(items):
            return
    write_json(path, payload)


def _ensure_item_fields(item: dict) -> None:
    item.setdefault("status", "pending")
    if not item.get("id"):
        item["id"] = object_id(item["osmType"], item["osmId"])
    item.setdefault("slug", text.slugify(item.get("name", item["id"])))
    item.setdefault("category", "district" if item.get("category") is None else item["category"])
    item.setdefault("okrug", item.get("okrug"))
    item.setdefault("nameRaw", item.get("name", item["id"]))
    item.setdefault("name", item.get("nameRaw", item["id"]))


def find_item(items: list[dict], identifier: str) -> dict | None:
    """Ищет запись по id (rel_1257786), OSM ID, slug или имени."""
    ident = identifier.strip()
    by_id = {item["id"]: item for item in items}
    if ident in by_id:
        return by_id[ident]
    lowered = ident.lower()
    for item in items:
        if str(item.get("osmId")) == ident and ident.isdigit():
            return item
        if item.get("slug") == lowered:
            return item
        if text.name_key(item.get("name", "")) == text.name_key(ident):
            return item
        if text.name_key(item.get("nameRaw", "")) == text.name_key(ident):
            return item
    return None


def geo_path(item_id: str) -> Path:
    return config.GEO_DIR / f"{item_id}.geojson"


def props_path(item_id: str) -> Path:
    return config.PROPS_DIR / f"{item_id}.json"
