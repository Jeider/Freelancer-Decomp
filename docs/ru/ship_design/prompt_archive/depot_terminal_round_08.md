# DT15 — башня вдвое ниже DT14, формы родного depot: точные промпты

2026-12-03. Встроенный image_gen.imagegen. Успешных записанных вызовов: 2.
DT14 отвергнут по высоте и стилю башни. Новое условие пользователя: вдвое ниже DT14, допускается новый дизайн в узнаваемом стиле Freelancer. Родной depot — визуальный авторитет. DT15_R1 — проба с исправленным масштабом, ещё не выбранная пользователем; DT06 остаётся основной компоновкой.
Переданы только prompt, referenced_image_paths и transparent_background=false.
Размер, seed, quality и число внутренних проходов инструментом не задавались.

## Реестр изображений

Фактический порядок входов приведён отдельно для каждого вызова.

1. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\concepts\round_07\DT14.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_07/DT14.png) — Цель изменения: только верхняя башня вдвое ниже; станция, ровная крыша, заднее положение, 6+6 и нижний модуль сохраняются.
   SHA256: `f933a76b4cd5cf1df0c2692eec0a5783d3fb4023538b9ecf07a3ec1466850e40`.
2. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\depot_upper_node\native_upper_node_context.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/depot_upper_node/native_upper_node_context.png) — Основной визуальный авторитет для новой башни: настоящая геометрия, UV и материалы depot из Freelancer. Допустима новая компоновка его форм, не чужая архитектура.
   SHA256: `5f3e2fc4643f367209e2d8598eba849ad43fe3fbbd718993cdf79ee1ed20e0f3`.
3. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\concepts\round_08\DT15.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_08/DT15.png) — Цель локальной коррекции: сохранить оформление depot, уменьшить раздутую башню. Высота сравнивается с DT14, а не с этим первым проходом.
   SHA256: `381cac13865091dfa4e9195fb33607db26dbe51705d4c459e37cfecdcb33c316`.

## DT15 — Средняя по высоте башня из форм Freelancer

Половина высоты DT14; широкий гранёный колпак, крупные утопленные поля и короткие ряды окон родного depot без новой геометрии корпуса станции.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-d62b8ff1-dfa3-4879-ab12-7a618ee35f09.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_08/DT15.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_08/DT15.png).
SHA256: `381cac13865091dfa4e9195fb33607db26dbe51705d4c459e37cfecdcb33c316`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: precise-object-edit.
Create DT15 from the complete terminal in image 1. Change ONLY its upper rear command tower. The user wants it HALF AS HIGH as in DT14 and much more faithful to the actual Freelancer station style shown in image 2.

HEIGHT / ATTACHMENT:
Reduce the solid tower's height above deck to 50% of image 1, keeping its footprint approximately the same. It should be a medium-height substantial service block, not the original tiny bump and not a long skyscraper. Keep a direct upright junction with the unchanged flat roof. Do not lift, thicken or slope the station hull toward it. No spread-out pedestal or buttress.
ONE tower stays at the rear CENTER edge, opposite the front circle on the SAME axis; the main front view must show it at the far end of the central deck strip, not at either side corner.

FREELANCER FORM / MATERIAL AUTHORITY:
Use the ACTUAL NATIVE DEPOT upper structure in image 2 as the design vocabulary. A small original arrangement of those forms is welcome; unfamiliar architecture is not.
Build a stout clipped rectangular body with a broad faceted arched cap and large sloped bevels like the native depot. Preserve the native visual balance of broad grey/olive panel fields, a few deep dark panel recesses, layered geometric plate shapes with cut corners, and two modest projecting ledges holding short rows of small pale ochre square lights.
Use the large painted inset shapes, pale mottled metal panels and darker structural bands visible in image 2. Favor those few authored shapes over rows of generic fine greebles. Keep the feel of a functional structure assembled from Freelancer's native dockable-station parts.
Remove the previous tower's repeated vertical storeys, narrow skyscraper ribs and ornamental cap. Do not add a church, skyscraper, minaret, smooth futuristic glass, long glowing strips, exposed pipe jungle, spikes or generic modern sci-fi building. Image 2 controls the NEW TOWER, not the whole station layout. Do not transplant its antenna, ground roof mound, or surrounding station parts.

