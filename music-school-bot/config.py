import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Token
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "your_bot_token_here")

# Настройки сайта
SITE_URL = os.getenv("SITE_URL", "https://appevent.ru")
ADMIN_LOGIN = os.getenv("ADMIN_LOGIN", "vecherinka.vif.00@mail.ru")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "per5Nu")

# Расписание по умолчанию
DEFAULT_SCHEDULE = [
    {"day": "Понедельник", "time": "10:00", "teacher": "Иванова", "subject": "Фортепиано", "class": "1A", "student": "", "status": "Свободно"},
    {"day": "Понедельник", "time": "11:00", "teacher": "Петров", "subject": "Гитара", "class": "2B", "student": "", "status": "Занято"},
    {"day": "Вторник", "time": "14:00", "teacher": "Сидоров", "subject": "Скрипка", "class": "3A", "student": "", "status": "Свободно"},
]

# Файлы БД
DATABASE_FILE = os.getenv("DATABASE_FILE", "schedule.db")

# Admin Telegram User ID
ADMIN_ID = int(os.getenv("ADMIN_ID", "5112554837"))