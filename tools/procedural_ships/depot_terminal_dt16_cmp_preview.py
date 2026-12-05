"""Review the decoded DT16 CMP and its twelve actual native receiver points."""
import hashlib
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure, configure_cycles_gpu
configure('ship_design')
import bpy
from mathutils import Vector
import depot_terminal_dt16_blender as native

ROOT = HERE.parents[1]
OUT = ROOT / 'out/ship_design/depot_terminal/prototypes/dt16_cmp_01'


def render(scene, name, direction, center, width):
    native.aim(scene, direction, center, width)
    scene.render.filepath = str(OUT / (name + '.png'))
    bpy.ops.render.render(write_still=True)


def main():
    assert shutil.disk_usage(ROOT).free > 3 * 1024**3
    manifest = json.loads((OUT / 'manifest.json').read_text('utf8'))
    source = Path(manifest['source']['working_blend'])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == manifest['source']['working_blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    configure('ship_design')
    scene = bpy.context.scene
    for mat in bpy.data.materials:
        if 'native_material_crc' in mat:
            native.NATIVE[int(mat['native_material_crc'])] = mat
    for obj in list(scene.objects):
        if obj.type in ('MESH', 'EMPTY'):
            bpy.data.objects.remove(obj, do_unlink=True)
    groups = defaultdict(list)
    for group in json.loads((OUT / 'readback_geometry.json').read_text('utf8'))['groups']:
        groups[group['part']].append(group)
    for name, meshes in groups.items():
        native.native_mesh(name, meshes)
    gpu = configure_cycles_gpu(scene)
    scene.cycles.samples = 32
    scene.render.resolution_x = 1500
    scene.render.resolution_y = 1200
    render(scene, 'cmp_front', (-1, .7, 1.6), (0, -2, 0), 245)
    render(scene, 'cmp_rear', (1, -.4, -1.6), (0, -8, 0), 245)
    receivers = json.loads((OUT / 'receiver_hardpoints.json').read_text('utf8'))['receivers']
    marker = native.material('Review only receiver marker', (.05, .6, .9))
    shader = marker.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Emission Color'].default_value = (.05, .6, .9, 1)
    shader.inputs['Emission Strength'].default_value = 1
    for receiver in receivers:
        center = Vector(receiver['center'])
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=.8,
            location=native.C @ center)
        bpy.context.object.data.materials.append(marker)
        bpy.context.object.name = 'Review only | ' + receiver['name']
        text = bpy.data.curves.new(receiver['name'], 'FONT')
        text.body = f"{receiver['number']:02d}"
        text.align_x = 'CENTER'
        text.size = 4
        text.materials.append(marker)
        label = bpy.data.objects.new(receiver['name'], text)
        scene.collection.objects.link(label)
        label.location = native.C @ (center + Vector((5, 1, 0)))
    render(scene, 'receivers_top', (0, 1, .00001), (0, 0, 0), 196)
    result = dict(cmp_sha256=manifest['cmp_sha256'], working_source_unchanged=True,
        gpu=gpu, geometry='Decoded native CMP, world-space rest transforms',
        views=['cmp_front.png', 'cmp_rear.png', 'receivers_top.png'],
        markers='Review only: 12 bottom centers, not geometry embedded in CMP')
    assert hashlib.sha256(source.read_bytes()).hexdigest() == manifest['source']['working_blend_sha256']
    (OUT / 'preview_check.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
