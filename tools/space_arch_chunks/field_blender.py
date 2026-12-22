"""Blender 5.2. Run with tools/blender_workspace.py --topic space_arch_chunks."""
import hashlib
import json
from math import radians
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('space_arch_chunks')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_materials import material
BASE = Path(__file__).resolve().parents[2] / 'out/space_arch_chunks/field_blends'
FILES = ('ast_rock_30','ast_rock_60','ast_rock_90','ast_ice_90','ast_ice_block_60','ast_ice_spike_125')
SPIKE = FILES[-1]
VIEWS = {'face':(.22,-1,.29), 'side':(1,.2,.17), 'back':(-.22,1,-.28), 'top':(-.1,-.02,1)}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    return scene


def arm(ob):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def check(ob):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    intersections = set()
    for a,b in tree.overlap(tree):
        if a<b and not set(bm.faces[a].verts).intersection(bm.faces[b].verts):
            intersections.add((a,b))
    report = dict(triangles=len(bm.faces), vertices=len(bm.verts),
                  bad_edges=sum(not e.is_contiguous for e in bm.edges),
                  bad_vertices=sum(not v.is_manifold for v in bm.verts),
                  euler=len(bm.verts)-len(bm.edges)+len(bm.faces),
                  min_area=min(f.calc_area() for f in bm.faces),
                  volume=bm.calc_volume(signed=True), intersections=len(intersections))
    bm.free()
    return report


def reduce_mesh(ob, budget, relax):
    mod = ob.modifiers.new('Settle seams','SMOOTH')
    mod.factor = .53
    mod.iterations = relax
    bpy.ops.object.modifier_apply(modifier=mod.name)
    mod = ob.modifiers.new('Silhouette','DECIMATE')
    mod.ratio = (budget-.25)/(2*len(ob.data.polygons))
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if bm.calc_volume(signed=True)<0:
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def bounds(me):
    return [Vector(f(v.co[i] for v in me.vertices) for i in range(3)) for f in (min,max)]


def fit_native(ob, data):
    if ob.name == SPIKE:
        rotation = Quaternion((1,0,0),radians(-90))
        for v in ob.data.vertices:
            v.co = rotation @ v.co
    low, high = bounds(ob.data)
    source = Vector(data['low'])
    size = Vector(data['high']) - source
    for v in ob.data.vertices:
        for i in range(3):
            v.co[i] = source[i] + size[i]*(v.co[i]-low[i])/(high[i]-low[i])
    ob.data.update()


def build(stem):
    data = json.loads((BASE/(stem+'.json')).read_text(encoding='utf-8'))
    for relax in (2,4,7,10):
        me = bpy.data.meshes.new(stem)
        me.from_pydata(data['vertices'],[],data['faces'])
        me.update()
        ob = bpy.data.objects.new(stem,me)
        bpy.context.scene.collection.objects.link(ob)
        arm(ob)
        for i,label in enumerate(data['groups']):
            group = ob.vertex_groups.new(name=label)
            group.add([j for j,g in enumerate(data['membership']) if g==i],1,'REPLACE')
        reduce_mesh(ob,data['triangles'],relax)
        fit_native(ob,data)
        report = check(ob)
        print(stem,relax,report,flush=True)
        if (not report['intersections'] and not report['bad_edges'] and not report['bad_vertices']
                and report['euler']==2 and report['min_area']>1e-6 and report['volume']>0
                and report['triangles']<=data['triangles']):
            break
        bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.meshes.remove(me)
    else:
        raise ValueError(stem)
    ob['Source'] = data['source']
    ob['SHA256'] = data['sha256']
    ob['Source triangles'] = data['triangles']
    ob['Archetype'] = data['nickname']
    ob['Axes'] = 'Blender XYZ = FL X, -Z, Y'
    ob['Relax'] = relax
    ob.select_set(False)
    return ob


