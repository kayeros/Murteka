"""Панель поверх окна приложения (вместо отдельного окна).

Затемнённый фон + карточка по центру. Закрыть: кнопка «Закрыть», Esc или клик мимо карточки.
Наследники в build_ui() кладут содержимое в self.root (вертикальный layout карточки)
и вызывают make_header(...) для заголовка с кнопкой «Закрыть».
"""
from PyQt6.QtCore import Qt, QEvent, QPropertyAnimation, QTimer
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QSizePolicy,
                             QScrollArea, QGraphicsOpacityEffect)

FADE_MS = 160  # длительность появления / исчезновения

PANEL_STYLE = """
QWidget#rvOverlay { background: transparent; }
QFrame#rvPanel {
    background-color: #F7F9FC; border: 1px solid #DCE4EE; border-radius: 20px;
}
QFrame#rvPanel QLabel { background: transparent; border: none; }
QFrame#rvPanel QScrollArea { background: transparent; border: none; }
"""

CLOSE_BTN = ('QPushButton{background-color:#FFFFFF;color:#6B7A8C;border:1px solid #C4D1E1;border-radius:15px;'
             'padding:0 14px;font-size:13px;font-weight:700;}'
             'QPushButton:hover{background-color:#FDF3F0;color:#F0745D;border-color:#F0745D;}')


class PanelOverlay(QWidget):
    SLOT = '_review_overlay'  # атрибут окна, где хранится открытая панель (одна на слот)

    def __init__(self, host, style='', max_size=(600, 740), fit_height=False):
        super().__init__(host)
        self.host = host
        self.fit_height = fit_height  # True: высота по содержимому (небольшие сообщения)
        self.on_closed = None  # вызывается после закрытия панели
        self._closing = False
        self._anim = None
        self.max_size = max_size

        self.setObjectName('rvOverlay')
        self.setStyleSheet(PANEL_STYLE + style)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setGeometry(host.rect())
        host.installEventFilter(self)  # следим за размером окна

    def build_panel(self, center_v=False):
        """Создаёт карточку по центру; возвращает её вертикальный layout.

        center_v=True: карточка центрируется по вертикали (нужно, когда высота подгоняется под содержимое)"""
        outer = QVBoxLayout(self)
        # в маленьких окнах (например, окне входа) поля поуже
        margin = 28 if min(self.host.width(), self.host.height()) > 600 else 10
        outer.setContentsMargins(margin, margin, margin, margin)
        row = QHBoxLayout()
        self.panel = QFrame()
        self.panel.setObjectName('rvPanel')
        if not self.fit_height:
            self.panel.setMaximumSize(*self.max_size)
        if self.fit_height:
            self.panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            self.panel.setFixedWidth(max(240, min(self.max_size[0], self.host.width() - 2 * margin)))
            row.addStretch(1)
            row.addWidget(self.panel)
            row.addStretch(1)
            outer.addStretch(1)
            outer.addLayout(row)
            outer.addStretch(1)
        else:
            self.panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            row.addStretch(1)
            if center_v:
                row.addWidget(self.panel, 1000, Qt.AlignmentFlag.AlignVCenter)
            else:
                row.addWidget(self.panel, 1000)
            row.addStretch(1)
            outer.addStretch(1)
            outer.addLayout(row, 1000)
            outer.addStretch(1)

        self.root = QVBoxLayout(self.panel)
        self.root.setContentsMargins(22, 18, 22, 20)
        self.root.setSpacing(14)
        return self.root

    def make_header(self, caption_text, title_label):
        """Строка заголовка: подпись + крупный заголовок слева, кнопка «Закрыть» справа"""
        caption = QLabel(caption_text)
        caption.setStyleSheet('color:#8A97A8;font-size:11px;font-weight:700;')
        title_label.setWordWrap(True)
        title_label.setStyleSheet('color:#2E659C;font-size:26px;font-weight:800;')
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(caption)
        titles.addWidget(title_label)

        close_btn = QPushButton('Закрыть  ×')
        close_btn.setFixedHeight(30)
        close_btn.setMinimumWidth(96)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip('Закрыть (Esc)')
        close_btn.setStyleSheet(CLOSE_BTN)
        close_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close_btn.clicked.connect(self.close_panel)

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addLayout(titles, 1)
        head.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignTop)
        return head

    def make_close_row(self, caption_text):
        """Узкая шапка: подпись слева, кнопка «Закрыть» справа (заголовок есть в самой форме)"""
        caption = QLabel(caption_text)
        caption.setStyleSheet('color:#8A97A8;font-size:11px;font-weight:700;')
        close_btn = QPushButton('Закрыть  ×')
        close_btn.setFixedHeight(30)
        close_btn.setMinimumWidth(96)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip('Закрыть (Esc)')
        close_btn.setStyleSheet(CLOSE_BTN)
        close_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close_btn.clicked.connect(self.close_panel)
        row = QHBoxLayout()
        row.addWidget(caption, 1)
        row.addWidget(close_btn)
        return row

    # ---------- показ / закрытие ----------
    def open(self):
        self.setGeometry(self.host.rect())
        self.show()
        self.raise_()
        self.setFocus()
        self.fade(0.0, 1.0, self.finish_open)

    def finish_open(self):
        self.setGraphicsEffect(None)  # эффект нужен только на время анимации (с ним хуже работает ввод)

    def fade(self, start, end, on_done):
        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(start)
        self.setGraphicsEffect(effect)
        self._anim = QPropertyAnimation(effect, b'opacity', self)
        self._anim.setDuration(FADE_MS)
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.finished.connect(on_done)
        self._anim.start()

    def close_panel(self):
        """Плавно закрывает панель"""
        if self._closing:
            return
        self._closing = True
        self.fade(1.0, 0.0, self.close_now)

    def close_now(self):
        """Закрывает панель сразу, без анимации"""
        self._closing = True
        self.host.removeEventFilter(self)
        if getattr(self.host, self.SLOT, None) is self:
            setattr(self.host, self.SLOT, None)
        self.hide()
        self.deleteLater()
        self.host.setFocus()
        callback, self.on_closed = self.on_closed, None
        if callback is not None:
            callback()

    def eventFilter(self, obj, event):
        if obj is self.host and event.type() == QEvent.Type.Resize:
            self.setGeometry(self.host.rect())
        return False

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close_panel()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        # клик мимо карточки закрывает панель; клик по самой карточке ничего не делает
        if not self.panel.geometry().contains(event.position().toPoint()):
            self.close_panel()
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(24, 40, 62, 125))  # затемнение окна под панелью


