import online
import sys
import os
import shutil
from PyQt6 import uic
from PyQt6.QtWidgets import QComboBox, QCheckBox
from PyQt6.QtWidgets import QApplication, QWidget, QFileDialog, QHBoxLayout, QVBoxLayout, QFrame, QLabel, QPushButton
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
import test_data
import decisions
from dialogs import show_confirm
from validators import check_name, check_no_special
from overlay import show_form
from adoption import AdoptionWindow
from ux import hand, add_shortcut, EnterFlow
from rental import RentalWindow

PHOTO_W, PHOTO_H = 200, 250  # должны совпадать с размером photoLabel в pet_card2.ui
OK_STYLE = 'color:#1F7A6F;'  # зелёный для «Сохранено», ошибки остаются цвета из style.qss


def make_rounded_pixmap(pixmap, width, height, radius=12):
    scaled = pixmap.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
    x = (scaled.width() - width) // 2
    y = (scaled.height() - height) // 2
    cropped = scaled.copy(x, y, width, height)
    result = QPixmap(width, height)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, width, height, radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return result


def make_placeholder_pixmap(width, height, radius=12):
    result = QPixmap(width, height)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, width, height, radius, radius)
    painter.fillPath(path, QColor("#E0E0E0"))
    painter.setPen(QColor("#888888"))
    font = QFont("Nunito", 10)
    painter.setFont(font)
    painter.drawText(result.rect(), Qt.AlignmentFlag.AlignCenter, "Нет\nфото")
    painter.end()
    return result


def age_text(age):
    """1 год, 2 года, 5 лет"""
    if 11 <= age % 100 <= 14:
        word = 'лет'
    elif age % 10 == 1:
        word = 'год'
    elif 2 <= age % 10 <= 4:
        word = 'года'
    else:
        word = 'лет'
    return f'{age} {word}'


BADGE = 'background-color:#FFFFFF;border-radius:14px;padding:5px 12px;font-size:13px;font-weight:700;color:'
BADGE_FREE = BADGE + '#1F7A6F;'
BADGE_BUSY = BADGE + '#D95C45;'


def put_shelter_logo(layout, label, shelter):
    """Показывает приют плиткой: логотип, подпись и название"""
    from shelters_cat import shelter_logo

    index = layout.indexOf(label)
    logo = shelter_logo(shelter, 40) if shelter else None
    if index == -1 or not logo:
        return

    picture = QLabel()
    picture.setPixmap(logo)
    hand(picture)
    tile = QFrame()
    tile.setObjectName('shelterTile')
    row = QHBoxLayout(tile)
    row.setContentsMargins(12, 8, 12, 8)
    row.setSpacing(12)

    caption = QLabel('Приют')
    caption.setObjectName('shelterCaption')
    text = QVBoxLayout()
    text.setSpacing(0)
    text.addWidget(caption)

    layout.removeWidget(label)
    label.setText(shelter['name'].removeprefix('Приют '))
    text.addWidget(label)

    row.addWidget(picture)
    row.addLayout(text, 1)
    layout.insertWidget(index, tile)


