"""Муртека. Сервер для небольшой группы, запускается за HTTPS-прокси."""
import base64
import logging
import server_mail
from server_backup import snapshot as backup_database
import hashlib
import hmac
import re
from functools import lru_cache
from io import BytesIO
import json
import os
import secrets
import sqlite3
import time
from wsgiref.simple_server import WSGIServer

from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from validators import check_account_phone, check_name, check_no_special, check_new_password

TABLES = ('USERS', 'PETS', 'RENTALS', 'ADOPTIONS', 'REVIEWS', 'COMPLAINTS', 'MESSAGES')
DB = Path(os.getenv('MURTEKA_DB', 'data/online.sqlite3'))
LIMIT = 16 * 1024 * 1024


class LocalServer(WSGIServer):
    request_queue_size = 128


def require(ok, message='Операция недоступна'):
    if not ok:
        raise ValueError(message)


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()


def password_fields(password):
    check_new_password(password)
    salt = secrets.token_hex(16)
    return dict(salt=salt, digest=password_hash(password, salt))


def verify(user, password):
    digest = password_hash(password, user['salt'] if user else '00'*16)
    require(user and hmac.compare_digest(user['digest'], digest), 'Неверный логин или пароль')


def view(state, user):
    uid = user.get('id')
    result = {k: [] for k in TABLES}
    pets = {p['id']: p for p in state['PETS']}
    linked = set()
    for table in ('RENTALS', 'ADOPTIONS'):
        for req in state[table]:
            if uid in (req['user_id'], pets[req['pet_id']]['shelter_id']):
                result[table].append(req)
                linked.add(req['user_id'])
    result['PETS'] = [p for p in pets.values() if not p.get('archived') or p['shelter_id'] == uid
                      or any(r['pet_id'] == p['id'] for k in ('RENTALS','ADOPTIONS') for r in result[k])]
    result['REVIEWS'] = state['REVIEWS']
    result['MESSAGES'] = [m for m in state['MESSAGES'] if uid in (m['recipient_id'], m['sender_id'])]
    result['COMPLAINTS'] = [c for c in state['COMPLAINTS'] if c['user_id'] == uid]
    authors = {r['user_id'] for r in state['REVIEWS']}
    for row in state['USERS']:
        if row['id'] == uid:
            public = set(row) - {'salt','digest','moderator'}
        elif row['role'] == 'shelter':
            public = {'id','role','name','phone','site','telegram','vk','about','image','address'}
        elif row['id'] in linked:
            public = {'id','role','name','phone','telegram','vk','image','nick'}
        elif row['id'] in authors or (user.get('role') == 'user' and row['role'] == 'user'):
            public = {'id','role','name'}
            if uid is not None:
                public.update(('image','nick'))
        else:
            continue
        if uid is not None and row.get('public_about') is True:
            public.add('about')
        if uid is not None and row.get('public_telegram') is True:
            public.update(('telegram','public_telegram'))
        result['USERS'].append({k: row[k] for k in public if k in row})
    return result


def is_admin(user):
    logins = os.getenv('MURTEKA_ADMIN_LOGINS', '').casefold().split(',')
    return user.get('role') == 'user' and user['login'].casefold() in {login.strip() for login in logins}


def audit(con, user, action, target=''):
    run(con, 'INSERT INTO audit VALUES(?,?,?,?,?,?)',
        (secrets.token_hex(16), datetime.now(timezone.utc).isoformat(), user['id'], user['login'], action, target))


def request_account_help(con, payload, users):
    login = payload['login'].strip().casefold()
    require(0 < len(login) <= 64)
    user = next((row for row in users if row['login'].casefold() == login), None)
    if user:
        now = datetime.now(timezone.utc)
        cutoff = (now - timedelta(hours=1)).isoformat()
        category = 'Восстановление доступа'
        recent = run(con, 'SELECT 1 FROM feedback WHERE uid=? AND category=? AND at>=? LIMIT 1',
                     (user['id'], category, cutoff)).fetchone()
        if not recent:
            ticket = secrets.token_hex(16)
            run(con, 'INSERT INTO feedback VALUES(?,?,?,?,?,?,?,?)',
                (ticket, user['id'], now.isoformat(), category,
                 'Пользователь не может войти. Личность отправителя не подтверждена.', 'Новая', '', None))
            audit(con, dict(id=0, login=''), 'Запрос восстановления без входа', '@' + user['login'])
    return {'ok': True}


