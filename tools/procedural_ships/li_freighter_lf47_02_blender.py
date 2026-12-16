"""Static LF47 shape studies. Use tools/blender_workspace.py --topic ship_design."""
from pathlib import Path
import bpy
import blender_workspace
import numpy as np
from mathutils import Vector, Quaternion
import sys
import json
import hashlib

blender_workspace.configure('ship_design')
OUT = Path(__file__).resolve().parents[2]/'out/ship_design/li_freighter/prototypes/lf47_02'
# A fixed camera and a common scale for all three hulls.
VIEWS = [
    ('front',(-1,.37,-1.23), (0,.44,-.45), 28.5, 1640,1010),
    ('side',(-1,0,0), (0,.34,-.1), 31.7,1640,790),
    ('aft',(1,.35,1.35), (0,.41,.42), 28.5,1520,1000),
    ('plan',(0,1,0), (0,0,-.1), 31.7,1640,790),
    ('below',(-1,-.58,-1.1),(0,-.2,0),29,1600,970),
    ('bow',(-.77,.5,-1.65),(0,.81,-10.51),12.8,1400,1030),
    ('fan',(-1,.16,-.32),(-3.3,.15,1.9),19.6,1620,920),
    ('rear',(0,0,1),(0,.34,0),14,1240,1170),
    ('keel',(.88,-.47,-1.56),(0,-1.8,-7.21),13.3,1360,1000),
    ('stern',(-.76,.41,1.54),(0,1.9,10.8),13.4,1400,1050),
    ('roof',(.58,1.26,-.77),(0,3.8,1.5),21.1,1510,1150),
    ('hero',(-1,.36,-1.13),(0,.2,-.8),26,2048,1210),
    ('fan_right',(1,.17,-.42),(3.1,-.28,1.9),19,1590,940),
    ('three_quarter',(-1,.39,-.66),(0,.5,-.4),30.6,1860,1010),
]


def native(v):
    x,y,z = v
    return Vector((x,-z,y))


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def surface(name, base, rough=.62):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    mat.diffuse_color = (*base,1)
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = rough
    return mat


def world(scene):
    scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.105,.118,.145,1)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .66
    rig = bpy.data.collections.new('Cameras and lights')
    scene.collection.children.link(rig)
    for name,p,power,width in [
        ('Key',(-7,15,-9),3200,6),('Fill',(9,4,-17),1400,7),
        ('Edge',(5,12,11),4350,7),('Back',(-12,3,14),700,7),('Belly',(-4,-13,-5),560,8)]:
        lamp = bpy.data.lights.new(name,'AREA')
        lamp.energy = power
        lamp.size = width
        light = bpy.data.objects.new(name,lamp)
        rig.objects.link(light)
        light.location = native(p)
        light.rotation_euler = (-light.location).to_track_quat('-Z','Y').to_euler()
    for name,direction,focus,size,w,h in VIEWS:
        cam = bpy.data.cameras.new(name)
        cam.type = 'ORTHO'
        item = bpy.data.objects.new(name,cam)
        rig.objects.link(item)
        axis = native(direction).normalized()
        rot = (-axis).to_track_quat('-Z','Y')
        if name=='plan':
            rot = Quaternion((0,0,1),-np.pi/2)
        cam.ortho_scale = size
        item.rotation_euler = rot.to_euler()
        item.location = native(focus)+axis*58
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 97
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.camera = bpy.data.objects['front']
    scene.render.resolution_x,scene.render.resolution_y = VIEWS[0][-2:]
    scene.cycles.samples = 18
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    rig.hide_viewport = True
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.overlay.show_overlays=False
            space.shading.type='SOLID'
            space.shading.color_type='SINGLE'
            space.shading.show_backface_culling=True
            space.shading.show_cavity=True
            space.shading.cavity_type='WORLD'
            space.region_3d.view_distance=23
            space.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
            space.region_3d.view_perspective='ORTHO'


