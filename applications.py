"""Заявки пользователя и входящие заявки приюта."""
from datetime import date
from pathlib import Path

from PyQt6 import uic
from PyQt6.QtCore import Qt, QEvent
from PyQt6.QtGui import QPixmap, QColor
from PyQt6.QtWidgets import (QMainWindow, QTabBar, QTableWidget, QTableWidgetItem,
    QLineEdit, QComboBox, QHBoxLayout, QPushButton, QLabel, QHeaderView, QInputDialog)

import decisions
import test_data as data
from dialogs import show_confirm
from navigation import setup_navigation, update_request_count
from ux import add_host_shortcut


def records(user):
    pets = {p['id']: p for p in data.PETS}
    for kind, table in [('rental', data.RENTALS), ('adoption', data.ADOPTIONS)]:
        for req in table:
            pet = pets.get(req['pet_id'])
            if pet and ((user['role'] == 'shelter' and pet['shelter_id'] == user['id']) or
                        (user['role'] == 'user' and req['user_id'] == user['id'])):
                yield kind, req, pet


def category(req):
    return {'ожидает': 0, 'одобрено': 1, 'одобрена': 1, 'отклонено': 2}.get(req['status'], 3)


def submitted(req):
    raw = req.get('submitted_on') or req.get('consent', {}).get('timestamp', '')[:10]
    try:
        return date.fromisoformat(raw).strftime('%d.%m.%Y')
    except (ValueError, TypeError):
        return '—'


