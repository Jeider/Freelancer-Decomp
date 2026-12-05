"""Local detail review, with native-style back-face rejection on window sheets."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
import bpy
from mathutils import Matrix,Vector
import depot_terminal_dt16_blender as native

OUT=HERE.parents[1]/'out/ship_design/depot_terminal/prototypes/dt16_cmp_02'


def main():
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'depot_terminal_dt16_docks.blend'),load_ui=False,use_scripts=False)
    configure('ship_design');scene=bpy.context.scene
    cmp_review='--cmp' in sys.argv
    manifest=json.loads((OUT/'manifest.json').read_text('utf8')) if cmp_review else None
    data=json.loads((OUT/'geometry.json').read_text('utf8'))
    if cmp_review:
        for mat in bpy.data.materials:
            if 'native_material_crc' in mat:native.NATIVE[int(mat['native_material_crc'])]=mat
        for obj in list(scene.objects):
            if obj.type in ('MESH','EMPTY'):bpy.data.objects.remove(obj,do_unlink=True)
        groups=defaultdict(list)
        for group in json.loads((OUT/'readback_geometry.json').read_text('utf8'))['groups']:
            groups[group['part']].append(group)
        for name,meshes in groups.items():
            obj=native.native_mesh(name,meshes);obj['assembly']='Native CMP readback'
        for dock in data['docks']:
            for leaf in dock['leaves']:
                obj=bpy.data.objects[leaf['name']]
                obj.location=(0,0,0);obj.keyframe_insert(data_path='location',frame=1)
                obj.location=native.C@(Vector(leaf['axis'])*leaf['travel'])
                obj.keyframe_insert(data_path='location',frame=81)
        scene.frame_set(1)
    gpu=configure_cycles_gpu(scene)
    for obj in list(scene.objects):
        if obj.type=='MESH' and not obj.get('assembly'):obj.hide_render=True
    for mat in bpy.data.materials:
        if not mat.get('native_material_crc') or '2side' in mat.name.lower():continue
        nodes=mat.node_tree.nodes;links=mat.node_tree.links
        output=next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
        shader=output.inputs['Surface'].links[0].from_socket
        geometry=nodes.new('ShaderNodeNewGeometry');mix=nodes.new('ShaderNodeMixShader')
        transparent=nodes.new('ShaderNodeBsdfTransparent')
        links.new(geometry.outputs['Backfacing'],mix.inputs[0]);links.new(shader,mix.inputs[1])
        links.new(transparent.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],output.inputs['Surface'])
    scene.cycles.samples=32;scene.render.resolution_x=1400;scene.render.resolution_y=1000
    prefix='cmp_' if cmp_review else ''
    views=[
        ('frame_detail',(0,.04,1),(34,-10,62),54),
        ('rear_frame_detail',(0,.04,-1),(-34,-10,-68),54),
        ('tower_clean',(-1,.7,1.3),(0,40,-47),57),
        ('dock_closed',(.12,.06,1),(0,-10,62),45),
        ('assembly_closed',(-1,.65,1.6),(0,-2,0),260)]
    for name,direction,center,width in views:
        native.aim(scene,direction,center,width)
        scene.render.filepath=str(OUT/(prefix+name+'.png'));bpy.ops.render.render(write_still=True)
    scene.frame_set(81)
    for name,direction,center,width in [
        ('dock_open',(.12,.06,1),(0,-10,62),45),
        ('rear_dock_open',(-.12,.06,-1),(0,-10,-68),45)]:
        native.aim(scene,direction,center,width)
        scene.render.filepath=str(OUT/(prefix+name+'.png'));bpy.ops.render.render(write_still=True)
    for hp in data['hardpoints']:
        if hp['name'] not in ('HpDockCamA','HpDockCamB'):continue
        pose=(native.C@Matrix(hp['orientation'])).to_4x4()
        pose.translation=native.C@Vector(hp['position'])
        scene.camera.matrix_world=pose;scene.camera.data.type='PERSP';scene.camera.data.angle=math.radians(60)
        scene.render.filepath=str(OUT/(prefix+hp['name']+'.png'));bpy.ops.render.render(write_still=True)
    report=dict(gpu=gpu,backface_rejected=True,render_geometry='CMP readback' if cmp_review else 'Working Blender')
    if manifest:report['cmp_sha256']=manifest['cmp_sha256']
    (OUT/(prefix+'detail_preview.json')).write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':main()
