from database import init_db, sync_schedule
from parser import MusicSchoolParser

# Инициализируем БД
print("Инициализация БД...")
init_db()
print("БД инициализирована")

# Запускаем парсинг
parser = MusicSchoolParser()

print("\nЛогинимся на сайт...")
if not parser.login():
    print("Ошибка входа на сайт")
else:
    print("Парсим расписание...")
    schedule_data = parser.parse_schedule()

    if schedule_data:
        print(f"Получено {len(schedule_data)} занятий")
        print("Синхронизируем с БД...")
        sync_schedule(schedule_data)
        print("Синхронизация завершена!")
    else:
        print("Не удалось получить расписание")

# Проверяем БД
print("\nДанные в БД:")
from database import get_schedule
schedule = get_schedule()
print(f"Всего записей: {len(schedule)}")
print("\nПервые 10 записей:")
for s in schedule[:10]:
    print(f"  {s['day_of_week']} {s['time']} - {s['teacher']} ({s['subject']}) - {s['class_room']}")
