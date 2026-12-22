"""Working scene from all exported LODs, with optional field and mission context."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector, Matrix

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TOOLS))
import blender_workspace

CACHE = blender_workspace.configure('stations')
from generate_station_lods import read_tree, child

ARGS = sys.argv[sys.argv.index('--')+1:]
OUT = TOOLS.parent/'out/stations/sphere_dyson/power_block'/f'gk_{int(ARGS[0]):02d}'
BLEND = OUT/'sphere_kmb.blend'
REPORT = json.loads((OUT/'manifest.json').read_text())
LEVELS = range(len(REPORT['levels'])-1)
AXES = np.array([[1.,0,0],[0,0,-1],[0,1,0]])
ORIGIN = np.array([-24750,0,0])


def material(name, data=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    tree = mat.node_tree
    bs = tree.nodes['Principled BSDF']
    bs.inputs['Metallic'].default_value = .18
    bs.inputs['Roughness'].default_value = .61
    bs.inputs['Base Color'].default_value = (.055,.076,.085,1)
    if data:
        if name in ('detailmap_lair_skin03','lair_int_door') and data[8]==6:
            # The two legacy context maps omit DDSD_CAPS. Blender needs this
            # flag when reading from memory. All original blocks stay intact.
            data = data[:8]+bytes([7])+data[9:]
        with tempfile.TemporaryDirectory(dir=CACHE) as folder:
            path = Path(folder)/(name+'.dds')
            path.write_bytes(data)
            image = bpy.data.images.load(str(path))
            image.pack()
            image.filepath = '//'+path.name
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = image
        tex.location = (-590,220)
        tex.extension = 'REPEAT'
        color = tex.outputs['Color']
        if name in ('detailmap_dyson_skin04','detailmap_lair_skin01'):
            # Reduce the surrounding field's albedo for the review lighting only.
            node = tree.nodes.new('ShaderNodeMixRGB')
            node.location = (-270,260)
            node.blend_type = 'MULTIPLY'
            node.inputs[0].default_value = 1.
            node.inputs[2].default_value = (.22,.30,.29,1)
            tree.links.new(color,node.inputs[1])
            color = node.outputs[0]
        tree.links.new(color,bs.inputs['Base Color'])
        tree.nodes.active = tex
    return mat


def decoded(row,index):
    file = OUT/'assets'/row['model']
    data = file.read_bytes()
    assert hashlib.sha256(data).hexdigest()==row['sha256']
    _,(root,) = read_tree(data)
    level = row['levels'][index]
    resource = child(child(root,'VMeshLibrary'),level['resource'])
    blob = child(resource,'VMeshData').blob
    flags,primitive,n,count,fvf,vertices = struct.unpack_from('<II4H',blob)
    assert flags==1 and primitive==4 and fvf==0x212
    offset = 16+12*n
    v = np.frombuffer(blob,'<f4',offset=offset+2*count).reshape(vertices,10)
    faces,slots = [],[]
    for i,name in enumerate(level['materials']):
        mid,low,high,num,_ = struct.unpack_from('<I4H',blob,16+12*i)
        assert mid==REPORT['materials'][name]['crc']
        indices = np.frombuffer(blob,'<u2',num,offset).reshape(-1,3)
        offset += 2*num
        faces.append(v[indices+low])
        slots.extend([name]*(num//3))
    return np.concatenate(faces),slots


def geometry(name,faces,slots):
    geo = bpy.data.meshes.new(name)
    native = faces.reshape(-1,faces.shape[2])
    if name in ('nomad_sphere_core','space_shieldgen_destroyable') or name.startswith(('nomad_sphere_generator','sphere_ast_')):
        # These reference objects have coincident faces with different corner data.
        vertices,idx = native[:,:3],np.arange(len(native))
    else:
        vertices,idx = np.unique(native[:,:3],axis=0,return_inverse=True)
    geo.from_pydata((vertices@AXES.T).tolist(),[],idx.reshape(-1,3).tolist())
    assert not geo.validate()
    names = list(dict.fromkeys(slots))
    for label in names:
        geo.materials.append(bpy.data.materials[label])
    for f,slot in zip(geo.polygons,slots):
        f.material_index = names.index(slot)
    for i,layer in enumerate(['UVMap','Detail'] if native.shape[1]==10 else ['UVMap']):
        uv = geo.uv_layers.new(name=layer)
        uv.data.foreach_set('uv',np.column_stack((native[:,6+2*i],1-native[:,7+2*i])).astype('f').ravel())
    geo.uv_layers.active_index = 0
    geo.uv_layers[0].active_render = True
    geo.update()
    return geo


def place(collection,name,geo,pos,rotation=np.eye(3)):
    ob = bpy.data.objects.new(name,geo)
    collection.objects.link(ob)
    ob.location = AXES@(np.array(pos)-ORIGIN)
    ob.rotation_euler = Matrix(AXES@np.array(rotation)@AXES.T).to_euler()
    return ob


def add_group(scene,name,hidden=False):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    col.hide_render = col.hide_viewport = hidden
    return col


def setup(scene):
    for name,item in REPORT['materials'].items():
        data = (OUT/'source'/item['dds']).read_bytes()
        assert hashlib.sha256(data).hexdigest()==item['sha256']
        material(name,data)
    groups = {}
    for i in LEVELS:
        for code in ('k','m','b'):
            groups[code,i] = add_group(scene,code.upper()+' · LOD'+str(i),bool(i))
        for row in REPORT['sections']:
            geo = geometry(row['name']+'_lod'+str(i),*decoded(row,i))
            ob = place(groups[row['name'][4],i],geo.name,geo,row['position'])
            ob['native_position'] = row['position']
            ob['native_file'] = row['model']
            ob['collision'] = row['sur']['file']
    scene['native_origin'] = ORIGIN.tolist()
    collision = add_group(scene,'Check · SUR',True)
    wire = np.load(OUT/'source/collision.npz')
    for row in REPORT['sections']:
        label = 'SUR_'+row['name']
        geo = bpy.data.meshes.new(label)
        vertices,idx = np.unique(wire[row['name']].reshape(-1,3),axis=0,return_inverse=True)
        geo.from_pydata((vertices@AXES.T).tolist(),idx.reshape(-1,2).tolist(),[])
        geo.update()
        ob = place(collision,label,geo,row['position'])
        ob.display_type = 'WIRE'
        ob.show_in_front = True
        ob.show_wire = True
    paths = add_group(scene,'Check · Flight paths',True)
    checks = json.loads((OUT/'checks.json').read_text())
    for name in ('entry_turn','exit_turn','ol_lab_patrol01','ol_lab_patrol02',
                 'launch_to_opening','upper_approach','lower_approach','k_lower','k_upper'):
        line = bpy.data.curves.new(name,'CURVE')
        line.dimensions = '3D'
        line.bevel_depth = 8
        points = checks['segments'][name]
        spline = line.splines.new('POLY')
        spline.points.add(len(points)-1)
        for point,p in zip(spline.points,points):
            point.co = (*tuple(AXES@(p-ORIGIN)),1.)
        ob = place(paths,name,line,ORIGIN)
        ob['lower_bound_m'] = checks['lower_bounds'][name]
        ob.show_in_front = True
    context = json.loads((OUT/'context.json').read_text())
    source = np.load(OUT/'source/context.npz')
    walls = add_group(scene,'Site · Dyson field',True)
    rest = add_group(scene,'Site · Neighbours',True)
    lab = add_group(scene,'Site · M06',True)
    gates = add_group(scene,'Site · Airlocks',True)
    old = add_group(scene,'Reference · Original seven',True)
    space = add_group(scene,'Check · Free space',True)
    for key in ('entry','exit','second_gate','battle'):
        row = checks['clear_space'][key]
        if key=='battle':
            t = np.arange(64)*np.pi/32
            points = [[-25500+2000*np.cos(a),y,4000+2000*np.sin(a)] for y in (-3300,3300) for a in t]
            edges = [(i+j,(i+1)%64+j) for i in range(64) for j in [0,64]]
            edges += [(i,i+64) for i in range(0,64,8)]
        else:
            points = row['points']
            edges = [(i,i^j) for i in range(8) for j in [1,2,4] if not i&j]
        geo = bpy.data.meshes.new(key)
        geo.from_pydata(((np.array(points)-ORIGIN)@AXES.T).tolist(),edges,[])
        geo.update()
        ob = place(space,key,geo,ORIGIN)
        ob.display_type = 'WIRE'
        ob['lower_bound_m'] = row['min_m']
        ob.show_wire = True
    material('Context')
    clay = material('Clay')
    clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.5,.57,.65,1)
    for name in set(context['maps'].values()):
        if name not in REPORT['materials']:
            material(name,source[name].tobytes())
    meshes = {}
    for key in ['field']+list(dict.fromkeys(row['model'] for row in context['models']+context['gates'])):
        faces = source[key]
        slots = ['Context']*len(faces)
        if key+'_ids' in source:
            slots = [context['maps'].get(str(mid),'Context') for mid in source[key+'_ids']]
        meshes[key] = geometry(key,faces,slots)
    for row in context['previous']:
        key = row['archetype']
        if key not in meshes:
            meshes[key] = geometry(key,source[key],['Clay']*len(source[key]))
        place(old,row['nickname'],meshes[key],row['position'],row['matrix'])
    for row in context['gates']:
        place(gates,row['name'],meshes[row['model']],row['position'],row['matrix'])
    for row in context['models']:
        group = lab if row['model'] in ('space_port_dmg','space_shieldgen_destroyable') else rest
        place(group,row['name'],meshes[row['model']],row['position'],row['matrix'])
    for i,row in enumerate(context['cells']):
        place(walls,'Cell %03d'%i,meshes['field'],row['position'],row['matrix'])
    studio = add_group(scene,'Review cameras and lights')
    world = bpy.data.worlds.new('Dyson')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value=(.054,.102,.136,1)
    world.node_tree.nodes['Background'].inputs[1].default_value=.57
    scene.world = world
    for name,direction,power,color in [
        ('Sun',(-.48,.76,.53),3.7,(1.,.92,.76)),
        ('Edge',(.6,.4,-.92),3.2,(.48,.78,1.)),
        ('Fill',(.43,-.15,.84),1.2,(.60,.79,1.))]:
        light = bpy.data.lights.new(name,'SUN')
        light.energy = power
        light.angle = .18
        light.color = color
        ob = place(studio,name,light,ORIGIN)
        ob.rotation_euler = Vector((-direction[0],direction[2],direction[1])).to_track_quat('Z','Y').to_euler()
    for name,position,power,size,col in [
        ('Vault',(-1900,2950,2500),370000000,(2600,2500),(1,.96,.81)),
        ('Shield',(-3700,180, -2000),265000000,(2100,1800),(.38,.85,.98)),
        ('Back',(2700,2600,-4500),440000000,(3000,2600),(.48,.73,.92)),
        ('Return',(2900,-2410,2920),175000000,(2500,2200),(.56,.74,1)),
        ('Bend',(-720,1940,-4530),220000000,(1850,1800),(.71,.91,.92)),
        ('Floor',(2680,-2370,-3550),215000000,(1850,1800),(.57,.74,.98)),
        ('Gate',(-3030,860,-7250),85000000,(1550,1600),(.78,.97,.99))]:
        light = bpy.data.lights.new(name,'AREA')
        light.color = col
        light.shape = 'RECTANGLE'
        light.energy = power
        light.size,light.size_y = size
        ob = place(studio,name,light,ORIGIN+np.array(position)*[-1,1,-1])
        target = Vector((-990,-7300,0)) if name in ('Bend','Floor') else Vector((0,0,0))
        if name=='Gate':
            target = Vector((3250,-10500,0))
        ob.rotation_euler = (ob.location-target).to_track_quat('Z','Y').to_euler()
    for name,pos,target,lens in VIEWS:
        cam = bpy.data.cameras.new(name)
        cam.clip_start = 1.
        cam.clip_end = 80000
        cam.lens = lens
        ob = place(studio,name,cam,ORIGIN+np.array(pos)*[-1,1,-1])
        ob.rotation_euler = (Vector((-target[0],target[2],target[1]))-ob.location).to_track_quat('-Z','Y').to_euler()
        if name in ('Plan','OldPlan'):
            cam.type='ORTHO'
            cam.ortho_scale=16000
        if name=='Assembly':
            scene.camera = ob
    studio.hide_viewport = True
    scene.unit_settings.system = 'METRIC'
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space = area.spaces.active
                space.clip_start=1.
                space.clip_end=90000
                space.overlay.show_overlays=False
                space.shading.color_type='TEXTURE'
                space.region_3d.view_distance=13200
                space.region_3d.view_location=(0,-1600,0)
                space.region_3d.view_rotation=Vector((.86,.50,.59)).to_track_quat('Z','Y')


OVERVIEW = ((-19000,12800,8700),(0,-100,-1650),46)
PLAN = ((-19300,12500,9000),(0,-100,-1650),42)
VIEWS = [
    ('Assembly',*OVERVIEW),('Far',*OVERVIEW),('Layout',*OVERVIEW),('Previous',*OVERVIEW),
    ('Plan',*PLAN),('OldPlan',*PLAN),
    ('K',(1990,3230,-11410),(0,-260,2240),35),
    ('M',(-8780,560,3170),(1820,-20,-825),27),
    ('B',(-6450,1610,-1860),(1990,-264,-7260),29),
    ('Mdetail',(-2040,660,-4020),(1240,475,-825),31),
    ('Bdetail',(1780,120,-3280),(1180,130,-7230),19),
    ('Approach',(-4120,825,4520),(750,-500,-4000),21),
    ('Entry',(-3940,-142,3520),(750,-500,-4000),14),
    ('Combat',(-3160,360,-3860),(1220,-410,-3990),15),
    ('Escape',(1750,-500,-3800),(-3300,0,-8250),20),
    ('Exit',(-2830,50,-7280),(590,-180,-1040),15),
    ('GateView',(-2970,-15,1250),(-3980,330,4900),22)
]


def review_cameras(scene):
    # Additional comparison angles do not overwrite the editable scene.
    wide = ((-19840,11500,6440),(-420,-480,-1110),39)
    for name,pos,target,lens in [
            ('Baseline',*wide),('Proposed',*wide),('Whole',*wide),('Medium',*wide),('Distant',*wide),
            ('Mhero',(-3400,1420,-8370),(2110,-120,-805),31),
            ('Bhero',(-3630,1550,-60),(1960,-307,-7290),30),
            ('Leaving',(-2480,95,-5510),(-3300,0,-8970),19),
            ('Departure',(1750,-500,-3800),(-3300,0,-8250),18)]:
        cam = bpy.data.cameras.new(name)
        cam.clip_start = 1.
        cam.clip_end = 80000
        cam.lens = lens
        ob = place(scene.collection,name,cam,ORIGIN+np.array(pos)*[-1,1,-1])
        ob.rotation_euler = (Vector((-target[0],target[2],target[1]))-ob.location).to_track_quat('-Z','Y').to_euler()


def verify():
    assert len(bpy.data.collections['Check · SUR'].objects)==len(REPORT['sections'])
    assert len(bpy.data.collections['Check · Flight paths'].objects)==9
    assert len(bpy.data.collections['Check · Free space'].objects)==4
    assert len(bpy.data.collections['Site · Airlocks'].objects)==22
    assert len(bpy.data.collections['Reference · Original seven'].objects)==7
    missing = [image.name for image in bpy.data.images if image.packed_file and min(image.size)==0]
    assert not missing,missing
    for row in REPORT['sections']:
        for i in LEVELS:
            ob = bpy.data.objects[row['name']+'_lod'+str(i)]
            geo = ob.data
            original,slots = decoded(row,i)
            source = original.reshape(-1,10)
            assert np.allclose(ob.location,AXES@(np.array(row['position'])-ORIGIN))
            verts = np.array([v.co[:] for v in geo.vertices])
            ids = [loop.vertex_index for loop in geo.loops]
            assert np.array_equal(verts[ids]@AXES,source[:,:3])
            assert [geo.materials[p.material_index].name for p in geo.polygons]==slots
            normals = np.array([p.normal[:] for p in geo.polygons])
            assert (normals*(original[:,0,3:6]@AXES.T)).sum(1).min()>.999
            for j in (0,1):
                uv = np.array([v.uv[:] for v in geo.uv_layers[j].data])
                assert np.allclose(uv[:,0],source[:,6+2*j])
                assert np.allclose(1-uv[:,1],source[:,7+2*j],atol=.00001)
    for name,item in REPORT['materials'].items():
        tex = next(n for n in bpy.data.materials[name].node_tree.nodes if n.type=='TEX_IMAGE')
        assert hashlib.sha256(tex.image.packed_file.data).hexdigest()==item['sha256']
    print('Verified',len(LEVELS),'LODs, native positions, normals, UVs, slots and packed DDS',flush=True)


def main():
    if not BLEND.exists():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure('stations')
        setup(bpy.context.scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    verify()
    if len(ARGS)==1:
        return
    scene = bpy.context.scene
    review_cameras(scene)
    gpu = blender_workspace.configure_cycles_gpu(scene)
    renders = OUT/'review'
    renders.mkdir(exist_ok=True)
    (renders/'device.json').write_text(json.dumps(gpu,indent=2))
    scene.cycles.samples=20
    scene.cycles.max_bounces=3
    scene.cycles.use_denoising=True
    for label in ARGS[1:]:
        name,_,override = label.partition('_lod')
        site = name in ('Approach','Entry','Combat','Escape','Exit','GateView','Departure','Leaving')
        compare = name in ('Layout','Previous','Plan','OldPlan','Baseline','Proposed')
        old = name in ('Previous','OldPlan','Baseline')
        level = len(LEVELS)-1 if name in ('Far','Distant') else 0
        if name=='Medium':
            level = 1
        if override:
            level = int(override)
        assert level in LEVELS
        for tag in ('K','M','B'):
            alone = name in ('K','M','B','Mdetail','Bdetail','Mhero','Bhero')
            for i in LEVELS:
                collection = bpy.data.collections[tag+' · LOD'+str(i)]
                collection.hide_render = old or i!=level or (alone and name[0]!=tag)
        bpy.data.collections['Reference · Original seven'].hide_render = not old
        bpy.data.collections['Site · Dyson field'].hide_render = not site
        for col in ('Site · M06','Site · Neighbours','Site · Airlocks'):
            bpy.data.collections[col].hide_render = not (site or compare)
        if name in ('Departure','Leaving'):
            bpy.data.collections['Site · M06'].hide_render = True
        scene.view_layers[0].material_override = bpy.data.materials['Clay'] if compare else None
        for ob in scene.objects:
            if ob.type=='LIGHT':
                ob.hide_render = (ob.data.type=='SUN')==site
        scene.camera = bpy.data.objects[name]
        scene.render.resolution_x = 1600
        scene.render.resolution_y = 1400 if name in ('M','B','Mhero','Bhero') else 1080
        scene.render.filepath=str(renders/(label+'.png'))
        bpy.ops.render.render(write_still=True)


main()
