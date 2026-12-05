# Eagle EP22 / EP23 / EP24 — цельная модификация корпуса

2026-12-04. Встроенный image_gen.imagegen. Число фактических вызовов: 9.
Три исполнения новой оболочки: сходящиеся плечи с одним килем, выраженный нижний пояс с одним килем, парные кормовые плечи и два верхних киля. Прежние перегруженные арты не передаются в генерацию.

Обычные текстуры Civilian; меняется конструкция. Пиратский рескин и новая шероховатость не создавались.
EP22 / EP23 / EP24 отклонены пользователем 4 декабря: «выглядит ужасно»; уточнение — формы должны быть острыми и уверенными, вылизанная версия не нужна. Листы сохранены как история неудачной трактовки. Ни один не выбран для моделирования.
Исходные PNG сохранены без редактирования кодом.
Seed, quality и размер не задавались параметрами; transparent_background=false. Размер листа задан словами в промпте.

Журнал этапа: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\README.md](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/README.md)

Источник Eagle: [D:\Games\FL_MOD\DATA\ships\civilian\cv_vheavy_fighter\civ_elite.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_vheavy_fighter/civ_elite.cmp)
SHA256: `c4a564b359a636a18e1c7ab2c55aafe5c37d106a4274fe8e37eaeaab266075b6`.

## EP22 — Сходящиеся плечи

Скулы корпуса переходят в мощные крыльевые плечи, которые сходятся к низкому широкому основанию одного высокого киля. Нижний пояс и кормовая грузовая часть связаны общей огранкой.

Статус: Первый проход сохранён: основные крылья ошибочно направлены назад, требуется исправление направления..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP22.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP22.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-a8c5de29-a2f5-4459-9d06-9b22e87d0a07.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-a8c5de29-a2f5-4459-9d06-9b22e87d0a07.png)
SHA256: `78b8ab81952805d8feee4e0688e8be9f9d279b94432188c5770b541d7175cecf`; размер: [1536, 1024].

Наблюдения: Четыре полных вида, две цветные перспективы и два однотонных вида формы. Цельные плечи, нижний пояс и кормовой объём различимы без мелкого рельефа. На TOP/SIDE основные крылья уходят назад вместо родного направления вперёд. Требуется адресная коррекция.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\hull_detail.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg) — `cd5f8b0b43664a1222fdf75411e16fa5b5553a3973e659be85b63bd48663c058`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\construction.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/construction.jpg) — `dc10ebec2b2c7afff65690f1f5a3e41bbefe76279112b67637d97604b64fff30`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
5. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: spacecraft industrial-design concept.\nCreate ONE cohesive modified-body version of the EAGLE fighter from Freelancer (2003), based on the original ship in the five references. The user wants the equivalent of an integrated performance body conversion: the original spacecraft is recognisable, while the actual continuous body shell has a new stronger shape. The conceptual analogy is a complete body conversion on a familiar car in NFS Most Wanted 2005, ONLY as an approach to cohesive form. Do not depict a car, automotive parts, racing graphics or a car spoiler.\n\nREFERENCE ROLES:\n1: Original Eagle in deployed flight: identity, stance, scale and regular Civilian materials.\n2: Close views of its cigar fuselage, lower perimeter belt and lower AFT cargo-body step. These are the primary volumes to redesign together.\n3: Textured/clay comparisons show the actual simple underlying construction. Build the new appeal with large connected surfaces, changed cross-sections and purposeful bevels.\n4: Native top and underside: broad main-wing chord, forward-reaching outer sections with downturned tips and substantial lower tailplanes.\n5: The invariant glass only. Preserve its curved sloping blue-grey pane, wide clipped upper corners, narrower lower edge and native scale, uninterrupted without a central mullion. Refine the body and frame around it.\n\nSHAPE BRIEF:\nDesign a genuinely re-sculpted outer body, not the stock ship covered in additional armour tiles. The elongated central cigar develops cheek facets that flow into strong integrated wing shoulders. A continuous lower rim wraps under the cockpit, travels along the sides, rises toward the rear and shapes the distinct ventral AFT cargo volume. That aft volume's side chamfers become the roots of the lower tailplanes. The roof/shoulders continue into the base of the upper fin or fins. All these forms share edges, angles and surface transitions. The whole shell must feel designed as one monolithic structure.\nRetain substantial sculptural complexity from changing cross-sections, sloped shoulders, a shaped lower belt, aft step and wing bends. Use a SMALL number of broad facets with convincing light/shadow, not a featureless smooth capsule, constant rectangular beam or hundreds of small relief parts. Every new major form should be feasible as a clean closed volume made from a few cross-sections and chamfers.\nThe main-wing root is a thick integrated shoulder narrowing into the blade. A single short articulation seam separates the fixed root from the folding wing; keep all views fully deployed. Preserve a clear distinction between main wings, tall upper fin(s) and lower tailplanes.\nKeep fighter proportions: overall deployed span about 18.9 versus overall length about 17.4; central body around a quarter of that span, narrower at the cockpit. Do not turn the body into a big freighter, enlarge the glass or fill the whole belly with constant cargo depth. The additional ventral volume is AFT only. The wing outline can have a new coherent edge break and clipped tip, while keeping the Eagle's broad forward-reaching triangular plan and downward outer bend.\nExactly TWO modest engine cylinders directly one ABOVE the other on the stern centreline. Retain their circular identities in a single shaped rear body face. SIDE/REAR show two vertical engines; true TOP shows ONE overlapping central footprint, only the upper cylinder visible.\n\nSURFACE DISCIPLINE:\nNo installed guns, barrels, missiles, bolt-on armour stacks, exoskeletons, open pipes, thin trusses, serrated edges, repeated sculpted panel frames or densely excavated pockets. Small flush native mounting pads are enough. Keep a few shallow native radiator fields and the real large assembly seams.\nFor the coloured perspectives use muted native Civilian olive/brown-grey panels and fine printed panel/diagonal texture markings. These fine marks remain FLAT, not actual raised ribs or cutouts. No pirate recolour, skulls, damage or fantasy demon traits. This is a more forceful, beautiful fighter through its body proportions and continuous angular shell.\n\nPRESENTATION — ONE SHEET FOR ONE DESIGN:\nLandscape 3:2, clean pale studio background, soft readable lighting. Four COMPLETE consistent views of the SAME modified ship: upper-left FRONT 3/4 and upper-right REAR 3/4 in ordinary Civilian colours; lower-left SIDE and lower-right true TOP in uniform matte warm-grey CLAY, retaining blue glass and dark engine interiors but NO decorative texture lines. The clay views reveal the exact same new continuous volumes clearly. They are essential, not small thumbnails. The rear view shows the whole ship, every wing/fin tip visible with generous margins in all four views.\nThe same hull, wing edges, fin count and engine arrangement in every view. Only title and short labels: FRONT 3/4, REAR 3/4, SHAPE / SIDE, SHAPE / TOP. Do not add a stock comparison, detached parts, extra designs, arrows or technical text.\n\nEP22 — ONE CENTRAL FIN, CONVERGING SHOULDERS:\nMake the upper body a long faceted oval with a narrow roof and pronounced sloping cheeks. Behind the unchanged cockpit, those cheeks swell locally into two substantial angular main-wing shoulders. Their tops slope upward/backward and converge toward the centreline behind the wing roots, becoming ONE long low swept wedge that organically grows into the tall single dorsal fin. No visible stacked pedestal pieces; the fin's lower third belongs to this unified roof contour, while its upper blade stays thin and crisp.\nGive the lower hull one clear bevelled belt: a slightly projected clipped chin under the glass, a continuous upward-sloping flank edge, and an aft return wrapping the ventral cargo step. The cargo body's leading face is an inclined ramp, its side chamfers feed directly into the lower tailplane roots.\nMaintain broad main wings with strong thin outer blades. Replace the last tip corner with one firm diagonal clip, matching a diagonal clip on the lower planes and the upper fin top. Keep the original overall deployment posture. Broad clean surfaces and confident connected silhouette, no armour layering.\nTitle: \"EP22 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/construction.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: spacecraft industrial-design concept.
Create ONE cohesive modified-body version of the EAGLE fighter from Freelancer (2003), based on the original ship in the five references. The user wants the equivalent of an integrated performance body conversion: the original spacecraft is recognisable, while the actual continuous body shell has a new stronger shape. The conceptual analogy is a complete body conversion on a familiar car in NFS Most Wanted 2005, ONLY as an approach to cohesive form. Do not depict a car, automotive parts, racing graphics or a car spoiler.

REFERENCE ROLES:
1: Original Eagle in deployed flight: identity, stance, scale and regular Civilian materials.
2: Close views of its cigar fuselage, lower perimeter belt and lower AFT cargo-body step. These are the primary volumes to redesign together.
3: Textured/clay comparisons show the actual simple underlying construction. Build the new appeal with large connected surfaces, changed cross-sections and purposeful bevels.
4: Native top and underside: broad main-wing chord, forward-reaching outer sections with downturned tips and substantial lower tailplanes.
5: The invariant glass only. Preserve its curved sloping blue-grey pane, wide clipped upper corners, narrower lower edge and native scale, uninterrupted without a central mullion. Refine the body and frame around it.

