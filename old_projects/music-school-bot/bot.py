"""
Telegram-бот для музыкальной школы
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)

from config import TELEGRAM_BOT_TOKEN, ADMIN_ID
from database import (
    get_schedule, get_free_lessons, book_lesson,
    cancel_booking, get_user_bookings, init_db, get_teachers, get_subjects,
    get_free_lessons_by_date, add_teacher_template, get_teacher_templates,
    get_teacher_templates_by_day, generate_schedule_from_templates,
    set_exception, get_exception, remove_exception, save_user_context,
    get_user_context, clear_user_context, remove_teacher, remove_subject,
    add_admin, remove_admin, get_admins, is_admin,
    create_application, get_user_application, get_applications, update_application_status,
    create_student_profile, get_student_profile, update_student_profile
)
from parser import sync_with_site, MusicSchoolParser

executor = ThreadPoolExecutor(max_workers=5)

USER_SESSIONS = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    clear_user_context(user.id)

    await update.message.reply_text(
        f"Привет, {user.full_name}! 👋\n\n"
        "Я бот музыкальной школы.\n\n"
        "Что хочешь сделать?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📋 Посмотреть расписание", callback_data="show_schedule")],
            [InlineKeyboardButton("📅 Умная запись", callback_data="smart_booking")],
            [InlineKeyboardButton("📝 Мои записи", callback_data="my_bookings")],
            [InlineKeyboardButton("🔄 Синхронизация", callback_data="sync_schedule")],
        ])
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    if query:
        await query.edit_message_text(
            "Главное меню",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 Посмотреть расписание", callback_data="show_schedule")],
                [InlineKeyboardButton("📅 Умная запись", callback_data="smart_booking")],
                [InlineKeyboardButton("📝 Мои записи", callback_data="my_bookings")],
                [InlineKeyboardButton("🔄 Синхронизация", callback_data="sync_schedule")],
                [InlineKeyboardButton("⚙️ Админ-панель", callback_data="admin_panel")],
            ])
        )
    else:
        await update.message.reply_text(
            "Главное меню",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 Посмотреть расписание", callback_data="show_schedule")],
                [InlineKeyboardButton("📅 Умная запись", callback_data="smart_booking")],
                [InlineKeyboardButton("📝 Мои записи", callback_data="my_bookings")],
                [InlineKeyboardButton("🔄 Синхронизация", callback_data="sync_schedule")],
                [InlineKeyboardButton("⚙️ Админ-панель", callback_data="admin_panel")],
            ])
        )


async def show_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    free_lessons = get_free_lessons()

    if not free_lessons:
        await query.edit_message_text(
            "Свободных мест пока нет 📉\nПопробуй позже",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="menu")]
            ])
        )
        return

    text = "📅 **Свободное расписание**\n\n"
    current_date = None
    for item in free_lessons:
        if item['date'] != current_date:
            current_date = item['date']
            text += f"**{current_date}**\n"
        text += (
            f"  🟢 {item['time']} - "
            f"{item['subject']} ({item['teacher']})\n"
        )
        text += "\n"

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Записаться", callback_data="smart_booking")],
            [InlineKeyboardButton("Назад", callback_data="menu")]
        ])
    )


def get_week_start_date(base_date: datetime, week_offset: int) -> datetime:
    days_since_monday = base_date.weekday()
    week_start = base_date - timedelta(days=days_since_monday)
    return week_start + timedelta(days=7 * week_offset)


async def smart_booking_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    user_id = update.effective_user.id
    save_user_context(user_id, "smart_booking_select_instrument", {})

    subjects = get_subjects()
    # Фильтруем ненужные предметы - только инструменты
    exclude = ['Musbooking', 'Урок', 'musbooking']
    subjects = [s for s in subjects if s not in exclude]

    if not subjects:
        # Дефолтный список с новыми инструментами
        subjects = ['Фортепиано', 'Гитара акустическая', 'Гитара бас', 'Скрипка', 'Виолончель',
                   'Укулеле', 'Вокал', 'Арфа', 'Барабаны', 'Детские групповые занятия']

    keyboard = []
    row = []
    for subject in subjects:
        row.append(InlineKeyboardButton(subject, callback_data=f"smart_subject_{subject}"))
        if len(row) >= 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    # Пробное занятие отдельной кнопкой
    keyboard.append([InlineKeyboardButton("Пробное занятие", callback_data="smart_subject_Пробное занятие")])
    keyboard.append([InlineKeyboardButton("Назад", callback_data="menu")])

    await query.edit_message_text(
        "🎹 Выбери инструмент:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def smart_select_instrument(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    subject_name = query.data.split('_', 2)[2]
    context.user_data['selected_subject'] = subject_name

    user_id = update.effective_user.id

    # Пробное занятие - показываем выбор длительности (30 или 60 мин)
    if subject_name == 'Пробное занятие':
        context.user_data['selected_subject'] = subject_name
        save_user_context(user_id, "smart_booking_select_duration", {"time": "10:00", "subject": subject_name})
        context.user_data['selected_time'] = "10:00"

        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("30 минут", callback_data="duration_30")],
            [InlineKeyboardButton("60 минут", callback_data="duration_60")],
            [InlineKeyboardButton("Назад", callback_data="smart_booking")]
        ])

        await query.edit_message_text(
            f"⏳ Выбери длительность пробного занятия:",
            reply_markup=keyboard
        )
        return

    save_user_context(user_id, "smart_booking_select_instrument", {"subject": subject_name})

    # Показываем выбор времени - ввод вручную
    await query.edit_message_text(
        f"⏳ Введи желаемое время начала для {subject_name}:\n"
        f"Например: 14:00 или 15:30\n\n"
        f"Мы найдем подходящего преподавателя на этот час.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="smart_booking")]
        ])
    )


async def smart_process_time_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка ввода времени от пользователя"""
    text = update.message.text.strip()
    user_id = update.effective_user.id

    # Если пользователь в админ-панели - пропускаем
    if context.user_data.get('waiting_for_admin_id'):
        return

    # Проверяем контекст
    context_data = get_user_context(user_id)

    if context_data and context_data.get('step') == 'smart_booking_select_instrument':
        # Проверяем формат времени
        if not (len(text) >= 4 and text[1] == ':' if len(text) == 4 else (len(text) == 5 and text[2] == ':')):
            await update.message.reply_text(
                "❌ Неверный формат времени. Используй HH:MM (например: 14:00)",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Назад", callback_data="smart_booking")]
                ])
            )
            return

        subject = context.user_data.get('selected_subject')
        context.user_data['selected_time'] = text

        # Сохраняем контекст и ждем выбора длительности
        save_user_context(user_id, "smart_booking_select_duration", {"time": text, "subject": subject})

        # Показываем выбор длительности (только для обычных занятий)
        # Пробное занятие обрабатывается отдельно (30 или 60 минут)
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("45 минут", callback_data="duration_45")],
            [InlineKeyboardButton("60 минут (1 час)", callback_data="duration_60")],
            [InlineKeyboardButton("90 минут (1.5 часа)", callback_data="duration_90")],
            [InlineKeyboardButton("Назад", callback_data="smart_booking")]
        ])

        await update.message.reply_text(
            f"⏳ Выбери длительность занятия для {subject} в {text}:",
            reply_markup=keyboard
        )
    else:
        await update.message.reply_text("Используй меню для записи")


