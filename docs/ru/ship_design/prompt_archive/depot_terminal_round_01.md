# Торговый терминал DT01 / DT02: точные промпты

2 декабря 2026. Встроенный image_gen.imagegen, два независимых вызова.
DT01 и DT02 отвергнуты пользователем. Потеряна родная закруглённая основа depot; вместо небольших вырезов под контейнер нарисованы тяжёлые короба с огромными колодцами. Не развивать эти формы.
Переданы только prompt, referenced_image_paths и transparent_background=false.
Размер, seed, quality и число внутренних проходов инструментом не задавались.

## Общие входы в фактическом порядке

1. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\references\user_layout_01.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_layout_01.png) — Primary user layout: one side terminal drawn as a long low slab with open-top container cavities. Mirror the slab on the other side of a horizontal central core. Blue curves are schematic hull contours; red strokes mark empty cavities.
   SHA256: `b00e36876d71b6f31d1236f3c731914641ecbb2a29b94f90d8ed23e0b8e5edbe`.
2. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\depot_views.jpg](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/depot_views.jpg) — Freelancer depot visual language: core facets, bands, rounded caps, solid transitions and the protruding faceted dock rim. Rotate the former vertical core into a horizontal spine; remove both original side dock barrels.
   SHA256: `4ddcc24a3beb1612153e5d7b3949dc250c709e03122dcebd9f10d597c3878e5a`.
3. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\outpost_views.jpg](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_views.jpg) — Freelancer trading outpost visual language: solid low slabs, stepped shoulders, compact upper tower and deep docking interiors with planar walls. Do not copy its bank of ship docks.
   SHA256: `2aa1c22e463f8cb69e688fb22a9567295aface96b8114ff018f42196b2b680e8`.
4. [D:\work\Freelancer-Decomp\out\ship_design\depot_terminal\analysis\container_views.jpg](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg) — Actual detachable cargo shell, approximately 30 m long and 10 m wide/high. Keep the opaque brown shell, reinforced panel pattern and end shape. Use it as the scale reference.
   SHA256: `af63f7a776d505faf51af4db0c29677b33e7457554ecbb750e528f226272e2d1`.

## DT01 — Низкая ступенчатая верхушка

Горизонтальное ядро depot; два симметричных терминала; один центральный док с коротким ободом; компактная ступенчатая надстройка.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7f9c6527-0fbb-4479-9e64-fa62d3570ae1.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_01/DT01.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_01/DT01.png).
SHA256: `7a841d55cd8198585a6edc198c2c31b499671304d83679173d3f6c26e4c3c0ba`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: sketch-to-render.
Asset type: complete industrial space-station concept sheet for the Freelancer game. Develop the user's schematic in input 1 into a coherent functional station, using inputs 2 and 3 for the exact native industrial design language and input 4 for real cargo containers.

PRIMARY LAYOUT, mandatory:
Take the vertical central core of the depot in input 2 and lay it horizontally by rotating it 90 degrees. It becomes a long central fore-aft spine. REMOVE BOTH original left/right cylindrical ship docks completely. Attach exactly TWO long, relatively flat solid terminal blocks symmetrically to the left and right flanks of this horizontal spine. They are substantial closed industrial slabs, not aircraft wings or skeletal racks. Each slab has elongated OPEN-TOP RECESSED WELLS for containers, with solid floors, low broad rims and thick side walls. In this trial show three wells along the length of each slab. Each container lies crosswise to the spine, long axis directed toward the core, so it can descend vertically into a well and then slide sideways end-first into the central hull. Cargo comes from ABOVE, never through an end-facing ship hangar. The two terminal blocks are structurally identical; one is intake, the opposite is dispatch.
Place EXACTLY ONE SHIP DOCK at the very FRONT END of the central spine, precisely centered between the two side terminals. This is the only ship-sized docking entrance anywhere on the station. It has a short protruding faceted circular/octagonal DEPOT-style rim. Behind that rim, show a deep OUTPOST-style chamber with planar chamfered walls, stepped interior framing and recessed sliding shutter panels. The central ship dock is separate from the open-top cargo wells. Set the front tips of the side terminal slabs slightly behind the ship dock so the central forward approach remains clear.
Add a compact distinctive upper superstructure to the CENTRAL spine, drawing directly from the tops of the native depot and trading outpost. It must leave the vertical approaches above both side terminals open. No tall cathedral, huge vertical mast or separate overhead bridge across the cargo wells. The station has a solid closed aft end, no second ship dock and no thrusters.

