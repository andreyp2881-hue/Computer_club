import requests
import json

SITE_URL = 'https://appevent.ru'

session = requests.Session()

# Авторизация
print('1. Авторизация...')
login_data = {
    'email': 'vecherinka.vif.00@mail.ru',
    'password': 'per5Nu',
    'submit': '1',
    'RedirectUri': ''
}
r_login = session.post(f'{SITE_URL}/login', data=login_data, allow_redirects=True)
print(f'   Ответ: {r_login.text}')

# Получаем страницу плана и ищем JS код с API вызовами
print()
print('2. Получаем страницу plan...')
r_plan = session.get(f'{SITE_URL}/plan')
print(f'   Статус: {r_plan.status_code}')

# Ищем в коде JS переменные с URL-ами
import re

# Ищем все URL из JS
urls_in_code = re.findall(r'["\'](/api[^"\']+)["\']', r_plan.text)
print()
print('3. Найденные API пути в коде:')
for url in set(urls_in_code):
    print(f'   {url}')

# Ищем urlPattern, apiUrl и т.д.
patterns = [
    r'urlPattern["\']?\s*:\s*["\']([^"\']+)["\']',
    r'apiUrl["\']?\s*:\s*["\']([^"\']+)["\']',
    r'eventsUrl["\']?\s*:\s*["\']([^"\']+)["\']',
    r'scheduleUrl["\']?\s*:\s*["\']([^"\']+)["\']',
]

print()
print('4. Поиск паттернов URL:')
for pattern in patterns:
    matches = re.findall(pattern, r_plan.text)
    if matches:
        print(f'   {pattern}: {matches}')

# Проверяем локальное хранилище (в JS коде)
local_storage = re.findall(r'localStorage\.[^\n]+', r_plan.text)
print()
print('5. localStorage:')
for item in list(set(local_storage))[:10]:
    print(f'   {item}')
