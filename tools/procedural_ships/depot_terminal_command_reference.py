"""Read-only native depot upper-node reference for a rear command tower."""
import hashlib
import json
from pathlib import Path

import numpy as np

import style_audit as source
import full_ship_audit as audit
import bw_family_audit as layout


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/analysis/depot_upper_node'


def main():
    path = source.DATA / 'solar/dockable/depot_lod.cmp'
    record, scene = audit.read_model(path, {'aliases': {}}, {})
    assert record['sha256'] == '6052657333c2823e2d420980a4d73ec7fbc5238cc0dcdb8ee64e2156fb2973fd'
    mats = source.material_table([path, source.DATA / 'solar/solar_mat_dockable02.mat',
                                 source.DATA / 'fx/envmapbasic.mat'])
    upper = []
    for group in scene:
        points = group['corners'][..., :3]
        keep = np.all((points[..., 1] > 20.) & (np.abs(points[..., 0]) < 30.) &
                      (np.abs(points[..., 2]) < 35.), axis=1)
        if keep.any():
            upper.append(dict(group, corners=group['corners'][keep].copy()))
    assert upper
    center, radius = layout.frame(upper)
    OUT.mkdir(parents=True, exist_ok=True)
    source.render(upper, mats, center, radius, (.8, .25, -1.3), 800, 'texture').save(OUT / 'native_upper_node.png')
    source.render(scene, mats, np.array([0., 47., -14.]), 42., (.8, .15, -1.3),
                  800, 'texture').save(OUT / 'native_upper_node_context.png')
    result = dict(source=str(path), source_sha256=record['sha256'],
                  bounds=layout.bounds(upper), selected_triangles=sum(len(g['corners']) for g in upper),
                  selection='all triangle vertices: Y > 20, abs(X) < 30, abs(Z) < 35',
                  note='Native geometry/UV/materials only; visual reference, not a new station mesh.')
    (OUT / 'source.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf8')
    assert hashlib.sha256(path.read_bytes()).hexdigest() == record['sha256']
    print(json.dumps(result))


if __name__ == '__main__':
    main()
