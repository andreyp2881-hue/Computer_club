import sqlite3

conn = sqlite3.connect('schedule.db')
cursor = conn.cursor()

cursor.execute('SELECT DISTINCT teacher FROM schedule ORDER BY teacher')
teachers = [row[0] for row in cursor.fetchall()]
print('Преподаватели:', len(teachers))
for t in teachers[:10]:
    print('  -', t)
if len(teachers) > 10:
    print(f'  ... и еще {len(teachers) - 10}')

cursor.execute('SELECT DISTINCT day_of_week FROM schedule')
days = [row[0] for row in cursor.fetchall()]
print('Дни недели:', days)

cursor.execute('SELECT COUNT(*) FROM schedule WHERE status = "free"')
print('Свободных занятий:', cursor.fetchone()[0])

cursor.execute('SELECT COUNT(*) FROM schedule WHERE status = "booked"')
print('Занятых занятий:', cursor.fetchone()[0])

conn.close()