FUNCTION:
INTAKE: container held above an open well -> lowers into the recess -> slides horizontally toward the central hull below deck -> is hidden in the station.
DISPATCH: container slides out from the central hull below deck -> rises into a well -> waits there for pickup from above. Show three dispatch containers ready for collection as an example delivery order, matching the native 30-by-10-by-10 metre cargo shell. On the intake side show empty wells and one container partly lowered. Symmetry applies to the hardware, not to the current cargo occupancy.
The red marks in input 1 denote CAVITIES, not red beams or surface stripes; blue marks are a sketch contour, not blue tubing or hoops.

STYLE:
Authentic Freelancer station, medium structural detail, large coherent solid masses, deliberate recesses and stepped edges. Native grey/olive/beige plated surfaces, dark mechanical pockets, restrained amber hazard markings and small lights. Use the existing depot/outpost material language. Do not add ornate architecture, tentacles, exposed pipe bundles, lattice frames, giant crane arms, thin decorative fins, wings, engine nozzles, or random extra docking ports. Cargo shells are separate objects, not permanent geometry merged into the terminal.
Readable studio concept illustration on a pale neutral background, sharp geometry with soft shadows. This is a station in space: no ground, stilts, roads, landing legs or terrestrial warehouse setting.

SHEET COMPOSITION:
Landscape 3:2 sheet. Upper left: a LARGE elevated FRONT THREE-QUARTER view of the ENTIRE station, clearly revealing the sole centered front dock and both open-top terminal blocks. Upper right: a full REAR THREE-QUARTER view of the SAME station, showing the closed aft end and both blocks. Lower left: true TOP view, same layout and number of parts. Lower right: a small clean CUTAWAY of one cargo well and its connection to the core, explaining down-then-in and out-then-up using simple arrows. Both large views must show the whole design, generous margins, no cropped terminals. Prioritize a beautiful convincing whole station, not isolated door closeups.
Only short panel labels: 'FRONT 3/4', 'REAR 3/4', 'TOP', 'CARGO PATH', 'IN', 'OUT'.

VARIANT:
Upper form A: a low broad stepped upper block on the middle-to-aft portion of the central spine. Give it the depot's rounded-faceted crown, a pronounced horizontal collar and one forward sloping face with a narrow native window band. The spine retains visible depot bands and gently rounded polygonal ends. The central front dock has a compact thick octagonal ring on a short neck and simple bevelled shoulder blocks tying into the core. Keep the terminal platforms long, thin in overall proportion and mechanically substantial, with three transverse wells each. Sheet title: 'DT01 / LOW CROWN'.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_layout_01.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/depot_views.jpg",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_views.jpg",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg"
]
```

`transparent_background`: `false`.

### Проверка результата

Общая схема читается: два боковых терминала, один фронтальный док, закрытая корма и низкая надстройка. Контейнеры укорочены относительно родного 3:1. Стрелки условные: боковой канал должен продолжать пол, а не проходить под ним. Размеры и проекции не проверены моделью; выбор пользователя ожидается.

## DT02 — Скошенная башенка и утопленный док

Та же рабочая схема; небольшая скошенная надстройка outpost с широким основанием; центральный док глубже вписан в плечи ядра.

Исходный результат: `C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-f24a7bee-1009-4e18-8a2b-00577a22fe72.png`.
Рабочая копия: [D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_01/DT02.png](D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/concepts/round_01/DT02.png).
SHA256: `097f7d6fc51d5fecbe9a95e381b2e81201d260928969eda7e6de97af4ad213be`; PNG 1536 × 1024.

### Точный переданный prompt

```text
Use case: sketch-to-render.
Asset type: complete industrial space-station concept sheet for the Freelancer game. Develop the user's schematic in input 1 into a coherent functional station, using inputs 2 and 3 for the exact native industrial design language and input 4 for real cargo containers.

