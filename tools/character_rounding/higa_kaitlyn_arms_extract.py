"""Extract Kaitlyn arms, stopping below her own shoulder cap."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/character_rounding'))
sys.path.insert(0, str(ROOT / 'tools/hatcher_hair'))
import contours as c
from hands import skeleton

OUT = ROOT / 'out/character_rounding/higa/kaitlyn_arms'
GROUND = 0.96956336
ARM = {'LUpArm', 'LLowArm', 'LHand', 'RUpArm', 'RLowArm', 'RHand'}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    root = c.read_tree((c.GAME / 'DATA/CHARACTERS/BODIES/br_kaitlyn_body.dfm').read_bytes())[1][0]
    bones = skeleton(root)
    names = [b['name'] for b in bones]
    records, groups, face_sets = c.as_records(root)
    weights = np.zeros((len(records), len(names)), np.float32)
    arm_w = np.zeros(len(records))
    for i, record in enumerate(records):
        for key, value in record['skin'].items():
            weights[i, int(key)] = value
            if names[int(key)] in ARM:
                arm_w[i] += value
    points = np.array([r['p'] for r in records])
    arm_vert = (arm_w > 0.55) & ~((points[:, 1] > 0.40) & (np.abs(points[:, 0]) < 0.18))
    kept = []
    for faces in face_sets:
        for face in faces:
            if sum(bool(arm_vert[i]) for i in face) >= 2 and all(points[i, 1] > -0.08 for i in face):
                kept.append(face)
    used = sorted({i for face in kept for i in face})
    mapping = {old: new for new, old in enumerate(used)}
    bl = np.stack((points[used, 0], -points[used, 2], points[used, 1] + GROUND), axis=1).astype(np.float32)
    faces = np.array([[mapping[i] for i in face] for face in kept], np.int32)
    np.savez_compressed(OUT / 'arms.npz', points=bl, weights=weights[used], faces=faces, bone_names=np.array(names))
    print('verts', len(used), 'faces', len(faces), 'z', round(float(bl[:, 2].min()), 3), round(float(bl[:, 2].max()), 3), 'x', round(float(np.abs(bl[:, 0]).max()), 3))


if __name__ == '__main__':
    main()
