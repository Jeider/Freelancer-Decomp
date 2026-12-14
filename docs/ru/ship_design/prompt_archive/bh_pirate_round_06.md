# BHP35 и BHP36 · две компоновки для семейства BH · точные запросы

**Итог 12 декабря.** Оба варианта отклонены. Следующая проба — [D:\work\Freelancer-Decomp\docs\ru\ship_design\prompt_archive\bh_pirate_round_07.md](D:/work/Freelancer-Decomp/docs/ru/ship_design/prompt_archive/bh_pirate_round_07.md)

## Состояние при создании листов

12 декабря 2026. Встроенный image_gen.imagegen. Пять вызовов, две концепции, две правки и общий профиль. Оба новых варианта ожидают решения. Размер, качество и seed отдельными параметрами не задавались. Все PNG скопированы без дополнительной обработки.

> совсем не то вышло. какая-то страшная модель. я бы наоборот может даже сделал бы корабли маштсабнее и поменял какую-нибудь базовую идею дизайна. а не просто "тоже самое только детальней". в общем что-то не то. то есть это должно вписывать в стиль игры, но быть более мощным. основную идею вертикальоного корпуса сохранить. остальное обдумать

Только исходное остекление с рамой и фрагменты рабочего BHF20. Сохраняем вертикальную компоновку и обычную гамму li_playerships. BHP33 и BHP34 отклонены.

- Галерея — [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\index.html](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/index.html)
- Журнал — [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\README.md](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/README.md)
- Фактические записи — [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\prompts.json](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/prompts.json)

## Основание

- [D:\Games\FL_MOD\DATA\ships\bounty_hunter\bh_fighter\bh_fighter.cmp](D:/Games/FL_MOD/DATA/ships/bounty_hunter/bh_fighter/bh_fighter.cmp) — `66322940bd7ec0c2eaf68ff015de5a22b2d79964419fa21770a63e780b3ecb07`
- [D:\Games\FL_MOD\DATA\ships\bounty_hunter\bh_elite\bh_elite.cmp](D:/Games/FL_MOD/DATA/ships/bounty_hunter/bh_elite/bh_elite.cmp) — `3976a10e59e6a3f639c5bb69ac0e0e0eaaa3abee6f87f633ab7c70023a4b4172`
- [D:\Games\FL_MOD\DATA\ships\bounty_hunter\bh_vheavy_fighter\bh_vheavy_fighter.cmp](D:/Games/FL_MOD/DATA/ships/bounty_hunter/bh_vheavy_fighter/bh_vheavy_fighter.cmp) — `ed49882aa2968823b3cfc3e5dada898bfae891642759087a342b5b25fdd3fe47`
- [D:\Games\FL_MOD\DATA\ships\liberty\li_playerships.mat](D:/Games/FL_MOD/DATA/ships/liberty/li_playerships.mat) — `3977b98d4f55ccb9625fe0e8d3bf3b90d0609b3ec968277cff895c69631deeb8`

## BHP35 · Два яруса

Кабина в передней части узкой перемычки. Выше и ниже неё два крупных объёма с разной длиной кормы. У старших машин в каждом ярусе свой двигатель, на поясе между ними сидят короткие широкие крылья.

В rear 3/4 у Hammerhead второе сопло оказалось на уровне крыла, а ниже осталась пустая мотогондола. Требуется вернуть сопло вниз и уточнить масштаб служебных ниш на бортах.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\bh_pirate_BHP35_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP35_family.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-10499e0c-da33-436e-aa06-08e70ca84c7a.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-10499e0c-da33-436e-aa06-08e70ca84c7a.png)

1536 × 1024 · `6b3fde07d1b82d93bf2303120ea70fc5669f283fd915530aca56258eda4ad7be`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\references\glazing_only\native_glazing_frame.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg) — `845ebd407a9f878772d7f534a5cc39aa5c32a9ebf8c6381909e3da49180b6998`
2. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\freighter\prototypes\bhf20_05\flank.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_05/flank.jpg) — `f28b79005e2e5eca6cc244a375419b149ea2e70079d4510cbcf1162450e8cb07`
3. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\freighter\prototypes\bhf20_cmp_02\low_aft.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_cmp_02/low_aft.jpg) — `04ffbb37dd49be50e298560f27858005cf120589e04ffe345cf5c4bda6bb0756`

Параметры вызова

