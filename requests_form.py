import os
import sys
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QWidget, QMessageBox
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt
import test_data


class RequestFormWindow(QWidget):
    def __init__(self, user, req_type, req_id):
        super().__init__()
        uic.loadUi('request_form.ui', self)  # Загружаем форму

        self.user = user
        self.req_type = req_type
        self.req_id = req_id

        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

        # 1. Находим саму заявку
        if req_type == 'rental':
            self.request = test_data.find_by_id(test_data.RENTALS, req_id)
        else:
            self.request = test_data.find_by_id(test_data.ADOPTIONS, req_id)

        if not self.request:
            QMessageBox.warning(self, "Ошибка", "Заявка не найдена!")
            self.close()
            return

        # 2. Находим питомца
        self.pet = test_data.find_by_id(test_data.PETS, self.request['pet_id'])
        if not self.pet:
            QMessageBox.warning(self, "Ошибка", "Питомец не найден!")
            self.close()
            return

        # 3. Заполняем интерфейс
        self.fill_data()

        # 4. Настраиваем видимость кнопок в зависимости от роли
        self.setup_buttons()

    def fill_data(self):
        """Заполняет поля карточки"""
        # Фото
        img_name = self.pet.get('photo', f"{self.pet['name'].lower()}.png")
        if os.path.exists(img_name):
            pixmap = QPixmap(img_name)
            if not pixmap.isNull():
                self.photoLabel.setPixmap(pixmap.scaled(250, 250, Qt.AspectRatioMode.KeepAspectRatio,
                                                        Qt.TransformationMode.SmoothTransformation))
            else:
                self.photoLabel.setText("Нет фото")
        else:
            self.photoLabel.setText("Нет фото")
            self.photoLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Текстовые поля
        self.nameEdit.setText(self.pet['name'])
        self.nameEdit.setReadOnly(True)

        # Приют
        shelter = test_data.find_by_id(test_data.USERS, self.pet['shelter_id'])
        self.shelterName.setText(shelter['name'] if shelter else "Неизвестен")

        self.breedEdit.setText(self.pet['breed'])
        self.breedEdit.setReadOnly(True)

        self.ageEdit.setText(f"{self.pet['age']} г.")
        self.ageEdit.setReadOnly(True)

        # Радиокнопки (вид и пол)
        if self.pet['kind'] == 'Кошка':
            self.catRadio.setChecked(True)
        elif self.pet['kind'] == 'Собака':
            self.dogRadio.setChecked(True)

        if self.pet['sex'] == 'м':
            self.maleRadio.setChecked(True)
        elif self.pet['sex'] == 'ж':
            self.femaleRadio.setChecked(True)

        # Отключаем радиокнопки, чтобы нельзя было менять
        self.catRadio.setEnabled(False)
        self.dogRadio.setEnabled(False)
        self.maleRadio.setEnabled(False)
        self.femaleRadio.setEnabled(False)

        # Описание питомца
        self.descriptionEdit.setPlainText(self.pet['description'])
        self.descriptionEdit.setReadOnly(True)

        # Описание заявки (для опеки - даты, для усыновления - причина)
        if self.req_type == 'rental':
            self.requestDescriptionLabel.setText("Период опеки:")
            self.requestDescriptionEdit.setPlainText(f"С {self.request['date_from']} по {self.request['date_to']}")
        else:
            self.requestDescriptionLabel.setText("Причина усыновления:")
            self.requestDescriptionEdit.setPlainText(self.request['reason'])
        self.requestDescriptionEdit.setReadOnly(True)

        # Статус
        self.statusLabel.setText(f"Статус заявки: {self.request['status']}")

    def setup_buttons(self):
        """Показывает нужные кнопки в зависимости от того, кто открыл окно"""
        # Скрываем все кнопки по умолчанию
        self.deleteBtn.setVisible(False)
        self.approveBtn.setVisible(False)
        self.discardBtn.setVisible(False)
        self.errorLabel.setVisible(False)

        # Если заявка уже не "ожидает", кнопки не нужны
        if self.request['status'] != 'ожидает':
            return

        # Пользователь видит только "Отозвать"
        if self.user['role'] == 'user':
            self.deleteBtn.setVisible(True)
            self.deleteBtn.clicked.connect(self.withdraw_request)

        # Приют видит "Принять" и "Отклонить"
        elif self.user['role'] == 'shelter':
            self.approveBtn.setVisible(True)
            self.discardBtn.setVisible(True)
            self.approveBtn.clicked.connect(self.approve_request)
            self.discardBtn.clicked.connect(self.reject_request)

    # --- ДЕЙСТВИЯ ---

    def withdraw_request(self):
        """Пользователь отзывает заявку"""
        self.request['status'] = 'отозвана'
        QMessageBox.information(self, "Готово", "Вы отозвали заявку.")
        self.close()

    def approve_request(self):
        """Приют одобряет заявку"""
        if self.pet['status'] != 'свободен':
            QMessageBox.warning(self, "Ошибка", f"Питомец {self.pet['name']} уже занят!")
            return

        self.request['status'] = 'одобрено'

        # Меняем статус питомца
        if self.req_type == 'rental':
            self.pet['status'] = 'на опеке'
        else:
            self.pet['status'] = 'усыновлён'

        QMessageBox.information(self, "Готово", "Заявка одобрена!")
        self.close()

    def reject_request(self):
        """Приют отклоняет заявку"""
        self.request['status'] = 'отклонено'
        QMessageBox.information(self, "Готово", "Заявка отклонена.")
        self.close()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    # Для теста: можно поменять на test_data.USERS[2] (пользователь) или [0] (приют)
    ex = RequestFormWindow(test_data.USERS[2])
    ex.show()
    sys.exit(app.exec())