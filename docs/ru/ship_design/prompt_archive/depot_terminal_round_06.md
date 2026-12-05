# DT13 — командная башенка у заднего края и увеличенный нижний модуль: точные промпты

2026-12-03. Встроенный image_gen.imagegen. Успешных записанных вызовов: 2.
DT06 остаётся выбранной основой, DT10 — альтернативой. Последняя правка пользователя: одна командная башенка у заднего края напротив круглого фасада, нижний корпус крупнее и длиннее. DT13_R1 — новая проба, ещё не выбранная пользователем; DT13 сохранён как первый проход с неверной перспективой.
Переданы только prompt, referenced_image_paths и transparent_background=false.
Размер, seed, quality и число внутренних проходов инструментом не задавались.

## Реестр изображений

Фактический порядок входов приведён отдельно для каждого вызова.

1. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\concepts\round_05\DT12.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_05/DT12.png) — Цель изменения: сохранить корпус DT06, 6+6 и глухой круг; добавить заднюю командную башенку и увеличить нижний модуль.
   SHA256: `9f4b444acf7d736298f967525d17d5c4dcd60dbf29f9b47692705d909a086c76`.
2. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\depot_upper_node\native_upper_node_context.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/depot_upper_node/native_upper_node_context.png) — Родная верхняя часть depot: гранёный колпак, продольные углубления, небольшой пояс окон. Только язык формы, без переноса полной станции.
   SHA256: `5f3e2fc4643f367209e2d8598eba849ad43fe3fbbd718993cdf79ee1ed20e0f3`.
3. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\outpost_lower_node\native_lower_node.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_lower_node/native_lower_node.png) — Родной нижний узел outpost: увеличенное многогранное тело, шейка, сужение вниз. Увеличивается корпус, не только антенна.
   SHA256: `9a43a214d555e5c11daed5dfe4000d3d62925de4acbbb3e4bf39484deded6743`.
4. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\concepts\round_06\DT13.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_06/DT13.png) — Исходный DT13: цель локальной коррекции положения башенки в перспективах; план и боковой вид задают правильное место.
   SHA256: `74d76e92410d214087dc1805eca075290ca0a5e782e01313f4dce6ee4a6f5b5c`.

## DT13 — Задняя командная башенка, крупный нижний узел

Верхняя надстройка у противоположного от круга конца, цельные скосы depot; нижнее техническое тело увеличено в длину и ширину.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-3a0d7ffd-e4f5-40f1-ac92-7494e7644919.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_06/DT13.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_06/DT13.png).
SHA256: `74d76e92410d214087dc1805eca075290ca0a5e782e01313f4dce6ee4a6f5b5c`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: precise-object-edit.
Create DT13, a focused update of the DT12 Freelancer terminal sheet in reference 1. Preserve the existing broad deep DT06-derived cargo hull, all service panels and front circular dominant. Change only TWO things: add a depot-inspired COMMAND TOWER AT THE FAR REAR EDGE, and enlarge the physical LOWER MODULE.

ORIENTATION IS CRITICAL:
The solid circular face marks FRONT. The new tower is at the OPPOSITE END, exactly by the REAR OUTER EDGE on the centerline.
In the TOP view, put the circle at the BOTTOM edge and the command tower at the TOP edge. A long quiet working deck separates them.
In the SIDE profile with the circle on the LEFT, put the tower at the far RIGHT.
Do not place the tower over the circle, immediately behind the circle or in the middle where DT06's old tower stood. Its rear wall meets the station's rear edge. This precise rear-edge location is the user's explicit correction.

REAR COMMAND TOWER:
One distinctive but compact upward extension of the rear central hull. Borrow the native depot upper-node shape in reference 2: faceted capped top, cut corners, solid sloping shoulders, long inset vertical metal panels, modest projecting belt with a few small cream windows. Interpret this as a functional command room watching the cargo deck. Blend its base into the rear edge through a simple angled shoulder; no giant platform or mausoleum. Height above deck roughly half the diameter of the FRONT round face, so it is clearly raised but not a skyscraper. Reference 2 supplies shape/material motifs, not its literal whole height or extra station geometry. No broad glass dome, ornamental spire or central tower. Leave the middle roof low.

