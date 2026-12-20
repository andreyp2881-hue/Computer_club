/**
 * Сервер информационной системы компьютерного клуба
 */

const express = require('express');
const sql = require('mssql');
const path = require('path');
require('dotenv').config();

// Конфигурация подключения к SQL Server
const config = {
    server: process.env.SERVER || '(localdb)\\MSSQLLocalDB',
    database: process.env.DATABASE || 'ComputerClub',
    authentication: {
        type: 'default',
        options: {
            userName: process.env.DB_USER || 'sa',
            password: process.env.DB_PASSWORD || ''
        }
    },
    options: {
        encrypt: false,
        trustServerCertificate: true
    },
    connectionTimeout: 30000
};

const app = express();
const PORT = process.env.PORT || 3000;

// Middleware
app.use(express.json());
app.use(express.static('public'));

// === API МАРШРУТЫ ===

// 1. Аутентификация
app.post('/api/login', async (req, res) => {
    try {
        const { login, password } = req.body;

        if (!login || !password) {
            return res.status(400).json({
                success: false,
                error: 'Введите логин и пароль'
            });
        }

        const passwordPlain = password; // Для простоты - пароль без хэширования

        const pool = await sql.connect(config);
        const result = await pool.request()
            .input('login', sql.NVarChar, login)
            .input('password', sql.NVarChar, passwordPlain)
            .query`
                SELECT user_id, login, full_name, role
                FROM Users
                WHERE login = @login AND password_hash = @password
            `;

        sql.close();

        if (result.recordset.length === 0) {
            return res.status(401).json({
                success: false,
                error: 'Неверный логин или пароль'
            });
        }

        const user = result.recordset[0];
        res.json({
            success: true,
            user: {
                id: user.user_id,
                login: user.login,
                name: user.full_name,
                role: user.role
            }
        });

    } catch (err) {
        console.error('Ошибка логина:', err);
        res.status(500).json({
            success: false,
            error: 'Ошибка сервера при авторизации'
        });
    }
});

// 2. Получить все зоны
app.get('/api/zones', async (req, res) => {
    try {
        const pool = await sql.connect(config);
        const result = await pool.request().query`SELECT * FROM Zones ORDER BY zone_id`;
        sql.close();
        res.json({ success: true, data: result.recordset });
    } catch (err) {
        console.error('Ошибка получения зон:', err);
        res.status(500).json({ success: false, error: 'Ошибка сервера' });
    }
});

// 3. Получить все тарифы с фильтрацией
app.get('/api/tariffs', async (req, res) => {
    try {
        const { zoneId, sort, order } = req.query;

        let query = `
            SELECT t.*, z.zone_name
            FROM Tariffs t
            JOIN Zones z ON t.zone_id = z.zone_id
        `;
        const params = {};
        let paramIndex = 1;

        if (zoneId) {
            query += ` WHERE t.zone_id = @zoneId${paramIndex}`;
            params[`@zoneId${paramIndex}`] = zoneId;
            paramIndex++;
        }

        query += ` ORDER BY `;

        if (sort === 'price') {
            query += order === 'desc' ? `t.price DESC` : `t.price ASC`;
        } else if (sort === 'name') {
            query += `t.tariff_name ASC`;
        } else {
            query += `t.tariff_id ASC`;
        }

        const pool = await sql.connect(config);
        const result = await pool.request()
            .input('zoneId', sql.Int, zoneId)
            .query(query);
        sql.close();

        res.json({ success: true, data: result.recordset });
    } catch (err) {
        console.error('Ошибка получения тарифов:', err);
        res.status(500).json({ success: false, error: 'Ошибка сервера' });
    }
});

// 4. Получить компьютеры с фильтрацией
app.get('/api/computers', async (req, res) => {
    try {
        const { zoneId, search } = req.query;

        let query = `
            SELECT c.*, z.zone_name
            FROM Computers c
            JOIN Zones z ON c.zone_id = z.zone_id
            WHERE c.status = 'Свободен'
        `;

        const params = [];
        if (zoneId) {
            query += ` AND c.zone_id = @zoneId`;
            params.push(zoneId);
        }
        if (search) {
            query += ` AND c.computer_number LIKE @search`;
            params.push(`%${search}%`);
        }

        query += ` ORDER BY c.computer_number`;

        const pool = await sql.connect(config);
        const result = await pool.request()
            .input('zoneId', sql.Int, zoneId)
            .input('search', sql.NVarChar, `%${search}%`)
            .query(query);
        sql.close();

        res.json({ success: true, data: result.recordset });
    } catch (err) {
        console.error('Ошибка получения ПК:', err);
        res.status(500).json({ success: false, error: 'Ошибка сервера' });
    }
});

