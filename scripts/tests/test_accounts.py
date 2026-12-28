from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import accounts
import channels


class AccountTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(channels,'DB',Path(folder)/'db.json'))
        self.enterContext(patch.object(accounts,'videos',return_value={'a.mp4':'a','v2.mp4':'a'}))
        self.items={'a':dict(name='Mitte',country='Германия')}

    def call(self,op,**args):
        return accounts.action(dict(op=op,country='Германия',platform='instagram',**args),self.items)['accounts']

    def test_isolated_queues(self):
        self.call('create',name='a')
        keys=list(self.call('create',name='b'))
        self.assertEqual(len(keys),2)
        self.assertEqual(len({x['profile'] for x in channels.ledger().values()}),2)
        self.call('assign',accounts=keys,files=['a.mp4'])
        self.call('posted',account=keys[0],id='a',url='https://www.instagram.com/reel/ABC/')
        with self.assertRaises(accounts.AccountError):
            self.call('assign',accounts=keys,files=['v2.mp4'])
        saved=self.call('read')
        self.assertEqual(saved[keys[0]]['posts']['a']['file'],'a.mp4')
        self.assertEqual(saved[keys[1]]['queue'],{'a':'a.mp4'})
        self.call('remove',account=keys[1],id='a')
        self.assertFalse(self.call('read')[keys[1]]['queue'])

    def test_foreign_country_and_duplicate(self):
        key=next(iter(self.call('create',name='@city.de')))
        with self.assertRaises(accounts.AccountError):
            self.call('create',name='CITY.de')
        with self.assertRaises(accounts.AccountError):
            accounts.action(dict(op='launch',country='Испания',account=key),self.items)
        with patch.object(accounts,'launch') as launch:
            self.call('launch',account=key)
            launch.assert_called_once_with(channels.ledger()[key]['profile'],'instagram')
