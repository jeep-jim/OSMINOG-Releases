# Дом Мауса — проверка владельцем

## Установка

1. Установите Mouse 6.0.53 для Mac с Apple Silicon из DMG этого prerelease.
2. Подключите Android и Mac к одной локальной сети. В Mouse нажмите **«Подключить телефон»**.
3. Откройте QR камерой телефона, скачайте **«Дом Мауса»** и установите APK. APK выдаёт установленный на вашем Mac Mouse; приложение получает постоянную локальную подпись этого Mac. Сохраните обычный профиль Mouse, чтобы следующие версии использовали ту же подпись. Отдельного APK с общей чужой подписью этот выпуск не содержит.
4. Вернитесь на страницу загрузки и нажмите **«Открыть Дом Мауса»**, затем подтвердите совпадение кода на обоих устройствах. Если QR истёк, создайте новый; установленный «Дом Мауса» умеет сканировать его своей камерой.
5. Нажмите **«Настроить управление»** в приложении и включите службу «Дом Мауса» в специальных возможностях Android. Вернувшись, явно разрешите управление на это соединение и подтвердите показ всего экрана. Android может дополнительно запросить разрешение на установку из браузера и ограниченные настройки для загруженного APK.
6. На Mac нажмите **«Включить управление в Mouse»**. Дождитесь статуса **«Управление включено»**.
7. Откройте главный экран телефона кнопкой в приложении или кнопкой **«Главный экран»** в Mouse, затем проверьте нажатие и ввод текста в обычном приложении.

Экран телефона должен оставаться включённым и разблокированным. Проверка на физическом телефоне, оптического сканирования QR и установки APK через браузер остаётся за владельцем. CI использует настоящий Android API35 в эмуляторе и отдельно проверяет интерфейс Mouse в Chromium; это не проверка конкретного телефона.

Этот выпуск — отдельный prerelease `quadro-macos-v6.0.53-arm64`. Существующие main, сайт и каналы обновления остаются без изменений до проверки владельцем.

## Перед публикацией

Код publisher не публикует шаблон. Создайте **новый** `tools/mouse653-home-preview-pin.json` из `mouse653-home-preview-pin.template.json` после успешного исходного запуска `.github/workflows/mouse-macos-home53.yml` на ветке `mouse/home-android53`.

Зафиксируйте точные source SHA, run, attempt, Mac job ID, `mouse-arm64-candidate` artifact ID/размер/SHA256 и размеры/SHA256 четырёх исходных файлов. Отдельно зафиксируйте Android job и artifact `mouse53-native-android-{attempt}`, Mac job и artifact `mouse53-arm64-verification-{attempt}` с точными размерами и SHA256. Проверенные флаги `nativeAndroidEmulatorVerified`, `nativeScrcpyEmulatorVerified`, `mainProcessWebRTCVerified`, `homeUIVerified`, `controlUIVerified` должны быть `true`; `template` — `false`. Заполните короткий список изменений. Все ограничения области проверки остаются `false`, `publicationMode` — `owner-prerelease-only`.

Publisher читает неизменяемые исходные blobs по source SHA и независимо проверяет **Home9, control7 и native14**, подписи APK и native обновление Android52→53, реальный ввод и снимки системных разрешений. Старые scrcpy и WebRTC проверки сохранены как отдельная регрессия backend. Доказательство выключенного дисплея через scrcpy не относится к подключению через «Дом Мауса».

Локальная проверка кода publisher:

```bash
python3 -B tools/mouse653-publisher-tests.py -v
```

Полная проверка скачанных закреплённых artifacts без сети и публикации:

```bash
python3 -B tools/mouse653-home-preview.py \
  --pin tools/mouse653-home-preview-pin.json \
  --check-archive /absolute/path/candidate.zip \
  --android-evidence /absolute/path/android-evidence.zip \
  --mac-evidence /absolute/path/mac-evidence.zip \
  --source-tree /absolute/path/OSMINOG
```

Просмотрите конкретный pin и изменения publisher, затем опубликуйте их только в ветке **`mouse/publish53-home-preview`**. Workflow отказывается работать с другой ветки. Тег нового prerelease указывает на точный commit publisher; исходный source SHA записан в pin, notes и `mouse-build.json`.

Publisher сначала проверяет успешный исходный run/attempt и точные artifacts, затем создаёт новый draft и загружает проверенные файлы. Он не перезаписывает существующий тег или release. После публикации полностью скачивает каждый asset без авторизации и сверяет SHA256/размер. Проверяются неизменность полного main commit/tree, всех каналов и релизов52/51/50/49. Доступа к записи feed/website в коде нет.

Публичные evidence assets: `Mouse-Home-6.0.53-android-evidence.zip`, `Mouse-Home-6.0.53-mac-evidence.zip` и `verification-evidence.json`. Оригинальные evidence ZIP сохраняются побайтно. Publisher отказывает при наличии известных каталогов приватного peer/подписи, файлов ключей или PEM private-key material. `source-SHA256SUMS.txt` сохраняет исходные суммы DMG/ZIP, а `SHA256SUMS.txt` содержит все опубликованные файлы, кроме себя.

После завершения workflow прочитайте `receipt.json`, `verification-evidence.json`, снимки Home в обеих темах и на узком экране, а также native Android снимки. Флаг `pass` publisher требует успешного публичного чтения всех assets и сохранения существующих каналов. `physicalPhoneVerified`, `fullAcceptance`, `appModeHardwareScreenOffVerified` остаются `false`.
