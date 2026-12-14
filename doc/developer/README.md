# Разработчик

Вход — содержимое plan.json. Результат — исходный код Python, который менеджер сохранит как test_generated.py.

Для TC01 нужна функция test_tc01(page: Page). Менеджер проверяет компиляцию, импорт из playwright.sync_api и соответствие имён тестов плану. Если информации для реализации не хватает, укажи причину через pytest.fail. Такие случаи требуют доработки.

[Настройки](../../config/developer/settings.json) · [Промпт](../../prompt/developer/system.md) · [Инструкции](../../skill/developer/playwright.md)
