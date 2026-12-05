# Eagle EP25 / EP26 / EP27 — острые уверенные формы

2026-12-04. Встроенный image_gen.imagegen. Число фактических вызовов: 3.
Новая серия после отказа от EP22–EP24: крупные резкие переломы корпуса, клиновидные корни крыльев, выраженная нижняя огранка и кормовая ступень.

Обычные текстуры Civilian; меняется конструкция. Пиратский рескин и новая шероховатость не создавались.
Пользователь отметил «уже лучше» и запросил 20 вариантов развития. Направление EP25–EP27 поддержано; конкретный вариант для моделирования пока не выбран. Четыре полных вида на лист.
Исходные PNG сохранены без редактирования кодом.
Seed, quality и размер не задавались параметрами; transparent_background=false. Размер листа задан словами в промпте.

Журнал этапа: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_11\README.md](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_11/README.md)

Источник Eagle: [D:\Games\FL_MOD\DATA\ships\civilian\cv_vheavy_fighter\civ_elite.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_vheavy_fighter/civ_elite.cmp)
SHA256: `c4a564b359a636a18e1c7ab2c55aafe5c37d106a4274fe8e37eaeaab266075b6`.

## EP25 — Гранёные плечи и высокий киль

Резкий уступ вдоль крыши переходит в клиновидные корни крыльев; к корме плечи сходятся в широкое основание одиночного киля. Нижняя огранка поддерживает те же углы.

Статус: Направление поддержано пользователем; финального выбора нет.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_11\EP25.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_11/EP25.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-2d4d0c95-25ba-45ee-b975-402c22094c2f.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-2d4d0c95-25ba-45ee-b975-402c22094c2f.png)
SHA256: `a428ab769170659dff625e12972db62ea56ce1eb407dff5be01b13216e9d8817`; размер: [1536, 1024].

