# EP36: парное оперение Eagle и версии Falcon/Hawk

2026-12-04. Встроенный image_gen.imagegen. Число фактических вызовов: 5.
EP48–EP50: три варианта верхней пары на корпусе EP36. EP51: Falcon с одним килем и двумя двигателями. EP52: Hawk без киля, с одним двигателем.

Обычные текстуры Civilian; меняется конструкция. Пиратский рескин и новая шероховатость не создавались.
Весь набор EP48–EP52 выбран пользователем 4 декабря 2026; дальнейшая работа отложена до возвращения к теме. EP48–EP50 — три сохранённых варианта Eagle, единственный финальный хвост пока не выбран. EP51 — Falcon, EP52 — Hawk. Основа семейства — EP36. Точное стекло и механизмы сверяются при моделировании.
Исходные PNG сохранены без редактирования кодом.
Seed, quality и размер не задавались параметрами; transparent_background=false. Размер листа задан словами в промпте.

Журнал этапа: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_13\README.md](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_13/README.md)

Источник Eagle / ge_fighter6: [D:\Games\FL_MOD\DATA\ships\civilian\cv_vheavy_fighter\civ_elite.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_vheavy_fighter/civ_elite.cmp)
SHA256: `c4a564b359a636a18e1c7ab2c55aafe5c37d106a4274fe8e37eaeaab266075b6`.

Источник Falcon / ge_fighter5: [D:\Games\FL_MOD\DATA\ships\civilian\cv_elite\cv_elite.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_elite/cv_elite.cmp)
SHA256: `f5619b59f2c6f451dbc293d85456bca8ce9397b486db420d96cd9d32c7792dc8`.

Источник Hawk / ge_fighter4: [D:\Games\FL_MOD\DATA\ships\civilian\cv_fighter\cv_fighter.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_fighter/cv_fighter.cmp)
SHA256: `084b59c411d8dde27b4fc8c3f5e1bc27db127f84dfd7946db8af2f35bd6e1219`.

## EP48 — Eagle — сближенная пара верхних килей

Корпус EP36 сохраняется; два сближенных киля стоят на общем низком основании.

Статус: Выбран в составе набора EP48–EP52; вернёмся к нему позже.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_13\EP48.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_13/EP48.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-1fee2932-a7b8-4587-81c9-7a62fdd7a33a.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-1fee2932-a7b8-4587-81c9-7a62fdd7a33a.png)
SHA256: `8c94f97d3e7d9b4fce4a61820ca6a720d382eddcab302333b6ed2cb7699f14f9`; размер: [1536, 1024].

Наблюдения: Четыре полных вида. Сближенная верхняя пара, низкое общее основание, корпус и основные крылья близки EP36; нижняя пара и два вертикальных двигателя сохранены. На TOP кили симметричны. SIDE слегка перспективный: плоскости показаны со сдвигом, а не строгим наложением. Заданные 75% высоты старого киля не подтверждены измерением; фактически пара остаётся высокой.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_12\EP36.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png) — `ded3e82aaf658d4a4e3944b754e5a442dbb7624269bdec21e4e32233bcf0410a`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE edited version of the complete EP36 Eagle design sheet. Input1 is the actual EDIT TARGET and preferred parent. Preserve its whole angular body, nose cheeks, lower rim, side service fields, broad main wings, lower tailplane pair, engine surround and ordinary muted olive/brown-grey materials. The requested change is to replace its ONE upper fin with TWO upper fins and adjust only their necessary LOW supporting roots.\n\nInput2 is the real existing glass surface: its outline, proportions and pilot scale are invariant. Input3 is the native plan/underside; input4 the native front/rear, supporting structure and correct forward wing sweep. Do not copy the stock hull over EP36.\n\nTWIN UPPER TAIL:\nExactly two separate upper fin panels, symmetric left and right at the SAME fore-aft position. They are side by side, never one behind the other. In SIDE they largely overlap. Two corresponding low solid roots must grow from the existing rear roof. Keep the central roof CLOSED; no channel, hole, open cage or large raised pedestal. The rest of EP36's body must remain recognizable and unchanged in shape, not become a generic new hull. Keep its firm sharp facets and moderate detail.\n\nKEEP:\nThe original blue-grey glass, the EP36 forward cheeks and long angular lower rim, broad forward-swept main wings with downturned outer ends, substantial separate lower tailplanes of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. On TOP nose points UP, exhaust DOWN: main wing tips lie ABOVE and FORWARD of the entire wing-root attachment. Rear shows one engine above the other; top shows one overlapping footprint. Fixed roots meet the folding main blades at one clear seam. All views fully deployed. Equipment pads remain empty.\n\nPRESENTATION:\nA static fictional spacecraft model study, no action scene. Landscape 3:2 sheet, four entire coloured views of the SAME ship: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose-up lower right. Every tip visible. Match EP36 rendering, native Civilian colours, neutral pale background and clear planar shading. Retain the detailed but buildable balance: major facets and medium recesses, flat panel graphics, not raised borders on every small panel. No added scene or extra text beyond the ID and view labels.\n\nVARIATION:\nEP48: a compact pair of parallel swept upper fins near the centerline, separated by a clear gap. Their root centers are about one third of the local fuselage width apart. Each fin is roughly three quarters the height of the old single fin, with its same crisp swept profile and a modestly clipped top. Use one low broad shared polygonal foundation fitted to the EXISTING roof; no major widening of the hull. The pair is on the SAME fore-aft station and the middle roof remains closed. Preserve all EP36 wing and lower-tail shapes. Title exactly \"EP48 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE edited version of the complete EP36 Eagle design sheet. Input1 is the actual EDIT TARGET and preferred parent. Preserve its whole angular body, nose cheeks, lower rim, side service fields, broad main wings, lower tailplane pair, engine surround and ordinary muted olive/brown-grey materials. The requested change is to replace its ONE upper fin with TWO upper fins and adjust only their necessary LOW supporting roots.

