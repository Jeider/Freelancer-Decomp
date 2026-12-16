"""Read the installed station and Depot in their rest poses. Offline Blender inputs."""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/procedural_ships'))
import archive_authoring_controls as controls
import full_ship_audit as audit
import style_audit as src

DATA = src.DATA
WORK = ROOT / 'out/stations/solar_plant/prototype_01'
CACHE = WORK / 'source'
PLANT = DATA / 'solar/misc/solar_plant_anim.cmp'
DEPOT = DATA / 'solar/dockable/depot_lod.cmp'
POD = DATA / 'equipment/models/commodities/crates_old/pod_hightech.3db'
SHIP = DATA / 'ships/liberty/li_freighter/li_freighter.cmp'


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert checksum(PLANT) == 'dfd43b3427b098779521df3a38c28105c95f12bc9af33205d5a8d330b8364592'
    assert checksum(PLANT.with_suffix('.sur')) == 'fbdc2ab0b48b6667a36802ef95a63fae6b672511117a631d7612ecaf99107ffe'
    CACHE.mkdir(parents=True, exist_ok=True)
    libraries = [DATA / f'solar/solar_mat_{name}.mat' for name in
                 ('dockable03', 'dockable02', 'dockable01', 'misc01', 'misc02')]
    libraries.extend([DATA / 'fx/envmapbasic.mat', DATA / 'ships/liberty/li_playerships.mat'])
    files = dict(plant=PLANT, depot=DEPOT, pod=POD, ship=SHIP)
    materials = src.material_table(libraries + list(files.values()))
    models = {}
    palette = {}
    for key, path in files.items():
        record, scene = audit.read_model(path, {'aliases': {}}, {})
        model = dict(groups=[], joints=record['constructs'], channels=record['channels'])
        models[key] = model
        if key in ('plant', 'depot'):
            model['hp'] = controls.extract(path)['hardpoints']
        for index, row in enumerate(scene):
            name = row['part'].split('.')[0]
            if key == 'depot' and name.startswith(('star_', 'door_star')):
                continue
            mid = row['material']
            if name == 'solar_poly_lod1':
                # Unbound helper triangle material. The pivot stays in the rig.
                assert len(row['corners']) == 2
                mid = scene[0]['material']
            mat = materials[mid]
            if mat['name'] not in palette:
                params = dict(crc=str(mid), texture=mat['texture'], kind=mat['kind'], colour=mat['colour'].tolist())
                if mat['image'] is not None:
                    params['image'] = mat['texture'].strip() + '.png'
                    mat['image'].save(CACHE / params['image'])
                else:
                    assert not mat['texture'], mat['name']
                palette[mat['name']] = params
            corners = row['corners'].copy()
            if key == 'plant' and name.startswith('solar'):
                rot, t = audit.matrices(record['constructs'])[name]
                corners[..., :3] = (corners[..., :3] - t) @ rot
                corners[..., 3:6] = corners[..., 3:6] @ rot
            model['groups'].append(dict(part=name, group=index, material=mat['name'], corners=corners.tolist()))
        print(key, len(model['groups']), sum(len(g['corners']) for g in model['groups']), record['bounds'])
    hashes = {str(f): checksum(f) for f in [*files.values(), *libraries, PLANT.with_suffix('.sur'), POD.with_suffix('.sur')]}
    result = dict(hashes=hashes, materials=palette, **models)
    (CACHE / 'input.json').write_text(json.dumps(result, ensure_ascii=False), encoding='utf8')
    print('Materials', len(palette))


if __name__ == '__main__':
    main()
