import requests

SITE_URL = 'https://appevent.ru'

session = requests.Session()

# Авторизация
login_data = {
    'email': 'vecherinka.vif.00@mail.ru',
    'password': 'per5Nu',
    'submit': '1',
    'RedirectUri': ''
}
session.post(f'{SITE_URL}/login', data=login_data, allow_redirects=True)

# Пробуем разные пути к расписанию
paths = [
    '/plan',
    '/company/plan',
    '/schedule',
    '/events',
    '/company/events',
    '/api/v1/events',
    '/company/api/events',
    '/api/events/list',
    '/ajax/events',
    '/company/ajax/events',
    '/get-events',
    '/company/get-events',
]

print('Поиск расписания:')
for path in paths:
    try:
        r = session.get(f'{SITE_URL}{path}', timeout=10)
        # Проверяем если это JSON
        content_type = r.headers.get('Content-Type', '')
        is_json = 'json' in content_type
        has_events = 'event' in r.text.lower()

        if r.status_code == 200:
            print(f'  {path}: {r.status_code} (длина: {len(r.text)}, json: {is_json}, events: {has_events})')
            if is_json:
                print(f'    -> JSON! Первые 300 символов: {r.text[:300]}')
    except Exception as e:
        print(f'  {path}: ОШИБКА - {e}')