Input2 is the real existing glass surface: its outline, proportions and pilot scale are invariant. Input3 is the native plan/underside; input4 the native front/rear, supporting structure and correct forward wing sweep. Do not copy the stock hull over EP36.

TWIN UPPER TAIL:
Exactly two separate upper fin panels, symmetric left and right at the SAME fore-aft position. They are side by side, never one behind the other. In SIDE they largely overlap. Two corresponding low solid roots must grow from the existing rear roof. Keep the central roof CLOSED; no channel, hole, open cage or large raised pedestal. The rest of EP36's body must remain recognizable and unchanged in shape, not become a generic new hull. Keep its firm sharp facets and moderate detail.

KEEP:
The original blue-grey glass, the EP36 forward cheeks and long angular lower rim, broad forward-swept main wings with downturned outer ends, substantial separate lower tailplanes of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. On TOP nose points UP, exhaust DOWN: main wing tips lie ABOVE and FORWARD of the entire wing-root attachment. Rear shows one engine above the other; top shows one overlapping footprint. Fixed roots meet the folding main blades at one clear seam. All views fully deployed. Equipment pads remain empty.

PRESENTATION:
A static fictional spacecraft model study, no action scene. Landscape 3:2 sheet, four entire coloured views of the SAME ship: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose-up lower right. Every tip visible. Match EP36 rendering, native Civilian colours, neutral pale background and clear planar shading. Retain the detailed but buildable balance: major facets and medium recesses, flat panel graphics, not raised borders on every small panel. No added scene or extra text beyond the ID and view labels.

