"""LF47 editable prototype. Run via tools/blender_workspace.py --topic ship_design."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('ship_design')
OUT = Path(__file__).resolve().parents[2]/'out/ship_design/li_freighter/prototypes/lf47_01'
BLEND = OUT/'li_pir_freighter.blend'
VIEWS = [
    ('front',(-1,.376,-1.23),1680,1010,1),
    ('side',(-1,0,0),1660,765,1),
    ('aft',(1,.49,1.31),1600,970,1),
    ('top',(0,1,0),890,1590,1),
    ('belly',(.77,-.72,-1.35),1520,1000,1),
    ('docked',(-1,.376,-1.23),1680,1010,49),
    ('rear',(0,0,1),1040,1080,1),
    ('retracted',(0,0,1),1040,1080,49),
    ('bay',(-.4,1.8,-.52),1270,970,277),
    ('fan',(-1,.19,-.29),1570,855,1),
    ('bridge',(.76,.64,-1.43),1230,905,1),
    ('plan_docked',(0,1,0),890,1590,49),
    ('opening',(.85,1.34,.9),1450,970,253),
    ('stern',(-.57,.32,1.26),1240,970,1),
    ('fan_right',(1,.19,-.29),1570,855,1),
]


def read(name):
    return json.loads((OUT/name).read_text(encoding='utf8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def native(v):
    x,y,z = v
    return Vector((x,-z,y))


def material(name,info):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    shader = nodes.get('Principled BSDF')
    dc = tuple(c**2 for c in info['colour'])+(1.,)
    mat.diffuse_color = dc
    shader.inputs['Base Color'].default_value = dc
    if not info['image']:
        shader.inputs['Metallic'].default_value = .46
        shader.inputs['Roughness'].default_value = .19
        shader.inputs['Coat Weight'].default_value = .6
        return mat
    shader.inputs['Metallic'].default_value = .24
    shader.inputs['Roughness'].default_value = .52
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(OUT/info['image']),check_existing=True)
    if not tex.image.packed_file:
        tex.image.pack()
    tex.location = (-690,290)
    mix = nodes.new('ShaderNodeMixRGB')
    mix.location = (-350,300)
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1
    mix.inputs[2].default_value = dc
    link(tex.outputs['Color'],mix.inputs[1])
    link(mix.outputs[0],shader.inputs['Base Color'])
    nodes.active = tex
    return mat


def assemble(scene,data,controls):
    materials = {name:material(name,info) for name,info in data['materials'].items()}
    collections = {}
    points = []
    for owner,origin in data['origins'].items():
        col = bpy.data.collections.new(owner)
        scene.collection.children.link(col)
        collections[owner] = col
        part = bpy.data.objects.new(owner,None)
        part.location = native(origin)
        part.empty_display_size = .16
        col.objects.link(part)
        if owner!='Root':
            parent = controls['parents'].get(owner,'Root')
            part.parent = bpy.data.objects[parent]
            part.location -= native(data['origins'][parent])
    for obj in data['objects']:
        owner,label = obj['owner'],obj['label']
        mesh = bpy.data.meshes.new(label)
        ids,verts,faces,slots,normals,uv = {},[],[],[],[],[]
        used = []
        for name,tri in obj['triangles']:
            if name not in used:
                used.append(name)
                mesh.materials.append(materials[name])
            slots.append(used.index(name))
            face = []
            for v in tri:
                p = tuple(native(v[:3]))
                if p not in ids:
                    ids[p] = len(verts)
                    verts.append(p)
                    points.append(Vector(p)+native(data['origins'][owner]))
                face.append(ids[p])
                normals.append(native(v[3:6]))
                uv.append((v[6],1-v[7]))
            faces.append(face)
        mesh.from_pydata(verts,[],faces)
        assert not mesh.validate(),label
        layer = mesh.uv_layers.new(name='Native UV')
        for loop,coord in zip(layer.data,uv):
            loop.uv = coord
        for poly,slot in zip(mesh.polygons,slots):
            poly.material_index = slot
            poly.use_smooth = True
        mesh.normals_split_custom_set(normals)
        item = bpy.data.objects.new(label,mesh)
        item.parent = bpy.data.objects[owner]
        collections[owner].objects.link(item)
    for hp in controls['hardpoints']:
        item = bpy.data.objects.new(hp['name'],None)
        item.empty_display_size = .22
        item.empty_display_type = 'ARROWS'
        item.location = native(hp['values']['Position'])
        basis = Matrix(((1,0,0),(0,0,-1),(0,1,0)))
        orientation = Matrix(np.reshape(hp['values']['Orientation'],(3,3)))
        item.rotation_euler = (basis @ orientation @ basis.transposed()).to_euler()
        item.parent = bpy.data.objects[hp['owner']]
        collections[hp['owner']].objects.link(item)
    for name in ('manifest.json','controls.json'):
        bpy.data.texts.new('LF47_'+name).write((OUT/name).read_text(encoding='utf8'))
    return np.array(points)


def animate(scene,ctrl):
    scene.render.fps = 24
    scene.frame_start,scene.frame_end = 1,337
    for f,title in [(1,'Flight'),(49,'Dock'),(61,'Launch'),(181,'Extend'),
                    (229,'Flight'),(277,'Bay open'),(289,'Close'),(337,'Flight')]:
        scene.timeline_markers.new(title,frame=f)
    for i,s in enumerate((-1,1)):
        slider = bpy.data.objects[ctrl['slides'][i]]
        for f,travel in [(1,0),(49,1),(181,1),(229,0)]:
            slider.location = native((-s*travel,.2*travel,0))
            slider.keyframe_insert('location',frame=f)
        door = bpy.data.objects[ctrl['doors'][i]]
        for f,value in [(229,0),(277,1),(289,1),(337,0)]:
            door.rotation_euler.y = s*ctrl['angle']*value
            door.keyframe_insert('rotation_euler',index=1,frame=f)
    for owner in ctrl['doors']+ctrl['slides']:
        animation = bpy.data.objects[owner].animation_data
        for layer in animation.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(animation.action_slot)
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = 'LINEAR'
    scene.frame_set(1)


def inspect(scene,data,ctrl):
    groups = defaultdict(list)
    for obj in data['objects']:
        ob = bpy.data.objects[obj['label']]
        assert ob.data.uv_layers.active and ob.data.has_custom_normals
        assert ob.parent.name==obj['owner']
        tris = np.array([t for name,t in obj['triangles']])
        points = np.array([v.co[:] for v in ob.data.vertices])
        faces = np.array([p.vertices[:] for p in ob.data.polygons])
        assert np.allclose(points[faces],tris[:,:,[0,2,1]]*[1,-1,1],atol=1e-6)
        uv = np.array([u.uv[:] for u in ob.data.uv_layers.active.data]).reshape(-1,3,2)
        assert np.allclose(uv,tris[:,:,6:]*[1,-1]+[0,1],atol=1e-6)
        assert all(m.use_backface_culling for m in ob.data.materials)
        owner = ob.parent.name
        if owner not in ctrl['doors']+ctrl['slides']:
            owner = 'fixed'
        groups[owner].append((ob,points,faces))
    for p in ctrl['hardpoints']:
        ob = bpy.data.objects[p['name']]
        assert ob.parent.name==p['owner'] and (ob.location-native(p['values']['Position'])).length<.00001
    for m in data['materials'].values():
        if m['image']:
            image = bpy.data.images[Path(m['image']).name]
            assert image.packed_file and min(image.size)>0

    def tree(owner):
        vertices,faces,names = [],[],[]
        for ob,pts,tris in groups[owner]:
            m = np.array(ob.matrix_world)
            faces.extend((tris+len(vertices)).tolist())
            vertices.extend((pts @ m[:3,:3].T + m[:3,3]).tolist())
            names.extend([ob.name]*len(tris))
        return BVHTree.FromPolygons(vertices,faces,all_triangles=True),names

    scene.frame_set(1)
    fixed = tree('fixed')
    collisions = defaultdict(set)
    bounds = {}
    transforms = {}
    for frame in range(1,338):
        scene.frame_set(frame)
        seen = [fixed]
        for owner in ctrl['slides']+ctrl['doors']:
            b,bnames = tree(owner)
            for a,anames in seen:
                for i,j in a.overlap(b):
                    collisions[anames[i]+' / '+bnames[j]].add(frame)
            seen.append((b,bnames))
            mat = np.array(bpy.data.objects[owner].matrix_world)
            basis = np.array([[1,0,0],[0,0,-1],[0,1,0]])
            transforms.setdefault(owner,[]).append(np.column_stack(
                (basis.T @ mat[:3,:3] @ basis,basis.T @ mat[:3,3])).tolist())
        if frame in (1,49,181,229,277,337):
            pts = np.concatenate([p @ np.array(ob.matrix_world)[:3,:3].T + ob.matrix_world.translation[:]
                                  for blocks in groups.values() for ob,p,t in blocks])
            bounds[frame] = np.ptp(pts,axis=0)[[0,2,1]].round(5).tolist()
    scene.frame_set(1)
    if 'check' not in sys.argv and 'draft' not in sys.argv:
        (OUT/'motion.json').write_text(json.dumps(transforms),encoding='utf8')
    return dict(extents_xyz=bounds,frames=337,intersections={k:sorted(v) for k,v in collisions.items()})


def studio(scene,points):
    setup = bpy.data.collections.new('Review')
    scene.collection.children.link(setup)
    scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    world = scene.world.node_tree
    bg = world.nodes.get('Background')
    bg.inputs['Color'].default_value = (.58,.61,.68,1)
    bg.inputs['Strength'].default_value = .74
    path = world.nodes.new('ShaderNodeLightPath')
    mix = world.nodes.new('ShaderNodeMixShader')
    wall = world.nodes.new('ShaderNodeBackground')
    wall.inputs['Color'].default_value = (.052,.068,.091,1)
    world.links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
    world.links.new(bg.outputs[0],mix.inputs[1])
    world.links.new(wall.outputs[0],mix.inputs[2])
    world.links.new(mix.outputs[0],world.nodes.get('World Output').inputs[0])
    for name,p,power,width,color in [
        ('Key',(-10,16,-11),4200,12,(1,.91,.81)),
        ('Fill',(13,10,-4),2450,10,(.82,.91,1)),
        ('Rim',(2,12,14),4700,8,(1,.96,.91)),
        ('Keel',(-5,-12,1),1240,11,(.74,.84,1))]:
        lamp = bpy.data.lights.new(name,'AREA')
        lamp.energy = power
        lamp.size = width
        lamp.color = color
        light = bpy.data.objects.new(name,lamp)
        setup.objects.link(light)
        light.location = native(p)
        light.rotation_euler = (-light.location).to_track_quat('-Z','Y').to_euler()
    for name,direction,w,h,frame in VIEWS:
        cam = bpy.data.cameras.new(name)
        cam.type = 'ORTHO'
        item = bpy.data.objects.new(name,cam)
        setup.objects.link(item)
        axis = native(direction).normalized()
        rot = (-axis).to_track_quat('-Z','Y')
        if name in ('top','plan_docked'):
            rot = Quaternion((1,0,0,0))
        coords = points @ np.array(rot.to_matrix())
        center = (coords.min(0)+coords.max(0))/2
        span = np.ptp(coords,axis=0)
        cam.ortho_scale = max(span[0]/w,span[1]/h)*max(w,h)*1.107
        item.rotation_euler = rot.to_euler()
        item.location = rot @ Vector(center)+axis*45
        if name=='bay':
            item.location = native((0,3,-.93))+axis*45
            cam.ortho_scale = 13
        elif name in ('fan','fan_right'):
            item.location = native((3.25*direction[0],.25,1.51))+axis*45
            cam.ortho_scale = 18.21
        elif name=='stern':
            item.location = native((0,1.14,10.4))+axis*45
            cam.ortho_scale = 12.52
        elif name=='opening':
            item.location = native((0,2.88,-1.05))+axis*45
            cam.ortho_scale = 17.5
        elif name=='bridge':
            item.location = native((0,1.93,-10.65))+axis*45
            cam.ortho_scale = 10.37
    setup.hide_viewport = True
    scene.camera = bpy.data.objects['front']
    scene.render.resolution_percentage = 100
    scene.render.resolution_x,scene.render.resolution_y = VIEWS[0][2:4]
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 97
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.color_type = 'TEXTURE'
            space.shading.show_backface_culling = True
            space.region_3d.view_distance = 23
            space.region_3d.view_rotation = scene.camera.rotation_euler.to_quaternion()
            space.region_3d.view_perspective = 'ORTHO'
            space.shading.type = 'MATERIAL'
            space.shading.studio_light = 'studio.exr'
            space.shading.studiolight_background_alpha = 0


def motion_preview(scene):
    # Use the verified keys. Start half a second before extension so the first
    # shot shows the resting width. Cut to the hatch on the full-flight key.
    scene.render.use_persistent_data = True
    scene.render.resolution_x,scene.render.resolution_y = 1360,852
    scene.cycles.samples = 7
    scene.frame_start = 169
    front = bpy.data.objects['front']
    axis = native((-1,.62,-1.48)).normalized()
    rot = (-axis).to_track_quat('-Z','Y')
    points = []
    for frame in (169,229):
        scene.frame_set(frame)
        for obj in scene.objects:
            if obj.type=='MESH':
                points.extend(tuple(obj.matrix_world @ v.co) for v in obj.data.vertices)
    coords = np.array(points) @ np.array(rot.to_matrix())
    span = np.ptp(coords,axis=0)
    front.rotation_euler = rot.to_euler()
    front.location = axis*45+rot @ Vector((coords.min(0)+coords.max(0))/2)
    front.data.ortho_scale = max(span[0],span[1]*1360/852)*1.11
    scene.camera = front
    scene.timeline_markers.new('Sides',frame=169).camera = front
    hatch = bpy.data.objects['opening']
    hatch.data.ortho_scale = 19.2
    scene.timeline_markers.new('Cargo doors',frame=229).camera = hatch
    scene.frame_set(169)
    if hasattr(scene.render.image_settings,'media_type'):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.filepath = str(OUT/'lf47_motion.mp4')
    bpy.ops.render.render(animation=True)


def main():
    data = read('geometry.json')
    controls = read('controls.json')
    manifest = read('manifest.json')
    assert manifest['geometry']==sha(OUT/'geometry.json') and manifest['controls']==sha(OUT/'controls.json')
    draft = 'draft' in sys.argv
    if 'check' in sys.argv:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure('ship_design')
        scene = bpy.context.scene
        blender_workspace.configure_cycles_gpu(scene)
        assemble(scene,data,controls)
        animate(scene,controls)
        result = inspect(scene,data,controls)
        print('SWEEP',result['intersections'])
        return
    path = OUT/'first_fit.blend' if draft else BLEND
    if 'movie' in sys.argv:
        assert sha(path)==manifest['blend']==read('review.json')['blend_sha256']
        bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
        blender_workspace.configure('ship_design')
        scene = bpy.context.scene
        gpu = blender_workspace.configure_cycles_gpu(scene)
        assert gpu==read('review.json')['gpu']
        scene.cycles.denoiser = 'OPTIX' if gpu['backend']=='OPTIX' else 'OPENIMAGEDENOISE'
        motion_preview(scene)
        return
    if path.exists() and 'review' not in sys.argv:
        raise FileExistsError(path)
    if path.exists() and not draft:
        assert sha(path)==read('review.json')['blend_sha256'], 'Reconcile manual changes first'
    if not path.exists():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure('ship_design')
        scene = bpy.context.scene
        blender_workspace.configure_cycles_gpu(scene)
        points = assemble(scene,data,controls)
        animate(scene,controls)
        studio(scene,points)
        bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    report = dict(gpu=gpu,objects=len(data['objects']),triangles=manifest['triangles'],
                  blend_sha256=sha(path),reopened=True,geometry=manifest['geometry'],views=[])
    report.update(inspect(scene,data,controls))
    if not draft:
        report['motion_sha256'] = sha(OUT/'motion.json')
    print(report['extents_xyz'],list(report['intersections']),flush=True)
    target = OUT/('first_fit.json' if draft else 'review.json')
    target.write_text(json.dumps(report,indent=2),encoding='utf8')
    if not draft:
        assert not report['intersections']
    scene.render.use_persistent_data = True
    scene.cycles.denoiser = 'OPTIX' if gpu['backend']=='OPTIX' else 'OPENIMAGEDENOISE'
    for name,axis,w,h,frame in VIEWS:
        if draft and name not in ('front','side','aft','bay','fan','bridge','belly','docked'):
            continue
        scene.camera = bpy.data.objects[name]
        scene.render.resolution_x,scene.render.resolution_y = w,h
        scene.frame_set(frame)
        if name=='bay':
            lamp = bpy.data.lights.new('Bay inspection','AREA')
            lamp.energy = 122
            lamp.shape = 'RECTANGLE'
            lamp.size,lamp.size_y = 1.8,4.1
            light = bpy.data.objects.new(lamp.name,lamp)
            light.location = native((0,3.8,-.9))
            scene.collection.objects.link(light)
        if draft:
            scene.cycles.samples = 5
            scene.render.resolution_percentage = 67
        filename = ('fit_' if draft else '')+name+'.jpg'
        scene.render.filepath = str(OUT/filename)
        bpy.ops.render.render(write_still=True)
        if name=='bay':
            bpy.data.objects.remove(light,do_unlink=True)
        report['views'].append(filename)
        target.write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
