"""Separate the pauldron from the T-pose arm and compare it to the Kaitlyn arm root."""
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools/character_rounding'))
from blender_workspace import configure
import higa_rig

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/scaled/higa_scaled.blend'
ARMS = ROOT / 'out/character_rounding/higa/kaitlyn_arms/arms.npz'


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    body = bpy.data.objects['Higa scaled to Kaitlyn']
    pts = np.array([v.co[:] for v in body.data.vertices])
    skeleton, joints = higa_rig.load_skeleton()
    z = pts[:, 2]
    ax = np.abs(pts[:, 0])
    print('shoulder slices, x bins')
    band = (z > 1.25) & (z < 1.55)
    for lo, hi in ((0.05, 0.15), (0.15, 0.25), (0.25, 0.35), (0.35, 0.50), (0.50, 0.70), (0.70, 0.90)):
        sl = band & (ax >= lo) & (ax < hi)
        if sl.sum() < 20:
            print(lo, hi, 0)
            continue
        print(lo, hi, int(sl.sum()),
              'y', np.round(np.percentile(pts[sl, 1], [10, 50, 90]), 3),
              'z', np.round(np.percentile(pts[sl, 2], [10, 50, 90]), 3))
    data = np.load(ARMS)
    arms = data['points']
    print('kaitlyn arm root ring')
    for sign in (1.0, -1.0):
        side = arms[np.sign(arms[:, 0]) == sign]
        root = side[np.linalg.norm(side - np.array([sign * 0.16, -0.016, 1.396]), axis=1) < 0.08]
        print(int(sign), 'n', len(root), 'mean', np.round(root.mean(0), 3) if len(root) else None,
              'x', None if len(root) == 0 else np.round(np.percentile(np.abs(root[:, 0]), [10, 90]), 3),
              'z', None if len(root) == 0 else np.round(np.percentile(root[:, 2], [10, 90]), 3))
    print('joints', {n: np.round(joints[n], 3) for n in ('RThigh', 'LowerTorso', 'UpperTorso', 'RUpArm', 'Body_Neck', 'Body_Head', 'RFoot')})


if __name__ == '__main__':
    main()
