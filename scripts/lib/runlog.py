"""Консоль + файл: единое логирование для всех скриптов и батников.

Зачем: в Windows окно .bat закрывается мгновенно, и любую ошибку не видно.
Поэтому каждый прогон дублируется в `logs/<имя>_<дата>.log`, а `pause`
в батнике оставляет окно открытым.

Модуль сознательно только на стандартной библиотеке: его импортируют и
системный Python (до создания .venv), и Python из .venv.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Переменная окружения, чтобы вложенные процессы писали в тот же файл.
ENV_LOG = "PYRUN_LOG"

_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_SPLIT_BYTES = re.compile(rb"[\r\n]+")


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def logs_dir() -> Path:
    path = repo_root() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def current_log() -> Path | None:
    value = os.environ.get(ENV_LOG)
    return Path(value) if value else None


def _decode(chunk: bytes) -> str:
    """Node/npm пишут UTF-8, старые утилиты Windows — cp1251."""
    try:
        return chunk.decode("utf-8")
    except UnicodeDecodeError:
        return chunk.decode("cp1251", errors="replace")


_PROGRESS = re.compile(r"^(Rendered|Encoded|Bundling|Encoding)\b")
_last_progress: dict[str, str] = {}


def _write_log(text: str) -> None:
    path = current_log()
    if path is None:
        return
    with path.open("a", encoding="utf-8") as handle:
        handle.write(text + "\n")


def echo(text: str = "") -> None:
    """Печать в консоль и в лог. Никогда не падает из-за кодировки."""
    clean = _ANSI.sub("", text)
    try:
        print(clean, flush=True)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "utf-8"
        print(clean.encode(enc, errors="replace").decode(enc, errors="replace"), flush=True)
    _write_log(clean)


def rule(title: str, char: str = "─") -> None:
    echo(char * 68)
    echo(title)
    echo(char * 68)


def start_log(name: str) -> Path:
    """Создаёт файл лога и запоминает его в окружении (для вложенных процессов)."""
    safe = re.sub(r"[^\w\-]+", "_", name) or "run"
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = logs_dir() / f"{safe}_{stamp}.log"
    path.write_text(
        "\n".join(
            [
                "=" * 68,
                f"Лог: {path}",
                f"Начало: {datetime.now():%Y-%m-%d %H:%M:%S}",
                f"Папка: {os.getcwd()}",
                f"Python: {sys.version.split()[0]} ({sys.executable})",
                f"Платформа: {sys.platform}",
                "=" * 68,
                "",
            ]
        ),
        encoding="utf-8",
    )
    os.environ[ENV_LOG] = str(path)
    return path


def child_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Окружение для дочерних процессов: UTF-8 и тот же файл лога."""
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    if current_log():
        env[ENV_LOG] = str(current_log())
    if extra:
        env.update(extra)
    return env


def stream_run(
    cmd: list[str],
    cwd: Path | str | None = None,
    env: dict[str, str] | None = None,
    check: bool = False,
) -> int:
    """Запускает команду, построчно дублируя вывод в консоль и лог.

    Вывод читается кусками и режется по \\r и \\n: у Remotion прогресс-бар
    перерисовывается через \\r, и без этого лог превратился бы в одну строку.
    """
    echo("$ " + " ".join(str(c) for c in cmd))
    started = time.time()
    try:
        proc = subprocess.Popen(
            [str(c) for c in cmd],
            cwd=str(cwd) if cwd else None,
            env=env or child_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
        )
    except OSError as exc:
        echo(f"! не удалось запустить команду: {exc}")
        if check:
            raise
        return 127

    assert proc.stdout is not None
    buffer: bytes = b""
    last_progress = ""
    while True:
        chunk = proc.stdout.read(4096)
        if not chunk:
            break
        buffer += chunk
        parts = _SPLIT_BYTES.split(buffer)
        buffer = parts.pop()
        for part in parts:
            line = _decode(part).rstrip()
            if not line:
                continue
            # «Rendered 231/240…» приходит на каждый кадр — в лог оставляем
            # каждое 20-е обновление, чтобы файл оставался читаемым.
            if _PROGRESS.match(line):
                progress = re.sub(r"[\d]+/", "N/", line)
                progress = re.sub(r"time remaining.*", "", progress)
                key = progress.strip()
                if key == last_progress:
                    continue
                last_progress = key
                _last_progress[progress] = _last_progress.get(progress, 0) + 1
                if _last_progress[progress] % 20 != 0:
                    continue
            echo(line)
    tail = _decode(buffer).strip()
    if tail:
        echo(tail)

    code = proc.wait()
    echo(f"↳ код {code}, {time.time() - started:.1f} с")
    if check and code != 0:
        raise SystemExit(f"команда завершилась с кодом {code}")
    return code


def finish(code: int) -> int:
    """Итог прогона + путь к логу."""
    path = current_log()
    echo("")
    rule(f"Итог: {'успешно' if code == 0 else f'ОШИБКА (код {code})'}")
    if path:
        echo(f"Полный лог: {path}")
        if code != 0:
            echo("Пришлите этот файл, если нужна помощь.")
    echo(f"Завершено: {datetime.now():%Y-%m-%d %H:%M:%S}")
    return code
