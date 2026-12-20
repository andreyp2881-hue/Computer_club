"""
Тест синхронизации через бота
"""
import sys
sys.path.insert(0, '.')

from parser import sync_with_site

print("Тест синхронизации...")
result = sync_with_site()
print(f"Результат: {result}")

if result:
    from database import get_schedule
    schedule = get_schedule()
    print(f"Записей в БД: {len(schedule)}")
else:
    print("Синхронизация не удалась!")
