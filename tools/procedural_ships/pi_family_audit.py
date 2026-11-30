"""Read-only PI family analysis and native reference renders. No concept generation."""
import argparse
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

import bh_family_audit as b

a = b.a
layout = b.layout
OUT = layout.TOPIC / 'pi_family'
ALIASES = [('fighter', 'co_fighter'), ('elite', 'co_elite'), ('vheavy_fighter', 'co_elite2'),
           ('references/titan_original', 'co_elite2_rust')]


def active_ships():
    active, sources = {}, []
    for _, values in a.source.sections(a.source.GAME / 'bin/freelancer.ini'):
        for relative in values.get('ships', []):
            path = a.source.DATA / relative
            sources.append(path)
            for kind, row in a.source.sections(path):
                if kind == 'ship':
                    active[row['nickname'][0].lower()] = dict(row, source_ini=path.as_posix())
    return active, sources


def survey():
    active, sources = active_ships()
    print('Free GiB:', round(shutil.disk_usage(layout.TOPIC).free / 2**30, 2))
    for nickname, row in active.items():
        if nickname.startswith(('pi_', 'co_')) and not any(s in nickname for s in ('_nmd', '_alt', '_pir', '_darcy')):
            print(json.dumps({k: row.get(k) for k in ('nickname', 'ids_name', 'da_archetype',
                'material_library', 'cockpit', 'bay_door_anim', 'ship_class')}, ensure_ascii=False))
    for key, alias in ALIASES:
        row = active[alias]
        spec = dict(model=row['da_archetype'][0].replace('\\', '/'),
                    materials=[p.replace('\\', '/') for p in row['material_library']])
        scene, mats, stats = a.source.load(spec)
        path = a.source.DATA / spec['model']
        _, nodes = a.source.mesh.read_tree(path.read_bytes())
        flat = {p.lower(): n.blob for p, n in a.source.mesh.walk(nodes)}
        constructs = a.full.constructs(flat)
        channels = a.full.channels(flat, constructs)
        print(json.dumps(dict(alias=alias, path=path.as_posix(), sha256=stats['sha256'],
            triangles=stats['triangles'], dimensions=stats['dimensions'], constructs=constructs,
            scripts=sorted({c['script'] for c in channels}),
            channels=[{k: c.get(k) for k in ('script','parent','child','first','last','duration','bound_joint','parent_mismatch')}
                      for c in channels if c['script'] in (a.SCRIPT, 'sc_launch extend', row['bay_door_anim'][0].lower())],
            materials=[dict(name=m['name'], texture=m['texture']) for mid,m in mats.items()
                       if mid in {g['material'] for g in scene}]), ensure_ascii=False))


