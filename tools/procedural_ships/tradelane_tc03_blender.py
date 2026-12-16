"""Editable TC03 assembly. Run with tradelane_tc03.py --blend."""
from pathlib import Path
import math
import hashlib
import json
import sys

import bpy
import blender_workspace
from mathutils import Matrix, Vector, Quaternion

blender_workspace.configure('ship_design')
SOURCE=Path(sys.argv[-1])
OUT=SOURCE.parent
data=json.loads((SOURCE/'model.json').read_text())
vertical=data['manifest'].get('vertical',False)
FILE=OUT/('tlr_vertical_tc03.blend' if vertical else 'tlr_horizontal_tc03.blend')
RECEIPT=OUT/'blend_check.json'
if FILE.exists() and RECEIPT.exists():
    assert hashlib.sha256(FILE.read_bytes()).hexdigest()==json.loads(
        RECEIPT.read_text())['sha256'], 'Keep the edited working scene. Choose another revision.'
bpy.ops.wm.read_factory_settings(use_empty=True)
blender_workspace.configure('ship_design')
scene=bpy.context.scene
scene.name='TC03 | Vertical trade lane' if vertical else 'TC03 | Horizontal trade lane'
scene.render.fps=30
scene.frame_end=361
scene.unit_settings.system='METRIC'
scene.view_settings.view_transform='Standard'
scene['source_cmp_sha256']=data['manifest']['cmp']
scene['source_sur_sha256']=data['manifest']['sur']
scene['export_salt']=data['manifest']['salt']
scene.world=bpy.data.worlds.new('Night')
scene.world.color=(.012,.018,.031)
bpy.context.preferences.edit.keyframe_new_interpolation_type='LINEAR'
basis=Matrix.Rotation(math.pi/2,3,'X')


def point(v):
    x,y,z=v
    return (x,-z,y)


def collection(name,hidden=False):
    col=bpy.data.collections.new(name)
    scene.collection.children.link(col)
    col.hide_viewport=hidden
    col.hide_render=hidden
    return col


def empty(col,name,size):
    obj=bpy.data.objects.new(name,None)
    col.objects.link(obj)
    obj.empty_display_size=size
    return obj


rig=collection('01 | Root and axes')
levels=[collection('02 | LOD0'),collection('03 | LOD1',True),collection('04 | LOD2',True)]
hpcol=collection('05 | Hardpoints',True)
lamps=collection('06 | Approach lights',True)
physics=collection('07 | SUR',True)
parents={'Root':empty(rig,'Root',4)}
for joint in data['joints']:
    name=joint['name']
    obj=empty(rig,name,8)
    obj.parent=parents['Root']
    obj.location=point(joint['origin'])
    rest=math.atan2(joint['rotation'][1][0],joint['rotation'][0][0])
    direction=math.copysign(1,joint['axis'][2])
    track=next(t for t in data['tracks'] if t['child']==name and t['script'].startswith('sc_activate '))
    start=1 if track['script'].endswith('left') else 181
    scene.timeline_markers.new(track['script'],frame=start)
    obj['native_axis']=joint['axis']
    obj['native_limits']=joint['limits']
    # Native Rev stores signed angles. Blender interpolates the Euler values
    # directly, so keep a continuous turn across the +pi / -pi boundary.
    angle=0
    for time,value in zip(track['times'],track['values']):
        angle+=math.remainder(value[0]-angle,math.tau)
        obj.rotation_euler.y=-(rest+direction*angle)
        obj.keyframe_insert(data_path='rotation_euler',index=1,frame=start+round(time*30))
    obj.animation_data.action.name=track['script']
    parents[name]=obj
scene.timeline_markers.new('Rest',frame=361)
bpy.data.texts.new('Native animation channels.json').write(json.dumps(data['tracks'],indent=2))

materials={}
for name,texture in data['materials'].items():
    mat=bpy.data.materials.new(name)
    mat['native_texture']=texture
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.location=(-400,325)
    tex.image=bpy.data.images.load(str(SOURCE/(name+'.png')))
    tex.image.pack()
    tex.image.filepath='//textures/'+name+'.png'
    mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value=.62
    mat.node_tree.nodes.active=tex
    materials[name]=mat


def geometry(item):
    mesh=bpy.data.meshes.new(item['part']+' | LOD'+str(item['lod']))
    positions={}
    faces=[]
    normals=[]
    uvs=[]
    slots=[]
    for slot,(name,tris) in enumerate(item['groups'].items()):
        mesh.materials.append(materials[name])
        for tri in tris:
            ids=[]
            for v in tri:
                ids.append(positions.setdefault(point(v[:3]),len(positions)))
                normals.append(point(v[3:6]))
                uvs.append((v[6],1-v[7]))
            faces.append(ids)
            slots.append(slot)
    mesh.from_pydata(list(positions),[],faces)
    mesh.update()
    uv=mesh.uv_layers.new(name='UVMap')
    for loop,coord in zip(uv.data,uvs):
        loop.uv=coord
    for polygon,slot in zip(mesh.polygons,slots):
        polygon.material_index=slot
        polygon.use_smooth=True
    mesh.normals_split_custom_set(normals)
    return mesh


