"""
Тест бота - проверка импортов
"""

from config import TELEGRAM_BOT_TOKEN
from database import init_db, get_schedule
from parser import MusicSchoolParser, sync_with_site

print("Тест импортов...")

# Инициализация БД
print("Инициализация БД...")
init_db()
print("OK")

# Тест парсера
print("\nТест парсера...")
parser = MusicSchoolParser()
print(f"URL сайта: {parser.site_url}")
print(f"Логин: {parser.login_data['email']}")

# Проверка расписания
print("\nПроверка расписания...")
schedule = get_schedule()
print(f"Записей в БД: {len(schedule)}")

print("\nВсе тесты пройдены!")
