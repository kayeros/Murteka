import sys
import os
import shutil
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem, QFileDialog, QHeaderView
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt
import test_data
from validators import check_no_special, check_not_empty, check_phone


class ShelterWindow(QMainWindow):

    def __init__(self, user):
        super().__init__()
        self.user = user

        # --- ВЫБОР ИНТЕРФЕЙСА В ЗАВИСИМОСТИ ОТ РОЛИ ---
        if self.user['role'] == 'shelter':
            uic.loadUi('shelter3.ui', self)
            self.setWindowTitle("Муртека: Кабинет приюта")
            self.load_shelter_data()
        else:
            uic.loadUi('user_profile.ui', self)
            self.setWindowTitle("Муртека: Мой профиль")
            self.load_user_data()

        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

        # Загрузка логотипа в меню
        pixmap_logo = QPixmap('logo.png')
        if not pixmap_logo.isNull() and hasattr(self, 'icon'):
            self.icon.setPixmap(pixmap_logo.scaled(50, 50, Qt.AspectRatioMode.KeepAspectRatio,
                                                   Qt.TransformationMode.SmoothTransformation))

        # Настройка бокового меню (для всех)
        self.btnCatalog.setCheckable(True)
        self.btnShelters.setCheckable(True)
        self.btnMyPets.setCheckable(True)
        self.btnStats.setCheckable(True)
        self.btnStats.setChecked(True)

        self.btnCatalog.clicked.connect(lambda: self.switch_tab(self.btnCatalog))
        self.btnShelters.clicked.connect(lambda: self.switch_tab(self.btnShelters))
        self.btnMyPets.clicked.connect(lambda: self.switch_tab(self.btnMyPets))

        # Вывод имени в профиле
        if hasattr(self, 'shelterNameLabel'):
            self.shelterNameLabel.setText(f"{self.user['name']}")

        # --- ЛОГИКА ДЛЯ ПРИЮТА ---
        if self.user['role'] == 'shelter':
            if hasattr(self, 'editProfileBtn'):
                self.editProfileBtn.clicked.connect(self.toggle_edit_mode)
            if hasattr(self, 'nameEdit'): self.nameEdit.setReadOnly(True)
            if hasattr(self, 'phoneEdit'): self.phoneEdit.setReadOnly(True)
            if hasattr(self, 'shelterInfo'): self.shelterInfo.setReadOnly(True)

            if hasattr(self, 'approveBtn'):
                self.approveBtn.clicked.connect(self.approve_request)
            if hasattr(self, 'rejectBtn'):
                self.rejectBtn.clicked.connect(self.reject_request)

            if hasattr(self, 'openRequestBtn'):
                self.openRequestBtn.clicked.connect(self.open_request_card)
            if hasattr(self, 'requestsTable'):
                self.requestsTable.cellDoubleClicked.connect(lambda *_: self.open_request_card())

            if hasattr(self, 'refreshBtn1'):
                self.refreshBtn1.clicked.connect(self.load_all)
            if hasattr(self, 'refreshBtn2'):
                self.refreshBtn2.clicked.connect(self.load_all)

        # --- ЛОГИКА ДЛЯ ПОЛЬЗОВАТЕЛЯ ---
        else:
            if hasattr(self, 'refreshBtn2'):
                self.refreshBtn2.clicked.connect(self.load_user_data)

            # Подключаем кнопку "Открыть заявку" для пользователя
            if hasattr(self, 'openRequestBtn'):
                self.openRequestBtn.clicked.connect(self.open_request_card)

    def load_shelter_data(self):
        """Загружает данные для кабинета приюта"""
        self.load_shelter_profile()
        self.load_requests()
        self.load_history()

    def load_user_data(self):
        """Загружает данные для профиля пользователя"""
        if hasattr(self, 'nameEdit'):
            self.nameEdit.setText(self.user['name'])
        if hasattr(self, 'phoneEdit'):
            self.phoneEdit.setText(self.user['phone'])

        self.load_user_requests()
        self.load_user_history()

    def load_user_requests(self):
        """Загружает заявки текущего пользователя (для обычного юзера)"""
        if not hasattr(self, 'requestsTable'):
            return
        self.requestsTable.setRowCount(0)
        row = 0
        uid = self.user['id']

        for r in test_data.RENTALS:
            if r['user_id'] == uid and r['status'] == 'ожидает':
                pet = test_data.find_by_id(test_data.PETS, r['pet_id'])
                if pet:
                    self.requestsTable.insertRow(row)
                    self.requestsTable.setItem(row, 0, QTableWidgetItem("Опека"))
                    self.requestsTable.setItem(row, 1, QTableWidgetItem(pet['name']))

                    # Сохраняем тип и ID заявки в скрытую роль
                    info_item = QTableWidgetItem(f"{r['date_from']} - {r['date_to']}")
                    info_item.setData(Qt.ItemDataRole.UserRole, ('rental', r['id']))
                    self.requestsTable.setItem(row, 2, info_item)

                    self.requestsTable.setItem(row, 3, QTableWidgetItem(r['status']))
                    row += 1

        for a in test_data.ADOPTIONS:
            if a['user_id'] == uid and a['status'] == 'ожидает':
                pet = test_data.find_by_id(test_data.PETS, a['pet_id'])
                if pet:
                    self.requestsTable.insertRow(row)
                    self.requestsTable.setItem(row, 0, QTableWidgetItem("Усыновление"))
                    self.requestsTable.setItem(row, 1, QTableWidgetItem(pet['name']))

                    info_item = QTableWidgetItem(f"Тел: {a['phone']}")
                    info_item.setData(Qt.ItemDataRole.UserRole, ('adoption', a['id']))
                    self.requestsTable.setItem(row, 2, info_item)

                    self.requestsTable.setItem(row, 3, QTableWidgetItem(a['status']))
                    row += 1

        # Растягиваем колонку "Инфо"
        header = self.requestsTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

    def load_user_history(self):
        """Загружает рассмотренные заявки пользователя"""
        if not hasattr(self, 'historyTable'):
            return
        self.historyTable.setRowCount(0)
        row = 0
        uid = self.user['id']

        for r in test_data.RENTALS:
            if r['user_id'] == uid and r['status'] != 'ожидает':
                pet = test_data.find_by_id(test_data.PETS, r['pet_id'])
                if pet:
                    self.historyTable.insertRow(row)
                    self.historyTable.setItem(row, 0, QTableWidgetItem("Опека"))
                    self.historyTable.setItem(row, 1, QTableWidgetItem(pet['name']))
                    self.historyTable.setItem(row, 2, QTableWidgetItem(f"{r['date_from']} - {r['date_to']}"))
                    self.historyTable.setItem(row, 3, QTableWidgetItem(r['status']))
                    row += 1

        for a in test_data.ADOPTIONS:
            if a['user_id'] == uid and a['status'] != 'ожидает':
                pet = test_data.find_by_id(test_data.PETS, a['pet_id'])
                if pet:
                    self.historyTable.insertRow(row)
                    self.historyTable.setItem(row, 0, QTableWidgetItem("Усыновление"))
                    self.historyTable.setItem(row, 1, QTableWidgetItem(pet['name']))
                    self.historyTable.setItem(row, 2, QTableWidgetItem(f"Тел: {a['phone']}"))
                    self.historyTable.setItem(row, 3, QTableWidgetItem(a['status']))
                    row += 1

        # Растягиваем колонку "Инфо"
        header = self.historyTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

    # --- СТАТИСТИКА И ПРОФИЛЬ ---
    def load_shelter_profile(self):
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
        if self.nameEdit.isReadOnly():
            self.nameEdit.setReadOnly(False)
            self.phoneEdit.setReadOnly(False)
            self.shelterInfo.setReadOnly(False)
            self.editProfileBtn.setText("Сохранить")
            self.editProfileBtn.setStyleSheet(
                "background-color: #2A9D8F; color: white; border-radius: 8px; padding: 10px;")
        else:
            # перед сохранением проверяем поля; при ошибке остаёмся в режиме редактирования
            try:
                name = self.nameEdit.text().strip()
                phone = self.phoneEdit.text().strip()
                info = self.shelterInfo.text().strip()

                check_not_empty(name, 'Название не может быть пустым')
                check_not_empty(phone, 'Телефон не может быть пустым')
                check_no_special(name, 'Название', extra='-«»')
                check_phone(phone)
                # в описании можно обычную пунктуацию
                check_no_special(info, 'Информация о приюте', extra='-.,!?:;()«»"\'—')
            except ValueError as error:
                self.show_message('Ошибка: ' + str(error))
                return

            self.user['name'] = name
            self.user['phone'] = phone
            self.shelterNameLabel.setText(name)

            self.nameEdit.setReadOnly(True)
            self.phoneEdit.setReadOnly(True)
            self.shelterInfo.setReadOnly(True)
            self.editProfileBtn.setText("Редактировать карточку")
            self.editProfileBtn.setStyleSheet("")
            self.show_message("Данные сохранены!")

    def show_message(self, text):
        """Показывает сообщение внизу окна (errorLabel в .ui слишком мал и закрыт таблицей)"""
        if hasattr(self, 'errorLabel'):
            self.errorLabel.setText(text)
        self.statusBar().showMessage(text, 6000)

    def change_logo(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Выберите логотип", "", "Images (*.png *.jpg *.jpeg)")
        if file_name:
            new_logo_name = f"shelter_{self.user['id']}.png"
            shutil.copy(file_name, new_logo_name)
            self.load_shelter_profile()
            self.show_message("Логотип обновлен!")

    def load_all(self):
        """Обновляет все данные в зависимости от роли"""
        if self.user['role'] == 'shelter':
            self.load_shelter_data()
        else:
            self.load_user_data()

    # --- ЗАЯВКИ ДЛЯ ПРИЮТА ---
    def load_requests(self):
        if not hasattr(self, 'requestsTable'):
            return
        self.requestsTable.setRowCount(0)
        self.requests_data = []
        row = 0
        sid = self.user['id']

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

        header = self.requestsTable.horizontalHeader()
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

    def load_history(self):
        if not hasattr(self, 'historyTable'):
            return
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

    def approve_request(self):
        row = self.requestsTable.currentRow()
        if row == -1:
            self.show_message("Ошибка: выберите заявку в таблице!")
            return
        kind, request = self.requests_data[row]
        pet = test_data.find_by_id(test_data.PETS, request['pet_id'])
        if pet['status'] != 'свободен':
            self.show_message(f"Ошибка: {pet['name']} уже занят!")
            return
        request['status'] = 'одобрено'
        pet['status'] = 'на опеке' if kind == 'rental' else 'усыновлён'
        self.show_message(f"Заявка на {pet['name']} одобрена!")
        self.load_all() if self.user['role'] == 'shelter' else self.load_user_data()

    def reject_request(self):
        row = self.requestsTable.currentRow()
        if row == -1:
            self.show_message("Ошибка: выберите заявку в таблице!")
            return
        kind, request = self.requests_data[row]
        pet = test_data.find_by_id(test_data.PETS, request['pet_id'])
        request['status'] = 'отклонено'
        self.show_message(f"Заявка на {pet['name']} отклонена.")
        self.load_all() if self.user['role'] == 'shelter' else self.load_user_data()

    # --- ОТКРЫТИЕ КАРТОЧКИ ЗАЯВКИ (для приюта и пользователя) ---
    def open_request_card(self):
        """Открывает карточку заявки, выбранной в таблице"""
        row = self.requestsTable.currentRow()
        if row == -1:
            self.show_message("Выберите заявку в таблице!")
            return

        if self.user['role'] == 'shelter':
            # у приюта тип и заявка лежат в self.requests_data
            req_type, request = self.requests_data[row]
            req_id = request['id']
        else:
            # у пользователя тип и ID спрятаны в ячейке "Инфо"
            item = self.requestsTable.item(row, 2)
            data = item.data(Qt.ItemDataRole.UserRole) if item else None
            if not data:
                return
            req_type, req_id = data

        try:
            from requests_form import RequestFormWindow
            window = RequestFormWindow(self.user, req_type, req_id)
            if not window.is_valid:
                return
            # после одобрения/отклонения/отзыва обновляем таблицы
            window.request_changed.connect(self.load_all)
            self.request_window = window
            window.show()
        except Exception as e:
            self.show_message(f"Ошибка открытия: {e}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    # Для теста: можно поменять на test_data.USERS[2] (пользователь) или [0] (приют)
    ex = ShelterWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())