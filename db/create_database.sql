-- ============================================
-- ИНФОРМАЦИОННАЯ СИСТЕМА КОМПЬЮТЕРНОГО КЛУБА
-- Скрипт создания базы данных
-- ============================================

-- Удаление существующей БД (если есть)
IF DB_ID('ComputerClub') IS NOT NULL
BEGIN
    ALTER DATABASE ComputerClub SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE ComputerClub;
END
GO

-- Создание новой БД
CREATE DATABASE ComputerClub;
GO

USE ComputerClub;
GO

-- ============================================
-- 1. НЕНОРМАЛИЗОВАННАЯ ТАБЛИЦА (для миграции)
-- ============================================
CREATE TABLE RawBookings (
    id INT IDENTITY(1,1) PRIMARY KEY,
    booking_date DATETIME,
    client_name NVARCHAR(100),
    client_phones NVARCHAR(200),  -- через запятую
    zone_name NVARCHAR(50),
    computer_number INT,
    tariff_name NVARCHAR(50),
    tariff_price DECIMAL(10,2),
    services NVARCHAR(500),       -- через запятую: "Название:Цена:Кол-во"
    admin_name NVARCHAR(100),
    status NVARCHAR(50)
);
GO

-- Тестовые данные для ненормализованной таблицы
INSERT INTO RawBookings (booking_date, client_name, client_phones, zone_name, computer_number, tariff_name, tariff_price, services, admin_name, status)
VALUES
('2026-12-19 14:30:00', 'Иванов Иван Иванович', '+79001234567, +79007654321', 'Standard', 15, '1 час', 150.00, 'Кола:50:2, Чипсы:80:1', 'Петров Петр', 'Активна'),
('2026-12-19 16:00:00', 'Петрова Maria', '+79105556677', 'VIP', 8, '2 часа', 500.00, 'Энергетик:120:2, Орехи:100:1', 'Сидоров Иван', 'Активна'),
('2026-12-20 10:00:00', 'Смирнов Алексей', '+79203334455, +79209998877', 'Bootcamp', 3, '3 часа', 600.00, 'Кофе:70:3, Бургер:200:2', 'Кузнецова Анна', 'Ожидает');
GO

-- ============================================
-- 2. НОРМАЛИЗОВАННЫЕ ТАБЛИЦЫ (3НФ)
-- ============================================

-- Таблица зон клуба
CREATE TABLE Zones (
    zone_id INT IDENTITY(1,1) PRIMARY KEY,
    zone_name NVARCHAR(50) NOT NULL UNIQUE,
    description NVARCHAR(200),
    base_price DECIMAL(10,2)
);
GO

-- Таблица тарифов
CREATE TABLE Tariffs (
    tariff_id INT IDENTITY(1,1) PRIMARY KEY,
    tariff_name NVARCHAR(50) NOT NULL UNIQUE,
    duration_minutes INT NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    zone_id INT,
    FOREIGN KEY (zone_id) REFERENCES Zones(zone_id)
);
GO

-- Таблица компьютеров
CREATE TABLE Computers (
    computer_id INT IDENTITY(1,1) PRIMARY KEY,
    computer_number INT NOT NULL,
    zone_id INT NOT NULL,
    processor NVARCHAR(100),
    ram INT,
    graphics_card NVARCHAR(100),
    status NVARCHAR(20) DEFAULT 'Свободен' CHECK (status IN ('Свободен', 'Занят', 'Обслуживается')),
    FOREIGN KEY (zone_id) REFERENCES Zones(zone_id)
);
GO

-- Таблица услуг (напитки/снеки)
CREATE TABLE Services (
    service_id INT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(100) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    category NVARCHAR(50)  -- напитки, снеки
);
GO

-- Таблица клиентов
CREATE TABLE Clients (
    client_id INT IDENTITY(1,1) PRIMARY KEY,
    full_name NVARCHAR(150) NOT NULL,
    registration_date DATETIME DEFAULT GETDATE()
);
GO

-- Таблица телефонов клиентов (многие-ко-многим)
CREATE TABLE ClientPhones (
    phone_id INT IDENTITY(1,1) PRIMARY KEY,
    client_id INT NOT NULL,
    phone_number NVARCHAR(20) NOT NULL,
    FOREIGN KEY (client_id) REFERENCES Clients(client_id) ON DELETE CASCADE
);
GO

-- Таблица пользователей (администраторы/менеджеры)
CREATE TABLE Users (
    user_id INT IDENTITY(1,1) PRIMARY KEY,
    login NVARCHAR(50) NOT NULL UNIQUE,
    password_hash NVARCHAR(100) NOT NULL,
    full_name NVARCHAR(100) NOT NULL,
    role NVARCHAR(20) NOT NULL CHECK (role IN ('Client', 'Manager', 'Admin')),
    created_at DATETIME DEFAULT GETDATE()
);
GO

