from parser import MusicSchoolParser

parser = MusicSchoolParser()

print("Логинимся на сайт...")
if not parser.login():
    print("Ошибка входа на сайт")
else:
    print("Парсим расписание...")
    schedule_data = parser.parse_schedule()

    if schedule_data:
        print(f"Получено {len(schedule_data)} занятий")
        print("\nПервые 10 записей:")
        for i, lesson in enumerate(schedule_data[:10]):
            print(f"\n{i+1}. {lesson}")
    else:
        print("Не удалось получить расписание")
