import requests
from bs4 import BeautifulSoup

# Правильный сайт
SITE_URL = 'https://appevent.ru'

session = requests.Session()

# Получаем страницу входа
print(f'1. Получаем страницу входа: {SITE_URL}/login')
r1 = session.get(f'{SITE_URL}/login')
print(f'   Статус: {r1.status_code}')
print(f'   URL: {r1.url}')

if r1.status_code == 200:
    soup = BeautifulSoup(r1.content, 'html.parser')

    # Ищем форму
    form = soup.find('form', id='loginForm')
    if form:
        print('   Найдена форма loginForm')

    # Проверяем есть ли у нас куки
    print(f'   Cookies: {dict(session.cookies)}')

# Отправляем данные
print()
print('2. Отправляем данные входа...')
login_data = {
    'email': 'vecherinka.vif.00@mail.ru',
    'password': 'per5Nu',
    'submit': '1',
    'RedirectUri': ''
}

r2 = session.post(f'{SITE_URL}/login',
    data=login_data,
    allow_redirects=True)
print(f'   Статус: {r2.status_code}')
print(f'   URL: {r2.url}')
print(f'   Длина: {len(r2.text)}')

# Сохраняем страницу
with open('login_result.html', 'w', encoding='utf-8') as f:
    f.write(r2.text)
print('   HTML сохранён в login_result.html')

# Проверяем признаки входа
has_logout = 'logout' in r2.text.lower()
has_profile = '/profile' in r2.url
has_error = 'error' in r2.text.lower()
print(f'   Has logout: {has_logout}')
print(f'   Has profile: {has_profile}')
print(f'   Has error: {has_error}')

# Пробуем перейти на plan
print()
print('3. Пытаемся зайти на /plan...')
r3 = session.get(f'{SITE_URL}/plan')
print(f'   Статус: {r3.status_code}')
print(f'   URL: {r3.url}')
print(f'   Длина: {len(r3.text)}')

if r3.status_code == 200:
    with open('plan_result.html', 'w', encoding='utf-8') as f:
        f.write(r3.text)
    print('   HTML сохранён в plan_result.html')