async def smart_select_day(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    day_name = query.data.split('_', 2)[2]

    # Получаем данные из context.user_data или базы
    subject_name = context.user_data.get('selected_subject')
    selected_time = context.user_data.get('selected_time')
    selected_duration = context.user_data.get('selected_duration', 60)

    # Если данных нет, читаем из базы
    if not subject_name or not selected_time:
        user_id = update.effective_user.id
        context_data = get_user_context(user_id)
        if context_data:
            data = context_data.get('data', {})
            if not subject_name:
                subject_name = data.get('subject')
            if not selected_time:
                selected_time = data.get('time')
            if not selected_duration:
                selected_duration = data.get('duration', 60)

    # Вычисляем дату для выбранного дня
    from datetime import datetime as dt, timedelta
    week_offset = context.user_data.get('week_offset', 0)
    base_date = dt.now().date()
    week_start = get_week_start_date(base_date, week_offset)

    days_map = {
        'Понедельник': 0, 'Вторник': 1, 'Среда': 2,
        'Четверг': 3, 'Пятница': 4, 'Суббота': 5, 'Воскресенье': 6
    }
    target_weekday = days_map.get(day_name, 0)
    days_until = (target_weekday - week_start.weekday()) % 7
    lesson_date = week_start + timedelta(days=days_until)
    date_str = lesson_date.strftime('%Y-%m-%d')
    context.user_data['selected_date'] = date_str
    context.user_data['selected_day'] = day_name

    # Проверяем - был ли уже пользователь у нас?
    user_id = update.effective_user.id
    profile = get_student_profile(user_id)

    if profile:
        # Пользователь уже был - показываем свободные слоты
        await show_available_slots(update, context, subject_name, day_name, date_str, selected_time, selected_duration)
    else:
        # Пользователь впервые - показываем анкету
        await show_intake_form(update, context, subject_name, day_name, date_str, selected_time, selected_duration)


async def show_intake_form(update: Update, context: ContextTypes.DEFAULT_TYPE, subject_name, day_name, date_str, selected_time, selected_duration):
    """Показываем анкету для новых пользователей"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    user_id = update.effective_user.id

    # Сохраняем контекст записи
    save_user_context(user_id, "new_user_application", {
        "subject": subject_name,
        "day": day_name,
        "date": date_str,
        "time": selected_time,
        "duration": selected_duration
    })

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Я впервые у нас (без опыта)", callback_data="intake_zero")],
        [InlineKeyboardButton("Играл раньше", callback_data="intake_previous")],
        [InlineKeyboardButton("Играю сейчас", callback_data="intake_current")],
        [InlineKeyboardButton("Назад", callback_data="smart_booking")]
    ])

    await query.edit_message_text(
        f"🎹 Давай познакомимся!\n\n"
        f"Какой у тебя опыт игры на {subject_name}?\n\n"
        f"Мы подберём подходящего преподавателя.",
        reply_markup=keyboard
    )


async def intake_experience_selected(update: Update, context: ContextTypes.DEFAULT_TYPE, experience_level: str) -> None:
    """Обработка выбора уровня опыта"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    user_id = update.effective_user.id

    context.user_data['music_experience'] = experience_level

    # Получаем данные записи из контекста
    context_data = get_user_context(user_id)
    if context_data and context_data.get('step') == 'new_user_application':
        data = context_data.get('data', {})
        subject_name = data.get('subject')
        day_name = data.get('day')
        date_str = data.get('date')
        selected_time = data.get('time')
        selected_duration = data.get('duration', 60)

        # Сохраняем выбор
        context.user_data.update({
            'selected_subject': subject_name,
            'selected_day': day_name,
            'selected_date': date_str,
            'selected_time': selected_time,
            'selected_duration': selected_duration
        })

    await query.edit_message_text(
        f"✅ Запомнил!\n\n"
        f"Теперь введи свои данные:\n"
        f"1️⃣ ФИО (например: Иванов Иван Иванович)\n\n"
        f"Просто напиши сообщением.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="smart_booking")]
        ])
    )


