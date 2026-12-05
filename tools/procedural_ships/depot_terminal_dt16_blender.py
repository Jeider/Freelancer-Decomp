"""DT16 first editable native-donor prototype and unscaled cargo motion study."""
import sys
import json
import math
import hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure, configure_cycles_gpu
configure('ship_design')
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = HERE.parents[1]
TOPIC = ROOT / 'out/ship_design/depot_terminal'
OUT = TOPIC / 'prototypes/dt16_01'
INPUT = json.loads((OUT/'native_input.json').read_text('utf8'))
PLAN = INPUT['plan']
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
TURN = Matrix(((0, 0, 1), (0, 1, 0), (-1, 0, 0)))
NATIVE = {}
STATION = []


def write(name, data):
    (OUT/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def material(name, colour):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*colour, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*colour, 1)
    shader.inputs['Roughness'].default_value = .7
    return mat


def native_materials():
    for key, row in INPUT['materials'].items():
        mat = material(row['name'], row['colour'])
        mat['native_material_crc'] = key
        mat['native_texture'] = row['texture']
        mat['external_library'] = 'solar/solar_mat_dockable02.mat' if not row['name'].lower().startswith('crg') else 'native cargo'
        if row['image']:
            nodes, links = mat.node_tree.nodes, mat.node_tree.links
            image = nodes.new('ShaderNodeTexImage')
            image.image = bpy.data.images.load(row['image'], check_existing=True)
            image.image.pack()
            multiply = nodes.new('ShaderNodeMixRGB')
            multiply.blend_type = 'MULTIPLY'
            multiply.inputs[0].default_value = 1
            multiply.inputs[2].default_value = (*row['colour'], 1)
            links.new(image.outputs['Color'], multiply.inputs[1])
            links.new(multiply.outputs[0], nodes.get('Principled BSDF').inputs['Base Color'])
        NATIVE[int(key)] = mat


