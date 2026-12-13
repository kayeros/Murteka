import sys
import os
import csv
from PyQt6 import uic
from PyQt6.QtWidgets import (QApplication, QMainWindow, QHeaderView, QFileDialog,
                             QVBoxLayout)
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt
from validators import check_name
import test_data
from navigation import setup_navigation
from catalog import CatalogRows, add_pet_row, fit_pet_columns
from pet_card import PetCardWindow
from overlay import show_form
from dialogs import show_confirm
from ux import add_host_shortcut, focus_search, DoubleEnter


class MyPetsWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()
        uic.loadUi('my_pets_2.ui', self)

        # Содержимое растягивается вместе с окном (как в каталоге): раньше всё стояло на
        # жёстких размерах из .ui, и на весь экран интерфейс оставался маленьким в углу
        self.centralwidget.setMinimumSize(1000, 0)
        self.contentWidget.setMinimumSize(0, 0)
        content = QVBoxLayout(self.contentWidget)
        content.setContentsMargins(9, 10, 0, 8)
        content.addWidget(self.gridLayout_3.parentWidget())
        outer = QVBoxLayout(self.centralwidget)
        outer.setContentsMargins(6, 6, 9, 6)
        outer.addWidget(self.horizontalLayout_2.parentWidget())

        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as style_file:
                self.setStyleSheet(style_file.read())

        self.user = user
        self.shelterNameLabel.setText(self.user['name'])
        if self.user['role'] == 'shelter':
            self.btnMyApplications.setVisible(False)
        else:
            self.shelterBtn.setVisible(False)  # Пользователь не заходит в кабинет приюта

        # привязка кнопок и фильтров
        self.refreshBtn.clicked.connect(self.load_pets)
        self.searchEdit.textChanged.connect(self.load_pets)
        self.freeCheck.stateChanged.connect(self.load_pets)
        self.openBtn.clicked.connect(self.open_card)
        self.addBtn.clicked.connect(self.open_new_card)
        self.addBtn.setVisible(self.user['role'] == 'shelter')
        self.petsTable.cellDoubleClicked.connect(lambda *_: self.open_card())  # двойной клик открывает карточку
        self.catRadio.toggled.connect(self.load_pets)
        self.dogRadio.toggled.connect(self.load_pets)
        self.allRadio.toggled.connect(self.load_pets)

        pixmap_logo = QPixmap('images/logo.png')
        self.icon.setPixmap(pixmap_logo)
        self.icon.setPixmap(pixmap_logo.scaled(
            50, 50,
            Qt.AspectRatioMode.KeepAspectRatio, # Сохранять пропорции
            Qt.TransformationMode.SmoothTransformation # Делать картинку гладкой
        ))
        # кнопки csv
        self.btnSaveCsv.clicked.connect(self.save_to_csv)
        self.btnLoadCsv.clicked.connect(self.load_from_csv)
        self.btnCatalog.setCheckable(True)
        self.btnShelters.setCheckable(True)
        self.btnMyPets.setCheckable(True)
        # Подсвечиваем "Главную" по умолчанию
        self.btnMyPets.setChecked(True)

        setup_navigation(self)  # переходы по боковому меню и выход

        self.setWindowTitle('Муртека · Мои питомцы')
        self.searchEdit.setPlaceholderText('Кличка или порода')
        self.searchEdit.setClearButtonEnabled(True)
        self.previews = {}
        table = self.petsTable
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(['Фото', 'Питомец', 'Вид и порода', 'Возраст', 'Обо мне', 'Приют'])
        table.horizontalHeaderItem(5).setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        table.setShowGrid(False)
        table.setAlternatingRowColors(False)
        table.setItemDelegate(CatalogRows(table))
        header = table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setStretchLastSection(False)
        header.moveSection(5, 4)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.load_pets()

        # горячие клавиши
        add_host_shortcut(self, 'F5', self.load_pets)  # обновить таблицу
        add_host_shortcut(self, 'Ctrl+F', lambda: focus_search(self.searchEdit))
        add_host_shortcut(self, 'Ctrl+S', self.save_to_csv)  # сохранить в CSV
        # Enter два раза подряд на выбранном питомце открывает карточку
        self.double_enter = DoubleEnter(
            self.petsTable, self.open_card, context=Qt.ShortcutContext.WidgetShortcut,
            on_first=lambda: self.statusbar.showMessage('Нажмите Enter ещё раз, чтобы открыть карточку', 2500))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'previews'):
            fit_pet_columns(self)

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
    def selected_row(self):
        # карточку можно открыть только если выбран питомец
        row = self.petsTable.currentRow()
        if row == -1:
            raise ValueError('выберите карточку питомца в таблице')
        if len({index.row() for index in self.petsTable.selectedIndexes()}) > 1:
            raise ValueError('выделено несколько питомцев, выберите одного')
        return row

    def open_card(self):
        try:
            row = self.selected_row()
            item = self.petsTable.item(row, 0)
            pet_id = item.data(Qt.ItemDataRole.UserRole) if item else None
            if pet_id is None:
                raise ValueError('не удалось получить ID питомца')
            show_form(self, PetCardWindow(self.user, int(pet_id)), 'КАРТОЧКА ПИТОМЦА', max_size=(680, 720),
                      fit_content=True, on_closed=self.load_pets)
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error), 6000)

    def open_new_card(self):
        show_form(self, PetCardWindow(self.user, None), 'НОВЫЙ ПИТОМЕЦ', max_size=(680, 720),
                  fit_content=True, on_closed=self.load_pets)

    def load_pets(self):
        self.petsTable.itemDelegate().hover = -1
        self.petsTable.setRowCount(0)
        row_idx = 0
        search_text = self.searchEdit.text().strip().lower()


        for animal in test_data.PETS:
            # фильтры по поиску, виду и статусу
            if search_text not in (animal['name'] + ' ' + animal['breed']).lower(): continue
            if self.catRadio.isChecked() and animal['kind'] != 'Кошка': continue
            if self.dogRadio.isChecked() and animal['kind'] != 'Собака': continue
            if self.freeCheck.isChecked() and (animal.get('archived') or animal['status'] != 'свободен'): continue

            # приют видит только своих
            if self.user['role'] == 'shelter' and animal['shelter_id'] != self.user['id']:
                continue

            add_pet_row(self, row_idx, animal)
            row_idx += 1

        self.resize_content()
        self.countLabel.setText(str(row_idx))
        self.statusbar.clearMessage()

    def resize_content(self):
        from sizing import resize_pet_rows
        resize_pet_rows(self.petsTable, self.ui_scale, shelter_column=5)
        fit_pet_columns(self)

    def save_to_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Куда сохранить?", "my_pets.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            with open(path, 'w', encoding='utf-8-sig', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=PET_COLUMNS, delimiter=';', extrasaction='ignore')
                writer.writeheader()
                for row in range(self.petsTable.rowCount()):
                    pet_id = self.petsTable.item(row, 0).data(Qt.ItemDataRole.UserRole)
                    writer.writerow(test_data.find_by_id(test_data.PETS, pet_id))
            self.statusbar.showMessage('Файл сохранён.', 6000)
        except (OSError, csv.Error, UnicodeError) as error:
            self.statusbar.showMessage(f'Ошибка: {error}', 6000)

    def load_from_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите файл", "", "CSV (*.csv)")
        if not path:
            return
        try:
            with open(path, encoding='utf-8-sig', newline='') as stream:
                rows = read_pets(stream, self.user)
        except (OSError, ValueError, csv.Error) as error:
            self.statusbar.showMessage(f'Импорт отменён: {error}', 6000)
            return

        existing = {pet['id']: pet for pet in test_data.PETS}
        changed = sum(p['id'] in existing and p != existing[p['id']] for p in rows)
        if changed:
            show_confirm(self, 'Обновить карточки?',
                         f'По ID совпало карточек с изменениями: {changed}. Их данные заменятся данными из CSV.',
                         'Импортировать', lambda: self.apply_import(rows))
        else:
            self.apply_import(rows)

    def apply_import(self, rows):
        existing = {pet['id']: pet for pet in test_data.PETS}
        for pet in rows:
            if pet['id'] in existing:
                existing[pet['id']].update(pet)
            else:
                test_data.PETS.append(pet)
        self.searchEdit.clear()
        self.allRadio.setChecked(True)
        self.freeCheck.setChecked(False)
        self.load_pets()
        self.statusbar.showMessage(f'Загружено записей: {len(rows)}', 6000)