async def show_available_slots(update: Update, context: ContextTypes.DEFAULT_TYPE, subject_name, day_name, date_str, selected_time, selected_duration):
    """Показываем доступные слоты с преподавателями"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    # Получаем всех преподавателей по предмету в этот день
    from database import get_connection
    conn = get_connection()
    cursor = conn.cursor()

    # Ищем слоты с учетом длительности (чтобы места хватило)
    time_parts = selected_time.split(':')
    start_hour = int(time_parts[0])
    start_minute = int(time_parts[1])

    # Для простоты показываем все свободные слоты в день
    cursor.execute("""
        SELECT DISTINCT teacher FROM schedule
        WHERE subject = ? AND day_of_week = ? AND date = ? AND status = 'free'
        ORDER BY teacher
    """, (subject_name, day_name, date_str))
    teachers = [row[0] for row in cursor.fetchall()]
    conn.close()

    if not teachers:
        await query.edit_message_text(
            f"❌ На {day_name} ({date_str}) нет свободных занятий по {subject_name}\n\n"
            f"Попробуй выбрать другой день",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Выбрать другой день", callback_data="smart_booking")],
                [InlineKeyboardButton("Назад", callback_data="menu")]
            ])
        )
        return

    # Формируем список преподавателей - показываем только дни работы и время
    text = f"📅 **Расписание на {day_name} ({date_str}) по {subject_name}**\n\n"
    keyboard = []

    # Получаем расписание преподавателей по шаблонам (когда они работают)
    from database import get_teacher_templates_by_day
    templates = get_teacher_templates_by_day('', day_name)
    templates_by_teacher = {}
    for t in templates:
        if t['teacher'] not in templates_by_teacher:
            templates_by_teacher[t['teacher']] = []
        templates_by_teacher[t['teacher']].append(t)

    for teacher in teachers:
        teacher_templates = templates_by_teacher.get(teacher, [])

        # Показываем информацию о преподавателе
        if teacher_templates:
            # Получаем время работы из шаблонов
            times = [t['time'] for t in teacher_templates]
            time_str = ', '.join(sorted(set(times)))
            text += f"✅ **{teacher}**\n"
            text += f"   🕒 Время: {time_str}\n"
            text += f"   🎵 Предмет: {', '.join(set(t['subject'] for t in teacher_templates))}\n\n"
        else:
            text += f"✅ **{teacher}**\n"
            text += f"   🕒 Информация о времени отсутствует\n\n"

    text += f"Выбери преподавателя для записи на {selected_time} ({selected_duration} мин):"

    # Добавляем кнопки выбора преподавателя
    for teacher in teachers:
        keyboard.append([InlineKeyboardButton(
            f"✅ {teacher}",
            callback_data=f"teacher_select_{teacher}"
        )])

    keyboard.append([InlineKeyboardButton("Назад", callback_data="smart_booking")])

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    context.user_data['selected_duration'] = selected_duration

    week_offset = context.user_data.get('week_offset', 0)
    base_date = datetime.now().date()
    week_start = get_week_start_date(base_date, week_offset)

    days_map = {
        'Понедельник': 0, 'Вторник': 1, 'Среда': 2,
        'Четверг': 3, 'Пятница': 4, 'Суббота': 5, 'Воскресенье': 6
    }
    target_weekday = days_map.get(day_name, 0)
    days_until = (target_weekday - week_start.weekday()) % 7
    lesson_date = week_start + timedelta(days=days_until)
    date_str = lesson_date.strftime('%Y-%m-%d')
    context.user_data['selected_date'] = date_str

    # Ищем подходящих преподавателей
    result = find_best_lesson_slot(subject_name, selected_time, day_name, date_str)

    # Если нет точных слотов, предлагаем альтернативы
    if not result['slots']:
        alternatives_text = ""
        keyboard = []

        # Сначала предлагаем другие времена в тот же день
        if result['alternatives']:
            text = f"❌ На {day_name} ({date_str}) в {selected_time} нет свободных преподавателей\n\n"
            text += f"✅ Альтернативные слоты в этот день:\n\n"

            for alt in result['alternatives'][:5]:
                time = alt['time']
                teacher = alt['teacher']
                duration = alt['duration']
                time_diff = alt.get('time_diff', 0)
                lesson_id = alt['id']

                diff_str = f"+{time_diff} мин" if time_diff > 0 else f"{time_diff} мин"
                text += f"- {teacher} в {time} ({duration} мин, {diff_str})\n"
                keyboard.append([InlineKeyboardButton(
                    f"✅ Записаться к {teacher} в {time}",
                    callback_data=f"lesson_{lesson_id}"
                )])
        else:
            text = f"❌ На {day_name} ({date_str}) в {selected_time} нет свободных преподавателей по {subject_name}\n\n"
            text += "Попробуй выбрать другой день:\n"

            # Показываем следующие 3 дня с доступными занятиями
            for i in range(1, 8):
                next_date = dt.strptime(date_str, '%Y-%m-%d') + timedelta(days=i)
                next_date_str = next_date.strftime('%Y-%m-%d')
                next_day_name = days[days_map[day_name] + i] if days_map[day_name] + i < 7 else days[(days_map[day_name] + i) % 7]

                # Проверяем есть ли занятия в этот день
                cursor.execute("""
                    SELECT DISTINCT subject FROM schedule
                    WHERE status = 'free' AND date = ? AND subject = ?
                """, (next_date_str, subject_name))
                if cursor.fetchone():
                    keyboard.append([InlineKeyboardButton(
                        f"{next_day_name} ({next_date_str})",
                        callback_data=f"smart_day_{next_day_name}"
                    )])

        if not keyboard:
            keyboard.append([InlineKeyboardButton("Выбрать другой день", callback_data="smart_booking")])

        keyboard.append([InlineKeyboardButton("Назад", callback_data="menu")])

        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    # Предлагаем варианты
    text = f"✅ Найдены варианты для {subject_name}:\n\n"
    keyboard = []

    for idx, slot in enumerate(result['slots']):
        teacher = slot['teacher']
        time = slot['time']
        duration = slot['duration']
        lesson_id = slot['id']

        text += f"{idx+1}. {teacher} - {time} ({duration} мин)\n"

        keyboard.append([InlineKeyboardButton(
            f"✅ Записаться к {teacher} в {time}",
            callback_data=f"lesson_{lesson_id}"
        )])

    if result['alternatives']:
        text += "\n**Альтернативные варианты:**\n"
        for alt in result['alternatives'][:3]:
            text += f"- {alt['day']} {alt['time']} у {alt['teacher']} ({alt['duration']} мин)\n"

    text += "\nВыбери удобный вариант:"
    keyboard.append([InlineKeyboardButton("Назад", callback_data=f"smart_day_{day_name}")])

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


def find_best_lesson_slot(subject: str, requested_time: str, requested_day: str, requested_date: str) -> dict:
    from datetime import datetime as dt
    from database import get_connection

    conn = get_connection()
    cursor = conn.cursor()

    result = {'slots': [], 'alternatives': []}

    columns = ['id', 'date', 'day_of_week', 'time', 'teacher', 'subject', 'class_room', 'student', 'status', 'created_at', 'updated_at']

    # Ищем точное совпадение
    cursor.execute("""
        SELECT s.*, t.duration as template_duration
        FROM schedule s
        LEFT JOIN teacher_schedule_templates t ON s.teacher = t.teacher AND s.day_of_week = t.day_of_week
        WHERE s.status = 'free' AND s.subject = ? AND s.day_of_week = ? AND s.time = ?
    """, (subject, requested_day, requested_time))

    for row in cursor.fetchall():
        row_dict = dict(zip(columns, row))
        duration = row_dict.get('template_duration', 60)
        result['slots'].append({
            'id': row_dict['id'],
            'teacher': row_dict['teacher'],
            'time': row_dict['time'],
            'date': row_dict['date'],
            'duration': duration
        })

    # Если нет точного совпадения, ищем окна
    if not result['slots']:
        requested_dt = dt.strptime(requested_time, '%H:%M')
        cursor.execute("""
            SELECT s.*, t.duration as template_duration
            FROM schedule s
            LEFT JOIN teacher_schedule_templates t ON s.teacher = t.teacher AND s.day_of_week = t.day_of_week
            WHERE s.status = 'free' AND s.subject = ? AND s.day_of_week = ?
            ORDER BY s.time
        """, (subject, requested_day))

        for row in cursor.fetchall():
            row_dict = dict(zip(columns, row))
            slot_time = dt.strptime(row_dict['time'], '%H:%M')
            time_diff = abs((slot_time - requested_dt).seconds / 60)

            if time_diff <= 30:
                duration = max(45, row_dict.get('template_duration', 60))
                result['slots'].append({
                    'id': row_dict['id'],
                    'teacher': row_dict['teacher'],
                    'time': row_dict['time'],
                    'date': row_dict['date'],
                    'duration': duration,
                    'time_diff': time_diff
                })

        result['slots'].sort(key=lambda x: x.get('time_diff', 999))

    conn.close()

    # Если нет вариантов на этот день, предлагаем другие временные слоты в тот же день
    if not result['slots']:
        requested_dt = dt.strptime(requested_time, '%H:%M')
        cursor.execute("""
            SELECT s.*, t.duration as template_duration
            FROM schedule s
            LEFT JOIN teacher_schedule_templates t ON s.teacher = t.teacher AND s.day_of_week = t.day_of_week
            WHERE s.status = 'free' AND s.subject = ? AND s.day_of_week = ?
            ORDER BY s.time
        """, (subject, requested_day))

        for row in cursor.fetchall():
            row_dict = dict(zip(columns, row))
            slot_time = dt.strptime(row_dict['time'], '%H:%M')

            # Ищем любой свободный слот в этот день (сдвиг в пределах 2 часов)
            time_diff = abs((slot_time - requested_dt).seconds / 60)

            if time_diff <= 120:  # В пределах 2 часов от запрошенного времени
                duration = max(45, row_dict.get('template_duration', 60))
                result['alternatives'].append({
                    'id': row_dict['id'],
                    'teacher': row_dict['teacher'],
                    'time': row_dict['time'],
                    'date': row_dict['date'],
                    'duration': duration,
                    'time_diff': time_diff,
                    'same_day': True
                })

        result['alternatives'].sort(key=lambda x: x.get('time_diff', 999))

    # Проверяем есть ли хоть один свободный слот в день
    has_any_free_slot = len(result['slots']) > 0 or len(result['alternatives']) > 0

    # Если нет вариантов на этот день, ищем на ближайшие
    if not has_any_free_slot:
        days_map = {'Понедельник': 0, 'Вторник': 1, 'Среда': 2, 'Четверг': 3, 'Пятница': 4, 'Суббота': 5, 'Воскресенье': 6}
        current_day_idx = days_map.get(requested_day, 0)

        for i in range(1, 8):
            next_day_idx = (current_day_idx + i) % 7
            days = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
            next_day = days[next_day_idx]

            next_date = dt.strptime(requested_date, '%Y-%m-%d') + timedelta(days=i)
            next_date_str = next_date.strftime('%Y-%m-%d')

            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT s.*, t.duration as template_duration
                FROM schedule s
                LEFT JOIN teacher_schedule_templates t ON s.teacher = t.teacher AND s.day_of_week = t.day_of_week
                WHERE s.status = 'free' AND s.subject = ? AND s.day_of_week = ?
                ORDER BY s.time
            """, (subject, next_day))

            for row in cursor.fetchall():
                row_dict = dict(zip(columns, row))
                duration = row_dict.get('template_duration', 60)
                result['alternatives'].append({
                    'day': next_day,
                    'date': next_date_str,
                    'time': row_dict['time'],
                    'teacher': row_dict['teacher'],
                    'duration': duration
                })
            conn.close()

    return result


async def confirm_booking(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    lesson_id = int(query.data.split('_', 1)[1])
    context.user_data['selected_lesson'] = lesson_id

    conn = __import__('sqlite3').connect('schedule.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM schedule WHERE id = ?", (lesson_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        await query.edit_message_text("Занятие не найдено")
        return

    columns = ['id', 'date', 'day_of_week', 'time', 'teacher', 'subject', 'class_room', 'student', 'status', 'created_at', 'updated_at']
    lesson = dict(zip(columns, row))

    await query.edit_message_text(
        f"✍️ Введи своё имя и фамилию для записи на:\n"
        f"{lesson['subject']} ({lesson['teacher']})\n"
        f"{lesson['day_of_week']} {lesson['date']} в {lesson['time']}:"
    )


async def process_booking(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    student_name = update.message.text

    lesson_id = context.user_data.get('selected_lesson')

    success, message = book_lesson(lesson_id, user.id, student_name)

    if success:
        await update.message.reply_text(
            f"✅ {message}\n\n"
            f"Ты записан на урок!",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Меню", callback_data="menu")]
            ])
        )
    else:
        await update.message.reply_text(
            f"❌ {message}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Попробовать снова", callback_data="smart_booking")],
                [InlineKeyboardButton("Меню", callback_data="menu")]
            ])
        )


