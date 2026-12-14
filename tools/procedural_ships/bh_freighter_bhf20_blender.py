"""Editable BHF20 working scene and matched review cameras. Run via blender_workspace."""
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, Quaternion, Matrix
import blender_workspace

blender_workspace.configure('ship_design')
OUT = Path(__file__).resolve().parents[2]/'out/ship_design/bh_family/freighter/prototypes/bhf20_01'
FIFTH = 'shape05' in sys.argv
FOURTH = 'shape04' in sys.argv or FIFTH
THIRD = 'shape03' in sys.argv or FOURTH
SECOND = 'shape02' in sys.argv or THIRD
if FIFTH:
    OUT = OUT.with_name('bhf20_05')
elif FOURTH:
    OUT = OUT.with_name('bhf20_04')
elif THIRD:
    OUT = OUT.with_name('bhf20_03')
elif SECOND:
    OUT = OUT.with_name('bhf20_02')
BLEND = OUT/'bh_pir_freighter.blend'
VIEWS = [
    ('front', (-.71,.56,-1.55) if SECOND else (-.73,.52,-1.23), 1440,940),
    ('aft', (1,.59,1.16) if SECOND else (1,.61,1.26), 1440,940),
    ('side', (-1,0,0), 1480,680),
    ('top', (0,1,0), 940,1320),
    ('rear', (0,0,1), 1280,790),
    ('belly', (.73,-.60,-1.42), 1360,890),
    ('hold', (-.58,1.61,.71), 1160,990),
]


FRAMES = {'folded':49,'wing_turn':25,'open':169,'hold':169,'opening':145}
if THIRD:
    VIEWS += [('wing_turn', (-.71,.56,-1.55), 1440,940),
              ('folded', (-.71,.56,-1.55), 1440,940),
              ('opening', (1,.83,1.16), 1440,1050),
              ('open', (1,.83,1.16), 1440,1050)]
if FOURTH:
    VIEWS += [('nose',(0,1,-.38),1440,880),('retracted',(0,1,-.38),1440,880)]
    FRAMES['retracted'] = 49
if FIFTH:
    VIEWS += [('stern',(0,.126,1),1440,1010),('flank',(1,.17,.13),1440,820)]


def native(v):
    x,y,z = v
    return Vector((x,-z,y))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((OUT/name).read_text(encoding='utf8'))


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
        shader.inputs['Metallic'].default_value = .38
        shader.inputs['Roughness'].default_value = .19
        shader.inputs['Coat Weight'].default_value = .6
        return mat
    shader.inputs['Metallic'].default_value = .13 if SECOND else .35
    shader.inputs['Roughness'].default_value = .50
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


def assembly(scene,data):
    mats = {name:material(name,info) for name,info in data['materials'].items()}
    collections = {}
    parents = {}
    points = []
    for owner,res in data['parts'].items():
        col = bpy.data.collections.new(owner)
        scene.collection.children.link(col)
        collections[owner] = col
        part = bpy.data.objects.new(owner,None)
        part.location = native(res['origin'])
        part.empty_display_size = .22
        col.objects.link(part)
        parents[owner] = part
        if owner!='Root':
            part.parent = parents['Root']
    for obj in data['objects']:
        owner,label = obj['owner'],obj['label']
        mesh = bpy.data.meshes.new(label)
        ids,verts,faces,slots,normals,uv = {},[],[],[],[],[]
        used = []
        for name,tri in obj['triangles']:
            if name not in used:
                used.append(name)
                mesh.materials.append(mats[name])
            slots.append(used.index(name))
            face = []
            for v in tri:
                p = tuple(native(v[:3]))
                if p not in ids:
                    ids[p] = len(verts)
                    verts.append(p)
                    points.append(Vector(p)+parents[owner].location)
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
        item.parent = parents[owner]
        collections[owner].objects.link(item)
    control = read('controls.json')
    for hp in control['hardpoints']:
        item = bpy.data.objects.new(hp['name'],None)
        item.empty_display_size = .26
        item.empty_display_type = 'ARROWS'
        item.location = native(hp['values']['Position'])
        if 'Orientation' in hp['values']:
            basis = Matrix(((1,0,0),(0,0,-1),(0,1,0)))
            orientation = Matrix(np.reshape(hp['values']['Orientation'],(3,3)))
            item.rotation_euler = (basis @ orientation @ basis.transposed()).to_euler()
        item.parent = parents[hp['owner']]
        collections[hp['owner']].objects.link(item)
    for file in ('controls.json','manifest.json'):
        bpy.data.texts.new('BHF20_'+file).write((OUT/file).read_text(encoding='utf8'))
    return np.array(points)


