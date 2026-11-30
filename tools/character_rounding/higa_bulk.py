import sys
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from blender_workspace import configure

configure('character_rounding')
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'out/character_rounding/higa/scaled/higa_scaled.blend'))
configure('character_rounding')
h = np.array([v.co[:] for v in bpy.data.objects['Higa scaled to Kaitlyn'].data.vertices])
print('higa z', round(float(h[:, 2].min()), 3), round(float(h[:, 2].max()), 3))
for name, z0, z1 in (('chest', 1.15, 1.35), ('shoulder', 1.36, 1.48), ('hip', 0.85, 1.05), ('head', 1.55, 1.76)):
    sl = h[(h[:, 2] > z0) & (h[:, 2] < z1) & (np.abs(h[:, 0]) < 0.45)]
    if len(sl) < 30:
        print(name, 'empty')
        continue
    print(name, 'n', len(sl),
          'x90', round(float(np.percentile(np.abs(sl[:, 0]), 90)), 3),
          'depth', round(float(np.percentile(sl[:, 1], 92) - np.percentile(sl[:, 1], 8)), 3))