async def my_bookings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    user = update.effective_user
    bookings = get_user_bookings(user.id)

    if not bookings:
        await query.edit_message_text(
            "У тебя пока нет записей 📝",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Записаться", callback_data="smart_booking")],
                [InlineKeyboardButton("Назад", callback_data="menu")]
            ])
        )
        return

    text = "📝 **Твои записи**\n\n"
    for booking in bookings:
        text += (
            f"📅 {booking['day_of_week']} {booking['time']}\n"
            f"🎹 {booking['subject']} ({booking['teacher']})\n"
            f"✅ Подтверждено\n\n"
        )

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="menu")]
        ])
    )


async def sync_schedule_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    msg = await query.edit_message_text("🔄 Синхронизация...")

    try:
        loop = asyncio.get_event_loop()
        success = await loop.run_in_executor(executor, sync_with_site)
        logging.info(f"Синхронизация завершена: {success}")

        if success:
            await query.edit_message_text(
                "✅ Расписание обновлено!\n\n"
                "Используй /menu для просмотра",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Меню", callback_data="menu")]
                ])
            )
        else:
            await msg.edit_text(
                "❌ Ошибка синхронизации\n\n"
                "Проверь настройки в config.py",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Меню", callback_data="menu")]
                ])
            )
    except Exception as e:
        logging.error(f"Ошибка в sync_schedule_handler: {e}")
        import traceback
        traceback.print_exc()
        await msg.edit_text(
            f"❌ Ошибка: {str(e)}\n\n"
            "Проверь настройки в config.py",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Меню", callback_data="menu")]
            ])
        )


# ==================== Admin Panel ====================

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user

    if not is_admin(user.id):
        # Если пользователь не в списке админов, проверяем старый ADMIN_ID
        if user.id != ADMIN_ID:
            # Проверяем по ID из контекста
            if context.user_data.get('waiting_for_admin_id'):
                # Разрешаем ввод ID для добавления админа
                pass
            else:
                if update.message:
                    await update.message.reply_text("Доступ запрещен 🔒")
                return

    # Проверяем тип обновления: message или callback_query
    if update.message:
        await update.message.reply_text(
            "⚙️ Админ-панель",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 Обновить расписание", callback_data="sync_schedule")],
                [InlineKeyboardButton("📊 Статистика", callback_data="admin_stats")],
                [InlineKeyboardButton("👥 Управление преподавателями", callback_data="admin_teachers")],
                [InlineKeyboardButton("🎹 Управление предметами", callback_data="admin_subjects")],
                [InlineKeyboardButton("📅 Шаблоны расписания", callback_data="admin_templates")],
                [InlineKeyboardButton("❌ Исключения преподавателей", callback_data="admin_exceptions")],
                [InlineKeyboardButton("✉️ Заявки на запись", callback_data="admin_applications")],
                [InlineKeyboardButton("⚙️ Управление доступом", callback_data="admin_access")],
                [InlineKeyboardButton("Назад", callback_data="menu")],
            ])
        )
    elif update.callback_query:
        query = update.callback_query
        try:
            await query.answer()
        except:
            pass
        await query.edit_message_text(
            "⚙️ Админ-панель",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 Обновить расписание", callback_data="sync_schedule")],
                [InlineKeyboardButton("📊 Статистика", callback_data="admin_stats")],
                [InlineKeyboardButton("👥 Управление преподавателями", callback_data="admin_teachers")],
                [InlineKeyboardButton("🎹 Управление предметами", callback_data="admin_subjects")],
                [InlineKeyboardButton("📅 Шаблоны расписания", callback_data="admin_templates")],
                [InlineKeyboardButton("❌ Исключения преподавателей", callback_data="admin_exceptions")],
                [InlineKeyboardButton("✉️ Заявки на запись", callback_data="admin_applications")],
                [InlineKeyboardButton("⚙️ Управление доступом", callback_data="admin_access")],
                [InlineKeyboardButton("Назад", callback_data="menu")],
            ])
        )


async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    schedule = get_schedule()
    total = len(schedule)
    free = len([l for l in schedule if l['status'] == 'free'])
    booked = len([l for l in schedule if l['status'] == 'booked'])

    await query.edit_message_text(
        f"📊 **Статистика**\n\n"
        f"Всего занятий: {total}\n"
        f"Свободных: {free}\n"
        f"Занятых: {booked}",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_panel")]
        ])
    )


async def admin_teachers(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logging.info("admin_teachers called!")
    query = update.callback_query
    try:
        await query.answer()
    except Exception as e:
        logging.error(f"Error answering query: {e}")
        pass

    teachers = get_teachers()
    logging.info(f"Teachers count: {len(teachers)}")
    if not teachers:
        teachers = ['Иванова', 'Петров', 'Сидоров']
        logging.info("Using default teachers")

    keyboard = []
    row = []
    for idx, teacher in enumerate(teachers):
        # Используем индекс вместо имени чтобы избежать проблемы с длиной callback_data
        row.append(InlineKeyboardButton(teacher, callback_data=f"admin_teacher_{idx}"))
        if len(row) >= 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([
        InlineKeyboardButton("➕ Добавить", callback_data="admin_add_teacher"),
        InlineKeyboardButton("Назад", callback_data="admin_panel")
    ])

    markup = InlineKeyboardMarkup(keyboard)

    # Try to edit message, if fails - send new one
    try:
        await query.edit_message_text(
            "👥 Управление преподавателями",
            reply_markup=markup
        )
        logging.info("Message edited successfully")
    except Exception as e:
        logging.error(f"Error editing message: {e}")
        # Send new message if editing fails
        await query.message.reply_text(
            "👥 Управление преподавателями",
            reply_markup=markup
        )
        logging.info("New message sent")

    # Сохраняем список преподавателей в context чтобы использовать его при удалении/детали
    context.user_data['current_teachers'] = teachers


async def admin_add_teacher_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Запрос имени нового преподавателя"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    user_id = update.effective_user.id
    save_user_context(user_id, "admin_add_teacher", {})

    await query.edit_message_text(
        "Введите имя нового преподавателя:",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_teachers")]
        ])
    )