AUDIT_OBJECTS = {
    'USERS': 'Профиль', 'PETS': 'Питомец', 'RENTALS': 'Заявка на опеку',
    'ADOPTIONS': 'Заявка на усыновление', 'REVIEWS': 'Отзыв',
    'COMPLAINTS': 'Жалоба', 'MESSAGES': 'Сообщение',
}


def audit_change(con, actor, state, table, row, previous):
    before = json.loads(previous) if previous else {}
    action = 'Добавлено' if previous is None else 'Изменено'
    target = f"{AUDIT_OBJECTS[table]} №{row['id']}"
    if table in ('RENTALS', 'ADOPTIONS'):
        pet = next(p for p in state['PETS'] if p['id'] == row['pet_id'])
        shelter = next(u for u in state['USERS'] if u['id'] == pet['shelter_id'])
        applicant = next(u for u in state['USERS'] if u['id'] == row['user_id'])
        target += f" · @{applicant['login']} · {pet['name']} · {shelter['name']}"
        if previous is None:
            action = 'Подана заявка'
        if row['status'] != before.get('status'):
            action += ' · ' + row['status']
    elif table == 'PETS':
        target += ' · ' + row['name']
        if row['status'] != before.get('status'):
            action += ' · ' + row['status']
    elif table == 'MESSAGES' and previous is None:
        action = 'Отправлено сообщение'
        peer = next(u for u in state['USERS'] if u['id'] == row['recipient_id'])
        target += ' · получатель @' + peer['login']
    audit(con, actor, action, target)


