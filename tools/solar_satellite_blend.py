"""Editable solar satellite review. Run via blender_workspace.py --topic stations."""
from pathlib import Path
import json
import math
import sys
import bpy
import bmesh
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('stations')
STATIONS = Path(__file__).resolve().parents[1]/'out/stations'
OUT = STATIONS/'solar_satellite/integration_04'
CACHE = STATIONS/'tool_cache/solar_satellite/large'
BLEND = OUT/'solar_satellite_big.blend'
DATA = json.loads((CACHE/'review.json').read_text(encoding='utf8'))
SCALE = DATA['scale']
FL = Matrix.Rotation(math.pi/2,4,'X')
POSES = [
    (1,0,(0,9,18),'Review  01 in   02 half   03 out'),
    (31,0,(0,0,0),'All in  /  rest'),
    (46,45,(0,0,0),'Manual turn'),
    (61,90,(0,0,0),'Trip'),
    (76,45,(0,0,0),'Return'),
    (91,0,(0,0,0),'Released'),
    (121,0,(9,9,9),'Half   /   R45'),
    (151,0,(18,18,18),'Free   /   R54'),
    (181,0,(9,9,9),'Returning'),
    (211,0,(0,0,0),'Seated'),
]
points = {h['name']:h for h in DATA['points']}