async def admin_add_teacher_process(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка добавления преподавателя"""
    user = update.effective_user

    if not is_admin(user.id):
        return

    text = update.message.text.strip()

    # Проверяем контекст
    context_data = get_user_context(user.id)
    if context_data and context_data.get('step') == 'admin_add_teacher':
        from database import add_teacher
        add_teacher(text)
        clear_user_context(user.id)

        await update.message.reply_text(
            f"✅ Преподаватель {text} добавлен!",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="admin_teachers")]
            ])
        )
    else:
        await update.message.reply_text("Используй админ-панель")


async def admin_remove_teacher(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Удаление преподавателя"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    # Имя преподавателя сохранено в context
    teacher_name = context.user_data.get('remove_teacher_name')
    if not teacher_name:
        # Пытаемся извлекать по-старому для совместимости
        teacher_name = query.data.split('_', 2)[2]

    from database import remove_teacher
    remove_teacher(teacher_name)

    await query.edit_message_text(
        f"✅ Преподаватель {teacher_name} удален!",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_teachers")]
        ])
    )


async def admin_teacher_detail(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    # Имя преподавателя извлекаем по индексу из context
    idx_str = query.data.split('_', 2)[2]
    idx = int(idx_str)
    teachers = context.user_data.get('current_teachers', [])
    if 0 <= idx < len(teachers):
        teacher_name = teachers[idx]
    else:
        # Fallback для старых callback
        teacher_name = query.data.split('_', 2)[2]

    templates = get_teacher_templates(teacher_name)

    text = f"👤 **{teacher_name}**\n\n"
    if templates:
        text += "Расписание:\n"
        for t in templates:
            text += f"  - {t['day_of_week']} в {t['time']}: {t['subject']} ({t['duration']} мин)\n"
    else:
        text += "Нет расписания\n"

    # Получаем реальные дни работы из расписания (по синхронизации с сайтом)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT day_of_week FROM schedule
        WHERE teacher = ? AND date >= ?
        ORDER BY
            CASE day_of_week
                WHEN 'Понедельник' THEN 1
                WHEN 'Вторник' THEN 2
                WHEN 'Среда' THEN 3
                WHEN 'Четверг' THEN 4
                WHEN 'Пятница' THEN 5
                WHEN 'Суббота' THEN 6
                WHEN 'Воскресенье' THEN 7
            END
    """, (teacher_name, '2026-11-01'))
    working_days = [row[0] for row in cursor.fetchall()]
    conn.close()

    if working_days:
        text += f"\n📅 Дни работы: {', '.join(working_days)}\n"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Добавить шаблон", callback_data=f"add_template_{teacher_name}")],
        [InlineKeyboardButton("📅 Дни работы", callback_data=f"teacher_days_{teacher_name}")],
        [InlineKeyboardButton("❌ Удалить преподавателя", callback_data=f"remove_teacher_{teacher_name}")],
        [InlineKeyboardButton("Назад", callback_data="admin_teachers")]
    ])

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=keyboard
    )


async def admin_teacher_days(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Показать дни работы преподавателя"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    # Имя преподавателя из callback
    data = query.data.split('_', 2)
    if len(data) >= 3:
        teacher_name = data[2]
    else:
        teacher_name = query.data.split('_', 2)[2]

    # Получаем дни работы из расписания (по синхронизации с сайтом)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT day_of_week FROM schedule
        WHERE teacher = ? AND date >= ?
        ORDER BY
            CASE day_of_week
                WHEN 'Понедельник' THEN 1
                WHEN 'Вторник' THEN 2
                WHEN 'Среда' THEN 3
                WHEN 'Четверг' THEN 4
                WHEN 'Пятница' THEN 5
                WHEN 'Суббота' THEN 6
                WHEN 'Воскресенье' THEN 7
            END
    """, (teacher_name, '2026-11-01'))
    working_days = [row[0] for row in cursor.fetchall()]
    conn.close()

    # Получаем расписание преподавателя
    templates = get_teacher_templates(teacher_name)

    text = f"📅 **Дни работы {teacher_name}**\n\n"

    if working_days:
        text += f"Работает: {', '.join(working_days)}\n\n"
    else:
        text += "❌ Преподаватель не работает в ближайшее время (нет занятий)\n\n"

    if templates:
        text += "Запланировано по шаблону:\n"
        for t in templates:
            text += f"  - {t['day_of_week']} в {t['time']}: {t['subject']}\n"
    else:
        text += "Нет запланированного расписания\n"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Назад", callback_data=f"admin_teacher_{teacher_name}")],
        [InlineKeyboardButton("В меню преподавателей", callback_data="admin_teachers")]
    ])

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=keyboard
    )


async def admin_subjects(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    subjects = get_subjects()
    if not subjects:
        subjects = ['Фортепиано', 'Гитара акустическая', 'Гитара бас', 'Скрипка', 'Виолончель',
                   'Укулеле', 'Вокал', 'Арфа', 'Барабаны', 'Детские групповые занятия']

    keyboard = []
    row = []
    for subject in subjects:
        row.append(InlineKeyboardButton(subject, callback_data=f"admin_subject_{subject}"))
        if len(row) >= 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([
        InlineKeyboardButton("➕ Добавить", callback_data="admin_add_subject"),
        InlineKeyboardButton("Назад", callback_data="admin_panel")
    ])

    await query.edit_message_text(
        "🎹 Управление предметами",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def admin_add_subject_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    user_id = update.effective_user.id
    save_user_context(user_id, "admin_add_subject", {})

    await query.edit_message_text(
        "Введите название нового предмета:",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_subjects")]
        ])
    )


async def admin_add_subject_process(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user

    if not is_admin(user.id):
        return

    text = update.message.text.strip()

    context_data = get_user_context(user.id)
    if context_data and context_data.get('step') == 'admin_add_subject':
        from database import add_subject
        add_subject(text)
        clear_user_context(user.id)

        await update.message.reply_text(
            f"✅ Предмет {text} добавлен!",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="admin_subjects")]
            ])
        )
    else:
        await update.message.reply_text("Используй админ-панель")


async def admin_remove_subject(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    subject_name = query.data.split('_', 2)[2]

    from database import remove_subject
    remove_subject(subject_name)

    await query.edit_message_text(
        f"✅ Предмет {subject_name} удален!",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_subjects")]
        ])
    )


async def admin_templates(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    templates = get_teacher_templates()

    text = "📅 **Шаблоны расписания**\n\n"
    if templates:
        for t in templates:
            text += f"{t['teacher']} - {t['day_of_week']} в {t['time']}: {t['subject']}\n"
    else:
        text += "Нет шаблонов\n"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Добавить шаблон", callback_data="admin_add_template")],
        [InlineKeyboardButton("Назад", callback_data="admin_panel")]
    ])

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=keyboard
    )


async def admin_exceptions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Просмотр и управление исключениями преподавателей"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    teachers = get_teachers()

    text = "❌ **Исключения преподавателей**\n\n"
    text += "Исключения используются для отпуска, больничных и т.д.\n\n"

    if not teachers:
        teachers = ['Иванова', 'Петров', 'Сидоров']

    keyboard = []
    row = []
    for idx, teacher in enumerate(teachers):
        row.append(InlineKeyboardButton(teacher, callback_data=f"exc_teacher_{idx}"))
        if len(row) >= 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("Назад", callback_data="admin_panel")])

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def admin_exc_select_teacher(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Выбор преподавателя для управления исключениями"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    # Имя преподавателя извлекаем по индексу из context
    idx_str = query.data.split('_', 2)[2]
    idx = int(idx_str)
    teachers = context.user_data.get('current_teachers', [])
    if 0 <= idx < len(teachers):
        teacher_name = teachers[idx]
    else:
        # Fallback для старых callback
        teacher_name = query.data.split('_', 2)[2]
    context.user_data['exc_teacher'] = teacher_name

    # Получаем исключения
    from database import get_connection
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM teacher_exceptions WHERE teacher = ? ORDER BY exception_date DESC
    ''', (teacher_name,))
    exceptions = cursor.fetchall()
    conn.close()

    columns = ['id', 'teacher', 'exception_date', 'exception_type', 'original_time', 'new_time', 'new_class_room', 'reason', 'created_at']
    exc_list = [dict(zip(columns, row)) for row in exceptions]

    text = f"❌ **Исключения для {teacher_name}**\n\n"
    if exc_list:
        for exc in exc_list:
            date = exc['exception_date']
            type_name = 'Отсутствует' if exc['exception_type'] == 'unavailable' else 'Изменение'
            text += f"- {date}: {type_name}"
            if exc['reason']:
                text += f" ({exc['reason']})"
            text += f" [удалить](callback_data=exc_remove_{exc['id']})\n"
    else:
        text += "Нет исключений\n"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Добавить исключение", callback_data=f"exc_add_{teacher_name}")],
        [InlineKeyboardButton("Назад", callback_data="admin_exceptions")]
    ])

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=keyboard
    )


async def admin_exc_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Начало добавления исключения"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    # Имя преподавателя извлекаем по индексу из context
    idx_str = query.data.split('_', 2)[2]
    idx = int(idx_str)
    teachers = context.user_data.get('current_teachers', [])
    if 0 <= idx < len(teachers):
        teacher_name = teachers[idx]
    else:
        # Fallback для старых callback
        teacher_name = query.data.split('_', 2)[2]
    context.user_data['exc_teacher'] = teacher_name

    # Выбираем тип исключения
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Отсутствует (отпуск/больничный)", callback_data=f"exc_type_unavailable_{teacher_name}")],
        [InlineKeyboardButton("Время/место изменены", callback_data=f"exc_type_changed_{teacher_name}")],
        [InlineKeyboardButton("Назад", callback_data="admin_exceptions")]
    ])

    await query.edit_message_text(
        "Выбери тип исключения:",
        reply_markup=keyboard
    )


async def admin_exc_add_date_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Запрос даты исключения"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    data = query.data.split('_', 3)
    exc_type = data[2]
    teacher_name = data[3]

    context.user_data['exc_type'] = exc_type
    context.user_data['exc_teacher'] = teacher_name

    await query.edit_message_text(
        f"Введите дату исключения для {teacher_name} (формат YYYY-MM-DD):",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_exceptions")]
        ])
    )


async def admin_exc_add_date_process(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка даты исключения"""
    text = update.message.text.strip()
    user = update.effective_user

    if not is_admin(user.id):
        return

    teacher_name = context.user_data.get('exc_teacher')
    exc_type = context.user_data.get('exc_type')

    if not teacher_name or not exc_type:
        await update.message.reply_text("Ошибка. Попробуй снова.")
        return

    # Проверяем формат даты
    import re
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', text):
        await update.message.reply_text(
            "❌ Неверный формат. Используй YYYY-MM-DD (например: 2026-11-15)",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="admin_exceptions")]
            ])
        )
        return

    context.user_data['exc_date'] = text

    from database import set_exception
    set_exception(teacher_name, text, exc_type)

    clear_user_context(user.id)

    await update.message.reply_text(
        f"✅ Исключение добавлено!\n\n"
        f"{teacher_name}: {text} - {exc_type}",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_exceptions")]
        ])
    )


