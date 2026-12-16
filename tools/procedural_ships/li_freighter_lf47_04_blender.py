"""Edit, reopen and inspect LF47/04. Run through tools/blender_workspace.py."""
from pathlib import Path
import sys
import json

import bpy
import numpy as np
from mathutils import Vector, Quaternion, Matrix
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_freighter_lf47_03_blender as prev

lf=prev.lf
OUT=prev.OUT.parent/'lf47_04'
BLEND=OUT/'li_pir_freighter_04.blend'
GEOMETRY=OUT/'geometry_04.json'
VIEWS=dict(prev.VIEWS)
VIEWS.update(chase=(15.4,1620,1320),transom=(7.55,1390,1540),cheek=(8.55,1540,900),
             machinery=(10.8,1510,1170),wing=(13.51,1710,820),folded=(14,1240,1170))


def read():
    result=json.loads(GEOMETRY.read_text())
    for spec in result['materials'].values():
        if spec['image']:
            spec['image']=str(prev.OUT/spec['image'])
    return result


def rig(scene):
    cams=bpy.data.collections['Cameras and lights']
    for name,direction,focus in [('chase',(0,.303,1),(0,1.43,2.4)),
                                 ('transom',(0,0,1),(0,1.996,12.61)),
                                 ('cheek',(-1,0,0),(-2,.45,-10.11)),
                                 ('machinery',(-1,.11,.21),(-2,1.9,9.6)),
                                 ('wing',(-1,.095,-.046),(-3,.5,.89))]:
        camera=bpy.data.cameras.new(name)
        camera.type='ORTHO'
        item=bpy.data.objects.new(name,camera)
        cams.objects.link(item)
        axis=lf.native(direction).normalized()
        camera.ortho_scale=VIEWS[name][0]
        item.location=lf.native(focus)+58*axis
        item.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
        if name=='chase':
            camera.type='PERSP'
            camera.lens=81
            item.location=lf.native(focus)+45*axis
    scene.camera=scene.objects['aft']
    bpy.context.view_layer.update()
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_distance=21
            space.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()


def edit(data):
    assert lf.sha(prev.BLEND)==data['source']
    bpy.ops.wm.open_mainfile(filepath=str(prev.BLEND))
    scene,device=prev.setup()
    lf.check_sources(scene,prev.read())
    print('GPU',device)
    scene.name='li_pir_freighter   LF47 04'
    scene['revision']='LF47/04'
    scene['geometry_sha256']=lf.sha(GEOMETRY)
    scene['source_blend_sha256']=data['source']
    rig(scene)
    mats={}
    for name,spec in data['materials'].items():
        mat=bpy.data.materials.get(name)
        if mat is None:
            mat=lf.material(name,spec)
            if spec['image']:
                tex=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
                img=bpy.data.images[Path(spec['image']).name]
                assert img.packed_file.data==tex.image.packed_file.data
                tex.image=img
        mats[name]=mat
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
        if label.endswith((' Yoke',' bridge',' Aft vent')):
            col='07   Exhaust'
        obj=lf.build_mesh(bpy.data.collections[col],label,row['faces'],mats)
        obj['source_part']=row['owner']
    motion_guides(scene)
    bpy.context.view_layer.update()
    return scene,device


def render(scene,prefix,names,scale=100):
    scene.render.resolution_percentage=scale
    scene.render.use_persistent_data=True
    for name in names:
        if name=='folded':
            position_fans(scene,True)
        size,w,h=VIEWS[name]
        scene.camera=scene.objects['rear' if name=='folded' else name]
        if name=='chase':
            # Centre the projected bounds for the gallery's portrait crop.
            scene.camera.data.shift_y=-.078
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        scene.render.filepath=str(OUT/(prefix+name+'.jpg'))
        bpy.ops.render.render(write_still=True)
        if name=='folded':
            position_fans(scene,False)


def study(args):
    data=read()
    scene,device=edit(data)
    checks=lf.inspect(scene)
    print('CHECKS',lf.check_sources(scene,data))
    (OUT/'study_checks.json').write_text(json.dumps(checks,indent=2))
    scene.cycles.samples=6
    render(scene,args[0]+'_',args[1:],67)


