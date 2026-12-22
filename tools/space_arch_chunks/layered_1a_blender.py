"""Space Arch 1A. Use the blender_workspace wrapper with topic space_arch_chunks."""
from pathlib import Path
import sys
import hashlib
import json
from math import radians
import bpy
import bmesh
from mathutils import Vector, Quaternion
import blender_workspace

blender_workspace.configure('space_arch_chunks')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_blender import arm, bounds, check, check_uv, reset, studio
import layered_1a_surface as surface

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'out/space_arch_chunks/chunk1a/layered'
NAME='space_arch_chunk1a'


def load_maps():
    maps={}
    for name,item in DATA['textures'].items():
        path=BASE/item['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256']
        image=bpy.data.images.load(str(path))
        image.name=name
        assert tuple(image.size)==(2048,2048),image.name
        image.pack()
        maps[name]=image
    return maps


def rows(me):
    # FL FVF 0x112. UV seams and split normals produce separate entries.
    return len(set((loop.vertex_index,tuple(me.corner_normals[loop.index].vector),
                    tuple(me.uv_layers.active.data[loop.index].uv)) for loop in me.loops))


def unwrap(ob):
    me=ob.data
    me.uv_layers.new(name='Surface')
    choices=[]
    me.set_sharp_from_angle(angle=radians(70))
    for limit,points in DATA['uv'].items():
        for face,coords in zip(me.polygons,points):
            for idx,uv in zip(face.loop_indices,coords):
                me.uv_layers.active.data[idx].uv=uv
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=True,rotate_method='CARDINAL',margin_method='SCALED',
                                margin=.003,shape_method='AABB')
        bpy.ops.object.mode_set(mode='OBJECT')
        uv=check_uv(me)
        count=rows(me)
        print('UV',limit,count,uv,flush=True)
        if uv['overlaps']==0 and count<=381 and uv['min_area']>0:
            choices.append((count,limit,[tuple(loop.uv) for loop in me.uv_layers.active.data]))
    if not choices:
        raise ValueError('Check UV and vertex splits')
    count,angle,coords=choices[0]
    for loop,value in zip(me.uv_layers.active.data,coords):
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
    assert rows(me)<=381 and check_uv(me)['overlaps']==0
    ob['UV projection angle']=angle


def make_mesh(raw=False):
    data=DATA['original'] if raw else DATA
    name='arch_ast1 • Reference' if raw else NAME
    me=bpy.data.meshes.new(name)
    me.from_pydata(data['vertices'],[],data['faces'])
    me.update()
    ob=bpy.data.objects.new(name,me)
    bpy.context.scene.collection.objects.link(ob)
    arm(ob)
    for poly in me.polygons:
        poly.use_smooth=True
    if raw:
        layer=me.uv_layers.new(name='Original')
        for face,coords in zip(me.polygons,data['uv']):
            for idx,uv in zip(face.loop_indices,coords):
                layer.data[idx].uv=uv
        me.normals_split_custom_set([n for tri in data['normals'] for n in tri])
    else:
        print('Shape',check(ob),flush=True)
        assert not me.validate(verbose=True)
        for label,idx in data['groups'].items():
            ob.vertex_groups.new(name=label).add(idx,1,'REPLACE')
        unwrap(ob)
        ob['Game source']=DATA['source']
        ob['Source SHA256']=DATA['sha256']
        ob['Source triangles']=289
        ob['Source rows']=381
        ob['Axes']='Blender X,Y,Z = FL X,-Z,Y'
    return ob


def set_view(scene,key):
    # Fit the native and edited mesh to one camera based on native vertices.
    direction=Vector(DATA['views'][key]).normalized()
    camera=scene.camera
    q=direction.to_track_quat('Z','Y')
    pts=[q.inverted() @ Vector(v) for v in DATA['original']['vertices']]
    low,high=[Vector(f(v[i] for v in pts) for i in range(3)) for f in (min,max)]
    center=q @ ((low+high)*.5)
    width=max(high.x-low.x,high.y-low.y)*1.12
    camera.rotation_euler=q.to_euler()
    camera.location=center+direction*11000
    camera.data.ortho_scale=width
    camera.data.clip_start=2
    camera.data.clip_end=50000
    return q,center,width


