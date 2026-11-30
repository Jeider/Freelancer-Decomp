"""BHP12 wing/fin/engine concept batch: exact prompts and offline gallery only."""
import argparse
import hashlib
import html
import json
import shutil
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
TOPIC = REPO / 'out/ship_design/bh_family/pirate'
ROUND = TOPIC / 'concepts/round_04'
BASE = TOPIC / 'concepts/round_03/bh_pirate_BHP12_family.png'
USER = 'мне нравитяся bhp12. но крылья не очень. попробуй придумать разные варианты. то е сть можешь форму пираньи оставить (bw_fighter) и дальше играть с крыльями и плавниками. и позициями двигателей. сделай мне 20 вариантов'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


COMMON = '''Use case: precise-object-edit. Develop ONE new wing/fin/engine arrangement for the approved BHP12 PIRATE BOUNTY HUNTER fighter family from Freelancer. The user likes BHP12's body but dislikes its wings. Preserve its body while making the specified appendage arrangement clearly different.
REFERENCE 1 is the BHP12 design to edit. Keep its upright compact rounded nose, modest continuous shoulders, flat brown flank recess, lower hull undercut, width, length, materials, level of detail and pirate mechanical character. No swollen egg body, no added giant caves, no new nose. Keep the FIGHTER top row essentially identical to the original BHP12 Piranha; it is the family anchor with ONE engine and no broad side wings. Changes below apply to ELITE and VHEAVY.
REFERENCE 2 is the authoritative native cockpit glass/frame. Preserve its tall shield-shaped central pane and one rounded oval side pane each side, two original slanted frame strips, original curvature and scale. The small top equipment pad is optional. No new window partitions, horizontal visor, jet canopy, larger glass mask or stretched glazing. Improve accuracy to this reference without changing the surrounding BHP12 hull. Same physical cockpit for all three classes.

EDIT SCOPE: completely replace BHP12's ELITE/VHEAVY wings and dorsal/ventral fins with the specific arrangement below. Do not just tweak the old forward-pointing chevron by a few degrees. The silhouette difference must be clearly visible at thumbnail size. Keep the approved central hull; reshape only local attachment seats and stern collars as needed. ELITE and VHEAVY each have exactly TWO engines, FIGHTER ONE. The VHEAVY develops the same wing idea with a broader outer panel or a second articulated section, not simply a scaled-up image. Do not add extra engines. Maintain bilateral symmetry except deliberate fore/aft offsets of a centerline vertical pair.
Use integrated stout wing bearings seated on the hull, one or two solid folding panels, visible hinge boundaries. Thin blades with real thickness; not huge slabs, trusses or skeletal frames. Fins are engineered solid control planes, not spikes, feathers, horns or animal anatomy. Keep the unobstructed small two-leaf dorsal cargo hatch and future folding clearance. No animation arrows or claimed validated motion. All views in extended FLIGHT. Preserve moderate panel detail, pale metal/ochre/dark brown palette, restrained wear, no junk wreck, pipe forest, dense rivets, skulls, teeth, flags or demons. The feel is mechanical pirate Piranha, not a literal fish.

ENGINE VIEW CONSISTENCY: exhausts face AFT along the hull. Front 3/4 sees CLOSED front housings, never exhaust mouths pointing at the viewer. Rear 3/4 sees the exhaust exits. SIDE shows both engines when vertically stacked, only overlapping silhouettes when placed side-by-side at the same height. The engine count/axes/height and wing-root locations MUST agree within each row. Read the specified engine arrangement literally rather than defaulting every variation to the BHP12 vertical pair.

SHEET: retain the readable landscape 3:2 format, neutral pale backdrop and clean industrial concept rendering. Three rows FIGHTER / ELITE / VHEAVY, three columns FRONT 3/4 / REAR 3/4 / SIDE. NINE whole ships, equal useful front/rear size, generous margins around every wing tip, no cropped craft, no isolated stern. SIDE is an actual side profile. The full family remains visible. Replace the title with the new identifier specified below. No paragraphs or arrows on the image.
'''

