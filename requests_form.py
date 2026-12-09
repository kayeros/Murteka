import os
import sys
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QWidget, QMessageBox
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor
from PyQt6.QtCore import Qt, pyqtSignal
import test_data


def make_rounded_pixmap(pixmap, width, height, radius=15):
    scaled = pixmap.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
    x = (scaled.width() - width) // 2
    y = (scaled.height() - height) // 2
    cropped = scaled.copy(x, y, width, height)
    result = QPixmap(width, height)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, width, height, radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return result


class RequestFormWindow(QWidget):
    request_changed = pyqtSignal()

    def __init__(self, user, req_type, req_id, parent=None):
        super().__init__(parent)
        uic.loadUi('request_form2.ui', self)

        self.user = user
        self.req_type = req_type
        self.req_id = req_id
        self.is_valid = False
        self.edit_mode = False  # Флаг редактирования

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
        self.setWindowTitle("Муртека: Заявка")
        self.fill_data()
        self.setup_buttons()

    def fail(self, text):
        QMessageBox.warning(self, "Ошибка", text)
        self.close()

    def has_access(self):
        if self.user['role'] == 'shelter':
            return self.pet['shelter_id'] == self.user['id']
        return self.request['user_id'] == self.user['id']

    def is_shelter(self):
        return self.user['role'] == 'shelter'

    def fill_data(self):
        img_name = self.pet.get('photo', f"{self.pet['name'].lower()}.png")
        pixmap = QPixmap(img_name) if os.path.exists(img_name) else QPixmap()
        if not pixmap.isNull():
            self.photoLabel.setPixmap(make_rounded_pixmap(pixmap, 250, 250, radius=20))
        else:
            self.photoLabel.setText("Нет фото")
            self.photoLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.nameEdit.setText(self.pet['name'])
        self.nameEdit.setReadOnly(not self.edit_mode)

        shelter = test_data.find_by_id(test_data.USERS, self.pet['shelter_id'])
        self.shelterName.setText(shelter['name'] if shelter else "Неизвестен")

        self.breedEdit.setText(self.pet['breed'])
        self.breedEdit.setReadOnly(not self.edit_mode)

        self.ageEdit.setText(str(self.pet['age']))
        self.ageEdit.setReadOnly(not self.edit_mode)

        self.catRadio.setChecked(self.pet['kind'] == 'Кошка')
        self.dogRadio.setChecked(self.pet['kind'] == 'Собака')
        self.maleRadio.setChecked(self.pet['sex'] == 'м')
        self.femaleRadio.setChecked(self.pet['sex'] == 'ж')

        for radio in (self.catRadio, self.dogRadio, self.maleRadio, self.femaleRadio):
            radio.setEnabled(self.edit_mode)

        self.descriptionEdit.setPlainText(self.pet['description'])
        self.descriptionEdit.setReadOnly(not self.edit_mode)

        # Описание заявки (оставляем как есть, но подпись универсальная)
        if self.req_type == 'rental':
            text = f"С {self.request['date_from']} по {self.request['date_to']}"
        else:
            text = self.request['reason']

        if self.is_shelter():
            name = self.applicant['name'] if self.applicant else "Неизвестен"
            phone = self.request.get('phone') or (self.applicant or {}).get('phone', '-')
            text = f"Заявитель: {name}\nТел: {phone}\n\n{text}"

        self.requestDescriptionEdit.setPlainText(text)
        self.requestDescriptionEdit.setReadOnly(True)  # Заявку нельзя редактировать

        self.statusLabel.setText(f"Статус заявки: {self.request['status']}")

    def setup_buttons(self):
        self.deleteBtn.setVisible(False)
        self.approveBtn.setVisible(False)
        self.rejectBtn.setVisible(False)
        self.editBtn.setVisible(False)  # По умолчанию скрываем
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
            # Пользователь может редактировать карточку (только для чтения, но кнопка для будущего)
            # Если нужно реальное редактирование - раскомментируй строку ниже
            # self.editBtn.setVisible(True)
            # self.editBtn.clicked.connect(self.toggle_edit)

    def toggle_edit(self):
        """Переключает режим редактирования"""
        self.edit_mode = not self.edit_mode
        self.fill_data()  # Перезагружаем данные с новым флагом

        if self.edit_mode:
            self.editBtn.setText("Сохранить")
        else:
            self.editBtn.setText("Редактировать")
            # Тут можно сохранить изменения в test_data, если нужно

    # --- ДЕЙСТВИЯ ---
    def finish(self, message):
        QMessageBox.information(self, "Готово", message)
        self.request_changed.emit()
        self.close()

    def still_pending(self):
        if self.request['status'] != 'ожидает':
            QMessageBox.warning(self, "Ошибка", "Заявка уже обработана.")
            return False
        return True

    def withdraw_request(self):
        if self.is_shelter() or not self.still_pending(): return
        self.request['status'] = 'отозвана'
        self.finish("Вы отозвали заявку.")

    def approve_request(self):
        if not self.is_shelter() or not self.still_pending(): return
        if self.pet['status'] != 'свободен':
            QMessageBox.warning(self, "Ошибка", f"Питомец {self.pet['name']} уже занят!")
            return
        self.request['status'] = 'одобрено'
        self.pet['status'] = 'на опеке' if self.req_type == 'rental' else 'усыновлён'
        self.finish("Заявка одобрена!")

    def reject_request(self):
        if not self.is_shelter() or not self.still_pending(): return
        self.request['status'] = 'отклонено'
        self.finish("Заявка отклонена.")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    first = test_data.RENTALS[0]
    ex = RequestFormWindow(test_data.USERS[0], 'rental', first['id'])
    if ex.is_valid:
        ex.show()
        sys.exit(app.exec())