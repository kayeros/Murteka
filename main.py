import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from login import LoginWindow
from fonts import load_fonts

if __name__ == '__main__':
    app = QApplication(sys.argv)
    load_fonts()  # шрифт Nunito для всех окон
    app.setWindowIcon(QIcon('logo.png'))
    ex = LoginWindow()
    ex.show()
    sys.exit(app.exec())