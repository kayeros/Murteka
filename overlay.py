"""Общие панели Муртеки: формы, отзывы и сообщения поверх текущего окна."""
from pathlib import Path
from PyQt6.QtCore import Qt, QEvent, QTimer, pyqtSignal
from PyQt6.QtGui import QShortcut, QKeySequence
from ux import set_host_shortcuts_enabled
from PyQt6.QtWidgets import (QWidget, QFrame, QVBoxLayout, QHBoxLayout,
                            QLabel, QPushButton, QScrollArea, QSizePolicy)


class PanelOverlay(QWidget):
    SLOT = '_form_overlay'
    closed = pyqtSignal()

    def __init__(self, host, style='', max_size=(760, 860), fit_height=False):
        super().__init__(host)
        self.host = host
        self.max_size = max_size
        self.fit_height = fit_height
        self._closed = False
        self.form = None
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setObjectName('overlayBackground')
        sheet = Path(__file__).with_name('style.qss')
        common = sheet.read_text(encoding='utf-8') if sheet.is_file() else ''
        self.setStyleSheet(common + '\nQWidget#overlayBackground { background:rgba(22,39,58,150); }'
            'QFrame#rvPanel { background:#F7F9FC; border-radius:18px; }' + style)
        self.outer = QVBoxLayout(self)
        # A small host must still cover its whole client area.
        self.outer.setSizeConstraint(QVBoxLayout.SizeConstraint.SetNoConstraint)
        self.outer.setContentsMargins(16, 16, 16, 16)
        self.outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.escape = QShortcut(QKeySequence('Esc'), self)
        self.escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.escape.activated.connect(self.escape_pressed)
        host.installEventFilter(self)
        self.setGeometry(host.rect())

    def build_panel(self):
        self.panel = QFrame()
        self.panel.setObjectName('rvPanel')
        self.panel.setMaximumSize(*self.max_size)
        self.panel.setSizePolicy(QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Maximum if self.fit_height else QSizePolicy.Policy.Expanding)
        self.root = QVBoxLayout(self.panel)
        self.root.setContentsMargins(24, 20, 24, 20)
        self.root.setSpacing(12)
        self.outer.addWidget(self.panel)
        return self.root

    def make_header(self, title, subtitle=None):
        row = QHBoxLayout()
        texts = QVBoxLayout()
        label = QLabel(title)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setStyleSheet('color:#2E659C;font-size:19px;font-weight:800;')
        texts.addWidget(label)
        if subtitle is not None:
            subtitle.setTextFormat(Qt.TextFormat.PlainText)
            subtitle.setWordWrap(True)
            texts.addWidget(subtitle)
        row.addLayout(texts, 1)
        close = QPushButton('Закрыть ×')
        close.clicked.connect(self.close_panel)
        close.setStyleSheet('color:#2E659C;background:white;border:1px solid #C4D1E1;'
                           'border-radius:8px;padding:8px;')
        row.addWidget(close)
        return row

    def eventFilter(self, obj, event):
        if getattr(self, '_closed', True):
            return False
        if obj is self.host and event.type() == QEvent.Type.Resize:
            self.setGeometry(self.host.rect())
            if hasattr(self, 'fit_panel_height'):
                QTimer.singleShot(0, self.fit_panel_height)
        elif obj is self.form and event.type() == QEvent.Type.Close:
            self.close_panel()
        return super().eventFilter(obj, event)

    def escape_pressed(self):
        # форма может сама обработать Esc (очистить поля, отменить редактирование);
        # если она вернула False - панель закрывается как раньше
        handler = getattr(self.form, 'on_escape', None)
        if handler is not None and handler():
            return
        self.close_panel()

    def close_panel(self):
        self.close()

    def closeEvent(self, event):
        if not self._closed:
            self._closed = True
            self.host.removeEventFilter(self)
            if self.form is not None:
                self.form.removeEventFilter(self)
            if getattr(self.host, self.SLOT, None) is self:
                setattr(self.host, self.SLOT, None)
                set_host_shortcuts_enabled(self.host, True)
            self.closed.emit()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.escape_pressed()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if getattr(self, 'profile', None) is not None:
            event.accept()
        elif hasattr(self, 'panel') and not self.panel.geometry().contains(event.position().toPoint()):
            self.close_panel()
        else:
            super().mousePressEvent(event)


def open_overlay(host, overlay):
    old = getattr(host, overlay.SLOT, None)
    if old is not None and old is not overlay:
        old.close_panel()
    setattr(host, overlay.SLOT, overlay)
    set_host_shortcuts_enabled(host, False)  # F5, Ctrl+F... окна не мешают клавишам панели
    overlay.show()
    overlay.raise_()
    overlay.setFocus()
    return overlay


def show_form(host, form, title='', *, max_size=(860, 950), fit_content=False,
              grow_host_to=None, on_closed=None):
    """Совместимый интерфейс для catalog, my_pets, login и shelter."""
    from navigation import Workspace
    if isinstance(host, Workspace):
        host = host.currentWidget()
    if grow_host_to and not (host.isMaximized() or host.isFullScreen()):
        host.resize(max(host.width(), grow_host_to[0]), max(host.height(), grow_host_to[1]))
    overlay = PanelOverlay(host, max_size=max_size, fit_height=fit_content)
    root = overlay.build_panel()
    root.addLayout(overlay.make_header(title or form.windowTitle()))
    form.setMinimumSize(0, 0)
    # Анкета уже прокручивает поля сама; действия остаются под анкетой.
    if getattr(form, 'embed_without_scroll', False) or isinstance(getattr(form, 'scrollArea', None), QScrollArea):
        root.addWidget(form, 1)
    else:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(form)
        if fit_content:
            scroll.setMinimumHeight(min(max_size[1] - 100, form.sizeHint().height() + 8))
        root.addWidget(scroll, 1)
    if hasattr(host, 'btnMyApplications') and host.user['role'] != 'guest':
        from navigation import update_request_count
        overlay.closed.connect(lambda: update_request_count(host))
    overlay.form = form
    form.installEventFilter(overlay)
    if on_closed is not None:
        overlay.closed.connect(on_closed)
    return open_overlay(host, overlay)
