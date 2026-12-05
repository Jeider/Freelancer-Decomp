# Eagle EP14 / EP15 — умеренное возвращение от EP12

2026-12-04. Встроенный image_gen.imagegen. Число фактических вызовов: 4.
Две переработки EP12 с более вытянутым корпусом, более узким передом и крыльями ближе к середине. Сохраняются новое оформление бортов, родное стекло и вертикальные двигатели.

Обычные текстуры Civilian; меняется конструкция. Пиратский рескин и новая шероховатость не создавались.
EP14/EP15 отклонены. Пользователь требует детально изучить исходный Eagle и сделать его более выразительным, боевым и геометрически насыщенным. Исправление направления крыла не решило художественную задачу. EP03 и EP13 остаются прототипами первой тройки.
Исходные PNG сохранены без редактирования кодом.
Seed, quality и размер не задавались параметрами; transparent_background=false. Размер листа задан словами в промпте.

Журнал этапа: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_06\README.md](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_06/README.md)

Источник Eagle: [D:\Games\FL_MOD\DATA\ships\civilian\cv_vheavy_fighter\civ_elite.cmp](D:/Games/FL_MOD/DATA/ships/civilian/cv_vheavy_fighter/civ_elite.cmp)
SHA256: `c4a564b359a636a18e1c7ab2c55aafe5c37d106a4274fe8e37eaeaab266075b6`.

## EP14 — Продольные плечи

Умеренно вытянутый корпус EP12 с более узким передом; продольные боковые рёбра ведут к небольшим кормовым килям, тонкие крылья возвращаются к размаху вперёд.

Статус: superseded_by_EP14_R1_forward_wing_sweep.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_06\EP14.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_06/EP14.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-7734a350-aa5d-427e-a958-7ccf229f4feb.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7734a350-aa5d-427e-a958-7ccf229f4feb.png)
SHA256: `97b43b034299a7365206c8ab1af776ced8d6e8418d74effe29750f03a715c700`; размер: [1536, 1024].

