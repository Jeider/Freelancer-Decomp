# BHP48–51 · крыло Barracuda на корпусе BHP37 · точные запросы

**12 декабря 2026. Следующий раунд.** Пользователь отклонил BHP48–51. Для новой пробы убрана зона бокового выхлопа. Изгиб корпуса переходит в крыло. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_14\index.html](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_14/index.html)

12 декабря 2026. Встроенный image_gen.imagegen. Пять вызовов, четыре варианта для сравнения. Размер, качество и seed отдельными параметрами не задавались. PNG скопированы без дополнительной обработки.

> на этот раз идею ты понял правильно .но надо вернуться к 37. он всё-таки лучше. нужно снова попробовать ему сделать другие варианты базового крыла с bh_elite

- Галерея [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\index.html](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/index.html)
- Журнал [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\README.md](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/README.md)
- Полный набор [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\prompts.json](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/prompts.json)
- Начальная постановка на три варианта [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\request.json](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/request.json)

## Основание

- [D:\Games\FL_MOD\DATA\ships\bounty_hunter\bh_elite\bh_elite.cmp](D:/Games/FL_MOD/DATA/ships/bounty_hunter/bh_elite/bh_elite.cmp) — `3976a10e59e6a3f639c5bb69ac0e0e0eaaa3abee6f87f633ab7c70023a4b4172`
- [D:\Games\FL_MOD\DATA\ships\liberty\li_playerships.mat](D:/Games/FL_MOD/DATA/ships/liberty/li_playerships.mat) — `3977b98d4f55ccb9625fe0e8d3bf3b90d0609b3ec968277cff895c69631deeb8`

BHP48 извлекает среднюю Barracuda из BHP37. От него независимо получены BHP49 и первая версия BHP50. Для исправления BHP50 исходником стал BHP49. От него же сделана дополнительная проверка толщины BHP51. В галерее надпись BHP50 ведёт к BHP50_R1. Порядок ниже указывает отправку запросов. Реальные входы перечислены отдельно для каждого. Решения по крылу пока нет.

## BHP48 · Короткий ромб

Укоротить переднюю половину внешней пластины до линии переплёта. Сохранить продольный характер родного крыла, вырез перед и за узлом крепления и задний скос.

Узкое основание и скошенные кромки оставляют видны боковую нишу и оба плавника. Крыло получилось самым коротким в серии.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP48_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP48_elite.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-cdc18236-0995-4178-88df-9d276dee17c3.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-cdc18236-0995-4178-88df-9d276dee17c3.png)

1536 × 1024 · `ae2f4121f51b7d1935f17804b359f41189dd2f794937f0a3b46f709fff49b6aa`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_07\bh_pirate_BHP37_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_07/bh_pirate_BHP37_family.png) — `15322dbb14e7ce76c10b2f62a08c859e5399e9cdb9c79ee394cbf8c3364a97ea`
2. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_07\BHP37_VIEWS_R1.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_07/BHP37_VIEWS_R1.png) — `b442e48fa18b14196b47866d2f291c8efe300fd389e31fc886b6328182dda1d8`
3. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\elite\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/elite/native_flight.jpg) — `634000d5a2e631a8ce6b1b2581e8d7e3e5c2afaea69cd101ab10df55c25804d6`

Параметры вызова

