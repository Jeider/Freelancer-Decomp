"""Edit the verified LF47/02 working file in memory. Only save the new Blend."""
from pathlib import Path
import sys
import json
from collections import Counter

import bpy
import numpy as np
from mathutils import Quaternion, Vector
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_freighter_lf47_02_blender as lf

OUT = lf.OUT.parent/'lf47_03'
BLEND = OUT/'li_pir_freighter_03.blend'
VIEWS = {name:(size,w,h) for name,_,_,size,w,h in lf.VIEWS}
VIEWS.update(bottom=(30.8,1810,790),bridge=(21.5,1740,946),starboard=(32,1720,812))


def setup():
    scene=bpy.context.scene
    blender_workspace.configure('ship_design')
    gpu=blender_workspace.configure_cycles_gpu(scene)
    return scene,gpu


def read():
    result=json.loads((OUT/'geometry_03.json').read_text())
    for spec in result['materials'].values():
        if spec['image']:
            spec['image']=str(OUT/spec['image'])
    return result


def rig(scene):
    cams=bpy.data.collections['Cameras and lights']
    for name,direction,focus in [('bottom',(0,-1,0),(0,0,0)),
                                 ('bridge',(-.34,-1,-.28),(0,-2,-1.62)),
                                 ('starboard',(1,0,0),(0,.34,-.1))]:
        camera=bpy.data.cameras.new(name)
        camera.type='ORTHO'
        camera.ortho_scale=VIEWS[name][0]
        item=bpy.data.objects.new(name,camera)
        cams.objects.link(item)
        axis=lf.native(direction).normalized()
        item.location=lf.native(focus)+58*axis
        if name=='bottom':
            rot=Quaternion((0,0,1),-np.pi/2) @ Quaternion((1,0,0),np.pi)
        else:
            rot=(-axis).to_track_quat('-Z','Y')
        item.rotation_euler=rot.to_euler()
    # Keep all original camera positions and scale, including the rear
    # camera from the marked screenshot. Give the recessed details fill light.
    bpy.data.lights['Belly'].energy=1020
    bpy.data.lights['Back'].energy=1300
    bpy.data.lights['Fill'].energy=1670
    for name,p,energy,width in [
        ('Bow bounce',(-2,1,-21),490,6),('Aft bounce',(2,.5,20),525,5),
        ('Side bounce',(-16,1,1),465,7)]:
        light=bpy.data.lights.new(name,'AREA')
        light.energy=energy
        light.size=width
        ob=bpy.data.objects.new(name,light)
        cams.objects.link(ob)
        ob.location=lf.native(p)
        ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
    scene.view_settings.exposure=.29
    scene.camera=scene.objects['hero']


def edit(data):
    assert lf.sha(lf.BLEND)==data['source']
    bpy.ops.wm.open_mainfile(filepath=str(lf.BLEND))
    scene,device=setup()
    old=json.loads((lf.OUT/'geometry.json').read_text())
    lf.check_sources(scene,old)
    scene.name='li_pir_freighter   LF47 03'
    scene['revision']='LF47/03'
    scene['geometry_sha256']=sha_geometry()
    scene['source_blend_sha256']=data['source']
    rig(scene)
    materials={}
    for name,spec in data['materials'].items():
        mat=bpy.data.materials.get(name)
        if mat is None:
            mat=lf.material(name,spec)
        if spec['image']:
            image=bpy.data.images[Path(spec['image']).name]
            node=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
            assert node.image.packed_file.data==image.packed_file.data
            node.image=image
        materials[name]=mat
        mat['library']=spec['library']
        mat['texture']=spec['texture']
    retained={'Rhino frame','Rhino glazing','Window liner'}
    for ob in list(scene.objects):
        if ob.type=='MESH' and ob.name not in retained:
            bpy.data.objects.remove(ob,do_unlink=True)
    for row in data['objects']:
        label=row['label']
        if label in retained:
            continue
        col=lf.model_collection(label)
        if label=='Transverse belly':
            col='06   Underside'
        obj=lf.build_mesh(bpy.data.collections[col],label,row['faces'],materials)
        obj['source_part']=row['owner']
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.shading.type='MATERIAL'
            view.shading.studio_light='studio.exr'
            view.shading.studiolight_background_alpha=0
            view.shading.studiolight_intensity=1.25
    return scene,device


def render(scene,prefix,names,scale=100):
    scene.render.resolution_percentage=scale
    scene.render.use_persistent_data=True
    for name in names:
        size,w,h=VIEWS[name]
        scene.camera=scene.objects[name]
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        scene.render.filepath=str(OUT/(prefix+name+'.jpg'))
        bpy.ops.render.render(write_still=True)


def study(args):
    data=read()
    scene,device=edit(data)
    checks=lf.inspect(scene)
    (OUT/'study_checks.json').write_text(json.dumps(checks,indent=2))
    print('DONE',lf.check_sources(scene,data))
    scene.cycles.samples=7
    render(scene,args[0]+'_',args[1:],73)


if __name__=='__main__' and 'study' in sys.argv:
    study(sys.argv[sys.argv.index('study')+1:])


