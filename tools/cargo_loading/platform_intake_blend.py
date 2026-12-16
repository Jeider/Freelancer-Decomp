"""Editable station and insertion study. Launch with the stations Blender wrapper."""
from pathlib import Path
import hashlib
import json
import math
import sys
import blender_workspace
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

blender_workspace.configure('stations')
OUT = Path(__file__).resolve().parents[2] / 'out/cargo_loading/route/manufacturing_platform/intake_02'
SCENE = OUT / 'manufacturing_platform_cargo.blend'
REVIEW = OUT / 'review'
CHECK = OUT / 'blend.json'
source = json.loads((REVIEW/'scene.json').read_text())
C = Matrix(((1,0,0),(0,0,-1),(0,1,0)))
center = C @ Vector(source['center'])
DRUM = 'quarters_lod1'
frames = [1, 23, 45, 54, 60, 67, 72, 76, 80, 82, 84, 86, 88, 90, 92, 94, 100]
materials = {}


def digest():
    return hashlib.sha256(SCENE.read_bytes()).hexdigest()


def palette():
    for mid, row in source['materials'].items():
        mat = bpy.data.materials.new(row['name'])
        materials[int(mid)] = mat
        mat['FL diffuse'] = row['texture']
        mat['FL CRC'] = mid
        if not mat.use_nodes:
            mat.use_nodes = True
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        bs = nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value = .66
        color = row['colour'] + [1]
        if not row['texture']:
            bs.inputs['Base Color'].default_value = (.035,.1,.15,1)
            continue
        tx = nodes.new('ShaderNodeTexImage')
        tx.image = bpy.data.images.load(str(REVIEW/(mid+'.png')))
        tx.image.pack()
        tx.location = (-640,180)
        tint = nodes.new('ShaderNodeMixRGB')
        tint.blend_type = 'MULTIPLY'
        tint.inputs[0].default_value = 1
        tint.inputs[2].default_value = color
        tint.location = (-295,150)
        links.new(tx.outputs[0],tint.inputs[1])
        links.new(tint.outputs[0],bs.inputs['Base Color'])
        if row['kind'].endswith('Et'):
            links.new(tint.outputs[0],bs.inputs['Emission Color'])
            bs.inputs['Emission Strength'].default_value = .58


def surface(name, groups):
    mesh = bpy.data.meshes.new(name)
    ids, vertices, faces, slots, uv, normals = {}, [], [], [], [], []
    for group in groups:
        mat = materials[group['material']]
        if mat.name not in mesh.materials:
            mesh.materials.append(mat)
        for tri in group['corners']:
            face = []
            for p in tri:
                key = tuple(p[:3])
                if key not in ids:
                    ids[key] = len(vertices)
                    vertices.append(C @ Vector(key))
                face.append(ids[key])
                uv.extend((p[6],1-p[7]))
                normals.append((C @ Vector(p[3:6])).normalized())
            faces.append(face)
            slots.append(mesh.materials.find(mat.name))
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    assert len(mesh.loops) == len(normals)
    mesh.polygons.foreach_set('material_index',slots)
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    mesh.uv_layers.new(name='NativeUV').data.foreach_set('uv',np.array(uv,dtype=np.float32))
    mesh.normals_split_custom_set(normals)
    return mesh


def make(name,collection,data=None,parent=None):
    ob = bpy.data.objects.new(name, data)
    bpy.data.collections[collection].objects.link(ob)
    ob.parent = parent
    return ob


def setup(scene):
    scene.world = bpy.data.worlds.new('Orbital studio')
    if not scene.world.use_nodes:
        scene.world.use_nodes = True
    nodes = scene.world.node_tree.nodes
    env = nodes.get('Background')
    env.inputs['Color'].default_value = (.67,.76,1,1)
    env.inputs['Strength'].default_value = .56
    path = nodes.new('ShaderNodeLightPath')
    mix = nodes.new('ShaderNodeMixShader')
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (.012,.023,.047,1)
    links = scene.world.node_tree.links
    links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
    links.new(env.outputs[0],mix.inputs[1])
    links.new(bg.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes.get('World Output').inputs[0])
    for name,direction,power,tint in [('Key',(-.74,.94,-.44),3.7,(1,.91,.77)),
                                      ('Fill',(.8,.21,-.37),2.65,(.81,.91,1)),
                                      ('Rim',(.21,.32,1),2.2,(.9,.94,1))]:
        lamp = bpy.data.lights.new(name,'SUN')
        lamp.energy = power
        lamp.angle = .22
        lamp.color = tint
        ob = make(name,'Studio',lamp)
        ob.location = (C @ Vector(direction))*360
        ob.rotation_euler = (-ob.location).to_track_quat('-Z','Y').to_euler()
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 101
    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.camera = make('Inspection','Studio',bpy.data.cameras.new('Inspection'))
    scene.camera.data.clip_end = 5000