Наблюдения: Просмотрен весь лист. Корпус стал более узким и вытянутым, сохранены новое оформление бортов и вертикальная пара двигателей. Наружные крылья всё ещё направлены назад, вопреки запрошенному возвращению размаха вперёд. Назначена адресная коррекция ориентации основного крыла без изменения корпуса.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_05\EP12.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_05/EP12.png) — `8e8e61642c1723e55ea9f44c780256198854d28c5e48f87c4f27f2ff39801495`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE new COMPLETE alternate Eagle heavy-fighter design sheet by revising the EP12 concept in input 1 toward a MODERATE departure from the native Eagle in input 2. The user judged EP12's broad short front and aft-swept wings too far from the lineage, but previous near-copies of the native high-wing bus were also too close. This revision is a controlled evolution of EP12's whole body, not a tracing of the native ship. Follow the specific new geometry below. Relabel with the new EP identifier.\n\nREFERENCE ROLES:\nInput 1, EP12: starting design to develop. Keep the deliberate new faceted body surfaces, long tapered side ridges and integrated nose. Rebalance these forms.\nInput 2, actual Eagle: anchor overall size, substantial body height, elegant length and thin bent metal wings. Recover its family character without replacing the new body with the original entire long nose module.\nInput 3: preserve ONLY the actual native blue-grey GLASS surface: convex sloping pane, clipped wide upper corners, narrower lower edge, no central mullion, same pilot scale. Reposition that same glass within the new nose. The surrounding frame, chin, cheeks and roof are free.\nInput 4: native normal Civilian olive-brown material tone, restrained rivet rows, stamped diagonal panel fields, dark backed grilles. A colour/material reference, not a source nose to copy.\n\nSHARED MODERATION OF EP12:\nMake its forebody about one-fifth narrower and spread its main body volume more evenly lengthwise. Extend the forward body modestly, around one-eighth of the body length. Aim for the native Eagle's lean LENGTH, without stretching the glass, enlarging the engine group or flattening body height.\nSoften the strongly bulbous front into an elongated faceted oval section with a gently convex roof, upright chamfered flanks, and a short chin below the glass. Retain the redesigned panel boundaries and tapering side ridges; no complete stock cabin pasted on.\nReduce the sharp contrast between wide front and narrow tail: the hull narrows gradually through a sculpted midbody into the aft vertical engine keel. The underside is continuous, with a small closed cargo hatch. No huge waist, roof canyon, disconnected pods or broad manta-like shoulders.\nReturn main wing roots somewhat FORWARD from EP12's far-aft location, roughly to just behind body midpoint. At the roots, wing and body remain visibly different structures. Use THIN formed-metal wings with a visible spanwise crank, not thick blended delta surfaces.\nExactly TWO aft engines VERTICALLY STACKED on the centreline. Rear and side show TWO; TOP shows only ONE overlapped cylinder footprint with the lower engine hidden below. Native-scale engines, normal equipment surfaces.\nPreserve simple folding logic at solid compact wing roots. ALL views fully deployed in FLIGHT. No lattice, external plumbing, added feather arrays, demonic spikes or open scaffold. Bilateral symmetry.\nStandard Civilian materials. No new pirate paint, yellow stripes, extreme wear, rust, battle damage or logo. Alternate construction is enough.\n\nPRESENTATION:\nFour consistent views of this ONE revised ship, complete in every view: FRONT 3/4, REAR 3/4, SIDE, TOP, arranged on a landscape 3:2 sheet with generous margins. Rear view shows the whole ship. Same body, cockpit, roots, fins and engine count in every view. Polished Freelancer-style industrial concept art, moderately detailed riveted plate fields and crisp purposeful geometry. Soft studio light on a neutral pale background, native olive-brown metal, not glossy modern stealth styling. Label only the four views and the specified new title. No source inset, family lineup or extra designs.\n\nEP14 / LONG SHOULDERS:\nOn the moderated elongated body, preserve TWO long shallow shoulder ridges. They start beside and behind the glass and gradually taper toward the upper engine, giving the new hull a recognisable structural feature distinct from the original uninterrupted oval bus. Their side faces frame one long backed grille/recess per side, with a deliberately stepped lower border. Keep them close to the hull, not as wide outriggers or a second hull pair.\nAttach the main wings at about three-fifths of body length and in the upper half of the sides. A short solid outward/upward root plate leads into a broad but THIN angular outboard blade. Unlike EP12, its clipped outer tip reaches FORWARD. In front view, the inner root rises slightly and the long outer panel drops gently, then has one stronger short downward tip bend. Recover the native open-span impression but use an elongated stepped trapezoid plan shape, not the original filled triangular wing.\nKeep EP12's paired aft dorsal stabilizers, but reduce their height by roughly a third and integrate each lower edge into the tapering shoulder ridge. They are small swept trapezoid sheets beside the upper engine. Add a modest separate pair of short lower tailplanes beside the lower engine; their span is only about one-third of the main wing span.\nThe result is a balanced long-bodied alternate Eagle: new longitudinal shoulder construction and integrated nose, familiar thin forward-reaching wing posture, compact distinct layered stern. Preserve a clear height and an unblended separation of main wings from hull.\nTitle: \"EP14 / EAGLE — LONG SHOULDERS\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_05/EP12.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE new COMPLETE alternate Eagle heavy-fighter design sheet by revising the EP12 concept in input 1 toward a MODERATE departure from the native Eagle in input 2. The user judged EP12's broad short front and aft-swept wings too far from the lineage, but previous near-copies of the native high-wing bus were also too close. This revision is a controlled evolution of EP12's whole body, not a tracing of the native ship. Follow the specific new geometry below. Relabel with the new EP identifier.

REFERENCE ROLES:
Input 1, EP12: starting design to develop. Keep the deliberate new faceted body surfaces, long tapered side ridges and integrated nose. Rebalance these forms.
Input 2, actual Eagle: anchor overall size, substantial body height, elegant length and thin bent metal wings. Recover its family character without replacing the new body with the original entire long nose module.
Input 3: preserve ONLY the actual native blue-grey GLASS surface: convex sloping pane, clipped wide upper corners, narrower lower edge, no central mullion, same pilot scale. Reposition that same glass within the new nose. The surrounding frame, chin, cheeks and roof are free.
Input 4: native normal Civilian olive-brown material tone, restrained rivet rows, stamped diagonal panel fields, dark backed grilles. A colour/material reference, not a source nose to copy.