Наблюдения: Просмотрены четыре полных цветных вида. Крупный уступ вдоль крыши и клиновидное плечо читаются в переднем/заднем ракурсах; есть один высокий киль и гранёный кормовой обвод вокруг двух вертикальных двигателей. TOP носом вверх, главные крылья направлены вперёд. Оружия нет, малые площадки остаются. Нижний пояс и кормовая ступень различимы, но не столь сильно изменены, как верх. Панельные линии местами выглядят рельефными: их не следует автоматически моделировать. Точное стекло, одинаковая толщина крыла во всех видах и шарниры не проверены.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\hull_detail.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg) — `cd5f8b0b43664a1222fdf75411e16fa5b5553a3973e659be85b63bd48663c058`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_07\EP16_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP16_R1.png) — `0b5db27d8426d4e7eb02f36daec0e60e2ae16ca08d361ea0ff6d06844246ffa4`.
5. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: stylized-concept.\nAsset: a complete Freelancer Eagle alternative combat spacecraft design sheet, one new design shown consistently in four views. This is a whole-body redesign of the specific native Eagle, still immediately recognizable as Eagle.\n\nREFERENCE ROLES:\n1. Native Eagle deployed: authoritative identity, proportions, wing tiers, engine arrangement and ordinary Civilian material style.\n2. Native plan and underside: authoritative wing outline and forward sweep.\n3. Native hull detail: authoritative glass placement, rising lower rim, aft ventral cargo step, long roof-side cornice.\n4. Earlier EP16: secondary reference for assertive angular industrial character ONLY. Discard its guns, repeated raised panel frames, dense armour quilting and any inconsistent orthographic wing direction.\n5. Existing glass alone: preserve this exact blue-grey glass outline, surface proportions and scale; surrounding hull and frame may change.\n\nPRIMARY ART DIRECTION:\nThe user rejected a sleek smoothed edition. Shapes must be SHARP, DECISIVE, WEIGHTY and FACETED. Sculpt a coherent custom body: strong long planar chines, distinct angular steps, wedge-shaped structural shoulders, an unmistakable aft belly/cargo step. Corners are abrupt with narrow practical edge bevels. Keep purposeful differences in levels and thickness. It must look fabricated as one deliberately restyled ship, not a smooth capsule and not armour patches glued onto an unchanged fuselage. Give the main hull actual bold cross-section changes; do not merely draw more panel lines. Expressiveness must survive removing the texture.\n\nKEEP:\nThe native slender lengthwise fuselage, broad main wings with a down-bent outer section, large separate LOWER tailplane pair of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. Fighter scale and native glass scale. Body may become modestly wider at structural roots; do not turn it into a freighter. Only empty small equipment pads, no mounted weapons.\nMain wings sweep FORWARD. In the TOP view, NOSE points UP and engines DOWN. Main wing root attachment occupies the middle/rear half; outer main wing tips lie ABOVE and FORWARD of the root attachment, toward the front third, like native image 2. Smaller lower tailplanes remain aft. Top shows ONE central engine footprint, since engines overlap vertically. Do not copy the aft-swept TOP error from image 4.\nAll views fully deployed. Preserve a clear single functional hinge seam between each fixed wing root and the folding outer wing.\n\nBUILDABLE DETAIL:\nUse large joined angular volumes and a few broad shallow recesses. Integrate the main wing roots and tail roots into the body cross-sections. Broad sides can retain one large native-style service recess and a louvered field. Native triangular panel graphics, rivets, fine grilles and X patterns are mostly flat texture. There should be medium-scale articulation, not a blank minimalist hull. No exposed tubes, open frames, filigree, dense greebles, many nested bevels, dangling strips, saw teeth or added spikes.\n\nPRESENTATION:\nLandscape 3:2 sheet, readable front 3/4 at upper left and rear 3/4 at upper right, full SIDE lower left, full TOP nose-up lower right. Every view is the SAME entire ship with no cropping, at useful size. ALL FOUR views coloured, muted ordinary Civilian olive/brown-grey panels, blue-grey native glass. Only mild native texture roughness, not pirate paint or exaggerated rust. Crisp game-production concept painting with clearly shaded planar faces and firm edges, restrained neutral light grey background, balanced lighting revealing the lower structure. Avoid smooth glossy product-render finish. Small labels FRONT 3/4, REAR 3/4, SIDE, TOP. No ornamental scene.\n\nSPECIFIC DESIGN FOR THIS SHEET:\nEP25. One high dorsal fin. The defining body change is a pair of angular shoulders that become wider toward the main wing roots. Each shoulder has a broad flat sloping face, one sharp upper longitudinal ridge and one definite overhanging ledge above a dark native vent field. The forward cheeks start immediately behind the unchanged glass and change plane abruptly as they enter the shoulder; no smoothly blended neck. The shoulders converge aft into a low wide trapezoidal pedestal for the single tall fin, ending at a crisp polygonal collar around the vertically stacked engines. The lower hull rim has a distinct thin upper edge, broad diagonal lower face and a sharp rise toward the aft cargo block. The wing base is substantial but quickly tapers into the broad folding wing. Give the forward-swept main wing a single clipped corner on its tip and a clear downward outer bend; echo this clipped edge on the lower tailplanes. Keep the ship lean between the shoulders. The new form should feel chiseled and more purposeful than the original. Title: \"EP25 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP16_R1.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: stylized-concept.
Asset: a complete Freelancer Eagle alternative combat spacecraft design sheet, one new design shown consistently in four views. This is a whole-body redesign of the specific native Eagle, still immediately recognizable as Eagle.

REFERENCE ROLES:
1. Native Eagle deployed: authoritative identity, proportions, wing tiers, engine arrangement and ordinary Civilian material style.
2. Native plan and underside: authoritative wing outline and forward sweep.
3. Native hull detail: authoritative glass placement, rising lower rim, aft ventral cargo step, long roof-side cornice.
4. Earlier EP16: secondary reference for assertive angular industrial character ONLY. Discard its guns, repeated raised panel frames, dense armour quilting and any inconsistent orthographic wing direction.
5. Existing glass alone: preserve this exact blue-grey glass outline, surface proportions and scale; surrounding hull and frame may change.

PRIMARY ART DIRECTION:
The user rejected a sleek smoothed edition. Shapes must be SHARP, DECISIVE, WEIGHTY and FACETED. Sculpt a coherent custom body: strong long planar chines, distinct angular steps, wedge-shaped structural shoulders, an unmistakable aft belly/cargo step. Corners are abrupt with narrow practical edge bevels. Keep purposeful differences in levels and thickness. It must look fabricated as one deliberately restyled ship, not a smooth capsule and not armour patches glued onto an unchanged fuselage. Give the main hull actual bold cross-section changes; do not merely draw more panel lines. Expressiveness must survive removing the texture.

