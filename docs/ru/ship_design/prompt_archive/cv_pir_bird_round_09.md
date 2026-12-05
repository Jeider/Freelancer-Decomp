# Eagle EP20 / EP21 — вернуться к агрессивным EP16 / EP17

2026-12-04. Встроенный image_gen.imagegen. Число фактических вызовов: 2.
Прямое развитие EP16_R1 и EP17. Сохранить насыщенную угловатую конструкцию и пропорции истребителя, улучшить корни, стыки, борта и корму. EF05 и EP18/EP19 исключены из референсов.

Обычные текстуры Civilian; меняется конструкция. Пиратский рескин и новая шероховатость не создавались.
Последующий отзыв: геометрия перегружена и непригодна как текущее задание для сборки. EP20/EP21 не выбраны; требуется пересобрать форму из ограниченного числа ясных объёмов. Иллюстрации и точные запросы сохранены как история.
Исходные PNG сохранены без редактирования кодом.
Seed, quality и размер не задавались параметрами; transparent_background=false. Размер листа задан словами в промпте.

Журнал этапа: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_09\README.md](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_09/README.md)

Источник Eagle: [D:\Games\FL_MOD\DATA\ships\civilian\cv_vheavy_fighter\civ_elite.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_vheavy_fighter/civ_elite.cmp)
SHA256: `c4a564b359a636a18e1c7ab2c55aafe5c37d106a4274fe8e37eaeaab266075b6`.

## EP20 — Угловатые плечи и цельный силовой пояс

Развитие EP16_R1: сохранить броневые поля и резкость формы, связать корни основных крыльев, боковые пояса и низкое основание киля.

Статус: Не передавать в моделирование: пользователь указал на чрезмерную геометрическую сложность. Требуется переработка крупных форм..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_09\EP20.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_09/EP20.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-b5e43a33-b18d-4873-9cab-b77266f89e37.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-b5e43a33-b18d-4873-9cab-b77266f89e37.png)
SHA256: `7f94d08fc85dd30300d3299c377fadd57aad300d99f40c51800f209cfd481481`; размер: [1536, 1024].

