"""Общее оформление форм заявок (усыновление и опека): стили, шапка с питомцем, сообщения."""
import os
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont
from PyQt6.QtWidgets import QLineEdit

import test_data

HERE = Path(__file__).resolve().parent
PHOTO_SIZE = 96


def _url(name):
    """Путь к иконке для QSS: абсолютный, со слэшами (работает из любой папки запуска)"""
    return (HERE / name).as_posix()


REQUEST_QSS = """
QWidget#requestForm { background-color: #F7F9FC; }

/* --- шапка: питомец, на которого подаётся заявка --- */
QFrame#petHeader {
    background-color: #FFFFFF; border: 2px solid #F4D8CC; border-radius: 16px;
}
QFrame#petHeader QLabel { background: transparent; border: none; padding: 0; }
QLabel#petCaption { color: #8A97A8; font-size: 11px; font-weight: 700; }
QWidget#requestForm QLabel#petLabel { color: #2E659C; font-size: 24px; font-weight: 800; }
QLabel#metaLabel { color: #3A4A5C; font-size: 14px; font-weight: 700; }
QLabel#shelterInfoLabel { color: #8A97A8; font-size: 13px; font-weight: 600; }

/* --- заголовки блоков и подсказки --- */
QWidget#requestForm QLabel#reasonLabel, QWidget#requestForm QLabel#phoneLabel,
QLabel#sectionLabel {
    color: #2E659C; font-size: 15px; font-weight: 800; padding: 0; margin: 0;
}
QWidget#requestForm QLabel#reasonLabel, QWidget#requestForm QLabel#phoneLabel { padding: 0; margin: 0; }
QLabel#hintLabel, QLabel#hintLabel2 { color: #8A97A8; font-size: 12px; font-weight: 600; }
QLabel#fromCaption, QLabel#toCaption, QLabel#termCaption { color: #8A97A8; font-size: 11px; font-weight: 700; }
QLabel#chipsCaption { color: #8A97A8; font-size: 13px; font-weight: 700; }
QLabel#counterLabel { color: #8A97A8; font-size: 11px; font-weight: 700; }
QLabel#counterLabel[full="true"] { color: #D95C45; }

/* --- поля ввода --- */
QWidget#requestForm QPlainTextEdit, QWidget#requestForm QLineEdit, QWidget#requestForm QDateEdit {
    background-color: #FFFFFF; border: 2px solid #E1E8F1; border-radius: 12px;
    padding: 9px 12px; font-size: 14px; color: #3A4A5C;
    selection-background-color: #F4D8CC; selection-color: #2E659C;
}
QWidget#requestForm QPlainTextEdit:hover, QWidget#requestForm QLineEdit:hover,
QWidget#requestForm QDateEdit:hover { border-color: #C4D1E1; }
QWidget#requestForm QPlainTextEdit:focus, QWidget#requestForm QLineEdit:focus,
QWidget#requestForm QDateEdit:focus { border: 2px solid #2E659C; }
QWidget#requestForm QDateEdit { font-weight: 800; color: #2E659C; min-height: 24px; }
QWidget#requestForm QDateEdit::drop-down {
    subcontrol-origin: padding; subcontrol-position: center right;
    width: 34px; border: none; background: transparent;
}
QWidget#requestForm QDateEdit::down-arrow { image: url(%(chevron)s); width: 14px; height: 14px; }

/* --- календарь --- */
QCalendarWidget QWidget#qt_calendar_navigationbar { background-color: #F0F6FF; }
QCalendarWidget QToolButton {
    background: transparent; color: #2E659C; font-weight: 800; border: none;
    border-radius: 6px; padding: 4px 8px; margin: 2px;
}
QCalendarWidget QToolButton:hover { background-color: #DCE8F6; }
QCalendarWidget QAbstractItemView {
    background-color: #FFFFFF; color: #3A4A5C; selection-background-color: #2E659C;
    selection-color: #FFFFFF; outline: none;
}
QCalendarWidget QAbstractItemView:disabled { color: #C4D1E1; }

/* --- быстрый выбор срока --- */
QPushButton#chip7, QPushButton#chip14, QPushButton#chip30 {
    background-color: #FFFFFF; color: #2E659C; border: 2px solid #E1E8F1;
    border-radius: 15px; padding: 5px 14px; font-size: 13px; font-weight: 800;
}
QPushButton#chip7:hover, QPushButton#chip14:hover, QPushButton#chip30:hover { border-color: #2E659C; background-color: #F0F6FF; }
QPushButton#chip7:checked, QPushButton#chip14:checked, QPushButton#chip30:checked { background-color: #2E659C; color: #FFFFFF; border-color: #2E659C; }

/* --- плитка со сроком --- */
QFrame#termBox { background-color: #FFFFFF; border: 2px solid #F4D8CC; border-radius: 14px; }
QFrame#termBox QLabel { background: transparent; border: none; }
QWidget#requestForm QLabel#daysLabel { color: #2E659C; font-size: 22px; font-weight: 800; }
QWidget#requestForm QLabel#daysLabel[bad="true"] { color: #D95C45; }
QLabel#termHint { color: #8A97A8; font-size: 12px; font-weight: 600; }
QLabel#termHint[bad="true"] { color: #D95C45; }

/* --- согласие (опека) --- */
QFrame#agreeBox { background-color: #FFFFFF; border: 2px solid #E1E8F1; border-radius: 14px; }
QFrame#agreeBox:hover { border-color: #C4D1E1; }
QFrame#agreeBox QLabel { background: transparent; border: none; color: #3A4A5C; font-size: 13px; font-weight: 600; }
QWidget#requestForm QCheckBox::indicator {
    width: 20px; height: 20px; border: 2px solid #C4D1E1; border-radius: 6px; background-color: #FFFFFF;
}
QWidget#requestForm QCheckBox::indicator:hover { border-color: #2E659C; }
QWidget#requestForm QCheckBox::indicator:checked {
    background-color: #2E659C; border: 2px solid #2E659C; image: url(%(check)s);
}

/* --- «что будет дальше» --- */
QFrame#noteBox { background-color: #FDF3F0; border: none; border-radius: 12px; }
QFrame#noteBox QLabel { background: transparent; border: none; color: #8A5A4B; font-size: 12px; font-weight: 600; }
QFrame#noteBox QLabel#noteTitle { color: #D95C45; font-size: 12px; font-weight: 800; }

/* --- сообщение об ошибке / успехе --- */
QWidget#requestForm QLabel#errorLabel {
    border-radius: 10px; padding: 9px 12px; font-size: 13px; font-weight: 700;
    color: #D95C45; background-color: #FDF0ED;
}
QWidget#requestForm QLabel#errorLabel[state="ok"] { color: #1F7A6F; background-color: #E8F5F2; }

/* --- главная кнопка --- */
QWidget#requestForm QPushButton#sendBtn {
    background-color: #2E659C; color: #FFFFFF; border: none; border-radius: 12px;
    min-height: 26px; padding: 10px 18px; font-size: 15px; font-weight: 800;
}
QWidget#requestForm QPushButton#sendBtn:hover { background-color: #3A76B0; }
QWidget#requestForm QPushButton#sendBtn:pressed { background-color: #24527F; }
QWidget#requestForm QPushButton#sendBtn:disabled { background-color: #B0BEC5; }
QWidget#requestForm QPushButton#sendBtn[done="true"] { background-color: #1F7A6F; }
QWidget#requestForm QPushButton#sendBtn[done="true"]:hover { background-color: #25907F; }
""" % {'chevron': _url('images/icon-chevron-down.png'), 'check': _url('images/icon-check-white.png')}