def make_studio(scene):
    rotation=Vector(DATA['views']['angle']).to_track_quat('Z','Y') @ Quaternion((1,0,0),radians(-90))
    gpu=studio(scene,1280,1280,5000,Vector(),rotation,16)
    bpy.data.lights['Bounce'].energy=2.7
    bpy.data.lights['Below'].energy=1.1
    bpy.data.lights['Key'].energy=5.1
    lamp=bpy.data.lights.new('Soft front','SUN')
    lamp.color=(.92,.94,1)
    lamp.energy=1.8
    lamp.angle=.30
    fill=bpy.data.objects.new(lamp.name,lamp)
    bpy.data.collections['Studio'].objects.link(fill)
    fill.rotation_euler=Vector((-.20,1,-.12)).to_track_quat('-Z','Y').to_euler()
    fill.hide_set(True)
    q,center,width=set_view(scene,'angle')
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.clip_start=1
            view.clip_end=65000
            rv=view.region_3d
            rv.view_rotation=q
            rv.view_location=center
            rv.view_distance=width*.90
            view.shading.type='MATERIAL'
    return gpu


def render(folder,key,output):
    scene=bpy.context.scene
    set_view(scene,key)
    scene.render.filepath=str(folder/(output+'.png'))
    bpy.ops.render.render(write_still=True)


def build(folder):
    scene=reset()
    scene.name='Space Arch • Chunk 1A'
    ob=make_mesh()
    maps=load_maps()
    ob.data.materials.append(surface.layered(maps))
    make_studio(scene)
    scene.render.filepath='//space_arch_chunk1a.png'
    scene.cycles.samples=32
    path=folder/(NAME+'.blend')
    if path.exists():
        raise FileExistsError(path)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)


def reopen(folder):
    path=folder/(NAME+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    scene=bpy.context.scene
    ob=bpy.data.objects[NAME]
    assert not bpy.data.libraries and not ob.modifiers
    assert len(bpy.data.meshes)==1 and len(ob.data.materials)==1
    assert ob.location.length==0 and list(ob.scale)==[1,1,1]
    result=check(ob)
    assert result['bad_edges']==result['bad_vertices']==result['intersections']==0
    assert result['euler']==0 and result['min_area']>0 and result['volume']>0
    assert result['triangles']<=289 and len(ob.data.loops)<=867
    result.update(rows=rows(ob.data),uv=check_uv(ob.data))
    assert result['rows']<=381 and not result['uv']['overlaps']
    low,high=bounds(ob.data)
    raw=DATA['original']['vertices']
    for bound,func in [(low,min),(high,max)]:
        assert all(bound[i]==func(v[i] for v in raw) for i in range(3))
    assert [list(v.co) for v in ob.data.vertices]==[list(Vector(v)) for v in DATA['vertices']]
    assert [list(p.vertices) for p in ob.data.polygons]==DATA['faces']
    for name,item in DATA['textures'].items():
        image=bpy.data.images[name]
        assert image.packed_file and tuple(image.size)==(2048,2048)
        assert hashlib.sha256(image.packed_file.data).hexdigest()==item['sha256']
    result.update(source=DATA['source'],source_sha256=DATA['sha256'],textures=DATA['textures'],
                  blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  dimensions=list(high-low),min=list(low),max=list(high),views=DATA['silhouettes'],
                  renderer=blender_workspace.configure_cycles_gpu(scene),blender=bpy.app.version_string)
    print('CHECK',result['triangles'],result['rows'],result['uv'],flush=True)
    (folder/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return scene


def gallery(folder,quick):
    scene=reopen(folder)
    scene.cycles.samples=8 if quick else 26
    scene.cycles.use_adaptive_sampling=False
    scene.render.resolution_percentage=85 if quick else 110
    render(folder,'angle','angle')
    if quick:
        return
    for view in ('front','side','back','top','left'):
        render(folder,view,view)
    clay=bpy.data.materials.new('Shape • neutral')
    clay.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.43,.46,.51,1)
    scene.view_layers[0].material_override=clay
    scene.cycles.samples=8
    for view in ('angle','front','back'):
        render(folder,view,'clay_'+view)
    bpy.data.objects[NAME].hide_render=True
    arm_ref=make_mesh(raw=True)
    for view in ('angle','front','back'):
        render(folder,view,'reference_clay_'+view)
    scene.view_layers[0].material_override=None
    arm_ref.data.materials.append(surface.reference(bpy.data.images))
    render(folder,'angle','reference')
    report={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.iterdir() if p.suffix in ('.png','.blend')}
    (folder/'renders.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    destination=BASE/args[0]
    control=destination/'authoring.json'
    if not control.exists() and args[0] in ('01','02','03'):
        control=BASE/'authoring.json'
    DATA=json.loads(control.read_text(encoding='utf-8'))
    destination.mkdir(exist_ok=True,parents=True)
    if 'make' in args:
        build(destination)
    if 'quick' in args or 'render' in args:
        gallery(destination,'quick' in args)
    elif 'verify' in args:
        reopen(destination)