def density(scene,details=False):
    # Singular values by evaluated Blender triangle. Area weighting keeps
    # large hull panels from being lost in the number of small bevels.
    breakdown={}
    areas=[]
    floors=[]
    aspects=[]
    for ob in scene.objects:
        if ob.type!='MESH' or ob.name in ('Rhino glazing','Rhino frame','Window liner'):
            continue
        me=ob.data
        me.calc_loop_triangles()
        points=np.array([v.co for v in me.vertices])
        p=points[[t.vertices[:] for t in me.loop_triangles]]
        layer=np.array([v.uv for v in me.uv_layers['Native'].data])
        tex=layer[[t.loops[:] for t in me.loop_triangles]]
        duv=(tex[:,1:]-tex[:,:1])*1024
        xyz=p[:,1:]-p[:,:1]
        a=np.linalg.norm(np.cross(xyz[:,0],xyz[:,1]),axis=1)*.5
        if np.min(np.abs(np.linalg.det(duv)))<1.e-7:
            print('BAD UV',ob.name)
            continue
        sv=np.linalg.svd(np.linalg.inv(duv)@xyz,compute_uv=False)
        floor=1/sv[:,0]
        ratio=sv[:,0]/sv[:,1]
        bad=np.flatnonzero((ratio>1.33)|(floor<100))
        if details and len(bad):
            print('Density',ob.name,[(me.loop_triangles[int(i)].polygon_index,
                  round(float(floor[i]),2),round(float(ratio[i]),2)) for i in bad[:12]])
        areas.extend(a.tolist())
        floors.extend(floor.tolist())
        aspects.extend(ratio.tolist())
        tiled=np.flatnonzero((tex.min((1,2))<0)|(tex.max((1,2))>1))
        breakdown[ob.name]=dict(min_ppm=float(floor.min()),max_ratio=float(ratio.max()),
                area_m2=float(a.sum()),under_90=float(a[floor<90].sum()),outside_unit=len(tiled))
    areas=np.array(areas)
    floors=np.array(floors)
    order=np.argsort(floors)
    median=order[np.searchsorted(areas[order].cumsum(),areas.sum()/2)]
    out=dict(min_ppm=min(floors),area_median_ppm=float(floors[median]),
             max_ratio=max(aspects),area_m2=float(areas.sum()),
             under_90_m2=float(areas[floors<90].sum()),
             under_100_m2=float(areas[floors<100].sum()),
             triangles=sum(1 for v in floors),meshes=breakdown)
    print('Density floor/median/ratio/under90',out['min_ppm'],out['area_median_ppm'],
          out['max_ratio'],out['under_90_m2'])
    return out


def sweep(scene,stroke,rise):
    # Monitor the decorated panels, lens and exposed sides separately
    # from the deep, as yet uncut mounting root.
    from mathutils.bvhtree import BVHTree
    static={}
    for ob in scene.objects:
        if ob.type=='MESH' and ' Fan ' not in ob.name:
            static[ob.name]=BVHTree.FromObject(ob,bpy.context.evaluated_depsgraph_get())
    result={}
    for side,sign in [('R',1),('L',-1)]:
        ob=scene.objects[side+' Fan casting']
        lens=scene.objects[side+' Fan lens']
        faces=[list(f.vertices) for f in ob.data.polygons]
        glass=[list(f.vertices) for f in lens.data.polygons]
        poses=[]
        for t in np.linspace(0,1,13):
            offset=Vector((-sign*stroke*t,0,rise*t))
            casting=BVHTree.FromPolygons([v.co+offset for v in ob.data.vertices],faces)
            tip=BVHTree.FromPolygons([v.co+offset for v in lens.data.vertices],glass)
            touched={}
            for name,other in static.items():
                ids=sorted(set(a for a,b in casting.overlap(other)))
                gl=tip.overlap(other)
                if ids or gl:
                    touched[name]=dict(casting=ids,windows=[i for i in ids if 53<=i<=99],lens=len(gl))
            poses.append(touched)
        result[side]=poses
        print('CHECKS sweep',side,'contacts on panels or lens',
              sum(len(h['windows'])+h['lens'] for pose in poses for h in pose.values()))
    return result


