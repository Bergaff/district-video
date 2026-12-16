import importlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish
from lib import props, registry

fetch = importlib.import_module("02_fetch_geometry")


class PublishTests(unittest.TestCase):
    def test_node(self):
        item = dict(id="node_42", osmId=42, osmType="node", name="Москва")
        with patch.object(fetch.overpass, "fetch_elements",
                          return_value={("node", 42): dict(lon=37.6, lat=55.8)}):
            result = fetch.fetch_batch([item], True, False)
        feature = result["node_42"]["features"][0]
        self.assertEqual(feature["properties"]["center"], [37.6, 55.8])
        self.assertFalse(feature["properties"]["hasPolygon"])

    def test_version(self):
        reg = {}
        registry.register_render(reg, "rel_1", "A", "output/a_map_v1.mp4", "abc", "today", 1, fmt="map")
        self.assertEqual(registry.next_version(reg, "rel_1", "map"), 2)
        self.assertEqual(registry.next_version(reg, "rel_1", "vertical"), 1)
        self.assertEqual(props.output_name("a", 2, "map"), "a_map_v2.mp4")

    def test_queue(self):
        items = [{"id": "rel_1"}, {"id": "rel_2"}]
        state = {"maps/telegram/rel_1/pending"}
        with self.assertRaises(SystemExit):
            publish.select(items, state, "telegram")
        state.add("maps/telegram/rel_1/sent")
        self.assertEqual(publish.select(items, state, "telegram"), "rel_2")
        self.assertEqual(publish.select(items, state, "youtube"), "rel_1")

    def test_preview(self):
        with patch.object(sys, "argv", ["publish.py", "--id", "rel_1257786"]), \
                patch.object(publish, "render", return_value=(None, "", "")), \
                patch.object(publish, "send") as send:
            publish.main()
            send.assert_not_called()

    def test_timeout_blocks_retry(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(publish, "STATE", Path(tmp)), \
                patch.object(sys, "argv", ["publish.py", "--next", "--send"]), \
                patch.object(publish, "credentials", return_value="token"), \
                patch.object(publish, "render", return_value=(Path(__file__), "", "")), \
                patch.object(publish, "send", side_effect=publish.requests.Timeout) as send:
            for _ in range(2):
                with self.assertRaises(SystemExit):
                    publish.main()
            send.assert_called_once()

    def test_api(self):
        with patch.object(publish.requests, "post") as post, patch.object(publish.requests, "put") as put, \
                patch.dict(publish.ENV, {"TG_CHAT_ID": "channel", "YT_PRIVACY": ""}):
            post.return_value.json.return_value = {"result": {"message_id": 45}}
            self.assertEqual(publish.send("telegram", Path(__file__), "A", "B", "token"), 45)
            post.return_value.headers = {"Location": "https://example.org"}
            put.return_value.json.return_value = {"id": "video"}
            self.assertEqual(publish.send("youtube", Path(__file__), "A", "B", "token"), "video")
            self.assertEqual(post.call_args.kwargs["json"]["status"]["privacyStatus"], "private")
