"""Visual study LF47/06. Run only through tools/blender_workspace.py."""
from pathlib import Path
import json
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_freighter_lf47_05_blender as prev

lf=prev.lf
rig=prev.old
setup=rig.prev.setup
OUT=prev.OUT.parent/'lf47_06'
BLEND=OUT/'li_pir_freighter_06.blend'
GEOMETRY=OUT/'geometry_06.json'
VIEWS=dict(prev.VIEWS)
DETAILS={
    'endplate':((1,.32,-.61),(4.1,-.77,.89),4.08,1310,970),
    'opposite':((-1,.21,.56),(-4.1,-.78,.89),4.65,1310,970),
    'rail':((1,.015,0),(2.32,1.31,6.45),7.88,1550,770),
    'slope':((0,.93,.91),(0,4.2,11.43),6.32,1420,990),
    'skeg':((.32,-.06,-1),(0,-3.39,-8.56),6.85,1420,1010),
    'fascia':((.27,-.28,-1),(0,-.35,-14),6.26,1350,940),
    'deckside':((1,.31,-.27),(3,.54,.88),14.7,1670,900),
}
MAPPED={'Forecastle':[303],'Transverse belly':[333],
        'Main pressure hull':[71,87,213,450,489,502,541]}


def read():
    data=json.loads(GEOMETRY.read_text())
    for spec in data['materials'].values():
        if spec['image']:
            spec['image']=str(rig.prev.OUT/spec['image'])
    return data


def cameras(scene):
    cams=bpy.data.collections['Cameras and lights']
    for name,(direction,focus,scale,w,h) in DETAILS.items():
        camera=bpy.data.cameras.new(name)
        camera.type='ORTHO'
        item=bpy.data.objects.new(name,camera)
        cams.objects.link(item)
        axis=lf.native(direction).normalized()
        camera.ortho_scale=scale
        item.location=lf.native(focus)+58*axis
        item.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update()


def edit(data):
    assert lf.sha(prev.BLEND)==data['source']
    bpy.ops.wm.open_mainfile(filepath=str(prev.BLEND))
    scene,device=setup()
    old=prev.read()
    lf.check_sources(scene,old)
    assert scene['geometry_sha256']==lf.sha(prev.GEOMETRY)
    cameras(scene)
    scene.name='li_pir_freighter   LF47 06'
    scene['revision']='LF47/06'
    scene['source_blend_sha256']=data['source']
    scene['geometry_sha256']=lf.sha(GEOMETRY)
    materials={}
    for name,spec in data['materials'].items():
        if name in old['materials']:
            assert spec==old['materials'][name]
            materials[name]=bpy.data.materials[name]
        else:
            mat=lf.material(name,spec)
            mat['texture']=spec['texture']
            mat['library']=spec['library']
            materials[name]=mat
    parts={o['label']:o for o in data['objects']}
    for row in old['objects']:
        name=row['label']
        ob=scene.objects[name]
        item=parts[name]
        if name in MAPPED:
            # Only change the material slot and UVs at each selected recess.
            me=ob.data
            uv=me.uv_layers['Native'].data
            for i in MAPPED[name]:
                mat,t=item['faces'][i]
                if mat not in me.materials:
                    me.materials.append(materials[mat])
                poly=me.polygons[i]
                poly.material_index=me.materials.find(mat)
                for index,p in zip(poly.loop_indices,t):
                    uv[index].uv=p[6],1-p[7]
            me.update()
        elif name.endswith(' Fan lens'):
            collection=ob.users_collection[0]
            updated=lf.build_mesh(collection,name+' trim',item['faces'],materials)
            prior=ob.data
            ob.data=updated.data
            bpy.data.objects.remove(updated,do_unlink=True)
            if not prior.users:
                bpy.data.meshes.remove(prior)
            ob.data.name=name
            trim=parts[name[0]+' Fan pylon']
            piece=lf.build_mesh(collection,trim['label'],trim['faces'],materials)
            piece['source_part']=trim['owner']
            piece.parent=ob.parent
            piece.matrix_parent_inverse=ob.matrix_parent_inverse.copy()
        else:
            assert item==row,name
    bpy.context.view_layer.update()
    return scene,device