def build():
    free = shutil.disk_usage(layout.TOPIC).free
    if free < 1024**3:
        raise OSError('Insufficient space for reference renders')
    active, ini_sources = active_ships()
    refs = OUT / 'references'
    refs.mkdir(parents=True, exist_ok=True)
    assets, records, loaded = {}, {}, {}

    def pin(path):
        path = Path(path).resolve()
        assets[path.as_posix()] = dict(path=path.as_posix(), sha256=a.sha(path))

    for path in [a.source.GAME/'bin/freelancer.ini'] + ini_sources + [
            Path(__file__).resolve().parents[2]/'src/freelancer/Client/wing_anim.h']:
        pin(path)
    for key, alias in ALIASES:
        folder = OUT/key
        folder.mkdir(parents=True, exist_ok=True)
        row = active[alias]
        spec = dict(model=row['da_archetype'][0].replace('\\', '/'),
                    materials=[p.replace('\\', '/') for p in row['material_library']])
        # The rust archetype's material library does not resolve the old CMP.
        # Compare original geometry with the current family's shared exterior MAT.
        override = key == 'references/titan_original'
        if override:
            spec['materials'] = [p.replace('\\', '/') for p in active['co_elite2']['material_library']]
        path = a.source.DATA/spec['model']
        for p in [path] + [a.source.DATA/p for p in spec['materials']] + [a.source.DATA/row['cockpit'][0]]:
            pin(p)
        if path.with_suffix('.sur').exists():
            pin(path.with_suffix('.sur'))
        scene, mats, stats = a.source.load(spec)
        scene = [dict(g, part=g['part'].lower()) for g in scene]
        _, nodes = a.source.mesh.read_tree(path.read_bytes())
        flat = {p.lower(): n.blob for p, n in a.source.mesh.walk(nodes)}
        constructs = a.full.constructs(flat)
        channels = a.full.channels(flat, constructs)
        names = {a.source.mesh.string(blob).lower(): a.source.mesh.string(
            flat[p.rsplit('/', 1)[0]+'/object name']).lower()
            for p, blob in flat.items() if '/cmpnd/' in p and p.endswith('/file name')}
        unmapped = sorted({g['part'] for g in scene}-set(names))
        assert all('nothing' in p or 'none' in p for p in unmapped), unmapped
        for p in unmapped:
            names[p] = 'root'
        record = dict(path=spec['model'], constructs=constructs, channels=channels)
        wing = [c for c in channels if c['script'] == a.SCRIPT]
        duration = max((c['duration'] for c in wing), default=0)
        times = np.linspace(0, duration, 5).tolist()
        poses = [a.motion.scene_at(record, scene, t, a.SCRIPT) for t in times] if wing else [scene]*5
        flight = poses[0]
        delta = None
        if wing:
            direct = a.source.load(spec, pose=(a.SCRIPT, 0))[0]
            delta = max(float(np.abs(g['corners']-h['corners']).max()) for g, h in zip(flight, direct))
            print(alias, 'independent pose delta', delta, flush=True)
            assert delta < 1e-4, (alias, delta)
        launch_channels = [c for c in channels if c['script'] == 'sc_launch extend']
        launch_delta = None
        if launch_channels:
            launch = a.motion.scene_at(record, scene, max(c['duration'] for c in launch_channels), 'sc_launch extend')
            launch_delta = max(float(np.abs(g['corners']-h['corners']).max()) for g, h in zip(flight, launch))
        center, radius = layout.frame(flight)

        def render(pose, cam, mode='texture', origin=center, extent=radius, size=440):
            return a.source.render(pose, mats, origin, extent, cam, size, mode)

        label = alias + (' / ORIGINAL CMP + CURRENT FAMILY MAT' if override else ' / CURRENT MOD / FLIGHT')
        for mode, filename in [('texture', 'native_flight.jpg'), ('clay', 'native_shape.jpg')]:
            layout.sheet(folder/filename, [[(name, render(flight, cam, mode))
                for cam, name in b.CAMS[i:i+2]] for i in (0, 2, 4)], 2, label,
                'Existing CMP / offline software render / no new design / not a game capture', size=440)
        glass = [g for g in flight if 'glass' in mats[g['material']]['name'].lower()]
        cc, cr = layout.frame(glass)
        layout.sheet(folder/'cockpit_reference.jpg', [[(name, render(flight, cam, origin=cc, extent=cr*1.6))
            for cam, name in b.CAMS[:1]+b.CAMS[2:3]+b.CAMS[4:5]]], 3, label+' / CABIN',
            'Camera crop of complete model; not a proposed cockpit extraction boundary.', size=440)
        if wing:
            mc, mr = layout.frame([g for p in poses for g in p])
            layout.sheet(folder/'native_wing_motion.jpg', [[(f'{name} / {times[i]:.2f}s',
                render(poses[i], cam, origin=mc, extent=mr)) for i, name in [(0,'FLIGHT'),(2,'MOVING'),(4,'STOWED')]]
                for cam in [(0,0,-1),(1,.5,-1.3)]], 3, label+' / WING SCRIPT',
                'Forward Sc_extend wing = stow. Exact key poses; existing hierarchy.', size=440)
            if launch_delta is not None and launch_delta > 1e-5:
                lc, lr = layout.frame(flight+launch)
                layout.sheet(folder/'launch_handoff.jpg', [[(name, render(p, cam, origin=lc, extent=lr))
                    for name, p in [('LAUNCH END', launch),('WING t=0 / FLIGHT',flight)]]
                    for cam in [(0,0,-1),(1,.6,-1.2)]], 2, label+' / EXISTING HANDOFF MISMATCH',
                    'Offline difference; do not reuse this mismatch in a new rig.', size=440)
        ds = row['bay_door_anim'][0].lower()
        doors = [c for c in channels if c['script'] == ds]
        dd = max(c['duration'] for c in doors)
        held = [dict(c, script=ds, times=[0,dd], values=[c['first'],c['first']]) for c in wing]
        dr = dict(record, channels=doors+held)
        dp = [a.motion.scene_at(dr, scene, t, ds) for t in (0, dd)]
        door_parts = {c['child'].lower() for c in doors}
        dc, rr = layout.frame([g for p in dp for g in p if names[g['part']] in door_parts])
        layout.sheet(folder/'native_baydoor_motion.jpg', [[(name, render(p, cam, origin=dc, extent=rr*1.7))
            for name, p in [('CLOSED',dp[0]),('OPEN',dp[1])]] for cam in [(1,-.8,-.5),(0,-1,.001)]], 2,
            label+' / BAYDOOR', 'Existing keys / wings held in flight / no collision proof', size=440)
        joints = {j['name'].lower(): j for j in constructs}
        limits = []
        for c in channels:
            j = joints.get(c['child'].lower())
            if j and j['kind'] in ('rev','pris'):
                lo, hi = j['limits']
                vals = np.asarray(c['values'])[:,0]
                if vals.min() < lo-1e-5 or vals.max() > hi+1e-5:
                    limits.append(dict(script=c['script'], child=c['child'], limits=[lo,hi],
                                       key_range=[float(vals.min()),float(vals.max())]))
        invalid = [c for c in channels if not c['native_size_valid'] or not c['bound_joint']
                   or not c['finite'] or not c['monotonic_times'] or c.get('parent_mismatch')]
        parts = []
        for name in sorted({g['part'] for g in scene}):
            states = [[g for g in p if g['part']==name] for p in poses]
            parts.append(dict(file=name, object=names[name], triangles=sum(len(g['corners']) for g in states[0]),
                              flight=layout.bounds(states[0]), stowed=layout.bounds(states[-1])))
        hp = [dict(part=p.split('/')[2], name=p.split('/')[-2], position=np.frombuffer(blob,'<f4').tolist())
              for p,blob in flat.items() if '/hardpoints/' in p and p.endswith('/position')]
        used = {g['material'] for g in scene}
        report = dict(alias=alias, source_model=path.as_posix(), source_sha256=stats['sha256'], archetype=row,
            render_spec=spec, comparison_material_override=override, source_stats=stats, constructs=constructs,
            channels=channels, invalid_channels=invalid, out_of_limit_keys=limits, hardpoints=hp, parts=parts,
            pose_times=times, phase_bounds=[layout.bounds(p) for p in poses],
            cockpit_glazing_triangles=sum(len(g['corners']) for g in glass), cockpit_glazing_bounds=layout.bounds(glass),
            independent_pose_loader_max_delta=delta, launch_to_flight_max_delta=launch_delta,
            materials=[dict(name=mats[mid]['name'], texture=mats[mid]['texture'], colour=mats[mid]['colour'].tolist(),
                triangles=sum(len(g['corners']) for g in scene if g['material']==mid),
                parts=sorted({names[g['part']] for g in scene if g['material']==mid})) for mid in sorted(used)],
            caveats=['Current mod, not authenticated retail.', 'Software shading, no envmap or native glass.',
                     'No gameplay, SUR, damage, sweep collision or new-design validation performed.',
                     'Glazing identity is not whole-cockpit identity.'])
        b.write(folder/'source_audit.json', report)
        records[key] = report
        loaded[key] = dict(scene=flight, mats=mats, center=center, radius=radius, glass=glass, cabin_center=cc, cabin_radius=cr)
        print(alias, 'flight/stow', [np.round(report['phase_bounds'][i]['dimensions'],3).tolist() for i in (0,-1)],
              'launch delta',launch_delta,'invalid',len(invalid),flush=True)
    family = ALIASES[:3]
    radius = max(loaded[k]['radius'] for k,_ in family)
    layout.sheet(refs/'family_comparison.jpg', [[(alias+' / '+name, a.source.render(loaded[k]['scene'],
        loaded[k]['mats'], loaded[k]['center'], radius, cam, 460, mode)) for k,alias in family]
        for cam,mode,name in [(b.CAMS[0][0],'texture','FRONT 3/4'),(b.CAMS[1][0],'texture','REAR 3/4'),
                             ((0,0,-1),'clay','FRONT'),((0,1,.000001),'clay','TOP')]], 3,
        'LEGIONNAIRE / CENTURION / TITAN / CURRENT MOD / SAME UNIT SCALE',
        'Existing flight poses / reference analysis only',size=460)
    radius = max(v['cabin_radius'] for v in loaded.values())*1.6
    layout.sheet(refs/'cockpit_comparison.jpg', [[(alias+' / '+name, a.source.render(loaded[k]['scene'],
        loaded[k]['mats'],loaded[k]['cabin_center'],radius,cam,400,'texture'))
        for cam,name in b.CAMS[:1]+b.CAMS[2:3]+b.CAMS[4:5]] for k,alias in ALIASES],3,
        'PI FAMILY / NATIVE CABINS / SAME UNIT SCALE','No geometry scaled or edited / camera crop only',size=400)
    comparisons = {}
    base = b.points(loaded['fighter']['glass'])
    for k,item in loaded.items():
        other = b.points(item['glass'])
        # Symmetric nearest-vertex distance also tolerates changed triangle ordering.
        dist = np.linalg.norm(base[:,None,:]-other[None,:,:],axis=2)
        comparisons[k] = dict(triangles=len(other)//3,
            symmetric_vertex_distance_vs_fighter=max(float(dist.min(0).max()),float(dist.min(1).max())),
            bounds=layout.bounds(item['glass']))
    b.write(refs/'cockpit_comparison.json',comparisons)
    b.texture_sheet(loaded['elite']['mats'],refs/'native_textures.jpg','PI FAMILY / CURRENT KU LIBRARY / USED EXTERIOR',
                    {g['material'] for g in loaded['elite']['scene']})
    art_files = [p for p in Path('D:/work/ART_SHIP').rglob('*') if p.suffix.lower() in ('.png','.jpg','.jpeg')]
    art_rows=[]
    for p in art_files:
        if p.parent.name=='CO':
            pin(p)
            art_rows.append(dict(path=p.as_posix(),sha256=a.sha(p),size=list(Image.open(p).size)))
    b.write(refs/'art_candidates.json',dict(root='D:/work/ART_SHIP',candidates=art_rows,
        note='Folder CO is not proof of PI-family provenance. bw_elite.png is already assigned to BW by user.'))
    verified = all(a.sha(Path(v['path']))==v['sha256'] for v in assets.values())
    assert verified
    b.write(OUT/'manifest.json',dict(date='2026-11-26',topic='pi_family',purpose='Analysis and planning only',
        sources=list(assets.values()),assets_unchanged=verified,disk_free_before=free,
        alias_mapping={k:v['alias'] for k,v in records.items()},
        family_freighter_aliases=[n for n in active if n.startswith('co_') and 'freight' in n],
        images=[dict(path=p.as_posix(),sha256=a.sha(p)) for p in sorted(OUT.rglob('*.jpg'))],
        concept_generation=False,model_authored=False,game_launched=False,installed=False))
    print('Saved', OUT, flush=True)