SHAPE BRIEF:
Design a genuinely re-sculpted outer body, not the stock ship covered in additional armour tiles. The elongated central cigar develops cheek facets that flow into strong integrated wing shoulders. A continuous lower rim wraps under the cockpit, travels along the sides, rises toward the rear and shapes the distinct ventral AFT cargo volume. That aft volume's side chamfers become the roots of the lower tailplanes. The roof/shoulders continue into the base of the upper fin or fins. All these forms share edges, angles and surface transitions. The whole shell must feel designed as one monolithic structure.
Retain substantial sculptural complexity from changing cross-sections, sloped shoulders, a shaped lower belt, aft step and wing bends. Use a SMALL number of broad facets with convincing light/shadow, not a featureless smooth capsule, constant rectangular beam or hundreds of small relief parts. Every new major form should be feasible as a clean closed volume made from a few cross-sections and chamfers.
The main-wing root is a thick integrated shoulder narrowing into the blade. A single short articulation seam separates the fixed root from the folding wing; keep all views fully deployed. Preserve a clear distinction between main wings, tall upper fin(s) and lower tailplanes.
Keep fighter proportions: overall deployed span about 18.9 versus overall length about 17.4; central body around a quarter of that span, narrower at the cockpit. Do not turn the body into a big freighter, enlarge the glass or fill the whole belly with constant cargo depth. The additional ventral volume is AFT only. The wing outline can have a new coherent edge break and clipped tip, while keeping the Eagle's broad forward-reaching triangular plan and downward outer bend.
Exactly TWO modest engine cylinders directly one ABOVE the other on the stern centreline. Retain their circular identities in a single shaped rear body face. SIDE/REAR show two vertical engines; true TOP shows ONE overlapping central footprint, only the upper cylinder visible.

SURFACE DISCIPLINE:
No installed guns, barrels, missiles, bolt-on armour stacks, exoskeletons, open pipes, thin trusses, serrated edges, repeated sculpted panel frames or densely excavated pockets. Small flush native mounting pads are enough. Keep a few shallow native radiator fields and the real large assembly seams.
For the coloured perspectives use muted native Civilian olive/brown-grey panels and fine printed panel/diagonal texture markings. These fine marks remain FLAT, not actual raised ribs or cutouts. No pirate recolour, skulls, damage or fantasy demon traits. This is a more forceful, beautiful fighter through its body proportions and continuous angular shell.

PRESENTATION — ONE SHEET FOR ONE DESIGN:
Landscape 3:2, clean pale studio background, soft readable lighting. Four COMPLETE consistent views of the SAME modified ship: upper-left FRONT 3/4 and upper-right REAR 3/4 in ordinary Civilian colours; lower-left SIDE and lower-right true TOP in uniform matte warm-grey CLAY, retaining blue glass and dark engine interiors but NO decorative texture lines. The clay views reveal the exact same new continuous volumes clearly. They are essential, not small thumbnails. The rear view shows the whole ship, every wing/fin tip visible with generous margins in all four views.
The same hull, wing edges, fin count and engine arrangement in every view. Only title and short labels: FRONT 3/4, REAR 3/4, SHAPE / SIDE, SHAPE / TOP. Do not add a stock comparison, detached parts, extra designs, arrows or technical text.

EP22 — ONE CENTRAL FIN, CONVERGING SHOULDERS:
Make the upper body a long faceted oval with a narrow roof and pronounced sloping cheeks. Behind the unchanged cockpit, those cheeks swell locally into two substantial angular main-wing shoulders. Their tops slope upward/backward and converge toward the centreline behind the wing roots, becoming ONE long low swept wedge that organically grows into the tall single dorsal fin. No visible stacked pedestal pieces; the fin's lower third belongs to this unified roof contour, while its upper blade stays thin and crisp.
Give the lower hull one clear bevelled belt: a slightly projected clipped chin under the glass, a continuous upward-sloping flank edge, and an aft return wrapping the ventral cargo step. The cargo body's leading face is an inclined ramp, its side chamfers feed directly into the lower tailplane roots.
Maintain broad main wings with strong thin outer blades. Replace the last tip corner with one firm diagonal clip, matching a diagonal clip on the lower planes and the upper fin top. Keep the original overall deployment posture. Broad clean surfaces and confident connected silhouette, no armour layering.
Title: "EP22 / EAGLE".
```

## EP23 — Выраженный нижний пояс

Более острый продольный профиль: непрерывный нижний пояс формирует подбородок, поднимается к корме и переходит в скосы грузового объёма; верхние плечи и один киль подчинены этой общей линии.

Статус: Первый проход сохранён: основные крылья ошибочно направлены назад, требуется исправление направления..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP23.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP23.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-27c4ed8b-9ae6-4f80-adff-bf4b06072b81.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-27c4ed8b-9ae6-4f80-adff-bf4b06072b81.png)
SHA256: `3853cbc604b0db77a1f83ee0a8de0b9f8f35c7bc3419f21265262e8b98fede3f`; размер: [1536, 1024].

Наблюдения: Четыре полных вида, две цветные перспективы и два однотонных вида формы. Цельные плечи, нижний пояс и кормовой объём различимы без мелкого рельефа. На TOP/SIDE основные крылья уходят назад вместо родного направления вперёд. Требуется адресная коррекция.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\hull_detail.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg) — `cd5f8b0b43664a1222fdf75411e16fa5b5553a3973e659be85b63bd48663c058`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\construction.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/construction.jpg) — `dc10ebec2b2c7afff65690f1f5a3e41bbefe76279112b67637d97604b64fff30`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
5. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: spacecraft industrial-design concept.\nCreate ONE cohesive modified-body version of the EAGLE fighter from Freelancer (2003), based on the original ship in the five references. The user wants the equivalent of an integrated performance body conversion: the original spacecraft is recognisable, while the actual continuous body shell has a new stronger shape. The conceptual analogy is a complete body conversion on a familiar car in NFS Most Wanted 2005, ONLY as an approach to cohesive form. Do not depict a car, automotive parts, racing graphics or a car spoiler.\n\nREFERENCE ROLES:\n1: Original Eagle in deployed flight: identity, stance, scale and regular Civilian materials.\n2: Close views of its cigar fuselage, lower perimeter belt and lower AFT cargo-body step. These are the primary volumes to redesign together.\n3: Textured/clay comparisons show the actual simple underlying construction. Build the new appeal with large connected surfaces, changed cross-sections and purposeful bevels.\n4: Native top and underside: broad main-wing chord, forward-reaching outer sections with downturned tips and substantial lower tailplanes.\n5: The invariant glass only. Preserve its curved sloping blue-grey pane, wide clipped upper corners, narrower lower edge and native scale, uninterrupted without a central mullion. Refine the body and frame around it.\n\nSHAPE BRIEF:\nDesign a genuinely re-sculpted outer body, not the stock ship covered in additional armour tiles. The elongated central cigar develops cheek facets that flow into strong integrated wing shoulders. A continuous lower rim wraps under the cockpit, travels along the sides, rises toward the rear and shapes the distinct ventral AFT cargo volume. That aft volume's side chamfers become the roots of the lower tailplanes. The roof/shoulders continue into the base of the upper fin or fins. All these forms share edges, angles and surface transitions. The whole shell must feel designed as one monolithic structure.\nRetain substantial sculptural complexity from changing cross-sections, sloped shoulders, a shaped lower belt, aft step and wing bends. Use a SMALL number of broad facets with convincing light/shadow, not a featureless smooth capsule, constant rectangular beam or hundreds of small relief parts. Every new major form should be feasible as a clean closed volume made from a few cross-sections and chamfers.\nThe main-wing root is a thick integrated shoulder narrowing into the blade. A single short articulation seam separates the fixed root from the folding wing; keep all views fully deployed. Preserve a clear distinction between main wings, tall upper fin(s) and lower tailplanes.\nKeep fighter proportions: overall deployed span about 18.9 versus overall length about 17.4; central body around a quarter of that span, narrower at the cockpit. Do not turn the body into a big freighter, enlarge the glass or fill the whole belly with constant cargo depth. The additional ventral volume is AFT only. The wing outline can have a new coherent edge break and clipped tip, while keeping the Eagle's broad forward-reaching triangular plan and downward outer bend.\nExactly TWO modest engine cylinders directly one ABOVE the other on the stern centreline. Retain their circular identities in a single shaped rear body face. SIDE/REAR show two vertical engines; true TOP shows ONE overlapping central footprint, only the upper cylinder visible.\n\nSURFACE DISCIPLINE:\nNo installed guns, barrels, missiles, bolt-on armour stacks, exoskeletons, open pipes, thin trusses, serrated edges, repeated sculpted panel frames or densely excavated pockets. Small flush native mounting pads are enough. Keep a few shallow native radiator fields and the real large assembly seams.\nFor the coloured perspectives use muted native Civilian olive/brown-grey panels and fine printed panel/diagonal texture markings. These fine marks remain FLAT, not actual raised ribs or cutouts. No pirate recolour, skulls, damage or fantasy demon traits. This is a more forceful, beautiful fighter through its body proportions and continuous angular shell.\n\nPRESENTATION — ONE SHEET FOR ONE DESIGN:\nLandscape 3:2, clean pale studio background, soft readable lighting. Four COMPLETE consistent views of the SAME modified ship: upper-left FRONT 3/4 and upper-right REAR 3/4 in ordinary Civilian colours; lower-left SIDE and lower-right true TOP in uniform matte warm-grey CLAY, retaining blue glass and dark engine interiors but NO decorative texture lines. The clay views reveal the exact same new continuous volumes clearly. They are essential, not small thumbnails. The rear view shows the whole ship, every wing/fin tip visible with generous margins in all four views.\nThe same hull, wing edges, fin count and engine arrangement in every view. Only title and short labels: FRONT 3/4, REAR 3/4, SHAPE / SIDE, SHAPE / TOP. Do not add a stock comparison, detached parts, extra designs, arrows or technical text.\n\nEP23 — ONE CENTRAL FIN, STRONG LOWER BODY PROFILE:\nGive this body a distinctly different silhouette from EP22: make the LOWER SHELL its strongest continuous line. Beneath the unchanged glass, a compact faceted chin grows into a broad oblique lower flank; this side surface rises toward the wing root and then turns down/back into the AFT ventral cargo-body shoulder. It is the hull skin itself, with one continuous ridge and a broad undercut chamfer, not an attached skirt or bumper. Keep the forward belly shallow; the deeper cargo mass occurs only in the aft third.\nThe upper cigar is leaner through the middle, its broad roof facets meeting low wide main-wing shoulders. These shoulders grow from the same lower flank planes and then taper into a long rear roof mound supporting ONE tall swept fin. Give the fin a more swept leading lower section and a clipped narrow top; retain genuine Eagle height, not a tiny crest.\nThe main wing has a two-segment leading edge with one deliberate angular elbow before the downturned tip. Its broad chord remains native-like. Lower tailplanes are slightly fuller clipped quadrilaterals, emerging from the cargo body's rear side chamfers and repeating that same edge angle. Two vertical engines remain on a compact blunt rear face.\nThis is one coherent angular lower-shell conversion, with strong side-profile character and moderate shoulder width. No dense niches or separate reinforcement plates.\nTitle: \"EP23 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/construction.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: spacecraft industrial-design concept.
Create ONE cohesive modified-body version of the EAGLE fighter from Freelancer (2003), based on the original ship in the five references. The user wants the equivalent of an integrated performance body conversion: the original spacecraft is recognisable, while the actual continuous body shell has a new stronger shape. The conceptual analogy is a complete body conversion on a familiar car in NFS Most Wanted 2005, ONLY as an approach to cohesive form. Do not depict a car, automotive parts, racing graphics or a car spoiler.

REFERENCE ROLES:
1: Original Eagle in deployed flight: identity, stance, scale and regular Civilian materials.
2: Close views of its cigar fuselage, lower perimeter belt and lower AFT cargo-body step. These are the primary volumes to redesign together.
3: Textured/clay comparisons show the actual simple underlying construction. Build the new appeal with large connected surfaces, changed cross-sections and purposeful bevels.
4: Native top and underside: broad main-wing chord, forward-reaching outer sections with downturned tips and substantial lower tailplanes.
5: The invariant glass only. Preserve its curved sloping blue-grey pane, wide clipped upper corners, narrower lower edge and native scale, uninterrupted without a central mullion. Refine the body and frame around it.

SHAPE BRIEF:
Design a genuinely re-sculpted outer body, not the stock ship covered in additional armour tiles. The elongated central cigar develops cheek facets that flow into strong integrated wing shoulders. A continuous lower rim wraps under the cockpit, travels along the sides, rises toward the rear and shapes the distinct ventral AFT cargo volume. That aft volume's side chamfers become the roots of the lower tailplanes. The roof/shoulders continue into the base of the upper fin or fins. All these forms share edges, angles and surface transitions. The whole shell must feel designed as one monolithic structure.
Retain substantial sculptural complexity from changing cross-sections, sloped shoulders, a shaped lower belt, aft step and wing bends. Use a SMALL number of broad facets with convincing light/shadow, not a featureless smooth capsule, constant rectangular beam or hundreds of small relief parts. Every new major form should be feasible as a clean closed volume made from a few cross-sections and chamfers.
The main-wing root is a thick integrated shoulder narrowing into the blade. A single short articulation seam separates the fixed root from the folding wing; keep all views fully deployed. Preserve a clear distinction between main wings, tall upper fin(s) and lower tailplanes.
Keep fighter proportions: overall deployed span about 18.9 versus overall length about 17.4; central body around a quarter of that span, narrower at the cockpit. Do not turn the body into a big freighter, enlarge the glass or fill the whole belly with constant cargo depth. The additional ventral volume is AFT only. The wing outline can have a new coherent edge break and clipped tip, while keeping the Eagle's broad forward-reaching triangular plan and downward outer bend.
Exactly TWO modest engine cylinders directly one ABOVE the other on the stern centreline. Retain their circular identities in a single shaped rear body face. SIDE/REAR show two vertical engines; true TOP shows ONE overlapping central footprint, only the upper cylinder visible.

SURFACE DISCIPLINE:
No installed guns, barrels, missiles, bolt-on armour stacks, exoskeletons, open pipes, thin trusses, serrated edges, repeated sculpted panel frames or densely excavated pockets. Small flush native mounting pads are enough. Keep a few shallow native radiator fields and the real large assembly seams.
For the coloured perspectives use muted native Civilian olive/brown-grey panels and fine printed panel/diagonal texture markings. These fine marks remain FLAT, not actual raised ribs or cutouts. No pirate recolour, skulls, damage or fantasy demon traits. This is a more forceful, beautiful fighter through its body proportions and continuous angular shell.

PRESENTATION — ONE SHEET FOR ONE DESIGN:
Landscape 3:2, clean pale studio background, soft readable lighting. Four COMPLETE consistent views of the SAME modified ship: upper-left FRONT 3/4 and upper-right REAR 3/4 in ordinary Civilian colours; lower-left SIDE and lower-right true TOP in uniform matte warm-grey CLAY, retaining blue glass and dark engine interiors but NO decorative texture lines. The clay views reveal the exact same new continuous volumes clearly. They are essential, not small thumbnails. The rear view shows the whole ship, every wing/fin tip visible with generous margins in all four views.
The same hull, wing edges, fin count and engine arrangement in every view. Only title and short labels: FRONT 3/4, REAR 3/4, SHAPE / SIDE, SHAPE / TOP. Do not add a stock comparison, detached parts, extra designs, arrows or technical text.

EP23 — ONE CENTRAL FIN, STRONG LOWER BODY PROFILE:
Give this body a distinctly different silhouette from EP22: make the LOWER SHELL its strongest continuous line. Beneath the unchanged glass, a compact faceted chin grows into a broad oblique lower flank; this side surface rises toward the wing root and then turns down/back into the AFT ventral cargo-body shoulder. It is the hull skin itself, with one continuous ridge and a broad undercut chamfer, not an attached skirt or bumper. Keep the forward belly shallow; the deeper cargo mass occurs only in the aft third.
The upper cigar is leaner through the middle, its broad roof facets meeting low wide main-wing shoulders. These shoulders grow from the same lower flank planes and then taper into a long rear roof mound supporting ONE tall swept fin. Give the fin a more swept leading lower section and a clipped narrow top; retain genuine Eagle height, not a tiny crest.
The main wing has a two-segment leading edge with one deliberate angular elbow before the downturned tip. Its broad chord remains native-like. Lower tailplanes are slightly fuller clipped quadrilaterals, emerging from the cargo body's rear side chamfers and repeating that same edge angle. Two vertical engines remain on a compact blunt rear face.
This is one coherent angular lower-shell conversion, with strong side-profile character and moderate shoulder width. No dense niches or separate reinforcement plates.
Title: "EP23 / EAGLE".
```

