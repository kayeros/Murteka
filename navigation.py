"""Переходы по боковому меню между окнами приложения.

Подключение: в __init__ окна после загрузки .ui вызвать setup_navigation(self).
Окну нужен атрибут self.user (задаётся ДО вызова setup_navigation).
"""
from PyQt6.QtWidgets import QApplication

# окна, на которые уже ушли, держим в списке, чтобы Python не удалил их посреди обработки клика
_alive = []


def _keep(window):
    _alive.append(window)
    del _alive[:-10]


def swap_window(old, new):
    """Показывает new на месте old: то же положение, размер и состояние окна. old закрывается.

    Так переход между разделами выглядит как смена страницы в одном окне,
    а не как появление нового окна.
    """
    if old.isMaximized():
        new.showMaximized()
    elif old.isFullScreen():
        new.showFullScreen()
    else:
        new.resize(old.size())
        new.move(old.pos())
        new.show()
    _keep(new)
    _keep(old)
    old.close()


def apply_role_menu(window):
    """Показывает в боковом меню только пункты, доступные роли пользователя.

    Приют: «Питомцы», «Входящие заявки», «Кабинет приюта» (без «Мои заявки»).
    Пользователь: «Мои заявки» и «Профиль» (без «Питомцы» и «Входящие заявки»).
    Нужно во всех окнах: в .ui-файлах присутствуют все кнопки сразу.
    """
    is_shelter = window.user['role'] == 'shelter'
    hidden = ('btnMyApplications',) if is_shelter else ('btnMyPets', 'btnRequests')
    if not is_shelter:
        # у обычного пользователя вместо «Кабинета приюта» - его «Профиль» (то же окно)
        stats_btn = getattr(window, 'btnStats', None)
        if stats_btn is not None:
            stats_btn.setText('Профиль')
    for name in hidden:
        btn = getattr(window, name, None)
        if btn is not None:
            btn.setVisible(False)


def setup_navigation(window):
    """Подключает кнопки бокового меню и кнопку «Выйти» (если они есть в окне)."""
    apply_role_menu(window)
    for name in ('btnCatalog', 'btnShelters', 'btnMyPets',
                 'btnMyApplications', 'btnRequests', 'btnStats'):
        btn = getattr(window, name, None)
        if btn is not None:
            btn.clicked.connect(lambda checked=False, n=name: go(window, n))
    logout_btn = getattr(window, 'logoutBtn', None)
    if logout_btn is not None:
        logout_btn.clicked.connect(lambda checked=False: logout(window))


def go(window, button_name):
    """Открывает окно, соответствующее кнопке меню, и закрывает текущее."""
    # импорты внутри функции: окна импортируют этот модуль, иначе будет циклический импорт
    from catalog import CatalogWindow
    from shelters_cat import SheltersWindow
    from my_pets import MyPetsWindow
    from shelter import ShelterWindow

    if button_name == 'btnCatalog':
        target = CatalogWindow
    elif button_name == 'btnShelters':
        target = SheltersWindow
    elif button_name == 'btnMyPets':
        target = MyPetsWindow
    else:  # «Мои заявки», «Входящие заявки», «Кабинет приюта» - это одно окно
        target = ShelterWindow

    # кнопка меню checkable: повторный клик по текущему разделу не должен снимать подсветку
    if isinstance(window, target):
        # кабинет и входящие заявки - одно окно: просто переключаем раздел внутри него
        if hasattr(window, 'set_active_menu') and button_name in ('btnStats', 'btnRequests', 'btnMyApplications'):
            if button_name in ('btnRequests', 'btnMyApplications'):
                window.show_requests()
            else:
                window.set_active_menu('btnStats')
            return
        # «Главная» из каталога, отфильтрованного по приюту, возвращает полный список
        if button_name == 'btnCatalog' and getattr(window, 'shelter_filter', None) is not None:
            window.reset_shelter_filter()
        btn = getattr(window, button_name, None)
        if btn is not None and btn.isCheckable():
            btn.setChecked(not btn.isChecked())
        return

    # «Питомцы» есть только у приюта
    if target is MyPetsWindow and window.user['role'] != 'shelter':
        return

    new_window = target(window.user)
    if button_name in ('btnRequests', 'btnMyApplications') and hasattr(new_window, 'show_requests'):
        new_window.show_requests()
    swap_window(window, new_window)


def logout(window):
    """Выход: закрывает все окна и открывает окно входа."""
    from login import LoginWindow

    login_window = LoginWindow()
    login_window.show()
    _keep(login_window)
    for w in QApplication.topLevelWidgets():
        if w is not login_window and w.isVisible():
            _keep(w)
            w.close()
