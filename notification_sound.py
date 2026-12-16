"""Звук новых входящих событий. Настройка хранится только на устройстве."""
from pathlib import Path
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication

MEOW = Path(__file__).with_name('sounds') / 'meow.wav'


def settings():
    return QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, 'Murteka', 'Notifications')


def enabled(uid):
    return settings().value(f'accounts/{uid}/sound', True, type=bool)


def set_enabled(uid, value):
    settings().setValue(f'accounts/{uid}/sound', value)


def play_meow():
    try:
        import winsound
        winsound.PlaySound(str(MEOW), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except (ImportError, RuntimeError, OSError):
        QApplication.beep()


def incoming(user):
    from messages import dialog_threads
    keys = set()
    for history in dialog_threads(user).values():
        for msg in history:
            if msg.get('system'):
                if msg['fresh']:
                    keys.add(('event', msg['key']))
            elif msg['recipient_id'] == user['id'] and not msg.get('read_at'):
                keys.add(('message', msg['id']))
    return keys


def notify(user, previous):
    if incoming(user) - previous and enabled(user['id']):
        play_meow()
