"""Read-only Windows cache. Only public catalog fields and session-bound favorites."""
import json
import time
import tempfile
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import remembered


def fingerprint(saved):
    return sha256(saved[1].encode()).hexdigest() if saved else None


def write(url, rows, media, saved, previous=None):
    path = remembered.location(url).with_suffix('.catalog')
    pets = [{k:p[k] for k in ('id','shelter_id','name','kind','breed','sex','age','age_unit',
                              'description','status','image') if k in p}
            for p in rows['PETS'] if not p.get('archived')]
    shelters = [{k:s[k] for k in ('id','name','role','image','phone','site','vk','telegram','about','address') if k in s}
                for s in rows['USERS'] if s['role']=='shelter']
    ratings = [dict(shelter_id=r['shelter_id'],rating=r['rating'],id=r['id']) for r in rows['REVIEWS']]
    images = {r['image']:media[r['image']] for r in pets+shelters if r.get('image')}
    doc = dict(url=url,at=time.time(),pets=pets,shelters=shelters,ratings=ratings,images=images)
    if saved:
        me = next((u for u in rows['USERS'] if u['id']==saved[0] and u['role']=='user'),None)
        if me:
            doc.update(owner=fingerprint(saved),favorites=me.get('favorites',[]))
    # Media keys are content hashes. Chat-only syncs need no disk write.
    stamp = sha256(json.dumps([pets,shelters,ratings,doc.get('owner'),doc.get('favorites'),
                              int(doc['at']//86400)],sort_keys=True).encode()).digest()
    if stamp == previous and path.exists():
        return stamp
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        file = Path(temp)/'catalog'
        file.write_bytes(remembered.protect(json.dumps(doc,ensure_ascii=False).encode()))
        file.replace(path)
    return stamp


def read(url, saved, tables):
    path = remembered.location(url).with_suffix('.catalog')
    try:
        doc = json.loads(remembered.protect(path.read_bytes(),True))
        if doc['url']!=url or not 0 <= time.time()-doc['at'] < 30*86400:
            return None
        state = {k:[] for k in tables}
        state.update(PETS=doc['pets'],USERS=doc['shelters'],REVIEWS=doc['ratings'])
        user = dict(role='guest',id=0,name='Гость',phone='',offline=True,
                    cached_at=datetime.fromtimestamp(doc['at']).strftime('%d.%m %H:%M'))
        if saved and doc.get('owner')==fingerprint(saved):
            user['favorites'] = doc['favorites']
        return user,dict(state=state,media=doc['images'],revision=-1)
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        return None
