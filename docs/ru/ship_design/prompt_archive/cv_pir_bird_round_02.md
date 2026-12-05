# Eagle EP03–EP07 — свобода корпуса, родное стекло и вертикальные двигатели

2026-12-04. Встроенный image_gen.imagegen. Число фактических вызовов: 5.
Пять новых компоновок. Сохраняется только само родное стекло; рама, нос и его посадка свободны. Во всех вариантах два двигателя друг над другом. Обычная палитра Civilian, без нового пиратского рескина.

Обычные текстуры Civilian; меняется конструкция. Пиратский рескин и новая шероховатость не создавались.
История поиска: EP03–EP07 отклонены для Eagle. Пользователь отдельно сохранил EP03 как перспективный прототип альтернативной ветви ge_fighter1–3, без окончательного выбора модели. Во всех пяти вариантах REAR и SIDE показывают вертикальную пару двигателей. Точное остекление и траектории механизмов ещё не проверены моделью.
Исходные PNG сохранены без редактирования кодом.
Seed, quality и размер не задавались параметрами; transparent_background=false. Размер листа задан словами в промпте.

Журнал этапа: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_02\README.md](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_02/README.md)

Источник Eagle: [D:\Games\FL_MOD\DATA\ships\civilian\cv_vheavy_fighter\civ_elite.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_vheavy_fighter/civ_elite.cmp)
SHA256: `c4a564b359a636a18e1c7ab2c55aafe5c37d106a4274fe8e37eaeaab266075b6`.

## EP03 — Короткий лоб

Короткий клиновидный нос со стеклом у передней кромки, широкие плечи и крылья со стреловидностью назад.

Статус: Сохранён пользователем как перспективный прототип альтернативной ветви ge_fighter1–3. Это не выбор для Eagle и не финальная модель..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_02\EP03.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_02/EP03.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-9bddd8f7-ab6b-4c0d-9419-c453dc23183c.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-9bddd8f7-ab6b-4c0d-9419-c453dc23183c.png)
SHA256: `77a4f9accc8b470ba2bfd9097a884412df2560a8f3ef98017e4eade78e1c3bb9`; размер: [1536, 1024].

Наблюдения: Короткий лоб, развитые плечи, ступенчатые боковые ниши и крыло со стреловидностью назад. REAR и SIDE показывают вертикальную пару. TOP повёрнут на листе; это не размерная ортография. Точная кривизна стекла рисунком не подтверждена.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\normal_textures.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg) — `db46190d7b0380f35f9c93c35ffe24d474c0b67143bb436b0525f92d5c806b8b`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.\n\nCRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:\nInput 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.\nEVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.\n\nCRITICAL ENGINE FAMILY IDENTITY:\nExactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.\n\nInput 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.\nInput 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.\nDesign through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.\nThe main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.\n\nSHEET:\nOne complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.\n\nEP03 / SHORT BOW:\nA compact SHORT wedge-shaped front hull, clearly shorter ahead of the wing roots than the original. The unchanged native visor is set into its steep front slope with a new thin bevelled chin and a modest brow; the surrounding nose is an integrated broad wedge, not the original long bulbous cabin. Immediately behind the glass the hull expands into sculpted solid shoulders, then narrows toward the vertical engine stack. A diagonal lower cut makes the shoulders lighter and exposes backed dark service recesses.\nWing roots sit relatively forward on those shoulders. Broad angular wings sweep BACK from their roots, with one clipped outer corner and a short downward-bent terminal blade. Create a different whole-wing silhouette from the original's forward-reaching triangular tips. Keep wings thin and substantially longer than the small lower aft tailplanes.\nOne modest swept trapezoid dorsal fin rises from the narrow aft spine, not a tall mast. Strong nose-to-shoulder transition is the design's main feature. Rear still has the mandatory vertical pair.\nTitle: \"EP03 / EAGLE — SHORT BOW\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.

CRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:
Input 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.
EVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.

CRITICAL ENGINE FAMILY IDENTITY:
Exactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.

Input 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.
Input 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.
Design through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.
The main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.

SHEET:
One complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.

