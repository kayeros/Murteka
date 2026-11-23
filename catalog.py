import sys
import os
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem, QHeaderView, QLabel
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont
from PyQt6.QtCore import Qt
import test_data

from pet_card import PetCardWindow
from rental import RentalWindow
from adoption import AdoptionWindow
from review import ReviewWindow
from shelter import ShelterWindow

def make_rounded_pixmap(pixmap, width, height, radius=12):
    """Масштабирует картинку под width×height и скругляет углы."""
    scaled = pixmap.scaled(
        width, height,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation
    )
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
    """Создает красивую серую заглушку с текстом 'Нет фото'."""
    result = QPixmap(width, height)
    result.fill(Qt.GlobalColor.transparent)

    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    path = QPainterPath()
    path.addRoundedRect(0, 0, width, height, radius, radius)

    # Заливаем серым
    painter.fillPath(path, QColor("#E0E0E0"))

    # Рисуем текст
    painter.setPen(QColor("#888888"))
    font = QFont("Arial", 10)
    painter.setFont(font)
    painter.drawText(result.rect(), Qt.AlignmentFlag.AlignCenter, "Нет\nфото")
    painter.end()

    return result

class CatalogWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()
        uic.loadUi('catalog.ui', self)

        # Подключаем стили, если файл существует
        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

        self.user = user

        # 2. Настройка видимости кнопок в зависимости от роли
        if self.user['role'] == 'shelter':
            self.rentBtn.setVisible(False)  # Приюту не нужно брать на опеку
            self.adoptBtn.setVisible(False)  # Приюту не нужно усыновлять
            self.btnMyApplications.setVisible(False)
        else:
            self.shelterBtn.setVisible(False)  # Пользователь не заходит в кабинет приюта

        # 3. Подключение сигналов фильтров
        self.searchEdit.textChanged.connect(self.load_pets)
        self.freeCheck.stateChanged.connect(self.load_pets)
        self.refreshBtn.clicked.connect(self.load_pets)

        # Настройка радиокнопок (подключаем к перезагрузке)
        self.catRadio.toggled.connect(self.load_pets)
        self.dogRadio.toggled.connect(self.load_pets)
        self.allRadio.toggled.connect(self.load_pets)

        # 4. Подключение кнопок действий
        self.openBtn.clicked.connect(self.open_card)
        self.rentBtn.clicked.connect(self.open_rental)
        self.adoptBtn.clicked.connect(self.open_adoption)

        role_text = "Пользователь" if self.user['role'] == 'user' else "Приют"
        self.nameLabel.setText(f"{self.user['name']} ({role_text})")

        # 5. Первичная загрузка
        self.load_pets()

    def load_pets(self):
        """Заполняет таблицу petsTable питомцами с учетом фильтров"""
        self.petsTable.setRowCount(0)
        row = 0
        search = self.searchEdit.text().strip().lower()

        # --- УВЕЛИЧЕННЫЕ РАЗМЕРЫ ---
        PHOTO_W = 140
        PHOTO_H = 160
        ROW_HEIGHT = 170  # 160px фото + 10px отступы
        RADIUS = 12

        for pet in test_data.PETS:
            # Фильтры
            if search not in pet['name'].lower(): continue
            if self.catRadio.isChecked() and pet['kind'] != 'Кошка': continue
            if self.dogRadio.isChecked() and pet['kind'] != 'Собака': continue
            if self.freeCheck.isChecked() and pet['status'] != 'свободен': continue

            self.petsTable.insertRow(row)

            # --- КОЛОНКА 0: ФОТО ---
            img_label = QLabel()
            img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            img_label.setStyleSheet("background: transparent;")

            pet_photo_name = pet.get('photo', pet['name'].lower() + '.png')
            pixmap = None

            if os.path.exists(pet_photo_name):
                pixmap = QPixmap(pet_photo_name)

            if pixmap and not pixmap.isNull():
                rounded_pixmap = make_rounded_pixmap(pixmap, PHOTO_W, PHOTO_H, RADIUS)
            else:
                rounded_pixmap = make_placeholder_pixmap(PHOTO_W, PHOTO_H, RADIUS)

            img_label.setPixmap(rounded_pixmap)
            self.petsTable.setCellWidget(row, 0, img_label)

            photo_item = QTableWidgetItem()
            photo_item.setData(Qt.ItemDataRole.UserRole, pet['id'])
            self.petsTable.setItem(row, 0, photo_item)

            # --- ОСТАЛЬНЫЕ КОЛОНКИ (С ВЫРАВНИВАНИЕМ К ВЕРХУ) ---
            # Создаем переменную для выравнивания: влево и вверх
            align_top_left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop

            # Кличка
            name_item = QTableWidgetItem(pet['name'])
            name_item.setTextAlignment(align_top_left)
            self.petsTable.setItem(row, 1, name_item)

            # Порода
            breed_item = QTableWidgetItem(f"{pet['kind']}, {pet['breed']}")
            breed_item.setTextAlignment(align_top_left)
            self.petsTable.setItem(row, 2, breed_item)

            # Возраст
            age_item = QTableWidgetItem(f"{pet['age']} г.")
            age_item.setTextAlignment(align_top_left)
            self.petsTable.setItem(row, 3, age_item)

            # Обо мне (Описание)
            desc_item = QTableWidgetItem(pet['description'])
            # Для описания можно добавить Wrap (перенос текста), чтобы он не уходил за край
            desc_item.setTextAlignment(align_top_left | Qt.TextFlag.TextWordWrap)
            self.petsTable.setItem(row, 4, desc_item)

            self.petsTable.setRowHeight(row, ROW_HEIGHT)
            row += 1

        # --- НАСТРОЙКА ШИРИНЫ КОЛОНОК ---
        header = self.petsTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        # Делаем колонку чуть шире фото (120 + 30 = 150px)
        self.petsTable.setColumnWidth(0, PHOTO_W + 30)

        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)

        self.statusbar.showMessage(f'Найдено: {self.petsTable.rowCount()}')
    def selected_row(self):
        """Проверяет, выбрана ли строка"""
        row = self.petsTable.currentRow()
        if row == -1:
            raise ValueError('выберите питомца в таблице')
        return row

    def get_selected_pet_id(self):
        """Берёт ID питомца из ячейки с фото (UserRole)"""
        row = self.selected_row()
        item = self.petsTable.item(row, 0)
        if item is None:
            raise ValueError('не удалось получить ID питомца')
        pet_id = item.data(Qt.ItemDataRole.UserRole)
        if pet_id is None:
            raise ValueError('не удалось получить ID питомца')
        return int(pet_id)

    # --- ФУНКЦИИ ДЕЙСТВИЙ ---

    def open_card(self):
        try:
            pet_id = self.get_selected_pet_id()
            self.card_window = PetCardWindow(self.user, pet_id)
            self.card_window.show()
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_new_card(self):
        self.card_window = PetCardWindow(self.user, None)
        self.card_window.show()

    def open_rental(self):
        try:
            pet_id = self.get_selected_pet_id()
            self.rental_window = RentalWindow(self.user, pet_id)
            self.rental_window.show()
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_adoption(self):
        try:
            pet_id = self.get_selected_pet_id()
            self.adoption_window = AdoptionWindow(self.user, pet_id)
            self.adoption_window.show()
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_review(self):
        try:
            pet_id = self.get_selected_pet_id()
            pet = test_data.find_by_id(test_data.PETS, pet_id)
            if pet:
                self.review_window = ReviewWindow(self.user, pet['shelter_id'])
                self.review_window.show()
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_shelter(self):
        self.shelter_window = ShelterWindow(self.user)
        self.shelter_window.show()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = CatalogWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())