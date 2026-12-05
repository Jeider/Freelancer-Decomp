"""Accepted BF28 CMP07: pinned inputs and final native export data."""
import copy
import json
import shutil
from pathlib import Path
import numpy as np
import bw_freighter_bactrian_cmp_07 as prototype
import bw_elite_final as common

f = prototype.f
ROOT = Path(__file__).resolve().parents[2]
NAME = 'bw_pir_freighter'
OUT = ROOT / 'out/ship_design/bw_family/freighter' / NAME
SOURCE = OUT / 'source'
ASSETS = OUT / 'assets'
GAME = Path('D:/Games/FL_MOD')
PY = GAME / 'Assets/Pythonlancer'
MAT = prototype.native.MAT
ENV = GAME / 'DATA/fx/envmapbasic.mat'
SWITCHES = [0, 250, 750, 10000]
PARTS = {'port_wing': 'bw_port_wing_lod1', 'star_wing': 'bw_star_wing_lod1',
         'port_engine': 'bw_port_eng_lod1', 'star_engine': 'bw_star_eng_lod1', 'main_engine': 'main_engine'}
ANCHORS = {'port_wing': 'DpPort_wing', 'star_wing': 'DpStar_wing',
           'port_engine': 'DpPort_eng', 'star_engine': 'DpStar_eng', 'main_engine': 'DpMainEngine01'}
DM = 4217900081
EQ = prototype.u.D


def read(name):
    return json.loads((OUT / name).read_text('utf8'))


def dump(name, data):
    prototype.native.dump(OUT / name, data)


def tree(path):
    return f.mesh.read_tree(path.read_bytes())


def packed(groups):
    return [dict(g, corners=np.array(g['corners'], float)) for g in groups]


def points(groups):
    return np.concatenate([np.array(g['corners'])[..., :3].reshape(-1, 3) for g in groups])


def runtime(nodes):
    return common.runtime(nodes)


def hardpoints(nodes, pose=('Sc_extend wing', 0)):
    return common.hardpoints(nodes, pose)


def physical(owner):
    if owner == 'bw_port_wing2_lod1': return 'bw_port_wing_lod1'
    if owner == 'bw_star_wing2_lod1': return 'bw_star_wing_lod1'
    if owner not in PARTS.values(): return 'Root'
    return owner


def prepare():
    assert shutil.disk_usage(ROOT).free > 5 * 1024**3
    for path in (OUT, SOURCE, ASSETS): path.mkdir(parents=True, exist_ok=True)
    sources = {'user_review.cmp': prototype.OUT / 'bw_pir_freighter_review_open.cmp',
               'accepted_animated.cmp': prototype.OUT / 'bw_pir_freighter_animated.cmp',
               'original.cmp': GAME / 'DATA/ships/border_world/bw_freighter/bw_freighter.cmp',
               'original.sur': GAME / 'DATA/ships/border_world/bw_freighter/bw_freighter.sur'}
    protected = {str(p): f.digest(p) for p in [*sources.values(), MAT, ENV,
        prototype.OUT / 'geometry.json', prototype.OUT / 'bw_pir_freighter_bf28.blend', GAME / 'DATA/SHIPS/shiparch.ini']}
    if (OUT / 'source_manifest.json').exists():
        assert read('source_manifest.json')['protected'] == protected, 'Reconcile changed inputs'
    for name, src in sources.items():
        dst = SOURCE / name
        if dst.exists(): assert f.digest(dst) == f.digest(src)
        else: shutil.copyfile(src, dst)
    header, nodes = tree(SOURCE / 'accepted_animated.cmp')
    _, review = tree(SOURCE / 'user_review.cmp')
    hp = hardpoints(review, None)
    assert len(hp) == 59
    common.set_hardpoints(nodes, hp)
    (OUT / 'authoring_animated.cmp').write_bytes(f.mesh.write_tree(header, nodes))
    data = json.loads((prototype.OUT / 'geometry.json').read_text('utf8'))
    mats = f.audit.material_table([MAT, ENV])
    used = {g['material'] for o in data['objects'] for g in o['groups']} | {DM, EQ}
    images = {}; textures = OUT / 'textures'; textures.mkdir(exist_ok=True)
    for mid in sorted(used):
        mat = mats[mid]; row = {k: v for k, v in mat.items() if k != 'image'}
        if mat['image'] is not None:
            path = textures / (mat['texture'].rsplit('.', 1)[0] + '.png')
            mat['image'].save(path); row['image_path'] = str(path)
        images[str(mid)] = row
    dump('input.json', dict(objects=data['objects'], materials=images, hardpoints=hp,
         damage_material=DM, equipment_material=EQ))
    dump('source_manifest.json', dict(protected=protected, hp_authority=str(sources['user_review.cmp']),
         source_revision='CMP07', original_user_hardpoints=59, installation_authorized=True))
    dump('authoring_controls.json', prototype.old.controls.extract(OUT / 'authoring_animated.cmp'))
    print('PREPARED CMP07; 59 current HP; five damage groups', flush=True)


if __name__ == '__main__': prepare()
