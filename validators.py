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


def check_new_password(password):
    check_no_special(password, 'Пароль')
    if not 8 <= len(password.strip()) <= 128:
        raise ValueError('Пароль должен содержать от 8 до 128 символов')
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        raise ValueError('Пароль должен содержать буквы и цифры')


def check_name(text, field='Кличка', extra='-'):
    check_no_special(text, field, extra)
    if not any(ch.isalpha() for ch in text):
        raise ValueError(f'{field} — нужна хотя бы одна буква')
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


def phone_key(phone):
    digits = re.sub(r'\D', '', phone or '')
    if len(digits) == 11 and digits[0] in '78':
        digits = digits[1:]
    return digits if len(digits) == 10 else None


def check_account_phone(phone, users, current_id=None):
    check_phone(phone)
    key = phone_key(phone)
    for account in users:
        if account['id'] != current_id and phone_key(account.get('phone')) == key:
            raise ValueError('Этот номер телефона уже привязан к другому аккаунту')
