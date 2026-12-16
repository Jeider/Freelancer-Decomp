"""Edit the verified /04 Blend in memory. All changes remain in the /05 topic."""
from pathlib import Path
import sys
import json

import bpy
import numpy as np
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_freighter_lf47_04_blender as old

lf=old.lf
OUT=old.OUT.parent/'lf47_05'
BLEND=OUT/'li_pir_freighter_05.blend'
GEOMETRY=OUT/'geometry_05.json'
VIEWS=dict(old.VIEWS)
VIEWS.update(profile=(11.1,1536,1330),bells=(7.1,1440,1260),markup=(34.78,2804,1086),
             apron=(11.82,1550,1140),quarter=(13.85,1710,1250))
VIEWS['port']=VIEWS['profile']
EDITED={'Power house','Main pressure hull','Hex outlet 1','Hex outlet 2'}


def read(short=False):
    data=json.loads(((OUT/'short.json') if short else GEOMETRY).read_text())
    for spec in data['materials'].values():
        if spec['image']:
            spec['image']=str(old.prev.OUT/spec['image'])
    return data


def cameras(scene):
    cams=bpy.data.collections['Cameras and lights']
    for name,direction,focus in [('profile',(1,0,0),(0,1.77,11.02)),
        ('markup',(1,0,0),(0,.885,1.395)),
        ('port',(-1,0,0),(0,1.77,11.02)),('bells',(0,0,1),(0,1.55,14.4)),
        ('apron',(.49,-.69,1.42),(0,.31,11.2)),('quarter',(1,.34,1.2),(0,1.9,11.06))]:
        camera=bpy.data.cameras.new(name)
        camera.type='ORTHO'
        item=bpy.data.objects.new(name,camera)
        cams.objects.link(item)
        axis=lf.native(direction).normalized()
        camera.ortho_scale=VIEWS[name][0]
        item.location=lf.native(focus)+58*axis
        item.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    scene.objects['chase'].data.shift_y=-.078
    scene.camera=scene.objects['aft']
    bpy.context.view_layer.update()


def edit(data):
    assert lf.sha(old.BLEND)==data['source']
    bpy.ops.wm.open_mainfile(filepath=str(old.BLEND))
    scene,device=old.prev.setup()
    original=old.read()
    lf.check_sources(scene,original)
    cameras(scene)
    scene.name='li_pir_freighter   LF47 05'
    scene['revision']='LF47/05'
    scene['geometry_sha256']=lf.sha(GEOMETRY if data['extension']==1.33 else OUT/'short.json')
    scene['source_blend_sha256']=data['source']
    mats={name:bpy.data.materials[name] for name in data['materials']}
    assert data['materials']==original['materials']
    by_name={r['label']:r for r in data['objects']}
    for row in original['objects']:
        label=row['label']
        ob=scene.objects[label]
        if label not in by_name:
            assert ob.users_collection[0].name=='07   Exhaust'
            bpy.data.objects.remove(ob,do_unlink=True)
        elif label in EDITED:
            item=by_name[label]
            col=ob.users_collection[0]
            rebuilt=lf.build_mesh(col,label+' temp',item['faces'],mats)
            prior=ob.data
            ob.data=rebuilt.data
            bpy.data.objects.remove(rebuilt,do_unlink=True)
            if not prior.users:
                bpy.data.meshes.remove(prior)
            ob.data.name=label
        else:
            assert row==by_name[label]
    bpy.context.view_layer.update()
    return scene,device


def render(scene,prefix,names,scale=100):
    scene.render.resolution_percentage=scale
    scene.render.use_persistent_data=True
    for name in names:
        if name=='folded':
            old.position_fans(scene,True)
        size,w,h=VIEWS[name]
        scene.camera=scene.objects['rear' if name=='folded' else name]
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        scene.render.filepath=str(OUT/(prefix+name+'.jpg'))
        bpy.ops.render.render(write_still=True)
        if name=='folded':
            old.position_fans(scene,False)


def study(args):
    data=read(args[0]=='short')
    scene,device=edit(data)
    checks=lf.inspect(scene)
    density=old.density(scene,True)
    print('QA',lf.check_sources(scene,data))
    (OUT/(args[0]+'_study.json')).write_text(json.dumps(checks,indent=2))
    scene.cycles.samples=6
    render(scene,args[0]+'_',args[1:],62)


