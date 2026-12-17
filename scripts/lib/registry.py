"""Реестр отрендеренного: дедупликация по dataHash и версии файлов.

Формат data/registry.json (ТЗ, раздел 4):

  {
    "rel_1257786": {
      "name": "Тверской",
      "dataHash": "sha1:…",
      "renders": [
        {"file": "output/tverskoy_v1.mp4", "renderedAt": "...", "dataHash": "sha1:…"}
      ]
    }
  }
"""

from __future__ import annotations

from pathlib import Path

from . import config
from .jsonio import read_json, write_json


def load(path: Path | None = None) -> dict:
    data = read_json(path or config.REGISTRY_PATH, default=None)
    return data if isinstance(data, dict) else {}


def save(registry: dict, path: Path | None = None) -> None:
    write_json(path or config.REGISTRY_PATH, registry)


def entry(registry: dict, item_id: str) -> dict | None:
    return registry.get(item_id)


def renders(registry: dict, item_id: str) -> list[dict]:
    data = entry(registry, item_id) or {}
    return list(data.get("renders", []))


def matches_video(record, data_hash, fmt):
    return (record.get("language") == "en" and record.get("dataHash") == data_hash
            and record.get("format", "vertical") == fmt)


def is_rendered(registry: dict, item_id: str, data_hash: str, fmt: str = "vertical") -> bool:
    """Есть ли рендер этого формата с тем же dataHash — значит, повторный не нужен."""
    return any(
        r.get("dataHash") == data_hash and r.get("format", "vertical") == fmt
        for r in renders(registry, item_id)
    )


def next_version(registry: dict, item_id: str, fmt: str = "vertical") -> int:
    """Следующая версия файла этого формата: max(v из имён) + 1."""
    versions = []
    for render in renders(registry, item_id):
        if render.get("format", "vertical") != fmt:
            continue
        name = Path(render.get("file", "")).stem  # tverskoy_v1
        suffix = name.rsplit("_v", 1)
        if len(suffix) == 2 and suffix[1].isdigit():
            versions.append(int(suffix[1]))
    return (max(versions) if versions else 0) + 1


def register_render(
    registry: dict,
    item_id: str,
    name: str,
    file: str,
    data_hash: str,
    rendered_at: str,
    version: int,
    props_file: str | None = None,
    fmt: str = "vertical",
) -> dict:
    record = registry.setdefault(item_id, {"name": name, "dataHash": data_hash, "renders": []})
    record["name"] = name
    record["dataHash"] = data_hash
    if props_file:
        record["propsFile"] = props_file
    renders_list = record.setdefault("renders", [])
    # Повторная регистрация того же файла с тем же hash — не плодим дубли.
    for render in renders_list:
        if render.get("file") == file and render.get("dataHash") == data_hash:
            return record
    renders_list.append(
        {
            "file": file,
            "renderedAt": rendered_at,
            "dataHash": data_hash,
            "version": version,
            "format": fmt,
            "language": "en",
        }
    )
    return record
