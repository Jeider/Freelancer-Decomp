"""Current Civilian fleet audit. Read game assets, write offline references only."""
import argparse
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

import numpy as np

import pi_family_audit as p

a, b, layout = p.a, p.b, p.layout
OUT = layout.TOPIC / 'cv_family'
BASE = [('starflier', 'ge_fighter', 'Starflier'),
        ('startracker', 'ge_fighter2', 'Startracker'),
        ('starblazer', 'ge_fighter3', 'Starblazer'),
        ('fighter', 'ge_fighter4', 'Hawk'),
        ('elite', 'ge_fighter5', 'Falcon'),
        ('vheavy_fighter', 'ge_fighter6', 'Eagle')]
UTILITY = [('csv', 'ge_csv', 'CSV')]
BRANCHES = [('normal', ''), ('pir', '_pir'), ('nmd', '_nmd')]
ARTS = [Path('D:/work/ART_SHIP/GE/fighters.jpg'),
        Path('D:/work/ART_SHIP/GE/fighterpers.jpg'),
        Path('D:/work/ART_SHIP/GE/s_utility.jpg'),
        Path('H:/FL/EXP/EXTRA_ART/GE/starblazer copy.JPG')]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    layout.write_json(path, value)


def vertex_set(scene):
    return np.unique(np.round(b.points(scene), 6), axis=0)


