import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication, QWidget, QSizePolicy
from PyQt6.QtCore import QDate
from PyQt6 import uic
import test_data
from guest import is_guest, ask_login
from PyQt6.QtCore import Qt
from ux import add_shortcut, DoubleEnter
WINDOW = Qt.ShortcutContext.WindowShortcut
from form_common import apply_request_style, fill_pet_header, show_status, set_flag, mark_sent, days_text

MAX_DAYS = 30  # максимальный срок опеки


class RentalWindow(QWidget):
    def __init__(self, user, pet_id):
        super().__init__()
        uic.loadUi(str(Path(__file__).with_name('rental.ui')), self)
        apply_request_style(self)

        self.user = user
        self.pet_id = pet_id

        self.pet = test_data.find_by_id(test_data.PETS, self.pet_id)
        fill_pet_header(self, self.pet)
        self.errorLabel.hide()  # покажется, когда появится сообщение
        if self.pet is None:
            show_status(self.errorLabel, 'Не удалось найти питомца. Откройте окно заново из каталога.')
            self.sendBtn.setEnabled(False)

        today = QDate.currentDate()

        self.dateFromEdit.setMinimumDate(today)
        self.dateFromEdit.setDate(today)

        self.dateToEdit.setMinimumDate(today.addDays(1))
        self.dateToEdit.setMaximumDate(today.addDays(MAX_DAYS))
        self.dateToEdit.setDate(today.addDays(7))
        self.dateFromEdit.dateChanged.connect(self.on_from_changed)
        self.dateToEdit.dateChanged.connect(self.update_days)

        # быстрый выбор срока: кнопки 7 / 14 / 30 дней
        self.chips = {7: self.chip7, 14: self.chip14, 30: self.chip30}
        for days, button in self.chips.items():
            button.clicked.connect(lambda _checked=False, d=days: self.set_term(d))

        # клик по строке согласия переключает галочку (текст длинный, он не внутри QCheckBox)
        self.agreeCheckBox.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.agreeBox.mousePressEvent = lambda event: self.agreeCheckBox.toggle()
        self.sendBtn.clicked.connect(self.send)
        self.update_days()

        # Alt+1 / Alt+2 / Alt+3: срок 7 / 14 / 30 дней
        for days, key in ((7, 'Alt+1'), (14, 'Alt+2'), (30, 'Alt+3')):
            add_shortcut(self, key, lambda d=days: self.quick_term(d), WINDOW)
        # Enter два раза подряд отправляет заявку (после отправки - закрывает форму)
        self.double_enter = DoubleEnter(self, self.sendBtn.click, on_first=self.enter_hint,
                                        on_cancel=self.enter_hint_clear, context=WINDOW)

    ENTER_HINT = 'Нажмите Enter ещё раз, чтобы отправить заявку'

    def quick_term(self, days):
        if self.chip7.isEnabled():  # после отправки кнопки выключены
            self.set_term(days)

    def enter_hint(self):
        if self.sendBtn.isEnabled() and self.sendBtn.property('done') != 'true':
            show_status(self.errorLabel, self.ENTER_HINT, ok=True)

    def enter_hint_clear(self):
        if self.errorLabel.text() == self.ENTER_HINT:
            show_status(self.errorLabel, '')

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()  # внутри панели Esc закрывает её сам, это для отдельного окна
        else:
            super().keyPressEvent(event)

    def set_term(self, days):
        self.dateToEdit.setDate(self.dateFromEdit.date().addDays(days))
        self.update_days()

    def on_from_changed(self, date):
        """Дата окончания всегда позже начала и не дальше 30 дней от него"""
        self.dateToEdit.setMinimumDate(date.addDays(1))
        self.dateToEdit.setMaximumDate(date.addDays(MAX_DAYS))
        self.update_days()

    def update_days(self):
        days = self.dateFromEdit.date().daysTo(self.dateToEdit.date())
        bad = days < 1 or days > MAX_DAYS
        self.daysLabel.setText(days_text(max(days, 0)))
        set_flag(self.daysLabel, 'bad', bad)
        self.termHint.setText(f'Не дольше {MAX_DAYS} дней' if bad else
                              f'Вернуть до {self.dateToEdit.date().toString("dd.MM.yyyy")}')
        set_flag(self.termHint, 'bad', bad)
        for chip_days, button in self.chips.items():
            button.setChecked(chip_days == days)

    def send(self):
        if is_guest(self.user):
            ask_login(self, 'отправить заявку на опеку')
            return
        try:
            days = self.dateFromEdit.date().daysTo(self.dateToEdit.date())

            if not self.agreeCheckBox.isChecked():
                raise ValueError('Подтвердите обязательства: поставьте галочку')

            if days < 1:
                raise ValueError('Дата окончания должна быть позже даты начала')

            if days > MAX_DAYS:
                raise ValueError(f'Опека не может быть дольше {MAX_DAYS} дней')

            if self.pet is None:
                raise ValueError('Питомец не найден')

            if self.pet.get('archived') or self.pet['status'] != 'свободен':
                raise ValueError('Питомец уже на передержке!')

            for r in test_data.RENTALS:
                if r['pet_id'] == self.pet_id and r['user_id'] == self.user['id'] and r['status'] == 'ожидает':
                    raise ValueError('Вы уже отправили заявку на этого питомца')

            test_data.RENTALS.append({
                'id': test_data.next_id(test_data.RENTALS),
                'pet_id': self.pet_id,
                'user_id': self.user['id'],
                'date_from': self.dateFromEdit.date().toString('yyyy-MM-dd'),
                'date_to': self.dateToEdit.date().toString('yyyy-MM-dd'),
                'status': 'ожидает', 'submitted_on': QDate.currentDate().toString('yyyy-MM-dd'),
            })

            show_status(self.errorLabel, 'Заявка отправлена! Ждите решения приюта.', ok=True)
            for widget in (self.dateFromEdit, self.dateToEdit, self.chip7, self.chip14, self.chip30,
                           self.agreeCheckBox, self.agreeBox):
                widget.setEnabled(False)
            mark_sent(self.sendBtn, self.close)
            from request_events import submitted
            submitted(self, test_data.RENTALS[-1])

        except ValueError as error:
            show_status(self.errorLabel, str(error))


if __name__ == '__main__':
    from fonts import load_fonts
    app = QApplication(sys.argv)
    load_fonts()
    ex = RentalWindow(test_data.USERS[2], 2)
    ex.show()
    sys.exit(app.exec())