def apply_request_style(form):
    """Подключает общий стиль приложения и стиль форм заявок"""
    form.setObjectName('requestForm')
    with open(HERE / 'style.qss', encoding='utf-8') as f:
        form.setStyleSheet(f.read() + REQUEST_QSS)


def plural(number, forms):
    """plural(5, ('день', 'дня', 'дней')) -> 'дней'"""
    if 11 <= number % 100 <= 14:
        return forms[2]
    if number % 10 == 1:
        return forms[0]
    if 2 <= number % 10 <= 4:
        return forms[1]
    return forms[2]


def days_text(days):
    return f'{days} {plural(days, ("день", "дня", "дней"))}'


def years_text(age):
    return f'{age} {plural(age, ("год", "года", "лет"))}'


def _photo_pixmap(path, size, radius):
    result = QPixmap(size, size)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(0, 0, size, size, radius, radius)
    pixmap = QPixmap(path) if path and os.path.exists(path) else QPixmap()
    if pixmap.isNull():
        painter.fillPath(clip, QColor('#EEF2F7'))
        painter.setPen(QColor('#8A97A8'))
        painter.setFont(QFont('Nunito', 9))
        painter.drawText(result.rect(), Qt.AlignmentFlag.AlignCenter, 'Нет\nфото')
    else:
        scaled = pixmap.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
        painter.setClipPath(clip)
        painter.drawPixmap((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
    painter.end()
    return result


def fill_pet_header(form, pet):
    """Заполняет шапку формы: фото, кличка, вид / порода / возраст и приют.

    pet - словарь питомца или None (тогда показывается заглушка)."""
    form.photoLabel.setFixedSize(PHOTO_SIZE, PHOTO_SIZE)
    form.photoLabel.setCursor(Qt.CursorShape.PointingHandCursor)
    if pet is None:
        form.petLabel.setText('Питомец не найден')
        form.metaLabel.setText('')
        form.shelterInfoLabel.setText('')
        form.photoLabel.setPixmap(_photo_pixmap(None, PHOTO_SIZE, 16))
        return
    form.petLabel.setText(pet['name'])
    form.metaLabel.setText(f"{pet['kind']} · {pet['breed']} · {years_text(pet['age'])}")
    shelter = test_data.find_by_id(test_data.USERS, pet['shelter_id'])
    form.shelterInfoLabel.setText(shelter['name'] if shelter else '')
    photo = pet.get('photo', pet['name'].lower() + '.png')
    form.photoLabel.setPixmap(_photo_pixmap(photo, PHOTO_SIZE, 16))


def show_status(label, text, ok=False):
    """Сообщение под формой: пустой текст скрывает плашку, чтобы не оставалось пустого места"""
    label.setProperty('state', 'ok' if ok else 'error')
    label.style().unpolish(label)
    label.style().polish(label)
    label.setText(text)
    label.setVisible(bool(text))


def set_flag(widget, name, value):
    """Меняет динамическое свойство (bad / done / full) и обновляет стиль виджета"""
    widget.setProperty(name, 'true' if value else 'false')
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def mark_sent(button, on_done):
    """После отправки кнопка становится зелёной «Готово» и закрывает форму"""
    button.setText('Готово  ✓')
    set_flag(button, 'done', True)
    button.setEnabled(True)
    try:
        button.clicked.disconnect()
    except TypeError:
        pass
    button.clicked.connect(on_done)


def fix_phone_cursor(edit: QLineEdit):
    """В пустом поле с маской курсор сразу ставится на первую цифру, а не туда, куда кликнули"""
    def to_first_digit():
        digits = ''.join(c for c in edit.text()[2:] if c.isdigit())
        if not digits:
            edit.setCursorPosition(3)

    original_press = edit.mousePressEvent
    original_focus = edit.focusInEvent

    def press(event):
        original_press(event)
        to_first_digit()

    def focus_in(event):
        original_focus(event)
        QTimer.singleShot(0, to_first_digit)

    edit.mousePressEvent = press
    edit.focusInEvent = focus_in
