"""Общие решения по заявкам для таблицы, карточки и истории."""
from datetime import date

import test_data as data
from request_events import record_event


def set_status(request, status):
    if not request.get('events'):
        request['initial_status'] = request['status']
    request['status'] = status
    record_event(request, status)


def close_competing(pet_id):
    for table in (data.ADOPTIONS, data.RENTALS):
        for other in table:
            if other['pet_id'] == pet_id and other['status'] == 'ожидает':
                other['decision_reason'] = 'Питомец уже усыновлён'
                set_status(other, 'отклонено')


def approve(user, kind, request):
    pet = data.find_by_id(data.PETS, request['pet_id'])
    if not pet or user['role'] != 'shelter' or user['id'] != pet['shelter_id']:
        raise ValueError('Питомец не найден в вашем приюте')
    if request['status'] != 'ожидает':
        raise ValueError('Заявка уже обработана')
    if pet.get('archived') or pet['status'] != 'свободен':
        raise ValueError('Питомец уже занят')
    if kind == 'rental':
        try:
            start = date.fromisoformat(request['date_from'])
            end = date.fromisoformat(request['date_to'])
        except (ValueError, KeyError, TypeError):
            raise ValueError('Проверьте даты опеки') from None
        if start < date.today():
            raise ValueError('Дата начала уже прошла. Попросите подать заявку на новые даты.')
        if not 1 <= (end - start).days <= 30:
            raise ValueError('Срок опеки должен составлять от 1 до 30 дней')
    elif kind != 'adoption':
        raise ValueError('Неизвестный тип заявки')
    set_status(request, 'одобрено')
    pet['status'] = 'на опеке' if kind == 'rental' else 'усыновлён'
    if kind == 'adoption':
        close_competing(pet['id'])
    return pet


def confirm_return(user, pet):
    if user['role'] != 'shelter' or user['id'] != pet['shelter_id'] or pet['status'] != 'на опеке':
        raise ValueError('Питомец не находится под опекой вашего приюта')
    # В стартовых данных есть питомцы на опеке без связанной заявки.
    for request in data.RENTALS:
        if request['pet_id'] == pet['id'] and request['status'] in ('одобрено', 'одобрена'):
            set_status(request, 'завершена')
            request['returned_on'] = date.today().isoformat()
    pet['status'] = 'свободен'


def rental_status(request):
    if request['status'] in ('одобрено', 'одобрена') and request['date_to'] <= date.today().isoformat():
        return 'Ожидается возврат'
    return request['status']


def reject(user, request, reason):
    pet = data.find_by_id(data.PETS, request['pet_id'])
    if user['role'] != 'shelter' or not pet or pet['shelter_id'] != user['id']:
        raise ValueError('Заявка другого приюта')
    if request['status'] != 'ожидает' or not reason.strip():
        raise ValueError('Выберите ожидающую заявку и укажите причину')
    request['decision_reason'] = reason.strip()
    set_status(request, 'отклонено')


def extend(user, request, days):
    from datetime import timedelta
    pet = data.find_by_id(data.PETS, request['pet_id'])
    if (user['role'] != 'shelter' or not pet or pet['shelter_id'] != user['id']
            or pet['status'] != 'на опеке' or request['status'] not in ('одобрено', 'одобрена')):
        raise ValueError('Выберите действующую опеку')
    if not 1 <= days <= 30:
        raise ValueError('Срок продления от 1 до 30 дней')
    end = max(date.today(), date.fromisoformat(request['date_to'])) + timedelta(days=days)
    request.setdefault('extensions', []).append(request['date_to'])
    request['date_to'] = end.isoformat()
    record_event(request, 'продлена')


def set_availability(user, pet, status, archived):
    if user['role'] != 'shelter' or pet['shelter_id'] != user['id']:
        raise ValueError('Карточка другого приюта')
    if pet['status'] == 'на опеке':
        raise ValueError('Сначала подтвердите возврат')
    if pet['status'] == 'усыновлён' and status != pet['status']:
        raise ValueError('Нельзя отменить усыновление через карточку')
    if status not in ('свободен', 'временно недоступен', 'усыновлён'):
        raise ValueError('Неизвестный статус')
    if (archived or status != 'свободен') and any(
            r['pet_id'] == pet['id'] and r['status'] == 'ожидает'
            for r in data.RENTALS + data.ADOPTIONS):
        raise ValueError('Сначала рассмотрите ожидающие заявки')
    pet.update(status=status, archived=archived)
