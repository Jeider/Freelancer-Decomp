# DT03 / DT04 — срезанное ядро по примеру пользователя: точные промпты

2 декабря 2026. Встроенный image_gen.imagegen, два независимых вызова.
Пользователь задал схему; художественный выбор между результатами ещё не сделан.
Переданы только prompt, referenced_image_paths и transparent_background=false.
Размер, seed, quality и число внутренних проходов инструментом не задавались.

## Общие входы в фактическом порядке

1. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\references\user_trimmed_core_milkshape.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_trimmed_core_milkshape.png) — PRIMARY geometry and native style. Use ONLY the small trimmed model shown in the lower-right textured viewport and its three matching wire views. Ignore MilkShape UI. This short center hub is the intended starting body.
   SHA256: `2021c4cadeed5762396a38b08e237eab779694ad626bee1e8d3412a74e553cbd`.
2. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\references\user_core_cut_end.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_core_cut_end.png) — The red outline identifies the retained low hub silhouette: round middle, tapering angular left/right cheeks. Crossed upper and lower vertical towers are REMOVED.
   SHA256: `5ffcd8e86ac95d7ecca7eac8a204fcb0510b99867fc585c4d55a623fafc16b7e`.
3. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\references\user_core_cut_front.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_core_cut_front.png) — The red bracket identifies ONLY the narrow central slice to retain. Both long sideways docking barrels marked with crosses are CUT OFF, as is the upper tower. Do not reconstruct the complete depot.
   SHA256: `23415ccc857c0152813e75b906ed1cfee0b6285a4b143ca78436111f3ca90ba2`.
4. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\container_views.jpg](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg) — Actual native cargo, 30.068 m long by 9.959 m wide/high. Keep the opaque brown shell and exact long 3:1 proportions; every cargo slot has this footprint.
   SHA256: `af63f7a776d505faf51af4db0c29677b33e7457554ecbb750e528f226272e2d1`.

## DT03 — Срезанное ядро — горизонтальные посадочные места

Короткий центральный узел из пользовательского примера расширен под три контейнера на каждом борту. Площадки горизонтальные, круглый вход дока сохраняет исходный размер.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-c28302b4-5d24-4323-a4e2-738532c3937e.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_02/DT03.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_02/DT03.png).
SHA256: `d2970d1583cd9934515bd92f5102c61888861b1ea0ff3692e8ee7497e5e05ea3`; PNG 1672 × 941.

### Точный переданный prompt

```text
Use case: stylized-concept.
Create a faithful Freelancer trading-terminal design based on the USER'S TRIMMED MODEL in reference 1, lower-right viewport. This is the exact starting geometry, not an invitation to invent a different station. References 2 and 3 explain the cuts. Reference 4 is the real cargo container.

CORE:
The kept body is ONLY the short central slice of depot: a rounded thick middle, tapering angular cheeks at both lateral edges, flat panelled regions and native industrial seams. Both long cylindrical docking barrels have been cut away. BOTH the tall upper and lower vertical stalks have been cut away. Preserve this compact low hub silhouette, its faceted curved roof, side cheeks and recognizable pale grey/olive Freelancer plating. It must look like an expanded version of that small trimmed model, never like the full original depot.
The user permits expanding this CENTRAL HULL in width and fore-aft DEPTH to make room for cargo operations. Size the hull around the two cargo receiving areas. Extend the body around the original ship docking opening; DO NOT scale up that opening. The single front-center circular ship docking entrance stays at the ORIGINAL PHYSICAL SIZE from the trimmed reference. Show its compact native faceted rim, a recessed planar chamber, and simple sliding doors inside. Exactly ONE ship dock, centered between the lateral cargo areas. The rear is closed hull. No long projecting dock neck.

CARGO AREAS:
Add exactly TWO modest, bilaterally symmetric, low solid extensions at the left and right tapered edges of the cut core. They inherit the source's sloping planes and panel language. Three receiving positions per side for this trial, arranged along the added fore-aft depth. These are small close-fitting container recesses / mounting seats, not hangars, large basins or massive separate buildings.
Each top-open slot has a 30.068-by-9.959-metre footprint, exactly ONE native container long and wide. The box fills the slot; there is no broad area of empty floor around it. Preserve the 3:1 elongated box shape. Container long axes run SIDEWAYS toward the central hull. Side platforms project just far enough to support that length, with narrow margins and a thin outer lip. About one container-height depth, no high railings or giant thick enclosing frames. Slot bottoms connect to concealed horizontal cargo passages into the enlarged core.
One flank is reception from above, the other dispatch. Show one real container flush in a reception slot, the other two reception slots empty; three containers flush in the dispatch slots. Containers are separate removable objects. Leave clear vertical access from above; no overhead structures.

STYLE / PRESENTATION:
Closely follow the actual low-polygon Freelancer source: geometric grey/olive panel patches, larger triangular and rectangular plates, small inset light strips, restrained worn metal, moderate mechanical relief. Keep the source's rounded middle and angular cheeks. No command tower, hanging keel, recreated old docking barrels, exposed lattice, huge cranes, spaceship engines, wings, ornate architecture or modern military redesign. A pair of small native antennae is enough.
One coherent full-station design on a pale neutral studio background. Landscape sheet: a LARGE complete elevated FRONT 3/4 view occupying most of the sheet, with smaller matching complete TOP and REAR 3/4 views alongside. Keep the same shape, slot count, docking entrance size and cargo occupancy in all views. Clearly show the tapered central hub and the tightly fitted boxes. No software UI, red annotations, diagrams or process arrows.

Variant DT03: extend the trimmed center hub moderately in depth. Continue each angular cheek outward as a low horizontal receiving ledge with three narrow flush slots and a lightly chamfered perimeter. Keep a strongly rounded native central roof and compact stepped panel transitions. The side ledges are subordinate to that core. Title: DT03 / CUT CORE — LEVEL BAYS.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_trimmed_core_milkshape.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_core_cut_end.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_core_cut_front.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg"
]
```

