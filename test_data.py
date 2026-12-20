# тестовые данные: временная замена базы данных.
# Каждая таблица это список словарей. Ключи словарей = будущие столбцы таблиц в базе.
# Данные живут, пока программа запущена. После перезапуска всё возвращается  этим значениям.

USERS = [
    {'id': 1, 'login': 'shelter1', 'password': '123456', 'role': 'shelter',
     'name': 'Приют «Добрые руки»', 'phone': '+7(912)111-11-11', 'photo': 'shelter_photos/shelter_1.png',
     'site': 'shelter1.example', 'telegram': 'shelter1', 'vk': 'shelter1',
     'about': 'Помогаем кошкам и собакам найти дом. Ждём гостей и волонтёров!'},
    {'id': 2, 'login': 'shelter2', 'password': '123456', 'role': 'shelter',
     'name': 'Приют «Верный друг»', 'phone': '+7(912)222-22-22', 'photo': 'shelter_photos/shelter_2.png',
     'site': 'shelter2.example', 'telegram': 'shelter2', 'vk': 'shelter2',
     'about': 'Заботимся о собаках и кошках и подбираем им добрых хозяев.'},
    {'id': 4, 'login': 'shelter3', 'password': '123456', 'role': 'shelter',
     'name': 'Приют «Мягкая лапка»', 'phone': '+7(912)444-44-44', 'photo': 'shelter_photos/shelter_4.png',
     'site': 'shelter3.example', 'telegram': 'shelter3', 'vk': 'shelter3',
     'about': 'Уютный приют, где каждый хвостик получает уход и внимание.'},
    {'id': 5, 'login': 'shelter4', 'password': '123456', 'role': 'shelter',
     'name': 'Приют «Пушистое сердце»', 'phone': '+7(912)555-55-55', 'photo': 'shelter_photos/shelter_5.png',
     'site': 'shelter4.example', 'telegram': 'shelter4', 'vk': 'shelter4',
     'about': 'Лечим, кормим и пристраиваем животных в надёжные семьи.'},
    {'id': 6, 'login': 'shelter5', 'password': '123456', 'role': 'shelter',
     'name': 'Приют «Тёплый дом»', 'phone': '+7(912)666-66-66', 'photo': 'shelter_photos/shelter_6.png',
     'site': 'shelter5.example', 'telegram': 'shelter5', 'vk': 'shelter5',
     'about': 'Даём временный дом тем, кто ждёт своего человека.'},
    {'id': 7, 'login': 'shelter6', 'password': '123456', 'role': 'shelter',
     'name': 'Приют «Лапа помощи»', 'phone': '+7(912)777-77-77', 'photo': 'shelter_photos/shelter_7.png',
     'site': 'shelter6.example', 'telegram': 'shelter6', 'vk': 'shelter6',
     'about': 'Спасаем животных в беде. Будем рады помощи и волонтёрам!'},
    {'id': 3, 'login': 'user1', 'password': '123456', 'role': 'user',
     'name': 'Иван Петров', 'phone': '+7(912)333-33-33',
     'first_name': 'Иван', 'last_name': 'Петров', 'nick': 'user1',
     'email': 'user1@example.com', 'telegram': 'user1', 'vk': 'user1',
     'about': 'Люблю животных, есть опыт ухода за кошками. Живу в просторной квартире.'},
]

