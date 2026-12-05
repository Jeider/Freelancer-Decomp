# Eagle EP10 / EP11 — высокий корпус и тонкие раздельные плоскости

2026-12-04. Встроенный image_gen.imagegen. Число фактических вызовов: 3.
Две новые компоновки по объёмному языку разложенного Eagle. Родное стекло и обычные материалы, вертикальная пара двигателей. EP08/EP09 остаются отклонёнными.

Обычные текстуры Civilian; меняется конструкция. Пиратский рескин и новая шероховатость не создавались.
Пользователь отклонил EP10 / EP11: слишком близко к исходной форме. Галерея хранится как история. Первый EP11 с ошибкой TOP и коррекция EP11_R1 сохранены. EP03 остаётся отдельным прототипом ge_fighter1–3.
Исходные PNG сохранены без редактирования кодом.
Seed, quality и размер не задавались параметрами; transparent_background=false. Размер листа задан словами в промпте.

Журнал этапа: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_04\README.md](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_04/README.md)

Источник Eagle: [D:\Games\FL_MOD\DATA\ships\civilian\cv_vheavy_fighter\civ_elite.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_vheavy_fighter/civ_elite.cmp)
SHA256: `c4a564b359a636a18e1c7ab2c55aafe5c37d106a4274fe8e37eaeaab266075b6`.

## EP10 — Высокие плечи

Тонкие крылья опираются на высокие плечи над узким корпусом; кормовой гребень связан с верхним двигателем, нижнее оперение остаётся отдельным.

Статус: Отклонён в текущем виде: слишком близко к исходной форме Eagle..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_04\EP10.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_04/EP10.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-eeec4b50-361f-4861-a81d-adefc6e4a087.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-eeec4b50-361f-4861-a81d-adefc6e4a087.png)
SHA256: `9547032a08330f753ec5f03a444fde73016385b61a13f9618afe0b785b18b9be`; размер: [1536, 1024].

