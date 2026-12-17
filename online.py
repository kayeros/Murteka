"""Опциональный режим общей базы. Локальные данные в него не копируются."""
import base64
import time
from http.client import HTTPException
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

    def call(self, op, *, quick=False, **params):
        if quick:
            return self._request(op,params,timeout=6)
        # Never replay a mutation on an ambiguous response.
        retry = op == 'guest' or (op == 'sync' and not params.get('changes'))
        try:
            return self._request(op, params)
        except OSError:
            if not retry:
                raise
            time.sleep(.4)
            return self._request(op, params)

    def _request(self, op, params, timeout=20):
        headers = {'Content-Type':'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        req = Request(self.url+'/'+op, json.dumps(params,ensure_ascii=False).encode(),headers)
        try:
            with self.opener.open(req, timeout=timeout) as res:
                return json.load(res)
        except HTTPError as exc:
            with exc:
                try:
                    detail = json.load(exc).get('error')
                except ValueError:
                    detail = None
            if exc.code >= 500 or exc.code in (408,429):
                raise OSError('Сервер временно недоступен. Повторите попытку позже.') from None
            raise ValueError(detail or 'Ошибка сервера Муртеки') from None
        except TimeoutError as exc:
            raise OSError('Сервер не ответил вовремя. Повторите попытку.') from exc
        except (OSError,ValueError,HTTPException) as exc:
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
        self.offline = False
        self.saved = self.reconnect = None
        self.cache_enabled = False
        self.catalog_stamp = None
        self.pending = None
        self.retry_at = 0
        self.failures = 0
        self.media = {}
        self.active = False
        for k in TABLES:
            getattr(data,k).clear()

    def photo(self, kind, i):
        return str(Path(self.cache.name)/f'{kind}_{i}.png')

    def has_cache(self):
        import remembered
        return self.cache_enabled and remembered.location(self.api.url).with_suffix('.catalog').is_file()

    def known_photos(self):
        if self.cache_enabled:
            import offline
            cached = offline.read(self.api.url, self.saved, TABLES)
            if cached:
                self.media.update(cached[1]['media'])
        return list(self.media)

    def resume(self, saved):
        import remembered
        uid, token = saved
        self.api.token = token
        try:
            result = self.api.call('sync', changes=[], quick=self.has_cache(),
                                   previews=True, known=self.known_photos())
            if result.get('uid', uid) != uid or not any(u['id']==uid for u in result['state']['USERS']):
                raise ValueError('Войдите заново.')
            self.saved = saved
            self.install(result)
        except ValueError:
            remembered.forget(self.api.url)
            raise
        finally:
            self.api.token = ''
        self.api.token = token
        self.retry_at = self.failures = 0
        self.active = True
        return data.find_by_id(data.USERS,uid)

    def login(self, login=None, password=None, remember=None):
        options = dict(previews=True, known=self.known_photos())
        result = (self.api.call('login', login=login, password=password, remember=bool(remember), **options)
                  if login else self.api.call('guest', quick=self.has_cache(), **options))
        self.saved = None
        if remember is not None:
            import remembered
            remembered.forget(self.api.url)
            if login and remember:
                try:
                    remembered.save(self.api.url,result['uid'],result['token'])
                    self.saved = (result['uid'],result['token'])
                except OSError:
                    raise ValueError('Не удалось запомнить вход. Снимите галочку и повторите.') from None
        self.api.token = result.get('token','')
        self.install(result)
        self.retry_at = self.failures = 0
        self.active = True
        return data.find_by_id(data.USERS,result.get('uid'))

    def original_photo(self, pet_id, digest):
        client = Client(self.api.url)
        client.token = self.api.token

        def fetch():
            result = client.call('pet_photo', id=pet_id)
            return base64.b64decode(result['image']) if result['digest'] == digest else b''

        return self.pool.submit(fetch)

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
        if self.cache_enabled and not self.offline:
            import offline
            try:
                self.catalog_stamp = offline.write(self.api.url,result['state'],self.media,self.saved,self.catalog_stamp)
            except OSError:
                pass
        for k, rows in result['state'].items():
            records = getattr(data,k)
            old = {r['id']:r for r in records}
            for row in rows:
                if k in ('PETS','USERS'):
                    image_key = row.get('image')
                    encoded = self.media[image_key] if image_key else None
                    if encoded and not image_key.startswith('preview:'):
                        row['image'] = encoded
                    path = self.photo(k,row['id'])
                    row['photo'] = path
                    if row.get('image') and old.get(row['id'],{}).get('image') != row['image']:
                        Path(path).write_bytes(base64.b64decode(encoded))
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
        for k, _, before, after in ops:
            if k in ('PETS','USERS') and before and after:
                image = before.get('image') or ''
                if image.startswith('preview:'):
                    if after.get('image') == image:
                        before.pop('image')
                        after.pop('image')
                    else:
                        before['image'] = image.removeprefix('preview:')
            if k == 'MESSAGES' and before and after:
                # Read receipts do not need the photo to be uploaded again.
                before.pop('photo_data', None)
                after.pop('photo_data', None)
        self.pending = (current,self.pool.submit(self.exchange, self.revision, ops, list(self.media)))

    def exchange(self, revision, ops, known):
        try:
            return self.api.call('sync',revision=revision,changes=ops,known=known,previews=True)
        except ValueError as exc:
            if not ops or not any(k in ('ADOPTIONS','RENTALS') for k,*_ in ops):
                raise
            fresh = self.api.call('sync',known=known,previews=True)
            busy = {p['id'] for p in fresh['state']['PETS'] if p['status']=='усыновлён'}
            blocked = {row['pet_id'] for k,i,old,row in ops
                       if k in ('ADOPTIONS','RENTALS') and row and row['pet_id'] in busy}
            if not blocked:
                raise
            fresh['_blocked'] = blocked
            return fresh

    def finish(self):
        sent, future = self.pending
        self.pending = None
        result = future.result()
        if 'state' not in result:
            return False
        blocked = result.pop('_blocked', set())
        self.conflict = bool(blocked)
        local = list(diff(self.base if blocked else sent,snapshot()))
        if blocked:
            # Restore the server decision while keeping unrelated pending edits.
            local = [(k,i,prev,row) for k,i,prev,row in local
                     if not (k=='PETS' and i in blocked or
                             k in ('ADOPTIONS','RENTALS') and (row or prev)['pet_id'] in blocked)]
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

    def open_cached(self, saved):
        import offline
        cached = offline.read(self.api.url,saved,TABLES) if self.cache_enabled else None
        if not cached:
            return None
        user, result = cached
        self.saved = saved
        self.offline = True
        self.active = False
        self.api.token = ''
        self.retry_at = time.monotonic()+5
        self.install(result)
        return user

    def reconnect_tick(self, workspace, page):
        if time.monotonic()<self.retry_at:
            return
        if self.reconnect is None:
            client = Client(self.api.url)
            if self.saved:
                client.token = self.saved[1]
            self.reconnect = self.pool.submit(client.call,'sync' if self.saved else 'guest',
                                              previews=True, known=list(self.media))
            return
        if not self.reconnect.done() or getattr(page,'_form_overlay',None):
            return
        job, self.reconnect = self.reconnect, None
        try:
            result = job.result()
            if self.saved and result.get('uid') != self.saved[0]:
                raise ValueError('Войдите заново')
        except OSError:
            self.retry_at = time.monotonic()+15
            return
        except ValueError:
            from navigation import logout
            logout(page)
            return
        from catalog import CatalogWindow
        from login import GUEST_USER
        from shelters_cat import SheltersWindow
        favorite = getattr(page,'favorites_only',False)
        self.offline = False
        self.install(result)
        self.api.token = self.saved[1] if self.saved else ''
        self.active = True
        self.retry_at = self.failures = 0
        user = data.find_by_id(data.USERS,self.saved[0]) if self.saved else dict(GUEST_USER)
        for old in list(workspace.pages.values()):
            workspace.removeWidget(old)
            old.deleteLater()
        workspace.pages.clear()
        new = SheltersWindow(user) if isinstance(page,SheltersWindow) else CatalogWindow(user,favorites_only=favorite)
        workspace.display(new)
        new.statusBar().showMessage('Связь восстановлена. Данные обновлены',4000)

    def logout(self):
        import remembered
        if os.name == 'nt':
            remembered.forget(self.api.url)
        try:
            self.flush()
            if self.api.token:
                self.api.call('logout')
        except ValueError as exc:
            if 'Сеанс истёк' not in str(exc):
                raise
        self.offline = False
        self.saved = self.reconnect = None
        self.api.token = ''
        self.media.clear()
        for path in Path(self.cache.name).glob('*.png'):
            path.unlink(missing_ok=True)
        self.active = False
        for k in TABLES:
            getattr(data,k).clear()

    def tick(self):
        if not self.offline and (not self.active or not self.api.token):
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
        if self.offline:
            self.reconnect_tick(workspace,page)
            return
        try:
            if not self.pending:
                if time.monotonic() < self.retry_at:
                    return
                self.start()
                return
            if not self.pending[1].done():
                return
            from notification_sound import incoming, notify
            previous = incoming(page.user)
            changed = self.finish()
            if self.failures:
                page.statusBar().showMessage('Связь восстановлена', 3000)
                self.failures = self.retry_at = 0
            if changed and self.conflict:
                page.statusBar().showMessage('Питомец уже усыновлён. Заявки обновлены с сервера.', 10000)
            if not changed:
                return
            notify(page.user, previous)
        except OSError as exc:
            self.failures += 1
            delay = min(30, 2 ** min(5,self.failures))
            self.retry_at = time.monotonic() + delay
            page.statusBar().showMessage(f'Нет связи с сервером. Повтор через {delay} с. Изменения ещё не синхронизированы.')
            return
        except ValueError as exc:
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
    session.cache_enabled = os.name == "nt"


def store_photo(row, path):
    if session:
        row['image'] = base64.b64encode(Path(path).read_bytes()).decode()
        row['photo'] = path


def new_id():
    return secrets.randbelow(2_000_000_000)+1
