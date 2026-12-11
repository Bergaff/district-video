"""Чтение/запись JSON с детерминированной сериализацией.

Детерминированность важна: dataHash считается от нормализованного JSON,
а реестр рендеров должен стабильно диффиться в git.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def read_json(path: Path, default: Any = None) -> Any:
    path = Path(path)
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def dumps(data: Any) -> str:
    """Стабильная сериализация: сортировка ключей, кириллица как есть."""
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write_json(path: Path, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(dumps(data), encoding="utf-8")
    tmp.replace(path)


def write_json_compact(path: Path, data: Any) -> None:
    """Компактная запись для больших файлов (geo/props)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


def rel(path: Path) -> str:
    """Путь относительно корня репозитория — так пишем в реестр."""
    from .config import REPO_ROOT

    try:
        return str(Path(path).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)
