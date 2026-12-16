"""Editable Stuttgart Solar Plant prototype. Use tools/blender_workspace.py --topic stations."""
from pathlib import Path
import math
import csv
import json
import hashlib
import sys
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('stations')
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'out/stations/solar_plant/prototype_03'
INPUT = OUT.parent/'prototype_01/source'
FILE = OUT / 'solar_plant_stuttgart_03.blend'
SRC = json.loads((INPUT/'input.json').read_text('utf8'))
model = json.loads((OUT/'source/geometry.json').read_text('utf8'))
STATS = model['stats']
SCALE = STATS['scale']
CARGO_Z = STATS['cargo_z']
DOCK_Y = STATS['dock_y']
MOUNT = STATS['mount_z']
C = Matrix(((1,0,0),(0,0,-1),(0,1,0)))
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
materials = {}
folders = {}
items = {}
cameras = {
    '01_station':((.67,.17,1),(0,8,48),376,1440,1360,1),
    '02_freight':((.54,.18,1),(0,9,77),210,1480,1140,211),
    '03_dock':((-.52,.19,-1),(0,-4,25),452,1460,1280,873),
    '04_windows':((1,0,0),(0,8,40),382,1160,1420,1),
    '05_door':((0,0,-1),(0,DOCK_Y,0),93,1060,940,1),
    '06_open':((0,0,-1),(0,DOCK_Y,0),93,1060,940,761),
    '07_guide':((.11,.07,1),(0,0,105),80,1060,940,1),
    '08_folded':((0,.258819,.965926),(0,10,51),386,1300,1360,211),
    '09_section':((1,0,0),(0,-36,48),255,1536,1072,211),
    '10_arrival':((-.47,.15,-1),(0,DOCK_Y,0),108,1160,940,870),
    '11_hub':((.86,.24,1),(0,0,100),104,1120,920,211),
    '12_opening':((0,0,-1),(0,DOCK_Y,0),93,1060,940,709),
    '13_face':((0,0,-1),(0,-27,0),230,1160,1250,1),
    '14_side':((1,0,0),(0,-46,42),251,1270,1240,1),
    '15_tunnel':((1,0,0),(0,DOCK_Y,MOUNT),105,1480,1010,831),
    '16_perspective':((.64,.13,-1),(0,-51,20),218,1380,1300,1),
    '17_corner':((-1,-.23,.145),(0,-83,24),137,1260,1080,1),
    '18_trim':((-1,-.12,.025),(-22,-48,38),49,1220,930,1),
    '19_lip':((.87,.05,-1),(0,DOCK_Y,-4),86,1190,960,1),
}


def native(v):
    return C @ Vector(v)


def library(used):
    for name in sorted(used):
        row = SRC['materials'][name]
        mat = bpy.data.materials.new(name)
        if not mat.use_nodes:
            mat.use_nodes = True
        nodes, links = mat.node_tree.nodes,mat.node_tree.links
        bs = nodes.get('Principled BSDF')
        bs.location = (120,100)
        nodes.get('Material Output').location = (490,100)
        bs.inputs['Roughness'].default_value = .72
        color = row['colour']
        if 'glass' in name.lower():
            color = (.03,.105,.17)
            bs.inputs['Roughness'].default_value = .19
        mat.diffuse_color = (*color,1)
        bs.inputs['Base Color'].default_value = mat.diffuse_color
        mat['FL material CRC'] = row['crc']
        mat['FL diffuse'] = row['texture']
        if 'image' in row:
            tex = nodes.new('ShaderNodeTexImage')
            im = bpy.data.images.load(str(INPUT / row['image']),check_existing=True)
            if not im.packed_file:
                im.pack()
            tex.image = im
            tex.location = (-600,100)
            tint = nodes.new('ShaderNodeMixRGB')
            tint.blend_type = 'MULTIPLY'
            tint.inputs[0].default_value = 1
            tint.inputs[2].default_value = (*color,1)
            tint.location = (-190,100)
            links.new(tex.outputs['Color'],tint.inputs[1])
            links.new(tint.outputs[0],bs.inputs['Base Color'])
            if row['kind'].endswith('Et'):
                links.new(tint.outputs[0],bs.inputs['Emission Color'])
                bs.inputs['Emission Strength'].default_value = .55
            nodes.active = tex
        materials[name] = mat


