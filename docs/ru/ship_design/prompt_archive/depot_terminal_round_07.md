# DT14 — башня втрое выше, корпус остаётся ровным: точные промпты

2026-12-03. Встроенный image_gen.imagegen. Успешных записанных вызовов: 1.
Пользователь отверг малую высоту башни DT13_R1 и её сопряжение через поднятый корпус. Новое условие: башня примерно втрое выше и резко выступает из исходной ровной крыши. DT14 — проба этого изменения, ещё не выбранная пользователем; DT06 остаётся основной компоновкой.
Переданы только prompt, referenced_image_paths и transparent_background=false.
Размер, seed, quality и число внутренних проходов инструментом не задавались.

## Реестр изображений

Фактический порядок входов приведён отдельно для каждого вызова.

1. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\concepts\round_06\DT13_R1.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_06/DT13_R1.png) — Цель изменения: сохранить станцию, увеличенный нижний модуль и заднее положение башни. Увеличить высоту только верхней башни втрое.
   SHA256: `6d7d4146189fb2b2c5cc0ac875225eeee40d9b5bb317e99d99a59d0866880bff`.
2. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\concepts\round_05\DT12.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_05/DT12.png) — Референс исходной ровной крыши без поднятых плеч у основания башни. Остальной объект и нижний модуль берутся из первого изображения.
   SHA256: `9f4b444acf7d736298f967525d17d5c4dcd60dbf29f9b47692705d909a086c76`.

## DT14 — Высокая командная башня из плоской крыши

Трёхкратный рост верхнего твёрдого объёма при прежнем пятне основания; прямое примыкание к плоской палубе без изменения корпуса.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-0c5bb6e7-e2a3-49b1-8e1a-d323fd6835d4.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_07/DT14.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_07/DT14.png).
SHA256: `f933a76b4cd5cf1df0c2692eec0a5783d3fb4023538b9ecf07a3ec1466850e40`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: precise-object-edit.
Asset: DT14, a focused revision of the Freelancer terminal concept sheet in reference 1.

PRIMARY CHANGE: make the UPPER COMMAND TOWER THREE TIMES AS TALL as in reference 1. Measure its solid height from the original flat deck to its capped roof. Keep its width and compact footprint approximately unchanged. Extend the actual solid architectural body, not an antenna. This must be an unmistakably tall upright command structure with the depot-style faceted cap, long recessed panels, restrained cream windows and grey/olive hull materials.

CRITICAL CONNECTION TO THE STATION:
The original station remains a flat, deep horizontal hull. The tower is a separate pronounced vertical projection coming straight OUT OF THAT FLAT ROOF, with an abrupt junction at deck level. Use reference 2 ONLY to understand the unchanged flat roof. Do not bend, lift, tent, swell or rebuild the station hull toward the tower. Remove the little rising ramp/shoulder around the old tower's foot; continue the original roof plane right to the vertical tower wall. No sprawling pedestal, no sloping buttresses, no raised rear mound. If the tower were removed, the underlying station would be the same flat original hull.

LOCATION:
ONE tower at the CENTER OF THE FAR REAR EDGE of the central roof strip, opposite the front circle on the SAME LONGITUDINAL AXIS. In the front 3/4 it is at the far end of the middle strip between the two cargo banks, not at a side corner. In the top view the front circle is at the bottom and tower footprint at the top center. In side profile the circle is left and tall tower at the far right. Keep this location consistent in all views.

LOCK EVERYTHING ELSE FROM REFERENCE 1:
Keep the main hull outline, thickness, width, length, front solid unnumbered circle, recesses, service strips, materials and ALL SIX PLUS SIX cargo slots. Three slots, broad strip, three slots per side. Six empty reception wells and six native containers on dispatch. Keep the existing ENLARGED LOWER MODULE EXACTLY as in reference 1, including its body, neck, taper and short antenna. Reference 2 must NOT shrink it. No dock entrance, numeral, extra tower, fins, engines or new hull shapes.

SHEET:
One complete design, title "DT14 / TALL COMMAND NODE".
Large complete FRONT 3/4, full REAR 3/4 from below, TOP and SIDE. Reflow the sheet with generous headroom to fit the 3x taller tower and the whole lower tip; do not crop either part, squeeze the tower, or reduce its height to retain the old layout. Preserve readable whole-station views and pale neutral background. The SIDE view must clearly show a long straight original roofline ending in a sharply rising tall tower, approximately three times the old tower's solid height. Make the same height increase in both perspectives. This is a height-only tower revision on a locked hull, not a station redesign.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_06/DT13_R1.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_05/DT12.png"
]
```

`transparent_background`: `false`.

### Проверка результата

Главный и боковой виды показывают значительно более высокую башню с прямым примыканием к крыше, без широких поднятых плеч. На главном виде и плане 6+6 мест, по две тройки на сторону. Башня на заднем конце оси переднего круга; нижний модуль сохранён. Лист перекомпонован для высоты. TOP остаётся иллюстративным наклонным видом, не строгой ортографикой. Требование около 3× задано промптом; точный масштаб и неизменность сетки ИИ-артом не подтверждаются. Пользователь ещё не оценил результат.