def material(name,info):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    shader = nodes['Principled BSDF']
    img = bpy.data.images.load(info['image'],check_existing=True)
    if not img.packed_file:
        img.pack()
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = img
    tex.location = (-650,300)
    nodes.active = tex
    tint = nodes.new('ShaderNodeMixRGB')
    tint.location = (-290,310)
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = 1
    # FL multiplies diffuse colours in texture space. Match them in linear Cycles.
    tint.inputs[2].default_value = (*(c**2.2 for c in info['color']),1)
    m.diffuse_color = (*info['color'],1)
    m.node_tree.links.new(tex.outputs['Color'],tint.inputs[1])
    m.node_tree.links.new(tint.outputs[0],shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value = .58
    shader.inputs['Metallic'].default_value = .19
    if name=='STAWIN2_128':
        m.node_tree.links.new(tint.outputs[0],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value = .55
    return m


def surface(owner,groups,mats):
    me = bpy.data.meshes.new(owner+' | L0')
    ids = {}
    faces,coords,slots = [],[],[]
    for slot,(name,tris) in enumerate(groups.items()):
        me.materials.append(mats[name])
        for tri in tris:
            faces.append([ids.setdefault(tuple(round(v,6) for v in c[:3]),len(ids)) for c in tri])
            coords.extend((c[6],1-c[7]) for c in tri)
            slots.append(slot)
    me.from_pydata(list(ids),[],faces)
    for poly,slot in zip(me.polygons,slots):
        poly.material_index = slot
    layer = me.uv_layers.new(name='Native')
    for loop,coord in zip(layer.data,coords):
        loop.uv = coord
    # Keep the exported diagonals for non-planar facets. Join only coplanar,
    # UV-continuous pairs for editing.
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.join_triangles(bm,faces=list(bm.faces),cmp_uvs=True,cmp_materials=True,
        angle_face_threshold=.00001,angle_shape_threshold=.72)
    bm.to_mesh(me)
    bm.free()
    me.update()
    assert sum(len(f.vertices)-2 for f in me.polygons)==len(faces)
    return me


def link(coll,name,data=None,parent=None):
    ob = bpy.data.objects.new(name,data)
    coll.objects.link(ob)
    ob.parent = parent
    return ob


def piece(scene,owner,prefix,parent=None):
    ob = link(scene.collection,prefix+owner,meshes[owner],parent)
    ob['native_owner'] = owner
    if not parent:
        ob.matrix_world = FL
    for p in DATA['points']:
        if p['owner']!=owner:
            continue
        hp = link(scene.collection,prefix+p['name'],None,ob)
        hp.matrix_basis = Matrix.Translation(p['pos'])@Matrix(p['orientation']).to_4x4()
        hp.empty_display_type = 'ARROWS'
        hp.empty_display_size = .8
        hp.show_name = True
        hp.hide_render = True
    return ob


def core(scene,prefix):
    fixed = piece(scene,'Root',prefix)
    key = piece(scene,'Key',prefix,fixed)
    key.lock_location = key.lock_scale = (True,True,True)
    key.lock_rotation = (True,True,False)
    limit = key.constraints.new('LIMIT_ROTATION')
    limit.name = 'Rev | +Z   -90 to +90'
    limit.owner_space = 'LOCAL'
    limit.use_limit_x = limit.use_limit_y = limit.use_limit_z = True
    limit.min_z = -math.pi/2
    limit.max_z = math.pi/2
    limit.use_transform_limit = True
    return fixed,key


def collision(scene,owner,parent):
    hulls = bpy.data.collections.new('SUR | '+owner)
    scene.collection.children.link(hulls)
    for i,cloud in enumerate(DATA['surfaces'][owner]):
        ids = {}
        faces = [[ids.setdefault(tuple(p),len(ids)) for p in tri] for tri in cloud]
        me = bpy.data.meshes.new(f'{owner} hull {i:03d}')
        me.from_pydata(list(ids),[],faces)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(me)
        bm.free()
        ob = link(hulls,me.name,me,parent)
        ob.display_type = 'WIRE'
        ob.show_in_front = True
        ob.hide_render = True
    hulls.hide_render = hulls.hide_viewport = True


def setup(scene):
    scene.unit_settings.system = 'METRIC'
    scene.render.engine = 'CYCLES'
    device = blender_workspace.configure_cycles_gpu(scene)
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -1.06
    world = bpy.data.worlds.new(scene.name)
    scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    bg = nodes['Background']
    ray = nodes.new('ShaderNodeLightPath')
    mix = nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value = (.58,.65,.76,1)
    mix.inputs[2].default_value = (.049,.062,.091,1)
    links.new(ray.outputs['Is Camera Ray'],mix.inputs[0])
    links.new(mix.outputs[0],bg.inputs['Color'])
    for title,power,pos,color in [
        ('Sun',112000,(-32,48,52),(1,.92,.78)),('Kick',99000,(43,21,-40),(.76,.88,1)),
        ('Bounce',34500,(24,-38,32),(.8,.92,1)),('Back',32000,(-24,-28,-31),(1,.89,.76))]:
        lamp = bpy.data.lights.new(title,'AREA')
        lamp.shape = 'DISK'
        lamp.size = 29*SCALE
        lamp.energy = power*SCALE**2
        lamp.color = color
        light = link(scene.collection,title,lamp)
        light.location = FL@Vector(pos)*SCALE
        light.rotation_euler = light.location.to_track_quat('Z','Y').to_euler()
        light.hide_set(True,view_layer=scene.view_layers[0])
    cam = link(scene.collection,'Study',bpy.data.cameras.new('Ortho'))
    cam.data.type = 'ORTHO'
    cam.hide_set(True,view_layer=scene.view_layers[0])
    scene.camera = cam
    return device


def aim(scene,eye,span,target=(0,0,0),size=(1200,1100)):
    cam = scene.camera
    axis = FL@Vector(eye).normalized()
    cam.location = (FL@Vector(target)+axis*105)*SCALE
    cam.rotation_euler = axis.to_track_quat('Z','Y').to_euler()
    cam.data.ortho_scale = span*SCALE
    scene.render.resolution_x,scene.render.resolution_y = size


def assembly(scene):
    _,key = core(scene,'Fit | ')
    generators = []
    for i in range(1,4):
        hp = points[f'HpGen{i:02}']
        cell = piece(scene,'Generator',f'{i:02} | ')
        cell.matrix_world = FL@Matrix(hp['orientation']).to_4x4()
        generators.append(cell)
    for frame,angle,travel,label in POSES:
        scene.timeline_markers.new(label,frame=frame)
        key.rotation_euler.z = math.radians(angle)
        key.keyframe_insert('rotation_euler',index=2,frame=frame)
        for i,cell in enumerate(generators):
            hp = points[f'HpGen{i+1:02}']
            axis = Vector(hp['pos']).normalized()
            cell.location = FL@(axis*(24*SCALE+travel[i]))
            cell.keyframe_insert('location',frame=frame)
    scene.frame_start = 1
    scene.frame_end = 211
    scene.frame_set(1)
    aim(scene,(-.53,.28,1),77,(-4,3,0))


def collision_check():
    # Use the reopened editable geometry and the collision hulls from the SUR readback.
    for mode in ('render','physics'):
        def surface_at(owner,transform):
            if mode=='render':
                objects = [bpy.data.objects[owner]]
            else:
                objects = bpy.data.collections['SUR | '+owner].objects
            verts,faces = [],[]
            for ob in objects:
                base = len(verts)
                verts.extend(transform@v.co for v in ob.data.vertices)
                faces.extend([base+i for i in p.vertices] for p in ob.data.polygons)
            return BVHTree.FromPolygons(verts,faces)

        fixed = surface_at('Root',Matrix.Identity(4))
        for angle in range(-90,91):
            rot = Matrix.Rotation(math.radians(angle),4,'Z')
            key = surface_at('Key',rot)
            assert not fixed.overlap(key),(mode,angle)
            for name in ('HpKeyA01','HpKeyA02','HpKeyB01','HpKeyB02'):
                p = rot@Vector(points[name]['pos'])
                outward = Vector((0,0,1 if p.z>0 else -1))
                start = p+20*outward
                assert not fixed.ray_cast(start,-outward,20)[0]
                hit = key.ray_cast(start,-outward)[0]
                assert hit is not None and (hit-p).length<.001,(mode,name,angle,hit)
        for i in range(1,4):
            hp = points[f'HpGen{i:02}']
            axis = Vector(hp['pos']).normalized()
            mount = Matrix(hp['orientation']).to_4x4()
            for step in range(25):
                # Exact R36 is intentional pin-to-pin contact. Check 1 mm off the stop.
                centre = axis*(24*SCALE+max(step*.5*SCALE,.001))
                cell = surface_at('Generator',Matrix.Translation(centre)@mount)
                assert not fixed.overlap(cell) and not key.overlap(cell),(mode,i,step)
                start = axis*(50*SCALE)
                foot = cell.ray_cast(start,-axis)[0]
                assert foot is not None and (foot-centre-6*SCALE*axis).length<.001
                stop = fixed.ray_cast(start,-axis)[0]
                assert stop is not None and stop.dot(axis)<=18*SCALE+.001
        print('PASS',mode,'181 angles, 724 grip rays, 75 cell poses',flush=True)


def inspect(scene):
    bpy.context.window.scene = scene
    key = scene.objects['Fit | Key']
    assert key.parent.name=='Fit | Root' and all(key.lock_location)
    assert len(key.constraints)==1 and key.constraints[0].owner_space=='LOCAL'
    for frame,angle,travel,label in POSES:
        scene.frame_set(frame)
        rot = FL@Matrix.Rotation(math.radians(angle),4,'Z')
        assert (key.matrix_world.translation).length<.00001
        for name in ('HpKeyA','HpKeyB','HpKeyA01','HpKeyB02'):
            hp = scene.objects['Fit | '+name]
            assert (hp.matrix_world.translation-rot@Vector(points[name]['pos'])).length<.0001
        for i,d in enumerate(travel,1):
            cell = scene.objects[f'{i:02} | Generator']
            assert cell.data==bpy.data.objects['Generator'].data and not cell.parent
            axis = (FL@Vector(points[f'HpGen{i:02}']['pos'])).normalized()
            for h,offset in [('HpConnect',0),('HpGrip',6*SCALE)]:
                hp = scene.objects[f'{i:02} | '+h]
                assert (hp.matrix_world.translation-axis*(24*SCALE+d+offset)).length<.0001
    for name in ('HpRoot','HpFX01'):
        for prefix,owner in [('Fit | ','Root'),('01 | ','Generator'),('02 | ','Generator'),('03 | ','Generator')]:
            hp = scene.objects[prefix+name]
            assert hp.parent == scene.objects[prefix+owner] and hp.matrix_basis == Matrix.Identity(4)
    for im in bpy.data.images:
        if im.source=='FILE':
            assert im.packed_file, im.name
    scene.frame_set(1)


def render(scene,name,frame,eye,span,target=(0,0,0),size=(1024,1024)):
    bpy.context.window.scene = scene
    scene.frame_set(frame)
    aim(scene,eye,span,target,size)
    scene.render.filepath = str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True,scene=scene.name)


def views(scene,unit,cell):
    render(scene,'turn',61,(0,.07,1),21,(0,0,0),(1120,1120))
    render(scene,'conduits',31,(-1,.11,.21),34,(-3,15,0),(1280,1400))
    render(scene,'flank',31,(1,.11,-.37),34,(3,15,0),(1280,1400))
    render(scene,'assembly',1,(-.52,.23,1),74,(-4,3,0),(1500,1400))
    render(scene,'seated',31,(.38,.22,1),60,(0,4,0),(1200,1120))
    render(scene,'mix_A',1,(0,0,1),75,(-2.6,3,0),(1320,1160))
    render(scene,'mix_B',1,(0,0,-1),75,(-2.6,3,0),(1320,1160))
    for label,sign in [('A',1),('B',-1)]:
        for frame,angle in [(31,0),(46,45),(61,90)]:
            render(scene,f'{label}_{angle}',frame,(0,0,sign),60,(0,5,0),(1200,1080))
    render(unit,'empty',1,(-.42,.34,1),60,(0,4,0))
    render(unit,'bore',1,(.035,1,.04),12,(0,24,0))
    render(unit,'switch',1,(-.69,.33,1),24)
    render(cell,'grip',1,(-.57,.79,.69),17)
    render(cell,'contacts',1,(.57,.79,-.69),17)
    clay = bpy.data.materials.new('Form')
    clay.use_nodes = True
    clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.23,.25,.27,1)
    scene.view_layers[0].material_override = clay
    render(scene,'form',1,(-.52,.23,1),74,(-4,3,0),(1200,1120))