-- Таблица бронирований/сессий
CREATE TABLE Bookings (
    booking_id INT IDENTITY(1,1) PRIMARY KEY,
    client_id INT NOT NULL,
    computer_id INT NOT NULL,
    tariff_id INT NOT NULL,
    admin_id INT,
    start_time DATETIME NOT NULL,
    end_time DATETIME,
    total_price DECIMAL(10,2),
    status NVARCHAR(20) DEFAULT 'Ожидает' CHECK (status IN ('Ожидает', 'Активна', 'Завершена', 'Отменена')),
    created_at DATETIME DEFAULT GETDATE(),
    FOREIGN KEY (client_id) REFERENCES Clients(client_id),
    FOREIGN KEY (computer_id) REFERENCES Computers(computer_id),
    FOREIGN KEY (tariff_id) REFERENCES Tariffs(tariff_id),
    FOREIGN KEY (admin_id) REFERENCES Users(user_id)
);
GO

-- Таблица связей "бронирование-услуги" (многие-ко-многим)
CREATE TABLE BookingServices (
    booking_service_id INT IDENTITY(1,1) PRIMARY KEY,
    booking_id INT NOT NULL,
    service_id INT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    price DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (booking_id) REFERENCES Bookings(booking_id) ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES Services(service_id)
);
GO

-- ============================================
-- 3. ТЕСТОВЫЕ ДАННЫЕ ДЛЯ ТАБЛИЦ
-- ============================================

-- Зоны
INSERT INTO Zones (zone_name, description, base_price)
VALUES
('Standard', 'Обычные места для игр', 150.00),
('VIP', 'Премиум зона с удобными креслами', 250.00),
('Bootcamp', 'Эспер-зона для киберспортсменов', 200.00);
GO

-- Тарифы
INSERT INTO Tariffs (tariff_name, duration_minutes, price, zone_id)
VALUES
('1 час', 60, 150.00, 1),
('2 часа', 120, 280.00, 1),
('3 часа', 180, 390.00, 1),
('1 час', 60, 250.00, 2),
('2 часа', 120, 450.00, 2),
('3 часа', 180, 600.00, 2),
('1 час', 60, 200.00, 3),
('2 часа', 120, 350.00, 3),
('3 часа', 180, 480.00, 3);
GO

-- Компьютеры
INSERT INTO Computers (computer_number, zone_id, processor, ram, graphics_card, status)
VALUES
(1, 1, 'Intel Core i5', 16, 'NVIDIA GTX 1660', 'Свободен'),
(2, 1, 'Intel Core i5', 16, 'NVIDIA GTX 1660', 'Свободен'),
(3, 1, 'Intel Core i7', 32, 'NVIDIA RTX 3060', 'Свободен'),
(10, 2, 'Intel Core i9', 64, 'NVIDIA RTX 4070', 'Свободен'),
(11, 2, 'Intel Core i9', 64, 'NVIDIA RTX 4080', 'Свободен'),
(20, 3, 'AMD Ryzen 9', 64, 'NVIDIA RTX 4090', 'Свободен'),
(21, 3, 'AMD Ryzen 9', 64, 'NVIDIA RTX 4090', 'Свободен');
GO

-- Услуги
INSERT INTO Services (service_name, price, category)
VALUES
('Кока-Кола', 50.00, 'напитки'),
('Спрайт', 50.00, 'напитки'),
('Фанта', 50.00, 'напитки'),
('Энергетик Red Bull', 120.00, 'напитки'),
('Кофе', 70.00, 'напитки'),
('Чипсы', 80.00, 'снеки'),
('Орехи', 100.00, 'снеки'),
('Бургер', 200.00, 'снеки'),
('Пицца', 350.00, 'снеки');
GO

-- Клиенты (предварительно)
INSERT INTO Clients (full_name)
VALUES
('Иванов Иван Иванович'),
('Петрова Maria'),
('Смирнов Алексей');
GO

-- Телефоны клиентов
INSERT INTO ClientPhones (client_id, phone_number)
VALUES
(1, '+79001234567'),
(1, '+79007654321'),
(2, '+79105556677'),
(3, '+79203334455'),
(3, '+79209998877');
GO

-- Пользователи (с хэшем пароля '1234')
INSERT INTO Users (login, password_hash, full_name, role)
VALUES
('admin', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92', 'Администратор Системы', 'Admin'),
('manager', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92', 'Менеджер Клуба', 'Manager'),
('client', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92', 'Обычный Клиент', 'Client');
GO

-- ============================================
-- 4. ПРОЦЕДУРА ДЛЯ МИГРАЦИИ ДАННЫХ
-- ============================================
CREATE PROCEDURE MigrateData
AS
BEGIN
    -- Эта процедура будет вызываться из migrate.js
    -- Она будет парсить RawBookings и переносить данные в нормализованные таблицы
    PRINT 'Миграция данных - процедура готова к вызову из Node.js';
END;
GO

PRINT 'База данных ComputerClub успешно создана!';
PRINT 'Тестовые данные добавлены.';
