import sys
import os
import shutil
import re
from PyQt6 import uic
from PyQt6.QtWidgets import (QApplication, QMainWindow, QTableWidgetItem, QFileDialog, QHeaderView, QLabel,
                             QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame,
                             QWidget, QStackedWidget, QSizePolicy, QMessageBox)
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath
from PyQt6.QtCore import Qt
import test_data
from navigation import setup_navigation
from validators import check_no_special, check_not_empty, check_phone
from ux import add_host_shortcut, clickable

APP_DIR = os.path.dirname(os.path.abspath(__file__))


class ShelterWindow(QMainWindow):

    def __init__(self, user):
        super().__init__()
        self.user = user

        # --- ВЫБОР ИНТЕРФЕЙСА В ЗАВИСИМОСТИ ОТ РОЛИ ---
        if self.user['role'] == 'shelter':
            uic.loadUi('shelter3.ui', self)
            self.fit_to_window()
            # та же маска, что и в окнах регистрации и заявки: лишнего не введёшь
            self.phoneEdit.setInputMask('+7(000)000-00-00')
            self.setWindowTitle("Муртека: Кабинет приюта")
            self.load_shelter_data()
        else:
            uic.loadUi('user_profile.ui', self)
            self.fit_to_window()
            self.setWindowTitle("Муртека: Мой профиль")
            self.load_user_data()

        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

        # Загрузка логотипа в меню
        pixmap_logo = QPixmap('images/logo.png')
        if not pixmap_logo.isNull() and hasattr(self, 'icon'):
            self.icon.setPixmap(pixmap_logo.scaled(50, 50, Qt.AspectRatioMode.KeepAspectRatio,
                                                   Qt.TransformationMode.SmoothTransformation))

        # Настройка бокового меню (для всех)
        self.btnCatalog.setCheckable(True)
        self.btnShelters.setCheckable(True)
        self.btnMyPets.setCheckable(True)
        self.btnStats.setCheckable(True)
        self.btnMyApplications.setCheckable(True)
        # по умолчанию подсвечиваем «Кабинет приюта» (у пользователя это «Профиль»)
        self.btnStats.setChecked(True)

        setup_navigation(self)  # переходы по боковому меню и выход

        # Вывод имени в профиле
        if hasattr(self, 'shelterNameLabel'):
            self.shelterNameLabel.setText(f"{self.user['name']}")

        # --- ЛОГИКА ДЛЯ ПРИЮТА ---
        if self.user['role'] == 'shelter':
            if hasattr(self, 'editProfileBtn'):
                self.editProfileBtn.clicked.connect(self.toggle_shelter_edit)
            if hasattr(self, 'cancelEditBtn'):
                self.cancelEditBtn.clicked.connect(self.cancel_shelter_edit)
            if hasattr(self, 'changeLogoBtn'):
                self.changeLogoBtn.clicked.connect(self.change_logo)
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
            if hasattr(self, 'deleteBtn'):
                self.deleteBtn.clicked.connect(self.withdraw_selected_request)
            if hasattr(self, 'requestsTable'):
                self.requestsTable.cellDoubleClicked.connect(lambda *_: self.open_request_card())

        # --- ФОТО И ГОРЯЧИЕ КЛАВИШИ ---
        # фото приюта / профиля: рука при наведении, клик открывает выбор фото
        if self.user['role'] == 'shelter':
            clickable(self.pic, self.change_logo, 'Нажмите, чтобы сменить фото')
        else:
            clickable(self.pic, self.change_user_photo, 'Нажмите, чтобы сменить фото')
        add_host_shortcut(self, 'F5', self.load_all)  # обновить таблицы
        add_host_shortcut(self, 'Ctrl+R', self.toggle_requests_tab)  # новые <-> рассмотренные

    def toggle_requests_tab(self):
        """Ctrl+R: переключает вкладки «Новые заявки» и «Рассмотренные»"""
        tabs = getattr(self, 'tabWidget', None)
        if tabs is None or not tabs.isVisible() or tabs.count() < 2:
            return
        tabs.setCurrentIndex(1 if tabs.currentIndex() == 0 else 0)

    def set_active_menu(self, name):
        """Подсвечивает в меню нужный пункт (кабинет и заявки - это одно окно)."""
        for n in ('btnStats', 'btnRequests', 'btnMyApplications'):
            btn = getattr(self, n, None)
            if btn is not None:
                btn.setCheckable(True)
                btn.setChecked(n == name)

    def show_requests(self):
        """«Входящие заявки» (у пользователя «Мои заявки»): открываем вкладку с заявками и подсвечиваем пункт."""
        self.set_active_menu('btnRequests' if self.user['role'] == 'shelter' else 'btnMyApplications')
        if hasattr(self, 'tabWidget'):
            self.tabWidget.setCurrentIndex(0)
        if hasattr(self, 'requestsTable'):
            self.requestsTable.setFocus()

    def load_shelter_data(self):
        """Загружает данные для кабинета приюта"""
        self.load_requests()
        self.load_history()
        self.setup_shelter_profile_view()

    def load_user_data(self):
        """Загружает данные для профиля пользователя"""
        self.load_user_requests()
        self.load_user_history()
        self.setup_user_profile_view()

    # --- ПРОФИЛЬ ОБЫЧНОГО ПОЛЬЗОВАТЕЛЯ ---
    EDIT_FIELD = ("QLineEdit, QPlainTextEdit{background:#FFFFFF;border:2px solid #C4D1E1;border-radius:8px;"
                  "color:#2E659C;font-size:14px;font-weight:600;padding:4px 8px;}"
                  "QLineEdit:focus, QPlainTextEdit:focus{border:2px solid #2E659C;}")
    CARD_STYLE = ("QFrame#contactCard{background:#F0F6FF;border:1px solid #CFE0F5;border-radius:12px;}"
                  "QFrame#contactCard QLabel{background:transparent;border:none;}")
    SAVE_BTN = "background-color:#2E659C;color:#FFFFFF;border-radius:8px;padding:6px 18px;"
    VIEW_HEIGHT = 335   # высота визитки в режиме просмотра
    MIN_HEIGHT = 290    # ниже нельзя: фото и две кнопки слева перестанут помещаться
    EDIT_HEIGHT = 480   # и с открытой формой (на весь экран её растягивать не нужно)
    EMPTY = '<span style="color:#A0AEC0;font-weight:600;">не указано</span>'

    def user_photo_path(self):
        """Своё фото пользователя: user_<id>.png (то же имя, куда его сохраняет change_user_photo)"""
        return os.path.join(APP_DIR, 'user_photos', f"user_{self.user['id']}.png")

    def current_avatar_path(self):
        """Своё фото, а если его нет - общая заглушка images/profile-placeholder.png"""
        if os.path.exists(self.user_photo_path()):
            return self.user_photo_path()
        return os.path.join(APP_DIR, 'images/profile-placeholder.png')

    @staticmethod
    def rounded_avatar(path, size=190, radius=16):
        """Квадратная аватарка по центру кадра со скруглёнными углами"""
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return pixmap
        pixmap = pixmap.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
        pixmap = pixmap.copy((pixmap.width() - size) // 2, (pixmap.height() - size) // 2, size, size)
        result = QPixmap(size, size)
        result.fill(Qt.GlobalColor.transparent)
        painter = QPainter(result)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, size, size, radius, radius)
        painter.setClipPath(clip)
        painter.drawPixmap(0, 0, pixmap)
        painter.end()
        return result

    def split_user_name(self):
        """Имя и фамилия: из отдельных полей, а если их ещё нет - из user['name']"""
        parts = self.user['name'].split(' ', 1)
        first = self.user.get('first_name', parts[0])
        last = self.user.get('last_name', parts[1] if len(parts) > 1 else '')
        return first, last

    def setup_user_profile_view(self):
        """Профиль пользователя: собирается один раз, дальше только обновляются данные."""
        if not getattr(self, '_user_view_ready', False):
            self.build_user_profile_card()
            self._user_view_ready = True
        self.refresh_user_profile()

    def fix_user_layout(self):
        """В user_profile.ui всё стоит на жёстких координатах (окно не растягивается, вкладка с таблицей
        обрезается снизу). Здесь вешаем нормальные layout'ы, чтобы всё подстраивалось под размер окна."""
        # 2) страницы вкладок: содержимое растягивается вместе со вкладкой
        for page, table in ((self.newRequests, self.requestsTable), (self.checkedRequests, self.historyTable)):
            box = QVBoxLayout(page)
            box.setContentsMargins(10, 10, 10, 10)
            box.addWidget(table.parentWidget())

        # 3) вкладка забирает всё свободное место под визиткой, а сама визитка не раздувается
        self.tabWidget.setMinimumHeight(240)
        self.tabWidget.setMaximumHeight(16777215)
        self.tabWidget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.verticalLayout_7.setStretchFactor(self.profileWidget, 0)
        self.verticalLayout_7.setStretchFactor(self.tabWidget, 1)

    # ---- сборка карточки ----
    CONTACT_ICONS = {'phone': 'images/icon-phone.png', 'email': 'images/icon-envelope.png', 'telegram': 'images/telegram_logo.png',
                     'vk': 'images/vk_icon.png', 'site': 'images/wondicon-ui-free-website_111210.png'}

    def make_contact_card(self, caption, icon=None):
        """Маленькая карточка контакта: иконка и серая подпись сверху, значение ниже"""
        card = QFrame()
        card.setObjectName('contactCard')
        card.setStyleSheet(self.CARD_STYLE)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(2)

        head = QHBoxLayout()
        head.setSpacing(6)
        icon_path = os.path.join(APP_DIR, icon) if icon else ''
        if icon_path and os.path.exists(icon_path):
            icon_label = QLabel()
            icon_label.setFixedSize(16, 16)
            icon_label.setPixmap(QPixmap(icon_path).scaled(
                16, 16, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            head.addWidget(icon_label)
        title = QLabel(caption.upper())
        title.setStyleSheet('color:#8A97A8;font-size:11px;font-weight:700;')
        head.addWidget(title)
        head.addStretch()

        value = QLabel()
        value.setTextFormat(Qt.TextFormat.RichText)
        value.setOpenExternalLinks(True)
        value.setStyleSheet('color:#2E659C;font-size:15px;font-weight:700;')
        layout.addLayout(head)
        layout.addWidget(value)
        return card, value

    @staticmethod
    def make_field(caption, editor):
        """Поле формы: подпись над полем ввода"""
        box = QWidget()
        box.setStyleSheet('QWidget{background:transparent;}')
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        label = QLabel(caption)
        label.setStyleSheet('color:#3A4A5C;font-size:12px;font-weight:700;background:transparent;')
        layout.addWidget(label)
        layout.addWidget(editor)
        return box

    def build_user_profile_card(self):
        """Перестраивает визитку (окно общее с кабинетом приюта): просмотр + форма редактирования."""
        self.fix_user_layout()
        # старые поля из .ui больше не нужны
        self.gridLayout.removeWidget(self.statsLabel)
        self.horizontalLayout_5.removeItem(self.gridLayout)
        for name in ('nameEdit', 'nickName', 'shelterInfo', 'mailLabel', 'socialLinksWidget', 'errorLabel'):
            widget = getattr(self, name, None)
            if widget is not None:
                widget.setVisible(False)
        self.statsLabel.setStyleSheet('color:#F0745D;font-size:14px;font-weight:bold;background:transparent;')

        # ---------- страница 0: просмотр ----------
        view = QWidget()
        view_layout = QVBoxLayout(view)
        view_layout.setContentsMargins(10, 6, 10, 6)
        view_layout.setSpacing(6)

        self.viewName = QLabel()
        self.viewName.setStyleSheet(
            'color:#2E659C;font-size:28px;font-weight:800;font-family:"Nunito";background:transparent;')
        self.viewNick = QLabel()
        self.viewNick.setStyleSheet('color:#F0745D;font-size:15px;font-weight:700;background:transparent;')
        self.viewAbout = QLabel()
        self.viewAbout.setWordWrap(True)
        self.viewAbout.setStyleSheet('color:#3A4A5C;font-size:14px;background:transparent;')

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        self.contactValues = {}
        for n, (key, caption) in enumerate((('phone', 'Телефон'), ('email', 'Почта'),
                                            ('telegram', 'Telegram'), ('vk', 'ВКонтакте'))):
            card, value = self.make_contact_card(caption, self.CONTACT_ICONS.get(key))
            self.contactValues[key] = value
            grid.addWidget(card, n // 2, n % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        view_layout.addWidget(self.viewName)
        view_layout.addWidget(self.viewNick)
        view_layout.addWidget(self.viewAbout)
        view_layout.addSpacing(4)
        view_layout.addLayout(grid)
        view_layout.addSpacing(2)
        view_layout.addWidget(self.statsLabel)
        view_layout.addStretch()

        # ---------- страница 1: редактирование ----------
        edit = QWidget()
        edit_layout = QGridLayout(edit)
        edit_layout.setContentsMargins(10, 6, 10, 6)
        edit_layout.setHorizontalSpacing(14)
        edit_layout.setVerticalSpacing(8)

        self.editFirst = QLineEdit()
        self.editFirst.setPlaceholderText('Иван')
        self.editLast = QLineEdit()
        self.editLast.setPlaceholderText('Петров')
        self.editNick = QLineEdit()
        self.editNick.setPlaceholderText('ivan_petrov (без @)')
        self.editPhone = QLineEdit()
        self.editPhone.setInputMask('+7(000)000-00-00')
        self.editEmail = QLineEdit()
        self.editEmail.setPlaceholderText('name@example.com')
        self.editTelegram = QLineEdit()
        self.editTelegram.setPlaceholderText('username (без @)')
        self.editVk = QLineEdit()
        self.editVk.setPlaceholderText('короткое имя или id, например ivan.petrov')
        self.editAbout = QPlainTextEdit()
        self.editAbout.setPlaceholderText('Пару слов о себе: есть ли опыт с питомцами, где живёте...')
        self.editAbout.setFixedHeight(64)
        for field in (self.editFirst, self.editLast, self.editNick, self.editPhone,
                      self.editEmail, self.editTelegram, self.editVk, self.editAbout):
            field.setStyleSheet(self.EDIT_FIELD)

        edit_layout.addWidget(self.make_field('Имя *', self.editFirst), 0, 0)
        edit_layout.addWidget(self.make_field('Фамилия', self.editLast), 0, 1)
        edit_layout.addWidget(self.make_field('Ник', self.editNick), 1, 0)
        edit_layout.addWidget(self.make_field('Телефон *', self.editPhone), 1, 1)
        edit_layout.addWidget(self.make_field('Почта', self.editEmail), 2, 0)
        edit_layout.addWidget(self.make_field('Telegram', self.editTelegram), 2, 1)
        edit_layout.addWidget(self.make_field('ВКонтакте', self.editVk), 3, 0)
        edit_layout.addWidget(self.make_field('О себе (до 200 символов)', self.editAbout), 4, 0, 1, 2)
        self.editError = QLabel()
        self.editError.setWordWrap(True)
        self.editError.setStyleSheet('color:#F0745D;font-size:13px;font-weight:700;background:transparent;')
        edit_layout.addWidget(self.editError, 5, 0, 1, 2)
        edit_layout.setColumnStretch(0, 1)
        edit_layout.setColumnStretch(1, 1)
        edit_layout.setRowStretch(6, 1)  # свободное место внизу, строки не расползаются

        # в style.qss у всех QWidget серый фон (#F7F9FC): внутри белой визитки делаем прозрачным
        transparent = 'QWidget{background:transparent;}'
        view.setStyleSheet(transparent)
        edit.setStyleSheet(transparent)
        self.profileStack = QStackedWidget()
        self.profileStack.setStyleSheet(transparent)
        self.profileStack.addWidget(view)
        self.profileStack.addWidget(edit)
        self.horizontalLayout_5.insertWidget(1, self.profileStack, 1)

        # ---------- левая колонка: аватар и кнопки ----------
        self.pic.setMargin(0)
        self.pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pic.setFixedSize(190, 190)
        # в style.qss у QLabel#pic есть margin-left: он съедал часть метки и фото обрезалось слева
        self.pic.setStyleSheet('margin:0;padding:0;border:none;background:transparent;')
        self.changeLogoBtn = QPushButton('Сменить фото')
        self.changeLogoBtn.setObjectName('changeLogoBtn')
        self.cancelEditBtn = QPushButton('Отмена')
        self.cancelEditBtn.setObjectName('backBtn')  # контурная кнопка из style.qss
        self.cancelEditBtn.setVisible(False)
        index = self.verticalLayout_10.indexOf(self.editProfileBtn)
        self.verticalLayout_10.insertWidget(index, self.changeLogoBtn)
        self.verticalLayout_10.insertWidget(index + 2, self.cancelEditBtn)
        for k in range(self.verticalLayout_10.count()):
            item = self.verticalLayout_10.itemAt(k)
            if item is not None and item.spacerItem() is not None:
                item.spacerItem().changeSize(20, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.editProfileBtn.setText('Редактировать профиль')
        self.editProfileBtn.setVisible(True)
        self.verticalLayout_10.setSpacing(4)  # меньше воздуха между фото и кнопками -> карточка ниже
        self.verticalLayout_10.addStretch(1)  # кнопки идут сразу под фото, а не разъезжаются
        self.profileWidget.setMinimumHeight(self.MIN_HEIGHT)
        self.profileWidget.setMaximumHeight(self.VIEW_HEIGHT)

        self.editProfileBtn.clicked.connect(self.toggle_user_edit)
        self.cancelEditBtn.clicked.connect(self.cancel_user_edit)
        self.changeLogoBtn.clicked.connect(self.change_user_photo)

    # ---- показ данных ----
    CONTENT_MAX_WIDTH = 1500  # на очень широких экранах контент не растягивается бесконечно

    def fit_to_window(self):
        """Окно подстраивается под любой размер экрана.

        В .ui всё стоит на жёстких размерах (окно Fixed, меню 260x770, корневой блок 1151x772),
        поэтому на весь экран интерфейс оставался маленьким в левом верхнем углу.
        Здесь корневая раскладка собирается заново: меню слева на всю высоту,
        контент справа забирает всё свободное место."""
        expanding = QSizePolicy.Policy.Expanding
        big = 16777215

        # 1) убираем «Fixed» с самого окна и жёсткие размеры
        self.setSizePolicy(expanding, expanding)
        self.setMaximumSize(big, big)
        self.centralwidget.setSizePolicy(expanding, expanding)
        self.centralwidget.setMinimumSize(1000, 600)
        self.centralwidget.setMaximumSize(big, big)

        # 2) меню: фиксированная ширина, высота - сколько есть
        self.sidebarFrame.setFixedWidth(260)
        self.sidebarFrame.setMinimumHeight(220)
        self.sidebarFrame.setMaximumHeight(big)
        self.sidebarFrame.setSizePolicy(QSizePolicy.Policy.Fixed, expanding)

        # 3) контент: занимает всё остальное
        self.contentWidget.setMinimumSize(0, 0)
        self.contentWidget.setMaximumSize(self.CONTENT_MAX_WIDTH, big)
        self.contentWidget.setSizePolicy(expanding, expanding)
        self.tabWidget.setMinimumHeight(220)
        self.tabWidget.setMaximumHeight(big)
        self.tabWidget.setSizePolicy(expanding, expanding)

        # 4) новая корневая раскладка вместо блока с геометрией из .ui
        old_root = self.horizontalLayout_2.parentWidget()
        self.horizontalLayout_2.removeWidget(self.sidebarFrame)
        self.horizontalLayout_2.removeWidget(self.contentWidget)
        old_root.hide()
        outer = QHBoxLayout(self.centralwidget)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(6)
        outer.addWidget(self.sidebarFrame)
        outer.addWidget(self.contentWidget, 1)
        outer.addStretch(0)  # если экран шире предела - свободное место справа, а не растянутые карточки

    @staticmethod
    def link_text(url, text):
        return f'<a href="{url}" style="color:#2E659C;text-decoration:none;">{text}</a>'

    def refresh_user_profile(self):
        """Обновляет данные профиля и счётчики заявок (форму редактирования не трогает)"""
        path = self.current_avatar_path()
        is_placeholder = path.endswith('profile-placeholder.png')
        self.pic.setPixmap(self.rounded_avatar(path, radius=0 if is_placeholder else 16))

        self.viewName.setText(self.user['name'])
        nick = self.user.get('nick', '')
        self.viewNick.setText(f'@{nick}' if nick else 'Ник не указан')
        about = self.user.get('about', '')
        self.viewAbout.setText(about)
        self.viewAbout.setVisible(bool(about))  # пустое «о себе» не занимает место

        tg = self.user.get('telegram', '')
        vk = self.user.get('vk', '')
        email = self.user.get('email', '')
        self.contactValues['phone'].setText(self.user['phone'])
        self.contactValues['email'].setText(self.link_text(f'mailto:{email}', email) if email else self.EMPTY)
        self.contactValues['telegram'].setText(
            self.link_text(f'https://t.me/{tg}', f'@{tg}') if tg else self.EMPTY)
        self.contactValues['vk'].setText(
            self.link_text(f'https://vk.com/{vk}', f'vk.com/{vk}') if vk else self.EMPTY)

        waiting = self.requestsTable.rowCount()
        done = self.historyTable.rowCount()
        self.statsLabel.setText(f"На рассмотрении: {waiting}   ·   Рассмотрено: {done}")
        for page, count in ((self.newRequests, waiting), (self.checkedRequests, done)):
            for label in page.findChildren(QLabel):
                if label.text().startswith('Всего заявок'):
                    label.setText(f"Всего заявок: {count}")

        # у пользователя нет столбца «Действие», «Кто подал» - это подробности, «Инфо» - статус
        for table in (self.requestsTable, self.historyTable):
            table.setHorizontalHeaderItem(2, QTableWidgetItem('Подробности'))
            table.setHorizontalHeaderItem(3, QTableWidgetItem('Статус'))
            if table.columnCount() > 4:
                table.setColumnHidden(4, True)

    # ---- редактирование ----
    def set_user_edit_mode(self, editing):
        """Переключает карточку между просмотром и формой"""
        self.profileStack.setCurrentIndex(1 if editing else 0)
        # пока открыта форма, таблицы заявок прячем: карточке нужно больше места
        self.tabWidget.setVisible(not editing)
        self.profileWidget.setMaximumHeight(self.EDIT_HEIGHT if editing else self.VIEW_HEIGHT)
        self.cancelEditBtn.setVisible(editing)
        self.changeLogoBtn.setVisible(not editing)
        self.editProfileBtn.setText('Сохранить' if editing else 'Редактировать профиль')
        self.editProfileBtn.setStyleSheet(self.SAVE_BTN if editing else '')
        self.editError.setText('')

    def start_user_edit(self):
        first, last = self.split_user_name()
        self.editFirst.setText(first)
        self.editLast.setText(last)
        self.editNick.setText(self.user.get('nick', ''))
        self.editPhone.setText(self.user['phone'])
        self.editEmail.setText(self.user.get('email', ''))
        self.editTelegram.setText(self.user.get('telegram', ''))
        self.editVk.setText(self.user.get('vk', ''))
        self.editAbout.setPlainText(self.user.get('about', ''))
        self.set_user_edit_mode(True)
        self.editFirst.setFocus()

    def cancel_user_edit(self):
        self.set_user_edit_mode(False)

    def read_user_form(self):
        """Читает и проверяет форму. При ошибке бросает ValueError с понятным текстом."""
        first = self.editFirst.text().strip()
        last = self.editLast.text().strip()
        nick = self.editNick.text().strip().lstrip('@')
        phone = self.editPhone.text().strip()
        email = self.editEmail.text().strip()
        tg = self.editTelegram.text().strip()
        vk = self.editVk.text().strip()
        about = self.editAbout.toPlainText().strip()

        check_not_empty(first, 'Имя не может быть пустым')
        check_no_special(first, 'Имя', extra='-')
        if last:
            check_no_special(last, 'Фамилия', extra='-')
        if nick and not re.fullmatch(r'[A-Za-z0-9_.]{3,20}', nick):
            raise ValueError('Ник: 3-20 символов, латинские буквы, цифры, _ и точка')
        check_not_empty(phone, 'Телефон не может быть пустым')
        check_phone(phone)
        if email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[A-Za-z]{2,}', email):
            raise ValueError('Почта: введите адрес вида name@example.com')
        for prefix in ('https://t.me/', 'http://t.me/', 't.me/', '@'):
            if tg.lower().startswith(prefix):
                tg = tg[len(prefix):]
        if tg and not re.fullmatch(r'[A-Za-z0-9_]{5,32}', tg):
            raise ValueError('Telegram: 5-32 символов, латинские буквы, цифры и _')
        for prefix in ('https://vk.com/', 'http://vk.com/', 'vk.com/'):
            if vk.lower().startswith(prefix):
                vk = vk[len(prefix):]
        if vk and not re.fullmatch(r'[A-Za-z0-9_.]{3,32}', vk):
            raise ValueError('ВКонтакте: 3-32 символа, латинские буквы, цифры, _ и точка')
        if len(about) > 200:
            raise ValueError(f'О себе: не больше 200 символов (сейчас {len(about)})')
        check_no_special(about.replace('\n', ' '), 'О себе', extra='-.,!?:;()«»"\'—')
        return first, last, nick, phone, email, tg, vk, about

    def toggle_user_edit(self):
        """«Редактировать профиль» / «Сохранить»"""
        if self.profileStack.currentIndex() == 0:
            self.start_user_edit()
            return
        # при ошибке остаёмся в форме, чтобы человек мог поправить поле
        try:
            first, last, nick, phone, email, tg, vk, about = self.read_user_form()
        except ValueError as error:
            self.editError.setText('Ошибка: ' + str(error).strip())
            return
        self.user.update({
            'first_name': first, 'last_name': last, 'name': f'{first} {last}'.strip(),
            'nick': nick, 'phone': phone, 'email': email, 'telegram': tg, 'vk': vk, 'about': about,
        })
        if hasattr(self, 'shelterNameLabel'):
            self.shelterNameLabel.setText(self.user['name'])
        self.set_user_edit_mode(False)
        self.refresh_user_profile()
        self.show_message('Данные сохранены!')

    def change_user_photo(self):
        """Выбор своего фото; сохраняется как user_<id>.png"""
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Выберите фото", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not file_name:
            return
        pixmap = QPixmap(file_name)
        if pixmap.isNull():
            self.show_message("Ошибка: не удалось открыть изображение")
            return
        os.makedirs(os.path.dirname(self.user_photo_path()), exist_ok=True)
        if not pixmap.save(self.user_photo_path(), 'PNG'):
            self.show_message("Ошибка: не удалось сохранить изображение")
            return
        self.refresh_user_profile()
        self.show_message("Фото обновлено!")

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
        """Обновляет карточку приюта (после смены фото и т.п.)"""
        self.setup_shelter_profile_view()

    # ---- КАРТОЧКА ПРИЮТА (сделана в том же стиле, что и профиль пользователя) ----
    def setup_shelter_profile_view(self):
        """Карточка приюта: собирается один раз, дальше только обновляются данные."""
        if not getattr(self, '_shelter_view_ready', False):
            self.build_shelter_profile_card()
            self._shelter_view_ready = True
        self.refresh_shelter_profile()

    def build_shelter_profile_card(self):
        self.fix_user_layout()
        # старые поля из .ui больше не нужны (кроме statsLabel - он переезжает в новую карточку)
        self.gridLayout.removeWidget(self.statsLabel)
        self.horizontalLayout_5.removeItem(self.gridLayout)
        for name in ('nameEdit', 'phoneEdit', 'shelterInfo', 'contactsLabel', 'socialLinksWidget', 'errorLabel'):
            widget = getattr(self, name, None)
            if widget is not None:
                widget.setVisible(False)
        self.statsLabel.setMaximumHeight(16777215)
        self.statsLabel.setStyleSheet('color:#F0745D;font-size:14px;font-weight:bold;background:transparent;')

        # ---------- страница 0: просмотр ----------
        view = QWidget()
        view_layout = QVBoxLayout(view)
        view_layout.setContentsMargins(10, 6, 10, 6)
        view_layout.setSpacing(6)

        self.viewName = QLabel()
        self.viewName.setWordWrap(True)
        self.viewName.setStyleSheet(
            'color:#2E659C;font-size:28px;font-weight:800;font-family:"Nunito";background:transparent;')
        self.viewRating = QLabel()
        self.viewRating.setTextFormat(Qt.TextFormat.RichText)
        self.viewRating.setStyleSheet('color:#F0745D;font-size:15px;font-weight:700;background:transparent;')
        self.viewRating.linkActivated.connect(self.open_shelter_reviews)  # клик по рейтингу -> отзывы
        self.viewAbout = QLabel()
        self.viewAbout.setWordWrap(True)
        self.viewAbout.setStyleSheet('color:#3A4A5C;font-size:14px;background:transparent;')

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        self.contactValues = {}
        for n, (key, caption) in enumerate((('phone', 'Телефон'), ('site', 'Сайт'),
                                            ('telegram', 'Telegram'), ('vk', 'ВКонтакте'))):
            card, value = self.make_contact_card(caption, self.CONTACT_ICONS.get(key))
            self.contactValues[key] = value
            grid.addWidget(card, n // 2, n % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        view_layout.addWidget(self.viewName)
        view_layout.addWidget(self.viewRating)
        view_layout.addWidget(self.viewAbout)
        view_layout.addSpacing(4)
        view_layout.addLayout(grid)
        view_layout.addSpacing(2)
        view_layout.addWidget(self.statsLabel)
        view_layout.addStretch()

        # ---------- страница 1: редактирование ----------
        edit = QWidget()
        edit_layout = QGridLayout(edit)
        edit_layout.setContentsMargins(10, 6, 10, 6)
        edit_layout.setHorizontalSpacing(14)
        edit_layout.setVerticalSpacing(8)

        self.editName = QLineEdit()
        self.editName.setPlaceholderText('Приют «Добрые руки»')
        self.editPhone = QLineEdit()
        self.editPhone.setInputMask('+7(000)000-00-00')
        self.editSite = QLineEdit()
        self.editSite.setPlaceholderText('example.ru')
        self.editTelegram = QLineEdit()
        self.editTelegram.setPlaceholderText('username (без @)')
        self.editVk = QLineEdit()
        self.editVk.setPlaceholderText('короткое имя или id, например dobrye_ruki')
        self.editAbout = QPlainTextEdit()
        self.editAbout.setPlaceholderText('Пару слов о приюте: чем занимаетесь, где находитесь...')
        self.editAbout.setFixedHeight(64)
        for field in (self.editName, self.editPhone, self.editSite, self.editTelegram, self.editVk, self.editAbout):
            field.setStyleSheet(self.EDIT_FIELD)

        edit_layout.addWidget(self.make_field('Название *', self.editName), 0, 0)
        edit_layout.addWidget(self.make_field('Телефон *', self.editPhone), 0, 1)
        edit_layout.addWidget(self.make_field('Сайт', self.editSite), 1, 0)
        edit_layout.addWidget(self.make_field('Telegram', self.editTelegram), 1, 1)
        edit_layout.addWidget(self.make_field('ВКонтакте', self.editVk), 2, 0)
        edit_layout.addWidget(self.make_field('О приюте (до 200 символов)', self.editAbout), 3, 0, 1, 2)
        self.editError = QLabel()
        self.editError.setWordWrap(True)
        self.editError.setStyleSheet('color:#F0745D;font-size:13px;font-weight:700;background:transparent;')
        edit_layout.addWidget(self.editError, 4, 0, 1, 2)
        edit_layout.setColumnStretch(0, 1)
        edit_layout.setColumnStretch(1, 1)
        edit_layout.setRowStretch(5, 1)

        transparent = 'QWidget{background:transparent;}'
        view.setStyleSheet(transparent)
        edit.setStyleSheet(transparent)
        self.profileStack = QStackedWidget()
        self.profileStack.setStyleSheet(transparent)
        self.profileStack.addWidget(view)
        self.profileStack.addWidget(edit)
        self.horizontalLayout_5.insertWidget(1, self.profileStack, 1)

        # ---------- левая колонка: логотип и кнопки ----------
        self.pic.setMargin(0)
        self.pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pic.setFixedSize(190, 190)
        self.pic.setStyleSheet('margin:0;padding:0;border:none;background:transparent;')
        self.cancelEditBtn = QPushButton('Отмена')
        self.cancelEditBtn.setObjectName('backBtn')  # контурная кнопка из style.qss
        self.cancelEditBtn.setVisible(False)
        index = self.verticalLayout_10.indexOf(self.editProfileBtn)
        self.verticalLayout_10.insertWidget(index + 1, self.cancelEditBtn)
        for k in range(self.verticalLayout_10.count()):
            item = self.verticalLayout_10.itemAt(k)
            if item is not None and item.spacerItem() is not None:
                item.spacerItem().changeSize(20, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.verticalLayout_10.setSpacing(4)
        self.verticalLayout_10.addStretch(1)  # кнопки идут сразу под фото
        self.profileWidget.setMinimumHeight(self.MIN_HEIGHT)
        self.profileWidget.setMaximumHeight(self.VIEW_HEIGHT)

    def shelter_pixmap(self):
        """Своё фото приюта (обрезается в квадрат), а если его нет - логотип целиком"""
        own = self.shelter_logo_path()
        if os.path.exists(own):
            return self.rounded_avatar(own)
        logo = QPixmap(os.path.join(APP_DIR, 'images/logo.png'))
        if logo.isNull():
            return logo
        return logo.scaled(190, 190, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

    def refresh_shelter_profile(self):
        """Обновляет данные карточки приюта и счётчики заявок (форму редактирования не трогает)"""
        pixmap = self.shelter_pixmap()
        if pixmap.isNull():
            self.pic.setText('Логотип не найден')
        else:
            self.pic.setPixmap(pixmap)

        self.viewName.setText(self.user['name'])
        ratings = [r['rating'] for r in test_data.REVIEWS if r['shelter_id'] == self.user['id']]
        from PyQt6.QtWidgets import QSizePolicy
        # плашка по ширине текста, а не на всю строку
        self.viewRating.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        if ratings:
            count = len(ratings)
            if count % 10 == 1 and count % 100 != 11:
                word = 'отзыв'
            elif count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
                word = 'отзыва'
            else:
                word = 'отзывов'
            # вся строка - ссылка: по клику открывается окно с отзывами
            self.viewRating.setText(
                f'<a href="reviews" style="color:#2E659C;text-decoration:none;">'
                f'<span style="color:#F2A93B;">★</span> <b>{sum(ratings) / count:.1f}</b>'
                f'&nbsp;&nbsp;&nbsp;{count} {word}&nbsp;&nbsp;›</a>')
            self.viewRating.setStyleSheet(
                'QLabel { background-color:#F7F9FC; border:1px solid #E2E8F0; border-radius:12px;'
                ' padding:6px 14px; font-size:15px; font-weight:700; }')
            self.viewRating.setCursor(Qt.CursorShape.PointingHandCursor)
            self.viewRating.setToolTip('Нажмите, чтобы посмотреть отзывы')
        else:
            self.viewRating.setText('Пока нет отзывов')
            self.viewRating.setStyleSheet('color:#8A97A8;')
            self.viewRating.unsetCursor()
            self.viewRating.setToolTip('')
        about = self.user.get('about', '')
        self.viewAbout.setText(about)
        self.viewAbout.setVisible(bool(about))

        site = self.user.get('site', '')
        tg = self.user.get('telegram', '')
        vk = self.user.get('vk', '')
        self.contactValues['phone'].setText(self.user['phone'])
        self.contactValues['site'].setText(self.link_text(f'https://{site}', site) if site else self.EMPTY)
        self.contactValues['telegram'].setText(
            self.link_text(f'https://t.me/{tg}', f'@{tg}') if tg else self.EMPTY)
        self.contactValues['vk'].setText(
            self.link_text(f'https://vk.com/{vk}', f'vk.com/{vk}') if vk else self.EMPTY)

        waiting = self.requestsTable.rowCount()
        done = self.historyTable.rowCount()
        self.statsLabel.setText(f"Новых заявок: {waiting}   ·   Рассмотрено: {done}")
        for page, count in ((self.newRequests, waiting), (self.checkedRequests, done)):
            for label in page.findChildren(QLabel):
                if label.text().startswith('Всего заявок'):
                    label.setText(f"Всего заявок: {count}")

    def open_shelter_reviews(self, *_):
        """Отзывы о своём приюте панелью поверх окна (только чтение)"""
        try:
            from review import show_reviews
            show_reviews(self, self.user, self.user['id'])
        except Exception as e:
            self.show_message(f"Ошибка открытия: {e}")

    def set_shelter_edit_mode(self, editing):
        self.profileStack.setCurrentIndex(1 if editing else 0)
        self.tabWidget.setVisible(not editing)  # пока открыта форма, таблицы прячем
        self.profileWidget.setMaximumHeight(self.EDIT_HEIGHT if editing else self.VIEW_HEIGHT)
        self.cancelEditBtn.setVisible(editing)
        self.changeLogoBtn.setVisible(not editing)
        self.editProfileBtn.setText('Сохранить' if editing else 'Редактировать карточку')
        self.editProfileBtn.setStyleSheet(self.SAVE_BTN if editing else '')
        self.editError.setText('')

    def cancel_shelter_edit(self):
        self.set_shelter_edit_mode(False)

    def read_shelter_form(self):
        """Читает и проверяет форму приюта. При ошибке бросает ValueError с понятным текстом."""
        name = self.editName.text().strip()
        phone = self.editPhone.text().strip()
        site = self.editSite.text().strip()
        tg = self.editTelegram.text().strip()
        vk = self.editVk.text().strip()
        about = self.editAbout.toPlainText().strip()

        check_not_empty(name, 'Название не может быть пустым')
        check_no_special(name, 'Название', extra='-«»')
        check_not_empty(phone, 'Телефон не может быть пустым')
        check_phone(phone)
        for prefix in ('https://', 'http://'):
            if site.lower().startswith(prefix):
                site = site[len(prefix):]
        site = site.rstrip('/')
        if site and not re.fullmatch(r'[\w.-]+\.\w{2,}(/\S*)?', site):
            raise ValueError('Сайт: введите адрес вида example.ru')
        for prefix in ('https://t.me/', 'http://t.me/', 't.me/', '@'):
            if tg.lower().startswith(prefix):
                tg = tg[len(prefix):]
        if tg and not re.fullmatch(r'[A-Za-z0-9_]{5,32}', tg):
            raise ValueError('Telegram: 5-32 символов, латинские буквы, цифры и _')
        for prefix in ('https://vk.com/', 'http://vk.com/', 'vk.com/'):
            if vk.lower().startswith(prefix):
                vk = vk[len(prefix):]
        if vk and not re.fullmatch(r'[A-Za-z0-9_.]{3,32}', vk):
            raise ValueError('ВКонтакте: 3-32 символа, латинские буквы, цифры, _ и точка')
        if len(about) > 200:
            raise ValueError(f'О приюте: не больше 200 символов (сейчас {len(about)})')
        check_no_special(about.replace('\n', ' '), 'О приюте', extra='-.,!?:;()«»"\'—')
        return name, phone, site, tg, vk, about

    def toggle_shelter_edit(self):
        """«Редактировать карточку» / «Сохранить»"""
        if self.profileStack.currentIndex() == 0:
            self.editName.setText(self.user['name'])
            self.editPhone.setText(self.user['phone'])
            self.editSite.setText(self.user.get('site', ''))
            self.editTelegram.setText(self.user.get('telegram', ''))
            self.editVk.setText(self.user.get('vk', ''))
            self.editAbout.setPlainText(self.user.get('about', ''))
            self.set_shelter_edit_mode(True)
            self.editName.setFocus()
            return
        # при ошибке остаёмся в форме, чтобы поправить поле
        try:
            name, phone, site, tg, vk, about = self.read_shelter_form()
        except ValueError as error:
            self.editError.setText('Ошибка: ' + str(error).strip())
            return
        self.user.update({'name': name, 'phone': phone, 'site': site, 'telegram': tg, 'vk': vk, 'about': about})
        self.shelterNameLabel.setText(name)
        self.set_shelter_edit_mode(False)
        self.refresh_shelter_profile()
        self.show_message('Данные сохранены!')

    def shelter_logo_path(self):
        """Путь к фото этого приюта (то же имя читает окно «О приютах»)"""
        return os.path.join(APP_DIR, 'shelter_photos', f"shelter_{self.user['id']}.png")

    def show_message(self, text):
        """Показывает сообщение внизу окна (errorLabel в .ui слишком мал и закрыт таблицей)"""
        if hasattr(self, 'errorLabel') and self.errorLabel.isVisibleTo(self):
            self.errorLabel.setText(text)
        self.statusBar().showMessage(text, 6000)

    def change_logo(self):
        """Выбор нового фото приюта; сохраняется как shelter_<id>.png"""
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Выберите фото приюта", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not file_name:
            return
        pixmap = QPixmap(file_name)
        if pixmap.isNull():
            self.show_message("Ошибка: не удалось открыть изображение")
            return
        # сохраняем именно как PNG (а не копируем байты jpg под именем .png)
        os.makedirs(os.path.dirname(self.shelter_logo_path()), exist_ok=True)
        if not pixmap.save(self.shelter_logo_path(), 'PNG'):
            self.show_message("Ошибка: не удалось сохранить изображение")
            return
        self.load_shelter_profile()
        self.show_message("Фото приюта обновлено!")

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
                self.show_message(window.fail_text or 'Не удалось открыть заявку')
                return
            # после одобрения/отклонения/отзыва обновляем таблицы
            window.request_changed.connect(self.load_all)
            from overlay import show_form
            caption = 'ЗАЯВКА НА ОПЕКУ' if req_type == 'rental' else 'ЗАЯВКА НА УСЫНОВЛЕНИЕ'
            show_form(self, window, caption, max_size=(600, 720), fit_content=True)
        except Exception as e:
            self.show_message(f"Ошибка открытия: {e}")

    def withdraw_selected_request(self):
        """«Отозвать заявку» (профиль пользователя): отзывает выбранную в таблице заявку"""
        row = self.requestsTable.currentRow()
        if row == -1:
            self.show_message("Выберите заявку в таблице!")
            return
        item = self.requestsTable.item(row, 2)
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not data:
            return
        req_type, req_id = data
        source = test_data.RENTALS if req_type == 'rental' else test_data.ADOPTIONS
        request = test_data.find_by_id(source, req_id)
        if not request or request['user_id'] != self.user['id']:
            self.show_message("Заявка не найдена!")
            return
        if request['status'] != 'ожидает':
            self.show_message("Заявка уже обработана, отозвать её нельзя.")
            self.load_all()
            return

        def withdraw():
            # вопрос показывается панелью поверх окна, поэтому продолжение - в этой функции
            if request['status'] != 'ожидает':
                self.load_all()
                return
            request['status'] = 'отозвана'
            self.load_all()
            self.show_message("Вы отозвали заявку.")

        from dialogs import show_confirm
        show_confirm(self, "Отзыв заявки", "Отозвать выбранную заявку?", "Отозвать", on_ok=withdraw)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    # Для теста: можно поменять на test_data.USERS[2] (пользователь) или [0] (приют)
    ex = ShelterWindow(test_data.USERS[0])
    ex.show()
    sys.exit(app.exec())