# Every entry changes the actual wing planform/section, fin architecture and/or engine seats.
SPECS = [
('BHP13', 'Прямые консоли', 'vertical', 'Прямые трапециевидные консоли; высокая одиночная спинная плоскость; вертикальные двигатели.',
 'Straight unswept lateral wings, constant-chord inner rectangle and clipped trapezoid outer panel; trailing edge almost straight, no forward chevron. Low-midbody hinges, slight 8-degree downward angle. Single tall narrow trapezoid dorsal fin with straight cut tip, one short rectangular ventral fin. Two heavy engines vertically stacked centrally at the stern.'),
('BHP14', 'Обратная стрела', 'horizontal', 'Выраженная обратная стреловидность, парные верхние плавники и горизонтальная корма.',
 'Clearly FORWARD-SWEPT wings, 35-degree forward sweep, long narrow flat outer blades and straight leading edges, unlike the chunky bent BHP12 wings. Short straight root segment then one hinge. Two short outward-canted dorsal fins on aft shoulders, no tall central sail. Compact horizontal engine pair at midbody height; local stern shoulders only, keep the main body narrow.'),
('BHP15', 'Стрела назад', 'vertical', 'Длинные узкие крылья назад, низкий верхний плавник и два нижних.',
 'Strongly AFT-SWEPT narrow wings, 40-degree backward sweep, pointed but clipped outer ends finishing aft of the stern, only moderate span. Midbody roots and long straight leading edges. Low swept center dorsal fin and TWO little ventral fins near stern, no tall lower central sail. Compact central vertical engine pair. Retain bare BHP12 hull silhouette between attachments.'),
('BHP16', 'Чайка', 'horizontal_low', 'Поднятые корни и горизонтальные внешние лопасти; низкая пара двигателей.',
 'GULL wings with a clear upward-angled short inner panel (about 30 degrees), then a hinge into level straight outer panel. The wing has a distinct raised elbow in front/rear views, not a flat chevron. Roots at native midbody height. Two squat dorsal plates flanking the hatch, one thin rear ventral keel. Horizontal engine pair low on stern, beneath the raised wing shoulders, closed short engine seats.'),
('BHP17', 'Обратная чайка', 'horizontal_high', 'Опущенные локти крыльев и высокая компактная корма.',
 'INVERTED GULL wings: short inner panel angles DOWN about 30 degrees from the midbody, outer panel returns to horizontal. Visible low elbow and a real hinge, thin clipped outer blades. Low long dorsal fin, split short ventral tips away from wing folding path. Horizontal engines high at the rear shoulders, clearly ABOVE the wing hinges, compact solid seats, not tall pylons.'),
('BHP18', 'Высокое крыло', 'vertical', 'Высокие корни, опущенные законцовки и парные небольшие плавники.',
 'HIGH wing mounted on the upper flank immediately below the roof shoulders, short stout sockets, no freestanding supports. Straight broad inner panel, narrow outer panel angled down 20 degrees, square clipped tips. Two short aft dorsal fins, no huge central dorsal fin. One shallow ventral keel. Vertical central engine pair. High wing roots remain clear of the central cargo hatch.'),
('BHP19', 'Низкая несущая плоскость', 'horizontal_high', 'Низкие плоские крылья, высокий верхний плавник и верхние двигатели.',
 'LOW wing at lower-flank/keel level, thin flat moderately swept-back broad trapezoids with nearly straight tips. Rounded native forebody remains exposed above the roots. One tall slim straight-backed dorsal fin; remove tall ventral fin and use two tiny ventral stabilizers aft. Horizontal engine pair high on stern. No wingtip engines.'),
('BHP20', 'Ромбовидные лопасти', 'vertical', 'Короткие широкие ромбы, короткие верхний и нижний плавники.',
 'Short broad DIAMOND wings: each planform has four clean edges, widest at its middle, a short clipped outer point; not delta wings attached along their full length. Short strong midbody hinge neck, a narrow seam separates one outer folding section. One short pentagonal dorsal fin and one matching compact ventral fin. Vertical central engine pair, no large pods. Compact high-area blades, no forward-reaching chevron.'),
('BHP21', 'Срезанная дельта', 'horizontal', 'Срезанные треугольные крылья, раздельные верхние хвостовые плоскости.',
 'Truncated DELTA wings, triangular thin broad plates swept aft, straight trailing edge near the stern, outer apex cut flat. Clearly defined compact root hinge, not blended into the main hull. Pair of medium straight canted dorsal fins at rear, low ventral keel. Horizontal side-by-side engines recessed in compact stern collars. Vheavy outer triangle splits into one hinged tip.'),
('BHP22', 'Узкий корень — широкая лопасть', 'horizontal_low', 'Короткие силовые корни и расширенные внешние лопасти с прямыми концами.',
 'PADDLE-like engineered wings: short solid narrow root panel leads to a broad flat trapezoid OUTER paddle, straight-edged with clipped corners, not round animal fins. Two visible folding sections. Moderate span, outer chord clearly wider than root chord. Medium swept single dorsal fin, short aft ventral fin. Two engines side-by-side LOW on stern, slightly aft of the wing roots. No pipe arms.'),
('BHP23', 'Две пары консолей', 'vertical', 'Короткие передние и длинные задние консоли; центральная вертикальная корма.',
 'TANDEM wings: two separate lateral wing pairs, short narrow forward stabilizers behind the cockpit and larger aft-swept rear folding wings behind midbody, both joined directly by solid hull sockets. Clear fore/aft gap between pairs; do not connect them into a frame. Elite small forward stubs, vheavy more developed front blades. Single low dorsal keel, no tall ventral sail. Vertical centerline engine pair at stern.'),
('BHP24', 'Раздвоенная консоль', 'horizontal', 'Две раздельные лопасти на общей закрытой корневой опоре.',
 'Each wing root carries TWO distinct solid narrow blades fanning forward and aft in PLAN, like a shallow open V. A short thick closed root hub, no rod skeleton; each blade is an independent flat tapered panel, clean gap open between outer blades, no webbed delta. Single narrow tall dorsal fin, twin tiny ventral fins. Horizontal engine pair at stern center height.'),
('BHP25', 'Диагональный крест', 'horizontal', 'Четыре диагональные лопасти вместо широкого горизонтального крыла.',
 'Four short diagonal folding blades in an X when viewed from front/rear: upper-left/right and lower-left/right, directly attached to stout compact side hubs. Keep cockpit/hull unchanged. No additional broad horizontal wings, no tall central dorsal or ventral fin; just shallow central alignment keels. Elite four narrow clipped trapezoids, vheavy four somewhat broader two-section blades. Compact horizontal rear engine pair BETWEEN the diagonal planes. Not long X-wing booms; blades end around stern.'),
('BHP26', 'Нижний веер', 'vertical', 'Короткие боковые крылья и две нижние расходящиеся плоскости.',
 'Y-shaped control-plane architecture in FRONT/REAR: very short level side wings plus TWO longer angled-down/out ventral blades, separated at the keel. These are flat solid straight-edged mechanical panels, not organic fan membranes. Dorsal fin is only a low ridge. The broad lateral wings of BHP12 must disappear; the low diagonal pair defines the silhouette. Vertical central engine pair, lower engine remains clear of the ventral blades.'),
('BHP27', 'Верхний веер', 'horizontal_low', 'Две верхние наклонные лопасти и короткие горизонтальные консоли.',
 'Two medium upper outward-canted folding fins form a wide V above the rear hull, replacing the single center dorsal fin; solid swept trapezoids with straight tips. Short lateral straight winglets at native midbody roots, no broad long side wings. One shallow ventral keel. Horizontal engine pair LOW on stern. Upper fin bases on aft shoulders leave the central two-leaf hatch completely clear. Distinct high silhouette, not giant horns.'),
('BHP28', 'Крыло с вертикальным концом', 'vertical', 'Прямые консоли с короткими вертикальными законцовками; разнесённые по высоте двигатели.',
 'Straight moderate-span low-mid wings with a short OUTER panel bent upward 70 degrees, creating mechanical vertical end plates, not long curved winglets. One clean outer hinge. Low central dorsal spine and short ventral blade, so end plates dominate the outline. Vertical engine pair with a clearly visible solid waist between collars; lower engine projects slightly farther aft. Keep engine axes parallel and aft-facing.'),
('BHP29', 'Высокие гондолы', 'horizontal_high', 'Узкие крылья ниже двигателей, две короткие верхние гондолы и нижняя пара плавников.',
 'Narrow straight lightly aft-swept wings at the LOWER flank, with separate visible hinge seats. Two compact engine housings mounted HIGH on the aft shoulders, same height side-by-side, broad smooth integral seats, no external pylon cage. Single dorsal fin removed; two thin short ventral fins stabilize the lower silhouette. Engine housings only one nozzle diameter proud of the hull, no huge upper pods.'),
('BHP30', 'Подвесные двигатели', 'horizontal_low', 'Низкие гондолы на коротких цельных опорах, верхние крылья и одиночный плавник.',
 'HIGH straight thin wings with slightly forward-swept clipped outer panels, compact shoulder sockets. Two short engine housings side-by-side LOW beneath the aft flanks on short solid integrated supports, not long booms. Native BHP12 belly stays; engines flank it. One medium broad trapezoid dorsal fin, no long ventral fin. Wide separation between upper wings and lower engine axes creates a distinct readable side silhouette.'),
('BHP31', 'Разнесённая вертикаль', 'vertical_offset', 'Два отдельных центральных двигателя с разным вылетом, узкие составные крылья.',
 'Keep engines on centerline in a VERTICAL pair, but upper engine is recessed deep into aft upper body, lower engine is set distinctly farther aft (about half a nozzle diameter) on a short closed keel seat. No side pods. Thin two-section wings have a short straight root and a long swept-back outer blade at slight upward dihedral. Two very short dorsal fins rather than one sail; one narrow ventral fin terminates ahead of lower exhaust. A clear stepped stern in SIDE, not a flush vertical engine wall.'),
('BHP32', 'Сдвинутая назад плоскость', 'horizontal', 'Крылья ближе к корме, небольшие передние стабилизаторы и компактная горизонтальная пара.',
 'Relocate the MAIN folding wing roots to the AFT third of the BHP12 body using local closed sockets, keeping all central hull shape intact. Wings reach mostly laterally and slightly forward, straight tapered narrow blades, not the old BHP12 chevron. Two tiny fixed forebody stabilizers behind cockpit establish a clear fore/aft hierarchy. One medium dorsal fin moved slightly forward but outside the cargo hatch, short ventral keel. Compact horizontal pair of engines tucked centrally behind the aft wing roots, never on the wing tips.')
]


