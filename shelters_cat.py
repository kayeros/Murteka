import sys
import os
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QSizePolicy, QPushButton
from PyQt6.QtCore import QUrl, QSize
from PyQt6.QtWidgets import QListWidgetItem, QHBoxLayout, QVBoxLayout, QLabel, QWidget
from PyQt6.QtGui import QIcon, QDesktopServices, QPixmap, QPainter, QColor, QPen, QPainterPath
from PyQt6.QtCore import Qt
import test_data
from navigation import setup_navigation, swap_window
from review import show_reviews  # Отзывы Вероники (панель поверх окна)
from complaint import show_complaint  # Жалоба на приют (панель поверх окна)
from catalog import CatalogWindow  # Чтобы вернуться назад
from ux import add_host_shortcut, focus_search, hand, ArrowsForList


def square_logo(source, size=180, radius=16):
    """Логотип в квадрате со скруглёнными углами, как в кабинете (файл не меняется)"""
    image = source.toImage()
    # У картинок-кружков углы прозрачные: заливаем квадрат цветом самого круга
    color = image.pixelColor(0, 0)
    if color.alpha() == 0:
        color = image.pixelColor(image.width() // 2, int(image.height() * 0.94))
    picture = source.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)

    result = QPixmap(size, size)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(1, 1, size - 2, size - 2, radius, radius)
    painter.fillPath(path, color)
    painter.setClipPath(path)
    painter.drawPixmap((size - picture.width()) // 2, (size - picture.height()) // 2, picture)
    painter.setClipping(False)
    painter.setPen(QPen(QColor('#E2E8F0'), 2))
    painter.drawPath(path)
    painter.end()
    return result


def shelter_logo(shelter, size):
    """Маленький логотип приюта или None, если картинки нет"""
    source = QPixmap(shelter.get('photo', ''))
    if source.isNull():
        return None
    return square_logo(source, size, radius=size // 6)


class SheltersWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()
        uic.loadUi('shelters_catalog.ui', self)
        self.centralwidget.setMinimumHeight(0)
        self.infoCard.setMinimumWidth(0)

        # Подключаем стили
        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

        self.emptyResults = QLabel('Приюты не найдены. Попробуйте другое название.')
        self.emptyResults.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.emptyResults.setWordWrap(True)
        self.horizontalLayout_3.addWidget(self.emptyResults, 1)
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setPlaceholderText('Поиск по названию приюта')
        self.sheltersList.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        summary = QWidget()
        summary.setObjectName('shelterSummary')
        summary.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        metrics = QHBoxLayout(summary)
        metrics.setContentsMargins(4, 9, 4, 9)
        summary.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        metrics.setSpacing(0)
        self.statusCounts = {}
        for status, title in (('свободен', 'Ищут дом'), ('на опеке', 'На опеке'),
                              ('усыновлён', 'Нашли дом')):
            column = QVBoxLayout()
            column.setSpacing(2)
            number = QLabel()
            number.setObjectName('shelterNumber')
            number.setAlignment(Qt.AlignmentFlag.AlignCenter)
            caption = QLabel(title)
            caption.setObjectName('shelterCaption')
            caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
            column.addWidget(number)
            column.addWidget(caption)
            metrics.addLayout(column, 1)
            self.statusCounts[status] = number
        self.verticalLayout_6.insertWidget(3, summary)
        self.shelterLogo.setScaledContents(True)
        self.verticalLayout_3.removeWidget(self.shelterInfo)
        self.verticalLayout_6.insertWidget(1, self.shelterInfo)
        self.shelterInfo.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.shelterNameLabel_2.setTextFormat(Qt.TextFormat.PlainText)
        self.shelterInfo.setTextFormat(Qt.TextFormat.PlainText)
        self.contactsLabel.setText('Контакты')
        self.contactsLabel.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.shelterInfo.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.verticalLayout_6.insertStretch(self.verticalLayout_6.indexOf(summary), 1)
        self.verticalLayout_3.setAlignment(self.phoneBtn, Qt.AlignmentFlag.AlignLeft)
        self.phoneBtn.setCursor(Qt.CursorShape.PointingHandCursor)
        icons = ('vk_icon.png', 'telegram_logo.png', 'wondicon-ui-free-website_111210.png')
        self.contactButtons = (self.vkBtn, self.tgBtn, self.siteBtn)
        for i, button in enumerate(self.contactButtons):
            self.linksLayout.setColumnStretch(i, 1)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
            button.setProperty('contact', True)
            column = QVBoxLayout(button)
            column.setContentsMargins(2, 4, 2, 4)
            column.setSpacing(4)
            column.addStretch()
            icon = QIcon(os.path.join('images', icons[i])).pixmap(48, 48)
            painter = QPainter(icon)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            painter.fillRect(icon.rect(), QColor('#2E659C'))
            painter.end()
            button.setIcon(QIcon())
            button.setText('')
            button.symbol = QLabel()
            button.symbol.setPixmap(icon)
            button.symbol.setScaledContents(True)
            button.title = QLabel(('ВКонтакте', 'Telegram', 'Сайт')[i])
            button.detail = QLabel()
            button.detail.setObjectName('contactDetail')
            for label in (button.symbol, button.title, button.detail):
                label.setTextFormat(Qt.TextFormat.PlainText)
                label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                column.addWidget(label, alignment=Qt.AlignmentFlag.AlignHCenter)
            column.addStretch()
        self.phoneBtn.clicked.connect(self.copy_phone)
        for index in range(self.actionsLayout.count()):
            self.actionsLayout.setStretch(index, 1)
        self.complaintBtn.setVisible(user['role'] != 'guest')
        self.adapt_card()
        self.shelterNameLabel_2.setWordWrap(True)
        self.shelterNameLabel_2.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

        # Правая часть - белая карточка. Высота текста постоянная,
        # чтобы кнопки не прыгали при смене приюта
        self.infoCard.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.shelterNameLabel_2.setMinimumHeight(0)
        self.shelterNameLabel_2.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.verticalLayout_3.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.shelterInfo.setWordWrap(True)
        self.addressLabel = QLabel()
        self.addressLabel.setTextFormat(Qt.TextFormat.PlainText)
        self.addressLabel.setWordWrap(True)
        self.addressLabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.addressLabel.setStyleSheet(
            'color:#245681;background:#E6EFF9;border-radius:8px;padding:8px;font-weight:600;')
        self.verticalLayout_6.insertWidget(self.verticalLayout_6.indexOf(self.shelterInfo), self.addressLabel)

        self.user = user
        self.setWindowTitle("Муртека · О приютах")
        pixmap_logo = QPixmap('images/logo.png')
        self.icon.setPixmap(pixmap_logo)
        self.icon.setPixmap(pixmap_logo.scaled(
            50, 50,
            Qt.AspectRatioMode.KeepAspectRatio, # Сохранять пропорции
            Qt.TransformationMode.SmoothTransformation # Делать картинку гладкой
        ))

        # Выводим имя пользователя в меню
        self.shelterNameLabel.setText(self.user['name'])

        # Подсвечиваем активную кнопку меню
        self.btnShelters.setCheckable(True)
        self.btnShelters.setChecked(True)

        # Загружаем список приютов

        # стрелки вверх/вниз меняют строку, и карточка справа обновляется сразу
        self.sheltersList.currentRowChanged.connect(lambda _row: self.show_shelter_info(None))
        self.chatBtn = QPushButton('Написать')
        self.chatBtn.setObjectName('chatBtn')
        self.chatBtn.setMinimumHeight(self.allPetsBtn.minimumHeight())
        self.chatBtn.clicked.connect(self.open_chat)
        self.actionsLayout.addWidget(self.chatBtn, 1)
        self.chatBtn.hide()
        self.load_shelters()
        ArrowsForList(self.searchEdit, self.sheltersList)  # стрелки работают и из поля поиска
        add_host_shortcut(self, 'Ctrl+F', lambda: focus_search(self.searchEdit))
        hand(self.sheltersList.viewport())
        self.sheltersList.setFocus()

        self.searchEdit.textChanged.connect(lambda text: self.load_shelters(text.strip().lower()))

        # Подключаем кнопку "Оставить отзыв"
        if user.get('offline'):
            self.reviewBtn.setDisabled(True)
            self.reviewBtn.setToolTip('Отзывы доступны при подключении к серверу')
        self.reviewBtn.clicked.connect(self.open_review)

        # Подключаем кнопку "Пожаловаться"
        self.complaintBtn.clicked.connect(self.open_complaint)

        # Подключаем кнопку "Просмотреть питомцев"
        self.allPetsBtn.clicked.connect(self.open_shelter_pets)

        # Боковое меню (Главная, Мои заявки, Питомцы, Кабинет...) и кнопка "Выйти"
        setup_navigation(self)
        self.header.setText("Приюты · Уфа")
        self.countLabel.setText(str(self.sheltersList.count()))

        # Кнопки контактов открывают ссылку в браузере
        for button in (self.vkBtn, self.tgBtn, self.siteBtn):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, b=button: self.open_contact(b))

    @staticmethod
    def display_name(shelter):
        return shelter['name'].removeprefix('Приют ').strip().removeprefix('«').removesuffix('»')

    def load_shelters(self, search=''):
        """Загружает список приютов (можно с фильтром по названию) в QListWidget"""
        self.sheltersList.clear()
        self.shelter_ids = []  # Для хранения ID приютов

        shelters = [u for u in test_data.USERS
                    if u['role'] == 'shelter' and search in u['name'].lower()]

        for shelter in sorted(shelters, key=self.rating_order):
            ratings = self.shelter_ratings(shelter['id'])
            title = self.display_name(shelter)
            score = f'   ·   {sum(ratings) / len(ratings):.1f}' if ratings else ''
            item = QListWidgetItem(title + score)
            item.setToolTip(shelter['name'] + score)
            item.setIcon(QIcon(shelter.get('photo') or 'images/logo.png'))
            self.sheltersList.addItem(item)
            # Запоминаем ID
            self.shelter_ids.append(shelter['id'])

        if hasattr(self, 'countLabel'):
            self.countLabel.setText(str(len(shelters)))
            self.statusbar.clearMessage()
        self.emptyResults.setVisible(not shelters)
        self.infoCard.setVisible(bool(shelters))
        # Ничего не найдено - очищаем правую карточку, чтобы не висел прошлый приют
        if self.sheltersList.count() == 0:
            self.shelterNameLabel_2.setText('')
            self.phoneBtn.setText('')
            self.ratingLabel.setText('')
            self.shelterLogo.clear()

        # Если есть приюты, автоматически выбираем первый
        if self.sheltersList.count() > 0:
            self.sheltersList.setCurrentRow(0)

    @staticmethod
    def shelter_ratings(shelter_id):
        return [r['rating'] for r in test_data.REVIEWS if r['shelter_id'] == shelter_id]

    def rating_order(self, shelter):
        """Сначала высокая оценка, при равной - больше отзывов; без отзывов в конце по алфавиту"""
        ratings = self.shelter_ratings(shelter['id'])
        average = sum(ratings) / len(ratings) if ratings else 0
        # round как в списке: одинаковые на вид оценки сравниваются по числу отзывов
        name = shelter['name'].lower().replace('ё', 'е')
        return -round(average, 1), -len(ratings), name

    def refresh_order(self, shelter_id):
        """Пересортировывает список после отзывов, оставляя выбранным тот же приют"""
        search = self.searchEdit.text().strip().lower()
        self.load_shelters(search)
        if shelter_id not in self.shelter_ids:
            return
        row = self.shelter_ids.index(shelter_id)
        self.sheltersList.setCurrentRow(row)

    def open_chat(self):
        from messages import open_chat
        row = self.sheltersList.currentRow()
        if row >= 0:
            open_chat(self, self.shelter_ids[row])

    def show_shelter_info(self, item):
        """Показывает информацию о выбранном приюте в правой карточке"""
        row = self.sheltersList.currentRow()
        if row == -1:
            self.chatBtn.hide()
            return

        from messages import can_chat
        self.chatBtn.setVisible(can_chat(self.user, self.shelter_ids[row]))
        shelter_id = self.shelter_ids[row]
        shelter = test_data.find_by_id(test_data.USERS, shelter_id)

        if shelter:
            # 1. Название и телефон
            self.shelterNameLabel_2.setText(self.display_name(shelter))
            pets = [p for p in test_data.PETS if p['shelter_id'] == shelter_id and not p.get('archived')]
            count = len(pets)
            for status, number in self.statusCounts.items():
                number.setText(str(sum(p['status'] == status for p in pets)))
            self.allPetsBtn.setText(f'Питомцы  ·  {count}')
            self.complaintBtn.setVisible(self.user['role'] != 'guest' and self.user.get('id') != shelter_id)
            about = shelter.get('about') or 'Описание пока не добавлено'
            address = shelter.get('address')
            self.addressLabel.setText(f'Адрес: {address}' if address else 'Адрес уточняйте в чате')
            self.shelterInfo.setText(about)
            phone = shelter.get('phone') or 'Телефон не указан'
            digits = ''.join(c for c in phone if c.isdigit())
            if len(digits) == 11 and digits[0] in '78':
                phone = f'+7 ({digits[1:4]}) {digits[4:7]}-{digits[7:9]}-{digits[9:]}'
            self.phoneBtn.setText(phone)
            self.phoneBtn.setProperty('number', phone)
            self.phoneBtn.setEnabled(bool(shelter.get('phone')))
            self.phoneBtn.setToolTip(phone + ' · Скопировать номер' if shelter.get('phone') else phone)

            self.show_contacts(shelter)

            reviews = [r for r in test_data.REVIEWS if r['shelter_id'] == shelter_id]
            n = len(reviews)
            avg = sum(r['rating'] for r in reviews) / n if n else 0
            score = f'{avg:.1f}'.removesuffix('.0').replace('.', ',')
            self.ratingLabel.setText(f'Рейтинг  {score} из 5' if n else 'Пока нет оценок')
            self.reviewBtn.setText(f'Отзывы  ·  {n}')
            pixmap = QPixmap(shelter.get('photo') or '')
            self.shelterLogo.setPixmap(square_logo(pixmap if not pixmap.isNull() else QPixmap('images/logo.png')))

    def copy_phone(self):
        QApplication.clipboard().setText(self.phoneBtn.property('number'))
        from PyQt6.QtWidgets import QToolTip
        QToolTip.showText(self.phoneBtn.mapToGlobal(self.phoneBtn.rect().center()), 'Номер скопирован', self.phoneBtn)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'infoCard'):
            self.adapt_card()

    def adapt_card(self):
        compact = self.width() < 1160
        scale = getattr(self, "ui_scale", 1.0)
        self.linksLayout.setSpacing(8 if compact else 12)
        for button in self.contactButtons:
            side = round(23 * scale)
            button.symbol.setFixedSize(side, side)
            button.setFixedHeight(round((88 if self.height() >= 730 else 64) * scale))
        self.fit_contacts()
        self.sheltersList.setFixedWidth(260 if compact else round(320 * scale))
        icon = round((32 if compact else 38) * scale)
        self.sheltersList.setIconSize(QSize(icon, icon))
        side = 94 if compact else round(124 * scale)
        self.horizontalLayout_2.setSpacing(14 if compact else 20)
        self.shelterLogo.setFixedSize(side, side)
        self.actionsLayout.setSpacing(6 if compact else 12)
        margin = 14 if compact or self.height() < 720 else 28
        self.verticalLayout_6.setContentsMargins(margin, margin, margin, margin)
        self.verticalLayout_6.setSpacing(10 if margin == 14 else 16)

    def fit_contacts(self):
        scale = getattr(self, 'ui_scale', 1)
        full = self.width() >= 1160 and self.height() >= 730
        for button in self.contactButtons:
            value = button.detail.text()
            button.setAccessibleName(button.title.text() + ' ' + value)
            button.detail.setVisible(full and button.detail.fontMetrics().horizontalAdvance(value)
                                     < (self.width() - 580 * scale) / 3 - 40)

    def show_contacts(self, shelter):
        for button, key, shown, prefix in (
            (self.vkBtn, 'vk', 'vk.com/', 'https://vk.com/'),
            (self.tgBtn, 'telegram', '@', 'https://t.me/'),
            (self.siteBtn, 'site', '', 'https://'),
        ):
            value = shelter.get(key, '').strip().lstrip('@')
            url = value if value.startswith('http') else prefix + value
            button.detail.setText(shown + value if value else 'Не указано')
            button.setProperty('url', url if value else '')
            button.setToolTip(url if value else 'Не указано')
            button.setEnabled(bool(value))
        self.fit_contacts()

    def open_contact(self, button):
        url = button.property('url')
        if url:
            QDesktopServices.openUrl(QUrl(url))

    def open_review(self):
        """Открывает отзывы выбранного приюта панелью поверх окна"""
        row = self.sheltersList.currentRow()
        if row != -1:
            shelter_id = self.shelter_ids[row]
            panel = show_reviews(self, self.user, shelter_id)
            panel.on_closed = lambda: self.refresh_order(shelter_id)

    def open_complaint(self):
        """Открывает форму жалобы на выбранный приют панелью поверх окна"""
        if self.user['role'] == 'guest':
            self.statusbar.showMessage('Жаловаться могут только зарегистрированные пользователи: войдите в аккаунт', 6000)
            return
        row = self.sheltersList.currentRow()
        if row == -1:
            self.statusbar.showMessage('Выберите приют в списке', 6000)
            return
        show_complaint(self, self.user, self.shelter_ids[row])

    def open_shelter_pets(self):
        """Открывает каталог с питомцами выбранного приюта"""
        row = self.sheltersList.currentRow()
        if row == -1:
            self.statusbar.showMessage('Выберите приют в списке', 6000)
            return
        shelter_id = self.shelter_ids[row]
        swap_window(self, CatalogWindow(self.user, shelter_id))

    def go_to_catalog(self):
        """Возврат в окно каталога"""
        swap_window(self, CatalogWindow(self.user))

    def logout(self):
        """Выход (возврат на окно входа)"""
        # Здесь должен быть импорт окна LoginWindow
        # from login import LoginWindow
        # self.login_window = LoginWindow()
        # self.login_window.show()
        self.close()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = SheltersWindow(test_data.USERS[2])  # USERS[2] - это Иван Петров (пользователь)
    ex.show()
    sys.exit(app.exec())
