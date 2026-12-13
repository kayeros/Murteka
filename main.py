import online
import os
import sys
import sqlite3
from PyQt6.QtWidgets import QApplication, QMessageBox

# все относительные пути (формы .ui, стили, картинки) считаются от папки программы,
# поэтому запускать можно откуда угодно
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import QTimer, QLockFile
from login import LoginWindow
from navigation import show_centered
from fonts import load_fonts
from ux import install_hand_cursor
import db

STORAGE_ERRORS = (sqlite3.Error, OSError, ValueError, TypeError, OverflowError)


def save_changes(exiting=False):
    autosave.stop()
    while True:
        try:
            if online.session:
                online.session.flush()
            else:
                db.save()
            break
        except STORAGE_ERRORS as error:
            buttons = QMessageBox.StandardButton
            alternative = buttons.Discard if exiting else buttons.Cancel
            message = ('При выходе без сохранения изменения будут потеряны.' if exiting else
                       'При отмене изменения останутся в памяти. Повторим попытку через 30 секунд.')
            answer = QMessageBox.critical(None, 'Изменения не сохранены',
                                          f'{error}\n\n{message}', buttons.Retry | alternative, buttons.Retry)
            if answer == buttons.Retry:
                continue
            if not exiting:
                autosave.start(30000)
            return
    if not exiting:
        autosave.start(2000)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    install_hand_cursor(app)  # рука над всеми кнопками
    lock = QLockFile(str(db.DB_PATH) + '.lock')
    lock.setStaleLockTime(0)
    try:
        if online.URL:
            online.init()
        else:
            db.DB_PATH.parent.mkdir(exist_ok=True)
            if not lock.tryLock(0):
                raise OSError('Муртека уже открыта или папка данных недоступна для записи.')
            db.init()
    except STORAGE_ERRORS as error:
        QMessageBox.critical(None, 'Не удалось открыть базу', str(error))
        sys.exit(1)
    # Все изменения данных (заявки, статусы, профили, отзывы) попадают в базу:
    # каждые 2 секунды и при закрытии программы. Если ничего не менялось, ничего не пишется.
    autosave = QTimer()
    autosave.timeout.connect(online.session.tick if online.session else save_changes)
    autosave.start(2000)
    app.aboutToQuit.connect(lambda: save_changes(exiting=True))
    load_fonts()  # шрифт Nunito для всех окон
    app.setWindowIcon(QIcon('images/logo.png'))
    ex = LoginWindow()
    if online.session:
        ex.setWindowTitle('Муртека · Вход')
    show_centered(ex)
    result = app.exec()
    if lock.isLocked():
        lock.unlock()
    sys.exit(result)