def render(scene,prefix,names,scale=100):
    scene.render.resolution_percentage=scale
    scene.render.use_persistent_data=True
    for name in names:
        if name=='folded':
            rig.position_fans(scene,True)
        size,w,h=DETAILS[name][2:] if name in DETAILS else VIEWS[name]
        scene.camera=scene.objects['rear' if name=='folded' else name]
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        scene.render.filepath=str(OUT/(prefix+name+'.jpg'))
        bpy.ops.render.render(write_still=True)
        if name=='folded':
            rig.position_fans(scene,False)


def trial(args):
    data=read()
    scene,device=edit(data)
    print('QA',lf.check_sources(scene,data))
    density=rig.density(scene,True)
    check=lf.inspect(scene)
    for name,row in check.items():
        if not row['imported'] and (row['non_contiguous_edges'] or row['self_intersections'] or row['flat_uv']):
            print('BAD',name,row)
    scene.cycles.samples=6
    render(scene,args[0]+'_',args[1:],62)


if __name__=='__main__' and 'trial' in sys.argv:
    trial(sys.argv[sys.argv.index('trial')+1:])


def side_check(scene):
    results={}
    for side,sign in [('R',1),('L',-1)]:
        ob=scene.objects[side+' Fan pylon']
        frame=scene.objects[side+' Fan lens']
        tip=ob.data.polygons[-1]
        assert ob.parent==frame.parent==scene.objects[side+' Fan slide']
        assert ob['source_part']==frame['source_part']
        assert ob.data.materials[tip.material_index].name=='weaponplate2'
        # Check that the warning text still reads left to right on both decals.
        u=[ob.data.uv_layers['Native'].data[j].uv.x for j in tip.loop_indices]
        right=[sign*ob.data.vertices[j].co.y for j in tip.vertices]
        assert np.corrcoef(u,right)[0,1]>.9999
        dg=bpy.context.evaluated_depsgraph_get()
        trim=BVHTree.FromObject(frame,dg)
        piece=BVHTree.FromObject(ob,dg)
        assert not piece.overlap(BVHTree.FromObject(scene.objects[side+' Fan casting'],dg))
        contacts=piece.overlap(trim)
        assert contacts and all(1<=i<=4 and j==25 for i,j in contacts),contacts
        results[side]=[]
        for folded in (False,True):
            rig.position_fans(scene,folded)
            point=ob.matrix_world@tip.center
            assert abs(point.x*sign-(3.95 if folded else 4.47))<1.e-5
            assert (ob.matrix_world.translation-frame.matrix_world.translation).length<1.e-6
            for index in tip.vertices:
                p=ob.matrix_world@tip.center.lerp(ob.data.vertices[index].co,.93)
                ok,pos,n,num,hit,mat=scene.ray_cast(dg,p+tip.normal*20,-tip.normal)
                assert ok and hit.name==ob.name and num==tip.index
            results[side].append(list(point))
        rig.position_fans(scene,False)
    return results