Наблюдения: Просмотрен весь лист. Корпус высокий и узкий, тонкие отдельные крылья, высокие корни, один кормовой гребень. Два двигателя вертикальны на заднем и боковом ракурсах, верхний показывает один след. Прототип близок к источнику по носу; новые плечи крупнее исходных. Точное совпадение стекла и кинематика не проверены.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\bird_series.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/bird_series.jpg) — `5a257a2a1a0e0eaa2084732f3b717b772484b74c151b809153bbee0741cded58`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: stylized-concept.\nAsset: a complete production-design concept sheet for ONE alternative Eagle heavy fighter, Freelancer (2003), ge_fighter4-6 lineage. A functional alternate manufacture used by independent pilots and moderate pirates, with normal Civilian materials. Invent a convincing new member of this design lineage using the spatial logic of the references. The user rejected sleek flattened wedge fighters with swollen blended wings.\n\nREFERENCES AND PRIORITY:\nImage 1 is the real deployed Eagle, all sides. Study its actual three-dimensional proportions: a relatively HIGH, NARROW central fuselage, THIN cranked wing panels attached at identifiable shoulders, empty space below the elevated inner wing, visible distinct tail planes, and a vertical stern. This controls the design language and scale, NOT the exact original outer contour or obligatory reuse of all its parts.\nImage 2 shows the whole native family, confirming those thin formed-metal planes and tall narrow fuselage. Paint only one new Eagle, not the other ships.\nImage 3 is the ONLY locked cockpit part: the actual blue-grey glass surface. Keep its curved sloping surface, wide clipped upper corners, narrower bottom, uninterrupted single visor with no middle mullion, native relative pilot scale. Reposition/integrate that unchanged glass within a NEW nose and frame. Do not copy the whole old cabin as a bolt-on module.\nImage 4 shows ordinary native material colour and panel proportions. Use muted olive-brown metal, broad flat plates with embossed diagonal stiffeners, rivet bands, narrow greenish-grey trim, dark recessed grilles. No new yellow stripes or new faction paint. It is not a geometry template.\n\nCORE COMPOSITION:\nCreate a compact heavy FIGHTER: wingspan about 1.25 times hull length. Main fuselage is narrow in top view and deep in side view, approximately 1.3 times as tall as it is wide at the middle. Preserve a clear three-dimensional vertical profile, not a racing wedge, flat manta, broad armored bomber or cargo box. A shallow convex faceted roof meets straight chamfered flanks and a keel. Keep the nose substantial and bluntly faceted around the native glass, without making it a long needle. The length and mass should be comparable to the source Eagle.\nWing surfaces are thin folded sheet structures, not thick lifting-body extensions. Their actual edge thickness must read much less than one-tenth of central hull height. A few medium-scale geometry changes define the design; show purposefully shaped shoulders, wing cranks, tail and service recess boundaries, not endless detail. Solid compact articulated roots; no exposed pipes, skeletal supports or open truss cages. Main wings are fully deployed in ALL views, designed to fold up at their roots on a base.\nExactly TWO aft cylindrical engines arranged ONE ABOVE THE OTHER on the CENTERLINE, with both circular exhausts visible in the rear view. Keep normal native-scale cylinders distinct from their supporting hull. Preserve vertical stack in all views, never side by side. Small belly cargo hatch is secondary and closed, with clear underside access.\nOrdinary well-maintained Civilian finish. No skulls, spikes, demonic features, artificial damage, corrosion or new pirate paint. The alternative character comes from construction. Bilateral symmetry.\n\nPRESENTATION:\nA polished hand-painted industrial spacecraft design sheet, matching Freelancer's native mechanical language and formed metal, crisp readable planes with moderately detailed riveted panel art. Avoid sleek modern stealth-jet finish and smooth plastic blending. Neutral light background and studio lighting that clearly shows volume. Wide 3:2 sheet. Four consistent views of the SAME complete design: large FRONT 3/4 upper left, large REAR 3/4 upper right, SIDE lower left, TOP lower right. Whole ship and every tip visible with generous margins. Rear view shows the whole ship, not an exhaust close-up. Same wing roots, glass, engines, tail and hull depth in all views. Plain title plus the four view labels only, no extra diagrams, reference ships, birds, loose components or small writing.\n\nEP10 / HIGH SHOULDERS:\nOrganize the ship around a tall narrow suspended keel carried beneath a short raised wing saddle slightly aft of midbody. The saddle is a small solid transverse structural member, with its exposed downward sides plainly separated from the fuselage flanks; no giant shoulder mantle. The roof rises in two shallow steps behind the cockpit to meet that saddle, giving the SIDE silhouette height and rhythm.\nEach main wing has a short upward/outward root plate and a long THIN outer panel which slopes downward and reaches FORWARD. Give the panel a clipped, elongated pentagonal outline, a sharply bent terminal segment, and a modest angular step in its trailing edge near the root. Preserve generous open air between the descending outer wing and the narrow belly. No circular crescent outline and no thick continuous blended root.\nRecompose the front: integrate the existing glass on the sloping front of a compact chamfered nose. A slim horizontal lower rim curves around it, then meets two flat flanks with one dark polygonal service recess each. Upper forebody remains rounded in section and narrow, not pointed or swollen.\nBehind the saddle, one medium-height trapezoidal dorsal blade grows from a long narrow solid root above the upper engine; its front edge leans slightly FORWARD, unlike the source's rear-swept fin. Its stepped lower base is part of the engine support, not a huge plinth. Two smaller separate low tailplanes angle back/out and slightly down from the lower engine support, with clipped rectangular tips. This gives a visibly layered stern.\nThe design's identity is the raised shoulder / hanging narrow body / forward-canted stern blade relationship. Make these three parts belong together. Keep the thin bent wings and ordinary source construction recognizably Freelancer, with a new whole arrangement.\nTitle: \"EP10 / EAGLE — HIGH SHOULDERS\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/bird_series.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: stylized-concept.
Asset: a complete production-design concept sheet for ONE alternative Eagle heavy fighter, Freelancer (2003), ge_fighter4-6 lineage. A functional alternate manufacture used by independent pilots and moderate pirates, with normal Civilian materials. Invent a convincing new member of this design lineage using the spatial logic of the references. The user rejected sleek flattened wedge fighters with swollen blended wings.

