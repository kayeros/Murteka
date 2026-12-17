import online
import sys
import os
import shutil
import re
from PyQt6 import uic
from PyQt6.QtWidgets import (QApplication, QMainWindow, QFileDialog, QLabel,
                             QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame,
                             QWidget, QStackedWidget, QSizePolicy, QMessageBox)
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont
from PyQt6.QtCore import Qt
import test_data
from navigation import setup_navigation
from validators import check_name, check_no_special, check_not_empty, check_account_phone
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
            self.setWindowTitle("Муртека · Кабинет приюта")
            self.load_shelter_data()
        else:
            uic.loadUi('user_profile.ui', self)
            self.fit_to_window()
            self.setWindowTitle("Муртека · Профиль")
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

        # --- ФОТО И ГОРЯЧИЕ КЛАВИШИ ---
        # фото приюта / профиля: рука при наведении, клик открывает выбор фото
        if self.user['role'] == 'shelter':
            clickable(self.pic, self.change_logo, 'Нажмите, чтобы сменить фото')
        else:
            clickable(self.pic, self.change_user_photo, 'Нажмите, чтобы сменить фото')
        add_host_shortcut(self, 'F5', self.load_all)  # обновить таблицы
        self.build_summary()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'profileStack') and self.profileStack.currentIndex() == 0:
            self.fit_profile()

    def fit_profile(self):
        scale = getattr(self, 'ui_scale', 1)
        narrow = self.width() / scale < 1160
        extra = 0
        if self.user['role'] == 'shelter':
            # Адрес занимает отдельную строку под двумя рядами контактов.
            extra = 64 + (42 if narrow else 0)
        self.profileWidget.setMaximumHeight(round((self.VIEW_HEIGHT + extra) * scale))

    def refresh_summary(self):
        from applications import records, category
        items = list(records(self.user))
        counts = [sum(category(r) == index for _, r, _ in items) for index in (0, 1)]
        keys = set(self.user.get('favorites', []))
        pets = sum(not p.get('archived') and (p['id'] in keys if self.user['role'] == 'user'
                   else p['shelter_id'] == self.user['id']) for p in test_data.PETS)
        for i, count in enumerate([*counts, len(items), pets]):
            button = self.summary.layout().itemAt(i).widget()
            button.number.setText(str(count))
            button.setAccessibleName(f'{button.caption.text()} — {count}')

    @staticmethod
    def summary_button(title):
        button = QPushButton()
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(button)
        layout.setContentsMargins(2, 6, 2, 6)
        layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        layout.setSpacing(0)
        button.number = QLabel()
        button.number.setObjectName('metricNumber')
        button.caption = QLabel(title)
        button.caption.setObjectName('metricCaption')
        for label in (button.number, button.caption):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)
        return button

    def build_summary(self):
        from applications import ApplicationsWindow
        from navigation import swap_window
        self.summary = QWidget()
        box = QHBoxLayout(self.summary)
        box.setContentsMargins(0, 10, 0, 0)
        box.setSpacing(12)
        for index, title in ((0, 'На рассмотрении'), (1, 'Одобренные'), (3, 'Все заявки')):
            btn = self.summary_button(title)
            btn.clicked.connect(lambda _, tab=index: swap_window(self, ApplicationsWindow(self.user, tab)))
            box.addWidget(btn)
        is_user = self.user['role'] == 'user'
        btn = self.summary_button('В избранном' if is_user else 'Питомцы')
        btn.clicked.connect(self.btnFavorites.click if is_user else self.btnMyPets.click)
        box.addWidget(btn)
        self.refresh_summary()
        self.summary.setObjectName('profileSummary')
        self.verticalLayout_7.addWidget(self.summary)
        self.verticalLayout_7.addStretch()

    def load_shelter_data(self):
        """Загружает данные для кабинета приюта"""
        self.setup_shelter_profile_view()

    def load_user_data(self):
        """Загружает данные для профиля пользователя"""
        self.setup_user_profile_view()

    # --- ПРОФИЛЬ ОБЫЧНОГО ПОЛЬЗОВАТЕЛЯ ---
    EDIT_FIELD = ("QLineEdit, QPlainTextEdit{background:#FFFFFF;border:2px solid #C4D1E1;border-radius:8px;"
                  "color:#2E659C;font-size:14px;font-weight:600;padding:4px 8px;}"
                  "QLineEdit:focus, QPlainTextEdit:focus{border:2px solid #2E659C;}")
    CARD_STYLE = ("QFrame#contactCard{background:#F3F7FC;border:1px solid #E3ECF6;border-radius:12px;}"
                  "QFrame#contactCard QLabel{background:transparent;border:none;}")
    SAVE_BTN = "background-color:#2E659C;color:#FFFFFF;border-radius:8px;padding:6px 18px;"
    VIEW_HEIGHT = 266   # высота визитки в режиме просмотра
    MIN_HEIGHT = 248    # ниже нельзя: фото и две кнопки слева перестанут помещаться
    EDIT_HEIGHT = 480   # и с открытой формой (на весь экран её растягивать не нужно)
    EMPTY = '<span style="color:#A0AEC0;font-weight:600;">не указано</span>'

    def user_photo_path(self):
        """Своё фото пользователя: user_<id>.png (то же имя, куда его сохраняет change_user_photo)"""
        if online.session:
            return online.session.photo('USERS', self.user['id'])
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

    # ---- сборка карточки ----
    CONTACT_ICONS = {'phone': 'images/icon-phone.png', 'email': 'images/icon-envelope.png', 'telegram': 'images/telegram_logo.png',
                     'vk': 'images/vk_icon.png', 'site': 'images/wondicon-ui-free-website_111210.png'}

    def make_contact_card(self, caption, icon=None):
        """Маленькая карточка контакта: иконка и серая подпись сверху, значение ниже"""
        card = QFrame()
        card.setObjectName('contactCard')
        card.setStyleSheet(self.CARD_STYLE)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 7, 12, 7)
        layout.setSpacing(2)

        head = QHBoxLayout()
        head.setSpacing(6)
        icon_path = os.path.join(APP_DIR, icon) if icon else ''
        if icon_path and os.path.exists(icon_path):
            icon_label = QLabel()
            icon_label.setFixedSize(16, 16)
            image = QPixmap(icon_path)
            if not image.isNull():
                painter = QPainter(image)
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                painter.fillRect(image.rect(), QColor('#386DA2'))
                painter.end()
                icon_label.setPixmap(image.scaledToWidth(16, Qt.TransformationMode.SmoothTransformation))
            head.addWidget(icon_label)
        title = QLabel(caption)
        title.setStyleSheet('color:#526E90;font-size:13px;font-weight:600;')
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
        view_layout.setContentsMargins(6, 10, 12, 6)
        view_layout.setSpacing(6)

        self.viewName = QLabel()
        self.viewName.setStyleSheet(
            'color:#2E659C;font-size:24px;font-weight:800;font-family:"Nunito";background:transparent;')
        self.viewNick = QLabel()
        self.viewNick.setStyleSheet('color:#315C87;font-size:13px;font-weight:700;background:#EAF2FC;border-radius:10px;padding:3px 9px;')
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

        identity = QHBoxLayout()
        identity.setSpacing(12)
        identity.addWidget(self.viewName)
        identity.addWidget(self.viewNick)
        identity.addStretch()
        view_layout.addLayout(identity)
        view_layout.addWidget(self.viewAbout)
        view_layout.addSpacing(4)
        view_layout.addLayout(grid)
        self.statsLabel.hide()
        view_layout.insertStretch(0)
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
        from PyQt6.QtWidgets import QCheckBox
        self.publicAbout = QCheckBox('Показывать «О себе»')
        self.publicTelegram = QCheckBox('Показывать Telegram')
        for col, field in enumerate((self.publicAbout, self.publicTelegram)):
            field.setToolTip('Видно другим пользователям после входа в Муртеку')
            edit_layout.addWidget(field, 5, col)
        self.editError = QLabel()
        self.editError.setWordWrap(True)
        self.editError.setStyleSheet('color:#F0745D;font-size:13px;font-weight:700;background:transparent;')
        edit_layout.addWidget(self.editError, 6, 0, 1, 2)
        edit_layout.setColumnStretch(0, 1)
        edit_layout.setColumnStretch(1, 1)
        edit_layout.setRowStretch(7, 1)  # свободное место внизу, строки не расползаются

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
        self.pic.setFixedSize(144, 144)
        self.verticalLayout_10.setAlignment(self.pic, Qt.AlignmentFlag.AlignHCenter)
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
        self.setup_profile_controls()
        self.verticalLayout_10.setSpacing(6)  # меньше воздуха между фото и кнопками -> карточка ниже
        self.verticalLayout_10.addStretch(1)  # кнопки идут сразу под фото, а не разъезжаются
        self.profileWidget.setMinimumHeight(self.MIN_HEIGHT)
        self.profileWidget.setMaximumHeight(self.VIEW_HEIGHT)

        self.editProfileBtn.clicked.connect(self.toggle_user_edit)
        self.cancelEditBtn.clicked.connect(self.cancel_user_edit)
        self.changeLogoBtn.clicked.connect(self.change_user_photo)

    # ---- показ данных ----
    CONTENT_MAX_WIDTH = 1500  # на очень широких экранах контент не растягивается бесконечно

    def setup_profile_controls(self):
        self.editProfileBtn.setFixedWidth(194)
        self.changeLogoBtn.setFixedWidth(194)
        self.changeLogoBtn.setFixedHeight(32)
        self.editProfileBtn.setFixedHeight(34)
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
        self.profileWidget.setMinimumWidth(0)
        self.contentWidget.setMaximumSize(self.CONTENT_MAX_WIDTH, big)
        self.contentWidget.setSizePolicy(expanding, expanding)
        # 4) новая корневая раскладка вместо блока с геометрией из .ui
        old_root = self.horizontalLayout_2.parentWidget()
        self.horizontalLayout_2.removeWidget(self.sidebarFrame)
        self.horizontalLayout_2.removeWidget(self.contentWidget)
        old_root.hide()
        self.setObjectName('userProfile')
        self.header.setText('Кабинет приюта' if self.user['role'] == 'shelter' else 'Мой профиль')
        self.profileWidget.setStyleSheet('QWidget#profileWidget {background:white; border:1px solid #DCE5EF; border-radius:16px;}')

        outer = QHBoxLayout(self.centralwidget)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(6)
        outer.addWidget(self.sidebarFrame)
        outer.addWidget(self.contentWidget, 1)
        outer.addStretch(0)  # если экран шире предела - свободное место справа, а не растянутые карточки

    @staticmethod
    def link_text(url, text):
        return f'<a href="{url}" style="color:#2E659C;text-decoration:none;">{text}</a>'

    def display_phone(self):
        phone = self.user['phone']
        digits = re.sub(r'\D', '', phone)
        if len(digits) == 11 and digits[0] in '78':
            return f'+7 ({digits[1:4]}) {digits[4:7]}-{digits[7:9]}-{digits[9:]}'
        return phone

    def refresh_user_profile(self):
        """Обновляет данные профиля и счётчики заявок (форму редактирования не трогает)"""
        path = self.current_avatar_path()
        is_placeholder = path.endswith('profile-placeholder.png')
        if is_placeholder:
            avatar = QPixmap(288, 288)
            avatar.fill(Qt.GlobalColor.transparent)
            painter = QPainter(avatar)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor('#E6F0FC'))
            painter.drawEllipse(10, 10, 268, 268)
            painter.setPen(QColor('#285F96'))
            font = QFont('Nunito')
            font.setPixelSize(100)
            font.setWeight(QFont.Weight.ExtraBold)
            painter.setFont(font)
            initials = ''.join(word[0] for word in self.user['name'].split()[:2]).upper()
            painter.drawText(avatar.rect(), Qt.AlignmentFlag.AlignCenter, initials)
            painter.end()
            self.pic.setScaledContents(True)
            self.pic.setPixmap(avatar)
        else:
            self.pic.setPixmap(self.rounded_avatar(path, size=144, radius=20))

        self.viewName.setText(self.user['name'])
        nick = self.user.get('nick', '')
        self.viewNick.setText(f'@{nick}' if nick else 'Ник не указан')
        about = self.user.get('about', '')
        self.viewAbout.setText(about)
        self.viewAbout.setVisible(bool(about))  # пустое «о себе» не занимает место

        tg = self.user.get('telegram', '')
        vk = self.user.get('vk', '')
        email = self.user.get('email', '')
        self.contactValues['phone'].setText(self.display_phone())
        self.contactValues['email'].setText(self.link_text(f'mailto:{email}', email) if email else self.EMPTY)
        self.contactValues['telegram'].setText(
            self.link_text(f'https://t.me/{tg}', f'@{tg}') if tg else self.EMPTY)
        self.contactValues['vk'].setText(
            self.link_text(f'https://vk.com/{vk}', f'vk.com/{vk}') if vk else self.EMPTY)

    # ---- редактирование ----
    def set_user_edit_mode(self, editing):
        """Переключает карточку между просмотром и формой"""
        self.profileStack.setCurrentIndex(1 if editing else 0)
        # пока открыта форма, таблицы заявок прячем: карточке нужно больше места
        self.summary.setVisible(not editing)
        if editing:
            self.profileWidget.setMaximumHeight(round(self.EDIT_HEIGHT * self.ui_scale))
        else:
            self.fit_profile()
        self.cancelEditBtn.setVisible(editing)
        self.changeLogoBtn.setVisible(not editing)
        self.editProfileBtn.setText('Сохранить' if editing else 'Редактировать профиль')
        self.editProfileBtn.setStyleSheet(self.SAVE_BTN if editing else '')
        self.editError.setText('')

    def start_user_edit(self):
        first, last = self.split_user_name()
        self.editFirst.setText(first)
        self.editLast.setText(last)
        self.publicTelegram.setChecked(self.user.get('public_telegram') is True)
        self.publicAbout.setChecked(self.user.get('public_about') is True)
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
        check_account_phone(phone, test_data.USERS, self.user['id'])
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
            'public_about': self.publicAbout.isChecked(),
            'public_telegram': self.publicTelegram.isChecked(),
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
        if online.session:
            pixmap = pixmap.scaled(800,800,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        if not pixmap.save(self.user_photo_path(), 'PNG'):
            self.show_message("Ошибка: не удалось сохранить изображение")
            return
        online.store_photo(self.user, self.user_photo_path())
        self.refresh_user_profile()
        self.show_message("Фото обновлено!")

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
        view_layout.setContentsMargins(6, 10, 12, 6)
        view_layout.setSpacing(6)

        self.viewName = QLabel()
        self.viewName.setWordWrap(True)
        self.viewName.setStyleSheet(
            'color:#2E659C;font-size:24px;font-weight:800;font-family:"Nunito";background:transparent;')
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

        identity = QHBoxLayout()
        identity.addWidget(self.viewName, 1)
        identity.addWidget(self.viewRating)
        view_layout.addLayout(identity)
        view_layout.addWidget(self.viewAbout)
        view_layout.addSpacing(4)
        view_layout.addLayout(grid)
        address_card, self.viewAddress = self.make_contact_card('Адрес приюта')
        self.viewAddress.setTextFormat(Qt.TextFormat.PlainText)
        self.viewAddress.setWordWrap(True)
        self.viewAddress.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        view_layout.addWidget(address_card)
        self.statsLabel.hide()
        view_layout.insertStretch(0)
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
        self.editAddress = QLineEdit()
        self.editAddress.setMaxLength(200)
        self.editAddress.setPlaceholderText('Например: Уфа, ул. Красина, 44')
        self.editSite = QLineEdit()
        self.editSite.setPlaceholderText('example.ru')
        self.editTelegram = QLineEdit()
        self.editTelegram.setPlaceholderText('username (без @)')
        self.editVk = QLineEdit()
        self.editVk.setPlaceholderText('короткое имя или id, например dobrye_ruki')
        self.editAbout = QPlainTextEdit()
        self.editAbout.setPlaceholderText('Пару слов о приюте: чем занимаетесь, где находитесь...')
        self.editAbout.setFixedHeight(64)
        for field in (self.editName, self.editPhone, self.editSite, self.editTelegram, self.editVk, self.editAbout, self.editAddress):
            field.setStyleSheet(self.EDIT_FIELD)

        edit_layout.addWidget(self.make_field('Название *', self.editName), 0, 0)
        edit_layout.addWidget(self.make_field('Телефон *', self.editPhone), 0, 1)
        edit_layout.addWidget(self.make_field('Сайт', self.editSite), 1, 0)
        edit_layout.addWidget(self.make_field('Telegram', self.editTelegram), 1, 1)
        edit_layout.addWidget(self.make_field('ВКонтакте', self.editVk), 2, 0)
        edit_layout.addWidget(self.make_field('Адрес приюта', self.editAddress), 2, 1)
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
        self.pic.setFixedSize(144, 144)
        self.verticalLayout_10.setAlignment(self.pic, Qt.AlignmentFlag.AlignHCenter)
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
        self.setup_profile_controls()
        self.verticalLayout_10.setSpacing(6)
        self.verticalLayout_10.addStretch(1)  # кнопки идут сразу под фото
        self.profileWidget.setMinimumHeight(self.MIN_HEIGHT)
        self.fit_profile()

    def shelter_pixmap(self):
        """Своё фото приюта (обрезается в квадрат), а если его нет - логотип целиком"""
        own = self.shelter_logo_path()
        if os.path.exists(own):
            return self.rounded_avatar(own, size=144)
        logo = QPixmap(os.path.join(APP_DIR, 'images/logo.png'))
        if logo.isNull():
            return logo
        return logo.scaled(144, 144, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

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
                f'<b>{sum(ratings) / count:.1f} / 5</b>'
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
        self.viewAddress.setText(self.user.get('address') or 'Добавьте адрес через «Редактировать карточку»')

        site = self.user.get('site', '')
        tg = self.user.get('telegram', '')
        vk = self.user.get('vk', '')
        self.contactValues['phone'].setText(self.display_phone())
        self.contactValues['site'].setText(self.link_text(f'https://{site}', site) if site else self.EMPTY)
        self.contactValues['telegram'].setText(
            self.link_text(f'https://t.me/{tg}', f'@{tg}') if tg else self.EMPTY)
        self.contactValues['vk'].setText(
            self.link_text(f'https://vk.com/{vk}', f'vk.com/{vk}') if vk else self.EMPTY)

    def open_shelter_reviews(self, *_):
        """Отзывы о своём приюте панелью поверх окна (только чтение)"""
        try:
            from review import show_reviews
            show_reviews(self, self.user, self.user['id'])
        except Exception as e:
            self.show_message(f"Ошибка открытия: {e}")

    def set_shelter_edit_mode(self, editing):
        self.profileStack.setCurrentIndex(1 if editing else 0)
        self.summary.setVisible(not editing)  # пока открыта форма, таблицы прячем
        if editing:
            self.profileWidget.setMaximumHeight(round(self.EDIT_HEIGHT * self.ui_scale))
        else:
            self.fit_profile()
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
        check_name(name, 'Название приюта', extra='-«»')
        check_not_empty(phone, 'Телефон не может быть пустым')
        check_account_phone(phone, test_data.USERS, self.user['id'])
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
            self.editAddress.setText(self.user.get('address', ''))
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
        self.user.update({'name': name, 'phone': phone, 'site': site, 'telegram': tg, 'vk': vk, 'about': about,
                          'address': self.editAddress.text().strip()})
        self.shelterNameLabel.setText(name)
        self.set_shelter_edit_mode(False)
        self.refresh_shelter_profile()
        self.show_message('Данные сохранены!')

    def shelter_logo_path(self):
        """Путь к фото этого приюта (то же имя читает окно «О приютах»)"""
        if online.session:
            return online.session.photo('USERS', self.user['id'])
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
        if online.session:
            pixmap = pixmap.scaled(800,800,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        if not pixmap.save(self.shelter_logo_path(), 'PNG'):
            self.show_message("Ошибка: не удалось сохранить изображение")
            return
        online.store_photo(self.user, self.shelter_logo_path())
        self.load_shelter_profile()
        self.show_message("Фото приюта обновлено!")

    def load_all(self):
        """Обновляет все данные в зависимости от роли"""
        if self.user['role'] == 'shelter':
            self.load_shelter_data()
        else:
            self.load_user_data()