```json
{
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_05/flank.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_cmp_02/low_aft.jpg"
  ],
  "transparent_background": false,
  "prompt": "Use case: stylized-concept. Design a genuinely new fleet of three related Bounty Hunter personal spacecraft in the industrial art direction of Freelancer (early 2000s). Give them gravity, physical power and grace like a heavy deep-sea predator. One bold change in construction: a tall DOUBLE-DECK fuselage with the pilot slotted into its forward waist. Sketch the big shapes first. This must look impressive even as a black silhouette.\nRef 1 is the only locked geometry. Keep this exact small dark-blue shield windscreen with two near-round side panes and thin pewter frame, unchanged physical size on each ship. Ref 2 is a close-up only for the Liberty li_playerships material, rolled shoulder edge and a fine dark sunken service strip; ref 3 only for the color of graphite exhaust bells, chamfered sockets and Liberty plating. Invent the entire silhouette.\nBuild a LARGE SOLID UPRIGHT axe-head of a spacecraft, flattened from side to side. The body itself, before fins, is tall and substantial. A small protruding blunt cockpit at the middle of the forward edge like an observation blister on a ship's prow; leave it proud of the front with clear view upward. Above and behind it a strong swept-back rounded shoulder rises in a single powerful curve into a heavy high nacelle and clipped low crest. Below the cabin a deep massive armored keel runs down and BACK, curls into a second shorter horizontal nacelle. Cut a deep, clean horizontal notch into the stern BETWEEN the upper and lower masses. A flowing pewter bevel traces the side of each mass. A narrow, dark, recessed band through the waist gives the two layers a strong graphic separation. No thin pole stuck above or below a little pod. No straight prongs, no hanging beak. Entire hull sculpted as one tall streamlined machine with great sweeping lines and broad faceted planes, softly rounded where planes turn into the nose. Keep its cockpit SMALL, about one sixth of the ship's height, like a pilot on a much bigger machine.\nDesign a clear class progression. Left \"PIRANHA\", compact muscular wingless interceptor, one large circular engine high aft, lower deck a deep wedge flowing into a swept integral skeg. Center \"BARRACUDA\", deeper full-size twin-level ship with TWO big clearly separated centerline nozzles one ABOVE the other. From the WAIST extend two SHORT broad folded-edge swept-BACK trapezoid wings. Right \"HAMMERHEAD\", imposing largest flagship fighter, massive stepped raised engine cowls, two stacked centerline exhausts, broad wings with powerful shoulder blocks and a distinctive angular bite in each trailing edge. Broad upper and lower fins grow out of the nacelles with a forward lip at their ends. Make the three ships grow around one unchanged pilot glass. Keep all vertical. No airplanes or cargo boxes.\nAuthentic textured early 3D space sim concept painting. Carefully lit large quiet planes with a readable cool petrol-green main surface, pale silver-white wrapping edges and dull blue-violet secondary panels, thin black inset lines, sparse very small hatches and etched atlas details for scale. Crisp oblique rim light, realistic occlusion in recesses. No guns or loadout, no pipes, no exposed trusses, no monsters, no eyes or teeth, no bright pirate paint. Confident clean production design.\nLandscape 3:2 high-quality presentation on a uniform light warm-grey studio backdrop. Exactly three columns. Upper ~60%: THREE LARGE COMPLETE front 3/4 hero views, same camera slightly above cockpit level, noses towards viewer left so one whole flank and the vertical architecture show. Lower ~40%: THREE corresponding complete smaller REAR 3/4 views to reveal each silhouette and engine count from behind. No cropping. All craft in flight, no environment. Tiny sheet number \"BHP35\", three small elegant column headings as given. No other text."
}
```

Точный текст

