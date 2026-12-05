# DT05 / DT06 — 6+6 и внутренний приём груза: точные промпты

2026-12-02. Встроенный image_gen.imagegen. Успешных записанных вызовов: 4.
ОСНОВНОЙ ОРИЕНТИР — DT06 (этот исправленный лист DT06_R1). После кратковременного выбора DT10 пользователь вернулся к DT06; DT10 остаётся альтернативой. На исходном арте ещё видны прежний док и цифра 1: для продолжения круг должен быть глухим, без цифры и стыковки.
Переданы только prompt, referenced_image_paths и transparent_background=false.
Размер, seed, quality и число внутренних проходов инструментом не задавались.

## Реестр изображений

Фактический порядок входов приведён отдельно для каждого вызова.

1. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\references\user_trimmed_core_milkshape.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_trimmed_core_milkshape.png) — Primary retained core: only the short trimmed model in the bottom-right viewport, rounded middle and tapered cheeks. Both long side dock barrels and both vertical depot stalks are removed.
   SHA256: `2021c4cadeed5762396a38b08e237eab779694ad626bee1e8d3412a74e553cbd`.
2. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\outpost_views.jpg](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_views.jpg) — Trading outpost body architecture: stepped work deck, sloping corner shoulders, strong horizontal band, panel rhythm. Reinterpret these forms for the new cargo terminal. Do not copy its multiple ship docks or hanging lower bulb.
   SHA256: `2aa1c22e463f8cb69e688fb22a9567295aface96b8114ff018f42196b2b680e8`.
3. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\outpost_six_bays\native_upper_tower.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_six_bays/native_upper_tower.png) — Actual upper outpost tower: faceted stepped collar, green curved mid-band and sloped cap. Use a single upper tower on the new central hull, keeping vertical cargo approaches clear.
   SHA256: `fa4d0435c770159ebc428b025fc05970995e427889fd831570a01b39af3778c3`.
4. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\outpost_six_bays\native_dock_1_context.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_six_bays/native_dock_1_context.png) — Actual FIRST native ship docking door and framing. Use its red numeral 1 and yellow/grey native motif. The sole ship dock must be marked 1, replacing the 2 visible in the trimmed-core screenshot. Do not enlarge its physical aperture with the hull.
   SHA256: `7d47d43f30ba949d78b7abdc64d80debe7a4a780150b0a3cce4f60292141b713`.
5. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\container_views.jpg](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg) — Actual 30.068 x 9.959 x 9.959 m cargo. Keep its long 3:1 shell, not a short cube. Receiving cutout fits the box exactly in plan.
   SHA256: `af63f7a776d505faf51af4db0c29677b33e7457554ecbb750e528f226272e2d1`.
6. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\concepts\round_03\DT05.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT05.png) — Исходный результат DT05, цель коррекции DT05_R1; сохранить историю отклонения пропорций.
   SHA256: `5dc6503223300d39d4efc2563e3a507d4e5dbe62dbc3e544eeb4c751a36144f2`.
7. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\concepts\round_03\DT06.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT06.png) — Исходный результат DT06, цель коррекции DT06_R1; история ошибки количества и закрытого прохода.
   SHA256: `fa52300a3e09ca57b618465904b3fbdc5b679d111b33b7b48993c8afc0795659`.

## DT05 — Шесть непрерывных ячеек — вышка на кормовой части

На каждом борту непрерывный ряд из шести ячеек; глубина приёма 14 м. Корпус около 116 м в глубину, верхняя вышка outpost сдвинута назад.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-8169c633-ed48-4ac4-9d16-f185cfc19bf2.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT05.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT05.png).
SHA256: `5dc6503223300d39d4efc2563e3a507d4e5dbe62dbc3e544eeb4c751a36144f2`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: stylized-concept.
Design a NEW Freelancer trading terminal with exactly SIX cargo reception slots on one flank and exactly SIX dispatch slots on the opposite flank (12 total). Base its central rounded/tapered shape on the user's TRIMMED depot core in reference 1, and develop the body architecture from trading outpost references 2 and 3. This is the next 6+6 design, not the earlier 3+3 version.