```json
{
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_07/bh_pirate_BHP37_family.png",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_07/BHP37_VIEWS_R1.png",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/elite/native_flight.jpg"
  ],
  "transparent_background": false,
  "prompt": "Use case: precise-object-edit. Make a professional industrial design comparison plate of ONLY THE MIDDLE COLUMN BARRACUDA in reference 1 BHP37. Extract the exact middle fighter front and rear views. Image 2 middle column supplies side and plan. Ignore left and right columns. Image 3 is the in-game bh_elite, and its TOP view shows the real wing mounting principle to adapt. Make a single 3-view sheet for study BHP48 of this same medium Barracuda. This is a strictly localized WING ONLY replacement.\nComposition: large clean front three-quarter view on LEFT half with nose pointing lower left, slightly elevated looking down on the wings. Upper RIGHT a matching rear three-quarter showing both round nozzles, lower RIGHT a precise directly overhead TOP view nose pointing up. Three separate whole ships, no overlap, no cutoffs. Only small code BHP48 in the upper left and title BARRACUDA, no other writing. 3:2 landscape. Same cool light gray background, industrial game CGI finish, painted panels and color as image 1.\nABSOLUTE LOCK on everything about the original BHP37 MIDDLE body: compact narrow tall vertical volume, rounded three-pane dark blue glazing and silver mullions, upright blunt deep teal chin, rising silver S cheek above the dark recessed side louvers, long open gap behind chin, tall swept upper fin AND long thin forward-raked ventral fin below belly, two dark round engines ONE DIRECTLY ABOVE THE OTHER on centerline. Only one engine silhouette shows in top view. No change anywhere to these shapes, including the bottom fin. Keep ordinary gray, desaturated teal, muted periwinkle tips.\nONLY change the pair of folding horizontal plates below the side louvers, in deployed flight. Interpret the native wing in the TOP diagram in image 3. Imagine a short offset DIAMOND paddle on either side mounted on a single short rectangular pivot block each side of the fighter, at mid-length BELOW the side vent. Keep daylight between the body and the wing fore AND aft of the short support. Keep the longitudinal orientation but chop the long forward tongs SHORT. In plan the tips STOP level with the MIDDLE of the cockpit, clearly BEHIND the front of the chin. Each independent blade has a straight inner edge running parallel to the fuselage, a short tapered front ending in a blunt oblique periwinkle cut, broadest across from the mount, a broad chamfered elbow on the outside, then a clearly tapered trailing point toward the engine. A compact asymmetric kite, about 2/3 hull length by 1/3 hull length. One straight fold joint where the wing meets the dark stub and a single silver raised reinforcing plate crossing it. Slight downward cant toward outer edge. Preserve an obvious strip of air on each side of the nose. Clean mechanically credible game geometry. No wrap around the nose, no second pair, no weapons, no prongs projecting ahead of cockpit, no additional appendages. Keep both vertical fins visible."
}
```

Точный текст

```text
Use case: precise-object-edit. Make a professional industrial design comparison plate of ONLY THE MIDDLE COLUMN BARRACUDA in reference 1 BHP37. Extract the exact middle fighter front and rear views. Image 2 middle column supplies side and plan. Ignore left and right columns. Image 3 is the in-game bh_elite, and its TOP view shows the real wing mounting principle to adapt. Make a single 3-view sheet for study BHP48 of this same medium Barracuda. This is a strictly localized WING ONLY replacement.
Composition: large clean front three-quarter view on LEFT half with nose pointing lower left, slightly elevated looking down on the wings. Upper RIGHT a matching rear three-quarter showing both round nozzles, lower RIGHT a precise directly overhead TOP view nose pointing up. Three separate whole ships, no overlap, no cutoffs. Only small code BHP48 in the upper left and title BARRACUDA, no other writing. 3:2 landscape. Same cool light gray background, industrial game CGI finish, painted panels and color as image 1.
ABSOLUTE LOCK on everything about the original BHP37 MIDDLE body: compact narrow tall vertical volume, rounded three-pane dark blue glazing and silver mullions, upright blunt deep teal chin, rising silver S cheek above the dark recessed side louvers, long open gap behind chin, tall swept upper fin AND long thin forward-raked ventral fin below belly, two dark round engines ONE DIRECTLY ABOVE THE OTHER on centerline. Only one engine silhouette shows in top view. No change anywhere to these shapes, including the bottom fin. Keep ordinary gray, desaturated teal, muted periwinkle tips.
ONLY change the pair of folding horizontal plates below the side louvers, in deployed flight. Interpret the native wing in the TOP diagram in image 3. Imagine a short offset DIAMOND paddle on either side mounted on a single short rectangular pivot block each side of the fighter, at mid-length BELOW the side vent. Keep daylight between the body and the wing fore AND aft of the short support. Keep the longitudinal orientation but chop the long forward tongs SHORT. In plan the tips STOP level with the MIDDLE of the cockpit, clearly BEHIND the front of the chin. Each independent blade has a straight inner edge running parallel to the fuselage, a short tapered front ending in a blunt oblique periwinkle cut, broadest across from the mount, a broad chamfered elbow on the outside, then a clearly tapered trailing point toward the engine. A compact asymmetric kite, about 2/3 hull length by 1/3 hull length. One straight fold joint where the wing meets the dark stub and a single silver raised reinforcing plate crossing it. Slight downward cant toward outer edge. Preserve an obvious strip of air on each side of the nose. Clean mechanically credible game geometry. No wrap around the nose, no second pair, no weapons, no prongs projecting ahead of cockpit, no additional appendages. Keep both vertical fins visible.
```