def prepare():
    ROUND.mkdir(parents=True, exist_ok=True)
    assert not (ROUND / 'prompts.json').exists(), 'Do not replace issued prompts'
    free = shutil.disk_usage(REPO).free / 2**30
    assert free > 3, 'Insufficient free disk space'
    refs = [BASE, REPO / 'out/ship_design/bh_family/references/glazing_only/native_glazing_frame.jpg']
    pack = dict(date='2026-11-25', topic='bh_family', scope='pirate_fighter_family', tool='built-in image_gen',
                user_request=USER, requested_count=20, status='prepared', selected_id=None, basis_id='BHP12',
                basis_scope='body direction liked; wings rejected; fighter anchor may be retained; no final family selection',
                naming_interpretation='Piranha interpreted as bh_fighter; bw_fighter belongs to BW and is not substituted',
                free_disk_gib=round(free, 2), variants=[])
    for ident, title, engine, brief, direction in SPECS:
        pack['variants'].append(dict(id=ident, title_ru=title, engine_layout=engine, brief_ru=brief,
            prompt=COMMON + '\nMANDATORY NEW ARRANGEMENT FOR ELITE / VHEAVY:\n' + direction +
                   '\nThe new silhouette must visibly implement this arrangement in all three views. Title exactly: BH PIRATE FAMILY / ' + ident,
            referenced_image_paths=[p.as_posix() for p in refs],
            ordered_reference_hashes=[dict(path=p.as_posix(), sha256=sha(p)) for p in refs],
            parameters=dict(transparent_background=False)))
    write(ROUND / 'prompts.json', pack)
    write(TOPIC / 'design_basis.json', dict(date=pack['date'], basis_id='BHP12', art=BASE.as_posix(), sha256=sha(BASE),
        status='liked_body_basis_not_final_family_selection', user_request=USER,
        preserve=['BHP12 central hull and proportions', 'native cockpit glass/frame', 'fighter anchor'],
        redesign=['Elite/Vheavy wings', 'dorsal and ventral fins', 'engine positions and local seats'],
        next_round=(ROUND / 'prompts.json').as_posix()))
    print(json.dumps(dict(variants=len(SPECS), free_disk_gib=round(free, 2), folder=ROUND.as_posix())))


