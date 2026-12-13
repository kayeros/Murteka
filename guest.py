"""Гостевой режим: гость может открывать формы и смотреть всё, но отправить заявку или отзыв
может только вошедший пользователь. Вместо «ошибки» гостю показывается понятное окно
с кнопкой «Войти или зарегистрироваться»."""
from PyQt6.QtWidgets import QMessageBox


def is_guest(user):
    return isinstance(user, dict) and user.get('role') == 'guest'


def ask_login(parent, what='оставить заявку'):
    """Окно «Войдите, чтобы ...». Не блокирует Qt (open вместо exec).
    «Войти или зарегистрироваться» ведёт на экран входа, где есть и вход, и регистрация."""
    dialog = QMessageBox(parent)
    dialog.setWindowTitle('Муртека • Нужен вход')
    dialog.setIcon(QMessageBox.Icon.Information)
    dialog.setText(f'Чтобы {what}, войдите в аккаунт или зарегистрируйтесь.\n'
                   'Просматривать питомцев, приюты и отзывы можно и без входа.')
    login_btn = dialog.addButton('Войти или зарегистрироваться', QMessageBox.ButtonRole.AcceptRole)
    dialog.addButton('Позже', QMessageBox.ButtonRole.RejectRole)
    dialog.setStyleSheet('QMessageBox{background:#F7F9FC;}'
        'QLabel{color:#3A4A5C;font-size:14px;font-family:Nunito;}'
        'QPushButton{background:#2E659C;color:white;border:0;border-radius:8px;'
        'padding:9px 24px;font-family:Nunito;}')

    def on_click(button):
        if button is login_btn:
            from navigation import logout
            logout(parent.window())

    dialog.buttonClicked.connect(on_click)
    dialog.open()
    parent._guest_dialog = dialog  # держим ссылку, пока окно открыто
    return dialog
