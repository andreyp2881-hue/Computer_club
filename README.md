# Информационная система компьютерного клуба

Учебный проект по разработке ИС для компьютерного клуба.

## Технологии

- **СУБД:** MS SQL Server (Windows-аутентификация)
- **Backend:** Node.js + Express + mssql (msnodesqlv8)
- **Frontend:** HTML5 + CSS3 + Vanilla JS
- **Тестирование:** node:test + node:assert

## Структура проекта

```
Computer_club/
├── db/              # SQL-скрипты (создание БД, миграции)
├── src/             # Исходный код сервера
├── migrations/      # Скрипты миграции данных
├── public/          # Статические файлы (frontend)
├── tests/           # Тесты
└── package.json
```

## Запуск

1. Установить зависимости: `npm install`
2. Создать БД в MS SQL Server: `db/create_database.sql`
3. Запустить сервер: `npm start`

---

*Документация будет дополнена по мере развития проекта.*