async def admin_exc_remove(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Удаление исключения"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    data = query.data.split('_')
    if len(data) >= 4 and data[1] == 'remove':
        exc_id = int(data[2])
        from database import remove_exception
        remove_exception(exc_id)

        await query.edit_message_text(
            "✅ Исключение удалено!",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="admin_exceptions")]
            ])
        )


async def admin_add_template_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    teachers = get_teachers()
    if not teachers:
        teachers = ['Иванова', 'Петров', 'Сидоров']

    # Сохраняем список преподавателей в context
    context.user_data['current_teachers'] = teachers

    keyboard = []
    row = []
    for idx, teacher in enumerate(teachers):
        row.append(InlineKeyboardButton(teacher, callback_data=f"template_teacher_{idx}"))
        if len(row) >= 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("Меню", callback_data="admin_panel")])

    await query.edit_message_text(
        "Выбери преподавателя:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def template_select_teacher(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    # Имя преподавателя извлекаем по индексу из context
    idx_str = query.data.split('_', 2)[2]
    idx = int(idx_str)
    teachers = context.user_data.get('current_teachers', [])
    if 0 <= idx < len(teachers):
        teacher_name = teachers[idx]
    else:
        # Fallback для старых callback
        teacher_name = query.data.split('_', 2)[2]
    context.user_data['template_teacher'] = teacher_name

    days = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
    keyboard = []
    row = []
    for day in days:
        row.append(InlineKeyboardButton(day, callback_data=f"template_day_{day}"))
        if len(row) >= 3:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("Назад", callback_data="admin_add_template")])

    await query.edit_message_text(
        f"Выбери день для {teacher_name}:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def template_select_day(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    day_name = query.data.split('_', 2)[2]
    context.user_data['template_day'] = day_name

    times = ['09:00', '10:00', '11:00', '12:00', '13:00', '14:00', '15:00', '16:00', '17:00', '18:00', '19:00', '20:00']
    keyboard = []
    row = []
    for time in times:
        row.append(InlineKeyboardButton(time, callback_data=f"template_time_{time}"))
        if len(row) >= 4:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("Назад", callback_data="admin_add_template")])

    await query.edit_message_text(
        "Выбери время:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def template_select_time(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    time = query.data.split('_', 2)[2]
    context.user_data['template_time'] = time

    subjects = get_subjects()
    if not subjects:
        subjects = ['Фортепиано', 'Гитара', 'Скрипка', 'Виолончель', 'Укулеле', 'Вокал']

    keyboard = []
    row = []
    for subject in subjects:
        row.append(InlineKeyboardButton(subject, callback_data=f"template_subject_{subject}"))
        if len(row) >= 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("Назад", callback_data="admin_add_template")])

    await query.edit_message_text(
        "Выбери предмет:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def template_select_subject(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    subject = query.data.split('_', 2)[2]
    teacher = context.user_data.get('template_teacher')
    day = context.user_data.get('template_day')
    time = context.user_data.get('template_time')

    if teacher and day and time and subject:
        add_teacher_template(teacher, day, time, subject, duration=60)
        await query.edit_message_text(
            f"✅ Шаблон добавлен!\n\n"
            f"{teacher} - {day} в {time}: {subject}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="admin_templates")]
            ])
        )
    else:
        await query.edit_message_text(
            "Ошибка добавления шаблона",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="admin_templates")]
            ])
        )


async def admin_access_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Управление доступом к админке"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    admins = get_admins()

    text = "⚙️ **Управление доступом к админке**\n\n"
    if admins:
        text += "Текущие админы:\n"
        for admin in admins:
            text += f"- {admin['full_name']} (@{admin['user_name']}) [{admin['user_id']}]\n"
    else:
        text += "Нет админов. Ты первый!\n"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Добавить админа", callback_data="add_admin")],
        [InlineKeyboardButton("Назад", callback_data="admin_panel")]
    ])

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=keyboard
    )


async def admin_access_add_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Запрос ID для добавления админа"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    user_id = update.effective_user.id

    # Проверяем что текущий пользователь - админ
    if not is_admin(user_id):
        await query.edit_message_text(
            "❌ У тебя нет доступа к этой функции",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="admin_panel")]
            ])
        )
        return

    # Сохраняем состояние в базу данных и context
    save_user_context(user_id, "add_admin", {"step": "waiting_for_id"})
    context.user_data['waiting_for_admin_id'] = True

    await query.edit_message_text(
        "Отправь мне ID пользователя которого хочешь сделать админом.\n"
        "ID можно узнать через @userinfobot или по ссылке:\n"
        "https://t.me/userinfobot",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_access")]
        ])
    )