VARIATION:
EP48: a compact pair of parallel swept upper fins near the centerline, separated by a clear gap. Their root centers are about one third of the local fuselage width apart. Each fin is roughly three quarters the height of the old single fin, with its same crisp swept profile and a modestly clipped top. Use one low broad shared polygonal foundation fitted to the EXISTING roof; no major widening of the hull. The pair is on the SAME fore-aft station and the middle roof remains closed. Preserve all EP36 wing and lower-tail shapes. Title exactly "EP48 / EAGLE".
```

## EP49 — Eagle — разнесённые верхние основания

Два прямых киля вынесены к краям кормовых плеч EP36, центральная крыша остаётся закрытой.

Статус: Выбран в составе набора EP48–EP52; вернёмся к нему позже.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_13\EP49.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_13/EP49.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-740947aa-b2ad-438f-bcca-3430231e8a5e.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-740947aa-b2ad-438f-bcca-3430231e8a5e.png)
SHA256: `75a9ea2798892e000357962f045ae121b7fcb1bb57d98a5c5c4778c72fb04013`; размер: [1536, 1024].

Наблюдения: Четыре полных вида. Верхние кили стоят шире, на кормовых плечах, крыша между ними закрыта. Сохраняются нижняя хвостовая пара, широкие основные крылья и два вертикально расположенных двигателя. В SIDE оба киля разнесены графически, поэтому его нельзя использовать как строгую ортографическую проекцию. EP36 остаётся источником корпуса.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_12\EP36.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png) — `ded3e82aaf658d4a4e3944b754e5a442dbb7624269bdec21e4e32233bcf0410a`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE edited version of the complete EP36 Eagle design sheet. Input1 is the actual EDIT TARGET and preferred parent. Preserve its whole angular body, nose cheeks, lower rim, side service fields, broad main wings, lower tailplane pair, engine surround and ordinary muted olive/brown-grey materials. The requested change is to replace its ONE upper fin with TWO upper fins and adjust only their necessary LOW supporting roots.\n\nInput2 is the real existing glass surface: its outline, proportions and pilot scale are invariant. Input3 is the native plan/underside; input4 the native front/rear, supporting structure and correct forward wing sweep. Do not copy the stock hull over EP36.\n\nTWIN UPPER TAIL:\nExactly two separate upper fin panels, symmetric left and right at the SAME fore-aft position. They are side by side, never one behind the other. In SIDE they largely overlap. Two corresponding low solid roots must grow from the existing rear roof. Keep the central roof CLOSED; no channel, hole, open cage or large raised pedestal. The rest of EP36's body must remain recognizable and unchanged in shape, not become a generic new hull. Keep its firm sharp facets and moderate detail.\n\nKEEP:\nThe original blue-grey glass, the EP36 forward cheeks and long angular lower rim, broad forward-swept main wings with downturned outer ends, substantial separate lower tailplanes of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. On TOP nose points UP, exhaust DOWN: main wing tips lie ABOVE and FORWARD of the entire wing-root attachment. Rear shows one engine above the other; top shows one overlapping footprint. Fixed roots meet the folding main blades at one clear seam. All views fully deployed. Equipment pads remain empty.\n\nPRESENTATION:\nA static fictional spacecraft model study, no action scene. Landscape 3:2 sheet, four entire coloured views of the SAME ship: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose-up lower right. Every tip visible. Match EP36 rendering, native Civilian colours, neutral pale background and clear planar shading. Retain the detailed but buildable balance: major facets and medium recesses, flat panel graphics, not raised borders on every small panel. No added scene or extra text beyond the ID and view labels.\n\nVARIATION:\nEP49: two upright swept upper fins placed farther apart, on the outside edges of the EXISTING aft roof shoulders, without increasing hull width. Each has a separate low angular wedge root continuing the shoulder surface. Same fore-aft position, about two thirds of the local fuselage width between root centers. Fin height about seventy percent of the original single fin; slightly broader chord near the root, clipped top. The shared middle roof is a calm closed solid plane. No tail booms, large base tower or third central fin. Keep all other EP36 geometry. Title exactly \"EP49 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE edited version of the complete EP36 Eagle design sheet. Input1 is the actual EDIT TARGET and preferred parent. Preserve its whole angular body, nose cheeks, lower rim, side service fields, broad main wings, lower tailplane pair, engine surround and ordinary muted olive/brown-grey materials. The requested change is to replace its ONE upper fin with TWO upper fins and adjust only their necessary LOW supporting roots.

Input2 is the real existing glass surface: its outline, proportions and pilot scale are invariant. Input3 is the native plan/underside; input4 the native front/rear, supporting structure and correct forward wing sweep. Do not copy the stock hull over EP36.

TWIN UPPER TAIL:
Exactly two separate upper fin panels, symmetric left and right at the SAME fore-aft position. They are side by side, never one behind the other. In SIDE they largely overlap. Two corresponding low solid roots must grow from the existing rear roof. Keep the central roof CLOSED; no channel, hole, open cage or large raised pedestal. The rest of EP36's body must remain recognizable and unchanged in shape, not become a generic new hull. Keep its firm sharp facets and moderate detail.

KEEP:
The original blue-grey glass, the EP36 forward cheeks and long angular lower rim, broad forward-swept main wings with downturned outer ends, substantial separate lower tailplanes of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. On TOP nose points UP, exhaust DOWN: main wing tips lie ABOVE and FORWARD of the entire wing-root attachment. Rear shows one engine above the other; top shows one overlapping footprint. Fixed roots meet the folding main blades at one clear seam. All views fully deployed. Equipment pads remain empty.

PRESENTATION:
A static fictional spacecraft model study, no action scene. Landscape 3:2 sheet, four entire coloured views of the SAME ship: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose-up lower right. Every tip visible. Match EP36 rendering, native Civilian colours, neutral pale background and clear planar shading. Retain the detailed but buildable balance: major facets and medium recesses, flat panel graphics, not raised borders on every small panel. No added scene or extra text beyond the ID and view labels.

VARIATION:
EP49: two upright swept upper fins placed farther apart, on the outside edges of the EXISTING aft roof shoulders, without increasing hull width. Each has a separate low angular wedge root continuing the shoulder surface. Same fore-aft position, about two thirds of the local fuselage width between root centers. Fin height about seventy percent of the original single fin; slightly broader chord near the root, clipped top. The shared middle roof is a calm closed solid plane. No tail booms, large base tower or third central fin. Keep all other EP36 geometry. Title exactly "EP49 / EAGLE".
```