PRIMARY LAYOUT, mandatory:
Take the vertical central core of the depot in input 2 and lay it horizontally by rotating it 90 degrees. It becomes a long central fore-aft spine. REMOVE BOTH original left/right cylindrical ship docks completely. Attach exactly TWO long, relatively flat solid terminal blocks symmetrically to the left and right flanks of this horizontal spine. They are substantial closed industrial slabs, not aircraft wings or skeletal racks. Each slab has elongated OPEN-TOP RECESSED WELLS for containers, with solid floors, low broad rims and thick side walls. In this trial show three wells along the length of each slab. Each container lies crosswise to the spine, long axis directed toward the core, so it can descend vertically into a well and then slide sideways end-first into the central hull. Cargo comes from ABOVE, never through an end-facing ship hangar. The two terminal blocks are structurally identical; one is intake, the opposite is dispatch.
Place EXACTLY ONE SHIP DOCK at the very FRONT END of the central spine, precisely centered between the two side terminals. This is the only ship-sized docking entrance anywhere on the station. It has a short protruding faceted circular/octagonal DEPOT-style rim. Behind that rim, show a deep OUTPOST-style chamber with planar chamfered walls, stepped interior framing and recessed sliding shutter panels. The central ship dock is separate from the open-top cargo wells. Set the front tips of the side terminal slabs slightly behind the ship dock so the central forward approach remains clear.
Add a compact distinctive upper superstructure to the CENTRAL spine, drawing directly from the tops of the native depot and trading outpost. It must leave the vertical approaches above both side terminals open. No tall cathedral, huge vertical mast or separate overhead bridge across the cargo wells. The station has a solid closed aft end, no second ship dock and no thrusters.

FUNCTION:
INTAKE: container held above an open well -> lowers into the recess -> slides horizontally toward the central hull below deck -> is hidden in the station.
DISPATCH: container slides out from the central hull below deck -> rises into a well -> waits there for pickup from above. Show three dispatch containers ready for collection as an example delivery order, matching the native 30-by-10-by-10 metre cargo shell. On the intake side show empty wells and one container partly lowered. Symmetry applies to the hardware, not to the current cargo occupancy.
The red marks in input 1 denote CAVITIES, not red beams or surface stripes; blue marks are a sketch contour, not blue tubing or hoops.

STYLE:
Authentic Freelancer station, medium structural detail, large coherent solid masses, deliberate recesses and stepped edges. Native grey/olive/beige plated surfaces, dark mechanical pockets, restrained amber hazard markings and small lights. Use the existing depot/outpost material language. Do not add ornate architecture, tentacles, exposed pipe bundles, lattice frames, giant crane arms, thin decorative fins, wings, engine nozzles, or random extra docking ports. Cargo shells are separate objects, not permanent geometry merged into the terminal.
Readable studio concept illustration on a pale neutral background, sharp geometry with soft shadows. This is a station in space: no ground, stilts, roads, landing legs or terrestrial warehouse setting.

SHEET COMPOSITION:
Landscape 3:2 sheet. Upper left: a LARGE elevated FRONT THREE-QUARTER view of the ENTIRE station, clearly revealing the sole centered front dock and both open-top terminal blocks. Upper right: a full REAR THREE-QUARTER view of the SAME station, showing the closed aft end and both blocks. Lower left: true TOP view, same layout and number of parts. Lower right: a small clean CUTAWAY of one cargo well and its connection to the core, explaining down-then-in and out-then-up using simple arrows. Both large views must show the whole design, generous margins, no cropped terminals. Prioritize a beautiful convincing whole station, not isolated door closeups.
Only short panel labels: 'FRONT 3/4', 'REAR 3/4', 'TOP', 'CARGO PATH', 'IN', 'OUT'.

VARIANT:
Upper form B: a compact asymmetrical-in-profile trading-outpost-style tower on the aft half of the central spine, with a swept sloping front, one distinct stepped crown and a wide low mounting base. It remains bilaterally symmetric, much shorter than the original vertical depot, and does not cover the cargo platforms. Integrate the central frontal depot-style octagonal rim more deeply into broad sloping forebody shoulders, creating a more architectural recessed OUTPOST-like throat behind it. Use a deeper horizontal band below the tower to tie it to the core. Change the upper silhouette and front dock treatment visibly relative to a low rounded crown while keeping exactly the same two long symmetric open-top terminals, one front center ship dock, and horizontal central spine. Sheet title: 'DT02 / STEPPED TOWER'.
```

### Фактический порядок referenced_image_paths

```json
[
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/references/user_layout_01.png",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/depot_views.jpg",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/outpost_views.jpg",
  "D:/work/Freelancer-Decomp/out/ship_design/depot_terminal/analysis/container_views.jpg"
]
```

`transparent_background`: `false`.

### Проверка результата

Сохранены два терминала и один передний док; отличаются башенка и плечи вокруг обода. Задний вид расходится с передним по высоте верхушки и стороне заполненных ячеек. Контейнеры короче родных; разрез условный. Концепт формы, не согласованный чертёж; выбор пользователя ожидается.