## EP24 — Два кормовых плеча

Два плеча от корней крыльев продолжаются назад по сторонам закрытой крыши и вырастают в основания симметричных верхних плоскостей. Нижние скосы кормы согласованы с этой парой.

Статус: Первый проход сохранён: основные крылья ошибочно направлены назад, требуется исправление направления..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP24.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP24.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-5bc17107-2c03-4948-a9a6-140dc78029e0.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-5bc17107-2c03-4948-a9a6-140dc78029e0.png)
SHA256: `9f2b8c0c826518913bd474d48aa610c473828c67403c5bd1fa216203fb5243be`; размер: [1536, 1024].

Наблюдения: Четыре полных вида, две цветные перспективы и два однотонных вида формы. Цельные плечи, нижний пояс и кормовой объём различимы без мелкого рельефа. На TOP/SIDE основные крылья уходят назад вместо родного направления вперёд. Требуется адресная коррекция. На TOP также ошибочно показаны два двигателя поперёк вместо одного совмещённого следа вертикальной пары.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\hull_detail.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg) — `cd5f8b0b43664a1222fdf75411e16fa5b5553a3973e659be85b63bd48663c058`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\construction.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/construction.jpg) — `dc10ebec2b2c7afff65690f1f5a3e41bbefe76279112b67637d97604b64fff30`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
5. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: spacecraft industrial-design concept.\nCreate ONE cohesive modified-body version of the EAGLE fighter from Freelancer (2003), based on the original ship in the five references. The user wants the equivalent of an integrated performance body conversion: the original spacecraft is recognisable, while the actual continuous body shell has a new stronger shape. The conceptual analogy is a complete body conversion on a familiar car in NFS Most Wanted 2005, ONLY as an approach to cohesive form. Do not depict a car, automotive parts, racing graphics or a car spoiler.\n\nREFERENCE ROLES:\n1: Original Eagle in deployed flight: identity, stance, scale and regular Civilian materials.\n2: Close views of its cigar fuselage, lower perimeter belt and lower AFT cargo-body step. These are the primary volumes to redesign together.\n3: Textured/clay comparisons show the actual simple underlying construction. Build the new appeal with large connected surfaces, changed cross-sections and purposeful bevels.\n4: Native top and underside: broad main-wing chord, forward-reaching outer sections with downturned tips and substantial lower tailplanes.\n5: The invariant glass only. Preserve its curved sloping blue-grey pane, wide clipped upper corners, narrower lower edge and native scale, uninterrupted without a central mullion. Refine the body and frame around it.\n\nSHAPE BRIEF:\nDesign a genuinely re-sculpted outer body, not the stock ship covered in additional armour tiles. The elongated central cigar develops cheek facets that flow into strong integrated wing shoulders. A continuous lower rim wraps under the cockpit, travels along the sides, rises toward the rear and shapes the distinct ventral AFT cargo volume. That aft volume's side chamfers become the roots of the lower tailplanes. The roof/shoulders continue into the base of the upper fin or fins. All these forms share edges, angles and surface transitions. The whole shell must feel designed as one monolithic structure.\nRetain substantial sculptural complexity from changing cross-sections, sloped shoulders, a shaped lower belt, aft step and wing bends. Use a SMALL number of broad facets with convincing light/shadow, not a featureless smooth capsule, constant rectangular beam or hundreds of small relief parts. Every new major form should be feasible as a clean closed volume made from a few cross-sections and chamfers.\nThe main-wing root is a thick integrated shoulder narrowing into the blade. A single short articulation seam separates the fixed root from the folding wing; keep all views fully deployed. Preserve a clear distinction between main wings, tall upper fin(s) and lower tailplanes.\nKeep fighter proportions: overall deployed span about 18.9 versus overall length about 17.4; central body around a quarter of that span, narrower at the cockpit. Do not turn the body into a big freighter, enlarge the glass or fill the whole belly with constant cargo depth. The additional ventral volume is AFT only. The wing outline can have a new coherent edge break and clipped tip, while keeping the Eagle's broad forward-reaching triangular plan and downward outer bend.\nExactly TWO modest engine cylinders directly one ABOVE the other on the stern centreline. Retain their circular identities in a single shaped rear body face. SIDE/REAR show two vertical engines; true TOP shows ONE overlapping central footprint, only the upper cylinder visible.\n\nSURFACE DISCIPLINE:\nNo installed guns, barrels, missiles, bolt-on armour stacks, exoskeletons, open pipes, thin trusses, serrated edges, repeated sculpted panel frames or densely excavated pockets. Small flush native mounting pads are enough. Keep a few shallow native radiator fields and the real large assembly seams.\nFor the coloured perspectives use muted native Civilian olive/brown-grey panels and fine printed panel/diagonal texture markings. These fine marks remain FLAT, not actual raised ribs or cutouts. No pirate recolour, skulls, damage or fantasy demon traits. This is a more forceful, beautiful fighter through its body proportions and continuous angular shell.\n\nPRESENTATION — ONE SHEET FOR ONE DESIGN:\nLandscape 3:2, clean pale studio background, soft readable lighting. Four COMPLETE consistent views of the SAME modified ship: upper-left FRONT 3/4 and upper-right REAR 3/4 in ordinary Civilian colours; lower-left SIDE and lower-right true TOP in uniform matte warm-grey CLAY, retaining blue glass and dark engine interiors but NO decorative texture lines. The clay views reveal the exact same new continuous volumes clearly. They are essential, not small thumbnails. The rear view shows the whole ship, every wing/fin tip visible with generous margins in all four views.\nThe same hull, wing edges, fin count and engine arrangement in every view. Only title and short labels: FRONT 3/4, REAR 3/4, SHAPE / SIDE, SHAPE / TOP. Do not add a stock comparison, detached parts, extra designs, arrows or technical text.\n\nEP24 — TWO UPPER FINS AS A COHESIVE BODY CONVERSION:\nCreate exactly TWO upper swept planar fins, port and starboard, side by side across the roof at the SAME longitudinal station. They are mirror-symmetric, not one ahead of the other. Keep each somewhat smaller than the original single tall fin, but with meaningful plane area and height, never little decorative teeth.\nThe body itself must support this arrangement: from each main-wing root, one broad faceted shoulder continues backward along the corresponding roof edge and smoothly rises into the lower portion of its upper fin. The fin base is a grown continuation of that whole shoulder, not a thin blade glued onto the roof or a separate pedestal. Keep a continuous closed centre roof between the shoulders, with no deep canyon, slot or bridge.\nGive the aft cargo volume matching paired side chamfers which start the substantial lower tailplanes. A continuous lower belt unifies nose, flank and aft mass. The two vertical engines sit centrally between these upper and lower body transitions, unchanged in arrangement.\nSlightly broaden the inner wing chord within the existing span and give each downturned outer tip a clipped trapezoidal end, echoing the lower tail ends. Keep the core fighter narrow enough, with strong local shoulders rather than a giant fat fuselage.\nProjection consistency: TOP shows two parallel fin-root footprints at equal fore/aft position; SIDE has ONE overlapping fin profile because the far fin is directly behind the near fin; both perspective views clearly show the symmetric pair. Engines are always exactly two vertically stacked.\nTitle: \"EP24 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/construction.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: spacecraft industrial-design concept.
Create ONE cohesive modified-body version of the EAGLE fighter from Freelancer (2003), based on the original ship in the five references. The user wants the equivalent of an integrated performance body conversion: the original spacecraft is recognisable, while the actual continuous body shell has a new stronger shape. The conceptual analogy is a complete body conversion on a familiar car in NFS Most Wanted 2005, ONLY as an approach to cohesive form. Do not depict a car, automotive parts, racing graphics or a car spoiler.