REFERENCES AND PRIORITY:
Image 1 is the real deployed Eagle, all sides. Study its actual three-dimensional proportions: a relatively HIGH, NARROW central fuselage, THIN cranked wing panels attached at identifiable shoulders, empty space below the elevated inner wing, visible distinct tail planes, and a vertical stern. This controls the design language and scale, NOT the exact original outer contour or obligatory reuse of all its parts.
Image 2 shows the whole native family, confirming those thin formed-metal planes and tall narrow fuselage. Paint only one new Eagle, not the other ships.
Image 3 is the ONLY locked cockpit part: the actual blue-grey glass surface. Keep its curved sloping surface, wide clipped upper corners, narrower bottom, uninterrupted single visor with no middle mullion, native relative pilot scale. Reposition/integrate that unchanged glass within a NEW nose and frame. Do not copy the whole old cabin as a bolt-on module.
Image 4 shows ordinary native material colour and panel proportions. Use muted olive-brown metal, broad flat plates with embossed diagonal stiffeners, rivet bands, narrow greenish-grey trim, dark recessed grilles. No new yellow stripes or new faction paint. It is not a geometry template.

CORE COMPOSITION:
Create a compact heavy FIGHTER: wingspan about 1.25 times hull length. Main fuselage is narrow in top view and deep in side view, approximately 1.3 times as tall as it is wide at the middle. Preserve a clear three-dimensional vertical profile, not a racing wedge, flat manta, broad armored bomber or cargo box. A shallow convex faceted roof meets straight chamfered flanks and a keel. Keep the nose substantial and bluntly faceted around the native glass, without making it a long needle. The length and mass should be comparable to the source Eagle.
Wing surfaces are thin folded sheet structures, not thick lifting-body extensions. Their actual edge thickness must read much less than one-tenth of central hull height. A few medium-scale geometry changes define the design; show purposefully shaped shoulders, wing cranks, tail and service recess boundaries, not endless detail. Solid compact articulated roots; no exposed pipes, skeletal supports or open truss cages. Main wings are fully deployed in ALL views, designed to fold up at their roots on a base.
Exactly TWO aft cylindrical engines arranged ONE ABOVE THE OTHER on the CENTERLINE, with both circular exhausts visible in the rear view. Keep normal native-scale cylinders distinct from their supporting hull. Preserve vertical stack in all views, never side by side. Small belly cargo hatch is secondary and closed, with clear underside access.
Ordinary well-maintained Civilian finish. No skulls, spikes, demonic features, artificial damage, corrosion or new pirate paint. The alternative character comes from construction. Bilateral symmetry.

PRESENTATION:
A polished hand-painted industrial spacecraft design sheet, matching Freelancer's native mechanical language and formed metal, crisp readable planes with moderately detailed riveted panel art. Avoid sleek modern stealth-jet finish and smooth plastic blending. Neutral light background and studio lighting that clearly shows volume. Wide 3:2 sheet. Four consistent views of the SAME complete design: large FRONT 3/4 upper left, large REAR 3/4 upper right, SIDE lower left, TOP lower right. Whole ship and every tip visible with generous margins. Rear view shows the whole ship, not an exhaust close-up. Same wing roots, glass, engines, tail and hull depth in all views. Plain title plus the four view labels only, no extra diagrams, reference ships, birds, loose components or small writing.