def make(name,section,data,parent=None):
    ob = bpy.data.objects.new(name,data)
    folders[section].objects.link(ob)
    if parent:
        ob.parent = items[parent]
    items[name] = ob
    return ob


def mesh(part):
    name = part['name']
    data = bpy.data.meshes.new(name)
    indices,verts,faces,uv,normals,slots = {},[],[],[],[],[]
    for group in part['groups']:
        mat = materials[group['material']]
        if mat.name not in data.materials:
            data.materials.append(mat)
        slot = data.materials.find(mat.name)
        for tri in group['corners']:
            face = []
            for p in tri:
                key = tuple(round(x,6) for x in p[:3])
                if key not in indices:
                    indices[key] = len(verts)
                    verts.append(native(p[:3]))
                face.append(indices[key])
                uv.extend((p[6],1-p[7]))
                normals.append(native(p[3:6]).normalized())
            assert len(set(face))==3,(name,face)
            faces.append(face)
            slots.append(slot)
    data.from_pydata(verts,[],faces)
    data.update()
    assert len(data.loops)==len(normals)
    data.polygons.foreach_set('material_index',slots)
    data.polygons.foreach_set('use_smooth',[True]*len(faces))
    layer = data.uv_layers.new(name='NativeUV')
    layer.data.foreach_set('uv',np.asarray(uv,dtype=np.float32))
    data.normals_split_custom_set(normals)
    ob = make(name,part['section'],data,part['parent'])
    ob.location = native(part['pos'])
    ob['FL local position'] = list(map(float,part['pos']))
    if 'tilt' in part:
        ob.rotation_euler.x = math.radians(part['tilt'])
    return ob


def move(obj,frame,z,visible=True):
    obj.location.y = -z
    obj.scale = (1,1,1) if visible else (0,0,0)
    obj.keyframe_insert(data_path='location',index=1,frame=frame)
    obj.keyframe_insert(data_path='scale',frame=frame)


def timeline(scene):
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 1001
    for f, label in [(1,'Rest'),(31,'Trade'),(151,'Dispatch'),(211,'Ready'),(301,'Clear'),
                     (391,'Intake'),(421,'Mouth'),(448,'Seated'),(451,'Unfold'),(631,'Restored'),
                     (661,'Dock A'),(711,'Half'),(761,'Open'),(801,'Approach'),(831,'Berthed'),
                     (901,'Close'),(1001,'End')]:
        scene.timeline_markers.new(label,frame=f)
    for start, direction in [(31,'fold'),(451,'unfold')]:
        path = OUT.parent/'full_fold'/f'Sc_solar_{direction}.csv'
        with path.open(encoding='utf-8-sig') as file:
            for row in csv.DictReader(file):
                frame = start+round(30*float(row['time_s']))
                for i in [2,3,4,5]:
                    obj = items[f'solar{i}_lod1']
                    obj.rotation_euler.y = (-1 if i<4 else 1)*float(row[obj.name+'_rad'])
                    obj.keyframe_insert(data_path='rotation_euler',index=1,frame=frame)
    for part in model['pieces']:
        ob = items[part['name']]
        if 'turn' in part:
            ob['Local Rev Z'] = part['turn']
        if 'axis' in part:
            ob.rotation_mode = 'AXIS_ANGLE'
            # The leaf extends 7.04 m beyond the hinge. Retract the hinge
            # just enough to keep that edge behind the lip during the turn.
            for step in range(101):
                angle = step*part['opening']/100
                travel = 7.07*math.sin(angle)+1.84*(1-math.cos(angle))
                ob.location.y = -part['pos'][2]-travel
                ob.rotation_axis_angle = (angle,*native(part['axis']).normalized())
                for f in (661+step,1001-step):
                    ob.keyframe_insert(data_path='location',index=1,frame=f)
                    ob.keyframe_insert(data_path='rotation_axis_angle',index=0,frame=f)
            ob['FL Rev axis'] = part['axis']
            ob['FL stroke seconds'] = part['seconds']
    cargo = items['Test | cargopod_hightech']
    for f,z,on in [(1,61.243,0),(150,61.243,0),(151,61.243,1),(196,79.243,1),
                   (211,85.243,1),(241,85.243,1),(301,156,1),(302,156,0),(330,156,0),
                   (331,156,1),(391,99.243,1),(421,79.243,1),(448,61.243,1),(449,61.243,0)]:
        move(cargo,f,z+CARGO_Z-79.243,on)
    ship = items['Test | li_freighter']
    for f,z,on in [(1,-68,0),(769,-68,0),(770,-68,1),(831,MOUNT,1),(834,MOUNT,0),(840,MOUNT,1),(900,-68,1),(901,-68,0)]:
        move(ship,f,z,on)
    for frame,angle in [(1,math.pi),(837,0)]:
        ship.rotation_euler.z = angle
        ship.keyframe_insert(data_path='rotation_euler',index=2,frame=frame)
    for ob in items.values():
        if not ob.animation_data:
            continue
        action = ob.animation_data.action
        action.name = ob.name + ' | review'
        for layer in action.layers:
            for track in layer.strips:
                for bag in track.channelbags:
                    for curve in bag.fcurves:
                        for k in curve.keyframe_points:
                            hold = curve.data_path=='scale' or (ob==ship and curve.data_path=='rotation_euler')
                            k.interpolation = 'CONSTANT' if hold else 'LINEAR'
    scene.frame_set(1)