KEEP:
The native slender lengthwise fuselage, broad main wings with a down-bent outer section, large separate LOWER tailplane pair of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. Fighter scale and native glass scale. Body may become modestly wider at structural roots; do not turn it into a freighter. Only empty small equipment pads, no mounted weapons.
Main wings sweep FORWARD. In the TOP view, NOSE points UP and engines DOWN. Main wing root attachment occupies the middle/rear half; outer main wing tips lie ABOVE and FORWARD of the root attachment, toward the front third, like native image 2. Smaller lower tailplanes remain aft. Top shows ONE central engine footprint, since engines overlap vertically. Do not copy the aft-swept TOP error from image 4.
All views fully deployed. Preserve a clear single functional hinge seam between each fixed wing root and the folding outer wing.

BUILDABLE DETAIL:
Use large joined angular volumes and a few broad shallow recesses. Integrate the main wing roots and tail roots into the body cross-sections. Broad sides can retain one large native-style service recess and a louvered field. Native triangular panel graphics, rivets, fine grilles and X patterns are mostly flat texture. There should be medium-scale articulation, not a blank minimalist hull. No exposed tubes, open frames, filigree, dense greebles, many nested bevels, dangling strips, saw teeth or added spikes.

PRESENTATION:
Landscape 3:2 sheet, readable front 3/4 at upper left and rear 3/4 at upper right, full SIDE lower left, full TOP nose-up lower right. Every view is the SAME entire ship with no cropping, at useful size. ALL FOUR views coloured, muted ordinary Civilian olive/brown-grey panels, blue-grey native glass. Only mild native texture roughness, not pirate paint or exaggerated rust. Crisp game-production concept painting with clearly shaded planar faces and firm edges, restrained neutral light grey background, balanced lighting revealing the lower structure. Avoid smooth glossy product-render finish. Small labels FRONT 3/4, REAR 3/4, SIDE, TOP. No ornamental scene.

