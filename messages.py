"""Личная переписка участников одной локальной базы."""
from datetime import datetime

from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtWidgets import (QWidget, QLabel, QPushButton, QLineEdit,
                             QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
                             QScrollArea, QFrame, QSizePolicy, QTextBrowser)

import test_data as data
from request_events import events_for
from overlay import show_form


def contacts(user):
    if user.get('role') not in ('user', 'shelter'):
        return {}
    uid = user['id']
    shelter = user['role'] == 'shelter'
    owners = {p['id']: p['shelter_id'] for p in data.PETS}
    allowed = set()
    for req in data.RENTALS + data.ADOPTIONS:
        owner = owners.get(req['pet_id'])
        if shelter and owner == uid:
            allowed.add(req['user_id'])
        elif not shelter and req['user_id'] == uid:
            allowed.add(owner)
    return {p['id']: p for p in data.USERS if p['id'] != uid and (
        (p['role'] == 'shelter' and (shelter or p['id'] in allowed)) or
        (p['role'] == 'user' and (not shelter or p['id'] in allowed)))}


def can_chat(user, peer):
    return peer in contacts(user)


def threads(user):
    result = {key: [] for key in contacts(user)}
    uid = user.get('id')
    for msg in data.MESSAGES:
        if msg['sender_id'] == uid:
            peer = msg['recipient_id']
        elif msg['recipient_id'] == uid:
            peer = msg['sender_id']
        else:
            continue
        if peer in result:
            result[peer].append(msg)
    return result


SUPPORT = 'support'


def participants(user):
    peers = contacts(user)
    if any(row['user_id'] == user['id'] for row in data.COMPLAINTS):
        peers[SUPPORT] = dict(name='Муртека', role='system', photo='images/logo.png')
    return peers


def unread_count(peer, history):
    return sum(m['fresh'] if m.get('system') else
               m['sender_id'] == peer and not m.get('read_at') for m in history)


def dialog_threads(user):
    result = threads(user)
    for event in events_for(user):
        if event['peer'] in result:
            result[event['peer']].append(event)
    seen = set(user.get('seen_notices', []))
    for row in data.COMPLAINTS:
        if row['user_id'] != user.get('id'):
            continue
        status = row.get('status', 'Новая')
        key = f"жалоба-{row['id']}-{status}"
        reply = row.get('reply', '')
        result.setdefault(SUPPORT, []).append(dict(
            system=True, title=f"Жалоба №{row['id']}", key=key, notify=True,
            body=status + (' — ' + reply if reply else ''), fresh=key not in seen,
            sent_at=row.get('submitted_on') or ''))
    for history in result.values():
        history.sort(key=lambda msg: (msg['sent_at'], bool(msg.get('system'))))
    return result


def unread(user):
    for peer, history in threads(user).items():
        incoming = [m for m in history if m['sender_id'] == peer and not m.get('read_at')]
        if incoming:
            yield peer, incoming


def now():
    return datetime.now().isoformat()


PHOTO = 'Фотография'