def camera(scene,key):
    direction,target,span,w,h,frame = cameras[key]
    ob = items[key]
    scene.frame_set(frame)
    scene.camera = ob
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    return ob


def studio(scene):
    scene.world = bpy.data.worlds.new('Studio | orbital')
    if not scene.world.use_nodes:
        scene.world.use_nodes = True
    nodes = scene.world.node_tree.nodes
    env = nodes.get('Background')
    env.inputs['Color'].default_value = (.61,.70,.86,1)
    env.inputs['Strength'].default_value = .68
    path = nodes.new('ShaderNodeLightPath')
    mix = nodes.new('ShaderNodeMixShader')
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (.038,.051,.072,1)
    links = scene.world.node_tree.links
    links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
    links.new(env.outputs[0],mix.inputs[1])
    links.new(bg.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes.get('World Output').inputs[0])
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.film_transparent = False
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    for name,direction,power,tint in [('Key',(.55,.9,.8),2.65,(1,.93,.84)),
                                        ('Fill',(-.95,.3,-1),2.1,(.88,.93,1)),
                                        ('Rim',(.62,.44,-.8),1.42,(1,.89,.76))]:
        lamp = bpy.data.lights.new(name,'SUN')
        lamp.energy = power
        lamp.angle = .19
        lamp.color = tint
        ob = make(name,'Views',lamp)
        ob.location = native(direction)*260
        ob.rotation_euler = (-ob.location).to_track_quat('-Z','Y').to_euler()
    for key,(direction,target,span,w,h,frame) in cameras.items():
        data = bpy.data.cameras.new(key)
        data.type = 'ORTHO'
        data.ortho_scale = span
        data.clip_end = 2500
        ob = make(key,'Views',data)
        if key in ('09_section','15_tunnel'):
            data.clip_start = 520.013
        ob.location = native(target)+native(direction).normalized()*520
        ob.rotation_euler = (-native(direction)).to_track_quat('-Z','Y').to_euler()
        ob['Review frame'] = frame
    front = camera(scene,'16_perspective')
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != 'VIEW_3D':
                continue
            space = area.spaces.active
            space.shading.type = 'SOLID'
            space.shading.color_type = 'TEXTURE'
            space.shading.light = 'STUDIO'
            space.shading.show_cavity = True
            space.shading.cavity_type = 'WORLD'
            space.overlay.show_overlays = False
            space.clip_end = 5000
            space.region_3d.view_distance = 340
            space.region_3d.view_rotation = front.rotation_euler.to_quaternion()
            space.region_3d.view_location = native(cameras['16_perspective'][1])
            space.region_3d.view_perspective = 'ORTHO'
    for ob in folders['Views'].objects:
        ob.hide_set(True)


def fingerprint():
    h = hashlib.sha256()
    for part in model['pieces']:
        ob = bpy.data.objects[part['name']]
        me = ob.data
        for seq,prop,count,kind in [(me.vertices,'co',3,'f'),(me.loops,'vertex_index',1,'i'),
                                    (me.uv_layers[0].data,'uv',2,'f'),(me.polygons,'material_index',1,'i')]:
            values = np.empty(count*len(seq),dtype=kind)
            seq.foreach_get(prop,values)
            h.update(values.tobytes())
        for mat in me.materials:
            h.update(mat.name.encode('utf8'))
    return h.hexdigest()