## EP50 — Eagle — наклонённая наружу пара

Два чуть более широких киля слегка разведены наружу и связаны компактными гранёными корнями.

Статус: Выбран в составе набора EP48–EP52; вернёмся к нему позже.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_13\EP50.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_13/EP50.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-9a9e37a7-bc3f-4798-bf56-03e10e2dbc66.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-9a9e37a7-bc3f-4798-bf56-03e10e2dbc66.png)
SHA256: `da019f7c812cec0ad734024a2ee6ffea4cefd40d9d7e1b4a044e0a47d08037c7`; размер: [1536, 1024].

Наблюдения: Четыре полных вида. Две верхние плоскости наклонены наружу, опоры низкие, крыша закрыта; основные крылья, нижняя пара и два вертикальных двигателя сохранены. Наклон визуально сильнее заданных примерно 12 градусов; точного угла из арта не утверждаем. На SIDE заметна перспектива. Это вариант статической формы, новая анимация не задана.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_12\EP36.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png) — `ded3e82aaf658d4a4e3944b754e5a442dbb7624269bdec21e4e32233bcf0410a`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE edited version of the complete EP36 Eagle design sheet. Input1 is the actual EDIT TARGET and preferred parent. Preserve its whole angular body, nose cheeks, lower rim, side service fields, broad main wings, lower tailplane pair, engine surround and ordinary muted olive/brown-grey materials. The requested change is to replace its ONE upper fin with TWO upper fins and adjust only their necessary LOW supporting roots.\n\nInput2 is the real existing glass surface: its outline, proportions and pilot scale are invariant. Input3 is the native plan/underside; input4 the native front/rear, supporting structure and correct forward wing sweep. Do not copy the stock hull over EP36.\n\nTWIN UPPER TAIL:\nExactly two separate upper fin panels, symmetric left and right at the SAME fore-aft position. They are side by side, never one behind the other. In SIDE they largely overlap. Two corresponding low solid roots must grow from the existing rear roof. Keep the central roof CLOSED; no channel, hole, open cage or large raised pedestal. The rest of EP36's body must remain recognizable and unchanged in shape, not become a generic new hull. Keep its firm sharp facets and moderate detail.\n\nKEEP:\nThe original blue-grey glass, the EP36 forward cheeks and long angular lower rim, broad forward-swept main wings with downturned outer ends, substantial separate lower tailplanes of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. On TOP nose points UP, exhaust DOWN: main wing tips lie ABOVE and FORWARD of the entire wing-root attachment. Rear shows one engine above the other; top shows one overlapping footprint. Fixed roots meet the folding main blades at one clear seam. All views fully deployed. Equipment pads remain empty.\n\nPRESENTATION:\nA static fictional spacecraft model study, no action scene. Landscape 3:2 sheet, four entire coloured views of the SAME ship: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose-up lower right. Every tip visible. Match EP36 rendering, native Civilian colours, neutral pale background and clear planar shading. Retain the detailed but buildable balance: major facets and medium recesses, flat panel graphics, not raised borders on every small panel. No added scene or extra text beyond the ID and view labels.\n\nVARIATION:\nEP50: a matched pair of upper fins gently canted OUTWARD by about twelve degrees: their tops farther apart than their bases. Same fore-aft position, medium spacing, each blade about seventy percent of the old single fin height with a slightly broader swept chord and one clipped top corner. The two short solid faceted roots merge into the existing rear shoulders; center roof closed. The cant should read clearly in the REAR 3/4 without becoming a horizontal extra wing pair. Preserve EP36's original hull, nose, main wings, lower tailplanes and vertical engines. Title exactly \"EP50 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE edited version of the complete EP36 Eagle design sheet. Input1 is the actual EDIT TARGET and preferred parent. Preserve its whole angular body, nose cheeks, lower rim, side service fields, broad main wings, lower tailplane pair, engine surround and ordinary muted olive/brown-grey materials. The requested change is to replace its ONE upper fin with TWO upper fins and adjust only their necessary LOW supporting roots.

