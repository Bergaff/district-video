"""Пути, константы и мелкие хелперы конфигурации пайплайна."""

from __future__ import annotations

import os
from pathlib import Path

# Корень репозитория: scripts/lib/config.py -> <repo>/
REPO_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
SEED_DIR = DATA_DIR / "seed"
CATALOG_DIR = DATA_DIR / "catalog"
GEO_DIR = DATA_DIR / "geo"
PROPS_DIR = DATA_DIR / "props"
SOURCES_DIR = DATA_DIR / "sources"
OUTPUT_DIR = REPO_ROOT / "output"

DISTRICTS_CATALOG = CATALOG_DIR / "districts.json"
MICROS_CATALOG = CATALOG_DIR / "micros.json"
REGISTRY_PATH = DATA_DIR / "registry.json"

# Граница Москвы (RU-MOW, OSM relation 102269). Лежит в репозитории,
# чтобы валидация работала офлайн; можно перекачать командой:
#   python scripts/02_fetch_geometry.py --boundary
MOSCOW_BOUNDARY = SOURCES_DIR / "moscow_boundary.geojson"
MOSCOW_RELATION_ID = 102269

# Видео
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30
VIDEO_DURATION_FRAMES = 240  # 8 секунд

# Геометрия
SIMPLIFY_MIN_POINTS = 120
SIMPLIFY_MAX_POINTS = 250
MAX_POINTS_HARD_LIMIT = 250  # критерий приёмки: точки ≤ 250

# Overpass
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
OVERPASS_BATCH_SIZE = 12
OVERPASS_PAUSE_SECONDS = 2.5
OVERPASS_TIMEOUT_SECONDS = 180
OVERPASS_RETRIES = 3

# Округа Москвы (после реформы 2024 года — 12 округов)
OKRUGS = [
    "Центральный",
    "Северный",
    "Северо-Восточный",
    "Восточный",
    "Юго-Восточный",
    "Южный",
    "Юго-Западный",
    "Западный",
    "Северо-Западный",
    "Зеленоградский",
    "Новомосковский",
    "Троицкий",
]

CATALOG_STATUSES = ["pending", "geometry_ok", "rendered", "skipped"]


def env(name: str, default: str | None = None) -> str | None:
    """Читает переменную окружения с фолбэком."""
    return os.environ.get(name, default)


def ensure_dirs() -> None:
    """Создаёт рабочие каталоги, если их нет."""
    for path in (CATALOG_DIR, GEO_DIR, PROPS_DIR, RAW_DIR, SEED_DIR, SOURCES_DIR, OUTPUT_DIR):
        path.mkdir(parents=True, exist_ok=True)