def finish():
    pack = read(ROUND / 'prompts.json')
    outputs = []
    for v in pack['variants']:
        meta = read(ROUND / (v['id'] + '.json'))
        for key in ['prompt', 'referenced_image_paths', 'parameters']:
            assert meta[key] == v[key], (v['id'], key)
        for ref in v['ordered_reference_hashes']:
            assert sha(ref['path']) == ref['sha256']
        dst = Path(meta['destination'])
        assert sha(dst) == sha(meta['source'])
        with Image.open(dst) as im:
            size = list(im.size)
            im.verify()
        v.update(generated_output=dst.as_posix(), generated_output_sha256=sha(dst),
                 review_output=dst.as_posix(), generation_status='generated_for_review')
        outputs.append(dict(id=v['id'], path=dst.as_posix(), sha256=sha(dst), size=size, copy_matches_tool_output=True))
    corrections_path = ROUND / 'correction_prompts.json'
    if corrections_path.exists():
        corrections = read(corrections_path)
        for c in corrections['variants']:
            meta = read(ROUND / (c['id'] + '.json'))
            for key in ['prompt', 'referenced_image_paths', 'parameters']:
                assert meta[key] == c[key]
            assert sha(meta['source']) == sha(meta['destination'])
            c.update(generated_output=meta['destination'], generated_output_sha256=sha(meta['destination']),
                     ordered_reference_hashes=[dict(path=p, sha256=sha(p)) for p in c['referenced_image_paths']],
                     generation_status='generated_for_review')
            base = next(v for v in pack['variants'] if v['id'] == c['base_variant'])
            base['review_output'] = c['generated_output']
            base.setdefault('correction_history', []).append(dict(id=c['id'], output=c['generated_output']))
            outputs.append(dict(id=c['id'], path=c['generated_output'], sha256=c['generated_output_sha256']))
        write(corrections_path, corrections)
    assert len(pack['variants']) == 20 and len({sha(v['review_output']) for v in pack['variants']}) == 20
    selection_path = TOPIC / 'selection.json'
    selection = read(selection_path) if selection_path.exists() else None
    selected_id = selection['concept_id'] if selection else None
    pack['selected_id'] = selected_id
    pack['status'] = 'selected_experiments_stopped' if selection else 'complete_for_review'
    if selection:
        pack['selection_evidence'] = selection['user_evidence']
    write(ROUND / 'prompts.json', pack)
    write(ROUND / 'artifacts.json', dict(date=pack['date'], requested_count=20, generated_calls=len(outputs),
        outputs=outputs, model_changed=False, installed=False, selected_id=selected_id, basis_id='BHP12'))
    page = '''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BHP12 — 20 вариантов крыльев</title>
<style>body{max-width:1700px;margin:auto;padding:24px;background:#18232c;color:#ede5d7;font:16px/1.5 system-ui}a{color:#efc88c}img{display:block;width:100%}button{padding:10px 18px;cursor:pointer;background:#364652;color:#fff;border:1px solid #76828a;border-radius:5px}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}.card{background:#293641;padding:12px}.card p{font-size:14px}.card h2{font-size:19px}.card img{cursor:zoom-in}nav{position:sticky;top:0;z-index:2;background:#18232cf2;padding:12px 0;display:flex;gap:15px;align-items:center}dialog{max-width:96vw;width:1600px;background:#18232c;color:#fff;border:1px solid #89949b}dialog::backdrop{background:#000b}dialog img{width:100%}.path{overflow-wrap:anywhere;font-size:13px}details{margin:20px 0}@media(max-width:1000px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:650px){.grid{grid-template-columns:1fr}}</style>
<h1>BHP12 — 20 вариантов крыльев, плавников и двигателей</h1><p>Корпус BHP12 — понравившаяся основа. BHP13–BHP32 развивают Elite и Vheavy; младшая «Пиранья» служит ориентиром. Новая компоновка пока не выбрана.</p>
<p>Нажмите на лист для увеличения; стрелки ← → переключают варианты. Отметьте интересные варианты и включите фильтр для сравнения.</p>
<details><summary>Исходный BHP12</summary><img src="''' + BASE.as_uri() + '''"></details>
<nav><button id="filter">Только отмеченные</button><button id="reset">Сбросить отметки</button><span id="count">20 вариантов</span></nav><div class="grid">'''
    for v in pack['variants']:
        uri = Path(v['review_output']).as_uri()
        page += '<article class="card" data-id="' + v['id'] + '"><h2>' + v['id'] + ' — ' + html.escape(v['title_ru']) + '</h2><img loading="lazy" src="' + uri + '" alt="' + v['id'] + '"><p>' + html.escape(v['brief_ru']) + '</p><label><input type="checkbox"> Отметить для сравнения</label><p class="path"><a href="' + uri + '">' + html.escape(str(Path(v['review_output']))) + '</a></p></article>'
    pp = (ROUND / 'prompts.json').as_posix()
    page += '</div><p>Встроенный image_gen. Родной кокпит обязателен; рисунки не заменяют исходную геометрию. Кинематика новых крыльев ещё не проверена.</p><p class="path">Промпты: <a href="' + Path(pp).as_uri() + '">' + html.escape(str(Path(pp))) + '</a></p><dialog><button id="prev">←</button> <button id="next">→</button> <button id="close">Закрыть</button><h2 id="heading"></h2><img id="large"></dialog>'
    page += '''<script>const cards=[...document.querySelectorAll('.card')],dlg=document.querySelector('dialog');let active=0,filtered=false;function show(i){active=(i+cards.length)%cards.length;document.querySelector('#large').src=cards[active].querySelector('img').src;document.querySelector('#heading').textContent=cards[active].querySelector('h2').textContent;if(!dlg.open)dlg.showModal()}cards.forEach((c,i)=>c.querySelector('img').onclick=()=>show(i));document.querySelector('#close').onclick=()=>dlg.close();document.querySelector('#prev').onclick=()=>show(active-1);document.querySelector('#next').onclick=()=>show(active+1);document.addEventListener('keydown',e=>{if(dlg.open&&e.key==='ArrowLeft')show(active-1);if(dlg.open&&e.key==='ArrowRight')show(active+1)});function filter(){let n=0;cards.forEach(c=>{const on=!filtered||c.querySelector('input').checked;c.style.display=on?'':'none';if(on)n++});document.querySelector('#count').textContent=n+' вариантов';document.querySelector('#filter').textContent=filtered?'Показать все':'Только отмеченные'}document.querySelector('#filter').onclick=()=>{filtered=!filtered;filter()};document.querySelector('#reset').onclick=()=>{cards.forEach(c=>c.querySelector('input').checked=false);filtered=false;filter()};cards.forEach(c=>c.querySelector('input').onchange=filter)</script></html>'''
    if selection:
        page = page.replace('Новая компоновка пока не выбрана.', 'Выбран ' + selected_id + '. Эксперименты остановлены; концепт передаётся на интеграцию.')
        page = page.replace('<h2>' + selected_id + ' —', '<h2>ВЫБРАН · ' + selected_id + ' —')
        page = page.replace('data-id="' + selected_id + '"', 'data-id="' + selected_id + '" style="outline:3px solid #efc88c"')
    (ROUND / 'index.html').write_text(page, encoding='utf-8')
    md = '# BHP12 — двадцать вариантов крыльев, плавников и двигателей\n\n25 ноября 2026.\n\n> ' + USER + '\n\n'
    md += 'BHP12 понравился как основа корпуса; крылья не приняты. Это не окончательный выбор семейства. Пиранья трактуется как bh_fighter, несмотря на bw_fighter в сообщении; о трактовке сообщено пользователю. Младшая строка сохраняет BHP12 как ориентир, новые схемы относятся к Elite/Vheavy.\n\n'
    md += 'Галерея: [' + str(ROUND / 'index.html') + '](' + (ROUND / 'index.html').as_posix() + ').\n\n'
    md += '| ID | Направление | Компоновка |\n|---|---|---|\n'
    for v in pack['variants']:
        md += '| ' + v['id'] + ' | ' + v['title_ru'] + ' | ' + v['brief_ru'] + ' |\n'
    md += '\n20 отдельных исходных вызовов встроенного image_gen; локальные коррекции при наличии сохранены отдельно. Все входы, параметры, точные промпты, выходы и хеши сохранены. Это арты, не модели. Исходное остекление/рама обязательны независимо от неточностей арта. Зазоры складывания и baydoor предстоит проверять в 3D. Выбор новых крыльев пока не сделан.\n'
    if selection:
        md = md.replace('Выбор новых крыльев пока не сделан.', '**Выбран BHP13. Дальнейшие концептные эксперименты остановлены по запросу пользователя.**')
        md = md.replace('Это не окончательный выбор семейства.', 'Первоначально это был выбор только корпуса; теперь итоговым концептом семейства выбран BHP13.')
        md += '\nРешение пользователя: «' + selection['user_evidence'] + '».\n'
    (ROUND / 'README.md').write_text(md, encoding='utf-8')
    requirements = read(TOPIC / 'requirements.json')
    requirements.update(status='bhp12_body_basis_twenty_appendage_variants_for_review',
        basis_id='BHP12', selected_id=None, concept_ids=[v['id'] for v in pack['variants']],
        latest_user_request=USER, current_gallery=(ROUND / 'index.html').as_posix(),
        current_prompt_set=(ROUND / 'prompts.json').as_posix(),
        prior_round_status='BHP12 body liked; wings disliked and to be redesigned',
        preserve=['BHP12 central hull and proportions', 'native cockpit glass/frame', 'Piranha family anchor'],
        vary=['wings and their roots', 'dorsal/ventral fins', 'engine positions and local seats'])
    if selection:
        requirements.update(status='selected_for_integration_concept_experiments_stopped', selected_id=selected_id,
            latest_user_request=selection['user_evidence'], concept_experiments='stopped_by_user',
            current_handoff=selection['handoff'], current_selected_art=selection['art'],
            preserve=['BHP13 family design', 'BHP12-derived hull', 'native cockpit glass/frame',
                      'straight clipped wings and single dorsal fin', 'vertical heavy engine pair'])
        requirements.pop('vary', None)
    write(TOPIC / 'requirements.json', requirements)

    class GalleryCheck(HTMLParser):
        def __init__(self):
            super().__init__()
            self.cards = []
            self.images = 0

        def handle_starttag(self, tag, attributes):
            attrs = dict(attributes)
            if tag == 'article' and attrs.get('class') == 'card':
                self.cards.append(attrs['data-id'])
            if tag == 'img' and attrs.get('src'):
                self.images += 1
            for key in ('src', 'href'):
                if key not in attrs:
                    continue
                parsed = urlparse(attrs[key])
                assert parsed.scheme == 'file', attrs[key]
                target = Path(unquote(parsed.path).lstrip('/'))
                assert target.is_file(), target

    check = GalleryCheck()
    check.feed(page)
    assert check.cards == [v['id'] for v in pack['variants']]
    assert check.images == 21
    review = read(ROUND / 'visual_review.json')
    assert sorted(v['id'] for v in review['variants']) == check.cards
    write(ROUND / 'validation.json', dict(exact_requests=True, copy_hashes_match=True,
        unique_review_outputs=20, gallery_cards=20, valid_static_images=21,
        links_resolve=True, all_sheets_visually_reviewed=True, browser_ui_tested=False))
    print(json.dumps(dict(verified_outputs=len(outputs), review_sheets=20, gallery=(ROUND / 'index.html').as_posix())))