SPECIFIC DESIGN FOR THIS SHEET:
EP25. One high dorsal fin. The defining body change is a pair of angular shoulders that become wider toward the main wing roots. Each shoulder has a broad flat sloping face, one sharp upper longitudinal ridge and one definite overhanging ledge above a dark native vent field. The forward cheeks start immediately behind the unchanged glass and change plane abruptly as they enter the shoulder; no smoothly blended neck. The shoulders converge aft into a low wide trapezoidal pedestal for the single tall fin, ending at a crisp polygonal collar around the vertically stacked engines. The lower hull rim has a distinct thin upper edge, broad diagonal lower face and a sharp rise toward the aft cargo block. The wing base is substantial but quickly tapers into the broad folding wing. Give the forward-swept main wing a single clipped corner on its tip and a clear downward outer bend; echo this clipped edge on the lower tailplanes. Keep the ship lean between the shoulders. The new form should feel chiseled and more purposeful than the original. Title: "EP25 / EAGLE".
```

## EP26 — Ломаный нижний пояс и кормовой уступ

Корпус строится вокруг острой нижней окантовки с переломом к корме. Грузовой объём образует самостоятельную гранёную ступень; верхние плечи компактнее.

Статус: Направление поддержано пользователем; финального выбора нет.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_11\EP26.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_11/EP26.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-d1f7e2c6-665a-41ae-8939-247d0b525249.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-d1f7e2c6-665a-41ae-8939-247d0b525249.png)
SHA256: `62a279d99b198c92b0a3134d9851216e6a059c7c0930372153d3f57ce6411fca`; размер: [1536, 1024].

Наблюдения: Четыре полных цветных вида, вертикальная пара двигателей и правильное направление главных крыльев на TOP. Нижний пояс получил острый профиль и передний скос, задний грузовой блок имеет отдельную наклонную стенку; корни крыла и киля чётко ступенчатые. Установленных пушек нет. Контур киля на SIDE имеет выемку, не столь явно показанную в перспективах; это локальное расхождение концепта, не подтверждённая деталь модели. Стыки на крыльях не доказывают число подвижных секций.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\hull_detail.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg) — `cd5f8b0b43664a1222fdf75411e16fa5b5553a3973e659be85b63bd48663c058`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_07\EP16_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP16_R1.png) — `0b5db27d8426d4e7eb02f36daec0e60e2ae16ca08d361ea0ff6d06844246ffa4`.
5. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: stylized-concept.\nAsset: a complete Freelancer Eagle alternative combat spacecraft design sheet, one new design shown consistently in four views. This is a whole-body redesign of the specific native Eagle, still immediately recognizable as Eagle.\n\nREFERENCE ROLES:\n1. Native Eagle deployed: authoritative identity, proportions, wing tiers, engine arrangement and ordinary Civilian material style.\n2. Native plan and underside: authoritative wing outline and forward sweep.\n3. Native hull detail: authoritative glass placement, rising lower rim, aft ventral cargo step, long roof-side cornice.\n4. Earlier EP16: secondary reference for assertive angular industrial character ONLY. Discard its guns, repeated raised panel frames, dense armour quilting and any inconsistent orthographic wing direction.\n5. Existing glass alone: preserve this exact blue-grey glass outline, surface proportions and scale; surrounding hull and frame may change.\n\nPRIMARY ART DIRECTION:\nThe user rejected a sleek smoothed edition. Shapes must be SHARP, DECISIVE, WEIGHTY and FACETED. Sculpt a coherent custom body: strong long planar chines, distinct angular steps, wedge-shaped structural shoulders, an unmistakable aft belly/cargo step. Corners are abrupt with narrow practical edge bevels. Keep purposeful differences in levels and thickness. It must look fabricated as one deliberately restyled ship, not a smooth capsule and not armour patches glued onto an unchanged fuselage. Give the main hull actual bold cross-section changes; do not merely draw more panel lines. Expressiveness must survive removing the texture.\n\nKEEP:\nThe native slender lengthwise fuselage, broad main wings with a down-bent outer section, large separate LOWER tailplane pair of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. Fighter scale and native glass scale. Body may become modestly wider at structural roots; do not turn it into a freighter. Only empty small equipment pads, no mounted weapons.\nMain wings sweep FORWARD. In the TOP view, NOSE points UP and engines DOWN. Main wing root attachment occupies the middle/rear half; outer main wing tips lie ABOVE and FORWARD of the root attachment, toward the front third, like native image 2. Smaller lower tailplanes remain aft. Top shows ONE central engine footprint, since engines overlap vertically. Do not copy the aft-swept TOP error from image 4.\nAll views fully deployed. Preserve a clear single functional hinge seam between each fixed wing root and the folding outer wing.\n\nBUILDABLE DETAIL:\nUse large joined angular volumes and a few broad shallow recesses. Integrate the main wing roots and tail roots into the body cross-sections. Broad sides can retain one large native-style service recess and a louvered field. Native triangular panel graphics, rivets, fine grilles and X patterns are mostly flat texture. There should be medium-scale articulation, not a blank minimalist hull. No exposed tubes, open frames, filigree, dense greebles, many nested bevels, dangling strips, saw teeth or added spikes.\n\nPRESENTATION:\nLandscape 3:2 sheet, readable front 3/4 at upper left and rear 3/4 at upper right, full SIDE lower left, full TOP nose-up lower right. Every view is the SAME entire ship with no cropping, at useful size. ALL FOUR views coloured, muted ordinary Civilian olive/brown-grey panels, blue-grey native glass. Only mild native texture roughness, not pirate paint or exaggerated rust. Crisp game-production concept painting with clearly shaded planar faces and firm edges, restrained neutral light grey background, balanced lighting revealing the lower structure. Avoid smooth glossy product-render finish. Small labels FRONT 3/4, REAR 3/4, SIDE, TOP. No ornamental scene.\n\nSPECIFIC DESIGN FOR THIS SHEET:\nEP26. One high dorsal fin. This is a different coherent body kit organized around the lower chine, not a copy of EP25. Keep a narrower stepped roof; make the bottom belt a strong faceted edge that wraps tightly below the original glass, follows a straight diagonal toward midship, then changes direction in ONE pronounced angular elbow toward the stern. This line bounds the body, not an added rail or pipe. The aft cargo volume is a compact hexagonal lower block with a visibly inclined front bulkhead and chamfered flanks, not a full-length swollen belly. Those flanks form the roots of the substantial lower tailplanes. The main wings sit on compact blunt-wedge shoulders above this elbow, leaving the tall native side service field visible. Use a straight broad cut in the main-wing trailing edge and a clipped forward-facing tip with a downward outer segment. Its top plan must retain the native forward-V sweep. The one tall fin rises from a long angular roof plinth with a sloping forward face and abrupt aft end, no giant pedestal. The rear engine mount is a simple narrow vertical double-lobed collar; two engines are above/below each other. Distinct hard plane transitions and a strong stepped underside, but not a freighter or a floating armoured bus. Title: \"EP26 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP16_R1.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: stylized-concept.
Asset: a complete Freelancer Eagle alternative combat spacecraft design sheet, one new design shown consistently in four views. This is a whole-body redesign of the specific native Eagle, still immediately recognizable as Eagle.

REFERENCE ROLES:
1. Native Eagle deployed: authoritative identity, proportions, wing tiers, engine arrangement and ordinary Civilian material style.
2. Native plan and underside: authoritative wing outline and forward sweep.
3. Native hull detail: authoritative glass placement, rising lower rim, aft ventral cargo step, long roof-side cornice.
4. Earlier EP16: secondary reference for assertive angular industrial character ONLY. Discard its guns, repeated raised panel frames, dense armour quilting and any inconsistent orthographic wing direction.
5. Existing glass alone: preserve this exact blue-grey glass outline, surface proportions and scale; surrounding hull and frame may change.

PRIMARY ART DIRECTION:
The user rejected a sleek smoothed edition. Shapes must be SHARP, DECISIVE, WEIGHTY and FACETED. Sculpt a coherent custom body: strong long planar chines, distinct angular steps, wedge-shaped structural shoulders, an unmistakable aft belly/cargo step. Corners are abrupt with narrow practical edge bevels. Keep purposeful differences in levels and thickness. It must look fabricated as one deliberately restyled ship, not a smooth capsule and not armour patches glued onto an unchanged fuselage. Give the main hull actual bold cross-section changes; do not merely draw more panel lines. Expressiveness must survive removing the texture.

KEEP:
The native slender lengthwise fuselage, broad main wings with a down-bent outer section, large separate LOWER tailplane pair of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. Fighter scale and native glass scale. Body may become modestly wider at structural roots; do not turn it into a freighter. Only empty small equipment pads, no mounted weapons.
Main wings sweep FORWARD. In the TOP view, NOSE points UP and engines DOWN. Main wing root attachment occupies the middle/rear half; outer main wing tips lie ABOVE and FORWARD of the root attachment, toward the front third, like native image 2. Smaller lower tailplanes remain aft. Top shows ONE central engine footprint, since engines overlap vertically. Do not copy the aft-swept TOP error from image 4.
All views fully deployed. Preserve a clear single functional hinge seam between each fixed wing root and the folding outer wing.

BUILDABLE DETAIL:
Use large joined angular volumes and a few broad shallow recesses. Integrate the main wing roots and tail roots into the body cross-sections. Broad sides can retain one large native-style service recess and a louvered field. Native triangular panel graphics, rivets, fine grilles and X patterns are mostly flat texture. There should be medium-scale articulation, not a blank minimalist hull. No exposed tubes, open frames, filigree, dense greebles, many nested bevels, dangling strips, saw teeth or added spikes.

PRESENTATION:
Landscape 3:2 sheet, readable front 3/4 at upper left and rear 3/4 at upper right, full SIDE lower left, full TOP nose-up lower right. Every view is the SAME entire ship with no cropping, at useful size. ALL FOUR views coloured, muted ordinary Civilian olive/brown-grey panels, blue-grey native glass. Only mild native texture roughness, not pirate paint or exaggerated rust. Crisp game-production concept painting with clearly shaded planar faces and firm edges, restrained neutral light grey background, balanced lighting revealing the lower structure. Avoid smooth glossy product-render finish. Small labels FRONT 3/4, REAR 3/4, SIDE, TOP. No ornamental scene.

SPECIFIC DESIGN FOR THIS SHEET:
EP26. One high dorsal fin. This is a different coherent body kit organized around the lower chine, not a copy of EP25. Keep a narrower stepped roof; make the bottom belt a strong faceted edge that wraps tightly below the original glass, follows a straight diagonal toward midship, then changes direction in ONE pronounced angular elbow toward the stern. This line bounds the body, not an added rail or pipe. The aft cargo volume is a compact hexagonal lower block with a visibly inclined front bulkhead and chamfered flanks, not a full-length swollen belly. Those flanks form the roots of the substantial lower tailplanes. The main wings sit on compact blunt-wedge shoulders above this elbow, leaving the tall native side service field visible. Use a straight broad cut in the main-wing trailing edge and a clipped forward-facing tip with a downward outer segment. Its top plan must retain the native forward-V sweep. The one tall fin rises from a long angular roof plinth with a sloping forward face and abrupt aft end, no giant pedestal. The rear engine mount is a simple narrow vertical double-lobed collar; two engines are above/below each other. Distinct hard plane transitions and a strong stepped underside, but not a freighter or a floating armoured bus. Title: "EP26 / EAGLE".
```