if __name__=='__main__' and 'trial' in sys.argv:
    study(sys.argv[sys.argv.index('trial')+1:])


def check_tail(scene,extension):
    from mathutils.bvhtree import BVHTree
    graph=bpy.context.evaluated_depsgraph_get()
    names=['Main pressure hull','Hex outlet 1','Hex outlet 2']
    shape={}
    trees=[]
    for name in names:
        ob=scene.objects[name]
        xyz=np.array([ob.matrix_world@v.co for v in ob.data.vertices])
        shape[name]=xyz[:,[0,2,1]]*[1,1,-1]
        trees.append(BVHTree.FromObject(ob,graph))
    assert not trees[1].overlap(trees[2])
    hull,upper,lower=shape.values()
    gap=upper[:,1].min()-lower[:,1].max()
    assert gap>.045
    border=hull[:,2].max()
    assert abs(border-13.78)<1.e-5
    assert np.allclose(upper-lower,[0,1.724,0],atol=2.e-6)
    tip=upper[:,2].max()
    width=np.ptp(upper[upper[:,2]==tip,0])
    assert abs(tip-border-extension)<1.e-5
    # The only contact allowed is the short stem passing into each socket floor.
    contacts={}
    for i in (1,2):
        hit=trees[0].overlap(trees[i])
        floors=sorted(set(a for a,b in hit))
        assert floors and all(b in range(1,7) for a,b in hit),hit
        for index in floors:
            face=scene.objects[names[0]].data.polygons[index]
            assert abs(-face.center.y-13.347)<1.e-5,index
        contacts[names[i]]=floors
    # Cast from outside at five points per inset (seven for hexagons).
    # Read the actual first Blender triangle, including all other objects.
    tests={names[0]:[174,187,200,213,231,272,285,312,325,450,463,476,489,502,515,528,541],
           names[1]:[101],names[2]:[101]}
    rays=0
    for name,indices in tests.items():
        ob=scene.objects[name]
        for index in indices:
            face=ob.data.polygons[index]
            n=ob.matrix_world.to_3x3()@face.normal
            points=[face.center]+[face.center.lerp(ob.data.vertices[j].co,.78) for j in face.vertices]
            for pt in points:
                point=ob.matrix_world@pt
                ok,pos,normal,which,obj,matrix=scene.ray_cast(graph,point+32*n,-n)
                assert ok and obj.name==name and which==index,(name,index,obj,which)
                assert (pos-point).length<.0001
                rays+=1
    grill=-scene.objects[names[1]].data.polygons[101].center.y
    assert abs(tip-grill-.484)<1.e-5
    # Measure changes at the actual hull stations, including the shared front seam.
    stations=[]
    for z in [9.3891,10.49,13.17,13.298,13.37,13.441,13.505,13.69,13.78]:
        y=hull[abs(hull[:,2]-z)<.0002,1]
        stations.append([z,float(y.max()),float(y.min())])
    delta=np.diff(stations,axis=0)
    assert np.all(delta[:,1]<0) and np.all(delta[:,2]>0)
    slope=np.degrees(np.arctan(abs(delta[:2,1:].sum(0))/delta[:2,0].sum()))
    return dict(rays=rays,visible_faces=tests,seats=contacts,stations=stations,
                slope_degrees=slope.tolist(),rim_z=float(tip),cowl_z=float(border),
                extension=float(tip-border),grill_depth=float(tip-grill),
                rim_width=float(width),min_gap_y=float(gap))