REFERENCE ROLES:
1: Original Eagle in deployed flight: identity, stance, scale and regular Civilian materials.
2: Close views of its cigar fuselage, lower perimeter belt and lower AFT cargo-body step. These are the primary volumes to redesign together.
3: Textured/clay comparisons show the actual simple underlying construction. Build the new appeal with large connected surfaces, changed cross-sections and purposeful bevels.
4: Native top and underside: broad main-wing chord, forward-reaching outer sections with downturned tips and substantial lower tailplanes.
5: The invariant glass only. Preserve its curved sloping blue-grey pane, wide clipped upper corners, narrower lower edge and native scale, uninterrupted without a central mullion. Refine the body and frame around it.

SHAPE BRIEF:
Design a genuinely re-sculpted outer body, not the stock ship covered in additional armour tiles. The elongated central cigar develops cheek facets that flow into strong integrated wing shoulders. A continuous lower rim wraps under the cockpit, travels along the sides, rises toward the rear and shapes the distinct ventral AFT cargo volume. That aft volume's side chamfers become the roots of the lower tailplanes. The roof/shoulders continue into the base of the upper fin or fins. All these forms share edges, angles and surface transitions. The whole shell must feel designed as one monolithic structure.
Retain substantial sculptural complexity from changing cross-sections, sloped shoulders, a shaped lower belt, aft step and wing bends. Use a SMALL number of broad facets with convincing light/shadow, not a featureless smooth capsule, constant rectangular beam or hundreds of small relief parts. Every new major form should be feasible as a clean closed volume made from a few cross-sections and chamfers.
The main-wing root is a thick integrated shoulder narrowing into the blade. A single short articulation seam separates the fixed root from the folding wing; keep all views fully deployed. Preserve a clear distinction between main wings, tall upper fin(s) and lower tailplanes.
Keep fighter proportions: overall deployed span about 18.9 versus overall length about 17.4; central body around a quarter of that span, narrower at the cockpit. Do not turn the body into a big freighter, enlarge the glass or fill the whole belly with constant cargo depth. The additional ventral volume is AFT only. The wing outline can have a new coherent edge break and clipped tip, while keeping the Eagle's broad forward-reaching triangular plan and downward outer bend.
Exactly TWO modest engine cylinders directly one ABOVE the other on the stern centreline. Retain their circular identities in a single shaped rear body face. SIDE/REAR show two vertical engines; true TOP shows ONE overlapping central footprint, only the upper cylinder visible.

SURFACE DISCIPLINE:
No installed guns, barrels, missiles, bolt-on armour stacks, exoskeletons, open pipes, thin trusses, serrated edges, repeated sculpted panel frames or densely excavated pockets. Small flush native mounting pads are enough. Keep a few shallow native radiator fields and the real large assembly seams.
For the coloured perspectives use muted native Civilian olive/brown-grey panels and fine printed panel/diagonal texture markings. These fine marks remain FLAT, not actual raised ribs or cutouts. No pirate recolour, skulls, damage or fantasy demon traits. This is a more forceful, beautiful fighter through its body proportions and continuous angular shell.

PRESENTATION — ONE SHEET FOR ONE DESIGN:
Landscape 3:2, clean pale studio background, soft readable lighting. Four COMPLETE consistent views of the SAME modified ship: upper-left FRONT 3/4 and upper-right REAR 3/4 in ordinary Civilian colours; lower-left SIDE and lower-right true TOP in uniform matte warm-grey CLAY, retaining blue glass and dark engine interiors but NO decorative texture lines. The clay views reveal the exact same new continuous volumes clearly. They are essential, not small thumbnails. The rear view shows the whole ship, every wing/fin tip visible with generous margins in all four views.
The same hull, wing edges, fin count and engine arrangement in every view. Only title and short labels: FRONT 3/4, REAR 3/4, SHAPE / SIDE, SHAPE / TOP. Do not add a stock comparison, detached parts, extra designs, arrows or technical text.