EP10 / HIGH SHOULDERS:
Organize the ship around a tall narrow suspended keel carried beneath a short raised wing saddle slightly aft of midbody. The saddle is a small solid transverse structural member, with its exposed downward sides plainly separated from the fuselage flanks; no giant shoulder mantle. The roof rises in two shallow steps behind the cockpit to meet that saddle, giving the SIDE silhouette height and rhythm.
Each main wing has a short upward/outward root plate and a long THIN outer panel which slopes downward and reaches FORWARD. Give the panel a clipped, elongated pentagonal outline, a sharply bent terminal segment, and a modest angular step in its trailing edge near the root. Preserve generous open air between the descending outer wing and the narrow belly. No circular crescent outline and no thick continuous blended root.
Recompose the front: integrate the existing glass on the sloping front of a compact chamfered nose. A slim horizontal lower rim curves around it, then meets two flat flanks with one dark polygonal service recess each. Upper forebody remains rounded in section and narrow, not pointed or swollen.
Behind the saddle, one medium-height trapezoidal dorsal blade grows from a long narrow solid root above the upper engine; its front edge leans slightly FORWARD, unlike the source's rear-swept fin. Its stepped lower base is part of the engine support, not a huge plinth. Two smaller separate low tailplanes angle back/out and slightly down from the lower engine support, with clipped rectangular tips. This gives a visibly layered stern.
The design's identity is the raised shoulder / hanging narrow body / forward-canted stern blade relationship. Make these three parts belong together. Keep the thin bent wings and ordinary source construction recognizably Freelancer, with a new whole arrangement.
Title: "EP10 / EAGLE — HIGH SHOULDERS".
```

## EP11 — Переднее крыло, раздельная корма

Крыло сдвинуто вперёд, высокий узкий корпус обнажает корму с вертикальными двигателями; небольшой раздвоенный гребень меняет её композицию.

Статус: superseded_by_EP11_R1_top_engine_projection.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_04\EP11.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_04/EP11.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-7e7e216b-c567-433f-a2a5-a92dfc16cf62.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7e7e216b-c567-433f-a2a5-a92dfc16cf62.png)
SHA256: `e596eaeace8b79ed2fe9e0caf1304a2b43ad8d2d2b920d30d1cb9cf866893165`; размер: [1536, 1024].

Наблюдения: Получены передние корни, отдельная кормовая спинка и два киля. Ошибка TOP: два двигателя ошибочно разнесены поперёк вместо перекрытия их следа. REAR и SIDE сохраняют вертикальную пару. Корпус длиннее и более прямой, чем EP10; это пробная вариация. Запрошена адресная коррекция только TOP.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\bird_series.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/bird_series.jpg) — `5a257a2a1a0e0eaa2084732f3b717b772484b74c151b809153bbee0741cded58`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: stylized-concept.\nAsset: a complete production-design concept sheet for ONE alternative Eagle heavy fighter, Freelancer (2003), ge_fighter4-6 lineage. A functional alternate manufacture used by independent pilots and moderate pirates, with normal Civilian materials. Invent a convincing new member of this design lineage using the spatial logic of the references. The user rejected sleek flattened wedge fighters with swollen blended wings.\n\nREFERENCES AND PRIORITY:\nImage 1 is the real deployed Eagle, all sides. Study its actual three-dimensional proportions: a relatively HIGH, NARROW central fuselage, THIN cranked wing panels attached at identifiable shoulders, empty space below the elevated inner wing, visible distinct tail planes, and a vertical stern. This controls the design language and scale, NOT the exact original outer contour or obligatory reuse of all its parts.\nImage 2 shows the whole native family, confirming those thin formed-metal planes and tall narrow fuselage. Paint only one new Eagle, not the other ships.\nImage 3 is the ONLY locked cockpit part: the actual blue-grey glass surface. Keep its curved sloping surface, wide clipped upper corners, narrower bottom, uninterrupted single visor with no middle mullion, native relative pilot scale. Reposition/integrate that unchanged glass within a NEW nose and frame. Do not copy the whole old cabin as a bolt-on module.\nImage 4 shows ordinary native material colour and panel proportions. Use muted olive-brown metal, broad flat plates with embossed diagonal stiffeners, rivet bands, narrow greenish-grey trim, dark recessed grilles. No new yellow stripes or new faction paint. It is not a geometry template.\n\nCORE COMPOSITION:\nCreate a compact heavy FIGHTER: wingspan about 1.25 times hull length. Main fuselage is narrow in top view and deep in side view, approximately 1.3 times as tall as it is wide at the middle. Preserve a clear three-dimensional vertical profile, not a racing wedge, flat manta, broad armored bomber or cargo box. A shallow convex faceted roof meets straight chamfered flanks and a keel. Keep the nose substantial and bluntly faceted around the native glass, without making it a long needle. The length and mass should be comparable to the source Eagle.\nWing surfaces are thin folded sheet structures, not thick lifting-body extensions. Their actual edge thickness must read much less than one-tenth of central hull height. A few medium-scale geometry changes define the design; show purposefully shaped shoulders, wing cranks, tail and service recess boundaries, not endless detail. Solid compact articulated roots; no exposed pipes, skeletal supports or open truss cages. Main wings are fully deployed in ALL views, designed to fold up at their roots on a base.\nExactly TWO aft cylindrical engines arranged ONE ABOVE THE OTHER on the CENTERLINE, with both circular exhausts visible in the rear view. Keep normal native-scale cylinders distinct from their supporting hull. Preserve vertical stack in all views, never side by side. Small belly cargo hatch is secondary and closed, with clear underside access.\nOrdinary well-maintained Civilian finish. No skulls, spikes, demonic features, artificial damage, corrosion or new pirate paint. The alternative character comes from construction. Bilateral symmetry.\n\nPRESENTATION:\nA polished hand-painted industrial spacecraft design sheet, matching Freelancer's native mechanical language and formed metal, crisp readable planes with moderately detailed riveted panel art. Avoid sleek modern stealth-jet finish and smooth plastic blending. Neutral light background and studio lighting that clearly shows volume. Wide 3:2 sheet. Four consistent views of the SAME complete design: large FRONT 3/4 upper left, large REAR 3/4 upper right, SIDE lower left, TOP lower right. Whole ship and every tip visible with generous margins. Rear view shows the whole ship, not an exhaust close-up. Same wing roots, glass, engines, tail and hull depth in all views. Plain title plus the four view labels only, no extra diagrams, reference ships, birds, loose components or small writing.\n\nEP11 / FORWARD ROOTS:\nA DIFFERENT whole arrangement: move the main wing roots forward to the forward-middle of the deep narrow fuselage, just behind the cockpit. The upper roof continues rearward as a narrow visible faceted backbone, rather than vanishing into a broad wing sheet. Put the wings on compact solid side hinges at mid-height, NOT on a tall saddle across the roof.\nEach thin main wing first extends upward/outward as a short swept-back root panel, then bends down into a longer panel whose clipped tip reaches FORWARD. From above this makes a decisive angular dog-leg outline with a narrow triangular recess at the back edge; from front it has a clearly raised elbow and dropping tip. The aft part of the main body stays plainly exposed behind the roots. Use straighter, more tapered outboard panels than EP10, without a broad flat delta or thick shoulders.\nBuild a new short front around the exact native glass: a softly faceted upright upper body, a narrow projecting lower chin and bevelled vertical cheeks. Let its belly descend slightly behind the cockpit, then rise toward the bottom engine; retain substantial hull height all the way through midbody. No long sharp low nose, no entire original cabin pasted on.\nAt the stern, the stacked engine cylinders are slightly exposed behind the hull shell, each with a separate shallow collar. Replace the single middle dorsal sail with TWO closely spaced, modest tall trapezoidal blades rising beside the upper engine support. The blades lean outward gently, have stepped trailing edges and create a narrow visible gap between them; their total span remains about the fuselage width. They are formed sheet-metal fins with flat panels, NOT huge towers, hooks or horns.\nA small pair of very thin aft tailplanes extends nearly straight outward from the lower engine keel, separated in height and length from the main wings. The narrow aft hull, twin upright tail blades and exposed stacked engines must read as one compact distinct stern structure.\nThis design's identity is the forward wing roots / exposed aft backbone / split upright stern. It must differ structurally from EP10 while using the same native Civilian design grammar, proportions and glazing.\nTitle: \"EP11 / EAGLE — FORWARD ROOTS\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/bird_series.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: stylized-concept.
Asset: a complete production-design concept sheet for ONE alternative Eagle heavy fighter, Freelancer (2003), ge_fighter4-6 lineage. A functional alternate manufacture used by independent pilots and moderate pirates, with normal Civilian materials. Invent a convincing new member of this design lineage using the spatial logic of the references. The user rejected sleek flattened wedge fighters with swollen blended wings.

REFERENCES AND PRIORITY:
Image 1 is the real deployed Eagle, all sides. Study its actual three-dimensional proportions: a relatively HIGH, NARROW central fuselage, THIN cranked wing panels attached at identifiable shoulders, empty space below the elevated inner wing, visible distinct tail planes, and a vertical stern. This controls the design language and scale, NOT the exact original outer contour or obligatory reuse of all its parts.
Image 2 shows the whole native family, confirming those thin formed-metal planes and tall narrow fuselage. Paint only one new Eagle, not the other ships.
Image 3 is the ONLY locked cockpit part: the actual blue-grey glass surface. Keep its curved sloping surface, wide clipped upper corners, narrower bottom, uninterrupted single visor with no middle mullion, native relative pilot scale. Reposition/integrate that unchanged glass within a NEW nose and frame. Do not copy the whole old cabin as a bolt-on module.
Image 4 shows ordinary native material colour and panel proportions. Use muted olive-brown metal, broad flat plates with embossed diagonal stiffeners, rivet bands, narrow greenish-grey trim, dark recessed grilles. No new yellow stripes or new faction paint. It is not a geometry template.

CORE COMPOSITION:
Create a compact heavy FIGHTER: wingspan about 1.25 times hull length. Main fuselage is narrow in top view and deep in side view, approximately 1.3 times as tall as it is wide at the middle. Preserve a clear three-dimensional vertical profile, not a racing wedge, flat manta, broad armored bomber or cargo box. A shallow convex faceted roof meets straight chamfered flanks and a keel. Keep the nose substantial and bluntly faceted around the native glass, without making it a long needle. The length and mass should be comparable to the source Eagle.
Wing surfaces are thin folded sheet structures, not thick lifting-body extensions. Their actual edge thickness must read much less than one-tenth of central hull height. A few medium-scale geometry changes define the design; show purposefully shaped shoulders, wing cranks, tail and service recess boundaries, not endless detail. Solid compact articulated roots; no exposed pipes, skeletal supports or open truss cages. Main wings are fully deployed in ALL views, designed to fold up at their roots on a base.
Exactly TWO aft cylindrical engines arranged ONE ABOVE THE OTHER on the CENTERLINE, with both circular exhausts visible in the rear view. Keep normal native-scale cylinders distinct from their supporting hull. Preserve vertical stack in all views, never side by side. Small belly cargo hatch is secondary and closed, with clear underside access.
Ordinary well-maintained Civilian finish. No skulls, spikes, demonic features, artificial damage, corrosion or new pirate paint. The alternative character comes from construction. Bilateral symmetry.

PRESENTATION:
A polished hand-painted industrial spacecraft design sheet, matching Freelancer's native mechanical language and formed metal, crisp readable planes with moderately detailed riveted panel art. Avoid sleek modern stealth-jet finish and smooth plastic blending. Neutral light background and studio lighting that clearly shows volume. Wide 3:2 sheet. Four consistent views of the SAME complete design: large FRONT 3/4 upper left, large REAR 3/4 upper right, SIDE lower left, TOP lower right. Whole ship and every tip visible with generous margins. Rear view shows the whole ship, not an exhaust close-up. Same wing roots, glass, engines, tail and hull depth in all views. Plain title plus the four view labels only, no extra diagrams, reference ships, birds, loose components or small writing.

EP11 / FORWARD ROOTS:
A DIFFERENT whole arrangement: move the main wing roots forward to the forward-middle of the deep narrow fuselage, just behind the cockpit. The upper roof continues rearward as a narrow visible faceted backbone, rather than vanishing into a broad wing sheet. Put the wings on compact solid side hinges at mid-height, NOT on a tall saddle across the roof.
Each thin main wing first extends upward/outward as a short swept-back root panel, then bends down into a longer panel whose clipped tip reaches FORWARD. From above this makes a decisive angular dog-leg outline with a narrow triangular recess at the back edge; from front it has a clearly raised elbow and dropping tip. The aft part of the main body stays plainly exposed behind the roots. Use straighter, more tapered outboard panels than EP10, without a broad flat delta or thick shoulders.
Build a new short front around the exact native glass: a softly faceted upright upper body, a narrow projecting lower chin and bevelled vertical cheeks. Let its belly descend slightly behind the cockpit, then rise toward the bottom engine; retain substantial hull height all the way through midbody. No long sharp low nose, no entire original cabin pasted on.
At the stern, the stacked engine cylinders are slightly exposed behind the hull shell, each with a separate shallow collar. Replace the single middle dorsal sail with TWO closely spaced, modest tall trapezoidal blades rising beside the upper engine support. The blades lean outward gently, have stepped trailing edges and create a narrow visible gap between them; their total span remains about the fuselage width. They are formed sheet-metal fins with flat panels, NOT huge towers, hooks or horns.
A small pair of very thin aft tailplanes extends nearly straight outward from the lower engine keel, separated in height and length from the main wings. The narrow aft hull, twin upright tail blades and exposed stacked engines must read as one compact distinct stern structure.
This design's identity is the forward wing roots / exposed aft backbone / split upright stern. It must differ structurally from EP10 while using the same native Civilian design grammar, proportions and glazing.
Title: "EP11 / EAGLE — FORWARD ROOTS".
```

