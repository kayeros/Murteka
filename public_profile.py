"""Просмотр общедоступной информации без выхода из текущего раздела."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton,
                             QScrollArea, QSizePolicy, QVBoxLayout, QWidget, QStackedWidget)

import test_data as data
from ux import clickable


def profile_links(person, *widgets):
    if not person or person.get('role') not in ('user', 'shelter'):
        return
    for widget in widgets:
        if isinstance(widget, QPushButton):
            widget.clicked.connect(lambda checked=False, w=widget: show_profile(w, person['id']))
        else:
            clickable(widget, lambda w=widget: show_profile(w, person['id']), 'Посмотреть профиль')


def show_profile(source, uid):
    person = data.find_by_id(data.USERS, uid)
    if person is None:
        return
    from overlay import PanelOverlay
    host = source
    while host.parentWidget() and not isinstance(host, PanelOverlay):
        host = host.parentWidget()
    if person['role'] == 'user' and person.get('public_about') is not True:
        import online
        if not online.session or 'login' in person:
            person = dict(person, about='')
    profile = PublicProfile(person)
    page = host.host if isinstance(host, PanelOverlay) else host.currentWidget() if isinstance(host, QStackedWidget) else host
    viewer = getattr(page, 'user', {})
    if isinstance(host, PanelOverlay):
        # Keep the draft, scroll position and current conversation intact.
        host.panel.hide()
        host.outer.addWidget(profile)
        host.profile = profile
        host.escape.setEnabled(False)

        def restore():
            host.outer.removeWidget(profile)
            host.profile = None
            host.panel.show()
            host.escape.setEnabled(True)
            host.setFocus()
    elif isinstance(host, QStackedWidget):
        profile.source_page = host.currentWidget()
        profile.setMaximumSize(16777215, 16777215)
        profile.layout().setAlignment(Qt.AlignmentFlag.AlignTop)
        host.addWidget(profile)
        host.setCurrentWidget(profile)
        host.setWindowTitle(profile.windowTitle())

        def restore():
            host.setCurrentWidget(profile.source_page)
            host.setWindowTitle(profile.source_page.windowTitle())
            host.removeWidget(profile)
    else:
        # Standalone previews without a Workspace.
        profile.setParent(host)
        profile.setGeometry(host.rect())
        def restore():
            host.setFocus()

    def back():
        profile.hide()
        restore()
        profile.deleteLater()

    from messages import can_chat, open_chat, ChatPanel
    if viewer.get('role') == 'user' and person['role'] == 'user' and can_chat(viewer, uid):
        def write():
            back()
            if isinstance(host, PanelOverlay) and isinstance(host.form, ChatPanel):
                host.form.choose(uid)
            else:
                open_chat(page, uid)
        profile.write.clicked.connect(write)
        profile.write.show()

    from ux import add_shortcut
    profile.back.clicked.connect(back)
    add_shortcut(profile, 'Esc', back)
    profile.show()
    profile.raise_()
    profile.back.setFocus()
    return profile


def caption(text, size=14, bold=False, color='#365570'):
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setText(text)
    label.setWordWrap(True)
    label.setStyleSheet(f'background:transparent;border:none;color:{color};font-size:{size}px;'
                        f'font-weight:{800 if bold else 500};padding:0;')
    return label


class PublicProfile(QWidget):
    def __init__(self, person):
        from messages import avatar
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setObjectName('publicProfile')
        shelter = person['role'] == 'shelter'
        title = 'Профиль приюта' if shelter else 'Профиль пользователя'
        self.setWindowTitle('Муртека · ' + title)
        self.setStyleSheet("""
            QWidget#publicProfile {background:#F7F9FC; border-radius:18px;}
            QScrollArea#publicPetsScroll, QWidget#publicPetsViewport {background:#F7F9FC;border:0;}
            QWidget#publicPetsFeed {background:#F7F9FC;}
            QFrame#publicPetRow {background:white;border:1px solid #D9E5F3;border-radius:10px;}
            QFrame#identity {background:white;border:1px solid #D9E5F3;border-radius:14px;}
            QLabel#avatar {background:#E7F1FF;color:#2E659C;border-radius:18px;font-size:38px;font-weight:800;}
            QPushButton#backProfile {background:white;color:#2E659C;font-size:14px;font-weight:700;
                padding:8px 16px;border:1px solid #C4D1E1;border-radius:9px;}
            QPushButton#backProfile:hover {background:#E7F1FF;}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(24,20,24,24)
        root.setSpacing(16)
        header = QHBoxLayout()
        self.back = QPushButton('Назад')
        self.back.setObjectName('backProfile')
        header.addWidget(caption(title,20,True,'#2E659C'),1)
        header.addWidget(self.back)
        root.addLayout(header)
        identity = QFrame()
        identity.setObjectName('identity')
        identity.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        row = QHBoxLayout(identity)
        row.setContentsMargins(20,20,20,20)
        row.setSpacing(22)
        self.photo = avatar(person,144)
        if not shelter and person.get('photo'):
            from shelter import ShelterWindow
            image = ShelterWindow.rounded_avatar(person['photo'], size=144, radius=18)
            if not image.isNull():
                self.photo.setPixmap(image)
        row.addWidget(self.photo,alignment=Qt.AlignmentFlag.AlignTop)
        info = QVBoxLayout()
        info.setSpacing(8)
        row.addLayout(info,1)
        info.addWidget(caption(person['name'],22,True,'#214E79'))
        nick = (person.get('nick') or '').strip().lstrip('@')
        if nick and not shelter:
            info.addWidget(caption('@'+nick,14,True,'#3069A3'))
        info.addWidget(caption('О приюте' if shelter else 'О себе',14,True,'#2E659C'))
        about = caption(person.get('about') or ('Описание пока не добавлено' if shelter else 'Нет публичного описания'),14)
        about.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info.addWidget(about)
        address = (person.get('address') or '').strip()
        if shelter and address:
            location = caption('Адрес: ' + address, 14, True, '#2E659C')
            location.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            info.addWidget(location)
        telegram = (person.get('telegram') or '').strip().lstrip('@')
        if telegram and (shelter or person.get('public_telegram') is True):
            contact = caption('Telegram  ·  @' + telegram,14,True,'#2E659C')
            contact.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            info.addWidget(contact)
        info.addStretch()
        root.addWidget(identity)
        self.write = QPushButton('Написать сообщение')
        self.write.setStyleSheet('QPushButton{background:#2E659C;color:white;font-size:14px;font-weight:700;padding:10px 18px;border-radius:9px;} QPushButton:hover{background:#245483;}')
        self.write.hide()
        root.addWidget(self.write, alignment=Qt.AlignmentFlag.AlignRight)
        if shelter:
            pets = [p for p in data.PETS if p['shelter_id']==person['id'] and not p.get('archived')]
            root.addWidget(caption(f'Питомцы  ·  {len(pets)}',16,True,'#2E659C'))
            if pets:
                scroll = QScrollArea()
                scroll.setObjectName('publicPetsScroll')
                scroll.viewport().setObjectName('publicPetsViewport')
                scroll.setFrameShape(QFrame.Shape.NoFrame)
                scroll.setWidgetResizable(True)
                feed = QWidget()
                feed.setObjectName('publicPetsFeed')
                body = QVBoxLayout(feed)
                body.setContentsMargins(0, 0, 6, 0)
                body.setSpacing(6)
                for pet in pets:
                    card = QFrame()
                    card.setObjectName('publicPetRow')
                    line = QHBoxLayout(card)
                    line.setContentsMargins(10, 6, 10, 6)
                    line.setSpacing(12)
                    line.addWidget(avatar(pet,48))
                    line.addWidget(caption(pet['name'],15,True),1)
                    line.addWidget(caption(pet.get('status',''),13))
                    body.addWidget(card)
                body.addStretch()
                scroll.setWidget(feed)
                root.addWidget(scroll, 1)
        root.addStretch(0 if shelter and pets else 1)
        self.setMaximumWidth(720)
        self.setMaximumHeight(600 if shelter else max(365,self.sizeHint().height()+60))
        self.setMinimumWidth(540)

