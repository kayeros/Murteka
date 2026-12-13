"""Общие горячие клавиши и курсоры Муртеки.

Что здесь есть:
  * hand(...)         - курсор-«рука» над фото;
  * clickable(...)    - фото, по клику на которое вызывается функция (смена фото);
  * add_shortcut(...) - горячая клавиша, которая работает только внутри своего окна
                        (а не поверх открытой панели-карточки);
  * EnterFlow         - «Enter фиксирует поле, второй Enter переходит к следующему»;
  * DoubleEnter       - «Enter два раза подряд» (отправить, открыть карточку);
  * ArrowsForList     - стрелки вверх/вниз в поле поиска двигают строку списка.
"""
from PyQt6.QtCore import Qt, QObject, QEvent, QTimer
from PyQt6.QtGui import QShortcut, QKeySequence
from PyQt6.QtWidgets import QLineEdit, QAbstractItemView, QAbstractButton, QComboBox

ENTER_KEYS = (Qt.Key.Key_Return, Qt.Key.Key_Enter)


# ---------- курсор над фото ----------
def hand(*widgets):
    """Курсор-рука над фото (чтобы было понятно, что на него можно нажать)."""
    for widget in widgets:
        if widget is not None:
            widget.setCursor(Qt.CursorShape.PointingHandCursor)


class _ClickFilter(QObject):
    def __init__(self, widget, callback):
        super().__init__(widget)
        self.callback = callback
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            if obj.rect().contains(event.position().toPoint()):
                self.callback()
        return False


def clickable(widget, callback, tooltip=None):
    """Фото становится кнопкой: рука при наведении и вызов callback по клику."""
    hand(widget)
    if tooltip:
        widget.setToolTip(tooltip)
    widget._click_filter = _ClickFilter(widget, callback)


# ---------- горячие клавиши ----------
def add_shortcut(owner, keys, callback, context=Qt.ShortcutContext.WidgetWithChildrenShortcut):
    """Горячая клавиша (или несколько, через запятую / списком).

    owner - виджет, внутри которого клавиша работает. Для главных окон передаём
    centralWidget(): панели-карточки поверх окна лежат не внутри него, поэтому
    F5 / Ctrl+S окна не срабатывают, пока открыта карточка.
    """
    if isinstance(keys, str):
        keys = [k.strip() for k in keys.split(',')]
    result = []
    for key in keys:
        sc = QShortcut(QKeySequence(key), owner)
        sc.setContext(context)
        sc.activated.connect(callback)
        result.append(sc)
    return result


def focus_search(edit):
    """Ctrl+F: курсор в поле поиска, текст выделен"""
    edit.setFocus()
    edit.selectAll()


# ---------- Enter: зафиксировать поле, второй Enter - дальше ----------
def _set_fixed(widget, value):
    widget.setProperty('fixed', 'true' if value else 'false')
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class EnterFlow(QObject):
    """Первый Enter подсвечивает поле как «зафиксированное», второй - переводит
    фокус на следующее поле. На последнем поле второй Enter вызывает on_last
    (например, «Войти»). Если после первого Enter что-то набрать, фиксация снимается.
    """

    def __init__(self, fields, on_last=None, parent=None):
        super().__init__(parent or fields[0])
        self.fields = list(fields)
        self.on_last = on_last
        self.fixed = set()
        for field in self.fields:
            if isinstance(field, QLineEdit):
                field.installEventFilter(self)

    def reset(self):
        for field in list(self.fixed):
            _set_fixed(field, False)
        self.fixed.clear()

    def eventFilter(self, obj, event):
        if event.type() != QEvent.Type.KeyPress or not isinstance(obj, QLineEdit):
            return False
        if obj.isReadOnly():
            return False
        key = event.key()
        if key in ENTER_KEYS:
            if obj not in self.fixed:
                self.fixed.add(obj)
                _set_fixed(obj, True)
            else:
                self.fixed.discard(obj)
                _set_fixed(obj, False)
                index = self.fields.index(obj)
                if index + 1 < len(self.fields):
                    nxt = self.fields[index + 1]
                    nxt.setFocus()
                    if isinstance(nxt, QLineEdit):
                        nxt.selectAll()
                elif self.on_last is not None:
                    self.on_last()
            return True
        # любая правка после фиксации снимает её (модификаторы и Esc не считаются)
        if obj in self.fixed and key not in (Qt.Key.Key_Escape, Qt.Key.Key_Shift, Qt.Key.Key_Control,
                                              Qt.Key.Key_Alt, Qt.Key.Key_Meta, Qt.Key.Key_Tab,
                                              Qt.Key.Key_Backtab):
            self.fixed.discard(obj)
            _set_fixed(obj, False)
        return False


# ---------- Enter два раза подряд ----------
class DoubleEnter(QObject):
    """Первый Enter - on_first (подсказка), второй в течение timeout мс - action."""

    def __init__(self, owner, action, on_first=None, on_cancel=None, timeout=2500,
                 context=Qt.ShortcutContext.WidgetWithChildrenShortcut):
        super().__init__(owner)
        self.action, self.on_first, self.on_cancel = action, on_first, on_cancel
        self.armed = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(timeout)
        self.timer.timeout.connect(self.disarm)
        add_shortcut(owner, ['Return', 'Enter'], self.pressed, context)

    def pressed(self):
        if self.armed:
            self.armed = False
            self.timer.stop()
            self.action()
        else:
            self.armed = True
            self.timer.start()
            if self.on_first is not None:
                self.on_first()

    def disarm(self):
        if self.armed:
            self.armed = False
            if self.on_cancel is not None:
                self.on_cancel()


# ---------- стрелки в поле поиска двигают список ----------
class ArrowsForList(QObject):
    def __init__(self, edit, list_widget):
        super().__init__(edit)
        self.list_widget = list_widget
        edit.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            lw = self.list_widget
            if lw.count():
                step = -1 if event.key() == Qt.Key.Key_Up else 1
                lw.setCurrentRow(max(0, min(lw.count() - 1, lw.currentRow() + step)))
            return True
        return False


# ---------- горячие клавиши главных окон ----------
def add_host_shortcut(window, keys, callback):
    """Горячая клавиша главного окна: работает в любом месте окна, не зависит от того,
    куда сейчас смотрит фокус. Пока поверх окна открыта панель (карточка, заявка),
    такие клавиши выключаются (см. overlay.open_overlay), чтобы не мешать клавишам панели."""
    shortcuts = add_shortcut(window, keys, callback, Qt.ShortcutContext.WindowShortcut)
    if not hasattr(window, '_host_shortcuts'):
        window._host_shortcuts = []
    window._host_shortcuts.extend(shortcuts)
    return shortcuts


def set_host_shortcuts_enabled(window, enabled):
    for shortcut in getattr(window, '_host_shortcuts', []):
        shortcut.setEnabled(enabled)


# ---------- курсор-рука над всеми кнопками ----------
class _HandCursorFilter(QObject):
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show and isinstance(obj, (QAbstractButton, QComboBox)):
            obj.setCursor(Qt.CursorShape.PointingHandCursor)
        return False


def install_hand_cursor(app):
    """Рука над любой кнопкой, галочкой, переключателем и выпадающим списком во всех окнах"""
    app._hand_filter = _HandCursorFilter(app)
    app.installEventFilter(app._hand_filter)
