import requests
from bs4 import BeautifulSoup

session = requests.Session()

# Получаем страницу входа
print('1. Получаем страницу входа...')
r1 = session.get('https://appevent.ru/login')
print(f'   Статус: {r1.status_code}')

soup = BeautifulSoup(r1.content, 'html.parser')

# Ищем CSRF токен
csrf_token = soup.find('input', {'name': '_token'})
if csrf_token:
    print(f'   CSRF token: {csrf_token.get("value")[:20]}...')
else:
    print('   CSRF token НЕ найден!')

# Ищем поля формы
form = soup.find('form')
if form:
    print('   Найдена форма:')
    for inp in form.find_all('input'):
        name = inp.get('name', '')
        value = inp.get('value', '')
        if name:
            display_val = value[:20] if value else "(empty)"
            print(f'     - {name}={display_val}...')

# Пробуем отправить как form-data (правильно)
print()
print('2. Отправляем как form-data...')
login_data = {
    'email': 'vecherinka.vif.00@mail.ru',
    'password': 'per5Nu',
    'submit': '1',
    'RedirectUri': ''
}
if csrf_token:
    login_data['_token'] = csrf_token.get('value')

r2 = session.post('https://appevent.ru/login',
    data=login_data,
    headers={'Content-Type': 'application/x-www-form-urlencoded'},
    allow_redirects=True)
print(f'   Статус: {r2.status_code}')
print(f'   URL: {r2.url}')
print(f'   Длина: {len(r2.text)}')
print(f'   Cookies: {dict(session.cookies)}')

# Проверяем признаки входа
has_logout = 'logout' in r2.text.lower()
has_profile = '/profile' in r2.url
print(f'   Has logout: {has_logout}')
print(f'   Has profile: {has_profile}')