## BHP49 · Продольное крыло

Вернуть длинный план штатного крыла bh_elite. Переднюю часть обрезать на уровне стекла, сохранить заднее остриё и короткую опору.

Длинная внутренняя кромка параллельна борту. Передний торец заканчивается у стекла, задний угол почти доходит до сопла. Ближе всего к штатной Barracuda.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP49_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP49_elite.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-c28d5d0b-4b90-4822-9877-366f1de85455.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-c28d5d0b-4b90-4822-9877-366f1de85455.png)

1536 × 1024 · `c11ee1f6e9d0479e0d47bf973753c198ceedb6eea19993f8506a8e547aeb4210`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP48_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP48_elite.png) — `ae2f4121f51b7d1935f17804b359f41189dd2f794937f0a3b46f709fff49b6aa`
2. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\elite\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/elite/native_flight.jpg) — `634000d5a2e631a8ce6b1b2581e8d7e3e5c2afaea69cd101ab10df55c25804d6`

Параметры вызова

```json
{
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP48_elite.png",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/elite/native_flight.jpg"
  ],
  "transparent_background": false,
  "prompt": "Use case: precise-object-edit. Make a very local industrial design edit to the FIRST attached image of BARRACUDA. Deliver the entire landscape 3:2 sheet with the EXACT same three cameras, matching pose, scale, lighting, typography and background: hero front 3/4 at left, rear 3/4 at upper right, actual vertical overhead TOP with nose up at lower right. Keep all silhouettes fully on the sheet with margins; shrink all three views a little only if necessary to do so. Maintain the exact same BHP37 Barracuda central ship from the first image, as if swapping ONLY the removable horizontal wing pieces at their silver root brackets, on both sides in all views. The entire tall rounded body is locked: identical shape and position of silver framed three dark blue cockpit windows, vertical deep teal short chin, silver S-shaped cheek over dark horizontal louvers, top fin, separate forward-slanted slim ventral blade with open gap behind chin, twin round dark engines stacked one above the other, pale steel panelling with light patina and cool muted green and lavender markings. Real 2003 Freelancer look like the supplied art. Maintain a single short rectangular block per side immediately below the side louver, gap both fore and aft of the block. New wing pivots on the same longitudinal hinge with simple silver cover. Exactly one thick tapered folding plate per side, slightly canted down toward outer edge in flight. No other appendages, no winglets, no wraparound parts on face, no weapons, no illustrations of animals, no blueprints, no added text.\nChange the small number \"BHP48\" to \"BHP49\", keep \"BARRACUDA\". The SECOND reference shows the original in-game ship. Look at its TOP outline of the two detached long wings. Use their distinctive long fore-aft shape directly, but trim their front ends to stop just behind the tip of the nose.\nREPLACE both little triangular paddles with much LONGER longitudinal blades. Imagine a pair of solid parallel flanking blades, almost the full length of the fuselage. This is the long-chord option. On the TOP image the old little paddles were less than half the ship length and now each wing should be over twice as LONG from front to back; span stays about the same. Draw a long straight inner edge parallel to the centerline running from next to cockpit glass all the way to almost the engine plane. One obvious long open slit between body and plate except at the existing stub. The front ends are chisel cut and chunky with a lilac trapezoid on each, reaching level with front third of the canopy but never past the nose. Outer edge widens gradually from there into a raised faceted angular knuckle slightly aft of hinge, then cuts diagonally sharply back IN towards engine and ends in a slender swept rear corner pointing directly astern. A long dark teal facet along the outside edge. Individual surfaced panels on the wide part. In the large perspective clearly see the length of these long blades extending toward the viewer both sides of the cockpit, bracketing the shoulder with air in between. Do NOT keep the tiny wings of the template. The same geometry in all three views takes priority over decorative detail."
}
```