PRESERVE THE TERMINAL FROM IMAGE 1:
Identical broad deep hull outline and flat central roof, front solid unnumbered circle, exactly SIX intake slots and SIX dispatch slots (THREE + broad service band + THREE on each side), long rectangular container mouths, closed service surfaces and the existing large LOWER MODULE including its neck, body, taper and short antenna. No further station redesign. Containers still lower into the deep main body. No ship dock or number.

SHEET:
Title "DT15 / DEPOT COMMAND NODE".
One complete design, large FRONT 3/4, full REAR 3/4 from below, TOP and SIDE. Consistent half-height tower, rear centerline location and abrupt flat-deck attachment in every view. Pale background, all of the station and lower tip visible. Retain the source hull's materials and show the new upper block with the native depot's own material vocabulary. No alternate variants or extra objects.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_07/DT14.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/depot_upper_node/native_upper_node_context.png"
]
```

`transparent_background`: `false`.

### Проверка результата

Оформление приблизилось к родной башне depot, но её ширина выросла, а главный вид уменьшил высоту слабее, чем вдвое. Нужна коррекция масштаба верхнего блока; остальная станция сохранена.

## DT15_R1 — DT15 — исправленные высота и ширина башни

Родные формы depot сохранены; верхний блок уменьшен до половины высоты DT14 и компактного основания во всех видах.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-c0f7405f-7529-4d9c-8f2f-bbb3a05e82c6.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_08/DT15_R1.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_08/DT15_R1.png).
SHA256: `2072f07c5dbaa9c0268d209a59ec139b64b29e1053416ac15b8d9c355e76dcd2`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: precise-object-edit. Make ONE local correction to image 1 (DT15): the upper tower is too big, especially in the FRONT 3/4. Keep its newly established native Freelancer depot shape and its exact large panel motifs. Change only the tower's SCALE and make it consistent across views.

Image 2 is DT14, the reference for HEIGHT. The correct solid tower height above the deck must be exactly HALF of the DT14 tower's height relative to the unchanged station in the same view. Do NOT halve the whole station. In the large FRONT 3/4 of image 1 the tower currently extends roughly 160 image pixels above the deck; it should be only about 100 pixels above that same deck if the same composition is kept. In the SIDE it should be about 100 pixels above the deck, rather than the current 125. These are framing aids for the supplied sheets, not labels to print. The new tower should rise about two-thirds of the front circular face's diameter, not exceed its diameter.

The tower also became too wide. Bring its body footprint back close to DT14: in FRONT 3/4 approximately 85-100 pixels wide with the existing station scale, NOT the current 160-pixel broad block. Shorten the side ledges with it. Preserve its native broad faceted arched cap and large inset plate shapes; keep it a coherent compact depot service structure. Do not revive DT14's tall narrow skyscraper styling. Image 1 controls the DESIGN; image 2 only controls the half-height and compact footprint.

Keep the same rear-center position opposite the front circle, abrupt upright connection directly to the flat roof, and no broad sloping pedestal. Match the corrected proportions in FRONT 3/4, REAR 3/4, TOP and SIDE.

Everything else in image 1 remains unchanged: the complete horizontal station hull, both six-slot cargo banks with their 3+3 grouping, the front closed unnumbered circle, the large lower pod, materials, surface panels, camera views, background and title DT15. Do not rescale the main hull or lower module. Do not add any design features. This is just fixing the scale of the existing native-style tower.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_08/DT15.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_07/DT14.png"
]
```

`transparent_background`: `false`.

### Проверка результата

После локальной коррекции верхний блок заметно ниже и уже, ближе к половине высоты DT14. Оформление следует референсу настоящего depot: гранёный округлый колпак, крупные геометрические накладки и углубления, короткие ряды охристых окон. Башня сохраняет заднее центральное положение и прямое примыкание к крыше. На главном виде и плане пересчитаны 6+6, нижний модуль и круг сохранены. Проекции приблизительны; точное отношение 1:2 и неизменность сетки не подтверждены моделью. Пользователь ещё не оценил новый результат.
