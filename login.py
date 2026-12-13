import sys

from PyQt6 import uic
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QWidget
from register import RegisterWindow
from overlay import show_form
from catalog import CatalogWindow
from navigation import Workspace, show_centered

import test_data
from validators import check_no_special
from ux import EnterFlow

# Гость - не запись в базе: в USERS его нет, id=0 ни с чем не совпадает.
# Роль 'guest' даёт только просмотр (каталог, приюты, отзывы).
GUEST_USER = {'id': 0, 'login': '', 'role': 'guest', 'name': 'Гость', 'phone': ''}


class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        uic.loadUi('login.ui', self)
        self.outerLayout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        with open('style.qss', encoding='utf-8') as f:
            self.setStyleSheet(f.read())
        logo = QPixmap('images/logo.png')
        self.label.setPixmap(logo.scaledToHeight(104, Qt.TransformationMode.SmoothTransformation))
        self.registerBtn.clicked.connect(self.open_register)
        self.loginBtn.clicked.connect(self.login)
        self.forgotBtn.clicked.connect(self.forgot_password)
        self.guestBtn.clicked.connect(self.login_as_guest)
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
            self.workspace = Workspace(self.catalog)
            show_centered(self.workspace, self)
            self.close()

        except ValueError as error:
            self.errorLabel.setStyleSheet('color: #B73736;')
            self.errorLabel.setText('Ошибка: ' + str(error))

    def login_as_guest(self):
        """Вход без логина и пароля: можно смотреть питомцев и приюты, но не подавать заявки"""
        self.catalog = CatalogWindow(dict(GUEST_USER))
        self.workspace = Workspace(self.catalog)
        show_centered(self.workspace, self)
        self.close()

    def forgot_password(self):
        from dialogs import show_info
        show_info(self, 'Забыли пароль?', 'Для восстановления доступа обратитесь к администратору приложения.')

    def open_register(self):
        panel = show_form(self, RegisterWindow(self), 'Регистрация',
                          max_size=(510, 460), grow_host_to=(510, 510))
        panel.form.loginEdit.setFocus()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = LoginWindow()
    show_centered(ex)
    sys.exit(app.exec())