def build():
    if FILE.exists():
        old = json.loads((OUT/'review.json').read_text('utf8'))
        if old['blend_sha256'] != hashlib.sha256(FILE.read_bytes()).hexdigest():
            raise RuntimeError('Edited working Blender file. Start a new revision.')
    for path,sha in SRC['hashes'].items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha, path
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    scene.name = 'Solar Plant | Stuttgart 03'
    gpu = blender_workspace.configure_cycles_gpu(scene)
    scene['Render device'] = str(gpu)
    for code,desc in [('Hull','Original shell'),('Fan','Solar array'),('Freight','Cargo channel +Z'),
                      ('Dock','Berth A -Z'),('Doors','Depot | Door 1 only'),('HP','Fixed and moving hardpoints'),
                      ('Test','Scale references | exclude from export'),('Views','Cameras and light')]:
        folder = bpy.data.collections.new(f'{len(folders)+1:02} | {desc}')
        scene.collection.children.link(folder)
        folders[code] = folder
    root = make('Root','Hull',None)
    root.empty_display_size = 1
    root['Uniform source scale'] = SCALE
    root['Variant'] = 'solar_plant_stuttgart'
    library({g['material'] for p in model['pieces'] for g in p['groups']})
    for part in model['pieces']:
        mesh(part)
    for hp in model['points']:
        ob = make(hp['name'],'HP',None,hp['owner'])
        ob.location = native(hp['pos'])
        ob.rotation_euler = (C @ Matrix(hp['orientation']) @ C.transposed()).to_euler()
        ob.empty_display_size = 1.35
        ob.empty_display_type = 'ARROWS'
        ob['Kind'] = hp['kind']
        ob['FL position'] = [float(x) for x in hp['pos']]
        ob['FL orientation'] = [float(x) for v in hp['orientation'] for x in v]
    folders['HP'].hide_viewport = True
    timeline(scene)
    studio(scene)
    notes = bpy.data.texts.new('READ ME | Solar Plant')
    notes.write('Штутгарт / проба 03. Начало в исходной позе, 30 кадров/с.\n'
                'Масштаб станции ×2. Нижняя часть удлинена на 8 м, верхний угол срезан.\n'
                'Створки Depot 1:1 у штатной кромки Solar Plant. Прямой тоннель длиной 42 м.\n'
                'При открытии оси синхронно смещаются вглубь, чтобы створки не задевали фасад.\n'
                'Скрытые края створок заходят в стенку. Осевая зона Ø32 свободна при полном открытии.\n'
                '1 — общий вид. 31–211 — складывание. 211 — выдача. 391–448 — приём.\n'
                '451–631 — раскрытие. 661–761 — док № 1. 801 — подлёт. 831 — корабль в ангаре.\n'
                '901–1001 — закрытие. Порядок показа условный, приводы независимы.\n'
                '07 — проверочные объекты, исключить из экспорта. 06 — точки, включить для правки.\n'
                'В Blender оси FL X,Y,Z соответствуют X,Z,−Y. Один метр на единицу. Все текстуры внутри.\n')
    controls = bpy.data.texts.new('Solar Plant | source and proposed HP.json')
    controls.write(json.dumps(dict(hashes=SRC['hashes'],native=SRC['plant']['hp'],
                             original_joints=SRC['plant']['joints'],proposed=model['points']),indent=2))
    before = fingerprint()
    bpy.ops.wm.save_as_mainfile(filepath=str(FILE),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(FILE),load_ui=False,use_scripts=False)
    blender_workspace.configure('stations')
    assert before == fingerprint()
    return gpu