SHARED MODERATION OF EP12:
Make its forebody about one-fifth narrower and spread its main body volume more evenly lengthwise. Extend the forward body modestly, around one-eighth of the body length. Aim for the native Eagle's lean LENGTH, without stretching the glass, enlarging the engine group or flattening body height.
Soften the strongly bulbous front into an elongated faceted oval section with a gently convex roof, upright chamfered flanks, and a short chin below the glass. Retain the redesigned panel boundaries and tapering side ridges; no complete stock cabin pasted on.
Reduce the sharp contrast between wide front and narrow tail: the hull narrows gradually through a sculpted midbody into the aft vertical engine keel. The underside is continuous, with a small closed cargo hatch. No huge waist, roof canyon, disconnected pods or broad manta-like shoulders.
Return main wing roots somewhat FORWARD from EP12's far-aft location, roughly to just behind body midpoint. At the roots, wing and body remain visibly different structures. Use THIN formed-metal wings with a visible spanwise crank, not thick blended delta surfaces.
Exactly TWO aft engines VERTICALLY STACKED on the centreline. Rear and side show TWO; TOP shows only ONE overlapped cylinder footprint with the lower engine hidden below. Native-scale engines, normal equipment surfaces.
Preserve simple folding logic at solid compact wing roots. ALL views fully deployed in FLIGHT. No lattice, external plumbing, added feather arrays, demonic spikes or open scaffold. Bilateral symmetry.
Standard Civilian materials. No new pirate paint, yellow stripes, extreme wear, rust, battle damage or logo. Alternate construction is enough.

PRESENTATION:
Four consistent views of this ONE revised ship, complete in every view: FRONT 3/4, REAR 3/4, SIDE, TOP, arranged on a landscape 3:2 sheet with generous margins. Rear view shows the whole ship. Same body, cockpit, roots, fins and engine count in every view. Polished Freelancer-style industrial concept art, moderately detailed riveted plate fields and crisp purposeful geometry. Soft studio light on a neutral pale background, native olive-brown metal, not glossy modern stealth styling. Label only the four views and the specified new title. No source inset, family lineup or extra designs.

