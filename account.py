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

class RecoveryForm(QWidget):
    def __init__(self, user=None, *, admin_request=False):
        super().__init__()
        from PyQt6.QtCore import QTimer
        self.bind = user is not None
        self.admin_request = admin_request
        box = QVBoxLayout(self)
        self.message = QLabel('Подтвердите адрес для восстановления доступа.' if self.bind else
                              'Введите логин. Код придёт на заранее привязанную почту.')
        self.message.setWordWrap(True)
        box.addWidget(self.message)
        if admin_request:
            self.message.setText('Введите логин, чтобы отправить обращение администратору.')

        def field(label, secret=False):
            item = QLineEdit()
            item.setPlaceholderText(label)
            if secret:
                item.setEchoMode(QLineEdit.EchoMode.Password)
            box.addWidget(item)
            return item

        self.target = field('Электронная почта' if self.bind else 'Логин')
        if self.bind:
            self.target.setText(user.get('email') or '')
            self.proof = field('Текущий пароль', True)
        self.send = QPushButton('Отправить обращение' if admin_request else 'Получить код')
        self.send.clicked.connect(lambda: self.submit(False))
        box.addWidget(self.send)
        self.code = field('Код из письма')
        if not self.bind:
            self.password = field('От 8 символов · буквы и цифры', True)
            self.repeat = field('Повторите пароль', True)
        self.confirm = QPushButton('Подтвердить почту' if self.bind else 'Сохранить пароль')
        self.confirm.clicked.connect(lambda: self.submit(True))
        box.addWidget(self.confirm)
        box.addStretch()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.finish)
        self.stage(False)

    def stage(self, visible):
        self.code.setVisible(visible)
        self.confirm.setVisible(visible)
        if not self.bind:
            self.password.setVisible(visible)
            self.repeat.setVisible(visible)

    def submit(self, confirm):
        target = self.target.text().strip()
        if not target:
            self.message.setText('Укажите почту.' if self.bind else 'Укажите логин.')
            return
        args = dict(email=target, proof=self.proof.text()) if self.bind else dict(login=target)
        if confirm:
            args['code'] = self.code.text()
            if not self.bind:
                try:
                    check_new_password(self.password.text())
                except ValueError as exc:
                    self.message.setText(str(exc))
                    return
                if self.password.text() != self.repeat.text():
                    self.message.setText('Пароли не совпадают')
                    return
                args['password'] = self.password.text()
        self.confirming = confirm
        op = ('bind_' if self.bind else 'reset_') + ('confirm' if confirm else 'request')
        if self.admin_request:
            op = 'feedback_recovery'
        self.message.setText('Ждём ответа сервера…')
        self.setEnabled(False)
        api = online.Client(online.session.api.url) if self.admin_request else online.session.api
        self.job = online.session.pool.submit(api.call, op, **args)
        self.timer.start(100)

    def finish(self):
        if not self.job.done():
            return
        self.timer.stop()
        self.setEnabled(True)
        try:
            self.job.result()
        except (ValueError, OSError) as exc:
            message = str(exc)
            if self.admin_request and message.startswith('Сеанс истёк'):
                message = 'Не удалось отправить обращение. Попробуйте позже.'
            self.message.setText(message)
            return
        if self.admin_request:
            self.message.setText('Если аккаунт существует, администратор получит обращение.')
            self.target.hide()
            self.send.hide()
            return
        if self.confirming:
            self.message.setText('Почта подтверждена.' if self.bind else 'Пароль изменён. Войдите с новым паролем.')
            for item in self.findChildren(QLineEdit):
                item.clear()
                item.hide()
            self.send.hide()
            self.confirm.hide()
        else:
            self.stage(True)
            self.send.setText('Получить код повторно')
            self.message.setText(('Проверьте почту.' if self.bind else 'Если почта привязана, проверьте её.') +
                                 ' Код действует 15 минут. Повторная отправка через минуту.')
            self.code.setFocus()