Наблюдения: Просмотрен целый лист: четыре полных вида, прежний агрессивный характер EP16, широкие крылья, один высокий киль и заметное нижнее оперение. Корни оформлены гранёными плечами, опора киля и пояс борта выражены сильнее. Ниши и ступени панелей сохранены, съёмные пушки убраны. В REAR/SIDE два вертикальных двигателя, в TOP один центральный след. Точная поверхность стекла, границы подвижных узлов и согласованность всех видов требуют будущей модели. Художественного выбора ещё нет.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_07\EP16_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP16_R1.png) — `0b5db27d8426d4e7eb02f36daec0e60e2ae16ca08d361ea0ff6d06844246ffa4`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit / spacecraft concept development.\nDevelop the enhanced EAGLE in reference image 1 into a more beautifully resolved version of THAT SAME DESIGN. The user has rejected the last softened, freighter-like direction and explicitly asks to RETURN TO THIS AGGRESSIVE VERSION and improve it. Image 1 is the binding design foundation. Preserve its powerful angular stance, richness, sharp layered plates, recessed mechanical fields, broad articulated wings, narrow fighter fuselage, tall single fin and developed lower tail. Make a controlled design refinement, not a new layout, not a cargo variant, not a smooth simplified remake.\n\nReferences:\n1. The actual preceding aggressive EP concept to improve: keep its overall hull proportions, glass placement, silhouette, geometry density, layered construction and visual character.\n2. Native glass surface only: retain its blue-grey continuous sloping pane, clipped upper corners, narrower lower edge, curvature and pilot scale. No central mullion. Refine surrounding shell without changing or hiding this pane.\n3. Actual original Eagle in deployed flight: a proportion/identity check only. Do not downgrade image 1's enhanced geometry back to this low-detail source.\n\nPRESERVE:\nWhole fighter proportions and main body width from image 1. No widening into a freighter, no longer cargo body, no inflated belly, no broad flat roof blanket.\nKeep the broad triangular main-wing chord, forward-reaching tips, strong downturned outer tips and separate lower tailplanes of substantial half-span. Keep the high SINGLE swept dorsal fin; no twin-fin experiment.\nExactly two modest engine cylinders on the stern centreline, one directly ABOVE the other. REAR and SIDE show two vertical engines; orthographic TOP shows one centred overlapping footprint, never two beside each other.\nKeep normal native Civilian olive/brown-grey metal, dark radiator wells, pale bevel edges and restrained wear. No red-black pirate reskin, skulls, damage, spikes, fantasy demon traits or exposed pipes and skeletal frames.\nAll four views show the SAME complete ship, wings deployed in flight. Preserve a clear short articulation seam at each main-wing root and a small closed belly hatch.\n\nIMPROVEMENT METHOD:\nRetain image 1's confident angular surface construction and medium-scale relief. Its stepped armour, framed radiator recesses, rim strips and varied bevels are part of the desired direction. Improve how these elements meet: purposeful root shoulders, mechanically legible hinge covers, precise transitions into wing blades, and a compact well-supported fin and engine assembly.\nCreate a few stronger and more memorable structural motifs which recur across hull, roots and stern. Use backed recesses and solid shaped plates. Keep shadow separation around moving assemblies and radiators. Do not cover those interesting gaps with a smooth continuous shell or flatten the design.\nControl the pattern hierarchy: clear major surfaces, medium shaped plates, then native small panel markings. Do not add a blanket of micro-greebles or double every existing line. The ship should look sharp, strong and beautiful through its form.\nFor presentation REMOVE ONLY detachable gun/barrel/missile meshes from the reference; retain small integrated mounting shoes. The hull and rich aggressive structural styling stay. Removing weapons must not simplify or soften the spacecraft itself.\n\nOUTPUT:\nOne polished landscape 3:2 four-view full spacecraft sheet, as detailed and crisp as reference 1. Large full FRONT 3/4 upper left, large full REAR 3/4 upper right, full SIDE lower left, true TOP lower right. Every tip visible with generous margins. Consistent armour, fin, engines and glazing in all views. Neutral pale studio background and soft readable light, no battle effects or scenery. Title and simple view labels only.\n\nEP20 — develop the ARMOURED design in image 1:\nRefine the existing main-wing saddle into a short broad angular shoulder with a stepped leading edge and a diagonally cut trailing edge. Give it three intentional planar levels that flow into the wing's existing thick edge. A compact hinge cover is nested into the shoulder, and ends cleanly at the moving blade. Preserve the dark radiator beneath; do not smother it under a smooth big fillet.\nUnify the original side armour into a clear continuous bevelled belt from the cockpit cheek past the root to the stern. This is a crisp folded plate profile, not a rounded tube. Keep the two-level recessed equipment fields and their depth; the belt bridges them only where solid attachment is needed.\nGive the single dorsal fin a more deliberate low faceted leading-foot support and a tapered rear attachment above the upper engine. Echo the shoulder's cut-back shape on this foot. Keep the tall blade and its angular inset fields; no pedestal.\nRetain the broad wings' strong framed panel composition. Refine the inner-to-outer thickness transition and clipped downturned tips, leaving a subtle angular step near the root rather than changing the perimeter. Lower tail roots get a small matching chamfered cuff. The result should read immediately as EP16 made more structurally coherent, with the same aggressive charisma.\nTitle: \"EP20 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP16_R1.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit / spacecraft concept development.
Develop the enhanced EAGLE in reference image 1 into a more beautifully resolved version of THAT SAME DESIGN. The user has rejected the last softened, freighter-like direction and explicitly asks to RETURN TO THIS AGGRESSIVE VERSION and improve it. Image 1 is the binding design foundation. Preserve its powerful angular stance, richness, sharp layered plates, recessed mechanical fields, broad articulated wings, narrow fighter fuselage, tall single fin and developed lower tail. Make a controlled design refinement, not a new layout, not a cargo variant, not a smooth simplified remake.

References:
1. The actual preceding aggressive EP concept to improve: keep its overall hull proportions, glass placement, silhouette, geometry density, layered construction and visual character.
2. Native glass surface only: retain its blue-grey continuous sloping pane, clipped upper corners, narrower lower edge, curvature and pilot scale. No central mullion. Refine surrounding shell without changing or hiding this pane.
3. Actual original Eagle in deployed flight: a proportion/identity check only. Do not downgrade image 1's enhanced geometry back to this low-detail source.

PRESERVE:
Whole fighter proportions and main body width from image 1. No widening into a freighter, no longer cargo body, no inflated belly, no broad flat roof blanket.
Keep the broad triangular main-wing chord, forward-reaching tips, strong downturned outer tips and separate lower tailplanes of substantial half-span. Keep the high SINGLE swept dorsal fin; no twin-fin experiment.
Exactly two modest engine cylinders on the stern centreline, one directly ABOVE the other. REAR and SIDE show two vertical engines; orthographic TOP shows one centred overlapping footprint, never two beside each other.
Keep normal native Civilian olive/brown-grey metal, dark radiator wells, pale bevel edges and restrained wear. No red-black pirate reskin, skulls, damage, spikes, fantasy demon traits or exposed pipes and skeletal frames.
All four views show the SAME complete ship, wings deployed in flight. Preserve a clear short articulation seam at each main-wing root and a small closed belly hatch.

