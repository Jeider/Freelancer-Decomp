"""Compare scaled Higa bulk to the Kaitlyn body. No writes."""
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools/character_rounding'))
sys.path.insert(0, str(ROOT / 'tools/hatcher_hair'))
from blender_workspace import configure
import contours as c

configure('character_rounding')
GROUND = 0.96956336

def kaitlyn():
    root = c.read_tree((c.GAME / 'DATA/CHARACTERS/BODIES/br_kaitlyn_body.dfm').read_bytes())[1][0]
    records, _, _ = c.as_records(root)
    p = np.array([r['p'] for r in records])
    bl = np.stack((p[:, 0], -p[:, 2], p[:, 1] + GROUND), axis=1)
    return bl

k = kaitlyn()
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'out/character_rounding/higa/scaled/higa_scaled.blend'))
configure('character_rounding')
body = bpy.data.objects['Higa scaled to Kaitlyn']
h = np.array([v.co[:] for v in body.data.vertices])

def band(pts, z0, z1, x0=0.0):
    m = (pts[:, 2] > z0) & (pts[:, 2] < z1) & (np.abs(pts[:, 0]) > x0)
    sl = pts[m]
    if len(sl) < 20:
        return None
    return dict(n=len(sl), x=round(float(np.percentile(np.abs(sl[:, 0]), 90)), 3),
                depth=round(float(np.percentile(sl[:, 1], 90) - np.percentile(sl[:, 1], 10)), 3),
                y=round(float(np.median(sl[:, 1])), 3))

print('kaitlyn z', round(float(k[:, 2].min()), 3), round(float(k[:, 2].max()), 3), 'x90', round(float(np.percentile(np.abs(k[:, 0]), 98)), 3))
print('higa z', round(float(h[:, 2].min()), 3), round(float(h[:, 2].max()), 3), 'x90', round(float(np.percentile(np.abs(h[:, 0]), 98)), 3))
for name, z0, z1 in (('chest', 1.15, 1.35), ('shoulder', 1.35, 1.50), ('hip', 0.85, 1.05)):
    print(name, 'kaitlyn', band(k, z0, z1), 'higa', band(h, z0, z1, 0.02))
