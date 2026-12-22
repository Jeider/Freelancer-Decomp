"""Editable Root/Fixed controls, one scene per offline CMP. Run through blender_workspace."""
import hashlib
import json
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Matrix, Vector
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hp_modules import OUT, MODULES, child, read_tree, root_fixed

BLEND = OUT / 'HpModule.blend'
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def main():
    if BLEND.exists():
        raise FileExistsError(BLEND)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('ship_design')
    manifest = json.loads((OUT / 'manifest.json').read_text(encoding='utf8'))
    expected = {}
    for i, (name, record) in enumerate(manifest['files'].items()):
        path = OUT / name
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == record['sha256']
        scene = bpy.context.scene if i == 0 else bpy.data.scenes.new(path.stem)
        scene.name = path.stem
        scene['native_cmp'] = str(path)
        scene['cmp_sha256'] = record['sha256']
        scene['nicknames'] = ', '.join(record['nicknames'])
        guides = bpy.data.collections.new('Root Fixed · ' + path.stem)
        scene.collection.children.link(guides)
        guides.hide_select = True
        fixed = root_fixed(read_tree(raw)[1][0])
        for hp in fixed.children:
            pos = struct.unpack('<3f', child(hp, 'Position').blob)
            rot = struct.unpack('<9f', child(hp, 'Orientation').blob)
            obj = bpy.data.objects.new(hp.name + ' @ ' + path.stem, None)
            obj['native_name'] = hp.name
            obj['native_kind'] = 'Fixed'
            obj['owner'] = 'Root'
            obj.location = C @ Vector(pos)
            obj.rotation_euler = (C @ Matrix((rot[:3], rot[3:6], rot[6:])) @ C.transposed()).to_euler()
            if hp.name in MODULES:
                scene.collection.objects.link(obj)
                obj.empty_display_type = 'SPHERE'
                obj.empty_display_size = 0.3 * (1 + MODULES.index(hp.name))
                obj.show_in_front = True
            else:
                guides.objects.link(obj)
                obj.empty_display_type = 'ARROWS'
                obj.empty_display_size = 0.2
        expected[scene.name] = (len(fixed.children), record['sha256'])

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND), load_ui=False)
    assert len(bpy.data.scenes) == len(expected)
    for scene in bpy.data.scenes:
        assert expected[scene.name] == (len(scene.objects), scene['cmp_sha256'])
        assert sorted(o['native_name'] for o in scene.collection.objects) == list(MODULES)
        for obj in scene.collection.objects:
            assert obj['owner'] == 'Root' and obj['native_kind'] == 'Fixed'
            assert obj.matrix_basis == Matrix.Identity(4)
    print('Reopened', BLEND, len(expected), 'scenes,', sum(n for n, digest in expected.values()), 'mounts')


if __name__ == '__main__':
    main()
