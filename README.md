# Murteka

Муртека: приложение для поиска питомцев из приютов (PyQt6 + SQLite).

## Запуск

```
pip install -r requirements.txt
python main.py
```

Запускать можно из любой папки: программа сама переходит в свою папку.

## Структура проекта

| Папка / файл | Что внутри |
|---|---|
| `main.py` | точка входа |
| `*.py` | окна и логика (`login`, `register`, `catalog`, `shelter`, `my_pets`, …) |
| `*.ui`, `style.qss` | формы Qt Designer и общий стиль |
| `images/` | логотип, иконки, заглушка профиля (`images/originals/` — исходники логотипов приютов) |
| `pet_photos/` | фото питомцев |
| `shelter_photos/` | фото приютов (`shelter_<id>.png`) |
| `user_photos/` | фото пользователей (`user_<id>.png`, создаются программой) |
| `fonts/` | шрифт Nunito |
| `data/` | база `murteka.db`, CSV-файлы |
| `docs/` | отчёты и служебные файлы (`changes.diff`) |

Сброс данных к стартовым: `python db.py reset`.
