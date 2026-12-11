import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import QTimer
from login import LoginWindow
from fonts import load_fonts
from ux import install_hand_cursor
import db

if __name__ == '__main__':
    app = QApplication(sys.argv)
    install_hand_cursor(app)  # рука над всеми кнопками
    db.init()  # данные из murteka.db (при первом запуске база создаётся из test_data.py)
    # Все изменения данных (заявки, статусы, профили, отзывы) попадают в базу:
    # каждые 2 секунды и при закрытии программы. Если ничего не менялось, ничего не пишется.
    autosave = QTimer()
    autosave.timeout.connect(db.save)
    autosave.start(2000)
    app.aboutToQuit.connect(db.save)
    load_fonts()  # шрифт Nunito для всех окон
    app.setWindowIcon(QIcon('logo.png'))
    ex = LoginWindow()
    ex.show()
    sys.exit(app.exec())
