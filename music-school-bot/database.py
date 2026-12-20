"""
База данных для расписания занятий
Использует SQLite для хранения данных
"""

import sqlite3
from datetime import datetime
from config import DATABASE_FILE


def get_connection():
    """Подключение к базе данных"""
    return sqlite3.connect(DATABASE_FILE)


def init_db():
    """Инициализация базы данных"""
    conn = get_connection()
    cursor = conn.cursor()

    # Таблица расписания с полем date
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            day_of_week TEXT NOT NULL,
            time TEXT NOT NULL,
            teacher TEXT NOT NULL,
            subject TEXT NOT NULL,
            class_room TEXT,
            student TEXT DEFAULT '',
            status TEXT DEFAULT 'free',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица бронирований
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            user_name TEXT,
            schedule_id INTEGER NOT NULL,
            status TEXT DEFAULT 'confirmed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (schedule_id) REFERENCES schedule(id)
        )
    ''')

    # Таблица пользователей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            user_id INTEGER UNIQUE NOT NULL,
            user_name TEXT,
            full_name TEXT,
            phone TEXT,
            role TEXT DEFAULT 'student',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица расписания преподавателей (шаблоны)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS teacher_schedule_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher TEXT NOT NULL,
            day_of_week TEXT NOT NULL,
            time TEXT NOT NULL,
            subject TEXT NOT NULL,
            class_room TEXT,
            duration INTEGER DEFAULT 60,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица исключений для преподавателей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS teacher_exceptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher TEXT NOT NULL,
            exception_date DATE NOT NULL,
            exception_type TEXT NOT NULL,
            original_time TEXT,
            new_time TEXT,
            new_class_room TEXT,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица для хранения контекста пользователя
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_context (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            step TEXT,
            data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица админов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            user_name TEXT,
            full_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица заявок на запись (новые ученики)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            full_name TEXT NOT NULL,
            age INTEGER,
            contact TEXT NOT NULL,
            music_experience TEXT NOT NULL,
            instrument TEXT NOT NULL,
            preferred_day TEXT,
            preferred_time TEXT,
            notes TEXT,
            status TEXT DEFAULT 'new',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица профилей учеников (для тех кто уже учился)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS student_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            age INTEGER,
            phone TEXT,
            telegram TEXT,
            music_experience TEXT,
            previous_instruments TEXT,
            years_of_experience INTEGER,
            current_skill_level TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    conn.commit()
    conn.close()


# ==================== Teacher Schedule Templates ====================

def add_teacher_template(teacher, day_of_week, time, subject, class_room=None, duration=60):
    """Добавить шаблон расписания преподавателя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO teacher_schedule_templates
        (teacher, day_of_week, time, subject, class_room, duration, is_active)
        VALUES (?, ?, ?, ?, ?, ?, 1)
    ''', (teacher, day_of_week, time, subject, class_room, duration))
    conn.commit()
    conn.close()


def remove_teacher_template(template_id):
    """Удалить шаблон расписания преподавателя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM teacher_schedule_templates WHERE id = ?', (template_id,))
    conn.commit()
    conn.close()


def toggle_teacher_template(template_id, active):
    """Включить/выключить шаблон"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE teacher_schedule_templates SET is_active = ? WHERE id = ?', (active, template_id))
    conn.commit()
    conn.close()


def get_teacher_templates(teacher=None):
    """Получить шаблоны расписания преподавателей"""
    conn = get_connection()
    cursor = conn.cursor()
    if teacher:
        cursor.execute('''
            SELECT * FROM teacher_schedule_templates
            WHERE teacher = ? ORDER BY day_of_week, time
        ''', (teacher,))
    else:
        cursor.execute('''
            SELECT * FROM teacher_schedule_templates ORDER BY teacher, day_of_week, time
        ''')
    rows = cursor.fetchall()
    conn.close()

    columns = ['id', 'teacher', 'day_of_week', 'time', 'subject', 'class_room', 'duration', 'is_active', 'created_at']
    return [dict(zip(columns, row)) for row in rows]


