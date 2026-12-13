import base64, json, sqlite3, sys, secrets, zipfile, time
from pathlib import Path
from contextlib import closing

def build():
    with closing(sqlite3.connect("file:data/murteka.db?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        users = [dict(r) for r in db.execute("select id,login,role,name,phone,photo,site,telegram,vk,about,first_name,last_name,nick from users where role='shelter' or login='user1'")]
        pets = [dict(r) for r in db.execute("select shelter_id,name,kind,breed,age,sex,description,photo,extra from pets")]
        for p in pets:
            extra = json.loads(p.pop('extra') or '{}')
            if extra.get('age_unit'):
                p['age_unit'] = extra['age_unit']
            p.update(status='свободен', archived=False)
        for r in users + pets:
            photo = r.pop('photo')
            if photo:
                r['image'] = base64.b64encode(Path(photo).read_bytes()).decode()
            for k in list(r):
                if r[k] is None:
                    del r[k]
        with zipfile.ZipFile('murteka-catalog.pyz','w',zipfile.ZIP_DEFLATED) as z:
            z.write(__file__, '__main__.py')
            z.writestr('catalog.json',json.dumps([users,pets],ensure_ascii=False))

def install():
    root = Path.cwd()
    db = root/'data/online.sqlite3'
    if not db.is_file() or not (root/'server.py').is_file():
        sys.exit('Run from ~/murteka with an existing online database')
    sys.path.insert(0,str(root))
    import server
    with zipfile.ZipFile(sys.argv[0]) as z:
        users,pets = json.loads(z.read('catalog.json'))
    passwords = {}
    with closing(sqlite3.connect(db,timeout=15)) as c, c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute("select 1 from records where kind!='USERS'").fetchone():
            sys.exit('Existing catalog or activity. Nothing changed.')
        old = [json.loads(row[0]) for row in c.execute("select body from records where kind='USERS'")]
        if any(u['role']!='shelter' for u in old):
            sys.exit('Existing personal account. Nothing changed.')
        backup = db.with_name('before-catalog-%s.sqlite3'%time.time_ns())
        with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(backup)) as dest:
            src.backup(dest)
        ids = {}
        def add(kind,row):
            server.pack_media(c,kind,row,True)
            c.execute('insert into records values(?,?,?)',(kind,row['id'],json.dumps(row,ensure_ascii=False)))
        for u in users:
            if any(o['login'].casefold()==u['login'].casefold() or o['name'].casefold()==u['name'].casefold() for o in old):
                sys.exit('Conflict: '+u['login']+'. Nothing changed.')
            server.check_account_phone(u['phone'],old)
            ids[u['id']] = u['id'] = len(old)+1
            password = 'M7' + secrets.token_hex(10)
            passwords[u['login']] = password
            u.update(server.password_fields(password))
            add('USERS',u)
            old.append(u)
        for i,p in enumerate(pets,1):
            p.update(id=i,shelter_id=ids[p['shelter_id']])
            add('PETS',p)
        c.execute('update revision set version=version+1 where id=1')
    print('Imported',len(users),'accounts and',len(pets),'pets. Backup:',backup)
    for login,password in passwords.items():
        print(login,password)

if __name__=='__main__':
    if zipfile.is_zipfile(sys.argv[0]):
        install()
    else:
        build()