class PetCardWindow(QWidget):
    embed_without_scroll = True
    favorite_changed = pyqtSignal()

    def __init__(self, user, pet_id):
        super().__init__()
        uic.loadUi('pet_card2.ui', self)
        with open('style.qss', encoding='utf-8') as f:
            self.setStyleSheet(f.read())

        self.user = user
        self.pet_id = pet_id
        self.is_edit_mode = False
        self._pending_photo = None  # новое фото: сохраняется в файл только по «Сохранить»
        self.errorLabel.hide()  # покажется, когда появится сообщение
        self.deleteBtn.hide()  # удаление с историей заявок не поддерживается
        self.horizontalLayout_2.setContentsMargins(16, 14, 16, 14)
        self.horizontalLayout_2.setSpacing(18)
        self.verticalLayout.setSpacing(6)
        self.leftLayout.setSpacing(7)
        self.rootLayout.setSpacing(8)
        self.descriptionEdit.setMinimumHeight(66)
        self.descriptionEdit.setMaximumHeight(96)
        self.errorLabel.setWordWrap(True)

        # Подключаем кнопки
        self.saveBtn.clicked.connect(self.save)
        self.editBtn.clicked.connect(self.enable_edit_mode)
        self.adoptBtn.clicked.connect(self.open_adoption)
        self.rentBtn.clicked.connect(self.open_rental)

        # Делаем фото кликабельным для смены
        self.photoLabel.mousePressEvent = self.on_photo_clicked

        # --- ЗАГРУЗКА ДАННЫХ ---
        self.ageUnit = QComboBox()
        self.ageUnit.addItems(['Лет', 'Месяцев'])
        self.verticalLayout.removeWidget(self.ageEdit)
        age_row = QHBoxLayout()
        age_row.addWidget(self.ageEdit, 1)
        age_row.addWidget(self.ageUnit)
        self.verticalLayout.insertLayout(self.verticalLayout.indexOf(self.kindRow), age_row)
        self.availability = QComboBox()
        self.availability.setFixedWidth(PHOTO_W)
        self.availability.setStyleSheet('QComboBox {padding:6px 26px 6px 9px;} QComboBox::drop-down {width:26px;}')
        for status in ('свободен', 'временно недоступен'):
            self.availability.addItem(test_data.pet_status_text(status), status)
        self.availability.setToolTip('На паузе — ' + test_data.PAUSE_HINT.lower())
        self.archive = QCheckBox('В архиве')
        self.archive.setToolTip('Скрыть питомца из общего каталога')
        self.savedLabel = QLabel()
        self.savedLabel.setStyleSheet(OK_STYLE)
        self.savedLabel.hide()
        self.buttonLayout.insertWidget(0, self.savedLabel)
        self.leftLayout.insertWidget(1, self.availability)
        self.leftLayout.insertWidget(2, self.archive)
        self.add_shelter_logo()
        if self.pet_id is not None:
            self.load_pet()
        else:
            self.set_status('свободен')
            self.shelterName.setText(self.user['name'])
            self.photoLabel.setPixmap(make_placeholder_pixmap(PHOTO_W, PHOTO_H, radius=18))
            self.enable_edit_mode()

            # --- НАСТРОЙКА ПРАВ ДОСТУПА ---
        if self.user['role'] != 'shelter':
            # Если зашел пользователь:
            self.editBtn.hide()
            self.saveBtn.hide()
            self.deleteBtn.hide()
            self.set_read_only(True)
            self.adoptBtn.setVisible(not self.user.get('offline'))
            self.rentBtn.setVisible(not self.user.get('offline'))
            reason = self.request_reason()
            self.adoptBtn.setEnabled(not reason)
            self.rentBtn.setEnabled(not reason)
            self.rentBtn.setStyleSheet(self.rentBtn.styleSheet() +
                                      'QPushButton:disabled{background:#B0BEC5;color:white;border-color:#B0BEC5;}')
            if reason and not self.user.get('offline'):
                hint = QLabel(reason, objectName='requestUnavailable')
                hint.setWordWrap(True)
                self.rootLayout.insertWidget(self.rootLayout.indexOf(self.errorLabel), hint)
        else:
            # Если зашел приют:
            self.adoptBtn.hide()
            self.rentBtn.hide()
            if not self.is_owner():
                # чужой питомец: только просмотр
                self.editBtn.hide()
                self.saveBtn.hide()
                self.deleteBtn.hide()
                self.set_read_only(True)
            elif self.pet_id is None:
                # новый питомец: сразу режим редактирования
                self.editBtn.hide()
                self.deleteBtn.hide()  # удалять ещё нечего
                self.saveBtn.show()
                self.set_read_only(False)
            else:
                self.editBtn.show()
                pet = test_data.find_by_id(test_data.PETS, self.pet_id)
                if pet['status'] == 'на опеке':
                    self.returnBtn = QPushButton('Подтвердить возврат')
                    self.buttonLayout.addWidget(self.returnBtn)
                    self.returnBtn.clicked.connect(self.return_pet)
                self.saveBtn.hide()  # <-- ИСПРАВЛЕНО: Сохранить скрыто до нажатия Редактировать
                self.set_read_only(True)

        if self.user['role'] == 'user' and self.pet_id is not None:
            self.favoriteBtn = QPushButton()
            self.favoriteBtn.setCheckable(True)
            self.favoriteBtn.setChecked(self.pet_id in self.user.get('favorites', []))
            self.favoriteBtn.setObjectName('catalogTool')
            self.favoriteBtn.clicked.connect(self.toggle_favorite)
            self.favoriteBtn.setFixedWidth(PHOTO_W)
            self.favoriteBtn.setFixedHeight(self.rentBtn.sizeHint().height())
            self.buttonLayout.insertWidget(0, self.favoriteBtn)
            self.update_favorite_text()

        # --- ГОРЯЧИЕ КЛАВИШИ ---
        add_shortcut(self, 'Ctrl+S', self.shortcut_save, Qt.ShortcutContext.WindowShortcut)  # сохранить
        add_shortcut(self, 'Ctrl+0, Ctrl+O', self.shortcut_photo, Qt.ShortcutContext.WindowShortcut)  # выбрать фото
        # Enter фиксирует поле, второй Enter переходит к следующему
        self.enter_flow = EnterFlow([self.nameEdit, self.breedEdit, self.ageEdit, self.descriptionEdit])

    def toggle_favorite(self, checked):
        favorites = set(self.user.get('favorites', []))
        if checked:
            favorites.add(self.pet_id)
        else:
            favorites.discard(self.pet_id)
        self.user['favorites'] = sorted(favorites)
        self.update_favorite_text()
        self.favorite_changed.emit()

    def update_favorite_text(self):
        self.favoriteBtn.setText('♥  Убрать из избранного' if self.favoriteBtn.isChecked()
                                 else '♡  Добавить в избранное')

    def return_pet(self):
        pet = test_data.find_by_id(test_data.PETS, self.pet_id)

        def finish():
            try:
                decisions.confirm_return(self.user, pet)
            except ValueError as error:
                self.show_message(str(error))
                return
            self.returnBtn.hide()
            self.availability.removeItem(2)
            self.availability.setCurrentIndex(0)
            self.availability.setEnabled(True)
            self.archive.setEnabled(True)
            self.set_status('В архиве' if pet.get('archived') else pet['status'])
            self.show_message('Опека завершена', ok=True)

        show_confirm(self, 'Завершить опеку?', f"{pet['name']} снова в приюте и доступен для заявок?",
                     'Подтвердить', finish)

    def is_owner(self):
        """Менять карточку может только приют, которому принадлежит питомец (или создающий нового)."""
        if self.user['role'] != 'shelter':
            return False
        if self.pet_id is None:
            return True
        pet = test_data.find_by_id(test_data.PETS, self.pet_id)
        return pet is not None and pet['shelter_id'] == self.user['id']

    def can_edit(self):
        return self.is_edit_mode and self.is_owner()

    def shortcut_save(self):
        if self.can_edit():
            self.save()

    def shortcut_photo(self):
        if self.can_edit():
            self.change_photo()

    def cancel_edit(self):
        """Отмена редактирования: возвращаем сохранённые данные"""
        self.is_edit_mode = False
        self._pending_photo = None
        self.load_pet()
        self.set_read_only(True)
        self.saveBtn.hide()
        self.editBtn.show()
        self.show_message('')

    def on_escape(self):
        """Esc (его передаёт панель): отменяет редактирование. Для нового питомца
        отменять нечего, возвращаем False и панель просто закрывается."""
        if self.can_edit() and self.pet_id is not None:
            self.cancel_edit()
            return True
        return False

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.on_escape():
            return
        super().keyPressEvent(event)

    def update_photo_cursor(self):
        """Рука над фото показывается только когда фото можно менять"""
        if self.can_edit():
            hand(self.photoLabel)
            self.photoLabel.setToolTip('Нажмите, чтобы сменить фото (Ctrl+0)')
        else:
            self.photoLabel.unsetCursor()
            self.photoLabel.setToolTip('')

    def request_reason(self):
        return test_data.request_unavailable_reason(test_data.find_by_id(test_data.PETS, self.pet_id))

    def open_adoption(self):
        """Форма заявки на усыновление поверх главного окна (карточка при этом закрывается)"""
        if not self.request_reason():
            show_form(self.window(), AdoptionWindow(self.user, self.pet_id), 'ЗАЯВКА НА УСЫНОВЛЕНИЕ', max_size=(560, 760), fit_content=True)

    def open_rental(self):
        """Форма заявки на опеку поверх главного окна (карточка при этом закрывается)"""
        if not self.request_reason():
            show_form(self.window(), RentalWindow(self.user, self.pet_id), 'ЗАЯВКА НА ОПЕКУ', max_size=(560, 760), fit_content=True)

    def add_shelter_logo(self):
        """Ставит логотип приюта слева от его названия"""
        pet = test_data.find_by_id(test_data.PETS, self.pet_id) if self.pet_id is not None else None
        shelter_id = pet['shelter_id'] if pet else self.user['id']
        shelter = test_data.find_by_id(test_data.USERS, shelter_id)
        put_shelter_logo(self.verticalLayout, self.shelterName, shelter)

    def show_message(self, text, ok=False):
        """Строка под кнопками: пустая строка скрыта, чтобы не оставалось пустого места"""
        self.savedLabel.setText(text if ok else '')
        self.savedLabel.setVisible(ok and bool(text))
        self.errorLabel.setText('' if ok else text)
        self.errorLabel.setVisible(not ok and bool(text))

    def on_photo_clicked(self, event):
        """Клик по фото (только для приюта в режиме редактирования)"""
        if self.can_edit():
            self.change_photo()
        super().mousePressEvent(event)

    def set_read_only(self, readonly):
        self.nameEdit.setReadOnly(readonly)
        self.breedEdit.setReadOnly(readonly)
        self.ageEdit.setReadOnly(readonly)
        self.descriptionEdit.setReadOnly(readonly)
        self.catRadio.setEnabled(not readonly)
        self.dogRadio.setEnabled(not readonly)
        self.maleRadio.setEnabled(not readonly)
        self.femaleRadio.setEnabled(not readonly)
        self.refresh_view()

    def set_status(self, status):
        """Статус бейджем на фото: зелёный - свободен, оранжевый - уже занят"""
        self.statusLabel.setToolTip(test_data.PAUSE_HINT if status == 'временно недоступен' else '')
        self.statusLabel.setText(test_data.pet_status_text(status))
        self.statusLabel.setStyleSheet(BADGE_FREE if status == 'свободен' else BADGE_BUSY)
        self.statusLabel.ensurePolished()
        self.statusLabel.adjustSize()
        self.statusLabel.move(10, PHOTO_H - self.statusLabel.height() - 10)
        self.statusLabel.raise_()

    def refresh_view(self):
        """Просмотр: плитки и текст. Редактирование: поля ввода."""
        edit = self.is_edit_mode
        age = self.ageEdit.text().strip()
        self.ageValue.setText(f'{age} мес.' if self.ageUnit.currentIndex() else
                              age_text(int(age)) if age.isdigit() else (age or '—'))
        self.ageUnit.setVisible(edit)
        self.availability.setVisible(edit and self.pet_id is not None)
        self.archive.setVisible(edit and self.pet_id is not None)
        self.sexValue.setText('Девочка' if self.femaleRadio.isChecked() else
                              'Мальчик' if self.maleRadio.isChecked() else 'Не указан')
        self.kindValue.setText('Собака' if self.dogRadio.isChecked() else 'Кошка')
        self.breedValue.setText(self.breedEdit.text().strip() or '—')
        description = self.descriptionEdit.toPlainText().strip()
        self.descLabel.setText(description or 'Описания пока нет.')

        # Длинный текст остаётся доступен внутри поля, не вытесняя кнопки.
        metrics = self.descLabel.fontMetrics()
        long_text = metrics.boundingRect(0, 0, 310, 10000, Qt.TextFlag.TextWordWrap,
                                         description).height() > 5 * metrics.lineSpacing()
        self.tilesBox.setVisible(not edit)
        self.descLabel.setVisible(not edit and not long_text)
        self.descriptionEdit.setVisible(edit or long_text)
        self.descriptionEdit.setReadOnly(not edit)
        for widget in (self.breedEdit, self.ageEdit, self.kindRow, self.sexRow):
            widget.setVisible(edit)
        self.update_photo_cursor()

    def enable_edit_mode(self):
        if not self.is_owner():
            return
        self.is_edit_mode = True
        self.set_read_only(False)
        self.editBtn.hide()
        self.saveBtn.show()
        self.show_message("")  # <-- ИСПРАВЛЕНО: Очищаем надпись "Сохранено"
        self.nameEdit.setFocus()

    def load_pet(self):
        pet = test_data.find_by_id(test_data.PETS, self.pet_id)
        if pet:
            self.nameEdit.setText(pet['name'])
            self.breedEdit.setText(pet['breed'])
            age = test_data.pet_age_value(pet)
            self.ageEdit.setText('' if age is None else str(age))
            self.ageUnit.setCurrentIndex(int(pet.get('age_unit') == 'months'))
            self.archive.setChecked(bool(pet.get('archived')))
            if pet['status'] in ('на опеке', 'усыновлён'):
                self.availability.addItem(pet['status'].capitalize(), pet['status'])
                self.availability.setEnabled(False)
                self.archive.setEnabled(pet['status'] != 'на опеке')
            self.availability.setCurrentIndex(self.availability.findData(pet['status']))
            self.descriptionEdit.setPlainText(pet['description'])
            shelter = test_data.find_by_id(test_data.USERS, pet['shelter_id'])
            if shelter:
                self.shelterName.setText(shelter['name'])
            if pet['kind'] == 'Собака':
                self.dogRadio.setChecked(True)
            else:
                self.catRadio.setChecked(True)

            if pet['sex'] == 'ж':
                self.femaleRadio.setChecked(True)
            elif pet['sex'] == 'м':
                self.maleRadio.setChecked(True)
            else:
                self.sexGroup.setExclusive(False)
                self.maleRadio.setChecked(False)
                self.femaleRadio.setChecked(False)
                self.sexGroup.setExclusive(True)

            self.set_status('В архиве' if pet.get('archived') else pet['status'])
            self.load_photo(pet)

    def load_photo(self, pet):
        """Загружает фото (как в catalog.py)"""
        pet_photo_name = pet.get('photo', pet['name'].lower() + '.png')
        if os.path.exists(pet_photo_name):
            pixmap = QPixmap(pet_photo_name)
            rounded_pixmap = make_rounded_pixmap(pixmap, PHOTO_W, PHOTO_H, radius=18)
            self.photoLabel.setPixmap(rounded_pixmap)
            image = pet.get('image') or ''
            session = online.session
            if session and not session.offline and image.startswith('preview:'):
                self.load_original_photo(session, image)
        else:
            placeholder = make_placeholder_pixmap(PHOTO_W, PHOTO_H, radius=18)
            self.photoLabel.setPixmap(placeholder)

    def load_original_photo(self, session, image):
        if getattr(self, '_original_key', None) == image:
            return
        self._original_key = image
        future = session.original_photo(self.pet_id, image.removeprefix('preview:'))
        timer = QTimer(self)
        timer.setInterval(100)

        def finish():
            if not future.done():
                return
            timer.stop()
            timer.deleteLater()
            pet = test_data.find_by_id(test_data.PETS, self.pet_id)
            if self._pending_photo or not pet or pet.get('image') != image:
                return
            try:
                raw = future.result()
            except (OSError, ValueError):
                return
            pixmap = QPixmap()
            if raw and pixmap.loadFromData(raw):
                self.photoLabel.setPixmap(make_rounded_pixmap(pixmap, PHOTO_W, PHOTO_H, radius=18))

        timer.timeout.connect(finish)
        timer.start()

    def change_photo(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Выберите фото питомца", "", "Images (*.png *.jpg *.jpeg)")
        if not file_name:
            return
        pixmap = QPixmap(file_name)
        if pixmap.isNull():
            self.show_message("Ошибка при загрузке фото: не удалось открыть изображение")
            return
        # пока только показываем: в файл фото попадёт по «Сохранить» (Esc вернёт прежнее)
        self._pending_photo = file_name
        self.photoLabel.setPixmap(make_rounded_pixmap(pixmap, PHOTO_W, PHOTO_H, radius=18))

    def apply_pending_photo(self):
        """Сохраняет выбранное фото как pet_photos/pet_<id>.png и запоминает путь в данных питомца"""
        if not self._pending_photo:
            return
        pixmap = QPixmap(self._pending_photo)
        self._pending_photo = None
        if pixmap.isNull():
            return
        os.makedirs('pet_photos', exist_ok=True)
        dest = f'pet_photos/pet_{self.pet_id}.png'
        if online.session:
            dest = online.session.photo('PETS', self.pet_id)
            pixmap = pixmap.scaled(1200,1200,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        if pixmap.save(dest, 'PNG'):
            pet = test_data.find_by_id(test_data.PETS, self.pet_id)
            if pet is not None:
                pet['photo'] = dest
                online.store_photo(pet, dest)

    def save(self):
        if not self.is_owner():
            self.show_message('Редактировать можно только своих питомцев')
            return
        try:
            name = self.nameEdit.text().strip()
            if not name:
                raise ValueError('Кличка не может быть пустой')
            check_name(name)

            age_text = self.ageEdit.text().strip()
            check_no_special(age_text, 'Возраст')
            if not age_text.isdigit():
                raise ValueError('Возраст должен быть числом')
            age = int(age_text)
            unit = 'months' if self.ageUnit.currentIndex() else 'years'
            if unit == 'months' and not 1 <= age <= 11:
                raise ValueError('Укажите от 1 до 11 месяцев')
            if not 0 < age < 30:
                raise ValueError('Возраст должен быть больше 0 и меньше 30')

            kind = 'Собака' if self.dogRadio.isChecked() else 'Кошка'
            sex = 'ж' if self.femaleRadio.isChecked() else 'м' if self.maleRadio.isChecked() else ''
            breed = self.breedEdit.text().strip()
            check_no_special(breed, 'Порода', extra='-')
            description = self.descriptionEdit.toPlainText().strip()
            # в описании кроме букв и цифр можно обычную пунктуацию и переносы строк
            check_no_special(description, 'Описание', extra='-.,!?:;()«»"\'—\n')

            if self.pet_id is None:
                new_id = test_data.next_id(test_data.PETS)
                test_data.PETS.append({
                    'id': new_id,
                    'shelter_id': self.user['id'],
                    'name': name,
                    'kind': kind,
                    'breed': breed,
                    'age': age, 'age_unit': unit,
                    'sex': sex,
                    'description': description,
                    'status': 'свободен'
                })
                self.pet_id = new_id
                self.set_status('свободен')
            else:
                pet = test_data.find_by_id(test_data.PETS, self.pet_id)
                if pet['status'] != 'на опеке':
                    decisions.set_availability(self.user, pet, self.availability.currentData(),
                                               self.archive.isChecked())
                self.set_status('В архиве' if pet.get('archived') else pet['status'])
                pet['age_unit'] = unit
                pet['name'] = name
                pet['kind'] = kind
                pet['breed'] = breed
                pet['age'] = age
                pet['sex'] = sex
                pet['description'] = description

            self.apply_pending_photo()
            self.show_message("Сохранено ✓", ok=True)

            # Возвращаемся в режим чтения
            self.is_edit_mode = False
            self.set_read_only(True)
            self.saveBtn.hide()
            self.editBtn.show()

        except ValueError as error:
            self.show_message(str(error))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = PetCardWindow(test_data.USERS[0], 1)
    ex.show()
    sys.exit(app.exec())
