"""Editable A/B/C/D working clones; keep native controls and shared collision."""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure
configure('ship_design')
import bpy
import numpy as np
from depot_terminal_dock_blender import export
from depot_terminal_outer_sur_blender import sha, scene_signatures, action_signatures

OUT = HERE.parents[1] / 'out/ship_design/depot_terminal/variants'
NUMS = {135985979, 4068125644}


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def main():
    family = json.loads((OUT/'variants.json').read_text('utf8'))
    baseline = family['source_blend']
    original = Path(baseline['working_blend'])
    assert sha(original) == baseline['working_blend_sha256']
    assert shutil.disk_usage(OUT).free > 3*1024**3
    for row in family['variants']:
        letter, code = row['letter'], row['code']
        folder = OUT/letter.lower()
        manifest = json.loads((folder/'manifest.json').read_text('utf8'))
        bpy.ops.wm.open_mainfile(filepath=str(original), load_ui=False, use_scripts=False)
        configure('ship_design')
        scene_names = sorted(s.name for s in bpy.data.scenes)
        action_names = sorted(a.name for a in bpy.data.actions)
        actions = action_signatures(action_names)
        fixed_names = [name for name in scene_names if not name.startswith('DT16 LOD')]
        fixed = scene_signatures(fixed_names)
        scenes = sorted([s for s in bpy.data.scenes if s.name.startswith('DT16 LOD')], key=lambda s:s.name)
        changed = []
        visited = set()
        for scene in scenes:
            bpy.context.window.scene = scene
            scene.frame_set(1)
            for obj in scene.objects:
                owner = obj.get('Native semantic owner', '')
                if obj.type != 'MESH' or not obj.get('assembly') or not owner.startswith('dock_') or obj in visited:
                    continue
                visited.add(obj)
                obj.data = obj.data.copy()
                obj.data.name = code + ' | ' + obj.data.name
                layer = obj.data.uv_layers.active.data
                old_column = 0 if owner.startswith('dock_front_') else 1
                count = 0
                for face in obj.data.polygons:
                    if int(obj.data.materials[face.material_index]['native_material_crc']) not in NUMS:
                        continue
                    for li in face.loop_indices:
                        uv = layer[li].uv
                        u = uv.x-old_column*.25
                        if .025 < u < .24 and .76 < 1-uv.y < .98:
                            uv.x += (ord(letter)-ord('A')-old_column)*.25
                            uv.y += .75
                            count += 1
                assert count > 0, (scene.name, obj.name)
                obj['Terminal variant'] = letter
                obj['Dock marking'] = 'Native STANUMS top row, '+letter+' on both entrances'
                changed.append(dict(scene=scene.name, object=obj.name, loops=count))
            scene['Current offline CMP'] = manifest['cmp']
            scene['Current offline CMP SHA256'] = manifest['cmp_sha256']
            scene['Current offline SUR'] = family['shared_sur']
            scene['Terminal variant'] = letter
        assert len(changed) == 16
        # Match every edited door chart to the serialized CMP at all four LODs.
        expected = json.loads((folder/'dock_readback.json').read_text('utf8'))
        from mathutils.kdtree import KDTree
        for level, scene in enumerate(scenes):
            bpy.context.window.scene = scene
            scene.frame_set(1)
            actual = export(scene)
            for group in expected[str(level)]:
                points = np.array([c for obj in actual['objects'] if obj['owner'] == group['part']
                    for g in obj['groups'] if g['material'] == group['material'] for tri in g['corners'] for c in tri])
                corners = np.array(group['corners']).reshape(-1, 8)
                assert len(points) == len(corners)
                tree = KDTree(len(points))
                for index, value in enumerate(points):
                    tree.insert(value[:3], index)
                tree.balance()
                for corner in corners:
                    nearby = tree.find_range(corner[:3], .00015)
                    assert any(np.max(abs(points[index,6:8]-corner[6:8])) < 2e-7 for _,index,_ in nearby), (letter,level,group['part'])
        assert fixed == scene_signatures(fixed_names), 'Shared collision/HUD changed'
        assert actions == action_signatures(action_names), 'Animation changed'
        for label, file in [('NATIVE_authoring_controls.json', 'authoring_controls.json'),
                            ('NATIVE_LOD_manifest.json', 'manifest.json'),
                            ('NATIVE_variant_check.json', 'variant_check.json')]:
            block = bpy.data.texts.get(label) or bpy.data.texts.new(label)
            block.clear()
            block.write((folder/file).read_text('utf8'))
        saved = scene_signatures(scene_names)
        bpy.context.window.scene = scenes[0]
        target = folder/(code+'.blend')
        bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
        bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)
        configure('ship_design')
        assert saved == scene_signatures(scene_names), 'Save/reopen changed a scene'
        assert actions == action_signatures(action_names)
        assert all(im.packed_file for im in bpy.data.images if im.source == 'FILE')
        report = dict(working_blend=str(target), working_blend_sha256=sha(target),
            source=str(original), source_sha256=sha(original), reopened=True,
            packed_textures=True, all_four_lod_door_uvs_match_cmp=True,
            unchanged_collision_and_hud=True, unchanged_animation=True, edited_objects=changed,
            scene_signatures=saved, cmp_sha256=manifest['cmp_sha256'],
            sur_sha256=family['sur_sha256'], archive_created=False)
        write(folder/'source_check.json', report)
        manifest['source'] = report
        write(folder/'manifest.json', manifest)
        print('Saved and reopened '+code+'; door UVs match native CMP; collision, HUD and animations preserved.', flush=True)


if __name__ == '__main__':
    main()
