#!/usr/bin/env python3
"""Пакетный рендер всех районов на своём компьютере.

Запускает по очереди: геометрию (02) → валидацию (03) → props (04) →
Remotion → реестр (05), пропуская всё, что уже сделано.

Особенности:
* продолжает с того же места после Ctrl+C — прогресс хранится в реестре;
* пишет сводку в `logs/render_all_<дата>.log` и `logs/render_all_report.txt`;
* умеет работать по округу (`--okrug Центральный`) и порциями (`--limit 10`);
* аккуратно относится к сети: между районами пауза, при пачке ошибок
  подряд останавливается, чтобы не долбить OSM.

Использование:
    python scripts/render_all.py --dry-run          # показать план
    python scripts/render_all.py --limit 5          # первые 5 районов (проверка)
    python scripts/render_all.py --okrug Центральный
    python scripts/render_all.py                    # все 132
    python scripts/render_all.py --resume           # то же, что и без флагов
    python scripts/render_all.py --skip-fetch       # без сети, только из data/geo
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import catalog, config, props as propslib, registry, runlog  # noqa: E402

PY = sys.executable
SCRIPTS = Path(__file__).resolve().parent


def load_items() -> tuple[list[dict], Path]:
    data = catalog.read_catalog(config.DISTRICTS_CATALOG)
    return data["items"], config.DISTRICTS_CATALOG


def done_items(reg: dict, fmt: str = "vertical") -> set[str]:
    """Кто уже отрендерен в нужном формате и имеет props-файл.

    Проверяем именно формат: район с вертикалью, но без горизонтали,
    должен попасть в очередь для `--format phone`.
    """
    from importlib import import_module

    prepare = import_module("04_prepare_props")
    stub = prepare.load_stub()
    done: set[str] = set()
    for item in load_items()[0]:
        key = item["id"]
        if key not in reg or not propslib.path(key).exists():
            continue
        try:
            digest = propslib.compute_hash(prepare.build_props(item, stub))
        except (FileNotFoundError, ValueError):
            continue
        if any(registry.matches_video(r, digest, fmt) for r in registry.renders(reg, key)):
            done.add(key)
    return done


def select(items: list[dict], args: argparse.Namespace, done: set[str]) -> list[dict]:
    chosen = []
    for item in items:
        if item.get("category") == "excluded":
            continue
        if args.okrug and item.get("okrug") != args.okrug:
            continue
        if not args.redo and item["id"] in done:
            continue
        if args.only and item["id"] not in args.only and item.get("name") not in args.only:
            continue
        chosen.append(item)
    return chosen


def fmt_duration(seconds: float) -> str:
    if seconds < 1:
        return "—"
    return str(timedelta(seconds=int(seconds)))


FMT_LABELS = {
    "vertical": "вертикальный 1080×1920",
    "map": "карта 1080×1920",
    "phone": "горизонтальный 1920×1080",
    "both": "оба формата",
}

_NOISE = (
    "Итог:",
    "Завершено:",
    "Полный лог:",
    "─",
    "=",
    "$",
    "↳ код",
    "Лог:",
)


def extract_error(output: str) -> str:
    """Достаёт из вывода самую полезную строку про причину ошибки.

    В конце вывода лежат служебные строки («Итог: ОШИБКА», «Завершено: …»),
    они ничего не объясняют. Ищем либо строку с «!», либо последнюю
    содержательную до служебного блока.
    """
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    # 1) явные сообщения об ошибке
    for line in reversed(lines):
        if line.startswith("!") and not any(noise in line for noise in _NOISE):
            return line.lstrip("! ").strip()
    # 2) SystemExit / исключения
    for line in reversed(lines):
        if line.startswith(("SystemExit", "Traceback", "Ошибка:", "ОШИБКА")):
            return line
    # 3) последняя содержательная строка до служебного хвоста
    for line in reversed(lines):
        if any(noise in line for noise in _NOISE):
            continue
        return line
    return ""


def render_one(item: dict, args: argparse.Namespace) -> tuple[bool, str]:
    """Один район через render_one.py. Возвращает (успех, короткий статус)."""
    cmd = [PY, str(SCRIPTS / "render_one.py"), "--id", item["id"]]
    if args.skip_fetch:
        cmd.append("--skip-fetch")
    if args.force:
        cmd.append("--force")
    cmd += ["--format", args.fmt]

    started = time.time()
    result = subprocess.run(
        cmd,
        cwd=config.REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    took = time.time() - started
    output = (result.stdout or "") + (result.stderr or "")
    runlog.echo(output.rstrip())

    if result.returncode != 0:
        reason = extract_error(output) or f"код {result.returncode}"
        return False, f"{reason[:160]} ({took:.0f} с)"

    if "skip: no changes" in output:
        return True, f"пропуск, данные не менялись ({took:.0f} с)"
    return True, f"готово ({took:.0f} с)"


def main() -> int:
    parser = argparse.ArgumentParser(description="Пакетный рендер районов")
    parser.add_argument("--limit", type=int, default=0, help="сделать не больше N районов")
    parser.add_argument("--okrug", help="только один округ")
    parser.add_argument("--only", nargs="*", help="конкретные ID или имена")
    parser.add_argument("--redo", action="store_true", help="включая уже отрендеренные")
    parser.add_argument("--force", action="store_true", help="перезаписать файлы версий")
    parser.add_argument("--skip-fetch", action="store_true", help="не ходить в OSM")
    parser.add_argument("--dry-run", action="store_true", help="только план, без рендера")
    parser.add_argument("--pause", type=float, default=1.5, help="пауза между районами, сек")
    parser.add_argument("--max-errors", type=int, default=5, help="остановиться после N ошибок подряд")
    parser.add_argument(
        "--format",
        dest="fmt",
        default="vertical",
        choices=[*propslib.FORMATS, "both"],
        help="какой формат рендерить: vertical, map, phone (горизонтальный) или both",
    )
    args = parser.parse_args()

    log = runlog.start_log("render_all")
    runlog.rule("Пакетный рендер районов")
    runlog.echo(f"Лог: {log}")

    items, _ = load_items()
    reg = registry.load()
    done = done_items(reg, args.fmt if args.fmt != "both" else "vertical")
    if args.fmt == "both":
        done &= done_items(reg, "phone")
    queue = select(items, args, done)
    if args.limit:
        queue = queue[: args.limit]

    runlog.echo(
        f"Формат: {FMT_LABELS.get(args.fmt, args.fmt)} · всего в каталоге: {len(items)}, "
        f"уже отрендерено: {len(done)}, в очереди: {len(queue)}"
    )
    if args.okrug:
        runlog.echo(f"Округ: {args.okrug}")

    if not queue:
        runlog.echo("Нечего делать — всё уже отрендерено.")
        runlog.echo("Перерендерить заново: --redo (и --force, если файл версии уже есть).")
        return runlog.finish(0)

    if args.dry_run:
        runlog.rule("План", "·")
        for index, item in enumerate(queue, 1):
            runlog.echo(f"{index:3d}. {item['name']:<28} {item['id']:<14} {item.get('okrug') or '—'}")
        runlog.echo("")
        runlog.echo(f"Итого: {len(queue)} районов. Оценка времени: ~{len(queue) * 1.2:.0f} мин (по ~70 с на район).")
        return runlog.finish(0)

    ok = failed = 0
    errors_in_row = 0
    failures: list[tuple[str, str]] = []
    started_at = time.time()
    report = runlog.logs_dir() / "render_all_report.txt"

    for index, item in enumerate(queue, 1):
        percent = index / len(queue) * 100
        elapsed = time.time() - started_at
        eta = (elapsed / (index - 1)) if index > 1 else 0
        runlog.rule(f"[{index}/{len(queue)} · {percent:.0f}%] {item['name']} ({item['id']})")
        if eta:
            left = eta * (len(queue) - index + 1)
            runlog.echo(f"прошло {fmt_duration(elapsed)}, осталось примерно {fmt_duration(left)}")

        try:
            success, status = render_one(item, args)
        except KeyboardInterrupt:
            runlog.echo("")
            runlog.echo("! остановлено пользователем. Прогресс сохранён: запустите снова —")
            runlog.echo("  уже отрендеренные районы будут пропущены.")
            return runlog.finish(130)

        if success:
            ok += 1
            errors_in_row = 0
            runlog.echo(f"  ✓ {status}")
        else:
            failed += 1
            errors_in_row += 1
            failures.append((item["name"], status))
            runlog.echo(f"  ✗ {status}")

        with report.open("a", encoding="utf-8") as handle:
            handle.write(f"{datetime.now():%H:%M:%S}\t{item['id']}\t{item['name']}\t{'ok' if success else 'FAIL'}\t{status}\n")

        if index < len(queue):
            time.sleep(args.pause)

        if errors_in_row >= args.max_errors:
            runlog.echo("")
            runlog.echo(f"! {errors_in_row} ошибок подряд — останавливаюсь.")
            runlog.echo("  Проверьте logs/ и запустите снова, когда причина устранена.")
            break

    runlog.rule("Итог пакетного рендера", "=")
    runlog.echo(f"успешно: {ok}, с ошибкой: {failed}, всего в очереди: {len(queue)}")
    runlog.echo(f"время: {fmt_duration(time.time() - started_at)}")
    if failures:
        runlog.echo("")
        runlog.echo("Не получилось:")
        for name, reason in failures:
            runlog.echo(f"  - {name}: {reason}")
    runlog.echo("")
    runlog.echo(f"Сводка: {report}")
    rendered = len(registry.load())
    runlog.echo(f"В реестре всего отрендеренных районов: {rendered}")
    return runlog.finish(0 if failed == 0 else 1)


if __name__ == "__main__":
    raise SystemExit(main())
