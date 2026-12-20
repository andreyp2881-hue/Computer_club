/**
 * Миграция данных из ненормализованной таблицы RawBookings
 * в нормализованные таблицы компьютерного клуба
 */

const sql = require('mssql');

// Подключение к MS SQL Server
const config = {
    server: '(localdb)\\MSSQLLocalDB', // или 'localhost'
    database: 'ComputerClub',
    options: {
        encrypt: false,
        trustServerCertificate: true
    },
    connectionTimeout: 30000
};

async function migrateData() {
    try {
        console.log('Подключение к базе данных...');
        await sql.connect(config);

        console.log('Начало миграции данных...');

        // Получаем все записи из ненормализованной таблицы
        const result = await sql.query`
            SELECT * FROM RawBookings
        `;

        console.log(`Найдено ${result.recordset.length} записей для миграции`);

        for (const row of result.recordset) {
            console.log(`\nОбработка бронирования ${row.id}: ${row.client_name}`);

            // Начинаем транзакцию для каждого бронирования
            const transaction = new sql.Transaction();
            await transaction.begin();

            try {
                // 1. Вставляем клиента, если не существует
                let clientId = null;
                const clientResult = await transaction.request()
                    .input('fullName', sql.NVarChar, row.client_name)
                    .query`
                        IF EXISTS (SELECT 1 FROM Clients WHERE full_name = @fullName)
                            SELECT client_id FROM Clients WHERE full_name = @fullName
                        ELSE
                            BEGIN
                                INSERT INTO Clients (full_name) VALUES (@fullName);
                                SELECT SCOPE_IDENTITY() as client_id;
                            END
                    `;
                clientId = clientResult.recordset[0].client_id;
                console.log(`  -> Клиент ID: ${clientId}`);

                // 2. Вставляем телефоны
                if (row.client_phones) {
                    const phones = row.client_phones.split(',').map(p => p.trim());
                    for (const phone of phones) {
                        await transaction.request()
                            .input('clientId', sql.Int, clientId)
                            .input('phoneNumber', sql.NVarChar, phone)
                            .query`
                                IF NOT EXISTS (
                                    SELECT 1 FROM ClientPhones
                                    WHERE client_id = @clientId AND phone_number = @phoneNumber
                                )
                                INSERT INTO ClientPhones (client_id, phone_number)
                                VALUES (@clientId, @phoneNumber)
                            `;
                        console.log(`  -> Телефон добавлен: ${phone}`);
                    }
                }

                // 3. Получаем zone_id
                const zoneResult = await transaction.request()
                    .input('zoneName', sql.NVarChar, row.zone_name)
                    .query`
                        SELECT zone_id FROM Zones WHERE zone_name = @zoneName
                    `;
                const zoneId = zoneResult.recordset[0]?.zone_id;
                if (!zoneId) throw new Error(`Zone not found: ${row.zone_name}`);
                console.log(`  -> Зона ID: ${zoneId}`);

                // 4. Получаем computer_id
                const computerResult = await transaction.request()
                    .input('computerNumber', sql.Int, row.computer_number)
                    .input('zoneId', sql.Int, zoneId)
                    .query`
                        SELECT computer_id FROM Computers
                        WHERE computer_number = @computerNumber AND zone_id = @zoneId
                    `;
                const computerId = computerResult.recordset[0]?.computer_id;
                if (!computerId) throw new Error(`Computer not found: ${row.computer_number}`);
                console.log(`  -> ПК ID: ${computerId}`);

                // 5. Получаем tariff_id
                const tariffResult = await transaction.request()
                    .input('tariffName', sql.NVarChar, row.tariff_name)
                    .input('zoneId', sql.Int, zoneId)
                    .query`
                        SELECT tariff_id FROM Tariffs
                        WHERE tariff_name = @tariffName AND zone_id = @zoneId
                    `;
                const tariffId = tariffResult.recordset[0]?.tariff_id;
                if (!tariffId) throw new Error(`Tariff not found: ${row.tariff_name}`);
                console.log(`  -> Тариф ID: ${tariffId}`);

                // 6. Получаем admin_id
                const adminResult = await transaction.request()
                    .input('login', sql.NVarChar, row.admin_name)
                    .query`
                        SELECT user_id FROM Users WHERE login = @login
                    `;
                const adminId = adminResult.recordset[0]?.user_id;
                if (!adminId) throw new Error(`Admin not found: ${row.admin_name}`);
                console.log(`  -> Администратор ID: ${adminId}`);

                // 7. Вставляем бронирование
                const bookingResult = await transaction.request()
                    .input('clientId', sql.Int, clientId)
                    .input('computerId', sql.Int, computerId)
                    .input('tariffId', sql.Int, tariffId)
                    .input('adminId', sql.Int, adminId)
                    .input('startTime', sql.DateTime, row.booking_date)
                    .input('status', sql.NVarChar, row.status)
                    .input('totalPrice', sql.Decimal(10, 2), row.tariff_price)
                    .query`
                        INSERT INTO Bookings (client_id, computer_id, tariff_id, admin_id, start_time, status, total_price)
                        OUTPUT INSERTED.booking_id
                        VALUES (@clientId, @computerId, @tariffId, @adminId, @startTime, @status, @totalPrice)
                    `;
                const bookingId = bookingResult.recordset[0]?.booking_id;
                console.log(`  -> Бронирование ID: ${bookingId}`);

                // 8. Вставляем услуги
                if (row.services) {
                    const services = row.services.split(',').map(s => s.trim());
                    for (const service of services) {
                        const [name, price, qty] = service.split(':');
                        if (name && price && qty) {
                            const serviceResult = await transaction.request()
                                .input('serviceName', sql.NVarChar, name)
                                .query`
                                    SELECT service_id FROM Services WHERE service_name = @serviceName
                                `;
                            const serviceId = serviceResult.recordset[0]?.service_id;
                            if (serviceId) {
                                await transaction.request()
                                    .input('bookingId', sql.Int, bookingId)
                                    .input('serviceId', sql.Int, serviceId)
                                    .input('quantity', sql.Int, parseInt(qty))
                                    .input('price', sql.Decimal(10, 2), parseFloat(price))
                                    .query`
                                        INSERT INTO BookingServices (booking_id, service_id, quantity, price)
                                        VALUES (@bookingId, @serviceId, @quantity, @price)
                                    `;
                                console.log(`  -> Услуга добавлена: ${name} x${qty}`);
                            }
                        }
                    }
                }

                // Подтверждаем транзакцию
                await transaction.commit();
                console.log(`  -> Бронирование ${row.id} успешно мигрировано!`);

            } catch (err) {
                await transaction.rollback();
                console.error(`  -> Ошибка при миграции бронирования ${row.id}:`, err.message);
                throw err;
            }
        }

        console.log('\n========================================');
        console.log('Миграция данных завершена успешно!');
        console.log('========================================');

    } catch (err) {
        console.error('Ошибка миграции:', err);
        process.exit(1);
    } finally {
        sql.close();
    }
}

// Запуск миграции
migrateData();