PETS = [
    {'id': 1, 'shelter_id': 1, 'name': 'Барсик', 'kind': 'Кошка', 'breed': 'беспородный',
     'age': 2, 'sex': 'м', 'description': 'Ласковый, любит спать на коленях.', 'status': 'свободен',
     'photo': 'pet_photos/barsik.png'},
    {'id': 2, 'shelter_id': 2, 'name': 'Рекс', 'kind': 'Собака', 'breed': 'овчарка',
     'age': 4, 'sex': 'м', 'description': 'Добрый, любит долгие прогулки.', 'status': 'свободен',
     'photo': 'pet_photos/rex.png'},
    {'id': 3, 'shelter_id': 1, 'name': 'Мурка', 'kind': 'Кошка', 'breed': 'сиамская',
     'age': 1, 'sex': 'ж', 'description': 'Игривая и очень разговорчивая.', 'status': 'на опеке',
     'photo': 'pet_photos/murka.png'},
    {'id': 4, 'shelter_id': 2, 'name': 'Бублик', 'kind': 'Собака', 'breed': 'такса',
     'age': 3, 'sex': 'м', 'description': 'Маленький, но смелый.', 'status': 'свободен',
     'photo': 'pet_photos/bublik.png'},
    {'id': 5, 'shelter_id': 1, 'name': 'Снежок', 'kind': 'Кошка', 'breed': 'британская',
     'age': 5, 'sex': 'м', 'description': 'Спокойный, подойдёт для квартиры.', 'status': 'свободен',
     'photo': 'pet_photos/snezhok.png'},
    {'id': 6, 'shelter_id': 2, 'name': 'Лайма', 'kind': 'Собака', 'breed': 'дворняга',
     'age': 1, 'sex': 'ж', 'description': 'Очень умная, знает команды.', 'status': 'свободен',
     'photo': 'pet_photos/layma.png'},
    {'id': 7, 'shelter_id': 4, 'name': 'Тигра', 'kind': 'Кошка', 'breed': 'беспородный',
     'age': 5, 'sex': 'ж', 'description': 'Красивые глаза и умный взгляд, спокойная.', 'status': 'на опеке',
     'photo': 'pet_photos/tigra.png'},
    {'id': 8, 'shelter_id': 4, 'name': 'Йоши', 'kind': 'Собака', 'breed': 'шелти',
     'age': 1, 'sex': 'м', 'description': 'Активный и добрый, любит играть.', 'status': 'на опеке',
     'photo': 'pet_photos/yoshi.png'},
    {'id': 9, 'shelter_id': 5, 'name': 'Даша', 'kind': 'Кошка', 'breed': 'беспородный',
     'age': 4, 'sex': 'ж', 'description': 'Спокойная и своенравная, подойдет для квартиры.', 'status': 'свободен',
     'photo': 'pet_photos/dasha.png'},
    {'id': 10, 'shelter_id': 5, 'name': 'Дэймон', 'kind': 'Собака', 'breed': 'дворняга',
     'age': 2, 'sex': 'м', 'description': 'Умный и активный.', 'status': 'на опеке',
     'photo': 'pet_photos/daymon.png'},
    {'id': 11, 'shelter_id': 6, 'name': 'Персик', 'kind': 'Кошка', 'breed': 'беспородный',
     'age': 1, 'sex': 'м', 'description': 'Рыжий непоседа, обожает игрушки.', 'status': 'свободен',
     'photo': 'pet_photos/persik.png'},
    {'id': 12, 'shelter_id': 6, 'name': 'Пончик', 'kind': 'Кошка', 'breed': 'сибирская',
     'age': 3, 'sex': 'м', 'description': 'Пушистый и любопытный, любит быть рядом с человеком.', 'status': 'свободен',
     'photo': 'pet_photos/ponchik.png'},
    {'id': 13, 'shelter_id': 6, 'name': 'Пушок', 'kind': 'Кошка', 'breed': 'британская',
     'age': 1, 'sex': 'м', 'description': 'Шоколадный котёнок, тихий и ласковый.', 'status': 'свободен',
     'photo': 'pet_photos/pushok.png'},
    {'id': 14, 'shelter_id': 7, 'name': 'Тобик', 'kind': 'Собака', 'breed': 'корги',
     'age': 2, 'sex': 'м', 'description': 'Весёлый и дружелюбный, всегда улыбается.', 'status': 'свободен',
     'photo': 'pet_photos/tobik.png'},
    {'id': 15, 'shelter_id': 7, 'name': 'Рич', 'kind': 'Собака', 'breed': 'метис',
     'age': 1, 'sex': 'м', 'description': 'Трёхцветный щенок, добрый и хорошо ладит с детьми.', 'status': 'свободен',
     'photo': 'pet_photos/richi.png'},
    {'id': 16, 'shelter_id': 7, 'name': 'Тихон', 'kind': 'Кошка', 'breed': 'беспородный',
     'age': 1, 'sex': 'м', 'description': 'Полосатый котёнок, любопытный и игривый.', 'status': 'свободен',
     'photo': 'pet_photos/tikhon.png'},
    {'id': 17, 'shelter_id': 6, 'name': 'Граф', 'kind': 'Кошка', 'breed': 'беспородный',
     'age': 3, 'sex': 'м', 'description': 'Элегантный чёрный кот, всегда при галстуке.', 'status': 'свободен',
     'photo': 'pet_photos/graf.png'},
    {'id': 18, 'shelter_id': 7, 'name': 'Бим', 'kind': 'Собака', 'breed': 'дворняга',
     'age': 3, 'sex': 'м', 'description': 'Дружелюбный и выносливый, любит гулять.', 'status': 'свободен',
     'photo': 'pet_photos/laima.png'},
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


PAUSE_HINT = 'Питомец виден в каталоге, но приют временно не принимает новые заявки.'


def pet_status_text(status):
    return 'На паузе' if status == 'временно недоступен' else status.capitalize()


MESSAGES = []


def pet_age_value(pet):
    try:
        age = int(pet.get('age'))
    except (TypeError, ValueError):
        return None
    return age if age >= 0 else None


def pet_age(pet):
    age = pet_age_value(pet)
    if age is None:
        return 'Не указан'
    unit = 'мес.' if pet.get('age_unit') == 'months' else 'г.'
    return f"{age} {unit}"


def request_unavailable_reason(pet):
    if pet is None or pet.get('archived'):
        return 'Питомец недоступен. Подать заявку нельзя.'
    status = pet.get('status')
    return {
        'усыновлён': 'Питомец уже усыновлён. Подать заявку нельзя.',
        'на опеке': 'Питомец сейчас на опеке. Подать заявку нельзя.',
        'временно недоступен': 'Питомец на паузе. Подать заявку нельзя.',
    }.get(status, '' if status == 'свободен' else 'Питомец недоступен. Подать заявку нельзя.')


def find_by_id(table, item_id):
    # Ищет в списке словарь с нужным id. Если не нашёл, возвращает None
    for row in table:
        if row['id'] == item_id:
            return row
    return None


def next_id(table):
    import online
    if online.session:
        return online.new_id()
    # Номер для новой записи: самый большой id + 1
    biggest = 0
    for row in table:
        if row['id'] > biggest:
            biggest = row['id']
    return biggest + 1


# ---------- отзывы о приютах (их использует review.py) ----------

def find_user_review(shelter_id, user_id):
    # Отзыв пользователя об этом приюте. Если не писал, возвращает None
    for review in REVIEWS:
        if review['shelter_id'] == shelter_id and review['user_id'] == user_id:
            return review
    return None


def _check_review(rating, text):
    # Общая проверка оценки и текста. При ошибке бросает ValueError (его показывает review.py)
    if not isinstance(rating, int) or not 1 <= rating <= 5:
        raise ValueError('оценка должна быть от 1 до 5')
    if not text or not text.strip():
        raise ValueError('напишите текст отзыва')


def add_review(shelter_id, user_id, rating, text):
    # Добавляет отзыв. Об одном приюте один пользователь может оставить только один отзыв
    _check_review(rating, text)
    if find_by_id(USERS, shelter_id) is None:
        raise ValueError('приют не найден')
    if find_user_review(shelter_id, user_id) is not None:
        raise ValueError('вы уже оставляли отзыв об этом приюте')
    review = {'id': next_id(REVIEWS), 'shelter_id': shelter_id, 'user_id': user_id,
              'rating': rating, 'text': text.strip()}
    REVIEWS.append(review)
    return review


def update_review(review_id, rating, text):
    # Меняет оценку и текст существующего отзыва
    _check_review(rating, text)
    review = find_by_id(REVIEWS, review_id)
    if review is None:
        raise ValueError('отзыв не найден')
    review['rating'] = rating
    review['text'] = text.strip()
    return review


def delete_review(review_id):
    # Удаляет отзыв по id
    review = find_by_id(REVIEWS, review_id)
    if review is None:
        raise ValueError('отзыв не найден')
    REVIEWS.remove(review)


import csv

# жалобы на приюты
COMPLAINTS = []


def find_user_complaint(shelter_id, user_id):
    """Жалоба этого пользователя на этот приют или None"""
    for complaint in COMPLAINTS:
        if complaint['shelter_id'] == shelter_id and complaint['user_id'] == user_id:
            return complaint
    return None


def add_complaint(shelter_id, user_id, reason, text):
    if find_user_complaint(shelter_id, user_id) is not None:
        raise ValueError('вы уже отправляли жалобу на этот приют')
    from datetime import date
    COMPLAINTS.append({'status': 'Новая', 'submitted_on': date.today().isoformat(), 'id': next_id(COMPLAINTS), 'shelter_id': shelter_id,
                       'user_id': user_id, 'reason': reason, 'text': text})


def create_pets_csv(filename='data/pets_1.csv'):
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