EP03 / SHORT BOW:
A compact SHORT wedge-shaped front hull, clearly shorter ahead of the wing roots than the original. The unchanged native visor is set into its steep front slope with a new thin bevelled chin and a modest brow; the surrounding nose is an integrated broad wedge, not the original long bulbous cabin. Immediately behind the glass the hull expands into sculpted solid shoulders, then narrows toward the vertical engine stack. A diagonal lower cut makes the shoulders lighter and exposes backed dark service recesses.
Wing roots sit relatively forward on those shoulders. Broad angular wings sweep BACK from their roots, with one clipped outer corner and a short downward-bent terminal blade. Create a different whole-wing silhouette from the original's forward-reaching triangular tips. Keep wings thin and substantially longer than the small lower aft tailplanes.
One modest swept trapezoid dorsal fin rises from the narrow aft spine, not a tall mast. Strong nose-to-shoulder transition is the design's main feature. Rear still has the mandatory vertical pair.
Title: "EP03 / EAGLE — SHORT BOW".
```

## EP04 — Стекло между скулами

Стекло посажено в центральную выемку между двумя цельными скулами; крыло образует широкую ломаную дугу.

Статус: ожидает выбора пользователя.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_02\EP04.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_02/EP04.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-47e5a2c1-8dea-4695-953f-ecd69a3c0a7d.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-47e5a2c1-8dea-4695-953f-ecd69a3c0a7d.png)
SHA256: `b9d77c226c1d50ca7da3f5acd1e0e09e7e6d9766810363f821be7680f8c7d13f`; размер: [1536, 1024].

Наблюдения: Широкая ломаная дуга крыла, новое толстое обрамление стекла, низкая спина без высокого киля. Выемка между скулами слабее, чем в запросе. REAR и SIDE показывают вертикальную пару.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\normal_textures.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg) — `db46190d7b0380f35f9c93c35ffe24d474c0b67143bb436b0525f92d5c806b8b`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.\n\nCRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:\nInput 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.\nEVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.\n\nCRITICAL ENGINE FAMILY IDENTITY:\nExactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.\n\nInput 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.\nInput 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.\nDesign through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.\nThe main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.\n\nSHEET:\nOne complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.\n\nEP04 / RECESSED VISOR:\nReseat the unchanged visor slightly BACK between TWO solid sloping cheek extensions. Each cheek projects only a short distance ahead of the glass, framing a central shallow recess; no giant prongs. All of the blue glass remains visible. A new small central chin connects the cheeks below the glass. The top of the cheeks flows back into broad shallow shoulders; the body below them is a narrow deep keel with closed trapezoid service pockets.\nMain wings emerge midbody and form a long broad GULL-LIKE broken arc: short upward-angled inner segment, large thin outer panel angled downward, gently forward-reaching clipped tips. One clear solid root hinge per side. The recess around the cabin and the side section should look decisively different from EP03.\nTwo small tail stabilizers extend diagonally down and aft from either side of the LOWER engine support. Use a low longitudinal dorsal ridge instead of a tall central fin. Engines are the mandatory CENTERLINE VERTICAL pair.\nTitle: \"EP04 / EAGLE — RECESSED VISOR\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.

CRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:
Input 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.
EVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.

CRITICAL ENGINE FAMILY IDENTITY:
Exactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.

Input 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.
Input 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.
Design through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.
The main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.

SHEET:
One complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.

EP04 / RECESSED VISOR:
Reseat the unchanged visor slightly BACK between TWO solid sloping cheek extensions. Each cheek projects only a short distance ahead of the glass, framing a central shallow recess; no giant prongs. All of the blue glass remains visible. A new small central chin connects the cheeks below the glass. The top of the cheeks flows back into broad shallow shoulders; the body below them is a narrow deep keel with closed trapezoid service pockets.
Main wings emerge midbody and form a long broad GULL-LIKE broken arc: short upward-angled inner segment, large thin outer panel angled downward, gently forward-reaching clipped tips. One clear solid root hinge per side. The recess around the cabin and the side section should look decisively different from EP03.
Two small tail stabilizers extend diagonally down and aft from either side of the LOWER engine support. Use a low longitudinal dorsal ridge instead of a tall central fin. Engines are the mandatory CENTERLINE VERTICAL pair.
Title: "EP04 / EAGLE — RECESSED VISOR".
```

## EP05 — Высокая посадка

Стекло поднято на верхнюю ступень корпуса, под ним вытянутый нижний нос; низкие корни крыла и два небольших хвостовых киля.

Статус: ожидает выбора пользователя.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_02\EP05.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_02/EP05.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-53ef272f-0127-4cff-bcb3-697e579166d6.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-53ef272f-0127-4cff-bcb3-697e579166d6.png)
SHA256: `d753e872be0791aa591708569c15aa395b1122bacfbf46c0917ddc131fd0432e`; размер: [1536, 1024].

