import sys
import os
import shutil
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem, QFileDialog, QHeaderView, QVBoxLayout
from PyQt6.QtGui import QPixmap, QPainter, QColor, QBrush
from PyQt6.QtCore import Qt
from PyQt6.QtCharts import QChart, QChartView, QPieSeries
import test_data


class ShelterWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()
        uic.loadUi('shelter3.ui', self)
        with open('style.qss', encoding='utf-8') as f:
            self.setStyleSheet(f.read())
        self.user = user

        self.setWindowTitle("Муртека: Кабинет приюта")

        # Загрузка логотипа в меню
        pixmap_logo = QPixmap('logo.png')
        if not pixmap_logo.isNull() and hasattr(self, 'icon'):
            self.icon.setPixmap(pixmap_logo.scaled(50, 50, Qt.AspectRatioMode.KeepAspectRatio,
                                                   Qt.TransformationMode.SmoothTransformation))

            # Настройка бокового меню
            # Делаем все кнопки меню "переключаемыми" (checkable)
        self.btnCatalog.setCheckable(True)
        self.btnShelters.setCheckable(True)
        self.btnMyPets.setCheckable(True)
        self.btnStats.setCheckable(True)

        self.btnStats.setChecked(True)

        self.btnCatalog.clicked.connect(lambda: self.switch_tab(self.btnCatalog))
        self.btnShelters.clicked.connect(lambda: self.switch_tab(self.btnShelters))
        self.btnMyPets.clicked.connect(lambda: self.switch_tab(self.btnCatalog))
        # Настройка кнопок редактирования профиля
        if hasattr(self, 'editProfileBtn'):
            self.editProfileBtn.clicked.connect(self.toggle_edit_mode)

        # Изначально поля профиля только для чтения
        if hasattr(self, 'nameEdit'): self.nameEdit.setReadOnly(True)
        if hasattr(self, 'phoneEdit'): self.phoneEdit.setReadOnly(True)
        if hasattr(self, 'shelterInfo'): self.shelterInfo.setReadOnly(True)

        # Подключаем кнопки действий
        if hasattr(self, 'approveBtn'):
            self.approveBtn.clicked.connect(self.approve_request)
        if hasattr(self, 'rejectBtn'):
            self.rejectBtn.clicked.connect(self.reject_request)

        # Кнопки обновления
        if hasattr(self, 'refreshBtn1'):
            self.refreshBtn1.clicked.connect(self.load_all)  # Обновляем всё
        if hasattr(self, 'refreshBtn2'):
            self.refreshBtn2.clicked.connect(self.load_all)

        self.shelterNameLabel.setText(f"{self.user['name']}")
        # Загружаем все данные при старте
        self.load_all()

    def load_all(self):
        """Обновляет все данные на вкладке"""
        self.load_shelter_profile()
        self.load_requests()
        self.load_history()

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


    # --- ФУНКЦИИ ДЛЯ ТАБЛИЦ ---

    def load_requests(self):
        """Загружает новые заявки (ожидают решения)"""
        self.requestsTable.setRowCount(0)
        self.requests_data = []  # Для хранения заявок, чтобы потом одобрить/отклонить
        row = 0
        sid = self.user['id']

        # 1. Заявки на ОПЕКУ
        for r in test_data.RENTALS:
            pet = test_data.find_by_id(test_data.PETS, r['pet_id'])
            if pet and pet['shelter_id'] == sid and r['status'] == 'ожидает':
                person = test_data.find_by_id(test_data.USERS, r['user_id'])
                self.requestsTable.insertRow(row)
                self.requestsTable.setItem(row, 0, QTableWidgetItem("Опека"))
                self.requestsTable.setItem(row, 1, QTableWidgetItem(pet['name']))
                self.requestsTable.setItem(row, 2, QTableWidgetItem(person['name']))
                self.requestsTable.setItem(row, 3, QTableWidgetItem(f"{r['date_from']} - {r['date_to']}"))
                self.requestsTable.setItem(row, 4, QTableWidgetItem(r['status']))
                self.requests_data.append(('rental', r))
                row += 1

        # 2. Заявки на УСЫНОВЛЕНИЕ
        for a in test_data.ADOPTIONS:
            pet = test_data.find_by_id(test_data.PETS, a['pet_id'])
            if pet and pet['shelter_id'] == sid and a['status'] == 'ожидает':
                person = test_data.find_by_id(test_data.USERS, a['user_id'])
                self.requestsTable.insertRow(row)
                self.requestsTable.setItem(row, 0, QTableWidgetItem("Усыновление"))
                self.requestsTable.setItem(row, 1, QTableWidgetItem(pet['name']))
                self.requestsTable.setItem(row, 2, QTableWidgetItem(person['name']))
                self.requestsTable.setItem(row, 3, QTableWidgetItem(f"Тел: {a['phone']}"))
                self.requestsTable.setItem(row, 4, QTableWidgetItem(a['status']))
                self.requests_data.append(('adoption', a))
                row += 1

        # Настройка ширины колонок
        header = self.requestsTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)  # Инфо растягивается
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.requestsTable.setColumnWidth(4, 120)

    def load_history(self):
        """Загружает рассмотренные заявки"""
        self.historyTable.setRowCount(0)
        row = 0
        sid = self.user['id']

        for r in test_data.RENTALS:
            pet = test_data.find_by_id(test_data.PETS, r['pet_id'])
            if pet and pet['shelter_id'] == sid and r['status'] != 'ожидает':
                person = test_data.find_by_id(test_data.USERS, r['user_id'])
                self.historyTable.insertRow(row)
                self.historyTable.setItem(row, 0, QTableWidgetItem("Опека"))
                self.historyTable.setItem(row, 1, QTableWidgetItem(pet['name']))
                self.historyTable.setItem(row, 2, QTableWidgetItem(person['name']))
                self.historyTable.setItem(row, 3, QTableWidgetItem(f"{r['date_from']} - {r['date_to']}"))
                self.historyTable.setItem(row, 4, QTableWidgetItem(r['status']))
                row += 1

        for a in test_data.ADOPTIONS:
            pet = test_data.find_by_id(test_data.PETS, a['pet_id'])
            if pet and pet['shelter_id'] == sid and a['status'] != 'ожидает':
                person = test_data.find_by_id(test_data.USERS, a['user_id'])
                self.historyTable.insertRow(row)
                self.historyTable.setItem(row, 0, QTableWidgetItem("Усыновление"))
                self.historyTable.setItem(row, 1, QTableWidgetItem(pet['name']))
                self.historyTable.setItem(row, 2, QTableWidgetItem(person['name']))
                self.historyTable.setItem(row, 3, QTableWidgetItem(f"Тел: {a['phone']}"))
                self.historyTable.setItem(row, 4, QTableWidgetItem(a['status']))
                row += 1

        header = self.historyTable.horizontalHeader()
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)



    # --- СТАТИСТИКА И ПРОФИЛЬ ---

    def load_shelter_profile(self):
        """Загружает имя, телефон и логотип приюта в визитку"""
        if hasattr(self, 'nameEdit'):
            self.nameEdit.setText(self.user['name'])
        if hasattr(self, 'phoneEdit'):
            self.phoneEdit.setText(self.user['phone'])

        current_dir = os.path.dirname(os.path.abspath(__file__))
        logo_file = os.path.join(current_dir, 'logo.png')

        if os.path.exists(logo_file) and hasattr(self, 'pic'):
            pixmap = QPixmap(logo_file)
            self.pic.setPixmap(
                pixmap.scaled(170, 170, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        elif hasattr(self, 'pic'):
            self.pic.setText("Логотип не найден")

    def toggle_edit_mode(self):
        """Переключает режимы: Редактирование <-> Просмотр"""
        if self.nameEdit.isReadOnly():
            # Включаем редактирование
            self.nameEdit.setReadOnly(False)
            self.phoneEdit.setReadOnly(False)
            self.shelterInfo.setReadOnly(False)
            self.editProfileBtn.setText("Сохранить")
            self.editProfileBtn.setStyleSheet(
                "background-color: #2A9D8F; color: white; border-radius: 8px; padding: 10px;")
        else:
            # Сохраняем и выключаем
            self.nameEdit.setReadOnly(True)
            self.phoneEdit.setReadOnly(True)
            self.shelterInfo.setReadOnly(True)
            self.editProfileBtn.setText("Редактировать карточку")
            self.editProfileBtn.setStyleSheet("")  # Возвращаем стандартный стиль
            if hasattr(self, 'errorLabel'):
                self.errorLabel.setText("Данные сохранены!")

    def change_logo(self):
        """Открывает окно выбора файла для загрузки нового логотипа"""
        file_name, _ = QFileDialog.getOpenFileName(self, "Выберите логотип", "", "Images (*.png *.jpg *.jpeg)")
        if file_name:
            new_logo_name = f"shelter_{self.user['id']}.png"
            shutil.copy(file_name, new_logo_name)
            self.load_shelter_profile()
            if hasattr(self, 'errorLabel'):
                self.errorLabel.setText("Логотип обновлен!")

    def approve_request(self):
        """Одобряет выбранную заявку"""
        row = self.requestsTable.currentRow()
        if row == -1:
            self.errorLabel.setText("Ошибка: выберите заявку в таблице!")
            return

        # Берем данные заявки из нашего списка requests_data
        kind, request = self.requests_data[row]

        # Находим питомца
        pet = test_data.find_by_id(test_data.PETS, request['pet_id'])

        if pet['status'] != 'свободен':
            self.errorLabel.setText(f"Ошибка: {pet['name']} уже занят!")
            return

        # Меняем статус заявки и питомца
        request['status'] = 'одобрено'
        if kind == 'rental':
            pet['status'] = 'на опеке'
        else:
            pet['status'] = 'усыновлён'

        self.errorLabel.setText(f"Заявка на {pet['name']} одобрена!")
        self.load_all()  # Обновляем таблицы и график

    def reject_request(self):
        """Отклоняет выбранную заявку"""
        row = self.requestsTable.currentRow()
        if row == -1:
            self.errorLabel.setText("Ошибка: выберите заявку в таблице!")
            return

        kind, request = self.requests_data[row]
        pet = test_data.find_by_id(test_data.PETS, request['pet_id'])

        # Меняем только статус заявки
        request['status'] = 'отклонено'

        self.errorLabel.setText(f"Заявка на {pet['name']} отклонена.")
        self.load_all()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = ShelterWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())