def mesh(name, points, faces, mat, collection=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata([C @ Vector(p) for p in points], [], faces)
    data.materials.append(mat)
    data.update()
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    obj = bpy.data.objects.new(name, data)
    (collection or bpy.context.scene.collection).objects.link(obj)
    STATION.append(obj)
    return obj


def native_mesh(name, groups):
    points, faces, uv, normals, face_mats, ids, lookup = [], [], [], [], [], [], {}
    for group in groups:
        mid = group['material']
        if mid not in ids:
            ids.append(mid)
        for tri in group['corners']:
            face = []
            for corner in tri:
                key = tuple(corner[:3])
                if key not in lookup:
                    lookup[key] = len(points)
                    points.append(C @ Vector(key))
                face.append(lookup[key])
                uv.append((corner[6], 1-corner[7]))
                normals.append(C @ Vector(corner[3:6]))
            faces.append(face)
            face_mats.append(ids.index(mid))
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    for mid in ids:
        data.materials.append(NATIVE[mid])
    layer = data.uv_layers.new(name='NativeUV')
    for loop, value in zip(layer.data, uv):
        loop.uv = value
    for face, index in zip(data.polygons, face_mats):
        face.material_index = index
        face.use_smooth = True
    data.normals_split_custom_set(normals)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj['native_uv_unchanged'] = True
    return obj


def octagon(x0, x1, z0, z1, bevel, y):
    return [(x0+bevel,y,z0),(x1-bevel,y,z0),(x1,y,z0+bevel),(x1,y,z1-bevel),
        (x1-bevel,y,z1),(x0+bevel,y,z1),(x0,y,z1-bevel),(x0,y,z0+bevel)]


def loft(name, sections, mat):
    points = [p for section in sections for p in section]
    n = len(sections[0])
    faces = [list(range(n-1,-1,-1)), list(range((len(sections)-1)*n,len(points)))]
    for k in range(len(sections)-1):
        for j in range(n):
            q = (j+1)%n
            faces.append([k*n+j,k*n+q,(k+1)*n+q,(k+1)*n+j])
    return mesh(name,points,faces,mat)


def box(name, low, high, mat):
    x0,y0,z0 = low
    x1,y1,z1 = high
    return mesh(name,[(x,y,z) for z in (z0,z1) for y in (y0,y1) for x in (x0,x1)],
        [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],mat)


def cut(body, cutter):
    bpy.context.view_layer.objects.active = body
    mod = body.modifiers.new('Actual cargo passage', 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    STATION.remove(cutter)
    bpy.data.objects.remove(cutter, do_unlink=True)


def project_uv(obj, tile=12):
    """Draft native-scale planar fields. Native copied parts bypass this mapping."""
    layer = obj.data.uv_layers.new(name='PrototypeUV') if not obj.data.uv_layers else obj.data.uv_layers.active
    for poly in obj.data.polygons:
        normal = C.transposed() @ poly.normal
        axis = max(range(3), key=lambda k: abs(normal[k]))
        axes = [i for i in range(3) if i != axis]
        for index in poly.loop_indices:
            p = C.transposed() @ obj.data.vertices[obj.data.loops[index].vertex_index].co
            layer.data[index].uv = (p[axes[0]]/tile, p[axes[1]]/tile)


def surface_panel(name, x0, x1, z0, z1, y, mat):
    obj = loft(name,[octagon(x0,x1,z0,z1,min(1.3,(x1-x0)/5,(z1-z0)/5),y),
        octagon(x0+.25,x1-.25,z0+.25,z1-.25,min(1.1,(x1-x0)/6,(z1-z0)/6),y+.3)],mat)
    project_uv(obj,16)
    return obj


def build_body():
    w, d = PLAN['body']['width']/2, PLAN['body']['depth']/2
    pale, dark = NATIVE[4222307982], NATIVE[3814566199]
    body = loft('Terminal | cargo hull', [octagon(-w+6,w-6,-d+6,d-6,13,0),
        octagon(-w,w,-d,d,18,-4), octagon(-w,w,-d,d,18,-14),
        octagon(-w+6,w-6,-d+6,d-6,13,-20)], pale)
    for bay in PLAN['bays']:
        x0,x1 = bay['opening_x']
        z0,z1 = bay['opening_z']
        cut(body,box('Temporary mouth', (x0,-18,z0),(x1,2,z1),dark))
        cx = bay['hidden_center'][0]
        half = PLAN['cargo']['conservative_half_station'][0]
        low, high = min(x0,cx-half-.1), max(x1,cx+half+.1)
        width = PLAN['cargo_path']['hidden_channel_width']/2
        cut(body,box('Temporary covered channel',(low,-18,bay['z_center']-width),
            (high,-3,bay['z_center']+width),dark))
    # Exterior service niches, clear of the cargo shafts and lateral channels.
    for side in (-1,1):
        for i,(z0,z1) in enumerate(((-42,-9),(9,42))):
            xa,xb = sorted((side*(w-1.6),side*(w+1)))
            cut(body,box('Temporary service inset',(xa,-12,z0),(xb,-6,z1),dark))
            xa,xb = sorted((side*(w-1.65),side*(w-1.5)))
            inset = box(f'Service backing {side} {i}',(xa,-11.8,z0+.2),(xb,-6.2,z1-.2),NATIVE[518699347])
            project_uv(inset,9)
    project_uv(body,17)
    body.data.materials.append(NATIVE[3814566199])
    for face in body.data.polygons:
        points=[C.transposed()@body.data.vertices[i].co for i in face.vertices]
        if all(abs(p.x)<65.2 and -34.1<p.z<46.2 and -.01>=p.y>=-18.01 for p in points) and any(p.y<-.1 for p in points):
            face.material_index=1
    # Rim strips remain outside the exact opening. No ledge crosses the cargo path.
    for bay in PLAN['bays']:
        x0,x1=bay['opening_x'];z0,z1=bay['opening_z']
        for j,(xa,xb,za,zb) in enumerate(((x0-.7,x0,z0-.7,z1+.7),(x1,x1+.7,z0-.7,z1+.7),
            (x0,x1,z0-.7,z0),(x0,x1,z1,z1+.7))):
            rim=box(bay['id']+f' | rim {j}',(xa,-.15,za),(xb,.3,zb),NATIVE[4041179134])
            project_uv(rim,15)
    # Broad structural plates, with the calm central deck remaining level.
    for side in (-1,1):
        for i,(z0,z1) in enumerate(((-48,-35),(-2,10),(47,53))):
            xa,xb=sorted((side*38,side*76))
            surface_panel(f'Shoulder plate {side} {i}',xa,xb,z0,z1,.05,pale)
        # Faceted structural straps follow the depot hull section, rather than a box trim.
        for i,z in enumerate((-43,-1,12,48)):
            profile=[(side*x,y) for x,y in ((68,.2),(w-6,.2),(w+.25,-4),
                (w+.25,-14),(w-6,-20.3),(w-7,-19.8),(w-.6,-13.7),
                (w-.6,-4.3),(w-6.3,-.4),(68,-.4))]
            points=[(x,y,zz) for zz in (z-.9,z+.9) for x,y in profile]
            n=len(profile)
            faces=[list(range(n-1,-1,-1)),list(range(n,2*n))]
            faces += [[j,(j+1)%n,(j+1)%n+n,j+n] for j in range(n)]
            band=mesh(f'Depot shoulder rib {side} {i}',points,faces,NATIVE[4041179134])
            project_uv(band,18)
        # Front armoured pads use the cut corners and broad plate proportions of the donors.
        xa,xb=sorted((side*25,side*60))
        profile=[(xa,-11),(xb-3,-11),(xb,-13),(xb,-16),(xb-5,-18),(xa+3,-18),(xa,-15)]
        points=[(x,y,z) for z in (-d-.7,-d+.3) for x,y in profile]
        n=len(profile);faces=[list(range(n-1,-1,-1)),list(range(n,2*n))]
        faces += [[j,(j+1)%n,(j+1)%n+n,j+n] for j in range(n)]
        pad=mesh(f'Front armour pad {side}',points,faces,NATIVE[3835719265])
        project_uv(pad,24)
    return body


def build_nodes():
    # Exact native lower geometry and UV. Uniform assembly transform only.
    lower = native_mesh('Lower module | native trading_outpost',INPUT['donors']['lower'])
    bounds = INPUT['native_checks']['lower']['bounds']
    scale = 26/bounds['dimensions'][0]
    center = [(bounds['min'][i]+bounds['max'][i])/2 for i in range(3)]
    translation = Vector((-center[0]*scale,-19.95-bounds['max'][1]*scale,-center[2]*scale))
    lower.scale = (scale,scale,scale)
    lower.location = C @ translation
    lower['source'] = INPUT['sources']['outpost']['path']
    lower['source_sha256'] = INPUT['sources']['outpost']['sha256']
    lower['copy_policy'] = 'Exact 1012 source triangles and UV; uniform scale and translation only'
    STATION.append(lower)
    # Native depot outer rim, oriented from native +X to the terminal front (-Z).
    ring = native_mesh('Front circular sleeve | native depot',INPUT['donors']['front_ring'])
    b = INPUT['native_checks']['front_ring']['bounds']
    factor = 32/b['dimensions'][1]
    mat = (C @ TURN @ C.transposed()).to_4x4()
    ring.matrix_world = mat
    ring.scale = (factor,factor,factor)
    ring.location = C @ Vector((-factor*(b['min'][2]+b['max'][2])/2,
        -10-factor*(b['min'][1]+b['max'][1])/2,
        -PLAN['body']['depth']/2+1+factor*b['min'][0]))
    STATION.append(ring)
    # Opaque unnumbered face, no docking parts/HP imported from either donor.
    vertices = [(0,-10,-64.7)] + [(13.3*math.sin(2*math.pi*i/32),
        -10+13.3*math.cos(2*math.pi*i/32),-64.7) for i in range(32)]
    disk = mesh('Front | sealed unnumbered plate',vertices,[(0,i+1,(i+1)%32+1) for i in range(32)],NATIVE[4222307982])
    project_uv(disk,15)
    # DT16 compact stem/collar/waist/head: large native station forms, no pedestal.
    # The roof ends six metres before the outside bevel: keep the complete foot on it.
    rear=PLAN['body']['depth']/2-6
    sections=[]
    for y,width,front,back,corner in [(0,18,rear-16,rear-1,2),(16,18,rear-16,rear-1,2),
        (18,24,rear-20,rear,3),(22,24,rear-20,rear,3),(24,16,rear-14,rear-1,2),
        (30,18,rear-20,rear-1,2),(32,24,rear-24,rear,3),
        (35,24,rear-24,rear,3),(40,16,rear-19,rear-2,2)]:
        sections.append(octagon(-width/2,width/2,front,back,corner,y))
    tower=loft('Command tower | DT16 stem collar cantilever',sections,NATIVE[4041179134])
    project_uv(tower,16)
    # Strong inset-looking service fields and short window strips follow the native atlas.
    stem=box('Tower | recessed front service field',(-5,2,rear-16.04),(5,14,rear-15.98),NATIVE[518699347])
    project_uv(stem,12)
    for y,z,width in [(19,rear-20.04,18),(32.4,rear-24.04,18)]:
        p=mesh('Tower | native window row', [(-width/2,y,z),(width/2,y,z),(width/2,y+1.3,z),(-width/2,y+1.3,z)],[(0,1,2,3)],NATIVE[3831080023])
        uv=p.data.uv_layers.new()
        for item,coord in zip(uv.data,[(0,.73),(1,.73),(1,.91),(0,.91)]):item.uv=coord
    return lower, ring


def cargo_objects():
    centre = Vector(PLAN['cargo']['native_visual_center'])
    cargo = native_mesh('Cargo template | native 1 to 1',INPUT['donors']['cargo'])
    cargo['source_sha256'] = INPUT['sources']['cargo']['sha256']
    frame = (C @ TURN @ C.transposed()).to_4x4()
    parts=[]
    routes=[]
    for bay in PLAN['bays']:
        obj=cargo.copy();obj.data=cargo.data
        obj.name='Cargo '+bay['id']+' | native scale 1'
        bpy.context.scene.collection.objects.link(obj)
        obj.matrix_world=frame
        obj['bay']=bay['id'];obj['role']=bay['role']
        points=[bay[k+'_center'] for k in (('mouth','seated','hidden') if bay['side']<0 else ('hidden','seated','mouth'))]
        for tick,point in zip((1,61,181),points):
            origin=Vector(point)-TURN@centre
            obj.location=C@origin
            obj.keyframe_insert(data_path='location',frame=tick,group='Cargo transfer')
        # Preserve readable routing points in native station coordinates.
        for key in ('mouth','seated','hidden'):
            hp=bpy.data.objects.new('HpCargo'+('In' if bay['side']<0 else 'Out')+f"{bay['index']:02d}"+('' if key=='mouth' else '_'+key),None)
            bpy.context.scene.collection.objects.link(hp)
            hp.matrix_world=frame
            hp.location=C@(Vector(bay[key+'_center'])-TURN@centre)
            hp.empty_display_type='ARROWS';hp.empty_display_size=2
            hp['native_position']=list(Vector(bay[key+'_center'])-TURN@centre)
            hp['visual_center']=bay[key+'_center'];hp['native_orientation']=[list(r) for r in TURN]
            hp['status']='Proposed native HP; not exported or installed'
        routes.append(dict(id=bay['id'],role=bay['role'],visual_centers=points,
            native_origins=[list(Vector(p)-TURN@centre) for p in points],orientation=[list(r) for r in TURN]))
        parts.append(obj)
    bpy.data.objects.remove(cargo,do_unlink=True)
    for action in bpy.data.actions:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for k in curve.keyframe_points:k.interpolation='LINEAR'
    write('cargo_routes.json',dict(container_scale=1,coordinate_system='Native station: Y up, Z aft',routes=routes,
        runtime_implemented=False,reference='ge_miner / src/Server/cargo_delivery.inl',
        note='Preserve container origin offset; mounting position is not the visual bounds centre. No cargo object disappears in this prototype.'))
    return parts


def tri_box_overlap(tris, low, high):
    """Strict SAT overlap of triangles and an open interior box; touching is allowed."""
    centre=(low+high)/2;half=(high-low)/2-2e-5
    p=tris-centre
    keep=np.all(p.max(1)>-half,axis=1)&np.all(p.min(1)<half,axis=1)
    p=p[keep]
    if not len(p):return False
    edges=np.roll(p,-1,axis=1)-p
    axes=[np.cross(edges[:,0],edges[:,1])]
    for edge in range(3):
        for basis in np.eye(3):axes.append(np.cross(edges[:,edge],basis))
    inside=np.ones(len(p),dtype=bool)
    for axis in axes:
        valid=np.linalg.norm(axis,axis=1)>1e-9
        projection=np.einsum('tvc,tc->tv',p,axis)
        radius=np.abs(axis)@half
        inside &= (~valid)|((projection.max(1)>-radius+1e-8)&(projection.min(1)<radius-1e-8))
    return bool(inside.any())


def check_geometry(body, lower, cargos):
    body.data.calc_loop_triangles()
    points=np.array([list(C.transposed()@v.co) for v in body.data.vertices])
    triangles=points[np.array([list(t.vertices) for t in body.data.loop_triangles])]
    half=np.array(PLAN['cargo']['visual_size_station'])/2
    collisions=[]
    for bay in PLAN['bays']:
        a,b,c=[np.array(bay[key+'_center']) for key in ('mouth','seated','hidden')]
        for start,end in ((a,b),(b,c)):
            for t in np.linspace(0,1,81):
                center=start+(end-start)*t
                if tri_box_overlap(triangles,center-half,center+half):
                    collisions.append(dict(bay=bay['id'],center=center.tolist()))
                    break
    assert not collisions, collisions[:3]
    assert len(cargos)==12 and all(tuple(o.scale)==(1,1,1) for o in cargos)
    assert len(lower.data.polygons)==1012
    source=[tri for group in INPUT['donors']['lower'] for tri in group['corners']]
    error=uv_error=0
    for poly,tri in zip(lower.data.polygons,source):
        for loop,corner in zip(poly.loop_indices,tri):
            p=C.transposed()@lower.data.vertices[lower.data.loops[loop].vertex_index].co
            error=max(error,(p-Vector(corner[:3])).length)
            uv_error=max(uv_error,(lower.data.uv_layers.active.data[loop].uv-Vector((corner[6],1-corner[7]))).length)
    assert error<1e-5 and uv_error<1e-6
    bm=bmesh.new();bm.from_mesh(body.data)
    nonmanifold=sum(not e.is_manifold for e in bm.edges);bm.free()
    assert nonmanifold==0, nonmanifold
    return dict(bays=12,per_side=6,groups_per_side=[3,3],cargo_scale=1,
        visual_cargo_path_samples=1944,visual_aabb_intersections_with_hull=0,
        lower_copy_triangles=1012,lower_native_vertex_error=error,lower_native_uv_error=uv_error,
        lower_uniform_scale=lower.scale.x,lower_width=26,
        lower_total_height=INPUT['native_checks']['lower']['bounds']['dimensions'][1]*lower.scale.x,
        body_nonmanifold_edges=nonmanifold,
        caveats=['Exact visible mouth is slightly smaller than cargo SUR; captured-cargo collision handling is required, as in ge_miner.',
            'No carrier assembly/swept carrier clearance or game runtime test yet.',
            'No native CMP, SUR or LOD export; this is the first editable construction prototype.',
            'Hull/tower UVs are provisional native-material fields; copied donor UVs are exact.'])


def occlusion_check(body):
    vertices=[body.matrix_world@v.co for v in body.data.vertices]
    tree=BVHTree.FromPolygons(vertices,[list(p.vertices) for p in body.data.polygons])
    results=[]
    # Test the actual geometry's vertices/face centres, not just its AABB corners.
    cargo=bpy.data.objects['Cargo I01 | native scale 1']
    samples=[v.co.copy() for v in cargo.data.vertices]
    samples += [p.center.copy() for p in cargo.data.polygons]
    origin=Vector(PLAN['cargo']['native_visual_center'])
    for bay in PLAN['bays']:
        trans=(C@TURN@C.transposed()).to_4x4()
        trans.translation=C@(Vector(bay['hidden_center'])-TURN@origin)
        pts=[trans@p for p in samples]
        visible=[]
        for elevation in (10,25,45,65):
            el=math.radians(elevation)
            for azimuth in range(0,360,30):
                az=math.radians(azimuth)
                camera=C@Vector((300*math.cos(el)*math.cos(az),300*math.sin(el),300*math.cos(el)*math.sin(az)))
                count=0
                for p in pts:
                    delta=p-camera
                    hit,normal,index,distance=tree.ray_cast(camera,delta.normalized(),delta.length-.001)
                    count += hit is None
                if count:visible.append(dict(elevation=elevation,azimuth=azimuth,samples=count))
        results.append(dict(bay=bay['id'],exposed_views=visible))
    write('occlusion_check.json',dict(cameras_per_bay=48,stage='hidden center',
        sample_count_per_container=len(samples),results=results,
        deletion_authorized=not any(r['exposed_views'] for r in results),
        note='Hull ray screening only; not a runtime camera guarantee. Keep cargo visible in Blender; never auto-delete during this study.'))


def setup(scene):
    device=configure_cycles_gpu(scene)
    scene.cycles.samples=24;scene.cycles.use_denoising=True
    scene.render.resolution_x=1500;scene.render.resolution_y=1100;scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    if scene.world is None:
        scene.world=bpy.data.worlds.new('Studio world')
    scene.world.color=(.35,.35,.35)
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.24,.27,.31,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.65
    for name,power,size,point in [('Key',230000,130,(-100,150,-150)),('Fill',170000,110,(150,80,-30)),('Rim',270000,120,(0,120,170))]:
        data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=size
        ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob)
        ob.location=C@Vector(point);ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
    cam_data=bpy.data.cameras.new('Review camera');cam=bpy.data.objects.new('Review camera',cam_data)
    scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO';cam.data.clip_end=5000
    return device


def aim(scene, direction, center, width):
    target=C@Vector(center)
    camera=scene.camera
    camera.location=target+C@Vector(direction).normalized()*450
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=width


def render(scene, name, direction, center=(0,-12,0), width=235):
    aim(scene,direction,center,width)
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)