EP14 / LONG SHOULDERS:
On the moderated elongated body, preserve TWO long shallow shoulder ridges. They start beside and behind the glass and gradually taper toward the upper engine, giving the new hull a recognisable structural feature distinct from the original uninterrupted oval bus. Their side faces frame one long backed grille/recess per side, with a deliberately stepped lower border. Keep them close to the hull, not as wide outriggers or a second hull pair.
Attach the main wings at about three-fifths of body length and in the upper half of the sides. A short solid outward/upward root plate leads into a broad but THIN angular outboard blade. Unlike EP12, its clipped outer tip reaches FORWARD. In front view, the inner root rises slightly and the long outer panel drops gently, then has one stronger short downward tip bend. Recover the native open-span impression but use an elongated stepped trapezoid plan shape, not the original filled triangular wing.
Keep EP12's paired aft dorsal stabilizers, but reduce their height by roughly a third and integrate each lower edge into the tapering shoulder ridge. They are small swept trapezoid sheets beside the upper engine. Add a modest separate pair of short lower tailplanes beside the lower engine; their span is only about one-third of the main wing span.
The result is a balanced long-bodied alternate Eagle: new longitudinal shoulder construction and integrated nose, familiar thin forward-reaching wing posture, compact distinct layered stern. Preserve a clear height and an unblended separation of main wings from hull.
Title: "EP14 / EAGLE — LONG SHOULDERS".
```

## EP15 — Ломаные плечи и кормовой гребень

Вытянутый корпус с умеренно расширенной серединой; боковые скосы переходят в короткие корни ломаного крыла, а корму связывает невысокий центральный гребень.

Статус: superseded_by_EP15_R1_forward_wing_sweep.

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_06\EP15.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_06/EP15.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-871a8942-3d7d-4991-b0b6-f4348a316cd8.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-871a8942-3d7d-4991-b0b6-f4348a316cd8.png)
SHA256: `dbb3a1c3eea9a55b4bafc0e59aef8b9b8935484adb7ac22bba8a27c27e04d133`; размер: [1536, 1024].

Наблюдения: Просмотрен весь лист. Корпус стал более узким и вытянутым, сохранены новое оформление бортов и вертикальная пара двигателей. Наружные крылья всё ещё направлены назад, вопреки запрошенному возвращению размаха вперёд. Назначена адресная коррекция ориентации основного крыла без изменения корпуса.

Референсы в фактическом порядке:

1. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_05\EP12.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_05/EP12.png) — `8e8e61642c1723e55ea9f44c780256198854d28c5e48f87c4f27f2ff39801495`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.
3. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\references\glazing_only\native_glass.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg) — `a39bc9216b4e372d510713e4953940a2b04576e0b3cd217c2fb3cd5a37bdf3fd`.
4. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\cockpit_reference.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg) — `aeb1cad9842481bfe5c803efa7bbd19bf50986173e5b3cc4b11191189fb65dcb`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCreate ONE new COMPLETE alternate Eagle heavy-fighter design sheet by revising the EP12 concept in input 1 toward a MODERATE departure from the native Eagle in input 2. The user judged EP12's broad short front and aft-swept wings too far from the lineage, but previous near-copies of the native high-wing bus were also too close. This revision is a controlled evolution of EP12's whole body, not a tracing of the native ship. Follow the specific new geometry below. Relabel with the new EP identifier.\n\nREFERENCE ROLES:\nInput 1, EP12: starting design to develop. Keep the deliberate new faceted body surfaces, long tapered side ridges and integrated nose. Rebalance these forms.\nInput 2, actual Eagle: anchor overall size, substantial body height, elegant length and thin bent metal wings. Recover its family character without replacing the new body with the original entire long nose module.\nInput 3: preserve ONLY the actual native blue-grey GLASS surface: convex sloping pane, clipped wide upper corners, narrower lower edge, no central mullion, same pilot scale. Reposition that same glass within the new nose. The surrounding frame, chin, cheeks and roof are free.\nInput 4: native normal Civilian olive-brown material tone, restrained rivet rows, stamped diagonal panel fields, dark backed grilles. A colour/material reference, not a source nose to copy.\n\nSHARED MODERATION OF EP12:\nMake its forebody about one-fifth narrower and spread its main body volume more evenly lengthwise. Extend the forward body modestly, around one-eighth of the body length. Aim for the native Eagle's lean LENGTH, without stretching the glass, enlarging the engine group or flattening body height.\nSoften the strongly bulbous front into an elongated faceted oval section with a gently convex roof, upright chamfered flanks, and a short chin below the glass. Retain the redesigned panel boundaries and tapering side ridges; no complete stock cabin pasted on.\nReduce the sharp contrast between wide front and narrow tail: the hull narrows gradually through a sculpted midbody into the aft vertical engine keel. The underside is continuous, with a small closed cargo hatch. No huge waist, roof canyon, disconnected pods or broad manta-like shoulders.\nReturn main wing roots somewhat FORWARD from EP12's far-aft location, roughly to just behind body midpoint. At the roots, wing and body remain visibly different structures. Use THIN formed-metal wings with a visible spanwise crank, not thick blended delta surfaces.\nExactly TWO aft engines VERTICALLY STACKED on the centreline. Rear and side show TWO; TOP shows only ONE overlapped cylinder footprint with the lower engine hidden below. Native-scale engines, normal equipment surfaces.\nPreserve simple folding logic at solid compact wing roots. ALL views fully deployed in FLIGHT. No lattice, external plumbing, added feather arrays, demonic spikes or open scaffold. Bilateral symmetry.\nStandard Civilian materials. No new pirate paint, yellow stripes, extreme wear, rust, battle damage or logo. Alternate construction is enough.\n\nPRESENTATION:\nFour consistent views of this ONE revised ship, complete in every view: FRONT 3/4, REAR 3/4, SIDE, TOP, arranged on a landscape 3:2 sheet with generous margins. Rear view shows the whole ship. Same body, cockpit, roots, fins and engine count in every view. Polished Freelancer-style industrial concept art, moderately detailed riveted plate fields and crisp purposeful geometry. Soft studio light on a neutral pale background, native olive-brown metal, not glossy modern stealth styling. Label only the four views and the specified new title. No source inset, family lineup or extra designs.\n\nEP15 / CRANKED SHOULDERS:\nUse the same moderation of EP12's exaggerated front, but concentrate the body's modest width around the MIDBODY wing mounts rather than keeping wide forward cheeks. The forebody narrows gently toward the native glass. Its roof flows into one shallow raised centre spine above the upper engine. Side sections change twice: an upright forward flank, a short diagonal shoulder panel at midbody, then a narrower rear support. No broad uninterrupted slab and no deeply dropped waist.\nThe thin main wings emerge from short solid shoulders just aft of midlength, at upper-side height rather than underneath the belly. Their root panels sweep slightly BACK and outward, then make an angular elbow; the tapered outer panels reach FORWARD and drop gently in height. Give the outer trailing edge one open, shallow angular notch near the elbow, not holes punched in the panel. Keep wing tips long and clipped rather than tiny, broad round or hooked. The root must remain a small mechanical part, not a giant block on top of the roof.\nReplace EP12's twin high fins with ONE medium-low dorsal trapezoid integrated into the centre spine. It is broader along the hull than it is tall, with a small step in its trailing edge; clearly less tall than the native sail. The vertical engine cylinders remain individually readable under it. A small lower tailplane pair projects diagonally back/out from short side shelves at the lower engine.\nThis variant should feel like a different plausible Eagle derivative with a new midbody-to-wing transition and a restrained rear spine, while retaining the elongated body, thin bent wings and substantial vertical engine mass. Do not merely restore the original bus, original wing outline and original dorsal sail.\nTitle: \"EP15 / EAGLE — CRANKED SHOULDERS\".",
  "referenced_image_paths": [
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_05/EP12.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/references/glazing_only/native_glass.jpg",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/cockpit_reference.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Create ONE new COMPLETE alternate Eagle heavy-fighter design sheet by revising the EP12 concept in input 1 toward a MODERATE departure from the native Eagle in input 2. The user judged EP12's broad short front and aft-swept wings too far from the lineage, but previous near-copies of the native high-wing bus were also too close. This revision is a controlled evolution of EP12's whole body, not a tracing of the native ship. Follow the specific new geometry below. Relabel with the new EP identifier.

REFERENCE ROLES:
Input 1, EP12: starting design to develop. Keep the deliberate new faceted body surfaces, long tapered side ridges and integrated nose. Rebalance these forms.
Input 2, actual Eagle: anchor overall size, substantial body height, elegant length and thin bent metal wings. Recover its family character without replacing the new body with the original entire long nose module.
Input 3: preserve ONLY the actual native blue-grey GLASS surface: convex sloping pane, clipped wide upper corners, narrower lower edge, no central mullion, same pilot scale. Reposition that same glass within the new nose. The surrounding frame, chin, cheeks and roof are free.
Input 4: native normal Civilian olive-brown material tone, restrained rivet rows, stamped diagonal panel fields, dark backed grilles. A colour/material reference, not a source nose to copy.

SHARED MODERATION OF EP12:
Make its forebody about one-fifth narrower and spread its main body volume more evenly lengthwise. Extend the forward body modestly, around one-eighth of the body length. Aim for the native Eagle's lean LENGTH, without stretching the glass, enlarging the engine group or flattening body height.
Soften the strongly bulbous front into an elongated faceted oval section with a gently convex roof, upright chamfered flanks, and a short chin below the glass. Retain the redesigned panel boundaries and tapering side ridges; no complete stock cabin pasted on.
Reduce the sharp contrast between wide front and narrow tail: the hull narrows gradually through a sculpted midbody into the aft vertical engine keel. The underside is continuous, with a small closed cargo hatch. No huge waist, roof canyon, disconnected pods or broad manta-like shoulders.
Return main wing roots somewhat FORWARD from EP12's far-aft location, roughly to just behind body midpoint. At the roots, wing and body remain visibly different structures. Use THIN formed-metal wings with a visible spanwise crank, not thick blended delta surfaces.
Exactly TWO aft engines VERTICALLY STACKED on the centreline. Rear and side show TWO; TOP shows only ONE overlapped cylinder footprint with the lower engine hidden below. Native-scale engines, normal equipment surfaces.
Preserve simple folding logic at solid compact wing roots. ALL views fully deployed in FLIGHT. No lattice, external plumbing, added feather arrays, demonic spikes or open scaffold. Bilateral symmetry.
Standard Civilian materials. No new pirate paint, yellow stripes, extreme wear, rust, battle damage or logo. Alternate construction is enough.

PRESENTATION:
Four consistent views of this ONE revised ship, complete in every view: FRONT 3/4, REAR 3/4, SIDE, TOP, arranged on a landscape 3:2 sheet with generous margins. Rear view shows the whole ship. Same body, cockpit, roots, fins and engine count in every view. Polished Freelancer-style industrial concept art, moderately detailed riveted plate fields and crisp purposeful geometry. Soft studio light on a neutral pale background, native olive-brown metal, not glossy modern stealth styling. Label only the four views and the specified new title. No source inset, family lineup or extra designs.

EP15 / CRANKED SHOULDERS:
Use the same moderation of EP12's exaggerated front, but concentrate the body's modest width around the MIDBODY wing mounts rather than keeping wide forward cheeks. The forebody narrows gently toward the native glass. Its roof flows into one shallow raised centre spine above the upper engine. Side sections change twice: an upright forward flank, a short diagonal shoulder panel at midbody, then a narrower rear support. No broad uninterrupted slab and no deeply dropped waist.
The thin main wings emerge from short solid shoulders just aft of midlength, at upper-side height rather than underneath the belly. Their root panels sweep slightly BACK and outward, then make an angular elbow; the tapered outer panels reach FORWARD and drop gently in height. Give the outer trailing edge one open, shallow angular notch near the elbow, not holes punched in the panel. Keep wing tips long and clipped rather than tiny, broad round or hooked. The root must remain a small mechanical part, not a giant block on top of the roof.
Replace EP12's twin high fins with ONE medium-low dorsal trapezoid integrated into the centre spine. It is broader along the hull than it is tall, with a small step in its trailing edge; clearly less tall than the native sail. The vertical engine cylinders remain individually readable under it. A small lower tailplane pair projects diagonally back/out from short side shelves at the lower engine.
This variant should feel like a different plausible Eagle derivative with a new midbody-to-wing transition and a restrained rear spine, while retaining the elongated body, thin bent wings and substantial vertical engine mass. Do not merely restore the original bus, original wing outline and original dorsal sail.
Title: "EP15 / EAGLE — CRANKED SHOULDERS".
```