Наблюдения: Высокая посадка стекла, вытянутый нижний нос, два небольших хвостовых киля, видимые корневые крепления. REAR и SIDE показывают вертикальную пару. Точные габариты стекла и траектории не проверены.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\normal_textures.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg) — `db46190d7b0380f35f9c93c35ffe24d474c0b67143bb436b0525f92d5c806b8b`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.\n\nCRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:\nInput 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.\nEVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.\n\nCRITICAL ENGINE FAMILY IDENTITY:\nExactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.\n\nInput 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.\nInput 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.\nDesign through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.\nThe main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.\n\nSHEET:\nOne complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.\n\nEP05 / RAISED CABIN:\nPlace the unchanged native glass in the forward face of a RAISED central cabin step. The glass sits visibly higher relative to the main wing roots than on the stock Eagle. Build a new tapered LOWER PROW that extends a modest half-windshield-width ahead below the visor. This produces a strong two-level side profile, not a giant glass truck cabin. Shape the upper roof as a short sloped cap that flows into the spine, and cut two deep closed diagonal pockets beneath the elevated cabin's shoulders. Keep the whole fighter compact.\nWings start LOWER on the sides of the keel, rise outward through short thick hinge shoulders, then extend as long thin angular swept blades with lightly downturned tips. The long lower prow and raised glazing, not micro-detail, define the silhouette.\nTwo SMALL clipped tail fins stand on either side of the UPPER engine cradle; do not separate the engines. Two very short lower tailplane tabs stay subordinate. Keep both engine housings stacked on the centerline.\nTitle: \"EP05 / EAGLE — RAISED CABIN\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.

CRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:
Input 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.
EVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.

CRITICAL ENGINE FAMILY IDENTITY:
Exactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.

Input 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.
Input 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.
Design through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.
The main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.

SHEET:
One complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.

EP05 / RAISED CABIN:
Place the unchanged native glass in the forward face of a RAISED central cabin step. The glass sits visibly higher relative to the main wing roots than on the stock Eagle. Build a new tapered LOWER PROW that extends a modest half-windshield-width ahead below the visor. This produces a strong two-level side profile, not a giant glass truck cabin. Shape the upper roof as a short sloped cap that flows into the spine, and cut two deep closed diagonal pockets beneath the elevated cabin's shoulders. Keep the whole fighter compact.
Wings start LOWER on the sides of the keel, rise outward through short thick hinge shoulders, then extend as long thin angular swept blades with lightly downturned tips. The long lower prow and raised glazing, not micro-detail, define the silhouette.
Two SMALL clipped tail fins stand on either side of the UPPER engine cradle; do not separate the engines. Two very short lower tailplane tabs stay subordinate. Keep both engine housings stacked on the centerline.
Title: "EP05 / EAGLE — RAISED CABIN".
```

## EP06 — Длинный форштевень

Родное стекло сдвинуто назад на склон узкой спины; перед ним новый цельный нос, крылья с обратной стреловидностью.

Статус: ожидает выбора пользователя.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_02\EP06.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_02/EP06.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-0f587dd6-6701-4b3e-b775-5e827d467875.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-0f587dd6-6701-4b3e-b775-5e827d467875.png)
SHA256: `734042d051e58820eb43da45ba23ae91202132f31effb2809418259e5b75ca2d`; размер: [1536, 1024].

Наблюдения: Новый твёрдый нос перед стеклом, узкая продольная масса и обратная стреловидность крыла. Киль получился выше и наклонён назад вместо короткого наклонённого вперёд. REAR и SIDE показывают вертикальную пару.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\normal_textures.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg) — `db46190d7b0380f35f9c93c35ffe24d474c0b67143bb436b0525f92d5c806b8b`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.\n\nCRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:\nInput 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.\nEVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.\n\nCRITICAL ENGINE FAMILY IDENTITY:\nExactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.\n\nInput 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.\nInput 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.\nDesign through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.\nThe main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.\n\nSHEET:\nOne complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.\n\nEP06 / SWEPT PROW:\nBuild a slim continuous central body with a distinct narrow SOLID PROW ahead of the unchanged glass. The native visor is placed farther BACK on the sloping upper-front surface, with a new narrow metal collar and smoothly joined angular cheek plates. The prow projects approximately one windshield-height forward, not an exaggerated beak or needle. Glass shape and pilot size remain exactly native. Do not use the stock rounded nose outline.\nThe body gently pinches behind the cabin and widens again into compact AFT shoulders near the vertical engine stack. Broad main wing roots attach to those rear shoulders. Their crisp leading edges sweep FORWARD toward thin outer blades, producing a bold open chevron around the central body. Each wing has one strong cross-section bend and a blunt clipped tip, not feathers. Keep main wing tips clear of the cabin sightline.\nA single short, forward-leaning clipped central fin ends above the upper engine; a distinct smaller pair of lower rear stabilizers sits behind the main wing trailing edge. The forward solid prow, rearward glass seating and aft-rooted main wings should make this clearly its own hull.\nTitle: \"EP06 / EAGLE — SWEPT PROW\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.

CRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:
Input 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.
EVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.

CRITICAL ENGINE FAMILY IDENTITY:
Exactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.

Input 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.
Input 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.
Design through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.
The main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.

SHEET:
One complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.

EP06 / SWEPT PROW:
Build a slim continuous central body with a distinct narrow SOLID PROW ahead of the unchanged glass. The native visor is placed farther BACK on the sloping upper-front surface, with a new narrow metal collar and smoothly joined angular cheek plates. The prow projects approximately one windshield-height forward, not an exaggerated beak or needle. Glass shape and pilot size remain exactly native. Do not use the stock rounded nose outline.
The body gently pinches behind the cabin and widens again into compact AFT shoulders near the vertical engine stack. Broad main wing roots attach to those rear shoulders. Their crisp leading edges sweep FORWARD toward thin outer blades, producing a bold open chevron around the central body. Each wing has one strong cross-section bend and a blunt clipped tip, not feathers. Keep main wing tips clear of the cabin sightline.
A single short, forward-leaning clipped central fin ends above the upper engine; a distinct smaller pair of lower rear stabilizers sits behind the main wing trailing edge. The forward solid prow, rearward glass seating and aft-rooted main wings should make this clearly its own hull.
Title: "EP06 / EAGLE — SWEPT PROW".
```