if __name__=='__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if 'render' not in args:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure('stations')
        main = bpy.context.scene
        main.name = '01 | Fit'
        unit = bpy.data.scenes.new('02 | Core')
        cell = bpy.data.scenes.new('03 | Generator')
        mats = {n:material(n,v) for n,v in DATA['palette'].items()}
        meshes = {n:surface(n,g,mats) for n,g in DATA['groups'].items()}
        root,key = core(unit,'')
        collision(unit,'Root',root)
        collision(unit,'Key',key)
        generator = piece(cell,'Generator','')
        collision(cell,'Generator',generator)
        for i,level in enumerate(DATA['lods'],1):
            for owner,groups in level.items():
                scene = cell if owner=='Generator' else unit
                obj = bpy.data.objects.new(f'LOD{i} | {owner}',surface(f'{owner} L{i}',groups,mats))
                obj.parent = scene.objects[owner]
                scene.collection.objects.link(obj)
                obj.hide_viewport = obj.hide_render = True
        devices = [setup(s) for s in (main,unit,cell)]
        assembly(main)
        aim(unit,(-.42,.34,1),60,(0,4,0))
        aim(cell,(-.57,.79,.69),17)
        inspect(main)
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D':
                space = area.spaces.active
                space.overlay.show_overlays = False
                space.shading.color_type = 'TEXTURE'
                space.shading.type = 'MATERIAL'
                space.region_3d.view_distance = 51*SCALE
                space.region_3d.view_rotation = main.camera.rotation_euler.to_quaternion()
                space.region_3d.view_perspective = 'ORTHO'
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    blender_workspace.configure('stations')
    main,unit,cell = sorted(bpy.data.scenes,key=lambda s:s.name)
    devices = [blender_workspace.configure_cycles_gpu(s) for s in (main,unit,cell)]
    inspect(main)
    collision_check()
    checks = dict(angles=181,grip_rays=724,cell_poses=75)
    (OUT/'blend_check.json').write_text(json.dumps(dict(gpu=devices,poses=POSES,packed=True,
        visual=checks,collision=checks),indent=2))
    print('REOPEN PASS',devices,flush=True)
    if 'check' not in args:
        views(main,unit,cell)
    print('SA03 PASS')
