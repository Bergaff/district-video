"""Клиент Nominatim (OSM) — сетевой источник геометрии, когда Overpass недоступен.

Nominatim отдаёт актуальную геометрию объекта OSM по запросу
/details?osmtype=R&osmid=…&polygon_geojson=1. Лимит публичного сервера —
1 запрос в секунду, поэтому клиент делает паузы и кэширует ответы.

Источник данных — OpenStreetMap (ODbL). Соблюдайте usage policy:
https://operations.osmfoundation.org/policies/nominatim/
"""

from __future__ import annotations

import time
import urllib.parse
from typing import Any

import requests

BASE_URL = "https://nominatim.openstreetmap.org"
USER_AGENT = "moscow-map-videos/1.0 (data pipeline; OSM Nominatim)"

_last_call = 0.0
_MIN_INTERVAL = 1.1  # секунд между запросами


def _throttle() -> None:
    global _last_call
    delta = time.time() - _last_call
    if delta < _MIN_INTERVAL:
        time.sleep(_MIN_INTERVAL - delta)
    _last_call = time.time()


def _osm_type_letter(osm_type: str) -> str:
    return {"relation": "R", "way": "W", "node": "N"}.get(osm_type, "R")


def details(osm_type: str, osm_id: int, retries: int = 3) -> dict | None:
    """Полные детали объекта с геометрией (или None, если объект не найден)."""
    params = {
        "osmtype": _osm_type_letter(osm_type),
        "osmid": int(osm_id),
        "format": "json",
        "polygon_geojson": 1,
        "addressdetails": 0,
        "extratags": 1,
        "accept-language": "ru",
    }
    url = f"{BASE_URL}/details?" + urllib.parse.urlencode(params)
    last_error: Exception | None = None
    for attempt in range(retries):
        _throttle()
        try:
            response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Nominatim failed for {osm_type}/{osm_id}: {last_error}")


def search(query: str, limit: int = 1, viewbox: str | None = None) -> list[dict]:
    """Поиск объекта по названию (используется только для ручных подсказок)."""
    params: dict[str, Any] = {
        "q": query,
        "format": "jsonv2",
        "limit": limit,
        "accept-language": "ru",
    }
    if viewbox:
        params.update({"viewbox": viewbox, "bounded": 1})
    url = f"{BASE_URL}/search?" + urllib.parse.urlencode(params)
    _throttle()
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
    response.raise_for_status()
    return response.json()