def prepare_photo(path):
    from PyQt6.QtCore import QBuffer, QIODevice
    from PyQt6.QtGui import QImageReader, QImage
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if bytes(reader.format()).lower() not in (b'png', b'jpeg', b'jpg') or not size.isValid() or size.width()*size.height()>32000000:
        raise ValueError('Выберите JPG или PNG до 32 мегапикселей.')
    image = reader.read()
    if image.isNull():
        raise ValueError('Не удалось открыть фотографию.')
    for width in (1440, 1080, 800, 540):
        if max(image.width(),image.height()) > width:
            image = image.scaled(width,width,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        clean = QImage(image.size(), QImage.Format.Format_RGB32)
        clean.fill(Qt.GlobalColor.white)
        painter = QPainter(clean)
        painter.drawImage(0,0,image)
        painter.end()
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if clean.save(buffer,'JPEG',83) and buffer.size() <= 512*1024:
            return bytes(buffer.data())
    raise ValueError('Не удалось сжать фотографию.')


def thumbnail(raw, width, height):
    from PyQt6.QtGui import QPixmap
    pix = QPixmap()
    pix.loadFromData(raw,'JPEG')
    return pix.scaled(width,height,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)


class ChatPhoto(QLabel):
    def __init__(self, raw):
        super().__init__()
        self.raw = raw
        self.large = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip('Нажмите, чтобы изменить размер')
        self.setStyleSheet('background:transparent;padding:0;border:none')
        self.resize_photo()

    def resize_photo(self):
        width = max(100,self.parentWidget().width()-26) if self.parentWidget() else 240
        pix = thumbnail(self.raw,min(width,760 if self.large else 240),640 if self.large else 210)
        if pix.isNull():
            self.setText('Фото недоступно')
            return
        self.setPixmap(pix)
        self.setFixedSize(pix.size())

    def mousePressEvent(self,event):
        self.large = not self.large
        self.resize_photo()


def send_message(user, peer, body, photo=None):
    if not can_chat(user, peer):
        raise ValueError('Переписка недоступна')
    body = body.strip() or (PHOTO if photo else '')
    if not 1 <= len(body) <= 2000:
        raise ValueError('Введите сообщение длиной до 2000 символов')
    message = dict(id=data.next_id(data.MESSAGES), sender_id=user['id'],
                   recipient_id=peer, body=body, sent_at=now())
    if photo:
        message['photo_data'] = photo
    data.MESSAGES.append(message)
    return message


def open_chat(window, peer=None):
    if window.user['role'] == 'guest' or (peer is not None and not can_chat(window.user, peer)):
        return
    host = window.window()
    if not hasattr(host, 'chat_drafts'):
        host.chat_drafts = {}
    chat = ChatPanel(window, host.chat_drafts)
    panel = show_form(window, chat, 'Чат', max_size=(880, 610))
    panel.closed.connect(chat.save_draft)
    if peer is None:
        chats = dialog_threads(window.user)
        active = [k for k, rows in chats.items() if rows]
        if active:
            peer = max(active, key=lambda k: (bool(unread_count(k, chats[k])), chats[k][-1]['sent_at']))
    chat.choose(peer)


class Receipt(QLabel):
    def __init__(self, stamp, read):
        super().__init__(stamp.strftime('%H:%M'))
        self.setObjectName('preview')
        self.read = read
        if read is not None:
            self.setContentsMargins(0, 0, 21, 0)
            self.setToolTip('Прочитано' if read else 'Отправлено')

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.read is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor('#2E659C' if self.read else '#708AA5'), 1.6))
        x, y = self.width() - 17, self.height() // 2
        painter.drawLine(x, y, x+3, y+3)
        painter.drawLine(x+3, y+3, x+10, y-4)
        if self.read:
            painter.drawLine(x+7, y+2, x+9, y+3)
            painter.drawLine(x+9, y+3, x+16, y-4)
        painter.end()


class Preview(QLabel):
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideRight,
                                                   self.contentsRect().width()))


def label(text, name):
    widget = QLabel() if name == 'hint' else Preview()
    widget.full = text
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setText(text)
    widget.setObjectName(name)
    widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    return widget


def avatar(person, size):
    from shelters_cat import shelter_logo
    photo = QLabel()
    photo.setObjectName('avatar')
    photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    photo.setFixedSize(size, size)
    pix = shelter_logo(person, size) if person.get('photo') else None
    if pix:
        photo.setPixmap(pix)
    else:
        photo.setText(person['name'][:1].upper())
    return photo


