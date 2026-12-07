# Mouse 6.0.63 — стабильное предложение исправления раскладки

Продолжение разрешённой владельцем macOS-публикации. Новое поручение 07.12.2026: убрать мигание плашки при наборе. Source `jeep-jim/OSMINOG:mouse/macos-input-stable63`, publisher `jeep-jim/OSMINOG-Releases:mouse/publish63-macos-input`. Исходная продуктовая база — опубликованный Mac62 source `2035505aa597c624e530231c6e7a1cb4e6346505`. Ветка publisher создана от свежего Releases main `95bc2e3e26e3a8d5312527d69e438e80f8aa5637`.

## До активации

Pin изначально `template: true`, `readiness: NOT_READY`; это не успешная проверка и не готовый выпуск. Его реальные SHA/run/jobs/artifacts/member maps заполняются только после полного успешного source run и независимого скачивания всех четырёх архивов. Ни один failed/partial run не является якорем публикации. Старые релизы не изменяются.

## Изменение и обязательное доказательство

Предложение для того же поля остаётся видимым при продолжении распознанной фразы, включая недописанное слово. Новый текст и token связываются со свежим snapshot; старый token не применяется. Допускается только строго эквивалентная замена одного текстового узла редактором с тем же текстом/кареткой и неизменными остальными узлами/атрибутами. Password/IME/code/selection/owner/navigation/profile/visibility guards сохраняются. Нет автоматической замены. При обычном contenteditable разрешена ровно одна наблюдённая браузерная замена trailing NBSP → SP непосредственно перед прежней кареткой при trusted append; авторизация использует точный новый raw snapshot.

Приёмка должна содержать действительный посимвольный ввод, непрерывную фиксацию видимости после первого предложения, паузу на неполном слове, новый preview/token и явное применение текущего текста. В Chromium и установленном Mac используются отдельные реальные события ввода. Предыдущие тесты вставки готовой фразы не заменяют эти проверки. Новые frozen readers обязаны прочитать raw trace, а не только `passed`.

## Сохранённые этапы

1. Preflight: refusal tests и закрытый READY pin.
2. Prepare: whole-run SUCCESS, точный workflow/source/job/runner, четыре полных ZIP и каждый ordinary member, retained readers и готовность собственных служб.
3. Fresh macOS: новая установка тех же DMG bytes без пересборки/подписи; ASAR/preload/native identities, ввод, notebook/archive/documents, профили/restart/Flash, настоящий опубликованный62 →63 и native Update button.
4. Publish: независимое чтение preparation/fresh proof, повторные guards, только новый prerelease/tag, полная анонимная загрузка каждого asset. Обновление единственного Mac feed через свежий parent без force, проверка всех остальных leaf/mode и предыдущих release/tag snapshots.
5. Website: текущий feed, сохранённые другие платформы, download cards/catalogs, HEAD/полный GET с SHA-256/Range для того же установщика. Требуется полный SUCCESS всех пяти jobs и независимая проверка публичных bytes.

Записи публикации не повторяются автоматически. Ограниченный retry только read-only GitHub GET502/503/504: максимум три попытки с задержками1/2 секунды.

## Точный предшественник

`Mouse-Browser-6.0.62-mac-arm64.dmg`: **134415815 B**, SHA-256 `7ccbc5a39790ca15dd7bab9cece9b1926b36912e4a1233242ec280a2b1f12fc7`, source `2035505aa597c624e530231c6e7a1cb4e6346505`. Tag `quadro-macos-v6.0.62-arm64` закреплён за `dafae798d9ad8b4021e37cc05deda6b909a0dcad`. Mac feed blob `8c1c0248f0396c97d4ad9077bc46e2eeabfd79c2` прочитан из main95bc2e3.

Upgrade receipt `mouse-mac62-upgrade-acceptance/v1`, `actual62Upgrade: true`, from6.0.62/to6.0.63. Кнопка обновления в source/fresh проверках получает те же candidate bytes через изолированную доставку; будущий публичный63 канал этим не считается проверенным.

## Границы

Сохраняются Android62 (feed `f4cea15a0d6e319dbf5c4d39c9b9bee4a0f7d98c`), Windows56 (`073bdd823fab4dc37dcac312c6b11f9859506703`), Linux42 (`a2785eb072ab4e564d063e5618c2f5fb8c516da6`), TV1.0.1 (`c3c8e6fd5a6e8ecd82cb2c8f09c83b0d35b977ea`). При конкурентном изменении перечитать main и проверить новые факты, не откатывать чужое состояние. Их сборка, подпись и публикация вне этой задачи, как и сервер/DNS/другие проекты.

Ad-hoc macOS arm64 preview без Developer ID/notarization. Native runner не является физической приёмкой на Mac владельца. Обязательные прежние gates сохранены; предыдущий отдельный HEIC visual evidence gap не превращается в подтверждённый PASS только из-за нового выпуска. Итог фиксирует реальные commits/runs/bytes и актуальные пределы проверки.

## Зафиксированный source candidate

Полный [source run 47729990625/1](https://github.com/jeep-jim/OSMINOG/actions/runs/47729990625) завершён SUCCESS на `3ef8811ba06ec02fcce5d761addba7ac2169e76f`. Все три job и точные runner labels повторно прочитаны через API; workflow SHA-256 `395aa204dfffde8b26f62cd4dcaee9cc17d2af4529f78e8ad88bcf5244f49047` совпал с неизменяемым source. Четыре ZIP скачаны полностью, проверены SHA/size/CRC и все 355 ordinary members; все frozen source readers повторно прошли на этих bytes.

DMG: **134447052 B**, SHA-256 `bdb6874186b7dbcc91dc204e40b9dc21c76085610ffbe3a8d8d7add3c8792e3d`. ZIP: **134486468 B**, SHA-256 `3e12f2fbee29ebd507ca15a7ecdfd0c38d6ab6ca33257fa95b8117a4bd0c0632`.

Source UI: 639 Node + 75 Python = 714 контрактов; реальный Chromium dark/light — по 31 DOM-кадру без hidden transitions, наблюдённый NBSP→SP, fresh Apply и Undo. Installed Mac: 20 CGEvent-символов, 80 trusted DOM events, 65 RAF / 69 samples, без скрытий; две паузы на partial word 328/327 ms, десять checkpoints с gap10px, два native Apply. Непрерывность относится к DOM/overlay ledger, native geometry — к checkpoints; это не WindowServer-видео и не физическая проверка Mac владельца. Выбранные source document PNG реально показывают HEIC/TIFF; fresh publisher image evidence ещё проверяется отдельно.

READY pin разрешает следующие обязательные publisher gates. Он не объявляет fresh install, публичный63 download или завершение пяти publisher jobs заранее. Первые failed source runs 47728478636/1 и47728887979/1 не используются для принятия нового пакета; их причины и исправления записаны в source task document.
