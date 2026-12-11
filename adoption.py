"""Окно заявки на усыновление. Запускать можно отдельно от проекта."""
import sys
from pathlib import Path

from PyQt6 import uic
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import QApplication, QWidget
import test_data
from form_common import (apply_request_style, fill_pet_header, show_status, set_flag,
                         mark_sent, fix_phone_cursor)

MAX_REASON = 500  # максимум символов в рассказе о себе


class AdoptionWindow(QWidget):
    def __init__(self, user, pet_id):
        super().__init__()
        # Форма лежит рядом с кодом; путь работает из любой папки запуска.
        uic.loadUi(str(Path(__file__).with_name('adoption.ui')), self)
        apply_request_style(self)
        self.user = user
        self.pet_id = pet_id

        self.errorLabel.hide()  # покажется, когда появится сообщение
        fix_phone_cursor(self.phoneEdit)
        self.reasonEdit.textChanged.connect(self.update_counter)
        self.sendBtn.clicked.connect(self.send)
        self.update_counter()
        self.show_pet_name()

    def update_counter(self):
        text = self.reasonEdit.toPlainText()
        if len(text) > MAX_REASON:  # обрезаем вставленный слишком длинный текст
            self.reasonEdit.setPlainText(text[:MAX_REASON])
            self.reasonEdit.moveCursor(QTextCursor.MoveOperation.End)
            return
        self.counterLabel.setText(f'{len(text)} / {MAX_REASON}')
        set_flag(self.counterLabel, 'full', len(text) >= MAX_REASON)

    def show_pet_name(self):
        # find_by_id возвращает словарь питомца или None.
        pet = test_data.find_by_id(test_data.PETS, self.pet_id)
        fill_pet_header(self, pet)
        if pet is None:
            show_status(self.errorLabel, 'Не удалось найти питомца. Откройте окно заново из каталога.')
            self.sendBtn.setEnabled(False)

    def send(self):
        try:
            reason = self.reasonEdit.toPlainText().strip()
            phone = self.phoneEdit.text()
            if not reason:
                raise ValueError('напишите, почему хотите взять питомца')
            if not self.phoneEdit.hasAcceptableInput():
                raise ValueError('введите телефон полностью')
            if self.user['role'] != 'user':
                raise ValueError('заявку может отправить только пользователь')
            pet = test_data.find_by_id(test_data.PETS, self.pet_id)
            if pet is None:
                raise ValueError('питомец не найден')
            if pet['status'] != 'свободен':
                raise ValueError('питомец сейчас недоступен для усыновления')

            # Запрещаем вторую ожидающую заявку от того же пользователя.
            for adoption in test_data.ADOPTIONS:
                if (adoption['pet_id'] == self.pet_id
                        and adoption['user_id'] == self.user['id']
                        and adoption['status'] == 'ожидает'):
                    raise ValueError('вы уже отправили заявку на этого питомца')

            # Меняем общий список в памяти, а не исходный файл test_data.py.
            test_data.ADOPTIONS.append({
                'id': test_data.next_id(test_data.ADOPTIONS),
                'pet_id': self.pet_id,
                'user_id': self.user['id'],
                'reason': reason,
                'phone': phone,
                'status': 'ожидает',
            })
            show_status(self.errorLabel, 'Заявка отправлена! Приют свяжется с вами.', ok=True)
            self.noteBox.hide()  # подсказка «Что дальше?» после отправки не нужна
            self.reasonEdit.setReadOnly(True)
            self.phoneEdit.setReadOnly(True)
            mark_sent(self.sendBtn, self.close)
        except ValueError as error:
            message = str(error)
            show_status(self.errorLabel, message[:1].upper() + message[1:])


if __name__ == '__main__':
    from fonts import load_fonts
    app = QApplication(sys.argv)
    load_fonts()
    # Рекс (id 2): на него ещё нет заявки Ивана. Для проверки дубля поставить 1.
    ex = AdoptionWindow(test_data.USERS[2], 2)
    ex.show()
    sys.exit(app.exec())