def details():
    """Readable cargo cutaways and compact diagnostics; only existing geometry."""
    summary = {}
    for key, alias in ALIASES:
        folder = OUT/key
        r = json.loads((folder/'source_audit.json').read_text(encoding='utf8'))
        scene,mats,_ = a.source.load(r['render_spec'])
        scene = [dict(g,part=g['part'].lower()) for g in scene]
        names = {p['file']:p['object'] for p in r['parts']}
        ds = r['archetype']['bay_door_anim'][0].lower()
        wing = [c for c in r['channels'] if c['script']==a.SCRIPT]
        doors = [c for c in r['channels'] if c['script']==ds]
        dd = max(c['duration'] for c in doors)
        held = [dict(c,script=ds,times=[0,dd],values=[c['first'],c['first']]) for c in wing]
        dr = dict(path=r['render_spec']['model'],constructs=r['constructs'],channels=doors+held)
        poses = [a.motion.scene_at(dr,scene,t,ds) for t in (0,dd)]
        dc,rr = layout.frame([g for p in poses for g in p if names[g['part']]=='baydoor_lod1'])
        rows = []
        for cam in [(1,-.8,.6),(0,-1,.001)]:
            rows.append([(name,a.source.render([g for g in p if names[g['part']]!='fin_bottom_lod1'],
                mats,dc,rr*1.55,cam,430,'texture')) for name,p in [('CLOSED / bottom fin hidden',poses[0]),('OPEN / bottom fin hidden',poses[1])]])
        layout.sheet(folder/'baydoor_cutaway.jpg',rows,2,alias+' / EXISTING CARGO DOOR / DIAGNOSTIC CUTAWAY',
            'Bottom fin hidden only for visibility; not a proposed model change.',size=430)
        summary[key] = dict(triangles=r['source_stats']['triangles'],
            flight_dimensions=r['phase_bounds'][0]['dimensions'],stowed_dimensions=r['phase_bounds'][-1]['dimensions'],
            root_dimensions=next(p['flight']['dimensions'] for p in r['parts'] if p['object']=='root'),
            engine_hardpoints=[p for p in r['hardpoints'] if re.fullmatch('hpengine[0-9]+',p['name'])],
            cockpit_hardpoints=[p for p in r['hardpoints'] if any(s in p['name'] for s in ('pilot','cockpit','mount'))],
            baydoor=[dict(child=c['child'],degrees=[float(c['first'][0]*180/np.pi),float(c['last'][0]*180/np.pi)],duration=c['duration']) for c in doors],
            wing_channels=[dict(child=c['child'],kind=c['construct_kind'] if 'construct_kind' in c else None,
                first=c['first'],last=c['last']) for c in wing],
            launch_to_flight_max_delta=r['launch_to_flight_max_delta'],out_of_limit_keys=r['out_of_limit_keys'])
    b.write(OUT/'references/summary.json',summary)
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    paths = [a.source.DATA/'cockpits/kusari/models/ku_fighter_cockpit.cmp',
             a.source.GAME/'Assets/Pythonlancer/world/ship_info_ru.py',
             a.source.GAME/'Assets/Pythonlancer/templates/hardcoded_inis/shiparch/playerships/co_elite2.ini',
             Path(__file__).resolve().parents[2]/'src/EngBase/EngBase.cpp',
             a.source.DATA/'ships/pirate/ku_fighter2.mat',
             Path('D:/work/ART_SHIP/KU/K_FIGHTER.JPG'),Path('D:/work/ART_SHIP/KU/K_ELITE_FIGHTER.JPG')]
    sources={v['path']:v for v in manifest['sources']}
    for p in paths:
        if p.exists():
            sources[p.as_posix()]=dict(path=p.as_posix(),sha256=a.sha(p))
    manifest['sources']=list(sources.values())
    manifest['assets_unchanged']=all(a.sha(Path(v['path']))==v['sha256'] for v in manifest['sources'])
    assert manifest['assets_unchanged']
    manifest['images']=[dict(path=p.as_posix(),sha256=a.sha(p)) for p in sorted(OUT.rglob('*.jpg'))]
    b.write(OUT/'manifest.json',manifest)
    print(json.dumps(summary,ensure_ascii=False))


