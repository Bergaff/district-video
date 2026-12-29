import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'studio'))
import app
import social


class MusicTests(unittest.TestCase):
    def test_batch_rotation(self):
        keys=list(social.places())[:len(social.TRACKS)+1]
        with patch.object(app,'STATE',{}), patch.object(app,'render',return_value='video.mp4'), \
                patch.object(social,'details',side_effect=lambda key:{}),patch.object(social,'save') as save:
            app.batch(keys,'social',{key:{'name':key} for key in keys},app.style({}))
            tracks=[call.args[1]['track'] for call in save.call_args_list]
            self.assertEqual(set(tracks[:-1]),set(social.TRACKS))
            self.assertNotEqual(tracks[-2],tracks[-1])
            for track in tracks:
                self.assertTrue((social.ROOT/'remotion/public'/f'{track}.mp3').is_file())

    def test_shuffle_boundaries(self):
        playlist=app.shuffled_tracks()
        previous=None
        for _ in range(10):
            cycle=[next(playlist) for _ in social.TRACKS]
            self.assertEqual(set(cycle),set(social.TRACKS))
            self.assertNotEqual(cycle[0],previous)
            previous=cycle[-1]

    def test_audio_identity(self):
        item=social.places()['rel_16347']
        def props(track,music=True):
            return social.make_props(item,app.style(dict(music=music,track=track)))
        self.assertNotEqual(props('city-pulse'),props('night-tram'))
        self.assertEqual(props('night-tram',False),props('river-lights',False))
        self.assertEqual(props(''),props(social.auto_track(item['id'])))
        self.assertNotIn('track',props('city-pulse'))
        with self.assertRaises(ValueError):
            props('../other')
