"""Remember a single online session for the current Windows user."""
import ctypes as c
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile


class Blob(c.Structure):
    _fields_ = [('size', c.c_uint32), ('data', c.c_void_p)]


def protect(raw, decrypt=False):
    buffer = c.create_string_buffer(raw)
    src = Blob(len(raw), c.addressof(buffer))
    dst = Blob()
    api = c.windll.crypt32
    function = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not function(c.byref(src), None, None, None, None, 1, c.byref(dst)):
        raise c.WinError()
    try:
        return c.string_at(dst.data, dst.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(dst.data))


def location(url):
    return Path(os.environ['LOCALAPPDATA'])/'MurtekaSession'/(sha256(url.encode()).hexdigest()+'.bin')


def save(url, uid, token):
    path = location(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    encrypted = protect(json.dumps([url, uid, token]).encode())
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        file = Path(temp)/'session'
        file.write_bytes(encrypted)
        file.replace(path)


def load(url):
    try:
        host, uid, token = json.loads(protect(location(url).read_bytes(), True))
        if host == url and type(uid) is int and isinstance(token, str) and token:
            return uid, token
    except (OSError, ValueError, TypeError):
        return None


def forget(url):
    location(url).unlink(missing_ok=True)