def check_bore(triangles,y,r,near,far):
    # Intersect against a circumscribed regular prism. Leave one millimetre
    # on the flat end of the bore to exclude the rear cap from the open path.
    centers = np.array([-.00855*SCALE,y,0.])
    t = triangles-centers
    test = (t.min(1)<[r,r,far]).all(1) & (t.max(1)>[-r,-r,near]).all(1)
    t = t[test]
    if not len(t):
        return
    angles = np.arange(96)*math.tau/96
    normals = np.column_stack((np.cos(angles),np.sin(angles),np.zeros(96)))
    normals = np.vstack(([0,0,1.],[0,0,-1.],normals))
    planes = np.array([far,-near]+[r]*96)
    dist = t@normals.T-planes
    for p in t[(dist.min(1)<=0).all(1)]:
        for normal,bound in zip(normals,planes):
            d = p@normal-bound
            if min(d)>0:
                break
            if max(d)<=0:
                continue
            verts = []
            for i in range(len(p)):
                if d[i-1]<=0:
                    verts.append(p[i-1])
                if (d[i-1]<=0)!=(d[i]<=0):
                    verts.append(p[i-1]+(p[i]-p[i-1])*d[i-1]/(d[i-1]-d[i]))
            p = np.array(verts)
        else:
            raise AssertionError(('Obstruction',y,r,p+centers))


