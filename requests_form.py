import os
import sys
from datetime import date
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QWidget, QFrame, QLabel, QVBoxLayout
from dialogs import show_warning, show_info
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QPixmap
import test_data
import decisions
from pet_card import (make_rounded_pixmap, make_placeholder_pixmap, age_text, BADGE,
                      PHOTO_W, PHOTO_H, put_shelter_logo)

# цвет бейджа статуса заявки на фото
STATUS_COLORS = {
    'ожидает': '#2E659C',
    'одобрено': '#1F7A6F',
    'отклонено': '#D95C45',
    'отозвана': '#8A97A8',
}


def days_text(n):
    """1 день, 2 дня, 7 дней"""
    if 11 <= n % 100 <= 14:
        word = 'дней'
    elif n % 10 == 1:
        word = 'день'
    elif 2 <= n % 10 <= 4:
        word = 'дня'
    else:
        word = 'дней'
    return f'{n} {word}'


def nice_date(text):
    """2026-11-01 -> 01.11.2026 (если формат другой, возвращает как есть)"""
    try:
        return date.fromisoformat(text).strftime('%d.%m.%Y')
    except (ValueError, TypeError):
        return str(text)


class RequestFormWindow(QWidget):
    request_changed = pyqtSignal()

    def __init__(self, user, req_type, req_id, parent=None):
        super().__init__(parent)
        uic.loadUi('request_form2.ui', self)

        self.user = user
        self.req_type = req_type
        self.req_id = req_id
        self.is_valid = False
        self.fail_text = ''

        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

        source = test_data.RENTALS if req_type == 'rental' else test_data.ADOPTIONS
        self.request = test_data.find_by_id(source, req_id)
        if not self.request: return self.fail("Заявка не найдена!")

        self.pet = test_data.find_by_id(test_data.PETS, self.request['pet_id'])
        if not self.pet: return self.fail("Питомец не найден!")

        if not self.has_access(): return self.fail("У вас нет доступа к этой заявке!")

        self.applicant = test_data.find_by_id(test_data.USERS, self.request['user_id'])

        self.is_valid = True
        self.setWindowTitle("Муртека · Заявка")
        self.fill_data()
        self.setup_buttons()

    def fail(self, text):
        # форма ещё не показана: текст ошибки покажет тот, кто её открывал (is_valid == False)
        self.fail_text = text

    def has_access(self):
        if self.user['role'] == 'shelter':
            return self.pet['shelter_id'] == self.user['id']
        return self.request['user_id'] == self.user['id']

    def is_shelter(self):
        return self.user['role'] == 'shelter'

    def fill_data(self):
        # фото питомца (как в карточке питомца)
        img_name = self.pet.get('photo', f"{self.pet['name'].lower()}.png")
        pixmap = QPixmap(img_name) if os.path.exists(img_name) else QPixmap()
        if not pixmap.isNull():
            self.photoLabel.setPixmap(make_rounded_pixmap(pixmap, PHOTO_W, PHOTO_H, radius=18))
        else:
            self.photoLabel.setPixmap(make_placeholder_pixmap(PHOTO_W, PHOTO_H, radius=18))

        # бейдж статуса заявки на фото
        status = self.request['status']
        color = STATUS_COLORS.get(status, '#8A97A8')
        self.statusLabel.setText('●  ' + status[:1].upper() + status[1:])
        self.statusLabel.setStyleSheet(BADGE + color + ';')
        self.statusLabel.ensurePolished()
        self.statusLabel.adjustSize()
        self.statusLabel.move(10, PHOTO_H - self.statusLabel.height() - 10)
        self.statusLabel.raise_()

        # питомец: кличка, приют, плитки, описание
        self.nameEdit.setText(self.pet['name'])
        self.nameEdit.setReadOnly(True)
        shelter = test_data.find_by_id(test_data.USERS, self.pet['shelter_id'])
        self.shelterName.setText(shelter['name'] if shelter else "Неизвестен")
        put_shelter_logo(self.verticalLayout, self.shelterName, shelter)
        self.ageValue.setText(test_data.pet_age(self.pet))
        self.sexValue.setText({'ж': 'Девочка', 'м': 'Мальчик'}.get(self.pet['sex'], 'Не указан'))
        self.kindValue.setText(self.pet['kind'])
        self.breedValue.setText(self.pet['breed'] or '—')
        self.descLabel.setText(self.pet['description'] or 'Описания пока нет.')

        self.fill_request()

    def add_tile(self, caption, value, row, col, span=1):
        """Плитка «подпись + значение» в блоке заявки"""
        tile = QFrame()
        tile.setObjectName('reqTile')
        box = QVBoxLayout(tile)
        box.setContentsMargins(12, 8, 12, 9)
        box.setSpacing(0)
        caption_label = QLabel(caption)
        caption_label.setObjectName('reqTileCaption')
        value_label = QLabel(value)
        value_label.setObjectName('reqTileValue')
        value_label.setWordWrap(True)
        box.addWidget(caption_label)
        box.addWidget(value_label)
        self.reqTilesLayout.addWidget(tile, row, col, 1, span)

    def fill_request(self):
        """Блок «Данные заявки»: кто просит и на что (приюту видно заявителя и телефон)"""
        self.reqTilesLayout.setColumnStretch(0, 1)
        self.reqTilesLayout.setColumnStretch(1, 1)
        row = 0

        if self.is_shelter():
            name = self.applicant['name'] if self.applicant else "Неизвестен"
            phone = self.request.get('phone') or (self.applicant or {}).get('phone', '—')
            self.add_tile('Заявитель', name, row, 0)
            self.add_tile('Телефон', phone, row, 1)
            row += 1
        elif self.request.get('phone'):
            self.add_tile('Телефон для связи', self.request['phone'], row, 0, span=2)
            row += 1

        if self.req_type == 'rental':
            start, end = self.request['date_from'], self.request['date_to']
            period = f"{nice_date(start)} — {nice_date(end)}"
            try:
                days = (date.fromisoformat(end) - date.fromisoformat(start)).days
                if days > 0:
                    period += f"   ·   {days_text(days)}"
            except (ValueError, TypeError):
                pass
            self.add_tile('Период опеки', period, row, 0, span=2)
            text = ''
        else:
            text = (self.request.get('reason') or '').strip()

        submitted = self.request.get('submitted_on') or self.request.get('consent', {}).get('timestamp', '')[:10]
        self.add_tile('Дата подачи', nice_date(submitted) if submitted else 'Не указана', row + 1, 0, span=2)
        if self.request.get('decision_reason'):
            self.add_tile('Причина отказа', self.request['decision_reason'], row + 2, 0, span=2)
        if self.request.get('returned_on'):
            self.add_tile('Дата возврата', nice_date(self.request['returned_on']), row + 2, 0, span=2)
        # комментарий заявителя (есть у заявки на усыновление)
        self.reqTextCaption.setVisible(bool(text))
        self.reqTextLabel.setVisible(bool(text))
        self.reqTextCaption.setText('Комментарий заявителя' if self.is_shelter() else 'Ваш комментарий')
        self.reqTextLabel.setText(text)

    def setup_buttons(self):
        self.deleteBtn.setVisible(False)
        self.approveBtn.setVisible(False)
        self.rejectBtn.setVisible(False)
        self.errorLabel.setVisible(False)

        if self.request['status'] != 'ожидает':
            return

        if self.is_shelter():
            self.approveBtn.setVisible(True)
            self.rejectBtn.setVisible(True)
            self.approveBtn.clicked.connect(self.approve_request)
            self.rejectBtn.clicked.connect(self.reject_request)
        else:
            self.deleteBtn.setVisible(True)
            self.deleteBtn.clicked.connect(self.withdraw_request)

    # --- ДЕЙСТВИЯ ---
    def finish(self, message):
        show_info(self, "Готово", message)
        self.request_changed.emit()
        self.close()

    def still_pending(self):
        if self.request['status'] != 'ожидает':
            show_warning(self, "Заявка уже обработана", "Её статус уже изменён, повторно обработать нельзя.")
            return False
        return True

    def withdraw_request(self):
        if self.is_shelter() or not self.still_pending(): return
        decisions.set_status(self.request, 'отозвана')
        self.finish("Вы отозвали заявку.")

    def approve_request(self):
        if not self.is_shelter() or not self.still_pending(): return
        try:
            decisions.approve(self.user, self.req_type, self.request)
        except ValueError as error:
            show_warning(self, 'Нельзя одобрить заявку', str(error))
            return
        self.finish("Заявка одобрена!")

    def reject_request(self):
        if not self.is_shelter() or not self.still_pending(): return
        from PyQt6.QtWidgets import QInputDialog
        reason, ok = QInputDialog.getMultiLineText(self, 'Отказ', 'Причина для заявителя')
        if not ok:
            return
        try:
            decisions.reject(self.user, self.request, reason)
        except ValueError as error:
            show_warning(self, 'Отказ не сохранён', str(error))
            return
        self.finish("Заявка отклонена.")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    first = test_data.RENTALS[0]
    ex = RequestFormWindow(test_data.USERS[0], 'rental', first['id'])
    if ex.is_valid:
        ex.show()
        sys.exit(app.exec())
