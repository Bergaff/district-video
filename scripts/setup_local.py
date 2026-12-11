#!/usr/bin/env python3
"""Локальная установка: все зависимости и браузер остаются в папке проекта.

Куда что кладётся (ничего не пишется в AppData/Program Files):

| Что                     | Куда                                  |
| ----------------------- | ------------------------------------- |
| Python-пакеты           | `.venv/`                              |
| Node-пакеты (Remotion)  | `remotion/node_modules/`              |
| Chromium для рендера    | `remotion/node_modules/.remotion/`    |
| npm/npx кэш             | `.npm-cache/`                         |
| pip кэш                 | `.cache/pip/`                         |
| логи                    | `logs/`                               |

Повторный запуск безопасен: уже установленное не переустанавливается.

Использование:
    python scripts/setup_local.py              # всё
    python scripts/setup_local.py --step pip   # только python-пакеты
    python scripts/setup_local.py --step node  # только npm + Chromium
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import sysconfig
import venv
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import runlog  # noqa: E402

ROOT = runlog.repo_root()
VENV_DIR = ROOT / ".venv"
REMOTION_DIR = ROOT / "remotion"
NPM_CACHE = ROOT / ".npm-cache"
PIP_CACHE = ROOT / ".cache" / "pip"


def venv_python() -> Path:
    if sys.platform == "win32":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def ensure_venv(force: bool = False) -> Path:
    """.venv внутри проекта; на Windows у него своя копия python.exe."""
    python = venv_python()
    if python.exists() and not force:
        runlog.echo(f".venv уже есть: {python}")
        return python

    if force and VENV_DIR.exists():
        runlog.echo("пересоздаю .venv…")
        shutil.rmtree(VENV_DIR, ignore_errors=True)

    runlog.echo(f"создаю виртуальное окружение в {VENV_DIR}")
    builder = venv.EnvBuilder(with_pip=True, clear=False, symlinks=(sys.platform != "win32"))
    builder.create(str(VENV_DIR))
    if not python.exists():
        raise SystemExit(f"не удалось создать .venv (нет {python})")
    return python


def pip_install(force_venv: bool = False) -> int:
    python = ensure_venv(force=force_venv)
    requirements = ROOT / "requirements.txt"
    PIP_CACHE.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PIP_CACHE_DIR"] = str(PIP_CACHE)
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    # --no-warn-script-location: скрипты падают в .venv/Scripts, это нормально
    code = runlog.stream_run(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "--upgrade",
            "--no-warn-script-location",
            "-r",
            str(requirements),
        ],
        cwd=ROOT,
        env=env,
    )
    if code == 0:
        runlog.stream_run([str(python), "-c", "import requests, shapely; print('requests', requests.__version__, '| shapely', shapely.__version__)"], cwd=ROOT, env=env)
    return code


def find_npm() -> str | None:
    for name in ("npm.cmd", "npm"):
        found = shutil.which(name)
        if found:
            return found
    return None


def node_install() -> int:
    npm = find_npm()
    if not npm:
        runlog.echo("! npm не найден. Установите Node.js 20 LTS: https://nodejs.org")
        return 1

    NPM_CACHE.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["npm_config_cache"] = str(NPM_CACHE)
    env["npm_config_fund"] = "false"
    env["npm_config_audit"] = "false"
    env["npm_config_update_notifier"] = "false"

    if not (REMOTION_DIR / "node_modules").exists():
        code = runlog.stream_run([npm, "install", "--no-audit", "--no-fund"], cwd=REMOTION_DIR, env=env)
        if code != 0:
            return code
    else:
        runlog.echo("remotion/node_modules уже есть — пропускаю npm install")
        runlog.echo("  (переустановить: удалите remotion\\node_modules или запустите с --force)")

    # Chromium: Remotion кладёт его в remotion/node_modules/.remotion
    npx = Path(npm).with_name("npx.cmd") if sys.platform == "win32" else Path(npm).with_name("npx")
    if not npx.exists():
        found = shutil.which("npx.cmd") or shutil.which("npx")
        npx = Path(found) if found else Path("npx")
    runlog.echo("")
    runlog.echo("Скачиваю Chromium для Remotion (~150 МБ, один раз, в remotion/node_modules/.remotion)")
    code = runlog.stream_run([str(npx), "remotion", "browser", "ensure"], cwd=REMOTION_DIR, env=env)
    if code == 0:
        target = REMOTION_DIR / "node_modules" / ".remotion"
        runlog.echo(f"Chromium готов: {target if target.exists() else '(кэш Remotion)'}")
    return code


def print_where() -> None:
    runlog.rule("Где что лежит")
    runlog.echo(f"папка проекта   {ROOT}")
    runlog.echo(f"python-пакеты   {VENV_DIR}")
    runlog.echo(f"node-пакеты     {REMOTION_DIR / 'node_modules'}")
    runlog.echo(f"chromium        {REMOTION_DIR / 'node_modules' / '.remotion'}")
    runlog.echo(f"npm-кэш         {NPM_CACHE}")
    runlog.echo(f"pip-кэш         {PIP_CACHE}")
    runlog.echo(f"логи            {runlog.logs_dir()}")
    runlog.echo("")
    runlog.echo(f"python 3.11: {sysconfig.get_python_version()} | схема: {sysconfig.get_path('purelib')}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Установка зависимостей внутри папки проекта")
    parser.add_argument("--step", choices=["all", "pip", "node", "paths"], default="all")
    parser.add_argument("--force", action="store_true", help="пересоздать .venv / переустановить node-модули")
    args = parser.parse_args()

    log = runlog.start_log("setup_local")
    runlog.rule("Установка в папку проекта")
    runlog.echo(f"Всё ставится внутрь: {ROOT}")
    runlog.echo(f"Лог: {log}")

    code = 0
    try:
        if args.step in ("all", "pip"):
            runlog.rule("1/2 Python-зависимости → .venv")
            code = pip_install(force_venv=args.force)
        if code == 0 and args.step in ("all", "node"):
            runlog.rule("2/2 Node-зависимости и Chromium → remotion/node_modules")
            code = node_install()
    except SystemExit as exc:  # ошибки установки venv
        runlog.echo(f"! {exc}")
        code = 1
    except KeyboardInterrupt:
        runlog.echo("! прервано пользователем")
        code = 130

    print_where()
    return runlog.finish(code)


if __name__ == "__main__":
    raise SystemExit(main())