def get_teacher_templates_by_day(teacher, day_of_week):
    """Получить шаблоны преподавателя на конкретный день"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM teacher_schedule_templates
        WHERE teacher = ? AND day_of_week = ? AND is_active = 1
        ORDER BY time
    ''', (teacher, day_of_week))
    rows = cursor.fetchall()
    conn.close()

    columns = ['id', 'teacher', 'day_of_week', 'time', 'subject', 'class_room', 'duration', 'is_active', 'created_at']
    return [dict(zip(columns, row)) for row in rows]


def generate_schedule_from_templates(teacher, start_date, end_date):
    """Генерировать расписание из шаблонов на период"""
    from datetime import timedelta

    templates = get_teacher_templates_by_day(teacher, '')
    # Получим все шаблоны и сгруппируем по дню недели
    templates_by_day = {}
    for t in templates:
        if t['day_of_week'] not in templates_by_day:
            templates_by_day[t['day_of_week']] = []
        templates_by_day[t['day_of_week']].append(t)

    days_map = {
        'Понедельник': 0, 'Вторник': 1, 'Среда': 2,
        'Четверг': 3, 'Пятница': 4, 'Суббота': 5, 'Воскресенье': 6
    }

    schedule_data = []
    current_date = start_date

    while current_date <= end_date:
        day_name = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'][current_date.weekday()]
        if day_name in templates_by_day:
            for template in templates_by_day[day_name]:
                # Проверяем исключения
                exception = get_exception(teacher, current_date.strftime('%Y-%m-%d'))
                if exception and exception['exception_type'] == 'unavailable':
                    continue

                schedule_data.append({
                    'date': current_date.strftime('%Y-%m-%d'),
                    'day': day_name,
                    'time': template['time'],
                    'teacher': teacher,
                    'subject': template['subject'],
                    'class_room': template['class_room'],
                    'student': '',
                    'status': 'free'
                })
        current_date += timedelta(days=1)

    return schedule_data


# ==================== Teacher Exceptions ====================

def set_exception(teacher, exception_date, exception_type, original_time=None, new_time=None, new_class_room=None, reason=None):
    """Добавить исключение для преподавателя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO teacher_exceptions
        (teacher, exception_date, exception_type, original_time, new_time, new_class_room, reason)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (teacher, exception_date, exception_type, original_time, new_time, new_class_room, reason))
    conn.commit()
    conn.close()


