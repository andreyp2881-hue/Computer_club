from database import get_schedule

# Проверяем что данные есть в БД
schedule = get_schedule()
print(f"Всего записей в БД: {len(schedule)}")

free = [s for s in schedule if s['status'] == 'free']
booked = [s for s in schedule if s['status'] == 'booked']
print(f"Свободных: {len(free)}")
print(f"Занятых: {len(booked)}")

# Показываем уникальных преподавателей
teachers = list(set([s['teacher'] for s in schedule if s['teacher']]))
print(f"\nПреподаватели: {len(teachers)}")
for t in sorted(teachers):
    print(f"  - {t}")

# Показываем расписание по дням
days = {}
for s in schedule:
    day = s['day_of_week']
    if day not in days:
        days[day] = []
    days[day].append(s)

print(f"\nРасписание по дням:")
for day, lessons in days.items():
    print(f"  {day}: {len(lessons)} занятий")