def belly_check(scene):
    # The complete underside must be one welded shell. Walk edges rather
    # than assuming that a single Blender object has only one component.
    obj=scene.objects['Transverse belly']
    me=obj.data
    neighbors=[set() for v in me.vertices]
    for e in me.edges:
        a,b=e.vertices
        neighbors[a].add(b)
        neighbors[b].add(a)
    visited={0}
    queue=[0]
    while queue:
        for i in neighbors[queue.pop()]:
            if i not in visited:
                visited.add(i)
                queue.append(i)
    assert len(visited)==len(me.vertices)
    assert len(me.vertices)-len(me.edges)+len(me.polygons)==2
    # Probe the flats, the bottoms of the slots and the sole in the
    # orthogonal underside view. Every sample must hit a front face first.
    rows=[(1119,951,1.20),(1186,916,1.50)]
    for u in range(1190,1354,24):
        rows.extend([(u+8,907,1.50),(u+19,916,1.50)])
    deviation=0.
    for u,v,span in rows:
        for x in np.linspace(-span,span,51):
            ok,point,normal,_=obj.ray_cast((x,(1252-u)/15.55,-8),(0,0,1))
            assert ok and normal.z<-.999,(x,u,normal)
            deviation=max(deviation,abs(point.z-(859-v)/17.7))
    assert deviation<.00001
    return dict(components=1,vertices=len(visited),rows=len(rows),rays=len(rows)*51,
                max_height_error=deviation)


def review(scene,device,data):
    proof=lf.check_sources(scene,data)
    checks=lf.inspect(scene)
    for name,row in checks.items():
        assert not row['degenerate_triangles'] and not row['self_intersections'],(name,row)
        if not row['imported']:
            assert not row['non_contiguous_edges'] and not row['flat_uv'],(name,row)
    assert all(not obj.name.endswith(' slats') for obj in scene.objects)
    assert not bpy.data.actions
    assert len(proof['packed'])==6
    totals={k:sum(r[k] for r in checks.values()) for k in ('vertices','polygons','triangles','quads')}
    material_faces=Counter()
    for obj in scene.objects:
        if obj.type=='MESH':
            for p in obj.data.polygons:
                material_faces[obj.data.materials[p.material_index].name]+=1
    extents={}
    for s in ('R','L'):
        coords=np.array([v.co for kind in (' casting',' lens')
                         for v in scene.objects[s+' Fan'+kind].data.vertices])
        assert abs(coords[:,2].min()+1.69)<.002
        assert abs(abs(coords[:,0]).max()-4.47)<.00001
        assert abs(coords[:,1].min()+6.56)<.001
        extents[s]={'x_tip':float(abs(coords[:,0]).max()),'height_min':float(coords[:,2].min()),
                    'length':float(np.ptp(coords[:,1])),'aft':float(-coords[:,1].min())}
    return dict(source=data['source'],libraries=data['sources'],geometry=sha_geometry(),
                device=device,objects=len(checks),totals=totals,**proof,meshes=checks,
                belly=belly_check(scene),fans=extents,material_faces=material_faces)


def sha_geometry():
    return lf.sha(OUT/'geometry_03.json')


def save():
    if BLEND.exists():
        raise FileExistsError('Keep the working Blend and inspect manual edits.')
    data=read()
    scene,device=edit(data)
    original=review(scene,device,data)
    assert max(r['uv_max_ratio'] or 0 for r in original['meshes'].values())<2.2
    print('QA',original['belly'],original['totals'])
    scene.render.resolution_percentage=100
    scene.render.filepath='//'
    scene.cycles.samples=18
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=setup()
    checked=review(scene,device,data)
    assert checked==original
    checked.update(file=str(BLEND),sha256=lf.sha(BLEND),reopened=True)
    (OUT/'review_03.json').write_text(json.dumps(checked,indent=2))
    print('DONE saved',checked['sha256'],checked['packed'])


def previews():
    checked=json.loads((OUT/'review_03.json').read_text())
    assert lf.sha(BLEND)==checked['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=setup()
    assert scene['geometry_sha256']==sha_geometry()
    names=['hero','three_quarter','bridge','bottom','rear','side','starboard','bow','front',
           'fan','fan_right','roof','aft','stern','below','plan','keel']
    render(scene,'model_',names)
    print('DONE rendered',len(names))


if __name__=='__main__' and 'save' in sys.argv:
    save()
if __name__=='__main__' and 'previews' in sys.argv:
    previews()


def comparisons():
    # The LF47/02 and Rhino meshes are rendered separately, never saved
    # into the new working file. Keep the same orthographic cameras.
    assert lf.sha(lf.BLEND)==read()['source']
    bpy.ops.wm.open_mainfile(filepath=str(lf.BLEND))
    scene,_=setup()
    rig(scene)
    scene.cycles.samples=9
    render(scene,'prior_',['bottom','bridge','starboard'],89)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene,_=setup()
    lf.world(scene)
    rig(scene)
    scene.cycles.samples=10
    info=json.loads((OUT/'reference/native.json').read_text())
    rows=json.loads((lf.OUT/'rhino.json').read_text())
    mats={name:lf.material(name,spec) for name,spec in info.items()}
    for i,(name,faces) in enumerate(rows):
        lf.build_mesh(scene.collection,'Reference '+str(i),[(name,t) for t in faces],mats)
    render(scene,'rhino_',['front','side','bottom','rear','fan','bridge','three_quarter','bow'],84)


if __name__=='__main__' and 'comparisons' in sys.argv:
    comparisons()