## EP14_R1 — Продольные плечи

Умеренно вытянутый корпус EP12 с более узким передом; продольные боковые рёбра ведут к небольшим кормовым килям, тонкие крылья возвращаются к размаху вперёд.

Статус: Отклонён: требуется подробнее изучить исходный Eagle и усилить его боевой характер и геометрические детали..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_06\EP14_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_06/EP14_R1.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-e938f000-41b1-480d-8111-f8ea848e1a6b.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-e938f000-41b1-480d-8111-f8ea848e1a6b.png)
SHA256: `f65ec97fea8abb759a4b687a1bf165642b82ad5ebfda00296dfccc0b32640105`; размер: [1536, 1024].

Наблюдения: Исправленный лист просмотрен: наружные концы основных крыльев направлены к носу, явно впереди корней на TOP и SIDE. Корпус и кормовое устройство визуально сохранены. Два двигателя вертикальны на REAR/SIDE, сверху один общий след. Все виды целые. Точная сетка стекла, единая геометрия проекций и механика не проверены; художественного выбора пока нет.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-7734a350-aa5d-427e-a958-7ccf229f4feb.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7734a350-aa5d-427e-a958-7ccf229f4feb.png) — `97b43b034299a7365206c8ab1af776ced8d6e8418d74effe29750f03a715c700`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCorrect ONLY the MAIN WING SWEEP DIRECTION in the existing EP14 complete four-view concept sheet in input 1. Preserve the designed hull shape, proportions, nose, glazing, engine stack, tail fins, small lower tailplanes, material colour, panels, title and four-view layout. This is a local wing-geometry correction, not a new whole spacecraft.\n\nCurrently the two main wing tips sweep BACK toward the engines. They must instead reach FORWARD toward the NOSE, as in the actual native Eagle in input 2. Keep the existing wing root attachment points on the hull. Redesign only the spanwise outline so that each outer tip is noticeably AHEAD of its root in the fore-aft direction, by about one-sixth of the hull length.\n\nCRITICAL TOP-VIEW GEOMETRY:\nIn the bottom-right TOP panel of input 1, the nose points LEFT and engines are on the RIGHT. Therefore BOTH outer wing tips must move LEFT of their respective main wing root positions. The wing outline must open FORWARD, toward the nose. A tip still to the RIGHT of its root is incorrect. Keep two mirrored wings. Do not rotate the body, camera or entire top view to fake this change.\nMaintain the current main wings' long thin formed-metal blades, clipped polygonal tips, spanwise elbows and modest downward outer bend. Do not replace them with thick blended deltas, upturned loops, giant feathers, symmetrical straight crossbars or tiny tabs. Keep the calmer elongated trapezoidal wing outline of this variant.\nPropagate this SAME corrected forward sweep faithfully into FRONT 3/4, REAR 3/4 and SIDE. The tips should project forward of the roots there too. Keep wing span and total ship height comparable to input 1.\n\nInput 2 demonstrates only the native FORWARD-REACHING wing posture and thin bent metal construction. Do not copy its nose, hull, tall dorsal fin, textures or original triangular outline. Do not change the EP14 body at all.\nRetain two centerline engines stacked vertically, two visible in REAR/SIDE and one overlapped footprint in TOP. Return the whole four-view EP14 sheet, with all wing tips inside generous margins. No added views, labels, variants or details.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-7734a350-aa5d-427e-a958-7ccf229f4feb.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Correct ONLY the MAIN WING SWEEP DIRECTION in the existing EP14 complete four-view concept sheet in input 1. Preserve the designed hull shape, proportions, nose, glazing, engine stack, tail fins, small lower tailplanes, material colour, panels, title and four-view layout. This is a local wing-geometry correction, not a new whole spacecraft.

