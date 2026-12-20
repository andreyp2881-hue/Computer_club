"""
Парсер расписания с сайта appevent.ru
Использует Playwright для парсинга и синхронную работу через ThreadPoolExecutor
"""

import re
import json
from config import SITE_URL, ADMIN_LOGIN, ADMIN_PASSWORD
from database import sync_schedule

try:
    from playwright.sync_api import sync_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False


class MusicSchoolParser:
    def __init__(self):
        self.site_url = SITE_URL.rstrip('/')
        self.login_data = {
            'email': ADMIN_LOGIN,
            'password': ADMIN_PASSWORD,
        }
        self.pw = None
        self.browser = None
        self.context = None
        self.page = None
        self.cookies = []

    def login(self):
        """Синхронная авторизация на сайте через Playwright"""
        if not HAS_PLAYWRIGHT:
            print("Playwright не установлен")
            return False

        pw = None
        try:
            print(f"  URL сайта: {self.site_url}")
            pw = sync_playwright().start()
            self.browser = pw.chromium.launch(headless=True)
            self.context = self.browser.new_context()
            self.page = self.context.new_page()

            self.page.goto(f"{self.site_url}/login", wait_until="networkidle")
            self.page.wait_for_selector('form#loginForm', timeout=10000)
            self.page.fill('input[name="email"]', self.login_data['email'])
            self.page.fill('input[name="password"]', self.login_data['password'])
            self.page.click('input[type="submit"][name="submit"]')
            self.page.wait_for_timeout(2000)

            self.cookies = self.context.cookies()
            print("  -> Вход успешен")
            return True

        except Exception as e:
            print(f"Ошибка авторизации: {e}")
            return False

    def parse_schedule(self):
        """Синхронный парсинг расписания с сайта"""
        if not HAS_PLAYWRIGHT:
            print("Playwright не установлен")
            return []

        try:
            print("  Получаем расписание...")

            # Переходим на страницу плана
            self.page.goto(f"{self.site_url}/plan", wait_until="networkidle")

            # Ждем пока появятся элементы расписания
            try:
                self.page.wait_for_selector('div.timetable__record', timeout=10000)
                print("  Найдены элементы расписания")
            except:
                print("  Элементы расписания не найдены, пробуем продолжить...")

            # Даем время загрузиться
            self.page.wait_for_timeout(3000)

            # Если сегодня воскресенье (1 ноября), переключаем на следующую неделю (понедельник)
            from datetime import datetime, timedelta
            today = datetime.now().date()
            print(f"  Сегодня: {today} ({['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'][today.weekday()]})")

            if today.weekday() == 6:  # Воскресенье
                print("  Сегодня воскресенье, переключаем на следующую неделю...")
                try:
                    # Кликаем на кнопку "следующая неделя"
                    self.page.click('.ae-calendar__switch-next.btn.btn-default.btn-icon')
                    self.page.wait_for_timeout(2000)
                    print("  Переключено на следующую неделю")
                except Exception as e:
                    print(f"  Ошибка переключения недели: {e}")

            # Получаем HTML
            html = self.page.content()
            with open('plan_parsed.html', 'w', encoding='utf-8') as f:
                f.write(html)
            print(f"  HTML сохранён (длина: {len(html)})")

            # Извлекаем данные из DOM
            print("  Извлекаем данные из DOM...")

            schedule_data = self.page.evaluate(r"""
                () => {
                    const lessons = [];

                    // Получаем текущую дату из календаря
                    let current_date = '';
                    const dateElement = document.querySelector('.js-datefilter-trigger span');
                    if (dateElement && dateElement.textContent) {
                        // Формат: "30 октября, пт" или "2 ноября, пн"
                        const dateText = dateElement.textContent.trim();
                        const dayMatch = dateText.match(/(\d{1,2})\s+([а-я]+)/i);
                        if (dayMatch) {
                            const day = dayMatch[1];
                            const monthMap = {
                                'января': '01', 'февраля': '02', 'марта': '03', 'апреля': '04',
                                'мая': '05', 'июня': '06', 'июля': '07', 'августа': '08',
                                'сентября': '09', 'октября': '10', 'ноября': '11', 'декабря': '12'
                            };
                            const month = monthMap[dayMatch[2].toLowerCase()] || '01';
                            current_date = `2026-${month}-${day.padStart(2, '0')}`;
                        }
                    }

                    // Ищем все элементы с классом timetable__record
                    const recordElements = document.querySelectorAll('div.timetable__record');

                    console.log('Найдено record элементов:', recordElements.length);

                    // Маппинг дней недели
                    const dayMap = {
                        'пн': 'Понедельник', 'вт': 'Вторник', 'ср': 'Среда',
                        'чт': 'Четверг', 'пт': 'Пятница', 'сб': 'Суббота', 'вс': 'Воскресенье'
                    };

                    for (const el of recordElements) {
                        // Исключаем скрытые элементы
                        if (el.classList.contains('hide') || el.style.display === 'none') {
                            continue;
                        }

                        // Получаем header элемент
                        const headerEl = el.querySelector('.timetable__record-header');
                        const headerText = headerEl ? headerEl.textContent.trim() : '';

                        // Получаем элемент времени
                        const timeEl = headerEl ? headerEl.querySelector('.timetable__record-time') : null;
                        const timeText = timeEl ? timeEl.textContent.trim() : '';

                        // Получаем desc элемент
                        const descEl = el.querySelector('.timetable__record-desc');
                        const descText = descEl ? descEl.textContent.trim() : '';

                        // Время из элемента time (формат 10:00-11:00)
                        const timeMatch = timeText.match(/(\d{2}:\d{2})-\d{2}:\d{2}/);
                        const startTime = timeMatch ? timeMatch[1] : '00:00';

                        // Имя преподавателя - текст из header без времени и "школа"
                        let teacher = '';
                        if (headerText && timeText) {
                            teacher = headerText.replace(timeText, '').replace(/школа/g, '').trim();
                        }

                        // Тип занятия из desc - только инструменты
                        let subject = '';
                        if (descText) {
                            // Получаем название инструмента из desc
                            const instrumentMatch = descText.match(/([А-Яа-яЁё]+)\s*урок/i);
                            if (instrumentMatch) {
                                subject = instrumentMatch[1];
                            } else if (descText.includes('Фортепиано')) subject = 'Фортепиано';
                            else if (descText.includes('Гитара')) subject = 'Гитара';
                            else if (descText.includes('Скрипка')) subject = 'Скрипка';
                            else if (descText.includes('Виолончель')) subject = 'Виолончель';
                            else if (descText.includes('Укулеле')) subject = 'Укулеле';
                            else if (descText.includes('Вокал')) subject = 'Вокал';
                        }

                        // Зал/класс
                        const resourceId = el.getAttribute('resource_id');
                        let class_room = '';
                        if (resourceId) {
                            const hallEl = document.querySelector(`div.timetable__resource[id="${resourceId}"] div.timetable__resource-name`);
                            if (hallEl) {
                                class_room = hallEl.textContent.trim();
                            }
                        }

                        // Извлекаем студента из desc
                        let student = '';
                        if (descText) {
                            const lines = descText.split('\n').filter(l => l.trim());
                            for (let i = 0; i < lines.length; i++) {
                                const line = lines[i].trim();
                                if (line.includes('Работает')) {
                                    if (i + 1 < lines.length) {
                                        student = lines[i + 1].trim();
                                    }
                                    break;
                                }
                            }
                        }

                        // Определяем статус занятия
                        const hasBookedClass = el.classList.contains('event__status_booked');
                        const hasOpenCard = el.querySelector('.timetable__record-open-card') !== null;
                        const isBooked = hasBookedClass || hasOpenCard;

                        // Определяем день недели из заголовка занятия (формат: "10:00-11:00 Понедельник")
                        let day_of_week = 'Пятница'; // Значение по умолчанию
                        if (headerText) {
                            // Ищем день недели в заголовке
                            const dayMatch = headerText.match(/(Понедельник|Вторник|Среда|Четверг|Пятница|Суббота|Воскресенье)/);
                            if (dayMatch) {
                                day_of_week = dayMatch[1];
                            } else if (current_date) {
                                // Если день недели не найден, вычисляем его из даты
                                const [year, month, day] = current_date.split('-').map(Number);
                                const date = new Date(year, month - 1, day);
                                const days = ['Воскресенье', 'Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота'];
                                day_of_week = days[date.getDay()];
                            }
                        }

                        lessons.push({
                            date: current_date || '2026-10-30',
                            day: day_of_week,
                            time: startTime,
                            teacher: teacher,
                            subject: subject,
                            class_room: class_room,
                            student: student,
                            status: isBooked ? 'booked' : 'free'
                        });
                    }

                    console.log('Всего занятий:', lessons.length);
                    return lessons;
                }
            """)

            print(f"  Найдено элементов: {len(schedule_data)}")
            return schedule_data

        except Exception as e:
            print(f"Ошибка парсинга: {e}")
            import traceback
            traceback.print_exc()
            return []
        finally:
            if self.browser:
                try:
                    self.browser.close()
                except:
                    pass

    def get_teachers(self):
        return ["Иванова", "Петров", "Сидоров", "Смирнова", "Кузнецов"]

    def get_subjects(self):
        return ["Фортепиано", "Гитара", "Скрипка", "Виолончель", "Укулеле", "Сольфеджио"]


def sync_with_site():
    """Синхронная синхронизация с сайтом"""
    if not HAS_PLAYWRIGHT:
        print("Playwright не установлен")
        return False

    parser = MusicSchoolParser()

    try:
        print("Логинимся на сайт...")
        if not parser.login():
            print("Не удалось войти на сайт")
            return False

        print("Парсим расписание...")
        schedule_data = parser.parse_schedule()

        if not schedule_data:
            print("Не удалось получить расписание (список пуст)")
            return False

        print(f"Получено {len(schedule_data)} занятий")

        print("Синхронизируем с БД...")
        sync_schedule(schedule_data)

        print("Синхронизация завершена!")
        return True
    except Exception as e:
        print(f"Ошибка синхронизации: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    sync_with_site()