`transparent_background`: `false`.

### Проверка результата

Короткая округлая основа, скошенные плечи и родные панели читаются; старые барабаны и обе стойки отсутствуют. Горизонтальные места, один передний док, закрытая корма. Контейнеры выступают выше посадки flush; зазоры и физический размер дока не откалиброваны. Выбора пользователя пока нет.

## DT04 — Срезанное ядро — слегка наклонённые боковые зоны

То же срезанное ядро и неизменный размер дока; боковые зоны мягко наклонены наружу, их скошенный контур продолжает плечи исходника.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-ecd0e46c-d488-423c-8251-06cc8ebc244f.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_02/DT04.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_02/DT04.png).
SHA256: `1f3da617f35a0a021cde5791b05dd7c6bebbc850a8aad2bb9acc9e97600e97d1`; PNG 1672 × 941.

### Точный переданный prompt

```text
Use case: stylized-concept.
Create a faithful Freelancer trading-terminal design based on the USER'S TRIMMED MODEL in reference 1, lower-right viewport. This is the exact starting geometry, not an invitation to invent a different station. References 2 and 3 explain the cuts. Reference 4 is the real cargo container.

CORE:
The kept body is ONLY the short central slice of depot: a rounded thick middle, tapering angular cheeks at both lateral edges, flat panelled regions and native industrial seams. Both long cylindrical docking barrels have been cut away. BOTH the tall upper and lower vertical stalks have been cut away. Preserve this compact low hub silhouette, its faceted curved roof, side cheeks and recognizable pale grey/olive Freelancer plating. It must look like an expanded version of that small trimmed model, never like the full original depot.
The user permits expanding this CENTRAL HULL in width and fore-aft DEPTH to make room for cargo operations. Size the hull around the two cargo receiving areas. Extend the body around the original ship docking opening; DO NOT scale up that opening. The single front-center circular ship docking entrance stays at the ORIGINAL PHYSICAL SIZE from the trimmed reference. Show its compact native faceted rim, a recessed planar chamber, and simple sliding doors inside. Exactly ONE ship dock, centered between the lateral cargo areas. The rear is closed hull. No long projecting dock neck.

CARGO AREAS:
Add exactly TWO modest, bilaterally symmetric, low solid extensions at the left and right tapered edges of the cut core. They inherit the source's sloping planes and panel language. Three receiving positions per side for this trial, arranged along the added fore-aft depth. These are small close-fitting container recesses / mounting seats, not hangars, large basins or massive separate buildings.
Each top-open slot has a 30.068-by-9.959-metre footprint, exactly ONE native container long and wide. The box fills the slot; there is no broad area of empty floor around it. Preserve the 3:1 elongated box shape. Container long axes run SIDEWAYS toward the central hull. Side platforms project just far enough to support that length, with narrow margins and a thin outer lip. About one container-height depth, no high railings or giant thick enclosing frames. Slot bottoms connect to concealed horizontal cargo passages into the enlarged core.
One flank is reception from above, the other dispatch. Show one real container flush in a reception slot, the other two reception slots empty; three containers flush in the dispatch slots. Containers are separate removable objects. Leave clear vertical access from above; no overhead structures.

STYLE / PRESENTATION:
Closely follow the actual low-polygon Freelancer source: geometric grey/olive panel patches, larger triangular and rectangular plates, small inset light strips, restrained worn metal, moderate mechanical relief. Keep the source's rounded middle and angular cheeks. No command tower, hanging keel, recreated old docking barrels, exposed lattice, huge cranes, spaceship engines, wings, ornate architecture or modern military redesign. A pair of small native antennae is enough.
One coherent full-station design on a pale neutral studio background. Landscape sheet: a LARGE complete elevated FRONT 3/4 view occupying most of the sheet, with smaller matching complete TOP and REAR 3/4 views alongside. Keep the same shape, slot count, docking entrance size and cargo occupancy in all views. Clearly show the tapered central hub and the tightly fitted boxes. No software UI, red annotations, diagrams or process arrows.

Variant DT04: increase the cut core's depth as required by the three close-fitting cargo seats. Develop the original tapering cheeks into shallow outward-sloping receiving ledges, only about 8 degrees downward toward the outer edges, mirrored left/right. The native boxes sit in those seats at the same gentle angle. Use broad source-like sloping end faces and one modest raised curved ridge on the middle, not a tower. Keep a compact original-sized central docking opening in the expanded forebody. Title: DT04 / CUT CORE — SLOPED BAYS.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_trimmed_core_milkshape.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_core_cut_end.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_core_cut_front.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg"
]
```

`transparent_background`: `false`.

### Проверка результата

Короткий узел развёрнут в более глубокую форму со слегка наклонёнными боковыми зонами и низким гребнем. Один передний вход, закрытая корма; три места на стороне. Угол, размер дока, глубина и посадочные зазоры не подтверждены геометрией. Выбора пользователя пока нет.
