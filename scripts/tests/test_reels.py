import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import reels
import channels
import social


class ReelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root/'output').mkdir()
        (root/'output/test.mp4').write_bytes(b'test')
        (root/'output/test.txt').write_text('Caption')
        reg = {'a':{'renders':[dict(format='social',file='output/test.mp4')]}}
        self.items = {'a':{'country':'Германия'}}
        self.data = dict(op='preview',id='a',country='Германия',platform='instagram')
        for obj,key,value in ((social,'ROOT',root),(channels,'DB',root/'ledger.json')):
            p = patch.object(obj,key,value)
            p.start()
            self.addCleanup(p.stop)
        self.enterContext(patch.object(social.registry,'load',return_value=reg))
        self.enterContext(patch.object(channels,'secret',return_value='mock'))
        self.upload = self.enterContext(patch.object(reels.requests,'post'))
        self.upload.return_value.json.return_value = {'success':True}
        self.graph = self.enterContext(patch.object(reels,'graph'))
        me = dict(user_id='123',username='test')
        self.responses = [me,me,dict(id='456',uri='https://rupload.facebook.com/example'),
                          dict(status_code='FINISHED'),dict(id='789'),
                          dict(permalink='https://www.instagram.com/reel/abc/')]
        self.graph.side_effect = self.responses
        self.data['confirmed'] = reels.publish(self.data,self.items)
        self.upload.assert_not_called()
        self.data['op']='publish'

    def test_confirm_then_no_duplicate(self):
        self.assertIn('url',reels.publish(self.data,self.items))
        with self.assertRaises(reels.PublishError):
            reels.publish(self.data,self.items)
        self.upload.assert_called_once()

    def test_changed_username(self):
        self.data['confirmed']['username']='other'
        with self.assertRaises(reels.PublishError):
            reels.publish(self.data,self.items)
        self.upload.assert_not_called()

    def test_unknown_result_blocks_retry(self):
        self.responses[4] = TimeoutError()
        for _ in range(2):
            with self.assertRaises(reels.PublishError):
                reels.publish(self.data,self.items)
        self.upload.assert_called_once()
