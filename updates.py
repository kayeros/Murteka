"""Обновления Windows с официального сайта Муртеки."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
from urllib.request import build_opener
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt, QTimer, QObject, pyqtSignal
import subprocess
import os
import online
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton, QProgressBar, QVBoxLayout, QWidget
from online import NoRedirect
from overlay import show_form

VERSION = '1.3.10'
RELEASE_NOTES = (
    '• Пароль можно показать при входе и регистрации.\n'
    '• В «Обратной связи» можно отправлять обращения с фото.\n'
    '• Питомцев можно сортировать по возрасту или приюту.'
)
BASE = 'https://murteka.pythonanywhere.com/updates/'
pool = ThreadPoolExecutor(1)


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,5}(?:\.[0-9]{1,5}){2}', value):
        raise ValueError
    return tuple(map(int, value.split('.')))


def verify(info, *args):
    message = '{version}|{size}|{sha256}'.format(**info)
    tool = Path(__file__).with_name('VerifyRelease.exe')
    subprocess.run([str(tool), message, info['signature'], *args], check=True, timeout=30)


def restart(info, path):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Uninstall\Murteka') as key:
        root = Path(winreg.QueryValueEx(key,'InstallLocation')[0])
    if not root.samefile(Path(__file__).resolve().parent.parent) or not (root/'Uninstall.exe').is_file():
        raise ValueError
    launcher = os.environ['MURTEKA_LAUNCHER']
    if int(launcher) != os.getppid():
        raise ValueError
    if online.session:
        online.session.flush()
        if online.session.active and online.session.api.token and online.snapshot()!=online.session.base:
            raise OSError
    verify(info, str(path), launcher)
    QApplication.instance().quit()


def check():
    with build_opener(NoRedirect).open(BASE+'latest.json', timeout=20) as response:
        info = json.loads(response.read(8193))
    if not isinstance(info, dict) or type(info.get('size')) is not int or not 0 < info['size'] <= 150_000_000:
        raise ValueError
    if not re.fullmatch('[a-f0-9]{64}', info.get('sha256','')):
        raise ValueError
    if version(info['version']) > version(VERSION):
        verify(info)
        return info


def download(info, progress):
    folder = Path.home()/'AppData'/'Local'/'MurtekaUpdates'
    folder.mkdir(exist_ok=True, parents=True)
    name = 'MurtekaSetup-'+info['version']+'.exe'
    digest = sha256()
    size = 0
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        path = Path(temp)/name
        with build_opener(NoRedirect).open(BASE+name,timeout=30) as stream, path.open('wb') as out:
            while chunk := stream.read(131072):
                size += len(chunk)
                if size > info['size']:
                    raise ValueError
                digest.update(chunk)
                out.write(chunk)
                progress(size*100//info['size'])
        if size != info['size'] or digest.hexdigest()!=info['sha256']:
            raise ValueError
        target = folder/name
        if target.exists():
            if sha256(target.read_bytes()).hexdigest()!=info['sha256']:
                raise FileExistsError
        else:
            path.rename(target)
        return target


class Updates(QObject):
    changed = pyqtSignal()

    def __init__(self, app):
        super().__init__(app)
        self.job = self.info = self.path = None
        self.progress = 0
        self.status = ''
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.announced = None
        self.prompt = QTimer(self)
        self.prompt.setInterval(500)
        self.prompt.timeout.connect(self.offer)
        self.start()

    def offer(self):
        from login import LoginWindow
        from navigation import Workspace
        if not self.info or self.announced == self.info['version']:
            self.prompt.stop()
            return
        host = QApplication.activeWindow()
        if isinstance(host, Workspace):
            host = host.currentWidget()
        elif not isinstance(host, LoginWindow) or host.pending_login:
            return
        if not host or not host.isVisible() or getattr(host, '_form_overlay', None):
            return
        self.show_panel(host)

    def show_panel(self, host):
        if self.info:
            self.announced = self.info['version']
            self.prompt.stop()
        panel = UpdatePanel(self)
        return show_form(host, panel, 'Доступно обновление' if self.info else 'Обновления',
                         max_size=(510,510))

    def start(self, fetch=False):
        if self.job:
            return
        self.fetch = fetch
        self.progress = 0
        self.status = 'Скачиваем обновление…' if fetch else 'Проверяем обновления…'
        self.job = pool.submit(download,self.info,self.report) if fetch else pool.submit(check)
        self.timer.start(150)
        self.changed.emit()

    def report(self, value):
        self.progress = value

    def poll(self):
        if self.job.done():
            self.timer.stop()
            job, self.job = self.job, None
            try:
                result = job.result()
                if self.fetch:
                    self.path = result
                    self.install()
                else:
                    self.info = result
                    if result:
                        from PyQt6 import sip
                        panel = getattr(self,'panel',None)
                        if panel and not sip.isdeleted(panel) and panel.isVisible():
                            self.announced = result['version']
                        elif self.announced != result['version']:
                            self.prompt.start()
                    self.status = ('Доступна версия '+result['version'] if result else 'У вас последняя версия.')
            except subprocess.CalledProcessError:
                self.status = 'Не удалось подтвердить подпись обновления. Установка отменена.'
            except (TimeoutError, ConnectionError):
                self.status = 'Сервер обновлений не ответил вовремя. Повторите попытку.'
            except FileExistsError:
                self.status = 'Файл обновления в AppData/Local/MurtekaUpdates отличается от ожидаемого.'
            except Exception:
                self.status = ('Не удалось скачать или проверить файл.' if self.fetch else
                               'Не удалось проверить обновления. Попробуйте позже.')
        self.changed.emit()


    def install(self):
        from PyQt6 import sip
        if sip.isdeleted(self.panel) or not self.panel.isVisible():
            self.status = 'Обновление скачано. Можно перезапустить Муртеку.'
            return
        try:
            restart(self.info,self.path)
        except subprocess.SubprocessError:
            self.path = None
            self.status = 'Проверка обновления не пройдена. Установка отменена.'
        except (OSError,ValueError,KeyError):
            self.status = 'Перезапуск отменён. Проверьте синхронизацию и запуск через установленную Муртеку.'
        self.changed.emit()


class UpdatePanel(QWidget):
    def __init__(self, service):
        super().__init__()
        self.service = service
        service.panel = self
        box = QVBoxLayout(self)
        box.setContentsMargins(2,2,2,2)
        box.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(QPixmap('images/logo.png').scaledToHeight(66,Qt.TransformationMode.SmoothTransformation))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(logo)
        self.heading = QLabel()
        self.heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.heading.setStyleSheet('font-size:23px;font-weight:bold;color:#24578B')
        box.addWidget(self.heading)
        self.detail = QLabel()
        self.detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail.setStyleSheet('background:#E6EFFD;color:#30669B;border-radius:10px;padding:7px;font-size:14px')
        box.addWidget(self.detail)
        self.notes = QLabel()
        self.notes.setTextFormat(Qt.TextFormat.PlainText)
        self.notes.setWordWrap(True)
        self.notes.setStyleSheet('background:white;color:#25496D;padding:10px;border-radius:10px;font-size:14px')
        box.addWidget(self.notes)
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet('color:#486280;font-size:14px;padding:3px')
        self.label.setWordWrap(True)
        box.addWidget(self.label)
        self.bar = QProgressBar()
        self.bar.setStyleSheet('QProgressBar {background:#E4EEFA;text-align:center;border-radius:6px;} QProgressBar::chunk {background:#FFAB86;border-radius:6px;}')
        box.addWidget(self.bar)
        self.action = QPushButton()
        self.action.setStyleSheet('QPushButton {background:#2E659C;color:white;font-weight:bold;padding:11px;border-radius:10px;} QPushButton:hover {background:#245384;} QPushButton:disabled {background:#829DB7;}')
        box.addWidget(self.action)
        self.later = QPushButton('Напомнить при следующем запуске')
        self.later.setStyleSheet('QPushButton {background:transparent;color:#386796;border:none;padding:5px;font-size:13px;} QPushButton:hover {text-decoration:underline;}')
        self.later.clicked.connect(self.close)
        box.addWidget(self.later)
        self.action.clicked.connect(self.run)
        service.changed.connect(self.refresh)
        self.refresh()

    def run(self):
        s = self.service
        if s.path:
            s.install()
        else:
            s.start(bool(s.info))

    def refresh(self):
        s = self.service
        self.heading.setText('Муртека '+(s.info['version'] if s.info else VERSION))
        self.detail.setVisible(bool(s.info))
        notes = s.info.get('notes') if s.info else RELEASE_NOTES
        self.notes.setVisible(isinstance(notes, str) and bool(notes.strip()) and not s.job)
        if isinstance(notes, str):
            self.notes.setText('Что нового\n' + notes.strip()[:300])
        self.later.setVisible(bool(s.info) and not s.job)
        if s.info:
            self.detail.setText(f"Сейчас у вас {VERSION}    •    Загрузка {s.info['size']/1048576:.1f} МБ")
        self.label.setText('После установки Муртека сама перезапустится.' if s.info and s.status.startswith('Доступна версия') else s.status)
        self.bar.setVisible(bool(s.job))
        self.bar.setRange(0,100 if s.fetch else 0)
        self.bar.setValue(s.progress)
        self.action.setEnabled(not s.job)
        self.action.setText('Установить и перезапустить' if s.path else
                            'Обновить и перезапустить' if s.info else 'Проверить ещё раз')


def start_checks():
    app = QApplication.instance()
    if not hasattr(app,'murteka_updates'):
        app.murteka_updates = Updates(app)
    return app.murteka_updates


def attach(host, button):
    service = start_checks()
    def refresh():
        button.setText('Обновить до '+service.info['version'] if service.info else 'Обновления')
    def show():
        if not service.info and not service.job:
            service.start()
        service.show_panel(host)
    button.clicked.connect(show)
    class Binding(QObject):
        def update(self):
            refresh()
    button.binding = Binding(button)
    service.changed.connect(button.binding.update)
    refresh()
