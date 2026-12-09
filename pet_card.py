import sys
import os
import shutil
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QWidget, QFileDialog
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont
from PyQt6.QtCore import Qt
import test_data
from validators import check_no_special


def make_rounded_pixmap(pixmap, width, height, radius=12):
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


def make_placeholder_pixmap(width, height, radius=12):
    result = QPixmap(width, height)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, width, height, radius, radius)
    painter.fillPath(path, QColor("#E0E0E0"))
    painter.setPen(QColor("#888888"))
    font = QFont("Arial", 10)
    painter.setFont(font)
    painter.drawText(result.rect(), Qt.AlignmentFlag.AlignCenter, "Нет\nфото")
    painter.end()
    return result


class PetCardWindow(QWidget):
    def __init__(self, user, pet_id):
        super().__init__()
        uic.loadUi('pet_card2.ui', self)
        with open('style.qss', encoding='utf-8') as f:
            self.setStyleSheet(f.read())

        self.user = user
        self.pet_id = pet_id
        self.is_edit_mode = False

        # Подключаем кнопки
        self.saveBtn.clicked.connect(self.save)
        self.editBtn.clicked.connect(self.enable_edit_mode)

        # Делаем фото кликабельным для смены
        self.photoLabel.mousePressEvent = self.on_photo_clicked

        # --- ЗАГРУЗКА ДАННЫХ ---
        if self.pet_id is not None:
            self.load_pet()
        else:
            self.statusLabel.setText('Статус: свободен')
            self.enable_edit_mode()

            # --- НАСТРОЙКА ПРАВ ДОСТУПА ---
        if self.user['role'] != 'shelter':
            # Если зашел пользователь:
            self.editBtn.hide()
            self.saveBtn.hide()
            self.deleteBtn.hide()
            self.set_read_only(True)
            self.adoptBtn.show()
            self.rentBtn.show()
        else:
            # Если зашел приют:
            self.adoptBtn.hide()
            self.rentBtn.hide()
            self.editBtn.show()
            self.saveBtn.hide()  # <-- ИСПРАВЛЕНО: Сохранить скрыто до нажатия Редактировать
            self.set_read_only(True)

    def on_photo_clicked(self, event):
        """Клик по фото (только для приюта в режиме редактирования)"""
        if self.is_edit_mode and self.user['role'] == 'shelter':
            self.change_photo()
        super().mousePressEvent(event)

    def set_read_only(self, readonly):
        self.nameEdit.setReadOnly(readonly)
        self.breedEdit.setReadOnly(readonly)
        self.ageEdit.setReadOnly(readonly)
        self.descriptionEdit.setReadOnly(readonly)
        self.catRadio.setEnabled(not readonly)
        self.dogRadio.setEnabled(not readonly)
        self.maleRadio.setEnabled(not readonly)
        self.femaleRadio.setEnabled(not readonly)

    def enable_edit_mode(self):
        self.is_edit_mode = True
        self.set_read_only(False)
        self.editBtn.hide()
        self.saveBtn.show()
        self.errorLabel.setText("")  # <-- ИСПРАВЛЕНО: Очищаем надпись "Сохранено"
        self.nameEdit.setFocus()

    def load_pet(self):
        pet = test_data.find_by_id(test_data.PETS, self.pet_id)
        if pet:
            self.nameEdit.setText(pet['name'])
            self.breedEdit.setText(pet['breed'])
            self.ageEdit.setText(str(pet['age']))
            self.descriptionEdit.setPlainText(pet['description'])
            shelter = test_data.find_by_id(test_data.USERS, pet['shelter_id'])
            if shelter:
                self.shelterName.setText(shelter['name'])
            if pet['kind'] == 'Собака':
                self.dogRadio.setChecked(True)
            else:
                self.catRadio.setChecked(True)

            if pet['sex'] == 'ж':
                self.femaleRadio.setChecked(True)
            else:
                self.maleRadio.setChecked(True)

            self.statusLabel.setText(f"Статус: {pet['status']}")
            self.load_photo(pet)

    def load_photo(self, pet):
        """Загружает фото (как в catalog.py)"""
        pet_photo_name = pet.get('photo', pet['name'].lower() + '.png')
        if os.path.exists(pet_photo_name):
            pixmap = QPixmap(pet_photo_name)
            rounded_pixmap = make_rounded_pixmap(pixmap, 250, 250, radius=15)
            self.photoLabel.setPixmap(rounded_pixmap)
        else:
            placeholder = make_placeholder_pixmap(250, 250, radius=15)
            self.photoLabel.setPixmap(placeholder)

    def change_photo(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Выберите фото питомца", "", "Images (*.png *.jpg *.jpeg)")
        if file_name:
            new_photo_name = self.nameEdit.text().strip().lower() + '.png'
            try:
                shutil.copy(file_name, new_photo_name)
                self.load_photo(self.nameEdit.text().strip())
            except Exception as e:
                self.errorLabel.setText(f"Ошибка при загрузке фото: {e}")

    def save(self):
        try:
            name = self.nameEdit.text().strip()
            if not name:
                raise ValueError('Кличка не может быть пустой')
            check_no_special(name, 'Кличка', extra='-')

            age_text = self.ageEdit.text().strip()
            check_no_special(age_text, 'Возраст')
            if not age_text.isdigit():
                raise ValueError('Возраст должен быть числом')
            age = int(age_text)
            if not 0 < age < 30:
                raise ValueError('Возраст должен быть больше 0 и меньше 30')

            kind = 'Собака' if self.dogRadio.isChecked() else 'Кошка'
            sex = 'ж' if self.femaleRadio.isChecked() else 'м'
            breed = self.breedEdit.text().strip()
            check_no_special(breed, 'Порода', extra='-')
            description = self.descriptionEdit.toPlainText().strip()
            # в описании кроме букв и цифр можно обычную пунктуацию и переносы строк
            check_no_special(description, 'Описание', extra='-.,!?:;()«»"\'—\n')

            if self.pet_id is None:
                new_id = test_data.next_id(test_data.PETS)
                test_data.PETS.append({
                    'id': new_id,
                    'shelter_id': self.user['id'],
                    'name': name,
                    'kind': kind,
                    'breed': breed,
                    'age': age,
                    'sex': sex,
                    'description': description,
                    'status': 'свободен'
                })
                self.pet_id = new_id
                self.statusLabel.setText('Статус: свободен')
            else:
                pet = test_data.find_by_id(test_data.PETS, self.pet_id)
                pet['name'] = name
                pet['kind'] = kind
                pet['breed'] = breed
                pet['age'] = age
                pet['sex'] = sex
                pet['description'] = description

            self.errorLabel.setText("Сохранено ✓")

            # Возвращаемся в режим чтения
            self.is_edit_mode = False
            self.set_read_only(True)
            self.saveBtn.hide()
            self.editBtn.show()

        except ValueError as error:
            self.errorLabel.setText(str(error))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = PetCardWindow(test_data.USERS[0], 1)
    ex.show()
    sys.exit(app.exec())