def animate(scene):
    if FOURTH:
        travel = read('controls.json')['motion']['travel']
    scene.render.fps = 24
    scene.frame_start,scene.frame_end = 1,241
    for frame,title in [(1,'Flight'),(49,'Dock'),(61,'Extend wings'),(109,'Flight'),
                        (121,'Open bay'),(169,'Bay open'),(193,'Close bay'),(241,'Flight')]:
        scene.timeline_markers.new(title,frame=frame)
    for i,(s,label) in enumerate([(-1,'port'),(1,'starboard')],1):
        wing = bpy.data.objects[label+'_wing_lod1']
        start = wing.location.copy()
        for frame,f in [(1,0),(49,1),(61,1),(109,0)]:
            if FOURTH:
                wing.location.x = start.x-s*f*travel
                wing.keyframe_insert('location',index=0,frame=frame)
                continue
            wing.rotation_euler.y = s*f*np.radians(84)
            wing.location.y = start.y-.72*f
            wing.keyframe_insert('rotation_euler',index=1,frame=frame)
            wing.keyframe_insert('location',index=1,frame=frame)
        door = bpy.data.objects['baydoor0'+str(i)+'_lod1']
        door.rotation_mode = 'AXIS_ANGLE'
        axis = Vector((0,1,-.044)).normalized()
        for frame,f in [(121,0),(169,1),(193,1),(241,0)]:
            door.rotation_axis_angle = (s*f*np.radians(105),*axis)
            door.keyframe_insert('rotation_axis_angle',index=0,frame=frame)
    scene.frame_set(1)


def sweep(scene,meshes):
    from mathutils.bvhtree import BVHTree
    from collections import defaultdict
    groups = defaultdict(list)
    for ob in meshes:
        owner = ob.parent.name
        if '_wing_' not in owner and not owner.startswith('baydoor'):
            owner = 'fixed'
        points = np.array([v.co[:] for v in ob.data.vertices])
        indices = np.array([f.vertices[:] for f in ob.data.polygons])
        groups[owner].append((ob,points,indices))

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
    conflicts = defaultdict(set)
    dimensions = {}
    for frame in range(1,242):
        scene.frame_set(frame)
        seen = [fixed]
        for owner in groups:
            if owner=='fixed':
                continue
            b,bnames = tree(owner)
            for a,anames in seen:
                for i,j in a.overlap(b):
                    conflicts[anames[i]+' / '+bnames[j]].add(frame)
            seen.append((b,bnames))
        if frame in (1,25,49,109,145,169,241):
            points = np.concatenate([pts @ np.array(ob.matrix_world)[:3,:3].T + ob.matrix_world.translation[:]
                                     for blocks in groups.values() for ob,pts,tris in blocks])
            dimensions[frame] = np.ptp(points,axis=0).round(4).tolist()
    scene.frame_set(1)
    return dict(extents_xyz=dimensions,frames=241,intersections={k:sorted(v) for k,v in conflicts.items()})


