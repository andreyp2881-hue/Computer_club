import requests
import json

session = requests.Session()

# 1. Открываем страницу входа
print('1. Открываем страницу входа...')
r1 = session.get('https://appevent.ru/login')
print(f'   Статус: {r1.status_code}')

# 2. Получаем CSRF токен если есть
from bs4 import BeautifulSoup
soup = BeautifulSoup(r1.content, 'html.parser')
csrf_token = soup.find('input', {'name': '_token'})
if csrf_token:
    print(f'   CSRF: {csrf_token.get("value")[:10]}...')

# 3. Отправляем как JSON
print('2. Отправляем как JSON...')
payload = {
    'email': 'vecherinka.vif.00@mail.ru',
    'password': 'per5Nu',
    'submit': '1',
    'RedirectUri': ''
}
r2 = session.post('https://appevent.ru/login',
    data=json.dumps(payload),
    headers={'Content-Type': 'application/json'},
    allow_redirects=True)
print(f'   Статус: {r2.status_code}')
print(f'   URL: {r2.url}')
print(f'   Ответ: {r2.text[:500]}')
print(f'   Cookies: {dict(session.cookies)}')