EP24 — TWO UPPER FINS AS A COHESIVE BODY CONVERSION:
Create exactly TWO upper swept planar fins, port and starboard, side by side across the roof at the SAME longitudinal station. They are mirror-symmetric, not one ahead of the other. Keep each somewhat smaller than the original single tall fin, but with meaningful plane area and height, never little decorative teeth.
The body itself must support this arrangement: from each main-wing root, one broad faceted shoulder continues backward along the corresponding roof edge and smoothly rises into the lower portion of its upper fin. The fin base is a grown continuation of that whole shoulder, not a thin blade glued onto the roof or a separate pedestal. Keep a continuous closed centre roof between the shoulders, with no deep canyon, slot or bridge.
Give the aft cargo volume matching paired side chamfers which start the substantial lower tailplanes. A continuous lower belt unifies nose, flank and aft mass. The two vertical engines sit centrally between these upper and lower body transitions, unchanged in arrangement.
Slightly broaden the inner wing chord within the existing span and give each downturned outer tip a clipped trapezoidal end, echoing the lower tail ends. Keep the core fighter narrow enough, with strong local shoulders rather than a giant fat fuselage.
Projection consistency: TOP shows two parallel fin-root footprints at equal fore/aft position; SIDE has ONE overlapping fin profile because the far fin is directly behind the near fin; both perspective views clearly show the symmetric pair. Engines are always exactly two vertically stacked.
Title: "EP24 / EAGLE".
```

## EP22_R1 — Сходящиеся плечи

Скулы корпуса переходят в мощные крыльевые плечи, которые сходятся к низкому широкому основанию одного высокого киля. Нижний пояс и кормовая грузовая часть связаны общей огранкой.

Статус: Промежуточная поправка: вид сверху ещё расходится с направлением крыла на других ракурсах..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP22_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP22_R1.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-9566ab1a-26bc-45e5-8dbc-dee20e9741f3.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-9566ab1a-26bc-45e5-8dbc-dee20e9741f3.png)
SHA256: `d4f9ac2771f52104c6a77327405a3d6f52d144c8c2e1b5879770e6ef1a40c3bc`; размер: [1536, 1024].

Наблюдения: Первое исправление изменило положение крыльев в перспективах/боковом виде, но верхний план не воспроизводит родную стреловидность надёжно. Нужна отдельная перерисовка TOP носом вверх по native плану. SIDE также требует перенести конец главного крыла вперёд относительно корня.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-a8c5de29-a2f5-4459-9d06-9b22e87d0a07.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-a8c5de29-a2f5-4459-9d06-9b22e87d0a07.png) — `78b8ab81952805d8feee4e0688e8be9f9d279b94432188c5770b541d7175cecf`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit. Correct the spacecraft sheet in image 1. Image 2 is the real original Eagle TOP/underside, specifically the forward-swept main-wing plan. Keep the newly designed monolithic fuselage, lower perimeter belt, shoulders, aft cargo mass, glass, engine scale, upper fin count, material colours and four-view composition from IMAGE 1. Keep the upper perspectives coloured and the lower SIDE/TOP in grey clay. Do not return the body to the stock original.\n\nREQUIRED MAIN-WING SWEEP CORRECTION:\nThe current sheet incorrectly makes the two LARGE MAIN wings sweep BACK toward the engines. The Eagle's main wings must sweep FORWARD toward the blue cockpit. Re-shape only the OUTBOARD main-wing blades around their existing strong body-root attachments so their span extends outward AND forward. Keep their broad triangular chord, short root articulation seam, downturned outer bend and variant-specific clipped tips.\n\nPrecise check in the lower-right TOP, where the nose is LEFT and the engines are RIGHT:\n- The UPPER outer main-wing tip must be LEFT of the position where that wing joins the fuselage.\n- The LOWER outer main-wing tip must also be LEFT of its fuselage-root position.\n- Put the two main-wing outer tips lengthwise alongside the FRONT THIRD of the fuselage, behind the glass, while their body roots remain around the middle/aft shoulder.\n- The leading edge therefore travels diagonally outward and toward the NOSE. Do not create the current rearward delta-wing silhouette.\n- The smaller LOWER TAILPLANES remain behind the main wings and sweep back toward the stern. They are a separate pair; do not reverse those.\n- Do NOT flip the whole image, move the cockpit to the other end, move the roots to the nose, make narrow canards, or change the overall wingspan.\n\nApply that SAME corrected main-wing geometry to BOTH perspective views and SIDE. In SIDE, the outboard main-wing end projects ahead of its root toward the nose. Preserve the designed integrated root shoulders; only blend their blade-facing boundary as needed. Keep the new shell's primary facets and all non-wing structures. Exactly two engines remain mounted one above the other; SIDE and REAR show the vertical pair and TOP has one centred overlapping footprint. Every part remains inside generous framing. Preserve title \"EP22 / EAGLE\" and view labels.\nPreserve the ONE high central fin exactly in count and basic form. Do not add a second upper fin.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-a8c5de29-a2f5-4459-9d06-9b22e87d0a07.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit. Correct the spacecraft sheet in image 1. Image 2 is the real original Eagle TOP/underside, specifically the forward-swept main-wing plan. Keep the newly designed monolithic fuselage, lower perimeter belt, shoulders, aft cargo mass, glass, engine scale, upper fin count, material colours and four-view composition from IMAGE 1. Keep the upper perspectives coloured and the lower SIDE/TOP in grey clay. Do not return the body to the stock original.

REQUIRED MAIN-WING SWEEP CORRECTION:
The current sheet incorrectly makes the two LARGE MAIN wings sweep BACK toward the engines. The Eagle's main wings must sweep FORWARD toward the blue cockpit. Re-shape only the OUTBOARD main-wing blades around their existing strong body-root attachments so their span extends outward AND forward. Keep their broad triangular chord, short root articulation seam, downturned outer bend and variant-specific clipped tips.

Precise check in the lower-right TOP, where the nose is LEFT and the engines are RIGHT:
- The UPPER outer main-wing tip must be LEFT of the position where that wing joins the fuselage.
- The LOWER outer main-wing tip must also be LEFT of its fuselage-root position.
- Put the two main-wing outer tips lengthwise alongside the FRONT THIRD of the fuselage, behind the glass, while their body roots remain around the middle/aft shoulder.
- The leading edge therefore travels diagonally outward and toward the NOSE. Do not create the current rearward delta-wing silhouette.
- The smaller LOWER TAILPLANES remain behind the main wings and sweep back toward the stern. They are a separate pair; do not reverse those.
- Do NOT flip the whole image, move the cockpit to the other end, move the roots to the nose, make narrow canards, or change the overall wingspan.

Apply that SAME corrected main-wing geometry to BOTH perspective views and SIDE. In SIDE, the outboard main-wing end projects ahead of its root toward the nose. Preserve the designed integrated root shoulders; only blend their blade-facing boundary as needed. Keep the new shell's primary facets and all non-wing structures. Exactly two engines remain mounted one above the other; SIDE and REAR show the vertical pair and TOP has one centred overlapping footprint. Every part remains inside generous framing. Preserve title "EP22 / EAGLE" and view labels.
Preserve the ONE high central fin exactly in count and basic form. Do not add a second upper fin.
```

## EP23_R1 — Выраженный нижний пояс

Более острый продольный профиль: непрерывный нижний пояс формирует подбородок, поднимается к корме и переходит в скосы грузового объёма; верхние плечи и один киль подчинены этой общей линии.

Статус: Промежуточная поправка: вид сверху ещё расходится с направлением крыла на других ракурсах..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP23_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP23_R1.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-f6dd6d2d-9ab3-47bd-9928-145527415692.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-f6dd6d2d-9ab3-47bd-9928-145527415692.png)
SHA256: `fd8fd4efece118c4c26212fe16abcb03fe1d2a891d214d1b6e6ce17d3c341833`; размер: [1536, 1024].

Наблюдения: Первое исправление изменило положение крыльев в перспективах/боковом виде, но верхний план не воспроизводит родную стреловидность надёжно. Нужна отдельная перерисовка TOP носом вверх по native плану.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-27c4ed8b-9ae6-4f80-adff-bf4b06072b81.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-27c4ed8b-9ae6-4f80-adff-bf4b06072b81.png) — `3853cbc604b0db77a1f83ee0a8de0b9f8f35c7bc3419f21265262e8b98fede3f`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit. Correct the spacecraft sheet in image 1. Image 2 is the real original Eagle TOP/underside, specifically the forward-swept main-wing plan. Keep the newly designed monolithic fuselage, lower perimeter belt, shoulders, aft cargo mass, glass, engine scale, upper fin count, material colours and four-view composition from IMAGE 1. Keep the upper perspectives coloured and the lower SIDE/TOP in grey clay. Do not return the body to the stock original.\n\nREQUIRED MAIN-WING SWEEP CORRECTION:\nThe current sheet incorrectly makes the two LARGE MAIN wings sweep BACK toward the engines. The Eagle's main wings must sweep FORWARD toward the blue cockpit. Re-shape only the OUTBOARD main-wing blades around their existing strong body-root attachments so their span extends outward AND forward. Keep their broad triangular chord, short root articulation seam, downturned outer bend and variant-specific clipped tips.\n\nPrecise check in the lower-right TOP, where the nose is LEFT and the engines are RIGHT:\n- The UPPER outer main-wing tip must be LEFT of the position where that wing joins the fuselage.\n- The LOWER outer main-wing tip must also be LEFT of its fuselage-root position.\n- Put the two main-wing outer tips lengthwise alongside the FRONT THIRD of the fuselage, behind the glass, while their body roots remain around the middle/aft shoulder.\n- The leading edge therefore travels diagonally outward and toward the NOSE. Do not create the current rearward delta-wing silhouette.\n- The smaller LOWER TAILPLANES remain behind the main wings and sweep back toward the stern. They are a separate pair; do not reverse those.\n- Do NOT flip the whole image, move the cockpit to the other end, move the roots to the nose, make narrow canards, or change the overall wingspan.\n\nApply that SAME corrected main-wing geometry to BOTH perspective views and SIDE. In SIDE, the outboard main-wing end projects ahead of its root toward the nose. Preserve the designed integrated root shoulders; only blend their blade-facing boundary as needed. Keep the new shell's primary facets and all non-wing structures. Exactly two engines remain mounted one above the other; SIDE and REAR show the vertical pair and TOP has one centred overlapping footprint. Every part remains inside generous framing. Preserve title \"EP23 / EAGLE\" and view labels.\nPreserve the ONE high central fin exactly in count and basic form. Do not add a second upper fin.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-27c4ed8b-9ae6-4f80-adff-bf4b06072b81.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit. Correct the spacecraft sheet in image 1. Image 2 is the real original Eagle TOP/underside, specifically the forward-swept main-wing plan. Keep the newly designed monolithic fuselage, lower perimeter belt, shoulders, aft cargo mass, glass, engine scale, upper fin count, material colours and four-view composition from IMAGE 1. Keep the upper perspectives coloured and the lower SIDE/TOP in grey clay. Do not return the body to the stock original.

