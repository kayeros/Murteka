"""Подключение шрифта Nunito ко всему приложению (файлы лежат в папке fonts)."""
import os

from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import QApplication

FONT_FAMILY = 'Nunito'
FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')


def load_fonts():
    """Регистрирует все .ttf из папки fonts и делает Nunito шрифтом всех окон.

    Вызывать один раз в main.py после создания QApplication, до создания окон.
    Возвращает True, если шрифт загрузился.
    """
    loaded = 0
    if os.path.isdir(FONTS_DIR):
        for name in sorted(os.listdir(FONTS_DIR)):
            if name.lower().endswith('.ttf'):
                if QFontDatabase.addApplicationFont(os.path.join(FONTS_DIR, name)) != -1:
                    loaded += 1
    if loaded == 0:
        print('Предупреждение: шрифт Nunito не найден в папке fonts')
        return False

    app = QApplication.instance()
    font = app.font()
    font.setFamily(FONT_FAMILY)
    app.setFont(font)
    # перекрывает шрифты, заданные в .ui (Papyrus, Berlin Sans FB, Segoe UI и т.п.);
    # размеры и начертания остаются как в дизайне
    app.setStyleSheet('* { font-family: "%s"; }' % FONT_FAMILY)
    return True
