from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import social


class SocialTests(unittest.TestCase):
    def test_regions(self):
        items = list(social.places().values())
        for city, count in (("Вена", 23), ("Берлин", 12)):
            group = [i for i in items if i["city"] == city]
            self.assertEqual(len(group), count)
            for item in group:
                self.assertEqual(item["polygon"][0], item["polygon"][-1])

    def test_themes(self):
        result = social.summarize("5 | Много парков\n4 | Тихо\nМетро\n3 | Метро")
        self.assertEqual(result["rating"], 4)
        self.assertEqual(result["reviewCount"], 4)
        self.assertEqual(result["ratingCount"], 3)
        self.assertIn("транспорт", result["summary"])
        self.assertNotIn("парковка", result["summary"])
        self.assertIsNone(social.summarize("")["rating"])

    def test_profiles(self):
        data = {"counts":{"Парки":5,"Кафе":10,"Станции":2}}
        for profile, label in (("central","Кафе"), ("residential","Парки")):
            obj = social.make_props({"profile":profile},data)
            self.assertEqual(obj["cards"][0][0], label)
            self.assertIn("Станции",obj["transport"])
            self.assertFalse(obj["load"])
            self.assertFalse(obj["summary"])

    def test_partial_response(self):
        with patch.object(social.overpass,"query_overpass",return_value={"elements":[]}):
            with self.assertRaises(ValueError):
                social.counts("rel_16347")

    def test_reuse_and_change(self):
        key="rel_16347"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            reg={}
            def fake_run(cmd, **kwargs):
                Path(cmd[cmd.index("Social")+1]).write_bytes(b"test")
            items=social.places()
            with patch.object(social,"ROOT",root), patch.object(social,"LOCAL",root/"private"), \
                 patch.object(social,"places",return_value=items), patch.object(social,"npm_bin",return_value="npx"), \
                 patch.object(social.registry,"load",return_value=reg), patch.object(social.registry,"save"), \
                 patch.object(social.subprocess,"run",side_effect=fake_run) as run:
                social.save(root/"private"/(key+".json"), {"auto":False})
                first=social.produce(key)
                self.assertEqual(social.produce(key),first)
                self.assertEqual(run.call_count,1)
                social.save(root/"private"/(key+".json"), {"counts":{"Кафе":23}})
                self.assertNotEqual(first,social.produce(key))
                self.assertTrue(first.exists())
                self.assertIn("OpenStreetMap",first.with_suffix(".txt").read_text(encoding="utf8"))
