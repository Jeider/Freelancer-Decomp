"""Render unchanged native lower-outpost geometry for the DT06 concept update."""
import hashlib
import json
from pathlib import Path

import numpy as np

import style_audit as source
import full_ship_audit as audit
import bw_family_audit as layout


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/analysis/outpost_lower_node'


def main():
    path = source.DATA / 'solar/dockable/trading_outpost_lod.cmp'
    record, scene = audit.read_model(path, {'aliases': {}}, {})
    assert record['sha256'] == '2a1c6b4d114566735ed507fcc05779ba45a6fb64706633548825059f76fbc6a4'
    mats = source.material_table([path, source.DATA / 'solar/solar_mat_dockable02.mat',
                                 source.DATA / 'fx/envmapbasic.mat'])
    lower = []
    for group in scene:
        points = group['corners'][..., :3]
        keep = np.all((points[..., 1] < -38.) & (np.abs(points[..., 0]) < 70.) &
                      (np.abs(points[..., 2]) < 60.), axis=1)
        if keep.any():
            lower.append(dict(group, corners=group['corners'][keep].copy()))
    assert lower
    center, radius = layout.frame(lower)
    OUT.mkdir(parents=True, exist_ok=True)
    source.render(lower, mats, center, radius, (.65, -.10, -1.3), 900, 'texture').save(OUT / 'native_lower_node.png')
    source.render(scene, mats, center, radius * 1.15, (.65, -.15, -1.3), 900, 'texture').save(OUT / 'native_lower_node_context.png')
    result = dict(source=str(path), source_sha256=record['sha256'],
                  bounds=layout.bounds(lower), selected_triangles=sum(len(g['corners']) for g in lower),
                  selection='all triangle vertices: Y < -38, abs(X) < 70, abs(Z) < 60',
                  note='Native geometry/UV/materials, offline reference render; not an edited concept or new model.')
    (OUT / 'source.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf8')
    assert hashlib.sha256(path.read_bytes()).hexdigest() == record['sha256']
    print(json.dumps(result))


if __name__ == '__main__':
    main()
