"""Build the four design studies or the full series of editable rigid debris."""
from pathlib import Path
import hashlib
import json
import sys
import bpy
import bmesh
from mathutils import Vector
import blender_workspace

blender_workspace.configure('asteroid_debris')
OUT = Path(__file__).resolve().parents[2]/'out/asteroid_debris/prototypes/round_01'
IDS = ('D122','D130','D136','D139')
HERO = (.51,-1,.54)
VIEWS = {'study':HERO, 'clay':HERO, 'distance':HERO,
         'front':(0,-1,0), 'side':(1,0,0), 'top':(0,0,1), 'bottom':(0,0,-1),
         'back':(0,1,0), 'reverse':(-.65,1,-.38)}
ANGLES = {'D122':(.84,-1,.85), 'D130':(.14,-1,.56), 'D136':(.3,-1,.66), 'D139':(.52,-1,.33)}
LARGE = {'D145':(-.72,-1,.53), 'D181':(-.72,-1,.48),
         'D176':(-.33,-1,.43), 'D202':(.65,-1,.46), 'pipe':(-.72,-1,.53)}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def surface(source):
    mat = bpy.data.materials.new(source['material'])
    mat.use_nodes = True
    mat.use_backface_culling = True
    mat['Dt_name'] = source['texture']
    tree = mat.node_tree
    nodes = tree.nodes
    nodes.clear()
    link = tree.links.new
    def node(kind, x, y):
        n = nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        return n
    tex = node('TexImage',-800,300)
    tex.image = bpy.data.images.load(source['atlas'])
    tex.image.name = source['texture']
    tex.image.pack()
    nodes.active = tex
    diffuse = node('BsdfDiffuse',-250,300)
    link(tex.outputs['Color'],diffuse.inputs['Color'])
    alpha = node('Math',-480,-70)
    alpha.operation = 'LESS_THAN'
    alpha.inputs[1].default_value = .5
    link(tex.outputs['Alpha'],alpha.inputs[0])
    geom = node('NewGeometry',-480,-260)
    remove = node('Math',-230,-60)
    remove.operation = 'MAXIMUM'
    link(geom.outputs['Backfacing'],remove.inputs[0])
    link(alpha.outputs[0],remove.inputs[1])
    transparent = node('BsdfTransparent',-210,105)
    mix = node('MixShader',50,220)
    link(remove.outputs[0],mix.inputs[0])
    link(diffuse.outputs[0],mix.inputs[1])
    link(transparent.outputs[0],mix.inputs[2])
    link(mix.outputs[0],node('OutputMaterial',300,210).inputs['Surface'])
    return mat


def mesh(part,col,mat):
    me = bpy.data.meshes.new(part['name'])
    faces = part['faces']
    me.from_pydata(part['vertices'],[],[f[0] for f in faces] if mat else faces)
    assert not me.validate(verbose=True),me.name
    ob = bpy.data.objects.new(part['name'],me)
    if part.get('liner'):
        ob['internal_liner'] = True
    col.objects.link(ob)
    if mat:
        me.materials.append(mat)
        uv = me.uv_layers.new(name='debris_zone1')
        for face,(_,coords) in zip(me.polygons,faces):
            for i,point in zip(face.loop_indices,coords):
                uv.data[i].uv = point
    else:
        ob.display_type = 'WIRE'
        ob.show_in_front = True
        ob.hide_render = True
    me.update()


def aim(camera, direction):
    delta = Vector(direction).normalized()
    camera.location = delta*(420 if camera.type=='CAMERA' and camera.data.ortho_scale>100 else 115)
    camera.rotation_euler = (-delta).to_track_quat('-Z','Y').to_euler()


def setup(data):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('asteroid_debris')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    scene.name = data['id']
    scene.unit_settings.system = 'METRIC'
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = 1000
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.cycles.samples = 8
    scene.cycles.max_bounces = 3
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'Standard'
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new('Cool space')
    scene.world.node_tree.nodes.get('Background').inputs['Color'].default_value = (.020,.030,.047,1)
    scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value = .51
    mat = surface(data['source'])
    for name in ('LOD0','LOD1','collision'):
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
        col.hide_render = col.hide_viewport = name!='LOD0'
        for part in data[name]:
            mesh(part,col,None if name=='collision' else mat)
    studio = bpy.data.collections.new('Lighting')
    scene.collection.children.link(studio)
    for name,position,power,colour in [
            ('Key',(-30,-45,60),3.5,(1,.955,.92)),
            ('Bounce',(45,-17,12),1.65,(.86,.94,1)),
            ('Rim',(8,38,32),2.6,(.88,.94,1)),
            ('Below',(-12,10,-32),1.65,(.86,.9,1))]:
        lamp = bpy.data.lights.new(name,'SUN')
        lamp.energy = power
        lamp.angle = .19
        lamp.color = colour
        ob = bpy.data.objects.new(name,lamp)
        studio.objects.link(ob)
        aim(ob,position)
        ob.hide_set(True)
    lens = bpy.data.cameras.new('Comparison')
    lens.type = 'ORTHO'
    lens.ortho_scale = 67
    if data['id'] in LARGE:
        long_model = data.get('length')==200 or data['id'] in ('D145','D181','pipe')
        lens.ortho_scale = 225 if long_model else 152
        scene.render.resolution_x = scene.render.resolution_y = 1200
        scene.cycles.samples = 12
    camera = bpy.data.objects.new(lens.name,lens)
    studio.objects.link(camera)
    scene.camera = camera
    aim(camera,LARGE.get(data['id'],HERO))
    camera.hide_set(True)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view = area.spaces.active
            view.overlay.show_overlays = False
            view.shading.type = 'SOLID'
            view.shading.color_type = 'TEXTURE'
            view.shading.show_backface_culling = True
            view.shading.light = 'STUDIO'
            rv = view.region_3d
            rv.view_rotation = camera.rotation_euler.to_quaternion()
            rv.view_distance = lens.ortho_scale*.85 if data['id'] in LARGE else 57
            rv.view_location = (0,0,0)
            rv.view_perspective = 'ORTHO'
    return gpu


