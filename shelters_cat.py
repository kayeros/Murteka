import sys
import os
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QSizePolicy
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QIcon, QDesktopServices, QPixmap, QPainter, QColor, QPen, QPainterPath
from PyQt6.QtCore import Qt
import test_data
from navigation import setup_navigation, swap_window
from validators import check_no_special, check_not_empty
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

        # Подключаем стили
        if os.path.exists('style.qss'):
            with open('style.qss', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

        # Список приютов всегда одной ширины, а длинное название приюта справа
        # переносится на вторую строку и не растягивает правую карточку
        self.sheltersList.setFixedWidth(320)
        self.shelterNameLabel_2.setWordWrap(True)
        self.shelterNameLabel_2.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

        # Правая часть - белая карточка. Высота текста постоянная,
        # чтобы кнопки не прыгали при смене приюта
        self.infoCard.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.shelterNameLabel_2.setFixedHeight(76)
        self.shelterNameLabel_2.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
        self.verticalLayout_3.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.shelterInfo.setWordWrap(True)

        self.user = user
        self.setWindowTitle("Муртека: Приюты")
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
        self.load_shelters()

        # Подключаем клик по списку к функции показа информации
        self.sheltersList.itemClicked.connect(self.show_shelter_info)
        # стрелки вверх/вниз меняют строку, и карточка справа обновляется сразу
        self.sheltersList.currentRowChanged.connect(lambda _row: self.show_shelter_info(None))
        ArrowsForList(self.searchEdit, self.sheltersList)  # стрелки работают и из поля поиска
        add_host_shortcut(self, 'Ctrl+F', lambda: focus_search(self.searchEdit))
        hand(self.shelterLogo)
        self.sheltersList.setFocus()

        # Поиск: по Enter. Если поле очистили - возвращаем полный список
        self.searchEdit.returnPressed.connect(self.search_shelters)
        self.searchEdit.textChanged.connect(self.on_search_changed)

        # Подключаем кнопку "Оставить отзыв"
        self.reviewBtn.clicked.connect(self.open_review)

        # Подключаем кнопку "Пожаловаться"
        self.complaintBtn.clicked.connect(self.open_complaint)

        # Подключаем кнопку "Просмотреть питомцев"
        self.allPetsBtn.clicked.connect(self.open_shelter_pets)

        # Боковое меню (Главная, Мои заявки, Питомцы, Кабинет...) и кнопка "Выйти"
        setup_navigation(self)

        # Кнопки контактов открывают ссылку в браузере
        for button in (self.vkBtn, self.tgBtn, self.siteBtn):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, b=button: self.open_contact(b))

    def on_search_changed(self, text):
        """Когда поле поиска очищено - показываем все приюты"""
        if not text.strip():
            self.load_shelters()

    def search_shelters(self):
        """Поиск приюта по названию (по нажатию Enter)"""
        try:
            text = self.searchEdit.text().strip()
            check_not_empty(text, 'Ошибка: введите название приюта для поиска')
            check_no_special(text, 'Поиск', extra='-')
            self.load_shelters(text.lower())
            if self.sheltersList.count() == 0:
                self.statusbar.showMessage('Приюты не найдены')
            else:
                self.statusbar.showMessage(f'Найдено: {self.sheltersList.count()}')
        except ValueError as error:
            self.statusbar.showMessage(str(error))

    def load_shelters(self, search=''):
        """Загружает список приютов (можно с фильтром по названию) в QListWidget"""
        self.sheltersList.clear()
        self.shelter_ids = []  # Для хранения ID приютов

        shelters = [u for u in test_data.USERS
                    if u['role'] == 'shelter' and search in u['name'].lower()]

        for shelter in sorted(shelters, key=self.rating_order):
            ratings = self.shelter_ratings(shelter['id'])
            title = shelter['name']
            if ratings:
                title += f'   ★ {sum(ratings) / len(ratings):.1f}'
            # Добавляем название в список
            self.sheltersList.addItem(title)
            # Запоминаем ID
            self.shelter_ids.append(shelter['id'])

        # Ничего не найдено - очищаем правую карточку, чтобы не висел прошлый приют
        if self.sheltersList.count() == 0:
            self.shelterNameLabel_2.setText('')
            self.phoneLabel.setText('')
            self.ratingLabel.setText('')
            self.shelterLogo.clear()

        # Если есть приюты, автоматически выбираем первый
        if self.sheltersList.count() > 0:
            self.sheltersList.setCurrentRow(0)
            self.show_shelter_info(self.sheltersList.item(0))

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
        self.show_shelter_info(self.sheltersList.item(row))

    def show_shelter_info(self, item):
        """Показывает информацию о выбранном приюте в правой карточке"""
        row = self.sheltersList.currentRow()
        if row == -1: return

        shelter_id = self.shelter_ids[row]
        shelter = test_data.find_by_id(test_data.USERS, shelter_id)

        if shelter:
            # 1. Название и телефон
            self.shelterNameLabel_2.setText(shelter['name'])
            self.shelterInfo.setText(shelter.get('about') or 'Описание пока не добавлено')
            self.phoneLabel.setText(f"Тел: {shelter['phone']}")

            self.show_contacts(shelter)

            # 2. Считаем средний рейтинг
            ratings = [r['rating'] for r in test_data.REVIEWS if r['shelter_id'] == shelter_id]
            if ratings:
                avg = sum(ratings) / len(ratings)
                self.ratingLabel.setText(f"Рейтинг: {avg:.1f} ★")
            else:
                self.ratingLabel.setText("Рейтинг: нет отзывов")

            # 3. Загружаем логотип
            logo_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shelter_photos', f"shelter_{shelter['id']}.png")
            if os.path.exists(logo_file):
                pixmap = QPixmap(logo_file)
                self.shelterLogo.setPixmap(square_logo(pixmap))
            else:
                self.shelterLogo.setText("Нет логотипа")

    def show_contacts(self, shelter):
        """Подписывает кнопки контактов адресами выбранного приюта"""
        folder = os.path.dirname(os.path.abspath(__file__))
        contacts = (
            (self.vkBtn, 'ВКонтакте', 'vk', 'images/vk_icon.png', 'vk.com/', 'https://vk.com/'),
            (self.tgBtn, 'Telegram', 'telegram', 'images/telegram_logo.png', '@', 'https://t.me/'),
            (self.siteBtn, 'Сайт', 'site', 'images/wondicon-ui-free-website_111210.png', '', 'https://'),
        )
        for button, title, key, icon, shown, prefix in contacts:
            value = shelter.get(key, '').strip().lstrip('@')
            url = value if value.startswith('http') else prefix + value
            button.setIcon(QIcon(os.path.join(folder, icon)))
            button.setText(f"{title}\n{shown + value if value else 'не указано'}")
            button.setProperty('url', url if value else '')
            button.setToolTip(url if value else '')
            button.setEnabled(bool(value))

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
        row = self.sheltersList.currentRow()
        if row == -1:
            self.statusbar.showMessage('Выберите приют в списке')
            return
        show_complaint(self, self.user, self.shelter_ids[row])

    def open_shelter_pets(self):
        """Открывает каталог с питомцами выбранного приюта"""
        row = self.sheltersList.currentRow()
        if row == -1:
            self.statusbar.showMessage('Выберите приют в списке')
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