def support(con, op, payload, me, state):
    require(me, 'Войдите заново.')
    admin = is_admin(me)
    if op == 'feedback_send':
        category, message = payload['category'], payload['message'].strip()
        require(category in ('Ошибка', 'Предложение', 'Жалоба', 'Другое') and 0 < len(message) <= 2000)
        ticket = payload['ticket']
        require(isinstance(ticket, str) and re.fullmatch(r'[0-9a-f]{32}', ticket))
        photo = payload.get('photo', '')
        require(isinstance(photo, str) and len(photo) <= 699052, 'Фото должно быть до 512 КБ.')
        if photo:
            raw = base64.b64decode(photo, validate=True)
            require(len(raw) <= 512*1024 and raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9'),
                    'Нужна фотография JPEG до 512 КБ.')
        existing = run(con, 'SELECT uid, category, message FROM feedback WHERE id=?', (ticket,)).fetchone()
        if existing:
            require(tuple(existing) == (me['id'], category, message))
            stored = run(con, 'SELECT photo FROM feedback_photos WHERE ticket=?', (ticket,)).fetchone()
            require((stored[0] if stored else '') == photo)
            return {}
        run(con, 'INSERT INTO feedback VALUES(?,?,?,?,?,?,?,?)',
            (ticket, me['id'], datetime.now(timezone.utc).isoformat(), category, message, 'Новая', '', None))
        if photo:
            run(con, 'INSERT INTO feedback_photos VALUES(?,?)', (ticket, photo))
        audit(con, me, 'Отправлено обращение', ticket)
        return {}
    if op == 'feedback_photo':
        row = run(con, 'SELECT f.uid, p.photo FROM feedback f JOIN feedback_photos p ON p.ticket=f.id WHERE f.id=?',
                  (payload['ticket'],)).fetchone()
        require(row and (row[0] == me['id'] or admin), 'Фото недоступно.')
        return {'photo': row[1]}
    if op == 'feedback_audit':
        require(admin, 'Доступно администраторам.')
        offset = payload.get('offset', 0)
        require(type(offset) is int and 0 <= offset <= 10000000)
        login = payload.get('login', '').strip().casefold()
        require(len(login) <= 64)
        if login:
            rows = run(con, 'SELECT at, actor, action, target FROM audit WHERE LOWER(actor)=? ORDER BY at DESC, id DESC LIMIT 101 OFFSET ?',
                       (login, offset)).fetchall()
        else:
            rows = run(con, 'SELECT at, actor, action, target FROM audit ORDER BY at DESC, id DESC LIMIT 101 OFFSET ?', (offset,)).fetchall()
        return dict(entries=[dict(zip(('at','actor','action','target'), row)) for row in rows[:100]], more=len(rows)>100)
    if op == 'feedback_reply':
        require(admin, 'Доступно администраторам.')
        status, reply = payload['status'], payload['reply'].strip()
        require(status in ('Новая', 'В работе', 'Закрыта') and 0 < len(reply) <= 2000)
        ticket = payload['ticket']
        if payload['source'] == 'complaint':
            complaint = next((row for row in state['COMPLAINTS'] if row['id'] == ticket), None)
            require(complaint, 'Жалоба не найдена.')
            require((complaint['status'], complaint.get('reply', '')) == (payload['previous_status'], payload['previous_reply']),
                    'Обращение уже изменилось. Обновите список.')
            complaint.update(status=status, reply=reply, reviewer_id=me['id'])
            run(con, "UPDATE records SET body=? WHERE kind='COMPLAINTS' AND id=?",
                (json.dumps(complaint, ensure_ascii=False, sort_keys=True), ticket))
            con.execute('UPDATE revision SET version=version+1')
        else:
            require(payload['source'] == 'feedback')
            updated = run(con, 'UPDATE feedback SET status=?, reply=?, reviewer_id=? WHERE id=? AND status=? AND reply=?',
                          (status, reply, me['id'], ticket, payload['previous_status'], payload['previous_reply']))
            require(updated.rowcount == 1, 'Обращение уже изменилось. Обновите список.')
        audit(con, me, 'Ответ на обращение · ' + status, f"{payload['source']}:{ticket}")
        return {}
    require(op == 'feedback_list')
    queue = payload.get('queue') is True
    require(not queue or admin, 'Доступно администраторам.')
    sql = ('SELECT f.id, f.uid, f.at, f.category, f.message, f.status, f.reply, p.ticket IS NOT NULL '
           'FROM feedback f LEFT JOIN feedback_photos p ON p.ticket=f.id')
    rows = run(con, sql if queue else sql + ' WHERE f.uid=?', () if queue else (me['id'],))
    tickets = [dict(zip(('id','uid','at','category','message','status','reply','has_photo'), row), source='feedback')
               for row in rows]
    names = {u['id']: u['name'] for u in state['USERS'] if u['role'] == 'shelter'}
    for row in state['COMPLAINTS']:
        if queue or row['user_id'] == me['id']:
            tickets.append(dict(id=row['id'], uid=row['user_id'], at=row.get('submitted_on', ''),
                                category='Жалоба на приют · ' + names.get(row['shelter_id'], str(row['shelter_id'])),
                                message=row['reason'] + '\n' + row['text'], status=row['status'],
                                reply=row.get('reply', ''), source='complaint'))
    if queue:
        logins = {u['id']: u['login'] for u in state['USERS']}
        for ticket in tickets:
            ticket['author'] = logins.get(ticket['uid'], str(ticket['uid']))
    return dict(tickets=sorted(tickets, key=lambda row: row['at'], reverse=True), admin=admin, photos=True)


