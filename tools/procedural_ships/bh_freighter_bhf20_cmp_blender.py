"""Sample the unmodified BHF20 scene. Add the CMP review markers to a separate working copy."""
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
import blender_workspace

blender_workspace.configure('ship_design')
BASE = Path(__file__).resolve().parents[2]/'out/ship_design/bh_family/freighter/prototypes'
SOURCE = BASE/'bhf20_05'
OUT = BASE/'bhf20_cmp_01'
BELLY = BASE/'bhf20_cmp_02'
if 'belly' in sys.argv:
    OUT = BASE/'bhf20_cmp_03' if 'thrusters' in sys.argv else BELLY
SCENE = 'bh_pir_freighter.blend'
BASIS = Matrix(((1,0,0),(0,0,-1),(0,1,0)))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def check_meshes(scene,geometry):
    assert scene.render.fps==24 and scene.frame_end==241
    assert len([ob for ob in scene.objects if ob.type=='MESH'])==len(geometry['objects'])
    for item in geometry['objects']:
        ob, = [o for o in bpy.data.collections[item['owner']].objects
               if o.type=='MESH' and o.name.split('.')[0]==item['label']]
        assert ob.parent.name==item['owner'] and ob.matrix_local==Matrix.Identity(4)
        mesh = ob.data
        uv = mesh.uv_layers.active.data
        assert len(mesh.polygons)==len(item['triangles']) and mesh.has_custom_normals
        for face,(name,tri) in zip(mesh.polygons,item['triangles']):
            assert mesh.materials[face.material_index].name==name
            for loop,v in zip(face.loop_indices,tri):
                point = mesh.vertices[mesh.loops[loop].vertex_index].co
                assert (point-BASIS @ Vector(v[:3])).length<1.e-6
                assert (uv[loop].uv-Vector((v[6],1-v[7]))).length<1.e-6
                assert mesh.corner_normals[loop].vector.dot(BASIS @ Vector(v[3:6]))>.9999


def sample(scene):
    geometry = read(SOURCE/'geometry.json')
    check_meshes(scene,geometry)
    # Native axes. Sample the full curves, including the holds and eased ends.
    transforms = {}
    basis = BASIS.to_4x4()
    for name in geometry['parts']:
        transforms[name] = []
    for frame in range(1,242):
        scene.frame_set(frame)
        for name,rows in transforms.items():
            m = basis.transposed() @ scene.objects[name].matrix_world @ basis
            rows.append(np.array(m)[:3].tolist())
    for name,part in geometry['parts'].items():
        assert np.allclose(np.array(transforms[name][0])[:,3],part['origin'],atol=1.e-6)
    record = dict(blend=sha(SOURCE/SCENE),geometry=sha(SOURCE/'geometry.json'),
                  controls=sha(SOURCE/'controls.json'),fps=24,transforms=transforms)
    (OUT/'motion.json').write_text(json.dumps(record)+'\n',encoding='utf8')
    print('Matched geometry, UVs and normals. Sampled',len(transforms),'parts at 241 frames.')


