import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/character_rounding'))
sys.path.insert(0, str(ROOT / 'tools/hatcher_hair'))
import contours as c

GROUND = 0.96956336
root = c.read_tree((c.GAME / 'DATA/CHARACTERS/BODIES/br_kaitlyn_body.dfm').read_bytes())[1][0]
records, _, _ = c.as_records(root)
p = np.array([r['p'] for r in records])
k = np.stack((p[:, 0], -p[:, 2], p[:, 1] + GROUND), axis=1)
print('kaitlyn z', round(float(k[:, 2].min()), 3), round(float(k[:, 2].max()), 3), 'x98', round(float(np.percentile(np.abs(k[:, 0]), 98)), 3))
for name, z0, z1 in (('chest', 1.15, 1.35), ('shoulder', 1.36, 1.48), ('hip', 0.85, 1.05)):
    sl = k[(k[:, 2] > z0) & (k[:, 2] < z1)]
    print(name, 'n', len(sl),
          'x90', round(float(np.percentile(np.abs(sl[:, 0]), 90)), 3) if len(sl) else None,
          'depth', round(float(np.percentile(sl[:, 1], 92) - np.percentile(sl[:, 1], 8)), 3) if len(sl) else None)