IMPROVEMENT METHOD:
Retain image 1's confident angular surface construction and medium-scale relief. Its stepped armour, framed radiator recesses, rim strips and varied bevels are part of the desired direction. Improve how these elements meet: purposeful root shoulders, mechanically legible hinge covers, precise transitions into wing blades, and a compact well-supported fin and engine assembly.
Create a few stronger and more memorable structural motifs which recur across hull, roots and stern. Use backed recesses and solid shaped plates. Keep shadow separation around moving assemblies and radiators. Do not cover those interesting gaps with a smooth continuous shell or flatten the design.
Control the pattern hierarchy: clear major surfaces, medium shaped plates, then native small panel markings. Do not add a blanket of micro-greebles or double every existing line. The ship should look sharp, strong and beautiful through its form.
For presentation REMOVE ONLY detachable gun/barrel/missile meshes from the reference; retain small integrated mounting shoes. The hull and rich aggressive structural styling stay. Removing weapons must not simplify or soften the spacecraft itself.

OUTPUT:
One polished landscape 3:2 four-view full spacecraft sheet, as detailed and crisp as reference 1. Large full FRONT 3/4 upper left, large full REAR 3/4 upper right, full SIDE lower left, true TOP lower right. Every tip visible with generous margins. Consistent armour, fin, engines and glazing in all views. Neutral pale studio background and soft readable light, no battle effects or scenery. Title and simple view labels only.

