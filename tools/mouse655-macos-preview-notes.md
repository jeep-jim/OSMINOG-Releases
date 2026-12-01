# Mouse 6.0.55 для macOS — подготовка предварительного выпуска

## Область выпуска

Предварительный выпуск для Mac с Apple Silicon использует точные DMG и ZIP исходного workflow `.github/workflows/mouse-macos-home55.yml` на ветке `mouse/home-android55`. Он создаёт новый prerelease `quadro-macos-v6.0.55-arm64` с прямыми ссылками на assets. Существующие main, сайт и каналы обновления сохраняются.

USB-Порт выбирает встроенный Порт установленного совместимого Mouse Home55. Если Home отсутствует, используется прежний companion53. Home и legacy companion имеют разные package identity и подписи; publisher не устанавливает приложения и не меняет их данные. Android Home55 публикуется отдельно. Для управления владелец подтверждает соединение и системные разрешения на телефоне. Возможности при заблокированном или выключенном экране зависят от режима Android и не входят в подтверждённые возможности app-mode.

Mac-проверки включают нативное обновление52→55 и сохранение профиля. Сохранённые Android-проверки этого Mac workflow относятся к legacy companion53: обновление52→53 с той же подписью, permissions, реальный ввод, scrcpy и WebRTC. Они сами по себе не доказывают новые функции Home55. Native Home55 подтверждается отдельным Android workflow и его publisher.

## Подготовка точного pin

Файлы `tools/mouse655-macos-preview-pin.json` и `mouse655-macos-preview-pin.template.json` пока содержат `template: true` и пустые поля исходного запуска. В этом состоянии preflight запускает тесты, а job публикации пропускается.

После успешного исходного запуска закрепите точные source SHA, run, attempt, Mac job ID, artifact ID `mouse-arm64-candidate`, его размер/SHA256 и размеры/SHA256 четырёх исходных файлов. Отдельно закрепите Android job и artifact `mouse55-native-android-{attempt}`, Mac job и artifact `mouse55-arm64-verification-{attempt}` с размерами и SHA256. Флаги `nativeAndroidEmulatorVerified`, `nativeScrcpyEmulatorVerified`, `mainProcessWebRTCVerified`, `homeUIVerified` и `controlUIVerified` ставятся `true` только после проверки соответствующих отчётов. `template` должен быть явно `false`.

`fullAcceptance`, `physicalPhoneVerified`, `appModeHardwareScreenOffVerified`, `advanceChannel` и `websiteChanged` сохраняются `false`; `publicationMode` — `owner-prerelease-only`. Краткий список `changes` проверяется вместе с фактическим исходным commit и областью native evidence.

Publisher читает исходные blobs по неизменяемому source SHA. Независимый reader проверяет Home9, control7, native14, подписи APK, Android52→53, Mac52→55, сохранение профиля, реальные события ввода, сырые снимки и системные разрешения. Проверка выключенного дисплея через scrcpy остаётся отдельным тестом этого backend.

## Локальная проверка

```bash
python3 -B tools/mouse655-macos-publisher-tests.py -v
```

После получения закреплённых artifacts их можно проверить локально без публикации:

```bash
python3 -B tools/mouse655-macos-preview.py \
  --pin tools/mouse655-macos-preview-pin.json \
  --check-archive /absolute/path/candidate.zip \
  --android-evidence /absolute/path/android-evidence.zip \
  --mac-evidence /absolute/path/mac-evidence.zip \
  --source-tree /absolute/path/OSMINOG
```

## Публикация и сохранение существующего состояния

Просмотренные publisher и точный pin предназначены только для ветки `mouse/publish55-macos-preview` и workflow `.github/workflows/publish-mouse655-macos-preview.yml`. Тег нового prerelease указывает на точный commit publisher. Source SHA записан в pin, release notes и `mouse-build.json`.

Publisher проверяет успешный run/attempt, exact jobs/runners, ID и границы времени artifacts, затем создаёт новый draft. Существующий release или тег55 вызывает отказ. После загрузки проверяются все assets и сохранение прежнего состояния; затем draft становится prerelease. Каждый опубликованный asset полностью скачивается без авторизации и сверяется с SHA256/размером. Сохраняются полный main commit/tree, все каналы, registry и релизы53/52/51/50/49 с тегами и существующими assets.

Изменение Android feed на main и Mac-публикация выполняются последовательно. Если main изменится во время Mac-публикации, проверка сохранения состояния откажет даже при легитимном изменении Android feed.

Публичные evidence: `Mouse-Home-6.0.55-android-evidence.zip`, `Mouse-Home-6.0.55-mac-evidence.zip`, `verification-evidence.json`. Исходные evidence ZIP сохраняются побайтно. Publisher отклоняет известные каталоги private peer/подписи, файлы ключей и PEM private-key material. `source-SHA256SUMS.txt` сохраняет исходные суммы, а `SHA256SUMS.txt` содержит опубликованные файлы, кроме себя.

После workflow проверяются `receipt.json`, `verification-evidence.json`, снимки интерфейса и native Android evidence. `pass` требует публичного чтения всех assets и сохранения существующих данных. Флаги физического телефона и полной приёмки остаются `false`. DMG имеет ad-hoc подпись без Developer ID/нотариализации.