def validate(scene,data,device):
    proof=lf.check_sources(scene,data)
    checks=lf.inspect(scene)
    assert len(proof['packed'])==6 and not bpy.data.actions
    assert scene['geometry_sha256']==lf.sha(GEOMETRY)
    assert scene['source_blend_sha256']==lf.sha(old.BLEND)==data['source']
    assert all(lf.sha(Path(src))==digest for src,digest in data['sources'].items())
    assert len(checks)==len(data['objects'])
    counts={name:0 for name in data['materials']}
    for name,row in checks.items():
        me=scene.objects[name].data
        assert not row['degenerate_triangles'] and not row['self_intersections'],(name,row)
        if not row['imported']:
            assert not row['non_contiguous_edges'] and not row['flat_uv'],(name,row)
            positions=np.array([v.co for v in me.vertices])
            tris=positions[[t.vertices[:] for t in me.loop_triangles]]
            volume=np.linalg.det(tris).sum()/6
            assert volume>0,(name,volume)
            row['signed_volume']=float(volume)
        for p in me.polygons:
            counts[me.materials[p.material_index].name]+=1
    for name,count in counts.items():
        mat=bpy.data.materials[name]
        assert count and 'metal' not in (name+mat['texture']).lower()
        assert mat['library']==data['materials'][name]['library']
        for node in mat.node_tree.nodes:
            if node.type=='TEX_IMAGE':
                assert node.extension=='REPEAT'
    totals={k:sum(r[k] for r in checks.values()) for k in ('vertices','polygons','triangles','quads')}
    current=old.density(scene,True)
    assert current['min_ppm']>100 and current['max_ratio']<1.38
    assert current['triangles']==sum(r['triangles'] for r in checks.values() if not r['imported'])
    tail=check_tail(scene,data['extension'])
    prior=json.loads((old.OUT/'review_04.json').read_text())
    guides={o.name:list(o.location) for o in bpy.data.collections[old.GUIDES].objects}
    assert guides==prior['guide_points_blender']
    old.position_fans(scene,True)
    old.position_fans(scene,False)
    travel=old.sweep(scene,old.TRAVEL,old.RISE)
    assert travel==prior['fan_contacts']
    return dict(source=data['source'],libraries=data['sources'],geometry=lf.sha(GEOMETRY),
                device=device,objects=len(checks),totals=totals,**proof,meshes=checks,
                tail=tail,belly=old.prev.belly_check(scene),material_faces=counts,
                density=current,fan_contacts=travel,guide_points_blender=guides)


def working(check_only):
    if BLEND.exists():
        raise FileExistsError('Keep working Blender edits')
    data=read()
    scene,device=edit(data)
    original=validate(scene,data,device)
    print('QA',original['totals'],original['tail'])
    if check_only:
        print('DONE preflight')
        return
    scene.render.resolution_percentage=100
    scene.render.resolution_x=VIEWS['aft'][1]
    scene.render.resolution_y=VIEWS['aft'][2]
    scene.render.filepath='//'
    scene.cycles.samples=18
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=old.prev.setup()
    checked=validate(scene,data,device)
    assert checked==original,[k for k in checked if checked[k]!=original[k]]
    checked.update(file=str(BLEND),sha256=lf.sha(BLEND),reopened=True)
    (OUT/'review_05.json').write_text(json.dumps(checked,indent=2))
    print('DONE saved',checked['sha256'],checked['packed'])


if __name__=='__main__' and ('working' in sys.argv or 'verify' in sys.argv):
    working('verify' in sys.argv)


def gallery():
    checked=json.loads((OUT/'review_05.json').read_text())
    assert lf.sha(BLEND)==checked['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=old.prev.setup()
    assert scene['geometry_sha256']==lf.sha(GEOMETRY)
    print('GPU',device)
    render(scene,'model_',['quarter','markup','chase','profile','bells','port','apron','aft',
            'side','starboard','rear','plan','bottom','hero','folded','three_quarter','stern'])
    assert lf.sha(old.BLEND)==checked['source']
    bpy.ops.wm.open_mainfile(filepath=str(old.BLEND))
    scene,device=old.prev.setup()
    cameras(scene)
    scene.cycles.samples=12
    render(scene,'prior_',['quarter','markup','profile','bells','port','apron'])
    data=read(True)
    scene,device=edit(data)
    trial=check_tail(scene,data['extension'])
    trial.update(lf.check_sources(scene,data))
    trial['density']=old.density(scene,True)
    (OUT/'short_check.json').write_text(json.dumps(trial,indent=2))
    scene.cycles.samples=12
    render(scene,'variant_',['quarter','markup','profile','bells','chase','apron'])
    print('DONE rendered')


if __name__=='__main__' and 'gallery' in sys.argv:
    gallery()