def compare_points(left, right):
    lp, rp = vertex_set(left), vertex_set(right)
    def nearest(x, y):
        return max(float(np.linalg.norm(chunk[:, None, :] - y[None, :, :], axis=2).min(1).max())
                   for chunk in np.array_split(x, max(1, len(x) // 180)))
    lc, rc = (lp.min(0) + lp.max(0)) / 2, (rp.min(0) + rp.max(0)) / 2
    return dict(left_vertices=len(lp), right_vertices=len(rp),
                symmetric_vertex_distance=max(nearest(lp, rp), nearest(rp, lp)),
                center_offset=(rc - lc).tolist(),
                centered_shape_vertex_distance=max(nearest(lp - lc, rp - rc), nearest(rp - rc, lp - lc)))


def geometry_digest(scene):
    triangles = []
    for group in scene:
        for triangle in np.round(group['corners'][..., :3], 5):
            triangles.append(tuple(sorted(tuple(v) for v in triangle)))
    return hashlib.sha256(repr(sorted(triangles)).encode('ascii')).hexdigest()


def build():
    free = shutil.disk_usage(layout.TOPIC).free
    if free < 2 * 1024**3:
        raise OSError('Insufficient free space for offline reference batch')
    OUT.mkdir(parents=True, exist_ok=True)
    refs = OUT / 'references'
    refs.mkdir(exist_ok=True)
    active, ini_sources = p.active_ships()
    config = a.full.configuration()
    assets, records, loaded, missing = {}, {}, {}, {}

    def pin(path):
        path = Path(path).resolve()
        assets[path.as_posix()] = dict(path=path.as_posix(), sha256=a.sha(path))

    for path in [a.source.GAME / 'bin/freelancer.ini'] + ini_sources + [
            Path(__file__).resolve().parents[2] / 'src/freelancer/Client/wing_anim.h',
            Path(__file__).resolve().parents[2] / 'src/freelancer/Client/wing_anim.cpp',
            a.source.GAME / 'Assets/Pythonlancer/world/ship.py',
            a.source.GAME / 'Assets/Pythonlancer/world/ship_info_ru.py']:
        pin(path)
    fleet = {name: row for name, row in active.items()
             if '/civilian/' in row.get('da_archetype', [''])[0].replace('\\', '/').lower()
             or name in ('ge_csv', 'ge_csv_pir', 'ge_csv_nmd')}
    write(OUT / 'active_archetypes.json', fleet)
    cases = [(f'{branch}/{key}', alias + suffix, label, branch)
             for key, alias, label in BASE + UTILITY for branch, suffix in BRANCHES]
    cases += [('references/eagle_original', 'ge_fighter6_rust', 'Eagle / old CMP', 'reference')]

    for key, alias, label, branch in cases:
        folder = OUT / key
        folder.mkdir(parents=True, exist_ok=True)
        row = active[alias]
        spec = dict(model=row['da_archetype'][0].replace('\\', '/'),
                    materials=[s.replace('\\', '/') for s in row.get('material_library', [])])
        path = a.source.DATA / spec['model']
        absent = [str(item.resolve()) for item in [path] + [a.source.DATA / s for s in spec['materials']]
                  if not item.exists()]
        if absent:
            missing[key] = dict(alias=alias, archetype=row, status='declared_assets_missing',
                                missing_paths=absent, geometry_comparison='not_possible')
            write(folder / 'source_audit.json', missing[key])
            print(json.dumps(dict(alias=alias, missing=absent)), flush=True)
            continue
        cockpit = a.source.DATA / row['cockpit'][0]
        cp_values = dict(a.source.sections(cockpit))
        cp_model = cp_values.get('cockpit', {}).get('mesh', [None])[0]
        dependencies = [path, cockpit] + [a.source.DATA / s for s in spec['materials']]
        if cp_model:
            dependencies.append(a.source.DATA / cp_model)
        if path.with_suffix('.sur').exists():
            dependencies.append(path.with_suffix('.sur'))
        for dependency in dependencies:
            pin(dependency)
        scene, mats, stats = a.source.load(spec)
        scene = [dict(g, part=g['part'].lower()) for g in scene]
        _, nodes = a.source.mesh.read_tree(path.read_bytes())
        flat = {name.lower(): node.blob for name, node in a.source.mesh.walk(nodes)}
        constructs = a.full.constructs(flat)
        channels = a.full.channels(flat, constructs)
        names = {a.source.mesh.string(blob).lower(): a.source.mesh.string(
            flat[name.rsplit('/', 1)[0] + '/object name']).lower()
            for name, blob in flat.items() if '/cmpnd/' in name and name.endswith('/file name')}
        unmapped = sorted({g['part'] for g in scene} - set(names))
        # Stored but unreferenced 3DB resources (e.g. cv_marker) are not CMP parts.
        unreferenced = [dict(file=name, triangles=sum(len(g['corners']) for g in scene
                        if g['part'] == name)) for name in unmapped]
        scene = [g for g in scene if g['part'] in names]
        record = dict(path=spec['model'], constructs=constructs, channels=channels)
        wing = [c for c in channels if c['script'] == a.SCRIPT]
        duration = max((c['duration'] for c in wing), default=0)
        times = np.linspace(0, duration, 5).tolist()
        poses = [a.motion.scene_at(record, scene, t, a.SCRIPT) for t in times] if wing else [scene] * 5
        flight = poses[0]
        delta = None
        if wing:
            direct = [g for g in a.source.load(spec, pose=(a.SCRIPT, 0))[0]
                      if g['part'].lower() in names]
            delta = max(float(np.abs(g['corners'] - h['corners']).max()) for g, h in zip(flight, direct))
            if delta > 1e-4:
                raise ValueError(('Pose implementations disagree', alias, delta))
        launch_channels = [c for c in channels if c['script'] == 'sc_launch extend']
        launch_delta = None
        if launch_channels:
            launch = a.motion.scene_at(record, scene, max(c['duration'] for c in launch_channels), 'sc_launch extend')
            launch_delta = max(float(np.abs(g['corners'] - h['corners']).max()) for g, h in zip(flight, launch))
        glass = [g for g in flight if 'glass' in mats[g['material']]['name'].lower()]
        if not glass:
            raise ValueError(('Cannot locate native glazing', alias))
        cc, cr = layout.frame(glass)
        center, radius = layout.frame(flight)
        def render(pose, cam, mode='texture', origin=center, extent=radius, size=380):
            return a.source.render(pose, mats, origin, extent, cam, size, mode)
        title = f'{label} / {alias} / CURRENT MOD / FLIGHT'
        normal = branch in ('normal', 'reference')
        cameras = b.CAMS if normal else b.CAMS[:2]
        layout.sheet(folder / 'native_flight.jpg', [[(name, render(flight, cam))
            for cam, name in cameras[i:i + 2]] for i in range(0, len(cameras), 2)], 2,
            title, 'Existing CMP / software reference / not an in-game capture', size=380)
        if normal:
            layout.sheet(folder / 'native_shape.jpg', [[(name, render(flight, cam, 'clay'))
                for cam, name in b.CAMS[i:i + 2]] for i in (0, 2, 4)], 2,
                title + ' / SHAPE', 'Unmodified source geometry', size=380)
            layout.sheet(folder / 'cockpit_reference.jpg', [[(name, render(flight, cam, origin=cc, extent=cr * 1.6))
                for cam, name in b.CAMS[:1] + b.CAMS[2:3] + b.CAMS[4:5]]], 3,
                title + ' / CABIN', 'Crop of complete source ship; not a cockpit extraction boundary', size=380)
            if wing:
                mc, mr = layout.frame([g for pose in poses for g in pose])
                layout.sheet(folder / 'native_wing_motion.jpg', [[(f'{phase} / {times[i]:.2f}s',
                    render(poses[i], cam, origin=mc, extent=mr, size=340))
                    for i, phase in [(0, 'FLIGHT'), (2, 'MOVING'), (4, 'STOWED')]]
                    for cam in [(0, 0, -1), b.CAMS[1][0]]], 3, title + ' / WING',
                    'Forward wing script = stow; no sweep-collision proof', size=340)
                if launch_delta is not None and launch_delta > 1e-4:
                    lc, lr = layout.frame(flight + launch)
                    layout.sheet(folder / 'launch_handoff.jpg', [[(name, render(pose, cam, origin=lc, extent=lr, size=340))
                        for name, pose in [('LAUNCH END', launch), ('WING t=0', flight)]]
                        for cam in [(0, 0, -1), b.CAMS[0][0]]], 2, title + ' / HANDOFF',
                        'Offline endpoint mismatch; not an observed game event', size=340)
        door_script = row.get('bay_door_anim', [''])[0].lower()
        doors = [c for c in channels if c['script'] == door_script]
        door_duration = max((c['duration'] for c in doors), default=0)
        if normal and doors:
            held = [dict(c, script=door_script, times=[0, door_duration], values=[c['first'], c['first']]) for c in wing]
            dr = dict(record, channels=doors + held)
            door_poses = [a.motion.scene_at(dr, scene, t, door_script) for t in (0, door_duration)]
            moving = {c['child'].lower() for c in doors}
            dc, rr = layout.frame([g for pose in door_poses for g in pose if names[g['part']] in moving])
            door_cameras = [(1, .8, -.7), (0, 1, .001)] if key.split('/')[-1] in ('starflier','startracker','starblazer') else [(1, -.8, -.7), (0, -1, .001)]
            layout.sheet(folder / 'native_baydoor_motion.jpg', [[(name, render(pose, cam, origin=dc, extent=rr * 1.7, size=340))
                for name, pose in [('CLOSED', door_poses[0]), ('OPEN', door_poses[1])]]
                for cam in door_cameras], 2, title + ' / BAYDOOR',
                'Wings held in flight; source keys; no clearance proof', size=340)
        hp = [dict(part=name.split('/')[2], name=name.split('/')[-2], position=np.frombuffer(blob, '<f4').tolist())
              for name, blob in flat.items() if '/hardpoints/' in name and name.endswith('/position')]
        joints = {j['name'].lower(): j for j in constructs}
        limits = []
        for c in channels:
            j = joints.get(c['child'].lower())
            if j and j['kind'] in ('rev', 'pris'):
                lo, hi = j['limits']
                vals = np.asarray(c['values'])[:, 0]
                if vals.min() < lo - 1e-5 or vals.max() > hi + 1e-5:
                    limits.append(dict(script=c['script'], child=c['child'], limits=[lo, hi],
                                       key_range=[float(vals.min()), float(vals.max())]))
        invalid = [c for c in channels if not c['native_size_valid'] or not c['bound_joint']
                   or not c['finite'] or not c['monotonic_times'] or c.get('parent_mismatch')]
        parts = []
        for name in sorted({g['part'] for g in scene}):
            parts.append(dict(file=name, object=names[name],
                triangles=sum(len(g['corners']) for g in flight if g['part'] == name),
                flight=layout.bounds([g for g in flight if g['part'] == name]),
                stowed=layout.bounds([g for g in poses[-1] if g['part'] == name])))
        used = {g['material'] for g in scene}
        loadouts = config['animation_loadouts'].get(alias, [])
        for source in {v['source'] for v in loadouts}:
            pin(a.source.DATA / source)
        fx = {name for row_ in loadouts for name in row_['animations']}
        for name in fx:
            pin(a.source.DATA / config['animation_equipment'][name]['source'])
        report = dict(key=key, alias=alias, label=label, branch=branch, source_model=path.as_posix(),
            source_sha256=stats['sha256'], archetype=row, render_spec=spec, source_stats=stats,
            cockpit_ini=cp_values, interior_cockpit_model=cp_model,
            constructs=constructs, channels=channels, invalid_channels=invalid, out_of_limit_keys=limits,
            parts=parts, unreferenced_resources=unreferenced, hardpoints=hp,
            assembled_triangles=sum(len(g['corners']) for g in scene),
            pose_times=times, phase_bounds=[layout.bounds(pose) for pose in poses],
            wing_duration=duration, baydoor_duration=door_duration, baydoor_channels=doors,
            cockpit_glazing_triangles=sum(len(g['corners']) for g in glass),
            cockpit_glazing_bounds=layout.bounds(glass),
            source_geometry_digest=geometry_digest(scene), flight_geometry_digest=geometry_digest(flight),
            independent_pose_loader_max_delta=delta, launch_to_flight_max_delta=launch_delta,
            animation_loadouts=loadouts, animation_equipment={name: config['animation_equipment'][name] for name in fx},
            materials=[dict(name=mats[mid]['name'], texture=mats[mid]['texture'], kind=mats[mid]['kind'],
                triangles=sum(len(g['corners']) for g in scene if g['material'] == mid),
                parts=sorted({names[g['part']] for g in scene if g['material'] == mid})) for mid in sorted(used)],
            caveats=['Current installed mod, not authenticated retail.',
                'Software rendering has no native reflections, transparency, effects or equipment.',
                'Source parts and native motion inspected; no model authored, game launched or installation.',
                'Glazing identity is not full cockpit identity. No collision-clearance proof.'])
        write(folder / 'source_audit.json', report)
        records[key] = report
        loaded[key] = dict(scene=flight, zero=scene, mats=mats, center=center, radius=radius,
                           glass=glass, cc=cc, cr=cr, used=used)
        print(json.dumps(dict(alias=alias,triangles=stats['triangles'],wing=duration,
            dimensions=report['phase_bounds'][0]['dimensions'],launch_delta=launch_delta,
            invalid=len(invalid)), ensure_ascii=True), flush=True)

    variants = {}
    for key, alias, label in BASE + UTILITY:
        source = loaded['normal/' + key]
        variants[key] = {}
        present = [branch for branch, _ in BRANCHES if f'{branch}/{key}' in loaded]
        radius = max(loaded[f'{branch}/{key}']['radius'] for branch in present)
        rows = []
        for cam, caption in b.CAMS[:2]:
            rows.append([(f'{label} / {branch.upper()} / {caption}', a.source.render(loaded[f'{branch}/{key}']['scene'],
                loaded[f'{branch}/{key}']['mats'], loaded[f'{branch}/{key}']['center'], radius, cam, 360, 'texture'))
                for branch in present])
        if len(present) > 1:
            layout.sheet(refs / f'{key}_variants.jpg', rows, len(present), label + ' / SAME SCALE / NORMAL - PIR - NMD',
                         'Available assets read from active archetypes', size=360)
        for branch, _ in BRANCHES:
            if branch not in present:
                variants[key][branch] = missing[f'{branch}/{key}']
                continue
            candidate = loaded[f'{branch}/{key}']
            nr, vr = records['normal/' + key], records[f'{branch}/{key}']
            variants[key][branch] = dict(
                same_zero_geometry=nr['source_geometry_digest'] == vr['source_geometry_digest'],
                same_flight_geometry=nr['flight_geometry_digest'] == vr['flight_geometry_digest'],
                glazing=compare_points(source['glass'], candidate['glass']),
                wing_duration=vr['wing_duration'])
    write(refs / 'variant_comparison.json', variants)
    for family, subset in [('star_series', BASE[:3]), ('bird_series', BASE[3:])]:
        radius = max(loaded['normal/' + key]['radius'] for key, _, _ in subset)
        layout.sheet(refs / f'{family}.jpg', [[(label + ' / ' + caption, a.source.render(loaded['normal/' + key]['scene'],
            loaded['normal/' + key]['mats'], loaded['normal/' + key]['center'], radius, cam, 420, mode))
            for key, _, label in subset] for cam, mode, caption in [
                (b.CAMS[0][0], 'texture', 'FRONT 3/4'), (b.CAMS[1][0], 'texture', 'REAR 3/4'),
                (b.CAMS[3][0], 'clay', 'TOP'), (b.CAMS[4][0], 'clay', 'FRONT')]], 3,
            family.upper() + ' / NATIVE FLIGHT / SAME UNIT SCALE', 'No rescaling of ship geometry', size=420)
    cr = max(loaded['normal/' + key]['cr'] for key, _, _ in BASE) * 1.6
    layout.sheet(refs / 'cockpit_comparison.jpg', [[(label + ' / ' + caption, a.source.render(loaded['normal/' + key]['scene'],
        loaded['normal/' + key]['mats'], loaded['normal/' + key]['cc'], cr, cam, 380, 'texture'))
        for cam, caption in b.CAMS[:1] + b.CAMS[2:3] + b.CAMS[4:5]] for key, _, label in BASE], 3,
        'CIVILIAN / NATIVE CABINS / SAME UNIT SCALE', 'Glazing and housing must be distinguished', size=380)
    cockpit_distances = {}
    for lk, _, _ in BASE:
        cockpit_distances[lk] = {rk: compare_points(loaded['normal/' + lk]['glass'], loaded['normal/' + rk]['glass'])
                                for rk, _, _ in BASE}
    write(refs / 'cockpit_comparison.json', cockpit_distances)
    for branch, _ in BRANCHES:
        mats, used = {}, set()
        for key, _, _ in BASE:
            if f'{branch}/{key}' in loaded:
                mats.update(loaded[f'{branch}/{key}']['mats'])
                used.update(loaded[f'{branch}/{key}']['used'])
        if used:
            b.texture_sheet(mats, refs / f'{branch}_textures.jpg', 'CIVILIAN / ' + branch.upper() + ' / USED TEXTURES', used)
    b.texture_sheet(loaded['normal/csv']['mats'], refs / 'csv_textures.jpg', 'CSV / USED TEXTURES', loaded['normal/csv']['used'])
    for art in ARTS:
        if art.exists():
            pin(art)
    civilian_files = []
    active_paths = {str((a.source.DATA / row['da_archetype'][0]).resolve()).lower() for row in fleet.values()}
    for path in sorted((a.source.DATA / 'ships/civilian').rglob('*.cmp')):
        civilian_files.append(dict(path=path.as_posix(), sha256=a.sha(path),
                                   active_ship_reference=str(path.resolve()).lower() in active_paths))
    write(OUT / 'model_file_inventory.json', civilian_files)
    summary = {key: dict(alias=r['alias'], label=r['label'], triangles=r['assembled_triangles'],
        flight=r['phase_bounds'][0]['dimensions'], stowed=r['phase_bounds'][-1]['dimensions'],
        engines=len([hp for hp in r['hardpoints'] if re.fullmatch('hpengine[0-9]+', hp['name'])]),
        glass_triangles=r['cockpit_glazing_triangles'], wing_duration=r['wing_duration'],
        wing=[dict(child=c['child'], parent=c['parent'], first=c['first'], last=c['last']) for c in r['channels'] if c['script']==a.SCRIPT],
        baydoor=[dict(child=c['child'], first=c['first'], last=c['last'],duration=c['duration']) for c in r['baydoor_channels']],
        invalid_channels=len(r['invalid_channels']),out_of_limit_channels=len(r['out_of_limit_keys']),
        launch_delta=r['launch_to_flight_max_delta']) for key,r in records.items()}
    write(OUT / 'summary.json', summary)
    write(OUT / 'unavailable_variants.json', missing)
    assert all(a.sha(Path(r['path'])) == r['sha256'] for r in assets.values())
    write(OUT / 'manifest.json', dict(date='2026-11-28',topic='cv_family',sources=list(assets.values()),
        sources_unchanged=True,free_bytes_before=free,active_civilian_archetypes=len(fleet),
        source_models_audited=len({r['source_sha256'] for r in records.values()}),archetypes_audited=len(records),
        regular_cv_designs=6,utility_designs=1,declared_cv_variants=18,unavailable_variants=list(missing),
        cinematic_aliases=[name for name in fleet if name.startswith('rtcprop_')],
        concepts_generated=False,model_authored=False,game_launched=False,installed=False,
        images=[dict(path=path.as_posix(),sha256=a.sha(path)) for path in sorted(OUT.rglob('*.jpg'))]))
    gallery()


def gallery():
    descriptions = {
        'starflier': 'Наклонённый вниз нос, высокая спина, одно сопло и тонкая верхняя V-пара. Грузовой люк находится сверху за горбом. Полезная основа для понимания первой ветви Civilian.',
        'startracker': 'Передняя основа Starflier дополнена нижними боковыми стабилизаторами. Различие особенно хорошо видно сбоку и сзади; семейство развивается по вертикали.',
        'starblazer': 'Второй двигатель снизу, дополнительные нижние передние плоскости и более насыщенный профиль. Основной передний объём сохраняет родство со Starflier.',
        'fighter': 'Hawk: длинный низкий корпус и широкое крыло с ломаной кромкой. Птичий характер создаёт силуэт целого крыла, а не мелкие перья.',
        'elite': 'Falcon: развитие Hawk с высоким спинным килем и двумя соплами одно над другим. Основное крыло и передний корпус сохраняются по характеру.',
        'vheavy_fighter': 'Eagle: нижнее кормовое оперение и более длинная корма. В моде используется civ_elite.cmp. В этом файле отсутствует Sc_open baydoor, хотя имя задано в INI.',
        'csv': 'Гражданская спецтехника: высокая кабина, широкая нижняя рабочая платформа, одно крупное сопло и длинная верхняя балка. Манипулятор — отдельное оборудование. Возможная основа апгрейда; окончательного выбора пока нет.'}
    def link(path, label=None):
        path=Path(path).resolve()
        return f'<a href="{html.escape(path.as_uri())}">{html.escape(label or str(path))}</a>'
    def picture(path, alt):
        path=Path(path).resolve()
        return f'<a href="{path.as_uri()}"><img loading="lazy" src="{path.as_uri()}" alt="{html.escape(alt)}"></a>'
    parts=['<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
        '<title>Civilian — анализ всей линейки</title><style>body{max-width:1450px;margin:auto;padding:28px;background:#181d25;color:#e7e9eb;font:17px/1.6 system-ui}a{color:#a4d9e6}img{max-width:100%;height:auto;display:block}section{background:#232d38;padding:20px;margin:22px 0;border-radius:8px}p{overflow-wrap:anywhere}summary{cursor:pointer}</style>',
        '<h1>Civilian — шесть истребителей и CSV</h1><p>28 ноября 2026. Анализ текущего мода. Модели и материалы CV pir/nmd ещё не созданы: это подтверждено пользователем. CSV рассматривается отдельно как гражданская спецтехника. Старый Eagle и три алиаса для сцен учтены. Здесь показаны исходные модели.</p>',
        '<p>Две ветви Civilian объединяют формованная обшивка, диагональные усиления, технические ниши и одинаковая форма стекла. Star-серия растёт вокруг наклонённого носа и высокой спины; Hawk/Falcon/Eagle — вокруг горизонтального корпуса и широкого ломаного крыла.</p>',
        '<p>CF12 / SADDLE остаётся фаворитом первой ветви. Во втором проекте EF01–EF05 оказались слишком истребительными, а EF06–EF10 — слишком простыми капсулами. EF11–EF12 возвращают выразительную конструкцию Freelancer: трюм, перепады сечений, силовые узлы и вторичные плоскости. Главный общий признак — форма стекла. CSV — отдельная будущая работа.</p>',
        '<p>'+link(OUT/'README.md')+'</p><p>'+link(OUT/'summary.json')+'</p><p>'+link(OUT/'manifest.json')+'</p>']
    twenty_concepts = OUT/'bird_freighter/concepts/round_04/index.html'
    if twenty_concepts.exists():
        parts.append('<section><h2>EF22 / EF30: ориентиры обычного и пиратского грузовиков</h2><p>Из двадцати развитий EF11 пользователь выбрал EF22 для обычной версии и EF30 для пиратской. EF30 пока в гражданской гамме: выбрана форма, пиратские материалы предстоит разработать. EF11 остаётся исторической основой.</p><p>'+link(twenty_concepts)+'</p><p>'+link(OUT/'bird_freighter/SELECTED_REFERENCES.md')+'</p></section>')
    articulated_concepts = OUT/'bird_freighter/concepts/round_03/index.html'
    if articulated_concepts.exists():
        parts.append('<section><h2>EF11–EF12: грузовая конструкция Freelancer</h2><p>Направление понравилось пользователю, особенно EF11. Он сохранён как предпочтительная основа двадцати следующих вариантов.</p><p>'+link(articulated_concepts)+'</p><p>'+link(OUT/'bird_freighter/PREFERRED_CONCEPT.md')+'</p></section>')
    cargo_concepts = OUT/'bird_freighter/concepts/round_02/index.html'
    if cargo_concepts.exists():
        parts.append('<section><h2>История EF06–EF10: слишком простые капсулы</h2><p>Пользователь отверг эти формы: грузовое назначение читается, но конструктивный стиль игры потерян. Точные запросы и изображения сохранены.</p><p>'+link(cargo_concepts)+'</p></section>')
    bird_concepts = OUT/'bird_freighter/concepts/round_01/index.html'
    if bird_concepts.exists():
        parts.append('<section><h2>История EF01–EF05: слишком близко к истребителям</h2><p>Пользователь отверг направление из-за строгой привязки к исходнику и акцента на большом крыле. Арты и точные запросы сохранены.</p><p>'+link(bird_concepts)+'</p></section>')
    free_concepts = OUT/'freighter/concepts/round_03/index.html'
    if free_concepts.exists():
        parts.append('<section><h2>Свободная компоновка: CF11–CF15</h2><p>CF12 / SADDLE — текущий фаворит пользователя. Новая посадка кабины, короткий лоб, бортовые объёмы и разные профили. Сохраняется родное стекло и стиль первой тройки.</p><p>'+link(free_concepts)+'</p><p>'+link(OUT/'freighter/PREFERRED_CONCEPT.md')+'</p></section>')
    current_concepts = OUT/'freighter/concepts/round_02/index.html'
    if current_concepts.exists():
        parts.append('<section><h2>Предыдущая серия: CF06–CF10</h2><p>Черты Star-серии найдены, но готовая передняя часть исходного истребителя слишком ограничила поиск. Пользователь запросил больше свободы формы; эта серия сохранена.</p><p>'+link(current_concepts)+'</p></section>')
    concepts = OUT/'freighter/concepts/round_01/index.html'
    if concepts.exists():
        parts.append('<section><h2>Отдельная серия CSV: CF01–CF05</h2><p>Пользователь сохранил эти пять концептов как полезные для будущей работы с CSV. Это не основа текущего грузовика Star-серии.</p><p>'+link(concepts)+'</p></section>')
    for family, title in [('star_series','Starflier · Startracker · Starblazer'),('bird_series','Hawk · Falcon · Eagle')]:
        parts.append('<section><h2>'+title+'</h2>'+picture(OUT/'references'/f'{family}.jpg',title)+'</section>')
    for key, alias, label in BASE + UTILITY:
        folder=OUT/'normal'/key
        report=json.loads((folder/'source_audit.json').read_text(encoding='utf8'))
        dims=' × '.join(f'{n:.2f}' for n in report['phase_bounds'][0]['dimensions'])
        parts.append(f'<section><h2>{label} · {alias}</h2><p>{descriptions[key]}</p><p>Полёт Ш × В × Д: {dims}; координаты модели, включая выступы и антенны.</p><p>'+link(report['source_model'])+'</p>'+picture(folder/'native_flight.jpg',label))
        parts.append('<details><summary>Форма, кабина, анимация, трюм и данные</summary>')
        for filename in ['README.md','native_shape.jpg','cockpit_reference.jpg','native_wing_motion.jpg','native_baydoor_motion.jpg','launch_handoff.jpg','source_audit.json']:
            if (folder/filename).exists():
                parts.append('<p>'+link(folder/filename)+'</p>')
        parts.append('</details><details><summary>Обычный · pir · nmd</summary>')
        if (OUT/'references'/f'{key}_variants.jpg').exists():
            parts.append(picture(OUT/'references'/f'{key}_variants.jpg',label+' variants'))
        else:
            parts.append('<p>pir и nmd объявлены в INI; модели и материалы отсутствуют. Пользователь пока их не создавал.</p>')
        for branch in ('pir','nmd'):
            parts.append('<p>'+link(OUT/branch/key/'source_audit.json')+'</p>')
        parts.append('</details></section>')
    parts.append('<section><h2>Кабины</h2>'+picture(OUT/'references/cockpit_comparison.jpg','Native cabins')+'<p>'+link(OUT/'references/cockpit_comparison.json')+'</p></section>')
    parts.append('<section><h2>Материалы</h2>')
    for branch in ('normal','pir','nmd','csv'):
        if (OUT/'references'/f'{branch}_textures.jpg').exists():
            parts.append('<details><summary>'+branch+'</summary>'+picture(OUT/'references'/f'{branch}_textures.jpg',branch)+'</details>')
    parts.append('</section><section><h2>Прежний Eagle — ge_fighter6_rust</h2>'+picture(OUT/'references/eagle_original/native_flight.jpg','Old Eagle')+'<p>'+link(OUT/'references/eagle_original/source_audit.json')+'</p></section>')
    if (OUT/'references/csv_with_manipulator.jpg').exists():
        parts.append('<section><h2>CSV с штатным манипулятором</h2><p>Офлайн-сборка HpWeapon10 → HpConnect, нейтральное положение. Наведение оборудования и игровой эффект не воспроизводятся.</p>'+picture(OUT/'references/csv_with_manipulator.jpg','CSV with manipulator')+'<p>'+link(OUT/'references/csv_equipment_audit.json')+'</p></section>')
    parts.append('<section><h2>Арты для сопоставления</h2><p>Имена файлов не доказывают соответствие конкретной модели; выводы о связи находятся в README.</p>')
    parts.extend('<p>'+link(path)+'</p>' for path in ARTS if path.exists())
    parts.append('</section><p>Офлайн-рендеры исходных CMP. Без игровых отражений, прозрачности и оборудования. Новая геометрия и анимации не создавались.</p></html>')
    (OUT/'index.html').write_text(''.join(parts),encoding='utf8')
    print('Saved',OUT,flush=True)


def details():
    """Supplement the read-only audit with glazing alignment and CSV equipment."""
    refs = OUT / 'references'
    glazing = {}
    for key, alias, label in BASE:
        r = json.loads((OUT/'normal'/key/'source_audit.json').read_text(encoding='utf8'))
        scene, mats, _ = a.source.load(r['render_spec'])
        glazing[key] = [g for g in scene if 'glass' in mats[g['material']]['name'].lower()]
        if key in ('starflier','startracker','starblazer'):
            scene = [dict(g,part=g['part'].lower()) for g in scene
                     if g['part'].lower() not in {item['file'] for item in r['unreferenced_resources']}]
            script = r['archetype']['bay_door_anim'][0].lower()
            duration = r['baydoor_duration']
            held = [dict(c,script=script,times=[0,duration],values=[c['first'],c['first']])
                    for c in r['channels'] if c['script'] == a.SCRIPT]
            rec = dict(path=r['render_spec']['model'],constructs=r['constructs'],channels=r['baydoor_channels']+held)
            poses = [a.motion.scene_at(rec,scene,t,script) for t in (0,duration)]
            center,radius = layout.frame([g for pose in poses for g in pose if 'baydoor' in g['part']])
            layout.sheet(OUT/'normal'/key/'native_baydoor_motion.jpg', [[(name,a.source.render(pose,mats,center,radius*1.65,cam,400,'texture'))
                for name,pose in [('CLOSED',poses[0]),('OPEN',poses[1])]]
                for cam in [(1,.8,-.7),(0,1,.001)]],2,label+' / DORSAL BAYDOOR',
                'Wings held in flight / native door keys / no clearance proof',size=400)
    write(refs/'cockpit_comparison.json', {lk: {rk: compare_points(ls, rs) for rk, rs in glazing.items()}
                                         for lk, ls in glazing.items()})
    r = json.loads((OUT/'normal/csv/source_audit.json').read_text(encoding='utf8'))
    ship, mats, _ = a.source.load(r['render_spec'])
    ship = [g for g in ship if g['part'].lower() not in {x['file'] for x in r['unreferenced_resources']}]
    equip_ini = a.source.DATA/'equipment/weapon_equip.ini'
    equip = next(v for sec, v in a.source.sections(equip_ini) if sec == 'gun' and v.get('nickname') == ['csv_manipulator01'])
    spec = dict(model=equip['da_archetype'][0], materials=equip['material_library'])
    gear, gm, gs = a.source.load(spec)
    mats.update(gm)

    def metadata(path):
        _, nodes = a.source.mesh.read_tree(path.read_bytes())
        flat = {name.lower(): node.blob for name, node in a.source.mesh.walk(nodes)}
        joints = a.full.constructs(flat)
        names = {a.source.mesh.string(blob).lower(): a.source.mesh.string(
            flat[name.rsplit('/', 1)[0] + '/object name']).lower()
            for name, blob in flat.items() if '/cmpnd/' in name and name.endswith('/file name')}
        return flat, joints, names

    def hp_world(flat, joints, names, hp):
        key = next(key for key in flat if key.endswith('/'+hp+'/position'))
        local = np.frombuffer(flat[key], '<f4')
        rot = np.frombuffer(flat[key.rsplit('/',1)[0]+'/orientation'], '<f4').reshape(3,3)
        owner = names[key.split('/')[2]]
        parent_rot, parent_pos = a.full.matrices(joints)[owner]
        return parent_rot @ rot, parent_rot @ local + parent_pos

    ship_path = Path(r['source_model'])
    gear_path = a.source.DATA/spec['model']
    sf, sj, sn = metadata(ship_path)
    gf, gj, gn = metadata(gear_path)
    sr, sp = hp_world(sf, sj, sn, 'hpweapon10')
    gr, gp = hp_world(gf, gj, gn, equip['hp_child'][0].lower())
    rotation = sr @ gr.T
    offset = sp - rotation @ gp
    mounted = []
    for g in gear:
        c = g['corners'].copy()
        c[..., :3] = c[..., :3] @ rotation.T + offset
        c[..., 3:6] = c[..., 3:6] @ rotation.T
        mounted.append(dict(g, corners=c))
    scene = ship + mounted
    center, radius = layout.frame(scene)
    layout.sheet(refs/'csv_with_manipulator.jpg', [[(name, a.source.render(scene, mats, center, radius, cam, 460, 'texture'))
        for cam, name in b.CAMS[i:i+2]] for i in (0,2,4)], 2, 'CSV / EXISTING SHIP + CSV_MANIPULATOR01',
        'Neutral equipment pose / HpWeapon10 to HpConnect / offline assembly, no runtime aiming', size=460)
    cc, rr = layout.frame(gear)
    layout.sheet(refs/'csv_manipulator.jpg', [[(name, a.source.render(gear, gm, cc, rr, cam, 400, 'texture'))
        for cam, name in b.CAMS[:2]]], 2, 'CSV_MANIPULATOR01 / LAPA.CMP', 'Separate equipment; not part of ship hull mesh', size=400)
    channels = a.full.channels(gf, gj)
    write(refs/'csv_equipment_audit.json', dict(source_ini=equip_ini.as_posix(), equipment=equip,
        model=gear_path.as_posix(), sha256=a.sha(gear_path), triangles=gs['triangles'],
        constructs=gj, channels=channels, target_hp='HpWeapon10', child_hp=equip['hp_child'][0],
        rotation=rotation.tolist(), translation=offset.tolist(),
        hp_alignment_error=float(np.linalg.norm(rotation @ gp + offset - sp)),
        caveat='Offline neutral assembly. No turret aim, weapon FX or runtime joint playback verified.'))
    manifest = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    pinned = {v['path']:v for v in manifest['sources']}
    for path in [ship_path, gear_path, equip_ini] + ARTS:
        path = path.resolve()
        if path.exists():
            if path.as_posix() in pinned:
                assert a.sha(path) == pinned[path.as_posix()]['sha256']
            else:
                pinned[path.as_posix()] = dict(path=path.as_posix(), sha256=a.sha(path))
    manifest['sources'] = list(pinned.values())
    manifest['images'] = [dict(path=path.as_posix(),sha256=a.sha(path)) for path in sorted(OUT.rglob('*.jpg'))]
    assert all(a.sha(Path(v['path'])) == v['sha256'] for v in manifest['sources'])
    write(OUT/'manifest.json',manifest)
    gallery()


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['build','gallery','details'],default='build',nargs='?')
    args=parser.parse_args()
    {'build':build,'gallery':gallery,'details':details}[args.command]()
