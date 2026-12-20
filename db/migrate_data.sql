-- ============================================
-- МИГРАЦИЯ ДАННЫХ ИЗ RawBookings В НОРМАЛИЗОВАННЫЕ ТАБЛИЦЫ
-- Выполнять после создания базы данных
-- ============================================

USE ComputerClub;
GO

-- Процедура для миграции данных
CREATE OR ALTER PROCEDURE sp_MigrateData
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @maxId INT, @currentId INT = 1;
    DECLARE @clientName NVARCHAR(100), @phones NVARCHAR(200);
    DECLARE @zoneName NVARCHAR(50), @computerNumber INT;
    DECLARE @tariffName NVARCHAR(50), @tariffPrice DECIMAL(10,2);
    DECLARE @servicesStr NVARCHAR(500), @adminName NVARCHAR(100), @status NVARCHAR(50);
    DECLARE @bookingDate DATETIME;

    -- Временная таблица для обработки
    CREATE TABLE #RawData (
        id INT IDENTITY(1,1) PRIMARY KEY,
        booking_date DATETIME,
        client_name NVARCHAR(100),
        client_phones NVARCHAR(200),
        zone_name NVARCHAR(50),
        computer_number INT,
        tariff_name NVARCHAR(50),
        tariff_price DECIMAL(10,2),
        services NVARCHAR(500),
        admin_name NVARCHAR(100),
        status NVARCHAR(50)
    );

    INSERT INTO #RawData SELECT * FROM RawBookings;
    SET @maxId = (SELECT COUNT(*) FROM #RawData);

    WHILE @currentId <= @maxId
    BEGIN
        -- Получаем данные из сырой таблицы
        SELECT
            @bookingDate = booking_date,
            @clientName = client_name,
            @phones = client_phones,
            @zoneName = zone_name,
            @computerNumber = computer_number,
            @tariffName = tariff_name,
            @tariffPrice = tariff_price,
            @servicesStr = services,
            @adminName = admin_name,
            @status = status
        FROM #RawData WHERE id = @currentId;

        -- 1. Вставляем клиента (если не существует)
        IF NOT EXISTS (SELECT 1 FROM Clients WHERE full_name = @clientName)
        BEGIN
            INSERT INTO Clients (full_name) VALUES (@clientName);
        END

        DECLARE @clientId INT = (SELECT client_id FROM Clients WHERE full_name = @clientName);

        -- 2. Вставляем телефоны клиента
        IF @phones IS NOT NULL
        BEGIN
            DECLARE @phone NVARCHAR(20);
            DECLARE phone_cursor CURSOR FOR SELECT value FROM STRING_SPLIT(@phones, ',');
            OPEN phone_cursor;
            FETCH NEXT FROM phone_cursor INTO @phone;
            WHILE @@FETCH_STATUS = 0
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM ClientPhones WHERE client_id = @clientId AND phone_number = LTRIM(@phone))
                BEGIN
                    INSERT INTO ClientPhones (client_id, phone_number) VALUES (@clientId, LTRIM(@phone));
                END
                FETCH NEXT FROM phone_cursor INTO @phone;
            END
            CLOSE phone_cursor;
            DEALLOCATE phone_cursor;
        END

        -- 3. Получаем zone_id
        DECLARE @zoneId INT = (SELECT zone_id FROM Zones WHERE zone_name = @zoneName);

        -- 4. Получаем computer_id
        DECLARE @computerId INT = (SELECT computer_id FROM Computers
                                   WHERE computer_number = @computerNumber AND zone_id = @zoneId);

        -- 5. Получаем tariff_id
        DECLARE @tariffId INT = (SELECT tariff_id FROM Tariffs
                                 WHERE tariff_name = @tariffName AND zone_id = @zoneId);

        -- 6. Получаем admin_id
        DECLARE @adminId INT = (SELECT user_id FROM Users WHERE login = @adminName);

        -- 7. Вставляем бронирование
        INSERT INTO Bookings (client_id, computer_id, tariff_id, admin_id, start_time, status, total_price)
        VALUES (@clientId, @computerId, @tariffId, @adminId, @bookingDate, @status, @tariffPrice);

        DECLARE @bookingId INT = SCOPE_IDENTITY();

        -- 8. Вставляем услуги
        IF @servicesStr IS NOT NULL
        BEGIN
            DECLARE @service NVARCHAR(100), @price DECIMAL(10,2), @qty INT;
            DECLARE service_cursor CURSOR FOR
                SELECT
                    TRIM(value) as service_name,
                    TRY_CAST(PARSENAME(REPLACE(value, ':', '.'), 2) AS DECIMAL(10,2)) as price,
                    TRY_CAST(PARSENAME(REPLACE(value, ':', '.'), 1) AS INT) as quantity
                FROM STRING_SPLIT(@servicesStr, ',');

            OPEN service_cursor;
            FETCH NEXT FROM service_cursor INTO @service, @price, @qty;
            WHILE @@FETCH_STATUS = 0 AND @price IS NOT NULL
            BEGIN
                DECLARE @serviceId INT = (SELECT service_id FROM Services WHERE service_name = @service);
                IF @serviceId IS NOT NULL
                BEGIN
                    INSERT INTO BookingServices (booking_id, service_id, quantity, price)
                    VALUES (@bookingId, @serviceId, ISNULL(@qty, 1), @price);
                END
                FETCH NEXT FROM service_cursor INTO @service, @price, @qty;
            END
            CLOSE service_cursor;
            DEALLOCATE service_cursor;
        END

        SET @currentId = @currentId + 1;
    END

    DROP TABLE #RawData;
    PRINT 'Миграция данных завершена!';
END;
GO

-- Запуск миграции
EXEC sp_MigrateData;
