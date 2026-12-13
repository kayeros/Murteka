"""Единые окна сообщений в стиле Муртеки (вместо стандартного QMessageBox).

Использование:
    from dialogs import show_warning, show_info
    show_warning(self, 'Питомец не выбран', 'Выберите питомца в таблице.')
    show_info(self, 'Готово', 'Заявка одобрена!')
    show_confirm(self, 'Отзыв заявки', 'Отозвать выбранную заявку?', 'Отозвать', on_ok=self.withdraw)

Сообщения показываются панелью поверх окна приложения (не отдельным окном) и не блокируют код:
после вызова программа продолжает работать сразу. Если окна-хозяина нет (форма ещё не показана),
используется обычный диалог.
"""
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt

from overlay import PanelOverlay, open_overlay

# цвета: (фон значка, рамка значка, цвет значка, символ)
_KINDS = {
    'warning': ('#FDF3F0', '#F4D8CC', '#F0745D', '!'),
    'info': ('#EFF6FF', '#C4D1E1', '#2E659C', '✓'),
}


class MessageDialog(QDialog):
    def __init__(self, parent, kind, title, text, button_text='Понятно'):
        super().__init__(parent)
        bg, border, color, glyph = _KINDS[kind]

        self.setWindowTitle('Муртека')
        self.setModal(True)
        self.setMinimumWidth(380)
        self.setMaximumWidth(520)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)

        # стили заданы здесь же, чтобы окно выглядело одинаково из любого места программы
        self.setStyleSheet(f"""
            QDialog {{ background-color: #FFFFFF; }}
            QLabel {{ background: transparent; font-family: "Nunito"; }}
            QLabel#badge {{
                background-color: {bg};
                border: 2px solid {border};
                border-radius: 28px;
                color: {color};
                font-size: 28px;
                font-weight: 900;
            }}
            QLabel#title {{ color: #2E659C; font-size: 18px; font-weight: 800; }}
            QLabel#text  {{ color: #3A4A5C; font-size: 14px; }}
            QPushButton {{
                background-color: #2E659C;
                color: #FFFFFF;
                font-family: "Nunito";
                font-size: 14px;
                font-weight: bold;
                border: none;
                border-radius: 10px;
                padding: 9px 32px;
                min-height: 20px;
            }}
            QPushButton:hover   {{ background-color: #3A76B0; }}
            QPushButton:pressed {{ background-color: #24527F; }}
        """)

        badge = QLabel(glyph)
        badge.setObjectName('badge')
        badge.setFixedSize(56, 56)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title_label = QLabel(title)
        title_label.setObjectName('title')
        title_label.setWordWrap(True)

        text_label = QLabel(text)
        text_label.setObjectName('text')
        text_label.setWordWrap(True)

        texts = QVBoxLayout()
        texts.setSpacing(6)
        texts.addWidget(title_label)
        texts.addWidget(text_label)
        texts.addStretch()

        top = QHBoxLayout()
        top.setSpacing(18)
        top.addWidget(badge, alignment=Qt.AlignmentFlag.AlignTop)
        top.addLayout(texts, stretch=1)

        button = QPushButton(button_text)
        button.setDefault(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(self.accept)

        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 22)
        layout.setSpacing(22)
        layout.addLayout(top)
        layout.addLayout(bottom)


_OVERLAY_BTN = ('QPushButton{background-color:#2E659C;color:#FFFFFF;border:none;border-radius:10px;'
                'padding:9px 30px;font-size:14px;font-weight:700;}'
                'QPushButton:hover{background-color:#3A76B0;}')
_OVERLAY_DANGER = ('QPushButton{background-color:#F0745D;color:#FFFFFF;border:none;border-radius:10px;'
                   'padding:9px 26px;font-size:14px;font-weight:700;}'
                   'QPushButton:hover{background-color:#D95C45;}')
_OVERLAY_GHOST = ('QPushButton{background-color:#FFFFFF;color:#6B7A8C;border:1px solid #C4D1E1;border-radius:10px;'
                  'padding:9px 22px;font-size:14px;font-weight:700;}'
                  'QPushButton:hover{background-color:#EFF6FF;color:#2E659C;border-color:#2E659C;}')


class MessageOverlay(PanelOverlay):
    """Небольшое сообщение по центру окна: значок, заголовок, текст и кнопки"""
    SLOT = '_message_overlay'  # не мешает открытой форме или отзывам

    def __init__(self, host, kind, title, text, ok_text='Понятно', on_ok=None, cancel_text=None):
        super().__init__(host, '', max_size=(460, 300), fit_height=True)
        self.on_ok = on_ok
        bg, border, color, glyph = _KINDS[kind]

        root = self.build_panel()
        root.setContentsMargins(26, 24, 26, 20)
        root.setSpacing(18)

        badge = QLabel(glyph)
        badge.setFixedSize(52, 52)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(f'background-color:{bg};border:2px solid {border};border-radius:26px;'
                            f'color:{color};font-size:26px;font-weight:900;')
        title_label = QLabel(title)
        title_label.setWordWrap(True)
        title_label.setStyleSheet('color:#2E659C;font-size:18px;font-weight:800;')
        text_label = QLabel(text)
        text_label.setWordWrap(True)
        text_label.setStyleSheet('color:#3A4A5C;font-size:14px;')
        texts = QVBoxLayout()
        texts.setSpacing(6)
        texts.addWidget(title_label)
        texts.addWidget(text_label)
        texts.addStretch(1)
        top = QHBoxLayout()
        top.setSpacing(16)
        top.addWidget(badge, alignment=Qt.AlignmentFlag.AlignTop)
        top.addLayout(texts, 1)
        root.addLayout(top)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)
        if cancel_text:
            cancel = QPushButton(cancel_text)
            cancel.setCursor(Qt.CursorShape.PointingHandCursor)
            cancel.setStyleSheet(_OVERLAY_GHOST)
            cancel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            cancel.clicked.connect(self.close_panel)
            buttons.addWidget(cancel)
        ok = QPushButton(ok_text)
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setStyleSheet(_OVERLAY_DANGER if cancel_text else _OVERLAY_BTN)
        ok.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        ok.clicked.connect(self.accept)
        buttons.addWidget(ok)
        root.addLayout(buttons)

    def accept(self):
        callback, self.on_ok = self.on_ok, None
        self.close_panel()
        if callback is not None:
            callback()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.accept()
        else:
            super().keyPressEvent(event)


def _find_host(parent):
    """Окно приложения, поверх которого можно показать панель; None, если его нет"""
    if parent is None:
        return None
    host = parent.window()
    from navigation import Workspace
    if isinstance(host, Workspace):
        host = host.currentWidget()
    return host if host.isVisible() else None


def _show(parent, kind, title, text, **kwargs):
    host = _find_host(parent)
    if host is None:
        MessageDialog(parent, kind, title, text).exec()  # запасной вариант без окна-хозяина
        return
    open_overlay(host, MessageOverlay(host, kind, title, text, **kwargs))


def show_warning(parent, title, text):
    """Предупреждение / ошибка (розово-красный значок)"""
    _show(parent, 'warning', title, text)


def show_info(parent, title, text):
    """Успешное действие / информация (синий значок с галочкой)"""
    _show(parent, 'info', title, text)


def show_confirm(parent, title, text, ok_text, on_ok, cancel_text='Отмена'):
    """Вопрос с двумя кнопками. on_ok вызывается, только если нажали подтверждение"""
    host = _find_host(parent)
    if host is None:
        on_ok()
        return
    open_overlay(host, MessageOverlay(host, 'warning', title, text, ok_text, on_ok, cancel_text))