def section_scene(scene, body, cargos):
    section=bpy.data.scenes.new('DT16 | channel section')
    section.world=scene.world
    section.render.engine='CYCLES';section.cycles.device='GPU';section.cycles.samples=24
    section.render.resolution_x=1500;section.render.resolution_y=900;section.render.resolution_percentage=100
    section.view_settings.view_transform='AgX'
    for obj in scene.objects:
        if obj.type=='LIGHT':section.collection.objects.link(obj)
    section.camera=scene.camera.copy();section.camera.data=scene.camera.data.copy()
    section.collection.objects.link(section.camera)
    cutbody=body.copy();cutbody.data=body.data.copy();cutbody.name='SECTION ONLY | sliced hull'
    section.collection.objects.link(cutbody)
    previous=bpy.context.window.scene;bpy.context.window.scene=section
    slicer=box('Temporary section cutter',(-120,-100,-100),(120,80,PLAN['bays'][0]['z_center']),NATIVE[4222307982])
    cut(cutbody,slicer)
    for original in cargos:
        if original['bay'] in ('I01','O01'):
            obj=original.copy();obj.name='SECTION ONLY | '+original.name
            section.collection.objects.link(obj)
    section.frame_start=1;section.frame_end=181;section.frame_set(100)
    section['status']='Inspection cutaway only; not export geometry'
    aim(section,(0,.08,-1),(0,-5,PLAN['bays'][0]['z_center']),154)
    bpy.context.window.scene=previous
    return section


