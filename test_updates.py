import io
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import updates


class UpdateTests(unittest.TestCase):
    def setUp(self):
        mock = patch('updates.build_opener')
        self.addCleanup(mock.stop)
        self.open = mock.start().return_value.open
        self.info = dict(version='1.2.0',size=3,sha256=hashlib.sha256(b'abc').hexdigest())

    @patch('updates.verify')
    def test_versions(self,verify):
        for v, newer in [('1.10.0',True),('1.0.9',False),(updates.VERSION,False)]:
            self.open.return_value = io.BytesIO(json.dumps(dict(self.info,version=v)).encode())
            self.assertEqual(bool(updates.check()),newer)
        verify.assert_called_once()
        with self.assertRaises(ValueError):
            updates.version('../test')

    def test_download(self):
        with tempfile.TemporaryDirectory() as d, patch.object(Path,'home',return_value=Path(d)):
            for contents in (b'ab',b'bad',b'abcd'):
                self.open.return_value = io.BytesIO(contents)
                with self.assertRaises(ValueError):
                    updates.download(self.info,lambda x:None)
                self.assertFalse(list(Path(d).rglob('*.exe')))
            self.open.return_value = io.BytesIO(b'abc')
            self.assertEqual(updates.download(self.info,lambda x:None).read_bytes(),b'abc')

    def test_bad_signature(self):
        self.open.return_value = io.BytesIO(json.dumps(dict(self.info,version='2.0.0')).encode())
        with patch('updates.verify',side_effect=ValueError), self.assertRaises(ValueError):
            updates.check()

    def test_unsynced_cancels(self):
        import os
        from unittest.mock import MagicMock
        session = MagicMock()
        session.flush.side_effect = OSError('offline')
        with patch('winreg.OpenKey'), patch('winreg.QueryValueEx',return_value=('C:/test',1)), \
             patch.object(Path,'samefile',return_value=True), patch.object(Path,'is_file',return_value=True), \
             patch.dict(os.environ,MURTEKA_LAUNCHER=str(os.getppid())), \
             patch.object(updates.online,'session',session),patch('updates.verify') as run:
            with self.assertRaises(OSError):
                updates.restart(self.info,Path('test.exe'))
            run.assert_not_called()