CORE AND STYLE:
Retain the trimmed core's rounded middle and angular tapering cheeks, but enlarge and extend the enclosed hull around the required cargo spaces. Use trading outpost's substantial horizontal body band, sloping corners, tiered work-deck shoulders, dark inset mechanical fields and native pale grey/olive panel patches. Create one coherent new industrial station rather than just decorating the earlier little platform. Preserve a single recognizable upper outpost tower with its stepped collar, curved olive mid-band and sloping cap; put it on the middle/aft central spine. All container approaches above the flanks stay clear. Do not recreate the depot's removed lateral barrels or its old upper/lower stalks. No hanging lower outpost bulb, wings, engines or skeletal cranes.

ONE SHIP DOCK:
Exactly one ship-sized entrance at the front center between the flanks. Keep its original physical aperture size; expand the surrounding hull independently. Use the actual door appearance in reference 4 with the red numeral "1", and the native grey/yellow panels. There is NO "2" on the ship dock. It has a compact faceted round rim, not a long barrel. No additional circular docks anywhere on the sides or rear. Rear is closed industrial hull.

SIX PLUS SIX, MANDATORY COUNT AND SCALE:
Each flank has ONE fore-aft sequence of exactly six close-fitting elongated rectangular mouths, separated by structural cross strips. They face upward. Container long axes run SIDEWAYS toward the central hull. Each opening is 30.068 m long by 9.959 m wide, the footprint of ONE native box from reference 5. Six openings on the left plus six on the right, clearly countable in the top view. Use thin local lips and narrow borders, not huge empty basins around the boxes.
One flank is reception; show five empty wells and one box completely lowered below its rim. The other is dispatch; show six real boxes in their six seats ready to lift out. All six seats must exist even when some cargo is hidden. Match count and occupancy between views.

DEEP INTERNAL RECEPTION, NEW REQUIREMENT:
The receiving terminal is DEEPER than an open cargo shelf. Its wells descend inside a closed solid hull. A received box lowers completely below deck, then translates sideways through a real opening under the central hull's OPAQUE ROOF and disappears from external view. The deep channel has a continuous floor into the hull; the box never passes through a floor or wall. Closed skin conceals it BEFORE any gameplay deletion. Do not leave received cargo sitting visibly on a flat tray or imply teleporting in open space. Dispatch reverses this same route.
Add a small SECTION INSET showing one empty mouth, a box fully below the rim, then its horizontal inward path beneath the unbroken roof into concealed internal volume. Mark the opening size 30 x 10 m only in that inset. The whole station views keep the hull opaque.

PRESENTATION:
A detailed but readable Freelancer concept sheet on a pale neutral background. Main large complete elevated FRONT 3/4, smaller complete REAR 3/4, accurate TOP plan where all six slots per flank are easy to count, and a small functional section inset. Show the entire station including upper tower. Keep all views consistent. Use actual native material character, large purposeful planes and inset mechanical panels; not generic modern spaceship plating. Restrained lights and wear. No red annotation strokes or software UI. Titles and short labels only.