def gallery():
    def link(path, label=None):
        path=Path(path).resolve()
        return f'<a href="{html.escape(path.as_uri())}">{html.escape(label or str(path))}</a>'

    def picture(path, alt):
        path=Path(path).resolve()
        return f'<a href="{path.as_uri()}"><img loading="lazy" src="{path.as_uri()}" alt="{html.escape(alt)}"></a><p class="path">{link(path)}</p>'

    cards=[]
    labels=['Легионер — низкий поперечный силуэт','Центурион — верхний и нижний кили',
            'Титан — тяжёлые плечи и составное складывание','Прежний Титан — сравнение формы']
    for (key,alias),label in zip(ALIASES,labels):
        folder=OUT/key
        r=json.loads((folder/'source_audit.json').read_text(encoding='utf8'))
        dims=' × '.join(f'{v:.3f}' for v in r['phase_bounds'][0]['dimensions'])
        sources=link(r['source_model'])
        controls=''.join(f'<p>{link(folder/name)}</p>' for name in ['native_shape.jpg','cockpit_reference.jpg',
            'native_wing_motion.jpg','native_baydoor_motion.jpg','baydoor_cutaway.jpg','launch_handoff.jpg','source_audit.json']
            if (folder/name).exists())
        warning='<p>Прежняя геометрия с текущей семейной MAT. У этой модели нет складывания крыльев; не аутентифицированный retail.</p>' if r['comparison_material_override'] else ''
        cards.append(f'<section><h2>{label}</h2><p>{alias} · полёт Ш × В × Д: {dims}</p><p class="path">{sources}</p>{warning}'
            +picture(folder/'native_flight.jpg',label)+f'<details><summary>Чистая форма, кабина, механика и данные</summary>{controls}</details></section>')
    page='''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PI family — анализ исходников</title><style>
body{background:#171d25;color:#e6ebef;max-width:1450px;margin:auto;padding:28px;font:17px/1.6 system-ui}a{color:#a4d8e4}h1{font-size:32px}h2{font-size:24px}p{max-width:1120px}section{background:#222c36;padding:22px;margin:22px 0;border-radius:8px}img{display:block;max-width:100%;height:auto}.cards{display:grid;grid-template-columns:1fr 1fr;gap:20px}.path{font:13px/1.5 monospace;overflow-wrap:anywhere}.note{color:#b3c1cb}summary{cursor:pointer}details p{font-size:13px;overflow-wrap:anywhere}@media(max-width:850px){.cards{grid-template-columns:1fr}body{padding:12px}}
</style></head><body><h1>Легионер · Центурион · Титан</h1>
<p><strong>Анализ существующих моделей, 26 ноября 2026. Новых концептов нет.</strong></p>
<p>Общая основа: небольшая вынесенная кабина, широкие бронированные плечи, ломаное крыло и два двигателя. Класс меняется толщиной боковых масс и вертикальным оперением. Грузовику понадобится реальный дополнительный объём трюма.</p>
<p>В моде это архетипы co_fighter / co_elite / co_elite2 с файлами семейства PI. Титан использует pir_elite.cmp. Другие активные pi_* из папки CORSAIR сюда не относятся.</p>
__LINKS__<section><h2>Семейство в одном масштабе</h2>__FAMILY__</section>
<div class="cards">__CARDS__</div>
<section><h2>Кабины</h2><p>Остекление совпадает в пределах численной погрешности. Для будущего дизайна сохраняется родная кабина; граница её переноса ещё не выделялась.</p>__CABINS__</section>
<section><h2>Материалы</h2><p>Фактически используемая ku_playerships.mat: тёплые корпусные поля, светлые диагональные панели и локальная тёмная механика.</p>__MATS__</section>
<p class="note">Программные виды действующих CMP, без игрового стекла и отражений. Игра не запускалась. Нижний киль скрыт только на диагностических видах трюма; полные сборки сохранены отдельно. Проверка новых механизмов и коллизий ещё не проводилась.</p></body></html>'''
    links=''.join('<p class="path">'+link(OUT/name)+'</p>' for name in ['README.md','manifest.json'])
    brief=OUT/'freighter/BRIEF.md'
    if brief.exists():
        links+='<section><h2>Грузовик «Титанов»: текстовая идея</h2><p>Главный источник — собственные раскрытые истребители. BW freighter задаёт грузовые пропорции; KU freighter изучается выборочно. Кокпит KU fighter, материалы KU capships. Объёмные сужающиеся элементы; веерные крылья исключены.</p><p class="path">'+link(brief)+'</p><p>Новых артов и моделей пока нет. Ниже показаны только существующие источники.</p>'+picture(OUT/'references/freighter/reference_roles.jpg','Приоритет и назначение источников грузовика')+'</section>'
    page=page.replace('__LINKS__',links)
    concepts=OUT/'freighter/concepts/round_01/index.html'
    if concepts.exists():
        page=page.replace('Анализ существующих моделей, 26 ноября 2026. Новых концептов нет.',
            'Исходные модели и первые два арта грузовика, 26 ноября 2026.')
        page=page.replace('Новых артов и моделей пока нет. Ниже показаны только существующие источники.',
            'Созданы TF01 / TF02; выбор пользователя пока не сделан. Модели нет. '+link(concepts)+
            '. Ниже показаны существующие источники.')
    latest=OUT/'freighter/concepts/round_02/index.html'
    if latest.exists():
        page=page.replace('Исходные модели и первые два арта грузовика, 26 ноября 2026.',
            'Исходные модели и пять новых бескрылых грузовиков TF03–TF07, 26 ноября 2026.')
        page=page.replace('Кокпит KU fighter, материалы KU capships. Объёмные сужающиеся элементы; веерные крылья исключены.',
            'Для новых грузовых проб пользователь разрешил кабины KU freighter / KU elite. Материалы KU capships. '
            'Все боковые крылья исключены; короткие вертикальные плавники необязательны.')
        page=page.replace('Созданы TF01 / TF02; выбор пользователя пока не сделан. Модели нет. '+link(concepts),
            'TF01 / TF02 не приняты целиком; от TF02 развиваются только плоский корпус и два двигателя. '
            'Текущая серия: '+link(latest)+'. Пять новых форм ожидают оценки. Модели нет. История: '+link(concepts))
    current=OUT/'freighter/concepts/round_03/index.html'
    if current.exists():
        page=page.replace('Исходные модели и пять новых бескрылых грузовиков TF03–TF07, 26 ноября 2026.',
            'Исходные модели и десять актуальных вариантов TF02: TF13–TF22, 26 ноября 2026.')
        page=page.replace('Для новых грузовых проб пользователь разрешил кабины KU freighter / KU elite. Материалы KU capships. Все боковые крылья исключены; короткие вертикальные плавники необязательны.',
            'Актуально: сохранять кокпит TF02 во всех вариантах. Развивать боковины, разные размеры и положения крыла, верхние и нижние плавники. Материалы KU capships.')
        page=page.replace('TF01 / TF02 не приняты целиком; от TF02 развиваются только плоский корпус и два двигателя. Текущая серия: '+link(latest)+'. Пять новых форм ожидают оценки. Модели нет. История: '+link(concepts),
            'TF02 возвращён как исходный дизайн. Текущая серия: '+link(current)+'. Десять листов с прежним кокпитом: пять исходных носов и пять новых носовых объёмов. Выбора и модели нет. Отклонённые TF03–TF07: '+link(latest)+'. Первые пробы: '+link(concepts))
    final_round=OUT/'freighter/concepts/round_05/index.html'
    if final_round.exists():
        page=page.replace('Исходные модели и десять актуальных вариантов TF02: TF13–TF22, 26 ноября 2026.',
            'Исходные модели и последние два уточнения TF27/TF28, 26 ноября 2026.')
        page=page.replace('Актуально: сохранять кокпит TF02 во всех вариантах. Развивать боковины, разные размеры и положения крыла, верхние и нижние плавники. Материалы KU capships.',
            'Актуально: фиксированные пропорции корпуса TF17, его исходный кокпит и четыре более широких складных крыла. Отдельных плавников нет. Материалы KU capships.')
        page=page.replace('TF02 возвращён как исходный дизайн. Текущая серия: '+link(current)+'. Десять листов с прежним кокпитом: пять исходных носов и пять новых носовых объёмов. Выбора и модели нет. Отклонённые TF03–TF07: '+link(latest)+'. Первые пробы: '+link(concepts),
            'TF15 отмечен как понравившийся предыдущий вариант. TF23 подтвердил схему четырёх крыльев, но его корпус признан растянутым. Последние два уточнения: '+link(final_round)+'. Генерация остановлена; окончательного выбора и модели нет. Предыдущий поиск: '+link(current)+'. Первые пробы: '+link(concepts))
    selected_card=OUT/'freighter/SELECTED_CONCEPT.md'
    if selected_card.exists():
        page=page.replace('Исходные модели и последние два уточнения TF27/TF28, 26 ноября 2026.',
            'Исходные модели и выбранный грузовик TF27, 26 ноября 2026.')
        page=page.replace('Генерация остановлена; окончательного выбора и модели нет.',
            'Пользователь выбрал TF27 для дальнейшей работы с улучшениями по ходу. '+link(selected_card)+'. Модель пока не создана.')
    blood_round=OUT/'freighter/concepts/round_06/index.html'
    if blood_round.exists():
        page=page.replace('</h1>','</h1><section><h2>Кровавый грузовик: TF29 / TF30</h2>'
            '<p>Два пробных развития TF27: четыре складных крыла, плоский профиль, '
            'разные плечи и боковые углубления. Два крыла гражданской версии пока '
            'предварительная идея. Нового выбора нет.</p><p>'+link(blood_round)+
            '</p><p>'+link(OUT/'freighter/BLOOD_BRIEF.md')+'</p></section>',1)
    blood_shape_round=OUT/'freighter/concepts/round_07/index.html'
    if blood_shape_round.exists():
        page=page.replace('</h1>','</h1><section><h2>Пять новых корпусов: TF31–TF35</h2>'
            '<p>Кровавый грузовик получает собственные крупные формы: передний клин, '
            'широкую корму, гранёный панцирь, бортовые гондолы или обратный скос бортов. '
            'Исходная кабина, плоский профиль, четыре крыла и два двигателя. Выбор ожидается.</p><p>'+
            link(blood_shape_round)+'</p></section>',1)
    clean_sheet_round=OUT/'freighter/concepts/round_08/index.html'
    if clean_sheet_round.exists():
        page=page.replace('</h1>','</h1><section><h2>Актуально: TF36–TF40, поиск с чистого листа</h2>'
            '<p>Четыре больших крыла больше не обязательны. Три бескрылые компоновки '
            'и две с короткой парой крыльев; для анимации предложены четыре малых '
            'выдвижных плавника. Сохраняются прежняя кабина и кровавый язык Титанов. '
            'Референс Elite задаёт идею цельного грузового объёма. Нового выбора нет. '
            'Ниже — история; её старые ограничения четырёх крыльев не действуют '
            'для новой кровавой ветки.</p><p>'+link(clean_sheet_round)+
            '</p><p>'+link(OUT/'freighter/BLOOD_BRIEF.md')+'</p></section>',1)
    selected_blood_card=OUT/'freighter/SELECTED_BLOOD_CONCEPT.md'
    if selected_blood_card.exists():
        page=page.replace('Актуально: TF36–TF40, поиск с чистого листа',
            'Предыдущий поиск TF36–TF40, до выбора TF38')
        page=page.replace('</h1>','</h1><section><h2>TF38 — предварительно выбранный кровавый грузовик</h2>'
            '<p>Одна короткая пара крыльев, четыре малых выдвижных плавника. '
            'Исторический TF27 сохранён отдельно.</p><p>'+link(selected_blood_card)+'</p></section>',1)
    blood_fighters=OUT/'blood/concepts/round_01/index.html'
    if blood_fighters.exists():
        page=page.replace('</h1>','</h1><section><h2>Кровавые истребители: BT03 / BT04</h2>'
            '<p>Два пробных направления всей линейки fighter / elite / elite2. '
            'Целые корабли в полёте: front/rear 3/4 и сверху. Свои кабины и '
            'родственные TF38 панели. BT01/BT02 сохранены как история исправления '
            'кабины и верхнего киля. Выбор линейки ещё не сделан.</p><p>'+link(blood_fighters)+
            '</p><p>'+link(OUT/'blood/README.md')+'</p></section>',1)
    lean_blood_fighters=OUT/'blood/concepts/round_02/index.html'
    if lean_blood_fighters.exists():
        page=page.replace('</h1>','</h1><section><h2>27 ноября: BT05 / BT06 — тоньше корпус, другой elite2</h2>'
            '<p>Две новые линейки fighter / elite / elite2. У BT05 тяжёлый корабль '
            'получил разнесённые кили и двигатели, у BT06 — два уровня крыла. '
            'BT03/BT04 признаны недостаточно выразительными; новые пробы ещё не выбраны. '
            'TF38 остаётся предварительным выбором грузовика.</p><p>'+link(lean_blood_fighters)+
            '</p><p>'+link(OUT/'blood/README.md')+'</p></section>',1)
    cross_blood_fighters=OUT/'blood/concepts/round_03/index.html'
    if cross_blood_fighters.exists():
        page=page.replace('</h1>','</h1><section><h2>27 ноября: BT07–BT26 — двадцать вариантов классического креста</h2>'
            '<p>Последнее направление: одна пара боковых крыльев и центральные верхний/нижний кили, '
            'умеренная толщина. На каждом листе fighter / elite / elite2 целиком спереди, сзади и сверху. '
            'Меняются контуры, корни крыльев, плечи и посадки двигателей. '
            'BT05/BT06 теперь исторические пробы. Нового выбора нет; TF38 остаётся '
            'предварительным выбором грузовика.</p><p>'+link(cross_blood_fighters)+
            '</p><p>'+link(OUT/'blood/README.md')+'</p></section>',1)
    titan_only=OUT/'blood/concepts/round_04/index.html'
    if titan_only.exists():
        page=page.replace('</h1>','</h1><section><h2>27 ноября: Титан ELITE2 — развитие BT01</h2>'
            '<p>Пользователь предпочёл BT01 и уточнил, что сейчас перерабатывается только elite2. '
            'Три текущие пробы BT30–BT32: ломаные плечи, разнесённая корма, широкие консоли. '
            'Предыдущие BT27–BT29 сохранены до исправления кабины. '
            'Fighter и elite не меняются; финального выбора нет.</p><p>'+link(titan_only)+
            '</p><p>'+link(OUT/'blood/current_direction.json')+'</p></section>',1)
    stronger_titan_wings=OUT/'blood/concepts/round_05/index.html'
    if stronger_titan_wings.exists():
        page=page.replace('</h1>','</h1><section><h2>27 ноября: Титан BT33–BT35 — мощные крылья и плавники</h2>'
            '<p>Развитие только ELITE2: крупные наплывы на внешних консолях, новые центральные '
            'и концевые плавники. BT33 — гребни, BT34 — диагональные переходы, '
            'BT35 — двухступенчатые объёмные консоли. Нового выбора нет.</p><p>'+
            link(stronger_titan_wings)+'</p></section>',1)
    page=page.replace('__FAMILY__',picture(OUT/'references/family_comparison.jpg','Семейство в одинаковом масштабе'))
    page=page.replace('__CABINS__',picture(OUT/'references/cockpit_comparison.jpg','Сравнение кабин'))
    page=page.replace('__MATS__',picture(OUT/'references/native_textures.jpg','Исходные внешние текстуры'))
    (OUT/'index.html').write_text(page.replace('__CARDS__',''.join(cards)),encoding='utf8')
    print('Saved',OUT/'index.html')


