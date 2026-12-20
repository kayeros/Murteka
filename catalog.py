import sys
import os
from PyQt6 import uic
from PyQt6.QtWidgets import QComboBox, QPushButton, QStackedWidget, QHBoxLayout
from PyQt6.QtWidgets import QStyledItemDelegate, QStyle
from PyQt6.QtCore import QCollator, QEvent, QLocale, QRect
from functools import cmp_to_key
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QApplication, QMainWindow, QTableWidgetItem, QHeaderView, QLabel
from PyQt6.QtGui import QIcon, QPen, QPixmap, QPainter, QPainterPath, QColor, QFont
from PyQt6.QtCore import Qt
import test_data
from navigation import setup_navigation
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



def favorite_icon():
    icon = QIcon()
    path = QPainterPath()
    path.moveTo(12, 21)
    path.cubicTo(10, 19, 2, 14, 2, 8)
    path.cubicTo(2, 2, 9, 1, 12, 6)
    path.cubicTo(15, 1, 22, 2, 22, 8)
    path.cubicTo(22, 14, 14, 19, 12, 21)
    for state in (QIcon.State.Off, QIcon.State.On):
        pix = QPixmap(48, 48)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.scale(2, 2)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = state == QIcon.State.On
        painter.setPen(QPen(QColor('#F0745D' if active else '#2E659C'), 1.8))
        if active:
            painter.setBrush(QColor('#F0745D'))
        painter.drawPath(path)
        painter.end()
        icon.addPixmap(pix, QIcon.Mode.Normal, state)
    return icon


class CatalogHeader(QHeaderView):
    def paintSection(self, painter, rect, index):
        super().paintSection(painter, rect, index)
        if index == 6:
            icon_rect = QRect(0, 0, 20, 20)
            icon_rect.moveCenter(rect.center())
            self.heart.paint(painter, icon_rect)


class CatalogRows(QStyledItemDelegate):
    """Подсвечиваем строку целиком, включая ячейки с фото."""
    def __init__(self, table):
        super().__init__(table)
        self.table = table
        self.hover = -1
        table.setMouseTracking(True)
        table.viewport().installEventFilter(self)

    def reset_selection(self):
        self.hover = -1
        self.table.selectionModel().clear()
        self.table.viewport().update()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Hide:
            self.reset_selection()
        if event.type() in (QEvent.Type.MouseMove, QEvent.Type.Leave):
            row = -1 if event.type() == QEvent.Type.Leave else self.table.rowAt(int(event.position().y()))
            if row != self.hover:
                self.hover = row
                obj.update()
        return super().eventFilter(obj, event)

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        if index.row() == self.hover and not option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, QColor(75, 141, 215, 20))


def fit_pet_columns(window):
    # На широких экранах добавляем место для длинных кличек, пород и названий приютов.
    extra = min(1.0, max(0, window.width() - 1000) / 650)
    for column, base, growth in ((0, 124, 6), (1, 119, 43), (6, 50, 6), (2, 118, 52),
                                 (3, 82, 24), (5, 132, 52)):
        if column >= window.petsTable.columnCount():
            continue
        window.petsTable.setColumnWidth(column, round((base + growth * extra) * window.ui_scale))