def orient(stem, view):
    # From local axes to camera space. World X is screen right, Z is screen up.
    if stem==SPIKE:
        return Quaternion((0,1,0),radians(41)) @ Quaternion((0,0,1),
            radians(dict(face=14,side=92,back=194,top=267)[view])) @ Quaternion((1,0,0),radians(90))
    direction = VIEWS[view]
    if view=='face' and stem=='ast_ice_block_60':
        direction=(.06,-1,.115)
    if view=='face' and stem=='ast_rock_60':
        direction=(.28,-1,.23)
    q = Vector(direction).to_track_quat('Z','Y')
    return Quaternion((1,0,0),radians(90)) @ q.inverted()


def studio(scene, width, height, span, center, rotation, samples):
    gpu = blender_workspace.configure_cycles_gpu(scene)
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.world = bpy.data.worlds.new('Deep space')
    background = scene.world.node_tree.nodes.get('Background')
    background.inputs['Color'].default_value=(.014,.024,.044,1)
    background.inputs['Strength'].default_value=.55
    studio = bpy.data.collections.new('Studio')
    scene.collection.children.link(studio)
    for name,position,power,colour in [
            ('Key',(-4,-3,6),4.3,(1,.85,.67)),
            ('Bounce',(4,-4,.4),1.25,(.55,.72,1)),
            ('Rim',(2,4,3),4,(.67,.82,1)),
            ('Below',(-2,-1,-5),.62,(.62,.76,1))]:
        lamp = bpy.data.lights.new(name,'SUN')
        lamp.energy = power
        lamp.angle = .095
        lamp.color = colour
        ob = bpy.data.objects.new(name,lamp)
        studio.objects.link(ob)
        direction = rotation @ Vector(position).normalized()
        ob.location = center + direction*(span*2)
        ob.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
        ob.hide_set(True)
    lens = bpy.data.cameras.new('Study')
    lens.type = 'ORTHO'
    lens.ortho_scale = span
    lens.clip_end = 3000
    camera = bpy.data.objects.new(lens.name,lens)
    studio.objects.link(camera)
    camera.location = center + rotation @ Vector((0,-span*2,0))
    camera.rotation_euler = (rotation @ Quaternion((1,0,0),radians(90))).to_euler()
    scene.camera = camera
    camera.hide_set(True)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.overlay.show_overlays=False
            space.shading.type='SOLID'
            space.shading.color_type='MATERIAL'
            space.shading.show_cavity=True
            space.shading.cavity_type='BOTH'
            space.clip_end=4000
            rv=space.region_3d
            rv.view_rotation=camera.rotation_euler.to_quaternion()
            rv.view_distance=span*.90
            rv.view_location=center
            rv.view_perspective='ORTHO'
    return gpu


def frame(ob,view):
    rot=orient(ob.name,view)
    points=[rot @ v.co for v in ob.data.vertices]
    low,high=[Vector(f(v[i] for v in points) for i in range(3)) for f in (min,max)]
    return rot,(high+low)*.5,max(high.x-low.x,high.z-low.z)


