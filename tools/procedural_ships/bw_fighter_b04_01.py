"""Offline fighter shape study derived from the accepted BW elite upper assembly."""
import copy
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import bw_elite_final as elite

b = elite.proto.b
f = elite.f
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/ship_design/bw_family/fighter/prototypes/b04_01'
GEOMETRY = elite.PREVIOUS/'geometry.json'
SOURCE = elite.OUT/'bw_pir_elite_review_open.cmp'
NAME = 'bw_pir_fighter_b04_review_open.cmp'
LOWER_OWNERS = {'bw_port_wing02_lod1', 'bw_star_wing02_lod1',
                'bw_port_wingX02_lod1', 'bw_star_wingX02_lod1', 'bw_eng02_lod1'}
LOWER_ROOT = {'Detailed_native_profile_keel', 'Port_Lower_local_wing_land',
              'Starboard_Lower_local_wing_land', 'Square_pylon_Keel_port',
              'Square_pylon_Keel_star', 'Compact_lower_gondola_without_oversized_base'}
LOWER_HP = {'dpeng02', 'dpport_wing02', 'dpstar_wing02', 'hprunninglight08',
            'hpshield01', 'hpoldthruster01', 'hpcloak01'}


def finish_belly(data):
    """Expose the four existing shallow wells with complete mechanical charts.

    Geometry stays exactly as accepted: select whole smooth floor components,
    separated from their narrow walls by the real recess edge, not by centroid.
    """
    obj = next(o for o in data['objects'] if o['name'].startswith('Octagonal_upper'))
    rows = [(g['material'], np.array(t)) for g in obj['groups'] for t in g['corners']]
    edge = defaultdict(list)
    normals = []
    for i, (mid, t) in enumerate(rows):
        n = np.cross(t[1,:3]-t[0,:3], t[2,:3]-t[0,:3]); n /= np.linalg.norm(n)
        normals.append(n)
        if t[:,1].max() > -.30: continue
        keys = [tuple(v.round(5)) for v in t[:,:3]]
        for a,c in zip(keys,keys[1:]+keys[:1]): edge[tuple(sorted((a,c)))].append(i)
    adjacency = defaultdict(list)
    for ids in edge.values():
        if len(ids) == 2:
            a,c = ids
            if normals[a]@normals[c] > .8:
                adjacency[a].append(c); adjacency[c].append(a)
    seen = set(); floors = []
    for i in adjacency:
        if i in seen: continue
        todo = [i]; seen.add(i); ids = []
        while todo:
            j = todo.pop(); ids.append(j)
            for k in adjacency[j]:
                if k not in seen: seen.add(k); todo.append(k)
        ts = np.array([rows[j][1] for j in ids]); points = ts[:,:,:3]
        lo,hi = points.min((0,1)), points.max((0,1))
        if len(ids) > 15 and max(abs(lo[0]),abs(hi[0])) < 1.10 and hi[1] < -.40 and .43 < lo[2] < hi[2] < 4.90 and hi[2]-lo[2] > .75:
            floors.append((lo[2],ids,lo,hi))
    floors.sort(key=lambda item:item[0])
    assert len(floors) == 4, [(lo,hi,len(ids)) for _,ids,lo,hi in floors]
    dark = f.mesh.crc('pir_bw_panel_256D')
    bronze = f.mesh.crc('b04_review_bronze')
    wall_material = f.mesh.crc('engine_128')
    origins = [(.035,.118),(.035,.390),(.345,.118),(.035,.390)]
    floor_ids = set(); proof = []
    for index, (_,ids,lo,hi) in enumerate(floors):
        # Uniform UV scale keeps grilles/pipes proportional. Each bay has one
        # continuous atlas chart; select different complete mechanical motifs.
        for j in ids:
            mid,t = rows[j]
            q = t[:,[0,2]]-lo[[0,2]]
            if index in (1,3): q[:,0] = hi[0]-lo[0]-q[:,0]
            t[:,6:8] = np.array(origins[index])+q*.30
            rows[j] = (dark,t); floor_ids.add(j)
        proof.append(dict(bay=index+1, bounds=[lo,hi], triangles=len(ids),
            material='pir_bw_panel_256D', uv_origin=origins[index], uv_per_unit=.30))
    wall_count = 0
    for j,(mid,t) in enumerate(rows):
        if mid == wall_material and t[:,1].max() < -.30 and abs(t[:,0]).max() < 1.10:
            axis = 2 if abs(normals[j][0]) > .7 else 0
            t[:,6:8] = np.c_[.20+t[:,axis]*.30, .88+(t[:,1]+.91)*.25]
            rows[j] = (bronze,t); wall_count += 1
    groups = defaultdict(list)
    for mid,t in rows: groups[mid].append(t)
    obj['groups'] = [dict(material=mid,corners=ts) for mid,ts in groups.items()]
    return dict(object=obj['name'], existing_recesses=proof, plain_dark_wall_triangles=wall_count,
        geometry_and_normals_unchanged=True, new_protruding_geometry=False)


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def export(data):
    header, nodes = elite.tree(SOURCE)
    original_hp = elite.hardpoints(nodes)
    removed_hp = []
    compound = f.mesh.child(nodes[0], 'Cmpnd')
    parts = f.component_map(nodes)
    remove_files = {file for file, owner in parts.items() if owner in LOWER_OWNERS}
    nodes[0].children = [n for n in nodes[0].children if n.name not in remove_files]
    kept = []
    for entry in compound.children:
        if entry.name == 'Cons':
            for cons in entry.children:
                assert cons.name == 'Fix', 'Use the canonical static flight source'
                cons.blob = b''.join(cons.blob[i:i+176] for i in range(0, len(cons.blob), 176)
                    if f.mesh.string(cons.blob[i+64:i+128]) not in LOWER_OWNERS)
            kept.append(entry)
        elif f.mesh.string(f.mesh.child(entry, 'Object name').blob) not in LOWER_OWNERS:
            kept.append(entry)
    compound.children = kept
    for file in f.component_map(nodes):
        part = f.mesh.child(nodes[0], file)
        for folder in part.children:
            if folder.name.lower() != 'hardpoints':
                continue
            for kind in folder.children:
                kind.children = [hp for hp in kind.children if hp.name.lower() not in LOWER_HP]
    # Single-nozzle preview: the common glow belongs to the retained nozzle.
    hps = elite.hardpoints(nodes)
    hps['hpengineglow']['position'] = hps['hpengine01']['position'].copy()
    # Docking helper follows the new lowest hull surface. Equipment layout is
    # provisional; all retained visible equipment HPs remain byte-identical.
    hps['hpmount']['position'] = np.array([0., -.84, -.827])
    transforms, _ = f.audit.transforms(nodes, None)
    for file in f.component_map(nodes):
        part = f.mesh.child(nodes[0], file)
        r, t = transforms[file.lower()]
        for folder in part.children:
            if folder.name.lower() != 'hardpoints': continue
            for kind in folder.children:
                for hp in kind.children:
                    key = hp.name.lower()
                    if key in ('hpengineglow', 'hpmount'):
                        f.mesh.child(hp, 'Position').blob = np.linalg.solve(r, hps[key]['position']-t).astype('<f4').tobytes()
    world = {}
    for obj in data['objects']:
        for group in obj['groups']:
            world.setdefault(obj['owner'], []).append(dict(group, corners=np.array(group['corners'])))
    world = {k: f.merge(gs) for k, gs in world.items()}
    result = b.export(header, nodes, world, None, OUT/NAME)
    _, decoded = elite.tree(OUT/NAME)
    final_hp = elite.hardpoints(decoded)
    for key, hp in final_hp.items():
        if key not in ('hpengineglow', 'hpmount'):
            assert hp['leaves'] == original_hp[key]['leaves'], key
            assert np.max(abs(hp['position']-original_hp[key]['position'])) < 1e-6, key
    removed_hp = sorted(h['name'] for key, h in original_hp.items() if key not in final_hp)
    data['hardpoints'] = {key: {k: v for k,v in hp.items() if k != 'leaves'} for key,hp in final_hp.items()}
    return result, dict(retained=len(final_hp), removed=removed_hp,
        provisional_changes=['HpEngineGlow at the single exhaust', 'HpMount under the new belly'],
        other_retained_HP_leaves_exact=True)