def validate(scene,data,device):
    proof=lf.check_sources(scene,data)
    checks=lf.inspect(scene)
    assert scene['geometry_sha256']==lf.sha(GEOMETRY)
    assert scene['source_blend_sha256']==lf.sha(prev.BLEND)==data['source']
    assert all(lf.sha(Path(path))==digest for path,digest in data['sources'].items())
    assert len(proof['packed'])==7 and not bpy.data.actions
    assert len(checks)==len(data['objects'])
    counts={name:0 for name in data['materials']}
    windows=[]
    for name,row in checks.items():
        me=scene.objects[name].data
        assert not row['degenerate_triangles'] and not row['self_intersections'],(name,row)
        if not row['imported']:
            assert not row['non_contiguous_edges'] and not row['flat_uv'],(name,row)
            points=np.array([v.co for v in me.vertices])
            tris=points[[t.vertices[:] for t in me.loop_triangles]]
            volume=np.linalg.det(tris).sum()/6
            assert volume>0,(name,volume)
            row['signed_volume']=float(volume)
        for p in me.polygons:
            mat=me.materials[p.material_index].name
            counts[mat]+=1
            if row['imported']:
                continue
            v=np.array([1-me.uv_layers['Native'].data[i].uv.y for i in p.loop_indices])*1024
            if mat.startswith('freighter1'):
                assert v.max()<1055
                if v.min()<240:
                    assert abs(p.normal.x)>.9999 and mat=='freighter1'
                    windows.append([name,p.index])
            if mat=='liberty2_256':
                assert v.max()<914
    assert sorted(windows)==[['Forecastle',i] for i in (72,110,213,251)]+[
                              ['Main pressure hull',108],['Main pressure hull',142]],windows
    for name,count in counts.items():
        mat=bpy.data.materials[name]
        assert count and 'metal' not in (name+mat['texture']).lower()
        assert mat['library']==data['materials'][name]['library']
        for node in mat.node_tree.nodes:
            if node.type=='TEX_IMAGE':
                assert node.extension=='REPEAT'
    totals={k:sum(r[k] for r in checks.values()) for k in ('vertices','polygons','triangles','quads')}
    current=rig.density(scene,True)
    assert current['min_ppm']>100 and current['max_ratio']<1.38
    assert current['triangles']==sum(r['triangles'] for r in checks.values() if not r['imported'])
    prior=json.loads((prev.OUT/'review_05.json').read_text())
    assert proof['extent_xyz']==prior['extent_xyz']
    guides={o.name:list(o.location) for o in bpy.data.collections[rig.GUIDES].objects}
    assert guides==prior['guide_points_blender']
    tail=prev.check_tail(scene,data['extension'])
    assert tail==prior['tail']
    sides=side_check(scene)
    travel=rig.sweep(scene,rig.TRAVEL,rig.RISE)
    assert travel==prior['fan_contacts']
    return dict(source=data['source'],libraries=data['sources'],geometry=lf.sha(GEOMETRY),
                device=device,objects=len(checks),totals=totals,**proof,meshes=checks,
                tail=tail,belly=rig.prev.belly_check(scene),material_faces=counts,
                side_windows=sorted(windows),changed_recesses=MAPPED,fan_trim=sides,
                density=current,fan_contacts=travel,guide_points_blender=guides)


def working(check_only):
    if BLEND.exists():
        raise FileExistsError('Keep working Blender edits')
    data=read()
    scene,device=edit(data)
    original=validate(scene,data,device)
    print('QA',original['totals'],original['side_windows'],original['fan_trim'])
    if check_only:
        print('DONE preflight')
        return
    scene.camera=scene.objects['hero']
    scene.render.resolution_percentage=100
    scene.render.resolution_x=VIEWS['hero'][1]
    scene.render.resolution_y=VIEWS['hero'][2]
    scene.render.filepath='//'
    scene.cycles.samples=16
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=setup()
    checked=validate(scene,data,device)
    assert checked==original,[k for k in checked if checked[k]!=original[k]]
    checked.update(file=str(BLEND),sha256=lf.sha(BLEND),reopened=True)
    (OUT/'review_06.json').write_text(json.dumps(checked,indent=2))
    print('DONE saved',checked['sha256'],checked['packed'])


def gallery():
    checked=json.loads((OUT/'review_06.json').read_text())
    assert lf.sha(BLEND)==checked['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=setup()
    assert scene['geometry_sha256']==lf.sha(GEOMETRY)
    render(scene,'model_',[*DETAILS,'chase','bells','hero','side','starboard','rear','folded',
                          'plan','bottom','quarter','three_quarter','fan','front'])
    assert lf.sha(prev.BLEND)==checked['source']
    bpy.ops.wm.open_mainfile(filepath=str(prev.BLEND))
    scene,device=setup()
    cameras(scene)
    scene.cycles.samples=11
    render(scene,'prior_',list(DETAILS))
    print('DONE rendered')


if __name__=='__main__' and ('working' in sys.argv or 'verify' in sys.argv):
    working('verify' in sys.argv)
if __name__=='__main__' and 'gallery' in sys.argv:
    gallery()