DT05 / DEEP LINE. Six equally spaced mouths in one uninterrupted row on EACH side. Native outpost-like long stepped shoulders enclose deep reception channels, tied to the rounded central forebody. Put the single outpost tower on the aft half of the spine. Trial dimensions: each flank working run about 80.25 m, overall station fore-aft depth about 116.25 m and overall width about 178 m. Well floor 14 m below the lip; a fully lowered 9.96 m-tall box has its top 4 m below deck. Internal channel roof underside is 3 m below deck. Translate the box inward 32 m to hide it completely under the roof. Keep the raised rim LOW; create the additional depth BELOW deck. The front ship dock remains at original scale and is marked 1. Count SIX left and SIX right.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_trimmed_core_milkshape.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_views.jpg",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_six_bays/native_upper_tower.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_six_bays/native_dock_1_context.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg"
]
```

`transparent_background`: `false`.

### Проверка результата

В исходном результате визуально читаются 6+6 и док №1, но грузовые места укорочены почти до квадратов, план вытянут вопреки расчётному отношению 178:116, а на разрезе появился ступенчатый путь. Требуется коррекция DT05_R1; это не финальный вариант для выбора.

## DT05_R1 — DT05 — исправленные пропорции ячеек и внутренний канал

Тот же DT05; коррекция длинных контейнеров 3:1, соотношения ширины/глубины объекта и непрерывного пола под палубой.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-6a59ec4a-bf6a-4fd7-9094-25e21146ba5c.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT05_R1.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT05_R1.png).
SHA256: `778aa8e8316faa09db1cc40ec2b955a3821c5d4038a91974646b0e0718cdfbce`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: precise-object-edit. Correct the GEOMETRY AND PROPORTIONS of the DT05 concept sheet in reference 1. This is the same DT05 design, not another design. Keep native Freelancer architecture, its aft outpost tower, grey/olive materials, front single dock with RED 1, closed rear, six intake plus six dispatch mouths, and the complete front/rear/top views.

Reference 1 is the edit target. Reference 2 shows the ACTUAL LONG NATIVE CONTAINER. Reference 3 is the native front door appearance. The previous drawing made cargo almost square and its plan too long. Correct both main model views AND top view:
- Every container and opening has a 3:1 long rectangular footprint: 30 m sideways toward center, 10 m fore-aft. Show the real long body, not a short cube. Six such narrow rectangles in one fore-aft row on each flank.
- The complete station is WIDER SIDE TO SIDE than it is deep front to back: about 178 m wide by 116 m deep. In the top view the horizontal width must be 1.53 times the vertical fore-aft depth. Do not retain the old narrow portrait plan. Preserve the ORIGINAL physical ship-dock aperture: widen/reproportion the surrounding hull and flanking cargo banks, not the door.
- Exactly six intake mouths on the left and six dispatch mouths on the right, matching all views. Five intake wells empty and one box lowered out of sight below the lip; all six dispatch seats have native long boxes. Thin local lips, deep closed hull below.
- Tower stays over aft central hull, never over the mouths. Hull remains a compact broad angular/rounded depot/outpost hybrid, not a long vehicle.
- In the bottom SECTION replace the incorrect three stepped pockets with ONE continuous L-shaped cargo route: one open-topped well on the LEFT connected directly to a covered horizontal tunnel on the RIGHT. The well bottom and tunnel floor are the SAME horizontal level, with NO STEP OR SOLID WALL BETWEEN THEM. Container lowered until fully below the deck, then moves sideways under an opaque roof and becomes hidden. You may show the same box at two positions in this cutaway only, connected by down and right arrows. Only one exterior mouth; only one roof over the internal part. Keep this simple and physically intelligible.
- Remove the large dimensions table and long bullet list; use this room to draw the wide station clearly. Keep a small DT05 title and FRONT 3/4, REAR 3/4, TOP, SECTION labels. In the section label 30 m mouth length and 14 m well depth; don't label 10 m vertically because it is the footprint width. No need for more numbers. The aperture has to LOOK 3:1 rather than merely say 30 x 10.
Preserve the polished complete concept sheet with pale background and full station framing. Native material style and the recognizable front round rim and tapered cheeks remain.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT05.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_six_bays/native_dock_1_context.png"
]
```

`transparent_background`: `false`.

### Проверка результата

Просмотрено: на главном виде и плане читаются шесть приёмных и шесть выдающих мест, длинные контейнеры, единственный передний док с красной 1, закрытая корма и верхняя вышка. В разрезе исправлен непрерывный пол из колодца в крытый канал. План стал шире, но точное расчётное отношение 178:116 изображение не воспроизводит. Размер дока, зазоры, масштаб контейнеров и совпадение всех проекций должны закрепляться моделью; арт их не удостоверяет. Художественного выбора пользователя нет.

## DT06 — Две группы по три — глубокий рабочий корпус

Шесть мест каждого борта разделены на группы 3+3 служебным поясом; глубина приёма 18 м. Корпус около 124 м в глубину, центральная вышка стоит на широком ступенчатом основании.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-373a5521-ca92-4937-b48f-399ce6497ae6.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT06.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT06.png).
SHA256: `fa52300a3e09ca57b618465904b3fbdc5b679d111b33b7b48993c8afc0795659`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: stylized-concept.
Design a NEW Freelancer trading terminal with exactly SIX cargo reception slots on one flank and exactly SIX dispatch slots on the opposite flank (12 total). Base its central rounded/tapered shape on the user's TRIMMED depot core in reference 1, and develop the body architecture from trading outpost references 2 and 3. This is the next 6+6 design, not the earlier 3+3 version.

