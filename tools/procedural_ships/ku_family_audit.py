"""Read-only Kusari blood-palette and native ship study. Writes only offline reports.

Usage: python tools/procedural_ships/ku_family_audit.py textures|models|details|gallery|verify
The unused ku_blood_dragon library is intentionally excluded by user instruction.
"""
import argparse
from collections import Counter
import hashlib
import html
import io
import json
from pathlib import Path
import re
import shutil
from urllib.parse import unquote, urlparse

import numpy as np
from PIL import Image, ImageDraw

import pi_family_audit as p

a, b, layout = p.a, p.b, p.layout
OUT = layout.TOPIC / 'ku_family'
REFS = OUT / 'references'
LIBRARIES = ['ku_playerships', 'ku_pir_playerships', 'ku_capships', 'ku_pir_capships']
PAIRS = [('ku_fighter', 'ku_fighter_pir'), ('ku_elite', 'ku_elite_pir'),
         ('ku_freighter', 'ku_freighter_pir'), ('co_fighter', 'co_fighter_pir'),
         ('co_elite', 'co_elite_pir'), ('co_elite2', 'co_elite2_pir')]
ARTS = [Path('D:/work/ART_SHIP/KU') / n for n in
        ['K_FIGHTER.JPG', 'K_ELITE_FIGHTER.JPG', 'K_FREIGHTER.JPG']]


def ready():
    free = shutil.disk_usage(layout.TOPIC).free
    if free < 1024**3:
        raise OSError('Insufficient space for reference sheets')
    REFS.mkdir(parents=True, exist_ok=True)
    return free


def pin(path):
    path = Path(path).resolve()
    return dict(path=path.as_posix(), sha256=a.sha(path))


def save_manifest(stage, sources, images, extra):
    paths = sorted({Path(x).resolve() for x in sources})
    report = dict(date='2026-11-26', stage=stage,
                  purpose='Current mod asset analysis; blood palette, not scrap-pirate identity',
                  sources=[pin(x) for x in paths], images=[pin(x) for x in images],
                  ku_blood_dragon_excluded=True, game_launched=False,
                  game_data_written=False, concepts_generated=0, models_authored=0, **extra)
    b.write(OUT / (stage + '_manifest.json'), report)


def plain(name):
    return name.lower().removeprefix('pir_')


def raw_library(path):
    _, nodes = a.source.mesh.read_tree(path.read_bytes())
    materials, textures = {}, {}
    for nodepath, node in a.source.mesh.walk(nodes):
        bits = nodepath.split('/')
        if '/material library/' in nodepath.lower():
            materials.setdefault(bits[-2], {})[bits[-1].lower()] = node.blob.hex()
        if '/texture library/' in nodepath.lower() and bits[-1].lower() in ('mips', 'mip0'):
            texname = bits[-2].lower()
            with Image.open(io.BytesIO(node.blob)) as image:
                rgba = image.convert('RGBA')
            textures[texname] = dict(image=rgba, blob_sha256=hashlib.sha256(node.blob).hexdigest(),
                                    pixels_sha256=hashlib.sha256(rgba.tobytes()).hexdigest(),
                                    size=list(rgba.size))
    return materials, textures


