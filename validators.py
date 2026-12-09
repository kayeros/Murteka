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
    """Телефон: только цифры, пробел и символы + ( ) -"""
    if not re.match(r'^[0-9+()\- ]+$', text):
        raise ValueError(f'{field}: допустимы только цифры и символы + ( ) -')
    return text