Точный текст

```text
Use case: precise-object-edit. Make a very local industrial design edit to the FIRST attached image of BARRACUDA. Deliver the entire landscape 3:2 sheet with the EXACT same three cameras, matching pose, scale, lighting, typography and background: hero front 3/4 at left, rear 3/4 at upper right, actual vertical overhead TOP with nose up at lower right. Keep all silhouettes fully on the sheet with margins; shrink all three views a little only if necessary to do so. Maintain the exact same BHP37 Barracuda central ship from the first image, as if swapping ONLY the removable horizontal wing pieces at their silver root brackets, on both sides in all views. The entire tall rounded body is locked: identical shape and position of silver framed three dark blue cockpit windows, vertical deep teal short chin, silver S-shaped cheek over dark horizontal louvers, top fin, separate forward-slanted slim ventral blade with open gap behind chin, twin round dark engines stacked one above the other, pale steel panelling with light patina and cool muted green and lavender markings. Real 2003 Freelancer look like the supplied art. Maintain a single short rectangular block per side immediately below the side louver, gap both fore and aft of the block. New wing pivots on the same longitudinal hinge with simple silver cover. Exactly one thick tapered folding plate per side, slightly canted down toward outer edge in flight. No other appendages, no winglets, no wraparound parts on face, no weapons, no illustrations of animals, no blueprints, no added text.
Change the small number "BHP48" to "BHP49", keep "BARRACUDA". The SECOND reference shows the original in-game ship. Look at its TOP outline of the two detached long wings. Use their distinctive long fore-aft shape directly, but trim their front ends to stop just behind the tip of the nose.
REPLACE both little triangular paddles with much LONGER longitudinal blades. Imagine a pair of solid parallel flanking blades, almost the full length of the fuselage. This is the long-chord option. On the TOP image the old little paddles were less than half the ship length and now each wing should be over twice as LONG from front to back; span stays about the same. Draw a long straight inner edge parallel to the centerline running from next to cockpit glass all the way to almost the engine plane. One obvious long open slit between body and plate except at the existing stub. The front ends are chisel cut and chunky with a lilac trapezoid on each, reaching level with front third of the canopy but never past the nose. Outer edge widens gradually from there into a raised faceted angular knuckle slightly aft of hinge, then cuts diagonally sharply back IN towards engine and ends in a slender swept rear corner pointing directly astern. A long dark teal facet along the outside edge. Individual surfaced panels on the wide part. In the large perspective clearly see the length of these long blades extending toward the viewer both sides of the cockpit, bracketing the shoulder with air in between. Do NOT keep the tiny wings of the template. The same geometry in all three views takes priority over decorative detail.
```

## BHP50 · Смещение к корме

Сохранить корневую часть штатной консоли, вынести широкий излом назад и наружу, сделать срезанную законцовку и свободный нос.

Первая попытка. Опора оказалась над нишей, на ближнем крыле в перспективе появилась дополнительная ветка. Ракурсы расходятся. Для сравнения использовать BHP50_R1.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP50_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP50_elite.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-d6b63c4f-bbf3-4aba-a188-f6ec384ec923.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-d6b63c4f-bbf3-4aba-a188-f6ec384ec923.png)

1536 × 1024 · `58520a364214544fe70b850524b96120e1cc03b95bbf5c480f62b68230c1b5f7`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP48_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP48_elite.png) — `ae2f4121f51b7d1935f17804b359f41189dd2f794937f0a3b46f709fff49b6aa`
2. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\elite\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/elite/native_flight.jpg) — `634000d5a2e631a8ce6b1b2581e8d7e3e5c2afaea69cd101ab10df55c25804d6`

Параметры вызова

