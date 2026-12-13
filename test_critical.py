"""Регрессионные проверки на изолированной базе, без пользовательских файлов."""
import os
import sqlite3
import subprocess
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt6.QtWidgets import QApplication, QFileDialog
import db
import decisions
import test_data as data
from my_pets import MyPetsWindow
from pet_card import PetCardWindow
from requests_form import RequestFormWindow
from shelter import ShelterWindow
from applications import ApplicationsWindow


class TempDatabase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.multiple(db, DB_PATH=self.root/'test.db', OLD_DB_PATH=self.root/'old.db',
                                         _revision=None, _last_saved=None))
        self.s = dict(id=1, name='Demo', role='shelter', login='Demo', phone='123')
        self.u = dict(id=2, name='User', role='user', login='User', phone='123')
        self.pet = dict(id=1, shelter_id=1, name='Demo', kind='Кошка', age=2, breed='Mix',
                        description='', status='свободен', sex='ж')
        self.r = dict(id=1, pet_id=1, user_id=2, status='ожидает', date_from=date.today().isoformat(),
                      date_to=(date.today()+timedelta(days=7)).isoformat())
        self.a = dict(id=1, pet_id=1, user_id=2, status='ожидает', phone='123', reason='Demo')
        self.enterContext(patch.multiple(data, USERS=[self.s, self.u], PETS=[self.pet], RENTALS=[self.r],
                                         ADOPTIONS=[self.a], REVIEWS=[], COMPLAINTS=[], MESSAGES=[]))
        db.init()


