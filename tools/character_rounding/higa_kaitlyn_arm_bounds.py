"""Measure Kaitlyn arms and Higa pauldrons. No file writes."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/character_rounding'))
sys.path.insert(0, str(ROOT / 'tools/hatcher_hair'))
import contours as c
from hands import skeleton

GROUND = 0.96956336
path = c.GAME / 'DATA/CHARACTERS/BODIES/br_kaitlyn_body.dfm'
root = c.read_tree(path.read_bytes())[1][0]
records, groups, faces = c.as_records(root)
pts = np.array([r['p'] for r in records])
print('kaitlyn records', len(pts), 'y', np.round(pts[:, 1].min(), 3), np.round(pts[:, 1].max(), 3), 'x', np.round(pts[:, 0].min(), 3), np.round(pts[:, 0].max(), 3))
bones = {b['name']: b for b in skeleton(root)}
for name in ('RUpArm', 'RLowArm', 'RHand', 'LUpArm', 'Body_Neck', 'RCollarBone'):
    packed = np.array(bones[name]['native_bind'])
    inv = np.eye(4)
    inv[:3, :3] = packed[:9].reshape(3, 3)
    inv[:3, 3] = packed[9:]
    print(name, np.round(np.linalg.inv(inv)[:3, 3], 3))
# shoulder region
band = (pts[:, 1] > 0.35) & (pts[:, 1] < 0.55) & (np.abs(pts[:, 0]) > 0.08)
print('shoulder band', int(band.sum()), 'x', np.round(np.percentile(np.abs(pts[band, 0]), [50, 90, 98]), 3), 'z', np.round(np.percentile(pts[band, 2], [10, 50, 90]), 3))
arm = (np.abs(pts[:, 0]) > 0.14) & (pts[:, 1] < 0.50) & (pts[:, 1] > -0.05)
print('arm-ish', int(arm.sum()), 'y', np.round(pts[arm, 1].min(), 3), np.round(pts[arm, 1].max(), 3))