```json
{
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP48_elite.png",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/elite/native_flight.jpg"
  ],
  "transparent_background": false,
  "prompt": "Use case: precise-object-edit. Make a very local industrial design edit to the FIRST attached image of BARRACUDA. Deliver the entire landscape 3:2 sheet with the EXACT same three cameras, matching pose, scale, lighting, typography and background: hero front 3/4 at left, rear 3/4 at upper right, actual vertical overhead TOP with nose up at lower right. Keep all silhouettes fully on the sheet with margins; shrink all three views a little only if necessary to do so. Maintain the exact same BHP37 Barracuda central ship from the first image, as if swapping ONLY the removable horizontal wing pieces at their silver root brackets, on both sides in all views. The entire tall rounded body is locked: identical shape and position of silver framed three dark blue cockpit windows, vertical deep teal short chin, silver S-shaped cheek over dark horizontal louvers, top fin, separate forward-slanted slim ventral blade with open gap behind chin, twin round dark engines stacked one above the other, pale steel panelling with light patina and cool muted green and lavender markings. Real 2003 Freelancer look like the supplied art. Maintain a single short rectangular block per side immediately below the side louver, gap both fore and aft of the block. New wing pivots on the same longitudinal hinge with simple silver cover. Exactly one thick tapered folding plate per side, slightly canted down toward outer edge in flight. No other appendages, no winglets, no wraparound parts on face, no weapons, no illustrations of animals, no blueprints, no added text.\nChange the small number \"BHP48\" to \"BHP50\", keep \"BARRACUDA\". The second sheet is reference for the root and construction of the game wings only. Take the original flanking plates seen in its TOP view and move the mass AFT and OUT, opening the whole forward half of the fuselage.\nNEW geometry on the first sheet: a much bolder, backwards swept, broad shoulder wing on each side. In plan like a mirrored pair of thick machined SHORT CRANKED SCIMITAR BLADES pointing DIAGONALLY BACK AND OUT to the sides of the exhausts. Keep it angular, practical and compact with no curves. Each is ONE solid unbroken wing. A broad strong straight leading shoulder starts beside the BACK EDGE OF COCKPIT high in the top view. Almost perpendicular for the first third of the span, then one decisive change of direction and a long 50-degree diagonal leading edge sweeping backwards and OUTWARDS, ending in a thick flat cut-off lavender tip level with the exhaust. Give the trailing edge a distinct large angular concave step behind the elbow so the outer half sits noticeably further back than the root. Entire trailing corners reach the level of the exhausts at the OUTERMOST edge of wings. This sweep towards tail is crucial in ALL THREE views. The overhead view should read a firm, swept open V with the central body sticking well out in front and aft tips visibly separated from both sides of engine. Keep a wide open gap inboard on either side of the engines. Overall tip-to-tip span about 1.18 times body length, each wing thicker silver across the root with a single wide dark teal rear facet. No narrow forward spikes. No little triangles from template remaining. The cockpit and deep chin remain completely free. Keep the calm large painted metal panels of the template."
}
```

Точный текст

```text
Use case: precise-object-edit. Make a very local industrial design edit to the FIRST attached image of BARRACUDA. Deliver the entire landscape 3:2 sheet with the EXACT same three cameras, matching pose, scale, lighting, typography and background: hero front 3/4 at left, rear 3/4 at upper right, actual vertical overhead TOP with nose up at lower right. Keep all silhouettes fully on the sheet with margins; shrink all three views a little only if necessary to do so. Maintain the exact same BHP37 Barracuda central ship from the first image, as if swapping ONLY the removable horizontal wing pieces at their silver root brackets, on both sides in all views. The entire tall rounded body is locked: identical shape and position of silver framed three dark blue cockpit windows, vertical deep teal short chin, silver S-shaped cheek over dark horizontal louvers, top fin, separate forward-slanted slim ventral blade with open gap behind chin, twin round dark engines stacked one above the other, pale steel panelling with light patina and cool muted green and lavender markings. Real 2003 Freelancer look like the supplied art. Maintain a single short rectangular block per side immediately below the side louver, gap both fore and aft of the block. New wing pivots on the same longitudinal hinge with simple silver cover. Exactly one thick tapered folding plate per side, slightly canted down toward outer edge in flight. No other appendages, no winglets, no wraparound parts on face, no weapons, no illustrations of animals, no blueprints, no added text.
Change the small number "BHP48" to "BHP50", keep "BARRACUDA". The second sheet is reference for the root and construction of the game wings only. Take the original flanking plates seen in its TOP view and move the mass AFT and OUT, opening the whole forward half of the fuselage.
NEW geometry on the first sheet: a much bolder, backwards swept, broad shoulder wing on each side. In plan like a mirrored pair of thick machined SHORT CRANKED SCIMITAR BLADES pointing DIAGONALLY BACK AND OUT to the sides of the exhausts. Keep it angular, practical and compact with no curves. Each is ONE solid unbroken wing. A broad strong straight leading shoulder starts beside the BACK EDGE OF COCKPIT high in the top view. Almost perpendicular for the first third of the span, then one decisive change of direction and a long 50-degree diagonal leading edge sweeping backwards and OUTWARDS, ending in a thick flat cut-off lavender tip level with the exhaust. Give the trailing edge a distinct large angular concave step behind the elbow so the outer half sits noticeably further back than the root. Entire trailing corners reach the level of the exhausts at the OUTERMOST edge of wings. This sweep towards tail is crucial in ALL THREE views. The overhead view should read a firm, swept open V with the central body sticking well out in front and aft tips visibly separated from both sides of engine. Keep a wide open gap inboard on either side of the engines. Overall tip-to-tip span about 1.18 times body length, each wing thicker silver across the root with a single wide dark teal rear facet. No narrow forward spikes. No little triangles from template remaining. The cockpit and deep chin remain completely free. Keep the calm large painted metal panels of the template.
```

