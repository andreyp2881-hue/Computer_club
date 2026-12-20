import requests
from bs4 import BeautifulSoup
import re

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

# Получаем /company/events
r = session.get(f'{SITE_URL}/company/events')
print(f'Статус: {r.status_code}')
print(f'Длина: {len(r.text)}')

# Сохраняем
with open('events_page.html', 'w', encoding='utf-8') as f:
    f.write(r.text)
print('Сохранено в events_page.html')

# Ищем HTML таблицы
soup = BeautifulSoup(r.text, 'html.parser')
tables = soup.find_all('table')

print(f'\nНайдено таблиц: {len(tables)}')

# Ищем div с расписанием
divs = soup.find_all('div', class_=lambda x: x and any(
    keyword in str(x).lower() for keyword in ['event', 'schedule', 'lesson', 'timetable']
))
print(f'Найдено div с расписанием: {len(divs)}')

# Ищем скрипты с данными
scripts = soup.find_all('script')
for i, script in enumerate(scripts[:5]):
    content = script.string
    if content and 'event' in content.lower():
        print(f'\nСкрипт {i}:')
        print(content[:500])
        print('...')