## EP07 — Смещённые ярусы

Широкий трапециевидный нос с новым обрамлением стекла; основное крыло вынесено вперёд, нижнее оперение заметнее сзади.

Статус: ожидает выбора пользователя.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_02\EP07.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_02/EP07.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-5e10f27b-0c74-4d71-be96-0314cc43fafd.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-5e10f27b-0c74-4d71-be96-0314cc43fafd.png)
SHA256: `1f37577e2fa2ebaca9199441a8a1bab65306f0d30e8b1fb5cf652424ded87ee3`; размер: [1536, 1024].

Наблюдения: Широкий трапециевидный нос с новой рамкой; основное крыло и нижние хвостовые плоскости разнесены по длине. REAR и SIDE показывают вертикальную пару. Более наполненный корпус не является требованием увеличивать объём истребителя.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\normal_textures.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg) — `db46190d7b0380f35f9c93c35ffe24d474c0b67143bb436b0525f92d5c806b8b`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.\n\nCRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:\nInput 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.\nEVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.\n\nCRITICAL ENGINE FAMILY IDENTITY:\nExactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.\n\nInput 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.\nInput 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.\nDesign through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.\nThe main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.\n\nSHEET:\nOne complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.\n\nEP07 / STAGGERED PLANES:\nRebuild the front into a broad but SHALLOW trapezoid wedge: the unchanged curved blue visor is set flush in the upper half of the new sloping front face. A pronounced short bevelled chin sits below it, and two flat shoulder cheeks flare outward then sweep strongly back. This is a new shallow forward housing, not the original long deep hanging cabin and not a giant glass front. Retain native pilot scale. The midbody narrows into a deep central engine keel.\nCreate a visibly STAGGERED two-tier flight outline. The main wing pair has its roots forward, on the top shoulders just behind the cabin. It extends sideways as broad clipped swept plates with downward-bent outer thirds. A SECOND smaller lower tailplane pair is mounted much farther aft, beside the lower engine support, with about half the main wingspan. Both pairs are thin closed structural skins with solid joints. The clear longitudinal and vertical separation, not an extra count of fins, makes the whole ship distinctive.\nA medium-height narrow central dorsal fin is attached to the aft spine. Preserve two centered vertically stacked engines; no side pods. In TOP the front wing and rear lower pair must read as two staggered functional layers rather than one diamond wing.\nTitle: \"EP07 / EAGLE — STAGGERED PLANES\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/normal_textures.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE coherent alternate Eagle heavy fighter for Freelancer's ge_fighter4-6 family, driven by the SPECIFIC DESIGN below. This is a functional alternate production/refit ship used by independent pilots and moderate pirates. Make the geometry expressive and unmistakably of the normal Civilian bird family.