## BHP50_R1 · Широкая консоль у кормы

Повтор от продольной консоли с тем же низким креплением. Убрать огибание, перенести широкий участок к корме и срезать остриё.

Широкая треугольная плоскость со срезанной законцовкой. Площадь смещена к двигателям. Опора снова под нишей, зазор вдоль борта на плане минимальный.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP50_R1_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP50_R1_elite.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-c5f8bb20-03ca-44dc-aca6-b1cd3aaa6b72.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-c5f8bb20-03ca-44dc-aca6-b1cd3aaa6b72.png)

1536 × 1024 · `4f6dd179f37bdf99531840624b0ef9e1b102c336452e5f1eac6d4098ae9ab642`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP49_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP49_elite.png) — `c11ee1f6e9d0479e0d47bf973753c198ceedb6eea19993f8506a8e547aeb4210`

Параметры вызова

```json
{
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP49_elite.png"
  ],
  "transparent_background": false,
  "prompt": "Precise object edit: an incremental wing swap only, for the supplied BARRACUDA industrial design sheet. Reproduce this landscape design sheet precisely, as if the ship, studio lighting, paint and three cameras were frozen. Keep the same front three quarter at left, rear three quarter upper right and exact top view nose UP at lower right. Same polished game art, pale steel panels, subdued cool colors. Only change the shape of the two flat horizontal plates that are bolted to a short block below the horizontal side grille on each side. Same shape in all three views. One uninterrupted solid panel on the left, its exact mirror on the right, no other parts. Preserve the existing small rectangular silver hinge cover in its exact current location and height UNDER the grille. Leave a slim visible air gap between fuselage and wing on either side of the attachment. Absolutely no changes to any other geometry, keep the exact face, cockpit glazing and frames, cool gray S-shaped side fairing above dark side grille, lower green chin, upper tail, long narrow isolated ventral fin and two vertically stacked exhausts exactly intact. Keep each whole view in frame, do not overlap. No other objects, no added text, no slots or split wings, no wrapping the nose, no new details.\nChange small code BHP49 to \"BHP50\" and keep BARRACUDA. The desired alternative is a much broader swept trapezoid, low and powerful. Basically take the existing single flat plate, trim off almost the entire narrow front half, give all that area to the back half, widen it considerably outwards and pull the outer corner BACK to the exhaust. Think thick swept delta wings with squared-off tips. A single convex solid simple four-sided wing. In the lower right top view the inner edge of each new trapezoid runs fore-aft parallel to hull from midway behind the windshield to the beginning of engine ring. The long leading edge angles out and BACK at 45 degrees from just forward of the hinge, straight to a short blunt squared lavender outer tip positioned WAY AFT beside the exhaust ring. The trailing edge is one nearly straight crosswise line, all the area from the broad root to outer tip is opaque and filled in with pale armor plating. NO hooks, curves, voids, cutouts, spikes or extra extensions. Make the total span of both wings including fuselage about equal to body length. In the large view leave the whole of the forward half of the fuselage exposed. Paint a single broad green beveled facet down the length of the leading edge and a lavender trapezoid at the outer tip. Wing stays at its current low level under the side louvers behind the cockpit."
}
```