def probe():
    data=read()
    scene,device=edit(data)
    checks=lf.inspect(scene)
    density(scene,True)
    prev.belly_check(scene)
    for dx,dy in [(1,.2),(.61,.04),(TRAVEL,RISE)]:
        sweep(scene,dx,dy)
    scene.cycles.samples=6
    render(scene,'d_',['folded','rear','cheek','starboard','chase','plan'],63)


TRAVEL=.52
RISE=.104
GUIDES='08   Motion guides'


def motion_guides(scene):
    collection=bpy.data.collections.new(GUIDES)
    scene.collection.children.link(collection)
    collection.hide_render=True
    def mark(name,pt,kind='PLAIN_AXES',size=.17):
        obj=bpy.data.objects.new(name,None)
        collection.objects.link(obj)
        obj.location=pt
        obj.empty_display_type=kind
        obj.empty_display_size=size
        obj.show_in_front=True
        obj.show_name=True
        return obj

    for side,sign in [('R',1),('L',-1)]:
        flight=lf.native((sign*2.686,.5,.9))
        base=flight+Vector((-sign*TRAVEL,0,RISE))
        axis=mark(side+' Fan slide',flight,'ARROWS',.43)
        axis['flight']=list(flight)
        axis['dock']=list(base)
        axis['travel_m']=TRAVEL
        mark(side+' Dock',base,'CUBE',.122)
        for part in (' casting',' lens'):
            ob=scene.objects[side+' Fan'+part]
            ob.parent=axis
            ob.matrix_parent_inverse=Matrix.Translation(-flight)
        # A proposed straight hinge on the pitched deck. No linkage to
        # solid panels until the bay has been separated from the deck.
        start=lf.native((1.436*sign,3.717,(1194-1252)/15.55))
        end=lf.native((1.436*sign,4.987,(1284-1252)/15.55))
        along=(end-start).normalized()
        pivot=(start+end)*.5
        hinge=mark(side+' Bay axis',start,'SINGLE_ARROW',(end-start).length)
        hinge.rotation_euler=along.to_track_quat('Z','Y').to_euler()
        hinge['end']=list(end)
        hinge['proposed_degrees']=-sign*105.
        vector=Vector((-sign*1.41,0,0))
        mark(side+' Bay closed',pivot+vector,'CIRCLE',.08)
        opened=Quaternion(along,np.radians(-sign*105))@vector
        mark(side+' Bay open',pivot+opened,'CIRCLE',.12)
    collection.hide_viewport=True


def position_fans(scene,folded):
    for side in ('R','L'):
        ctrl=scene.objects[side+' Fan slide']
        ctrl.location=ctrl['dock' if folded else 'flight']
    bpy.context.view_layer.update()
    for side,sign in [('R',1),('L',-1)]:
        for part in (' casting',' lens'):
            ob=scene.objects[side+' Fan'+part]
            expected=Vector((-sign*TRAVEL,0,RISE)) if folded else Vector((0,0,0))
            assert (ob.matrix_world.translation-expected).length<1.e-6,ob.name


if __name__=='__main__' and 'draft' in sys.argv:
    study(sys.argv[sys.argv.index('draft')+1:])
if __name__=='__main__' and 'probe' in sys.argv:
    probe()


