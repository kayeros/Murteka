"""Размеры основных окон в логических пикселях Qt, с учётом доступной высоты."""
import re
from PyQt6.QtCore import QEvent, QObject, QSize, Qt
from PyQt6.QtWidgets import QWidget


def scaled_style(style, factor):
    if factor == 1:
        return style
    return re.sub(r'(?<![\d.])(\d+)px', lambda m: f'{round(int(m[1])*factor)}px', style)


def set_scaled_style(widget, style, factor):
    widget._base_style = style
    widget._last_style = scaled_style(style, factor)
    widget.setStyleSheet(widget._last_style)


class WindowScale(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.base = window.styleSheet()
        window.ui_scale = 1.0
        window.installEventFilter(self)

    def eventFilter(self, window, event):
        if event.type() == QEvent.Type.Resize:
            size = event.size()
            # Шаги уменьшают число пересчётов при перетаскивании края окна.
            steps = min((size.width()-1200)//100, (size.height()-790)//45)
            factor = 1 + max(0, min(6, steps)) * .05
            if factor != window.ui_scale:
                window.ui_scale = factor
                self.apply(window, factor)
        return False

    def apply(self, window, factor):
        px = lambda n: round(n * factor)
        window.sidebarFrame.setFixedWidth(px(260))
        window.header.setFixedHeight(72)
        if hasattr(window, 'countLabel'):
            window.countLabel.setFixedHeight(px(26))
        if hasattr(window, 'profileWidget'):
            window.contentWidget.setMaximumWidth(px(window.CONTENT_MAX_WIDTH))
            window.pic.setFixedSize(px(144), px(144))
            window.pic.setScaledContents(True)
            window.profileWidget.setMaximumHeight(px(window.EDIT_HEIGHT if window.profileStack.currentIndex()
                                                     else window.VIEW_HEIGHT))
            for btn, height in ((window.editProfileBtn, 34), (window.changeLogoBtn, 32)):
                btn.setFixedSize(px(194), px(height))
        window.setStyleSheet(scaled_style(self.base, factor))
        for widget in window.centralwidget.findChildren(QWidget):
            style = widget.styleSheet()
            if 'font-size' in style or widget.parentWidget() is window.header.parentWidget():
                if not style:
                    continue
                if style == getattr(widget, '_last_style', None):
                    style = widget._base_style
                set_scaled_style(widget, style, factor)
        if hasattr(window, 'resize_content'):
            window.resize_content()


def resize_pet_rows(table, factor, shelter_column=None):
    side = round(100 * factor)
    table.verticalHeader().setDefaultSectionSize(round(118 * factor))
    for row in range(table.rowCount()):
        if shelter_column is not None:
            cell = table.cellWidget(row, shelter_column)
            if cell is not None:
                size = round(48 * factor)
                pixmap = cell.picture.pixmap()
                cell.picture.setFixedSize(pixmap.size().scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio)
                                          if not pixmap.isNull() else QSize(size, size))
        label = table.cellWidget(row, 0)
        if label is not None and hasattr(label, 'original'):
            label.setPixmap(label.original.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio,
                                                  Qt.TransformationMode.SmoothTransformation))
