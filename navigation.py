"""Переходы по боковому меню между окнами приложения.

Подключение: в __init__ окна после загрузки .ui вызвать setup_navigation(self).
Окну нужен атрибут self.user (задаётся ДО вызова setup_navigation).
"""
import online
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QStackedWidget, QApplication, QPushButton, QLabel, QHBoxLayout, QVBoxLayout, QWidget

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
    window.setMinimumHeight(650)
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


def show_centered(window, previous=None):
    """При смене формы сохраняем монитор и режим, но у каждой формы свой размер."""
    screen = previous.screen() if previous is not None else window.screen()
    window.setScreen(screen)
    window.ensurePolished()
    window.layout().activate()
    window.winId()  # создаём системную рамку до расчёта позиции
    area = screen.availableGeometry()
    margins = window.windowHandle().frameMargins()
    window.resize(window.size().boundedTo(area.marginsRemoved(margins).size()))
    frame = window.frameGeometry()
    frame.moveCenter(area.center())
    window.move(max(area.left(), frame.left()), max(area.top(), frame.top()))
    if previous is not None and previous.isFullScreen():
        window.showFullScreen()
    elif previous is not None and previous.isMaximized():
        window.showMaximized()
    else:
        window.show()


class Workspace(QStackedWidget):
    """Одно системное окно на сеанс. Страницы создаются при первом посещении."""
    def __init__(self, catalog):
        super().__init__()
        self.pages = {}
        self.resize(catalog.size())
        self.setMinimumSize(1000, 650)
        self.display(catalog)

    def display(self, page):
        key = 'favorites' if getattr(page, 'favorites_only', False) else type(page)
        previous = self.pages.get(key)
        if previous is not page:
            self.addWidget(page)
            self.pages[key] = page
            page.menu_buttons = [b for b in page.sidebarFrame.findChildren(QPushButton) if b.isCheckable()]
            page.active_menu_button = next((b for b in page.menu_buttons if b.isChecked()), None)
        for button in page.menu_buttons:
            button.setChecked(button is page.active_menu_button)
        self.setCurrentWidget(page)
        self.setWindowTitle(page.windowTitle())
        if previous is not None and previous is not page:
            self.removeWidget(previous)
            previous.deleteLater()


def swap_window(old, new):
    host = old.window()
    if isinstance(host, Workspace):
        host.display(new)
        return

    # Для самостоятельно открытых форм сохраняем положение и режим окна.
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


def add_favorites_button(window):
    from catalog import favorite_icon
    window.btnFavorites = QPushButton('Избранное')
    window.btnFavorites.setCheckable(True)
    window.btnFavorites.setIcon(favorite_icon())
    window.verticalLayout.insertWidget(window.verticalLayout.indexOf(window.btnMyApplications)+1,
                                       window.btnFavorites)
    window.btnFavorites.clicked.connect(lambda: go(window, 'btnFavorites'))


def apply_role_menu(window):
    """Показывает разделы выбранной роли."""
    if window.user['role'] == 'guest':
        # гость видит только «Главная» и «Приюты»; вместо «Выйти» - «Войти»
        for name in ('btnMyPets', 'btnMyApplications', 'btnRequests', 'btnStats'):
            btn = getattr(window, name, None)
            if btn is not None:
                btn.setVisible(False)
        logout_btn = getattr(window, 'logoutBtn', None)
        if logout_btn is not None:
            logout_btn.setText('Войти')
        if window.user.get('offline'):
            window.statusBar().showMessage('Нет связи с сервером  ·  Только просмотр  ·  Данные на '+window.user['cached_at'])
            if online.session and online.session.saved and logout_btn is not None:
                logout_btn.setText('Выйти')
            if 'favorites' in window.user:
                add_favorites_button(window)
        return
    is_shelter = window.user['role'] == 'shelter'
    hidden = ('btnMyApplications',) if is_shelter else ('btnMyPets', 'btnRequests')
    if not is_shelter:
        add_favorites_button(window)
        stats_btn = getattr(window, 'btnStats', None)
        if stats_btn is not None:
            stats_btn.setText('Профиль')
    for name in hidden:
        btn = getattr(window, name, None)
        if btn is not None:
            btn.setVisible(False)


    update_request_count(window)


def update_request_count(window):
    from applications import records
    shelter = window.user['role'] == 'shelter'
    button = window.btnRequests if shelter else window.btnMyApplications
    count = sum(r['status'] == 'ожидает' for _, r, _ in records(window.user))
    title = 'Входящие' if shelter else 'Мои заявки'
    button.setText(f'{title}  ·  {count}' if count else title)
    button.setToolTip(f'На рассмотрении: {count}')
    button.setVisible(True)


