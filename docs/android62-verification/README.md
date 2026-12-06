# Mouse Android 6.0.62 — независимая проверка и передача результатов

Эта ветка хранит verification deliverable. Окончательную приёмку, подпись и публикацию
ведёт восстановленный чат. Ветка не активирует release workflows; оба pin-файла
остаются `template=true`, `enabled=false`, `readiness=false`. Это не готовый APK.

## Точные версии

- Исходники проверяемого общего кандидата: `b288891ee86ed1f017bdf076fb927ce49fc9a0ef`.
- [Source8 run47610612370/1](https://github.com/jeep-jim/OSMINOG/actions/runs/47610612370).
- База этих release-readers: `1490d41cc74caf0f37b186e238588f7709a221da`.
- В снимке от06.12.2026 05:05:10 UTC build145959214885 SUCCESS, native145960604157
  ещё in_progress. Полная source-приёмка не выполнена.
- Фактический unsigned APK:6.0.62/code662,272897886 B,
  SHA256 `213e08498cb4f50514044387092d630323bb3af5b73b3c86fd84f274511e38a7`.

См. [фактический снимок Source8](source8-handoff.json). Архивы unsigned и Flash
полностью скачаны: сверены API size/digest, CRC и SHA/размер всех members.
Никакие результаты Source6/7 не подставлены вместо ещё не завершённого Source8.

## Незакрытый отказ, который нужно сохранить

[Source7 run47609359412/1](https://github.com/jeep-jim/OSMINOG/actions/runs/47609359412)
завершился CANCELLED. До отмены реально отказал
`HomeShortsViewportNativeTest.dynamicFullHeightVideoAndNativeSnapControls`:

> Video rows must continue beside the capsules, without a stretched last row or blank band

Место: HomeShortsViewportNativeTest.kt:171;1 failure,33.142s. Это означает, что
измеренные нижние пиксели не прошли условие теста. Точную причину по сохранённым
данным определить нельзя: отмена прервала сбор `receipt.json` и device evidence,
Shorts PNG/JSON в артефакте отсутствуют. Не заменять неизвестную причину догадкой
и не ослаблять пиксельный критерий ради PASS.

Отдельные Source7 raw logs дают Chrome OK, media playback OK и Glass OK. Они не
являются полным Source7 PASS: нет общего receipt и полной привязки device evidence.
[Полная история Source7](source7-cancelled.json) сохраняет этот отказ и отмену.
[Source6](source6-cancelled.json) был отменён до запуска emulator step; build прошёл.
Инициатор и причина отмены этими API/logs не установлены.

## Готовые изменения release-проверки

В пяти файлах этой ветки подготовлена проверка дополнительных условий Source8:

- Новый media reader и его исходные refusal tests побайтно равны Sourceb288891.
- Обязательны результаты удержания playing page и transient audio focus, а также
  соответствующие поля receipt. Их нельзя заменить общим `passed=true`.
- Обязателен ровно один реальный prompt-presentation test, его полный raw log,
  точные class/method и успешное завершение.
- Старые условия для Shorts, compiled manifest, подписанного APK и обновления61→62
  сохраняются. Оба pin-файла побайтно равны базе и выключены.

Полный локальный discovery: **169/169 PASS** за51.647s. Сохранены все161 прежний
метод; добавлены5 исходных media cases и3 integration cases. Отдельный независимый
read-only peer подтвердил точные копии и отсутствие ослабления прежних gates.

Материалы:

- [Переносимый patch к1490d41](source8-release-readers.patch).
- [Отчёт с размерами и SHA пяти файлов](source8-readers-review.json).
- [Полный журнал169 проверок](source8-readers-tests.log).

Отчёт readiness сохранён в первоначальном виде: его поля commitCreated/pushed
описывают момент локального review до размещения этой verification-ветки.

## Продолжение в чате выпуска

Применить эти reader-изменения к фактическому release HEAD с проверкой совместимости,
заморозить новый точный reader anchor, затем проверять только полный SUCCESS одного
актуального source run с его собственными APK, native/Flash ZIP и member maps.
После этого остаются подпись того же unsigned payload, фактический signed661→662,
проверка sealed artifact, публикация и полные публичные readback APK/feed/site.
Если source продвинулся, прежде сверить его новые contracts с этой версией readers.

[Снимок публичного канала](public-channel-observed.json) показывает6.0.61;
по lookup тега6.0.62 получен404. Этот снимок датирован и не заменяет свежую проверку
перед публикацией. Физический телефон/TECNO/YouTube этой проверкой не принимались.