Точный текст

```text
Precise object edit: an incremental wing swap only, for the supplied BARRACUDA industrial design sheet. Reproduce this landscape design sheet precisely, as if the ship, studio lighting, paint and three cameras were frozen. Keep the same front three quarter at left, rear three quarter upper right and exact top view nose UP at lower right. Same polished game art, pale steel panels, subdued cool colors. Only change the shape of the two flat horizontal plates that are bolted to a short block below the horizontal side grille on each side. Same shape in all three views. One uninterrupted solid panel on the left, its exact mirror on the right, no other parts. Preserve the existing small rectangular silver hinge cover in its exact current location and height UNDER the grille. Leave a slim visible air gap between fuselage and wing on either side of the attachment. Absolutely no changes to any other geometry, keep the exact face, cockpit glazing and frames, cool gray S-shaped side fairing above dark side grille, lower green chin, upper tail, long narrow isolated ventral fin and two vertically stacked exhausts exactly intact. Keep each whole view in frame, do not overlap. No other objects, no added text, no slots or split wings, no wrapping the nose, no new details.
Change small code BHP49 to "BHP50" and keep BARRACUDA. The desired alternative is a much broader swept trapezoid, low and powerful. Basically take the existing single flat plate, trim off almost the entire narrow front half, give all that area to the back half, widen it considerably outwards and pull the outer corner BACK to the exhaust. Think thick swept delta wings with squared-off tips. A single convex solid simple four-sided wing. In the lower right top view the inner edge of each new trapezoid runs fore-aft parallel to hull from midway behind the windshield to the beginning of engine ring. The long leading edge angles out and BACK at 45 degrees from just forward of the hinge, straight to a short blunt squared lavender outer tip positioned WAY AFT beside the exhaust ring. The trailing edge is one nearly straight crosswise line, all the area from the broad root to outer tip is opaque and filled in with pale armor plating. NO hooks, curves, voids, cutouts, spikes or extra extensions. Make the total span of both wings including fuselage about equal to body length. In the large view leave the whole of the forward half of the fuselage exposed. Paint a single broad green beveled facet down the length of the leading edge and a lavender trapezoid at the outer tip. Wing stays at its current low level under the side louvers behind the cockpit.
```

## BHP51 · Гранёная боковая пластина

Средняя длина штатного крыла. Снять оба узких конца, расширить наружное плечо и выдать ему явный толщинный профиль.

Короткие широкие торцы, выраженная зелёная грань по внешней кромке. Крыло вдоль борта выглядит толще. На виде сзади передняя и задняя фаски похожи, их ориентацию при сборке брать с плана.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP51_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP51_elite.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-57f30632-7c5d-49b8-9b82-6afa7da32f53.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-57f30632-7c5d-49b8-9b82-6afa7da32f53.png)

1536 × 1024 · `4434466a8168c549077328964313e15ba31b5ed15cea24ca7867428b8f0c0fb3`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_13\bh_pirate_BHP49_elite.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP49_elite.png) — `c11ee1f6e9d0479e0d47bf973753c198ceedb6eea19993f8506a8e547aeb4210`

Параметры вызова

