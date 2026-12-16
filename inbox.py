"""Уведомления учётной записи и очередь жалоб."""
from request_events import events_for
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QListWidget, QPlainTextEdit, QPushButton,
                             QComboBox, QToolButton, QLabel)
from overlay import show_form
import test_data as data


def notices(user):
    for key, title, detail in notice_rows(user):
        yield key, f'{title} · {detail}'


def notice_rows(user):
    from messages import unread
    for peer, incoming in unread(user):
        sender = data.find_by_id(data.USERS, peer)
        yield (f"chat-{peer}-{incoming[-1]['id']}", sender['name'],
               f"Новых сообщений · {len(incoming)}")
    for event in events_for(user):
        if event['notify']:
            yield event['key'], event['title'], event['body']
    for row in data.COMPLAINTS:
        if row['user_id'] == user['id']:
            status = row.get('status', 'Новая')
            reply = row.get('reply', '')
            yield (f"жалоба-{row['id']}-{status}", f"Жалоба №{row['id']}",
                   status + (' — ' + reply if reply else ''))


class Complaints(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.rows = [c for c in data.COMPLAINTS if c['user_id'] != user['id']] if user.get('moderator') else []
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.body = QPlainTextEdit()
        self.body.setReadOnly(True)
        self.status = QComboBox()
        self.status.addItems(['Новая', 'В работе', 'Решена', 'Отклонена'])
        self.reply = QPlainTextEdit()
        self.reply.setPlaceholderText('Ответ заявителю')
        self.save = QPushButton('Сохранить решение')
        self.hint = QLabel('Выберите жалобу' if self.rows else 'Жалоб пока нет')
        for widget in (self.list, self.body, self.status, self.reply, self.save, self.hint):
            layout.addWidget(widget)
        for c in self.rows:
            self.list.addItem(self.caption(c))
        self.list.currentRowChanged.connect(self.select)
        self.save.clicked.connect(self.update_case)
        self.save.setEnabled(bool(self.rows))
        self.list.setCurrentRow(0)

    def caption(self, c):
        shelter = data.find_by_id(data.USERS, c['shelter_id']) or {}
        return f"№{c['id']} · {shelter.get('name', 'Приют')} · {c.get('status', 'Новая')}"

    def select(self, index):
        if index < 0:
            return
        c = self.rows[index]
        self.body.setPlainText(f"{c.get('submitted_on', 'Дата неизвестна')} · {c['reason']}\n{c['text']}")
        self.reply.setPlainText(c.get('reply', ''))
        self.status.setCurrentText(c.get('status', 'Новая'))
        self.hint.clear()

    def update_case(self):
        index = self.list.currentRow()
        if not self.user.get('moderator') or index < 0:
            return
        reply = self.reply.toPlainText().strip()
        status = self.status.currentText()
        if status in ('Решена', 'Отклонена') and not reply:
            self.hint.setText('Напишите ответ заявителю')
            return
        c = self.rows[index]
        c.update(status=status, reply=reply, reviewer_id=self.user['id'])
        self.list.item(index).setText(self.caption(c))
        self.hint.setText('Решение сохранено')


def install_tools(window):
    user = window.user
    if user['role'] == 'guest':
        return

    def button(title, action):
        btn = QToolButton()
        btn.setText(title)
        btn.setStyleSheet('QToolButton {background:white; color:#2E659C; font-weight:bold;'
                          'border:1px solid #CBD9EA; border-radius:9px; padding:8px 10px;}'
                          'QToolButton:hover {background:#EAF1FA; border-color:#83A7CE;}')
        btn.clicked.connect(action)
        window.headerTools.addWidget(btn)
        return btn

    from messages import open_chat, dialog_threads, unread_count
    from PyQt6.QtGui import QIcon

    def refresh():
        total = sum(unread_count(k, rows) for k, rows in dialog_threads(user).items())
        window.chatButton.setText(f'Чат · {total}' if total else 'Чат')

    def account():
        from account import PasswordForm
        panel = show_form(window, PasswordForm(user), 'Смена пароля', max_size=(420, 310))
        panel.form.proof.setFocus()

    if user.get('moderator'):
        button('Жалобы', lambda: show_form(window, Complaints(user), 'Жалобы', max_size=(610, 610)))
    if hasattr(window, 'profileWidget'):
        button('Сменить пароль', account)
        import online
        if online.session:
            from updates import attach
            attach(window, button('Обновления', lambda: None))
            from account import RecoveryForm
            button('Привязать почту', lambda: show_form(window, RecoveryForm(user),
                                                       'Почта для восстановления', max_size=(490, 440)))
    window.chatButton = button('Чат', lambda: open_chat(window))
    window.chatButton.setIcon(QIcon('images/messages.svg'))
    window.chatButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    window.refresh_chat = refresh
    refresh()
    timer = QTimer(window)
    timer.timeout.connect(lambda: refresh() if window.isVisible() else None)
    timer.start(15000)