CORE AND STYLE:
Retain the trimmed core's rounded middle and angular tapering cheeks, but enlarge and extend the enclosed hull around the required cargo spaces. Use trading outpost's substantial horizontal body band, sloping corners, tiered work-deck shoulders, dark inset mechanical fields and native pale grey/olive panel patches. Create one coherent new industrial station rather than just decorating the earlier little platform. Preserve a single recognizable upper outpost tower with its stepped collar, curved olive mid-band and sloping cap; put it on the middle/aft central spine. All container approaches above the flanks stay clear. Do not recreate the depot's removed lateral barrels or its old upper/lower stalks. No hanging lower outpost bulb, wings, engines or skeletal cranes.

ONE SHIP DOCK:
Exactly one ship-sized entrance at the front center between the flanks. Keep its original physical aperture size; expand the surrounding hull independently. Use the actual door appearance in reference 4 with the red numeral "1", and the native grey/yellow panels. There is NO "2" on the ship dock. It has a compact faceted round rim, not a long barrel. No additional circular docks anywhere on the sides or rear. Rear is closed industrial hull.

SIX PLUS SIX, MANDATORY COUNT AND SCALE:
Each flank has ONE fore-aft sequence of exactly six close-fitting elongated rectangular mouths, separated by structural cross strips. They face upward. Container long axes run SIDEWAYS toward the central hull. Each opening is 30.068 m long by 9.959 m wide, the footprint of ONE native box from reference 5. Six openings on the left plus six on the right, clearly countable in the top view. Use thin local lips and narrow borders, not huge empty basins around the boxes.
One flank is reception; show five empty wells and one box completely lowered below its rim. The other is dispatch; show six real boxes in their six seats ready to lift out. All six seats must exist even when some cargo is hidden. Match count and occupancy between views.

DEEP INTERNAL RECEPTION, NEW REQUIREMENT:
The receiving terminal is DEEPER than an open cargo shelf. Its wells descend inside a closed solid hull. A received box lowers completely below deck, then translates sideways through a real opening under the central hull's OPAQUE ROOF and disappears from external view. The deep channel has a continuous floor into the hull; the box never passes through a floor or wall. Closed skin conceals it BEFORE any gameplay deletion. Do not leave received cargo sitting visibly on a flat tray or imply teleporting in open space. Dispatch reverses this same route.
Add a small SECTION INSET showing one empty mouth, a box fully below the rim, then its horizontal inward path beneath the unbroken roof into concealed internal volume. Mark the opening size 30 x 10 m only in that inset. The whole station views keep the hull opaque.

PRESENTATION:
A detailed but readable Freelancer concept sheet on a pale neutral background. Main large complete elevated FRONT 3/4, smaller complete REAR 3/4, accurate TOP plan where all six slots per flank are easy to count, and a small functional section inset. Show the entire station including upper tower. Keep all views consistent. Use actual native material character, large purposeful planes and inset mechanical panels; not generic modern spaceship plating. Restrained lights and wear. No red annotation strokes or software UI. Titles and short labels only.

DT06 / DEEP TWIN BANK. EACH flank contains a front group of THREE mouths and an aft group of THREE mouths, in the same fore-aft line, separated by a 10 m closed service band: 3+3 on the left and 3+3 on the right, TWELVE total. Change the body silhouette with a stepped mid-body waist aligned to that band, more angular outpost corner shoulders, and a deeper lower cargo volume. Place the single outpost upper tower on a broad central stepped pedestal aligned with the middle band; it must not bridge above cargo mouths. Exterior shoulders may slope mildly, but the well mouths remain horizontal for vertical receiving motion. Working run 87.75 m per flank, station depth about 123.75 m, width about 178 m. Well floor 18 m below deck; a lowered box is completely inside with its top 8 m below the lip. The same 32 m sideways move places it under the opaque central roof. These are small mouths into a deep station, not tall walls around open cargo. Original-size single front door marked 1.