def camera(scene, target, direction, span, width=1200):
    ob = scene.camera
    focus = center + C @ Vector(target)
    ob.location = focus + (C @ Vector(direction)).normalized()*760
    ob.rotation_euler = (focus-ob.location).to_track_quat('-Z','Y').to_euler()
    ob.data.type = 'ORTHO'
    ob.data.ortho_scale = span
    scene.render.resolution_x = width
    scene.render.resolution_y = width*2//3


def build():
    if SCENE.exists():
        assert CHECK.exists() and digest() == json.loads(CHECK.read_text())['sha256']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    setup_names = ('Rig','LOD0','LOD1','LOD2','Reference','Freight','Racks','Studio')
    for name in setup_names:
        collection = bpy.data.collections.new(name)
        scene.collection.children.link(collection)
        collection.hide_render = collection.hide_viewport = name in ('Reference','LOD1','LOD2')
    palette()
    root = make('Root','Rig')
    drum = make(DRUM,'Rig',parent=root)
    drum.location = center
    for name,levels in source['levels'].items():
        for i,groups in enumerate(levels):
            label = name+' LOD'+str(i)
            make(label,'LOD'+str(i),surface(label,groups),scene.objects[name])
    make('Original cap','Reference',surface('Original',source['original']),drum)
    for name,hp in source['points'].items():
        obj = make(name,'Rig',parent=scene.objects[hp['owner']])
        obj.location = C @ Vector(hp['position'])
        obj.rotation_euler = (C @ Matrix(hp['rotation']) @ C.transposed()).to_euler()
        obj.empty_display_type = 'ARROWS'
        obj.empty_display_size = 1.6
        obj['FL HP type'] = hp['kind']
    for key in ('model','points','controls'):
        bpy.data.texts.new(key+'.json').write(json.dumps(source[key],indent=2))
    setup(scene)
    rack = source['pods']['pod_refinedmats']
    goods = surface('Cargo | scrap metal',rack['groups'])
    for i in range(1,9):
        obj = make(f'Loadout {i:02}','Racks',goods,scene.objects[f'HpCargo{i:02}'])
        obj.location = -(C @ Vector(rack['connect']))
    water = surface('Cargo | water',source['pods']['pod_rawmats']['groups'])
    # After alignment the route runs the two legs in 2.2 s and 1.1 s.
    # Sample the same smoothstep as CargoLoadingMath::dispatchPose.
    for side in ('01','02'):
        hp = scene.objects['HpFoundry'+side]
        pod = make('Delivery '+side,'Freight',water,root)
        pod.rotation_euler = hp.rotation_euler
        mouth = scene.objects[hp.name+'_inside']
        hidden = scene.objects[hp.name+'_hidden']
        for frame in range(1,101):
            if frame <= 67:
                start, end = hp, mouth
                t = (frame-1)/66
            else:
                start, end = mouth, hidden
                t = (frame-67)/33
            pod.location = start.location.lerp(end.location, t*t*(3-2*t))
            pod.keyframe_insert(data_path='location',frame=frame)
        for frame,consumed in [(100,False),(101,True)]:
            pod.hide_render = pod.hide_viewport = consumed
            pod.keyframe_insert(data_path='hide_render',frame=frame)
            pod.keyframe_insert(data_path='hide_viewport',frame=frame)
    scene.timeline_markers.new('Consumed',frame=101)
    for frame,label in [(1,'Aligned'),(67,'Entrance'),(100,'Inside')]:
        scene.timeline_markers.new(label,frame=frame)
        drum.rotation_euler.x = -(frame-1)*math.tau/300
        drum.keyframe_insert(data_path='rotation_euler',frame=frame)
    for action in bpy.data.actions:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for k in curve.keyframe_points:
                            k.interpolation = 'LINEAR'
    scene.frame_set(67)
    camera(scene,(-94,0,0),(-1,.27,-.82),104)
    bpy.ops.wm.save_as_mainfile(filepath=str(SCENE), compress=True)
    CHECK.write_text(json.dumps(dict(sha256=digest(),gpu=gpu,model=source['model']['sha256']),indent=2))


def hidden_cargo(scene):
    # Rays outwards from the load just before removal.
    # Include the static bearing through the gap between the rotating halves.
    from mathutils.bvhtree import BVHTree
    counts = []
    scene.frame_set(100)
    for level in range(3):
        vertices, triangles = [], []
        for part in ('Root', DRUM):
            obj = scene.objects[part+' LOD'+str(level)]
            first = len(vertices)
            # The hidden LOD collections are outside the evaluated view
            # layer. All three native meshes are local to the same part.
            world = scene.objects[part].matrix_world @ obj.matrix_basis
            vertices.extend(world @ p.co - center for p in obj.data.vertices)
            triangles.extend([first+v for v in face.vertices] for face in obj.data.polygons)
        tree = BVHTree.FromPolygons(vertices,triangles,all_triangles=True)
        for side in (-1,1):
            misses = total = 0
            for x in (16,32,48):
                for i in range(8):
                    target = Vector((side*x,7.3*math.sin(i*math.pi/4),7.3*math.cos(i*math.pi/4)))
                    for j in range(512):
                        u = 2*(j+.5)/512-1
                        r = math.sqrt(1-u*u)
                        d = Vector((u,r*math.sin(j*2.39996),r*math.cos(j*2.39996)))
                        total += 1
                        if tree.ray_cast(target,d,500)[0] is None:
                            misses += 1
            counts.append(dict(level=level,side=side,rays=total,open=misses))
    print('Occlusion',counts,flush=True)
    return counts


