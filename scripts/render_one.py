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

from lib import catalog, config, props as propslib, registry, runlog

PY = sys.executable
SCRIPTS = Path(__file__).resolve().parent
REMOTION_DIR = config.REPO_ROOT / "remotion"


def npm_bin(name: str) -> str:
    """npm/npx на Windows — это .cmd; subprocess без shell их не запускает."""
    candidates = [f"{name}.cmd", name] if sys.platform == "win32" else [name]
    for candidate in candidates:
        found = shutil.which(candidate)
        if found:
            return found
    raise SystemExit(
        f"{name} не найден. Установите Node.js 20 LTS (https://nodejs.org) "
        "или запустите windows\\setup.bat"
    )


def run(cmd: list[str], cwd: Path, check: bool = True, env: dict | None = None) -> int:
    code = runlog.stream_run(cmd, cwd=cwd, env=runlog.child_env(env), check=False)
    if check and code != 0:
        runlog.echo("")
        runlog.echo("Возможные причины: нет Node.js 20+, не скачан Chromium (windows\\setup.bat)")
        runlog.echo(f"Лог: {runlog.current_log()}")
        raise SystemExit(f"команда завершилась с кодом {code}")
    return code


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
    parser.add_argument("--restore-missing", action="store_true", help="восстановить MP4 из реестра, если его нет на диске")
    parser.add_argument("--commit", action="store_true", help="git-коммит registry и каталога")
    parser.add_argument("--skip-fetch", action="store_true", help="не ходить в OSM, если геометрия уже есть")
    parser.add_argument(
        "--format",
        dest="fmt",
        default="vertical",
        choices=["vertical", "map", "phone", "both"],
        help="vertical или map (1080×1920), phone (1920×1080) или both",
    )
    args = parser.parse_args()

    config.ensure_dirs()
    try:
        code = _main(args)
    except SystemExit as exc:
        # SystemExit из шагов — это ошибка, но лог всё равно должен закрыться
        code = exc.code if isinstance(exc.code, int) else 1
        if isinstance(exc.code, str):
            runlog.echo(f"! {exc.code}")
    except KeyboardInterrupt:
        runlog.echo("! прервано пользователем (Ctrl+C)")
        code = 130
    except Exception as exc:  # noqa: BLE001 — показываем причину, а не только traceback
        import traceback

        runlog.echo(traceback.format_exc())
        runlog.echo(f"! непредвиденная ошибка: {exc}")
        code = 1
    return runlog.finish(code)


def _main(args: argparse.Namespace) -> int:
    item = resolve_item(args.id)
    item_id = item["id"]
    log = runlog.start_log(f"render_{item.get('slug') or item_id}")
    runlog.rule(f"Рендер: {item['name']} ({item_id})")
    runlog.echo(f"Лог: {log}")
    runlog.echo(f"Объект: {item_id} — {item['name']} ({item.get('okrug') or item.get('category')})")

    if item["category"] == "excluded":
        raise SystemExit("Объект исключён правилами каталога")
    if item["category"] == "point" and args.fmt in ("both", "phone"):
        raise SystemExit("Для точек доступна только вертикальная подпись")
    category = "district" if item["category"] == "district" else "micros"
    geo_file = catalog.geo_path(item_id)

    if not geo_file.exists() and not args.skip_fetch:
        runlog.rule("Шаг 1: геометрия из OSM")
        run([PY, str(SCRIPTS / "02_fetch_geometry.py"), "--category", category, "--only", item_id], cwd=config.REPO_ROOT)
    runlog.rule("Шаг 2: валидация")
    run([PY, str(SCRIPTS / "03_validate_geometry.py"), "--category", category, "--only", item_id], cwd=config.REPO_ROOT)

    item = resolve_item(item_id)
    if item.get("status") not in ("geometry_ok", "rendered"):
        raise SystemExit(f"{item_id}: статус {item.get('status')} ({item.get('statusReason')}) — рендер невозможен")

    runlog.rule("Шаг 3: props")
    props_rc = subprocess.run(
        [PY, str(SCRIPTS / "04_prepare_props.py"), "--id", item_id],
        cwd=config.REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    runlog.echo((props_rc.stdout or "").strip())
    if props_rc.returncode != 0:
        runlog.echo((props_rc.stderr or "").strip())
        raise SystemExit("props не собраны")

    props = propslib.load_props(item_id)
    data_hash = propslib.compute_hash(props)

    formats = ["vertical", "phone"] if args.fmt == "both" else [args.fmt]
    results = []
    for fmt in formats:
        results.append(render_format(item, data_hash, fmt, args))
    return 0 if all(results) else 1


def render_format(item: dict, data_hash: str, fmt: str, args: argparse.Namespace) -> bool:
    """Рендер одного формата: выбор версии, запуск Remotion, запись в реестр."""
    item_id = item["id"]
    spec = propslib.FORMATS[fmt]
    reg = registry.load()

    # Версия файла привязана к данным, а не к числу запусков:
    # * этот dataHash уже рендерился → перезаписываем тот же {slug}_v{n}.mp4
    #   (нужно после правок самого шаблона видео);
    # * данных ещё не было → v1; новые данные → следующая свободная версия.
    same_hash = [
        r
        for r in registry.renders(reg, item_id)
        if r.get("dataHash") == data_hash and r.get("format", "vertical") == fmt
    ]
    if same_hash:
        version = max(int(r.get("version") or 1) for r in same_hash)
        action = "перезаписываю тот же файл"
    else:
        version = registry.next_version(reg, item_id, fmt)
        action = "новая версия"

    output_file = propslib.output_path(item["slug"], version, fmt)
    runlog.echo(f"{spec['label']}: v{version} ({action}) → {propslib.rel(output_file)}")

    if same_hash and not args.force and not (args.restore_missing and not output_file.exists()):
        runlog.echo(f"skip: no changes — {item_id} ({fmt}) уже отрендерен с hash {data_hash} (v{version})")
        runlog.echo("Нужен принудительный рендер (например, поправили шаблон): --force")
        return True

    if output_file.exists() and not args.force:
        runlog.echo(f"Файл уже существует: {propslib.rel(output_file)} — используйте --force для перезаписи")
        return True

    if not (REMOTION_DIR / "node_modules").exists():
        runlog.echo("node_modules отсутствует — устанавливаю зависимости Remotion…")
        run([npm_bin("npm"), "install", "--no-audit", "--no-fund"], cwd=REMOTION_DIR)

    out_rel = f"../output/{output_file.name}"
    cmd = [
        npm_bin("npx"),
        "remotion",
        "render",
        "src/index.ts",
        spec["composition"],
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
        [
            PY,
            str(SCRIPTS / "05_register_render.py"),
            "--id",
            item_id,
            "--file",
            str(output_file),
            "--format",
            fmt,
            "--version",
            str(version),
        ]
        + (["--commit"] if args.commit else []),
        cwd=config.REPO_ROOT,
    )
    caption = output_file.with_suffix(".txt")
    if not caption.exists():
        caption.write_text(f"{item['name']} · Москва\n© OpenStreetMap contributors "
                           "https://www.openstreetmap.org/copyright", encoding="utf-8")
    runlog.echo(f"Готово: {propslib.rel(output_file)}")
    return True


if __name__ == "__main__":
    raise SystemExit(main())
