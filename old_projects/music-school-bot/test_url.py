import requests
from bs4 import BeautifulSoup

SITE_URL = 'https://appevent.ru/company'

session = requests.Session()

# Авторизация
login_data = {
    'email': 'vecherinka.vif.00@mail.ru',
    'password': 'per5Nu',
    'submit': '1',
    'RedirectUri': ''
}
r_login = session.post(f'{SITE_URL}/login', data=login_data, allow_redirects=True)
print(f'Login response: {r_login.text}')

# Пробуем разные URL
urls = [
    f'{SITE_URL}/plan',
    f'{SITE_URL}/company/plan',
    f'{SITE_URL}/events',
    f'{SITE_URL}/company/events',
    f'https://appevent.ru/plan',
]

for url in urls:
    try:
        r = session.get(url, timeout=10, allow_redirects=True)
        print(f'{url}:')
        print(f'  Статус: {r.status_code}')
        print(f'  URL: {r.url}')
        print(f'  Длина: {len(r.text)}')
        if len(r.text) < 2000:
            print(f'  Текст: {r.text}')
    except Exception as e:
        print(f'{url}: ОШИБКА - {e}')
    print()