async def admin_access_add_process(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка добавления админа по ID или юзернейму"""
    logging.info(f"admin_access_add_process called! text={update.message.text}")
    text = update.message.text.strip()
    user = update.effective_user

    in_admin_flow = context.user_data.get('waiting_for_admin_id')
    logging.info(f"in_admin_flow={in_admin_flow}")

    if not in_admin_flow:
        context_data = get_user_context(user.id)
        if context_data and context_data.get('step') == 'add_admin':
            in_admin_flow = True
            context.user_data['waiting_for_admin_id'] = True

    if not in_admin_flow:
        logging.info("Not in admin flow - returning")
        return
    logging.info("In admin flow, checking is_admin...")

    if not is_admin(user.id):
        logging.info(f"User {user.id} is not admin - returning")
        # Сбрасываем контекст
        clear_user_context(user.id)
        context.user_data['waiting_for_admin_id'] = False
        await update.message.reply_text("❌ У тебя нет доступа к этой функции")
        return
        logging.info(f"User {user.id} is admin, processing...")

    # Обработка юзернейма (например @Andreyp2881)
    if text.startswith('@'):
        new_username = text[1:]  # Убираем @
        new_user_id = None  # ID будем узнавать позже или использовать username
        new_user_name = new_username
        new_full_name = f"@{new_username}"
    else:
        try:
            new_user_id = int(text)
        except ValueError:
            await update.message.reply_text(
                "❌ ID должен быть числом или юзернеймом (@name). Попробуй снова.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Назад", callback_data="admin_access")]
                ])
            )
            return
        new_user_name = f"user{new_user_id}"
        new_full_name = f"User {new_user_id}"

    # Добавляем админа
    add_admin(new_user_id, new_user_name, new_full_name)

    clear_user_context(user.id)
    context.user_data['waiting_for_admin_id'] = False

    await update.message.reply_text(
        f"✅ Пользователь {new_user_name} добавлен как админ!",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_access")]
        ])
    )


async def admin_access_remove(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Удаление админа"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    user_id = int(query.data.split('_', 2)[2])

    # Проверяем что текущий пользователь - админ
    if not is_admin(query.effective_user.id):
        return

    remove_admin(user_id)

    await query.edit_message_text(
        f"✅ Пользователь удален из админов!",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_access")]
        ])
    )


def main() -> None:
    logging.info("Инициализация...")
    init_db()

    # Если нет админов в базе, добавляем ADMIN_ID из config.py
    admins = get_admins()
    if not admins and ADMIN_ID != 0:
        logging.info(f"Добавление ADMIN_ID ({ADMIN_ID}) в список админов...")
        # Получаем username из Telegram через бота
        add_admin(ADMIN_ID, "Andreyp2881", "Администратор")

    logging.info("Запуск бота...")
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("menu", menu))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(CommandHandler("Andreyp2881", admin_panel))

    # Callbacks для меню
    application.add_handler(CallbackQueryHandler(menu, pattern="^menu$"))
    application.add_handler(CallbackQueryHandler(show_schedule, pattern="^show_schedule$"))
    application.add_handler(CallbackQueryHandler(my_bookings, pattern="^my_bookings$"))
    application.add_handler(CallbackQueryHandler(sync_schedule_handler, pattern="^sync_schedule$"))
    application.add_handler(CallbackQueryHandler(admin_stats, pattern="^admin_stats$"))

    # Умная запись
    application.add_handler(CallbackQueryHandler(smart_booking_start, pattern="^smart_booking$"))
    application.add_handler(CallbackQueryHandler(smart_select_instrument, pattern=r"^smart_subject_.*"))
    application.add_handler(CallbackQueryHandler(smart_select_day, pattern=r"^smart_day_.*"))

    # Обработка выбора опыта (для новых пользователей)
    application.add_handler(CallbackQueryHandler(intake_experience_zero, pattern="^intake_zero$"))
    application.add_handler(CallbackQueryHandler(intake_experience_previous, pattern="^intake_previous$"))
    application.add_handler(CallbackQueryHandler(intake_experience_current, pattern="^intake_current$"))

    # Обработка выбора преподавателя
    application.add_handler(CallbackQueryHandler(teacher_select, pattern=r"^teacher_select_.*"))

    # Обработка текста для ввода времени (умная запись)
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND &
        filters.ChatType.PRIVATE,
        smart_process_time_input
    ))

    # Обработка ввода ID для добавления админа (только если ждем)
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND &
        filters.ChatType.PRIVATE,
        admin_access_add_process
    ))

    # Стандартная запись
    application.add_handler(CallbackQueryHandler(confirm_booking, pattern=r"^lesson_\d+$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, process_booking))

    # Админ-панель
    application.add_handler(CallbackQueryHandler(admin_panel, pattern="^admin_panel$"))
    application.add_handler(CallbackQueryHandler(admin_teachers, pattern="^admin_teachers$"))
    application.add_handler(CallbackQueryHandler(admin_add_teacher_input, pattern="^admin_add_teacher$"))
    application.add_handler(CallbackQueryHandler(admin_remove_teacher, pattern=r"^remove_teacher_.*"))
    application.add_handler(CallbackQueryHandler(admin_teacher_detail, pattern=r"^admin_teacher_.*"))

    # Обработка добавления преподавателя
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND &
        filters.ChatType.PRIVATE,
        admin_add_teacher_process
    ))

    application.add_handler(CallbackQueryHandler(admin_subjects, pattern="^admin_subjects$"))
    application.add_handler(CallbackQueryHandler(admin_add_subject_input, pattern="^admin_add_subject$"))
    application.add_handler(CallbackQueryHandler(admin_remove_subject, pattern=r"^remove_subject_.*"))

    # Обработка добавления предмета
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND &
        filters.ChatType.PRIVATE,
        admin_add_subject_process
    ))

    application.add_handler(CallbackQueryHandler(admin_templates, pattern="^admin_templates$"))
    application.add_handler(CallbackQueryHandler(admin_exceptions, pattern="^admin_exceptions$"))
    application.add_handler(CallbackQueryHandler(admin_exc_select_teacher, pattern=r"^exc_teacher_.*"))
    application.add_handler(CallbackQueryHandler(admin_exc_add_start, pattern=r"^exc_add_.*"))
    application.add_handler(CallbackQueryHandler(admin_exc_add_date_input, pattern=r"^exc_type_.*"))
    application.add_handler(CallbackQueryHandler(admin_exc_remove, pattern=r"^exc_remove_\d+$"))

    # Обработка ввода даты исключения
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND &
        filters.ChatType.PRIVATE,
        admin_exc_add_date_process
    ))

    # Управление доступом к админке
    application.add_handler(CallbackQueryHandler(admin_access_start, pattern="^admin_access$"))
    application.add_handler(CallbackQueryHandler(admin_access_add_input, pattern="^add_admin$"))
    application.add_handler(CallbackQueryHandler(admin_access_remove, pattern=r"^remove_admin_\d+$"))

    # Обработка ввода ID для добавления админа
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND &
        filters.ChatType.PRIVATE,
        admin_access_add_process
    ))

    # Заявки на запись
    application.add_handler(CallbackQueryHandler(admin_applications, pattern="^admin_applications$"))
    application.add_handler(CallbackQueryHandler(admin_approve_application, pattern=r"^app_approve_\d+$"))

    # Добавление шаблонов
    application.add_handler(CallbackQueryHandler(admin_add_template_start, pattern="^admin_add_template$"))
    application.add_handler(CallbackQueryHandler(template_select_teacher, pattern=r"^template_teacher_.*"))
    application.add_handler(CallbackQueryHandler(template_select_day, pattern=r"^template_day_.*"))
    application.add_handler(CallbackQueryHandler(template_select_time, pattern=r"^template_time_.*"))
    application.add_handler(CallbackQueryHandler(template_select_subject, pattern=r"^template_subject_.*"))

    # Обработка выбора длительности для записи
    application.add_handler(CallbackQueryHandler(smart_select_duration, pattern=r"^duration_\d+$"))

    # Дни работы преподавателя
    application.add_handler(CallbackQueryHandler(admin_teacher_days, pattern=r"^teacher_days_.*"))

    logging.info("Бот запущен!")
    application.run_polling()


async def smart_select_duration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Выбор длительности занятия"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    duration_str = query.data.split('_', 1)[1]
    duration = int(duration_str)

    user_id = update.effective_user.id
    context_data = get_user_context(user_id)

    if context_data and context_data.get('step') == 'smart_booking_select_duration':
        time_str = context_data.get('data', {}).get('time', '00:00')
        subject = context_data.get('data', {}).get('subject', '')

        # Пробное занятие - используем выбранную длительность (30 или 60 минут)
        # Обычные занятия - используют выбранную длительность (45, 60 или 90 минут)

        # Сохраняем длительность и переходим к выбору дня
        save_user_context(user_id, "smart_booking_select_day", {"time": time_str, "subject": subject, "duration": duration})
        context.user_data['selected_duration'] = duration

        # Сначала показываем день недели в начале списка
        days = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']

        keyboard = []
        row = []
        for day in days:
            row.append(InlineKeyboardButton(day, callback_data=f"smart_day_{day}"))
            if len(row) >= 3:
                keyboard.append(row)
                row = []
        if row:
            keyboard.append(row)
        keyboard.append([InlineKeyboardButton("Назад", callback_data="smart_booking")])

        await query.edit_message_text(
            f"📅 Выбери день для {subject} в {time_str} ({duration} мин):",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        await query.edit_message_text("Используй меню для записи")


# ==================== New User Intake Flow ====================

async def intake_experience_zero(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Пользователь впервые (без опыта)"""
    await intake_experience_selected(update, context, "Полный ноль")


async def intake_experience_previous(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Играл раньше"""
    await intake_experience_selected(update, context, "Играл раньше")


async def intake_experience_current(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Играю сейчас"""
    await intake_experience_selected(update, context, "Играю сейчас")


async def teacher_select(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Выбор преподавателя"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    teacher_name = query.data.split('_', 2)[2]
    context.user_data['selected_teacher'] = teacher_name

    user_id = update.effective_user.id
    context_data = get_user_context(user_id)

    if context_data and context_data.get('step') == 'new_user_application':
        data = context_data.get('data', {})
        # Показываем форму для заполнения ФИО
        await query.edit_message_text(
            f"✅ Выбран преподаватель: {teacher_name}\n\n"
            f"Теперь введи свои данные:\n"
            f"1️⃣ ФИО (например: Иванов Иван Иванович)\n\n"
            f"Просто напиши сообщением.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="smart_booking")]
            ])
        )
        save_user_context(user_id, "new_user_fio", {"teacher": teacher_name})
    else:
        # Пользователь уже был - сразу записываем
        await query.edit_message_text(
            f"⏳ Введи своё ФИО для записи к {teacher_name}:\n"
            f"Например: Иванов Иван Иванович",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="smart_booking")]
            ])
        )


