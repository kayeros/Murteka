"""Отзывы о приюте и средний рейтинг.

Отзывы открываются не отдельным окном, а панелью поверх текущего окна приложения
(затемнённый фон + карточка по центру). Закрыть: кнопка «Закрыть», Esc или клик мимо карточки.

Пользователь может оставить об одном приюте только ОДИН отзыв: после этого форма
скрывается, а у своего отзыва появляются кнопки «Изменить» и «Удалить».
Приют свои отзывы только читает.

Использование:
    from review import show_reviews
    show_reviews(self, self.user, shelter_id)   # self - любое QMainWindow
"""
import sys
from pathlib import Path
from functools import wraps

from PyQt6.QtCore import Qt, QEvent, QTimer
from PyQt6.QtGui import QTextCursor, QPixmap, QImageReader
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
                             QScrollArea, QPlainTextEdit, QPushButton, QProgressBar, QSizePolicy, QFileDialog,
                             )

from overlay import PanelOverlay, open_overlay
import test_data
from adoption import valid_user, record, show_validation_popup
from guest import is_guest, ask_login

MAX_TEXT = 500  # максимум символов в отзыве
RATING_HINTS = {1: 'Плохо', 2: 'Не очень', 3: 'Нормально', 4: 'Хорошо', 5: 'Отлично'}
TOAST_MS = 2600  # сколько висит сообщение «Спасибо за отзыв!»

STYLE = """
QFrame#summaryCard, QFrame#formCard {
    background-color: #FFFFFF; border: 1px solid #F4D8CC; border-radius: 14px;
}
QFrame#reviewCard {
    background-color: #FFFFFF; border: 1px solid #F4D8CC; border-radius: 12px;
}
QFrame#reviewCardMine {
    background-color: #FFFAF8; border: 1px solid #F0745D; border-radius: 12px;
}
QFrame#reviewCard QLabel, QFrame#reviewCardMine QLabel,
QFrame#summaryCard QLabel, QFrame#formCard QLabel { background: transparent; }
QFrame#rvPanel QScrollArea, QFrame#rvPanel QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QFrame#rvPanel QProgressBar {
    background-color: #F4D8CC; border: none; border-radius: 4px; max-height: 8px; min-height: 8px;
}
QFrame#rvPanel QProgressBar::chunk { background-color: #F0745D; border-radius: 4px; }
QPlainTextEdit#reviewText {
    background-color: #FFFFFF; border: 2px solid #C4D1E1; border-radius: 8px;
    color: #2E659C; font-size: 14px; font-weight: 600; padding: 4px 8px;
}
QPlainTextEdit#reviewText:focus { border: 2px solid #2E659C; }
"""

STAR_BTN = ('QPushButton{background:transparent;border:none;color:#F0745D;font-size:28px;padding:0;}'
            'QPushButton:hover{background:transparent;color:#D95C45;}')
SEND_BTN = ('QPushButton{background-color:#2E659C;color:#FFFFFF;border:none;border-radius:8px;'
            'padding:8px 26px;font-size:14px;font-weight:700;}'
            'QPushButton:hover{background-color:#255483;}')
CANCEL_BTN = ('QPushButton{background-color:#FFFFFF;color:#6B7A8C;border:1px solid #C4D1E1;border-radius:8px;'
              'padding:8px 18px;font-size:14px;font-weight:700;}'
              'QPushButton:hover{background-color:#EFF6FF;color:#2E659C;border-color:#2E659C;}')
EDIT_BTN = ('QPushButton{background-color:#FFFFFF;color:#2E659C;border:1px solid #C4D1E1;border-radius:8px;'
            'padding:0 14px;font-size:12px;font-weight:700;}'
            'QPushButton:hover{background-color:#EFF6FF;border-color:#2E659C;}')
DELETE_BTN = ('QPushButton{background-color:#FFFFFF;color:#D95C45;border:1px solid #F4D8CC;border-radius:8px;'
              'padding:0 14px;font-size:12px;font-weight:700;}'
              'QPushButton:hover{background-color:#FDF3F0;border-color:#F0745D;}')