EP20 — develop the ARMOURED design in image 1:
Refine the existing main-wing saddle into a short broad angular shoulder with a stepped leading edge and a diagonally cut trailing edge. Give it three intentional planar levels that flow into the wing's existing thick edge. A compact hinge cover is nested into the shoulder, and ends cleanly at the moving blade. Preserve the dark radiator beneath; do not smother it under a smooth big fillet.
Unify the original side armour into a clear continuous bevelled belt from the cockpit cheek past the root to the stern. This is a crisp folded plate profile, not a rounded tube. Keep the two-level recessed equipment fields and their depth; the belt bridges them only where solid attachment is needed.
Give the single dorsal fin a more deliberate low faceted leading-foot support and a tapered rear attachment above the upper engine. Echo the shoulder's cut-back shape on this foot. Keep the tall blade and its angular inset fields; no pedestal.
Retain the broad wings' strong framed panel composition. Refine the inner-to-outer thickness transition and clipped downturned tips, leaving a subtle angular step near the root rather than changing the perimeter. Lower tail roots get a small matching chamfered cuff. The result should read immediately as EP16 made more structurally coherent, with the same aggressive charisma.
Title: "EP20 / EAGLE".
```

## EP21 — Развитые боковые ниши и собранная корма

Развитие EP17: усилить связь наклонных щёк с корнями крыла, оформить бортовые ниши и общий кормовой узел при прежней узкой компоновке.

Статус: Не передавать в моделирование: пользователь указал на чрезмерную геометрическую сложность. Требуется переработка крупных форм..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_09\EP21.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_09/EP21.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-06e4c3a1-1f6a-4e3d-b5c8-dec0ed9916ac.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-06e4c3a1-1f6a-4e3d-b5c8-dec0ed9916ac.png)
SHA256: `bb99f63c8b1fb452475e69358c66a56028323a74e437fec53ad79fbbfbaca808`; размер: [1536, 1024].

Наблюдения: Просмотрен целый лист: характер EP17 сохранён, боковые ниши и наклонные переходы к корням читаются сильнее. Корма развита вокруг двух вертикальных двигателей, одного высокого киля и нижних плоскостей. Съёмных пушек нет; небольшие площадки оставлены. TOP имеет один след двигателя. Внутренние перемычки кормы на арте требуют трактовки закрытыми опорами с тёмной подложкой, а не тонким открытым каркасом. Стекло и единая геометрия проекций технически не подтверждены. Художественного выбора ещё нет.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_07\EP17.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP17.png) — `fb407e38d7f9f4fce438704baf95874a6259f5745c56bbba5e78124283b97950`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit / spacecraft concept development.\nDevelop the enhanced EAGLE in reference image 1 into a more beautifully resolved version of THAT SAME DESIGN. The user has rejected the last softened, freighter-like direction and explicitly asks to RETURN TO THIS AGGRESSIVE VERSION and improve it. Image 1 is the binding design foundation. Preserve its powerful angular stance, richness, sharp layered plates, recessed mechanical fields, broad articulated wings, narrow fighter fuselage, tall single fin and developed lower tail. Make a controlled design refinement, not a new layout, not a cargo variant, not a smooth simplified remake.\n\nReferences:\n1. The actual preceding aggressive EP concept to improve: keep its overall hull proportions, glass placement, silhouette, geometry density, layered construction and visual character.\n2. Native glass surface only: retain its blue-grey continuous sloping pane, clipped upper corners, narrower lower edge, curvature and pilot scale. No central mullion. Refine surrounding shell without changing or hiding this pane.\n3. Actual original Eagle in deployed flight: a proportion/identity check only. Do not downgrade image 1's enhanced geometry back to this low-detail source.\n\nPRESERVE:\nWhole fighter proportions and main body width from image 1. No widening into a freighter, no longer cargo body, no inflated belly, no broad flat roof blanket.\nKeep the broad triangular main-wing chord, forward-reaching tips, strong downturned outer tips and separate lower tailplanes of substantial half-span. Keep the high SINGLE swept dorsal fin; no twin-fin experiment.\nExactly two modest engine cylinders on the stern centreline, one directly ABOVE the other. REAR and SIDE show two vertical engines; orthographic TOP shows one centred overlapping footprint, never two beside each other.\nKeep normal native Civilian olive/brown-grey metal, dark radiator wells, pale bevel edges and restrained wear. No red-black pirate reskin, skulls, damage, spikes, fantasy demon traits or exposed pipes and skeletal frames.\nAll four views show the SAME complete ship, wings deployed in flight. Preserve a clear short articulation seam at each main-wing root and a small closed belly hatch.\n\nIMPROVEMENT METHOD:\nRetain image 1's confident angular surface construction and medium-scale relief. Its stepped armour, framed radiator recesses, rim strips and varied bevels are part of the desired direction. Improve how these elements meet: purposeful root shoulders, mechanically legible hinge covers, precise transitions into wing blades, and a compact well-supported fin and engine assembly.\nCreate a few stronger and more memorable structural motifs which recur across hull, roots and stern. Use backed recesses and solid shaped plates. Keep shadow separation around moving assemblies and radiators. Do not cover those interesting gaps with a smooth continuous shell or flatten the design.\nControl the pattern hierarchy: clear major surfaces, medium shaped plates, then native small panel markings. Do not add a blanket of micro-greebles or double every existing line. The ship should look sharp, strong and beautiful through its form.\nFor presentation REMOVE ONLY detachable gun/barrel/missile meshes from the reference; retain small integrated mounting shoes. The hull and rich aggressive structural styling stay. Removing weapons must not simplify or soften the spacecraft itself.\n\nOUTPUT:\nOne polished landscape 3:2 four-view full spacecraft sheet, as detailed and crisp as reference 1. Large full FRONT 3/4 upper left, large full REAR 3/4 upper right, full SIDE lower left, true TOP lower right. Every tip visible with generous margins. Consistent armour, fin, engines and glazing in all views. Neutral pale studio background and soft readable light, no battle effects or scenery. Title and simple view labels only.\n\nEP21 — develop the STRIKE design in image 1:\nKeep the source's angular cheeks and assertive recessed flanks. Resolve each upper cheek into an elongated shallow faceted fairing that rises toward the wing-root shoulder; it is a separate purposeful shape, not an enlarged overall body. Below it, keep a long dark BACKED radiator niche with a strongly sloped leading boundary, two clear broad vent groups and a real thick lower lip. This diagonal cheek-to-root connection should give the hull a more dynamic form.\nRefine the main-wing leading structure into a solid tapering box-section spar within the EXISTING wing perimeter. It begins at an articulated compact root cover and thins toward the bend. Retain the native Eagle's broad wing and the source's inset panel fields; no blade extensions, spikes or extra fins.\nMake the aft structure more cohesive: one compact faceted stern carrier receives both vertically stacked engine collars, the low base of the single high fin, and the two lower tail roots. Keep each engine cylinder distinct with two stepped rings, visible between supports; no big shroud enclosing the pair. Solid triangular junction plates connect the carrier to the lower tail roots, with one modest backed service recess.\nMaintain the narrow body, complete front/rear character and rich mid-scale geometry of EP17. Sharpen the silhouette's small junctions and depth hierarchy, avoiding both inflated mass and excessive tiny details.\nTitle: \"EP21 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP17.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit / spacecraft concept development.
Develop the enhanced EAGLE in reference image 1 into a more beautifully resolved version of THAT SAME DESIGN. The user has rejected the last softened, freighter-like direction and explicitly asks to RETURN TO THIS AGGRESSIVE VERSION and improve it. Image 1 is the binding design foundation. Preserve its powerful angular stance, richness, sharp layered plates, recessed mechanical fields, broad articulated wings, narrow fighter fuselage, tall single fin and developed lower tail. Make a controlled design refinement, not a new layout, not a cargo variant, not a smooth simplified remake.

References:
1. The actual preceding aggressive EP concept to improve: keep its overall hull proportions, glass placement, silhouette, geometry density, layered construction and visual character.
2. Native glass surface only: retain its blue-grey continuous sloping pane, clipped upper corners, narrower lower edge, curvature and pilot scale. No central mullion. Refine surrounding shell without changing or hiding this pane.
3. Actual original Eagle in deployed flight: a proportion/identity check only. Do not downgrade image 1's enhanced geometry back to this low-detail source.

PRESERVE:
Whole fighter proportions and main body width from image 1. No widening into a freighter, no longer cargo body, no inflated belly, no broad flat roof blanket.
Keep the broad triangular main-wing chord, forward-reaching tips, strong downturned outer tips and separate lower tailplanes of substantial half-span. Keep the high SINGLE swept dorsal fin; no twin-fin experiment.
Exactly two modest engine cylinders on the stern centreline, one directly ABOVE the other. REAR and SIDE show two vertical engines; orthographic TOP shows one centred overlapping footprint, never two beside each other.
Keep normal native Civilian olive/brown-grey metal, dark radiator wells, pale bevel edges and restrained wear. No red-black pirate reskin, skulls, damage, spikes, fantasy demon traits or exposed pipes and skeletal frames.
All four views show the SAME complete ship, wings deployed in flight. Preserve a clear short articulation seam at each main-wing root and a small closed belly hatch.

IMPROVEMENT METHOD:
Retain image 1's confident angular surface construction and medium-scale relief. Its stepped armour, framed radiator recesses, rim strips and varied bevels are part of the desired direction. Improve how these elements meet: purposeful root shoulders, mechanically legible hinge covers, precise transitions into wing blades, and a compact well-supported fin and engine assembly.
Create a few stronger and more memorable structural motifs which recur across hull, roots and stern. Use backed recesses and solid shaped plates. Keep shadow separation around moving assemblies and radiators. Do not cover those interesting gaps with a smooth continuous shell or flatten the design.
Control the pattern hierarchy: clear major surfaces, medium shaped plates, then native small panel markings. Do not add a blanket of micro-greebles or double every existing line. The ship should look sharp, strong and beautiful through its form.
For presentation REMOVE ONLY detachable gun/barrel/missile meshes from the reference; retain small integrated mounting shoes. The hull and rich aggressive structural styling stay. Removing weapons must not simplify or soften the spacecraft itself.

OUTPUT:
One polished landscape 3:2 four-view full spacecraft sheet, as detailed and crisp as reference 1. Large full FRONT 3/4 upper left, large full REAR 3/4 upper right, full SIDE lower left, true TOP lower right. Every tip visible with generous margins. Consistent armour, fin, engines and glazing in all views. Neutral pale studio background and soft readable light, no battle effects or scenery. Title and simple view labels only.

EP21 — develop the STRIKE design in image 1:
Keep the source's angular cheeks and assertive recessed flanks. Resolve each upper cheek into an elongated shallow faceted fairing that rises toward the wing-root shoulder; it is a separate purposeful shape, not an enlarged overall body. Below it, keep a long dark BACKED radiator niche with a strongly sloped leading boundary, two clear broad vent groups and a real thick lower lip. This diagonal cheek-to-root connection should give the hull a more dynamic form.
Refine the main-wing leading structure into a solid tapering box-section spar within the EXISTING wing perimeter. It begins at an articulated compact root cover and thins toward the bend. Retain the native Eagle's broad wing and the source's inset panel fields; no blade extensions, spikes or extra fins.
Make the aft structure more cohesive: one compact faceted stern carrier receives both vertically stacked engine collars, the low base of the single high fin, and the two lower tail roots. Keep each engine cylinder distinct with two stepped rings, visible between supports; no big shroud enclosing the pair. Solid triangular junction plates connect the carrier to the lower tail roots, with one modest backed service recess.
Maintain the narrow body, complete front/rear character and rich mid-scale geometry of EP17. Sharpen the silhouette's small junctions and depth hierarchy, avoiding both inflated mass and excessive tiny details.
Title: "EP21 / EAGLE".
```