def check_stations(scene):
    hp = {h['name']:h for h in read('controls.json')['hardpoints']}
    assert set(hp)=={'HpWeapon02','HpWeapon03','HpTurret01','HpTurret02','HpTurret03',
                    'HpEngine01','HpEngine02'}
    assert 'HpWeapon01' not in bpy.data.objects
    result = {}
    scene.frame_set(1)
    for name,h in hp.items():
        if name.startswith('HpEngine'):
            continue
        point = bpy.data.objects[name]
        seat = bpy.data.objects[name+' seat']
        assert point.parent==seat.parent==bpy.data.objects[h['owner']]
        assert (point.location-native(h['values']['Position'])).length<.00001
        normal = point.matrix_world.to_3x3() @ Vector((0,0,1))
        assert (normal-native(h['values']['Orientation'][1::3])).length<.00001
        vertices = [seat.matrix_world @ v.co-point.matrix_world.translation for v in seat.data.vertices]
        cap = [v for v in vertices if abs(v.dot(normal))<.00001]
        assert len(cap)==4 and sum(cap,Vector()).length<.00001
        result[name] = dict(owner=point.parent.name,flight=list(point.matrix_world.translation))
    for frame in range(1,110):
        scene.frame_set(frame)
        for name,entry in result.items():
            point = bpy.data.objects[name]
            pos = point.matrix_world.translation
            flight = Vector(entry['flight'])
            if entry['owner']=='Root':
                assert (pos-flight).length<.00001
            else:
                delta = abs(flight.x)-abs(pos.x)
                assert abs(pos.y-flight.y)+abs(pos.z-flight.z)<.00001
                assert -.00001<=delta<=1.02001
                if frame in (1,49,61,109):
                    assert abs(delta-(1.02 if frame in (49,61) else 0))<.00001
            if frame==49:
                entry['retracted'] = list(pos)
    scene.frame_set(1)
    return result


def studio(scene,points):
    setup = bpy.data.collections.new('Review')
    scene.collection.children.link(setup)
    scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    world = scene.world.node_tree
    bg = world.nodes.get('Background')
    bg.inputs['Color'].default_value = (.58,.61,.68,1)
    bg.inputs['Strength'].default_value = .85
    lightpath = world.nodes.new('ShaderNodeLightPath')
    mix = world.nodes.new('ShaderNodeMixShader')
    wall = world.nodes.new('ShaderNodeBackground')
    wall.inputs['Color'].default_value = (.35,.345,.36,1)
    world.links.new(lightpath.outputs['Is Camera Ray'],mix.inputs[0])
    world.links.new(bg.outputs[0],mix.inputs[1])
    world.links.new(wall.outputs[0],mix.inputs[2])
    world.links.new(mix.outputs[0],world.nodes.get('World Output').inputs[0])
    if THIRD:
        # A work light inside the hold for inspecting its walls with both doors open.
        lamp = bpy.data.lights.new('Bay inspection','AREA')
        lamp.energy = 186
        lamp.shape = 'RECTANGLE'
        lamp.size,lamp.size_y = 1.8,4.1
        lamp.color = (.79,.9,1.)
        light = bpy.data.objects.new(lamp.name,lamp)
        light.location = native((0,3.83,5.04))
        setup.objects.link(light)
    for name,p,power,width,color in [
        ('Key',(-10,16,-11),3600,12,(1,.91,.81)),
        ('Fill',(13,10,-4),2450,10,(.82,.91,1)),
        ('Rim',(2,12,14),4200,8,(1,.96,.91)),
        ('Keel',(-5,-12,1),1000,11,(.74,.84,1))]:
        lamp = bpy.data.lights.new(name,'AREA')
        lamp.energy = power
        lamp.size = width
        lamp.color = color
        light = bpy.data.objects.new(name,lamp)
        setup.objects.link(light)
        light.location = native(p)
        light.rotation_euler = (-light.location).to_track_quat('-Z','Y').to_euler()
    for name,direction,w,h in VIEWS:
        cam = bpy.data.cameras.new(name)
        cam.type = 'ORTHO'
        item = bpy.data.objects.new(name,cam)
        setup.objects.link(item)
        axis = native(direction).normalized()
        rot = (-axis).to_track_quat('-Z','Y')
        if name=='top':
            rot = Quaternion((0,0,1),np.pi)
        frame_points = points
        if THIRD and (name in FRAMES or name=='front'):
            scene.frame_set(49 if name in ('folded','wing_turn','front') else 169)
            extended = [tuple(o.matrix_world @ v.co) for o in scene.objects if o.type=='MESH'
                        and ('wing' in o.parent.name or 'baydoor' in o.parent.name) for v in o.data.vertices]
            frame_points = np.concatenate((points,extended))
            scene.frame_set(1)
        coords = frame_points @ np.array(rot.to_matrix())
        center = (coords.min(0)+coords.max(0))/2
        span = np.ptp(coords,axis=0)
        cam.ortho_scale = max(span[0]/w,span[1]/h)*max(w,h)*1.105
        item.rotation_euler = rot.to_euler()
        item.location = rot @ Vector(center)+axis*45
        if name in ('nose','retracted'):
            item.location = Vector((0,6.36,-.32))+axis*45
            cam.ortho_scale = 15.8
        elif name=='stern':
            item.location = Vector((0,-8.8,.78))+axis*45
            cam.ortho_scale = 12.62
        elif name=='flank':
            item.location = Vector((0,-4.24,1.99))+axis*45
            cam.ortho_scale = 11.47
    setup.hide_viewport = True
    scene.camera = bpy.data.objects['front']
    scene.render.resolution_percentage = 100
    scene.render.resolution_x,scene.render.resolution_y = VIEWS[0][2:]
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 97
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.cycles.samples = 12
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
            if SECOND:
                space.shading.type = 'MATERIAL'
                space.shading.studio_light = 'studio.exr'
                space.shading.studiolight_background_alpha = 0