class CriticalTests(TempDatabase):
    def test_account_phone(self):
        from register import RegisterWindow
        self.s['phone'] = '8 (912) 111 11 11'
        self.u['phone'] = '+7(912)222-22-22'
        db.save()
        for shelter in (False, True):
            form = RegisterWindow(None)
            form.shelterRadio.setChecked(shelter)
            form.nameEdit.setText('Тест')
            form.loginEdit.setText('NewLogin')
            form.passwordEdit.setText('pass123')
            form.password2Edit.setText('pass123')
            form.phoneEdit.setText('+7(912)111-11-11')
            form.register()
            self.assertIn('уже привязан', form.errorLabel.text())
            self.assertEqual(len(data.USERS), 2)
        self.s['phone'] = '+7(912)111-11-11'
        for account, other in ((self.s, self.u), (self.u, self.s)):
            profile = ShelterWindow(account)
            profile.editProfileBtn.click()
            read = profile.read_shelter_form if account is self.s else profile.read_user_form
            profile.editPhone.setText(account['phone'])
            read()
            profile.editPhone.setText(other['phone'])
            with self.assertRaisesRegex(ValueError, 'уже привязан'):
                read()
        self.s['phone'] = self.u['phone']
        with self.assertRaisesRegex(ValueError, 'уже привязан'):
            db.save()

    def test_review_photo_upgrade(self):
        from contextlib import closing
        with closing(sqlite3.connect(db.DB_PATH)) as con, con:
            con.execute('DROP TABLE reviews')
            con.execute('CREATE TABLE reviews (id INTEGER PRIMARY KEY, shelter_id INTEGER, '
                        'user_id INTEGER, rating INTEGER, text TEXT, extra TEXT, pos INTEGER)')
            con.execute("INSERT INTO reviews VALUES(1,1,2,5,'Отлично',NULL,0)")
        db.init()
        photo = Path('images/logo.png').read_bytes()
        data.REVIEWS[0]['photo_data'] = photo
        db.save()
        data.REVIEWS.clear()
        db.init()
        self.assertEqual(data.REVIEWS[0]['photo_data'], photo)
        self.assertEqual(data.REVIEWS[0]['text'], 'Отлично')

    def test_other_writer(self):
        subprocess.run([sys.executable, '-c', """
from pathlib import Path
import sys, db
db.DB_PATH = Path(sys.argv[1])
db.OLD_DB_PATH = db.DB_PATH
db.init()
db.test_data.PETS.append(dict(db.test_data.PETS[0], id=888))
db.save()
""", str(db.DB_PATH)], check=True)
        self.u['about'] = 'Unrelated change'
        with self.assertRaises(sqlite3.DatabaseError):
            db.save()
        db.init()
        self.assertIsNotNone(data.find_by_id(data.PETS, 888))

    def test_failed_write_can_retry(self):
        self.pet['age'] = 4
        with patch.object(db, '_connect', side_effect=sqlite3.OperationalError('busy')):
            with self.assertRaises(sqlite3.OperationalError):
                db.save()
        self.assertTrue(db.save())
        db.init()
        self.assertEqual(data.PETS[0]['age'], 4)

    def test_import(self):
        w = MyPetsWindow(self.s)
        path = self.root/'pets.csv'
        header = 'id;name;kind;age;sex\n'
        row = '8;Demo;Собака;3;м\n'
        with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(path), '')):
            path.write_text(header+row+row, encoding='utf8')
            w.load_from_csv()
            self.assertEqual(len(data.PETS), 1)
            path.write_text(header+row, encoding='utf8')
            w.load_from_csv()
            w.load_from_csv()
            w.load_pets()
            self.assertEqual(w.petsTable.rowCount(), 2)
        db.save()
        db.init()
        self.assertEqual(data.find_by_id(data.PETS, 8)['sex'], 'м')
        with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(path), '')):
            w.save_to_csv()
        self.assertIn('sex', path.read_text(encoding='utf-8-sig').splitlines()[0])

    def test_expired(self):
        self.r.update(date_from='2020-01-01', date_to='2020-01-07')
        w = ApplicationsWindow(self.s)
        w.table.selectRow(0)
        w.approve_request()
        self.assertEqual(self.r['status'], 'ожидает')
        form = RequestFormWindow(self.s, 'rental', 1)
        with patch('requests_form.show_warning') as warning:
            form.approve_request()
            warning.assert_called_once()
        self.assertEqual(self.pet['status'], 'свободен')

    def test_import_confirmation_and_ownership(self):
        w = MyPetsWindow(self.s)
        w.show()
        path = self.root/'update.csv'
        header = 'id;shelter_id;name;kind;age\n'
        with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(path), '')):
            path.write_text(header+'1;99;Other;Кошка;4\n', encoding='utf8')
            w.load_from_csv()
            self.assertEqual(self.pet['name'], 'Demo')
            path.write_text(header+'1;1;Updated;Кошка;4\n', encoding='utf8')
            w.load_from_csv()
            self.assertEqual(self.pet['name'], 'Demo')
            w._message_overlay.accept()
            self.assertEqual(self.pet['name'], 'Updated')
            self.assertEqual(self.pet['sex'], 'ж')
        w.close()

    def test_adoption(self):
        data.ADOPTIONS.append(dict(self.a, id=2))
        form = RequestFormWindow(self.s, 'adoption', 1)
        with patch.object(form, 'finish'):
            form.approve_request()
        db.save()
        db.init()
        self.assertEqual(data.PETS[0]['status'], 'усыновлён')
        self.assertEqual(data.RENTALS[0]['status'], 'отклонено')
        self.assertEqual([a['status'] for a in data.ADOPTIONS], ['одобрено', 'отклонено'])

    def test_return_in_history(self):
        w = ApplicationsWindow(self.s)
        w.table.selectRow(0)
        w.approve_request()
        self.assertEqual(self.pet['status'], 'на опеке')
        self.r['date_to'] = date.today().isoformat()
        self.assertEqual(decisions.rental_status(self.r), 'Ожидается возврат')
        w.show()
        w.tabs.setCurrentIndex(1)
        w.table.selectRow(0)
        w.returnBtn.click()
        self.assertEqual(self.pet['status'], 'на опеке')
        w._message_overlay.accept()
        w.close()
        db.save()
        db.init()
        self.assertEqual(data.RENTALS[0]['status'], 'завершена')
        self.assertEqual(data.PETS[0]['status'], 'свободен')

    def test_legacy_return(self):
        self.pet['status'] = 'на опеке'
        data.RENTALS.clear()
        w = PetCardWindow(self.s, 1)
        w.show()
        w.returnBtn.click()
        w._message_overlay.accept()
        self.assertEqual(self.pet['status'], 'свободен')
        w.close()


if __name__ == '__main__':
    unittest.main()
