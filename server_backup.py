"""SQLite snapshots for the hosted instance. No network transfers."""
import os
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def snapshot(db, directory, day=None):
    folder = Path(directory)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    day = day or datetime.now(timezone.utc).date()
    target = folder / f'murteka-{day.isoformat()}.sqlite3'
    if target.exists():
        return target
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        path = Path(temp) / 'snapshot.db'
        with closing(sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro', uri=True)) as src, closing(sqlite3.connect(path)) as dst:
            src.backup(dst, pages=128)
            tables = {r[0] for r in dst.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {'records','media','revision'} <= tables:
                raise RuntimeError('Unexpected database')
            with dst:
                for table in ('sessions','mail_codes','sync_receipts'):
                    if table in tables:
                        dst.execute('DELETE FROM '+table)
            dst.execute('VACUUM')
            if dst.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise RuntimeError('Invalid backup')
        os.chmod(path,0o600)
        path.replace(target)
    for old in sorted(folder.glob('murteka-????-??-??.sqlite3'))[:-7]:
        old.unlink(missing_ok=True)
    return target
