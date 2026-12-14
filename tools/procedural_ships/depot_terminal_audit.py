"""Read installed depot, trading outpost and miner; offline design references only."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np

import style_audit as source
import full_ship_audit as audit
import ship_motion_preview as motion
import bw_family_audit as layout
import bh_family_audit as reference
from ship_collision_audit import sur_parts, surface


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/analysis'
SPECS = {
    'depot': dict(model='solar/dockable/depot_lod.cmp',
                  materials=['solar/solar_mat_dockable02.mat', 'fx/envmapbasic.mat']),
    'outpost': dict(model='solar/dockable/trading_outpost_lod.cmp',
                    materials=['solar/solar_mat_dockable02.mat', 'fx/envmapbasic.mat']),
    'miner': dict(model='ships/utility/mining/mining_with_panels.cmp',
                  materials=['ships/utility/utility_ships.mat', 'fx/envmapbasic.mat']),
    'container': dict(model='equipment/models/commodities/crates_old/pod_rawmats.3db',
                      materials=[]),
}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def placed(scene, rotation, position):
    result = []
    for group in scene:
        corners = group['corners'].copy()
        corners[..., :3] = corners[..., :3] @ rotation.T + position
        corners[..., 3:6] = corners[..., 3:6] @ rotation.T
        result.append(dict(group, corners=corners))
    return result


def views(path, scenes, materials, cameras, title, size=430, center=None, radius=None):
    if center is None:
        center, radius = layout.frame([g for _, scene in scenes for g in scene])
    rows = []
    for label, scene in scenes:
        rows.append([(label + ' / ' + name,
                      source.render(scene, materials, center, radius, camera, size, 'texture'))
                     for camera, name in cameras])
    layout.sheet(path, rows, len(cameras), title,
                 'Installed geometry / offline software reference / not an in-game capture', size=size)


def save_sources(paths, records, name):
    sources = {p.resolve().as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    for key, record in records.items():
        path = (source.DATA / SPECS[key]['model']).resolve().as_posix()
        assert sources[path] == record['sha256'], 'Model changed during analysis: ' + path
    write(OUT / name, dict(sources=sources, model_edits=False, installed=False,
          render_method='Existing offline software rasterizer; no Blender or game launched.'))


def main(stations_only=False):
    assert shutil.disk_usage(ROOT).free > 2 * 1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    records, loaded = {}, {}
    paths = [ROOT / 'tools/cargo_loading/delivery.ini',
             ROOT / 'src/Server/cargo_delivery.inl',
             source.GAME / 'bin/nomad_legacy_engine.ini',
             source.DATA / 'SOLAR/solararch.ini',
             source.DATA / 'SOLAR/loadouts.ini',
             source.DATA / 'SHIPS/shiparch.ini',
             source.DATA / 'EQUIPMENT/comm_equip.ini']

    for key, spec in SPECS.items():
        if stations_only and key not in ('depot', 'outpost'):
            continue
        path = source.DATA / spec['model']
        mats = source.material_table([source.DATA / p for p in spec['materials']] + [path])
        definitions = {mid: [dict(name=mat['name'], texture=mat['texture'])]
                       for mid, mat in mats.items()}
        record, scene = audit.read_model(path, {'aliases': {}}, definitions)
        used = sorted({g['material'] for g in scene})
        assert all(mid in mats for mid in used), (key, 'Missing materials')
        assert all(not mats[mid]['texture'] or mats[mid]['image'] is not None for mid in used)
        stats = dict(sha256=record['sha256'], triangles=sum(len(g['corners']) for g in scene),
                     **layout.bounds(scene), material_info=[dict(id=mid, name=mats[mid]['name'],
                       texture=mats[mid]['texture'], kind=mats[mid]['kind']) for mid in used])
        record['render_stats'] = stats
        records[key] = record
        loaded[key] = (scene, mats)
        paths.extend([path] + [source.DATA / p for p in spec['materials']])
        collision = path.with_suffix('.sur')
        if collision.exists():
            paths.append(collision)
            parts = []
            for part_id, chunks in sur_parts(collision.read_bytes()):
                parts.append(dict(id=part_id, surfaces=[surface(blob)
                                  for tag, blob in chunks if tag == b'surf']))
            record['collision_structure'] = parts
        write(OUT / (key + '_audit.json'), record)
        print(key, stats['triangles'], stats['dimensions'], flush=True)

    solar_rows = [v for k, v in source.sections(source.DATA / 'SOLAR/solararch.ini')
                  if k == 'solar' and v.get('da_archetype', [''])[0].lower().endswith(
                      ('depot_lod.cmp', 'trading_outpost_lod.cmp'))]
    ship_rows = [v for k, v in source.sections(source.DATA / 'SHIPS/shiparch.ini')
                 if k == 'ship' and v.get('nickname', [''])[0].lower() == 'ge_miner']
    write(OUT / 'archetypes.json', dict(station_solar_aliases=solar_rows, ge_miner=ship_rows))

    scene, mats = loaded['depot']
    both = dict(records['depot'], channels=[dict(c, script='both') for c in records['depot']['channels']])
    duration = max(c['duration'] for c in both['channels'])
    phases = [(f'KEY t={t:.3f}s', motion.scene_at(both, scene, t, 'both'))
              for t in (0, duration / 2, duration)]
    views(OUT / 'depot_views.jpg', [('NATIVE ZERO', scene), ('BOTH DOORS END KEY', phases[-1][1])], mats,
          [((1, .6, -1.3), '3/4'), ((-1, .5, 1.3), 'OPPOSITE 3/4'),
           ((0, 0, -1), 'FRONT -Z')], 'depot_lod.cmp / current installed source')
    views(OUT / 'depot_door_motion.jpg', phases, mats,
          [((1, .12, -.3), 'PORT CLOSEUP'), ((1, 0, 0), 'PORT AXIS')],
          'Native gate keys / four leaves per side', size=380,
          center=np.array([65, 0, 0]), radius=48)
    reference.texture_sheet(mats, OUT / 'depot_materials.jpg', 'Depot / actually used native diffuse textures',
                            {g['material'] for g in scene})

    outpost, outpost_mats = loaded['outpost']
    both = dict(records['outpost'], channels=[dict(c, script='all') for c in records['outpost']['channels']])
    duration = max(c['duration'] for c in both['channels'])
    outpost_phases = [(f'KEY t={t:.3f}s', motion.scene_at(both, outpost, t, 'all'))
                     for t in (0, duration / 2, duration)]
    views(OUT / 'outpost_views.jpg', [('NATIVE ZERO', outpost), ('ALL DOORS END KEY', outpost_phases[-1][1])],
          outpost_mats, [((1, .6, -1.3), '3/4'), ((-1, .5, 1.3), 'OPPOSITE 3/4'),
                        ((0, 0, -1), 'FRONT -Z')], 'trading_outpost_lod.cmp / current installed source')
    views(OUT / 'outpost_door_motion.jpg', outpost_phases, outpost_mats,
          [((.15, .12, -1), 'DOCK BANK'), ((0, 0, -1), 'DOCK AXIS')],
          'Eight native sliding dock shutters / sampled keys', size=380,
          center=np.array([87, 0, -75]), radius=75)
    reference.texture_sheet(outpost_mats, OUT / 'outpost_materials.jpg',
                            'Trading outpost / actually used native diffuse textures',
                            {g['material'] for g in outpost})
    scale = max(layout.frame(scene)[1], layout.frame(outpost)[1])
    comparison = []
    for key in ('depot', 'outpost'):
        geometry, materials = loaded[key]
        center, _ = layout.frame(geometry)
        comparison.append((key.upper(), source.render(geometry, materials, center, scale,
                                                      (1, .5, -1.3), 600, 'texture')))
    layout.sheet(OUT / 'stations_same_scale.jpg', [comparison], 2,
                 'Depot and trading outpost / identical metres per pixel',
                 'Independent centers, identical projection scale / no design changes', size=600)
    if stations_only:
        save_sources(paths, records, 'sources_stations.json')
        print('Saved station comparison:', OUT, flush=True)
        return

    miner, miner_mats = loaded['miner']
    pod, pod_mats = loaded['container']
    combined_mats = dict(miner_mats)
    combined_mats.update(pod_mats)
    mounts = [h for h in records['miner']['hardpoints']
              if h['name'].startswith(('hpcargoa', 'hpcargob'))]
    assert len(mounts) == 28
    child = next(h for h in records['container']['hardpoints'] if h['name'] == 'hpconnect')
    child_rotation = np.array(child['orientation']).reshape(3, 3)
    child_position = np.array(child['position'])
    _, nodes = source.mesh.read_tree((source.DATA / SPECS['miner']['model']).read_bytes())
    flat = {p.lower(): n.blob for p, n in source.mesh.walk(nodes)}
    names = {source.mesh.string(blob).lower(): source.mesh.string(flat[p.rsplit('/', 1)[0] + '/object name']).lower()
             for p, blob in flat.items() if '/cmpnd/' in p and p.endswith('/file name')}
    transforms = audit.matrices(records['miner']['constructs'])
    loaded_miner = list(miner)
    for hp in mounts:
        parent_rotation, parent_position = transforms[names[hp['part']]]
        rotation = parent_rotation @ np.array(hp['orientation']).reshape(3, 3) @ child_rotation.T
        position = parent_rotation @ np.array(hp['position']) + parent_position - rotation @ child_position
        loaded_miner.extend(placed(pod, rotation, position))
    views(OUT / 'miner_container_layout.jpg', [('28 REAL CARGO MOUNTS', loaded_miner)], combined_mats,
          [((1, .45, 1.3), 'REAR 3/4'), ((0, -.2, 1), 'REAR +Z')],
          'mining_with_panels.cmp / native rawmats mounted through HpConnect', size=510)
    views(OUT / 'container_views.jpg', [('NATIVE RAWMATS', pod)], pod_mats,
          [((1, .6, -1.3), '3/4'), ((1, 0, 0), 'SIDE')], 'Actual cargo shell / scale reference')

    # These are the current delivery.ini trajectory points, not a new terminal design.
    config = next(v for k, v in source.sections(ROOT / 'tools/cargo_loading/delivery.ini')
                  if k == 'cargodeliverytest')
    hp = next(h for h in records['miner']['hardpoints'] if h['name'] == config['hardpoint'][0].lower())
    base = np.array(hp['position'])
    basis = np.array(hp['orientation']).reshape(3, 3)
    values = {key: np.array([float(v) for v in config[key][0].split(',')])
              for key in ('entry', 'mouth', 'finish', 'lift_offset', 'second_bay_offset')}
    angle = float(config['entry_yaw'][0]) * np.pi / 180
    rotation = basis @ np.array([[np.cos(angle), 0, np.sin(angle)], [0, 1, 0],
                                [-np.sin(angle), 0, np.cos(angle)]])
    cargo_phases = []
    lane_points = []
    for label, local in [('OUTSIDE', values['entry']), ('MOUTH', values['mouth']),
                         ('STOP', values['finish']), ('LIFT END', values['finish'] + values['lift_offset'])]:
        locations = [base + basis @ (local + offset)
                     for offset in (np.zeros(3), values['second_bay_offset'])]
        assembly = list(miner)
        for position in locations:
            assembly.extend(placed(pod, rotation, position))
        cargo_phases.append((label, assembly))
        lane_points.append(dict(phase=label, centers=[p.tolist() for p in locations]))
    views(OUT / 'miner_intake_phases.jpg', cargo_phases, combined_mats,
          [((0, -.12, 1), 'REAR NICHE'), ((.65, -.2, 1), 'REAR QUARTER')],
          'Current two-lane intake / geometric poses only', size=380,
          center=np.array([0, -15, 80]), radius=65)
    write(OUT / 'intake_reference.json', dict(config=config, hardpoint=hp, phases=lane_points,
          note='Geometric visualization only; lift passes through existing ceiling after collision is disabled.'))

    save_sources(paths, records, 'sources.json')
    print('Saved offline source study:', OUT, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--stations-only', action='store_true')
    main(parser.parse_args().stations_only)