```text
Use case: stylized-concept. Design a genuinely new fleet of three related Bounty Hunter personal spacecraft in the industrial art direction of Freelancer (early 2000s). Give them gravity, physical power and grace like a heavy deep-sea predator. One bold change in construction: a tall DOUBLE-DECK fuselage with the pilot slotted into its forward waist. Sketch the big shapes first. This must look impressive even as a black silhouette.
Ref 1 is the only locked geometry. Keep this exact small dark-blue shield windscreen with two near-round side panes and thin pewter frame, unchanged physical size on each ship. Ref 2 is a close-up only for the Liberty li_playerships material, rolled shoulder edge and a fine dark sunken service strip; ref 3 only for the color of graphite exhaust bells, chamfered sockets and Liberty plating. Invent the entire silhouette.
Build a LARGE SOLID UPRIGHT axe-head of a spacecraft, flattened from side to side. The body itself, before fins, is tall and substantial. A small protruding blunt cockpit at the middle of the forward edge like an observation blister on a ship's prow; leave it proud of the front with clear view upward. Above and behind it a strong swept-back rounded shoulder rises in a single powerful curve into a heavy high nacelle and clipped low crest. Below the cabin a deep massive armored keel runs down and BACK, curls into a second shorter horizontal nacelle. Cut a deep, clean horizontal notch into the stern BETWEEN the upper and lower masses. A flowing pewter bevel traces the side of each mass. A narrow, dark, recessed band through the waist gives the two layers a strong graphic separation. No thin pole stuck above or below a little pod. No straight prongs, no hanging beak. Entire hull sculpted as one tall streamlined machine with great sweeping lines and broad faceted planes, softly rounded where planes turn into the nose. Keep its cockpit SMALL, about one sixth of the ship's height, like a pilot on a much bigger machine.
Design a clear class progression. Left "PIRANHA", compact muscular wingless interceptor, one large circular engine high aft, lower deck a deep wedge flowing into a swept integral skeg. Center "BARRACUDA", deeper full-size twin-level ship with TWO big clearly separated centerline nozzles one ABOVE the other. From the WAIST extend two SHORT broad folded-edge swept-BACK trapezoid wings. Right "HAMMERHEAD", imposing largest flagship fighter, massive stepped raised engine cowls, two stacked centerline exhausts, broad wings with powerful shoulder blocks and a distinctive angular bite in each trailing edge. Broad upper and lower fins grow out of the nacelles with a forward lip at their ends. Make the three ships grow around one unchanged pilot glass. Keep all vertical. No airplanes or cargo boxes.
Authentic textured early 3D space sim concept painting. Carefully lit large quiet planes with a readable cool petrol-green main surface, pale silver-white wrapping edges and dull blue-violet secondary panels, thin black inset lines, sparse very small hatches and etched atlas details for scale. Crisp oblique rim light, realistic occlusion in recesses. No guns or loadout, no pipes, no exposed trusses, no monsters, no eyes or teeth, no bright pirate paint. Confident clean production design.
Landscape 3:2 high-quality presentation on a uniform light warm-grey studio backdrop. Exactly three columns. Upper ~60%: THREE LARGE COMPLETE front 3/4 hero views, same camera slightly above cockpit level, noses towards viewer left so one whole flank and the vertical architecture show. Lower ~40%: THREE corresponding complete smaller REAR 3/4 views to reveal each silhouette and engine count from behind. No cropping. All craft in flight, no environment. Tiny sheet number "BHP35", three small elegant column headings as given. No other text.
```

## BHP36 · Высокие плечи

Узкий высокий корпус подвешен между мощными боковыми плечами. У старших машин двигатели стоят в плечах по сторонам от кабины. От наружных кромок спускаются короткие консоли.

У Hammerhead круглые сопла показаны с обеих сторон. Нужна другая передняя поверхность плеч и более развёрнутый ракурс для чтения глубины корпуса.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\bh_pirate_BHP36_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP36_family.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-7d6545ea-0780-4cb4-a2ab-e4579f83edbf.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7d6545ea-0780-4cb4-a2ab-e4579f83edbf.png)

1536 × 1024 · `4ba99b3d150e3fd3df285756d9f10a580f56e5731a19716bae4c303cdc7e4e12`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\references\glazing_only\native_glazing_frame.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg) — `845ebd407a9f878772d7f534a5cc39aa5c32a9ebf8c6381909e3da49180b6998`
2. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\freighter\prototypes\bhf20_05\rear.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_05/rear.jpg) — `6c458d3c7f9390b046ab405a347dfbc1f2ffcb94bad240ae3d3dc9f4102c524a`
3. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\freighter\prototypes\bhf20_cmp_02\quarter.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_cmp_02/quarter.jpg) — `36ca467095ccdee07e1a366913da1e4cf053859ce26e3bcf737ae115afdfaeb1`

Параметры вызова

