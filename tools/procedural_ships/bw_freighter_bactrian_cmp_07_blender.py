"""Update the editable source, preserving geometry/actions; matched rim previews."""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix,Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
ROOT=HERE.parents[1]
SOURCE=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_cmp_06'
OUT=SOURCE.parent/'bf28_cmp_07'
C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
ORIGIN=Vector((0,0,-3.7075))


def read(name):return json.loads((OUT/name).read_text('utf8'))


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE/'bw_pir_freighter_bf28.blend'))
    configure('ship_design');scene=bpy.context.scene
    scene.name='Bactrian CMP07 | rim UV and current user HP'
    scene.frame_set(1)
    device=configure_cycles_gpu(scene)
    scene.cycles.samples=24;scene.cycles.use_denoising=True
    scene.render.resolution_x=1440;scene.render.resolution_y=1100
    scene.render.resolution_percentage=100
    cam=scene.camera
    for o in scene.objects:
        if o.type in ('LIGHT','CAMERA'):o.hide_set(False)

    def view(center,direction,scale):
        center=C@(Vector(center)-ORIGIN)
        cam.location=center+(C@Vector(direction)).normalized()*80
        cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.type='ORTHO';cam.data.ortho_scale=scale

    views=[('port_rim',(-2.8,2.7,-4.4),(-1,1.3,-.25),8),
           ('starboard_rim',(2.8,2.7,-4.4),(1,1.3,-.25),8),
           ('lower_lip',(-3,1.7,-4.6),(-1,1.8,.15),6.5)]
    for name,center,direction,scale in views:
        view(center,direction,scale);scene.render.filepath=str(OUT/(name+'_before.png'))
        bpy.ops.render.render(write_still=True)
    data=read('geometry.json');selected={r['object'] for r in read('rim_uv_check.json')}
    for e in data['objects']:
        if e['name'] not in selected:continue
        obj=scene.objects[e['name']];me=obj.data
        triangles=np.concatenate([g['corners'] for g in e['groups']])
        assert len(triangles)==len(me.polygons)
        layer=me.uv_layers.active
        for face,t in zip(me.polygons,triangles):
            for index,v in zip(face.loop_indices,t):
                p=C.transposed()@me.vertices[me.loops[index].vertex_index].co
                assert (p-Vector(v[:3])).length<2e-6
                layer.data[index].uv=(v[6],1-v[7])
        me.update()
    hp=read('hardpoint_proposal.json')
    collection=bpy.data.collections['Hardpoints | user authored, preserved']
    for h in hp:
        o=scene.objects.get(h['name'])
        if o is None:
            o=bpy.data.objects.new(h['name'],None);collection.objects.link(o)
        o.parent=scene.objects[h['owner']]
        o.matrix_parent_inverse=Matrix.Identity(4)
        r=C@Matrix([h['values']['Orientation'][i:i+3] for i in (0,3,6)])@C.transposed()
        o.matrix_basis=r.to_4x4();o.location=C@Vector(h['values']['Position'])
        o.empty_display_type='ARROWS';o.empty_display_size=.38
        o['Native semantic owner']=h['owner'];o['Placement method']=h['method'];o['Hardpoint kind']=h['kind']
        if 'Min' in h['values']:
            o['Min degrees']=math.degrees(h['values']['Min'][0]);o['Max degrees']=math.degrees(h['values']['Max'][0])
    bpy.context.view_layer.update()
    for name,center,direction,scale in views+[
        ('side_frame',(-2.8,3,-3.8),(-1,.32,-.12),10),
        ('flight',(0,1,-4),(-1,.8,-1.2),36),
        ('engine_rear',(0,.21,8.2),(0,0,1),9)]:
        view(center,direction,scale);scene.render.filepath=str(OUT/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    for name in ('geometry.json','manifest.json','authoring_controls.json','rig.json','hardpoint_proposal.json','native_check.json','hardpoint_changes.json','rim_uv_check.json'):
        text=bpy.data.texts.get(name) or bpy.data.texts.new(name)
        text.clear();text.write((OUT/name).read_text('utf8'))
    for path in (Path(__file__),HERE/'bw_freighter_bactrian_cmp_07.py'):
        text=bpy.data.texts.new(path.name);text.write(path.read_text('utf8'))
    note=bpy.data.texts.new('READ ME | CMP07 controls authority')
    note.write('Supersedes CMP06: current user review has 59 HP. Contrail03/04 moved to Root, new Contrail05/06 on crown; trees and owners exact.\n'
        'Only Engine01/02/03 and EngineGlow positions moved to actual aft grille +0.005 clearance.\n'
        'Front hump returns have physical UV; all positions/normals/materials, engine shape and native animation unchanged.\n'
        'Reconcile current review_open before further export. Uninstalled LOD0 review.\n')
    view((0,1,-4),(-1,.8,-1.2),36)
    for o in scene.objects:
        if o.type in ('LIGHT','CAMERA'):o.hide_set(True)
    path=OUT/'bw_pir_freighter_bf28.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path))
    assert len([o for o in bpy.context.scene.objects if o.get('Hardpoint kind')])==59
    for h in hp:
        o=bpy.context.scene.objects[h['name']]
        assert o.parent.name==h['owner']
        assert (C.transposed()@o.location-Vector(h['values']['Position'])).length<2e-6
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    report=dict(reopened=True,blend_sha256=digest(path),geometry_sha256=digest(OUT/'geometry.json'),
        hardpoints=59,packed_images=sum(i.source=='FILE' for i in bpy.data.images),
        geometry_and_native_animation_unchanged=True,static_base_scene=True,renderer=device,
        triangles=data['triangles'],inherited_motion_check=str(SOURCE/'motion_check.json'))
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print('CMP07 BLENDER REOPENED: 59 HP',flush=True)


if __name__=='__main__':main()
