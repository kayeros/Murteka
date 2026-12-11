import sys
import os
from PyQt6 import uic
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QApplication, QMainWindow, QTableWidgetItem, QHeaderView, QLabel
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont
from PyQt6.QtCore import Qt
import test_data
from navigation import setup_navigation
from validators import check_no_special
from dialogs import show_warning
from overlay import show_form
from ux import add_shortcut, add_host_shortcut, focus_search, hand
from navigation import swap_window

from pet_card import PetCardWindow
from rental import RentalWindow
from adoption import AdoptionWindow
from review import show_reviews
from shelter import ShelterWindow

def make_rounded_pixmap(pixmap, width, height, radius=12):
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
    font = QFont("Nunito", 10)
    painter.setFont(font)
    painter.drawText(result.rect(), Qt.AlignmentFlag.AlignCenter, "Нет\nфото")
    painter.end()

    return result



class CatalogWindow(QMainWindow):
    def __init__(self, user, shelter_id=None):
        super().__init__()
        uic.loadUi('catalog.ui', self)

        # Содержимое подстраивается под высоту окна, чтобы нижние кнопки
        # не обрезались: если места мало, уменьшается только таблица
        self.centralwidget.setMinimumSize(1000, 0)
        self.contentWidget_2.setMinimumSize(890, 0)
        content = QVBoxLayout(self.contentWidget_2)
        content.setContentsMargins(0, 10, 0, 8)
        content.addWidget(self.gridLayout_3.parentWidget())
        outer = QVBoxLayout(self.centralwidget)
        outer.setContentsMargins(2, 6, 9, 2)
        outer.addWidget(self.horizontalLayout_2.parentWidget())

        # Если задан shelter_id - показываем только питомцев этого приюта
        self.shelter_filter = shelter_id

        # Подключаем стили, если файл существует
        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

        # Настройка бокового меню
        # Делаем все кнопки меню "переключаемыми" (checkable)
        self.btnCatalog.setCheckable(True)
        self.btnShelters.setCheckable(True)
        self.btnMyPets.setCheckable(True)
        # Подсвечиваем "Главную" по умолчанию
        self.btnCatalog.setChecked(True)

        self.user = user
        setup_navigation(self)  # переходы по боковому меню и выход

        pixmap_logo = QPixmap('images/logo.png')
        self.icon.setPixmap(pixmap_logo)
        self.icon.setPixmap(pixmap_logo.scaled(
            50, 50,
            Qt.AspectRatioMode.KeepAspectRatio, # Сохранять пропорции
            Qt.TransformationMode.SmoothTransformation # Делать картинку гладкой
        ))

        if self.user['role'] == 'shelter':
            self.rentBtn.setVisible(False)  # Приюту не нужно брать на опеку
            self.adoptBtn.setVisible(False)  # Приюту не нужно усыновлять
            self.btnMyApplications.setVisible(False)
        else:
            self.btnMyPets.setVisible(False)
            self.btnRequests.setVisible(False)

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
        self.petsTable.cellDoubleClicked.connect(lambda *_: self.open_card())  # двойной клик открывает карточку
        self.rentBtn.clicked.connect(self.open_rental)
        self.adoptBtn.clicked.connect(self.open_adoption)

        self.shelterNameLabel.setText(f"{self.user['name']}")

        # Колонка «Приют» стоит перед «Обо мне»
        self.petsTable.setColumnCount(6)
        self.petsTable.setHorizontalHeaderItem(5, QTableWidgetItem('ПРИЮТ'))
        self.petsTable.horizontalHeader().moveSection(5, 4)

        # 5. Первичная загрузка
        self.load_pets()

        # 6. Горячие клавиши
        # Enter на выбранном питомце открывает карточку (работает, пока фокус в таблице)
        add_shortcut(self.petsTable, ['Return', 'Enter'], self.open_card, Qt.ShortcutContext.WidgetShortcut)
        add_host_shortcut(self, 'F5', self.load_pets)  # обновить список
        add_host_shortcut(self, 'Ctrl+F', lambda: focus_search(self.searchEdit))

    def switch_tab(self, active_btn):
        # Снимаем выделение со всех кнопок
        self.btnCatalog.setChecked(False)
        self.btnShelters.setChecked(False)
        self.btnMyPets.setChecked(False)
        self.btnRequests.setChecked(False)
        self.btnStats.setChecked(False)
        # Включаем выделение на нажатой
        active_btn.setChecked(True)
        # Тут в будущем нужно прописать логику смены страниц

    def load_pets(self):
        """Заполняет таблицу petsTable питомцами с учетом фильтров"""
        # Поиск без специальных символов (допустим дефис, например «Мини-Мус»)
        try:
            # Разрешаем буквы, цифры, пробел и дефис
            check_no_special(self.searchEdit.text(), 'Поиск', extra='-')
        except ValueError as error:
            show_warning(self, "Ошибка ввода", str(error))
            return # Прерываем загрузку, чтобы не показывать мусор

        self.petsTable.setRowCount(0)
        row = 0
        search = self.searchEdit.text().strip().lower()

        # --- РАЗМЕРЫ ---
        PHOTO_W = 120
        PHOTO_H = 120
        ROW_HEIGHT = 130  # Высота строки чуть больше фото
        RADIUS = 12

        # Выравнивание по левому краю, но ПО ЦЕНТРУ по вертикали
        align_center_left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        for pet in test_data.PETS:
            # Фильтры
            if self.shelter_filter is not None and pet['shelter_id'] != self.shelter_filter: continue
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
            hand(img_label)  # над фото курсор-рука
            self.petsTable.setCellWidget(row, 0, img_label)

            photo_item = QTableWidgetItem()
            photo_item.setData(Qt.ItemDataRole.UserRole, pet['id'])
            self.petsTable.setItem(row, 0, photo_item)

            # --- ОСТАЛЬНЫЕ КОЛОНКИ ---
            # Кличка
            name_item = QTableWidgetItem(pet['name'])
            name_item.setTextAlignment(align_center_left)
            self.petsTable.setItem(row, 1, name_item)

            # Порода
            breed_item = QTableWidgetItem(f"{pet['kind']},\n{pet['breed']}")
            breed_item.setTextAlignment(align_center_left)
            self.petsTable.setItem(row, 2, breed_item)

            # Возраст
            age_item = QTableWidgetItem(f"{pet['age']} г.")
            age_item.setTextAlignment(align_center_left)
            self.petsTable.setItem(row, 3, age_item)

            # Обо мне (Описание)
            desc_item = QTableWidgetItem(pet['description'])
            desc_item.setTextAlignment(align_center_left | Qt.TextFlag.TextWordWrap)
            self.petsTable.setItem(row, 4, desc_item)

            self.petsTable.setCellWidget(row, 5, self.make_shelter_cell(pet['shelter_id']))

            self.petsTable.setRowHeight(row, ROW_HEIGHT)
            row += 1

        # --- НАСТРОЙКА ШИРИНЫ КОЛОНОК ---
        header = self.petsTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.petsTable.setColumnWidth(0, PHOTO_W + 30) # Чуть шире фото

        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.petsTable.setColumnWidth(5, 140)

        message = f'Найдено: {self.petsTable.rowCount()}'
        if self.shelter_filter is not None:
            shelter = test_data.find_by_id(test_data.USERS, self.shelter_filter)
            if shelter:
                message = f"Питомцы приюта {shelter['name']}. " + message
        self.statusbar.showMessage(message)

    def make_shelter_cell(self, shelter_id):
        """Ячейка таблицы: логотип приюта и название под ним"""
        from shelters_cat import shelter_logo

        cell = QWidget()
        cell.setStyleSheet("background: transparent;")
        box = QVBoxLayout(cell)
        box.setContentsMargins(6, 6, 6, 6)
        box.setAlignment(Qt.AlignmentFlag.AlignCenter)

        shelter = test_data.find_by_id(test_data.USERS, shelter_id)
        if shelter:
            logo = shelter_logo(shelter, 60)
            if logo:
                picture = QLabel()
                picture.setPixmap(logo)
                hand(picture)
                picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
                box.addWidget(picture)
            name = QLabel(shelter['name'].removeprefix('Приют '))
            name.setWordWrap(True)
            name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.addWidget(name)
        return cell

    def reset_shelter_filter(self):
        """Сбрасывает фильтр по приюту и показывает всех питомцев"""
        self.shelter_filter = None
        self.load_pets()

    def selected_row(self):
        """Проверяет, выбрана ли строка"""
        row = self.petsTable.currentRow()
        if row == -1:
            show_warning(self, "Питомец не выбран", 'Выберите питомца в таблице, чтобы продолжить.')
            raise ValueError('выберите питомца в таблице')
        if len({index.row() for index in self.petsTable.selectedIndexes()}) > 1:
            show_warning(self, "Выбрано несколько питомцев", 'Выделите одного питомца, чтобы продолжить.')
            raise ValueError('выделено несколько питомцев, выберите одного')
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
            show_form(self, PetCardWindow(self.user, pet_id), 'КАРТОЧКА ПИТОМЦА', max_size=(600, 720),
                      fit_content=True, on_closed=self.load_pets)
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_new_card(self):
        show_form(self, PetCardWindow(self.user, None), 'НОВЫЙ ПИТОМЕЦ', max_size=(600, 720),
                  fit_content=True, on_closed=self.load_pets)

    def check_pet_free(self, pet_id):
        """Заявку можно подать только на свободного питомца: проверяем до открытия формы."""
        pet = next((p for p in test_data.PETS if p.get('id') == pet_id), None)
        if pet is not None and pet.get('status') != 'свободен':
            raise ValueError(f"{pet['name']} сейчас {pet['status']}, заявку подать нельзя")

    def open_rental(self):
        try:
            pet_id = self.get_selected_pet_id()
            self.check_pet_free(pet_id)
            show_form(self, RentalWindow(self.user, pet_id), 'ЗАЯВКА НА ОПЕКУ', max_size=(560, 760), fit_content=True)
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_adoption(self):
        try:
            pet_id = self.get_selected_pet_id()
            self.check_pet_free(pet_id)
            show_form(self, AdoptionWindow(self.user, pet_id), 'ЗАЯВКА НА УСЫНОВЛЕНИЕ', max_size=(560, 760), fit_content=True)
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_review(self):
        try:
            pet_id = self.get_selected_pet_id()
            pet = test_data.find_by_id(test_data.PETS, pet_id)
            if pet:
                show_reviews(self, self.user, pet['shelter_id'])
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_shelter(self):
        swap_window(self, ShelterWindow(self.user))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = CatalogWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())