class ChatPanel(QWidget):
    embed_without_scroll = True

    def __init__(self, window, drafts):
        super().__init__()
        self.user = window.user
        self.refresh_chat = window.refresh_chat
        self.ui_scale = 1
        self.peer = None
        self.drafts = drafts
        self.setObjectName('chat')
        columns = QHBoxLayout(self)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(12)
        left = QVBoxLayout()
        columns.addLayout(left, 2)
        self.searchEdit = QLineEdit()
        self.searchEdit.setPlaceholderText('Поиск по имени или @нику')
        self.searchEdit.setClearButtonEnabled(True)
        left.addWidget(self.searchEdit)
        self.people = QListWidget()
        self.people.setObjectName('people')
        self.people.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left.addWidget(self.people, 1)
        from PyQt6.QtWidgets import QCheckBox
        import notification_sound as sound
        self.soundToggle = QCheckBox('Звук')
        uid = self.user['id']
        self.soundToggle.setChecked(sound.enabled(uid))
        self.soundToggle.setToolTip('Звук новых сообщений и уведомлений на этом устройстве')
        self.soundToggle.toggled.connect(lambda checked: sound.set_enabled(uid, checked))
        left.addWidget(self.soundToggle, alignment=Qt.AlignmentFlag.AlignLeft)
        panel = QFrame()
        panel.setObjectName('conversation')
        columns.addWidget(panel, 4)
        right = QVBoxLayout(panel)
        right.setContentsMargins(14, 14, 14, 14)
        self.person = QHBoxLayout()
        right.addLayout(self.person)
        self.empty = label('', 'hint')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        right.addWidget(self.empty, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.verticalScrollBar().rangeChanged.connect(self.follow_latest)
        self.follow = True
        self.scroll.verticalScrollBar().valueChanged.connect(self.track_scroll)
        self.scroll.viewport().installEventFilter(self)
        self.bubbles = []
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right.addWidget(self.scroll, 1)
        self.photos = {}
        self.preview = QWidget()
        strip = QHBoxLayout(self.preview)
        strip.setContentsMargins(0,0,0,0)
        self.thumb = QLabel()
        strip.addWidget(self.thumb)
        strip.addWidget(QLabel('Фото готово к отправке'),1)
        remove = QPushButton('Убрать ×')
        remove.clicked.connect(self.remove_photo)
        strip.addWidget(remove)
        right.addWidget(self.preview)
        self.preview.hide()
        line = QHBoxLayout()
        right.addLayout(line)
        self.attach = QPushButton('+ Фото')
        self.attach.setToolTip('Прикрепить JPG или PNG')
        self.attach.clicked.connect(self.pick_photo)
        line.addWidget(self.attach)
        self.entry = QLineEdit()
        self.entry.setPlaceholderText('Напишите сообщение')
        self.entry.setMaxLength(2000)
        self.sendBtn = QPushButton('Отправить')
        line.addWidget(self.entry, 1)
        line.addWidget(self.sendBtn)
        self.entry.returnPressed.connect(self.send)
        self.sendBtn.clicked.connect(self.send)
        self.entry.textChanged.connect(self.update_send)
        self.searchEdit.textChanged.connect(self.fill)
        self.people.currentItemChanged.connect(self.select_contact)

    def update_send(self):
        self.sendBtn.setEnabled(bool(self.entry.text().strip() or self.photos.get(self.peer)))

    def update_preview(self):
        raw = self.photos.get(self.peer)
        self.preview.setVisible(bool(raw))
        if raw:
            self.thumb.setPixmap(thumbnail(raw,96,66))
        else:
            self.thumb.clear()
        self.update_send()

    def remove_photo(self):
        self.photos.pop(self.peer,None)
        self.update_preview()

    def pick_photo(self):
        from PyQt6.QtWidgets import QFileDialog
        peer = self.peer
        path, _ = QFileDialog.getOpenFileName(self,'Выберите фотографию','','Фотографии (*.jpg *.jpeg *.png)')
        if not path or peer != self.peer:
            return
        try:
            self.photos[peer] = prepare_photo(path)
        except ValueError as error:
            self.empty.setText(str(error))
            self.empty.show()
            return
        self.empty.hide()
        self.update_preview()
        self.entry.setFocus()

    def select_contact(self, item, previous):
        if item:
            self.choose(item.data(Qt.ItemDataRole.UserRole))

    def fill(self):
        people = participants(self.user)
        chats = dialog_threads(self.user)
        term = self.searchEdit.text().casefold().strip()
        self.people.blockSignals(True)
        self.people.clear()
        for key in sorted(chats, key=lambda k: chats[k][-1]['sent_at'] if chats[k] else '', reverse=True):
            person, history = people[key], chats[key]
            if term not in person['name'].casefold() and term.lstrip('@') not in (person.get('nick') or '').casefold():
                continue
            count = unread_count(key, history)
            last = history[-1] if history else None
            item = QListWidgetItem(self.people)
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setToolTip(person['name'])
            size = round(40 * self.ui_scale)
            item.setSizeHint(QSize(0, size + round(18 * self.ui_scale)))
            row = QWidget()
            row.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout = QHBoxLayout(row)
            layout.setContentsMargins(8, 0, 8, 0)
            layout.setSpacing(round(9 * self.ui_scale))
            layout.addWidget(avatar(person, size))
            text = QWidget()
            text.setFixedHeight(size)
            layout.addWidget(text, 1)
            info = QVBoxLayout(text)
            info.setContentsMargins(0, 0, 0, 0)
            info.setSpacing(0)
            top, bottom = QHBoxLayout(), QHBoxLayout()
            info.addLayout(top)
            info.addLayout(bottom)
            title = person['name']
            if person['role'] == 'shelter':
                title = title.removeprefix('Приют ').strip('«» ')
            top.addWidget(label(title, 'contactName'), 1)
            preview = last['body'] if last else 'Начать диалог'
            if last and last.get('photo_data') and preview != PHOTO:
                preview = 'Фото · '+preview
            if not last and person.get('nick'):
                preview = '@' + person['nick'].lstrip('@')
            if last and last.get('system'):
                preview = last['title'] + ' · ' + preview
            if last and last.get('sender_id') == self.user['id']:
                preview = 'Вы · ' + preview
            bottom.addWidget(label(' '.join(preview.splitlines()), 'preview'), 1)
            if last and (last['sent_at'] or count):
                stamp = datetime.fromisoformat(last['sent_at']) if last['sent_at'] else None
                when = '%H:%M' if stamp and stamp.date() == datetime.now().date() and 'T' in last['sent_at'] else '%d.%m'
                clock = QLabel(stamp.strftime(when) if stamp else '')
                clock.setObjectName('preview')
                top.addWidget(clock)
                if count:
                    counter = QLabel(str(count))
                    counter.setObjectName('counter')
                    bottom.addWidget(counter, alignment=Qt.AlignmentFlag.AlignRight)
            self.people.setItemWidget(item, row)
            if key == self.peer:
                self.people.setCurrentItem(item)
        self.people.blockSignals(False)

    def save_draft(self):
        if self.peer is not None and self.peer != SUPPORT:
            self.drafts[self.peer] = self.entry.text()

    def choose(self, peer):
        self.save_draft()
        person = participants(self.user).get(peer)
        self.peer = peer if person else None
        while self.person.count():
            self.person.takeAt(0).widget().deleteLater()
        history = dialog_threads(self.user).get(self.peer, [])
        if person:
            from public_profile import profile_links
            picture = avatar(person, 42)
            title = label(person['name'], 'chatName')
            profile_links(person, picture, title)
            self.person.addWidget(picture)
            self.person.addWidget(title, 1)
            if peer != SUPPORT:
                profile = QPushButton('Профиль')
                profile_links(person, profile)
                self.person.addWidget(profile)
            seen = set(self.user.get('seen_notices', []))
            for msg in history:
                if msg.get('system'):
                    if msg['notify']:
                        seen.add(msg['key'])
                elif msg['sender_id'] == peer and not msg.get('read_at'):
                    msg['read_at'] = now()
            self.user['seen_notices'] = sorted(seen)
        self.refresh_chat()
        self.fill()
        self.entry.setText(self.drafts.get(self.peer, ''))
        self.entry.setVisible(bool(person) and peer != SUPPORT)
        self.sendBtn.setVisible(bool(person) and peer != SUPPORT)
        self.attach.setVisible(bool(person) and peer != SUPPORT)
        self.update_preview()
        self.empty.setVisible(not history)
        self.scroll.setVisible(bool(history))
        self.empty.setText('Напишите первое сообщение' if person else
                           'Выберите собеседника слева' if self.people.count() else
                           'После подачи заявки здесь можно будет написать приюту')
        if person and peer != SUPPORT:
            self.entry.setFocus()
        body = QWidget()
        feed = QVBoxLayout(body)
        feed.setContentsMargins(5, 10, 10, 10)
        feed.addStretch()
        self.bubbles = []
        self.day = None
        self.feed = feed
        for msg in history:
            self.append_message(msg)
        self.follow = True
        self.scroll.setWidget(body)
        self.fit_bubbles()
        QTimer.singleShot(0, self.bottom)

    def append_message(self, msg):
        stamp = datetime.fromisoformat(msg['sent_at']) if msg['sent_at'] else None
        if stamp and self.day != stamp.date():
            self.day = stamp.date()
            date_label = QLabel(self.day.strftime('%d.%m.%Y'))
            date_label.setObjectName('preview')
            self.feed.addWidget(date_label, alignment=Qt.AlignmentFlag.AlignCenter)
        if msg.get('system'):
            time = stamp.strftime(' · %H:%M') if 'T' in msg['sent_at'] else ''
            title = QLabel()
            title.setTextFormat(Qt.TextFormat.PlainText)
            title.setText('Муртека · ' + msg['title'] + time)
            title.setObjectName('eventTitle')
            title.setWordWrap(True)
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.feed.addWidget(title)
            body = QLabel()
            body.setTextFormat(Qt.TextFormat.PlainText)
            body.setText(msg['body'])
            body.setObjectName('eventBody')
            body.setAlignment(Qt.AlignmentFlag.AlignCenter)
            body.setWordWrap(True)
            self.feed.addWidget(body)
            return
        own = msg['sender_id'] == self.user['id']
        align = Qt.AlignmentFlag.AlignRight if own else Qt.AlignmentFlag.AlignLeft
        if msg.get('photo_data'):
            self.feed.addWidget(ChatPhoto(msg['photo_data']),alignment=align)
            if msg['body'] == PHOTO:
                self.feed.addWidget(Receipt(stamp,bool(msg.get('read_at')) if own else None),alignment=align)
                return
        bubble = QTextBrowser()
        bubble.setFrameShape(QFrame.Shape.NoFrame)
        bubble.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        bubble.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        bubble.setObjectName('sent' if own else 'received')
        bubble.setPlainText(msg['body'])
        bubble.document().setDocumentMargin(0)
        self.bubbles.append(bubble)
        self.feed.addWidget(bubble, alignment=align)
        clock = Receipt(stamp, bool(msg.get('read_at')) if own else None)
        self.feed.addWidget(clock, alignment=align)

    def eventFilter(self, obj, event):
        if event.type() == event.Type.Resize and obj is self.scroll.viewport():
            self.fit_bubbles()
        return super().eventFilter(obj, event)

    def fit_bubbles(self, start=0):
        limit = max(120, int(self.scroll.viewport().width() * .78))
        for bubble in self.bubbles[start:]:
            bubble.ensurePolished()
            doc = bubble.document()
            pad_x = 2 * round(14 * self.ui_scale)
            pad_y = 2 * round(10 * self.ui_scale)
            doc.setTextWidth(limit - pad_x)
            width = min(limit, int(doc.idealWidth()) + pad_x + 2)
            doc.setTextWidth(width - pad_x)
            bubble.setFixedSize(width, int(doc.size().height()) + pad_y + 2)

    def track_scroll(self, value):
        self.follow = value == self.scroll.verticalScrollBar().maximum()

    def follow_latest(self, minimum, maximum):
        if self.follow:
            self.scroll.verticalScrollBar().setValue(maximum)

    def bottom(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def send(self):
        if self.peer is None or not (self.entry.text().strip() or self.photos.get(self.peer)):
            return
        try:
            message = send_message(self.user, self.peer, self.entry.text(), self.photos.get(self.peer))
        except ValueError as error:
            self.empty.setText(str(error))
            self.empty.show()
            return
        self.remove_photo()
        self.entry.clear()
        self.searchEdit.clear()
        self.follow = True
        self.empty.hide()
        self.scroll.show()
        self.append_message(message)
        self.fit_bubbles(-1)
        self.fill()
        self.entry.setFocus()
        QTimer.singleShot(0, self.bottom)
