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

from PyQt6.QtCore import Qt, QEvent, QTimer
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
                             QScrollArea, QPlainTextEdit, QPushButton, QProgressBar, QSizePolicy,
                             )

from overlay import PanelOverlay, open_overlay
import test_data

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
    return open_overlay(host, ReviewOverlay(host, user, shelter_id))


class ReviewOverlay(PanelOverlay):
    def __init__(self, host, user, shelter_id):
        super().__init__(host, STYLE)
        self.user = user
        self.shelter_id = shelter_id
        self.rating = 0  # выбранная оценка в форме (0 - ещё не выбрана)
        self.starButtons = []
        self.can_write = user['role'] == 'user'  # приют свои отзывы только читает
        self.editing = False  # правим свой отзыв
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
        if obj in self.starButtons:
            # звёзды подсвечиваются под курсором, как при выборе оценки
            if kind == QEvent.Type.Enter:
                self.show_stars(self.starButtons.index(obj) + 1)
            elif kind == QEvent.Type.Leave:
                self.show_stars(self.rating)
            return False
        return super().eventFilter(obj, event)

    # ---------- сборка панели ----------
    def build_ui(self):
        root = self.build_panel()

        # заголовок и кнопка «Закрыть»
        self.shelterLabel = QLabel()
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
        text.setWordWrap(True)
        text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        text.setStyleSheet('color:#3A4A5C;font-size:14px;')

        layout.addLayout(top)
        layout.addWidget(text)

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
        return test_data.find_user_review(self.shelter_id, self.user['id'])

    def load_reviews(self):
        shelter = test_data.find_by_id(test_data.USERS, self.shelter_id)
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
        self.set_rating(0)
        self.errorLabel.setText('')

    def show_stars(self, value):
        for n, button in enumerate(self.starButtons, start=1):
            button.setText('★' if n <= value else '☆')

    def set_rating(self, value):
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
        self.confirming = False
        self.reset_form()
        self.set_rating(mine['rating'])
        self.textEdit.setPlainText(mine['text'])
        self.refresh_form()
        self.load_reviews()
        self.textEdit.setFocus()
        self.textEdit.moveCursor(QTextCursor.MoveOperation.End)

    def cancel_edit(self):
        self.editing = False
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
                test_data.delete_review(mine['id'])
        except ValueError as error:
            self.show_toast('Ошибка: ' + str(error))
        else:
            self.show_toast('Отзыв удалён')
        self.reset_form()
        self.refresh_form()
        self.load_reviews()

    # ---------- отправка ----------
    def send(self):
        try:
            if not self.can_write:
                raise ValueError('отзыв может оставить только пользователь')
            if self.rating == 0:
                raise ValueError('поставьте оценку')
            text = self.textEdit.toPlainText().strip()
            if not text:
                raise ValueError('напишите текст отзыва')
            if len(text) > MAX_TEXT:
                raise ValueError(f'не больше {MAX_TEXT} символов (сейчас {len(text)})')
            shelter = test_data.find_by_id(test_data.USERS, self.shelter_id)
            if shelter is None or shelter['role'] != 'shelter':
                raise ValueError('приют не найден')

            mine = self.my_review()
            if self.editing and mine is not None:
                test_data.update_review(mine['id'], self.rating, text)
                message = 'Отзыв обновлён'
            else:
                # если отзыв уже есть, add_review выбросит ValueError - второго отзыва не будет
                test_data.add_review(self.shelter_id, self.user['id'], self.rating, text)
                message = 'Спасибо за отзыв!'
        except ValueError as error:
            self.show_error(str(error))
            return

        self.editing = False
        self.confirming = False
        self.reset_form()
        self.refresh_form()
        self.load_reviews()
        self.show_toast(message)
        self.scroll.verticalScrollBar().setValue(0)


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