```json
{
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_05/rear.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_cmp_02/quarter.jpg"
  ],
  "transparent_background": false,
  "prompt": "Use case: stylized-concept. A new alternative family of highly distinctive playable Bounty Hunter spaceships for a classic Freelancer space sim mod. Design them around this very specific big silhouette: a massive wide raised transverse shoulder with a tall, deep, lenticular vertical ship's hull hanging beneath its middle. The front silhouette reads as a strong muscular capital T. The heavy machines carry their engines in the SHOULDERS rather than down the center. A very unusual imposing fighter, powered and compact, no aircraft fuselage.\nImage 1 = fixed canopy, small rounded high-mounted blue windscreen descending to a soft central point, large circular side panes and matching slim frame. Treat as one fixed-size pilot component built into the hull. Image 2 = take inspiration from this freighter's pair of large round engine sockets, pale overhanging cowl and dark recess between them. Raise this idea to ABOVE the midline on a tall thin fighter. Image 3 = reference for exact worn blue-green, pale gray and muted periwinkle Liberty ship surfaces, interrupted bevels and panel scale only. Shape all else anew.\nHero form: right behind the small cockpit two muscular raised shoulder housings sweep outward and backward from either side, hornless and solid, like gigantic chamfered silver pauldrons with rounded outer corners. Each has a dark narrow inset under its brow. Beneath and between these hangs a deep solid body, thickest at the top third and tapering with an elegant SLANTED leading edge down to a short blunt keel. Give it strong front-to-back depth and a single beautiful concave scoop in each flank under the shoulder, exposing a darker petrol inset. A low offset step on the trailing edge of the keel. A single sturdy dorsal sail above the crest, swept BACK with a clipped end. No giant gap or spindly fin hanging underneath. Keep the vertical axis dominant even when wings are deployed. Use the same physical pilot glass on all three, growing the shell substantially around it. Glass occupies only a small fraction of the full ship. No opaque giant face or anthropomorphic imagery.\nTHREE CLASSES: Left \"PIRANHA\" smallest. A high narrow swept crescent profile with compact shoulder stubs blended into one high centerline exhaust. No wings. Center \"BARRACUDA\" broad twin shoulders with TWO large exposed circular engine nozzles SIDE BY SIDE high on the back. A short thick downturned flipper-like armored wing extends from each outer shoulder, with a straight fold line. Right \"HAMMERHEAD\" dominant, clearly larger. Powerful full-width silver shoulder beam ending in two heavy arc-sided engine nacelles, two large level rear nozzles with a distinct central trough. Outside those nacelles, broaden each wing into a two-plane downward cranked solid blade with a forward-cut broad squared tip and a slate-blue cap. A strong hooked dorsal crest and a small forward return at the bottom of the keel distinguish the Hammerhead. High broad stance, mass hangs visibly BELOW wing level. All three elegant and sturdy, no narrow spears projecting forward.\nStyle: handsome, very readable production concept paintings of buildable mid-poly game ships. Hard milled edges contrasting with rolling smooth shells. Realistic studio bounce and deep shadow at the wing roots, diffuse mottled Liberty atlas paneling, tiny engraved details in scale with a substantial vessel. Cool teal hull, oxidized pearl gray shoulders, smoked navy glass, gunmetal exhausts with black honeycomb inside. No loadout, weaponry, exposed pipes or cages, no skulls, rust paint, fins like needles, literal fish or decoration. No generic jet.\nLandscape 3:2 warm silver-grey background. Three columns. Exactly three large FRONT three-quarter portraits of the complete ships above and three matching slightly smaller REAR three-quarter portraits beneath, all in flight, all parts in frame. Camera near cockpit height and turned enough to read the vertical keel and side undercut clearly. Keep the same proportions and colors for both views of each design. Discreet type only \"BHP36\" and the three column names. No grids, diagrams or other lettering."
}
```

Точный текст

