"""props-пайплайн: сборка props для Remotion, dataHash, версии файлов.

dataHash — sha1 от нормализованного JSON props (сортировка ключей,
без служебных полей). Он же попадает в props.meta.dataHash и в реестр.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from . import config
from .jsonio import read_json, write_json_compact, rel

# Служебные поля, которые не влияют на контент видео
_HASH_EXCLUDE = {"meta"}


def normalized_for_hash(props: dict) -> dict:
    payload = {k: v for k, v in props.items() if k not in _HASH_EXCLUDE}
    return payload


def compute_hash(props: dict) -> str:
    payload = normalized_for_hash(props)
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha1:" + hashlib.sha1(raw.encode("utf-8")).hexdigest()


def load_props(item_id: str) -> dict | None:
    return read_json(config.PROPS_DIR / f"{item_id}.json", default=None)


def save_props(item_id: str, props: dict) -> Path:
    props = dict(props)
    props["meta"] = {
        "dataHash": compute_hash(props),
        "version": 1,
        "generatedAt": _now(),
        "width": config.VIDEO_WIDTH,
        "height": config.VIDEO_HEIGHT,
        "fps": config.VIDEO_FPS,
        "durationInFrames": config.VIDEO_DURATION_FRAMES,
    }
    path = config.PROPS_DIR / f"{item_id}.json"
    write_json_compact(path, props)
    return path


def props_hash_from_file(item_id: str) -> str | None:
    props = load_props(item_id)
    if not props:
        return None
    return compute_hash(props)


def next_props_version(item_id: str, registry: dict | None = None) -> int:
    """Версия props-файла: 1, если файла нет; иначе версия из meta."""
    props = load_props(item_id) or {}
    return int((props.get("meta") or {}).get("version", 1))


def path(item_id: str) -> Path:
    return config.PROPS_DIR / f"{item_id}.json"


# Форматы видео. Ключ — то, что попадает в имя файла и в реестр.
FORMATS = {
    "vertical": {"composition": "DistrictAd", "suffix": "", "label": "вертикальный 1080×1920"},
    "phone": {"composition": "DistrictPhone", "suffix": "_phone", "label": "горизонтальный 1920×1080"},
    "map": {"composition": "DistrictMap", "suffix": "_map", "label": "карта 1080×1920"},
}


def output_name(slug: str, version: int, fmt: str = "vertical") -> str:
    """`tverskoy_v1.mp4` для вертикали, `tverskoy_phone_v1.mp4` для горизонтали."""
    suffix = FORMATS.get(fmt, FORMATS["vertical"])["suffix"]
    return f"{slug}{suffix}_v{version}.mp4"


def output_path(slug: str, version: int, fmt: str = "vertical") -> Path:
    return config.OUTPUT_DIR / output_name(slug, version, fmt)


def _now() -> str:
    from .catalog import now_iso

    return now_iso()


def props_relative(item_id: str) -> str:
    return rel(config.PROPS_DIR / f"{item_id}.json")


def describe(props: dict) -> dict[str, Any]:
    """Короткая сводка props — для логов CLI."""
    return {
        "district": props.get("district", {}).get("name"),
        "points": len(props.get("district", {}).get("polygon", [])),
        "categories": len(props.get("categories", [])),
        "dataHash": (props.get("meta") or {}).get("dataHash"),
    }