REQUIRED MAIN-WING SWEEP CORRECTION:
The current sheet incorrectly makes the two LARGE MAIN wings sweep BACK toward the engines. The Eagle's main wings must sweep FORWARD toward the blue cockpit. Re-shape only the OUTBOARD main-wing blades around their existing strong body-root attachments so their span extends outward AND forward. Keep their broad triangular chord, short root articulation seam, downturned outer bend and variant-specific clipped tips.

Precise check in the lower-right TOP, where the nose is LEFT and the engines are RIGHT:
- The UPPER outer main-wing tip must be LEFT of the position where that wing joins the fuselage.
- The LOWER outer main-wing tip must also be LEFT of its fuselage-root position.
- Put the two main-wing outer tips lengthwise alongside the FRONT THIRD of the fuselage, behind the glass, while their body roots remain around the middle/aft shoulder.
- The leading edge therefore travels diagonally outward and toward the NOSE. Do not create the current rearward delta-wing silhouette.
- The smaller LOWER TAILPLANES remain behind the main wings and sweep back toward the stern. They are a separate pair; do not reverse those.
- Do NOT flip the whole image, move the cockpit to the other end, move the roots to the nose, make narrow canards, or change the overall wingspan.

Apply that SAME corrected main-wing geometry to BOTH perspective views and SIDE. In SIDE, the outboard main-wing end projects ahead of its root toward the nose. Preserve the designed integrated root shoulders; only blend their blade-facing boundary as needed. Keep the new shell's primary facets and all non-wing structures. Exactly two engines remain mounted one above the other; SIDE and REAR show the vertical pair and TOP has one centred overlapping footprint. Every part remains inside generous framing. Preserve title "EP23 / EAGLE" and view labels.
Preserve the ONE high central fin exactly in count and basic form. Do not add a second upper fin.
```

## EP24_R1 — Два кормовых плеча

Два плеча от корней крыльев продолжаются назад по сторонам закрытой крыши и вырастают в основания симметричных верхних плоскостей. Нижние скосы кормы согласованы с этой парой.

Статус: Промежуточная поправка: вид сверху ещё расходится с направлением крыла на других ракурсах..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP24_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP24_R1.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-c0d14096-c2a1-4f11-9497-360145e77424.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-c0d14096-c2a1-4f11-9497-360145e77424.png)
SHA256: `087b41741bc13c5f812dfc77a20ef4a996e96ecf31be47bc3699a942e08218b2`; размер: [1536, 1024].

Наблюдения: Первое исправление изменило положение крыльев в перспективах/боковом виде, но верхний план не воспроизводит родную стреловидность надёжно. Нужна отдельная перерисовка TOP носом вверх по native плану. Ошибка двух двигателей поперёк на TOP исправлена: виден один центральный след.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-5bc17107-2c03-4948-a9a6-140dc78029e0.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-5bc17107-2c03-4948-a9a6-140dc78029e0.png) — `9f2b8c0c826518913bd474d48aa610c473828c67403c5bd1fa216203fb5243be`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit. Correct the spacecraft sheet in image 1. Image 2 is the real original Eagle TOP/underside, specifically the forward-swept main-wing plan. Keep the newly designed monolithic fuselage, lower perimeter belt, shoulders, aft cargo mass, glass, engine scale, upper fin count, material colours and four-view composition from IMAGE 1. Keep the upper perspectives coloured and the lower SIDE/TOP in grey clay. Do not return the body to the stock original.\n\nREQUIRED MAIN-WING SWEEP CORRECTION:\nThe current sheet incorrectly makes the two LARGE MAIN wings sweep BACK toward the engines. The Eagle's main wings must sweep FORWARD toward the blue cockpit. Re-shape only the OUTBOARD main-wing blades around their existing strong body-root attachments so their span extends outward AND forward. Keep their broad triangular chord, short root articulation seam, downturned outer bend and variant-specific clipped tips.\n\nPrecise check in the lower-right TOP, where the nose is LEFT and the engines are RIGHT:\n- The UPPER outer main-wing tip must be LEFT of the position where that wing joins the fuselage.\n- The LOWER outer main-wing tip must also be LEFT of its fuselage-root position.\n- Put the two main-wing outer tips lengthwise alongside the FRONT THIRD of the fuselage, behind the glass, while their body roots remain around the middle/aft shoulder.\n- The leading edge therefore travels diagonally outward and toward the NOSE. Do not create the current rearward delta-wing silhouette.\n- The smaller LOWER TAILPLANES remain behind the main wings and sweep back toward the stern. They are a separate pair; do not reverse those.\n- Do NOT flip the whole image, move the cockpit to the other end, move the roots to the nose, make narrow canards, or change the overall wingspan.\n\nApply that SAME corrected main-wing geometry to BOTH perspective views and SIDE. In SIDE, the outboard main-wing end projects ahead of its root toward the nose. Preserve the designed integrated root shoulders; only blend their blade-facing boundary as needed. Keep the new shell's primary facets and all non-wing structures. Exactly two engines remain mounted one above the other; SIDE and REAR show the vertical pair and TOP has one centred overlapping footprint. Every part remains inside generous framing. Preserve title \"EP24 / EAGLE\" and view labels.\nEP24 ADDITIONAL LOCAL TOP CORRECTION: its two engines are VERTICAL, as already correctly shown in REAR and SIDE. In true TOP one hides the other, producing a SINGLE narrow cylinder footprint on the centreline. Replace the two side-by-side cylinders currently drawn at the right edge of TOP with ONE centred upper-engine housing. Preserve both engines in the other views. Keep exactly two upper fins, side by side at the SAME longitudinal station; TOP shows their two equal-length parallel roots and SIDE their one overlapping profile.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-5bc17107-2c03-4948-a9a6-140dc78029e0.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit. Correct the spacecraft sheet in image 1. Image 2 is the real original Eagle TOP/underside, specifically the forward-swept main-wing plan. Keep the newly designed monolithic fuselage, lower perimeter belt, shoulders, aft cargo mass, glass, engine scale, upper fin count, material colours and four-view composition from IMAGE 1. Keep the upper perspectives coloured and the lower SIDE/TOP in grey clay. Do not return the body to the stock original.

REQUIRED MAIN-WING SWEEP CORRECTION:
The current sheet incorrectly makes the two LARGE MAIN wings sweep BACK toward the engines. The Eagle's main wings must sweep FORWARD toward the blue cockpit. Re-shape only the OUTBOARD main-wing blades around their existing strong body-root attachments so their span extends outward AND forward. Keep their broad triangular chord, short root articulation seam, downturned outer bend and variant-specific clipped tips.

Precise check in the lower-right TOP, where the nose is LEFT and the engines are RIGHT:
- The UPPER outer main-wing tip must be LEFT of the position where that wing joins the fuselage.
- The LOWER outer main-wing tip must also be LEFT of its fuselage-root position.
- Put the two main-wing outer tips lengthwise alongside the FRONT THIRD of the fuselage, behind the glass, while their body roots remain around the middle/aft shoulder.
- The leading edge therefore travels diagonally outward and toward the NOSE. Do not create the current rearward delta-wing silhouette.
- The smaller LOWER TAILPLANES remain behind the main wings and sweep back toward the stern. They are a separate pair; do not reverse those.
- Do NOT flip the whole image, move the cockpit to the other end, move the roots to the nose, make narrow canards, or change the overall wingspan.

Apply that SAME corrected main-wing geometry to BOTH perspective views and SIDE. In SIDE, the outboard main-wing end projects ahead of its root toward the nose. Preserve the designed integrated root shoulders; only blend their blade-facing boundary as needed. Keep the new shell's primary facets and all non-wing structures. Exactly two engines remain mounted one above the other; SIDE and REAR show the vertical pair and TOP has one centred overlapping footprint. Every part remains inside generous framing. Preserve title "EP24 / EAGLE" and view labels.
EP24 ADDITIONAL LOCAL TOP CORRECTION: its two engines are VERTICAL, as already correctly shown in REAR and SIDE. In true TOP one hides the other, producing a SINGLE narrow cylinder footprint on the centreline. Replace the two side-by-side cylinders currently drawn at the right edge of TOP with ONE centred upper-engine housing. Preserve both engines in the other views. Keep exactly two upper fins, side by side at the SAME longitudinal station; TOP shows their two equal-length parallel roots and SIDE their one overlapping profile.
```

## EP22_R2 — Сходящиеся плечи

Скулы корпуса переходят в мощные крыльевые плечи, которые сходятся к низкому широкому основанию одного высокого киля. Нижний пояс и кормовая грузовая часть связаны общей огранкой.

Статус: Отклонён пользователем вместе со всей серией: требуется острая и уверенная форма корпуса.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP22_R2.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP22_R2.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-da913041-d843-4ef0-8679-b46600cf2211.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-da913041-d843-4ef0-8679-b46600cf2211.png)
SHA256: `87e4d14510dacb98b1c1b180e7fc7afa465196a114b2e9e763f6185dda5ad869`; размер: [1536, 1024].