## EP27 — Два киля на кормовых плечах

Основные крылья опираются на гранёные бортовые плечи, которые продолжаются назад двумя широкими основаниями хвоста. Корма шире только в верхней части, под ней отдельная нижняя ступень.

Статус: Направление поддержано пользователем; финального выбора нет.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_11\EP27.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_11/EP27.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-7eb4be5d-5ab4-4063-97a2-659910198e0c.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7eb4be5d-5ab4-4063-97a2-659910198e0c.png)
SHA256: `e73f869484b9375ef3db55aa1f154d9b26f69fd81ea42fcd2948f035646805e5`; размер: [1536, 1024].

Наблюдения: Четыре полных цветных вида. Два верхних киля опираются на широкие гранёные кормовые плечи, крыша между ними закрыта. На TOP пара симметрична и расположена на одной продольной позиции; виден один совмещённый след вертикальных двигателей. Основные крылья направлены вперёд, нижние хвостовые плоскости остаются отдельным ярусом. Пушки и открытый каркас отсутствуют. Отдельные толщины и видимость второго киля на SIDE не образуют строгую ортографическую модель; точная геометрия стекла и зазоры не проверены.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\native_perspectives.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg) — `ad6032567c5b24b34abbfa92a7d4c402c47a57101ebae187bc25875dc280e4f4`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\plan_and_belly.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg) — `4abc3f94450514b35e17aed1cacf7cf82097fe4ef15b6ea1f491aa57839d732a`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\eagle_structure\hull_detail.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg) — `cd5f8b0b43664a1222fdf75411e16fa5b5553a3973e659be85b63bd48663c058`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_07\EP16_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP16_R1.png) — `0b5db27d8426d4e7eb02f36daec0e60e2ae16ca08d361ea0ff6d06844246ffa4`.
5. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: stylized-concept.\nAsset: a complete Freelancer Eagle alternative combat spacecraft design sheet, one new design shown consistently in four views. This is a whole-body redesign of the specific native Eagle, still immediately recognizable as Eagle.\n\nREFERENCE ROLES:\n1. Native Eagle deployed: authoritative identity, proportions, wing tiers, engine arrangement and ordinary Civilian material style.\n2. Native plan and underside: authoritative wing outline and forward sweep.\n3. Native hull detail: authoritative glass placement, rising lower rim, aft ventral cargo step, long roof-side cornice.\n4. Earlier EP16: secondary reference for assertive angular industrial character ONLY. Discard its guns, repeated raised panel frames, dense armour quilting and any inconsistent orthographic wing direction.\n5. Existing glass alone: preserve this exact blue-grey glass outline, surface proportions and scale; surrounding hull and frame may change.\n\nPRIMARY ART DIRECTION:\nThe user rejected a sleek smoothed edition. Shapes must be SHARP, DECISIVE, WEIGHTY and FACETED. Sculpt a coherent custom body: strong long planar chines, distinct angular steps, wedge-shaped structural shoulders, an unmistakable aft belly/cargo step. Corners are abrupt with narrow practical edge bevels. Keep purposeful differences in levels and thickness. It must look fabricated as one deliberately restyled ship, not a smooth capsule and not armour patches glued onto an unchanged fuselage. Give the main hull actual bold cross-section changes; do not merely draw more panel lines. Expressiveness must survive removing the texture.\n\nKEEP:\nThe native slender lengthwise fuselage, broad main wings with a down-bent outer section, large separate LOWER tailplane pair of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. Fighter scale and native glass scale. Body may become modestly wider at structural roots; do not turn it into a freighter. Only empty small equipment pads, no mounted weapons.\nMain wings sweep FORWARD. In the TOP view, NOSE points UP and engines DOWN. Main wing root attachment occupies the middle/rear half; outer main wing tips lie ABOVE and FORWARD of the root attachment, toward the front third, like native image 2. Smaller lower tailplanes remain aft. Top shows ONE central engine footprint, since engines overlap vertically. Do not copy the aft-swept TOP error from image 4.\nAll views fully deployed. Preserve a clear single functional hinge seam between each fixed wing root and the folding outer wing.\n\nBUILDABLE DETAIL:\nUse large joined angular volumes and a few broad shallow recesses. Integrate the main wing roots and tail roots into the body cross-sections. Broad sides can retain one large native-style service recess and a louvered field. Native triangular panel graphics, rivets, fine grilles and X patterns are mostly flat texture. There should be medium-scale articulation, not a blank minimalist hull. No exposed tubes, open frames, filigree, dense greebles, many nested bevels, dangling strips, saw teeth or added spikes.\n\nPRESENTATION:\nLandscape 3:2 sheet, readable front 3/4 at upper left and rear 3/4 at upper right, full SIDE lower left, full TOP nose-up lower right. Every view is the SAME entire ship with no cropping, at useful size. ALL FOUR views coloured, muted ordinary Civilian olive/brown-grey panels, blue-grey native glass. Only mild native texture roughness, not pirate paint or exaggerated rust. Crisp game-production concept painting with clearly shaded planar faces and firm edges, restrained neutral light grey background, balanced lighting revealing the lower structure. Avoid smooth glossy product-render finish. Small labels FRONT 3/4, REAR 3/4, SIDE, TOP. No ornamental scene.\n\nSPECIFIC DESIGN FOR THIS SHEET:\nEP27. TWO upper fins. Build a more assertive rear half around two squared wedge shoulders, port and starboard, connected to the main wing roots and continuing into paired broad angular fin roots. The upper fins sit side by side at the SAME fore-aft position, not in tandem; SIDE largely overlaps them. Make the fin bases a real change in the aft body cross-section, with wide outward-facing sloped planes and abrupt inward faces framing a closed central roof. No central trough or through-hole. The mid-body has a sharper waist behind the original glass, then a short diagonal expansion into these shoulders, with a large straight shadow line below. The lower rim uses the same long slant and terminates against a pronounced compact cargo step underneath the stern; lower tailplane roots grow from its chamfered corners. Keep the two engines VERTICALLY stacked in a narrow central collar; modest rear shoulder width must not become two side-by-side nacelles. Broad forward-swept main wings have a stronger fixed inner wedge and one angular bend in the trailing edge, with the original downturned outer tips. Two upper fins slightly shorter than the original single fin, substantial roots, clean sharp outlines. This changes body shape and load-bearing silhouette as a whole; no added armour quilting. Title: \"EP27 / EAGLE\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/native_perspectives.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/plan_and_belly.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/eagle_structure/hull_detail.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_07/EP16_R1.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: stylized-concept.
Asset: a complete Freelancer Eagle alternative combat spacecraft design sheet, one new design shown consistently in four views. This is a whole-body redesign of the specific native Eagle, still immediately recognizable as Eagle.