def arrange(objects,view):
    for index,ob in enumerate(objects):
        rot,center,size=frame(ob,view)
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=rot
        s=85/size
        ob.scale=(s,s,s)
        ob.location = Vector(((index%3-1)*100,0,50-100*(index//3))) - center*s


def render(view):
    scene = bpy.context.scene
    scene.render.filepath=str(BASE/(view+'.png'))
    bpy.ops.render.render(write_still=True)


def finish(ob):
    arm(ob)
    me=ob.data
    me.materials.append(material(ob.name))
    for face in me.polygons:
        face.use_smooth=True
    me.set_sharp_from_angle(angle=radians(31))
    me.uv_layers.new(name='Surface')
    unwrap(ob)
    ob.select_set(False)


def unwrap(ob):
    best=-1
    me=ob.data
    for angle in (44,36,29,25):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=radians(angle),island_margin=.004,area_weight=.25)
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=True,rotate_method='CARDINAL',margin_method='SCALED',
                                margin=.003,shape_method='AABB')
        bpy.ops.object.mode_set(mode='OBJECT')
        report=check_uv(me)
        print('UV', ob.name, angle, report,flush=True)
        if not report['overlaps'] and report['coverage']>best:
            best=report['coverage']
            chosen=[tuple(loop.uv) for loop in me.uv_layers.active.data]
            ob['UV projection angle']=angle
    if best<0:
        raise ValueError('UV packing failed for '+ob.name)
    for loop,value in zip(me.uv_layers.active.data,chosen):
        loop.uv=value
    bm=bmesh.new()
    bm.from_mesh(me)
    uv=bm.loops.layers.uv.active
    for edge in bm.edges:
        a,b=edge.link_loops
        edge.seam = (a[uv].uv != b.link_loop_next[uv].uv or
                     b[uv].uv != a.link_loop_next[uv].uv)
    bm.to_mesh(me)
    bm.free()
    me.update()


def study():
    scene = reset()
    obs = [build(stem) for stem in FILES]
    for ob in obs:
        finish(ob)
    studio(scene,1800,1200,300,Vector(),Quaternion(),8)
    for view in ('face','back'):
        arrange(obs,view)
        render('material_'+view)


def check_uv(me):
    triangles = []
    min_area = 1
    total_area = 0
    worst_ratio = 1
    for face in me.polygons:
        uv = [me.uv_layers.active.data[i].uv.copy() for i in face.loop_indices]
        a,b,c = [me.vertices[i].co for i in face.vertices]
        u,v,w = uv
        area = abs((v-u).cross(w-u))/2
        min_area = min(min_area,area)
        total_area += area
        p,q=b-a,c-a
        g=(v-u)/p.length
        h=((w-u)-g*q.dot(p.normalized())) / p.normalized().cross(q).length
        trace = g.length_squared+h.length_squared
        det = abs(g.cross(h))
        if det<1e-14:
            raise ValueError(me.name+' collapsed UV triangle')
        ratio=(trace+max(0, trace**2-4*det**2)**.5)/(2*det)
        worst_ratio = max(worst_ratio,ratio)
        for corner in uv:
            assert all(-.0001<=s<=1.0001 for s in corner),corner
        triangles.append((min(i.x for i in uv),max(i.x for i in uv),uv))
    overlaps=0
    for i,(xmin,xmax,tri) in enumerate(triangles):
        for left,right,other in triangles[:i]:
            if right<=xmin or left>=xmax:
                continue
            if (max(p.y for p in tri)<=min(p.y for p in other)
                    or max(p.y for p in other)<=min(p.y for p in tri)):
                continue
            # A common boundary is fine. A positive area overlap is not.
            # Use Python doubles. Test relative to the edge start so shared
            # UVs project to exactly zero even on islands near (1, 1).
            edges=[(a,b) for t in (tri,other) for a,b in zip(t,t[1:]+t[:1])]
            for a,b in edges:
                dx,dy=b.x-a.x,b.y-a.y
                x=[dx*(p.y-a.y)-dy*(p.x-a.x) for p in tri]
                y=[dx*(p.y-a.y)-dy*(p.x-a.x) for p in other]
                if max(x)<=min(y) or max(y)<=min(x):
                    break
            else:
                overlaps+=1
    return dict(min_area=min_area,coverage=round(total_area,4),max_stretch=round(worst_ratio,3),
                overlaps=overlaps)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(stem,path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    ob=bpy.data.objects[stem]
    data=json.loads((BASE/(stem+'.json')).read_text(encoding='utf-8'))
    assert ob.type=='MESH' and ob.library is None and not ob.modifiers
    assert len(ob.data.materials)==1 and ob.active_material.node_tree
    assert ob['SHA256']==digest(Path(ob['Source']))
    assert len(ob.vertex_groups)==len(data['groups'])
    assert list(ob.scale)==[1,1,1] and ob.location.length==0
    report=check(ob)
    assert report['triangles']<=data['triangles']
    assert not report['intersections'] and not report['bad_edges'] and not report['bad_vertices']
    assert report['euler']==2 and report['volume']>0 and report['min_area']>0
    low,high=bounds(ob.data)
    error=max((Vector(data['low'])-low).length,(Vector(data['high'])-high).length)
    assert error<.0001,error
    report.update(source=data['source'],source_sha256=data['sha256'],source_triangles=data['triangles'],
                  bounds_error_m=error,dimensions_m=list(high-low),sha256=digest(path),
                  groups=[g.name for g in ob.vertex_groups],uv=check_uv(ob.data))
    print('VERIFY',stem,report['uv'],flush=True)
    assert not report['uv']['overlaps'] and report['uv']['min_area']>1e-10
    assert not bpy.data.libraries
    return report


def save_models(folder):
    folder.mkdir(exist_ok=True,parents=True)
    for stem in FILES:
        path=folder/(stem+'.blend')
        if path.exists():
            raise FileExistsError(path)
        scene=reset()
        scene.name=stem
        ob=build(stem)
        finish(ob)
        rot,center,size=frame(ob,'face')
        studio(scene,1100,1100,size*1.17,rot.inverted() @ center,rot.inverted(),32)
        arm(ob)
        scene.render.filepath='//'+stem+'.png'
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.shading.type='MATERIAL'
        bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)


def verify_all(folder):
    report={}
    for stem in FILES:
        report[stem]=verify(stem,folder/(stem+'.blend'))
    (folder/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


def load_models(folder):
    scene=reset()
    obs=[]
    for stem in FILES:
        path=folder/(stem+'.blend')
        with bpy.data.libraries.load(str(path), link=False) as (available,objects):
            objects.objects=[stem]
        ob=objects.objects[0]
        scene.collection.objects.link(ob)
        obs.append(ob)
    return scene,obs


def collection_blend(folder):
    dest=folder/'Asteroid_fields.blend'
    if dest.exists():
        raise FileExistsError(dest)
    scene,obs=load_models(folder)
    scene.name='Asteroid fields • 1 m'
    for i,ob in enumerate(obs):
        rotation,center,size=frame(ob,'face')
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=rotation
        ob.location=Vector(((i%3-1)*106,0,55-110*(i//3))) - center
        ob.select_set(False)
    studio(scene,2160,1440,324,Vector(),Quaternion(),26)
    scene.render.filepath='//scale.png'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.shading.type='MATERIAL'
    bpy.context.view_layer.objects.active=obs[2]
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(dest),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    assert not bpy.data.libraries
    assert len(bpy.data.meshes)==len(FILES)
    for stem in FILES:
        ob=bpy.data.objects[stem]
        assert list(ob.scale)==[1,1,1] and ob.type=='MESH'
        assert not check_uv(ob.data)['overlaps']
        assert not check(ob)['intersections']
    blender_workspace.configure_cycles_gpu(bpy.context.scene)
    render(folder.name+'/scale')


def gallery(folder):
    scene,obs=load_models(folder)
    gpu=studio(scene,2160,1440,300,Vector(),Quaternion(),26)
    scene.cycles.use_adaptive_sampling=False
    scene.render.use_persistent_data=False
    for view in ('face','side','back','top'):
        arrange(obs,view)
        render(folder.name+'/'+view)
    clay=bpy.data.materials.new('Silhouette check')
    clay.use_nodes=True
    clay.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.42,.48,.56,1)
    scene.view_layers[0].material_override=clay
    scene.cycles.samples=6
    scene.render.resolution_percentage=75
    for view in ('face','back'):
        arrange(obs,view)
        render(folder.name+'/clay_'+view)
    (folder/'renders.json').write_text(json.dumps(dict(gpu=gpu,blender=bpy.app.version_string,
        models={p.stem:digest(p) for p in folder.glob('*.blend')},
        previews={p.name:digest(p) for p in folder.glob('*.png')}),indent=2),encoding='utf-8')


if __name__=='__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if not args:
        study()
    else:
        folder=BASE/args[0]
        if 'build' in args:
            save_models(folder)
        if 'check' in args:
            verify_all(folder)
        if 'collection' in args:
            collection_blend(folder)
        if 'gallery' in args:
            gallery(folder)

