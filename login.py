import sys

from PyQt6 import uic
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QWidget
from register import RegisterWindow
from overlay import show_form
from catalog import CatalogWindow

import test_data
from validators import check_no_special
from ux import EnterFlow


class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        uic.loadUi('login.ui', self)
        with open('style.qss', encoding='utf-8') as f:
            self.setStyleSheet(f.read())
        logo = QPixmap('images/logo.png')
        self.label.setPixmap(logo.scaledToHeight(150, Qt.TransformationMode.SmoothTransformation))
        self.registerBtn.clicked.connect(self.open_register)
        self.loginBtn.clicked.connect(self.login)
        self.forgotBtn.clicked.connect(self.forgot_password)
        # Enter фиксирует поле, второй Enter переходит дальше (на пароле - входит)
        self.enter_flow = EnterFlow([self.loginEdit, self.passwordEdit], on_last=self.login)

    def clear_fields(self):
        """Esc: очищает поля и сообщение об ошибке"""
        self.loginEdit.clear()
        self.passwordEdit.clear()
        self.errorLabel.clear()
        self.enter_flow.reset()
        self.loginEdit.setFocus()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.clear_fields()
        else:
            super().keyPressEvent(event)

    def login(self):
        try:
            login = self.loginEdit.text().strip()
            password = self.passwordEdit.text()
            if not login or not password:
                raise ValueError('введите логин и пароль')
            check_no_special(login, 'Логин')
            check_no_special(password, 'Пароль')

            found = None
            for user in test_data.USERS:
                if user['login'] == login:
                    found = user
            if found is None or found['password'] != password:
                raise ValueError('неверный логин или пароль')

            self.catalog = CatalogWindow(found)
            self.catalog.show()
            self.close()

        except ValueError as error:
            self.errorLabel.setStyleSheet('color: red;')
            self.errorLabel.setText('Ошибка: ' + str(error))

    def forgot_password(self):
        self.errorLabel.setStyleSheet('color: red;')
        self.errorLabel.setText('Обратитесь к администратору приюта')

    def open_register(self):
        # регистрация открывается панелью внутри окна входа; окно при необходимости ненадолго растёт
        show_form(self, RegisterWindow(self), 'РЕГИСТРАЦИЯ', grow_host_to=(560, 640))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = LoginWindow()
    ex.show()
    sys.exit(app.exec())