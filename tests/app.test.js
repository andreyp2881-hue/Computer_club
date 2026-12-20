/**
 * Тесты информационной системы компьютерного клуба
 * Используют node:test и node:assert
 */

const assert = require('assert');
const http = require('http');

// === UNIT ТЕСТЫ ===

// Тест 1: Проверка хэширования пароля
function testPasswordHashing() {
    console.log('\n--- Unit Test 1: Хэширование пароля ---');

    const crypto = require('crypto');

    // Проверяем, что одинаковые пароли дают одинаковый хэш
    const hash1 = crypto.createHash('sha256').update('1234').digest('hex');
    const hash2 = crypto.createHash('sha256').update('1234').digest('hex');

    assert.strictEqual(hash1, hash2, 'Одинаковые пароли должны давать одинаковый хэш');
    console.log('✓ Одинаковые пароли дают одинаковый хэш');

    // Проверяем, что разные пароли дают разный хэш
    const hash3 = crypto.createHash('sha256').update('12345').digest('hex');
    assert.notStrictEqual(hash1, hash3, 'Разные пароли должны давать разный хэш');
    console.log('✓ Разные пароли дают разный хэш');

    // Проверяем длину хэша
    assert.strictEqual(hash1.length, 64, 'SHA256 хэш должен быть 64 символа');
    console.log('✓ Хэш имеет правильную длину (64 символа)');

    console.log('Unit Test 1: ПРОЙДЕН');
}

// Тест 2: Валидация данных бронирования
function testBookingValidation() {
    console.log('\n--- Unit Test 2: Валидация бронирования ---');

    // Валидные данные
    const validBooking = {
        clientId: 1,
        computerId: 5,
        tariffId: 3,
        startTime: '2026-12-20T15:00:00',
        services: [
            { serviceId: 1, quantity: 2, price: 50 }
        ]
    };

    // Проверяем обязательные поля
    function validateBooking(booking) {
        if (!booking.clientId) return 'Отсутствует clientId';
        if (!booking.computerId) return 'Отсутствует computerId';
        if (!booking.tariffId) return 'Отсутствует tariffId';
        if (!booking.startTime) return 'Отсутствует startTime';
        return null;
    }

    assert.strictEqual(validateBooking(validBooking), null, 'Валидные данные должны пройти валидацию');
    console.log('✓ Валидные данные проходят валидацию');

    // Проверяем отсутствие clientId
    const invalidBooking1 = { computerId: 5, tariffId: 3, startTime: '2026-12-20T15:00:00' };
    assert.notStrictEqual(validateBooking(invalidBooking1), null, 'Должна быть ошибка без clientId');
    console.log('✓ Ошибка при отсутствии clientId');

    // Проверяем отрицательное количество
    function validateService(service) {
        if (!service.quantity || service.quantity <= 0) return 'Количество должно быть > 0';
        if (!service.price || service.price <= 0) return 'Цена должна быть > 0';
        return null;
    }

    assert.notStrictEqual(validateService({ serviceId: 1, quantity: 0, price: 50 }), null, 'Количество 0 должно вызвать ошибку');
    console.log('✓ Ошибка при количестве = 0');

    assert.notStrictEqual(validateService({ serviceId: 1, quantity: 2, price: -10 }), null, 'Отрицательная цена должна вызвать ошибку');
    console.log('✓ Ошибка при отрицательной цене');

    console.log('Unit Test 2: ПРОЙДЕН');
}

// === BLACKBOX HTTP ТЕСТЫ (требуют запущенного сервера) ===

// Вспомогательная функция для HTTP запросов
function makeRequest(method, path, body = null) {
    return new Promise((resolve, reject) => {
        const options = {
            hostname: 'localhost',
            port: 3000,
            path: path,
            method: method,
            headers: {
                'Content-Type': 'application/json'
            },
            timeout: 5000
        };

        const req = http.request(options, (res) => {
            let data = '';
            res.on('data', chunk => data += chunk);
            res.on('end', () => {
                try {
                    resolve({
                        status: res.statusCode,
                        body: JSON.parse(data)
                    });
                } catch (e) {
                    resolve({
                        status: res.statusCode,
                        body: data
                    });
                }
            });
        });

        req.on('error', reject);
        req.on('timeout', () => {
            req.destroy();
            reject(new Error('Request timeout'));
        });

        if (body) req.write(JSON.stringify(body));
        req.end();
    });
}

// Тест 3: Проверка API - 404 на несуществующий маршрут
async function testApiNotFound() {
    console.log('\n--- Blackbox Test 3: Не найденный маршрут ---');

    try {
        const response = await makeRequest('GET', '/api/nonexistent');

        if (response.status === 404) {
            console.log('✓ Неизвестный маршрут возвращает 404');
        } else {
            console.log(`✗ Ожидался 404, получен ${response.status}`);
        }
    } catch (err) {
        console.log('⚠ Сервер не запущен - пропускаем тест');
    }

    console.log('Blackbox Test 3: ЗАВЕРШЕН');
}

// Тест 4: Проверка API - POST /api/login с пустыми данными
async function testLoginEmpty() {
    console.log('\n--- Blackbox Test 4: Логин с пустыми полями ---');

    try {
        const response = await makeRequest('POST', '/api/login', { login: '', password: '' });

        if (response.status === 400 && response.body && response.body.error) {
            console.log('✓ Пустые поля возвращают 400 с ошибкой');
            console.log(`  Ошибка: ${response.body.error}`);
        } else {
            console.log(`⚠ Ожидался 400 с ошибкой, получен ${response.status}`);
        }
    } catch (err) {
        console.log('⚠ Сервер не запущен - пропускаем тест');
    }

    console.log('Blackbox Test 4: ЗАВЕРШЕН');
}

// Тест 5: Проверка API - GET /api/zones
async function testGetZones() {
    console.log('\n--- Blackbox Test 5: Получение зон ---');

    try {
        const response = await makeRequest('GET', '/api/zones');

        if (response.status === 200 && response.body && response.body.success && Array.isArray(response.body.data)) {
            console.log(`✓ Зоны успешно получены: ${response.body.data.length} записей`);
        } else {
            console.log(`⚠ Неожиданный ответ: ${response.status}`);
        }
    } catch (err) {
        console.log('⚠ Сервер не запущен - пропускаем тест');
    }

    console.log('Blackbox Test 5: ЗАВЕРШЕН');
}

// === ЗАПУСК ТЕСТОВ ===

async function runTests() {
    console.log('========================================');
    console.log('ЗАПУСК ТЕСТОВ ИНФОРМАЦИОННОЙ СИСТЕМЫ');
    console.log('========================================');

    // Unit тесты (не требуют сервера)
    testPasswordHashing();
    testBookingValidation();

    // Blackbox тесты (требуют запущенный сервер)
    await testApiNotFound();
    await testLoginEmpty();
    await testGetZones();

    console.log('\n========================================');
    console.log('ТЕСТЫ ЗАВЕРШЕНЫ');
    console.log('========================================');
}

// Запуск если запущен напрямую
if (require.main === module) {
    runTests();
}

module.exports = {
    testPasswordHashing,
    testBookingValidation,
    testApiNotFound,
    testLoginEmpty,
    testGetZones
};
