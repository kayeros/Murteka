# тестовые данные: временная замена базы данных.
# Каждая таблица это список словарей. Ключи словарей = будущие столбцы таблиц в базе.
# Данные живут, пока программа запущена. После перезапуска всё возвращается  этим значениям.

USERS = [
    {'id': 1, 'login': 'shelter1', 'password': '123456', 'role': 'shelter',
     'name': 'Приют «Добрые руки»', 'phone': '+7(912)111-11-11'},
    {'id': 2, 'login': 'shelter2', 'password': '123456', 'role': 'shelter',
     'name': 'Приют «Верный друг»', 'phone': '+7(912)222-22-22'},
    {'id': 3, 'login': 'user1', 'password': '123456', 'role': 'user',
     'name': 'Иван Петров', 'phone': '+7(912)333-33-33', 'nick': 'user1'},
]

PETS = [
    {'id': 1, 'shelter_id': 1, 'name': 'Барсик', 'kind': 'Кошка', 'breed': 'беспородный',
     'age': 2, 'sex': 'м', 'description': 'Ласковый, любит спать на коленях.', 'status': 'свободен',
     'photo': 'barsik.png'},
    {'id': 2, 'shelter_id': 2, 'name': 'Рекс', 'kind': 'Собака', 'breed': 'овчарка',
     'age': 4, 'sex': 'м', 'description': 'Добрый, любит долгие прогулки.', 'status': 'свободен',
     'photo': 'rex.png'},
    {'id': 3, 'shelter_id': 1, 'name': 'Мурка', 'kind': 'Кошка', 'breed': 'сиамская',
     'age': 1, 'sex': 'ж', 'description': 'Игривая и очень разговорчивая.', 'status': 'на опеке',
     'photo': 'murka.png'},
    {'id': 4, 'shelter_id': 2, 'name': 'Бублик', 'kind': 'Собака', 'breed': 'такса',
     'age': 3, 'sex': 'м', 'description': 'Маленький, но смелый.', 'status': 'свободен',
     'photo': 'bublik.png'},
    {'id': 5, 'shelter_id': 1, 'name': 'Снежок', 'kind': 'Кошка', 'breed': 'британская',
     'age': 5, 'sex': 'м', 'description': 'Спокойный, подойдёт для квартиры.', 'status': 'свободен',
     'photo': 'snezhok.png'},
    {'id': 6, 'shelter_id': 2, 'name': 'Лайма', 'kind': 'Собака', 'breed': 'дворняга',
     'age': 2, 'sex': 'ж', 'description': 'Очень умная, знает команды.', 'status': 'свободен',
     'photo': 'laima.png'},
    {'id': 7, 'shelter_id': 1, 'name': 'Тихон', 'kind': 'Кошка', 'breed': 'полосатый',
     'age': 1, 'sex': 'м', 'description': 'Хитро улыбается и всё понимает. Любит тёплые пледы.',
     'status': 'свободен', 'photo': 'tikhon.png'},
    {'id': 8, 'shelter_id': 2, 'name': 'Пончик', 'kind': 'Кошка', 'breed': 'шотландская',
     'age': 3, 'sex': 'м', 'description': 'Пушистый и любопытный, всегда сидит рядом с компьютером.',
     'status': 'свободен', 'photo': 'ponchik.png'},
    {'id': 9, 'shelter_id': 1, 'name': 'Персик', 'kind': 'Кошка', 'breed': 'британская',
     'age': 1, 'sex': 'ж', 'description': 'Нежная малышка, не расстаётся с любимой рыбкой.',
     'status': 'свободен', 'photo': 'persik.png'},
    {'id': 10, 'shelter_id': 2, 'name': 'Граф', 'kind': 'Кошка', 'breed': 'беспородный',
     'age': 4, 'sex': 'м', 'description': 'Чёрный как ночь, всегда при галстуке. Очень воспитанный.',
     'status': 'свободен', 'photo': 'graf.png'},
    {'id': 11, 'shelter_id': 1, 'name': 'Ричи', 'kind': 'Собака', 'breed': 'метис аусси',
     'age': 1, 'sex': 'м', 'description': 'Весёлый щенок с умными глазами, любит играть и учиться.',
     'status': 'свободен', 'photo': 'richi.png'},
]

