"""Предварительная анкета на передачу животного. Данные хранятся в test_data в памяти."""
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from PyQt6 import uic
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QApplication, QWidget, QLabel, QLineEdit, QDateEdit,
    QComboBox, QCheckBox, QPushButton, QFormLayout, QDialog, QVBoxLayout, QHBoxLayout, QTextBrowser, QMessageBox)
import test_data
from guest import is_guest, ask_login

ROOT = Path(__file__).resolve().parent
CONSENT_VERSION = 'demo-2026-12-10'
ERRORS = (ValueError, KeyError, TypeError, AttributeError)


def record(table, identity):
    if not isinstance(table, list) or any(not isinstance(r, dict) for r in table):
        raise ValueError('список данных повреждён; обратитесь к команде проекта')
    return next((r for r in table if r.get('id') == identity), None)


def valid_user(user):
    found = record(test_data.USERS, user.get('id') if isinstance(user, dict) else None)
    if found is None:
        raise ValueError('аккаунт недоступен; войдите заново')
    if found.get('role') != 'user':
        raise ValueError('заявку может отправить только пользователь')
    return found


def show_validation_popup(parent, text):
    """Окно ошибки: требует подтверждения, но не блокирует обработчик Qt через exec()."""
    dialog = getattr(parent, '_validation_dialog', None)
    if dialog is None:
        dialog = QMessageBox(parent)
        dialog.setWindowTitle('Муртека · Проверьте данные')
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
        dialog.button(QMessageBox.StandardButton.Ok).setText('Понятно')
        dialog.setStyleSheet('QMessageBox{background:#F7F9FC;}'
            'QLabel{color:#3A4A5C;font-size:14px;font-family:Nunito;}'
            'QPushButton{background:#2E659C;color:white;border:0;border-radius:8px;'
            'padding:9px 24px;font-family:Nunito;}')
        parent._validation_dialog = dialog
    dialog.setText(str(text))
    dialog.open()
    return dialog


