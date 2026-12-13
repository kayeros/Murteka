"""Опциональный режим общей базы. Локальные данные в него не копируются."""
import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError

import test_data as data

URL = os.getenv('MURTEKA_URL', '').strip().rstrip('/')
TABLES = ('USERS','PETS','RENTALS','ADOPTIONS','REVIEWS','COMPLAINTS','MESSAGES')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Client:
    def __init__(self, url):
        parts = urlsplit(url)
        if not parts.hostname or parts.username or parts.query or parts.fragment or not (
                parts.scheme == 'https' or (parts.scheme == 'http' and parts.hostname in ('localhost','127.0.0.1'))):
            raise ValueError('Укажите HTTPS-адрес сервера Муртеки')
        self.opener = build_opener(NoRedirect, ProxyHandler({}) if parts.scheme == 'http' else ProxyHandler())
        self.url = url
        self.token = ''

    def call(self, op, **params):
        headers = {'Content-Type':'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        req = Request(self.url+'/'+op, json.dumps(params,ensure_ascii=False).encode(),headers)
        try:
            with self.opener.open(req, timeout=12) as res:
                return json.load(res)
        except HTTPError as exc:
            with exc:
                try:
                    detail = json.load(exc).get('error')
                except ValueError:
                    detail = None
            raise ValueError(detail or 'Ошибка сервера Муртеки') from None
        except (OSError,ValueError) as exc:
            raise OSError('Нет связи с сервером Муртеки. Проверьте подключение.') from exc


def snapshot():
    return {k: {r['id']:deepcopy(r) for r in getattr(data,k)} for k in TABLES}


def diff(base, current):
    for k in TABLES:
        for i in base[k].keys() | current[k].keys():
            old, new = base[k].get(i), current[k].get(i)
            if old != new:
                yield [k,i,old,new]


class Session:
    def __init__(self, url):
        self.api = Client(url)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.cache = TemporaryDirectory(prefix='murteka-')
        self.pending = None
        self.media = {}
        self.active = False
        for k in TABLES:
            getattr(data,k).clear()

    def photo(self, kind, i):
        return str(Path(self.cache.name)/f'{kind}_{i}.png')

    def login(self, login=None, password=None):
        try:
            result = self.api.call('login', login=login,password=password) if login else self.api.call('guest')
        except OSError as exc:
            raise ValueError(str(exc)) from exc
        self.api.token = result.get('token','')
        self.install(result)
        self.active = True
        return data.find_by_id(data.USERS,result.get('uid'))

    def encode(self, table, row):
        if not row:
            return row
        obj = row.copy()
        if table in ('USERS','PETS'):
            obj.pop('photo',None)
        if obj.get('photo_data'):
            obj['photo_data'] = base64.b64encode(obj['photo_data']).decode()
        return obj

    def install(self, result):
        self.revision = result['revision']
        self.media.update(result['media'])
        for k, rows in result['state'].items():
            records = getattr(data,k)
            old = {r['id']:r for r in records}
            for row in rows:
                if k in ('PETS','USERS'):
                    if row.get('image'):
                        row['image'] = self.media[row['image']]
                    path = self.photo(k,row['id'])
                    row['photo'] = path
                    if row.get('image') and old.get(row['id'],{}).get('image') != row['image']:
                        Path(path).write_bytes(base64.b64decode(row['image']))
                if row.get('photo_data'):
                    row['photo_data'] = base64.b64decode(self.media[row['photo_data']])
                obj = old.setdefault(row['id'],{})
                obj.clear()
                obj.update(row)
            records[:] = [old[r['id']] for r in rows]
        self.base = snapshot()

    def start(self):
        current = snapshot()
        ops = [[k,i,self.encode(k,a),self.encode(k,b)] for k,i,a,b in diff(self.base,current)]
        self.pending = (current,self.pool.submit(self.api.call,'sync',revision=self.revision,changes=ops,known=list(self.media)))

    def finish(self):
        sent, future = self.pending
        self.pending = None
        result = future.result()
        if 'state' not in result:
            return False
        local = list(diff(sent,snapshot()))
        self.install(result)
        for k,i,prev,row in local:
            table = getattr(data,k)
            obj = data.find_by_id(table,i)
            if obj is None and row:
                table.append(row)
            elif row is None and obj:
                table.remove(obj)
            elif obj and row:
                obj.update({key:v for key,v in row.items() if not prev or prev.get(key)!=v})
        return True

    def flush(self):
        if self.active and self.api.token:
            if self.pending:
                self.finish()
            if self.base != snapshot():
                self.start()
                self.finish()

    def logout(self):
        self.flush()
        if self.api.token:
            self.api.call('logout')
        self.api.token = ''
        self.media.clear()
        for path in Path(self.cache.name).glob('*.png'):
            path.unlink(missing_ok=True)
        self.active = False
        for k in TABLES:
            getattr(data,k).clear()

    def tick(self):
        if not self.active or not self.api.token:
            return
        from PyQt6.QtWidgets import QApplication
        from navigation import Workspace, refresh_menu
        from messages import ChatPanel
        from applications import ApplicationsWindow
        from catalog import CatalogWindow
        from my_pets import MyPetsWindow
        workspace = next((w for w in QApplication.topLevelWidgets()
                          if isinstance(w,Workspace) and w.isVisible()),None)
        if not workspace:
            return
        page = workspace.currentWidget()
        page = getattr(page, 'source_page', page)
        try:
            if not self.pending:
                self.start()
                return
            if not self.pending[1].done() or not self.finish():
                return
        except (ValueError,OSError) as exc:
            page.statusBar().showMessage('Не синхронизировано. ' + str(exc), 6000)
            return
        refresh_menu(page)
        panel = getattr(page,'_form_overlay',None)
        if panel:
            chat = getattr(panel,'form',None)
            if isinstance(chat,ChatPanel):
                if chat.peer is None:
                    chat.fill()
                else:
                    chat.choose(chat.peer)
        elif isinstance(page,ApplicationsWindow):
            page.load_all()
        elif isinstance(page,(CatalogWindow,MyPetsWindow)):
            page.load_pets()


session = None


def init():
    global session
    session = Session(URL)


def store_photo(row, path):
    if session:
        row['image'] = base64.b64encode(Path(path).read_bytes()).decode()
        row['photo'] = path


def new_id():
    return secrets.randbelow(2_000_000_000)+1
