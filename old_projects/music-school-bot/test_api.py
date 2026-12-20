import requests

# Правильный сайт
SITE_URL = 'https://appevent.ru'

session = requests.Session()

# Сначала авторизуемся
print('1. Авторизация...')
login_data = {
    'email': 'vecherinka.vif.00@mail.ru',
    'password': 'per5Nu',
    'submit': '1',
    'RedirectUri': ''
}
r_login = session.post(f'{SITE_URL}/login', data=login_data, allow_redirects=True)
print(f'   Статус: {r_login.status_code}')
print(f'   URL: {r_login.url}')
print(f'   Ответ: {r_login.text[:100]}')

# Пробуем разные API эндпоинты для получения расписания
api_endpoints = [
    f'{SITE_URL}/api/events',
    f'{SITE_URL}/api/planner/events',
    f'{SITE_URL}/api/schedule',
    f'{SITE_URL}/plan?ajax=1',
    f'{SITE_URL}/company/plan/ajax',
]

print()
print('2. Пробуем API эндпоинты...')

for endpoint in api_endpoints:
    try:
        r = session.get(endpoint, timeout=10)
        print(f'   {endpoint}:')
        print(f'      Статус: {r.status_code}')
        print(f'      Content-Type: {r.headers.get("Content-Type")}')
        print(f'      Длина: {len(r.text)}')
        print(f'      Первые 200 символов: {r.text[:200]}')
    except Exception as e:
        print(f'   {endpoint}: ОШИБКА - {e}')
    print()

# Проверяем куки
print('3. Куки после авторизации:')
print(f'   {dict(session.cookies)}')