def verify():
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    changed=[v['path'] for v in manifest['sources'] if a.sha(Path(v['path']))!=v['sha256']]
    assert not changed, changed
    for entry in manifest['images']:
        path=Path(entry['path'])
        assert a.sha(path)==entry['sha256'], path
        with Image.open(path) as im:
            im.verify()
    for key,alias in ALIASES:
        r=json.loads((OUT/key/'source_audit.json').read_text(encoding='utf8'))
        assert r['alias']==alias and not r['invalid_channels']
        assert r['cockpit_glazing_triangles']==19
        if r['independent_pose_loader_max_delta'] is not None:
            assert r['independent_pose_loader_max_delta']<1e-6
    readme=(OUT/'README.md').read_text(encoding='utf8')
    links=re.findall(r'\]\((D:/[^)]+)\)',readme)
    assert links and all(Path(p).exists() for p in links)
    from urllib.parse import unquote, urlparse
    page=(OUT/'index.html').read_text(encoding='utf8')
    html_links=re.findall(r'(?:src|href)="(file:[^"]+)"',page)
    assert html_links and all(Path(unquote(urlparse(p).path).lstrip('/')).exists() for p in html_links)
    report=dict(source_hashes_checked=len(manifest['sources']),source_assets_unchanged=True,
                images_opened_and_hash_checked=len(manifest['images']),
                markdown_absolute_links_checked=len(links),html_absolute_links_checked=len(html_links),
                ships_checked=len(ALIASES),scope='native source audit',native_audit_concepts_generated=0,
                concept_images_present=len(list((OUT/'freighter/concepts').glob('round_*/*.png'))),
                models_authored=0,installed=False)
    b.write(OUT/'validation.json',report)
    print(json.dumps(report,ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['survey', 'build', 'details', 'gallery', 'verify'])
    globals()[parser.parse_args().action]()