for item in data['meshes']:
    mesh=geometry(item)
    obj=bpy.data.objects.new(mesh.name,mesh)
    obj.parent=parents[item['part']]
    levels[item['lod']].objects.link(obj)

for hp in data['hps']:
    is_lamp='Light' in hp['name']
    obj=empty(lamps if is_lamp else hpcol,hp['name'],3 if is_lamp else 7)
    obj.parent=parents[hp['part']]
    obj.location=point(hp['position'])
    v=hp['orientation']
    mat=Matrix((v[:3],v[3:6],v[6:9]))
    obj.rotation_euler=(basis@mat@basis.transposed()).to_euler()
    obj.empty_display_type='SPHERE' if is_lamp else 'ARROWS'
    obj.show_name=True
    obj.show_in_front=True
    obj['native_kind']=hp['kind']
    if hp['limits']:
        obj['native_limits']=json.dumps(hp['limits'])

for name,hulls in data['sur'].items():
    for index,hull in enumerate(hulls):
        mesh=bpy.data.meshes.new('SUR | '+name+' | %02d'%(index+1))
        mesh.from_pydata([point(p) for p in hull['points']],[],hull['faces'])
        mesh.update()
        obj=bpy.data.objects.new(mesh.name,mesh)
        obj.parent=parents[name]
        obj.display_type='WIRE'
        obj.show_in_front=True
        obj.hide_render=True
        physics.objects.link(obj)

for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.clip_end=10000
        space.overlay.show_overlays=False
        space.shading.type='SOLID'
        space.shading.light='FLAT'
        space.shading.color_type='TEXTURE'
        space.shading.background_type='WORLD'
        space.region_3d.view_rotation=Quaternion((1,0,0),math.pi/2)
        space.region_3d.view_distance=1490 if vertical else 830
        space.region_3d.view_perspective='ORTHO'
scene.frame_set(1)
if not FILE.exists() or RECEIPT.exists():
    bpy.ops.wm.save_as_mainfile(filepath=str(FILE),compress=True,relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(FILE))
scene=bpy.context.scene
assert scene['source_cmp_sha256']==data['manifest']['cmp']
# Disabled collections do not participate in dependency graph evaluation.
bpy.data.collections['06 | Approach lights'].hide_viewport=False
bpy.context.view_layer.update()
totals=[sum(len(o.data.polygons) for o in col.objects) for col in bpy.data.collections if ' | LOD' in col.name]
assert totals==data['manifest']['triangles']
assert len(bpy.data.collections['07 | SUR'].objects)==53
assert all(bpy.data.images[n+'.png'].packed_file for n in data['materials'])
for row in data['hps']:
    obj=bpy.data.objects[row['name']]
    assert obj.parent.name==row['part'] and (obj.location-Vector(point(row['position']))).length<1e-4
starts={}
for frame in (1,46,181,226,361):
    scene.frame_set(frame)
    for name in ('HpGreenLight01','HpRedLight01'):
        lamp=bpy.data.objects[name]
        pivot=lamp.parent
        loc=lamp.matrix_world.translation-pivot.matrix_world.translation
        assert abs(loc.length-lamp.location.length)<.001
        if frame==1:
            starts[name]=lamp.matrix_world.translation.copy()
            axis=-pivot.matrix_world.translation.z if vertical else pivot.matrix_world.translation.x
            assert abs(abs(axis)-257.39075)<.002
            offset=-starts[name].x if vertical else starts[name].z
            assert abs(offset-152.431)<.002
        if frame==46 and name=='HpGreenLight01' or frame==226 and name=='HpRedLight01':
            assert (lamp.matrix_world.translation-starts[name]).length>30
for name,half in [('tlr2_lod1',91),('tlr1_lod1',271)]:
    scene.frame_set(half)
    obj=bpy.data.objects[name]
    a=obj.rotation_euler.y
    scene.frame_set(half,subframe=.5)
    assert .022<abs(obj.rotation_euler.y-a)<.024
verified=dict(sha256=hashlib.sha256(FILE.read_bytes()).hexdigest(),source=data['manifest']['cmp'],
              triangles=totals,hardpoints=len(data['hps']),hulls=53,packed=list(data['materials']))
RECEIPT.write_text(json.dumps(verified,indent=2))
print('PASS reopened working scene',verified)
