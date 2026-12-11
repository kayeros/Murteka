"""Переходы по боковому меню между окнами приложения.

Подключение: в __init__ окна после загрузки .ui вызвать setup_navigation(self).
Окну нужен атрибут self.user (задаётся ДО вызова setup_navigation).
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget

# окна, на которые уже ушли, держим в списке, чтобы Python не удалил их посреди обработки клика
_alive = []


def _keep(window):
    _alive.append(window)
    del _alive[:-10]


# одинаковые отступы во всех окнах, чтобы при переходах ничего не «прыгало»
_ROOT_MARGINS = (6, 6, 6, 6)
_SPACING = 6
_QWIDGETSIZE_MAX = 16777215


def _wrap(parent, margins):
    """Если внутри parent контент лежит «вручную» (с фиксированной геометрией из .ui),
    кладёт его в layout, чтобы он растягивался вместе с окном."""
    if parent is None or parent.layout() is not None:
        return
    # uic переименовывает одинаковые имена (layoutWidget1, ...), поэтому ищем по родителю
    kids = [c for c in parent.children() if isinstance(c, QWidget)]
    if len(kids) != 1:
        return
    inner = kids[0]
    lay = QVBoxLayout(parent)
    lay.setContentsMargins(*margins)
    lay.setSpacing(0)
    lay.addWidget(inner)


def fit_shelter_name(window):
    """Длинное название приюта («Приют «Пушистое сердце»») в карточке профиля
    переносится на следующую строку, а не обрезается."""
    card = getattr(window, 'profileCard', None)
    label = getattr(window, 'shelterNameLabel', None)
    if card is None or label is None:
        return
    _wrap(card, (0, 0, 0, 0))  # карточка растягивается по ширине меню, а не держит фикс. 231 px
    card.setMinimumHeight(115)  # место под две строки названия и кнопку «Выйти»
    card.setMaximumHeight(_QWIDGETSIZE_MAX)
    label.setWordWrap(True)


def unify_layout(window):
    """Приводит раскладку всех окон к одному виду: боковое меню и контент занимают
    одинаковое место, окно ничем не отличается от соседнего при смене раздела."""
    central = getattr(window, 'centralwidget', None)
    if central is None:
        return
    sidebar = getattr(window, 'sidebarFrame', None)
    if sidebar is not None:
        sidebar.setFixedWidth(260)
        sidebar.setMinimumHeight(220)
        sidebar.setMaximumHeight(_QWIDGETSIZE_MAX)
        _wrap(sidebar, (10, 11, 9, 8))
    fit_shelter_name(window)
    content = getattr(window, 'contentWidget_2', None)
    _wrap(content, (0, 10, 9, 9))

    if central.layout() is not None:
        return  # корневой layout уже есть (его вешает само окно)
    root = QHBoxLayout(central)
    root.setContentsMargins(*_ROOT_MARGINS)
    root.setSpacing(_SPACING)
    kids = [c for c in central.children() if isinstance(c, QWidget)]
    outer = kids[0] if len(kids) == 1 and kids[0].layout() is not None else None
    if outer is not None:
        # sidebar + контент уже лежат в horizontalLayout_2 внутри layoutWidget
        inner_layout = outer.layout()
        if inner_layout is not None:
            inner_layout.setContentsMargins(0, 0, 0, 0)
            inner_layout.setSpacing(_SPACING)
        root.addWidget(outer)
    else:
        # окно «О приютах»: боковое меню и контент лежат отдельно
        content = getattr(window, 'contentWidget', None)
        if sidebar is not None:
            root.addWidget(sidebar)
        if content is not None:
            root.addWidget(content, 1)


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

    Приют: «Питомцы» и «Кабинет приюта» (заявки - вкладки внутри кабинета).
    Пользователь: «Мои заявки» и «Профиль» (без «Питомцы»).
    «Входящие заявки» скрыты у всех: это то же окно, что и кабинет.
    Нужно во всех окнах: в .ui-файлах присутствуют все кнопки сразу.
    """
    is_shelter = window.user['role'] == 'shelter'
    hidden = ('btnMyApplications', 'btnRequests') if is_shelter else ('btnMyPets', 'btnRequests')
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
    unify_layout(window)
    apply_role_menu(window)
    for name in ('btnCatalog', 'btnShelters', 'btnMyPets',
                 'btnMyApplications', 'btnRequests', 'btnStats'):
        btn = getattr(window, name, None)
        if btn is not None:
            btn.clicked.connect(lambda checked=False, n=name: go(window, n))
    # рука над пунктами меню ставится явно: «на лету» (при показе окна) она
    # срабатывала не везде, например над «Кабинетом приюта»
    for name in ('btnCatalog', 'btnShelters', 'btnMyPets', 'btnMyApplications',
                 'btnRequests', 'btnStats', 'logoutBtn'):
        btn = getattr(window, name, None)
        if btn is not None:
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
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