```text
Use case: stylized-concept. A new alternative family of highly distinctive playable Bounty Hunter spaceships for a classic Freelancer space sim mod. Design them around this very specific big silhouette: a massive wide raised transverse shoulder with a tall, deep, lenticular vertical ship's hull hanging beneath its middle. The front silhouette reads as a strong muscular capital T. The heavy machines carry their engines in the SHOULDERS rather than down the center. A very unusual imposing fighter, powered and compact, no aircraft fuselage.
Image 1 = fixed canopy, small rounded high-mounted blue windscreen descending to a soft central point, large circular side panes and matching slim frame. Treat as one fixed-size pilot component built into the hull. Image 2 = take inspiration from this freighter's pair of large round engine sockets, pale overhanging cowl and dark recess between them. Raise this idea to ABOVE the midline on a tall thin fighter. Image 3 = reference for exact worn blue-green, pale gray and muted periwinkle Liberty ship surfaces, interrupted bevels and panel scale only. Shape all else anew.
Hero form: right behind the small cockpit two muscular raised shoulder housings sweep outward and backward from either side, hornless and solid, like gigantic chamfered silver pauldrons with rounded outer corners. Each has a dark narrow inset under its brow. Beneath and between these hangs a deep solid body, thickest at the top third and tapering with an elegant SLANTED leading edge down to a short blunt keel. Give it strong front-to-back depth and a single beautiful concave scoop in each flank under the shoulder, exposing a darker petrol inset. A low offset step on the trailing edge of the keel. A single sturdy dorsal sail above the crest, swept BACK with a clipped end. No giant gap or spindly fin hanging underneath. Keep the vertical axis dominant even when wings are deployed. Use the same physical pilot glass on all three, growing the shell substantially around it. Glass occupies only a small fraction of the full ship. No opaque giant face or anthropomorphic imagery.
THREE CLASSES: Left "PIRANHA" smallest. A high narrow swept crescent profile with compact shoulder stubs blended into one high centerline exhaust. No wings. Center "BARRACUDA" broad twin shoulders with TWO large exposed circular engine nozzles SIDE BY SIDE high on the back. A short thick downturned flipper-like armored wing extends from each outer shoulder, with a straight fold line. Right "HAMMERHEAD" dominant, clearly larger. Powerful full-width silver shoulder beam ending in two heavy arc-sided engine nacelles, two large level rear nozzles with a distinct central trough. Outside those nacelles, broaden each wing into a two-plane downward cranked solid blade with a forward-cut broad squared tip and a slate-blue cap. A strong hooked dorsal crest and a small forward return at the bottom of the keel distinguish the Hammerhead. High broad stance, mass hangs visibly BELOW wing level. All three elegant and sturdy, no narrow spears projecting forward.
Style: handsome, very readable production concept paintings of buildable mid-poly game ships. Hard milled edges contrasting with rolling smooth shells. Realistic studio bounce and deep shadow at the wing roots, diffuse mottled Liberty atlas paneling, tiny engraved details in scale with a substantial vessel. Cool teal hull, oxidized pearl gray shoulders, smoked navy glass, gunmetal exhausts with black honeycomb inside. No loadout, weaponry, exposed pipes or cages, no skulls, rust paint, fins like needles, literal fish or decoration. No generic jet.
Landscape 3:2 warm silver-grey background. Three columns. Exactly three large FRONT three-quarter portraits of the complete ships above and three matching slightly smaller REAR three-quarter portraits beneath, all in flight, all parts in frame. Camera near cockpit height and turned enough to read the vertical keel and side undercut clearly. Keep the same proportions and colors for both views of each design. Discreet type only "BHP36" and the three column names. No grids, diagrams or other lettering.
```

## BHP35_R1 · Два яруса

Кабина в передней части узкой перемычки. Выше и ниже неё два крупных объёма с разной длиной кормы. У старших машин в каждом ярусе свой двигатель, на поясе между ними сидят короткие широкие крылья.

После правки у старших двигатели в двух разных ярусах. Ниша даёт масштаб верхней дуге. В rear 3/4 у Barracuda появилась небольшая нижняя полка, которая отсутствует в основном ракурсе. Нижнюю полку считать особенностью Hammerhead. Положение остекления по высоте и обзор проверить отдельно.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\bh_pirate_BHP35_R1_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP35_R1_family.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-8b3bba90-7b66-44d6-ac49-fcd1f016a51e.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-8b3bba90-7b66-44d6-ac49-fcd1f016a51e.png)

1536 × 1024 · `f3e25977d1d638e11b7b0a00f9ac1f5e067a989457d0815e5255fe9a2584dfec`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\bh_pirate_BHP35_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP35_family.png) — `6b3fde07d1b82d93bf2303120ea70fc5669f283fd915530aca56258eda4ad7be`
2. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\freighter\prototypes\bhf20_05\flank.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_05/flank.jpg) — `f28b79005e2e5eca6cc244a375419b149ea2e70079d4510cbcf1162450e8cb07`

Параметры вызова

```json
{
  "prompt": "Use case: precise-object-edit. Refine the original BHP35 sheet (image 1) making the two-deck spacecraft engineering consistent. Preserve the excellent bold shape: cockpit at the waist, the swept arched upper hull, the heavy deep wedge keel, the short wings of the bigger ships, and the original compact no-wing Piranha. Keep these SAME six views, all labels and sheet proportions. Image 2 is a close-up of material, recessed assembly and detailing only.\nThe most important correction is in the BOTTOM RIGHT drawing, rear three-quarter of Hammerhead. Currently the second engine appears on the wing plane at mid-height by mistake. Move this round black lower engine nozzle DOWN onto the protruding empty lower nacelle, exactly like the bottom CENTER Barracuda, just ABOVE the short lower fin. Upper engine, then a clearly visible substantial empty vertical gap at waist level, then lower engine. No nozzle between wings. TWO total exhausts vertically separated in each heavy craft. Only one on the small Piranha. Top-right view shows the correct lower engine position.\nIn all six views add ONE distinctive assembly detail to help sell scale: sink a long shallow bevel-edged inset into the big curved green upper FLANK, from behind the glass toward the engine. Inside this recessed channel lay a short slotted radiator and an indigo maintenance panel with a slim flush border, like image 2. Maintain clean, large, solid planes. Keep the side surface of the lower mass largely calm and clear. The dramatic horizontal cut between the masses stays. The three windows must retain their exact size, dark-blue glaze and metal frames. Keep the industrial Freelancer colors, lightly weathered atlas texture and angular chamfered geometry. No change of hull shape, no added pods or equipment. Entire sheet with margins, original BHP35 lettering.",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP35_family.png",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_05/flank.jpg"
  ],
  "transparent_background": false
}
```