def main():
    if '--render' in sys.argv:
        bpy.ops.wm.open_mainfile(filepath=str(OUT/'depot_terminal_dt16.blend'),load_ui=False)
        configure('ship_design')
        scene=bpy.context.scene
        configure_cycles_gpu(scene)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        configure('ship_design')
        native_materials()
        scene=bpy.context.scene;scene.name='DT16 | working terminal and cargo routes'
        body=build_body()
        lower,ring=build_nodes()
        cargos=cargo_objects()
        scene.frame_start=1;scene.frame_end=181
        for tick,name in ((1,'Intake above / dispatch stored'),(61,'Seated'),(181,'Intake stored / dispatch raised')):
            scene.timeline_markers.new(name,frame=tick)
        scene.frame_set(61)
        bpy.context.view_layer.update()
        report=check_geometry(body,lower,cargos)
        occlusion_check(body)
        report['gpu']=setup(scene)
        section_scene(scene,body,cargos)
        for name in ('native_input.json','cargo_routes.json'):
            block=bpy.data.texts.new(name);block.write((OUT/name).read_text('utf8'))
        note=bpy.data.texts.new('README | DT16 stage 01')
        note.write('DT16 first working geometry, 3-4 December 2026. Native depot/outpost donors.\n'
            'Lower module: exact 1012 native triangles and UV, uniform scale only.\n'
            '12 native containers at scale 1. Visual bounds centre is offset from the native origin.\n'
            'Frames 1/61/181 show independent cargo movement. Station is static; no auto deletion.\n'
            'Native-copy UV is retained; new hull/tower UV is a draft. No game files written.\n')
        aim(scene,(1,.55,-1.7),(0,-12,0),235)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'depot_terminal_dt16.blend'),compress=True)
        bpy.ops.wm.open_mainfile(filepath=str(OUT/'depot_terminal_dt16.blend'),load_ui=False,use_scripts=False)
        configure('ship_design')
        scene=bpy.context.scene
        assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
        assert len([o for o in scene.objects if o.name.startswith('Cargo ')])==12
        report.update(reopened=True,packed_textures=True,
            blend_sha256=hashlib.sha256((OUT/'depot_terminal_dt16.blend').read_bytes()).hexdigest())
        write('validation.json',report)
    # Clay views make volume and openings reviewable independently of the provisional UV.
    clay=material('Review clay',(.46,.51,.5))
    scene.view_layers[0].material_override=clay
    scene.frame_set(61)
    render(scene,'front_clay',(1,.55,-1.7))
    render(scene,'rear_clay',(-1,-.45,1.3),(0,-18,0),235)
    render(scene,'side_clay',(1,0,0),(0,-15,0),190)
    render(scene,'top_clay',(0,1,.00001),(0,0,0),215)
    scene.view_layers[0].material_override=None
    render(scene,'front_native_materials',(1,.55,-1.7))
    render(scene,'lower_native',(1,-.2,-1),(0,-47,0),80)
    # Opaque hull left intact; containers stay present even in the final hidden position.
    for tick in (1,61,181):
        scene.frame_set(tick)
        render(scene,'cargo_'+str(tick),(1,1.3,-1),(0,-5,0),210)
    section=bpy.data.scenes['DT16 | channel section']
    bpy.context.window.scene=section
    section.render.filepath=str(OUT/'channel_section.png')
    bpy.ops.render.render(write_still=True)
    print('DT16 PROTOTYPE AND REVIEW RENDERS READY',flush=True)


if __name__ == '__main__':
    main()
