import os
import unittest
from unittest.mock import patch
from test_critical import TempDatabase
import online,offline,remembered
from navigation import Workspace,go
from catalog import CatalogWindow
from copy import deepcopy


@unittest.skipUnless(os.name=='nt','Windows DPAPI')
class OfflineTests(TempDatabase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,LOCALAPPDATA=str(self.root)))
        self.saved=(2,'session')
        rows={k:[] for k in online.TABLES}
        rows.update(USERS=[self.s,dict(self.u,favorites=[1])],PETS=[self.pet,dict(self.pet,id=3)],
                    MESSAGES=[dict(id=4,body='private',sender_id=1,recipient_id=2,sent_at='2026-01-01T10:00:00')])
        self.result=dict(uid=2,revision=1,state=rows,media={})
        self.client=online.Session('http://127.0.0.1:8080')
        self.enterContext(patch.object(online,'session',self.client))
        self.addCleanup(self.client.cache.cleanup)
        self.addCleanup(self.client.pool.shutdown)
        self.client.cache_enabled=True
        self.client.saved=self.saved
        self.client.install(deepcopy(self.result))

    def test_privacy(self):
        url=self.client.api.url
        guest,cached=offline.read(url,None,online.TABLES)
        self.assertNotIn('favorites',guest)
        self.assertNotIn('favorites',offline.read(url,(2,'other'),online.TABLES)[0])
        self.assertFalse(cached['state']['MESSAGES'])
        self.assertEqual(len(cached['state']['USERS']),1)
        file=remembered.location(url).with_suffix('.catalog')
        file.write_bytes(b'bad')
        self.assertIsNone(self.client.open_cached(self.saved))

    def test_automatic_fallback(self):
        from login import LoginWindow
        with patch('remembered.load',return_value=self.saved), patch('updates.check',return_value=None), \
             patch.object(self.client.api,'call',side_effect=OSError('offline')), \
             patch.object(LoginWindow,'open_catalog') as show:
            login = LoginWindow()
            self.addCleanup(login.close)
            self.client.pool.submit(lambda:None).result()
            login.finish_login()
            self.assertEqual(show.call_args.args[0]['favorites'],[1])
            self.assertFalse(self.client.api.token)

    def test_reconnect(self):
        s=self.client
        user=s.open_cached(self.saved)
        host=Workspace(CatalogWindow(user))
        self.addCleanup(host.close)
        host.show()
        page=host.currentWidget()
        self.assertTrue(page.adoptBtn.isHidden())
        go(page,'btnShelters')
        go(host.currentWidget(),'btnFavorites')
        page=host.currentWidget()
        self.assertTrue(page.favorites.isChecked())
        self.assertEqual(page.petsTable.rowCount(),1)
        self.assertTrue(page.clearFavoritesBtn.isHidden())
        s.retry_at=0
        with patch.object(online.Client,'call',return_value=self.result):
            s.reconnect_tick(host,page)
            s.reconnect.result()
            s.reconnect_tick(host,page)
        self.assertFalse(s.offline)
        self.assertEqual(host.currentWidget().user['id'],2)
        self.assertTrue(host.currentWidget().favorites.isChecked())