class AdoptionWindow(QWidget):
    def __init__(self, user, pet_id):
        super().__init__()
        self.user, self.pet_id, self.sent = user, pet_id, False
        self.consent_read = False
        try:
            uic.loadUi(str(ROOT / 'adoption.ui'), self)
        except (OSError, ValueError, TypeError) as error:
            layout = QVBoxLayout(self)
            label = QLabel('Не удалось открыть adoption.ui. Восстановите файл формы рядом с adoption.py.')
            label.setWordWrap(True)
            layout.addWidget(label)
            return
        sheet = ROOT / 'style.qss'
        common = sheet.read_text(encoding='utf-8') if sheet.is_file() else ''
        self.setStyleSheet(common + '\n'
            'QWidget#AdoptionWindow{background:#F7F9FC;color:#3A4A5C;font-family:Nunito;}'
            'QLabel#petLabel{font-size:23px;font-weight:bold;color:#2E659C;}'
            'QLabel#errorLabel{color:#D95C45;font-weight:bold;}'
            'QScrollArea#scrollArea{border:0;background:transparent;}'
            'QPushButton#backBtn{background:white;color:#2E659C;border:1px solid #C4D1E1;}'
            # у отмеченного пункта должна быть видна галочка, а недоступный пункт выглядит серым
            'QCheckBox::indicator{width:20px;height:20px;border:2px solid #C4D1E1;border-radius:6px;'
            'background:#FFFFFF;}'
            'QCheckBox::indicator:hover{border-color:#2E659C;}'
            'QCheckBox::indicator:checked{background:#2E659C;border:2px solid #2E659C;'
            f"image:url({(ROOT / 'images/icon-check-white.png').as_posix()});}}"
            'QCheckBox::indicator:disabled{background:#EEF2F7;border:2px solid #D5DDE8;}')
        self.errorLabel.setTextFormat(Qt.TextFormat.PlainText)
        self.petLabel.setTextFormat(Qt.TextFormat.PlainText)
        self.photoLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photoLabel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.form = QFormLayout()
        self.form.setSpacing(10)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.nameEdit = QLineEdit()
        self.nameEdit.setPlaceholderText('Фамилия и имя; отчество при наличии')
        self.nameEdit.setMaxLength(120)
        self.birthEdit = QDateEdit()
        self.birthEdit.setCalendarPopup(True)
        self.birthEdit.setDisplayFormat('dd.MM.yyyy')
        self.birthEdit.setDateRange(QDate(1900, 1, 1), QDate.currentDate())
        self.birthEdit.setDate(QDate.currentDate())
        self.cityEdit = QLineEdit()
        self.cityEdit.setMaxLength(120)
        self.cityEdit.setPlaceholderText('Например: Уфа')
        self.housingCombo = QComboBox()
        self.housingCombo.addItems(['Выберите условия', 'Своя квартира', 'Свой дом', 'Съёмное жильё'])
        self.introLabel.setText('Приют рассмотрит заявку и свяжется с вами. Заполните все поля.')
        self.verticalLayout.removeWidget(self.phoneEdit)
        self.phoneLabel.hide()
        self.form.addRow(self.section_title('1. О вас'))
        for title, field in [('Фамилия и имя', self.nameEdit), ('Телефон для связи', self.phoneEdit),
                             ('Дата рождения', self.birthEdit), ('Город проживания', self.cityEdit),
                             ('Условия проживания', self.housingCombo)]:
            self.form.addRow(title, field)
        self.verticalLayout.insertLayout(2, self.form)
        self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.reasonLabel),
                                         self.section_title('2. О будущем доме'))
        self.reasonLabel.setText('Расскажите, как будете заботиться о питомце')
        self.reasonEdit.setPlaceholderText('Где он будет жить? Кто будет за ним ухаживать? Есть ли дома другие животные?')
        self.reasonHint = QLabel('Не менее 20 символов')
        self.reasonHint.setStyleSheet('color:#526E90;font-size:12px;')
        self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.reasonEdit) + 1, self.reasonHint)
        self.reasonEdit.textChanged.connect(self.update_reason_hint)
        self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.sendBtn),
                                         self.section_title('3. Подтверждения'))
        self.sendBtn.setText('Отправить заявку в приют')
        self.backBtn.setText('Назад')
        self.permissionCheck = QCheckBox('Проживающие со мной согласны; при аренде содержание животного разрешено')
        self.careCheck = QCheckBox('Готов(а) обеспечить уход, ветеринарную помощь и предотвращать нежелательное потомство')
        self.contractCheck = QCheckBox('Понимаю: заявка предварительная, передача оформляется отдельно с приютом')
        self.consentBtn = QPushButton('Открыть отдельное согласие на обработку данных')
        self.consentBtn.clicked.connect(self.show_consent)
        self.consentCheck = QCheckBox('Даю отдельное согласие на обработку данных из анкеты '
                                      '(станет доступно после прочтения согласия выше)')
        self.consentCheck.setEnabled(False)
        self.consentCheck.setToolTip('Сначала откройте «Согласие на обработку данных» и прочитайте его')
        for widget in (self.permissionCheck, self.careCheck, self.contractCheck, self.consentBtn, self.consentCheck):
            self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.sendBtn), widget)
        note = QLabel('Для учебной демонстрации используйте вымышленные данные.')
        note.setWordWrap(True)
        note.setStyleSheet('color:#6B7A8C;font-size:12px;')
        self.verticalLayout.insertWidget(self.verticalLayout.indexOf(self.sendBtn), note)
        self.sendBtn.clicked.connect(self.send)
        self.backBtn.clicked.connect(self.close_form)
        self.show_pet_name()
        # Кнопки и ошибка всегда видны, прокручивается только анкета.
        for action in (self.errorLabel, self.sendBtn, self.backBtn):
            self.verticalLayout.removeWidget(action)
            self.outerLayout.addWidget(action)
        self.photoLabel.setFixedSize(160, 115)
        self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.consentBtn.setText('Согласие на обработку данных')
        # Перенос длинных подтверждений не увеличивает ширину панели.
        for checkbox in (self.permissionCheck, self.careCheck, self.contractCheck, self.consentCheck):
            text = checkbox.text()
            checkbox.setText('')
            caption = QLabel(text)
            caption.setWordWrap(True)
            caption.setTextFormat(Qt.TextFormat.PlainText)
            caption.setBuddy(checkbox)
            checkbox.setAccessibleName(text)
            if checkbox is self.consentCheck:
                self.consentCaption = caption
            row = QHBoxLayout()
            row.addWidget(checkbox)
            row.addWidget(caption, 1)
            position = self.verticalLayout.indexOf(checkbox)
            self.verticalLayout.removeWidget(checkbox)
            self.verticalLayout.insertLayout(position, row)

    @staticmethod
    def section_title(text):
        label = QLabel(text)
        label.setStyleSheet('color:#2E659C;font-size:15px;font-weight:700;')
        return label

    def update_reason_hint(self):
        size = len(self.reasonEdit.toPlainText().strip())
        self.reasonHint.setText(f'{size} / 2000 символов. Минимум — 20.' if size < 20
                                else f'{size} / 2000 символов')

    def close_form(self):
        node = self.parentWidget()
        while node is not None:
            if node.objectName() == 'overlayBackground':
                node.close()
                return
            node = node.parentWidget()
        self.close()

    def available_pet(self):
        pet = record(test_data.PETS, self.pet_id)
        if pet is None:
            raise ValueError('питомец не найден; откройте каталог заново')
        shelter = record(test_data.USERS, pet.get('shelter_id'))
        if shelter is None or shelter.get('role') != 'shelter':
            raise ValueError('приют питомца недоступен')
        if pet.get('archived') or pet.get('status') != 'свободен':
            raise ValueError('питомец сейчас недоступен для передачи')
        return pet, shelter

    def show_pet_name(self):
        try:
            # гость видит форму, но данных профиля у него нет
            user = {} if is_guest(self.user) else valid_user(self.user)
            pet, shelter = self.available_pet()
            self.petLabel.setText(f"{pet['name']}\n{shelter['name']}")
            self.phoneEdit.setText(str(user.get('phone', '')))
            self.nameEdit.setText(str(user.get('name', '')))
            photo = ROOT / str(pet.get('photo') or '')
            pixmap = QPixmap(str(photo)) if photo.is_file() else QPixmap()
            if pixmap.isNull():
                # Не выдаём чужое фото за питомца: нейтральный значок проекта.
                pixmap = QPixmap(str(ROOT / 'images/free-icon-paw-672716.png'))
                self.photoLabel.setToolTip('Фотография питомца пока не добавлена')
            if not pixmap.isNull():
                self.photoLabel.setPixmap(pixmap.scaled(160, 115, Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation))
        except ERRORS as error:
            self.notify(str(error))
            self.sendBtn.setEnabled(False)

    def consent_text(self):
        _, shelter = self.available_pet()
        return (f"ОТДЕЛЬНОЕ СОГЛАСИЕ. УЧЕБНЫЙ ОБРАЗЕЦ {CONSENT_VERSION}\n\n"
                f"Получатель заявки в демонстрации: {shelter['name']}. Контакт: {shelter.get('phone', 'не указан')}.\n\n"
                'Цель: рассмотрение заявки на передачу выбранного животного и обратная связь.\n'
                'Данные: ФИО, дата рождения, телефон, город, условия проживания, текст анкеты, '
                'идентификаторы пользователя и питомца, подтверждения и дата согласия.\n'
                'Действия: сбор, запись, хранение в памяти текущего запуска, использование для рассмотрения '
                'заявки, предоставление выбранному приюту, удаление. Публикация данных не предусмотрена.\n'
                'Срок в прототипе: до завершения программы или отзыва согласия. '
                'Отзыв: обратитесь к выбранному приюту по указанному телефону; в демонстрации '
                'запись удаляется из test_data.ADOPTIONS. Отказ от согласия блокирует отправку анкеты.\n\n'
                'Перед настоящим запуском оператор должен указать полное юридическое наименование, '
                'адрес и канал приёма отзыва, установить сроки и порядок удаления, '
                'а разработчики обеспечить разграничение доступа и защиту данных. '
                'Этот образец не заменяет документы реального оператора.\n\n'
                'Основание: ст. 5 и 9 152-ФЗ. Подтверждение ухода: ст. 9, 11, 13 498-ФЗ. '
                'Отметка в анкете не заменяет договор передачи животного.')

    def show_consent(self):
        try:
            text = self.consent_text()
        except ERRORS as error:
            self.notify(str(error))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('Муртека · Отдельное согласие на обработку персональных данных')
        dialog.resize(640, 520)
        layout = QVBoxLayout(dialog)
        browser = QTextBrowser()
        browser.setPlainText(text)
        layout.addWidget(browser)
        button = QPushButton('Ознакомился(ась), вернуться к анкете')
        button.clicked.connect(dialog.accept)
        layout.addWidget(button)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.consent_read = True
            self.consentCheck.setEnabled(True)
            self.consentCheck.setToolTip('')
            caption = 'Даю отдельное согласие на обработку данных из анкеты'
            self.consentCaption.setText(caption)
            self.consentCheck.setAccessibleName(caption)

    def notify(self, text, success=False):
        self.errorLabel.setStyleSheet('color:#1F7A6F;' if success else 'color:#D95C45;')
        self.errorLabel.setText(('Готово: ' if success else 'Ошибка: ') + text)
        # Окно-предупреждение модальное: пока форма ещё не показана (ошибка при открытии),
        # оно «приклеивается» к невидимому окну и блокирует всё приложение. Тогда хватает надписи.
        if not success and self.isVisible():
            show_validation_popup(self, text)

    def require(self, condition, message, widget):
        if not condition:
            self.scrollArea.ensureWidgetVisible(widget)
            widget.setFocus()
            raise ValueError(message)

    def send(self):
        if is_guest(self.user):
            ask_login(self, 'отправить заявку на усыновление')
            return
        try:
            if self.sent:
                raise ValueError('заявка уже отправлена')
            user = valid_user(self.user)
            pet, shelter = self.available_pet()  # повторно: статус мог измениться
            name = ' '.join(self.nameEdit.text().split())
            self.require(bool(re.fullmatch(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*(?: [^\W\d_]+(?:[-’'][^\W\d_]+)*){1,5}", name)),
                         'укажите фамилию и имя буквами; отчество при наличии', self.nameEdit)
            today, born = QDate.currentDate(), self.birthEdit.date()
            self.require(born <= today.addYears(-18), 'Отправить заявку можно с 18 лет. Проверьте дату рождения.', self.birthEdit)
            city = self.cityEdit.text().strip()
            self.require(2 <= len(city) <= 120 and any(c.isalpha() for c in city), 'укажите город проживания (2–120 символов)', self.cityEdit)
            phone = self.phoneEdit.text()
            digits = re.sub(r'\D', '', phone)
            self.require(self.phoneEdit.hasAcceptableInput() and len(digits) == 11 and len(set(digits[1:])) > 1,
                         'введите полный телефон +7(999)999-99-99; не используйте одинаковые цифры', self.phoneEdit)
            self.require(self.housingCombo.currentIndex() > 0, 'выберите условия проживания', self.housingCombo)
            reason = self.reasonEdit.toPlainText().strip()
            self.require(20 <= len(reason) <= 2000 and any(c.isalpha() for c in reason),
                         'расскажите об опыте и условиях ухода: от 20 до 2000 символов', self.reasonEdit)
            for field, label in [(self.permissionCheck, 'подтвердите разрешение на содержание животного дома'),
                                 (self.careCheck, 'подтвердите готовность обеспечить уход и ветеринарную помощь'),
                                 (self.contractCheck, 'подтвердите, что понимаете порядок передачи животного'),
                                 (self.consentCheck, 'откройте отдельное согласие и отметьте согласие на обработку данных')]:
                self.require(field.isChecked(), label, field)
            self.require(self.consent_read, 'прочитайте отдельное согласие', self.consentBtn)
            rows = test_data.ADOPTIONS
            record(rows, None)  # проверяем структуру списка до изменения
            for row in rows:
                if type(row.get('id')) is not int or any(k not in row for k in ('pet_id', 'user_id', 'status')):
                    raise ValueError('данные заявок повреждены; отправка отменена')
                if row['pet_id'] == self.pet_id and row['user_id'] == user['id'] and row['status'] in ('ожидает', 'одобрено', 'одобрена'):
                    raise ValueError('вы уже отправили действующую заявку на этого питомца')
            consent = self.consent_text()
            # reason остаётся совместимым с кабинетом приюта: в нём видна вся анкета.
            summary = (f"Заявитель: {name}\nДата рождения: {born.toString('dd.MM.yyyy')}\nГород: {city}\n"
                       f"Жильё: {self.housingCombo.currentText()}\nОб опыте и уходе: {reason}\n"
                       'Разрешение на содержание и обязанности по уходу подтверждены. Согласие на обработку данных получено отдельно.')
            rows.append({'id': test_data.next_id(rows),
                'pet_id': pet['id'], 'user_id': user['id'], 'reason': summary, 'phone': phone, 'status': 'ожидает',
                'submitted_on': datetime.now().date().isoformat(), 'applicant_name': name, 'birth_date': born.toString(Qt.DateFormat.ISODate), 'city': city,
                'housing': self.housingCombo.currentText(), 'care_confirmed': True, 'housing_confirmed': True,
                'preliminary_confirmed': True, 'consent': {'accepted': True, 'version': CONSENT_VERSION,
                    'timestamp': datetime.now(timezone.utc).isoformat(), 'text': consent, 'shelter_id': shelter['id']}})
            self.sent = True
            self.sendBtn.setEnabled(False)
            self.notify('анкета передана приюту. Дождитесь ответа перед оформлением передачи.', True)
            from request_events import submitted
            submitted(self, rows[-1])
        except ERRORS as error:
            self.notify(str(error))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    from fonts import load_fonts
    load_fonts()
    window = AdoptionWindow(test_data.USERS[2], 2)
    window.show()
    sys.exit(app.exec())
