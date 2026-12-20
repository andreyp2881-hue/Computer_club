from parser import sync_with_site

print("Запуск синхронизации...")
success = sync_with_site()

if success:
    print("Синхронизация прошла успешно!")
else:
    print("Ошибка синхронизации!")