CRITICAL NEW USER CORRECTION — ONLY THE GLASS IS LOCKED:
Input 1 shows the native cockpit. Preserve ONLY its actual blue-grey windshield surface: ONE broad curved sloping pane, clipped top corners, taper toward the narrower lower edge, no central mullion, same pilot scale. Preserve that glazing's actual shape and curvature; do not stretch it or invent a new canopy. You MAY reposition this unchanged glass within a newly designed body.
EVERYTHING surrounding the glass is redesignable: frame, nose length and section, brow, cheeks, chin, upper deck and cabin housing. The user explicitly does NOT require the original whole cockpit/nose module. Do not copy the entire long standard Eagle nose and bolt it onto five different wings. Recompose the forward body according to the variant. Keep the whole glass visible from FRONT 3/4; never bury it under a brow.

CRITICAL ENGINE FAMILY IDENTITY:
Exactly TWO cylindrical engines, STACKED ONE ABOVE THE OTHER on the rear centerline, same longitudinal position. NEVER side by side or on separated lateral pylons. REAR 3/4 clearly shows two exhausts vertically; true SIDE shows the same two housings one above the other; true TOP projects them onto ONE overlapping footprint. Engine stack remains approximately native size, not a huge reactor.

Input 2 controls the deployed-flight Eagle lineage: angular formed-metal body, thin structural wings with purposeful bends, layered secondary tailplanes, compact fighter scale. It does NOT lock the entire nose, wing contour or frame. Keep roughly native Eagle length, wingspan and cockpit-to-ship scale. This is a heavy fighter, not a freighter, wide cargo box, flat pancake or capital ship.
Input 3 controls the unchanged normal Civilian panels: muted olive/brown-grey metal, painted diagonal stiffeners, dark backed grilles, large geometric fields with restrained rivet rows. Existing painted X motifs are NOT open trusses. Same palette in all views, no pirate emblems, skulls, damage, spikes, patchwork or red/black paint. No new rust/weathering treatment.
Design through connected solid major masses and changes of section, readable wing attachments and useful recesses. Medium detail, no exposed plumbing, skeletal frames, huge arrays of feathers or generic modern stealth-jet styling. Bilateral symmetry.
The main wings remain articulated; compact solid hinge roots and fold clearances should be legible. Fully deployed FLIGHT state in EVERY panel. Keep a modest closed belly cargo hatch clear of engine roots and wing sweep; it is secondary, not half the hull.

SHEET:
One complete design, landscape 3:2, clean pale neutral backdrop, soft studio lighting, crisp polished Freelancer concept painting. Four views of the SAME ship: large full FRONT 3/4 upper left, large full REAR 3/4 upper right, true SIDE lower left, true TOP lower right. Whole ship in every panel, generous clear margins, no cropped wings. Same nose shape, glass size, wing layout, fins and engine count in all views. Rear view shows the whole design, not just exhausts. Only title and four view labels. No family lineup, birds, source-ship inset or extra variants.

EP07 / STAGGERED PLANES:
Rebuild the front into a broad but SHALLOW trapezoid wedge: the unchanged curved blue visor is set flush in the upper half of the new sloping front face. A pronounced short bevelled chin sits below it, and two flat shoulder cheeks flare outward then sweep strongly back. This is a new shallow forward housing, not the original long deep hanging cabin and not a giant glass front. Retain native pilot scale. The midbody narrows into a deep central engine keel.
Create a visibly STAGGERED two-tier flight outline. The main wing pair has its roots forward, on the top shoulders just behind the cabin. It extends sideways as broad clipped swept plates with downward-bent outer thirds. A SECOND smaller lower tailplane pair is mounted much farther aft, beside the lower engine support, with about half the main wingspan. Both pairs are thin closed structural skins with solid joints. The clear longitudinal and vertical separation, not an extra count of fins, makes the whole ship distinctive.
A medium-height narrow central dorsal fin is attached to the aft spine. Preserve two centered vertically stacked engines; no side pods. In TOP the front wing and rear lower pair must read as two staggered functional layers rather than one diamond wing.
Title: "EP07 / EAGLE — STAGGERED PLANES".
```