def open_overlay(host, overlay):
    """Показывает панель; прежняя панель в том же слоте закрывается"""
    old = getattr(host, overlay.SLOT, None)
    if old is not None and old is not overlay:
        try:
            old.close_now()
        except RuntimeError:  # панель уже удалена Qt
            pass
    setattr(host, overlay.SLOT, overlay)
    overlay.open()
    return overlay


class FormOverlay(PanelOverlay):
    """Готовая форма-виджет (бывшее отдельное окно) внутри панели поверх окна приложения.

    fit_content=True: высота панели подгоняется под содержимое формы (без пустого места внизу);
    если форма не помещается в окно, появляется прокрутка."""

    HEADER_H = 30  # высота строки с кнопкой «Закрыть»
    BORDER = 2  # рамка панели 1px с каждой стороны (см. PANEL_STYLE)

    def __init__(self, host, form, caption, max_size=(580, 700), on_closed=None, grow_host_to=None,
                 fit_content=False):
        super().__init__(host, '', max_size)
        self.form = form
        self.on_closed = on_closed
        self.restore_size = None
        self.fit_content = fit_content
        self._fit_queued = False
        if grow_host_to is not None and not host.isMaximized():
            old = host.size()
            if old.width() < grow_host_to[0] or old.height() < grow_host_to[1]:
                self.restore_size = old
                host.resize(max(old.width(), grow_host_to[0]), max(old.height(), grow_host_to[1]))
                self.setGeometry(host.rect())

        root = self.build_panel(center_v=fit_content)
        root.addLayout(self.make_close_row(caption))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(form)
        root.addWidget(scroll, 1)
        # форма сама зовёт self.close() после действия: закрываем панель, а не окно
        form.close = lambda *args: self.close_panel()

        if fit_content:
            form.installEventFilter(self)  # форма поменяла содержимое (режим редактирования, ошибка...)
            self.fit()

    # ---------- подгонка высоты под содержимое ----------
    def queue_fit(self):
        if not self._fit_queued:
            self._fit_queued = True
            QTimer.singleShot(0, self.fit)

    def fit(self):
        self._fit_queued = False
        if not self.fit_content:
            return
        margins = self.layout().contentsMargins()  # поля вокруг панели
        inner = self.root.contentsMargins()  # поля внутри панели
        width = min(self.max_size[0], self.host.width() - margins.left() - margins.right())
        form_width = width - inner.left() - inner.right() - self.BORDER
        layout = self.form.layout()
        if layout is not None and layout.hasHeightForWidth():
            content = layout.totalHeightForWidth(form_width)
        else:
            content = self.form.sizeHint().height()
        content = max(content, self.form.minimumSizeHint().height())
        chrome = inner.top() + inner.bottom() + self.HEADER_H + self.root.spacing() + self.BORDER
        limit = max(200, min(self.max_size[1], self.host.height() - margins.top() - margins.bottom()))
        height = max(160, min(content + chrome, limit))
        if self.panel.height() != height or self.panel.maximumHeight() != height:
            self.panel.setFixedHeight(height)

    def eventFilter(self, obj, event):
        if self.fit_content:
            if obj is self.form and event.type() == QEvent.Type.LayoutRequest:
                self.queue_fit()
            elif obj is self.host and event.type() == QEvent.Type.Resize:
                self.queue_fit()
        return super().eventFilter(obj, event)

    def open(self):
        super().open()
        if self.fit_content:
            self.queue_fit()

    def close_now(self):
        restore, self.restore_size = self.restore_size, None
        if restore is not None and not self.host.isMaximized():
            self.host.resize(restore)
        super().close_now()


def show_form(host, form, caption, **kwargs):
    """Показывает форму (QWidget) панелью поверх окна host вместо отдельного окна"""
    return open_overlay(host, FormOverlay(host, form, caption, **kwargs))