Точный текст

```text
Use case: precise-object-edit. Refine the original BHP35 sheet (image 1) making the two-deck spacecraft engineering consistent. Preserve the excellent bold shape: cockpit at the waist, the swept arched upper hull, the heavy deep wedge keel, the short wings of the bigger ships, and the original compact no-wing Piranha. Keep these SAME six views, all labels and sheet proportions. Image 2 is a close-up of material, recessed assembly and detailing only.
The most important correction is in the BOTTOM RIGHT drawing, rear three-quarter of Hammerhead. Currently the second engine appears on the wing plane at mid-height by mistake. Move this round black lower engine nozzle DOWN onto the protruding empty lower nacelle, exactly like the bottom CENTER Barracuda, just ABOVE the short lower fin. Upper engine, then a clearly visible substantial empty vertical gap at waist level, then lower engine. No nozzle between wings. TWO total exhausts vertically separated in each heavy craft. Only one on the small Piranha. Top-right view shows the correct lower engine position.
In all six views add ONE distinctive assembly detail to help sell scale: sink a long shallow bevel-edged inset into the big curved green upper FLANK, from behind the glass toward the engine. Inside this recessed channel lay a short slotted radiator and an indigo maintenance panel with a slim flush border, like image 2. Maintain clean, large, solid planes. Keep the side surface of the lower mass largely calm and clear. The dramatic horizontal cut between the masses stays. The three windows must retain their exact size, dark-blue glaze and metal frames. Keep the industrial Freelancer colors, lightly weathered atlas texture and angular chamfered geometry. No change of hull shape, no added pods or equipment. Entire sheet with margins, original BHP35 lettering.
```

## BHP36_R1 · Высокие плечи

Узкий высокий корпус подвешен между мощными боковыми плечами. У старших машин двигатели стоят в плечах по сторонам от кабины. От наружных кромок спускаются короткие консоли.

У Hammerhead передние торцы заменены на плоские ниши под кромкой плеча. В кормовом виде пара сопел разнесена по горизонтали, у Barracuda ближе к центру. Piranha сохранила одно сопло. Виды с кормы близки к прямым. Нужно уточнить длину хвоста и путь складывания консолей у нижнего объёма.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\bh_pirate_BHP36_R1_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP36_R1_family.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-dc3aa905-6199-4e38-a1c4-b816ecdc2887.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-dc3aa905-6199-4e38-a1c4-b816ecdc2887.png)

1536 × 1024 · `351262131698d120890085b8f119b397163f55ad16a46fc3fe01db6bd0451291`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\bh_pirate_BHP36_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP36_family.png) — `4ba99b3d150e3fd3df285756d9f10a580f56e5731a19716bae4c303cdc7e4e12`
2. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\freighter\prototypes\bhf20_05\side.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_05/side.jpg) — `53930bd9ecdc5184cbaac0140f658c5b20dec5d68dfa976c3ae434eb4583914b`
3. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\references\glazing_only\native_glazing_frame.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg) — `845ebd407a9f878772d7f534a5cc39aa5c32a9ebf8c6381909e3da49180b6998`

Параметры вызова

```json
{
  "prompt": "Use case: precise-object-edit. Refine image 1, our complete BHP36 design family. Preserve its suspended deep vertical keels with the sloped flank scoop, muscular high pale shoulders, collar, dark-teal civilian plating, curved upper crest, compact wingless Piranha and two different classes with downturned wings. Keep positions, names, original six-drawing composition and colors. Image 2 is only a close-up of the rectangular recessed shoulder treatment on our related ship. Image 3 shows the blue glass and its actual frame to keep.\nMake an important correction to the UPPER RIGHT ship only, Hammerhead front. Remove BOTH round black honeycomb circles from the front shoulders. They are exhausts, which must ONLY appear on the back of this machine. In the front view instead turn these into beautiful substantial CLOSED aerodynamic shoulder cowls with smooth platinum-grey upper corners and a single sunken horizontally slotted rectangular dark opening shielded under each shoulder lip. Look to the CENTER upper ship for this solution. Keep the large splayed wings and characteristic backward crest.\nRe-present the upper row from a true front THREE QUARTER angle, turned 40 degrees so we see the depth of each body receding towards the right, one deep flanking recess with a small row of dark vanes at its back, and the shoulder meeting the body. Entire ships with clear edge space. Keep the glazing blue with a pointed shield shape in front and near circular side pane. Make clear these are substantial deep vehicles with some longitudinal length, tall vertical mass like a ship's prow hanging below the shoulder beam. Keep the rear views accurate, including the number of nozzles: one at upper center of Piranha, two side by side high on each larger ship. Keep the restrained Liberty plate textures from image 1 with dark recesses and curved corners. No new equipment, no exposed frame, no weapon meshes, no other silhouettes, no crops. Return the complete titled 3:2 sheet.",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP36_family.png",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/freighter/prototypes/bhf20_05/side.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg"
  ],
  "transparent_background": false
}
```