Input2 is the real existing glass surface: its outline, proportions and pilot scale are invariant. Input3 is the native plan/underside; input4 the native front/rear, supporting structure and correct forward wing sweep. Do not copy the stock hull over EP36.

TWIN UPPER TAIL:
Exactly two separate upper fin panels, symmetric left and right at the SAME fore-aft position. They are side by side, never one behind the other. In SIDE they largely overlap. Two corresponding low solid roots must grow from the existing rear roof. Keep the central roof CLOSED; no channel, hole, open cage or large raised pedestal. The rest of EP36's body must remain recognizable and unchanged in shape, not become a generic new hull. Keep its firm sharp facets and moderate detail.

KEEP:
The original blue-grey glass, the EP36 forward cheeks and long angular lower rim, broad forward-swept main wings with downturned outer ends, substantial separate lower tailplanes of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. On TOP nose points UP, exhaust DOWN: main wing tips lie ABOVE and FORWARD of the entire wing-root attachment. Rear shows one engine above the other; top shows one overlapping footprint. Fixed roots meet the folding main blades at one clear seam. All views fully deployed. Equipment pads remain empty.

PRESENTATION:
A static fictional spacecraft model study, no action scene. Landscape 3:2 sheet, four entire coloured views of the SAME ship: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose-up lower right. Every tip visible. Match EP36 rendering, native Civilian colours, neutral pale background and clear planar shading. Retain the detailed but buildable balance: major facets and medium recesses, flat panel graphics, not raised borders on every small panel. No added scene or extra text beyond the ID and view labels.