REFERENCE ROLES:
1. Native Eagle deployed: authoritative identity, proportions, wing tiers, engine arrangement and ordinary Civilian material style.
2. Native plan and underside: authoritative wing outline and forward sweep.
3. Native hull detail: authoritative glass placement, rising lower rim, aft ventral cargo step, long roof-side cornice.
4. Earlier EP16: secondary reference for assertive angular industrial character ONLY. Discard its guns, repeated raised panel frames, dense armour quilting and any inconsistent orthographic wing direction.
5. Existing glass alone: preserve this exact blue-grey glass outline, surface proportions and scale; surrounding hull and frame may change.

PRIMARY ART DIRECTION:
The user rejected a sleek smoothed edition. Shapes must be SHARP, DECISIVE, WEIGHTY and FACETED. Sculpt a coherent custom body: strong long planar chines, distinct angular steps, wedge-shaped structural shoulders, an unmistakable aft belly/cargo step. Corners are abrupt with narrow practical edge bevels. Keep purposeful differences in levels and thickness. It must look fabricated as one deliberately restyled ship, not a smooth capsule and not armour patches glued onto an unchanged fuselage. Give the main hull actual bold cross-section changes; do not merely draw more panel lines. Expressiveness must survive removing the texture.

KEEP:
The native slender lengthwise fuselage, broad main wings with a down-bent outer section, large separate LOWER tailplane pair of roughly half the main wingspan, and exactly TWO compact round engines VERTICALLY STACKED. Fighter scale and native glass scale. Body may become modestly wider at structural roots; do not turn it into a freighter. Only empty small equipment pads, no mounted weapons.
Main wings sweep FORWARD. In the TOP view, NOSE points UP and engines DOWN. Main wing root attachment occupies the middle/rear half; outer main wing tips lie ABOVE and FORWARD of the root attachment, toward the front third, like native image 2. Smaller lower tailplanes remain aft. Top shows ONE central engine footprint, since engines overlap vertically. Do not copy the aft-swept TOP error from image 4.
All views fully deployed. Preserve a clear single functional hinge seam between each fixed wing root and the folding outer wing.