def motion_preview(scene):
    scene.render.use_persistent_data = True
    scene.cycles.samples = 5
    scene.render.resolution_x,scene.render.resolution_y = 1280,864
    if FOURTH:
        scene.cycles.denoiser = 'OPTIX'
    preview = bpy.data.objects['nose' if FOURTH else 'folded']
    scene.timeline_markers['Flight'].camera = preview
    scene.timeline_markers['Open bay'].camera = bpy.data.objects['open']
    scene.camera = preview
    scene.frame_set(1)
    if hasattr(scene.render.image_settings,'media_type'):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.filepath = str(OUT/'bhf20_motion.mp4')
    bpy.ops.render.render(animation=True)


def main():
    if BLEND.exists() and sha(BLEND)!=read('review.json')['blend_sha256']:
        raise ValueError('Edited working scene. Preserve it and start another revision.')
    data = read('geometry.json')
    if THIRD and 'review' in sys.argv:
        gpu = read('review.json')['gpu']
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure('ship_design')
        scene = bpy.context.scene
        gpu = blender_workspace.configure_cycles_gpu(scene)
        points = assembly(scene,data)
        if THIRD:
            animate(scene)
        studio(scene,points)
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene = bpy.context.scene
    assert blender_workspace.configure_cycles_gpu(scene)==gpu
    meshes = [o for o in scene.objects if o.type=='MESH']
    count = sum(len(o.data.polygons) for o in meshes)
    assert count==read('manifest.json')['triangles']
    assert all(o.data.uv_layers.active and o.data.has_custom_normals for o in meshes)
    assert all(bpy.data.images[m['image']].packed_file for m in data['materials'].values() if m['image'])
    report = dict(gpu=gpu,objects=len(meshes),triangles=count,blend_sha256=sha(BLEND),
                  reopened=True,views=[])
    if THIRD:
        report['motion'] = sweep(scene,meshes)
        print(report['motion']['extents_xyz'],list(report['motion']['intersections']))
        if FOURTH and 'check' in sys.argv and 'review' in sys.argv:
            report['views'] = read('review.json')['views']
    if not SECOND:
        report['cmp_sha256'] = read('manifest.json')['cmp_sha256']
    (OUT/'review.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    if FIFTH:
        report['stations'] = check_stations(scene)
        (OUT/'review.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    if FOURTH:
        scene.render.use_persistent_data = True
        scene.cycles.denoiser = 'OPTIX'
    for name,axis,w,h in VIEWS:
        scene.camera = bpy.data.objects[name]
        scene.render.resolution_x,scene.render.resolution_y = w,h
        if THIRD:
            scene.frame_set(FRAMES.get(name,1))
            if 'check' in sys.argv:
                continue
            if 'draft' in sys.argv:
                scene.cycles.samples = 4
                scene.render.resolution_percentage = 72
        else:
            bpy.data.collections['baydoor_lod1'].hide_render = name=='hold'
        scene.render.filepath = str(OUT/(name+'.jpg'))
        bpy.ops.render.render(write_still=True)
        report['views'].append(name)
        (OUT/'review.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    if THIRD and 'movie' in sys.argv:
        motion_preview(scene)


if __name__=='__main__':
    main()