VARIATION:
EP50: a matched pair of upper fins gently canted OUTWARD by about twelve degrees: their tops farther apart than their bases. Same fore-aft position, medium spacing, each blade about seventy percent of the old single fin height with a slightly broader swept chord and one clipped top corner. The two short solid faceted roots merge into the existing rear shoulders; center roof closed. The cant should read clearly in the REAR 3/4 without becoming a horizontal extra wing pair. Preserve EP36's original hull, nose, main wings, lower tailplanes and vertical engines. Title exactly "EP50 / EAGLE".
```

## EP51 — Falcon — младшая версия EP36

Более короткая корма, два вертикальных двигателя, один верхний киль и отсутствие нижнего хвостового яруса; общий корпусный язык EP36.

Статус: Выбран в составе набора EP48–EP52; вернёмся к нему позже.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_13\EP51.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_13/EP51.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-c2037696-45cb-4c9d-acfe-676464266e71.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-c2037696-45cb-4c9d-acfe-676464266e71.png)
SHA256: `0f03b8eac4adfed83c0eb859fdc3a145c3c70208d6331affb893566937f2bb88`; размер: [1536, 1024].

Наблюдения: Четыре полных вида Falcon. Один верхний киль и два вертикальных двигателя видны согласованно; нижняя хвостовая пара Eagle отсутствует. Сохранены семейные скулы, нижний пояс, широкие передненаправленные крылья и средние боковые поля обслуживания. Корма компактнее Eagle. На листе нет отдельного вида снизу, поэтому закрытая baydoor и её зазоры не проверены.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_12\EP36.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png) — `ded3e82aaf658d4a4e3944b754e5a442dbb7624269bdec21e4e32233bcf0410a`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\elite\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/elite/native_flight.jpg) — `0d83a708ee6cb1ebbccce4908dd794e6f1e21559e9756773943b571c92f85375`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\bird_series.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/bird_series.jpg) — `5a257a2a1a0e0eaa2084732f3b717b772484b74c151b809153bbee0741cded58`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: stylized-concept.\nDesign ONE junior member of the Freelancer Hawk/Falcon/Eagle family, derived from the user's preferred EP36 whole-body design. A static fictional spacecraft model study with no action scene.\n\nINPUT ROLES:\n1. EP36 is the family DESIGN LANGUAGE: preserve its recognisable faceted solid cheeks around the glass, sharply defined lower encircling rim, sloping radiator field above a broad side service panel, wide angular wing shoulders and restrained native flat triangular panel motifs. Use a coherent reworked shell, not separate armour patches.\n2. Native blue-grey glass only: preserve the exact surface outline, proportions and pilot scale. All three native birds use the same glass; a junior ship must not have a uniformly shrunken canopy.\n3. The TARGET junior ship's actual native flight views: authoritative CLASS layout, engine count, absence/presence of upper and lower fins, shorter stern and wing geometry.\n4. Native Hawk/Falcon/Eagle at the same scale: learn their hierarchy and proportions. This sheet shows only the requested target ship.\n\nFAMILY GEOMETRY:\nKeep the forward-swept BROAD main-wing plan and downward outer bend. On TOP, nose UP, exhaust DOWN: outer main wing tips lie above and ahead of the entire root attachment. Their span remains comparable to the family, not a narrow mini-wing. The junior body is shorter at the rear than Eagle, native length about 15.18 versus Eagle 17.40, with the same glass and approximately the same main wingspan; do not shrink the entire EP36 uniformly.\nUse SHARP confident planes, wedges and a few clear structural steps in the EP36 vocabulary. Medium detail, purposeful side service fields and louvres; fine rivets and triangular panel artwork stay mostly flat texture. Maintain a distinct lower hull rim and a compact underside service/cargo volume, not a full-depth swollen box.\nOne seam marks fixed wing root to folding main blade. All views deployed. A small CLOSED underside hatch belongs to the junior ship; leave its area structurally clear, do not draw a giant bay or open hatch. Empty small equipment pads, ordinary muted olive/brown-grey Civilian surface colours, same blue-grey glass.\n\nLAYOUT:\nLandscape 3:2 sheet with four consistent COMPLETE coloured views: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose UP lower right. Entire ship in every view, at useful size, neutral pale background. Crisp game-asset concept painting matching EP36. No extra scene, other ships or explanatory paragraphs. Keep the requested class arrangement identical in ALL views.\n\nTARGET CLASS:\nEP51 / FALCON (ge_fighter5): exactly TWO compact round engines vertically above one another at the stern and ONE tall swept upper fin. There are NO separate lower tailplanes and NO Eagle-style extra aft wing pair, in any view. Keep the main wings broad and forward-swept. Use EP36's strong nose cheeks, low sharp chin and wing shoulders, but shorten the rear body and remove the heavy lower-tail carrier completely. Close that region with a compact faceted stern/service block appropriate to the native Falcon. The single tall fin has the EP36 angular profile and a long LOW integrated root. It must look like the intermediate member of the EP36 family, not an Eagle with two hidden tail wings. Rear must clearly show only the two MAIN wings, one upper fin and two vertically stacked engines. Title exactly \"EP51 / FALCON\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/elite/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/bird_series.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: stylized-concept.
Design ONE junior member of the Freelancer Hawk/Falcon/Eagle family, derived from the user's preferred EP36 whole-body design. A static fictional spacecraft model study with no action scene.

INPUT ROLES:
1. EP36 is the family DESIGN LANGUAGE: preserve its recognisable faceted solid cheeks around the glass, sharply defined lower encircling rim, sloping radiator field above a broad side service panel, wide angular wing shoulders and restrained native flat triangular panel motifs. Use a coherent reworked shell, not separate armour patches.
2. Native blue-grey glass only: preserve the exact surface outline, proportions and pilot scale. All three native birds use the same glass; a junior ship must not have a uniformly shrunken canopy.
3. The TARGET junior ship's actual native flight views: authoritative CLASS layout, engine count, absence/presence of upper and lower fins, shorter stern and wing geometry.
4. Native Hawk/Falcon/Eagle at the same scale: learn their hierarchy and proportions. This sheet shows only the requested target ship.

FAMILY GEOMETRY:
Keep the forward-swept BROAD main-wing plan and downward outer bend. On TOP, nose UP, exhaust DOWN: outer main wing tips lie above and ahead of the entire root attachment. Their span remains comparable to the family, not a narrow mini-wing. The junior body is shorter at the rear than Eagle, native length about 15.18 versus Eagle 17.40, with the same glass and approximately the same main wingspan; do not shrink the entire EP36 uniformly.
Use SHARP confident planes, wedges and a few clear structural steps in the EP36 vocabulary. Medium detail, purposeful side service fields and louvres; fine rivets and triangular panel artwork stay mostly flat texture. Maintain a distinct lower hull rim and a compact underside service/cargo volume, not a full-depth swollen box.
One seam marks fixed wing root to folding main blade. All views deployed. A small CLOSED underside hatch belongs to the junior ship; leave its area structurally clear, do not draw a giant bay or open hatch. Empty small equipment pads, ordinary muted olive/brown-grey Civilian surface colours, same blue-grey glass.

LAYOUT:
Landscape 3:2 sheet with four consistent COMPLETE coloured views: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose UP lower right. Entire ship in every view, at useful size, neutral pale background. Crisp game-asset concept painting matching EP36. No extra scene, other ships or explanatory paragraphs. Keep the requested class arrangement identical in ALL views.

TARGET CLASS:
EP51 / FALCON (ge_fighter5): exactly TWO compact round engines vertically above one another at the stern and ONE tall swept upper fin. There are NO separate lower tailplanes and NO Eagle-style extra aft wing pair, in any view. Keep the main wings broad and forward-swept. Use EP36's strong nose cheeks, low sharp chin and wing shoulders, but shorten the rear body and remove the heavy lower-tail carrier completely. Close that region with a compact faceted stern/service block appropriate to the native Falcon. The single tall fin has the EP36 angular profile and a long LOW integrated root. It must look like the intermediate member of the EP36 family, not an Eagle with two hidden tail wings. Rear must clearly show only the two MAIN wings, one upper fin and two vertically stacked engines. Title exactly "EP51 / FALCON".
```

