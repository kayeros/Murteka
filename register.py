import sys
import os

from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QWidget

import test_data
from validators import check_no_special

class RegisterWindow(QWidget):

    def __init__(self, login_window):
        super().__init__()
        with open('style.qss', encoding='utf-8') as f:
            self.setStyleSheet(f.read())
        uic.loadUi("register.ui", self)
        self.login_window = login_window
        self.registerBtn.clicked.connect(self.register)
        self.backBtn.clicked.connect(self.back)

    def back(self):
        self.login_window.show()
        self.close()

    def register(self):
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
            check_no_special(name, 'Имя', extra='-«»')
            check_no_special(password, 'Пароль')
            check_no_special(password2, 'Повтор пароля')

            if not self.phoneEdit.hasAcceptableInput():
                raise ValueError('Введите телефон полностью')

            for user in test_data.USERS:
                if user['login'] == login:
                   raise ValueError('Логин занят')

            if len(password) < 6:
                raise ValueError('Слишком короткий пароль')

            if password != password2:
                raise ValueError('Пароли не совпадают')

            if self.shelterRadio.isChecked():
                role = 'shelter'
            else:
                role = 'user'

            new_id = test_data.next_id(test_data.USERS)
            # у нового аккаунта своего фото ещё нет -> показывается profile-placeholder.png;
            # старый user_<id>.png от прошлых запусков с таким же id удаляем, чтобы он не «достался» новичку
            old_photo = os.path.join(os.path.dirname(os.path.abspath(__file__)), f'user_{new_id}.png')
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

            self.errorLabel.setStyleSheet('color: green;')
            self.errorLabel.setText('Готово! Теперь войдите')

        except ValueError as error:
            self.errorLabel.setStyleSheet("QLabel {color: red;}")
            self.errorLabel.setText('Ошибка: ' + str(error))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = RegisterWindow(None)
    ex.show()
    sys.exit(app.exec())