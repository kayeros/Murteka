import online
import sys

from PyQt6 import uic
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt, QTimer, QElapsedTimer
from PyQt6.QtWidgets import QApplication, QWidget, QProgressBar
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
        self.pending_login = None
        self.elapsed = QElapsedTimer()
        self.poll = QTimer(self)
        self.poll.setInterval(60)
        self.poll.timeout.connect(self.finish_login)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setStyleSheet('QProgressBar {background:#E4EEFA;border:none;border-radius:3px;}'
                                    'QProgressBar::chunk {background:#3069A3;border-radius:3px;}')
        self.progress.hide()
        self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.errorLabel)+1, self.progress)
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
        if self.pending_login:
            return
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

            if online.session:
                return self.start_login(login, password)
            else:
                found = None
                for user in test_data.USERS:
                    if user['login'] == login:
                        found = user
                if found is None or found['password'] != password:
                    raise ValueError('неверный логин или пароль')

            self.open_catalog(found)

        except ValueError as error:
            self.errorLabel.setStyleSheet('color: #B73736;')
            self.errorLabel.setText('Ошибка: ' + str(error))

    def login_as_guest(self):
        """Вход без логина и пароля: можно смотреть питомцев и приюты, но не подавать заявки"""
        if online.session:
            return self.start_login()
        self.open_catalog(dict(GUEST_USER))

    def set_loading(self, loading):
        for control in (self.loginEdit, self.passwordEdit, self.loginBtn, self.registerBtn,
                        self.guestBtn, self.forgotBtn):
            control.setEnabled(not loading)
        self.progress.setVisible(loading)
        self.errorLabel.setStyleSheet('color: #3069A3;' if loading else 'color: #B73736;')
        self.errorLabel.setText('Подключаемся к серверу…' if loading else '')

    def start_login(self, login=None, password=None):
        if self.pending_login:
            return
        self.set_loading(True)
        self.elapsed.start()
        self.guest_login = login is None
        self.pending_login = online.session.pool.submit(online.session.login, login, password)
        self.poll.start()

    def finish_login(self):
        if not self.pending_login.done():
            seconds = self.elapsed.elapsed() // 1000
            if seconds >= 3:
                self.errorLabel.setText(f'Ждём ответа сервера… {seconds} с')
            return
        self.poll.stop()
        future, self.pending_login = self.pending_login, None
        self.set_loading(False)
        try:
            user = future.result()
        except (ValueError, OSError) as exc:
            self.errorLabel.setText(str(exc))
            self.passwordEdit.setFocus()
            return
        except Exception:
            self.errorLabel.setText('Не удалось загрузить данные. Попробуйте ещё раз.')
            return
        self.open_catalog(dict(GUEST_USER) if self.guest_login else user)

    def closeEvent(self, event):
        self.poll.stop()
        super().closeEvent(event)

    def open_catalog(self, user):
        self.catalog = CatalogWindow(user)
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