def verify(gpu):
    scene = bpy.context.scene
    objs = bpy.data.objects
    report = dict(gpu=gpu,stats=model['stats'],geometry=fingerprint(),reopened=True)
    images = [im for im in bpy.data.images if im.source=='FILE' and im.users]
    assert images and all(im.packed_file for im in images)
    report['packed_images'] = len(images)
    for hp in model['points']:
        ob = objs[hp['name']]
        assert ob.parent.name == hp['owner']
        assert (ob.location-native(hp['pos'])).length<.0001
    report['hardpoints'] = len(model['points'])
    # Compare against source UVs and vertex positions after Blender serialization.
    def read(obj):
        data = obj.data
        pts = np.array([C.transposed()@data.vertices[l.vertex_index].co for l in data.loops])
        uv = np.array([l.uv[:] for l in data.uv_layers[0].data])
        uv[:,1] = 1-uv[:,1]
        return pts.reshape(-1,3,3),uv.reshape(-1,3,2)
    def test_native(original,name,count,with_positions=False):
        expected = np.concatenate(original)
        p,uv = read(objs[name])
        assert count==len(expected)
        assert np.allclose(uv[:count],expected[...,6:8],atol=.000002,rtol=0),name
        if with_positions:
            assert np.allclose(p[:count],expected[...,:3]*SCALE,atol=.00002,rtol=0)
    plant = SRC['plant']['groups']
    original = [np.array(plant[int(i)]['corners'])[idx] for i,idx in model['kept'].items()]
    test_native(original,'Solar Plant | original shell and windows',STATS['unchanged_root_triangles'],True)
    # The front of the reference station, including the circular mouth, stays put.
    for i,idx in model['kept'].items():
        c = np.array(plant[int(i)]['corners'])
        mask = (c[...,2].min(axis=1)<-1.6)&(c[...,1].min(axis=1)<-20)
        assert set(np.flatnonzero(mask)).issubset(idx)
    # The upper rear panel is shortened by the mitre. The lower stays intact.
    p,uv = read(objs['Plant | rear plates'])
    rear = np.array(plant[6]['corners'])[[60,61,66,67,68,69,74,75]]
    kept = rear[...,1]<-26
    assert np.allclose(p[84:92][kept],rear[...,:3][kept]*SCALE+[0,0,STATS['rear_extension']],atol=.00002)
    assert np.allclose(uv[84:92][kept],rear[...,6:8][kept],atol=.000002)
    for i in range(5):
        first = 13+2*i
        name = f'solar{i+1}_lod1'
        test_native([np.array(g['corners']) for g in plant[first:first+2]], name,
                    model['stats'][name]['native_triangles'])
    for i in range(4):
        first = 20+3*i
        door = f'door_port{i+1}_lod1'
        original = [np.array(g['corners']) for g in SRC['depot']['groups'][first:first+3]]
        test_native(original,door,32)
        points,_ = read(objs[door])
        target = np.concatenate(original)[..., [2,1,0]]*[1,1,-1]
        delta = (points-target).reshape(-1,3)
        assert np.ptp(delta,axis=0).max()<.00002
    pipe,uv = read(objs['Plant | straight hangar'])
    stock = np.array(plant[0]['corners'])
    assert np.allclose(pipe[:36,:,:2],pipe[36:72,:,:2],atol=.00002)
    assert np.allclose(uv[:36],stock[18:,:,6:8],atol=.000002)
    assert np.allclose(uv[72:],stock[:18,:,6:8],atol=.000002)
    assert np.allclose(np.ptp(pipe[:,:,2]),STATS['tube_length'],atol=.0001)
    assert np.allclose(np.ptp(pipe[:,:,0]),np.ptp(stock[:,:,0])*SCALE,atol=.0001)
    report['door_scale'] = 1.
    report['verified_native'] = dict(root_positions_and_uv=STATS['unchanged_root_triangles'],rear_plates=STATS['rear_translated_triangles'],fan_uv=520,door_uv=128)
    def tree(obj):
        return BVHTree.FromPolygons([obj.matrix_world@v.co for v in obj.data.vertices],
                                    [p.vertices[:] for p in obj.data.polygons],all_triangles=True)
    groups = {p['name']:p['section'] for p in model['pieces']}
    def positioned(names):
        pieces = []
        for name in names:
            ob = objs[name]
            mat = C.transposed().to_4x4() @ ob.matrix_world
            coords = np.array([mat@v.co for v in ob.data.vertices])
            pieces.append(coords[[loop.vertex_index for loop in ob.data.loops]].reshape(-1,3,3))
        return np.concatenate(pieces)
    moving = [name for name in groups if groups[name]=='Doors' or name.startswith(('solar1_','solar2_','solar3_','solar4_','solar5_','Bearing | web'))]
    fixed = {name:tree(objs[name]) for name in groups if name not in moving and groups[name]!='Test'}
    scene.frame_set(1)
    closed = positioned([k for k in groups if groups[k]=='Doors'])
    outer = np.hypot(closed[...,0]+.00855*SCALE,closed[...,1]-DOCK_Y)>18
    clearance = float(closed[...,2][outer].min()-STATS['lip_z'])
    assert 0<clearance<.02,clearance
    report['door_lip_clearance'] = clearance
    check_bore(positioned(fixed),-.134*SCALE,8.,CARGO_Z-35.999,205)
    check_bore(positioned(fixed),DOCK_Y,19.48,-140,STATS['tube_z'][1]-.001)
    conflicts = {}
    def check(a,b,one,two,frame):
        hits = one.overlap(two)
        if hits:
            item = conflicts.setdefault(a+' / '+b,dict(first=frame,faces=hits[:3],samples=0))
            item.update(last=frame,samples=item['samples']+1)
    for f in [*range(31,212,3),*range(661,762)]:
        scene.frame_set(f)
        isdoor = f>600
        parts = {k:tree(objs[k]) for k in moving if (groups[k]=='Doors')==isdoor}
        if not isdoor:
            check_bore(positioned(parts),-.134*SCALE,8.,CARGO_Z-35.999,205)
        for name,one in parts.items():
            for n,two in fixed.items():
                check(name,n,one,two,f)
            for n,two in parts.items():
                if n>=name or objs[name].parent==objs[n] or objs[n].parent==objs[name]:
                    continue
                check(name,n,one,two,f)
        if f==211:
            for i in range(1,6):
                item = objs[f'solar{i}_lod1']
                m = objs['solar_poly_lod1'].matrix_world.inverted() @ item.matrix_world
                xy = [C.transposed() @ (m @ v.co) for v in item.data.vertices]
                angle = [math.degrees(math.atan2(p.x,p.y)) for p in xy]
                assert abs(min(angle)+20)<.001 and abs(max(angle)-20)<.001
        if f==761:
            fixed.update(parts)
            check_bore(positioned(fixed),DOCK_Y,16.,-140,STATS['tube_z'][1]-.001)
    report['clear_bores'] = dict(cargo_diameter=16,cargo_depth=36,clear_open_diameter=32,
                                  tube_diameter=STATS['tube_diameter_flats'],tube_depth=STATS['tube_length'],method='96 tangent planes in Blender space')
    for f in [*range(151,302,3),*range(331,449,3),*range(770,834,2),831,*range(840,901,2)]:
        scene.frame_set(f)
        test = 'Test | li_freighter' if f>=770 else 'Test | cargopod_hightech'
        one = tree(objs[test])
        for n,two in fixed.items():
            check(test,n,one,two,f)
        if f<600:
            for n in moving:
                if groups[n]!='Doors':
                    check(test,n,one,tree(objs[n]),f)
    report['overlaps'] = conflicts
    # Keep the actual pair list, including full-sized door edges intentionally
    # seated through the inner cylindrical lining. Never allow a hull or glass hit.
    intended = {f'door_port{i}_lod1 / Plant | straight hangar' for i in range(1,5)}
    report['liner_contacts'] = sorted(intended.intersection(conflicts))
    report['unexpected_contacts'] = sorted(set(conflicts)-intended)
    report['test_conditions'] = 'Rest meshes and sampled Blender poses. Bare li_freighter, unscaled pod_hightech. No in-game testing.'
    report['fold_samples'] = 61
    report['dock_samples'] = 101
    report['blend_sha256'] = hashlib.sha256(FILE.read_bytes()).hexdigest()
    (OUT/'review.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('OVERLAPS',json.dumps(conflicts)[:2200],flush=True)
    assert not report['unexpected_contacts']


def section():
    # A disposable cutaway for the review PNG. Keep the references whole and
    # cut the station physically so the studio lights reach inside both bays.
    import bmesh
    scene = bpy.context.scene
    scene.camera.data.clip_start = .1
    # Freeze the open door locations as well as their angles, even when
    # rendering the combined cargo view first.
    frame = scene.frame_current
    scene.frame_set(831)
    ship = items['Test | li_freighter']
    ship.animation_data_clear()
    ship.scale = (1,1,1)
    ship.location = native((-.00855*SCALE,DOCK_Y,MOUNT))
    for i in range(1,5):
        door = items[f'door_port{i}_lod1']
        door.animation_data_clear()
        door.rotation_axis_angle[0] = math.pi/2
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    dark = bpy.data.materials.new('Section | hull')
    dark.diffuse_color = (.055,.082,.113,1.)
    if not dark.use_nodes:
        dark.use_nodes = True
    shader = dark.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = dark.diffuse_color
    shader.inputs['Roughness'].default_value = .82
    for p in model['pieces']:
        if p['section']=='Test':
            continue
        ob = items[p['name']]
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        transform = ob.matrix_world
        bm.transform(transform)
        bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                             plane_co=(-.00855*SCALE,0,0),plane_no=(1,0,0),clear_outer=True,dist=.0001)
        bm.transform(transform.inverted())
        bm.to_mesh(ob.data)
        bm.free()
        if p['section'] in ('Hull','Fan'):
            for j in range(len(ob.data.materials)):
                ob.data.materials[j] = dark
    lamp = bpy.data.lights.new('Section | fill','SUN')
    lamp.energy = 2.4
    lamp.angle = .12
    ob = bpy.data.objects.new(lamp.name,lamp)
    scene.collection.objects.link(ob)
    ob.rotation_euler = Vector((-1,.15,-.4)).to_track_quat('-Z','Y').to_euler()


