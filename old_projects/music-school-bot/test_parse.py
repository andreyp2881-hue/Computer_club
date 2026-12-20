from playwright.sync_api import sync_playwright
import json

pw = sync_playwright().start()
browser = pw.chromium.launch(headless=True)
context = browser.new_context()
page = context.new_page()

page.goto('https://appevent.ru/login', wait_until='networkidle')
page.fill('input[name="email"]', 'vecherinka.vif.00@mail.ru')
page.fill('input[name="password"]', 'per5Nu')
page.click('input[type="submit"][name="submit"]')
page.wait_for_timeout(2000)

page.goto('https://appevent.ru/plan', wait_until='networkidle')
page.wait_for_timeout(3000)

# Проверяем все возможные селекторы
all_data = page.evaluate(r"""
    () => {
        const results = {
            records: [],
            records_all: []
        };

        // Получаем все record элементы
        const allRecords = document.querySelectorAll('div.timetable__record');
        console.log('Всего record:', allRecords.length);

        for (const el of allRecords) {
            // Исключаем скрытые элементы
            if (el.classList.contains('hide') || el.style.display === 'none') {
                continue;
            }

            const headerEl = el.querySelector('.timetable__record-header');
            const headerText = headerEl ? headerEl.textContent.trim() : '';

            const timeEl = headerEl ? headerEl.querySelector('.timetable__record-time') : null;
            const timeText = timeEl ? timeEl.textContent.trim() : '';

            const descEl = el.querySelector('.timetable__record-desc');
            const descText = descEl ? descEl.textContent.trim() : '';

            // Время из элемента time
            const timeMatch = timeText.match(/(\d{2}:\d{2})-\d{2}:\d{2}/);
            const startTime = timeMatch ? timeMatch[1] : '00:00';

            // Имя преподавателя - текст из header без времени
            let teacher = '';
            if (headerText && timeText) {
                teacher = headerText.replace(timeText, '').replace(/школа/g, '').trim();
            }
            if (teacher === '') teacher = 'N/A';

            // Тип занятия
            let subject = 'Урок';
            if (descText.includes('Аренда')) subject = 'Аренда';
            else if (descText.includes('Musbooking')) subject = 'Musbooking';
            else if (descText.includes('Персональная')) subject = 'Персональная';

            // Класс
            const resourceId = el.getAttribute('resource_id');
            let class_room = '';
            if (resourceId) {
                const hallEl = document.querySelector(`div.timetable__resource[id="${resourceId}"] div.timetable__resource-name`);
                if (hallEl) class_room = hallEl.textContent.trim();
            }

            // Студент
            let student = '';
            if (descText) {
                const lines = descText.split('\n').filter(l => l.trim());
                for (let i = 0; i < lines.length; i++) {
                    if (lines[i].trim().includes('Работает')) {
                        if (i + 1 < lines.length) student = lines[i + 1].trim();
                        break;
                    }
                }
            }

            // Определяем статус занятия
            const hasBookedClass = el.classList.contains('event__status_booked');
            const hasOpenCard = el.querySelector('.timetable__record-open-card') !== null;
            const isBooked = hasBookedClass || hasOpenCard;

            const lesson = {
                time: startTime,
                teacher: teacher,
                subject: subject,
                class_room: class_room,
                student: student,
                isBooked: isBooked,
                has_header: !!headerEl,
                header_text: headerText.substring(0, 50),
                has_desc: !!descEl,
                desc_text: descText.substring(0, 100)
            };

            results.records_all.push(lesson);
        }

        return results;
    }
""")

print(f"Найдено элементов: {len(all_data['records_all'])}")
print("\nВсе элементы:")
booked_count = 0
free_count = 0
for i, lesson in enumerate(all_data['records_all']):
    status = "Занято" if lesson['isBooked'] else "Свободно"
    if lesson['isBooked']:
        booked_count += 1
    else:
        free_count += 1
    print(f"{i+1}. {lesson['time']} - {lesson['teacher']} ({lesson['subject']}) - {lesson['class_room']} [{status}]")

print(f"\nИтого: {booked_count} занятых, {free_count} свободных")

browser.close()
pw.stop()