Наблюдения: Четыре полных вида. На TOP нос сверху, концы главных крыльев явно впереди корней; на SIDE конец главного крыла также перенесён вперёд. Цветные перспективы показывают один высокий киль и вертикальную пару двигателей. В однотонном виде различимы общие скулы/плечи, нижний пояс и кормовой объём. Сохраняется различие трактовки толщины и срезов крыла между видами; это концепт, а не геометрически согласованный чертёж.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-9566ab1a-26bc-45e5-8dbc-dee20e9741f3.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-9566ab1a-26bc-45e5-8dbc-dee20e9741f3.png) — `d4f9ac2771f52104c6a77327405a3d6f52d144c8c2e1b5879770e6ef1a40c3bc`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise diagram-view edit. Edit IMAGE 1, the EP22 concept sheet. IMAGE 2 contains the ORIGINAL EAGLE TOP VIEW on its LEFT. Copy the original MAIN-WING SWEEP RELATIONSHIP from that view exactly. Preserve the modified monolithic body, material style, fin count and glass of image 1.\n\nPRIMARY EDIT: REPLACE ONLY THE LOWER-RIGHT \"SHAPE / TOP\" VIEW.\nDraw a TRUE ORTHOGRAPHIC TOP view with the BLUE COCKPIT POINTING UP toward the TOP of that panel and the engine pointing DOWN toward its BOTTOM. Rotate this one view into the same orientation as the original top view in image 2. Keep the whole ship within that panel.\nThe two large main wings are FORWARD SWEPT like the native Eagle in image 2:\n- Their ROOTS meet the body around the middle/aft half, BELOW the outer tips on the page.\n- Their left and right OUTER TIPS reach UP toward the cockpit, above the entire root attachment.\n- Think of a broad forward-reaching open V: left tip up-left, right tip up-right, both roots further down the body.\n- On the panel, each wing's outer tip is around the forward THIRD of the hull's length; the root is around the rear HALF. The nose remains ahead of all wings.\n- Preserve the broad triangular chord and downturned clipped wing ends from the existing design. Do not draw the familiar rearward jet-aircraft delta wing.\n- The two SMALLER LOWER TAILPLANES remain further DOWN toward the engines, behind the main-wing roots, pointing out and aft.\n\nApproximate page placement for clarity on the 1536 by 1024 sheet, for THIS lower-right panel only:\nCockpit near (1170, 550), aft engine near (1170, 945).\nMain-wing root strips near x=1110 and x=1230 over y=750 to y=850.\nMain-wing outer tips near (930, 650) and (1410, 650): clearly ABOVE both root strips, toward the cockpit.\nThese are layout guides, not dimension text to print. Do not add arrows, labels or coordinate markings.\nReproject the SAME modified fuselage shell, shoulders, lower belt and fin bases from image 1. Keep this panel uniformly grey clay, blue glass, dark engine opening, with no decorative texture lines.\nExactly TWO engines remain stacked vertically in the ship: the TOP view shows only ONE central overlapping cylinder footprint. Keep the other views' two vertical cylinders. There is exactly ONE high central fin; its top projection is a single thin longitudinal blade.\n\nKeep the upper FRONT and REAR perspectives, title \"EP22 / EAGLE\", background and overall sheet framing unchanged. SECOND LOCAL EDIT, LOWER-LEFT SIDE ONLY: preserve the entire body and tail, but correct the large outboard main-wing blade so its downturned tip is FORWARD toward the nose (left), not by the engines (right). Keep its attachment around the middle/aft shoulder near (500,750), and place the visible downturned outer end around (220,840), clearly LEFT of its attachment. Blend that blade into the existing root, preserving broad chord and downward tip bend. Do not alter the smaller lower tailplane, hull, glass or fin.\nThe result remains a complete four-view concept sheet of the same spacecraft, not a new variant.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-9566ab1a-26bc-45e5-8dbc-dee20e9741f3.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise diagram-view edit. Edit IMAGE 1, the EP22 concept sheet. IMAGE 2 contains the ORIGINAL EAGLE TOP VIEW on its LEFT. Copy the original MAIN-WING SWEEP RELATIONSHIP from that view exactly. Preserve the modified monolithic body, material style, fin count and glass of image 1.

PRIMARY EDIT: REPLACE ONLY THE LOWER-RIGHT "SHAPE / TOP" VIEW.
Draw a TRUE ORTHOGRAPHIC TOP view with the BLUE COCKPIT POINTING UP toward the TOP of that panel and the engine pointing DOWN toward its BOTTOM. Rotate this one view into the same orientation as the original top view in image 2. Keep the whole ship within that panel.
The two large main wings are FORWARD SWEPT like the native Eagle in image 2:
- Their ROOTS meet the body around the middle/aft half, BELOW the outer tips on the page.
- Their left and right OUTER TIPS reach UP toward the cockpit, above the entire root attachment.
- Think of a broad forward-reaching open V: left tip up-left, right tip up-right, both roots further down the body.
- On the panel, each wing's outer tip is around the forward THIRD of the hull's length; the root is around the rear HALF. The nose remains ahead of all wings.
- Preserve the broad triangular chord and downturned clipped wing ends from the existing design. Do not draw the familiar rearward jet-aircraft delta wing.
- The two SMALLER LOWER TAILPLANES remain further DOWN toward the engines, behind the main-wing roots, pointing out and aft.

Approximate page placement for clarity on the 1536 by 1024 sheet, for THIS lower-right panel only:
Cockpit near (1170, 550), aft engine near (1170, 945).
Main-wing root strips near x=1110 and x=1230 over y=750 to y=850.
Main-wing outer tips near (930, 650) and (1410, 650): clearly ABOVE both root strips, toward the cockpit.
These are layout guides, not dimension text to print. Do not add arrows, labels or coordinate markings.
Reproject the SAME modified fuselage shell, shoulders, lower belt and fin bases from image 1. Keep this panel uniformly grey clay, blue glass, dark engine opening, with no decorative texture lines.
Exactly TWO engines remain stacked vertically in the ship: the TOP view shows only ONE central overlapping cylinder footprint. Keep the other views' two vertical cylinders. There is exactly ONE high central fin; its top projection is a single thin longitudinal blade.

Keep the upper FRONT and REAR perspectives, title "EP22 / EAGLE", background and overall sheet framing unchanged. SECOND LOCAL EDIT, LOWER-LEFT SIDE ONLY: preserve the entire body and tail, but correct the large outboard main-wing blade so its downturned tip is FORWARD toward the nose (left), not by the engines (right). Keep its attachment around the middle/aft shoulder near (500,750), and place the visible downturned outer end around (220,840), clearly LEFT of its attachment. Blend that blade into the existing root, preserving broad chord and downward tip bend. Do not alter the smaller lower tailplane, hull, glass or fin.
The result remains a complete four-view concept sheet of the same spacecraft, not a new variant.
```

## EP23_R2 — Выраженный нижний пояс

Более острый продольный профиль: непрерывный нижний пояс формирует подбородок, поднимается к корме и переходит в скосы грузового объёма; верхние плечи и один киль подчинены этой общей линии.

Статус: Отклонён пользователем вместе со всей серией: требуется острая и уверенная форма корпуса.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP23_R2.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP23_R2.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-ba1983ec-deef-4713-8291-3b7ba2f55630.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-ba1983ec-deef-4713-8291-3b7ba2f55630.png)
SHA256: `dd64f298dbedcadbfd98c91a4f94fb880f5600f77565d2185a43938b928b9c2b`; размер: [1536, 1024].

Наблюдения: Четыре полных вида. На TOP нос сверху, основные крылья направлены вперёд, нижние хвостовые плоскости остаются сзади; виден один совмещённый след вертикальной пары двигателей. Один высокий киль. На SIDE и в перспективах читается нижняя окантовка и отдельный кормовой объём, корпус имеет крупные непрерывные поверхности. Мелкие переходы и толщины различаются по видам; это концепт, а не проверенная модель.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-f6dd6d2d-9ab3-47bd-9928-145527415692.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-f6dd6d2d-9ab3-47bd-9928-145527415692.png) — `fd8fd4efece118c4c26212fe16abcb03fe1d2a891d214d1b6e6ce17d3c341833`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise diagram-view edit. Edit IMAGE 1, the EP23 concept sheet. IMAGE 2 contains the ORIGINAL EAGLE TOP VIEW on its LEFT. Copy the original MAIN-WING SWEEP RELATIONSHIP from that view exactly. Preserve the modified monolithic body, material style, fin count and glass of image 1.\n\nPRIMARY EDIT: REPLACE ONLY THE LOWER-RIGHT \"SHAPE / TOP\" VIEW.\nDraw a TRUE ORTHOGRAPHIC TOP view with the BLUE COCKPIT POINTING UP toward the TOP of that panel and the engine pointing DOWN toward its BOTTOM. Rotate this one view into the same orientation as the original top view in image 2. Keep the whole ship within that panel.\nThe two large main wings are FORWARD SWEPT like the native Eagle in image 2:\n- Their ROOTS meet the body around the middle/aft half, BELOW the outer tips on the page.\n- Their left and right OUTER TIPS reach UP toward the cockpit, above the entire root attachment.\n- Think of a broad forward-reaching open V: left tip up-left, right tip up-right, both roots further down the body.\n- On the panel, each wing's outer tip is around the forward THIRD of the hull's length; the root is around the rear HALF. The nose remains ahead of all wings.\n- Preserve the broad triangular chord and downturned clipped wing ends from the existing design. Do not draw the familiar rearward jet-aircraft delta wing.\n- The two SMALLER LOWER TAILPLANES remain further DOWN toward the engines, behind the main-wing roots, pointing out and aft.\n\nApproximate page placement for clarity on the 1536 by 1024 sheet, for THIS lower-right panel only:\nCockpit near (1170, 550), aft engine near (1170, 945).\nMain-wing root strips near x=1110 and x=1230 over y=750 to y=850.\nMain-wing outer tips near (930, 650) and (1410, 650): clearly ABOVE both root strips, toward the cockpit.\nThese are layout guides, not dimension text to print. Do not add arrows, labels or coordinate markings.\nReproject the SAME modified fuselage shell, shoulders, lower belt and fin bases from image 1. Keep this panel uniformly grey clay, blue glass, dark engine opening, with no decorative texture lines.\nExactly TWO engines remain stacked vertically in the ship: the TOP view shows only ONE central overlapping cylinder footprint. Keep the other views' two vertical cylinders. There is exactly ONE high central fin; its top projection is a single thin longitudinal blade.\n\nKeep the upper FRONT and REAR perspectives, title \"EP23 / EAGLE\", background and overall sheet framing unchanged. Keep the existing lower-left SIDE view unchanged; its main-wing tip already projects toward the nose. Only the TOP panel needs this correction.\nThe result remains a complete four-view concept sheet of the same spacecraft, not a new variant.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-f6dd6d2d-9ab3-47bd-9928-145527415692.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise diagram-view edit. Edit IMAGE 1, the EP23 concept sheet. IMAGE 2 contains the ORIGINAL EAGLE TOP VIEW on its LEFT. Copy the original MAIN-WING SWEEP RELATIONSHIP from that view exactly. Preserve the modified monolithic body, material style, fin count and glass of image 1.

PRIMARY EDIT: REPLACE ONLY THE LOWER-RIGHT "SHAPE / TOP" VIEW.
Draw a TRUE ORTHOGRAPHIC TOP view with the BLUE COCKPIT POINTING UP toward the TOP of that panel and the engine pointing DOWN toward its BOTTOM. Rotate this one view into the same orientation as the original top view in image 2. Keep the whole ship within that panel.
The two large main wings are FORWARD SWEPT like the native Eagle in image 2:
- Their ROOTS meet the body around the middle/aft half, BELOW the outer tips on the page.
- Their left and right OUTER TIPS reach UP toward the cockpit, above the entire root attachment.
- Think of a broad forward-reaching open V: left tip up-left, right tip up-right, both roots further down the body.
- On the panel, each wing's outer tip is around the forward THIRD of the hull's length; the root is around the rear HALF. The nose remains ahead of all wings.
- Preserve the broad triangular chord and downturned clipped wing ends from the existing design. Do not draw the familiar rearward jet-aircraft delta wing.
- The two SMALLER LOWER TAILPLANES remain further DOWN toward the engines, behind the main-wing roots, pointing out and aft.

Approximate page placement for clarity on the 1536 by 1024 sheet, for THIS lower-right panel only:
Cockpit near (1170, 550), aft engine near (1170, 945).
Main-wing root strips near x=1110 and x=1230 over y=750 to y=850.
Main-wing outer tips near (930, 650) and (1410, 650): clearly ABOVE both root strips, toward the cockpit.
These are layout guides, not dimension text to print. Do not add arrows, labels or coordinate markings.
Reproject the SAME modified fuselage shell, shoulders, lower belt and fin bases from image 1. Keep this panel uniformly grey clay, blue glass, dark engine opening, with no decorative texture lines.
Exactly TWO engines remain stacked vertically in the ship: the TOP view shows only ONE central overlapping cylinder footprint. Keep the other views' two vertical cylinders. There is exactly ONE high central fin; its top projection is a single thin longitudinal blade.

Keep the upper FRONT and REAR perspectives, title "EP23 / EAGLE", background and overall sheet framing unchanged. Keep the existing lower-left SIDE view unchanged; its main-wing tip already projects toward the nose. Only the TOP panel needs this correction.
The result remains a complete four-view concept sheet of the same spacecraft, not a new variant.
```