class ApplicationsWindow(QMainWindow):
    titles = ('На рассмотрении', 'Одобренные', 'Отклонённые', 'Все')

    def __init__(self, user, initial=0):
        super().__init__()
        uic.loadUi('applications.ui', self)
        self.user = user
        self.shelter = user['role'] == 'shelter'
        self.setObjectName('applications')
        self.setStyleSheet(Path('style.qss').read_text(encoding='utf8'))
        self.header.setText('Входящие заявки' if self.shelter else 'Мои заявки')
        self.setWindowTitle('Муртека · ' + self.header.text())
        self.icon.setPixmap(QPixmap('images/logo.png').scaledToHeight(50, Qt.TransformationMode.SmoothTransformation))
        self.shelterNameLabel.setText(user['name'])
        setup_navigation(self)
        active = self.btnRequests if self.shelter else self.btnMyApplications
        active.setCheckable(True)
        active.setChecked(True)
        layout = self.verticalLayout_7
        layout.setSpacing(10)
        filters = QHBoxLayout()
        self.searchEdit = QLineEdit()
        self.searchEdit.setPlaceholderText('Поиск по кличке питомца')
        self.searchEdit.setObjectName('searchEdit')
        self.searchEdit.setClearButtonEnabled(True)
        self.kind = QComboBox()
        self.kind.addItems(['Все типы заявок', 'Опека', 'Усыновление'])
        self.kind.setMinimumWidth(178)
        filters.addWidget(self.searchEdit, 1)
        filters.addWidget(self.kind)
        layout.addLayout(filters)
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        for title in self.titles:
            self.tabs.addTab(title)
        self.tabs.setCurrentIndex(initial)
        layout.addWidget(self.tabs)
        self.table = QTableWidget()
        table = self.table
        columns = ['Фото', 'Питомец', 'Тип', 'Дата подачи', 'Заявитель' if self.shelter else 'Приют', 'Обо мне', 'Статус']
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(columns)
        if not self.shelter:
            table.horizontalHeaderItem(4).setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        table.setSelectionBehavior(table.SelectionBehavior.SelectRows)
        table.setSelectionMode(table.SelectionMode.SingleSelection)
        table.setEditTriggers(table.EditTrigger.NoEditTriggers)
        table.setShowGrid(False)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(118)
        header = table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for col in (0, 1, 2, 3, 4, 6):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
        header.setMinimumSectionSize(40)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.viewport().installEventFilter(self)
        self.resize_content()
        layout.addWidget(table, 1)
        self.empty = QLabel()
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet('background:white;color:#48698A;border-radius:12px;font-size:15px;')
        layout.addWidget(self.empty, 1)
        actions = QHBoxLayout()
        layout.addLayout(actions)

        def button(title, slot):
            btn = QPushButton(title)
            btn.clicked.connect(slot)
            actions.addWidget(btn)
            return btn

        self.refreshBtn = button('Обновить', self.load_all)
        self.refreshBtn.setObjectName('refreshBtn')
        actions.addStretch()
        self.chatBtn = button('Написать', self.open_chat)
        self.openBtn = button('Открыть заявку', self.open_request_card)
        self.approveBtn = button('Одобрить', self.approve_request)
        self.rejectBtn = button('Отклонить', self.reject_request)
        self.withdrawBtn = button('Отозвать', self.withdraw_selected_request)
        self.returnBtn = button('Возврат', self.return_pet)
        self.extendBtn = button('Продлить', self.extend_rental)
        for btn in (self.rejectBtn, self.withdrawBtn):
            btn.setObjectName('rejectBtn')
        table.cellDoubleClicked.connect(lambda *_: self.open_request_card())
        table.itemSelectionChanged.connect(self.update_actions)
        self.searchEdit.textChanged.connect(self.load_all)
        self.kind.currentIndexChanged.connect(self.load_all)
        self.tabs.currentChanged.connect(self.load_all)
        add_host_shortcut(self, 'Ctrl+F', self.searchEdit.setFocus)
        add_host_shortcut(self, 'F5', self.load_all)
        add_host_shortcut(self, 'Ctrl+R', lambda: self.tabs.setCurrentIndex((self.tabs.currentIndex()+1)%4))
        self.load_all()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize and obj is self.table.viewport():
            self.fit_columns()
        return super().eventFilter(obj, event)

    def fit_columns(self):
        # Учитываем реальную ширину после появления вертикальной прокрутки.
        scale = self.ui_scale
        available = self.table.viewport().width() / scale
        if available < 1:
            return
        narrow = available < 810
        if narrow != getattr(self, '_narrow', False):
            self._narrow = narrow
            self.table.setStyleSheet(
                'QTableWidget::item {padding:5px 3px;}'
                'QHeaderView::section {padding:9px 3px;}' if narrow else '')
        compact = (112, 101, 96, 94, 90, 83, 104)
        normal = (124, 119, 109, 110, 132, 112, 144)
        wide = (130, 162, 133, 135, 184, 290, 159)
        small, large = (compact, normal) if available < sum(normal) else (normal, wide)
        ratio = max(0, min(1, (available - sum(small)) / (sum(large) - sum(small))))
        factor = min(scale, self.table.viewport().width() / sum(compact))
        for column, (low, high) in enumerate(zip(small, large)):
            if column != 5:  # «Обо мне» занимает весь остаток.
                self.table.setColumnWidth(column, round((low + ratio * (high - low)) * factor))

    def resize_content(self):
        from sizing import resize_pet_rows
        scale = self.ui_scale
        resize_pet_rows(self.table, scale, shelter_column=4)
        self.kind.setMinimumWidth(round(178 * scale))
        self.fit_columns()

    def selected(self):
        row = self.table.currentRow()
        if row >= 0 and self.table.selectedIndexes():
            return self.rows[row]
        return None

    def open_chat(self):
        from messages import open_chat
        if self.selected():
            _, request, pet = self.selected()
            open_chat(self, request['user_id'] if self.shelter else pet['shelter_id'])

    def update_actions(self):
        selected = self.selected()
        pending = selected and selected[1]['status'] == 'ожидает'
        active = selected and selected[0] == 'rental' and category(selected[1]) == 1
        self.chatBtn.setEnabled(bool(selected))
        self.openBtn.setEnabled(bool(selected))
        self.approveBtn.setVisible(bool(self.shelter and pending))
        self.rejectBtn.setVisible(bool(self.shelter and pending))
        self.withdrawBtn.setVisible(bool(not self.shelter and pending))
        self.extendBtn.setVisible(bool(self.shelter and active))
        self.returnBtn.setVisible(bool(self.shelter and active))

    def load_all(self):
        update_request_count(self)
        query = self.searchEdit.text().strip().casefold()
        kind = ('', 'rental', 'adoption')[self.kind.currentIndex()]
        matches = [(k, r, p) for k, r, p in records(self.user)
                   if (not kind or k == kind) and query in p['name'].casefold()]
        for i, title in enumerate(self.titles):
            total = sum(i == 3 or category(r) == i for _, r, _ in matches)
            self.tabs.setTabText(i, f'{title} · {total}')
        tab = self.tabs.currentIndex()
        self.table.setRowCount(0)
        self.rows = [entry for entry in matches if tab == 3 or category(entry[1]) == tab]
        self.table.setRowCount(len(self.rows))
        self.table.setVisible(bool(self.rows))
        self.empty.setVisible(not self.rows)
        self.empty.setText('По этим условиям заявок нет' if query or kind else 'Здесь пока нет заявок')
        people = {u['id']: u['name'] for u in data.USERS}
        from catalog import CatalogWindow, make_rounded_pixmap, make_placeholder_pixmap
        for row, (k, r, pet) in enumerate(self.rows):
            person = people.get(r['user_id'] if self.shelter else pet['shelter_id'], '—')
            status = decisions.rental_status(r) if k == 'rental' else r['status']
            label = ('Новая' if self.shelter else 'На рассмотрении') if status == 'ожидает' else status.capitalize()
            values = ['', pet['name'], 'Опека' if k == 'rental' else 'Усыновление', submitted(r), person, pet.get('description') or '—', label]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if col == 1 or (col == 4 and not self.shelter and value != '-'):
                    item.setText('')
                    item.setData(Qt.ItemDataRole.AccessibleTextRole, value)
                self.table.setItem(row, col, item)
            photo = QPixmap(pet.get('photo') or '')
            thumb = make_placeholder_pixmap(130, 130) if photo.isNull() else make_rounded_pixmap(photo, 130, 130, 12)
            picture = QLabel()
            picture.original = thumb
            picture.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            picture.setContentsMargins(1, 0, 0, 0)
            picture.setStyleSheet('background:transparent;')
            picture.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.table.setCellWidget(row, 0, picture)
            if not self.shelter:
                cell = CatalogWindow.make_shelter_cell(pet['shelter_id'])
                cell.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                self.table.setCellWidget(row, 4, cell)
            summary = CatalogWindow.pet_summary(pet, self.ui_scale)
            summary.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.table.setCellWidget(row, 1, summary)
            self.table.item(row, 6).setForeground(QColor(('#2E659C','#286959','#AC4637','#526681')[category(r)]))
        self.resize_content()
        self.update_actions()

    def show_message(self, text):
        self.statusBar().showMessage(text, 6000)

    def open_request_card(self):
        if self.selected():
            kind, request, _ = self.selected()
            self.show_request(kind, request['id'])

    def withdraw_selected_request(self):
        selected = self.selected()
        if not selected or self.shelter:
            return
        _, req, pet = selected

        def withdraw():
            if req['status'] == 'ожидает' and req['user_id'] == self.user['id']:
                decisions.set_status(req, 'отозвана')
                self.load_all()
                self.show_message('Заявка отозвана')

        show_confirm(self, 'Отозвать заявку?', f"Питомец — {pet['name']}", 'Отозвать', withdraw)


    def extend_rental(self):
        selected = self.selected()
        rental = selected[1] if selected and selected[0] == 'rental' else None
        if not rental or rental['status'] not in ('одобрено', 'одобрена'):
            self.show_message('Выберите действующую опеку')
            return
        days, ok = QInputDialog.getInt(self, 'Продлить опеку', 'Добавить дней к сроку (при просрочке — с сегодняшнего дня)', 7, 1, 30)
        if ok:
            try:
                decisions.extend(self.user, rental, days)
            except ValueError as error:
                self.show_message(str(error))
                return
            self.load_all()
            self.show_message('Опека продлена до ' + rental['date_to'])

    def return_pet(self):
        selected = self.selected()
        rental = selected[1] if selected and selected[0] == 'rental' else None
        if not rental or rental['status'] not in ('одобрено', 'одобрена'):
            self.show_message('Выберите одобренную заявку на опеку')
            return
        pet = data.find_by_id(data.PETS, rental['pet_id'])

        def finish():
            try:
                decisions.confirm_return(self.user, pet)
            except ValueError as error:
                self.show_message(str(error))
                return
            self.load_all()
            self.show_message('Возврат подтверждён')

        show_confirm(self, 'Завершить опеку?', f"{pet['name']} снова в приюте и доступен для заявок?",
                     'Подтвердить', finish)

    def approve_request(self):
        if not self.selected() or not self.shelter:
            return
        kind, request, pet = self.selected()
        try:
            pet = decisions.approve(self.user, kind, request)
        except ValueError as error:
            self.show_message(str(error))
            return
        self.show_message(f"Заявка на {pet['name']} одобрена!")
        self.load_all()

    def reject_request(self):
        if not self.selected() or not self.shelter:
            return
        kind, request, pet = self.selected()
        reason, ok = QInputDialog.getMultiLineText(self, 'Отказ', 'Причина для заявителя')
        if not ok:
            return
        try:
            decisions.reject(self.user, request, reason)
        except ValueError as error:
            self.show_message(str(error))
            return
        self.show_message(f"Заявка на {pet['name']} отклонена.")
        self.load_all()

    def show_request(self, req_type, req_id):
        try:
            from requests_form import RequestFormWindow
            window = RequestFormWindow(self.user, req_type, req_id)
            if not window.is_valid:
                self.show_message(window.fail_text or 'Не удалось открыть заявку')
                return
            # после одобрения/отклонения/отзыва обновляем таблицы
            window.request_changed.connect(self.load_all)
            from overlay import show_form
            caption = 'ЗАЯВКА НА ОПЕКУ' if req_type == 'rental' else 'ЗАЯВКА НА УСЫНОВЛЕНИЕ'
            show_form(self, window, caption, max_size=(600, 720), fit_content=True)
        except Exception as e:
            self.show_message(f"Ошибка открытия: {e}")

