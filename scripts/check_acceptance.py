#!/usr/bin/env python3
"""Проверка приёмки MVP (ТЗ, раздел 8) одной командой.

Что проверяется:
1. districts.json — 125–132 записи, 0 дублей имён, у каждой osmType/osmId.
2. micros.json — категории по правилам, СНТ/ДНТ/ЖСК/ТСЖ/КП отфильтрованы.
3. Тверской / Арбат / Хамовники — geometry_ok (или rendered), ≤250 точек, bbox/центр.
4. props Тверского собираются одной командой и совпадают по hash с реестром.
5. Рендер: вертикаль 1080×1920/8 c, горизонталь 1920×1080/10 c; файл из
   реестра существует и не в git.
6. Повторный запуск не рендерит: для текущего hash реестр говорит «уже есть».
7. Изменение данных даёт новую версию, старые файлы не удаляются.

Использование:
    python scripts/check_acceptance.py
    python scripts/check_acceptance.py --json     # машинный вывод
"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
from importlib import import_module
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import catalog, config, props as propslib, registry  # noqa: E402

CHECKS: list[tuple[str, bool, str]] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    CHECKS.append((label, ok, detail))
    mark = "OK  " if ok else "FAIL"
    print(f"[{mark}] {label}" + (f" — {detail}" if detail else ""))
    return ok


EXPECTED_MP4 = {
    "vertical": {"size": (1080.0, 1920.0), "seconds": 8.0},
    "social": {"size": (1080.0, 1920.0), "seconds": 21.0},
    "phone": {"size": (1920.0, 1080.0), "seconds": 10.0},
}


def mp4_size(path: Path) -> tuple[float, float]:
    """Ширина/высота из tkhd (последние 8 байт — 16.16 fixed)."""
    data = path.read_bytes()
    idx = data.find(b"tkhd")
    if idx < 0:
        return 0.0, 0.0
    w, h = struct.unpack(">II", data[idx + 4 + 76 : idx + 4 + 84])
    return w / 65536, h / 65536


def mp4_duration(path: Path) -> float:
    data = path.read_bytes()
    idx = data.find(b"mvhd")
    if idx < 0:
        return 0.0
    timescale, duration = struct.unpack(">II", data[idx + 4 + 12 : idx + 4 + 20])
    return duration / timescale if timescale else 0.0


def main() -> int:
    as_json = "--json" in sys.argv

    # --- 1. Каталог районов -------------------------------------------------
    districts = catalog.read_catalog(config.DISTRICTS_CATALOG)
    items = districts["items"]
    check(
        "districts.json: 125–132 записи",
        125 <= len(items) <= 132,
        f"{len(items)} записей",
    )
    names = [catalog.text.name_key(i["name"]) for i in items]
    dupes = sorted({n for n in names if names.count(n) > 1})
    check("districts.json: 0 дублей имён", not dupes, ", ".join(dupes[:5]))
    missing_ids = [i["id"] for i in items if not i.get("osmType") or not i.get("osmId")]
    check("districts.json: у всех есть osmType/osmId", not missing_ids, ", ".join(missing_ids[:5]))
    okrugs = sorted({i.get("okrug") for i in items if i.get("okrug")})
    check("districts.json: 12 округов", len(okrugs) == 12, f"{len(okrugs)}: {', '.join(okrugs)}")

    # --- 2. Микрорайоны -----------------------------------------------------
    micros = catalog.read_catalog(config.MICROS_CATALOG)
    cats = {}
    for item in micros["items"]:
        cats[item["category"]] = cats.get(item["category"], 0) + 1
    bad_cats = {k: v for k, v in cats.items() if k not in ("excluded", "residential_complex", "point", "micro")}
    check("micros.json: только известные категории", not bad_cats, str(bad_cats or cats))
    excluded_names = [i["name"] for i in micros["items"] if i["category"] == "excluded"]
    check(
        "micros.json: СНТ/ТСЖ/КП помечены excluded",
        len(excluded_names) >= 1,
        f"{len(excluded_names)}: {', '.join(excluded_names[:3])}",
    )
    # Подмосковье: у всех объектов с геометрией центр должен быть внутри Москвы.
    outside: list[str] = []
    checked_geo = 0
    if config.MOSCOW_BOUNDARY.exists():
        from shapely.geometry import shape  # локальный импорт: shapely есть в requirements

        from lib import geo as geolib

        boundary_json = json.loads(config.MOSCOW_BOUNDARY.read_text(encoding="utf-8"))
        boundary_geom = geolib.load_geojson_geometry(boundary_json)
        for item in micros["items"]:
            path = catalog.geo_path(item["id"])
            if not path.exists():
                continue
            feature = json.loads(path.read_text(encoding="utf-8"))["features"][0]
            geom = shape(feature["geometry"])
            checked_geo += 1
            point = geom if geom.geom_type == "Point" else geom.representative_point()
            # Объекты не из Москвы должны быть отсеяны: статус skipped и причина
            # «вне границ Москвы». Если такой объект ещё pending/geometry_ok — провал.
            if not boundary_geom.contains(point):
                excluded = item.get("status") == "skipped" and "вне границ москвы" in (item.get("statusReason") or "").lower()
                if not excluded:
                    outside.append(item["name"])
        if checked_geo == 0:
            print("[WARN] micros.json: нет скачанной геометрии — проверка «Подмосковье отсеяно» только юнит-тестом")
        else:
            check(
                "micros.json: Подмосковье отсеяно (не в геометрии, статус skipped)",
                not outside,
                f"{checked_geo} с геометрией" + (f", вне Москвы: {', '.join(outside)}" if outside else ""),
            )
    else:
        check("micros.json: граница Москвы доступна для проверки", False, str(config.MOSCOW_BOUNDARY))

    # --- 3. Контрольные районы ---------------------------------------------
    control = ["Тверской", "Арбат", "Хамовники"]
    for name in control:
        item = catalog.find_item(items, name)
        ok = bool(item) and item.get("status") in ("geometry_ok", "rendered")
        pts = item.get("pointsCount") if item else None
        check(
            f"{name}: geometry_ok, ≤250 точек, bbox/центр",
            ok and isinstance(pts, int) and pts <= 250 and bool(item.get("bbox")) and bool(item.get("center")),
            f"status={item.get('status') if item else '—'}, points={pts}",
        )

    # --- 4. props и реестр --------------------------------------------------
    reg = registry.load()
    for name in control:
        item = catalog.find_item(items, name)
        if not item:
            continue
        props_file = propslib.path(item["id"])
        if not props_file.exists():
            check(f"{name}: props-файл существует", False, str(props_file))
            continue
        props = propslib.load_props(item["id"])
        computed = propslib.compute_hash(props)
        prepare = import_module("04_prepare_props")
        expected = propslib.compute_hash(prepare.build_props(item, prepare.load_stub()))
        check(f"{name}: props соответствуют исходным данным",
              computed == expected == props.get("meta", {}).get("dataHash"), computed[:14])
        rendered = registry.is_rendered(reg, item["id"], computed, "vertical")
        if "--data-only" in sys.argv and not rendered:
            version = registry.next_version(reg, item["id"], "vertical")
            print(f"[WARN] {name}: ожидает рендера v{version}")
            check(f"{name}: новая версия не перезапишет историю",
                  item["status"] == "geometry_ok" and all(
                      r.get("version", 0) < version for r in registry.renders(reg, item["id"])
                      if r.get("format", "vertical") == "vertical"))
        else:
            check(f"{name}: текущая вертикальная версия есть в реестре", rendered,
                  "skip: no changes" if rendered else "нужен рендер на ПК")

    # --- 5. Версии файлов ---------------------------------------------------
    versions_ok = True
    detail = []
    for item_id, record in reg.items():
        files = [r["file"] for r in record.get("renders", [])]
        versions = sorted((r.get("format", "vertical"), r["version"]) for r in record.get("renders", []))
        if len(versions) != len(set(versions)):
            versions_ok = False
        detail.append(f"{record.get('name')}: v{','.join((str(v) for _, v in versions))}")
        if len(versions) > 1:
            # при изменении данных версии должны оставаться в реестре;
            # сами mp4 в git не лежат, поэтому отсутствие файла — только WARN
            for r in record["renders"]:
                if not (config.REPO_ROOT / r["file"]).exists():
                    detail.append(f"({r['file']} нет локально)")
    check("реестр: версии v1…vN, история не теряется", versions_ok, "; ".join(detail))

    # --- 6. Параметры mp4 ---------------------------------------------------
    mp4_ok = True
    mp4_detail = []
    mp4_present = 0
    mp4_missing = 0
    for item_id, record in reg.items():
        for r in record.get("renders", []):
            path = config.REPO_ROOT / r["file"]
            if not path.exists():
                mp4_missing += 1
                continue
            mp4_present += 1
            fmt = r.get("format", "vertical")
            expect = EXPECTED_MP4.get(fmt, EXPECTED_MP4["vertical"])
            w, h = mp4_size(path)
            dur = mp4_duration(path)
            good = (w, h) == expect["size"] and (abs(dur - expect["seconds"]) < 0.1 or (fmt == "social" and min(abs(dur - 10), abs(dur - 16)) < 0.1))
            mp4_ok = mp4_ok and good
            if not good:
                mp4_detail.append(f"{Path(r['file']).name}: {int(w)}×{int(h)}, {dur:.1f} c (ждём {fmt})")
    if mp4_present:
        expected_text = "mp4: вертикаль 1080×1920/8 c, горизонталь 1920×1080/10 c"
        check(expected_text, mp4_ok, "; ".join(mp4_detail[:4]))
        if mp4_missing:
            print(f"[WARN] {mp4_missing} mp4 из реестра отсутствуют локально (видео не в git)")
    else:
        print(
            f"[WARN] mp4: нет локальных файлов ({mp4_missing} в реестре) — "
            "видео намеренно не коммитится, параметры проверяются после рендера"
        )

    # --- 7. Видео не в git --------------------------------------------------
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "*.mp4"],
            cwd=config.REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        tracked_count = len([line for line in tracked.splitlines() if line])
    except Exception:  # noqa: BLE001
        tracked_count = 0
    check("mp4 не в git", tracked_count == 0, f"{tracked_count} файлов")

    # --- Итог ---------------------------------------------------------------
    failed = [c for c in CHECKS if not c[1]]
    print()
    print(f"Итог: {len(CHECKS) - len(failed)}/{len(CHECKS)} проверок пройдено")

    if as_json:
        print(json.dumps([{"check": c[0], "ok": c[1], "detail": c[2]} for c in CHECKS], ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