## EP52 — Hawk — низкая версия с одним двигателем

Низкая корма, один двигатель, без верхнего и нижнего хвостового оперения; скулы, нижний пояс и крыло родственны EP36.

Статус: Выбран в составе набора EP48–EP52; вернёмся к нему позже.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_13\EP52.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_13/EP52.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-eb4d4bf0-dcad-4b70-96b1-572af2b9e501.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-eb4d4bf0-dcad-4b70-96b1-572af2b9e501.png)
SHA256: `bf7fb3debfe32697ff57804ca1f94e4455715aeee14deb590d70d831c5193df0`; размер: [1536, 1024].

Наблюдения: Четыре полных вида Hawk. Один двигатель, низкая спинка, нет верхних килей и нижней хвостовой пары; широкие основные крылья направлены вперёд и перегнуты вниз. Скулы, нижняя окантовка и боковые поля родственны EP36. Отдельного вида снизу нет, baydoor и ход механизма не проверены. Единый физический масштаб стекла и точная длина не подтверждены измерением рисунка.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_12\EP36.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png) — `ded3e82aaf658d4a4e3944b754e5a442dbb7624269bdec21e4e32233bcf0410a`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/fighter/native_flight.jpg) — `f64336382f5ea21ddd7777c6fd37d48ca1da25553fefd1211022dd956e5e3c41`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\bird_series.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/bird_series.jpg) — `5a257a2a1a0e0eaa2084732f3b717b772484b74c151b809153bbee0741cded58`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: stylized-concept.\nDesign ONE junior member of the Freelancer Hawk/Falcon/Eagle family, derived from the user's preferred EP36 whole-body design. A static fictional spacecraft model study with no action scene.\n\nINPUT ROLES:\n1. EP36 is the family DESIGN LANGUAGE: preserve its recognisable faceted solid cheeks around the glass, sharply defined lower encircling rim, sloping radiator field above a broad side service panel, wide angular wing shoulders and restrained native flat triangular panel motifs. Use a coherent reworked shell, not separate armour patches.\n2. Native blue-grey glass only: preserve the exact surface outline, proportions and pilot scale. All three native birds use the same glass; a junior ship must not have a uniformly shrunken canopy.\n3. The TARGET junior ship's actual native flight views: authoritative CLASS layout, engine count, absence/presence of upper and lower fins, shorter stern and wing geometry.\n4. Native Hawk/Falcon/Eagle at the same scale: learn their hierarchy and proportions. This sheet shows only the requested target ship.\n\nFAMILY GEOMETRY:\nKeep the forward-swept BROAD main-wing plan and downward outer bend. On TOP, nose UP, exhaust DOWN: outer main wing tips lie above and ahead of the entire root attachment. Their span remains comparable to the family, not a narrow mini-wing. The junior body is shorter at the rear than Eagle, native length about 15.18 versus Eagle 17.40, with the same glass and approximately the same main wingspan; do not shrink the entire EP36 uniformly.\nUse SHARP confident planes, wedges and a few clear structural steps in the EP36 vocabulary. Medium detail, purposeful side service fields and louvres; fine rivets and triangular panel artwork stay mostly flat texture. Maintain a distinct lower hull rim and a compact underside service/cargo volume, not a full-depth swollen box.\nOne seam marks fixed wing root to folding main blade. All views deployed. A small CLOSED underside hatch belongs to the junior ship; leave its area structurally clear, do not draw a giant bay or open hatch. Empty small equipment pads, ordinary muted olive/brown-grey Civilian surface colours, same blue-grey glass.\n\nLAYOUT:\nLandscape 3:2 sheet with four consistent COMPLETE coloured views: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose UP lower right. Entire ship in every view, at useful size, neutral pale background. Crisp game-asset concept painting matching EP36. No extra scene, other ships or explanatory paragraphs. Keep the requested class arrangement identical in ALL views.\n\nTARGET CLASS:\nEP52 / HAWK (ge_fighter4): exactly ONE compact circular engine at the center of the short stern. ZERO upper vertical fins, ZERO lower tailplanes, ZERO extra aft wing pairs. The only projecting flight surfaces are the two broad forward-swept MAIN wings with downturned outer ends. Keep the roof low with a modest angular spine or service ledge, never a tall fin pedestal or two small substitute fins. Use EP36's sharp solid nose cheeks and lower rim at full native glass scale, then a lighter shallower rear body around the single engine. Main-wing roots remain substantial crisp wedges in the family style but somewhat less massive than the Eagle. A compact lower service volume can remain; do not retain the empty mount for a removed second engine. The rear view must clearly show ONE engine and the two MAIN wings only. This is the lowest, shortest-profile member of the same EP36 family, not a tiny uniformly scaled Eagle. Title exactly \"EP52 / HAWK\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_12/EP36.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/bird_series.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: stylized-concept.
Design ONE junior member of the Freelancer Hawk/Falcon/Eagle family, derived from the user's preferred EP36 whole-body design. A static fictional spacecraft model study with no action scene.

