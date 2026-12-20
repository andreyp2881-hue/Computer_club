-- ============================================
-- ER-ДИАГРАММА ИНФОРМАЦИОННОЙ СИСТЕМЫ КОМПЬЮТЕРНОГО КЛУБА
-- 
-- Описание связей:
-- Zones (1) <-> (N) Tariffs
-- Zones (1) <-> (N) Computers
-- 
-- Clients (1) <-> (N) ClientPhones
-- Clients (1) <-> (N) Bookings
-- 
-- Computers (1) <-> (N) Bookings
-- Tariffs (1) <-> (N) Bookings
-- Users (1) <-> (N) Bookings
-- 
-- Bookings (1) <-> (N) BookingServices
-- Services (1) <-> (N) BookingServices
-- ============================================

-- Таблица Zones (Зоны клуба)
-- zone_id (PK) - идентификатор зоны
-- zone_name - название зоны (Standard, VIP, Bootcamp)
-- description - описание зоны
-- base_price - базовая цена

-- Таблица Tariffs (Тарифы)
-- tariff_id (PK) - идентификатор тарифа
-- tariff_name - название (1 час, 2 часа и т.д.)
-- duration_minutes - длительность в минутах
-- price - цена
-- zone_id (FK) -> Zones

-- Таблица Computers (Компьютеры)
-- computer_id (PK) - идентификатор ПК
-- computer_number - номер ПК
-- zone_id (FK) -> Zones
-- processor - процессор
-- ram - оперативная память
-- graphics_card - видеокарта
-- status - статус (Свободен, Занят, Обслуживается)

-- Таблица Clients (Клиенты)
-- client_id (PK) - идентификатор клиента
-- full_name - ФИО
-- registration_date - дата регистрации

-- Таблица ClientPhones (Телефоны клиентов)
-- phone_id (PK) - идентификатор телефона
-- client_id (FK) -> Clients
-- phone_number - номер телефона

-- Таблица Users (Пользователи)
-- user_id (PK) - идентификатор
-- login - логин
-- password_hash - хэш пароля
-- full_name - ФИО
-- role - роль (Client, Manager, Admin)

-- Таблица Bookings (Бронирования)
-- booking_id (PK) - идентификатор
-- client_id (FK) -> Clients
-- computer_id (FK) -> Computers
-- tariff_id (FK) -> Tariffs
-- admin_id (FK) -> Users
-- start_time - время начала
-- end_time - время окончания
-- total_price - итоговая цена
-- status - статус (Ожидает, Активна, Завершена, Отменена)

-- Таблица Services (Услуги)
-- service_id (PK) - идентификатор
-- service_name - название (Кола, Чипсы и т.д.)
-- price - цена
-- category - категория (напитки, снеки)

-- Таблица BookingServices (Связь бронирование-услуги)
-- booking_service_id (PK) - идентификатор
-- booking_id (FK) -> Bookings
-- service_id (FK) -> Services
-- quantity - количество
-- price - цена на момент заказа