def remove_exception(exception_id):
    """Удалить исключение"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM teacher_exceptions WHERE id = ?', (exception_id,))
    conn.commit()
    conn.close()


def get_exception(teacher, exception_date):
    """Получить исключение преподавателя на дату"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM teacher_exceptions
        WHERE teacher = ? AND exception_date = ?
        ORDER BY created_at DESC LIMIT 1
    ''', (teacher, exception_date))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    columns = ['id', 'teacher', 'exception_date', 'exception_type', 'original_time', 'new_time', 'new_class_room', 'reason', 'created_at']
    return dict(zip(columns, row))


def get_exceptions_for_week(teacher, week_start):
    """Получить все исключения преподавателя на неделю"""
    from datetime import timedelta

    conn = get_connection()
    cursor = conn.cursor()

    exceptions = []
    for i in range(7):
        current_date = (week_start + timedelta(days=i)).strftime('%Y-%m-%d')
        exc = get_exception(teacher, current_date)
        if exc:
            exceptions.append(exc)

    conn.close()
    return exceptions


# ==================== User Context ====================

def save_user_context(user_id, step, data):
    """Сохранить контекст пользователя"""
    conn = get_connection()
    cursor = conn.cursor()

    import json
    data_json = json.dumps(data)

    cursor.execute('''
        INSERT INTO user_context (user_id, step, data)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET step = ?, data = ?, updated_at = CURRENT_TIMESTAMP
    ''', (user_id, step, data_json, step, data_json))

    conn.commit()
    conn.close()


def get_user_context(user_id):
    """Получить контекст пользователя"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM user_context WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    import json
    columns = ['id', 'user_id', 'step', 'data', 'created_at', 'updated_at']
    context = dict(zip(columns, row))
    context['data'] = json.loads(context['data'])
    return context


def clear_user_context(user_id):
    """Очистить контекст пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM user_context WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()


# ====================Teachers CRUD ====================

def add_teacher(name):
    """Добавить преподавателя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO users (user_name, full_name, role) VALUES (?, ?, ?)', (name, name, 'teacher'))
    conn.commit()
    conn.close()


def remove_teacher(name):
    """Удалить преподавателя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM users WHERE user_name = ? AND role = ?', (name, 'teacher'))
    conn.commit()
    conn.close()


def get_teachers():
    """Получить список всех преподавателей"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT teacher FROM schedule WHERE teacher != "" ORDER BY teacher')
    teachers = [row[0] for row in cursor.fetchall()]
    conn.close()
    return teachers


# ==================== Subjects CRUD ====================

def add_subject(name):
    """Добавить предмет/инструмент"""
    # Предмет уже есть если он в schedule, просто возвращаем True
    subjects = get_subjects()
    if name in subjects:
        return True
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO users (user_name, full_name, role) VALUES (?, ?, ?)', (name, name, 'subject'))
    conn.commit()
    conn.close()
    return True


def remove_subject(name):
    """Удалить предмет/инструмент"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM users WHERE user_name = ? AND role = ?', (name, 'subject'))
    conn.commit()
    conn.close()
    return True


def get_subjects():
    """Получить список всех предметов/инструментов"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT subject FROM schedule WHERE subject != "" ORDER BY subject')
    subjects = [row[0] for row in cursor.fetchall()]
    conn.close()
    return subjects


# ==================== Existing functions ====================

def get_schedule():
    """Получить всё расписание"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM schedule ORDER BY date, day_of_week, time")
    rows = cursor.fetchall()
    conn.close()

    columns = ['id', 'date', 'day_of_week', 'time', 'teacher', 'subject', 'class_room', 'student', 'status', 'created_at', 'updated_at']
    return [dict(zip(columns, row)) for row in rows]


def get_free_lessons():
    """Получить свободные занятия"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM schedule WHERE status = 'free' ORDER BY date, day_of_week, time")
    rows = cursor.fetchall()
    conn.close()

    columns = ['id', 'date', 'day_of_week', 'time', 'teacher', 'subject', 'class_room', 'student', 'status', 'created_at', 'updated_at']
    return [dict(zip(columns, row)) for row in rows]


def get_free_lessons_by_date(date):
    """Получить свободные занятия по дате"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM schedule WHERE status = 'free' AND date = ? ORDER BY day_of_week, time", (date,))
    rows = cursor.fetchall()
    conn.close()

    columns = ['id', 'date', 'day_of_week', 'time', 'teacher', 'subject', 'class_room', 'student', 'status', 'created_at', 'updated_at']
    return [dict(zip(columns, row)) for row in rows]


def book_lesson(schedule_id, user_id, user_name):
    """Забронировать занятие"""
    conn = get_connection()
    cursor = conn.cursor()

    # Проверить, свободно ли
    cursor.execute("SELECT status FROM schedule WHERE id = ?", (schedule_id,))
    result = cursor.fetchone()

    if not result:
        conn.close()
        return False, "Занятие не найдено"

    if result[0] != 'free':
        conn.close()
        return False, "Занятие уже занято"

    # Обновить статус
    cursor.execute('''
        UPDATE schedule SET status = 'booked', student = ? WHERE id = ?
    ''', (user_name, schedule_id))

    # Добавить запись в bookings
    cursor.execute('''
        INSERT INTO bookings (user_id, user_name, schedule_id, status)
        VALUES (?, ?, ?, 'confirmed')
    ''', (user_id, user_name, schedule_id))

    conn.commit()
    conn.close()
    return True, "Занятие забронировано!"


def cancel_booking(booking_id):
    """Отменить бронирование"""
    conn = get_connection()
    cursor = conn.cursor()

    # Получить schedule_id
    cursor.execute("SELECT schedule_id FROM bookings WHERE id = ?", (booking_id,))
    result = cursor.fetchone()

    if not result:
        conn.close()
        return False

    schedule_id = result[0]

    # Удалить из bookings
    cursor.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))

    # Вернуть статус в free
    cursor.execute("UPDATE schedule SET status = 'free', student = '' WHERE id = ?", (schedule_id,))

    conn.commit()
    conn.close()
    return True


def sync_schedule(schedule_data):
    """Синхронизировать расписание"""
    conn = get_connection()
    cursor = conn.cursor()

    # Очищаем старое расписание
    cursor.execute("DELETE FROM schedule")

    for item in schedule_data:
        # Используем дату из парсера, если есть, иначе текущую
        date = item.get('date', datetime.now().strftime('%Y-%m-%d'))
        cursor.execute('''
            INSERT INTO schedule
            (date, day_of_week, time, teacher, subject, class_room, student, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            date,
            item.get('day', ''),
            item.get('time', ''),
            item.get('teacher', ''),
            item.get('subject', ''),
            item.get('class_room', ''),
            item.get('student', ''),
            item.get('status', 'free')
        ))

    conn.commit()
    conn.close()