def markers(scene):
    path = OUT/SCENE
    if path.exists():
        raise ValueError('Keep the working scene. Start another revision.')
    source = OUT/'authoring_controls.json'
    hp = read(source)['hardpoints']
    assert read(source)['source']['sha256']==sha(OUT/'bh_pir_freighter_review_open.cmp')
    for h in hp:
        owner = scene.objects[h['owner']]
        ob = scene.objects.get(h['name'])
        if ob is None:
            ob = bpy.data.objects.new(h['name'],None)
            owner.users_collection[0].objects.link(ob)
        ob.parent = owner
        ob.empty_display_size = .20
        ob.empty_display_type = 'ARROWS'
        ob.location = BASIS @ Vector(h['values']['Position'])
        rot = Matrix(np.reshape(h['values']['Orientation'],(3,3)))
        ob.rotation_euler = (BASIS @ rot @ BASIS.transposed()).to_euler()
        ob['Kind'] = h['kind']
        for field in ('Axis','Min','Max'):
            if field in h['values']:
                ob[field] = h['values'][field]
    for name,file in [('BHF20_controls.json',source),('BHF20_manifest.json',OUT/'manifest.json')]:
        block = bpy.data.texts[name]
        block.clear()
        block.write(file.read_text(encoding='utf8'))
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    scene = bpy.context.scene
    if 'belly' in sys.argv:
        check_meshes(scene,read(BELLY/'geometry.json'))
    motion = read(BASE/'bhf20_cmp_01/motion.json')['transforms']
    for frame in (1,49,109,169,241):
        scene.frame_set(frame)
        for h in hp:
            ob = scene.objects[h['name']]
            assert ob.parent.name==h['owner']
            m = np.array(motion[h['owner']][frame-1])
            target = m @ np.r_[h['values']['Position'],1.]
            assert (ob.matrix_world.translation-BASIS @ Vector(target)).length<.00001
    print('Reopened',path,sha(path),len(hp),'markers verified')


def belly(scene):
    before = read(SOURCE/'geometry.json')
    after = read(BELLY/'geometry.json')
    check_meshes(scene,before)
    for old,new in zip(before['objects'],after['objects']):
        if old==new:
            continue
        ob = scene.objects[new['label']]
        assert ob.parent.name==new['owner']=='Root'
        mesh = ob.data
        for i,(a,b) in enumerate(zip(old['triangles'],new['triangles'])):
            if a==b:
                continue
            name,tri = b
            if name not in mesh.materials:
                mesh.materials.append(bpy.data.materials[name])
            face = mesh.polygons[i]
            face.material_index = mesh.materials.find(name)
            for loop,v in zip(face.loop_indices,tri):
                mesh.uv_layers.active.data[loop].uv = (v[6],1-v[7])
    check_meshes(scene,after)


def inspect_belly(scene):
    scene.frame_set(1)
    gpu = blender_workspace.configure_cycles_gpu(scene)
    scene.render.use_persistent_data = True
    scene.cycles.samples = 10
    scene.render.image_settings.quality = 97
    scene.camera = scene.objects['belly']
    scene.camera.rotation_euler = (np.pi,0,0)
    for name,pitch,z,width,w,h in [
            ('keel',0,4.52,10.6,1250,1120),
            ('low_aft',62,4.2,15.2,1470,910),
            ('bottom',0,0,22.7,1100,1500),
            ('quarter',55,3.8,14.4,1450,900)]:
        axis = Vector((0,-np.sin(np.radians(pitch)),-np.cos(np.radians(pitch))))
        if name=='quarter':
            axis = Vector((.59,-.76,-.78)).normalized()
        cam = scene.camera
        cam.rotation_euler = (-axis).to_track_quat('-Z','Y').to_euler()
        if not pitch:
            cam.rotation_euler = (np.pi,0,0)
        cam.location = Vector((0,-z,-.95))+axis*45
        cam.data.ortho_scale = width
        scene.render.resolution_x,scene.render.resolution_y = w,h
        scene.render.filepath = str(OUT/(name+'.jpg'))
        bpy.ops.render.render(write_still=True)
    info = dict(gpu=gpu,geometry_sha256=sha(OUT/'geometry.json'),views=['keel','low_aft','bottom','quarter'])
    (OUT/'views.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    if 'thrusters' in sys.argv:
        assert 'belly' in sys.argv and 'markers' in sys.argv
        assert sha(BELLY/SCENE)=='343e8692d5a381dd778894168f4979a302dbd22e20533b6266d8f33bcec203ae'
    assert sha(SOURCE/SCENE)==read(SOURCE/'review.json')['blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE/SCENE),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    if 'belly' in sys.argv:
        belly(bpy.context.scene)
    if 'markers' in sys.argv:
        markers(bpy.context.scene)
    elif 'belly' in sys.argv:
        inspect_belly(bpy.context.scene)
    else:
        sample(bpy.context.scene)