def prepare_header(window):
    # В списках заголовок и действия занимают всю ширину над поиском.
    if hasattr(window, 'gridLayout_3') and hasattr(window, 'petsTable'):
        row = window.horizontalLayout_6
        window.gridLayout_3.removeItem(row)
        window.gridLayout_3.addLayout(row, 0, 0, 1, 2)
    else:
        window.verticalLayout_7.setContentsMargins(9, 10, 9, 8)
        window.verticalLayout_7.removeWidget(window.header)
        row = QHBoxLayout()
        row.addWidget(window.header)
        window.verticalLayout_7.insertLayout(0, row)
    window.header.setStyleSheet('padding:0;')
    window.header.setFixedHeight(72)
    if hasattr(window, 'petsTable') or hasattr(window, 'sheltersList'):
        window.countLabel = QLabel()
        window.countLabel.setFixedHeight(26)
        window.countLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        window.countLabel.setStyleSheet('background:#E4EEFA;color:#255B91;border-radius:10px;padding:3px 9px;')
        row.addWidget(window.countLabel)
    row.addStretch()
    window.headerActions = QHBoxLayout()
    row.addLayout(window.headerActions)
    window.headerTools = QHBoxLayout()
    row.addLayout(window.headerTools)
    bar = window.statusBar()
    bar.hide()
    bar.setSizeGripEnabled(False)
    bar.messageChanged.connect(lambda text: bar.setVisible(bool(text)))


def setup_navigation(window):
    """Подключает кнопки бокового меню и кнопку «Выйти» (если они есть в окне)."""
    unify_layout(window)
    prepare_header(window)
    apply_role_menu(window)
    from inbox import install_tools
    install_tools(window)
    if online.session and window.user['role'] != 'guest' and not window.user.get('offline'):
        from feedback import install_feedback
        install_feedback(window, online.session)
    from sizing import WindowScale
    window.scaling = WindowScale(window)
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
    """Переключает раздел и обновляет его данные."""
    # импорты внутри функции: окна импортируют этот модуль, иначе будет циклический импорт
    from catalog import CatalogWindow
    from shelters_cat import SheltersWindow
    from my_pets import MyPetsWindow
    from shelter import ShelterWindow
    from applications import ApplicationsWindow

    host = window.window()
    pages = host.pages if isinstance(host, Workspace) else {}
    if button_name == 'btnFavorites':
        if not hasattr(window, 'btnFavorites'):
            return
        if isinstance(host, Workspace):
            catalog = pages.get('favorites')
            if catalog is None:
                catalog = CatalogWindow(window.user, favorites_only=True)
            window.btnFavorites.setChecked(window is catalog)
        else:
            catalog = window if isinstance(window, CatalogWindow) else CatalogWindow(window.user)
        catalog.btnCatalog.setChecked(False)
        catalog.favorites.setChecked(True)
        catalog.reset_filters()
        if catalog is not window:
            refresh_menu(catalog)
            swap_window(window, catalog)
        return
    if button_name == 'btnCatalog':
        target = CatalogWindow
    elif button_name == 'btnShelters':
        target = SheltersWindow
    elif button_name == 'btnMyPets':
        target = MyPetsWindow
    elif button_name in ('btnMyApplications', 'btnRequests'):
        target = ApplicationsWindow
    else:
        target = ShelterWindow

    if isinstance(window, target) and not getattr(window, 'favorites_only', False):
        # «Главная» из каталога, отфильтрованного по приюту, возвращает полный список
        if button_name == 'btnCatalog' and (window.shelter_filter is not None or window.favorites.isChecked()):
            window.favorites.setChecked(False)
            window.reset_filters()
        btn = getattr(window, button_name, None)
        if btn is not None and btn.isCheckable():
            btn.setChecked(True)
        return

    # «Питомцы» есть только у приюта; гостю закрыты и «Питомцы», и кабинет/заявки
    if target is MyPetsWindow and window.user['role'] != 'shelter':
        return
    if target in (ShelterWindow, ApplicationsWindow) and window.user['role'] == 'guest':
        return

    new_window = pages.get(target)
    if new_window is None:
        new_window = target(window.user)
    else:
        refresh_menu(new_window)
        if target is CatalogWindow:
            new_window.btnCatalog.setChecked(True)
            new_window.favorites.setChecked(False)
            new_window.reset_filters()
        elif target is ApplicationsWindow:
            new_window.load_all()
        elif target is MyPetsWindow:
            new_window.load_pets()
        elif target is SheltersWindow:
            new_window.load_shelters(new_window.searchEdit.text().strip().lower())
        else:
            new_window.refresh_summary()
    swap_window(window, new_window)


def refresh_menu(page):
    page.shelterNameLabel.setText(page.user['name'])
    if page.user['role'] != 'guest':
        update_request_count(page)
        page.refresh_chat()
    if hasattr(page, 'btnFavorites') and not hasattr(page, 'favorites'):
        page.btnFavorites.setChecked(False)


def logout(window):
    """Выход: закрывает все окна и открывает окно входа."""
    from login import LoginWindow

    if online.session:
        try:
            online.session.logout()
        except (OSError,ValueError) as exc:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(window, 'Не удалось выйти', str(exc))
            return
    login_window = LoginWindow()
    show_centered(login_window, window)
    _keep(login_window)
    for w in QApplication.topLevelWidgets():
        if w is not login_window and w.isVisible():
            _keep(w)
            w.close()