## EP24_R2 — Два кормовых плеча

Два плеча от корней крыльев продолжаются назад по сторонам закрытой крыши и вырастают в основания симметричных верхних плоскостей. Нижние скосы кормы согласованы с этой парой.

Статус: Отклонён пользователем вместе со всей серией: требуется острая и уверенная форма корпуса.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_10\EP24_R2.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_10/EP24_R2.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-b54840f6-4d0c-41fa-8742-495b4836e9ca.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-b54840f6-4d0c-41fa-8742-495b4836e9ca.png)
SHA256: `1d4fb3e9ae2224c83eed6e17cf3aa4b915c8799aebf3afa0375e72604adadf62`; размер: [1536, 1024].

Наблюдения: Четыре полных вида. На TOP основные крылья направлены вперёд, два киля расположены поперечной симметричной парой, двигатели дают один центральный след. В цветных перспективах видны две верхние плоскости и два двигателя друг над другом. Плечи корпуса продолжаются в основания парного хвоста; центральная крыша закрыта. Точные сопряжения оснований и поверхность стекла не подтверждены геометрией.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-c0d14096-c2a1-4f11-9497-360145e77424.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-c0d14096-c2a1-4f11-9497-360145e77424.png) — `087b41741bc13c5f812dfc77a20ef4a996e96ecf31be47bc3699a942e08218b2`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise diagram-view edit. Edit IMAGE 1, the EP24 concept sheet. IMAGE 2 contains the ORIGINAL EAGLE TOP VIEW on its LEFT. Copy the original MAIN-WING SWEEP RELATIONSHIP from that view exactly. Preserve the modified monolithic body, material style, fin count and glass of image 1.\n\nPRIMARY EDIT: REPLACE ONLY THE LOWER-RIGHT \"SHAPE / TOP\" VIEW.\nDraw a TRUE ORTHOGRAPHIC TOP view with the BLUE COCKPIT POINTING UP toward the TOP of that panel and the engine pointing DOWN toward its BOTTOM. Rotate this one view into the same orientation as the original top view in image 2. Keep the whole ship within that panel.\nThe two large main wings are FORWARD SWEPT like the native Eagle in image 2:\n- Their ROOTS meet the body around the middle/aft half, BELOW the outer tips on the page.\n- Their left and right OUTER TIPS reach UP toward the cockpit, above the entire root attachment.\n- Think of a broad forward-reaching open V: left tip up-left, right tip up-right, both roots further down the body.\n- On the panel, each wing's outer tip is around the forward THIRD of the hull's length; the root is around the rear HALF. The nose remains ahead of all wings.\n- Preserve the broad triangular chord and downturned clipped wing ends from the existing design. Do not draw the familiar rearward jet-aircraft delta wing.\n- The two SMALLER LOWER TAILPLANES remain further DOWN toward the engines, behind the main-wing roots, pointing out and aft.\n\nApproximate page placement for clarity on the 1536 by 1024 sheet, for THIS lower-right panel only:\nCockpit near (1170, 550), aft engine near (1170, 945).\nMain-wing root strips near x=1110 and x=1230 over y=750 to y=850.\nMain-wing outer tips near (930, 650) and (1410, 650): clearly ABOVE both root strips, toward the cockpit.\nThese are layout guides, not dimension text to print. Do not add arrows, labels or coordinate markings.\nReproject the SAME modified fuselage shell, shoulders, lower belt and fin bases from image 1. Keep this panel uniformly grey clay, blue glass, dark engine opening, with no decorative texture lines.\nExactly TWO engines remain stacked vertically in the ship: the TOP view shows only ONE central overlapping cylinder footprint. Keep the other views' two vertical cylinders. There are exactly TWO upper fins, side by side at the SAME longitudinal station; show two parallel equal-length fin-root footprints symmetrically around the centreline.\n\nKeep the upper FRONT and REAR perspectives, title \"EP24 / EAGLE\", background and overall sheet framing unchanged. Keep the existing lower-left SIDE view unchanged; its main-wing tip already projects toward the nose. Only the TOP panel needs this correction.\nThe result remains a complete four-view concept sheet of the same spacecraft, not a new variant.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-c0d14096-c2a1-4f11-9497-360145e77424.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise diagram-view edit. Edit IMAGE 1, the EP24 concept sheet. IMAGE 2 contains the ORIGINAL EAGLE TOP VIEW on its LEFT. Copy the original MAIN-WING SWEEP RELATIONSHIP from that view exactly. Preserve the modified monolithic body, material style, fin count and glass of image 1.

PRIMARY EDIT: REPLACE ONLY THE LOWER-RIGHT "SHAPE / TOP" VIEW.
Draw a TRUE ORTHOGRAPHIC TOP view with the BLUE COCKPIT POINTING UP toward the TOP of that panel and the engine pointing DOWN toward its BOTTOM. Rotate this one view into the same orientation as the original top view in image 2. Keep the whole ship within that panel.
The two large main wings are FORWARD SWEPT like the native Eagle in image 2:
- Their ROOTS meet the body around the middle/aft half, BELOW the outer tips on the page.
- Their left and right OUTER TIPS reach UP toward the cockpit, above the entire root attachment.
- Think of a broad forward-reaching open V: left tip up-left, right tip up-right, both roots further down the body.
- On the panel, each wing's outer tip is around the forward THIRD of the hull's length; the root is around the rear HALF. The nose remains ahead of all wings.
- Preserve the broad triangular chord and downturned clipped wing ends from the existing design. Do not draw the familiar rearward jet-aircraft delta wing.
- The two SMALLER LOWER TAILPLANES remain further DOWN toward the engines, behind the main-wing roots, pointing out and aft.

Approximate page placement for clarity on the 1536 by 1024 sheet, for THIS lower-right panel only:
Cockpit near (1170, 550), aft engine near (1170, 945).
Main-wing root strips near x=1110 and x=1230 over y=750 to y=850.
Main-wing outer tips near (930, 650) and (1410, 650): clearly ABOVE both root strips, toward the cockpit.
These are layout guides, not dimension text to print. Do not add arrows, labels or coordinate markings.
Reproject the SAME modified fuselage shell, shoulders, lower belt and fin bases from image 1. Keep this panel uniformly grey clay, blue glass, dark engine opening, with no decorative texture lines.
Exactly TWO engines remain stacked vertically in the ship: the TOP view shows only ONE central overlapping cylinder footprint. Keep the other views' two vertical cylinders. There are exactly TWO upper fins, side by side at the SAME longitudinal station; show two parallel equal-length fin-root footprints symmetrically around the centreline.

Keep the upper FRONT and REAR perspectives, title "EP24 / EAGLE", background and overall sheet framing unchanged. Keep the existing lower-left SIDE view unchanged; its main-wing tip already projects toward the nose. Only the TOP panel needs this correction.
The result remains a complete four-view concept sheet of the same spacecraft, not a new variant.
```

