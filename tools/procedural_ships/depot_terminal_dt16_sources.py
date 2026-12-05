"""Pin native DT16 construction donors and the unscaled cargo. Offline only."""
import json
import hashlib
import shutil
from pathlib import Path
import numpy as np
import style_audit as source
import full_ship_audit as audit
from depot_terminal_audit import placed
from bw_family_audit import bounds

ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT / 'out/ship_design/depot_terminal'
OUT = TOPIC / 'prototypes/dt16_01'


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2,
        default=lambda x: x.tolist() if isinstance(x, np.ndarray) else float(x))+'\n', encoding='utf8')


def select(scene, predicate):
    result = []
    for group in scene:
        keep = predicate(group['corners'][..., :3])
        if keep.any():
            result.append(dict(group, corners=group['corners'][keep].copy()))
    return result


def main():
    assert shutil.disk_usage(ROOT).free > 8 * 1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'textures').mkdir(exist_ok=True)
    sources, loaded, materials = {}, {}, {}
    paths = dict(depot='solar/dockable/depot_lod.cmp',
        outpost='solar/dockable/trading_outpost_lod.cmp',
        cargo='equipment/models/commodities/crates_old/pod_rawmats.3db')
    for name, relative in paths.items():
        path = source.DATA / relative
        record, groups = audit.read_model(path, {'aliases': {}}, {})
        old = json.loads((TOPIC / 'analysis' / (('container' if name == 'cargo' else name)+'_audit.json')).read_text('utf8'))
        assert record['sha256'] == old['sha256'], 'Donor changed: '+name
        sources[name] = dict(path=str(path), sha256=record['sha256'])
        loaded[name] = groups
        mats = source.material_table([source.DATA/'solar/solar_mat_dockable02.mat',
            source.DATA/'fx/envmapbasic.mat', path])
        materials.update(mats)
    lower = select(loaded['outpost'], lambda p: np.all((p[..., 1] < -38) &
        (np.abs(p[..., 0]) < 70) & (np.abs(p[..., 2]) < 60), axis=1))
    assert sum(len(g['corners']) for g in lower) == 1012
    upper = select(loaded['outpost'], lambda p: np.all((p[..., 1] > 50) &
        (np.abs(p[..., 0]) < 65) & (np.abs(p[..., 2]) < 60), axis=1))
    # The depot outer circular sleeve, excluding the moving door panels and dock throat.
    root = [g for g in loaded['depot'] if g['part'].startswith('depot_lod')]
    ring = select(root, lambda p: np.all((p[..., 0] > 71) & (np.abs(p[..., 1]) < 35), axis=1))
    donors = dict(lower=lower, tower=upper, front_ring=ring, cargo=loaded['cargo'])
    used = {g['material'] for groups in donors.values() for g in groups}
    mats = {}
    for mid in sorted(used):
        mat = materials[mid]
        image_path = None
        if mat['image'] is not None:
            image_path = OUT/'textures'/(mat['texture'].strip()+'.png')
            mat['image'].save(image_path)
        mats[str(mid)] = dict(name=mat['name'], texture=mat['texture'], colour=mat['colour'],
            image=str(image_path) if image_path else None)
    plan = json.loads((TOPIC/'analysis/dt16_assembly/dimensions.json').read_text('utf8'))
    checks = {name: dict(triangles=sum(len(g['corners']) for g in groups), bounds=bounds(groups))
              for name, groups in donors.items()}
    write(OUT/'native_input.json', dict(sources=sources, donors=donors, materials=mats, plan=plan,
        native_checks=checks, latest_user_instructions=[
            'Use depot_lod and trading_outpost_lod as the visual basis.',
            'Lower module is an exact geometry/UV copy from trading_outpost_lod; only uniform assembly scale and position.',
            'Unscaled actual cargo defines the mounting places and ge_miner-like transfer mechanism.']))
    print(json.dumps(checks, indent=2))


if __name__ == '__main__':
    main()