Currently the two main wing tips sweep BACK toward the engines. They must instead reach FORWARD toward the NOSE, as in the actual native Eagle in input 2. Keep the existing wing root attachment points on the hull. Redesign only the spanwise outline so that each outer tip is noticeably AHEAD of its root in the fore-aft direction, by about one-sixth of the hull length.

CRITICAL TOP-VIEW GEOMETRY:
In the bottom-right TOP panel of input 1, the nose points LEFT and engines are on the RIGHT. Therefore BOTH outer wing tips must move LEFT of their respective main wing root positions. The wing outline must open FORWARD, toward the nose. A tip still to the RIGHT of its root is incorrect. Keep two mirrored wings. Do not rotate the body, camera or entire top view to fake this change.
Maintain the current main wings' long thin formed-metal blades, clipped polygonal tips, spanwise elbows and modest downward outer bend. Do not replace them with thick blended deltas, upturned loops, giant feathers, symmetrical straight crossbars or tiny tabs. Keep the calmer elongated trapezoidal wing outline of this variant.
Propagate this SAME corrected forward sweep faithfully into FRONT 3/4, REAR 3/4 and SIDE. The tips should project forward of the roots there too. Keep wing span and total ship height comparable to input 1.

Input 2 demonstrates only the native FORWARD-REACHING wing posture and thin bent metal construction. Do not copy its nose, hull, tall dorsal fin, textures or original triangular outline. Do not change the EP14 body at all.
Retain two centerline engines stacked vertically, two visible in REAR/SIDE and one overlapped footprint in TOP. Return the whole four-view EP14 sheet, with all wing tips inside generous margins. No added views, labels, variants or details.
```

## EP15_R1 — Ломаные плечи и кормовой гребень

Вытянутый корпус с умеренно расширенной серединой; боковые скосы переходят в короткие корни ломаного крыла, а корму связывает невысокий центральный гребень.

Статус: Отклонён: задача — сделать сам Eagle более выразительным и боевым, а не только отличить его форму..

Результат: [D:\work\Freelancer-Decomp\out\ship_design\cv_family\pir\bird\concepts\round_06\EP15_R1.png](D:/work/Freelancer-Decomp/out/ship_design/cv_family/pir/bird/concepts/round_06/EP15_R1.png)
Оригинал: [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-6351820d-4279-4160-ab0d-26c4d4ca056c.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-6351820d-4279-4160-ab0d-26c4d4ca056c.png)
SHA256: `76ba88fae811f0986370d1d3035dd54912e786340f11d4e2f1c6036615033e28`; размер: [1536, 1024].

Наблюдения: Исправленный лист просмотрен: наружные концы основных крыльев направлены к носу, явно впереди корней на TOP и SIDE. Корпус и кормовое устройство визуально сохранены. Два двигателя вертикальны на REAR/SIDE, сверху один общий след. Все виды целые. Точная сетка стекла, единая геометрия проекций и механика не проверены; художественного выбора пока нет.

Референсы в фактическом порядке:

1. [C:\Users\Freel\.codex\generated_images\01a1e6a7-c264-7af2-b492-60ed1b9d3daf\exec-871a8942-3d7d-4991-b0b6-f4348a316cd8.png](C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-871a8942-3d7d-4991-b0b6-f4348a316cd8.png) — `dbb3a1c3eea9a55b4bafc0e59aef8b9b8935484adb7ac22bba8a27c27e04d133`.
2. [D:\work\Freelancer-Decomp\out\ship_design\cv_family\normal\vheavy_fighter\native_flight.jpg](D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg) — `e6395a9b4cb63e67ef0c54d50c6d88f31715ce90010698d435bba59719d221db`.

Фактические аргументы вызова:

```json
{
  "prompt": "Use case: precise-object-edit.\nCorrect ONLY the MAIN WING SWEEP DIRECTION in the existing EP15 complete four-view concept sheet in input 1. Preserve the designed hull shape, proportions, nose, glazing, engine stack, tail fins, small lower tailplanes, material colour, panels, title and four-view layout. This is a local wing-geometry correction, not a new whole spacecraft.\n\nCurrently the two main wing tips sweep BACK toward the engines. They must instead reach FORWARD toward the NOSE, as in the actual native Eagle in input 2. Keep the existing wing root attachment points on the hull. Redesign only the spanwise outline so that each outer tip is noticeably AHEAD of its root in the fore-aft direction, by about one-sixth of the hull length.\n\nCRITICAL TOP-VIEW GEOMETRY:\nIn the bottom-right TOP panel of input 1, the nose points LEFT and engines are on the RIGHT. Therefore BOTH outer wing tips must move LEFT of their respective main wing root positions. The wing outline must open FORWARD, toward the nose. A tip still to the RIGHT of its root is incorrect. Keep two mirrored wings. Do not rotate the body, camera or entire top view to fake this change.\nMaintain the current main wings' long thin formed-metal blades, clipped polygonal tips, spanwise elbows and modest downward outer bend. Do not replace them with thick blended deltas, upturned loops, giant feathers, symmetrical straight crossbars or tiny tabs. Keep the shallow angular trailing-edge notch near each elbow as part of this variant.\nPropagate this SAME corrected forward sweep faithfully into FRONT 3/4, REAR 3/4 and SIDE. The tips should project forward of the roots there too. Keep wing span and total ship height comparable to input 1.\n\nInput 2 demonstrates only the native FORWARD-REACHING wing posture and thin bent metal construction. Do not copy its nose, hull, tall dorsal fin, textures or original triangular outline. Do not change the EP15 body at all.\nRetain two centerline engines stacked vertically, two visible in REAR/SIDE and one overlapped footprint in TOP. Return the whole four-view EP15 sheet, with all wing tips inside generous margins. No added views, labels, variants or details.",
  "referenced_image_paths": [
    "C:/Users/Freel/.codex/generated_images/01a1e6a7-c264-7af2-b492-60ed1b9d3daf/exec-871a8942-3d7d-4991-b0b6-f4348a316cd8.png",
    "D:/work/Freelancer-Decomp/out/ship_design/cv_family/normal/vheavy_fighter/native_flight.jpg"
  ],
  "transparent_background": false
}
```

Точный текст prompt:

```text
Use case: precise-object-edit.
Correct ONLY the MAIN WING SWEEP DIRECTION in the existing EP15 complete four-view concept sheet in input 1. Preserve the designed hull shape, proportions, nose, glazing, engine stack, tail fins, small lower tailplanes, material colour, panels, title and four-view layout. This is a local wing-geometry correction, not a new whole spacecraft.