def build_mesh(col,label,polygons,materials):
    geo = bpy.data.meshes.new(label)
    ids,verts,faces,uv,normals,slots,used = {},[],[],[],[],[],[]
    for name,t in polygons:
        if name not in used:
            used.append(name)
            geo.materials.append(materials[name])
        slots.append(used.index(name))
        indices = []
        for v in t:
            point = tuple(native(v[:3]))
            if label.startswith('Reference ') or point not in ids:
                ids[point] = len(verts)
                verts.append(point)
            indices.append(ids[point])
            uv.append((v[6],1-v[7]))
            normals.append(native(v[3:6]))
        faces.append(indices)
    geo.from_pydata(verts,[],faces)
    assert not geo.validate(),label
    layer=geo.uv_layers.new(name='Native')
    for loop,value in zip(layer.data,uv):
        loop.uv=value
    keep_normals = label.startswith(('Rhino ','Reference ','Window liner'))
    for face,idx in zip(geo.polygons,slots):
        face.material_index=idx
        face.use_smooth=keep_normals
    if keep_normals:
        geo.normals_split_custom_set(normals)
    obj=bpy.data.objects.new(label,geo)
    col.objects.link(obj)
    return obj


def camera_fit(scene,w,h):
    camera = scene.camera
    cam = camera.data
    cam.type = 'PERSP'
    camera.location = camera.rotation_euler.to_quaternion() @ Vector((0,0,66))
    bpy.context.view_layer.update()
    view = camera.matrix_world.inverted()
    pos = np.array([view @ v.co for obj in scene.objects if obj.type=='MESH' for v in obj.data.vertices])
    projected = pos[:,:2]/-pos[:,2:]
    cam.lens = .91*cam.sensor_width/max(np.ptp(projected,axis=0)*[1,w/h])
    cam.shift_x,cam.shift_y = (projected.min(0)+projected.max(0))/2*cam.lens/cam.sensor_width


def render(scene,prefix,views,scale):
    scene.render.resolution_percentage=scale
    scene.render.use_persistent_data=True
    for name,direction,focus,size,w,h in VIEWS:
        if name not in views:
            continue
        scene.render.resolution_x,scene.render.resolution_y=w,h
        scene.camera=bpy.data.objects[name]
        if name=='hero':
            camera_fit(scene,w,h)
        scene.render.filepath=str(OUT/(prefix+name+'.jpg'))
        bpy.ops.render.render(write_still=True)


def references():
    for source in ('rhino','first'):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure('ship_design')
        scene=bpy.context.scene
        blender_workspace.configure_cycles_gpu(scene)
        world(scene)
        clay=surface('Clay',(.42,.42,.42))
        glass=surface('Glazing',(.069,.069,.069),.26)
        rows=json.loads((OUT/(source+'.json')).read_text())
        for i,(name,tris) in enumerate(rows):
            mat=glass if name=='L_glass' else clay
            build_mesh(scene.collection,'Reference '+str(i),[(name,t) for t in tris],{name:mat})
        render(scene,'ref_'+source+'_',['front','side','plan','aft','fan','below','bow','three_quarter'],86)


if __name__=='__main__' and 'refs' in sys.argv:
    references()


def material(name,info):
    dc = tuple(c**2 for c in info['colour'])
    mat = surface(name,dc,.53 if info['image'] else .22)
    nt = mat.node_tree
    shader = nt.nodes.get('Principled BSDF')
    shader.inputs['Metallic'].default_value = .24 if info['image'] else .48
    if info['image']:
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(OUT/info['image']),check_existing=True)
        if not tex.image.packed_file:
            tex.image.pack()
        tex.location = (-690,290)
        mix = nt.nodes.new('ShaderNodeMixRGB')
        mix.location = (-350,300)
        mix.blend_type = 'MULTIPLY'
        mix.inputs[0].default_value = 1
        mix.inputs[2].default_value = (*dc,1)
        nt.links.new(tex.outputs['Color'],mix.inputs[1])
        nt.links.new(mix.outputs[0],shader.inputs['Base Color'])
        nt.nodes.active = tex
    return mat


