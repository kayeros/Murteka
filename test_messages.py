from test_critical import TempDatabase
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QToolButton
from catalog import CatalogWindow
from applications import ApplicationsWindow
from shelters_cat import SheltersWindow
from navigation import Workspace
from messages import ChatPanel, can_chat, send_message, unread, threads
import test_data as data
import db


class ChatTests(TempDatabase):
    def setUp(self):
        super().setUp()
        self.other = dict(self.s, id=3, name='Другой приют', login='second')
        data.USERS.append(self.other)

    def test_chat_photo(self):
        from messages import ChatPhoto, prepare_photo
        from types import SimpleNamespace
        from unittest.mock import patch
        chat = ChatPanel(SimpleNamespace(user=self.s,refresh_chat=lambda:None),{})
        chat.choose(3)
        with patch('PyQt6.QtWidgets.QFileDialog.getOpenFileName',return_value=('images/logo.png','')):
            chat.pick_photo()
        self.assertTrue(chat.sendBtn.isEnabled())
        chat.choose(None)
        self.assertFalse(chat.sendBtn.isEnabled())
        chat.choose(3)
        chat.send()
        self.assertFalse(chat.photos)
        self.assertTrue(chat.findChildren(ChatPhoto))
        db.save()
        data.MESSAGES.clear()
        db.init()
        self.assertEqual(data.MESSAGES[-1]['photo_data'],prepare_photo('images/logo.png'))
        with self.assertRaises(ValueError):
            prepare_photo('messages.py')

    def test_permissions_and_storage(self):
        data.USERS.append(dict(self.u, id=4, login='visitor'))
        for sender, peer in [(self.u, 2), (self.s, 1), (self.other, 2), (self.u, 3),
                             (dict(role='guest'), 1)]:
            with self.assertRaises(ValueError):
                send_message(sender, peer, 'Привет')
        for body in ('   ', 'x'*2001):
            with self.assertRaises(ValueError):
                send_message(self.s, 3, body)
        send_message(self.s, 3, 'Добрый день')
        send_message(self.u, 1, 'Когда можно приехать?')
        self.assertEqual(len(threads(self.u)[1]), 1)
        self.assertEqual(len(threads(self.other)[1]), 1)
        db.save()
        data.MESSAGES.clear()
        db.init()
        self.assertEqual(len(data.MESSAGES), 2)
        self.assertEqual(list(unread(self.other))[0][1][0]['body'], 'Добрый день')
        data.ADOPTIONS.clear()
        data.RENTALS.clear()
        self.assertFalse(can_chat(self.u, 1))
        self.assertFalse(can_chat(self.s, 2))

    def test_direct_chat(self):
        peer = dict(self.u, id=4, login='visitor', nick='AnotherPerson')
        data.USERS.append(peer)
        data.ADOPTIONS.clear()
        data.RENTALS.clear()
        send_message(self.u, 4, 'Привет')
        self.assertEqual(list(unread(peer))[0][0], self.u['id'])
        send_message(peer, self.u['id'], 'Добрый день')
        self.assertEqual(len(threads(self.u)[4]), 2)
        self.assertFalse(list(unread(self.s)))

    def test_notification_and_reply(self):
        send_message(self.u, 1, 'Здравствуйте')
        home = CatalogWindow(self.s)
        host = Workspace(home)
        self.addCleanup(host.close)
        host.show()
        self.assertIn('1', home.chatButton.text())
        home.chatButton.click()
        self.assertIs(host.currentWidget(), home)
        chat = home._form_overlay.form
        self.assertIsInstance(chat, ChatPanel)
        self.assertEqual(chat.peer, 2)
        self.assertEqual(home.chatButton.text(), 'Чат')
        self.assertTrue(data.MESSAGES[0].get('read_at'))
        chat.entry.setText('Б'*2000)
        QTest.keyClick(chat.entry, Qt.Key.Key_Return)
        for _ in range(5):
            self.app.processEvents()
        self.assertEqual(len(data.MESSAGES), 2)
        self.assertEqual(chat.bubbles[-1].verticalScrollBar().maximum(), 0)
        self.assertEqual(chat.bubbles[-1].horizontalScrollBar().maximum(), 0)
        bar = chat.scroll.verticalScrollBar()
        self.assertEqual(bar.value(), bar.maximum())
        db.save()
        db.init()
        self.assertFalse(list(unread(self.s)))
        self.assertTrue(list(unread(self.u)))

    def test_sections(self):
        for page in (ApplicationsWindow(self.u), ApplicationsWindow(self.s), SheltersWindow(self.s)):
            host = Workspace(page)
            self.addCleanup(host.close)
            host.resize(1000, 650)
            host.show()
            if isinstance(page, ApplicationsWindow):
                page.table.selectRow(0)
                peer = 2 if page.shelter else 1
            else:
                peer = 3
                page.sheltersList.setCurrentRow(page.shelter_ids.index(peer))
            self.app.processEvents()
            self.assertTrue(page.chatBtn.isVisible())
            page.chatBtn.click()
            chat = page._form_overlay.form
            self.assertEqual(chat.peer, peer)
            chat.entry.setText('Черновик')
            page._form_overlay.close_panel()
            self.assertIs(host.currentWidget(), page)
            page.chatButton.click()
            chat = page._form_overlay.form
            chat.choose(peer)
            self.assertEqual(chat.entry.text(), 'Черновик')
            chat.searchEdit.setText('Другой')
            self.assertEqual(chat.people.count(), int(page.user is self.s))
            host.close()

    def test_application_chat(self):
        from rental import RentalWindow
        from overlay import show_form
        from messages import dialog_threads
        from inbox import notices
        import decisions
        data.RENTALS.clear()
        data.ADOPTIONS.clear()
        home = CatalogWindow(self.u)
        host = Workspace(home)
        self.addCleanup(host.close)
        host.show()
        form = RentalWindow(self.u, self.pet['id'])
        show_form(home, form, 'Опека')
        form.agreeCheckBox.setChecked(True)
        form.sendBtn.click()
        chat = home._form_overlay.form
        self.assertEqual(chat.peer, self.s['id'])
        self.assertEqual(home.chatButton.text(), 'Чат')
        chat.entry.setText('Когда можно приехать?')
        chat.sendBtn.click()
        other = CatalogWindow(self.s)
        window = Workspace(other)
        self.addCleanup(window.close)
        window.show()
        other.chatButton.click()
        self.assertEqual(other._form_overlay.form.peer, self.u['id'])
        self.assertEqual(other.chatButton.text(), 'Чат')
        decisions.reject(self.s, data.RENTALS[0], 'Нужна встреча')
        db.save()
        db.init()
        history = dialog_threads(self.u)[self.s['id']]
        self.assertEqual(len(history), 3)
        self.assertIn('Дождитесь ответа', history[0]['body'])
        self.assertEqual(history[1]['body'], 'Когда можно приехать?')
        self.assertIn('Нужна встреча', history[2]['body'])
        self.assertTrue(history[2]['fresh'])
        self.assertFalse(dialog_threads(self.other)[self.s['id']])
        self.assertIn('Нужна встреча', str(list(notices(self.u))))

    def test_adoption_events(self):
        from request_events import record_event, events_for
        import decisions
        record_event(self.a, 'ожидает')
        decisions.approve(self.s, 'adoption', self.a)
        events = list(events_for(self.u))
        self.assertTrue(any('Усыновление' in e['title'] and 'одобрена' in e['body'] for e in events))
        self.assertTrue(any('уже усыновлён' in e['body'] for e in events))

    def test_notification_sound(self):
        from unittest.mock import patch
        import notification_sound as sound
        with patch.object(sound,'play_meow') as play, patch.object(sound,'enabled',return_value=True) as enabled:
            previous = sound.incoming(self.u)
            send_message(self.u, self.s['id'], 'Исходящее')
            sound.notify(self.u, previous)
            play.assert_not_called()
            for body in ('Первое', 'Второе'):
                send_message(self.s, self.u['id'], body)
            sound.notify(self.u, previous)
            play.assert_called_once()
            previous = sound.incoming(self.u)
            sound.notify(self.u, previous)
            play.assert_called_once()
            enabled.return_value = False
            send_message(self.s, self.u['id'], 'Без звука')
            sound.notify(self.u, previous)
            play.assert_called_once()
