"""Жалоба на приют: панель поверх окна (как и отзывы).

Пользователь выбирает причину, описывает ситуацию и отправляет. На один приют
один пользователь может отправить одну жалобу. Приюты жаловаться не могут.

Использование:
    from complaint import show_complaint
    show_complaint(self, self.user, shelter_id)   # self - любое QMainWindow
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPlainTextEdit, QPushButton)

from overlay import PanelOverlay, open_overlay
import test_data

MAX_TEXT = 500
REASONS = ['Недостоверная информация', 'Плохое обращение с животными', 'Грубое общение',
           'Подозрение на мошенничество', 'Другое']

STYLE = """
QFrame#cpCard { background-color: #FFFFFF; border: 1px solid #F4D8CC; border-radius: 14px; }
QFrame#cpCard QLabel { background: transparent; }
QPlainTextEdit#cpText {
    background-color: #FFFFFF; border: 2px solid #C4D1E1; border-radius: 8px;
    color: #2E659C; font-size: 14px; font-weight: 600; padding: 4px 8px;
}
QPlainTextEdit#cpText:focus { border: 2px solid #2E659C; }
"""
REASON_BTN = ('QPushButton{background-color:#FFFFFF;color:#3A4A5C;border:1px solid #C4D1E1;border-radius:10px;'
              'padding:7px 14px;font-size:13px;font-weight:700;text-align:left;}'
              'QPushButton:hover{background-color:#EFF6FF;border-color:#2E659C;}'
              'QPushButton:checked{background-color:#FDF3F0;color:#D95C45;border:2px solid #F0745D;}')
SEND_BTN = ('QPushButton{background-color:#F0745D;color:#FFFFFF;border:none;border-radius:8px;'
            'padding:8px 26px;font-size:14px;font-weight:700;}'
            'QPushButton:hover{background-color:#D95C45;}')
OK_BTN = ('QPushButton{background-color:#2E659C;color:#FFFFFF;border:none;border-radius:8px;'
          'padding:8px 30px;font-size:14px;font-weight:700;}'
          'QPushButton:hover{background-color:#255483;}')


def show_complaint(host, user, shelter_id):
    """Показывает форму жалобы на приют панелью поверх окна host (QMainWindow)"""
    return open_overlay(host, ComplaintOverlay(host, user, shelter_id))


class ComplaintOverlay(PanelOverlay):
    def __init__(self, host, user, shelter_id):
        super().__init__(host, STYLE, max_size=(560, 720))
        self.user = user
        self.shelter_id = shelter_id
        self.reason = None
        self.reasonButtons = []
        self.build_ui()
        self.refresh()

    def build_ui(self):
        root = self.build_panel()
        self.shelterLabel = QLabel()
        root.addLayout(self.make_header('ЖАЛОБА НА ПРИЮТ', self.shelterLabel))

        # --- форма ---
        self.formCard = QFrame()
        self.formCard.setObjectName('cpCard')
        form = QVBoxLayout(self.formCard)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)

        title = QLabel('Что не так?')
        title.setStyleSheet('color:#2E659C;font-size:16px;font-weight:800;')
        form.addWidget(title)
        for text in REASONS:
            button = QPushButton(text)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(REASON_BTN)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, value=text: self.choose_reason(value))
            form.addWidget(button)
            self.reasonButtons.append(button)

        self.textEdit = QPlainTextEdit()
        self.textEdit.setObjectName('cpText')
        self.textEdit.setPlaceholderText('Опишите, что произошло')
        self.textEdit.setFixedHeight(96)
        self.textEdit.textChanged.connect(self.on_text_changed)
        form.addWidget(self.textEdit)

        bottom = QHBoxLayout()
        self.errorLabel = QLabel()
        self.errorLabel.setWordWrap(True)
        self.errorLabel.setStyleSheet('color:#F0745D;font-size:13px;font-weight:700;')
        self.counterLabel = QLabel(f'0/{MAX_TEXT}')
        self.counterLabel.setStyleSheet('color:#8A97A8;font-size:12px;font-weight:600;')
        self.sendBtn = QPushButton('Отправить жалобу')
        self.sendBtn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sendBtn.setStyleSheet(SEND_BTN)
        self.sendBtn.clicked.connect(self.send)
        bottom.addWidget(self.errorLabel, 1)
        bottom.addWidget(self.counterLabel)
        bottom.addSpacing(10)
        bottom.addWidget(self.sendBtn)
        form.addLayout(bottom)
        root.addWidget(self.formCard)

        # --- «готово» / «нельзя» ---
        self.doneCard = QFrame()
        self.doneCard.setObjectName('cpCard')
        done = QVBoxLayout(self.doneCard)
        done.setContentsMargins(24, 28, 24, 24)
        done.setSpacing(10)
        self.doneBadge = QLabel('✓')
        self.doneBadge.setFixedSize(60, 60)
        self.doneBadge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.doneBadge.setStyleSheet('background-color:#EFF6FF;border:2px solid #C4D1E1;border-radius:30px;'
                                     'color:#2E659C;font-size:28px;font-weight:900;')
        self.doneTitle = QLabel()
        self.doneTitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.doneTitle.setStyleSheet('color:#2E659C;font-size:18px;font-weight:800;')
        self.doneText = QLabel()
        self.doneText.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.doneText.setWordWrap(True)
        self.doneText.setStyleSheet('color:#3A4A5C;font-size:14px;')
        okBtn = QPushButton('Понятно')
        okBtn.setCursor(Qt.CursorShape.PointingHandCursor)
        okBtn.setStyleSheet(OK_BTN)
        okBtn.clicked.connect(self.close_panel)
        done.addWidget(self.doneBadge, alignment=Qt.AlignmentFlag.AlignHCenter)
        done.addWidget(self.doneTitle)
        done.addWidget(self.doneText)
        done.addSpacing(8)
        done.addWidget(okBtn, alignment=Qt.AlignmentFlag.AlignHCenter)
        root.addWidget(self.doneCard)
        root.addStretch(1)

    # ---------- состояние ----------
    def shelter(self):
        shelter = test_data.find_by_id(test_data.USERS, self.shelter_id)
        return shelter if shelter is not None and shelter['role'] == 'shelter' else None

    def refresh(self):
        """Показывает форму, либо сообщение: приют не найден / жаловаться нельзя / уже отправлено"""
        shelter = self.shelter()
        self.shelterLabel.setText(shelter['name'] if shelter else 'Приют не найден')
        if shelter is None:
            self.show_done('Не удалось найти приют', 'Закройте окно и выберите приют из списка.')
        elif self.user['role'] != 'user':
            self.show_done('Жалобы отправляют пользователи', 'Из кабинета приюта пожаловаться нельзя.')
        elif test_data.find_user_complaint(self.shelter_id, self.user['id']) is not None:
            self.show_done('Жалоба уже отправлена', 'Мы рассматриваем вашу жалобу на этот приют. Спасибо!')
        else:
            self.formCard.setVisible(True)
            self.doneCard.setVisible(False)

    def show_done(self, title, text):
        self.doneTitle.setText(title)
        self.doneText.setText(text)
        self.formCard.setVisible(False)
        self.doneCard.setVisible(True)

    # ---------- форма ----------
    def choose_reason(self, value):
        self.reason = value
        for button in self.reasonButtons:
            button.setChecked(button.text() == value)
        self.errorLabel.setText('')

    def on_text_changed(self):
        length = len(self.textEdit.toPlainText())
        self.counterLabel.setText(f'{length}/{MAX_TEXT}')
        color = '#F0745D' if length > MAX_TEXT else '#8A97A8'
        self.counterLabel.setStyleSheet(f'color:{color};font-size:12px;font-weight:600;')
        self.errorLabel.setText('')

    def send(self):
        try:
            if self.user['role'] != 'user':
                raise ValueError('жалобу может отправить только пользователь')
            if self.shelter() is None:
                raise ValueError('приют не найден')
            if self.reason is None:
                raise ValueError('выберите причину')
            text = self.textEdit.toPlainText().strip()
            if not text:
                raise ValueError('опишите, что произошло')
            if len(text) > MAX_TEXT:
                raise ValueError(f'не больше {MAX_TEXT} символов (сейчас {len(text)})')
            test_data.add_complaint(self.shelter_id, self.user['id'], self.reason, text)
        except ValueError as error:
            self.errorLabel.setText('Ошибка: ' + str(error))
            return
        self.show_done('Жалоба отправлена', 'Спасибо, что помогаете сделать Муртеку лучше. '
                                            'Мы обязательно её рассмотрим.')