async def process_fio_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка ввода ФИО"""
    text = update.message.text.strip()
    user_id = update.effective_user.id
    user_name = update.effective_user.username or f"user{user_id}"
    full_name = text

    # Проверяем контекст - новая анкета или запись опытного
    context_data = get_user_context(user_id)

    if context_data and context_data.get('step') == 'new_user_application':
        # Это новая заявка - собираем все данные
        data = context_data.get('data', {})
        subject = data.get('subject')
        day = data.get('day')
        date = data.get('date')
        time = data.get('time')
        duration = data.get('duration', 60)
        music_exp = context.user_data.get('music_experience', 'Полный ноль')

        # Ждем контактные данные
        save_user_context(user_id, "new_user_contact", {
            "fio": full_name,
            "subject": subject,
            "day": day,
            "date": date,
            "time": time,
            "duration": duration,
            "experience": music_exp
        })

        await update.message.reply_text(
            f"✅ {full_name}\n\n"
            f"2️⃣ Возраст (сколько лет)?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="smart_booking")]
            ])
        )

    elif context_data and context_data.get('step') == 'new_user_fio':
        # Выбор преподавателя уже сделан
        teacher = context.user_data.get('selected_teacher')
        save_user_context(user_id, "new_user_fio_complete", {"teacher": teacher, "fio": full_name})

        await update.message.reply_text(
            f"✅ {full_name}\n\n"
            f"2️⃣ Возраст (сколько лет)?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="smart_booking")]
            ])
        )

    elif context_data and context_data.get('step') == 'new_user_contact':
        # Обрабатываем возраст
        try:
            age = int(text)
            contact_data = context_data.get('data', {})
            contact = contact_data.get('contact', '')

            # Создаем профиль ученика
            create_student_profile(
                user_id=user_id,
                full_name=context.user_data.get('stored_fio', full_name),
                age=age,
                phone=contact
            )

            # Создаем заявку
            create_application(
                user_id=user_id,
                full_name=context.user_data.get('stored_fio', full_name),
                age=age,
                contact=contact,
                music_experience=context.user_data.get('music_experience', 'Полный ноль'),
                instrument=context.user_data.get('selected_subject', ''),
                preferred_day=context.user_data.get('selected_day', ''),
                preferred_time=context.user_data.get('selected_time', ''),
                notes=f"Преподаватель: {context.user_data.get('selected_teacher', 'не выбран')}"
            )

            clear_user_context(user_id)
            context.user_data.clear()

            await update.message.reply_text(
                f"✅ Заявка отправлена!\n\n"
                f"Мы свяжемся с тобой в ближайшее время.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("В меню", callback_data="menu")]
                ])
            )
        except ValueError:
            await update.message.reply_text(
                "❌ Введите возраст числом!",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Назад", callback_data="smart_booking")]
                ])
            )

    else:
        # Старый flow - опытный пользователь
        lesson_id = context.user_data.get('selected_lesson')
        if lesson_id:
            success, message = book_lesson(lesson_id, user_id, full_name)
            if success:
                await update.message.reply_text(
                    f"✅ {message}\n\n"
                    f"Ты записан на урок!",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("Меню", callback_data="menu")]
                    ])
                )
            else:
                await update.message.reply_text(
                    f"❌ {message}",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("Попробовать снова", callback_data="smart_booking")],
                        [InlineKeyboardButton("Меню", callback_data="menu")]
                    ])
                )


async def process_age_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка ввода возраста"""
    text = update.message.text.strip()
    user_id = update.effective_user.id

    try:
        age = int(text)
    except ValueError:
        await update.message.reply_text(
            "❌ Введите возраст числом!",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="smart_booking")]
            ])
        )
        return

    context.user_data['age'] = age

    # Сохраняем ФИО
    context_data = get_user_context(user_id)
    if context_data:
        data = context_data.get('data', {})
        if 'fio' in data:
            context.user_data['stored_fio'] = data['fio']

    await update.message.reply_text(
        f"✅ {age} лет\n\n"
        f"3️⃣ Контактный номер (Telegram/WhatsApp/Телефон)?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="smart_booking")]
        ])
    )


async def process_contact_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка ввода контактов"""
    text = update.message.text.strip()
    user_id = update.effective_user.id
    contact = text

    context.user_data['contact'] = contact

    # Создаем заявку
    try:
        create_application(
            user_id=user_id,
            full_name=context.user_data.get('stored_fio', 'Не указано'),
            age=context.user_data.get('age', None),
            contact=contact,
            music_experience=context.user_data.get('music_experience', 'Полный ноль'),
            instrument=context.user_data.get('selected_subject', ''),
            preferred_day=context.user_data.get('selected_day', ''),
            preferred_time=context.user_data.get('selected_time', ''),
            notes=f"Преподаватель: {context.user_data.get('selected_teacher', 'не выбран')}"
        )

        clear_user_context(user_id)
        context.user_data.clear()

        await update.message.reply_text(
            f"✅ Заявка отправлена!\n\n"
            f"Мы свяжемся с тобой в ближайшее время.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("В меню", callback_data="menu")]
            ])
        )
    except Exception as e:
        logging.error(f"Ошибка создания заявки: {e}")
        await update.message.reply_text(
            f"❌ Ошибка: {str(e)}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Попробовать снова", callback_data="smart_booking")]
            ])
        )


# ==================== Admin: Applications ====================

async def admin_applications(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Просмотр заявок на запись"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    applications = get_applications('new')

    if not applications:
        await query.edit_message_text(
            "Новых заявок нет 📭",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="admin_panel")]
            ])
        )
        return

    text = f"Envelope **Новые заявки ({len(applications)})**\n\n"
    keyboard = []

    for app in applications:
        text += (
            f"📝 {app['full_name']}\n"
            f"🎹 {app['instrument']}\n"
            f"📅 {app['preferred_day']} {app['preferred_time']}\n"
            f"🎓 {app['music_experience']}\n\n"
        )
        keyboard.append([
            InlineKeyboardButton(
                f"✅ {app['full_name']}",
                callback_data=f"app_approve_{app['id']}"
            )
        ])

    keyboard.append([InlineKeyboardButton("Назад", callback_data="admin_panel")])

    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def admin_approve_application(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Одобрение заявки"""
    query = update.callback_query
    try:
        await query.answer()
    except:
        pass

    app_id = int(query.data.split('_', 2)[2])
    update_application_status(app_id, 'accepted', 'Одобрено администратором')

    await query.edit_message_text(
        f"✅ Заявка одобрена!",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="admin_applications")]
        ])
    )


if __name__ == "__main__":
    main()