// 5. Получить услуги
app.get('/api/services', async (req, res) => {
    try {
        const { category, sort } = req.query;

        let query = `SELECT * FROM Services WHERE 1=1`;
        const params = [];

        if (category) {
            query += ` AND category = @category`;
            params.push(category);
        }

        if (sort === 'price_asc') {
            query += ` ORDER BY price ASC`;
        } else if (sort === 'price_desc') {
            query += ` ORDER BY price DESC`;
        } else {
            query += ` ORDER BY service_name ASC`;
        }

        const pool = await sql.connect(config);
        const result = await pool.request()
            .input('category', sql.NVarChar, category)
            .query(query);
        sql.close();

        res.json({ success: true, data: result.recordset });
    } catch (err) {
        console.error('Ошибка получения услуг:', err);
        res.status(500).json({ success: false, error: 'Ошибка сервера' });
    }
});

// 6. Создать бронирование
app.post('/api/bookings', async (req, res) => {
    try {
        const { clientId, computerId, tariffId, adminId, startTime, services } = req.body;

        // Валидация
        if (!clientId || !computerId || !tariffId || !startTime) {
            return res.status(400).json({
                success: false,
                error: 'Отсутствуют обязательные поля'
            });
        }

        if (services && !Array.isArray(services)) {
            return res.status(400).json({
                success: false,
                error: 'Сервисы должны быть массивом'
            });
        }

        const pool = await sql.connect(config);
        const transaction = new sql.Transaction(pool);

        await transaction.begin();

        try {
            // Рассчитываем время окончания
            const startTimeDate = new Date(startTime);
            const tariffResult = await transaction.request()
                .input('tariffId', sql.Int, tariffId)
                .query`SELECT duration_minutes FROM Tariffs WHERE tariff_id = @tariffId`;

            const durationMinutes = tariffResult.recordset[0]?.duration_minutes || 60;
            const endTime = new Date(startTimeDate.getTime() + durationMinutes * 60000);

            // Рассчитываем общую цену
            const tariffPrice = tariffResult.recordset[0] ? (durationMinutes / 60) * tariffResult.recordset[0].price : 0;

            let totalPrice = tariffPrice;

            // Вставляем бронирование
            const bookingResult = await transaction.request()
                .input('clientId', sql.Int, clientId)
                .input('computerId', sql.Int, computerId)
                .input('tariffId', sql.Int, tariffId)
                .input('adminId', sql.Int, adminId)
                .input('startTime', sql.DateTime, startTimeDate)
                .input('endTime', sql.DateTime, endTime)
                .input('totalPrice', sql.Decimal(10, 2), totalPrice)
                .query`
                    INSERT INTO Bookings (client_id, computer_id, tariff_id, admin_id, start_time, end_time, total_price, status)
                    OUTPUT INSERTED.booking_id, INSERTED.total_price
                    VALUES (@clientId, @computerId, @tariffId, @adminId, @startTime, @endTime, @totalPrice, 'Ожидает')
                `;

            const bookingId = bookingResult.recordset[0].booking_id;

            // Вставляем услуги
            if (services && services.length > 0) {
                for (const service of services) {
                    await transaction.request()
                        .input('bookingId', sql.Int, bookingId)
                        .input('serviceId', sql.Int, service.serviceId)
                        .input('quantity', sql.Int, service.quantity)
                        .input('price', sql.Decimal(10, 2), service.price)
                        .query`
                            INSERT INTO BookingServices (booking_id, service_id, quantity, price)
                            VALUES (@bookingId, @serviceId, @quantity, @price)
                        `;

                    totalPrice += service.price * service.quantity;
                }

                // Обновляем общую цену
                await transaction.request()
                    .input('bookingId', sql.Int, bookingId)
                    .input('totalPrice', sql.Decimal(10, 2), totalPrice)
                    .query`
                        UPDATE Bookings SET total_price = @totalPrice WHERE booking_id = @bookingId
                    `;
            }

            await transaction.commit();

            res.json({
                success: true,
                bookingId: bookingId,
                totalPrice: totalPrice
            });

        } catch (err) {
            await transaction.rollback();
            throw err;
        }

        sql.close();

    } catch (err) {
        console.error('Ошибка создания бронирования:', err);
        res.status(500).json({
            success: false,
            error: 'Ошибка сервера при создании бронирования'
        });
    }
});