ENLARGE THE LOWER BODY:
The lower pod in DT12 is too short and small. Make its solid shell about 1.65 TIMES as long vertically and 1.25 TIMES as wide as the shell in reference 1. Enlarge the faceted shoulder, main barrel and tapered lower body; do not achieve the increase by lengthening only the thin antenna or neck. Preserve the native outpost structure from reference 3, with a stout attachment collar below the main cargo hull. It must read as a substantial technical module, not a small dangling ornament, smooth sphere, engine or thruster. Keep the antenna short. Cargo channels remain above its attachment; no blocked box paths.

KEEP THESE INVARIANTS:
Exactly SIX intake wells plus SIX dispatch seats. EACH side has THREE long rectangular mouths, a wide closed service strip, THREE more mouths. Match 3+3 per side in the main perspective and top view. All six intake wells empty, six native long containers on dispatch. Preserve each long 3:1 opening, thin lips, depth of the enclosed main body and clear approaches above the wells. Do not lose slots when adding the rear tower.
Front circle stays SOLID, UNNUMBERED and NON-DOCKABLE, ordinary native grey/olive service texture, no red 1, ship doorway or yellow dock graphics. Keep the overall hull outline of reference 1 and its native Freelancer panel language, dark metallic recessed equipment fields and bevelled surrounds. No unrelated DT10 diamond-hull redesign.

SHEET:
Title DT13 / REAR COMMAND NODE.
Large full FRONT 3/4 showing the far-edge command tower and all of the enlarged lower pod. Smaller full REAR 3/4 from slightly BELOW, clear TOP, and true SIDE profile. The rear tower location and physically longer lower shell must match in every view. Reframe the sheet as needed to include the lower tip; do not crop the station or shrink only the pod to fit the frame. Pale neutral background and short view labels. No dimension table or extra design variations.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_05/DT12.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/depot_upper_node/native_upper_node_context.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_lower_node/native_lower_node.png"
]
```

`transparent_background`: `false`.

### Проверка результата

Нижний корпус увеличен, 6+6 и глухой круг сохранены. План и профиль располагают башню у заднего края, но перспективы смещают её к боковому углу; выполнена локальная коррекция DT13_R1.

## DT13_R1 — DT13 — согласованная задняя башенка

Исправление положения башенки в перспективных видах по правильным плану и боковому виду; увеличенный нижний модуль и остальная компоновка сохранены.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-d6a49bfe-c19a-4e48-aab1-d1882c6a67a6.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_06/DT13_R1.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_06/DT13_R1.png).
SHA256: `6d7d4146189fb2b2c5cc0ac875225eeee40d9b5bb317e99d99a59d0866880bff`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: precise-object-edit. Make ONE consistency correction to the supplied DT13 concept sheet: fix the command tower location in the TWO PERSPECTIVE VIEWS. The TOP plan and SIDE profile already show the correct position and must remain the authority.

The front circle and command tower are on the SAME LONGITUDINAL CENTERLINE at opposite ends of the station. The tower belongs at the CENTER OF THE REAR EDGE, at the end of the broad central deck strip between the left and right cargo banks. It does NOT belong at a side corner or alongside the outer edge of the right-hand container row.

In the large FRONT 3/4, MOVE the tower leftward in the picture from its incorrect rear-right corner to the FAR END OF THE CENTRAL GREY/OLIVE ROOF STRIP, between the far ends of the two three-plus-three cargo banks. Its base must visibly grow out of the center spine's rear end. A long unoccupied central deck separates it from the circular front face.
Correct the smaller REAR 3/4 consistently: the tower sits above the middle of the rear edge, directly in line with the lower module and the hull centerline, not on the starboard corner. Match the top/side arrangement, using correct perspective.

Keep the command tower shape, chamfered cap, small windows, size and depot materials unchanged. Keep the newly enlarged lower module exactly as in the supplied DT13: its stout neck, larger faceted shell, taper and short antenna. Keep the main hull, front solid unnumbered circle, all service panels and ALL SIX PLUS SIX cargo slots unchanged. Exactly THREE, broad strip, THREE per side. No new tower, dock, red number, antennas or ship.
Retain four complete views and the pale background. TOP and SIDE remain unchanged. Preserve title DT13. This is the same design with consistent tower placement, not another variant.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_06/DT13.png"
]
```

`transparent_background`: `false`.

### Проверка результата

Передний и задний перспективные виды исправлены: башня стоит у заднего края на продольной оси круглого фасада, как на плане и профиле. Увеличенный нижний корпус и короткая антенна сохранены. На главном виде и плане пересчитаны 6+6 ячеек, по две тройки на сторону. Круг глухой и без номера. Художественного подтверждения пользователя ещё нет; ИИ-ракурсы не являются точными проекциями одной сетки.
