#!/usr/bin/env python3
"""Обёртка «запустить команду с логом» для Windows-батников.

    python scripts/logrun.py --name build_catalog -- python scripts/01_build_catalog.py

Пишет и в консоль, и в `logs/<name>_<дата>.log`, возвращает код дочерней
команды. Работает и без .venv (только стандартная библиотека), поэтому его
можно вызывать системным Python до установки зависимостей.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import runlog  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Запуск команды с логированием в logs/")
    parser.add_argument("--name", default="run", help="имя лога: logs/<name>_<дата>.log")
    parser.add_argument("--cwd", default=None, help="рабочая папка (по умолчанию корень репозитория)")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="команда после --")
    args = parser.parse_args()

    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("Использование: python scripts/logrun.py --name <имя> -- <команда ...>")
        return 2

    cwd = Path(args.cwd).resolve() if args.cwd else runlog.repo_root()
    runlog.start_log(args.name)
    runlog.rule(f"Запуск: {' '.join(command)}")
    code = runlog.stream_run(command, cwd=cwd)
    return runlog.finish(code)


if __name__ == "__main__":
    raise SystemExit(main())
