import online
import sys
import os

from PyQt6 import uic
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QLineEdit, QWidget

import test_data
from validators import check_account_phone, check_name, check_no_special, check_new_password
from ux import EnterFlow
from PyQt6.QtCore import Qt


def password_eye(visible):
    pixmap = QPixmap(22, 18)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor('#2E659C'), 1.6))
    painter.drawEllipse(2, 4, 18, 10)
    painter.drawEllipse(8, 6, 6, 6)
    if visible:
        painter.drawLine(3, 16, 19, 2)
    painter.end()
    return QIcon(pixmap)


def add_password_eye(edit):
    action = edit.addAction(password_eye(False), QLineEdit.ActionPosition.TrailingPosition)
    action.setCheckable(True)
    action.setText('Показать пароль')

    def toggle(visible):
        edit.setEchoMode(QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password)
        action.setIcon(password_eye(visible))
        action.setText('Скрыть пароль' if visible else 'Показать пароль')

    def reset_if_empty(text):
        if not text:
            action.setChecked(False)

    action.toggled.connect(toggle)
    edit.textChanged.connect(reset_if_empty)
    return action


class RegisterWindow(QWidget):

    def __init__(self, login_window):
        super().__init__()
        with open('style.qss', encoding='utf-8') as f:
            self.setStyleSheet(f.read())
        uic.loadUi("register.ui", self)
        self.password_actions = [add_password_eye(self.passwordEdit), add_password_eye(self.password2Edit)]
        self.login_window = login_window
        self.shelterRadio.toggled.connect(self.update_name_field)
        self.update_name_field(self.shelterRadio.isChecked())
        self.registerBtn.clicked.connect(self.register)
        self.backBtn.clicked.connect(self.back)
        # Enter фиксирует поле, второй Enter переходит дальше (на последнем - регистрирует)
        self.enter_flow = EnterFlow([self.loginEdit, self.nameEdit, self.phoneEdit,
                                     self.passwordEdit, self.password2Edit], on_last=self.register)

    def hide_passwords(self):
        for action in self.password_actions:
            action.setChecked(False)

    def hideEvent(self, event):
        self.hide_passwords()
        super().hideEvent(event)

    def update_name_field(self, shelter):
        self.label_3.setText('Название' if shelter else 'Имя')
        self.nameEdit.setPlaceholderText('Название приюта' if shelter else 'Ваше имя')

    def has_input(self):
        phone_digits = ''.join(c for c in self.phoneEdit.text()[2:] if c.isdigit())
        return any((self.loginEdit.text(), self.nameEdit.text(), phone_digits, self.passwordEdit.text(),
                    self.password2Edit.text(), self.errorLabel.text()))

    def clear_fields(self):
        """Esc: очищает все поля и сообщение"""
        self.hide_passwords()
        for edit in (self.loginEdit, self.nameEdit, self.phoneEdit, self.passwordEdit, self.password2Edit):
            edit.clear()
        self.userRadio.setChecked(True)
        self.errorLabel.clear()
        self.enter_flow.reset()
        self.loginEdit.setFocus()

    def on_escape(self):
        """Вызывается панелью (overlay): True - Esc обработан (поля очищены).
        Если поля уже пустые, возвращаем False и панель закрывается."""
        if not self.registerBtn.isEnabled() or not self.has_input():
            return False
        self.clear_fields()
        return True

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.clear_fields()
        else:
            super().keyPressEvent(event)

    def back(self):
        self.login_window.show()
        self.close()

    def register(self):
        if not self.registerBtn.isEnabled(): return
        try:
            login = self.loginEdit.text().strip()
            name = self.nameEdit.text().strip()
            phone = self.phoneEdit.text().strip()
            password = self.passwordEdit.text()
            password2 = self.password2Edit.text()

            if not login or not name or not password or not password2:
                raise ValueError('Заполнены не все поля')

            check_no_special(login, 'Логин')
            # в названиях приютов встречаются кавычки-ёлочки и дефис
            if self.shelterRadio.isChecked():
                check_name(name, 'Название приюта', extra='-«»')
            else:
                check_no_special(name, 'Имя', extra='-«»')
            check_no_special(password, 'Пароль')
            check_no_special(password2, 'Повтор пароля')

            if not self.phoneEdit.hasAcceptableInput():
                raise ValueError('Введите телефон полностью')

            check_account_phone(phone, test_data.USERS)
            for user in test_data.USERS:
                if user['login'] == login:
                   raise ValueError('Логин занят')

            check_new_password(password)

            if password != password2:
                raise ValueError('Пароли не совпадают')

            if self.shelterRadio.isChecked():
                role = 'shelter'
            else:
                role = 'user'

            if online.session:
                online.session.api.call('register', login=login, password=password, role=role, name=name, phone=phone)
            else:
                new_id = test_data.next_id(test_data.USERS)
                # у нового аккаунта своего фото ещё нет -> показывается images/profile-placeholder.png;
                # старый user_<id>.png от прошлых запусков с таким же id удаляем, чтобы он не «достался» новичку
                old_photo = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'user_photos', f'user_{new_id}.png')
                if os.path.exists(old_photo):
                    os.remove(old_photo)

                test_data.USERS.append({
                    'id': new_id,
                    'login': login,
                    'password': password,
                    'role': role,
                    'name': name,
                    'phone': phone,
                })

            self.hide_passwords()
            self.errorLabel.setStyleSheet('color: green;')
            self.errorLabel.setText('Теперь можно войти с вашим логином и паролем.')
            self.registerBtn.setEnabled(False)
            self.registerBtn.setText('Аккаунт создан')
            self.backBtn.setText('К входу')
            if self.login_window:
                self.login_window.loginEdit.setText(login)
                self.login_window.passwordEdit.clear()
                self.login_window.errorLabel.clear()

        except (ValueError, OSError) as error:
            self.errorLabel.setStyleSheet("QLabel {color: red;}")
            self.errorLabel.setText('Ошибка: ' + str(error))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = RegisterWindow(None)
    ex.show()
    sys.exit(app.exec())
