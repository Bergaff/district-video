"""Клиент Overpass API: батчи по ID, зеркала, ретраи, паузы.

Особенности:
* один запрос на батч из 10–15 объектов (по ТЗ);
* перебор зеркал OVERPASS_ENDPOINTS, экспоненциальная пауза между попытками;
* кэш: если файл уже лежит в data/geo/ — повторно не качаем
  (проверка делается в 02_fetch_geometry.py по имени файла).
"""

from __future__ import annotations

import time
from typing import Iterable

import requests

from . import config


class OverpassError(RuntimeError):
    pass


def build_query(objects: Iterable[dict], timeout: int = config.OVERPASS_TIMEOUT_SECONDS) -> str:
    """Собирает один QL-запрос для пачки объектов [{'osmType','osmId'}]."""
    parts = []
    for obj in objects:
        otype = obj["osmType"]
        oid = int(obj["osmId"])
        if otype == "relation":
            parts.append(f"relation({oid});")
        elif otype == "way":
            parts.append(f"way({oid});")
        elif otype == "node":
            parts.append(f"node({oid});")
    body = "".join(parts)
    return f"[out:json][timeout:{timeout}];({body});out geom;"


def query_overpass(query: str, endpoints: list[str] | None = None, *, retries=config.OVERPASS_RETRIES, timeout=config.OVERPASS_TIMEOUT_SECONDS) -> dict:
    endpoints = endpoints or config.OVERPASS_ENDPOINTS
    last_error: Exception | None = None
    for attempt in range(retries):
        for endpoint in endpoints:
            try:
                response = requests.post(
                    endpoint,
                    data={"data": query},
                    timeout=timeout,
                    headers={"User-Agent": "moscow-map-videos/1.0 (data pipeline)"},
                )
                if response.status_code in (429, 504):
                    last_error = OverpassError(f"{endpoint}: HTTP {response.status_code}")
                    time.sleep(config.OVERPASS_PAUSE_SECONDS * (attempt + 1))
                    continue
                response.raise_for_status()
                return response.json()
            except Exception as exc:  # noqa: BLE001 - перебираем зеркала
                last_error = exc
                continue
        time.sleep(config.OVERPASS_PAUSE_SECONDS * (attempt + 1) * 2)
    raise OverpassError(f"Overpass unreachable: {last_error}")


def fetch_elements(objects: list[dict]) -> dict[tuple[str, int], dict]:
    """Качает пачку объектов, возвращает карту (type, id) → element."""
    if not objects:
        return {}
    data = query_overpass(build_query(objects))
    result: dict[tuple[str, int], dict] = {}
    for element in data.get("elements", []):
        result[(element["type"], int(element["id"]))] = element
    return result


def fetch_boundary(relation_id: int = config.MOSCOW_RELATION_ID) -> dict:
    """Полная геометрия границы (MOW)."""
    query = f"[out:json][timeout:{config.OVERPASS_TIMEOUT_SECONDS}];relation({relation_id});out geom;"
    data = query_overpass(query)
    for element in data.get("elements", []):
        if element.get("type") == "relation" and int(element.get("id", 0)) == relation_id:
            return element
    raise OverpassError(f"boundary relation {relation_id} not found")
