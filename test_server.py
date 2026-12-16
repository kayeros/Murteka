import os
import threading
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from wsgiref.simple_server import make_server, WSGIRequestHandler
from datetime import date, timedelta

import server
import online
import test_data as data


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


from socketserver import ThreadingMixIn
class Parallel(ThreadingMixIn,server.LocalServer):
    pass

class API(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.object(server, 'DB', root/'test.sqlite3'))
        stack.enter_context(patch.dict(os.environ, DATABASE_URL='', RENDER=''))
        stack.enter_context(patch.multiple(data, **{k:[] for k in online.TABLES}))
        server.init()
        http = make_server('127.0.0.1', 0, server.application, handler_class=Quiet, server_class=Parallel)
        self.url = 'http://127.0.0.1:' + str(http.server_port)
        threading.Thread(target=http.serve_forever,args=(.02,),daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)

    def account(self, n, role='user'):
        client = online.Client(self.url)
        credentials = dict(login='account'+str(n), password='testpass'+str(n))
        client.call('register', **credentials, role=role,name='Тест '+str(n),
                    phone=f'+7(912)345-67-{n:02}')
        result = client.call('login', **credentials)
        client.token = result['token']
        return client

    def test_roundtrip(self):
        shelter = self.account(1, 'shelter')
        user = self.account(2)
        other = self.account(3)
        pet = dict(id=11,name='Кот',sex='м',description='',kind='Кошка',breed='Микс',shelter_id=1,status='свободен',age=2)
        shelter.call('sync',changes=[['PETS',11,None,pet]])
        session = online.Session(self.url)
        self.addCleanup(session.pool.shutdown)
        self.addCleanup(session.cache.cleanup)
        me = session.login('account2','testpass2')
        self.assertEqual(me['id'],2)
        self.assertFalse(any('digest' in r or 'password' in r for r in data.USERS))
        self.assertEqual(data.PETS[0]['name'],'Кот')
        today = date.today()
        req = dict(id=15,user_id=2,pet_id=11,status='ожидает',date_from=today.isoformat(),
                   date_to=(today+timedelta(days=7)).isoformat())
        data.RENTALS.append(req)
        session.flush()
        self.assertEqual(shelter.call('sync')['state']['RENTALS'],[req])
        from messages import send_message
        send_message(me,1,'Здравствуйте')
        session.flush()
        reply = shelter.call('sync')['state']
        self.assertEqual(reply['MESSAGES'][0]['body'],'Здравствуйте')
        self.assertFalse(other.call('sync')['state']['MESSAGES'])
        self.assertFalse(other.call('sync')['state']['RENTALS'])
        shelter.call('sync',changes=[['PETS',11,pet,dict(pet,status='на опеке')],
                                    ['RENTALS',15,req,dict(req,status='одобрено')]])
        session.start()
        self.assertTrue(session.finish())
        self.assertEqual(data.RENTALS[0]['status'],'одобрено')
        self.assertIs(me,data.USERS[1])
        session.logout()

    def test_photo(self):
        import base64
        client = self.account(1,'shelter')
        image = base64.b64encode(Path('images/logo.png').read_bytes()).decode()
        pet = dict(id=2,shelter_id=1,name='Бим',sex='м',description='',breed='Mix',kind='Собака',status='свободен',age=2,image=image)
        result = client.call('sync',changes=[['PETS',2,None,pet]])
        self.assertEqual(list(result['media'].values()),[image])
        self.assertFalse(client.call('sync',known=list(result['media']))['media'])

    def test_unique(self):
        client = self.account(1)
        with self.assertRaisesRegex(ValueError,'привязан'):
            client.call('register',login='Другой',name='Приют',role='shelter',
                        phone='+7(912)345-67-01',password='testpass')

    def test_direct_chat_and_visibility(self):
        a,b,other = [self.account(n) for n in (1,2,3)]
        me = a.call('sync')['state']['USERS'][0]
        updated = dict(me, about='Описание', telegram='example_user', nick='testuser')
        a.call('sync', changes=[['USERS',1,me,updated]])
        profile = b.call('sync')['state']['USERS'][0]
        self.assertEqual(set(profile), {'id','name','role','nick'})
        public = dict(updated,public_about=True,public_telegram=True)
        a.call('sync', changes=[['USERS',1,updated,public]])
        profile = b.call('sync')['state']['USERS'][0]
        self.assertEqual(profile['telegram'],'example_user')
        self.assertEqual(profile['about'],'Описание')
        self.assertNotIn('phone',profile)
        msg = dict(id=45,sender_id=1,recipient_id=2,body='Привет',sent_at='2026-01-01T10:00:00')
        a.call('sync', changes=[['MESSAGES',45,None,msg]])
        self.assertEqual(b.call('sync')['state']['MESSAGES'],[msg])
        self.assertFalse(other.call('sync')['state']['MESSAGES'])
        self.assertFalse(online.Client(self.url).call('guest')['state']['USERS'])
        a.call('sync',changes=[['USERS',1,public,updated]])
        self.assertNotIn('telegram',b.call('sync')['state']['USERS'][0])

    @unittest.skipUnless(os.name=='nt','Windows DPAPI')
    def test_remember(self):
        import remembered
        from contextlib import closing
        import time
        with TemporaryDirectory() as folder, patch.dict(os.environ,LOCALAPPDATA=folder):
            self.account(1)
            def client():
                s = online.Session(self.url)
                self.addCleanup(s.pool.shutdown)
                self.addCleanup(s.cache.cleanup)
                return s
            a = client()
            a.login('account1','testpass1',True)
            saved = remembered.load(self.url)
            raw = remembered.location(self.url).read_bytes()
            self.assertNotIn(a.api.token.encode(),raw)
            self.assertNotIn(b'testpass1',raw)
            with closing(server.connect()) as con:
                self.assertGreater(con.execute('SELECT max(expires) FROM sessions').fetchone()[0],time.time()+29*86400)
            b = client()
            with patch.object(b.api,'call',side_effect=OSError()), self.assertRaises(OSError):
                b.resume(saved)
            self.assertEqual(remembered.load(self.url),saved)
            self.assertEqual(b.resume(saved)['login'],'account1')
            b.logout()
            self.assertIsNone(remembered.load(self.url))
            with self.assertRaises(ValueError):
                client().resume(saved)
            b.login('account1','testpass1',False)
            self.assertIsNone(remembered.load(self.url))

    def test_photo_sync(self):
        from messages import prepare_photo
        import base64
        a,b,c = [self.account(i) for i in range(1,4)]
        photo = base64.b64encode(prepare_photo('images/logo.png')).decode()
        msg = dict(id=45,sender_id=1,recipient_id=2,body='Фото кота',sent_at='2026-01-01T10:00:00')
        with self.assertRaises(ValueError):
            a.call('sync',changes=[['MESSAGES',45,None,dict(msg,photo_data='YWJj')]])
        a.call('sync',changes=[['MESSAGES',45,None,dict(msg,photo_data=photo)]])
        state = b.call('sync')
        digest = state['state']['MESSAGES'][0]['photo_data']
        self.assertEqual(state['media'][digest],photo)
        self.assertNotIn(digest,c.call('sync')['media'])
        b.call('sync',changes=[['MESSAGES',45,msg,dict(msg,read_at='2026-01-01T10:01:00')]])
        self.assertEqual(a.call('sync')['media'][digest],photo)

    def test_racing_decisions(self):
        from concurrent.futures import ThreadPoolExecutor
        shelter = self.account(1, 'shelter')
        users = [self.account(2), self.account(3)]
        pet = dict(id=11,name='Кот',sex='м',description='',kind='Кошка',breed='Микс',shelter_id=1,status='свободен',age=2)
        shelter.call('sync', changes=[['PETS',11,None,pet]])
        session = online.Session(self.url)
        self.addCleanup(session.pool.shutdown)
        self.addCleanup(session.cache.cleanup)
        session.login('account2','testpass2')
        barrier = threading.Barrier(2)
        def submit(i):
            row = dict(id=i+30,pet_id=11,user_id=i+2,status='ожидает',consent=dict(accepted=True,shelter_id=1))
            barrier.wait(5)
            users[i].call('sync',changes=[['ADOPTIONS',row['id'],None,row]])
            return row
        def approve(row):
            barrier.wait(5)
            try:
                shelter.call('sync', changes=[['PETS',11,pet,dict(pet,status='усыновлён')],
                                              ['ADOPTIONS',row['id'],row,dict(row,status='одобрено')]])
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(2) as pool:
            rows = list(pool.map(submit,range(2)))
            self.assertEqual(sum(pool.map(approve,rows)),1)
        self.assertCountEqual([c.call('sync')['state']['ADOPTIONS'][0]['status'] for c in users],
                              ['одобрено','отклонено'])

        data.ADOPTIONS.append(dict(rows[0],id=500))
        data.USERS[1]['favorites'] = [11]
        session.flush()
        self.assertTrue(session.conflict)
        self.assertEqual(data.PETS[0]['status'],'усыновлён')
        self.assertEqual(data.USERS[1]['favorites'],[11])
        self.assertEqual(len(data.ADOPTIONS),1)
        session.flush()

    def test_mail(self):
        with patch.dict(os.environ,MURTEKA_FROM='test@example.org',BREVO_API_KEY='mock'), patch('server_mail.deliver') as send:
            c = self.account(1)
            params = dict(email='user@example.org',proof='testpass1')
            c.call('bind_request',**params)
            c.call('bind_confirm',code=send.call_args.args[1],**params)
            guest = online.Client(self.url)
            guest.call('reset_request',login='account1')
            guest.call('reset_request',login='account1')
            self.assertEqual(send.call_count,2)
            args = dict(login='account1',password='Testnew423')
            with self.assertRaises(ValueError):
                guest.call('reset_confirm',code='invalid',**args)
            code = send.call_args.args[1]
            guest.call('reset_confirm',code=code,**args)
            with self.assertRaises(ValueError):
                guest.call('reset_confirm',code=code,**args)
            with self.assertRaises(ValueError):
                c.call('sync')
            guest.call('login',**args)
            guest.call('reset_request',login='account1')
            with patch('server_mail.time.time',return_value=2100000000), self.assertRaises(ValueError):
                guest.call('reset_confirm',code=send.call_args.args[1],**args)

    def test_snapshot(self):
        import sqlite3
        from contextlib import closing
        folder = server.DB.parent/'backups'
        with patch.dict(os.environ,MURTEKA_BACKUPS=str(folder)):
            self.account(1)
        self.assertEqual(len(list(folder.glob('*.sqlite3'))),1)
        for i in range(1,9):
            path = server.backup_database(server.DB,folder,date.today()+timedelta(days=i))
        self.assertEqual(len(list(folder.glob('*.sqlite3'))),7)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM sessions').fetchone()[0],0)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        with patch.object(server,'DB',path):
            online.Client(self.url).call('login',login='account1',password='testpass1')

    def test_retry(self):
        c = online.Client(self.url)
        with patch.object(c,'_request',side_effect=[OSError(),{},OSError()]) as call:
            c.call('sync',changes=[])
            with self.assertRaises(OSError):
                c.call('sync',changes=[1])
            self.assertEqual(call.call_count,3)