def apply(state, user, table, identity, before, after):
    uid = user['id']
    shelter = user['role'] == 'shelter'
    require(table in TABLES and type(identity) is int and 0 < identity < 2**31)
    rows = state[table]
    old = next((r for r in rows if r['id'] == identity), None)
    if after is None:
        require(table == 'REVIEWS' and old and old['user_id'] == uid and before == old)
        rows.remove(old)
        return
    require(isinstance(after, dict) and after['id'] == identity)
    if old == after:
        return
    if old is None:
        require(before is None)
    else:
        require(before is not None, 'Запись уже существует. Обновите данные.')
    fields = {k for k in set(after) | set(before or {}) if after.get(k) != (before or {}).get(k)}
    if old:
        require(all(old.get(k) == before.get(k) or old.get(k) == after.get(k) for k in fields),
                'Запись изменилась на другом устройстве. Обновите данные.')
    row = dict(old or {})
    row.update({k: after[k] for k in fields if k in after})
    for k in fields - after.keys():
        row.pop(k, None)
    for key in ('name','breed','description','about','sex','site','telegram','vk','nick','email',
                'phone','address','first_name','last_name','body','text','reply','reason','decision_reason'):
        if key in row:
            require(isinstance(row[key], str) and len(row[key]) <= 10000)
    if table == 'USERS':
        require(identity == uid and fields <= set('name phone site telegram vk about address first_name last_name nick email public_about public_telegram favorites seen_notices image'.split()))
        if 'address' in fields:
            require(user['role'] == 'shelter' and isinstance(row.get('address'), str) and len(row['address']) <= 200)
        check_account_phone(row['phone'], rows, uid)
        check_name(row['name'], 'Имя', '-«»')
        for key in ('favorites','seen_notices'):
            require(isinstance(row.get(key, []), list) and all(type(x) is (int if key == 'favorites' else str) for x in row.get(key, [])))
    elif table == 'PETS':
        require(shelter and row['shelter_id'] == uid and (not old or old['shelter_id'] == uid))
        require(fields <= set('id shelter_id name kind breed age age_unit sex description status archived image'.split()))
        check_name(row['name'])
        require('breed' in row and 'description' in row and 'sex' in row)
        require(row['kind'] in ('Собака','Кошка') and type(row['age']) is int and 0 < row['age'] < 30)
        require(row['status'] in ('свободен','на опеке','усыновлён','временно недоступен'))
        require(old or row['status'] == 'свободен')
        require(not old or old['status'] != 'усыновлён' or row['status'] == 'усыновлён')
    elif table in ('RENTALS','ADOPTIONS'):
        pet = next(p for p in state['PETS'] if p['id'] == row['pet_id'])
        if not old:
            require(not shelter and row['user_id'] == uid and row['status'] == 'ожидает')
            require(not row.get('extensions') and not row.get('decision_reason'))
            if row.get('events'):
                require(len(row['events']) == 1 and row['events'][0]['type'] == 'ожидает')
            require(pet['status'] == 'свободен' and not pet.get('archived'), 'Питомец уже занят')
            require(not any(r['pet_id'] == pet['id'] and r['user_id'] == uid and r['status'] == 'ожидает' for r in rows),
                    'Заявка уже отправлена')
            if table == 'RENTALS':
                start = date.fromisoformat(row['date_from'])
                require(start >= date.today() and 1 <= (date.fromisoformat(row['date_to']) - start).days <= 30)
            else:
                require(row['consent']['accepted'] is True and row['consent']['shelter_id'] == pet['shelter_id'])
        else:
            require(fields <= set('status events initial_status decision_reason returned_on extensions date_to'.split()))
            if not shelter:
                require(old['user_id'] == uid and old['status'] == 'ожидает' and row['status'] == 'отозвана')
                require(fields <= {'status','events','initial_status'})
            else:
                require(pet['shelter_id'] == uid)
                require((old['status'] == 'ожидает' and row['status'] in ('одобрено','отклонено')) or
                        (table == 'RENTALS' and old['status'] == 'одобрено' and row['status'] in ('завершена','одобрено')))
        require(isinstance(row.get('events', []),list))
        for event in row.get('events', []):
            datetime.fromisoformat(event['at'])
            require(isinstance(event['type'],str) and isinstance(event.get('reason',''),str))
        if old:
            previous = old.get('events', [])
            events = row.get('events', [])
            require(events[:len(previous)] == previous)
            if events:
                expected = 'продлена' if old['status'] == row['status'] else row['status']
                require(len(events) == len(previous)+1 and events[-1]['type'] == expected)
        if table == 'RENTALS':
            date.fromisoformat(row['date_to'])
    elif table == 'MESSAGES':
        if old:
            require(old['recipient_id'] == uid and fields <= {'read_at'} and row.get('read_at'))
        else:
            require(fields <= {'id','sender_id','recipient_id','sent_at','body','photo_data'} and row['sender_id'] == uid)
            peer = next(p for p in state['USERS'] if p['id'] == row['recipient_id'])
            require(peer['id'] != uid)
            if user['role'] != peer['role']:
                sid, applicant = (uid,peer['id']) if shelter else (peer['id'],uid)
                ids = {p['id'] for p in state['PETS'] if p['shelter_id'] == sid}
                require(any(r['pet_id'] in ids and r['user_id'] == applicant for k in ('RENTALS','ADOPTIONS') for r in state[k]))
            require(0 < len(row['body'].strip()) <= 2000)
            datetime.fromisoformat(row['sent_at'])
    else:
        require(any(p['role']=='shelter' and p['id']==row['shelter_id'] for p in state['USERS']))
        if table == 'COMPLAINTS' and old:
            require(False, 'Обрабатывайте жалобы в разделе «Обратная связь».')
        else:
            require(not shelter and row['user_id'] == uid and (not old or old['user_id'] == uid))
            require(not any(r['id'] != identity and r['user_id']==uid and r['shelter_id']==row['shelter_id'] for r in rows))
            if table == 'REVIEWS':
                require(fields <= {'id','user_id','shelter_id','rating','text','photo_data'} and 1 <= row['rating'] <= 5)
            else:
                require(fields <= {'id','user_id','shelter_id','status','reason','text','submitted_on'}
                        and row['status'] == 'Новая' and 0 < len(row['text'].strip()) <= 500)
    if old is None:
        rows.append(row)
    else:
        old.clear()
        old.update(row)


