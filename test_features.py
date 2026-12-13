from test_critical import TempDatabase
from unittest.mock import patch
import test_data as data
import db
from inbox import Complaints, notices
from account import replace_password
from shelter import ShelterWindow
from applications import ApplicationsWindow
from pet_card import PetCardWindow
from catalog import CatalogWindow
from PyQt6.QtWidgets import QToolButton
from datetime import date, timedelta
import decisions


class Features(TempDatabase):
    def test_pet_card_fits_without_outer_scroll(self):
        from my_pets import MyPetsWindow
        from PyQt6.QtWidgets import QScrollArea
        w = MyPetsWindow(self.s)
        self.addCleanup(w.close)
        w.resize(1000, 650)
        w.show()
        self.pet['description'] = 'Описание питомца. ' * 80
        w.petsTable.selectRow(0)
        w.open_card()
        panel = w._form_overlay
        card = panel.form
        self.app.processEvents()
        self.assertFalse(panel.findChildren(QScrollArea))
        self.assertTrue(card.descriptionEdit.isReadOnly())
        card.editBtn.click()
        card.nameEdit.clear()
        card.saveBtn.click()
        self.app.processEvents()
        for widget in (card.nameEdit, card.ageUnit, card.availability, card.saveBtn, card.errorLabel):
            self.assertTrue(widget.isVisible())
            self.assertTrue(panel.rect().contains(widget.mapTo(panel, widget.rect().bottomRight())))
        self.assertEqual(card.availability.width(), card.photoLabel.width())

    def test_notice_reading(self):
        for user in (self.u, self.s):
            data.COMPLAINTS.extend(dict(id=i, user_id=user['id'], status='Решена',
                                        reply='Ответ ' * 50) for i in (101, 102))
            w = CatalogWindow(user)
            self.addCleanup(w.close)
            w.show()
            bell = next(b for b in w.findChildren(QToolButton) if b.text().startswith('Уведомления'))
            before = bell.text()
            bell.click()
            feed = w._form_overlay.form
            self.assertEqual(before, bell.text())
            feed.new_btn.click()
            self.app.processEvents()
            self.assertEqual(feed.scrollArea.horizontalScrollBar().maximum(), 0)
            key, row, button = feed.items[0]
            button.click()
            self.assertIn(key, user['seen_notices'])
            self.assertTrue(row.isHidden())
            self.assertNotEqual(before, bell.text())
            feed.read_all.click()
            self.assertEqual(bell.text(), 'Уведомления')
            self.assertFalse(feed.empty.isHidden())
            w._form_overlay.close_panel()
            bell.click()
            self.assertFalse(w._form_overlay.form.read_all.isVisible())
            w.close()

    def test_catalog_selection_reset(self):
        from my_pets import MyPetsWindow
        for w in (CatalogWindow(self.s), MyPetsWindow(self.s)):
            self.addCleanup(w.close)
            w.show()
            w.petsTable.selectRow(0)
            w.open_card()
            w._form_overlay.close_panel()
            self.assertEqual(w.petsTable.currentRow(), -1)
            w.petsTable.selectRow(0)
            w.hide()
            w.show()
            self.assertFalse(w.petsTable.selectedIndexes())
            self.assertEqual(w.petsTable.currentRow(), -1)

    def test_shelter_pet_table(self):
        from my_pets import MyPetsWindow
        from PyQt6.QtWidgets import QLabel
        home = CatalogWindow(self.s)
        own = MyPetsWindow(self.s)
        for w in (home, own):
            self.addCleanup(w.close)
            w.resize(1170, 800)
            w.show()
        self.app.processEvents()
        table = own.petsTable
        for col in range(6):
            self.assertEqual(table.horizontalHeaderItem(col).text(), home.petsTable.horizontalHeaderItem(col).text())
        def visible_columns(t):
            return [t.horizontalHeader().logicalIndex(i) for i in range(t.columnCount())
                    if not t.isColumnHidden(t.horizontalHeader().logicalIndex(i))]
        self.assertEqual(visible_columns(table), visible_columns(home.petsTable))
        own.searchEdit.setText(self.pet['breed'])
        self.assertEqual(table.rowCount(), 1)
        table.selectRow(0)
        own.open_card()
        self.assertEqual(own._form_overlay.form.pet_id, self.pet['id'])
        own._form_overlay.close_panel()
        self.pet['archived'] = True
        own.load_pets()
        self.assertIn('В архиве', [l.text() for l in table.cellWidget(0, 1).findChildren(QLabel)])
        own.freeCheck.setChecked(True)
        self.assertEqual(table.rowCount(), 0)

    def test_application_columns_fit(self):
        for user in (self.u, self.s):
            w = ApplicationsWindow(user)
            self.addCleanup(w.close)
            w.show()
            for width in (1000, 1170, 1700, 2048, 1000):
                w.resize(width, 650 if width < 1300 else 1000)
                for rows in (2, 20):
                    w.table.setRowCount(rows)
                    self.app.processEvents()
                    self.app.processEvents()
                    table = w.table
                    self.assertFalse(table.horizontalScrollBar().isVisible())
                    self.assertLessEqual(table.horizontalHeader().length(), table.viewport().width())
                    self.assertEqual(table.horizontalScrollBar().maximum(), 0)

    def test_clear_favorites(self):
        self.u['favorites'] = [1]
        db.save()
        w = CatalogWindow(self.u)
        self.addCleanup(w.close)
        w.show()
        w.favorites.click()
        w.searchEdit.setText('missing')
        w.reset_filters()
        self.assertTrue(w.favorites.isChecked())
        self.assertEqual(w.petsTable.rowCount(), 1)
        w.clearFavoritesBtn.click()
        self.assertEqual(self.u['favorites'], [1])
        w._message_overlay.accept()
        self.assertTrue(w.favorites.isChecked())
        self.assertEqual(w.petsTable.rowCount(), 0)
        db.save()
        db.init()
        self.assertFalse(data.USERS[1].get('favorites'))
        w.btnCatalog.click()
        self.assertEqual(w.petsTable.rowCount(), 1)
        w.favorites.click()
        self.assertEqual(w.petsTable.rowCount(), 0)

    def test_table_scale(self):
        for cls in (ApplicationsWindow, CatalogWindow):
            w = cls(self.u)
            self.addCleanup(w.close)
            w.show()
            table = w.table if cls is ApplicationsWindow else w.petsTable
            for width, height, expected in [(1000, 650, 118), (1700, 1000, 142), (1000, 650, 118)]:
                w.resize(width, height)
                self.app.processEvents()
                self.assertEqual(table.verticalHeader().defaultSectionSize(), expected)

    def test_workspace_navigation(self):
        from navigation import Workspace
        from PyQt6.QtWidgets import QLabel
        self.u['favorites'] = [1]
        home = CatalogWindow(self.u)
        host = Workspace(home)
        self.addCleanup(host.close)
        host.resize(1550, 980)
        host.show()
        self.app.processEvents()
        for key in ('btnMyApplications', 'btnFavorites', 'btnShelters', 'btnStats', 'btnCatalog'):
            getattr(host.currentWidget(), key).click()
            self.app.processEvents()
            page = host.currentWidget()
            self.assertIs(page.window(), host)
            self.assertEqual([b for b in page.menu_buttons if b.isChecked()], [getattr(page, key)])
            self.assertEqual(page.header.mapTo(host, page.header.rect().center()).y(),
                             page.logo.mapTo(host, page.logo.rect().center()).y())
            if key == 'btnMyApplications':
                self.assertEqual(page.table.horizontalHeaderItem(5).text(), 'Обо мне')
                self.assertEqual(page.table.item(0, 5).text(), self.pet['description'] or '—')
                name = page.table.cellWidget(0, 1).findChild(QLabel)
                self.assertEqual(name.styleSheet(), home.petsTable.cellWidget(0, 1).findChild(QLabel).styleSheet())
            if key == 'btnFavorites':
                page.clearFavoritesBtn.click()
                page._message_overlay.accept()
        self.assertIs(host.currentWidget(), home)
        home.btnFavorites.click()
        self.assertEqual(host.currentWidget().petsTable.rowCount(), 0)
        host.currentWidget().btnCatalog.click()
        self.assertIs(host.currentWidget(), home)
        self.assertTrue(home.btnCatalog.isChecked())
        self.assertFalse(home.favorites.isChecked())

    def test_password(self):
        self.u.update(password='Example123', recovery_digest='legacy')
        with self.assertRaises(ValueError):
            replace_password(self.u, 'Wrong', 'Example234', 'Example234')
        replace_password(self.u, 'Example123', 'Example234', 'Example234')
        db.save()
        db.init()
        self.assertEqual(data.USERS[1]['password'], 'Example234')
        self.assertNotIn('recovery_digest', data.USERS[1])

    def test_archive(self):
        data.RENTALS.clear()
        data.ADOPTIONS.clear()
        w = PetCardWindow(self.s, 1)
        w.enable_edit_mode()
        w.ageUnit.setCurrentIndex(1)
        w.ageEdit.setText('4')
        w.archive.setChecked(True)
        w.save()
        self.assertTrue(self.pet['archived'])
        db.save()
        db.init()
        self.assertEqual(data.pet_age(data.PETS[0]), '4 мес.')
        self.assertEqual(CatalogWindow(self.u).petsTable.rowCount(), 0)
        w = PetCardWindow(self.s, 1)
        w.enable_edit_mode()
        w.archive.setChecked(False)
        w.availability.setCurrentIndex(1)
        w.save()
        self.assertEqual(data.PETS[0]['status'], 'временно недоступен')
        self.assertEqual(CatalogWindow(self.u).petsTable.rowCount(), 1)

    def test_extend(self):
        decisions.approve(self.s, 'rental', self.r)
        decisions.extend(self.s, self.r, 7)
        self.assertEqual(self.r['date_to'], (date.today()+timedelta(days=14)).isoformat())
        self.assertIn('продлена', str(list(notices(self.u))))

    def test_history(self):
        w = ApplicationsWindow(self.s)
        w.table.selectRow(0)
        with patch('applications.QInputDialog.getMultiLineText',return_value=('Причина',True)):
            w.reject_request()
        decisions.reject(self.s, self.a, 'Отказ')
        for user in (self.s,self.u):
            win = ApplicationsWindow(user, 2)
            win.show()
            for i in range(2):
                win.table.selectRow(i)
                win.open_request_card()
                self.assertEqual(win._form_overlay.form.request['decision_reason'], ('Причина','Отказ')[i])
                win._form_overlay.close_panel()
            win.close()
            win = ShelterWindow(user)
            win.show()
            buttons = {b.text():b for b in win.findChildren(QToolButton)}
            buttons['Сменить пароль'].click()
            self.assertIsNotNone(win._form_overlay)
            win.close()

    def test_complaint(self):
        data.add_complaint(1,2,'Demo','Example')
        self.assertFalse(Complaints(self.u).rows)
        mod = dict(id=3,role='user',moderator=True)
        w = Complaints(mod)
        w.status.setCurrentText('Решена')
        w.reply.setPlainText('Готово')
        w.update_case()
        db.save()
        db.init()
        self.assertIn('Готово', str(list(notices(self.u))))

    def test_catalog_table(self):
        w = CatalogWindow(self.u)
        w.show()
        w.petsTable.selectRow(0)
        w.open_card()
        w._form_overlay.form.favoriteBtn.click()
        w._form_overlay.close_panel()
        self.assertEqual(w.petsTable.currentRow(), -1)
        self.assertFalse(w.petsTable.selectedIndexes())
        w.favorites.click()
        self.assertEqual(w.petsTable.rowCount(), 1)
        w.petsTable.selectRow(0)
        self.assertEqual(w.get_selected_pet_id(), self.pet['id'])
        w.open_card()
        button = w._form_overlay.form.favoriteBtn
        button.click()
        self.assertIn('Добавить', button.text())
        self.assertEqual(w.countLabel.text(), '0')
        self.assertIs(w.pages.currentWidget(), w.empty)
        button.click()
        self.assertIn('Убрать', button.text())
        self.assertEqual(w.countLabel.text(), '1')
        self.assertEqual(w.petsTable.rowCount(), 1)
        w._form_overlay.close_panel()
        w.searchEdit.setText('missing')
        self.assertIs(w.pages.currentWidget(), w.empty)
        w.resetBtn.click()
        self.assertIs(w.pages.currentWidget(), w.petsTable)
        db.save()
        db.init()
        self.assertEqual(data.USERS[1]['favorites'], [1])
        w.close()

    def test_header_tools(self):
        from my_pets import MyPetsWindow
        from shelters_cat import SheltersWindow
        from login import GUEST_USER
        for user in (self.u, self.s, GUEST_USER, dict(self.u, moderator=True)):
            sections = [CatalogWindow, SheltersWindow]
            if user['role'] != 'guest':
                sections.extend([ShelterWindow, ApplicationsWindow])
            if user['role'] == 'shelter':
                sections.append(MyPetsWindow)
            for section in sections:
                w = section(user)
                w.resize(1000, 650)
                w.show()
                self.app.processEvents()
                self.assertFalse(w.statusBar().isVisible())
                if user['role'] == 'guest':
                    self.assertEqual(w.headerTools.count(), 0)
                else:
                    bell = w.headerTools.itemAt(w.headerTools.count() - 1).widget()
                    self.assertTrue(bell.text().startswith('Уведомления'))
                    self.assertTrue(bell.isVisible())
                    bell.click()
                    self.assertIsNotNone(w._form_overlay)
                    w._form_overlay.close_panel()
                w.close()

    def test_application_filters_and_actions(self):
        other = dict(self.pet, id=22, name='Ромашка')
        data.PETS.append(other)
        second = dict(self.r, id=2, pet_id=22, submitted_on='2026-12-10')
        data.RENTALS.append(second)
        w = ApplicationsWindow(self.s)
        w.show()
        w.searchEdit.setText('РОМАШ')
        self.assertEqual(w.table.rowCount(), 1)
        self.assertEqual(w.table.item(0, 3).text(), '10.12.2026')
        w.table.selectRow(0)
        w.approveBtn.click()
        self.assertEqual(second['status'], 'одобрено')
        self.assertEqual(self.r['status'], 'ожидает')
        self.assertIn('2', w.btnRequests.text())
        w.tabs.setCurrentIndex(1)
        self.assertEqual(w.table.rowCount(), 1)
        w.tabs.setCurrentIndex(3)
        w.searchEdit.clear()
        w.kind.setCurrentIndex(2)
        self.assertEqual(w.table.rowCount(), 1)
        self.assertEqual(w.rows[0][0], 'adoption')
        w.close()

    def test_separate_sections(self):
        import navigation
        for user in (self.s, self.u):
            profile = ShelterWindow(user)
            profile.showMaximized()
            self.app.processEvents()
            self.assertTrue(profile.summary.isVisible())
            menu = profile.btnRequests if user is self.s else profile.btnMyApplications
            self.assertTrue(menu.isVisible())
            with patch.object(navigation, 'swap_window') as swap:
                menu.click()
                page = swap.call_args.args[1]
                self.assertIsInstance(page, ApplicationsWindow)
                self.assertFalse(hasattr(page, 'profileWidget'))
                page.btnStats.click()
                self.assertIsInstance(swap.call_args.args[1], ShelterWindow)
            profile.close()