Точный текст

```text
Use case: precise-object-edit. Refine image 1, our complete BHP36 design family. Preserve its suspended deep vertical keels with the sloped flank scoop, muscular high pale shoulders, collar, dark-teal civilian plating, curved upper crest, compact wingless Piranha and two different classes with downturned wings. Keep positions, names, original six-drawing composition and colors. Image 2 is only a close-up of the rectangular recessed shoulder treatment on our related ship. Image 3 shows the blue glass and its actual frame to keep.
Make an important correction to the UPPER RIGHT ship only, Hammerhead front. Remove BOTH round black honeycomb circles from the front shoulders. They are exhausts, which must ONLY appear on the back of this machine. In the front view instead turn these into beautiful substantial CLOSED aerodynamic shoulder cowls with smooth platinum-grey upper corners and a single sunken horizontally slotted rectangular dark opening shielded under each shoulder lip. Look to the CENTER upper ship for this solution. Keep the large splayed wings and characteristic backward crest.
Re-present the upper row from a true front THREE QUARTER angle, turned 40 degrees so we see the depth of each body receding towards the right, one deep flanking recess with a small row of dark vanes at its back, and the shoulder meeting the body. Entire ships with clear edge space. Keep the glazing blue with a pointed shield shape in front and near circular side pane. Make clear these are substantial deep vehicles with some longitudinal length, tall vertical mass like a ship's prow hanging below the shoulder beam. Keep the rear views accurate, including the number of nozzles: one at upper center of Piranha, two side by side high on each larger ship. Keep the restrained Liberty plate textures from image 1 with dark recesses and curved corners. No new equipment, no exposed frame, no weapon meshes, no other silhouettes, no crops. Return the complete titled 3:2 sheet.
```

## BHP35_36_SIDE · Две компоновки в профиль

Слева направо — Piranha, Barracuda и Hammerhead. Верхний ряд BHP35, нижний BHP36.

Профили показывают рост объёма при близком размере стекла. На обоих рядах частично видны дальние крылья. У BHP35 сильнее заметен второй ярус, у BHP36 — вытянутая корма и нижняя ниша. Вид перспективный. По нему нельзя точно определять оси или габарит. У BHP36 число сопел смотреть по виду сзади.

Результат [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\BHP35_36_SIDE.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/BHP35_36_SIDE.png)

Оригинал [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-f1160e10-f75b-47a3-a945-9102c6b67c35.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-f1160e10-f75b-47a3-a945-9102c6b67c35.png)

1536 × 1024 · `ed600ad571f1b364f3232905ff7442535c067596dcda70be80fef6a8b1e48d3b`

Порядок входов

1. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\bh_pirate_BHP35_R1_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP35_R1_family.png) — `f3e25977d1d638e11b7b0a00f9ac1f5e067a989457d0815e5255fe9a2584dfec`
2. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\pirate\concepts\round_06\bh_pirate_BHP36_R1_family.png](D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP36_R1_family.png) — `351262131698d120890085b8f119b397163f55ad16a46fc3fe01db6bd0451291`
3. [D:\work\Freelancer-Decomp\out\ship_design\bh_family\references\glazing_only\native_glazing_frame.jpg](D:/work/Freelancer-Decomp/out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg) — `845ebd407a9f878772d7f534a5cc39aa5c32a9ebf8c6381909e3da49180b6998`

Параметры вызова

