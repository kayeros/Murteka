"""Общие проверки полей ввода (используются в окнах приложения)."""
import re

# Разрешены только буквы (рус/лат), цифры и пробел. Дефис добавляем через extra.
_BASE = r'A-Za-zА-Яа-яЁё0-9 '


def check_no_special(text, field='Поле', extra=''):
    """Бросает ValueError, если в тексте есть специальные символы.

    extra - дополнительные допустимые символы (например '-' или '.,!?').
    """
    allowed = re.compile('^[' + _BASE + re.escape(extra) + ']*$')
    if not allowed.match(text):
        raise ValueError(f'{field}: использованы недопустимые символы! ')
    return text


def check_not_empty(text, message):
    """Бросает ValueError, если строка пустая (после strip)."""
    if not text.strip():
        raise ValueError(message)
    return text


def check_phone(text, field='Телефон'):
    """Телефон строго в формате +7(912)345-67-89 (как маска в окнах регистрации и заявки)."""
    if not re.fullmatch(r'\+7\(\d{3}\)\d{3}-\d{2}-\d{2}', text.strip()):
        raise ValueError(f'{field}: введите номер полностью в формате +7(912)345-67-89')
    return text