Currently the two main wing tips sweep BACK toward the engines. They must instead reach FORWARD toward the NOSE, as in the actual native Eagle in input 2. Keep the existing wing root attachment points on the hull. Redesign only the spanwise outline so that each outer tip is noticeably AHEAD of its root in the fore-aft direction, by about one-sixth of the hull length.

CRITICAL TOP-VIEW GEOMETRY:
In the bottom-right TOP panel of input 1, the nose points LEFT and engines are on the RIGHT. Therefore BOTH outer wing tips must move LEFT of their respective main wing root positions. The wing outline must open FORWARD, toward the nose. A tip still to the RIGHT of its root is incorrect. Keep two mirrored wings. Do not rotate the body, camera or entire top view to fake this change.
Maintain the current main wings' long thin formed-metal blades, clipped polygonal tips, spanwise elbows and modest downward outer bend. Do not replace them with thick blended deltas, upturned loops, giant feathers, symmetrical straight crossbars or tiny tabs. Keep the shallow angular trailing-edge notch near each elbow as part of this variant.
Propagate this SAME corrected forward sweep faithfully into FRONT 3/4, REAR 3/4 and SIDE. The tips should project forward of the roots there too. Keep wing span and total ship height comparable to input 1.

Input 2 demonstrates only the native FORWARD-REACHING wing posture and thin bent metal construction. Do not copy its nose, hull, tall dorsal fin, textures or original triangular outline. Do not change the EP15 body at all.
Retain two centerline engines stacked vertically, two visible in REAR/SIDE and one overlapped footprint in TOP. Return the whole four-view EP15 sheet, with all wing tips inside generous margins. No added views, labels, variants or details.
```