## EP11_R1 — Переднее крыло, раздельная корма

Крыло сдвинуто вперёд, высокий узкий корпус обнажает корму с вертикальными двигателями; небольшой раздвоенный гребень меняет её композицию.

Статус: Отклонён в текущем виде: слишком близко к исходной форме Eagle..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_04\EP11_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_04/EP11_R1.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-e326c9c8-f81d-473e-a363-1b5d6363e904.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-e326c9c8-f81d-473e-a363-1b5d6363e904.png)
SHA256: `473ef3778c5279304f519802835056a9dc4a1fd388204a067d016639a63d30b8`; размер: [1536, 1024].

Наблюдения: Коррекция просмотрена: TOP теперь показывает один центральный след верхнего двигателя, нижний скрыт за ним. SIDE и REAR по-прежнему показывают два двигателя друг над другом. Сохранены передние корни и два кормовых киля. Остальные виды визуально близки исходным, пиксельная неизменность не утверждается. Точная сетка стекла, согласованность проекций и механика не проверены моделью.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-7e7e216b-c567-433f-a2a5-a92dfc16cf62.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7e7e216b-c567-433f-a2a5-a92dfc16cf62.png) — `e596eaeace8b79ed2fe9e0caf1304a2b43ad8d2d2b920d30d1cb9cf866893165`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCorrect ONLY a projection error in the bottom-right TOP panel of the existing EP11 sheet in input 1. This is a technical consistency correction, not a redesign. Preserve the title, all three other panels pixel-for-pixel as closely as possible, the hull, glass, wing roots, bent wing shapes, twin upright tail fins, colors and all proportions.\n\nThe ship has exactly TWO engines stacked VERTICALLY, one ABOVE the other. The FRONT 3/4, REAR 3/4 and SIDE of this sheet already show the correct arrangement. The TOP panel incorrectly shows those engines SIDE BY SIDE. Fix that panel.\n\nIn the TOP view, both engine axes must project onto the SAME LONGITUDINAL CENTERLINE. Show ONLY ONE central cylindrical engine housing footprint because the lower engine is occluded underneath the upper one. Keep the two small dorsal fin roots beside this upper housing and the existing lower tailplane tips; do NOT confuse the twin fins with twin engines. Remove the erroneous lateral duplicate cylinder on either side. Narrow only the incorrectly duplicated aft engine footprint, not the hull or wings. The upper cylinder should visually match one of the vertical stack cylinders in the rear panel. Do not remove the lower engine from SIDE or REAR.\n\nInput 2 is the real native Eagle all-view sheet, solely to demonstrate correct top projection of a vertical stack. Do not copy its design, nose, wing contour, fin or palette into EP11.\n\nReturn the whole four-view EP11 sheet with only the TOP engine projection corrected. No new variants, views, captions, annotations, mechanical details or other edits.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7e7e216b-c567-433f-a2a5-a92dfc16cf62.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Correct ONLY a projection error in the bottom-right TOP panel of the existing EP11 sheet in input 1. This is a technical consistency correction, not a redesign. Preserve the title, all three other panels pixel-for-pixel as closely as possible, the hull, glass, wing roots, bent wing shapes, twin upright tail fins, colors and all proportions.

The ship has exactly TWO engines stacked VERTICALLY, one ABOVE the other. The FRONT 3/4, REAR 3/4 and SIDE of this sheet already show the correct arrangement. The TOP panel incorrectly shows those engines SIDE BY SIDE. Fix that panel.

In the TOP view, both engine axes must project onto the SAME LONGITUDINAL CENTERLINE. Show ONLY ONE central cylindrical engine housing footprint because the lower engine is occluded underneath the upper one. Keep the two small dorsal fin roots beside this upper housing and the existing lower tailplane tips; do NOT confuse the twin fins with twin engines. Remove the erroneous lateral duplicate cylinder on either side. Narrow only the incorrectly duplicated aft engine footprint, not the hull or wings. The upper cylinder should visually match one of the vertical stack cylinders in the rear panel. Do not remove the lower engine from SIDE or REAR.

Input 2 is the real native Eagle all-view sheet, solely to demonstrate correct top projection of a vertical stack. Do not copy its design, nose, wing contour, fin or palette into EP11.

Return the whole four-view EP11 sheet with only the TOP engine projection corrected. No new variants, views, captions, annotations, mechanical details or other edits.
```

