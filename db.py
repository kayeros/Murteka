"""Хранение данных Муртеки в SQLite (файл data/murteka.db).

Как это работает
----------------
Окна по-прежнему работают со списками из test_data.py (USERS, PETS, RENTALS, ...).
Модуль db.py делает так, чтобы эти списки не пропадали при перезапуске:

* init()  при запуске: если базы нет, создаёт её и кладёт туда стартовые данные из test_data.py;
          если база есть, загружает из неё данные в те же списки (на месте, ссылки не ломаются).
* save()  записывает изменения (новые, изменённые и удалённые строки) в базу.
          Если ничего не менялось, ничего не пишет, поэтому вызывать можно часто.

Сброс к стартовым данным: удалить файл murteka.db или выполнить `python db.py reset`.
Содержимое базы можно посмотреть в PyCharm (Database) или в программе DB Browser for SQLite.
"""
import json
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import test_data

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / 'data' / 'murteka.db'
OLD_DB_PATH = BASE_DIR / 'murteka.db'  # так база лежала раньше (в корне проекта)

# имя таблицы -> (имя списка в test_data, столбцы кроме id)
TABLES = {
    'users': ('USERS', ['login', 'password', 'role', 'name', 'phone', 'photo', 'site', 'telegram', 'vk',
                        'about', 'first_name', 'last_name', 'nick', 'email']),
    'pets': ('PETS', ['shelter_id', 'name', 'kind', 'breed', 'age', 'sex', 'description', 'status', 'photo']),
    'rentals': ('RENTALS', ['pet_id', 'user_id', 'date_from', 'date_to', 'status']),
    'adoptions': ('ADOPTIONS', ['pet_id', 'user_id', 'reason', 'phone', 'status']),
    'reviews': ('REVIEWS', ['shelter_id', 'user_id', 'rating', 'text']),
    'complaints': ('COMPLAINTS', ['shelter_id', 'user_id', 'reason', 'text']),
}

# Тип столбцов нужен только для красивой схемы: SQLite хранит значения как есть.
INT_COLUMNS = {'shelter_id', 'user_id', 'pet_id', 'age', 'rating'}

_last_saved = None  # снимок данных, который уже лежит в базе


def _list(name):
    return getattr(test_data, TABLES[name][0])


def _connect():
    DB_PATH.parent.mkdir(exist_ok=True)
    return sqlite3.connect(DB_PATH)


def _create_schema(conn):
    for table, (_, columns) in TABLES.items():
        cols = ',\n    '.join(f'{c} {"INTEGER" if c in INT_COLUMNS else "TEXT"}' for c in columns)
        # extra: JSON с полями, которых нет в схеме (чтобы ничего не терялось при новых ключах в словарях)
        # pos: место записи в списке (порядок строк в каталоге и таблицах должен сохраняться)
        conn.execute(f'CREATE TABLE IF NOT EXISTS {table} (\n    id INTEGER PRIMARY KEY,\n    {cols},\n'
                     f'    extra TEXT,\n    pos INTEGER\n)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_pets_shelter ON pets(shelter_id)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_rentals_user ON rentals(user_id)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_adoptions_user ON adoptions(user_id)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_reviews_shelter ON reviews(shelter_id)')
    conn.commit()


def _row_values(table, row, pos):
    """Словарь из списка -> (id, значения столбцов..., extra_json, позиция)"""
    columns = TABLES[table][1]
    known = set(columns) | {'id'}
    extra = {k: v for k, v in row.items() if k not in known}
    return (row['id'],) + tuple(row.get(c) for c in columns) + (json.dumps(extra, ensure_ascii=False) if extra else None, pos)


def _snapshot():
    """Текущее состояние всех списков в виде, пригодном для сравнения"""
    return {t: [_row_values(t, r, i) for i, r in enumerate(_list(t))] for t in TABLES}


def _load(conn):
    """База -> списки test_data (на месте: list[:] = ..., чтобы все ссылки на списки остались рабочими)"""
    for table, (_, columns) in TABLES.items():
        rows = []
        for values in conn.execute(f'SELECT id, {", ".join(columns)}, extra FROM {table} ORDER BY pos, id'):
            row = {'id': values[0]}
            for column, value in zip(columns, values[1:-1]):
                if value is not None:  # отсутствующие поля не добавляем: код использует row.get(...)
                    row[column] = value
            if values[-1]:
                row.update(json.loads(values[-1]))
            rows.append(row)
        _list(table)[:] = rows


def _move_old_db():
    """Старая база из корня проекта переезжает в data/, чтобы сохранённые данные не потерялись"""
    if OLD_DB_PATH.exists() and not DB_PATH.exists():
        DB_PATH.parent.mkdir(exist_ok=True)
        shutil.move(str(OLD_DB_PATH), str(DB_PATH))


def _upgrade_photo_paths():
    """В старых базах фото приютов записаны как shelter_1.png, теперь они лежат в shelter_photos/"""
    for user in test_data.USERS:
        photo = user.get('photo')
        if photo and '/' not in photo and photo.startswith('shelter_'):
            user['photo'] = 'shelter_photos/' + photo


def init():
    """Вызывать один раз при запуске, до создания окон."""
    global _last_saved
    _move_old_db()
    first_run = not DB_PATH.exists()
    try:
        with closing(_connect()) as conn:
            _create_schema(conn)
            has_data = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0] > 0
            if first_run or not has_data:
                _last_saved = None
                save()  # стартовые данные из test_data.py
            else:
                _load(conn)
                _last_saved = _snapshot()
                _upgrade_photo_paths()  # изменение сохранится автосохранением
    except sqlite3.Error as error:
        # База недоступна: программа продолжает работать на данных из памяти, как раньше
        print(f'[db] не удалось открыть базу, работаем без сохранения: {error}')


def save():
    """Записывает в базу всё, что изменилось с прошлого раза. Безопасно вызывать часто."""
    global _last_saved
    current = _snapshot()
    if current == _last_saved:
        return False
    try:
        with closing(_connect()) as conn, conn:  # одна транзакция: либо всё записалось, либо ничего
            _create_schema(conn)
            for table, (_, columns) in TABLES.items():
                names = ['id'] + columns + ['extra', 'pos']
                marks = ', '.join('?' * len(names))
                updates = ', '.join(f'{c}=excluded.{c}' for c in names[1:])
                conn.executemany(
                    f'INSERT INTO {table} ({", ".join(names)}) VALUES ({marks}) '
                    f'ON CONFLICT(id) DO UPDATE SET {updates}', current[table])
                ids = [row[0] for row in current[table]]
                if ids:
                    conn.execute(f'DELETE FROM {table} WHERE id NOT IN ({", ".join("?" * len(ids))})', ids)
                else:
                    conn.execute(f'DELETE FROM {table}')
        _last_saved = current
        return True
    except sqlite3.Error as error:
        print(f'[db] не удалось сохранить данные: {error}')
        return False


def reset():
    """Удаляет базу: при следующем запуске она создастся заново из стартовых данных test_data.py"""
    if DB_PATH.exists():
        DB_PATH.unlink()


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'reset':
        reset()
        print('База удалена. При следующем запуске программы данные вернутся к стартовым.')
    else:
        init()
        print(f'База: {DB_PATH}')
        for name in TABLES:
            print(f'  {name}: {len(_list(name))} записей')
