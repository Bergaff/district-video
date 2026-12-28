import sys
from pathlib import Path
from unittest.mock import patch

import unittest
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import channels
import social


class ChannelTests(unittest.TestCase):
    def test_mentions_and_requests(self):
        lines = ["5 | Mitte bitte!", "3 | I love Mitte", "7 | MITTE", "2 | Mitteldorf"]
        assert channels.rank(lines, ["Mitte"]) == [("Mitte", (3,15))]
        assert channels.rank(lines, ["Mitte"], True) == [("Mitte", (2,12))]


    def test_publication_history(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        tmp_path = Path(temp.name)
        items = {"a":dict(country="Германия",name="Mitte"),"b":dict(country="Германия",name="Wedding")}
        post = dict(country="Германия", platform="instagram", op="post", id="a",
                    url="https://www.instagram.com/reel/abcd/?igsh=x")
        with patch.object(channels,"DB",tmp_path/"ledger.json"):
            account = channels.action(post,items)["account"]
            assert account["posts"]["a"]["url"].endswith("/abcd")
            for change in ({},dict(id="b"),dict(country="Франция"),dict(id="b",url="https://instagram.com/foo")):
                with self.assertRaises(ValueError):
                    channels.action({**post,**change},items)
            for change in (dict(platform="tiktok"),dict(country="Франция")):
                assert not channels.action({**post,**change,"op":"read"},items)["account"]["posts"]


    def test_layers_and_style(self):
        items = social.places()
        for city,n in (("Париж",20),("Мадрид",21),("Берлин",109),("Вена",23)):
            group = [i for i in items.values() if i["city"]==city]
            assert len(group)==n
            for item in group:
                data = social.make_props(item,{"dotLimit":0,"dotSize":9})
                slides = data["slides"]
                assert len(slides)==5
                assert data["average"]==round(sum(row["score"] for row in slides)/5)
                assert all(len(s["points"])==min(100,s["count"]) for s in slides)
                assert social.make_props(item,{})["slides"]==slides

    def test_queue_continues_after_failure(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"studio"))
        import app
        items = {"a":{"name":"A"},"b":{"name":"B"}}
        with patch.object(app,"render",side_effect=[RuntimeError("failed"),"b.mp4"]) as render, patch.object(app,"STATE",{}):
            app.batch(["a","b"],"social",items,None)
            assert render.call_count==2
            assert app.STATE["error"] and not app.STATE["busy"]
            assert app.STATE["video"]=="b.mp4"