```json
{
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP35_R1_family.png",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/pirate/concepts/round_06/bh_pirate_BHP36_R1_family.png",
    "D:/work/Freelancer-Decomp/out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg"
  ],
  "transparent_background": false,
  "prompt": "Use case: precise-object-edit. Make a supplementary SIDE ELEVATION comparison for these two existing design families. A new very clean industrial illustration sheet of EXACTLY SIX complete side views, three columns by two rows, all noses facing LEFT, exhausts to the RIGHT. Read each model from its reference and rotate it to strict orthographic profile. Preserve colors, scale cues, dark glass, metallic textures, proportions and details. Neutral light grey background. Just one small header per column \"PIRANHA\", \"BARRACUDA\", \"HAMMERHEAD\". Small row codes \"BHP35\" and \"BHP36\" tucked into left margin. Wide 3:2 sheet. No perspective, no floor, no cropping.\nUse IMAGE 1 for the TOP row only, the three ships on its first row. Small pilot canopy at mid-height on the front edge, a massive long curved shoulder sweeps up over it and ends in a high circular nozzle at the far RIGHT. Hanging below the horizontal waist seam a deep sloped chamfered keel. Upper left Piranha has one high engine, a clipped tapered chin with a dark rear undercut. Upper center Barracuda and upper right Hammerhead have a SECOND round nozzle much lower under the wing level. Clearly show a deep angular empty gap between the long upper engine body and the lower one, with a thin edge-on wing between. Only Hammerhead has a prominent stepped crest on top and lower small trailing fin.\nUse IMAGE 2 for the BOTTOM row only. A completely different shape to the ships above! Short raised light gray engine shoulder just behind the HIGH cockpit. A deep dark triangular side cove with a slim row of slats at rear is carved into the curved blue green side of a massive forward keel, which tapers down and rakes backward. Finish the keel with the short hooked foot. The aft lower edge sweeps up to meet the tail. The back extends well aft in a horizontal taper at the very TOP like in image 2. ONE HIGH engine outlet visible in profile for each of the bottom three including heavy classes because the engines are abreast. Lower left Piranha small and wingless, lower center Barracuda with short thick drooping side wing, lower right Hammerhead substantial upper shoulder housing, small swept fin above and large down-bent shoulder wing with broad slate-blue tip. Retain the tall hanging bodies and their mass.\nImage 3 for the common dark blue cockpit windows and slim rim only. Maintain a similar physical pilot glass size on all ships: scale the smallest Piranha a bit smaller than Barracuda, the Hammerhead is substantially larger around the same glazing. All six as shipped in images 1 and 2, no fresh designs or equipment. Show the complete silhouettes."
}
```

Точный текст

```text
Use case: precise-object-edit. Make a supplementary SIDE ELEVATION comparison for these two existing design families. A new very clean industrial illustration sheet of EXACTLY SIX complete side views, three columns by two rows, all noses facing LEFT, exhausts to the RIGHT. Read each model from its reference and rotate it to strict orthographic profile. Preserve colors, scale cues, dark glass, metallic textures, proportions and details. Neutral light grey background. Just one small header per column "PIRANHA", "BARRACUDA", "HAMMERHEAD". Small row codes "BHP35" and "BHP36" tucked into left margin. Wide 3:2 sheet. No perspective, no floor, no cropping.
Use IMAGE 1 for the TOP row only, the three ships on its first row. Small pilot canopy at mid-height on the front edge, a massive long curved shoulder sweeps up over it and ends in a high circular nozzle at the far RIGHT. Hanging below the horizontal waist seam a deep sloped chamfered keel. Upper left Piranha has one high engine, a clipped tapered chin with a dark rear undercut. Upper center Barracuda and upper right Hammerhead have a SECOND round nozzle much lower under the wing level. Clearly show a deep angular empty gap between the long upper engine body and the lower one, with a thin edge-on wing between. Only Hammerhead has a prominent stepped crest on top and lower small trailing fin.
Use IMAGE 2 for the BOTTOM row only. A completely different shape to the ships above! Short raised light gray engine shoulder just behind the HIGH cockpit. A deep dark triangular side cove with a slim row of slats at rear is carved into the curved blue green side of a massive forward keel, which tapers down and rakes backward. Finish the keel with the short hooked foot. The aft lower edge sweeps up to meet the tail. The back extends well aft in a horizontal taper at the very TOP like in image 2. ONE HIGH engine outlet visible in profile for each of the bottom three including heavy classes because the engines are abreast. Lower left Piranha small and wingless, lower center Barracuda with short thick drooping side wing, lower right Hammerhead substantial upper shoulder housing, small swept fin above and large down-bent shoulder wing with broad slate-blue tip. Retain the tall hanging bodies and their mass.
Image 3 for the common dark blue cockpit windows and slim rim only. Maintain a similar physical pilot glass size on all ships: scale the smallest Piranha a bit smaller than Barracuda, the Hammerhead is substantially larger around the same glazing. All six as shipped in images 1 and 2, no fresh designs or equipment. Show the complete silhouettes.
```