BUILDABLE DETAIL:
Use large joined angular volumes and a few broad shallow recesses. Integrate the main wing roots and tail roots into the body cross-sections. Broad sides can retain one large native-style service recess and a louvered field. Native triangular panel graphics, rivets, fine grilles and X patterns are mostly flat texture. There should be medium-scale articulation, not a blank minimalist hull. No exposed tubes, open frames, filigree, dense greebles, many nested bevels, dangling strips, saw teeth or added spikes.

PRESENTATION:
Landscape 3:2 sheet, readable front 3/4 at upper left and rear 3/4 at upper right, full SIDE lower left, full TOP nose-up lower right. Every view is the SAME entire ship with no cropping, at useful size. ALL FOUR views coloured, muted ordinary Civilian olive/brown-grey panels, blue-grey native glass. Only mild native texture roughness, not pirate paint or exaggerated rust. Crisp game-production concept painting with clearly shaded planar faces and firm edges, restrained neutral light grey background, balanced lighting revealing the lower structure. Avoid smooth glossy product-render finish. Small labels FRONT 3/4, REAR 3/4, SIDE, TOP. No ornamental scene.

SPECIFIC DESIGN FOR THIS SHEET:
EP27. TWO upper fins. Build a more assertive rear half around two squared wedge shoulders, port and starboard, connected to the main wing roots and continuing into paired broad angular fin roots. The upper fins sit side by side at the SAME fore-aft position, not in tandem; SIDE largely overlaps them. Make the fin bases a real change in the aft body cross-section, with wide outward-facing sloped planes and abrupt inward faces framing a closed central roof. No central trough or through-hole. The mid-body has a sharper waist behind the original glass, then a short diagonal expansion into these shoulders, with a large straight shadow line below. The lower rim uses the same long slant and terminates against a pronounced compact cargo step underneath the stern; lower tailplane roots grow from its chamfered corners. Keep the two engines VERTICALLY stacked in a narrow central collar; modest rear shoulder width must not become two side-by-side nacelles. Broad forward-swept main wings have a stronger fixed inner wedge and one angular bend in the trailing edge, with the original downturned outer tips. Two upper fins slightly shorter than the original single fin, substantial roots, clean sharp outlines. This changes body shape and load-bearing silhouette as a whole; no added armour quilting. Title: "EP27 / EAGLE".
```

