# Telegram WebApp «Август»

Сборка 1.29.2 включает локальные зацикленные анимированные WebP и неподвижные схемы теории из Android assets. Исходные фильмы и прежние обложки хранятся отдельно.

```sh
python3 '/Users/solodaleks/массаж/исходники/telegram/miniapp/package.py' /private/tmp/august-1292-release/telegram-course.zip --extract /private/tmp/august-1292-release/web --android-index /Users/solodaleks/массаж/Приложение/app/src/main/remote-media.json
```

`--assets` позволяет указать другое дерево Android assets. `--sdk` задаёт путь
к официальному SDK; по умолчанию используется соседний `telegram-web-app.js`.
Сохранён полный официальный SDK из `https://telegram.org/js/telegram-web-app.js`,
загруженный 09.12.2026. SDK читает параметры запуска до скрипта интерфейса.

Архив соответствует извлечённому `web` побайтно. В `web-build.json` записаны
версия, размеры и SHA-256 файлов, без абсолютных локальных путей. На локальные
JS/CSS в HTML добавляется `?v=1.29.2`, версия доступна в `meta[name=august-version]`.
Упаковка проверяет ограничение 100 MiB на файл и 1 GiB на сайт. Лишние файлы
в существующем `--extract` приводят к ошибке; упаковщик их не удаляет.

`telegram-ui.js` подключает кнопку возврата Telegram. Прямые ссылки прежних версий на `video.html` и `yt-player.html` открывают соответствующее упражнение или схему.