INPUT ROLES:
1. EP36 is the family DESIGN LANGUAGE: preserve its recognisable faceted solid cheeks around the glass, sharply defined lower encircling rim, sloping radiator field above a broad side service panel, wide angular wing shoulders and restrained native flat triangular panel motifs. Use a coherent reworked shell, not separate armour patches.
2. Native blue-grey glass only: preserve the exact surface outline, proportions and pilot scale. All three native birds use the same glass; a junior ship must not have a uniformly shrunken canopy.
3. The TARGET junior ship's actual native flight views: authoritative CLASS layout, engine count, absence/presence of upper and lower fins, shorter stern and wing geometry.
4. Native Hawk/Falcon/Eagle at the same scale: learn their hierarchy and proportions. This sheet shows only the requested target ship.

FAMILY GEOMETRY:
Keep the forward-swept BROAD main-wing plan and downward outer bend. On TOP, nose UP, exhaust DOWN: outer main wing tips lie above and ahead of the entire root attachment. Their span remains comparable to the family, not a narrow mini-wing. The junior body is shorter at the rear than Eagle, native length about 15.18 versus Eagle 17.40, with the same glass and approximately the same main wingspan; do not shrink the entire EP36 uniformly.
Use SHARP confident planes, wedges and a few clear structural steps in the EP36 vocabulary. Medium detail, purposeful side service fields and louvres; fine rivets and triangular panel artwork stay mostly flat texture. Maintain a distinct lower hull rim and a compact underside service/cargo volume, not a full-depth swollen box.
One seam marks fixed wing root to folding main blade. All views deployed. A small CLOSED underside hatch belongs to the junior ship; leave its area structurally clear, do not draw a giant bay or open hatch. Empty small equipment pads, ordinary muted olive/brown-grey Civilian surface colours, same blue-grey glass.

LAYOUT:
Landscape 3:2 sheet with four consistent COMPLETE coloured views: FRONT 3/4 upper left, REAR 3/4 upper right, SIDE lower left, TOP nose UP lower right. Entire ship in every view, at useful size, neutral pale background. Crisp game-asset concept painting matching EP36. No extra scene, other ships or explanatory paragraphs. Keep the requested class arrangement identical in ALL views.

TARGET CLASS:
EP52 / HAWK (ge_fighter4): exactly ONE compact circular engine at the center of the short stern. ZERO upper vertical fins, ZERO lower tailplanes, ZERO extra aft wing pairs. The only projecting flight surfaces are the two broad forward-swept MAIN wings with downturned outer ends. Keep the roof low with a modest angular spine or service ledge, never a tall fin pedestal or two small substitute fins. Use EP36's sharp solid nose cheeks and lower rim at full native glass scale, then a lighter shallower rear body around the single engine. Main-wing roots remain substantial crisp wedges in the family style but somewhat less massive than the Eagle. A compact lower service volume can remain; do not retain the empty mount for a removed second engine. The rear view must clearly show ONE engine and the two MAIN wings only. This is the lowest, shortest-profile member of the same EP36 family, not a tiny uniformly scaled Eagle. Title exactly "EP52 / HAWK".
```