def inspect(scene):
    import bmesh
    from mathutils.bvhtree import BVHTree
    checks = {}
    for obj in scene.objects:
        if obj.type!='MESH':
            continue
        me=obj.data
        bm=bmesh.new()
        bm.from_mesh(me)
        open_edges=sum(not e.is_contiguous for e in bm.edges)
        bm.free()
        me.calc_loop_triangles()
        verts=np.array([v.co for v in me.vertices])
        indices=np.array([t.vertices[:] for t in me.loop_triangles])
        p=verts[indices]
        layer=np.array([v.uv for v in me.uv_layers.active.data])
        uv=layer[[t.loops[:] for t in me.loop_triangles]]
        a=p[:,1:]-p[:,:1]
        b=uv[:,1:]-uv[:,:1]
        areas=np.linalg.norm(np.cross(a[:,0],a[:,1]),axis=1)*.5
        uv_area=abs(np.linalg.det(b))
        bad=np.flatnonzero(areas<1.e-9)
        flat_uv=np.flatnonzero(uv_area<1.e-10)
        tree=BVHTree.FromPolygons(verts.tolist(),indices.tolist(),all_triangles=True)
        hits=[(i,j) for i,j in tree.overlap(tree) if i<j and not set(indices[i]).intersection(indices[j])]
        custom=obj.name in ('Rhino glazing','Rhino frame','Window liner')
        ratio=None
        if not custom and not len(bad) and not len(flat_uv):
            sigma=np.linalg.svd(np.linalg.inv(b*1024)@a,compute_uv=False)
            ratio=round(float(max(sigma[:,0]/sigma[:,1])),4)
        if not custom and (len(bad) or hits or open_edges or len(flat_uv) or ratio>2.2):
            print('QA',obj.name,'edges',open_edges,'bad',bad[:4],'hits',len(hits),hits[:4],ratio,flat_uv[:4])
        checks[obj.name]=dict(vertices=len(verts),polygons=len(me.polygons),
            quads=sum(len(poly.vertices)==4 for poly in me.polygons),triangles=len(p),
            imported=custom,non_contiguous_edges=open_edges,
            degenerate_triangles=bad.tolist(),flat_uv=flat_uv.tolist(),self_intersections=hits,uv_max_ratio=ratio)
    return checks


def study():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    gpu=blender_workspace.configure_cycles_gpu(scene)
    world(scene)
    clay=surface('Clay',(.42,.42,.42))
    glass=surface('Glazing',(.069,.069,.069),.26)
    data=json.loads((OUT/'geometry.json').read_text())
    mats = {m:glass if m=='L_glass' else clay for m in data['materials']}
    if 'uv' in sys.argv:
        mats = {m:material(m,v) for m,v in data['materials'].items()}
    for item in data['objects']:
        build_mesh(scene.collection,item['label'],item['faces'],
                   mats)
    checks=inspect(scene)
    (OUT/'study_checks.json').write_text(json.dumps(checks,indent=2))
    scene.cycles.samples=6
    render(scene,'edit_uv_' if 'uv' in sys.argv else 'edit_',sys.argv[sys.argv.index('study')+1:],73)


if __name__=='__main__' and 'study' in sys.argv:
    study()


BLEND = OUT/'li_pir_freighter.blend'


def model_collection(label):
    if label in ('Rhino frame','Rhino glazing','Window liner','Cabin fairing','Visor'):
        return '01   Cockpit'
    if 'Roof' in label or label in ('Centre roof spine','Turtleback','Dorsal step','Power house','Power house slats'):
        return '03   Roof'
    if 'Fan' in label or 'Shoulder' in label:
        return '04   Port' if label.startswith('L ') else '05   Starboard'
    if 'Keel' in label or 'Ventral' in label or 'Chine' in label:
        return '06   Underside'
    if 'Hex' in label:
        return '07   Exhaust'
    return '02   Hull'


