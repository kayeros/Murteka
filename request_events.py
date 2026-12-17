"""События заявки хранятся вместе с ней в SQLite (поле extra)."""
from datetime import date, datetime
import test_data as data


def record_event(request, event):
    request.setdefault('events', []).append({
        'type': event, 'at': datetime.now().isoformat(),
        'end': request.get('date_to'), 'reason': request.get('decision_reason', '')
    })


def submitted(form, request):
    record_event(request, 'ожидает')
    from overlay import PanelOverlay
    from messages import open_chat
    panel = form.parentWidget()
    while panel and not isinstance(panel, PanelOverlay):
        panel = panel.parentWidget()
    pet = data.find_by_id(data.PETS, request['pet_id'])
    if panel and pet and hasattr(panel.host, 'chatButton'):
        host = panel.host
        panel.close_panel()
        open_chat(host, pet['shelter_id'])


def display_date(value):
    try:
        return date.fromisoformat(value).strftime('%d.%m.%Y')
    except (TypeError, ValueError):
        return value or '—'


def events_for(user):
    """Только события собственных заявок и заявок своего приюта."""
    owner = user.get('role') == 'shelter'
    if not owner and user.get('role') != 'user':
        return
    seen = set(user.get('seen_notices', []))
    pets = {p['id']: p for p in data.PETS}
    for kind, table in [('Опека', data.RENTALS), ('Усыновление', data.ADOPTIONS)]:
        for req in table:
            pet = pets.get(req['pet_id'])
            if not pet or user['id'] != (pet['shelter_id'] if owner else req['user_id']):
                continue
            peer = req['user_id'] if owner else pet['shelter_id']
            base = f"{kind}-{req['id']}"
            title = f"{pet['name']} · {kind} №{req['id']}"
            events = list(req.get('events', []))
            if not events or events[0]['type'] != 'ожидает':
                # Для старых записей известен только текущий статус.
                legacy = req.get('initial_status', req['status'])
                events.insert(0, dict(type=legacy, at=req.get('submitted_on') or '',
                                      reason=req.get('decision_reason'),
                                      end=(req.get('extensions') or [req.get('date_to')])[0], legacy=True))
                if legacy in ('одобрено', 'одобрена') and req.get('extensions'):
                    old_end = next((e['end'] for e in events if e['type'] == 'продлена'), None)
                    ends = req['extensions'][1:] + [req.get('date_to')]
                    for old in ends:
                        if old == old_end:
                            break
                        if old:
                            events.append(dict(type='продлена', at=events[0]['at'], end=old, legacy=True))
            if kind == 'Опека' and req['status'] in ('одобрено', 'одобрена'):
                try:
                    end = date.fromisoformat(req.get('date_to'))
                except (ValueError, TypeError):
                    end = None
                if end and (end - date.today()).days <= 3:
                    label = ('Срок истёк' if end < date.today() else
                             'Возврат сегодня' if end == date.today() else 'Скоро возврат')
                    events.append(dict(type=label, at=max(date.today().isoformat(), events[-1]['at']), end=end.isoformat(), reminder=True))
            for event in events:
                state = event['type']
                key = base + state
                notify = not owner
                text = state.capitalize()
                if state == 'ожидает':
                    key = base if owner else base + '-sent'
                    notify = owner or not event.get('legacy')
                    text = ('Новая заявка. Вы можете уточнить детали у заявителя.' if owner else
                            'Заявка отправлена. Дождитесь ответа приюта. Если есть вопросы, напишите здесь.')
                elif state in ('одобрено', 'одобрена'):
                    text = 'Заявка одобрена.'
                    if kind == 'Опека':
                        text += ' Срок опеки до ' + display_date(event.get('end')) + '.'
                    shelter = data.find_by_id(data.USERS, pet['shelter_id']) or {}
                    address = (shelter.get('address') or '').strip()
                    if address:
                        text += f' Ждём вас по адресу: {address}. Согласуйте время встречи в чате.'
                    elif not owner:
                        text += ' Уточните адрес и время встречи в чате.'
                elif state in ('отклонено', 'отклонена'):
                    text = 'Заявка отклонена.'
                    if event.get('reason'):
                        text += ' Причина — ' + event['reason']
                elif state == 'отозвана':
                    text = 'Заявитель отозвал заявку.'
                    notify = True
                elif state == 'продлена':
                    key = base + event['end']
                    text = 'Опека продлена до ' + display_date(event['end'])
                    notify = True
                elif state == 'завершена':
                    text = 'Приют подтвердил возврат. Опека завершена.'
                elif event.get('reminder'):
                    key += event['end']
                    text += ' · ' + display_date(event['end'])
                    notify = True
                yield dict(system=True, peer=peer, title=title, body=text, key=key,
                           sent_at=event['at'], notify=notify,
                           fresh=notify and not event.get('legacy') and key not in seen)