# Заявки на опеку. Одна уже лежит, чтобы кабинету приюта было что показать.
RENTALS = [
    {'id': 1, 'pet_id': 5, 'user_id': 3, 'date_from': '2026-11-01', 'date_to': '2026-11-08',
     'status': 'ожидает'},
]

# Заявки на усыновление.
ADOPTIONS = [
    {'id': 1, 'pet_id': 1, 'user_id': 3, 'reason': 'Есть опыт, живу в просторной квартире.',
     'phone': '+7(912)333-33-33', 'status': 'ожидает'},
]

# Отзывы о приютах.
REVIEWS = [
    {'id': 1, 'shelter_id': 1, 'user_id': 3, 'rating': 5, 'text': 'Очень заботливые, помогли с выбором.'},
]

# Жалобы на приюты (одна жалоба от пользователя на приют).
COMPLAINTS = []


def find_by_id(table, item_id):
    # Ищет в списке словарь с нужным id. Если не нашёл, возвращает None
    for row in table:
        if row['id'] == item_id:
            return row
    return None


def next_id(table):
    # Номер для новой записи: самый большой id + 1
    biggest = 0
    for row in table:
        if row['id'] > biggest:
            biggest = row['id']
    return biggest + 1


# ---------- отзывы: один пользователь = один отзыв на приют ----------

def find_user_review(shelter_id, user_id):
    # Отзыв пользователя о приюте или None. Если вдруг их несколько, берём самый свежий
    found = None
    for row in REVIEWS:
        if row['shelter_id'] == shelter_id and row['user_id'] == user_id:
            found = row
    return found


def add_review(shelter_id, user_id, rating, text):
    # Новый отзыв. Второй отзыв о том же приюте от того же пользователя запрещён
    if find_user_review(shelter_id, user_id) is not None:
        raise ValueError('вы уже оставили отзыв об этом приюте, его можно изменить или удалить')
    review = {'id': next_id(REVIEWS), 'shelter_id': shelter_id, 'user_id': user_id,
              'rating': rating, 'text': text}
    REVIEWS.append(review)
    return review


def update_review(review_id, rating, text):
    review = find_by_id(REVIEWS, review_id)
    if review is None:
        raise ValueError('отзыв не найден')
    review['rating'] = rating
    review['text'] = text
    return review


def delete_review(review_id):
    review = find_by_id(REVIEWS, review_id)
    if review is None:
        raise ValueError('отзыв не найден')
    REVIEWS.remove(review)


# ---------- жалобы на приюты ----------

def find_user_complaint(shelter_id, user_id):
    for row in COMPLAINTS:
        if row['shelter_id'] == shelter_id and row['user_id'] == user_id:
            return row
    return None


def add_complaint(shelter_id, user_id, reason, text):
    # Новая жалоба. Повторно жаловаться на тот же приют нельзя (чтобы не заспамить)
    if find_user_complaint(shelter_id, user_id) is not None:
        raise ValueError('вы уже отправляли жалобу на этот приют')
    complaint = {'id': next_id(COMPLAINTS), 'shelter_id': shelter_id, 'user_id': user_id,
                 'reason': reason, 'text': text, 'status': 'новая'}
    COMPLAINTS.append(complaint)
    return complaint


import csv

def create_pets_csv(filename='pets_1.csv'):
    # формирует CSV файл на основе текущего списка PETS
    # Задаем список заголовков (ключи словаря)
    fieldnames = ['id', 'shelter_id', 'name', 'kind', 'breed', 'age', 'sex', 'description', 'status', 'photo']

    try:
        with open(filename, mode='w', encoding='utf-8-sig', newline='') as file:
            # Создаем объект DictWriter, превращающий словари в строки CSV
            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames,
                delimiter=';', # разделитель - ;
                quoting=csv.QUOTE_ALL
            )
            # Записываем первую строку с заголовками колонок
            writer.writeheader()

            for pet in PETS:
                # Делаем копию словаря, чтобы случайно не изменить оригинальные данные в памяти
                row = pet.copy()
                # если у питомца нет ключа 'photo, добавляем пустую строку. Иначе DictWriter выдаст ошибку
                if 'photo' not in row:
                    row['photo'] = ''
                writer.writerow(row)

        print(f"Файл {filename} успешно сформирован!")
    #сли возникла любая ошибка (например, нет прав на запись в папку)
    except Exception as e:
        print(f"Ошибка при создании файла: {e}")
if __name__ == '__main__':
    create_pets_csv()