PET_COLUMNS = ['id', 'shelter_id', 'name', 'kind', 'breed', 'age', 'age_unit', 'sex', 'description', 'status', 'photo']


def read_pets(stream, user):
    """Проверяем весь файл до обновления списка. Старые выгрузки не содержат пол и приют."""
    if user['role'] != 'shelter':
        raise ValueError('Импорт доступен только приюту')
    reader = csv.DictReader(stream, delimiter=';', strict=True)
    fields = reader.fieldnames or []
    if not {'id', 'name', 'kind', 'age'}.issubset(fields) or len(set(fields)) != len(fields):
        raise ValueError('Проверьте заголовки CSV и разделитель «;»')
    existing = {pet['id']: pet for pet in test_data.PETS}
    result = {}
    for row in reader:
        line = f'Строка {reader.line_num}: '
        if None in row or None in row.values():
            raise ValueError(line + 'неверное число столбцов')
        data = {k: v.strip() for k, v in row.items() if k in PET_COLUMNS}
        try:
            identity = int(data['id'])
            age = int(data['age'])
        except ValueError:
            raise ValueError(line + 'ID и возраст должны быть числами') from None
        if not 0 < identity < 2**63 - 1 or identity in result:
            raise ValueError(line + 'неверный или повторный ID')
        old = existing.get(identity, {})
        if (old.get('shelter_id', user['id']) != user['id'] or
                data.get('shelter_id', str(user['id'])) != str(user['id'])):
            raise ValueError(line + 'запись другого приюта')
        unit = data.get('age_unit') or old.get('age_unit', 'years')
        if unit not in ('months', 'years'):
            raise ValueError(line + 'единица возраста — months или years')
        data['age_unit'] = unit
        check_name(data['name'], line + 'Кличка')
        if not 0 < age < (12 if unit == 'months' else 30) or data['kind'] not in ('Кошка', 'Собака'):
            raise ValueError(line + 'проверьте кличку, возраст и вид питомца')
        status = old.get('status', 'свободен')
        if data.get('status', status) != status:
            raise ValueError(line + 'нельзя менять статус через CSV')
        pet = dict(breed='', description='', sex='', status=status)
        pet.update(old)
        pet.update(data, id=identity, age=age, shelter_id=user['id'])
        if pet['sex'] not in ('м', 'ж', ''):
            raise ValueError(line + 'пол указывается как м или ж')
        result[identity] = pet
    if not result:
        raise ValueError('В файле нет питомцев')
    return list(result.values())


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = MyPetsWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())
