"""Точка входа PythonAnywhere и других WSGI-хостингов."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('MURTEKA_DB', str(ROOT/'data'/'online.sqlite3'))

from server import application, init

init()
