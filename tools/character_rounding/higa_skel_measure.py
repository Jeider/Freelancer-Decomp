"""Print neck and limb landmarks of the oriented Meshy mesh. No writes."""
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
ART = Path('D:/work/MESHY/higa1')


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    configure('character_rounding')
    bpy.ops.import_scene.fbx(filepath=str(next(ART.glob('*.fbx'))))
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    oriented, _ = higa_rig.orient(body)
    pts = oriented
    arm_z = float(np.median(pts[np.abs(pts[:, 0]) > 0.55, 2]))
    print('height', round(float(pts[:, 2].max()), 3), 'arm_z', round(arm_z, 3))
    print('central column')
    for z0 in np.linspace(arm_z - 0.08, arm_z + 0.42, 26):
        sl = pts[(np.abs(pts[:, 2] - z0) < 0.015) & (np.abs(pts[:, 0]) < 0.07)]
        if len(sl) < 8:
            print(round(float(z0), 3), 'empty')
            continue
        print(round(float(z0), 3), 'n', len(sl),
              'x90', round(float(np.percentile(np.abs(sl[:, 0]), 90)), 3),
              'y', np.round(np.percentile(sl[:, 1], [10, 50, 90]), 3))
    wing = pts[(np.abs(pts[:, 0]) > 0.12) & (np.abs(pts[:, 0]) < 0.32) & (np.abs(pts[:, 2] - arm_z) < 0.12)]
    print('pauldron z', np.round(np.percentile(wing[:, 2], [10, 50, 90, 98]), 3), 'n', len(wing))
    arm = pts[np.abs(pts[:, 0]) > 0.30]
    print('arm z', np.round(np.percentile(arm[:, 2], [10, 50, 90]), 3), 'x', round(float(np.abs(arm[:, 0]).max()), 3))
    # leg merge
    for z0 in np.linspace(0.7, 1.15, 16):
        sl = pts[np.abs(pts[:, 2] - z0) < 0.02]
        left = sl[sl[:, 0] < -0.04]
        right = sl[sl[:, 0] > 0.04]
        gap = None
        if len(left) and len(right):
            gap = round(float(right[:, 0].min() - left[:, 0].max()), 3)
        print('leg', round(float(z0), 3), 'gap', gap, 'n', len(sl))


if __name__ == '__main__':
    main()