```json
{
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_13/bh_pirate_BHP49_elite.png"
  ],
  "transparent_background": false,
  "prompt": "Precise object edit: an incremental wing swap only, for the supplied BARRACUDA industrial design sheet. Reproduce this landscape design sheet precisely, as if the ship, studio lighting, paint and three cameras were frozen. Keep the same front three quarter at left, rear three quarter upper right and exact top view nose UP at lower right. Same polished game art, pale steel panels, subdued cool colors. Only change the shape of the two flat horizontal plates that are bolted to a short block below the horizontal side grille on each side. Same shape in all three views. One uninterrupted solid panel on the left, its exact mirror on the right, no other parts. Preserve the existing small rectangular silver hinge cover in its exact current location and height UNDER the grille. Leave a slim visible air gap between fuselage and wing on either side of the attachment. Absolutely no changes to any other geometry, keep the exact face, cockpit glazing and frames, cool gray S-shaped side fairing above dark side grille, lower green chin, upper tail, long narrow isolated ventral fin and two vertically stacked exhausts exactly intact. Keep each whole view in frame, do not overlap. No other objects, no added text, no slots or split wings, no wrapping the nose, no new details.\nReplace label BHP49 with \"BHP51\" and keep BARRACUDA. Go for solid, machined, chamfered and sturdy, like a race-built variant of the original parts. Shorten both ends and thicken the middle. Turn each long pointed wing into a wider faceted hexagonal flipper: a broad shield-like plate with a long flat outer side parallel to the fuselage, angular corners, and a pronounced change in surface angle along the length of the plate. Shorten the existing leading end to start at the REAR edge of cockpit glass, and give it a wide square cut-off nose. Shorten the rear point to finish well before the nozzles, cut off clean along a long diagonal. The inboard edge of the plate still runs straight parallel to the fuselage almost two thirds its length. Halfway along the wing build up ONE broad bevel like a folded sheet of metal dropping down toward the outside. The outermost third of each plate angles down at 30 degrees from horizontal along a straight longitudinal crease, as a thick muted green side plane with a solitary wide periwinkle front chamfer. The lilac front and long teal outboard facet must be very readable in the big view. Strong visible thickness at the straight outer rim. It remains ONE rigid folding surface each side. No separate winglets. Keep the wing footprint like a pair of hexagonal shoulder plates low against the midsection, with the original short mounting block exposed beneath the dark horizontal grille. Total tip-to-tip span across both wings and body is 80 percent of hull length."
}
```

Точный текст

```text
Precise object edit: an incremental wing swap only, for the supplied BARRACUDA industrial design sheet. Reproduce this landscape design sheet precisely, as if the ship, studio lighting, paint and three cameras were frozen. Keep the same front three quarter at left, rear three quarter upper right and exact top view nose UP at lower right. Same polished game art, pale steel panels, subdued cool colors. Only change the shape of the two flat horizontal plates that are bolted to a short block below the horizontal side grille on each side. Same shape in all three views. One uninterrupted solid panel on the left, its exact mirror on the right, no other parts. Preserve the existing small rectangular silver hinge cover in its exact current location and height UNDER the grille. Leave a slim visible air gap between fuselage and wing on either side of the attachment. Absolutely no changes to any other geometry, keep the exact face, cockpit glazing and frames, cool gray S-shaped side fairing above dark side grille, lower green chin, upper tail, long narrow isolated ventral fin and two vertically stacked exhausts exactly intact. Keep each whole view in frame, do not overlap. No other objects, no added text, no slots or split wings, no wrapping the nose, no new details.
Replace label BHP49 with "BHP51" and keep BARRACUDA. Go for solid, machined, chamfered and sturdy, like a race-built variant of the original parts. Shorten both ends and thicken the middle. Turn each long pointed wing into a wider faceted hexagonal flipper: a broad shield-like plate with a long flat outer side parallel to the fuselage, angular corners, and a pronounced change in surface angle along the length of the plate. Shorten the existing leading end to start at the REAR edge of cockpit glass, and give it a wide square cut-off nose. Shorten the rear point to finish well before the nozzles, cut off clean along a long diagonal. The inboard edge of the plate still runs straight parallel to the fuselage almost two thirds its length. Halfway along the wing build up ONE broad bevel like a folded sheet of metal dropping down toward the outside. The outermost third of each plate angles down at 30 degrees from horizontal along a straight longitudinal crease, as a thick muted green side plane with a solitary wide periwinkle front chamfer. The lilac front and long teal outboard facet must be very readable in the big view. Strong visible thickness at the straight outer rim. It remains ONE rigid folding surface each side. No separate winglets. Keep the wing footprint like a pair of hexagonal shoulder plates low against the midsection, with the original short mounting block exposed beneath the dark horizontal grille. Total tip-to-tip span across both wings and body is 80 percent of hull length.
```