def validate(scene,data,device):
    proof=lf.check_sources(scene,data)
    checks=lf.inspect(scene)
    assert len(proof['packed'])==6
    assert not bpy.data.actions
    assert scene['geometry_sha256']==lf.sha(GEOMETRY)
    assert scene['source_blend_sha256']==lf.sha(prev.BLEND)==data['source']
    assert all(lf.sha(Path(src))==digest for src,digest in data['sources'].items())
    assert len(checks)==len(data['objects'])
    for name,row in checks.items():
        assert not row['degenerate_triangles'] and not row['self_intersections'],(name,row)
        if not row['imported']:
            assert not row['non_contiguous_edges'] and not row['flat_uv'],(name,row)
            me=scene.objects[name].data
            positions=np.array([v.co for v in me.vertices])
            tris=positions[[t.vertices[:] for t in me.loop_triangles]]
            volume=np.linalg.det(tris).sum()/6
            assert volume>0,(name,volume)
            row['signed_volume']=float(volume)
    material_faces={name:0 for name in data['materials']}
    for name in material_faces:
        mat=bpy.data.materials[name]
        assert 'metal' not in (name+mat['texture']).lower()
        assert mat['library']==data['materials'][name]['library']
        for node in mat.node_tree.nodes:
            if node.type=='TEX_IMAGE':
                assert node.extension=='REPEAT'
    for name in checks:
        me=scene.objects[name].data
        for p in me.polygons:
            material_faces[me.materials[p.material_index].name]+=1
    assert min(material_faces.values())>0
    totals={k:sum(r[k] for r in checks.values()) for k in ('vertices','polygons','triangles','quads')}
    current=density(scene,True)
    assert current['min_ppm']>100 and current['max_ratio']<1.38
    assert current['triangles']==sum(r['triangles'] for r in checks.values() if not r['imported'])
    assert len(bpy.data.collections[GUIDES].objects)==10
    position_fans(scene,True)
    position_fans(scene,False)
    fan_travel=sweep(scene,TRAVEL,RISE)
    for poses in fan_travel.values():
        for pose in poses:
            assert all(not part['windows'] and not part['lens'] for part in pose.values())
    extents={}
    for s in ('R','L'):
        coords=np.array([v.co for kind in (' casting',' lens')
                         for v in scene.objects[s+' Fan'+kind].data.vertices])
        assert abs(coords[:,2].min()+1.69)<.002
        assert abs(abs(coords[:,0]).max()-4.47)<.00001
        assert abs(coords[:,1].min()+6.56)<.001
        extents[s]={'x_tip':float(abs(coords[:,0]).max()),'height_min':float(coords[:,2].min()),
                    'length':float(np.ptp(coords[:,1])),'aft':float(-coords[:,1].min())}
    return dict(source=data['source'],libraries=data['sources'],geometry=lf.sha(GEOMETRY),
                device=device,objects=len(checks),totals=totals,**proof,meshes=checks,
                belly=prev.belly_check(scene),fans=extents,material_faces=material_faces,
                density=current,fan_contacts=fan_travel,stroke=TRAVEL,rise=RISE,
                guide_points_blender={o.name:list(o.location) for o in bpy.data.collections[GUIDES].objects})


def save(check_only):
    if BLEND.exists():
        raise FileExistsError('Keep working Blender edits')
    data=read()
    assert lf.sha(prev.BLEND)==data['source']
    bpy.ops.wm.open_mainfile(filepath=str(prev.BLEND))
    scene,_=prev.setup()
    before=density(scene)
    scene,device=edit(data)
    original=validate(scene,data,device)
    print('QA',original['belly'],original['totals'])
    if check_only:
        print('DONE preflight')
        return
    scene.render.resolution_percentage=100
    scene.render.filepath='//'
    scene.cycles.samples=18
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=prev.setup()
    checked=validate(scene,data,device)
    assert checked==original,[k for k in checked if checked[k]!=original[k]]
    checked.update(file=str(BLEND),sha256=lf.sha(BLEND),reopened=True,density_03=before)
    (OUT/'review_04.json').write_text(json.dumps(checked,indent=2))
    print('DONE saved',checked['sha256'],checked['packed'])


def previews(chase_only=False):
    checked=json.loads((OUT/'review_04.json').read_text())
    assert lf.sha(BLEND)==checked['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=prev.setup()
    assert scene['geometry_sha256']==lf.sha(GEOMETRY)
    render(scene,'model_',['chase'] if chase_only else ['chase','stern','cheek','transom','wing','machinery','hero',
         'side','starboard','aft','fan_right','fan','rear','folded','roof','keel','bridge',
         'front','three_quarter','bottom','bow','plan','below'])
    assert lf.sha(prev.BLEND)==checked['source']
    bpy.ops.wm.open_mainfile(filepath=str(prev.BLEND))
    scene,device=prev.setup()
    rig(scene)
    scene.cycles.samples=10
    render(scene,'prior_',['chase'] if chase_only else ['chase','transom','wing','machinery','cheek'])
    print('DONE rendered')


if __name__=='__main__' and 'verify' in sys.argv:
    save(True)
if __name__=='__main__' and 'working' in sys.argv:
    save(False)
if __name__=='__main__' and 'gallery' in sys.argv:
    previews('reframe' in sys.argv)