def select_bhp13():
    evidence = 'BHP13  нормальный, сохрани его как выбранный. а пока тесты этой модели прекращаем. будем интегрировать пока'
    v = next(v for v in read(ROUND / 'prompts.json')['variants'] if v['id'] == 'BHP13')
    art = Path(v['review_output'])
    assert sha(art) == v['generated_output_sha256']
    selection = dict(status='accepted_as_selected_concept', status_ru='ВЫБРАН; ЭКСПЕРИМЕНТЫ ОСТАНОВЛЕНЫ',
        selected_by='user', date='2026-11-25', concept_id='BHP13', title_ru=v['title_ru'],
        art=art.as_posix(), art_sha256=sha(art), handoff=(TOPIC / 'SELECTED_CONCEPT.md').as_posix(),
        user_evidence=evidence, latest_user_evidence=evidence,
        scope='Selected complete BH pirate fighter/elite/vheavy concept family BHP13, including its wings, fins and engine layout; BHP12 remains body lineage.',
        primary_model='bh_pirate_family', primary_row='all_three_rows', variant='pirate',
        model_status='selected_concept_for_integration_handoff; no new 3D model created in concept task',
        cockpit_policy='Preserve native BH glazing and frame; approximate generated windows are not approved replacement geometry.',
        mixing_policy='Use BHP13 as selected design, not unselected BHP14–BHP32 appendages.',
        prompt_file=(ROUND / 'prompts.json').as_posix(), actual_call=(ROUND / 'BHP13.json').as_posix(),
        persistent_prompt_recipe=(REPO / 'docs/ru/ship_design/prompt_archive/selected/bh_pirate_BHP13.json').as_posix(),
        concept_experiments='stopped_by_user', approved_for_future_modeling=True,
        implementation_started=False, installation_authorized=False)
    write(TOPIC / 'selection.json', selection)
    basis = read(TOPIC / 'design_basis.json')
    basis.update(status='historical_body_basis_of_selected_BHP13', current_selected_id='BHP13',
                 current_selection=(TOPIC / 'selection.json').as_posix(), concept_experiments='stopped_by_user')
    write(TOPIC / 'design_basis.json', basis)
    finish()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'finish', 'select_bhp13'])
    globals()[parser.parse_args().action]()