def run(conn, sql, args=()):
    return conn.execute(sql.replace('?', '%s') if not isinstance(conn, sqlite3.Connection) else sql, args)


def connect():
    url = os.getenv('DATABASE_URL')
    if url:
        import psycopg
        return psycopg.connect(url, sslmode='require', connect_timeout=10, prepare_threshold=None)
    require(not os.getenv('RENDER'), 'На Render требуется DATABASE_URL')
    DB.parent.mkdir(exist_ok=True, parents=True)
    return sqlite3.connect(DB, timeout=10)


def init():
    with closing(connect()) as con, con:
        if not isinstance(con, sqlite3.Connection):
            con.execute('CREATE SCHEMA IF NOT EXISTS murteka')
            con.execute('REVOKE ALL ON SCHEMA murteka FROM PUBLIC, anon, authenticated')
            con.execute('SET search_path TO murteka')
        server_mail.init(con)
        con.execute('CREATE TABLE IF NOT EXISTS records (kind TEXT, id INTEGER, body TEXT NOT NULL, PRIMARY KEY(kind,id))')
        con.execute('CREATE TABLE IF NOT EXISTS media (digest TEXT PRIMARY KEY, content TEXT NOT NULL)')
        con.execute('CREATE TABLE IF NOT EXISTS sessions (key_hash TEXT PRIMARY KEY, uid INTEGER, expires BIGINT)')
        con.execute('CREATE TABLE IF NOT EXISTS revision (id INTEGER PRIMARY KEY, version BIGINT)')
        con.execute('CREATE TABLE IF NOT EXISTS feedback (id TEXT PRIMARY KEY, uid INTEGER, at TEXT, category TEXT, message TEXT, status TEXT, reply TEXT, reviewer_id INTEGER)')
        con.execute('CREATE TABLE IF NOT EXISTS feedback_photos (ticket TEXT PRIMARY KEY, photo TEXT NOT NULL)')
        con.execute('CREATE TABLE IF NOT EXISTS audit (id TEXT PRIMARY KEY, at TEXT, uid INTEGER, actor TEXT, action TEXT, target TEXT)')
        con.execute('CREATE INDEX IF NOT EXISTS audit_at ON audit(at, id)')
        con.execute('INSERT INTO revision VALUES(1,0) ON CONFLICT DO NOTHING')