def verify(data):
    result = {}
    for key in ('LOD0','LOD1','collision'):
        col = bpy.data.collections[key]
        count = 0
        assert len(col.objects)==len(data[key])
        for ob in col.objects:
            me = ob.data
            bm = bmesh.new()
            bm.from_mesh(me)
            if ob.get('internal_liner'):
                assert all(e.is_boundary or e.is_contiguous for e in bm.edges),ob.name
            else:
                assert all(e.is_manifold and e.is_contiguous for e in bm.edges),ob.name
                assert bm.calc_volume(signed=True)>0,ob.name
            bm.free()
            if key!='collision':
                assert me.uv_layers.active and me.materials[0].name==data['source']['material']
                assert me.materials[0].node_tree.nodes.active.image.packed_file
                uv = me.uv_layers.active.data
                for t in me.loop_triangles:
                    a,b,c = [uv[k].uv.copy() for k in t.loops]
                    assert t.area>1e-6 and abs((b-a).cross(c-a))>1.e-10,ob.name
            count += len(me.loop_triangles)
        result[key] = count
    assert result['LOD0']==data['stats']['near']['triangles']
    assert result['LOD1']==data['stats']['far']['triangles']
    return result


def render(folder,scene,views):
    clay = bpy.data.materials.new('Silhouette')
    clay.diffuse_color = (.42,.474,.53,1)
    zoom = scene.camera.data.ortho_scale
    for view in views:
        low = view=='distance'
        for key in ('LOD0','LOD1'):
            col = bpy.data.collections[key]
            col.hide_viewport = col.hide_render = (key=='LOD1')!=low
        bpy.context.view_layer.material_override = clay if view=='clay' else None
        scene.view_settings.exposure = -1.38 if view=='clay' else 0.
        direction = ANGLES.get(folder.name,(-.83,-1,.65)) if view=='angle' else VIEWS[view]
        if folder.name in LARGE:
            if view in ('study','distance','clay','beauty'):
                direction = LARGE[folder.name]
            if view=='reverse':
                direction = -Vector(LARGE[folder.name])
            scene.camera.data.ortho_scale = 252 if view in ('scale','front','side','top') else zoom
        aim(scene.camera,direction)
        scene.render.filepath = str(folder/(view+'.png'))
        bpy.ops.render.render(write_still=True)


def run(code,args):
    folder = OUT/code
    path = folder/(code+'.blend')
    report = folder/'scene.json'
    data = json.loads((folder/'geometry.json').read_text('utf8'))
    if 'series' in args or 'industrial' in args:
        data['collision'] = json.loads((folder/'sur.json').read_text('utf8'))
    if 'series' in args:
        # Match the native diagonal on twisted plates at both levels.
        for key in ('LOD0','LOD1'):
            for part in data[key]:
                tris = []
                for indices,chart in part['faces']:
                    for i in range(1,len(indices)-1):
                        tris.append(([indices[0],indices[i],indices[i+1]],[chart[0],chart[i],chart[i+1]]))
                part['faces'] = tris
    if 'build' in args:
        if path.exists():
            assert report.exists(),'Inspect existing Blender before rebuilding'
            assert digest(path)==json.loads(report.read_text('utf8'))['sha256'],'Inspect manual edits before rebuilding'
        setup(data)
        verify(data)
        bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    blender_workspace.configure('asteroid_debris')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    counts = verify(data)
    record = dict(id=code,sha256=digest(path),reopened=True,gpu=gpu,triangles=counts)
    record['geometry_sha256'] = digest(folder/'geometry.json')
    if 'series' in args or 'industrial' in args:
        record['sur_mesh_sha256'] = digest(folder/'sur.json')
    report.write_text(json.dumps(record,indent=2),encoding='utf8')
    print(record,flush=True)
    views = list(VIEWS)+['angle'] if 'full' in args else [v for v in args if v in VIEWS or v=='angle']
    if views:
        render(folder,scene,views)
        if 'beauty' in views:
            record['beauty_sha256'] = digest(folder/'beauty.png')
            report.write_text(json.dumps(record,indent=2),encoding='utf8')


args = sys.argv[sys.argv.index('--')+1:]
if 'large' in args:
    OUT = OUT.parent/'round_02'
    IDS = tuple(code for code in LARGE if code!='pipe')
    VIEWS['scale'] = LARGE['pipe']
    if 'pipe' in args:
        ref = json.loads((Path.cwd()/'pipe_view.json').read_text('utf8'))
        setup(ref)
        (OUT/'pipe').mkdir(exist_ok=True)
        render(OUT/'pipe',bpy.context.scene,['scale','front','side','top'])
        if not any(code in args for code in IDS):
            IDS = ()
if 'series' in args:
    OUT = OUT.parents[1]/'release_01/models'
    IDS = tuple(f'D{n}' for n in range(97,145))
if 'industrial' in args:
    OUT = OUT.parents[1]/'release_02/models'
    release = json.loads((OUT.parent/'release.json').read_text('utf8'))
    IDS = tuple(row['name'] for row in release['models'])
    LARGE.update({row['name']:tuple(row['camera']) for row in release['models']})
    VIEWS['scale'] = LARGE['pipe']
    VIEWS['beauty'] = HERO
for code in [v for v in args if v in IDS] or IDS:
    run(code,args)
