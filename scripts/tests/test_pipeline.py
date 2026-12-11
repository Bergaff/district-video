"""Тесты пайплайна (pytest или чистый python -m unittest).

Покрывают то, что проверяет ТЗ:
* нормализация названий и классификация микрорайонов;
* дедупликация каталога;
* hash props и «skip: no changes»;
* версии файлов {slug}_v{n} и реестр;
* проектцию/упрощение (лёгкая проверка геометрии).
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from lib import config, props as propslib, registry, text  # noqa: E402
from importlib import import_module  # noqa: E402

build_catalog = import_module("01_build_catalog")
validate_geometry = import_module("03_validate_geometry")


class TextTests(unittest.TestCase):
    def test_normalize_district(self):
        kind, name = text.normalize_name("Тверской район", kind="district")
        self.assertEqual(kind, "district")
        self.assertEqual(name, "Тверской")

        _, name = text.normalize_name("район Арбат", kind="district")
        self.assertEqual(name, "Арбат")

        _, name = text.normalize_name("«Ново-Переделкино»", kind="district")
        self.assertEqual(name, "Ново-Переделкино")

    def test_name_key_ignores_yo_and_case(self):
        self.assertEqual(text.name_key("Тёплый Стан"), text.name_key("теплый стан"))

    def test_slug(self):
        self.assertEqual(text.slugify("Тверской"), "tverskoy")
        self.assertEqual(text.slugify("Хорошёво-Мнёвники"), "khoroshevo-mnevniki")
        self.assertTrue(text.slugify("Орехово-Борисово Южное").isascii())


class ClassificationTests(unittest.TestCase):
    def test_excluded(self):
        for raw in ["СНТ «Речник»", "ДНТ Берёзка", "ТСЖ «Вик»", "Коттеджный посёлок", "ЖСК Маяк"]:
            self.assertEqual(build_catalog.classify_micro(raw, "relation"), "excluded", raw)

    def test_residential_complex(self):
        for raw in ["ЖК «ЗИЛАРТ»", "Жилой комплекс «Алые Паруса»", "Жилой квартал «Фили Сити»", "Апарт-отель"]:
            self.assertEqual(build_catalog.classify_micro(raw, "relation"), "residential_complex", raw)

    def test_point(self):
        self.assertEqual(build_catalog.classify_micro("Лужники", "node"), "point")

    def test_micro(self):
        self.assertEqual(build_catalog.classify_micro("9-й квартал Новых Черёмушек", "relation"), "micro")

    def test_display_name_for_rc(self):
        self.assertEqual(build_catalog.micro_display_name("Жилой комплекс «ЗИЛАРТ»", "residential_complex"), "ЗИЛАРТ")


class DedupeTests(unittest.TestCase):
    def test_prefers_relation_over_node(self):
        items = [
            {"id": "node_1", "osmType": "node", "osmId": 1, "name": "Лужники", "okrug": None},
            {"id": "rel_2", "osmType": "relation", "osmId": 2, "name": "Лужники", "okrug": "Центральный"},
        ]
        result = build_catalog.dedupe(items)
        self.assertEqual([i["id"] for i in result], ["rel_2"])


class PropsHashTests(unittest.TestCase):
    def sample(self) -> dict:
        return {
            "district": {"id": "rel_1", "name": "Тест", "polygon": [[37.5, 55.7], [37.6, 55.7], [37.6, 55.8], [37.5, 55.7]]},
            "categories": [{"name": "Еда", "count": 5, "emoji": "🍕"}],
            "review": "отзыв",
            "aiHook": "хук",
            "meta": {"dataHash": "sha1:ignored", "version": 1},
        }

    def test_hash_ignores_meta(self):
        a = self.sample()
        b = self.sample()
        b["meta"] = {"dataHash": "sha1:other", "version": 99, "generatedAt": "x"}
        self.assertEqual(propslib.compute_hash(a), propslib.compute_hash(b))

    def test_hash_changes_with_content(self):
        a = self.sample()
        b = self.sample()
        b["categories"][0]["count"] = 6
        self.assertNotEqual(propslib.compute_hash(a), propslib.compute_hash(b))


class RegistryTests(unittest.TestCase):
    def test_next_version(self):
        reg = {}
        self.assertEqual(registry.next_version(reg, "rel_1"), 1)
        registry.register_render(reg, "rel_1", "Тест", "output/test_v1.mp4", "sha1:a", "2025-01-01T00:00:00Z", 1)
        self.assertEqual(registry.next_version(reg, "rel_1"), 2)
        registry.register_render(reg, "rel_1", "Тест", "output/test_v2.mp4", "sha1:b", "2025-01-02T00:00:00Z", 2)
        self.assertEqual(registry.next_version(reg, "rel_1"), 3)

    def test_is_rendered(self):
        reg = {}
        self.assertFalse(registry.is_rendered(reg, "rel_1", "sha1:a"))
        registry.register_render(reg, "rel_1", "Тест", "output/test_v1.mp4", "sha1:a", "2025-01-01T00:00:00Z", 1)
        self.assertTrue(registry.is_rendered(reg, "rel_1", "sha1:a"))
        self.assertFalse(registry.is_rendered(reg, "rel_1", "sha1:b"))


class GeometryTests(unittest.TestCase):
    def test_validate_rings(self):
        square = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}
        self.assertEqual(validate_geometry.geo.validate_rings(square), [])
        broken = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1]]]}
        self.assertTrue(validate_geometry.geo.validate_rings(broken))

    def test_simplify_target(self):
        import math

        ring = [(math.cos(i / 300 * 2 * math.pi), math.sin(i / 300 * 2 * math.pi)) for i in range(300)]
        ring.append(ring[0])
        from shapely.geometry import Polygon

        geom = Polygon(ring)
        simplified, flag = validate_geometry.geo.simplify_to_target(geom, 120, 250)
        self.assertTrue(flag)
        self.assertLessEqual(validate_geometry.geo.count_points(simplified), 250)


if __name__ == "__main__":
    unittest.main(verbosity=2)


class RunlogTests(unittest.TestCase):
    """Логирование: без него батники на Windows закрывались молча."""

    def test_log_file_and_child_env(self):
        import os
        import tempfile

        from lib import runlog

        with tempfile.TemporaryDirectory() as tmp:
            original = os.environ.get(runlog.ENV_LOG)
            try:
                path = Path(tmp) / "test.log"
                os.environ[runlog.ENV_LOG] = str(path)
                runlog.echo("строка для лога")
                env = runlog.child_env({"EXTRA": "1"})
                self.assertEqual(env[runlog.ENV_LOG], str(path))
                self.assertEqual(env["PYTHONUTF8"], "1")
                self.assertEqual(env["EXTRA"], "1")
                self.assertIn("строка для лога", path.read_text(encoding="utf-8"))
            finally:
                if original is None:
                    os.environ.pop(runlog.ENV_LOG, None)
                else:
                    os.environ[runlog.ENV_LOG] = original

    def test_ansi_is_stripped(self):
        import os
        import tempfile

        from lib import runlog

        with tempfile.TemporaryDirectory() as tmp:
            original = os.environ.get(runlog.ENV_LOG)
            try:
                path = Path(tmp) / "ansi.log"
                os.environ[runlog.ENV_LOG] = str(path)
                runlog.echo("\x1b[32mзелёный\x1b[0m текст")
                content = path.read_text(encoding="utf-8")
                self.assertIn("зелёный текст", content)
                self.assertNotIn("\x1b", content)
            finally:
                if original is None:
                    os.environ.pop(runlog.ENV_LOG, None)
                else:
                    os.environ[runlog.ENV_LOG] = original


class WindowsScriptsTests(unittest.TestCase):
    """Батники на Windows ломаются без CRLF и без pause — проверяем в тестах."""

    def test_bat_files_use_crlf(self):
        root = Path(__file__).resolve().parents[2]
        bat_files = sorted((root / "windows").glob("*.bat"))
        self.assertTrue(bat_files, "нет ни одного .bat")
        for path in bat_files:
            data = path.read_bytes()
            lines = data.count(b"\n")
            self.assertEqual(
                data.count(b"\r\n"),
                lines,
                f"{path.name}: не все строки заканчиваются CRLF (cmd.exe ломается)",
            )

    def test_every_bat_pauses(self):
        root = Path(__file__).resolve().parents[2]
        for path in (root / "windows").glob("*.bat"):
            if path.name.startswith("_"):
                continue  # _env.bat — подключаемая библиотека, не запускается сама
            self.assertIn("pause", path.read_text(encoding="utf-8"), f"{path.name}: нет pause")

    def test_goto_targets_exist(self):
        import re

        root = Path(__file__).resolve().parents[2]
        for path in (root / "windows").glob("*.bat"):
            text = path.read_text(encoding="utf-8")
            labels = set(re.findall(r"^:(\w+)", text, re.MULTILINE))
            targets = set(re.findall(r"goto (\w+)", text))
            missing = targets - labels
            self.assertFalse(missing, f"{path.name}: goto на несуществующие метки {missing}")


class PendingVsSkippedTests(unittest.TestCase):
    """«Не скачано» (pending) и «не нашли в OSM» (skipped) — разные состояния."""

    def test_missing_file_is_pending(self):
        from importlib import import_module

        validate = import_module("03_validate_geometry")
        item = {"id": "rel_000", "name": "Тест", "category": "district"}
        result = validate.validate_item(item, None, 250)
        self.assertEqual(result["status"], "pending")
        self.assertIn("ещё не скачана", result["statusReason"])

    def test_geometry_note_means_skipped(self):
        from importlib import import_module

        validate = import_module("03_validate_geometry")
        item = {"id": "rel_000", "name": "Тест", "category": "district", "geometryNote": "не нашли в OSM"}
        result = validate.validate_item(item, None, 250)
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["statusReason"], "не нашли в OSM")


class RenderAllTests(unittest.TestCase):
    def test_extract_error_prefers_real_reason(self):
        from importlib import import_module

        render_all = import_module("render_all")
        output = "\n".join(
            [
                "────────────────────────",
                "Шаг 2: валидация",
                "────────────────────────",
                "! rel_1: статус pending (нет геометрии) — рендер невозможен",
                "────────────────────────",
                "Итог: ОШИБКА (код 1)",
                "────────────────────────",
                "Полный лог: /tmp/x.log",
                "Завершено: 2026-12-11 08:02:46",
            ]
        )
        reason = render_all.extract_error(output)
        self.assertIn("pending", reason)
        self.assertNotIn("Завершено", reason)

    def test_done_items_ignore_without_props(self):
        from importlib import import_module

        render_all = import_module("render_all")
        reg = {"rel_1": {"renders": [{"version": 1}]}, "rel_2": {"renders": []}}
        done = render_all.done_items(reg)
        # rel_2 без рендеров не считается готовым
        self.assertEqual(done, {"rel_1"} if render_all.propslib.path("rel_1").exists() else set())


class FormatTests(unittest.TestCase):
    """Второй (горизонтальный) формат не должен ломать вертикальный."""

    def test_output_name_has_format_suffix(self):
        self.assertEqual(propslib.output_name("tverskoy", 3), "tverskoy_v3.mp4")
        self.assertEqual(propslib.output_name("tverskoy", 3, "phone"), "tverskoy_phone_v3.mp4")
        self.assertEqual(propslib.output_name("tverskoy", 1, "unknown"), "tverskoy_v1.mp4")

    def test_versions_counted_per_format(self):
        reg = {
            "rel_1": {
                "name": "Тверской",
                "dataHash": "h1",
                "renders": [
                    {"file": "output/tverskoy_v1.mp4", "dataHash": "h1", "version": 1},
                    {"file": "output/tverskoy_v2.mp4", "dataHash": "h2", "version": 2},
                    {"file": "output/tverskoy_phone_v1.mp4", "dataHash": "h2", "version": 1, "format": "phone"},
                ],
            }
        }
        # у горизонтали своя нумерация — вертикаль v3 не должна «занимать» номер
        self.assertEqual(registry.next_version(reg, "rel_1"), 3)
        self.assertEqual(registry.next_version(reg, "rel_1", "phone"), 2)

    def test_is_rendered_is_format_aware(self):
        reg = {
            "rel_1": {
                "renders": [
                    {"file": "output/tverskoy_v1.mp4", "dataHash": "h1", "version": 1, "format": "vertical"}
                ]
            }
        }
        self.assertTrue(registry.is_rendered(reg, "rel_1", "h1", "vertical"))
        self.assertFalse(registry.is_rendered(reg, "rel_1", "h1", "phone"))
        # старые записи без поля format считаем вертикальными
        legacy = {"rel_2": {"renders": [{"file": "output/arbat_v1.mp4", "dataHash": "h9", "version": 1}]}}
        self.assertTrue(registry.is_rendered(legacy, "rel_2", "h9", "vertical"))
        self.assertFalse(registry.is_rendered(legacy, "rel_2", "h9", "phone"))

    def test_register_render_keeps_both_formats(self):
        reg = {}
        registry.register_render(reg, "rel_1", "Тверской", "output/tverskoy_v1.mp4", "h1", "now", 1, fmt="vertical")
        registry.register_render(reg, "rel_1", "Тверской", "output/tverskoy_phone_v1.mp4", "h1", "now", 1, fmt="phone")
        files = [r["file"] for r in reg["rel_1"]["renders"]]
        self.assertEqual(files, ["output/tverskoy_v1.mp4", "output/tverskoy_phone_v1.mp4"])
        self.assertEqual(reg["rel_1"]["renders"][1]["format"], "phone")

    def test_format_compositions_match_root(self):
        """Имена композиций из FORMATS должны существовать в Root.tsx."""
        root = (config.REPO_ROOT / "remotion" / "src" / "Root.tsx").read_text(encoding="utf-8")
        for spec in propslib.FORMATS.values():
            self.assertIn(f'id="{spec["composition"]}"', root)
