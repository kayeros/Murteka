"""Email ownership confirmation and password recovery for Murteka."""
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from urllib.request import Request, urlopen


def init(con):
    con.execute('CREATE TABLE IF NOT EXISTS recovery_mail(uid INTEGER PRIMARY KEY, address TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS mail_codes(uid INTEGER, purpose TEXT, address TEXT, digest TEXT, issued BIGINT, tries INTEGER, PRIMARY KEY(uid,purpose))')


def deliver(address, code, purpose):
    action = 'Подтверждение почты' if purpose == 'bind' else 'Восстановление пароля'
    body = dict(sender=dict(name='Муртека',email=os.environ['MURTEKA_FROM']),
                to=[dict(email=address)],subject='Муртека · '+action,
                textContent=f'{action}. Ваш код: {code}\nОн действует 15 минут. Никому его не сообщайте. Если это не вы, проигнорируйте письмо.')
    req = Request('https://api.brevo.com/v3/smtp/email',json.dumps(body).encode(),
                  {'api-key':os.environ['BREVO_API_KEY'],'Content-Type':'application/json'})
    with urlopen(req,timeout=8) as response:
        if response.status != 201:
            raise OSError('Mail not accepted')


def handle(con,op,payload,me,users,run,verify,password_fields):
    if not os.getenv('MURTEKA_FROM') or not os.getenv('BREVO_API_KEY'):
        raise ValueError('Почтовый сервис пока не подключён.')
    purpose = 'bind' if op.startswith('bind') else 'reset'
    now = int(time.time())
    error = {'error':'Код неверный или устарел. Запросите новый код.'}
    if purpose == 'bind':
        user = me
        verify(user,payload['proof'])
        address = payload['email'].strip()
        if len(address)>254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',address):
            raise ValueError('Проверьте адрес почты')
    else:
        login = payload['login'].strip().casefold()
        user = next((u for u in users if u['login'].casefold()==login),None)
        row = run(con,'SELECT address FROM recovery_mail WHERE uid=?',(user['id'] if user else -1,)).fetchone()
        if not row:
            return {} if op.endswith('request') else error
        address = row[0]
    uid = user['id']
    args = (uid,purpose)
    old = run(con,'SELECT address,digest,issued,tries FROM mail_codes WHERE uid=? AND purpose=?',args).fetchone()
    if op.endswith('request'):
        if old and old[2] > now-60:
            return {}
        run(con,'DELETE FROM mail_codes WHERE issued<=?',(now-900,))
        if run(con,'SELECT count(*) FROM mail_codes WHERE issued>?',(now-60,)).fetchone()[0]>=10:
            raise ValueError('Повторите попытку через минуту.')
        code = secrets.token_hex(8)
        digest = hashlib.sha256(code.encode()).hexdigest()
        run(con,'DELETE FROM mail_codes WHERE uid=? AND purpose=?',args)
        run(con,'INSERT INTO mail_codes VALUES(?,?,?,?,?,0)',args+(address,digest,now))
        return {'_mail': (address,code,purpose)}
    if not old or old[2]<=now-900 or old[3]>=5 or old[0]!=address:
        return error
    actual = hashlib.sha256(payload['code'].strip().lower().encode()).hexdigest()
    if not hmac.compare_digest(actual,old[1]):
        run(con,'UPDATE mail_codes SET tries=tries+1 WHERE uid=? AND purpose=?',args)
        return error
    if purpose=='bind':
        run(con,'DELETE FROM recovery_mail WHERE uid=?',(uid,))
        run(con,'INSERT INTO recovery_mail VALUES(?,?)',(uid,address))
    else:
        user.update(password_fields(payload['password']))
        run(con,'UPDATE records SET body=? WHERE kind=? AND id=?',(json.dumps(user,ensure_ascii=False,sort_keys=True),'USERS',uid))
        run(con,'DELETE FROM sessions WHERE uid=?',(uid,))
    run(con,'DELETE FROM mail_codes WHERE uid=?',(uid,))
    return {'ok':True}