def get_user_bookings(user_id):
    """Получить записи пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT b.*, s.day_of_week, s.time, s.teacher, s.subject
        FROM bookings b
        JOIN schedule s ON b.schedule_id = s.id
        WHERE b.user_id = ? AND b.status = 'confirmed'
        ORDER BY s.day_of_week, s.time
    ''', (user_id,))
    rows = cursor.fetchall()
    conn.close()

    columns = ['booking_id', 'user_id', 'user_name', 'schedule_id', 'status', 'created_at',
               'day_of_week', 'time', 'teacher', 'subject']
    return [dict(zip(columns, row)) for row in rows]


# ==================== Admins CRUD ====================

def add_admin(user_id, user_name, full_name):
    """Добавить админа"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO admins (user_id, user_name, full_name)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET user_name = ?, full_name = ?
    ''', (user_id, user_name, full_name, user_name, full_name))
    conn.commit()
    conn.close()


def remove_admin(user_id):
    """Удалить админа"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM admins WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()


def get_admins():
    """Получить список всех админов"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, user_name, full_name FROM admins ORDER BY created_at')
    rows = cursor.fetchall()
    conn.close()

    columns = ['user_id', 'user_name', 'full_name']
    return [dict(zip(columns, row)) for row in rows]


def is_admin(user_id):
    """Проверить, является ли пользователь админом"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT 1 FROM admins WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None


# ==================== Applications (New Students) ====================

def create_application(user_id, full_name, age, contact, music_experience, instrument, preferred_day=None, preferred_time=None, notes=None):
    """Создать заявку на запись"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO applications
        (user_id, full_name, age, contact, music_experience, instrument, preferred_day, preferred_time, notes, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'new')
    ''', (user_id, full_name, age, contact, music_experience, instrument, preferred_day, preferred_time, notes))
    conn.commit()
    conn.close()
    return True


def get_application(application_id):
    """Получить заявку по ID"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE id = ?', (application_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    columns = ['id', 'user_id', 'full_name', 'age', 'contact', 'music_experience', 'instrument',
               'preferred_day', 'preferred_time', 'notes', 'status', 'created_at', 'updated_at']
    return dict(zip(columns, row))


def get_user_application(user_id):
    """Получить последнюю заявку пользователя"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE user_id = ? ORDER BY created_at DESC LIMIT 1', (user_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    columns = ['id', 'user_id', 'full_name', 'age', 'contact', 'music_experience', 'instrument',
               'preferred_day', 'preferred_time', 'notes', 'status', 'created_at', 'updated_at']
    return dict(zip(columns, row))


def get_applications(status='new'):
    """Получить заявки по статусу (new, reviewed, accepted, rejected)"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE status = ? ORDER BY created_at DESC', (status,))
    rows = cursor.fetchall()
    conn.close()

    columns = ['id', 'user_id', 'full_name', 'age', 'contact', 'music_experience', 'instrument',
               'preferred_day', 'preferred_time', 'notes', 'status', 'created_at', 'updated_at']
    return [dict(zip(columns, row)) for row in rows]


def update_application_status(application_id, status, notes=None):
    """Обновить статус заявки"""
    conn = get_connection()
    cursor = conn.cursor()
    if notes:
        cursor.execute('''
            UPDATE applications SET status = ?, notes = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?
        ''', (status, notes, application_id))
    else:
        cursor.execute('''
            UPDATE applications SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?
        ''', (status, application_id))
    conn.commit()
    conn.close()
    return True


# ==================== Student Profiles ====================

def create_student_profile(user_id, full_name, age=None, phone=None, telegram=None, music_experience=None,
                           previous_instruments=None, years_of_experience=None, current_skill_level=None):
    """Создать профиль ученика"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO student_profiles
        (user_id, full_name, age, phone, telegram, music_experience, previous_instruments, years_of_experience, current_skill_level)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, full_name, age, phone, telegram, music_experience, previous_instruments, years_of_experience, current_skill_level))
    conn.commit()
    conn.close()
    return True


def update_student_profile(user_id, **kwargs):
    """Обновить профиль ученика"""
    conn = get_connection()
    cursor = conn.cursor()

    fields = []
    values = []
    for key, value in kwargs.items():
        if value is not None:
            fields.append(f"{key} = ?")
            values.append(value)

    if not fields:
        conn.close()
        return False

    values.append(user_id)
    query = f"UPDATE student_profiles SET {', '.join(fields)}, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?"
    cursor.execute(query, values)
    conn.commit()
    conn.close()
    return True


def get_student_profile(user_id):
    """Получить профиль ученика"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM student_profiles WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    columns = ['id', 'user_id', 'full_name', 'age', 'phone', 'telegram', 'music_experience',
               'previous_instruments', 'years_of_experience', 'current_skill_level', 'created_at', 'updated_at']
    return dict(zip(columns, row))


def delete_student_profile(user_id):
    """Удалить профиль ученика"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM student_profiles WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()
    return True


if __name__ == "__main__":
    init_db()
    print("База данных инициализирована")
