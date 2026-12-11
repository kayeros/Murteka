import sys
import os
import csv
from PyQt6 import uic
from PyQt6.QtWidgets import (QApplication, QMainWindow, QTableWidgetItem, QHeaderView, QLabel, QFileDialog,
                             QVBoxLayout)
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont
from PyQt6.QtCore import Qt
import test_data
from navigation import setup_navigation
from validators import check_no_special
from pet_card import PetCardWindow
from overlay import show_form
from ux import add_host_shortcut, focus_search, hand, DoubleEnter


class MyPetsWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()
        uic.loadUi('my_pets_2.ui', self)

        # Содержимое растягивается вместе с окном (как в каталоге): раньше всё стояло на
        # жёстких размерах из .ui, и на весь экран интерфейс оставался маленьким в углу
        self.centralwidget.setMinimumSize(1000, 0)
        self.contentWidget.setMinimumSize(890, 0)
        content = QVBoxLayout(self.contentWidget)
        content.setContentsMargins(0, 10, 0, 8)
        content.addWidget(self.gridLayout_3.parentWidget())
        outer = QVBoxLayout(self.centralwidget)
        outer.setContentsMargins(2, 6, 9, 2)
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

        self.load_pets()

        # горячие клавиши
        add_host_shortcut(self, 'F5', self.load_pets)  # обновить таблицу
        add_host_shortcut(self, 'Ctrl+F', lambda: focus_search(self.searchEdit))
        add_host_shortcut(self, 'Ctrl+S', self.save_to_csv)  # сохранить в CSV
        # Enter два раза подряд на выбранном питомце открывает карточку
        self.double_enter = DoubleEnter(
            self.petsTable, self.open_card, context=Qt.ShortcutContext.WidgetShortcut,
            on_first=lambda: self.statusbar.showMessage('Нажмите Enter ещё раз, чтобы открыть карточку', 2500))

    def make_rounded_pixmap(self, pixmap, w, h, radius=12):
        # обрезаем картинку под размер и скругляем углы
        scaled = pixmap.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        x = (scaled.width() - w) // 2
        y = (scaled.height() - h) // 2
        cropped = scaled.copy(x, y, w, h)

        result = QPixmap(w, h)
        result.fill(Qt.GlobalColor.transparent)
        painter = QPainter(result)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        path = QPainterPath()
        path.addRoundedRect(0, 0, w, h, radius, radius)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, cropped)
        painter.end()
        return result

    def make_placeholder_pixmap(self, w, h, radius=12):
        # серая заглушка если фото нет
        result = QPixmap(w, h)
        result.fill(Qt.GlobalColor.transparent)
        painter = QPainter(result)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        path = QPainterPath()
        path.addRoundedRect(0, 0, w, h, radius, radius)
        painter.fillPath(path, QColor("#E0E0E0"))

        painter.setPen(QColor("#888888"))
        painter.setFont(QFont("Nunito", 10))
        painter.drawText(result.rect(), Qt.AlignmentFlag.AlignCenter, "Нет\nфото")
        painter.end()
        return result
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
            show_form(self, PetCardWindow(self.user, int(pet_id)), 'КАРТОЧКА ПИТОМЦА', max_size=(600, 720),
                      fit_content=True, on_closed=self.load_pets)
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))

    def open_new_card(self):
        show_form(self, PetCardWindow(self.user, None), 'НОВЫЙ ПИТОМЕЦ', max_size=(600, 720),
                  fit_content=True, on_closed=self.load_pets)

    def load_pets(self):
        # поиск без специальных символов (допустим дефис)
        try:
            check_no_special(self.searchEdit.text(), 'Поиск', extra='-')
        except ValueError as error:
            self.statusbar.showMessage('Ошибка: ' + str(error))
            return

        self.petsTable.setRowCount(0)
        row_idx = 0
        search_text = self.searchEdit.text().strip().lower()

        pw, ph = 120, 150
        rh = 160

        for animal in test_data.PETS:
            # фильтры по поиску, виду и статусу
            if search_text not in animal['name'].lower(): continue
            if self.catRadio.isChecked() and animal['kind'] != 'Кошка': continue
            if self.dogRadio.isChecked() and animal['kind'] != 'Собака': continue
            if self.freeCheck.isChecked() and animal['status'] != 'свободен': continue

            # приют видит только своих
            if self.user['role'] == 'shelter' and animal['shelter_id'] != self.user['id']:
                continue

            self.petsTable.insertRow(row_idx)

            label = QLabel()
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("background: transparent;")
            hand(label)  # над фото курсор-рука

            img_name = animal.get('photo', f"{animal['name'].lower()}.png")
            if os.path.exists(img_name):
                pm = QPixmap(img_name)
                if not pm.isNull():
                    label.setPixmap(self.make_rounded_pixmap(pm, pw, ph))
                else:
                    label.setPixmap(self.make_placeholder_pixmap(pw, ph))
            else:
                label.setPixmap(self.make_placeholder_pixmap(pw, ph))

            self.petsTable.setCellWidget(row_idx, 0, label)

            # скрытый id в ячейке (чтобы потом брать при клике)
            id_cell = QTableWidgetItem()
            id_cell.setData(Qt.ItemDataRole.UserRole, animal['id'])
            self.petsTable.setItem(row_idx, 0, id_cell)

            al = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop

            n_item = QTableWidgetItem(animal['name'])
            n_item.setTextAlignment(al)
            self.petsTable.setItem(row_idx, 1, n_item)

            b_item = QTableWidgetItem(f"{animal['kind']}, {animal['breed']}")
            b_item.setTextAlignment(al)
            self.petsTable.setItem(row_idx, 2, b_item)

            a_item = QTableWidgetItem(f"{animal['age']} г.")
            a_item.setTextAlignment(al)
            self.petsTable.setItem(row_idx, 3, a_item)

            d_item = QTableWidgetItem(animal['description'])
            d_item.setTextAlignment(al | Qt.TextFlag.TextWordWrap)
            self.petsTable.setItem(row_idx, 4, d_item)

            s_item = QTableWidgetItem(animal['status'])
            s_item.setTextAlignment(al)
            self.petsTable.setItem(row_idx, 5, s_item)

            self.petsTable.setRowHeight(row_idx, rh)
            row_idx += 1

        h_header = self.petsTable.horizontalHeader()
        h_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.petsTable.setColumnWidth(0, pw + 30)
        h_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        h_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        h_header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        h_header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        h_header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        self.statusbar.showMessage(f'Записей: {self.petsTable.rowCount()}')

    def save_to_csv(self):
        # диалог сохранения файла
        path, _ = QFileDialog.getSaveFileName(self, "Куда сохранить?", "my_pets.csv", "CSV (*.csv)")
        if not path:
            return

        try:
            cols = ['id', 'name', 'kind', 'breed', 'age', 'description', 'status', 'photo']
            with open(path, 'w', encoding='utf-8-sig', newline='') as f_out:
                # DictWriter автоматически пишет заголовки из ключей
                dw = csv.DictWriter(f_out, fieldnames=cols, delimiter=';', quoting=csv.QUOTE_ALL)
                dw.writeheader()

                for i in range(self.petsTable.rowCount()):
                    p_id = self.petsTable.item(i, 0).data(Qt.ItemDataRole.UserRole)
                    p_name = self.petsTable.item(i, 1).text()

                    pet = test_data.find_by_id(test_data.PETS, p_id)

                    # разбиваем "вид, порода" на две части
                    kb = self.petsTable.item(i, 2).text().split(', ')
                    k = kb[0] if len(kb) > 0 else ""
                    b = kb[1] if len(kb) > 1 else ""

                    dw.writerow({
                        'id': p_id,
                        'name': p_name,
                        'kind': k,
                        'breed': b,
                        'age': self.petsTable.item(i, 3).text().replace(' г.', ''),
                        'description': self.petsTable.item(i, 4).text(),
                        'status': self.petsTable.item(i, 5).text(),
                        'photo': pet.get('photo', '') if pet else ''
                    })
            self.statusbar.showMessage('Файл сохранен.')
        except Exception as err:
            self.statusbar.showMessage(f'Ошибка: {err}')

    def load_from_csv(self):
        # диалог выбора файла
        path, _ = QFileDialog.getOpenFileName(self, "Выберите файл", "", "CSV (*.csv)")
        if not path:
            return

        try:
            self.petsTable.setRowCount(0)
            r = 0
            with open(path, 'r', encoding='utf-8-sig', newline='') as f_in:
                # DictReader читает строки как словари (ключи = заголовки)
                dr = csv.DictReader(f_in, delimiter=';')
                for row_data in dr:
                    self.petsTable.insertRow(r)

                    lbl = QLabel()
                    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    lbl.setStyleSheet("background: transparent;")
                    hand(lbl)

                    # фото ищем по имени из csv
                    p_photo = row_data.get('photo', '')
                    if p_photo and os.path.exists(p_photo):
                        px = QPixmap(p_photo)
                        if not px.isNull():
                            lbl.setPixmap(self.make_rounded_pixmap(px, 120, 150))
                        else:
                            lbl.setPixmap(self.make_placeholder_pixmap(120, 150))
                    else:
                        lbl.setPixmap(self.make_placeholder_pixmap(120, 150))

                    self.petsTable.setCellWidget(r, 0, lbl)

                    # скрытый id
                    id_item = QTableWidgetItem()
                    id_item.setData(Qt.ItemDataRole.UserRole, int(row_data['id']))
                    self.petsTable.setItem(r, 0, id_item)

                    al = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop

                    self.petsTable.setItem(r, 1, QTableWidgetItem(row_data['name']))
                    self.petsTable.item(r, 1).setTextAlignment(al)

                    self.petsTable.setItem(r, 2, QTableWidgetItem(f"{row_data['kind']}, {row_data['breed']}"))
                    self.petsTable.item(r, 2).setTextAlignment(al)

                    self.petsTable.setItem(r, 3, QTableWidgetItem(f"{row_data['age']} г."))
                    self.petsTable.item(r, 3).setTextAlignment(al)

                    d_item = QTableWidgetItem(row_data['description'])
                    d_item.setTextAlignment(al | Qt.TextFlag.TextWordWrap)
                    self.petsTable.setItem(r, 4, d_item)

                    # статус (если ключа нет — ставим "свободен")
                    self.petsTable.setItem(r, 5, QTableWidgetItem(row_data.get('status', 'свободен')))
                    self.petsTable.item(r, 5).setTextAlignment(al)

                    self.petsTable.setRowHeight(r, 160)
                    r += 1
            self.statusbar.showMessage(f'Загружено: {r} записей.')
        except Exception as err:
            self.statusbar.showMessage(f'Ошибка: {err}')


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = MyPetsWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())