def render(keys, clay=False):
    scene = bpy.context.scene
    items.update({ob.name:ob for ob in scene.objects})
    blender_workspace.configure_cycles_gpu(scene)
    if clay:
        # A neutral silhouette check in the same views, only in memory.
        for name, color in [('Station',(.34,.38,.42,1)),('References',(.59,.37,.17,1))]:
            mat = bpy.data.materials.new(name)
            if not mat.use_nodes:
                mat.use_nodes = True
            shader = mat.node_tree.nodes.get('Principled BSDF')
            shader.inputs['Base Color'].default_value = color
            shader.inputs['Roughness'].default_value = .78
            for p in model['pieces']:
                if (p['section']=='Test') == (name=='References'):
                    slots = items[p['name']].data.materials
                    for j in range(len(slots)):
                        slots[j] = mat
    cut = False
    for key in sorted(keys,key=lambda k:k in ('09_section','15_tunnel')):
        camera(scene,key)
        if key in ('09_section','15_tunnel'):
            scene.camera.data.clip_start = .1
            if not cut:
                section()
                cut = True
        filename = key+'_clay' if clay else key
        scene.render.filepath = str(OUT/(filename+'.png'))
        bpy.ops.render.render(write_still=True)
        print('RENDERED',filename,flush=True)


if ARGS and ARGS[0] in ('render','clay'):
    bpy.ops.wm.open_mainfile(filepath=str(FILE),load_ui=False,use_scripts=False)
    blender_workspace.configure('stations')
    render(ARGS[1:],clay=ARGS[0]=='clay')
else:
    gpu = build()
    verify(gpu)
    if ARGS:
        render(ARGS)