CONFIRM_BTN = ('QPushButton{background-color:#F0745D;color:#FFFFFF;border:none;border-radius:8px;'
               'padding:0 14px;font-size:12px;font-weight:700;}'
               'QPushButton:hover{background-color:#D95C45;}')
TOAST_STYLE = ('color:#1F7A6F;background-color:#E6F5F2;border:1px solid #BFE5DE;border-radius:10px;'
               'padding:7px 14px;font-size:13px;font-weight:700;')


DATA_ERRORS = (ValueError, KeyError, TypeError, AttributeError, OSError)


def guarded(method):
    """Ошибки данных показываем внутри панели, Qt-обработчик не обрывается."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except DATA_ERRORS as error:
            self.show_toast('Ошибка: ' + str(error))
    return wrapped


def review_rows():
    rows = test_data.REVIEWS
    if not isinstance(rows, list):
        raise ValueError('список отзывов повреждён')
    ids = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('повреждена запись отзыва')
        for field in ('id', 'shelter_id', 'user_id', 'rating'):
            if type(row.get(field)) is not int or row[field] < 1:
                raise ValueError('повреждено поле ' + field + ' в отзыве')
        if row['id'] in ids or row['rating'] > 5:
            raise ValueError('повреждены номер или оценка отзыва')
        if not isinstance(row.get('text'), str) or not row['text'].strip():
            raise ValueError('отзыв не содержит текста')
        ids.add(row['id'])
    return rows


def plural(n, one, few, many):
    """1 отзыв, 2 отзыва, 5 отзывов"""
    if 11 <= n % 100 <= 14:
        return many
    if n % 10 == 1:
        return one
    if 2 <= n % 10 <= 4:
        return few
    return many


def stars(n):
    return '★' * n + '☆' * (5 - n)


def show_reviews(host, user, shelter_id):
    """Показывает отзывы панелью поверх окна host (QMainWindow). Повторный вызов заменяет старую панель."""
    panel = ReviewOverlay(host, user, shelter_id)
    def refresh_host():
        # Обновляем рейтинг уже выбранной карточки без сброса поиска.
        if hasattr(host, 'sheltersList') and hasattr(host, 'show_shelter_info'):
            item = host.sheltersList.currentItem()
            if item is not None:
                host.show_shelter_info(item)
        elif hasattr(host, 'refresh_shelter_profile'):
            host.refresh_shelter_profile()
    panel.closed.connect(refresh_host)
    return open_overlay(host, panel)


class ReviewOverlay(PanelOverlay):
    def __init__(self, host, user, shelter_id):
        super().__init__(host, STYLE)
        self.user = user
        self.shelter_id = shelter_id
        self.rating = 0  # выбранная оценка в форме (0 - ещё не выбрана)
        self.starButtons = []
        self.bigStarButtons = []  # крупные звёзды в заглушке «Пока нет отзывов»
        self.is_guest = is_guest(user)
        # приют свои отзывы только читает; гость форму видит, но при отправке его просят войти
        self.can_write = isinstance(user, dict) and user.get('role') in ('user', 'guest')
        self.editing = False  # правим свой отзыв
        self.editing_id = None
        self.photo_data = None
        self.confirming = False  # спросили «Удалить отзыв?»
        self.toastTimer = QTimer(self)
        self.toastTimer.setSingleShot(True)
        self.toastTimer.timeout.connect(lambda: self.toast.setVisible(False))

        self.empty_state = False  # True, пока в списке нет ни одного отзыва
        self.build_ui()
        self.refresh_form()
        self.load_reviews()

    def eventFilter(self, obj, event):
        kind = event.type()
        buttons = (self.starButtons if obj in self.starButtons
                   else self.bigStarButtons if obj in self.bigStarButtons else None)
        if buttons is not None:
            # звёзды подсвечиваются под курсором, как при выборе оценки
            if kind == QEvent.Type.Enter:
                self.show_stars(buttons.index(obj) + 1)
            elif kind == QEvent.Type.Leave:
                self.show_stars(self.rating)
            return False
        return super().eventFilter(obj, event)

    # ---------- сборка панели ----------
    def build_ui(self):
        root = self.build_panel()

        # заголовок и кнопка «Закрыть»
        self.shelterLabel = QLabel()
        self.shelterLabel.setTextFormat(Qt.TextFormat.PlainText)
        root.addLayout(self.make_header('ОТЗЫВЫ О ПРИЮТЕ', self.shelterLabel))

        # карточка с общим рейтингом
        self.summaryCard = QFrame()
        self.summaryCard.setObjectName('summaryCard')
        summary = QHBoxLayout(self.summaryCard)
        summary.setContentsMargins(22, 16, 22, 16)
        summary.setSpacing(26)

        left = QVBoxLayout()
        left.setSpacing(0)
        self.avgLabel = QLabel('–')
        self.avgLabel.setStyleSheet('color:#2E659C;font-size:44px;font-weight:800;')
        self.starsLabel = QLabel(stars(0))
        self.starsLabel.setStyleSheet('color:#F0745D;font-size:18px;')
        self.countLabel = QLabel()
        self.countLabel.setStyleSheet('color:#8A97A8;font-size:12px;font-weight:600;')
        left.addWidget(self.avgLabel)
        left.addWidget(self.starsLabel)
        left.addWidget(self.countLabel)
        left.addStretch()

        right = QVBoxLayout()
        right.setSpacing(5)
        self.bars = {}
        for n in (5, 4, 3, 2, 1):
            bar_row = QHBoxLayout()
            bar_row.setSpacing(8)
            name = QLabel(f'{n} ★')
            name.setFixedWidth(30)
            name.setStyleSheet('color:#6B7A8C;font-size:12px;font-weight:700;')
            bar = QProgressBar()
            bar.setTextVisible(False)
            count = QLabel('0')
            count.setFixedWidth(22)
            count.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            count.setStyleSheet('color:#6B7A8C;font-size:12px;font-weight:700;')
            bar_row.addWidget(name)
            bar_row.addWidget(bar, 1)
            bar_row.addWidget(count)
            right.addLayout(bar_row)
            self.bars[n] = (bar, count)

        self.shelterPhoto = QLabel()
        image = QPixmap(str(Path(__file__).resolve().parent / 'shelter_photos' / f'shelter_{self.shelter_id}.png'))
        if image.isNull():
            image = QPixmap(str(Path(__file__).resolve().parent / 'images' / 'free-icon-paw-672716.png'))
        self.shelterPhoto.setPixmap(image.scaled(120, 100, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
        summary.addWidget(self.shelterPhoto)
        summary.addLayout(left)
        summary.addLayout(right, 1)
        root.addWidget(self.summaryCard)

        # список отзывов (прокручивается)
        # заглушка вместо списка и пустой статистики, когда отзывов ещё нет
        self.emptyBox = QWidget()
        self.emptyBox.setObjectName('emptyBox')
        self.emptyBox.setStyleSheet('QWidget#emptyBox { background: transparent; }')
        empty = QVBoxLayout(self.emptyBox)
        empty.setContentsMargins(16, 18, 16, 18)
        empty.setSpacing(6)
        if self.can_write:
            # крупные звёзды можно сразу выбирать: наводишь - подсвечиваются, нажимаешь - оценка поставлена
            emptyStars = QWidget()
            emptyStars.setStyleSheet('background: transparent;')
            star_big = QHBoxLayout(emptyStars)
            star_big.setContentsMargins(0, 0, 0, 0)
            star_big.setSpacing(2)
            star_big.addStretch(1)
            for n in range(1, 6):
                button = QPushButton('☆')
                button.setFixedSize(48, 48)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setStyleSheet(STAR_BTN.replace('28px', '36px'))
                button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                button.setToolTip(f'Оценка: {n}')
                button.installEventFilter(self)
                button.clicked.connect(lambda _checked=False, value=n: self.set_rating(value))
                star_big.addWidget(button)
                self.bigStarButtons.append(button)
            star_big.addStretch(1)
        else:
            # приют отзывы только читает: звёзды остаются картинкой
            emptyStars = QLabel(stars(0))
            emptyStars.setAlignment(Qt.AlignmentFlag.AlignCenter)
            emptyStars.setStyleSheet('color:#F0745D;font-size:30px;')
        self.emptyTitle = QLabel('Пока нет отзывов')
        self.emptyTitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.emptyTitle.setStyleSheet('color:#2E659C;font-size:18px;font-weight:800;')
        self.emptyLabel = QLabel()  # подсказка под заголовком
        self.emptyLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.emptyLabel.setWordWrap(True)
        self.emptyLabel.setStyleSheet('color:#8A97A8;font-size:14px;font-weight:600;')
        empty.addWidget(emptyStars)
        empty.addWidget(self.emptyTitle)
        empty.addWidget(self.emptyLabel)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setMinimumHeight(120)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setStyleSheet('background: transparent;')
        self.listLayout = QVBoxLayout(holder)
        self.listLayout.setContentsMargins(0, 0, 4, 0)
        self.listLayout.setSpacing(10)
        self.scroll.setWidget(holder)
        root.addWidget(self.emptyBox)
        root.addWidget(self.scroll, 1)

        # всплывающее «Спасибо за отзыв!» / «Отзыв удалён»
        self.toast = QLabel()
        self.toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.toast.setStyleSheet(TOAST_STYLE)
        self.toast.setVisible(False)
        root.addWidget(self.toast, alignment=Qt.AlignmentFlag.AlignHCenter)

        # форма отзыва (только для пользователя, у которого ещё нет отзыва или который его правит)
        self.formCard = QFrame()
        self.formCard.setObjectName('formCard')
        form = QVBoxLayout(self.formCard)
        form.setContentsMargins(18, 14, 18, 14)
        form.setSpacing(8)

        self.formTitle = QLabel('Ваш отзыв')
        self.formTitle.setStyleSheet('color:#2E659C;font-size:16px;font-weight:800;')
        form.addWidget(self.formTitle)

        star_row = QHBoxLayout()
        star_row.setSpacing(0)
        for n in range(1, 6):
            button = QPushButton('☆')
            button.setFixedSize(36, 36)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(STAR_BTN)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.installEventFilter(self)
            button.clicked.connect(lambda _checked=False, value=n: self.set_rating(value))
            star_row.addWidget(button)
            self.starButtons.append(button)
        self.hintLabel = QLabel('Поставьте оценку')
        self.hintLabel.setStyleSheet('color:#8A97A8;font-size:13px;font-weight:700;')
        star_row.addSpacing(10)
        star_row.addWidget(self.hintLabel)
        star_row.addStretch()
        form.addLayout(star_row)

        self.textEdit = QPlainTextEdit()
        self.textEdit.setObjectName('reviewText')
        self.textEdit.setPlaceholderText('Поделитесь впечатлениями о приюте')
        self.textEdit.setFixedHeight(84)
        self.textEdit.textChanged.connect(self.on_text_changed)
        form.addWidget(self.textEdit)
        photo_row = QHBoxLayout()
        self.photoPreview = QLabel('Фото необязательно')
        self.photoPreview.setFixedSize(130, 64)
        self.photoPreview.setWordWrap(True)  # длинная подпись переносится, а не обрезается
        self.photoPreview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photoButton = QPushButton('Добавить фото')
        self.photoButton.setStyleSheet(CANCEL_BTN)
        self.photoButton.clicked.connect(self.choose_photo)
        self.removePhotoButton = QPushButton('Убрать фото')
        self.removePhotoButton.setStyleSheet(CANCEL_BTN)
        self.removePhotoButton.clicked.connect(self.remove_photo)
        photo_row.addWidget(self.photoPreview)
        photo_row.addWidget(self.photoButton)
        photo_row.addWidget(self.removePhotoButton)
        photo_row.addStretch()
        form.addLayout(photo_row)

        bottom = QHBoxLayout()
        self.errorLabel = QLabel()
        self.errorLabel.setWordWrap(True)
        self.errorLabel.setStyleSheet('color:#F0745D;font-size:13px;font-weight:700;')
        self.counterLabel = QLabel(f'0/{MAX_TEXT}')
        self.counterLabel.setStyleSheet('color:#8A97A8;font-size:12px;font-weight:600;')
        self.cancelBtn = QPushButton('Отмена')
        self.cancelBtn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancelBtn.setStyleSheet(CANCEL_BTN)
        self.cancelBtn.clicked.connect(self.cancel_edit)
        self.sendBtn = QPushButton('Оставить отзыв')
        self.sendBtn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sendBtn.setStyleSheet(SEND_BTN)
        self.sendBtn.clicked.connect(self.send)
        bottom.addWidget(self.errorLabel, 1)
        bottom.addWidget(self.counterLabel)
        bottom.addSpacing(10)
        bottom.addWidget(self.cancelBtn)
        bottom.addWidget(self.sendBtn)
        form.addLayout(bottom)

        root.addWidget(self.formCard)

    def choose_photo(self):
        filename, _ = QFileDialog.getOpenFileName(self, 'Фото к отзыву', '',
            'Изображения (*.png *.jpg *.jpeg *.webp *.bmp)')
        if filename:
            self.attach_photo(filename)

    def attach_photo(self, filename):
        try:
            if not self.is_guest:
                valid_user(self.user)
            path = Path(filename)
            if path.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp', '.bmp'):
                raise ValueError('выберите изображение PNG, JPG, WEBP или BMP')
            if not path.is_file():
                raise ValueError('файл не найден')
            if path.stat().st_size > 8 * 1024 * 1024:
                raise ValueError('фотография должна быть не больше 8 МБ')
            reader = QImageReader(str(path))
            size = reader.size()
            if size.width() <= 0 or size.height() <= 0 or size.width() * size.height() > 20000000:
                raise ValueError('неверное изображение или размер больше 20 миллионов пикселей')
            data = path.read_bytes()
            if len(data) > 8 * 1024 * 1024:
                raise ValueError('фотография должна быть не больше 8 МБ')
            pixmap = QPixmap()
            if not pixmap.loadFromData(data):
                raise ValueError('файл повреждён или не является изображением')
            # Снимок байтов в памяти: удаление исходного файла не ломает отзыв.
            self.photo_data = data
            self.update_photo_preview()
            self.errorLabel.setText('')
        except DATA_ERRORS as error:
            self.show_error('Не удалось добавить фото: ' + str(error))

    def update_photo_preview(self):
        self.photoPreview.clear()
        if self.photo_data:
            pixmap = QPixmap()
            if pixmap.loadFromData(self.photo_data):
                self.photoPreview.setPixmap(pixmap.scaled(130, 64, Qt.AspectRatioMode.KeepAspectRatio,
                                                          Qt.TransformationMode.SmoothTransformation))
                return
        self.photoPreview.setText('Фото необязательно')

    def remove_photo(self):
        self.photo_data = None
        self.update_photo_preview()

    # ---------- карточка одного отзыва ----------
    def make_review_card(self, review, is_mine):
        author = test_data.find_by_id(test_data.USERS, review['user_id'])
        name = author['name'] if author is not None else 'Неизвестный пользователь'

        card = QFrame()
        card.setObjectName('reviewCardMine' if is_mine else 'reviewCard')
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(12)
        initial = QLabel(name[:1].upper())
        initial.setFixedSize(38, 38)
        initial.setAlignment(Qt.AlignmentFlag.AlignCenter)
        initial.setStyleSheet('background-color:#EFF6FF;border:1px solid #C4D1E1;border-radius:19px;'
                              'color:#2E659C;font-size:16px;font-weight:800;')
        title = QLabel(name)
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setStyleSheet('color:#2E659C;font-size:15px;font-weight:800;')
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(title)
        if is_mine:
            mine = QLabel('Ваш отзыв')
            mine.setStyleSheet('color:#F0745D;font-size:11px;font-weight:700;')
            names.addWidget(mine)
        rating = QLabel(stars(review['rating']))
        rating.setStyleSheet('color:#F0745D;font-size:16px;')
        top.addWidget(initial, alignment=Qt.AlignmentFlag.AlignTop)
        top.addLayout(names, 1)
        top.addWidget(rating, alignment=Qt.AlignmentFlag.AlignTop)

        text = QLabel(review['text'])
        text.setTextFormat(Qt.TextFormat.PlainText)
        text.setWordWrap(True)
        text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        text.setStyleSheet('color:#3A4A5C;font-size:14px;')

        layout.addLayout(top)
        layout.addWidget(text)
        if review.get('photo_data'):
            picture = QLabel()
            pixmap = QPixmap()
            if pixmap.loadFromData(review['photo_data']):
                picture.setPixmap(pixmap.scaled(320, 160, Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation))
            else:
                picture.setText('Фото недоступно')
            layout.addWidget(picture)

        # свой отзыв можно изменить или удалить (пока правим - кнопки прячем)
        if is_mine and not self.editing:
            actions = QHBoxLayout()
            actions.setSpacing(8)
            if self.confirming:
                question = QLabel('Удалить отзыв насовсем?')
                question.setStyleSheet('color:#D95C45;font-size:13px;font-weight:700;')
                yes = self.small_button('Да, удалить', CONFIRM_BTN, self.delete_mine)
                no = self.small_button('Отмена', EDIT_BTN, self.cancel_delete)
                actions.addWidget(question)
                actions.addStretch(1)
                actions.addWidget(yes)
                actions.addWidget(no)
            else:
                edit = self.small_button('Изменить', EDIT_BTN, self.start_edit)
                delete = self.small_button('Удалить', DELETE_BTN, self.ask_delete)
                actions.addStretch(1)
                actions.addWidget(edit)
                actions.addWidget(delete)
            layout.addLayout(actions)
        return card

    def small_button(self, text, style, handler):
        button = QPushButton(text)
        button.setFixedHeight(28)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setStyleSheet(style)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(lambda _checked=False: handler())
        return button

    # ---------- данные ----------
    def clear_list(self):
        while self.listLayout.count():
            item = self.listLayout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def my_review(self):
        if not self.can_write:
            return None
        return next((r for r in review_rows() if r['shelter_id'] == self.shelter_id and r['user_id'] == self.user.get('id')), None)

    def load_reviews(self):
        shelter = record(test_data.USERS, self.shelter_id)
        review_rows()
        self.clear_list()
        if shelter is None or shelter['role'] != 'shelter':
            self.shelterLabel.setText('Приют не найден')
            self.summaryCard.setVisible(False)
            self.scroll.setVisible(False)
            self.formCard.setVisible(False)
            self.can_write = False
            self.emptyTitle.setText('Приют не найден')
            self.emptyLabel.setText('Не удалось найти приют.')
            self.emptyBox.setVisible(True)
            self.empty_state = True
            self.fit_panel_height()
            return

        self.shelterLabel.setText(shelter['name'])
        reviews = [r for r in test_data.REVIEWS if r['shelter_id'] == self.shelter_id]
        ratings = [r['rating'] for r in reviews]
        total = len(ratings)

        # Без этой проверки при пустом списке получилось бы деление на ноль.
        if total == 0:
            self.avgLabel.setText('–')
            self.starsLabel.setText(stars(0))
            self.countLabel.setText('пока нет отзывов')
        else:
            avg = sum(ratings) / total
            self.avgLabel.setText(f'{avg:.1f}')
            self.starsLabel.setText(stars(int(avg + 0.5)))  # 4.5 -> 5 звёзд (round() дал бы 4)
            self.countLabel.setText(f"{total} {plural(total, 'отзыв', 'отзыва', 'отзывов')}")
        for n, (bar, count) in self.bars.items():
            amount = ratings.count(n)
            bar.setRange(0, max(total, 1))
            bar.setValue(amount)
            count.setText(str(amount))

        # свой отзыв всегда первый, остальные - новые сверху
        mine = self.my_review()
        ordered = ([mine] if mine is not None else []) + [r for r in reversed(reviews) if r is not mine]
        for review in ordered:
            self.listLayout.addWidget(self.make_review_card(review, review is mine))
        self.listLayout.addStretch(1)

        # без отзывов нули в статистике ни о чём не говорят: прячем её и показываем заглушку
        self.summaryCard.setVisible(total > 0)
        self.scroll.setVisible(total > 0)
        self.emptyBox.setVisible(total == 0)
        self.empty_state = total == 0
        if total == 0:
            self.emptyTitle.setText('Пока нет отзывов')
            self.emptyLabel.setText('Станьте первым: оцените приют и расскажите, как всё прошло.'
                                    if self.can_write
                                    else 'Когда пользователи оставят оценки, здесь появятся рейтинг и их отзывы.')
        self.fit_panel_height()

    def fit_panel_height(self):
        """Без отзывов карточка ровно по содержимому (по центру окна), с отзывами - во всю высоту"""
        full = self.max_size[1]
        self.panel.setMaximumHeight(full)
        if not self.empty_state:
            return
        margin = 28 if min(self.host.width(), self.host.height()) > 600 else 10
        width = max(240, min(self.max_size[0], self.host.width() - 2 * margin))
        self.root.activate()
        if self.root.hasHeightForWidth():
            height = self.root.heightForWidth(width)
        else:
            height = self.root.sizeHint().height()
        self.panel.setMaximumHeight(min(full, height + 4))

    # ---------- форма ----------
    def refresh_form(self):
        """Форма видна, если отзыва ещё нет (пишем новый) или мы правим свой"""
        shelter = test_data.find_by_id(test_data.USERS, self.shelter_id)
        if not self.can_write or shelter is None:
            self.formCard.setVisible(False)
            return
        has_review = self.my_review() is not None
        self.formCard.setVisible(self.editing or not has_review)
        self.formTitle.setText('Изменить отзыв' if self.editing else 'Ваш отзыв')
        self.sendBtn.setText('Сохранить' if self.editing else 'Оставить отзыв')
        self.cancelBtn.setVisible(self.editing)

    def reset_form(self):
        self.textEdit.clear()
        self.remove_photo()
        self.set_rating(0)
        self.errorLabel.setText('')

    def show_stars(self, value):
        for buttons in (self.starButtons, self.bigStarButtons):
            for n, button in enumerate(buttons, start=1):
                button.setText('★' if n <= value else '☆')

    def set_rating(self, value):
        if type(value) is not int or value not in range(6):
            self.show_error('оценка должна быть от 1 до 5')
            return
        self.rating = value
        self.show_stars(value)
        self.hintLabel.setText(RATING_HINTS[value] if value else 'Поставьте оценку')
        self.hintLabel.setStyleSheet('color:#F0745D;font-size:13px;font-weight:700;' if value
                                     else 'color:#8A97A8;font-size:13px;font-weight:700;')
        self.errorLabel.setText('')

    def on_text_changed(self):
        length = len(self.textEdit.toPlainText())
        self.counterLabel.setText(f'{length}/{MAX_TEXT}')
        color = '#F0745D' if length > MAX_TEXT else '#8A97A8'
        self.counterLabel.setStyleSheet(f'color:{color};font-size:12px;font-weight:600;')
        self.errorLabel.setText('')

    def show_error(self, text):
        self.errorLabel.setText('Ошибка: ' + text)
        show_validation_popup(self, text)

    def show_toast(self, text):
        self.toast.setText(text)
        self.toast.setVisible(True)
        self.toastTimer.start(TOAST_MS)

    # ---------- свой отзыв: изменить / удалить ----------
    def start_edit(self):
        mine = self.my_review()
        if mine is None:
            return
        self.editing = True
        self.editing_id = mine['id']
        self.confirming = False
        self.reset_form()
        self.set_rating(mine['rating'])
        self.textEdit.setPlainText(mine['text'])
        self.photo_data = mine.get('photo_data')
        self.update_photo_preview()
        self.refresh_form()
        self.load_reviews()
        self.textEdit.setFocus()
        self.textEdit.moveCursor(QTextCursor.MoveOperation.End)

    def cancel_edit(self):
        self.editing = False
        self.editing_id = None
        self.reset_form()
        self.refresh_form()
        self.load_reviews()
        self.setFocus()

    def ask_delete(self):
        self.confirming = True
        self.load_reviews()

    def cancel_delete(self):
        self.confirming = False
        self.load_reviews()

    def delete_mine(self):
        mine = self.my_review()
        self.confirming = False
        try:
            if mine is not None:
                valid_user(self.user)
                review_rows().remove(mine)
        except DATA_ERRORS as error:
            self.show_toast('Ошибка: ' + str(error))
        else:
            self.show_toast('Отзыв удалён')
        self.reset_form()
        self.refresh_form()
        self.load_reviews()

    # ---------- отправка ----------
    def send(self):
        if self.is_guest:
            ask_login(self, 'оставить отзыв')
            return
        try:
            valid_user(self.user)
            review_rows()
            if not self.can_write:
                raise ValueError('отзыв может оставить только пользователь')
            if type(self.rating) is not int or self.rating not in range(1, 6):
                raise ValueError('поставьте оценку')
            text = self.textEdit.toPlainText().strip()
            if not text or not any(c.isalnum() for c in text):
                raise ValueError('напишите содержательный текст отзыва')
            if len(text) > MAX_TEXT:
                raise ValueError(f'не больше {MAX_TEXT} символов (сейчас {len(text)})')
            shelter = test_data.find_by_id(test_data.USERS, self.shelter_id)
            if shelter is None or shelter['role'] != 'shelter':
                raise ValueError('приют не найден')

            mine = self.my_review()
            if self.editing:
                if mine is None or mine['id'] != self.editing_id:
                    raise ValueError('отзыв уже удалён или изменился; отмените редактирование')
                mine.update(rating=self.rating, text=text, photo_data=self.photo_data)
                message = 'Отзыв обновлён'
            else:
                # если отзыв уже есть, add_review выбросит ValueError - второго отзыва не будет
                if mine is not None:
                    raise ValueError('вы уже оставили отзыв; используйте кнопку «Изменить»')
                rows = review_rows()
                rows.append({'id': max((r['id'] for r in rows), default=0) + 1,
                             'shelter_id': self.shelter_id, 'user_id': self.user['id'],
                             'rating': self.rating, 'text': text, 'photo_data': self.photo_data})
                message = 'Спасибо за отзыв!'
        except DATA_ERRORS as error:
            self.show_error(str(error))
            return

        self.editing = False
        self.confirming = False
        self.reset_form()
        self.refresh_form()
        self.load_reviews()
        self.show_toast(message)
        self.scroll.verticalScrollBar().setValue(0)


for _method in ('load_reviews', 'refresh_form', 'start_edit', 'cancel_edit',
                'ask_delete', 'cancel_delete', 'delete_mine'):
    setattr(ReviewOverlay, _method, guarded(getattr(ReviewOverlay, _method)))


if __name__ == '__main__':
    from fonts import load_fonts

    app = QApplication(sys.argv)
    load_fonts()
    qss = Path(__file__).with_name('style.qss')
    if qss.exists():
        app.setStyleSheet(app.styleSheet() + qss.read_text(encoding='utf-8'))
    # Для проверки приюта без отзывов замените 1 на 2.
    window = QMainWindow()
    window.setWindowTitle('Муртека: проверка отзывов')
    window.resize(900, 700)
    window.setCentralWidget(QLabel('Окно приложения под панелью отзывов'))
    window.show()
    show_reviews(window, test_data.USERS[2], 1)
    sys.exit(app.exec())
