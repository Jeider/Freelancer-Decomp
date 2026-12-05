"""Matched GPU views of all four levels read back from the offline CMP."""
import json
import sys
from collections import defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
import bpy
from mathutils import Vector
from depot_terminal_dock_blender import C,native

OUT=HERE.parents[1]/'out/ship_design/depot_terminal/prototypes/dt16_lod_01'


def main():
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'depot_terminal_lods.blend'),load_ui=False,use_scripts=False);configure('ship_design')
    scene=bpy.context.scene
    for mat in bpy.data.materials:
        if mat.get('native_material_crc'):native.NATIVE[int(mat['native_material_crc'])]=mat
    for obj in list(scene.objects):
        if obj.type in ('MESH','EMPTY'):bpy.data.objects.remove(obj,do_unlink=True)
    gpu=configure_cycles_gpu(scene)
    scene.cycles.samples=24;scene.render.resolution_x=1200;scene.render.resolution_y=1000
    scene.render.resolution_percentage=100;scene.render.film_transparent=False
    for mat in native.NATIVE.values():
        if '2side' in mat.name.lower():continue
        nodes=mat.node_tree.nodes;links=mat.node_tree.links
        output=next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
        shader=output.inputs['Surface'].links[0].from_socket
        geometry=nodes.new('ShaderNodeNewGeometry');mix=nodes.new('ShaderNodeMixShader')
        transparent=nodes.new('ShaderNodeBsdfTransparent')
        links.new(geometry.outputs['Backfacing'],mix.inputs[0]);links.new(shader,mix.inputs[1])
        links.new(transparent.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],output.inputs['Surface'])
    for level in range(4):
        groups=defaultdict(list)
        for g in json.loads((OUT/f'readback_lod{level}.json').read_text('utf8'))['groups']:groups[g['part']].append(g)
        objects={name:native.native_mesh(name,gs) for name,gs in groups.items()}
        for label,direction in [('top',(-1,.8,1.5)),('bottom',(1,-.8,1.5))]:
            native.aim(scene,direction,(0,-4,0),260)
            scene.render.filepath=str(OUT/f'lod{level}_{label}.png');bpy.ops.render.render(write_still=True)
        if level>=2:
            for name,obj in objects.items():
                if name.startswith('dock_front_'):obj.location=C@Vector(((-1 if name.endswith('left') else 1)*13,0,0))
            native.aim(scene,(.35,.2,1),(0,-10,62),52)
            scene.render.filepath=str(OUT/f'lod{level}_open.png');bpy.ops.render.render(write_still=True)
        for obj in objects.values():bpy.data.objects.remove(obj,do_unlink=True)
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    (OUT/'preview_check.json').write_text(json.dumps(dict(gpu=gpu,cmp_sha256=manifest['cmp_sha256'],
        source='CMP readback at every level',backface_culling=True,views=10),indent=2)+'\n')


if __name__=='__main__':main()