// 7. Получить все бронирования (для Manager и Admin)
app.get('/api/bookings', async (req, res) => {
    try {
        const pool = await sql.connect(config);
        const result = await pool.request().query`
            SELECT b.*,
                   c.full_name as client_name,
                   comp.computer_number,
                   t.tariff_name,
                   u.full_name as admin_name
            FROM Bookings b
            JOIN Clients c ON b.client_id = c.client_id
            JOIN Computers comp ON b.computer_id = comp.computer_id
            JOIN Tariffs t ON b.tariff_id = t.tariff_id
            LEFT JOIN Users u ON b.admin_id = u.user_id
            ORDER BY b.start_time DESC
        `;
        sql.close();
        res.json({ success: true, data: result.recordset });
    } catch (err) {
        console.error('Ошибка получения бронирований:', err);
        res.status(500).json({ success: false, error: 'Ошибка сервера' });
    }
});

// 8. Обновить статус бронирования
app.put('/api/bookings/:id/status', async (req, res) => {
    try {
        const { id } = req.params;
        const { status } = req.body;

        if (!['Ожидает', 'Активна', 'Завершена', 'Отменена'].includes(status)) {
            return res.status(400).json({
                success: false,
                error: 'Неверный статус'
            });
        }

        const pool = await sql.connect(config);
        const result = await pool.request()
            .input('id', sql.Int, id)
            .input('status', sql.NVarChar, status)
            .query`
                UPDATE Bookings
                SET status = @status
                WHERE booking_id = @id
                OUTPUT INSERTED.*
            `;
        sql.close();

        if (result.recordset.length === 0) {
            return res.status(404).json({
                success: false,
                error: 'Бронирование не найдено'
            });
        }

        res.json({ success: true, data: result.recordset[0] });

    } catch (err) {
        console.error('Ошибка обновления статуса:', err);
        res.status(500).json({
            success: false,
            error: 'Ошибка сервера'
        });
    }
});

// 9. Добавить новую услугу (Admin)
app.post('/api/services', async (req, res) => {
    try {
        const { serviceName, price, category } = req.body;

        if (!serviceName || !price || !category) {
            return res.status(400).json({
                success: false,
                error: 'Отсутствуют обязательные поля'
            });
        }

        if (price <= 0) {
            return res.status(400).json({
                success: false,
                error: 'Цена должна быть положительной'
            });
        }

        const pool = await sql.connect(config);
        const result = await pool.request()
            .input('serviceName', sql.NVarChar, serviceName)
            .input('price', sql.Decimal(10, 2), price)
            .input('category', sql.NVarChar, category)
            .query`
                INSERT INTO Services (service_name, price, category)
                OUTPUT INSERTED.*
                VALUES (@serviceName, @price, @category)
            `;
        sql.close();

        res.json({ success: true, data: result.recordset[0] });

    } catch (err) {
        console.error('Ошибка добавления услуги:', err);
        res.status(500).json({
            success: false,
            error: 'Ошибка сервера'
        });
    }
});

// 10. Добавить новый тариф (Admin)
app.post('/api/tariffs', async (req, res) => {
    try {
        const { tariffName, durationMinutes, price, zoneId } = req.body;

        if (!tariffName || !durationMinutes || !price || !zoneId) {
            return res.status(400).json({
                success: false,
                error: 'Отсутствуют обязательные поля'
            });
        }

        if (durationMinutes <= 0 || price <= 0) {
            return res.status(400).json({
                success: false,
                error: 'Длительность и цена должны быть положительными'
            });
        }

        const pool = await sql.connect(config);
        const result = await pool.request()
            .input('tariffName', sql.NVarChar, tariffName)
            .input('durationMinutes', sql.Int, durationMinutes)
            .input('price', sql.Decimal(10, 2), price)
            .input('zoneId', sql.Int, zoneId)
            .query`
                INSERT INTO Tariffs (tariff_name, duration_minutes, price, zone_id)
                OUTPUT INSERTED.*
                VALUES (@tariffName, @durationMinutes, @price, @zoneId)
            `;
        sql.close();

        res.json({ success: true, data: result.recordset[0] });

    } catch (err) {
        console.error('Ошибка добавления тарифа:', err);
        res.status(500).json({
            success: false,
            error: 'Ошибка сервера'
        });
    }
});

// Запуск сервера
app.listen(PORT, () => {
    console.log(`Сервер запущен на http://localhost:${PORT}`);
});

module.exports = app;