def main():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT/'manifest.json').exists():
        old = read(OUT/'manifest.json')
        if (OUT/NAME).exists():
            assert f.digest(OUT/NAME) == old['export']['sha256'], 'Preserve manual prototype HP edits first'
    baseline = read(GEOMETRY)
    data = copy.deepcopy(baseline)
    removed = [o for o in data['objects'] if o['owner'] in LOWER_OWNERS or o['name'] in LOWER_ROOT]
    data['objects'] = [o for o in data['objects'] if o not in removed]
    belly = finish_belly(data)
    data['motion'] = {}
    data['sources'] = {str(GEOMETRY): f.digest(GEOMETRY), str(SOURCE): f.digest(SOURCE),
                       str(elite.MAT): f.digest(elite.MAT), str(elite.ENV): f.digest(elite.ENV)}
    used = {g['material'] for o in data['objects'] for g in o['groups']}
    mats = f.audit.material_table([elite.MAT, elite.ENV])
    assert all(mid in mats for mid in used), used-set(mats)
    data['materials'] = {str(mid): data['materials'][str(mid)] for mid in used}
    for mid in used:
        assert 'metal' not in mats[mid]['name'].lower() and 'metal' not in mats[mid]['texture'].lower()
    result, hp = export(data)
    b.dump(OUT/'geometry.json', data)
    points = np.concatenate([np.array(g['corners'])[:,:,:3].reshape(-1,3)
                             for o in data['objects'] for g in o['groups']])
    report = dict(stage='offline LOD0 shape prototype', source_geometry=str(GEOMETRY),
        source_cmp=str(SOURCE), sources=data['sources'],
        removed_objects=[o['name'] for o in removed],
        preserved_objects=[o['name'] for o in data['objects'] if o['name'] != belly['object']],
        upper_geometry_and_uv_exact=True, belly_material_changes=belly, lower_appendage_removed=True,
        retained_existing_belly_recesses=True, bounds=[points.min(0), points.max(0)],
        triangles=len(points)//3, export=result, hardpoints=hp,
        external_materials=[str(elite.MAT),str(elite.ENV)],
        new_material_libraries=False, live_DATA_written=False, game_launched=False)
    b.dump(OUT/'manifest.json', report)
    print('FIGHTER PROTOTYPE', report['triangles'], 'triangles;', len(removed), 'lower objects removed;',
          len(data['objects']), 'retained objects;', hp['retained'], 'HP', flush=True)


if __name__ == '__main__':
    main()