def add_pet_row(window, row, pet, favorites=None):
    """Общая строка каталога и списка питомцев приюта."""
    if pet.get('archived'):
        pet = dict(pet, status='в архиве')
    # --- РАЗМЕРЫ ---
    PHOTO_W = 130
    PHOTO_H = 130
    RADIUS = 12

    # Выравнивание по левому краю, но ПО ЦЕНТРУ по вертикали
    align_center_left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

    window.petsTable.insertRow(row)

    # --- КОЛОНКА 0: ФОТО ---
    img_label = QLabel()
    img_label.setAlignment(align_center_left)
    img_label.setContentsMargins(1, 0, 0, 0)
    img_label.setStyleSheet("background: transparent;")

    pet_photo_name = pet.get('photo') or pet['name'].lower() + '.png'
    pixmap = None
    if os.path.isfile(pet_photo_name):
        stamp = os.stat(pet_photo_name).st_mtime_ns
        cached = window.previews.get(pet_photo_name)
        if cached is None or cached[0] != stamp:
            pixmap = QPixmap(pet_photo_name)
            if max(pixmap.width(), pixmap.height()) > 640:
                pixmap = pixmap.scaled(640, 640, Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
            if len(window.previews) >= 80:
                window.previews.pop(next(iter(window.previews)))
            window.previews[pet_photo_name] = (stamp, pixmap)
        else:
            pixmap = cached[1]

    if pixmap and not pixmap.isNull():
        rounded_pixmap = make_rounded_pixmap(pixmap, PHOTO_W, PHOTO_H, RADIUS)
    else:
        rounded_pixmap = make_placeholder_pixmap(PHOTO_W, PHOTO_H, RADIUS)

    img_label.original = rounded_pixmap
    hand(img_label)  # над фото курсор-рука
    window.petsTable.setCellWidget(row, 0, img_label)

    photo_item = QTableWidgetItem()
    photo_item.setData(Qt.ItemDataRole.UserRole, pet['id'])
    window.petsTable.setItem(row, 0, photo_item)

    # --- ОСТАЛЬНЫЕ КОЛОНКИ ---
    # Кличка
    window.petsTable.setCellWidget(row, 1, CatalogWindow.pet_summary(pet, window.ui_scale))
    if favorites is not None and window.user['role'] == 'user':
        window.petsTable.setCellWidget(row, 6, window.favorite_cell(pet, pet['id'] in favorites))
    name_item = QTableWidgetItem()
    name_item.setData(Qt.ItemDataRole.AccessibleTextRole, pet['name'] + ', ' + pet['status'])
    window.petsTable.setItem(row, 1, name_item)

    # Порода
    breed_item = QTableWidgetItem(f"{pet['kind']},\n{pet['breed']}")
    breed_item.setToolTip(pet['breed'])
    breed_item.setTextAlignment(align_center_left)
    window.petsTable.setItem(row, 2, breed_item)

    # Возраст
    age_item = QTableWidgetItem(test_data.pet_age(pet))
    age_item.setTextAlignment(align_center_left)
    window.petsTable.setItem(row, 3, age_item)

    # Обо мне (Описание)
    desc_item = QTableWidgetItem(pet['description'])
    desc_item.setToolTip(pet['description'])
    desc_item.setTextAlignment(align_center_left | Qt.TextFlag.TextWordWrap)
    window.petsTable.setItem(row, 4, desc_item)

    window.petsTable.setCellWidget(row, 5, CatalogWindow.make_shelter_cell(pet['shelter_id']))


class CatalogWindow(QMainWindow):
    def __init__(self, user, shelter_id=None, *, favorites_only=False):
        super().__init__()
        uic.loadUi('catalog.ui', self)

        # Содержимое подстраивается под высоту окна, чтобы нижние кнопки
        # не обрезались: если места мало, уменьшается только таблица
        self.centralwidget.setMinimumSize(1000, 0)
        self.contentWidget_2.setMinimumSize(0, 0)
        content = QVBoxLayout(self.contentWidget_2)
        content.setContentsMargins(9, 10, 0, 8)
        content.addWidget(self.gridLayout_3.parentWidget())
        outer = QVBoxLayout(self.centralwidget)
        outer.setContentsMargins(6, 6, 9, 6)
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
        header = CatalogHeader(Qt.Orientation.Horizontal, self.petsTable)
        header.heart = favorite_icon()
        self.petsTable.setHorizontalHeader(header)
        self.petsTable.setColumnCount(7)
        self.petsTable.setHorizontalHeaderItem(5, QTableWidgetItem('ПРИЮТ'))
        self.petsTable.horizontalHeader().moveSection(5, 4)

        self.gridLayout_3.removeWidget(self.petsTable)
        self.pages = QStackedWidget()
        self.previews = {}
        self.heart = header.heart
        self.pages.addWidget(self.petsTable)
        self.petsTable.setShowGrid(False)
        self.petsTable.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.empty = QLabel('Питомцев не найдено. Попробуйте изменить фильтры.')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pages.addWidget(self.empty)
        filters = self.gridLayout_3.itemAtPosition(1, 1).layout()
        self.gridLayout_3.removeItem(filters)
        self.gridLayout_3.removeItem(self.verticalLayout_3)
        self.gridLayout_3.addLayout(self.verticalLayout_3, 1, 0, 1, 2)
        self.gridLayout_3.addLayout(filters, 2, 0, 1, 2)
        self.gridLayout_3.addWidget(self.pages, 3, 0, 1, 2)
        self.gridLayout_3.setRowStretch(2, 0)
        self.gridLayout_3.setRowStretch(3, 1)
        self.gridLayout_3.setColumnStretch(0, 1)
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setPlaceholderText('Кличка или порода')
        self.searchEdit.setToolTip('Поиск по кличке и породе · Ctrl+F')
        self.sortOrder = QComboBox()
        self.sortOrder.setAccessibleName('Сортировка питомцев')
        self.sortOrder.addItems(['По умолчанию', 'Возраст: сначала младшие', 'Возраст: сначала старшие',
                                 'Приют: А–Я', 'Приют: Я–А'])
        self.sortOrder.setToolTip('Сортировка питомцев')
        filters.addStretch()
        filters.addWidget(self.sortOrder)
        self.sortOrder.currentIndexChanged.connect(self.load_pets)
        self.requestHint = QLabel(objectName='requestUnavailable')
        self.requestHint.setWordWrap(True)
        actions = self.gridLayout_3.itemAtPosition(4, 0).layout()
        self.gridLayout_3.removeItem(actions)
        self.gridLayout_3.addWidget(self.requestHint, 4, 0, 1, 2)
        self.gridLayout_3.addLayout(actions, 5, 0, 1, 2)
        self.petsTable.itemSelectionChanged.connect(self.update_request_actions)
        self.petsTable.setItemDelegate(CatalogRows(self.petsTable))
        self.petsTable.setAlternatingRowColors(False)
        self.petsTable.horizontalHeader().setStretchLastSection(False)
        self.petsTable.setHorizontalHeaderLabels(['Фото', 'Питомец', 'Вид и порода', 'Возраст', 'Обо мне', 'Приют', ''])
        self.petsTable.horizontalHeaderItem(5).setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        header.moveSection(6, 2)
        self.petsTable.horizontalHeaderItem(6).setToolTip('Избранное')
        self.petsTable.setColumnHidden(6, user['role'] != 'user')
        self.clearFavoritesBtn = QPushButton('Очистить избранное')
        self.clearFavoritesBtn.setObjectName('catalogTool')
        self.clearFavoritesBtn.clicked.connect(self.confirm_clear_favorites)
        self.headerActions.addWidget(self.clearFavoritesBtn)
        self.resetBtn = QPushButton('Сбросить фильтры')
        self.resetBtn.clicked.connect(self.reset_filters)
        self.favorites = getattr(self, 'btnFavorites', None) or QPushButton()
        if user.get('offline'):
            self.rentBtn.hide()
            self.adoptBtn.hide()
        self.favorites_only = favorites_only
        self.favorites.setChecked(favorites_only)
        self.resetBtn.setObjectName('catalogTool')
        self.headerActions.addWidget(self.resetBtn)
        header = self.petsTable.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.fit_columns()
        # 5. Первичная загрузка
        self.load_pets()

        # 6. Горячие клавиши
        # Enter на выбранном питомце открывает карточку (работает, пока фокус в таблице)
        add_shortcut(self.petsTable, ['Return', 'Enter'], self.open_card, Qt.ShortcutContext.WidgetShortcut)
        add_host_shortcut(self, 'F5', self.load_pets)  # обновить список
        add_host_shortcut(self, 'Ctrl+F', lambda: focus_search(self.searchEdit))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'pages'):
            self.fit_columns()

    def resize_content(self):
        from sizing import resize_pet_rows
        resize_pet_rows(self.petsTable, self.ui_scale, shelter_column=5)
        self.fit_columns()

    def fit_columns(self):
        fit_pet_columns(self)

    def confirm_clear_favorites(self):
        from dialogs import show_confirm

        def clear():
            self.user['favorites'] = []
            self.reset_filters()

        show_confirm(self, 'Очистить избранное?',
                     'Убрать всех питомцев из избранного, включая скрытых фильтрами?',
                     'Очистить', clear)

    def catalog_state(self):
        # Снимок только отображаемых данных. При изменении фото по тому же пути
        # учитываем время записи файла.
        def photo_stamp(record):
            path = record.get('photo')
            try:
                return (path, os.stat(path).st_mtime_ns) if path else None
            except OSError:
                return None
        pets = [(dict(p), photo_stamp(p)) for p in test_data.PETS]
        shelters = [(u['id'], u['name'], photo_stamp(u)) for u in test_data.USERS if u['role'] == 'shelter']
        return pets, shelters, tuple(self.user.get('favorites', ())), self.favorites.isChecked()

    def reset_filters(self):
        from PyQt6.QtCore import QSignalBlocker
        blockers = [QSignalBlocker(w) for w in (self.searchEdit, self.allRadio, self.catRadio,
                                                self.dogRadio, self.freeCheck, self.favorites)]
        self.searchEdit.clear()
        self.allRadio.setChecked(True)
        self.freeCheck.setChecked(False)
        self.shelter_filter = None
        if self._unfiltered_state != self.catalog_state():
            self.load_pets()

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
        current = self.petsTable.item(self.petsTable.currentRow(), 0)
        selected_id = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.petsTable.itemDelegate().hover = -1
        favorites = set(self.user.get('favorites', []))
        self.petsTable.setRowCount(0)
        row = 0
        search = self.searchEdit.text().strip().lower()

        for pet in self.sorted_pets():
            if pet.get('archived'): continue
            if self.favorites.isChecked() and pet['id'] not in favorites: continue
            # Фильтры
            if self.shelter_filter is not None and pet['shelter_id'] != self.shelter_filter: continue
            if search not in (pet['name'] + ' ' + pet['breed']).lower(): continue
            if self.catRadio.isChecked() and pet['kind'] != 'Кошка': continue
            if self.dogRadio.isChecked() and pet['kind'] != 'Собака': continue
            if self.freeCheck.isChecked() and pet['status'] != 'свободен': continue

            add_pet_row(self, row, pet, favorites)

            if pet['id'] == selected_id:
                self.petsTable.selectRow(row)
            row += 1

        self.resize_content()
        filtered = bool(search or self.shelter_filter is not None or not self.allRadio.isChecked()
                        or self.freeCheck.isChecked())
        self._unfiltered_state = None if filtered else self.catalog_state()
        self.resetBtn.setVisible(filtered)
        self.clearFavoritesBtn.setVisible(not self.user.get('offline') and self.favorites.isChecked() and bool(favorites))
        self.btnCatalog.setChecked(not self.favorites.isChecked())
        self.setWindowTitle('Муртека · Избранное' if self.favorites.isChecked() else 'Муртека · Главная')
        self.header.setText('Избранное' if self.favorites.isChecked() else 'Каталог питомцев · Уфа')
        self.countLabel.setText(str(row))
        self.empty.setText('В избранном пока пусто. Добавьте питомца из его карточки.' if
                           self.favorites.isChecked() and not favorites else 'Питомцев не найдено. Попробуйте изменить фильтры.')
        self.pages.setCurrentWidget(self.petsTable if row else self.empty)
        self.statusbar.clearMessage()
        shelter = test_data.find_by_id(test_data.USERS, self.shelter_filter)
        self.searchEdit.setPlaceholderText(f"Поиск · {shelter['name']}" if shelter else 'Кличка или порода')
        self.update_request_actions()

    def sorted_pets(self):
        order = self.sortOrder.currentIndex()
        if order in (1, 2):
            def age_key(pet):
                age = test_data.pet_age_value(pet)
                months = (age or 0) * (1 if pet.get('age_unit') == 'months' else 12)
                return age is None, months if order == 1 else -months

            return sorted(test_data.PETS, key=age_key)
        if order in (3, 4):
            collator = QCollator(QLocale('ru_RU'))
            collator.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            names = {u['id']: u['name'] for u in test_data.USERS if u['role'] == 'shelter'}
            shelter_ids = dict.fromkeys(pet['shelter_id'] for pet in test_data.PETS)
            def compare(left, right):
                return collator.compare(names.get(left, ''), names.get(right, ''))

            ordered = sorted(shelter_ids, key=cmp_to_key(compare), reverse=order == 4)
            positions = {identity: index for index, identity in enumerate(ordered)}
            return sorted(test_data.PETS, key=lambda pet: positions[pet['shelter_id']])
        return test_data.PETS

    def update_request_actions(self):
        selected = self.petsTable.selectionModel().selectedRows()
        item = self.petsTable.item(selected[0].row(), 0) if len(selected) == 1 else None
        pet = test_data.find_by_id(test_data.PETS, item.data(Qt.ItemDataRole.UserRole)) if item else None
        reason = test_data.request_unavailable_reason(pet) if pet else ''
        self.rentBtn.setEnabled(not reason)
        self.adoptBtn.setEnabled(not reason)
        self.requestHint.setText(reason)
        self.requestHint.setVisible(bool(reason) and self.user['role'] != 'shelter' and not self.user.get('offline'))

    def favorite_cell(self, pet, favorite):
        cell = QWidget()
        cell.setObjectName('favoriteCell')
        cell.setStyleSheet('QWidget#favoriteCell {background: transparent;}')
        box = QHBoxLayout(cell)
        box.setContentsMargins(0, 0, 0, 0)
        star = QPushButton()
        star.setObjectName('favoritePet')
        star.setFixedSize(29, 29)
        star.setCheckable(True)
        star.setChecked(favorite)
        star.setCursor(Qt.CursorShape.PointingHandCursor)
        def update_icon(checked):
            star.setIcon(self.heart)
            star.setAccessibleName('Избранное')
            star.setToolTip('Убрать из избранного' if checked else 'Добавить в избранное')
        update_icon(favorite)
        star.toggled.connect(update_icon)
        star.clicked.connect(lambda checked: self.toggle_favorite(pet['id'], checked))
        box.addWidget(star, alignment=Qt.AlignmentFlag.AlignCenter)
        return cell

    @staticmethod
    def pet_summary(pet, scale):
        cell = QWidget()
        cell.setStyleSheet('QWidget#summaryCell { background: transparent; }')
        cell.setObjectName('summaryCell')
        box = QVBoxLayout(cell)
        box.setContentsMargins(1, 0, 0, 0)
        box.setSpacing(6)
        box.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        name = QLabel(pet['name'])
        name.setWordWrap(True)
        name.setToolTip(pet['name'])
        from sizing import set_scaled_style
        set_scaled_style(name, 'font-size:16px;font-weight:800;color:#214E79;', scale)
        box.addWidget(name)
        status = pet['status']
        bg, fg = {'свободен': ('#E5EFFB', '#2E659C'), 'на опеке': ('#F8E5D5', '#844B2E'),
                  'усыновлён': ('#F9E3DF', '#98483D')}.get(status, ('#EAF0F5', '#455770'))
        badge = QLabel(test_data.pet_status_text(status))
        if status == 'временно недоступен':
            badge.setToolTip(test_data.PAUSE_HINT)
        set_scaled_style(badge, f'background:{bg};color:{fg};font-weight:bold;font-size:12px;'
                         'border-radius:10px;padding:3px 10px;', scale)
        box.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)
        return cell

    def toggle_favorite(self, identity, checked):
        favorites = set(self.user.get('favorites', []))
        if checked:
            favorites.add(identity)
        else:
            favorites.discard(identity)
        self.user['favorites'] = sorted(favorites)
        self._unfiltered_state = None
        if self.favorites.isChecked():
            self.load_pets()

    @staticmethod
    def make_shelter_cell(shelter_id):
        """Единое оформление приюта в каталоге, избранном и заявках."""
        shelter = test_data.find_by_id(test_data.USERS, shelter_id) or {}
        title = shelter.get('name', '—')
        text = title.removeprefix('Приют ').strip().removeprefix('«').removesuffix('»')
        cell = QWidget()
        cell.setToolTip(title)
        cell.setAccessibleName(title)
        cell.setStyleSheet('background:transparent; padding:0; margin:0; border:none;')
        box = QVBoxLayout(cell)
        box.setContentsMargins(0, 2, 0, 2)
        box.setSpacing(5)
        box.addStretch()
        logo = QPixmap(shelter.get('photo') or '')
        picture = QLabel()
        picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if logo.isNull():
            picture.setText(text[:1].upper())
            picture.setStyleSheet('background:#E4EEFA;color:#2E659C;border-radius:16px;font-weight:bold;')
        else:
            picture.setPixmap(logo.scaled(66, 66, Qt.AspectRatioMode.KeepAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation))
            picture.setScaledContents(True)
        cell.picture = picture
        box.addWidget(picture, alignment=Qt.AlignmentFlag.AlignHCenter)
        name = QLabel()
        name.setTextFormat(Qt.TextFormat.PlainText)
        name.setText(text)
        name.setStyleSheet('color:#315C87;font-weight:600;')
        name.setWordWrap(True)
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        from public_profile import profile_links
        profile_links(shelter, picture, name)
        box.addWidget(name)
        box.addStretch()
        return cell

    def reset_shelter_filter(self):
        """Сбрасывает фильтр по приюту и показывает всех питомцев"""
        self.shelter_filter = None
        self.load_pets()

    def selected_row(self):
        """Проверяет, выбрана ли строка"""
        row = self.petsTable.currentRow()
        if row == -1:
            show_warning(self, "Питомец не выбран", 'Выберите питомца, чтобы продолжить.')
            raise ValueError('выберите питомца')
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
            card = PetCardWindow(self.user, pet_id)
            card.favorite_changed.connect(self.load_pets)
            panel = show_form(self, card, 'КАРТОЧКА ПИТОМЦА', max_size=(680, 720), fit_content=True)
            panel.closed.connect(self.petsTable.itemDelegate().reset_selection)
            if card.is_owner():
                panel.closed.connect(self.load_pets)
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error), 6000)

    def open_new_card(self):
        show_form(self, PetCardWindow(self.user, None), 'НОВЫЙ ПИТОМЕЦ', max_size=(680, 720),
                  fit_content=True, on_closed=self.load_pets)

    def check_pet_free(self, pet_id):
        """Заявку можно подать только на свободного питомца: проверяем до открытия формы."""
        reason = test_data.request_unavailable_reason(test_data.find_by_id(test_data.PETS, pet_id))
        if reason:
            raise ValueError(reason)

    def ask_login(self):
        """Гость не может подавать заявки: подсказываем, что делать"""
        self.statusbar.showMessage('Чтобы оставить заявку, войдите или зарегистрируйтесь (кнопка «Войти»)', 6000)

    def open_rental(self):
        try:
            pet_id = self.get_selected_pet_id()
            self.check_pet_free(pet_id)
            show_form(self, RentalWindow(self.user, pet_id), 'ЗАЯВКА НА ОПЕКУ', max_size=(560, 760), fit_content=True)
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error), 6000)

    def open_adoption(self):
        try:
            pet_id = self.get_selected_pet_id()
            self.check_pet_free(pet_id)
            show_form(self, AdoptionWindow(self.user, pet_id), 'ЗАЯВКА НА УСЫНОВЛЕНИЕ', max_size=(560, 760), fit_content=True)
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error), 6000)

    def open_review(self):
        try:
            pet_id = self.get_selected_pet_id()
            pet = test_data.find_by_id(test_data.PETS, pet_id)
            if pet:
                show_reviews(self, self.user, pet['shelter_id'])
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error), 6000)

    def open_shelter(self):
        swap_window(self, ShelterWindow(self.user))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = CatalogWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())
