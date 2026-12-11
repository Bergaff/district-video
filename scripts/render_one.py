#!/usr/bin/env python3
"""Оркестратор «подготовить и отрендерить один район».

Шаги:
1. 02_fetch_geometry.py --only ID (если нет data/geo/ID.geojson);
2. 03_validate_geometry.py --only ID;
3. 04_prepare_props.py --id ID (печатает «skip: no changes», если props не изменились);
4. вычисляет имя {slug}_v{n}.mp4 и запускает `npx remotion render`
   с --props=data/props/ID.json и --browser-executable (из окружения REMOTION_BROWSER_EXECUTABLE, если задан);
5. 05_register_render.py --id ID --file output/... (--commit по флагу).

Если props не изменились и такой hash уже отрендерен — рендер пропускается
(дедупликация). Для принудительного рендера: --force.

Использование:
    python scripts/render_one.py --id rel_1257786
    python scripts/render_one.py --id Тверской --commit
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import catalog, config, props as propslib, registry

PY = sys.executable
SCRIPTS = Path(__file__).resolve().parent
REMOTION_DIR = config.REPO_ROOT / "remotion"


def run(cmd: list[str], cwd: Path, check: bool = True, env: dict | None = None) -> int:
    print("$", " ".join(str(c) for c in cmd))
    result = subprocess.run(cmd, cwd=cwd, env={**os.environ, **(env or {})})
    if check and result.returncode != 0:
        raise SystemExit(f"команда завершилась с кодом {result.returncode}")
    return result.returncode


def resolve_item(ident: str) -> dict:
    for path in (config.DISTRICTS_CATALOG, config.MICROS_CATALOG):
        if path.exists():
            data = catalog.read_catalog(path)
            item = catalog.find_item(data["items"], ident)
            if item:
                return item
    raise SystemExit(f"Объект не найден в каталогах: {ident}")


def remotion_browser_args() -> list[str]:
    """Позволяет использовать свой Chromium (Docker/CI/Windows)."""
    executable = os.environ.get("REMOTION_BROWSER_EXECUTABLE")
    if executable:
        return ["--browser-executable", executable]
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Подготовить и отрендерить один район")
    parser.add_argument("--id", required=True, help="ID, slug или имя района")
    parser.add_argument("--force", action="store_true", help="рендерить даже при совпадении hash")
    parser.add_argument("--commit", action="store_true", help="git-коммит registry и каталога")
    parser.add_argument("--skip-fetch", action="store_true", help="не ходить в OSM, если геометрия уже есть")
    args = parser.parse_args()

    config.ensure_dirs()
    item = resolve_item(args.id)
    item_id = item["id"]
    print(f"Объект: {item_id} — {item['name']} ({item.get('okrug') or item.get('category')})")

    geo_file = catalog.geo_path(item_id)

    if not geo_file.exists() and not args.skip_fetch:
        run([PY, str(SCRIPTS / "02_fetch_geometry.py"), "--only", item_id], cwd=config.REPO_ROOT, check=False)
    run([PY, str(SCRIPTS / "03_validate_geometry.py"), "--only", item_id], cwd=config.REPO_ROOT, check=False)

    item = resolve_item(item_id)
    if item.get("status") not in ("geometry_ok", "rendered"):
        raise SystemExit(f"{item_id}: статус {item.get('status')} ({item.get('statusReason')}) — рендер невозможен")

    print("$ 04_prepare_props.py")
    props_rc = subprocess.run([PY, str(SCRIPTS / "04_prepare_props.py"), "--id", item_id], cwd=config.REPO_ROOT, capture_output=True, text=True)
    print(props_rc.stdout.strip())
    if props_rc.returncode != 0:
        raise SystemExit("props не собраны")

    props = propslib.load_props(item_id)
    data_hash = propslib.compute_hash(props)
    reg = registry.load()
    skipped = "skip: no changes" in props_rc.stdout

    # Номер версии берём из реестра: если данных не было — v1, после нового
    # dataHash — v2 и т.д. Старые файлы не перезаписываем.
    version = registry.next_version(reg, item_id)
    output_file = propslib.output_path(item["slug"], version)
    if output_file.exists() and not args.force:
        print(f"Файл уже существует: {propslib.rel(output_file)} — используйте --force для перезаписи")
        return 0

    if skipped and registry.is_rendered(reg, item_id, data_hash) and not args.force:
        print(f"skip: no changes — {item_id} уже отрендерен с hash {data_hash}")
        return 0

    if shutil.which("npx") is None:
        raise SystemExit("npx не найден. Установите Node.js 20+ (или запустите windows\\render_one.bat)")

    if not (REMOTION_DIR / "node_modules").exists():
        print("node_modules отсутствует — устанавливаю зависимости Remotion…")
        run(["npm", "install", "--no-audit", "--no-fund"], cwd=REMOTION_DIR)

    out_rel = f"../output/{output_file.name}"
    cmd = [
        "npx",
        "remotion",
        "render",
        "src/index.ts",
        "DistrictAd",
        out_rel,
        f"--props=../data/props/{item_id}.json",
        "--codec=h264",
        "--log=info",
        *remotion_browser_args(),
    ]
    run(cmd, cwd=REMOTION_DIR)

    if not output_file.exists():
        raise SystemExit(f"Remotion не создал файл {output_file}")

    run(
        [PY, str(SCRIPTS / "05_register_render.py"), "--id", item_id, "--file", str(output_file)]
        + (["--commit"] if args.commit else []),
        cwd=config.REPO_ROOT,
    )
    print(f"Готово: {propslib.rel(output_file)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