def check_sources(scene,data):
    # Compare every original corner after Blender has saved and loaded the file.
    xyz=[]
    for row in data['objects']:
        obj=scene.objects[row['label']]
        me=obj.data
        assert not obj.animation_data
        assert len(row['faces'])==len(me.polygons)
        layer=me.uv_layers['Native'].data
        for (mat,faces),poly in zip(row['faces'],me.polygons):
            assert me.materials[poly.material_index].name==mat
            assert len(faces)==len(poly.vertices)
            for original,v,i in zip(faces,poly.vertices,poly.loop_indices):
                assert tuple(native(original[:3]))==tuple(me.vertices[v].co)
                xyz.append(original[:3])
                assert (Vector((original[6],1-original[7]))-layer[i].uv).length<1.e-6
                if me.has_custom_normals:
                    assert (native(original[3:6])-me.corner_normals[i].vector).length<.001
    packed=[]
    for name,m in data['materials'].items():
        if m['image']:
            img=next(n.image for n in bpy.data.materials[name].node_tree.nodes if n.type=='TEX_IMAGE')
            assert img.packed_file
            assert hashlib.sha256(img.packed_file.data).hexdigest()==sha(OUT/m['image'])
            packed.append(img.name)
    return dict(extent_xyz=np.ptp(xyz,axis=0).tolist(),packed=sorted(set(packed)),
                vertex_and_uv_corners=len(xyz),custom_normals_verified=True)


def save_model():
    if BLEND.exists():
        raise FileExistsError('Keep the working Blend and inspect any new edits.')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    scene.name='li_pir_freighter   LF47 02'
    blender_workspace.configure_cycles_gpu(scene)
    world(scene)
    data=json.loads((OUT/'geometry.json').read_text())
    mats={m:material(m,v) for m,v in data['materials'].items()}
    collections=sorted(set(model_collection(row['label']) for row in data['objects']))
    for name in collections:
        scene.collection.children.link(bpy.data.collections.new(name))
    for row in data['objects']:
        col=bpy.data.collections[model_collection(row['label'])]
        obj=build_mesh(col,row['label'],row['faces'],mats)
        obj['source_part']=row['owner']
    scene.camera=bpy.data.objects['hero']
    camera_fit(scene,2048,1210)
    scene.render.resolution_x=2048
    scene.render.resolution_y=1210
    scene.render.resolution_percentage=100
    scene.render.filepath='//'
    scene['revision']='LF47/02'
    scene['geometry_sha256']=sha(OUT/'geometry.json')
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.shading.single_color=(.52,.52,.52)
            view.shading.cavity_type='BOTH'
            view.overlay.show_overlays=True
            view.overlay.show_floor=False
            view.overlay.show_axis_x=False
            view.overlay.show_axis_y=False
            view.overlay.show_cursor=False
            view.region_3d.view_rotation=bpy.data.objects['three_quarter'].rotation_euler.to_quaternion()
            view.region_3d.view_distance=21
    checks=inspect(scene)
    for n,row in checks.items():
        assert not row['degenerate_triangles'] and not row['self_intersections'],(n,row)
        if not row['imported']:
            assert not row['non_contiguous_edges'] and not row['flat_uv'],(n,row)
    check_sources(scene,data)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    print('DONE saved',BLEND)


def reopen():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    device=blender_workspace.configure_cycles_gpu(scene)
    assert scene['geometry_sha256']==sha(OUT/'geometry.json')
    data=json.loads((OUT/'geometry.json').read_text())
    proof=check_sources(scene,data)
    checks=inspect(scene)
    for n,row in checks.items():
        assert not row['degenerate_triangles'] and not row['self_intersections'],(n,row)
        if not row['imported']:
            assert not row['non_contiguous_edges'] and not row['flat_uv'],(n,row)
    totals={k:sum(r[k] for r in checks.values()) for k in ('vertices','polygons','triangles','quads')}
    report=dict(file=str(BLEND),sha256=sha(BLEND),geometry=scene['geometry_sha256'],
                reopened=True,device=device,objects=len(checks),totals=totals,**proof,meshes=checks)
    (OUT/'review.json').write_text(json.dumps(report,indent=2))
    print('DONE checked',totals,proof)
    return scene


def previews(scene):
    # All display overrides are temporary. Keep the saved material slots native.
    views=[v[0] for v in VIEWS]
    render(scene,'uv_',views,100)
    clay=surface('Clay',(.42,.42,.42))
    glass=surface('Glazing',(.069,.069,.069),.26)
    for obj in scene.objects:
        if obj.type=='MESH':
            for slot in obj.material_slots:
                slot.material=glass if slot.material.name=='L_glass' else clay
    render(scene,'clay_',views,100)


if __name__=='__main__' and 'save' in sys.argv:
    save_model()
    reopen()
if __name__=='__main__' and 'previews' in sys.argv:
    previews(reopen())