def texture_comparison_sheet(path, normal, blood, names, title):
    cell_w, cell_h = 350, 340
    sheet = Image.new('RGB', (4*cell_w, ((len(names)+1)//2)*cell_h+70), a.BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((14, 10), title, font=a.FONT, fill='white')
    for i, base in enumerate(names):
        for side, table in enumerate([normal, blood]):
            name = next((n for n in table if plain(n) == base), None)
            if name is None:
                continue
            x, y = (i%2*2+side)*cell_w, (i//2)*cell_h+55
            draw.text((x+12, y), name, font=a.SMALL, fill='white')
            image = table[name]['image'].convert('RGB')
            image.thumbnail((cell_w-24, cell_h-50))
            sheet.paste(image, (x+(cell_w-image.width)//2, y+30))
    sheet.save(path, quality=96)


def textures():
    free = ready()
    libraries, records, images, sources = {}, {}, [], []
    for name in LIBRARIES:
        path = a.source.DATA / ('ships/kusari/' + name + '.mat')
        sources.append(path)
        raw, textures = raw_library(path)
        mats = a.source.material_table([path])
        folder = REFS / 'textures' / name
        folder.mkdir(parents=True, exist_ok=True)
        for texname, data in textures.items():
            target = folder / (Path(texname).stem + '.png')
            data['image'].save(target)
            images.append(target)
            data['decoded_png'] = target.as_posix()
        records[name] = dict(path=path.as_posix(), sha256=a.sha(path),
            materials=[dict(name=m['name'], texture=m['texture'], colour=m['colour'].tolist(),
                            kind=m['kind'], raw_properties=raw[m['name']]) for m in mats.values()],
            textures={k:{f:v for f,v in data.items() if f!='image'} for k,data in textures.items()})
        libraries[name] = textures
    comparisons = {}
    for n, blood in [('ku_playerships', 'ku_pir_playerships'), ('ku_capships', 'ku_pir_capships')]:
        rows = []
        for base, item in libraries[n].items():
            match = next((x for x in libraries[blood] if plain(x)==base), None)
            if match is None:
                rows.append(dict(normal=base, blood=None))
                continue
            other = libraries[blood][match]
            x, y = np.asarray(item['image']), np.asarray(other['image'])
            rows.append(dict(normal=base, blood=match, normal_size=item['size'], blood_size=other['size'],
                same_decoded_pixels=item['size']==other['size'] and item['pixels_sha256']==other['pixels_sha256'],
                mean_rgb_normal=x[:,:,:3].mean(axis=(0,1)).round(2).tolist(),
                mean_rgb_blood=y[:,:,:3].mean(axis=(0,1)).round(2).tolist(),
                same_alpha=bool(np.array_equal(x[:,:,3],y[:,:,3])) if x.shape==y.shape else None))
        mn = {plain(m['name']):m for m in records[n]['materials']}
        mb = {plain(m['name']):m for m in records[blood]['materials']}
        material_pairs = []
        for name, m in mn.items():
            other = mb.get(name)
            if other is not None:
                attrs = sorted(k for k in set(m['raw_properties'])|set(other['raw_properties'])
                               if m['raw_properties'].get(k)!=other['raw_properties'].get(k))
                material_pairs.append(dict(normal=m['name'],blood=other['name'],changed_fields=attrs,
                                           normal_colour=m['colour'],blood_colour=other['colour']))
        comparisons[n] = dict(textures=rows,materials=material_pairs)
    shared = {}
    for player, capital in [('ku_playerships','ku_capships'),('ku_pir_playerships','ku_pir_capships')]:
        shared[player] = [dict(texture=name,same_decoded_pixels=data['size']==libraries[capital][name]['size'] and
                              data['pixels_sha256']==libraries[capital][name]['pixels_sha256'])
                         for name,data in libraries[player].items() if name in libraries[capital]]
    names = ['k_fighter01.tga','k_elite_256.tga','k_wings.tga','k_panel_trim.tga',
             'k_panel01_256.tga','k_panel02.tga','k_panel03.tga','k_panel_window02.tga']
    target = REFS / 'normal_vs_blood_textures.jpg'
    texture_comparison_sheet(target,libraries['ku_playerships'],libraries['ku_pir_playerships'],names,
                             'KUSARI / NORMAL + BLOOD / UNMODIFIED SOURCE TEXTURES')
    images.append(target)
    target = REFS / 'capship_material_source.jpg'
    texture_comparison_sheet(target,libraries['ku_capships'],libraries['ku_pir_capships'],
        ['k_panel01_256.tga','k_panel02.tga','k_panel03.tga','k_panel_trim.tga',
         'k_panel_window02.tga','k_wings.tga','equip_gen.tga','equip_mstr.tga'],
        'KU_CAPSHIPS / MATERIAL SOURCE ONLY / NORMAL + BLOOD')
    images.append(target)
    b.write(OUT/'texture_audit.json',dict(libraries=records,normal_vs_blood=comparisons,
                                        player_vs_capship=shared))
    save_manifest('textures',sources,images,dict(free_bytes_before=free))
    for lib,data in comparisons.items():
        changed = [r['normal'] for r in data['textures'] if not r.get('same_decoded_pixels')]
        print(lib,'textures',len(data['textures']),'changed',changed,flush=True)


def mesh_hash(scene, fields=slice(None)):
    """Triangle-multiset identity, tolerating ordering and cyclic vertex start; 1e-5 precision."""
    triangles = []
    for group in scene:
        for tri in group['corners'][:,:,fields]:
            fixed = np.rint(tri*1e5).astype('<i8')
            triangles.append(min(np.roll(fixed,k,axis=0).tobytes() for k in range(3)))
    return hashlib.sha256(b''.join(sorted(triangles))).hexdigest()


def load_ship(alias, active):
    row = active[alias]
    spec = dict(model=row['da_archetype'][0].replace('\\','/'),
                materials=[x.replace('\\','/') for x in row['material_library']])
    path = a.source.DATA/spec['model']
    scene,mats,stats = a.source.load(spec)
    scene = [dict(g,part=g['part'].lower()) for g in scene]
    _,nodes = a.source.mesh.read_tree(path.read_bytes())
    flat = {s.lower():n.blob for s,n in a.source.mesh.walk(nodes)}
    joints = a.full.constructs(flat)
    channels = a.full.channels(flat,joints)
    names = {a.source.mesh.string(blob).lower():a.source.mesh.string(flat[s.rsplit('/',1)[0]+'/object name']).lower()
             for s,blob in flat.items() if '/cmpnd/' in s and s.endswith('/file name')}
    record = dict(path=spec['model'],constructs=joints,channels=channels)
    wing = [c for c in channels if c['script']==a.SCRIPT]
    duration = max((c['duration'] for c in wing),default=0)
    poses = [a.motion.scene_at(record,scene,t,a.SCRIPT) for t in [0,duration/2,duration]] if wing else [scene]*3
    flight = poses[0]
    direct = a.source.load(spec,pose=(a.SCRIPT,0))[0] if wing else scene
    delta = max(float(np.max(np.abs(g['corners']-h['corners']))) for g,h in zip(flight,direct))
    assert delta<1e-4,(alias,delta)
    bad = [c for c in channels if not c['native_size_valid'] or not c['bound_joint']
           or not c['finite'] or not c['monotonic_times'] or c.get('parent_mismatch')]
    assert not [c for c in bad if c['script']==a.SCRIPT], alias
    launch = [c for c in channels if c['script']=='sc_launch extend']
    launch_delta = None
    if launch:
        end = a.motion.scene_at(record,scene,max(c['duration'] for c in launch),'sc_launch extend')
        launch_delta = max(float(np.max(np.abs(g['corners']-h['corners']))) for g,h in zip(flight,end))
    glass = [g for g in flight if 'glass' in mats[g['material']]['name'].lower()]
    used = {g['material'] for g in flight}
    materials = []
    for mid in used:
        groups = [g for g in flight if g['material']==mid]
        triangles = np.concatenate([g['corners'][:,:,:3] for g in groups])
        area = float(np.linalg.norm(np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]),axis=1).sum()/2)
        materials.append(dict(name=mats[mid]['name'],texture=mats[mid]['texture'],kind=mats[mid]['kind'],
            colour=mats[mid]['colour'].tolist(),triangles=len(triangles),area=area,
            parts=sorted({names.get(g['part'],g['part']) for g in groups})))
    report = dict(alias=alias,archetype=row,render_spec=spec,source_sha256=stats['sha256'],source_stats=stats,
        constructs=joints,channels=channels,invalid_channel_counts=dict(Counter(c['script'] for c in bad)),
        phase_bounds=[layout.bounds(x) for x in poses],wing_duration=duration,
        independent_pose_loader_max_delta=delta,launch_to_flight_max_delta=launch_delta,
        flight_geometry_hash=mesh_hash(flight,slice(0,3)),flight_geometry_uv_normals_hash=mesh_hash(flight),
        glazing_hash=mesh_hash(glass),glazing_triangles=sum(len(g['corners']) for g in glass),
        glazing_bounds=layout.bounds(glass),materials=materials,
        part_names=names,missing_material_triangles=sum(m['triangles'] for m in materials if m['kind']=='MISSING'),
        caveats=['Current mod, not authenticated retail.','Software preview: no native glass/envmap/alpha shading.',
                 'Native unresolved material proxies retained; not redesigned.',
                 'Glazing equality alone is not proof of whole cockpit-shell equality.'])
    sources = [path]+[a.source.DATA/x for x in spec['materials']]
    if row.get('cockpit'):
        cockpit = a.source.DATA/row['cockpit'][0]
        sources.append(cockpit)
        for _,values in a.source.sections(cockpit):
            for s in values.get('mesh',[]):
                if (a.source.DATA/s).exists(): sources.append(a.source.DATA/s)
    return dict(scene=scene,flight=flight,poses=poses,mats=mats,glass=glass,record=record,report=report),sources


def models():
    free = ready()
    active,inis = p.active_ships()
    loaded, reports, sources = {}, {}, [a.source.GAME/'bin/freelancer.ini']+inis+ARTS+[
        Path(__file__).resolve().parents[2]/'src/freelancer/Client/wing_anim.h',
        Path(__file__).resolve().parents[2]/'src/freelancer/Client/wing_anim.cpp']
    for alias in [x for pair in PAIRS for x in pair]:
        item,src = load_ship(alias,active)
        loaded[alias] = item
        reports[alias] = item['report']
        sources.extend(src)
        folder = OUT/'ships'/alias
        folder.mkdir(parents=True,exist_ok=True)
        b.write(folder/'source_audit.json',item['report'])
        print(alias,'triangles',item['report']['source_stats']['triangles'],
              'launch_delta',item['report']['launch_to_flight_max_delta'],flush=True)
    comparisons = []
    for normal,blood in PAIRS:
        n,d = loaded[normal],loaded[blood]
        origin,radius = layout.frame(n['flight']+d['flight'])
        rows = [[(alias+' / '+view,a.source.render(item['flight'],item['mats'],origin,radius,cam,470,'texture'))
                 for alias,item in [(normal,n),(blood,d)]] for cam,view in b.CAMS[:4]]
        layout.sheet(REFS/(normal+'_normal_vs_blood.jpg'),rows,2,normal.upper()+' / NATIVE NORMAL + BLOOD',
            'Existing CMPs + their own MAT / flight pose / identical camera and scale / software shading',size=470)
        comparisons.append(dict(normal=normal,blood=blood,
            same_geometry_rounded_1e5=n['report']['flight_geometry_hash']==d['report']['flight_geometry_hash'],
            same_geometry_uv_normals_rounded_1e5=n['report']['flight_geometry_uv_normals_hash']==d['report']['flight_geometry_uv_normals_hash'],
            same_glazing_geometry_uv_normals_rounded_1e5=n['report']['glazing_hash']==d['report']['glazing_hash'],
            same_cockpit_ini=n['report']['archetype'].get('cockpit')==d['report']['archetype'].get('cockpit')))
        if normal.startswith('ku_'):
            for alias,item in [(normal,n),(blood,d)]:
                center,extent=layout.frame(item['flight'])
                folder=OUT/'ships'/alias
                layout.sheet(folder/'native_flight.jpg',[
                    [(view,a.source.render(item['flight'],item['mats'],center,extent,cam,450,'texture'))
                     for cam,view in b.CAMS[i:i+2]] for i in (0,2,4)],2,alias.upper()+' / EXTENDED FLIGHT',
                    'Complete existing ship / six views / not concept art / software shading',size=450)
            item=d
            center,extent=layout.frame([g for pose in item['poses'] for g in pose])
            layout.sheet(OUT/'ships'/blood/'native_wing_motion.jpg',[
                [(label,a.source.render(pose,item['mats'],center,extent,cam,420,'texture'))
                 for label,pose in zip(['FLIGHT t=0','MIDPOINT','STOWED t=end'],item['poses'])]
                for cam in [b.CAMS[0][0],b.CAMS[1][0]]],3,blood.upper()+' / EXISTING WING MECHANISM',
                'Native keys + parent hierarchy / forward folds / no collision validation',size=420)
            glass_center,glass_radius=layout.frame(item['glass'])
            layout.sheet(OUT/'ships'/blood/'cockpit_reference.jpg',[
                [(view,a.source.render(item['flight'],item['mats'],glass_center,glass_radius*1.7,cam,430,'texture'))
                 for cam,view in [b.CAMS[0],b.CAMS[2],b.CAMS[4]]]],3,blood.upper()+' / PRESERVE NATIVE CABIN',
                'Whole model camera crop / not an extracted cockpit boundary',size=430)
            door_script=item['report']['archetype'].get('bay_door_anim',[None])[0]
            # Fighter contains an unconfigured native cargo script; distinguish it from active INI use.
            if door_script is None and blood=='ku_fighter_pir': door_script='sc_ku_fighter'
            doors=[c for c in item['record']['channels'] if c['script']==str(door_script).lower()]
            if doors:
                duration=max(c['duration'] for c in doors)
                wing=[dict(c,script=str(door_script).lower(),times=[0,duration],values=[c['first'],c['first']])
                      for c in item['record']['channels'] if c['script']==a.SCRIPT]
                dr=dict(item['record'],channels=doors+wing)
                poses=[a.motion.scene_at(dr,item['scene'],t,str(door_script).lower()) for t in [0,duration]]
                center,extent=layout.frame(item['flight'])
                layout.sheet(OUT/'ships'/blood/'native_baydoor_motion.jpg',[
                    [(label,a.source.render(pose,item['mats'],center,extent,cam,430,'texture'))
                     for label,pose in zip(['SCRIPT START','SCRIPT END'],poses)]
                    for cam in [(1,-.8,-1),(0,-1,.00001)]],2,blood.upper()+' / CARGO SCRIPT',
                    'Fighter script is present but not assigned in active ship INI' if blood=='ku_fighter_pir'
                    else 'Assigned cargo script / wings held in flight / no collision validation',size=430)
    for group,aliases in [('kusari',['ku_fighter_pir','ku_elite_pir','ku_freighter_pir']),
                          ('titans',['co_fighter_pir','co_elite_pir','co_elite2_pir'])]:
        extent=max(layout.frame(loaded[x]['flight'])[1] for x in aliases)
        layout.sheet(REFS/(group+'_blood_family.jpg'),[
            [(alias+' / '+view,a.source.render(loaded[alias]['flight'],loaded[alias]['mats'],
                layout.frame(loaded[alias]['flight'])[0],extent,cam,470,mode)) for alias in aliases]
            for cam,view,mode in [(b.CAMS[0][0],'FRONT 3/4','texture'),(b.CAMS[1][0],'REAR 3/4','texture'),
                                   (b.CAMS[3][0],'TOP / SHAPE','clay')]],3,group.upper()+' / CURRENT BLOOD FAMILY / SAME SCALE',
            'No geometry or texture edits / source reference only',size=470)
    b.write(OUT/'model_comparison.json',comparisons)
    b.write(OUT/'model_summary.json',{k:dict(triangles=r['source_stats']['triangles'],
        phase_bounds=r['phase_bounds'],wing_duration=r['wing_duration'],
        constructs=dict(Counter(j['kind'] for j in r['constructs'])),
        scripts=dict(Counter(c['script'] for c in r['channels'])),invalid_channel_counts=r['invalid_channel_counts'],
        launch_to_flight_max_delta=r['launch_to_flight_max_delta'],materials=r['materials']) for k,r in reports.items()})
    save_manifest('models',sources,list(REFS.glob('*_blood*.jpg'))+list((OUT/'ships').rglob('*.jpg')),
                  dict(free_bytes_before=free,pose_direction='wing t=0 flight; t=end stowed'))
    print(json.dumps(comparisons),flush=True)


def details():
    """Resolve harmless exporter float drift and show native material colour multipliers."""
    ready()
    pairs, sources = [], []
    for normal,blood in PAIRS:
        entries = []
        for alias in [normal,blood]:
            report=json.loads((OUT/'ships'/alias/'source_audit.json').read_text(encoding='utf8'))
            spec=report['render_spec']
            scene,mats,_=a.source.load(spec,pose=(a.SCRIPT,0))
            entries.append((scene,mats,report))
            sources.append(a.source.DATA/spec['model'])
        n,d=entries
        x=np.concatenate([g['corners'].reshape(-1,8) for g in n[0]])
        y=np.concatenate([g['corners'].reshape(-1,8) for g in d[0]])
        same_order=len(n[0])==len(d[0]) and all(
            g['corners'].shape==h['corners'].shape and plain(n[1][g['material']]['name'])==plain(d[1][h['material']]['name'])
            for g,h in zip(n[0],d[0]))
        delta=np.abs(x-y).max(axis=0).tolist() if same_order and x.shape==y.shape else None
        pairs.append(dict(normal=normal,blood=blood,same_normalized_material_and_triangle_order=same_order,
            maximum_ordered_corner_delta_xyz_normal_uv=delta,
            same_shape_uv_normals_within_1e4=bool(delta is not None and max(delta)<1e-4),
            note='Tolerance comparison includes all triangle corners, not just matching counts or bounds.'))
    b.write(OUT/'comparison_details.json',pairs)
    libraries={name:a.source.material_table([a.source.DATA/('ships/kusari/'+name+'.mat')]) for name in LIBRARIES}
    groups=[('ku_playerships','K_panel01_256'),('ku_pir_playerships','pir_K_panel01_256'),
            ('ku_capships','K_panel01_256'),('ku_pir_capships','pir_K_panel01_256'),
            ('ku_playerships','k_wings2side'),('ku_pir_playerships','pir_k_wings2side'),
            ('ku_capships','K_panel03_256'),('ku_pir_capships','pir_K_panel03_256')]
    sheet=Image.new('RGB',(4*340,2*380+60),a.BG)
    draw=ImageDraw.Draw(sheet)
    draw.text((12,10),'ACTUAL MATERIALS / DIFFUSE TEXTURE x Dc / NO LIGHTING',font=a.FONT,fill='white')
    for i,(lib,name) in enumerate(groups):
        mat=next(m for m in libraries[lib].values() if m['name']==name)
        image=Image.fromarray(np.clip(np.asarray(mat['image'],float)*mat['colour'],0,255).astype('uint8'))
        image.thumbnail((316,300))
        x,y=i%4*340,50+i//4*380
        draw.text((x+12,y),lib,font=a.SMALL,fill='white')
        draw.text((x+12,y+23),name,font=a.SMALL,fill='white')
        sheet.paste(image,(x+(340-image.width)//2,y+55))
    target=REFS/'material_diffuse_comparison.jpg'
    sheet.save(target,quality=96)
    sources.extend(a.source.DATA/('ships/kusari/'+name+'.mat') for name in LIBRARIES)
    save_manifest('details',sources,[target],dict(comparison_tolerance=1e-4))
    print(json.dumps(pairs))


def gallery():
    def link(path, label=None):
        path=Path(path).resolve()
        visible=html.escape(str(path))
        return '<a href="'+html.escape(path.as_uri())+'">'+(html.escape(label)+'<br>' if label else '')+visible+'</a>'

    def picture(path, label):
        path=Path(path).resolve()
        return '<figure><a href="'+path.as_uri()+'"><img loading="lazy" src="'+path.as_uri()+'" alt="'+html.escape(label)+'"></a><figcaption>'+link(path,label)+'</figcaption></figure>'

    parts=['''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kusari и Титаны — кровавая гамма</title><style>
body{margin:0;background:#171a20;color:#e8e3dc;font:17px/1.6 system-ui}main{max-width:1420px;margin:auto;padding:32px}
h1{font-size:36px;line-height:1.2}h2{font-size:25px}a{color:#f1bdb5;overflow-wrap:anywhere}
section,article{padding:24px;background:#22262d;border:1px solid #383b42;margin:24px 0;border-radius:8px}
p{max-width:1100px}.lead{font-size:21px}.muted{color:#b7b1aa}figure{margin:18px 0}img{max-width:100%;height:auto;display:block}
figcaption{font-size:13px;margin-top:8px}.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px}
.cards article{margin:0;padding:16px}.links{display:grid;gap:12px;font-size:14px}summary{cursor:pointer}
@media(max-width:850px){.cards{grid-template-columns:1fr}main{padding:16px}h1{font-size:28px}}</style><main>
<p class="muted">26 ноября 2026 · исследование текущих исходников · без новых концептов</p>
<h1>Kusari и Титаны: кровавые версии</h1>
<p class="lead">Узнаваемая конструкция своего семейства, красно-чёрная поверхность и сохранённые швы, орнаменты и кокпит.</p>
<p>По уточнению пользователя, <code>pir</code> здесь означает «кровавость». Мусорщицкая конструкция не является основой этого направления.
<code>ku_blood_dragon</code> не используется и исключён из референсов.</p>''',
        '<p>'+link(OUT/'README.md','Полный разбор и выводы')+'</p>',
        '''<section><h2>Что меняется в материале</h2><p>Бежевая и охристая основа переходит в красно-коричневые поля, тёмные пятна и светлые края.
Исходные рисунки панелей и узоры сохраняются. У капшипов дополнительно меняется цветовой множитель материала.</p>''',
        picture(REFS/'normal_vs_blood_textures.jpg','Обычные и кровавые текстуры'),
        picture(REFS/'material_diffuse_comparison.jpg','Текстура с фактическим цветом материала'),
        '<details><summary>Дополнительные материалы из библиотек капшипов</summary>',
        picture(REFS/'capship_material_source.jpg','Материалы капшипов: источник поверхностей, без редизайна кораблей'),
        '''</details></section><section><h2>Семейство Kusari в полёте</h2>
<p>Истребители строятся вокруг вытянутого носа, круглого кормового механизма и складных веерных плоскостей.
Грузовик развивает объёмный сегментированный корпус с парой верхних парусов.</p>''',
        picture(REFS/'kusari_blood_family.jpg','Три действующие кровавые модели Kusari, один масштаб'),'</section><div class="cards">']
    descriptions={
        'ku_fighter':'Длинный низкий нос и компактная корма; нижние веера подчёркивают лёгкость.',
        'ku_elite':'Круглые боковые узлы, парные верхние пластины и широкие раскрытые веера.',
        'ku_freighter':'Высокие борта, ступенчатая корма, короткая встроенная кабина и два верхних паруса.'}
    for alias in ['ku_fighter','ku_elite','ku_freighter']:
        blood=alias+'_pir'
        folder=OUT/'ships'/blood
        parts+=['<article><h2>'+alias+'</h2><p>'+descriptions[alias]+'</p>',
                picture(REFS/(alias+'_normal_vs_blood.jpg'),'Обычная и кровавая версии, четыре ракурса'),'<div class="links">']
        for name,title in [('native_flight.jpg','Полные шесть видов'),('native_wing_motion.jpg','Складывание'),
                           ('native_baydoor_motion.jpg','Грузовые створки'),('cockpit_reference.jpg','Исходный кокпит'),
                           ('source_audit.json','Модель, материалы и ключи анимации')]:
            parts.append(link(folder/name,title))
        parts.append('</div></article>')
    parts+=['''</div><section><h2>Титаны: общая гамма, собственная форма</h2>
<p>Те же панели уже используются на Легионере, Центурионе и Титане. Их характер задают широкие гранёные блоки,
жёсткие обелископодобные кили и утопленные механические поля. Крылья Kusari переносить сюда не требуется.</p>''',
        picture(REFS/'titans_blood_family.jpg','Текущие кровавые Титаны в раскрытом виде'),
        '<p>'+link(layout.TOPIC/'pi_family/freighter/SELECTED_CONCEPT.md','Грузовик TF27 остаётся выбранной основой')+'</p>',
        '<details><summary>Сравнения каждого Титана с обычной версией</summary>']
    for alias in ['co_fighter','co_elite','co_elite2']:
        parts.append(picture(REFS/(alias+'_normal_vs_blood.jpg'),alias+' / обычная и кровавая версия'))
    parts+=['</details></section><section><h2>Исходные арты Kusari</h2><div class="cards">']
    parts += [picture(path,path.name) for path in ARTS]
    parts+=['''</div></section><section><h2>Основа следующего поиска</h2>
<p>Сохранять кокпит, крупные массы, работоспособность и механику. Развивать силуэт несколькими ясными изменениями.
На арте обязательно показывать весь корабль спереди и сзади в 3/4, сверху и сбоку; отдельно обозначать складывание.</p>
<p class="muted">Рендеры собраны из существующих CMP и их материалов. Стекло показано условно; отражения, прозрачность и игровой свет не воспроизведены.
Это справочные виды исходников, а не новые дизайны или проверка в игре.</p><div class="links">''',
        link(OUT/'texture_audit.json','Пары текстур и параметры материалов'),
        link(OUT/'comparison_details.json','Численное сравнение геометрии и UV'),
        link(OUT/'validation.json','Проверка исходных файлов и изображений'),
        '</div></section></main></html>']
    (OUT/'index.html').write_text('\n'.join(parts),encoding='utf8')
    print((OUT/'index.html').as_posix())


def verify():
    results = {}
    for stage in ['textures','models','details']:
        path=OUT/(stage+'_manifest.json')
        manifest=json.loads(path.read_text(encoding='utf8'))
        bad=[x['path'] for x in manifest['sources']+manifest['images']
             if not Path(x['path']).exists() or a.sha(Path(x['path']))!=x['sha256']]
        assert not bad,(stage,bad)
        results[stage]=dict(sources=len(manifest['sources']),images=len(manifest['images']),hashes_verified=True)
    html_targets=re.findall(r'(?:href|src)="([^"]+)"',(OUT/'index.html').read_text(encoding='utf8'))
    md_targets=re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text(encoding='utf8'))
    missing=[]
    for url in html_targets:
        parsed=urlparse(url)
        path=Path(unquote(parsed.path).lstrip('/')) if parsed.scheme=='file' else OUT/url
        if path.resolve()!=(OUT/'validation.json').resolve() and not path.exists(): missing.append(str(path))
    for url in md_targets:
        path=Path(url)
        if path.resolve()!=(OUT/'validation.json').resolve() and not path.exists(): missing.append(str(path))
    assert not missing,missing
    b.write(OUT/'validation.json',dict(results=results,game_data_written=False,game_launched=False,
        deliverable_links=dict(html_targets=len(html_targets),markdown_links=len(md_targets),missing=missing)))
    print(json.dumps(results))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['textures','models','details','gallery','verify'])
    args=parser.parse_args()
    globals()[args.action]()
