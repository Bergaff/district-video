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
            group = [i for i in items if i["city"] == city and not i.get("parent")]
            self.assertEqual(len(group), count)
            for item in group:
                self.assertEqual(item["polygon"][0], item["polygon"][-1])

    def test_themes(self):
        result = social.summarize("5 | Много парков\n4 | Тихо\nМетро\n3 | Метро")
        self.assertEqual(result["rating"], 4)
        self.assertEqual(result["reviewCount"], 4)
        self.assertEqual(result["ratingCount"], 3)
        self.assertIn("public transport", result["summary"])
        self.assertNotIn("parking", result["summary"])
        self.assertIsNone(social.summarize("")["rating"])

    def test_profiles(self):
        data = {"counts":{"Парки":5,"Кафе":10,"Станции":2}}
        for profile, label in (("central","Кафе"), ("residential","Парки")):
            obj = social.make_props({"profile":profile},data)
            self.assertEqual(obj["cards"][0][0], label)
            self.assertIn("Stations",obj["transport"])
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
                self.assertEqual(run.call_count,2)
                self.assertTrue(first.with_suffix(".jpg").is_file())
                first.with_suffix(".jpg").unlink()
                self.assertEqual(social.produce(key),first)
                self.assertEqual(run.call_count,3)
                self.assertIn("still",run.call_args.args[0])
                social.save(root/"private"/(key+".json"), {"counts":{"Кафе":23}})
                self.assertNotEqual(first,social.produce(key))
                self.assertTrue(first.exists())
                self.assertIn("OpenStreetMap",first.with_suffix(".txt").read_text(encoding="utf8"))

class PortraitTests(unittest.TestCase):
    def test_hierarchy(self):
        items = social.places()
        children = [i for i in items.values() if i.get('parent')]
        self.assertEqual(len(children), 97)
        self.assertEqual(len(set(i['code'] for i in children)), 97)
        self.assertEqual(len(set(i['parent'] for i in children)), 12)
        for child in children:
            self.assertEqual(items[child['parent']]['level'], 'Округ')
            self.assertEqual(child['polygon'][0], child['polygon'][-1])
            self.assertIn('Индекс', child['scores'])
            self.assertIn(child['profile'], social.portrait.PROFILES)

    def test_automatic_and_manual(self):
        items = social.places()
        for name, expected in [('Siemensstadt','industrial'),('Grunewald','green'),('Kreuzberg','central')]:
            obj=next(i for i in items.values() if i['name']==name)
            self.assertEqual(obj['profile'], expected)
            auto=social.make_props(obj,dict(profile='auto'))
            manual=social.make_props(obj,dict(profile='tourist'))
            self.assertEqual(auto['index'],manual['index'])
            self.assertEqual(manual['profileName'],'Туристический')

    def test_score_snapshot(self):
        data = social.read(social.ROOT/'data/portraits.json')
        for i in data.values():
            self.assertEqual(i['scores'],social.portrait.scores(i['categories'],i['total'],i['bounds']))
        self.assertEqual(data['rel_1990592']['scores']['Индекс'],60)
        self.assertEqual(social.portrait.scores({},0,[0,0,1,1]),{})

class EnglishVideoTests(unittest.TestCase):
    def test_old_summary(self):
        self.assertEqual(social.english_summary("Частые темы — зелень, транспорт"),
                         "Common themes — green spaces, public transport")
        with self.assertRaisesRegex(ValueError, "языке видео"):
            social.make_props({"profile":"green"}, {"summary":"Свой текст"})

    def test_cache_language(self):
        old = dict(format="map",dataHash="same")
        self.assertFalse(social.registry.matches_video(old,"same","map"))
        self.assertTrue(social.registry.matches_video(dict(old,language="en"),"same","map"))

class GermanTests(unittest.TestCase):
    def test_de(self):
        item=next(i for i in social.places().values() if i['name']=='Kreuzberg')
        data={'reviews':'5 | Gute U-Bahn und Cafés','counts':{'Остановки':3}}
        props=social.make_props(item,data)
        self.assertEqual(props['language'],'de')
        self.assertIn('ÖPNV',props['summary'])
        self.assertIn('Haltestellen',props['transport'])
        self.assertIn('Gesamtwertung',social.make_caption(item,props,data))
        self.assertEqual(props['slides'][0]['title'],'Gastronomie')
        en=social.make_props(item,dict(data,language='en'))
        self.assertEqual(en['average'],props['average'])
        self.assertIn('Which district',social.make_caption(item,en,data))

    def test_separate_fields(self):
        data={'summary':'Very quiet','load':'Busy','source':'test'}
        social.switch_language(data,'de')
        self.assertFalse(data['load'])
        data['summary']='Sehr ruhig'
        self.assertEqual(social.switch_language(data,'en')['summary'],'Very quiet')
        self.assertEqual(social.switch_language(data,'de')['summary'],'Sehr ruhig')
