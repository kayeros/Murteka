import online
import sys

from PyQt6 import uic
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt, QTimer, QElapsedTimer
from PyQt6.QtWidgets import QApplication, QWidget, QProgressBar
from register import RegisterWindow, add_password_eye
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
        self.password_eye = add_password_eye(self.passwordEdit)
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
        if online.session:
            import remembered
            from PyQt6.QtWidgets import QCheckBox
            self.remember = QCheckBox('Запомнить')
            self.remember.setChecked(True)
            self.remember.setToolTip('Снимите галочку, если этим компьютером пользуются другие люди.')
            self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.loginBtn),self.remember)
            from updates import start_checks
            start_checks()
            saved = remembered.load(online.session.api.url) if sys.platform=='win32' else None
            self.remember.setVisible(sys.platform=='win32')
            if saved:
                self.start_login(saved=saved)
        # Enter фиксирует поле, второй Enter переходит дальше (на пароле - входит)
        self.enter_flow = EnterFlow([self.loginEdit, self.passwordEdit], on_last=self.login)

    def hideEvent(self, event):
        self.password_eye.setChecked(False)
        super().hideEvent(event)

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
        self.remember.setEnabled(not loading)
        self.progress.setVisible(loading)
        self.errorLabel.setStyleSheet('color: #3069A3;' if loading else 'color: #B73736;')
        self.errorLabel.setText('Подключаемся к серверу…' if loading else '')

    def start_login(self, login=None, password=None, saved=None):
        if self.pending_login:
            return
        self.set_loading(True)
        self.elapsed.start()
        self.saved_login = saved
        self.guest_login = login is None and not saved
        if saved:
            self.errorLabel.setText('Восстанавливаем сеанс…')
            self.pending_login = online.session.pool.submit(online.session.resume, saved)
        else:
            remember = self.remember.isChecked() if sys.platform=='win32' else None
            self.pending_login = online.session.pool.submit(online.session.login, login, password, remember)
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
        except OSError as exc:
            cached = online.session.open_cached(self.saved_login) if self.saved_login or self.guest_login else None
            if cached:
                self.open_catalog(cached)
                return
            self.errorLabel.setText('Нет связи. Попробуйте войти как гость для просмотра сохранённого каталога.' if not self.guest_login else 'Нет связи. Сохранённый каталог недоступен.')
            return
        except ValueError as exc:
            self.errorLabel.setText(str(exc))
            self.passwordEdit.setFocus()
            return
        except Exception:
            self.errorLabel.setText('Не удалось загрузить данные. Попробуйте ещё раз.')
            return
        self.passwordEdit.clear()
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
        if online.session:
            from account import RecoveryForm
            form = RecoveryForm(admin_request=True)
            form.target.setText(self.loginEdit.text())
            show_form(self, form, 'Восстановление пароля', max_size=(490, 510), grow_host_to=(510, 550))
            return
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
