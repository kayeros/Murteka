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


class API(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.object(server, 'DB', root/'test.sqlite3'))
        stack.enter_context(patch.dict(os.environ, DATABASE_URL='', RENDER=''))
        stack.enter_context(patch.multiple(data, **{k:[] for k in online.TABLES}))
        server.init()
        http = make_server('127.0.0.1', 0, server.application, handler_class=Quiet, server_class=server.LocalServer)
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