def pack_media(con, table, row, store):
    if not row:
        return
    field = 'photo_data' if table in ('REVIEWS','MESSAGES') else 'image'
    if not row.get(field):
        return
    require(table in ('PETS','USERS','REVIEWS','MESSAGES'))
    content = row[field]
    if not store and table in ('PETS','USERS') and re.fullmatch(r'[0-9a-f]{64}', content):
        return
    raw = base64.b64decode(content,validate=True)
    require(len(raw) <= 8*1024*1024, 'Слишком большое фото')
    if table == 'MESSAGES':
        require(len(raw)<=512*1024 and raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9'), 'Нужна фотография JPEG до 512 КБ')
    digest = hashlib.sha256(raw).hexdigest()
    if store:
        run(con,'INSERT INTO media VALUES(?,?) ON CONFLICT DO NOTHING',(digest,content))
    row[field] = digest


@lru_cache(maxsize=64)
def thumbnail(digest, encoded):
    try:
        from PIL import Image, ImageOps
        with Image.open(BytesIO(base64.b64decode(encoded))) as image:
            if image.width * image.height > 32_000_000:
                return encoded
            image = ImageOps.exif_transpose(image)
            image.thumbnail((480, 480), Image.Resampling.LANCZOS)
            output = BytesIO()
            if 'A' in image.getbands() or 'transparency' in image.info:
                image.convert('RGBA').save(output, 'PNG', optimize=True)
            else:
                image.convert('RGB').save(output, 'JPEG', quality=81, optimize=True)
        return min((encoded, base64.b64encode(output.getvalue()).decode()), key=len)
    except (ImportError, OSError, ValueError):
        return encoded


def process(con, op, payload, token):
    if isinstance(con,sqlite3.Connection):
        read_only = op in ('guest', 'pet_photo') or (op == 'sync' and not payload.get('changes'))
        con.execute('BEGIN' if read_only else 'BEGIN IMMEDIATE')
    else:
        con.execute('SET search_path TO murteka')
        con.execute('LOCK TABLE revision IN EXCLUSIVE MODE')
    revision = con.execute('SELECT version FROM revision WHERE id=1').fetchone()[0]
    user_id = None
    if op not in ('register','login','guest','reset_request','reset_confirm','feedback_recovery') and (op != 'pet_photo' or token):
        hashed = hashlib.sha256(token.encode()).hexdigest()
        session = run(con,'SELECT uid FROM sessions WHERE key_hash=? AND expires>?',(hashed, int(time.time()))).fetchone()
        require(session, 'Сеанс истёк. Войдите заново.')
        user_id = session[0]
        if op == 'logout':
            run(con,'DELETE FROM sessions WHERE key_hash=?',(hashed,))
            return {}
        if op == 'sync' and not payload.get('changes') and payload.get('revision') == revision:
            return dict(revision=revision)
    state = {k: [] for k in TABLES}
    original = {}
    for table, identity, raw in con.execute('SELECT kind,id,body FROM records ORDER BY id'):
        state[table].append(json.loads(raw))
        original[table,identity] = raw
    users = state['USERS']
    me = next((u for u in users if u['id'] == user_id), {})
    if op == 'feedback_recovery':
        return request_account_help(con, payload, users)
    if op in ('feedback_send','feedback_reply','feedback_list','feedback_audit','feedback_photo'):
        return support(con, op, payload, me, state)
    result = {}
    if op == 'pet_photo':
        pet = next((p for p in view(state, me)['PETS'] if p['id'] == payload.get('id')), None)
        require(pet and pet.get('image'), 'Фото недоступно')
        photo = run(con,'SELECT content FROM media WHERE digest=?',(pet['image'],)).fetchone()
        require(photo, 'Фото недоступно')
        return dict(image=photo[0],digest=pet['image'])
    if op in ('reset_request','reset_confirm','bind_request','bind_confirm'):
        result = server_mail.handle(con,op,payload,me,users,run,verify,password_fields)
        if op == 'reset_confirm' and result.get('ok'):
            account = next(u for u in users if u['login'].casefold() == payload['login'].strip().casefold())
            audit(con, account, 'Пароль восстановлен по почте')
        return result
    if op in ('login','register'):
        login = payload['login'].strip()
        match = next((u for u in users if u['login'].casefold()==login.casefold()),None)
        if op == 'register':
            require(not match and 1 <= len(login) <= 64,'Логин занят или не подходит')
            check_no_special(login,'Логин')
            role = payload['role']
            require(role in ('user','shelter'))
            name = check_name(payload['name'].strip(), 'Имя', '-«»')
            require(len(name)<=100)
            check_account_phone(payload['phone'], users)
            users.append(dict(id=len(users)+1, login=login, role=role, name=name, phone=payload['phone'],
                              **password_fields(payload['password'])))
            audit(con, users[-1], 'Регистрация')
        else:
            verify(match, payload['password'])
            me = match
            key = secrets.token_urlsafe(32)
            run(con,'DELETE FROM sessions WHERE expires<=?', (int(time.time()),))
            run(con,'INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(key.encode()).hexdigest(),me['id'],int(time.time())+86400*(30 if payload.get('remember') is True else 1)))
            result.update(token=key, uid=me['id'])
            audit(con, me, 'Вход')
    elif op == 'password':
        verify(me, payload['proof'])
        me.update(password_fields(payload['password']))
        run(con,'DELETE FROM mail_codes WHERE uid=?',(user_id,))
        run(con,'DELETE FROM sessions WHERE uid=? AND key_hash<>?',(user_id,hashed))
        audit(con, me, 'Пароль изменён')
    elif op == 'sync':
        for table, identity, before, after in payload.get('changes', []):
            pack_media(con, table, before, False)
            pack_media(con, table, after, True)
            apply(state, me, table, identity, before, after)
        # Another applicant may have submitted after the shelter loaded its screen.
        adopted = {r['pet_id'] for r in state['ADOPTIONS'] if r['status']=='одобрено'}
        for pending in state['RENTALS'] + state['ADOPTIONS']:
            if pending['pet_id'] in adopted and pending['status']=='ожидает':
                pending.update(status='отклонено',decision_reason='Питомец уже усыновлён')
                pending.setdefault('initial_status','ожидает')
                pending.setdefault('events',[]).append(dict(type='отклонено',at=datetime.now().isoformat(),
                                                             reason=pending['decision_reason']))
        occupied = {}
        for table, status in (('RENTALS','на опеке'),('ADOPTIONS','усыновлён')):
            for row in state[table]:
                if row['status'] == 'одобрено':
                    require(row['pet_id'] not in occupied, 'Питомец уже занят')
                    occupied[row['pet_id']] = status
        for pet in state['PETS']:
            require(occupied.get(pet['id']) == (pet['status'] if pet['status'] in ('на опеке','усыновлён') else None),
                    'Обновите данные о питомце')
    else:
        require(op == 'guest')
    dirty = False
    if op in ('login','guest') or (op=='sync' and not payload.get('changes')):
        original.clear()
        changed_tables = ()
    else:
        changed_tables = state.items()
    for table, rows in changed_tables:
        for row in rows:
            raw = json.dumps(row, ensure_ascii=False, sort_keys=True)
            previous = original.pop((table,row['id']),None)
            if raw != previous:
                run(con,'INSERT INTO records VALUES (?,?,?) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body',
                    (table,row['id'],raw))
                if op == 'sync':
                    audit_change(con, me, state, table, row, previous)
                dirty = True
    for pair in original:
        run(con,'DELETE FROM records WHERE kind=? AND id=?',pair)
        if op == 'sync':
            audit(con, me, 'Удаление записи', f'{AUDIT_OBJECTS[pair[0]]} №{pair[1]}')
        dirty = True
    if dirty:
        if any(k in ('USERS','PETS','REVIEWS') for k,i,b,a in payload.get('changes', [])):
            used = {r[field] for k,field in [('PETS','image'),('USERS','image'),('REVIEWS','photo_data'),('MESSAGES','photo_data')]
                    for r in state[k] if r.get(field)}
            for digest, in con.execute('SELECT digest FROM media').fetchall():
                if digest not in used:
                    run(con,'DELETE FROM media WHERE digest=?',(digest,))
        con.execute('UPDATE revision SET version=version+1')
        revision += 1
    if op in ('sync','guest','login'):
        if op == 'sync':
            result['uid'] = user_id
        visible = view(state,me)
        known = set(payload.get('known', []))
        media = {}
        if payload.get('previews') is True:
            visible['PETS'] = [row.copy() for row in visible['PETS']]
        for table, field in [('PETS','image'),('USERS','image'),('REVIEWS','photo_data'),('MESSAGES','photo_data')]:
            for row in visible[table]:
                digest = row.get(field)
                if not digest or digest in known:
                    continue
                preview = payload.get('previews') is True and table in ('PETS','USERS')
                key = 'preview:' + digest if preview else digest
                if preview:
                    row[field] = key
                if key not in known and key not in media:
                    encoded = run(con,'SELECT content FROM media WHERE digest=?',(digest,)).fetchone()[0]
                    media[key] = thumbnail(digest, encoded) if preview else encoded
        result.update(state=visible, revision=revision, media=media)
    return result


def daily_backup():
    if os.getenv('DATABASE_URL') or not os.getenv('MURTEKA_BACKUPS'):
        return
    try:
        backup_database(DB, os.environ['MURTEKA_BACKUPS'])
    except (OSError, sqlite3.Error, RuntimeError):
        logging.exception('Murteka backup failed')


def application(env, respond):
    if env['REQUEST_METHOD'] in ('GET', 'HEAD') and env['PATH_INFO'] in {
        '/shelters/dobrye-ruki', '/shelters/verny-drug', '/shelters/myagkaya-lapka',
        '/shelters/pushistoe-serdtse', '/shelters/teply-dom', '/shelters/lapa-pomoschi',
    }:
        respond('302 Found', [
            ('Location', 'https://vkvideo.ru/video807566_169118280'),
            ('Cache-Control', 'no-store'),
            ('Content-Length', '0'),
        ])
        return [b'']
    status = '200 OK'
    try:
        if env['PATH_INFO'] == '/health':
            with closing(connect()) as con:
                if not isinstance(con,sqlite3.Connection):
                    con.execute('SET search_path TO murteka')
                require(con.execute('SELECT version FROM revision WHERE id=1').fetchone())
            payload = {'ok': True}
        else:
            length = int(env.get('CONTENT_LENGTH') or 0)
            require(env['REQUEST_METHOD']=='POST' and 0 < length <= LIMIT, 'Недопустимый размер запроса')
            body = json.loads(env['wsgi.input'].read(length))
            with closing(connect()) as con, con:
                payload = process(con, env['PATH_INFO'].strip('/'), body, env.get('HTTP_AUTHORIZATION','').removeprefix('Bearer '))
            mail = payload.pop('_mail',None)
            if mail:
                server_mail.deliver(*mail)
            if 'error' in payload:
                status = '400 Bad Request'
            daily_backup()
    except (ValueError,TypeError,StopIteration,KeyError,AttributeError,OverflowError,IndexError) as error:
        status = '400 Bad Request'
        payload = {'error': str(error) if type(error) is ValueError else 'Проверьте данные запроса'}
    except Exception as exc:
        logging.error('Murteka request failed: %s',type(exc).__name__)
        status = '503 Service Unavailable'
        payload = {'error':'Сервер временно недоступен'}
    respond(status,[('Content-Type','application/json; charset=utf-8'), ('Cache-Control','no-store')])
    return [json.dumps(payload,ensure_ascii=False).encode()]


if __name__ == '__main__':
    init()
    from wsgiref.simple_server import make_server
    with make_server('127.0.0.1', int(os.getenv('PORT','8080')), application,server_class=LocalServer) as httpd:
        httpd.serve_forever()
