"""Смена пароля из профиля."""
import online
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLineEdit, QLabel, QPushButton
from dialogs import show_info
from validators import check_new_password


def replace_password(user, proof, password, repeat):
    if not online.session and user['password'] != proof:
        raise ValueError('Неверный текущий пароль')
    check_new_password(password)
    if password != repeat:
        raise ValueError('Пароли не совпадают')
    if online.session:
        online.session.api.call('password', proof=proof, password=password)
        return
    user['password'] = password
    user.pop('recovery_digest', None)


class PasswordForm(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        self.proof, self.new, self.repeat = QLineEdit(), QLineEdit(), QLineEdit()
        for field, name in [(self.proof, 'Текущий пароль'), (self.new, 'От 8 символов · буквы и цифры'),
                            (self.repeat, 'Повторите новый пароль')]:
            field.setPlaceholderText(name)
            field.setEchoMode(QLineEdit.EchoMode.Password)
            box.addWidget(field)
        self.message = QLabel()
        self.message.setStyleSheet('color: #B73736;')
        self.message.setWordWrap(True)
        box.addWidget(self.message)
        self.submit = QPushButton('Сохранить пароль')
        self.submit.clicked.connect(self.change)
        self.repeat.returnPressed.connect(self.change)
        box.addWidget(self.submit)

    def change(self):
        try:
            replace_password(self.user, self.proof.text(), self.new.text(), self.repeat.text())
        except (ValueError, OSError) as error:
            self.message.setText(str(error))
            return
        host = self.window()
        self.close()
        show_info(host, 'Пароль изменён', 'При следующем входе используйте новый пароль.')