def review():
    bpy.ops.wm.open_mainfile(filepath=str(SCENE),load_ui=False,use_scripts=False)
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    record = json.loads(CHECK.read_text())
    assert record['sha256'] == digest() and record['model'] == source['model']['sha256']
    record['gpu'] = blender_workspace.configure_cycles_gpu(scene)
    for name,hp in source['points'].items():
        ob = scene.objects[name]
        assert ob.parent.name == hp['owner'] and (ob.location - C @ Vector(hp['position'])).length < .0001
    for name,levels in source['levels'].items():
        for i,groups in enumerate(levels):
            data = scene.objects[name+' LOD'+str(i)].data
            assert len(data.polygons) == sum(len(g['corners']) for g in groups)
            assert data.uv_layers['NativeUV']
    for frame,suffix in [(1,''),(67,'_inside'),(100,'_hidden')]:
        scene.frame_set(frame)
        for side in ('01','02'):
            target = scene.objects['HpFoundry'+side+suffix]
            assert (scene.objects['Delivery '+side].location-target.location).length < .001
    for side in ('01','02'):
        pod = scene.objects['Delivery '+side]
        assert not pod.hide_render
        coords = [abs((pod.matrix_world @ v.co - center).x) for v in pod.data.vertices]
        assert max(coords) < 55.9
    scene.frame_set(101)
    assert all(scene.objects['Delivery '+s].hide_render for s in ('01','02'))
    record.update(reopened=True, hp=64, levels=3, feed=frames, visibility=hidden_cargo(scene))
    assert not any(test['open'] for test in record['visibility'])
    CHECK.write_text(json.dumps(record,indent=2))
    if '--check-only' in sys.argv:
        return
    def render(name,frame=1):
        scene.frame_set(frame)
        scene.render.filepath = str(OUT/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    incoming = bpy.data.collections['Freight']
    old = bpy.data.collections['Reference']
    drum = scene.objects[DRUM+' LOD0']
    incoming.hide_render = True
    camera(scene,(-93,0,0),(-1,.14,-.27),81)
    render('mouth')
    drum.hide_render = True
    old.hide_render = False
    render('original')
    old.hide_render = True
    drum.hide_render = False
    for level in ('LOD1','LOD2'):
        bpy.data.collections['LOD0'].hide_render = True
        bpy.data.collections[level].hide_render = False
        render(level.lower())
        bpy.data.collections[level].hide_render = True
        bpy.data.collections['LOD0'].hide_render = False
    camera(scene,(89,0,0),(1,.19,-.45),100)
    render('second')
    lamp = bpy.data.lights.new('Inspection light','POINT')
    lamp.energy = 3200
    lamp.shadow_soft_size = 3
    light = make(lamp.name,'Studio',lamp)
    light.location = center + C @ Vector((-78,2,-1))
    camera(scene,(-63,0,0),(-1,.018,-.015),35)
    render('bottom')
    cam = scene.camera
    cam.data.type = 'PERSP'
    cam.data.lens = 20
    cam.location = center + C @ Vector((-91,1.3,-4.7))
    focus = center + C @ Vector((-72,0,4))
    cam.rotation_euler = (focus-cam.location).to_track_quat('-Z','Y').to_euler()
    render('lining')
    light.hide_render = True
    incoming.hide_render = False
    camera(scene,(30,9,119),(-1,.48,-.78),573)
    render('station',67)
    if '--inspection' in sys.argv:
        return
    camera(scene,(-94,0,0),(-1,.115,-.175),81)
    for frame in frames:
        render(f'pod_{frame:03}',frame)
    # Temporary section through the axis, after reopening the intact working file.
    scene.objects['Root LOD0'].hide_render = True
    bpy.data.collections['Racks'].hide_render = True
    scene.frame_set(100)
    bm = bmesh.new()
    bm.from_mesh(drum.data)
    normal = drum.matrix_world.to_3x3().inverted() @ (C @ Vector((0,0,-1)))
    bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                           plane_co=(0,0,0),plane_no=normal,clear_outer=True)
    bm.to_mesh(drum.data)
    bm.free()
    camera(scene,(-60,0,0),(-.09,.055,-1),111)
    for frame in (67, 78, 82, 86, 90, 94, 100):
        render(f'cut_{frame:03}',frame)
    # Include the fixed section between the rotating halves in the cutaway.
    root = scene.objects['Root LOD0']
    root.hide_render = False
    bm = bmesh.new()
    bm.from_mesh(root.data)
    bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                           plane_co=center,plane_no=C @ Vector((0,0,-1)),clear_outer=True)
    bm.to_mesh(root.data)
    bm.free()
    camera(scene,(0,0,0),(0,.065,-1),220)
    render('both',100)


if '--render-only' not in sys.argv:
    build()
review()
