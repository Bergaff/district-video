#!/usr/bin/env python3
"""Задача 6 — регистрация рендера в data/registry.json.

Вызывается после успешного `npx remotion render`:
* проверяет, что mp4 существует и не пустой;
* считает версию: {slug}_v{n}.mp4, где n = max(существующие) + 1
  (старые файлы не удаляются — реестр хранит всю историю);
* дописывает запись в реестр с dataHash из props;
* ставит каталогу статус rendered.

Опция --commit делает коммит registry + каталог + props (без видео:
output/ в .gitignore).

Использование:
    python scripts/05_register_render.py --id rel_1257786 --file output/tverskoy_v1.mp4
    python scripts/05_register_render.py --id rel_1257786 --file output/tverskoy_v1.mp4 --commit
    python scripts/05_register_render.py --list
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import catalog, config, props as propslib, registry
from lib.catalog import now_iso
from lib.jsonio import rel


def find_micros_item(ident: str) -> dict | None:
    if not config.MICROS_CATALOG.exists():
        return None
    data = catalog.read_catalog(config.MICROS_CATALOG)
    return catalog.find_item(data["items"], ident)


def update_catalog_status(item_id: str, status: str, extra: dict | None = None) -> None:
    for path in (config.DISTRICTS_CATALOG, config.MICROS_CATALOG):
        if not path.exists():
            continue
        data = catalog.read_catalog(path)
        changed = False
        for item in data["items"]:
            if item["id"] == item_id:
                item["status"] = status
                if extra:
                    item.update(extra)
                changed = True
        if changed:
            catalog.write_catalog(
                path,
                data["items"],
                extra={k: v for k, v in data.items() if k not in ("items", "count", "generatedAt")},
            )


def git_commit(item_id: str, version: int, name: str) -> None:
    files = [
        "data/registry.json",
        "data/catalog/districts.json",
        "data/catalog/micros.json",
        f"data/props/{item_id}.json",
    ]
    existing = [f for f in files if (config.REPO_ROOT / f).exists()]
    message = f"render({item_id}): {name} v{version}"
    try:
        subprocess.run(["git", "add", *existing], cwd=config.REPO_ROOT, check=True)
        subprocess.run(["git", "commit", "-m", message], cwd=config.REPO_ROOT, check=True)
        print(f"git: закоммичено ({', '.join(existing)})")
    except subprocess.CalledProcessError as exc:
        print(f"git: коммит не создан ({exc})")


def main() -> int:
    parser = argparse.ArgumentParser(description="Задача 6: реестр отрендеренного")
    parser.add_argument("--id", help="ID объекта (rel_1257786)")
    parser.add_argument("--file", help="путь к mp4 (output/tverskoy_v1.mp4)")
    parser.add_argument("--version", type=int, help="версия (по умолчанию из имени файла)")
    parser.add_argument(
        "--format",
        dest="fmt",
        default=None,
        choices=["vertical", "map", "phone"],
        help="формат видео (по умолчанию — вертикальный)",
    )
    parser.add_argument("--commit", action="store_true", help="git-коммит registry и каталога (без видео)")
    parser.add_argument("--list", action="store_true", help="показать реестр")
    args = parser.parse_args()

    reg = registry.load()

    if args.list:
        if not reg:
            print("Реестр пуст")
            return 0
        for item_id, record in sorted(reg.items()):
            print(f"{item_id} — {record.get('name')} — {len(record.get('renders', []))} рендер(ов)")
            for render in record.get("renders", []):
                print(f"   v{render.get('version')}  {render.get('file')}  {render.get('renderedAt')}  {render.get('dataHash')}")
        return 0

    if not args.id or not args.file:
        parser.error("нужны --id и --file (или --list)")

    file_path = Path(args.file)
    if not file_path.is_absolute():
        file_path = config.REPO_ROOT / file_path
    if not file_path.exists() or file_path.stat().st_size < 1024:
        print(f"Файл не найден или пуст: {file_path}")
        return 1

    data = catalog.read_catalog(config.DISTRICTS_CATALOG) if config.DISTRICTS_CATALOG.exists() else {"items": []}
    item = catalog.find_item(data["items"], args.id) or find_micros_item(args.id)
    if not item:
        print(f"Объект не найден в каталоге: {args.id}")
        return 1

    props = propslib.load_props(item["id"])
    if not props:
        print(f"Нет props для {item['id']} — сначала 04_prepare_props.py")
        return 1
    data_hash = propslib.compute_hash(props)

    # Формат: из флага, иначе угадываем по имени файла (_phone)
    fmt = args.fmt or ("phone" if "_phone" in file_path.stem else "map" if "_map_v" in file_path.stem else "vertical")

    version = args.version
    if version is None:
        stem = file_path.stem  # tverskoy_v1 / tverskoy_phone_v2
        parts = stem.rsplit("_v", 1)
        version = (
            int(parts[1])
            if len(parts) == 2 and parts[1].isdigit()
            else registry.next_version(reg, item["id"], fmt)
        )

    registry.register_render(
        reg,
        item_id=item["id"],
        name=item["name"],
        file=rel(file_path),
        data_hash=data_hash,
        rendered_at=now_iso(),
        version=version,
        props_file=propslib.props_relative(item["id"]),
        fmt=fmt,
    )
    registry.save(reg)

    # lastRender — самый свежий файл, rendersByFormat — по одному на формат,
    # чтобы можно было отрендерить горизонталь, не потеряв вертикаль.
    last = {"file": rel(file_path), "version": version, "renderedAt": now_iso(), "format": fmt}
    by_format = dict(item.get("rendersByFormat") or {})
    by_format[fmt] = {"file": rel(file_path), "version": version, "dataHash": data_hash}
    update_catalog_status(item["id"], "rendered", {"lastRender": last, "rendersByFormat": by_format})

    print(f"registry: {item['id']} → {rel(file_path)} (v{version}, {fmt}, {data_hash})")
    if args.commit:
        git_commit(item["id"], version, item["name"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