PROPORTION AND SECTION CLARIFICATION: Draw the actual long container, NOT a short square block. Every mouth is visibly THREE TIMES LONGER sideways than its fore-aft width. Overall TOP plan is 178 m side-to-side by 124 m fore-aft, so visibly WIDER than deep, horizontal-to-vertical ratio 1.44. The physical dock aperture itself does not grow. For the SECTION draw only ONE open well on the left joining ONE covered internal tunnel on the right. Their floors are on exactly the SAME horizontal line, with no step and no wall blocking inward translation. Show lowered and inward cargo positions with arrows, not three separate basins. Keep text minimal: DT06, view labels and 3+3 each side. Do not put a numerical dimensions table on the art; prioritize correct drawn proportions. The cargo geometry in reference 5 is long, with three braced side panels. Show six distinct long mouths per flank.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_trimmed_core_milkshape.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_views.jpg",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_six_bays/native_upper_tower.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_six_bays/native_dock_1_context.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg"
]
```

`transparent_background`: `false`.

### Проверка результата

На плане шесть мест на борт, но на главной перспективе только пять; разделение 3+3 почти не выражено. В разрезе перегородка перекрывает путь внутрь. Сохраняется как неудачная промежуточная версия перед DT06_R1.

## DT06_R1 — DT06 — две группы по три и открытый внутренний проход

Коррекция DT06: одинаковые 3+3 места на обоих бортах во всех видах, служебный пояс между группами, убрана преграда из разреза грузового канала.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-d9bb4978-7bae-4234-9fe8-66172809d040.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT06_R1.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT06_R1.png).
SHA256: `753ae5c012028be726ce9c5f359c3efa57fd32977f238f32eb17747b4ccf9fde`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: precise-object-edit. Fix the functional cargo-bay layout on the supplied DT06 sheet. Reference 1 is the edit target. Reference 2 is the real native dock 1 texture and rim, preserve that one front door. Keep the DT06 complete broad station silhouette, its grey/olive Freelancer outpost architecture, center tower, faceted lower belly and the full FRONT 3/4, REAR 3/4, TOP and small SECTION layout. Keep the original-size single front ship door with native red 1.

Correct ONLY the cargo layout and matching structural bands:
1. There MUST be exactly SIX long reception mouths on the left AND exactly SIX long dispatch seats on the right, matching in ALL views. The previous large front perspective accidentally had FIVE instead of six. Make the six count obvious: THREE slots, a broad closed transverse service strip, then THREE more slots. Both flanks use the same 3+3 layout and are geometrically symmetric. Top, front 3/4 and rear 3/4 must agree. On intake show five empty wells and one box completely lowered below its rim; on dispatch six native long containers, one per seat.
2. The CLOSED SERVICE STRIP between slots 3 and 4 is about the width of one slot, not just another thin divider. The ordinary strips within each three-slot group are much narrower. Align a subtle stepped shoulder in the outer hull with this middle service band. Keep every opening long and narrow, about THREE to ONE in plan, long axes sideways toward the core. Never make a central seventh slot.
3. In the SECTION remove the blocking vertical wall between the left well and the internal covered tunnel. The bottom of the lowered container and the tunnel floor lie on the SAME horizontal line. It is ONE connected hollow passage: open-topped well left, enclosed tunnel right under the central hull. The container first goes down, then right under the roof, with no solid wall or step in its path. Keep the deep 18 m well, narrow upper lip and fully hidden internal cargo position. Do not remove exterior hull skin in the main views; only the inset is a cutaway.
4. Keep titles short. DT06 remains the name. No numeric table and no extra portals, containers, towers or cranes. This is a geometry consistency correction of the same two-bank design, not a new unrelated station.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_03/DT06.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_six_bays/native_dock_1_context.png"
]
```

`transparent_background`: `false`.

### Проверка результата

Просмотрено: главный вид и план исправлены на две группы по три места на каждом борту, широкий служебный пояс читается; разрез показывает открытый проход без прежней перегородки. Док с родной красной 1 и верхняя вышка сохранены. Малый задний вид упрощает ячейки и заполнение, поэтому не является точным чертежом. Глубина 18 м и габариты 178×124 м — расчётное предложение, не проверенная геометрия изображения. Художественного выбора пользователя нет.
